# WebSocket Environment Constraints, Proxies, and Origin Policies

When bringing RSocket to the browser, WebSocket is typically the right transport because JavaScript in a browser cannot open arbitrary TCP sockets. However, WebSocket connections are subject to constraints of the Browser WebSocket API, page security policies, cookies, reverse proxies, and load balancers. A connection that runs fine in a native Java application may fail in a browser or after deployment behind an ingress.

In the `INTEGRATION_REALTIME_RSOCKET` module, RSocket retains all four interaction models—Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel—when running over WebSocket. What must be designed specifically are the HTTP Upgrade handshake, authentication and `Origin` validation, TLS, proxy timeouts, browser buffer limits, and long-lived connection lifecycles. This article explains those constraints and how to test them in real environments.

## 1. How Does a Browser Connect to RSocket over WebSocket?

JavaScript in a browser cannot use the WebSocket API to create raw TCP sockets to an arbitrary host/port. The browser provides the WebSocket API to open a bidirectional connection via HTTP Upgrade; once the handshake succeeds, both sides exchange WebSocket frames. The RSocket JavaScript client wraps RSocket frames inside WebSocket messages.

```text
Browser application
       |
       | RSocket JS client
       v
Browser WebSocket API
       |
       | HTTP/1.1 Upgrade or infrastructure-supported WebSocket mechanism
       v
Reverse proxy / ingress / load balancer
       |
       v
RSocket server WebSocket endpoint
       |
       v
RSocket protocol and Spring message handlers
```

Once the connection is established, RSocket routes, payloads, metadata, stream IDs, and backpressure still operate according to the RSocket protocol. WebSocket is strictly the transport layer. For example, Request-Channel still has bidirectional payload streams; switching from TCP to WebSocket does not turn a channel into an ordinary HTTP request-response.

## 2. Limitations of the Browser WebSocket API

The Browser WebSocket API is designed for web pages, so several capabilities commonly available to Java/native clients are not exposed to JavaScript:

- There is no API to arbitrarily add HTTP handshake headers such as `Authorization` to `new WebSocket(...)`.
- JavaScript cannot choose or control low-level TCP sockets, proxy tunnels, or TLS sockets directly.
- JavaScript cannot send WebSocket Ping control frames or read Pong frames directly; the browser manages control frames itself.
- The API does not provide receive-side backpressure like `Subscription.request(n)`; message events can keep queuing when the application processes slowly.
- `WebSocket.send()` enqueues data into the browser's send buffer; `bufferedAmount` reports bytes waiting to be sent, not confirmation that the server received them.
- When a handshake fails, JavaScript typically receives only a generic error/close event and cannot read full HTTP status codes and response bodies like a standard HTTP client.

Therefore, do not copy a Java client's configuration verbatim into the browser. In particular, sending a bearer token in a custom `Authorization` header cannot be used directly with the Browser WebSocket API.

### 2.1. Monitoring the browser send queue

`bufferedAmount` lets the application know how much data has been handed to WebSocket without yet being transmitted by the browser. You can set a high-water mark and pause the producer when the queue grows large:

```javascript
const socket = new WebSocket("wss://api.example.com/rsocket");
socket.binaryType = "arraybuffer";

const HIGH_WATER_BYTES = 1024 * 1024;

function canSendMore() {
  return socket.readyState === WebSocket.OPEN
    && socket.bufferedAmount < HIGH_WATER_BYTES;
}

function publishBinaryFrame(frame) {
  if (!canSendMore()) {
    return false; // producer should wait or apply throttling policy
  }

  socket.send(frame);
  return true;
}
```

This example illustrates queue management on a raw WebSocket; in an RSocket application, the RSocket JS client manages frame encoding and transmission. Do not call `socket.send()` directly to inject arbitrary frames into a connection owned by the RSocket client. Applications should throttle producers via the RSocket client API, monitor buffers if the library exposes them, and bound business queues.

`bufferedAmount` is not the number of bytes received or processed by the server. When a socket closes, queued data may never be sent; therefore, idempotency and reconciliation mechanisms remain necessary for critical commands.

### 2.2. Backpressure when receiving data

