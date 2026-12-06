# Customizing with RSocketServerCustomizer and RSocketConnectorConfigurer

Spring Boot can automatically initialize the RSocket server and message-handling infrastructure when appropriate dependencies are present. The `spring.rsocket.server.*` properties determine which transport and endpoint the server listens on. When lower-level protocol behavior needs fine-tuning, use `RSocketServerCustomizer` for the server. On the client side, `RSocketConnectorConfigurer` lets you configure the `RSocketConnector` that Spring Boot uses to build `RSocketRequester`.

In the `INTEGRATION_REALTIME_RSOCKET` module, these two extension points help Java/Spring Boot applications implement bidirectional reactive communication over TCP or WebSocket. This lesson focuses on the boundary between endpoint configuration, RSocket server configuration, and client connector configuration, then brings them together into an operable and testable setup.

## 1. RSocket Initialization Architecture in Spring Boot

With `spring-boot-starter-rsocket` present, Spring Boot can auto-configure the core building blocks:

- RSocket server and transport based on `spring.rsocket.server.*` properties.
- `RSocketMessageHandler` to discover controllers annotated with `@MessageMapping`.
- `RSocketStrategies` with encoders/decoders for payloads.
- `RSocketRequester.Builder` for clients to open outbound connections.
- Customizer callbacks so applications can augment configuration without manually managing the full server or connector lifecycle.

```mermaid
flowchart TD
    A[Spring Boot Application] --> B[Auto-configuration]
    B --> C[Server factory + transport]
    B --> D[RSocketMessageHandler]
    B --> E[RSocketStrategies]
    B --> F[RSocketRequester.Builder]
    G[RSocketServerCustomizer] --> C
    H[RSocketStrategiesCustomizer] --> E
    I[RSocketConnectorConfigurer] --> F
    C --> J[TCP endpoint or WebSocket endpoint]
    J --> K[RSocket client]
```

`RSocketServerCustomizer` acts on the `io.rsocket.core.RSocketServer` instance before the server starts. `RSocketConnectorConfigurer` acts on the `io.rsocket.core.RSocketConnector` used to open client connections. `RSocketStrategiesCustomizer` is another extension point dedicated to configuring codecs and serialization.

## 2. Dependencies and API Versions

With Maven, the starting dependency is typically:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rsocket</artifactId>
</dependency>
```

To integrate an RSocket WebSocket endpoint into a reactive application's web server, add `spring-boot-starter-webflux` and use Reactor Netty. Spring Boot can also run a standalone RSocket server on a dedicated port without an HTTP endpoint.

The Java examples in this lesson use Spring Boot 3.x, Spring Framework 6.x, and RSocket Java 1.1.x APIs. Use Spring Boot dependency management/BOM to align Spring Framework, RSocket Core, and transport versions. Some packages or API signatures may differ in other major versions; do not mix snippets from Boot 2.x, 3.x, and 4.x in the same application.

## 3. Distinguishing the Configuration Layers

| Layer | Primary Configuration | Role |
| --- | --- | --- |
| Endpoint/transport | `spring.rsocket.server.transport`, `port`, `mapping-path`, `address`, SSL, and server factory config. | Determines where the server listens and whether it uses TCP or WebSocket. |
| RSocket server | `RSocketServerCustomizer`. | Tunes frames, fragmentation, first-frame timeout, interceptors, lease, or resume. |
| RSocket client | `RSocketConnectorConfigurer`. | Tunes keepalive, reconnect/resume, fragmentation, payload limits, and connector interceptors. |
| Serialization | `RSocketStrategiesCustomizer`. | Registers encoders, decoders, and metadata extractors for payloads. |

The two customizers covered in this topic do not replace endpoint properties. For example, changing the TCP port belongs to server factory/`spring.rsocket.server.port` configuration; adding a payload size limit belongs to RSocket server configuration via the customizer.

## 4. Configuring a Standalone TCP Endpoint

For TCP, Spring Boot launches a standalone RSocket server. Minimal configuration:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 9898
```

A client can connect to that host and port using `RSocketRequester.Builder.tcp(...)`:

```java
RSocketRequester requester = requesterBuilder
    .tcp("localhost", 9898);
```

TCP fits service-to-service or native clients where peers can open direct connections to the RSocket port. For production deployment, define the bind address, firewall rules, TLS/mTLS, and connection limit policies per environment.

If transport is omitted, the default may depend on the version and auto-configuration setup. To keep configuration readable and consistent across local, staging, and production, explicitly declare both `transport` and `port`.

## 5. Exposing RSocket over WebFlux WebSocket

If the application already runs WebFlux on Reactor Netty, RSocket can be attached to the existing web server using a WebSocket mapping path:

