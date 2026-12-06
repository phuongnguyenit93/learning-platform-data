# Payload Decoding Errors and Data Structure Incompatibilities

An RSocket connection can be established successfully and yet interactions still fail when one side cannot decode a payload. A Java server might receive valid bytes that Jackson fails to map to a DTO; a browser might send JSON as a double-encoded string; or two services might use the same field name with different data types. For metadata, errors can even surface before a handler runs because an entry was sent with a MIME type for which the server has no decoder registered.

RSocket transmits payloads consisting of data and metadata, but the protocol does not define the business structure of those bytes. Both peers must agree on MIME types, serializers, schemas, and compatibility rules. Therefore, transport/frame errors, codec selection, parsing, structural mapping, metadata decoding, and business validation must be diagnosed separately.

This lesson focuses on Java and Spring Boot clients/servers as well as peers written in JavaScript or other languages. You will learn how to read error signs, inspect MIME types, configure Jackson, handle schema changes safely, build shared fixtures, and test bidirectional compatibility.

After this lesson, you will be able to:

- Distinguish transport/protocol errors from codec, schema, and validation errors.
- Understand the role of data MIME type and metadata MIME type in RSocket.
- Recognize malformed JSON, wrong encodings, double encoding, and type mismatches.
- Diagnose Jackson errors when mapping JSON to Java records/DTOs.
- Handle missing fields, new fields, nulls, new enums, large integers, decimals, and timestamps.
- Decode Composite Metadata and custom metadata with the right MIME types.
- Design schema versioning and backward/forward-compatible changes.
- Write contract tests with fixtures across Java and JavaScript.
- Collect useful logs without leaking sensitive payloads or metadata.

## 1. RSocket Payload Does Not Equal JSON

RSocket transmits frames containing data and metadata. The protocol defines framing, stream IDs, interaction models, and payload exchange; it does not require data to be JSON or metadata to be a specific Java DTO.

A Payload can contain:

- Data: bytes of application content.
- Metadata: bytes describing route, authentication context, tracing context, or extension info.

~~~mermaid
flowchart TD
    A[Application object] --> B[Serializer / Encoder]
    B --> C[Data bytes]
    D[Route / tenant / trace] --> E[Metadata encoder]
    E --> F[Metadata bytes]
    C --> G[RSocket Payload]
    F --> G
    G --> H[Transport TCP or WebSocket]
    H --> I[Remote Payload]
    I --> J[Data decoder]
    I --> K[Metadata decoder]
    J --> L[Application DTO]
    K --> M[Route and metadata context]
~~~

For instance, the same InventoryCheck can be encoded as JSON, CBOR, or Protobuf. If the client sends JSON while the server selects a Protobuf decoder, the bytes still traverse the transport, but they cannot be interpreted properly.

An important principle: **the Java type of an object is not sent over the wire**. The receiving peer receives bytes and can only reconstruct objects using the codec and schema agreed upon by both sides.

## 2. Classify the Error Layer Before Changing Code

When seeing a "payload decode failed" error, determine which layer failed.

| Layer | Symptoms | Example causes |
|---|---|---|
| DNS/TCP/TLS/WebSocket | No complete RSocket interaction | Wrong host, connection refused, TLS handshake, WebSocket upgrade |
| RSocket frame/protocol | Connection or stream hits protocol error | Malformed frame, invalid stream state |
| MIME type/codec selection | No matching decoder found | Client and server declare different data MIME types |
| Byte decoding | Bytes cannot be parsed | Invalid UTF-8, corrupt JSON, truncated Protobuf |
| DTO mapping | Parses cleanly, but cannot map to object | String instead of integer, missing required field |
| Metadata decoding | Route may arrive, yet custom metadata fails | Entry MIME type unregistered, invalid metadata JSON |
| Schema validation | Object created, yet invalid | Negative quantity, unsupported enum |
| Business logic | Handler runs and returns error | Business state disallows the operation |

Do not start by changing DTOs or disabling strict deserialization. First prove what bytes, MIME types, and schemas both sides are actually using.

### Quick Diagnostic Tree

