# Representing `LocalDate`, `LocalTime`, and `LocalDateTime` Semantically

When exchanging dates and times over JSON, what matters is not only the string format but also the **temporal meaning** the value represents. `LocalDate`, `LocalTime`, and `LocalDateTime` belong to the Java Time API (`java.time`), yet none of these three types contains a timezone or UTC offset.

- `LocalDate` represents a calendar date, with no time.
- `LocalTime` represents a wall-clock time, with no date.
- `LocalDateTime` represents a date and time on a calendar/clock, without identifying a single point on the timeline.

Jackson can serialize and deserialize these types through the Java Time module. However, Jackson cannot infer a timezone that the data does not carry. If an application treats a `LocalDateTime` as a global point in time and automatically attaches UTC or the server timezone, the result can be shifted away from its original meaning.

The examples below use Jackson 2.x with `jackson-datatype-jsr310` and the `com.fasterxml.jackson` package. Keep Jackson modules on the same compatible version line using a BOM or your project's dependency management.

## 1. Three Temporal Types Represent Three Different Kinds of Information

| Java Type | Information Contained in Value | ISO Example | Does it identify an instant? |
|---|---|---|---|
| `LocalDate` | Year, month, day | `2026-11-12` | No |
| `LocalTime` | Hour, minute, second, fractional second | `14:30:15.250` | No |
| `LocalDateTime` | Date and time on a local clock | `2026-11-12T14:30:15.250` | No |

`LocalDateTime` does not have the word `Local` in its name just as a label. It is genuinely a pair of date and time values detached from any offset or zone. The same value `2026-11-12T14:30` can correspond to different instants depending on which timezone is applied.

Types commonly used when timezone information is also needed:

| Java Type | Meaning |
|---|---|
| `Instant` | A point on the timeline, typically represented in UTC |
| `OffsetDateTime` | Date and time with a UTC offset, e.g., `+07:00` |
| `ZonedDateTime` | Date and time with a `ZoneId`, e.g., `Asia/Ho_Chi_Minh`, including timezone rules |

Choose the type according to the business information that actually needs to be stored. A birth date is usually a `LocalDate`; daily opening hours can be a `LocalTime`; the time a user books an appointment in a specific timezone usually needs `OffsetDateTime` or `ZonedDateTime`; the time an event occurred is usually suited to `Instant`.

## 2. Meaning of `LocalDate`

`LocalDate` represents a calendar date, such as a birth date, invoice issue date, or holiday. It contains no time of day and is timezone-independent.

```java
import java.time.LocalDate;

LocalDate birthday = LocalDate.of(1995, 4, 18);
LocalDate invoiceDate = LocalDate.parse("2026-11-12");
```

The default ISO representation is `yyyy-MM-dd` according to ISO date conventions. For example:

```text
2026-11-12
```

Do not convert a birth date into an `Instant` just to write it into JSON if business logic only cares about the calendar date. Converting a calendar date into an instant forces the application to pick a time and a timezone; neither piece of information exists in the original `LocalDate`.

### 2.1. Example Using `LocalDate` in a DTO

```java
import java.time.LocalDate;

public class EmployeeRequest {
    private String name;
    private LocalDate birthDate;

    public EmployeeRequest() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public LocalDate getBirthDate() {
        return birthDate;
    }

    public void setBirthDate(LocalDate birthDate) {
        this.birthDate = birthDate;
    }
}
```

JSON:

```json
{
  "name": "An",
  "birthDate": "1995-04-18"
}
```

Jackson reads the date string into a `LocalDate`. No default time is added; the value remains strictly the date `1995-04-18`.

## 3. Meaning of `LocalTime`

`LocalTime` represents a wall-clock time, such as opening hours, shift start time, or the time of a daily recurring activity.

```java
import java.time.LocalTime;

LocalTime openingTime = LocalTime.of(8, 30);
LocalTime meetingTime = LocalTime.parse("14:30:15");
```

The ISO representation typically has the form `HH:mm:ss`, optionally with fractional seconds:

```text
08:30:00
14:30:15.250
```

`LocalTime` contains no date. Therefore, `08:30` is not enough to identify an instant, nor does it indicate whether it is 08:30 in Hanoi, Tokyo, or New York.

### 3.1. Opening Hours Example

