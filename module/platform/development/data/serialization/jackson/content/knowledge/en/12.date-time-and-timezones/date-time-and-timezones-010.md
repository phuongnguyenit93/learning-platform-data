# Testing Daylight Saving Time Transitions and Day Boundaries

When handling dates and times in Java, many bugs appear only at special moments: when a local clock jumps over an hour at the start of daylight saving time, repeats an hour at the end of daylight saving time, or when an event lands near midnight. Testing only ordinary times can leave an application broken during timezone conversions, daily duration calculations, or date-based filtering.

With Jackson, there is another layer: JSON represents dates and times as strings or timestamps, whereas Java has several types with distinct meanings such as `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`. Proper testing requires clarifying whether data represents an absolute point in time or a wall-clock time on a local calendar, then testing both Java conversions and JSON serialization/deserialization.

## 1. Distinguishing Instants, Calendar Dates, and Local Times

Before writing tests, choose the right Java type for the data's meaning.

| Type | Meaning | Uniquely identifies a point in time? |
|---|---|---|
| `Instant` | A point in time on the UTC timeline | Yes |
| `LocalDate` | Calendar date, no time and no timezone | No |
| `LocalTime` | Wall-clock time, no date and no timezone | No |
| `LocalDateTime` | Local date and time, no timezone or offset | No |
| `OffsetDateTime` | Date and time with fixed UTC offset | Yes |
| `ZonedDateTime` | Date and time with `ZoneId` and regional timezone rules | Yes, after resolving a valid offset |

Example:

```java
Instant instant = Instant.parse("2024-10-27T01:30:00Z");
ZoneId paris = ZoneId.of("Europe/Paris");
ZonedDateTime parisTime = instant.atZone(paris);
```

`Instant` represents a unique point in time. `parisTime` is the display of that point in time under `Europe/Paris` rules on the corresponding date.

Conversely:

```java
LocalDateTime local = LocalDateTime.of(2024, 10, 27, 2, 30);
```

`LocalDateTime` only states "October 27 at 02:30". It does not say which timezone it is in and specifies no offset. In a region with daylight saving transitions, the same `LocalDateTime` may correspond to no point in time at all or to two different points in time.

Practical selection rules:

- Use `Instant` for event times, record creation times, transaction times, or timestamps needing global comparison.
- Use `LocalDate` for birth dates, holidays, calendar billing dates, or business dates independent of time of day.
- Use `LocalTime` for opening hours or recurring local appointment times when date and timezone are provided elsewhere.
- Use `LocalDateTime` when you need to preserve the calendar time without attaching a timezone yet; do not use it as an instant.
- Use `OffsetDateTime` when the offset in the input data is enough to determine the point in time.
- Use `ZonedDateTime` when both the point in time and the rules of a region such as `Europe/Paris` or `Asia/Ho_Chi_Minh` are needed.

## 2. Daylight Saving Time Creates Gaps and Overlaps

Daylight Saving Time (DST) transitions typically move local clocks forward or backward by one hour. Not every country observes DST, and rules can change from year to year. Therefore, never assume every day has 24 hours or every timezone transitions identically.

Two scenarios to test are:

- **Gap:** the clock jumps forward. Certain local times do not exist.
- **Overlap:** the clock falls back. Certain local times occur twice.

Example with `Europe/Paris` in 2024:

**Spring forward to summer time — 2024-03-31:** clocks jump from 01:59:59 to 03:00:00 local time.

```text
01:59:59  ->  [02:00–02:59 does not exist]  ->  03:00:00
```

**Fall back to standard time — 2024-10-27:** clocks turn back from 03:00 to 02:00, so the 02:00–02:59 interval occurs twice.

```text
02:30 UTC+02:00  ->  02:30 UTC+01:00
   first occurrence    second occurrence
```

In the example above, the two 02:30 occurrences share the same wall-clock date and time yet are one hour apart on the timeline. If the application stores only `LocalDateTime`, the information distinguishing these two occurrences is lost.

## 3. Using ZoneRules to Detect Gaps and Overlaps

