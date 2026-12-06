# Role of the java.time Support Module

Java provides a modern date and time API in the `java.time` package. Types such as `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime`, and `ZonedDateTime` represent different temporal concepts. When an application uses Jackson to read or write JSON, it needs serializers and deserializers that understand these types.

In Jackson 2.x, the module responsible for this is **`jackson-datatype-jsr310`**, with the module class **`JavaTimeModule`**. The module adds mapping rules between `java.time` types and JSON, helping `ObjectMapper` handle dates and times in a meaningful format rather than treating them as ordinary Java objects.

This module solves the technical conversion part. It does not decide the business timezone on its own, does not determine which region a `LocalDateTime` belongs to, and does not replace designing the API's date-time contract. To keep temporal data accurate, you must first choose the right Java type, then configure and test how Jackson represents that type.

## 1. Why Is a java.time Support Module Needed?

Date and time types in `java.time` cannot always be mapped using standard bean rules. They have their own constructors, factory methods, and semantics. For example, `Instant` represents a point in time on the UTC timeline; `LocalDate` represents only a calendar date, with no time or timezone.

Jackson Databind needs to know:

- How to read a JSON string or value into a specific date-time type.
- How to write a Java value to JSON in an appropriate format.
- How to handle offsets, zones, fractional seconds, and nanosecond precision.
- How to apply default formats or formats declared via annotations.
- How to handle missing values, null, and invalid inputs.

`JavaTimeModule` provides serializers and deserializers for many types in `java.time`. When the module is registered on `ObjectMapper`, these types are handled according to their temporal semantics.

### 1.1. JSON Has No Native Date-Time Type

JSON only has basic types: object, array, string, number, boolean, and null. There is no dedicated type named date, time, timestamp, or timezone.

Therefore, dates and times in JSON are commonly represented as:

- **ISO-8601/RFC 3339 strings**, for example `"2026-11-12T09:30:00+07:00"`.
- **Numeric timestamps**, typically seconds or milliseconds since the epoch, depending on configuration.
- **Numeric arrays**, which can appear for some local date/time types when timestamp mode is enabled.

The JSON shape must be agreed upon in the API contract. Two systems can both use Jackson and still be incompatible if one sends ISO-8601 strings while the other expects timestamps or arrays.

### 1.2. Role of the Module in the Conversion Flow

```text
Java object with java.time
        │
        ▼
ObjectMapper + JavaTimeModule
        │
        ├── Serialize ──> JSON string / number / array
        │
        └── Deserialize <── JSON string / number / array
        │
        ▼
Corresponding java.time type
```

The module registers the necessary serializers and deserializers with Jackson Databind. `ObjectMapper` continues to use Jackson Core's parser and generator to read and write JSON tokens.

If the module is not registered, the application may encounter an error stating that no suitable serializer/deserializer was found, or experience unexpected behavior, depending on the version and how the mapper was created.

## 2. java.time Types and Timezone Semantics

Choosing the right temporal type is more important than choosing a JSON pattern. A string that looks like a date and time does not necessarily identify a single point in time.

| Java Type | Representation | Has offset/zone? | Common Use Cases |
| --- | --- | --- | --- |
| `LocalDate` | Calendar date, e.g., `2026-11-12` | No | Birth date, holiday, invoice date |
| `LocalTime` | Time of day, e.g., `09:30:00` | No | Opening hours, local schedule start time |
| `LocalDateTime` | Local date and time | No | Wall-clock time when the zone is stored separately |
| `OffsetTime` | Time of day with offset | Has offset | Certain contracts requiring time and UTC offset |
| `OffsetDateTime` | Date and time with offset such as `+07:00` | Has offset | Point in time sent via API needing to preserve offset |
| `ZonedDateTime` | Date and time with ZoneId such as `Asia/Ho_Chi_Minh` | Has zone | Appointments tied to regional timezone rules |
| `Instant` | A point in time on the UTC timeline | UTC | Record creation timestamp, events, audit |
| `Duration` | Time span in seconds/nanoseconds | No | Timeout, processing duration |
| `Period` | Time span in calendar years/months/days | No | Age, calendar-based term |

### 2.1. LocalDate and LocalTime

`LocalDate` has only a date, with no time and no timezone:

```java
LocalDate dueDate = LocalDate.of(2026, 11, 12);
```

