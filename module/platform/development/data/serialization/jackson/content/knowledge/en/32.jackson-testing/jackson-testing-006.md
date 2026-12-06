# Testing Dates and Times Across Multiple Timezones and Precisions

Date and time values are one of the most error-prone groups of data during serialization and deserialization. A value can represent an absolute point in time, a local wall-clock time, a UTC offset, or a timezone with historical and DST rules. These concepts are not interchangeable.

A test that only checks whether JSON can be read back is insufficient. Tests must verify what is preserved: the same instant, the same local date-time, the same offset, the same region `ZoneId`, or the same precision down to nano/micro/milliseconds. If the mapper adjusts values to a configured timezone, if a timestamp is misinterpreted as seconds instead of milliseconds, or if precision is truncated, the JSON may still be valid while the business outcome has changed.

This lesson focuses on designing Jackson tests for multiple timezones, DST transitions, and temporal precision.

## 1. Distinguishing Java Date and Time Types

Before writing tests, pick the Java type matching the data's meaning:

| Type | What information does it store? | Identifies a unique instant? |
|---|---|---|
| `LocalDate` | Calendar date, no time or zone | No |
| `LocalTime` | Time of day, no date or zone | No |
| `LocalDateTime` | Date and time on a local clock, no offset/zone | No |
| `OffsetDateTime` | Date and time with a UTC offset, e.g. `+07:00` | Yes |
| `ZonedDateTime` | Date and time with a region `ZoneId`, e.g. `Asia/Ho_Chi_Minh` | Yes |
| `Instant` | A point on the UTC timeline | Yes |
| `Duration` | Time span in seconds and nanoseconds | Not a calendar date-time |
| `Period` | Time span in calendar years, months, and days | Not a fixed number of seconds |

`LocalDateTime` `09:00` does not contain enough information to tell whether it is `09:00` in Hanoi, Paris, or New York. Do not attach the operating system timezone to a `LocalDateTime` unless the contract explicitly defines a zone.

`OffsetDateTime` carries a specific offset, not the full rules of a geographic region. For example, `+01:00` only states the offset at that moment. It does not indicate whether that region switches to `+02:00` in summer.

`ZonedDateTime` carries a `ZoneId` such as `Europe/Paris`. `ZoneId` looks up rules by date in the JDK timezone database. It is the right choice when business logic must retain the region identity and apply DST rules.

`Instant` fits storing an absolute timestamp such as event creation time, payment time, or log timestamp. An `Instant` can be rendered in different regions for display without altering the instant itself.

## 2. Registering JavaTimeModule for Jackson

`java.time` types require Jackson's JSR-310 module:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
~~~

Keep the module version aligned with Jackson Databind/Core; if the project uses the Jackson BOM, let the BOM manage versions.

Create a mapper for tests:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
        .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
        .build();
~~~

These configuration choices mean:

- `JavaTimeModule` registers serializers/deserializers for `java.time` types.
- `WRITE_DATES_AS_TIMESTAMPS` is disabled to emit ISO-8601 text instead of numeric timestamps/arrays.
- `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` is disabled so types with offsets/zones keep input zone/offset information where appropriate for the target type.
- `WRITE_DATES_WITH_ZONE_ID` is enabled so `ZonedDateTime` can include the region `ZoneId` in its text representation.

Not every application should use this exact configuration. This test configuration illustrates a contract that must preserve `ZoneId` and offsets. If your API intentionally normalizes all timestamps to UTC, configure and test against that UTC contract.

Frameworks like Spring Boot may configure a mapper differently from `new ObjectMapper()`. Integration tests should use the actual production mapper bean to catch module and feature differences.

## 3. ISO-8601 Text and Timestamps Are Different Contracts

When `WRITE_DATES_AS_TIMESTAMPS` is disabled, `java.time` types are typically written as ISO-8601 strings matching each type. Example:

~~~json
{
  "instant": "2026-11-12T10:30:00.123456789Z",
  "localDate": "2026-11-12",
  "localDateTime": "2026-11-12T17:30:00",
  "offsetDateTime": "2026-11-12T17:30:00+07:00",
  "zonedDateTime": "2026-11-12T17:30:00+07:00[Asia/Ho_Chi_Minh]"
}
~~~

