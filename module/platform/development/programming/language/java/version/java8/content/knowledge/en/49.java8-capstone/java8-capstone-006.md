# Multi-Timezone Scheduling with Clock and DateTimeFormatter

**Parent Topic:** Practice. **Problem:** Design scheduling between users across multiple time zones using the modern API in package `java.time`. This lesson focuses on `Instant`, `LocalDateTime`, `ZonedDateTime`, `ZoneId`, `ZoneRules`, `Clock`, and `DateTimeFormatter`; handling local time conversion, daylight saving time (DST), recurring appointments, locale-aware formatting, and deterministic time testing.

**Version:** The date-time APIs presented have existed since **Java 8** and remain supported on current JDKs. The sample program uses Java 17+ syntax, while `Clock`, `Instant`, `ZoneId`, `ZonedDateTime`, and `DateTimeFormatter` are all part of the Java 8 API.

> **Core rule:** A confirmed appointment needs a single point on the timeline (`Instant`). Each participant views that instant in their own time zone (`ZoneId`). When a user enters a local wall time for a future date, the application must explicitly handle cases where that time does not exist or occurs twice due to clock transitions. `Clock` lets you control the time source at runtime and in tests; `DateTimeFormatter` handles displaying and parsing date-times according to a chosen locale and time zone.

## 1. The Multi-Timezone Scheduling Problem

Suppose an organizer in Ho Chi Minh City schedules a meeting for 09:00 on 2026-11-06. An attendee in New York needs to know what local time the meeting occurs for them.

You cannot simply add or subtract a fixed number of hours, because the offset difference can vary by date. New York observes daylight saving time for part of the year; Ho Chi Minh City does not shift clocks seasonally. A meeting in July and a meeting in December can have different offsets.

Proper workflow:

1. Accept the calendar date and local wall time requested by the organizer.
2. Accept the organizer's regional time zone ID.
3. Verify whether the local time is valid under that zone's rules on that date.
4. Resolve any DST gap/overlap according to a published policy.
5. Convert to an `Instant` for storage and comparison.
6. Display the same `Instant` in each attendee's `ZoneId`.
7. Format the result using `DateTimeFormatter` and an appropriate `Locale`.

Example for 2026-11-06:

| Viewer | Time Zone | Local Time |
| --- | --- | --- |
| Organizer | `Asia/Ho_Chi_Minh` | 09:00, 06-11-2026 |
| Attendee | `America/New_York` | 21:00, 05-11-2026 |
| Standard timeline | UTC | 02:00, 06-11-2026 |

Both local times represent the exact same instant: `2026-11-06T02:00:00Z`. Never create two separate meetings for the two participants.

## 2. Distinguishing Date-Time Types in `java.time`

Each type represents a distinct concept. Choosing the right type matters more than choosing a pretty formatter.

| Type | Meaning | Use When |
| --- | --- | --- |
| `Instant` | A single point on the UTC timeline | Confirmed appointment instant, event timestamps, instant comparison |
| `LocalDate` | Calendar date without time or zone | Holidays, birth dates, calendar dates |
| `LocalTime` | Wall-clock time without date or zone | Store opening hours, shift start times |
| `LocalDateTime` | Local date and time without zone/offset | User-entered wall time before resolving a zone |
| `ZoneId` | Time zone ID, typically tied to regional rules | `Asia/Ho_Chi_Minh`, `America/New_York` |
| `ZoneOffset` | Specific offset relative to UTC, e.g. `+07:00` | An offset already fixed at a specific point |
| `OffsetDateTime` | Local date-time with a fixed offset | Timestamps with an offset when regional rules are unneeded |
| `ZonedDateTime` | Local date-time, offset, and regional time zone | Displaying/representing time under a region's rules |

### 2.1. `Instant` is the standard for comparing and storing confirmed timestamps

`Instant` has no display time zone. It represents seconds and nanoseconds since the UTC epoch `1970-01-01T00:00:00Z`.

```java
Instant meeting = Instant.parse("2026-11-06T02:00:00Z");

ZonedDateTime inHcm =
        meeting.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime inNewYork =
        meeting.atZone(ZoneId.of("America/New_York"));

System.out.println(inHcm);
System.out.println(inNewYork);
```

Both `ZonedDateTime` instances have the same `toInstant()`. When comparing moments in time, use `Instant` or instant-based comparisons; never compare two local-time strings.

### 2.2. `LocalDateTime` does not uniquely identify an instant

`LocalDateTime` holds only a calendar date and wall-clock time. The value `2026-11-01T01:30` may:
- Correspond to one instant if the zone has exactly one valid offset.
- Correspond to zero instants if clocks jump forward over that hour.
- Correspond to two instants if clocks fall back and repeat that hour.

Therefore, never store a bare `LocalDateTime` as the sole identifier for a confirmed appointment. You also need a `ZoneId` and resolution under that region's rules.

### 2.3. Regional `ZoneId` vs. fixed `ZoneOffset`

`ZoneOffset.of("+07:00")` always represents `+07:00`. It carries no historical or DST rules for any geographic region.

`ZoneId.of("Asia/Ho_Chi_Minh")` identifies a region whose rules are provided by `ZoneRulesProvider`. For a given instant, regional rules determine the active offset.

