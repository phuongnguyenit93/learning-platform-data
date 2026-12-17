# Configuring Jackson type allowlists and input limits

Jackson is commonly used to convert JSON into Java objects in APIs, message consumers, and integration flows. When data comes from clients or external systems, deserialization is a security boundary: a payload can declare an unexpected type, nest objects too deeply, contain huge strings or numbers, include too many elements, or deliberately cause the parser and application to consume excessive CPU or memory.

Two groups of controls must be configured together:

- **Type allowlist:** if a contract genuinely needs multiple object types, accept only predefined types with fixed logical names. Never let the payload choose arbitrary Java class names.
- **Input limits:** bound request bytes before parsing, bound nesting depth and token sizes in the parser, validate element counts and field sizes against the contract, and only then pass data to business logic.

For typical APIs, the safest choice is to deserialize into concrete DTOs with fixed structures and without enabling global polymorphic default typing. Use polymorphism only on fields that genuinely need multiple variants, with a discriminator and subtype list explicitly controlled in source code.

## 1. Risks of letting the payload decide Java types

JSON itself only describes objects, arrays, strings, numbers, booleans, and null. A library can add type metadata so it knows which Java instance to construct. If an application enables broad default typing or uses `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)`, incoming data can contain the class name to deserialize.

For example, a payload with type metadata looks like this:

```json
{
  "@class": "com.example.SomeJavaType",
  "value": "..."
}
```

If an application allows sender-supplied class names, an attacker can attempt to select a class on the classpath whose instantiation or property handling causes dangerous side effects. This is one of the conditions leading to deserialization gadget chains. Concrete exploitability depends on the Jackson version, classes present on the classpath, configuration, and processing flow; one must never assume an open configuration is safe simply because no gadget is currently known.

Configurations to avoid for untrusted data include:

- `ObjectMapper.enableDefaultTyping(...)` or `activateDefaultTyping(...)` with an overly broad validator.
- `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` or `Id.MINIMAL_CLASS` on types received directly from clients.
- Allowing every class in a large package merely because that package belongs to the application.
- Using a payload-supplied class name, package name, or implementation name to invoke `Class.forName`, reflection, or object instantiation.
- Accepting type metadata from an arbitrary field and passing the resulting object into the domain layer.

Even when signatures are verified or sender authentication is performed, maintain type allowlists and resource limits. A legitimate producer can be compromised, misconfigured, or send unexpectedly large messages.

## 2. Prefer concrete DTOs when polymorphism is not needed

If an endpoint accepts only one data shape, declare an explicit request DTO. No type metadata is needed in the JSON:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateNoteRequest(
    @NotBlank
    @Size(max = 200)
    String title,

    @NotBlank
    @Size(max = 10_000)
    String body
) {}
```

The controller accepts the exact DTO defined:

```java
@PostMapping("/notes")
public NoteResponse create(@Valid @RequestBody CreateNoteRequest request) {
    return noteService.create(request.title(), request.body());
}
```

Concrete DTOs restrict which fields are bound and limit the set of types Jackson must instantiate. Fields such as `ownerId`, `tenantId`, `role`, `approved`, or `createdAt` should be derived from the authentication and domain context, not accepted merely because the entity happens to have those properties. Permission checks and business rules must still run after the DTO is deserialized.

If the contract does not permit unknown properties, Jackson can be configured to reject unknown properties. For a specific API version, strict rejection helps detect producers sending wrong schemas and prevents sensitive fields from being silently ignored. If the contract requires forward-compatible extensibility, define an explicit bounded extension area rather than leaving the entire object open.

## 3. Using a logical discriminator and subtype allowlist

Some APIs genuinely require a payload field with multiple forms, such as payment methods. In that case, use a discriminator with a fixed logical name like `kind`, not a Java class name. `@JsonSubTypes` explicitly declares the allowed subtypes:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransferRequest.class, name = "bank_transfer")
})
public sealed interface PaymentMethodRequest
    permits CardPaymentRequest, BankTransferRequest {}

public record CardPaymentRequest(
    @NotBlank @Size(max = 40) String paymentToken
) implements PaymentMethodRequest {}

public record BankTransferRequest(
    @NotBlank @Size(max = 34) String accountReference,
    @NotBlank @Pattern(regexp = "^[A-Z]{2}$") String countryCode
) implements PaymentMethodRequest {}

public record CreatePaymentRequest(
    @jakarta.validation.constraints.NotNull
    @jakarta.validation.Valid
    PaymentMethodRequest method
) {}
```

