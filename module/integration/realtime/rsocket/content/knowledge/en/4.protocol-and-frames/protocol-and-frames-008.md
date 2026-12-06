# METADATA_PUSH and Connection-Scoped Metadata

RSocket can send metadata attached to a single request or send standalone metadata at connection scope. `METADATA_PUSH` is the frame for the second case: one peer sends metadata to the other peer without opening a new request stream. This frame uses `stream ID = 0`, carries metadata only, and has no protocol-level response payload.

The key point is that RSocket merely transports the metadata to the connection peer. What the metadata means, how it is stored as session context, and how it applies to subsequent requests are decided by the application. Thus, `METADATA_PUSH` is useful for time-varying context, but requires clear design around state ownership, security, and update acknowledgment.

## Learning Objectives

After this lesson, learners will be able to:

- Recognize `METADATA_PUSH` and explain why this frame has `stream ID = 0`.
- Distinguish metadata in `SETUP`, per-request metadata, and connection-scoped pushed metadata.
- Describe frame contents, sending direction, and limitations of having no protocol response.
- Design how a receiver validates, interprets, and stores connection-scoped metadata.
- Avoid race conditions, cross-tenant context leaks, and reconnect bugs.
- Call the `RSocket.metadataPush(...)` API and choose request-response when update confirmation is needed.

## 1. Why Is Connection-Scoped Metadata Needed?

Imagine a client opening an RSocket connection to a server to monitor multiple devices. Over that connection, the client can open multiple streams: reading status, receiving continuous measurements, and sending control commands. Certain information may apply broadly across interactions on the connection, such as client context version, default locale, or an authenticated context.

If this information changes while the connection remains open, the application may need to send an update without creating a new business request. `METADATA_PUSH` provides a connection-level frame to deliver that metadata.

For example, the client might announce that the display context switched to locale `vi-VN`. The server receives the metadata, validates the value, and updates the context bound to the connection. Subsequent handlers can read this context if the application is designed to use connection-level defaults.

This is an application-layer convention. `METADATA_PUSH` itself does not automatically change locale, tenant, identity, permissions, or metadata of running streams.

## 2. `METADATA_PUSH` Is a Connection-Level Frame

`METADATA_PUSH` is a frame type in the RSocket protocol. Its core characteristics are:

- **Stream ID equals 0**: the frame does not belong to a specific request/response stream. In RSocket, stream ID 0 is used for connection-scoped frames.
- **Carries metadata only**: the frame contains metadata; there is no business data section like an ordinary request payload.
- **Does not open a new stream**: sending the frame does not allocate a positive stream ID and creates no new interaction model.
- **No protocol-level response**: the receiver processes the metadata; the sender receives no ACK payload for this frame.
- **Can be sent by either peer**: client or server can push metadata to the other peer after the RSocket session is established.

Simplified model of the frame:

```text
+------------------------------------+
| Stream ID = 0                      |
+------------------------------------+
| Frame Type = METADATA_PUSH         |
+------------------------------------+
| Metadata Length                   |
+------------------------------------+
| Metadata bytes                    |
+------------------------------------+
```

`METADATA_PUSH` has frame type `0x0C` in the RSocket protocol. The metadata length field specifies the number of metadata bytes that follow. Detailed header layout and wire encoding are defined by the RSocket protocol; the diagram above highlights only fields relevant to the frame's meaning.

Because stream ID is 0, do not process this frame as a `REQUEST_RESPONSE`, `REQUEST_FNF`, or stream `PAYLOAD`. It is a dedicated metadata signal at connection scope.

## 3. How Metadata Push Differs from SETUP Metadata and Per-Request Metadata

Three common metadata locations have different scopes and lifecycles:

| Metadata kind | When sent | Scope | Typical use |
|---|---|---|---|
| Metadata in `SETUP` payload | When initializing the RSocket session | Initial session context, by application convention | Client initialization info or initial context |
| Metadata in request/payload | When sending a specific interaction or payload | Corresponding request, stream, or payload | Route, correlation ID, per-request locale, business metadata |
| `METADATA_PUSH` | After the connection is established | Connection | Updating or announcing shared connection metadata |

