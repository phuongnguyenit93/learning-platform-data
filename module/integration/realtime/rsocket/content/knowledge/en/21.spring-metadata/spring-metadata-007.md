# Designing Custom Metadata and Handling Unsupported Types

In Spring RSocket, metadata carries auxiliary information accompanying a message, such as route, tracing, locale, tenant context, or authentication information according to the configured security mechanism. Data typically holds business content; metadata describes context so the responder can route or process the message.

Spring supports standard metadata such as routing metadata while allowing applications to define custom MIME types and Java types. To use custom metadata, both sides must agree on the format, register encoders/decoders, and configure **MetadataExtractor** to turn received metadata into named values, which handlers can then read via **@Header** or **@Headers**.

If a metadata type is not yet supported, Spring does not guess how to serialize an arbitrary object. You must add a compatible codec or choose a simple representation such as `String`, `byte[]`, or `ByteBuffer`. Designing a clear metadata contract keeps client/server compatible, avoids decode errors, and prevents metadata from turning into an arbitrary channel for business data.

## 1. What Is Metadata Used For?

An RSocket message can carry two parts:

- **Data:** the main content of the request or response, usually a business DTO.
- **Metadata:** supplementary information for routing, security, tracing, formatting, or processing context.

For example, an order lookup request might have:

| Component | Example value | Purpose |
|---|---|---|
| Route metadata | orders.find | Select handler |
| Data | FindOrderRequest | Order ID and query parameters |
| Custom metadata | RequestContext | Tenant, locale, trace ID |

Do not put entire business DTOs into metadata. Data is the proper place for content that the handler processes as part of the operation. Metadata is suited for auxiliary information that is typically small and meaningful across many routes.

Nor does metadata automatically become trustworthy information. Client-sent tenant, user, or role values must still be authenticated and authorized on the server.

## 2. MIME Types Determine How Metadata Is Interpreted

Each metadata entry has a MIME type so the receiver knows the byte format. For example:

~~~java
MimeType contextMimeType = MimeType.valueOf(
    "application/vnd.acme.request-context.v1+json"
);
~~~

The MIME type name should describe the format and contract version. The `+json` suffix indicates the content is serialized as JSON; `v1` indicates the application schema version.

Principles when choosing a MIME type:

- Use stable names with an application-specific namespace.
- Choose a format for which both sides have compatible encoders and decoders.
- Include versioning when the schema can undergo incompatible changes.
- Do not use the same MIME type for two different byte structures.
- Do not assume a MIME type serves as proof of authentication or access rights.

Spring RSocket uses **composite metadata** by default for connection metadata. Composite metadata lets multiple independent entries appear in the same message, each with its own MIME type. For instance, a message can carry routing metadata, authentication metadata, and tracing metadata.

If an application uses a single metadata MIME type instead of composite metadata, the entire metadata is interpreted as one block under that MIME type. You cannot assume separate entries will be split automatically.

## 3. Composite Metadata vs. Single Metadata

Two common organization patterns:

| Pattern | Characteristics | When appropriate |
|---|---|---|
| Composite metadata | Multiple entries, each with its own MIME type | Independent route, tracing, and context in one message |
| Single metadata | One metadata block under a single MIME type | A single application-controlled envelope |

For example, composite metadata can contain:

~~~text
Composite Metadata
  ├── Routing: message/x.rsocket.routing.v0
  │     └── orders.find
  ├── Request Context: application/vnd.acme.request-context.v1+json
  │     └── {"tenant":"acme","locale":"vi-VN"}
  └── Trace: message/x.example-trace.v1
        └── trace-8f31
~~~

In Spring `RSocketRequester`, composite metadata is the default. Therefore, multiple metadata entries can be added via `RequestSpec.metadata(value, mimeType)`. Each value must be supported by an appropriate Encoder.

Example:

~~~java
Mono<OrderView> response = requester
    .route("orders.find")
    .metadata(
        requestContext,
        contextMimeType
    )
    .metadata(
        traceId,
        traceMimeType
    )
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