Exact representation depends on Java type and feature flags. `LocalDateTime` does not add `Z` or an offset because it has no timezone.

When `WRITE_DATES_AS_TIMESTAMPS` is enabled, some local types may be serialized as arrays of date/time components; instant-based types may be serialized as numbers. Timestamp formats can depend on `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`.

Do not verify only that the output is valid JSON. Verify the exact representation published by the API: ISO string, epoch milliseconds, epoch seconds, or array. Consumers can misinterpret units even when the JSON number is valid.

## 4. Testing Instant: Preserving Absolute Points in Time

`Instant` carries no display timezone. It represents a single point on the timeline. The same `Instant` can be rendered in multiple `ZoneId`s without changing the underlying instant.

~~~java
@Test
void preservesInstantWhenRoundTrippingIsoText() throws Exception {
    Instant source = Instant.parse("2026-11-12T10:30:00.123456789Z");

    String json = mapper.writeValueAsString(source);
    Instant restored = mapper.readValue(json, Instant.class);

    assertEquals(source, restored);
}
~~~

This test verifies that both the point in time and its nanosecond fraction are preserved under ISO text configuration.

If the application converts an `Instant` to `ZonedDateTime` for display:

~~~java
Instant instant = Instant.parse("2026-11-12T10:30:00Z");

ZonedDateTime inParis = instant.atZone(ZoneId.of("Europe/Paris"));
ZonedDateTime inHcm = instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

assertEquals(inParis.toInstant(), inHcm.toInstant());
assertNotEquals(inParis.getOffset(), inHcm.getOffset());
~~~

Local date-time and offset can differ, while the instant must remain equal. This is a core invariant when testing timezone conversions.

## 5. Testing LocalDateTime: Do Not Implicitly Assign a Timezone

`LocalDateTime` only stores calendar/clock components. Jackson cannot derive a unique instant from it.

~~~java
@Test
void preservesLocalDateTimeFields() throws Exception {
    LocalDateTime source = LocalDateTime.of(
            2026, 11, 12, 17, 30, 0, 123_456_789
    );

    String json = mapper.writeValueAsString(source);
    LocalDateTime restored = mapper.readValue(json, LocalDateTime.class);

    assertEquals(source, restored);
}
~~~

Do not test `LocalDateTime` by comparing epoch milliseconds without choosing a `ZoneId`. Converting it to `Instant` requires a region and can encounter DST gaps or overlaps.

If an API accepts a local meeting time, the contract should include a separate zone ID or offset, such as:

~~~json
{
  "localDateTime": "2026-11-12T17:30:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

Then the application combines both fields according to business rules. Never rely on the server's default timezone.

## 6. Testing OffsetDateTime: Preserving Offset or Normalizing to UTC

`OffsetDateTime` carries a local date-time together with an offset. When reading, Jackson may adjust the value to the mapper's configured timezone if `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` is enabled.

Example test preserving the offset:

~~~java
@Test
void preservesOffsetDateTimeWhenContextAdjustmentIsDisabled()
        throws Exception {
    OffsetDateTime source =
            OffsetDateTime.parse("2026-11-12T17:30:00.123456789+07:00");

    String json = mapper.writeValueAsString(source);
    OffsetDateTime restored =
            mapper.readValue(json, OffsetDateTime.class);

    assertEquals(source, restored);
    assertEquals(ZoneOffset.ofHours(7), restored.getOffset());
    assertEquals(source.toInstant(), restored.toInstant());
}
~~~

If the contract requires normalizing all timestamps to UTC, test that explicitly:

~~~java
OffsetDateTime source =
        OffsetDateTime.parse("2026-11-12T17:30:00+07:00");

OffsetDateTime normalized =
        source.withOffsetSameInstant(ZoneOffset.UTC);

assertEquals(source.toInstant(), normalized.toInstant());
assertEquals(ZoneOffset.UTC, normalized.getOffset());
~~~

Distinguish `withOffsetSameInstant` from `withOffsetSameLocal`:

- `withOffsetSameInstant` changes the offset while keeping the absolute instant unchanged; the local clock time can change.
- `withOffsetSameLocal` keeps the local clock time unchanged while changing the offset; the instant can change.

These are two distinct operations. Tests should state explicitly which invariant must hold to avoid picking the wrong API.

## 7. Testing ZonedDateTime: Preserving Both ZoneId and Instant

`ZonedDateTime` contains `LocalDateTime`, `ZoneOffset`, and `ZoneId`. When serialized with only an offset, a region ID such as `Europe/Paris` can be lost. `WRITE_DATES_WITH_ZONE_ID` allows including the zone ID in the text representation.

~~~java
@Test
void preservesRegionZoneAndInstant() throws Exception {
    ZoneId zone = ZoneId.of("Europe/Paris");
    ZonedDateTime source = ZonedDateTime.of(
            2026, 7, 1, 12, 30, 0, 123_456_789, zone
    );

    String json = mapper.writeValueAsString(source);
    ZonedDateTime restored = mapper.readValue(json, ZonedDateTime.class);

    assertEquals(source, restored);
    assertEquals(zone, restored.getZone());
    assertEquals(source.toInstant(), restored.toInstant());
}
~~~

With zone ID written, the JSON may look like:

~~~json
"2026-07-01T12:30:00.123456789+02:00[Europe/Paris]"
~~~

The resulting offset depends on the date and timezone database rules. Do not hardcode a single year-round offset for a region with DST.

If `WRITE_DATES_WITH_ZONE_ID` is disabled, the output may include only the offset, such as `+02:00`. When read back, the application might recover only that offset rather than the original region `ZoneId`. If business logic needs region rules for future dates, retaining `ZoneId` is essential.

## 8. What Does ADJUST_DATES_TO_CONTEXT_TIME_ZONE Affect?

`ADJUST_DATES_TO_CONTEXT_TIME_ZONE` controls adjusting timezone/offset-aware date-time types to the timezone in `DeserializationContext`. This feature is typically enabled by default in Jackson Databind. When enabled, an input offset or region may be converted to the context timezone; the instant may stay the same, yet the represented offset/zone after deserialization can change.

For instance, an input with offset `+07:00` read under a UTC context may be re-represented with a UTC offset. That does not necessarily alter the instant, but it can discard the original offset metadata.

If the contract requires preserving the payload's offset/region, disable the feature on the appropriate mapper or reader:

~~~java
ObjectMapper preservingMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
        .build();
~~~

If the contract requires normalization, configure the context timezone explicitly and test the normalized output. Never rely on the test runner machine's default timezone.

Do not assert only that `Instant` values are equal if the contract also requires preserving `ZoneId` or offset. Assert each part separately.

## 9. Using Multiple ZoneIds in One Test Suite

Test UTC, regions without DST, and regions with DST:

~~~java
static Stream<Arguments> zoneCases() {
    return Stream.of(
            Arguments.of("UTC"),
            Arguments.of("Asia/Ho_Chi_Minh"),
            Arguments.of("Europe/Paris"),
            Arguments.of("America/New_York"),
            Arguments.of("Australia/Sydney")
    );
}

@ParameterizedTest
@MethodSource("zoneCases")
void roundTripsZonedDateTimeForRegion(String zoneName) throws Exception {
    ZoneId zone = ZoneId.of(zoneName);
    ZonedDateTime source = ZonedDateTime.of(
            2026, 6, 15, 9, 45, 30, 987_654_321, zone
    );

    String json = mapper.writeValueAsString(source);
    ZonedDateTime restored = mapper.readValue(json, ZonedDateTime.class);

    assertEquals(source, restored);
    assertEquals(zone, restored.getZone());
    assertEquals(source.toInstant(), restored.toInstant());
}
~~~

This example requires importing JUnit 5 `ParameterizedTest`, `MethodSource`, `Arguments`, and `Stream`. Choose test dates appropriate for the regions under test; if verifying both winter and summer behavior, create two separate datasets.

Do not use abbreviations like `CST`, `IST`, or `EST` as `ZoneId` in contracts. They can be ambiguous or omit complete DST rules. Use IANA region names such as `America/New_York` or `Asia/Ho_Chi_Minh`.

## 10. Testing DST Gaps: Non-Existent Local Times

In regions with DST, clocks can jump forward. When that happens, an interval of local time never occurs.

For example, in `America/New_York`, on the spring-forward date in 2024, clocks skip from 02:00 to 03:00. `LocalDateTime` `2024-03-10T02:30` does not exist in that region.

~~~java
@Test
void detectsDaylightSavingGap() {
    ZoneId zone = ZoneId.of("America/New_York");
    LocalDateTime gapTime = LocalDateTime.of(2024, 3, 10, 2, 30);

    ZoneRules rules = zone.getRules();
    List<ZoneOffset> validOffsets = rules.getValidOffsets(gapTime);
    ZoneOffsetTransition transition = rules.getTransition(gapTime);

    assertTrue(validOffsets.isEmpty());
    assertNotNull(transition);
    assertTrue(transition.isGap());
}
~~~

When creating a `ZonedDateTime` from a `LocalDateTime` inside a gap, Java can shift the time forward across the gap according to API rules. That may be technically valid, yet not always right for business logic.

For schedules, business hours, or deadlines, the application may need to reject non-existent times rather than automatically pushing them forward. Tests should lock down this policy.

## 11. Testing DST Overlaps: One Local Time with Two Offsets

When clocks fall back, an interval of local time occurs twice. A single `LocalDateTime` then has two valid offsets corresponding to two distinct instants.

For example, in `America/New_York` on `2024-11-03`, `01:30` occurs twice:

~~~java
@Test
void detectsDaylightSavingOverlap() {
    ZoneId zone = ZoneId.of("America/New_York");
    LocalDateTime overlapTime = LocalDateTime.of(2024, 11, 3, 1, 30);

    List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(overlapTime);

    assertEquals(2, offsets.size());

    ZonedDateTime first =
            ZonedDateTime.ofLocal(overlapTime, zone, offsets.get(0));
    ZonedDateTime second =
            ZonedDateTime.ofLocal(overlapTime, zone, offsets.get(1));

    assertEquals(overlapTime, first.toLocalDateTime());
    assertEquals(overlapTime, second.toLocalDateTime());
    assertNotEquals(first.getOffset(), second.getOffset());
    assertNotEquals(first.toInstant(), second.toInstant());
}
~~~

Both `ZonedDateTime` values share the same local clock time yet differ in offset and instant. An API accepting only `LocalDateTime` cannot know whether the user meant the first `01:30` or the second.

If business logic needs to disambiguate, requests must supply an offset, an instant, or an explicit occurrence preference. Tests must verify the overlap policy rather than only verifying that parsing succeeded.

## 12. Testing DST Rules with ZoneRules Instead of Hardcoding Every Offset

You can inspect regions and dates using `ZoneRules`:

~~~java
ZoneId paris = ZoneId.of("Europe/Paris");

LocalDateTime winter = LocalDateTime.of(2026, 1, 15, 12, 0);
LocalDateTime summer = LocalDateTime.of(2026, 7, 15, 12, 0);

ZoneOffset winterOffset = paris.getRules().getOffset(winter);
ZoneOffset summerOffset = paris.getRules().getOffset(summer);

assertNotEquals(winterOffset, summerOffset);
~~~

This test verifies that the region has different offsets at the two chosen times. When writing business tests, you can assert exact offsets if that is part of the tested contract, while keeping in mind that the timezone database can update following legislative changes.

Future rules can change when the JDK updates tzdb. If tests must be strictly reproducible, pin the JDK/runtime image and update expected values intentionally. For confirmed historical dates, data is generally more stable, though documenting the test environment remains good practice.

## 13. Testing Nanosecond Precision

`Instant` and `java.time` types carry nanosecond precision. Example:

~~~java
@Test
void preservesNanosecondPrecisionWithIsoText() throws Exception {
    Instant source =
            Instant.parse("2026-11-12T10:30:00.123456789Z");

    String json = mapper.writeValueAsString(source);
    Instant restored = mapper.readValue(json, Instant.class);

    assertEquals(source, restored);
    assertEquals(123_456_789, restored.getNano());
}
~~~

Do not assert only seconds or epoch milliseconds. Checking only `toEpochMilli()` can miss truncation of the remaining `456,789` nanoseconds.

Common precision levels:

| Type / Storage | Typical precision |
|---|---|
| `Instant` | Nanosecond |
| `LocalDateTime` | Nanosecond |
| `OffsetDateTime` | Nanosecond |
| `ZonedDateTime` | Nanosecond |
| `java.util.Date` | Millisecond |
| Some database columns | Millisecond or microsecond depending on column type/config |
| Epoch-millis systems | Millisecond |

If a database stores only microseconds, round-tripping through the database can drop the final three nanosecond digits. Integration tests must check actual database and driver precision, not just Jackson.

## 14. Timestamp Seconds and Milliseconds

When using numeric timestamps, define the unit explicitly. Several Java Time module features govern how timestamps are read and written:

- `SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`: when writing timestamps for supported types, controls nanosecond precision versus millisecond representation.
- `DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS`: controls how integer timestamps are interpreted; with the Java Time module, integers may be interpreted as seconds or milliseconds depending on the feature.
- Decimal timestamp values represent seconds along with a fractional second part.

Example mapper writing `Instant` as timestamps:

~~~java
ObjectMapper secondsMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .enable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .enable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();
~~~

Mapper using integer milliseconds:

~~~java
ObjectMapper millisMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .disable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS)
        .build();
