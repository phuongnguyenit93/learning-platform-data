# Do Not Treat Ignoring Mapping Errors as Data Validation

When receiving JSON from a client or another system, Jackson can encounter many kinds of mismatched data: unknown properties, wrong types, out-of-range values, new enum constants, unregistered subtypes, or non-conforming object structures. An application must decide which cases are accepted, which must be rejected, and which can be ignored under an explicit compatibility policy.

A common design mistake is enabling overly permissive reading modes, ignoring mapping errors, or catching exceptions and returning an object populated with default values. That approach can treat invalid requests as valid. Data is silently dropped, state changes unexpectedly, and failures surface only at a much later business step.

In the **Input Security** chapter, a core principle is: **the ability to ignore a field is no substitute for validating data**. Jackson is responsible for parsing and mapping JSON; validation is responsible for checking data constraints; the service/domain layer is responsible for authorization and business rules. Each layer must keep its proper responsibility.

## 1. What Can Ignoring Mapping Errors Hide?

Suppose a profile-update endpoint receives a request:

~~~json
{
  "displayName": "An",
  "age": "unknown",
  "isAdmin": true,
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

The DTO contains only displayName, age, and timeZone. If the application enables ignoring unknown properties, isAdmin may be dropped without warning. However, age is still the wrong type and must be handled according to the contract.

A more dangerous pattern is a custom deserializer catching all exceptions and returning a default object:

~~~java
try {
    return readProfile(parser);
} catch (Exception ignored) {
    return new Profile();
}
~~~

The outcome can be an invalid request for which the API still returns success. The caller has no idea which fields were dropped or unread. The system can also overwrite valid stored data with default values.

Common consequences:

- **Silent data loss**: new or misspelled properties are discarded.
- **Corrupted state**: invalid values turn into null, 0, false, or a default enum.
- **Delayed errors**: issues surface only during later calculations, database persistence, or business workflows.
- **Blind spots for attacks**: payloads containing abnormal fields trigger no warning signals.
- **Unclear contracts**: clients cannot tell which fields are supported and which were ignored.
- **Version incompatibility bugs**: producer and consumer schemas drift apart while the system behaves as though data arrived intact.

Ignoring a field makes sense only when the contract explicitly specifies that the field does not affect processing and ignoring it is part of a compatibility policy.

## 2. Distinguish Unknown Properties from Mapping Errors on Known Properties

These two cases are not the same.

### 2.1. Unknown Property

~~~json
{
  "name": "An",
  "legacyLabel": "old-client"
}
~~~

If the Java class has only name, legacyLabel is an unmapped property. The application can:
- Reject because the request contains an out-of-contract field.
- Ignore because the API allows older consumers to skip extra fields.
- Collect the field into a clearly defined extension map.
- Record a metric about unknown fields without storing the value.

### 2.2. Known Property with Wrong Type

~~~json
{
  "name": "An",
  "age": "thirty"
}
~~~

If age is an Integer, this is a mapping error on a known property. Ignoring unknown properties does not resolve this case. If Jackson is configured to allow coercion or a custom deserializer swallows the error, the value can be converted or replaced unexpectedly.

### 2.3. Known Property with Invalid Value

~~~json
{
  "name": "An",
  "age": -10
}
~~~

The JSON is syntactically valid and age is an integer, yet a negative value may violate the contract. This is a validation concern, not an unknown property.

| Case | Example | Primary Responsibility |
|---|---|---|
| Malformed JSON syntax | Missing comma, unclosed string | JSON parser |
| Unknown property | agee instead of age | Schema / unknown-field policy |
| Wrong type | age is an unconvertible string | Jackson data binding |
| Unwanted coercion | "30" silently converted to number 30 | Coercion configuration |
| Value outside valid domain | age = -10 | Bean Validation / domain validation |
| Missing required property | name omitted | Presence / creator / validation checks |
| Mappable field not allowed to edit | isAdmin | DTO allowlist and authorization |

Do not lump all of these under a single label of "JSON error." Each category requires its own policy.

## 3. FAIL_ON_UNKNOWN_PROPERTIES and Strict Mode

Jackson Databind provides DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES. When enabled, Jackson throws an error if it encounters a property that cannot be mapped and is not handled by an any-setter, ignore rule, or problem handler.

You can configure it explicitly:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();
~~~

This is usually the right choice for request APIs requiring strict contracts. If a client sends agee instead of age, the request fails right at the JSON boundary.

### 3.1. @JsonIgnoreProperties(ignoreUnknown = true)

The following annotation ignores unknown properties on the annotated class:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class ProfileRequest {
    private String displayName;
    private Integer age;

    // Getters and setters.
}
~~~

It is helpful when a consumer needs compatibility with producers that add new fields. However, this annotation can also mask typos or clients sending incorrect property names.

Do not slap ignoreUnknown = true onto every request DTO merely to avoid exceptions. For sensitive endpoints, rejecting out-of-contract fields helps catch integration bugs and anomalous payloads much earlier.

### 3.2. Ignoring Unknown Properties Does Not Mean Ignoring All Errors

ignoreUnknown = true applies only to unrecognized properties. It does not turn type mismatches on known properties into valid data.

Example:

~~~json
{
  "displayName": "An",
  "age": "not-a-number",
  "futureField": "ignored"
}
~~~

futureField can be ignored, yet age still must map according to coercion settings and the Java type. If age cannot convert, Jackson still throws a mapping error.

## 4. FAIL_ON_IGNORED_PROPERTIES and Explicitly Ignored Fields

An unknown property differs from a known property marked as ignored.

Example:

~~~java
public class AccountRequest {
    private String username;

    @JsonIgnore
    private boolean internalFlag;
}
~~~

The internalFlag property is known to the model, yet the application deliberately prevents data binding into it.

DeserializationFeature.FAIL_ON_IGNORED_PROPERTIES instructs Jackson to fail if input still sends a property marked ignored:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_IGNORED_PROPERTIES)
        .build();
