# Controlling Date/Time Formats, Field Names, and Null Policies

When Jackson is integrated into Spring, JSON requests and responses become part of the API contract. That contract specifies more than Java class names and field types. It also specifies how dates and times are represented, which Java properties correspond to which JSON names, and how the application interprets missing or null fields.

If these rules are not designed explicitly, two services can read the exact same JSON into different values. For example, a timestamp with a `+07:00` offset might get normalized to UTC; a field renamed by a naming strategy might prevent older clients from sending the right key; or ignored nulls might prevent an update operation from clearing a value as intended.

In Spring, three layers must work together:

- **Jackson mapping** converts between JSON and Java, including date/time, property names, and null handling.
- **Spring MVC/WebFlux binding** routes request bodies, query parameters, and path variables into the right conversion path.
- **Validation and business logic** verify that mapped data is valid and permitted for use.

This lesson focuses on defining those rules consistently, testing them, and avoiding unintended wire contract changes.

## 1. Three Parts of a JSON Contract

Suppose an API accepts a profile:

~~~json
{
  "display_name": "An",
  "birth_date": "1998-04-12",
  "registered_at": "2026-11-12T08:30:00Z",
  "middle_name": null
}
~~~

A Java DTO can represent it as:

~~~java
public class ProfileRequest {
    private String displayName;
    private LocalDate birthDate;
    private Instant registeredAt;
    private String middleName;

    // Getters and setters.
}
~~~

Three separate decisions exist here:

1. **Date/time format**: `birth_date` is strictly a calendar date; `registered_at` is an absolute instant in time.
2. **Field names**: `displayName` maps to `display_name`.
3. **Null policy**: What does sending `middle_name` as `null` mean? Is it ignored, used to clear the current value, or rejected?

If these decisions are left to defaults scattered across multiple places, contracts can diverge across request DTOs, response DTOs, batch jobs, and message consumers. Define them intentionally and back them with tests.

## 2. Choosing the Right Java Type for Date/Time

Before configuring formatting, pick the Java type matching the data's meaning. Date/time types are not interchangeable.

| Java Type | Meaning | Common Wire Value Example |
|---|---|---|
| `LocalDate` | Calendar date without time or timezone | `2026-11-12` |
| `LocalTime` | Time of day without date/timezone | `09:30:00` |
| `LocalDateTime` | Local date and time without offset/timezone | `2026-11-12T09:30:00` |
| `OffsetDateTime` | Date and time with UTC offset | `2026-11-12T09:30:00+07:00` |
| `ZonedDateTime` | Date and time tied to a `ZoneId` and timezone rules | `2026-11-12T09:30:00+07:00[Asia/Ho_Chi_Minh]` |
| `Instant` | A point on the UTC timeline | `2026-11-12T02:30:00Z` |
| `Duration` | Time span in seconds/nanoseconds | `PT15M` |
| `Period` | Time span in years/months/days | `P1Y2M` |

### 2.1. Use LocalDate for birth dates, invoice dates, and calendar dates

A birth date or invoice date does not represent a specific instant in time. Use `LocalDate`:

~~~java
private LocalDate birthDate;
~~~

JSON:

~~~json
{
  "birthDate": "1998-04-12"
}
~~~

Never use `Date` or `Instant` for a birth date when there is no time or timezone. A calendar date can shift to the previous or next day if interpreted as a timestamp and converted across timezones.

### 2.2. Use Instant for absolute instants

When recording when a transaction occurred, `Instant` is an explicit choice:

~~~java
private Instant createdAt;
~~~

The ISO-8601 wire format typically uses UTC with a `Z` suffix:

~~~json
{
  "createdAt": "2026-11-12T02:30:00Z"
}
~~~

`Instant` does not preserve the sender's original timezone. It represents a point on the timeline. If you need to know which timezone the user entered the time in, store a `ZoneId` or offset separately per contract.

### 2.3. Use OffsetDateTime when the client's offset matters

`OffsetDateTime` preserves offsets such as `+07:00` or `-05:00`:

~~~java
private OffsetDateTime scheduledAt;
~~~

JSON:

~~~json
{
  "scheduledAt": "2026-11-12T09:30:00+07:00"
}
~~~

Both `09:30+07:00` and `02:30Z` represent the same instant, yet their offsets are presented differently. If the application needs to preserve the offset sent by the client, verify timezone adjustment settings during deserialization.

### 2.4. LocalDateTime does not identify an absolute instant

`LocalDateTime` contains only local date and time. It has neither an offset nor a timezone.

~~~json
{
  "meetingTime": "2026-11-12T09:30:00"
}
~~~

You cannot derive an unambiguous UTC instant from this value without knowing the timezone. If a system uses `LocalDateTime` for appointments, the contract must specify where the timezone comes from: tenant config, location, user profile, or a separate field.

