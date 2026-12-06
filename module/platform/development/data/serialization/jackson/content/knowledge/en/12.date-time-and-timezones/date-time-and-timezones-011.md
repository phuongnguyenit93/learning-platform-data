# Managing Time Format Changes Across API Versions

Dates and times are part of the data contract, not just property types in Java. An API may return points in time as ISO-8601 strings, epoch timestamps, dates without times, or dates and times with timezones. When formats change across API versions, clients can parse incorrectly, misinterpret timezones, lose precision, or interpret the same value as a different point in time.

With Jackson, converting Java types to JSON and back can be configured using the Java Time module, annotations, serializers/deserializers, and version-specific DTOs. However, Jackson only executes the mapping rules that are configured. It does not decide the business meaning of a point in time, cannot infer a missing timezone, and cannot guarantee that a format change is compatible with every client.

To manage changes safely, first determine whether the data represents **an absolute point in time**, **local date and time**, **a calendar date**, or **time tied to a geographic region**. Only then choose the Java type, JSON format, and corresponding versioning strategy.

## 1. Time Format Is Part of the API Contract

Suppose an API returns the field:

```json
{
  "eventTime": "2026-11-12T09:30:00"
}
```

This string has a date and time but no offset or timezone. Clients cannot tell whether it is 09:30 in Ho Chi Minh City, UTC, or another timezone. If the server silently changes the string to:

```json
{
  "eventTime": "2026-11-12T02:30:00Z"
}
```

the meaning of the field has changed: the new string identifies a UTC point in time, whereas the old string only represented an unspecified local time. This is not simply a change of separator or display style.

A temporal contract must specify at least:

| Component | Questions to Lock Down |
|---|---|
| Semantics | Is this an instant, local date-time, calendar date, or regional schedule? |
| JSON Type | String, epoch number, or object structure? |
| Format | Which ISO-8601 variant, which specific pattern, are fractional seconds included? |
| Timezone | UTC, fixed offset, or named timezone like Asia/Ho_Chi_Minh? |
| Precision | Seconds, milliseconds, microseconds, or nanoseconds? |
| Missing/Null Values | Is the field required; what does null mean? |
| Valid Range | Which offsets, years, or out-of-bounds values are accepted? |
| Compatibility | Can old clients read the new format; does the new server continue accepting the old format? |

Do not change a format merely because another format looks easier to read. If a change affects the meaning or a client's ability to parse, treat it as a contract change and plan versioning.

## 2. Choosing Java Types by Temporal Semantics

Before choosing a JSON format, choose the right Java type. Types in java.time cannot be substituted arbitrarily for one another.

| Java Type | Representation | Uniquely identifies an instant? | Example |
|---|---|---:|---|
| Instant | Point on the UTC timeline | Yes | Time an event occurred. |
| OffsetDateTime | Date and time with UTC offset | Yes | 2026-11-12T09:30:00+07:00. |
| ZonedDateTime | Date and time with timezone ID | Yes, after applying region rules | Schedule in Asia/Ho_Chi_Minh. |
| LocalDateTime | Local date and time, no offset | No | 09:30 on Nov 12 on a local clock. |
| LocalDate | Calendar date, no time | Not an instant | Birth date, invoice date. |
| LocalTime | Time of day, no date | Not an instant | Opening hours. |
| Duration | Time span in seconds/nanoseconds | Not a point in time | 15-minute processing time. |
| Period | Time span in calendar years/months/days | Not a point in time | One-month term. |

### 2.1. Instant and OffsetDateTime

If a field represents when an event occurred, Instant is usually the appropriate type. It stores a point on the timeline and carries no user display timezone.

OffsetDateTime stores date and time with an offset. For example, 2026-11-12T09:30:00+07:00 and 2026-11-12T02:30:00Z represent the same instant while retaining different offset representations.

```java
Instant instant = Instant.parse("2026-11-12T02:30:00Z");

OffsetDateTime localOffset = OffsetDateTime.parse(
    "2026-11-12T09:30:00+07:00"
);

System.out.println(instant.equals(localOffset.toInstant())); // true
```