```java
public class StoreHours {
    private LocalTime opensAt;
    private LocalTime closesAt;

    public StoreHours() {
    }

    public LocalTime getOpensAt() {
        return opensAt;
    }

    public void setOpensAt(LocalTime opensAt) {
        this.opensAt = opensAt;
    }

    public LocalTime getClosesAt() {
        return closesAt;
    }

    public void setClosesAt(LocalTime closesAt) {
        this.closesAt = closesAt;
    }
}
```

JSON:

```json
{
  "opensAt": "08:30:00",
  "closesAt": "21:00:00"
}
```

If the store operates at a specific location, the timezone usually belongs to that location's configuration. There is no need to embed a timezone into each `LocalTime` if opening hours are simply recurring local times on the store's schedule. When you need to compute an instant for a specific day, combine the date, time, and `ZoneId` in the business step.

## 4. Meaning of `LocalDateTime`

`LocalDateTime` combines a date and time, yet still has no UTC offset or timezone:

```java
import java.time.LocalDateTime;

LocalDateTime appointment = LocalDateTime.of(2026, 11, 12, 14, 30);
LocalDateTime parsed = LocalDateTime.parse("2026-11-12T14:30:00");
```

The ISO representation typically takes the form:

```text
2026-11-12T14:30:00
```

The `T` character separates the date part and the time part. This value does not state that the appointment takes place in UTC, UTC+7, or any other zone.

### 4.1. Using `LocalDateTime` When Business Logic Is Truly Local Date and Time

For example, an internal form asks a user to enter "November 12, 2026 at 14:30" in the local time of a known location. The value can be received as a `LocalDateTime`:

```json
{
  "appointmentTime": "2026-11-12T14:30:00"
}
```

DTO:

```java
public class AppointmentRequest {
    private LocalDateTime appointmentTime;

    public LocalDateTime getAppointmentTime() {
        return appointmentTime;
    }

    public void setAppointmentTime(LocalDateTime appointmentTime) {
        this.appointmentTime = appointmentTime;
    }
}
```

If the system needs to send reminders globally, it must know the location's or user's timezone and convert intentionally. Storing only `LocalDateTime` may not be sufficient to recover the exact instant later.

## 5. Configuring Jackson to Handle Java Time

Jackson Core/Databind does not automatically provide full support for `java.time` types in all configurations. For Jackson 2.x, the required module is `jackson-datatype-jsr310`.

Gradle dependency example:

```groovy
dependencies {
    implementation platform("com.fasterxml.jackson:jackson-bom:<jackson-2-version>")
    implementation "com.fasterxml.jackson.core:jackson-databind"
    implementation "com.fasterxml.jackson.datatype:jackson-datatype-jsr310"
}
```

Replace `<jackson-2-version>` with the 2.x version used by your project. If a framework already manages Jackson via a BOM, use that version management mechanism to prevent modules from drifting out of sync.

Register the module:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

The two configuration lines serve different purposes:

- `registerModule(new JavaTimeModule())` registers serializers/deserializers for Java Time types.
- `disable(WRITE_DATES_AS_TIMESTAMPS)` instructs Jackson to write dates and times as strings instead of timestamps/arrays for types that support them.

Finish configuring the mapper before sharing it across processing threads. Do not modify configuration after the mapper has been put into use.

Some frameworks register the Java Time module or configure Jackson automatically. Check the existing configuration before registering duplicates or creating unintended extra mappers.

## 6. Serializing the Three Types as ISO Strings

With the module and string configuration from the previous section:

```java
LocalDate date = LocalDate.of(2026, 11, 12);
LocalTime time = LocalTime.of(14, 30, 15);
LocalDateTime dateTime = LocalDateTime.of(2026, 11, 12, 14, 30, 15);

String dateJson = mapper.writeValueAsString(date);
String timeJson = mapper.writeValueAsString(time);
String dateTimeJson = mapper.writeValueAsString(dateTime);
```

The results look like:

```json
"2026-11-12"
```

```json
"14:30:15"
```

```json
"2026-11-12T14:30:15"
```

These are three separate JSON strings. When they are properties of a DTO, these strings appear as the values of the corresponding properties.

### 6.1. Disabling Timestamps to Avoid Array Output

