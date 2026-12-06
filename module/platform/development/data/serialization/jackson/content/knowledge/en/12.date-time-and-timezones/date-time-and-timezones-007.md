# Distinguishing Mapper Timezone Configuration from Value Information

When Jackson reads or writes dates and times, you must distinguish **the context timezone of `ObjectMapper`** from **the offset or timezone carried directly in the Java value**. These two pieces of information can interact, yet they are not the same.

For example, `ObjectMapper` may be configured to use `UTC` as its default timezone. That does not mean every `LocalDateTime` value in the program automatically becomes UTC. `LocalDateTime` contains no timezone or offset. Conversely, `OffsetDateTime` carries an offset like `+07:00`, while `ZonedDateTime` carries both the local date-time and a `ZoneId` such as `Asia/Ho_Chi_Minh` or `America/New_York`.

Jackson provides features controlling whether date-time values are adjusted to the context timezone during reading and writing. Failing to distinguish these features from the information inside the value itself can cause an application to unintentionally change offsets, change timezone regions, or lose necessary information during a JSON round-trip.

## 1. Two Different Sources of Temporal Information

In an application using Jackson, timezone-related information can come from two places:

- **Mapper configuration:** the context timezone, e.g., `UTC` or `Asia/Ho_Chi_Minh`. It is the default/adjustment policy Jackson uses for date-time types that support timezones.
- **Java value:** specific temporal information already stored inside the object, such as an `Instant`, an `OffsetDateTime` with offset `+07:00`, or a `ZonedDateTime` with zone `Asia/Ho_Chi_Minh`.

The following diagram illustrates the two sources of information:

```mermaid
flowchart TD
    A[ObjectMapper] --> B[Context timezone]
    C[Java value] --> D[Instant / OffsetDateTime / ZonedDateTime / LocalDateTime]
    B --> E[Configured read and write rules]
    D --> E
    E --> F[Output JSON or deserialized object]
```

The mapper's timezone is not an attribute automatically attached to every date-time object. It only participates in operations and data types where Jackson specifies that the context timezone is used.

## 2. Distinguishing Java Date-Time Types

Before configuring Jackson, pick the right Java type for the data's meaning.

| Java Type | Has date? | Has time? | Carries offset/zone? | Primary Meaning |
|---|---:|---:|---:|---|
| `Instant` | Yes, on timeline | Yes | Does not store local zone | An absolute point on the timeline, normalized to UTC. |
| `LocalDate` | Yes | No | No | A calendar date, e.g., birth date. |
| `LocalTime` | No | Yes | No | Wall-clock time, not tied to a date or timezone. |
| `LocalDateTime` | Yes | Yes | No | Local date and time; does not yet identify an absolute point in time. |
| `OffsetTime` | No | Yes | Has offset | Local time together with a UTC offset. |
| `OffsetDateTime` | Yes | Yes | Has offset | Date and time together with a UTC offset, e.g., `+07:00`. |
| `ZonedDateTime` | Yes | Yes | Has `ZoneId` | Date and time tied to a timezone region and its historical/DST rules. |
| `java.util.Date` | Yes, as instant | Yes | Does not store zone | A point in time in milliseconds since epoch; timezone participates only when displaying or parsing text. |
| `Calendar` | Yes | Yes | Has timezone | A point in time along with the timezone/calendar configured in the object. |

An offset like `+07:00` only indicates the difference from UTC for that value. A `ZoneId` like `Asia/Ho_Chi_Minh` or `Europe/Paris` also represents a region's rules, including historical changes and daylight saving time rules if applicable.

Example:

```java
Instant instant = Instant.parse("2026-11-12T09:00:00Z");

OffsetDateTime offsetDateTime = OffsetDateTime.parse(
        "2026-11-12T16:00:00+07:00"
);

ZonedDateTime zonedDateTime = ZonedDateTime.parse(
        "2026-11-12T16:00:00+07:00[Asia/Ho_Chi_Minh]"
);

LocalDateTime localDateTime = LocalDateTime.parse(
        "2026-11-12T16:00:00"
);
```

`instant`, `offsetDateTime`, and `zonedDateTime` in the example describe the same point in time. `localDateTime` is only the date and time components; it does not say whether that time belongs to UTC+7, UTC, or any timezone region.

## 3. Configuring ObjectMapper's Context Timezone

With Jackson Databind, you can set the context timezone via `ObjectMapper.setTimeZone()`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.TimeZone;

