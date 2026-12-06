# Registering Encoders, Decoders, and Codec Selection Order

In Spring RSocket, Java objects are not sent directly over the network. The framework needs an `Encoder` to turn objects into bytes and a `Decoder` to turn received bytes back into objects. Codec selection depends on the Java type to convert and the MIME type of the data or metadata section. When multiple codecs support the same type and MIME type, registration order can determine which codec is selected.

`RSocketStrategies` is where encoders, decoders, metadata extractors, and conversion components used by `RSocketRequester` and server-side message handlers are assembled. Registering the right codecs ensures client and server understand the same format; ordering codecs properly prevents a general or default codec from taking precedence over a specialized codec.

## 1. Encoders and Decoders in Spring

An `Encoder<T>` converts a Java value into a `DataBuffer` according to the requested MIME type. A `Decoder<T>` performs the reverse: it takes bytes and produces a Java value. Codecs typically support one or more MIME types and a specific set of data types.

Spring uses two main pieces of information to determine a suitable codec:

- **Java type:** the type to encode/decode, such as `DeviceQuery`, `DeviceStatus`, `byte[]`, or `String`.
- **MIME type:** the format of the bytes, such as `application/json`, `application/cbor`, or `application/octet-stream`.

A codec is only eligible when it supports both the Java type and the corresponding MIME type. For example, a Jackson JSON encoder suits DTOs that can be serialized to JSON when the MIME type is JSON; a byte array encoder suits `byte[]` and binary formats.

| Codec | Common data types | Common MIME types |
|---|---|---|
| `Jackson2JsonEncoder` | DTO, record, Java object | `application/json`, compatible JSON MIME types |
| `Jackson2JsonDecoder` | DTO, record, Java object | `application/json`, compatible JSON MIME types |
| `ByteArrayEncoder` / `ByteArrayDecoder` | `byte[]` | `application/octet-stream` |
| `StringEncoder` / `StringDecoder` | `String` | `text/plain` |
| CBOR codec | DTOs represented as CBOR | `application/cbor` |
| Protobuf codec | Protobuf generated messages | Agreed Protobuf MIME type |

Exact codec class names can vary depending on the Spring version and added dependencies. What must be verified is whether the codec supports the right `ResolvableType` and payload MIME type.

## 2. Distinguishing Data Codecs and Metadata Codecs

An RSocket payload has two logical sections: data and metadata. Both are bytes, but they can serve different purposes and use different MIME types.

| Section | Role | Example |
|---|---|---|
| Data | Business content of the request/response | `DeviceQuery`, `OrderCommand` |
| Metadata | Routing or contextual information | Route, tenant, trace ID, credentials |

`dataMimeType` indicates the default format of data in the connection. `metadataMimeType` indicates the format of the metadata section. When metadata uses Composite Metadata, the section is a container holding multiple entries; each entry has its own MIME type.

Example of a client using JSON for data and Composite Metadata for metadata:

```java
private static final MimeType JSON = MimeTypeUtils.APPLICATION_JSON;
private static final MimeType COMPOSITE = MimeType.valueOf(
    "message/x.rsocket.composite-metadata.v0");

Mono<RSocketRequester> connection = RSocketRequester.builder()
    .dataMimeType(JSON)
    .metadataMimeType(COMPOSITE)
    .rsocketStrategies(strategies)
    .connectTcp(host, port);
```

The encoder for `DeviceQuery` is chosen based on the object's type and `dataMimeType`. When sending a metadata object via `.metadata(value, mimeType)`, a codec must support the metadata type and that specific entry's MIME type. On the receiving side, the decoder or metadata extractor must understand the same MIME type and byte layout.

## 3. How RSocketStrategies Assembles Codecs

`RSocketStrategies` provides ordered lists of encoders and decoders, along with metadata extractors, a data buffer factory, a route matcher, and a reactive adapter registry. The client can pass strategies into `RSocketRequester.Builder`; the server uses strategies to decode requests, extract metadata, and encode responses.

