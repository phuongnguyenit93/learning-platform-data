# Temporal Checks with java.time and Pluggable Clock

A pipeline reports **“no overdue orders”** because it filters only records whose `event_at` falls within the current day and then checks latency. In reality, however, there are events carrying future timestamps, events missing `event_at`, records arriving after the cutoff, and events whose ingestion time is **earlier** than their occurrence time due to clock skew. The very records excluded by the initial query are where data risk is concentrated.

Bugs can be even subtler in Java: the same rule passes in CI yet fails on a developer’s machine because `Instant.now()` is called across multiple branches; or a timestamp `2026-12-10T17:00:00+07:00` gets read as 17:00 UTC. If a data ingestion schedule depends on local time, adding `Duration.ofDays(1)` instead of one calendar day can shift the deadline around Daylight Saving Time (DST) transitions. These discrepancies directly impact **timeliness, completeness, consistency, accuracy**, and the consumer’s ability to use the data product on time.

The topic **“Temporal Checks with java.time and Pluggable Clock”** belongs to the **Java Implementation** chapter in the **DATA_QUALITY** module. Within this module’s scope, data must be evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format alone. Learners implement data profiling, rules and metrics, anomaly detection, handling/quarantining erroneous records, pipeline monitoring, SQL/Java reconciliation, and fit-for-purpose quality gates.

The focus is **Java 17+** using `java.time.Instant`, `Duration`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, `ZoneId`, `DateTimeFormatter`, and especially an **externally injected `Clock`**. The lesson includes an immutable context model, a fixture with 12 expected source events and 10 received events, a standalone Java program, corresponding PostgreSQL 15+ SQL reconciliation queries, a test suite design, and worked exercises.

> **Principle:** Before writing an `isLate` condition, you must define **which clock, which timestamp, which timezone, which window, which cutoff, which thresholds, which source snapshot, and what level of trust**. `Clock.fixed` enables deterministic testing; it **does not prove that source timestamps are accurate** and does not replace a manifest, NTP, source schedule, or ingestion evidence.

All events, deadlines, thresholds, and monetary amounts in this lesson are **hypothetical fixtures**. Do not infer them as SLAs of a real system. Any SQL table-creation statements, if used, must only run in authorized test environments; the Java program does not access production.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **event time, ingestion/received time, processing/evaluation time, source cutoff, as-of, and publication time**.
2. Choose the right `Instant`, `Duration`, `Period`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime` for each rule type.
3. Use **UTC Instant** for comparing actual points in time; convert to `ZoneId` only when evaluating calendars or business hours.
4. Design **half-open windows `[startInclusive,endExclusive)`** and verify boundary behavior accurately.
5. Distinguish **unarrived source events**, **missing event time**, **out-of-window events**, **future event timestamps**, **post-cutoff receipts**, **excessive latency**, and **negative latency due to clock skew**.
6. Use `Clock.fixed`, `Clock.offset`, and dependency injection to write **reproducible unit tests** without `sleep`.
7. Parse timestamps with offsets using a strict parser; never implicitly attach UTC to a contextless `LocalDateTime`.
8. Handle **DST gap/overlap**, offsets, tzdb, and local calendar deadlines.
9. Persist source snapshot, source manifest, rule version, timezone policy, as-of, and evidence inside `EvaluationContext`.
10. Produce per-rule results with `PASS/FAIL/NOT_APPLICABLE/UNKNOWN/ERROR`, separating measurement outcomes from row decisions.
11. Accurately measure on-time versus eventual source completeness and accepted-to-fact parity.
12. Read, run, and extend the Java 17 program alongside the equivalent PostgreSQL SQL; test boundary cases, clock skew, late events, and consumer hard gates.

## 2. “Time” in a Pipeline Has at Least Six Meanings

| Name | Example | Authoritative Source | Used For |
|---|---|---|---|
| **Event time** | `eventAt=10:04Z` | Producer payload/contract | Assigning events to a business window |
| **Received/ingestion time** | `receivedAt=10:17Z` | Receiver/transport | Latency, on-time ingestion |
| **Processing time** | Job runs at `10:18Z` | Processor clock | Measuring runtime/operational freshness |
| **Evaluation as-of** | Evaluation snapshot `10:20Z` | Fixed evaluation context | Pinning “now” for a check run |
| **Source cutoff** | `10:15Z` | Source schedule/contract | On-time completeness |
| **Publication time** | Consumer allowed to read v1 at `10:25Z` | Publisher/outbox | Delivery SLA and audit |

Example:

```text
eventAt        10:04Z
receivedAt     10:17Z
cutoff         10:15Z
evaluatedAsOf  10:20Z
lag            +13 minutes
lateByCutoff   true
presentByAsOf  true
```

That event **is present at as-of**, yet **arrived late relative to the cutoff**. You cannot use a single `received=true` flag to declare timeliness PASS.

### 2.1. Freshness Is Not Latency

- **Latency/lag**: elapsed time from event to ingestion, e.g. 13 minutes.
- **Freshness**: distance from the evaluation time to the newest event time in a population.
- **Update frequency**: how many complete update cycles occur within an interval.
- **Source receipt timeliness**: whether all expected unique events were received before the cycle’s cutoff.
- **Processing SLA**: how long after the source cutoff the job finishes.
- **Publication SLA**: when the data product is published to consumers.

A pipeline with low latency that **completely stops emitting events** may show zero late events across the observed population, while **source completeness** and **freshness** are severely degraded. You must use an independent expected manifest or schedule to detect that “nothing is arriving”.

## 3. Choosing the Semantically Correct java.time Class

| Type | Represents | Best Used For | Avoid Using For |
|---|---|---|---|
| `Instant` | A point on the UTC timeline | Event/received/cutoff/as-of, absolute comparison | Storing “17:00 local time every day” semantics |
| `Duration` | Time span in seconds/nanos | Latency, timeouts, tolerances, 5 minutes after cutoff | Replacing one calendar day across DST |
| `Period` | Calendar years/months/days | “Add one month” rules, calendar periods | Measuring elapsed seconds |
| `LocalDate` | Date without time or timezone | Working day, holiday, business date | Representing an exact instant |
| `LocalTime` | Time of day | Local 17:00 cutoff | UTC timestamps |
| `LocalDateTime` | Date+time **without offset/zone** | Local wall-clock input awaiting resolution | Comparing instants across timezones |
| `OffsetDateTime` | Local date-time + fixed offset | Parsing sources carrying `+07:00` | Replacing long-term DST zone rules |
| `ZonedDateTime` | Local date-time + `ZoneId`/rules | Business calendars, DST | Canonical UTC storage when only an instant is needed |
| `ZoneId` | Rule region ID, e.g. `Asia/Ho_Chi_Minh` | Local cutoffs and conversions | Assuming a permanent fixed offset |
| `Clock` | Injectable source of “now” | Test and production current-time policy | Proving accuracy of producer timestamps |

**Takeaway:** `Instant` is an actual point on the timeline; `ZonedDateTime` is a representation of that instant under timezone rules; `LocalDateTime` **does not uniquely identify an Instant** without a zone/offset and DST handling.

### 3.1. Can `long epochMillis` Be Used?

It can be used on interfaces where the exact unit is strictly specified, but it is easy to confuse **seconds vs milliseconds vs microseconds**, losing field semantics and precision. Instead of:

```java
long eventTime = 1796896800000L;
```

prefer:

```java
Instant eventAt = Instant.parse(
    "2026-12-10T10:00:00Z"
);
```

If receiving numeric epochs, the parser needs an explicit contract:

```text
timestamp_unit = milliseconds_since_unix_epoch
precision      = milliseconds
timezone       = UTC instant
source_version = v1
```

Never let a framework guess the unit from digit length or locale.

## 4. Temporal Source Specification Used Throughout This Lesson

The fixture is a set of SALE events under a single source snapshot. We fix:

```text
dataset              order_events
tenant/source        T1 / ORDER_API
source_snapshot      source-W0-v1
run_id               dq-time-W0-v1

event window UTC:
  start inclusive    2026-12-10T10:00:00Z
  end exclusive      2026-12-10T10:10:00Z

source cutoff UTC    2026-12-10T10:15:00Z
evaluation as-of UTC 2026-12-10T10:20:00Z
max allowed latency  PT5M    (= 5 minutes)
min tolerated lag    -PT30S  (= receiver 30 seconds ahead)
future allowance     PT60S   (= eventAt <= asOf + 60s)

verified source manifest:
  P0 expected unique  6
  P1 expected unique  6
  expected total     12

observed by as-of:
  P0 unique           6
  P1 unique           4
  observed total     10

received by cutoff:
  P0                  6
  P1                  3
  on-time total       9
```

`maxLatency=PT5M` is **a per-event rule for events whose event time is valid within the business window**. `sourceCutoff=10:15Z` is **the availability cutoff for the entire cycle**. Two rules can fail on the same event without having the same meaning.

### 4.1. The Ten Received Events

| ID | Partition | Event time UTC | Received UTC | Lag | Status |
|---|---|---|---|---|---|
| E001 | P0 | 10:00:00 | 10:00:30 | +30s | Valid |
| E002 | P0 | 10:01:00 | 10:02:10 | +70s | Valid |
| E003 | P0 | 10:03:00 | 10:03:15 | +15s | Valid |
| E004 | P0 | 10:08:00 | 10:09:00 | +60s | Valid |
| E005 | P0 | **10:23:00** | 10:12:00 | -11m | **Event outside window and in the future relative to as-of** |
| E006 | P0 | **NULL** | 10:12:00 | Unmeasurable | **Missing event time** |
| E007 | P1 | **09:59:00** | 10:12:00 | +13m | **Before window** |
| E008 | P1 | **10:10:00** | 10:12:00 | +2m | **Exactly at endExclusive: outside window** |
| E009 | P1 | 10:04:00 | **10:17:00** | **+13m** | **After cutoff and exceeds latency threshold** |
| E010 | P1 | 10:05:00 | **10:01:00** | **-4m** | **Skew exceeds -30s limit** |

`NULL` represents the **absence of a typed Instant**, not the text `"NULL"`. Each event has a distinct business ID and amount = **event number × 1,000 VND minor units**; non-temporal rules on amount/customer are assumed to PASS in this fixture so we can focus on temporal evaluation.

**E005 has a very unusual timestamp:** `receivedAt` is 11 minutes earlier than `eventAt`. Because its event time is already **outside the window**, the latency rule in this lesson’s design returns `NOT_APPLICABLE` and does not emit a third skew failure for E005; we already have `EVENT_OUTSIDE_WINDOW` and `FUTURE_EVENT_TIME`. This avoids multiplying dependent failures and keeps each rule’s **applicability scope** explicit.

### 4.2. Golden Results to Match

| Metric | Expected |
|---|---:|
| Expected source unique | **12** |
| Observed source unique as-of | **10** |
| Received by cutoff | **9** |
| Eventual/as-of source coverage | **10/12 = 83.3333%** |
| On-time source coverage | **9/12 = 75%** |
| Source gap as-of | **2 unique events by count** |
| Source gap at cutoff | **3 unique events by count** |
| Event time NULL | **1** (E006) |
| Event outside business window | **3** (E005,E007,E008) |
| Future event timestamp | **1** (E005) |
| Late receipt after cutoff | **1** (E009) |
| Lag outside [-30s, 5min] within eligible scope | **2** (E009,E010) |
| Event-level temporal checks | **5×10=50** |
| PASS/FAIL/NOT_APPLICABLE | **36 / 8 / 6** |
| Unique quarantined/accepted | **6 / 4** |
| Accepted IDs | **E001,E002,E003,E004** |
| Accepted-only amount VND | **10,000** |
| Accepted-to-fact exact parity | **PASS** |
| Finance full-source readiness | **BLOCK** |

There are **8 FAIL occurrences across 6 failing events** because E005 and E009 each violate two rules. Never sum rule violations and call that count the number of corrupted events.

## 5. Instant and Comparisons on the UTC Timeline

`Instant` stores a point in time independently of local display formatting:

```java
Instant utc = Instant.parse(
    "2026-12-10T10:00:00Z"
);
Instant later = Instant.parse(
    "2026-12-10T10:00:01Z"
);

boolean isLater = later.isAfter(utc); // true
boolean same = later.equals(utc);     // false
long seconds = Duration.between(
    utc,later
).getSeconds();                        // 1
```

For timestamps with offsets:

```java
OffsetDateTime local = OffsetDateTime.parse(
    "2026-12-10T17:00:00+07:00"
);
Instant canonical = local.toInstant();
boolean sameInstant = canonical.equals(
    Instant.parse("2026-12-10T10:00:00Z")
); // true
```

**17:00 at offset +07:00 is 10:00 UTC**, not 17:00 UTC. When verifying accuracy between Java and SQL, compare **Instants**, not formatted strings.

### 5.1. Do Not Use String.compareTo for Timestamps

The strings:

```text
2026-12-10T17:00:00+07:00
2026-12-10T11:00:00Z
```

when compared lexicographically produce a different order than the timeline (17:00+07 is 10:00Z, before 11:00Z). Parse, normalize, and compare typed instants. If you must retain the raw format for audit, store **rawTimestampText** separately alongside **parsedInstant** and **parsePolicyVersion**.

## 6. Half-Open Windows [start,end): Avoiding Double Counting

Use:

\[
\mathrm{inWindow}(t) =
(t \ge startInclusive)\ \land\ (t < endExclusive).
\]

Java:

```java
static boolean inWindow(
    Instant t, Instant start, Instant end
) {
    return t != null
        && !t.isBefore(start)
        && t.isBefore(end);
}
```

For window `[10:00,10:10)`:

| Timestamp | In window? |
|---|---|
| 09:59:59.999999999 | No |
| **10:00:00** | **Yes** |
| 10:05:00 | Yes |
| 10:09:59.999999999 | Yes |
| **10:10:00** | **No** |
| 10:10:00.000000001 | No |

E008 falls **exactly at `endExclusive`**, so it is excluded. If the next window starts at 10:10Z, E008 belongs to **the next window**, rather than being counted in both.

### 6.1. The Mistake of Closed Intervals on Both Ends

`t >= start && t <= end` causes an event landing on the shared boundary between two adjacent windows to be counted twice. Only use closed intervals if the business contract genuinely defines them that way and windows do not touch, while also checking duplicate exposure.

### 6.2. Do Not Implicitly Truncate Seconds/Nanoseconds

An event at `10:09:59.999999999Z` is inside the window. Truncating to minutes before comparing against `10:10` can change the outcome. Define a shared precision policy and only round/truncate when the contract specifies it. For auditability, preserve **raw precision**.

## 7. Duration for Elapsed Time; Period for Calendars

`Duration` measures elapsed time along the timeline:

```java
Instant event = Instant.parse(
    "2026-12-10T10:04:00Z"
);
Instant received = Instant.parse(
    "2026-12-10T10:17:00Z"
);

