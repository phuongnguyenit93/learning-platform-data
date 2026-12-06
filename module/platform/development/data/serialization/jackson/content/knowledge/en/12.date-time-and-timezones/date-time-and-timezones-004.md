# Choosing Date-Time Strings or Numeric Timestamps

## 1. Two Ways to Represent a Point in Time in JSON

When serializing dates and times with Jackson, applications typically must choose between two JSON forms:

- **Date-time string:** usually ISO-8601, for example `"2025-03-08T10:15:30Z"` or `"2025-03-08T17:15:30+07:00"`.
- **Numeric timestamp:** a number representing time according to an API convention, such as seconds or milliseconds since the Unix epoch.

Both forms can represent time, but they carry different information and requirements. Strings can express offsets, the UTC marker, and sometimes regional timezones. Numeric timestamps are compact and convenient for arithmetic, but sender and receiver must agree on units, precision, and how the value is interpreted.

JSON does not define a dedicated date-time type. In JSON syntax, a string date-time is just a string and a timestamp is just a number. Whether that number represents seconds, milliseconds, or nanoseconds is a convention of the application or API contract. Therefore, you should never look at a number alone and guess its unit.

## 2. Choose the Java Type Before Choosing the JSON Format

Not all Java date-time types carry the same meaning. Jackson can write them as strings or numbers, but the Java type determines what temporal information exists in the data.

| Java Type | Meaning | String Form Example |
|---|---|---|
| `Instant` | An absolute point on the timeline, normalized to UTC | `2025-03-08T10:15:30Z` |
| `OffsetDateTime` | Local date and time with a specific UTC offset | `2025-03-08T17:15:30+07:00` |
| `ZonedDateTime` | Date and time tied to a regional timezone and its rules | `2025-03-08T17:15:30+07:00[Asia/Ho_Chi_Minh]` |
| `LocalDateTime` | Date and time on a local clock, with no offset or timezone | `2025-03-08T17:15:30` |
| `LocalDate` | Calendar date, with no time or timezone | `2025-03-08` |
| `LocalTime` | Time of day, with no date or timezone | `17:15:30` |

An epoch-based timestamp represents an absolute point in time. Therefore, it maps naturally to `Instant`. Converting a `LocalDateTime` to a number by arbitrarily attaching a timezone adds a rule that was not in the original value. Without knowing the timezone, a unique instant cannot be determined from `LocalDateTime`.

Similarly, when converting `ZonedDateTime` to an epoch number, the number retains only the point on the timeline; region name information such as `Asia/Ho_Chi_Minh` is no longer present in that number. If business logic needs to keep the timezone region to apply future calendar rules, pass the zone ID separately or use an appropriate string format.

## 3. Configuring Jackson Java Time

The `java.time` types are supported by the `jackson-datatype-jsr310` module. This module must be on the classpath and registered with the mapper. Do not confuse Jackson's ability to recognize records or POJOs with automatic support for all temporal types.

Maven example using the Jackson BOM to align versions:

```xml
<properties>
    <jackson.version>2.17.2</jackson.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

`2.17.2` is an illustrative pinned version so the example has a deterministic environment, not a claim that it is the latest version. In a real project, use the version chosen by the project and keep Jackson artifacts aligned via a BOM.

Explicit module registration:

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

In the configuration above, `JavaTimeModule` provides serializers/deserializers for Java Time types. `WRITE_DATES_AS_TIMESTAMPS` is disabled to choose the string form for temporal types where the module supports string formatting.

If `WRITE_DATES_AS_TIMESTAMPS` is enabled, the representation depends on the Java type. Point-in-time types like `Instant` are usually written as numbers; local types like `LocalDate`, `LocalTime`, and `LocalDateTime` do not identify an epoch instant on their own and are usually written as arrays of date-time components when timestamp mode is enabled.

## 4. Writing Dates and Times as ISO-8601 Strings

ISO-8601 strings are typically readable, easy to inspect in logs, and capable of carrying UTC or offset information. For `Instant`, the typical string ends with `Z` to denote UTC.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class DateStringExample {
    public record Event(
            String name,
            Instant occurredAt,
            OffsetDateTime receivedAt,
            ZonedDateTime scheduledAt
    ) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .build();

        Event event = new Event(
                "payment-created",
                Instant.parse("2025-03-08T10:15:30Z"),
                OffsetDateTime.parse("2025-03-08T17:15:30+07:00"),
                ZonedDateTime.of(
                        2025, 3, 8, 17, 15, 30, 0,
                        ZoneId.of("Asia/Ho_Chi_Minh")
                )
        );

        String json = mapper.writerWithDefaultPrettyPrinter()
                .writeValueAsString(event);
        System.out.println(json);
    }
}
```

