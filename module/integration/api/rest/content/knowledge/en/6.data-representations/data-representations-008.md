# Time, Timezones, Standard Formats, and Measurement Units

In a REST API, a value is only useful when client and server agree on its exact meaning. The string `2026-11-17T09:00:00` does not say what instant in global time it denotes; the number `1500` does not say whether it means grams, kilograms, or milliseconds. Syntactically valid JSON can still produce an ambiguous data contract.

This lesson belongs to the **Data Representations** chapter of the `INTEGRATION_API_REST` module. The focus is designing resource representations so time and measured quantities have unambiguous meaning, can be described in OpenAPI, validated at the HTTP boundary, and handled consistently in Java/Spring or equivalent stacks. These choices also affect filtering, pagination, caching, idempotency, and client error responses.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish instants, calendar dates, local wall-clock times, scheduled appointments, and durations.
- Choose timestamp representations with offsets and understand when a timezone ID must also be stored.
- Specify formats, precision, normalization rules, and bounds in API contracts.
- Design time filters and measured values with explicit units.
- Use `java.time` types, `BigDecimal`, and `Clock` in their proper roles.
- Identify scenarios that must be tested at the communication boundary.

## 2. Determine meaning before choosing a data type

Do not start with "is this field a string or a number?". Ask "what does this value represent in the business domain?".

| Concept | Example in a resource | Suggested JSON representation | Suitable Java type |
| --- | --- | --- | --- |
| An instant on the timeline | When the server received a measurement | `"2026-11-17T02:00:00.123Z"` | `Instant` |
| Calendar date without time of day | Birth date, holiday | `"2000-05-20"` | `LocalDate` |
| Wall-clock time without a date | Opening hours | `"08:30:00"` | `LocalTime` |
| Local date-time without offset | User-selected appointment slot | `"2026-11-20T09:00:00"` | `LocalDateTime` |
| Date-time with UTC offset | Data received from a partner | `"2026-11-17T09:00:00+07:00"` | `OffsetDateTime` |
| Date-time bound to timezone rules | Event occurring at a location | Local date-time and `timeZone` | `ZonedDateTime`, `ZoneId` |
| Elapsed length of time | Timeout, processing duration | `1500` in field `timeoutMs` | `Duration` |
| Calendar-based span | One-month renewal | `{"months": 1}` per custom contract | `Period` |

These types express distinct concepts in the [`java.time` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/package-summary.html). Choosing the right type prevents treating a birth date as a timestamp or a local wall-clock time as an absolute instant.

### 2.1. A birth date is not UTC midnight

For a birth date, the appropriate representation is:

```json
{
  "birthDate": "2000-05-20"
}
```

If turned into `2000-05-20T00:00:00Z`, clients at a negative UTC offset may display the previous day. The bug appears because the API turned a calendar date into an instant. Do not attach time-of-day and timezone to data that has neither.

Conversely, `createdAt`, `receivedAt`, or `paidAt` usually need an absolute instant so distributed systems can reconcile events.

### 2.2. Occurrence time and ingestion time are two different fields

A device may lose connectivity and send data late:

```json
{
  "measuredAt": "2026-11-17T02:00:00.000Z",
  "receivedAt": "2026-11-17T02:05:10.000Z"
}
```

`measuredAt` is reported by the device; `receivedAt` is assigned by the server upon receipt. Client-supplied time must be checked against lateness and clock-skew policies. It does not become trustworthy evidence merely by using a standard format.

If the domain requires exact ingestion ordering, add a server-managed sequence or version mechanism. Two events can share the same timestamp, and clocks across machines can drift.

## 3. UTC, offsets, and timezones

### 3.1. Two different strings can represent the same instant

These two values denote the same instant:

```text
2026-11-17T09:00:00+07:00
2026-11-17T02:00:00Z
```

`+07:00` expresses the offset from UTC; converting to UTC subtracts seven hours. Never strip the offset and append `Z` to the original clock reading.

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime supplied =
        OffsetDateTime.parse("2026-11-17T09:00:00+07:00");
