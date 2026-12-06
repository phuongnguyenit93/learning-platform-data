# Passing Extracted Metadata into @Header Parameters

An RSocket payload has two independent parts: `data` holds the business content, and `metadata` carries information describing or controlling the request. In Spring RSocket, metadata can be decoded into named values and passed directly into `@Header` parameters of `@MessageMapping` methods.

To enable this, the application must register the MIME type and decoder for each custom metadata type. `MetadataExtractor` converts metadata bytes into name-value pairs; `@Header` retrieves a single value by name, while `@Headers` receives all extracted values.

## 1. Data and Metadata Serve Different Roles

An RSocket request can carry:

- **Data:** business content such as `CreateOrder`, `SensorReading`, or a control command.
- **Metadata:** route, tenant context, tracing context, authentication information, or attributes needed to process the request.

Data MIME type and metadata MIME type are declared during `SETUP`. With composite metadata, a request can carry multiple independent metadata entries, each with its own MIME type.

Example of an order creation request:

```text
RSocket request
  data:
    { "orderId": "ORD-2026-018", "amount": 125000 }

  composite metadata:
    message/x.rsocket.routing.v0
      orders.create
    application/vnd.acme.tenant+json
      { "tenantId": "tenant-42", "region": "ap-southeast-1" }
    application/vnd.acme.trace+json
      { "traceId": "trace-9f21" }
```

Spring uses routing metadata to locate `@MessageMapping`. The remaining custom metadata entries can be decoded into Java objects and passed to the handler as headers.

Do not merge metadata into business DTOs solely to pass tenant or trace details. Separating the two sections keeps data aligned with the business schema while metadata holds request context.

## 2. What Does MetadataExtractor Do?

`MetadataExtractor` takes serialized metadata and converts it into a map of name-value pairs. After extraction, Spring can provide these values to handlers via `@Header` or `@Headers`.

`DefaultMetadataExtractor` provides built-in support for routing metadata with MIME type `message/x.rsocket.routing.v0`. The route is decoded into a `String` and stored under the `route` key.

For custom metadata, you need to register:

1. The entry's MIME type.
2. The target Java type for the decoder to instantiate.
3. The key name the handler will use.

For example, the `application/vnd.acme.tenant+json` entry is decoded into `TenantMetadata` and stored under key `tenant`. The handler can then declare `@Header("tenant") TenantMetadata tenant`.

## 3. Declaring Models and MIME Types for Metadata

Create records describing metadata:

```java
public record TenantMetadata(
        String tenantId,
        String region
) {}

public record TraceMetadata(
        String traceId
) {}
```

Define stable MIME types for both client and server to share:

```java
public final class RSocketMetadataTypes {

    public static final MimeType TENANT = MimeType.valueOf(
            "application/vnd.acme.tenant+json");

    public static final MimeType TRACE = MimeType.valueOf(
            "application/vnd.acme.trace+json");

    private RSocketMetadataTypes() {}
}
```

MIME types should reflect the format and purpose of the metadata. When changing structures, manage version compatibility or add a new MIME type according to the agreed contract.

## 4. Registering Decoders and metadataToExtract

In Spring, configure `RSocketStrategies` to include a JSON decoder and register each metadata entry with `metadataExtractorRegistry`:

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
                            RSocketMetadataTypes.TENANT,
                            TenantMetadata.class,
                            "tenant");

                    registry.metadataToExtract(
                            RSocketMetadataTypes.TRACE,
                            TraceMetadata.class,
                            "trace");
                })
                .build();
    }
}
```

The `metadataToExtract(mimeType, targetClass, name)` call means:

- When encountering a metadata entry with the registered MIME type, use a matching decoder to instantiate `targetClass`.
- Place the decoded object into the metadata map under key `name`.
- The handler accesses that object via `@Header(name)`.

In the example, the extracted map conceptually looks like:

```text
route  -> "orders.create"
tenant -> TenantMetadata(tenantId="tenant-42", region="ap-southeast-1")
trace  -> TraceMetadata(traceId="trace-9f21")
```

Server-side `RSocketMessageHandler` must use the same `RSocketStrategies`:

```java
@Bean
RSocketMessageHandler rsocketMessageHandler(RSocketStrategies strategies) {
    RSocketMessageHandler handler = new RSocketMessageHandler();
    handler.setRSocketStrategies(strategies);
    return handler;
}
```

If Spring Boot already auto-configures `RSocketStrategies`, you can extend the existing configuration by registering the appropriate metadata extractors. Avoid creating two separate strategy sets where client/server decoders or MIME types are out of sync.

## 5. Sending Metadata from RSocketRequester

On the requester side, add metadata entries with `.metadata(value, mimeType)`. With default composite metadata, multiple entries can be added to the same request:

```java
Mono<OrderAccepted> response = requester
        .route("orders.create")
        .metadata(
                new TenantMetadata("tenant-42", "ap-southeast-1"),
                RSocketMetadataTypes.TENANT)
        .metadata(
                new TraceMetadata("trace-9f21"),
                RSocketMetadataTypes.TRACE)
        .data(new CreateOrder("ORD-2026-018", new BigDecimal("125000")))
        .retrieveMono(OrderAccepted.class);