JSON is typically:

```json
"2026-11-12"
```

`LocalTime` has only a time of day:

```java
LocalTime openingTime = LocalTime.of(9, 30);
```

JSON is typically:

```json
"09:30:00"
```

Do not attach a timezone to these types if the business data is strictly a calendar date or wall-clock time. For example, a birth date does not need conversion to UTC; changing timezones does not change a birth date stored on a calendar.

### 2.2. LocalDateTime

`LocalDateTime` contains a date and time but has no offset or zone:

```java
LocalDateTime localStart =
    LocalDateTime.of(2026, 11, 12, 9, 30);
```

JSON typically looks like:

```json
"2026-11-12T09:30:00"
```

This string does not uniquely identify a global point in time. It is impossible to know which UTC instant it corresponds to without an additional timezone or offset.

For example, `2026-11-12T09:30:00` could be 09:30 in Ho Chi Minh City, Tokyo, or Paris. The corresponding absolute instants would be different.

Use `LocalDateTime` when the application needs to store a local calendar time and the zone is determined elsewhere. If the API needs to transmit a point in time so that systems across multiple timezones interpret it identically, consider `Instant` or `OffsetDateTime`.

### 2.3. OffsetDateTime

`OffsetDateTime` has a date, time, and offset from UTC:

```java
OffsetDateTime meeting =
    OffsetDateTime.parse("2026-11-12T09:30:00+07:00");
```

JSON can preserve the offset:

```json
"2026-11-12T09:30:00+07:00"
```

The `+07:00` offset is enough to compute a UTC instant. However, an offset does not contain the full set of regional timezone rules. It does not indicate the region name, historical daylight saving time changes, or future rules.

### 2.4. ZonedDateTime

`ZonedDateTime` contains a date and time, the offset at that instant, and a `ZoneId`:

```java
ZonedDateTime localMeeting =
    ZonedDateTime.of(
        2026, 11, 12, 9, 30, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh")
    );
```

A Zone ID like `Asia/Ho_Chi_Minh` represents a set of timezone rules, not just a fixed offset. This matters for regions with daylight saving time transitions or historical rule changes.

A string containing only `+07:00` is not completely equivalent to `Asia/Ho_Chi_Minh`. If business logic needs to preserve the region for future schedule calculations, store the ZoneId explicitly.

### 2.5. Instant

`Instant` represents a single point in time on the UTC timeline:

```java
Instant createdAt = Instant.parse("2026-11-12T02:30:00Z");
```

JSON is typically:

```json
"2026-11-12T02:30:00Z"
```

`Instant` does not store the user's timezone. It stores an absolute point in time; when displaying it to a user, the application converts it to the appropriate zone.

For record creation timestamps, event arrival times, logs, or audits, `Instant` is usually the clearest choice. Displaying in local time can be done in the UI layer or a presentation service.

## 3. The jackson-datatype-jsr310 Artifact

In Jackson 2.x, the module supporting `java.time` is packaged separately.

| Component | Value |
| --- | --- |
| Artifact | `com.fasterxml.jackson.datatype:jackson-datatype-jsr310` |
| Module class | `com.fasterxml.jackson.datatype.jsr310.JavaTimeModule` |
| Role | Serializers/deserializers for `java.time` types |
| Where to register | `ObjectMapper` or a framework-managed builder |

The module belongs to the Jackson Datatype ecosystem. You must use a version compatible with the rest of the Jackson artifacts, especially `jackson-databind`, `jackson-core`, and `jackson-annotations`.

### 3.1. Declaring the Gradle Dependency

With Gradle:

```groovy
dependencies {
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

If the project uses Spring Boot dependency management or the Jackson BOM, you typically do not need to declare a version on each dependency manually. Let the BOM manage modules along the same release line.

If a standalone Java project does not use a BOM, declare the version explicitly and keep Jackson artifacts aligned. Do not upgrade only the JSR-310 module to a version far removed from the Databind version in use.

### 3.2. Declaring the Maven Dependency

With Maven:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
```

If using a parent/BOM for dependency management, the version is inherited from dependency management. Otherwise, add a version compatible with the running Jackson Databind.

### 3.3. Checking the Effective Dependency

The dependency declared in the build file may not be the final version on the runtime classpath. With Gradle, you can inspect it:

```bash
./gradlew dependencyInsight --dependency jackson-datatype-jsr310 --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.datatype:jackson-datatype-jsr310
```

Also check the versions of `jackson-databind` and `jackson-core`. If the module is missing from the runtime classpath or resolves to an incompatible version, the mapper may fail to find the expected serializer/deserializer.

## 4. Registering JavaTimeModule with ObjectMapper

In a standalone Java application, register the module explicitly:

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

The configuration above has two parts:

1. `addModule(new JavaTimeModule())` registers support for `java.time` types.
2. `disable(WRITE_DATES_AS_TIMESTAMPS)` instructs Jackson to write dates and times as strings instead of timestamps/arrays under timestamp mode.

You can use an equivalent approach:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Finish configuring the mapper before sharing it across multiple threads. Then reuse the mapper instead of creating a new mapper per request.

### 4.1. Automatic Module Discovery

Jackson has a mechanism to discover modules on the classpath:

```java
ObjectMapper mapper = new ObjectMapper()
    .findAndRegisterModules();
```

This is convenient when the application has many Jackson modules. However, in examples or configurations requiring high determinism, registering `JavaTimeModule` explicitly makes it clear to readers which types the mapper needs to support.

Do not assume every mapper in the application automatically has the module just because the dependency is present. A manually created mapper in a service, a framework-managed mapper, and a mapper used in tests may have different configurations.

## 5. Usage in Spring Boot

Spring Boot typically provides an `ObjectMapper` configured via a Jackson builder and HTTP message converters. Jackson modules on the classpath are usually integrated into the auto-configured mapper, depending on the Spring Boot version and how the application customizes configuration.

Therefore, when using Spring Boot:

- Add the `jackson-datatype-jsr310` dependency.
- Prefer injecting the Spring-managed `ObjectMapper`.
- Check configuration if the project replaces the mapper or manually creates `MappingJackson2HttpMessageConverter`.
- Use integration tests to confirm that actual HTTP requests/responses have the expected date-time format.

Example service receiving an injected mapper:

```java
@Service
public class EventJsonService {

    private final ObjectMapper mapper;

    public EventJsonService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String write(EventResponse response)
            throws JsonProcessingException {
        return mapper.writeValueAsString(response);
    }
}
```

If custom configuration via a builder is needed, you can register the module in a Spring configuration class:

```java
@Configuration
public class JacksonConfiguration {

    @Bean
    public Module javaTimeModule() {
        return new JavaTimeModule();
    }
}
```

`Module` beans are typically registered into the auto-configured mapper by Spring Boot / the Jackson builder. Inspect existing configuration to avoid creating multiple mappers with different policies or registering the same configuration redundantly in multiple places.

Do not instantiate a `new ObjectMapper()` inside a service and use it instead of Spring's mapper if the goal is to maintain the same format as HTTP requests/responses.

## 6. Representing java.time as JSON

The module can represent dates and times as strings or timestamps. For APIs, ISO-8601 strings are usually more readable and interoperable.

### 6.1. Writing ISO-8601 Strings

Example DTO:

```java
public record MeetingResponse(
    LocalDate meetingDate,
    LocalTime startTime,
    LocalDateTime localStart,
    OffsetDateTime startWithOffset,
    Instant createdAt
) {}
```

Creating values:

```java
MeetingResponse response = new MeetingResponse(
    LocalDate.of(2026, 11, 12),
    LocalTime.of(9, 30),
    LocalDateTime.of(2026, 11, 12, 9, 30),
    OffsetDateTime.parse("2026-11-12T09:30:00+07:00"),
    Instant.parse("2026-11-12T02:30:00Z")
);
```

Using a mapper with JavaTimeModule registered and timestamps disabled:

```java
String json = mapper.writeValueAsString(response);
```

JSON shape:

```json
{
  "meetingDate": "2026-11-12",
  "startTime": "09:30:00",
  "localStart": "2026-11-12T09:30:00",
  "startWithOffset": "2026-11-12T09:30:00+07:00",
  "createdAt": "2026-11-12T02:30:00Z"
}
```

Points to note:

- `meetingDate` has no time or timezone.
- `startTime` specifies no date or timezone.
- `localStart` specifies no offset.
- `startWithOffset` has the `+07:00` offset.
- `createdAt` identifies the point in time in UTC with the `Z` suffix.