The Browser WebSocket API emits message events and offers no per-item receive demand. RSocket has protocol-level flow control, yet the WebSocket/browser layer can still accumulate messages in queues if JavaScript processes slowly or a tab is suspended in the background.

For high-rate feeds:

- Limit emission rates from the server and use `REQUEST_N` appropriate to consumption capacity.
- Avoid decoding or rendering every message directly on the main thread when processing is heavy.
- Coalesce UI updates per animation frame or in small batches.
- Bound application-side buffers and define explicit overflow behavior: drop old state, keep latest, slow down, or cancel the subscription.
- Never apply a drop policy to commands or events that must all be processed.

RSocket demand regulates payload counts at the protocol layer; it does not automatically replace memory limits of the browser, JavaScript runtime, or WebSocket library.

## 3. HTTPS Pages Must Use WSS

A web page loaded over HTTPS is typically disallowed from opening an unencrypted `ws://` WebSocket connection because that constitutes mixed content. When a page runs over HTTPS, use `wss://` to encrypt the WebSocket with TLS.

```javascript
// HTTPS page: use WSS
const endpoint = "wss://api.example.com/rsocket";

// Do not use on production HTTPS pages:
// const endpoint = "ws://api.example.com/rsocket";
```

When deploying WSS, verify:

- The TLS certificate is unexpired, matches the hostname, and has a chain trusted by browsers.
- The reverse proxy has proper TLS/SNI configuration for the public hostname.
- Browsers can reach the public port, typically `443`.
- The proxy forwards the WebSocket connection to the backend over the appropriate internal scheme/port.
- If TLS terminates at the proxy, the proxy → backend segment is also protected according to the infrastructure's trust model.

Never disable certificate verification in production to work around handshake errors. Fix the certificate, hostname, trust chain, or proxy TLS configuration.

## 4. Content Security Policy

Even when the WebSocket endpoint is valid and TLS is configured properly, the page's Content Security Policy (CSP) can still block the connection. The `connect-src` directive controls which destinations a page may connect to using APIs such as `fetch`, `XMLHttpRequest`, EventSource, and WebSocket.

Example CSP allowing connections to the same-origin API and realtime endpoint:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.com wss://api.example.com;
```

In production configurations, `connect-src` must include the exact WebSocket origin used by the browser. Avoid broadening it to a wildcard without explicit justification. When CSP blocks a connection, the browser console typically logs a policy violation; this is a page-side policy issue, not necessarily an RSocket server error.

Beyond CSP, check sandboxed iframes, browser extensions/privacy settings, and corporate network policies. These layers can restrict WebSockets even when the server is healthy.

## 5. What Is Origin and Why Must the Server Check It?

When a browser opens a WebSocket, it sends an `Origin` header identifying the origin of the page initiating the connection—including scheme, host, and port when non-default. Example:

```http
GET /rsocket HTTP/1.1
Host: api.example.com
Upgrade: websocket
Connection: Upgrade
Origin: https://app.example.com
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: ...
```

Origin helps the server decide which pages are allowed to connect to the endpoint. If a malicious website tricks a user's browser into opening a WebSocket to an internal service while the browser automatically attaches session cookies, an attacker can perform Cross-Site WebSocket Hijacking (CSWSH) unless the server validates Origin and enforces proper authentication.

### 5.1. Origin is not an authentication mechanism

`Origin` indicates which page initiated the connection; it does not prove who the user is. Non-browser clients can construct or spoof the Origin header. Therefore:

- Use an Origin allowlist to restrict which browser websites may connect.
- Use authentication to establish the principal.
- Use authorization to check whether the principal may invoke a route/resource.
- Do not treat a valid Origin as proof that the user is logged in.
- Do not treat a missing Origin as trustworthy; define explicit policies for native clients versus browser clients.

### 5.2. Use an exact allowlist

The server should match origins against an explicit configured list, such as:

```text
https://app.example.com
https://admin.example.com
https://staging.example.com
```

When matching, check scheme, hostname, and port. `https://app.example.com` is distinct from `http://app.example.com`, `https://app.example.com:8443`, and `https://evil-example.com`. Never use substring checks like `endsWith("example.com")` without checking hostname boundaries; that would mistakenly accept `notexample.com`.