Never silently assume `LocalDateTime` is UTC or the server's local timezone. Behavior can change when the application runs in a different environment.

### 2.5. An offset is not the same as a ZoneId

`OffsetDateTime` stores the UTC offset at that instant. A `ZoneId` such as `Europe/Paris` or `Asia/Ho_Chi_Minh` also captures historical and future timezone rules, including daylight saving time where applicable.

If business logic needs the region's timezone to compute future schedules, storing an offset alone may be insufficient. You can store:
- `LocalDateTime` for the local wall-clock schedule.
- `ZoneId` for the location.
- Or `ZonedDateTime` under a clearly published wire format.

Choose the type by business meaning, not merely by whatever JSON string happens to be present.

## 3. Registering java.time Support in Jackson

Types in `java.time` are supported via Jackson's Java Time module, usually the `jackson-datatype-jsr310` dependency.

With Maven:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
~~~

If the project uses the Jackson BOM or Spring Boot dependency management, let it select the compatible version instead of declaring a standalone version.

With a standalone `ObjectMapper`, register `JavaTimeModule`:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
~~~

Or use module discovery:

~~~java
ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();
~~~

In Spring Boot, Jackson auto-configuration usually registers classpath modules automatically on the Boot-created mapper. Avoid registering modules redundantly without reason; inspect the application's actual configuration.

If you encounter an error stating a Java 8 date/time type is not supported, confirm the Java Time dependency is present and the mapper in use is actually the configured one. A custom self-created `ObjectMapper` may not inherit configurations/modules set up automatically by Spring Boot.

## 4. Using ISO-8601 as the Default Wire Format

ISO-8601 is a solid default for most APIs because it is readable, defines offset conventions, and is broadly supported across platforms.

Example:

~~~json
{
  "date": "2026-11-12",
  "localTime": "09:30:00",
  "localDateTime": "2026-11-12T09:30:00",
  "offsetDateTime": "2026-11-12T09:30:00+07:00",
  "instant": "2026-11-12T02:30:00Z"
}
~~~

For Java Time, Jackson normally serializes to ISO strings when timestamp mode is disabled. You can configure:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
        .build();
~~~

The two features serve different roles:

- `WRITE_DATES_AS_TIMESTAMPS` controls whether date/time values serialize as numeric/array timestamps instead of strings.
- `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` affects whether certain offset/zoned date/time types are adjusted to the context timezone during deserialization.

If an API needs to preserve the offset sent in `OffsetDateTime`, inspect and configure adjustment accordingly. Do not assume all date/time types need the same timezone preservation; `Instant` inherently represents a UTC point in time.

## 5. Configuring Date/Time in Spring Boot

With Spring Boot, many Jackson rules can be configured in `application.yml`:

~~~yaml
spring:
  jackson:
    time-zone: UTC
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: non_null
    serialization:
      write-dates-as-timestamps: false
    deserialization:
      adjust-dates-to-context-time-zone: false
      fail-on-null-for-primitives: true
~~~

Meaning:
- `time-zone`: sets the default timezone for timezone-dependent date/time types.
- `property-naming-strategy`: applies a global property naming convention.
- `default-property-inclusion`: controls whether null properties are serialized.
- `write-dates-as-timestamps`: disables numeric timestamp representation for serializers honoring this feature.
- `adjust-dates-to-context-time-zone`: avoids automatically shifting certain offset values to the context timezone.
- `fail-on-null-for-primitives`: rejects explicit JSON `null` when the target is a primitive.

Spring Boot properties can change across versions and Jackson release lines. Confirm supported properties in your project version; in particular, do not assume `spring.jackson.date-format` applies identically to both `java.util.Date` and every `java.time` type.

### 5.1. date-format is not a universal rule for all temporal types

`spring.jackson.date-format` primarily configures `DateFormat` for legacy date types such as `java.util.Date`. The Java Time module uses its own serializers/deserializers and may require `@JsonFormat` or module-level configuration.

Therefore, if an API uses `Date`, `LocalDate`, `Instant`, and `OffsetDateTime`, never set `date-format` alone and expect every field to share the same representation. Test each type.

### 5.2. Customizing Jackson with a builder customizer

When Java configuration is needed instead of YAML, Spring Boot with Jackson 2 supports `Jackson2ObjectMapperBuilderCustomizer`:

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.timeZone(TimeZone.getTimeZone("UTC"));
            builder.featuresToDisable(
                    SerializationFeature.WRITE_DATES_AS_TIMESTAMPS,
                    DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE
            );
        };
    }
}
~~~

The customizer applies to the builder Spring Boot uses to create the auto-configured mapper. This is usually the right approach when adding rules while preserving Boot's modules and defaults.

If the application uses Spring Boot / Jackson 3 or a custom MVC/WebFlux setup, class names and extension points may differ. Follow your actual version's APIs instead of copying Jackson 2 config into a Jackson 3 project.