~~~mermaid
flowchart TD
    A[Interaction fails] --> B{Transport connected?}
    B -->|No| C[Check DNS TCP TLS WebSocket]
    B -->|Yes| D{RSocket SETUP accepted?}
    D -->|No| E[Check protocol version and setup MIME types]
    D -->|Yes| F{Correct data MIME type?}
    F -->|No| G[Align encoder and decoder]
    F -->|Yes| H{Bytes parse successfully?}
    H -->|No| I[Inspect encoding and serializer]
    H -->|Yes| J{DTO mapping succeeds?}
    J -->|No| K[Check schema and field types]
    J -->|Yes| L{Metadata valid?}
    L -->|No| M[Check Composite Metadata entries]
    L -->|Yes| N[Check domain validation and handler]
~~~

## 3. Check Data MIME Type and Metadata MIME Type

RSocket SETUP negotiates default MIME types for a connection's data and metadata. In Spring, RSocketRequester can configure both data MIME type and metadata MIME type.

Client-side example:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .metadataMimeType(
        MimeType.valueOf(
            "message/x.rsocket.composite-metadata.v0"
        )
    )
    .tcp("inventory.internal", 7000);
~~~

In this example:

- Data MIME type is application/json.
- Metadata MIME type is Composite Metadata.
- Entries inside Composite Metadata still have their own MIME types, such as routing metadata or custom tenant metadata.

Do not confuse the Composite Metadata MIME type with the MIME types of individual entries. Also do not assume application/json for data automatically means every metadata entry is JSON.

When diagnosing, compare:

1. Which data MIME type the client declared in SETUP.
2. Whether the server has a decoder supporting that MIME type.
3. Which metadata MIME type the client declared.
4. If using Composite Metadata, what MIME type each entry has.
5. Whether the MIME types have exact spelling and versions.
6. Whether both sides use compatible serializer formats and configurations.

A peer may accept the transport and SETUP, yet fail when a handler receives a payload with an incompatible structure. SETUP succeeding does not guarantee all subsequent payloads are valid.

## 4. Common JSON Errors

### Malformed JSON Syntax

Example of invalid JSON:

~~~json
{
  "sku": "SKU-42",
  "quantity": 3,
}
~~~

The trailing comma after quantity is rejected by standard JSON. Jackson may report JsonParseException or a similar syntax error.

Inspect the actual bytes before parsing. Do not rely only on inspecting the object on the sending side because serializers or intermediaries may change the representation.

### Double-Encoded JSON

A common mistake is encoding JSON to a String and then passing that String into a JSON encoder. Instead of sending a JSON object, the client sends a JSON string containing JSON text.

Correct JSON object:

~~~json
{
  "sku": "SKU-42",
  "quantity": 3
}
~~~

Double-encoded JSON string:

~~~json
"{\"sku\":\"SKU-42\",\"quantity\":3}"
~~~

In the second case, the decoder may produce a String instead of InventoryCheckRequest. When the server expects an object, Jackson reports it cannot deserialize a String into a DTO.

On the JavaScript side, pass the object to the serializer exactly once:

~~~javascript
const request = {
  sku: "SKU-42",
  quantity: 3
};

// The RSocket JSON encoder is responsible for serializing the object.
return requester.route("inventory.check").data(request);
~~~

If the client API requires raw bytes, stringify once and encode as UTF-8. Never pass an already-stringified JSON string back into an encoder that stringifies again.

### UTF-8 Encoding

JSON exchanged between peers should use UTF-8 per contract. Errors can happen when:

- One side encodes with a different charset.
- Bytes are split mid-character for multi-byte characters.
- Relying on the OS default charset.
- Treating binary data as text.
- Adding a BOM or unexpected characters rejected by the parser.

In browsers, use TextEncoder/TextDecoder with UTF-8. In Java, use explicit charsets when handling bytes manually:

~~~java
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

String decoded = new String(
    bytes,
    StandardCharsets.UTF_8
);
~~~

Do not convert every payload to a String for debugging. Protobuf, CBOR, or binary payloads can contain non-text bytes.

## 5. JSON Parses, Yet DTO Mapping Fails

JSON can be syntactically valid while remaining incompatible with the Java DTO.

Example DTO:

~~~java
public record InventoryCheckRequest(
    String sku,
    Integer quantity,
    Integer contractVersion,
    String requestId,
    Instant requestedAt
) {}
~~~

Valid payload:

~~~json
{
  "sku": "SKU-42",
  "quantity": 3
}
~~~

Wrong-type payload:

~~~json
{
  "sku": "SKU-42",
  "quantity": "three"
}
~~~

The JSON parser can read the structure, yet Jackson cannot map the string "three" to Integer. Errors typically fall under MismatchedInputException or InvalidFormatException.

