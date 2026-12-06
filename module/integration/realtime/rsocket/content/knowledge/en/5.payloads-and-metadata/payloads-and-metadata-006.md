# WellKnownMimeType and Metadata Type Identifiers

In RSocket, a payload can carry two independent data sections: **data** and **metadata**. Data typically holds business content such as a `QuoteRequest` object; metadata holds information helping the receiver know how to route, authenticate, trace, or interpret the payload. Both parts are transmitted as bytes, so both sides must agree on the encoding.

A MIME type is a label describing the format or meaning of bytes. RSocket transmits default MIME types for data and metadata in the `SETUP` frame. When using Composite Metadata, each metadata entry also carries its own MIME type. `WellKnownMimeType` provides short identifiers for MIME types standardized in RSocket extensions, allowing them to be represented more compactly in Composite Metadata.

## 1. Data MIME Type and Metadata MIME Type

RSocket distinguishes two kinds of content in a payload:

| Component | Meaning | Examples |
|---|---|---|
| Data | Primary content of the interaction, typically a business request or response. | JSON of `QuoteRequest`, image bytes, or binary data. |
| Metadata | Additional information accompanying the connection, request, or payload. | Route, authentication info, trace context, tenant, or schema version. |

In the `SETUP` frame, the connection initiator announces two independent MIME types:

- `dataMimeType` describes how to interpret the data section, such as `application/json` or `application/cbor`.
- `metadataMimeType` describes the format of the metadata section. When using Composite Metadata, the value is typically `message/x.rsocket.composite-metadata.v0`.

A MIME type is not the content itself and does not perform serialization. It merely indicates which format the following bytes should be interpreted as. If the sender encodes JSON while the receiver decodes as CBOR, the exchange may still succeed at the transport layer, yet the data cannot be interpreted properly.

For example, a payload can contain JSON in the data section and multiple metadata entries in different formats:

```text
SETUP
  dataMimeType     = application/json
  metadataMimeType = message/x.rsocket.composite-metadata.v0

PAYLOAD
  data
    { "symbol": "ACME" }
  metadata (Composite Metadata)
    message/x.rsocket.routing.v0        -> quotes.latest
    application/vnd.acme.trace+json     -> { "traceId": "trace-123" }
    message/x.rsocket.authentication.v0 -> authentication info
```

Here, `metadataMimeType` describes the entire metadata region as a list of Composite Metadata entries. The MIME type inside each entry describes the format of that specific metadata value.

## 2. What Is a Well-Known MIME Type?

A standard MIME type is transmitted as a string, such as `application/json`. To reduce metadata size, RSocket defines a table of common MIME types with numeric identifiers in the range `0` to `127`. These are **well-known MIME types**.

In Java, the RSocket library provides the enum `io.rsocket.metadata.WellKnownMimeType` to map between:

- Enum constant names in source code, e.g., `APPLICATION_JSON`.
- MIME type strings, e.g., `application/json`.
- Numeric identifiers used in Composite Metadata headers.

Common values:

| Enum Constant | MIME Type | Typical Usage |
|---|---|---|
| `APPLICATION_JSON` | `application/json` | JSON content. |
| `APPLICATION_CBOR` | `application/cbor` | CBOR content. |
| `APPLICATION_OCTET_STREAM` | `application/octet-stream` | Generic binary data. |
| `TEXT_PLAIN` | `text/plain` | Plain text. |
| `MESSAGE_RSOCKET_COMPOSITE_METADATA` | `message/x.rsocket.composite-metadata.v0` | Outer format for multiple metadata entries. |
| `MESSAGE_RSOCKET_ROUTING` | `message/x.rsocket.routing.v0` | Routing metadata. |
| `MESSAGE_RSOCKET_AUTHENTICATION` | `message/x.rsocket.authentication.v0` | Authentication metadata. |
| `MESSAGE_RSOCKET_TRACING_ZIPKIN` | `message/x.rsocket.tracing-zipkin.v0` | Tracing metadata in Zipkin format. |

