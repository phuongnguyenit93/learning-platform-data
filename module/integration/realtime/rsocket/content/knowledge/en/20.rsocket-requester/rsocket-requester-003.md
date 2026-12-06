# Configuring dataMimeType, metadataMimeType, and RSocketStrategies

`RSocketRequester` enables Spring applications to send requests over RSocket using Java types and reactive APIs. When `.data(...)` is called, the framework needs to know how to convert the object into bytes; when a response arrives, the framework needs to know how to decode bytes into a Java type. Metadata also needs its own format so the responder can read the route, tenant, trace context, or authentication information.

Three components work together:

- **`dataMimeType`** determines the default format of the data portion in the payload, such as JSON or binary data.
- **`metadataMimeType`** determines the format of the metadata section. When using Composite Metadata, the section can contain multiple entries with their own MIME types.
- **`RSocketStrategies`** groups the encoders, decoders, and metadata extractors that Spring uses to convert payloads and extract metadata.

These values must be compatible between the client and the server. If the client sends JSON while the server only has a CBOR decoder, the request may reach the transport successfully but fail during decoding. If the metadata section is sent as Composite Metadata while the receiver configures a single MIME type, the route or custom metadata may not be read properly.

## 1. Data and Metadata Are Two Distinct Parts

An RSocket `Payload` has two logical regions: data and metadata. Data carries the main body of the message; metadata carries control information or additional context.

Example of a device status lookup request:

| Component | Example | Purpose |
|---|---|---|
| Data | `DeviceQuery("device-42")` | Business parameters of the query |
| Routing metadata | `devices.status` | Select the target handler |
| Tenant metadata | `tenant-a` | Authenticated tenant context |
| Trace metadata | `trace-9f2...` | Correlate logs and traces |

Data and metadata are encoded separately. `dataMimeType` describes the byte format of the data; `metadataMimeType` describes the byte format of the metadata section. You should not put all control information into the data DTO merely because metadata codecs have not been configured yet.

Example data DTOs:

```java
import java.time.Instant;

public record DeviceQuery(String deviceId) {}

public record DeviceStatus(
    String deviceId,
    String state,
    Instant observedAt
) {}
```

`DeviceQuery` and `DeviceStatus` form the business contract. The MIME type indicates which format both sides should use to serialize/deserialize these types.

## 2. `dataMimeType` Determines the Format of Data

`dataMimeType` is the default MIME type for the data portion of payloads on the connection. Common choices include:

| MIME type | Suitable Content | Common Codec |
|---|---|---|
| `application/json` | JSON DTOs, Java records, business objects | Jackson JSON encoder/decoder |
| `application/cbor` | Compact CBOR data | Corresponding CBOR encoder/decoder |
| `application/octet-stream` | Bytes or binary data | Byte array/buffer codec |
| `text/plain` | Plain text strings | String encoder/decoder |
| Custom MIME type | Protobuf or application-specific format | Corresponding custom codec |

The MIME type must match the actual byte format. Do not set `application/json` for a `byte[]` containing Protobuf or a compressed file. Conversely, do not choose `application/octet-stream` and expect Spring to automatically deserialize bytes into a JSON record without conversion rules.

`dataMimeType` is declared during connection setup and serves as the default format for data on that connection. It is not a parameter changed arbitrarily on every `.data(...)` call. If a connection needs to exchange multiple kinds of data, use an envelope format with a clear discriminator, codecs supporting the required types, or design separate connections/contracts as needed.

## 3. `metadataMimeType` Determines the Format of the Metadata Section

The metadata section can be encoded using a single MIME type or Composite Metadata.

**Single metadata MIME type** means the entire metadata section is interpreted according to one agreed-upon format. This is suitable when the application only needs a single metadata block and does not require multiple independent entries.

**Composite Metadata** allows a single metadata section to contain multiple entries. Each entry has its own MIME type, such as routing, authentication, or custom metadata. The envelope MIME type is:

```text
message/x.rsocket.composite-metadata.v0
```

A Composite Metadata section can contain:

| Entry | Entry MIME type | Illustrative Content |
|---|---|---|
| Routing | `message/x.rsocket.routing.v0` | `devices.status` |
| Authentication | `message/x.rsocket.authentication.v0` | Credentials in standard format |
| Tenant | `application/vnd.example.tenant+json` | Tenant ID |
| Tracing | `application/vnd.example.trace+json` | Trace context |

