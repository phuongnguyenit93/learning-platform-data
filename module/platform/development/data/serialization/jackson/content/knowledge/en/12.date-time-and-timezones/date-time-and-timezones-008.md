# Working with Date and Calendar in Legacy Models

In many long-lived Java applications, dates and times are represented using `java.util.Date` and `java.util.Calendar`. These types still appear in entities, DTOs, legacy APIs, third-party libraries, and integration systems. Jackson supports reading and writing them, yet it is necessary to understand the meaning of each type, how Jackson represents time in JSON, and the impact of timezones.

`Date` primarily represents a point on the timeline, measured in milliseconds since the Unix epoch. `Calendar` also holds a point in time, while providing a way to interpret that point according to a timezone, locale, and calendar fields such as year, month, day, and hour. Both types belong to Java's legacy date-time model; for new code, `java.time` usually expresses semantics more clearly. However, when working with existing systems, you must know how to map `Date` and `Calendar` properly with Jackson without shifting points in time or losing required timezone information.

## 1. Distinguishing Date and Calendar

### 1.1. Date Represents a Point in Time

`java.util.Date` represents an instant: a point on the timeline, stored as milliseconds since `1970-01-01T00:00:00Z`.

```java
Date now = new Date();
long epochMillis = now.getTime();
```

The `epochMillis` value carries no timezone. The same `Date` can be displayed as different local times depending on the timezone used during formatting.

For example, one instant can be represented as:

- `2026-11-12T09:00:00Z` in UTC.
- `2026-11-12T16:00:00+07:00` in timezone UTC+07:00.

This is the same point in time. `Date` does not store information about which timezone it was originally created from. `Date.toString()` displays using the environment's default timezone, so that string should not be used as a data exchange contract.

### 1.2. Calendar Interprets a Point in Time by Timezone

`Calendar` provides calendar fields and a timezone for working with time:

```java
Calendar calendar = Calendar.getInstance(
    TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
);

calendar.set(2026, Calendar.NOVEMBER, 12, 16, 0, 0);
calendar.set(Calendar.MILLISECOND, 0);
```

Note that `Calendar` uses 0-based months: `Calendar.JANUARY` is month 0 and `Calendar.DECEMBER` is month 11. Therefore, when calling `calendar.set(year, month, day, ...)`, use `Calendar` constants instead of passing ordinary 1-based month numbers.

`Calendar` holds an instant together with an interpretation in a timezone. A `GregorianCalendar` created with `Asia/Ho_Chi_Minh` can display the same instant in that timezone's local time. If converted to `Date` via `calendar.getTime()`, the result is the corresponding instant; the `Date` object does not retain the Calendar's timezone.

### 1.3. Quick Comparison

| Characteristic | `Date` | `Calendar` |
|---|---|---|
| Nature | Instant in epoch milliseconds | Instant with calendar fields and timezone |
| Stores dedicated timezone | No | Yes |
| Get epoch milliseconds | `getTime()` | `getTimeInMillis()` |
| Mutability | Mutable | Mutable |
| Year/month/day field manipulation | Inconvenient | Has fields `Calendar.YEAR`, `MONTH`, `DAY_OF_MONTH` |
| Current time creation | `new Date()` | `Calendar.getInstance()` |
| Commonly seen in | Legacy APIs/DTOs/entities | Calendars, legacy apps needing calendar fields or timezones |

Both types are mutable. Sharing an instance across multiple components allows one place to mutate the value unexpectedly for another. When stable state is needed, make a copy or convert to immutable types like `Instant`/`ZonedDateTime` at an appropriate boundary.

## 2. How Does Jackson Support Date and Calendar?

Jackson Databind natively supports `java.util.Date` and `java.util.Calendar` among legacy date-time types. For these types, registering `JavaTimeModule` is not normally required just to read/write `Date` or `Calendar`.

DTO example:

