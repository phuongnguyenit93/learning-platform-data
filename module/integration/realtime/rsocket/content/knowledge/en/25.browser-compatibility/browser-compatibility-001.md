# RSocket Connection Flow from a Browser Application over WebSocket

## Lesson Objectives

Browsers do not provide an arbitrary TCP socket API to JavaScript running on a web page. When a web application needs to communicate via RSocket, it typically uses WebSocket as the transport. RSocket retains its interaction types, metadata, and backpressure; WebSocket only provides a bidirectional channel to carry binary frames.

After this lesson, you will be able to:

- Explain why browsers use WebSocket instead of RSocket TCP.
- Describe the flow from HTTP WebSocket Upgrade to RSocket SETUP and the first request.
- Create a browser client using `rsocket-js` and `rsocket-websocket-client`.
- Send route metadata and JSON payloads compatible with Spring.
- Configure Spring Boot to serve RSocket over WebSocket.
- Distinguish between an embedded WebFlux endpoint and a standalone WebSocket server.
- Handle WSS, Origin, authentication, codecs, and connection errors.
- Manage streams, demand, cancellation, and reconnection within the web page lifecycle.

## Why Does a Browser Need WebSocket?

A Java or Node.js application can open a TCP socket directly if the environment allows it. JavaScript running in a web page is restricted by the browser sandbox and has no general-purpose raw TCP socket API. Therefore, a browser client needs a transport supported by the browser, most commonly WebSocket.

RSocket is an application protocol that can run over multiple byte-stream transports. When using WebSocket:

- The browser opens a WebSocket connection to a `ws://` or `wss://` URL.
- WebSocket provides a bidirectional connection and transfers binary data.
- RSocket JS packs requests, responses, streams, metadata, and control frames into WebSocket data.
- The server decodes RSocket frames and dispatches requests to a responder or Spring handler.

WebSocket does not replace RSocket. It is only the transport. The request-response, fire-and-forget, request-stream, and request-channel models are still defined by RSocket.

| Component | Responsibility |
|---|---|
| Browser WebSocket API | Establishes a bidirectional connection via HTTP Upgrade |
| `rsocket-websocket-client` | Adapts WebSocket data into a transport for RSocket |
| `rsocket-core` | Manages SETUP, frames, streams, and interactions |
| Spring RSocket | Receives requests, decodes payloads, and routes to `@MessageMapping` |
| JSON/CBOR codec | Converts application objects to bytes and vice versa |

## Full Connection Flow

A connection from a web page to Spring Boot typically goes through the following steps:

~~~mermaid
sequenceDiagram
    participant B as Browser application
    participant W as WebSocket endpoint
    participant R as RSocket responder
    participant H as Spring handler
    B->>W: WebSocket handshake (HTTP Upgrade)
    W-->>B: 101 Switching Protocols
    Note over B,W: WebSocket is open
    B->>R: RSocket SETUP (MIME types, keepAlive, lifetime)
    R->>R: Validate SETUP and initialize session
    B->>R: REQUEST_RESPONSE + route metadata + JSON data
    R->>H: Decode payload and locate @MessageMapping
    H-->>R: Mono<Response>
    R-->>B: PAYLOAD response
    Note over B,R: Further requests and streams continue on the same connection
~~~

### Step 1: The application selects the WebSocket endpoint

The client constructs a URL containing the host, port, and path configured on the server:

- `ws://localhost:8080/rsocket` for a local environment without TLS.
- `wss://api.example.com/rsocket` for an HTTPS environment with TLS.

The path is the address of the WebSocket endpoint. It is not the RSocket route. For example, `/rsocket` is the mapping path at the WebSocket layer; the route `inventory.lookup` is metadata inside an RSocket request.

### Step 2: WebSocket handshake

The browser sends an HTTP request with the required Upgrade headers, including `Origin`, `Sec-WebSocket-Key`, and `Sec-WebSocket-Version`. The server or reverse proxy accepts the handshake and returns status `101 Switching Protocols`.

The connection then switches to bidirectional WebSocket. With the RSocket WebSocket transport, RSocket data is sent as binary WebSocket messages. The application does not create separate HTTP requests for each request-response or each stream payload.

