# Browser Connecting to RSocket over WebSocket

Java applications running on a server can use RSocket over TCP or WebSocket. Browsers do not expose an arbitrary TCP socket API to web-page JavaScript, but they do provide a standard WebSocket API. Therefore, when a web interface needs realtime communication with an RSocket service, we typically use WebSocket as the transport layer while keeping the RSocket protocol intact underneath.

In the `INTEGRATION_REALTIME_RSOCKET` module, this lesson focuses on the connection path from the browser to the RSocket server over WebSocket: configuring the endpoint, initializing the JavaScript client, understanding the two-step handshake, sending routing metadata, securing the connection, and handling disconnections. WebSocket only solves the transport path; Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel are still handled by RSocket.

## 1. Connection Architecture from the Browser

WebSocket creates a bidirectional connection over HTTP(S). After the HTTP handshake succeeds, the connection is upgraded and both sides exchange WebSocket frames. When using RSocket over WebSocket, binary RSocket frames are carried inside WebSocket frames. The data is not a custom JSON-over-WebSocket protocol.

```mermaid
sequenceDiagram
    participant B as Browser JavaScript
    participant W as WebSocket endpoint
    participant R as RSocket server
    B->>W: HTTP Upgrade / WebSocket handshake
    W-->>B: 101 Switching Protocols
    B->>R: RSocket SETUP inside WebSocket frame
    R-->>B: SETUP response / setup error
    B->>R: Request payload + route metadata
    R-->>B: Response or stream payload
```

There are two distinct stages:

1. **WebSocket handshake:** the browser opens a `ws://` or `wss://` URL; the server accepts upgrading the HTTP connection to WebSocket. HTTP status `101 Switching Protocols` confirms this stage.
2. **RSocket setup:** once WebSocket is established, the client sends a `SETUP` frame containing parameters such as keep-alive interval, lifetime, and MIME types for data/metadata. The RSocket server processes the setup before it can accept RSocket interactions.

Therefore, seeing WebSocket status `101` in DevTools is not enough to conclude that RSocket is ready. If the SETUP frame is invalid or the two sides disagree on configuration, the RSocket connection can still fail after WebSocket has opened.

## 2. Configuring an RSocket Server with WebSocket

In a Spring Boot application, you can configure the RSocket server to use the WebSocket transport and map the endpoint to an HTTP path. The example below uses web port `8080` and path `/rsocket`:

```yaml
server:
  port: 8080

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

The application needs the RSocket dependency and a web server supporting WebSocket, such as `spring-boot-starter-rsocket` together with `spring-boot-starter-webflux` in an appropriate Spring Boot setup. Use versions from the same compatible Spring Boot and Spring Framework release line.

An RSocket handler can continue using `@MessageMapping` just as when deployed with other transports:

```java
@Controller
public class OrderRSocketController {

    private final OrderService orderService;

    public OrderRSocketController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(OrderQuery query) {
        return orderService.find(query.id());
    }
}
```

`mapping-path` specifies the WebSocket URL path, while `@MessageMapping("orders.find")` specifies the route inside the RSocket protocol. These are two different routing layers: `/rsocket` gets the browser to the right endpoint; `orders.find` selects the business handler after RSocket setup completes.

When deploying behind a reverse proxy, forward the WebSocket path accurately to the application and allow HTTP Upgrade. The application's HTTP port and the public port may differ if the proxy performs TLS termination or port mapping. Check the actual configuration so the URL called by the browser matches the public endpoint.

## 3. Creating an RSocket Client in the Browser

In JavaScript, RSocket JS packages can be used. Install the corresponding client packages in the frontend application:

```bash
npm install rsocket-core rsocket-websocket-client
```

The following example initializes a client, configures serializers, and opens a WebSocket connection to the RSocket endpoint:

```javascript
import {
  RSocketClient,
  JsonSerializer,
  IdentitySerializer,
} from "rsocket-core";
import { WebsocketClientTransport } from "rsocket-websocket-client";

const client = new RSocketClient({
  serializers: {
    data: JsonSerializer,
    metadata: IdentitySerializer,
  },
  setup: {
    keepAlive: 30_000,
    lifetime: 90_000,
    dataMimeType: "application/json",
    metadataMimeType: "message/x.rsocket.composite-metadata.v0",
  },
  transport: new WebsocketClientTransport({
    url: "wss://api.example.com/rsocket",
  }),
});

let socket;