## 6. Using @JsonFormat for Per-Property Formats

When a specific field needs a custom format, use `@JsonFormat`:

~~~java
public class ReportRequest {

    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "yyyy-MM-dd")
    private LocalDate reportDate;

    @JsonFormat(
            shape = JsonFormat.Shape.STRING,
            pattern = "yyyy-MM-dd'T'HH:mm:ssXXX"
    )
    private OffsetDateTime submittedAt;

    // Getters and setters.
}
~~~

JSON:

~~~json
{
  "reportDate": "2026-11-12",
  "submittedAt": "2026-11-12T09:30:00+07:00"
}
~~~

Patterns follow `DateTimeFormatter` symbols:
- `yyyy`: year.
- `MM`: month.
- `dd`: day.
- `HH`: hour 00–23.
- `mm`: minute.
- `ss`: second.
- `XXX`: offset such as `Z` or `±HH:MM`.

Distinguish `MM` (month) from `mm` (minute). Mixing these two symbols up is a common formatting bug.

For standard ISO formats, declaring a pattern is usually unnecessary if default serializers already match the contract. Use explicit patterns only when the API or a partner system requires a specific representation.

### 6.1. Do not use one pattern for every type

`LocalDate` has no time or offset. `Instant` is a UTC instant. `OffsetDateTime` carries an offset. A pattern containing timezone/offset tokens does not mean the same thing for every type.

Pick patterns per Java type:
- `LocalDate`: `yyyy-MM-dd`.
- `LocalTime`: `HH:mm:ss` or with fractional seconds if needed.
- `LocalDateTime`: `yyyy-MM-dd'T'HH:mm:ss`.
- `OffsetDateTime`: offset-aware format such as `yyyy-MM-dd'T'HH:mm:ssXXX`.

If nanosecond precision must be preserved, specify fractional second digits and test round-trip behavior. Avoid truncating sub-second digits merely because the UI omits them if the backend needs that precision.

### 6.2. @JsonFormat and timezones

For legacy `Date`, the timezone in `@JsonFormat` directly affects formatting/parsing. For Java Time, behavior depends on the specific type and serializer/deserializer; `LocalDate` has no timezone to convert.

Do not attach a `UTC` timezone to every field just for "consistency". Distinguish:
- Absolute instants: typically serialized in UTC.
- Local times: require business-defined `ZoneId`.
- Calendar dates: no timezone conversion.

## 7. Spring @DateTimeFormat Differs from @JsonFormat

This is a critical distinction in Spring integration:

- `@JsonFormat` controls Jackson when serializing/deserializing JSON bodies.
- `@DateTimeFormat` typically controls Spring `ConversionService` when binding query parameters, path variables, or form data.

Request body example:

~~~json
{
  "date": "2026-11-12"
}
~~~

DTO:

~~~java
public class SearchRequest {

    @JsonFormat(pattern = "yyyy-MM-dd")
    private LocalDate date;

    // Getters and setters.
}
~~~

Query parameter:

~~~text
GET /reports?date=2026-11-12
~~~

Controller:

~~~java
@GetMapping("/reports")
public ReportResponse getReport(
        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate date
) {
    return reportService.findByDate(date);
}
~~~

Do not place only `@DateTimeFormat` on a DTO field and expect Jackson to honor it for JSON request bodies. The two binding paths are separate.

## 8. JSON Field Names and Java Property Names

Java property names and JSON field names do not have to match. For example, Java uses camelCase:

~~~java
private String displayName;
private Instant createdAt;
~~~

The API may use snake_case:

~~~json
{
  "display_name": "An",
  "created_at": "2026-11-12T02:30:00Z"
}
~~~

There are three common ways to define the mapping.

### 8.1. Global naming strategy

Configure `SNAKE_CASE`:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
        .build();
~~~

In Spring Boot:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
~~~

`displayName` will map to `display_name` and `createdAt` to `created_at`.

A naming strategy applies systematically to model properties handled by the mapper. This is convenient when the entire API shares one convention.

### 8.2. @JsonNaming for a single class

If only one DTO uses snake_case:

~~~java
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class ProfileResponse {
    private String displayName;
    private Instant createdAt;

    // Getters and setters.
}
~~~

Other classes can still use camelCase under the default mapper. This is useful when integrating with partners that follow a different naming convention.

### 8.3. @JsonProperty for a specific field

If only selected properties need custom names:

~~~java
public class PaymentResponse {

    @JsonProperty("transaction_id")
    private String transactionId;

    @JsonProperty("amount_cents")
    private Long amountCents;

    // Getters and setters.
}
~~~

`@JsonProperty` sets the JSON property name explicitly. It keeps the wire format stable even if Java identifiers are refactored or the global naming strategy changes.

