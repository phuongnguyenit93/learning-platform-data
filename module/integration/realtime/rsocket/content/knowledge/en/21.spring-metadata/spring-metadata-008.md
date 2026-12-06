# Coordinating MIME Types and Codecs Between Two Independent Applications

When two independent Java applications communicate over RSocket, they do not share Java classes or internal configuration. They only exchange bytes in payloads. For both sides to understand the same message, the requester and responder must agree on **MIME types**, data formats, and codecs used for encoding/decoding. If one side sends JSON while the other decodes CBOR, or metadata is sent with a MIME type for which the server has not registered a decoder, interactions can fail even though the RSocket connection was established successfully.

In Spring, `RSocketStrategies` brings together encoders, decoders, and `MetadataExtractor`. `RSocketRequester` uses these components on the sending side; `RSocketMessageHandler` uses them on the receiving side. This lesson walks through designing a MIME type contract between two independent applications, configuring data codecs and metadata codecs, transmitting custom metadata via Composite Metadata, extracting metadata on the responder, and testing compatibility.

After this lesson, you will be able to:

- Distinguish the connection's data MIME type, metadata MIME type, and each entry's MIME type inside Composite Metadata.
- Explain how Spring selects Encoders and Decoders by data type and MIME type.
- Configure `RSocketStrategies` on the requester and responder.
- Send typed custom metadata via `RSocketRequester` and read it with `@Header`.
- Design stable JSON/metadata contracts between two applications that do not share Java DTOs.
- Handle errors caused by incompatible MIME types, codecs, or schemas.
- Test serialization, deserialization, and metadata extraction on both sides.

## 1. What Must Two Independent Applications Agree On?

Suppose Order Service runs in one process and Inventory Service runs in another. Order Service sends an inventory check request over RSocket. The two applications can use different Java classes, but they must understand the same data structure on the wire.

An RSocket connection must agree on at least:

1. Data MIME type: the byte format of the data section.
2. Metadata MIME type: the format of the entire metadata region in the payload.
3. Entry MIME type: if using Composite Metadata, each entry has its own MIME type.
4. Schema: field layout, data types, required values, and versioning rules.
5. Codec: encoders/decoders capable of converting application data types to bytes and back.

~~~mermaid
flowchart LR
    subgraph A[Order Service]
        A1[Java DTO]
        A2[Encoder]
        A3[Data + metadata bytes]
        A1 --> A2 --> A3
    end
    A3 --> B[RSocket transport]
    B --> C[Data + metadata bytes]
    subgraph D[Inventory Service]
        D1[Decoder]
        D2[Application DTO]
        C --> D1 --> D2
    end
~~~

The two applications do not need to share class names, packages, or Spring library versions. They must follow the same wire contract. For example, Order Service can use record `InventoryCheckRequest`, while Inventory Service uses class `CheckStockCommand`; if both types encode to JSON compatible with the same schema, the two sides can still communicate.

Conversely, using the same class name `InventoryCheckRequest` does not guarantee compatibility if one side encodes field `quantity` as a string while the other expects an integer.

## 2. Distinguishing Three Levels of MIME Types

RSocket has two MIME types declared in connection `SETUP`: data MIME type and metadata MIME type. If the metadata MIME type is Composite Metadata, each entry inside the metadata region has its own MIME type.

| Level | Where declared? | Description | Example |
|---|---|---|---|
| Data MIME type | `SETUP` | How to interpret data payloads on the connection | application/json |
| Metadata MIME type | `SETUP` | How to interpret the entire metadata section | message/x.rsocket.composite-metadata.v0 |
| Entry MIME type | Header of each composite entry | How to interpret the content of one metadata entry | application/vnd.acme.tenant-v1+json |

Request example:

~~~text
SETUP
  data MIME type     = application/json
  metadata MIME type = message/x.rsocket.composite-metadata.v0

REQUEST_RESPONSE
  metadata:
    message/x.rsocket.routing.v0
      route = inventory.check
    application/vnd.acme.tenant-v1+json
      {"tenantId":"tenant-17"}
    application/vnd.acme.trace-v1+json
      {"correlationId":"corr-91"}
  data:
    {"sku":"SKU-42","quantity":3}
~~~

Data MIME type is not the MIME type of route or tenant metadata. Composite metadata MIME type only describes the outer container; each entry's MIME type indicates how to decode its specific content.

