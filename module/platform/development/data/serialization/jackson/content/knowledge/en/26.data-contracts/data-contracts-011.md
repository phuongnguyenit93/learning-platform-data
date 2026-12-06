# Versioning Time Formats and Numeric Representations

Time and numbers are two data categories that easily cause compatibility bugs when an API evolves. A timestamp might be an ISO-8601 string, epoch seconds, or epoch milliseconds. A monetary amount might be a JSON number, a decimal string, or an integer in minor units. These representations look equivalent at a glance, yet consumers can parse them into different types, lose precision, or misinterpret units.

With Jackson, define the JSON contract first and then configure Java types, serializers/deserializers, and mappers to match that contract. Never let wire formats depend implicitly on a Jackson version's defaults or an undocumented runtime option.

This lesson focuses on choosing time types, timestamp formats, timezones, numeric precision, Jackson configuration, and how to evolve contracts without breaking existing consumers.

## 1. Wire Formats Are Part of the Data Contract

The same point in time can be represented in several ways:

~~~json
{
  "createdAt": "2026-11-12T10:15:30Z",
  "createdAtEpochSeconds": 1794478530,
  "createdAtEpochMillis": 1794478530000
}
~~~

All three fields can represent the same instant, yet consumers need to know:

- Is the value a string or a number?
- If numeric, is the unit seconds, milliseconds, or nanoseconds?
- Is the time expressed in UTC or with a local offset?
- Is there a fractional part representing milli/micro/nanoseconds?
- Does the consumer need to preserve the timezone/region, or only an instant on the timeline?

Changing from string to number, switching epoch milliseconds to epoch seconds, or dropping offsets from timestamps can all be breaking changes. Treat field names, JSON types, units, timezones, and precision as part of the API schema.

## 2. Choosing the Right Java Time Type

Jackson supports `java.time` types through the Java Time module. First, pick the Java type based on business meaning:

| Java Type | Meaning | Example Representation |
|---|---|---|
| `LocalDate` | Calendar date, no time of day or timezone | `2026-11-12` |
| `LocalTime` | Time of day, no date or timezone | `09:30:00` |
| `LocalDateTime` | Local date and time, does not identify an instant | `2026-11-12T09:30:00` |
| `OffsetDateTime` | Date and time with a UTC offset | `2026-11-12T17:30:00+07:00` |
| `ZonedDateTime` | Date and time tied to a ZoneId and timezone rules | `2026-11-12T17:30:00+07:00[Asia/Ho_Chi_Minh]` |
| `Instant` | A point on the UTC timeline | `2026-11-12T10:30:00Z` |
| `Duration` | Time span in seconds/nanoseconds | Not a calendar date-time |
| `Period` | Time span in calendar years/months/days | Not a fixed number of seconds |

Do not use `LocalDateTime` for system-wide event timestamps when an exact instant must be identified. For example, `2026-11-12T09:30:00` does not tell whether it is 09:30 in Ho Chi Minh City, London, or UTC.

For record creation timestamps, transaction timestamps, or event logs, `Instant` is usually the right choice. If you need to keep the sender's offset, use `OffsetDateTime`. If business logic depends on regional rules such as schedules in a specific city, store a `ZoneId` or `ZonedDateTime`.

## 3. Distinguishing Instant, Offset, and Timezone

These three concepts are related but not interchangeable:

- **Instant:** a unique point on the timeline, commonly exchanged in UTC.
- **Offset:** a fixed shift from UTC at that moment, such as `+07:00`.
- **ZoneId:** a timezone region name such as `Asia/Ho_Chi_Minh`, carrying historical and future transition rules.

Example:

~~~text
2026-11-12T17:30:00+07:00
2026-11-12T10:30:00Z
~~~

Both strings represent the same instant.

However, offset `+07:00` does not mean the instant belongs to `Asia/Ho_Chi_Minh`. Multiple regions can share the same offset at one point in time while having different historical or future rules.

When scheduling a future local event—such as "09:00 in Paris on March 15"—store the local date-time together with the ZoneId. Do not store only the current offset, because daylight saving time rules can shift.