```java
import java.util.Calendar;
import java.util.Date;

public class LegacyEvent {
    private Date createdAt;
    private Calendar scheduledAt;

    public Date getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Date createdAt) {
        this.createdAt = createdAt;
    }

    public Calendar getScheduledAt() {
        return scheduledAt;
    }

    public void setScheduledAt(Calendar scheduledAt) {
        this.scheduledAt = scheduledAt;
    }
}
```

Under Jackson 2's common default configuration, `SerializationFeature.WRITE_DATES_AS_TIMESTAMPS` is enabled, so `Date` and `Calendar` are usually written as millisecond timestamp numbers. Example:

```json
{
  "createdAt": 1794474000000,
  "scheduledAt": 1794477600000
}
```

This timestamp is milliseconds since the Unix epoch, not seconds. When reading a JSON number into `Date` or `Calendar`, Jackson interprets it in milliseconds.

Do not assume every API uses the same unit. An external system might specify Unix timestamps in seconds. Passing a seconds value directly into `Date(long)` yields a time near 1970 instead of the intended point in time. The contract must state the unit clearly; if needed, convert explicitly with a controlled multiplication by 1000.

## 3. Writing Date and Calendar as ISO-8601 Strings

Millisecond timestamps are easy for machines to process but not easy to read directly. Many APIs prefer representing time as ISO-8601 strings with an offset or UTC marker.

You can disable `WRITE_DATES_AS_TIMESTAMPS`:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Jackson will use string date-time formatting according to the mapper's date format and timezone. With `StdDateFormat`, the string typically follows an ISO-8601/RFC 3339 compatible format, for example:

```json
{
  "createdAt": "2026-11-12T09:00:00.000+00:00"
}
```

The exact appearance depends on the date format, timezone, and Jackson version/configuration. If the contract specifically requires UTC strings ending in `Z`, or a fixed number of fractional second digits, configure and test the format instead of relying on defaults.

## 4. Configuring a Consistent Timezone on ObjectMapper

If an API specifies that all date-time values are serialized and deserialized in UTC, you can set the timezone on the mapper:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.util.StdDateFormat;
import java.util.TimeZone;

ObjectMapper mapper = new ObjectMapper();
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
mapper.setTimeZone(TimeZone.getTimeZone("UTC"));
mapper.setDateFormat(
    new StdDateFormat()
        .withTimeZone(TimeZone.getTimeZone("UTC"))
        .withColonInTimeZone(true)
);
```

Setting a mapper-wide timezone is useful when the entire contract follows the same convention. If one field has a special requirement, you can use `@JsonFormat` on that property.

Remember:

- `Date` is inherently an instant and carries no timezone. Timezone only affects how Jackson formats or interprets strings lacking an offset.
- `Calendar` has its own timezone. When serialized as a timestamp, JSON retains only the instant; the Calendar's original timezone is not reflected in the timestamp number.
- When serialized as a string, the timezone used for formatting can change the displayed hour and offset without necessarily changing the instant.
- Strings with `Z` or an offset like `+07:00` describe an instant more unambiguously than strings without a timezone.

## 5. Using JsonFormat Per Property

If a DTO contains fields with different conventions, `@JsonFormat` allows declaring individual formats.

```java
import com.fasterxml.jackson.annotation.JsonFormat;
import java.util.Date;