Instant instant = supplied.toInstant();

System.out.println(instant); // 2026-11-17T02:00:00Z
```

For fields representing a past event, the API can accept valid offsets and return results normalized to UTC. If the original offset has business significance or is needed for auditing, store it in a separate field per the contract.

### 3.2. An offset does not contain timezone rules

`+07:00` is an offset. `Asia/Ho_Chi_Minh` is a timezone identifier containing rules for converting between local time and instants. A standalone offset carries no historical or daylight-saving transition rules for a region.

Appointment example:

```json
{
  "localStart": "2026-11-20T09:00:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

This pair expresses the intent "9 a.m. at the chosen location." When processing, the server looks up the rules of `timeZone` to resolve the corresponding instant. Never guess the timezone from UI language, IP address, or the JVM's default timezone.

Avoid abbreviations like `CST` in public contracts because they are ambiguous. Use zone identifiers supported by the system and validate values at the API boundary.

### 3.3. Future schedules need a policy when rules change

Two requirements differ:

- A global event with a fixed instant: keep `Instant` constant, vary display per viewer timezone.
- A schedule recurring at 9 a.m. local time: store local time and timezone ID as the primary intent; define how instants are recomputed if timezone rules change.

For recurring schedules, store the recurrence rule, timezone, and policy for nonexistent or ambiguous local times. Storing only the first occurrence's offset is insufficient for computing future occurrences. Systems may cache computed instants for querying, while stating which value is the source of truth.

### 3.4. A local time may not map to a unique instant

In regions observing daylight saving time, a wall-clock time can:

- Map to a single instant under normal conditions.
- Not exist at all when clocks spring forward across a gap.
- Occur twice when clocks fall back across an overlap.

Do not let library defaults decide scheduling contracts silently. For instance, an API can reject nonexistent times and require clients to pick an offset when a time is ambiguous.

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public final class ScheduleResolver {
    private ScheduleResolver() {}

    public static Instant resolve(
            LocalDateTime local,
            String timeZone,
            ZoneOffset chosenOffset) {

        ZoneId zone = ZoneId.of(timeZone);
        List<ZoneOffset> valid = zone.getRules().getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException("LOCAL_TIME_DOES_NOT_EXIST");
        }
        if (chosenOffset != null && !valid.contains(chosenOffset)) {
            throw new IllegalArgumentException("OFFSET_NOT_VALID_FOR_ZONE");
        }
        if (valid.size() > 1 && chosenOffset == null) {
            throw new IllegalArgumentException("AMBIGUOUS_LOCAL_TIME");
        }

        ZoneOffset resolved = chosenOffset != null
                ? chosenOffset
                : valid.get(0);
        return local.toInstant(resolved);
    }
}
```

`getValidOffsets` distinguishes these cases; see [`ZoneRules` documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/zone/ZoneRules.html#getValidOffsets(java.time.LocalDateTime)). The example assumes `local` and `timeZone` have passed requiredness checks; invalid timezone IDs must also be mapped to input errors rather than `500`.

## 4. Choosing wire formats over HTTP

### 4.1. Specify a concrete rule set

[RFC 3339](https://www.rfc-editor.org/rfc/rfc3339.html#section-5.6) defines an Internet timestamp format as an ISO 8601 profile. For instant fields, the familiar form is date, `T`, time, and offset or `Z`.

Do not write only "per ISO 8601" and let each client choose a different variant. Specify accepted input forms and canonical output forms. In this lesson, the measurement API adopts its own policy:

| Property | Example API specification |
| --- | --- |
| Input format | Date-time string with seconds, uppercase `T`, uppercase `Z` or `±HH:mm` offset |
| Fractional seconds | Absent or 1 to 3 digits |
| Output format | UTC, always exactly 3 millisecond digits, ending in `Z` |
| Year | Four digits; both input year and normalized UTC year within `0000`–`9999` |
| Rejected inputs | Offsetless local time, `-00:00` offset, leap second `:60`, empty string |
| Nonexistent calendar dates/times | Reject; do not roll forward to the next date |

This is the input subset the API chooses to accept, not a claim that representations outside this table violate all date-time standards. Explicit bounds give client and server libraries predictable behavior.

```json
{
  "acceptedInput": "2026-11-17T09:00:00.12+07:00",
  "canonicalOutput": "2026-11-17T02:00:00.120Z"
}
```

Locale-formatted strings like `17/11/2026 09:00` belong in user interfaces, not as default service-to-service wire formats.

### 4.2. Precision is part of the contract

If clients send nanoseconds while the database keeps only milliseconds, the system must choose a policy: reject, truncate, or round. Publish the policy and apply it at one consistent point.

The example API rejects inputs with more than three fractional digits, even if extra trailing digits are zeros. For server-generated timestamps, the server truncates sub-millisecond parts before saving and returning. That ensures representations match persisted data accurately.

Never return nine fractional digits while silently storing only three. Clients may use the returned value for equality checks, filters, or signing and observe inconsistent results.

### 4.3. Epochs must publish unit and origin

If a system chooses numbers instead of date-time strings, name and document them clearly:

```json
{
  "occurredAtEpochMs": 1700000000000,
  "timeoutMs": 1500
}
```

These two numbers have different semantics: the first is milliseconds since the Unix epoch; the second is a wait duration. Do not share a vague description like "time in milliseconds" for both.

Seconds and milliseconds differ by a factor of a thousand. Never guess units from digit counts. In JavaScript ecosystems, integers beyond `2^53 - 1` cannot be represented accurately by `Number`; modern nanosecond epochs exceed this limit. When transferring large integers, consider decimal strings and document parsing rules.

Numeric timestamps do not automatically solve timezone, clock trustworthiness, or event uniqueness problems.

### 4.4. JSON timestamps differ from HTTP-date

HTTP defines its own date-time syntax for headers using `HTTP-date`. Example:

```http
Last-Modified: Tue, 17 Nov 2026 02:00:00 GMT
```

Do not put a JSON RFC 3339 string directly into `Last-Modified`. `Retry-After` can be an HTTP-date or a delay in seconds; document the exact form your API uses. These specifications appear in [RFC 9110 date/time formats](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.6.7) and [`Retry-After`](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

## 5. Distinguishing elapsed durations from calendar periods

### 5.1. Timeouts are not timestamps

A 1,500-millisecond timeout is an elapsed duration. It needs no timezone:

```json
{
  "timeoutMs": 1500,
  "retention": "PT15M"
}
```

`PT15M` here is defined by the contract as 15 minutes. If choosing duration strings, state which components are supported, whether negative values are allowed, and maximum bounds. Do not accept every ISO 8601 duration variant merely because simple examples parse.

An integer with a unit suffix often works well for timeouts. A duration string can be more readable across mixed time scales. Choose one consistent representation per field.

### 5.2. Twenty-four hours and one calendar day can differ

```java
import java.time.Duration;
import java.time.Period;
import java.time.ZonedDateTime;