Valid payloads can be:

```json
{
  "kind": "card",
  "paymentToken": "tok_example_123"
}
```

Or:

```json
{
  "kind": "bank_transfer",
  "accountReference": "acct_92831",
  "countryCode": "VN"
}
```

Jackson maps only `card` and `bank_transfer` to the two declared classes. A value such as `kind: "com.example.OtherClass"` is not interpreted as a class name; it fails to match any logical name and must be rejected. Do not add a subtype just to accommodate an unexpected payload without determining the business reason.

Declaring a `sealed interface` in Java restricts allowed implementations at the language level, while Jackson's allowlist still comes from `@JsonSubTypes`. If a project uses older Java or Jackson versions, regular interfaces/classes can be used; ensure the subtype list remains explicitly declared. Also check whether subtypes have constructors, setters, or custom deserializers that cause side effects.

After deserialization, validate the concrete variant and check whether that method type is allowed in the current context. Just because `kind: "card"` is schema-valid does not mean the user is permitted to pay by card in every account or tenant.

## 4. Configuring Jackson parser limits

Parser-layer limits prevent certain payloads from consuming excessive resources before Bean Validation runs. Starting with Jackson Core 2.15, `StreamReadConstraints` supports limits on nesting depth, string length, and number length. These can be combined with duplicate JSON key detection and strict deserialization features:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class JsonConfiguration {
    private JsonConfiguration() {}

    public static ObjectMapper createObjectMapper() {
        StreamReadConstraints constraints = StreamReadConstraints.builder()
            .maxNestingDepth(100)
            .maxStringLength(100_000)
            .maxNumberLength(1_000)
            .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        return new ObjectMapper(factory)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
    }
}
```

The limits in this example are illustrative values that should be tuned to the contract and actual workload. `maxNestingDepth` blocks overly deep object/array nesting; `maxStringLength` and `maxNumberLength` bound individual tokens. `STRICT_DUPLICATE_DETECTION` rejects objects with repeated identical key names, avoiding divergent payload interpretations across different systems. `FAIL_ON_TRAILING_TOKENS` prevents the parser from accepting valid JSON and ignoring extra JSON data or trailing tokens afterward.

`FAIL_ON_UNKNOWN_PROPERTIES` causes Jackson to reject fields absent from the DTO. `FAIL_ON_INVALID_SUBTYPE` ensures unrecognized subtypes are not coerced into missing or null values under other settings. `FAIL_ON_NULL_FOR_PRIMITIVES` prevents primitive fields from receiving default values like `0` or `false` when the payload sends `null`. For wrapper types and required fields, also use Bean Validation annotations like `@NotNull`, `@NotBlank`, `@Size`, `@Min`, and `@Max`.

These features address different layers of problems. Parser constraints limit tokens and structure before object creation; Bean Validation checks data after deserialization; business checks determine whether values are valid in the current system state. Do not substitute one layer for another.

## 5. Limiting request bytes before Jackson parses

Parser constraints do not replace total request size limits. A JSON payload can consist of many small fields or elements, each individually below token limits, while the total body remains huge. Enforce byte limits at both the reverse proxy/API gateway and the application. For requests with `Content-Length`, inspect it early, but do not rely on it completely: requests may use streaming or transfer encoding where the header does not reflect the final size. The body reader must count actual bytes and abort when the limit is exceeded.

If the system allows compressed requests, limit both compressed bytes and decompressed bytes. Limiting only compressed bytes lets payloads with extreme compression ratios consume large amounts of memory or CPU upon decompression. Set body read timeouts and concurrency limits to reduce the risk of slow requests or resource exhaustion.

How this is configured at the servlet container or gateway depends on the framework and version; there is no single Spring Boot property that applies uniformly across all servers and body-reading methods. Verify the exact container in use and also enforce limits at ingress. When reading an `InputStream` manually, wrap it in a bounded byte-counting stream instead of reading the whole body into a `byte[]` before checking length.

## 6. Collection limits and post-deserialization DTO checks

`StreamReadConstraints` bounds certain token characteristics, but it does not automatically enforce business limits such as line items in an order, IDs in a list, or total child objects. Use Bean Validation to constrain collections in DTOs:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;

public record CreateBatchRequest(
    @NotEmpty
    @Size(max = 100)
    List<@Valid BatchItemRequest> items
) {}

public record BatchItemRequest(
    @NotNull UUID resourceId,
    @Min(1) @Max(20) int quantity
) {}
```