### 6.2. Disabling WRITE_DATES_AS_TIMESTAMPS

`SerializationFeature.WRITE_DATES_AS_TIMESTAMPS` determines whether Jackson writes date-time types as timestamps.

```java
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

When disabled, date-time types supported by the module are generally written as ISO-8601 strings appropriate for the type.

When enabled, the representation depends on the type:

- Some types may be written as numeric timestamps.
- Local types such as `LocalDate`, `LocalTime`, and `LocalDateTime` have no absolute instant to convert into an epoch timestamp; they may be written as arrays of numeric components.
- The exact shape also depends on the temporal type and version/module.

For example, an array might look like:

```json
[2026, 11, 12]
```

for `LocalDate`, or an array containing date/time components for other local types.

Do not let an API accidentally switch from ISO strings to arrays just because another mapper has `WRITE_DATES_AS_TIMESTAMPS` enabled. Configure explicitly and verify the JSON output.

### 6.3. Timestamps and Time Units

When using numeric timestamps, the unit and convention must be clearly specified:

- Epoch seconds: number of seconds since 1970-01-01T00:00:00Z, possibly with a decimal fraction representing nanoseconds.
- Epoch milliseconds: number of milliseconds from the same epoch.
- A timestamp carries no display timezone; it represents an absolute point in time relative to the epoch.

Jackson has features related to writing timestamps with nanosecond precision, such as `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`. Reading configuration has corresponding rules. Do not assume a number like `1730000000000` is seconds; that is typically milliseconds by common convention.

If the contract uses numeric timestamps, the API documentation must clearly state the unit, precision, value range, and how fractional parts are handled. Unless there is a special reason, ISO-8601 strings are usually easier to inspect visually and less prone to unit confusion.

### 6.4. Including ZoneId for ZonedDateTime

`ZonedDateTime` has a ZoneId. If you need to write the zone name as well rather than just the offset, you can enable:

```java
mapper.enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID);
```

The representation can then include the zone ID in the string in zoned date-time format, for example:

```text
2026-11-12T09:30:00+07:00[Asia/Ho_Chi_Minh]
```

Not every client or JSON schema accepts this bracketed zone suffix. If the contract requires an RFC 3339 date-time string, explicitly specify passing the ZoneId separately, such as adding a `timeZone` property, rather than assuming every client understands the full ZonedDateTime string.

## 7. Reading JSON into java.time Types

Once the module is registered, Jackson can read matching ISO-8601 strings into the corresponding Java types.

Example:

```java
public record EventRequest(
    LocalDate eventDate,
    LocalTime startTime,
    OffsetDateTime startsAt,
    Instant createdAt
) {}
```

Payload:

```json
{
  "eventDate": "2026-11-12",
  "startTime": "09:30:00",
  "startsAt": "2026-11-12T09:30:00+07:00",
  "createdAt": "2026-11-12T02:30:00Z"
}
```

Reading:

```java
EventRequest request = mapper.readValue(json, EventRequest.class);
```

Jackson selects the deserializer based on the component type. If the string does not match the target type's format, the operation may throw a date-time mapping/parsing error.

### 7.1. Formats Matching Target Types

| Type | Input Example |
| --- | --- |
| `LocalDate` | `"2026-11-12"` |
| `LocalTime` | `"09:30:00"` |
| `LocalDateTime` | `"2026-11-12T09:30:00"` |
| `OffsetDateTime` | `"2026-11-12T09:30:00+07:00"` |
| `Instant` | `"2026-11-12T02:30:00Z"` |
| `ZonedDateTime` | ISO zoned date-time string or format matching configuration |

Do not read a date-only string into `Instant` because it specifies neither time nor offset. Similarly, a `LocalDateTime` string without an offset cannot determine an instant on its own without a timezone.

### 7.2. Handling Offsets and Context Timezone

Some Databind configurations may adjust date-time values that have an offset/zone to the mapper's or context's timezone during deserialization. The relevant feature is `DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE`.

If the contract requires preserving the offset/zone sent by the client, review this feature's configuration and test it with the specific temporal type:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

The exact impact can vary by temporal type and Jackson version. `LocalDate` and `LocalDateTime` have no zone to adjust in the first place. With `OffsetDateTime` or `ZonedDateTime`, write tests to confirm the offset/zone value after deserialization and after serialization.

Do not use the server's default timezone as an implicit contract. Server configuration in another environment can cause displayed results to differ.

## 8. The @JsonFormat Annotation for Custom Formats

If the API requires a format different from the default, you can use `@JsonFormat` on the property.

Example of a date by pattern:

```java
public record EmployeeResponse(
    long id,
    @JsonFormat(pattern = "dd/MM/yyyy")
    LocalDate birthDate
) {}
```

Corresponding JSON:

```json
{
  "id": 10,
  "birthDate": "12/11/1995"
}
```

With an instant with offset:

```java
public record AppointmentResponse(
    @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ssXXX")
    OffsetDateTime startsAt
) {}
```

The pattern uses Java `DateTimeFormatter` symbols; not all symbols are identical to `SimpleDateFormat`.

Some easily confused symbols:

| Symbol | Meaning |
| --- | --- |
| `yyyy` | Year-of-era |
| `uuuu` | Proleptic year, often suitable for ISO year representation |
| `MM` | Month |
| `dd` | Day of month |
| `HH` | Hour in 24-hour system |
| `mm` | Minute |
| `ss` | Second |
| `XXX` | Offset formatted as `+07:00` or `Z` |

Avoid confusing `MM` with `mm` (month vs. minute), `dd` with `DD` (day of month vs. day of year), or `yyyy` with `YYYY` (week-based year). Pattern bugs may only surface on certain days near year boundaries.

Use a custom pattern only when the contract truly requires it. For new APIs, default ISO-8601 is generally more interoperable than localized date formats like `12/11/2026`, which can be interpreted as November 12 or December 11 depending on locale.

## 9. Timezones, Offsets, and Business Rules

The module helps Jackson convert types, but it cannot infer the timezone the business logic intends to use.

### 9.1. Do Not Convert LocalDateTime to an Absolute Point in Time Without a Zone

Example:

```java
LocalDateTime local = LocalDateTime.parse("2026-11-12T09:30:00");
```

This value only means 09:30 on a local calendar. To convert it to an Instant, a ZoneId must be supplied:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant instant = local
    .atZone(zone)
    .toInstant();
```