If the API needs to preserve the offset sent by the client, OffsetDateTime may fit better than Instant. If the API only needs to identify an absolute point in time and the output convention is UTC, Instant makes the intent clear.

### 2.2. ZonedDateTime and Timezone ID

An offset like +07:00 only tells the difference from UTC at one point in time. It does not store historical rules or DST rules for a geographic region.

ZonedDateTime can retain a timezone ID such as Asia/Ho_Chi_Minh, Europe/Paris, or America/New_York. This matters for recurring schedules or appointments that must follow local time when DST rules change.

If business logic requires "09:00 branch local time every day", storing a LocalTime with a timezone ID may be more accurate than storing a fixed instant. If business logic requires "when the event occurred", storing an instant is usually more accurate.

### 2.3. LocalDateTime Has No Timezone on Its Own

LocalDateTime fits when the data is truly a local calendar date and time and does not represent an instant. Examples include opening hours at 09:00, or an input field not yet associated with a timezone.

Do not automatically convert LocalDateTime to UTC by assuming the server's default timezone. The same LocalDateTime can map to different instants in different regions; certain times may even be non-existent or repeated during daylight saving transitions.

If an existing API returns LocalDateTime while clients interpret it as an instant, that is a contract ambiguity requiring documentation and migration, not something fixable merely by swapping annotations.

## 3. Common JSON Date-Time Forms

A point in time can be represented in several ways.

### 3.1. ISO-8601 Strings

This is the most common and readable approach:

```json
{
  "occurredAt": "2026-11-12T02:30:00Z",
  "localAppointment": "2026-11-12T09:30:00+07:00",
  "businessDate": "2026-11-12"
}
```

Advantages:

- Can express offset or Z when the field represents an instant.
- Easy to read during debugging and logging.
- Can preserve fractional seconds with defined precision.
- Compatible with many client libraries and languages.

What must be specified is the exact format: whether Z is mandatory, whether non-UTC offsets are allowed, whether seconds are required, and the maximum number of fractional digits.

### 3.2. Numeric Epoch Timestamps

An API can use milliseconds or seconds since the Unix epoch:

```json
{
  "occurredAtEpochMillis": 1794450600000
}
```

Epoch numbers require a clear unit convention. 1794441000 can be seconds, whereas 1794441000000 can be milliseconds; without stating the unit in the field name or schema, clients can easily get confused.

Epoch represents an instant, retaining neither the original offset nor timezone. If the client needs to display in a region, the client must convert the instant to the appropriate timezone.

### 3.3. Multi-Component Objects

Some APIs choose an object structure to express both time and timezone:

```json
{
  "localDateTime": "2026-11-12T09:30:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

This approach can be useful for appointments or recurring schedules. However, you must define how to handle invalid timezone IDs, repeated or non-existent times caused by DST, and tz database updates.

## 4. How Does Jackson Support Java Time?

In Jackson 2.x, types in java.time are normally supported through the jackson-datatype-jsr310 module, which provides JavaTimeModule.

Typical Maven dependency:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
```

If the project uses the Jackson BOM or a framework BOM, let dependency management select compatible versions instead of declaring scattered versions.

