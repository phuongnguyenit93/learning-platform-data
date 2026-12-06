# Authentication, Tracing, and Contextual Metadata

In an RSocket application, the payload carries the operation's data, while metadata carries information describing how that operation should be processed. Metadata can indicate who is calling, which tenant the request belongs to, which security policy applies, or which trace the request should join. This allows the same business payload to pass through multiple infrastructure layers without stuffing operational fields into domain data structures.

Metadata is only useful when both sides agree on the encoding, MIME type, and meaning of each field. A string carrying a username does not automatically become proof of authentication; a trace ID does not automatically create distributed tracing; and a client-sent tenant ID does not automatically prove the client has permission to access that tenant. This lesson explains how to design metadata for authentication, tracing, and context in RSocket, with Java and Spring Boot examples.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish data from metadata in an RSocket payload, as well as connection-setup metadata from per-request metadata.
- Explain the role of MIME types and composite metadata.
- Transmit authentication credentials and use a server-verified identity for authorization.
- Propagate trace context and correlation IDs across request-response, request-stream, and request-channel interactions.
- Select appropriate contextual information for metadata while limiting size and protecting data.
- Organize metadata extractors and handlers in Spring RSocket.

## 1. Data and Metadata in RSocket

An RSocket payload has two independent parts:

- **Data** contains the business content that the handler needs to process, such as an order-creation command, a price query, or a sensor reading.
- **Metadata** contains accompanying information for routing, authentication, tracing, or applying processing context.

For example, when looking up an order, data might contain only the order ID:

~~~json
{
  "orderId": "ORD-1042"
}
~~~

The metadata for the same request can carry the route, tenant info, and trace context. Thus, the OrderQuery structure does not need to hold access tokens, trace IDs, or locales solely for infrastructure purposes.

Metadata does not replace data. If a value is part of the business domain and needs to be stored, validated, or displayed as domain data, place it in data. If the value only guides how the request is authenticated, traced, or handled across layers, metadata is usually a better fit.

### 1.1. Connection-Level vs. Request-Level Metadata

RSocket can carry metadata in two scopes:

| Scope | When Transmitted | Examples | Lifecycle |
|---|---|---|---|
| Setup metadata | When client establishes an RSocket connection | Initial authentication credentials, capabilities, or connection context | Tied to the connection until the connection closes |
| Request metadata | Inside an interaction's payload | Route, trace context, tenant context, request ID | Tied to the request or message carrying that metadata |

Setup metadata is useful when a connection represents a single authenticated client or session. Request metadata suits data that varies per operation, such as trace context, deadlines, or idempotency keys.

An RSocket connection can outlive a single request. Therefore, do not assume all setup information remains valid for the entire connection lifetime. Tokens can expire or be revoked, users can switch active tenants, and each request can belong to a different trace. The system must clearly define which information is a connection property and which must be re-validated on every request.

### 1.2. MIME Types Describing Metadata

RSocket uses MIME types to tell the receiver how to interpret metadata. Commonly used MIME types include:

| MIME Type | Purpose |
|---|---|
| **message/x.rsocket.composite-metadata.v0** | Wraps multiple metadata entries in one metadata section |
| **message/x.rsocket.routing.v0** | Route information for selecting a handler |
| **message/x.rsocket.authentication.v0** | Authentication metadata category |
| **message/x.rsocket.authentication.simple.v0** | Username/password authentication credentials |
| **message/x.rsocket.authentication.bearer.v0** | Bearer token |
| **message/x.rsocket.tracing-zipkin.v0** | RSocket tracing metadata in Zipkin format |

MIME type names and content formats must match the libraries or extensions used by both sides. Do not invent a custom MIME type that collides with a standardized one.

When multiple types of metadata must travel in the same payload, client and server typically select composite metadata as the connection's metadata MIME type. Each entry inside composite metadata then has its own MIME type specifying how to decode it. For example, one payload can hold routing metadata, authentication metadata, and application-defined contextual metadata.

