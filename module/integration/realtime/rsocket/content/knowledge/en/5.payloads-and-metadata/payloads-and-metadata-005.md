# Composite Metadata and Multiple Metadata Types in the Same Payload

In RSocket, a payload can carry business data and accompanying metadata. Metadata typically contains control or contextual information such as route, authentication info, trace, tenant, and contract version. When a request needs multiple kinds of such information, **Composite Metadata** allows packing multiple metadata entries with independent formats into the same metadata section of a payload.

This lesson focuses on how Composite Metadata is represented on the wire, how to distinguish standard metadata from custom metadata, how to send multiple entries using Java/Spring Boot, and how to decode them on the receiving side. This is part of implementing RSocket clients/servers over TCP or WebSocket: metadata entries can accompany request-response, fire-and-forget, request-stream, or request-channel interactions.

After this lesson, you will be able to:

- Explain why a payload needs multiple metadata entries and what problem Composite Metadata solves.
- Read the structure of an entry consisting of a MIME type and metadata content.
- Distinguish well-known MIME types from custom MIME types.
- Send a route together with business metadata using RSocketRequester.
- Register a MetadataExtractor and read metadata in a Spring handler.
- Use the RSocket Java API to encode, decode, and safely manage ByteBuf lifecycles.

## 1. A Payload Has Two Independent Regions: Data and Metadata

RSocket represents message content with two regions:

- **Data** contains the business content exchanged by the application, such as GetOrderRequest, Order, an event, or binary data.
- **Metadata** contains information describing or controlling how the message is processed, such as route, authentication info, tracing, or tenant.

The two regions can use different encodings. The data MIME type and metadata MIME type are declared separately in the SETUP frame and apply to the connection. Metadata can be attached to a specific request or payload; metadata push is a separate frame used to send connection-level metadata notifications.

~~~mermaid
flowchart TD
    A[RSocket connection] --> B[SETUP]
    B --> C[Data MIME type]
    B --> D[Metadata MIME type]
    E[Request / Payload frame] --> F[Metadata section]
    E --> G[Data section]
    F --> H[Route]
    F --> I[Authentication]
    F --> J[Tracing]
    F --> K[Application metadata]
    G --> L[Business request or event]
~~~

For example, an order-retrieval request may carry:

| Region | Content | Purpose |
|---|---|---|
| Data | orderId = order-42 | Identify the order to query |
| Metadata: routing | orders.get | Select the processing handler |
| Metadata: authentication | Bearer credential | Authenticate the requester |
| Metadata: tenant | tenant-17 | Identify the data scope |
| Metadata: tracing | trace/span identifiers | Track the request across multiple services |

Without Composite Metadata, the metadata region is normally interpreted according to a single metadata MIME type declared for the connection. Composite Metadata provides a wrapper format so that each metadata entry inside has its own MIME type.

Key point to remember: Composite Metadata only structures the **metadata region**. It does not merge metadata into data, does not replace the payload, and does not automatically authenticate or decode business data.

## 2. What Is Composite Metadata?

Composite Metadata is an RSocket extension with the MIME type:

~~~text
message/x.rsocket.composite-metadata.v0
~~~

When the connection's metadata MIME type is set to this value, a payload's metadata region is interpreted as a sequence of consecutive entries. Each entry has its own MIME type and corresponding content bytes matching that MIME type.

A composite metadata block can contain independent entries such as:

~~~text
Composite Metadata
  ├── message/x.rsocket.routing.v0
  │     └── route: orders.get
  ├── message/x.rsocket.authentication.v0
  │     └── bearer authentication metadata
  ├── application/vnd.acme.tenant-v1+json
  │     └── {"tenantId":"tenant-17"}
  └── message/x.rsocket.tracing-zipkin.v0
        └── trace and span information
~~~

These entries coexist in the metadata of a single request. The receiver inspects the MIME type of each entry to select the appropriate decoder or codec. Routing, authentication, tracing, and application metadata therefore do not have to share a single byte structure.

Composite Metadata also allows an application to add custom metadata without modifying the format of standard entries. Both sides simply need to agree on the MIME type, content structure, and processing rules for the custom entry.

### When Should You Use It?

Use Composite Metadata when a message needs multiple independent types of context, for example:

- Route to select a handler.
- Authentication to supply credentials for the security mechanism.
- Tenant or organization to scope data access.
- Trace context to link spans across services.
- Locale, API version, or feature context if the application contract truly needs them.

If there is only one simple metadata item and both sides have agreed on a single dedicated metadata MIME type, single metadata format can be used. Do not create multiple entries just to pass a small business field; put that field in data if it belongs to the request content.

## 3. Binary Structure of an Entry

Composite Metadata consists of entries concatenated in a byte region. Each entry has the following structure:

~~~text
+----------------------+--------------------------+
| MIME type header     | 1 byte                   |
+----------------------+--------------------------+
| MIME type string     | 0 or 1..128 bytes        |
| (custom MIME only)                              |
+----------------------+--------------------------+
| Content length       | 3-byte unsigned integer  |
+----------------------+--------------------------+
| Metadata content     | N bytes                  |
+----------------------+--------------------------+
~~~

Three components to understand:

1. **MIME type header** is one byte long. The highest bit indicates whether the MIME type is well-known.
2. **MIME type** can be compressed into a well-known identifier, or written as a US-ASCII string when it is a custom MIME type.
3. **Metadata content length** is a 24-bit unsigned integer in big-endian order, indicating how many content bytes follow. The content has length equal to this value.

### Well-Known MIME Type

If the highest bit of the first byte is 1, the remaining seven bits are the identifier of a well-known MIME type. No MIME type string follows the header byte; the parser looks up the identifier in the registry to find the MIME type name.

~~~text
1 | 7-bit well-known MIME type identifier
~~~

Well-known identifiers range from 0 to 127. RSocket Java provides the WellKnownMimeType enum to work with the registry rather than hardcoding numeric identifiers.

Some common MIME types:

| Well-known MIME type | Role |
|---|---|
| MESSAGE_RSOCKET_COMPOSITE_METADATA | Overall format of metadata on the connection |
| MESSAGE_RSOCKET_ROUTING | Route metadata |
| MESSAGE_RSOCKET_AUTHENTICATION | Authentication metadata |
| MESSAGE_RSOCKET_TRACING_ZIPKIN | Tracing metadata in supported Zipkin format |
| APPLICATION_JSON | JSON-encoded metadata or data content |

The enum names are names in the Java library; the MIME type values on the wire are the corresponding strings in the registry. Do not guess identifiers from enum declaration order because the registry can expand and declaration order is not a wire contract.

MESSAGE_RSOCKET_COMPOSITE_METADATA is the MIME type declaring the format for the entire metadata region in SETUP. It is not a regular entry nested inside that composite metadata itself.

### Custom MIME Type

If the highest bit is 0, the remaining seven bits represent the MIME type length minus one. The following bytes contain the MIME type in US-ASCII.

~~~text
0 | (MIME type length - 1)
    followed by MIME type bytes
~~~

This format can represent MIME types from 1 to 128 bytes long. After the header and MIME type string, the entry contains a 24-bit metadata content length followed by the actual content.

Example custom MIME type:

~~~text
application/vnd.acme.tenant-v1+json
~~~

A custom MIME type should have a stable, namespaced name and reflect the schema version if the structure may change. Both sides must agree on both the MIME type and content format; both using JSON does not mean two different JSON schemas can decode interchangeably.

### Length Limits and Data Validation

An entry's content length is represented as 24 unsigned bits, so this field ranges from 0 to 16,777,215 bytes. The practical limit for a message also depends on frame limits, fragmentation configuration, memory, and application policy.

The parser must verify:

- Enough bytes exist to read the MIME type header.
- If it is a custom MIME type, the MIME type string bytes fit within the metadata region.
- Three bytes exist to read the content length.
- The declared length does not exceed the remaining bytes.
- The MIME type and content schema are supported by the application.

Never read past the buffer or trust a length sent by a peer without validation. Metadata may come from an untrusted client.

## 4. Common Metadata Types in a Payload

Each entry has a dedicated purpose and must be decoded according to its corresponding format.

