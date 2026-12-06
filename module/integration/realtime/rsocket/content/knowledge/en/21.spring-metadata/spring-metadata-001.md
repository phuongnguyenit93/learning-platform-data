# Encoding and Decoding Composite Metadata with RSocketStrategies

RSocket allows a message to carry both data and metadata. Data typically contains business content; metadata can carry a route, authentication information, tenant, correlation ID, or tracing context. When a request needs multiple types of metadata, RSocket usually uses **Composite Metadata**: each entry has its own MIME type so the responder knows how to interpret that entry's bytes.

In Spring, **RSocketStrategies** gathers the Encoders, Decoders, and MetadataExtractor used for conversion. The sender uses an Encoder to encode metadata objects into bytes; RSocketRequester packages the entries into Composite Metadata. The receiver uses a MetadataExtractor together with registered Decoders to decode each entry and place the results into message headers. Understanding both directions helps configure metadata consistently and avoid errors where the client can send but the server cannot read.

After this lesson, you will be able to:

- Explain the structure of Composite Metadata and the role of the MIME type on each entry.
- Distinguish between metadata encoding and metadata extraction/decoding.
- Configure Encoders and Decoders in RSocketStrategies.
- Send multiple metadata entries using RSocketRequester.
- Register `metadataToExtract` to read custom metadata in `@MessageMapping`.
- Handle DTO-based metadata or Map-based metadata with generic types.
- Test encoding, decoding, MIME types, and compatibility between requester/responder.

## 1. What is Composite Metadata?

An RSocket payload has two independent parts:

- **Data**: the main content of the request or response, such as product SKU and quantity to check.
- **Metadata**: information that describes or controls the message, such as route, tenant, authentication, and tracing.

Composite Metadata is a metadata format that allows combining multiple entries within the same metadata section. Each entry has its own MIME type and content. Therefore, a request can carry a route in standard routing format, a tenant in JSON, and a correlation context in another MIME type.

~~~mermaid
flowchart TD
    A[RSocket request payload] --> B[Data section]
    A --> C[Metadata section: Composite Metadata]
    B --> D[JSON request DTO]
    C --> E[Routing entry]
    C --> F[Tenant entry]
    C --> G[Correlation entry]
    D --> H[Message handler]
    E --> H
    F --> H
    G --> H
~~~

Conceptual example of a request:

~~~text
REQUEST_RESPONSE
  metadata:
    message/x.rsocket.routing.v0
      inventory.check

    application/vnd.acme.tenant-v1+json
      {"tenantId":"tenant-17"}

    application/vnd.acme.trace-v1+json
      {"correlationId":"corr-91"}

  data:
    {"sku":"SKU-42","quantity":3}
~~~

The entries in the example serve different purposes. The routing entry selects the handler; the tenant entry carries tenant context; the trace entry helps correlate logs; data contains the inventory check request.

Composite Metadata is not a large JSON object with arbitrary fields. It is a collection of structured entries, each with its own MIME type. The responder can decode each entry using the corresponding codec.

## 2. Distinguishing Connection MIME Type and Entry MIME Type

RSocket declares the data MIME type and metadata MIME type in the SETUP frame. These two values apply to the connection. If the metadata MIME type is Composite Metadata, each entry inside has its own MIME type.

| Level | Meaning | Example |
|---|---|---|
| Data MIME type | Format of payload data on the connection | application/json |
| Metadata MIME type | Format of the entire metadata section | message/x.rsocket.composite-metadata.v0 |
| Entry MIME type | Content format of each composite entry | application/vnd.acme.tenant-v1+json |

In Spring RSocketRequester, Composite Metadata is the default for metadata. You can declare it explicitly to make the connection contract easy to read:

~~~java
private static final MimeType COMPOSITE_METADATA =
    MimeType.valueOf(
        "message/x.rsocket.composite-metadata.v0"
    );

RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .metadataMimeType(COMPOSITE_METADATA)
    .tcp("inventory.internal", 7000);
~~~