For events that already occurred, store `Instant` and, if needed for audit purposes, also retain the original zone/offset supplied by the sender.

## 4. Using ISO-8601 or RFC 3339 for APIs

For JSON APIs, ISO-8601/RFC 3339 timestamp strings are usually clearer and less ambiguous than unitless epoch numbers.

Example:

~~~json
{
  "eventDate": "2026-11-12",
  "localStart": "2026-11-12T09:30:00",
  "occurredAt": "2026-11-12T10:30:00Z",
  "clientTime": "2026-11-12T17:30:00+07:00"
}
~~~

Usable conventions:

- `LocalDate`: `YYYY-MM-DD`.
- `Instant`: UTC with trailing `Z`.
- `OffsetDateTime`: date-time with offset `+HH:MM` or `-HH:MM`.
- Avoid offset-less local date-time strings if the field actually represents an instant.

RFC 3339 is an ISO-8601 timestamp profile for Internet protocols. In OpenAPI/JSON Schema, timestamp fields are typically described as `type: string, format: date-time`; calendar dates as `type: string, format: date`. Publish precision and timezone rules alongside the schema, since writing `date-time` alone does not capture all business requirements.

## 5. Registering JavaTimeModule

Jackson Databind requires the Java Time module to support `java.time` types:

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

When `WRITE_DATES_AS_TIMESTAMPS` is disabled, supported date-time types are normally written as strings using their corresponding formatters. This is helpful for JSON contracts using ISO-8601.

You can also register via `ObjectMapper.registerModule(new JavaTimeModule())` when constructing the mapper conventionally.

In framework applications, inspect the actual mapper configured by the framework. Do not create a separate ObjectMapper inside a service solely to parse timestamps when the production mapper already configures other modules, naming strategies, or custom serializers.

## 6. Watch Out for WRITE_DATES_AS_TIMESTAMPS

When `SerializationFeature.WRITE_DATES_AS_TIMESTAMPS` is enabled, the Java Time module can write many time types as numbers or numeric structures.

For example, `LocalDateTime` may be written as an array of date-time components instead of a string:

~~~json
[2026, 11, 12, 9, 30, 0]
~~~

This is valid JSON, yet incompatible with consumers expecting an RFC 3339 string.

For `Instant`, numeric timestamps also depend on nanosecond/millisecond settings. Therefore, do not let a mapper-wide feature dictate wire formats without contract tests.

For API stability, configure explicitly:

~~~java
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Then test the actual output for every important date-time type. If a legacy field requires a numeric timestamp, handle it per property or DTO rather than enabling numeric timestamps globally for all fields.

## 7. Epoch Seconds and Epoch Milliseconds

If a contract mandates epoch numbers, make the unit clear in field names or documentation:

~~~json
{
  "createdAtEpochSeconds": 1794479400,
  "createdAtEpochMillis": 1794479400000
}
~~~

Do not use generic names like `createdAt: 1794479400` if consumers cannot tell the unit.

The Jackson Java Time module has two key features:

- `SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`: when writing numeric timestamps, controls whether nanosecond or millisecond precision is used depending on type and serializer.
- `DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS`: controls how numeric timestamps are interpreted on read.

For instant types, when nanosecond mode is enabled, timestamps may be represented as seconds with a fractional part. When disabled, numeric values are represented/interpreted in milliseconds. Defaults and details can vary by Java Time type and module version; pin behavior explicitly on the mapper and test it.

Changing units without renaming the field is a breaking change. For example, if a consumer expects milliseconds and the server starts sending seconds, the resulting time shifts by a factor of 1,000.

When manual conversion is needed:

~~~java
Instant fromSeconds = Instant.ofEpochSecond(epochSeconds);
Instant fromMillis = Instant.ofEpochMilli(epochMillis);

long seconds = instant.getEpochSecond();
long millis = instant.toEpochMilli();
~~~

Avoid multiplying or dividing timestamps by constants across scattered places. Keep conversions at the boundary and use variable/field names that reflect the unit.