The list above shows representative entries only. The standard table also contains MIME types for many other data formats and content types. Refer to the table of the library/protocol version in use instead of assigning arbitrary numeric IDs to MIME types.

A well-known MIME type is an RSocket convention, not a dedicated serializer. For instance, `APPLICATION_JSON` helps both sides recognize the string `application/json`; encoders and decoders remain responsible for converting Java objects to JSON bytes and back.

## 3. Looking Up Identifiers in Java

`WellKnownMimeType` provides methods to look up by MIME type string or by identifier:

```java
import io.rsocket.metadata.WellKnownMimeType;

WellKnownMimeType json =
    WellKnownMimeType.fromString("application/json");

if (json == WellKnownMimeType.UNPARSEABLE_MIME_TYPE) {
    throw new IllegalArgumentException("Unsupported MIME type");
}

String mimeType = json.getString();
byte identifier = json.getIdentifier();

WellKnownMimeType decoded =
    WellKnownMimeType.fromIdentifier(Byte.toUnsignedInt(identifier));

assert decoded == WellKnownMimeType.APPLICATION_JSON;
```

Key methods:

| Method | Function |
|---|---|
| `fromString(String)` | Finds the enum matching a known MIME type string. |
| `fromIdentifier(int)` | Finds the enum matching an identifier from `0` to `127`. |
| `getString()` | Retrieves the standard MIME type string represented by the enum. |
| `getIdentifier()` | Retrieves the identifier as a `byte`; valid values fall in the non-negative range `0` to `127`. |

Do not use the enum's `ordinal()` as a protocol identifier. `ordinal()` depends on enum constant declaration order in a particular library release; `getIdentifier()` is the value defined for the wire format. Likewise, `name()` returns the Java constant name like `APPLICATION_JSON`, not the MIME type string; use `getString()` when you need the MIME type string.

### Two Lookup States to Distinguish

`WellKnownMimeType` has two notable special values:

- `UNPARSEABLE_MIME_TYPE`: the string does not match a well-known MIME type, or the identifier is outside the valid range. A custom MIME type like `application/vnd.acme.trace+json` will return this value even though that string is still a valid MIME type in the application.
- `UNKNOWN_RESERVED_MIME_TYPE`: the identifier is within `0` to `127`, but is reserved or not yet recognized by the current library version.

Therefore, getting `UNPARSEABLE_MIME_TYPE` from `fromString()` does not mean custom metadata is invalid. It only indicates that the MIME type is not in the well-known table known to the current enum. In Composite Metadata, custom MIME types can be written as explicit strings.

When encountering a reserved but unknown identifier, a decoder can preserve the identifier and raw content to forward or process at an appropriate layer. Never reinterpret an unknown identifier as another MIME type.

## 4. Composite Metadata Enables Multiple Metadata Types

If a connection's metadata uses only a single format, the metadata MIME type in `SETUP` can point directly to that format. In real-world applications, however, a request may need a route, authentication credentials, and trace context at the same time. Composite Metadata solves this by packing multiple metadata entries into the same metadata region.

The wrapper region's MIME type is:

```text
message/x.rsocket.composite-metadata.v0
```

Each entry inside has its own MIME type and content. Entries are concatenated sequentially without needing a single shared JSON structure to contain everything. Consequently, routing can use RSocket's routing format, authentication can use the authentication format, and application-specific metadata can use JSON or CBOR.

```text
Composite Metadata
┌─────────────────────┬─────────────────────┬─────────────────────┐
│ Entry 1             │ Entry 2             │ Entry 3             │
│ routing MIME        │ authentication MIME │ custom trace MIME   │
│ route bytes         │ auth bytes          │ trace JSON bytes    │
└─────────────────────┴─────────────────────┴─────────────────────┘
```

Each entry can use a well-known MIME type or an explicitly encoded custom MIME type. Entry order is the order of appearance in the metadata region; the receiver must read through the region to locate the metadata types the application cares about.