If using a single metadata MIME type, design an envelope with an explicit schema and configure `MetadataExtractor` to match the entire block. Do not mix composite sending patterns with single-metadata decoding.

## 4. Distinguishing Request Metadata and Connection Metadata

Metadata can appear at different scopes:

- **Request metadata:** tied to a specific interaction, such as trace ID or locale for an `orders.find` request.
- **SETUP metadata:** sent when creating the connection, suited for session-level context if the application needs to handle it during connection establishment.
- **Metadata Push:** connection-scoped metadata notification via the `METADATA_PUSH` frame, not tied to a specific request route.

In `RSocketRequester`:

- `RequestSpec.metadata(value, mimeType)` adds metadata for the current request.
- `Builder.setupMetadata(value, mimeType)` adds metadata to `SETUP`.
- Metadata Push uses the `sendMetadata()` API.

Do not use setup metadata for data that changes per request, such as each operation's trace ID. Conversely, information belonging strictly to connection context can be exchanged in `SETUP` if the application's contract and authentication mechanism specify it.

## 5. Sending Custom Metadata with RSocketRequester

To send a Java object as metadata, `RSocketStrategies` must have an Encoder compatible with the object type and chosen MIME type.

DTO example:

~~~java
public record RequestContext(
    String tenant,
    String locale,
    String traceId
) {}
~~~

Client sends custom metadata:

~~~java
private static final MimeType CONTEXT_MIME =
    MimeType.valueOf(
        "application/vnd.acme.request-context.v1+json");

Mono<OrderView> findOrder(
        RSocketRequester requester,
        RequestContext context,
        String orderId) {

    return requester
        .route("orders.find")
        .metadata(context, CONTEXT_MIME)
        .data(new FindOrderRequest(orderId))
        .retrieveMono(OrderView.class);
}
~~~

In this example:

- `route(...)` selects the handler.
- `metadata(context, CONTEXT_MIME)` adds an independent metadata entry.
- `data(...)` supplies the business payload.
- `retrieveMono(...)` receives a single response.

This is how per-request metadata is sent. Client and server must agree on the MIME type, schema, and codec. If the Encoder does not support `RequestContext` with that MIME type, the request can fail immediately during metadata encoding.

## 6. Registering Encoders and Decoders for Custom Types

`RSocketStrategies` manages the Encoders and Decoders used for both data and metadata. Core codecs from `spring-core` support simple types such as `String`, `byte[]`, and `ByteBuffer`. To encode/decode JSON DTOs, codecs from `spring-web` can be added.

JSON configuration example:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders ->
        encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder()))
    .build();
~~~

`Jackson2JsonEncoder` converts eligible objects into JSON; `Jackson2JsonDecoder` converts JSON into the Java type requested by the extractor. Appropriate `spring-web` and Jackson dependencies are required in the application.

If using CBOR or Protobuf, register the corresponding encoder/decoder instead of JSON. Do not register a codec solely because it handles data; verify that it also supports the MIME types and metadata types to be sent/received.

### Using the same RSocketStrategies on the server

When configuring `RSocketMessageHandler` directly, attach the strategies to the handler. The example below assumes the `strategies` bean was created from the builder above:

~~~java
@Configuration
public class RSocketServerConfiguration {

    @Bean
    RSocketMessageHandler rsocketMessageHandler(
            RSocketStrategies strategies) {

        RSocketMessageHandler handler =
            new RSocketMessageHandler();

        handler.setRSocketStrategies(strategies);
        return handler;
    }
}
~~~

In Spring Boot, integrate custom configuration into the `RSocketStrategies`/`RSocketMessageHandler` used by the application, avoiding two separate codec setups without knowing which one the server uses. If client and server run in the same application, `RSocketStrategies` can be reused when the codec contract is identical.

## 7. MetadataExtractor Converts Metadata into Headers

Registering a Decoder only tells Spring how to decode bytes into an object. For handlers to access that object by name, **MetadataExtractor** must be configured.

`MetadataExtractor` receives serialized metadata and produces name-value pairs. In Spring, these values can be accessed as message headers using `@Header` or `@Headers`.