Java Time provides `ZoneRules` to query valid offsets for a `LocalDateTime` within a `ZoneId`.

```java
ZoneId zone = ZoneId.of("Europe/Paris");
ZoneRules rules = zone.getRules();

LocalDateTime local = LocalDateTime.of(2024, 3, 31, 2, 30);
List<ZoneOffset> offsets = rules.getValidOffsets(local);
```

Meaning of results:

| Valid Offsets Count | Meaning |
|---:|---|
| 0 | Local time falls in a gap and does not exist in that region. |
| 1 | Normal local time, with only one valid offset. |
| 2 | Local time falls in an overlap, with two valid offsets. |

Normally, an overlap has two offsets. The `getValidOffsets()` API returns the list of valid offsets; if an explicit policy is needed, select the offset based on business rules rather than blindly picking the first element.

### 3.1. Checking a Spring Gap

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime missingTime = LocalDateTime.of(2024, 3, 31, 2, 30);

List<ZoneOffset> offsets = paris.getRules().getValidOffsets(missingTime);
assertTrue(offsets.isEmpty());

ZoneOffsetTransition transition = paris.getRules().getTransition(missingTime);
assertNotNull(transition);
assertTrue(transition.isGap());
```

Because there are no valid offsets, `02:30` does not represent an actual point in time in Paris on that date. `getTransition()` provides information about the transition that caused the gap.

### 3.2. Checking a Fall Overlap

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime repeatedTime = LocalDateTime.of(2024, 10, 27, 2, 30);

List<ZoneOffset> offsets = paris.getRules().getValidOffsets(repeatedTime);
assertEquals(2, offsets.size());

ZonedDateTime first = ZonedDateTime.ofStrict(repeatedTime, offsets.get(0), paris);
ZonedDateTime second = ZonedDateTime.ofStrict(repeatedTime, offsets.get(1), paris);

assertNotEquals(first.toInstant(), second.toInstant());
```

Both `ZonedDateTime` instances have the same local date-time and the same zone yet different offsets, so `toInstant()` produces two distinct points in time.

## 4. Choosing a Policy for Non-Existent or Repeated Times

`LocalDateTime.atZone(zone)` has default adjustment behavior:

- In a gap, Java shifts the local time forward by the gap's duration to produce a valid point in time.
- In an overlap, Java defaults to choosing the earlier offset (the pre-transition offset); the later offset can be chosen via `withLaterOffsetAtOverlap()`.

This default behavior is convenient for some calendar apps, but may be inappropriate for ticketing, payments, trading schedules, or jobs requiring exact timestamps.

### 4.1. Rejecting Times in a Gap Automatically

If a user-entered time must exist exactly as chosen, reject gaps:

```java
static ZonedDateTime resolveStrict(
        LocalDateTime local,
        ZoneId zone,
        ZoneOffset selectedOffset) {

    List<ZoneOffset> validOffsets = zone.getRules().getValidOffsets(local);

    if (validOffsets.isEmpty()) {
        throw new DateTimeException("Local time does not exist in zone: " + local + " " + zone);
    }

    if (validOffsets.size() > 1 && selectedOffset == null) {
        throw new DateTimeException("Local time is ambiguous; an offset must be selected");
    }

    ZoneOffset offset = selectedOffset != null ? selectedOffset : validOffsets.get(0);
    return ZonedDateTime.ofStrict(local, offset, zone);
}
```

`ZonedDateTime.ofStrict()` verifies whether the offset is valid for the local time and zone. For an overlap, the caller must select an offset; for a normal time, the single valid offset can be used.

### 4.2. Letting Users Choose the Occurrence in an Overlap

If business logic permits both occurrences of 02:30, the UI needs to display the offset or a "first/second occurrence" option. Both options can be constructed:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime local = LocalDateTime.of(2024, 10, 27, 2, 30);
List<ZoneOffset> offsets = paris.getRules().getValidOffsets(local);

