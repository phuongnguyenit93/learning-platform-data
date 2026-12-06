# Choosing Browser-Side Libraries and Checking Version Compatibility

JavaScript running in a browser can use RSocket for bidirectional communication with a server, but it cannot open raw TCP sockets like a Node.js or Java application. Therefore, the practical choice for browsers is an RSocket JavaScript library paired with a WebSocket transport. When choosing a library, you must simultaneously check the version's API, browser bundling support, server transport, MIME types, and limitations of the WebSocket API.

An important point is that there is no official, comprehensive browser version matrix for every `rsocket-js` release. The project documentation confirms that the library targets browsers and Node.js, while runtime behavior on each browser depends on the WebSocket API, the chosen JavaScript packages, the JavaScript syntax produced by the build, and how the application manages connection lifecycle. Therefore, you should clearly define the product's minimum supported browsers and test on those exact versions.

## 1. RSocket Architecture in the Browser

The browser provides the WebSocket API, while RSocket is the application protocol running on top of the transport. The JavaScript client packs RSocket frames into binary WebSocket messages; the server decodes frames and processes interactions such as request-response, fire-and-forget, request-stream, or request-channel.

```text
Browser
  Web application
       |
       v
  rsocket-core
       |
       v
  rsocket-websocket-client
       |
       v
  Native WebSocket API
       |
       |  WSS / binary WebSocket messages
       v
  Reverse proxy / Load balancer
       |
       v
  Spring Boot WebFlux + RSocket
       |
       v
  @MessageMapping handlers
```

Each component has a distinct responsibility:

- `rsocket-core`: manages setup, payloads, stream IDs, interaction models, and protocol frames.
- `rsocket-websocket-client`: transfers RSocket frames over the WebSocket transport; in the browser, the library uses the built-in WebSocket API.
- `WebSocket`: opens a bidirectional connection via HTTP Upgrade and transfers binary messages between browser and server.
- Spring RSocket: accepts WebSocket connections, decodes RSocket frames, and dispatches requests to handlers.

Do not confuse WebSocket with RSocket. WebSocket only provides a bidirectional transport; routing, request-response, streams, channels, metadata, and flow control are RSocket features.

## 2. Choosing the Right Transport for the Browser

RSocket JavaScript has multiple transports, but browsers lack an arbitrary raw TCP API. Therefore:

| Transport package | Suitable environment | Choice for browser |
| --- | --- | --- |
| `rsocket-websocket-client` | Browsers and Node.js with a WebSocket implementation | Use for web apps |
| `rsocket-tcp-client` | Node.js or environments permitted to open TCP sockets | Do not use in browsers |
| Custom transport | Environments with dedicated network APIs | Use only when a compatible adapter is implemented and tested |

The `rsocket-js` documentation explicitly notes that `RSocketTCPClient` is not supported in browsers and recommends `RSocketWebsocketClient` for this environment. You cannot work around that limitation by changing the URL from `ws://` to `tcp://`; the browser sandbox does not expose raw TCP APIs to web page JavaScript.

If a web application needs to connect to a Java RSocket server, expose a WebSocket endpoint on the server and configure the client to use the matching URL, such as `wss://api.example.com/rsocket`.

## 3. Choosing an rsocket-js Version Line

`rsocket-js` has two API lines to distinguish:

| Line | Characteristics | Compatibility notes |
| --- | --- | --- |
| `0.x.x` | Legacy Flow API; existing browser guides use `RSocketClient` and `RSocketWebsocketClient` | 0.x examples apply only to packages in the same compatible API line |
| `1.0.0-alpha.x` | TypeScript rewrite with significant API changes | The project marks artifacts as unstable/preview and warns of breaking changes |

Client guides on rsocket.io currently state they apply to `0.x` and instruct not to use `1.0.0-alpha` packages when copying those examples. The TypeScript rewrite changed the API of existing packages, added packages such as `rsocket-messaging`, `rsocket-composite-metadata`, and `rsocket-adapter-rxjs`, and removed `rsocket-flowable` from the new branch.

At the time of writing, npm shows `0.0.29-alpha.0` under the `latest` tag for `rsocket-core` and `rsocket-websocket-client`, yet this is still a pre-release published in 2024. The new TypeScript branch is also in alpha status. The `latest` tag on npm does not imply a stable long-term-supported release.

Packages in the monorepo are published independently. When choosing versions:

1. Choose one API line (`0.x` or `1.0-alpha`) first.
2. Read the examples and changelog for that exact line.
3. Check the versions of `rsocket-core`, the transport, and any metadata/adapter packages used.
4. Pin exact versions in `package.json` and commit the lockfile.
5. Do not mix `rsocket-core` 0.x with 1.0-alpha transports or adapters just because the package names look similar.

Example installation for the 0.x API used in the browser guide:

```bash
npm install --save-exact \
  rsocket-core@0.0.29-alpha.0 \
  rsocket-websocket-client@0.0.29-alpha.0
```

This is an example of pinning published versions, not a recommendation that this alpha release suits every production application. Before shipping to production, evaluate maintenance status, known issues, dependency tree, security requirements, and upgradeability. If you choose the TypeScript alpha API, use the examples and package set for that branch instead of copying the 0.x code below.

## 4. Verifying That Packages Can Build for the Browser

Not every JavaScript package is designed for browsers. Some packages reference Node built-ins such as `net`, `Buffer`, or the `ws` module. Inspect entry points and the dependency graph before adding them to a web bundle.

For a browser client:

- Add only `rsocket-core` and `rsocket-websocket-client` if those are the required packages.
- Do not import `rsocket-tcp-client` into the web bundle.
- Do not add `ws` just to create WebSockets in the browser; browsers already have the global `WebSocket`.
- Do not polyfill Node TCP APIs to try running the TCP transport in the browser.
- Verify that the package build exposes ESM/CJS entry points compatible with your bundler and target browsers.
- Inspect the final bundle to ensure it contains no unnecessary Node shims or server-side packages.

The rsocket-js WebSocket client documentation notes that `wsCreator` is used in non-browser environments to supply a WebSocket implementation. Browsers already provide WebSocket natively, so you do not need to pass `wsCreator` in browser configurations.

## 5. Creating a WebSocket Client in the Browser

The example below uses the 0.x API per the official guide. `RSocketWebsocketClient` takes the endpoint URL; the browser provides the WebSocket implementation automatically.

```javascript
import {
  RSocketClient,
  JsonSerializer,
  IdentitySerializer,
  APPLICATION_JSON,
  MESSAGE_RSOCKET_COMPOSITE_METADATA,
  MESSAGE_RSOCKET_ROUTING,
  encodeRoute,
  encodeCompositeMetadata,
} from "rsocket-core";
import RSocketWebsocketClient from "rsocket-websocket-client";

export function createBrowserRSocketClient(endpoint) {
  const client = new RSocketClient({
    serializers: {
      data: JsonSerializer,
      // Composite metadata is already an encoded binary buffer.
      metadata: IdentitySerializer,
    },
    setup: {
      keepAlive: 30_000,
      lifetime: 90_000,
      dataMimeType: APPLICATION_JSON.string,
      metadataMimeType: MESSAGE_RSOCKET_COMPOSITE_METADATA.string,
    },
    transport: new RSocketWebsocketClient({
      url: endpoint,
    }),
  });

  return client;
}
```

Initializing a connection from a secure endpoint:

```javascript
const endpoint = new URL("/rsocket", window.location.href);
endpoint.protocol = endpoint.protocol === "https:" ? "wss:" : "ws:";

const client = createBrowserRSocketClient(endpoint.toString());
client.connect().subscribe({
  onComplete(rsocket) {
    console.log("RSocket setup completed");
    // Store rsocket in a service/provider for shared use across components.
  },
  onError(error) {
    console.error("RSocket connection failed", error);
  },
});
```

In the 0.x API, `connect()` returns a `Single<RSocket>` according to the library's Flow API. The application subscribes to the `Single` to receive the RSocket once setup finishes and handles connection errors according to that Flow API. Do not treat creating the `RSocketClient` object as an open connection; the transport is only opened when `connect()` is called.

The example uses `JsonSerializer` for data and `IdentitySerializer` for metadata. If the application passes `String` or binary directly, you can use an identity serializer for data and declare the matching `dataMimeType`. Metadata must also be encoded according to its MIME type; when using standard Spring routing metadata, use `encodeCompositeMetadata` together with `encodeRoute` as shown next rather than placing the route inside JSON data.

## 6. Sending Requests to Spring RSocket

Once connected, the RSocket client exposes interaction APIs such as `requestResponse`, `fireAndForget`, `requestStream`, and `requestChannel`. In the 0.x API, `requestResponse` returns a `Single`, while `requestStream` returns a `Flowable`; the subscriber must subscribe and request demand to receive items.

