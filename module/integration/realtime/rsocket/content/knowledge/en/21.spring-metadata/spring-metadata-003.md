# Extracting Metadata with `MetadataExtractor` and `metadataToExtract`

In Spring RSocket, metadata travels alongside the payload to provide routing, authentication, tracing, or business context. The receiver needs to convert the metadata byte region into values that Java handlers can use. `MetadataExtractor` handles that extraction; `metadataToExtract(...)` registers how to decode a metadata MIME type into a Java type and place the result into a named message header.

With this configuration, handlers can receive metadata via `@Header` or read all message headers without having to manually parse `ByteBuf` or Composite Metadata inside every method. Data payload and metadata remain two separate sources: the payload contains business content, while metadata provides supplementary information for the interaction.

## 1. Metadata in Spring RSocket

An RSocket `Payload` has two independent parts:

| Component | Purpose | Example |
|---|---|---|
| Data | Main content of the request/response. | `OrderQuery`, `DeviceCommand`, JSON, or CBOR. |
| Metadata | Information describing or controlling the interaction. | Route, trace context, tenant, authentication. |

Spring processes data using message codecs and processes metadata using the metadata extraction mechanism. If metadata is sent as Composite Metadata, a payload can carry multiple entries, each with its own MIME type and content. For example, a request can contain routing metadata together with custom trace metadata.

```text
RSocket Payload
┌──────────────────────────┬──────────────────────────────────────────┐
│ Data                     │ Metadata                                 │
│ OrderQuery JSON          │ Composite Metadata                       │
│                          │ ├─ routing MIME -> orders.42.summary      │
│                          │ └─ trace MIME   -> { traceId: "t-123" }   │
└──────────────────────────┴──────────────────────────────────────────┘
```

The MIME type indicates how to interpret the bytes. It does not convert bytes into a Java object by itself; that requires a matching decoder. Therefore, sender and receiver must agree on the MIME type, data structure, and codec.

## 2. What Does `MetadataExtractor` Do?

`org.springframework.messaging.rsocket.MetadataExtractor` is the abstraction used to convert metadata in an RSocket payload into a map of message headers. Spring invokes the extractor during message processing before resolving handler parameters.

High-level processing flow:

1. The requester builds a payload and attaches metadata, usually via `RSocketRequester.metadata(...)`.
2. RSocket transmits metadata alongside the request to the responder.
3. Spring receives the payload and identifies the connection's metadata MIME type.
4. `MetadataExtractor` reads single metadata or entries inside Composite Metadata.
5. For registered MIME types, the extractor uses a suitable decoder to create Java objects.
6. Values are placed into message headers under the configured names.
7. The handler accesses values via `@Header`, `@Headers`, or corresponding argument resolution mechanisms.

`MetadataExtractor` separates metadata decoding from business logic. Handlers only need to declare the data type and header name they require.

## 3. `metadataToExtract(...)` Registers MIME Type Mappings

The `metadataToExtract(...)` API is called on the `RSocketStrategies` registry to declare three pieces of information:

- **MIME type:** the kind of metadata the application wants to recognize.
- **Target type:** the Java type the decoder will produce.
- **Header name:** the message header name used to access the decoded object in the handler.

Example of an application using a custom MIME type for trace context:

```java
private static final MimeType TRACE_MIME_TYPE =
    MimeType.valueOf("application/vnd.acme.trace-context+json");

@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .metadataExtractorRegistry(registry -> registry.metadataToExtract(
            TRACE_MIME_TYPE,
            TraceContext.class,
            "traceContext"))
        .build();
}
```

When a metadata entry has MIME type `application/vnd.acme.trace-context+json`, Spring decodes its content into `TraceContext` and places the object into the `traceContext` header.

The header name is chosen by the application. It does not have to match the MIME type or the route name. Choose clear, consistent names between the extractor configuration and handlers.

## 4. Configuring a Decoder for Custom Metadata

Registering `metadataToExtract(...)` tells Spring the MIME type, target type, and header name. To decode JSON into an object, `RSocketStrategies` also needs a decoder that supports that MIME type.

```java
@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
        .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
        .metadataExtractorRegistry(registry -> registry.metadataToExtract(
            TRACE_MIME_TYPE,
            TraceContext.class,
            "traceContext"))
        .build();
}
```

The Jackson JSON classes in the example belong to Spring codecs. In a real application, inspect already-configured default codecs to avoid duplicate registrations or unintended priority changes. The decoder must support the MIME type actually used by the sender; otherwise, the extractor cannot turn the metadata into `TraceContext` as expected.

On the requester side, the corresponding encoder must serialize the same metadata type:

```java
Mono<OrderSummary> summary = requester
    .route("orders.{orderId}.summary", orderId)
    .metadata(new TraceContext("t-123", "checkout"), TRACE_MIME_TYPE)
    .data(new OrderQuery(true))
    .retrieveMono(OrderSummary.class);
```

Requester and responder can have separate `RSocketStrategies` configurations, but the metadata MIME type and schema must be compatible. Configuring a decoder on the server does not automatically add an encoder to the client, and vice versa.

## 5. Reading Metadata in Handlers with `@Header`

Once the extractor puts the object into the `traceContext` header, a handler can declare a `@Header` parameter with that exact name:

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.{orderId}.summary")
    public Mono<OrderSummary> summary(
            @DestinationVariable("orderId") UUID orderId,
            @Header("traceContext") TraceContext traceContext,
            @Payload OrderQuery query) {

        return orderService.findSummary(orderId, query, traceContext);
    }
}
```

In this method:

- `orderId` comes from routing metadata and is extracted from the route template.
- `traceContext` comes from custom metadata decoded by `MetadataExtractor`.
- `query` comes from the data payload and is converted by a message codec.

These three data sources play distinct roles. Do not use `@DestinationVariable` to read custom metadata, and do not use `@Header` instead of the data payload.

If the header is optional, you can declare `required = false`:

```java
@Header(name = "traceContext", required = false)
TraceContext traceContext
```

When metadata is required for business logic, keep the requirement explicit and return an appropriate error if missing. Do not assume every peer sends custom metadata simply because an extractor has been registered.

## 6. Reading Multiple Metadata Headers with `@Headers`

If a handler needs to inspect multiple extracted metadata values, it can accept the headers map:

```java
@MessageMapping("orders.{orderId}.submit")
public Mono<SubmitResult> submit(
        @DestinationVariable("orderId") UUID orderId,
        @Headers Map<String, Object> headers,
        @Payload SubmitOrder command) {

    TraceContext trace = (TraceContext) headers.get("traceContext");
    String tenant = (String) headers.get("tenantId");

    return orderService.submit(orderId, tenant, command, trace);
}
```

The headers map is useful when a handler needs flexibility or wants to inspect multiple values. When only a specific metadata entry is needed, `@Header("name")` is usually clearer and more type-safe.

When using `Map<String, Object>`, check the presence and type of each value. Do not directly cast an optional header without verifying it, as a peer's request might omit that metadata or the extractor might produce a different type depending on configuration.

## 7. Composite Metadata and Multiple MIME Types

Composite Metadata allows a payload to carry multiple independent metadata entries. This is common when a request needs both routing metadata and custom metadata.

Requester example:

```java
Mono<OrderSummary> result = requester
    .route("orders.{orderId}.summary", orderId)
    .metadata(new TraceContext("t-123", "checkout"), TRACE_MIME_TYPE)
    .metadata(new TenantContext("tenant-7"), TENANT_MIME_TYPE)
    .data(new OrderQuery(true))
    .retrieveMono(OrderSummary.class);
```

Each `metadata(...)` call adds a metadata entry with its own MIME type. The server can register both mappings:

```java
@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                TRACE_MIME_TYPE, TraceContext.class, "traceContext");
            registry.metadataToExtract(
                TENANT_MIME_TYPE, TenantContext.class, "tenantContext");
        })
        .build();
}
```

The handler receives both objects:

```java
@MessageMapping("orders.{orderId}.summary")
public Mono<OrderSummary> summary(
        @DestinationVariable("orderId") UUID orderId,
        @Header("traceContext") TraceContext trace,
        @Header("tenantContext") TenantContext tenant,
        @Payload OrderQuery query) {

    return orderService.findSummary(orderId, tenant, query, trace);
}
```

To use multiple entries, the connection's metadata MIME type must support Composite Metadata and peers must agree on this configuration. If the connection's metadata MIME type is a single format, you cannot assume multiple Composite Metadata entries will be decoded properly.

## 8. Single Metadata vs. Composite Metadata

RSocket can use a single metadata MIME type for the entire metadata section, or use Composite Metadata to hold multiple entries. Distinguish the MIME type of the metadata section from the MIME type of each entry:

| Configuration | Meaning |
|---|---|
| Metadata MIME type is `application/json` | The entire metadata section is interpreted as a single JSON payload under that configuration. |
| Metadata MIME type is `message/x.rsocket.composite-metadata.v0` | The metadata section is a list of entries; each entry has its own MIME type. |
| An entry in Composite Metadata has a custom JSON MIME type | Only that entry's content is decoded by the corresponding decoder into an object. |

`metadataToExtract(...)` registers a mapping by the MIME type of the metadata to extract. If a MIME type appears as an entry inside Composite Metadata, the extractor can locate the matching entry and decode it per the mapping. If a peer sends a single metadata format, decoding depends on the negotiated single MIME type and extractor configuration.

Do not configure a server to expect Composite Metadata while the requester sends single metadata, or vice versa. Mismatches at this boundary often cause routes/headers to disappear or metadata decoders to fail to read the content.

## 9. Configuring RSocketStrategies for the Server

In Spring Messaging, `RSocketStrategies` brings together encoders, decoders, route matcher, and metadata extractor registry. The server uses these strategies when turning an RSocket payload into a message for a handler.

In a Spring application without auto-configuration, you can attach strategies to `RSocketMessageHandler`:

```java
@Configuration
public class RSocketMetadataConfiguration {