ZonedDateTime afterElapsedTime = start.plus(Duration.ofHours(24));
ZonedDateTime afterCalendarDay = start.plus(Period.ofDays(1));
```

This snippet assumes `start` is a `ZonedDateTime`. The first addition represents 24 elapsed hours; the second represents one calendar day in that zone. Across a daylight saving transition, the two results can differ. Java also defines one day in [`Duration`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Duration.html) as 24 hours.

Similarly, "one month" is not a fixed number of seconds. For end-of-month renewals, define what target day is chosen when the next month lacks that day. This is a business rule to specify explicitly rather than deriving it accidentally from seconds conversion.

To measure execution time within one process, use a monotonic clock such as `System.nanoTime()` and take differences. Never expose `nanoTime()` over an API as a timestamp; it has no shared calendar epoch across systems.

## 6. Time filters and pagination

### 6.1. Use half-open intervals to tile adjacent ranges

For collection resources, you can design:

```http
GET /parcel-measurements?from=2026-11-17T00%3A00%3A00Z&to=2026-11-18T00%3A00%3A00Z
```

The convention `from <= measuredAt < to`, written `[from, to)`, places a record occurring exactly at `to` in the next interval. Adjacent intervals never duplicate boundary records.

In data queries, the pattern is:

```sql
WHERE measured_at >= :from
  AND measured_at < :to
