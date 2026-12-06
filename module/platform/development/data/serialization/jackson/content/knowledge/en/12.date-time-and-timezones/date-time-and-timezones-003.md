# Representing Instant, OffsetDateTime, and ZonedDateTime by Contract

When a Java application exchanges dates and times over JSON, the first priority is determining whether the data describes **a point on the timeline**, **a point in time with a UTC offset**, or **a point in time tied to a regional timezone with historical and daylight saving rules**. Java's three types `Instant`, `OffsetDateTime`, and `ZonedDateTime` represent different meanings. Choosing the wrong type or letting Jackson apply a context timezone unintentionally can preserve the digits after reading/writing JSON while losing the original temporal meaning.

In Jackson Databind, the `jackson-datatype-jsr310` module provides serializers and deserializers for `java.time` types. The JSON contract should clearly specify the format, precision, timezone, and whether the regional timezone name must be preserved. For APIs exchanging data between systems, ISO-8601 strings are usually easier to understand and less ambiguous than numeric timestamps.

## 1. Three Temporal Concepts to Distinguish

### 1.1. Instant: A Single Point on the Timeline

`Instant` represents an absolute point in time along the UTC timeline. It does not store the sender's regional timezone or original offset. You can think of `Instant` as seconds and nanoseconds from the epoch `1970-01-01T00:00:00Z`.

Example:

```java
Instant occurredAt = Instant.parse("2026-11-12T09:30:00Z");
```

An ISO-8601 string with the `Z` suffix indicates that the point in time is represented in UTC. The same `Instant` can be displayed in different timezones without changing the actual instant:

```java
Instant instant = Instant.parse("2026-11-12T09:30:00Z");

ZonedDateTime inVietnam = instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
ZonedDateTime inParis = instant.atZone(ZoneId.of("Europe/Paris"));
```

The two `ZonedDateTime` values have different local times, yet they refer to the same `Instant`.

`Instant` is well suited for when an event occurred or needs global comparison: order creation time, message arrival time, log timestamp, payment time, or job completion time.

### 1.2. OffsetDateTime: Local Date-Time with a UTC Offset

`OffsetDateTime` consists of a date, time, nanoseconds, and a fixed `ZoneOffset`, such as `+07:00` or `-05:00`. An offset allows determining an `Instant`, but it does not contain a regional timezone name like `Asia/Ho_Chi_Minh` or `Europe/Paris`.

```java
OffsetDateTime receivedAt = OffsetDateTime.parse(
        "2026-11-12T16:30:00+07:00"
);

Instant sameInstant = receivedAt.toInstant();
```

`2026-11-12T16:30:00+07:00` and `2026-11-12T09:30:00Z` are two ways of representing the same instant. However, `OffsetDateTime` also keeps the `+07:00` offset supplied by the sender, whereas `Instant` keeps only the UTC instant.

An offset does not carry a region's historical or daylight saving rules. `+01:00` does not tell you whether it is Paris, London, or another region that once had the same offset. Therefore, `OffsetDateTime` fits when the contract needs to preserve the offset in the payload without needing the regional timezone name.

### 1.3. ZonedDateTime: Date-Time, Offset, and Regional Timezone

`ZonedDateTime` combines a local date-time, the applicable offset, and a `ZoneId`. A `ZoneId` can be an IANA region name such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, `America/New_York`, or a fixed offset.

```java
ZonedDateTime appointment = ZonedDateTime.of(
        2026, 11, 12,
        16, 30, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh")
);
```

A representation including the region name typically takes the form:

```text
2026-11-12T16:30:00+07:00[Asia/Ho_Chi_Minh]
```

This value carries more information than `OffsetDateTime`: in addition to the `+07:00` offset, it specifies the timezone rules of `Asia/Ho_Chi_Minh`. Those rules can change over time due to legal decisions by a country or region.

`ZonedDateTime` is suitable for appointments, opening hours, recurring schedules, or events whose meaning depends on a location's timezone. For example, "meeting at 09:00 in Paris" needs to keep `Europe/Paris`; keeping only `+01:00` will not be enough to handle daylight saving rule changes properly.