Registering the module:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule());
```

In frameworks, the module may be auto-registered via framework configuration. Verify that the actual mapper has the module instead of registering multiple different mappers with inconsistent behavior.

### 4.1. Choosing Strings Over Timestamps for Java Time

A common configuration when an API needs ISO strings:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

The WRITE_DATES_AS_TIMESTAMPS feature affects how date-time types supported by the module are serialized. When disabled, Java Time types are usually written as strings via their respective serializers. When enabled, some types may be written as numbers or arrays depending on type and configuration.

Do not rely on the defaults of a specific version or framework. Configure explicitly and test the actual JSON emitted by the API.

### 4.2. Per-Property Formatting with JsonFormat

When a field has a specific format, use the annotation:

```java
public class EventResponse {
    @JsonFormat(shape = JsonFormat.Shape.STRING)
    private Instant occurredAt;

    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd"
    )
    private LocalDate businessDate;
}
```

For OffsetDateTime, you can specify a pattern with an offset:

```java
public class AppointmentResponse {
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd'T'HH:mm:ssXXX"
    )
    private OffsetDateTime startsAt;
}
```

The pattern must match the type and contract. XXX represents the offset formatted as Z or +07:00 in corresponding cases. Omitting fractional seconds can round or truncate nano/micro/millisecond data depending on the serializer/format; decide precision clearly before using a fixed pattern.

JsonFormat does not automatically add a timezone to LocalDateTime. The timezone attribute in the annotation can affect interpretation/writing for certain types and serializers, but does not turn a local date-time without a zone into an instant with complete semantics. Choose the right Java type before configuring format.

## 5. Why Can Changing Formats Break Clients?

A temporal change can impact clients in multiple ways:

| Change | Risk to Clients |
|---|---|
| Offset-less string to string with Z | Clients may reinterpret the timezone or reject the new pattern. |
| Specific offset to UTC Z | Rigid parsers may require +/-HH:mm sign; display logic may change. |
| String to epoch number | Clients invoking string parsers may fail on data type. |
| Epoch seconds to epoch milliseconds | Clients still parse the number, yet the point in time is off by a factor of 1000. |
| Dropping fractional part | Loss of precision; two close events may end up with the same timestamp. |
| Increasing precision | Client parsers or schemas may cap digit counts. |
| Changing LocalDateTime to instant | Requires timezone rules; cannot convert old data accurately without region info. |
| Renaming field | Old clients cannot find the field. |
| Changing null to omitted field | Clients may distinguish differently between null and missing. |

Even when two strings represent the same instant, they can still be incompatible with clients using rigid formats. Conversely, two strings with identical form lacking an offset can be interpreted as different instants across environments.

## 6. Example Format Change Between API v1 and v2

Suppose API v1 returns points in time as ISO-8601 with offset:

```json
{
  "id": "evt-42",
  "occurredAt": "2026-11-12T09:30:00+07:00"
}
```

API v2 normalizes points in time to UTC:

```json
{
  "id": "evt-42",
  "occurredAt": "2026-11-12T02:30:00Z"
}
```

The two values represent the same instant. However, the change still needs to be evaluated based on how clients parse:

- Clients using a general ISO parser may accept both +07:00 offsets and Z.
- Clients expecting strings strictly with +07:00 may reject Z.
- Clients displaying the raw string instead of converting timezones may show users a difference.
- Clients using LocalDateTime may drop or mishandle the offset.

Version-specific DTOs clarify the contract:

```java
public record EventV1Response(
    String id,
    OffsetDateTime occurredAt
) {}

public record EventV2Response(
    String id,
    Instant occurredAt
) {}
```

Mappers for both versions should be configured explicitly. If OffsetDateTime's serializer keeps the offset and Instant's serializer writes UTC, the two DTOs express different intents directly in the Java types.

```text
Domain event (Instant)
        |
        +--> API v1 mapper --> V1 DTO / offset format
        |
        +--> API v2 mapper --> V2 DTO / UTC format
