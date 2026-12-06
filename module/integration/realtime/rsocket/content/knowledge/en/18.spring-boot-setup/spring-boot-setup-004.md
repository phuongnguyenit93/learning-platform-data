# Configuring RSocketStrategies, RSocketMessageHandler, and RSocketRequester.Builder

## Context: Aligning RSocket Encoding and Handling on Both Sides

In a Spring Boot application using RSocket, routes typically accept and return Java DTOs rather than operating directly on byte arrays. To turn DTOs into payloads and decode payloads back into objects, Spring needs to know the encoders, decoders, metadata handling rules, and message routing setup.

Three components play central roles:

- **RSocketStrategies** gathers codecs and strategies for handling RSocket data and metadata.
- **RSocketMessageHandler** connects RSocket messages to handler methods such as `@MessageMapping` and `@ConnectMapping`.
- **RSocketRequester.Builder** builds client requesters and configures codecs, MIME types, metadata, and transport before establishing connections.

When these components are inconsistently configured, the client may send JSON while the server decodes in another format, metadata may not be mapped to the expected headers, or routes may not be dispatched as intended. Explicit configuration gives you control over exchange formats, metadata extraction, and how requesters are built for each endpoint.

This lesson explains how to declare these three components in Spring Boot, how they work together, how to configure TCP/WebSocket, and what to verify alongside Spring Boot's auto-configuration.

## 1. Roles and Relationships Between the Three Components

| Component | Responsibility | Where Typically Used |
|---|---|---|
| RSocketStrategies | Registers encoders, decoders, metadata extractors, and supporting strategies | Server handlers and client requesters |
| RSocketMessageHandler | Receives messages, resolves routes, decodes parameters, and invokes handler methods | Server side, or any peer handling mapped messages |
| RSocketRequester.Builder | Configures and creates RSocketRequester instances for sending requests | Client side |

You can visualize the processing flow as follows:

~~~mermaid
flowchart TD
    A["RSocketRequester.Builder"] --> B["RSocketRequester"]
    B --> C["Encode DTO and metadata"]
    C --> D["RSocket transport"]
    D --> E["RSocketMessageHandler"]
    E --> F["RSocketStrategies"]
    F --> G["Decode payload and extract metadata"]
    G --> H["@MessageMapping handler"]
    H --> I["Mono / Flux response"]
    I --> F
    F --> J["Encode response"]
    J --> D
~~~

RSocketStrategies neither opens network connections nor executes business logic. It supplies the building blocks used by requesters and message handlers. RSocketMessageHandler dispatches incoming messages to application methods. RSocketRequester.Builder builds properly configured requesters to communicate with peers.

In a bidirectional application, each peer can both send and receive requests. In that case, the requester and message handler roles are not permanently tied to "client" or "server" in the HTTP sense.

## 2. RSocketStrategies: Configuring Codecs and Metadata

RSocketStrategies is the collection of components Spring uses to encode and decode RSocket content. Common settings include:

- Encoders to convert Java objects into data or metadata.
- Decoders to convert data or metadata into Java objects.
- Metadata extractors to pull metadata entries into values accessible from handlers.
- Route matchers to apply custom routing rules if needed by the application.

### Registering the Jackson JSON Codec

The following example configures Jackson encoder and decoder sharing a single ObjectMapper:

~~~java
@Configuration
class RSocketConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies(ObjectMapper objectMapper) {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder(objectMapper)))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder(objectMapper)))
            .build();
    }
}
~~~

ObjectMapper can be the bean provided by Spring Boot. Sharing the mapper keeps JSON rules consistent with the rest of the application, such as naming strategies, Java Time modules, or custom serializers.

This configuration snippet adds custom codecs to the encoder/decoder list. If the application uses Spring's default codecs, check the existing codec list before adding more to avoid duplicate registrations or unintended selection order. Add explicit Jackson codecs only when you need control over configuration or formatting.

The configuration class here and the metadata example below are two standalone illustrations. If you use a metadata extractor in the same application, merge the extractor registration into a single RSocketStrategies bean rather than declaring two beans with the same name.

Common imports used in the example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.rsocket.RSocketStrategies;
~~~

### Choosing Consistent Data MIME Types