ZonedDateTime firstOccurrence = ZonedDateTime.ofStrict(local, offsets.get(0), paris);
ZonedDateTime secondOccurrence = ZonedDateTime.ofStrict(local, offsets.get(1), paris);
```

In some domains, the rule may always choose the earlier or later offset. Encode that rule in a clearly named function and test it separately; do not leave critical decisions up to undocumented default behavior.

### 4.3. When Should You Use atZone()?

`atZone()` is useful when the rule "shift gaps and pick the default offset in overlaps" matches business requirements. For instance, when creating local-time reminders, an application might want a non-existent time shifted to the next valid time.

If you do not want that behavior, inspect `ZoneRules` before converting or use `ofStrict()` with an offset selected by business logic.

## 5. Testing Day Boundaries in a Specific Timezone

A day on a local calendar is not always 24 hours long. A day with a DST transition can be 23 or 25 hours long. Therefore, never calculate the end of a day by adding 24 hours to the start of the day.

### 5.1. Computing Day Ranges Using the Next Calendar Day

To obtain a day's interval in a zone:

```java
static Instant startOfDay(LocalDate date, ZoneId zone) {
    return date.atStartOfDay(zone).toInstant();
}

static Instant startOfNextDay(LocalDate date, ZoneId zone) {
    return date.plusDays(1).atStartOfDay(zone).toInstant();
}
```

Use a half-open interval `[startInclusive, endExclusive)`:

```java
static boolean belongsToDate(Instant instant, LocalDate date, ZoneId zone) {
    Instant start = date.atStartOfDay(zone).toInstant();
    Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
    return !instant.isBefore(start) && instant.isBefore(end);
}
```

A half-open interval means:

- Includes the exact start of the day.
- Excludes the start of the next day.
- Avoids needing to construct "23:59:59.999999999" to represent the end of the day.
- Prevents bugs when timestamp precision changes from milliseconds to microseconds or nanoseconds.

### 5.2. Do Not Add Duration.ofHours(24) to Find the Next Day

Example testing the spring DST transition day in Paris:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDate date = LocalDate.of(2024, 3, 31);

Instant start = date.atStartOfDay(paris).toInstant();
Instant end = date.plusDays(1).atStartOfDay(paris).toInstant();

Duration dayLength = Duration.between(start, end);
assertEquals(Duration.ofHours(23), dayLength);
```

The day DST ends has 25 hours:

```java
LocalDate date = LocalDate.of(2024, 10, 27);
Instant start = date.atStartOfDay(paris).toInstant();
Instant end = date.plusDays(1).atStartOfDay(paris).toInstant();

assertEquals(Duration.ofHours(25), Duration.between(start, end));
```

Taking `start.plus(Duration.ofHours(24))` as the end of the day produces wrong results in both cases. Add one calendar day (`date.plusDays(1)`) first and then convert to an instant in the zone.

### 5.3. atStartOfDay() Respects Zone Rules

`LocalDate.atStartOfDay(zone)` returns the earliest valid start-of-day instant in the zone. In some regions, timezone transitions can occur right near midnight, causing `00:00` not to exist or to have a special offset. Thus, using `atStartOfDay(zone)` is safer than constructing `date.atTime(0, 0).atZone(zone)` and assuming every day begins at 00:00.

For daily reports, determine the business zone before computing start/end. The same instant can belong to different dates in `UTC`, `Asia/Ho_Chi_Minh`, and `America/Los_Angeles`.

## 6. Testing Points Near Boundaries

A common mistake is using an inclusive end-of-day condition with a hardcoded timestamp like `23:59:59.999`. That depends on precision and can miss data with finer fractional parts.

With a half-open interval, test three points:

```java
Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();

assertTrue(belongsToDate(start, date, zone));
assertTrue(belongsToDate(end.minusNanos(1), date, zone));
assertFalse(belongsToDate(end, date, zone));
```

Key checkpoints:

| Checkpoint | Expectation |
|---|---|
| `start` | Belongs to the date under test |
| `start.minusNanos(1)` | Does not belong to the date under test |
| `end.minusNanos(1)` | Belongs to the date under test |
| `end` | Belongs to the next day, not the date under test |

