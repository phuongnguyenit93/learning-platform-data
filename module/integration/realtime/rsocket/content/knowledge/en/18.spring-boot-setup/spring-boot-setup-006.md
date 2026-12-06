# Configuring RSocket over WebSocket on a WebFlux Server with Reactor Netty

Spring Boot can host RSocket inside the same WebFlux server that serves HTTP using the WebSocket transport. When properly configured, the application needs only one WebFlux server, one HTTP port, and one path dedicated to RSocket. Reactor Netty accepts the WebSocket connection, and RSocket then handles reactive interactions over the upgraded connection.

The key distinction is between RSocket WebSocket **attached to a WebFlux server** and a **standalone RSocket server**. In embedded/integrated mode, the RSocket endpoint shares the HTTP port and is identified by a mapping path. In standalone mode, Spring Boot starts a separate RSocket server on its own configured port. Picking the wrong mode can cause clients to connect to the wrong port or make the application open an unexpected extra listener.

This lesson guides you through configuring Spring Boot WebFlux with Reactor Netty, declaring an RSocket WebSocket endpoint, writing handlers with Spring Messaging, connecting with `RSocketRequester`, and operating the endpoint across TLS, reverse proxies, and integration tests.

## Learning Objectives

After this lesson, you will be able to:

- Explain how RSocket WebSocket is integrated into a WebFlux server.
- Choose the appropriate WebFlux and RSocket dependencies for Spring Boot.
- Configure the transport as `websocket` and set a mapping path.
- Distinguish the WebFlux port from a standalone RSocket server port.
- Write RSocket handlers using `@MessageMapping`.
- Connect to the endpoint using `RSocketRequester.Builder.webSocket`.
- Understand the roles of Reactor Netty, `RSocketMessageHandler`, and `RSocketStrategies`.
- Configure TLS, reverse proxies, security, and test the connection.

## 1. RSocket WebSocket Architecture on WebFlux

WebSocket provides a long-lived bidirectional connection via HTTP Upgrade. RSocket uses this byte stream connection to transport frames and implement request-response, fire-and-forget, request-stream, and request-channel.

When integrated into a WebFlux server, the processing flow looks like this:

~~~mermaid
flowchart TD
    C["RSocket client"] --> W["HTTP WebSocket handshake"]
    W --> N["Reactor Netty WebFlux server"]
    N --> P["Mapping path /rsocket"]
    P --> R["RSocket protocol"]
    R --> H["RSocketMessageHandler"]
    H --> M["Spring @MessageMapping"]
    M --> S["Reactive service"]
~~~

Different components handle distinct responsibilities:

- **Spring WebFlux** provides the reactive web application and web server integration.
- **Reactor Netty** is the web server supporting attaching RSocket WebSocket onto the same listener.
- **Mapping path** specifies the URL accepting WebSocket handshakes for RSocket.
- **RSocket protocol** handles frames, interaction models, multiplexing, and flow control.
- **RSocketMessageHandler** converts RSocket requests into messages for Spring dispatching.
- **@MessageMapping** maps route metadata to application handler methods.

RSocket does not turn into REST just because it travels over WebSocket. After the HTTP Upgrade step, both peers exchange RSocket frames over the WebSocket connection.

### 1.1. Conditions for Attaching RSocket to a WebFlux Server

Spring Boot only integrates RSocket into the web server when the application is reactive and the RSocket server properties are configured for WebSocket with a mapping path. Direct attachment to the web server is currently only supported with Reactor Netty.

This means:

1. The application must run WebFlux.
2. The web server must be Reactor Netty.
3. The RSocket server transport must be `websocket`.
4. A mapping path must be declared.
5. The HTTP port is controlled by WebFlux server configuration.

If the application runs on Tomcat or Jetty, you cannot assume RSocket WebSocket will automatically attach to the WebFlux listener in this way. Use Reactor Netty for the integrated model, or choose a standalone RSocket server if required by your architecture.

## 2. Preparing Dependencies

With Gradle and Spring Boot dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-rsocket")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

The two starters have distinct responsibilities:

| Dependency | Role |
|---|---|
| `spring-boot-starter-webflux` | WebFlux application, HTTP stack, and default Reactor Netty |
| `spring-boot-starter-rsocket` | Spring Messaging RSocket, protocol integration, and default codecs |
| `spring-boot-starter-test` | Spring Boot testing infrastructure and JUnit |

Spring Boot manages compatible versions for these dependencies. Use the same Spring Boot release train instead of manually pinning incompatible versions of Reactor Netty, Spring Messaging, and RSocket.

There is no need to manually construct `RSocketServer` for the integrated WebFlux model. Spring Boot auto-configures the server and Spring Messaging handler when the appropriate dependencies and properties are present.

## 3. Configuring the Endpoint in application.yaml

Example application using HTTP port 8080 and reserving `/rsocket` for RSocket:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: realtime-gateway
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
~~~

The two key properties are:

- **spring.rsocket.server.transport=websocket** selects WebSocket as the RSocket server transport.
- **spring.rsocket.server.mapping-path=/rsocket** specifies the WebSocket handshake path on the web server.

In this configuration, HTTP and RSocket WebSocket share port 8080:

| Endpoint | Example URL | Purpose |
|---|---|---|
| HTTP | `http://localhost:8080` | REST, health endpoints, or web pages if present |
| RSocket WebSocket | `ws://localhost:8080/rsocket` | RSocket over WebSocket |

The `ws://` URL in the table represents the WebSocket endpoint on the wire. With Spring's `RSocketRequester.Builder.webSocket`, pass the corresponding `http://` URI; when using TLS, pass `https://` and Spring performs a secure WebSocket handshake.

Do not declare a separate RSocket port for this integrated mode. The `server.port` property is the port of the WebFlux web server.

### 3.1. Configuring via application.properties

If the project uses properties instead of YAML:

~~~properties
server.port=8080
spring.application.name=realtime-gateway
spring.rsocket.server.transport=websocket
spring.rsocket.server.mapping-path=/rsocket
~~~

Both configuration formats carry the same meaning. Standardize on one format across the project to avoid duplicate declarations across profiles.

### 3.2. Do Not Confuse with a Standalone RSocket Server

Spring Boot also supports a standalone embedded RSocket server. For example:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      port: 9898
~~~

In this mode, the RSocket server opens a separate listener on port 9898. It is not an endpoint attached to the WebFlux server at mapping path `/rsocket`.

| Criterion | WebFlux Integration | Standalone Server |
|---|---|---|
| Primary configuration | `transport` and `mapping-path` | `port` and `transport` |
| Listener | Uses existing web server | Opens a separate listener |
| Port | WebFlux `server.port` | `spring.rsocket.server.port` |
| Example URL | `ws://host:8080/rsocket` | `ws://host:9898` |
| Web server requirement | WebFlux + Reactor Netty | Does not require attaching to WebFlux listener |

If the goal is to share the HTTP port and WebSocket endpoint, configure `mapping-path` and omit a standalone RSocket server `port`.

## 4. Creating Handlers with @MessageMapping

Spring Boot auto-configures Spring Messaging RSocket infrastructure and creates `RSocketMessageHandler` to process requests. The application declares controllers just like standard Spring handlers:

~~~java
package com.example.realtime;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(DeviceQuery query) {
        return deviceService.findStatus(query.deviceId());
    }

    @MessageMapping("devices.events")
    public Flux<DeviceEvent> events(DeviceQuery query) {
        return deviceService.watchEvents(query.deviceId());
    }
}
~~~

Spring uses routing metadata to select the method with the matching route. Reactive return types express the interaction:

| Return Type | Common Use |
|---|---|
| Single input payload, `Mono<T>` or `T` output | Request-response |
| Single input payload, `Flux<T>` output | Request-stream |
| Single input payload, `Mono<Void>` or `void` output | Fire-and-forget |
| `Flux<T>` input payload, 0, 1, or many output elements | Request-channel |

Spring infers the interaction model from the cardinality of the input payload and the output result. Handler methods do not need to read WebSocket frames directly or parse the RSocket protocol. Spring Messaging handles payload conversion and route dispatch.

