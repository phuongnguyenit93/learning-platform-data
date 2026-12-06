# Distinguishing Spring Routes from HTTP Addresses and HTTP Headers

When working with Spring RSocket, the concepts of **route**, **HTTP address**, and **HTTP header** are easily confused because all of them can appear when a client connects to a server. However, they belong to different layers:

- **RSocket route** is metadata inside an RSocket request used to select a handler such as `@MessageMapping("orders.find")`.
- **HTTP/WebSocket address** identifies where the client performs the HTTP handshake to open a WebSocket, such as `ws://api.example.com:8080/rsocket`.
- **HTTP header** is information in the HTTP request/handshake, such as `Origin`, `Cookie`, or `Authorization` sent during connection upgrade.

RSocket over WebSocket uses HTTP at the connection-opening step. Once the handshake completes, RSocket data is transmitted inside WebSocket frames. The route and metadata of each RSocket interaction reside inside payloads/frames according to the RSocket protocol; they are not URL paths or handshake HTTP headers.

## 1. Three Concepts Belonging to Three Different Layers

| Component | Example | Communication layer | What is it used for? |
|---|---|---|---|
| HTTP/WebSocket URL | `wss://api.example.com/rsocket` | HTTP and WebSocket handshake | Identifies host, port, scheme, and endpoint to open WebSocket |
| WebSocket mapping path | `/rsocket` | Server-side HTTP/WebSocket handshake | Selects the WebSocket endpoint registered by the Spring RSocket server |
| RSocket route | `orders.find` | RSocket request metadata | Selects the `@MessageMapping` method to handle the interaction |
| HTTP header | `Origin`, `Cookie`, `Authorization` | HTTP handshake | Provides information for proxies, web servers, or handshake security policies |
| RSocket metadata | `correlationId`, token, tenant context | RSocket `SETUP` or interaction payload | Carries connection-level or request-level context to the RSocket peer |

A URL may contain the path `/rsocket`, yet the request's route can still be `orders.find`. These two strings do not need to match and cannot substitute for each other.

## 2. RSocket Route Is Request-Routing Metadata

In Spring RSocket, a route is typically represented as routing metadata. The client uses `RSocketRequester.route(...)` to specify the route. Spring places the route into the payload's metadata, and the server uses the route to find the matching `@MessageMapping` method.

Handler example:

```java
@Controller
public class OrderController {

    @MessageMapping("orders.find")
    public Mono<OrderView> find(@Payload FindOrderRequest request) {
        return orderService.findById(request.orderId());
    }
}
```

Client sends a request:

```java
Mono<OrderView> response = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
```

Here:

- `orders.find` is an RSocket route, not a network address.
- `@MessageMapping("orders.find")` registers a handler for that route.
- `FindOrderRequest` is encoded into the payload's data.
- `retrieveMono(OrderView.class)` receives a response payload and decodes it into `OrderView`.

A route does not contain `http://`, `https://`, a hostname, or a port. Nor does it authenticate or authorize the caller on its own; the server must still verify identity and access permissions separately.

### Routes can contain variables

Spring supports route patterns to extract parts of a route into variables:

```java
@MessageMapping("orders.{orderId}.cancel")
public Mono<CancelResult> cancel(
        @DestinationVariable String orderId,
        @Payload CancelOrderRequest request) {
    return orderService.cancel(orderId, request.reason());
}
```

The client can construct the corresponding route, such as `orders.ORD-1001.cancel`. `@DestinationVariable` extracts `orderId` from the route pattern. This is still RSocket routing metadata, not an HTTP URL path variable like Spring MVC's `@PathVariable`.

## 3. HTTP Address and WebSocket Mapping Path

When choosing the WebSocket transport, the client must open a WebSocket to an HTTP endpoint. For example:

```text
ws://localhost:8080/rsocket
wss://api.example.com/rsocket
```

Components of the URL:

- `ws` or `wss`: plain WebSocket or WebSocket protected with TLS.
- `localhost` or `api.example.com`: host reachable by the client.
- `8080` or `443`: port accepting the handshake.
- `/rsocket`: HTTP path mapped by the server to the RSocket WebSocket endpoint.

Spring Boot can configure the WebSocket transport as follows:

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

The client connects to the matching endpoint:

```java
URI endpoint = URI.create("ws://localhost:8080/rsocket");

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .websocket(endpoint);
```

After the WebSocket handshake succeeds and RSocket setup completes, the client can send many requests over that connection. Each request can use a different route, such as `orders.find`, `orders.create`, or `inventory.watch`, while the connection URL remains `/rsocket`.

### TCP has no HTTP URL or WebSocket path

For RSocket over TCP, the client connects directly by host and port:

```java
Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .tcp("rsocket-service", 7000);
```

TCP does not perform an HTTP handshake, so there is no `/rsocket` HTTP path or HTTP headers. RSocket routes are still used in requests after the connection is established.

## 4. Comparing RSocket Routes with Spring MVC HTTP Endpoints

