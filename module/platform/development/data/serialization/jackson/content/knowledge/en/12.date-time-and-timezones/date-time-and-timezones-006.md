# Configuring Patterns, Locale, and Timezone with JsonFormat

Dates and times are among the data types most prone to distortion when exchanged between systems. The same point in time can be displayed in multiple timezones; month and day-of-week names depend on locale; and date-time strings can use many different format patterns. If two sides do not agree on these rules, data can be syntactically readable yet carry different meanings.

Jackson provides the @JsonFormat annotation to describe how a Java property or type is represented in JSON. This annotation can declare a format pattern, locale, timezone, and JSON shape. For date-time types, @JsonFormat specifies how input strings must be parsed and in what format Java values are written to JSON.

The three attributes pattern, locale, and timezone solve three different problems:

- **pattern** specifies the text structure, such as day/month/year or year-month-day.
- **locale** specifies the language and cultural conventions used for month names, day-of-week names, AM/PM, and certain formatting symbols.
- **timezone** specifies the timezone used when interpreting or displaying a point in time that has time-of-day information.

These three attributes should not be treated as a single setting. A right pattern with the wrong locale can prevent month names from being parsed; a right timezone on a Java type that does not represent a timezone cannot invent an absolute point in time on its own.

## 1. Role of @JsonFormat

@JsonFormat belongs to the com.fasterxml.jackson.annotation package. It gives Jackson additional metadata on how to serialize and deserialize a property or data type.

For example, an API requires birth dates to be transmitted in day/month/year format:

~~~java
import com.fasterxml.jackson.annotation.JsonFormat;
import java.time.LocalDate;

public class PersonRequest {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd/MM/uuuu"
    )
    private LocalDate birthday;

    public LocalDate getBirthday() {
        return birthday;
    }

    public void setBirthday(LocalDate birthday) {
        this.birthday = birthday;
    }
}
~~~

JSON:

~~~json
{
  "birthday": "17/06/1998"
}
~~~

When reading, Jackson uses the dd/MM/uuuu pattern to build a LocalDate. When writing, Jackson uses the same pattern to output the date as the corresponding string.

The annotation can be placed on a field, getter, setter, creator parameter, or at the class level depending on the case. Placing it directly on the property usually makes its scope clearest, especially when date-time fields in the same DTO have different formats.

## 2. Main Attributes of JsonFormat

Common attributes:

| Attribute | Purpose |
|---|---|
| pattern | Format pattern used to read or write the value |
| locale | Locale used when parsing or generating language-dependent text components |
| timezone | Timezone used for data types with point-in-time semantics |
| shape | JSON shape, such as STRING, NUMBER, or another structure supported by the type |
| with | Enables one or more JsonFormat.Feature flags |
| without | Disables one or more JsonFormat.Feature flags |
| lenient | Controls leniency when parsing data in supporting deserializers |

For date-time use cases, pattern, locale, timezone, and shape are the most important attributes. Additional features should only be enabled when the data contract requires the corresponding behavior and the serializer/deserializer type supports them.

Full configuration example:

~~~java
@JsonFormat(
    shape = JsonFormat.Shape.STRING,
    pattern = "dd MMMM uuuu",
    locale = "vi-VN",
    timezone = "Asia/Ho_Chi_Minh"
)
private Date displayDate;
~~~

This example describes a date as a string containing a month name in the Vietnamese locale and Vietnam timezone. The exact effect of timezone also depends on the Java type: Date represents an absolute point in time, whereas LocalDate represents only a calendar date.

## 3. What Is a Pattern?

A pattern is a sequence of symbols indicating the position and display style of each date-time component. Pattern symbols depend on the formatting API Jackson uses for the target Java type.

Here is a key point to notice:

- For legacy date-time types like java.util.Date, Jackson typically uses DateFormat, commonly SimpleDateFormat. Patterns follow SimpleDateFormat rules.
- For java.time types such as LocalDate, LocalDateTime, Instant, and OffsetDateTime when using JavaTimeModule, patterns are processed according to DateTimeFormatter rules.

