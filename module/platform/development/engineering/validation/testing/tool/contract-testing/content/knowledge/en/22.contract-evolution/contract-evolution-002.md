# Adding Response Fields and Consumer Deserialization Tolerance

## Lesson Objectives

A seemingly safe response change—**adding a new JSON field**—can still break old consumers. A provider can return additional data without removing or renaming existing fields, yet a Java/Spring client may reject the payload due to strict deserialization settings, a closed schema, a DTO that rejects unknown properties, or incompatible data processing logic.

This lesson belongs to the **Contract Testing Automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract** module. After this lesson, you will be able to:

- Explain why adding a response field is typically an additive change yet not automatically safe for every consumer.
- Distinguish between **Pact matching**, **JSON deserialization**, **schema validation**, and client **business logic**.
- Inspect Jackson's behavior in Java/Spring when encountering unknown JSON properties.
- Design DTOs and configure mappers so consumers have the appropriate tolerance level.
- Write Pact consumer tests and complementary checks to prove old clients tolerate new fields.
- Use provider verification to protect both old and new consumers during rollout.
- Execute changes in the **expand → migrate → contract** sequence without breaking running clients.
- Identify cases where a new field can still cause errors due to data types, nullability, enums, schemas, or side effects.

## 1. Scenario: Adding a Field Causes Old Applications to Fail Reading the Response

Suppose Checkout is the consumer and Pricing is the provider. The current version of Checkout only uses price and currency:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Pricing needs to add a discount amount so the new Checkout can display promotional pricing:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

Structurally, the provider has **added** a property. The old fields remain, with unchanged names and types. If the consumer ignores unknown properties, the new response can still deserialize into the old DTO and the application continues working.

However, if the consumer uses a JSON mapper or schema validator requiring **only declared fields to appear**, it may reject the response immediately upon seeing `discountMinor`. When that happens:

- The old consumer Pact may still PASS because the contract only requires the old fields.
- Provider verification against the old Pact may PASS because the response still contains the required fields.
- The old consumer application in production can still throw a deserialization error when receiving the real response containing the new field.

This is the key distinction: **Pact checks the interactions described in the contract; it does not automatically test every parser configuration and every binary version running in production.**

## 2. Four Layers Determining Whether a Response Is Compatible

~~~mermaid
flowchart TD
    A["Pricing sends JSON response"] --> B["HTTP client receives bytes"]
    B --> C["JSON parser / deserializer"]
    C --> D["Schema validation (if present)"]
    D --> E["DTO / domain model"]
    E --> F["Checkout business logic"]
    G["Pact contract + matching rules"] -. "Matches response during provider verification" .-> A
    H["Consumer compatibility tests"] -. "Tests actual parser and client" .-> C
~~~

There are at least four independent layers:

| Layer | Question | Example failure |
| --- | --- | --- |
| **Pact matching** | Does the provider response satisfy the expectations recorded in the Pact? | Missing `priceMinor`, changed type of `currency` |
| **Deserialization** | Can the parser convert the JSON into a DTO? | `UnrecognizedPropertyException` on an unknown field |
| **Schema validation** | Does the payload conform to the schema enforced by the client? | JSON Schema sets `additionalProperties: false` |
| **Business logic** | Does the client process the data properly after parsing? | New field alters pricing calculation branches or display |

A test verifying only one layer cannot prove the remaining layers. For example, a passing Pact provider verification does not guarantee the consumer can parse every new response; a passing ObjectMapper test does not guarantee the real provider returns valid data.

## 3. How Does Pact Handle Additional Fields?

In a Pact HTTP interaction, the consumer describes the fields it depends on in the response. For a JSON object, matching typically focuses on the keys described in the expected body. **Extra keys in the actual response are generally allowed**, unless the contract, matchers, plugins, or schema validation impose additional constraints.

Example old consumer Pact:

~~~java
@Pact(consumer = "checkout", provider = "pricing")
RequestResponsePact readsPrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has a VND price")
        .uponReceiving("checkout reads the current price")
        .path("/api/v1/prices/sku-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberType("priceMinor", 199000)
            .stringValue("currency", "VND"))
        .toPact();
}
~~~