Do not echo back every incoming Origin as allowed. Do not use wildcards for cookie-authenticated endpoints. For `Origin: null` (which can occur in certain sandboxed/opaque origin contexts), reject by default unless there is an explicitly evaluated and controlled use case.

### 5.3. WebSocket does not use CORS like fetch

The WebSocket handshake does not follow the same CORS preflight flow as `fetch()` or `XMLHttpRequest`. The browser sends `Origin`, yet returning `Access-Control-Allow-Origin` from the server does not replace Origin validation at the WebSocket endpoint.

Therefore, configuring CORS for REST APIs alone is insufficient to protect WebSockets. Configure dedicated Origin validation on the WebSocket server or reverse proxy before accepting Upgrade. If using Spring, verify the Origin validation mechanism of the specific WebSocket/RSocket endpoint running; do not assume a standard HTTP CORS filter automatically protects every WebSocket path.

## 6. Authenticating When the Browser Cannot Send Custom Authorization Headers

The Browser WebSocket API does not allow JavaScript to arbitrarily add an `Authorization` header to the handshake. Several common options exist, each with its own constraints.

### 6.1. Secure cookies

If the browser and endpoint have a compatible domain/site relationship, cookies may be sent automatically by the browser during the WebSocket handshake per cookie rules. Session cookies should have appropriate attributes:

- `Secure` so they are transmitted only over encrypted connections.
- `HttpOnly` so JavaScript cannot read the cookie directly.
- `SameSite` matched to the application's same-site/cross-site model.
- `Domain` and `Path` scoped as narrowly as possible.

Automatic cookie transmission raises the need for CSWSH defenses. The server must validate Origin, authenticate the cookie, and enforce authorization after connecting. `SameSite` is an extra defense layer; it does not replace Origin validation or proper CSRF protections.

### 6.2. Credentials in RSocket SETUP metadata

Another option is to complete the WebSocket handshake first, then send authentication credentials in RSocket SETUP metadata. The RSocket server validates SETUP before allowing business requests to proceed.

```text
Browser                     WebSocket endpoint             RSocket server
   |                                |                             |
   |---- HTTP Upgrade ------------>|                             |
   |<--- 101 Switching Protocols --|                             |
   |                                |                             |
   |---- RSocket SETUP + auth metadata -------------------------->|
   |<--- SETUP response / error ----------------------------------|
   |                                |                             |
   |---- request frames after setup succeeds -------------------->|
```

Credentials in SETUP metadata are not HTTP handshake headers. The RSocket JavaScript client must support encoding authentication metadata matching the server. Send tokens only over WSS; the server must validate tokens and never log raw metadata. Limit resources and time allowed for unauthenticated WebSocket connections to prevent clients from opening many sockets without sending a valid SETUP.

### 6.3. Tokens in query strings: avoid if possible

Some systems put tokens in the URL query because browsers allow passing a URL when constructing a WebSocket. This risks leakage via proxy access logs, server logs, APM tools, URL history, or diagnostic tools. Tokens in URLs can also be copied into support tickets and telemetry.

Prefer secure cookies or authentication metadata in RSocket SETUP. If the architecture forces query tokens, tokens must be short-lived, single-use, restricted in audience and scope, stripped from logs, and protected against replay. Never put long-lived access tokens in URLs.

### 6.4. Sec-WebSocket-Protocol is not a secret carrier

Browsers allow specifying subprotocols in the second parameter of `new WebSocket(url, protocols)`. Subprotocols are meant for negotiating the application protocol, not for carrying bearer tokens or passwords. This value appears in the handshake and can be captured by proxies and logs.

## 7. Reverse Proxies Must Support WebSocket Upgrade

WebSockets typically start with HTTP Upgrade. The reverse proxy must forward the upgrade request properly and keep the bidirectional connection open once the server accepts it. Over HTTP/1.1, a successful handshake usually returns `101 Switching Protocols`.

Key requirements:

- Support `Upgrade: websocket` and `Connection: Upgrade`.
- Use an appropriate HTTP version on the proxy → backend hop; many common setups use HTTP/1.1.
- Forward `Host` and `Origin` properly according to security policy.
- Preserve `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, and required negotiation headers.
- Forward the exact path, such as `/rsocket`, without unexpectedly rewriting it to a different path.
- Do not close the connection merely because the initial HTTP request returned `101`; the tunnel must stay open until one side closes or an intentional timeout triggers.
- Configure read/write timeouts long enough for realtime connections and establish graceful drain policies.

### 7.1. Nginx configuration example

Illustrative configuration snippet for a WebSocket endpoint:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name api.example.com;

    location /rsocket {
        proxy_pass http://rsocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
}
```

This is a baseline example; adjust upstream, TLS, Origin validation, path, and timeouts for your environment. `proxy_read_timeout`/`proxy_send_timeout` are proxy limits; long values do not replace heartbeats and idle connection management. Do not treat the snippet above as a complete security policy without adding Origin checks and authentication.

### 7.2. Proxies and load balancers can close idle sockets

WebSockets are long-lived connections. A proxy, NAT, or load balancer may close a connection if no data flows for a period of time. When that happens, the client may receive a close/error event even though the RSocket server is still healthy.

Coordinate:

- RSocket KEEPALIVE interval / Max Lifetime.
- Application-layer heartbeats if the browser client requires separate signals.
- Idle timeouts of reverse proxies, ingresses, load balancers, and NATs.
- Client timeout and reconnect policies.

RSocket KEEPALIVE is an RSocket protocol frame carried inside a WebSocket message. It is distinct from WebSocket Ping/Pong control frames. Browser JavaScript cannot emit Ping control frames manually, though the browser manages control frame responses according to its WebSocket implementation. Verify that the RSocket JS client sends KEEPALIVE regularly and that the proxy treats that traffic as activity. Choose a KEEPALIVE interval shorter than infrastructure idle timeouts with reasonable headroom.

## 8. Path, Origin, and Route Are Three Different Concepts

When deploying behind a proxy, distinguish these three addressing layers:

| Element | Example | Role |
|---|---|---|
| WebSocket URL/path | `wss://api.example.com/rsocket` | Selects the WebSocket endpoint via HTTP Upgrade. |
| Origin | `https://app.example.com` | Identifies the browser page initiating the connection so the server can apply an allowlist. |
| RSocket route | `devices.status.get` | Selects the message handler for each interaction after SETUP. |

Proxy path rewrites should not accidentally alter route metadata. The route lives in RSocket frames inside the WebSocket; it is not a URL path. Origin is likewise not the server address the client connects to.

## 9. Load Balancing and Session Affinity

A WebSocket connection is typically pinned to one backend instance for the lifetime of the socket. When a new connection opens, the load balancer may pick a different backend. If the server stores RSocket session state or Resume buffers in local memory, reconnecting to another node can cause Resume to fail.

Architectural options:

- Use session affinity/sticky routing to reconnect to the node holding session state, if infrastructure and routing mechanisms support it.
- Use a shared resume store or shared session state if the implementation supports it and consistency is verified.
- Accept creating a new session after disconnect and recover business state using snapshots, sequences/cursors, and idempotency.
- When deploying a new version, drain WebSocket connections gracefully over time; do not tear down a backend holding sessions before clients have a chance to reconnect or receive notice.

Sticky sessions do not guarantee Resume works if the process restarted or buffers expired. Conversely, if the application does not enable Resume and can safely start new sessions, affinity may be unnecessary. Choose based on your actual state-storage model.

## 10. Message Limits, Fragmentation, and Large Data

WebSocket messages may have size limits enforced by the browser, proxy, gateway, or server. RSocket can fragment payloads according to protocol configuration, yet every layer along the path must still permit the corresponding sizes.

Principles:

- Set payload limits on servers and gateways; do not allow unbounded messages.
- Test large payloads through the exact proxy and TLS termination setup used in production.
- Use streaming instead of sending one giant message whenever data can be delivered in parts.
- Do not assume the browser has enough memory to decode or hold many large binary messages simultaneously.
- For binary data, configure `binaryType` to match the client library; do not convert large payloads to Base64 unnecessarily.
- When receiving fast streams, bound pending items and release buffers according to the library's ownership contract.