ObjectMapper mapper = new ObjectMapper();
mapper.setTimeZone(TimeZone.getTimeZone("Asia/Ho_Chi_Minh"));
```

This timezone is used as the context for date-time serializers/deserializers that support it. It is particularly important for legacy types such as `Date` and `Calendar`, as well as `java.time` types with offsets/zones when context-adjustment features are enabled.

For applications using the Java Time API, you need the `jackson-datatype-jsr310` module matching the version of other Jackson artifacts and must register `JavaTimeModule`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.util.TimeZone;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.setTimeZone(TimeZone.getTimeZone("Asia/Ho_Chi_Minh"));
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Disabling `WRITE_DATES_AS_TIMESTAMPS` generally causes dates and times to be written as ISO strings instead of timestamps or numeric/array structures. This feature determines the output form; it does not determine whether the original zone is preserved or adjusted to the context timezone.

### 3.1. Mapper Timezone Does Not Affect All Types the Same Way

`setTimeZone()` does not mean hours are automatically added to or subtracted from every date-time value as soon as it is assigned to an object. Its impact depends on the data type and features:

- For `Instant`, the value itself is already an absolute point on the timeline. The Java Time serializer typically writes it in UTC ISO representation; the mapper timezone does not alter that point in time.
- For `Date`, the value is also an absolute point in time. Timezone affects how it is formatted into a string, without changing the milliseconds stored inside `Date`.
- For `LocalDateTime`, there is no offset or zone to adjust. The mapper cannot know which timezone that local time belongs to.
- For `OffsetDateTime` and `ZonedDateTime`, Jackson can adjust the offset/zone to the context timezone when the corresponding features are enabled.

Therefore, when a time shifts after reading or writing, check the Java type and active adjustment features rather than looking only at `setTimeZone()`.

## 4. Context Timezone Adjustment During Deserialization

Jackson provides the feature:

```java
DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE
```

This feature controls adjusting date-time values to the mapper's context timezone during deserialization, for types and deserializers that support this behavior. In Jackson Databind, this feature is typically enabled by default.

For example, suppose a mapper has context timezone `UTC` and receives JSON:

```json
{
  "scheduledAt": "2026-11-12T16:00:00+07:00"
}
```

If `scheduledAt` is `OffsetDateTime` and context adjustment is enabled, Jackson can shift the value to the context's offset—the same point on the timeline, represented in UTC (`2026-11-12T09:00:00Z`). The point on the timeline does not change; the offset and local time representation can change.

If you need to keep the offset present in the JSON, disable the feature:

```java
mapper.disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE);
```

The Java Time deserializer can then preserve `OffsetDateTime`'s original offset instead of normalizing it to the context timezone. For `ZonedDateTime`, preserving the original zone also depends on whether the JSON contains a zone ID and how the serializer/deserializer is configured.

### 4.1. Same Point in Time, Different Representations

The following two values represent the same point in time:

```java
OffsetDateTime a = OffsetDateTime.parse("2026-11-12T16:00:00+07:00");
OffsetDateTime b = OffsetDateTime.parse("2026-11-12T09:00:00Z");

System.out.println(a.toInstant().equals(b.toInstant())); // true
System.out.println(a.equals(b)); // false: offset and local representation differ
```

This is an important distinction when comparing data. If business logic cares only about the point in time, compare `toInstant()`. If the original offset is part of the contract or needs to be displayed exactly as entered by the user, preserve the offset information and do not normalize unintentionally.

## 5. Context Timezone Adjustment During Serialization

On the write side, Jackson 2.13 and later provide the feature:

```java
SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE
```

This feature controls adjusting supported `java.time` values to the mapper's context timezone before writing. Its default is typically enabled. When enabled, an `OffsetDateTime` or `ZonedDateTime` may be represented in the context timezone rather than the offset/zone carried inside the value.

If you want the serializer to retain the offset/zone inside the Java value, disable the feature:

```java
mapper.disable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE);
```

Example with `OffsetDateTime`:

```java
OffsetDateTime appointment = OffsetDateTime.parse(
        "2026-11-12T16:00:00+07:00"
);

mapper.disable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE);
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