This consumer does not require `discountMinor`. When the provider adds that field, provider verification against the old Pact usually still PASSES if the described fields still match and no other rule forbids extra fields.

This is useful: the provider does not need to force all consumers to upgrade at once just because the response is expanded.

However, there are two limitations:

1. **Pact does not run old consumer binaries.** The provider verifier calls the provider and matches the response against the contract.
2. **Pact does not know whether the consumer's parser is strict.** If the consumer Pact test uses an old sample response without `discountMinor`, that test has not verified parsing the new payload.

Therefore, adding a field must be evaluated on both the provider contract side and the consumer deserialization side.

### 3.1. Do Not Turn Pact into Full-Payload JSON Comparison

If a consumer only depends on `sku`, `priceMinor`, and `currency`, describe exactly those fields. Avoid creating contracts that demand the entire response when other fields have no meaning to the consumer; doing so causes harmless additive changes to be blocked.

Conversely, if the consumer actually depends on `discountMinor`, that field must appear in the new consumer's Pact with an appropriate matcher. You cannot simply add the field to a DTO and assume the provider is verified.

### 3.2. When Can an Additional Field Be Rejected?

Situations that can cause provider verification or consumer runtime failures:

- The contract or a plugin enforces a closed schema, forbidding unlisted properties.
- A JSON Schema used by the consumer sets `additionalProperties: false`.
- The consumer runs a strict validator before deserialization.
- The consumer enables `FAIL_ON_UNKNOWN_PROPERTIES`.
- A custom parser or mapping library rejects undeclared fields.
- The response is signed, hashed, or compared by bytes/canonical JSON such that a new field alters the content.
- An intermediary gateway, proxy, or adapter has its own schema and rejects the new payload.

Thus, the statement "adding a field is always backward compatible" is true only when **all relevant consumers accept that expanded structure**.

## 4. Jackson in Java/Spring: What Is an Unknown Property?

When Jackson reads JSON, it tries to map each key to a property, setter, constructor parameter, or field of the Java class. A key with no target destination is called an **unknown property** for the destination type.

Example old DTO:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

New payload:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

The DTO has no `discountMinor` component. The outcome depends on Jackson configuration and how the DTO is constructed.

### 4.1. Strict Configuration

A standalone Jackson `ObjectMapper` commonly enables `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` by default. With this configuration, the parser may throw `UnrecognizedPropertyException`:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

assertThrows(
    UnrecognizedPropertyException.class,
    () -> strictMapper.readValue(jsonWithDiscount, PriceResponse.class)
);
~~~

This is an appropriate choice if the client wants to catch any payload changes outside the declared schema. However, it increases sensitivity to **additional fields** and requires tight version coordination.

### 4.2. Tolerant Configuration

The mapper can be configured to ignore unknown properties:

~~~java
ObjectMapper tolerantMapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

PriceResponse response =
    tolerantMapper.readValue(jsonWithDiscount, PriceResponse.class);

assertEquals("sku-42", response.sku());
assertEquals(199000L, response.priceMinor());
assertEquals("VND", response.currency());
~~~

Then `discountMinor` is not stored in the old DTO, yet the response still deserializes successfully. The old consumer continues using the fields it understands.

A way to scope this per DTO is:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

This annotation expresses intent clearly: the DTO accepts and ignores undeclared fields. You must check that your Jackson version supports the corresponding DTO/record type and that the annotation is applied on the actual deserialization path.

### 4.3. Spring Boot May Configure ObjectMapper Differently from Defaults

Do not infer a Spring Boot application's configuration from the behavior of `new ObjectMapper()` in an isolated unit test. Spring Boot may auto-configure the `ObjectMapper` and Jackson features via properties, customizers, or application-declared beans. Some Spring Boot default configurations allow ignoring unknown properties, but a project may have re-enabled strict mode.

Therefore:

- Test using the **actual injected ObjectMapper** in the consumer application context.
- Check custom `Jackson2ObjectMapperBuilderCustomizer`, modules, and `ObjectMapper` beans.
- Check `MappingJackson2HttpMessageConverter` or the HTTP client converter the application uses.
- If using `RestClient`, `WebClient`, or Feign, verify the actual codec/converter; do not assume all clients share the same mapper.
- If using Kotlin, Jackson Kotlin module, records, Lombok, or constructor-based DTOs, test the exact production data types.

