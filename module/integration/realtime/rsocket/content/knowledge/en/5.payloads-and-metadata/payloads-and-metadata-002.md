# Declaring Data and Metadata MIME Types in SETUP

When two applications open an RSocket connection, they need to agree on how to interpret the data and metadata sent over that connection. RSocket performs this declaration in the `SETUP` frame using two MIME types: one for data and one for metadata. Declaring them properly helps both sides select the right codecs, decode payloads consistently, and understand control information such as routes, correlation IDs, or authentication credentials.

In the `INTEGRATION_REALTIME_RSOCKET` module, Java clients and servers typically use Spring Boot with Reactor to exchange payloads over TCP or WebSocket. Therefore, it is important to understand how `SETUP` describes formats at the connection level, how data MIME types differ from metadata MIME types, and when to use composite metadata to carry multiple types of metadata within the same payload.

## 1. An RSocket Payload Consists of Data and Metadata

An RSocket payload can contain two independent parts:

- **Data:** the main content of the message, such as a request object, a query result, a sensor event, or a control command.
- **Metadata:** information describing or controlling how data is processed, such as a route, correlation ID, authentication info, tracing, or application protocol version.

For example, a request can carry order lookup information as data and the route `orders.find` plus a correlation ID to match the response to the request as metadata:

```text
Payload
|-- Data
|     { "orderId": "A-17" }
|
|-- Metadata
      route: orders.find
      correlationId: trace-123
```

Data and metadata can use different formats. Data is often encoded as JSON, CBOR, or binary bytes. Metadata can be a simple string, a binary structure, or a container holding multiple metadata entries with distinct MIME types.

RSocket transmits payloads as bytes. The protocol does not automatically convert a Java object into JSON, nor does it automatically know whether a byte sequence represents `OrderQuery` or `DeviceEvent`. The application and codec libraries are responsible for encoding, decoding, and validating content structure.

## 2. Role of the SETUP Frame

`SETUP` is the frame that initializes an RSocket connection. The peer that actively opens the connection sends this frame to announce initial parameters to the other peer. In the common client/server model, the client sends `SETUP` to the server; at the protocol level, RSocket is bidirectional, so whichever side initiates the connection is the one that sends this frame.

`SETUP` is a connection-level frame and uses stream ID `0`. It is sent at the beginning of the connection, before application interactions on separate streams are used. In addition to lifetime and keepalive parameters, the frame declares MIME types for data and metadata.

```mermaid
sequenceDiagram
    participant I as Connection initiator
    participant R as Responder
    I->>R: SETUP (stream ID 0)
    Note over I,R: Declare data MIME type and metadata MIME type
    Note over I,R: If setup is valid, connection is ready for interactions
    I->>R: REQUEST_RESPONSE or REQUEST_STREAM
    R-->>I: PAYLOAD per declared MIME types
```

Important fields in `SETUP` include:

| Field | Meaning |
| --- | --- |
| Protocol version | The RSocket protocol version used by the initiator. |
| Keepalive interval | The interval proposed by the initiator between `KEEPALIVE` frames. |
| Max lifetime | The maximum duration before a peer considers the connection dead if no scheduled keepalive is received. |
| Metadata MIME type | The format or container used to interpret payload metadata on the connection. |
| Data MIME type | The format used to interpret the data portion of payloads on the connection. |
| Setup payload | An optional payload carrying data and metadata right during connection setup, such as initialization info or client identification. |

MIME types in `SETUP` are connection-level declarations. The data MIME type applies to the data portion of payloads in both exchange directions; the metadata MIME type describes how the metadata portion is interpreted. Declaring a metadata MIME type is still required even if the setup payload carries no metadata. This is not a negotiation where the server chooses formats on behalf of the client: the initiator sends its choice, and the peer must support it and handle it compatibly. If the two sides cannot share a common format, the connection may be rejected or payloads may fail to decode properly, depending on when and how the implementation detects the mismatch.

## 3. Data MIME Type

The data MIME type describes the format of the data portion of a payload. Common examples:

| MIME Type | Typical Content |
| --- | --- |
| `application/json` | JSON objects or data structures. |
| `application/cbor` | Binary CBOR data, often more compact than JSON in some cases. |
| `application/octet-stream` | Raw binary bytes not tied to a specific application-level structure. |
| `text/plain` | Plain text. |
| `application/protobuf` | Protocol Buffers messages per application convention. |

For example, if the initiator declares `application/json`, both sides must use matching codecs to encode and decode data as JSON. If the client sends JSON bytes while the server decodes them as CBOR, the content will not be interpreted correctly even though the transport connection remains active.