A successful WebSocket handshake only indicates that the transport is open. The RSocket session still needs to be initialized with SETUP.

### Step 3: RSocket SETUP

The client sends a SETUP frame so both sides agree on connection parameters. Important settings include:

- `dataMimeType`: the application data format, such as `application/json`.
- `metadataMimeType`: the metadata format, typically composite metadata.
- `keepAlive`: the interval between KEEPALIVE frames sent by the client.
- `lifetime`: the maximum time the client waits for a server KEEPALIVE response before considering the server inactive.

The server can accept or reject SETUP. Only after the session is established does the client start sending RSocket interactions.

### Step 4: Sending a request with route and data

A request to a Spring handler typically contains:

- Data: a serialized business object, such as JSON `{"sku":"SKU-42"}`.
- Metadata: the route encoded according to the routing metadata MIME type.
- Interaction: request-response, request-stream, fire-and-forget, or request-channel.

Spring decodes the Data, reads the route metadata, and invokes the corresponding `@MessageMapping` method.

### Step 5: Keeping the connection alive and handling lifecycle

A single WebSocket can carry multiple concurrent RSocket streams. When a request-response completes, the WebSocket connection remains open and other streams continue operating. The application should reuse the session rather than opening a new WebSocket for each operation.

## Installing RSocket JS in a Web Application

RSocket JS provides `RSocketClient` and a WebSocket transport. For the documented 0.x API, you can install the packages:

~~~bash
npm install rsocket-core rsocket-websocket-client
~~~

The current client documentation on rsocket.io shows 0.x API examples. The rsocket-js repository also has a TypeScript branch that rewrites the API with significant changes, and 1.0 alpha artifacts are marked as unstable. Therefore:

- Choose one API line and lock compatible package versions in the lockfile.
- Do not mix 0.x packages with 1.0 alpha packages in the same client.
- When upgrading, read the examples for that exact version and check for changes to imports, serializers, transports, and the reactive API.

The JavaScript examples in this lesson use the 0.x API of `rsocket-core` and `rsocket-websocket-client`.

## Creating an RSocket Client in the Browser

The following example uses the browser-native WebSocket, JSON for Data, and composite metadata for the route:

~~~javascript
import {
  RSocketClient,
  BufferEncoders,
  MESSAGE_RSOCKET_COMPOSITE_METADATA,
  MESSAGE_RSOCKET_ROUTING,
  encodeCompositeMetadata,
  encodeRoute,
} from "rsocket-core";

import RSocketWebsocketClient from "rsocket-websocket-client";

const jsonSerializer = {
  serialize(value) {
    return value == null
      ? null
      : new TextEncoder().encode(JSON.stringify(value));
  },
  deserialize(bytes) {
    return bytes == null
      ? null
      : JSON.parse(new TextDecoder().decode(bytes));
  },
};

const identitySerializer = {
  serialize(value) {
    return value;
  },
  deserialize(value) {
    return value;
  },
};

const client = new RSocketClient({
  serializers: {
    data: jsonSerializer,
    metadata: identitySerializer,
  },
  setup: {
    keepAlive: 60000,
    lifetime: 180000,
    dataMimeType: "application/json",
    metadataMimeType: MESSAGE_RSOCKET_COMPOSITE_METADATA.string,
  },
  transport: new RSocketWebsocketClient(
    {
      url: "wss://api.example.com/rsocket",
    },
    BufferEncoders
  ),
});

const rsocket = await client.connect();
~~~

Configuration explanation:

- `RSocketClient` manages the RSocket protocol and session.
- `RSocketWebsocketClient` creates the WebSocket transport in the browser.
- The browser already provides the WebSocket API, so `wsCreator` is not needed. The `wsCreator` option is typically used in Node.js to supply a WebSocket implementation such as the `ws` package.
- `BufferEncoders` provides buffer encoding/decoding for the 0.x API transport.
- `jsonSerializer` converts objects to UTF-8 JSON bytes and vice versa.
- `identitySerializer` leaves pre-encoded composite metadata buffers untouched.
- `metadataMimeType` must match the server. Composite metadata allows the route and other metadata entries to coexist.
- `client.connect()` opens the WebSocket and initializes the RSocket session.