~~~

This is helpful when the application wants to catch clients attempting to send a disallowed field or one removed from the contract.

However, annotations and property visibility can influence how Jackson discovers fields. Write tests for your exact DTOs and settings. Do not treat FAIL_ON_IGNORED_PROPERTIES as an authorization mechanism; it only flags one class of undesired input mapping.

## 5. Strict Configuration for Request JSON

A configuration serving as a starting point for APIs needing tight input control:

~~~java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper mapper = JsonMapper.builder(factory)
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_IGNORED_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
        .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
        .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
        .build();
~~~

What each feature does:

| Feature | Purpose |
|---|---|
| STRICT_DUPLICATE_DETECTION | Rejects duplicate keys within the same object |
| FAIL_ON_UNKNOWN_PROPERTIES | Rejects unmapped properties |
| FAIL_ON_IGNORED_PROPERTIES | Rejects properties marked ignored that still appear in input |
| FAIL_ON_NULL_FOR_PRIMITIVES | Prevents turning JSON null into primitive default values |
| FAIL_ON_MISSING_CREATOR_PROPERTIES | Rejects missing required creator properties per creator config |
| FAIL_ON_NULL_CREATOR_PROPERTIES | Rejects null for creator properties per configuration |
| FAIL_ON_TRAILING_TOKENS | Rejects extra tokens after the root value |
| FAIL_ON_NUMBERS_FOR_ENUMS | Disallows numbers as enum ordinals |
| FAIL_ON_INVALID_SUBTYPE | Rejects invalid polymorphic type IDs |
| ACCEPT_FLOAT_AS_INT disabled | Prevents silently truncating decimal numbers into integers |

This is a starting point, not an absolute configuration fitting every system. Some features apply only to creator properties; for instance, FAIL_ON_MISSING_CREATOR_PROPERTIES does not automatically verify every mutable setter field. For required properties on standard beans, add explicit presence checks or validation.

Verify your Jackson version and test each feature against real DTOs. Manage jackson-core and jackson-databind on the same compatible version line.

## 6. Control Coercion Instead of Accepting Approximate Types

Some Jackson settings permit flexible conversion across scalar types. For example, the string "42" can be converted into an integer in certain contexts. While convenient for legacy data, it makes contracts harder to predict.

If an API requires age to be a JSON integer number, reject strings and floats rather than relying on coercion.

On Jackson versions supporting CoercionConfig, you can configure:

~~~java
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;

mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
        )
        .setCoercion(
                CoercionInputShape.Float,
                CoercionAction.Fail
        )
        .setCoercion(
                CoercionInputShape.EmptyString,
                CoercionAction.Fail
        );
~~~

This configures policy for integer types. Separate rules may be needed for Boolean, Enum, Textual, or other logical types according to your contract.

Do not disable coercion mechanically if an API must accept a published legacy format. Instead, define exact permitted JSON types per field and write tests for inputs such as:

~~~json
{"age": 42}
~~~

~~~json
{"age": "42"}
~~~