A basic configuration:

```java
@Configuration
public class RSocketCodecConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder()))
            .build();
    }
}
```

This adds JSON encoder/decoder instances to the strategies lists. The builder and Spring Boot may supply default codecs depending on the version and classpath. Before adding codecs, inspect the existing list to avoid duplicate registrations. If you need to customize a default codec, replace that codec or adjust its position instead of adding multiple similar codecs.

When a component manually builds an `RSocketRequester`, pass the same `RSocketStrategies` that the application intends to use:

```java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(JSON)
    .metadataMimeType(COMPOSITE)
    .rsocketStrategies(strategies)
    .connectTcp(host, port)
    .block(); // Only use at a synchronous bootstrap boundary
```

In a reactive pipeline, keep the `Mono<RSocketRequester>` result and do not call `block()` inside handlers or services. In a real application, the connection should be managed and reused by a lifecycle owner.

## 4. Spring Selects Codecs by Java Type and MIME Type

When encoding an object, the framework searches for an encoder capable of handling that Java type and requested MIME type. When decoding, the framework searches for a decoder matching the target type and the MIME type of the received bytes. The codec capability-check methods are `canEncode(ResolvableType, MimeType)` and `canDecode(ResolvableType, MimeType)`.

Example of selection checks:

```java
ResolvableType targetType = ResolvableType.forClass(DeviceQuery.class);
MimeType mimeType = MimeTypeUtils.APPLICATION_JSON;

boolean canEncode = encoder.canEncode(targetType, mimeType);
boolean canDecode = decoder.canDecode(targetType, mimeType);
```

Returning `true` from `canEncode` or `canDecode` only indicates that the codec can handle that type/MIME type pair. It does not guarantee that a given payload is valid or that both sides share the same schema. Malformed JSON can still cause the decoder to raise an error even though the MIME type and target type are supported.

During codec selection, list order matters: an earlier matching codec may be selected before a later matching codec. Therefore, if two codecs both support `DeviceQuery` and `application/json`, the one placed earlier typically determines how bytes are produced or decoded. Avoid configuring multiple overlapping codecs without a clear reason.

## 5. Why Does Codec Order Matter?

Suppose an application has:

- A general JSON codec supporting many DTOs.
- A specialized codec for `DeviceQuery` to normalize fields or optimize format.
- A binary codec supporting only `byte[]`.

If the general JSON codec precedes the specialized codec and both return `true` for `DeviceQuery` and the same MIME type, the general codec can be chosen. Even though the specialized codec is registered, it will not be invoked.

Common ordering guideline:

1. Specialized codecs for a specific type or MIME type.
2. Codecs for application formats with a clearly bounded scope.
3. General codecs like JSON for many DTOs.
4. Fallback or less specific codecs, if any.

There is no benefit in blindly pushing every custom codec to the front. Only prioritize codecs that have a narrower scope and need to win over another overlapping codec. For distinct MIME types, order does not matter if only one codec supports the MIME type in use.

## 6. Placing a Specialized Codec Before a General Codec

The builder APIs accept a consumer of the codec list, allowing insertion at the beginning of the list:

```java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> {
        encoders.add(0, new DeviceQueryEncoder());
        encoders.add(new Jackson2JsonEncoder());
    })
    .decoders(decoders -> {
        decoders.add(0, new DeviceQueryDecoder());
        decoders.add(new Jackson2JsonDecoder());
    })
    .build();
```

This example assumes `DeviceQueryEncoder` and `DeviceQueryDecoder` are application-implemented codecs that only accept the specialized type/MIME type. The general JSON codec handles the remaining DTOs. If the builder already contains default codecs, inspect the list and insert/replace at the appropriate index to avoid creating unnecessary duplicates.

Another way to avoid conflicts is to use a dedicated MIME type for the specialized codec, such as `application/vnd.example.device-query-v1`. When MIME types differ, the general JSON codec should only match formats it truly supports. Dedicated MIME types must be implemented consistently by both client and server.