**DefaultMetadataExtractor** includes built-in support for routing metadata with MIME type `message/x.rsocket.routing.v0` and stores the route under key `route`. For other MIME types, you must register the target type and header name via `MetadataExtractorRegistry.metadataToExtract(...)`.

Example:

~~~java
MimeType CONTEXT_MIME = MimeType.valueOf(
    "application/vnd.acme.request-context.v1+json");

RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders ->
        encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder()))
    .metadataExtractorRegistry(registry -> {
        registry.metadataToExtract(
            CONTEXT_MIME,
            RequestContext.class,
            "requestContext"
        );
    })
    .build();
~~~

This is the complete configuration combining the codecs from the previous section with extractor registration. If an `RSocketStrategies` bean already exists, add `metadataExtractorRegistry` to the current builder rather than declaring a duplicate bean.

The `metadataToExtract(...)` call specifies three things:

1. `CONTEXT_MIME` identifies which entry to decode.
2. `RequestContext.class` specifies the target Java type.
3. `requestContext` is the key name placed in the header map.

Without registering this entry, `DefaultMetadataExtractor` will not guess that a custom MIME type should be turned into `RequestContext`. As a result, it may not appear under the `requestContext` header the handler expects.

## 8. Reading Custom Metadata in @MessageMapping

After the extractor registers key `requestContext`, the handler can receive the value via `@Header`:

~~~java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(
            @Payload FindOrderRequest request,
            @Header("requestContext") RequestContext context) {

        return orderService.find(
            request.orderId(),
            context.tenant(),
            context.locale()
        );
    }
}
~~~

If multiple metadata entries are needed, `@Headers` can be used to receive the map:

~~~java
@MessageMapping("orders.find")
public Mono<OrderView> find(
        @Payload FindOrderRequest request,
        @Headers Map<String, Object> headers) {

    RequestContext context =
        (RequestContext) headers.get("requestContext");

    return orderService.find(
        request.orderId(),
        context.tenant(),
        context.locale()
    );
}
~~~

`@Header` retrieves a value registered by the extractor; it does not decode arbitrary MIME types on its own. If a header is required and metadata was not sent or not extracted, handle the missing case explicitly instead of assuming the value is always present.

## 9. When Metadata Has Generic Types or Needs Custom Mapping

`metadataToExtract(...)` supports `Class`, `ParameterizedTypeReference`, and custom mappers. This is useful when metadata is a map or an envelope containing multiple fields that should become separate headers.

Example JSON metadata containing tenant and locale:

~~~json
{
  "tenantId": "acme",
  "locale": "vi-VN",
  "traceId": "trace-8f31"
}
~~~

You can register the generic type and mapper:

~~~java
private static final MimeType MAP_MIME = MimeType.valueOf(
    "application/vnd.acme.context-map.v1+json");

@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .decoders(decoders ->
            decoders.add(new Jackson2JsonDecoder()))
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                MAP_MIME,
                new ParameterizedTypeReference<Map<String, String>>() {},
                (values, output) -> {
                    output.put("tenantId", values.get("tenantId"));
                    output.put("locale", values.get("locale"));
                    output.put("traceId", values.get("traceId"));
                }
            );
        })
        .build();
}
~~~

The mapper lets you control the names and number of output headers. Avoid dumping an entire unvalidated map into message headers when only a few fields are needed. Pick the values the handler actually uses and validate them before business processing.

## 10. Handling Unsupported Metadata Types

A metadata type can lack support at several levels. Identify the exact cause before fixing it.

| Situation | Cause | Resolution |
|---|---|---|
| Cannot encode object when sending | No Encoder matches the type/MIME type | Register an Encoder or switch to a supported type |
| Cannot decode metadata when receiving | No compatible Decoder | Register a Decoder for the MIME type |
| Decodes, but handler sees no header | `metadataToExtract` not registered or mapper did not put key in output map | Configure `MetadataExtractorRegistry` |
| Generic type loses information | Using `Class` for a type-erased generic | Use `ParameterizedTypeReference` |
| MIME type unsupported by peer | Both sides disagree on contract | Align MIME type, version, and codec |
| Single metadata blob received when code expects composite entries | Wrong metadata organization | Use composite metadata or an extractor for a single envelope |