~~~json
{"age": 42.5}
~~~

~~~json
{"age": null}
~~~

If the contract permits only integers, only the first example should pass mapping.

## 7. Do Not Use Default Values to Mask Errors

Java primitives have default values:
- int: 0
- long: 0
- boolean: false
- double: 0.0

If JSON omits a property or sends null, some binding paths may leave default values depending on type, creator, and configuration. Whenever 0 or false is also a valid domain value, the application cannot tell whether the client sent the field.

Mutable DTO example:

~~~java
public class TransferRequest {
    private long amount;
    private boolean approved;

    // Getters and setters.
}
~~~

If amount is required, seeing 0 after deserialization cannot distinguish:
- Client sent amount = 0.
- Client omitted amount.
- Client sent null and settings allowed primitive defaults.
- Other logic assigned a default.

Use wrappers and explicit validation/presence checks:

~~~java
public class TransferRequest {

    @NotNull
    @Positive
    private Long amount;

    @NotNull
    private Boolean approved;

    // Getters and setters.
}
~~~

With wrappers, null represents either omission or null input. When distinguishing those two cases is necessary, track presence flags in a custom deserializer or use controlled constructors/creators.

Never write:

~~~java
try {
    request.setAmount(parser.getLongValue());
} catch (Exception ignored) {
    request.setAmount(0L);
}
~~~

Instead, let mapping errors propagate or raise a contextual exception:

~~~java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
    throw JsonMappingException.from(
            parser,
            "Property 'amount' must be an integer"
    );
}
~~~

## 8. Ignoring Unknown Properties Is Not Validation

A request may contain no unknown properties yet still be completely invalid:

~~~json
{
  "displayName": "",
  "age": -20
}
~~~

All fields are recognized and properly typed. FAIL_ON_UNKNOWN_PROPERTIES does not catch an empty displayName or negative age.

Use Bean Validation to enforce constraints:

~~~java
public class ProfileRequest {

    @NotBlank
    private String displayName;

    @NotNull
    @Min(0)
    @Max(130)
    private Integer age;

    // Getters and setters.
}
~~~

In Spring MVC:

~~~java
@PostMapping("/profiles")
public ResponseEntity<Void> createProfile(
        @Valid @RequestBody ProfileRequest request
) {
    profileService.create(request);
    return ResponseEntity.noContent().build();
}
~~~

Jackson reads JSON into the DTO. Bean Validation then checks constraints before the handler method runs per the framework's lifecycle.

Separation of responsibilities:

- Jackson checks syntax, tokens, target types, and mappability.
- Bean Validation checks constraints on mapped data.
- Service/domain checks business conditions and system state.
- Authorization checks whether the caller is allowed to execute the action.

Never treat Jackson ignoring fields as a substitute for any of these layers.

## 9. Unknown Enum Values Are Also a Compatibility Policy

Enums can receive new constants when producers upgrade:

~~~json
{
  "status": "ON_HOLD"
}
~~~

Older consumers lack the ON_HOLD constant. Strict defaults typically surface this incompatibility.

Jackson offers options:
- Reject unknown enum values.
- Enable READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE and mark one constant with @JsonEnumDefaultValue.
- Enable READ_UNKNOWN_ENUM_VALUES_AS_NULL.

Do not enable global fallbacks and treat that as validation. If an unknown status becomes UNKNOWN or null, the business layer must know explicitly how to handle it. Never treat UNKNOWN like PAID, ACTIVE, or any status authorized to perform sensitive operations.

Example enum with explicit fallback:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(
                DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
        )
        .build();
~~~

This is an intentional compatibility choice. If new values must be rejected for safety or financial correctness, keep strict mode.

## 10. Unknown Polymorphic Subtypes Should Not Silently Become Null

In polymorphic hierarchies, a type ID chooses the concrete class:

~~~json
{
  "type": "payment-card",
  "reference": "PAY-001"
}
~~~

If an older consumer does not recognize a new type ID, Jackson can raise InvalidTypeIdException. FAIL_ON_INVALID_SUBTYPE preserves strict behavior.

Disabling this feature can cause unresolved subtypes to become null in some scenarios. Errors may then appear much later when code invokes methods on a null object.

If the system needs compatibility with new subtypes, use a dedicated UnknownEvent/UnknownPayment model or a defaultImpl with clear semantics. Retain the type ID and needed payload for later handling. Never map a new subtype onto an old subtype just to avoid an exception.