Duration lag = Duration.between(
    event,received
); // PT13M

boolean overFiveMinutes = lag.compareTo(
    Duration.ofMinutes(5)
) > 0; // true
```

Conversely, `Period.ofDays(1)` means **one calendar day**. On a `ZonedDateTime` across DST, a calendar day can be 23 or 25 real hours. `Duration.ofDays(1)` is always **86,400 seconds**, not “the same local time on the next day” in every timezone.

### 7.1. Latency Boundaries

If policy allows latency of **at most 5 minutes**, `lag <= 5m` is PASS. If negative skew is allowed **down to -30 seconds**, `lag >= -30s` is PASS.

```java
Duration minAllowed = Duration.ofSeconds(30).negated();
Duration maxAllowed = Duration.ofMinutes(5);

boolean within = lag.compareTo(minAllowed) >= 0
              && lag.compareTo(maxAllowed) <= 0;
```

Points **equal to the threshold** are valid under this lesson’s contract. A real policy may choose strict inequalities, provided it is versioned and boundary-tested.

## 8. Timestamp Parsing Must Declare Format and Offset Explicitly

### 8.1. Use ISO-8601 with Z or Offset

```java
Instant eventAt = Instant.parse(
    "2026-12-10T10:03:00Z"
);

OffsetDateTime withOffset =
    OffsetDateTime.parse(
        "2026-12-10T17:03:00+07:00"
    );

Instant equivalent = withOffset.toInstant();
```

If an input says `2026-12-10 17:03:00` with no offset or zone, **it is impossible to tell whether that is 17:03 UTC or Asia/Ho_Chi_Minh**. Do not do this:

```java
// WRONG if the source actually uses Vietnam time:
LocalDateTime.parse(
    sourceText,
    DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm:ss"
    )
).toInstant(ZoneOffset.UTC);
```

unless the contract explicitly states that local timestamps are actually UTC. You must pin `sourceTimezone` and resolve according to business rules.

### 8.2. Strict Parsing to Block Nonexistent Dates

```java
DateTimeFormatter strictDate =
    DateTimeFormatter.ofPattern(
        "uuuu-MM-dd"
    ).withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse(
    "2026-12-10",strictDate
);

// LocalDate.parse("2026-02-29",strictDate)
// → DateTimeParseException; 2026 is not a leap year.
```

For full ISO-8601 timestamps, use the appropriate parser (`Instant.parse` or `OffsetDateTime.parse`). Never catch `DateTimeParseException` and silently substitute `Instant.now()`, as doing so turns a **source error** into the current time.

### 8.3. ParseResult Instead of Swallowing Exceptions

```java
record TimeParseResult(
    Instant value,
    String errorCode,
    String rawValueRef
) {}

static TimeParseResult parseUtc(
    String text,String evidenceRef
) {
    if (text == null || text.isBlank()) {
        return new TimeParseResult(
            null,"MISSING_EVENT_TIME",evidenceRef
        );
    }
    try {
        return new TimeParseResult(
            Instant.parse(text),null,evidenceRef
        );
    } catch (DateTimeParseException ex) {
        return new TimeParseResult(
            null,"INVALID_EVENT_TIME_FORMAT",evidenceRef
        );
    }
}
```

In production, `rawValueRef` points to ACL-protected evidence—**do not log full sensitive payloads**. If parsing fails, dependent rules must never report PASS; preserve a specific reason code so the source can fix it.

## 9. OffsetDateTime and ZonedDateTime Are Not Interchangeable

`OffsetDateTime` attaches a fixed offset like `+07:00` to a local date-time; `ZonedDateTime` attaches a `ZoneId` with historical/seasonal offset rules.

```java
ZoneId vietnam = ZoneId.of(
    "Asia/Ho_Chi_Minh"
);

Instant instant = Instant.parse(
    "2026-12-10T10:00:00Z"
);

ZonedDateTime local =
    instant.atZone(vietnam);

// 2026-12-10T17:00+07:00[Asia/Ho_Chi_Minh]
```

A system with customers in `America/New_York` must not hardcode `-05:00` for every date, because the summer offset differs. Choose `ZoneId` for business calendars subject to DST, then convert deadlines to `Instant` before comparing.

### 9.1. Compare Instants, Persist Zone Metadata for Contracts

A system may store:

```text
source_timestamp_text
parsed_instant_utc
declared_zone_id
resolved_offset
tzdb_version / evaluator_build
parse_policy_version
```

Depending on reproducibility requirements, you may need to pin tzdb build/config. Java’s tzdb can be updated when governments change timezone laws; a deadline recomputed under a newer tzdb may differ. Even though stored timeline Instants are immutable, **future calendar interpretations** sometimes must be versioned.

## 10. DST Gap: Local Wall-Clock Time That Does Not Exist

In many regions observing DST, clocks spring forward by one hour. For example, in `America/New_York` in 2026, the transition to daylight saving time occurs on **2026-03-08**: local time `02:30` falls inside a **gap**.

```java
ZoneId ny = ZoneId.of(
    "America/New_York"
);
LocalDateTime missingLocal =
    LocalDateTime.of(
        2026,3,8,2,30
    );

List<ZoneOffset> offsets =
    ny.getRules().getValidOffsets(missingLocal);

// offsets.size() == 0: local time does not exist.
```

If you call `missingLocal.atZone(ny)`, Java adjusts the gap according to its default rule **without necessarily throwing an error**. For a source schedule stating “must emit at 02:30”, silently shifting to 03:30 can break SLA interpretation. You need an explicit policy—**reject**, **shift forward**, or **use alternative schedule**—recorded as `DST_GAP_RESOLUTION`.

### 10.1. Resolving Local Time Strictly

```java
static Instant requireUnambiguous(
    LocalDateTime local,ZoneId zone
) {
    List<ZoneOffset> offsets =
        zone.getRules().getValidOffsets(local);

    if (offsets.size()!=1) {
        throw new IllegalArgumentException(
            offsets.isEmpty()
                ? "DST_GAP_LOCAL_TIME"
                : "DST_OVERLAP_AMBIGUOUS_TIME"
        );
    }
    return local.atOffset(
        offsets.get(0)
    ).toInstant();
}
```

This is a **fail-closed policy whenever there is not exactly one valid offset**. For systems that must support ambiguous local times, there must be an **explicit selected offset/fold policy** or source timestamps already carrying offsets.

## 11. DST Overlap: One Local Wall-Clock Time Maps to Two Instants

When falling back to standard time, one hour on the wall clock occurs twice. For instance, New York on **2026-11-01 at 01:30** can correspond to two offsets:

```java
ZoneId ny = ZoneId.of("America/New_York");

LocalDateTime ambiguous =
    LocalDateTime.of(2026,11,1,1,30);

List<ZoneOffset> offsets =
    ny.getRules().getValidOffsets(ambiguous);

// Two valid offsets: -04:00 and -05:00.
```

If a source sends only the text `2026-11-01 01:30:00`, you cannot select the true event Instant **without additional evidence**. Two events occurring one real hour apart can carry identical local clock text.

### 11.1. Never Apply a Default Offset Unrecorded

`atZone(zone)` has a default resolution for overlaps. Using that default silently for event auditing or settlement can:

- invert event ordering;
- create duplicate/missing events in hourly partitions;
- mismeasure latency by ±1 hour;
- misclassify a late event as on-time.

If the source provides an explicit offset (such as `-04:00` or `-05:00`), parse `OffsetDateTime` and call `toInstant()`. Otherwise, return `AMBIGUOUS_LOCAL_TIME` and route to review/policy rather than asserting correctness.

## 12. Business Days, Local Time, and Source Schedules

The `10:15Z` cutoff in the fixture is a fixed Instant. Another contract, however, may state:

> The source delivers data before **17:00 local time on every working day**.

In that case, you cannot simply write:

```java
Instant deadline = previousDeadline.plus(
    Duration.ofDays(1)
);
```

because “working day” is a **calendar** rule excluding weekends/holidays and depending on timezone. You need a versioned **BusinessCalendar**:

```text
calendar_id
zone_id
working_weekdays
holidays
special_close_days
local_cutoff_time
DST_resolution_policy
source_schedule_version
```

### 12.1. Business Calendar Example in Vietnam Time

```java
record BusinessCalendar(
    ZoneId zone,
    Set<DayOfWeek> workingDays,
    Set<LocalDate> holidays,
    LocalTime cutoff
) {
    BusinessCalendar {
        workingDays = Set.copyOf(workingDays);
        holidays = Set.copyOf(holidays);
    }

    boolean isWorkingDay(LocalDate date) {
        return workingDays.contains(
            date.getDayOfWeek()
        ) && !holidays.contains(date);
    }

    Instant cutoffAt(LocalDate day) {
        if (!isWorkingDay(day)) {
            throw new IllegalArgumentException(
                "NOT_A_WORKING_DAY"
            );
        }
        LocalDateTime local = day.atTime(cutoff);
        return requireUnambiguous(
            local,zone
        );
    }
}
```

Example with `Asia/Ho_Chi_Minh` and a 17:00 cutoff:

```java
BusinessCalendar cal = new BusinessCalendar(
    ZoneId.of("Asia/Ho_Chi_Minh"),
    Set.of(
        DayOfWeek.MONDAY,DayOfWeek.TUESDAY,
        DayOfWeek.WEDNESDAY,DayOfWeek.THURSDAY,
        DayOfWeek.FRIDAY
    ),
    Set.of(), // fixture declares no holidays
    LocalTime.of(17,0)
);

Instant cutoff = cal.cutoffAt(
    LocalDate.of(2026,12,10)
);
// 2026-12-10T10:00:00Z
```

**Real holiday calendars must be verified by the source/business owner**; leaving `holidays` empty in an example does **not** mean every weekday in a year is operationally valid. If a source follows custom fiscal calendars or DST regions, pin the calendar version and local-timestamp resolution rule.

### 12.2. Calendar-Day vs 24-Hour Duration

`zoned.plusDays(1)` means the same wall-clock hour on **the next calendar day** (subject to DST rules); `zoned.plusHours(24)` adds 24 elapsed hours on the timeline. Around DST transitions, the two results differ. Choose **`Period`/calendar arithmetic** for calendars, and **`Duration`** for elapsed latency/timeouts.

## 13. Why Must Clock Be Injected?

Hard-to-test code:

```java
static boolean isFuture(Instant eventAt) {
    return eventAt.isAfter(
        Instant.now()
    );
}
```

This depends on the host machine, environment clock/timezone, and thread scheduling timing. Tests with `eventAt` close to “now” become flaky; a few hundred milliseconds of CI slowdown can flip the result.

A testable version:

```java
static boolean isFuture(
    Instant eventAt,
    Clock clock,
    Duration allowance
) {
    Instant asOf = Instant.now(clock);
    return eventAt.isAfter(
        asOf.plus(allowance)
    );
}
```

In production:

```java
Clock prodClock = Clock.systemUTC();
```

In tests:

```java
Clock testClock = Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
```

### 13.1. Better Yet: Capture as-of Once

If an evaluation run lasts 5 minutes, calling `clock.instant()` inside each rule gives different “now” values. To evaluate consistently against one population:

```java
Instant asOf = clock.instant();

EvaluationContext context = new EvaluationContext(
    sourceSnapshotId,
    window,
    sourceCutoff,
    asOf,
    ...
);
```

Pass `context.asOf()` to **all** rules. A subsequent run can take a new as-of, but it requires a **new run/revision identity** rather than overwriting prior results.

## 14. Clock.fixed, Clock.offset, Clock.tick, Clock.systemUTC

| Clock | Role | Risks / Caveats |
|---|---|---|
| `Clock.systemUTC()` | Default clock in production | Subject to host clock adjustments; does not replace NTP monitoring |
| `Clock.fixed(instant,zone)` | Pins exact “now” for unit tests | Does not advance while code runs |
| `Clock.offset(base,duration)` | Intentionally simulates future/past | Only shifts the base clock; does not alter event evidence |
| `Clock.tick(base,duration)` | Reads clock truncated to a chosen resolution | Can truncate/shift boundaries; avoid for critical timestamps |
| Custom `Clock` | Test clock that advances step by step | Needs thread safety and invariant checks |

### 14.1. Testing Boundaries with a Fixed Clock

```java
Clock now = Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
Instant asOf = now.instant();
Duration allowedFuture = Duration.ofSeconds(60);

boolean onBoundary = !Instant.parse(
    "2026-12-10T10:21:00Z"
).isAfter(asOf.plus(allowedFuture)); // true

boolean tooFuture = Instant.parse(
    "2026-12-10T10:21:00.000000001Z"
).isAfter(asOf.plus(allowedFuture)); // true
```

No `Thread.sleep` is needed to reach a boundary; construct a fixed clock directly at the exact point under test.

### 14.2. Testing a Shifted as-of with offset

```java
Clock base = Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
Clock plusFiveMinutes = Clock.offset(
    base,Duration.ofMinutes(5)
);

