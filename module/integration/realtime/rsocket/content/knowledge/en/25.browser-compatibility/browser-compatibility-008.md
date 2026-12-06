# Cross-Language Compatibility Testing Using Payload and Metadata Contracts

An RSocket system may consist of Java services built with Spring Boot, browser applications written in JavaScript, and other services implemented in their own languages. Peers do not need to share classes, frameworks, or runtimes, but they must agree on the exact data format on the wire. If Java sends a 64-bit integer field that JavaScript rounds, or the server expects JSON tenant metadata while the browser sends a plain string under another MIME type, the connection can still open while interactions fail or data is misinterpreted.

The solution is to design a **wire contract** for payloads and metadata, and then test that contract from each language. The contract must specify MIME types, field structures, data types, null rules, timestamps, decimals, enums, versioning, and behavior for unknown data. This lesson uses Java/Spring and browser JavaScript communicating over RSocket WebSocket as an example, and the approach applies equally to peers in any other language.

After this lesson, you will be able to:

- Distinguish a wire contract from language-specific DTOs or classes.
- Design JSON payloads and Composite Metadata readable across multiple runtimes.
- Align MIME types, schemas, numeric types, timestamps, nulls, and enums.
- Configure Spring RSocket to encode/decode according to the contract.
- Serialize and parse the same fixtures in Java and JavaScript.
- Test compatibility in both client-server directions.
- Test old/new versions, missing metadata, wrong MIME types, and invalid payloads.
- Run tests over real WebSockets in a browser and protect endpoints with WSS, origin validation, and authentication.

## 1. Cross-Language Compatibility Is Compatibility on the Wire

Java and JavaScript can represent the same message using different types:

| Business concept | Java | JavaScript | Wire JSON |
|---|---|---|---|
| Product SKU | `String` | `string` | JSON string |
| Quantity | `int` | `number` | JSON integer within defined bounds |
| Large identifier | `long`/`Long` | `string` or internal `BigInt` | JSON string |
| Monetary amount | `BigDecimal` | decimal library or `string` | JSON string per decimal rules |
| Timestamp | `Instant` | `Date` | ISO 8601 UTC string |
| Yes/no | `boolean` | `boolean` | JSON boolean |
| Optional field | nullable/reference | `undefined` or `null` | Absent field / null rules |

Java classes and JavaScript objects are not transmitted directly over the network. Encoders convert objects into bytes; the receiving peer's decoder interprets bytes according to the MIME type and schema. Therefore, the contract must define the bytes and semantics exchanged by both sides.

~~~mermaid
flowchart LR
    subgraph JAVA[Java / Spring]
        A[Java DTO] --> B[Jackson Encoder]
        B --> C[UTF-8 JSON bytes]
    end
    C --> D[RSocket over WebSocket]
    D --> E[UTF-8 JSON bytes]
    subgraph BROWSER[Browser / JavaScript]
        E --> F[TextDecoder and JSON.parse]
        F --> G[JavaScript object]
    end
~~~

A test where Java serializes and then Java deserializes does not prove JavaScript can read that data. Likewise, `JSON.stringify` followed by `JSON.parse` in JavaScript does not prove Spring can decode it into a DTO. Cross-language testing is required.

## 2. Choosing the Right Transport for the Browser

Browsers cannot open arbitrary raw TCP sockets. RSocket clients running in a browser typically use WebSocket; Java backend services can use TCP or WebSocket depending on the architecture.

~~~mermaid
flowchart TD
    A[Browser JavaScript] -->|RSocket over WSS| B[WebSocket endpoint / Gateway]
    B --> C[Spring RSocket server]
    D[Java service] -->|RSocket over TCP or WebSocket| C
    C --> E[Business services]
~~~

Key points to remember:

- Browsers use WebSocket or WebSocket Secure (WSS) to carry RSocket frames.
- Java services can use the TCP transport where the backend network permits.
- If the browser goes through a reverse proxy or gateway, the proxy must support WebSocket upgrades and sufficiently long timeouts for realtime connections.
- CORS and WebSocket Origin validation are separate mechanisms. Configuring CORS for HTTP APIs does not automatically replace Origin checks during the WebSocket handshake.
- Use WSS in real environments to encrypt traffic in transit.
- Test in a real browser because WebSocket behavior, cookies, origins, and tab lifecycles differ from Node.js.