## 5. Wire Structure of a Composite Metadata Entry

A Composite Metadata entry consists of a header identifying the MIME type, a content length field, and the content bytes:

```text
+----------------------+--------------------------+----------------------+
| MIME header          | Metadata length          | Metadata content     |
| 1 byte, optionally   | 3 bytes, unsigned,       | bytes matching       |
| plus MIME string     | big-endian               | length               |
+----------------------+--------------------------+----------------------+
```

The first byte of the MIME header uses the highest bit to distinguish two encoding modes:

| Highest Bit | Remaining 7 Bits | Following Bytes |
|---|---|---|
| `1` | Well-known MIME identifier, from `0` to `127`. | No MIME string; the 3-byte content length field follows immediately. |
| `0` | MIME string length minus `1`. | US-ASCII encoded MIME string, followed by the 3-byte content length field. |

For custom MIME types, the length-minus-one encoding represents strings from 1 to 128 bytes in 7 bits. The MIME string has no NUL terminator byte. For well-known MIME types, the highest bit is set and the remaining 7 bits hold the registered identifier.

The metadata length field consists of 3 unsigned bytes in big-endian order. This value specifies the byte count of the metadata entry's content, excluding the MIME header and the length field itself. After the content, the next entry begins immediately if more bytes remain in the Composite Metadata region.

Illustration of an entry using a well-known MIME type:

```text
+--------------------------+-------------------------+-------------------+
| 1xxxxxxx                 | length[23:16]           |                   |
| bit 7 = 1                | length[15:8]            | metadata content  |
| 7 bits = MIME identifier | length[7:0]             |                   |
+--------------------------+-------------------------+-------------------+
```

For a custom MIME type, the prefix begins with a byte whose highest bit is `0`, followed by the ASCII MIME string whose length is encoded in that first byte. The 3-byte content length field has the exact same meaning.

A Composite Metadata region can contain multiple consecutive entries:

```text
┌───────────────────── Composite Metadata ─────────────────────┐
│ MIME header │ 3-byte length │ content │ MIME header │ ...     │
└───────────────────────────────────────────────────────────────┘
```

The decoder must read the header first, determine whether it is an identifier or a MIME string, then read exactly 3 length bytes and extract the exact number of content bytes. Entries cannot be split by commas, newlines, or arbitrary delimiters.

## 6. Custom MIME Types and Compatibility

Not every metadata type is in the well-known table. Applications can define their own MIME types, for example:

```text
application/vnd.acme.trace-context+json
application/vnd.acme.tenant+json
application/vnd.acme.schema-version
```

Custom MIME types must follow a stable convention and be configured identically on both sides. When added to Composite Metadata, the sender encodes the MIME string explicitly instead of assigning a well-known identifier itself.

In `rsocket-core`, `CompositeMetadataCodec` has an overload accepting `String` for custom MIME types and an overload accepting `WellKnownMimeType` for known ones. `encodeAndAddMetadataWithCompression(...)` checks the MIME type string; if it matches the well-known table, it writes the compact identifier, otherwise it encodes the explicit MIME string.

```java
// Illustrates choosing the MIME style before writing a metadata entry.
WellKnownMimeType type = WellKnownMimeType.fromString(mimeType);

if (type == WellKnownMimeType.UNPARSEABLE_MIME_TYPE) {
    // Custom MIME type: write explicit MIME string.
    CompositeMetadataCodec.encodeAndAddMetadata(
        compositeMetadata, allocator, mimeType, metadataBytes);
} else {
    // Well-known MIME type: write compact identifier.
    CompositeMetadataCodec.encodeAndAddMetadata(
        compositeMetadata, allocator, type, metadataBytes);
}
```

This snippet illustrates selecting the codec overload; in real applications, create and manage `ByteBuf` lifecycles properly, release buffers once no longer used, and ensure `metadataBytes` is serialized according to the declared MIME type.

Guidelines when designing custom MIME types:

1. Use meaningful names and explicit versioning if metadata structure may evolve.
2. Pick one consistent content format, such as JSON or CBOR, and use matching encoders/decoders on both sides.
3. Do not reuse standard RSocket MIME types for proprietary application data structures.
4. Do not self-allocate identifiers in the well-known `0` to `127` range; use explicit MIME strings for custom types.
5. Check compatibility when upgrading libraries, because a reserved identifier may become recognized with a registered meaning in a newer version.

## 7. Using MIME Types in Spring RSocket

Spring RSocket commonly uses Composite Metadata by default so a request can carry multiple pairs of MIME types and metadata values. In most applications, you do not need to change the requester's metadata MIME type. When configuring connections manually, you can explicitly specify both data and metadata MIME types:

```java
MimeType compositeMimeType = MimeType.valueOf(
    WellKnownMimeType.MESSAGE_RSOCKET_COMPOSITE_METADATA.getString());

RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .metadataMimeType(compositeMimeType)
    .tcp("localhost", 7000);
```

In this example, `dataMimeType` is JSON; `metadataMimeType` is the Composite Metadata wrapper format. The server side must understand the same metadata format and have decoders for the MIME types sent by the application.

### Sending Custom Metadata

Suppose an application needs to send trace context along with a quote lookup request:

```java
MimeType traceMimeType = MimeType.valueOf(
    "application/vnd.acme.trace-context+json");

Mono<Quote> quote = requester
    .route("quotes.latest")
    .metadata(new TraceContext("trace-123"), traceMimeType)
    .data(new QuoteRequest("ACME"))
    .retrieveMono(Quote.class);
```

`route(...)` creates routing metadata using Spring RSocket's mechanism. The `metadata(...)` call adds another metadata entry with the custom MIME type. To serialize `TraceContext`, the requester must have an encoder compatible with that MIME type.

### Reading Metadata on the Server

`DefaultMetadataExtractor` lets you register MIME types and their corresponding Java types. For example:

```java
DefaultMetadataExtractor extractor =
    new DefaultMetadataExtractor(metadataDecoders);

extractor.metadataToExtract(
    traceMimeType,
    TraceContext.class,
    "traceContext");
```

Once the extractor is attached to the responder's `RSocketStrategies` configuration, the application can read the decoded value under the name `traceContext` in the handler, for instance via `@Header("traceContext")`. The decoder must be compatible with the requester's encoder. Spring provides built-in support for `message/x.rsocket.routing.v0` and maps the route to the `route` key; other MIME types must be registered as needed.

Do not assume that sending a metadata object automatically tells the server its corresponding Java type. Both sides must agree on the MIME type, byte structure, and decoder.

## 8. Distinguishing Metadata MIME Type from Entry MIME Types

A common mistake is setting the connection's `metadataMimeType` to `application/json` while sending Composite Metadata containing multiple entries. Those two configurations describe completely different formats:

| Configuration | Meaning |
|---|---|
| `metadataMimeType = application/json` | The entire metadata region is interpreted as one JSON document under simple metadata configuration. |
| `metadataMimeType = message/x.rsocket.composite-metadata.v0` | The metadata region is a sequence of entries; each entry declares its own MIME type. |
| An entry with MIME type `application/json` inside Composite Metadata | Only that specific entry's content is interpreted as JSON. |

If a peer expects Composite Metadata but receives metadata encoded as a single JSON document, the decoder will fail to parse the structure from the very first byte. Conversely, if a peer expects a single MIME type but receives a Composite Metadata stream, it cannot infer how to split entries.

Keep `metadataMimeType` at connection setup aligned with how per-request metadata is serialized. `dataMimeType` remains independent of both choices.

