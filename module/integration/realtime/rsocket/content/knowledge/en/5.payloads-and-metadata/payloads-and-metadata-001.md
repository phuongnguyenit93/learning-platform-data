# Payload Structure and the Distinct Roles of Data and Metadata

## Learning Objectives

After this lesson, you will be able to:

- Describe an RSocket payload as consisting of data and an optional metadata section.
- Distinguish business data from routing information and request context.
- Explain data MIME types, single metadata, and composite metadata.
- Send data together with metadata from a Java client and understand how Spring maps metadata to a handler.
- Design payloads that are compact, contract-clear, and safe to transmit over realtime connections.

## A Payload Is RSocket's Unit of Data

RSocket provides asynchronous interaction models such as request-response, fire-and-forget, request-stream, and request-channel. Regardless of which model you choose, peers exchange content through a **payload**.

Conceptually, a payload has two independent parts:

- **Data** contains the primary content the application wants to send: a request, a result, an event, or a stream element.
- **Metadata** contains descriptive or contextual information accompanying the payload, such as a route, authentication information, a trace ID, or tenant context.

Metadata is optional. A payload can carry data, metadata, or both, depending on the interaction's purpose. Do not confuse the payload with the entire frame: a frame also contains the frame type, flags, and protocol control information.

```mermaid
flowchart TB
    F["RSocket frame"] --> P["Payload"]
    P --> D["Data: application content"]
    P --> M["Metadata: descriptive / contextual info"]
    D --> D1["Requests, responses, events"]
    M --> M1["Route, auth, trace, tenant, ..."]
```

In a stream, each transmitted data element can carry its own payload. Therefore, metadata can be attached per request or per stream element when context varies from message to message.

## The Distinct Roles of Data and Metadata

The key point is determining which information belongs to the business contract and which information merely provides context for processing.

| Criterion | Data | Metadata |
|---|---|---|
| Role | Content that the handler needs to process | Descriptive or contextual information accompanying the content |
| Examples | Product code, quantity, price, event content | Route, trace ID, authentication info, tenant, locale |
| How it is used | Decoded into a DTO or business data type | Decoded according to the MIME type or metadata codec |
| Impact on business logic | Usually directly determines the processing outcome | Usually supports routing, security, observability, or policy |
| How it evolves | According to the schema of the request, response, or event | According to the metadata contract and integration conventions |

For example, when a client requests a price quote for symbol `ACME`:

- Data can be `PriceRequest(symbol = "ACME")`.
- Metadata can contain the route `prices.quote`, the tenant ID, and a trace ID.

The server uses the route to select the handler, uses the metadata to establish the processing context, and then reads the data to perform the quoting logic.

A field can belong to data or metadata depending on the contract. If `tenantId` is part of the business content that the handler needs to process and persist along with the request, it can belong in data. If it is multi-tenant context used by middleware for authentication and authorization across many handlers, metadata is usually a better fit. Decide based on the field's responsibility, not merely on the field's name.

## How Is Data Encoded?

Data in a payload is transmitted as bytes. Java applications typically work with objects such as DTOs; the RSocket library and codecs convert objects into bytes before sending and decode bytes on the receiving end.

Common formats include:

- JSON: human-readable and easy to inspect during development and integration.
- CBOR: a binary representation of a data model similar to JSON.
- Protocol Buffers: explicit schema and compact binary representation.
- Custom binary data: suitable when both sides have agreed on a proprietary format.

RSocket does not require data to be JSON. Both sides must agree on the codec, schema, and MIME type to interpret the same byte sequence in the same way.

### Data MIME Type

When establishing a connection, the two peers exchange default MIME types for data and metadata in the SETUP information. The data MIME type indicates the format of the data section so the implementation can select the appropriate codec. For example, an application can use `application/json` for JSON DTOs or a MIME type matching the chosen binary format.

A MIME type only describes the content format. It does not by itself define the full schema, validate whether the data is business-valid, or automatically resolve version compatibility. The application still needs to manage schemas, validation, and upgrade rules.

## What Is Metadata Used For?

Metadata adds context to a payload without mixing control fields into business DTOs. Some common categories of metadata:

| Category | Examples | Purpose |
|---|---|---|
| Routing | `prices.quote`, `device.events` | Select the handler or processing destination |
| Authentication | Access token or standard authentication credentials | Identify the caller or peer |
| Tracing | Trace ID, span ID | Correlate logs and traces across services |
| Tenant / context | Tenant ID, locale, client version | Provide processing context |
| Content / protocol hint | Format info or contract version | Assist content interpretation by agreement |

Metadata does not automatically perform these functions. For example, sending an access token in metadata does not mean the server has authenticated the token. The server still needs an authenticator to verify the signature, expiration, issuer, audience, and access permissions according to application policy.

### Routing Metadata

In RSocket, routing is commonly represented using metadata. With Spring, a client can use `route(...)` to declare a logical route:

```java
requester
    .route("prices.quote")
    .data(new PriceRequest("ACME"))
    .retrieveMono(PriceQuote.class);
```

The route specifies which handler should receive the message. It is not a field inside `PriceRequest`, nor is it the server's IP address or port. The connection address identifies the peer; the route identifies the processing destination inside the application.

Spring maps the route to the handler with the matching `@MessageMapping`:

```java
@Controller
class PriceController {

    @MessageMapping("prices.quote")
    Mono<PriceQuote> quote(PriceRequest request) {
        return priceService.findQuote(request.symbol());
    }
}
```

This example focuses only on routing and data. When adding custom metadata, the server must configure a metadata extractor to decode that metadata entry and map it into the parameter or header used by the handler.

## Single Metadata and Composite Metadata

A payload's metadata section can be interpreted according to the metadata MIME type configured for the connection.

### Single Metadata