A MIME type only describes the content format. It does not perform serialization itself, does not validate schemas, and does not guarantee valid data. A payload with MIME type `application/json` can still contain malformed JSON or miss required fields. The application must validate data after decoding.

If a connection handles multiple business object types, it is usually best to use one common data format such as JSON or CBOR and represent the message type in the data structure, route, or a discriminator field. Do not send bytes in arbitrary formats without a convention for the receiver to know how to decode them.

Example JSON data:

```json
{
  "deviceId": "sensor-17",
  "sequence": 42,
  "temperature": 27.5
}
```

This object can be encoded into UTF-8 bytes by a JSON encoder. The receiver selects a JSON decoder based on the MIME type configuration and converts the content into the corresponding Java type.

## 4. Metadata MIME Type

The metadata MIME type describes how the metadata portion of a payload is interpreted. Metadata typically contains control or contextual information for routing and processing data, such as:

- A route to select a handler, such as `inventory.lookup`.
- A correlation ID to match requests and responses.
- Authentication credentials or a verified identity.
- Trace context to track a request across multiple services.
- A tenant ID or data contract version according to system conventions.

If metadata only has a single format, the connection can declare the corresponding MIME type for the entire metadata portion. However, in real-world RSocket applications, a payload often needs multiple metadata items with different purposes and formats. In such cases, composite metadata is a common choice.

### Single Metadata

With single metadata, the entire metadata section is interpreted according to the MIME type declared in `SETUP`. For example, if the metadata MIME type is `text/plain`, the application can use a string as metadata. If a custom MIME type is used, both sides must understand the same structure and encoding rules.

This style works well when the application has exactly one simple metadata block. It becomes limiting when route, authentication, tracing, and correlation ID must all be carried simultaneously, each with its own structure.

### Composite Metadata

Composite metadata allows one metadata section to contain multiple entries. Each entry has its own MIME type and content. The MIME type of the composite container is:

```text
message/x.rsocket.composite-metadata.v0
```

In `SETUP`, the initiator declares this container MIME type as the connection's metadata MIME type. Inside composite metadata, each entry can represent a separate metadata type, such as routing metadata or a custom metadata item.

```text
Composite metadata
|-- Entry 1
|     MIME type: message/x.rsocket.routing.v0
|     Value: inventory.lookup
|
|-- Entry 2
|     MIME type: text/plain
|     Value: correlation-123
|
|-- Entry 3
      MIME type: application/json
      Value: { "tenant": "north" }
```

The diagram above illustrates the conceptual structure. On the wire, composite metadata has specific framing and entry-encoding rules; use the RSocket library's encoder/decoder instead of manually assembling bytes after the illustration.

Some common metadata MIME types:

| MIME Type | Purpose |
| --- | --- |
| `message/x.rsocket.composite-metadata.v0` | Container holding multiple metadata entries. |
| `message/x.rsocket.routing.v0` | Routing metadata, typically carrying the route. |
| `message/x.rsocket.authentication.v0` | Metadata for authentication mechanisms per RSocket conventions. |
| `text/plain` | Simple text metadata per application convention. |
| `application/json` | JSON-structured metadata per application convention. |

Composite metadata is especially useful when routes and other contextual information appear together in a single request. Having multiple entries does not mean every entry is used by every handler; each component should only read the metadata types it understands and is authorized to process.

## 5. Distinguishing MIME Types in SETUP from Entry MIME Types

A common point of confusion is that the container MIME type and the MIME type of an entry inside composite metadata serve different roles:

| Location | Example | Role |
| --- | --- | --- |
| Data MIME type in SETUP | `application/json` | Selects how the payload's data portion is interpreted. |
| Metadata MIME type in SETUP | `message/x.rsocket.composite-metadata.v0` | Indicates that the metadata portion is a composite container. |
| Composite entry MIME type | `message/x.rsocket.routing.v0` | Specifies the format and meaning of a single metadata item inside the container. |

For example, a request can use JSON for data and composite metadata for metadata. Inside composite metadata, the route is encoded using the routing MIME type, while the correlation ID is encoded using a text convention. Do not set the metadata MIME type in `SETUP` to `message/x.rsocket.routing.v0` if the application intends to send multiple composite entries; otherwise, the peer will interpret the entire metadata section as a single routing metadata block.

## 6. Setup Payload and Per-Request Metadata

`SETUP` can carry an optional initial payload. This payload's data is encoded according to the declared data MIME type; its metadata is interpreted according to the declared metadata MIME type. Applications can use the setup payload to send information needed as soon as the connection starts, such as client version or agreed initialization details.