The default data MIME type of the requester is inferred from the first configured Decoder. The default metadata MIME type is Composite Metadata. If the application needs a clear contract across multiple services, both should be declared explicitly.

A custom entry such as `application/vnd.acme.tenant-v1+json` does not replace the connection's metadata MIME type. It only describes how to interpret a single entry inside Composite Metadata.

## 3. What is RSocketStrategies Responsible For?

RSocketStrategies is the shared configuration bundle for requester and responder. It provides:

- A list of Encoders to serialize objects into data or metadata bytes.
- A list of Decoders to deserialize data or metadata bytes into objects.
- A MetadataExtractor to extract the route and metadata values into name-value pairs.
- A RouteMatcher to match routes.
- A ReactiveAdapterRegistry and DataBufferFactory for the corresponding cases.

Both directions can be visualized as follows:

~~~mermaid
flowchart LR
    subgraph SEND[Sender side]
        A[Metadata DTO] --> B[Encoder selected by type + MIME]
        B --> C[Metadata bytes]
        C --> D[Composite Metadata entry]
    end
    D --> E[RSocket transport]
    subgraph RECEIVE[Receiver side]
        E --> F[Composite Metadata entries]
        F --> G[MetadataExtractor]
        G --> H[Decoder selected by MIME + type]
        H --> I[Message headers]
    end
~~~

Key points to remember:

- Encoder is used when the application sends a metadata object.
- Decoder is used when the application receives and decodes metadata.
- MetadataExtractor registers how to turn a decoded entry into a header that handlers can read.
- RSocketRequester handles packaging metadata entries by MIME type; RSocketStrategies provides the codecs that the requester needs.
- RSocketStrategies does not replace the wire structure of Composite Metadata and does not create business schemas on its own.

There is no separate configuration named `CompositeMetadataEncoder` in RSocketStrategies. The application registers Encoders/Decoders for the entry data types; the requester and the RSocket layer handle the composite structure.

## 4. Configuring Encoder and Decoder

Spring provides basic codecs for `String`, `byte[]`, `ByteBuffer`, and `DataBuffer`. When you need to serialize DTOs to JSON, CBOR, or Protobuf, the application must register the corresponding codec. JSON/CBOR/Protobuf implementations are typically found in `spring-web`.

Example using Jackson JSON:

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

`Jackson2JsonEncoder` can encode DTOs into JSON when the MIME type matches. `Jackson2JsonDecoder` decodes JSON into the requested application type.

Encoders/Decoders are selected based on the data type and MIME type. If no codec supports both conditions, encoding/decoding fails. Therefore, merely registering a JSON encoder does not mean every custom MIME type is automatically supported.

JSON MIME types with a `+json` suffix are often used for custom metadata, for example:

~~~java
private static final MimeType TENANT_MIME =
    MimeType.valueOf(
        "application/vnd.acme.tenant-v1+json"
    );
~~~

Check the codec's `canEncode` and `canDecode` against the actual MIME type and DTO type in the Spring version being used. If a custom codec only supports `application/json` and not a specific vendor MIME type, configure supported MIME types or use an appropriate codec.

### DTOs for metadata

~~~java
public record TenantContext(String tenantId) {}

public record CorrelationContext(String correlationId) {}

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

Metadata DTOs should be small, clear, and contain contextual information. Do not put entire business payloads into metadata; the request body still belongs in the data section.

## 5. Encoding Multiple Metadata Entries on the Requester Side

RSocketRequester provides `.metadata(value, mimeType)` to add metadata objects. Each value is encoded using a matching Encoder and tagged with the entry's MIME type inside Composite Metadata.

Declare MIME types:

~~~java
private static final MimeType TENANT_MIME =
    MimeType.valueOf(
        "application/vnd.acme.tenant-v1+json"
    );

private static final MimeType CORRELATION_MIME =
    MimeType.valueOf(
        "application/vnd.acme.correlation-v1+json"
    );
~~~

Send multiple entries:

~~~java
Mono<InventoryResult> checkInventory(
        RSocketRequester requester,
        InventoryCheckRequest request,
        TenantContext tenant,
        CorrelationContext correlation) {

    return requester
        .route("inventory.check")
        .metadata(tenant, TENANT_MIME)
        .metadata(correlation, CORRELATION_MIME)
        .data(request)
        .retrieveMono(InventoryResult.class);
}
~~~

In the call above:

1. `route("inventory.check")` adds routing metadata in the standard RSocket routing format.
2. `metadata(tenant, TENANT_MIME)` adds the tenant entry.
3. `metadata(correlation, CORRELATION_MIME)` adds the correlation entry.
4. `data(request)` encodes the request object into the data section.
5. `retrieveMono` requests a single response object.

Both custom metadata entries and the routing entry are placed inside Composite Metadata. The request data is encoded separately according to the connection's data MIME type.

### Configuring the requester with strategies

~~~java
RSocketStrategies clientStrategies =
    RSocketStrategies.builder()
        .encoders(encoders ->
            encoders.add(new Jackson2JsonEncoder())
        )
        .decoders(decoders ->
            decoders.add(new Jackson2JsonDecoder())
        )
        .build();

RSocketRequester requester =
    RSocketRequester.builder()
        .rsocketStrategies(clientStrategies)
        .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
        .metadataMimeType(COMPOSITE_METADATA)
        .tcp("inventory.internal", 7000);
~~~

The client needs an Encoder to send metadata DTOs and a Decoder to read responses. If the client also acts as a responder and must decode metadata sent back by the server, the client-side strategies need to register the corresponding MetadataExtractor.

## 6. Decoding Metadata on the Responder Side

On the receiving side, Spring uses `MetadataExtractor` to convert serialized metadata into named values. `DefaultMetadataExtractor` natively supports standard routing metadata and places the route under the `route` key.

For custom MIME types, you must register how to decode them:

~~~java
RSocketStrategies serverStrategies =
    RSocketStrategies.builder()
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
~~~

When building `RSocketStrategies`, Spring creates a `MetadataExtractor` using the configured Decoders. Each `metadataToExtract` registration specifies:

- The MIME type of the entry to read.
- The Java type the Decoder will produce.
- The header name for the message handler to access the value.

For example, registering the tenant entry means: when the responder receives an entry with MIME type `TENANT_MIME`, decode it into `TenantContext` and place the object in the `tenant` header.

If a MIME type has no matching Decoder, metadata cannot be decoded under that configuration. Therefore, the Decoder must be registered before or alongside the metadata extractor registry.

## 7. Reading Metadata with @Header and @Headers

After `MetadataExtractor` puts values into message headers, `@MessageMapping` can receive metadata by name:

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

`@Header("tenant")` and `@Header("correlation")` must match the exact names registered in `metadataExtractorRegistry`.

If the handler needs to read multiple metadata values, it can receive all of them as a `Map`:

~~~java
@MessageMapping("inventory.check")
public Mono<InventoryResult> check(
        InventoryCheckRequest request,
        @Headers Map<String, Object> headers) {

    TenantContext tenant =
        (TenantContext) headers.get("tenant");

    CorrelationContext correlation =
        (CorrelationContext) headers.get("correlation");

    return inventoryService.check(
        tenant.tenantId(),
        request.sku(),
        request.quantity(),
        correlation.correlationId()
    );
}
~~~

When using a `Map`, the application must check the type and presence of each key before casting. For required metadata, validate early and return an error if missing or malformed.

### Default metadata and custom metadata

`DefaultMetadataExtractor` already recognizes standard routing metadata. You do not need to manually register the route MIME type just to use `RSocketRequester.route()`.

Custom metadata entries such as tenant, correlation, or tracing must be registered separately. Simply having an entry present in Composite Metadata does not mean Spring automatically converts every entry into a header.

## 8. Configuring Strategies for RSocketMessageHandler

In a Spring application with manual server configuration, ensure `RSocketMessageHandler` uses the right `RSocketStrategies`:

~~~java
@Configuration
public class RSocketServerConfiguration {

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