Avoid mixing multiple naming rules without a clear convention. When annotations override a naming strategy, test the exact serialized and deserialized names.

## 9. Supporting Legacy Field Names with @JsonAlias

When an API renames a property, consumers may need to accept old names during a migration window.

~~~java
public class ProfileRequest {

    @JsonProperty("display_name")
    @JsonAlias({"displayName", "full_name"})
    private String displayName;

    // Getters and setters.
}
~~~

During deserialization, Jackson accepts the declared aliases. During serialization, the canonical name specified by `@JsonProperty` (`display_name`) is used.

This allows you to:
- Read payloads from older clients.
- Publish one canonical new name.
- Migrate clients incrementally.
- Avoid maintaining duplicate DTOs solely for field renames.

Aliases are an input-reading policy; they do not cause the serializer to emit all alias names. Set a deprecation deadline to remove aliases once clients migrate to the canonical name.

If a payload simultaneously sends multiple aliases for the same property, decide the expected behavior and test it. Do not let JSON key order arbitrarily determine which value the application accepts.

## 10. Distinguishing Field Names from Field Order

`@JsonPropertyOrder` can specify property order during serialization:

~~~java
@JsonPropertyOrder({
        "id",
        "display_name",
        "created_at"
})
public class ProfileResponse {
    // Properties.
}
~~~

Semantically, JSON objects should not depend on key ordering. However, fixed ordering can be helpful for:
- Snapshot tests.
- Readable logs.
- Legacy systems with non-compliant parsers.
- Documentation or examples.

Never rely on field ordering for security or validation. Consumers must look up properties by name, not by key position.

## 11. READ_ONLY and WRITE_ONLY for Directional Fields

Jackson can restrict a property to a single direction:

~~~java
public class UserResponse {

    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private Long id;

    private String displayName;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;
}
~~~

Meaning:
- `READ_ONLY`: serialized to JSON output, but ignored when reading JSON input.
- `WRITE_ONLY`: deserialized from JSON input, but omitted when serializing output.

This can be useful for sensitive or server-managed properties. Still, separate request DTOs and response DTOs are usually clearer when many fields differ between input and output.

Never use `READ_ONLY` as the sole authorization control. The service must still ensure clients cannot modify internal fields through other endpoints.

## 12. Null Policies Have Two Distinct Directions

A frequent confusion is that null behavior on serialization and null behavior on deserialization are two separate concerns.

### 12.1. Serialization inclusion: should nulls appear in JSON output?

`@JsonInclude` controls which properties appear in serialized JSON.

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class ProfileResponse {
    private String displayName;
    private String middleName;
}
~~~

If `middleName` is `null`, the output omits that field:

~~~json
{
  "displayName": "An"
}
~~~

Common options:

| Include | General Meaning |
|---|---|
| `ALWAYS` | Always include the property in output |
| `NON_NULL` | Omit properties with null values |
| `NON_ABSENT` | Omit nulls and absent values of supported wrapper types |
| `NON_EMPTY` | Omit nulls and values considered empty such as empty strings/collections |
| `NON_DEFAULT` | Omit values considered default per Jackson rules |

Global configuration in Spring Boot:

~~~yaml
spring:
  jackson:
    default-property-inclusion: non_null
~~~

Or on a class/field:

~~~java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
private List<String> tags;
~~~

`NON_EMPTY` differs from `NON_NULL`. An empty list is not null, yet it will be omitted from output under `NON_EMPTY`.

### 12.2. Deserialization: how is null handled in JSON input?

When JSON contains:

~~~json
{
  "middleName": null
}
~~~

Jackson must decide whether to:
- Assign `null` to the property.
- Skip the assignment and preserve the current value.
- Substitute an empty value.
- Throw an error.

You can use `@JsonSetter`:

~~~java
public class ProfileRequest {

    private String middleName;

    @JsonSetter(
            value = "middleName",
            nulls = Nulls.FAIL
    )
    public void setMiddleName(String middleName) {
        this.middleName = middleName;
    }
}
~~~

`Nulls.FAIL` rejects explicit `null` for this property. Other options:

- `SET`: assign `null` as usual.
- `SKIP`: skip the setter when input is `null`.
- `AS_EMPTY`: ask the deserializer for the target type's empty value.
- `FAIL`: throw a mapping error.
- `DEFAULT`: use the default policy.

Do not infer null input policy from `@JsonInclude`. `NON_NULL` governs output serialization only; it does not make Jackson reject `null` on input.

## 13. Distinguishing Missing, Null, and Empty

The following three payloads can carry different meanings:

~~~json
{}
~~~

~~~json
{"middleName": null}
~~~

~~~json
{"middleName": ""}
~~~

- **Missing**: client did not send the property.
- **Explicit null**: client sent the property with `null`.
- **Empty string**: client sent a zero-length string.