    @Bean
    RSocketStrategies rsocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
            .metadataExtractorRegistry(registry -> {
                registry.metadataToExtract(
                    TRACE_MIME_TYPE, TraceContext.class, "traceContext");
            })
            .build();
    }

    @Bean
    RSocketMessageHandler rSocketMessageHandler(RSocketStrategies strategies) {
        RSocketMessageHandler handler = new RSocketMessageHandler();
        handler.setRSocketStrategies(strategies);
        return handler;
    }
}
```

In Spring Boot, auto-configuration may create default `RSocketMessageHandler` and `RSocketStrategies` beans. In that case, customize strategies using the extension points of the Boot version in use or provide appropriate beans; do not register a second `RSocketMessageHandler` if auto-configuration already owns the server handler.

The goal is for the server handler to use the declared decoder and metadata extraction registry. Requester/client configuration also needs the matching encoder to produce metadata conforming to the same schema.

## 10. Using metadataToExtract with Generic Types

Metadata can be a generic structure, such as a list of permissions or a list of tags. When the target type has generic parameters, use `ParameterizedTypeReference` to preserve type information at runtime:

```java
private static final MimeType TAGS_MIME_TYPE =
    MimeType.valueOf("application/vnd.acme.tags+json");

@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .metadataExtractorRegistry(registry -> registry.metadataToExtract(
            TAGS_MIME_TYPE,
            new ParameterizedTypeReference<List<String>>() {},
            "tags"))
        .build();
}
```

The handler can accept:

```java
@MessageMapping("devices.{deviceId}.status")
public Mono<DeviceStatus> status(
        @DestinationVariable("deviceId") UUID deviceId,
        @Header("tags") List<String> tags) {
    return deviceService.getStatus(deviceId, tags);
}
```

If you only pass `List.class`, the `String` element type information can be lost during decoding. Use `ParameterizedTypeReference` whenever generic types are part of the metadata contract.

## 11. Route Metadata and Custom Metadata Are Not the Same

Spring RSocket has dedicated handling for routing metadata. The route is used to locate the `@MessageMapping` handler, after which route variables can be bound using `@DestinationVariable`.

Custom metadata such as trace context, tenant context, or application data needs its own MIME type and decoder/extractor if you want to receive Java objects. Do not register a custom mapping sharing the routing MIME type for a different kind of metadata.

| Need | Spring mechanism |
|---|---|
| Select handler by route | `@MessageMapping` and routing metadata |
| Extract `{orderId}` from route template | `@DestinationVariable("orderId")` |
| Decode custom metadata into an object | `MetadataExtractor` and `metadataToExtract(...)` |
| Read decoded metadata object | `@Header("headerName")` |
| Read multiple headers | `@Headers Map<String, Object>` |
| Decode data payload into a DTO | Message codec and `@Payload` |

Keeping these mechanisms separate makes handlers easier to understand and reduces bugs caused by mistaking metadata for data or routes.

## 12. Handling Missing Metadata, Wrong MIME Types, or Wrong Schemas

A request may lack custom metadata, use an unregistered MIME type, or send content that does not match the schema. The application should define the desired behavior for each case:

- **Optional metadata:** handler accepts an optional header and uses an appropriate default.
- **Required metadata:** reject the request if missing or invalid.
- **Unsupported MIME type:** do not force decoding with an incompatible decoder; return a clear error or ignore according to agreed policy.
- **Incompatible schema:** version metadata or support multiple schemas during a transition period.

Example checking metadata before calling a service:

```java
@MessageMapping("orders.{orderId}.submit")
public Mono<SubmitResult> submit(
        @DestinationVariable("orderId") UUID orderId,
        @Header(name = "tenantContext", required = false) TenantContext tenant,
        @Payload SubmitOrder command) {

    if (tenant == null) {
        return Mono.error(new IllegalArgumentException(
            "tenantContext metadata is required"));
    }

    return orderService.submit(orderId, tenant, command);
}
```

If metadata represents a tenant or principal, do not treat the client-sent value as proof of authentication. Verify it against a trusted security context and confirm the caller has permission to access the corresponding resource.

## 13. Versioning Custom Metadata

Metadata schemas can evolve over time. If sender and receiver deploy different versions, changing fields or data types can cause decoders to fail or create objects with the wrong semantics.

Ways to manage this:

1. Use explicitly versioned MIME types, e.g., `application/vnd.acme.trace-context.v1+json`.
2. Make backward-compatible changes first: add optional fields, preserve the meaning of existing fields.
3. For breaking changes, release a new MIME type/version and register both in parallel during migration.
4. Do not reuse the same MIME type for two incompatible schemas.
5. Test combinations of requester/responder versions that the system actually supports.

Example registering two versions:

```java
registry.metadataToExtract(
    MimeType.valueOf("application/vnd.acme.trace-context.v1+json"),
    TraceContextV1.class,
    "traceContextV1");