With the corresponding Java Time types, the output takes the form of date-time strings. `Instant` is represented in UTC; `OffsetDateTime` carries the offset; `ZonedDateTime` may also represent the zone ID depending on the formatter and serializer used. Verify the exact format of the type in use with a real test against your project's Jackson version.

Strings are usually a good choice for public APIs because they are human-readable and offset information is immediately visible. They also avoid ambiguity between epoch seconds and epoch milliseconds. However, the receiver still needs to parse into the agreed type and format.

## 5. Writing Dates and Times as Numeric Timestamps

To write temporal types in numeric form, enable `SerializationFeature.WRITE_DATES_AS_TIMESTAMPS`:

```java
ObjectMapper numericMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

Instant instant = Instant.parse("2025-03-08T10:15:30Z");
String json = numericMapper.writeValueAsString(instant);
System.out.println(json);
```

When using JavaTimeModule, timestamps for instant-based types are measured from the Unix epoch (`1970-01-01T00:00:00Z`). You also need to specify how precision is represented via `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`:

| Setting | Typical Numeric Form for `Instant` |
|---|---|
| `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` enabled | Seconds since epoch, potentially with a decimal fraction representing nanoseconds |
| `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` disabled | Integer milliseconds since epoch |

Example configuring timestamps in seconds with nanosecond precision:

```java
ObjectMapper secondsMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .enable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();
```

Example configuring timestamps in milliseconds:

```java
ObjectMapper millisMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();
```

Do not simply enable `WRITE_DATES_AS_TIMESTAMPS` and assume every number is milliseconds. The numeric unit also depends on the nanosecond feature and the Java type being serialized.

### Local Date/Time When Timestamps Are Enabled

`LocalDate`, `LocalTime`, and `LocalDateTime` do not represent an absolute instant. When `WRITE_DATES_AS_TIMESTAMPS` is enabled, JavaTimeModule typically writes them as component arrays, for example:

```json
[2025, 3, 8]
```

for a `LocalDate`, or similarly:

```json
[2025, 3, 8, 17, 15, 30]
```

for a `LocalDateTime` without nanoseconds. Thus, "enabling timestamps" does not mean every date-time type becomes an epoch number. If the API requires an epoch number, use a type that represents an absolute point in time like `Instant`, or convert explicitly using an agreed zone.

## 6. Reading Timestamps: Agreeing on Seconds or Milliseconds

The deserialization side also needs a unit convention. `DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS` controls how Jackson interprets integer timestamps for Java Time types:

- Enabled: integers are interpreted as seconds since epoch.
- Disabled: integers are interpreted as milliseconds since epoch.
- Numeric values with a decimal part are interpreted as seconds with a fractional part representing sub-second precision.

To read integer milliseconds, configure:

```java
ObjectMapper millisReader = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();

Instant instant = millisReader.readValue(
        "1741428930000",
        Instant.class
);
```

To read integer seconds:

```java
ObjectMapper secondsReader = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();

Instant instant = secondsReader.readValue(
        "1741428930",
        Instant.class
);
```

The two examples use two numbers of different units that represent the corresponding point in time. If the producer sends milliseconds while the consumer interprets seconds, the time will be drastically off. This is a data contract bug, not a JSON syntax error.

## 7. Precision: Milliseconds and Nanoseconds