If a property has an initializer and the setter is not called when the field is absent, missing may preserve the initial value. Explicit `null` normally assigns `null` unless `@JsonSetter` or creator policies alter behavior. Empty strings remain empty strings unless coercion configs or deserializers define otherwise.

For collections, also distinguish:
- Missing field.
- Null field.
- Empty collection `[]`.
- Collection containing a null element `[null]`.
- Collection containing empty elements.

Do not collapse these states if the API uses them to drive updates.

## 14. Nulls.SKIP, AS_EMPTY, and FAIL in Practice

### 14.1. SKIP: preserve existing value when input is null

~~~java
public class PreferencesRequest {

    private String locale = "vi-VN";

    @JsonSetter(value = "locale", nulls = Nulls.SKIP)
    public void setLocale(String locale) {
        this.locale = locale;
    }

    public String getLocale() {
        return locale;
    }
}
~~~

If JSON omits `locale`, the setter is not invoked. If JSON sends `locale: null`, the setter is skipped too, so the initializer value is preserved.

This can be useful for certain update requests, provided you understand the trade-off: under this contract, `null` cannot be used to clear `locale`.

### 14.2. AS_EMPTY: convert null to empty value

~~~java
public class SearchRequest {

    @JsonSetter(value = "tags", nulls = Nulls.AS_EMPTY)
    private List<String> tags = new ArrayList<>();

    // Getters and setters.
}
~~~

For collections with a suitable empty value, explicit `null` becomes an empty collection. Test the exact data type and deserializer in use; empty values can vary across `String`, collections, arrays, and custom types.

### 14.3. FAIL: reject explicit null

~~~java
public class TransferRequest {

    @JsonSetter(value = "amount", nulls = Nulls.FAIL)
    private BigDecimal amount;

    // Getters and setters.
}
~~~

This is useful when `null` has no valid meaning. If the field must also be present, check missing separately; `Nulls.FAIL` handles explicit `null` only.

### 14.4. contentNulls for collection/map elements

You can control nulls inside collections:

~~~java
public class BatchRequest {

    @JsonSetter(contentNulls = Nulls.FAIL)
    private List<String> codes;

    // Getters and setters.
}
~~~

`contentNulls` applies to elements of supported collections/maps. For instance, `codes` might be nullable itself while an element `[null]` is rejected.

## 15. Nulls for Primitives and Creator Properties

Java primitives cannot hold `null`. For example `int` and `boolean`:

~~~java
public class FeatureRequest {
    private int retryCount;
    private boolean enabled;
}
~~~

If JSON sends `retryCount: null`, default behavior may substitute the primitive default value depending on binding path and configuration. To reject explicit `null` for primitives:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
~~~

If properties are passed via a constructor/creator, additional features apply:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .build();
~~~

Creator features apply to properties bound via creators. They do not automatically make setter-based properties required.

For API requests, wrapper types usually express nullability more clearly:

~~~java
public class FeatureRequest {
    @NotNull
    private Integer retryCount;

    @NotNull
    private Boolean enabled;

    // Getters and setters.
}
~~~

After mapping, Bean Validation can reject `null`. If you need to distinguish missing from explicit `null`, use a constructor with presence logic or an explicit tri-state request representation.

## 16. Null, Missing, and PATCH Semantics

For update APIs, three states can mean:

| JSON Input | Possible Update Semantics |
|---|---|
| Field absent | Keep current value |
| Field is `null` | Clear current value |
| Field has value | Replace with new value |

This is standard partial-update semantics, yet Jackson does not apply this business rule automatically to every DTO.

If a DTO has only a plain `String` field:
- Missing and explicit `null` both produce `null`.
- Code cannot tell whether the client requested clearing the value.

You can track a presence flag via a custom setter/deserializer:

~~~java
public class ProfilePatchRequest {

    private String middleName;
    private boolean middleNameProvided;

    @JsonSetter("middleName")
    public void setMiddleName(String middleName) {
        this.middleNameProvided = true;
        this.middleName = middleName;
    }

    public boolean isMiddleNameProvided() {
        return middleNameProvided;
    }

    public String getMiddleName() {
        return middleName;
    }
}
~~~

If the property is absent, the setter does not run and the flag stays `false`. If JSON contains explicit `null`, the setter runs with `null` and the flag becomes `true`.

The service can then apply:
- `provided = false`: keep unchanged.
- `provided = true` and `value = null`: clear.
- `provided = true` and `value != null`: update.

This is just one implementation approach. For APIs using JSON Merge Patch or a library like `JsonNullable`, follow the semantics of that format/library. Avoid using `Optional` haphazardly, as `Optional` in a DTO does not automatically guarantee distinguishing all three states cleanly.

## 17. Empty Strings and Coercion Are Separate Policies