Even if the system stores timestamps at millisecond precision, still test with `Instant` carrying nanoseconds to confirm the range logic does not depend on storage precision. When writing to a database, keep in mind that timestamp column precision may round or truncate.

### 6.1. Testing Around the Exact DST Transition Instant

`ZoneOffsetTransition` provides the exact instant at which the offset changes:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
ZoneOffsetTransition transition = paris.getRules().getTransition(
    LocalDateTime.of(2024, 3, 31, 2, 30)
);

Instant transitionInstant = transition.getInstant();
ZonedDateTime before = transitionInstant.minusNanos(1).atZone(paris);
ZonedDateTime after = transitionInstant.atZone(paris);

assertNotEquals(before.getOffset(), after.getOffset());
```

Testing immediately before and right at the transition confirms the offset changes at the exact boundary. You can add tests one second before/after if the system operates at second precision.

### 6.2. Testing Elapsed Time Across DST

Two local times one hour apart on the clock are not necessarily one hour apart on the timeline, and vice versa. When computing actual elapsed duration, convert to `Instant`:

```java
ZonedDateTime start = ZonedDateTime.of(
    2024, 3, 31, 1, 30, 0, 0, paris
);
ZonedDateTime end = ZonedDateTime.of(
    2024, 3, 31, 3, 30, 0, 0, paris
);

Duration elapsed = Duration.between(start.toInstant(), end.toInstant());
```

On the spring-forward day in Paris, the clock difference from 01:30 to 03:30 is two hours, yet actual elapsed time is only one hour. When calculating job duration, wait time, or real deadlines, calculate over instants. When calculating wall-clock hours shown on a calendar, use calendar rules matching business logic.

## 7. Using Clock for Deterministic Date-Time Testing

Code calling `LocalDate.now()` or `Instant.now()` directly depends on the system clock, making tests hard to reproduce. Java provides `Clock` to inject time into logic.

```java
public class BillingService {
    private final Clock clock;
    private final ZoneId businessZone;

    public BillingService(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public LocalDate currentBusinessDate() {
        return LocalDate.now(clock.withZone(businessZone));
    }
}
```

In production, inject the system clock:

```java
Clock clock = Clock.systemUTC();
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
```

In tests, use a fixed clock:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2024-03-31T00:30:00Z"),
    ZoneOffset.UTC
);

BillingService service = new BillingService(
    fixedClock,
    ZoneId.of("Europe/Paris")
);

assertEquals(LocalDate.of(2024, 3, 31), service.currentBusinessDate());
```

`Clock.fixed()` ensures tests always run at the same instant regardless of the actual date. When testing advancing time, create a custom test clock or pass instants directly to calculation functions.

Avoid mutating `TimeZone.setDefault()` globally in tests unless necessary. Changing the default timezone can affect other tests running in parallel. Passing `ZoneId` and `Clock` explicitly keeps tests isolated.

## 8. Configuring Jackson for Java Time

For Jackson to read/write `java.time` types, applications normally need the `jackson-datatype-jsr310` module and register `JavaTimeModule` (or use framework configuration that registers this module).

Standalone mapper example:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
    .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID);
```

Meaning of these settings:

- `JavaTimeModule` supplies serializers/deserializers for Java Time types.
- Disabling `WRITE_DATES_AS_TIMESTAMPS` uses ISO string representations instead of timestamps/arrays depending on the type.
- Disabling `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` is needed when input offsets or zones must be preserved rather than adjusted to the mapper's context timezone.
- Enabling `WRITE_DATES_WITH_ZONE_ID` is needed if `ZonedDateTime` output must include the region ID like `[Europe/Paris]`.

These choices must match the application's JSON contract. For example, if the API wants only UTC-normalized instants, use `Instant` and UTC strings; if keeping the geographic region is needed for future schedule processing, `ZonedDateTime` with zone ID makes more sense.

### 8.1. Do Not Confuse Offset with ZoneId

The string:

```text
2024-10-27T02:30:00+01:00
```

contains the `+01:00` offset, sufficient to identify an instant. Yet it does not tell whether the geographic region is `Europe/Paris`, `Europe/Berlin`, or another region sharing that offset at that time.

The string:

```text
2024-10-27T02:30:00+01:00[Europe/Paris]
```

has both the offset and the zone ID. This is useful when geographic region context and DST rules must be preserved.

If an API sends only `LocalDateTime` like `2024-10-27T02:30:00`, the server cannot automatically know which 02:30 occurrence in an overlap is meant. Require an offset/zone and a selection policy, or reject ambiguous local times.

### 8.2. @JsonFormat and Patterns

`@JsonFormat` can format properties:

```java
public class Appointment {
    @JsonFormat(shape = JsonFormat.Shape.STRING)
    private ZonedDateTime startsAt;