## 2. Comparing Meaning and Retained Data

| Type | Retained Components | Determines an Instant? | Preserves IANA Zone Name? |
|---|---|---:|---:|
| `Instant` | Point on the UTC timeline | Yes | No |
| `OffsetDateTime` | Local date-time + fixed offset | Yes | No |
| `ZonedDateTime` | Local date-time + applicable offset + ZoneId | Yes | Yes, if ZoneId is a named region |

A quick way to choose:

- Use `Instant` when you only need to know **when** an event occurred globally.
- Use `OffsetDateTime` when the contract needs to preserve **the local time and offset sent by the source**.
- Use `ZonedDateTime` when business logic needs to preserve **the regional timezone and its rules**.

Do not pick `ZonedDateTime` merely because its name contains the word "zone". If the system only needs to record an event timestamp, `Instant` is usually simpler and carries less unnecessary state.

## 3. Configuring Jackson to Handle java.time

The examples below use Jackson 2.x with the Java Time module. The project needs the `jackson-datatype-jsr310` dependency compatible with the Jackson Databind artifacts in use.

Maven example:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
```

If the project uses the Jackson BOM or a framework BOM, let the BOM manage the module version instead of pinning a separate out-of-sync version.

### 3.1. Registering JavaTimeModule

You can configure `ObjectMapper` explicitly:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
        .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
        .build();
```

The options above mean:

- `JavaTimeModule` registers serializers/deserializers for supported `java.time` types.
- `WRITE_DATES_AS_TIMESTAMPS` is disabled so dates and times are written as strings instead of numeric timestamps or array forms for certain types.
- `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` is disabled so deserialization does not automatically adjust values to the mapper's context timezone, preserving the offset or zone from the input when the target type supports that information.
- `WRITE_DATES_WITH_ZONE_ID` is enabled so `ZonedDateTime` can also write the ZoneId in the form `[Europe/Paris]`, instead of writing only the offset.

In Jackson versions that have `SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE`, if the goal is to preserve the timezone contained inside a `ZonedDateTime` value, you can disable this feature so the context timezone does not overwrite the value's timezone:

```java
mapper.disable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE);
```

Verify whether the feature exists in your project's Jackson version before using it. Most importantly, explicitly choose the mapper's timezone policy and inspect the actual JSON output; never let the host machine's default timezone dictate the API contract.

### 3.2. Why Disable WRITE_DATES_AS_TIMESTAMPS?

If `WRITE_DATES_AS_TIMESTAMPS` is enabled, Jackson may write temporal types as numbers or array structures depending on the type and precision configuration. For `Instant`, a numeric timestamp may be represented in seconds with a fractional part or in milliseconds; the meaning depends on the nanosecond configuration. For local date/time types, some serializers may write component arrays.

Example of readable ISO strings:

```json
{
  "occurredAt": "2026-11-12T09:30:00Z",
  "receivedAt": "2026-11-12T16:30:00+07:00",
  "scheduledAt": "2026-11-12T16:30:00+07:00[Asia/Ho_Chi_Minh]"
}
```

Strings directly show the UTC marker, offset, or zone ID. Numeric timestamps are shorter, but consumers must know whether the unit is seconds or milliseconds and understand fractional rules. For public API contracts, ISO-8601 is usually easier to exchange.

## 4. Representing All Three Types in the Same DTO

Suppose an event needs to store when it occurred, when it was received from a partner system, and a scheduled appointment time at a location:

```java
public record EventTimes(
        Instant occurredAt,
        OffsetDateTime receivedAt,
        ZonedDateTime scheduledAt
) {
}
```

Creating sample data:

```java
EventTimes event = new EventTimes(
        Instant.parse("2026-11-12T09:30:00Z"),
        OffsetDateTime.parse("2026-11-12T16:30:05+07:00"),
        ZonedDateTime.of(
                2026, 11, 13,
                9, 0, 0, 0,
                ZoneId.of("Asia/Ho_Chi_Minh")
        )
);

String json = mapper.writeValueAsString(event);
```

With the string and zone ID configuration above, the JSON can be represented as follows:

```json
{
  "occurredAt": "2026-11-12T09:30:00Z",
  "receivedAt": "2026-11-12T16:30:05+07:00",
  "scheduledAt": "2026-11-13T09:00:00+07:00[Asia/Ho_Chi_Minh]"
}
```

Deserializing back into the exact DTO:

```java
EventTimes restored = mapper.readValue(json, EventTimes.class);
```

When preserving the zone ID and not adjusting to context timezone, `scheduledAt` can recover the regional timezone as well. If the JSON only contained `2026-11-13T09:00:00+07:00`, the consumer could still determine the instant but would not know the original region name.

## 5. Why Can OffsetDateTime and ZonedDateTime Change During Deserialization?

Jackson has the feature `DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE`. When enabled, some date/time types with a timezone may be adjusted to the timezone in the mapper/deserialization context. This can cause the received offset or zone to differ from the original JSON string, even though the absolute instant remains equivalent.

JSON example:

```json
{
  "time": "2026-11-12T16:30:00+07:00"
}
```

If the mapper uses UTC as its context timezone and adjustment is enabled, the deserialized value may be normalized to UTC. The application might then see `09:30Z` instead of `16:30+07:00`.

These two values represent the same instant, yet they are not equal under all comparisons:

```java
OffsetDateTime original = OffsetDateTime.parse(
        "2026-11-12T16:30:00+07:00"
);
OffsetDateTime utc = original.withOffsetSameInstant(ZoneOffset.UTC);

boolean sameMoment = original.isEqual(utc); // true
boolean sameRepresentation = original.equals(utc); // false
```

If the contract requires preserving the source offset, disable `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` and test the round-trip. If the contract requires normalizing to UTC, you can keep the normalization policy, but you should model the field as `Instant` or convert explicitly at the boundary so the intent is clear.

## 6. OffsetDateTime and ZonedDateTime Are Not Interchangeable

An offset is an arithmetic difference from UTC at one point in time, such as `+02:00`. A regional ZoneId such as `Europe/Paris` is a set of rules over time. A region's offset can change between winter and summer.

For example, Paris can use offset `+01:00` in winter and `+02:00` in summer. If you store only:

```text
2026-07-15T09:00:00+02:00
```

the application knows the local time and the offset at that time. It does not know whether the user chose `Europe/Paris`, `Europe/Berlin`, or another region with the same offset.

If business logic needs to know the specific region, keep `ZonedDateTime` or store a separate `ZoneId`. For instance, a contract can separate them:

```json
{
  "localDateTime": "2026-07-15T09:00:00",
  "zoneId": "Europe/Paris"
}
```

The consumer can combine the local date-time and zone ID to apply the region's rules. This separation is sometimes easier to consume for systems that do not support Java's bracketed zone ID syntax.

## 7. Daylight Saving Time and Non-Existent or Repeated Times

Regions with daylight saving time (DST) create two important situations when transitioning between winter time and summer time:

- **Gap:** the clock jumps forward, creating a local time interval that does not exist.
- **Overlap:** the clock falls back, causing a local time interval to occur twice with two different offsets.

For example, in `Europe/Paris`, a local time inside an overlap interval can correspond to two different instants. `ZonedDateTime` keeps the chosen offset alongside the zone ID, so it distinguishes those two occurrences.

Java has default rules when creating a `ZonedDateTime` from a local date-time and zone:

```java
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);
ZoneId paris = ZoneId.of("Europe/Paris");

ZonedDateTime defaultChoice = ZonedDateTime.of(local, paris);
ZonedDateTime laterChoice = defaultChoice.withLaterOffsetAtOverlap();
```

October 25, 2026 is the day Paris transitions off summer time; `02:30` occurs twice. Java defaults to choosing the earlier offset per `ZonedDateTime` rules; `withLaterOffsetAtOverlap()` selects the later occurrence. If the application needs a specific choice, represent and test that choice instead of letting users mistakenly assume a local date-time always identifies a unique instant.

For times falling into a gap, Java usually shifts the local time forward by the length of the gap to produce a valid point in time. If business logic does not allow automatically adjusting an appointment time, check `ZoneRules.getValidOffsets(localDateTime)` before creating the value:

```java
List<ZoneOffset> validOffsets = paris.getRules().getValidOffsets(local);

if (validOffsets.isEmpty()) {
    // Local date-time is in a DST gap: the local time does not exist.
} else if (validOffsets.size() > 1) {
    // Local date-time is in an overlap: a specific offset must be chosen.
} else {
    // Exactly one valid offset exists.
}
```

For appointments or recurring schedules, handling gaps/overlaps is part of business logic and should be documented in the contract.

## 8. Converting Between Instant, OffsetDateTime, and ZonedDateTime

Java provides conversion methods that preserve or change the right temporal components. Choose the method according to intent:

### 8.1. From Instant to a Regional Timezone

```java
Instant instant = Instant.parse("2026-11-12T09:30:00Z");
ZonedDateTime zoned = instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
```

`atZone(...)` keeps the instant unchanged and recalculates the local time/offset according to the ZoneId.

### 8.2. From OffsetDateTime to Instant

```java
OffsetDateTime received = OffsetDateTime.parse(
        "2026-11-12T16:30:00+07:00"
);
Instant instant = received.toInstant();
```

This conversion preserves the absolute point in time, but `Instant` does not retain the original offset.

### 8.3. From ZonedDateTime to OffsetDateTime

```java
ZonedDateTime zoned = ZonedDateTime.now(ZoneId.of("Europe/Paris"));
OffsetDateTime offsetDateTime = zoned.toOffsetDateTime();
```

The result preserves the local date-time and offset at that instant, but drops the region name and regional rules.

### 8.4. Changing Zone While Keeping the Same Instant

```java
ZonedDateTime paris = ZonedDateTime.now(ZoneId.of("Europe/Paris"));
ZonedDateTime tokyo = paris.withZoneSameInstant(ZoneId.of("Asia/Tokyo"));
```

`withZoneSameInstant(...)` preserves the absolute point in time and recalculates the local time in the new zone.

### 8.5. Changing Zone While Trying to Keep Local Time

```java
ZonedDateTime newLocalZone = paris.withZoneSameLocal(
        ZoneId.of("Asia/Tokyo")
);
```

`withZoneSameLocal(...)` attempts to preserve the local time components, so the instant may change. If the local time is invalid in the new zone due to a DST gap or overlap, Java applies `ZonedDateTime`'s resolution rules.

The two methods `withZoneSameInstant` and `withZoneSameLocal` serve different goals. When switching timezones to display an event that already occurred, `withZoneSameInstant` is normally used. When moving a local schedule to another region with the intent of keeping the wall-clock time, consider `withZoneSameLocal` along with DST rules.

## 9. Which Form Should the JSON Contract Choose?

No single temporal type fits every field. The contract should reflect the business meaning of the data.

| Field Meaning | Recommended Java Type | Typical JSON Form |
|---|---|---|
| Time an event occurred | `Instant` | `"2026-11-12T09:30:00Z"` |
| Time received with offset from source | `OffsetDateTime` | `"2026-11-12T16:30:00+07:00"` |
| Appointment in a specific region | `ZonedDateTime` | `"2026-11-12T16:30:00+07:00[Asia/Ho_Chi_Minh]"` |
| Consumer system does not support bracketed zone IDs | `Instant` and separate `zoneId` field, or local date-time + zone ID | JSON object separating components |

An API can use `Instant` for `createdAt` and `updatedAt`, while using `ZonedDateTime` for an appointment that must preserve the location's timezone. Do not convert every field to the same type merely to simplify serializer configuration.

### 9.1. Using Instant for Audit Timestamps

```java
public record AuditEvent(
        String action,
        Instant occurredAt
) {
}
```

The `occurredAt` value does not depend on where the user views the event. On display, the UI layer converts the instant to the user's ZoneId.

### 9.2. Using ZonedDateTime for Location-Based Appointments

```java
public record Appointment(
        String title,
        ZonedDateTime startsAt
) {
}
```