Example creating routing metadata with the 0.x API of `rsocket-core`:

```javascript
const routeMetadata = encodeCompositeMetadata([
  [MESSAGE_RSOCKET_ROUTING, encodeRoute("orders.find")],
]);

const payload = {
  data: { orderId: "ORD-2026-018" },
  metadata: routeMetadata,
};

rsocket.requestResponse(payload).subscribe({
  onComplete(response) {
    renderOrder(response.data);
  },
  onError(error) {
    showRequestError(error);
  },
});
```

`encodeRoute` creates a routing entry under the `message/x.rsocket.routing.v0` extension; `encodeCompositeMetadata` wraps the entry into binary composite metadata. `IdentitySerializer` preserves the encoded buffer as-is. Do not send a plain route string in `metadata` when the server expects binary composite metadata.

For request-stream, the client must manage demand:

```javascript
const stream = rsocket.requestStream({
  data: { deviceId: "sensor-014" },
  metadata: encodeCompositeMetadata([
    [MESSAGE_RSOCKET_ROUTING, encodeRoute("sensors.live")],
  ]),
});

let subscription;
stream.subscribe({
  onSubscribe(currentSubscription) {
    subscription = currentSubscription;
    subscription.request(16);
  },
  onNext(reading) {
    renderReading(reading);
    // Request more once the UI has processed enough items.
    subscription.request(1);
  },
  onError(error) {
    showConnectionError(error);
  },
  onComplete() {
    markStreamComplete();
  },
});
```

This follows the `Flowable` 0.x subscriber contract. In production code, keep the subscription reference in the proper scope to avoid requesting demand after cancellation or stream completion.

## 7. Configuring Spring Boot to Expose a WebSocket Endpoint

Spring Boot supports exposing RSocket over WebSocket from a WebFlux application. Example configuration:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

Then the browser can connect to `wss://api.example.com/rsocket` once the application is deployed behind proper TLS termination.

Important condition: attaching the RSocket WebSocket transport to the web server is supported by Spring Boot for reactive WebFlux and Reactor Netty applications. If running a standalone RSocket server, configure `spring.rsocket.server.port` to start a separate embedded server and configure the WebSocket endpoint on that transport.

Server-side handler example:

```java
@Controller
public class BrowserController {

    @MessageMapping("orders.find")
    public Mono<OrderView> find(FindOrder command) {
        return orderService.find(command.orderId());
    }

    @MessageMapping("sensors.live")
    public Flux<SensorReading> live(SensorQuery query) {
        return sensorService.stream(query.deviceId());
    }
}
```

Client and server must agree on routes, data MIME type, metadata MIME type, payload structure, and protocol version. A successful WebSocket handshake only proves the transport upgraded; RSocket `SETUP` must still be sent and accepted before interactions work.

## 8. Browser Compatibility: Which APIs Are Required?

The RSocket JS browser client relies on the WebSocket API and JavaScript primitives for handling binary data. The WebSocket API is marked Baseline/Widely available on MDN and has been present across major browsers for many years. `WebSocket.binaryType` allows receiving binary messages as `ArrayBuffer` instead of `Blob` and is also widely supported.

However, the rsocket-js documentation does not provide a minimum version table for Chrome, Edge, Firefox, Safari, or mobile browsers. Therefore, the table below is a recommended testing matrix for applications, not an official library support guarantee:

| Browser / runtime | Primary checks | Notes |
| --- | --- | --- |
| Chrome desktop | WebSocket binary, TLS, reconnect, request-stream | Test current version and lowest product-supported version |
| Edge desktop | Handshake, binary frames, proxy and enterprise policies | Test corporate proxy/VPN environments |
| Firefox desktop | WebSocket lifecycle, binary payloads, stream cancel | Test handling when tabs sleep or networks change |
| Safari macOS | WSS, binary messages, reconnect, page lifecycle | Test idle timeout and sleep/wake |
| Safari on iOS/iPadOS | Background/foreground, Wi-Fi/mobile switch, reconnect | Mobile browsers may suspend tabs and timers |
| Chrome Android | WSS, cellular network, background tabs, reconnect | Test on real devices with poor networks |
| Firefox Android / Samsung Internet | WebSocket and bundle compatibility | Run smoke tests on browsers in the support policy |
| WebView / embedded browsers | WebSocket API, TLS trust, proxy, and cookie policies | Must test against the WebView version shipped by the app |