Distinguish between:

- Parse error: JSON is syntactically invalid.
- Mapping error: JSON is valid, yet cannot be converted to Java types.
- Validation error: mapping succeeds, yet values violate business rules.

For example, quantity = -3 maps cleanly to Integer, yet must be rejected by validation.

## 6. Missing Fields, Extra Fields, and Null

These three states can carry different meanings:

~~~json
{}
~~~

~~~json
{
  "displayName": null
}
~~~

~~~json
{
  "displayName": ""
}
~~~

- Absent field: the producer did not send the field.
- Null: the producer explicitly sent null.
- Empty string: the producer sent a zero-length string.

In a PATCH command, an absent field might mean keep existing value; null might mean clear value. If the two sides adopt different conventions, payloads decode cleanly yet corrupt data.

### Required Fields

If a DTO requires quantity while the payload omits it, primitive int may receive default 0 under some mapping configurations; Integer may receive null. Do not rely on implicit defaults to validate required fields.

Explicitly validate after decoding or configure Jackson to require mandatory properties for creators/records according to the library version in use.

Validation example:

~~~java
public record InventoryCheckRequest(
    @NotBlank String sku,
    @NotNull @Positive Integer quantity
) {}
~~~

Validation must be invoked in the processing flow per Spring's configuration. Annotations on a record do not automatically ensure every decoding path validates unless the handler triggers it.

### New Fields and Unknown Properties

A newer server may add a field:

~~~json
{
  "sku": "SKU-42",
  "quantity": 3,
  "warehouseRegion": "south"
}
~~~

Older clients lack the warehouseRegion field. If the decoder is strict on unknown properties, it can reject the payload. If the decoder ignores unknown fields, older clients still read what they understand.

Policy should follow the compatibility direction:

- Consumers should ignore unknown fields if the contract permits additive extensions.
- Producers should not immediately force old consumers to send new fields.
- New fields should be optional or have compatible defaults.
- In contract tests, run strict validation to catch unintended changes.
- Do not globally disable FAIL_ON_UNKNOWN_PROPERTIES without evaluating schema drift risks.

## 7. Consistent Jackson Configuration in Spring RSocket

If Spring uses Jackson encoders/decoders, the ObjectMapper configuration must align with the wire contract rules. The example below registers the Java Time module, uses ISO-8601 for dates, and enables unknown-property checks for strict contracts in this example.

~~~java
@Configuration
public class RSocketCodecConfiguration {

    @Bean
    ObjectMapper wireObjectMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .build();
    }

    @Bean
    RSocketStrategies rSocketStrategies(
            ObjectMapper wireObjectMapper) {

        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(
                    new Jackson2JsonEncoder(wireObjectMapper)
                )
            )
            .decoders(decoders ->
                decoders.add(
                    new Jackson2JsonDecoder(wireObjectMapper)
                )
            )
            .build();
    }
}
~~~

Related imports generally belong to Jackson Databind, Jackson datatype-jsr310, Spring HTTP codecs, and Spring Messaging RSocket. Use the Spring/Jackson versions managed by your project; constructors and codec APIs may vary across versions.

If you want consumers to ignore new fields, choose another configuration:

~~~java
ObjectMapper tolerantMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Do not apply this option blindly. Disabling strict unknown-field checks aids forward compatibility with additive fields, yet it can mask producers sending misspelled field names or schema drift. Consider strict contract tests in CI combined with a tolerant reader policy at runtime.

## 8. Cross-Language Data Type Errors

Java and JavaScript do not share the same representation range for every type.

| Data | Java | JavaScript | Wire recommendation |
|---|---|---|---|
| Small integer | int/Integer | number | Bounded JSON integer |
| 64-bit ID | long | number unsafe at large range | JSON string |
| Money | BigDecimal | Floating-point Number | Decimal string or minor units |
| Timestamp | Instant | Date (milliseconds) | ISO-8601 UTC string |
| Enum | enum | string | String with unknown-value policy |
| Binary | byte[] | Uint8Array | Agreed binary codec |
| Optional | null/reference | undefined/null | Clear absent/null rule |

### Large Integers

JavaScript Number only represents integers accurately up to 2^53 - 1. If the server sends a long exceeding this limit as a JSON number, the browser may parse an approximate value without throwing an error.

For example, send large IDs as strings:

~~~json
{
  "eventSequence": "9223372036854775806"
}
~~~