Use a regional ID when the user picks a location or when scheduling recurring appointments by local time. Use an offset when a protocol literally provides only an instant-specific offset.

Do not use abbreviations like `CST`, `IST`, or `EST` to store time zone selections. A single abbreviation can refer to different regions with different meanings and cannot replace a full regional zone ID.

## 3. Converting Between Time Zones

### 3.1. From local time to an instant

When the user picks 09:00 in Ho Chi Minh City:

```java
LocalDateTime requested =
        LocalDateTime.of(2026, 11, 6, 9, 0);

ZoneId organizerZone =
        ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime organizerTime =
        requested.atZone(organizerZone);

Instant meetingInstant = organizerTime.toInstant();
```

For normal dates and times, the region has one valid offset and conversion yields a single instant.

`ZonedDateTime.of(localDateTime, zone)` and `LocalDateTime.atZone(zone)` are convenient factories for zoned date-times. However, these factories apply default DST gap/overlap resolution policies automatically. For user-entered appointments, it is usually better to validate and ask for an explicit choice before confirming.

### 3.2. From an `Instant` to an attendee's local time

```java
ZoneId attendeeZone =
        ZoneId.of("America/New_York");

ZonedDateTime attendeeTime =
        meetingInstant.atZone(attendeeZone);
```

This is a safe conversion: the instant stays unchanged, and only the regional view changes.

If there are multiple attendees, perform the same conversion with each `ZoneId`. Never add/subtract hours manually and never reconstruct the instant from one attendee's displayed wall time.

### 3.3. Using the same `Instant` for all attendees

A scheduling system should store a canonical instant field, for example:

```java
record Appointment(
        Instant startsAt,
        Instant endsAt,
        String organizerZoneId,
        String requestedLocalDateTime,
        String selectedOffset) {
}
```

The extra fields record the organizer's intent for display and audit. `startsAt` and `endsAt` remain the source of truth for when the confirmed appointment occurs.

When displaying:
- Convert `startsAt` to the viewer's time zone.
- Format local time, offset, and zone ID.
- Optionally display the organizer's time as well for multi-region meetings.
- Always show the full calendar date when the meeting falls on the previous or next day in another zone.

## 4. Daylight Saving Time: Gaps and Overlaps

A regional time zone does not necessarily keep a fixed offset year-round. When clocks change, mapping a `LocalDateTime` to an `Instant` falls into three cases.

### 4.1. Normal: one valid offset

Most of the time, a local time has exactly one valid offset.

Example: `2026-11-06T09:00` in `America/New_York` has one valid offset under that date's rules.

### 4.2. Gap: the requested local time does not exist

When clocks spring forward, a span of local time is skipped. For example, in New York on 2026-03-08, clocks jump from 01:59:59 to 03:00:00. 02:30 never occurs.

`LocalDateTime` `2026-03-08T02:30` in `America/New_York` has **0 valid offsets**.

If an application silently shifts 02:30 to 03:30, the user may not notice their meeting moved. Policy should choose one of:
- Reject and ask the user to pick another time.
- Shift to the next valid instant.
- Shift by the gap length, if business rules allow.
- Apply a published rule for recurring schedules and notify users.

Never assume every gap is exactly one hour; some regions change offsets by different amounts.

### 4.3. Overlap: a local time occurs twice

When clocks fall back, a span of local time repeats. In New York on 2026-11-01, 01:30 happens twice:
- First occurrence at offset `-04:00`.
- Second occurrence at offset `-05:00`.

Thus `2026-11-01T01:30` in `America/New_York` has **2 valid offsets**, corresponding to two distinct instants one hour apart.

The application must define a policy:
- Choose the earlier occurrence.
- Choose the later occurrence.
- Ask the user to select the offset.
- For recurring schedules, apply a published, consistent policy.

Never present two options labeled simply "01:30". Include the offset or occurrence label, such as `01:30 UTC-04:00` and `01:30 UTC-05:00`.

### 4.4. `ZoneRules` reports the number of valid offsets

`ZoneRules.getValidOffsets(LocalDateTime)` returns the list of applicable offsets:

| Count | Case | Handling |
| ---: | --- | --- |
| 0 | Gap | Local time does not exist; inspect `getTransition` |
| 1 | Normal | Use the single offset |
| 2 | Overlap | Pick offset per policy or prompt the user |

The API documentation notes that in an overlap, the first element is the earlier offset and the second element is the later offset. The API also acknowledges the theoretical case of more than two offsets, so code can reject that unusual case rather than guessing.

```java
ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

ZoneRules rules = zone.getRules();
List<ZoneOffset> offsets = rules.getValidOffsets(local);

System.out.println(offsets);
System.out.println(rules.getTransition(local));
```

During a gap or overlap, `getTransition(local)` returns a `ZoneOffsetTransition` describing the transition, including before/after offsets and local transition bounds.

## 5. Writing an Explicit Local-Time Resolver

The following function:
- Rejects times falling in a gap.
- Uses the unique offset in normal cases.
- Allows selecting either the earlier or later occurrence in an overlap.
- Re-validates the choice using `ZonedDateTime.ofStrict`.

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.util.List;