Do not treat an arbitrary Java object as automatically serializable metadata. Spring must find a matching Encoder by data type and MIME type. On the receiving side, the decoder must be able to produce the type requested by `MetadataExtractor`.

Distinguish two cases: an unregistered MIME type is normally not mapped into an application header by `DefaultMetadataExtractor`; a registered MIME type without a compatible Decoder cannot be decoded into the target type and extraction may fail with an error. Check both registration and the decoder list when troubleshooting.

### Using simple types as a fallback

If you cannot yet register a codec for a complex type, you can represent metadata as `String` or `byte[]` with an agreed MIME type:

~~~java
String compactContext =
    "tenant=acme;locale=vi-VN";

Mono<OrderView> response = requester
    .route("orders.find")
    .metadata(compactContext, MimeTypeUtils.TEXT_PLAIN)
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

This uses the basic `String` codec, but the server still must register extraction for the `text/plain` entry so the handler receives the header:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .metadataExtractorRegistry(registry ->
        registry.metadataToExtract(
            MimeTypeUtils.TEXT_PLAIN,
            String.class,
            "compactContext"))
    .build();
~~~

The handler receives the `String` via `@Header("compactContext")` and parses and validates the format itself. Avoid creating ambiguous string formats by arbitrarily concatenating fields that might contain delimiters. If using text, define a clear grammar or use JSON/CBOR with an appropriate codec.

For binary data, `byte[]` or `ByteBuffer` with a dedicated MIME type can be used. Specify byte order, encoding, schema version, and size limits.

## 11. Single Metadata Without Composite

Some peers may not support composite metadata, or the application may choose a single metadata envelope. In that case, all metadata is decoded under a single MIME type.

For example, the server receives a JSON map as single metadata. You can register a mapper in `RSocketStrategies` configuration as follows:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder()))
    .metadataExtractorRegistry(registry -> {
        registry.metadataToExtract(
            MimeType.valueOf(
                "application/vnd.acme.metadata.v1+json"),
            new ParameterizedTypeReference<Map<String, String>>() {},
            (values, output) -> {
                output.put("tenantId", values.get("tenantId"));
                output.put("locale", values.get("locale"));
            }
        );
    })
    .build();
~~~

In this model, the extractor decodes a single JSON block and the mapper decides which headers are created. This is appropriate when the peer sends a single envelope instead of multiple composite entries.

When routing and multiple independent metadata entries are needed, composite metadata is usually simpler because routing, tracing, and context can use separate MIME types. When switching to single metadata, you must design how the route and auxiliary values are carried together inside the envelope under your own contract.

## 12. Writing a Custom MetadataExtractor When the Format Is Special

If metadata uses a proprietary format or requires decoding rules that cannot be expressed by a standard Decoder and mapper, you can implement a custom `MetadataExtractor`.

`MetadataExtractor` receives the `Payload` and the connection's metadata MIME type, and returns a map of decoded values. The route key must be placed under `MetadataExtractor.ROUTE_KEY` if the extractor handles routing metadata itself; omitting the route prevents Spring from finding the matching handler.

Skeleton implementation example:

~~~java
public final class AcmeMetadataExtractor
        implements MetadataExtractor {

    @Override
    public Map<String, Object> extract(
            Payload payload,
            MimeType metadataMimeType) {

        Map<String, Object> values = new HashMap<>();

        // Decode metadata according to the agreed format.
        // If a route is present, put it into MetadataExtractor.ROUTE_KEY.
        // Store other values under stable keys.

        return values;
    }
}
~~~

Then configure the extractor:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .metadataExtractor(new AcmeMetadataExtractor())
    .build();
~~~

