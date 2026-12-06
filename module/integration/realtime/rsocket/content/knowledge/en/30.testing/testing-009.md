# Testing Metadata, Codecs, Malformed Data, and Contract Compatibility

RSocket transmits payloads alongside metadata across interactions such as request-response, fire-and-forget, request-stream, and request-channel. A handler may work properly with a simple DTO yet still fail when a client sends a different MIME type, omits a metadata entry, sends malformed JSON, or evolves a schema between two service versions. Therefore, RSocket testing must cover data contents, metadata, codecs, and the contract between producer and consumer.

Metadata determines routing and carries request context; codecs govern how bytes convert to objects; validation determines whether decoded data satisfies business rules; contract tests verify that both sides still understand the same structure across releases. These layers are related yet do not substitute for one another: successful JSON decoding does not mean the data is valid, and successfully decoding metadata does not mean the sender is authorized to use that value.

This lesson guides you through building tests for routing metadata and custom metadata, JSON/CBOR codecs, malformed or incomplete payloads, incompatible MIME types, and contract-compatibility testing strategies when clients and servers deploy independently.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish data payloads, routing metadata, and custom metadata.
- Test metadata MIME types, composite metadata, and route variables.
- Verify custom metadata is decoded into server handler headers.
- Test JSON/CBOR codecs at the serialization level and over the transport.
- Distinguish decode errors from business validation errors.
- Test malformed payloads, missing fields, wrong types, and unsupported MIME types.
- Verify errors propagate back on the right interaction without leaking sensitive data.
- Design schema evolution and compatibility matrices for differing client/server versions.
- Use StepVerifier and integration tests to verify real contracts.

## 1. Layers to Test

An RSocket message can be viewed across four layers:

| Layer | Contents | Testing Question |
|---|---|---|
| Transport/protocol | TCP or WebSocket, frames, and interactions | Are the connection and interaction established properly? |
| Metadata | Route, MIME types, authentication, or custom context | Does the server receive the right metadata and route? |
| Data codec | JSON, CBOR, or other byte representation | Do both sides encode/decode the same contract? |
| Application contract | DTOs, required fields, and business rules | Is decoded data valid and compatible? |

Do not write only service unit tests and conclude the RSocket contract is sound. Unit tests do not exercise metadata framing, MIME type negotiation, or the codecs used at both ends of the transport.

A practical test pyramid:

1. Unit tests for mappers, validators, and business rules.
2. Codec tests for DTO encoding/decoding.
3. Metadata tests for routes, MIME types, and extractors.
4. RSocket integration tests over TCP or WebSocket.
5. Contract compatibility tests across producer/consumer versions.

~~~mermaid
flowchart TD
    A["Business rules / validation"] --> B["Codec tests: JSON / CBOR"]
    B --> C["Metadata tests: route / custom MIME"]
    C --> D["RSocket integration: real transport"]
    D --> E["Cross-version contract tests"]
~~~

## 2. Testing Routing Metadata

Spring RSocket uses routing metadata to map requests to `@MessageMapping`. A route is a metadata entry with a standard MIME type:

~~~text
message/x.rsocket.routing.v0
~~~

When a client calls:

~~~java
requester.route("devices.lookup")
        .data(new DeviceQuery("sensor-17"))
        .retrieveMono(DeviceView.class);
~~~

The Spring requester builds routing metadata for the `devices.lookup` route. Tests must verify that the expected route is invoked, invalid routes do not accidentally dispatch to another handler, and route variables are decoded accurately.

### 2.1. Testing Routes and Route Variables

Example handler:

~~~java
@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("tenants.{tenantId}.devices.lookup")
    public Mono<DeviceView> lookup(
            @DestinationVariable("tenantId") String tenantId,
            @Payload DeviceQuery query) {

        return deviceService.find(tenantId, query.deviceId());
    }
}
~~~

Client:

~~~java
Mono<DeviceView> response = requester
        .route("tenants.{tenantId}.devices.lookup", "tenant-42")
        .data(new DeviceQuery("sensor-17"))
        .retrieveMono(DeviceView.class);
~~~

Tests should verify:

- `tenantId` receives the exact value passed into the route.
- The matching handler is called once.
- Unmatched routes return a routing error per contract.
- Invalid route values do not cause dispatch to another route.
- Route variables are never treated as proof of authorization; tenant access permissions must still be checked separately.