### Metadata in SETUP

`SETUP` initializes the RSocket session and declares the MIME types used for data and metadata. The setup payload can carry initial data and metadata. This information is sent during session opening; `METADATA_PUSH` is the mechanism for sending new metadata afterward.

Do not assume all metadata in the setup payload automatically becomes shared state for requests. The server must interpret and store initial context per application policy.

### Per-Request Metadata

Per-request metadata is tied to a specific interaction. For example, route `devices.sensor.readings` can be sent as routing metadata while data contains a time-range query. That metadata belongs to the current request; another request can carry a different route or metadata.

### Connection-Scoped Metadata

`METADATA_PUSH` has no stream ID and is not attached to a running request. The receiver may interpret it as an update to the connection's context, but must decide whether to store, merge, replace, ignore, or reject that metadata.

**RSocket does not automatically inject pushed metadata into subsequent requests.** If handlers should read connection-scoped metadata, the application must store context per connection and expose it to handlers safely.

## 4. MIME Types and Interpreting Metadata

Metadata is not arbitrary text that any peer understands automatically. During session setup, both peers must agree on the metadata MIME type in `SETUP`. The sender must encode metadata in the declared format; the receiver uses that format to decode it.

Common metadata formats include:

- Single metadata using the declared MIME type, such as `application/json` if both sides agreed on JSON.
- Composite metadata, where one metadata payload holds multiple entries and each entry can specify its own MIME type, such as routing metadata or authentication metadata.

With composite metadata, the receiver must parse the entry structure and each entry's MIME type properly. Do not treat the entire metadata byte buffer as a single JSON string if the declared metadata MIME type is composite.

Metadata push uses the metadata MIME type of the established RSocket session. Therefore, both peers must be compatibly configured before sending the frame. Without a matching metadata MIME type or shared format understanding, the receiver cannot interpret the data reliably.

## 5. Lifecycle of a Metadata Push

A simple sequence can unfold as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SETUP (metadata MIME type, setup payload)
    Note over C,S: RSocket connection established
    C->>S: METADATA_PUSH (stream ID 0, metadata context)
    Note over S: Validate, decode, and update connection context
    Note over C,S: No ACK frame for METADATA_PUSH
    C->>S: REQUEST_RESPONSE (stream ID 1, request payload)
    S-->>C: PAYLOAD (stream ID 1, result)
```

Corresponding steps:

1. Client and server open the transport, then establish an RSocket session via `SETUP`.
2. One peer encodes metadata per the declared MIME type and sends `METADATA_PUSH` with stream ID 0.
3. The receiving peer decodes the metadata, validates the schema and relevant values, and updates the connection-bound context if policy allows.
4. Subsequent requests can reference this context if handlers are designed to read it.

A metadata push frame does not require `REQUEST_N` stream credits because it is not a data item on a request-stream. Nevertheless, applications must still limit metadata size, frequency, and processing cost to avoid exhausting memory or CPU.

## 6. No ACK: What Can the Sender Conclude?

The API for sending a metadata push can signal that the send operation completed locally at the client/runtime, yet the protocol provides no response payload confirming the server applied the update to application context.

Therefore, distinguish:

- **Frame submitted via API**: the local send operation completed per implementation semantics.
- **Peer received the frame**: bytes reached the peer per transport/protocol state.
- **Application applied the metadata**: the receiver decoded, validated, and updated state successfully.

The latter two cannot be confirmed merely because the metadata push `Mono<Void>` completed. If the business flow needs confirmation, design a dedicated request-response—such as route `session.context.update`—returning a version or update status. That request-response opens its own stream and can return explicit business errors.

For example, the client sends `METADATA_PUSH` with `contextVersion = 12`, or sends a `session.context.status` request-response to ask whether the server has applied version 12. This adds a confirmed interaction, appropriate when updating context is a mandatory precondition for subsequent operations.

## 7. Updating Context Safely and Avoiding Race Conditions

Ordered transports deliver frames in send order over the same connection, but that does not guarantee asynchronous server processing finishes before another request reaches a handler. For instance, the server receives a metadata push and schedules a context update on a scheduler; the next request may be dispatched before the update completes.

If a request depends on new metadata, three common design patterns help:

1. **Use per-request metadata**: send the context/version directly on the request that needs it. This is the clearest option when context applies only to certain interactions.
2. **Use request-response for updates**: send a context-update request and await ACK before issuing requests that depend on that context.
3. **Use versioning and synchronization**: metadata push carries an increasing version; the receiver ignores stale versions, applies newer ones, and offers a separate request to verify state.

Do not rely on the assumption that "calling `metadataPush()` before `requestResponse()`" guarantees the handler already sees the new context. Use explicit confirmation when processing order is a business requirement.

## 8. Storage Scope and Connection Isolation

If the application stores pushed metadata as context, state must be bound to the exact RSocket connection. A typical design looks like this:

```mermaid
flowchart TB
    CONN1[Connection A] --> CTX1[Context A<br/>tenant, locale, version]
    CONN2[Connection B] --> CTX2[Context B<br/>tenant, locale, version]
    REQ1[Streams on A] --> CTX1
    REQ2[Streams on B] --> CTX2