In Jackson 2.x, `SerializationFeature.WRITE_DATES_AS_TIMESTAMPS` can cause some Java Time types without an instant to be written as arrays of components rather than ISO strings. For example, a date can be represented by year/month/day components; a date-time can be represented by date and time components.

The array form is not necessarily wrong, but it is harder to read and prone to confusion when the API expects a date-time string. If the contract requires ISO text, disable the feature as follows:

```java
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Do not rely on framework defaults or a mapper created elsewhere. Verify the actual output and configure explicitly according to the API contract.

## 7. Deserializing ISO Strings into Java Time

Once the module is registered, Jackson can read the corresponding ISO strings:

```java
LocalDate date = mapper.readValue("\"2026-11-12\"", LocalDate.class);
LocalTime time = mapper.readValue("\"14:30:15\"", LocalTime.class);
LocalDateTime dateTime = mapper.readValue(
        "\"2026-11-12T14:30:15\"",
        LocalDateTime.class
);
```

The results preserve the semantics of the target types:

- `LocalDate` does not invent a `00:00` time.
- `LocalTime` does not invent today's date.
- `LocalDateTime` does not attach a default zone or a trailing `Z`.

If a string contains information the target type cannot represent—such as `Z` or `+07:00` for a `LocalDateTime`—choose a type with offset/zone or clearly define how to handle it at the system boundary. Do not discard offset information unintentionally.

## 8. Using the Appropriate ISO `DateTimeFormatter`

The Java Time API provides standard formatters for local types:

| Formatter | Corresponding Type | Example Output |
|---|---|---|
| `DateTimeFormatter.ISO_LOCAL_DATE` | `LocalDate` | `2026-11-12` |
| `DateTimeFormatter.ISO_LOCAL_TIME` | `LocalTime` | `14:30:15.250` |
| `DateTimeFormatter.ISO_LOCAL_DATE_TIME` | `LocalDateTime` | `2026-11-12T14:30:15.250` |

They can be used directly in Java:

```java
String dateText = date.format(DateTimeFormatter.ISO_LOCAL_DATE);
String timeText = time.format(DateTimeFormatter.ISO_LOCAL_TIME);
String dateTimeText = dateTime.format(DateTimeFormatter.ISO_LOCAL_DATE_TIME);
```

Parsing back:

```java
LocalDate date = LocalDate.parse(dateText, DateTimeFormatter.ISO_LOCAL_DATE);
LocalTime time = LocalTime.parse(timeText, DateTimeFormatter.ISO_LOCAL_TIME);
LocalDateTime dateTime = LocalDateTime.parse(
        dateTimeText,
        DateTimeFormatter.ISO_LOCAL_DATE_TIME
);
```

For custom API formats, create a formatter via `DateTimeFormatter.ofPattern(...)`. Formatters should be used consistently for both reading and writing. `DateTimeFormatter` is immutable and thread-safe, so it can be reused.

## 9. Specifying Custom Formats with `@JsonFormat`

If an API requires a date formatted as `dd/MM/yyyy` instead of ISO, you can declare a pattern on the property:

```java
import com.fasterxml.jackson.annotation.JsonFormat;
import java.time.LocalDate;

public class ReportRequest {
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "dd/MM/uuuu")
    private LocalDate reportDate;

    public LocalDate getReportDate() {
        return reportDate;
    }

    public void setReportDate(LocalDate reportDate) {
        this.reportDate = reportDate;
    }
}
```

JSON:

```json
{
  "reportDate": "12/11/2026"
}
```

For `LocalTime` and `LocalDateTime`, you can specify patterns similarly:

```java
public class ShiftRequest {
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "HH:mm:ss")
    private LocalTime startsAt;

    @JsonFormat(shape = JsonFormat.Shape.STRING,
                pattern = "dd/MM/uuuu HH:mm:ss")
    private LocalDateTime localStartsAt;

    // getters and setters
}
```

The pattern must match the contract exactly. For example, `MM` is month while `mm` is minute; `HH` is 24-hour clock while `hh` is 12-hour clock and typically requires AM/PM information. Wrong casing can produce incorrect data or parsing errors.

`@JsonFormat` on `LocalDateTime` specifies how local components are presented. Its `timezone` attribute cannot turn `LocalDateTime` into a zoned type; if you need an offset or zone in JSON, use a Java type that carries that information.

## 10. Do Not Attach `Z` or an Offset to `LocalDateTime` Without Meaning

The following strings have different meanings:

```text
2026-11-12T14:30:00
2026-11-12T14:30:00Z
2026-11-12T14:30:00+07:00
```

- The first string is a local date and time, with no offset.
- The second string explicitly indicates a UTC point in time.
- The third string explicitly indicates a point in time with offset UTC+7.

Do not append `Z` to a `LocalDateTime` string just to make it look like a timestamp. `Z` is the UTC marker, meaning an instant convention already applies. If the original data lacked that information, adding `Z` invents a new meaning and can cause other systems to misinterpret it.

Similarly, do not use `LocalDateTime` to read a string with an offset and drop the offset if the offset matters to business logic. Deserialize into `OffsetDateTime` or `Instant` per the contract.

## 11. Converting `LocalDateTime` to an Instant Requires `ZoneId`

A `LocalDateTime` only becomes an instant when combined with a timezone. For example:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime local = LocalDateTime.of(2026, 11, 12, 14, 30);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant instant = local.atZone(zone).toInstant();
```