```

The contract must state whether filtering targets `measuredAt` or `receivedAt`, whether both parameters are required, the maximum span allowed, and the error when `from >= to`. Avoid naming a filter `date` when it actually expects two instants.

When placing an offset containing `+` in a query string, let URI libraries encode the value; `+` must be transmitted as `%2B` if query decoders treat `+` as space.

### 6.2. "Data for a day" needs a business timezone

To fetch data for `2026-11-17` in `Asia/Ho_Chi_Minh`, compute the start of that day and the start of the next day in that timezone, then convert both bounds to `Instant`.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate day = LocalDate.parse("2026-11-17");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant from = day.atStartOfDay(businessZone).toInstant();
Instant to = day.plusDays(1).atStartOfDay(businessZone).toInstant();
```

In this example, the corresponding interval runs from `2026-11-16T17:00:00Z` to before `2026-11-17T17:00:00Z`. In zones with DST transitions, never assume every day is 24 hours long. `atStartOfDay` picks the first valid instant of the day per zone rules; if the domain requires special handling on transition days, specify it separately.

Avoid constructing `23:59:59.999` as end-of-day. That couples business logic to storage precision and drops records if resolution increases.

### 6.3. Timestamps are not unique pagination keys

If multiple measurements share `receivedAt`, filtering solely by `receivedAt > lastSeenTime` skips records matching the previous page's boundary timestamp. A composite ordering like `(receivedAt, id)` distinguishes records with equal timestamps:

```sql
ORDER BY received_at ASC, id ASC
```

Cursors must carry enough state to resume in the same order. This mechanism also needs a policy for late inserts or updates during pagination. Stable ordering does not by itself create a collection snapshot.

## 7. Representing measurement units

### 7.1. Never let a bare number stand alone

Ambiguous representation:

```json
{
  "mass": 1500,
  "length": 30,
  "temperature": 25
}
```

Two common designs place the unit in the field name or group value and unit in an object.

| Design | Example | When appropriate |
| --- | --- | --- |
| Fixed unit in field name | `"massG": 1500` | API uses a single unit and needs compact payloads |
| Quantity object | `"mass": {"value": "1.500", "unit": "kg"}` | Explicit units or conversion support required |

Even fixed units must be documented in the schema. With quantity objects, require both `value` and `unit`; never infer units from user preferences.

### 7.2. Use unit codes, separated from display labels

An API can define `kg`, `g`, `mm`, and `ms` as accepted, case-sensitive codes. UIs handle rendering "kilograms," "grams," or translated labels. Never use a string like `"1,5 kg"` as numeric data for computation.

Codes in this example are API-defined enums. If a system adopts an external standard code set, name the standard, version, and supported subset; do not call a custom enum an international standard.

When two units measure different physical dimensions, never convert them with a generic factor table alone. Converting grams to kilograms differs from converting liters to kilograms; the latter requires context such as density.

### 7.3. Pick a canonical unit for storage and responses

Suppose an API accepts `g` or `kg` and always returns `kg`:

```json
{
  "input": {"value": "1500", "unit": "g"},
  "output": {"value": "1.500", "unit": "kg"}
}
```

The contract must publish normalization, value bounds, and accepted precision. If original device-reported values must be kept, store them separately; never overwrite the meaning of the normalized field.

Avoid returning both `massKg` and `massG` if they could be updated independently. Two fields describing the same quantity drift out of sync easily. When multiple representations are needed, maintain one source value and server-derived views.

### 7.4. Conversions requiring dedicated rules

| Case | What to specify explicitly |
| --- | --- |
| Milliseconds and seconds | Conversion factor and policy when not evenly divisible |
| Kilograms and grams | Resolution, min/max bounds, and fractional digit count |
| Celsius and Kelvin | Offset addition, not just scaling |
| `MB` and `MiB` | If supported, state `MB = 1,000,000 bytes`, `MiB = 1,048,576 bytes` |
| Ratio and percentage | `0.15` is a 15% ratio; `15` can be percentage points if schema specifies |
| Measurement accuracy vs. display digits | Three fractional digits do not prove the sensor is accurate to that precision |

