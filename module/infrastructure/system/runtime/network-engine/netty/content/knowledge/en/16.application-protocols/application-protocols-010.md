# Version Compatibility and Optional Fields

A network protocol usually outlives a single application release. At the same time, an environment may contain older un-upgraded clients, newer clients supporting extra features, servers rolling out node by node, and devices on long update cycles. If adding any new field forced clients and servers to upgrade simultaneously, releases would become fragile and disrupt live connections.

Compatibility design must answer three questions: **which wire protocol version can both sides share**, **how should a peer behave when encountering an unknown field**, and **when may a new feature be used**. Version negotiation selects the shared rule set for the session; optional fields enable message expansion; capability negotiation determines which features are actually permitted.

This lesson belongs to the **Application Protocols** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module focuses on building asynchronous clients and servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP, while managing ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing. This lesson focuses on evolving wire protocols safely, structuring Netty 4.x codecs and handlers, and testing across multiple generations of clients and servers.

## 1. Why do protocols need multi-version compatibility?

Suppose a server initially receives DATA messages with two fields: `deviceId` and `payload`. A later release wants to add `traceId` to correlate logs across services:

~~~text
Protocol v1:
+----------+---------+
| deviceId | payload |
+----------+---------+

Protocol v1.1:
+----------+---------+----------+
| deviceId | payload | traceId? |
+----------+---------+----------+
                       optional
~~~

When an old client omits `traceId`, the new server must still handle the request under the old rules. When an old server receives `traceId` from a new client, it must skip it safely—or the client must avoid sending the field unless the server advertised support.

Common real-world scenarios:

- Mobile clients update more slowly than servers.
- IoT devices run firmware that cannot be upgraded immediately.
- A server cluster rolls out node by node, temporarily serving multiple versions concurrently.
- Clients and servers are built by independent teams.
- A new feature is usable only once both sides support it.
- A message carries a new optional field while preserving existing semantics.

**Compatibility does not mean every version understands every feature.** The goal is to establish which version pairs can communicate, what may be skipped, and when a connection must be rejected rather than misinterpreting data.

## 2. Backward compatibility vs. forward compatibility

These terms are sometimes used inconsistently. Here we define them from the reader's perspective:

- **Backward compatibility:** a newer implementation can read and process data produced by an older version.
- **Forward compatibility:** an older implementation can safely read and process data from a newer version, typically by skipping non-critical extensions.

| Client | Server | Expectation |
|---|---|---|
| Client v1 | Server v1 | Same version, works directly |
| Client v1 | Server v1.1 | New server understands old messages; missing field gets default |
| Client v1.1 | Server v1 | Client avoids sending fields/features unsupported by server |
| Client v2 | Server v1 | If major versions are incompatible, negotiation rejects or picks shared version |
| Client v1.1 | Server v1.1 | Both sides may use negotiated fields/features |

Forward compatibility **does not happen automatically** just because a format includes a version number. Old parsers break if new messages shift or alter existing field meanings, assume no bytes follow the last known field, deliver unknown enums without fallback handling, or introduce semantics that alter the message's meaning.

To evolve safely, a protocol must pre-define rules for **unknown fields**, **unknown enums**, **unknown message types**, and **defaults when fields are absent**.

## 3. Wire protocol version vs. application version

Never blindly reuse the application release version (e.g., 5.8.2) as the wire protocol version. Applications change UI, databases, or logging without changing network bytes. Conversely, a small application change might require a new protocol version.

A common versioning policy:

| Component | Suggested meaning | Rule |
|---|---|---|
| Major | Incompatible changes to framing, semantics, or mandatory contracts | Both sides must share a major version or refuse communication |
| Minor | Compatible additions within the same major version | Can add optional fields/capabilities with safe defaults |
| Patch/revision | Implementation bug fixes without altering the wire contract | Usually requires no separate wire negotiation |

This is a **protocol-defined policy**, not a requirement that every protocol use SemVer. Some protocols have only major versions; others use capability bitmaps or schema revisions. What matters is documenting clearly what changes are allowed at each level.

Examples:

- Major changes when old framing or semantics can no longer be preserved.
- Minor bumps when adding optional fields that old readers can skip.
- Patch fixes codec bugs without altering the published encoding.
- Never reuse field IDs or message types once released.
- Deprecated fields retain their original ID and semantics throughout the compatibility window.

**Never change the meaning of an old field under the same version.** If `timeoutMs` previously meant max processing wait, never silently redefine it as socket hold time. Add a new field or introduce a new major version.

## 4. Version negotiation selects a shared protocol

Servers should not guess versions from client names, user-agents, or accidental byte patterns. Clients advertise supported wire versions; the server chooses one according to its support policy.

