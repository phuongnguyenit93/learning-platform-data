# Distinguishing Seconds, Milliseconds, and Sub-Second Precision

When exchanging points in time via JSON, a number can represent time measured from the Unix Epoch in **seconds**, **milliseconds**, or a form with a decimal part to preserve sub-second precision. These representations look quite similar yet differ in units. If a system sends milliseconds while the receiver interprets seconds, the time will be off by a factor of a thousand; if it sends seconds but reads them as milliseconds, the result will fall very close to the year 1970.

In Java and Jackson, three concepts must be distinguished:

- **Epoch unit:** the measure of duration from the 1970-01-01T00:00:00Z reference, usually seconds or milliseconds.
- **Sub-second precision:** the number of digits kept after the decimal point of a second—for example, millisecond has 3 digits, microsecond has 6, and nanosecond has 9.
- **Temporal type:** `Instant`, `Date`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime` carry different semantics; not every type can be converted directly into an epoch timestamp without a timezone.

This article explains how to convert accurately, how Jackson represents numeric timestamps, the Java Time module features, and how to design JSON contracts to avoid unit mismatches.

## 1. Unix Epoch and Time Units

The Unix Epoch is the reference point:

```text
1970-01-01T00:00:00Z
```

The `Z` marker means a UTC offset of 0. An epoch timestamp represents the distance from this reference point to the instant being stored.

### 1.1. Epoch Seconds

Epoch seconds is the number of seconds since the Unix Epoch:

```text
1735689600
```

This value corresponds to the point in time:

```text
2025-01-01T00:00:00Z
```

If using only integer seconds, sub-second time is not represented. For example, two instants 250 milliseconds apart can land on the same epoch-second integer if the fractional part is dropped.

### 1.2. Epoch Milliseconds

Epoch milliseconds is the number of milliseconds since the Unix Epoch. One second equals 1,000 milliseconds:

```text
1 second = 1,000 milliseconds
```

The same point in time above is represented as:

```text
1735689600000
```

JavaScript commonly uses epoch milliseconds for `Date.now()`, and Java's `System.currentTimeMillis()` also returns milliseconds since epoch.

### 1.3. Fractional Seconds

To preserve sub-second precision, a timestamp can be represented as a decimal number in seconds:

```text
1735689600.123
```

This value means:

- 1,735,689,600 whole seconds since epoch.
- 0.123 seconds = 123 milliseconds.

With 9 digits after the decimal point:

```text
1735689600.123456789
```

the fractional part is 123,456,789 nanoseconds, equivalent to 123 milliseconds, 456 microseconds, and 789 nanoseconds.

One second divides as follows:

| Unit | Parts in One Second | Decimal Digits |
|---|---:|---:|
| Second (s) | 1 | 0 |
| Millisecond (ms) | 1,000 | 3 |
| Microsecond (µs) | 1,000,000 | 6 |
| Nanosecond (ns) | 1,000,000,000 | 9 |

Note: the number of decimal digits describes the representation's precision/resolution; it does not guarantee that the source clock actually measured time to that level of accuracy.

## 2. Java Temporal Types Do Not Share the Same Meaning

Jackson does not handle just one "date" type. Java provides multiple temporal types, each carrying distinct semantics.

| Type | Meaning | Determines an absolute instant? |
|---|---|---|
| `java.util.Date` | A point on the timeline, millisecond resolution | Yes |
| `Instant` | A point on the UTC timeline, nanosecond resolution | Yes |
| `LocalDate` | Calendar date, no time or timezone | No |
| `LocalTime` | Time of day, no date or timezone | No |
| `LocalDateTime` | Local date and time, no timezone/offset | No |
| `OffsetDateTime` | Date and time with UTC offset | Yes |
| `ZonedDateTime` | Date and time tied to a timezone region | Yes, when combined with zone rules |

### 2.1. Instant Is the Natural Choice for an Absolute Point in Time

`Instant` stores a point on the timeline using two components:

- Epoch seconds.
- Nanosecond-of-second part.

Example:

```java
Instant instant = Instant.parse("2025-01-01T00:00:00.123456789Z");