Instant now1 = base.instant();          // 10:20Z
Instant now2 = plusFiveMinutes.instant(); // 10:25Z
```

E005 has eventAt 10:23Z: relative to as-of 10:20 and a 60s tolerance it is **future**, whereas relative to as-of 10:25 it is **no longer future**. However, E005 remains outside business window `[10:00,10:10)`; moreover, you **must not mutate the historical observation at as-of 10:20** simply because a re-check ran 5 minutes later.

### 14.3. When Is a MutableClock Actually Needed?

A multi-step workflow test (before cutoff, at cutoff, after cutoff) might use a custom mutable clock, provided it enforces:

- thread-safe updates to `Instant` state, e.g. via `AtomicReference<Instant>`;
- `withZone` preserving semantics;
- consistent `getZone` and `instant` implementations;
- no accidental sharing of a mutable clock across parallel tests;
- never confusing “clock advancing” with source watermark or manifest finality advancing.

For most unit tests, **creating a few distinct `Clock.fixed` instances is simpler and safer**.

## 15. Never Use System.nanoTime as an Event Timestamp

`System.nanoTime()` is designed for **measuring internal elapsed duration within a JVM process**, with no stable UTC origin; never serialize it as `eventAt`. Example:

```java
long started = System.nanoTime();
try {
    runQualityEvaluation();
} finally {
    long elapsed = System.nanoTime()-started;
    System.out.println(
        "elapsedNanos="+elapsed
    );
}
```

Internal runtime/timeout measurement should prefer monotonic timing where available, whereas **deadlines/receivedAt/source timelines** require a clock anchored to a calibrated time source with provenance. `Instant.now()` relies on the wall clock and can jump on clock sync; do not subtract two wall-clock timestamps for strict monotonic performance measurement if the host applies clock adjustments.

## 16. Separating Event-Time Quality from Received-Time Quality

One record can have a valid `eventAt` inside the window while `receivedAt` misses the cutoff; another can have an on-time `receivedAt` while `eventAt` is invalid.

Fixture:

- **E009**: valid eventAt 10:04Z; receivedAt 10:17Z, past the 10:15Z cutoff with 13m lag.
- **E005**: receivedAt 10:12Z, before cutoff; yet eventAt 10:23Z is outside the window and future relative to as-of 10:20Z.
- **E010**: eventAt 10:05Z inside the window; receivedAt 10:01Z, lag -4m, exceeding the 30s skew tolerance.
- **E006**: valid receivedAt 10:12Z, yet eventAt is missing; true lag cannot be measured.

**A single `receivedAt<=cutoff` flag is insufficient.** You need at minimum event presence, event-time window membership, future sanity, receipt cutoff, and conditional latency/skew.

### 16.1. Negative Latency Can Have Multiple Root Causes

- Producer/receiver clock skew.
- Incorrect timezone parsing (treating local time as UTC).
- Timestamp actually represents “scheduledAt” rather than eventAt.
- Out-of-order event generation or batch replay.
- Timestamp-emitting host synced to a different clock source.
- Contract changed field semantics without updating the schema.

Never clamp `lag<0` to 0 just to make a dashboard look clean. Record a **negative-lag/skew metric**, preserve raw timestamps and source timezone, and investigate with producer/NTP owners.

## 17. Dependent Temporal Rule Set

This lesson defines **five rules** executed per observed event:

| Rule ID | PASS | FAIL | NOT_APPLICABLE |
|---|---|---|---|
| `event_time.present` | `eventAt!=null` | E006 | No N/A |
| `event_time.in_window` | `start<=eventAt<end` | E005,E007,E008 | E006 because eventAt is absent |
| `event_time.not_future` | `eventAt<=asOf+60s` | E005 | E006 |
| `receipt.before_cutoff` | `receivedAt<=cutoff` | E009 | No N/A when receivedAt is required |
| `receipt.lag_within_range` | `-30s<=lag<=5min` | E009,E010 | E005–E008 because time is missing/out-of-window |

**Dependency ordering:** The lag rule **only applies when `eventAt` lies inside the business window**. Do not emit an extra “skew FAIL” for E005 when its source timestamp is already out of scope; the causes are already captured as `EVENT_OUTSIDE_WINDOW` and `FUTURE_EVENT_TIME`. Other systems may track skew anomalies separately across all non-null timestamps, provided that is a **separate metric/rule** and not conflated with this lesson’s conditional lag rule.

### 17.1. Truth Matrix on the Fixture

| Event | Present | In window | Not future | Before cutoff | Lag range | Decision |
|---|---|---|---|---|---|---|
| E001 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E002 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E003 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E004 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E005 | PASS | **FAIL** | **FAIL** | PASS | N/A | QUARANTINED |
| E006 | **FAIL** | N/A | N/A | PASS | N/A | QUARANTINED |
| E007 | PASS | **FAIL** | PASS | PASS | N/A | QUARANTINED |
| E008 | PASS | **FAIL** | PASS | PASS | N/A | QUARANTINED |
| E009 | PASS | PASS | PASS | **FAIL** | **FAIL** | QUARANTINED |
| E010 | PASS | PASS | PASS | PASS | **FAIL** | QUARANTINED |

Totals:

```text
rule observations = 10 x 5 = 50
PASS              = 36
FAIL              = 8
NOT_APPLICABLE    = 6
UNKNOWN           = 0
ERROR             = 0

unique accepted events     = 4
unique quarantined events  = 6
rule violation occurrences = 8
```

### 17.2. N/A Does Not Mean PASS

`receipt.lag_within_range` returns N/A for E006 because `eventAt` is missing. That does not validate E006: `event_time.present` already FAILED. Likewise, E005 has lag N/A while **two other rules FAIL**. If policy requires measuring latency even on outside-window data, create a **separate** rule and denominator so interpretation remains clear.

## 18. Distinguishing UNKNOWN, ERROR, NOT_APPLICABLE, and FAIL

A trustworthy temporal evaluation design:

```text
PASS:
  enough trusted evidence → condition holds

FAIL:
  enough trusted evidence → condition violated

NOT_APPLICABLE:
  known predicate says the rule does not apply

UNKNOWN:
  applicability/semantics not provable
  (e.g. source timezone undocumented)

ERROR:
  evaluator/connector/parse process fails;
  trusted measurement cannot complete
```

Examples:

- SQL/Java NULL event time on a **required** field → `FAIL/MISSING_EVENT_TIME`.
- Source sends a local datetime without zone when the contract requires a zone → `UNKNOWN_TIMEZONE` or parse contract failure per policy, **never assume UTC**.
- Calendar rule requires holiday table v3, which failed to load → `UNKNOWN/ERROR` with missing-reference evidence.
- Latency rule is proven inapplicable because event time is outside the business window → `NOT_APPLICABLE`; **never** treat as PASS.
- Parsing throws `DateTimeParseException` → report parse error, preserve raw evidence; **never substitute now**.
- Collector did not run → `MISSING_MEASUREMENT`, not 0 bad events.

`MeasurementStatus.FINAL` is distinct from `Outcome.PASS`. You can have **FINAL measurement, FAIL outcome**—meaning evaluation completed cleanly and proved the data violated the rule.

## 19. EvaluationContext for a Temporal Check Run

Minimum context fields:

```text
run_id
source_snapshot_id
tenant_id,source_system
event_window [startInclusive,endExclusive)
source_cutoff
evaluation_as_of
source_manifest_id and verified/closed state
source_schedule_version
rule_set_version
timestamp_parse_policy_version
timezone/tzdb policy version
reference_calendar_version
latency_future_skew thresholds
evaluator_build/code revision
evidence_ref and owner
consumer_policy_version
```

**Never re-read `now` inside individual rules.** Use a single `asOf` captured from `Clock` when constructing the context; results are then reproducible given identical inputs and versions.

### 19.1. Clock Injected at Context Creation

```java
record EvaluationContext(
    String runId,
    Instant asOf,
    Instant sourceCutoff,
    ZoneId sourceZone,
    String ruleVersion
) {}

