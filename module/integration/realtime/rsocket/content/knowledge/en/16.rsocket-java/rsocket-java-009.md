# Sending Connection-Scoped Metadata with metadataPush

Within an RSocket connection, an application may need to update shared context for multiple running interactions, such as locale, configuration version, subscription state, or connection-level tracing information. Attaching the same metadata to every single request requires sending duplicate data and can cause active streams to see inconsistent values. RSocket provides **Metadata Push** to send an asynchronous metadata notification tied to the entire connection.

In the `INTEGRATION_REALTIME_RSOCKET` module, Java and Spring Boot commonly use `RSocketRequester`, Reactor, and composite metadata to communicate over TCP or WebSocket. RSocket Java's `metadataPush(Payload)` API and Spring's `sendMetadata()` send this kind of notification. The receiving side can handle it with `@ConnectMapping`, as this annotation accepts both the initial `SETUP` frame and subsequent `METADATA_PUSH` notifications.

## 1. What Is Metadata Push?

Metadata Push is a one-way message type scoped to the connection. Either the requester or responder can send metadata to the peer after the connection has been established. The message does not belong to a specific request-response, request-stream, or request-channel.

Suitable examples include:

- Client updates locale or timezone shared across subsequent interactions.
- Client notifies the server of the current UI configuration version or subscription filter.
- Server sends a new connection policy or context change notification to the client.
- One side updates trace context or diagnostic information bound to the connection.

Metadata Push does not carry a business data payload. It transmits metadata so the peer can update context or perform a connection-level action. If you need to send a normal data object, choose an appropriate interaction model such as request-response, fire-and-forget, or stream.

## 2. METADATA_PUSH Structure in the Protocol

The `METADATA_PUSH` frame has key characteristics:

- Frame type is `0x0C`.
- Stream ID is always `0`, because the message applies to the entire connection.
- The `M` (Metadata) flag is set.
- The frame contains only metadata, with no data section.
- Because it is a metadata-only frame, the wire format has no Metadata Length field unlike frames supporting both metadata and data.
- The frame is sent asynchronously and does not open a separate application stream.

```mermaid
sequenceDiagram
    participant A as Requester or Responder
    participant B as Peer
    Note over A,B: RSocket connection has completed SETUP
    A->>B: METADATA_PUSH (stream ID = 0)
    Note right of B: Read metadata and update connection context
    A->>B: REQUEST_RESPONSE (stream ID = 1)
    B-->>A: PAYLOAD response (stream ID = 1)
```

A Metadata Push frame has no separate stream ID to correlate with an in-flight request. Nor does it retroactively alter previously sent payloads. The application receives the notification and decides how to apply the metadata to current connection state or subsequent interactions.

## 3. Distinguishing SETUP Metadata, Request Metadata, and Metadata Push

The three ways of sending metadata differ in scope and timing:

| Mechanism | Timing | Scope | Example |
| --- | --- | --- | --- |
| SETUP metadata | When creating the connection | One-time connection initialization | Client identification or initial context. |
| Request metadata | With each request or stream payload | One interaction or specific payload | Route, correlation ID, per-request tenant context. |
| Metadata Push | After the connection is established | Entire connection | Updating locale, configuration, or shared context. |

For example: when a client connects, it sends an initial locale in `SETUP`. When calling `orders.find`, the client might send a dedicated correlation ID in the request metadata. If the user changes locale while the connection remains open and the application wants to update shared context, the client can send a Metadata Push.

Do not use Metadata Push merely to avoid rewriting metadata on every request if that value genuinely varies per request. Conversely, do not send connection-level info on every payload if the application contract defines it as shared, independently updatable context.

## 4. When Should You Use Metadata Push?

Metadata Push fits when information has the following properties:

1. It describes or updates connection state rather than being the result of a specific request.
2. The peer can accept it asynchronously without returning an immediate business response.
3. The information is small enough to fit in metadata and has an agreed structure.
4. The application handles cases where the notification fails, is ignored, or state is not updated as expected.

Do not use Metadata Push in the following cases:

- High-frequency data or a long stream of events; use request-stream or request-channel.
- Commands requiring processing outcomes; use request-response or a dedicated acknowledgement protocol.
- Metadata meaningful only to a single request; attach it to that request.
- Large data or primary business content; use the data region of payloads in an appropriate interaction model.

A good example is notifying `connection.preferences.changed` when a user changes locale and timezone. An unsuitable example is sending individual sensor temperature readings via Metadata Push; that case should use request-stream.

## 5. MIME Types and Composite Metadata

