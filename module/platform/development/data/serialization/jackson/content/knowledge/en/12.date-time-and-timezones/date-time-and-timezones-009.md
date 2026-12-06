# Preserving Instants and Assessing Timezone Information Loss

Dates and times in Java are not just a number or a string. A value can represent **an absolute point on the timeline**, **local wall-clock time**, **a UTC offset**, or **a timezone region with historical and daylight saving time (DST) rules**. These types do not carry the same amount of information.

When Jackson converts dates and times to JSON and reads them back, the choice of Java type and JSON format determines which information is retained. Storing only a UTC point in time can keep the exact instant yet lose the original timezone region. Storing only local time can keep the wall-clock time yet fail to identify an absolute point in time.

To design properly, distinguish `Instant`, `OffsetDateTime`, `ZonedDateTime`, and `LocalDateTime`, then choose the JSON format and Jackson configuration according to the data's purpose.

## 1. What Are Instant, Offset, and Time Zone?

Three concepts are often conflated:

- **Instant:** a single point on the timeline, independent of display timezone.
- **UTC offset:** the difference from UTC at a given point in time, e.g., `+07:00` or `-05:00`.
- **Time zone:** an identifier such as `Europe/Paris` or `Asia/Tokyo`, accompanied by historical rules that can change by date, season, or legal decision.

For example, the same point in time can be displayed in multiple regions:

```text
Instant: 2026-11-12T09:00:00Z

UTC:              2026-11-12 09:00 +00:00
Asia/Tokyo:       2026-11-12 18:00 +09:00
America/New_York: 2026-11-12 04:00 -05:00
```

Three ways of writing represent the same point in time, while display offset and region information differ.

An offset like `+09:00` does not say the data belongs to `Asia/Tokyo`. Multiple regions can share the same offset at a given time; a single region can also change offsets according to DST rules. Therefore, storing an offset is not equivalent to storing a ZoneId.

## 2. Key Date-Time Types in java.time

| Java Type | Retained Information | Determines an Instant? |
|---|---|---|
| `Instant` | Absolute point on the timeline | Yes |
| `OffsetDateTime` | Local date-time with UTC offset | Yes |
| `ZonedDateTime` | Date-time, offset, and ZoneId with rules | Yes |
| `LocalDateTime` | Wall-clock date and time, no offset/zone | No |
| `LocalDate` | Calendar date, no time and no zone | No |
| `LocalTime` | Wall-clock time, no date and no zone | No |
| `ZoneId` | Timezone region identifier and its rules | Cannot stand alone without date-time |

### 2.1. Instant: Storing an Absolute Point in Time

`Instant` represents a point on the timeline, commonly used for:

- Record creation times.
- Payment or event receipt times.
- Log, audit, and message timestamps.
- Reference points that must be compared across multiple systems.

```java
Instant instant = Instant.parse("2026-11-12T09:00:00Z");
```

`Instant` does not store the sender's original timezone. When displaying it to a user, convert it to the desired timezone region:

```java
ZoneId zone = ZoneId.of("Asia/Tokyo");
ZonedDateTime localView = instant.atZone(zone);
```

If input JSON is `2026-11-12T16:00:00+07:00` and the application reads it into `Instant`, the point in time is normalized to `2026-11-12T09:00:00Z`. The instant remains accurate, but the original `+07:00` offset is no longer inside the Instant object.

### 2.2. OffsetDateTime: Keeps Offset but Drops Region

`OffsetDateTime` contains date and time along with a specific UTC offset:

```java
OffsetDateTime value =
    OffsetDateTime.parse("2026-11-12T16:00:00+07:00");
```

This type determines an Instant:

```java
Instant instant = value.toInstant();
```

It preserves `+07:00`, but does not know which region that offset came from. It cannot answer whether this time belongs to `Asia/Bangkok`, `Asia/Ho_Chi_Minh`, or another region sharing the same offset at that moment.