Field names like `progressRatio` or `progressPercent` reduce confusion. Their ranges differ too, such as `[0, 1]` versus `[0, 100]` when the domain defines progress within those bounds.

### 7.5. Decimals and rounding policy

Systems can pick minor-unit integers, JSON numbers, or decimal strings based on required precision and client capabilities.

The example below uses strings to preserve decimal representation and declares `value` as a numeric string rather than a JSON number:

```json
{
  "mass": {
    "value": "1.500",
    "unit": "kg"
  }
}
```

Example rules: decimal separator is a dot, no thousands separators, no scientific notation, no negative or zero values, and at most three fractional digits on input. After conversion, mass must be representable exactly to `0.001 kg` and not exceed `1000.000 kg`.

In Java, construct `BigDecimal` from strings when preserving exact decimal values. `new BigDecimal(0.1)` starts from a binary approximation. When changing scale, decide explicitly between rounding and rejecting; the example API chooses to reject if information would be lost.

Never use `0` as a sentinel for "not measured" when `0` is a valid measurement. If missing or unknown values are allowed, specify the difference between omitted field and `null`. Standard JSON also has no valid `NaN` or `Infinity` numeric literals to represent error states.

## 8. Complete REST contract for a measurement

Suppose `/parcel-measurements` stores parcel weighings. The request contains measurement timestamp and mass; the server assigns an identifier and receipt timestamp.

```http
POST /parcel-measurements HTTP/1.1
Content-Type: application/json

{
  "measuredAt": "2026-11-17T09:00:00.12+07:00",
  "mass": {
    "value": "1500",
    "unit": "g"
  }
}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Location: /parcel-measurements/pm-42
Content-Type: application/json

{
  "id": "pm-42",
  "measuredAt": "2026-11-17T02:00:00.120Z",
  "receivedAt": "2026-11-17T02:00:01.456Z",
  "mass": {
    "value": "1.500",
    "unit": "kg"
  }
}
```

Decisions to capture in the contract:

1. `measuredAt` comes from the measurement source; `receivedAt` is managed by the server.
2. The server normalizes timestamps to UTC milliseconds and mass to kilograms with three fractional digits.
3. Clients cannot dictate `id` or `receivedAt` in creation requests.
4. Beyond format checks, the server enforces policies against overly stale or future-skewed timestamps; exact thresholds are domain-defined.
5. Authentication and authorization determine who may submit measurements for which parcel. A valid timestamp and unit do not prove write permission.

Do not cram every HTTP concern into a single DTO. Keep payloads reflective of the resource; enforce authentication, authorization, and error mapping in their respective layers.

### 8.1. Errors should help clients correct data

A policy may return `400 Bad Request` for type or format mismatches, and `422 Unprocessable Content` when the request is understood yet values violate business rules. Classification must match the overall API contract rather than depending accidentally on where an exception is thrown. Code meanings are described in [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5).

