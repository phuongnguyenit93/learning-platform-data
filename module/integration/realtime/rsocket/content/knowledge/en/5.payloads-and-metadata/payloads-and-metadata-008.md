# Distinguishing Connection Metadata from Per-Request Metadata

In RSocket, metadata is the accompanying information in a payload that describes how a message or a connection session should be processed. Metadata can contain a route, client identity, tenant, access permissions, trace ID, locale, or contract version. Data typically contains business content such as an order object, a lookup query, or a telemetry event.

An RSocket connection can serve many requests and many streams simultaneously. Therefore, you must determine which scope metadata belongs to. Metadata in the `SETUP` frame describes the initial context of the connection. The `METADATA_PUSH` frame allows updating connection-level metadata after the session is established. Metadata in a request frame describes a specific request or stream; metadata in subsequent `PAYLOAD` frames can describe individual messages within a stream. These scopes have different lifecycles and purposes.

Distinguishing scopes properly avoids repeating session data on every request, avoids accidentally applying connection-level tenant info to a request with a different context, and clarifies where to enforce permission checks, routing, and tracing in realtime Java/Spring Boot systems.

## 1. Data and Metadata in a Payload

An RSocket `Payload` has two independent parts:

- **Data:** bytes containing the main content of the message. Examples: `OrderQuery`, `ChatMessage`, `Telemetry`, or binary data.
- **Metadata:** bytes containing additional information for routing, authentication, classification, or providing processing context.

These two parts are encoded separately. Applications can evolve metadata without embedding control fields into business data structures. Conversely, metadata should not become a place to hold large business content.

Example order-lookup request:

| Part | Illustrative Content | Purpose |
|---|---|---|
| Data | `{ "orderId": "ORD-1008" }` | Input data for finding the order |
| Metadata route | `orders.find` | Select the processing handler |
| Metadata tenant | `tenant-42` | Identify permitted data scope |
| Metadata trace | `trace-abc123` | Link logs and traces across services |

Data answers the question *what data does the business logic need to process?* Metadata answers the question *in what context should this message be routed and processed?*

Metadata does not carry intrinsic business meaning by itself. Client and server must agree on MIME types, formats, field names, and interpretation rules. If the server does not recognize the MIME type of a metadata entry, it must follow the designed compatibility policy, such as ignoring an optional entry or rejecting the request if that entry is required for safety.

## 2. Connection-Level Metadata: SETUP

When creating an RSocket session, the initiating peer sends a `SETUP` frame. This frame has stream ID `0` and carries protocol parameters plus an optional setup payload. The setup payload can include both data and metadata.

Metadata in `SETUP` is typically used for information tied to the session or client throughout the connection's lifetime, such as:

- Identification of the connecting client or application.
- Initial authentication credentials for the server to establish a principal.
- Client version, supported capabilities, or communication configuration.
- Session locale or context if shared by subsequent requests.
- Routing metadata for an initialization handler if the application follows that convention.

`SETUP` also declares the data MIME type and metadata MIME type. When using Composite Metadata to wrap multiple metadata types in a single payload, the session's metadata MIME type is usually set to `message/x.rsocket.composite-metadata.v0`. Each entry inside composite metadata carries its own MIME type so the receiver decodes the right format.

General initialization flow:

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: TCP / WebSocket connect
    C->>S: SETUP (streamId=0)
    Note over C,S: Setup data + connection metadata + MIME types
    S->>S: Authenticate and create session context
    S-->>C: Accept session
    C->>S: Request frames on separate streams
```

Example of a client sending application info and authentication credentials at connection time using Spring `RSocketRequester`:

```java
MimeType AUTH_MIME = MimeType.valueOf(
    "message/x.rsocket.authentication.v0"
);

Mono<RSocketRequester> connection = RSocketRequester.builder()
    .setupRoute("client.connect")
    .setupData(new ClientInfo("mobile-app", "3.2.0"))
    .setupMetadata(new ClientAuth(accessToken), AUTH_MIME)
    .connectTcp("rsocket.example.internal", 7000);