long seconds = instant.getEpochSecond();
int nanos = instant.getNano();
```

Result:

```text
seconds = 1735689600
nanos   = 123456789
```

`getNano()` is the nanosecond part within the second, not total nanoseconds since epoch. This value is in the range 0 to 999,999,999.

### 2.2. Date Retains Only Millisecond Resolution

`java.util.Date` represents a point in time using epoch milliseconds:

```java
Date date = new Date(1735689600123L);
long epochMillis = date.getTime();
```

When converting from `Instant` to `Date`, sub-millisecond parts cannot be preserved:

```java
Instant precise = Instant.parse("2025-01-01T00:00:00.123456789Z");
Date legacy = Date.from(precise);

Instant restored = legacy.toInstant();
```

`restored` can only keep `Date`'s millisecond precision; the 456,789 nanoseconds smaller than a millisecond are lost.

If the application needs precision finer than milliseconds, keep `Instant` across processing layers instead of converting early to `Date`.

### 2.3. LocalDateTime Has No Epoch Timestamp of Its Own

`LocalDateTime` contains only a date and time on a local clock. For example:

```java
LocalDateTime local = LocalDateTime.of(2025, 1, 1, 7, 0);
```

This value could be 07:00 in Ho Chi Minh City, Tokyo, or London. Without knowing the timezone/offset, it is impossible to determine which instant it corresponds to.

To convert to `Instant`, supply a zone:

```java
Instant instant = local
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
```

Do not refer to a `LocalDateTime` value as "UTC" merely because it is stored in a database. If it is an absolute point in time, use `Instant` or a type with an offset/zone to express the meaning clearly.

## 3. Converting Seconds and Milliseconds in Java

Java's conversion methods have names that clearly state their units. Using the right method helps avoid confusion when parsing or creating timestamps.

### 3.1. Creating an Instant from Epoch Seconds

```java
long epochSeconds = 1735689600L;
Instant instant = Instant.ofEpochSecond(epochSeconds);
```

If nanoseconds must be preserved:

```java
Instant precise = Instant.ofEpochSecond(
        1735689600L,
        123456789L
);
```

The second parameter is the nano adjustment. Java normalizes this value, so it can exceed one second or be negative; however, passing nanoseconds in the range 0..999,999,999 is usually best for code readability.

### 3.2. Creating an Instant from Epoch Milliseconds

```java
long epochMillis = 1735689600123L;
Instant instant = Instant.ofEpochMilli(epochMillis);
```

Do not substitute `ofEpochSecond` for `ofEpochMilli` just because the input is an integer. The unit must match the data contract.

### 3.3. Extracting Seconds and Milliseconds from Instant

```java
Instant instant = Instant.parse("2025-01-01T00:00:00.123456789Z");