    private LocalDate serviceDate;
}
```

If declaring a custom pattern, ensure the pattern retains enough information to restore the required data. A pattern with only date and time and no offset/zone cannot distinguish two occurrences in an overlap.

For example, pattern `yyyy-MM-dd'T'HH:mm:ss` represents only local date-time. If an instant must be determined, use an ISO representation with offset or zone, or store separate zone information. Do not strip offsets just to make JSON shorter.

## 9. Testing JSON Round-Trips at DST

Round-trip tests confirm that a Java object after deserialization still represents the same temporal data as before serialization.

```java
public class Appointment {
    private ZonedDateTime startsAt;

    public ZonedDateTime getStartsAt() {
        return startsAt;
    }

    public void setStartsAt(ZonedDateTime startsAt) {
        this.startsAt = startsAt;
    }
}
```

Test with a time in an overlap:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
    .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID);

ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime local = LocalDateTime.of(2024, 10, 27, 2, 30);
ZoneOffset laterOffset = ZoneOffset.ofHours(1);
ZonedDateTime expected = ZonedDateTime.ofStrict(local, laterOffset, paris);

Appointment appointment = new Appointment();
appointment.setStartsAt(expected);

String json = mapper.writeValueAsString(appointment);
Appointment restored = mapper.readValue(json, Appointment.class);

assertEquals(expected.toInstant(), restored.getStartsAt().toInstant());
assertEquals(paris, restored.getStartsAt().getZone());
assertEquals(laterOffset, restored.getStartsAt().getOffset());
```

The test verifies instant, zone, and offset. Checking only local date-time is insufficient because both 02:30 occurrences in the overlap share the same local value.

If the JSON contract stores only the offset without the zone ID, tests should assert instant and offset; deserialization cannot be expected to recover the original `ZoneId`.

## 10. JUnit 5 Examples for DST and Day Boundaries