Do not use `ZoneId.systemDefault()` as an implicit fallback for client-supplied data if the system needs stable results. The server timezone may differ from the user's timezone or change across deployment environments.

### 9.2. An Offset Does Not Replace a ZoneId

An offset is a fixed difference from UTC at a specific point in time. A ZoneId is a region name with historical rules that can change over time.

For example:

- `+07:00` is an offset.
- `Asia/Ho_Chi_Minh` is a ZoneId.
- `Europe/Paris` can have different offsets depending on the date due to daylight saving time rules.

If you need to calculate a future appointment in a city's local time, store both LocalDateTime and ZoneId or use ZonedDateTime according to the domain design. If you only need to record when an event occurred, Instant is usually sufficient.

### 9.3. DST and Ambiguous Times

In regions with daylight saving time, a LocalDateTime can:

- Not exist when clocks spring forward.
- Occur twice when clocks fall back.

Therefore, converting a LocalDateTime to a ZonedDateTime may require a gap/overlap resolution policy. The Java Time API has default rules, but scheduling business logic may need to ask the user or choose a specific offset.

Jackson only deserializes the value sent. It does not know how the application wants to handle an appointment falling inside a skipped DST interval.

## 10. Choosing Temporal Types for DTOs and APIs

Some practical rules:

| Requirement | Type to Consider | Reason |
| --- | --- | --- |
| Birth date, holiday, invoice date | `LocalDate` | Strictly a calendar date |
| Daily opening hours | `LocalTime` | Not tied to a specific date |
| Record creation/audit time | `Instant` | An absolute point in time, easy to normalize to UTC |
| API needing to preserve sender's offset | `OffsetDateTime` | Offset is present in the data |
| Appointment in a regional timezone | `ZonedDateTime` or LocalDateTime + ZoneId | Preserves regional rules |
| Processing duration | `Duration` | Time span by duration |
| Calendar month/day term | `Period` | Calendar semantics, not a fixed number of seconds |

Do not use `LocalDateTime` for every field just because it has both date and time. It lacks the information needed to identify a global point in time.