The two pattern systems share many similar symbols, but they are not completely equivalent. Do not copy patterns from SimpleDateFormat to DateTimeFormatter without verifying each symbol's meaning.

### Common Symbols in DateTimeFormatter

| Symbol | Meaning | Example |
|---|---|---|
| uuuu | Calendar year (proleptic year) | 2026 |
| yyyy | Year-of-era | 2026 |
| MM | Two-digit numeric month | 06 |
| MMM | Abbreviated month name by locale | Jun |
| MMMM | Full month name by locale | June |
| dd | Day of month | 17 |
| EEE | Abbreviated day-of-week name | Wed |
| EEEE | Full day-of-week name | Wednesday |
| HH | Hour in 24-hour clock | 16 |
| hh | Hour in 12-hour clock | 04 |
| mm | Minute | 32 |
| ss | Second | 08 |
| SSS | Millisecond fraction | 125 |
| XXX | ISO-formatted UTC offset | +07:00 |
| VV | Timezone region ID | Asia/Ho_Chi_Minh |
| a | AM/PM marker by locale | PM |

Uppercase and lowercase letters have different meanings. MM is month, mm is minute. HH is hours 00–23, whereas hh is hours 01–12. Confusing these symbols can cause output data to look valid while carrying the wrong value.

Fixed literal characters must be enclosed in single quotes. For example:

~~~java
@JsonFormat(pattern = "uuuu-MM-dd'T'HH:mm:ssXXX")
private OffsetDateTime createdAt;
~~~

The T character in an ISO-8601 string is a fixed separator, not a data field. Single quotes tell DateTimeFormatter that it is a literal.

### Why Usually Prefer uuuu for java.time?

In DateTimeFormatter, yyyy represents year-of-era, whereas uuuu represents proleptic year. For ordinary calendar dates in the current era, both patterns usually yield the same result. However, uuuu avoids certain strict parsing situations where year-of-era lacks era information.

For java.util.Date and SimpleDateFormat, use yyyy to represent the year; the meaning of symbol u in SimpleDateFormat differs from DateTimeFormatter. Therefore, pattern examples must be chosen according to the actual Java type.

## 4. Formatting LocalDate

LocalDate represents a calendar date, containing no time, offset, or timezone. Examples such as birth dates, invoice issue dates, or holidays are usually suited to LocalDate.

~~~java
public class EmployeeRequest {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd/MM/uuuu"
    )
    private LocalDate startDate;

    public LocalDate getStartDate() {
        return startDate;
    }

    public void setStartDate(LocalDate startDate) {
        this.startDate = startDate;
    }
}
~~~

JSON:

~~~json
{
  "startDate": "05/01/2026"
}
~~~

LocalDate does not represent a point on the timeline. Setting timezone = "Asia/Ho_Chi_Minh" on LocalDate does not turn that date into an instant in Vietnam time. If the contract transmits only a calendar date, there is no need to add a timezone.

If an API transmits dates in standard ISO format yyyy-MM-dd, you can declare:

~~~java
@JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "uuuu-MM-dd")
private LocalDate dueDate;
~~~

For public APIs, the ISO format yyyy-MM-dd is usually easier to exchange and less locale-dependent than formats with slashes or month names.

## 5. Formatting LocalTime and LocalDateTime

LocalTime represents time of day, with no date or timezone. LocalDateTime combines a date with a local time but still does not identify an absolute point in time.

LocalTime example:

~~~java
public class OpeningHours {
    @JsonFormat(pattern = "HH:mm:ss", shape = JsonFormat.Shape.STRING)
    private LocalTime opensAt;

    @JsonFormat(pattern = "HH:mm:ss", shape = JsonFormat.Shape.STRING)
    private LocalTime closesAt;

    // Getters and setters
}
~~~

JSON:

~~~json
{
  "opensAt": "08:30:00",
  "closesAt": "17:45:00"
}
~~~

LocalDateTime example:

~~~java
public class Appointment {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd/MM/uuuu HH:mm:ss"
    )
    private LocalDateTime scheduledAt;

    // Getters and setters
}
~~~

JSON:

~~~json
{
  "scheduledAt": "17/06/2026 09:30:00"
}
~~~

LocalDateTime contains no offset or timezone region. The string 09:30 could be 09:30 in Hanoi, Paris, or another location. If a message needs to identify an absolute point in time, use Instant or OffsetDateTime and include the offset/timezone in the contract.

Do not use timezone in @JsonFormat as a way of attaching a timezone to LocalDateTime. When converting LocalDateTime to a real point in time, the application must know the business timezone and perform an explicit conversion using ZoneId.

## 6. Formatting Instant and OffsetDateTime

Instant represents a point on the UTC timeline. OffsetDateTime represents a date and time along with a UTC offset, such as +07:00.

For Instant, you can format as an ISO string with an offset:

~~~java
public record AuditEvent(
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "uuuu-MM-dd'T'HH:mm:ssXXX",
        timezone = "UTC"
    )
    Instant occurredAt
) {}
~~~

JSON can be:

~~~json
{
  "occurredAt": "2026-11-12T09:32:00Z"
}
~~~

Instant does not store the sender's original timezone; it stores only the absolute point in time. When displaying the same Instant in another timezone, the hour and offset change while the point in time does not.

For OffsetDateTime:

~~~java
public record Meeting(
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "uuuu-MM-dd'T'HH:mm:ssXXX"
    )
    OffsetDateTime startsAt
) {}
~~~

JSON:

~~~json
{
  "startsAt": "2026-11-12T16:30:00+07:00"
}
~~~

OffsetDateTime retains the specific offset in the Java value. However, Jackson configuration can adjust date-time values to the context timezone during deserialization. If the application needs to keep the offset from JSON, check DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE and configure it appropriately for the Jackson version in use.

Example disabling context timezone adjustment on the mapper:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
    .build();
~~~

When this feature is disabled, Jackson does not adjust supported values to the context timezone while reading. Verify separately with your project's data types and Jackson version; Instant always represents the same point in time, while offset matters only for types that retain an offset like OffsetDateTime.

## 7. Timezone in JsonFormat

The timezone attribute accepts a timezone name or identifier compatible with Java TimeZone. Prefer region names from the IANA timezone database:

- UTC
- Asia/Ho_Chi_Minh
- Asia/Tokyo
- Europe/Paris
- America/New_York

Example:

~~~java
public class LegacyEvent {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd/MM/uuuu HH:mm:ss",
        timezone = "Asia/Ho_Chi_Minh"
    )
    private Date happenedAt;

    // Getters and setters
}
~~~

For java.util.Date, the value is an instant. When writing, Jackson converts the instant to local time in the timezone and formats the string. When reading, the date-time string is interpreted in the declared timezone to recreate the instant.

For example, the same instant can be displayed as:

| Timezone | Local Time String |
|---|---|
| UTC | 2026-11-12 09:00:00 |
| Asia/Ho_Chi_Minh | 2026-11-12 16:00:00 |
| Asia/Tokyo | 2026-11-12 18:00:00 |

The strings differ, yet they represent the same point in time. If timezone is omitted from the contract and only a local time string is transmitted, the receiver may interpret the instant incorrectly.

Avoid ambiguous abbreviations such as CST, IST, or PST when full region names can be used. One abbreviation can stand for multiple regions or multiple offsets. IANA region names capture a location's historical and DST rules.

## 8. ObjectMapper Default Timezone vs. Timezone in JsonFormat

If an annotation does not specify a timezone, Jackson may use the default timezone in the mapper configuration or context. You can set the default timezone when building the mapper:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();

mapper.setTimeZone(TimeZone.getTimeZone("Asia/Ho_Chi_Minh"));
~~~

For legacy types like Date, the mapper's default timezone affects how values are interpreted/displayed when no more specific timezone is given. For java.time, behavior also depends on the temporal type and serializer/deserializer.

When a property has @JsonFormat(timezone = "UTC"), the property-level configuration specifies a dedicated timezone for that property. It can differ from the mapper's default timezone.

Organize your policy as follows:

- Set the mapper's default timezone to the application's general convention if truly needed.
- Use timezone in @JsonFormat when a field has a distinct contract.
- For points in time exchanged between systems, prefer Instant or OffsetDateTime and express UTC/offset explicitly.
- Do not rely on the default timezone of the host machine running the application, since development machines, servers, and containers can differ.

## 9. Locale in JsonFormat

Locale governs the language and text formatting conventions. It is especially important when the pattern contains month names or day-of-week names.

Example:

~~~java
public class ReportRequest {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd MMMM uuuu",
        locale = "vi-VN"
    )
    private LocalDate reportDate;

    // Getters and setters
}
~~~

With the Vietnamese locale, month names are formatted according to Vietnamese language rules supported by the JDK locale provider. With the en-US locale, the same pattern produces English month names.

Example declaring an English locale:

~~~java
@JsonFormat(
    pattern = "dd MMMM uuuu",
    locale = "en-US",
    shape = JsonFormat.Shape.STRING
)
private LocalDate reportDate;
~~~

Locale is not a timezone. Changing locale does not alter the instant or offset. It only changes how linguistic/cultural components are rendered.

For API contracts that must stay stable across environments, prefer numeric ISO formats like uuuu-MM-dd. If month names are mandatory, declare the locale explicitly instead of relying on the machine's default locale.

## 10. Patterns with Month Names and Day-of-Week Names

When using MMM or MMMM, Jackson needs an appropriate locale to parse or generate month names:

~~~java
public class LocalizedDate {
    @JsonFormat(
        pattern = "EEEE, dd MMMM uuuu",
        locale = "vi-VN",
        shape = JsonFormat.Shape.STRING
    )
    private LocalDate date;

    // Getters and setters
}
~~~

The pattern contains:

- EEEE: full day-of-week name.
- dd: day of month.
- MMMM: full month name.
- uuuu: year.

If locale is en-US, the output uses English day/month names. If locale is vi-VN, the output uses the JDK's Vietnamese locale data.

Supported locales and the exact spelling of month names can depend on the JDK version and locale data provider. Therefore, if text strings form an exchange contract with a partner, maintain fixtures testing the output on the deployment runtime.

## 11. Combining Pattern, Locale, and Timezone

All three attributes can be used together:

~~~java
public class LegacyReport {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "EEEE, dd MMMM uuuu HH:mm:ss",
        locale = "vi-VN",
        timezone = "Asia/Ho_Chi_Minh"
    )
    private Date generatedAt;

    // Getters and setters
}
~~~

For Date, Jackson has an instant and can convert that instant to Vietnam time before formatting. The Vietnamese locale controls weekday/month names. The pattern determines the order and display style of the components.

Illustrative JSON:

~~~json
{
  "generatedAt": "Thứ Năm, 12 tháng 11 2026 16:30:00"
}
~~~

Actual strings can depend on JDK locale data. Do not rely on illustrative examples to assume exact punctuation or month name spelling; verify output on the actual runtime.

For LocalDateTime, timezone cannot automatically convert an instant because the type has no timezone. Locale and pattern can still be used for formatting, but avoid assuming that merely adding timezone to the annotation establishes a global point in time.

## 12. Shape Controls JSON Structure

JsonFormat.Shape describes the desired JSON shape. Some values:

| Shape | Meaning |
|---|---|
| ANY | Let Jackson choose the default shape |
| NATURAL | Use the type's natural representation if supported |
| SCALAR | Represent as a scalar |
| STRING | Represent as a JSON string |
| NUMBER | Represent as a JSON number |
| NUMBER_INT | Represent as an integer |
| NUMBER_FLOAT | Represent as a floating-point number |
| ARRAY | Represent as a JSON array if supported by the type |
| OBJECT | Represent as a JSON object if supported by the type |

For date-time fields exchanged over an API, STRING is usually easier to read and less dependent on timestamp settings:

~~~java
@JsonFormat(
    shape = JsonFormat.Shape.STRING,
    pattern = "uuuu-MM-dd"
)
private LocalDate date;
~~~