~~~text
Client                                      Server
  |                                           |
  |---- HELLO(supported versions, caps) ---->|
  |                                           |
  |       compute version & capability        |
  |       intersection                        |
  |                                           |
  |<--- HELLO_ACK(selected version, caps) ----|
  |                                           |
  |---- messages using selected version ----->|
  |<--- responses using selected version -----|
~~~

Example:

- Client supports 1.0, 1.1, and 2.0.
- Server supports 1.0 and 1.1.
- Both select 1.1 per preference policy.
- Client must not send 2.0-only fields after 1.1 is selected.

If no common version exists, the server returns a handshake error using a stable bootstrap format or closes the connection. Never automatically downgrade further when negotiation fails due to parse or authentication errors; blind fallback opens downgrade avenues.

### Bootstrap handshakes require a stable format

To negotiate a version, both peers must understand HELLO before a version is chosen. Therefore the protocol needs a small **bootstrap envelope** that stays invariant across versions, or a defined transport-level negotiation mechanism.

A simple approach:

- Bootstrap frames have magic, type HELLO/HELLO_ACK, and length.
- The bootstrap envelope's version field uses a reserved fixed value, e.g., `0.0`.
- HELLO payload lists client-supported versions.
- HELLO_ACK carries the server-selected version.
- Post-handshake application messages carry the selected version.
- Reject DATA or application commands before negotiation finishes.

The bootstrap format must not depend on fields introduced in newer versions, or older clients will fail to initiate negotiation.

### Selecting versions with an explicit policy

If the server prefers the highest mutually supported version, you can model the supported set cleanly:

~~~java
import java.util.Collection;
import java.util.Comparator;
import java.util.Optional;
import java.util.Set;

record ProtocolVersion(int major, int minor) {}

final class VersionNegotiator {
    private static final Comparator<ProtocolVersion> ORDER =
            Comparator.comparingInt(ProtocolVersion::major)
                    .thenComparingInt(ProtocolVersion::minor);

    private VersionNegotiator() {}

    static Optional<ProtocolVersion> selectHighestCommon(
            Collection<ProtocolVersion> clientSupported,
            Set<ProtocolVersion> serverSupported) {

        return clientSupported.stream()
                .filter(serverSupported::contains)
                .max(ORDER);
    }
}
~~~

This implements "pick highest common version." A system may alternatively select via a server-configured priority list—for instance, preferring 1.2 over 2.0 during a migration. Never let `HashSet` iteration order decide the version.

If minor versions are non-contiguous or have distinct compatibility branches, exchange exact lists of supported versions instead of just `minMinor`/`maxMinor` assuming every minor in between is supported.

## 5. Capability negotiation differs from version negotiation

Version identifies the shared baseline wire rules; **capabilities** indicate whether both sides support specific features.

Example:

| Capability | Meaning |
|---|---|
| `0x0001` | Supports trace context |
| `0x0002` | Supports payload compression |
| `0x0003` | Supports server push |
| `0x0004` | Supports streaming responses |
| `0x0005` | Supports request cancellation |

The client advertises capabilities it understands; the server returns the selected intersection:

\[
NegotiatedCapabilities = ClientCapabilities \cap ServerCapabilities
\]

~~~java
import java.util.HashSet;
import java.util.Set;

final class CapabilityNegotiator {
    private CapabilityNegotiator() {}

    static Set<Integer> intersection(
            Set<Integer> client, Set<Integer> server) {
        Set<Integer> selected = new HashSet<>(client);
        selected.retainAll(server);
        return Set.copyOf(selected);
    }
}
~~~

Use a feature only once it appears in the negotiated set. Never assume a client supports compression just because it includes a field named `compression`.

A capability can affect semantics more deeply than a single field. For instance, `serverPush` alters message direction and impacts the state machine; if a server pushes messages before the capability is negotiated, an older client may treat them as protocol violations.

Version and capabilities work together:

- Version defines baseline encoding and semantics.
- Capabilities enable mutually agreed extensions.
- An optional field may be permitted in a version yet meaningful only when its corresponding capability was negotiated.
- Capabilities do not replace authentication/authorization: knowing a feature does not grant permission to use it.

Never advertise capabilities not actually implemented on the serving node. During rolling cluster deployments, nodes must maintain consistent capability policies or load balancers must route clients to compatible nodes.

## 6. Optional fields and safe defaults

An optional field must clearly specify **what happens when the field is absent**.