The timezone must come from business logic or known metadata, such as the branch's, appointment's, or user's zone. Do not default to `ZoneId.systemDefault()` for data that needs consistency across developer machines, servers, and deployment environments.

If you need to send the resolved point in time back to another system, you can write an `Instant` or `OffsetDateTime`:

```java
import java.time.OffsetDateTime;

OffsetDateTime offsetDateTime = local.atZone(zone).toOffsetDateTime();
```

The JSON of `OffsetDateTime` can carry the offset, e.g., `2026-11-12T14:30:00+07:00`; the JSON of `Instant` is typically represented in UTC with `Z`. These are more appropriate types when the contract needs a specific point in time.

## 12. Local Time and DST Rules

In timezones that observe daylight saving time (DST), a `LocalDateTime` can fall into:

- **A non-existent time:** the clock springs forward, skipping a local time interval.
- **A repeated time:** the clock falls back, causing a local time interval to occur twice with two different offsets.

In those cases, `LocalDateTime` alone is not enough to determine a unique instant. When calling `local.atZone(zone)`, Java applies `ZonedDateTime`'s default resolution rules for overlapped or missing intervals. If appointments, transactions, or operational schedules require a specific policy, the application should inspect `ZoneRules` and require the user or business policy to resolve the ambiguity.

Example checking valid offsets at a local date-time:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.zone.ZoneRules;
import java.time.ZoneOffset;
import java.util.List;

LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);
ZoneId zone = ZoneId.of("America/New_York");
ZoneRules rules = zone.getRules();

List<ZoneOffset> validOffsets = rules.getValidOffsets(local);