Setup metadata is only sent during connection establishment. It does not replace per-request metadata. For example, a client can send its identity or session context in the setup payload, and then each request still carries its own route, correlation ID, and business data.

| Metadata Type | Timing | Examples |
| --- | --- | --- |
| Setup metadata | When creating the connection | Client info, initial authentication info, application-agreed capabilities. |
| Request metadata | With each interaction | Route, correlation ID, trace context, tenant, or per-request access permissions. |
| Metadata Push | During connection lifecycle | Connection-level metadata sent separately via RSocket's Metadata Push mechanism. |

Metadata Push is a connection-level frame, distinct from metadata attached to a stream's payload. The connection-level metadata MIME type declared in `SETUP` tells the peer how to interpret metadata sent via this mechanism. Do not use Metadata Push as a substitute for ordered business data or metadata that must be accurately tied to individual requests.

## 7. Configuring MIME Types in Spring Boot

Spring provides `RSocketRequester` to build clients and `RSocketStrategies` to manage encoders/decoders. When building a requester, set the data MIME type and metadata MIME type to match the server's conventions.

Example using JSON for data and composite metadata for metadata:

Assume the `rsocketStrategies` variable has already been configured with suitable encoders/decoders for JSON and the metadata types used by the application.

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;

MimeType compositeMetadata = MimeTypeUtils.parseMimeType(
    "message/x.rsocket.composite-metadata.v0"
);

RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .metadataMimeType(compositeMetadata)
    .rsocketStrategies(rsocketStrategies)
    .connectTcp("localhost", 7000)
    .block();
```

In this example, `dataMimeType` selects the data format. `metadataMimeType` selects the composite container so request metadata can hold multiple entries. `rsocketStrategies` provides the corresponding codecs to convert Java objects to bytes and back. `connectTcp` opens a TCP connection; if using WebSocket, choose the WebSocket connection method corresponding to your Spring version.

Calling `.block()` here illustrates waiting for requester creation to complete in a simple startup snippet. Do not call `block()` on an event loop or inside a reactive request-processing path, because blocking operations can degrade throughput for other streams.

If configuring custom codecs, ensure the encoder and decoder match the MIME type. For instance, `application/json` requires a JSON encoder/decoder; `application/cbor` requires CBOR codecs. Configuring a MIME type without a matching codec does not make Spring automatically know how to convert objects.

## 8. Sending Requests with a Route and Additional Metadata

When the metadata MIME type is composite, a request can carry a route and custom metadata at the same time. For example:

```java
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

Mono<ProductView> result = requester
    .route("inventory.lookup")
    .metadata("trace-123", MimeTypeUtils.TEXT_PLAIN)
    .data(new ProductQuery("SKU-17"))
    .retrieveMono(ProductView.class);