## 7. Replacing or Configuring the Jackson Codec

If you need to configure Jackson with a custom `ObjectMapper`, use the same module configuration, naming strategy, date/time handling, and polymorphic typing required by the contract:

```java
@Configuration
public class RSocketCodecConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies(ObjectMapper objectMapper) {
        return RSocketStrategies.builder()
            .encoders(encoders -> {
                encoders.removeIf(Jackson2JsonEncoder.class::isInstance);
                encoders.add(0, new Jackson2JsonEncoder(objectMapper));
            })
            .decoders(decoders -> {
                decoders.removeIf(Jackson2JsonDecoder.class::isInstance);
                decoders.add(0, new Jackson2JsonDecoder(objectMapper));
            })
            .build();
    }
}
```

The snippet removes existing Jackson codecs of the same class before adding instances backed by the application's `ObjectMapper`. This prevents two Jackson codecs from competing for the same MIME type. Verify the constructor API of the Spring Framework version used in your project; if your version uses a different constructor or codec configuration, follow the same principle of replacing the old codec with a clearly configured one.

Do not enable unrestricted polymorphic deserialization merely to support multiple DTO types. Data received over the network is untrusted; permit only required types and validate data after decoding.

## 8. Codecs for Custom Metadata

Composite Metadata can contain multiple entries. Each entry has its own MIME type and can be decoded into a distinct Java type.

Example defining tenant metadata:

```java
public record TenantMetadata(String tenantId) {}

static final MimeType TENANT_MIME =
    MimeType.valueOf("application/vnd.example.tenant+json");
```

The client adds the metadata entry:

```java
Mono<DeviceStatus> result = requester
    .route("devices.status")
    .metadata(new TenantMetadata("tenant-a"), TENANT_MIME)
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

To encode `TenantMetadata`, client-side strategies must have an encoder supporting this type and `TENANT_MIME`. If using a Jackson JSON codec that supports `application/*+json` MIME types, that codec can be used. If using another format, register the corresponding codec.

On the server, `MetadataExtractorRegistry` maps the entry to a header:

```java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
    .metadataExtractorRegistry(registry ->
        registry.metadataToExtract(
            TENANT_MIME, TenantMetadata.class, "tenant"))
    .build();
```

The handler receives the extracted metadata:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(
        @Payload DeviceQuery query,
        @Header("tenant") TenantMetadata tenant) {
    return deviceService.getStatusForTenant(
        query.deviceId(), tenant.tenantId());
}
```

The metadata extractor requires a decoder compatible with the MIME type and target type. Without a suitable decoder, the entry may not be extracted as intended or the request may fail with an error. Do not treat tenant metadata as proof of authentication; the server must still verify the principal's permissions.

## 9. Distinguishing Metadata Extractors from Regular Decoders

Regular decoders convert a payload's data bytes into the Java type requested by a handler or requester. A metadata extractor processes the metadata section and maps recognized entries into values or headers in the message context.

| Component | Input | Output |
|---|---|---|
| Data decoder | Data bytes + target Java type + MIME type | DTO or business object |
| Data encoder | DTO/object + MIME type | Data bytes |
| Metadata decoder used by extractor | Metadata entry + MIME type + target type | Metadata object |
| Metadata extractor | Metadata section, usually Composite Metadata | Header/value in message context |

Routing metadata can be handled by the framework through the route matcher and metadata conventions. Custom metadata such as tenant or trace must be registered if handlers want to receive them as typed headers. There is no need to manually decode routing entries in business code when Spring already handles route mapping.

## 10. Inspecting the Active Codec Order

When codec selection errors occur, inspect the actual lists after building strategies. `RSocketStrategies` exposes the encoder/decoder lists for inspection:

```java
strategies.encoders().forEach(codec ->
    log.info("RSocket encoder: {}", codec.getClass().getName()));

strategies.decoders().forEach(codec ->
    log.info("RSocket decoder: {}", codec.getClass().getName()));
```

You can check which codecs support a specific type/MIME type pair:

```java
ResolvableType type = ResolvableType.forClass(DeviceQuery.class);
MimeType mime = MimeTypeUtils.APPLICATION_JSON;

strategies.encoders().stream()
    .filter(codec -> codec.canEncode(type, mime))
    .forEach(codec -> log.info("Can encode with {}", codec.getClass().getName()));
```

If multiple codecs are printed, all of them claim they can encode that type/MIME type pair. Inspect the list order and decide which codec should take precedence. Do not log actual payloads or metadata solely to diagnose codecs.

## 11. Testing Codecs and Selection Order

Testing should happen at three levels:

1. **Codec unit test:** verify the encoder produces the right bytes and the decoder reconstructs the right object for the chosen MIME type.
2. **Strategies test:** verify the codec list, which codecs support a type/MIME, and priority order.
3. **RSocket integration test:** verify real requester and server use the same contract, routing, and metadata extractor over the transport.

Example checking support capability:

```java
ResolvableType queryType = ResolvableType.forClass(DeviceQuery.class);
MimeType json = MimeTypeUtils.APPLICATION_JSON;

assertThat(strategies.encoders().get(0).canEncode(queryType, json))
    .isTrue();
```

This only checks whether the first codec supports the type/MIME pair. If a test needs to prove that a specific codec is selected, assert the codec's class or index and perform real encoding/decoding; `canEncode` alone does not prove selection behavior across every code path.

Cases to include:

- Two codecs supporting the same type/MIME to verify priority order.
- A specialized codec placed ahead of a general codec.
- An unsupported MIME type failing clearly.
- Malformed JSON raising a decode error rather than turning into an empty completion.
- Custom metadata entries encoded and extracted properly.
- Composite Metadata containing routing and multiple custom entries.
- Client and server using the same MIME type but incompatible schemas being caught.
- Default codecs for `String` and `byte[]` still working after adding custom codecs.

## 12. Common Mistakes When Registering Codecs

- Registering a codec that does not support the MIME type being used.
- Placing a specialized codec after a general codec with overlapping support.
- Adding a duplicate Jackson codec alongside the default one without checking the list.
- Configuring only an encoder on the client while forgetting the decoder on the server, or vice versa.
- Using the Composite Metadata MIME type as the MIME type of an individual entry.
- Configuring a data decoder without registering a metadata extractor for custom entries.
- Using the same MIME type for two different byte formats.
- Replacing Spring Boot's `RSocketStrategies` and accidentally losing necessary default codecs.
- Assuming identical MIME types imply identical DTO schemas.
- Enabling deserialization of arbitrary Java types from peer-sent data.

## 13. Design Rules

1. Select codecs by both Java type and MIME type; check `canEncode`/`canDecode` when diagnosing.
2. Use `RSocketStrategies` as the central place to manage encoders, decoders, and metadata extractors.
3. Place specialized codecs before general codecs when their supported scopes overlap.
4. Avoid duplicate codecs; intentionally replace the default codec when customization is needed.
5. Keep default codecs for `String`, `byte[]`, and other types the application uses.
6. Configure compatible encoders and decoders on both client and server.
7. Use metadata extractors to map Composite Metadata entries into typed headers.
8. Distinguish the metadata envelope MIME type from individual entry MIME types.
9. Test codec ordering and actual encoding/decoding over the transport.
10. Bound data sizes, validate after decoding, and do not trust peer-supplied metadata.

Spring selects codecs based on the Java type and the MIME type required by the payload. `RSocketStrategies` stores codecs in order, so an earlier matching codec can be selected ahead of a general codec placed later. When encoders, decoders, and metadata extractors are registered deliberately, the `RSocketRequester` client and server handlers convert data/metadata consistently, remain easy to test, and suffer fewer errors from competing codecs.