| Field | When absent | Safely skippable by old client? |
|---|---|---|
| `traceId` | No caller-supplied trace context | Usually yes, if solely for observability |
| `deadlineMs` | Use server default timeout | Yes, if legacy semantics remain safe |
| `locale` | Use default locale | Yes, if security-neutral |
| `compression` | Uncompressed | Use only when capability negotiated |
| `tenantScope` | Never infer broad access | Must not substitute a broad default permission |
| `authorizationProof` | Request is unauthenticated | Must never be treated as skippable |

**Defaults must be safe and predictable.** If `adminOverride` is absent, it must never default to `true`. If `tenantScope` is absent, never default to the first tenant or expand permissions. Being optional does not make a field's semantics unimportant.

Distinguish three states:

1. Field **absent**: sender did not provide or does not support it.
2. Field present with **empty/zero** value: sender explicitly transmitted that value.
3. Field representing **null**: meaningful only if the wire format explicitly defines null.

For instance, absent `deadlineMs` might mean "use server default," whereas `deadlineMs = 0` might mean "do not wait" or "invalid." Never conflate the two when their contracts differ.

### When are optional fields not enough?

If a new feature alters how existing fields are interpreted, adding an optional field alone is insufficient. For example, if `payloadFormat=2` switches the payload to a totally different schema, an old client skipping that field would parse the payload using the old schema and corrupt data. That requires a dedicated capability/version, a new message type, or a new major version.

## 7. TLV: representing extensible fields

A TLV (Type-Length-Value) layout lets you add fields without shifting existing field positions:

~~~text
+----------------+----------+----------------+------------------+
| Tag / Type     | Flags    | Length         | Value            |
| 2 bytes        | 1 byte   | 4 bytes        | N bytes          |
+----------------+----------+----------------+------------------+

Example payload:
Tag 0x0001: traceId
Tag 0x0002: deadlineMs
Tag 0x0003: clientLabel

An old reader understands tags 0x0001 and 0x0002;
when encountering tag 0x0003, it skips it if non-critical.
~~~

For forward compatibility to work, the protocol must enforce:

- Tag/field IDs are never reused with different meanings.
- Readers check `length` before allocating or reading values.
- Unknown non-critical fields are skipped by exact `length`.
- Unknown critical fields cause rejection because the reader cannot uphold semantics.
- Unknown flags or reserved bits follow explicit rejection rules.
- Single-valued fields must not repeat; repeatable fields must be marked in the schema.
- Whether field order is free or constrained must be documented.
- Both total payload caps and per-field caps must be enforced.

### Critical vs. non-critical

| Case | Handling |
|---|---|
| Known tag, valid flags | Parse and validate value |
| Unknown tag, non-critical | Skip exact `length` bytes |
| Unknown tag, critical | Reject message or close per policy |
| Known tag with wrong value length | Protocol error |
| Flags with undefined reserved bits set | Reject per contract |
| Repeated single-valued field | Reject or handle per published repeat rule |

Never skip an unknown critical field and proceed as if the message retains its normal meaning. Critical fields can alter execution conditions, payment semantics, access rights, or payload interpretation.

### Unknown enums and unknown message types

Enums need rules for unrecognized values. Display or telemetry enums might safely fall back to `UNKNOWN`; enums governing access control or transaction states must never fall back to broader-privilege defaults.

Unknown message types also require explicit rules: only message types marked ignorable may be safely skipped, while mandatory types trigger protocol errors. Never assume all new message types are safely ignorable.

## 8. Safe TLV parser example with ByteBuf

Assume each TLV has a 7-byte header:

- Tag: 2 bytes unsigned.
- Flags: 1 byte; bit 0 is `CRITICAL`, remaining bits are reserved.
- Length: 4 bytes unsigned, specifying value byte count.
- Value: exact declared byte count.

The parser below skips unknown non-critical fields and rejects unknown critical fields:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

final class TlvParser {
    static final int TLV_HEADER_BYTES = 7;
    static final int FLAG_CRITICAL = 0x01;
    static final int MAX_FIELD_BYTES = 16 * 1024;

    private TlvParser() {}

    static Map<Integer, byte[]> parse(
            ByteBuf input, Set<Integer> knownTags) {

        Map<Integer, byte[]> fields = new HashMap<>();

        while (input.isReadable()) {
            if (input.readableBytes() < TLV_HEADER_BYTES) {
                throw new CorruptedFrameException("truncated TLV header");
            }

            int tag = input.readUnsignedShort();
            int flags = input.readUnsignedByte();
            long length = input.readUnsignedInt();

            // This example defines only the CRITICAL bit.
            if ((flags & ~FLAG_CRITICAL) != 0) {
                throw new CorruptedFrameException("unknown TLV flags");
            }

            // Check before casting long to int or allocating.
            if (length > MAX_FIELD_BYTES
                    || length > input.readableBytes()) {
                throw new CorruptedFrameException("invalid TLV length");
            }

            if (!knownTags.contains(tag)) {
                if ((flags & FLAG_CRITICAL) != 0) {
                    throw new CorruptedFrameException(
                            "unknown critical TLV");
                }

                // Unknown non-critical field: skip exact length.
                input.skipBytes((int) length);
                continue;
            }

            // Tags in this example are single-valued.
            if (fields.containsKey(tag)) {
                throw new CorruptedFrameException("duplicate TLV tag");
            }

            byte[] value = new byte[(int) length];
            input.readBytes(value);
            fields.put(tag, value);
        }

        return Map.copyOf(fields);
    }
}
~~~