Document the product's minimum supported browser versions in release notes. Do not infer a browser minimum solely from `WebSocket` support; bundler targets, JavaScript syntax, dependencies, and other browser features can raise the minimum version.

In the `rsocket-core` 0.x source code, there is a specific warning that Internet Explorer and legacy Microsoft Edge may have unstable WebSockets if `keepAlive` exceeds 30 seconds. The example above uses 30 seconds. If your product still supports these legacy browsers, verify the warning in the exact package version and re-measure proxy/server timeouts; do not apply the Edge Legacy warning to modern Chromium-based Edge versions.

## 9. Checking Binary WebSocket and the WebSocket API

Browsers receive binary WebSocket messages as `Blob` by default or as `ArrayBuffer` when `binaryType` is configured accordingly. The RSocket transport must handle binary frames properly. Never arbitrarily convert frames to UTF-8 text because RSocket is a binary protocol.

You can check basic capabilities before creating a client:

```javascript
export function hasBrowserWebSocketSupport() {
  return typeof window !== "undefined" &&
    typeof window.WebSocket === "function" &&
    typeof window.ArrayBuffer === "function";
}
```

If you need to verify the handshake in a test environment, you can create a raw WebSocket:

```javascript
const socket = new WebSocket("wss://api.example.com/rsocket");
socket.binaryType = "arraybuffer";

socket.addEventListener("open", () => {
  console.log("WebSocket handshake succeeded");
  socket.close();
});

socket.addEventListener("error", () => {
  console.error("WebSocket handshake failed");
});
```

This check only verifies the WebSocket handshake. It does not send RSocket `SETUP`, nor does it check MIME types, routes, or interactions. To test end-to-end, use `RSocketClient` and wait for the RSocket connection to be established.

## 10. HTTPS, WSS, and Content Security Policy

If the web page is loaded over HTTPS, use `wss://` for WebSocket. A `ws://` connection from a secure page may be blocked by the browser as mixed content.

If the application has a Content Security Policy, the `connect-src` directive must allow the WebSocket endpoint:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self' wss://api.example.com
```

Do not test only in local development over `ws://localhost`. Staging and production environments need valid TLS certificates, matching hostnames, proxies allowing HTTP Upgrade, and WebSocket routes forwarded to the right server.

A reverse proxy/load balancer needs to:

- Support WebSocket Upgrade and keep bidirectional connections open.
- Forward binary messages without modifying their contents.
- Have an idle timeout compatible with RSocket keepalive.
- Avoid buffering entire response streams in ways that add latency.
- Have frame/message size limits appropriate for large payloads.
- Allow configuring connection count limits and connection lifetimes.

## 11. CORS, Origin, and Browser Authentication

The WebSocket handshake does not use the same CORS/preflight mechanism as ordinary `fetch`. The browser sends an `Origin` header in the handshake; the server must check the origin against an explicit allowlist. Do not treat `Access-Control-Allow-Origin` as a substitute for Origin checks on the WebSocket handshake.

`Origin` helps protect against Cross-Site WebSocket Hijacking when the browser automatically sends session cookies, but it is not authentication. Non-browser clients can spoof Origin. The server must still authenticate credentials and authorize requests.

The browser `WebSocket` constructor does not allow applications to arbitrarily add HTTP headers such as `Authorization` to the handshake. Therefore, RSocket browser clients commonly use:

- Session cookies sent automatically by the browser, with appropriate SameSite settings and strict Origin validation.
- Authentication metadata in RSocket `SETUP` to authenticate the identity bound to the connection.
- Authentication metadata per request to authenticate each interaction when a connection is shared.
- Short-lived, single-use connection tickets if verification is needed before accepting the WebSocket handshake.

Note the ordering: RSocket `SETUP` is only sent after the WebSocket handshake succeeds. If the server needs to authenticate before upgrading the WebSocket, you must use a handshake-layer mechanism (such as cookies or tickets) and still enforce RSocket authentication per application policy. Do not place long-lived access tokens in query strings because URLs can appear in logs, proxies, or monitoring tools.

## 12. Backpressure and Browser WebSocket Limitations

RSocket supports flow control via `REQUEST_N`, so request-stream and request-channel can regulate how many logical payloads a subscriber wants to receive. However, the standard browser WebSocket API does not provide backpressure for message events. If the server sends faster than JavaScript can process, the browser can accumulate messages in memory or overload the event loop.