The example below shows a post-conversion resolution error: `1.5 g` equals `0.0015 kg`, which cannot be represented at `0.001 kg` resolution.

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "MASS_RESOLUTION_NOT_SUPPORTED",
  "message": "Mass must be representable exactly to 0.001 kg.",
  "errors": [
    {
      "field": "mass.value",
      "code": "RESOLUTION_EXCEEDED"
    }
  ]
}
```

Stable error codes enable automated client handling; messages can be localized. Never return generic `"invalid data"` for all cases of missing offsets, invalid unit codes, and out-of-range values.

### 8.2. Idempotency and caching depend on representation

`1.500 kg` and `1500 g` may mean the same thing; two timestamps with different offsets can represent the same instant. When using idempotency keys, define how equivalent requests are detected: raw byte comparison or canonicalized data comparison. If comparing semantically, parse, validate, and normalize before comparing.

Never use timestamp or mass alone as an idempotency key. Two distinct valid measurements can share identical values. Idempotency keys require independent management per endpoint policy.

For caching, canonical representations avoid unnecessary differences across responses. If responses vary by client-chosen timezone or unit system, URLs or cache variance mechanisms must reflect that choice. Never alter JSON under the same cache key based on the server machine's timezone.

Even millisecond-precision `updatedAt` does not guarantee every update produces a distinct value. For concurrency control, use dedicated versions or ETags.

## 9. Describing in OpenAPI

The snippet below is a `components` section to embed in an OpenAPI 3.1 document; it is not a complete OpenAPI file. Schemas separate requests from responses because write and read directions can differ in units and precision.

```yaml
components:
  schemas:
    MeasurementTimestampInput:
      type: string
      format: date-time
      maxLength: 29
      pattern: '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,3})?(Z|[+-][0-9]{2}:[0-9]{2})$'
      description: >-
        Instant with offset; uppercase T/Z; at most 3 fractional digits.
        Rejects -00:00 and leap seconds. Date-time must exist;
        year before and after UTC normalization must be in 0000-9999.
      examples:
        - '2026-11-17T09:00:00.12+07:00'

    CanonicalTimestamp:
      type: string
      format: date-time
      pattern: '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$'
      description: UTC instant with exactly 3 millisecond digits.
      examples:
        - '2026-11-17T02:00:00.120Z'

    MassInput:
      type: object
      additionalProperties: false
      required: [value, unit]
      properties:
        value:
          type: string
          maxLength: 20
          pattern: '^(0|[1-9][0-9]*)(\.[0-9]{1,3})?$'
          description: >-
            Positive decimal string; no scientific notation, no grouping separators.
            After conversion must be in (0, 1000] kg and exact to 0.001 kg.
            Value 0 is invalid per business rules.
          examples: ['1500']
        unit:
          type: string
          enum: [g, kg]

    CanonicalMass:
      type: object
      additionalProperties: false
      required: [value, unit]
      properties:
        value:
          type: string
          pattern: '^(0|[1-9][0-9]*)\.[0-9]{3}$'
          description: Mass in (0, 1000] kg, exactly 3 fractional digits.
          examples: ['1.500']
        unit:
          type: string
          enum: [kg]

    ParcelMeasurementRequest:
      type: object
      additionalProperties: false
      required: [measuredAt, mass]
      properties:
        measuredAt:
          $ref: '#/components/schemas/MeasurementTimestampInput'
        mass:
          $ref: '#/components/schemas/MassInput'

    ParcelMeasurementResponse:
      type: object
      additionalProperties: false
      required: [id, measuredAt, receivedAt, mass]
      properties:
        id:
          type: string
        measuredAt:
          $ref: '#/components/schemas/CanonicalTimestamp'
        receivedAt:
          $ref: '#/components/schemas/CanonicalTimestamp'
        mass:
          $ref: '#/components/schemas/CanonicalMass'