Composite metadata is a structured binary format, not an arbitrary JSON string. Use RSocket/Spring metadata codecs or APIs to construct and read entries; avoid concatenating strings or slicing bytes based on ad-hoc assumptions.

## 2. Authentication and Identity Metadata

Authentication answers **who is calling**. Authorization answers **what that caller is allowed to do**. The two steps are related, but neither replaces the other.

### 2.1. Transmitting Authentication Credentials

The client can send authentication info using metadata in a format supported by the server. For bearer tokens, RSocket defines the MIME type:

~~~text
message/x.rsocket.authentication.bearer.v0
~~~

A token can be sent in setup metadata to authenticate the connection, or in request metadata if the security mechanism and token lifecycle require per-operation authentication. The server must verify the signature or look up the token according to the chosen mechanism, checking expiration, issuer, audience, and related conditions before constructing an authenticated identity.

Example using a Spring RSocket requester with bearer metadata at connection time:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeType;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;

MimeType compositeMimeType =
        MimeType.valueOf("message/x.rsocket.composite-metadata.v0");

RSocketRequester requester = RSocketRequester.builder()
        .metadataMimeType(compositeMimeType)
        .setupMetadata(
                new BearerTokenMetadata(accessToken),
                BearerTokenMetadata.BEARER_AUTHENTICATION_MIME_TYPE
        )
        .connectTcp("localhost", 7000)
        .block();
~~~

This example illustrates sending a token in setup metadata. The application must configure Spring Security RSocket on the server side and supply an appropriate token verification mechanism. If a token is refreshed while the connection remains open, define how identity is updated or how the connection is re-established; never assume a new token in client memory automatically replaces the token sent at setup.

If authenticating per request, metadata can be attached to the request:

~~~java
MimeType bearerMimeType =
        BearerTokenMetadata.BEARER_AUTHENTICATION_MIME_TYPE;

Mono<Order> result = requester.route("orders.find")
        .metadata(
                new BearerTokenMetadata(accessToken),
                bearerMimeType
        )
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(Order.class);
~~~

Whether sending bearer metadata per request is permitted depends on the server's security interceptors and configuration. Choose one explicit model: connection-bound authentication, per-request authentication, or a combination with clear precedence and expiration rules.

### 2.2. Server-Side Verification and Authorization

The server must never treat self-declared client data as a verified identity. For instance, fields like **userId**, **role**, or **isAdmin** in custom metadata cannot be used directly to grant permissions. A caller can modify them before sending the request.

With Spring Security RSocket, configure a security interceptor to authenticate metadata and enforce route rules:

~~~java
import org.springframework.security.config.Customizer;

@Bean
PayloadSocketAcceptorInterceptor rsocketSecurity(
        RSocketSecurity security) {

    security
        .authorizePayload(authorize -> authorize
            .route("orders.*").authenticated()
            .anyRequest().authenticated()
        )
        .jwt(Customizer.withDefaults());

    return security.build();
}
~~~

The example above selects JWT and assumes the application has configured a reactive JWT decoder. If using username/password or a custom authentication manager, replace the JWT configuration with the corresponding authentication mechanism. Adding authorization rules alone is insufficient without a component that validates credentials and creates an Authentication.

Once the security layer authenticates successfully, the handler can receive the Principal:

~~~java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<Order> find(
            @Payload OrderQuery query,
            Principal principal) {

        return orderService.findVisibleTo(
                principal.getName(),
                query.orderId()
        );
    }
}
~~~

The service uses the identity provided by the security layer to check access permissions for the order. Never take **userId** from self-declared metadata as a substitute for **principal.getName()**.

### 2.3. Tenant Context Is Not Proof of Authorization

A request may require a tenant ID to choose a schema, database, or data scope. A client can send the tenant it intends to operate on, but the server must verify that the logged-in user is permitted to access that tenant.

The verification flow should look like this:

1. Verify credentials and construct the Principal.
2. Read the tenant context from request metadata.
3. Verify that the Principal has permission to use that tenant.
4. Build a verified internal context before calling services or repositories.
5. Enforce tenant filtering on all necessary data queries.