String json = mapper.writeValueAsString(appointment);
System.out.println(json);
```

With context adjustment disabled, the output preserves the `+07:00` offset from the value. If adjustment to context timezone `UTC` is enabled, the output may represent the same point in time using `Z`.

`WRITE_DATES_WITH_CONTEXT_TIME_ZONE` is not the same as `WRITE_DATES_AS_TIMESTAMPS`: one controls adjustment to the context timezone; the other controls whether the output format is a timestamp or a date-time string/structure.

## 6. Preserving ZoneId of ZonedDateTime

`ZonedDateTime` can hold a regional zone such as `Asia/Ho_Chi_Minh`, whereas `OffsetDateTime` keeps only the offset at a specific point in time. If you need to preserve the timezone region itself, not just the offset, pay attention to the feature:

```java
SerializationFeature.WRITE_DATES_WITH_ZONE_ID
```

When enabled alongside string date-time output, the Jackson Java Time serializer can write the `ZonedDateTime`'s zone ID inside the ISO representation, for example:

```text
2026-11-12T16:00:00+07:00[Asia/Ho_Chi_Minh]
```

If it writes only:

```text
2026-11-12T16:00:00+07:00
```

the receiver knows the `+07:00` offset, but cannot deduce with certainty that the original zone was `Asia/Ho_Chi_Minh`. Multiple timezone regions can share the same offset at a given time, and their historical/DST rules may differ.

Example configuration aimed at preserving the original zone of `ZonedDateTime`:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

// Do not normalize values to context timezone when reading/writing.
mapper.disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE);
mapper.disable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE);

// Write regional zone ID in ZonedDateTime representation.
mapper.enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID);
```

These features apply to their corresponding Java Time types. Use a Jackson version that supports the stated features and ensure `jackson-databind`, `jackson-core`, and `jackson-datatype-jsr310` are aligned on compatible versions.

### 6.1. Zone ID Matters for Future Rules

Suppose an appointment is saved at 09:00 in `Europe/Paris`. If only the current offset is saved, the application lacks enough information to apply Paris rules if timezone laws change in the future. If business logic needs to preserve the intent "09:00 Paris time", store `LocalDateTime` together with `ZoneId` or use `ZonedDateTime` and preserve the zone ID.

Conversely, if you only need to record an event that already happened at an absolute point in time, `Instant` is usually the simpler and more stable model. You can convert `Instant` to the viewer's timezone when displaying it.

## 7. LocalDateTime Does Not Carry a Timezone on Its Own

A common design mistake is assuming that configuring a mapper timezone turns `LocalDateTime` into a time in that timezone. This is false because `LocalDateTime` contains no offset or zone information.

Example:

```java
LocalDateTime local = LocalDateTime.parse("2026-11-12T16:00:00");
```

This value means only November 12, 2026 at 16:00 on an unspecified local clock. To interpret it as 16:00 in Ho Chi Minh City, attach a zone explicitly:

```java
ZonedDateTime hoChiMinhTime = local.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh")
);
```

To obtain the absolute point in time:

```java
Instant instant = hoChiMinhTime.toInstant();
```

Do not use `LocalDateTime` for an event that requires an exact global timestamp unless the application stores the zone/offset alongside it elsewhere. For birth dates, holidays, or calendar payment dates, `LocalDate` may fit better because such data does not necessarily require a UTC point in time.

## 8. Distinguishing Mapper Timezone from `@JsonFormat`

`ObjectMapper` sets policy at the mapper level. `@JsonFormat` can declare formats and certain attributes like timezone at the property level:

```java
public class EventDto {
    @JsonFormat(
            shape = JsonFormat.Shape.STRING,
            pattern = "yyyy-MM-dd'T'HH:mm:ssXXX",
            timezone = "Asia/Ho_Chi_Minh"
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

For `Date`, timezone in the annotation can control how the value is parsed/formatted for that property, depending on the serializer/deserializer used. It does not change `Date`'s nature as an epoch point in time.

Do not assume `timezone` in `@JsonFormat` can attach a zone to every `java.time` type. `LocalDateTime` still contains no timezone; an annotation cannot turn a local value into a fully specified absolute point in time if the JSON provides no offset/zone and the contract defines no interpretation rule.

Use property-level annotations when a specific field has a well-defined distinct format. If every date-time in an integration shares the same policy, a dedicated mapper configuration is usually easier to manage. Avoid letting `@JsonFormat`, mapper timezone, and context adjustment features create overlapping rules that are hard to predict.

## 9. Example of Two Different Mapper Policies

A system may need two policies:

1. **Normalize to UTC:** suitable when the exchange contract cares only about absolute points in time.
2. **Preserve the value's offset/zone:** suitable when the original offset or timezone region is part of the business data.

### 9.1. Mapper Normalizing to UTC

```java
ObjectMapper utcMapper = new ObjectMapper();
utcMapper.registerModule(new JavaTimeModule());
utcMapper.setTimeZone(TimeZone.getTimeZone("UTC"));
utcMapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

// Adjust date-time types with offset/zone to context timezone.
utcMapper.enable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE);
utcMapper.enable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE);
```

For `OffsetDateTime` or `ZonedDateTime` where the deserializer/serializer supports context adjustment, values can be normalized to UTC when reading/writing. For `Instant`, the point in time remains a point on the timeline; when written in ISO form, the representation normally uses `Z`.

### 9.2. Mapper Preserving Information in the Value

```java
ObjectMapper preserveMapper = new ObjectMapper();
preserveMapper.registerModule(new JavaTimeModule());
preserveMapper.setTimeZone(TimeZone.getTimeZone("UTC"));
preserveMapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