For distributed systems, a common convention is to store event timestamps as Instant/UTC and convert to the display timezone in the presentation layer. For future local appointments, preserving the ZoneId is important because timezone rules can change.

## 11. Other java.time Types

Beyond the common types, JavaTimeModule also supports many other date-time types in `java.time`.

### 11.1. Duration

`Duration` represents a length of time in seconds and nanoseconds:

```java
Duration timeout = Duration.ofSeconds(30);
```

Used for timeouts, processing times, or the distance between two Instants. It has no concept of calendar months; a month is not a fixed number of seconds.

### 11.2. Period

`Period` represents a time span in calendar years, months, and days:

```java
Period warranty = Period.ofMonths(18);
```

Used for ages, month-based terms, or calendar rules. Do not convert a Period into seconds if business logic depends on month/year lengths.

### 11.3. Year, YearMonth, and MonthDay

These types represent calendar components without requiring a full date:

```java
Year fiscalYear = Year.of(2026);
YearMonth billingMonth = YearMonth.of(2026, 11);
MonthDay anniversary = MonthDay.of(11, 12);
```

They are useful for fiscal years, billing periods, or recurring annual anniversaries. Explicitly define the JSON format in the contract instead of forcing every type into LocalDate.

## 12. Common Errors When Using JavaTimeModule

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Jackson cannot find serializer for LocalDate/Instant | Missing module or mapper has not registered module | Add jsr310 dependency and register JavaTimeModule on the actual mapper |
| JSON outputs arrays instead of ISO strings | WRITE_DATES_AS_TIMESTAMPS is enabled | Disable the feature if the contract requires ISO strings |
| LocalDateTime lacks Z or offset | The type itself contains no timezone | Use Instant/OffsetDateTime or pass ZoneId separately if needed |
| Instant is shifted when displayed | Converted to timezone in the presentation layer | Check the underlying instant and the display timezone |
| OffsetDateTime does not keep expected offset after deserialization | Context timezone adjustment or other configuration | Check ADJUST_DATES_TO_CONTEXT_TIME_ZONE and test the mapper |
| Date parsing fails due to format | Pattern mismatch or non-default ISO input | Use @JsonFormat or a custom formatter per contract |
| Year is off near year-end | Used YYYY instead of yyyy/uuuu | Check the DateTimeFormatter pattern |
| Hours are wrong due to MM/mm | Confused month with minute | Use the right pattern: MM for month, mm for minute |
| Works locally but fails in another environment | Different mapper/dependency or default timezone | Check runtime classpath and actual configuration |
| Future appointment shifts when DST rules change | Stored only a fixed offset | Store ZoneId and define scheduling policy |

When debugging, check in order: target Java type, actual JSON, registered modules, serialization features, timezone/offset, and pattern. Do not change the global timezone to fix a pattern mistake or wrong data type choice.

## 13. Testing Date-Time Serialization and Deserialization

You should test both directions and verify the temporal type after reading it back.

### 13.1. Round-Trip Test with Multiple Types

```java
class JavaTimeMappingTest {

    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

    @Test
    void roundTripsDateAndTimeTypes() throws Exception {
        EventRequest original = new EventRequest(
            LocalDate.of(2026, 11, 12),
            LocalTime.of(9, 30),
            OffsetDateTime.parse("2026-11-12T09:30:00+07:00"),
            Instant.parse("2026-11-12T02:30:00Z")
        );

        String json = mapper.writeValueAsString(original);
        EventRequest restored = mapper.readValue(json, EventRequest.class);

        assertEquals(original, restored);
    }
}
```

This test verifies whether the mapper writes and reads temporal types according to the chosen configuration. For `ZonedDateTime`, include a separate test if the contract needs to preserve the ZoneId.

### 13.2. Testing JSON Strings with Offsets

```java
@Test
void readsOffsetDateTime() throws Exception {
    OffsetDateTime value = mapper.readValue(
        "\"2026-11-12T09:30:00+07:00\"",
        OffsetDateTime.class
    );

    assertEquals(ZoneOffset.ofHours(7), value.getOffset());
}
```

If the system needs to normalize to UTC, convert explicitly:

```java
Instant instant = value.toInstant();
```

Do not change the offset just to make output strings look uniform if the contract needs to preserve the source offset.

### 13.3. Testing LocalDateTime Without Timezone