Java can parse to long/BigInteger after validation; JavaScript can use BigInt internally and convert to string when serializing.

### Decimals and Currency

Java BigDecimal provides decimal precision; JavaScript Number uses binary floating point. Avoid transmitting money as a JSON number when exact precision is required.

~~~json
{
  "currency": "VND",
  "amount": "125000.50"
}
~~~

Contracts must specify scale, decimal separator, currency, and rounding. Do not include thousands separators.

### Timestamps

Use ISO-8601 UTC with the Z suffix:

~~~json
{
  "createdAt": "2026-11-22T10:15:30.125Z"
}
~~~

Java uses Instant; JavaScript Date only preserves millisecond precision. If nanoseconds are required, pass a dedicated well-defined representation, such as epochSeconds and nanos.

## 9. New Enums and Unknown Values

Suppose the server adds an EXPIRED status:

~~~java
public enum ReservationStatus {
    HELD,
    RELEASED,
    EXPIRED
}
~~~

Older clients only know HELD and RELEASED. Upon receiving EXPIRED, the decoder may throw an error if enum mapping is strict.

Design options:

- Keep wire values as strings and map unknown values to UNKNOWN at the application layer.
- Configure an enum fallback if supported by the library and aligned with policy.
- Introduce a new version if clients must run mandatory logic for the new enum.
- Roll out servers in phases so older clients have time to update.

Do not automatically map every unknown enum to a business state that triggers side effects. UNKNOWN can be used for display or logging; critical operations should still reject states they do not understand.

## 10. Field Naming Rules and Serializers

Field names are part of the contract. Java may use camelCase, snake_case, or annotations depending on Jackson settings. JavaScript may generate keys following its own conventions.

For example, the server expects:

~~~json
{
  "orderId": "order-42",
  "createdAt": "2026-11-22T10:15:30Z"
}
~~~

Yet the client sends:

~~~json
{
  "order_id": "order-42",
  "created_at": "2026-11-22T10:15:30Z"
}
~~~

If ObjectMapper does not configure a matching naming strategy or the DTO lacks JsonProperty, fields may be ignored or cause errors.

Pick a single wire convention and test it. When mapping names that differ from Java identifiers:

~~~java
public record OrderEvent(
    @JsonProperty("order_id") String orderId,
    @JsonProperty("created_at") Instant createdAt
) {}
~~~

Do not switch naming strategies across services without versioning or a compatibility transition phase.

## 11. Metadata Decoding Is a Separate Path

RSocket metadata is not decoded automatically using the data DTO. Routing metadata, Composite Metadata, and custom metadata each have their own format.

For example, Composite Metadata can contain:

- A routing entry with the standard routing MIME type.
- Authentication metadata.
- Tenant metadata as vendor-MIME JSON.
- Correlation/trace metadata.

When Spring does not extract a custom entry, the handler may be missing a header even when data JSON is completely valid.

### Register a Custom Metadata Extractor

~~~java
@Configuration
public class RSocketMetadataConfiguration {

    static final MimeType TENANT_MIME =
        MimeType.valueOf(
            "application/vnd.acme.tenant-v1+json"
        );

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder())
            )
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder())
            )
            .metadataExtractorRegistry(registry -> {
                registry.metadataToExtract(
                    TENANT_MIME,
                    TenantContext.class,
                    "tenant"
                );
            })
            .build();
    }
}
~~~

Handler:

~~~java
@MessageMapping("inventory.check")
public Mono<InventoryResult> check(
        InventoryCheckRequest request,
        @Header("tenant") TenantContext tenant) {

    return inventoryService.check(
        tenant.tenantId(),
        request.sku(),
        request.quantity()
    );
}
~~~

The tenant header name must match the name registered in metadataToExtract. The client must send the entry with the exact TENANT_MIME and encode JSON per the agreed TenantContext schema.

Metadata may parse into an object and still be untrusted from a security standpoint. tenantId inside metadata is not proof of authentication; the server must authenticate the principal and verify access rights.

## 12. Distinguish Routing Metadata from Custom Metadata

Common mistakes:

- Sending the route as custom JSON while the server expects a standard routing entry.
- Sending Composite Metadata while forgetting to declare the metadata MIME type in SETUP.
- Using the wrong routing MIME type.
- Sending a tenant entry under application/json while the server registered a vendor MIME type.
- Sending an entry with wrong length/encoding when assembling bytes manually.
- Sending text metadata while the server expects a binary codec.

