# OffsetDateTime and OffsetTime in Java: Points in Time, UTC Offsets, and Conversions

## 1. Lesson Objectives

In `java.time`, **`OffsetDateTime`** represents *local date + time + UTC offset* (e.g., `2026-11-06T09:15:30+07:00`), whereas **`OffsetTime`** represents only *time of day + UTC offset* (e.g., `09:15:30+07:00`). This difference—"whether a date is present or not"—determines whether a value contains enough information to pinpoint **an absolute point in time** on the timeline.

Both classes were introduced in **Java 8** and remain current APIs. They are immutable, thread-safe, and support fractional seconds down to nanoseconds. They are *value-based classes*; compare them using `equals` or API comparison methods, do not use identity (`==`) to check equivalence, and do not use instances as `synchronized` lock objects.

After this lesson, you will be able to:

- Distinguish `OffsetDateTime`, `OffsetTime`, `Instant`, `LocalDateTime`, and `ZonedDateTime`.
- Create, parse, and format date-times with offsets from ISO-8601 data.
- Change UTC offsets with two distinct intents: **preserving the instant** or **preserving the local time**.
- Understand `equals`, `isEqual`, `compareTo`, and timeline ordering.
- Convert `OffsetDateTime` to `Instant`, while `OffsetTime` must first be combined with a date.
- Recognize when `ZoneId` with DST rules is needed instead of a fixed offset.
- Use `Clock` for deterministic tests; avoid discrepancies caused by the host machine or default time zone.
- Choose suitable data types for APIs, databases, schedules, timestamps, and inter-system communication.

This lesson uses standalone programs targeting **Java 17+** and notes any APIs newer than Java 8. Background concepts do not rely on old/legacy date-time classes.

## 2. What Is a UTC Offset? How Does It Differ from a Regional Time Zone?

A **UTC offset** is the shift of a local clock relative to UTC, typically written `Z` (equal to `+00:00`), `+07:00`, `-05:00`, or `+05:30`.

Example:

```text
Local time: 09:15:30+07:00
UTC time:   02:15:30Z

Conceptual formula:
UTC = LocalDateTime - UTC offset
```

`ZoneOffset` is a special kind of `ZoneId` representing **a fixed offset**. It holds no history or rules for offset changes across dates. In Java, offsets are bounded within the valid range of approximately `-18:00` to `+18:00`. Do not use a fixed offset in place of a geographic region that has DST or historical policy changes.

Meanwhile, **`ZoneId.of("Europe/Paris")`** describes a time-zone region with rules. At a specific instant, the region's rules determine the effective offset; for instance, in defined historical years, Paris can use `+01:00` in winter and `+02:00` in summer. An `OffsetDateTime` stores **the chosen offset at that point in time**, without retaining the full region name or future rules.

**Summary:** an offset answers "how many seconds/minutes from UTC?", while a region zone answers "which time rules apply on a given calendar date?". These two questions are related, not identical.

## 3. Comparison Table of Essential Time Types

| Type | Date | Time | UTC Offset | Zone Rules | Determines an Instant? |
| --- | --- | --- | --- | --- | --- |
| `LocalTime` | No | Yes | No | No | No |
| `OffsetTime` | No | Yes | Yes | No | **Not yet**, missing date |
| `LocalDateTime` | Yes | Yes | No | No | **Not yet**, missing offset/zone |
| `OffsetDateTime` | Yes | Yes | Yes | No | **Yes** |
| `ZonedDateTime` | Yes | Yes | Yes at that time | Has `ZoneId`/rules | **Yes** |
| `Instant` | Point on UTC timeline | Absolute moment semantics | Referenced to UTC | No | **Yes** |

`OffsetDateTime` is suitable when a protocol sends a point in time with an explicit offset, such as `2026-11-06T09:15:30+07:00`. That data suffices to compute the UTC instant. `OffsetTime` is suitable when a protocol only exchanges time-of-day with an offset and no date has been selected yet.

**Do not assume:** a value `09:00+07:00` by itself points to the same event on every date. A date is mandatory if you want to store a record occurring at a specific point in time.

## 4. Creating `OffsetDateTime` with `parse`, `of`, and `ofInstant`

`OffsetDateTime` provides common factories:

- `OffsetDateTime.parse(CharSequence)` — parses an ISO-8601 string with date, time, and offset.
- `OffsetDateTime.of(LocalDate, LocalTime, ZoneOffset)` or `of(LocalDateTime, ZoneOffset)` — combines known values.
- `OffsetDateTime.ofInstant(Instant, ZoneId)` — uses an absolute instant and a zone to produce the corresponding local representation.
- `OffsetDateTime.now(Clock)` — obtains the current moment from an injected clock, helpful for testing.

Save `OffsetDateTimeBasicsDemo.java`:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import java.time.ZoneOffset;