RSocket interactions keep the same semantics across supported transports. Transport differences do not alter the payload schema or MIME types agreed upon by peers.

## 3. Define the Payload Contract Before Writing DTOs

Consider a route `inventory.check` receiving stock-check requests. The JSON contract might look like:

~~~json
{
  "contractVersion": 1,
  "requestId": "req-2026-000042",
  "sku": "SKU-42",
  "quantity": 3,
  "requestedAt": "2026-11-22T10:15:30.000Z"
}
~~~

Response:

~~~json
{
  "contractVersion": 1,
  "requestId": "req-2026-000042",
  "sku": "SKU-42",
  "available": true,
  "availableQuantity": 18,
  "checkedAt": "2026-11-22T10:15:30.125Z"
}
~~~

The contract must define the meaning of every field:

| Field | Wire type | Required | Rule |
|---|---|---|---|
| `contractVersion` | integer | Yes | Payload schema version |
| `requestId` | string | Yes | Stable ID for tracing and deduplication if needed |
| `sku` | string | Yes | Non-empty, published casing rules |
| `quantity` | integer | Yes | Positive integer within bounded range |
| `requestedAt` | string | Yes | ISO 8601 UTC with `Z` suffix |
| `available` | boolean | Yes | Inventory availability status |
| `availableQuantity` | integer | Yes | Non-negative |

JSON field names are case-sensitive. `sku` and `SKU` are different keys. Do not rely on a serializer's automatic case conversion when the contract specifies exact field names.

Manage schemas independently of DTOs. You can use JSON Schema, AsyncAPI, or equivalent contract documentation as the source of truth. Regardless of tooling, store representative payload and metadata fixtures so all languages use them in tests.

## 4. Aligning Data Type Rules Between the JVM and JavaScript

Data type mismatches are among the most common reasons two languages succeed in deserializing yet misinterpret values.

### Large integers

Java `long` can represent integers larger than JavaScript `Number`'s safe range. JavaScript `Number` only represents integers accurately up to 2^53 - 1.

If an ID or sequence can exceed this range, transmit it as a JSON string:

~~~json
{
  "eventId": "9223372036854775806",
  "sequence": "9223372036854775806"
}
~~~

Java can parse the string into `long` or `BigInteger` after validation. JavaScript can use `BigInt` internally, though `JSON.stringify` does not serialize `BigInt` directly; convert it to a string before sending.

For small, clearly bounded quantities, JSON numbers are a good fit. Publish valid bounds rather than letting each language guess.

### Decimals and currency

Java `BigDecimal` preserves decimal precision; JavaScript `Number` uses binary floating point. Avoid transmitting monetary amounts as JSON numbers when exact precision is required.

You can use decimal strings:

~~~json
{
  "currency": "VND",
  "amount": "125000.50"
}
~~~

The contract must specify scale, decimal separator, rounding rules, and currency. Never use thousands separators in wire values. Java parses with `BigDecimal`; JavaScript uses a decimal library or keeps it as a string until calculation.

Another option is integer minor units, such as `amountMinor: 12500050`, provided the number of decimal places per currency is agreed upon. Do not assume every currency has two decimal places.

### Timestamps and timezones

Use ISO 8601/RFC 3339 strings with an explicit timezone, preferably UTC:

~~~json
{
  "createdAt": "2026-11-22T10:15:30.125Z"
}
~~~

Java can use `Instant`. JavaScript can parse with `Date`. The contract should specify millisecond vs. nanosecond precision; JavaScript `Date` only retains millisecond precision. If nanoseconds must be preserved, pass the timestamp as a defined string format or split epoch seconds and nanos into two fields.

Avoid sending local datetimes without an offset if events must be interpreted identically across timezones.

### Nulls, absent fields, and defaults

JSON distinguishes an omitted field from a field whose value is `null`. Nullable Java DTOs and JavaScript `undefined`/`null` can behave differently.

For example:

~~~json
{
  "displayName": null
}
~~~