If using NUMBER for dates and times, the contract must define the timestamp unit and reference point. Some Jackson configurations use milliseconds, while some java.time types may use seconds and nanoseconds depending on features. Do not use NUMBER merely because it is shorter.

Shape does not replace pattern. Pattern formats string content; shape determines whether JSON contains a string, number, or another structure.

## 13. Formatting java.util.Date and SimpleDateFormat

Legacy systems may still use java.util.Date or Calendar. Jackson handles these types using DateFormat, typically SimpleDateFormat when a pattern is used.

Example:

~~~java
public class LegacyInvoice {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd HH:mm:ss",
        timezone = "Asia/Ho_Chi_Minh",
        locale = "vi-VN"
    )
    private Date issuedAt;

    // Getters and setters
}
~~~

Common SimpleDateFormat pattern symbols:

| Symbol | Meaning |
|---|---|
| yyyy | Year |
| MM | Month |
| dd | Day |
| HH | Hour 00–23 |
| hh | Hour 01–12 |
| mm | Minute |
| ss | Second |
| SSS | Millisecond |
| XXX | ISO 8601 offset |
| z | Timezone name or abbreviation per formatter |

As with DateTimeFormatter, MM is month and mm is minute. SimpleDateFormat patterns are not completely identical to DateTimeFormatter; for instance, symbol u in SimpleDateFormat represents day number of week, not proleptic year.

For new systems, if the model fits, consider java.time. Types such as Instant, LocalDate, LocalDateTime, and OffsetDateTime express date-time semantics much more clearly than Date, which stores only milliseconds since epoch.

## 14. Registering JavaTimeModule

The java.time types require a support module in Jackson Databind. You can register JavaTimeModule:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

Disabling WRITE_DATES_AS_TIMESTAMPS generally directs Java Time types toward string representations instead of default numeric or array structures. If a property has @JsonFormat(shape = STRING), the annotation explicitly requires a string for that property.

Ensure the jackson-datatype-jsr310 dependency matches the version of Jackson Databind in use. Do not mix different versions of Jackson modules within the same application.

Model example:

~~~java
public record Booking(
    @JsonFormat(pattern = "dd/MM/uuuu")
    LocalDate date,

    @JsonFormat(pattern = "HH:mm")
    LocalTime time,

    @JsonFormat(
        pattern = "uuuu-MM-dd'T'HH:mm:ssXXX",
        timezone = "UTC"
    )
    Instant createdAt
) {}
~~~

The three properties carry three distinct meanings: calendar date, local time, and absolute point in time. Formatting is also specified individually per type.

## 15. Global Configuration vs. Property-Level Configuration

@JsonFormat is typically used when a property needs a specific format. If the entire application shares a common convention, you can configure at the ObjectMapper level.

Example with Date:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.setTimeZone(TimeZone.getTimeZone("UTC"));
mapper.setDateFormat(
    new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSXXX", Locale.ROOT)
);
~~~

For java.time, register JavaTimeModule and configure the relevant features:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

When a property has @JsonFormat, the property-level metadata can supply a more specific pattern, locale, or timezone than the default configuration. Exact behavior also depends on that type's serializer/deserializer and the Jackson version.

Use global configuration for shared conventions, and @JsonFormat for explicit property-level exceptions. Avoid setting a single global pattern if different APIs have different date-time contracts.

## 16. Mapper Default Locale

Jackson can use a default locale configured on the mapper when an annotation does not specify one. You can set the mapper's locale:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.setLocale(Locale.forLanguageTag("vi-VN"));
~~~

This locale serves as the default for operations on the mapper that require a locale. A property with @JsonFormat(locale = "en-US") can specify a dedicated locale for that field.

Do not rely on the host machine's Locale.getDefault() if the contract needs to be stable. The default locale can differ across developer machines, CI runners, containers, or servers. Declare the locale in annotations or mapper configuration.

## 17. Mapper Default Timezone

You can set the default timezone using setTimeZone:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.setTimeZone(TimeZone.getTimeZone("UTC"));
~~~

For types like Date, the default timezone affects how Jackson formats or interprets dates and times when the property does not declare its own timezone.