public class AuditRecord {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd'T'HH:mm:ss.SSSXXX",
        timezone = "UTC"
    )
    private Date occurredAt;

    public Date getOccurredAt() {
        return occurredAt;
    }

    public void setOccurredAt(Date occurredAt) {
        this.occurredAt = occurredAt;
    }
}
```

The pattern above has these components:

| Symbol | Meaning |
|---|---|
| `yyyy` | Calendar year |
| `MM` | Month |
| `dd` | Day of month |
| `HH` | Hour in 24-hour clock |
| `mm` | Minute |
| `ss` | Second |
| `SSS` | Milliseconds |
| `XXX` | Timezone offset formatted as `Z` or `+07:00` |
| `'T'` | Fixed literal character T separating date and time |

Do not confuse `MM` (month) with `mm` (minute). Also use `yyyy` rather than `YYYY` when you want the calendar year; `YYYY` is week-based year in `SimpleDateFormat` patterns and can produce unexpected results near year boundaries.

If the API wants Vietnam's timezone:

```java
@JsonFormat(
    shape = JsonFormat.Shape.STRING,
    pattern = "yyyy-MM-dd'T'HH:mm:ss.SSSXXX",
    timezone = "Asia/Ho_Chi_Minh"
)
private Date occurredAt;
```

For the same instant, the string will show the corresponding local time and offset. If the API exchanges data across multiple countries, UTC or explicit offsets are usually easier to handle than sending local times without offsets.

## 6. Working with Calendar and Timezone

`Calendar` stores a timezone, but how Jackson serializes decides whether that information is retained in JSON.

### 6.1. Timestamps Do Not Preserve the Original Timezone

Example:

```java
Calendar calendar = Calendar.getInstance(
    TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
);
calendar.setTimeInMillis(1794474000000L);

String json = mapper.writeValueAsString(calendar);
```

If the mapper is writing timestamps, JSON contains only the millisecond number. When deserializing that number back into `Calendar`, Jackson must create the Calendar using the default timezone or the timezone configured on the mapper; the object's original timezone cannot be inferred from the timestamp.

If both the instant and the timezone must be preserved as part of the contract, serialize as a string with an offset or send two separate fields (e.g., UTC instant and zone ID). An offset like `+07:00` is not identical to the zone ID `Asia/Ho_Chi_Minh`: a zone ID contains historical rules and changes over time, while an offset is merely the difference at one point in time.

### 6.2. Formatting Calendar as a String

You can place `@JsonFormat` on Calendar:

```java
public class Appointment {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd'T'HH:mm:ss.SSSXXX",
        timezone = "Asia/Ho_Chi_Minh"
    )
    private Calendar startAt;

    public Calendar getStartAt() {
        return startAt;
    }

    public void setStartAt(Calendar startAt) {
        this.startAt = startAt;
    }
}
```

Timezone in the annotation governs how that property is formatted and parsed under that configuration. If you need to preserve arbitrary per-user zone IDs, having only an offset in the string is not enough to capture full timezone rules. Store the zone ID separately or migrate to `ZonedDateTime` in newer models.

## 7. Date-Time Strings Without a Timezone Are Very Prone to Confusion

A string such as:

```json
{
  "scheduledAt": "2026-11-12 16:00:00"
}
```

does not state which timezone 16:00 belongs to. If the server is in UTC while the user entered Vietnam time, the exact same string can be interpreted as two different instants.

If you are forced to maintain a legacy format without an offset, specify the timezone in the contract and configure consistently:

```java
@JsonFormat(
    shape = JsonFormat.Shape.STRING,
    pattern = "yyyy-MM-dd HH:mm:ss",
    timezone = "Asia/Ho_Chi_Minh"
)
private Date scheduledAt;
```

This format still carries risk if producer and consumer do not follow the exact same convention. For new APIs, prefer ISO-8601 with `Z` or an offset:

```json
{
  "scheduledAt": "2026-11-12T16:00:00+07:00"
}
```

A local time string without an offset can be a valid requirement if it describes wall-clock time, such as "appointment at 9 AM in the branch's local time". In that case, pass the zone ID as well or determine the zone from the resource, rather than treating it as a UTC instant.

## 8. Timestamp Units: Seconds or Milliseconds?

`Date` and `Calendar` use milliseconds since epoch. Some other APIs send Unix timestamps in seconds.

Example:

```java
long epochSeconds = 1794474000L;
Date fromSeconds = new Date(Math.multiplyExact(epochSeconds, 1000L));