~~~

The feature names contain `DATE` even though they apply to Java Time types in the module. Verify against your exact Jackson version and test the actual output for each specific type.

Do not exchange numeric timestamps unless the contract clearly specifies seconds versus milliseconds. A value like `1_800_000_000` means drastically different times if the two sides assume different units.

## 15. Testing Millisecond Timestamps and Precision Loss

Example testing an `Instant` whose nanoseconds are not an exact multiple of milliseconds:

~~~java
@Test
void documentsPrecisionLossWhenUsingEpochMilliseconds()
        throws Exception {
    Instant source =
            Instant.parse("2026-11-12T10:30:00.123456789Z");

    String json = millisMapper.writeValueAsString(source);
    Instant restored = millisMapper.readValue(json, Instant.class);

    Instant expected = Instant.ofEpochMilli(source.toEpochMilli());

    assertEquals(expected, restored);
    assertNotEquals(source, restored);
}
~~~

This test does not claim precision loss is a bug in every system. It documents an intentional millisecond contract. If the API needs nanoseconds, use ISO text or timestamps with fractional seconds and test the full fraction.

Avoid converting timestamps through `double` when exact precision must be preserved. Floating-point numbers have limited significant decimal digits. For high-precision timestamps, use ISO strings, integer units with an explicit convention, or decimal representations handled via `BigDecimal`.