Do not use tenant metadata as the sole condition for scoping queries. Skipping the step of binding the tenant to the Principal allows a client to tamper with the tenant ID to read another tenant's data.

## 3. Request Tracing Metadata

A realtime request can traverse a client, gateway, RSocket server, service, and database. When errors or latency spikes occur, operations teams need to correlate logs and spans belonging to the same journey. Distributed tracing solves this by propagating trace context across service boundaries.

### 3.1. Trace ID, Span ID, and Correlation ID

- **Trace ID** identifies the entire journey of a distributed operation.
- **Span ID** identifies a unit of work within a trace, such as handling a request at an RSocket server.
- **Parent span ID** links the current span to the upstream work that invoked it.
- **Correlation ID** is an application identifier used to find related logs or events. It may match a request ID, but does not replace the trace/span model.

A trace typically consists of multiple spans:

~~~mermaid
flowchart LR
    A["Client span"] --> B["RSocket server span"]
    B --> C["Order service span"]
    C --> D["Database span"]
~~~

Each service creates its own span and propagates context to the next service. Do not generate a new trace ID at every hop if it is still part of the same business operation.

### 3.2. Propagating Trace Context via Metadata

RSocket has a Zipkin tracing extension with MIME type **message/x.rsocket.tracing-zipkin.v0**. If the entire stack supports this extension, use that format rather than manually interpreting metadata bytes.

Another option is propagating W3C Trace Context (**traceparent**, **tracestate**) via custom metadata. This works well when the system already uses OpenTelemetry or needs interoperability with HTTP/gRPC. Custom MIME types must be agreed upon by both sides and explicitly versioned.

Example modeling tracing metadata at the application level:

~~~java
public record TraceContextMetadata(
        String traceparent,
        String tracestate) {
}
~~~

Define a dedicated MIME type for this metadata:

~~~java
private static final MimeType TRACE_CONTEXT_MIME_TYPE =
        MimeType.valueOf("message/vnd.acme.trace-context.v1");
~~~

When sending a request, capture the current context from the application's tracing API and encode it as metadata:

~~~java
TraceContextMetadata traceMetadata =
        traceContextProvider.currentMetadata();

Mono<Order> response = requester.route("orders.find")
        .metadata(traceMetadata, TRACE_CONTEXT_MIME_TYPE)
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(Order.class);
~~~

**traceContextProvider** represents the integration layer with OpenTelemetry or whichever tracing framework the application uses. Never construct traceparent by concatenating arbitrary strings; let the tracing SDK generate and validate the context format.

On the server side, register a metadata extractor to turn the entry into a message header:

~~~java
@Configuration
class RSocketMetadataConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
                .metadataExtractorRegistry(registry ->
                        registry.metadataToExtract(
                                TRACE_CONTEXT_MIME_TYPE,
                                TraceContextMetadata.class,
                                "traceContext"
                        ))
                // Register encoder/decoder for TraceContextMetadata
                // if the application's default codecs do not support it yet.
                .build();
    }
}
~~~

The handler can receive the decoded metadata:

~~~java
@MessageMapping("orders.find")
public Mono<Order> find(
        @Payload OrderQuery query,
        @Header("traceContext") TraceContextMetadata traceContext) {

    return orderService.find(query.orderId());
}
~~~

The example above focuses on the metadata boundary. For the trace to actually continue across services, the application must extract the context into the tracing SDK before starting the processing span, then inject the new context when sending downstream requests. Merely reading traceparent into a variable or logging it is not enough to produce a distributed trace.

### 3.3. Correlation ID for Logs and Error Responses

A correlation ID is useful when you need to find logs for a request without deploying full distributed tracing. For example, the client generates a unique request ID and sends it in metadata:

~~~java
private static final MimeType CORRELATION_ID_MIME_TYPE =
        MimeType.valueOf("message/vnd.acme.correlation-id.v1");