if (validOffsets.isEmpty()) {
    // Local time falls inside the gap skipped during DST transition.
} else if (validOffsets.size() > 1) {
    // Local time occurs twice; an offset must be chosen per policy.
} else {
    // Exactly one valid offset exists.
}
```

Not every timezone has DST. For example, `Asia/Ho_Chi_Minh` does not currently observe DST in standard schedules, yet storing the zone ID is still good practice if business logic needs long-term local rules rather than assuming a permanently fixed offset.

## 13. Distinguishing `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`

| Type | Example | What information does it carry? | When to use |
|---|---|---|---|
| `LocalDateTime` | `2026-11-12T14:30:00` | Local date and time, no zone/offset | Wall-clock time when zone is managed separately or instant is not yet needed |
| `OffsetDateTime` | `2026-11-12T14:30:00+07:00` | Date/time and specific offset | APIs needing to represent a point in time with an offset |
| `ZonedDateTime` | Date/time with `Asia/Ho_Chi_Minh` | Date/time, zone ID, and timezone rules | Local schedules that must follow a region's rules |
| `Instant` | `2026-11-12T07:30:00Z` | An absolute point in time | Audits, event timestamps, creation/update times |

An offset like `+07:00` is not the same as a `ZoneId` like `Asia/Ho_Chi_Minh`. An offset is the difference at one point in time; a zone ID represents a set of rules that can change historically or in the future. If you need to reproduce local schedules across multiple years, a zone ID generally carries fuller meaning.

## 14. Common Mistakes When Handling Local Date/Time

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Jackson does not support `LocalDate`/`LocalDateTime` | Missing `jackson-datatype-jsr310` or `JavaTimeModule` not registered | Add the right module version and register it on the mapper |
| Date-time JSON becomes an array | `WRITE_DATES_AS_TIMESTAMPS` is enabled | Disable the feature if the contract requires strings |
| String with `Z` fails to read into `LocalDateTime` | Input has an offset but target has none | Use `OffsetDateTime`/`Instant` or handle the offset explicitly |
| Hours shift after converting to timestamp | Attached system default zone or converted local time without zone | Determine `ZoneId` from business logic and convert explicitly |
| Birth date shifts by one day in another system | Turned `LocalDate` into an instant in one zone and read in another | Keep birth dates as `LocalDate` across the entire contract |
| Appointment time is not uniquely determined | Local time falls in a DST overlap/gap | Use zone rules and an ambiguity-handling policy |
| Pattern parses month/minute wrongly | Confused `MM` with `mm`, `HH` with `hh` | Check the pattern and test both reading and writing |
| Data missing fractional seconds is rejected | Pattern or contract requires exact precision | Agree on precision and formatter; do not silently truncate without rules |

## 15. Testing Representation and Round-Trip

You should test JSON output and reading it back under the same contract. Example with JUnit 5:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JavaTimeJsonTest {
    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    @Test
    void writesLocalDateAsIsoDate() throws Exception {
        String json = mapper.writeValueAsString(LocalDate.of(2026, 11, 12));
        assertEquals("\"2026-11-12\"", json);
    }

    @Test
    void writesLocalTimeAsIsoTime() throws Exception {
        String json = mapper.writeValueAsString(LocalTime.of(14, 30));
        assertEquals("\"14:30:00\"", json);
    }

    @Test
    void writesLocalDateTimeWithoutInventingZone() throws Exception {
        LocalDateTime value = LocalDateTime.of(2026, 11, 12, 14, 30);
        String json = mapper.writeValueAsString(value);

        assertEquals("\"2026-11-12T14:30:00\"", json);
        assertEquals(value, mapper.readValue(json, LocalDateTime.class));
    }
}
```

The tests above assume the Java Time module's default ISO formatters and the string configuration shown. If the API uses a custom pattern, verify the exact expected string. Beyond round-trips, include tests for null, missing values, fractional seconds, and inputs with offsets to ensure the application does not silently drop information.

## 16. Rules for Choosing Types and Designing JSON

| Business Requirement | Java Type to Consider | Common JSON |
|---|---|---|
| Birth date, invoice date, holiday | `LocalDate` | `"2026-11-12"` |
| Opening hours or daily recurring time | `LocalTime` | `"08:30:00"` |
| Local date and time without an attached zone | `LocalDateTime` | `"2026-11-12T14:30:00"` |
| Absolute event timestamp | `Instant` | `"2026-11-12T07:30:00Z"` |
| Date and time with known offset | `OffsetDateTime` | `"2026-11-12T14:30:00+07:00"` |
| Schedule tied to regional rules | `ZonedDateTime` and zone ID | Date/time with zone/offset per contract |

When designing an API, explicitly specify:

- Whether date/time strings use ISO format or a custom pattern.
- Whether fractional seconds are allowed and the maximum precision.
- Whether the value is a local date, local time, or an instant.
- If it is a local schedule, where the zone ID comes from and how DST is handled.
- If the client sends an offset, whether the server preserves the offset or normalizes to UTC.

Do not pick a Java type merely because it can deserialize a JSON string. Choose the type that accurately reflects the business data to avoid losing information or inventing a point in time that did not exist in the original data.

## 17. Conclusion

`LocalDate`, `LocalTime`, and `LocalDateTime` represent a date, a time, and a local date-time respectively; none of the three contains a timezone or UTC offset. With Jackson 2.x, register `JavaTimeModule` to handle them and disable `WRITE_DATES_AS_TIMESTAMPS` if the API requires ISO strings. Use `@JsonFormat` when the contract needs a custom pattern, but do not treat a pattern as a way to add a zone to a local type. When you need to determine an instant, combine the local date-time with a known `ZoneId` or use `Instant`/`OffsetDateTime`/`ZonedDateTime` from the start.