```

If the domain stores only Instant, returning the client's original offset requires storing additional offset or timezone metadata. The original offset cannot be recovered from Instant alone.

## 7. Versioning Strategies for Format Changes

There are multiple ways to version an API. Pick one consistent with the existing system; never change formats silently within the same contract already in use by clients.

### 7.1. Path-Based Versioning

Example:

```text
GET /api/v1/events/evt-42
GET /api/v2/events/evt-42
```

Each version has its own DTO and temporal rules. Advantages are clear routing, documentation, and observability. Disadvantages are having to maintain multiple versions during the transition period.

### 7.2. Media Type or Header Versioning

Example:

```http
Accept: application/vnd.example.event-v1+json
```

or:

```http
Accept: application/vnd.example.event-v2+json
```

The server chooses the representation by media type. This keeps URLs stable but requires clients and gateways to handle headers accurately, along with clear documentation on content negotiation.

### 7.3. Adding a New Field Within the Same Version

If the semantics of the old field can be kept intact, a transition period can introduce a new field:

```json
{
  "id": "evt-42",
  "occurredAt": "2026-11-12T09:30:00",
  "occurredAtUtc": "2026-11-12T02:30:00Z"
}
```

This is strictly an illustrative example. If the old occurredAt lacked a timezone, the server must not fabricate occurredAtUtc using an unannounced implicit timezone. There must be a rule determining the timezone from the data or from the contract. If it cannot be determined, return an error, mark data as unresolved, or version the representation.

When adding a field:

1. Publish the new field and its exact meaning.
2. Keep the old field during the compatibility window.
3. Guide clients to migrate to the new field.
4. Track usage of the old field if suitable telemetry exists.
5. Remove the old field only in an announced major/breaking release.

### 7.4. Do Not Silently Change the JSON Type of an Existing Field

Changing from:

```json
{ "occurredAt": "2026-11-12T02:30:00Z" }
```

to:

```json
{ "occurredAt": 1794450600000 }
```

changes the JSON type from string to number. Clients with strict schemas, models, or parsers can break immediately. If an epoch is needed, consider a new field whose name reflects the unit such as occurredAtEpochMillis or create a new representation version.

## 8. Maintaining Backward Compatibility When Receiving Temporal Data

The read side can often be more flexible than the write side. A new server can continue accepting the old format during migration while emitting the new format for the new API version.

For example, a legacy endpoint accepts ISO strings with offsets:

```java
OffsetDateTime parseLegacyOffset(String value) {
    return OffsetDateTime.parse(value);
}
```

If the old string is an offset-less LocalDateTime, you cannot call OffsetDateTime.parse and expect Java to guess the timezone. You must obtain the timezone from a contract-defined field/header/configuration:

```java
Instant toInstant(LocalDateTime local, ZoneId zone) {
    return local.atZone(zone).toInstant();
}
```

Decide clearly how to handle DST gap or overlap times. LocalDateTime.atZone has default rules to resolve some cases; if business logic needs to reject ambiguous times, check ZoneRules.getValidOffsets(local) and handle explicitly.

### 8.1. Using a Custom Deserializer When Multiple Input Formats Are Needed

If a field needs to accept both a legacy format and a new format during transition, you can write a dedicated deserializer. The example below accepts ISO offset date-time first, then tries the old local format with a clearly specified timezone:

```java
public final class EventTimeDeserializer
        extends JsonDeserializer<Instant> {

    private final ZoneId legacyZone = ZoneId.of("Asia/Ho_Chi_Minh");

    @Override
    public Instant deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        String text = parser.getValueAsString();
        if (text == null) {
            return (Instant) context.handleUnexpectedToken(
                Instant.class, parser
            );
        }

        try {
            return OffsetDateTime.parse(text).toInstant();
        } catch (DateTimeParseException offsetFailure) {
            try {
                LocalDateTime local = LocalDateTime.parse(
                    text, DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")
                );
                return local.atZone(legacyZone).toInstant();
            } catch (DateTimeParseException legacyFailure) {
                legacyFailure.addSuppressed(offsetFailure);
                return (Instant) context.handleWeirdStringValue(
                    Instant.class,
                    text,
                    "Expected an offset date-time or the documented legacy local format"
                );
            }
        }
    }
}
```

Registering on a DTO:

```java
public class EventRequest {
    @JsonDeserialize(using = EventTimeDeserializer.class)
    private Instant occurredAt;
}
```

This example assumes the legacy timezone is fixed by the contract. In real applications, do not hardcode Asia/Ho_Chi_Minh if legacy sources have different timezones. When timezone varies by tenant or request, pass it through a clearly scoped context or convert in the service layer.

### 8.2. Be Flexible on Input, Keep Output Stable

A useful migration strategy:

- Input parsers accept old and new formats during the transition period.
- Output serializers of an API version emit only one standard format.
- Logs/metrics track when the old format is still being used.
- Documentation clearly states the end-of-support date for the legacy format.

Do not let a serializer emit different formats depending on input data if the API requires a stable representation. If the original offset must be preserved, model the offset as intentional data rather than letting incidental parser behavior decide.

## 9. Version-Specific Serializers for API Versions

When API v1 and v2 have different output formats, separate DTOs are usually easier to understand than one global serializer full of conditional branches.

For example, v1 returns OffsetDateTime, v2 returns Instant:

```java
public record EventV1Response(
    String id,
    OffsetDateTime occurredAt
) {}