When using `.route(...)` together with multiple `.metadata(...)` calls, Composite Metadata is the standard choice because routing and custom metadata can coexist in the same metadata section. If a single metadata MIME type is configured, do not assume you can simultaneously attach multiple entries with different MIME types.

## 4. Role of `RSocketStrategies`

`RSocketStrategies` is the collection of Spring components used to convert RSocket data. Key components include:

- **Encoders:** convert Java objects into `DataBuffer`/bytes according to the appropriate MIME type.
- **Decoders:** convert received bytes into Java objects.
- **Metadata extractor registry:** recognize metadata entries and map them to headers or values for handlers to use.
- **Message conversion support components:** connect codecs with Spring Messaging and reactive models.

When using `RSocketRequester`, encoders are used for objects passed through `.data(...)` or metadata objects. Decoders are used for responses in `retrieveMono(...)` and `retrieveFlux(...)`. On the server side, strategies are used to decode request payloads before invoking handlers and encode responses when returning them to the peer.

`RSocketStrategies` is a conversion configuration at the Spring layer, not an automatic codec negotiation mechanism between two peers. Client and server must both support the MIME type and have the corresponding codecs. Declaring the same MIME type string is not sufficient if the actual bytes or DTO structures differ.

## 5. Configuring RSocketRequester.Builder

Example of configuring a client to use JSON for data and Composite Metadata for metadata:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

public class RSocketClientFactory {
    private static final MimeType DATA_MIME =
        MimeTypeUtils.APPLICATION_JSON;

    private static final MimeType METADATA_MIME =
        MimeType.valueOf("message/x.rsocket.composite-metadata.v0");

    private final RSocketStrategies strategies;

    public RSocketClientFactory(RSocketStrategies strategies) {
        this.strategies = strategies;
    }

    public Mono<RSocketRequester> connect(String host, int port) {
        return RSocketRequester.builder()
            .dataMimeType(DATA_MIME)
            .metadataMimeType(METADATA_MIME)
            .rsocketStrategies(strategies)
            .connectTcp(host, port);
    }
}
```

Three important settings are applied on the builder before connecting:

1. `dataMimeType(...)` selects the default data format.
2. `metadataMimeType(...)` selects the metadata section format.
3. `rsocketStrategies(...)` supplies codecs and metadata extractors for conversion.

`connectTcp(...)` returns `Mono<RSocketRequester>`, so connecting remains asynchronous. In a real application, the connection should be managed by a bean/lifecycle owner and reused within an appropriate scope rather than creating a new connection per request. For WebSocket, use the WebSocket connection method and corresponding URI; MIME types and strategies play the same role.

## 6. Registering Codecs for JSON

If the application uses Spring Boot's default JSON codecs, you may not need to create additional encoders/decoders yourself. When customization is required—such as registering specific Jackson codecs—configure `RSocketStrategies`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.rsocket.RSocketStrategies;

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

The example above illustrates adding JSON codecs. When the application needs multiple payload types, ensure other encoders/decoders remain present, such as `String`, `byte[]`, or specialized codecs. Avoid accidentally replacing all default codecs just to add a new one. Inspect the final `RSocketStrategies` used by the application and the codec order when multiple encoders support the same type.

With Spring Boot, an `RSocketStrategies` bean can be picked up by auto-configured RSocket components depending on the mechanism of the version in use. If you manually create an `RSocketRequester` or server factory, explicitly pass the corresponding strategies so the client/server uses the defined codecs.

## 7. Sending and Receiving DTOs via RSocketRequester

Once JSON codecs are configured, the client can send Java records directly:

```java
Mono<DeviceStatus> status = requester
    .route("devices.status")
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

Spring selects an encoder matching `DeviceQuery` and the requester's `dataMimeType`. When the response arrives, the decoder converts the bytes into `DeviceStatus`. The server handler can receive the corresponding DTO:

```java
@Controller
public class DeviceHandler {
    private final DeviceService service;

    public DeviceHandler(DeviceService service) {
        this.service = service;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
        return service.getStatus(query.deviceId());
    }
}
```

Client and server must agree on the schema of `DeviceQuery` and `DeviceStatus`. Codecs only solve serialization; they do not automatically guarantee that two application versions share the same field semantics, measurement units, or compatibility rules.

## 8. Sending Custom Metadata with Composite Metadata

Define custom metadata MIME types and DTOs:

```java
public record TenantMetadata(String tenantId) {}

public record TraceMetadata(String traceId) {}
```

```java
static final MimeType TENANT_MIME =
    MimeType.valueOf("application/vnd.example.tenant+json");

static final MimeType TRACE_MIME =
    MimeType.valueOf("application/vnd.example.trace+json");
```

The client can add multiple metadata entries to a single request:

```java
Mono<DeviceStatus> status = requester
    .route("devices.status")
    .metadata(new TenantMetadata("tenant-a"), TENANT_MIME)
    .metadata(new TraceMetadata("trace-9f2"), TRACE_MIME)
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

Because there are multiple entries with different MIME types, the connection needs Composite Metadata for the metadata section. Custom MIME types must be agreed upon by both sides, and codecs must be able to decode the corresponding objects.

Metadata is not proof of authentication. The server must verify the principal and check whether the tenant belongs to the principal's access rights. Do not trust `tenantId` sent by the client just because it decoded successfully.

## 9. Configuring the Server-Side Metadata Extractor

On the server, the metadata extractor maps entries in Composite Metadata to headers so handlers can read them. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;

@Configuration
public class RSocketServerConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder()))
            .metadataExtractorRegistry(registry -> {
                registry.metadataToExtract(
                    TENANT_MIME, TenantMetadata.class, "tenant");
                registry.metadataToExtract(
                    TRACE_MIME, TraceMetadata.class, "trace");
            })
            .build();
    }
}
```

The handler can receive the extracted headers:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(
        @Payload DeviceQuery query,
        @Header("tenant") TenantMetadata tenant,
        @Header("trace") TraceMetadata trace) {

    return deviceService.getStatusForTenant(
        query.deviceId(), tenant.tenantId());
}
```

The imports and codec bean in the example provide a configuration skeleton. In a real project, avoid declaring duplicate `RSocketStrategies` if Spring Boot already provides an equivalent customized bean. Ensure JSON codecs are registered for both data DTOs and metadata DTOs; if metadata is encoded in another format, a corresponding codec for that MIME type is needed.

## 10. Setup Metadata and Per-Request Metadata

`RSocketRequester.Builder` also supports setup payloads/metadata when establishing a connection:

```java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(DATA_MIME)
    .metadataMimeType(METADATA_MIME)
    .setupRoute("client.connect")
    .setupData(new ClientInfo("dashboard", "2.1"))
    .setupMetadata(new ClientAuth(accessToken), AUTH_MIME)
    .rsocketStrategies(strategies)
    .connectTcp(host, port)
    .block();