| Metadata Type | MIME Type | Typical Content |
|---|---|---|
| Routing | message/x.rsocket.routing.v0 | One or more route tags |
| Authentication | message/x.rsocket.authentication.v0 | Authentication type and credentials |
| Tracing | message/x.rsocket.tracing-zipkin.v0 | Trace ID, span ID, and tracing flags |
| Custom tenant | application/vnd.acme.tenant-v1+json | Tenant ID and scope information |
| Custom correlation | application/vnd.acme.correlation-v1+json | Correlation ID or request context |

### Routing Metadata

Routing metadata specifies which route a request should be dispatched to. In Spring, calling route on RSocketRequester creates routing metadata in the RSocket format supported by the framework:

~~~java
requester
    .route("orders.get")
    .data(new GetOrderRequest("order-42"))
    .retrieveMono(OrderView.class);
~~~

The route is sent in metadata, while GetOrderRequest is encoded in data. Because routing is a metadata entry, it can coexist with tenant, authentication, and tracing in composite metadata.

### Authentication Metadata

Authentication metadata has its own standard MIME type. Its content has an authentication structure consisting of the authentication type and corresponding credentials. For example, bearer authentication carries a token according to the Authentication extension format.

Do not send an arbitrary token string and assume it automatically becomes valid authentication metadata. Use AuthMetadataCodec or the corresponding security integration to encode in the proper format. On the receiving side, credentials must be verified and converted into a principal or authentication context according to the application's security mechanism.

### Tracing Metadata

Tracing metadata carries trace/span identifiers and information needed to link a request with downstream operations. RSocket Java provides TracingMetadataCodec for the supported tracing format.

Tracing metadata should be derived from the current tracing context. Do not generate a new trace ID at each layer if the goal is to link a single trace across the request.

### Application Metadata

Application metadata uses system-defined MIME types, such as tenant or correlation. Its content can be JSON, CBOR, or a custom binary format. A metadata entry should have one clear responsibility and a stable schema.

Do not use tenant metadata as proof of authentication. A client-sent tenant ID is only request data; the server must verify whether the authenticated principal is permitted to access that tenant.

## 5. Sending Multiple Metadata Entries with Spring RSocketRequester

Spring RSocketRequester provides a fluent API to send data and metadata as objects. The connection's metadata MIME type defaults to Composite Metadata in current Spring configurations, allowing multiple pairs of metadata values and MIME types in a single request. You can also declare it explicitly to make the connection contract clearer.

With low-level RSocket Java, RSocketConnector defaults to metadata MIME type application/binary. When constructing composite metadata manually with ByteBuf, configure the composite MIME type in SETUP before sending:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .metadataMimeType("message/x.rsocket.composite-metadata.v0")
    .dataMimeType("application/json");
~~~

Spring RSocketRequester has its own defaults as described above; do not infer RSocketConnector's defaults from RSocketRequester.

The example below sends a route along with tenant metadata and correlation metadata. The metadata objects are encoded using suitable encoders registered in RSocketStrategies.

~~~java
private static final MimeType COMPOSITE_METADATA =
    MimeTypeUtils.parseMimeType(
        "message/x.rsocket.composite-metadata.v0"
    );

private static final MimeType TENANT_METADATA =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.tenant-v1+json"
    );

private static final MimeType CORRELATION_METADATA =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.correlation-v1+json"
    );

RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
    .build();

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .metadataMimeType(COMPOSITE_METADATA)
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .tcp("localhost", 7000);

Mono<OrderView> response = requester
    .route("orders.get")
    .metadata(new TenantMetadata("tenant-17"), TENANT_METADATA)
    .metadata(
        new CorrelationMetadata("corr-8f31"),
        CORRELATION_METADATA
    )
    .data(new GetOrderRequest("order-42"))
    .retrieveMono(OrderView.class);
~~~

TenantMetadata, CorrelationMetadata, GetOrderRequest, and OrderView are application DTOs. The example assumes the Jackson encoder/decoder can handle the metadata DTOs. If using a different format, register the corresponding encoder and decoder.

Each metadata call adds a value and MIME type pair. The route call adds routing metadata. When sending, Spring converts these values into composite metadata in the configured format. Request data is still encoded separately using the data MIME type.

### Sending Authentication Metadata

If the application uses low-level RSocket Java to construct an authentication entry manually, AuthMetadataCodec can be used. Bearer token example:

~~~java
ByteBuf authContent =
    AuthMetadataCodec.encodeBearerMetadata(
        allocator,
        accessToken.toCharArray()
    );

CompositeMetadataCodec.encodeAndAddMetadata(
    compositeMetadata,
    allocator,
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION,
    authContent
);
~~~

The snippet above illustrates creating content according to the Bearer Authentication extension and adding it as an entry with the authentication MIME type. In Spring Security applications, prefer configuring the metadata encoder and authentication mechanism provided by the security integration so requester and responder share the same contract.

Do not log tokens or authentication content. When using TCP or WebSocket over untrusted networks, configure TLS/WSS and verify peer identity according to your deployment architecture.

## 6. Registering and Reading Metadata on the Spring Responder Side

The responder must know how to decode each MIME type the application intends to use. Spring provides MetadataExtractor to convert serialized metadata into name-value pairs. Handlers can receive these values as headers using @Header or read the map using @Headers.

Spring has built-in support for composite metadata and routing metadata. Routing is decoded into the route value. For custom MIME types, a matching Decoder is needed and the MIME type must be registered in MetadataExtractor.

~~~java
private static final MimeType TENANT_METADATA =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.tenant-v1+json"
    );

private static final MimeType CORRELATION_METADATA =
    MimeTypeUtils.parseMimeType(
        "application/vnd.acme.correlation-v1+json"
    );

@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
        .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                TENANT_METADATA,
                TenantMetadata.class,
                "tenant"
            );
            registry.metadataToExtract(
                CORRELATION_METADATA,
                CorrelationMetadata.class,
                "correlation"
            );
        })
        .build();
}
~~~

Once registered, the handler can receive the decoded metadata:

~~~java
@Controller
class OrderController {

    @MessageMapping("orders.get")
    Mono<OrderView> getOrder(
            GetOrderRequest request,
            @Header("tenant") TenantMetadata tenant,
            @Header("correlation") CorrelationMetadata correlation) {

        return orderService.findVisibleOrder(
            tenant.tenantId(),
            request.orderId(),
            correlation.correlationId()
        );
    }
}
~~~

The name in @Header must match the name registered in metadataExtractorRegistry. The example above illustrates extracting custom metadata; routing is handled separately by Spring to select the handler.

In plain Spring configuration, attach RSocketStrategies to RSocketMessageHandler via setRSocketStrategies. With Spring Boot, use the corresponding auto-configuration and ensure the active handler uses the strategies containing the registered MetadataExtractor.

A typical processing flow:

1. Requester sends a payload with route, tenant, and correlation metadata.
2. RSocket receives the frame and separates the metadata region from the data region.
3. The Composite Metadata parser reads each entry based on MIME type and length.
4. MetadataExtractor selects the decoder for registered MIME types.
5. Spring injects decoded values into the handler as headers.
6. The handler checks access permissions and processes the request data.

If a custom MIME type is not registered or lacks a matching decoder, the responder cannot infer the content schema automatically. Configure codecs on the receiving side before using that metadata in a handler.

## 7. Decoding Composite Metadata with RSocket Java

When you need to work directly with Payload and ByteBuf, RSocket Java provides CompositeMetadata to iterate over entries. Example:

~~~java
void inspectMetadata(Payload payload) {
    if (!payload.hasMetadata()) {
        return;
    }

    CompositeMetadata entries =
        new CompositeMetadata(payload.sliceMetadata(), false);

    for (CompositeMetadata.Entry entry : entries) {
        String mimeType = entry.getMimeType();

        if (mimeType == null) {
            // Well-known identifier not recognized by this library version.
            // Skip if optional; if required, apply rejection policy.
            continue;
        }

        ByteBuf content = entry.getContent();

        if (WellKnownMimeType.MESSAGE_RSOCKET_ROUTING
                .getString().equals(mimeType)) {
            // Decode content with the routing metadata codec.
        } else if (WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION
                .getString().equals(mimeType)) {
            // Pass content to the authentication metadata codec.
        } else if ("application/vnd.acme.tenant-v1+json"
                .equals(mimeType)) {
            // Decode content with the application's JSON decoder.
        }
    }
}
~~~