### 4.1. Routes Are Not HTTP URLs

A route such as `devices.status` is metadata on an RSocket request. The mapping path `/rsocket` is the URL used for the WebSocket handshake. These two values belong to different layers:

~~~text
WebSocket URL: ws://localhost:8080/rsocket
    -> opens RSocket connection
    -> sends RSocket request with route metadata
    -> route: devices.status
    -> DeviceController.status(...)
~~~

Do not create a separate HTTP controller endpoint for each RSocket route unless the application specifically needs an independent HTTP API.

### 4.2. Passing DTOs and Codecs

Client and server must agree on the data format. Spring Boot auto-configures `RSocketStrategies` and default codecs, typically preferring CBOR with Jackson and then JSON with Jackson if the corresponding dependencies are on the classpath. The RSocket starter supplies the required codec dependencies per Spring Boot's configuration.

Example DTOs:

~~~java
public record DeviceQuery(String deviceId) {
}

public record DeviceStatus(
        String deviceId,
        String state,
        Instant updatedAt) {
}
~~~

If the application uses custom data types, register appropriate encoders/decoders in `RSocketStrategies`. Client and server must use compatible codecs; a successful WebSocket handshake does not guarantee that payloads will decode properly.

## 5. Creating a Client with RSocketRequester

Spring Framework provides `RSocketRequester` with a fluent API for sending and receiving objects. For WebSocket, use the `webSocket` method with the full URL including the mapping path:

~~~java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketRequester;

@Configuration
public class RSocketClientConfiguration {

    @Bean
    RSocketRequester deviceRequester(
            RSocketRequester.Builder builder) {

        URI endpoint =
                URI.create("http://localhost:8080/rsocket");

        return builder.webSocket(endpoint);
    }
}
~~~

With TLS, the input URI for the Spring requester uses the `https` scheme:

~~~java
URI endpoint =
        URI.create("https://api.example.com/rsocket");
~~~

Spring's `webSocket` method accepts an HTTP/HTTPS URI and establishes the corresponding WebSocket handshake. In browsers or low-level WebSocket tools, the wire endpoint corresponds to `ws://` or `wss://`.

Spring Boot provides `RSocketRequester.Builder` in prototype scope because the builder is stateful. Each distinct requester configuration should receive its own builder rather than reusing a mutated builder across multiple endpoints or setups.

Creating a requester does not necessarily open the connection immediately. The connection is established when the application executes a request and is reused over the requester's lifecycle.

### 5.1. Sending Request-Response

