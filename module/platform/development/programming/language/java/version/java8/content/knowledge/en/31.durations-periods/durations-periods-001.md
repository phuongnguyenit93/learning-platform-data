# Duration and Seconds/Nanosecond Intervals in Java

## 1. Nature of `Duration`: An Interval with Real-Time Length

`java.time.Duration` represents **a signed amount of time** using two components: **seconds** and **nanoseconds**. This API belongs to Java 8, is still in use, and remains maintained on modern JDKs. Phrases like "the API times out after 2 seconds", "the task runs for 125 milliseconds", and "two transactions are 1.5 seconds apart" are all suitable for representation with `Duration`.

```java
Duration timeout = Duration.ofSeconds(2);
Duration debounce = Duration.ofMillis(350);
Duration oneNano = Duration.ofNanos(1);
Duration oneAndQuarter = Duration.ofSeconds(1, 250_000_000);
```

This is a snippet inside a method, requiring `import java.time.Duration;`. The four durations have lengths of `2 s`, `350 ms`, `1 ns`, and `1.25 s`, respectively. There is no need to use calendar date-time arithmetic just to store an amount of time.

**Important:** `Duration` is not a point in time, is not a time zone, does not carry a start date, and does not inherently know how many days a month has. It stores a length. When you need to determine "from when to when", you need `Instant`/`ZonedDateTime` points in time or appropriate date-time data.

### 1.1. Type Distinction Table

| Question | Appropriate Type | Explanation |
| --- | --- | --- |
| "How long did it take, down to nanoseconds?" | `Duration` | Real-time length in seconds and nanoseconds |
| "When did the event occur?" | `Instant` | A specific point on the timeline |
| "Three calendar months from now?" | `Period` or `plusMonths` on a calendar type | Months have a variable number of days |
| "What date is the appointment?" | `LocalDate` | A calendar date, without time of day |
| "What time is the appointment in Paris?" | `ZonedDateTime` | Has a time-zone region and DST rules |
| "How much CPU/wall-time did the task use?" | Appropriate timers and benchmarks | Take the measured difference, which can be represented as a Duration |
| "Wait at most 750 ms?" | `Duration.ofMillis(750)` | A timeout length, not a timestamp |

Do not use `Duration.ofDays(30)` as a default replacement for `Period.ofMonths(1)`. A month has 28–31 days, not 30×24 hours across every business calendar.

### 1.2. Duration Is Directed: Positive, Zero, or Negative

`Duration.between(start, end)` gives the interval in the direction **from start to end**. If `end` is after `start`, the result is positive; if `end` is before `start`, it is negative. `Duration.ZERO` represents a zero-length duration. Negative signs are useful when evaluating overdue deadlines or checking event ordering; do not blindly call `abs()` before understanding the semantics.

```text
Instant s ------------------------> Instant e
          Duration.between(s,e) > 0

Instant e <------------------------ Instant s
          Duration.between(s,e) < 0

Same point in time: Duration.ZERO
```

## 2. Internal Representation: `long seconds` and `int nanos`

`Duration` does not store a `double` like "1.234 seconds". It stores two parts:

1. `getSeconds()` returns the **whole seconds** component as a `long`.
2. `getNano()` returns the **nanosecond-of-second** adjustment as an `int`, always in the range `0` to `999_999_999`.

The total length equals:

```text
total = seconds × 1_000_000_000 nanoseconds + nanos
```

This is a mathematical identity. If you compute this using `long` multiplication in Java for very large durations, the result can **overflow**, even though the `Duration` object itself remains valid. That is why there is a distinction between keeping the `seconds+nanos` pair and calling `toNanos()` to force the total into a single `long`.

### 2.1. Example with Fractional Nanoseconds

```java
Duration d = Duration.ofSeconds(90, 123_456_789);

long seconds = d.getSeconds(); // 90
int nanoPart = d.getNano();     // 123456789

long milliseconds = d.toMillis(); // 90123
long nanoseconds = d.toNanos();   // 90123456789
```

`90.123456789 seconds` is a duration with fractional precision down to nanoseconds. `toMillis()` discards the portion smaller than one millisecond, so `90123` milliseconds **does not contain enough** information to restore the exact `123456789` fractional nanoseconds.

Conversions to remember:

| Unit | Equivalent Nanoseconds |
| --- | ---: |
| 1 second | `1_000_000_000` ns |
| 1 millisecond (ms) | `1_000_000` ns |
| 1 microsecond (µs) | `1_000` ns |
| 1 nanosecond (ns) | `1` ns |