This snippet assumes the application runs in a browser bundle that supports the RSocket JS 0.x packages. If using TypeScript, use the type definitions matching the exact locked version.

## Creating Route Metadata and Calling Request-Response

Spring uses route metadata to select a handler. In RSocket JS 0.x, you can encode the route into composite metadata:

~~~javascript
function routeMetadata(route) {
  return encodeCompositeMetadata([
    [MESSAGE_RSOCKET_ROUTING, encodeRoute(route)],
  ]);
}

function requestResponse(rsocket, route, data) {
  return new Promise((resolve, reject) => {
    rsocket.requestResponse({
      data,
      metadata: routeMetadata(route),
    }).subscribe({
      onComplete: resolve,
      onError: reject,
    });
  });
}

const result = await requestResponse(
  rsocket,
  "inventory.lookup",
  { sku: "SKU-42" }
);

console.log("Inventory response:", result);
~~~

In the example:

- `encodeRoute("inventory.lookup")` produces the routing metadata content.
- `encodeCompositeMetadata(...)` packs the route entry in composite format.
- `data` is a JavaScript object converted into bytes by the JSON serializer.
- `requestResponse()` returns a `Single`; subscribe to receive the response or error.

If the server uses Spring `@MessageMapping("inventory.lookup")`, the route must match exactly. The route is not the WebSocket URL path.

## Configuring Spring Boot to Accept Browser Clients

Spring Boot can expose RSocket over WebSocket in two ways: attaching an endpoint to an existing WebFlux server or running a standalone RSocket WebSocket server.

### WebFlux integrated with the HTTP server

For a reactive WebFlux application with Reactor Netty, configure the mapping path:

Required Maven dependencies include `spring-boot-starter-rsocket` and `spring-boot-starter-webflux` (so the application runs on a WebFlux server):

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rsocket</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
~~~

~~~yaml
server:
  port: 8080

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
~~~

Conditions:

- The application runs as reactive WebFlux.
- Compatible `spring-boot-starter-rsocket` and `spring-boot-starter-webflux` dependencies are present.
- `transport` is `websocket`.
- `mapping-path` specifies the WebSocket path on the existing web server.
- This integration style is supported by Spring Boot with Reactor Netty.

Then the browser connects to:

~~~text
wss://api.example.com/rsocket
~~~

If running locally without TLS:

~~~text
ws://localhost:8080/rsocket
~~~

Port 8080 is the web server port. You do not need to declare a separate RSocket port for this mapping style.

### Standalone RSocket WebSocket server

If you want a dedicated listener:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      port: 9898
~~~

The browser connects to that dedicated port, for example `wss://api.example.com:9898`. You need to configure TLS for the listener, open the port in the firewall/container/network service, and ensure the endpoint is exposed through an appropriate proxy.

Do not confuse the two modes: WebFlux mapping uses `mapping-path` on the HTTP server; the standalone server uses a dedicated port. If both are configured without understanding how auto-configuration chooses between them, the application may open the endpoint somewhere other than the URL the client is calling.

## Writing a Spring Handler to Receive Requests from the Browser

Request-response handler example:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record InventoryRequest(String sku) {}

record InventoryView(String sku, int available) {}

@Controller
class InventoryController {

    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @MessageMapping("inventory.lookup")
    Mono<InventoryView> lookup(@Payload InventoryRequest request) {
        return inventoryService.find(request.sku());
    }
}
~~~

Spring receives the route metadata `inventory.lookup`, decodes the JSON Data into `InventoryRequest`, and then invokes the handler. The `Mono<InventoryView>` result is encoded into the response payload.

For request-stream, the handler can return a `Flux`:

~~~java
record PriceWatch(String symbol) {}
record PriceTick(String symbol, long sequence, double price) {}

@MessageMapping("prices.watch")
Flux<PriceTick> watch(@Payload PriceWatch request) {
    return priceService.watch(request.symbol());
}
~~~