```

`format` and `pattern` help express the contract yet do not replace all validation. Shape patterns do not know how many days February has, and unit conversions or timestamp comparisons require dedicated logic. Tooling support for validating `format` varies as well; the server must still enforce constraints itself. See [OpenAPI 3.1.1: Schema Object](https://spec.openapis.org/oas/v3.1.1.html#schema-object).

Because `value` is a string, do not attach `minimum` or `maximum` as though it were a JSON number expecting validators to enforce numeric bounds. This example documents bounds in prose and enforces them in business code.

## 10. Implementing boundary rules in Java

### 10.1. Parsing timestamps and normalizing measurements

The class below illustrates the formatting and normalization rules of the contract designed above. It targets JDK 17+ and has no dependency on the machine's default timezone.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.util.regex.Pattern;

public final class MeasurementValues {
    private static final Pattern TIMESTAMP_INPUT = Pattern.compile(
            "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            + "[0-9]{2}:[0-9]{2}:[0-9]{2}"
            + "(?:\\.[0-9]{1,3})?(?:Z|[+-][0-9]{2}:[0-9]{2})");

    private static final Pattern DECIMAL_INPUT = Pattern.compile(
            "(?:0|[1-9][0-9]*)(?:\\.[0-9]{1,3})?");

    private static final DateTimeFormatter UTC_MILLIS =
            new DateTimeFormatterBuilder().appendInstant(3).toFormatter();

    private static final BigDecimal MAX_MASS_KG =
            new BigDecimal("1000.000");

    private MeasurementValues() {}

    public static Instant parseTimestamp(String raw) {
        if (raw == null || raw.length() > 29
                || !TIMESTAMP_INPUT.matcher(raw).matches()
                || raw.endsWith("-00:00")) {
            throw new IllegalArgumentException("INVALID_TIMESTAMP_FORMAT");
        }

        try {
            // Parser verifies that date, time, and offset are actually valid.
            OffsetDateTime parsed = OffsetDateTime.parse(raw);
            Instant result = parsed.toInstant();
            requireFourDigitUtcYear(result);
            return result;
        } catch (DateTimeException ex) {
            throw new IllegalArgumentException("INVALID_TIMESTAMP_VALUE", ex);
        }
    }

    public static String formatTimestamp(Instant value) {
        requireFourDigitUtcYear(value);
        if (value.getNano() % 1_000_000 != 0) {
            throw new IllegalArgumentException("TIMESTAMP_NOT_MILLI_ALIGNED");
        }
        return UTC_MILLIS.format(value);
    }

    private static void requireFourDigitUtcYear(Instant value) {
        int year = value.atOffset(ZoneOffset.UTC).getYear();
        if (year < 0 || year > 9999) {
            throw new IllegalArgumentException("TIMESTAMP_OUT_OF_RANGE");
        }
    }

    public static BigDecimal massKg(String raw, String unit) {
        if (raw == null || raw.length() > 20
                || !DECIMAL_INPUT.matcher(raw).matches()) {
            throw new IllegalArgumentException("INVALID_MASS_FORMAT");
        }
        if (unit == null) {
            throw new IllegalArgumentException("MASS_UNIT_REQUIRED");
        }

        BigDecimal value = new BigDecimal(raw);
        BigDecimal kg = switch (unit) {
            case "kg" -> value;
            case "g" -> value.movePointLeft(3);
            default -> throw new IllegalArgumentException("UNSUPPORTED_MASS_UNIT");
        };

        if (kg.signum() <= 0 || kg.compareTo(MAX_MASS_KG) > 0) {
            throw new IllegalArgumentException("MASS_OUT_OF_RANGE");
        }
        try {
            return kg.setScale(3, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("MASS_RESOLUTION_NOT_SUPPORTED", ex);
        }
    }
}
```

Usage example:

```java
Instant measuredAt = MeasurementValues.parseTimestamp(
        "2026-11-17T09:00:00.12+07:00");
String wireTime = MeasurementValues.formatTimestamp(measuredAt);
String wireMass = MeasurementValues.massKg("1500", "g").toPlainString();

// wireTime = "2026-11-17T02:00:00.120Z"
// wireMass = "1.500"
```

This utility does not check the relationship between `measuredAt` and current time; that is a business policy requiring an injected time source. Error codes must also be mapped by the HTTP layer to appropriate responses rather than letting `IllegalArgumentException` turn into a server error.

When writing custom formatters, do not confuse `YYYY` with calendar year: `Y` in Java is week-based year, whereas `u` is year; this mistake causes bugs around year boundaries. Pattern letters and standard formatters are documented in [`DateTimeFormatter` documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html).

### 10.2. Injecting the clock into services

```java
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public final class MeasurementClock {
    private final Clock clock;

    public MeasurementClock(Clock clock) {
        this.clock = clock;
    }

    public Instant receivedAt() {
        return clock.instant().truncatedTo(ChronoUnit.MILLIS);
    }
}
```

Application configuration can provide `Clock.systemUTC()`; tests provide `Clock.fixed(...)`. The server truncates receipt time to milliseconds before storing. Injecting `Clock` makes testing rules like "not too far in the future" independent of when tests run.