## 8. Time Precision: Seconds, Milliseconds, Microseconds, and Nanoseconds

`Instant` carries nanosecond precision in Java's model:

~~~java
Instant instant = Instant.parse("2026-11-12T10:30:00.123456789Z");
~~~

However, underlying systems may store only milliseconds or microseconds. If you serialize 9 fractional digits while the database retains 3, round-trips will not preserve the exact value.

Align across the stack:

- The precision the source can generate.
- The precision the database can store.
- The precision the JSON API emits.
- Truncation vs. rounding rules when reducing precision.

For example, if an API supports only milliseconds, normalize before writing:

~~~java
Instant normalized = instant.truncatedTo(ChronoUnit.MILLIS);
~~~

Do not round automatically if business rules call for truncation; the two produce different results near second boundaries.

If consumers use JavaScript `Date`, precision is typically capped at milliseconds. Sending nanoseconds can cause those consumers to discard extra sub-millisecond digits when parsing. Publish precision clearly so clients do not assume all digits are preserved.

## 9. Using @JsonFormat for Property-Specific Formats

When a legacy API requires a custom pattern, use `@JsonFormat` on the property:

~~~java
import com.fasterxml.jackson.annotation.JsonFormat;
import java.time.LocalDate;

public class ReportRequest {
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "dd-MM-uuuu")
    private LocalDate reportDate;

    public LocalDate getReportDate() {
        return reportDate;
    }

    public void setReportDate(LocalDate reportDate) {
        this.reportDate = reportDate;
    }
}
~~~

JSON:

~~~json
{
  "reportDate": "12-11-2026"
}
~~~

Use `uuuu` when strict proleptic year parsing is needed with `DateTimeFormatter`; pattern `yyyy` represents year-of-era and has different semantics in strict parsing.

For timestamps with offsets, the pattern must preserve the offset. Define custom patterns only when the contract truly demands them; standard ISO formatters are generally easier to interoperate with.

Never attach an arbitrary timezone to `LocalDateTime`. That type does not represent an instant and carries no offset. If a timezone is needed, switch the type to `OffsetDateTime`/`ZonedDateTime` or pass a separate ZoneId and convert per business rules.

## 10. DST and Local Schedules

A local wall-clock time may not exist or may occur twice during daylight saving time transitions in certain regions.

For example, in regions observing DST:

- Clocks spring forward from 01:59 to 03:00: certain local times do not exist.
- Clocks fall back from 02:00 to 01:00: certain local times occur twice.

A `LocalDateTime` such as `2026-10-25T02:30` may be insufficient to pinpoint an instant if that timezone has an overlap at that time.

For appointments or recurring schedules:

~~~java
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);
ZoneId zone = ZoneId.of("Europe/Paris");

List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);
~~~

- Zero valid offsets: the local time falls inside a DST gap.
- One valid offset: the instant is uniquely determined.
- Two valid offsets: the local time falls inside a DST overlap and an offset must be chosen by policy.

Explicitly decide whether the system rejects non-existent times, shifts to the next valid time, or applies another rule. For repeated times, decide whether to pick the earlier or later occurrence. Never let this behavior depend implicitly on `atZone()`.

## 11. Numeric Representations: JSON Number, String, or Integer Minor Units?

JSON has a single syntactic number type, yet clients may map it into different numeric types.

Examples of the same value:

~~~json
{
  "amount": 1250.50,
  "amountText": "1250.50",
  "amountMinorUnits": 125050
}
~~~

Options:

| Representation | Advantage | Risk / Trade-off |
|---|---|---|
| Decimal JSON number | Readable, compatible with Java BigDecimal | Some clients parse into binary floating point and lose precision |
| Decimal string | Preserves exact digits and scale per string convention | Consumers must parse; schema must document format |
| Integer minor units | Avoids decimal rounding in monetary math | Must know currency scale and unit; not all currencies have 2 decimal places |
| Large integer JSON number | Compact and convenient with BigInteger | Runtimes like JavaScript cannot represent all large integers accurately |