The browser calls the route `prices.watch` with `requestStream()` and receives `PriceTick` items according to demand. Spring/Reactor propagates backpressure and cancellation signals throughout the stream lifecycle.

Browser and server must agree on:

| Component | Browser | Spring |
|---|---|---|
| Route | `inventory.lookup` | `@MessageMapping("inventory.lookup")` |
| Data MIME type | `application/json` | JSON decoder/encoder |
| Metadata MIME type | Composite metadata | Composite metadata extractor |
| Data schema | `{ sku: string }` | `InventoryRequest` |
| Response schema | `{ sku, available }` | `InventoryView` |

Spring Boot auto-configures `RSocketStrategies` and common codecs when using the RSocket starter. If the application changes codecs or MIME types, you must verify that both sides remain compatible. A JSON object in the browser is not automatically compatible with a Java DTO if field names or schemas differ.

## Calling Request-Stream from the Browser

With request-stream, the browser sends an initial request and then receives multiple payloads. Price watching example:

~~~javascript
const subscriptionRef = { current: null };

rsocket.requestStream({
  data: { symbol: "ACME" },
  metadata: routeMetadata("prices.watch"),
}).subscribe({
  onSubscribe(subscription) {
    subscriptionRef.current = subscription;
    subscription.request(8);
  },
  onNext(payload) {
    renderPrice(payload);
    subscriptionRef.current?.request(1);
  },
  onError(error) {
    showStreamError(error);
  },
  onComplete() {
    showStreamComplete();
  },
});
~~~

`request(8)` initially requests up to eight items. Each time an item is processed, the client requests one more item. This is demand at the Reactive Streams layer, not the number of bytes or WebSocket messages.

When the UI no longer needs the stream, cancel the subscription according to the API of the version in use. Cancellation helps the server stop work and release upstream subscriptions or resources if the handler supports cleanup.

Do not request an extremely large number of items just to avoid writing demand logic. For long-lived streams, process item by item and maintain demand according to the actual capacity of the UI.

## Interaction Types the Browser Can Call

The RSocket JS client can invoke interactions similar to a Java client:

| Browser-side API | Interaction | When to use |
|---|---|---|
| `requestResponse(payload)` | Request-response | Send one request and receive one result |
| `fireAndForget(payload)` | Fire-and-forget | Send a one-way message without a business response |
| `requestStream(payload)` | Request-stream | Subscribe to receive multiple updates from the server |
| `requestChannel(flowable)` | Request-channel | Send and receive bidirectional data streams |

With request-channel, the browser needs to provide a publisher/Flowable for the request direction and a subscriber for the response direction. Both sides manage demand. Do not convert a large array into a single payload if the goal is to stream messages one by one.

Fire-and-forget does not provide business acknowledgement. If the UI needs to know whether the server recorded a command, use request-response with a receipt or design dedicated business state tracking.

## Authentication When Connecting from the Browser

The browser WebSocket API does not allow JavaScript to arbitrarily add HTTP request headers such as `Authorization` to the `new WebSocket(url)` constructor. The second constructor parameter is for subprotocols, not custom headers.

Common options include:

- **Session cookie:** the browser automatically sends cookies according to domain, path, Secure, and SameSite rules. The server must validate the cookie and verify Origin.
- **RSocket SETUP metadata:** suitable when identity is tied to the entire connection/session. The token is sent in SETUP metadata according to an agreed authentication extension.
- **Request metadata:** suitable when each request carries its own token or principal. Requires composite metadata and a standard authentication MIME type.
- **Short-lived ticket:** the browser obtains a one-time or short-lived ticket over HTTPS, then uses the designed mechanism to authenticate WebSocket/RSocket.

Do not put long-lived access tokens in the URL query string. URLs can appear in access logs, proxy logs, telemetry, or tool history. Do not treat a route or Origin as proof of authentication.

With cookie authentication, watch out for Cross-Site WebSocket Hijacking. The server/proxy needs an allowlist of valid Origins, session validation, and per-route authorization. Configuring CORS for REST APIs does not automatically prove that the WebSocket endpoint validates Origin properly.

## WSS, HTTPS, and Mixed Content