In Spring applications, input DTOs can keep string fields per the contract above. The flow should be: validate request structure, parse and normalize, check business rules and authorization, persist resource, then construct the response DTO. When using automatic `java.time` serializers, configure and verify that emitted JSON matches the published precision, UTC form, and representation.

### 10.3. Database column types must also preserve meaning

Never assume a column named `timestamp` is enough. Verify column type, driver mapping, session timezone effects, and retained precision. Even a type labeled "with time zone" does not necessarily store the original zone ID sent by the user.

For event instants, the goal is reading back the exact `Instant` stored. For local wall-clock schedules, keep local date-time and zone ID when they are the source of truth. For measurements, decimal columns must have enough range and scale for the normalized unit.

Consistency must span request, application code, driver, database, and response. Configuring timezone on a single layer does not ensure the remaining layers are correct.

## 11. Scenarios to test when implementing the API

The table below suggests tests for implementers; it is not a separate Quiz or Interview set.

| Category | Input or scenario | Expectation |
| --- | --- | --- |
| Same instant | `09:00:00+07:00` and `02:00:00Z` on the same date | Parses to the same `Instant` |
| Normalization | Fraction `.12` | Response has `.120Z` after UTC conversion |
| Missing offset | `2026-11-17T09:00:00` | Format error |
| Nonexistent date | `2026-02-30T00:00:00Z` | Value error, not auto-adjusted |
| Exceeded precision | Fraction `.1234` or `.1230` | Rejected per input contract |
| Year bounds | Offset pushing UTC outside four digits | Rejected per published bounds |
| Timezone | Ambiguous or nonexistent local time | Applies documented scheduling policy |
| Time interval | Record exactly at `from` or `to` | Included at `from`, excluded at `to` |
| Business day | Day crossing a DST transition | Bounds resolved in business timezone |
| Pagination | Multiple records sharing timestamp | Cursor resumes using chosen secondary key |
| Units | `1500 g` and `1.500 kg` | Same normalized value `1.500 kg` |
| Resolution | `1.5 g` | Rejected because it requires `0.0015 kg` |
| Mass bounds | `0`, negative, above `1000 kg` | Error per contract |
| Unit code | Missing unit or sending `KG` | Rejected; unit not guessed |
| Number format | String with commas, exponent, overlong | Format error |
| Clock | Fixed clock source | Reproducible `receivedAt` output |
| Save and read | Submit, persist, retrieve resource | Instants and normalized values preserved |
| Different environments | Run under different JVM default timezones | JSON contract remains identical |

HTTP-layer tests should verify status codes, offending fields, and actual JSON. Database integration tests catch precision loss or unexpected time shifts that unit tests on parsing functions miss.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `LocalDateTime` for every event | Lacks data to identify an instant | Use `Instant` or offset date-times at the boundary |
| Converting birth dates to UTC timestamps | May render the wrong day in other regions | Use `LocalDate` and date-only format |
| Replacing offset with `Z` without adjusting hours | Shifts the instant | Parse then convert to UTC |
| Using fixed offsets for recurring schedules | Schedule can drift from local wall time | Store zone ID and recurrence rules |
| Computing end-of-day as `23:59:59.999` | Precision-dependent, risks dropping records | Use start of next day as exclusive upper bound |
| Emitting epochs without units | Clients confuse seconds and milliseconds | Add unit suffix, document origin |
| Changing a legacy field's unit without updating the contract | Clients miscalculate while still parsing cleanly | Preserve old meaning or plan version migration |
| Routing all numbers through `double` | Risks losing decimal precision | Choose representations and numeric types per requirement |
| Rounding silently without documentation | Clients unaware data was altered | Publish rounding mode or reject |
| Using timestamp as sole pagination key | Collisions drop records during pagination | Use explicit identifier and tie-breaker ordering |

A solid contract answers four questions for every field: **what the value means, how it is represented, which timezone or unit applies, and what the server does when data is unsuitable**. When these answers align across OpenAPI, application logic, and storage, clients can integrate without guessing.