Mono<Order> response = requester.route("orders.find")
        .metadata(requestId, CORRELATION_ID_MIME_TYPE)
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(Order.class);
~~~

The server logs the correlation ID alongside the route, processing outcome, and error code. If the client retries a request, decide whether to assign a new request ID or retain the old ID based on observability goals. For retries, you can use one correlation ID for the entire retry journey and create a separate attempt ID per retry attempt.

A correlation ID is client-supplied data, so restrict its length and allowed characters before writing it to logs. Never feed an unchecked string directly into log formats or queries.

## 4. Request Contextual Metadata

Metadata can carry values across layers without repeating them in every business DTO. Common values include:

| Information | Example | Notes |
|---|---|---|
| Tenant context | **tenant-42** | Server must verify tenant access permissions |
| Locale | **vi-VN** | Formatting/language hint only; never use for security rules |
| Client version | **mobile-5.4.1** | Useful for compatibility and observability |
| Deadline | Request expiration timestamp | Server should cap the maximum allowed deadline |
| Idempotency key | **create-order-8f...** | Must be scoped to user/tenant and persist processing state |
| Correlation ID | **req-...** | Used to link logs; length must be validated |
| Trace context | **traceparent**, **tracestate** | Must be handled properly by the tracing SDK |

Do not put every conceivable detail into metadata. Every entry adds encoding, transmission, decoding, and validation overhead. Only pass values necessary for the current request.

### 4.1. Separating Domain Data from Context

Consider an order-creation API:

~~~java
public record CreateOrderCommand(
        String productId,
        int quantity) {
}
~~~

Data contains only what is required to create the order. Tenant, locale, trace context, and idempotency key are passed separately via metadata:

~~~java
requester.route("orders.create")
        .metadata(new TenantMetadata("tenant-42"), TENANT_MIME_TYPE)
        .metadata(new RequestContext("vi-VN", "create-8f21"),
                REQUEST_CONTEXT_MIME_TYPE)
        .metadata(traceMetadata, TRACE_CONTEXT_MIME_TYPE)
        .data(new CreateOrderCommand("SKU-100", 2))
        .retrieveMono(Order.class);
~~~

On the server, metadata entries are decoded into headers. A boundary layer in the application can verify and assemble them into an internal context:

~~~java
public record RequestContext(
        String tenantId,
        Locale locale,
        String idempotencyKey,
        String correlationId) {
}
~~~

The internal context should be built after authentication and authorization checks. Never pass an unverified metadata object directly into every service as if it were already trusted.

### 4.2. Deadlines and Timeouts

Client-side timeouts let the caller stop waiting, but do not automatically ensure the server stops working. Across a multi-service chain, you can propagate a deadline or remaining time in metadata so downstream layers avoid continuing work on an already-expired request.

When receiving a deadline, the server should:

- Validate the format and time unit.
- Cap the maximum duration a client is allowed to request.
- Compute remaining time using an appropriate clock, accounting for clock skew if passing absolute timestamps.
- Combine the deadline with local timeouts and reactive pipeline cancellation.
- Prevent a client from sending a far-future deadline to hold resources indefinitely.

If passing remaining duration instead of an absolute timestamp, each service must subtract elapsed time before forwarding. If passing timestamps, machines must have sufficiently synchronized clocks and apply safety bounds.

### 4.3. Idempotency Keys

RSocket may be used over unstable networks where the client does not know whether the server finished processing a request when the connection drops. For operations like creating an order or processing a payment, the client can send an idempotency key so the server recognizes retries of the same intent.

The server should combine the key with the authenticated identity and tenant scope, persist the processing state and outcome, and safely handle concurrent arrivals. A client-sent key does not create idempotency by itself; the server must enforce deduplication rules.

## 5. Configuring Composite Metadata in Spring RSocket

When a request needs multiple metadata entries, the requester must use a metadata MIME type compatible with composite metadata:

~~~java
MimeType compositeMimeType =
        MimeType.valueOf("message/x.rsocket.composite-metadata.v0");