static EvaluationContext openRun(
    Clock clock, String runId
) {
    return new EvaluationContext(
        runId,
        clock.instant(),
        Instant.parse("2026-12-10T10:15:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"),
        "time-rules-v1"
    );
}
```

This snippet is a sketch; the complete program below includes the business window, thresholds, manifest, and preconditions. In production, persist an **immutable context manifest** along with hash/evaluator build for replay.

## 20. Auditable Result Schema

A per-event result:

```text
run_id
source_snapshot_id
tenant/source/event_id
rule_id,rule_version
event_window,cutoff,as_of
measurement_status
outcome
reason_code
observed_value_type and unit (if allowed)
evidence_ref/digest
evaluated_at
```

Example for event E009:

```json
{
  "schema_version": "dq.time.result.v1",
  "run_id": "dq-time-W0-v1",
  "source_snapshot_id": "source-W0-v1",
  "event_id": "E009",
  "rule_id": "receipt.before_cutoff",
  "rule_version": "time-rules-v1",
  "as_of": "2026-12-10T10:20:00Z",
  "cutoff": "2026-12-10T10:15:00Z",
  "measurement_status": "FINAL",
  "outcome": "FAIL",
  "reason_code": "LATE_RECEIPT",
  "evidence_ref": "restricted://demo/time/E009"
}
```

This JSON is illustrative; the evidence URI does not exist. Do not include raw PII in error messages. When multiple rules FAIL on E009, store **two CheckResult records** and one **RowDecision** rather than collapsing them crudely into a single `invalid=true` flag.

## 21. Java 17: Complete Program with Clock.fixed and Five Rules

This section is structured as a **single standalone file** `TemporalQualityDemo.java` using only JDK 17; no external dependencies or database are needed. The fixture uses `Clock.fixed`, produces typed results, rollup counts, source completeness, row decisions, accepted-only facts, and a consumer gate. Names and numbers match the tables in this lesson.

Components:

- `TimeWindow` with half-open bounds.
- `TimePolicy` with min/max lag and future allowance.
- `SourceManifest` holding independent expected unique counts.
- `EvaluationContext` with `asOf` captured from an injected `Clock`.
- `TemporalEvent` with nullable `eventAt` and required `receivedAt`.
- `CheckResult` with outcome/status/reason/evidence.
- `RowDecision`/`SourceMetric`/`Fact`/`ConsumerGate`.
- Four accepted facts totaling **10,000 VND**, yet Finance still reports `BLOCK`.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class TemporalQualityDemo {

    enum Rule {
        EVENT_PRESENT,
        EVENT_IN_WINDOW,
        EVENT_NOT_FUTURE,
        RECEIVED_BEFORE_CUTOFF,
        LAG_WITHIN_RANGE
    }

    enum Outcome {
        PASS, FAIL, NOT_APPLICABLE,
        UNKNOWN, ERROR
    }

    enum MeasurementStatus {
        FINAL, PROVISIONAL,
        MISSING_MEASUREMENT,
        UNTRUSTED_EVIDENCE
    }

    enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }

    enum Readiness {
        READY, BLOCK, UNKNOWN
    }

    record TimeWindow(
        Instant startInclusive,
        Instant endExclusive
    ) {
        TimeWindow {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);
            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                    "INVALID_WINDOW"
                );
            }
        }

        boolean contains(Instant eventAt) {
            return eventAt != null
                && !eventAt.isBefore(startInclusive)
                && eventAt.isBefore(endExclusive);
        }
    }

    record TimePolicy(
        Duration maxPositiveLag,
        Duration earlySkewTolerance,
        Duration futureAllowance
    ) {
        TimePolicy {
            Objects.requireNonNull(maxPositiveLag);
            Objects.requireNonNull(earlySkewTolerance);
            Objects.requireNonNull(futureAllowance);
            if (maxPositiveLag.isNegative()
                || earlySkewTolerance.isNegative()
                || futureAllowance.isNegative()) {
                throw new IllegalArgumentException(
                    "NEGATIVE_POLICY_TOLERANCE"
                );
            }
        }

        Duration minimumAllowedLag() {
            return earlySkewTolerance.negated();
        }

        boolean lagWithin(Instant eventAt,
                          Instant receivedAt) {
            Duration lag = Duration.between(
                eventAt,receivedAt
            );
            return lag.compareTo(minimumAllowedLag())>=0
                && lag.compareTo(maxPositiveLag)<=0;
        }
    }

    record SourceManifest(
        String manifestRef,
        Map<String,Integer> expectedByPartition,
        boolean closed,
        boolean verified
    ) {
        SourceManifest {
            requireText(manifestRef,"manifestRef");
            expectedByPartition =
                Map.copyOf(expectedByPartition);

            for (var entry :
                expectedByPartition.entrySet()) {
                requireText(entry.getKey(),"partition ID");
                if (entry.getValue()<0) {
                    throw new IllegalArgumentException(
                        "NEGATIVE_EXPECTED_COUNT"
                    );
                }
            }
        }

        long expectedUnique() {
            return expectedByPartition.values()
                .stream()
                .mapToLong(Integer::longValue)
                .sum();
        }
    }

    record EvaluationContext(
        String runId,
        String sourceSnapshotId,
        String tenantId,
        String sourceSystem,
        TimeWindow window,
        Instant sourceCutoff,
        Instant asOf,
        ZoneId sourceZone,
        String sourceScheduleVersion,
        String timestampPolicyVersion,
        String ruleSetVersion,
        SourceManifest manifest,
        TimePolicy policy
    ) {
        EvaluationContext {
            requireText(runId,"runId");
            requireText(
                sourceSnapshotId,"sourceSnapshotId"
            );
            requireText(tenantId,"tenantId");
            requireText(sourceSystem,"sourceSystem");
            requireText(
                sourceScheduleVersion,
                "sourceScheduleVersion"
            );
            requireText(
                timestampPolicyVersion,
                "timestampPolicyVersion"
            );
            requireText(ruleSetVersion,"ruleSetVersion");

            Objects.requireNonNull(window);
            Objects.requireNonNull(sourceCutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(sourceZone);
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(policy);

            if (sourceCutoff.isBefore(
                    window.endExclusive())
                || asOf.isBefore(sourceCutoff)) {
                throw new IllegalArgumentException(
                    "INVALID_SOURCE_TIMELINE"
                );
            }
        }
    }

    record TemporalEvent(
        String eventId,
        String tenantId,
        String sourceSystem,
        String partitionId,
        Instant eventAt,
        Instant receivedAt,
        String businessKey,
        long amountMinor,
        String currencyCode
    ) {
        TemporalEvent {
            requireText(eventId,"eventId");
            requireText(tenantId,"tenantId");
            requireText(sourceSystem,"sourceSystem");
            requireText(partitionId,"partitionId");
            requireText(businessKey,"businessKey");
            requireText(currencyCode,"currencyCode");
            Objects.requireNonNull(receivedAt);
        }
    }

    record CheckResult(
        String runId,
        String sourceSnapshotId,
        String eventId,
        Rule rule,
        Outcome outcome,
        MeasurementStatus measurementStatus,
        String reasonCode,
        String evidenceRef,
        Instant evaluatedAsOf
    ) {
        CheckResult {
            requireText(runId,"result run");
            requireText(
                sourceSnapshotId,"result snapshot"
            );
            requireText(eventId,"result event");
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurementStatus);
            Objects.requireNonNull(evaluatedAsOf);
            requireText(evidenceRef,"evidenceRef");

            if (outcome==Outcome.PASS
                && measurementStatus
                   !=MeasurementStatus.FINAL) {
                throw new IllegalArgumentException(
                    "PASS_WITH_NONFINAL_MEASUREMENT"
                );
            }
            if ((outcome==Outcome.FAIL
                || outcome==Outcome.UNKNOWN
                || outcome==Outcome.ERROR)
                && (reasonCode==null
                    || reasonCode.isBlank())) {
                throw new IllegalArgumentException(
                    "MISSING_REASON_FOR_NONPASS"
                );
            }
        }
    }

    record RuleCount(
        long pass,
        long fail,
        long notApplicable,
        long unknown,
        long error
    ) {
        long total() {
            return pass+fail+notApplicable+unknown+error;
        }
    }

    record SourceMetric(
        long expectedUnique,
        long observedAsOf,
        long observedByCutoff,
        Map<String,Long> observedByPartition,
        Map<String,Long> onTimeByPartition,
        MeasurementStatus measurementStatus,
        Outcome outcome,
        String reasonCode
    ) {
        SourceMetric {
            observedByPartition =
                Map.copyOf(observedByPartition);
            onTimeByPartition =
                Map.copyOf(onTimeByPartition);
        }
    }

    record RowDecision(
        String eventId,
        Disposition disposition,
        List<String> reasons
    ) {
        RowDecision {
            reasons=List.copyOf(reasons);
        }
    }

    record Fact(
        String sourceSnapshotId,
        String eventId,
        Instant eventAt,
        long amountMinor,
        String currencyCode
    ) {}

    record Parity(
        boolean exact,
        List<String> differences,
        long acceptedAmountMinor
    ) {
        Parity {
            differences=List.copyOf(differences);
        }
    }

    record ConsumerGate(
        Readiness readiness,
        List<String> reasons
    ) {
        ConsumerGate {
            reasons=List.copyOf(reasons);
        }
    }

    static void requireText(String value,String label) {
        if (value==null || value.isBlank()) {
            throw new IllegalArgumentException(
                "MISSING_"+label
            );
        }
    }

    static void check(boolean ok,String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static Instant t(String utc) {
        return Instant.parse(
            "2026-12-10T"+utc+"Z"
        );
    }

    static EvaluationContext context(Clock clock,
                                     String runId) {
        return new EvaluationContext(
            runId,
            "source-W0-v1",
            "T1","ORDER_API",
            new TimeWindow(
                t("10:00:00"),t("10:10:00")
            ),
            t("10:15:00"),
            clock.instant(),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            "order-api-schedule-v1",
            "ISO_OFFSET_DATETIME_v1",
            "time-rules-v1",
            new SourceManifest(
                "manifest-W0-v1",
                Map.of("P0",6,"P1",6),
                true,true
            ),
            new TimePolicy(
                Duration.ofMinutes(5),
                Duration.ofSeconds(30),
                Duration.ofSeconds(60)
            )
        );
    }

    static List<TemporalEvent> fixture() {
        List<TemporalEvent> data =
            new ArrayList<>();
        String[] eventTimes = {
            "10:00:00","10:01:00",
            "10:03:00","10:08:00",
            "10:23:00",null,
            "09:59:00","10:10:00",
            "10:04:00","10:05:00"
        };
        String[] arrivalTimes = {
            "10:00:30","10:02:10",
            "10:03:15","10:09:00",
            "10:12:00","10:12:00",
            "10:12:00","10:12:00",
            "10:17:00","10:01:00"
        };

        for (int i=0;i<10;i++) {
            int n=i+1;
            String id=String.format(
                java.util.Locale.ROOT,"E%03d",n
            );
            String business=String.format(
                java.util.Locale.ROOT,"O%03d",n
            );
            data.add(new TemporalEvent(
                id,"T1","ORDER_API",
                n<=6?"P0":"P1",
                eventTimes[i]==null
                    ? null:t(eventTimes[i]),
                t(arrivalTimes[i]),
                business,n*1000L,"VND"
            ));
        }
        return List.copyOf(data);
    }

    static void validateInput(
        EvaluationContext ctx,
        List<TemporalEvent> events
    ) {
        Set<String> identities=new HashSet<>();
        for (TemporalEvent e : events) {
            check(ctx.tenantId().equals(e.tenantId())
                && ctx.sourceSystem().equals(
                    e.sourceSystem()),
                "CONTEXT_NAMESPACE_MISMATCH");
            check(identities.add(e.eventId()),
                "DUPLICATE_SOURCE_EVENT_ID");
            check(!e.receivedAt().isAfter(ctx.asOf()),
                "RECEIPT_AFTER_EVALUATION_AS_OF");
        }
    }

    static CheckResult result(
        EvaluationContext ctx,
        TemporalEvent e,Rule rule,
        Outcome outcome,String reason
    ) {
        return new CheckResult(
            ctx.runId(),ctx.sourceSnapshotId(),
            e.eventId(),rule,outcome,
            MeasurementStatus.FINAL,reason,
            "restricted://demo/time/"+e.eventId(),
            ctx.asOf()
        );
    }

    static List<CheckResult> evaluate(
        EvaluationContext ctx,
        List<TemporalEvent> events
    ) {
        validateInput(ctx,events);
        List<CheckResult> results =
            new ArrayList<>();

        for (TemporalEvent e : events) {
            Instant eventAt=e.eventAt();
            boolean present=eventAt!=null;

            // Rule 1: timestamp required.
            results.add(result(
                ctx,e,Rule.EVENT_PRESENT,
                present?Outcome.PASS:Outcome.FAIL,
                present?null:"MISSING_EVENT_TIME"
            ));

            // Rule 2: half-open source event window.
            if (!present) {
                results.add(result(
                    ctx,e,Rule.EVENT_IN_WINDOW,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                boolean inside =
                    ctx.window().contains(eventAt);
                results.add(result(
                    ctx,e,Rule.EVENT_IN_WINDOW,
                    inside?Outcome.PASS:Outcome.FAIL,
                    inside?null:"EVENT_OUTSIDE_WINDOW"
                ));
            }

            // Rule 3: future tolerance from injected
            // evaluation as-of, not Instant.now().
            if (!present) {
                results.add(result(
                    ctx,e,Rule.EVENT_NOT_FUTURE,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                boolean notFuture = !eventAt.isAfter(
                    ctx.asOf().plus(
                        ctx.policy().futureAllowance()
                    )
                );
                results.add(result(
                    ctx,e,Rule.EVENT_NOT_FUTURE,
                    notFuture?Outcome.PASS:Outcome.FAIL,
                    notFuture?null:"FUTURE_EVENT_TIME"
                ));
            }

            // Rule 4: on-time receipt through cutoff.
            boolean onTime = !e.receivedAt().isAfter(
                ctx.sourceCutoff()
            );
            results.add(result(
                ctx,e,Rule.RECEIVED_BEFORE_CUTOFF,
                onTime?Outcome.PASS:Outcome.FAIL,
                onTime?null:"LATE_RECEIPT"
            ));

            // Rule 5: latency only for valid-window
            // event times. Do not double-count skew
            // for a fundamentally invalid timestamp.
            if (!ctx.window().contains(eventAt)) {
                results.add(result(
                    ctx,e,Rule.LAG_WITHIN_RANGE,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                Duration lag=Duration.between(
                    eventAt,e.receivedAt()
                );
                boolean valid = lag.compareTo(
                    ctx.policy().minimumAllowedLag()
                )>=0 && lag.compareTo(
                    ctx.policy().maxPositiveLag()
                )<=0;

                String reason = null;
                if (!valid) {
                    reason=lag.isNegative()
                        ? "NEGATIVE_CLOCK_SKEW"
                        : "EVENT_LATENCY_TOO_HIGH";
                }
                results.add(result(
                    ctx,e,Rule.LAG_WITHIN_RANGE,
                    valid?Outcome.PASS:Outcome.FAIL,
                    reason
                ));
            }
        }

        return List.copyOf(results);
    }

    static Map<Rule,RuleCount> rollup(
        List<CheckResult> results
    ) {
        Map<Rule,RuleCount> counts =
            new EnumMap<>(Rule.class);

        for (Rule rule : Rule.values()) {
            long pass=0,fail=0,na=0,unknown=0,error=0;
            for (CheckResult result : results) {
                if (result.rule()!=rule) continue;
                switch(result.outcome()) {
                    case PASS -> pass++;
                    case FAIL -> fail++;
                    case NOT_APPLICABLE -> na++;
                    case UNKNOWN -> unknown++;
                    case ERROR -> error++;
                }
            }
            counts.put(
                rule,new RuleCount(
                    pass,fail,na,unknown,error
                )
            );
        }
        return Map.copyOf(counts);
    }

    static SourceMetric sourceMetric(
        EvaluationContext ctx,
        List<TemporalEvent> events
    ) {
        Map<String,Long> asOfByPart =
            new HashMap<>();
        Map<String,Long> cutoffByPart =
            new HashMap<>();

        for (TemporalEvent e : events) {
            if (!e.receivedAt().isAfter(ctx.asOf())) {
                asOfByPart.merge(
                    e.partitionId(),1L,Long::sum
                );
            }
            if (!e.receivedAt().isAfter(
                    ctx.sourceCutoff())) {
                cutoffByPart.merge(
                    e.partitionId(),1L,Long::sum
                );
            }
        }

        long expected=ctx.manifest().expectedUnique();
        long observed=asOfByPart.values().stream()
            .mapToLong(Long::longValue).sum();
        long onTime=cutoffByPart.values().stream()
            .mapToLong(Long::longValue).sum();

        if (!ctx.manifest().closed()
            || !ctx.manifest().verified()) {
            return new SourceMetric(
                expected,observed,onTime,
                asOfByPart,cutoffByPart,
                MeasurementStatus.UNTRUSTED_EVIDENCE,
                Outcome.UNKNOWN,
                "UNVERIFIED_SOURCE_MANIFEST"
            );
        }

        if (expected==0) {
            return new SourceMetric(
                0,observed,onTime,
                asOfByPart,cutoffByPart,
                MeasurementStatus.FINAL,
                observed==0
                    ? Outcome.NOT_APPLICABLE
                    : Outcome.FAIL,
                observed==0
                    ? "EMPTY_VALID_REQUIRES_POLICY"
                    : "UNEXPECTED_SOURCE_EVENT"
            );
        }

        boolean unexpected=asOfByPart.keySet()
            .stream().anyMatch(
                part -> !ctx.manifest()
                    .expectedByPartition()
                    .containsKey(part)
            );

        boolean eventualMatched=
            ctx.manifest().expectedByPartition()
                .entrySet().stream().allMatch(
                    entry -> asOfByPart.getOrDefault(
                        entry.getKey(),0L
                    )==entry.getValue()
                );

        boolean cutoffMatched=
            ctx.manifest().expectedByPartition()
                .entrySet().stream().allMatch(
                    entry -> cutoffByPart.getOrDefault(
                        entry.getKey(),0L
                    )==entry.getValue()
                );

        boolean pass=!unexpected
            && observed==expected
            && onTime==expected
            && eventualMatched
            && cutoffMatched;

        return new SourceMetric(
            expected,observed,onTime,
            asOfByPart,cutoffByPart,
            MeasurementStatus.FINAL,
            pass?Outcome.PASS:Outcome.FAIL,
            pass?null:"SOURCE_TIME_COVERAGE_GAP"
        );
    }

    static List<RowDecision> decide(
        EvaluationContext ctx,
        List<TemporalEvent> events,
        List<CheckResult> results
    ) {
        Map<String,List<CheckResult>> byEvent =
            results.stream().collect(
                Collectors.groupingBy(
                    CheckResult::eventId
                )
            );

        List<RowDecision> out=new ArrayList<>();
        for (TemporalEvent e : events) {
            List<CheckResult> related=
                byEvent.getOrDefault(
                    e.eventId(),List.of()
                );

            Set<Rule> rules=new HashSet<>();
            boolean failed=false;
            boolean untrusted=false;
            List<String> reasons=new ArrayList<>();

            for (CheckResult c : related) {
                rules.add(c.rule());

                if (!ctx.runId().equals(c.runId())
                    || !ctx.sourceSnapshotId().equals(
                        c.sourceSnapshotId())
                    || !ctx.asOf().equals(
                        c.evaluatedAsOf())) {
                    untrusted=true;
                    reasons.add("RESULT_CONTEXT_MISMATCH");
                }

                if (c.measurementStatus()
                    != MeasurementStatus.FINAL) {
                    untrusted=true;
                    reasons.add("NONFINAL_RESULT");
                }

                if (c.outcome()==Outcome.FAIL) {
                    failed=true;
                    reasons.add(c.reasonCode());
                } else if (
                    c.outcome()==Outcome.UNKNOWN
                    || c.outcome()==Outcome.ERROR) {
                    untrusted=true;
                    reasons.add(c.reasonCode());
                }
            }

            if (related.size()!=Rule.values().length
                || rules.size()!=Rule.values().length) {
                untrusted=true;
                reasons.add("MISSING_REQUIRED_RULE_RESULT");
            }

            Disposition disposition =
                failed
                ? Disposition.QUARANTINED
                : untrusted
                    ? Disposition.PENDING
                    : Disposition.ACCEPTED;

            out.add(new RowDecision(
                e.eventId(),disposition,reasons
            ));
        }
        return List.copyOf(out);
    }

    static List<Fact> acceptedFacts(
        EvaluationContext ctx,
        List<TemporalEvent> events,
        List<RowDecision> decisions
    ) {
        Map<String,TemporalEvent> eventById =
            events.stream().collect(
                Collectors.toMap(
                    TemporalEvent::eventId,e -> e
                )
            );
        Set<String> acceptedIds=
            decisions.stream()
                .filter(d->d.disposition()
                    ==Disposition.ACCEPTED)
                .map(RowDecision::eventId)
                .collect(Collectors.toSet());

        List<Fact> facts=new ArrayList<>();
        for (TemporalEvent e : events) {
            if (!acceptedIds.contains(e.eventId()))
                continue;
            if (e.eventAt()==null
                || !ctx.window().contains(e.eventAt())) {
                throw new IllegalStateException(
                    "INVALID_ACCEPTED_EVENT_TIME"
                );
            }
            facts.add(new Fact(
                ctx.sourceSnapshotId(),e.eventId(),
                e.eventAt(),e.amountMinor(),
                e.currencyCode()
            ));
        }

        if (eventById.size()!=events.size()) {
            throw new IllegalStateException(
                "DUPLICATE_EVENT_ID"
            );
        }
        return List.copyOf(facts);
    }

    static Parity parity(
        EvaluationContext ctx,
        List<TemporalEvent> events,
        List<RowDecision> decisions,
        List<Fact> facts
    ) {
        Map<String,TemporalEvent> raw=events.stream()
            .collect(Collectors.toMap(
                TemporalEvent::eventId,e -> e
            ));

        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(RowDecision::eventId)
            .collect(Collectors.toSet());

        Map<String,Fact> actual=new TreeMap<>();
        List<String> issues=new ArrayList<>();

        for (Fact f : facts) {
            if (actual.putIfAbsent(
                f.eventId(),f)!=null) {
                issues.add(
                    "DUPLICATE_FACT:"+f.eventId()
                );
            }
        }

        for (String id : accepted) {
            Fact f=actual.get(id);
            TemporalEvent e=raw.get(id);

            if (f==null || e==null) {
                issues.add("MISSING_FACT:"+id);
            } else if (!ctx.sourceSnapshotId().equals(
                    f.sourceSnapshotId())
                || !Objects.equals(
                    e.eventAt(),f.eventAt())
                || e.amountMinor()!=f.amountMinor()
                || !e.currencyCode().equals(
                    f.currencyCode())) {
                issues.add("FACT_VALUE_MISMATCH:"+id);
            }
        }

        for (Fact f : facts) {
            if (!accepted.contains(f.eventId())) {
                issues.add("EXTRA_FACT:"+f.eventId());
            }
        }

        long sum=0L;
        for (Fact f : facts) {
            sum=Math.addExact(
                sum,f.amountMinor()
            );
        }
        return new Parity(
            issues.isEmpty(),issues,sum
        );
    }

    static ConsumerGate financeGate(
        SourceMetric source,
        List<RowDecision> decisions,
        Parity parity
    ) {
        List<String> reasons=new ArrayList<>();
        boolean unknown=false;

        if (source.measurementStatus()
            !=MeasurementStatus.FINAL
            || source.outcome()==Outcome.UNKNOWN) {
            unknown=true;
        } else if (source.outcome()!=Outcome.PASS) {
            reasons.add(
                "SOURCE_ON_TIME_OR_EVENTUAL_INCOMPLETE"
            );
        }

        if (decisions.stream().anyMatch(
            d->d.disposition()
                ==Disposition.QUARANTINED)) {
            reasons.add("CRITICAL_TEMPORAL_RULE_FAILURE");
        }

        if (decisions.stream().anyMatch(
            d->d.disposition()==Disposition.PENDING)) {
            unknown=true;
        }

        if (!parity.exact()) {
            reasons.add(
                "ACCEPTED_FACT_PARITY_FAILURE"
            );
        }

        if (unknown) {
            reasons.add(
                "UNTRUSTED_OR_PENDING_MEASUREMENT"
            );
        }

        Readiness readiness=!reasons.isEmpty()
            && (reasons.stream().anyMatch(
                r->!r.equals(
                    "UNTRUSTED_OR_PENDING_MEASUREMENT"
                )))
            ? Readiness.BLOCK
            : unknown
                ? Readiness.UNKNOWN
                : Readiness.READY;

        return new ConsumerGate(
            readiness,reasons
        );
    }

    static void dstAssertions() {
        ZoneId ny=ZoneId.of(
            "America/New_York"
        );
        ZoneRules rules=ny.getRules();

        LocalDateTime gap=
            LocalDateTime.of(
                2026,3,8,2,30
            );
        LocalDateTime overlap=
            LocalDateTime.of(
                2026,11,1,1,30
            );

        check(
            rules.getValidOffsets(gap).isEmpty(),
            "NY DST gap 2026-03-08T02:30"
        );
        check(
            rules.getValidOffsets(overlap).size()==2,
            "NY DST overlap 2026-11-01T01:30"
        );
    }

    public static void main(String[] args) {
        Clock fixed=Clock.fixed(
            t("10:20:00"),
            ZoneOffset.UTC
        );
        EvaluationContext ctx=context(
            fixed,"dq-time-W0-v1"
        );
        List<TemporalEvent> data=fixture();

        check(data.size()==10,
            "ten unique observed events");

        List<CheckResult> observations=
            evaluate(ctx,data);
        check(observations.size()==50,
            "5 rules x 10 source event IDs");

        Map<Rule,RuleCount> ruleCounts=
            rollup(observations);

        check(
            ruleCounts.get(Rule.EVENT_PRESENT)
                .pass()==9
            && ruleCounts.get(Rule.EVENT_PRESENT)
                .fail()==1,
            "eventAt presence 9/1"
        );
        check(
            ruleCounts.get(Rule.EVENT_IN_WINDOW)
                .pass()==6
            && ruleCounts.get(Rule.EVENT_IN_WINDOW)
                .fail()==3
            && ruleCounts.get(Rule.EVENT_IN_WINDOW)
                .notApplicable()==1,
            "window 6/3/1"
        );
        check(
            ruleCounts.get(Rule.EVENT_NOT_FUTURE)
                .pass()==8
            && ruleCounts.get(Rule.EVENT_NOT_FUTURE)
                .fail()==1
            && ruleCounts.get(Rule.EVENT_NOT_FUTURE)
                .notApplicable()==1,
            "future 8/1/1"
        );
        check(
            ruleCounts.get(Rule.RECEIVED_BEFORE_CUTOFF)
                .pass()==9
            && ruleCounts.get(Rule.RECEIVED_BEFORE_CUTOFF)
                .fail()==1,
            "cutoff 9/1"
        );
        check(
            ruleCounts.get(Rule.LAG_WITHIN_RANGE)
                .pass()==4
            && ruleCounts.get(Rule.LAG_WITHIN_RANGE)
                .fail()==2
            && ruleCounts.get(Rule.LAG_WITHIN_RANGE)
                .notApplicable()==4,
            "lag 4/2/4"
        );

        long pass=observations.stream()
            .filter(x->x.outcome()==Outcome.PASS)
            .count();
        long fail=observations.stream()
            .filter(x->x.outcome()==Outcome.FAIL)
            .count();
        long na=observations.stream()
            .filter(x->x.outcome()
                ==Outcome.NOT_APPLICABLE)
            .count();

        check(pass==36 && fail==8 && na==6,
            "36 PASS + 8 FAIL + 6 NA = 50");

        SourceMetric source=sourceMetric(
            ctx,data
        );
        check(
            source.expectedUnique()==12
            && source.observedAsOf()==10
            && source.observedByCutoff()==9
            && source.outcome()==Outcome.FAIL,
            "12 expected,10 eventual,9 ontime"
        );
        check(
            source.observedByPartition()
                .get("P0")==6L
            && source.observedByPartition()
                .get("P1")==4L
            && source.onTimeByPartition()
                .get("P1")==3L,
            "source partition counts"
        );

        List<RowDecision> decisions=decide(
            ctx,data,observations
        );
        List<String> acceptedIds=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(RowDecision::eventId)
            .toList();

        long quarantined=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.QUARANTINED)
            .count();

        check(
            acceptedIds.equals(List.of(
                "E001","E002","E003","E004"
            )) && quarantined==6,
            "4 accepted/6 quarantined"
        );

        List<Fact> facts=acceptedFacts(
            ctx,data,decisions
        );
        Parity exact=parity(
            ctx,data,decisions,facts
        );
        check(
            facts.size()==4
            && exact.exact()
            && exact.acceptedAmountMinor()==10000,
            "4 accepted facts / 10000 VND"
        );

        ConsumerGate finance=financeGate(
            source,decisions,exact
        );
        check(
            finance.readiness()==Readiness.BLOCK,
            "full source Finance readiness BLOCK"
        );

        // Fixed clock tests include exact boundaries.
        check(
            ctx.window().contains(t("10:00:00"))
            && !ctx.window().contains(t("10:10:00")),
            "half-open window"
        );

        Duration maxLag=
            ctx.policy().maxPositiveLag();
        check(
            Duration.ofMinutes(5).compareTo(maxLag)==0,
            "lag equality at 5m is allowed"
        );
        check(
            Duration.ofSeconds(-30).compareTo(
                ctx.policy().minimumAllowedLag()
            )==0,
            "negative skew equality at -30s"
        );

        Clock shifted=Clock.offset(
            fixed,Duration.ofMinutes(5)
        );
        EvaluationContext later=context(
            shifted,"dq-time-W0-revision-v2"
        );
        check(
            later.asOf().equals(t("10:25:00"))
            && !t("10:23:00").isAfter(
                later.asOf().plus(
                    later.policy().futureAllowance()
                )
            ),
            "as-of shift changes future judgement"
        );

        dstAssertions();

        System.out.println(
            "Source: expected=12 ontime="
            +source.observedByCutoff()
            +" eventual="+source.observedAsOf()
        );
        System.out.println(
            "Checks: PASS="+pass+" FAIL="+fail
            +" NA="+na
        );
        System.out.println(
            "Decisions: accepted="+acceptedIds
            +" quarantined="+quarantined
        );
        System.out.println(
            "Fact parity="+exact.exact()
            +" VND="+exact.acceptedAmountMinor()
        );
        System.out.println(
            "Finance="+finance.readiness()
        );
        System.out.println(
            "PASS: fixed clock, windows, lag, DST, "
            +"manifest, decisions and parity"
        );
    }
}
```