```yaml
spring:
  main:
    web-application-type: reactive
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

In this configuration, RSocket shares the application's HTTP/WebFlux listener. Clients connect using a WebSocket URI, such as `ws://localhost:8080/rsocket` if the web server listens on port 8080:

```java
RSocketRequester requester = requesterBuilder
    .websocket(URI.create("ws://localhost:8080/rsocket"));
```

Integrating RSocket into the web server requires a WebFlux application and Reactor Netty. `mapping-path` is the WebSocket path for RSocket, not a business `@MessageMapping` route.

### Standalone WebSocket Server

Spring Boot can also run a standalone RSocket WebSocket server on its own port instead of attaching to the WebFlux listener. In that case, configure the standalone server's transport and port, and have clients connect to the corresponding WebSocket URI. Clearly distinguish a standalone server's URI/port from a mapping path attached to the web server.

Example configuration for a standalone WebSocket listener:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      port: 9898
```

When attaching to the WebFlux listener, use `mapping-path` without declaring a separate RSocket port; when running a standalone listener, configure a dedicated port as shown above.

## 6. Declaring Request-Handling Routes

Spring Boot auto-configures `RSocketMessageHandler` to detect RSocket controllers. Example request-response endpoint:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class InventoryRSocketController {

    private final InventoryService inventoryService;

    InventoryRSocketController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @MessageMapping("inventory.lookup")
    Mono<InventoryView> lookup(InventoryQuery query) {
        return inventoryService.lookup(query.sku());
    }
}
```

Client calling the corresponding route:

```java
import reactor.core.publisher.Mono;

Mono<InventoryView> result = requester
    .route("inventory.lookup")
    .data(new InventoryQuery("SKU-42"))
    .retrieveMono(InventoryView.class);
```

`@MessageMapping` is a route at the message layer. It does not determine the transport, port, or WebSocket mapping path. These configuration layers work together while holding separate responsibilities.

## 7. Customizing the Server with RSocketServerCustomizer

`RSocketServerCustomizer` resides in package `org.springframework.boot.rsocket.server`. In Spring Boot 3.x, the callback receives an `io.rsocket.core.RSocketServer` instance:

```java
import java.time.Duration;

import org.springframework.boot.rsocket.server.RSocketServerCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RSocketServerConfiguration {

    @Bean
    RSocketServerCustomizer rSocketServerCustomizer() {
        return server -> server
            .fragment(64 * 1024)
            .maxInboundPayloadSize(16 * 1024 * 1024)
            .maxTimeToFirstFrame(Duration.ofSeconds(15));
    }
}
```

The example configures three behaviors:

- `fragment(...)` sets the size threshold above which large frames are split into fragments before transmission.
- `maxInboundPayloadSize(...)` limits payload size after reassembly. The value must align with the transport frame limit; in RSocket Java, this threshold must not be smaller than `Transport.maxFrameLength()`.
- `maxTimeToFirstFrame(...)` limits how long the server waits for the first frame—typically `SETUP`—after accepting a connection.

The values in the example are illustrative. Choose MTU, payload limits, and timeouts based on actual message sizes, memory, bandwidth, and SLAs. Fragmentation does not replace payload limits; the two settings govern different aspects.

### Other Server Configurations

RSocket Java's `RSocketServer` also supports configuring interceptors, lease, resume, and payload decoders. These features can be added inside the same customizer when required by the application. Enable lease or resume only when clients also support them and operational policies are established.

`RSocketServerCustomizer` is not the place to manually bind ports or start the server. The Spring Boot server factory manages transport and lifecycle; the customizer only tunes the server object before the factory starts it.

## 8. Customizing the Connector with RSocketConnectorConfigurer

`RSocketConnectorConfigurer` belongs to Spring Framework in package `org.springframework.messaging.rsocket`. It is a callback that configures `io.rsocket.core.RSocketConnector` and is automatically applied by Spring Boot to the auto-configured `RSocketRequester.Builder` when present as a bean.

Example configuring keepalive, fragmentation, payload limit, and reconnect:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketConnectorConfigurer;
import reactor.util.retry.Retry;

@Configuration
class RSocketClientConfiguration {