public class OffsetDateTimeBasicsDemo {
    public static void main(String[] args) {
        OffsetDateTime value = OffsetDateTime.parse(
                "2026-11-06T09:15:30.123456789+07:00");

        LocalDateTime local = value.toLocalDateTime();
        Instant utc = value.toInstant();
        OffsetTime timeOnly = value.toOffsetTime();

        System.out.println("value = " + value);
        System.out.println("local = " + local);
        System.out.println("offset = " + value.getOffset());
        System.out.println("utc = " + utc);
        System.out.println("nano = " + value.getNano());
        System.out.println("timeOnly = " + timeOnly);

        OffsetDateTime built = OffsetDateTime.of(
                local, ZoneOffset.ofHours(7));
        System.out.println("reconstructed = " +
                built.equals(value));
    }
}
```

Compile and run:

```bash
javac OffsetDateTimeBasicsDemo.java
java OffsetDateTimeBasicsDemo
```

Output:

```text
value = 2026-11-06T09:15:30.123456789+07:00
local = 2026-11-06T09:15:30.123456789
offset = +07:00
utc = 2026-11-06T02:15:30.123456789Z
nano = 123456789
timeOnly = 09:15:30.123456789+07:00
reconstructed = true
```

`OffsetDateTime` stores a `LocalDateTime` and an offset. `toInstant()` converts to UTC without discarding nanoseconds. `toOffsetTime()` **drops the date**, so do not use its result in place of a full date-time timestamp.

### 4.1. `ofInstant(instant, zone)` and the UTC Time Source

If you already have an `Instant`, keep it as the **source of truth for the point in time**. When displaying for a region:

```java
Instant time = Instant.parse("2026-01-01T00:00:00Z");
OffsetDateTime offsetDateTime =
        OffsetDateTime.ofInstant(
                time, ZoneOffset.ofHours(7));
```

*This snippet uses `java.time` and must be placed inside a method or program with appropriate imports.* The result is `2026-01-01T07:00+07:00`. When passing a regional `ZoneId` to `ofInstant`, the region's rules determine the exact offset at that instant.

## 5. How Do `withOffsetSameInstant` and `withOffsetSameLocal` Differ?

These are two of the most bug-prone methods:

- `withOffsetSameInstant(newOffset)`: **preserves the UTC point in time**, shifting the local time to match the new offset.
- `withOffsetSameLocal(newOffset)`: **preserves the local date/time fields**, changing the offset and thus **typically changing the instant**.

Save `OffsetDateTimeConversionDemo.java`:

```java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public class OffsetDateTimeConversionDemo {
    public static void main(String[] args) {
        OffsetDateTime original = OffsetDateTime.parse(
                "2026-01-15T10:00+07:00");

        OffsetDateTime sameInstant =
                original.withOffsetSameInstant(ZoneOffset.UTC);
        OffsetDateTime sameLocal =
                original.withOffsetSameLocal(ZoneOffset.UTC);

        System.out.println("original = " + original);
        System.out.println("sameInstant = " + sameInstant);
        System.out.println("sameLocal = " + sameLocal);
        System.out.println("instantPreserved = " +
                original.toInstant().equals(
                        sameInstant.toInstant()));
        System.out.println("localPreserved = " +
                original.toLocalDateTime().equals(
                        sameLocal.toLocalDateTime()));
        System.out.println("localChangesInstant = " +
                !original.toInstant().equals(
                        sameLocal.toInstant()));
    }
}
```

```bash
javac OffsetDateTimeConversionDemo.java
java OffsetDateTimeConversionDemo
```

```text
original = 2026-01-15T10:00+07:00
sameInstant = 2026-01-15T03:00Z
sameLocal = 2026-01-15T10:00Z
instantPreserved = true
localPreserved = true
localChangesInstant = true
```

Changing offset from +07:00 to UTC:

- To **display the same meeting** in UTC → `withOffsetSameInstant(UTC)` gives `03:00Z`.
- To keep the text "10:00" while **reassigning** the UTC offset → `withOffsetSameLocal(UTC)` gives `10:00Z`, which is **7 hours later**.

`OffsetDateTime` is immutable: both methods return a new object. Changing the offset does **not** mutate the original instance. `withOffsetSameInstant` can throw `DateTimeException` on values near the edges of the date-time range if the result exceeds supported bounds.

**Rule:** When transferring timestamps between systems while referring to the same event, use `withOffsetSameInstant` or `toInstant`. Only use `withOffsetSameLocal` when business logic genuinely intends to *reinterpret the same local clock under a new offset*, not to "convert time zones".

## 6. `equals`, `isEqual`, `compareTo`, and `timeLineOrder`

Two `OffsetDateTime` values can have **different display date/times and offsets** while pointing to the **same UTC instant**:

```text
2026-06-01T09:00+07:00
2026-06-01T02:00Z

Both = 2026-06-01T02:00:00Z
```

Yet Java distinguishes:

- `equals(other)`: compares **local date-time + offset**.
- `isEqual(other)`: compares **instant on the timeline**.
- `isBefore`/`isAfter`: compares **instants**, without requiring matching local times.
- `compareTo`: compares **instants first**; if instants tie, compares local date-time for consistency with `equals`.
- `OffsetDateTime.timeLineOrder()`: a `Comparator` that checks **only the instant**, so two different-offset views of the same instant compare equal (`0`).

Save `OffsetDateTimeComparisonDemo.java`:

```java
import java.time.OffsetDateTime;
import java.util.Set;
import java.util.TreeSet;