If a web page is loaded over HTTPS, the browser should connect over WSS. An HTTPS page connecting to unencrypted WS is usually blocked as mixed content.

| Web page | Realtime endpoint | Result |
|---|---|---|
| HTTP local | `ws://localhost:8080/rsocket` | Suitable for local development |
| HTTPS production | `wss://api.example.com/rsocket` | Suitable for production |
| HTTPS production | `ws://api.example.com/rsocket` | Usually blocked by the browser |
| HTTP production | `wss://api.example.com/rsocket` | Can connect, but HTTPS should be used for the entire site |

WSS uses TLS to encrypt the WebSocket handshake and data after Upgrade. The certificate must be valid for the hostname, the chain must be trusted by the browser, and TLS must be configured on Spring Boot or the reverse proxy.

## Origin, CSP, and Browser Policies

The browser sends an `Origin` header during the WebSocket handshake. The server or reverse proxy should validate Origin against an allowlist, for example accepting only official frontend domains.

Keep in mind:

- Origin is not user identity; it only indicates which web page initiated the connection.
- Do not allow every Origin when the endpoint uses session cookies or accesses sensitive data.
- Configure Content Security Policy with `connect-src` allowing the expected `wss://` endpoint.
- Check whether proxy, firewall, and gateway policies allow WebSocket Upgrade.
- Do not leave a public endpoint accepting any route just because the transport is encrypted.

CSP is a browser-side policy; it does not replace server-side access control.

## Backpressure, Browser Event Loop, and UI

RSocket JS uses Reactive Streams semantics with a demand-driven Flowable in the 0.x API. However, browser UIs have their own limitations:

- A callback that takes too long to process a payload can block the main thread and make the UI janky.
- Rendering the DOM for every high-rate event can be CPU-intensive.
- If the consumer is slow, throttle demand or batch updates.
- If data is droppable, coalesce to the latest state instead of rendering every sample.
- If data must not be lost, design replay/cursors or durable storage on the server.

Do not use unbounded buffers in the browser. Bound pending items, reduce render frequency, and offload heavy processing to a Web Worker when appropriate. A Web Worker still cannot create raw TCP sockets; the connection still uses the WebSocket transport.

## Handling Disconnections and Page Lifecycle

A WebSocket can close when the user switches networks, the laptop sleeps, the tab closes, the server restarts, or a proxy hits an idle timeout. Applications should manage connection state explicitly:

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: open WebSocket
    CONNECTING --> CONNECTED: WebSocket + RSocket SETUP succeeded
    CONNECTING --> DISCONNECTED: handshake/setup error
    CONNECTED --> DISCONNECTED: close/error/timeout
    DISCONNECTED --> CONNECTING: retry with backoff
    CONNECTED --> CLOSING: user leaves page
    CLOSING --> [*]
~~~

Principles:

- Show connecting, connected, reconnecting, and offline states to the user when needed.
- Retry with exponential backoff and jitter so multiple browsers do not reconnect simultaneously.
- Limit retry attempts or use a circuit breaker when the server is overloaded.
- Cancel streams and release listeners when a component or page is no longer in use.
- When reconnecting creates a new session, restore subscriptions by route and business cursor.
- Use idempotency keys for commands with side effects because the client may not know whether the server processed them before the connection dropped.

Do not assume session resumption is always enabled or available in every RSocket JS and server version. Verify that the implementation supports it, is configured for it, and retains session state. If resume fails, the application needs to reconnect and restore state at the business layer.

## Reverse Proxies and Production Deployment

When WSS goes through a reverse proxy or load balancer, the proxy must support WebSocket Upgrade and keep long-lived connections open.

Verify that:

- The proxy forwards the exact path, such as `/rsocket`.
- HTTP Upgrade and required WebSocket headers are preserved.
- Idle timeout is larger than the keepalive interval and appropriate for expected connection duration.
- The load balancer has appropriate connection lifetime or connection count limits.
- Backend TLS or mTLS is configured if encryption is required between proxy and service.
- The Origin allowlist is checked at the appropriate layer.
- Concurrent connection count, buffers, and request limits are monitored.