public class LocalTimeResolver {
    enum OverlapChoice {
        EARLIER,
        LATER
    }

    public static ZonedDateTime resolve(
            LocalDateTime local,
            ZoneId zone,
            OverlapChoice choice) {

        ZoneRules rules = zone.getRules();
        List<ZoneOffset> offsets = rules.getValidOffsets(local);

        if (offsets.isEmpty()) {
            throw new DateTimeException(
                    "Local time falls in a DST gap: "
                    + local + " in " + zone);
        }

        if (offsets.size() > 2) {
            throw new DateTimeException(
                    "Unexpected number of valid offsets: "
                    + offsets.size());
        }

        ZoneOffset selected;
        if (offsets.size() == 1) {
            selected = offsets.get(0);
        } else {
            selected = choice == OverlapChoice.EARLIER
                    ? offsets.get(0)
                    : offsets.get(1);
        }

        return ZonedDateTime.ofStrict(local, selected, zone);
    }
}
```

`ofStrict` verifies that the local date-time, offset, and zone form a valid combination. If the offset does not match the zone's rules, the method throws `DateTimeException`.

At the UI/API layer, translate gap errors into an actionable message: "This time does not exist due to a daylight saving time shift; please choose another time." For overlaps, ask the user to choose the occurrence or offset. Never expose raw internal exceptions directly to end users.

## 6. `Clock`: Controlling the Time Source

`Clock` is an abstraction providing the current instant and a zone for converting instants to date-times. It lets business code receive its time source externally rather than calling the system clock everywhere.

Common factories:

| API | Purpose |
| --- | --- |
| `Clock.systemUTC()` | System clock in UTC |
| `Clock.system(ZoneId)` | System clock in the specified zone |
| `Clock.fixed(Instant, ZoneId)` | Clock always returning the same instant, ideal for testing |
| `Clock.offset(Clock, Duration)` | Shifts a base clock into the future or past |
| `Clock.tick(Clock, Duration)` | Clock advancing only in specified intervals |

### 6.1. Injecting `Clock` into services

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class AppointmentService {
    private final Clock clock;

    public AppointmentService(Clock clock) {
        this.clock = clock;
    }

    public Instant nowInstant() {
        return Instant.now(clock);
    }

    public ZonedDateTime nowIn(ZoneId zone) {
        return ZonedDateTime.now(clock.withZone(zone));
    }
}
```

In production, inject `Clock.systemUTC()` or `Clock.system(zone)`. In tests, inject `Clock.fixed(...)`.

This approach helps:
- Test before/after deadline logic without waiting.
- Reproduce date/time-dependent bugs deterministically.
- Check instants across different time zones.
- Avoid flaky tests caused by tests running across midnight or date rollovers.

### 6.2. `Clock.fixed` in unit tests

```java
Instant fixedInstant =
        Instant.parse("2026-11-06T02:00:00Z");

Clock fixedClock = Clock.fixed(
        fixedInstant,
        ZoneId.of("Asia/Ho_Chi_Minh"));

Instant now = Instant.now(fixedClock);
ZonedDateTime localNow = ZonedDateTime.now(fixedClock);
```

Every call reading the instant from `fixedClock` receives the same instant. Tests no longer depend on the host machine's current clock.

### 6.3. `Clock.offset` for testing future time

```java
Clock base = Clock.fixed(
        Instant.parse("2026-11-06T02:00:00Z"),
        ZoneId.of("UTC"));

Clock tomorrow = Clock.offset(base, Duration.ofDays(1));

System.out.println(Instant.now(tomorrow));
```

`Clock.offset` is useful for testing expiration deadlines, reminders, or grace periods without altering the operating system clock.

### 6.4. `Clock` is not an execution-time stopwatch

`Clock` provides calendar wall time so the application knows "what time it is now." It is not guaranteed monotonic (it may jump backward or forward) and should not be used for benchmarking or measuring elapsed duration.

Measure execution duration within the same process with `System.nanoTime()`:

```java
long start = System.nanoTime();

// Work to measure

long elapsedNanos = System.nanoTime() - start;
```

Use `Instant`/`Clock` for business timestamps; use `System.nanoTime()` for elapsed execution duration.

## 7. `DateTimeFormatter`: Formatting and Parsing Date-Times

`DateTimeFormatter` supports:
- Custom patterns.
- ISO date/time formats.
- `Locale`-sensitive formatting.
- Attaching a zone to format an `Instant` in a specific region.
- Parsing strings into `java.time` types.
- Controlling field resolution via `ResolverStyle`.

Formatters are immutable and thread-safe, so they can be stored as shared static constants.

### 7.1. Common patterns

| Pattern | Meaning |
| --- | --- |
| `u` / `uuuu` | Proleptic year |
| `y` / `yyyy` | Year-of-era |
| `Y` | Week-based year; do not substitute for calendar year |
| `M` / `MM` | Month |
| `d` / `dd` | Day of month |
| `H` / `HH` | Hour 0–23 |
| `h` / `hh` | Hour 1–12 |
| `m` / `mm` | Minute |
| `s` / `ss` | Second |
| `X` / `XXX` | Offset, where zero offset is typically formatted as `Z` |
| `x` | Offset, where zero offset is formatted numerically |
| `Z` | Offset in RFC/formatter style |
| `V` / `VV` | Time-zone ID; use `VV` for full ID |
| `z` | Localized time-zone display name, possibly abbreviated |