```

Principles to uphold:

- Never store connection-scoped context in a shared application-wide mutable variable if multiple connections can carry different identities or tenants.
- Never share one connection across unrelated principals if metadata push alters security or tenant context.
- When a connection closes, release its context and associated resources.
- If a connection is recreated, resend needed metadata or re-establish context through session auth/initialization. Never assume old connection metadata appears automatically on a new connection.
- When multiple concurrent requests run on one connection, clarify which metadata acts as a shared default and which must be sent per request.

In particular, metadata push must not be treated as an arbitrary tenant-switching mechanism on an authenticated connection. If a client sends `tenantId`, the server must verify the authenticated principal has permission to access that tenant. Never allow client-supplied metadata to escalate privileges or alter data scope without authorization.

## 9. Security and Validation of Pushed Data

Metadata can contain sensitive data or influence security decisions. Apply these practices:

- Use TLS to protect data on the transport channel.
- Authenticate the peer and check permissions before accepting metadata affecting identity, tenant, or access policy.
- Validate schema, MIME type, size, required fields, and allowed values.
- Never log tokens, credentials, or sensitive data in plaintext.
- Rate-limit pushes to prevent abuse that increases connection load.
- Set expiration or versions on mutable context to avoid relying on stale state indefinitely.
- Never treat metadata push as independent proof of authentication; it is simply data sent by a peer over an established connection.

For example, if metadata push carries `locale`, the server can check the value against supported locales. If metadata push carries `tenantId`, the server must verify it against the authenticated principal and access policy. If metadata push carries a new token, use an explicitly designed authentication and credential-rotation flow; never trust a token automatically just because it arrived on the current connection.

## 10. Sending Metadata Push in Java

At the RSocket Java API layer, `RSocket` provides `metadataPush(Payload)`, returning `Mono<Void>`. The passed `Payload` must contain metadata encoded according to the metadata MIME type declared at session setup. The data portion is not used as the content of a metadata push frame.

The illustrative snippet below assumes the connection was set up with metadata MIME type `application/json`:

```java
import io.rsocket.RSocket;
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;
import reactor.core.publisher.Mono;

// objectMapper is injected from application configuration.
private final ObjectMapper objectMapper;