Differs from:

~~~json
{}
~~~

Specify for each field:

- Required and non-null.
- Optional, may be omitted.
- Nullable to indicate clearing or unknown.
- Has a default when absent.
- `null` value rejected.

Especially for PATCH or partial updates, `null` may mean clearing a value while an omitted field means leaving it unchanged. Do not conflate the two cases if business logic distinguishes them.

## 5. Enums and New Fields

Suppose the server has states:

~~~java
public enum ReservationStatus {
    HELD,
    RELEASED,
    EXPIRED
}
~~~

A JavaScript client might only know `HELD` and `RELEASED`. If the server adds `EXPIRED`, old clients need deterministic behavior.

Design options:

- Allow clients to retain unknown enum values and display a generic status.
- Use strings instead of closed enums in browser DTOs.
- Provide an `UNKNOWN` value in the client domain layer.
- Version the contract if a new enum value changes mandatory logic.

An older client should not throw a parse error simply because the server added a new enum value if that change is meant to be backward-compatible. Conversely, if clients must handle every specific state, define the policy for unknown values.

For new fields, prefer optional fields with explicit defaults. When renaming or changing field types, provide a transition window or a new contract version.

## 6. Data MIME Type and Metadata MIME Type

RSocket SETUP declares MIME types for data and metadata at the connection level. When using Composite Metadata, each metadata entry has its own MIME type.

Example:

| Element | MIME type | Purpose |
|---|---|---|
| Data payload | `application/json` | Request/response DTO |
| Metadata section | `message/x.rsocket.composite-metadata.v0` | Wraps multiple metadata entries |
| Routing entry | `message/x.rsocket.routing.v0` | Selects the route |
| Tenant entry | `application/vnd.acme.tenant-v1+json` | Tenant context |
| Correlation entry | `application/vnd.acme.correlation-v1+json` | Request tracing |
| Auth entry | MIME type per security extension/contract | Authentication credentials |

Do not confuse the MIME type of the entire metadata section with the MIME type of an individual entry. If the client declares Composite Metadata in SETUP but sends a custom entry for which the server has not registered an extractor/decoder, Spring will not populate that value into handler headers.

For JSON data, both sides must agree on UTF-8, JSON structure, and schema rules. The `application/json` MIME type alone does not describe field types or business versions.

## 7. Designing Language-Neutral Metadata

Example tenant metadata:

~~~json
{
  "tenantId": "tenant-17"
}
~~~

Correlation metadata:

~~~json
{
  "correlationId": "corr-91"
}
~~~

Define versioned vendor MIME types:

~~~text
application/vnd.acme.tenant-v1+json
application/vnd.acme.correlation-v1+json
~~~

Each entry needs its own contract:

| Entry | Field | Rule |
|---|---|---|
| Tenant | `tenantId` | Non-empty string; must not be treated as proof of authentication |
| Correlation | `correlationId` | String used to link logs/traces; never used for access permissions |
| Locale | `languageTag` | BCP 47, e.g., `vi-VN` |
| Trace | `trace context` | Per chosen tracing standard; validate before use |

Do not lump all metadata into one combined JSON entry if parts have different lifecycles or ownership. Separate entries allow clearer versioning and access control.

Routing metadata should use the standard RSocket routing extension and the client's route API. Do not manually pass a JSON `route` field when the server expects a standard routing entry.

## 8. Configuring the Spring Responder

The Java Spring side needs encoders/decoders for JSON data and custom JSON metadata. `MetadataExtractor` registers each MIME type and places the decoded object into message headers.

~~~java
@Configuration
public class RSocketContractConfiguration {

    static final MimeType TENANT_MIME =
        MimeType.valueOf(
            "application/vnd.acme.tenant-v1+json"
        );

    static final MimeType CORRELATION_MIME =
        MimeType.valueOf(
            "application/vnd.acme.correlation-v1+json"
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
                registry.metadataToExtract(
                    CORRELATION_MIME,
                    CorrelationContext.class,
                    "correlation"
                );
            })
            .build();
    }
}
~~~

Handler:

~~~java
@Controller
public class InventoryController {