long seconds = instant.getEpochSecond();
long millis = instant.toEpochMilli();
int nanosWithinSecond = instant.getNano();
```

Result:

```text
seconds          = 1735689600
millis           = 1735689600123
nanosWithinSecond = 123456789
```

`toEpochMilli()` reduces precision down to milliseconds. If all 9 fractional digits must be kept, store `Instant` or a seconds/nanos pair rather than keeping only a millisecond `long`.

### 3.4. Converting Milliseconds to Seconds

For positive epoch millisecond values:

```java
long epochMillis = 1735689600123L;
long epochSeconds = epochMillis / 1000;
long remainingMillis = epochMillis % 1000;
```

Result:

```text
epochSeconds = 1735689600
remainingMillis = 123
```

If you want to keep the fractional part, do not take only integer division. You can use:

```java
Instant instant = Instant.ofEpochMilli(epochMillis);
```

This avoids manually combining seconds and remainders, and also handles negative timestamps prior to the epoch properly.

For times before 1970, Java's integer division rounds toward 0, not always downward. Therefore, if you split seconds and milliseconds manually using `/` and `%`, handle negative numbers carefully. `Instant.ofEpochMilli()` and `getEpochSecond()` are safer when working with the timeline.

## 4. Configuring the Jackson Java Time Module

In Jackson 2.x, support for `java.time` types is typically provided by the `jackson-datatype-jsr310` artifact and `JavaTimeModule`.

Gradle:

```kotlin
dependencies {
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

Creating a mapper:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();
```

Disable `WRITE_DATES_AS_TIMESTAMPS` so Java Time types are typically written as ISO-8601 strings instead of numbers or arrays. This is usually the more readable option and less prone to unit confusion for APIs.

Example:

```java
Instant instant = Instant.parse("2025-01-01T00:00:00.123456789Z");
String json = mapper.writeValueAsString(instant);
```

String output:

```json
"2025-01-01T00:00:00.123456789Z"
```

Reading back:

```java
Instant restored = mapper.readValue(json, Instant.class);
```

An ISO-8601 string explicitly shows date, time, offset, and fractional part. Readers do not have to guess whether a number is seconds or milliseconds.

Jackson 3 introduces changes to packages and mapper configuration; use the dependencies and APIs corresponding to your project's major version. The feature examples in the following sections focus on Jackson 2.x with `JavaTimeModule`.

## 5. How Does Jackson Represent Numeric Timestamps for java.time?

When `WRITE_DATES_AS_TIMESTAMPS` is enabled, the Java Time module can write date-time types as timestamps. Two features directly related to precision are:

- `SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`
- `DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS`

The feature names are easy to misread: when enabled, integer timestamps of instant-based types are interpreted in **seconds**, with the ability to retain a decimal part down to nanoseconds. When disabled, integer timestamps are interpreted in **milliseconds**.

### 5.1. Writing Timestamps with Nanosecond Precision

Configuration:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .enable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();
```

With `Instant`:

```java
Instant instant = Instant.parse("2025-01-01T00:00:00.123456789Z");
String json = mapper.writeValueAsString(instant);
```

The numeric representation typically takes the form of epoch seconds with a decimal part:

```json
1735689600.123456789
```

The `.123456789` part preserves 123,456,789 nanoseconds within that second. This is a decimal fraction of seconds, not epoch milliseconds.

### 5.2. Writing Timestamps at Millisecond Resolution

If the nanoseconds feature is disabled:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();
```

`Instant` will be written as an integer in epoch milliseconds, for example:

```json
1735689600123
```

Sub-millisecond precision is no longer represented. If the original Instant had 123,456,789 nanoseconds within the second, the millisecond representation preserves only 123 milliseconds.

### 5.3. Reading Integer Timestamps: Seconds or Milliseconds?

When reading an integer into a Java Time type, `READ_DATE_TIMESTAMPS_AS_NANOSECONDS` decides how it is interpreted:

```java
ObjectMapper secondsMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();

Instant fromSeconds = secondsMapper.readValue(
        "1735689600",
        Instant.class
);
```

With the feature enabled, integers are interpreted as epoch seconds.

Conversely:

```java
ObjectMapper millisMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();

Instant fromMillis = millisMapper.readValue(
        "1735689600000",
        Instant.class
);
```

With the feature disabled, integers are interpreted as epoch milliseconds.

This is a particularly error-prone area when integrating APIs. If the producer sends `1735689600000` in milliseconds but the consumer reads integers as seconds, the point in time will fall tens of thousands of years into the future and may exceed supported bounds. If the producer sends `1735689600` in seconds but the consumer interprets it as milliseconds, the result will land a few weeks after the 1970 epoch.

### 5.4. Decimal Numbers Representing Seconds

With the Java Time module, a JSON timestamp with a fractional part is interpreted as seconds and a fraction of a second, for example:

```json
1735689600.123456789
```

The fractional part can carry nanosecond precision. `READ_DATE_TIMESTAMPS_AS_NANOSECONDS` mainly controls how integer numbers are interpreted; decimal numbers already express the seconds unit via their fractional part.

Do not send a millisecond value with a decimal fraction, such as `1735689600123.5`, and assume Jackson automatically knows it is milliseconds. Agree clearly on the schema: integer milliseconds, integer seconds, or decimal seconds.

## 6. Distinguishing JavaTime Timestamps from java.util.Date

One source of confusion is assuming every numeric timestamp in Jackson uses the same unit.

For `java.util.Date`, the traditional numeric timestamp is epoch milliseconds. The Java Time module's nanosecond features do not change the meaning of `Date#getTime()`.

Example:

```java
Date date = new Date(1735689600123L);
String json = mapper.writeValueAsString(date);
```

The numeric value of `Date` is a millisecond timestamp.

For `Instant` when using `JavaTimeModule`, integers can be read/written in seconds or milliseconds depending on the features mentioned. Therefore, if a DTO contains both `Date` and `Instant`, do not assume a single numeric timestamp configuration will produce the same unit for both.

| Java Type | Typical Numeric Timestamp Form | Java Time Nanoseconds Feature |
|---|---|---|
| `java.util.Date` | Epoch milliseconds | Does not change Date's unit |
| `Instant` via JavaTimeModule | Epoch seconds with decimal fraction, or epoch milliseconds | Has effect |
| `OffsetDateTime` via JavaTimeModule | Timestamp by instant or ISO string depending on config | Has effect when reading/writing numeric timestamps |
| `LocalDateTime` | No independent epoch; when timestamps enabled, may use component array | Should not be treated as epoch timestamp |
| `LocalDate` | Calendar date; timestamp mode has its own structured form | Not directly epoch milliseconds |

To avoid confusion, use ISO-8601 strings for standard date-time APIs, or define explicit names/contracts like `createdAtEpochMillis` if numbers are required.

## 7. LocalDateTime and Timezone: Cannot Infer an Epoch Value Without a Zone

`LocalDateTime` contains no offset or timezone. Therefore, there is no single epoch timestamp corresponding to it.

Example:

```java
LocalDateTime local = LocalDateTime.of(2025, 1, 1, 9, 0);
```

When attached to two different zones:

```java
Instant hcm = local.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toInstant();
Instant tokyo = local.atZone(ZoneId.of("Asia/Tokyo")).toInstant();
```

the two Instants will differ because 09:00 in two timezones represents two different absolute points in time.

### 7.1. Converting LocalDateTime to Epoch Milliseconds

A ZoneId must be explicitly specified:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

long epochMillis = local
        .atZone(zone)
        .toInstant()
        .toEpochMilli();
```

Do not use `ZoneId.systemDefault()` for an API contract if results must remain consistent across servers. The JVM's default timezone can vary by deployment environment.

### 7.2. DST Can Create Non-Existent or Ambiguous Times

In regions with Daylight Saving Time (DST), a local time can:

- Not exist when the clock jumps forward.
- Occur twice when the clock falls back.

When converting `LocalDateTime` to `Instant`, `ZoneRules` must resolve gaps or overlaps. If business logic requires exact control, use `ZonedDateTime`, `OffsetDateTime`, or inspect valid offsets before converting.

Vietnam currently uses a stable UTC+07:00 in practice, but multinational applications should not hardcode a single offset for all locations and all historical dates. Use named ZoneIds like `Asia/Ho_Chi_Minh` to rely on the timezone database.

## 8. Precision: Millisecond, Microsecond, and Nanosecond

A timestamp can have many digits after the decimal point. Choosing precision must be based on the data source, Java type, database, and consumer.

### 8.1. Instant Retains Nanoseconds

`Instant` stores nanoseconds within the second. Example:

```java
Instant instant = Instant.parse("2025-01-01T00:00:00.123456789Z");

System.out.println(instant.getNano()); // 123456789
```

If converted to epoch milliseconds:

```java
long millis = instant.toEpochMilli();
```

digits below a millisecond are dropped.

### 8.2. Source Resolution Does Not Equal Type Capacity

A system may call `Instant.now()`, yet the hardware clock or runtime might only provide actual accuracy down to milliseconds or microseconds. The fact that `Instant` can store nanoseconds does not mean every measured value is accurate to the nanosecond.

Distinguish between:

- **Precision (representation precision):** the number of digits that can be stored.
- **Resolution (source resolution):** the smallest step the time source can observe.
- **Accuracy (truthfulness against standard time):** how close the clock is to actual real time.

For example, a timestamp with 9 fractional digits might simply be a value padded from a millisecond clock. Do not use digit count to infer physical accuracy.

### 8.3. Databases Can Reduce Precision

Some database timestamp columns support microseconds or nanoseconds; others store only milliseconds. When writing from `Instant` to a database, the driver and column type may round or truncate parts smaller than the supported resolution.

Determine precision end-to-end:

```text
Source clock
   -> Java Instant
   -> Jackson JSON
   -> HTTP/message broker
   -> Database column/driver
   -> Consumer
```

If any hop retains only milliseconds, subsequent stages cannot recover nanoseconds lost at that hop.

## 9. Should You Use ISO-8601 Strings or Numeric Timestamps?

Both forms are valid if the contract is clear.

### 9.1. ISO-8601 String

Example:

```json
{
  "createdAt": "2025-01-01T00:00:00.123456789Z"
}
```

Advantages:

- Visually shows date, time, offset, and fractional part.
- No need to guess seconds vs. milliseconds.
- Interoperates well across many languages and tools.
- Can preserve offset/zone representations with suitable Java types.

This is usually a good choice for public APIs or event schemas that need readability.

### 9.2. Numeric Epoch Milliseconds

```json
{
  "createdAtEpochMillis": 1735689600123
}
```

Advantages:

- Easy to handle with JavaScript `Date` and many time libraries.
- Compact, with no ISO string parsing needed.
- Common unit in many APIs and legacy Java systems.

Disadvantages are that precision is limited to milliseconds and the field name or schema must clearly state the unit. A field named `createdAt` paired with a bare number does not reveal whether it is seconds or milliseconds.

### 9.3. Numeric Epoch Seconds with Fractional Part

```json
{
  "createdAtEpochSeconds": 1735689600.123456789
}
```

This form can retain nanoseconds and works with systems using seconds-based Unix timestamps. However, some runtimes or parsers convert JSON numbers to binary floating point, losing decimal digits. For JavaScript consumers, `Number` also has precision limits. If absolute precision must be preserved, consider ISO-8601 strings or splitting seconds/nanos into two integer fields.

### 9.4. Seconds and Nanos Pair

Another contract is passing two explicit parts:

```json
{
  "epochSecond": 1735689600,
  "nano": 123456789
}
```

This avoids representing a large decimal number and retains nanosecond precision if both fields are handled with wide-enough integers. However, consumers must follow the normalization rule keeping `nano` in 0..999,999,999.

## 10. Setting Format Rules via Annotations

You can use `@JsonFormat` to specify string form and timezone for a property.

```java
public class AuditEvent {
    @JsonFormat(shape = JsonFormat.Shape.STRING)
    private Instant createdAt;
}
```

With `Date` or temporal types supporting patterns, you can explicitly specify pattern and timezone:

```java
public class LegacyEvent {
    @JsonFormat(
            shape = JsonFormat.Shape.STRING,
            pattern = "yyyy-MM-dd'T'HH:mm:ss.SSSXXX",
            timezone = "UTC"
    )
    private Date createdAt;
}
```

The `SSS` pattern represents milliseconds. If the format has only 3 fractional digits, it cannot preserve the microsecond/nanosecond part of an `Instant` when serialized through that string.

`@JsonFormat` is not a general mechanism for automatically converting numeric timestamps from milliseconds to seconds across all types. If a numeric contract has a specific unit, configure the appropriate Java Time features or write explicit serializers/deserializers. Clear field naming also helps avoid relying on implicit configuration.

## 11. Handling Numeric Data from APIs with Unclear Units

Suppose a system sends:

```json
{
  "eventTime": 1735689600000
}
```

A 13-digit number often suggests epoch milliseconds in the current era, while 10 digits often suggest epoch seconds. However, never rely on digit count as a parsing rule. Historical/future timestamps, negative timestamps, or mock data may not follow that pattern.

Confirm the schema or API documentation. If the producer cannot fix it immediately, build an adapter at the integration boundary:

```java
public Instant fromEpochMillis(long value) {
    return Instant.ofEpochMilli(value);
}
```

If the contract specifies seconds:

```java
public Instant fromEpochSeconds(long value) {
    return Instant.ofEpochSecond(value);
}
```

Naming methods and variables with units helps code reviews spot mistakes. Avoid generic names like `timestamp`, `time`, or `value` when the unit is not obvious.

## 12. Custom Deserializer When an API Has a Specific Numeric Contract

If an API strictly receives epoch milliseconds into an `Instant` property, you can write an explicit deserializer instead of relying on global configuration:

```java
public class EpochMillisInstantDeserializer
        extends JsonDeserializer<Instant> {

    @Override
    public Instant deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        if (!parser.hasToken(JsonToken.VALUE_NUMBER_INT)) {
            return (Instant) context.handleUnexpectedToken(
                    Instant.class,
                    parser
            );
        }

        long epochMillis = parser.getLongValue();
        return Instant.ofEpochMilli(epochMillis);
    }
}
```

Attach it to the property:

```java
public class EventRequest {
    @JsonDeserialize(using = EpochMillisInstantDeserializer.class)
    private Instant occurredAt;
}
```

This deserializer requires a JSON integer token and explicitly interprets it as milliseconds. It rejects strings, decimals, or other token types. If the API needs to accept both integers and strings, add the rule intentionally rather than guessing units.

Such an adapter should live at the boundary of external systems. Inside the domain, keep the `Instant` type so the rest of the application does not have to repeatedly convert epoch units.

## 13. Testing Units and Precision

Tests should verify both the point in time and the unit used.

### 13.1. Testing Seconds and Milliseconds

```java
@Test
void shouldCreateInstantFromSeconds() {
    Instant instant = Instant.ofEpochSecond(1735689600L);

    assertEquals(
            Instant.parse("2025-01-01T00:00:00Z"),
            instant
    );
}

