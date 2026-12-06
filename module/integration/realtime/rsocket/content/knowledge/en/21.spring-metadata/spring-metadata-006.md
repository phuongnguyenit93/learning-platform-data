# Sending Route, Authentication Info, and Correlation ID Together

## Lesson Objectives

An RSocket request often needs additional information beyond the business payload. The server needs to know which route will handle the request, how the sender is authenticated, and which trace or transaction the request belongs to. RSocket places this information in the **metadata** section of the payload.

In Spring, `RSocketRequester` provides APIs to specify a route and attach metadata. When using **composite metadata**, a single request can contain multiple independent metadata entries, each with its own MIME type.

After this lesson, you will be able to:

- Distinguish route metadata, composite metadata, and custom metadata.
- Explain the role of MIME types at the connection level and at each composite entry level.
- Use `route()` to route to a Spring handler.
- Attach an authentication token and correlation metadata to the same request.
- Configure encoders, decoders, and `MetadataExtractor`.
- Read custom metadata with `@Header` in handlers.
- Distinguish per-request metadata from connection `SETUP` metadata.
- Avoid confusing metadata with data payloads, HTTP headers, or authorization mechanisms.

## Where Does Metadata Live in a Request?

An RSocket message can contain two parts:

- **Data:** the business payload, such as order creation details or sensor measurements.
- **Metadata:** information that describes or controls payload processing, such as route, authentication info, correlation ID, or tracing context.

Data and metadata have their own MIME types. The data and metadata MIME types are declared during `SETUP` and apply to the connection. When using composite metadata, each entry inside also has its own MIME type.

Example of an order creation request:

- Data: `CreateOrder` containing product SKU and quantity.
- Route metadata: `orders.create` to select the handler.
- Authentication metadata: bearer token for the server to authenticate the caller.
- Custom correlation metadata: correlation ID to link logs and traces.

High-level diagram:

~~~mermaid
flowchart TD
    R[REQUEST_RESPONSE frame] --> P[RSocket Payload]
    P --> D[Data: CreateOrder]
    P --> M[Metadata]
    M --> C[Composite metadata]
    C --> RT[Routing entry: orders.create]
    C --> AU[Authentication entry: bearer token]
    C --> TR[Custom entry: correlation ID]
~~~

Metadata does not replace Data. Do not stuff entire business objects into metadata just because Spring offers a `metadata()` API. Data is for content that the handler processes; metadata is for routing, authentication, tracing, and request context.

## Route Metadata: Selecting the Target Handler

A route is the logical address a requester uses to select a responder. In Spring, the route typically matches the value of `@MessageMapping`.

Server example:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record CreateOrder(String sku, int quantity) {}
record OrderResult(String orderId, String status) {}

@Controller
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.create")
    Mono<OrderResult> create(CreateOrder request) {
        return orderService.create(request);
    }
}
~~~

Client selects the handler with `route()`:

~~~java
Mono<OrderResult> result = requester
    .route("orders.create")
    .data(new CreateOrder("SKU-42", 2))
    .retrieveMono(OrderResult.class);
~~~

`route("orders.create")` creates routing metadata in the standard RSocket format. The MIME type of routing metadata is:

```text
message/x.rsocket.routing.v0
```

In composite metadata, the route is an entry with this MIME type whose content is the route string. Spring encodes the route automatically when `route()` is called; normally there is no need to build a `ByteBuf` or assemble metadata manually.

Routes only serve routing. Knowing the route `orders.create` does not mean the client is permitted to create orders. The server must still authenticate the identity and check authorization for the corresponding operation.

### Route templates and variables

Spring supports routes with variables:

~~~java
Mono<OrderResult> result = requester
    .route("orders.{operation}", "create")
    .data(new CreateOrder("SKU-42", 2))
    .retrieveMono(OrderResult.class);
~~~

The server can map the pattern:

~~~java
import org.springframework.messaging.handler.annotation.DestinationVariable;

@MessageMapping("orders.{operation}")
Mono<OrderResult> handle(
        @DestinationVariable("operation") String operation,
        CreateOrder request) {
    return orderService.execute(operation, request);
}
~~~