Therefore, apply both layers:

1. **RSocket demand:** request only as many payloads as the application can process; call `request(n)` again after consuming them.
2. **Application queue:** bound queues in the UI/store/worker; when full, pause demand, drop droppable data, or cancel the stream according to policy.

For example, a dashboard that only needs the latest value can coalesce unrendered updates into one final value instead of storing every sample indefinitely. Conversely, a trading application must not arbitrarily drop events; it needs bounded buffers and server-side persistence if the client disconnects.

RSocket flow control does not magically give the browser WebSocket API backpressure. These are two separate layers and must be tested independently.

## 13. Keepalive, Reconnect, and Page Lifecycle

Browsers may move tabs to the background, suspend JavaScript timers, switch networks, or close connections when a device sleeps. Servers/proxies may also close idle connections. Applications need to manage the RSocket lifecycle alongside page and user session lifecycles.

Principles:

- Choose `keepAlive` and `lifetime` compatible with proxy/load balancer timeouts.
- Do not rely on browser timers as an accurate time source when tabs may be throttled.
- Handle `close`, `error`, and RSocket terminal errors; avoid unbounded reconnect loops.
- Use exponential backoff with jitter and cap consecutive attempts.
- On reconnect, create a new connection and re-perform SETUP/authentication; do not assume old streams resume automatically.
- If data position recovery is needed, use application-level sequences/cursors or durable subscriptions.
- Close the connection on user logout or session end; consider `pagehide` and SPA lifecycle hooks.

Do not create a new RSocket connection every time a UI component renders. Manage a single connection at an appropriate service/provider layer, share it across components, and close it at the right time.

## 14. Verifying Compatibility Between Client and Server

Both sides must be compatible across more layers than just sharing the same transport:

| Layer | Must match |
| --- | --- |
| RSocket protocol | Protocol version and extensions in use |
| Transport | Browser WebSocket client and server WebSocket endpoint |
| Data MIME type | JSON, CBOR, Protobuf, or binary per contract |
| Metadata MIME type | Composite metadata, routing metadata, and custom metadata |
| Route | Client-side route names and Spring `@MessageMapping` |
| Interaction | Request-response, FNF, stream, or channel supported by both sides |
| Flow control | How demand is requested, cancellation, and slow-consumer handling |
| Security | Authentication metadata, TLS, Origin policy, and authorization |
| Payload size | Frame/payload limits of client, server, and proxy |

The public RSocket implementations table (page updated 2024-10-13) distinguishes core protocol support, resumption, leasing, and RPC. Do not assume every implementation or every release supports all extensions. If an application depends on leasing, resumption, or a specific extension, verify it in the implementation matrix and run interoperability tests against the exact pinned versions.

The implementation matrix currently marks RSocket JS as supporting core protocol and resumption, but does not mark leasing. If a design relies on LEASE to throttle request counts, verify the matrix and the source of the exact release; do not infer support merely because an implementation supports basic interaction models.

## 15. Practical Browser Testing Matrix

Build a test matrix based on the product's support policy. At minimum, include:

| Test group | Chrome/Edge | Firefox | Safari/iOS | Android/WebView |
| --- | --- | --- | --- | --- |
| WebSocket handshake over WSS | ✓ | ✓ | ✓ | ✓ |
| RSocket SETUP and request-response | ✓ | ✓ | ✓ | ✓ |
| Large binary payloads/fragmentation | ✓ | ✓ | ✓ | ✓ |
| Request-stream and demand | ✓ | ✓ | ✓ | ✓ |
| Request-channel if used | ✓ | ✓ | ✓ | ✓ |
| Authentication metadata | ✓ | ✓ | ✓ | ✓ |
| Reconnect after offline/online | ✓ | ✓ | ✓ | ✓ |
| Tab background/foreground | ✓ | ✓ | ✓ | ✓ |
| Proxy/idle timeout | ✓ | ✓ | ✓ | ✓ |
| CSP and Origin allowlist | ✓ | ✓ | ✓ | ✓ |

An effective testing workflow:

1. Build the production bundle with the exact bundler and browser targets.
2. Open the page on each supported browser/device.
3. Verify the WSS handshake to the right path.
4. Verify RSocket SETUP succeeds and check data/metadata MIME types.
5. Call request-response to verify routing and codecs.
6. Open request-stream, control demand, and cancel the subscription.
7. Send large payloads to test fragmentation and message size limits.
8. Simulate network loss, switching from Wi-Fi to mobile data, sleep/wake, and reconnect.
9. Test expired tokens, logout, disallowed origins, and CSP rejections.
10. Observe memory, queue depth, connection count, and send/receive rates under load.