A unit test instantiating its own tolerant mapper does not prove the real client is tolerant if the client uses a different mapper.

## 5. DTO Design and Unknown-Fields Policy

There are three common strategies.

### 5.1. Allow Ignoring Unknown Fields

Used when an API wants to support additive evolution where old consumers keep working:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

**Advantages:**

- Consumers do not have to update just because a provider adds a field.
- Clients are less coupled to response details they do not use.
- Fits JSON APIs with an additive extension policy.

**Trade-offs:**

- New fields can be silently ignored.
- If a provider accidentally renames a field the consumer needs, a tolerant parser will not raise an error; the old field may become null/0 or unmapped.
- Unsuitable if the client must reject any out-of-schema payload for security, regulatory, or integrity requirements.

Thus, tolerant deserialization must go hand in hand with contract tests and validation for **the fields the consumer actually depends on**.

### 5.2. Strict at the DTO or API Level

Strict mode can be kept when payloads must conform to a closed schema, such as an explicitly versioned internal protocol or financial data requiring tight control.

If you choose this approach, adding a field becomes a change requiring coordination. You may need to:

1. Create a new endpoint or API version.
2. Use content negotiation/version headers.
3. Send the new field only to consumers that declared support.
4. Wait for consumers to upgrade before changing the schema.
5. Maintain the old response during the transition period.

Strict mode is not wrong; the risk lies in **not knowing a consumer uses strict mode** while deploying an additive change as if every client were tolerant.

### 5.3. Controlled Capture of Open Fields

If a consumer needs to retain unknown fields for forwarding or auditing, it can use `@JsonAnySetter`/`@JsonAnyGetter`:

~~~java
public class ExtensiblePriceResponse {
    private String sku;
    private long priceMinor;
    private String currency;
    private final Map<String, JsonNode> extensions = new HashMap<>();

    @JsonAnySetter
    void captureUnknown(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    Map<String, JsonNode> extensions() {
        return extensions;
    }

    // Getters/setters for primary fields omitted.
}
~~~

This approach does not simply "ignore": it **retains** unknown properties. Use it only when there is a clear need, because open data can contain sensitive information, large sizes, or untrusted content. You must limit size, control logging, and define which fields are allowed to be forwarded.

## 6. Additive Changes That Can Still Break Consumers

Adding a field is an additive change at the object level, yet many other details can make it incompatible.

| Change accompanying the new field | Risk | Protection |
| --- | --- | --- |
| New field is a very large nested object | Increases payload, timeouts, or memory | Size limits, payload and performance testing |
| New field contains sensitive data | Old client may log/cache the entire response | Review data exposure, masking, and authorization |
| New field is an enum value unknown to old client | Enum deserialization or switch logic may fail | Enum fallback/unknown handling and test new values |
| Old field is renamed simultaneously | Old consumer loses a field it uses | Keep the old field during migration |
| New field is required in a strict schema | Old client lacks the updated schema | Version the schema or deploy schemas first |
| Old field remains but changes semantics | Client parses successfully but processes wrongly | Contract expectations and business tests |
| New field appears as null | Non-null DTO/validation may fail | Agree on omitted/null/default semantics |
| New field changes type across responses | Parser may fail on certain records | Stable types, matchers, and boundary tests |
| New field changes digitally signed JSON format | Signature/canonicalization mismatch | Version payload/signature contracts |
| New field triggers automatic logic in client | Behavior changes even though parser accepts it | Feature flags, explicit opt-in, and consumer tests |

### 6.1. Unknown Field Differs from Unknown Enum Value

Suppose the old DTO has:

~~~java
public enum DeliveryStatus {
    READY,
    SHIPPED
}
~~~

The provider adds value `RETURNED` for an existing `deliveryStatus` field. This is no longer an unknown **property**; it is an unknown **enum value** of a known property. Enabling ignore-unknown-properties does not necessarily solve this case.

The consumer may:

- Throw an error when Jackson cannot map the enum value.
- Map to a fallback if `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` is configured and the enum has `@JsonEnumDefaultValue`.
- Use `String` and handle unknown values itself.
- Parse successfully yet hit business logic with a switch that does not handle the new branch.

Test enum evolution separately; do not treat tolerant property parsing as a guarantee for every response change.

### 6.2. Omitted, Null, and Default Are Not the Same

In Java:

- A missing `long` field may receive default `0` in certain binding styles.
- A `Long` field can be `null`.
- A field explicitly sent as `null` may follow a different code path from an omitted field.
- Constructor validation or Bean Validation may reject both cases.
- Kotlin non-null properties and constructor parameters may follow different rules depending on Jackson module/configuration.

For example:

~~~json
{ "sku": "sku-42", "priceMinor": 199000 }
~~~

is different from:

~~~json
{ "sku": "sku-42", "priceMinor": 199000, "discountMinor": null }
~~~

and different from:

~~~json
{ "sku": "sku-42", "priceMinor": 199000, "discountMinor": 0 }
~~~

When designing a new field, clearly agree on:

- Can the field be absent?
- Can the field be null?
- Does `0` mean "no discount" or is it a valid value?
- Can the old consumer ignore it?
- Does the new consumer need to distinguish omitted from null?

## 7. JSON Schema and OpenAPI: Open or Closed Response Object?

A JSON schema can allow additional fields or forbid them. Example closed schema:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "priceMinor": { "type": "integer" },
    "currency": { "type": "string" }
  },
  "required": ["sku", "priceMinor", "currency"],
  "additionalProperties": false
}
~~~