```

To encode metadata objects, the client also needs a matching encoder in `RSocketStrategies`. For instance, the JSON encoder registered earlier supports serializing the two metadata records.

The route is set via `.route(...)`; Spring generates the corresponding routing metadata. Do not manually create an extra JSON entry just to duplicate the route if the application already uses standard routing metadata.

## 6. Injecting Metadata into @Header Parameters

After metadata is extracted, the handler retrieves a single entry using `@Header`:

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.create")
    public Mono<OrderAccepted> create(
            @Payload CreateOrder command,
            @Header("tenant") TenantMetadata tenant,
            @Header(name = "trace", required = false) TraceMetadata trace) {

        return orderService.create(command, tenant, trace);
    }
}
```

Here:

- `@Payload` receives the business DTO decoded from the data section.
- `@Header("tenant")` receives the `TenantMetadata` object created by `MetadataExtractor` under key `tenant`.
- `@Header(name = "trace", required = false)` receives `TraceMetadata` if present; if the entry was not sent, the parameter can be `null`.

The name inside `@Header` must match the exact key passed to `metadataToExtract`. If the key was registered as `tenantContext` but the handler reads `@Header("tenant")`, Spring cannot find the value under that name.

When metadata is required, leave `required` at its default `true` or explicitly specify `required = true`. When metadata is optional, use `required = false` and handle the `null` case in code.

## 7. Receiving All Metadata with @Headers

If a handler needs multiple entries or wants to process metadata flexibly, it can receive a map using `@Headers`:

```java
@MessageMapping("orders.inspect")
Mono<OrderInspection> inspect(
        @Payload OrderQuery query,
        @Headers Map<String, Object> metadata) {

    TenantMetadata tenant = (TenantMetadata) metadata.get("tenant");
    TraceMetadata trace = (TraceMetadata) metadata.get("trace");

    return inspectionService.inspect(query, tenant, trace);
}
```

`@Headers Map<String, Object>` contains the values registered and decoded by the metadata extractor. It is not a map of raw bytes for the entire composite metadata. If a MIME type has not been registered, Spring does not automatically know how to convert that entry into a business object.

When you know the exact metadata needed, prefer typed `@Header` parameters. This keeps handler signatures readable, expresses dependencies clearly, and reduces manual casting. Use `@Headers` when the handler genuinely needs to process a dynamic set of keys or inspect multiple optional metadata entries.

## 8. Extracting JSON Metadata into a Map

Not every metadata entry requires a dedicated DTO. For JSON metadata with a flexible structure, you can register `Map<String, String>` using `ParameterizedTypeReference` and a function that copies decoded entries into the output map:

```java
MimeType CLIENT_CONTEXT = MimeType.valueOf(
        "application/vnd.acme.client-context+json");

RSocketStrategies strategies = RSocketStrategies.builder()
        .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
        .metadataExtractorRegistry(registry -> registry.metadataToExtract(
                CLIENT_CONTEXT,
                new ParameterizedTypeReference<Map<String, String>>() {},
                (decoded, output) -> output.putAll(decoded)))
        .build();
```

Suppose the metadata looks like:

```json
{
  "locale": "vi-VN",
  "clientVersion": "2.4.1"
}
```

After extraction, the handler can read the `locale` and `clientVersion` keys via `@Header` or `@Headers`:

```java
@MessageMapping("profile.summary")
Mono<ProfileSummary> summary(
        @Payload ProfileQuery query,
        @Header(name = "locale", required = false) String locale,
        @Header(name = "clientVersion", required = false) String clientVersion) {

    return profileService.summary(query, locale, clientVersion);
}
```

The `Map` approach is flexible but less type-safe than a DTO. If keys are an important part of the contract, use a record with explicit fields so the compiler and validation can help check them.

## 9. Composite Metadata and Non-Composite Cases

Composite metadata allows a payload to contain multiple independent entries, each with its own MIME type. This is a convenient way to combine routing, tenant context, tracing, or authentication metadata in a single request.

However, a requester might not support composite metadata or an application might choose a single metadata format. In that case, `DefaultMetadataExtractor` may need custom logic to map the decoded object into the output map. For example, a single JSON entry may hold multiple keys, and a callback extracts the required keys into the output map.

Do not assume a metadata extractor can read every MIME type. Each custom format needs a corresponding decoder and explicit registration. Client and server must agree on both entry serialization and MIME type.

## 10. Metadata Does Not Replace Authentication and Authorization

Metadata sent by the requester is still untrusted input. Having Spring decode it into `TenantMetadata` does not prove that the requester actually belongs to that tenant.

Safety principles:

- Do not trust `tenantId`, `userId`, `role`, or `isAdmin` merely because they appear in metadata.
- Authenticate the requester using an appropriate RSocket security mechanism; obtain the authenticated principal from the security context.
- Cross-check tenant metadata against the authenticated identity and permissions on the server.
- Enforce resource access permissions in the service/domain layer, not only based on route or `@Header`.
- Do not log access tokens or secrets. If metadata contains a bearer token, let Spring Security or the authentication layer handle it; never treat a raw token string as a principal.
- Limit metadata size, string lengths, and entry counts to prevent excessive resource consumption.

For example, the service should verify the tenant context before creating an order:

```java
public Mono<OrderAccepted> create(
        CreateOrder command,
        TenantMetadata requestedTenant,
        TraceMetadata trace) {

    return currentPrincipal()
            .flatMap(principal -> tenantAccessService
                    .verifyTenant(principal, requestedTenant.tenantId()))
            .then(orderRepository.save(command))
            .map(order -> new OrderAccepted(
                    order.id(), trace != null ? trace.traceId() : null));
}
```

`currentPrincipal()` and `verifyTenant(...)` are illustrative application components. The key point is that metadata supplies the requested context; the server still independently verifies permissions before executing business operations.

## 11. Per-Request Metadata vs. Connection-Level Metadata

Not all metadata belongs to a specific request:

- **Request metadata:** accompanies a request, such as routing, tenant context, or trace context. Extracted values can be passed into `@Header` of `@MessageMapping`.
- **SETUP metadata:** sent when opening a connection, usable for initializing context or authenticating the connection via `@ConnectMapping`.
- **METADATA_PUSH:** connection-level metadata notification not tied to a specific request. Spring can handle this event type with `@ConnectMapping`.

`@ConnectMapping` handles `SETUP` and metadata push, whereas `@MessageMapping` handles regular requests. If a value remains stable for the entire session, consider putting it in setup/session context instead of repeating it on every request. If a value can change per request, send it in request metadata.

## 12. Testing Metadata Extraction

Tests must verify the entire chain: serialize -> transmit entry -> decode -> map key -> bind to handler parameter.

| Case | What to verify |
| --- | --- |
| Registered metadata MIME type | Decoder creates the right Java object |
| Registered key | `@Header` receives the right object by name |
| Optional metadata absent | Parameter with `required = false` receives `null` |
| Required metadata absent | Request fails at header resolution per contract |
| MIME type without decoder | Metadata is not decoded as declared object; error is clearly recorded |
| `@Headers` | Map contains extracted values under exact keys |
| Multiple composite entries | Tenant and trace are decoded independently |
| Malformed metadata | Request is rejected cleanly; handler does not use invalid data |
| Spoofed tenant | Service rejects when metadata does not match authenticated principal |
| Logging and tracing | Correlation/trace ID is logged properly; secrets do not appear |

Example testing a handler with metadata:

```java
StepVerifier.create(requester
        .route("orders.create")
        .metadata(new TenantMetadata("tenant-42", "ap-southeast-1"),
                RSocketMetadataTypes.TENANT)
        .metadata(new TraceMetadata("trace-9f21"),
                RSocketMetadataTypes.TRACE)
        .data(new CreateOrder("ORD-2026-018", new BigDecimal("125000")))
        .retrieveMono(OrderAccepted.class))
        .assertNext(result -> assertThat(result.status()).isEqualTo("ACCEPTED"))
        .verifyComplete();
```

This test assumes client and server already use the same MIME types, encoders/decoders, and metadata extractor. Beyond happy-path tests, omit required entries, send wrong MIME types, and use unauthorized tenants to test rejection paths.

## 13. Implementation Checklist

- [ ] Determine which metadata belongs to each request and which belongs to connection lifecycle.
- [ ] Use composite metadata when multiple entries with independent MIME types are needed.
- [ ] Define MIME types and schemas/versions for custom metadata.
- [ ] Register suitable encoders/decoders in `RSocketStrategies`.
- [ ] Register `metadataToExtract` with the right target type and key.
- [ ] Ensure `RSocketMessageHandler` uses strategies with the configured extractor.
- [ ] Use `@Header("key")` for specific values; use `@Headers` when a metadata map is needed.
- [ ] Mark optional metadata with `required = false` and handle null.
- [ ] Do not confuse default routing metadata with custom business metadata.
- [ ] Authenticate the principal and authorize independently of client-supplied metadata values.
- [ ] Limit metadata size and avoid logging secrets.
- [ ] Test MIME types, key mapping, missing entries, composite entries, and spoofed tenants.

`@Header` can only receive metadata after `MetadataExtractor` has decoded it and placed the value into the map by key. When the right MIME type, decoder, and key name are registered, handlers can receive metadata as strongly typed Java parameters. Treat metadata as request context, keep schemas stable, and always verify any identity- or access-related information on the server side.

## References

- [Spring Framework — RSocket and MetadataExtractor](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — `MetadataExtractor`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/MetadataExtractor.html)
- [Spring Framework — `DefaultMetadataExtractor`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/DefaultMetadataExtractor.html)
- [Spring Framework — `@Header`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/Header.html)
- [Spring Framework — `@Headers`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/Headers.html)