This parser receives a framing-bounded `ByteBuf` and advances its reader index. Callers must respect buffer ownership and never hold the input after the decoder releases it. The parser bounds individual field sizes and checks remaining bytes before allocating.

Known fields still require **schema-specific validation**. For example, `traceId` must be exactly 16 bytes; `deadlineMs` might require 4 or 8 bytes; `clientLabel` needs valid UTF-8 and length bounds. A generic TLV parser does not replace semantic validation.

This snippet treats all known tags as single-valued. If a protocol has repeatable fields like route entries or multiple metadata tags, declare those tags repeatable and collect lists per schema rather than silently overwriting earlier values.

## 9. Defining schemas and defaults for optional fields

Example DATA message schema:

| Tag | Name | Type | Optional | Default when absent | Rule |
|---:|---|---|---|---|---|
| `0x0001` | `traceId` | 16 bytes | Yes | No trace context | Never use as identity |
| `0x0002` | `deadlineMs` | unsigned integer | Yes | Server applies default deadline | Clamp to server max |
| `0x0003` | `clientLabel` | UTF-8 | Yes | Empty/unspecified | Bound bytes and characters |
| `0x0004` | `compression` | enum | Yes | `NONE` | Enable only if capability negotiated |
| `0x0005` | `priority` | enum | Yes | `NORMAL` | Server may apply own policy |

A solid schema documents:

- Tag ID and field name.
- Wire type, byte order, fixed vs. variable length.
- Whether the field is optional.
- Exact default and its semantics.
- Whether repetition is allowed.
- Permitted flags.
- Size caps and value ranges.
- First version/capability supporting it.
- How old readers handle unknown fields.
- Deprecation policy and sunset timeline.

**Defaults must be applied at a single authoritative layer.** If the client treats an absent field as `NORMAL` while the server treats it as `HIGH`, both parse successfully yet diverge in behavior.

## 10. Netty pipeline for a versioned protocol

A TCP pipeline separates framing, message decoding, version negotiation, and session handling:

~~~text
Inbound TCP bytes
       |
       v
[ SslHandler ]                  (if TLS is used)
       |
       v
[ LengthFieldBasedFrameDecoder ]
       |
       v
[ VersionedMessageDecoder ]
       |
       v
[ VersionNegotiationHandler ]
       |
       v
[ SessionHandler ]
       |
       v
[ BusinessHandler ]

Outbound flows backward:
Business/Session
       |
       v
VersionedMessageEncoder
       |
       v
SslHandler
       |
       v
TCP transport
~~~

`addLast` ordering must consider both directions:

- Inbound travels head to tail.
- Outbound starts at the context calling write and flows backward toward head.
- The encoder must sit **before** handlers calling `writeAndFlush(WireMessage)` in pipeline order so outbound events traverse the encoder.
- `SslHandler` sits ahead of framing/codecs in the pipeline so application decoders see decrypted plaintext and outbound bytes are encrypted before leaving the socket.

Example configuration:

~~~java
pipeline.addLast("ssl", sslHandler); // If TLS is enabled.
pipeline.addLast("frame",
        new LengthFieldBasedFrameDecoder(
                MAX_FRAME_BYTES, 10, 4, 0, 0, true));
pipeline.addLast("messageDecoder", new VersionedMessageDecoder());
pipeline.addLast("messageEncoder", new VersionedMessageEncoder());
pipeline.addLast("versionNegotiation",
        new VersionNegotiationHandler(serverPolicy));
pipeline.addLast("session", new SessionHandler());
~~~

`VersionNegotiationHandler` must block application messages until version selection completes. `SessionHandler` accepts only messages matching the negotiated version and capabilities. Never let individual handlers read version from a global field or mutate negotiated state unsynchronized.

## 11. Example versioned wire envelope

To illustrate, we use a 14-byte envelope:

| Field | Offset | Size | Meaning |
|---|---:|---:|---|
| Magic | 0 | 2 | Protocol identifier |
| Major | 2 | 1 | Major version |
| Minor | 3 | 1 | Minor version |
| Type | 4 | 1 | Message type |
| Flags | 5 | 1 | Message flags |
| Request ID | 6 | 4 | Correlation ID |
| Payload length | 10 | 4 | Payload byte count |
| Payload | 14 | N | Payload per version/type |

During the bootstrap handshake, major/minor can use a reserved fixed bootstrap value. After the server replies `HELLO_ACK`, application messages must carry the selected version.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

record WireMessage(
        int major,
        int minor,
        int type,
        int flags,
        int requestId,
        byte[] payload) {

    WireMessage {
        payload = payload == null ? new byte[0] : payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

final class VersionedMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    static final int MAGIC = 0x4E54;
    static final int HEADER_BYTES = 14;
    static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (frame.readableBytes() < HEADER_BYTES) {
            throw new CorruptedFrameException("short envelope");
        }

        int start = frame.readerIndex();
        int magic = frame.getUnsignedShort(start);
        int major = frame.getUnsignedByte(start + 2);
        int minor = frame.getUnsignedByte(start + 3);
        int type = frame.getUnsignedByte(start + 4);
        int flags = frame.getUnsignedByte(start + 5);
        int requestId = frame.getInt(start + 6);
        long payloadLength = frame.getUnsignedInt(start + 10);

        if (magic != MAGIC) {
            throw new CorruptedFrameException("bad magic");
        }
        if ((flags & 0xF0) != 0) {
            throw new CorruptedFrameException("reserved flags set");
        }
        if (payloadLength > MAX_PAYLOAD_BYTES
                || payloadLength != frame.readableBytes() - HEADER_BYTES) {
            throw new CorruptedFrameException("invalid payload length");
        }

        byte[] payload = new byte[(int) payloadLength];
        frame.getBytes(start + HEADER_BYTES, payload);

        // DTO owns an independent byte[]; decoder releases input frame
        // per MessageToMessageDecoder contract.
        out.add(new WireMessage(
                major, minor, type, flags, requestId, payload));
    }
}
~~~

The frame decoder must precede the message decoder:

~~~java
pipeline.addLast("frame",
        new LengthFieldBasedFrameDecoder(
                VersionedMessageDecoder.HEADER_BYTES
                        + VersionedMessageDecoder.MAX_PAYLOAD_BYTES,
                10, 4, 0, 0, true));
pipeline.addLast("messageDecoder", new VersionedMessageDecoder());
~~~

The length field at offset 10 measures payload size, so total frame length is the 14-byte header plus payload. The envelope decoder re-verifies length and magic so it does not rely blindly on a single upstream layer.

## 12. Validating versions after the handshake

Once a version is chosen, every message must adhere to the session's version. If the negotiated version is 1.2 and a message unexpectedly carries 2.0, the server must not interpret it under the current schema.

~~~java
record NegotiatedProtocol(
        ProtocolVersion version,
        java.util.Set<Integer> capabilities) {

    NegotiatedProtocol {
        capabilities = java.util.Set.copyOf(capabilities);
    }
}

static void requireNegotiatedVersion(
        WireMessage message, NegotiatedProtocol negotiated) {

    if (message.major() != negotiated.version().major()
            || message.minor() != negotiated.version().minor()) {
        throw new IllegalArgumentException(
                "message version differs from negotiated session");
    }
}
~~~

In a real handler, version errors should map to a protocol error or close per policy rather than throwing unhandled exceptions out of the event loop. Negotiated state belongs to the connection and is updated on the EventLoop. When a Channel reconnects, negotiation must run again or use a protocol-defined resume mechanism.

Never switch versions mid-session merely because a new server release rolled out. A TCP session that has negotiated a version normally retains it until closed; upgrading requires an explicit renegotiation procedure or a new connection.

## 13. Rolling out new fields without breaking old clients

Suppose the server wants to add `traceId` to DATA. A safe rollout proceeds in order:

1. **Define schema:** pick an unused tag, type, length, default, criticality, and capability if needed.
2. **Upgrade servers first:** servers understand the new field while still handling its absence.
3. **Verify compatibility:** test old clients against new servers, and new clients with the field disabled against old servers.
4. **Upgrade clients:** send the field only when the server advertises the capability or supporting version.
5. **Monitor telemetry:** track negotiated capability rates, field presence rates, parse errors, and fallbacks.
6. **Enable behavior:** activate new semantics only after both sides negotiate them.
7. **Deprecate old versions:** announce end-of-support timelines and track remaining legacy clients.
8. **Remove on schedule:** retire old versions only after the support window and migration plan conclude.

~~~text
Phase A: New servers understand the field, still accept its absence
     Old clients --------------------> New servers