Codecs determine how objects are serialized; MIME types identify the payload format agreed upon by both peers. If the client sends JSON, the data MIME type must indicate JSON and the server must have a matching decoder.

For example, configuring JSON on the client:

~~~java
RSocketRequester.Builder builder = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON);
~~~

MIME types must be agreed upon between peers. Registering a Jackson codec alone does not guarantee the remote peer selected the same data MIME type. At connection time, MIME types are exchanged in the SETUP info and used to interpret payload data.

If the application uses CBOR or Protobuf, register the corresponding codecs and configure the matching data MIME type. Do not send JSON while declaring a CBOR MIME type or vice versa.

### Configuring a Metadata Extractor

RSocket metadata can carry routing, authentication, tracing, or request-tracking information. With composite metadata, each entry has its own MIME type. Spring can extract a metadata type into a header so handlers can read it with `@Header`.

For example, an application using custom trace metadata:

~~~java
record TraceContext(String traceId, String source) {}

@Configuration
class RSocketMetadataConfiguration {

    static final MimeType TRACE_MIME =
        MimeType.valueOf("application/vnd.example.trace+json");

    @Bean
    RSocketStrategies rSocketStrategies(ObjectMapper objectMapper) {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder(objectMapper)))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder(objectMapper)))
            .metadataExtractorRegistry(registry ->
                registry.metadataToExtract(
                    TRACE_MIME,
                    TraceContext.class,
                    "trace"
                ))
            .build();
    }
}
~~~

When a client sends metadata with MIME type TRACE_MIME, the extractor decodes that entry into TraceContext and stores it in a header named trace. A handler can accept this value:

~~~java
@MessageMapping("sensor.status")
Mono<DeviceStatus> status(
        @Payload SensorQuery query,
        @Header("trace") TraceContext traceContext) {
    log.debug("traceId={}", traceContext.traceId());
    return sensorService.findStatus(query.sensorId());
}
~~~

This is application-defined metadata. The MIME type name must be agreed upon between client and server; if metadata carries authentication details, the server must still authenticate and authorize based on verified credentials. Never treat a client-supplied userId, tenantId, or trace value as proof of identity.

## 3. RSocketMessageHandler: Mapping Messages to Handler Methods

RSocketMessageHandler is the Spring Messaging component that handles RSocket messages using the annotation model. It locates the matching method based on route and annotations such as `@MessageMapping`, then uses RSocketStrategies to decode payloads and metadata and encode results.

### Declaring the Bean and Attaching RSocketStrategies

~~~java
@Configuration
class RSocketHandlerConfiguration {

    @Bean
    RSocketMessageHandler rSocketMessageHandler(
            RSocketStrategies strategies) {
        RSocketMessageHandler handler = new RSocketMessageHandler();
        handler.setRSocketStrategies(strategies);
        return handler;
    }
}
~~~

When creating the handler manually, attach the right RSocketStrategies so the server's codecs and metadata extractors match your defined configuration. Otherwise, the client may encode DTOs successfully while the handler lacks the corresponding decoder.

In Spring Boot, auto-configuration normally provides a default RSocketMessageHandler when an RSocket server is present. When you declare a custom bean, conditional auto-configuration backs off in favor of the application-provided bean. Make sure the custom bean remains fully configured and is used by the server bootstrap.

### Writing Handlers with @MessageMapping

Example controller handling request-response and request-stream:

~~~java
@Controller
class SensorRSocketController {

    private final SensorService sensorService;

    SensorRSocketController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensor.status")
    Mono<DeviceStatus> status(@Payload SensorQuery query) {
        return sensorService.findStatus(query.sensorId());
    }

    @MessageMapping("sensor.readings")
    Flux<Reading> readings(@Payload SensorQuery query) {
        return sensorService.readings(query.sensorId());
    }
}
~~~

`@MessageMapping` declares the route that clients call via `RSocketRequester.route(...)`. The `@Payload` parameter receives data decoded into the DTO. A `Mono` or `Flux` return type represents a single response or a multi-item response stream.

If a route needs metadata, it can also accept the extracted header:

~~~java
@MessageMapping("sensor.status")
Mono<DeviceStatus> status(
        @Payload SensorQuery query,
        @Header("trace") TraceContext trace) {
    return sensorService.findStatus(query.sensorId())
        .doOnSuccess(result ->
            log.debug("Handled trace {}", trace.traceId()));
}
~~~

In practice, handle `Mono.empty()`, business errors, timeouts, and access permissions according to the route contract. Avoid writing sensitive metadata to logs.

### RSocketMessageHandler Is Not a Transport Server

The handler only processes messages after the RSocket runtime receives them. It does not open a TCP port or WebSocket endpoint on its own. With Spring Boot, the server bootstrap can use the handler alongside `spring.rsocket.server.*` properties. When using Spring Framework without Boot, the application must create `RSocketServer`, provide `handler.responder()` as the `SocketAcceptor`, and bind a `ServerTransport`.

Do not create an additional standalone server if Boot already manages a server on the same port. Keep transport binding ownership in one place to avoid port and lifecycle conflicts.

## 4. RSocketRequester.Builder: Configuring Client Requesters

`RSocketRequester.Builder` is the builder used to create `RSocketRequester` instances. The builder can configure:

- `RSocketStrategies` used for encoding/decoding.
- Data MIME type and metadata MIME type.
- SETUP route, setup data, or setup metadata if needed by the application.
- TCP, WebSocket, or another `ClientTransport`.
- Connection and interaction handling options.

### Creating a Builder Bean Sharing Strategies

~~~java
@Configuration
class RSocketClientConfiguration {

    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    RSocketRequester.Builder rSocketRequesterBuilder(
            RSocketStrategies strategies) {
        return RSocketRequester.builder()
            .rsocketStrategies(strategies)
            .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
            .metadataMimeType(
                MimeType.valueOf(
                    "message/x.rsocket.composite-metadata.v0"
                )
            );
    }
}
~~~

The builder holds mutable configuration state. Prototype scope provides a fresh builder on each injection, preventing one component's route, MIME type, or option changes from affecting other components. If Spring Boot already provides a suitable builder, declare a custom bean only when you genuinely need to alter defaults; do not define two beans of the same type without clear resolution rules.

`metadataMimeType` in the example selects composite metadata so requests can carry multiple metadata entries, such as routing and tracing. If the application only uses simple metadata, choose a format matching the contract and peer capabilities.

### Connecting over TCP

A client can establish a connection to an RSocket server over TCP:

~~~java
RSocketRequester requester = builder
    .connectTcp("localhost", 7000)
    .block();
~~~

`connectTcp` returns `Mono<RSocketRequester>`. The example uses `block()` at an initialization boundary to illustrate obtaining a connected requester. Do not call `block()` on an event loop or inside a reactive controller. In reactive applications, retain the connection publisher and compose requests once the connection is established.

### Connecting over WebSocket

With WebSocket, the client specifies the endpoint URI:

~~~java
Mono<RSocketRequester> requesterMono = builder
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"));
~~~

The URI and mapping path must match the server configuration. When using TLS, use `wss://` and configure certificates, proxies, or load balancers appropriately. WebSocket is a transport; RSocket interaction models remain intact.

### Sending Requests via Requester

Once connected, the client can invoke a route and send a DTO:

~~~java
Mono<DeviceStatus> status = requester
    .route("sensor.status")
    .data(new SensorQuery("sensor-01"))
    .retrieveMono(DeviceStatus.class);
~~~

Request-stream uses `retrieveFlux`:

~~~java
Flux<Reading> readings = requester
    .route("sensor.readings")
    .data(new SensorQuery("sensor-01"))
    .retrieveFlux(Reading.class);
~~~

To include trace metadata:

~~~java
TraceContext trace = new TraceContext(
    "trace-7f21",
    "dashboard"
);

Mono<DeviceStatus> status = requester
    .route("sensor.status")
    .metadata(trace, RSocketMetadataConfiguration.TRACE_MIME)
    .data(new SensorQuery("sensor-01"))
    .retrieveMono(DeviceStatus.class);
~~~

The metadata MIME type must be registered in the server's metadata extractor. Client and server must agree on the header name, data type, and MIME type.

### Managing Requester Lifecycle