Metadata Push follows the metadata MIME type convention declared in the connection's `SETUP`. In many Spring applications, the default metadata MIME type is composite metadata:

```text
message/x.rsocket.composite-metadata.v0
```

Composite metadata allows a single frame to carry multiple entries, each with its own MIME type. For instance, a Metadata Push might include a route and a JSON context object:

```text
Composite metadata
|-- Routing entry
|     MIME type: message/x.rsocket.routing.v0
|     Route: connection.preferences.changed
|
|-- Context entry
      MIME type: application/json
      Value: { "locale": "vi-VN", "timeZone": "Asia/Ho_Chi_Minh" }
```

The route helps Spring select the matching `@ConnectMapping`. The JSON entry carries the context data. If a single metadata MIME type is used instead of composite metadata, the application must adhere to that single format; you cannot arbitrarily mix routes and entries with different MIME types.

The MIME type only describes how bytes are decoded. Matching encoders and decoders must still be configured on both sides. Metadata received from a peer must also be validated for structure and values before updating application state.

## 6. Sending Metadata Push with RSocketRequester

In Spring, `RSocketRequester.RequestSpec.sendMetadata()` executes a Metadata Push and returns `Mono<Void>`. You can build a request spec with a route and metadata, then call `sendMetadata()` instead of `send()`, `retrieveMono()`, or `retrieveFlux()`.

Example of a client sending a context update:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

public record ConnectionPreferences(
    String locale,
    String timeZone,
    long revision
) {}

Mono<Void> pushPreferences(
        RSocketRequester requester,
        ConnectionPreferences preferences) {

    return requester
        .route("connection.preferences.changed")
        .metadata(preferences, MimeTypeUtils.APPLICATION_JSON)
        .sendMetadata();
}
```

In this example:

- `route(...)` adds routing metadata so the responder selects the handler.
- `metadata(...)` adds a JSON entry into composite metadata.
- `sendMetadata()` sends the Metadata Push frame; there is no data section and no declared response type.

`RSocketRequester` must be created with `RSocketStrategies` containing a suitable JSON encoder. With standard Spring Web configuration, you can register `Jackson2JsonEncoder` and `Jackson2JsonDecoder`. If using a custom MIME type, the encoder/decoder must support that exact MIME type.

`sendMetadata()` returns `Mono<Void>`, so you must subscribe to or compose this Mono in a pipeline for the operation to execute. Do not call `block()` on an event loop or inside a reactive handler. Mono completion is not a business response from the peer; if confirmation that the peer applied the change is required, design a separate acknowledgement.

## 7. Receiving Metadata Push with @ConnectMapping

Spring uses `@ConnectMapping` to handle the `SETUP` frame when a connection starts as well as subsequent Metadata Push notifications. The annotation can declare a route pattern to accept only matching connection events; if no pattern is declared, the handler can match every connection.

Example handler receiving preferences updates:

```java
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.rsocket.annotation.ConnectMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class ConnectionMetadataHandler {

    private final ConnectionPreferencesService preferencesService;

    ConnectionMetadataHandler(ConnectionPreferencesService preferencesService) {
        this.preferencesService = preferencesService;
    }

    @ConnectMapping("connection.preferences.changed")
    Mono<Void> onPreferencesChanged(
            @Header("connectionPreferences") ConnectionPreferences preferences) {

        return preferencesService.update(preferences);
    }
}
```

A `@ConnectMapping` method does not return data to the sender. Its return type must be `void` or `Mono<Void>`. In this example, `connectionPreferences` is the metadata name registered in `MetadataExtractor`; Spring decodes the JSON entry into `ConnectionPreferences` before passing it to the handler.

`@ConnectMapping` also handles `SETUP`. Therefore, if the application has a handler processing both setup and metadata push, design routes and parameters so data may be absent in one of the two frame types. You can separate handlers by route or explicitly check for required metadata entries.

## 8. Registering a Decoder for Custom Metadata

To let Spring convert a JSON entry into a Java type, configure `RSocketStrategies` with encoders, decoders, and register the MIME type in `MetadataExtractor`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.util.MimeTypeUtils;

@Configuration
class RSocketCodecConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
            .metadataExtractorRegistry(registry ->
                registry.metadataToExtract(
                    MimeTypeUtils.APPLICATION_JSON,
                    ConnectionPreferences.class,
                    "connectionPreferences"))
            .build();
    }
}
```

The name `connectionPreferences` in the registration must match the name used in `@Header`. Both requester and responder must configure compatible codecs. If multiple distinct JSON metadata types coexist, use distinct MIME types or design an envelope with a discriminator field to avoid decoding into the wrong type.