When routing is needed alongside custom metadata, Composite Metadata is usually the right format. If the connection's metadata MIME type is declared as a single metadata format, you cannot simply attach entries of other formats as if they were inside Composite Metadata.

## 3. MIME Types Are Established at SETUP Time

The requester initiates the connection and sends the `SETUP` frame. `SETUP` contains the data MIME type and metadata MIME type used by the connection. This is connection-level information, not a value that can be arbitrarily changed per request.

This has three consequences:

- Both sides must understand the same data and metadata formats selected in `SETUP`.
- Codecs must support the corresponding MIME types before the application sends or receives payloads.
- To change the connection-level default format, you must change the connection configuration; you cannot simply switch MIME types for a single `RSocketRequester` call and expect the peer to infer it.

RSocket does not automatically exchange a list of all codecs installed in each application. Declaring a MIME type does not install a codec or translate schemas. Each side must configure matching encoders/decoders.

Example of explicit client configuration:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .metadataMimeType(COMPOSITE_METADATA)
    .tcp("inventory.internal", 7000);
~~~

Here `COMPOSITE_METADATA` is a `MimeType` with value `message/x.rsocket.composite-metadata.v0`. This constant explicitly specifies that the entire metadata region uses the composite format.

Do not confuse a MIME type in `SETUP` with a metadata entry MIME type. For example, `application/vnd.acme.tenant-v1+json` is the MIME type of the tenant entry; it does not replace `message/x.rsocket.composite-metadata.v0` when the connection needs multiple metadata types.

## 4. Encoders and Decoders in Spring

An Encoder converts Java objects into bytes. A Decoder converts bytes into application data types. Spring selects codecs based on data type, MIME type, and each Encoder/Decoder's reported support.

For JSON, Spring provides `Jackson2JsonEncoder` and `Jackson2JsonDecoder`. Configuration example:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders ->
        encoders.add(new Jackson2JsonEncoder())
    )
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder())
    )
    .build();
~~~

This registers JSON codecs. When the application sends a DTO with data MIME type `application/json`, the JSON encoder can serialize the object. On the receiving side, the JSON decoder converts bytes into the type requested by the handler.

`RSocketStrategies` can also configure:

- `MetadataExtractorRegistry` for extracting metadata.
- `RouteMatcher` for customizing route matching.
- `DataBufferFactory` or buffer-related components as needed.
- Specialized encoders/decoders for application formats.

Not every codec supports every MIME type. When adding a new codec, verify `canEncode`/`canDecode` for the exact types and media types used by both applications.

### Shared or separate data codecs and metadata codecs?

`RSocketStrategies` provides the set of encoders/decoders for Spring's conversion operations. The same Jackson encoder/decoder can handle both JSON data and JSON custom metadata if the MIME types fall within the media types supported by the codec.

However, data and metadata have distinct contracts. Manage their schemas separately, even if they share the same JSON implementation. For example, `InventoryCheckRequest` is a data schema; `TenantContext` is a metadata schema. Changing tenant metadata should not alter the structure of request data.

## 5. Configuring an Independent Requester

The client application needs an encoder to send requests and metadata, and a decoder to read responses. You can create a dedicated `RSocketStrategies`:

~~~java
@Configuration
public class InventoryClientConfiguration {

    @Bean
    RSocketStrategies inventoryClientStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder())
            )
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder())
            )
            .build();
    }

    @Bean
    RSocketRequester inventoryRequester(
            RSocketStrategies inventoryClientStrategies) {

        return RSocketRequester.builder()
            .rsocketStrategies(inventoryClientStrategies)
            .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
            .metadataMimeType(COMPOSITE_METADATA)
            .tcp("inventory.internal", 7000);
    }
}
~~~

Then send the DTO:

~~~java
Mono<InventoryResult> checkStock(String sku, int quantity) {
    return inventoryRequester
        .route("inventory.check")
        .data(new InventoryCheckRequest(sku, quantity))
        .retrieveMono(InventoryResult.class);
}
~~~

`RSocketRequester` uses the configured data MIME type and matching encoder to serialize `InventoryCheckRequest`. When receiving the response, it uses the decoder to create `InventoryResult`.

The client application does not need to import DTO classes from Inventory Service. It can define matching DTOs in a separate contract module or create local classes with the same wire structure.

