# Configuring a Standalone TCP Server via spring.rsocket.server

## Lesson Objectives

Spring Boot can launch a standalone RSocket TCP server alongside your application. The server listens on a dedicated TCP port, receives RSocket requests, and routes them to Spring handlers. This deployment model fits when Java services require realtime or service-to-service communication without going through HTTP/WebSocket.

After this lesson, you will be able to:

- Distinguish Spring Boot's HTTP port from the RSocket server's TCP port.
- Add the dependencies required for Spring Boot to auto-configure an RSocket server.
- Configure the TCP transport and port using `spring.rsocket.server`.
- Write handlers with `@MessageMapping` to receive RSocket requests.
- Connect a client using `RSocketRequester` over TCP.
- Verify that the server has bound to the expected address and port.
- Deploy a TCP endpoint in container or internal network environments.

## What Is a Standalone TCP Server?

A Spring Boot application can simultaneously expose an HTTP endpoint and an RSocket endpoint. These two endpoints can use two different ports:

~~~mermaid
flowchart TB
    A[Spring Boot application]
    A --> H[HTTP server]
    A --> R[RSocket TCP server]
    H --> HP[HTTP port 8080]
    R --> RP[RSocket port 7000]
    C1[HTTP client] --> HP
    C2[RSocket client] --> RP
~~~

For example:

- The HTTP server listens on port 8080 to serve REST APIs, health endpoints, or admin pages.
- The RSocket server listens on port 7000 to receive request-response, fire-and-forget, request-stream, and request-channel interactions.

The term **standalone** means the RSocket TCP listener has its own transport and port. It is not a WebSocket endpoint upgraded from the HTTP server. An RSocket TCP client opens a direct TCP connection to the RSocket server's host and port.

The HTTP port is configured via `server.port`. The RSocket port is configured via `spring.rsocket.server.port`. Changing one property does not automatically change the other.

## Adding the RSocket Dependency to Spring Boot

With Maven, add the RSocket starter to the application:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rsocket</artifactId>
</dependency>
~~~

If the project uses the Spring Boot parent or dependency management, let the starter version be managed consistently with your project's Spring Boot version. Do not mix arbitrary versions of Spring Framework, RSocket, and Reactor.

The starter brings in the components needed for Spring Boot to auto-configure the RSocket server and integrate the message handler. The application still requires a suitable transport for TCP; server configuration and dependencies must be compatible with the Spring Boot version in use.

Manual Netty server creation is unnecessary in normal cases. Spring Boot can create the RSocket server from externalized configuration and the handlers declared in the application context.

## Configuring via application.yml

Minimal configuration to open an RSocket TCP server on port 7000:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

Two key properties:

| Property | Meaning |
|---|---|
| `spring.rsocket.server.transport` | Selects the RSocket server transport; set `tcp` to open a standalone TCP listener |
| `spring.rsocket.server.port` | The TCP port that the RSocket server binds and listens on |

For a standalone server, `port` is required. `transport` defaults to `tcp` in Spring Boot; declaring `transport` explicitly makes configuration clearer and avoids confusion with WebSocket.

You can also specify a bind address to restrict the network interface:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      address: 127.0.0.1
      port: 7000
~~~

When binding to `127.0.0.1`, only processes that can reach loopback within the same network namespace can connect. Inside containers, binding to loopback usually prevents clients in other containers or hosts from reaching the service. Choose the bind address based on network topology and environment security policies.

If the service needs to accept connections across container or host interfaces, configure a bind address suited to the deployment environment while restricting access with firewalls, security groups, or network policies.

### Configuring via application.properties

Equivalent configuration in properties format:

~~~properties
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
~~~

Use one primary configuration format per environment so the effective value remains easy to determine. Spring Boot can override properties according to its property source precedence, such as environment variables, command-line arguments, or profile-specific files.

## Distinguishing TCP from WebSocket

Spring Boot supports multiple RSocket transports. In this lesson, the goal is standalone TCP.

| Characteristic | TCP | WebSocket |
|---|---|---|
| Transport property | `tcp` | `websocket` |
| How clients connect | Direct TCP socket | WebSocket handshake over HTTP |
| Typical port | Dedicated TCP port for the service | Can share HTTP port or use a dedicated port |
| Suitable clients | Java services, native apps with TCP | Browsers and WebSocket-capable clients |
| Mapping path | Does not use an HTTP path | Mapping path can be configured |
| Proxy/infrastructure | Must permit TCP to the RSocket port | Must support HTTP Upgrade/WebSocket |

With TCP, do not configure `mapping-path` in place of RSocket routes. Routes are sent in metadata per the RSocket contract and mapped to handlers such as `@MessageMapping`.