**Common pattern mistakes:**
- `MM` is month; `mm` is minute.
- `HH` is 24-hour clock; `hh` is 12-hour clock.
- `uuuu` fits ISO years in strict parsing; `yyyy` represents year-of-era.
- `YYYY` is week-based year, which can differ from calendar year around year boundaries.

Example formatter displaying both offset and zone ID:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm XXX '['VV']'",
                Locale.ROOT);
```

Output looks like `2026-11-06 09:00 +07:00 [Asia/Ho_Chi_Minh]`. The offset shows the offset at that instant; the zone ID shows the regional rules applied.

### 7.2. `Locale` and `ZoneId` are independent choices

`Locale` determines language, display ordering, and month/day names per local convention. `ZoneId` determines how an instant maps to local wall time.

For example, a user may:
- Use a Vietnamese interface while viewing a schedule in `America/New_York`.
- Use an English interface while viewing a schedule in `Asia/Ho_Chi_Minh`.

Never infer a time zone from locale or language alone. One locale can span multiple time zones.

### 7.3. Locale-aware formatting for user interfaces

```java
DateTimeFormatter localized =
        DateTimeFormatter
                .ofLocalizedDateTime(FormatStyle.MEDIUM)
                .withLocale(Locale.forLanguageTag("vi-VN"))
                .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String text = localized.format(
        Instant.parse("2026-11-06T02:00:00Z"));

System.out.println(text);
```

This formatter accepts an `Instant` and converts it to the configured zone before formatting. Text output depends on the JDK's locale data, so avoid brittle unit tests asserting exact localized strings across different JDKs/vendors. Test the instant, zone, and key fields; test localized UI strings against a known locale/provider when needed.

### 7.4. Formatting for APIs and machine-readable data

For APIs, logs, or data interchange, prefer ISO-8601 formats with explicit offsets:

```java
String utcText =
        DateTimeFormatter.ISO_INSTANT.format(instant);

String zonedText =
        DateTimeFormatter.ISO_ZONED_DATE_TIME.format(
                instant.atZone(ZoneId.of("America/New_York")));
```

`ISO_INSTANT` represents a UTC instant with a `Z` suffix. `ISO_ZONED_DATE_TIME` can include both offset and zone ID. If a protocol requires both the instant and the original zone, transmit both explicitly rather than sending only a local time string.

### 7.5. Strict input parsing

For appointment inputs, never silently roll invalid dates like Feb 30 into another date. Use `ResolverStyle.STRICT` and year pattern `uuuu`:

```java
DateTimeFormatter inputFormat =
        DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

LocalDateTime requested =
        LocalDateTime.parse("2026-11-06 09:00", inputFormat);
```

After parsing, you still need the zone ID and gap/overlap logic. Successful parsing only proves the string is a valid calendar date-time; it does not prove that local wall time exists in the chosen time zone.

## 8. One-Time vs. Recurring Appointments

These two schedule types follow different storage rules.

### 8.1. Confirmed one-time appointments

Once a user confirms an appointment, the system has resolved local time, zone, and DST into a concrete instant. Store:
- Start and end `Instant`s.
- Display `ZoneId`.
- Original local date-time if needed for auditing.
- Selected offset if the local time fell in an overlap.
- Creator, creation timestamp, and relevant business metadata.

If the user later changes their display time zone, the appointment's instant does not change; only its rendered view changes.

### 8.2. Recurring schedules by local time

For example, "meet every Monday at 09:00 in New York" is not a sequence of instants spaced exactly 7 × 24 hours apart.

Store:
- Recurrence rule (e.g., weekly on Mondays).
- Local wall time 09:00.
- `ZoneId` `America/New_York`.
- Gap/overlap handling policy.
- Start/end dates or repetition count if applicable.

Each occurrence is computed from its calendar date and that zone's rules on that date. Never merely add a fixed duration to the previous instant.

### 8.3. `Duration` and `Period` differ across DST

`Duration` represents elapsed time on the timeline; `Period` represents calendar days, months, and years.

- `Duration.ofHours(24)` is always 24 elapsed hours.
- `Period.ofDays(1)` represents the next calendar day.
- `ZonedDateTime.plusDays(1)` performs calendar-day addition; the resulting instant can be 23, 24, or 25 hours after the original instant across a DST transition.

Example:

```java
ZonedDateTime before =
        ZonedDateTime.of(
                2026, 3, 7, 12, 0, 0, 0,
                ZoneId.of("America/New_York"));