### 21.1. How to Read the Program

- `main` constructs `Clock.fixed(10:20Z)`; `context()` captures `clock.instant()` exactly once.
- `evaluate()` runs **5 rules per event**, without re-sampling “now” inside the loop.
- `EVENT_PRESENT` checks `eventAt!=null`; three dependent rules handle missing/outside-window values via well-defined N/A outcomes.
- `RECEIVED_BEFORE_CUTOFF` is an independent predicate and does not replace `LAG_WITHIN_RANGE`.
- `sourceMetric()` counts **unique canonical events** against an independent source manifest; the fixture assumes upstream delivery retries have already been deduplicated.
- `decide()` retains **all reasons**, quarantines on any FAIL, and marks PENDING on unknown/missing rules.
- `acceptedFacts()` materializes only events with an accepted decision.
- `parity()` reconciles **exact accepted event keys, event timestamps, currency, and amount**, rather than counts or sums alone.
- `financeGate()` blocks the full-source consumer due to **incomplete source coverage and critical quarantined events**, even though accepted fact parity PASSES.
- `dstAssertions()` tests one gap and one overlap via `ZoneRules`, independent of the OS clock.

### 21.2. Key Limitations to Keep in Mind

This program is a **logic fixture**. It does not:

- cryptographically verify manifests via real signatures/digests or source ownership;
- read raw delivery attempts or resolve same-ID payload conflicts prior to canonicalization;
- validate source offset/tzdb policies against real wire payloads;
- persist acceptances/decisions inside a database transaction or outbox;
- execute source-to-fact SQL against a real database;
- verify real source holiday calendars;
- simulate concurrent producers, network clock adjustments, or late corrections;
- derive Finance SLAs from a real contract;
- run Java compilation/CI on the learner’s machine.

Those belong to real integration engineering. Never infer from a **passing unit demo** that a production data product is READY.

## 22. Why Does the Java Fixture Have 36 PASS / 8 FAIL / 6 N/A?

Per-rule summary:

| Rule | PASS | FAIL | N/A | Total |
|---|---:|---:|---:|---:|
| Event time present | 9 | 1 | 0 | 10 |
| Event time in window | 6 | 3 | 1 | 10 |
| Event time not future | 8 | 1 | 1 | 10 |
| Received before cutoff | 9 | 1 | 0 | 10 |
| Lag within [-30s,5m] | 4 | 2 | 4 | 10 |
| **Total** | **36** | **8** | **6** | **50** |

### 22.1. E005 and E009 Cause Violation Counts to Overlap

- E005 has 2 FAILs: **EVENT_OUTSIDE_WINDOW**, **FUTURE_EVENT_TIME**.
- E009 has 2 FAILs: **LATE_RECEIPT**, **EVENT_LATENCY_TOO_HIGH**.
- E006, E007, E008, E010 each have 1 FAIL.

Therefore:

\[
\mathrm{violationOccurrences}=2+2+1+1+1+1=8
\]

whereas:

\[
\mathrm{quarantinedDistinctEvents}=6.
\]

If a dashboard reports `8/10 = 80% faulty records` from the FAIL occurrence count, it has **double-counted** E005 and E009. The true unique failed-event rate is `6/10 = 60%`; the rule failure rate across 50 observations is `8/50 = 16%`; these two metrics mean different things.

### 22.2. Do Not Treat N/A as PASS

Count `N/A=6` separately. For E006, when `eventAt` is NULL, the window/future/lag rules cannot be evaluated directly; the required-event-time rule already FAILED. For E005/E007/E008, lag is N/A by design because event time is outside the window. A separate rule could measure global clock-skew anomalies, but it requires its own rule ID, scope, and denominator.

## 23. Source On-Time, Eventual Completeness, and Finality Status

There are three numbers:

```text
manifest expected     = 12
received by cutoff    = 9
received by as-of     = 10
```

\[
\mathrm{onTimeCoverage}=\frac{9}{12}=75\%.
\]

\[
\mathrm{eventualCoverageAsOf}=\frac{10}{12}
\approx83.3333\%.
\]

\[
\mathrm{lateObservedWithinAsOf}=10-9=1.
\]

**Be careful:** `12−9=3` is the count of expected source IDs **not received on time by count**, comprising E009 (which arrived after cutoff) plus two unique events not yet observed by as-of. `12−10=2` is the count **still unreceived at as-of**. Never fabricate synthetic IDs or amounts for the two missing events.

### 23.1. Partition-Level Picture

| Partition | Expected | By cutoff | By as-of | Missing at cutoff | Missing at as-of |
|---|---:|---:|---:|---:|---:|
| P0 | 6 | 6 | 6 | 0 | 0 |
| P1 | 6 | 3 | 4 | **3** | **2** |
| **Total** | **12** | **9** | **10** | **3** | **2** |

A later as-of (e.g. 11:00Z) may capture additional late events, but you **must not rewrite** the historical observation at cutoff 10:15Z to 100%. Record a **new source snapshot/revision**, preserve the SLA breach, compute the new eventual coverage, and reconcile the data product if restatement is required.

### 23.2. When Is Measurement Status FINAL?

Given a **verified source manifest**, an immutable source snapshot, and a fixed as-of, we can mark the observations `on-time coverage=75%` and `as-of coverage=83.33%` as **FINAL for that exact snapshot and as-of**, even though they FAIL. That differs from claiming “the eventual source will receive no more late events”.

If the manifest is unverified, watermark unfinalized, receiver clock untrusted, or collector failed to run, emit `UNKNOWN/PROVISIONAL/MISSING_MEASUREMENT` rather than fabricating a FINAL number.

## 24. PostgreSQL 15+: Reconciling the Fixture Without Creating Tables

A `VALUES` CTE containing the same timestamps lets you verify SQL/Java agreement. PostgreSQL `TIMESTAMPTZ` represents a timeline Instant, even though display formatting depends on the session timezone. All ISO literals carry the `Z` suffix.

### 24.1. SQL Raw Event Fixture and Temporal Flags