~~~java
public Mono<DeviceStatus> getStatus(
        RSocketRequester requester,
        String deviceId) {

    return requester
            .route("devices.status")
            .data(new DeviceQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
}
~~~

### 5.2. Receiving Request-Stream

~~~java
public Flux<DeviceEvent> watchEvents(
        RSocketRequester requester,
        String deviceId) {

    return requester
            .route("devices.events")
            .data(new DeviceQuery(deviceId))
            .retrieveFlux(DeviceEvent.class);
}
~~~

The client can cancel the subscription when the user leaves the screen or no longer needs updates. Cancellation propagates across the RSocket stream so the server can stop the upstream data source.

## 6. Connection Management and Setup

The WebSocket handshake only creates the transport connection. During RSocket session initialization, the requester also sends a `SETUP` frame containing settings such as MIME types, setup data, and setup metadata.

Spring `RSocketRequester.Builder` supports configuring:

- data MIME type.
- metadata MIME type.
- setup data.
- setup route.
- setup metadata.
- a client-side responder if the server needs to send requests back.

Setup metadata can carry connection-level authentication information. However, the server must verify credentials and build an authenticated `Principal`. Never treat a client-supplied user ID or tenant ID as proof of authorization.

Spring Messaging supports `@ConnectMapping` to handle connection establishment events and setup content. It can be used to record sessions, validate initialization payloads, or attach connection context. Business operations still require appropriate authorization on each route.

### 6.1. Requester Lifecycle

A requester is typically managed as a dependency with an explicit lifecycle:

- Create the requester per endpoint and connection configuration.
- Use the requester for requests while the application is running.
- Handle transport errors, timeouts, and reconnects according to policy.
- Close or dispose the connection when the component or application shuts down.

Do not create a new requester per message when the goal is to reuse a long-lived connection. Conversely, do not share a requester across tenants if setup metadata or connection identity differs.

## 7. Security and TLS Configuration

When an endpoint is exposed over the network, protect both the WebSocket transport and RSocket requests:

1. Use HTTPS/WSS with valid TLS certificates.
2. Authenticate the requester during setup or through the chosen security mechanism.
3. Enforce authorization on every route and operation.
4. Limit payload and metadata sizes.
5. Never write bearer tokens or secrets to logs.
6. Apply connection limits and appropriate admission control.

For a public endpoint:

~~~text
https://api.example.com/       -> WebFlux HTTP
wss://api.example.com/rsocket -> RSocket over secure WebSocket
~~~

TLS protects the transport link but does not replace authentication and authorization. If a reverse proxy terminates TLS, ensure the hop from proxy to backend is also secured according to infrastructure requirements.

## 8. Reverse Proxies and WebSocket Upgrade

In production, endpoints often sit behind Nginx, an ingress controller, or an API gateway. The proxy must support WebSocket Upgrade and keep the bidirectional connection open long enough for the RSocket session.

Points to check:

- Forward `Upgrade` and `Connection` HTTP headers properly.
- Preserve the `/rsocket` mapping path or rewrite it consistently.
- Configure idle timeouts longer than expected silent periods, or enable keepalive.
- Support long-lived connections and disable standard HTTP response buffering for WebSocket streams.
- Route reconnects to an appropriate backend if the application holds connection-bound state.
- Permit bidirectional traffic and binary frames.

If the proxy returns 404, check the mapping path. If it returns 400 or 426 during the handshake, check Upgrade headers and WebSocket support. If connections open but drop frequently while idle, check timeouts and keepalive between client, proxy, and server.

## 9. Reactor Netty and Web Server Configuration

When RSocket WebSocket is attached to WebFlux, Reactor Netty handles the HTTP/WebSocket listener. Web server properties such as `server.port`, SSL, and compression remain governed by Spring Boot's web server configuration.

Do not manually create a second Reactor Netty `HttpServer` listener on the same port. Spring Boot already integrates the RSocket endpoint into the web server at the mapping path.

If the project customizes the web server, verify that it still uses Reactor Netty. Switching to a servlet container or another WebFlux server can prevent attaching RSocket to the listener in this manner.

### 9.1. Checking the Web Application Type

Spring Boot must run the application in reactive mode. The WebFlux starter normally selects WebFlux when no servlet configuration or dependency alters auto-configuration selection.

If the application simultaneously pulls in Spring MVC/servlet starters, inspect the dependency tree and the actual web application type. Do not assume the server runs on Reactor Netty merely because `@EnableWebFlux` or a WebFlux dependency is present.

## 10. Testing the RSocket WebSocket Endpoint

An integration test should verify both the transport URL and the route:

1. Start Spring Boot WebFlux on a test port.
2. Configure RSocket server transport as `websocket` with a mapping path.
3. Build an `RSocketRequester` client using the WebSocket URI with the exact path.
4. Send a request-response to a declared route.
5. Subscribe to a request-stream and verify received events.
6. Cancel the stream and verify upstream resource cleanup.
7. Try an incorrect path URL to verify the handshake does not reach the endpoint.
8. Verify codecs end to end with actual DTOs.

Client test example:

~~~java
@Autowired
RSocketRequester.Builder requesterBuilder;

@Test
void shouldCallRSocketRoute() {
    URI endpoint = URI.create("http://localhost:8080/rsocket");

// Inject the Spring Boot auto-configured prototype builder to get DTO codecs.
    RSocketRequester requester =
            requesterBuilder.webSocket(endpoint);

    StepVerifier.create(
            requester.route("devices.status")
                    .data(new DeviceQuery("sensor-17"))
                    .retrieveMono(DeviceStatus.class))
            .assertNext(status ->
                    assertThat(status.deviceId()).isEqualTo("sensor-17"))
            .verifyComplete();
}
~~~

In real Spring Boot tests, obtain the random port assigned to the running web server and build the URI with the mapping path. Do not hardcode 8080 if the test uses a random port. The example requires the corresponding test imports such as `@Autowired`, `@Test`, `StepVerifier`, and `assertThat`.

### 10.1. Is Testing via WebTestClient Enough?

`WebTestClient` is useful for testing HTTP endpoints and WebFlux controllers. However, an HTTP GET request to `/rsocket` does not prove RSocket works. You must create a real RSocket client, perform the WebSocket handshake, and send RSocket frames to a route.

You can combine `WebTestClient` for HTTP and `RSocketRequester` for RSocket within the same integration test.

## 11. Common Mistakes

### Configuring Transport While Forgetting the Mapping Path

RSocket is not attached to the WebFlux server without an appropriate mapping path. Declare both `websocket` transport and `mapping-path`.

### Configuring a Dedicated RSocket Port When Sharing the WebFlux Listener

`spring.rsocket.server.port` activates standalone server mode. To share the HTTP listener, configure `mapping-path` on WebFlux and use `server.port`.

### Using Tomcat or Jetty and Expecting WebFlux RSocket Integration

Attaching RSocket to the web server requires Reactor Netty. Check the actual web server implementation.

### Using a TCP Requester to Call a WebSocket Endpoint

The client must use the WebSocket transport and a URI with the matching mapping path. TCP and WebSocket are two different transports.

### Confusing Mapping Path with Route Metadata

The mapping path selects the WebSocket endpoint. Route metadata selects the `@MessageMapping` method once the RSocket session is established.

### Testing Only the HTTP Handshake

A successful handshake does not prove codecs, routes, or interactions work. Send a real RSocket request in integration tests.

### Proxy Closing Connections Too Early

RSocket typically holds WebSocket connections open for long periods. Check idle timeouts, keepalive, Upgrade headers, and long-lived connection support in the proxy.

### Creating a New Requester for Every Request

This increases handshake and connection overhead. Reuse requesters per endpoint and appropriate security context.

## 12. Deployment Checklist

Before releasing RSocket WebSocket on WebFlux, confirm:

1. Compatible `spring-boot-starter-webflux` and `spring-boot-starter-rsocket` are present.
2. The application runs reactive WebFlux.
3. The actual web server is Reactor Netty.
4. `spring.rsocket.server.transport` is set to `websocket`.
5. `spring.rsocket.server.mapping-path` is declared accurately.
6. `server.port` is the shared HTTP/WebFlux port.
7. A standalone RSocket server port is not accidentally configured if sharing the listener.
8. `RSocketMessageHandler` receives and dispatches `@MessageMapping` routes.
9. Clients use `RSocketRequester.Builder.webSocket` with a URI containing the exact path.
10. Data and metadata codecs are compatible between both peers.
11. TLS, authentication, and authorization are configured.
12. Reverse proxies support WebSocket Upgrade and long-lived connections.
13. Integration tests send real RSocket requests, not just HTTP checks.
14. Cancellation, timeouts, and graceful shutdown are tested.

## 13. Summary

Spring Boot can attach RSocket over WebSocket directly to the WebFlux server when the application runs reactively and uses Reactor Netty. The core configuration consists of `transport: websocket` and a `mapping-path`, such as `/rsocket`. WebFlux uses `server.port` for the HTTP listener; RSocket WebSocket shares that port at the mapping path.

Spring Boot auto-configures `RSocketMessageHandler` and `RSocketStrategies` to dispatch routes, encode, and decode payloads. The application declares handlers using `@MessageMapping`, and clients connect using `RSocketRequester.Builder.webSocket`. For production deployment, distinguish the integrated model from standalone servers, verify Reactor Netty, secure traffic with WSS, configure proxy Upgrades, and test with an actual RSocket client.

## References

- [Spring Boot Reference — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Framework Reference — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