If you want to use Vietnam's timezone:

~~~java
mapper.setTimeZone(
    TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
);
~~~

In distributed applications, UTC is usually a convenient choice for storing and exchanging points in time. At the presentation layer, the application can convert instants to the user's timezone. If the API contract specifies a different offset or timezone, represent it explicitly in JSON.

Do not change the mapper's default timezone on a per-request basis. ObjectMapper should be completely configured before being shared across multiple threads. If an operation requires a distinct policy, use a separate mapper or appropriate read/write configuration without mutating the shared mapper at runtime.

## 18. Timezone and the Semantics of Each Java Type

Not all date-time types use timezones in the same way:

| Java Type | Contains timezone/offset? | Meaning |
|---|---|---|
| LocalDate | No | Calendar date |
| LocalTime | No | Local time |
| LocalDateTime | No | Local date and time |
| OffsetTime | Has offset | Time of day with offset |
| OffsetDateTime | Has offset | Date and time with offset |
| ZonedDateTime | Has ZoneId | Date and time in a timezone region |
| Instant | Stores no timezone, represents UTC point in time | An absolute point on the timeline |
| java.util.Date | Stores no timezone, represents point in time | An instant in epoch milliseconds |

Timezone is directly meaningful when converting an instant to local time or interpreting a local time as an instant. For LocalDate and LocalTime, there is insufficient information to perform that conversion.

For example, 2026-11-12T09:00:00Z and 2026-11-12T16:00:00+07:00 are the same point in time. However, LocalDateTime 2026-11-12T16:00:00 by itself does not reveal where that time applies.

## 19. Daylight Saving Time and Ambiguous Local Times

Some timezone regions have daylight saving time (DST) rules. When clocks transition to summer time, the following can happen:

- A local time interval does not exist when the clock jumps forward.
- A local time interval occurs twice when the clock falls back.

LocalDateTime does not store a ZoneId or offset, so it cannot distinguish these cases on its own. When handling appointments in a location with DST, combine LocalDateTime with ZoneId and define rules for handling non-existent or repeated times.

Java example:

~~~java
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);
ZoneId zone = ZoneId.of("Europe/Paris");

List<ZoneOffset> validOffsets = zone.getRules().getValidOffsets(local);
~~~

The list of valid offsets can have:

- Zero elements: the local time does not exist due to DST.
- One element: the local time uniquely determines an offset.
- Two elements: the local time occurs twice during a DST transition.

When the contract needs to identify an exact point in time, sending Instant or OffsetDateTime is usually clearer than sending only LocalDateTime. If business logic needs a local schedule, also send the timezone ID such as Europe/Paris.

## 20. Distinguishing Timezone and Offset

An offset is a fixed difference from UTC at one point in time, e.g., +07:00. A ZoneId is a region identifier with historical rules that can change over time, e.g., Europe/Paris.

| Value | Kind | Characteristics |
|---|---|---|
| +07:00 | Offset | Represents only UTC difference |
| Z | UTC offset | Offset equal to 0 |
| Asia/Ho_Chi_Minh | ZoneId | Timezone rules of a region |
| Europe/Paris | ZoneId | Timezone rules that may change with DST schedule |

OffsetDateTime retains the offset but not the full region identity. ZonedDateTime retains the ZoneId. If the application needs to reproduce a location's historical rules, ZoneId matters more than a standalone offset.

In JSON, pattern XXX can write an offset. Pattern VV can write a ZoneId with DateTimeFormatter. Not every serializer supports every pattern identically; test the specific temporal type.

## 21. Effect of ADJUST_DATES_TO_CONTEXT_TIME_ZONE

DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE controls whether certain date-time types with a timezone/offset are adjusted to the context timezone when reading.

This is noteworthy for OffsetDateTime and ZonedDateTime. If the application wants to preserve the offset or zone received from JSON, inspect this feature and the mapper's default timezone policy.

Example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
    .build();
~~~

If the application wants to normalize all points in time to UTC, you can intentionally convert to Instant in the business layer. Avoid accidentally losing the offset just because the mapper has a default timezone different from the offset in JSON.