public class OffsetDateTimeComparisonDemo {
    public static void main(String[] args) {
        OffsetDateTime hcm = OffsetDateTime.parse(
                "2026-06-01T09:00+07:00");
        OffsetDateTime utc = OffsetDateTime.parse(
                "2026-06-01T02:00Z");

        System.out.println("equals = " + hcm.equals(utc));
        System.out.println("sameInstant = " + hcm.isEqual(utc));
        System.out.println("isBefore = " + hcm.isBefore(utc));
        System.out.println("compareToZero = " +
                (hcm.compareTo(utc) == 0));
        System.out.println("timelineZero = " +
                (OffsetDateTime.timeLineOrder()
                        .compare(hcm, utc) == 0));

        Set<OffsetDateTime> byValue = new TreeSet<>();
        byValue.add(hcm);
        byValue.add(utc);

        Set<OffsetDateTime> byInstant = new TreeSet<>(
                OffsetDateTime.timeLineOrder());
        byInstant.add(hcm);
        byInstant.add(utc);

        System.out.println("valueSetSize = " + byValue.size());
        System.out.println("instantSetSize = " +
                byInstant.size());
    }
}
```

```bash
javac OffsetDateTimeComparisonDemo.java
java OffsetDateTimeComparisonDemo
```

```text
equals = false
sameInstant = true
isBefore = false
compareToZero = false
timelineZero = true
valueSetSize = 2
instantSetSize = 1
```

Key points when using collections:

- `HashSet<OffsetDateTime>` uses `equals`/`hashCode`, so it retains two different representations of the same instant.
- `TreeSet` by default uses `compareTo`, and can also retain both due to the local tie-breaker.
- `TreeSet` with `timeLineOrder()` treats two values with the same instant as **duplicate comparison keys** and retains only one element. This is an intentional choice when business logic requires deduplicating on the timeline.

Never assert that `compareTo == 0` is equivalent to `isEqual`. If you want to test "did two events occur at the same time?", use `isEqual` or compare two `Instant` values.

## 7. `OffsetTime`: Time of Day Plus Offset, **Without a Date**

`OffsetTime` stores `LocalTime` and `ZoneOffset`, e.g., `09:15:30.123456789+07:00`. It is useful for a time field in a protocol or schedule that only needs time + offset, but it **has no date**, and therefore **cannot be directly converted into an absolute `Instant`**.

Familiar factories and methods:

- `OffsetTime.parse("09:15+07:00")`.
- `OffsetTime.of(LocalTime.of(9, 15), ZoneOffset.ofHours(7))`.
- `getHour()`, `getMinute()`, `getSecond()`, `getNano()`, `getOffset()`.
- `toLocalTime()` — drops the offset, leaving only the local clock time.
- `withOffsetSameInstant(...)` and `withOffsetSameLocal(...)` — similar meanings, but with a caveat when crossing midnight.
- `atDate(LocalDate)` — combines with a date to form an `OffsetDateTime`.
- `toEpochSecond(LocalDate)` — converts using a supplied date (**available since Java 9**).

Save `OffsetTimeBasicsDemo.java`:

```java
import java.time.LocalDate;
import java.time.OffsetTime;
import java.time.ZoneOffset;

public class OffsetTimeBasicsDemo {
    public static void main(String[] args) {
        OffsetTime original = OffsetTime.parse(
                "09:15:30.123456789+07:00");

        OffsetTime utcTime =
                original.withOffsetSameInstant(ZoneOffset.UTC);
        OffsetTime relabeled =
                original.withOffsetSameLocal(ZoneOffset.UTC);

        System.out.println("time = " + original);
        System.out.println("local = " + original.toLocalTime());
        System.out.println("offset = " + original.getOffset());
        System.out.println("nano = " + original.getNano());
        System.out.println("utcClock = " + utcTime);
        System.out.println("relabeled = " + relabeled);

        System.out.println("dated = " +
                original.atDate(LocalDate.of(2026, 11, 6)));
        System.out.println("instant = " +
                original.atDate(LocalDate.of(2026, 11, 6))
                        .toInstant());
    }
}
```

```bash
javac OffsetTimeBasicsDemo.java
java OffsetTimeBasicsDemo
```

```text
time = 09:15:30.123456789+07:00
local = 09:15:30.123456789
offset = +07:00
nano = 123456789
utcClock = 02:15:30.123456789Z
relabeled = 09:15:30.123456789Z
dated = 2026-11-06T09:15:30.123456789+07:00
instant = 2026-11-06T02:15:30.123456789Z
```

Here, once the date `2026-11-06` is supplied, `OffsetTime.atDate(...)` produces an `OffsetDateTime` with enough data to call `toInstant()`. With only `09:15+07:00`, there is no valid way to "guess" a unique instant—that same time of day can occur on countless different dates.

### 7.1. What Information Does Converting `OffsetDateTime` to `OffsetTime` Lose?

`someOffsetDateTime.toOffsetTime()` keeps **local time + offset** but **discards the date**. This is a lossy conversion. To reconstruct the original instant, you must store or know the exact corresponding local date. Otherwise, `toOffsetTime()` is unsuitable for storing past events in a log table.

## 8. Midnight Trap: `OffsetTime.withOffsetSameInstant` Cannot Preserve a Missing Date

`OffsetTime.withOffsetSameInstant` adjusts the time by the offset difference and refers to the same instant on **an implied date**. However, `OffsetTime` contains no date, so when changing the offset wraps the clock past `00:00`, the result only retains the **wrapped time within a single day**, losing the information that it "shifted to the previous/next day".

Example:

```text
Assumed local date: 2026-05-02
00:30+02:00  => UTC 2026-05-01T22:30Z (PREVIOUS DAY)
Convert time to UTC offset (OffsetTime alone):
22:30Z       => no longer records that UTC is 2026-05-01
```

If you attach **the same original local date** to `22:30Z`, you create an instant **exactly 24 hours too late**. Therefore, to convert accurately when midnight wraparound is possible, **attach the date first and then convert the `OffsetDateTime`**.

Save `OffsetTimeMidnightDemo.java`:

```java
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import java.time.ZoneOffset;