    @Bean
    RSocketMessageHandler rSocketMessageHandler(
            RSocketStrategies rSocketStrategies) {

        RSocketMessageHandler handler = new RSocketMessageHandler();
        handler.setRSocketStrategies(rSocketStrategies);
        return handler;
    }
}
~~~

Spring Boot can auto-configure `RSocketMessageHandler` based on beans in the `ApplicationContext`. When using auto-configuration, declare the `RSocketStrategies` bean according to the configuration mechanism of the Spring Boot version in use and verify that the handler actually uses that bean.

If you create `RSocketMessageHandler` manually, call `setRSocketStrategies` to attach encoders, decoders, route matcher, and metadata extractor. Merely creating a strategies bean without attaching it to a manually created handler will not guarantee custom metadata extraction.

### Sharing strategies between client and server

If a single process both sends and receives RSocket messages, it can reuse a single `RSocketStrategies` bean. This keeps codecs and metadata mappings consistent. However, two independently running services do not share runtime beans; each side must configure strategies compatible with the same wire contract.

`RSocketStrategies` does not hold request-specific tenant data or credentials. It only defines how to encode/decode and how to extract metadata.

## 9. DTO Metadata and Map-based Metadata

A metadata entry does not necessarily have to map to a separate DTO. A JSON entry can contain a `Map` if the schema is a key-value collection.

Example of registering a generic type:

~~~java
MimeType CONTEXT_MAP_MIME =
    MimeType.valueOf(
        "application/vnd.acme.context-v1+json"
    );

RSocketStrategies strategies = RSocketStrategies.builder()
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder())
    )
    .metadataExtractorRegistry(registry -> {
        registry.metadataToExtract(
            CONTEXT_MAP_MIME,
            new ParameterizedTypeReference<Map<String, String>>() {},
            (contextMap, outputMap) -> {
                outputMap.putAll(contextMap);
            }
        );
    })
    .build();
~~~

In this example, the Decoder decodes the metadata into `Map<String, String>`. The callback determines how to place entries from the Map into message headers.

`ParameterizedTypeReference` preserves generic type information that Java type erasure would otherwise lose. If you use plain `Map.class`, the specific element types might not be fully determined.

Use a DTO when metadata has a stable schema and field control is needed. Use a `Map` when the entry is genuinely a flexible key-value set, but validate allowed keys, data types, sizes, and values.

Do not use an arbitrary `Map` to turn every client field into a header. Only extract keys defined in the contract to avoid overwriting system headers like `route` or security values.

## 10. When the Requester Does Not Use Composite Metadata

Composite Metadata is the default in `RSocketRequester` and is appropriate when a request needs multiple independent metadata entries. However, a peer may use a single metadata MIME type containing a combined object or `Map`.

In that case, `MetadataExtractor` can register the single MIME type and map the decoded value into the output map itself:

~~~java
MimeType CONTEXT_MIME =
    MimeType.valueOf(
        "application/vnd.acme.context+json"
    );

RSocketStrategies strategies =
    RSocketStrategies.builder()
        .decoders(decoders ->
            decoders.add(new Jackson2JsonDecoder())
        )
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                CONTEXT_MIME,
                new ParameterizedTypeReference<Map<String, String>>() {},
                (context, output) -> {
                    output.putAll(context);
                }
            );
        })
        .build();
~~~

This is a single-metadata contract. Do not simultaneously send multiple entries with different MIME types in the metadata section in Composite Metadata fashion if `SETUP` declared a single metadata MIME type.

When independent routing, authentication, and tracing are needed, Composite Metadata is usually easier to extend and less restrictive. When a peer only supports a single combined metadata object, both sides must agree on that object's schema.

## 11. How Are Encoders and Decoders Selected?

`RSocketStrategies` searches for a compatible codec by data type and MIME type:

- The Encoder must support the object type and the entry's MIME type.
- The Decoder must support the target type and the entry's MIME type.
- If no matching codec is found, the encode/decode operation cannot proceed.