For money, choose one representation and explicitly publish currency, scale, and rounding mode. Do not assume every currency has two decimal places.

## 12. Differences Between BigDecimal and Double

`BigDecimal` represents decimals using precision and scale, suited for money and measurements requiring exact decimal representation. `double` uses binary floating point, so many decimal fractions cannot be represented exactly.

Example:

~~~java
BigDecimal exact = new BigDecimal("0.1");
double approximate = 0.1;
~~~

Never construct BigDecimal from a double when exact decimal values are required:

~~~java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal safe = new BigDecimal("0.1");
~~~

`unsafe` holds the rounded binary floating-point approximation of the double. Use String or `BigDecimal.valueOf(double)` if you must start from a double, though monetary data should ingest decimals directly from controlled inputs.

When deserializing a JSON number into a `BigDecimal` field, Jackson can read the exact decimal digits from the number content. When deserializing into `Double`, binary floating-point precision applies.

## 13. Configuring BigDecimal for Untyped Data

If the DTO declares explicitly:

~~~java
private BigDecimal amount;
~~~

Jackson knows the target type and deserializes into BigDecimal.

However, for generic types such as `Object`, `Map<String, Object>`, or certain tree model cases, Jackson must pick a Java type for numbers lacking a specific target type.

You can configure:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
    .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
    .build();
~~~

- `USE_BIG_DECIMAL_FOR_FLOATS`: uses BigDecimal for floating-point numbers in untyped deserialization.
- `USE_BIG_INTEGER_FOR_INTS`: uses BigInteger for integers in untyped deserialization.

These two features do not automatically alter fields explicitly declared as Float, Double, or Integer. They primarily affect numbers without a concrete target type.

When reading data into `JsonNode`, how numeric nodes are built is also influenced by corresponding configuration and Jackson version. When decimal precision must be preserved in trees, enable and test `USE_BIG_DECIMAL_FOR_FLOATS` on the mapper reading the tree.

## 14. BigDecimal Plain vs. Scientific Notation Output

A `BigDecimal` can have a representation in scientific notation:

~~~java
BigDecimal value = new BigDecimal("1E+3");
~~~

JSON numbers allow exponents, so `1E+3` is a valid JSON number mathematically equal to 1000. Yet some consumers or contracts expect plain form:

~~~json
1000
~~~

Jackson Core provides `WRITE_BIGDECIMAL_AS_PLAIN` (in newer versions configurable via `StreamWriteFeature.WRITE_BIGDECIMAL_AS_PLAIN`) to emit BigDecimal without exponents.

Example using the version-appropriate Core API:

~~~java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamWriteFeature.WRITE_BIGDECIMAL_AS_PLAIN)
    .build();

ObjectMapper mapper = JsonMapper.builder(factory)
    .build();
~~~

Verify the exact API/feature name against your Jackson Core version. If the contract requires an exact decimal string with a fixed digit count, format it into a String per business rules instead of relying solely on plain-number output.

Plain notation does not automatically enforce scale. `1.0`, `1.00`, and `1` share the same numeric value yet can carry different scale semantics in a contract. If scale matters, specify the exact number of fractional digits and test the output.

## 15. Large Integers and JavaScript Limits

JavaScript `Number` uses IEEE-754 double precision. Contiguous integers are exact only up to:

~~~text
9007199254740991
~~~

This is `Number.MAX_SAFE_INTEGER`. If an API sends IDs, account numbers, or counters exceeding this limit as JSON numbers, JavaScript consumers can round and alter the value.

Example:

~~~json
{
  "accountId": 9007199254740993
}
~~~

A consumer parsing this into a JavaScript Number may fail to retain the exact original integer.

For large identifiers, strings are usually safer:

~~~json
{
  "accountId": "9007199254740993"
}
~~~

Do not use numeric types merely because a value consists of digits. If no arithmetic is performed and it serves solely as an identifier, String is usually the better representation.

In Java:

- `int`: 32-bit integer.
- `long`: 64-bit integer.
- `BigInteger`: arbitrary-precision integer.