RSocketRequester requester = RSocketRequester.builder()
        .metadataMimeType(compositeMimeType)
        .connectTcp("localhost", 7000)
        .block();
~~~

Then each request can add multiple entries with their corresponding MIME types:

~~~java
requester.route("orders.find")
        .metadata(new TenantMetadata("tenant-42"), TENANT_MIME_TYPE)
        .metadata(traceMetadata, TRACE_CONTEXT_MIME_TYPE)
        .metadata(requestId, CORRELATION_ID_MIME_TYPE)
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(Order.class);
~~~

On the server side, register metadata extractors for each MIME type the application wants converted into message headers:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                    TENANT_MIME_TYPE,
                    TenantMetadata.class,
                    "tenant");
            registry.metadataToExtract(
                    TRACE_CONTEXT_MIME_TYPE,
                    TraceContextMetadata.class,
                    "traceContext");
            registry.metadataToExtract(
                    CORRELATION_ID_MIME_TYPE,
                    String.class,
                    "correlationId");
        })
        // Add encoders/decoders for custom metadata types.
        .build();
~~~

The header names (**tenant**, **traceContext**, **correlationId**) are chosen by the application. Handlers use these names to receive metadata:

~~~java
@MessageMapping("orders.find")
public Mono<Order> find(
        @Payload OrderQuery query,
        @Header("tenant") TenantMetadata tenant,
        @Header("correlationId") String correlationId,
        Principal principal) {

    log.info("order lookup tenant={} request={}",
            tenant.tenantId(), correlationId);

    return orderService.findForTenant(
            principal.getName(),
            tenant.tenantId(),
            query.orderId());
}
~~~

This example illustrates the integration structure. Custom metadata records need matching codecs registered in **RSocketStrategies**; client and server must use the same data format and MIME types. For a string correlation ID, make sure a decoder supports the custom MIME type or use an explicit metadata codec rather than relying on assumptions about default codecs.

## 6. Metadata Across Interaction Models

Metadata travels with payloads and can therefore be used across RSocket interaction models. However, placement and transmission frequency should fit each model's semantics.

| Interaction | Common Metadata Usage |
|---|---|
| Fire-and-forget | Authentication metadata, tenant, correlation ID, or command idempotency key |
| Request-response | Authentication metadata, route, trace context, and request deadline |
| Request-stream | Stream-initialization metadata such as filter, tenant, and trace context; consider per-message metadata if the application protocol requires it |
| Request-channel | Metadata on the first payload to initialize the channel; subsequent payloads can carry separate metadata if each message needs its own context |

For long-lived streams, distinguish stream-initialization metadata from per-element metadata. For example, tenant and filter may remain fixed for the entire stream, whereas correlation ID or sequence number may vary per message. Avoid resending tokens or large full context on every element unnecessarily.

A typical request-response flow:

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as RSocket server
    participant A as Security layer
    participant H as Message handler
    participant D as Domain service
    C->>S: SETUP (metadata MIME type, setup auth)
    C->>S: REQUEST_RESPONSE (data + composite metadata)
    S->>A: Verify credentials
    A-->>S: Authenticated Principal
    S->>H: Payload + metadata headers + Principal
    H->>D: Check permissions and process domain logic
    D-->>H: Result
    H-->>C: PAYLOAD (data response)
~~~

Metadata may not appear in every response. If the client expects a correlation ID or trace context on the return path, the application must explicitly specify how responses carry it or inject context via the tracing framework; do not assume the server automatically copies request metadata onto responses.

## 7. Protecting Metadata

Metadata can contain credentials, tenant context, and operational details. Treat it as network input and apply the same protective policies as for payloads.

### 7.1. Transport Protection

Bearer tokens and sensitive metadata must be transmitted over TLS-protected connections, such as RSocket over TLS TCP or RSocket over Secure WebSocket (**wss**). Over plaintext, anyone able to observe traffic on the wire can read credentials and data.

TLS protects the transport channel between endpoints. It does not replace authentication, authorization, tenant verification, or protecting data in logs and observability systems.