If a consumer validates responses with this schema, `discountMinor` can be rejected. In JSON Schema, when `additionalProperties` is omitted, the default behavior allows unlisted properties; however, schemas, validators, or OpenAPI tooling can enforce their own rules.

For an API intentionally supporting additive response evolution:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "priceMinor": { "type": "integer" },
    "discountMinor": { "type": "integer" },
    "currency": { "type": "string" }
  },
  "required": ["sku", "priceMinor", "currency"],
  "additionalProperties": true
}
~~~

Points to remember:

- **The provider's schema** describes the payloads the provider can emit.
- **The consumer's schema/validator** describes the payloads the consumer accepts.
- **Pact** describes the interactions the consumer actually needs and the provider must satisfy.
- These three sources must align, though they do not stay synchronized automatically if teams maintain them separately.

Do not just update OpenAPI on the provider side and assume consumers have updated their schemas. If an old consumer has a closed schema, you must know before releasing a response with a new field.

## 8. Designing Consumer Tests to Catch Deserialization Failures

A typical consumer Pact test creates a mock response from the contract. If the old contract lacks `discountMinor`, that test may not include the new field in the payload. You need to add **forward-compatibility checks** running against the real deserializer/client.

### 8.1. Testing the Application's ObjectMapper Directly

Example using the Spring-injected ObjectMapper:

~~~java
@SpringBootTest
class PriceResponseDeserializationTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void oldDtoCanReadResponseWithAnAdditionalField()
            throws Exception {
        String payload = """
            {
              "sku": "sku-42",
              "priceMinor": 199000,
              "discountMinor": 20000,
              "currency": "VND"
            }
            """;

        PriceResponse response =
            objectMapper.readValue(payload, PriceResponse.class);

        assertEquals("sku-42", response.sku());
        assertEquals(199000L, response.priceMinor());
        assertEquals("VND", response.currency());
    }
}
~~~

This is a test example; it needs the application's DTO and Jackson configuration. If this test FAILS with `UnrecognizedPropertyException`, the consumer does not yet accept expanded payloads. You should not just fix the test with a separate mapper; you must update the configuration or DTO that the production HTTP client actually uses.

### 8.2. Testing Through the HTTP Client Adapter

An ObjectMapper test checks the parser, but the adapter may use a different converter. With `RestTemplate`, `RestClient`, `WebClient`, or Feign, send the new payload via an HTTP test server such as MockWebServer/WireMock and call the **production client**.

Example flow:

~~~text
Mock HTTP server:
  GET /api/v1/prices/sku-42
  -> JSON response containing discountMinor

Checkout's actual PricingClient:
  calls test server endpoint
  deserializes using production converter

Assertions:
  client throws no error
  sku, priceMinor, currency remain accurate
  old consumer does not need to read discountMinor
~~~

If the client has retry/error decoders, the test must verify that deserialization errors are not mistaken for network errors that trigger endless retries.

