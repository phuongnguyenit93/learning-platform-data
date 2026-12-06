# Configuring Address, Port, and WebSocket Path

For two applications to communicate using RSocket, they must agree on how to reach the endpoint at the transport layer. With TCP, the endpoint is typically identified by a host address and port. With WebSocket, the client must also send the HTTP handshake to the exact path mapped by the server. Misconfiguring any of these components can prevent the client from connecting, even when RSocket handlers and business routes are correct.

RSocket supports asynchronous, bidirectional, and reactive communication over TCP or WebSocket. The transport choice determines how the connection is created and the address the client uses; it does not change the semantics of interaction models such as request-response, fire-and-forget, request-stream, or request-channel.

## 1. Distinguishing Address, Port, and Path

A WebSocket endpoint typically has the form:

```text
ws://host:port/path
wss://host:port/path
```

Where:

| Component | Meaning | Example |
|---|---|---|
| Scheme | Selects plain WebSocket or WebSocket with TLS | `ws`, `wss` |
| Host | Hostname, IP address, or DNS name reachable by the client | `localhost`, `rsocket.example.com` |
| Port | Port of the service accepting connections | `8080`, `443` |
| Path | HTTP path used during the WebSocket handshake | `/rsocket` |

With TCP, the client address typically consists only of host and port, such as `localhost:7000`. TCP has no HTTP request path. Therefore, you cannot append `/rsocket` to a TCP address as if it were an HTTP URL.

Three components must be configured accurately on both sides:

- **Server bind address** specifies which network interface the process listens on.
- **Client target address** specifies which host the client connects to.
- **Port and mapping path** specify where connections are accepted; mapping path applies only to WebSocket.

## 2. Server Bind Address and Client Host

The bind address is the local address the server uses to listen. It is not necessarily the address the client enters.

| Bind Value | Meaning | Use Case |
|---|---|---|
| `127.0.0.1` or `localhost` | Accepts connections only from the machine's own loopback interface | Local development and testing on the same machine |
| `0.0.0.0` | Listens on all available IPv4 interfaces | Containers or servers needing to accept connections from the network |
| A specific IP address | Listens only on the interface with that address | Machines with multiple network cards needing interface restriction |

For example, if a server inside a container binds to `127.0.0.1`, another container generally cannot reach it via the container's network address. In deployment environments, the server typically binds to `0.0.0.0`, while clients connect using the DNS name or address provided by the infrastructure.

Do not use `0.0.0.0` as the client's target host. It is a bind address meaning "all interfaces," not a hostname for routing connections. The client must use a hostname, DNS name, or routable IP to reach the server, such as `rsocket-service` on the same container network or `rsocket.example.com` externally.

`localhost` always points to the environment where the client itself is running. If the client runs in a container, `localhost` is the client container; if it runs on a phone or another machine, it is that device. This is a common reason why a configuration works on a developer's machine but fails after deployment.

## 3. TCP Configuration: Address and Port

For a standalone RSocket server over TCP in Spring Boot, configure the transport, bind address, and port as follows:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      address: 0.0.0.0
      port: 7000
```

In this configuration:

- `transport: tcp` selects TCP as the RSocket server transport.
- `address: 0.0.0.0` allows the server to listen on IPv4 interfaces.
- `port: 7000` is the TCP port where the RSocket server accepts connections.

A Java client can connect using `RSocketRequester`:

```java
Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .tcp("localhost", 7000);
```

The `localhost` address in the example is only suitable when the client runs on the same machine as the server. When running on a different machine, replace it with a reachable hostname or IP, such as `rsocket.example.com`.

TCP fits Java applications that have permission to use sockets directly, such as internal backend services. Standard web browsers do not expose arbitrary TCP socket APIs to JavaScript applications, so browser applications typically use WebSocket.

## 4. WebSocket Configuration: HTTP Port and Mapping Path

RSocket over WebSocket is served through an HTTP server. The client starts with an HTTP WebSocket handshake to the host, port, and path; after the handshake succeeds, RSocket frames are transmitted inside WebSocket. Therefore, the port is usually the port of the embedded web server in Spring Boot, and `mapping-path` is the path the server dedicates to the RSocket WebSocket endpoint.

Spring Boot configuration example:

```yaml
server:
  address: 0.0.0.0
  port: 8080

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