public class OffsetTimeMidnightDemo {
    public static void main(String[] args) {
        LocalDate localDate = LocalDate.of(2026, 5, 2);
        OffsetTime original = OffsetTime.parse("00:30+02:00");

        OffsetTime utcTimeOnly =
                original.withOffsetSameInstant(ZoneOffset.UTC);

        OffsetDateTime dated = original.atDate(localDate);
        OffsetDateTime correctUTC =
                dated.withOffsetSameInstant(ZoneOffset.UTC);
        OffsetDateTime wrongIfSameDate =
                utcTimeOnly.atDate(localDate);

        System.out.println("original = " + original);
        System.out.println("utcTimeOnly = " + utcTimeOnly);
        System.out.println("dated = " + dated);
        System.out.println("correctUTC = " + correctUTC);
        System.out.println("wrongIfSameDate = " +
                wrongIfSameDate);
        System.out.println("sameInstant = " +
                correctUTC.isEqual(wrongIfSameDate));
    }
}
```

```bash
javac OffsetTimeMidnightDemo.java
java OffsetTimeMidnightDemo
```

```text
original = 00:30+02:00
utcTimeOnly = 22:30Z
dated = 2026-05-02T00:30+02:00
correctUTC = 2026-05-01T22:30Z
wrongIfSameDate = 2026-05-02T22:30Z
sameInstant = false
```

This is the most critical distinction in data modeling: time-of-day + offset **carries no date**, so it cannot automatically preserve an absolute timestamp across midnight transitions. In scheduling systems, the date belongs to a separate **calendar entity**; for events, use `Instant` or `OffsetDateTime` from the start.

## 9. Comparing `OffsetTime`: Same Implied Date, Not Dated Events

`OffsetTime` provides `equals`, `compareTo`, `isEqual`, `isBefore`, and `isAfter`:

- `equals` compares local time **and** offset.
- `isEqual`/`isBefore`/`isAfter` project both values onto **the same assumed date** and then compare their equivalent UTC instants.
- `compareTo` compares the equivalent UTC order first, then local time if UTC ties to remain consistent with `equals`.

The "same assumed date" premise means `OffsetTime` is suitable for **comparing time-of-day representations**, not for comparing two dateless events.

Save `OffsetTimeComparisonDemo.java`:

```java
import java.time.OffsetTime;