preserveMapper.disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE);
preserveMapper.disable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE);
preserveMapper.enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID);
```

Here, the context timezone is still set for types that need it, but Java Time context-adjustment features are disabled. `OffsetDateTime` can keep its original offset; `ZonedDateTime` can keep its zone ID when JSON contains the zone ID and the serializer writes it.

Two mappers with different contracts should be named and injected according to purpose. Do not mutate the timezone or features of a shared mapper while other requests are being processed.

## 10. Common Mistakes When Configuring Timezones

### 10.1. Thinking `setTimeZone()` Modifies Java Values

`setTimeZone()` configures the mapper's context. It does not directly modify objects already in memory. Conversion occurs inside serializers/deserializers depending on the type and corresponding features.

### 10.2. Confusing Offset with ZoneId

`+07:00` is not equivalent to the region name `Asia/Ho_Chi_Minh`. An offset contains no historical or DST rules. If you need to keep the timezone region, use `ZonedDateTime` and configure zone ID serialization appropriately.

### 10.3. Using LocalDateTime for Global Points in Time

`LocalDateTime` does not uniquely identify a point in time without a zone/offset. When transferred across systems in multiple regions, the data can be interpreted differently.

### 10.4. Disabling Only `WRITE_DATES_AS_TIMESTAMPS` and Assuming the Zone Is Preserved

This feature changes only the output form. To preserve the original offset/zone, you must also check `WRITE_DATES_WITH_CONTEXT_TIME_ZONE`, `ADJUST_DATES_TO_CONTEXT_TIME_ZONE`, and `WRITE_DATES_WITH_ZONE_ID`.

### 10.5. Misaligned Jackson Versions

Java Time features and behaviors can differ across versions. Manage `jackson-core`, `jackson-databind`, and `jackson-datatype-jsr310` under the same version/BOM. Do not copy configuration from newer documentation into a project running an older version without checking the API.

## 11. Round-Trip Testing to Understand Timezone Policy

When configuring dates and times, inspect both the JSON and the deserialized value. Example with `ZonedDateTime`:

```java
ZonedDateTime original = ZonedDateTime.of(
        2026, 11, 12,
        16, 0, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh")
);

String json = preserveMapper.writeValueAsString(original);
ZonedDateTime restored = preserveMapper.readValue(
        json,
        ZonedDateTime.class
);

System.out.println(json);
System.out.println(original.getZone());
System.out.println(restored.getZone());
System.out.println(original.toInstant().equals(restored.toInstant()));
```

With a zone-preserving mapper, the goal is to verify two things:

- Is the absolute point in time still identical (`toInstant()`)?
- Is the zone ID or offset preserved per contract (`getZone()` or `getOffset()`)?

If the application cares only about the absolute point in time, checking `Instant` may suffice. If it needs to reproduce local time by region, you must check the zone ID. Comparing only JSON strings is sometimes insufficient because two different strings can still represent the same point in time.

## 12. Choosing Model and Configuration by Requirement

| Data Requirement | Java Type to Consider | Jackson Policy |
|---|---|---|
| Record when an event occurred | `Instant` | UTC ISO string or agreed timestamp convention. |
| Birth date or calendar date | `LocalDate` | Date string, with no timezone attached. |
| Local time not yet tied to a region | `LocalDateTime` | Do not add a timezone automatically; define zone in business layer if needed. |
| Point in time with client-sent offset | `OffsetDateTime` | Disable adjustment if original offset must be preserved. |
| Appointment in a specific timezone region | `ZonedDateTime` | Preserve zone ID, disable context adjustment, and enable writing zone ID when appropriate. |
| Legacy `Date`/`Calendar` data | `Date` or `Calendar` | Configure context timezone and format explicitly. |
| All integrations must normalize to UTC | `Instant` or normalized offset/zoned type | Set UTC context and enable corresponding adjustment features. |

The mapper's timezone is a context policy; the offset or zone inside a Java value is concrete data. `Instant` represents an absolute point in time, `OffsetDateTime` preserves a UTC offset, `ZonedDateTime` preserves a timezone region, and `LocalDateTime` carries none of these. When configuring Jackson, explicitly decide whether to normalize all representations to one timezone or preserve the original information in the value. Properly combining `setTimeZone()`, `ADJUST_DATES_TO_CONTEXT_TIME_ZONE`, `WRITE_DATES_WITH_CONTEXT_TIME_ZONE`, `WRITE_DATES_WITH_ZONE_ID`, and the right Java type keeps date-time data consistent when exchanged between systems.