    @MessageMapping("inventory.check")
    public Mono<InventoryResult> check(
            InventoryCheckRequest request,
            @Header("tenant") TenantContext tenant,
            @Header("correlation") CorrelationContext correlation) {

        return inventoryService.check(
            tenant.tenantId(),
            request.sku(),
            request.quantity(),
            correlation.correlationId()
        );
    }
}
~~~

Names in `@Header` must match the names registered in `metadataToExtract`. Client and server do not need to share `TenantContext` or `CorrelationContext` classes; the browser only needs to send JSON bytes with the right MIME type and schema.

If the server uses Java Time or special numeric types, configure the corresponding Jackson modules and serialization policies. Inspect the application's Jackson configuration instead of assuming every `ObjectMapper` behaves identically.

## 9. Configuring the Java Requester

A Java client can use `RSocketRequester` with the exact same contract:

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

Sending a request with custom metadata:

~~~java
Mono<InventoryResult> check(
        InventoryCheckRequest request,
        TenantContext tenant,
        CorrelationContext correlation) {

    return requester
        .route("inventory.check")
        .metadata(
            tenant,
            RSocketContractConfiguration.TENANT_MIME
        )
        .metadata(
            correlation,
            RSocketContractConfiguration.CORRELATION_MIME
        )
        .data(request)
        .retrieveMono(InventoryResult.class);
}
~~~

This configuration is a Java-to-Java backend example. The browser will use the WebSocket transport while still sending the exact same JSON data and Composite Metadata entries. A different transport does not imply a different schema.

## 10. Serializing Payloads in JavaScript According to the Contract

In the browser, `JSON.stringify` produces a JSON string. `TextEncoder` converts the string into UTF-8 bytes; on receive, `TextDecoder` and `JSON.parse` reconstruct the object.

~~~javascript
function encodeJson(value) {
  const json = JSON.stringify(value);
  return new TextEncoder().encode(json);
}

function decodeJson(bytes) {
  const json = new TextDecoder("utf-8", { fatal: true })
    .decode(bytes);

  return JSON.parse(json);
}

const request = {
  contractVersion: 1,
  requestId: "req-2026-000042",
  sku: "SKU-42",
  quantity: 3,
  requestedAt: "2026-11-22T10:15:30.000Z"
};

const payloadBytes = encodeJson(request);
~~~

The snippet above illustrates the serialization/deserialization layer of the contract. The APIs for constructing the RSocket client, encoding Composite Metadata, and sending interactions depend on the pinned version of the RSocket JavaScript library. Do not copy API examples from another version without verifying package versions and transport adapters.

When integrating the browser library:

- Configure data MIME type as `application/json`.
- Configure metadata MIME type as Composite Metadata.
- Encode routes using standard routing metadata.
- Encode custom metadata entries with the right MIME type and UTF-8 JSON.
- Decode responses using UTF-8 and a JSON parser.
- Handle `onError`, timeouts, close, and reconnect according to the tab lifecycle.
- Verify that the browser bundle uses the serializers/encoders required by the library version.

Never manually assemble Composite Metadata bytes by concatenating JSON strings. Composite Metadata is a binary format with MIME type and length headers; use the corresponding RSocket library encoder.

## 11. Creating Shared Fixtures for Multiple Languages

A fixture is canonical sample data that every implementation must read and produce equivalently. Fixtures can live in a contract repository or shared schema package without requiring shared Java/TypeScript classes.

Example request fixture:

~~~json
{
  "contractVersion": 1,
  "requestId": "req-2026-000042",
  "sku": "SKU-42",
  "quantity": 3,
  "requestedAt": "2026-11-22T10:15:30.000Z"
}
~~~

Response fixture:

~~~json
{
  "contractVersion": 1,
  "requestId": "req-2026-000042",
  "sku": "SKU-42",
  "available": true,
  "availableQuantity": 18,
  "checkedAt": "2026-11-22T10:15:30.125Z"
}
~~~

Tenant metadata fixture:

~~~json
{
  "tenantId": "tenant-17"
}
~~~

Correlation metadata fixture:

~~~json
{
  "correlationId": "corr-91"
}
~~~