Here:

- `server.address` and `server.port` configure the embedded web server receiving HTTP/WebSocket traffic.
- `spring.rsocket.server.transport: websocket` selects WebSocket as the RSocket transport.
- `spring.rsocket.server.mapping-path: /rsocket` registers the endpoint at path `/rsocket`.

The client connects to a URL matching the server configuration:

```java
URI endpoint = URI.create("ws://localhost:8080/rsocket");

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .websocket(endpoint);
```

In a TLS-enabled environment, the client uses a `wss://` URL, such as `wss://rsocket.example.com/rsocket`. TLS can be handled directly by the web server or terminated at a reverse proxy/load balancer; certificate and routing configurations must be consistent with the deployment architecture.

### Mapping Path Is Not an RSocket Route

These are two concepts at two different layers:

| Component | Layer | Example | Purpose |
|---|---|---|---|
| WebSocket mapping path | HTTP/WebSocket handshake | `/rsocket` | Selects the WebSocket endpoint carrying RSocket connections |
| RSocket route | RSocket request metadata | `orders.find` | Selects the handler processing an interaction after the connection is established |

For example, a client can connect to `/rsocket`, then send a request to route `orders.find`:

```java
requester.route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
```

The server maps this route to a handler, such as:

```java
@Controller
public class OrderController {

    @MessageMapping("orders.find")
    public Mono<OrderView> find(FindOrderRequest request) {
        return orderService.find(request.orderId());
    }
}
```

Changing the mapping path requires the client to change the WebSocket URL. Changing the route requires the client and handler to agree on the route metadata. These two settings do not substitute for one another.

## 5. TCP and WebSocket: Choosing the Right Endpoint

| Criterion | RSocket over TCP | RSocket over WebSocket |
|---|---|---|
| Client address | Host and port | URL containing scheme, host, port, and path |
| Example | `rsocket.example.com:7000` | `wss://rsocket.example.com/rsocket` |
| HTTP handshake | No | Yes |
| Mapping path | No | Yes |
| Browser applications | Cannot open arbitrary direct TCP connections | Suitable with the WebSocket API |
| Spring Boot server config | `spring.rsocket.server.port` and `address` | `server.port`, `server.address`, and `spring.rsocket.server.mapping-path` |

Choose TCP when two backend services can open direct sockets and want to use the TCP transport. Choose WebSocket when browser integration is needed, when traversing HTTP infrastructure, or when path-based endpoint routing at a reverse proxy is required. Both transports still use the same RSocket interaction models.

## 6. Routing Through a Reverse Proxy, Ingress, or Load Balancer

In real deployments, clients may not connect directly to the Spring Boot process. A reverse proxy or ingress accepts public connections and forwards them to internal services.

Example connection flow:

```mermaid
flowchart LR
    C[Web client or Java client] -->|wss://api.example.com/rsocket| P[Reverse proxy / ingress]
    P -->|WebSocket upgrade, forward path| S[Spring Boot:8080]
    S -->|RSocket frames| H[Message handlers]
```

When configuring a proxy, check the following points:

1. The proxy must support WebSocket upgrade and forward the upgraded connection for as long as streams remain active.
2. The public path must be forwarded accurately to the application's `mapping-path`. If the proxy strips a prefix or rewrites paths, ensure the final path matches the Spring Boot configuration.
3. The proxy must forward to the right internal host and port. Public port `443` may map to internal web server port `8080`.
4. Proxy timeouts must be long enough for realtime connections; if the proxy closes idle connections too early, adjust timeouts and keepalive settings accordingly.
5. When using `wss`, the TLS certificate must be valid for the hostname the client accesses. When TLS terminates at the proxy, the proxy forwards WebSocket traffic to the backend per the system's security policy.