## 11. Duplicate Keys Can Cause Data to Be Interpreted Differently

The following JSON repeats the same property twice:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

If the parser disables strict duplicate detection, duplicate resolution can vary by parser or downstream component. One layer might pick the first value while another picks the last. This mismatch can create a vulnerability when gateways, validators, and services interpret the same payload differently.

Enable:

~~~java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();
~~~

When keys repeat inside the same object, the parser fails rather than letting layers pick different interpretations.

Duplicate detection is a structural parser check. It does not replace validation or authorization.

## 12. Reject Trailing Data After the Root Value

A request defined as a single JSON document yet carrying two root values:

~~~text
{"role":"user"} {"role":"admin"}
~~~

If only the first root value is read without checking the rest, trailing data may be ignored by one layer and processed by another.

Enable:

~~~java
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
~~~

This feature requires no extra tokens beyond the single root value read. It is helpful whenever an API contract mandates exactly one JSON document.

If the protocol is genuinely a JSON sequence or NDJSON, use a parser/framing appropriate to that protocol rather than enforcing single-root-document mode.

## 13. Unknown Properties and @JsonAnySetter

Some APIs publish an extension area where producers may attach metadata. In that case, collect extension fields deliberately instead of ignoring everything:

~~~java
public class EventEnvelope {

    private String eventId;
    private Map<String, JsonNode> extensions = new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        if (!name.startsWith("x-")) {
            throw new IllegalArgumentException(
                    "Unsupported extension property"
            );
        }

        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> getExtensions() {
        return extensions;
    }
}
~~~

Example JSON:

~~~json
{
  "eventId": "EVT-100",
  "x-source-region": "ap-southeast-1",
  "x-schema-revision": 3
}
~~~

@JsonAnySetter captures undeclared properties and lets the application enforce namespace/allowlist rules. @JsonAnyGetter serializes the extension map back out if required by the contract.

Still enforce bounds on:
- Allowed prefixes/keys.
- Number of extensions.
- Size of each value.
- Depth of nested objects/arrays.
- What types of data may be persisted or forwarded.

Never use @JsonAnySetter to scoop up arbitrary fields and pass them straight into entities or database statements. Extension maps are a controlled contract mechanism, not a vehicle for mass assignment.

## 14. DeserializationProblemHandler Is Not a General Validator

Jackson provides DeserializationProblemHandler so applications can intercept certain anomalies, such as unknown properties or unknown type IDs.

For unknown properties, the handler can return true to indicate the issue was handled, suppressing Jackson's default error for that property.

This is easy to misuse: if a handler returns true for every unknown field without checking, the application disables an important contract signal.

If using a handler:
- Accept only fields designated as extensions.
- Check field names with explicit allowlists/prefixes.
- Consume the value stream properly if the handler skips it.
- Emit safe metrics on unexpected field occurrences.
- For disallowed fields, reject or throw a mapping exception.
- Never log raw values.

The handler addresses an extension hook in deserialization. It does not replace Bean Validation, authorization, or domain rules.

## 15. Pay Special Attention to Mass Assignment

Ignoring unknown properties does not protect an application from mass assignment.

Mass assignment happens when requests map directly into objects with internal fields, letting callers submit fields they are not allowed to modify.

Entity example:

~~~java
public class UserAccount {
    private Long id;
    private String displayName;
    private String email;
    private boolean admin;
    private boolean locked;
    private BigDecimal creditLimit;

    // Getters and setters.
}
~~~

If an API deserializes directly into UserAccount, admin, locked, and creditLimit are all known properties. FAIL_ON_UNKNOWN_PROPERTIES will not reject them.

The solution is a DTO containing only permitted update fields:

~~~java
public record UpdateProfileRequest(
        @NotBlank String displayName,
        @Email String email
) {
}
~~~

Then the service updates deliberately:

~~~java
public void updateProfile(
        UserAccount account,
        UpdateProfileRequest request
) {
    account.setDisplayName(request.displayName());
    account.setEmail(request.email());
}
~~~

Privilege flags, lock status, and credit limits are modified only through separate use cases with proper authorization.

This is the allowlist principle: only data declared in the request DTO can enter an update operation. Rejecting unknown properties remains useful, yet does not replace DTOs and authorization.

## 16. Choose Policy by Endpoint Category

Not every JSON consumer requires the same strictness.