For example, the same Jackson encoder can handle multiple JSON DTO types if the MIME type is supported:

~~~java
encoders.add(new Jackson2JsonEncoder());
decoders.add(new Jackson2JsonDecoder());
~~~

However, not every custom MIME type is automatically supported. If a codec has a restricted list of supported MIME types, configure it to support `application/vnd.acme.*+json` or provide a dedicated codec.

When using a custom binary format, register a specialized Encoder/Decoder. Do not try to decode Protobuf data with Jackson JSON just because both are byte arrays.

### One MIME type should have one clear contract

| MIME type | Receiver Java type | Role |
|---|---|---|
| application/vnd.acme.tenant-v1+json | TenantContext | Tenant context |
| application/vnd.acme.correlation-v1+json | CorrelationContext | Correlation ID |
| application/vnd.acme.trace-v1+json | TraceContext | Trace context |
| message/x.rsocket.routing.v0 | String | Standard RSocket route |

If the same MIME type is used for multiple incompatible schemas, the Decoder cannot know which type to produce. Separate the MIME types or define an envelope with an explicit discriminator.

## 12. Versioning and Schema Compatibility

Metadata is part of the contract between services. When changing schemas, ensure that clients and servers upgrading independently remain compatible.

Example of versioned MIME types:

~~~text
application/vnd.acme.tenant-v1+json
application/vnd.acme.tenant-v2+json
~~~

The server can register decoders/extractors for both versions during a transition period:

~~~java
RSocketStrategies versionedStrategies = RSocketStrategies.builder()
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder())
    )
    .metadataExtractorRegistry(registry -> {
        registry.metadataToExtract(
            TENANT_V1_MIME,
            TenantContextV1.class,
            "tenantV1"
        );
        registry.metadataToExtract(
            TENANT_V2_MIME,
            TenantContextV2.class,
            "tenantV2"
        );
    })
    .build();
~~~

Avoid changing the meaning of an old field while keeping the same MIME type. An older client might deserialize successfully yet misinterpret the value.

Some rules:

- Adding optional fields is usually easier to keep compatible than adding required fields.
- Do not change the data type of an active field.
- Do not reuse a field name for a new meaning.
- Clearly define behavior for unknown and missing fields.
- Maintain the old decoder during the transition period if old clients must be supported.
- Document the MIME type, schema version, and deprecation schedule for old versions.

## 13. Troubleshooting Encoding and Decoding Errors

Common errors:

| Symptom | Cause | How to check |
|---|---|---|
| `.metadata()` reports no Encoder found | No encoder matches object type/MIME | Check `strategies.encoders` and `canEncode` |
| Metadata reaches server but header is missing | `metadataToExtract` not registered | Check registry and header name |
| Decode error or wrong DTO created | JSON schema or MIME type mismatch | Check bytes, MIME, and DTO |
| Route not found | Wrong route or incorrect metadata MIME type | Check `.route()` and Composite Metadata |
| An entry is ignored | MIME type not supported/extracted | Register decoder/extractor |
| Client and server on different versions | Incompatible schema | Add versioning or preserve backward compatibility |
| Required metadata is missing | Client did not send entry or sent wrong MIME | Validate in handler and return clear error |

An RSocket connection can complete `SETUP` successfully yet still fail per request when encoding or decoding a metadata entry. Therefore, when diagnosing, distinguish transport/`SETUP` errors from per-message codec errors.

Do not log tokens, credentials, or entire sensitive metadata payloads. When debugging, log the MIME type, entry name, and a properly masked correlation ID.

## 14. End-to-End Testing of Composite Metadata

Unit tests for Encoders/Decoders are useful but do not prove that the requester and responder actually use the right strategies. You should have integration tests running over an RSocket transport to verify the whole flow.

Example sending tenant and correlation metadata:

~~~java
@Test
void encodesAndExtractsCompositeMetadata() {
    Mono<InventoryResult> response = requester
        .route("inventory.check")
        .metadata(
            new TenantContext("tenant-17"),
            TENANT_MIME
        )
        .metadata(
            new CorrelationContext("corr-91"),
            CORRELATION_MIME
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

The server-side handler should use `@Header` to receive the two metadata DTOs. Tests can assert that `tenant` and `correlation` reached the service with the exact values, not just that the response contains data.

### Recommended test matrix

| Case | Expected result |
|---|---|
| Send a single custom metadata entry | Entry is decoded correctly |
| Send multiple entries with different MIME types | Each entry is decoded by its corresponding Decoder |
| Send route together with custom metadata | Correct `@MessageMapping` and correct headers |
| Missing required metadata | Validation fails according to contract |
| Send unsupported MIME type | Error or defined ignore policy applies |
| Send malformed JSON metadata | Decoding fails, logged with correlation |
| Send old version | Old decoder handles or explicitly rejects |
| Client/server use different codecs | Contract test detects incompatibility |
| Oversized metadata | Bounded before consuming excessive resources |

### Testing codecs in isolation

You can test encoders and decoders with JSON fixtures:

~~~json
{
  "tenantId": "tenant-17"
}
~~~

Tests should verify that the decoded object has the right `tenantId`. For contract tests between two independent services, use separate DTOs on each side or shared JSON fixtures, avoiding sharing a single Java class across both sides so schema drift does not go undetected.

## 15. Security When Decoding Metadata

Metadata can carry tenant, identity, token, or tracing context. Successful decoding does not mean the information is trustworthy.

Principles:

- Do not treat a client-supplied `tenantId` as proof that the client is authorized to access that tenant.
- Authenticate the principal using the configured security mechanism.
- Cross-check tenant metadata against the authenticated principal.
- Validate the MIME type and schema before using values.
- Limit the number of entries and total metadata size.
- Do not log credentials or unnecessary personal data.
- Use TLS for TCP or WSS when transmitting over untrusted networks.

`MetadataExtractor` only turns bytes into application values. It does not authenticate tokens, grant permissions, or replace authorization.

## 16. Implementation Workflow

When adding a new Composite Metadata type, follow this order:

1. Choose a distinct MIME type with a namespace and version.
2. Define the DTO or schema for the entry.
3. Register the Encoder on the sender side.
4. Register the Decoder on the receiver side.
5. Register `metadataToExtract` with the MIME type, target type, and header name.
6. Configure `RSocketStrategies` for both requester and responder.
7. Verify the connection's metadata MIME type is Composite Metadata.
8. Send the entry with `.metadata(value, mimeType)`.
9. Read the value using `@Header` or `@Headers`.
10. Test multiple entries, unsupported MIME types, legacy schemas, and missing metadata cases.

Encoding and decoding must be treated as two halves of the same contract. The Encoder produces bytes according to the MIME type; Composite Metadata keeps entries independent; `MetadataExtractor` selects the Decoder and places values into headers. When these three parts align, services can add new metadata without changing the data payload or being forced to share Java classes.

## Key Takeaways

- Composite Metadata contains multiple independent entries, each with its own MIME type.
- `RSocketStrategies` brings together Encoders, Decoders, `MetadataExtractor`, and related strategies.
- `.metadata(value, mimeType)` uses a matching Encoder to encode a custom metadata entry.
- `MetadataExtractor` uses a Decoder to decode entries and map them to headers.
- Standard routing metadata is already supported out of the box by `DefaultMetadataExtractor`.
- Custom metadata must be registered via `metadataToExtract`.
- The connection metadata MIME type must be Composite Metadata when multiple entries are needed.
- Codecs must support both the data type and the actual MIME type.
- Both sides must agree on schema and versioning.
- Decoding metadata does not mean authentication or authorization.

## References

- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketStrategies API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.html)
- [Spring Framework — RSocketStrategies.Builder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.Builder.html)
- [Spring Framework — MetadataExtractor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/MetadataExtractor.html)
- [Spring Framework — RSocketRequester API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
- [RSocket Composite Metadata Extension](https://github.com/rsocket/rsocket/blob/master/Extensions/CompositeMetadata.md)