This feature does not give LocalDateTime a timezone. It is meaningful only for types and deserializers that support context timezone adjustment.

## 22. Reading and Writing the Same Property with Different Patterns

@JsonFormat normally describes the same format for both directions. If the contract requires different read and write patterns, you can use custom serializers/deserializers or split input and output DTOs.

For example, an API accepts dates formatted as dd/MM/uuuu but always returns ISO uuuu-MM-dd. You can create two DTOs:

~~~java
public record DateRequest(
    @JsonFormat(pattern = "dd/MM/uuuu")
    LocalDate date
) {}

public record DateResponse(
    @JsonFormat(pattern = "uuuu-MM-dd")
    LocalDate date
) {}
~~~

This clarifies the separate contracts of request and response. If using the same type for both directions and requiring different parser/serializer logic, custom serializers and deserializers can provide distinct behavior:

~~~java
@JsonDeserialize(using = CustomDateDeserializer.class)
@JsonSerialize(using = CustomDateSerializer.class)
private LocalDate date;
~~~

The custom deserializer is responsible for parsing input; the custom serializer is responsible for writing output. When using custom handlers, do not assume all @JsonFormat metadata will be applied automatically like the default serializer; the handler must read or implement the desired configuration itself.

## 23. JsonFormat with Enums Having Locale-Dependent Text Values

JsonFormat is not exclusively for dates and times. It can also adjust how certain other types are represented, depending on the serializer. For enums, shape can affect whether they are represented as strings or numbers in supported cases.

However, do not use locale to implicitly translate exchanged enum codes. Enum codes in an API should be stable, such as PENDING, PAID, or CANCELLED, or an explicit wire value defined using @JsonValue/@JsonCreator.

Locale is appropriate for user-facing display. Wire values are appropriate for inter-system communication. Mixing both purposes can give the same status multiple spellings across languages and break compatibility.

## 24. Common Errors When Configuring JsonFormat

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Date parsing fails | Pattern does not match input string | Compare pattern and actual JSON strictly |
| Month and minute are swapped | Used mm instead of MM or vice versa | MM is month, mm is minute |
| Hours are off by several hours | Incorrect default timezone or annotation timezone | Use explicit timezone ID and check Java type |
| LocalDateTime treated as an instant | Used a non-zoned type for data needing an absolute point in time | Use Instant or OffsetDateTime |
| Month names are in the wrong language | Default locale differs from expected | Declare locale explicitly |
| Input offset gets altered | Mapper adjusts to context timezone | Check ADJUST_DATES_TO_CONTEXT_TIME_ZONE |
| Date is written as a number | Shape or timestamp feature | Use Shape.STRING and configure appropriate module |
| Pattern works for Date but fails for LocalDate | Differences between SimpleDateFormat and DateTimeFormatter | Choose pattern matching the formatting API |
| CI outputs different month names than local machine | Different locale data/JDK | Pin locale and test on deployment runtime |
| Point in time interpreted differently by two systems | String lacks offset/timezone | Include UTC/offset or ZoneId in the contract |

## 25. Comprehensive Example with Multiple Date-Time Types

A DTO can contain multiple date-time types with different meanings:

~~~java
import com.fasterxml.jackson.annotation.JsonFormat;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;

public record ScheduleResponse(

    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd/MM/uuuu"
    )
    LocalDate serviceDate,

    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "HH:mm"
    )
    LocalTime localStartTime,

    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "dd/MM/uuuu HH:mm:ss"
    )
    LocalDateTime localScheduledAt,

    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "uuuu-MM-dd'T'HH:mm:ssXXX"
    )
    OffsetDateTime confirmedAt,

    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "uuuu-MM-dd'T'HH:mm:ssXXX",
        timezone = "UTC"
    )
    Instant createdAt
) {}
~~~

Mapper configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
    .build();
~~~

Illustrative JSON:

~~~json
{
  "serviceDate": "12/11/2026",
  "localStartTime": "08:30",
  "localScheduledAt": "12/11/2026 08:30:00",
  "confirmedAt": "2026-11-12T08:30:00+07:00",
  "createdAt": "2026-11-12T01:30:00Z"
}
~~~