@Test
void shouldCreateInstantFromMilliseconds() {
    Instant instant = Instant.ofEpochMilli(1735689600123L);

    assertEquals(
            Instant.parse("2025-01-01T00:00:00.123Z"),
            instant
    );
}
```

Both tests use numbers with clear units and assert the result against standard Instants.

### 13.2. Testing Nanoseconds

```java
@Test
void shouldPreserveNanosecondPrecision() {
    Instant instant = Instant.parse("2025-01-01T00:00:00.123456789Z");

    assertEquals(123456789, instant.getNano());
    assertEquals(
            Instant.parse("2025-01-01T00:00:00.123456789Z"),
            instant
    );
}
```

If converting to `Date`, write a test demonstrating the loss of sub-millisecond parts:

```java
@Test
void convertingToDateLosesSubMillisecondPrecision() {
    Instant original = Instant.parse("2025-01-01T00:00:00.123456789Z");

    Instant restored = Date.from(original).toInstant();

    assertEquals(
            Instant.parse("2025-01-01T00:00:00.123Z"),
            restored
    );
}
```

### 13.3. Testing Jackson Numeric Timestamps

Reading integer seconds and milliseconds can be tested separately:

```java
@Test
void shouldReadIntegerAsEpochSecondsWhenConfigured() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .enable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
            .build();

    Instant value = mapper.readValue("1735689600", Instant.class);

    assertEquals(Instant.parse("2025-01-01T00:00:00Z"), value);
}