Use `OffsetDateTime` when the contract needs to retain the offset sent by the source and does not need to apply future timezone region rules.

### 2.3. ZonedDateTime: Keeps ZoneId and Regional Rules

`ZonedDateTime` consists of date, time, the offset at that instant, and ZoneId:

```java
ZonedDateTime meeting = ZonedDateTime.of(
    2026, 11, 12,
    10, 0, 0, 0,
    ZoneId.of("Europe/Paris")
);
```

This object retains region information `Europe/Paris`, allowing Java to apply the region's rule set to determine the offset at the corresponding date and time.

`ZonedDateTime` is appropriate when:

- Users book appointments in a city's local time.
- The system needs to calculate dates/times under DST.
- Original timezone region must be retained for display or recalculation.
- An event's meaning is tied to a region, such as local opening hours or local meeting schedules.

### 2.4. LocalDateTime: Strictly Local Time

`LocalDateTime` contains no offset or ZoneId:

```java
LocalDateTime local = LocalDateTime.of(2026, 11, 12, 10, 0);
```

This value means only "November 12, 2026, at 10 o'clock". It is impossible to tell whether that is 10 o'clock in Tokyo, Paris, or New York without an additional region.

Do not use `LocalDateTime` for timestamps of events that occurred if the system needs to accurately compare points in time across regions. It fits civil calendar data such as opening hours or appointment times when the timezone region is stored separately.

## 3. How Does Jackson Handle Dates and Times?

JSON has no dedicated date/time type. Dates and times are commonly exchanged as:

- ISO-8601/RFC 3339 strings.
- Numeric timestamps in an agreed unit.
- A JSON object with component fields.

For Jackson to map `java.time` types such as `Instant`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`, a Jackson 2.x application normally needs the module:

```groovy
implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
```

Or Maven:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
```

In Spring Boot applications, the appropriate module is usually integrated by dependency management and auto-configuration matching the Boot version. If creating a standalone `ObjectMapper`, register the corresponding module.

### 3.1. Configuring JavaTimeModule and ISO Strings

A common configuration:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

When `WRITE_DATES_AS_TIMESTAMPS` is disabled, Java Time date-time types are generally written as text strings rather than numeric timestamps or arrays.

Example:

```java
Instant instant = Instant.parse("2026-11-12T09:00:00Z");

String json = mapper.writeValueAsString(instant);
```

Result shape:

```json
"2026-11-12T09:00:00Z"
```

ISO strings are readable, visually inspectable, and clearly show the offset if the data type contains one. However, the exact string format still depends on the Java type and Jackson features.

### 3.2. Enabling ZoneId When Serializing ZonedDateTime

A critical point: `ZonedDateTime` can contain a ZoneId in the Java object, yet default JSON formatting may emit only date-time with offset without the region name.

For example, value in Java:

```java
ZonedDateTime parisTime = ZonedDateTime.of(
    2026, 11, 12, 10, 0, 0, 0,
    ZoneId.of("Europe/Paris")
);
```

If only date-time with offset is written:

```json
"2026-11-12T10:00:00+01:00"
```

then readers know the offset is `+01:00`, but do not know the original ZoneId was `Europe/Paris`.

To preserve the ZoneId in the serialized string, enable:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
    .build();
```

The output for `ZonedDateTime` can then include the ZoneId in square brackets:

```json
"2026-11-12T10:00:00+01:00[Europe/Paris]"
```

When read back into `ZonedDateTime`, region information can be recovered alongside offset and date-time. Verify the serializer/deserializer configuration for your Jackson version and test an actual round-trip.

### 3.3. Instant and OffsetDateTime Have Different Serialization Meanings

Example:

```java
Instant instant = Instant.parse("2026-11-12T09:00:00Z");

OffsetDateTime offsetTime =
    OffsetDateTime.parse("2026-11-12T16:00:00+07:00");