### 2.2. Routes Are Not Business Payloads

Do not stuff whole commands into route strings. The route describes the interaction kind or dispatch target; the data payload carries business content. Keeping that boundary preserves contract stability and avoids dynamic routes with unbounded variants.

## 3. Testing Custom Metadata

Applications can carry custom metadata such as tenant context, client capabilities, or correlation data. Use a dedicated, stable, versioned MIME type:

~~~java
static final MimeType TENANT_MIME_TYPE =
        MimeType.valueOf("message/vnd.acme.tenant.v1");
~~~

When combining routing metadata with custom metadata, the metadata section typically uses composite metadata:

~~~text
message/x.rsocket.composite-metadata.v0
~~~

Composite metadata holds multiple entries, each with its own MIME type. This is the right format when a request carries a route alongside one or more custom metadata entries.

### 3.1. Configuring the Extractor on the Server

`RSocketStrategies` can register how custom metadata is decoded into headers:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
        .metadataExtractorRegistry(registry ->
                registry.metadataToExtract(
                        TENANT_MIME_TYPE,
                        String.class,
                        "tenantId"))
        .build();
~~~

The handler receives the extracted value:

~~~java
@MessageMapping("devices.lookup")
public Mono<DeviceView> lookup(
        @Header("tenantId") String tenantId,
        @Payload DeviceQuery query) {

    return deviceService.find(tenantId, query.deviceId());
}
~~~

The header name `tenantId` must match the name registered in the metadata extractor. Both the MIME type and Java type must also match the client-side encoder.

### 3.2. Sending Custom Metadata from the Client

~~~java
Mono<DeviceView> response = requester
        .route("devices.lookup")
        .metadata("tenant-42", TENANT_MIME_TYPE)
        .data(new DeviceQuery("sensor-17"))
        .retrieveMono(DeviceView.class);
~~~

Client and server must use compatible metadata MIME types. If the client sends metadata with a custom MIME type for which the server registered no extractor, the value may not appear as a header in the handler. Tests must verify the intended behavior when entries are missing or unsupported.

### 3.3. Metadata Test Matrix

| Case | Expected Outcome |
|---|---|
| Standard route and valid custom metadata | Handler receives the expected route, header, and payload |
| Missing metadata entry | Handler rejects if the entry is required |
| Wrong custom MIME type | Not decoded into the expected header |
| Metadata encoded as bytes instead of String | Decoder/Extractor handles per contract or signals an error |
| Multiple entries in composite metadata | Each entry is decoded by its respective MIME type |
| Entry unknown to the application | Ignored or rejected according to published policy |
| Malformed route variable | Request is rejected or fails validation |
| Syntactically valid tenant that is unauthorized | Authorization rejects the request |

Do not assume unknown metadata must always fail the connection. Applications should define a clear policy: ignore non-critical extension entries for compatibility, or reject required/unsafe entries. Tests must lock down that policy.

## 4. Testing Data Codecs

The data MIME type specifies how the payload's data section is interpreted on the connection. Spring RSocket uses codecs from `RSocketStrategies` to convert DTOs into JSON, CBOR, or other representations.

Common JSON MIME type:

~~~text
application/json
~~~

CBOR MIME type:

~~~text
application/cbor
~~~

Both sides must agree on the data MIME type and have compatible encoders/decoders. If the server registers only JSON while the client sends CBOR, requests can fail before reaching the handler.

### 4.1. Configuring the JSON Codec

Example configuring strategies with Jackson JSON:

~~~java
RSocketStrategies jsonStrategies =
        RSocketStrategies.builder()
                .encoders(encoders ->
                        encoders.add(new JacksonJsonEncoder()))
                .decoders(decoders ->
                        decoders.add(new JacksonJsonDecoder()))
                .build();
~~~

This example uses Spring Framework 7 with Jackson 3. With Spring Framework 6 / Jackson 2, use `Jackson2JsonEncoder` and `Jackson2JsonDecoder` instead. Starting in Spring Framework 7, Jackson 2 codecs are deprecated in favor of Jackson 3 codecs; do not mix a Jackson 2 encoder with a Jackson 3 decoder in the same contract.