long epochMillis = 1794474000000L;
Date fromMillis = new Date(epochMillis);
```

`Math.multiplyExact` helps detect arithmetic overflow when multiplying seconds by 1000. Do not guess the unit based on digit count because that easily fails on historical data, future dates, or timestamps with other units. State the unit clearly in the schema, field name, or contract.

If a JSON number maps directly into `Date`, Jackson uses milliseconds. If an API sends seconds, convert in an adapter or use a custom deserializer with a clear contract. Do not change the mapper's global timestamp semantics if only one partner sends a different unit.

## 9. Calendar Is Mutable and Lenient

`Calendar` can be modified after creation:

```java
Calendar calendar = Calendar.getInstance();
calendar.add(Calendar.DAY_OF_MONTH, 1);
```

A shared reference can be mutated unexpectedly. When storing values in domain objects or passing across components, consider copying:

```java
Calendar copy = (Calendar) original.clone();
```

`Calendar` can also be lenient by default. For example, a day exceeding the month's range may be normalized into the following month rather than rejected immediately. If reading legacy calendar data and strict validation is needed:

```java
Calendar calendar = new GregorianCalendar(
    TimeZone.getTimeZone("UTC")
);
calendar.setLenient(false);
```

Jackson does not automatically guarantee every calendar value is valid under business rules. If an input format allows calendar dates, validate dates after parsing or use `java.time` types which have clearer parsing and validation APIs.

## 10. Common Mistakes When Using Jackson with Date and Calendar

### 10.1. Confusing Millisecond Timestamps with Seconds

Passing a seconds timestamp into `new Date(long)` creates a wildly wrong point in time. Identify the unit before converting.

### 10.2. Relying on the Server's Default Timezone

A local machine may use UTC+07, while a production container uses UTC. If strings lack an offset, results can differ across environments. Set timezone explicitly or use strings with offsets.

### 10.3. Thinking Date Stores a Timezone

`Date` stores only an instant. Calling `toString()` may display the machine's default timezone, but that is not a timezone stored inside Date.

### 10.4. Thinking Timestamps Preserve Calendar Timezone

Epoch milliseconds retain only the instant. When restored as a Calendar, the timezone is chosen from configuration or environment; the original zone ID cannot be recovered from that number alone.

### 10.5. Using the Wrong Pattern

`MM` is month, `mm` is minute; `HH` is 24-hour clock, `hh` is 12-hour clock; `XXX` represents the offset. A wrong pattern may still parse yet produce unexpected times.

### 10.6. Using Offset-less Strings Across Multiple Timezones

`2026-11-12 16:00:00` does not identify an instant without knowing the timezone. Include an offset or zone ID in the contract.

### 10.7. Serializing Calendar While Forgetting the Need to Preserve Zone ID

If the system needs to redisplay in the original calendar region, a single timestamp is insufficient. Store the zone ID separately or migrate the model to `ZonedDateTime`.

## 11. Testing Date and Calendar

Test epoch or instant values rather than comparing `Date.toString()` strings, because that string depends on the JVM's default timezone.

Example testing Date with timestamps:

```java
class LegacyDateJacksonTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsEpochMillisecondsIntoDate() throws Exception {
        long expectedMillis = 1794474000000L;
        Date date = mapper.readValue(
            Long.toString(expectedMillis),
            Date.class
        );

        assertEquals(expectedMillis, date.getTime());
    }
}
```

For Calendar, check both the instant and the timezone when the contract requires preserving timezone:

```java
Calendar calendar = mapper.readValue(json, Calendar.class);