### 7.2. Do Not Log Credentials

Do not log bearer tokens, passwords, session secrets, or entire metadata sections. Logs should only contain selected, sanitized fields such as route, validated correlation ID, verified tenant ID, and authentication status.

If debugging metadata is necessary, log the MIME type name, entry size, and decode status. Never dump raw bytes or credential strings to logs.

### 7.3. Size Limits and Input Validation

Metadata is sent inside frames and consumes bandwidth and memory. The server must limit:

- Total metadata size and individual entry sizes.
- Lengths of tenant IDs, correlation IDs, and identifier strings.
- Maximum number of accepted metadata entries.
- Format, charset, and schema version.
- Deadline, locale, and client version values.

Reject malformed or oversized metadata as early as possible. Avoid unbounded metadata parsing prior to authentication or allocating arbitrarily sized buffers from client-supplied values.

### 7.4. Versioning Custom MIME Types

For application-defined metadata, use namespaced and versioned MIME types:

~~~text
message/vnd.acme.tenant.v1
message/vnd.acme.trace-context.v1
message/vnd.acme.correlation-id.v1
~~~

When making incompatible structural changes, release a new version or define explicit compatibility rules. Never silently alter the meaning of an existing MIME type, because clients and servers may be deployed at different times.

### 7.5. Do Not Turn Metadata into a Dumping Ground

Metadata should be small, structured, and purposeful. Large files, business lists, images, or domain content belong in data or an appropriate storage channel. Putting large payloads into metadata increases parsing overhead and can exceed frame limits.

## 8. Common Mistakes and How to Handle Them

| Mistake | Consequence | Fix |
|---|---|---|
| Both sides use different MIME types | Metadata is not decoded or is ignored | Align MIME types and codecs |
| Sending multiple entries without composite metadata | Receiver cannot split entries | Configure composite metadata on both sides |
| Treating client-sent tenant ID as identity | Cross-tenant access | Bind tenant to the authenticated Principal |
| Logging entire metadata | Exposure of tokens or sensitive data | Log only selected, sanitized fields |
| Creating a new trace ID at every service | Trace breaks into disconnected fragments | Extract and inject context with the tracing SDK |
| Passing only correlation ID and expecting spans | No full distributed trace | Use the tracing SDK and create spans at each service |
| Sending large context on every stream message | Increased bandwidth and decoding cost | Send only context that changes per message |
| Using setup metadata for per-request changing data | Stale context may be applied incorrectly | Move varying data into request metadata |
| Ignoring custom metadata versioning | Difficult to upgrade client/server independently | Version MIME types and codecs |

## 9. Metadata Design Checklist

Before shipping metadata to production, confirm:

1. Every metadata entry has a clear purpose, MIME type, and schema.
2. Setup metadata and request metadata are used within their proper lifecycle scopes.
3. Credentials are verified on the server; authorization relies on the authenticated Principal.
4. Client-sent tenant context is checked for authorization before accessing data.
5. Trace context is extracted/injected via the tracing SDK, not merely written to logs.
6. Correlation IDs and client-supplied strings are length-limited and sanitized.
7. Sensitive metadata travels over TLS and is never logged.
8. Total metadata size, entry count, and schemas are bounded.
9. Custom MIME types are namespaced and versioned to support independent deployments.
10. For long-lived streams, it is clear which context is fixed for the stream and which varies per message.

## 10. Summary

RSocket payloads separate business data from metadata used for routing, authentication, tracing, and carrying context. Setup metadata fits connection-scoped information; request metadata fits information that varies per interaction. Composite metadata allows multiple entries with distinct MIME types inside a single payload.

For security, the server must verify credentials and authorize based on the authenticated identity. For tracing, propagate trace context and let the tracing SDK create spans across services. For context, tenant, deadline, locale, correlation ID, and idempotency key must have explicit schemas, limits, and trust rules. When metadata is kept compact, versioned, and validated at system boundaries, RSocket can carry full operational context while keeping business data models clean.
