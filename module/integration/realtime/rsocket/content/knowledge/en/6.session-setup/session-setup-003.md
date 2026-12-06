# Setup Data and Setup Metadata for Exchanging Initial Information

When a new RSocket connection is created, both peers must agree on protocol parameters before exchanging business requests. The connection-initiating peer sends a `SETUP` frame to announce the protocol version, keepalive policy, and how data/metadata are encoded. In this frame, the application can additionally send **setup data** and **setup metadata** to introduce initial connection information.

These two pieces of data belong to the **entire connection** scope. They help the responder identify the peer's context as soon as the connection starts, such as application version, client capabilities, tenant, or connection-level authentication information. They do not replace the payload and metadata of individual requests.

## 1. When Does the SETUP Frame Appear?

For a new RSocket connection, the basic sequence is:

1. The client opens a TCP or WebSocket transport to the server.
2. The client sends a `SETUP` frame with stream ID equal to `0`.
3. The server checks compatibility and connection-acceptance policy. The server can reject with a `REJECTED_SETUP` error if it does not accept setup.
4. Once setup succeeds, both peers can start RSocket interactions, unless leasing requires waiting for `LEASE`.

```mermaid
sequenceDiagram
    participant C as Client / initiating peer
    participant S as Server / receiving peer
    C->>S: Open TCP or WebSocket
    C->>S: SETUP (stream ID = 0)
    Note over C,S: Version, keepalive, MIME types,
    Note over C,S: setup metadata and setup data (if any)
    alt Server accepts
        Note over C,S: RSocket connection ready
        C->>S: REQUEST_RESPONSE or other interaction
        S-->>C: PAYLOAD / response
    else Server rejects
        S-->>C: ERROR (REJECTED_SETUP)
    end
```

`SETUP` is a connection-level control frame, not a business request. It is sent once when initializing a new connection. Subsequent requests use separate stream IDs and carry their own payloads.

## 2. What Information Does SETUP Carry?

Besides setup data and setup metadata, the `SETUP` frame also contains the parameters needed for both ends to operate the same protocol:

| Component | Meaning |
|---|---|
| Protocol version | Major and minor version the client wants to use |
| Time between KEEPALIVE frames | Interval the client expects to send keepalives, in milliseconds |
| Max lifetime | Maximum duration the client waits for keepalive from the peer before considering the connection lost, in milliseconds |
| Metadata MIME type | Encoding format for metadata on the connection |
| Data MIME type | Encoding format for data on the connection |
| Setup metadata | Optional metadata attached at connection setup |
| Setup data | Optional data attached at connection setup |

The frame also has flags for capabilities such as resumption and leasing. If resumption is enabled, session-recovery identification info is sent according to protocol rules. These fields belong to connection control; do not confuse them with application content placed in setup data or setup metadata.

A point to remember is that **MIME types are declared separately for data and metadata**. Both peers must have matching encoders/decoders for the agreed formats. A MIME type only describes how to interpret bytes; the MIME name itself does not serialize or deserialize data.

## 3. Setup Data: Initial Application Content

Setup data is the optional data portion in the `SETUP` frame. Applications use it to send an initial payload describing the peer or the capabilities it provides. For example:

- Client application name and version.
- Runtime platform such as web, desktop, or mobile.
- List of features supported by the client.
- Schema version or capability information needing negotiation before receiving requests.

Example of a simple text payload:

```text
app=mobile;version=2.4.0;features=chat,typing-indicator
```

In real systems, setup data can be JSON, CBOR, or a defined structure. When using Java objects, register appropriate encoders and decoders on both sides. Do not put overly large payloads in `SETUP`; this is connection initialization info, not a continuous business data channel.

Setup data is generally suitable for descriptive or capability information. Identity and access permissions should be handled by a dedicated authentication mechanism rather than relying on a text field self-declared by the client.

## 4. Setup Metadata: Context and Control Information

Setup metadata is the optional metadata portion attached to the `SETUP` frame. It usually carries information for establishing or applying policies across the entire connection, for example:

- Connection-level authentication credentials.
- Tenant or organizational scope represented by the connection.
- Tracing context or connection correlation information.
- Dedicated route for the `@ConnectMapping` processing step.

Metadata can use a different format from data. With composite metadata, a single frame can carry multiple independent metadata entries; each entry has its own MIME type. This is the common way to combine routing, authentication, and extension metadata.