@Test
void shouldReadIntegerAsEpochMillisWhenConfigured() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
            .build();

    Instant value = mapper.readValue("1735689600000", Instant.class);

    assertEquals(Instant.parse("2025-01-01T00:00:00Z"), value);
}
```

These tests should run against the exact Jackson version your application uses because configuration and modules can change across major versions.

## 14. Common Mistakes

**Reading milliseconds as seconds.** Epoch millisecond numbers are about 1,000 times larger than epoch second numbers. Misusing `ofEpochSecond()` produces a time far off in the future.

**Reading seconds as milliseconds.** Calling `ofEpochMilli()` on a seconds value produces a time close to the 1970 epoch instead of the intended date.

**Dropping fractional parts when converting seconds.** Dividing milliseconds by 1,000 with integer division discards the sub-second part. Use `Instant.ofEpochMilli()` if milliseconds must be kept.

**Confusing nanosecond-of-second with epoch nanoseconds.** `Instant.getNano()` returns the nanosecond within the second, not total nanoseconds since 1970. Do not combine it with `getEpochSecond()` via arbitrary multiplication without considering overflow.

**Assuming Date retains nanoseconds.** `Date` retains only epoch milliseconds. Converting `Instant` to `Date` drops sub-millisecond precision.

**Treating LocalDateTime as an instant.** `LocalDateTime` lacks timezone/offset; a ZoneId is needed to determine an absolute point in time.

**Letting consumers guess units.** A field named `timestamp` does not clarify seconds vs. milliseconds. Use ISO-8601 or field names/schemas that state the unit.

**Assuming WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS applies identically to every temporal type.** This feature belongs to the Java Time module's processing path; `java.util.Date` still uses epoch milliseconds.

**Checking only digit count to guess units.** Digit count is only a clue, not a contract. Verify the schema or producer documentation.

## 15. Workflow for Choosing Temporal Representation

When designing a temporal property for JSON:

1. Determine whether the data is a calendar date, local time, or an absolute instant.
2. If it is an instant, prefer `Instant`; if offset/zone must be kept in the contract, choose `OffsetDateTime` or `ZonedDateTime` semantically.
3. Determine whether consumers need an ISO-8601 string, epoch milliseconds, epoch seconds, or seconds+nanos.
4. State the unit clearly in the field name or schema if using numbers.
5. Configure `JavaTimeModule` and numeric timestamp read/write features appropriately for Jackson 2.x.
6. Avoid converting through `Date` if sub-millisecond precision must be kept.
7. Do not convert `LocalDateTime` to an epoch without choosing a ZoneId and DST policy.
8. Verify precision end-to-end across database, serializer, transport, and consumer.
9. Write tests for values with fractional parts, the epoch boundary, negative timestamps if applicable, and unit-mismatch cases.

## 16. Conclusion

Epoch seconds, epoch milliseconds, and fractional seconds are different representations of time. One second equals 1,000 milliseconds and 1,000,000,000 nanoseconds; the number of fractional digits determines representation resolution. In Java, `Instant` can hold nanoseconds, whereas `Date` holds only milliseconds. `LocalDateTime` cannot be converted into an epoch without a timezone/offset.

With Jackson 2.x, the Java Time module has features controlling how numeric timestamps are read and written: when nanosecond mode is enabled, integer timestamps of instant-based types are interpreted in seconds and decimals can hold nanoseconds; when disabled, integer timestamps use milliseconds. Prefer ISO-8601 for readable contracts, or clearly document the unit when using numbers. Combining the right Java type, consistent mapper configuration, and boundary value tests will prevent most time-shift and precision-loss bugs.

## References

- [Java Instant API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html)
- [Java Date API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Date.html)
- [Jackson Java 8 Date/Time Module](https://github.com/FasterXML/jackson-modules-java8/tree/2.x/datetime)
- [Jackson SerializationFeature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/SerializationFeature.html)
- [Jackson DeserializationFeature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339)