```java
@Test
void readsLocalDateTimeWithoutZone() throws Exception {
    LocalDateTime value = mapper.readValue(
        "\"2026-11-12T09:30:00\"",
        LocalDateTime.class
    );

    assertEquals(LocalDateTime.of(2026, 11, 12, 9, 30), value);
}
```

This test helps prevent subsequent code from assuming LocalDateTime is already UTC or belongs to the server's timezone.

### 13.4. Testing Custom Formats

For properties using `@JsonFormat`, test:

- JSON matching the pattern is read.
- JSON violating the pattern is rejected.
- Serialization produces the exact contract pattern.
- Dates at month/year boundaries are not misinterpreted.
- Offsets are preserved or normalized according to the defined policy.

## 14. Module Configuration Workflow for a Project

When adding `java.time` support to a project:

1. Identify the date-time types used in DTOs, entities, and APIs.
2. Choose types matching their semantics: calendar date, local time, absolute point in time, or zoned schedule.
3. Add `jackson-datatype-jsr310` with a version managed by a BOM or dependency management.
4. Register `JavaTimeModule` on the mapper actually in use; with Spring Boot, verify the auto-configured mapper.
5. Choose the JSON format, typically ISO-8601 strings for APIs.
6. Disable `WRITE_DATES_AS_TIMESTAMPS` if the contract does not use timestamps/arrays.
7. Decide whether to preserve offsets/ZoneIds or normalize to Instant/UTC.
8. Use `@JsonFormat` only when a custom pattern is needed.
9. Write round-trip tests and HTTP integration tests.
10. Check default timezones across local, CI, and production to avoid environment dependence.

## 15. Comprehensive Practice Exercise

Build an appointment management API with the following fields:

```java
public record AppointmentRequest(
    String title,
    LocalDate appointmentDate,
    LocalTime localStartTime,
    ZoneId timeZone,
    OffsetDateTime startsAt,
    Instant createdAt
) {}
```

Tasks:

1. Add the `jackson-datatype-jsr310` dependency.
2. Register `JavaTimeModule` on a standalone Java mapper.
3. Disable `WRITE_DATES_AS_TIMESTAMPS` and write the object to JSON.
4. Read the JSON back into `AppointmentRequest`.
5. Compare the JSON of LocalDate, LocalTime, OffsetDateTime, and Instant.
6. Try switching the mapper to timestamp mode and observe the output shape.
7. Try `WRITE_DATES_WITH_ZONE_ID` with ZonedDateTime.
8. Use `@JsonFormat` to write a LocalDate with a custom pattern.
9. Convert LocalDateTime to Instant using an explicit ZoneId.
10. Write a test verifying that offsets are preserved or normalized per contract.
11. Try an appointment in a DST region and decide how to handle ambiguous times.
12. If using Spring Boot, test HTTP requests/responses using the framework-managed mapper.

The exercise is complete when you can explain whether each field represents a calendar date, local time, or absolute point in time; point to the module responsible for mapping; and prove that the JSON preserves offsets/zones according to the contract.

## 16. Key Takeaways

- Jackson 2.x uses the `jackson-datatype-jsr310` artifact and the `JavaTimeModule` class to support `java.time`.
- The module adds serializers/deserializers; it does not decide business timezones on its own.
- `LocalDate`, `LocalTime`, and `LocalDateTime` do not contain timezones.
- `OffsetDateTime` contains an offset; `ZonedDateTime` contains a ZoneId; `Instant` represents a UTC point in time.
- ISO-8601 strings are typically the most interoperable format for APIs.
- `WRITE_DATES_AS_TIMESTAMPS` affects JSON shape; for local types, timestamp mode can produce component arrays.
- Offset and ZoneId are not equivalent; storing only an offset may be insufficient for future regional appointments.
- `@JsonFormat` supports custom patterns; make sure to use the correct DateTimeFormatter symbols.
- Spring Boot can auto-register the module on the auto-configured mapper, but you must verify the actual mapper.
- Test round-trips, offsets, zones, patterns, and timezone context before releasing the API contract.

When working with dates and times in Jackson, start from the temporal meaning of the data, pick the right `java.time` type, register `JavaTimeModule`, and clearly define the JSON representation. Proper module configuration ensures Jackson converts consistently; a clear timezone contract ensures systems understand the same instant or the same local time.