ZonedDateTime nextCalendarDay = before.plusDays(1);
ZonedDateTime after24Hours = before.plus(Duration.ofHours(24));
```

On a spring-forward weekend, the two results differ in local wall time. If the rule is "every day at 09:00", compute occurrences from local date and local time, then resolve against `ZoneRules`. If the rule is "every exact 24 hours", use `Duration` on the timeline.

### 8.4. Future time zone rule changes

Time zone rules are decided by governments and can change. The IANA TZDB database is updated periodically to reflect those changes. An appointment months or years in the future may be affected if a government changes DST or its standard offset.

When rules change, the product must decide:
- **Keep the instant:** the appointment happens at the originally confirmed instant, even though displayed local time shifts.
- **Keep the local wall time:** the meeting stays at 09:00 under the zone's new rules, so the instant may shift.
- **Require re-confirmation:** appropriate for important or multi-party meetings.

No single choice fits every business case. Document the policy and notify users whenever a rule update changes the time they see.

## 9. Time Zone Data and `tzdb` Updates

Regional `ZoneId`s load rules through `ZoneRulesProvider`. Rules can differ across time zone database versions installed in each runtime.

Inspect the `tzdb` version currently provided by the running JVM:

```java
NavigableMap<String, ZoneRules> versions =
        ZoneRulesProvider.getVersions("America/New_York");

