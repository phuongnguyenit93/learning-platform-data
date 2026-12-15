# Avoid using day-period strings as a stable data-exchange format

Java 16 added the `B` pattern symbol in `DateTimeFormatter` to format *day periods* according to language and locale rules, such as expressions for “in the morning”, “in the afternoon”, or “in the evening”. This is a helpful tool for user interfaces. However, a day-period string is display text that depends on locale and linguistic data; it is not a stable time-exchange format between systems.

Do not store or transmit strings like `in the morning`, `buổi sáng`, or `at night` as canonical time values. These strings do not specify an exact hour, date, time zone, or unique point in time. For data exchange, use appropriate `java.time` types and ISO-8601 formats: `LocalTime` for local wall-clock time, `Instant` for UTC instants, `OffsetDateTime` for instants with an offset, or `ZonedDateTime` when a regional time zone is also needed. `DateTimeFormatter.ISO_ZONED_DATE_TIME` is Java's extended ISO form that includes `ZoneId` in square brackets. If the business domain genuinely has a “morning shift” concept, explicitly define business codes and time boundaries.

## 1. Day periods are locale-specific display labels

In `DateTimeFormatter`, the `B` pattern symbol represents a day period. Unlike `a`, which typically represents AM/PM, `B` supports more flexible time divisions according to locale rules. Depending on the language and time of day, text can be expressed as morning, afternoon, evening, night, or a special term for midday.

Example formatting time for user display:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

class DayPeriodDisplay {
    static String formatForUser(LocalTime time, Locale locale) {
        DateTimeFormatter formatter = DateTimeFormatter.ofPattern("h:mm B", locale);
        return time.format(formatter);
    }

    public static void main(String[] args) {
        LocalTime time = LocalTime.of(9, 30);

        System.out.println(formatForUser(time, Locale.US));
        System.out.println(formatForUser(time, Locale.forLanguageTag("vi-VN")));
    }
}
```

The two calls can produce different phrasing because the locales differ. Exact wording also depends on the locale data used by the JDK. Therefore, generate `B` strings in the presentation layer, close to where the user's language is known; do not treat them as shared data codes across client, server, database, and integration systems.

## 2. Why are day-period strings not canonical time data?

A label like “in the morning” does not carry enough information to identify a point in time:

- **Does not specify an exact hour:** “in the morning” can refer to a wide time span, without telling whether it is 08:15 or 11:45.
- **Locale-dependent:** different languages divide and name day periods differently.
- **Not a global rule:** boundaries between periods can vary by locale and cultural data.
- **Contains no date:** a day-period label does not indicate which day it is.
- **Contains no time zone or offset:** the same local time can correspond to different UTC instants.
- **Unsuitable for round-trip:** the original hour cannot be reliably recovered from a display label.

For example, if a database stores the string `buổi sáng`, another service cannot deduce the exact time to send a notification. If the UI later switches to English, the old string cannot be used directly as an English label either.

Even if all current systems share one language, storing display text creates a fragile contract: changes in translation or locale data can render stored values unrecognizable.

## 3. Use `LocalTime` and ISO local time when exchanging wall-clock time only

If the data is strictly a time of day without a date or time zone, use `LocalTime`. It can be formatted and parsed with `DateTimeFormatter.ISO_LOCAL_TIME`:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;

class LocalTimeExchange {
    static String encode(LocalTime time) {
        return DateTimeFormatter.ISO_LOCAL_TIME.format(time);
    }

    static LocalTime decode(String value) {
        return LocalTime.parse(value, DateTimeFormatter.ISO_LOCAL_TIME);
    }

    public static void main(String[] args) {
        LocalTime original = LocalTime.of(9, 30);
        String wireValue = encode(original);
        LocalTime restored = decode(wireValue);

        System.out.println(wireValue);
        System.out.println(original.equals(restored)); // true
    }
}
```

ISO local time represents hour, minute, second, and fractional seconds when present. It contains no date or time zone. This is the right choice for data such as “the store opens at 09:30 local time”, provided the contract clearly specifies which time zone applies in the business layer.

Do not use `LocalTime` alone for an event requiring a global point in time. `09:30` in two different time zones represents two different instants.

## 4. Use `Instant` when a unique UTC point in time is needed

If the data describes an event that occurred or an absolute point in time, use `Instant`. This is a point on the UTC timeline and can be exchanged using the ISO-8601 format ending in `Z`:

```java
import java.time.Instant;
import java.time.format.DateTimeFormatter;

class InstantExchange {
    static String encode(Instant instant) {
        return DateTimeFormatter.ISO_INSTANT.format(instant);
    }

    static Instant decode(String value) {
        return Instant.parse(value);
    }

    public static void main(String[] args) {
        Instant eventTime = Instant.parse("2026-11-27T02:30:00Z");
        String wireValue = encode(eventTime);

        System.out.println(wireValue);
        System.out.println(decode(wireValue).equals(eventTime)); // true
    }
}
```

`Instant` suits log timestamps, transaction creation times, event ingestion times, or data synchronized between systems. If the UI needs to display the user's time zone, convert `Instant` to `ZonedDateTime` in the presentation layer and only then format it with the appropriate locale.

## 5. Use `OffsetDateTime` or `ZonedDateTime` when time-zone context is needed

Choose the data type based on the time-zone information the contract needs to preserve:

| Type | Information represented | When to use |
| --- | --- | --- |
| `LocalTime` | Wall-clock time, no date and no zone | Opening hours or recurring appointments when the zone is managed separately. |
| `OffsetTime` | Wall-clock time with UTC offset, no date and no region zone | Time data with an offset where historical/future regional rules are not needed. |
| `Instant` | An absolute point on the UTC timeline | Event timestamps or system synchronization. |
| `OffsetDateTime` | Date and time with UTC offset | Timestamps needing to preserve the submitted offset. |
| `ZonedDateTime` | Date, time, offset, and `ZoneId` | Appointments or events needing to retain a regional time zone such as `Asia/Ho_Chi_Minh`. |

Example exchanging a timestamp with an offset:

```java
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

class OffsetDateTimeExchange {
    public static void main(String[] args) {
        OffsetDateTime sentAt = OffsetDateTime.parse(
            "2026-11-27T09:30:00+07:00",
            DateTimeFormatter.ISO_OFFSET_DATE_TIME
        );

        String wireValue = sentAt.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME);
        OffsetDateTime restored = OffsetDateTime.parse(
            wireValue, DateTimeFormatter.ISO_OFFSET_DATE_TIME
        );

        System.out.println(restored.equals(sentAt)); // true
    }
}
```

Offset `+07:00` defines the relationship to UTC at that timestamp, but does not identify a geographic region or regional clock-change rules. If regional identity must be preserved, use `ZonedDateTime`:

```java
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

class ZonedDateTimeExchange {
    public static void main(String[] args) {
        ZonedDateTime appointment = ZonedDateTime.parse(
            "2026-11-27T09:30:00+07:00[Asia/Ho_Chi_Minh]",
            DateTimeFormatter.ISO_ZONED_DATE_TIME
        );

        String wireValue = appointment.format(DateTimeFormatter.ISO_ZONED_DATE_TIME);
        ZonedDateTime restored = ZonedDateTime.parse(
            wireValue, DateTimeFormatter.ISO_ZONED_DATE_TIME
        );

        System.out.println(restored.getZone()); // Asia/Ho_Chi_Minh
        System.out.println(restored.equals(appointment)); // true
    }
}
```

`ZoneId` preserves the region's identity according to the platform's time-zone database. For future schedules, time-zone rules can be updated due to legal changes; the system must decide whether to store a regional local-time intent or a fixed instant. If a recurring schedule crosses a Daylight Saving Time transition in DST-observing regions, clearly define how non-existent or ambiguous (twice-occurring) hours are handled.

## 6. Store recurring schedules using time and `ZoneId`, not day-period labels

Suppose a store opens daily from 09:00 to 17:00 local time. The data should store the two time marks and the time zone:

```java
import java.time.LocalTime;
import java.time.ZoneId;

record BusinessHours(LocalTime opensAt, LocalTime closesAt, ZoneId zone) {}

class BusinessHoursExample {
    public static void main(String[] args) {
        BusinessHours hours = new BusinessHours(
            LocalTime.of(9, 0),
            LocalTime.of(17, 0),
            ZoneId.of("Asia/Ho_Chi_Minh")
        );

        System.out.println(hours.opensAt());
        System.out.println(hours.zone());
    }
}
```

A corresponding JSON contract can be represented with structured fields:

```json
{
  "opensAt": "09:00:00",
  "closesAt": "17:00:00",
  "zone": "Asia/Ho_Chi_Minh"
}
```

These values give receiving systems enough information to understand the local time and applicable zone. At display time, the application can generate day-period strings in the viewer's locale. If a schedule can span midnight, explicitly define the end-day rule; if the schedule is tied to a specific date, combine `LocalDate`, `LocalTime`, and `ZoneId` to determine the instant.

## 7. If the business needs a “morning shift” concept, define a separate business code