With route templates, Spring formats variables into strings. If a variable value contains a dot, the Spring requester escapes the dot to avoid altering boundaries between route segments. Use structured routes and avoid arbitrarily concatenating unvalidated strings.

## Composite Metadata: Multiple Metadata Items in One Request

Composite metadata is the standard RSocket metadata format that lets multiple independent entries be combined into a single metadata section. Each entry has its own MIME type and content.

The MIME type of the entire composite metadata section is:

```text
message/x.rsocket.composite-metadata.v0
```

Example entries in a request:

| Entry | MIME type | Content |
|---|---|---|
| Route | `message/x.rsocket.routing.v0` | `orders.create` |
| Authentication | `message/x.rsocket.authentication.v0` | Bearer token per the RSocket authentication extension |
| Correlation | `application/vnd.acme.correlation+json` | JSON containing correlation ID and tenant ID |

Composite metadata is not a giant JSON object holding all fields. It is a sequence of framed entries; each entry declares its own MIME type so the receiver knows how to interpret its content.

Conceptually:

~~~text
Composite metadata
├── Entry 1
│   ├── MIME: message/x.rsocket.routing.v0
│   └── Value: orders.create
├── Entry 2
│   ├── MIME: message/x.rsocket.authentication.v0
│   └── Value: bearer token
└── Entry 3
    ├── MIME: application/vnd.acme.correlation+json
    └── Value: {"correlationId":"...","tenantId":"..."}
~~~

Spring Framework chooses composite metadata by default for `RSocketRequester.Builder`. In that mode:

- `route(...)` adds a routing entry.
- `metadata(value, mimeType)` adds another entry.
- `metadata()` can be called multiple times to add different types of metadata.

This is the mechanism that lets route, authentication credentials, and correlation ID coexist in one request.

## Custom Metadata: Application-Defined Auxiliary Data

Custom metadata is metadata governed by an application-specific contract. Examples:

- Correlation ID or trace context.
- Tenant ID or partition information.
- Locale or contract version.
- Feature context or supplementary internal routing info.

Each custom metadata item should have a clear MIME type. For example:

```text
application/vnd.acme.correlation+json
```

The MIME type name should include the organization or application namespace, describe the format, and optionally indicate a version if the schema evolves. Avoid using a generic MIME type like `application/octet-stream` for unrelated metadata types, because the receiver will have difficulty choosing the right decoder.

Record example:

~~~java
record CorrelationMetadata(
    String correlationId,
    String tenantId
) {}
~~~

Client adds metadata:

~~~java
MimeType correlationMimeType =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.correlation+json"
    );

Mono<OrderResult> result = requester
    .route("orders.create")
    .metadata(
        new CorrelationMetadata("corr-8f31", "tenant-42"),
        correlationMimeType
    )
    .data(new CreateOrder("SKU-42", 2))
    .retrieveMono(OrderResult.class);
~~~

Custom metadata requires an encoder on the sender and a corresponding decoder on the receiver. Passing a Java object into `metadata()` alone does not make the peer understand that class. Both sides must agree on the MIME type, serialization format, and schema.

## Sending Route, Token, and Correlation ID Together

This is the combined scenario of the lesson. An order creation request can carry three metadata entries and one Data section:

1. Route `orders.create`.
2. Bearer token per the RSocket Authentication Metadata Extension.
3. Correlation metadata under an application-specific MIME type.
4. Data containing the order payload.

Client example:

~~~java
import io.rsocket.metadata.WellKnownMimeType;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

class OrderClient {

    private static final MimeType AUTH_MIME =
        MimeTypeUtils.parseMimeType(
            WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
        );

    private static final MimeType CORRELATION_MIME =
        MimeTypeUtils.parseMimeType(
            "application/vnd.acme.correlation+json"
        );

    private final RSocketRequester requester;

    OrderClient(RSocketRequester requester) {
        this.requester = requester;
    }

    Mono<OrderResult> create(
            String accessToken,
            String correlationId,
            String tenantId,
            CreateOrder command) {

        BearerTokenMetadata token =
            new BearerTokenMetadata(accessToken);
        CorrelationMetadata correlation =
            new CorrelationMetadata(correlationId, tenantId);

        return requester
            .route("orders.create")
            .metadata(token, AUTH_MIME)
            .metadata(correlation, CORRELATION_MIME)
            .data(command)
            .retrieveMono(OrderResult.class);
    }
}
~~~