String loadedVersion = versions.lastKey();
System.out.println(loadedVersion);
```

This value shows the version supplied by the current provider for that zone; it does not prove it is the latest IANA release on the Internet.

As of 2026-11-06, IANA released tzdb 2026f on 2026-10-27. However, a given runtime may bundle older data. In this lesson's JDK 24.0.2 test environment, `ZoneRulesProvider` reported New York using version 2025b. This illustrates why you must inspect the actual runtime/container rather than assuming a JDK ships the newest `tzdb`.

In deployment:
- Update JDK/runtime images according to operational procedures.
- Verify the `tzdb` version after updates.
- Run regression tests on schedules near transitions.
- Have a process to recompute or re-evaluate future occurrences.
- If newer data than the runtime bundles is needed, evaluate vendor/JDK-documented `tzdb` update tools; never hand-edit internal JVM timezone files in production.

`ZoneId` is serialized primarily by its ID; another runtime might not carry the exact same rule set. Requesting rules for an unsupported ID or incompatible data can throw `ZoneRulesException`. Across multi-node systems, keep JDK/`tzdb` versions synchronized and monitor differences across nodes.

## 10. API Design for a Scheduling Service

A scheduling API should separate user-supplied input from the resolved instant.

Example request:

~~~json
{
  "localDateTime": "2026-11-06T09:00:00",
  "timeZone": "Asia/Ho_Chi_Minh",
  "overlapChoice": "EARLIER"
}
~~~

Processing steps:
1. Parse local date-time using a strict formatter.
2. Construct `ZoneId` from the regional zone ID.
3. Call `getValidOffsets`.
4. If gap, return a validation error with valid time suggestions.
5. If overlap, request or apply an approved user selection.
6. Confirm with `ZonedDateTime.ofStrict`.
7. Persist the instant together with required zone/selection metadata.
8. Return a response containing both the canonical instant and the resolved local time.

Example response:

~~~json
{
  "startsAt": "2026-11-06T02:00:00Z",
  "organizerTime": "2026-11-06T09:00:00+07:00[Asia/Ho_Chi_Minh]",
  "organizerZone": "Asia/Ho_Chi_Minh"
}
~~~

For overlaps, the response should include the chosen offset. If a client submits both local time and an offset, the server must still validate that the offset belongs to the zone's valid offsets for that local time.

### 10.1. Comparing times and detecting schedule conflicts

To detect whether two meetings overlap, compare them as instants:

```java
boolean overlaps(
        Instant startA, Instant endA,
        Instant startB, Instant endB) {

    return startA.isBefore(endB)
            && startB.isBefore(endA);
}
```

Never compare `"09:00"` strings across two zones. Verify `end` is after `start` and define whether intervals are open or closed at boundaries. With the half-open interval convention `[start, end)`, two back-to-back appointments sharing a boundary end/start instant do not count as overlapping.

### 10.2. Displaying meeting invitations

Multi-zone invitations should include:
- Date and time in the recipient's time zone.
- Clear zone ID or zone name.
- Offset at the meeting instant when confusion is possible.
- Organizer's time when helpful.
- Calendar link/payload carrying the canonical instant.

Avoid sending just `"09:00 CST"`. If a recipient changes their device's time zone, the calendar app can re-render according to the current zone while the underlying instant remains unchanged.

## 11. Java 17+ Program: HCM–New York Scheduling, `Clock`, and DST

This program:
- Takes local time 09:00 in HCM.
- Converts to an instant.
- Displays New York time.
- Uses a fixed clock for deterministic output.
- Checks offset count in a gap and selects both offsets of an overlap.
- Prints the `tzdb` version provided by the current JVM.

Create file `AppointmentTimeDemo.java`:

~~~java
import java.time.*;
import java.time.zone.*;
import java.time.format.*;
import java.util.*;

public class AppointmentTimeDemo {
    static ZonedDateTime resolve(
            LocalDateTime local, ZoneId zone, boolean later) {

        List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);

        if (offsets.isEmpty()) {
            throw new DateTimeException("DST gap");
        }
        if (offsets.size() > 2) {
            throw new DateTimeException(
                    "Unexpected multiple valid offsets");
        }

        ZoneOffset offset = offsets.size() == 1
                ? offsets.get(0)
                : offsets.get(later ? offsets.size() - 1 : 0);

        return ZonedDateTime.ofStrict(local, offset, zone);
    }

    public static void main(String[] args) {
        ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId newYork = ZoneId.of("America/New_York");

        LocalDateTime local =
                LocalDateTime.of(2026, 11, 6, 9, 0);

        ZonedDateTime organizer =
                resolve(local, hcm, false);

        Instant meeting = organizer.toInstant();
        ZonedDateTime attendee = meeting.atZone(newYork);

        DateTimeFormatter format =
                DateTimeFormatter.ofPattern(
                        "uuuu-MM-dd HH:mm XXX '['VV']'",
                        Locale.ROOT);

        System.out.println("Organizer: " + format.format(organizer));
        System.out.println("New York: " + format.format(attendee));
        System.out.println("UTC instant: "
                + DateTimeFormatter.ISO_INSTANT.format(meeting));

        Clock fixed = Clock.fixed(meeting, hcm);
        System.out.println("Fixed clock: "
                + format.format(ZonedDateTime.now(fixed)));

        LocalDateTime gap =
                LocalDateTime.of(2026, 3, 8, 2, 30);
        System.out.println("Spring gap offsets: "
                + newYork.getRules().getValidOffsets(gap).size());

        LocalDateTime overlap =
                LocalDateTime.of(2026, 11, 1, 1, 30);

        ZonedDateTime first = resolve(overlap, newYork, false);
        ZonedDateTime second = resolve(overlap, newYork, true);

        System.out.println("Overlap earlier: " + first.getOffset()
                + " -> " + first.toInstant());
        System.out.println("Overlap later: " + second.getOffset()
                + " -> " + second.toInstant());

        String tzdb = ZoneRulesProvider
                .getVersions(newYork.getId()).lastKey();
        System.out.println("Loaded New York tzdb: " + tzdb);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AppointmentTimeDemo.java
java AppointmentTimeDemo
~~~

**Stdout on JDK 24.0.2 in the test environment:**

~~~text
Organizer: 2026-11-06 09:00 +07:00 [Asia/Ho_Chi_Minh]
New York: 2026-11-05 21:00 -05:00 [America/New_York]
UTC instant: 2026-11-06T02:00:00Z
Fixed clock: 2026-11-06 09:00 +07:00 [Asia/Ho_Chi_Minh]
Spring gap offsets: 0
Overlap earlier: -04:00 -> 2026-11-01T05:30:00Z
Overlap later: -05:00 -> 2026-11-01T06:30:00Z
Loaded New York tzdb: 2025b
~~~

The last line depends on the runtime's `tzdb` data and can therefore differ on another JDK or vendor. The times, offsets, and instants above are determined by the rules installed in the runtime.

## 12. Java 17+: Test Suite for `Clock`, DST, and `DateTimeFormatter`

Create file `AppointmentTimeChecks.java`:

~~~java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class AppointmentTimeChecks {
    static void check(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    static ZonedDateTime resolve(
            LocalDateTime local, ZoneId zone, boolean later) {

        List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);

        if (offsets.isEmpty()) {
            throw new DateTimeException("DST gap");
        }
        if (offsets.size() > 2) {
            throw new DateTimeException(
                    "Unexpected multiple valid offsets");
        }

        return ZonedDateTime.ofStrict(
                local,
                offsets.get(offsets.size() == 1
                        ? 0 : (later ? 1 : 0)),
                zone);
    }

    public static void main(String[] args) {
        ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId newYork = ZoneId.of("America/New_York");

        Instant fixed = Instant.parse("2026-11-06T02:00:00Z");
        Clock clock = Clock.fixed(fixed, hcm);

        check(Instant.now(clock).equals(fixed), "fixed instant");
        check(ZonedDateTime.now(clock).getZone().equals(hcm),
                "clock zone");

        LocalDateTime meeting =
                LocalDateTime.of(2026, 11, 6, 9, 0);

        ZonedDateTime organizer = resolve(meeting, hcm, false);
        ZonedDateTime attendee =
                organizer.toInstant().atZone(newYork);

        check(organizer.toInstant().equals(attendee.toInstant()),
                "same instant");
        check(attendee.getHour() == 21
                && attendee.getDayOfMonth() == 5,
                "zone conversion");

        LocalDateTime gap =
                LocalDateTime.of(2026, 3, 8, 2, 30);
        check(newYork.getRules().getValidOffsets(gap).isEmpty(),
                "gap");

        LocalDateTime overlap =
                LocalDateTime.of(2026, 11, 1, 1, 30);
        check(newYork.getRules().getValidOffsets(overlap).size() == 2,
                "overlap");

        ZonedDateTime first = resolve(overlap, newYork, false);
        ZonedDateTime second = resolve(overlap, newYork, true);

        check(Duration.between(first.toInstant(), second.toInstant())
                .equals(Duration.ofHours(1)), "overlap choice");

        DateTimeFormatter strict =
                DateTimeFormatter
                        .ofPattern("uuuu-MM-dd HH:mm", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);

        check(LocalDateTime.parse("2026-11-06 09:00", strict)
                .equals(meeting), "strict parsing");

        DateTimeFormatter display =
                DateTimeFormatter.ofPattern(
                        "uuuu-MM-dd HH:mm XXX '['VV']'",
                        Locale.ROOT);

        check(display.format(organizer).contains("Asia/Ho_Chi_Minh"),
                "organizer zone");
        check(display.format(attendee).contains("America/New_York"),
                "attendee zone");

        System.out.println("Clock injection and zone: PASS");
        System.out.println("Cross-zone instant conversion: PASS");
        System.out.println("DST gap and overlap handling: PASS");
        System.out.println("Strict parsing and zone formatting: PASS");
        System.out.println("All checks: PASS");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AppointmentTimeChecks.java
java AppointmentTimeChecks
~~~

**Stdout:**

~~~text
Clock injection and zone: PASS
Cross-zone instant conversion: PASS
DST gap and overlap handling: PASS
Strict parsing and zone formatting: PASS
All checks: PASS
~~~

Both programs compiled with `javac --release 17` and ran successfully on JDK 24.0.2. The checks verify fixed clock, same-instant conversion across two zones, DST gap/overlap handling, strict parsing, and zone ID display.

## 13. Common Mistakes in Multi-Timezone Scheduling

1. **Storing `LocalDateTime` as the sole timestamp:** lacks a zone and therefore does not identify an instant.
2. **Storing only an offset:** a fixed offset carries no regional rules for other dates.
3. **Using time zone abbreviations:** abbreviations can be ambiguous.
4. **Adding/subtracting hours manually:** DST and regional laws change offset differences over dates.
5. **Using `ZoneId.systemDefault()` in business logic:** results vary by machine/container configuration.
6. **Treating `Locale` as a time zone:** locale governs formatting/language, not the time zone.
7. **Treating gaps and overlaps as the same case:** gaps have 0 offsets; overlaps have 2.
8. **Accepting gap times without telling the user:** appointments can shift silently.
9. **Not asking for a choice during overlaps:** the same local wall time corresponds to two instants.
10. **Assuming DST always shifts by one hour:** transitions can have other durations.
11. **Using `ZonedDateTime.of` without understanding its default policy:** gaps advance to valid times and overlaps choose the earlier offset by default.
12. **Using a 24-hour `Duration` for "same time tomorrow":** local wall time can shift across DST.
13. **Using `Period` when business logic needs exact elapsed seconds:** calendar days do not always equal 24 elapsed hours.
14. **Creating separate appointments per person using local time:** risks producing different instants.
15. **Formatting only `HH:mm`:** omits date and zone, causing confusion across midnight in other zones.
16. **Formatting an offset without storing `ZoneId`:** cannot reproduce regional rules for recurrences.
17. **Using `yyyy` in strict parsers for ISO years:** use `uuuu`.
18. **Confusing `MM` and `mm`:** month and minute are distinct.
19. **Using `YYYY` instead of `uuuu`:** week-based year can differ from calendar year.
20. **Using formatters with the default locale in APIs:** output varies across machines.
21. **Parsing strictly without checking `ZoneRules`:** a valid calendar string may not exist in that zone.
22. **Using `Clock` to benchmark performance:** wall clocks are not guaranteed monotonic; use `nanoTime`.
23. **Hardcoding a single `tzdb` version:** zone data updates when laws change.
24. **Assuming all nodes have identical `tzdb`:** differing containers/JDKs can return different offsets for future dates.
25. **Not defining a policy when laws change:** unclear whether to preserve the instant or the local wall time.
26. **Storing a recurring series as fixed instants:** fails to keep meetings at the same local wall time.
27. **Never testing DST transition dates:** bugs may surface only a few days per year.
28. **Comparing formatted date-time strings:** compare `Instant`s or normalized intervals.
29. **Not validating `end > start`:** appointments could have zero or negative duration.
30. **Not recording the chosen offset in overlaps:** makes auditing why an appointment resolved to a given instant difficult.

## 14. Implementation Checklist

- [ ] Is user local date/time input parsed strictly?
- [ ] Does the user or request supply an explicit regional zone ID?
- [ ] Is `ZoneRules.getValidOffsets` checked before confirmation?
- [ ] Are gaps rejected or handled per a published policy?
- [ ] Do overlaps have an explicit offset choice?
- [ ] Is `ZonedDateTime.ofStrict` used to validate the offset?
- [ ] Are confirmed one-time appointments stored as `Instant`?
- [ ] Do recurring schedules store local time, `ZoneId`, and recurrence rule?
- [ ] Is the policy for `tzdb` law changes decided?
- [ ] Are all attendees' views rendered from the same `Instant`?
- [ ] Does the UI show date, time, and zone/offset where needed?
- [ ] Are `Locale` and `ZoneId` configured independently?
- [ ] Does `DateTimeFormatter` use an explicit `Locale`?
- [ ] Do parsing formatters use an appropriate `ResolverStyle`?
- [ ] Do services receive `Clock` via constructor/DI?
- [ ] Do tests use `Clock.fixed` or `Clock.offset`?
- [ ] Do elapsed-time measurements use `System.nanoTime`?
- [ ] Are gaps, overlaps, and normal dates tested?
- [ ] Does CI check the `tzdb` version on the runtime/container?
- [ ] Do production nodes run synchronized runtime/timezone data?
- [ ] Are appointments crossing midnight in some zones tested?
- [ ] Are conflicts checked via `Instant` and `[start, end)` intervals?
- [ ] Are recurring schedules tested across DST transitions?
- [ ] Are users notified if future times change due to new laws?

## 15. Additional Test Scenarios

| Scenario | What to Verify |
| --- | --- |
| HCM 09:00, New York same day | Same instant, different local times |
| New York 02:30 on spring-forward day | Gap detected, never silently confirmed |
| New York 01:30 on fall-back day | Two offsets exist; policy selects properly |
| Appointment crossing midnight for recipient | Local date displays accurately |
| Weekly recurring at 09:00 | Keeps local wall time per recurrence policy |
| 24-hour `Duration` across DST | Differs from one calendar day if offset changes |
| Vietnamese locale, New York zone | Vietnamese text with New York wall time |
| English locale, HCM zone | English text with HCM wall time |
| Host changes default zone | Business outcome unchanged when zone is explicit |
| `Clock.fixed` | Deterministic test output |
| `Clock.offset` | Tests future/past deadlines |
| JDK/`tzdb` updated | Future occurrences re-evaluated per policy |
| API receives invalid offset | Server rejects offset not in `ZoneRules` |
| Two back-to-back appointments | Not flagged as overlapping under `[start, end)` |
| Multiple nodes with differing `tzdb` | Divergence detected and data synchronized |

## 16. Review Questions

1. Why is `Instant` suitable for storing confirmed appointment timestamps?
2. What information does `LocalDateTime` lack to identify an instant?
3. How does `ZoneId` differ from `ZoneOffset`?
4. Why should you not use `CST`/`IST`/`EST` as time zone IDs?
5. How many valid offsets does a DST gap have?
6. How many valid offsets does a DST overlap have?
7. What is `ZoneRules.getTransition` used for?
8. Why use `ZonedDateTime.ofStrict` when a user picks an offset?
9. What is the default policy of `ZonedDateTime.of` for gaps and overlaps?
10. How does `Clock.fixed` help in unit tests?
11. When should you use `Clock.systemUTC`?
12. Is `Clock` a tool for measuring execution time?
13. Why is `System.nanoTime` better for measuring elapsed time?
14. How do `Locale` and `ZoneId` differ?
15. Why use `uuuu` for strict ISO parsing?
16. How do patterns `MM` and `mm` differ?
17. Why should formatters be created with an explicit `Locale`?
18. When should you use `Duration` vs. `Period`?
19. Why should a recurring schedule at 09:00 not be stored solely as fixed `Instant`s?
20. When time zone laws change, what policy must the system decide?
21. Why might two nodes display different times for the same future schedule?
22. What information does `ZoneRulesProvider.getVersions` provide?
23. Why display both offset and zone ID when an hour repeats?
24. Why must all attendees receive the same `Instant`?

**Suggested answers:** (1) It identifies a single point on the timeline. (2) Zone/offset. (3) `ZoneId` holds regional rules; `ZoneOffset` is a specific offset. (4) Abbreviations are ambiguous and lack full rules. (5) 0. (6) Typically 2. (7) Retrieves the transition causing a gap/overlap. (8) To verify the offset matches the local time and zone. (9) Gaps adjust forward to a valid time after the gap; overlaps default to the earlier offset. (10) Fixes the instant for repeatable tests. (11) When canonical timestamps independent of the default zone are needed. (12) No. (13) It is suitable for monotonic elapsed-time measurement within a process. (14) `Locale` governs formatting/language; `ZoneId` governs local time. (15) `uuuu` is the proleptic year. (16) `MM` is month; `mm` is minute. (17) Avoids machine-dependent output. (18) `Duration` for timeline duration; `Period` for calendar days. (19) Each occurrence must keep the same local time under regional rules. (20) Whether to keep the instant or keep the local wall-clock time. (21) Runtimes may bundle different `tzdb` versions. (22) Available `ZoneRules` versions in the provider for a zone. (23) To distinguish the two occurrences. (24) So everyone joins the same event at the same moment.

**Conclusion:** Multi-timezone scheduling requires separating the canonical instant from local display. Use `Instant` for confirmed appointments, `ZoneId` and `ZoneRules` for rule-based conversion, explicit policies for DST gaps/overlaps, `Clock` to control "now", and `DateTimeFormatter` for locale-aware formatting and parsing. For recurring schedules, store local wall time, zone, and recurrence rules; monitor `tzdb` updates and define upfront how to respond when time zone laws change.

## Official References

- **Java SE 27 API — java.time package:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/package-summary.html
- **Clock, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html
- **Instant, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html
- **ZoneId, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZoneId.html
- **ZoneRules, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRules.html
- **ZoneOffsetTransition, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneOffsetTransition.html
- **ZonedDateTime, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html
- **DateTimeFormatter, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html
- **DateTimeFormatter pattern syntax, Java SE 27:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html#patterns
- **IANA Time Zone Database releases:** https://www.iana.org/time-zones/releases
- **IANA time zone and daylight-saving data:** https://www.iana.org/time-zones/tz-link