An empty string is not the same as `null`. Jackson has coercion behavior for certain target types and configurations. For example, an empty string sent to a non-text type may be rejected, converted to `null`, or handled according to coercion actions.

If an API requires an integer to be sent as a JSON number, it should reject:
- `"42"` as a string.
- `""` as an empty string.
- `42.5` as floating-point.

With Jackson's `CoercionConfig`:

~~~java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
        )
        .setCoercion(
                CoercionInputShape.EmptyString,
                CoercionAction.Fail
        )
        .setCoercion(
                CoercionInputShape.Float,
                CoercionAction.Fail
        );
~~~

`CoercionConfig` is available in supporting Jackson 2.x versions; verify your exact version. Configure per logical type or target type appropriately instead of assuming an `Integer` setting governs every type.

For string fields, use Bean Validation such as `@NotBlank` when whitespace-only strings are disallowed. Null policy and blank policy are separate checks.

## 18. Bean Validation Checks Constraints After Jackson Maps the DTO

Jackson answers: Can this JSON convert into a Java object under the mapping contract?

Bean Validation answers: Does the constructed object satisfy data constraints?

Example:

~~~java
public class CreateEventRequest {

    @NotBlank
    private String eventName;

    @NotNull
    private LocalDate eventDate;

    @NotNull
    private Instant occurredAt;

    @Size(max = 100)
    private String description;

    // Getters and setters.
}
~~~

In Spring MVC:

~~~java
@PostMapping("/events")
public ResponseEntity<Void> create(
        @Valid @RequestBody CreateEventRequest request
) {
    eventService.create(request);
    return ResponseEntity.accepted().build();
}
~~~

If JSON fails to parse or has wrong types, Spring typically throws `HttpMessageNotReadableException` wrapping the Jackson error. If mapping succeeds yet constraints fail, Spring MVC can throw `MethodArgumentNotValidException`.

Do not use `@JsonInclude` or `@JsonSetter` as substitutes for `@NotNull`, `@NotBlank`, `@Past`, `@Future`, or business constraints. They operate at different layers.

## 19. Scoping Mapper Configuration in Spring

A global configuration is convenient, yet it affects every DTO handled by that mapper. If a partner requires a different date format or naming convention, isolate its scope.

Options:
- Global `ObjectMapper` for the application's shared contract.
- `@JsonFormat`/`@JsonProperty`/`@JsonNaming` on dedicated DTOs.
- Dedicated `ObjectReader`/`ObjectWriter` for a specific type or operation.
- Custom `HttpMessageConverter` or separate mapper when an endpoint genuinely needs a different contract.
- Separate DTOs per API boundary.

Do not instantiate new `ObjectMapper`s arbitrarily inside controllers, as doing so bypasses Spring Boot's modules, mix-ins, naming strategies, custom serializers, and security settings.

### 19.1. Do not mutate a shared mapper after the application is running

`ObjectMapper` is designed to be configured upfront and reused. Toggling features or modules while concurrent requests use the mapper can produce inconsistent behavior.

Instead:
1. Declare mappers/customizers in Spring configuration.
2. Finalize modules and features before the mapper is used.
3. Create reader/writer variants for per-operation settings.
4. Use DTOs/annotations to scope formats to specific properties.
5. Test distinct contracts using the real mapper/reader.

## 20. Handling Binding Errors in Spring Without Leaking Data

Errors in date format, field types, or null policies typically surface as `HttpMessageNotReadableException` in Spring MVC.

Map them to a structured error response:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiError> handleUnreadableBody(
            HttpMessageNotReadableException exception
    ) {
        ApiError error = new ApiError(
                "INVALID_REQUEST_BODY",
                "Request body has an invalid format or value"
        );

        return ResponseEntity.badRequest().body(error);
    }
}
~~~

Response DTO:

~~~java
public record ApiError(
        String code,
        String message
) {
}
~~~

Never return verbatim exception messages or raw JSON values if they could contain sensitive data. Record request ID, error category, and filtered property path in internal logs.

Validation errors can be handled separately to return matching field and constraint codes. Never parse Jackson's message strings with regex, as messages are not a stable API contract.

## 21. Testing Date/Time Formats and Timezones

Tests should verify both deserialization and serialization.

### 21.1. LocalDate uses calendar date format

~~~java
@Test
void readsLocalDateAsIsoDate() throws Exception {
    ProfileRequest request = mapper.readValue(
            """
            {"birthDate":"1998-04-12"}
            """,
            ProfileRequest.class
    );

    assertEquals(
            LocalDate.of(1998, 4, 12),
            request.getBirthDate()
    );
}
~~~

### 21.2. Instant preserves the exact point in time