```

These two values represent the same point in time. However:

- Serializing `Instant` expresses the point in time normalized to UTC.
- Serializing `OffsetDateTime` retains the `+07:00` offset.
- Serializing `ZonedDateTime` can retain the ZoneId as well if `WRITE_DATES_WITH_ZONE_ID` is enabled.

Choose the type based on the information the contract must preserve, not merely on what the input string looks like.

## 4. What Information Is Lost When Converting Between Types?

Consider a string with complete offset and region:

```text
2026-11-12T10:00:00+01:00[Europe/Paris]
```

Different target types retain different information:

| Target Type | Conceptual Result | Lost Information |
|---|---|---|
| `ZonedDateTime` | 10:00 +01:00, `Europe/Paris` | No major component lost if parsed properly |
| `OffsetDateTime` | 10:00 +01:00 | Loses ZoneId `Europe/Paris` |
| `Instant` | 09:00Z | Loses original offset and ZoneId |
| `LocalDateTime` | 10:00 | Loses offset, ZoneId, and ability to determine Instant |

Diagram:

```text
ZonedDateTime
  local date-time + offset + ZoneId
          |
          +----> OffsetDateTime
          |       local date-time + offset
          |       (loses ZoneId)
          |
          +----> Instant
          |       absolute point in time
          |       (loses original offset and ZoneId)
          |
          +----> LocalDateTime
                  wall-clock time
                  (loses offset, ZoneId, Instant)
```

A conversion may keep the instant accurate while still losing context. This is the difference between **preserving the Instant** and **preserving full source temporal information**.

### 4.1. Converting ZonedDateTime to Instant

```java
Instant instant = zonedDateTime.toInstant();
```

This is the right conversion when only the point in time needs to be preserved. The original ZoneId cannot be recovered from Instant without storing additional information.

### 4.2. Converting ZonedDateTime to OffsetDateTime

```java
OffsetDateTime offsetDateTime =
    zonedDateTime.toOffsetDateTime();
```

The point in time and the offset at that point are retained. Regional rule sets such as DST, region name, and historical information are no longer present in the target type.

### 4.3. Converting ZonedDateTime to LocalDateTime

```java
LocalDateTime localDateTime =
    zonedDateTime.toLocalDateTime();
```

Retains the wall-clock time part. When converting back, you must supply a ZoneId and may need to resolve non-existent or repeated times caused by DST.

## 5. Offset Cannot Replace ZoneId

An offset is a fixed number at a point in time. A ZoneId is a region name tied to rules.

Example:

```java
ZoneOffset offset = ZoneOffset.of("+01:00");
ZoneId region = ZoneId.of("Europe/Paris");
```

In winter, Paris can use `+01:00`; in summer, this region uses `+02:00`. Storing only `+01:00` leaves the application unaware that it needs to change to `+02:00` for a summer date.

Example with the same local time:

```java
LocalDateTime local = LocalDateTime.of(2026, 7, 1, 10, 0);

ZonedDateTime paris = local.atZone(ZoneId.of("Europe/Paris"));
ZonedDateTime fixed = local.atZone(ZoneOffset.of("+01:00"));
```

The two values produce two different Instants because Paris's offset in July is `+02:00`, while the fixed offset remains `+01:00`.

Therefore:

- Use `ZoneOffset` when a fixed difference is required.
- Use `ZoneId` when a geographic region's rules are required.
- Use `ZonedDateTime` when a specific date-time needs to be tied to a region.
- Use `OffsetDateTime` when preserving an offset without needing regional rules.

## 6. DST Can Make Local Times Ambiguous

Some timezone regions adjust clocks for DST. When clocks switch to summer time or return to standard time, some local times can:

- Not exist (gap): clocks skip over a time interval.
- Occur twice (overlap): clocks turn back, repeating a wall-clock hour.

For example, in `Europe/Paris`:

- When switching to summer time, a time like 02:30 may not exist on the transition day.
- When returning to standard time, 02:30 may occur twice with two different offsets.

A `LocalDateTime` like `2026-10-25T02:30` is insufficient to uniquely identify a point in time if the timezone region is in an overlap.

You can inspect valid offsets using `ZoneRules`:

```java
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);
ZoneId zone = ZoneId.of("Europe/Paris");