Phase B: New clients negotiate capability
     New clients <--- capability ---> New servers
     Old clients --------------------> New servers

Phase C: New clients send field only when negotiated
     New clients -- traceId? --------> New servers
     Old clients --------------------> New servers (old defaults)

Phase D: Retire old version after support window
     Only after telemetry and migration plan confirm safety.
~~~

Never roll out clients sending a new field before all server nodes can read it, unless clients send it only when the target node advertises the matching capability. In a rolling cluster deployment, a client may connect sequentially to nodes running different versions; capabilities must reflect **the node serving the current connection**, not stale cached values from a prior connection.

## 14. Deprecating and removing old fields

Deprecated fields often need to remain readable across multiple versions to support un-upgraded clients. Good practice:

- Mark deprecated fields in schemas and documentation.
- Never reuse tag IDs.
- Keep servers reading old fields throughout the support window.
- Have new clients stop sending old fields once servers support the replacement.
- Track legacy field usage via telemetry by version/capability.
- If an old field can conflict with its replacement, define precedence or reject when both appear.
- Remove legacy parser logic only after the support window closes under a clear compatibility policy.

For example, `userName` is replaced by `principalId`. Never silently treat `userName` as `principalId` if the two concepts are not identical. During transition, you may accept both while defining the authoritative source, handling mismatches, and avoiding trusting client-sent values to establish authenticated identity.

## 15. Security during version negotiation and extension parsing

Version negotiation and optional fields are untrusted input surfaces. Key risks include:

- **Downgrade:** an intermediary forces both peers onto an older vulnerable version.
- **Oversized length:** a field or frame declares an enormous size to force accumulation/allocation.
- **Ignored unknown critical field:** both sides execute different semantics.
- **Duplicate field ambiguity:** one parser picks the first value while another picks the last.
- **Conflicting defaults:** client and server assume different defaults for absent fields.
- **Capability spoofing:** a client claims support for a feature it does not implement properly.
- **Compression bomb:** a tiny payload decompresses into huge data.
- **Parser differential:** two implementations interpret the same byte stream differently.

Mitigations:

1. Run negotiation inside TLS or protect the handshake transcript with appropriate authentication.
2. Bind the selected version and negotiated capabilities to the authenticated session; never fall back blindly on handshake errors.
3. Cap max frame length, max field length, max field count, and nesting depth.
4. Validate unsigned lengths before casting, allocating, or adding offsets; prevent integer overflow.
5. Specify duplicate handling, flags, reserved bits, and unknown critical semantics.
6. Validate UTF-8, enums, numeric ranges, and schema payloads.
7. Never treat capabilities as authorization; enforce authorization independently.
8. For compression, bound decompressed bytes, expansion ratios, and processing time.
9. Never expose secrets, tokens, or sensitive payloads in parser errors or logs.
10. Test with fuzz/corpus inputs to catch parser differentials between implementations.

### Memory limits and backpressure

New fields or capabilities can enlarge payloads, especially with compression, streaming, or extended metadata. Negotiating a version or capability is not a quota: continue bounding max frames, max fields, in-flight requests, and queue sizes. In Netty, monitor `Channel.isWritable()` and configure `WriteBufferWaterMark`; when a Channel becomes unwritable, producers must throttle, pause, or reject work per policy. Never buffer unbounded `ByteBuf` instances simply because peers negotiated a bulk-transfer feature.

### Version negotiation and TLS

When TLS is enabled, `SslHandler` normally precedes frame decoders so application codecs process decrypted plaintext. The TLS handshake and application protocol negotiation remain two distinct steps:

~~~text
TCP connect
   |
   v
TLS handshake (SslHandler)
   |
   v
Application HELLO / version negotiation
   |
   v
Authentication / session activation
   |
   v
Application messages
~~~

With ALPN, both peers can pick the application protocol at the TLS layer, yet message versions and schemas still need a clear contract. Never confuse an ALPN protocol name with every minor version or optional field inside messages.

## 16. Testing compatibility with EmbeddedChannel

`EmbeddedChannel` suits testing frame codecs, TLV parsers, version checks, and state transitions without real sockets. However, cross-generation compatibility also requires **golden wire fixtures** produced by old and new implementations; testing only two classes from the same current codebase can miss accidental format regressions.