```

This is a configuration example at connection-open time; `ClientInfo` and `ClientAuth` are application data types. With Spring Boot, matching codecs and MIME types must be configured in `RSocketStrategies`. Do not treat the snippet above as a place to store a permanent access token: tokens can expire, be revoked, or change while the connection stays alive.

On the server side, Spring provides `@ConnectMapping` to handle connection events and setup payloads. This is the right place to inspect initialization info, establish the principal, or create a session context. If metadata needs to be read as Java parameters, a metadata extractor must be configured to map MIME types and data types to the header names used by handlers.

## 3. Connection-Level Metadata Updates: METADATA_PUSH

After a session is established, RSocket defines the `METADATA_PUSH` frame so a requester can send metadata to a responder without opening a new request stream. This frame uses stream ID `0`, carries only metadata, and carries no business data. It is a one-way operation; there is no corresponding response payload.

Metadata push is useful when connection-bound information changes while the session remains open, for example:

- Updating session context or client information.
- Changing shared connection subscription state.
- Notifying of new authentication credentials or an authentication state requiring update.
- Updating tracking information or operational context tied to the session.

At the RSocket Java layer, the `metadataPush(Payload)` API represents this operation. The payload sent must contain metadata in the format agreed upon by both sides; applications should not send a routed request merely to simulate metadata push.

```java
// metadataPayload is a Payload containing metadata encoded according
// to the MIME type used by the RSocket session.
Mono<Void> updateSession = rsocket.metadataPush(metadataPayload);
```

`METADATA_PUSH` does not create a new stream, does not reply with a business response, and does not automatically copy new metadata onto every subsequent request. The server needs a mechanism to receive and update the corresponding connection context. If the application intends to use the updated value on subsequent requests, server-side logic must read the updated context safely.

Metadata push is connection-scoped. It is not suitable for passing tenant, permissions, or trace IDs specific to a single request if other requests on the same connection may have different contexts. For such data, send metadata at the request level.

## 4. Per-Request and Per-Stream Metadata

When a client opens an interaction, metadata is placed in the payload of the corresponding request frame:

- `REQUEST_RESPONSE` carries the input payload for request-response.
- `REQUEST_FNF` carries the input payload for fire-and-forget.
- `REQUEST_STREAM` carries the input payload to open a response stream.
- `REQUEST_CHANNEL` carries the first payload of the client-sent direction and opens a bidirectional channel.

Metadata here describes that request or stream. For example, an order-lookup request can carry tenant ID, trace ID, and required permissions or scopes. A telemetry stream request can carry device ID, filters, time range, and desired format.

Example sending per-request metadata with Spring `RSocketRequester`:

```java
MimeType TENANT_MIME = MimeType.valueOf(
    "message/vnd.example.tenant.v1"
);
MimeType TRACE_MIME = MimeType.valueOf(
    "message/vnd.example.trace.v1"
);

Mono<Order> order = requester
    .route("orders.find")
    .metadata(new TenantMetadata("tenant-42"), TENANT_MIME)
    .metadata(new TraceMetadata(traceId), TRACE_MIME)
    .data(new OrderQuery("ORD-1008"))
    .retrieveMono(Order.class);
```

The `message/vnd.example...` MIME types in this example are application-specific. Client and server must share the same understanding of data structure and encoding. When using multiple metadata types, Composite Metadata wraps multiple entries inside the metadata section of a single payload.

On the server side, entries can be mapped to headers so handlers receive them with `@Header`. Example metadata extractor configuration:

```java
@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                TENANT_MIME, TenantMetadata.class, "tenant");
            registry.metadataToExtract(
                TRACE_MIME, TraceMetadata.class, "trace");
        })
        .build();
}
```

The handler can receive both data and extracted metadata:

```java
@MessageMapping("orders.find")
Mono<Order> findOrder(
        @Payload OrderQuery query,
        @Header("tenant") TenantMetadata tenant,
        @Header("trace") TraceMetadata trace) {

    return orderService.findForTenant(query.orderId(), tenant.tenantId());
}
```

This snippet is an illustrative Spring Messaging skeleton; codecs for `TenantMetadata` and `TraceMetadata`, MIME types, and `RSocketStrategies` must be configured consistently on both client and server. Never assume Spring automatically understands a custom MIME type unless decoding has been registered.

## 5. Metadata in Subsequent PAYLOAD Frames of a Stream

Metadata does not appear only on the frame that opens a request. In request-stream or request-channel, subsequent `PAYLOAD` frames can carry metadata alongside data. This allows each element in a stream to carry its own information without creating a new connection.

For example, a telemetry stream can use initial metadata to describe the query, and then each payload carries its own timestamp, sequence, or measurement quality. With request-channel, client and server can send payloads in both directions; metadata accompanying each payload is interpreted according to application conventions and transmission direction.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_STREAM (metadata: deviceId, filter)
    S-->>C: PAYLOAD (metadata: timestamp, data: reading 1)
    S-->>C: PAYLOAD (metadata: timestamp, data: reading 2)
    S-->>C: PAYLOAD (metadata: timestamp, data: reading 3)
    Note over C,S: Each payload can carry its own metadata
```