List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(local);
```

The result can have:

- 0 offsets: local time does not exist due to gap.
- 1 offset: local time uniquely determines an offset.
- 2 offsets: local time is repeated due to overlap.

`LocalDateTime.atZone(zone)` has default gap/overlap handling rules, such as adjusting time in a gap and selecting one offset in an overlap. If business logic requires the user to choose the occurrence explicitly, check `getValidOffsets` and prompt for a selection instead of letting defaults decide.

## 7. Preserving Instants Differs from Preserving Appointments

Two kinds of temporal data serve different purposes.

### 7.1. Events That Already Occurred

Examples: when a transaction was confirmed, when a message was received, when a log was created.

For these events, the most important thing is usually the Instant:

```java
Instant createdAt = Instant.now();
```

Storing in UTC makes comparing, sorting, and synchronizing across multiple services easier. If you need to know what time the user saw or which region the event originated from, store the source ZoneId/offset as separate metadata.

### 7.2. Future Appointments

Example: a meeting at 09:00 every Monday in Paris. The business goal is usually to preserve the local time in the region, even if DST rules change.

Storing only an Instant can lose the intent "09:00 in Paris". If regional rules change in the future, displaying a fixed Instant may no longer yield 09:00 local time.

For appointments, you can store:

```text
localDateTime = 2027-04-12T09:00
zoneId        = Europe/Paris
resolvedInstant = ... (if needed for confirmed schedules)
```

When execution or notification time arrives, the application applies ZoneId rules to compute the corresponding Instant. For recurring schedules, storing local time and ZoneId is especially important; a single Instant cannot describe an entire recurring local-time rule.

## 8. Numeric Timestamps and ISO-8601 Strings

Jackson can serialize dates and times as numeric timestamps or strings.

### 8.1. Numeric Timestamps

Numeric timestamps need a clear unit:

- Epoch seconds: seconds since the Unix epoch.
- Epoch milliseconds: milliseconds since the Unix epoch.
- Some Java Time configurations may use decimal seconds to represent nanoseconds.

Example of two numeric values with different units:

```text
Epoch seconds:      1794474000
Epoch milliseconds: 1794474000000
```

If the sender uses milliseconds while the receiver interprets seconds, the time will be massively wrong.

Jackson has features such as `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` and `READ_DATE_TIMESTAMPS_AS_NANOSECONDS` affecting how timestamps are interpreted for Java Time types. Default configuration and exact behavior depend on the module/data type. For `java.util.Date`, timestamps are normally interpreted as milliseconds; do not assume every date-time type shares identical rules.

If using numeric timestamps, the API contract must state the unit, precision, and read/write rules. Avoid a bare `timestamp` field without defining seconds or milliseconds.

### 8.2. ISO-8601 Strings

Example:

```json
{
  "createdAt": "2026-11-12T09:00:00Z",
  "scheduledAt": "2026-11-12T10:00:00+01:00"
}
```

ISO strings have advantages:

- Easy to read and debug.
- Can express offsets.
- Less ambiguous than numeric timestamps regarding units.
- Well suited across different systems and languages.

However, an ISO string with an offset does not necessarily carry a ZoneId. If a region such as `Europe/Paris` must be preserved, pass the ZoneId explicitly or store a separate zone field.

## 9. Configuring the Mapper to Preserve Zones

A common Jackson 2.x configuration when writing dates and times as strings while preserving `ZonedDateTime`'s ZoneId:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
    .build();
```

Round-trip example:

```java
ZonedDateTime original = ZonedDateTime.of(
    2026, 11, 12, 10, 0, 0, 0,
    ZoneId.of("Europe/Paris")
);

String json = mapper.writeValueAsString(original);

ZonedDateTime restored =
    mapper.readValue(json, ZonedDateTime.class);

System.out.println(original.equals(restored));
System.out.println(original.getZone());
System.out.println(restored.getZone());
```

With a ZoneId-preserving configuration, the goal is to preserve:

- Local date and time.
- Offset at that instant.
- Region ZoneId.
- Corresponding Instant.

If `WRITE_DATES_WITH_ZONE_ID` is disabled, the string may contain only the offset. When reading back, the application can keep the Instant accurate but fail to recover the original region zone.

### 9.1. Storing Zone in a Separate Field

Another clear API design is separating the data:

```json
{
  "localDateTime": "2026-11-12T10:00:00",
  "zoneId": "Europe/Paris"
}
```

DTO:

```java
public record ZonedSchedule(
    LocalDateTime localDateTime,
    String zoneId
) {
}
```

When creating ZonedDateTime:

```java
ZonedDateTime scheduled = schedule.localDateTime()
    .atZone(ZoneId.of(schedule.zoneId()));
```

This clarifies the contract, works easily with systems that do not support ISO strings with `[Europe/Paris]`, and allows separate ZoneId validation. If a specific occurrence inside a DST overlap must be identified, add the chosen offset or a clear policy.

## 10. @JsonFormat and Date-Time Formatting

`@JsonFormat` can control the pattern or timezone for a property:

```java
import com.fasterxml.jackson.annotation.JsonFormat;

public class EventRequest {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd'T'HH:mm:ssXXX"
    )
    private OffsetDateTime occurredAt;

    public OffsetDateTime getOccurredAt() {
        return occurredAt;
    }

    public void setOccurredAt(OffsetDateTime occurredAt) {
        this.occurredAt = occurredAt;
    }
}
```

In the pattern above, `XXX` represents the offset as `+07:00` or `Z`.

Some notes:

- The pattern must match the Java type and the format the sender actually uses.
- `LocalDateTime` has no offset; adding a pattern or timezone does not turn it into an Instant.
- `OffsetDateTime` keeps the offset, but does not automatically retain the region name.
- For `ZonedDateTime`, if ZoneId is needed, control how zone ID is written explicitly; use `WRITE_DATES_WITH_ZONE_ID` or a separate field contract.
- Do not use the server's default timezone as an implicit business rule.

If timezone in `@JsonFormat` is needed, clarify whether you want to convert an instant to a display timezone or parse a local date-time under an agreed timezone. The two operations have different meanings.

## 11. Information Loss During Conversion and Storage

The table below summarizes several common operations:

| Operation | Instant preserved? | Original offset? | Original ZoneId? |
|---|---|---|---|
| `ZonedDateTime.toInstant()` | Yes | No | No |
| `ZonedDateTime.toOffsetDateTime()` | Yes | Yes | No |
| `ZonedDateTime.toLocalDateTime()` | No longer determinable | No | No |
| Serialize `ZonedDateTime` with offset only | Can be preserved | Yes | May be lost |
| Serialize `ZonedDateTime` with ZoneId | Yes | Yes | Yes |
| Store `Instant` with separate ZoneId | Yes | Can be stored separately if needed | Yes |

Not every loss is a bug. If the system only needs to sort events, Instant is usually enough. If the system must accurately reproduce local times and source regions, additional offset/ZoneId must be retained.

What matters is deciding based on business logic and documenting it in the schema/API.

## 12. Choosing Types by Purpose