## 6. Configuring an Independent Responder

On the server side, Spring needs a decoder to convert data bytes into handler parameters and an encoder to serialize responses. If custom metadata is used, the server also needs a matching decoder and `MetadataExtractor` to place metadata into message headers.

Server configuration example:

~~~java
@Configuration
public class InventoryRSocketConfiguration {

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
                    TENANT_METADATA_MIME,
                    TenantContext.class,
                    "tenant"
                );
            })
            .build();
    }
}
~~~

Spring Boot can use the `RSocketStrategies` bean to configure message handling. If creating `RSocketMessageHandler` manually, attach the strategies to the message handler so codecs and `MetadataExtractor` take effect.

Handler receiving data and metadata:

~~~java
@Controller
public class InventoryController {

    private final InventoryService inventoryService;

    public InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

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
}
~~~

Route `inventory.check` is decoded from routing metadata. Data is decoded into `InventoryCheckRequest`. The metadata entry with MIME type `TENANT_METADATA_MIME` is converted by the JSON decoder into `TenantContext` and placed into header `tenant`.

The name in `@Header` must match the name registered with `metadataToExtract`. If extraction configuration or the decoder is missing, the header parameter may fail to resolve as expected.

## 7. Coordinating Custom Metadata with Composite Metadata

A payload may need route together with tenant, correlation ID, or other contextual info. With Spring `RSocketRequester`, you can attach metadata objects with their own MIME types.

Declare MIME types:

~~~java
private static final MimeType COMPOSITE_METADATA =
    MimeTypeUtils.parseMimeType(
        "message/x.rsocket.composite-metadata.v0"
    );

private static final MimeType TENANT_METADATA_MIME =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.tenant-v1+json"
    );

private static final MimeType CORRELATION_METADATA_MIME =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.correlation-v1+json"
    );
~~~

Send multiple metadata entries:

~~~java
Mono<InventoryResult> checkStock(
        InventoryCheckRequest request,
        TenantContext tenant,
        CorrelationContext correlation) {

    return inventoryRequester
        .route("inventory.check")
        .metadata(tenant, TENANT_METADATA_MIME)
        .metadata(correlation, CORRELATION_METADATA_MIME)
        .data(request)
        .retrieveMono(InventoryResult.class);
}
~~~

Each `metadata` call adds an entry to Composite Metadata. The route is also represented using routing metadata. Request data is still encoded separately per the connection's data MIME type.

Server registers both entries:

~~~java
.metadataExtractorRegistry(registry -> {
    registry.metadataToExtract(
        TENANT_METADATA_MIME,
        TenantContext.class,
        "tenant"
    );
    registry.metadataToExtract(
        CORRELATION_METADATA_MIME,
        CorrelationContext.class,
        "correlation"
    );
})
~~~

The handler can receive both:

~~~java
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
~~~

`TenantContext` and `CorrelationContext` are independent application DTOs. Client and server do not need to share Java classes, but must agree on the MIME types and JSON schemas.

### Routing metadata is handled separately

When calling `route("inventory.check")`, Spring adds routing metadata in the standard RSocket format. There is no need to craft a custom JSON entry for the route if using `RSocketRequester`'s route API.

Routing metadata and custom metadata can coexist inside Composite Metadata. This lets the responder both select the right `@MessageMapping` and extract tenant/correlation context.

## 8. Designing Schemas So Two Applications Do Not Depend on Java Classes

MIME types specify how to decode bytes, but do not fully describe business structure. The two applications need a schema contract.

Request JSON example:

~~~json
{
  "sku": "SKU-42",
  "quantity": 3
}
~~~

Response JSON:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "availableQuantity": 18
}
~~~

The client can define:

~~~java
public record InventoryCheckRequest(
    String sku,
    int quantity
) {}

public record InventoryResult(
    String sku,
    boolean available,
    int availableQuantity
) {}
~~~

The server can define a different class:

~~~java
public class CheckStockCommand {
    private String sku;
    private int quantity;

    // Constructor, getters and setters
}
~~~

What matters is that both classes map to the same fields and data types on the wire. Differences such as field names, casing, numeric types, date/time formats, or null handling can cause failures even when both sides use JSON.

Agree on:

- Field names and casing conventions.
- Data types and value ranges.
- Required vs. optional fields.
- Default values when fields are absent.
- Timestamp formats and timezones.
- Enum rules and unrecognized values.
- How new or deprecated fields are handled.