public class OffsetTimeComparisonDemo {
    public static void main(String[] args) {
        OffsetTime a = OffsetTime.parse("10:00+02:00");
        OffsetTime b = OffsetTime.parse("08:00Z");
        OffsetTime c = OffsetTime.parse("09:00Z");

        System.out.println("equals = " + a.equals(b));
        System.out.println("isEqual = " + a.isEqual(b));
        System.out.println("compareToZero = " +
                (a.compareTo(b) == 0));
        System.out.println("aBeforeC = " + a.isBefore(c));
        System.out.println("aLocal = " + a.toLocalTime());
        System.out.println("bLocal = " + b.toLocalTime());
    }
}
```

```bash
javac OffsetTimeComparisonDemo.java
java OffsetTimeComparisonDemo
```

```text
equals = false
isEqual = true
compareToZero = false
aBeforeC = true
aLocal = 10:00
bLocal = 08:00
```

`10:00+02:00` and `08:00Z` correspond to **the same UTC time** if placed on the same date. However, the two representations are not `equals`. `compareTo` also breaks ties by local time, so two values with the same UTC time can still yield a non-zero result.

**Do not equate** `OffsetTime.isEqual` with two appointments on **two different dates** occurring at the same instant. For events, call `OffsetTime.atDate(...)` with each event's actual date and then compare `OffsetDateTime`/`Instant`.

## 10. A Fixed Offset Does Not Replace `ZoneId` and DST Rules

An offset `+02:00` only specifies a current UTC shift; it **does not know** whether Paris has summer/winter time, when DST starts, or historical/current policy. If a business rule is "meet at 09:00 Paris time every day of the year", you must store **`LocalTime` + `ZoneId`** along with date selection rules, or store appointments using `ZonedDateTime`/an appropriate schedule model.

Examples of projecting the same instant into Paris and converting an `OffsetDateTime` to `ZonedDateTime`:

- `OffsetDateTime.atZoneSameInstant(zone)`: preserves the instant, choosing the date/time in the target zone per regional rules.
- `OffsetDateTime.atZoneSimilarLocal(zone)`: tries to preserve local date-time while applying the zone's gap/overlap rules; **often changes the instant**.
- `OffsetDateTime.toZonedDateTime()`: uses **the offset itself** as the zone; it does not automatically recover a historical region name.
- `OffsetDateTime.ofInstant(instant, zone)`: uses the instant to find the offset per regional rules.

Save `OffsetZoneRulesDemo.java`:

```java
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class OffsetZoneRulesDemo {
    public static void main(String[] args) {
        OffsetDateTime value =
                OffsetDateTime.parse("2024-07-01T12:00+07:00");
        ZoneId paris = ZoneId.of("Europe/Paris");

        ZonedDateTime sameInstant =
                value.atZoneSameInstant(paris);
        ZonedDateTime similarLocal =
                value.atZoneSimilarLocal(paris);

        System.out.println("original = " + value);
        System.out.println("sameInstant = " + sameInstant);
        System.out.println("similarLocal = " + similarLocal);
        System.out.println("instantPreserved = " +
                value.toInstant().equals(
                        sameInstant.toInstant()));
        System.out.println("similarChangesInstant = " +
                !value.toInstant().equals(
                        similarLocal.toInstant()));
        System.out.println("offsetAsZone = " +
                value.toZonedDateTime().getZone());
    }
}
```

```bash
javac OffsetZoneRulesDemo.java
java OffsetZoneRulesDemo
```

```text
original = 2024-07-01T12:00+07:00
sameInstant = 2024-07-01T07:00+02:00[Europe/Paris]
similarLocal = 2024-07-01T12:00+02:00[Europe/Paris]
instantPreserved = true
similarChangesInstant = true
offsetAsZone = +07:00
```

At the same July 2024 instant, Paris is at `+02:00`; the same-instant version displays `07:00`, while the similar-local version keeping `12:00` represents a **different** event. `toZonedDateTime().getZone()` only returns `+07:00`; it cannot infer that it once belonged to `Asia/Ho_Chi_Minh` or any other specific zone.

**DST Note:** When a local time falls within a *gap* (nonexistent) or *overlap* (occurs twice) of a regional zone, constructing a `ZonedDateTime` requires a resolution rule. `atZoneSimilarLocal` has API-defined resolution behavior, but you must verify whether it matches your business policy. When an instant is already determined, `atZoneSameInstant` avoids ambiguity when displaying in another zone.

## 11. Recurring Work Schedules: Why Is `OffsetTime` Not Enough?

Suppose the business rule is "system opens at **09:00 Paris time** every day". If you store `OffsetTime.parse("09:00+01:00")` and use it in summer, 09:00 at offset +01:00 **differs** from the actual 09:00 in zone `Europe/Paris` when the region uses +02:00.

Instead, store:

- `LocalTime.of(9, 0)` — the specified wall/civil time.
- `ZoneId.of("Europe/Paris")` — the region with rules.
- `LocalDate` of the date to schedule.

Then construct a `ZonedDateTime` for the **specific date**. Save `RecurringScheduleDemo.java`:

```java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.OffsetTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class RecurringScheduleDemo {
    public static void main(String[] args) {
        LocalTime opening = LocalTime.of(9, 0);
        ZoneId region = ZoneId.of("Europe/Paris");

        ZonedDateTime winter = LocalDate
                .of(2024, 1, 15).atTime(opening).atZone(region);
        ZonedDateTime summer = LocalDate
                .of(2024, 7, 15).atTime(opening).atZone(region);

        OffsetTime fixed = OffsetTime.parse("09:00+01:00");

        System.out.println("winter = " +
                winter.toOffsetDateTime());
        System.out.println("summer = " +
                summer.toOffsetDateTime());
        System.out.println("fixed = " + fixed);
        System.out.println("sameSummerOffset = " +
                fixed.getOffset().equals(summer.getOffset()));
    }
}
```

```bash
javac RecurringScheduleDemo.java
java RecurringScheduleDemo
```

```text
winter = 2024-01-15T09:00+01:00
summer = 2024-07-15T09:00+02:00
fixed = 09:00+01:00
sameSummerOffset = false
```

Document the policy for when DST causes a local time to **not exist** or **repeat**. `LocalTime + ZoneId` is a more suitable data foundation than `OffsetTime`, though you still need to handle dates and gap/overlap rules when converting to an instant.

`OffsetTime` is valuable when the offset is genuinely **part of a fixed data contract** (e.g., a protocol specifying "09:00 at offset +07:00" without relying on regional rules), rather than for every case involving a city's local time zone.

## 12. ISO-8601 Parsing and Formatting for `OffsetDateTime`/`OffsetTime`

Java provides built-in ISO-8601 support:

- `OffsetDateTime.parse("2026-08-10T14:05:06.123456789+05:30")`.
- `OffsetTime.parse("14:05:06.123456789+05:30")`.
- `DateTimeFormatter.ISO_OFFSET_DATE_TIME` and `ISO_OFFSET_TIME`.
- `DateTimeFormatter.ofPattern(...)` when a protocol needs a specific presentation.
- `DateTimeParseException` when the string is invalid or missing required fields.

Save `OffsetParsingFormattingDemo.java`:

```java
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;

public class OffsetParsingFormattingDemo {
    public static void main(String[] args) {
        OffsetDateTime dateTime = OffsetDateTime.parse(
                "2026-08-10T14:05:06.123456789+05:30");
        OffsetTime time = OffsetTime.parse(
                "14:05:06.123456789+05:30");

        DateTimeFormatter dateFormatter = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm:ss XXX",
                        Locale.ROOT);
        DateTimeFormatter timeFormatter = DateTimeFormatter
                .ofPattern("HH:mm XXX", Locale.ROOT);

        System.out.println("isoDateTime = " + dateTime);
        System.out.println("isoTime = " + time);
        System.out.println("customDate = " +
                dateTime.format(dateFormatter));
        System.out.println("customTime = " +
                time.format(timeFormatter));