```sql
WITH raw(
  event_id,part_id,event_at,received_at,amount_minor
) AS (
  VALUES
  ('E001','P0',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   TIMESTAMPTZ '2026-12-10T10:00:30Z',1000::BIGINT),
  ('E002','P0',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   TIMESTAMPTZ '2026-12-10T10:02:10Z',2000::BIGINT),
  ('E003','P0',
   TIMESTAMPTZ '2026-12-10T10:03:00Z',
   TIMESTAMPTZ '2026-12-10T10:03:15Z',3000::BIGINT),
  ('E004','P0',
   TIMESTAMPTZ '2026-12-10T10:08:00Z',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',4000::BIGINT),
  ('E005','P0',
   TIMESTAMPTZ '2026-12-10T10:23:00Z',
   TIMESTAMPTZ '2026-12-10T10:12:00Z',5000::BIGINT),
  ('E006','P0',NULL::TIMESTAMPTZ,
   TIMESTAMPTZ '2026-12-10T10:12:00Z',6000::BIGINT),
  ('E007','P1',
   TIMESTAMPTZ '2026-12-10T09:59:00Z',
   TIMESTAMPTZ '2026-12-10T10:12:00Z',7000::BIGINT),
  ('E008','P1',
   TIMESTAMPTZ '2026-12-10T10:10:00Z',
   TIMESTAMPTZ '2026-12-10T10:12:00Z',8000::BIGINT),
  ('E009','P1',
   TIMESTAMPTZ '2026-12-10T10:04:00Z',
   TIMESTAMPTZ '2026-12-10T10:17:00Z',9000::BIGINT),
  ('E010','P1',
   TIMESTAMPTZ '2026-12-10T10:05:00Z',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',10000::BIGINT)
),
params AS (
  SELECT
    TIMESTAMPTZ '2026-12-10T10:00:00Z' AS starts_at,
    TIMESTAMPTZ '2026-12-10T10:10:00Z' AS ends_at,
    TIMESTAMPTZ '2026-12-10T10:15:00Z' AS cutoff_at,
    TIMESTAMPTZ '2026-12-10T10:20:00Z' AS as_of,
    INTERVAL '60 seconds' AS future_allowance,
    INTERVAL '5 minutes' AS max_lag,
    INTERVAL '-30 seconds' AS min_lag
),
flagged AS (
  SELECT
    r.*,
    (event_at IS NOT NULL) AS time_present,
    (
      event_at IS NOT NULL
      AND event_at>=p.starts_at
      AND event_at<p.ends_at
    ) AS in_window,
    (
      event_at IS NOT NULL
      AND event_at<=
        p.as_of+p.future_allowance
    ) AS not_future,
    (received_at<=p.cutoff_at) AS ontime,
    CASE WHEN event_at IS NOT NULL
          AND event_at>=p.starts_at
          AND event_at<p.ends_at
      THEN (
        received_at-event_at
        BETWEEN p.min_lag AND p.max_lag
      )
      ELSE NULL::BOOLEAN
    END AS lag_ok
  FROM raw r CROSS JOIN params p
)
SELECT
  event_id,part_id,
  time_present,in_window,not_future,ontime,lag_ok
FROM flagged
ORDER BY event_id;
```

**Note on `NULL`:** The `lag_ok` column is SQL NULL when the rule is inapplicable. It is **not** FAIL. In the Java application, map this to `Outcome.NOT_APPLICABLE` with applicability evidence rather than `Boolean.FALSE`.

### 24.2. Flag Aggregation Query

Reuse the same `WITH raw, params, flagged` CTEs above and replace the final SELECT:

```sql
SELECT
    COUNT(*) AS observed_unique,
    COUNT(*) FILTER (
      WHERE time_present
    ) AS event_time_present,
    COUNT(*) FILTER (
      WHERE NOT time_present
    ) AS missing_event_time,
    COUNT(*) FILTER (
      WHERE in_window
    ) AS in_window_count,
    COUNT(*) FILTER (
      WHERE event_at IS NOT NULL
        AND NOT in_window
    ) AS outside_window_count,
    COUNT(*) FILTER (
      WHERE event_at IS NOT NULL
        AND NOT not_future
    ) AS future_count,
    COUNT(*) FILTER (
      WHERE ontime
    ) AS ontime_received,
    COUNT(*) FILTER (
      WHERE NOT ontime
    ) AS late_received,
    COUNT(*) FILTER (
      WHERE lag_ok IS TRUE
    ) AS valid_lag_count,
    COUNT(*) FILTER (
      WHERE lag_ok IS FALSE
    ) AS invalid_lag_count,
    COUNT(*) FILTER (
      WHERE lag_ok IS NULL
    ) AS lag_not_applicable
FROM flagged;
```

Expected:

```text
observed_unique     10
event_time_present   9
missing_event_time   1
in_window_count      6
outside_window_count 3
future_count         1
ontime_received      9
late_received        1
valid_lag_count      4
invalid_lag_count    2
lag_not_applicable   4
```

If SQL and Java disagree, inspect **precision, UTC zone, bound inclusivity, NULL applicability, and normalized source snapshot** before deciding which code is correct.

## 25. SQL: Reconciling the Manifest Independently of Event Timestamps