### 8.3. Testing Intentional Strict Mode

If the team decides the consumer must be strict, write a test demonstrating that behavior and include it in the version coordination workflow:

~~~java
@Test
void strictConsumerRejectsUnregisteredFields() {
    assertThrows(
        UnrecognizedPropertyException.class,
        () -> strictObjectMapper.readValue(
            responseWithDiscount,
            PriceResponse.class
        )
    );
}
~~~

This result is not a "bad" test. It is **evidence that adding a field can break this consumer**. The provider then needs to version the response, send the field based on negotiated capability, or wait for the consumer to upgrade before enabling the field.

## 9. Consumer Pact and Provider Verification When Adding a Field

### 9.1. Old Consumer

The old Pact describes:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

The Pact consumer test calls the real client with a mock server response containing only the fields the client uses. It proves the client properly uses the response **described in the Pact**, though it does not prove deserialization tolerance when a new key appears.

Supplement it with a forward-compatibility test using a payload containing `discountMinor` as shown earlier.

### 9.2. New Provider

Pricing returns:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

Provider verification against the old Pact checks the old fields. If matching rules do not forbid extra fields, verification can PASS. That is evidence Pricing still satisfies what the old consumer described.

### 9.3. New Consumer Actually Using the New Field

When the new Checkout needs to display discounts, the new Pact must describe `discountMinor`:

~~~java
.body(new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("priceMinor", 199000)
    .numberType("discountMinor", 20000)
    .stringValue("currency", "VND"))
~~~

Provider verification against the new Pact will FAIL if Pricing does not yet return the field or returns an incompatible type. After the provider adds the field, the new Pact can PASS.

**Required evidence covers both sides:**

| Check | What it proves |
| --- | --- |
| Old consumer Pact | Old fields are still provided |
| Old consumer deserialization test with new field | Old parser/client tolerates the expanded response |
| Provider verifies old Pact | New provider still satisfies old consumer |
| New consumer Pact | New client truly depends on the new field per contract |
| Provider verifies new Pact | New provider satisfies new expectations |
| Business tests | Discount values and calculation rules are correct |

No single check replaces all rows above.

## 10. Expand → Migrate → Contract Deployment Strategy

A safe change should be split into phases.

~~~mermaid
flowchart TD
    A["Current state: old consumer only knows priceMinor field"] --> B["Expand: provider adds discountMinor, keeps old field"]
    B --> C["Verify old Pact + test old consumer deserialization"]
    C --> D["Deploy expanded provider"]
    D --> E["Migrate: new consumer reads discountMinor"]
    E --> F["Publish new Pact and verify provider"]
    F --> G["Monitor consumer versions still using old field"]
    G --> H{"Have all relevant consumers migrated or reached end-of-support?"}
    H -- "No" --> G
    H -- "Yes" --> I["Contract: consider removing priceMinor field"]
    I --> J["Verify all active Pacts and run can-i-deploy"]
~~~

### Phase 1 — Expand Provider

- Add the new field while keeping the old field.
- Keep the names, types, and semantics of old fields unchanged.
- Ensure old consumers tolerate the new field or provide a versioning mechanism if a consumer is strict.
- Run provider verification against all Pacts that still require support.
- Run deserialization tests for critical consumers.

### Phase 2 — Migrate Consumer

- Update the new consumer's DTO and business logic.
- Add Pact interactions/matchers for the new field if the client depends on it.
- Run real client tests against payloads containing the new field.
- Publish the Pact with an immutable consumer version.
- Run provider verification for the new Pact.
- Roll out by channel and track versions still using the old field.

### Phase 3 — Contract Old Field

Consider removing `priceMinor` only when:

- Deployed or still-supported consumers have moved to `discountMinor`/`unitPriceMinor` with the new semantics.
- Release/deployment records reflect the consumer lifecycle.
- Provider verification has no remaining Pacts requiring the old field in the set that must be served.
- External partners/SDKs have been notified and have migration evidence.
- The candidate removing the old field has been verified against all Pacts that must still be supported.
- The deploy gate checks the target environment and version.

Do not delete an old field just because the consumer's `main` branch has changed. Old binaries may still be in use.

## 11. When Is API Versioning Needed Instead of Just Adding a Field?