An application can expose both a REST API and an RSocket API, but the two endpoint types have separate routing mechanisms.

| Spring MVC/WebFlux | Spring RSocket |
|---|---|
| `@GetMapping("/orders/{id}")` | `@MessageMapping("orders.find")` |
| Address includes HTTP scheme, host, port, and path | Connects to transport endpoint; route lives in RSocket metadata |
| Path variable extracted from URL | `@DestinationVariable` extracted from route pattern |
| HTTP body bound with `@RequestBody` | Payload data bound with `@Payload` |
| HTTP headers bound with `@RequestHeader` | Extracted metadata bound with `@Header` |
| Response is an HTTP response | Response is an RSocket payload or stream |

Example of two APIs serving the same business domain:

```java
@RestController
@RequestMapping("/api/orders")
class OrderHttpController {

    @GetMapping("/{id}")
    Mono<OrderView> findHttp(@PathVariable String id) {
        return orderService.findById(id);
    }
}

@Controller
class OrderRSocketController {

    @MessageMapping("orders.find")
    Mono<OrderView> findRSocket(@Payload FindOrderRequest request) {
        return orderService.findById(request.orderId());
    }
}
```

An HTTP client calls a URL like `GET https://api.example.com/api/orders/ORD-1001`. An RSocket client connects once to the transport endpoint, then sends route `orders.find` with data containing `orderId`. The HTTP URL and RSocket route can be designed independently.

## 5. HTTP Headers Are Sent During the Handshake

When opening a WebSocket, the client begins with an HTTP request carrying handshake headers. Common headers include:

| HTTP header | Meaning in handshake |
|---|---|
| `Host` | Target host the client requests to connect to |
| `Upgrade: websocket` | Requests upgrading the connection to WebSocket |
| `Connection: Upgrade` | Signals the upgrade process |
| `Sec-WebSocket-Key` | Value used in the WebSocket handshake |
| `Sec-WebSocket-Version` | WebSocket version used by the client |
| `Origin` | Page origin initiating the connection, often used in origin validation policies |
| `Cookie` | Domain cookies if sent by the client and permitted by policy |
| `Authorization` | Authentication credentials if supported by client/proxy/server during handshake |

Once the server returns a successful upgrade response, the connection switches to WebSocket. Subsequent RSocket messages are sent as WebSocket frames containing RSocket frames. Handshake HTTP headers are not automatically attached to every RSocket request.

This means `@Header("Authorization")` in an `@MessageMapping` does not by default read the HTTP `Authorization` header that was used to open the WebSocket. To receive metadata in an RSocket handler, the client must send metadata in RSocket format and the server must extract it.

## 6. RSocket Metadata Is Not an HTTP Header

RSocket metadata is carried inside RSocket frames. There are two common scopes:

- **Setup metadata**: sent in the `SETUP` frame, used for initial connection context such as credentials or peer capabilities.
- **Request metadata**: sent with a specific request, used for route, correlation ID, tenant context, or request control data.

An RSocket request can carry both data and metadata. Routing metadata usually resides in composite metadata with the well-known routing MIME type. When the client calls `route("orders.find")`, Spring automatically creates the appropriate routing metadata; there is no need to add the route as an HTTP header.

Example sending request-level custom metadata:

```java
Mono<OrderView> response = requester
    .route("orders.find")
    .metadata("trace-7f21", MimeTypeUtils.TEXT_PLAIN)
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
```

On the server side, for `@Header("correlationId")` to receive that value, `RSocketStrategies` needs a `MetadataExtractor` mapping the `text/plain` MIME type to the `correlationId` header name:

```java
@Bean
RSocketStrategies rSocketStrategies() {
    MimeType textPlain = MimeTypeUtils.TEXT_PLAIN;

    return RSocketStrategies.builder()
        .metadataExtractorRegistry(registry ->
            registry.metadataToExtract(
                textPlain,
                String.class,
                "correlationId"
            )
        )
        .build();
}
```

The handler receives the extracted metadata:

```java
@MessageMapping("orders.find")
Mono<OrderView> find(
        @Payload FindOrderRequest request,
        @Header("correlationId") String correlationId) {
    return orderService.findById(request.orderId())
        .doOnEach(signal -> log.debug(
            "orders.find correlationId={}", correlationId));
}
```

In this example, `correlationId` is a Spring message header created from RSocket metadata. It is not an HTTP header from the WebSocket handshake. For composite metadata or multiple MIME types, configure a matching extractor for each metadata item.

## 7. When to Use HTTP Headers and When to Use RSocket Metadata?