Use matching strategies on both the requester and the RSocket server in integration tests to guarantee both sides agree:

~~~java
RSocketRequester requester = RSocketRequester.builder()
        .rsocketStrategies(jsonStrategies)
        .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
        .tcp("localhost", serverPort);
~~~

This builder snippet illustrates the client side; the server must also configure `RSocketMessageHandler` or a matching Spring Boot `RSocketStrategies` bean. In real applications, Spring Boot auto-configuration can share codec strategies between the messaging handler and requester builder.

### 4.2. Configuring the CBOR Codec

With Spring Framework 7, you can register Jackson CBOR codecs:

~~~java
RSocketStrategies cborStrategies =
        RSocketStrategies.builder()
                .encoders(encoders ->
                        encoders.add(new JacksonCborEncoder()))
                .decoders(decoders ->
                        decoders.add(new JacksonCborDecoder()))
                .build();

RSocketRequester cborRequester = RSocketRequester.builder()
        .rsocketStrategies(cborStrategies)
        .dataMimeType(MimeTypeUtils.APPLICATION_CBOR)
        .tcp("localhost", serverPort);
~~~

With Spring Framework 6 / Jackson 2, the corresponding classes are `Jackson2CborEncoder` and `Jackson2CborDecoder`. Both client and server must register codecs for the chosen MIME type; changing `dataMimeType` alone does not install a decoder on the peer.

### 4.3. Testing DTO Round-Trips

Sample DTOs:

~~~java
public record DeviceQuery(
        String deviceId,
        Instant observedAfter) {
}

public record DeviceView(
        String deviceId,
        String state,
        Instant updatedAt) {
}
~~~

Testing request-response:

~~~java
StepVerifier.create(
        requester.route("devices.lookup")
                .data(new DeviceQuery(
                        "sensor-17",
                        Instant.parse("2026-01-01T00:00:00Z")))
                .retrieveMono(DeviceView.class))
        .assertNext(view -> {
            assertThat(view.deviceId()).isEqualTo("sensor-17");
            assertThat(view.state()).isEqualTo("ONLINE");
            assertThat(view.updatedAt()).isNotNull();
        })
        .verifyComplete();
~~~

This test exercises client encoding, transport, server decoding, handler execution, response encoding, and client decoding. Calling `ObjectMapper.writeValueAsBytes` and reading it back only checks Jackson mapping; it does not verify that RSocket uses the right MIME type and codecs.

### 4.4. JSON and CBOR Must Have Equivalent Contracts

If a service supports both JSON and CBOR, the same DTO must yield equivalent business semantics:

| Aspect | JSON | CBOR |
|---|---|---|
| Device ID | String | Text string |
| Timestamp | ISO-8601 or unified Jackson setting | Representation per chosen CBOR codec |
| Nullability | Per DTO contract | Per DTO contract |
| Unknown fields | Per decoder policy | Per decoder policy |
| Enum | Configured name or representation | Configured representation |

Never assume two codecs share identical default representations. Especially for timestamps, decimals, enums, and binary fields, specify the representation explicitly and test both formats.

## 5. Unit Testing Codecs

Codec unit tests are useful for catching Jackson configuration drift before running transport tests. Example:

~~~java
@Test
void serializesDeviceQueryWithStableFieldNames()
        throws Exception {

    JsonMapper mapper = JsonMapper.builder()
            .findAndAddModules()
            .build();

    DeviceQuery query = new DeviceQuery(
            "sensor-17",
            Instant.parse("2026-01-01T00:00:00Z"));

    String json = mapper.writeValueAsString(query);
    DeviceQuery decoded = mapper.readValue(json, DeviceQuery.class);

    assertThat(json).contains("\"deviceId\":\"sensor-17\"");
    assertThat(decoded).isEqualTo(query);
}
~~~

This example uses Jackson 3's `JsonMapper`; `findAndAddModules` registers modules present on the classpath, including the Java Time module if available. With Spring Framework 6 / Jackson 2, use `ObjectMapper` and `findAndRegisterModules`. If the application uses a mapper configured by Spring Boot, inject that mapper into the test instead of building a differently configured one.

Checks to include:

- Field names do not accidentally change from property renames.
- Timestamps keep consistent timezone and precision.
- Decimals do not lose precision.
- Enums have stable representations.
- Null and absent fields have defined semantics.
- Unknown fields obey strict or tolerant policy.
- Binary data encodes in the agreed format.