Metadata in the request frame typically establishes context for the opened interaction. Metadata in subsequent payloads belongs to a specific item or message. If the application needs a value persisted across the stream, it can be placed in the initial request metadata or stored in stream context. If a value changes per element, place it in each payload's metadata. Define clear precedence when both stream context and message metadata contain the same field.

## 6. Comparing Metadata Scopes

| Criterion | SETUP metadata | METADATA_PUSH | Request metadata | PAYLOAD metadata |
|---|---|---|---|---|
| Scope | Connection session at initialization | Active connection session | One request or stream | One message within a stream |
| Frame | `SETUP` | `METADATA_PUSH` | `REQUEST_*` | `PAYLOAD` |
| Stream ID | `0` | `0` | New Stream ID | Active Stream ID |
| Business data in same frame? | May have setup data | No | May have | May have |
| Creates request stream? | No | No | Yes, per interaction model | Does not create a new stream |
| Examples | Client identity, setup auth | Update session context | Request tenant, route, trace | Item timestamp or sequence |

A practical rule is to place information in the narrowest scope that satisfies the requirement. Information truly fixed for the connection can go in setup or connection context. Information that varies per request should go in request metadata. Information that varies per item should go in payload metadata. This lets multiple requests run concurrently on one connection without accidentally sharing each other's context.

## 7. Composite Metadata and MIME Types

A payload has one metadata section. When needing to send multiple different metadata types, RSocket uses Composite Metadata. Each entry in composite metadata contains a MIME type identifier (a well-known ID or full MIME type) and the corresponding metadata content.

For example, a metadata section might contain:

| Entry | Illustrative MIME Type | Content |
|---|---|---|
| Routing | `message/x.rsocket.routing.v0` | Route `orders.find` |
| Authentication | `message/x.rsocket.authentication.v0` | Authentication credentials in standard format |
| Tenant | `message/vnd.example.tenant.v1` | Tenant ID |
| Tracing | `message/vnd.example.trace.v1` | Trace ID and span context |

Composite Metadata does not mean all metadata is decoded automatically. The receiver must recognize MIME types, choose matching decoders, and decide which entries are used. Some standard metadata types have well-known MIME IDs; custom metadata typically uses full application-managed MIME types.

In Spring, `RSocketStrategies` groups encoders, decoders, metadata extractors, and converters. When adding custom metadata, register matching codecs/extractors. Ensure MIME types in `setupMetadata` and request metadata match the metadata MIME type negotiated for the session. With Composite Metadata, the inner entries specify the exact MIME type for each metadata category.

Do not manually join metadata strings with arbitrary delimiters and expect the peer to understand. Use RSocket's Composite Metadata format or an agreed single metadata MIME type properly encoded to standard.

## 8. Choosing Metadata Scope by Scenario

### Client Identity and Session Info

The client can send application identity and initial authentication credentials in setup. The server authenticates and creates a principal or session context for the connection. If identity or session state changes, the application can update connection context using the metadata push mechanism and appropriate re-authentication rules.

### Tenant and Authorization

If each connection serves only a single authenticated tenant and cannot switch tenants, the server may store the tenant in session context. If the same connection can send requests for multiple tenants or multiple principals, tenant must be sent and verified at the request level. The server must never trust a client-sent tenant ID merely because metadata includes that field; it must cross-check against the authenticated identity and permissions.

### Routing

Routes are typically sent in request metadata to select a handler. In Spring, `.route("orders.find")` creates routing metadata via the framework's mechanism. A route must never be treated as access permission: knowing a route does not mean the client is allowed to invoke that route.

### Tracing and Correlation

Trace IDs usually differ between requests, even when sharing a single connection. Therefore, request metadata is the appropriate place to propagate trace context. For long-lived streams, trace context can be kept at the stream level or updated per message if each item belongs to a separate trace. Avoid setting a fixed trace ID during connection setup and reusing it for all future requests.

### Locale and Display Preferences

If locale is a fixed property of the client for the entire session, setup metadata may be appropriate. If the user can change locale or a specific request requires a different format, send locale at the request level. The server needs an explicit default when metadata is absent.

