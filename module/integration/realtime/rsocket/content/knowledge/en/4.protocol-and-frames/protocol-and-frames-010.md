# EXT Frame, IGNORE Flag, and Handling Unsupported Extensions

RSocket defines standard frames for setting up connections, initiating requests, transferring payloads, throttling flow, and reporting errors. When an application needs to carry extra information or extend protocol behavior, standard frames may not suffice. The **EXT (Extension) frame** provides an identified extension point so both sides can exchange data under a contract defined by the extension.

What requires careful design is compatibility across versions. A newer client may send an extension that an older server does not recognize. The **IGNORE** flag specifies whether that frame may be skipped or is required to be understood by the receiver. Choosing the right flag lets applications add capabilities without inadvertently breaking connections with older peers.

## 1. What Is EXT and When Is It Used?

EXT is the frame with type code `0x3F`. It carries an **Extended Type** identifying the extension's meaning, along with metadata and/or data formatted per that extension's specification.

EXT is not a fifth interaction model alongside Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel. It is a protocol-layer frame type. An extension can apply to the entire connection or a specific stream, depending on Stream ID and the extension's contract.

Cases where an extension might be considered:

- Conveying a custom control directive agreed upon by both implementations.
- Adding information for a protocol feature that has no matching standard frame.
- Passing optional hints for newer peers to leverage while older peers continue operating normally.

Do not create EXT simply to replace routing metadata, authentication, or ordinary business data that already has proper mechanisms. Use an extension when you need a protocol-layer message type with an explicit identifier and clear semantics.

## 2. Structure of an EXT Frame

An EXT frame has the following general layout:

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |0|                         Stream ID                           |
 +-----------+-+-+---------------+-------------------------------+
 | Frame Type |I|M|     Flags     |                               |
 +-------------------------------+-------------------------------+
 |0|                     Extended Type                            |
 +---------------------------------------------------------------+
 |              Metadata Length (if present)                      |
 +---------------------------------------------------------------+
 |                 Metadata (if present)                          |
 +---------------------------------------------------------------+
 |                 Data (if present)                              |
 +---------------------------------------------------------------+