```

The snippet illustrates a synchronous initialization boundary; in a reactive pipeline, keep `Mono<RSocketRequester>` instead of calling `block()`. Setup metadata is suitable for session-bound information such as client identity or initial credentials. Metadata from `.route(...).metadata(...)` is suitable for per-request context such as tenant, trace ID, or idempotency key.

`dataMimeType` and `metadataMimeType` are the default formats declared for the connection during setup; they do not change automatically per route. With Composite Metadata, each entry has its own MIME type within the same metadata section. Do not confuse the envelope MIME type with individual entry MIME types.

## 11. When Is a Custom Codec Needed?

Custom codecs are needed when the exchange format is not supported by default codecs or requires special optimization.

| Requirement | Configuration Approach |
|---|---|
| JSON DTO | Jackson encoder/decoder matching `application/json` |
| CBOR | CBOR encoder/decoder and `application/cbor` |
| Protobuf | Codec for generated messages and an agreed-upon MIME type |
| Binary `byte[]` | Byte array codec and `application/octet-stream` |
| Custom domain metadata | Metadata DTO, custom MIME type, and metadata extractor |
| Multiple metadata entries | Composite Metadata with codecs for each entry |

A codec must declare its supported MIME types and the Java types it can encode/decode. When multiple codecs exist, their order and specificity of supported types can affect which codec is chosen. Do not register two codecs with the same priority for the same type and MIME type without clear rules.

For large binary payloads, avoid deserializing the entire payload into a single object if it can be processed in chunks/streams. Codecs do not replace limits on payload size, metadata size, or decompressed data size.

## 12. MIME Type Compatibility Between Client and Server

MIME types in SETUP establish a format contract for the connection. Client and server must agree on:

1. Which data MIME type is used for payloads.
2. Whether the metadata section is a single MIME type or Composite Metadata.
3. If composite, what MIME type and schema each entry has.
4. Which codecs encode and decode each Java type.
5. Schema versioning and how unknown/new fields are handled.
6. Error types returned when a MIME type or data is unsupported.

Do not treat MIME type declarations as an automatic content negotiation protocol like HTTP `Accept`. Both peers must be configured compatibly; one side will not automatically convert JSON to CBOR just because a JSON decoder is missing.

Common errors include:

- The client sets `application/json`, while the server only has a CBOR decoder.
- Metadata is sent as Composite, while the server configures a single MIME type.
- The client sends custom metadata, while the server has not registered an extractor/decoder.
- The MIME type string matches, but DTOs on both sides have incompatible schemas or field types.
- A custom codec overwrites or drops default codecs needed for `String`/`byte[]`.
- Using single metadata when routing and multiple metadata entries require Composite Metadata.
- Changing the MIME type on one side without deploying the change concurrently on the other side.

When changing formats, deploy with a compatibility strategy: support both old and new versions during the transition window, version custom MIME types when schemas are genuinely incompatible, and only remove the old format after peers have been upgraded.

## 13. Security and Resource Limits

MIME types and codecs are not security mechanisms. Metadata can contain tenant, trace, or credential info; data can contain personal information or sensitive business data.

- Use TLS for TCP/WebSocket when data traverses untrusted networks.
- Authenticate peers and authorize each route; do not trust roles or tenants simply because they appear in metadata.
- Do not log tokens, passwords, or sensitive payloads.
- Limit data and metadata sizes before deep decoding if the transport/decoder supports it.
- Limit the number of Composite Metadata entries, route length, and individual field lengths.
- Control JSON nesting depth and collection element counts to avoid payloads that exhaust CPU/memory.
- Only register decoders for MIME types that are actually supported.

If using JSON polymorphic typing, configure an allowlist of permitted types and avoid enabling arbitrary deserialization from peer-supplied class names. Data on the wire is always untrusted, even when the MIME type matches.

## 14. Testing and Diagnostics

Both sides of the connection should be tested:

| Test | What to Verify |
|---|---|
| JSON data | DTOs encode/decode correctly on client and server |
| Binary payload | `byte[]` is preserved intact, not unintentionally serialized as JSON |
| Composite Metadata | Routing and multiple metadata entries are read properly |
| Metadata extractor | Tenant/trace headers are mapped to the correct types |
| MIME mismatch | Decoding/unsupported MIME errors are reported clearly rather than turning into empty data |
| Schema compatibility | Different client/server versions handle new fields according to the contract |
| Setup metadata | Client identity/auth metadata is received properly during connection setup |
| Security | Spoofed metadata does not bypass authentication/authorization |
| Payload limits | Oversized data/metadata is rejected per policy |

`StepVerifier` can be used to verify `Mono`/`Flux` after payloads are decoded. Integration tests should start real TCP or WebSocket requesters and responders, because standalone codec unit tests cannot verify MIME types in SETUP, routing metadata, and the metadata section on the wire.

When investigating failures, record the data MIME type, metadata MIME type, route, codec type, and correlation ID. Do not log full metadata or payloads if they may contain secrets. Monitor encode/decode failure counts, unsupported MIME types, metadata extraction failures, payload sizes, and latency by route.

## 15. Design Rules

1. Choose `dataMimeType` according to the actual byte format of the data.
2. Choose `metadataMimeType` according to the metadata section structure; use Composite Metadata when multiple entries with different MIME types are needed.
3. Configure `RSocketStrategies` with corresponding encoders/decoders on both client and server.
4. Register metadata extractors for custom entries that handlers need to read.
5. Do not treat MIME types as automatic content negotiation; both peers must implement a compatible contract.
6. Use setup metadata for connection context and request metadata for per-interaction context.
7. Preserve necessary default codecs when adding custom codecs; verify codec order and supported types.
8. Version schemas/MIME types when making incompatible changes.
9. Protect metadata/data and enforce size limits before deep decoding.
10. Test over real transports to verify encoding, decoding, routing, and metadata extraction.

`dataMimeType` tells how to read data, `metadataMimeType` tells how to read the metadata section, and `RSocketStrategies` provides codecs and extractors to convert those two parts into Java types. When the client and server agree on MIME types, schemas, and codecs, `RSocketRequester` can cleanly exchange DTOs and metadata over TCP or WebSocket without coupling business logic to protocol byte details.