The controller must trigger validation:

```java
@PostMapping("/batches")
public BatchResponse createBatch(@Valid @RequestBody CreateBatchRequest request) {
    return batchService.create(request);
}
```

Note that `@Size(max = 100)` is checked after Jackson has constructed the list. It prevents invalid data from entering business logic, but it does not stop the parser from allocating a massive list beforehand. Total request byte limits remain essential. For formats or streams with very large collections, consider streaming parsers that count elements while reading rather than deserializing the entire payload into memory.

Limit not only element counts, but also individual string lengths, digit counts, numeric ranges, nested DTO depth, and the number of referenced items processed. If every item triggers a database query or external API call, set a low batch cap proportional to that cost and process in controlled batches.

## 7. Do not enable broad default typing for polymorphic data

Jackson provides `activateDefaultTyping` and `PolymorphicTypeValidator` for legacy systems that require type metadata across many objects. This is a sensitive configuration because it can widen type instantiation across many points in the object graph. Do not use default typing as a convenient way to deserialize arbitrary classes.

For new systems, prefer `Id.NAME` and an explicit subtype list as shown earlier. If supporting a legacy format is unavoidable, first isolate it to a dedicated data boundary, a specific base type, and only the subtypes genuinely needed. `PolymorphicTypeValidator` must deny by default and permit only evaluated classes. Avoid rules such as allowing every class in a shared package, every class starting with a broad prefix, or every class assignable to `Object`.

The example below only illustrates where the validator fits in the Jackson API; the allowlist must be defined using concrete application classes and tested against the exact Jackson version in use:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.PolymorphicTypeValidator;
import com.fasterxml.jackson.databind.jsontype.impl.BasicPolymorphicTypeValidator;

PolymorphicTypeValidator typeValidator =
    BasicPolymorphicTypeValidator.builder()
        // Add only specific evaluated subtypes; these two classes should be final.
        .allowIfSubType(LegacyInvoiceEvent.class)
        .allowIfSubType(LegacyPaymentEvent.class)
        .build();