**`getNano()` is not the total nanoseconds.** If the duration is longer than one second, the total ns is the seconds part plus the fractional part. If you cannot be certain the total ns fits within `long` limits, work directly with the two components or a larger precision numeric type.

### 2.2. Normalization When Nano Adjustment Exceeds One Second

The factory `ofSeconds(long seconds, long nanoAdjustment)` allows `nanoAdjustment` to exceed `999999999`; the API automatically carries the whole-second portion into seconds:

```java
Duration d = Duration.ofSeconds(1, 1_500_000_000L);

d.getSeconds(); // 2
d.getNano();    // 500000000
d.toString();   // PT2.5S
```

1.5 billion nanoseconds is 1.5 seconds; added to the initial 1 second, this becomes **2.5 seconds**. Normalization happens automatically, though if the result exceeds the `long seconds` range, the API can still throw `ArithmeticException`.

## 3. Negative Intervals: Why Does `-1 ns` Have `getSeconds() == -1`?

This is the most common pitfall when learning `Duration`. The `nanos` part of the object is always **non-negative**, even when the overall length is negative:

```java
Duration negative = Duration.ofNanos(-1);

negative.getSeconds(); // -1
negative.getNano();    // 999999999
negative.toNanos();    // -1
```

The arithmetic:

```text
(-1) × 1_000_000_000 + 999_999_999 = -1 nanosecond
```

`getSeconds()` is the **normalized** component, not the number of seconds truncated toward zero in all cases. Similarly:

```java
Duration minusOneMilli = Duration.ofMillis(-1);

minusOneMilli.getSeconds(); // -1
minusOneMilli.getNano();    // 999000000
minusOneMilli.toMillis();   // -1
minusOneMilli.toString();   // PT-0.001S
```

Do not use `getNano() < 0` to check for a negative interval, because that expression is never true. Use `isNegative()` or `compareTo(Duration.ZERO) < 0`.

### 3.1. Distinguishing the Component from Total Seconds Truncated Toward Zero

In Java 9+, `Duration.toSeconds()` returns the total whole seconds of the length, truncated toward zero. By contrast, `getSeconds()` accesses the seconds component of the normalized representation. When the duration is `-0.001 s`, `getSeconds() == -1`, whereas converting the total length to whole seconds truncated toward zero yields `0`.

**Java 8 compatibility:** `toSeconds()` does not exist in the original Java 8 API. Do not use it in source compiled with `javac --release 8`. If you only need to check sign or compare durations, use `isNegative()`/`compareTo()` instead of inferring from individual components.

### 3.2. Comparing Negative, Zero, and Positive Intervals

```java
Duration a = Duration.ofNanos(-1);
Duration b = Duration.ZERO;
Duration c = Duration.ofNanos(1);

boolean negative = a.isNegative();         // true
boolean zero = b.isZero();                 // true
boolean inOrder = a.compareTo(b) < 0
    && b.compareTo(c) < 0;                 // true
```

`Duration` implements `Comparable<Duration>`; `compareTo` bases its result on the **total length**, not on comparing ISO strings or comparing `getNano` alone.

## 4. Ways to Create `Duration` from Time Units

| Factory | Meaning | Example |
| --- | --- | --- |
| `ofNanos(n)` | n nanoseconds | `Duration.ofNanos(800)` |
| `ofMillis(m)` | m milliseconds | `Duration.ofMillis(250)` |
| `ofSeconds(s)` | s seconds | `Duration.ofSeconds(5)` |
| `ofSeconds(s,n)` | s seconds plus n nanos | `Duration.ofSeconds(1,250000000)` |
| `ofMinutes(m)` | m minutes, 60 seconds each | `Duration.ofMinutes(2)` |
| `ofHours(h)` | h hours, 3600 seconds each | `Duration.ofHours(3)` |
| `ofDays(d)` | d **standard 24-hour** days | `Duration.ofDays(1)` |
| `of(amount, unit)` | Amount in a supported unit | `Duration.of(5, ChronoUnit.SECONDS)` |
| `Duration.ZERO` | Exact length of 0 | `Duration.ZERO` |

`Duration.ofDays(1).equals(Duration.ofHours(24))` returns `true`, because both represent **86400 seconds**. However, this does not assert that every day in a time zone is actually 24 hours long in real time.

### 4.1. `of(amount, unit)` and Estimated Units

`Duration.of(long, TemporalUnit)` only supports units with an exact length (plus `ChronoUnit.DAYS`, which is treated as 24 hours). For calendar-length units such as `ChronoUnit.MONTHS` or `YEARS`, `Duration.of(1, ChronoUnit.MONTHS)` is not a valid way to describe a month:

```java
Duration fiveSeconds =
    Duration.of(5, ChronoUnit.SECONDS);

// Do not use: the number of days in a month varies.
// Duration oneMonth = Duration.of(1, ChronoUnit.MONTHS);
```

This code is a snippet requiring imports for `Duration` and `ChronoUnit`. If the requirement is "extend by one month", use `Period.ofMonths(1)` or `plusMonths(1)` on the appropriate date/time type.

### 4.2. Nanosecond Precision Is Representational Capability, Not Clock Certification

`Duration.ofNanos(1)` is completely valid, but OS clocks, hardware, or database timestamps may only be accurate to milliseconds or microseconds. The fact that the API can store one nanosecond **does not produce** a physical measurement with one-nanosecond accuracy. When data quality is required, record both the measurement source and actual resolution.

## 5. `Duration.parse` and `toString` in ISO-8601 Format

The ISO duration format has the structure `PnDTnHnMn.nS`:

- `P` begins the duration representation.
- `D` represents the number of **standard 24-hour** days in a `Duration`.
- `T` introduces the **hours, minutes, seconds** section.
- `H` is hours, `M` after `T` is minutes, `S` is seconds.
- Fractional seconds can carry up to 9 digits for nanosecond precision.

```java
Duration a = Duration.parse("PT1H30M");
Duration b = Duration.parse("PT0.000000001S");
Duration c = Duration.parse("P1DT2H");

a.toString(); // PT1H30M
b.toString(); // PT0.000000001S
c.toString(); // PT26H
```

`P1DT2H` represents exactly **26 hours**, and `Duration.toString()` may normalize it to `PT26H`. **Two different strings can represent the same Duration value**; compare with `equals`, not by comparing the raw user-input strings.

```java
Duration fromInput = Duration.parse("P1DT2H");
Duration fromOutput = Duration.parse(fromInput.toString());

boolean same = fromInput.equals(fromOutput); // true
```

Do not assume `Duration.parse("500ms")` or `Duration.parse("1h")` will work in standard Java. Some frameworks have custom parsers for shorthand strings; if you use one, document the exact contract and framework version scope. For portable configuration strings, `"PT0.5S"` or `"PT1H"` is clearer.

### 5.1. Negative Representation in ISO Strings

`Duration.parse("-PT1.5S")` is a negative duration of 1.5 seconds. `toString` may print forms like `PT-1.5S`. Do not assemble strings manually by toggling the sign on the `getSeconds` field; the nanosecond part is non-negative and follows its own normalization rules. When exchanging over an API, use `Duration.parse` and `toString` to avoid sign bugs.

## 6. Computing the Interval Between Two Instants with `Duration.between`

`Duration.between(startInclusive, endExclusive)` measures the interval **from start to end**. When both arguments are `Instant`, the result reflects the length on the timeline:

```java
Instant start = Instant.parse(
    "2024-02-29T23:59:59.123456789Z");
Instant end = Instant.parse(
    "2024-03-01T00:00:01.123456790Z");

Duration forward = Duration.between(start, end);
// PT2.000000001S

Duration backward = Duration.between(end, start);
// PT-2.000000001S

boolean roundTrip = start.plus(forward).equals(end); // true
```

Crossing midnight or a leap year does not alter timeline subtraction. The result is exact to the resolution present in the two `Instant` values. Do not multiply a calendar day difference by 86400 as a substitute for two absolute timestamps when the region has DST.

### 6.1. `LocalDateTime` Does Not Carry a Time Zone

`Duration.between(LocalDateTime, LocalDateTime)` measures the difference in **wall-clock fields**, because `LocalDateTime` has no `ZoneId`. If the two values span a DST transition, the result may differ from the actual elapsed time.

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime before = LocalDateTime.of(2024, 3, 31, 1, 30);
LocalDateTime after = LocalDateTime.of(2024, 3, 31, 3, 30);

Duration clockDifference = Duration.between(before, after);
// PT2H

Duration realDifference = Duration.between(
    before.atZone(paris).toInstant(),
    after.atZone(paris).toInstant());
// PT1H
```

On 2024-03-31 in Paris, the clocks transition from winter time to summer time, skipping one local hour. "01:30 to 03:30" looks like 2 hours, but the two actual instants are only **1 hour** apart. To measure true elapsed time, resolve the proper zone/offset of each event before calling `Duration.between`.

### 6.2. Negative Direction of `between` Is Useful for Deadlines

```java
Instant deadline = Instant.parse("2024-05-01T10:00:00Z");
Instant now = Instant.parse("2024-05-01T10:00:02Z");

Duration remaining = Duration.between(now, deadline);
// PT-2S