| Input Category | Typical Suitable Policy | Rationale |
|---|---|---|
| Account/payment update API | Strict unknown fields, types, and validation | Wrong fields can affect privileges or critical state |
| Internal command with fixed schema | Strict mapping | Detects producer/consumer version skew |
| Event consumer needing forward compatibility | Controlled extensions or UnknownEvent | Can ingest and forward unrecognized events |
| Analytics ingestion with open schema | Collect extensions or store raw payloads in controlled zone | Schemas may evolve frequently |
| Public webhook | Verify signature, limit payloads, validate schema | External source is untrusted |
| Internal configuration files | Strict unknown properties typically helpful | Catches typos in configuration |

If choosing to ignore fields, answer:
- Which fields may be ignored?
- Why does ignoring them not corrupt outcomes?
- Must those fields be retained or forwarded?
- Are metrics emitted when producers start sending new fields?
- When will the ignore rule be retired?

A global ignoreUnknown flag is almost always too broad across diverse contracts.

## 17. Handle Errors Without Turning Them into Fake Successes

Never write:

~~~java
public Profile readProfile(String json) {
    try {
        return mapper.readValue(json, Profile.class);
    } catch (JsonProcessingException e) {
        logger.warn("Could not read profile");
        return new Profile();
    }
}
~~~

Callers cannot distinguish a genuinely empty profile from an invalid request.

Let errors propagate to an exception handler or return an explicit error result:

~~~java
public Profile readProfile(String json)
        throws JsonProcessingException {

    return mapper.readValue(json, Profile.class);
}
~~~

The API layer can map exceptions to a 400 response with an error code and safe field path:

~~~json
{
  "code": "INVALID_REQUEST",
  "field": "$.age",
  "message": "Field must be a non-negative integer"
}
~~~

Never include full payloads, raw values, or stack traces in responses. Internal logs can record the request ID, error category, sanitized path, and numeric location.

If an application truly has a fallback case, model it explicitly in the result type, such as Success/Rejected or a dedicated UnknownEvent type. Never use an empty object to signal failure.

## 18. Testing Mapping and Validation Policies

Tests should prove invalid data is rejected and extended data is accepted only under documented rules.

### 18.1. Unknown Properties Are Rejected

~~~java
@Test
void rejectsUnknownProperty() {
    String json = """
            {
              "displayName": "An",
              "age": 30,
              "admin": true
            }
            """;

    assertThrows(
            UnrecognizedPropertyException.class,
            () -> strictMapper.readValue(json, ProfileRequest.class)
    );
}
~~~

### 18.2. Type Mismatches on Known Properties Are Still Rejected