In a Spring Boot application, the `RSocketStrategies` bean is used to configure the requester or message handler depending on how it is initialized. Verify that both client and server actually use the configured bean; simply declaring a bean without wiring it into the corresponding RSocket component will not automatically register the decoder for every connection.

## 9. Bidirectional Metadata Push

RSocket is a bidirectional protocol. Both requester and responder can send Metadata Push to the peer. Thus, the client can update context on the server, and the server can also send new connection policies or status back to the client.

On the server side, Spring provides the `RSocketRequester` tied to the connection inside `@ConnectMapping` and `@MessageMapping` methods. You can store the requester per session after setup finishes and use it to push notifications back to the client when needed. The client side must register a responder with `@ConnectMapping` to receive metadata pushes from the server; Spring supports symmetric annotated responders on both client and server.

When storing requesters per connection, manage their lifecycle carefully:

- Bind the requester to an authenticated connection/session.
- Remove the requester from the registry when the connection closes.
- Do not use a disposed requester or one belonging to an old session after reconnect.
- If sending multiple updates concurrently, include a revision or sequence so the peer can detect stale data.

Do not call back on the requester to send other requests while a `@ConnectMapping` handler is still processing `SETUP`. Setup handlers must complete before application requests begin; defer reverse sends until after the connection is ready.

## 10. Lifecycle and Update Ordering

Metadata Push is a connection-level notification; it does not create a separate stream subscription and does not use `REQUEST_N` to throttle individual notifications. If the application sends frequent updates, manage rate and ordering at the application layer.

For example, a client sends two preference changes close together:

```text
revision 10: locale = en-US
revision 11: locale = vi-VN
```

If send commands are created and subscribed concurrently from multiple threads, the application should not rely on call order to infer processing order at the peer. You can serialize sends per connection and include `revision` in the metadata. The peer applies only a revision newer than its current revision, preventing a delayed older update from overwriting newer state.

Metadata Push does not automatically maintain history or durable state. If a peer loses its connection or the application restarts, previously sent state may be gone. Resend the current snapshot on a new connection or use a state-sync request after connecting.

## 11. Metadata Push Has No Business Acknowledgement

Metadata Push is designed as an asynchronous notification, not request-response. The sender does not receive a response payload from the handler proving the receiving application updated successfully.

`Mono<Void>` from `sendMetadata()` lets you compose and observe sending in Spring's API. However, the application should not treat Mono completion as business confirmation that the peer persisted data, updated the session, or finished side effects.

If confirmation is needed, choose one of these approaches:

1. Use request-response with an update route and receive a processing result.
2. Send Metadata Push with an `updateId`, then have the peer send an acknowledgement via a request-response route or a separate stream.
3. Maintain a version/revision and provide a query endpoint for current state so the sender can reconcile.

Choose the approach matching the criticality of the update. Display locale may accept eventual consistency; access permission changes or payment state require stricter confirmation and verification.

## 12. Security and Validation of Received Metadata

Metadata Push can alter context shared across many requests, so a forged or invalid notification can impact the entire connection. Apply the following principles:

- Accept notifications only on authenticated connections bound to an appropriate principal.
- Do not treat self-reported `tenantId`, `userId`, `role`, or permissions sent by the peer as truth without verification.
- Validate schema, size, revision, and allowed values before updating context.
- Do not use Metadata Push to silently escalate privileges; permission changes must be verified through a trusted source.
- Use TLS over untrusted networks and avoid logging tokens or sensitive data.
- Limit send frequency, metadata size, and pending update counts.

If metadata carries credentials, use an agreed authentication format along with rotation/revocation policies. The metadata MIME type only specifies how to decode bytes; it does not encrypt, sign, or authenticate content.

## 13. Load Throttling and Error Handling

Because Metadata Push is not a stream with dedicated demand, applications should avoid using it as a high-frequency data channel. When rapid consecutive changes occur, you can:

- Coalesce multiple changes into the latest snapshot.
- Debounce or throttle updates that do not need immediate sending.
- Serialize sends on each connection.
- Bound queues and drop stale updates superseded by a newer snapshot.
- Monitor send failures, handler rejections, and update latency.

When the peer closes the connection, the metadata send Mono may terminate with an error. The client must handle this as a connection or send error, then resynchronize state on a new connection. Do not retry the same stale metadata indefinitely if a newer revision already exists.

If the handler receiving metadata throws an error, the application must log it and decide the context state. For critical information, do not silently ignore errors and continue handling requests as if the update succeeded. You can mark the context as needing resynchronization or require the sender to push a snapshot via an acknowledged request.

## 14. Testing Metadata Push