CompositeMetadata iterates over entries in buffer order. An entry with a well-known MIME type not recognized by the current library version may be represented by ReservedMimeTypeEntry; in that case getMimeType() can return null. This is not necessarily corrupted metadata: the identifier may come from a newer registry.

For content that needs decoding, select the codec by MIME type. Do not decode every entry as JSON or String. For example, authentication and routing have their own structures; custom tenant JSON must be handled by the agreed JSON decoder.

### Low-Level Entry Encoding

CompositeMetadataCodec provides methods to add entries to a CompositeByteBuf. You can use a custom MIME type or WellKnownMimeType:

~~~java
CompositeByteBuf compositeMetadata = allocator.compositeBuffer();

ByteBuf tenantBytes = Unpooled.copiedBuffer(
    tenantJson,
    StandardCharsets.UTF_8
);

CompositeMetadataCodec.encodeAndAddMetadata(
    compositeMetadata,
    allocator,
    "application/vnd.acme.tenant-v1+json",
    tenantBytes
);
~~~

When the MIME type is well-known, use the overload accepting WellKnownMimeType. If you only have a MIME type string and want the library to automatically compress it when found in the registry, use encodeAndAddMetadataWithCompression.

The snippet above only adds the tenant entry. To build a complete composite metadata block, continue adding other entries to the same compositeMetadata buffer in the order the application wants to send them. When creating the Payload, pass this buffer as metadata and a separate buffer as data. Manage ByteBuf reference counts according to the Payload lifecycle; do not release or reuse buffers while the payload is still in use.

## 8. Distinguishing Per-Request Metadata from Connection-Level Metadata

Not all metadata has the same scope.

| Mechanism | Scope | When to Use |
|---|---|---|
| Metadata in request/payload | A single request or payload on a stream | Route, tenant, auth context, or tracing tied to the request |
| Metadata in SETUP | Connection initialization | Initial info or connection context |
| METADATA_PUSH | Entire connection, Stream ID 0 | Asynchronous metadata notifications after the connection is established |

Composite Metadata can be used in payload metadata regions if the connection's metadata MIME type is configured accordingly. Metadata Push is a separate connection-level frame; do not confuse it with an extra entry in a request payload.

For example, a tenant context fixed per connection can be established at SETUP, but if a single connection serves multiple tenants or each request has different access rights, tenant scope must be sent and verified at the request level. Do not use metadata push as a substitute for metadata attached to individual requests when requests have different contexts.

## 9. Designing Safe and Compatible Metadata

Composite Metadata makes contracts extensible, yet every entry is still peer-supplied data. Design schemas and trust rules explicitly.

### Separate Responsibilities per Entry

Each metadata type should have one clear responsibility:

- Routing selects the handler.
- Authentication provides credentials for the security mechanism.
- Tracing links spans.
- Tenant describes the requested data scope.
- Correlation helps link logs or results to a request.

Do not lump everything into one large JSON metadata entry if items have different lifecycles, trust levels, or decoders. Conversely, do not create a separate entry for every tiny field if they share one schema and are always used together.

### Data Validation and Authorization

- Validate MIME types and metadata length limits before decoding.
- Reject or ignore unsupported metadata types according to policy.
- Verify tenant ID against the authenticated principal; do not trust a tenant ID merely because the client sent it.
- Do not log access tokens, passwords, or credentials.
- Do not treat metadata as an encryption mechanism. Use TLS over TCP or WSS when data needs protection in transit.
- Limit the number of entries and total metadata size to prevent excessive CPU/memory consumption.
- Ensure codecs only read data matching their exact MIME type; do not try multiple decoders sequentially on the same byte sequence.

### Schema Management and Versioning

For custom metadata, use namespaced and versioned MIME types. For example:

~~~text
application/vnd.acme.tenant-v1+json
application/vnd.acme.correlation-v1+json
~~~

When a schema changes incompatibly, create a new MIME type version or define explicit compatibility rules. Two application versions may connect together without necessarily understanding the same metadata types.

An unrecognized entry can be ignored if it is optional metadata and does not affect correctness. If that entry is required for authentication or proper routing, the responder must reject the request per application policy. Never silently process a request when required security info is missing.

### Ordering and Duplicate Entries

Composite Metadata is a sequence of entries, so appearance order is preserved in the buffer. However, business correctness should not depend on ordering unless the contract explicitly specifies it.