Meaning:

- serviceDate is a calendar date, with no timezone.
- localStartTime is a local time, with no date or timezone.
- localScheduledAt is a local date and time; if an instant must be determined, the contract must also supply the timezone region.
- confirmedAt is a point in time with offset +07:00.
- createdAt is an instant represented in UTC.

Naming properties and choosing semantically accurate Java types is more important than merely picking a pattern. Patterns shape how values are presented; Java types express whether the data is a calendar date, a local time, or an absolute point in time.

## 26. Testing Serialization and Deserialization

When adding @JsonFormat, test both directions. Example:

~~~java
class DateFormatTest {

    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

    @Test
    void readsAndWritesLocalDateWithExpectedPattern() throws Exception {
        DateRequest request = mapper.readValue(
            "{\"date\":\"17/06/2026\"}",
            DateRequest.class
        );

        assertEquals(
            LocalDate.of(2026, 6, 17),
            request.date()
        );

        String json = mapper.writeValueAsString(request);
        JsonNode node = mapper.readTree(json);
        assertEquals("17/06/2026", node.get("date").asText());
    }
}
~~~

With timezones, test the instant value rather than just comparing strings:

~~~java
Instant expected = Instant.parse("2026-11-12T09:00:00Z");
Date value = new Date(expected.toEpochMilli());

String json = mapper.writeValueAsString(new LegacyEvent(value));
LegacyEvent restored = mapper.readValue(json, LegacyEvent.class);

assertEquals(value.toInstant(), restored.getHappenedAt().toInstant());
~~~

This test example assumes LegacyEvent uses Date and the @JsonFormat pattern/timezone from earlier sections. If the pattern has only local time and no offset, the timezone in the annotation is crucial for reading back the same instant.

Include tests for:

- Valid dates and non-existent dates such as 31/02.
- Leap years.
- Strings with locale-specific month names.
- Times with offsets different from UTC.
- Offsets preserved or normalized according to the chosen policy.
- Missing values, null, and empty strings.
- Points in time near DST boundaries in DST-observing regions.
- JSON written and read back on the JDK/Jackson versions used in deployment.

## 27. Date-Time Contract Design Principles

When designing a date-time field for an API, decide in order:

1. Identify the meaning: calendar date, local time, local date-time, or absolute point in time.
2. Choose the Java type reflecting that meaning: LocalDate, LocalTime, LocalDateTime, OffsetDateTime, ZonedDateTime, or Instant.
3. Choose the JSON representation: ISO string, custom pattern, offset, or timezone ID.
4. Choose a pattern matching the formatter used by the Java type.
5. Declare locale if the pattern contains month/day names or language-dependent symbols.
6. Declare timezone if the data represents a point in time that needs interpretation/display in a specific region.
7. Configure JavaTimeModule and required global features.
8. Test both directions using sample data from the real contract.

Some practical rules:

- Prefer ISO-8601 for inter-system APIs.
- Use UTC or explicit offsets for absolute points in time.
- Use LocalDate for calendar dates such as birthdays, effective dates, or billing dates.
- Do not attach artificial timezones to LocalDateTime.
- Use a fixed locale if textual month/day names are mandatory.
- Use IANA timezone IDs instead of ambiguous abbreviations.
- Do not change timezone/locale settings on a shared ObjectMapper per request.
- Do not assume SimpleDateFormat and DateTimeFormatter patterns are identical.

## 28. Summary

@JsonFormat helps describe how a Java value is read from and written to JSON. Pattern shapes the string, locale controls language-dependent textual components, timezone controls interpretation or display of points in time, and shape determines the structural JSON form.

To configure correctly, understand the Java type in use. LocalDate and LocalTime have no timezone; LocalDateTime is a local time with no resolved instant; OffsetDateTime has an offset; Instant is an absolute point in time. No single pattern can substitute for these semantic differences.

When the date-time contract is clearly defined and Jackson is configured accordingly, data can be exchanged consistently across systems regardless of the runtime environment's default locale or timezone.