In WebFlux applications, Spring Boot can attach RSocket WebSocket to the existing web server when `mapping-path` is configured with `transport: websocket` and no standalone RSocket port is specified. Because this lesson declares a `port` with `transport: tcp`, the server starts as a separate listener. That WebSocket integration mode requires Reactor Netty.

Plain HTTP URLs like `http://host:7000` cannot be used to call RSocket TCP. Clients must use the corresponding RSocket transport.

## Creating Request Handlers

Spring Messaging maps RSocket routes to methods using `@MessageMapping`. Example server providing the `inventory.lookup` route:

~~~java
package com.example.realtime;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record InventoryRequest(String sku) {}

record InventoryView(
    String sku,
    int available,
    String warehouse
) {}

@Controller
class InventoryController {

    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @MessageMapping("inventory.lookup")
    Mono<InventoryView> lookup(InventoryRequest request) {
        return inventoryService.find(request.sku());
    }
}
~~~

In this example:

- `inventory.lookup` is the logical route clients use to select the handler.
- `InventoryRequest` is the data payload deserialized into a Java object.
- `Mono<InventoryView>` represents a single asynchronous result.
- The Spring RSocket message handler manages method invocation and converts the result into a response.

An RSocket route is not an HTTP controller URL path. Do not annotate these RSocket handler methods with `@RestController` or `@GetMapping`.

If the service needs to stream data continuously, the handler can return a `Flux`:

~~~java
@MessageMapping("inventory.watch")
Flux<InventoryView> watch(InventoryWatchRequest request) {
    return inventoryService.watch(request.sku());
}
~~~

This is request-stream: the client sends one initial request and receives multiple responses. The interaction style depends on the handler's return type and how the client invokes the route.

## Creating the Spring Boot Application

A standard bootstrap class:

~~~java
package com.example.realtime;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RealtimeApplication {

    public static void main(String[] args) {
        SpringApplication.run(RealtimeApplication.class, args);
    }
}
~~~

No extra annotation is needed to enable a TCP listener when the RSocket starter and server properties are supported by Spring Boot auto-configuration. Ensure controllers are within component-scan packages and handler dependencies are registered as beans.

Example service:

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class InventoryService {

    Mono<InventoryView> find(String sku) {
        return Mono.just(
            new InventoryView(sku, 25, "HCM-01")
        );
    }
}
~~~

This is illustrative data. In real applications, services should call repositories or appropriate data sources and keep the pipeline reactive when I/O supports non-blocking execution.

## Connecting from a Client Using RSocketRequester

A Java client can use `RSocketRequester` to connect over TCP to the host and port where the server is listening:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class InventoryClient {

    private final RSocketRequester requester;

    InventoryClient(RSocketRequester.Builder requesterBuilder) {
        this.requester = requesterBuilder.tcp("localhost", 7000);
    }

    Mono<InventoryView> lookup(String sku) {
        return requester
            .route("inventory.lookup")
            .data(new InventoryRequest(sku))
            .retrieveMono(InventoryView.class);
    }
}
~~~

The client targets the `inventory.lookup` route, sends `InventoryRequest`, and receives a response decoded into `InventoryView`.

`RSocketRequester` maintains a connection/session across multiple interactions. In production applications, create and manage requesters according to an appropriate lifecycle, close connections on shutdown, and handle errors when the server is unavailable.

Do not create a new requester per request when the architecture calls for reusing a long-lived connection. Opening too many connections increases socket, handshake, buffer, and server-side resource overhead.

## Verifying That the Server Bound Successfully

When the application starts, check startup logs to confirm the RSocket server bound to the expected port. If the port is already occupied by another process, the server may fail to start or the application context may fail.

Verification steps:

1. Confirm the active Spring Boot profile uses the intended configuration file.
2. Confirm `spring.rsocket.server.transport` is `tcp`.
3. Confirm `spring.rsocket.server.port` matches the expected port.
4. Check whether the bind address allows clients to connect.
5. Check whether another process is holding the port.
6. Use an RSocket client to test invoking a declared route.

You can use OS commands to verify the listening socket, for example on Linux:

~~~bash
ss -lntp
~~~

On Windows:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 7000
~~~

These commands only confirm that a listener is bound to the port. They do not prove that RSocket SETUP succeeds or that business routes work. An actual RSocket client must connect and send a request for end-to-end verification.

## Configuring Ports by Environment

Avoid hardcoding different ports across multiple configuration files. Use placeholders to read the port from an environment variable:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: ${RSOCKET_PORT:7000}
~~~

In the runtime environment:

~~~bash
RSOCKET_PORT=7000
~~~

On Windows PowerShell:

~~~powershell
$env:RSOCKET_PORT = "7000"
~~~

The default value `7000` is used when the environment variable is unset. In staging and production environments, manage the port via deployment configuration or environment variables to prevent machine-to-machine discrepancies.

If the application also exposes an HTTP server:

~~~yaml
server:
  port: 8080

spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

Both listeners can run simultaneously in the same application. Open both ports in network configuration if external clients require access, and expose only necessary endpoints.

## Deploying in Docker and Kubernetes

When running inside containers, distinguish the port the process binds inside the container from the port published or exposed externally.

Docker example:

~~~bash
docker run -p 7000:7000 my-rsocket-service
~~~

This maps TCP port 7000 on the host to port 7000 inside the container. The application inside the container must bind to an interface capable of receiving traffic from the container network, not loopback alone.

In Kubernetes, the Service must declare the corresponding TCP port:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-rsocket
spec:
  selector:
    app: inventory-rsocket
  ports:
    - name: rsocket
      protocol: TCP
      port: 7000
      targetPort: 7000
~~~

RSocket clients in the cluster can connect via the Service DNS name, such as `inventory-rsocket:7000`. Ensure NetworkPolicies, firewalls, and service meshes (if present) permit TCP traffic. Not every HTTP ingress or API gateway automatically supports raw RSocket TCP.

## Securing the TCP Endpoint

A TCP listener open on the network can be reached by any client with network connectivity to it. Do not treat using a dedicated port as a security control.

Determine:

- Which clients are allowed to connect to the RSocket port.
- How peers or credentials are authenticated at the RSocket layer.
- Access permissions for each route and operation type.
- Whether TLS is required for TCP connections.
- Which sources firewalls, security groups, and network policies must permit.
- How credentials are rotated and expired credentials are handled.

When enabling TLS or configuring authentication, use the APIs and properties appropriate for your Spring Boot/RSocket version. Do not copy HTTP server SSL settings and assume they automatically apply to the RSocket TCP listener. The two listeners can have separate security configurations.

Do not log tokens, passwords, or sensitive payloads. Enforce permissions inside handlers or the service layer based on the authenticated identity; route names are not an authorization mechanism.

## Troubleshooting Startup and Connection Errors

Common scenarios:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Application fails to start | Port already in use or invalid transport configuration | Check bind logs, port, and profile properties |
| Client connection refused | Server not listening or wrong host/port | Check listener, container port mapping, and firewall |
| TCP connects but SETUP fails | Peer incompatibility or setup/security error | Check MIME types, versions, TLS, and protocol configuration |
| SETUP succeeds but route not found | Wrong route or handler missed by component scan | Check route metadata and `@MessageMapping` |
| Client timeout | Slow handler, overloaded server, or network issue | Check logs, latency, threads/event loop, and downstream services |
| Reachable only inside container | Wrong bind address or port not published | Check bind address and network mapping |

Separating errors by layer avoids guesswork. Connection refused happens before RSocket processes any routes; route errors appear only after the connection/session is established.

## TCP Integration Testing

An integration test should start the application with TCP configuration, build an `RSocketRequester` client targeting the server port, send a request, and verify the response.

Example test flow logic:

~~~java
Mono<InventoryView> result = requester
    .route("inventory.lookup")
    .data(new InventoryRequest("SKU-42"))
    .retrieveMono(InventoryView.class);

StepVerifier.create(result)
    .expectNextMatches(view ->
        view.sku().equals("SKU-42")
            && view.available() >= 0
    )
    .verifyComplete();
~~~

Tests should verify all three things:

- The TCP listener actually accepts connections.
- RSocket SETUP succeeds.
- The route dispatches to the handler and returns the expected payload.

In addition to happy paths, test wrong ports, stopped servers, unknown routes, invalid payloads, and timeouts. When using dynamic ports in tests, retrieve the actual assigned port from the application's test startup mechanism rather than assuming a fixed port is always free.

## Deployment Checklist

Before deploying an RSocket TCP server to a shared environment, check:

1. Is the RSocket starter declared and aligned with the Spring Boot version?
2. Is `spring.rsocket.server.transport` set to `tcp`?
3. Does `spring.rsocket.server.port` match the port clients will connect to?
4. Is the bind address appropriate for local, container, or cluster networking?
5. Are the HTTP port and RSocket port clearly separated?
6. Are `@MessageMapping` handlers within component scan and routes aligned with clients?
7. Have firewalls, Docker port mappings, or Kubernetes Services opened the right TCP port?
8. Are TLS, authentication, and authorization configured for the RSocket endpoint?
9. Is appropriate health/observability available to track connections and handler errors?
10. Do integration tests verify TCP, SETUP, and routes end-to-end?

With `spring.rsocket.server.transport=tcp` and `spring.rsocket.server.port`, Spring Boot can open a standalone RSocket TCP listener alongside the HTTP server. When port, bind address, handlers, network policies, and security are properly managed, Java services can deliver direct realtime RSocket communication to appropriate clients.

## References

- [Spring Boot Reference: RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot 3.5: Common Application Properties — RSocket](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Framework Reference: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