## 11. Testing Origin, Proxies, and Real Browsers

Testing on localhost is not enough to prove a connection will work after deployment. Use a test matrix:

1. HTTPS page connecting to WSS with a valid certificate.
2. HTTPS page attempting to connect to `ws://`; verify browser blocks mixed content.
3. Origin on the allowlist; handshake succeeds.
4. Origin outside the allowlist or `Origin: null`; handshake is rejected per policy.
5. Two different websites sending cookies; verify cookie policy and Origin validation prevent CSWSH.
6. Expired cookie or invalid SETUP token; verify server rejects before permitting business routes.
7. CSP `connect-src` missing the endpoint; verify browser console logs a policy violation.
8. Proxy failing to forward Upgrade or using wrong path; verify handshake failure is surfaced properly.
9. Connection idle longer than proxy idle timeout; verify KEEPALIVE/heartbeat keeps it alive or client reconnects per policy.
10. Backend restart or load balancer routing to a different node; verify Resume or new-session recovery behaves as designed.
11. Slow subscriber with high-rate server; verify queues/buffers remain bounded.
12. Test on target browsers (Chrome, Firefox, Safari, and mobile browsers) plus corporate networks/VPNs if supported.

When troubleshooting errors, collect the handshake timestamp, URL path with sensitive query params stripped, normalized Origin, HTTP status/close code if provided by infrastructure, backend node, trace ID, and disconnect timestamp. Never log cookies, tokens, raw authentication metadata, or full query strings.

## 12. Common Pitfalls

- **Trying to set an Authorization header in browser WebSockets:** The Browser API does not support custom handshake headers; use secure cookies or auth metadata in RSocket SETUP.
- **Configuring only CORS:** WebSockets require dedicated Origin checks; CORS response headers do not replace an allowlist.
- **Trusting Origin as user identity:** Origin is not authentication and can be spoofed by native clients.
- **Allowing all Origins:** Can enable CSWSH when cookies are sent automatically.
- **Putting long-lived tokens in query parameters:** Tokens can appear in proxy/access logs and monitoring tools.
- **HTTPS page connecting to `ws://`:** Browsers block mixed content; use `wss://`.
- **Proxy missing Upgrade/Connection:** Handshake fails to upgrade into a WebSocket tunnel.
- **Proxy idle timeout too short:** Connections drop even though the server is healthy; align KEEPALIVE/heartbeats.
- **Unbounded browser buffers:** Slow tabs can accumulate messages and grow memory usage.
- **Assuming Resume works on any node after reconnect:** Session state may live only on the original node.

## 13. Deployment Checklist

- Use `wss://` for HTTPS pages and verify TLS certificate/hostname.
- CSP `connect-src` permits the exact WebSocket endpoint.
- Server validates Origin with an exact allowlist; never reflect arbitrary Origins.
- Origin validation, authentication, and authorization are distinct steps.
- Choose secure cookies or authentication metadata in SETUP; avoid long-lived query tokens.
- Reverse proxy forwards WebSocket Upgrade, path, and timeouts properly.
- KEEPALIVE/heartbeat aligns with proxy/NAT/load balancer idle timeouts.
- Bound payloads, send/receive buffers, and producer rates.
- Define reconnect/Resume policies and session affinity aligned with where session state lives.
- Test on real browsers, through real ingress, and with both allowed and disallowed Origins.
- Logs/traces exclude cookies, tokens, raw metadata, and sensitive query parameters.

## 14. Conclusion

Browsers access RSocket over WebSocket because JavaScript cannot open arbitrary TCP sockets and the Browser WebSocket API prohibits custom handshake headers. For HTTPS pages, use WSS; configure CSP `connect-src`; and authenticate using secure cookies or metadata in RSocket SETUP. The server must check Origin against an allowlist to mitigate CSWSH while performing authentication and authorization independently. Reverse proxies must support Upgrade, maintain long-lived connections, and use timeouts aligned with KEEPALIVE/heartbeats. Finally, bound buffers and payloads, account for load balancing, and test across real browsers and production-like infrastructure before shipping.