## 6. Testing Malformed Data and Validation

There are at least three distinct error categories:

1. **Decode error**: bytes are not valid JSON/CBOR or the MIME type is unsupported.
2. **Binding/validation error**: data decodes yet has missing fields, wrong types, or constraint violations.
3. **Business error**: data is structurally valid yet violates business rules.

Do not collapse all three into an uninformative `BAD_REQUEST` error. Map errors to the interaction per contract while keeping sensitive payload contents out of error messages.

### 6.1. DTOs with Constraints

~~~java
public record DeviceCommand(
        @NotBlank String deviceId,
        @NotNull CommandType command,
        @Positive long sequence) {
}
~~~

Validation should run at the application boundary before calling the service. Example using Jakarta Validator:

~~~java
public Mono<CommandReceipt> execute(DeviceCommand command) {
    return Mono.defer(() -> {
        Set<ConstraintViolation<DeviceCommand>> violations =
                validator.validate(command);

        if (!violations.isEmpty()) {
            return Mono.error(
                    new ConstraintViolationException(violations));
        }

        return commandService.execute(command);
    });
}
~~~

Placing validation inside the reactive pipeline ensures synchronous errors become reactive error signals. Even with controllers using automatic method validation, test the actual configuration to verify validation is active for RSocket handlers.

### 6.2. Malformed JSON Payloads

You can send syntactically invalid strings with a JSON MIME type in integration tests:

~~~java
RSocketStrategies rawStrategies = RSocketStrategies.builder()
        .encoder(new ByteBufferEncoder())
        .build();

RSocketRequester rawJsonRequester = RSocketRequester.builder()
        .rsocketStrategies(rawStrategies)
        .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
        .tcp("localhost", serverPort);

ByteBuffer malformedJson =
        StandardCharsets.UTF_8.encode("{not-json");

StepVerifier.create(
        rawJsonRequester.route("devices.lookup")
                .data(malformedJson)
                .retrieveMono(DeviceView.class))
        .expectError()
        .verify();
~~~

The data MIME type is declared at the connection level in SETUP, not per request. The example above opens a connection with data MIME type `application/json` and uses `ByteBufferEncoder` to send raw malformed bytes. If you need lower-level protocol payload testing, use a raw RSocket client and `Payload` fixtures directly. The goal is testing the server-side decoder, not merely client-side Jackson rejection.

### 6.3. Testing Missing Fields and Wrong Types

Example payloads:

~~~json
{"deviceId":"sensor-17"}
~~~

~~~json
{"deviceId":42,"command":"RESTART","sequence":"first"}
~~~

The first case omits `command` and `sequence`; the second uses wrong types for `deviceId` and `sequence`. Outcomes depend on the DTO, Jackson configuration, and validation policy. Explicitly define which fields are required and which have defaults, then test that exact behavior.

### 6.4. Incompatible MIME Types

Cases to test:

- Client sends `application/cbor` when the server has only a JSON decoder.
- Client sends `application/json` while data bytes are CBOR.
- Client and server configure different metadata MIME types.
- Custom metadata entry has the right MIME type but wrong payload representation.
- Data MIME type is right yet DTO schemas are incompatible.

Do not assume every mismatch closes the connection. Errors may be detected while decoding a single interaction and returned as an interaction error; setup or protocol errors may have wider scope. Tests must verify the actual error scope of the server configuration.

## 7. Testing Invalid Metadata and Required Metadata

For required custom metadata like tenant context, test more than the extractor. Handlers or the security layer must reject missing, blank, or invalid values:

~~~java
public Mono<DeviceView> lookup(
        @Header(name = "tenantId", required = false) String tenantId,
        @Payload DeviceQuery query) {

    if (tenantId == null || tenantId.isBlank()) {
        return Mono.error(
                new InvalidMetadataException("tenantId is required"));
    }

    return deviceService.find(tenantId, query.deviceId());
}
~~~

Tests should cover:

- Absent metadata entry.
- Blank metadata value.
- Wrong metadata type or encoding.
- Mismatched metadata MIME type.
- Multiple entries sharing the same logical key.
- Valid tenant that the current Principal is not allowed to access.