Use the RSocket library's encoder/metadata APIs instead of hand-assembling Composite Metadata bytes. Composite Metadata is a binary format consisting of MIME type headers and lengths; a plain JSON string cannot replace that structure.

When debugging, log the MIME type name, metadata byte count, and received entry types. Do not log tokens, credentials, or full raw metadata.

## 13. Schema Evolution and Version Compatibility

Schemas evolve over time. A new service may talk to older clients during rolling deployments. Identify which changes are compatible.

| Change | Typical compatibility | Handling |
|---|---|---|
| Add optional field | Usually compatible if readers ignore unknown fields | Provide default/optional semantics |
| Add required field | Incompatible with old producers | Transition phase or new version |
| Remove field | May break old consumers | Deprecate first, maintain alias |
| Rename field | Incompatible without an alias | Support both old and new names during transition |
| Change field type | Usually incompatible | New field or new version |
| Add enum value | Conditional | Unknown-value policy |
| Change field meaning | Dangerous even if decoding succeeds | New version and migration |
| Change data MIME type | Requires both sides' support | Planned dual-read/dual-write |

### Version Inside Payload

Example:

~~~json
{
  "contractVersion": 2,
  "orderId": "order-42",
  "priority": "HIGH"
}
~~~

The server can choose a schema based on contractVersion. However, a version field only helps if the decoder is flexible enough to read an envelope and dispatch to the matching schema. If a version 1 DTO knows nothing of contractVersion or the decoder is strict, design an explicit envelope or appropriate route/version MIME type.

### Version in MIME Type

For custom metadata or specialized payload formats, versioned vendor MIME types can be used:

~~~text
application/vnd.acme.order-v1+json
application/vnd.acme.order-v2+json
application/vnd.acme.tenant-v1+json
~~~

MIME type versioning makes codec selection explicit. It does not replace schema validation and does not automatically migrate data.

## 14. When Using Protobuf or CBOR

JSON is not the only option. With binary codecs, the same principles hold: both peers must agree on MIME types, schemas, and serializer versions.

### Protobuf

Protobuf uses field numbers rather than JSON field names as wire identifiers. When evolving schemas:

- Never reuse removed field numbers.
- Mark removed field numbers/names as reserved.
- Add new fields with new field numbers.
- Keep wire types compatible.
- Do not change the meaning of existing fields.
- Test new producers against old consumers and vice versa.

A Protobuf message can decode cleanly and still be misinterpreted if both sides reuse a field number for different meanings. Schema compatibility checks are therefore more important than merely confirming the decoder throws no exceptions.

### CBOR and Other Serializers

CBOR can reduce size and support richer data types than JSON, yet it still requires shared mapping rules and codecs. Do not send CBOR bytes with data MIME type application/json.

When migrating serializers, roll out compatibility in phases:

1. Server supports reading both old and new formats if architecture permits.
2. New clients send the new format.
3. Monitor the count of peers still using the old format.
4. Retire the old format once no clients remain.
5. Remove the old decoder in a later release.

## 15. Read Exceptions to Locate the Cause

Exception messages help narrow down the problem:

| Exception/symptom | Likelihood | What to check |
|---|---|---|
| JsonParseException | Malformed JSON syntax | Actual bytes, commas, quotes, truncation |
| MismatchedInputException | JSON shape/type does not match DTO | Expected object/array/string/number |
| InvalidFormatException | Value cannot convert to target type | Enum, date, number format |
| UnrecognizedPropertyException | Unknown field with strict decoder | Schema version, naming, unknown-field policy |
| InvalidDefinitionException | DTO/serializer misconfigured | Constructor, record, modules, annotations |
| DecodingException | Error at codec layer | MIME type, decoder, and root cause |
| No decoder for type/MIME | Codec does not support type or MIME | RSocketStrategies and content type |
| Missing header/metadata | Metadata not extracted | Composite Metadata entry and extractor |
| Validation error | Decode succeeded, yet data is invalid | Constraints and business rules |

Exact exception names and how Spring wraps errors vary across versions. Always inspect the root cause and site of failure, not just the outer exception.

### Reading the Root Cause

When logging errors, record:

- Route or interaction type.
- Data MIME type and metadata MIME type.
- Contract/schema version if present.
- Target DTO type.
- Exception class and root cause.
- Sanitized request/correlation ID.
- Stream ID if exposed by instrumentation.