For example, a client accesses `wss://api.example.com/realtime/rsocket`, while the application registers mapping path `/rsocket`. The proxy must strip the `/realtime` prefix before forwarding the request to the backend, or the application must be configured with the corresponding path. If the two sides do not align, the handshake typically returns HTTP 404.

In Docker or Kubernetes, distinguish the process port, container port, Service port, and public ingress port. The client must use the DNS address and port of the network layer it can reach; do not copy `localhost` or an internal container port into client configurations outside the cluster.

## 7. Managing Configuration by Environment

Do not hardcode development server addresses in source code. Host, port, and WebSocket URL can be placed in environment-specific configuration or environment variables.

Example client configuration:

```yaml
app:
  rsocket:
    transport: websocket
    endpoint: ${RSOCKET_ENDPOINT:ws://localhost:8080/rsocket}
```

Java reads the configured URL and creates the requester:

```java
@Value("${app.rsocket.endpoint}")
private URI rsocketEndpoint;

public Mono<RSocketRequester> connect() {
    return RSocketRequester.builder().websocket(rsocketEndpoint);
}
```

With TCP, configure host and port separately to avoid confusing a WebSocket URL with a socket address:

```yaml
app:
  rsocket:
    host: ${RSOCKET_HOST:localhost}
    port: ${RSOCKET_PORT:7000}
```

Default values should only serve local development. Testing and production environments should use the DNS, port, scheme, and path provided by the infrastructure. Do not put credentials or TLS secrets directly into committed configuration files.

## 8. Verifying Connections and Diagnosing Errors

When a connection fails, inspect layers in order:

| Symptom | Common Cause | How to Check |
|---|---|---|
| Connection refused | No process listening at host/port, wrong bind address, or missing port mapping | Check server logs, bind address, port, and firewall |
| Timeout | Wrong DNS, network route, firewall, or proxy not forwarding | Check DNS resolution, network path, and ingress rules |
| HTTP 404 with WebSocket | Path does not match `mapping-path` or proxy rewrite is wrong | Compare client URL, mapping path, and proxy config |
| HTTP 400/426 during handshake | Proxy or server does not handle WebSocket upgrade properly | Check WebSocket support and forwarded upgrade headers |
| HTTP 403 | Authentication, authorization, or Origin check rejected request | Check security filters, tokens, and allowed origins |
| Certificate error with `wss` | Hostname mismatch, expired certificate, or invalid trust chain | Check hostname, expiration, and certificate chain |
| Handshake succeeds but RSocket fails | Peers disagree on protocol, setup metadata, or frame handling | Check RSocket SETUP logs, MIME types, and client/server config |

With WebSocket, HTTP status `101 Switching Protocols` indicates that the handshake upgrade succeeded. However, that does not prove RSocket interactions are working: client and server must still complete RSocket initialization and exchange valid frames. WebSocket test tools can confirm the handshake, but full testing requires an RSocket client sending protocol frames.

With TCP, you can verify that the process is listening on the right address and port, then test connecting from the exact environment where the client runs. Checking the port from the host machine is not sufficient if the actual application runs inside a container or private network.

## 9. Pre-Deployment Checklist

- [ ] Server selects the right transport (`tcp` or `websocket`).
- [ ] Bind address allows receiving connections from the expected network.
- [ ] Client uses a hostname or IP reachable from its runtime environment.
- [ ] Client and server agree on the effective port after accounting for port mappings, Services, and ingresses.
- [ ] For WebSocket, client uses the right `ws`/`wss` scheme and a path matching `mapping-path` after any rewrites.
- [ ] RSocket routes are configured separately and match metadata sent by the client.
- [ ] Proxy supports WebSocket upgrade, appropriate timeouts, and TLS has a valid certificate when using `wss`.
- [ ] Connectivity has been tested from the actual deployment environment, not just from a development machine.

Separating bind address, target address, port, and mapping path makes RSocket configuration much easier to control. TCP only needs host and port; WebSocket additionally requires scheme and path. Only after the transport connects successfully does RSocket handle SETUP, metadata, and reactive interactions over that connection.