Java Time classes like `Instant` store precision down to nanoseconds. Other systems may support only milliseconds or even only seconds. When changing formats, precision exceeding the receiver's capability may be lost.

For example, an instant can contain:

```java
Instant instant = Instant.parse("2025-03-08T10:15:30.123456789Z");

System.out.println(instant.getEpochSecond()); // Whole seconds since epoch
System.out.println(instant.getNano());       // 123456789
System.out.println(instant.toEpochMilli());  // Milliseconds; sub-millisecond part is dropped
```

If using millisecond timestamps, the remaining `456789` nanoseconds past the millisecond cannot be preserved in an integer millisecond value. If business logic requires nanosecond precision, use decimal seconds or an ISO-8601 string with enough fractional digits, and verify that the receiver can preserve that precision.

One note when exchanging data with JavaScript: the `Number` type usually uses IEEE-754 double-precision floating point. Current epoch milliseconds are within the exact integer range, but epoch nanoseconds are very large numbers that can exceed JavaScript's safe integer limit. Do not pass epoch nanoseconds as a JSON number to a JavaScript consumer if exact nanosecond precision must be preserved; consider strings or ISO-8601.

## 8. Timezones, Offsets, and Data Meaning

Strings and timestamps express timezone information differently:

### `Instant`: Absolute Point in Time

`Instant` does not store a local timezone. It represents a point on the timeline and is usually written as a UTC string with a `Z` suffix. If you want to display it in Vietnam time, convert at presentation time:

```java
Instant instant = Instant.parse("2025-03-08T10:15:30Z");
ZonedDateTime vietnamTime = instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
System.out.println(vietnamTime);
```

### `OffsetDateTime`: Preserves Offset

`OffsetDateTime` stores date and time with an offset, e.g., `+07:00`. The offset defines the relationship to UTC at that instant, but does not contain all historical or future rules of a geographic region.

### `ZonedDateTime`: Preserves Zone ID

`ZonedDateTime` can hold a zone ID such as `Asia/Ho_Chi_Minh` or `Europe/Paris`, along with the region's rules. This matters when calculating schedules in regions with daylight saving time (DST). If you store only an epoch timestamp, the zone ID is lost; if you need to reproduce future local schedules, store the zone ID as well.

### `LocalDateTime`: Has No Timezone by Default

`LocalDateTime` only states "date X at time Y" without saying where that time applies. Do not automatically treat it as UTC or server time. When converting to `Instant`, you must specify a `ZoneId` and handle ambiguous or non-existent times caused by DST rules:

```java
LocalDateTime local = LocalDateTime.of(2025, 3, 8, 17, 15);
ZonedDateTime zoned = local.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
Instant instant = zoned.toInstant();
```

The conversion above is a business decision. The same `LocalDateTime` can map to different instants in different zones.

## 9. Custom Formatting with `@JsonFormat`

If an API requires a custom-formatted string, you can use `@JsonFormat` on the property rather than changing the entire mapper:

```java
import com.fasterxml.jackson.annotation.JsonFormat;
import java.time.LocalDateTime;

public record Appointment(
        String title,
        @JsonFormat(
                shape = JsonFormat.Shape.STRING,
                pattern = "yyyy-MM-dd HH:mm:ss"
        )
        LocalDateTime startsAt
) {
}
```

This format produces strings such as `"2025-03-08 17:15:30"`. Because `LocalDateTime` has no zone, a pattern cannot determine a timezone on its own. If an offset is needed, use a type like `OffsetDateTime` with a pattern containing an offset field, or use the default ISO format.

`@JsonFormat` is useful when one property has a distinct contract. If every date-time in the API needs the same format, consistent configuration on the mapper or appropriate serializer is easier to maintain. Avoid putting ad-hoc patterns on many properties without documenting timezone and precision conventions.

## 10. Comparing Strings and Timestamps