In this example:

- `route()` creates routing metadata.
- `metadata(token, AUTH_MIME)` adds the authentication entry using the standard MIME type.
- `metadata(correlation, CORRELATION_MIME)` adds the application's custom metadata.
- `data(command)` encodes the business payload.
- `retrieveMono()` receives a single response.

Ensure `RSocketRequester` uses `RSocketStrategies` with an encoder for `CorrelationMetadata`. If using Spring Security to authenticate the bearer token, the server must also configure RSocket Security and an appropriate JWT decoder. Sending a token in metadata does not authenticate the token if the server has no verification mechanism configured.

## Configuring Encoder, Decoder, and MetadataExtractor

The sender needs an encoder to convert custom metadata objects into bytes. The receiver needs a decoder to decode bytes into Java types and a rule to place the decoded values into the metadata map.

Strategies configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;

@Configuration
class RSocketMetadataConfiguration {

    private static final MimeType CORRELATION_MIME =
        MimeTypeUtils.parseMimeType(
            "application/vnd.acme.correlation+json"
        );

    @Bean
    RSocketStrategies rsocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder())
            )
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder())
            )
            .metadataExtractorRegistry(registry ->
                registry.metadataToExtract(
                    CORRELATION_MIME,
                    CorrelationMetadata.class,
                    "correlation"
                )
            )
            .build();
    }
}
~~~

Here:

- Jackson encoder serializes `CorrelationMetadata` to JSON.
- Jackson decoder deserializes JSON into `CorrelationMetadata`.
- `metadataToExtract(..., "correlation")` registers the name handlers use to retrieve the metadata.
- The custom MIME type must match between sender and receiver.

`RSocketStrategies` handles both encoding/decoding and metadata extraction. In a Spring Boot application, you can declare a strategies bean so the requester builder and RSocket message handler share the same configuration. If configuring client and server in separate applications, maintain compatible MIME type and schema contracts.

On the client, pass the matching strategies into the builder before creating the requester:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .tcp("orders-service", 7000);
~~~

In a Spring Boot application, an auto-configured builder may already use the application's `RSocketStrategies` bean. When creating a builder manually, pass strategies explicitly so custom metadata has a matching encoder.

### How does MetadataExtractor handle routes?

`DefaultMetadataExtractor` provides built-in support for the routing MIME type:

```text
message/x.rsocket.routing.v0
```

It decodes the route into a `String` and stores it under the `route` key. Thus, when using `@MessageMapping`, Spring can route requests without you having to manually register a decoder for routes.

For other MIME types, register a decoder and metadata name as shown in the `metadataToExtract` example. If custom metadata is a JSON `Map` that needs to be split into multiple headers, use the overload accepting a mapper to place individual fields into the output map.

## Reading Custom Metadata in Handlers with @Header

Once the metadata extractor is registered with name `correlation`, the handler can receive the decoded metadata with `@Header`:

~~~java
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.create")
    Mono<OrderResult> create(
            @Payload CreateOrder command,
            @Header("correlation") CorrelationMetadata correlation) {

        return orderService.create(
            command,
            correlation.correlationId(),
            correlation.tenantId()
        );
    }
}
~~~

The route selects `@MessageMapping("orders.create")`. Custom correlation metadata is read via `@Header("correlation")` because that name matches the key registered in the extractor.

If a handler needs multiple metadata values, it can use `@Headers Map<String, Object>` to receive the extracted values. `@Header` does not automatically decode arbitrary MIME types; metadata must be registered with the extractor and have a matching decoder.

Authentication information is usually handled by Spring Security or an authentication interceptor. Do not treat a raw token string in the metadata map as a verified identity. After authentication, authorization must still check permissions on the route and business resources.

### Bearer tokens and Spring Security

Bearer tokens can use the RSocket authentication extension with MIME type `WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION`. Spring Security provides `BearerTokenMetadata` to represent tokens and supports JWT via `.jwt(...)` configuration together with a `ReactiveJwtDecoder`.