A requester typically represents a connection reused across many requests. Avoid creating a new connection for every message when the application requires a long-lived, reusable session. Create the requester in a connection management layer, monitor connection status, and close the RSocket on application shutdown or when the requester is no longer needed.

If a connection is created with `connectTcp` or `connectWebSocket`, the connection publisher can be subscribed to multiple times. To share a single connection across many requests, retain an established requester or share the connection result under a controlled lifecycle; avoid accidentally opening multiple connections because the same `Mono` is subscribed repeatedly.

## 5. Combining Configuration with Spring Boot Auto-Configuration

Spring Boot can auto-configure the RSocket server and foundational beans when appropriate dependencies are present. Custom configuration should target only the parts the application needs to change.

### Configuring Server Transport via application.yml

Example TCP server:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

Example WebSocket server:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      port: 8080
~~~

Properties can vary depending on the Spring Boot release line in use; cross-check against your project's dependency management version. With TCP, the client connects to host and port. With WebSocket, the client uses a URI containing host, port, and mapping path.

When Boot manages the server, Boot creates the bootstrap and binds the configured transport. `RSocketMessageHandler` handles annotated routes. If the application declares a custom handler, configure its strategies and verify that the bean is picked up in the server context.

### Which Beans Should You Declare Yourself?

| Component | When to Declare Explicitly |
|---|---|
| RSocketStrategies | Need custom codecs, ObjectMapper, metadata extractors, or route matchers |
| RSocketMessageHandler | Need a custom handler and want to attach specific strategies |
| RSocketRequester.Builder | Need default MIME types, strategies, or setup metadata for clients |
| RSocketRequester | Need a shared client connection to a specific endpoint |

If auto-configuration already creates a default bean, declaring a bean of the same type can cause auto-configuration to back off or produce competing beans. Use `@ConditionalOnMissingBean` in shared library configurations; in applications, you usually only need to declare the custom bean and confirm the default bean backed off.

Do not manually create an `RSocketServer` and bind the same port if Boot already starts the server. If you need full manual control over transport lifecycle, disable or exclude the corresponding server auto-configuration so a single component owns binding.

## 6. Combined Configuration Example

A minimal configuration can place strategies, message handler, and requester builder in the same configuration class. In larger projects, separate server and client configuration for maintainability.

~~~java
@Configuration
class RSocketApplicationConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies(ObjectMapper objectMapper) {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder(objectMapper)))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder(objectMapper)))
            .build();
    }

    @Bean
    RSocketMessageHandler rSocketMessageHandler(
            RSocketStrategies strategies) {
        RSocketMessageHandler handler = new RSocketMessageHandler();
        handler.setRSocketStrategies(strategies);
        return handler;
    }

    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    RSocketRequester.Builder rSocketRequesterBuilder(
            RSocketStrategies strategies) {
        return RSocketRequester.builder()
            .rsocketStrategies(strategies)
            .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
            .metadataMimeType(
                MimeType.valueOf(
                    "message/x.rsocket.composite-metadata.v0"
                )
            );
    }
}
~~~

Server controller:

~~~java
@Controller
class DeviceController {

    private final DeviceService deviceService;

    DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("device.status")
    Mono<DeviceStatus> status(@Payload DeviceQuery query) {
        return deviceService.findStatus(query.deviceId());
    }

    @MessageMapping("device.events")
    Flux<DeviceEvent> events(@Payload DeviceQuery query) {
        return deviceService.events(query.deviceId());
    }
}
~~~

A client component can inject the prototype builder and connect at a lifecycle boundary:

~~~java
@Component
class DeviceRSocketClient {

    private final RSocketRequester requester;

    DeviceRSocketClient(RSocketRequester.Builder builder) {
        this.requester = builder
            .connectTcp("localhost", 7000)
            .block();
    }