boolean expired = remaining.isNegative() || remaining.isZero();
// true
```

Do not take `remaining.abs()` before checking expiration, because a negative interval turns positive and loses the signal that the deadline has passed. If you need to display "overdue by 2 seconds", take the absolute value only for presentation.

## 7. Addition, Subtraction, Multiplication, Division, and Immutability

`Duration` is an **immutable**, **thread-safe**, **value-based** class. Operations return a new value; they do not mutate the original duration:

```java
Duration base = Duration.ofSeconds(2);
Duration longer = base.plusMillis(250);  // PT2.25S
Duration shorter = base.minusNanos(1);  // PT1.999999999S

// base is still PT2S.
```

The arithmetic API group includes:

- `plus(Duration)`, `minus(Duration)`: add/subtract two durations.
- `plusSeconds`, `plusMillis`, `plusNanos`, and variants for minutes, hours, and standard days.
- `multipliedBy(long)`: multiply by an integer factor, which can flip the sign.
- `dividedBy(long)`: divide the duration; sub-nanosecond resolution cannot be represented and is handled according to division truncation rules.
- `negated()`: flip the sign.
- `abs()`: non-negative magnitude; use only when genuinely needed.
- `withSeconds(long)`, `withNanos(int)`: replace a **component** in a copy, rather than adding to it.

```java
Duration a = Duration.ofSeconds(3);
Duration b = Duration.ofMillis(250);

Duration sum = a.plus(b);         // PT3.25S
Duration diff = a.minus(b);       // PT2.75S
Duration triple = b.multipliedBy(3); // PT0.75S
Duration neg = b.negated();       // PT-0.25S
```

**`withNanos(500_000_000)` differs from `plusNanos(500_000_000)`**: the former replaces the nanosecond component, whereas the latter adds the nanosecond amount. Do not overwrite the seconds/nanos fields when you actually intend to add a duration.

Operations can fail if they exceed the representable range, for example adding one second to a duration already at the `long` seconds limit. Do not assume `Duration` can never overflow just because `getSeconds()` is a `long`.

## 8. Unit Conversion, Fractional Loss, and `long` Limits

| API | Result | Points to Note |
| --- | --- | --- |
| `toDays()` | Whole standard 24h days | Not total calendar days |
| `toHours()` | Whole hours | Discards sub-hour portion |
| `toMinutes()` | Whole minutes | Discards sub-minute portion |
| `toMillis()` | Total milliseconds as `long` | Discards nanos under 1ms; can overflow |
| `toNanos()` | Total nanoseconds as `long` | Can overflow even when Duration is valid |
| `getSeconds()` | Normalized seconds component | Not always seconds truncated toward zero if negative |
| `getNano()` | Nanosecond part within one second | Not total nanoseconds |

```java
Duration value = Duration.ofSeconds(90, 123_456_789);
long minutes = value.toMinutes(); // 1
long millis = value.toMillis();   // 90123
long nanos = value.toNanos();     // 90123456789
```

Converting to whole units can **lose information**. `Duration.ofNanos(1).toMillis()` equals `0`; that does not turn the original duration into zero. Do not convert durations requiring nanosecond precision to milliseconds before comparing them for business requirements.

### 8.1. `toNanos()` Does Not Cover the Entire `Duration` Domain

A `long` holds at most about 9.22×10¹⁸. Total nanoseconds exceed this limit when a duration is longer than roughly **292 years**, while `Duration` can still store much larger `long` seconds.

```java
Duration huge = Duration.ofDays(200_000);
// Valid Duration.

// huge.toNanos(); // ArithmeticException: total ns exceeds long.
```

If you need to store large lengths with high precision, use **the `getSeconds()` + `getNano()` pair**, or a `BigInteger` representation per your data contract. Do not manually multiply `seconds × 1_000_000_000` using `long` and assume no overflow.

### 8.2. `truncatedTo` and Helpers Added in Java 9

`Duration.truncatedTo(TemporalUnit)` **is only available from Java 9 onward**, as are `toSeconds()` and the `toDaysPart()`, `toHoursPart()`, `toMinutesPart()`, `toSecondsPart()`, `toMillisPart()`, `toNanosPart()` methods. These are **current** APIs, not legacy, but they must not be called in programs requiring native Java 8 compatibility.

The following example is for **Java 9+**, not part of the Java 8 program in Section 11:

```java
Duration positive = Duration.ofMillis(1_750);
Duration whole = positive.truncatedTo(ChronoUnit.SECONDS);
// PT1S

Duration negative = Duration.ofMillis(-1_500);
Duration negativeWhole = negative.truncatedTo(
    ChronoUnit.SECONDS);