| Requirement | Type to Consider | Reason |
|---|---|---|
| Record creation timestamp, logs, audit | `Instant` | An absolute milestone, easy to synchronize |
| API needing to keep client-sent offset | `OffsetDateTime` | Preserves date-time with offset |
| Appointments by geographic region and DST | `ZonedDateTime` or `LocalDateTime` + `ZoneId` | Preserves local time context and regional rules |
| Birth date, invoice date, holiday | `LocalDate` | Needs no point in time or timezone |
| Daily opening hours | `LocalTime` + separate `ZoneId` if needed | Wall-clock time, can repeat on a calendar |
| Event needing both instant and sender's region | `Instant` + `ZoneId`/offset metadata | Separates absolute point in time from source context |

A storage model may require more than one date-time field. For example, a meeting can store Instant to synchronize calendars while also storing ZoneId to display in the region chosen by the creator.

## 13. Testing Round-Trips and Checking Information Loss

Do not test merely that JSON parses successfully. Test that the exact business information required is preserved.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

import org.junit.jupiter.api.Test;

class ZonedDateTimeSerializationTest {
    private final ObjectMapper mapper = createMapper();

    @Test
    void preservesInstantAndZoneId() throws Exception {
        ZonedDateTime original = ZonedDateTime.of(
            2026, 11, 12, 10, 0, 0, 0,
            ZoneId.of("Europe/Paris")
        );

        String json = mapper.writeValueAsString(original);

        ZonedDateTime restored =
            mapper.readValue(json, ZonedDateTime.class);

        assertEquals(original.toInstant(), restored.toInstant());
        assertEquals(original.getOffset(), restored.getOffset());
        assertEquals(original.getZone(), restored.getZone());
    }

    private static ObjectMapper createMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
            .build();
    }
}
```

If business logic needs only the Instant, the test should assert `toInstant()` equality. If the offset must be kept, compare `getOffset()`. If the region must be kept, compare `getZone()`. Each assertion checks a different kind of information.

For data involving DST, include tests for:

- A date in standard time.
- A date in summer time.
- A local time falling in a DST gap.
- A local time falling in a DST overlap.
- JSON round-trip when ZoneId is present.
- Behavior when the timezone database changes between deployments if future schedules are critical data.

## 14. Common Mistakes

**Using LocalDateTime for event timestamps.** The value has no offset or zone, so it does not identify an absolute point in time. Use Instant or an offset type when synchronization is needed.

**Assuming an offset is a ZoneId.** `+01:00` does not tell which region produced that offset. Store ZoneId separately if regional rules are needed.

**Serializing ZonedDateTime but forgetting ZoneId.** If output has only the offset, reading back can keep the Instant while losing the region zone. Enable `WRITE_DATES_WITH_ZONE_ID` or store ZoneId separately.

**Using numeric timestamps without specifying units.** Seconds and milliseconds differ by 1,000x. Agree on the unit in the contract.

**Relying on the server's default timezone.** Results can differ between local, staging, and production environments. Use explicit ZoneIds.

**Treating local time as always uniquely identifying a point in time.** DST can create gaps or overlaps. Use ZoneRules to check when business logic requires accuracy.

**Testing only JSON strings without testing temporal semantics.** A string can parse successfully while having lost ZoneId or offset. Check Instant, offset, and ZoneId individually.

## 15. Takeaways

- `Instant` preserves the absolute point in time, but does not retain the original offset or ZoneId.
- `OffsetDateTime` preserves date-time with offset, but does not retain a geographic region's rules.
- `ZonedDateTime` preserves date-time, offset, and ZoneId in Java.
- `LocalDateTime` preserves only local time; an Instant cannot be determined without a region or offset.
- Use `JavaTimeModule` for Java Time types and disable `WRITE_DATES_AS_TIMESTAMPS` if the contract chooses ISO strings.
- Enable `WRITE_DATES_WITH_ZONE_ID` or store ZoneId as a separate field when the timezone region must be retained.
- An offset does not replace a ZoneId; DST can create times that do not exist or occur twice.
- For events that occurred, prefer Instant; for future local-time schedules, keep LocalDateTime and ZoneId per business semantics.
- Write separate round-trip assertions for Instant, offset, and ZoneId to know exactly what information remains preserved.