Java types can retain exact values internally, yet that does not guarantee external consumers can do the same if the wire type is JSON number.

## 16. Coercion: Should Numbers Sent as Strings Be Accepted?

Some payloads may send:

~~~json
{
  "quantity": "42"
}
~~~

while the DTO declares:

~~~java
private int quantity;
~~~

Jackson has coercion rules that permit or reject conversions between strings and numbers depending on configuration, target type, and version. Never rely on implicit coercion as part of an API contract.

If the schema requires a JSON number, send:

~~~json
{
  "quantity": 42
}
~~~

If the schema requires a decimal string, declare a String field and parse it with controlled logic. For APIs needing strict typing, configure coercion/validation explicitly and test:

- Numbers sent as Strings.
- Empty or whitespace-only Strings.
- Decimals sent for integer fields.
- Integers exceeding target type bounds.
- Booleans or nulls sent for numeric fields.
- Exponent notation such as `1.25e3`.

A payload that parses successfully does not necessarily comply with the contract.

## 17. NaN and Infinity Are Not Standard JSON Numbers

IEEE-754 defines `NaN`, `Infinity`, and `-Infinity`. Standard JSON does not define them as valid numbers.

If an application uses Float/Double, validate values before serialization:

~~~java
if (!Double.isFinite(measurement)) {
    throw new IllegalArgumentException("measurement must be finite");
}
~~~

Do not rely on settings allowing non-numeric values to be written as special tokens or strings. If you must represent the absence of a measurement, use null or a separate status field per schema.

## 18. Versioning Time and Numeric Contracts

An API should establish a clear compatibility policy.

### 18.1. Changes that are usually compatible

- Adding a new optional field that older consumers can ignore.
- Expanding an enum when consumers have a safe unknown-value policy.
- Adding metadata fields without altering the meaning of existing fields.
- Increasing timestamp fractional length when consumers accept ISO-8601 flexibly and the contract permits higher precision.

Even additive changes must be checked against consumers with strict unknown-property policies or strict schema validators.

### 18.2. Changes that are usually breaking

- Changing timestamp strings into epoch numbers.
- Changing epoch milliseconds into epoch seconds.
- Dropping timezone/offset from an instant field.
- Changing monetary fields from JSON numbers to strings.
- Changing integer to decimal or vice versa.
- Changing units, such as milliseconds to microseconds.
- Reducing precision in a way that drops data consumers rely on.
- Changing null meanings, defaults, or rounding modes.

Never silently reuse the same field name with a new type or unit.

### 18.3. Strategy of adding a new field

When changing representation, keep the old field during a transition window and add a new field whose name communicates its semantics:

~~~json
{
  "createdAtEpochMillis": 1794479400000,
  "createdAt": "2026-11-12T10:30:00Z",
  "amount": "1250.50",
  "currency": "USD"
}
~~~

Documentation must specify which field is canonical, which is deprecated, when support ends, and the rule when both appear together.

Do not let clients send conflicting values in both fields while the server silently picks one arbitrarily. If both are present, verify they represent the same value or reject the payload.

## 19. Testing the Contract with ObjectMapper

Test serialization and deserialization separately. Do not rely solely on round-tripping objects because a serializer and deserializer sharing the same flaw can still produce matching internal results.

Example with Instant:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

import java.time.Instant;

class TimestampContractTest {
    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

    @Test
    void writesCanonicalUtcTimestamp() throws Exception {
        Instant instant = Instant.parse("2026-11-12T10:30:00Z");

        String json = mapper.writeValueAsString(instant);

        assertEquals("\"2026-11-12T10:30:00Z\"", json);
    }

    @Test
    void readsTimestampWithOffsetAsInstant() throws Exception {
        Instant instant = mapper.readValue(
            "\"2026-11-12T17:30:00+07:00\"",
            Instant.class
        );

        assertEquals(
            Instant.parse("2026-11-12T10:30:00Z"),
            instant
        );
    }
}
~~~

Testing with offsets confirms that timestamps with different offsets representing the same instant normalize cleanly onto the UTC timeline.