// PT-1S
```

`truncatedTo` truncates toward zero to the requested unit. For a negative interval of `-1.5` seconds, the result is `-1` second rather than `-2` seconds. If a project compiles with `javac --release 8`, do not sneak `truncatedTo` into Java 8 code; either raise the target API level or express the operation in Java 8 APIs with an explicit truncation policy.

## 9. `Duration.ofDays(1)` and `Period.ofDays(1)` Differ Across DST

- `Duration.ofDays(1)` = **86,400 seconds**, i.e., 24 standard hours.
- `Period.ofDays(1)` = **one calendar day** when applied to a contextual date/time type.

In regions observing daylight saving time, the two operations can lead to the **same date but different local times**:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
ZonedDateTime noon = ZonedDateTime.of(
    2024, 3, 30, 12, 0, 0, 0, paris);

ZonedDateTime nextCalendarNoon = noon.plusDays(1);
// 2024-03-31T12:00+02:00[Europe/Paris]

ZonedDateTime after24Hours = noon.plus(Duration.ofDays(1));
// 2024-03-31T13:00+02:00[Europe/Paris]
```

This is a snippet inside a method with `import java.time.*`. Paris transitions to DST on 2024-03-31; between **12:00 on March 30** and **12:00 on March 31**, only 23 absolute hours elapse. Thus, "tomorrow at the same local time" is not synonymous with "after exactly 24 hours".

### 9.1. Actual Length of a Calendar Day

```java
LocalDate date = LocalDate.of(2024, 3, 31);
ZoneId paris = ZoneId.of("Europe/Paris");

Instant dayStart = date.atStartOfDay(paris).toInstant();
Instant nextDayStart = date.plusDays(1)
    .atStartOfDay(paris).toInstant();

long actualHours =
    Duration.between(dayStart, nextDayStart).toHours();
// 23
```

A local day can also be 25 hours long when DST ends. For daily reports in a specific location, compute the start-of-day and start-of-next-day boundaries in that zone using the half-open interval `[start, end)`. Do not assume `end = start + 24h`.

### 9.2. `LocalDate` Is Not a Timestamp for Direct Second Calculations

`LocalDate` stores a date without time-of-day or zone; `Duration.between(date1, date2)` is not an appropriate API for obtaining a seconds interval and will throw `UnsupportedTemporalTypeException`. If you need **calendar days**, use `Period.between` or `ChronoUnit.DAYS.between` on dates. If you need **actual elapsed seconds**, resolve the zone and boundaries into `Instant` values before using `Duration`.

## 10. Measuring Execution Time and Designing Timeouts

### 10.1. `System.nanoTime()` for Elapsed Time Differences

`System.nanoTime()` returns a tick count with an arbitrary origin meant for measuring elapsed time differences; it is not a Unix timestamp. Only use the **difference** between two readings:

```java
long started = System.nanoTime();

// Perform some work here.

long elapsedNanos = System.nanoTime() - started;
Duration elapsed = Duration.ofNanos(elapsedNanos);
```

This code is a snippet with no fixed stdout. Although the counter has nanosecond units, this **does not guarantee** the underlying clock has 1 ns physical resolution. When benchmarking short Java operations, JIT, warm-up, GC, and compiler optimizations can introduce noise; use JMH when you need performance conclusions.

`Instant.now()` is appropriate for recording event timestamps. It reads the wall clock, which can be synchronized or adjusted; two calls to `Instant.now()` should not be treated as a dedicated monotonic source for benchmarks or high-precision internal deadlines.

### 10.2. Timeout Units and the Zero Rule

`Duration timeout = Duration.ofMillis(750)` is clearer than a unitless `long timeout = 750`. However, when passing it to a library that only accepts milliseconds:

- `timeout.toMillis()` can return `0` if the duration is smaller than 1 ms.
- Some APIs interpret a `0` timeout as **wait forever**, while others interpret it as **do not wait**, so check the specific contract.
- `toMillis()` can throw `ArithmeticException` if the duration is very large.
- Negative durations must be validated or handled according to the target API's rules.
- If the library supports an overload taking `Duration`, prefer that path to avoid unit loss and overflow during manual conversion.

There is no single universal timeout convention across all JDBC, HTTP, executor, or network APIs; handling it is the responsibility of the adapter layer calling the specific API.

### 10.3. Deadlines and Wait Durations Are Different Data Types

`Instant deadline` is **until when**, whereas `Duration timeout` is **wait at most how long**. At the domain layer, for clarity:

```java
Instant deadline = Instant.parse("2024-05-01T10:00:00Z");
Instant current = Instant.parse("2024-05-01T09:59:57Z");

Duration remaining = Duration.between(current, deadline);
// PT3S
```

If a deadline is created internally by the application for a short wait loop within a process, use the API's monotonic/deadline mechanism if available. If a deadline is a future point in time provided by a user or protocol, resolve it accurately into an `Instant` without implicitly attaching a default time zone to a zoneless date-time string.

## 11. Complete Program Compilable with Java 8

The program below directly verifies the key points: nanosecond normalization, negative durations, parsing, `Instant` intervals, DST differences, overflow, and immutable addition. It uses **only APIs available since Java 8**, avoids `Duration.truncatedTo` (Java 9+), and does not depend on the current date or default time zone.

Save as **DurationSecondsNanosDemo.java**:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;

public class DurationSecondsNanosDemo {
    public static void main(String[] args) {
        Duration base = Duration.ofSeconds(90, 123_456_789);
        System.out.println("Base: " + base);
        System.out.println("Parts: " + base.getSeconds()
            + "s, " + base.getNano() + "ns");
        System.out.println("Base millis: " + base.toMillis());
        System.out.println("Base nanos: " + base.toNanos());

        System.out.println("Normalized: "
            + Duration.ofSeconds(1, 1_500_000_000L));

        Duration negative = Duration.ofNanos(-1);
        System.out.println("Negative 1ns parts: "
            + negative.getSeconds() + "," + negative.getNano());
        System.out.println("Negative 1ns total: "
            + negative.toNanos());
        System.out.println("Negative 1ms: "
            + Duration.ofMillis(-1));

        System.out.println("Parsed P1DT2H: "
            + Duration.parse("P1DT2H"));

        Instant start = Instant.parse(
            "2024-02-29T23:59:59.123456789Z");
        Instant end = Instant.parse(
            "2024-03-01T00:00:01.123456790Z");
        Duration diff = Duration.between(start, end);
        System.out.println("Between: " + diff);
        System.out.println("Reverse: "
            + Duration.between(end, start));
        System.out.println("Round trip: "
            + start.plus(diff).equals(end));

        System.out.println("36h toDays: "
            + Duration.ofHours(36).toDays());

        ZoneId paris = ZoneId.of("Europe/Paris");
        LocalDateTime before =
            LocalDateTime.of(2024, 3, 31, 1, 30);
        LocalDateTime after =
            LocalDateTime.of(2024, 3, 31, 3, 30);
        System.out.println("DST local: "
            + Duration.between(before, after));
        System.out.println("DST actual: "
            + Duration.between(
                before.atZone(paris).toInstant(),
                after.atZone(paris).toInstant()));

        LocalDate day = LocalDate.of(2024, 3, 31);
        Instant first = day.atStartOfDay(paris).toInstant();
        Instant next = day.plusDays(1)
            .atStartOfDay(paris).toInstant();
        System.out.println("Paris day hours: "
            + Duration.between(first, next).toHours());
        System.out.println("Standard day hours: "
            + Duration.ofDays(1).toHours());

        boolean overflow = false;
        try {
            Duration.ofDays(200_000).toNanos();
        } catch (ArithmeticException expected) {
            overflow = true;
        }
        System.out.println("Large toNanos overflow: " + overflow);
        System.out.println("Zero is zero: "
            + Duration.ZERO.isZero());
        System.out.println("Plus millis: "
            + Duration.ofSeconds(1).plusMillis(250));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 DurationSecondsNanosDemo.java
java DurationSecondsNanosDemo
```

**Exact stdout:**

```text
Base: PT1M30.123456789S
Parts: 90s, 123456789ns
Base millis: 90123
Base nanos: 90123456789
Normalized: PT2.5S
Negative 1ns parts: -1,999999999
Negative 1ns total: -1
Negative 1ms: PT-0.001S
Parsed P1DT2H: PT26H
Between: PT2.000000001S
Reverse: PT-2.000000001S
Round trip: true
36h toDays: 1
DST local: PT2H
DST actual: PT1H
Paris day hours: 23
Standard day hours: 24
Large toNanos overflow: true
Zero is zero: true
Plus millis: PT1.25S
```

### 11.1. Explanation of Each Result Group

- `base` is 90.123456789 seconds. `toMillis` drops the fraction smaller than 1 ms, while `toNanos` preserves the full length accurately since the total fits in `long`.
- `ofSeconds(1, 1_500_000_000)` automatically normalizes to 2.5 seconds. For minus 1 ns, `getSeconds == -1` and `getNano == 999999999`, matching the seconds+nanos formula.
- `Duration.parse("P1DT2H")` computes one 24-hour day plus 2 hours and prints `PT26H`.
- The two fixed `Instant` values are 2 seconds + 1 ns apart; reversing the order makes the duration negative, and adding the interval to the start yields the exact end instant.
- 36 hours contains only **one whole standard 24h day**; `toDays` does not return `1.5` because the return type is `long`.
- DST in Paris creates a **2-hour wall-clock difference** but **1 hour of real elapsed time**, while the local date 2024-03-31 is only 23 hours long.
- A very long duration is valid, yet `toNanos` can overflow; the program catches the exception and prints a boolean, avoiding reliance on runtime exception messages.
- `Duration.ZERO` has zero length, and `plusMillis(250)` on 1 second produces a new 1.25-second object.

## 12. Value-Based Semantics, Comparison, and Use as Data Keys

`Duration` is immutable and thread-safe. Two durations with the same length are **interchangeable values**:

```java
Duration first = Duration.ofMillis(1000);
Duration second = Duration.ofSeconds(1);

boolean equal = first.equals(second); // true
boolean sameHash = first.hashCode() == second.hashCode();
// true
```

Do not compare with `==` to check whether two durations are equal, because Java makes no guarantees about object identity for value-based classes. Do not use `Duration` as a `synchronized(duration)` monitor or rely on `System.identityHashCode(duration)`. `Duration.compareTo` and `equals` compare **total length**, making them suitable for ordering and threshold checks.

An immutable `Duration` can be used as a `Map` key when there is a clear business reason; however, do not abuse identity or build complex structures merely to replace a clearly named timeout field.

## 13. Common Mistakes When Working with Seconds/Nanoseconds

### 13.1. `getNano()` Is Not Total Nanoseconds

**Wrong:** taking `duration.getNano()` as total execution time and ignoring the seconds component. **Right:** use `toNanos` when known not to overflow, or use seconds+nanos.

### 13.2. Assuming a Negative Duration Must Have Negative Nanoseconds

**Wrong:** expecting `Duration.ofNanos(-1).getNano() == -1`. **Right:** the nanosecond component is always non-negative and is added to the negative seconds to form the final length.

### 13.3. Using `getSeconds()` for Truncation Toward Zero

**Wrong:** concluding `-1 ms` means `-1 whole seconds truncated`. **Right:** `getSeconds` is the normalized component; to truncate intentionally, use `truncatedTo` in Java 9+ or another explicitly defined rule.

### 13.4. Confusing `Duration.ofDays(1)` with a Calendar Day

**Wrong:** adding 24 hours across DST and expecting the same local time tomorrow. **Right:** use `plusDays`/`Period` on a zoned calendar type; `Duration` is for 24 elapsed hours.

### 13.5. Using Zoneless `LocalDateTime` to Measure Real Elapsed Time

**Wrong:** taking the difference between two local times across regions or across a DST shift and treating it as a timeline difference. **Right:** convert to `Instant` using explicit zone rules.

### 13.6. Using `LocalDate` to Compute Seconds Without Time or Zone

**Wrong:** assuming every calendar day has 86400 seconds. **Right:** use `Period`/`ChronoUnit.DAYS` for calendar days, or convert zoned day boundaries to instants when calculating elapsed seconds.

### 13.7. Assuming `toMillis()` Preserves Full Precision

**Wrong:** seeing `Duration.ofNanos(1).toMillis() == 0` and concluding the duration is zero. **Right:** keep appropriate precision and compare with `Duration.equals`.

### 13.8. Failing to Control Numeric Overflow

**Wrong:** assuming every valid duration can be converted into a `long nanos` total. **Right:** constrain the value domain, handle `ArithmeticException`, or use the seconds+nanos pair.

### 13.9. Zero Timeout Does Not Necessarily Mean "No Wait"

The meaning of zero depends on the API; some APIs treat it as **infinite wait**. After `toMillis()` turns a sub-millisecond interval into 0, operational bugs can occur. Check the contract and rounding policy.

### 13.10. Using `Instant.now()` as a Monotonic Benchmark Clock

`Instant.now()` is a wall clock. `System.nanoTime()` has an arbitrary origin but is suited for elapsed time; take differences and avoid comparing directly with epoch time. For accurate benchmarks, use JMH.

### 13.11. Using `truncatedTo` in Java 8

`Duration.truncatedTo` was **introduced in Java 9**. Code compiled with `--release 8` will fail with a missing method error. Do not confuse "the API still applies on modern JDKs" with "the API was already present in Java 8".

### 13.12. Comparing ISO Strings Instead of Duration Values

`Duration.parse("P1DT2H")` and `Duration.parse("PT26H")` have the same length. Literal `String` comparison treats them as different. Compare with `Duration.equals`.

## 14. Scenario-by-Scenario Decisions

| Scenario | Recommendation | Avoid |
| --- | --- | --- |
| 750ms HTTP timeout | `Duration.ofMillis(750)` | Unitless number `750` |
| Exact 2.5 seconds calculation | `Duration.ofSeconds(2,500_000_000)` | `double` without rounding rules |
| Measure short elapsed time | `System.nanoTime()` difference → `Duration.ofNanos` | Storing `nanoTime()` as a timestamp |
| Two UTC timestamps | `Duration.between(Instant,Instant)` | Stripping offset and doing local math |
| Add one calendar day | `ZonedDateTime.plusDays(1)` | `Duration.ofDays(1)` across DST |
| Find number of calendar months | `Period`/`ChronoUnit.MONTHS` | Dividing seconds by 30 days |
| Store long and exact durations | `seconds+nanos` pair | Forcing total nanos into `long` when out of range |
| Portable config string | `PT0.75S` with `Duration.parse` | `750ms` without a dedicated parser |
| Check if deadline has passed | `Duration.between(now,deadline).isNegative()` | Always calling `abs()` |
| Convert down to milliseconds | `toMillis` with precision/overflow checks | Trusting all nanos are retained |
| Code targeting Java 8 | `getSeconds`, `getNano`, `toMillis`, `toNanos` | `truncatedTo`, `toSeconds`, `to...Part` |
| Code targeting Java 17+ | Can additionally use `truncatedTo` and `Part` helpers | Forgetting version checks when backporting |

## 15. Self-Study Questions and Answers

1. **`Duration.ofNanos(-1).getSeconds()` and `getNano()`?** → `-1` and `999999999`. This pair accurately represents minus 1 nanosecond.
2. **Is `Duration.ofSeconds(1,1_500_000_000L)` valid?** → Yes. The result normalizes to `PT2.5S`.
3. **How many seconds long is `Duration.ofDays(1)`?** → Exactly `86400` seconds, based on a standard 24h day.
4. **`Duration.ofHours(36).toDays()`?** → `1` whole day under the 24h/day rule.
5. **Reversing `Duration.between(a,b)` to `between(b,a)`?** → Flips the sign while keeping the magnitude, if computable within range.
6. **`Duration.ofNanos(1).toMillis()`?** → `0`, because the length is smaller than one millisecond.
7. **Why can `toNanos` throw an exception?** → Total nanoseconds do not always fit in a `long`, even when seconds+nanos are valid.
8. **Paris 01:30→03:30 on 2024-03-31: what is the actual elapsed time?** → `1` hour; subtracting `LocalDateTime` alone gives `2` hours.
9. **Choose `Duration` or `Period` for "one month from now"?** → `Period.ofMonths(1)` or `plusMonths` on the appropriate calendar type.
10. **`Duration.parse("P1DT2H").toString()`?** → `PT26H`, because a day is counted as 24 hours.
11. **Can `Duration.truncatedTo` be used when compiling with `--release 8`?** → No; the method appeared in Java 9.
12. **Does `Duration` guarantee 1 ns system clock accuracy?** → No; it has representational resolution down to 1 ns, while the measurement source may be less accurate.
13. **Is `System.nanoTime()` a Unix timestamp?** → No; only use differences for elapsed time.
14. **What does `Duration.ZERO.isZero()` return?** → `true`; `isNegative()` returns `false`.
15. **How to design a 500ms wait API unambiguously?** → Pass `Duration.ofMillis(500)`, or a numeric parameter named `timeoutMillis` with a clear contract.

## 16. Official Documentation (Maintained APIs)

APIs available in Java 8 and APIs introduced in Java 9+ have been clearly distinguished in this article; current reference sources:

- [`Duration` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html): seconds+nanos, negative values, `between`, `parse`, `truncatedTo`, and unit conversions.
- [`Duration` — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/time/Duration.html): verifying the `Since: 9` milestone of `truncatedTo` and new helpers.
- [`Instant` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): absolute points on the timeline and nanosecond fraction.
- [`Period` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html): calendar year-month-day intervals.
- [`ZonedDateTime` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): adding real hours vs. adding calendar days in a zone.
- [`LocalDateTime` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html): date-time values without a zone.
- [`ChronoUnit` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html): exact-length and estimated time units.
- [`System.nanoTime()` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html): elapsed difference measurement with an arbitrary origin.
- [JMH — OpenJDK Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): Java benchmarking with proper warm-up and measurement methodology.