## 16. Testing Fractional Parts of Varying Lengths

A thorough test suite should include timestamps with no fraction, millisecond, microsecond, and nanosecond fractions:

~~~java
static Stream<String> instantSamples() {
    return Stream.of(
            "2026-11-12T10:30:00Z",
            "2026-11-12T10:30:00.123Z",
            "2026-11-12T10:30:00.123456Z",
            "2026-11-12T10:30:00.123456789Z"
    );
}

@ParameterizedTest
@MethodSource("instantSamples")
void readsAndWritesInstantSamples(String text) throws Exception {
    Instant source = Instant.parse(text);

    String json = mapper.writeValueAsString(source);
    Instant restored = mapper.readValue(json, Instant.class);

    assertEquals(source, restored);
}
~~~

ISO formatters may trim trailing zeros in the fractional part when serializing. Therefore, if the contract demands a fixed lexical representation of exactly nine digits, use a fixed-pattern formatter/serializer and assert the exact string. If the contract only requires the same temporal value, compare `Instant` instead of demanding identical zero padding in text.

## 17. Testing LocalDate, LocalTime, and Date Boundaries

Local dates and times carry no zone, yet still have important edge cases:

- End of month and start of month.
- Leap day `02/29`.
- End of year and start of year.
- Midnight.
- Times with nanosecond fractions.
- Values outside business ranges.

Example:

~~~java
@ParameterizedTest
@ValueSource(strings = {
        "2024-02-29",
        "2026-01-01",
        "2026-12-31"
})
void roundTripsLocalDate(String text) throws Exception {
    LocalDate source = LocalDate.parse(text);

    String json = mapper.writeValueAsString(source);
    LocalDate restored = mapper.readValue(json, LocalDate.class);

    assertEquals(source, restored);
}
~~~