With single metadata, the entire metadata section is interpreted according to one agreed-upon format. This approach is sufficient when an application only needs one metadata type and both sides control the contract.

For example, two peers can agree that the metadata section is a JSON string containing call context. In that case, both must use the same encoding and decoding rules for JSON in this metadata section.

### Composite Metadata

In practice, a payload may need multiple types of metadata at the same time: route, authentication information, and custom application metadata. Composite metadata allows the metadata section to contain multiple distinct entries; each entry carries its corresponding MIME type and content.

For example, a composite metadata section can consist of:

```text
Composite metadata
├── message/x.rsocket.routing.v0
│   └── prices.quote
├── message/x.rsocket.authentication.v0
│   └── authentication info in the chosen format
└── application/json
    └── {"tenantId":"tenant-42","traceId":"trace-9"}
```

The MIME types in the diagram illustrate different metadata entries; the actual content must follow the format of each extension and the configuration of both sides. Composite metadata has its own MIME type at the metadata section level, while each entry inside carries its own MIME type.

Composite metadata is useful when combining multiple extensions while preserving clear boundaries between different kinds of information. However, both client and server must support the same composite format and the extensions used. Never assume every RSocket client automatically understands every type of metadata.

## Sending Data and Metadata with Spring RSocket

The example below sends a price quote request. Data contains the business information; custom metadata carries the call context. The route is declared separately using `route(...)`.

```java
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

record PriceRequest(String symbol) {}
record PriceQuote(String symbol, long price) {}
record RequestContext(String tenantId, String traceId) {}

Mono<PriceQuote> quote = requester
    .route("prices.quote")
    .metadata(
        new RequestContext("tenant-42", "trace-9"),
        MimeTypeUtils.APPLICATION_JSON
    )
    .data(new PriceRequest("ACME"))
    .retrieveMono(PriceQuote.class);
```

The example assumes `requester` has been configured with a JSON codec for data and metadata, along with composite metadata configuration so that the route and custom metadata can coexist. `metadata(...)` declares the metadata object and the MIME type used to encode that object. `data(...)` declares the business object sent in the payload. `retrieveMono(...)` requests a single response decoded into the specified type.

On the server side, the metadata extractor needs to know which MIME type corresponds to which data type and header name the application wants to use. After mapping, the handler can receive both the decoded data and the extracted metadata. Extractor configuration is part of the contract between both sides; simply sending metadata from the client is not enough for the handler to automatically receive the expected object.

## Per-Payload Metadata vs. Connection-Setup Metadata

Distinguish two scopes:

- **Metadata in SETUP:** exchanged when establishing the connection, typically used for information needed at the connection-session scope.
- **Metadata in payload:** accompanies a single message or stream element, suitable for route, context, or information that changes per request.

Do not put data that is only valid for a single request into connection-level metadata and then assume every subsequent request has the same value. Conversely, information that remains stable for the entire session can be considered at the setup scope if the implementation and application architecture support it.

For request-stream and request-channel, determine whether metadata applies to the whole session or to individual elements. For example, a session's tenant may remain constant, whereas trace context or identifying information for each event may change per payload.

## Design Principles for Data and Metadata

1. **Let data express the business contract.** Anyone reading the DTO should understand the request or event the application is processing.
2. **Let metadata carry context.** Route, tracing, authentication, and cross-cutting information spanning multiple handlers typically belong in metadata.
3. **Keep metadata small and structured.** Large metadata increases transmission overhead on every payload, especially in streams with many elements.
4. **Agree on MIME types and codecs.** Both sides must know how to encode, decode, and handle unsupported formats.
5. **Manage versioning.** Adding metadata fields or changing schemas requires compatibility rules between independently deployed clients and servers.
6. **Validate data on the server.** Do not trust route, tenant ID, role, or token merely because they appear in metadata.
7. **Protect sensitive information.** Use TLS for the appropriate transport, scope token permissions, and avoid logging tokens or sensitive data.
8. **Do not use metadata as a business data store.** Information that needs to be stored, queried, or reused as part of the domain should have a clear place in data or a storage system.

## Common Mistakes When Handling Payloads

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Cannot decode data | Both sides use different codecs or data MIME types | Check MIME type, encoder, decoder, and schema |
| Cannot read custom metadata | Metadata extractor has not mapped the MIME type or target type | Check extractor configuration and actual MIME type |
| Route does not reach handler | Incorrect routing metadata or mismatched handler mapping | Check route name on client and `@MessageMapping` |
| Route works but metadata is missing | Metadata was not sent, composite was not used when multiple entries were needed, or extractor does not recognize the entry | Check metadata section, MIME type, and composite configuration |
| Errors during client/server upgrade | The two versions do not agree on schema or metadata contract | Check compatibility rules and versioned deployment |
| Information leaked through logs | Logging the entire payload or metadata | Mask tokens, restrict logged fields, and control log access |

When investigating issues, inspect three layers separately: data bytes, metadata bytes, and MIME type/codec configuration. This helps isolate whether the fault lies in business content, metadata, or how the two peers interpret the payload.

## Pre-Production Checklist for Payloads

- Does the data accurately describe the business request, response, or event?
- Is the route clearly declared and matched to a handler?
- Which metadata is required for authentication, tracing, or context?
- Does the metadata section use a single format or composite metadata?
- Are the data MIME type and metadata MIME type aligned between both sides?
- Does the server decode and verify metadata before using it for authorization?
- Is metadata overly repetitive or carrying sensitive information?
- Are there tests covering missing metadata, wrong MIME types, malformed payloads, and client/server version mismatches?

When data and metadata have distinct responsibilities, the payload becomes an easy-to-read and extensible communication contract. This is the foundation for implementing RSocket interaction models and adding routing, security, tracing, and flow control without mixing business content with control information.