        try {
            OffsetDateTime.parse("2026-02-30T10:00+07:00");
            System.out.println("unexpected");
        } catch (DateTimeParseException e) {
            System.out.println("invalid date rejected");
        }
    }
}
```

```bash
javac OffsetParsingFormattingDemo.java
java OffsetParsingFormattingDemo
```

```text
isoDateTime = 2026-08-10T14:05:06.123456789+05:30
isoTime = 14:05:06.123456789+05:30
customDate = 2026-08-10 14:05:06 +05:30
customTime = 14:05 +05:30
invalid date rejected
```

The `XXX` format pattern renders ISO offsets such as `+05:30` or `Z`. `OffsetDateTime.toString()`/`OffsetTime.toString()` may omit the seconds field when it is 0; do not rely on a **fixed string length from `toString()`** to parse an arbitrary protocol. If you need exactly nine fractional second digits or another layout, build an explicit formatter with `DateTimeFormatterBuilder` and run round-trip tests.

### 12.1. What to Do When Parsing a String Missing an Offset?

`OffsetDateTime.parse("2026-08-10T14:05")` is invalid because it lacks an offset. `LocalDateTime.parse(...)` can read such a date-time string, but it cannot produce an instant until **the user/contract** specifies the applicable offset or zone.

Similarly, `OffsetTime.parse("14:05")` lacks an offset; it can be parsed with `LocalTime.parse("14:05")`, but constructing an `OffsetTime` requires supplying a **well-founded `ZoneOffset`**. Do not automatically default to the host machine's offset or `UTC` unless the protocol defines that behavior.

### 12.2. UTC Notations `Z` and `+00:00`

`Z` is UTC offset 0. When parsing an ISO string containing `+00:00`, Java typically normalizes `ZoneOffset.UTC` to `Z` when printing. Textual forms may differ despite having the same offset meaning; use temporal objects or contract-compliant formatters rather than naive raw string comparison.

## 13. `now()` and Writing Unit Tests Independent of the Host Timezone

Both classes offer `now()`, `now(ZoneId)`, and `now(Clock)`. With methods that do not take a `Clock`, real values depend on the system clock; `now()` additionally depends on the machine's default zone.

To test deterministically, use `Clock.fixed(...)` with an explicit `ZoneOffset` or `ZoneId`:

Save `OffsetClockDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import java.time.ZoneOffset;