~~~java
@Test
void readsInstantAsUtcMoment() throws Exception {
    EventRequest request = mapper.readValue(
            """
            {"occurredAt":"2026-11-12T09:30:00+07:00"}
            """,
            EventRequest.class
    );

    assertEquals(
            Instant.parse("2026-11-12T02:30:00Z"),
            request.getOccurredAt()
    );
}
~~~

Two strings with different offsets representing the same `Instant` must yield the same timeline instant.

### 21.3. Does OffsetDateTime preserve the offset per contract?

~~~java
@Test
void preservesOffsetWhenConfiguredToKeepIt() throws Exception {
    OffsetRequest request = mapper.readValue(
            """
            {"scheduledAt":"2026-11-12T09:30:00+07:00"}
            """,
            OffsetRequest.class
    );

    assertEquals(
            ZoneOffset.ofHours(7),
            request.getScheduledAt().getOffset()
    );
}
~~~

This test must run against a mapper configured with the matching timezone adjustment setting. If the mapper intentionally normalizes to the context timezone, assertions should reflect the chosen contract.

### 21.4. Wire-format round trip

~~~java
@Test
void serializesDateTimeAsIsoStrings() throws Exception {
    EventResponse response = new EventResponse(
            LocalDate.of(2026, 11, 12),
            Instant.parse("2026-11-12T02:30:00Z")
    );

    String json = mapper.writeValueAsString(response);

    assertTrue(json.contains("2026-11-12"));
    assertTrue(json.contains("2026-11-12T02:30:00Z"));
}
~~~

Do not inspect only the deserialized object. Check the serialized JSON output too, because the output format is equally part of the API contract.

## 22. Testing Field Names and Aliases

Testing naming strategy:

~~~java
@Test
void serializesUsingSnakeCase() throws Exception {
    String json = snakeCaseMapper.writeValueAsString(
            new ProfileResponse("An")
    );

    assertTrue(json.contains("\"display_name\""));
}
~~~

Testing input alias and canonical output name:

~~~java
@Test
void acceptsLegacyAliasButWritesCanonicalName() throws Exception {
    ProfileRequest request = mapper.readValue(
            """
            {"displayName":"An"}
            """,
            ProfileRequest.class
    );

    String json = mapper.writeValueAsString(request);

    assertTrue(json.contains("\"display_name\""));
    assertFalse(json.contains("\"displayName\""));
}
~~~

Also test:
- Nested fields.
- Collections of DTOs.
- Properties where `@JsonProperty` overrides naming strategy.
- Two aliases appearing simultaneously.
- Misspelled field names.
- `READ_ONLY`/`WRITE_ONLY` in both directions.

## 23. Testing Null, Missing, and Empty Separately

For each important field, construct inputs for:
- Key omitted.
- Key with `null`.
- Key with empty string.
- Key with valid value.
- Key with wrong token type.

Example testing `Nulls.FAIL`:

~~~java
@Test
void rejectsExplicitNullForRequiredField() {
    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                    """
                    {"amount":null}
                    """,
                    TransferRequest.class
            )
    );
}
~~~

Testing missing via mapping + Bean Validation:

~~~java
@Test
void rejectsMissingAmountThroughValidation() throws Exception {
    TransferRequest request = mapper.readValue(
            "{}",
            TransferRequest.class
    );

    Set<ConstraintViolation<TransferRequest>> violations =
            validator.validate(request);

    assertFalse(violations.isEmpty());
}
~~~

Testing PATCH presence:

~~~java
@Test
void distinguishesMissingFromExplicitNull() throws Exception {
    ProfilePatchRequest missing = mapper.readValue(
            "{}",
            ProfilePatchRequest.class
    );

    ProfilePatchRequest explicitNull = mapper.readValue(
            """
            {"middleName":null}
            """,
            ProfilePatchRequest.class
    );

    assertFalse(missing.isMiddleNameProvided());
    assertTrue(explicitNull.isMiddleNameProvided());
    assertNull(explicitNull.getMiddleName());
}
~~~

These tests prevent a subtle null-configuration change from accidentally breaking update API semantics.

## 24. Testing Contracts Through Spring MVC

`ObjectMapper` unit tests are helpful, yet Spring can use a different mapper/converter than one created inside a test. Therefore, cover critical endpoints with `MockMvc` or `WebTestClient` tests.

A `MockMvc` example:

~~~java
@Test
void acceptsIsoDateAndSnakeCaseBody() throws Exception {
    mockMvc.perform(post("/profiles")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {
                      "display_name": "An",
                      "birth_date": "1998-04-12"
                    }
                    """))
            .andExpect(status().isCreated());
}
~~~

Also test:
- Badly formatted dates return 400.
- Invalid offsets return 400.
- Canonical field names are accepted.
- Legacy aliases are accepted during the migration window.
- Nulls are rejected for required fields.
- Empty strings are rejected by validation.
- Responses use the right naming strategy and date formats.
- Error responses contain no raw input.

## 25. Common Configuration Mistakes

| Practice | Problem | Fix |
|---|---|---|
| Using `Date`/`Instant` for birth date | Date can shift across timezones | Use `LocalDate` |
| Using `LocalDateTime` for absolute instants | No offset to identify the instant | Use `Instant`/`OffsetDateTime` |
| Treating offset as timezone | Loses DST/`ZoneId` rules | Store `ZoneId` if business logic needs it |
| Setting only `spring.jackson.date-format` | Java Time uses separate serializers | Test each type; use `@JsonFormat`/module config |
| Confusing `@DateTimeFormat` with `@JsonFormat` | Query/path binding differs from JSON body | Use each annotation on its proper conversion path |
| Changing global naming strategy without testing clients | Wire field names change | Version contract, alias, or separate DTOs |
| Thinking `@JsonAlias` renames serialized output | Aliases apply mainly on read | Set output name with `@JsonProperty` |
| Using `NON_NULL` to reject null input | Inclusion controls output only | Use `@JsonSetter`, creator policies, and validation |
| Treating missing identically to explicit null | PATCH cannot distinguish keep vs. clear | Use presence flag or tri-state wrapper |
| Using primitive for nullable field | Cannot represent null | Use wrapper types and validation |
| Using `NON_EMPTY` instead of `NON_NULL` | Empty strings/lists may also be omitted | Choose inclusion per contract |
| Applying one `@JsonFormat` to every field | One pattern does not fit all types | Pick format per semantic type |
| Creating custom `ObjectMapper` in controller | Loses Spring Boot configuration | Inject/customize the managed mapper |
| Returning verbatim exception messages | May leak raw values or internals | Static error response with stable codes |

## 26. Workflow for Designing Date/Time, Naming, and Null Policies

When creating or updating Spring DTOs:

1. Choose Java types by semantics: `LocalDate` for calendar dates, `Instant` for points in time, `OffsetDateTime`/`ZonedDateTime` when offset/zone must be preserved.
2. Specify wire formats, preferring ISO-8601 unless a partner requires otherwise.
3. Define the default timezone and whether incoming offsets should be preserved or normalized.
4. Include the Java Time module and verify the actual Spring Boot mapper loads it.
5. Choose a global naming strategy or DTO annotations; avoid uncoordinated wire name changes.
6. Use `@JsonAlias` during legacy-name transition windows while keeping one canonical output name.
7. Specify null output via `@JsonInclude`.
8. Specify explicit null input via `@JsonSetter`/creator policies.
9. Distinguish missing, `null`, empty string, and empty collection.
10. Use wrappers/creators/presence flags when you need to know whether a field was sent.
11. Use Bean Validation for post-mapping constraints and domain services for business rules.
12. Test both `ObjectMapper` and Spring endpoints with realistic request/response payloads.
13. Return structured errors without echoing raw payloads or exception messages.
14. Maintain aliases or versioning across transition windows when changing contracts.

## 27. Key Takeaways

- Calendar dates, local date-times, and absolute instants require distinct Java types.
- `LocalDate` has no timezone; `Instant` is a UTC point in time; `OffsetDateTime` keeps an offset; `ZoneId` keeps region timezone rules.
- Java Time requires `jackson-datatype-jsr310`; Spring Boot typically auto-configures classpath modules on the managed mapper.
- ISO-8601 is the right wire format for most APIs.
- `WRITE_DATES_AS_TIMESTAMPS` governs serialization; `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` affects timezone adjustment when deserializing certain types.
- `@JsonFormat` targets Jackson JSON bodies; `@DateTimeFormat` typically targets Spring query/path/form binding.
- Naming strategy, `@JsonNaming`, and `@JsonProperty` determine wire property names.
- `@JsonAlias` reads legacy names without changing the canonical output name.
- `@JsonInclude` governs output; `@JsonSetter` and creator/null features govern input.
- Missing, explicit `null`, empty strings, and empty collections are distinct states.
- `Nulls.SKIP`, `AS_EMPTY`, and `FAIL` must be chosen per field semantics.
- Primitives cannot hold `null`; use wrapper types when null or presence matters.
- Bean Validation checks constraints after mapping; authorization and domain services remain essential.
- Configure the mapper once in Spring and reuse it; avoid creating custom mappers in controllers.
- Test both requests and responses through the mapper and Spring endpoints to keep contracts stable.

Date/time formatting, field naming, and null policies are three inseparable parts of a JSON contract. Choosing the right temporal types prevents timezone drift; defining field names clearly ensures clients and servers agree on payloads; and distinguishing missing, null, and empty gives create/update operations accurate semantics. When these rules are configured at the right Spring/Jackson layers and verified against real requests and responses, APIs become easier to integrate and far less prone to unintended behavioral shifts.