Only implement a custom extractor when MIME type registration, decoders, and mappers cannot meet the requirement. A custom extractor must properly parse composite metadata if the application uses that format; never treat all bytes of composite metadata as a single string or single JSON document.

## 13. Validation, Security, and Metadata Versioning

Metadata can affect tenant, tracing, routing, or security, so it must be treated as untrusted input.

Principles:

- Verify required metadata is present and of the right type.
- Bound the size of metadata and individual fields.
- Validate tenant/locale/trace IDs against defined formats.
- Do not trust client-asserted tenant IDs or user IDs without authentication.
- Do not log access tokens, secrets, or sensitive personal data.
- Only extract MIME types the application explicitly supports.
- Include a version in the MIME type or envelope when the schema changes.
- Define how unknown fields, missing fields, and incompatible versions are handled.

Authentication metadata should use Spring Security/RSocket Security mechanisms. Successfully decoding metadata into an `Authentication` or `RequestContext` object does not prove the sender has permissions. Tokens/certificates must be authenticated and access checked against routes, tenants, and resources.

When changing schemas, prefer adding optional fields with clear defaults. If changing the type or meaning of an existing field, release a new MIME type version or maintain compatibility mechanisms during the transition period.

## 14. Testing Custom Metadata

Test both encoders/decoders and the path through RSocket:

1. Encoder converts `RequestContext` into bytes under `CONTEXT_MIME`.
2. Decoder reconstructs `RequestContext` from metadata bytes.
3. `MetadataExtractor` registers key `requestContext`.
4. Handler receives the expected value via `@Header`.
5. Missing metadata is handled per contract.
6. Unsupported MIME types are detected and reported clearly.
7. Fields with wrong types or invalid formats are rejected by validation.
8. Composite metadata with route and custom entries is decoded properly.
9. Single metadata applies the mapper properly to the envelope.
10. Cancellation/transport errors do not leak buffers or resources.

Codecs can be tested individually with `ObjectMapper` or `Encoder`/`Decoder` APIs, followed by integration tests with a real RSocket client/server. Mapper unit tests alone are insufficient to verify that composite metadata is framed and split properly over the transport.

## 15. Metadata Design Checklist

| Question | Decision required |
|---|---|
| Is this information truly metadata? | Distinguish from business data |
| What is the MIME type? | Clear, versioned name |
| Use composite or single metadata? | Agreed between both peers |
| Which Java type is sent? | DTO/primitive/binary with schema |
| Which Encoder serializes it? | Registered per MIME type |
| Which Decoder deserializes it? | Registered per MIME type |
| Which key does `MetadataExtractor` produce? | Stable header name |
| How does the handler receive it? | `@Header` or `@Headers` |
| How are unsupported types handled? | Add codec or schema-defined fallback |
| Who authenticates the value? | Server-side security and authorization |
| How are resources bounded? | Size limits and validation |
| How does the schema evolve? | Versioning and compatibility |

## 16. Conclusion

Spring RSocket supports standard and custom metadata via MIME types, Encoders, Decoders, and `MetadataExtractor`. Composite metadata allows multiple independent entries to coexist, each with its own MIME type. `DefaultMetadataExtractor` recognizes routing metadata, while custom metadata must be registered via `MetadataExtractorRegistry.metadataToExtract(...)`.

When sending custom metadata, `RSocketRequester` needs a compatible Encoder. When receiving, `RSocketStrategies` needs a Decoder and extractor to map values to keys that handlers can read with `@Header` or `@Headers`. If a type is unsupported, register a codec or use a simple representation with an explicit MIME type and schema. Only implement a custom `MetadataExtractor` when a special format truly requires it.

Good metadata design keeps data focused on business logic, metadata focused on context, and ensures both peers understand the same contract. Combine versioning, validation, size limits, and security so metadata does not become a source of decode errors or trust vulnerabilities in real-time systems.

References:
- [Spring Framework Reference – RSocket and MetadataExtractor](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework Javadoc – MetadataExtractorRegistry](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/MetadataExtractorRegistry.html)
- [Spring Framework Javadoc – RSocketStrategies.Builder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.Builder.html)