If a strict consumer cannot change immediately, you can choose:

### 11.1. New Endpoint Version

~~~http
GET /api/v1/prices/sku-42
~~~

The v1 response keeps the old schema.

~~~http
GET /api/v2/prices/sku-42
~~~

The v2 response has the new field or new structure.

The advantage is a clear boundary where consumers choose their version. The trade-off is that the provider must maintain two contracts and two support paths during the transition.

### 11.2. Content Negotiation or Capability

Consumers can send a header indicating capability:

~~~http
GET /api/prices/sku-42 HTTP/1.1
Accept: application/vnd.example.price-v2+json
~~~

Or use a well-designed capability header. The provider sends the new field/shape only when requested by the consumer. This approach requires defining fallbacks, header-based cache keys, gateway rules, and observability; do not add arbitrary headers without a contract.

### 11.3. Feature Flag or Staged Exposure

The provider can enable the new field by consumer identity, tenant, or rollout flag. Authorization must be enforced to prevent cross-tenant data leaks. Contract tests must check both old and new responses under the published conditions.

Versioning is not always necessary for an additive field. It is appropriate when **you cannot guarantee old consumers accept the new payload** or when semantic changes go beyond adding a single property.

## 12. Other Formats: Do Not Apply JSON Rules Mechanically

This lesson uses JSON/Jackson as it is common in Spring REST, but other formats have their own rules.

| Format | Typical behavior when adding a field | What to check |
| --- | --- | --- |
| JSON + Jackson | Depends on FAIL_ON_UNKNOWN_PROPERTIES, annotations, and converters | Actual ObjectMapper, DTO, schema validator |
| JSON + Gson | Often ignores unmapped fields during default deserialization | Type adapters, custom deserializers, and null handling |
| Protobuf binary | A new field with a new field number can usually be skipped by old clients per wire format | Field numbers, reserved fields, scalar default/presence, enums, and generated code |
| Avro | Schema evolution depends on writer/reader schemas and defaults | Schema registry compatibility policy |
| XML | Parser/binder depends on configuration and schema | XSD, unknown elements, namespaces, strict validation |
| GraphQL | Client queries typically receive only requested fields; schema evolution has specific rules | Query validation, deprecation, and generated clients |
| CSV/fixed-width | Adding a column can shift positional parsers | Header handling, column mapping, and format versions |

Do not conclude that "Protobuf is always backward compatible" just by adding a new field. Use a new field number, never reuse deleted numbers, and review `reserved`, enum evolution, `oneof`, JSON mapping, and generated client versions. Similarly, adding an XML element can be rejected by a strict XSD.

Pact contracts and plugins must match the transport/content type being tested. A JSON Pact does not prove an old consumer's Protobuf decoder is compatible.

## 13. Common Failures and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Old Pact provider verification PASSES yet old consumer fails at runtime | Consumer deserializer is strict on unknown fields | Test actual client with new payload; change policy or version the API |
| ObjectMapper unit test PASSES yet HTTP client fails | Client uses a different converter/ObjectMapper | Test through production HTTP adapter |
| DTO does not error yet `discountMinor` is always null | Field name mismatch, naming strategy, or property access | Check JSON property mapping and generated DTO |
| New consumer parses successfully yet displays wrong discount | Business logic or currency units mismatch | Unit tests, exact expectations, and semantics |
| Only some consumer versions fail | A specific version has a different schema/mapper | Matrix by binary version and Pact/compatibility tests |
| Spring Boot local PASSES yet production FAILS | Customizer/profile/converter differs by environment | Inspect ObjectMapper in the corresponding profile |
| Adding a field increases response latency | Large payload or client processes heavy JSON tree | Measure payload, memory, and latency; consider lazy/separate resource |
| Null field causes client failure | Non-null DTO/constructor validation | Agree on null/omitted/default semantics |
| Unknown enum value fails despite ignoring unknown properties | An enum value is not an unknown object key | Enum fallback or string-based tolerant handling |
| New Pact PASSES yet consumer cannot read the field | Consumer Pact test does not use real client/parser or matcher is wrong | Test real consumer, verify field mapping |
| Old consumer does not error in tests yet crashes in production | Test payload lacked the new field | Add forward-compatibility fixture matching new response |
| Added field leaks sensitive data | Additive schema assumed harmless for security | Review data classification, response authorization, and logging |