Do not use Java native serialization as a contract between independent applications. It ties the wire format to class implementations and breaks compatibility across version updates.

## 9. Versioning MIME Types and Schemas

For custom metadata, choose MIME types with a namespace and version to express the contract:

~~~text
application/vnd.acme.tenant-v1+json
application/vnd.acme.correlation-v1+json
~~~

When a schema undergoes an incompatible change, introduce a new MIME type:

~~~text
application/vnd.acme.tenant-v2+json
~~~

The server can register decoders/extractors for both v1 and v2 during a transition period. The client picks the version supported by the server per the deployment contract.

For data MIME types, you can use general `application/json` and version schemas via a version field or envelope. If two data versions are incompatible, establish an explicit versioning mechanism at the route, metadata, or MIME type level understood by both sides.

| Change | Typical compatibility | Recommended approach |
|---|---|---|
| Adding an optional field | Can be compatible | Old decoder ignores unknown fields if configured to allow it |
| Adding a required field | Usually incompatible | Provide defaults or bump schema version |
| Changing a field's type | Incompatible | New schema version |
| Renaming a field | Incompatible without an alias | Keep an alias or bump version |
| Removing an active field | Can break old clients | Deprecation period |
| Adding an enum value | Depends on whether clients handle unknown values | Define unknown/default behavior |

Do not assume all JSON decoders ignore or handle unknown fields identically across every configuration. Explicitly define `ObjectMapper` and schema policies in both applications.

## 10. When Are Codecs Other Than JSON Needed?

JSON is human-readable and suitable for many APIs, but it is not the only choice. A system can use CBOR, Protobuf, or another binary format if both sides support it.

| Format | Characteristics | Considerations |
|---|---|---|
| JSON | Human-readable, ubiquitous, broadly compatible | Larger size than some binary formats |
| CBOR | Binary, JSON-like structure | Requires matching codec and schema |
| Protobuf | Explicit schema, compact and efficient | Requires managing `.proto` files and field number compatibility |
| Custom binary | Can be tailored to domain needs | Increases maintenance and interoperability testing cost |

When using a non-JSON codec, register the matching Encoder/Decoder in `RSocketStrategies` and declare an agreed MIME type. Do not change only `dataMimeType` on the client; the server must also have a decoder supporting that format.

With Protobuf, version schemas using Protobuf compatibility rules. Never reuse removed field numbers and never change field types arbitrarily. MIME types only identify the format; schemas still must be managed separately.

## 11. Common Errors When MIME Types and Codecs Mismatch

| Symptom | Possible cause | Resolution |
|---|---|---|
| Client serializes successfully, server fails to decode | Server lacks decoder or media type mismatches | Register decoder for the right MIME type |
| Server returns response, client cannot read it | Client lacks decoder for response MIME type | Register matching codec on requester |
| Metadata does not appear in `@Header` | `metadataToExtract` not registered or wrong header name | Check registry and `@Header` |
| Route is not mapped | Metadata MIME type is not composite or route entry is malformed | Configure Composite Metadata and use `route()` |
| A custom metadata entry is ignored | MIME type not recognized/extracted | Register MIME type and decoder |
| JSON decodes into wrong values/types | Schema field, casing, or data type mismatch | Align schema and run contract tests |
| Connection fails at `SETUP` | `SETUP` MIME type or feature rejected by peer | Check connection configuration and protocol support |
| Cannot encode DTO | No Encoder matches class/media type | Add codec or use a supported type |

Distinguish connection setup errors from payload conversion errors. A connection can succeed at `SETUP` while subsequent requests still fail because the server cannot decode data or metadata.

## 12. Contract Testing Between Two Applications

Codec unit tests only confirm that a single application can encode/decode its own data. To prove two independent applications are compatible, test against the wire contract.

A test suite should verify:

1. Client serializes request using the published MIME type.
2. Server decodes request into the server's DTO.
3. Server extracts custom metadata using its dedicated MIME type.
4. Server encodes response.
5. Client decodes response into the client's DTO.
6. Old and new schemas are tested during upgrade windows.
7. Unsupported MIME types produce diagnosable errors.

Example testing a request via `RSocketRequester`:

~~~java
@Test
void clientAndServerAgreeOnDataAndMetadata() {
    Mono<InventoryResult> response = requester
        .route("inventory.check")
        .metadata(
            new TenantContext("tenant-17"),
            TENANT_METADATA_MIME
        )
        .data(new InventoryCheckRequest("SKU-42", 3))
        .retrieveMono(InventoryResult.class);

    StepVerifier.create(response)
        .expectNextMatches(result ->
            result.sku().equals("SKU-42")
                && result.available()
        )
        .verifyComplete();
}
~~~

Tests should run over a real transport and message handler to verify `SETUP` MIME types, encoders/decoders, routing metadata, and `MetadataExtractor`.

### Testing codecs in isolation

You can verify round-trip serialization inside each application:

~~~java
@Test
void jsonCodecRoundTrip() {
    InventoryCheckRequest request =
        new InventoryCheckRequest("SKU-42", 3);

    // Use Encoder/Decoder from RSocketStrategies in the test.
    // Verify the decoded object has the same fields and values.
}
~~~

To prevent two applications from accidentally sharing the same DTO class and hiding schema drift, write contract tests with separate DTOs on client and server, or validate against sample JSON files stored as shared contract fixtures.

### Testing metadata extraction

Send a request with tenant metadata and verify the handler receives the expected tenant. Add cases for:

- Absent tenant metadata.
- Unsupported MIME type.
- Schema-invalid JSON metadata.
- Oversized metadata.
- Tenant not authorized to access the resource.
- Legacy metadata version during migration.

Do not treat successful tenant deserialization as proof that the tenant is authenticated. The server must still bind the tenant to the authenticated principal and enforce access control.

## 13. Security and Metadata Limits

Metadata often holds control or contextual information. It can affect routing, tenant isolation, authentication, and tracing. Therefore:

- Validate MIME types and metadata sizes.
- Do not trust a tenant ID or role merely because the client sent it in metadata.
- Use authentication metadata per the extension or configured security mechanism.
- Do not log access tokens or credentials.
- Use TLS for TCP or WSS when transmitting over untrusted networks.
- Limit entry counts and total size of Composite Metadata.
- Reject invalid required metadata; only ignore optional entries under an explicit policy.

Metadata does not replace the data payload. Business fields such as quantity, orderId, or product lists belong in data. Metadata fits routing, tenant, correlation, tracing, and authentication context.

## 14. Workflow for Coordinating MIME Types and Codecs

When two independent applications need an RSocket connection, follow these steps:

1. Publish connection-level data MIME type and metadata MIME type.
2. Decide whether Composite Metadata will carry multiple entries.
3. Assign a distinct MIME type to each custom metadata entry.
4. Document data and metadata schemas independently of Java classes.
5. Register Encoders on the sending side and Decoders on the receiving side.
6. Register `MetadataExtractor` for custom metadata that must become message headers.
7. Configure `RSocketRequester` and `RSocketMessageHandler`/`RSocketStrategies` accordingly.
8. Test requests, responses, routing, metadata, and schema compatibility over a real transport.
9. Version schemas when making incompatible changes.
10. Monitor encode/decode errors and reject invalid metadata per policy.

MIME types define how bytes are interpreted; codecs convert between bytes and objects; schemas define field semantics. These three parts must be managed as a shared contract across applications. When the contract is published and tested independently, two systems can evolve separately while maintaining stable RSocket communication.

## Key Takeaways

- Data MIME type and metadata MIME type are declared in `SETUP` at the connection level.
- Composite Metadata is the MIME type of the entire metadata section; each entry has its own MIME type.
- A MIME type alone does not supply a codec or schema.
- `RSocketStrategies` brings together Spring's encoders, decoders, and metadata extractors.
- `RSocketRequester` uses client-side encoders/decoders; `RSocketMessageHandler` uses server-side strategies.
- Custom metadata requires an appropriate MIME type, decoder, and `MetadataExtractor` to be read via `@Header`.
- Two applications do not need to share Java DTOs, but must agree on wire schemas.
- Version MIME types or schemas when making incompatible changes.
- Test contracts over a real transport and never treat client-sent metadata as proof of authentication.

## References

- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocket Strategies and Metadata](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketRequester API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
- [Spring Framework — RSocketStrategies API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Composite Metadata Extension](https://github.com/rsocket/rsocket/blob/master/Extensions/CompositeMetadata.md)