ObjectMapper legacyMapper = new ObjectMapper();
legacyMapper.activateDefaultTyping(
    typeValidator,
    ObjectMapper.DefaultTyping.NON_FINAL,
    JsonTypeInfo.As.PROPERTY
);
```

This snippet is suitable only as an illustration for an isolated legacy flow. Do not copy this configuration into a shared `ObjectMapper` used across all APIs: `DefaultTyping.NON_FINAL` still applies type metadata to many non-final types, and the validator must be verified in practice not to allow classes outside the list. Whenever the contract can be changed, eliminate default typing and use a logical discriminator with `@JsonSubTypes`. Never allow subtypes to be indirectly controlled by user-supplied data.

When using `PolymorphicTypeValidator`, import the corresponding classes from `com.fasterxml.jackson.databind.jsontype` and `com.fasterxml.jackson.databind.jsontype.impl`. The API and subtype evaluation rules must be verified against the specific Jackson version; never assume an old configuration remains safe after upgrading libraries or adding new dependencies to the classpath.

## 8. Separating configurations by trust boundary

Not all JSON data shares the same trust level or contract. Public APIs, internal messages, file imports, and administrative configuration data may need different DTOs and policies. Organize `ObjectMapper` or `ObjectReader` instances by specific purpose if schema differences are needed, and avoid creating a permissive shared mapper for external data.

Practical principles:

- Public APIs: fixed DTOs, reject unknown subtypes and out-of-contract fields, enforce tight body limits, and validate all fields before business logic.
- Message queues: explicit schema version, subtype allowlist by event type, message size and retry caps; quarantine malformed messages.
- File imports: cap bytes, line/record counts, individual field lengths, and processing time; never let files declare classes to instantiate.
- Internal configuration: trust only when source, write permissions, and deployment processes are controlled; still validate schemas because misconfiguration can break the service.

Do not accept arbitrary `Object`, `Map<String, Object>`, or `JsonNode` and pass it deep into the domain without schema and allowlist checks. These flexible types are helpful for certain parsers or tools, but they sacrifice DTO type guarantees and easily create uncontrolled execution paths.

## 9. Testing configuration and monitoring deserialization errors

Testing must prove that valid payloads are accepted and anomalous payloads are rejected before any side effects occur:

- Send each valid `kind`; verify Jackson constructs the exact declared subtype.
- Send class names, undeclared subtypes, missing discriminators, or invalid discriminators; verify requests are rejected.
- Send unknown properties, missing required fields, `null` for primitives, wrong types, and trailing tokens after JSON; verify no business logic executes.
- Send JSON with duplicate keys, oversized strings, overly long numbers, and excessive nesting depth; verify the parser stops with a handled error.
- Send bodies exceeding byte limits, streaming bodies without `Content-Length`, compressed bodies with large decompressed size, and collections with too many elements.
- Test cases where the subtype is valid, but the caller lacks permission to use that subtype or reference that resource.
- Verify deserialization errors do not expose stack traces, classpath details, internal class names, or secret-bearing payloads in responses or logs.

Integration tests should run through the real HTTP server and production Jackson configuration. Unit tests against an isolated `ObjectMapper` do not prove that ingress limits body size or that the framework actually uses that mapper. Whenever upgrading Jackson or adding dependencies, re-run the subtype and input-limit test suite because classpath contents and parser behavior can change.

Logs should record the request/message ID, endpoint or consumer, error category, JSON path, and validation rule where appropriate. Do not log entire bodies, passwords, tokens, personal data, or sensitive values just for diagnostics. Track parse error rates, unsupported subtypes, oversized requests, and deserialization latency; alert on spikes that may indicate a misbehaving producer or attack activity.

## Production checklist for Jackson

- [ ] APIs use concrete DTOs and do not enable global polymorphic default typing.
- [ ] Where polymorphism is needed, a logical discriminator `Id.NAME` and an explicit subtype list are declared.
- [ ] Class names from payloads (`Id.CLASS`, `Id.MINIMAL_CLASS`) are never used for untrusted data.
- [ ] Unknown subtypes, unknown properties, and trailing tokens are handled under a clear policy.
- [ ] Body byte limits are enforced at both gateway and application, including streaming and post-decompression sizes.
- [ ] Parser constraints for nesting depth, string length, and number length match the Jackson version in use.
- [ ] Element counts, field lengths, and value ranges are bounded in DTOs; large batches use streaming or chunked processing.
- [ ] Bean Validation is triggered before business logic; permissions and relationships are checked separately.
- [ ] Any mapper for legacy typing is isolated, with a deny-by-default validator allowing only tested subtypes.
- [ ] Deserialization error logs do not expose payloads, secrets, or internal details.

Type allowlists ensure Jackson constructs only variants permitted by the contract; input limits keep the parser and application within expected resource budgets. Combining concrete DTOs, parser constraints, byte limits, and business checks turns deserialization into a controllable boundary rather than an open entry point for arbitrary objects.