### 16.1. Testing unknown optional and unknown critical fields

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.CorruptedFrameException;
import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class TlvParserTest {
    private static final int KNOWN_TRACE_ID = 0x0001;

    private static ByteBuf field(
            int tag, int flags, byte[] value) {
        ByteBuf out = Unpooled.buffer();
        out.writeShort(tag);
        out.writeByte(flags);
        out.writeInt(value.length);
        out.writeBytes(value);
        return out;
    }

    @Test
    void boQuaUnknownNonCriticalField() {
        ByteBuf input = Unpooled.buffer();
        input.writeShort(KNOWN_TRACE_ID);
        input.writeByte(0);
        input.writeInt(2);
        input.writeBytes(new byte[] {10, 11});

        input.writeShort(0x7000);
        input.writeByte(0); // Non-critical.
        input.writeInt(3);
        input.writeBytes(new byte[] {1, 2, 3});

        try {
            Map<Integer, byte[]> fields =
                    TlvParser.parse(input, Set.of(KNOWN_TRACE_ID));

            assertArrayEquals(
                    new byte[] {10, 11}, fields.get(KNOWN_TRACE_ID));
            assertEquals(1, fields.size());
        } finally {
            input.release();
        }
    }

    @Test
    void tuChoiUnknownCriticalField() {
        ByteBuf input = field(
                0x7001, TlvParser.FLAG_CRITICAL, new byte[] {1});

        try {
            assertThrows(CorruptedFrameException.class,
                    () -> TlvParser.parse(input, Set.of(KNOWN_TRACE_ID)));
        } finally {
            input.release();
        }
    }

    @Test
    void tuChoiFieldBiLap() {
        ByteBuf input = Unpooled.buffer();
        for (int i = 0; i < 2; i++) {
            input.writeShort(KNOWN_TRACE_ID);
            input.writeByte(0);
            input.writeInt(1);
            input.writeByte(i);
        }

        try {
            assertThrows(CorruptedFrameException.class,
                    () -> TlvParser.parse(input, Set.of(KNOWN_TRACE_ID)));
        } finally {
            input.release();
        }
    }
}
~~~

Tests must release buffers they allocate. The parser consumes the reader index without releasing the input; ownership remains with the test/caller.

### 16.2. Testing version selection

~~~java
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class VersionNegotiatorTest {

    @Test
    void chonVersionCaoNhatTrongTapGiaoNhau() {
        var client = List.of(
                new ProtocolVersion(1, 0),
                new ProtocolVersion(1, 1),
                new ProtocolVersion(2, 0));

        var server = Set.of(
                new ProtocolVersion(1, 0),
                new ProtocolVersion(1, 1));

        assertEquals(
                new ProtocolVersion(1, 1),
                VersionNegotiator.selectHighestCommon(client, server)
                        .orElseThrow());
    }

    @Test
    void khongCoVersionChungThiTuChoi() {
        var client = Set.of(new ProtocolVersion(2, 0));
        var server = Set.of(new ProtocolVersion(1, 1));

        assertTrue(VersionNegotiator
                .selectHighestCommon(client, server)
                .isEmpty());
    }
}
~~~