In Spring, `RSocketRequester.Builder` supports:

- `setupMetadata(value, mimeType)` to add a metadata entry to `SETUP`.
- `setupRoute(route, routeVars...)` to add a route for the connection step.
- `metadataMimeType(mimeType)` to choose the overall metadata format of the connection.

If multiple metadata entries are needed, or you use both a setup route and other metadata, use composite metadata. Spring Framework uses `message/x.rsocket.composite-metadata.v0` as the default for metadata in `RSocketRequester`.

## 5. Distinguishing Setup Data, Setup Metadata, and Request Payloads

| Criterion | Setup data | Setup metadata | Request data | Request metadata |
|---|---|---|---|---|
| When sent | When establishing a new connection | When establishing a new connection | When initiating each request or sending subsequent payloads | Attached to the corresponding request/payload |
| Scope | Entire connection | Entire connection | One stream or one payload | One stream or one payload |
| Common purpose | Client description, version, capabilities | Connection authentication/context, setup route | Business data | Route, token, trace ID, request context |
| Typical Spring API | `setupData(...)` | `setupMetadata(...)`, `setupRoute(...)` | `data(...)` | `metadata(...)`, `route(...)` |

For example: a mobile app sends `version=2.4.0` in setup data upon connecting. Thereafter, each request to fetch an order still sends `orderId` in request data and the `orders.find` route in metadata. The client version does not need to be repeated in every request if application policy treats it as a connection attribute.

Setup metadata is likewise not automatically attached to every subsequent request. If a request needs a token, trace ID, or specific context, the requester must send metadata in that request or the application must have an explicit context-propagation mechanism.

## 6. Configuring Setup Data and Metadata with Spring RSocketRequester

The following example sends a string as setup data and a text metadata entry. Both use `text/plain`; overall metadata uses composite metadata so it can hold multiple independent entries.

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeType;
import reactor.core.publisher.Mono;

MimeType textPlain = MimeType.valueOf("text/plain");
MimeType compositeMetadata = MimeType.valueOf(
    "message/x.rsocket.composite-metadata.v0"
);

RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(textPlain)
    .metadataMimeType(compositeMetadata)
    .setupRoute("client.connect")
    .setupData("app=mobile;version=2.4.0")
    .setupMetadata("locale=vi-VN", textPlain)
    .tcp("localhost", 7000);
```

In this example:

- `dataMimeType` declares the data format both peers use on the connection.
- `metadataMimeType` declares the overall metadata format.
- `setupRoute` adds the `client.connect` route so the server can select the appropriate connection handler.
- `setupData` sends initial application information.
- `setupMetadata` sends the `locale=vi-VN` metadata entry.
- `tcp` creates a requester using TCP transport. For WebSocket, use the corresponding WebSocket method for the Spring version in use.

In this example, `text/plain` is used for data in both directions. If the application switches to sending JSON or CBOR objects, configure `RSocketStrategies` with the matching encoders/decoders and ensure the receiving side supports the same format.

Calling `tcp(...)` creates a requester, but in Spring the shared connection is usually established lazily upon the first request. Thus, merely creating the `requester` variable may not yet send the `SETUP` frame; subscribing to a request operation triggers the connection process.

Example of the first request:

```java
Mono<String> serverInfo = requester.route("system.info")
    .retrieveMono(String.class);

serverInfo.subscribe(info -> log.info("Connected to {}", info));
```

On the server side, a simple handler can return the corresponding string:

```java
@MessageMapping("system.info")
Mono<String> systemInfo() {
    return Mono.just("rsocket-service");
}
```

When the request executes, the client establishes the transport, sends `SETUP` containing the configured data/metadata, and only then sends the `system.info` request.

## 7. Receiving Setup Data and Metadata on the Server

In Spring, `@ConnectMapping` handles connection-level events, including the `SETUP` frame and subsequent metadata push notifications. The handler can receive the setup payload, extracted metadata, and the `RSocketRequester` representing the newly connected peer.

To read custom metadata as headers, the receiving side must register the corresponding MIME type and decoder with `MetadataExtractor`. Example with `text/plain` metadata:

```java
@Configuration
class RSocketMetadataConfig {