Server interceptor configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.rsocket.EnableRSocketSecurity;
import org.springframework.security.config.annotation.rsocket.RSocketSecurity;
import org.springframework.security.rsocket.core.PayloadSocketAcceptorInterceptor;

@Configuration
@EnableRSocketSecurity
class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(RSocketSecurity rsocket) {
        rsocket
            .authorizePayload(authorize -> authorize
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            )
            .jwt(Customizer.withDefaults());
        return rsocket.build();
    }
}
~~~

Spring Boot can auto-register the security interceptor when the appropriate RSocket Security dependencies are declared. The JWT decoder must still be configured for the system's trusted issuer or keys. For connections shared across multiple users, sending tokens per request allows authenticating each request's user; if a connection belongs to a single identity, authentication can happen during `SETUP`.

## Distinguishing Request Metadata from Connection Metadata

Not all metadata belongs to a specific request.

| API/frame | Scope | Purpose |
|---|---|---|
| `route(...)` | Request | Selects handler for the request |
| `metadata(value, mimeType)` | Request | Adds authentication, tracing, or context for that request |
| `setupMetadata(...)` | Connection setup | Sends metadata in `SETUP`, typically for session-scoped info |
| `@ConnectMapping` | Connection | Handles `SETUP` metadata and metadata push |
| `METADATA_PUSH` | Connection | Sends metadata notifications not tied to a specific request |

If a token remains stable for the entire connection lifetime, it can be sent in `SETUP` via `setupMetadata()`. The server handles `SETUP` data through `@ConnectMapping` or the appropriate security interceptor. If tokens change per request or each request has a different principal, use per-request metadata.

Metadata push is not a substitute for request routing or custom request metadata. It sends connection-level notifications not bound to a specific interaction.

Request metadata is typically carried in the opening frame of an interaction, such as `REQUEST_RESPONSE`, `REQUEST_STREAM`, `REQUEST_CHANNEL`, or `REQUEST_FNF`. For streams, the initial route and context do not need to be repeated in every subsequent payload. If each stream item needs its own correlation, include correlation in the item payload itself or use an appropriate tracing mechanism.

## What Happens If Composite Metadata Is Not Used?

`RSocketRequester.Builder.metadataMimeType(...)` configures the connection's metadata MIME type in `SETUP`.

By default, Spring uses:

```text
message/x.rsocket.composite-metadata.v0
```

If replaced with a different MIME type, Spring treats that MIME type as the metadata format for the route when a route is provided. In that case, there is no composite envelope to hold multiple entries with independent MIME types. Therefore, `.metadata(value, anotherMimeType)` cannot be used to attach a second entry.

| Metadata MIME type configuration | Consequence |
|---|---|
| Default composite metadata | Can send a route and multiple metadata entries with different MIME types |
| Single MIME type | Entire metadata uses that MIME type; route is encoded according to the chosen MIME type |
| Composite without custom decoder | Sender can send the entry, but receiver cannot decode custom value into an application object |

If route, authentication, and correlation are all needed together, keep composite metadata on both sides. Do not switch the client's metadata MIME type to a custom correlation MIME type just to send one value; doing so loses the ability to combine independent entries as Spring expects.

## Security and Metadata Design Conventions

Metadata often contains sensitive or control data. Design it deliberately:

- Use standard RSocket MIME types for standard extensions such as routing and authentication.
- Use namespaced custom MIME types for application metadata.
- Define schemas, data types, and versions for custom metadata.
- Authenticate tokens with Spring Security or a verified authentication mechanism.
- Check authorization for every route and resource.
- Use TLS when metadata traverses untrusted networks.
- Do not log bearer tokens, passwords, or sensitive data.
- Limit metadata size and entry count to prevent memory abuse.
- Do not put large business data in metadata; use the Data payload.
- Avoid treating a client-sent correlation ID as proof of identity or access rights.

Correlation IDs help link logs and traces, but they are neither secrets nor proof of who sent a request. For cross-service tracing, define clear rules for generating, propagating, and validating correlation/trace context.

## Common Mistakes

### Sending route as custom metadata