| Need | Suitable mechanism | Reason |
|---|---|---|
| Validate browser `Origin` | HTTP/WebSocket handshake header | Origin policy is checked when opening the WebSocket |
| Route through a reverse proxy | HTTP host/path and related headers | Proxy selects backend before RSocket operates |
| Send route `orders.find` | RSocket routing metadata | Route selects the handler per RSocket request |
| Send a correlation ID for one request | Request metadata | Each interaction can have its own ID |
| Send initial connection authentication context | Setup metadata or appropriate security mechanism | Context is supplied when establishing the RSocket session |
| Send a token that varies per request | Request metadata or per-request authentication mechanism | Token is scoped per request, independent of initial handshake |
| Authenticate WebSocket endpoint access before upgrade | HTTP security/filter or handshake auth mechanism | Can reject the connection immediately at the HTTP layer |

An application can use both HTTP headers and RSocket metadata, but it must clearly define which component reads and validates each one. Do not assume a value sent in the HTTP handshake automatically appears in every RSocket request.

## 8. Security Considerations When Using Headers and Metadata

A route is a target handler name, not proof of access permission. A client can send the route `admin.delete` on its own; the server must still authenticate the caller and check permissions for each operation.

For WebSocket:

- Validate `Origin` according to application policy, especially for browser clients.
- Use `wss://` when connecting over untrusted networks to protect both the handshake and subsequent traffic with TLS.
- Do not log tokens, cookies, or `Authorization` values in handshake logs.
- If using cookies, account for CSRF/cross-site WebSocket hijacking and apply appropriate origin controls.

For RSocket metadata:

- Accept only defined metadata MIME types and structures.
- Validate tokens and verify audience, expiration, issuer, and permissions.
- Do not trust client-asserted `tenantId`, `role`, or `userId` without verification.
- Do not put secrets in routes, as routes can appear in logs or traces.
- Limit metadata size and prevent arbitrary metadata from inflating parser resource usage.

If Spring Security protects RSocket, configure authentication and authorization for RSocket connection/request metadata using Spring Security's RSocket integration. HTTP security on the WebSocket handshake and RSocket message authorization are two separate control points; both can be used together to protect connection establishment as well as individual interactions.

## 9. Connection and Routing Flow Diagram

```mermaid
sequenceDiagram
    participant C as RSocket client
    participant W as Web server / WebSocket endpoint
    participant R as Spring RSocket handler
    C->>W: HTTP GET /rsocket + Upgrade headers
    W-->>C: 101 Switching Protocols
    Note over C,W: WebSocket is open
    C->>R: RSocket SETUP
    Note over C,R: Data/metadata MIME types and setup metadata (if any)
    C->>R: REQUEST_RESPONSE + route orders.find + data DTO
    Note over R: @MessageMapping("orders.find")
    R-->>C: Response PAYLOAD
```

The diagram shows that the `/rsocket` HTTP path only participates in opening the WebSocket. Afterward, the `orders.find` route travels inside the RSocket request and selects the handler method. A single WebSocket connection can carry many requests with different routes.

## 10. Common Confusions

| Confusion | Correct understanding |
|---|---|
| Route `orders.find` is URL `/orders/find` | A route is RSocket routing metadata; an HTTP URL is a resource address at the HTTP layer |
| `mapping-path: /rsocket` is the route for every message | That is the WebSocket handshake path; message routes are chosen separately via metadata |
| `@MessageMapping` is equivalent to `@PostMapping` | Both map handlers, but belong to two different transport/routing mechanisms |
| `@Header` always reads HTTP headers | In an RSocket handler, `@Header` reads Spring message headers, typically extracted from RSocket metadata |
| HTTP handshake `Authorization` automatically applies to every request | Handshake headers do not automatically become request metadata; design authentication and context propagation explicitly |
| Route determines access permission | Route only selects the handler; authorization must be checked separately |
| TCP also needs `/rsocket` path | TCP only needs host/port; paths only appear with HTTP/WebSocket transport |

## 11. Checklist When Designing Spring RSocket Endpoints

- [ ] Determine whether the transport is TCP or WebSocket.
- [ ] If using WebSocket, ensure the client URL matches `server.port` and `mapping-path` after accounting for any proxy rewrites.
- [ ] Ensure routes in `RSocketRequester.route(...)` match `@MessageMapping`.
- [ ] Do not use an HTTP URL path in place of an RSocket route.
- [ ] Distinguish `@PathVariable`/HTTP path variables from `@DestinationVariable`/RSocket route variables.
- [ ] Distinguish HTTP `@RequestHeader` from Spring RSocket `@Header`.
- [ ] Ensure custom metadata has an agreed MIME type, extractor, and schema.
- [ ] Do not assume HTTP handshake headers are automatically converted into RSocket metadata.
- [ ] Configure handshake authentication and RSocket authentication/authorization for their respective scopes.
- [ ] Ensure routes contain no secrets and are not treated as an authorization mechanism.

Spring RSocket routes, HTTP addresses, and HTTP headers can coexist in one application, but each component serves a different layer. URLs and HTTP headers help open, route, or protect the WebSocket handshake; RSocket route metadata selects the handler for each request; RSocket metadata conveys connection-level or interaction-level context. Distinguishing these layers properly keeps client/server configurations clear and prevents security bugs caused by assuming headers or routes carry meaning beyond their actual scope.