```

Key fields:

| Field | Meaning |
|---|---|
| `Stream ID` | `0` indicates connection-wide scope; non-zero binds the frame to a stream. |
| `Frame Type` | Always `0x3F` for EXT. |
| `I` (Ignore) | Indicates whether the frame can be ignored if the receiver does not understand it. |
| `M` (Metadata) | Indicates the frame contains metadata. |
| `Extended Type` | Extension identifier, a 31-bit unsigned integer that MUST be greater than `0`. |
| `Metadata` | Optional metadata section, interpreted according to the extension contract. |
| `Data` | Optional data section, interpreted according to the extension contract. |

Numeric fields are encoded in big-endian byte order. The highest bit of the Extended Type field is reserved; valid identifier values lie within the 31-bit range and must not be `0`.

### 2.1. Stream ID Determines Scope

Stream ID `0` indicates connection-wide operation. For example, an extension might advertise a capability or state applying to the whole RSocket session. A non-zero Stream ID binds the extension to a specific stream, such as adding control signals or information for that data exchange.

Each Extended Type's contract must specify which scopes are permitted. The receiver should validate Stream ID before dispatching the frame to a handler. A connection-level extension must not be processed as a stream business message, and vice versa.

### 2.2. Metadata and Data

The `M` flag only states that metadata is present; it does not describe what the metadata means. How metadata and data are decoded belongs to the extension's format and the encoding conventions agreed upon by both sides.

When the frame carries both metadata and data, metadata precedes data and has a 24-bit Metadata Length field to mark the boundary. If the frame carries metadata only, no separate metadata length field is needed. If `M` is not set, the receiver must not interpret data bytes as metadata.

For instance, one extension might put a schema version in metadata and message content in data. Another extension might use metadata only. These layouts must be documented in the extension specification; never leave implementations to guess.

## 3. The IGNORE Flag Governs Handling of Unknown Frames

RSocket dedicates the `I` flag in the frame header for protocol extensibility. This flag answers the question: *If the peer does not understand this frame, can it ignore it?*

| `I` value | Meaning | Behavior when receiver does not understand frame |
|---|---|---|
| `1` | Ignorable | Receiver skips the frame and continues processing other frames. |
| `0` | Non-ignorable | Receiver cannot proceed as if the frame were processed. Implementation MAY send `ERROR[CONNECTION_ERROR]` and close the transport connection. |

An important distinction is the word **MAY** in the specification: for an unrecognized frame with `I = 0`, an implementation is permitted to send a connection error and close the transport. This is protocol-permitted error handling; do not describe it as a guarantee that every library sends the exact same response before closing the connection.

`I = 1` does not mean the receiver must understand or process the frame. On the contrary, it allows the receiver to ignore the frame when it lacks support for that extension. The sender must accept that an older peer may not apply that optional effect.

### 3.1. When Should `I = 1` Be Set?

Set `I = 1` when the extension only adds behavior that can be omitted without breaking core business outcomes. For instance, a newer client sends a rendering hint or optimization info to a newer server. An older server that does not recognize the extension can still process the main request normally.

If the receiver ignores the frame, the sender must not assume the hint was applied. If you need to know whether the peer supports the extension, exchange capabilities first or use a separate application-level reply.

### 3.2. When Should `I = 0` Be Set?

Set `I = 0` when the extension carries mandatory semantics needed to proceed correctly. For example, an extension defines a processing mode that, if skipped, would cause both sides to disagree on operation state or outcome.

Before sending a mandatory extension, the application should confirm the peer supports that Extended Type and schema version. Without confirmation, sending an `I = 0` frame can cause an older peer to raise a connection error and close the transport. Do not use connection-closing behavior as a substitute for normal feature negotiation.

## 4. Processing Flow for Unsupported Extensions

A receiver should process EXT in a clear order:

1. **Read and validate the frame header:** confirm frame type is EXT, read Stream ID, `I` flag, `M` flag, and Extended Type. Validate frame length and structure per framing rules.
2. **Look up Extended Type:** find a registered handler for the extension code. Do not guess handlers from class names or data contents.
3. **If a handler exists:** verify Stream ID scope, schema version, metadata, and execution permissions; only then decode and process data.
4. **If no handler exists and `I = 1`:** skip the entire extension frame. You may increment a metric or log at an appropriate level to monitor compatibility, without creating business side effects.
5. **If no handler exists and `I = 0`:** treat it as a mandatory extension unsupported by the receiver. Per the spec, the implementation MAY send `ERROR[CONNECTION_ERROR]` with Stream ID `0` and close the transport connection.

The following pseudocode illustrates the main dispatch branch. This is an example of dispatch structure, not a concrete API of Spring Boot or a specific RSocket library:

```java
void handleExtension(ExtensionFrame frame) {
    ExtensionHandler handler = registry.find(frame.extendedType());

    if (handler != null) {
        handler.validateScope(frame.streamId());
        handler.handle(frame.metadata(), frame.data());
        return;
    }

    if (frame.ignoreIfUnsupported()) {
        metrics.increment("rsocket.extension.ignored");
        return;
    }

    sendConnectionError("Unsupported mandatory extension");
    closeTransport();
}
```

In a real implementation, frame structural validation must happen before invoking a handler. `sendConnectionError` and `closeTransport` are illustrative operations; exact calls depend on the RSocket library in use. The receiver must also avoid invoking handlers before validating stream scope and access permissions.

## 5. Capability Negotiation and Extension Identifier Design

EXT defines how to carry an Extended Type, but does not itself provide a universal registry describing every extension across all applications. Both peers must share the contract for each identifier. RSocket SETUP includes Setup Data where endpoints can describe capabilities; applications can also run a dedicated capability-exchange step after the connection is established.

An extension contract should specify at minimum:

- **Extended Type code:** positive 31-bit value, unique within the registry shared by both sides.
- **Scope:** whether used only with Stream ID `0`, only on streams, or allowed in both scopes.
- **Semantics:** what action the frame requests, what conditions make it valid, and what outcome is expected.
- **Schema and encoding:** metadata/data structure, charset or codec, size limits, and handling of unrecognized fields.
- **Versioning:** how schema versions are identified, backward-compatibility rules, and upgrade strategy.
- **IGNORE policy:** whether the extension is optional or mandatory for each business flow.
- **Security:** which peers are allowed to send the extension, required permissions, and what data must be validated.

Never reuse an Extended Type for an incompatible meaning. If a schema change causes an older peer to misinterpret the payload, allocate a new identifier or design schema versioning with explicit compatibility rules. Merely bumping a version field inside data while sending `I = 1` does not guarantee an older peer will process it properly.

A straightforward capability-negotiation approach is having client and server exchange a list of supported extension codes and versions during an application-level handshake step. Before sending a mandatory extension, the sender checks that list. Optional extensions can still be sent with `I = 1` when the peer lacks support, provided ignoring them does not corrupt business logic.

## 6. Example Choosing Flags in a Two-Version System

Suppose a newer version of a service wants to send an extension carrying a processing-priority hint. The older version does not know this extension code, yet still understands standard requests.

- If the hint only aids optimization, the sender sets `I = 1`. The older server skips EXT and proceeds to handle the core request. A newer server can read the hint and apply it if policy permits.
- If the extension carries mandatory information needed to interpret the request, the sender sets `I = 0`. Before sending, the client confirms the server supports the extension. If unsupported, the client stops the operation or chooses a compatible fallback flow designed for older peers.

| Scenario | Recommended flag | Result with older peer |
|---|---|---|
| Optimization hint, safe to skip | `I = 1` | Peer skips extension and processes remaining business logic. |
| Mandatory info needed to understand operation | `I = 0` | Unsupported peer may return a connection error and close the transport. |
| Unknown whether peer supports it, but feature is mandatory | Do not send mandatory EXT yet | Exchange capabilities or choose a compatible path first. |

This example shows that `IGNORE` is a compatibility decision, not an arbitrary knob to suppress errors. The sender must understand exactly what happens if the frame is skipped.

## 7. Security and Testing

EXT can carry control data and therefore must be validated like any other protocol input:

- Authenticate the peer and check permission to send each Extended Type. An authenticated connection does not mean every extension is permitted.
- Bound metadata/data sizes, validate lengths before allocating memory, and reject malformed structures.
- Verify Stream ID, stream state, and schema version before executing actions.
- Do not treat `I = 1` as a security mechanism. That flag only controls how unrecognized frames are handled.
- For extensions with state-mutating side effects, consider deduplication identifiers and replay protection per business requirements.

Key test cases include:

1. EXT with a registered Extended Type dispatches to the right handler.
2. EXT with an unknown Extended Type and `I = 1` is ignored; the connection and other streams continue.
3. EXT with an unknown Extended Type and `I = 0` enters the connection-error branch; verify `CONNECTION_ERROR`, Stream ID `0`, and transport closure behavior per implementation.
4. Extended Type `0`, invalid metadata length, truncated frames, or oversized payloads are caught during validation.
5. Extensions sent on the wrong Stream ID scope or with incompatible schema versions do not reach business processing.
6. Different client/server versions can exchange capabilities and properly handle both optional and mandatory extensions.

Include interoperability tests across implementation versions. Unit tests for a registry alone are insufficient to verify that error frames are encoded, transmitted, and handled properly over TCP or WebSocket.

## 8. Common Misconceptions

- **Confusing `I` with `M`:** `I` decides whether an unknown frame can be ignored; `M` indicates metadata is present.
- **Thinking EXT defines a schema by itself:** EXT only provides an Extended Type code and general frame layout. Data/metadata schema and meaning are defined by the extension.
- **Setting `I = 1` for a mandatory operation:** an older peer may skip the frame, leaving the sender assuming an action happened when it was never processed.
- **Setting `I = 0` without checking capabilities:** an unsupported mandatory frame can cause the connection to close.
- **Reusing the same Extended Type for two different meanings:** two implementations may decode the same code under incompatible contracts.
- **Treating IGNORE as delivery acknowledgment:** a peer ignoring the frame does not send back confirmation that the extension was understood or executed.

## 9. Conclusion

EXT allows RSocket to carry extensions identified by Extended Type. Stream ID defines connection or stream scope; `M` signals metadata presence; `I` determines whether the receiver can skip an unrecognized frame. Use `I = 1` for truly optional extensions and `I = 0` for mandatory ones, while exchanging capabilities, managing schemas, enforcing permissions, and testing cross-version compatibility before deploying extensions in production.

Reference: [RSocket Protocol – EXT (Extension) Frame and Handling Ignore Flag](https://rsocket.io/about/protocol/).