    Mono<DeviceStatus> status(String deviceId) {
        return requester
            .route("device.status")
            .data(new DeviceQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
    }

    Flux<DeviceEvent> events(String deviceId) {
        return requester
            .route("device.events")
            .data(new DeviceQuery(deviceId))
            .retrieveFlux(DeviceEvent.class);
    }
}
~~~

The client snippet creates the connection once in the constructor to demonstrate requester reuse. In production applications, handle connection startup errors, timeouts, reconnects, and connection closure on context shutdown. To avoid blocking startup threads, manage `Mono<RSocketRequester>` with a reactive lifecycle and share the connection result deliberately.

The example assumes DTOs, services, `ObjectMapper`, and RSocket dependencies are already configured. `RSocketMessageHandler` imports reside in Spring Messaging's annotation support package; use the exact package matching your Spring Framework version.

Core Spring imports commonly used in the combined configuration:

~~~java
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Scope;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.messaging.rsocket.annotation.support.RSocketMessageHandler;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Controller;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
~~~

Imports for DTOs, services, loggers, and `ObjectMapper` depend on your application's packages. The configuration snippets in previous sections illustrate each part individually; when assembling them into a project, maintain one `RSocketStrategies` bean, one server handler, and one builder bean with the appropriate scope.

## 7. Testing the Configuration

Do not verify only that the Spring context starts. Configuration must be tested at the codec, route, metadata, and transport levels.

| Item | What to Verify |
|---|---|
| Bean wiring | Context contains an appropriate `RSocketStrategies`, handler, and requester builder |
| Codec | DTOs encode/decode accurately with the chosen data MIME type |
| Metadata | Metadata entries are extracted into headers with expected names and types |
| Routing | `@MessageMapping` receives the expected route from the requester |
| Interaction | Request-response and request-stream return the expected data shapes |
| Transport | Client connects over TCP or WebSocket as configured |
| Lifecycle | Requester is reused and closed on application shutdown |
| Error | Decode failures, unknown routes, and dropped connections are handled cleanly |

An integration test should start the Spring Boot context with a test transport, connect using `RSocketRequester`, and invoke at least one route. Metadata tests should send an entry with a custom MIME type and verify the handler receives the expected `@Header`. Codec tests should use DTOs with time fields or enums to catch Jackson configuration discrepancies.

When testing streams, verify that cancellation propagates to the server publisher and upstream resources are released. For transport errors, verify that clients receive appropriate errors and do not retain broken connections indefinitely.

## 8. Common Configuration Mistakes

| Error | Symptom | Fix |
|---|---|---|
| Client and server use different data MIME types | Decode failure or unreadable payload | Align MIME types and codecs |
| Encoder registered without decoder | Request sends, but response cannot be read | Register both directions as needed |
| Handler uses different strategies than client | Inconsistent DTO or metadata decoding | Share the same codec configuration and contract |
| Forgot to attach strategies to custom handler | Route cannot decode DTO with expected codec | Call `setRSocketStrategies` |
| Metadata MIME type is not composite when sending multiple entries | Routing/custom metadata not decoded as expected | Select composite metadata and register extractors |
| Extractor missing custom MIME type registration | Handler does not receive expected header | Call `metadataToExtract` with the exact MIME type and data type |
| Using a mutable singleton builder | One client's settings affect another client | Use prototype scope or separate builder instances |
| Creating a new requester per message | Increases connection count and SETUP overhead | Reuse requester according to lifecycle |
| Calling `block()` on an event loop | Stalls reactive processing | Compose publishers or block only at imperative startup boundaries |
| Manually binding server when Boot already binds | Port already in use error | Let only one component manage server lifecycle |
| Using `ws://` when endpoint requires TLS | Handshake or connection fails | Use `wss://` and configure TLS/proxy |
| Blindly trusting client-sent metadata | Wrong tenant or spoofed identity | Authenticate, authorize, and validate metadata |

## Conclusion

`RSocketStrategies`, `RSocketMessageHandler`, and `RSocketRequester.Builder` handle three distinct parts that must stay aligned in configuration. Strategies determine how payloads and metadata are encoded, decoded, and extracted; the message handler maps messages to handler methods; the requester builder creates clients with the right MIME types, metadata, and transport.

In Spring Boot, leverage auto-configuration for the server and replace beans only when clearly needed. When customizing, share codec strategies between handler and requester, align data/metadata MIME types, scope stateful builders properly, and reuse requesters according to lifecycle. Finally, test DTOs, metadata, routes, transports, and cancellation so the configuration operates reliably in realtime communication.