```

In this example:

- `.route("inventory.lookup")` adds routing metadata to select the corresponding handler.
- `.metadata("trace-123", MimeTypeUtils.TEXT_PLAIN)` adds a plain-text metadata entry.
- `.data(new ProductQuery(...))` provides data encoded according to the configured data MIME type.
- `.retrieveMono(ProductView.class)` requests at most one response and decodes it into `ProductView`.

The route and additional metadata are two distinct metadata entries. When using composite metadata, entries can be encoded separately and read by the peer according to each entry's MIME type. Both client and server must follow the same conventions for route names, metadata types, and value interpretation.

## 9. Compatibility Between Peers

A connection can open successfully at the TCP or WebSocket layer and still fail when decoding payloads. The root cause is usually that the two sides do not agree on MIME types, codecs, or data structures.

Check the following points when designing the connection contract:

1. The initiator declares a data MIME type supported by the server.
2. Both sides agree on whether the metadata MIME type is a single format or composite metadata.
3. If using composite metadata, both sides understand the MIME type and structure of every required entry.
4. JSON, CBOR, or binary formats have compatible encoders/decoders on both sides.
5. DTO fields have version compatibility rules, default values, and handling for unrecognized fields.
6. Setup payloads and request metadata are not confused in terms of timing and scope.

MIME types are part of the connection contract. If you need to change the data format or metadata packaging, roll out the change in a controlled manner on both sides. Do not change an encoder in just one service and expect the peer to auto-detect the new format.

### Handling Incompatibility

If a peer rejects setup or cannot use the parameters in `SETUP`, the connection may be rejected with a setup error. If setup is accepted but a later payload cannot be decoded, the error may surface at the payload-processing or application layer. Therefore, log diagnostic information such as data MIME type, metadata MIME type, route, and error type; avoid logging full sensitive payloads or authentication tokens.

When evolving contracts, you can use a version in the DTO or metadata to support multiple versions during a transition period. An application version does not replace a MIME type: the MIME type tells how to decode bytes, whereas the business version specifies the structure and meaning of the data after decoding.

## 10. Security and Sensitive Data in Metadata

Metadata is often used for authentication info, tenant context, tracing, or routing, so it can contain sensitive data. A MIME type only describes format; it does not encrypt, sign, or authenticate metadata content.

Principles to apply:

- Use TLS when connecting over untrusted networks to protect data in transit.
- Include only fields necessary for routing or processing in metadata; avoid stuffing full user profiles or application secrets into metadata.
- Do not log tokens, passwords, or full authentication payloads.
- Verify metadata on the server; do not treat client-sent tenant IDs, user IDs, or roles as proof of access rights.
- Limit metadata size and validate input values to prevent memory or parser abuse.

Authentication credentials sent in setup metadata are scoped to connection creation. If credentials expire or permissions change, the application needs rules to refresh them, open a new connection, or verify permissions per request depending on the security model. Do not assume setup metadata automatically updates with the user session.

## 11. Testing MIME Types and Codecs

Testing should not only confirm that a connection opens successfully. You must verify that data and metadata are actually encoded and decoded according to the declared MIME types.

Test cases should include:

- Client and server both using `application/json`, sending and receiving DTOs with expected values.
- Incompatible data MIME types detected and producing diagnosable errors.
- Single metadata decoded according to the correct MIME type.
- Composite metadata with multiple entries; route and custom metadata read properly.
- Setup payload decoded according to the MIME types declared in `SETUP`.
- Request metadata differing from setup metadata in scope and timing.
- Schema-invalid data or metadata missing required fields handled safely.
- Logs not exposing tokens or sensitive data when decoding errors occur.

For example, testing a JSON pipeline with Reactor can verify values after decoding:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class ProductQueryTest {
    @Test
    void returnsDecodedProduct() {
        Mono<ProductView> response = productClient.lookup("SKU-17");

        StepVerifier.create(response)
            .assertNext(product -> {
                assertEquals("SKU-17", product.sku());
                assertNotNull(product.name());
            })
            .verifyComplete();
    }
}
```

This is an example checking at the client layer after the codec has decoded the response. For integration tests, run both an RSocket server and requester to verify that MIME types in `SETUP`, codecs, and composite metadata are compatible end-to-end.

## 12. Common Mistakes

**Confusing MIME types with codecs.** Declaring `application/json` only describes the format. An encoder/decoder is still required to convert between bytes and objects.

**Using a single metadata MIME type while sending composite metadata.** If the whole metadata section is declared as a single type, the peer will interpret it as that type and will not automatically parse composite entries.

**Confusing the container MIME type with an entry MIME type.** `message/x.rsocket.composite-metadata.v0` is the container format; `message/x.rsocket.routing.v0` describes a routing entry inside the container.

**Assuming MIME types are auto-negotiated.** The initiator declares them in `SETUP`; both sides must be compatible according to the agreed contract.

**Putting everything into setup metadata.** Setup metadata is connection-scoped. Routes and correlation IDs usually belong to individual requests and should be sent in the corresponding request's metadata.

**Treating metadata as trusted.** Metadata coming from the client must still be authenticated and authorized on the server. MIME types do not provide security.

**Only testing that a TCP connection opens successfully.** A working transport does not prove codecs, schemas, and metadata are compatible. Actual payloads must be tested.

## 13. Key Takeaways

- `SETUP` is a connection-level frame with stream ID `0`, sent by the initiator at the start of an RSocket connection.
- Data MIME type describes the format of the data portion; metadata MIME type describes how the metadata portion is interpreted.
- MIME types do not automatically serialize, deserialize, validate schemas, or protect content.
- `application/json`, `application/cbor`, and `application/octet-stream` are commonly used data MIME type examples.
- `message/x.rsocket.composite-metadata.v0` allows a metadata section to hold multiple entries with separate MIME types.
- Setup payloads are sent when creating a connection; request metadata is sent per interaction; Metadata Push is a separate connection-level frame.
- In Spring Boot, `RSocketRequester.Builder` configures data MIME type and metadata MIME type; `RSocketStrategies` supplies compatible encoders/decoders.
- Both sides must agree on MIME types, codecs, DTO structures, and metadata rules; test incompatibility cases as well as protection of sensitive data.