| Criterion | ISO-8601 String | Numeric Timestamp |
|---|---|---|
| Readability in logs | High | Lower |
| Unit | Expressed via notation/format | Must specify seconds, milliseconds, or another convention |
| UTC Offset | Can be expressed directly | Not expressed in a single epoch number |
| Zone ID | Can be expressed with suitable format | Not preserved in epoch numbers |
| Time arithmetic | Requires parsing to temporal type | Convenient once unit is agreed |
| Precision | Can represent fractional digits to nanoseconds | Depends on encoding and consumer numeric types |
| API compatibility | Common in web APIs | Common in metrics and event systems |

Neither form is universally better. Strings fit when the API needs clarity, readability, and offset information. Timestamps fit when both sides have agreed on the unit and want to represent points in time as numbers easy to compute with.

## 11. Common Mistakes

### Confusing Epoch Seconds with Epoch Milliseconds

`1741428930` and `1741428930000` differ in magnitude because one is seconds and the other is milliseconds. State the unit clearly in API documentation and configure readers accordingly.

### Enabling Timestamps and Expecting Every Type to Become a Number

Local types like `LocalDate` and `LocalDateTime` are usually written as component arrays when `WRITE_DATES_AS_TIMESTAMPS` is enabled. To get an epoch number, you need an absolute point-in-time type like `Instant` or a conversion with an explicit zone.

### Using `LocalDateTime` for an Absolute Point in Time

`LocalDateTime` contains no offset or zone. If the data represents when a transaction actually occurred, `Instant` is usually more suitable. If the data represents an appointment time at a location, determine the location's zone.

### Losing Timezone Region Information When Writing Numbers

Epoch timestamps do not retain region names such as `Asia/Ho_Chi_Minh`. If you need to calculate future schedules according to regional rules, store the zone ID separately.

### Losing Precision When Converting to Milliseconds

`Instant.toEpochMilli()` retains only millisecond precision. If nanoseconds are needed, choose a representation and consumer capable of preserving that fractional part.

### Configuring Only Writing and Forgetting Reading

`WRITE_DATES_AS_TIMESTAMPS` and `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` control serialization; `READ_DATE_TIMESTAMPS_AS_NANOSECONDS` controls how integer timestamps are interpreted when reading. Test both directions with real payloads.

## 12. Designing a Clear API Contract

Before choosing string or number, answer these questions in the data contract:

1. Does the field represent a calendar date, a local time, or an absolute point in time?
2. If it is a numeric timestamp, is the unit seconds or milliseconds? Is there a fractional part?
3. Is required precision seconds, milliseconds, or nanoseconds?
4. If it is a string, is the format ISO-8601? Is an offset mandatory?
5. Must a zone ID like `Asia/Ho_Chi_Minh` be preserved to reproduce calendar rules?
6. Does the receiver use Jackson, JavaScript, or another platform? Can the consumer's numeric type retain the required precision?
7. Do both serialization and deserialization use the same convention?

An example contract for an event might specify:

```json
{
  "occurredAt": "2025-03-08T10:15:30.123456789Z"
}
```

with the convention that `occurredAt` is a UTC instant in ISO-8601, with up to nine fractional digits. A contract using milliseconds might specify:

```json
{
  "occurredAt": 1741428930123
}
```

but must state clearly that the number is epoch milliseconds. The field name or schema documentation should clarify the meaning, such as `occurredAtEpochMillis`, if that helps prevent confusion.

## 13. Conclusion

Jackson can write dates and times as ISO-8601 strings or numeric timestamps through JavaTimeModule configuration. Strings are usually readable and can preserve offsets or zones depending on the data type and formatter; timestamps are compact and convenient for calculation but require agreement on units, precision, and timezone semantics. `WRITE_DATES_AS_TIMESTAMPS` selects the numeric form, `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` determines the precision/unit of numbers when writing, and `READ_DATE_TIMESTAMPS_AS_NANOSECONDS` affects how integer timestamps are interpreted when reading. Choose the Java type matching the data semantics (`Instant`, `OffsetDateTime`, `ZonedDateTime`, or `LocalDateTime`), configure both directions clearly, and document the conventions in the API contract.