If an appointment is defined as "09:00 Paris time", keep `Europe/Paris` so the region's rules apply correctly when calculating or displaying in the future. Keeping only the offset from the day the schedule was created may be insufficient if DST rules change before the appointment date.

### 9.3. Using OffsetDateTime When Source Offset Is Part of the Data

```java
public record PartnerMessage(
        String messageId,
        OffsetDateTime partnerTimestamp
) {
}
```

If you need to audit the offset sent by a partner, `OffsetDateTime` expresses this clearly. If you need both a normalized instant and the ZoneId declared by the partner, store them as separate fields instead of trying to infer ZoneId from the offset.

## 10. Using @JsonFormat When a Custom Format Is Needed

By default, Java Time module serializers use the ISO format appropriate for each type. If the contract requires a custom pattern, you can use `@JsonFormat` on the property or configure the corresponding writer/reader.

Example specifying a property be represented as a string:

```java
public record EventPayload(
        @JsonFormat(shape = JsonFormat.Shape.STRING)
        Instant occurredAt
) {
}
```

With `OffsetDateTime`, a pattern can include an offset:

```java
public class PartnerPayload {
    @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ssXXX")
    private OffsetDateTime sentAt;
}
```

`XXX` represents the offset in a form such as `+07:00` or `Z`. If a pattern omits the offset, consumers may be unable to determine a unique instant. With `ZonedDateTime`, the pattern must include zone ID information if the contract intends to preserve the region name, such as `DateTimeFormatter`'s `VV` symbol.

Do not use a local-only pattern like `yyyy-MM-dd HH:mm:ss` for data that must identify an instant, unless the contract provides the timezone in another field. The string `2026-11-12 16:30:00` does not tell which region's time it is.

`@JsonFormat(timezone = "UTC")` can alter how values are interpreted or represented in the specified timezone. Use it only when the contract truly requires UTC normalization; do not add this annotation mechanically to every property.

## 11. Numeric Timestamps, Seconds, and Milliseconds

Numeric timestamps are usually measured from the Unix epoch, but there are two common units:

- Epoch seconds: number of seconds since `1970-01-01T00:00:00Z`.
- Epoch milliseconds: number of milliseconds from the same epoch.

For example, the same point in time can be represented as seconds or as a millisecond number a thousand times larger. If a contract merely states `timestamp: 1794475800` without defining the unit, consumers can misinterpret the time.

Jackson has `SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` and `DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS` to affect how numeric timestamps are interpreted in the corresponding cases. To avoid ambiguity, prefer ISO-8601 strings or name/document the unit explicitly, such as `epochMillis`.

If epoch milliseconds must be used:

```java
long epochMillis = instant.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);
```

Note that `toEpochMilli()` preserves precision only down to milliseconds; nanoseconds smaller than a millisecond are discarded. If the system needs nanosecond precision, use an ISO string with fractional seconds or a timestamp contract with a clearly defined unit and precision.

## 12. Testing Round-Trips and Equality Semantics

Date-time tests should verify the meaning to be preserved, not just inspect JSON strings visually.

```java
EventTimes original = new EventTimes(
        Instant.parse("2026-11-12T09:30:00Z"),
        OffsetDateTime.parse("2026-11-12T16:30:05+07:00"),
        ZonedDateTime.of(
                2026, 11, 13,
                9, 0, 0, 0,
                ZoneId.of("Asia/Ho_Chi_Minh")
        )
);

String json = mapper.writeValueAsString(original);
EventTimes restored = mapper.readValue(json, EventTimes.class);

assertEquals(original.occurredAt(), restored.occurredAt());
assertEquals(original.receivedAt(), restored.receivedAt());
assertEquals(original.scheduledAt(), restored.scheduledAt());
```

Java Time comparison methods have different semantics:

- `Instant.equals(...)` compares points on the timeline.
- `OffsetDateTime.equals(...)` compares local date-time and offset; use `isEqual(...)` when you only need to know if two values share the same instant.
- `ZonedDateTime.equals(...)` compares local date-time, offset, and zone; use `isEqual(...)` when you only need to compare instants.

Example:

```java
OffsetDateTime plusSeven = OffsetDateTime.parse(
        "2026-11-12T16:30:00+07:00"
);
OffsetDateTime utc = OffsetDateTime.parse(
        "2026-11-12T09:30:00Z"
);

assertTrue(plusSeven.isEqual(utc));
assertFalse(plusSeven.equals(utc));
```

If the contract requires preserving the original offset/zone, check the representation as well. If the contract only needs to preserve the absolute instant, check `isEqual` or convert to `Instant` before comparing.

Include dedicated tests for:

- `Instant` with and without nanoseconds.
- `OffsetDateTime` with positive, negative, and UTC offsets.
- `ZonedDateTime` with a regional ZoneId and output containing a bracketed zone ID.
- Deserialization when the mapper's context timezone differs from the payload's timezone.
- DST gaps and overlaps if business logic uses regions with daylight saving time.
- Numeric timestamps if the contract mandates seconds or milliseconds.

## 13. Common Design Mistakes

### 13.1. Using LocalDateTime for an Event Requiring an Instant

`LocalDateTime` contains no offset or zone. `2026-11-12T09:30:00` cannot resolve to an instant without an additional timezone. For log, payment, or message timestamps, `Instant` is usually more appropriate.

### 13.2. Assuming an Offset Is a Timezone

`+07:00` is not equivalent to `Asia/Ho_Chi_Minh`. An offset is a difference at one instant; a ZoneId is a regional rule set over time. If future or historical rules are needed, keep the ZoneId.

### 13.3. Writing ZonedDateTime While Losing ZoneId

If the serializer only writes `2026-11-12T16:30:00+07:00`, the consumer can only recover the offset. Enable `WRITE_DATES_WITH_ZONE_ID` or separate ZoneId into its own field when the contract needs to keep the region name.

### 13.4. Letting Context Timezone Alter Values Automatically

`ADJUST_DATES_TO_CONTEXT_TIME_ZONE` can make the offset/zone after deserialization differ from the original data. Explicitly choose whether to normalize or preserve the representation, and configure the mapper accordingly.

### 13.5. Storing a Future Appointment as an Instant and Losing Local Meaning

If a user schedules "09:00 Paris time", storing an instant calculated from the current offset may fail to preserve the calendar intent if regional rules change. Keep the ZoneId and DST resolution policy for future appointments.

### 13.6. Using Numeric Timestamps Without Specifying the Unit

Seconds, milliseconds, and nanoseconds cannot be safely inferred from a raw number. Specify the unit or use ISO-8601 strings.

## 14. Date-Time Contract Design Workflow

When adding a date-time field to a DTO, decide in order:

1. Determine whether the field describes an instant that occurred or a local time tied to a location.
2. If only an instant is needed, choose `Instant` and normalize JSON to UTC with the `Z` suffix.
3. If the source offset must be preserved, choose `OffsetDateTime` and keep the offset in the JSON string.
4. If regional rules must be preserved, choose `ZonedDateTime` and ensure JSON keeps the ZoneId or passes ZoneId in a separate field.
5. Choose ISO strings or numeric timestamps; if numeric, clearly document the unit and precision.
6. Configure `JavaTimeModule`, timestamp features, and timezone adjustment before the mapper is used.
7. Test round-trips, differing context timezones, and DST if relevant to business logic.

For shared mappers, configure modules and features once during initialization. Do not toggle timezone or timestamp features on a mapper per request; if two flows need different contracts, create dedicated preconfigured readers/writers or mappers.

## 15. Takeaways

`Instant` stores an absolute point in time; `OffsetDateTime` stores a date-time with a fixed offset; `ZonedDateTime` stores a date-time with the applicable offset and ZoneId. These three types are not interchangeable because they retain different amounts of information and business semantics.

With Jackson 2.x, register `JavaTimeModule`, generally disable `WRITE_DATES_AS_TIMESTAMPS` to use ISO strings, consider `WRITE_DATES_WITH_ZONE_ID` to keep region names for `ZonedDateTime`, and control `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` to prevent unintended offset/zone changes. A sound contract must state whether a field represents an instant, offset, or regional timezone; must define units if numeric timestamps are used; and must include tests for round-trips and relevant DST cases.