Do not log full payloads or tokens to debug. Instead, use sanitized reproduction fixtures, byte lengths, hashes, or synthetic test samples.

## 16. Step-by-Step Diagnostic Workflow

When receiving decode errors in production, proceed in order:

1. Confirm transport and RSocket connection are established.
2. Determine whether the error is at SETUP, connection-level, or stream-level.
3. Record route, interaction type, and stream ID if available.
4. Read the negotiated data MIME type and metadata MIME type.
5. Identify the active serializer/codec on both peers.
6. Obtain a fixture or synthetic payload with the same structure to reproduce.
7. Check UTF-8, JSON syntax, or binary format.
8. Decode the payload using the exact runtime ObjectMapper/codec.
9. Compare field names, types, nulls, defaults, enums, and timestamps.
10. Inspect custom metadata entries, MIME types, and extractors separately.
11. Run schema validation and business validation separately.
12. Cross-test old and new producer/consumer versions.
13. Fix the contract or codec and add a regression test.
14. Deploy in phases and monitor the decode failure rate.

Do not change multiple variables at once. For example, changing a DTO, disabling unknown-property checks, and altering the MIME type in a single release makes it difficult to identify the actual root cause.

## 17. Create Shared Golden Fixtures

A golden fixture is a canonical sample payload stored in a contract repository or test suite. Java, JavaScript, and other services read that same fixture.

Example request fixture:

~~~json
{
  "contractVersion": 1,
  "requestId": "req-42",
  "sku": "SKU-42",
  "quantity": 3,
  "requestedAt": "2026-11-22T10:15:30.000Z"
}
~~~

Response fixture:

~~~json
{
  "contractVersion": 1,
  "requestId": "req-42",
  "sku": "SKU-42",
  "available": true,
  "availableQuantity": 18,
  "checkedAt": "2026-11-22T10:15:30.125Z"
}
~~~

Metadata fixture:

~~~json
{
  "tenantId": "tenant-17"
}
~~~

Each fixture should clearly document:

- Whether it is data or metadata.
- MIME type.
- Route and interaction type.
- Schema/contract version.
- Producer/consumer direction.
- Required and optional fields.
- Expected parse/validation outcome.

Do not compare raw JSON strings by key order if key order is not part of the contract. Parse the JSON and compare structure and values. If payloads are digitally signed or hashed, define canonicalization separately.

## 18. Java Contract Tests with Jackson

A Java test should use the exact same ObjectMapper and modules as runtime. Example:

~~~java
class InventoryPayloadContractTest {

    private final ObjectMapper mapper =
        JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .build();

    @Test
    void decodesCanonicalFixture() throws Exception {
        String json = """
            {
              "contractVersion": 1,
              "requestId": "req-42",
              "sku": "SKU-42",
              "quantity": 3,
              "requestedAt": "2026-11-22T10:15:30.000Z"
            }
            """;

        InventoryCheckRequest request =
            mapper.readValue(json, InventoryCheckRequest.class);

        assertThat(request.sku()).isEqualTo("SKU-42");
        assertThat(request.quantity()).isEqualTo(3);
        assertThat(request.requestId()).isEqualTo("req-42");
    }
}
~~~

Testing encoding:

~~~java
@Test
void encodesExpectedWireFields() throws Exception {
    InventoryCheckRequest request = sampleRequest();

    JsonNode tree = mapper.readTree(
        mapper.writeValueAsBytes(request)
    );

    assertThat(tree.path("sku").asText()).isEqualTo("SKU-42");
    assertThat(tree.path("quantity").asInt()).isEqualTo(3);
    assertThat(tree.path("contractVersion").asInt()).isEqualTo(1);
}
~~~

Tests must verify both reading and writing directions. A DTO that decodes a fixture does not prove the serializer produces the right field names or timestamp format when emitting.

## 19. JavaScript Contract Tests

JavaScript reads the same fixture and validates the schema:

~~~javascript
function validateInventoryRequest(value) {
  if (value.contractVersion !== 1) {
    throw new Error("Unsupported contractVersion");
  }

  if (typeof value.requestId !== "string" ||
      value.requestId.length === 0) {
    throw new Error("requestId must be a non-empty string");
  }

  if (typeof value.sku !== "string" ||
      value.sku.length === 0) {
    throw new Error("sku must be a non-empty string");
  }

  if (!Number.isSafeInteger(value.quantity) ||
      value.quantity <= 0) {
    throw new Error("quantity must be a positive safe integer");
  }

  if (typeof value.requestedAt !== "string" ||
      Number.isNaN(Date.parse(value.requestedAt))) {
    throw new Error("requestedAt must be a valid timestamp");
  }

  return value;
}
~~~