    @Bean
    RSocketConnectorConfigurer rSocketConnectorConfigurer() {
        return connector -> connector
            .keepAlive(Duration.ofSeconds(20), Duration.ofSeconds(90))
            .fragment(64 * 1024)
            .maxInboundPayloadSize(16 * 1024 * 1024)
            .reconnect(Retry.backoff(5, Duration.ofSeconds(1))
                .maxBackoff(Duration.ofSeconds(30)));
    }
}
```

Meaning:

- `keepAlive(interval, maxLifetime)` defines how often `KEEPALIVE` frames are sent and the maximum time to wait for a peer keepalive before considering the connection lost.
- `fragment(...)` configures the outbound fragment size.
- `maxInboundPayloadSize(...)` limits inbound payload size after reassembly.
- `reconnect(Retry)` configures the strategy for re-establishing connections when transport drops.

`reconnect` and `resume` are distinct policies. Reconnect creates a new connection; resume attempts to recover the previous session and in-flight streams when both sides still retain sufficient state. If resume is needed, configure `.resume(...)` instead of `.reconnect(...)` and enable resume on the server; do not enable both modes simultaneously.

## 9. How Spring Boot Applies Connector Configurers

Spring Boot auto-configures a prototype `RSocketRequester.Builder` and applies `RSocketConnectorConfigurer` beans when constructing the builder. Because the builder is stateful, each component creating a requester should inject its own builder from the container.

Example service creating a TCP requester:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class InventoryClient {

    private final RSocketRequester requester;

    InventoryClient(RSocketRequester.Builder builder) {
        this.requester = builder.tcp("inventory.internal", 9898);
    }

    Mono<InventoryView> lookup(String sku) {
        return requester
            .route("inventory.lookup")
            .data(new InventoryQuery(sku))
            .retrieveMono(InventoryView.class);
    }
}
```

Because Spring Boot applies `RSocketConnectorConfigurer` to the auto-configured builder, the service does not invoke the customizer manually. If you construct a standalone `RSocketRequester.Builder` manually, apply the connector configuration explicitly via `builder.rsocketConnector(...)`.

When using `RSocketRequester.Builder.rsocketConnector(...)`, configure data MIME type, metadata MIME type, and frame decoder using the builder's own shortcut methods. Do not overwrite those fields directly on the connector, because the builder manages them to stay synchronized with codecs and `DataBufferFactory`.

## 10. Configuring TCP and WebSocket Clients

TCP client:

```java
RSocketRequester tcpRequester = builder
    .tcp("localhost", 9898);
```

WebSocket client:

```java
import java.net.URI;

RSocketRequester websocketRequester = builder
    .websocket(URI.create("ws://localhost:8080/rsocket"));
```

`tcp(host, port)` and `websocket(uri)` select the transport for the requester. `RSocketConnectorConfigurer` applies protocol-level customizations to the connector without changing the endpoint address. The address, port, and URI are still chosen where the requester is created.

If a client needs to connect to multiple servers or use different transports, do not take an already connected requester and try to switch its transport. Create separate requesters per endpoint and manage the lifecycle of each connection.

## 11. Customizing Codecs with RSocketStrategiesCustomizer

Neither customizer in this lesson configures how Java objects are encoded or decoded. That belongs to `RSocketStrategiesCustomizer` or an `RSocketStrategies` bean, depending on how the application is structured.

Spring Boot auto-configures common codecs such as JSON and CBOR when their dependencies are on the classpath. If you have custom DTOs or metadata MIME types, you can add encoders/decoders. Customizer ordering (`@Order`) affects the registration order of codecs.

Keep MIME types aligned between client and server. A connector with properly configured keepalive but incompatible codecs can still establish a connection and then fail while decoding payloads.

## 12. Securing TCP and WebSocket Endpoints

Transports and endpoints must be secured according to the deployment environment:

- For TCP, restrict the port to required network segments; configure TLS/mTLS when connections cross untrusted networks.
- For WebSocket, use `wss://` over TLS in production and configure reverse proxies to forward WebSocket upgrades and the mapping path properly.
- Authenticate principals during setup or via Spring Security RSocket; never treat client-sent routes or metadata as proof of access rights.
- Limit payload sizes, time to first frame, connection counts, and concurrency to mitigate resource exhaustion.
- Never log tokens, credentials, or sensitive payloads in interceptors.

`RSocketServerCustomizer` can configure certain server-level behaviors, while certificates, bind address, port, and transport are configured in server factory/SSL properties. Do not try to handle all TLS concerns inside a client-side connector customizer.

## 13. Observability and Server Lifecycle

Spring Boot manages starting and stopping the RSocket server in sync with the `ApplicationContext` lifecycle. The server factory creates the configured server without accepting clients until the context refreshes and the server starts. On application shutdown, lifecycle hooks handle stopping the listener.

You can observe the initialized server via `RSocketServerInitializedEvent` to inspect actual server details, which is useful when ports are dynamically allocated in tests. Avoid manually binding an extra server with `RSocketServer.bindNow(...)` when Boot already manages the endpoint; otherwise, the application may open two listeners with two independent lifecycles.

Useful metrics include active connections, setup successes/failures, transport errors, stream counts, processing latency, payloads rejected due to size limits, and reconnect counts. Avoid putting high-cardinality values like user IDs or tokens into metric labels.

## 14. Testing TCP/WebSocket Configuration and Customizers

Test layer by layer:

1. **Context test:** boot the Spring context and verify customizer beans are registered.
2. **Endpoint test:** for TCP, connect a requester to the server port; for WebSocket, connect to the exact URI or mapping path.
3. **Routing test:** invoke `@MessageMapping` routes and assert response types.
4. **Connector test:** verify keepalive, reconnect, or resume behavior matches policy; test error handling when the server stops.
5. **Server limit test:** send a payload exceeding limits to verify the server rejects it properly without corrupting other connections.
6. **Codec test:** send DTOs via JSON/CBOR and confirm compatible encoding/decoding across client and server.
7. **Lifecycle test:** close the application context and verify the listener stops accepting connections.

Example handler/service test using `StepVerifier`:

Assume `inventoryService` is a fixture pre-populated with test data.

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class InventoryServiceTest {
    @Test
    void returnsInventoryForKnownSku() {
        Mono<InventoryView> result = inventoryService.lookup("SKU-42");

        StepVerifier.create(result)
            .assertNext(view -> {
                assertEquals("SKU-42", view.sku());
                assertTrue(view.available() >= 0);
            })
            .verifyComplete();
    }
}
```

The test above verifies reactive service logic; it does not replace transport integration tests. To test real TCP/WebSocket behavior, launch the application or test server in a dedicated context and build a requester using the deployed transport.

## 15. Common Configuration Mistakes

**Confusing the server customizer with endpoint configuration.** `RSocketServerCustomizer` tunes the RSocket server; port, transport, and mapping path belong to `spring.rsocket.server.*` or the server factory.

**Confusing the packages of the two interfaces.** `RSocketServerCustomizer` belongs to Spring Boot (`org.springframework.boot.rsocket.server`); `RSocketConnectorConfigurer` belongs to Spring Framework (`org.springframework.messaging.rsocket`).

**Assuming the connector configurer opens a connection by itself.** It only configures the connector. Clients still must call `tcp(...)`, `websocket(...)`, or the matching transport method to create a requester.

**Configuring WebSocket mapping on a non-WebFlux application.** Integrating RSocket into the web server via `mapping-path` requires WebFlux and Reactor Netty. For a standalone server, configure its dedicated port and transport.

**Manually binding a server while Boot already auto-configures one.** This can create duplicate listeners and hard-to-manage lifecycles. Use customizers to tune the Boot-managed server.

**Setting a payload limit smaller than the transport frame limit.** `maxInboundPayloadSize` must be compatible with `Transport.maxFrameLength()` and the reassembled payload size.

**Enabling reconnect and resume at the same time.** These are distinct recovery modes; pick one policy matching your session requirements.

**Sharing a stateful requester builder across multiple endpoints.** Spring Boot's prototype builder should be injected separately; create dedicated requesters per endpoint and transport.

## 16. Key Takeaways

- Spring Boot auto-configures the RSocket server, `RSocketMessageHandler`, `RSocketStrategies`, and `RSocketRequester.Builder` when the appropriate starters are present.
- `spring.rsocket.server.*` configures the endpoint; `RSocketServerCustomizer` customizes the server; `RSocketConnectorConfigurer` customizes the client connector.
- In Boot 3.x, `RSocketServerCustomizer` receives `io.rsocket.core.RSocketServer`; `RSocketConnectorConfigurer` belongs to Spring Framework package `org.springframework.messaging.rsocket`.
- Standalone TCP typically uses `transport: tcp` and `port`; WebSocket integrated into WebFlux uses `transport: websocket` with `mapping-path`.
- WebSocket attached to the web server requires WebFlux and Reactor Netty; standalone TCP/WebSocket servers can listen on dedicated ports.
- `fragment`, `maxInboundPayloadSize`, `maxTimeToFirstFrame`, `keepAlive`, and `reconnect` tune protocol-level behavior and do not replace endpoint configuration.
- Boot automatically applies `RSocketConnectorConfigurer` beans to the auto-configured `RSocketRequester.Builder`.
- Use `RSocketStrategiesCustomizer` for encoders/decoders; do not confuse codecs with connector or server customizers.
- Test endpoints, routes, codecs, reconnect, payload limits, and shutdown lifecycle individually.

## References

- [Spring Boot Reference — RSocket server auto-configuration](https://docs.spring.io/spring-boot/docs/3.2.7/reference/htmlsingle/#messaging.rsocket.server-auto-configuration)
- [Spring Boot API — RSocketServerCustomizer](https://docs.spring.io/spring-boot/docs/3.2.11/api/org/springframework/boot/rsocket/server/RSocketServerCustomizer.html)
- [Spring Framework API — RSocketConnectorConfigurer](https://docs.spring.io/spring-framework/docs/6.0.x/javadoc-api/org/springframework/messaging/rsocket/RSocketConnectorConfigurer.html)
- [RSocket Java API — RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java API — RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