registry.metadataToExtract(
    MimeType.valueOf("application/vnd.acme.trace-context.v2+json"),
    TraceContextV2.class,
    "traceContextV2");
```

If both versions are supported simultaneously, the handler or an adapter layer can normalize them into a single internal model.

## 14. Testing MetadataExtractor

Tests should go through RSocket message handling to verify the entire path: requester encodes metadata, transport carries payload, extractor decodes metadata, and handler receives the expected header.

Cases to include:

1. Send custom metadata with the right MIME type and verify the handler receives the right object.
2. Send multiple Composite Metadata entries and verify each header is mapped separately.
3. Omit metadata and verify optional/required behavior.
4. Send an unregistered MIME type and verify the handling policy.
5. Send schema-invalid JSON or undecodable bytes and verify the error.
6. Verify `ParameterizedTypeReference` preserves generic element types.
7. Verify routing metadata is still used to select the handler and not confused with custom metadata.
8. Verify requester and responder use compatible MIME types/codecs.

Example testing a handler receiving metadata:

```java
StepVerifier.create(
        requester.route("orders.{orderId}.summary", orderId)
            .metadata(new TraceContext("t-123", "checkout"), TRACE_MIME_TYPE)
            .data(new OrderQuery(true))
            .retrieveMono(OrderSummary.class))
    .expectNextMatches(summary -> summary.orderId().equals(orderId))
    .verifyComplete();
```

To verify the exact bound trace value, use a mock service or test probe that records the arguments passed from the handler to the service. Checking only the response is insufficient if the response does not reflect the received metadata.

## 15. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Registering `metadataToExtract` but forgetting the decoder | Spring knows the mapping but lacks a matching codec to construct the target object. | Configure a decoder supporting that MIME type in `RSocketStrategies`. |
| Requester and responder use different MIME types | Extractor cannot find a matching mapping. | Share MIME type constants and run two-sided contract tests. |
| Confusing header name with MIME type | Handler reads the wrong key from message headers. | Use the exact header name passed to `metadataToExtract`. |
| Using `@DestinationVariable` to read custom metadata | Route variables and metadata entries come from different sources. | Use `@Header` after extractor mapping. |
| Sending multiple entries when connection does not use Composite Metadata | Metadata decoder cannot split entries as expected. | Align connection metadata MIME type and use Composite Metadata. |
| Using `List.class` for generic metadata | Element type information is lost. | Use `ParameterizedTypeReference<List<T>>`. |
| Treating client-sent tenant metadata as an authenticated identity | Client can spoof metadata values. | Verify against principal/security context and authorize on the server. |
| Changing schema while keeping the same MIME type | Two versions may decode the same bytes with different meanings. | Version the MIME type or preserve backward compatibility. |
| Parsing raw metadata in every handler | Duplicated parsing logic and coupling to wire format details. | Centralize decoding in `MetadataExtractor`. |

## References

- [Spring Framework — RSocket Metadata](https://docs.spring.io/spring-framework/reference/rsocket.html#rsocket-metadata) — metadata extraction, `RSocketStrategies`, and Composite Metadata.
- [Spring Framework Javadoc — MetadataExtractor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/MetadataExtractor.html) — contract for extracting metadata into message headers.
- [Spring Framework Javadoc — DefaultMetadataExtractor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/DefaultMetadataExtractor.html) — default extractor and mapping configuration.
- [Spring Framework Javadoc — RSocketStrategies](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.html) — codec and metadata extractor registry configuration.

## Conclusion

`MetadataExtractor` converts RSocket payload metadata into message headers usable by Spring handlers. `metadataToExtract(...)` registers the MIME type, target Java type, and header name; a corresponding decoder must be present in `RSocketStrategies`. The requester sends metadata with the same MIME type, and the handler receives the decoded object via `@Header` or the `@Headers` map. When using Composite Metadata, each entry has its own MIME type and the connection must be configured compatibly. Separating metadata extraction from handler logic, versioning schemas, and verifying metadata against the security context keeps Spring RSocket applications extensible, secure, and compatible across versions.