Never treat client-supplied metadata as proof of authentication. Tenant, user ID, or roles in metadata must be checked against a verified `Authentication`.

## 8. Cross-Version Contract Testing

The RSocket protocol defines framing, interactions, and metadata; it does not define DTO business schemas. Data contracts are usually managed at the application layer via JSON/CBOR schemas, Avro, Protobuf, or versioned DTOs.

A contract test should answer:

- Can a version N client call a version N+1 server?
- Can a version N server read events emitted by a version N+1 client?
- Does adding a new field break decoding on older consumers?
- Does a new enum value cause older consumers to throw exceptions?
- Did any MIME type or metadata key change?
- Do defaults, nullability, and timestamps preserve semantics?

### 8.1. Compatible Changes vs. Breaking Changes

| Change | Common Impact | Recommendation |
|---|---|---|
| Adding an optional field | Usually compatible if old consumers ignore unknown fields | Test old consumer against new payload |
| Adding a required field | Old producers may omit the required data | Version the contract or provide a default |
| Removing/renaming a field | Old consumers may fail to find expected data | Keep an alias or release a new version |
| Changing String to Number | Likely breaks decoding | Treat as a breaking change |
| Changing an enum | Old consumers may reject unknown enum values | Provide fallback/unknown handling or version |
| Changing null semantics | Can alter business logic even when decoding succeeds | Define absent/null/default separately |
| Changing timestamp/timezone | Can shift business timestamps | Standardize on ISO-8601 UTC and precision |
| Changing data MIME type | Peer codec may be unable to parse payloads | Agree on codecs prior to rollout |
| Changing custom metadata MIME type | Old extractors miss the entry | Version MIME types and roll out carefully |

Adding a field is not automatically compatible under every configuration. If consumers enable strict unknown-property checks, a new field breaks older consumers. Conversely, ignoring unknown fields aids forward compatibility yet can mask typos in contracts. Choose strictness by message type and lock that policy down with tests.

### 8.2. Unknown Fields Policy

For events with multiple independently deployed consumers, consumers should usually ignore unknown fields when the schema allows. For strict internal commands, strict decoding helps catch clients sending misspelled fields.

Jackson can configure `FAIL_ON_UNKNOWN_PROPERTIES` or annotations such as `@JsonIgnoreProperties(ignoreUnknown = true)`. Avoid conflicting settings in two places. Tests must use the exact `ObjectMapper` configured for `RSocketStrategies`.

### 8.3. Enum Evolution

If a server emits a new enum constant, old consumers may fail to deserialize it. Options include:

- Use a string field with an `UNKNOWN` fallback.
- Configure an enum default for unknown values when supported by the codec.
- Add new enums via expand-contract: deploy consumers that accept the new value first, then update producers to emit it.
- Version the contract when semantics change incompatibly.

Never map a new enum value onto an old value with different semantics merely to avoid a decode error.

## 9. Compatibility Matrix and Expand-Contract Rollouts

When clients and servers deploy independently, test at least this version matrix:

| Client / Producer | Old Server / Consumer | New Server / Consumer |
|---|---|---|
| Old client | Current baseline | Must remain supported during rollout |
| New client | Supported only if change is backward-compatible | Target version |

For event brokers, test old/new producers against old/new consumers similarly. Do not test only the newest pair.

Expand-contract workflow:

1. Expand consumers to accept the new field or enum without requiring it.
2. Deploy the updated consumers across the fleet.
3. Begin emitting the new field or enum from producers.
4. Monitor decode errors and contract metrics.
5. After the compatibility window, retire old fields across a clear version boundary.

When changing connection-level data MIME types or metadata MIME types, roll out according to client/server capability. Do not assume an already open connection can switch MIME types mid-session.

## 10. Consumer-Driven Contract Tests

Consumer-driven contract tests record what consumers genuinely require from providers. For RSocket, contracts should capture:

- Route names and route variables.
- Data MIME type and metadata MIME type.
- Required metadata entries and their MIME types.
- Request DTOs and response DTOs.
- Error semantics for invalid data and missing routes.
- Required, nullable, and defaulted fields.
- Schema versions or version negotiation if applicable.

Example route contract specification:

~~~yaml
interaction:
  route: devices.lookup
  interactionType: request-response
  dataMimeType: application/json
  requiredMetadata:
    - mimeType: message/vnd.acme.tenant.v1
      valueType: string
  request:
    required:
      - deviceId
    properties:
      deviceId: string
  response:
    required:
      - deviceId
      - state
    properties:
      deviceId: string
      state: string
~~~

This is an illustrative contract model. In your project, store contracts in the schema/tooling format agreed by the team and enforce diff checks in CI.

Contract tests should run against:

- Sample payloads generated from the current schema.
- Saved payloads from the previous version.
- Payloads containing unknown new fields.
- Payloads missing required fields.
- Metadata entries with valid and wrong MIME types.
- Old client contracts calling the new server.
- New client contracts calling the old server when rollout policy requires it.

## 11. Integration Tests Over RSocket Transport

Codec unit tests do not verify metadata framing or route dispatch. Integration tests should boot a real RSocket server over TCP or WebSocket using the same `RSocketStrategies` as production.

Example requester setup in tests:

~~~java
RSocketRequester requester = RSocketRequester.builder()
        .rsocketStrategies(testStrategies)
        .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
        .tcp("localhost", serverPort);
~~~

In Spring Boot tests, `serverPort` should come from the dynamically assigned test port. Avoid hardcoded ports so tests can run in parallel.

A server fixture can combine `RSocketServer` with `RSocketMessageHandler.responder()` to test real routing and handlers. Ensure controllers are registered with the handler and strategies are configured before binding the transport. Always dispose requesters/connections and servers in `@AfterEach` or `try/finally` to prevent leaks.

### 11.1. Testing Metadata and Data Together

~~~java
StepVerifier.create(
        requester.route("devices.lookup")
                .metadata("tenant-42", TENANT_MIME_TYPE)
                .data(new DeviceQuery("sensor-17"))
                .retrieveMono(DeviceView.class))
        .assertNext(view ->
                assertThat(view.deviceId()).isEqualTo("sensor-17"))
        .verifyComplete();
~~~

This test verifies metadata and DTOs travel together in one interaction. To prove the custom header was decoded by the extractor, the test handler should return or record the received tenant, and assertions should verify the exact value.

### 11.2. Testing Malformed Payloads Over the Transport

This test uses `rawJsonRequester` and `malformedJson` created in section 6.2:

~~~java
StepVerifier.create(
        rawJsonRequester.route("devices.lookup")
                .data(malformedJson)
                .retrieveMono(DeviceView.class))
        .expectError()
        .verify();
~~~

If the fixture cannot send a raw `ByteBuffer` under its current strategies, use a low-level RSocket client or raw `Payload` fixture to send raw bytes. Never substitute a client-only rejection unit test for testing the server-side decoder.

## 12. StepVerifier for Asynchronous Cases

`StepVerifier` helps test values, signal ordering, errors, and cancellation:

~~~java
StepVerifier.create(service.lookup(validQuery))
        .assertNext(result ->
                assertThat(result.state()).isEqualTo("ONLINE"))
        .verifyComplete();
~~~

Testing validation errors:

~~~java
StepVerifier.create(service.execute(invalidCommand))
        .expectError(ConstraintViolationException.class)
        .verify();
~~~

Testing stream ordering:

~~~java
StepVerifier.create(service.events("sensor-17"))
        .expectNext(firstEvent)
        .expectNext(secondEvent)
        .thenCancel()
        .verify();
~~~

For timeouts, retries, or backoff, use virtual time with the publisher constructed inside `StepVerifier.withVirtualTime`'s supplier. Avoid `Thread.sleep` in reactive tests because it slows execution and causes flakiness.

## 13. Property-Based and Fuzz Testing

Network payloads can contain unusual inputs missed by hand-written examples. You can add property-based tests generating:

- Unicode strings, control characters, and very long strings.
- Negative numbers, out-of-range numbers, and high-precision decimals.
- Timestamps missing timezones or using invalid formats.
- Null, absent, or mistyped fields.
- Unknown enum values.
- Empty, duplicate, or invalid-byte metadata.
- Boundary-sized and oversized payloads.

Useful properties:

1. Valid payloads preserve semantics across encode-then-decode.
2. Invalid payloads are rejected without crashing the process.
3. Parsers never read past configured limits.
4. Unauthorized metadata never alters tenant or authorization context.
5. Logs and error responses omit secrets and full raw payloads.