public record EventV2Response(
    String id,
    Instant occurredAt
) {}

public EventV1Response toV1(Event event, ZoneOffset publicOffset) {
    OffsetDateTime value = event.occurredAt().atOffset(publicOffset);
    return new EventV1Response(event.id(), value);
}

public EventV2Response toV2(Event event) {
    return new EventV2Response(event.id(), event.occurredAt());
}
```

Here publicOffset must come from the API contract or published configuration, not arbitrarily from the host machine's default timezone.

If formats must be strictly fixed, configure mappers/readers/writers per version:

```java
ObjectMapper apiMapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

ObjectWriter v1Writer = apiMapper.writerFor(EventV1Response.class);
ObjectWriter v2Writer = apiMapper.writerFor(EventV2Response.class);
```

If the same Java type must be serialized in two different formats, use two DTO representations or two writers with separate configurations. Avoid mutating a shared ObjectMapper's configuration between requests to pick a format version; that creates race conditions and makes output depend on request order.

## 10. Precision and Rounding When Changing Formats

Time can store nanoseconds in Java Instant, while an API or database might retain only milliseconds or seconds. Format changes often entail precision changes.

Example:

```text
2026-11-12T02:30:00Z
2026-11-12T02:30:00.123Z
2026-11-12T02:30:00.123456789Z
```

Three strings have different representation precisions. If v1 returns only seconds and v2 returns nanoseconds, new clients get more detail while old clients may fail to parse or fail to preserve precision on round-trips.

When designing:

- Identify the precision stored in the database and domain model.
- Identify the precision promised by the public API.
- Do not assume clients will preserve nanoseconds just because JSON has many digits.
- If precision reduction is required, specify truncation or rounding.
- Do not use epoch numbers without publishing unit and precision.

Example truncating to milliseconds before emitting from an API:

```java
Instant apiValue = eventTime.truncatedTo(ChronoUnit.MILLIS);
```

Truncation and rounding are two different behaviors. If rounding is needed, define an explicit rule and test boundary values. Do not let a JsonFormat pattern drop data accidentally without intent.

## 11. Timezones, Offsets, and DST During Migration

One of the most dangerous mistakes is changing the default timezone without changing the field name or API version.

### 11.1. Offset Is Not Timezone

Offset +07:00 is an offset value. Asia/Ho_Chi_Minh is a timezone ID with a set of regional rules. In regions with DST, the offset can vary by date. A single offset is insufficient to reconstruct all future or historical rules of a region.

### 11.2. Local Time Can Be Ambiguous

In DST regions, when clocks fall back, a local time can occur twice. When clocks spring forward, a local time interval may not exist. If an API receives LocalDateTime and ZoneId, specify:

- Reject invalid times?
- Choose earlier or later offset when a time occurs twice?
- Automatically adjust gapped times or return a validation error?

Do not leave these choices implicitly dependent on implementation details or timezone database versions.

### 11.3. Storing Both Instant and Timezone When Both Are Needed

An appointment may need both an instant for execution and a timezone for display:

```json
{
  "startsAt": "2026-11-12T02:30:00Z",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Instant answers "when does the event occur on the timeline"; timezone answers "under which region's rules should it be displayed". If the user changes timezones or regional rules update, the application can still determine the chosen semantics.

## 12. Handling Old Fields, New Fields, and Nulls

When an API version changes, not only the string format changes. Fields may be renamed, added, or removed. Behavior must be defined for:

| Payload | Questions to Answer |
|---|---|
| Missing temporal field | Use default, keep old value, or report error? |
| Field has null | Does it mean clear, unknown, or not applicable? |
| Field is empty string | Rejected or treated as missing? |
| Field has old format | Continue accepting during migration? |
| Field has new format | Does old version reject or ignore? |
| Both old and new fields appear together | Which field takes precedence; verify they are equivalent? |

If temporarily emitting both fields:

```json
{
  "occurredAtLegacy": "2026-11-12T09:30:00+07:00",
  "occurredAt": "2026-11-12T02:30:00Z"
}
```

The server should ensure both fields represent the same instant. If a client sends both in a request and they conflict, return a clear error rather than silently picking one field. If the new field is the source of truth, documentation must publish the precedence order and when the old field will be deprecated.

## 13. Phased Migration

A migration plan can be divided into phases:

### Phase 1: Inventory and Contract Definition

1. Find all endpoints/messages using dates and times.
2. Record the Java types, actual JSON formats, and applied timezones.
3. Classify each field as instant, local date-time, date, time, or duration.
4. Check whether existing clients parse via general ISO or rigid patterns.
5. Determine precision and null/missing behavior.

### Phase 2: Adding Server-Side Compatibility

1. Add parsers accepting both new and old formats if semantics can be determined safely.
2. Create separate DTOs or readers for the new version.
3. Standardize the output of each API version.
4. Add metrics/logs without sensitive data to identify clients still sending the old format.
5. Write tests for old payloads, new payloads, and ambiguous cases.

### Phase 3: Migrating Clients

1. Publish the new format and parsing examples for each client language.
2. Release client SDKs supporting the new format.
3. Migrate clients in cohorts and monitor parsing errors.
4. Keep the transition window long enough for client release lifecycles.

### Phase 4: Retiring the Old Format

1. Verify no valid clients remain on the old format or that approved exceptions exist.
2. Announce the deprecation/removal date.
3. Remove legacy parsers and old fields in the appropriate API version.
4. Keep contract tests for versions still supported.

If the change is a breaking change, create a new API version or use an existing representation versioning mechanism in the system. Do not rely on most clients being able to parse it as an excuse to change contracts silently.

## 14. Testing Temporal Contracts

Tests must check both the deserialized Java values and the actual serialized JSON. Object-to-object tests alone are not enough to verify public formats.

### 14.1. ISO Offset Round-Trip Test

```java
@Test
void readsAndWritesOffsetDateTime() throws Exception {
    ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    String json = """
        {"occurredAt":"2026-11-12T09:30:00+07:00"}
        """;

    EventV1Response event =
        mapper.readValue(json, EventV1Response.class);

    assertEquals(
        OffsetDateTime.parse("2026-11-12T09:30:00+07:00"),
        event.occurredAt()
    );

    String output = mapper.writeValueAsString(event);
    JsonNode tree = mapper.readTree(output);
    assertEquals(
        "2026-11-12T09:30:00+07:00",
        tree.path("occurredAt").asText()
    );
}
```

If the API promises to preserve the original offset, assertions must check the exact offset string. If the API promises only the instant, compare toInstant() without depending on offset representation.

### 14.2. Testing the Same Instant at Two Offsets

```java
@Test
void differentOffsetsCanRepresentSameInstant() {
    OffsetDateTime local =
        OffsetDateTime.parse("2026-11-12T09:30:00+07:00");
    OffsetDateTime utc =
        OffsetDateTime.parse("2026-11-12T02:30:00Z");

    assertEquals(local.toInstant(), utc.toInstant());
}
```

This test prevents string comparison when business logic requires comparing absolute points in time.

### 14.3. Precision Test

```java
@Test
void apiPrecisionIsMilliseconds() {
    Instant source = Instant.parse("2026-11-12T02:30:00.123456789Z");
    Instant apiValue = source.truncatedTo(ChronoUnit.MILLIS);

    assertEquals(
        Instant.parse("2026-11-12T02:30:00.123Z"),
        apiValue
    );
}
```

### 14.4. Local Time and Timezone Test

```java
@Test
void convertsLocalDateTimeUsingDocumentedZone() {
    LocalDateTime local =
        LocalDateTime.parse("2026-11-12T09:30:00");
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

    Instant actual = local.atZone(zone).toInstant();

    assertEquals(
        Instant.parse("2026-11-12T02:30:00Z"),
        actual
    );
}
```

If the API accepts regions with DST, add tests for gaps/overlaps per business rules. Do not test only a single winter or summer day.

### 14.5. Compatibility Matrix Testing

| Server | Client | What to Verify |
|---|---|---|
| v1 | client v1 | Old format continues working during support window. |
| v2 | client v2 | New format is parsed correctly. |
| v2 receiving old request | client v1 | Legacy parser works if compatibility was promised. |
| v1 receiving new request | client v2 | Clear error or documented fallback; do not guess formats. |
| v2 output for client v1 | client v1 | Only performed if new format is proven compatible. |

Additional test cases:

- Z, positive offsets, and negative offsets.
- Timestamps with/without fractional seconds.
- Milliseconds and nanoseconds.
- End-of-month dates, leap years, and day boundaries.
- LocalDate without timezone.
- Missing fields, null, and empty strings.
- Out-of-range values or invalid formats.
- Non-existent timezone IDs.
- DST gaps/overlaps in DST-observing regions.

## 15. Documenting Formats for Clients

Each temporal field should have a specific enough description so clients never have to guess.

Example documentation for occurredAt in API v2:

```yaml
occurredAt:
  type: string
  format: date-time
  description: >
    Event timestamp in UTC. Returned in ISO-8601 format
    with a Z suffix. Maximum precision is milliseconds.
  example: "2026-11-12T02:30:00.123Z"
```

If using epoch:

```yaml
occurredAtEpochMillis:
  type: integer
  format: int64
  description: >
    Milliseconds since Unix epoch UTC (1970-01-01T00:00:00Z).
  example: 1794450600123
```

The date-time format in OpenAPI typically represents RFC 3339 date-time. Verify whether client code generation tools support the required offset/precision types; schema is only part of the contract—examples and timezone descriptions must still be explicit.

## 16. Design Mistakes to Avoid

**Using LocalDateTime for an absolute event.** Without an offset or timezone, the instant cannot be determined. Choose Instant or OffsetDateTime when an absolute point in time is needed.

**Using the server's default timezone to convert old data.** Deployment environments can have differing timezones; conversion results will change across dev machines, CI, and production.

**Changing epoch seconds to milliseconds while keeping the same field name.** JSON remains a number, so clients may not throw errors while points in time become wildly inaccurate.

**Changing string formats within the same API version without checking clients.** Rigid parsers or older SDKs can stop working.

**Allowing multiple formats without specifying precedence.** Clients can send conflicting old and new fields; the server must not silently pick one value.

**Using JsonFormat to solve a missing timezone.** Formatting annotations cannot recover timezone information that was never sent.

**Using one mutable ObjectMapper across multiple versions.** Changing configuration between requests can produce unstable output; use separate DTOs/readers/writers or fixed configured mappers.

**Dropping precision without notice.** Clients may rely on precision for sorting or deduplicating events.

## 17. Decision Checklist Before Changing Formats

- [ ] Identified whether the field is an instant, local date-time, date, time, or duration.
- [ ] Selected the appropriate Java type (Instant, OffsetDateTime, ZonedDateTime, LocalDateTime, ...).
- [ ] Specified JSON string or number and the exact format.
- [ ] If using epoch, stated seconds/milliseconds and precision clearly.
- [ ] Defined timezone/offset and DST handling rules.
- [ ] Defined precision, rounding/truncation, and range.
- [ ] Defined behavior for missing fields, null, and empty strings.
- [ ] Checked whether existing clients and SDKs use rigid format parsers.
- [ ] Chosen path/header versioning or an additive field strategy.
- [ ] Created separate DTOs/serializers if versions have different representations.
- [ ] Configured JavaTimeModule and mapper explicitly.
- [ ] Written serialization, deserialization, round-trip, and compatibility matrix tests.
- [ ] Documented input/output examples and legacy format retirement plan.

## 18. Core Principles

Changing time formats across API versions must start from data semantics. An instant, a local time, and a calendar date are three different concepts; changing Java types or JSON formats without distinguishing them can change actual points in time.

Use the right java.time types, configure JavaTimeModule and Jackson formats explicitly, maintain separate DTOs/representations when API versions have different contracts, and convert local times only when the timezone has been determined. During migration, servers can accept old and new formats if clear conversion rules exist, yet each API version's output should remain stable. Test precision, offsets, timezones, null/missing values, and older clients before retiring legacy formats.