## 9. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Using `ordinal()` as MIME identifier. | Java enum order is not the wire identifier. | Use `getIdentifier()` and `fromIdentifier()`. |
| Using `name()` when needing the MIME string. | `name()` returns the enum name such as `APPLICATION_JSON`. | Use `getString()` to get `application/json`. |
| Treating `UNPARSEABLE_MIME_TYPE` as an invalid custom MIME type. | The enum only looks up the well-known table, not all application MIME types. | Encode custom MIME types as explicit strings. |
| Self-assigning an identifier to a custom MIME type. | The well-known ID range belongs to RSocket's standard table. | Choose a custom MIME string and register encoder/decoder. |
| Configuring a decoder for data but forgetting metadata. | Data and metadata have independent MIME types and encoders/decoders. | Configure metadata encoders on the requester and metadata extractor/decoders on the responder. |
| Using the wrong `metadataMimeType` in `SETUP`. | The two peers disagree on single metadata vs. Composite Metadata. | Align connection configuration; use `message/x.rsocket.composite-metadata.v0` when sending multiple entries. |
| Misreading entry length. | Content length is 3-byte unsigned big-endian, and the MIME header has two encoding modes. | Let RSocket codecs handle it; if writing a custom parser, validate every boundary before reading the buffer. |
| Mishandling unknown identifiers. | A peer may receive a reserved identifier not yet supported by its library version. | Preserve raw info if forwarding; do not reinterpret as a different type. |
| Sending tokens or sensitive data and logging all metadata. | Metadata can contain credentials or sensitive identifiers. | Mask sensitive values in logs and use secure transport; MIME types do not encrypt or authenticate content. |

## 10. Testing and Diagnostics

When testing metadata, verify the MIME type name, identifier, and decoded content.

**Testing well-known mapping:**

```java
WellKnownMimeType type =
    WellKnownMimeType.fromString("message/x.rsocket.routing.v0");

assert type == WellKnownMimeType.MESSAGE_RSOCKET_ROUTING;
assert WellKnownMimeType.fromIdentifier(
    Byte.toUnsignedInt(type.getIdentifier())) == type;
```

**Testing a custom MIME type:**

```java
String customMime = "application/vnd.acme.trace-context+json";

assert WellKnownMimeType.fromString(customMime)
    == WellKnownMimeType.UNPARSEABLE_MIME_TYPE;
```

The second assertion is expected: a custom MIME type is not in the well-known table, yet can still be used inside Composite Metadata if both sides understand it.

When inspecting packet captures or logs:

1. Identify the `metadataMimeType` announced in `SETUP`.
2. If it is Composite Metadata, check the highest bit of the MIME header to see whether the entry uses an identifier or a MIME string.
3. For a well-known entry, look up the identifier in the standard table or via `WellKnownMimeType.fromIdentifier()`.
4. For a custom entry, read the exact MIME string length and decode as US-ASCII.
5. Read the 3-byte big-endian content length, then extract that exact number of metadata bytes.
6. Verify that the encoder and decoder for that MIME type share the same convention on both sides.

Never log entire metadata buffers in production if they may contain authentication tokens, personal data, or sensitive trace baggage. Log only safe fields such as MIME type name, size, route, and approved correlation IDs; mask or omit secret values.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/) — frame structure, `SETUP`, data, and metadata.
- [Spring Framework: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html) — `RSocketRequester`, Composite Metadata, and `MetadataExtractor`.
- [RSocket Core 1.1.5: WellKnownMimeType](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/metadata/WellKnownMimeType.html) — enum, MIME type lookup, and identifiers.
- [RSocket Core 1.1.0: CompositeMetadataCodec](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.0/io/rsocket/metadata/CompositeMetadataCodec.html) — encoding/decoding Composite Metadata entries.

## Conclusion

MIME types indicate how to interpret data or metadata bytes. `WellKnownMimeType` maps standard RSocket MIME types to compact identifiers from `0` to `127`, while Composite Metadata enables multiple entries with independent formats to coexist within a single payload. When implementing, align MIME types in `SETUP`, use `getIdentifier()` instead of `ordinal()`, encode custom MIME types as explicit strings, and register matching decoders on the receiving side. These rules enable Java/Spring Boot peers and different RSocket implementations to exchange metadata consistently over TCP or WebSocket.