assertEquals(expectedMillis, calendar.getTimeInMillis());
assertEquals("UTC", calendar.getTimeZone().getID());
```

Timezone assertions are meaningful only when the mapper/annotation actually specifies the desired timezone. If the JSON is strictly a timestamp, ensure tests do not expect recovering an original zone ID that was never present in the data.

For string formats, test:

- Input JSON with offset `Z`.
- Input JSON with offset `+07:00`.
- Offset-less strings if legacy APIs still support them.
- Milliseconds present, absent, or having varying digit counts.
- Values near DST transitions in timezones with DST rules.
- Invalid dates and out-of-range timestamps.
- The same payload executed in environments with different default timezones.

## 12. When Should You Migrate to java.time?

`Date` and `Calendar` remain necessary when integrating legacy code, but the `java.time` API from Java 8 onward expresses temporal semantics much more clearly:

| Legacy Type | Typically Appropriate java.time Type | Meaning |
|---|---|---|
| `Date` | `Instant` | An absolute point on the timeline |
| `Calendar` when timezone region is needed | `ZonedDateTime` | Date and time with zone ID and timezone rules |
| `Calendar` when offset is needed | `OffsetDateTime` | Date and time with UTC offset |
| Date field without time | `LocalDate` | Calendar date, no timezone |
| Time field without date | `LocalTime` | Time of day, no timezone |
| Local date-time without known zone | `LocalDateTime` | Calendar date and time, instant not yet resolved |

Jackson 2 requires the `jackson-datatype-jsr310` module and `JavaTimeModule` to properly support `java.time` types:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Register the module and test formats against the Jackson version in use. In Spring Boot applications, usually let the framework manage the module and customize via the appropriate builder/customizer rather than creating a standalone mapper that drops auto-configuration.

### 12.1. Converting Between Date and Instant

`Date` and `Instant` both represent a point in time, so conversion is direct:

```java
Date legacyDate = new Date();
Instant instant = legacyDate.toInstant();

Date restored = Date.from(instant);
```

### 12.2. Converting Between Calendar and ZonedDateTime

```java
Calendar legacyCalendar = Calendar.getInstance(
    TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
);

ZonedDateTime zoned = legacyCalendar.toInstant()
    .atZone(legacyCalendar.getTimeZone().toZoneId());

GregorianCalendar restored = GregorianCalendar.from(zoned);
```

When converting, determine clearly whether you want to preserve the instant or preserve the calendar time. If preserving only the instant, the timezone can be chosen again on display. If preserving the calendar region, both `ZoneId` must be retained.

## 13. Configuration Workflow for Systems Using Legacy Models

When integrating a legacy API or file containing `Date`/`Calendar`, follow this sequence:

1. Determine whether the field represents an instant, a calendar date, or a local time.
2. Determine whether JSON uses timestamps or strings; if timestamps, specify seconds or milliseconds.
3. If strings, require ISO-8601 with offset whenever possible; otherwise, specify an explicit timezone.
4. Configure `ObjectMapper` in one place, setting timezone and date format before use.
5. Use `@JsonFormat` for properties with custom formats; avoid mutating a shared mapper per request.
6. Verify whether zone ID preservation is required if DTOs use `Calendar`; timestamps do not store that information.
7. Test both serialization and deserialization, and run tests under different default timezones.
8. For new code, consider `Instant`, `OffsetDateTime`, `ZonedDateTime`, or `LocalDate` according to data semantics.

## 14. Quick Reference Table

| Need | Approach |
|---|---|
| Read/write `Date` and `Calendar` with Jackson | Use built-in Jackson Databind support |
| Write dates and times as epoch numbers | Keep `WRITE_DATES_AS_TIMESTAMPS` per contract; unit is milliseconds |
| Write as strings | Disable `WRITE_DATES_AS_TIMESTAMPS` or set `@JsonFormat(shape = STRING)` |
| Use a common timezone | Configure timezone and date format on mapper before use |
| Use a dedicated format for one field | `@JsonFormat(pattern = ..., timezone = ...)` |
| Preserve instant | Use `Date`/`Instant` or timestamps/strings with offsets |
| Preserve calendar region | Store zone ID alongside time; consider `ZonedDateTime` |
| Receive Unix timestamps in seconds | Convert explicitly to milliseconds before creating `Date` |
| Avoid environment timezone dependence | Use explicit UTC/offset and test across multiple timezones |

`Date` and `Calendar` remain widespread in legacy Java systems and are directly supported by Jackson. To avoid discrepancies, remember that `Date` represents an instant, `Calendar` adds timezone-based interpretation, and standard JSON timestamps keep only milliseconds since epoch. Set timezones and formats explicitly, distinguish seconds from milliseconds, test both conversion directions, and store zone IDs separately if the contract needs to preserve the calendar region. For new development, choosing `java.time` types matching the temporal semantics makes models clearer and less reliant on the mutable state of legacy APIs.