Sometimes an application needs not just a UI label, but an actual domain concept such as morning shift, afternoon shift, or night shift. In that case, do not take strings generated by `DateTimeFormatter` as canonical codes. Define an application enum or stable code, and describe its time boundaries:

```java
enum WorkShift {
    MORNING("MORNING"),
    AFTERNOON("AFTERNOON"),
    NIGHT("NIGHT");

    private final String code;

    WorkShift(String code) {
        this.code = code;
    }

    String code() {
        return code;
    }
}
```

Contracts can transmit the code `MORNING` instead of a translated label like `buổi sáng`. If an enum is serialized for exchange or long-term storage, use an explicit code like `code()`; do not use `ordinal()` because enum declaration order can change. An enum is only a classification code; the system still needs rules defining start time, end time, effective dates, and time zone. Those rules should reside in explicitly versioned configuration or business data.

For example, if an application defines the morning shift as 06:00–12:00 at a particular facility, store the two `LocalTime` bounds along with `ZoneId`. Do not rely on CLDR's “morning” boundary to drive timekeeping, payroll, or access permissions.

## 8. Do not parse day-period strings to recover times

Pattern `B` serves locale-based text formatting. Do not design a protocol like this:

```text
{
  "appointmentTime": "9:30 in the morning"
}
```

Another system cannot know for sure which locale generated this string, which exact date's hour it means, or which day-period rules were applied. Parsing also depends on locale and language data; even if parsing succeeds, it cannot recover information absent from the string.

Protocols should transmit canonical values:

```json
{
  "appointmentTime": "2026-11-27T09:30:00+07:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

If it is only a daily recurring time, `"09:30:00"` can be sent together with `timeZone`. If it is an event fixed at an absolute instant, prefer a UTC timestamp such as `"2026-11-27T02:30:00Z"`.

## 9. Separate the data layer from the presentation layer

A stable design keeps canonical temporal values in the domain/API and generates day periods only in the UI:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

class AppointmentView {
    static String displayTime(LocalTime time, Locale userLocale) {
        return time.format(DateTimeFormatter.ofPattern("h:mm B", userLocale));
    }
}
```

The processing flow can be visualized as follows:

```text
Canonical temporal value
LocalTime / Instant / OffsetDateTime / ZonedDateTime
                 |
                 v
       API, database, message
       ISO-8601 / typed structure
                 |
                 v
          Presentation layer
      select user's Locale
                 |
                 v
       DateTimeFormatter with B
                 |
                 v
       Localized day-period label
```

This separation lets you change the UI language without migrating or converting stored data. It also allows clients and servers to exchange values with clear semantics.

## 10. Choosing data types by purpose

| Need | Type/format to use | Avoid using |
| --- | --- | --- |
| Display “morning”, “afternoon” in user's language | `DateTimeFormatter` with `B` pattern and appropriate `Locale` | Storing formatted labels as canonical values. |
| Exchange 09:30 opening hour | `LocalTime` and ISO local time | Strings like “9:30 in the morning”. |
| Exchange event timestamps | `Instant` and UTC ISO instant | Day periods or local time without a zone. |
| Exchange timestamps with offset | `OffsetDateTime` and ISO offset date-time | Manually concatenating date-time strings and locale labels. |
| Preserve regional time zone for appointments | `ZonedDateTime` and Java's ISO zoned date-time formatter (with `ZoneId` extension) | Storing only offset if regional rules are needed. |
| Represent company work shifts | Business enum/code with start time, end time, and `ZoneId` | Using CLDR day periods as attendance rules. |

## 11. Key points to remember

- `B` is the day-period pattern in `DateTimeFormatter`, useful for locale-based display.
- A day period is a text label; it does not uniquely identify a time or instant.
- Text can vary by locale and locale data; do not use it as a stable protocol token.
- Use `LocalTime` for local wall-clock time, `Instant` for UTC instants, `OffsetDateTime` for offset timestamps, and `ZonedDateTime` when `ZoneId` is needed.
- Regional recurring schedules usually need local time and `ZoneId`; business schedules need clearly defined boundaries.
- If a domain has a “morning shift” concept, use a stable business code and separate time rules.
- Format day periods only in the presentation layer, after selecting the user's locale.

Keep temporal data in structured, semantically clear forms; use day periods to help humans read times in their own language. Separating these two concerns keeps exchanged data stable across systems, locales, and JDK versions.

## References

- [DateTimeFormatter – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [DateTimeFormatter – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [LocalTime – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalTime.html)
- [Instant – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [ZonedDateTime – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [DateTimeFormatter pattern letters and ISO formatters – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