If TLS terminates at the proxy, WSS only protects the browser-to-proxy segment. The proxy-to-Spring Boot segment may be plaintext unless TLS is configured further.

## Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| WebSocket handshake returns 404 | Wrong mapping path or proxy route | Check URL and `mapping-path` |
| Handshake returns 400/426 | Upgrade headers or WebSocket protocol not supported by proxy | Check Upgrade configuration and HTTP version |
| Browser reports mixed content | HTTPS page calling a WS endpoint | Switch to WSS |
| WebSocket opens but SETUP fails | Incompatible MIME type, serializer, or protocol version | Check `dataMimeType`, `metadataMimeType`, and package versions |
| No handler for destination | Wrong route metadata or not a composite routing entry | Check `encodeRoute` and `@MessageMapping` |
| Metadata malformed | Serializer re-processed composite metadata as JSON | Use identity serializer for pre-encoded metadata |
| Payload deserialization error | Mismatched data MIME type or schema | Check JSON codec and DTO |
| Connection closes after idle period | Proxy or server keepalive/idle timeout | Compare keepAlive with proxy idle timeout |
| Fails only in browser, works in Node | Browser policy, Origin, TLS, or custom header | Check DevTools, certificate, and authentication design |
| Stream memory grows | Not cancelling, unbounded buffer, or consumer falling behind | Check subscription, demand, and queue |

## End-to-End Testing Procedure

A practical testing procedure:

1. Start Spring Boot with `transport: websocket` and an explicit mapping path.
2. Open the frontend from an allowed origin.
3. Inspect DevTools Network, filter by WS, and confirm the handshake succeeded.
4. Confirm the browser sends binary WebSocket messages after Upgrade.
5. Create an RSocket client and wait for `connect()` to complete.
6. Send a request-response with route metadata and JSON data.
7. Verify the Spring handler is invoked and the response deserializes properly.
8. Open a request-stream and verify demand and cancellation work.
9. Verify authentication, Origin allowlist, and WSS certificate.
10. Test wrong path, wrong route, expired token, server restart, and network disconnection.
11. Verify reconnect uses backoff and does not create duplicate sockets.
12. Close the page or component and verify subscriptions are cleaned up.

DevTools can confirm the WebSocket handshake and frames, but it does not replace integration tests verifying handlers, serialization, authorization, and stream lifecycle.

## Production Readiness Checklist for Browser Clients

1. Is the browser using the WebSocket transport rather than a TCP client?
2. Do the endpoint URL, port, and mapping path match the server?
3. Does an HTTPS page connect over WSS?
4. Does the server validate Origin against an allowlist?
5. Does CSP `connect-src` allow the required endpoint?
6. Do Data MIME type and metadata MIME type match on both sides?
7. Is route metadata encoded properly as composite metadata?
8. Are tokens/cookies authenticated and is server-side authorization checked?
9. Does the browser avoid relying on a custom Authorization header unsupported by the WebSocket API?
10. Do streams have bounded demand, cancellation, and bounded buffers?
11. Does reconnect use backoff, jitter, and business state recovery?
12. Does the proxy support Upgrade and an appropriate idle timeout?
13. Are `rsocket-js` package versions locked to compatible releases without mixing 0.x and alpha?
14. Have integration tests been run in a real browser over WSS?

An RSocket connection flow from a browser begins with a WebSocket handshake, continues with RSocket SETUP, and then exchanges requests and streams. By using `rsocket-websocket-client`, configuring MIME types and route metadata compatible with Spring, protecting the endpoint with WSS, and enforcing Origin checks, a browser application can use the full set of RSocket interaction models over a single bidirectional connection.

## References

- [RSocket JS: WebSocket Client](https://rsocket.io/guides/rsocket-js/client/rsocket-websocket-client/)
- [RSocket JS: Client API](https://rsocket.io/guides/rsocket-js/client/)
- [RSocket JS: Package and API status](https://rsocket.io/guides/rsocket-js/)
- [RSocket Protocol Specification](https://rsocket.io/about/protocol/)
- [Spring Boot Reference: RSocket server auto-configuration](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Framework Reference: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket JS GitHub repository and releases](https://github.com/rsocket/rsocket-js)