public class OffsetClockDemo {
    public static void main(String[] args) {
        Instant fixed =
                Instant.parse("2026-01-01T00:00:00Z");
        Clock plusSeven =
                Clock.fixed(fixed, ZoneOffset.ofHours(7));
        Clock utc =
                Clock.fixed(fixed, ZoneOffset.UTC);

        OffsetDateTime dateTime =
                OffsetDateTime.now(plusSeven);
        OffsetTime time = OffsetTime.now(plusSeven);

        System.out.println("dateTime = " + dateTime);
        System.out.println("time = " + time);
        System.out.println("utc = " +
                OffsetDateTime.now(utc));
        System.out.println("sameInstant = " +
                fixed.equals(dateTime.toInstant()));
    }
}
```

```bash
javac OffsetClockDemo.java
java OffsetClockDemo
```

```text
dateTime = 2026-01-01T07:00+07:00
time = 07:00+07:00
utc = 2026-01-01T00:00Z
sameInstant = true
```

With `Clock.fixed`, results are testable without `Thread.sleep` or relying on the OS's "now". In production, choosing UTC or a regional zone should be decided by the service's policy. `OffsetDateTime.now()` remains a valid API, yet **injecting `Clock`** makes behavior testable and eliminates hidden dependencies on machine configuration.

## 14. Addition/Subtraction Arithmetic on `OffsetDateTime` and DST

`OffsetDateTime.plusDays(...)`, `plusHours(...)`, `minusMinutes(...)`, and `truncatedTo(...)` create new values; **the offset stays fixed** unless you call an offset-changing method. Therefore, `plusHours(24)` and `plusDays(1)` operate on a fixed offset and **do not re-check whether a zone observes DST**.

With `ZonedDateTime`, regional zone rules can change the offset when adding across timeline and calendar boundaries. For example, on the day DST ended in Paris in 2024: 2 actual hours after `01:30+02:00`, local time became `02:30+01:00`, rather than `03:30+02:00` as fixed-offset addition yields.

Save `OffsetArithmeticDstDemo.java`:

```java
import java.time.Duration;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class OffsetArithmeticDstDemo {
    public static void main(String[] args) {
        OffsetDateTime offsetDateTime =
                OffsetDateTime.parse(
                        "2024-10-27T01:30+02:00");
        ZonedDateTime zoned =
                offsetDateTime.atZoneSameInstant(
                        ZoneId.of("Europe/Paris"));

        OffsetDateTime offsetPlus2 =
                offsetDateTime.plusHours(2);
        ZonedDateTime zonePlus2 = zoned.plusHours(2);

        System.out.println("offsetPlus2 = " + offsetPlus2);
        System.out.println("zonePlus2 = " + zonePlus2);
        System.out.println("sameInstant = " +
                offsetPlus2.toInstant().equals(
                        zonePlus2.toInstant()));
        System.out.println("elapsedHours = " +
                Duration.between(
                        offsetDateTime.toInstant(),
                        zonePlus2.toInstant()).toHours());
    }
}
```

```bash
javac OffsetArithmeticDstDemo.java
java OffsetArithmeticDstDemo
```

```text
offsetPlus2 = 2024-10-27T03:30+02:00
zonePlus2 = 2024-10-27T02:30+01:00[Europe/Paris]
sameInstant = true
elapsedHours = 2
```

Even though the local hours and resulting offsets differ, both results represent the same instant 2 actual hours later. For a schedule "every day at 09:00 local time", `plusDays(1)` on `ZonedDateTime` following zone rules means something different from adding `Duration.ofHours(24)` on DST transition days. Distinguish "after one calendar day" from "after exactly 24 hours".

**Do not use `OffsetTime.plusHours(...)` as a tool for multi-day scheduling:** `OffsetTime` holds only time and offset, so adding across midnight **does not carry over a new date**; combining it with a pre-existing date afterward can produce an instant off by 24 hours.

## 15. Experience Choosing Data Types for APIs, Databases, and Business Logic

| Requirement | Recommended Type | Reason |
| --- | --- | --- |
| Recording when an event occurred | `Instant` or `OffsetDateTime` per contract | Contains full timeline info; `Instant` normalizes to UTC |
| Client sends date-time with explicit offset | `OffsetDateTime` | Parse/format preserves client-sent offset alongside instant |
| Only need time of day and fixed offset | `OffsetTime` | Not bound to a date; do not use as an event timestamp |
| Fixed opening hours in a DST region | `LocalTime` + `ZoneId` + date rules | Offset can change by date |
| Meeting schedule in a specific geographic region | `ZonedDateTime` | Preserves zone rules/gaps/overlaps |
| User-entered date-time with unknown zone | `LocalDateTime` | Does not yet denote an instant; rules must be completed |
| Cross-service communication needing consistency | `Instant`/UTC epoch or ISO offset with clear schema | Avoids host timezone dependency |
| Testing deadlines/timestamps | `Clock.fixed` and `now(clock)` | Deterministic data |

### 15.1. Keep the Client's Offset or Normalize to UTC?

Both needs can coexist:

- **Computing/sorting by point in time:** store `Instant` or a canonical timeline value.
- **Re-displaying the exact offset the client sent:** additionally store `ZoneOffset` or the `OffsetDateTime` string, depending on the contract.

If you only store `Instant`, you can display it in a new offset, yet **cannot determine the client's original offset from `Instant` alone**. If you only store `OffsetDateTime`, you can still obtain the instant via `toInstant()`, yet **cannot deduce the original `ZoneId` name**. One offset can be shared by multiple regions at the same point in time.

### 15.2. Database Precision and Nanoseconds

`OffsetDateTime`/`OffsetTime` can hold up to 9 fractional second digits. However, a database/driver/serializer/API might only store milliseconds or microseconds. Explicitly define granularity, round/truncate policy, offset-vs-zone semantics, and test **round-trips** between Java and storage.

Do not conclude that a column named `TIMESTAMP WITH TIME ZONE` in every DB always retains the original regional zone or offset: semantics vary across databases and drivers. Read the documentation for the specific engine rather than treating SQL type names as universal guarantees. Likewise, casting a timestamp to `long epochMillis` drops sub-millisecond fractions even if the original Java object has nanoseconds.

### 15.3. Impact of Zone Rules When Scheduling in the Future

If a recurring schedule is defined by **region name**, keep `ZoneId` so the JDK can apply valid rules per date. A fixed `OffsetTime` can introduce hour shifts when the region's offset changes. If historical rule changes occur, also consider **tzdb version** and update policies. That is why storing an offset and storing a regional zone name are two distinct requirements.

## 16. Error Handling and Edge Cases

| Situation | What Can Happen | Handling |
| --- | --- | --- |
| Parsing `OffsetDateTime` missing an offset | `DateTimeParseException` | Read with `LocalDateTime` if data truly has no offset; prompt for or apply explicit zone rules |
| Parsing a nonexistent date | `DateTimeParseException` | Validate ISO and report input error |
| Offset outside `ZoneOffset` range | `DateTimeException` | Validate offset part, do not silently coerce to UTC |
| `OffsetTime` used instead of a timestamp | Lacks a date, cannot identify an instant | Attach proper `LocalDate` or store `OffsetDateTime` from the start |
| Shifting `OffsetTime` across midnight | Loses date-rollover information | Attach date before calling `withOffsetSameInstant` on `OffsetDateTime` |
| Assigning offset with `withOffsetSameLocal` when only changing display | Alters the point in time | Use `withOffsetSameInstant` |
| Checking `equals` between two `OffsetDateTime` with same instant | Returns `false` if local/offset differ | Use `isEqual` or `Instant.equals` |
| Converting offset to a DST region using `ZoneOffset` | Ignores date-dependent transition rules | Use `ZoneId`/`ZonedDateTime` |
| Adding hours on `OffsetDateTime` across a DST day | Offset stays fixed | If regional intent applies, use `ZonedDateTime` |
| Using `now()` in unit tests | Tests may be flaky or timezone-skewed | Use `Clock.fixed(...)` and `now(clock)` |
| Sorting unnormalized ISO strings | Lexicographical order may not match instant order | Parse first, then compare on timeline |
| Treating `09:00+07:00` as regional opening hours forever | Breaks if zone changes law/offset | Store `LocalTime` + `ZoneId` + policy |
| Using `==` to compare two time objects | Checks identity, unsuitable for value-based classes | Use `equals`/`isEqual` |
| Using an `OffsetDateTime` as a `synchronized` lock | Violates recommendation for value-based classes | Use a dedicated lock object |

## 17. Exercises with Runnable Solutions

**Exercise 1 — One instant, two offsets.** Given `2026-12-10T09:30+07:00`. Convert to UTC while preserving the instant; print the UTC value and verify `isEqual`. Then convert the same value with `withOffsetSameLocal` and show the difference.

**Exercise 2 — Attaching a date to `OffsetTime`.** Given `08:45+07:00` and date `2026-12-10`. Create `OffsetDateTime`, convert to `Instant`. If `08:45+07:00` is changed to `01:45Z` before attaching the date, does it cross midnight in this example? What if the initial time were `00:30+07:00`?

**Exercise 3 — Timeline comparison.** Given two values with the same instant but different offsets. Why can `equals` be false while `isEqual` is true? In a `TreeSet`, should you choose `compareTo` or `timeLineOrder` if you only want one record per instant?

**Exercise 4 — Regional schedule.** If a job runs at 09:00 every day in Paris, explain why `OffsetTime.parse("09:00+01:00")` is insufficient for the whole year and propose an alternative data model.

**Exercise 5 — Testing with Clock.** Write a test snippet with `Clock.fixed(Instant, ZoneOffset.ofHours(7))` demonstrating that `OffsetDateTime.now(clock).toInstant()` remains the initial instant.

Runnable solution for exercises 1–3, save `OffsetPractice.java`:

```java
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import java.time.ZoneOffset;
import java.util.Set;
import java.util.TreeSet;