Do not run tests only on desktop Chrome and conclude compatibility across all browsers. Safari on iOS, WebViews, and enterprise browsers may have distinct network, lifecycle, or proxy behaviors.

## 16. Troubleshooting Common Errors

| Symptom | Possible cause | Investigation approach |
| --- | --- | --- |
| `WebSocket is not supported` or missing `net` module error | Bundle imported TCP transport or Node-only dependency | Remove `rsocket-tcp-client`, inspect dependency graph |
| Handshake 404 | Wrong `mapping-path` or reverse proxy path | Match client URL against Spring Boot mapping path |
| Handshake 400/403 | Origin policy, cookie, or proxy rejection | Inspect Upgrade request and Origin allowlist |
| HTTPS page cannot connect | Client uses `ws://` causing mixed content | Use `wss://` and valid TLS certificates |
| WebSocket opens but RSocket setup fails | Wrong MIME type, protocol version, setup metadata, or server transport | Inspect SETUP frame and server logs |
| Route not found | Route metadata not encoded in proper composite format | Check metadata MIME type and route encoder |
| JSON decode error | Mismatched serializer or data MIME type across sides | Check `JsonSerializer`, codec, and actual payload |
| Connection closes in background tab | Browser suspension or proxy idle timeout | Adjust keepalive and reconnect policy |
| UI lag or memory growth | Stream arrives faster than processing; WebSocket API lacks backpressure | Reduce demand, bound queue, and cancel when unneeded |
| Non-existent API imports | Mixed 0.x examples and 1.0-alpha packages | Check lockfile, package versions, and matching docs |

## 17. Library Selection and Release Checklist

- [ ] Identify minimum supported browsers and real devices in the support policy.
- [ ] Choose `rsocket-websocket-client` for browsers; do not use the TCP client.
- [ ] Choose one `rsocket-js` API line and follow documentation for that line.
- [ ] Pin exact versions for `rsocket-core`, WebSocket transport, and metadata/adapter packages.
- [ ] Do not mix the 0.x Flow API with the 1.0-alpha TypeScript API.
- [ ] Verify the bundle does not pull Node TCP modules or `ws` into the browser.
- [ ] Configure Spring Boot WebSocket mapping path to match the client URL.
- [ ] Use `wss://`, configure CSP `connect-src`, and enforce an Origin allowlist.
- [ ] Authenticate with cookies/tickets or RSocket metadata; do not rely solely on Origin.
- [ ] Agree on protocol, data MIME type, metadata MIME type, routes, and interaction models.
- [ ] Bound demand and application queues because the browser WebSocket API lacks backpressure.
- [ ] Test reconnect, background tabs, mobile networks, proxies, and large payloads.
- [ ] Evaluate maintenance status, dependencies, security issues, and upgrade path before production.

For browsers, the practical choice is RSocket JavaScript running over the WebSocket transport. Compatibility must be evaluated across browser APIs, library version lines, bundlers, Spring endpoints, and network/security policies. When the right package set is pinned, WSS is used, demand is bounded, and tests run on a real browser matrix, applications can leverage RSocket interaction models while keeping differences across desktop, mobile, and WebView under control.

## References

- [RSocket JS — Client guide](https://rsocket.io/guides/rsocket-js/client/)
- [RSocket JS — WebSocket client](https://rsocket.io/guides/rsocket-js/client/rsocket-websocket-client/)
- [RSocket JS — TCP client browser limitation](https://rsocket.io/guides/rsocket-js/client/rsocket-tcp-client/)
- [RSocket JS — GitHub repository and release status](https://github.com/rsocket/rsocket-js)
- [npm — `rsocket-core` versions](https://www.npmjs.com/package/rsocket-core)
- [npm — `rsocket-websocket-client` versions](https://www.npmjs.com/package/rsocket-websocket-client)
- [RSocket JS — Flowable and Single](https://rsocket.io/guides/rsocket-js/rsocket-flowable/)
- [RSocket implementations compatibility matrix](https://rsocket.io/about/implementations/)
- [Spring Boot — RSocket WebSocket server](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [MDN — WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API)
- [MDN — WebSocket binaryType](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/binaryType)
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