client.connect().subscribe({
  onComplete: (connectedSocket) => {
    socket = connectedSocket;
    console.info("RSocket setup completed");
  },
  onError: (error) => {
    console.error("Cannot establish RSocket connection", error);
  },
});

function closeRSocket() {
  socket?.close();
  socket = undefined;
}
```

The values in the example mean the following:

- `WebsocketClientTransport` creates a transport built on the browser's WebSocket API and connects to the endpoint URL.
- `keepAlive` is the interval at which the client expects to send keep-alives; `lifetime` is the maximum duration the client accepts without receiving a keep-alive before considering the connection expired. These values are in milliseconds.
- `dataMimeType` declares how business payloads are interpreted. The example uses JSON so both sides can serialize objects.
- `metadataMimeType` declares the metadata format. The example chooses composite metadata so routing metadata can be carried alongside other metadata.
- `JsonSerializer` and `IdentitySerializer` must be compatible with the serializers and MIME types used by the server. If the server uses different formats, both sides must align.

`onComplete` here means the client has finished establishing the RSocket connection and can use the socket for interactions. After this step, the client can invoke APIs such as `requestResponse`, `fireAndForget`, `requestStream`, or `requestChannel`. When calling a Spring handler via route, the payload must contain routing metadata in a format the server understands; specifying `/rsocket` in the URL alone is not enough to select `@MessageMapping`.

The example above illustrates opening the connection. In a real application, manage the socket according to the lifecycle of the frontend application or service, avoiding creating a new connection on every component render. When a component or login session ends, cancel active subscriptions and close the socket when nothing else uses it.

## 4. WebSocket URL, Origin, and Deployment Environment

Two common URL forms are:

| URL | Purpose |
|---|---|
| `ws://localhost:8080/rsocket` | Unencrypted local development |
| `wss://api.example.com/rsocket` | Production connection over TLS |

If a web page is loaded over HTTPS, browsers typically block unencrypted `ws://` WebSocket connections as mixed content. Therefore, production should use `wss://`; the TLS certificate must be valid for the public hostname.

When frontend and backend have different origins, the server must inspect the `Origin` header during the WebSocket handshake and only accept allowed frontend origins. Origin checking for WebSocket must be configured at the corresponding endpoint or server/proxy layer. Do not allow all origins just to avoid connection errors. The WebSocket handshake does not operate identically to a regular `fetch` request, so existing HTTP CORS configuration does not automatically replace a WebSocket origin check policy.

With a reverse proxy or ingress, ensure:

- The public path `/rsocket` is forwarded to the application's WebSocket endpoint.
- The proxy supports HTTP/1.1 Upgrade and forwards both `Upgrade` and `Connection` headers.
- Idle timeout is not shorter than the application's keep-alive policy; if the proxy closes idle connections, adjust timeout and keep-alive accordingly.
- TLS terminates at the right layer and the browser uses `wss://` in production.
- Frame size limits, send rate, and connection counts match the expected load.

## 5. Metadata and Routing to Handlers

In RSocket, a payload can consist of data and metadata. With Spring RSocket, routing metadata is used to map messages to `@MessageMapping` methods. For example, a handler `@MessageMapping("orders.find")` expects to receive the `orders.find` route from the client.

With a JavaScript client, route metadata must be encoded in RSocket routing metadata format and be compatible with the `metadataMimeType` declared during setup. If the application uses composite metadata, the route is a metadata entry inside that composite. Do not send an arbitrary route string as raw metadata bytes and assume Spring will understand it automatically; encoding must be agreed upon between the client library and server.

Data and metadata serve distinct purposes:

- **Data** contains business content, such as `OrderQuery`.
- **Metadata** describes how to process the payload, such as route, authentication, or tracing context.

Do not embed routes, tokens, or control information into JSON data simply because a JSON serializer is already configured. Separating data and metadata helps both sides preserve the protocol contract and makes evolution easier.

## 6. Security When Connecting from a Browser

WebSocket does not inherently provide business-layer user authentication. The application must define how to authenticate the handshake or RSocket interactions, then enforce permissions on each protected route.

Key points to keep in mind:

- Use `wss://` to encrypt data in transit.
- Validate `Origin` and restrict allowed connecting origins. Origin checks reduce the risk of an untrusted website opening a connection on behalf of a logged-in user.
- Browsers do not allow passing arbitrary HTTP headers in a `new WebSocket(url)` call. If an access token is needed, use metadata mechanisms at RSocket setup or request metadata supported by both client and server, or use a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` policies.
- Avoid putting bearer tokens or secrets in the query string of the WebSocket URL because URLs can appear in logs, monitoring tools, and diagnostic histories.
- Authenticate and authorize per route. Opening a WebSocket does not mean the user is allowed to invoke every feature.
- Do not log tokens, personal data, or sensitive payloads in frame logs in production.

If using cookies for login sessions, verify browser cookie policies when frontend and backend are cross-site, including `SameSite`, `Secure`, domain, and third-party cookie policies. If using authentication metadata, both sides must agree on the MIME type, encoding, and when metadata is sent. In particular, never trust client-supplied metadata before the server validates it.

## 7. Connection Loss, Socket Closure, and Reconnecting

WebSocket connections can close when users switch networks, a computer sleeps, a tab is suspended, a proxy times out, or a server deploys a new version. Frontend applications should maintain clear connection states, such as `connecting`, `connected`, `reconnecting`, and `closed`, so the UI accurately reflects realtime status.

When a connection drops, the recovery flow typically includes:

1. Detecting that the socket or RSocket interaction has errored/terminated.
2. Cancelling old subscriptions and releasing related resources.
3. Attempting to reconnect using a bounded strategy, applying exponential backoff and jitter to prevent many clients from reconnecting simultaneously.
4. After setup succeeds, re-subscribing to necessary streams and synchronizing current state with the server.
5. For operations that may be re-sent, using idempotency keys or event IDs to avoid executing business actions twice.

Reconnecting WebSocket only creates a new transport path. It does not automatically restore all previous RSocket streams. RSocket has a Resume mechanism, but it must be supported and configured on both client and server, and appropriate session state must be retained. Without Resume, the application must actively start new interactions and synchronize data from a known checkpoint, such as a sequence number or timestamp.

Do not automatically retry every interaction type in the same way. Read-only Request-Response calls can often be retried when appropriate; write commands require idempotency; Fire-and-Forget has no business response, so the client cannot infer whether the server processed it solely from a disconnection. Define clear retry behavior per business operation.

## 8. Testing and Debugging

When a browser cannot connect, check sequentially from outer layers inward:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Cannot create WebSocket | Wrong URL, DNS, TLS, or network | Check URL, certificate, and the Network tab |
| HTTP `404` | Wrong `mapping-path` or proxy route | Compare `/rsocket` across client, server, and proxy |
| HTTP `401` or `403` | Authentication policy or origin check rejected | Check session, token, origin allow list, and server logs |
| No `101 Switching Protocols` | Server/proxy does not accept Upgrade | Check WebSocket support and Upgrade/Connection headers |
| `101` received but RSocket setup fails | Incompatible SETUP, MIME type, or protocol config | Check RSocket client/server logs and setup parameters |
| Setup succeeds but handler not found | Missing or improperly encoded routing metadata | Check route and composite metadata |
| Connection closes after idle period | Mismatched keep-alive or proxy idle timeout | Compare `keepAlive`, `lifetime`, and proxy timeout |

In Chrome or Edge DevTools, open **Network**, filter by **WS**, and select the `/rsocket` endpoint to inspect the handshake and frames. Status `101` confirms WebSocket upgrade; continue inspecting frames and application logs to verify whether RSocket SETUP succeeded. When diagnosing, avoid sharing screenshots or logs containing tokens or user data.

## 9. When Should You Use WebSocket for RSocket?

WebSocket is the natural choice when the requester is a browser needing bidirectional communication with an RSocket service. A common architecture exposes the same RSocket business logic over multiple transports: native Java applications connect via TCP, while browsers connect via WebSocket. Handlers and interaction models can still be shared if protocol and security configurations are compatible.

| Context | Appropriate Deployment Approach |
|---|---|
| Browser application needing realtime | RSocket over WebSocket (`wss://` in production) |
| Java services communicating internally over TCP | RSocket TCP if infrastructure allows |
| Web UI and API on different origins | WebSocket with origin allow list, TLS, and proper authentication |
| Network with reverse proxy/ingress | Explicitly configure Upgrade, path, and idle timeout |

When designing, treat WebSocket as the transport that carries RSocket frames across the network for browsers. Endpoint path, RSocket setup, MIME types, routing metadata, and security policies must match on both sides. When these pieces are configured consistently, the frontend can leverage RSocket's full reactive interaction models without inventing a custom realtime protocol.