The following tests illustrate checking gaps, overlaps, day lengths, and half-open intervals. The examples use `Europe/Paris` because it has two DST transitions in 2024.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.*;
import java.time.zone.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class DateTimeBoundaryTest {
    private static final ZoneId PARIS = ZoneId.of("Europe/Paris");

    @Test
    void springForwardLocalTimeDoesNotExist() {
        LocalDateTime local = LocalDateTime.of(2024, 3, 31, 2, 30);
        List<ZoneOffset> offsets = PARIS.getRules().getValidOffsets(local);

        assertTrue(offsets.isEmpty());
        assertTrue(PARIS.getRules().getTransition(local).isGap());
    }

    @Test
    void fallBackLocalTimeHasTwoValidOffsets() {
        LocalDateTime local = LocalDateTime.of(2024, 10, 27, 2, 30);
        List<ZoneOffset> offsets = PARIS.getRules().getValidOffsets(local);

        assertEquals(2, offsets.size());
        ZonedDateTime first = ZonedDateTime.ofStrict(local, offsets.get(0), PARIS);
        ZonedDateTime second = ZonedDateTime.ofStrict(local, offsets.get(1), PARIS);

        assertNotEquals(first.toInstant(), second.toInstant());
        assertEquals(Duration.ofHours(1),
            Duration.between(first.toInstant(), second.toInstant()));
    }

    @Test
    void springForwardDayHasTwentyThreeElapsedHours() {
        LocalDate date = LocalDate.of(2024, 3, 31);
        Instant start = date.atStartOfDay(PARIS).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(PARIS).toInstant();

        assertEquals(Duration.ofHours(23), Duration.between(start, end));
    }

    @Test
    void fallBackDayHasTwentyFiveElapsedHours() {
        LocalDate date = LocalDate.of(2024, 10, 27);
        Instant start = date.atStartOfDay(PARIS).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(PARIS).toInstant();

        assertEquals(Duration.ofHours(25), Duration.between(start, end));
    }

    @Test
    void dayRangeUsesStartInclusiveEndExclusive() {
        LocalDate date = LocalDate.of(2024, 3, 31);
        Instant start = date.atStartOfDay(PARIS).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(PARIS).toInstant();

        assertTrue(belongsToDate(start, date, PARIS));
        assertTrue(belongsToDate(end.minusNanos(1), date, PARIS));
        assertFalse(belongsToDate(end, date, PARIS));
    }

    private static boolean belongsToDate(Instant instant, LocalDate date, ZoneId zone) {
        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
        return !instant.isBefore(start) && instant.isBefore(end);
    }
}
```

These tests use concrete transition dates. When testing real systems, pick real business zones and transition dates meaningful to the application. Timezone rules are supplied by the JDK's timezone database and may be updated when local laws change.

## 11. Common Mistakes When Testing Dates and Times

### Using LocalDateTime to Compare Global Points in Time

Two identical `LocalDateTime` values in two zones can represent two different instants. If you need to compare which event occurred earlier/later, convert to `Instant` or use `ZonedDateTime` with resolved offsets.

### Adding 24 Hours to Find the Start of the Next Day

A DST day can be 23 or 25 hours long. Calculate `date.plusDays(1).atStartOfDay(zone)` instead of `start.plus(Duration.ofHours(24))`.

### Using 23:59:59.999 as the End of Day

Timestamp precision can be finer than milliseconds. Use a `[start, end)` interval so data near boundaries is never missed.

### Testing Only Ordinary Times

Add gaps, overlaps, instants immediately before/at transitions, day start/end, and timestamps with nanoseconds.

### Relying on the Machine's Default Timezone

Tests running on developer machines and CI can produce different results if they rely on default timezones. Pass `ZoneId` explicitly and use a fixed `Clock`.

### Storing Local Date-Time Without Zone/Offset

If data represents an occurred event or an appointment that must be uniquely identified, storing only `LocalDateTime` will be insufficient in overlaps. Store `Instant` and zone ID if regional context must be preserved.

### Letting Jackson Lose the Zone During Round-Trip

If JSON contains only the offset, the original `ZoneId` cannot be recovered. If geographic region must be retained, emit the zone ID or store the zone separately; check `WRITE_DATES_WITH_ZONE_ID` and `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` per contract.

## 12. Recommended Cases in a Test Suite

A test suite for dates, times, and timezones should include:

| Group | Case |
|---|---|
| Gap | Local time does not exist when clocks spring forward |
| Gap | Policy for rejecting or shifting gaps is explicitly tested |
| Overlap | Local time has two valid offsets |
| Overlap | Selecting earlier vs. later offset yields two different instants |
| Transition instant | Testing right before, right at, and right after transition instant |
| Day boundary | Exactly at start, one nanosecond before end, and exactly at end |
| DST day length | 23-hour day and 25-hour day |
| Zone conversion | Same instant displays as different local dates/times across zones |
| Jackson round-trip | Preserves instant, offset, and zone per JSON contract |
| Clock | Tests are independent of real time or machine default timezone |
| Precision | Nanosecond/millisecond at boundaries and database precision |

## Conclusion

DST testing must catch two special situations: local times that do not exist in a gap and local times that occur twice in an overlap. Use `ZoneRules` to determine valid offsets, select a clear policy, and use `Instant` when actual elapsed duration is needed. For day boundaries, calculate the start of the next day from `LocalDate.plusDays(1)` in the business zone and use a half-open interval `[start, end)`, because local days can be 23 or 25 hours long. When integrating Jackson, register `JavaTimeModule`, clearly define the JSON form, and test round-trips to preserve instant, offset, or zone according to the data contract.