public class OffsetPractice {
    public static void main(String[] args) {
        OffsetDateTime original = OffsetDateTime.parse(
                "2026-12-10T09:30+07:00");
        OffsetDateTime utc =
                original.withOffsetSameInstant(ZoneOffset.UTC);
        OffsetDateTime relabeled =
                original.withOffsetSameLocal(ZoneOffset.UTC);

        System.out.println("utc = " + utc);
        System.out.println("preserved = " +
                original.isEqual(utc));
        System.out.println("relabeledPreserved = " +
                original.isEqual(relabeled));

        OffsetTime time = OffsetTime.parse("08:45+07:00");
        OffsetDateTime dated =
                time.atDate(LocalDate.of(2026, 12, 10));

        System.out.println("dated = " + dated);
        System.out.println("instant = " + dated.toInstant());

        Set<OffsetDateTime> byInstant = new TreeSet<>(
                OffsetDateTime.timeLineOrder());
        byInstant.add(original);
        byInstant.add(utc);

        System.out.println("distinctInstants = " +
                byInstant.size());
    }
}
```

```bash
javac OffsetPractice.java
java OffsetPractice
```

```text
utc = 2026-12-10T02:30Z
preserved = true
relabeledPreserved = false
dated = 2026-12-10T08:45+07:00
instant = 2026-12-10T01:45:00Z
distinctInstants = 1
```

**Explanation:** UTC for `09:30+07:00` is `02:30Z`; keeping local `09:30` and assigning UTC produces a different instant. `08:45+07:00` converted to UTC stays on the same date, whereas `00:30+07:00` falls on the **previous** UTC day, so the proper date must be kept in the data. `TreeSet` with `timeLineOrder()` deduplicates by instant rather than by offset/local time.

## 18. Pre-Application Checklist

- Do I need **date + time + offset** or only **time + offset**? Is a date missing to identify the instant?
- Does the data source store a **fixed offset**, or is it actually a **regional zone with DST**?
- When changing offsets, is my goal **preserving the instant** or **preserving the local time**?
- When handling real events, am I using `Instant`/`OffsetDateTime` instead of `OffsetTime`?
- Do I attach the date **before** converting `OffsetTime` across midnight?
- Does timeline event comparison properly use `isEqual`/`toInstant`/`timeLineOrder` rather than `equals` when offsets differ?
- Am I unknowingly calling `OffsetDateTime.toOffsetTime()` and dropping the date?
- For recurring schedules, do I store `LocalTime` + `ZoneId` and check DST gaps/overlaps?
- Do I parse ISO strings with explicit offsets and handle missing-offset/invalid-date inputs?
- Does the formatter preserve nanosecond digits and offsets per API/storage contract?
- Do tests inject `Clock.fixed`/`now(clock)` to avoid host timezone dependency?
- Do I avoid treating `ZoneOffset` as a region name or calling `toZonedDateTime()` to "recover" a region?
- Do date/time arithmetic operations match the semantics of "calendar day" vs. "actual duration"?
- When storing in a database, have I checked precision, timezone semantics, and round-trips?

## 19. Current Official Oracle Java Documentation

- `OffsetDateTime` — constructors, instant, compare, offset transformations, zone interop: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html
- `OffsetTime` — time + offset, comparison on implied date, atDate: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetTime.html
- `ZoneOffset` — fixed UTC offset: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneOffset.html
- `ZoneId` — region time-zone rules: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- `Instant` — timeline moment: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html
- `ZonedDateTime` — zone rules and daylight saving time: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html
- `Clock` — fixed clock for unit tests: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html
- `DateTimeFormatter` — ISO_OFFSET_DATE_TIME and ISO_OFFSET_TIME: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html

**Conclusion:** `OffsetDateTime` has sufficient date, time, and offset to represent **an instant**; `OffsetTime` has only time and offset and thus **cannot** identify an absolute timestamp without a date. `ZoneOffset` is a fixed shift, unlike `ZoneId` which is a regional rule set. Preserve the instant when changing display views, preserve the date when crossing midnight, and choose the right storage type for events versus recurring schedules.