With `LocalTime`:

~~~java
@Test
void preservesLocalTimeFraction() throws Exception {
    LocalTime source = LocalTime.of(23, 59, 59, 999_999_999);

    String json = mapper.writeValueAsString(source);
    LocalTime restored = mapper.readValue(json, LocalTime.class);

    assertEquals(source, restored);
}
~~~

Do not convert `LocalDate` into `Instant` if business logic only stores a birth date, invoice date, or holiday. Attaching a zone can shift the date when converted to UTC or another region.

## 18. Using a Fixed Clock to Test Current-Time Logic

Do not call `LocalDate.now()` or `Instant.now()` directly inside testable logic if a `Clock` can be injected. System time makes tests depend on the execution date and default timezone.

Example service:

~~~java
public class ExpiryService {
    private final Clock clock;

    public ExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !expiresAt.isAfter(Instant.now(clock));
    }
}
~~~

Test:

~~~java
@Test
void evaluatesExpiryAtFixedInstant() {
    Clock clock = Clock.fixed(
            Instant.parse("2026-11-12T10:30:00Z"),
            ZoneId.of("UTC")
    );

    ExpiryService service = new ExpiryService(clock);

    assertTrue(service.isExpired(
            Instant.parse("2026-11-12T10:29:59Z")
    ));
    assertFalse(service.isExpired(
            Instant.parse("2026-11-12T10:30:01Z")
    ));
}
~~~

`Clock.fixed` keeps the current time constant across runs. If business logic needs a local date, create a `Clock` with the appropriate `ZoneId` and test the injected zone rather than relying on `ZoneId.systemDefault()`.

## 19. Testing @JsonFormat When a Contract Requires Custom Patterns

`@JsonFormat` can specify pattern, shape, locale, or timezone for a property:

~~~java
public record Appointment(
        @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ssXXX")
        OffsetDateTime startsAt
) {}
~~~

Pattern `XXX` formats offsets such as `+07:00`. Choose formatters suitable for the data type and contract. Do not use a pattern without an offset for data that must identify an instant.

If the pattern contains only local date and time without an offset, deserializing to `LocalDateTime` is clearer. If the target is `Instant` or `OffsetDateTime`, inputs must include enough information to determine an instant or have an explicit timezone rule.

Test annotations using the exact production mapper:

~~~java
@Test
void followsAppointmentPattern() throws Exception {
    Appointment appointment = new Appointment(
            OffsetDateTime.parse("2026-11-12T17:30:00+07:00")
    );

    String json = mapper.writeValueAsString(appointment);
    Appointment restored = mapper.readValue(json, Appointment.class);

    assertEquals(appointment.startsAt(), restored.startsAt());
}
~~~

`@JsonFormat` timezone can affect interpretation or formatting depending on type and serializer/deserializer. Do not add timezone annotations just to make tests pass; settle the contract first and assert the corresponding offset/instant.

## 20. Checking Default Timezones on the Mapper and JVM

A test can pass on a developer machine and fail in CI if the mapper relies on the JVM's default timezone. Configure the timezone explicitly if a context timezone is part of the contract:

~~~java
ObjectMapper utcMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

utcMapper.setTimeZone(TimeZone.getTimeZone("UTC"));
~~~

For `java.time` types, check both `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` and the context timezone. For legacy `Date`/`Calendar`, the context timezone also affects formatting/parsing.

Avoid mutating `TimeZone.setDefault()` inside a test suite, because it is global JVM state and can cause parallel tests to interfere with one another. If testing system-default-dependent behavior is unavoidable, run that test isolated in its own process and restore state carefully.

## 21. Testing Malformed Data and Invalid Dates/Times

Tests should cover:

- Non-existent month/day, such as `2026-02-30`.
- Out-of-range hour, such as `25:10`.
- Malformed offsets.
- Timestamps outside the target type's range.
- Local times inside a DST gap.
- Non-existent region IDs.
- Precision exceeding what the target system supports.
- Input missing an offset when the contract requires one.

Example:

~~~java
@Test
void rejectsInvalidLocalDate() {
    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue("\"2026-02-30\"", LocalDate.class)
    );
}
~~~