    @Bean
    RSocketStrategies rsocketStrategies() {
        MimeType textPlain = MimeType.valueOf("text/plain");

        return RSocketStrategies.builder()
            .metadataExtractorRegistry(registry ->
                registry.metadataToExtract(
                    textPlain,
                    String.class,
                    "connectionContext"
                )
            )
            .build();
    }
}
```

The handler can receive setup data and mapped metadata:

```java
@Controller
class ClientConnectionController {

    @ConnectMapping("client.connect")
    Mono<Void> onConnect(
            @Payload String setupData,
            @Header("connectionContext") String connectionContext) {

        return Mono.fromRunnable(() ->
            log.info("Peer setup: {}, context: {}", setupData, connectionContext)
        );
    }
}
```

Here `@ConnectMapping("client.connect")` matches `setupRoute("client.connect")`; `@Payload` receives setup data; `@Header` receives the metadata value after `MetadataExtractor` maps MIME type `text/plain` to key `connectionContext`. In a real application, configure encoders/decoders and extractors matching the MIME types used on both ends.

`@ConnectMapping` is a processing step before requests on the connection are served. This handler only returns `void` or `Mono<Void>`, and does not return a response payload like `@MessageMapping`. If setup validation fails and the handler emits an error, the server can reject the connection. Avoid holding setup processing too long waiting for another RSocket request on that same connection; if you need to actively call the peer, decouple that invocation into asynchronous processing after setup completes.

## 8. When to Use Setup Metadata vs. METADATA_PUSH?

Setup metadata suits information available right when the connection is created. However, some connection-level context may change during the connection lifecycle, such as presence state or tracing configuration. RSocket has a `METADATA_PUSH` frame to send connection-level metadata notifications after setup completes.

| Mechanism | Timing | Scope |
|---|---|---|
| Setup metadata | Inside `SETUP` | Initial connection information |
| `METADATA_PUSH` | After connection is established | Connection-level metadata updates/notifications |
| Request metadata | Inside request or payload frames | Request/stream-specific context |

In Spring, `@ConnectMapping` can also handle metadata push. Use `METADATA_PUSH` for connection information that changes after setup, and use request metadata when information is meaningful only to a specific operation.

## 9. Security and Compatibility Considerations

Setup metadata is often used to send connection-level authentication credentials, but placing a token in metadata does not create an authentication mechanism by itself. The server must still validate signatures, expiration, audience, tenant, and corresponding permissions. For transport over untrusted networks, protect the connection with TLS (e.g., WSS) to prevent exposing tokens and metadata contents.

Some practical guidelines:

- Do not treat `setupData` as an authentication source. Fields like `clientId`, `version`, or `device` self-declared by the peer are merely descriptive data.
- Do not log tokens or sensitive metadata. When logging, record only masked identifiers or safe traces.
- Align MIME types, serialization formats, and schemas between both ends. Having the same MIME type with different schemas can still cause decode errors or misinterpretation of data.
- Send only information necessary for the connection lifecycle; data varying per request should go in the corresponding request metadata or payload.
- Keep setup data lightweight. If a payload is large or requires repeated data transfer, use an appropriate request after the connection is ready.
- Handle cases where the server rejects setup, codecs do not support the MIME type, tokens expire, or the client sends an incompatible schema.

## 10. SETUP Verification Checklist

- [ ] Client and server agree on a protocol version supported by both sides.
- [ ] Data MIME type and metadata MIME type are declared accurately.
- [ ] Required encoders/decoders are registered on both sides.
- [ ] Setup data contains only connection-initialization information with a reasonable schema and size.
- [ ] Setup metadata uses a format the server can decode and extract.
- [ ] If using `setupRoute`, the route matches the `@ConnectMapping` pattern on the receiving side.
- [ ] Authentication credentials are verified on the server and the connection is protected by TLS over untrusted networks.
- [ ] Setup metadata is clearly distinguished from per-request metadata and `METADATA_PUSH`.
- [ ] Cases for `REJECTED_SETUP`, MIME type errors, and decode errors have been tested.

Setup data and setup metadata enable peers to exchange context right when a connection is created. Data typically describes the peer or capabilities; metadata carries control, routing, or security information. By cleanly separating connection scope from request scope, applications can establish sessions consistently, reduce redundant data, and control authentication better.

## References

- [RSocket Protocol — SETUP Frame](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocketRequester and Connection Setup](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocket MetadataExtractor](https://docs.spring.io/spring-framework/reference/rsocket.html#rsocket-metadata-extractor)