### 16.3. Testing framing with EmbeddedChannel

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VersionedFramingTest {

    @Test
    void frameCoTheDenThanhNhieuManh() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        VersionedMessageDecoder.HEADER_BYTES
                                + VersionedMessageDecoder.MAX_PAYLOAD_BYTES,
                        10, 4, 0, 0, true));

        try {
            // 14-byte header and payload "ABC".
            byte[] wire = new byte[] {
                    0x4E, 0x54, 1, 1, 7, 0,
                    0, 0, 0, 9,
                    0, 0, 0, 3,
                    'A', 'B', 'C'
            };

            channel.writeInbound(Unpooled.wrappedBuffer(
                    java.util.Arrays.copyOfRange(wire, 0, 8)));
            assertNull(channel.readInbound());

            channel.writeInbound(Unpooled.wrappedBuffer(
                    java.util.Arrays.copyOfRange(wire, 8, wire.length)));

            ByteBuf frame = channel.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(17, frame.readableBytes());
            } finally {
                frame.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` verifies that decoders handle fragmentation and tests parser/state logic. It does not prove two independent binaries are compatible. Add a test matrix with frame fixtures from old/new releases, testing old clients against new servers and new clients against old servers.

### 16.4. Compatibility test matrix

| Client fixture | Server parser | Expected outcome |
|---|---|---|
| v1, without new field | v1.1 | Parses successfully, applies default |
| v1.1, with unknown non-critical field | v1 | Skips exact length, preserves old semantics |
| v1.1, with unknown critical field | v1 | Rejects cleanly |
| v1, without advertising capability | v1.1 | Server avoids using new feature |
| v2, no common major | v1 | Handshake rejects, never parses as v1 |
| v1.1, new field with invalid length | v1.1 | Protocol error |
| v1.1, duplicate single-valued field | v1.1 | Rejected per schema |
| v1.1, optional field absent | v1.1 | Exact documented default applied |

## 17. Anti-patterns when evolving protocols

| Anti-pattern | Consequence | Right approach |
|---|---|---|
| Adding a required field in a minor version | Old clients omit it and new servers break | Add optional fields with defaults; use new capability/major if required |
| Reusing deprecated tag IDs | Old readers misinterpret new data | Never reuse IDs |
| Always rejecting unknown fields | Poor forward compatibility | Skip unknown non-critical fields by exact length |
| Skipping unknown critical fields too | Both peers execute divergent semantics | Reject when critical fields are unrecognized |
| Absent field defaults to broad permissions | Authorization vulnerability | Safe defaults, independent auth/authorization |
| Picking client's highest version unsupported by server | Parse failures or ambiguous downgrades | Select from intersection per server policy |
| Auto-falling back to old version on handshake failure | Downgrades or masks protocol bugs | Distinguish no-common-version from handshake error; no blind fallback |
| Using application version as wire version | Unrelated releases complicate negotiation | Manage wire versions separately |
| Changing semantics of an existing field | Both sides parse yet behave differently | Introduce a new field or major version |
| Unbounded TLV lengths | Memory exhaustion | Cap frames, fields, and total field count |
| Leaving duplicate-field rules undefined | Parsers pick different values | Reject or explicitly define repeatable fields |
| Using capabilities instead of authorization | Clients self-enable privileged actions | Capabilities signal support only; authorize separately |
| Rolling out clients before servers | New requests hit un-upgraded nodes | Servers understand first; clients send only after negotiation |
| Testing new parsers only with new fixtures | Misses wire regressions | Golden fixtures and cross-version matrix |

## 18. Checklist before releasing a protocol change

Before adding a version, capability, or optional field, answer:

- Does the change preserve framing and existing field semantics?
- Is it a patch, minor, or major change under the protocol policy?
- How do older clients/servers handle the new field?
- How are unknown non-critical and unknown critical fields distinguished?
- What is the exact default when the field is absent?
- Do zero, empty, and null differ?
- Have the tag ID, message type, or enum values ever been used before?
- Are length, flags, duplicates, and reserved bits validated?
- Must the capability be negotiated before use?
- Is the selected version bound to the session/TLS handshake?
- Is a fallback/downgrade policy defined?
- Are golden fixtures maintained for both old and new versions?
- Are old-client/new-server and new-client/old-server combinations tested?
- Does the rollout follow server-first, capability gating, and telemetry?
- Have deprecation windows and end-of-support dates been published?
- Are frame, queue, in-flight request limits, and backpressure enforced?

### Self-check questions

1. **What is backward compatibility in this lesson?** Newer servers/readers process data from older clients/writers.
2. **What condition does forward compatibility require?** Older readers must have safe rules to skip non-critical extensions while keeping legacy semantics intact.
3. **What does version negotiation select?** A shared wire protocol version supported by both client and server.
4. **How do capabilities differ from versions?** Capabilities enable specific features; versions define baseline wire rules.
5. **When is adding an optional field safe?** When it has a compatible default, leaves existing semantics unchanged, and parsers handle unknown fields properly.
6. **What should a reader do with an unknown non-critical TLV?** Validate its length and skip that exact number of bytes.
7. **What should a reader do with an unknown critical TLV?** Reject the message/session per policy because mandatory semantics are unknown.
8. **Why never reuse tag IDs?** Old readers could interpret the new field under its retired meaning and misbehave.
9. **Is an absent field the same as a zero value?** No, unless the schema explicitly defines them as equivalent.
10. **Can capabilities serve as access permissions?** No; authentication and authorization are separate mechanisms.
11. **Why must version negotiation defend against downgrades?** Intermediaries or blind fallbacks can force peers onto older, weaker versions.
12. **Does `EmbeddedChannel` prove two releases are compatible?** Not on its own; golden wire fixtures and cross-version tests are needed.
13. **When must the major version increment?** When framing or mandatory semantics change such that old readers can no longer process safely.
14. **Why should servers understand new fields before clients send them?** So rolling deployments do not send new fields to un-upgraded nodes.
15. **Does a frame with a valid length guarantee a compatible message?** No; parsers must still verify version, type, field semantics, and session state.

**Key takeaway:** Safe protocol evolution relies on three coordinated layers: **version negotiation** picks shared baseline rules, **capability negotiation** enables mutually supported features, and **optional fields with explicit defaults** allow payload growth. Preserve existing field semantics, never reuse tag IDs, skip unknown non-critical fields by exact length, and reject unknown critical fields. In Netty, place framing and codecs before session handlers, store negotiated state per Channel, protect handshakes with appropriate TLS, bound sizes, and test with golden fixtures alongside `EmbeddedChannel` so multiple generations of clients and servers can coexist smoothly during rollouts.