For monetary amounts:

~~~java
BigDecimal amount = new BigDecimal("1250.50");
String json = mapper.writeValueAsString(amount);

BigDecimal decoded = mapper.readValue(json, BigDecimal.class);

assertEquals(0, amount.compareTo(decoded));
~~~

If scale is part of the contract, also assert `scale()` or `equals()`. `compareTo()` compares numeric value, whereas `BigDecimal.equals()` checks scale as well.

Include contract tests for:

- UTC timestamps, positive offsets, and negative offsets.
- Timestamps missing offsets if disallowed by the API.
- Second/millisecond/nanosecond precision.
- Epoch seconds and milliseconds if supported.
- Calendar dates and local date-times.
- DST gaps/overlaps for local schedules.
- Decimal exponents, trailing zeros, and very large numbers.
- Integers exceeding 32/64-bit bounds.
- JSON numbers vs. numeric strings.
- NaN/Infinity and null.

## 20. Documenting the Schema

OpenAPI/JSON Schema should capture both JSON types and semantics.

Example:

~~~yaml
properties:
  occurredAt:
    type: string
    format: date-time
    description: Timestamp RFC 3339, normalized to UTC, precision milliseconds.
    example: "2026-11-12T10:30:00.123Z"

  amount:
    type: string
    pattern: '^-?[0-9]+(\\.[0-9]{2})?$'
    description: Decimal amount with exactly two fractional digits.

  accountId:
    type: string
    description: Identifier; do not parse as a floating-point number.
~~~

If amount is a JSON number, declare `type: number` along with precision/scale as supported by your schema tooling. JSON Schema `number` alone does not guarantee consumers use exact decimal arithmetic.

The schema should clearly state:

- Whether timezone/offset is required.
- Whether timestamps normalize to UTC or keep the original offset.
- Maximum precision and truncation/rounding rules.
- Epoch units if numbers are used.
- Currency and scale for monetary values.
- Integer ranges and limits.
- Whether numeric strings are accepted.
- Null, missing, and default semantics.

## 21. Checklist When Changing Time Formats or Numeric Representations

Before releasing a new API version, answer:

1. Does the Java type reflect the actual business meaning?
2. Is the JSON type string, number, or integer?
3. Does the timestamp carry a timezone/offset? If not, is it truly a local wall-clock time?
4. Do numeric timestamps use seconds, milliseconds, or another unit?
5. Is time precision seconds, milliseconds, microseconds, or nanoseconds?
6. Must decimals preserve scale or only numeric value?
7. Could JavaScript consumers lose precision on large integers?
8. Are exponent notation or numeric strings accepted?
9. Do null and missing fields carry distinct semantics?
10. Does the production mapper match test module/feature settings?
11. Does the change break older consumers or schema validators?
12. Are a migration/deprecation window and contract tests in place?

## 22. Key Takeaways

- Time formats and numbers are part of the JSON contract: type, unit, timezone, precision, and scale must all be published.
- Use `Instant` for timeline instants; use `LocalDate` for calendar dates and `LocalDateTime` only when an exact instant is not needed.
- Distinguish UTC instants, offsets, and ZoneIds; an offset does not replace regional timezone rules.
- Prefer ISO-8601/RFC 3339 strings for API timestamps and configure `JavaTimeModule` and `WRITE_DATES_AS_TIMESTAMPS` explicitly.
- Epoch seconds and milliseconds are not interchangeable; name fields clearly and test units.
- Align time precision across APIs, databases, and consumers.
- Use `BigDecimal` for exact decimals; avoid constructing it from double when decimal precision matters.
- `USE_BIG_DECIMAL_FOR_FLOATS` and `USE_BIG_INTEGER_FOR_INTS` control untyped numbers; they do not change explicitly typed fields.
- Large JSON numbers can lose precision in JavaScript consumers; large identifiers should usually be Strings.
- Changing JSON types, units, timezone semantics, or precision is usually a breaking change; add new fields and deprecate old ones on a schedule.
- Test JSON output independently of round-trips and document schemas for consumers.