If using JSON Schema, you can run the same schema in JavaScript tests with a validator like Ajv and a matching validator on the Java side. Pin schema versions and validator versions to avoid discrepancies across environments.

Bidirectional contract tests need to confirm:

| Producer | Consumer | What to confirm |
|---|---|---|
| Java | JavaScript | Browser parses payloads produced by Java |
| JavaScript | Java | Jackson decodes payloads from browser properly |
| Java | Java | Backend round-trip |
| JavaScript | JavaScript | Browser serializer/parser |
| Java metadata | Spring extractor | Right MIME type and metadata object |
| Browser metadata | Spring extractor | Composite entries decode properly |

Java round-trip tests alone do not prove cross-language compatibility.

## 20. Testing Over Real RSocket

After unit contract tests, run integration tests over a real transport to verify SETUP, MIME types, routing metadata, and codecs together.

A request-response scenario:

~~~mermaid
sequenceDiagram
    participant C as JavaScript / Java client
    participant R as RSocket transport
    participant S as Spring responder
    C->>R: SETUP with data/metadata MIME types
    R->>S: Connection established
    C->>R: REQUEST_RESPONSE + route metadata
    C->>R: JSON data bytes
    R->>S: Payload
    S->>S: Decode data and extract metadata
    S->>S: Validate DTO
    S-->>R: Encoded response payload
    R-->>C: Response bytes
    C->>C: Decode and validate response
~~~

Tests should confirm:

- SETUP uses expected MIME types.
- Route is extracted properly.
- Data decodes into the expected DTO.
- Custom metadata maps to the expected header.
- Response encodes per contract.
- Decode errors return observable errors without leaking payloads.
- A single stream error is not mistaken for a broken connection if the protocol/session stays alive.

If a browser is a peer, run tests over WebSocket/WSS in browser automation or an equivalent browser runtime. Pure Node tests do not cover browser WebSocket, cookie, and Origin behavior.

## 21. Edge-Case Data and Schema Compatibility Tests

The test suite should include both valid payloads and payloads that must be rejected.

| Case | Payload | Expected outcome |
|---|---|---|
| Missing required field | No sku | Validation/decode failure per contract |
| Wrong type | quantity is "three" | Mapping failure |
| Negative quantity | quantity = -1 | Domain validation failure |
| New field | Includes warehouseRegion | Old consumer ignores or handles per policy |
| Null | displayName = null | Follows null semantics |
| Absent field | No displayName | Follows absent/default semantics |
| New enum | status = "EXPIRED" | Unknown-value policy |
| Large ID | 64-bit numeric string | Preserved accurately |
| Decimal | amount = "125000.50" | No loss of precision |
| Timestamp without timezone | Local datetime | Rejected if contract requires UTC |
| Unicode | Vietnamese and non-BMP characters | Exact round-trip |
| Double-encoded JSON | String containing JSON | Rejected or flagged as wrong shape |
| Wrong MIME type | JSON bytes tagged with different MIME | Does not pick wrong decoder |
| Missing metadata | No tenant entry | Rejected if tenant is required |
| Truncated payload | Cut-off JSON/binary | Categorized decode failure |

### Compatibility Matrix

Test old and new producers and consumers:

| Producer | Consumer | Goal |
|---|---|---|
| v1 | v1 | Baseline |
| v1 | v2 | New consumer reads old data |
| v2 | v1 | Old consumer tolerates new fields if contract allows |
| v2 | v2 | Current version |
| v2 metadata | v1 metadata decoder | Verify version/fallback policy |

If a change is incompatible, introduce a new version or a transition phase. Never deploy breaking changes simultaneously on both sides during rolling upgrades without a compatibility mechanism.

## 22. Safe Observability and Logging for Decode Errors

Metrics should categorize errors by layer:

- Codec selection failure.
- JSON/binary parse failure.
- DTO mapping failure.
- Metadata extraction failure.
- Schema validation failure.
- Business validation failure.
- Unsupported contract version.

Low-cardinality tags:

- service.
- peer.
- route.
- data MIME type.
- metadata MIME type.
- contract version.
- codec.
- error category.
- transport.

Never put unique requestId, userId, arbitrary tenantId, or raw payloads into metric labels.

Structured logs can record:

~~~json
{
  "event": "rsocket.payload.decode.failed",
  "service": "inventory-service",
  "peer": "order-service",
  "route": "inventory.check",
  "transport": "tcp",
  "dataMimeType": "application/json",
  "metadataMimeType": "message/x.rsocket.composite-metadata.v0",
  "targetType": "InventoryCheckRequest",
  "contractVersion": 1,
  "errorCategory": "DTO_MAPPING",
  "exception": "MismatchedInputException",
  "payloadBytes": 148,
  "correlationId": "corr-91"
}
~~~

In this example, payloadBytes is the byte count, not the content. correlationId should follow logging policy. Never log tokens, credentials, PII, or raw payloads.

## 23. Quick Fixes That Make Things Worse

| Quick fix | Risk | Proper fix |
|---|---|---|
| Disable all validation | Invalid data enters the domain | Separate decoding from domain validation |
| Ignore all unknown fields | Hides producers sending misspelled names | Strict contract tests and an appropriate tolerant runtime policy |
| Force all numbers to String | Alters the wire contract | Define types per field |
| Convert all payloads to UTF-8 String | Breaks binary codecs | Dispatch by MIME type |
| Catch all exceptions and return null | Loses root cause and creates secondary errors | Categorize and return semantic errors |
| Retry all decode failures | Invalid payloads will not become valid | Retry only transient errors |
| Change DTO without fixture tests | Other language peers still fail | Golden fixtures and cross-language tests |
| Hand-assemble Composite Metadata | Wrong MIME/length/headers | Use standard encoder APIs |
| Log full payloads | Leaks sensitive data | Log sanitized technical metadata |
| Use the same DTO class as contract | Other languages cannot share classes | Runtime-independent schemas |

## 24. Production Incident Resolution Workflow

1. Collect correlation ID, route, interaction type, and failure timestamp.
2. Identify whether the error is at transport, SETUP, connection, or stream level.
3. Compare data MIME type and metadata MIME type.
4. Identify the actual serializer/codec on client and server.
5. Obtain a sanitized payload fixture to reproduce.
6. Parse the bytes using the exact runtime codec.
7. Inspect field names, types, nulls, defaults, enums, numbers, and timestamps.
8. Inspect custom metadata entries and MetadataExtractor.
9. Separate decode failures from validation/business errors.
10. Create a regression test using the failing fixture.
11. Update the schema or codec following the versioning strategy.
12. Run the old/new compatibility matrix and RSocket integration tests.
13. Deploy in phases and monitor error rates by codec/version.
14. Remove old schemas/codecs once no peers use them.

This workflow targets the true root cause. A wrong MIME type requires fixing negotiation or codec registration; a new enum requires an unknown-value policy or versioning; a negative quantity requires domain validation, not swapping serializers.

## Key Takeaways

- RSocket transmits bytes; the protocol does not define business data schemas.
- Data MIME type and metadata MIME type are two distinct settings.
- Composite Metadata holds entries with their own MIME types.
- Malformed JSON differs from valid JSON that cannot map to a DTO.
- Double encoding can cause the server to receive a String instead of an object.
- Absent fields, nulls, and default values carry different semantics.
- Java long, BigDecimal, Instant, and enums need clear wire rules when communicating with JavaScript.
- Schema evolution needs policies for new fields, required fields, new enums, and versioning.
- Metadata decoding must be checked separately from data decoding.
- Golden fixtures and bidirectional contract tests are needed to prove cross-language compatibility.
- Log MIME types, routes, codecs, and exception categories; never log tokens or sensitive payloads.
- Only retry transient errors; schema mismatches require fixing contracts or producers/consumers.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Composite Metadata Extension](https://github.com/rsocket/rsocket/blob/master/Extensions/CompositeMetadata.md)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketStrategies API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.html)
- [Spring Framework — Jackson2JsonDecoder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/codec/json/Jackson2JsonDecoder.html)
- [Jackson — Deserialization Features](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
- [JSON Schema](https://json-schema.org/learn/getting-started-step-by-step)
- [Protocol Buffers — Updating a Message Type](https://protobuf.dev/programming-guides/proto3/#updating)
- [MDN — JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse)
- [MDN — Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)