Run fuzz tests in an isolated environment with timeouts and resource limits so huge payloads never exhaust CI memory.

## 14. Security When Testing Metadata and Payloads

Metadata can carry bearer tokens, session context, or tenant identifiers. Payloads can hold personal or sensitive business data. Test fixtures must use synthetic data:

- Fake tokens and test keys.
- Synthetic emails, phone numbers, and IDs.
- Never copy production payloads into the repository.
- Never dump raw bytes into assertion messages or test logs.
- Verify redaction in both error logs and debug logs.

Test authorization separately from metadata parsing. Decoding a tenant ID successfully only proves the bytes parsed; it does not prove the caller is authorized for that tenant.

## 15. Common Mistakes

### Testing DTOs Only with ObjectMapper

Misses RSocket MIME types, metadata framing, and route dispatch. Add integration tests over the transport.

### Using the Same Codec Yet Forgetting MIME Types

An encoder may emit JSON while the peer does not know which decoder to invoke. Check data MIME types on both client and server.

### Using Custom Metadata Without Registering an Extractor

Handlers never receive the expected header. Check the MIME type, extractor registration, and header name.

### Treating Composite Metadata as Optional with Multiple Entries

Routing plus multiple custom metadata entries require a format both peers understand. Use composite metadata per contract.

### Testing Only Valid Data

Malformed JSON, missing fields, wrong types, and new enums frequently appear during rollouts. Add negative and cross-version tests.

### Treating Successful Decoding as Successful Validation

A DTO can decode while missing a tenant, carrying a negative sequence, or specifying an invalid command. Run validation and test business constraints.

### Ignoring Unknown Fields Without a Policy

Tolerant decoding aids forward compatibility yet can hide typos. Choose strictness per contract type and enforce it in tests.

### Testing Only Matching Client/Server Versions

Misses independent rollout breakages. Run the compatibility matrix across old and new versions.

### Failing to Close Server Connections in Tests

Subsequent tests may fail intermittently or hang because servers/connections remain open. Dispose resources in cleanup hooks.

## 16. Testing Checklist

Before shipping changes to an RSocket contract, confirm:

1. Routes and route variables are tested.
2. Routing metadata MIME type and composite metadata are tested.
3. Custom metadata MIME types, extractors, and header names match.
4. Missing or invalid required metadata is rejected.
5. JSON/CBOR encode-decode round-trips are tested.
6. Timestamps, decimals, enums, nulls, and unknown fields have clear contracts.
7. Malformed, missing-field, and wrong-type payloads have negative tests.
8. MIME type mismatches and unsupported codecs are tested.
9. Decode errors, validation errors, and business errors are distinguished.
10. Errors return on the expected interaction without leaking sensitive payloads.
11. Old client / new server and new client / old server are tested per rollout policy.
12. Schema evolution has a compatibility matrix and consumer-driven tests.
13. Integration tests use a real transport and dynamic ports.
14. Tests always dispose requesters, connections, and servers.
15. Property-based/fuzz tests have time and resource bounds.
16. Test fixtures use synthetic data only, with no production secrets.

## 17. Summary

Testing RSocket contracts spans metadata, codecs, validation, and compatibility. Metadata tests verify routes, MIME types, composite entries, and custom headers; codec tests verify data encodes and decodes properly; negative tests verify malformed or incomplete payloads are rejected safely; contract tests verify cross-version interoperability according to rollout policy.

Combine unit tests for validators/mappers, codec tests for JSON/CBOR, metadata tests for extractors, and integration tests over TCP or WebSocket. Explicitly define unknown-field handling, enum evolution, nullability, timestamps, required fields, and MIME types. With clear contracts and tests across both old and new versions, teams can deploy clients and servers independently with far lower risk of decode errors, misrouting, or unexpected semantic shifts.

## References

- [Spring Framework Reference — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework Reference — RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html#rsocket-requester)
- [Project Reactor Reference — Testing](https://projectreactor.io/docs/core/release/reference/testing.html)
- [RSocket Protocol — Metadata and MIME Types](https://rsocket.io/about/protocol/)
- [Jackson Databind Documentation](https://github.com/FasterXML/jackson-databind)