## 9. Security and Context Consistency

Metadata is data sent by a peer over the network. It is not inherently trusted, not inherently encrypted, and does not inherently guarantee integrity at the application layer. Principles to follow:

- **Authenticate the sender:** validate credentials using the chosen authentication mechanism; do not treat tenant ID, role, or user ID in metadata as proof of authentication.
- **Authorize per request:** check permissions in the handler or service for each operation. Setup authentication does not mean every future request is permanently authorized.
- **Use TLS:** use TCP+TLS or WebSocket Secure when metadata and data require protection in transit. Metadata can carry sensitive info, so never send it over unprotected channels.
- **Do not log secrets:** mask access tokens, passwords, session keys, and sensitive identifiers in logs or packet captures.
- **Enforce size limits:** bound metadata section size, entry count, and field lengths to prevent excessive memory or CPU usage.
- **Validate MIME types:** only decode supported MIME types; reject malformed or invalid data according to explicit policy.
- **Isolate tenants:** do not use a shared context variable that can be overwritten across concurrent streams. Context must be bound properly to the connection, stream, or message.

When using `METADATA_PUSH` to update credentials, define precisely when new credentials take effect, how in-flight requests are handled, and what happens if the update fails. Never allow stale metadata to continue granting permissions after credentials have been revoked. For data whose access rights may change, the server must check current state according to security policy.

## 10. Common Mistakes in Metadata Design

1. **Putting everything in setup:** per-request varying tenant or trace info gets improperly shared across streams.
2. **Repeating connection metadata on every request:** inflates frame size and creates multiple potentially conflicting sources of truth.
3. **Assuming metadata push automatically updates requests:** push frames only transmit connection-level metadata; the application must process and update receiver-side context.
4. **Mismatched MIME types:** the receiving peer does not know which decoder to use or decodes data incorrectly.
5. **Using metadata instead of data:** makes message structure hard to read and size hard to control.
6. **Trusting client-sent tenant/role values:** risks cross-tenant access vulnerabilities or privilege escalation.
7. **Using a connection-level trace ID for all requests:** corrupts trace correlation across concurrent requests.
8. **Ignoring metadata on subsequent stream payloads:** streaming applications may lose per-item timestamps, sequence numbers, or individual item context.

## 11. Testing and Observability

Test metadata within its exact intended scope:

- **Setup metadata:** server receives proper initialization info; rejects setup on invalid credentials or format.
- **Metadata push:** connection context updates after push; subsequent requests use the new value per policy; push creates no response stream.
- **Request metadata:** two concurrent requests on the same connection still receive their own distinct tenant, trace, and route.
- **Payload metadata:** each stream item preserves its own timestamp, sequence, or context.
- **Composite Metadata:** multiple MIME types decode properly; invalid custom entries are handled cleanly.
- **Security:** forged metadata cannot bypass authentication/authorization; one request's tenant never leaks into another request.
- **Size:** oversized metadata or too many entries are bounded per policy.

In reactive tests, `StepVerifier` can verify data and `Mono`/`Flux` lifecycles; RSocket integration tests must confirm metadata actually travels across frames and is extracted on the server. Record metrics on metadata decode errors, unsupported MIME types, rejected setups, failed metadata pushes, and permission-denied requests. When logging, record only safe fields such as MIME type name, normalized route, or approved trace ID; avoid logging raw metadata.

## 12. Design Rules

1. Place metadata in the narrowest appropriate scope: connection, request/stream, or individual payload.
2. Use `SETUP` for initialization info and `METADATA_PUSH` for connection-level context updates.
3. Use request metadata for route, tenant, trace, and permissions specific to an interaction.
4. Use payload metadata for information tied to individual stream elements.
5. Use Composite Metadata when a payload requires multiple metadata types; declare MIME types clearly and configure codecs on both sides.
6. Authenticate and authorize on the server; never trust metadata merely because it arrives on an established connection.
7. Protect transport with TLS whenever metadata or data may be sensitive.
8. Test multiple concurrent requests on the same connection to catch context leakage across streams.

RSocket separates metadata from data and allows metadata to exist across multiple scopes. `SETUP` provides initial context, `METADATA_PUSH` updates connection context, request metadata describes an interaction, and payload metadata describes individual messages in a stream. By picking the right scope and validating data on the server, an application can multiplex many realtime requests over one connection while preserving accurate routing, security, and tracing.