## 14. Review Checklist Before Adding a Response Field

### Provider Side

- [ ] New field has a clear name, type, unit, and semantics.
- [ ] Old fields are not renamed or deleted in the same change without a migration plan.
- [ ] Null, omitted, default, and zero values are defined.
- [ ] Response does not accidentally expose sensitive data to old consumers.
- [ ] Payload size and latency remain within limits.
- [ ] Provider Pact verification runs against relevant consumer versions.
- [ ] New Pact of the consumer using the new field is verified.
- [ ] Provider state produces stable data and logic tests exist for the new value.

### Consumer Side

- [ ] Actual parser identified: Jackson, Gson, Protobuf, XML, or custom codec.
- [ ] Production client's unknown-field policy checked.
- [ ] Schema validator and `additionalProperties` checked.
- [ ] Old DTO tested against responses containing the new field.
- [ ] Tested through the real HTTP/RPC client, not just a manually instantiated ObjectMapper.
- [ ] Enums, nullability, constructors, and validation checked.
- [ ] Business logic still works when the new field is ignored.
- [ ] New consumer has a Pact describing the field it actually uses.

### CI/CD and Operations Side

- [ ] Pact published under immutable consumer version.
- [ ] Provider verification results attached to the exact provider version.
- [ ] Not checking only the latest Pact; keep deployed/supported old consumers in selectors.
- [ ] Rollout plan deploys provider before consumer when new consumer requires the field.
- [ ] Monitoring exists for deserialization errors after deployment.
- [ ] Old field is not removed before all relevant consumers have migrated or reached valid end-of-support.
- [ ] `can-i-deploy` evaluates the exact target environment.

## 15. Hands-On Exercise

You have a Spring Boot Pricing API. The old Checkout consumer uses DTO:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

The provider wants to add:

~~~json
{
  "discountMinor": 20000
}
~~~

### Part A — Reproduce Strict Deserialization

1. Create a strict `ObjectMapper` with `FAIL_ON_UNKNOWN_PROPERTIES` enabled.
2. Deserialize a response containing `discountMinor`; record the exception.
3. Create a tolerant DTO or mapper, deserialize the same payload, and verify old fields retain correct values.
4. Compare with the `ObjectMapper` injected in the consumer's Spring Boot context.
5. Determine whether the production HTTP client uses that exact `ObjectMapper`.

### Part B — Contract Tests

6. Write an old Pact consumer interaction describing only `sku`, `priceMinor`, and `currency`.
7. Have the provider add `discountMinor` while keeping old fields; run provider verification against the old Pact.
8. Write a forward-compatibility test for the old client using a real payload with the new field.
9. Create a new consumer version reading `discountMinor`, updating the Pact to require this field.
10. Intentionally make the provider omit the new field or return the wrong type; confirm Pact provider verification catches it.

### Part C — Evolution and Rollout

11. Propose a provider/consumer deployment order for both tolerant and strict consumer cases.
12. Design expand → migrate → contract, defining criteria to drop the old field.
13. Try adding a new enum value and explain why ignoring unknown JSON properties is not sufficient.
14. Create a closed JSON schema with `additionalProperties: false`, then switch to an open schema and explain the impact.
15. Propose metrics/logs to detect deserialization errors on old consumer versions after rollout.

**Passing criteria:** able to explain why an old provider Pact can PASS while old clients still fail deserialization, demonstrate the behavior of the production ObjectMapper/converter, have a new Pact protecting the new field, and build a response evolution plan that does not break supported consumers.

## Summary

**Adding a response field is safe only when consumers can actually accept the expanded payload.** Pact matching typically allows extra fields beyond what the consumer describes, yet Pact does not automatically run the parsers of every consumer binary. In Java/Spring, you must check the actual `ObjectMapper` and HTTP converter, unknown-property policy, schema validation, DTOs, enums, and nullability. Combining old/new Pacts, forward-compatibility deserialization tests, and an expand → migrate → contract strategy helps providers add data while protecting deployed consumers. If a consumer must stay strict, coordinate explicit versioning or capabilities instead of assuming every additional field is compatible.