Each fixture should document its MIME type, route, direction (send/receive), and schema version. For Composite Metadata, test both each entry's content and its entry MIME type. A valid JSON fixture attached with the wrong MIME type is still an incompatible request.

Do not compare JSON strings byte-for-byte if key ordering is not part of the contract. Parse the JSON and compare structure and values instead. If cryptographic signatures or payload hashes are required, define canonical JSON or sign over a normalized representation.

## 12. Testing Java Encoding and Decoding of Fixtures

You can use Jackson `ObjectMapper` to test Java DTOs against fixtures. Ensure the `ObjectMapper` configuration matches runtime settings, including time modules, naming strategies, and unknown-field rules.

~~~java
class InventoryContractTest {

    private final ObjectMapper mapper =
        new ObjectMapper()
            .registerModule(new JavaTimeModule());

    @Test
    void readsCanonicalRequestFixture() throws Exception {
        String json = """
            {
              "contractVersion": 1,
              "requestId": "req-2026-000042",
              "sku": "SKU-42",
              "quantity": 3,
              "requestedAt": "2026-11-22T10:15:30.000Z"
            }
            """;

        InventoryCheckRequest request =
            mapper.readValue(json, InventoryCheckRequest.class);

        assertThat(request.contractVersion()).isEqualTo(1);
        assertThat(request.requestId())
            .isEqualTo("req-2026-000042");
        assertThat(request.quantity()).isEqualTo(3);
    }
}
~~~

Testing the encoding direction:

~~~java
@Test
void writesFieldsRequiredByContract() throws Exception {
    InventoryCheckRequest request = sampleRequest();

    JsonNode json = mapper.readTree(
        mapper.writeValueAsBytes(request)
    );

    assertThat(json.path("sku").asText()).isEqualTo("SKU-42");
    assertThat(json.path("quantity").asInt()).isEqualTo(3);
    assertThat(json.path("contractVersion").asInt()).isEqualTo(1);
}
~~~

Assert structure rather than field ordering. If a required field is missing, the test must fail. If an optional field is absent, the test should confirm default behavior matches the contract.

## 13. Testing JavaScript with the Same Fixtures

JavaScript reads fixtures with `JSON.parse` and validates fields against the schema:

~~~javascript
function validateInventoryRequest(value) {
  if (value.contractVersion !== 1) {
    throw new Error("Unsupported contractVersion");
  }

  if (typeof value.requestId !== "string" || value.requestId.length === 0) {
    throw new Error("requestId must be a non-empty string");
  }

  if (typeof value.sku !== "string" || value.sku.length === 0) {
    throw new Error("sku must be a non-empty string");
  }

  if (!Number.isSafeInteger(value.quantity) || value.quantity <= 0) {
    throw new Error("quantity must be a positive safe integer");
  }

  if (typeof value.requestedAt !== "string" ||
      Number.isNaN(Date.parse(value.requestedAt))) {
    throw new Error("requestedAt must be a valid timestamp");
  }

  return value;
}
~~~

Do not check only `typeof number` for `quantity`. JavaScript can receive a large number that it cannot represent accurately. `Number.isSafeInteger` checks both integer type and safe range.

JavaScript tests must use the exact same fixtures as Java tests. If the browser app uses a schema validator such as Ajv, run the same JSON Schema in Node tests and in the browser bundle to avoid divergent validation definitions. Sharing a schema does not mean sharing DTO implementations.

## 14. Bidirectional Cross-Language Testing

Build a test matrix:

| Producer | Consumer | What to verify |
|---|---|---|
| Java | Java | Backend baseline |
| JavaScript | Java | Browser payload decoded by Spring |
| Java | JavaScript | Server response parsed by browser |
| JavaScript | JavaScript | Browser client baseline |
| Java metadata | Spring metadata extractor | MIME type and headers match |
| Browser metadata | Spring metadata extractor | Composite entries and metadata DTOs are compatible |
| Spring metadata | Browser decoder | Custom entries are parsed accurately |
| Browser metadata | Browser decoder | Fixtures and encoders are consistent |

Contract tests should verify:

1. Identical field names and casing.
2. Identical data types and value bounds.
3. Identical null/absent/default rules.
4. Identical timestamp and decimal formats.
5. Identical MIME types at connection and entry levels.
6. Route metadata decodes to the expected route.
7. Custom metadata maps to the expected headers.
8. Unknown fields/enums follow the published policy.
9. Invalid payloads are rejected cleanly.

A JavaScript test where `JSON.parse` succeeds does not prove WebSocket/RSocket metadata is encoded properly. Integration tests running through a real RSocket client and Spring responder are required.

## 15. End-to-End Testing over RSocket WebSocket

Realistic browser tests should run against a server exposing a WebSocket endpoint. You can use Playwright or browser testing tools to open a test page, instantiate the RSocket client with the pinned library versions, and execute a request-response.

Sample scenario:

~~~text
1. Browser opens WSS endpoint.
2. Client sends SETUP with data MIME type application/json.
3. Client sends metadata MIME type Composite Metadata.
4. Client calls route inventory.check.
5. Data contains InventoryCheckRequest fixture.
6. Metadata contains tenant-v1 and correlation-v1.
7. Spring decodes data and custom metadata.
8. Handler validates tenant and processes inventory check.
9. Spring encodes InventoryResult.
10. Browser decodes response and validates schema.
~~~

Test additional scenarios:

- WebSocket endpoint returns an error or fails to upgrade.
- Origin is disallowed.
- Token is expired or authentication metadata is missing.
- Data MIME type is unsupported.
- Custom metadata is missing or violates schema.
- Browser closes the tab mid-request.
- Network disconnects and reconnects.
- Server sends a new enum unknown to the browser.
- Response contains large integers or decimals.
- Request times out after the server already committed.

Run tests in a real browser or browser automation. Node tests only exercise Node's WebSocket implementation and do not fully test browser cookies, origins, tab lifecycles, or security policies.

## 16. Testing Backward and Forward Version Compatibility

During rolling upgrades, clients and servers may run different versions simultaneously. The contract should define which changes are compatible.

| Change | Typical compatibility | Rule |
|---|---|---|
| Add optional field | Potentially compatible | Old clients ignore unknown fields |
| Add required field | Incompatible if old clients omit it | Provide a default or new version |
| Rename field | Incompatible | Maintain alias or transition period |
| Change number to string | Incompatible | New field or new version |
| Add enum value | Conditional | Old clients need unknown handling |
| Remove field | Can break old consumers | Deprecate before removing |
| Change metadata MIME type | Requires both sides' support | Register old and new versions concurrently |

A safe rollout strategy:

1. Server expands its decoder to accept both v1 and v2.
2. New clients begin sending v2.
3. Monitor how many clients still send v1.
4. Stop emitting v1 once old clients are gone.
5. Remove the v1 decoder in a later release.

For JSON data, you can keep `application/json` and use `contractVersion` or route versioning. For custom metadata, versioned vendor MIME types clearly distinguish schemas.

Never change the meaning of a field while keeping the same version. That is more dangerous than a decode failure because data is accepted yet interpreted wrongly.

## 17. Testing Errors and Edge-Case Data

The fixture suite should include both valid and invalid inputs:

| Case | Example | Expected outcome |
|---|---|---|
| Missing required field | No `sku` | Validation error |
| Wrong type | `quantity` is string `"3"` | Reject or coerce per explicit policy |
| Integer exceeding JS safe range | `quantity` beyond 2^53 - 1 | Reject or use string |
| Monetary decimal | `"125000.50"` | Preserve exact precision |
| Timestamp missing timezone | `"2026-11-22T10:15:30"` | Reject if contract requires UTC |
| Null field | `displayName: null` | Handle per null semantics |
| Unknown enum | `status: "PAUSED"` | Unknown/default behavior |
| Wrong MIME type | `tenant-v2` sent to decoder supporting only `v1` | Reject or defined fallback |
| Missing metadata | No tenant entry | Reject request if required |
| Unicode | Vietnamese diacritics | Accurate UTF-8 round-trip |
| Oversized payload | JSON exceeds limit | Reject before excessive resource consumption |