~~~java
@Test
void rejectsStringForIntegerAge() {
    String json = """
            {
              "displayName": "An",
              "age": "thirty"
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> strictMapper.readValue(json, ProfileRequest.class)
    );
}
~~~

### 18.3. Right Type Outside Valid Domain Is Rejected by Validation

~~~java
@Test
void rejectsNegativeAgeAfterBinding() throws Exception {
    String json = """
            {
              "displayName": "An",
              "age": -10
            }
            """;

    ProfileRequest request =
            strictMapper.readValue(json, ProfileRequest.class);

    Set<ConstraintViolation<ProfileRequest>> violations =
            validator.validate(request);

    assertFalse(violations.isEmpty());
}
~~~

This test shows that successful mapping does not mean the data is valid.

### 18.4. Duplicate Properties Are Rejected

~~~java
@Test
void rejectsDuplicateJsonKeys() {
    String json = """
            {
              "role": "user",
              "role": "admin"
            }
            """;

    assertThrows(
            JsonProcessingException.class,
            () -> strictMapper.readValue(json, JsonNode.class)
    );
}
~~~

### 18.5. Trailing Root Tokens Are Rejected

~~~java
@Test
void rejectsTrailingRootValue() {
    String json = "{\"name\":\"An\"} {\"name\":\"Binh\"}";

    assertThrows(
            JsonProcessingException.class,
            () -> strictMapper.readValue(json, ProfileRequest.class)
    );
}
~~~

### 18.6. Unknown Extensions Are Kept Only Under the Allowlist

~~~java
@Test
void acceptsOnlyDeclaredExtensionNamespace() throws Exception {
    String accepted = """
            {
              "eventId": "EVT-100",
              "x-source-region": "ap-southeast-1"
            }
            """;

    EventEnvelope envelope =
            extensionMapper.readValue(accepted, EventEnvelope.class);

    assertTrue(envelope.getExtensions().containsKey("x-source-region"));
}
~~~

Beyond these tests, cover:
- Null passed to primitives and creator properties.
- Missing required creator properties.
- Floats sent to integers.
- Strings sent to numbers.
- New enum values.
- Unrecognized polymorphic subtypes.
- Unknown properties carrying nested objects/arrays.
- Sensitive or privilege fields sent to request DTOs.
- Whether handlers/annotations accidentally ignore fields outside the allowlist.

## 19. Common Configuration Mistakes

| Practice | Risk | Fix |
|---|---|---|
| Enabling ignoreUnknown on every DTO | Hides typos and schema drift | Enable only on contracts permitting extensions |
| Disabling FAIL_ON_UNKNOWN_PROPERTIES globally | Every endpoint loses unknown-field detection | Configure per boundary/mapper |
| Catching JsonMappingException and returning defaults | Invalid requests appear successful | Propagate errors or return explicit failures |
| Using primitives for required fields | Missing/null can sneak in as default values | Use wrappers, creators, or presence checks |
| Allowing uncontrolled string-to-number coercion | Out-of-contract inputs slip past mapping | Configure coercion rules and test |
| Mapping unknown enums to null | Downstream encounters unexpected nulls | Use strict mode or explicit UNKNOWN semantics |
| Disabling FAIL_ON_INVALID_SUBTYPE | Unknown subtypes can turn into null | Use strict mode or dedicated Unknown subtype |
| Ignoring duplicate keys | Layers may interpret payloads differently | Enable STRICT_DUPLICATE_DETECTION |
| Reading only the first root value | Trailing data goes unchecked | Enable FAIL_ON_TRAILING_TOKENS |
| Deserializing straight into entities | Mass assignment of known fields | Use request DTO allowlists and explicit mapping |
| Treating mapping success as validation success | Values like negative numbers pass mapping | Enforce Bean Validation / domain validation |
| Handler returning true for all unknown fields | Disables strict unknown-field policy | Accept only permitted extensions |

## 20. Safe Input Mapping Design Process

When configuring Jackson for an API or message consumer:

1. Define the contract per endpoint/message type.
2. Choose input DTOs containing only fields senders are allowed to submit.
3. Decide whether unknown properties are rejected, ignored, or collected as extensions.
4. Do not enable ignoreUnknown broadly without an explicit compatibility requirement.
5. Specify exact JSON types per field and configure coercion accordingly.
6. Distinguish missing, null, and default values.
7. Enable duplicate detection if the protocol requires unique keys.
8. Check trailing tokens when accepting strictly one root document.
9. Keep strict policies for enums and subtypes, or define an UNKNOWN fallback with clear semantics.
10. Use Bean Validation for constraints and service/domain logic for business rules.
11. Enforce authorization on sensitive fields/actions; never rely on mapping configuration.
12. Never swallow exceptions and construct default objects.
13. Return errors with stable codes and safe paths; never echo raw payloads.
14. Write tests covering valid inputs, wrong types, unknowns, duplicates, nulls, missing fields, and compatibility cases.

## 21. Points to Remember

- Ignoring unknown properties is not data validation.
- Unknown properties differ from known properties with wrong types or invalid values.
- FAIL_ON_UNKNOWN_PROPERTIES rejects unmapped fields; @JsonIgnoreProperties(ignoreUnknown = true) ignores them.
- FAIL_ON_IGNORED_PROPERTIES catches fields marked ignored that still appear in input.
- FAIL_ON_NULL_FOR_PRIMITIVES and creator features control nulls/omissions in their specific scopes.
- Coercion must match the contract; never accept strings or floats for integers accidentally.
- STRICT_DUPLICATE_DETECTION and FAIL_ON_TRAILING_TOKENS enforce document structure.
- Unknown enums/subtypes need explicit policies; never map them to known business states.
- Bean Validation enforces constraints after mapping; service/domain enforces business rules.
- FAIL_ON_UNKNOWN_PROPERTIES does not prevent mass assignment into known fields.
- Request DTO allowlists and authorization are required to protect sensitive fields.
- Never catch errors and return empty or default objects as if the request were valid.
- Ignore data only when the contract permits it explicitly, within bounds, and under test.

Jackson can be configured flexibly to support multiple producer and consumer versions, yet flexibility must be bounded by the data contract. Whenever a property is ignored, the application gives up checking that property. Therefore, ignore only authorized extension fields; for mistyped fields, missing required fields, invalid values, or fields affecting privileges, reject and report errors with context. Combining strict mapping, DTO allowlists, Bean Validation, and authorization ensures input is genuinely validated rather than merely parsed unchecked.