Using `VALUES`, we apply the verified manifest:

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',6),('P1',6)
),
observed(part_id,event_id,received_at) AS (
  VALUES
  ('P0','E001',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('P0','E002',TIMESTAMPTZ '2026-12-10T10:02:10Z'),
  ('P0','E003',TIMESTAMPTZ '2026-12-10T10:03:15Z'),
  ('P0','E004',TIMESTAMPTZ '2026-12-10T10:09:00Z'),
  ('P0','E005',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P0','E006',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P1','E007',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P1','E008',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P1','E009',TIMESTAMPTZ '2026-12-10T10:17:00Z'),
  ('P1','E010',TIMESTAMPTZ '2026-12-10T10:01:00Z')
),
counts AS (
  SELECT
    part_id,
    COUNT(DISTINCT event_id) AS as_of_unique,
    COUNT(DISTINCT event_id) FILTER (
      WHERE received_at<=
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
    ) AS cutoff_unique
  FROM observed
  WHERE received_at<=
      TIMESTAMPTZ '2026-12-10T10:20:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,
  m.expected_unique,
  COALESCE(c.cutoff_unique,0) AS by_cutoff,
  COALESCE(c.as_of_unique,0) AS by_as_of,
  m.expected_unique-
    COALESCE(c.cutoff_unique,0)
    AS missed_cutoff_by_count,
  m.expected_unique-
    COALESCE(c.as_of_unique,0)
    AS still_missing_at_asof
FROM manifest m LEFT JOIN counts c
  ON c.part_id=m.part_id
ORDER BY m.part_id;
```

Result:

```text
P0 expected6 by_cutoff6 by_as_of6
   cutoff_gap0 asof_gap0

P1 expected6 by_cutoff3 by_as_of4
   cutoff_gap3 asof_gap2
```

In production, the query must also verify **manifest closed/verified** status and **unexpected observed partitions** instead of relying solely on a manifest-driven `LEFT JOIN`; if P2 arrives unexpectedly without being in the manifest, alert immediately. **`COUNT(DISTINCT event_id)`** is only valid when event IDs are non-null, properly namespaced, and checked for identity conflicts, never to mask payload conflicts.

## 26. Exact Fact Parity for the Accepted Subset

Accepted IDs are `E001,E002,E003,E004`. Even if a fact table contains four rows summing to 10,000, **you must verify every event ID and event timestamp**. Example:

```sql
WITH accepted(event_id,event_at,amount_minor,currency) AS (
  VALUES
  ('E001',TIMESTAMPTZ '2026-12-10T10:00:00Z',1000,'VND'),
  ('E002',TIMESTAMPTZ '2026-12-10T10:01:00Z',2000,'VND'),
  ('E003',TIMESTAMPTZ '2026-12-10T10:03:00Z',3000,'VND'),
  ('E004',TIMESTAMPTZ '2026-12-10T10:08:00Z',4000,'VND')
),
facts(event_id,event_at,amount_minor,currency) AS (
  VALUES
  ('E001',TIMESTAMPTZ '2026-12-10T10:00:00Z',1000,'VND'),
  ('E002',TIMESTAMPTZ '2026-12-10T10:01:00Z',2000,'VND'),
  ('E003',TIMESTAMPTZ '2026-12-10T10:03:00Z',3000,'VND'),
  ('E004',TIMESTAMPTZ '2026-12-10T10:08:00Z',4000,'VND')
),
diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL THEN 'EXTRA_FACT'
      WHEN f.event_id IS NULL THEN 'MISSING_FACT'
      WHEN a.event_at IS DISTINCT FROM f.event_at
        OR a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency IS DISTINCT FROM f.currency
        THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS parity_status
  FROM accepted a FULL OUTER JOIN facts f
    ON a.event_id=f.event_id
)
SELECT parity_status,COUNT(*) AS event_keys
FROM diff
GROUP BY parity_status
ORDER BY parity_status;
```

Expected **MATCH=4**, no other outcomes. Production joins must include namespace keys such as snapshot/tenant/source and check for duplicate fact identities **before** the FULL OUTER JOIN; this sample has a single snapshot/source and unique IDs.

**Even though exact parity PASSES, Finance still BLOCKS** because verified expected=12, observed-as-of=10, and six events failed temporal rules. Do not describe the accepted-only amount of 10,000 as the authoritative total across the 12 expected source events.

## 27. Future Sources and Clock Skew: Do Not “Fix” Arbitrarily

Dangerous patterns:

```java
// BUG: turns missing/bad timestamp into current time
Instant normalized = eventAt==null
    ? Instant.now(clock)
    : eventAt;

// BUG: hides negative latency
Duration lag = Duration.between(
    eventAt,receivedAt
);
if (lag.isNegative()) {
    lag = Duration.ZERO;
}
```

Both corrupt evidence, metrics, and root-cause analysis. When a source exhibits skew:

1. Preserve the raw timestamp, offset, and source host/clock metadata where allowed.
2. Verify timestamp parsing and declared timezone.
3. Measure signed lag and negative-skew distribution by source/host.
4. Reconcile receiver UTC/NTP with source-time synchronization.
5. Apply owner-approved, risk-aware thresholds.
6. Quarantine or hold hard-failing events as PENDING rather than rewriting authoritative times.
7. When an authorized correction arrives, create a **revision** and re-evaluate.

### 27.1. When Is Small Skew Acceptable?

In the fixture, `-30s <= lag <= +5m`. A lag of **-29s** PASSES under tolerance even though the receiver timestamp precedes the event time; **-31s** FAILS. This reflects an explicitly defined operational allowance, **not proof that the producer clock is strictly accurate**. For high-stakes financial/security events, tolerances may need to be stricter or require a trusted-time source.

## 28. Date Ranges, LocalDate, and Timezones for Partitioning

If a source partitions by **local date**, the formula:

```java
LocalDate localDay = eventAt.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toLocalDate();
```

differs from:

```java
LocalDate utcDay = eventAt.atZone(
    ZoneOffset.UTC
).toLocalDate();
```

For example, `2026-12-10T18:00:00Z` corresponds to **01:00 on Dec 11 at +07**, whereas the UTC date is still Dec 10. If a source uses local partition dates and the pipeline infers UTC dates instead, events land in the wrong partition and trigger false missing/duplicate alerts.

### 28.1. Converting a “Local Calendar Day” Window into Instants

```java
ZoneId zone=ZoneId.of(
    "Asia/Ho_Chi_Minh"
);
LocalDate day=LocalDate.of(
    2026,12,10
);
Instant start=day.atStartOfDay(
    zone
).toInstant();
Instant end=day.plusDays(1)
    .atStartOfDay(zone)
    .toInstant();
```

This defines **[local midnight, next local midnight)** under zone rules; in regions with DST, the elapsed duration can differ from 24h. Never compute `end=start.plus(Duration.ofDays(1))` when the contract specifies a **local calendar day**.

### 28.2. LocalDateTime Inside Midnight DST Gap/Overlap Needs Policy

`atStartOfDay(zone)` applies tzdb’s midnight gap/overlap behavior. When a source contract demands **exactly 00:00 local** in a zone whose DST transition happens at 00:00, specify whether default shifting is allowed or fail-closed handling is required. Never assume date partitioning rules work identically in every country.

## 29. Timeliness Metrics Require Denominators and Finality

Example scorecard for the fixture:

| Metric | Numerator | Denominator | Meaning |
|---|---:|---:|---|
| On-time source receipt | 9 | 12 | 75% of expected events received before cutoff |
| As-of source receipt | 10 | 12 | 83.3333% of expected received before 10:20 |
| Late among observed | 1 | 10 | 10% of observed arrived after cutoff |
| Event timestamp present | 9 | 10 | 90% of observed have `eventAt` |
| Event within assigned window | 6 | 9 non-null | 66.6667% within non-null scope |
| Event timestamp not future | 8 | 9 non-null | 88.8889% within tolerance |
| Cutoff on-time among observed | 9 | 10 | 90% of observed received on time |
| Eligible lag within range | 4 | 6 valid-window events | 66.6667% |
| Unique temporal failure events | 6 | 10 observed | 60% |
| Accepted usable events | 4 | 12 expected | 33.3333% |

**Two percentages both called “timeliness” with different denominators can yield vastly different numbers.** Always state population/grain, condition, denominator, source schedule, and as-of. For latency percentiles, state explicitly **whether missing/outside-window events are excluded** and report the excluded count to prevent selection bias.

### 29.1. Do Not Compute Percentiles on Filtered Data and Claim the Source Is Healthy

If you compute p95 latency only over the **4 accepted events**, you drop E009 (too late) and E010 (clock skew). The p95 looks great purely because **the bad records were filtered out first**. Properly:

- report **eligible_count=6**;
- valid_lag_count=4;
- invalid_lag_count=2;
- excluded_missing_or_outside_window=4;
- p50/p95 signed lag over the defined population (with an explicit policy for negative values);
- report source gaps and cutoff breaches separately.

Never replace a hard compliance check with a percentile when the contract requires **100% of records** to comply.

## 30. Distinguishing Missing Source Events from Missing Timestamps

E006 **was received** with `eventAt=NULL`. Two other source events **have not been received** according to the verified manifest. Thus:

```text
SOURCE_MISSING_AS_OF_BY_COUNT = 12 - 10 = 2

OBSERVED_EVENT_TIME_MISSING  = 1 (E006)

OBSERVED_EVENT_OUTSIDE_WINDOW= 3
OBSERVED_FUTURE_TIME         = 1
OBSERVED_LATE_RECEIPT        = 1
OBSERVED_INVALID_LAG         = 2
```

Do not sum all of them and call it “9 lost events”. The failure sets overlap (E005, E009), and missing source events have no observed IDs. Counting **per-rule violations** is distinct from **unique failed events** and distinct from **source population gaps**.

### 30.1. Two Questions That Must Stay Separate

1. **Have we received the expected number of source events?** → manifest vs observed unique event IDs.
2. **Do the received events have valid timestamps and timeliness?** → per-event CheckResults.

To answer “which specific events are missing”, the manifest must provide an **expected key inventory** or sequence/counter lineage; with expected counts alone, you only know the count difference.

## 31. Cron Schedules and Timezones: Do Not Infer SLAs Automatically

A local `0 17 * * 1-5` schedule differs from a UTC schedule; a job scheduler may skip or double-fire a local wall-clock time during DST transitions. To check schedule freshness:

- Pin the cron executor’s **timezone**, never rely on the host default zone.
- Pin the **business calendar** and holiday exceptions.
- Distinguish **scheduled time**, **actual start**, **successful completion**, and **data-effective as-of**.
- Detect **missed runs** against the expected schedule; never rely solely on completed job history.
- For DST overlap, define **run once vs twice** and offset/fold semantics.
- For DST gap, define **skip/shift/fail**.
- Record timezone/tzdb/rule versions to investigate drift.
- Never sample `Instant.now()` while viewing a dashboard and infer that a historical release met its past cutoff.

### 31.1. Source Schedules Differ from Consumer Schedules

A source may ingest once nightly while Finance expects a report at 08:00 the next working day. Timeliness gates require a separate **source schedule contract** and **consumer deadline**. An upstream batch arriving on time relative to the source cutoff can still miss the consumer deadline if transforms, references, or approvals take too long.

## 32. Source Cutoff Inclusivity Conventions

In the fixture, **`receivedAt <= cutoff` PASSES**. Arriving at exactly `10:15:00Z` counts as on time; `10:15:00.000000001Z` is late.

```java
Instant cutoff=Instant.parse(
    "2026-12-10T10:15:00Z"
);
Instant exactly=cutoff;
Instant after=cutoff.plusNanos(1);

boolean onTimeExact = !exactly.isAfter(cutoff); // true
boolean onTimeAfter = !after.isAfter(cutoff);   // false
```

Reconcile **timestamp precision between the source and database**: if the receiver stores milliseconds while Java preserves nanoseconds, boundary comparisons can diverge. Avoid rounding down to seconds before gating if that could flip PASS/FAIL.

## 33. Precision, Precision Loss, and Round-Trips

### 33.1. `Instant` Has Nanosecond Representation Precision

`Instant` stores seconds + nanos, yet **source clocks and storage engines** may supply only milliseconds or microseconds. “Nanosecond precision” in the data type does not mean measurements are physically accurate to 1ns.

### 33.2. JDBC PostgreSQL TIMESTAMPTZ

PostgreSQL timestamps typically store microsecond resolution. If Java sends nanosecond precision and reads it back, rounding or truncation can occur depending on the driver and database. During reconciliation:

- Agree on accepted precision in the contract.
- Test serialization/deserialization round-trips.
- Never compare formatted strings from sessions with different timezones.
- Consider comparing Instants normalized to the approved precision.
- Never silently allow a 1-second tolerance in a hard source-time rule unless policy explicitly permits it.

### 33.3. Session Timezone Differs from Timeline Data

PostgreSQL `TIMESTAMPTZ` stores an absolute instant; it renders in the session timezone on display. SQL literals with a `Z` suffix are unambiguous regardless of session zone. Legacy `TIMESTAMP WITHOUT TIME ZONE` data **carries no offset** and requires an explicit source timezone/ambiguity policy; never force `AT TIME ZONE 'UTC'` if the legacy source is actually +07.

## 34. Exceptions and Malformed Data

A production parser must classify failures explicitly:

| Error | Example | Action |
|---|---|---|
| Missing timestamp | JSON key absent/null | FAIL requiredness or UNKNOWN semantics |
| Invalid syntax | `2026/12/10 10-00` | `INVALID_TIMESTAMP_FORMAT` |
| Invalid date | `2026-02-29` | `INVALID_CALENDAR_DATE` |
| Missing offset/zone | `2026-12-10 17:00` | `TIMEZONE_UNSPECIFIED` per contract |
| DST gap | `2026-03-08 02:30 NY` | `NONEXISTENT_LOCAL_TIME` |
| DST overlap | `2026-11-01 01:30 NY` | `AMBIGUOUS_LOCAL_TIME` |
| Future event | Event 10:23 at as-of 10:20 | `FUTURE_EVENT_TIME` |
| Negative skew | Received earlier than event beyond tolerance | `NEGATIVE_CLOCK_SKEW` |
| Late source | Received after cutoff | `LATE_RECEIPT` |
| Reference calendar unavailable | Missing holiday snapshot | `UNKNOWN_CALENDAR_REFERENCE` |
| Source manifest unavailable | Unknown expected events | `UNKNOWN_SOURCE_COMPLETENESS` |

**Never catch `Exception` broadly and return `Instant.EPOCH`.** A 1970-01-01 sentinel slips past parsers, triggering false staleness anomalies or erasing missingness. Use typed errors/results, preserve the raw evidence ref, and route back to the source.

## 35. Monitoring and Temporal Alerting

| Metric | Purpose | Typical Owner |
|---|---|---|
| Expected vs observed by cutoff | Source completeness and timeliness | Source Producer |
| Expected vs observed as-of | Eventual receipt | Source Producer |
| Missing event timestamp rate | Event-time requiredness | Source/Steward |
| Outside-window rate | Partition/event-time routing | Source/Platform |
| Future event-time count | Clock/parser/semantic mismatch | Source/Platform |
| Negative skew distribution | Clock synchronization | Infra/Source |
| Positive latency p95/p99 | Pipeline/transport delay | Platform |
| Cutoff breach count | SLA violations | Data Owner/Source |
| Collector missing/stale | Monitor health | Platform On-call |
| Late arrivals after publication | Restatement need | Data Custodian |
| DST gap/overlap parsing errors | Zone policy issues | Source/Steward |
| Rule/source/calendar version drift | Audit comparability | Governance |
| Accepted-to-fact temporal parity | Data product integrity | Data Custodian |
| Consumer readiness and approvals | Release control | Consumer Owner |

An alert that fires only when `late_count>0` **misses** the failure mode where **zero source events arrive**. Always monitor against the **expected schedule/manifest** and a heartbeat confirming the collector executed.

### 35.1. Alerts by Severity and Scope

One minute of latency can be:

- HARD FAIL for critical payments;
- WARN for exploratory analytics;
- PASS for an hourly batch source.

Metric observations should remain neutral and independent; severity and consumer policy are versioned separately. **Never alter measurements to turn status green.**

## 36. Quarantine and Reprocessing on Temporal Failures

Example of late event E009:

```text
source eventAt 10:04Z
receiver receivedAt 10:17Z
source cutoff 10:15Z
lag +13m
        ↓
rules:
  EVENT_IN_WINDOW=PASS
  EVENT_NOT_FUTURE=PASS
  RECEIVED_BEFORE_CUTOFF=FAIL
  LAG_WITHIN_RANGE=FAIL
        ↓
row: QUARANTINED (fixture policy)
        ↓
source/ingestion incident
        ↓
authorized corrective action
        ↓
new revision/readiness evaluation
```

Do not “rewrite” E009 as on-time simply because it eventually arrived. An authorized consumer policy may allow **eventual acceptance** under a separate policy, while preserving the historical on-time failure.

### 36.1. What Can Replay Change?

- **Correct source timestamp** with producer proof: produce a versioned correction.
- **Correct timezone parsing policy**: re-evaluate affected source snapshots and compare trends.
- **Backfill missing events**: increase eventual coverage in a new revision while preserving the cutoff breach.
- **Change SLA threshold**: increment the **rule/policy version**, without rewriting history as though v1 had PASSED.
- **Authorized consumer preview**: preserve the original FAIL and record a separate limited-use approval.

Always reconcile accepted→fact keys/times/amount/currency and notify consumers if a revision changes previously published data.

## 37. Test Matrix — 80 Key Cases

| ID | Scenario | Expected |
|---|---|---|
| T01 | `Instant.parse(...Z)` | Parse UTC point |
| T02 | `17:00+07:00` vs `10:00Z` | Same Instant |
| T03 | LocalDateTime missing zone | Never assume UTC |
| T04 | Event time at `startInclusive` | PASS in window |
| T05 | Event time 1ns before start | FAIL |
| T06 | Event time 1ns before end | PASS |
| T07 | Event time at `endExclusive` | FAIL |
| T08 | Window start=end | Constructor reject |
| T09 | Window end<start | Constructor reject |
| T10 | EventAt NULL | MISSING_EVENT_TIME |
| T11 | E005 eventAt 10:23 | Outside window |
| T12 | E007 eventAt 09:59 | Before window |
| T13 | E008 eventAt 10:10 | End-exclusive FAIL |
| T14 | E001 lag 30s | PASS |
| T15 | E002 lag 70s | PASS |
| T16 | E003 lag 15s | PASS |
| T17 | E004 lag 60s | PASS |
| T18 | E009 lag 13min | FAIL high latency |
| T19 | E010 lag -4min | FAIL negative skew |
| T20 | Exactly lag 5min | PASS |
| T21 | Lag 5min+1ns | FAIL |
| T22 | Exactly lag -30s | PASS |
| T23 | Lag -30s-1ns | FAIL |
| T24 | Future allowance +60s exactly | PASS |
| T25 | As-of+60s+1ns | FAIL |
| T26 | E005 future at as-of 10:20 | FAIL |
| T27 | E005 at as-of 10:25 | Not future, still outside window |
| T28 | Received exactly at cutoff 10:15 | PASS |
| T29 | Received cutoff+1ns | Late FAIL |
| T30 | E009 received 10:17 | Late FAIL |
| T31 | E005 received before cutoff | Cutoff PASS despite bad eventAt |
| T32 | Lag rule when eventAt NULL | N/A |
| T33 | Lag rule for outside-window E005 | N/A by this policy |
| T34 | Lag rule valid-window E009 | FAIL |
| T35 | Raw expected 12, observed 10 | Gap 2 as-of |
| T36 | Raw on-time 9 | Gap 3 at cutoff |
| T37 | P0 expected 6/observed 6 | Complete count |
| T38 | P1 expected 6/observed 4 | Gap 2 |
| T39 | P1 received by cutoff 3 | Cutoff gap 3 |
| T40 | On-time coverage 9/12 | 75% |
| T41 | Eventual coverage 10/12 | 83.3333% |
| T42 | 5 rules×10 events | 50 results |
| T43 | PASS outcomes | 36 |
| T44 | FAIL occurrences | 8 |
| T45 | NOT_APPLICABLE | 6 |
| T46 | E005 two FAILs | Outside+future |
| T47 | E009 two FAILs | Cutoff+lag |
| T48 | Unique failed events | 6 |
| T49 | Accepted IDs | E001..E004 |
| T50 | Quarantined IDs | E005..E010 |
| T51 | Accepted amount | 10000 VND |
| T52 | Accepted-to-fact exact parity | PASS |
| T53 | Same fact count but changed event ID | FAIL parity |
| T54 | Same count/sum but changed event timestamps | FAIL parity |
| T55 | Finance with source gaps | BLOCK |
| T56 | Source manifest unverified | UNKNOWN/UNTRUSTED |
| T57 | Manifest expected=0 and observed=0 | Empty case policy, not default 100% |
| T58 | Manifest expected count without key list | No invented missing IDs |
| T59 | Duplicate raw event IDs | Reject upstream/canonical input |
| T60 | ReceivedAt after evaluation as-of | Reject mixed snapshot |
| T61 | `Clock.fixed` same instant multiple tests | Deterministic |
| T62 | `Clock.offset(fixed,+5min)` | As-of shifted exactly 5min |
| T63 | `Clock.tick` rounding near cutoff | Precision caveat |
| T64 | `Instant.now()` inside every rule | Test nondeterminism warning |
| T65 | `System.nanoTime()` serialized as event time | Reject |
| T66 | `2026-02-29` strict parser | Parse failure |
| T67 | DST gap NY 2026-03-08T02:30 | No valid offset |
| T68 | DST overlap NY 2026-11-01T01:30 | Two valid offsets |
| T69 | Source local time ambiguity unresolved | UNKNOWN/quarantine |
| T70 | Vietnam +07 vs UTC date crossing | Correct local partition |
| T71 | Local calendar day around DST | Not fixed 24h |
| T72 | Holiday/calendar version unavailable | UNKNOWN reference |
| T73 | Java strip vs SQL BTRIM timestamp text | Cross-runtime normalization |
| T74 | PostgreSQL TIMESTAMPTZ session zone change | Same Instant |
| T75 | Legacy TIMESTAMP no zone | Needs source policy |
| T76 | Collector does not run | MISSING_MEASUREMENT |
| T77 | Late arrivals after cutoff, as-of revision | Preserve old on-time breach |
| T78 | Same run/result identity, new timestamp content | Conflict, not overwrite |
| T79 | Consumer limited-use waiver expired | BLOCK |
| T80 | Execution PASS but temporal data FAIL | Consumer not automatically READY |

When testing, assert **exact event IDs, timestamps, negative/positive lag, reason codes, populations, and accepted fact key/value parity**, not merely that the program throws no exceptions. The Java demo includes assertions for the core checks; variants T01–T80 form a **test design suite**, not 80 already-executed automated tests.

## 38. Twenty Worked Exercises with Solutions

### 38.1. Exercise A — UTC and Offset

Is the source timestamp `2026-12-10T17:00:00+07:00` later than `2026-12-10T11:00:00Z`?

**Answer A:** No. `17:00+07:00=10:00Z`, which is **one hour before 11:00Z**. Use `OffsetDateTime.parse(...).toInstant().isBefore(...)`, not string comparison or local hours.

### 38.2. Exercise B — Window Bounds

The window is `[10:00,10:10)`; does eventAt `10:10:00Z` belong to the window?

**Answer B:** **No**, because the upper bound is exclusive. `!t.isBefore(start)&&t.isBefore(end)` returns FALSE. The event can belong to the following window if permitted by the source contract.

### 38.3. Exercise C — One-Nanosecond Precision

Does eventAt `10:09:59.999999999Z` pass?

**Answer C:** **Yes**, because it is before `10:10:00Z`. Do not truncate to `10:10` before comparing if the source preserves nanosecond precision.

### 38.4. Exercise D — Clock.fixed

Write a test for `eventAt>asOf+60s` at asOf `10:20Z` without using `Thread.sleep`.

**Answer D:**

```java
Clock clock=Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
Instant asOf=clock.instant();
boolean future=Instant.parse(
    "2026-12-10T10:21:00.000000001Z"
).isAfter(asOf.plusSeconds(60));
// true
```

Exactly `10:21:00Z` is PASS; one nanosecond past that is FAIL.

### 38.5. Exercise E — Applying Clock.offset

If `Clock.fixed(10:20Z)` is shifted forward by 5 minutes, is E005 with eventAt 10:23 still considered future?

**Answer E:** At as-of **10:25Z**, E005 is **no longer future** under the 60s allowance, yet it remains **outside the business window**. You must create a new run/revision/as-of rather than overwriting historical results at 10:20.

### 38.6. Exercise F — Is E009 Late or High Latency?

E009 has eventAt 10:04Z, receivedAt 10:17Z, cutoff 10:15Z, maxLatency 5m.

**Answer F:** **Both**: lag is 13m (> 5m) and receipt is 2m after cutoff. Event time is still inside the window and not future. E009 generates **2 temporal FAIL occurrences** while remaining a single unique failed event.

### 38.7. Exercise G — E010 Clock Skew

E010 has eventAt 10:05Z and receivedAt 10:01Z. Early-skew tolerance is at most 30s.

**Answer G:** Lag = -4m, less than -30s, so **`NEGATIVE_CLOCK_SKEW` FAIL**. Do not replace negative lag with 0 or rewrite event time. Investigate source timezone and clock synchronization.

### 38.8. Exercise H — NULL Event Time

E006 arrived on time, but eventAt=NULL. Which rules PASS/FAIL/N/A?

**Answer H:** Present FAIL; InWindow N/A; NotFuture N/A; Cutoff PASS; Lag N/A. The event is quarantined for missing required event time rather than being treated as fully valid.

### 38.9. Exercise I — Out-of-Scope Window

E007 has eventAt 09:59Z and receivedAt 10:12Z. The duration between them is 13m. Does the fixture’s lag rule FAIL?

**Answer I:** **N/A** because `eventAt` is outside `[10:00,10:10)`; `EVENT_IN_WINDOW` already FAILED. If a global lateness rule is needed, create a distinct metric with its own population, rule ID, and denominator.

### 38.10. Exercise J — Total RuleResults

There are 10 unique events and 5 rules; expected PASS=36 / FAIL=8 / N/A=6.

**Answer J:** There are **50 results**, `36+8+6=50`. N/A must not be counted as PASS. If only 49 results exist, raise `MISSING_REQUIRED_RULE_RESULT` instead of accepting an event with a missing check.

### 38.11. Exercise K — Distinct Failed Events

E005 and E009 each have 2 failures; E006/E007/E008/E010 each have 1 failure.

**Answer K:** Total **8 rule violation occurrences**, yet only **6 distinct quarantined events**. The failed-event rate is `6/10=60%`, not `8/10`.

### 38.12. Exercise L — On-Time vs Eventual Completeness

Verified expected=12, receivedBeforeCutoff=9, receivedByAsOf=10.

**Answer L:** On-time `9/12=75%`; as-of `10/12≈83.3333%`; missed-at-cutoff count 3, still-missing-as-of count 2; one observed late event E009. Do not fabricate IDs or amounts for the two missing source events.

### 38.13. Exercise M — LocalDateTime Without Offset

A source emits `2026-12-10 17:00:00` without providing a zone. A developer blindly calls `toInstant(UTC)`.

**Answer M:** There is insufficient evidence to infer UTC. You need a source timezone/offset contract and DST ambiguity policy; if absent, return `TIMEZONE_UNSPECIFIED/UNKNOWN` or a validation failure per policy rather than guessing an epoch.

### 38.14. Exercise N — DST Gap

`America/New_York`, local `2026-03-08T02:30`. A source schedule requests that exact wall time.

**Answer N:** That local timestamp does not exist (zero valid offsets). Under a strict policy, **reject/raise `DST_GAP_LOCAL_TIME`**; if an approved schedule allows shifting, resolve explicitly and record the policy/version. Never silently choose 03:30 and claim the source delivered on time at 02:30.

### 38.15. Exercise O — DST Overlap

`America/New_York`, local `2026-11-01T01:30`.

**Answer O:** There are **two** valid offsets (`-04` and `-05`) corresponding to two Instants. You need explicit offset, fold, or source proof—otherwise raise `AMBIGUOUS_LOCAL_TIME`; never pick one arbitrarily and claim authoritative event ordering.

### 38.16. Exercise P — Local Date Differs from UTC Date

An eventAt is `2026-12-10T18:00:00Z`. What calendar date is it in `Asia/Ho_Chi_Minh`?

**Answer P:** **2026-12-11**, because +07 is 01:00 the next day. The UTC date is still 2026-12-10. Local business-date partitioning must use `instant.atZone(zone).toLocalDate()`.

### 38.17. Exercise Q — Accepted Fact Count

Accepted events are E001–E004; amounts are 1000, 2000, 3000, 4000 VND. Can we declare Finance full settlement READY?

**Answer Q:** Accepted-only facts total **4 keys / 10,000 VND** and can achieve parity PASS. However, source expected=12, observed=10, on-time=9/12, and 6 events are quarantined; **Finance is BLOCKED** under full-source hard gates.

### 38.18. Exercise R — Choosing Duration or Period?

Compute the deadlines “5 minutes after cutoff” and “17:00 on the next working day”.

**Answer R:** “5 minutes” uses `Duration.ofMinutes(5)` on an Instant. “17:00 on the next working day” uses `LocalDate/BusinessCalendar/ZoneId` plus holiday rules before converting to an Instant; never call `plus(Duration.ofDays(1))` to simulate a working day.

### 38.19. Exercise S — SQL/Java Precision Mismatch

Java retains `10:15:00.000000001Z`, whereas the DB stores timestamps at microsecond precision and reading it back yields `10:15:00Z`. Can an inclusive cutoff rule change its verdict?

**Answer S:** Yes. The contract requires an explicit precision/rounding policy and pre/post-serialization boundary tests; inputs must never be silently replaced with rounded values. Hard gates apply to the approved authoritative representation while preserving raw evidence.

### 38.20. Exercise T — Designing a Reviewable Rule

A team proposes `boolean isLate = receivedAt.isAfter(Instant.now())` and marking READY whenever it is false.

**Answer T:** That is wrong because it compares `receivedAt` against current wall-clock time instead of the cutoff, lacks context, and ignores eventAt/window/lag/skew, manifest/source completeness, rule versions, and consumer contracts. What is required:
- injected `Clock` to capture as-of;
- versioned source cutoff schedule and half-open event window;
- required timestamp/zone/parse rules;
- negative/positive event lag thresholds with explicit applicability;
- expected source manifest vs cutoff/as-of observed counts;
- per-rule outcomes/reasons, unique failed events, and row decisions;
- exact accepted-to-fact parity;
- consumer-specific readiness gate.
The fixture must produce **36 PASS / 8 FAIL / 6 N/A; accepted 4 / quarantined 6; on-time 9/12; Finance BLOCK**, not a single boolean success flag.

## 39. Operational Runbook for Java Temporal Controls

1. **Pin clock semantics:** eventAt, receivedAt, processing, cutoff, as-of, publishedAt.
2. **Pin source timezone/format:** timestamps with offset or declared zone, precision, and ambiguity policy.
3. **Pin windows:** `[startInclusive,endExclusive)`, grain, partitions, and source event identity.
4. **Pin source manifest:** expected unique count, closed/verified status, partitions, cutoff, and schedule version.
5. **Pin rules:** future allowance, max positive lag, tolerated negative skew, missing timestamp severity.
6. **Build immutable `EvaluationContext`:** capture `asOf` once from the injected `Clock`.
7. **Read canonical events:** track delivery attempts, same-ID conflicts, and source evidence separately.
8. **Parse typed timestamps:** never default local to UTC, never turn parse errors into now/EPOCH.
9. **Resolve DST:** handle gap/overlap via source-authoritative policy, pinned by version and timezone.
10. **Check eventAt presence:** missing required event time must FAIL.
11. **Check business window:** enforce exact inclusive/exclusive bounds.
12. **Check future timestamps:** against context as-of plus allowance.
13. **Check receipt cutoff:** independently of event lag.
14. **Check conditional lag:** only for eligible event times, preserving signed lag.
15. **Emit `CheckResult`:** record outcome/status/reason, source/rule/as-of/evidence.
16. **Aggregate outcomes and unique events:** never sum overlapping violations as record counts.
17. **Reconcile manifest→observed:** compute on-time vs eventual coverage and check unexpected partitions.
18. **Emit `RowDecision`:** ACCEPTED/QUARANTINED/PENDING, failing closed on hard rules.
19. **Materialize accepted-only facts:** unique IDs, amount/currency, and event-time evidence.
20. **Verify exact parity:** accepted IDs/times/values/currency against facts.
21. **Enforce consumer gate:** full-source, timeliness, critical data, privacy, and approvals.
22. **Persist immutable observations:** snapshot/manifest/as-of/versions, audit trail, and restricted evidence.
23. **Monitor pipeline health:** missing measurements, source schedule gaps, skew, late, and future events.
24. **Reprocess under authority:** correction/replay/revision while preserving historical SLA breaches.
25. **Regression testing:** fixed clocks, offset clocks, boundary nanos, DST, nullability, and SQL/Java equivalence.
26. **Separate authoring from QA:** after writing or reviewing, hand off to the next orchestration verification step rather than self-approving.

### 39.1. Fixture Scorecard

```text
Dataset / tenant / source  order_events / T1 / ORDER_API
Source snapshot           source-W0-v1
Run                       dq-time-W0-v1
Event window              [10:00Z, 10:10Z)
Source cutoff             10:15Z
Evaluation as-of          10:20Z
Manifest                  CLOSED, VERIFIED

Source:
  expected unique         12
  received by cutoff       9 (75%)
  received by as-of       10 (83.3333%)
  missed cutoff by count   3
  still missing by count   2
  observed late arrivals   1

Timestamp rules:
  checks                  50
  PASS                    36
  FAIL                     8
  NOT_APPLICABLE           6
  unique invalid events    6

Issues:
  E005 outside window + future
  E006 missing eventAt
  E007 before window
  E008 exactly endExclusive
  E009 late cutoff + high latency
  E010 negative clock skew

Decisions:
  ACCEPTED                 4 (E001-E004)
  QUARANTINED              6 (E005-E010)

Accepted-only facts:
  unique accepted keys     4
  sum VND minor        10000
  exact key/time/value parity PASS

Finance:
  full-source readiness    BLOCK
  causes                   source gap, cutoff breach,
                           critical temporal failures
```

## 40. Pitfalls to Avoid

| Pitfall | Consequence | Correct Approach |
|---|---|---|
| Calling `Instant.now()` in each rule | Flaky tests, inconsistent as-of | Inject `Clock`, capture once |
| Using `Clock.systemDefaultZone()` as UTC | Host-dependent behavior | `Clock.systemUTC()` for UTC, explicit zone where needed |
| Comparing timestamps as Strings | Wrong ordering across offsets | Parse typed `Instant` |
| Silently attaching UTC to `LocalDateTime` | Corrupted event timeline | Explicit source zone/offset contract |
| Storing local timestamp without offset | Cannot resolve DST | Persist offset/zone evidence |
| Using fixed `ZoneOffset` for DST regions | Seasonal errors | `ZoneId` + tzdb/policy |
| Letting gap/overlap auto-resolve silently | Broken SLA/ordering | Strict explicit resolution |
| Continuous `start<=event<=end` windows | Double-counting boundaries | Half-open intervals |
| Truncating nanos before gating | Boundary outcome flips | Precision contract |
| Using `Period` instead of `Duration` for lag | Wrong elapsed duration | `Duration` |
| Using 24h `Duration` instead of calendar day | Off-by-one hour across DST | `LocalDate`/`ZoneId`/`Period` |
| Serializing `System.nanoTime` as event time | Lacks UTC epoch | `Instant` for time facts |
| Using wall clock for strict CPU timing | Skewed by clock adjustments | Monotonic timing |
| Confusing `eventAt` with `receivedAt` | Broken late detection | Distinct fields and rules |
| Treating `eventAt` NULL as zero lag | Masks missingness | Requiredness FAIL / dependent N/A |
| Replacing parse errors with `now` | Fabricates timestamps | `ParseResult` + evidence |
| Using `Instant.EPOCH` as a sentinel | False staleness alerts | Typed missing/error status |
| Clamping negative lag to 0 | Hides clock skew | Signed lag metric |
| Always treating `lag>0` as PASS | Ignores high-latency SLAs | Max threshold |
| Running lag rules on out-of-window timestamps | Cascading unrelated failures | Explicit applicability |
| Counting N/A as PASS | Inflated quality rate | Separate outcome |
| Summing 8 FAILs as 8 faulty events | Double-counts E005/E009 | Distinct event keys |
| Computing source completeness from observed only | Fake 100% completeness | Verified expected manifest |
| Using raw delivery attempts as unique source count | Retries inflate coverage | Canonical event IDs |
| Calling as-of 10/12 “on-time” | Hides cutoff breaches | Report 9/12 separately |
| Rewriting historical cutoff metrics after late arrivals | Erases SLA breaches | Immutable observations / new revision |
| Treating missing source count as invented IDs | Fabricates source data | Report count only without key inventory |
| Skipping unexpected-partition checks | False completeness | Two-way inventory reconciliation |
| Ignoring holidays in working-day calendars | Wrong deadlines | Versioned `BusinessCalendar` |
| Relying on default server timezone | Drifts across deployments | Declared `ZoneId` |
| Failing to pin tzdb/schedule/rule versions | Replay drift | Immutable context |
| Comparing `TIMESTAMPTZ` display text | Session timezone differences | Compare instants |
| Turning SQL NULL `lag_ok` into FALSE | Conflates N/A with FAIL | Applicability semantics |
| Computing p95 on accepted-only and reporting as whole source | Selection bias | Report scope and exclusions |
| Collector down yielding 0 late events | False-green dashboard | `MISSING_MEASUREMENT` |
| Checking fact count/sum parity only | Missing/extra keys cancel out | Exact parity |
| Declaring Finance READY on fact parity PASS | Source still incomplete with quarantine | Consumer hard gates |
| Returning PASS on calendar reference timeout | Hides missing dependency | `UNKNOWN/ERROR` |
| Letting waivers mutate original FAILs | Destroys audit trail | Separate approved exception |
| Using `Thread.sleep` in tests | Flaky and slow | `Clock.fixed/offset` |
| Changing thresholds without bumping rule version | Broken metric trends | Version and rerun |
| Dropping raw time audit on corrections | Makes RCA impossible | Immutable raw/provenance |

## 41. Key Takeaways

**Temporal checks with `java.time` and a pluggable `Clock`** go far beyond checking whether a timestamp string parses. You must define **timestamp semantics, measurement units, timezone/offset, half-open windows, cutoffs, clock source, evaluation as-of, business calendars, latency bounds, and future/skew policies**. Use **`Instant` to compare points in time**, **`Duration` for elapsed durations**, **`LocalDate/ZonedDateTime/ZoneId` for local calendars**, and **`Clock.fixed/offset` for deterministic unit tests without sleeping**. DST gaps/overlaps and offsetless local timestamps must be resolved by contract rather than silently binding to a potentially wrong Instant.

The fixture demonstrates **12 expected source events**, **9 received on time**, and **10 observed by as-of**; on-time completeness is **75%** and eventual/as-of completeness is **83.3333%**. Across the 10 observed events there are **50 rule observations = 36 PASS + 8 FAIL + 6 N/A**, yielding **6 distinct quarantined events and 4 accepted events**. The four accepted facts total **10,000 VND** with exact key/time/value parity PASS, yet **Finance full-source readiness remains BLOCK** because of source gaps and critical temporal failures.

A trustworthy Data Quality pipeline must **preserve historical cutoff observations**, report missing source records separately from missing fields, classify missing event time / out-of-window / future / late / skew with evidence, monitor collector health, and re-evaluate using **versioned sources, rules, calendars, and as-of timestamps**. **Passing code tests alone is never proof that data is ready for use.**