For Unicode, test Vietnamese diacritics, characters outside the BMP, and strings with different Unicode normalization forms when identifiers are compared. UTF-8 JSON can represent Unicode, while string normalization rules are a business contract decision.

## 18. Security for Metadata and Browser Endpoints

Browser clients have constraints that differ from native clients. The browser WebSocket API does not let applications set arbitrary HTTP headers during the handshake. Therefore, do not design authentication that relies on a custom header the browser cannot send.

Options to align with the server:

- Secure cookies matching domain, `SameSite`, and CSRF policies.
- Short-lived tokens sent via the agreed authentication metadata/setup mechanism.
- Issuing credentials over HTTPS before opening WSS.
- Validating Origin at the WebSocket endpoint.
- Using TLS and bounding token lifetimes.
- Never placing access tokens or secrets in query strings because URLs can appear in logs.
- Never treating `tenantId` or `userId` in metadata as authenticated identity.

`MetadataExtractor` only decodes bytes into objects; it does not authenticate tokens or grant permissions. After authentication, the server must cross-check tenant metadata against the authenticated principal and enforce authorization per route/resource.

Never log full metadata or payloads if they contain tokens, personal data, or sensitive information. You can log MIME types, routes, sanitized correlation IDs, and authorization outcomes.

## 19. Observing Compatibility Errors

Classify metrics and logs to pinpoint which layer failed:

| Layer | Useful metric/log |
|---|---|
| Transport | WebSocket handshake failure, close code, reconnect count |
| SETUP | Data/metadata MIME type, setup rejection |
| Routing | Route not found, invalid route |
| Data codec | Decode/encode failure by DTO and MIME type |
| Metadata codec | Unsupported entry MIME type, extraction failure |
| Schema | Validation failure by `contractVersion` |
| Business | Error code, correlation ID |
| Versioning | Count of clients/peers per contract version |

Never write token contents, sensitive payloads, or personal data into metric labels. Use MIME type names and versions as controlled dimensions; avoid placing unique `requestId` values in metric labels to prevent high cardinality.

## 20. Workflow for Building a Contract Test Suite

When adding a client or service in a new language, follow this sequence:

1. Choose the RSocket route and interaction.
2. Publish the data MIME type and metadata MIME type.
3. Document the payload schema and custom metadata schemas.
4. Define rules for numbers, decimals, timestamps, nulls, enums, and Unicode.
5. Create request, response, and metadata fixtures.
6. Write encode/decode tests within each language.
7. Run cross-tests: Java generates fixtures for JavaScript and vice versa.
8. Run integration tests over real transports, especially WSS for browsers.
9. Test old/new versions and edge-case data.
10. Test authentication, Origin, and required metadata.
11. Monitor codec/schema errors after deployment.
12. Remove old schemas only after no peers remain on them.

Payload and metadata contracts are the foundation for reliable communication across languages. When fixtures, MIME types, schemas, and compatibility rules are tested from both sides, the system can evolve runtimes or languages without altering wire semantics.

## Takeaways

- Cross-language compatibility means wire-format compatibility, not sharing DTOs.
- Browser RSocket typically uses WebSocket/WSS; browsers cannot open arbitrary raw TCP sockets.
- Data MIME type and metadata MIME type are declared at SETUP; Composite Metadata has a separate MIME type per entry.
- JavaScript `Number` cannot accurately represent every Java `long`; pass large IDs as strings.
- Currency requires exact decimal rules; timestamps require explicit timezone and precision.
- Absent fields, `null`, and defaults can carry distinct meanings.
- New enum values and fields need unknown-handling behavior to support rolling upgrades.
- Metadata must have schemas, MIME types, and versions; tenant metadata is not proof of authentication.
- Contract tests must run bidirectionally Java ↔ JavaScript and over real RSocket transports.
- Browser tests must verify WSS, Origin, cookies/tokens, and tab lifecycles.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Composite Metadata Extension](https://github.com/rsocket/rsocket/blob/master/Extensions/CompositeMetadata.md)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketStrategies API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.html)
- [RSocket JavaScript](https://github.com/rsocket/rsocket-js)
- [MDN — WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
- [MDN — Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)
- [JSON Schema](https://json-schema.org/learn/getting-started-step-by-step)