Specific exception types may be wrapped depending on serializer/deserializer and version. When verifying the exact error category, inspect the cause chain and exception path rather than relying solely on message text.

For a DST gap time, parsing `LocalDateTime` may succeed because `LocalDateTime` has no zone awareness. The error arises only when the application combines it with a `ZoneId` and enforces its gap policy. Therefore, test parsing and domain conversion as two separate cases.

## 22. Testing Multiple Zones While Preserving the Same Instant

A good check is taking a single `Instant` and rendering it across multiple regions:

~~~java
@Test
void sameInstantHasDifferentLocalRepresentations() {
    Instant instant = Instant.parse("2026-11-12T10:30:00Z");

    ZonedDateTime utc = instant.atZone(ZoneId.of("UTC"));
    ZonedDateTime hcm = instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
    ZonedDateTime paris = instant.atZone(ZoneId.of("Europe/Paris"));
    ZonedDateTime newYork = instant.atZone(ZoneId.of("America/New_York"));

    assertEquals(instant, utc.toInstant());
    assertEquals(instant, hcm.toInstant());
    assertEquals(instant, paris.toInstant());
    assertEquals(instant, newYork.toInstant());

    assertNotEquals(utc.toLocalDateTime(), hcm.toLocalDateTime());
}
~~~

This test ensures region conversion alters only local/offset display, not the instant. If code uses `withZoneSameLocal` instead of `atZone`/`withZoneSameInstant`, the instant would shift; the test will catch that bug.

## 23. Round-Trip Testing Is Not Always Sufficient

A test that serializes and deserializes with the same mapper can pass even when the JSON contract disagrees with external consumers. For example, a writer emits millisecond timestamps and a reader using the same mapper expects milliseconds; both sides pass round-tripping, yet an external consumer expecting seconds will be off by a factor of a thousand.

Therefore, tests should include three layers:

1. **Value round-trip:** object -> JSON -> object, verifying preserved types/precision/zones.
2. **Contract test:** asserting JSON text/number/offset/`ZoneId` matches the published format.
3. **Interoperability test:** reading payload fixtures created by external systems or using an independently configured reader to verify units and semantics.

Contract test example:

~~~java
@Test
void writesInstantAsIsoUtcString() throws Exception {
    Instant instant = Instant.parse("2026-11-12T10:30:00Z");

    String json = mapper.writeValueAsString(instant);

    assertEquals("\"2026-11-12T10:30:00Z\"", json);
}
~~~

If the format allows varying numbers of fractional digits, assert the parsed value or use a JSON parser instead of overly strict raw string matching.

## 24. Testing Compatibility When Changing Jackson Configuration

When changing temporal features, retain fixtures from previous contracts:

- ISO text with `Z`.
- ISO text with `+07:00` offset.
- Zoned text with region ID.
- Integer epoch milliseconds.
- Decimal epoch seconds.
- Timestamps with nanoseconds.
- `LocalDateTime` without offset.

Test reading old fixtures with the new mapper and test that the new writer produces output accepted by old consumers. Switching from timestamps to ISO text or from offset-only to zone-ID strings is a contract change requiring versioning or parallel support.

Do not use the same newly configured mapper on both sides of a compatibility test if the goal is verifying old-reader/new-writer behavior. Create independent mappers per contract version.

## 25. Combined Sample Test Suite

A JUnit test suite can be grouped cleanly:

~~~java
class JacksonDateTimeTest {
    private final ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
            .enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID)
            .build();

    @Test
    void instantKeepsNanoseconds() throws Exception {
        Instant value =
                Instant.parse("2026-11-12T10:30:00.123456789Z");

        String json = mapper.writeValueAsString(value);
        Instant restored = mapper.readValue(json, Instant.class);

        assertEquals(value, restored);
    }

    @Test
    void offsetDateTimeKeepsOffset() throws Exception {
        OffsetDateTime value =
                OffsetDateTime.parse("2026-11-12T17:30:00.123456789+07:00");

        String json = mapper.writeValueAsString(value);
        OffsetDateTime restored =
                mapper.readValue(json, OffsetDateTime.class);

        assertEquals(value, restored);
        assertEquals(value.getOffset(), restored.getOffset());
    }

    @Test
    void zonedDateTimeKeepsRegion() throws Exception {
        ZoneId zone = ZoneId.of("Europe/Paris");
        ZonedDateTime value = ZonedDateTime.of(
                2026, 7, 1, 12, 0, 0, 123_456_789, zone
        );

        String json = mapper.writeValueAsString(value);
        ZonedDateTime restored =
                mapper.readValue(json, ZonedDateTime.class);

        assertEquals(value, restored);
        assertEquals(zone, restored.getZone());
    }

    @Test
    void localDateTimeDoesNotGainZoneInformation() throws Exception {
        LocalDateTime value =
                LocalDateTime.of(2026, 11, 12, 17, 30, 0, 123_456_789);

        String json = mapper.writeValueAsString(value);
        LocalDateTime restored =
                mapper.readValue(json, LocalDateTime.class);

        assertEquals(value, restored);
    }
}
~~~

This test suite serves as a foundation. In production projects, add parameterized tests covering all regions, seasons, DST transitions, timestamp units, and precisions supported by the contract.

## 26. Common Date/Time Testing Mistakes

| Symptom | Common cause | How to check |
|---|---|---|
| Instant matches, yet offset differs | Mapper adjusts to context timezone | Inspect `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` |
| `ZonedDateTime` loses `Europe/Paris` | Output emits offset only, omitting region ID | Inspect `WRITE_DATES_WITH_ZONE_ID` and JSON |
| `LocalDateTime` interpreted as UTC | Application implicitly attaches a default zone | Inspect conversion logic outside Jackson |
| Timestamp off by a factor of 1000 | Confusing seconds and milliseconds | Inspect `READ`/`WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS` |
| Nanoseconds lost | Using epoch millis, `Date`, or lower-precision DB columns | Assert `getNano()` and check storage layer |
| Tests pass locally but fail in CI | Relying on system default timezone/JDK tzdb | Configure zone explicitly and pin runtime |
| DST `02:30` silently becomes `03:30` | Local time falls inside a gap | Check `ZoneRules` and gap policy |
| `01:30` is ambiguous | Local time falls inside an overlap | Check both valid offsets |
| Round-trip passes, yet consumer fails | Writer and reader share the same wrong convention | Add contract/interoperability tests |
| Date shifts by one day from `LocalDateTime` | Converting instants across midnight boundaries | Check data types and display region |

## 27. Date/Time Test Design Workflow

When adding temporal properties to a DTO or API:

1. Determine whether the data is a calendar date, local time, offset, region zone, or instant.
2. Pick the right Java type: `LocalDate`, `LocalTime`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, or `Instant`.
3. Finalize the JSON representation: ISO text, timestamp seconds/milliseconds, or a custom format.
4. Register `JavaTimeModule` and configure the mapper to match production.
5. Decide whether to preserve offsets/`ZoneId` or normalize to UTC.
6. Test multiple regions, including regions with and without DST.
7. Test both DST gaps and overlaps if business logic uses local times.
8. Test nano/micro/milliseconds and limits of databases or downstream systems.
9. Use `Clock.fixed` for logic depending on current time.
10. Test old payloads and contracts across different writer/reader versions.

Do not use a single round-trip test to represent every date/time type. Each type has its own invariants.

## 28. Key Takeaways

`Instant` is an absolute point in time; `LocalDateTime` is merely a local clock time; `OffsetDateTime` retains an offset; `ZonedDateTime` retains a `ZoneId` along with region rules. Choose the right type before choosing a serializer.

With Jackson, register `JavaTimeModule` and explicitly decide on `WRITE_DATES_AS_TIMESTAMPS`, `WRITE_DATES_WITH_ZONE_ID`, `WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS`, `READ_DATE_TIMESTAMPS_AS_NANOSECONDS`, and `ADJUST_DATES_TO_CONTEXT_TIME_ZONE`. Test instants, local fields, offsets, region `ZoneId`s, and nanoseconds separately.

Use `ZoneRules` to test DST gaps and overlaps; a local time may not exist or may occur twice. Use `Clock.fixed` to test current time, configure timezones explicitly, and avoid global JVM state. Finally, verify value round-trips, JSON contracts, and interoperability with independent readers to catch unit mismatches or precision loss.