public Mono<Void> pushLocale(RSocket connection, String locale) {
    return Mono.fromCallable(() -> objectMapper.writeValueAsString(
                    Map.of("type", "locale", "value", locale, "version", 3)))
            .flatMap(metadataJson -> {
                // Empty data; JSON is metadata per declared MIME type.
                Payload metadataOnly = DefaultPayload.create("", metadataJson);
                return connection.metadataPush(metadataOnly);
            });
}
```

This snippet illustrates calling the API. In production applications, `locale` should be validated and serialized from a structured object rather than string concatenation; the MIME type must match SETUP configuration. With composite metadata, construct metadata in composite format rather than sending plain JSON.

Do not arbitrarily call `.subscribe()` inside a service just to trigger a push. Return `Mono<Void>` to the caller so it composes with the reactive lifecycle, handles errors, and decides whether to wait for completion. Even when the `Mono` completes, it is still not an ACK confirming the server updated context.

### Receiver Handling of Metadata Push

At the lower-level RSocket Java layer, the receiving peer can handle metadata push in the `metadataPush(Payload)` hook. Illustrative logic:

```java
@Override
public Mono<Void> metadataPush(Payload payload) {
    String metadataJson = payload.getMetadataUtf8();

    return connectionContext.apply(metadataJson);
}
```

Here `connectionContext` represents the context store bound specifically to the current connection. Real handlers must validate the data, manage `Payload` lifecycle according to the reference-counting rules of the RSocket Java version in use, and translate decoding/validation errors into appropriate operational errors. Specific Spring integration APIs may vary by version; `METADATA_PUSH` is a protocol-level frame, not an ordinary `@MessageMapping` route.

## 11. When Should You Use METADATA_PUSH?

| Scenario | Suitable? | Reason |
|---|---|---|
| Updating default context for a connection | Potentially suitable | Metadata does not need to be tied to a specific request |
| Announcing session-wide locale or capability changes | Potentially suitable | Receiver can update connection-scoped context |
| Sending the route for one request | Not suitable | Route belongs in that request's metadata |
| Passing a per-request correlation ID | Not suitable | Each request has its own correlation ID, not shared context |
| Requiring server confirmation that an update succeeded | Insufficient alone | Frame has no ACK; use request-response if confirmation is needed |
| Switching tenant or principal without re-authenticating | Not suitable | Peer-sent metadata does not itself grant access permissions |
| Sending a business data stream | Not suitable | Use request-stream or request-channel |

`METADATA_PUSH` is valuable when data genuinely has connection scope and the application has a clear policy for receiving it. If metadata is used only once, attach it to the request. If a reply or processing result is required, use a response-bearing interaction model.

## 12. Testing and Diagnostics

When testing metadata push, verify both the protocol frame and the state the application builds from metadata.

1. **Verify frame**: confirm frame type is `METADATA_PUSH`, stream ID is 0, and metadata is encoded with the proper MIME type.
2. **Verify no stream opened**: pushing does not allocate a positive stream ID and produces no response payload.
3. **Verify bidirectional support**: if the system needs both client and server pushes, test each direction separately.
4. **Verify context update**: send valid metadata, then confirm handlers read the context on the right connection.
5. **Verify invalid inputs**: wrong MIME type, invalid schema, oversized metadata, stale version, or unauthorized tenant.
6. **Verify concurrency**: send metadata push and requests close together to catch race conditions.
7. **Verify lifecycle**: close the connection, reconnect, and verify old context is freed and new context is re-established properly.
8. **Verify resources**: push repeatedly or send large metadata to test size limits, rate limits, and logging.

| Symptom | Cause to investigate |
|---|---|
| Receiver fails to decode metadata | MIME type or metadata format mismatches SETUP |
| Push succeeds but subsequent request still sees old context | Missing context-update handler, async processing unfinished, or context bound to wrong connection |
| One user/tenant's context appears on another request | Shared mutable state across connections or improperly scoped connection pool |
| Client assumes update was applied but server hasn't processed it | Confusing local send completion with application-layer ACK |
| Context vanishes after reconnect | Metadata push belonged to the old connection; app did not re-initialize context on the new connection |

## Conclusion

`METADATA_PUSH` is an RSocket connection-level frame with `stream ID = 0`, carrying only metadata and no protocol-level ACK response. It allows one peer to deliver metadata to the other peer without opening a request stream. Received metadata becomes shared context only when the application actively validates, stores, and applies it to the right connection. When update confirmation, ordering synchronization, or tenant isolation is required, add request-response flows, versioning, and proper authorization.