Tests should verify that the frame is sent, the handler receives the right metadata, and connection state updates properly.

Cases to cover:

- Metadata Push uses stream ID `0` and carries only metadata.
- Sender uses composite metadata with route and JSON entry; receiver decodes route and DTO accurately.
- `@ConnectMapping` receives Metadata Push after `SETUP` completes.
- Handlers with route patterns process only matching notification types.
- Send `Mono<Void>` completes, without tests mistaking it for a business acknowledgement.
- Metadata with missing fields, wrong types, or exceeding limits is safely rejected.
- Stale revisions arriving after newer revisions do not overwrite current context.
- Rapid consecutive pushes are serialized or coalesced per policy.
- Connection closing mid-send is handled and resynchronized after reconnect.
- Both client and server can send Metadata Push if the application uses bidirectional pushes.
- Sensitive metadata does not appear in logs and update permissions are verified.

Example testing the sender with `StepVerifier`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class MetadataPushSenderTest {
    @Test
    void buildsAndSendsConnectionMetadata() {
        RSocketRequester requester = mock(RSocketRequester.class);
        RSocketRequester.RequestSpec request = mock(RSocketRequester.RequestSpec.class);
        ConnectionPreferences preferences =
            new ConnectionPreferences("vi-VN", "Asia/Ho_Chi_Minh", 12);

        when(requester.route("connection.preferences.changed")).thenReturn(request);
        when(request.metadata(preferences, MimeTypeUtils.APPLICATION_JSON)).thenReturn(request);
        when(request.sendMetadata()).thenReturn(Mono.empty());

        StepVerifier.create(pushPreferences(requester, preferences))
            .verifyComplete();

        verify(requester).route("connection.preferences.changed");
        verify(request).metadata(preferences, MimeTypeUtils.APPLICATION_JSON);
        verify(request).sendMetadata();
    }
}
```

This is a unit test for constructing and executing the `sendMetadata()` call; it does not test frames on the wire or peer handlers. Integration tests should start two real RSocket endpoints, send metadata push over TCP or WebSocket, and verify via a `Sinks.One`/`StepVerifier` on the receiving side that the context update is observed.

## 15. Common Mistakes

**Confusing Metadata Push with request metadata.** Request metadata belongs to a single stream or payload; Metadata Push applies to the entire connection and uses stream ID `0`.

**Sending data in Metadata Push.** The `METADATA_PUSH` frame carries only metadata. Primary business data must use the payload of an appropriate interaction model.

**Expecting a response from the peer.** Metadata Push has no response payload. If business confirmation is needed, use request-response or a separate acknowledgement.

**Using `send()` instead of `sendMetadata()`.** `send()` performs Fire-and-Forget; `sendMetadata()` performs Metadata Push. The two APIs have different frames and scopes.

**Forgetting to register a decoder.** Having a MIME type in composite metadata is not enough; Spring needs encoders/decoders to convert between DTOs and bytes.

**Using `@MessageMapping` to receive Metadata Push.** `@MessageMapping` handles per-stream requests; `@ConnectMapping` handles connection setup and metadata push.

**Putting high-frequency data into metadata push.** There is no per-stream demand for individual notifications; use stream interactions and backpressure for continuous data.

**Treating Mono completion as peer commit.** `Mono<Void>` is not a business acknowledgement. Use a confirmation mechanism if updates are critical.

## 16. Key Takeaways

- Metadata Push is an asynchronous connection-bound metadata notification that can be sent by either requester or responder.
- Frame `METADATA_PUSH` has type `0x0C`, stream ID `0`, metadata flag enabled, and contains no data.
- SETUP metadata initializes the connection; request metadata attaches to individual interactions; Metadata Push updates connection context after setup.
- Spring sends with `RSocketRequester.RequestSpec.sendMetadata()` and receives with `@ConnectMapping`.
- Composite metadata can combine a route with JSON or other format entries; configure encoders/decoders and `MetadataExtractor`.
- `@ConnectMapping` returns only `void` or `Mono<Void>`; handlers should run quickly and return no response payload.
- Metadata Push has no business acknowledgement and does not replace request-response.
- Validate identity, permissions, schema, revision, size, and update rate.
- For continuous data or when backpressure is needed, use request-stream/request-channel; for updates requiring confirmation, use explicit acknowledgements.

## References

- [RSocket Protocol — Metadata Push Frame](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket, @ConnectMapping and RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketRequester.RequestSpec API](https://docs.spring.io/spring-framework/docs/6.0.19/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RequestSpec.html)
- [RSocket Java — RSocket.metadataPush(Payload)](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/RSocket.html)