Using `.metadata("orders.create", customMimeType)` instead of `.route("orders.create")` prevents Spring from treating that entry as standard routing metadata. The handler may not be found. Always use `route()` to specify the route.

### Calling metadata() when the connection is not composite

The API for adding metadata entries requires composite metadata. If the connection uses a single metadata MIME type, adding a custom entry can throw `IllegalArgumentException`. Check the builder's `metadataMimeType`.

### Sender and receiver use different MIME types

The sender encodes with one MIME type while the receiver registers a decoder for another MIME type. As a result, custom metadata is not extracted or lacks a matching decoder. Define MIME types as contract constants and verify them on both sides.

### Assuming MetadataExtractor automatically decodes all custom metadata

Spring provides built-in extraction for routing metadata. Custom MIME types require a decoder and registration via `metadataExtractorRegistry`.

### Confusing metadata with HTTP headers

RSocket metadata is part of the RSocket payload and has its own MIME format. Spring can expose extracted values as message headers for `@Header`, but that does not turn metadata into HTTP headers.

### Sending tokens in metadata without authenticating

A token is just transmitted data. The server must verify signature, expiration, issuer/audience, and enforce authorization. Never trust a token merely because it appears in metadata.

## Testing Route and Multiple Metadata Entries

An integration test should verify both routing and custom metadata extraction. For example, send a request with correlation metadata and verify the handler receives the right correlation ID:

~~~java
StepVerifier.create(
    requester
        .route("orders.create")
        .metadata(
            new CorrelationMetadata("corr-8f31", "tenant-42"),
            CORRELATION_MIME
        )
        .data(new CreateOrder("SKU-42", 2))
        .retrieveMono(OrderResult.class)
)
.expectNextMatches(result -> result.status().equals("ACCEPTED"))
.verifyComplete();
~~~

Beyond the happy path, tests should cover:

1. Valid routes are dispatched to the corresponding handler.
2. Non-existent routes are rejected according to the application's error policy.
3. Requests carrying route, authentication, and correlation entries simultaneously.
4. Custom metadata decoded into the right type.
5. Unregistered MIME types handled as errors or ignored metadata per configuration.
6. Missing correlation metadata handled per the application's optional/required rules.
7. Expired or invalid tokens rejected by Spring Security.
8. Requests with multiple metadata entries still deserialize the Data payload properly.
9. Client and server sharing the same composite metadata configuration.
10. Logs/traces containing the correlation ID without recording credentials.

Tests should run over a real RSocket transport and real codecs rather than invoking handler methods directly. Only then can encoding, composite framing, metadata extraction, and route mapping be properly verified.

## Pre-Deployment Checklist

Before introducing a metadata contract into a service, answer:

1. Which route selects the handler?
2. Is the connection using `message/x.rsocket.composite-metadata.v0`?
3. Which standard MIME type does authentication metadata use, and how does the server authenticate it?
4. Does custom metadata have its own MIME type, schema, and version?
5. Are the sender's encoder and receiver's decoder compatible?
6. Has `MetadataExtractor` registered the custom MIME type with the required key?
7. Does the handler read metadata via `@Header` or `@Headers`?
8. Which data belongs per request and which belongs to `SETUP`/connection?
9. Is metadata size bounded and protected in transit?
10. Have integration tests verified that route, token, correlation, and Data all work together?

`route()` creates routing metadata to select the handler. Composite metadata lets multiple entries with independent MIME types coexist in the same request. Custom metadata adds application-specific context, but requires consistent MIME types, encoders/decoders, and extraction rules. When these three parts are combined properly, an RSocket request can carry a route, authentication info, and correlation ID while keeping the business payload in Data.

## References

- [Spring Framework Reference: RSocketRequester and MetadataExtractor](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework 6.2: RSocketRequester.Builder Javadoc](https://docs.spring.io/spring-framework/docs/6.2.6/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.Builder.html)
- [RSocket Java: CompositeMetadata and WellKnownMimeType](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/metadata/package-summary.html)
- [Spring Security Reference: RSocket Authentication](https://docs.spring.io/spring-security/reference/7.0/reactive/integrations/rsocket.html)