If the same MIME type appears multiple times, define a clear policy: allow only one entry, take the first/last entry, or support a list. Avoid letting different layers interpret duplicate entries differently, especially for tenant or authentication metadata.

## 10. Testing Composite Metadata

Testing should cover both wire structure and how the application uses decoded metadata.

| Case | What to Verify |
|---|---|
| Single well-known entry | MIME identifier and content are read properly |
| Single custom MIME entry | MIME type length and content are decoded properly |
| Multiple consecutive entries | All entries are read in order |
| Routing plus custom metadata | Spring selects the right handler and extracts the right headers |
| Unsupported metadata type | Optional entry is ignored or required entry is rejected per policy |
| Invalid entry length | Parser detects truncated or out-of-bounds data |
| Repeated entries | Behavior matches application rules |
| Payload without metadata | Handler handles missing metadata explicitly |
| Invalid credentials | Security layer rejects the request |

A Spring-layer integration test example should confirm that the handler receives the right tenant and correlation from two different metadata MIME types:

~~~java
StepVerifier.create(
    requester.route("orders.get")
        .metadata(
            new TenantMetadata("tenant-17"),
            TENANT_METADATA
        )
        .metadata(
            new CorrelationMetadata("corr-8f31"),
            CORRELATION_METADATA
        )
        .data(new GetOrderRequest("order-42"))
        .retrieveMono(OrderView.class)
)
.expectNextMatches(order ->
    order.tenantId().equals("tenant-17")
)
.verifyComplete();
~~~

Beyond business results, check logs or tracing tests to confirm correlation context is propagated end-to-end. For security tests, prove that the server rejects a tenant outside the principal's permissions rather than only testing that tenant metadata deserialized successfully.

## 11. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Server cannot read composite metadata | Metadata MIME type in SETUP is not composite metadata | Configure metadataMimeType consistently on both sides |
| Only one metadata type is received | Client sent only one entry or server only extracts one MIME type | Check metadata calls and MetadataExtractor configuration |
| Custom metadata does not appear in @Header | MIME type not registered or decoder missing | Register metadataToExtract and appropriate decoder |
| Custom MIME type fails to decode | MIME string not valid US-ASCII or invalid header length | Check MIME type and use CompositeMetadataCodec |
| MIME type returns null when iterating entries | Well-known identifier not yet in this library version's registry | Check reserved entry and decide whether to upgrade/forward |
| Authentication rejected | Content does not match Authentication extension or invalid credentials | Use AuthMetadataCodec/Spring Security metadata encoder and validate on server |
| Metadata corrupted after buffer release | ByteBuf slice retained beyond payload lifecycle | Copy or retain buffer properly and release exactly once |
| Server processes wrong tenant | Trusting client-supplied tenant metadata without permission check | Bind tenant to the authenticated principal |

## 12. Practical Implementation Workflow

When adding a metadata type to an RSocket system, follow this sequence:

1. Determine whether the information belongs in metadata or data. Metadata suits control context; core business content should live in data.
2. Choose a standard MIME type if an extension already exists. Only create a custom MIME type when the application needs a custom schema.
3. Choose an encoding for the content, such as JSON, CBOR, or a specialized binary format.
4. Configure the connection's metadata MIME type as Composite Metadata on both requester and responder.
5. Register the encoder on the sender side and decoder/MetadataExtractor on the receiver side.
6. Define policies for missing, duplicate, unsupported, or malformed entries.
7. Test requests with multiple metadata types, requests without metadata, and untrusted input cases.
8. Review metadata size, logging, TLS, and access controls before deployment.

Composite Metadata lets independent components add context to an RSocket request together. When each entry has a clear MIME type, schema, decoder, and trust policy, the system can extend metadata without coupling data payloads to each type of context.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Composite Metadata extension](https://github.com/rsocket/rsocket/blob/master/Extensions/CompositeMetadata.md)
- [Spring Framework: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket Java: CompositeMetadata](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/metadata/CompositeMetadata.html)
- [RSocket Java: CompositeMetadataCodec](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/metadata/CompositeMetadataCodec.html)
- [RSocket Java: WellKnownMimeType](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/metadata/WellKnownMimeType.html)
