# Handshake: establishing a WebSocket connection and verifying security

## 1. What is a WebSocket handshake?

A **WebSocket handshake** is the step that initiates a WebSocket connection. The browser sends a request to open a connection to the server, both sides negotiate switching from HTTP to the WebSocket protocol, confirm handshake parameters, and only begin exchanging frames once the handshake succeeds.

In browser applications, code typically creates a connection with:

~~~js
const socket = new WebSocket("wss://realtime.example.test/chat");
~~~

This call does not send a regular HTTP request to fetch JSON. The browser starts a WebSocket opening sequence, typically using HTTP/1.1 Upgrade or the Extended CONNECT mechanism when connecting over HTTP/2 or HTTP/3. After the handshake succeeds, the connection becomes a bidirectional channel that persists longer than a standard request/response.

The handshake is security-critical because this is when the server decides whether to allow a client to connect. The server must verify the endpoint, the page's origin, the session or authentication mechanism, requested subprotocols, and resource limits before allowing the client to use the channel.

This lesson belongs to the **WebSocket** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between browsers, origins, cookies, and web applications; studying Same-Origin Policy, CORS, XSS, CSRF, CSP, Trusted Types, and security headers. This lesson focuses on the handshake: request/response structure, HTTP Upgrade, WebSocket key/accept, Origin validation, subprotocols, extensions, WSS/TLS, cookie authentication, Cross-Site WebSocket Hijacking, and how to inspect handshakes in practice.

### Learning objectives

After this lesson, learners will be able to:

1. Describe the process of opening a WebSocket from a browser to a server.
2. Read HTTP/1.1 handshake requests and responses.
3. Explain the roles of Upgrade, Connection, Sec-WebSocket-Key, Sec-WebSocket-Version, and Sec-WebSocket-Accept.
4. Distinguish HTTP/1.1 Upgrade from HTTP/2 and HTTP/3 Extended CONNECT.
5. Understand the role of WSS, TLS, hostnames, and certificates.
6. Verify Origin on the server and distinguish Origin validation from authentication.
7. Distinguish the WebSocket handshake from CORS and preflight.
8. Understand cookies, SameSite, and the risk of Cross-Site WebSocket Hijacking.
9. Negotiate subprotocols and extensions securely.
10. Configure reverse proxies and timeouts for WebSocket connections.
11. Diagnose handshake failures using DevTools and server logs.
12. Build a verification checklist before deploying a WebSocket endpoint to production.

## 2. Connection opening flow

A WebSocket connection typically starts from a web page running in a browser:

~~~js
const socket = new WebSocket("wss://realtime.example.test/events");
~~~

At a high level, the steps are:

~~~mermaid
sequenceDiagram
    participant P as Web page
    participant B as Browser
    participant S as WebSocket server
    P->>B: new WebSocket(wss URL)
    B->>B: Check URL and browser policy
    B->>S: Opening handshake over TLS/HTTP
    S->>S: Validate handshake, Origin, and auth
    alt Handshake valid
        S-->>B: Accept and negotiate protocol
        B->>P: Dispatch open event
        P->>S: Send WebSocket message
        S-->>P: Send WebSocket message
    else Handshake rejected
        S-->>B: HTTP error or connection refused
        B->>P: Dispatch error/close per outcome
    end
~~~

The browser hides many details of the opening handshake from JavaScript. The application creates a WebSocket object, registers events, and receives connection state; the browser builds the handshake-specific headers itself.

### 2.1. Handshake occurs before any WebSocket message

Before the handshake completes, the client and server are still communicating at the HTTP transport/handshake layer. Only after the upgrade succeeds do both sides exchange WebSocket frames.

Do not send application data such as chat messages or subscriptions before the socket emits `open`. If the handshake fails, message events cannot be used as though the connection were ready.

### 2.2. Handshake is not complete user authentication

A successful handshake proves both sides have established the WebSocket protocol via the corresponding mechanism. It does not prove the user is allowed to read every channel, room, or record.

The server must still authenticate identity, check authorization for each operation, and restrict which channels the current session may subscribe to.

## 3. ws:// and wss:// URLs

WebSocket uses two URL schemes:

| Scheme | Meaning | Typical transport |
| --- | --- | --- |
| ws:// | Unencrypted WebSocket at the transport layer | HTTP/1.1 Upgrade over non-TLS connection or Extended CONNECT over non-TLS HTTP if supported by the environment. |
| wss:// | WebSocket over TLS | HTTPS/TLS and WebSocket handshake protected by TLS. |

Example:

~~~js
const socket = new WebSocket("wss://realtime.example.test/chat");
~~~

In production, HTTPS pages should use WSS. An unencrypted ws connection can be eavesdropped on or tampered with in transit and is usually blocked by browsers when initiated from a secure page as mixed content.

### 3.1. Default ports

ws URLs typically use port 80 when no port is specified; wss typically uses port 443. A custom port can be specified:

~~~js
const socket = new WebSocket("wss://realtime.example.test:8443/chat");
~~~

Port is part of the origin. If the application uses multiple ports, configure the allowlist and routing accordingly; do not assume the same hostname means the same origin in all cases.

### 3.2. URL path and query

The path usually identifies the endpoint or service type:

~~~js
const socket = new WebSocket(
  "wss://realtime.example.test/ws/notifications"
);
~~~

The query string can pass routing information or a short-lived ticket, but URLs frequently appear in access logs, proxy logs, monitoring, and debugging tools. Do not put passwords, long-lived access tokens, or session secrets in the query string.

## 4. HTTP/1.1 opening handshake

With HTTP/1.1, the browser typically sends a GET request with protocol upgrade headers. Illustrative example:

~~~http
GET /chat HTTP/1.1
Host: realtime.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Sec-WebSocket-Protocol: chat.v2
~~~

Actual requests may include cookies, browser-managed headers, and negotiated extensions. The key value in the example is an illustrative value from the protocol specification; browsers generate a fresh key for actual handshakes.

Important components:

- GET: HTTP/1.1 opening handshake method.
- Host: target hostname per HTTP/1.1.
- Upgrade: requests switching to websocket.
- Connection: Upgrade: marks the Upgrade header as hop-by-hop and requests protocol switching.
- Sec-WebSocket-Key: Base64-encoded nonce generated by the client for the handshake.
- Sec-WebSocket-Version: WebSocket protocol version; the common current value is 13.
- Origin: origin of the page initiating the connection in the browser.
- Sec-WebSocket-Protocol: list of subprotocols the client wants to use, if any.

### 4.1. Why are Upgrade and Connection present?

HTTP/1.1 Upgrade allows two parties to negotiate switching the current connection to another protocol. The Upgrade header names the protocol to switch to; Connection: Upgrade marks the request to transition the protocol on that connection.

Connection and Upgrade are hop-by-hop headers in HTTP/1.1. Reverse proxies must handle and translate them properly; they should not be assumed to be end-to-end headers passed untouched across every proxy.

### 4.2. Sec-WebSocket-Version

Sec-WebSocket-Version tells the server which protocol version the client requests. Modern browsers use version 13 per RFC 6455.

If the server does not support the requested version, it can reject and advertise supported versions per protocol rules. Do not modify the version in JavaScript; the browser manages this header.

### 4.3. Sec-WebSocket-Key

Sec-WebSocket-Key is a Base64-encoded nonce. Per RFC 6455, this value represents 16 random bytes.

The key is not a password, bearer token, or user authentication secret. It participates in computing Sec-WebSocket-Accept so the server proves its response belongs to the WebSocket handshake procedure, avoiding confusing a normal HTTP response with a WebSocket acceptance response.

## 5. HTTP/1.1 response: 101 Switching Protocols

If the server accepts the HTTP/1.1 opening handshake, a typical response is:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: chat.v2
~~~

Components:

- 101 Switching Protocols: server accepts switching protocols.
- Upgrade: websocket: confirms the target protocol.
- Connection: Upgrade: confirms connection transition.
- Sec-WebSocket-Accept: response value computed from the client's key.
- Sec-WebSocket-Protocol: subprotocol chosen by the server if both parties negotiated one.

After a valid response, the HTTP/1.1 connection is upgraded to WebSocket. Subsequent bytes belong to WebSocket framing, no longer a normal sequence of HTTP requests/responses.

### 5.1. 101 does not mean all security configs are right

A server can return 101 and still have application-layer bugs, such as accepting an untrusted Origin, binding a session to the wrong user, or allowing subscriptions to unauthorized channels.

Handshake verification must cover Origin, authentication, subprotocols, and authorization policy, not just looking at status 101.

### 5.2. Response must match requested protocols

The server must not arbitrarily select a subprotocol the client did not propose. If the response includes Sec-WebSocket-Protocol, the value must be one of the protocols sent by the client in the request list.

Browsers may reject the handshake if the response violates negotiation rules.

## 6. Computing Sec-WebSocket-Accept

The server computes Sec-WebSocket-Accept from the received Sec-WebSocket-Key by concatenating the key with WebSocket's fixed GUID, taking the SHA-1 hash of the resulting byte sequence, and Base64-encoding the digest.

GUID per RFC 6455:

~~~text
258EAFA5-E914-47DA-95CA-C5AB0DC85B11
~~~

General formula:

~~~text
Sec-WebSocket-Accept =
  Base64(SHA-1(Sec-WebSocket-Key + GUID))
~~~

Node.js example demonstrating the calculation:

~~~js
import { createHash } from "node:crypto";

function computeWebSocketAccept(key) {
  const guid = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

  return createHash("sha1")
    .update(key + guid, "ascii")
    .digest("base64");
}

console.log(
  computeWebSocketAccept("dGhlIHNhbXBsZSBub25jZQ==")
);
// s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

This is a server-side illustrative example. In production, use a battle-tested WebSocket library to handle handshakes, framing, masking, control frames, and edge cases.

### 6.1. SHA-1 here is not a security signature

Using SHA-1 in the accept calculation does not mean WebSocket uses SHA-1 to authenticate users or protect application data integrity. The accept value is a protocol handshake confirmation check per the RFC.

Transport security for WSS comes from TLS; user authentication and access control are handled by the application's authentication/authorization mechanisms.

### 6.2. Do not roll your own handshake by only comparing keys

The server must thoroughly validate method, headers, version, key format, Origin, subprotocols, and protocol conditions. Computing accept correctly alone does not make an endpoint secure.

## 7. HTTP/2 and HTTP/3: Extended CONNECT

HTTP/2 and HTTP/3 do not use the HTTP/1.1 Connection: Upgrade mechanism shown above. Connection-specific headers like Connection and Upgrade are not used in HTTP/2/3 the way they are in HTTP/1.1.

WebSocket can be initiated via **Extended CONNECT**:

- HTTP/2 uses the mechanism defined in RFC 8441.
- HTTP/3 uses the mechanism defined in RFC 9220.

In Extended CONNECT, the client uses the `:method` pseudo-header with value `CONNECT` and `:protocol` with value `websocket`, along with `:scheme`, `:authority`, `:path`, and the required WebSocket headers per the RFC. Client/server must negotiate Extended CONNECT support via `SETTINGS_ENABLE_CONNECT_PROTOCOL` before using this mechanism.

Conceptual example of HTTP/2 fields:

~~~text
:method: CONNECT
:protocol: websocket
:scheme: https
:authority: realtime.example.test
:path: /chat
sec-websocket-version: 13
origin: https://app.example.test
~~~

This is a logical representation of fields, not HTTP/1.1 text syntax on the wire. HTTP/2/3 use their own framing and header compression. **Sec-WebSocket-Key and Sec-WebSocket-Accept are not used in Extended CONNECT**; the CONNECT mechanism and response status 200 replace HTTP/1.1's 101 handshake. Subprotocols and extensions can still be negotiated using their corresponding headers if needed.

### 7.1. Success status differs from HTTP/1.1

With HTTP/1.1, the server accepts Upgrade with status 101. With Extended CONNECT over HTTP/2 or HTTP/3, a successful response uses status 200 per the corresponding specification; the response does not send Sec-WebSocket-Accept.

Therefore, do not conclude a WebSocket handshake failed merely because the Network panel does not show 101 when the connection is established over HTTP/2/3.

### 7.2. Browser API abstracts the transport

JavaScript code can still use:

~~~js
const socket = new WebSocket("wss://realtime.example.test/chat");
~~~

The browser and infrastructure select the appropriate transport/protocol based on supported capabilities. Applications do not manually write pseudo-headers or switch between HTTP/1.1 Upgrade and Extended CONNECT in JavaScript.

Reverse proxies, load balancers, and WebSocket servers must support the HTTP version mechanism used by the infrastructure.

## 8. Origin header in the handshake

When a browser initiates a WebSocket from a page, the browser sends Origin to indicate the initiating page's origin. Example:

~~~http
Origin: https://app.example.test
~~~

Origin consists of scheme, host, and port. The server uses this header to decide which pages are allowed to open a connection to the endpoint.

This is a vital control because a WebSocket can be opened from a cross-origin page. The server should not assume a client is allowed to connect merely because it knows the endpoint URL.

### 8.1. Exact Origin allowlist

Server-side pseudocode example:

~~~js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function isAllowedOrigin(origin) {
  return allowedOrigins.has(origin);
}
~~~

Check the exact parsed and normalized origin per the Origin format. Do not use string checks like `endsWith("example.test")` because values like `attacker-example.test` or `example.test.attacker.invalid` can bypass flawed logic.

If subdomain patterns are needed, parse the URL and check the hostname on exact domain boundaries, along with checking scheme and port.

### 8.2. Do not reflect arbitrary Origins

Do not reply to or accept every Origin merely because the header is present. Do not use the request's Origin as a dynamic allowlist. Compare against a server-configured trusted list.

If the application does not support the `null` browser origin, reject `null` values. Cases like file URLs, sandboxes, or opaque origins must be evaluated separately rather than broadly accepted.

### 8.3. Origin is not user identity

Origin tells you which origin the initiating browser page belongs to. It does not prove the user is logged in, does not identify the tenant, and does not grant room permissions.

A non-browser client can craft an Origin header itself. Thus, Origin validation is a defense against connections from untrusted web pages in the browser threat model; it does not replace authentication.

## 9. How does WebSocket differ from CORS?

The WebSocket opening handshake does not go through the CORS Fetch flow like `fetch()` or `XMLHttpRequest`. Browsers do not perform a CORS `OPTIONS` preflight for a WebSocket handshake, and servers do not use `Access-Control-Allow-Origin` to grant WebSocket read permissions the way Fetch does.

However, that does not mean WebSocket has no security boundary:

- Browsers send Origin in the handshake.
- Servers must check Origin against an allowlist.
- Cookies can be sent according to browser cookie policies.
- Authentication and authorization are still required.
- CSP `connect-src` can restrict WebSocket endpoints from a page.

### 9.1. Do not use Access-Control-Allow-Origin to protect WebSocket

Adding the header:

~~~http
Access-Control-Allow-Origin: https://app.example.test
~~~

does not replace Origin validation in the WebSocket handshake. The server must verify Origin itself before accepting the connection.

### 9.2. SOP does not mean browsers block all cross-origin WebSockets

A page can attempt to open a WebSocket to another origin. Whether the connection succeeds depends on whether the server accepts or rejects the handshake and related browser policies.

Therefore, the server must maintain an Origin allowlist and authentication. Do not assume SOP automatically blocks all cross-origin WebSocket connections the way scripts are restricted from reading Fetch responses.

### 9.3. CSP connect-src is still relevant

A document can use CSP:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' wss://realtime.example.test
~~~

`connect-src` restricts which endpoints the page is permitted to connect to. This is a browser-side control; the server must still verify Origin and the user.

## 10. Cross-Site WebSocket Hijacking (CSWSH)

**Cross-Site WebSocket Hijacking** occurs when a malicious website opens a WebSocket to a victim application's server in an already logged-in browser, and the server accepts the connection based on session cookies without proper Origin verification.

A conceptual attack flow:

~~~mermaid
sequenceDiagram
    participant V as Logged-in user
    participant A as Malicious page
    participant B as Browser
    participant S as WebSocket server
    V->>B: Log into app.example.test
    V->>B: Open attacker.example.test
    A->>B: new WebSocket(wss://app.example.test/ws)
    B->>S: Handshake with cookies if cookie policy allows
    Note over S: Server does not check Origin
    S-->>B: Accept connection
    A->>S: Send message over socket
    S-->>A: May return victim's session data
~~~

The attacker can use the browser's session privileges to perform actions or read data the user is permitted to access, depending on the server's WebSocket API.

### 10.1. Origin validation is a key countermeasure

The server must compare Origin against the application's allowlist. For browser clients, reject disallowed origins before upgrading the connection.

Do not rely only on checking Referer; the Origin header is the more suitable signal for the WebSocket opening handshake. Do not accept all Origins to "support multiple frontends" without a trusted list.

### 10.2. SameSite cookies reduce risk but do not replace Origin checks

SameSite can restrict cookies in certain cross-site contexts. However, behavior depends on the browser, cookie configuration, site relationships, and edge cases. Two subdomains on the same site with different origins can still belong to a same-site context.

Therefore, SameSite is a supplementary defense. Combine an Origin allowlist, authentication, and server-side authorization.

### 10.3. Do not allow actions before authentication

If authentication happens via the first message after opening the socket, the server must place the connection in an unauthenticated state and disallow subscribing, reading data, or performing actions until authentication succeeds.

Set a short timeout for the authentication phase, limit message size, and close the socket if the client fails to authenticate or sends off-protocol messages.

## 11. Authentication in browser WebSockets

The WebSocket constructor in browsers has the form:

~~~js
new WebSocket(url, protocols);
~~~

The API provides no custom `headers` option like `fetch()`. Scripts cannot set `Authorization`, `Cookie`, `Origin`, `Host`, or browser-managed `Sec-WebSocket-*` handshake headers.

Therefore, authentication design must fit browser APIs and cookie policies.

### 11.1. Session cookies

One option is using a session cookie set over HTTPS:

~~~http
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The browser can send matching cookies during the handshake per cookie scope and privacy policies. The server must:
- Verify the session is still valid.
- Validate Origin.
- Determine user/tenant from the server-side session.
- Enforce authorization on every message/action.
- Expire or close the connection when the session is revoked.

Do not treat a sent cookie as sufficient proof to skip Origin checks or resource permissions.

### 11.2. Short-lived tickets

Another architecture is issuing a single-use or very short-lived ticket over HTTPS after authenticating the user, then using the ticket to open the WebSocket.

If the ticket is passed in the query string, recognize that URLs can appear in access logs, proxy logs, telemetry, and DevTools. Use tickets that:
- Have a very short lifetime.
- Are strictly single-use.
- Are bound to a specific user, audience, and endpoint.
- Do not grant broader permissions than necessary.
- Have queries redacted in logs.
- Are revoked or marked used after a successful handshake.

Do not put long-lived access tokens or refresh tokens in the query string.

### 11.3. Tokens in subprotocols are not the default choice

Some systems use `Sec-WebSocket-Protocol` to carry authentication info because the browser allows passing a list of subprotocols. This mixes protocol negotiation with credentials and can expose tokens in logs or tooling.

Only consider this with an explicit protocol design, short-lived tokens, and log redaction. Do not treat subprotocols as a built-in browser authentication mechanism.

### 11.4. First-message authentication

The client can open the socket and then send an auth message:

~~~js
socket.addEventListener("open", () => {
  socket.send(JSON.stringify({
    type: "AUTH",
    token: shortLivedToken
  }));
});
~~~

The server must keep the socket in an unauthenticated state until the token is verified. Do not process business messages beforehand; limit time, size, and failed auth attempts.

Tokens are still sent over the WebSocket connection, so WSS is required. Avoid logging message payloads containing tokens and do not use long-lived tokens.

## 12. Subprotocol negotiation

Subprotocols allow both parties to agree on the application protocol running on top of WebSocket. The client can propose one or more protocols:

~~~js
const socket = new WebSocket(
  "wss://realtime.example.test/chat",
  ["chat.v2", "chat.v1"]
);
~~~

The browser sends the list in `Sec-WebSocket-Protocol`. The server selects at most one protocol proposed by the client and responds with the same header.

After opening:

~~~js
socket.addEventListener("open", () => {
  console.log("Subprotocol:", socket.protocol);
});
~~~

If no subprotocol was selected, `socket.protocol` may be an empty string.

### 12.1. Using subprotocols to version messages

Examples:
- chat.v1: older message schema.
- chat.v2: newer message schema.
- notifications.v1: notification event format.

The server must validate messages according to the chosen protocol. Never rely solely on the subprotocol name to grant user or tenant permissions.

### 12.2. Server must not choose an unlisted protocol

If the client requests `chat.v1` and `chat.v2`, the server may choose one of those values. Never return another protocol that the client did not propose.

If no compatible protocol exists, reject the handshake per server design instead of silently using an incompatible schema.

## 13. Extension negotiation

WebSocket extensions expand how framing or data transmission works. Extensions are typically proposed via `Sec-WebSocket-Extensions`.

A common extension is `permessage-deflate`, which enables message compression:

~~~http
Sec-WebSocket-Extensions: permessage-deflate; client_max_window_bits
~~~

The server can negotiate supported parameters and return the chosen extension. It must not enable extensions outside what the client proposed.

### 13.1. Compression and side-channels

Compression can save bandwidth, but you must evaluate the risk when secrets and attacker-controlled data share a compression context. In some models, compressed data sizes can leak information.

For messages containing tokens/secrets, evaluate disabling compression or configuring appropriate `no-context-takeover` options. Do not enable compression purely to save bandwidth without understanding which data is compressed together.

### 13.2. Restrict extensions

Enable only extensions that are actually needed. Verify server library, proxy, and browser compatibility. Extensions do not replace authentication, authorization, or TLS.

## 14. WSS and TLS in the handshake

WSS protects the WebSocket connection with TLS. Before WebSocket data is exchanged, the browser establishes TLS to the target hostname and verifies the certificate according to browser rules.

Factors to check:

- Certificate is unexpired and has a SAN matching the hostname.
- Certificate chain is trusted by browsers.
- TLS configuration is appropriate.
- DNS and SNI route to the correct endpoint.
- Reverse proxies do not downgrade the connection unexpectedly.
- Redirects and endpoint URLs all use WSS in production.

### 14.1. WSS protects transit, not user authentication

TLS authenticates the server endpoint and protects confidentiality/integrity in transit. It does not prove the user is logged in or allowed to subscribe to channels.

Authentication and authorization remain the application's responsibility.

### 14.2. Never downgrade to ws

If a WSS handshake fails due to a certificate or TLS configuration error, do not automatically fall back to `ws`. Fix the certificate, hostname, proxy, or endpoint. Unencrypted fallback can expose sessions and real-time content.

## 15. Cookies and credentials in the handshake

Browsers can attach cookies matching the WebSocket URL based on the cookie store and browser policies. The WebSocket API has no `credentials` property for developers to choose `same-origin`/`include`/`omit` like Fetch.

Cookies can be affected by:
- Domain and Path.
- Secure.
- SameSite.
- Expiration.
- Partitioning and third-party cookie restrictions.
- Browser privacy settings.

Do not assume cookies are always sent merely because the user is logged in on another tab. Test actual cookie scope and policies.

### 15.1. HttpOnly cookies

`HttpOnly` prevents page JavaScript from reading cookies via `document.cookie`. Browsers can still automatically send the cookie in eligible handshakes.

`HttpOnly` reduces the chance of XSS directly stealing session cookies, but XSS can still open same-origin WebSockets within the user's session if no other defenses exist. XSS defense and server-side authorization remain necessary.

### 15.2. Session expiration while the socket is open

The handshake verifies the session only at connection open time. A session can expire or be revoked while the WebSocket remains alive.

The server needs a strategy:
- Check the session when handling sensitive messages.
- Close the socket when the session is revoked or the user logs out.
- Cap connection lifetime if appropriate.
- Revalidate permissions when the user changes tenant/role.
- Never let a connection live indefinitely with stale permissions after an account is locked.

## 16. Server-side handshake validation

A server-side validation pipeline can follow this order:

1. Parse the request target and validate the endpoint.
2. Verify the method/handshake according to the active HTTP transport.
3. Validate WebSocket version and key.
4. Validate Origin against an allowlist for browser clients.
5. Authenticate the session or ticket.
6. Determine allowed subprotocols and extensions.
7. Apply rate limits and connection limits.
8. Upgrade only once all required conditions pass.
9. Initialize connection state with least privilege.
10. Log outcomes without credentials.

Actual implementation order depends on libraries and proxies. The key principle is not to upgrade first and later discover an invalid Origin or session if you can reject directly at the handshake.

### 16.1. Origin allowlists must be per environment

Development, staging, and production may have different frontend origins. Manage allowlists via per-environment configuration, review changes, and avoid broad wildcards in production.

If multiple tenant custom domains exist, verify the domain is registered and linked to the tenant on the server; do not trust an arbitrary Origin merely because it uses TLS.

### 16.2. Do not use Host in place of Origin

`Host` or `:authority` identifies the target server receiving the request; `Origin` identifies the browser page initiating the connection. The two fields have different purposes.

The server must validate routing/host and Origin independently. Do not use `Host` to infer which page is permitted to open a socket.

## 17. Reverse proxies and load balancers

WebSockets typically traverse reverse proxies, ingresses, or load balancers. Misconfiguration can cause handshakes to return 400/426/502 or cause sockets to close immediately after opening.

For HTTP/1.1, the proxy must support Upgrade and properly translate hop-by-hop headers. General example configuration in Nginx:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 3600s;
}
~~~

This is a minimal example for a specific topology; check TLS termination, trusted proxies, header forwarding, timeouts, and actual HTTP versions.

### 17.1. HTTP/2 and HTTP/3 proxying

When clients reach the proxy over HTTP/2 or HTTP/3, WebSocket may use Extended CONNECT. The proxy must support RFC 8441/RFC 9220 respectively and forward appropriately to the upstream.

Do not add `Connection: Upgrade` to HTTP/2/3 requests. HTTP/1.1-style connection-specific headers are invalid in HTTP/2/3.

### 17.2. Trusted forwarded headers

If TLS terminates at the proxy, the backend can receive original scheme/host info via forwarded headers. Trust only headers rewritten by explicitly configured trusted proxies; never trust arbitrary values sent by clients.

Do not use `X-Forwarded-For` or similar headers as proof of user authentication.

### 17.3. Timeouts and idle connections

WebSockets can live longer than normal HTTP requests. Proxies and load balancers need appropriate idle timeouts. If timeouts are too short, sockets may close even though the application has no errors.

Ping/pong heartbeats help detect dead connections and keep active state depending on infrastructure. Do not send heartbeats too frequently and cause unnecessary load.

## 18. Handshake statuses and common errors

Several statuses can appear when a handshake is rejected:

| Status | Possible cause |
| --- | --- |
| 101 | HTTP/1.1 handshake accepted and upgraded. |
| 200 | Can indicate success with Extended CONNECT over HTTP/2/3. |
| 400 | Invalid request or handshake. |
| 401 | Unauthenticated or invalid credentials. |
| 403 | Origin, user, or policy rejected. |
| 404 | Wrong path or endpoint does not exist. |
| 426 | Server requires protocol upgrade per configuration; inspect specific response. |
| 429 | Rate limit or connection limit. |
| 502/503/504 | Proxy/upstream error or unavailability. |

Statuses depend on the server and proxy; not every implementation uses the same code for every error.

### 18.1. Browser JavaScript does not always see handshake status

The WebSocket API typically fires error/close when a handshake fails without exposing full response headers/body to JavaScript like Fetch does. DevTools Network and server/proxy logs are the right places to investigate.

Do not rely on a generic error event string to conclude the cause is CORS.

### 18.2. Close codes after the handshake

After the WebSocket opens, the connection can close with a close frame and close code. Close codes belong to the post-handshake WebSocket protocol phase; they differ from HTTP statuses in the opening handshake.

Do not confuse an HTTP 403 during the handshake with WebSocket close code 1008 after the connection is established.

## 19. Browser WebSocket API and custom header limits

In browsers, the basic API is:

~~~js
const socket = new WebSocket(
  "wss://realtime.example.test/events",
  ["events.v1"]
);
~~~

The WebSocket constructor has no custom `headers` parameter. Scripts cannot directly set:
- Authorization.
- Cookie.
- Origin.
- Host.
- Connection.
- Upgrade.
- Sec-WebSocket-Key.
- Sec-WebSocket-Version.

The browser generates and controls handshake-specific headers itself. Do not use a frontend library assuming it can add custom handshake headers in a browser if the platform does not permit it.

### 19.1. Native clients differ from browser clients

Native applications or server-side WebSocket clients may provide custom header APIs, depending on the library. However, the server must not apply the same trust assumption to every client.

Separate browser Origin policies from general authentication. Native clients may omit Origin or set Origin themselves; that header is not proof of authentication.

### 19.2. Do not move tokens to the URL just for lack of custom headers

Lacking a custom `Authorization` header in the browser WebSocket API does not mean you must put long-lived access tokens in the query string. Prefer secure session cookies or short-lived, narrow-scoped, single-use tickets with log redaction.

## 20. CSP and WebSocket endpoints

The Content Security Policy `connect-src` directive controls which endpoints a page can connect to, including WebSockets.

Example:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.test wss://realtime.example.test
~~~

If the WSS endpoint is missing from `connect-src`, the browser can block the connection before the handshake reaches the server.

Do not expand `connect-src` to a wildcard just to fix an error. List the exact required schemes and hosts. Check CSP violations in the Console.

### 20.1. CSP does not replace server Origin validation

CSP is a browser policy enforced on the document. Other clients or requests made outside the browser are not governed by that page's CSP.

The server must still verify Origin, session, and permissions during the handshake. These two layers complement each other.

## 21. Handshake, CSRF, and authorization

The WebSocket handshake is an HTTP-based opening request and can carry session cookies. If the server accepts cookies without checking Origin, another website can open a socket in a logged-in user's browser.

Therefore:
- Check the Origin allowlist.
- Use appropriate SameSite cookies.
- Authenticate the session/ticket.
- Disallow business operations before authentication completes.
- Enforce authorization per message/action.
- Close sockets when sessions are revoked.
- Limit rates and connection counts.

CSRF tokens passed via HTTP forms/fetch do not automatically protect WebSocket. If the design requires anti-CSWSH tokens, define separate token issuance and verification while still checking Origin.

## 22. Rate limiting and resource protection at the handshake

The handshake is a point that can be abused to open many connections or exhaust resources. The server must control:

- Concurrent connections per IP, user, tenant, and endpoint.
- Connection creation rate.
- Timeouts for incomplete handshakes or authentication.
- Header and URL sizes.
- Message sizes after the socket opens.
- Failed authentication attempts.
- Idle connections and heartbeats.
- Client automatic reconnect behavior.

Rate limiting by IP alone can impact users behind NAT; combine user/session limits with appropriate global caps.

### 22.1. Do not log credentials

Handshake logs should record endpoint, status, normalized Origin, subprotocol, correlation ID, and rejection reason at a safe level. Do not log Cookies, Authorization, tickets, or full token queries.

If investigating a ticket is needed, use a non-privileged identifier instead of the ticket value.

## 23. Browser client example with lifecycle handling

Client example:

~~~js
const socket = new WebSocket(
  "wss://realtime.example.test/events",
  ["events.v1"]
);

socket.addEventListener("open", () => {
  console.log("WebSocket opened:", socket.protocol);
});

socket.addEventListener("message", (event) => {
  // Parse according to defined schema; treat payload as untrusted data.
  handleRealtimeMessage(event.data);
});

socket.addEventListener("error", () => {
  // Browser does not expose full HTTP handshake details via this event.
  showConnectionError();
});

socket.addEventListener("close", (event) => {
  console.log("WebSocket closed:", event.code, event.wasClean);
});
~~~

In a real application:
- Do not log sensitive payloads.
- Validate message schema and size.
- Handle reconnects with backoff/jitter.
- Do not send commands before auth state is ready.
- Handle session expiration and logout.
- Verify `socket.protocol` matches the expected subprotocol.

### 23.1. Reconnect is not the previous successful handshake

When a socket closes, the client may try reconnecting. Every reconnect creates a new handshake and must re-validate session, Origin, rate limits, and authorization.

Do not assume a reconnect inherits permissions from the old socket. Single-use tokens/tickets may already be expired or consumed.

## 24. DevTools: inspecting the opening handshake

In Chrome/Chromium DevTools:

1. Open Network.
2. Select the WS filter if provided by the browser.
3. Initiate a WebSocket connection from the page.
4. Select the request to the endpoint.
5. Inspect URL, status, and request/response headers.
6. For HTTP/1.1, look for Upgrade, Connection, Sec-WebSocket-Key, Sec-WebSocket-Version, Origin, and Sec-WebSocket-Accept.
7. Check Sec-WebSocket-Protocol and Sec-WebSocket-Extensions if present.
8. View the Messages/Frames tab after the connection opens.
9. Correlate error timestamps with server/proxy logs.
10. Never copy cookies, tickets, or tokens into screenshots/support tickets.

If the transport is HTTP/2/3, the panel may display the handshake differently from HTTP/1.1 without a 101. Check the negotiated protocol and browser/proxy documentation as needed.

### 24.1. Distinguishing handshake errors from frame errors

- Handshake error: socket never opens; check HTTP status, Origin, TLS, proxy, and authentication.
- Frame/message error: socket opened; check framing, schema, size, close code, and application protocol.
- Network disconnect: check proxy timeout, network, heartbeat, and reconnect.

Classifying the phase accurately prevents fixing the wrong layer.

## 25. Practice A — Reading an HTTP/1.1 handshake

Use a lab WebSocket server and an HTTPS page on the same origin or an allowlisted origin. Open DevTools → Network → WS.

Observe the handshake request and response. Record:
- URL and method.
- Upgrade/Connection.
- Sec-WebSocket-Key.
- Sec-WebSocket-Version.
- Origin.
- Sec-WebSocket-Accept.
- Selected subprotocol.

Explain why 101 appears in HTTP/1.1 and why accept is not a user authentication token. Use test data only.

## 26. Practice B — Rejecting untrusted Origins

Configure the lab server to accept only:

~~~text
https://app.example.test
~~~

Open a lab page from a different origin and try creating a WebSocket to the server. Verify the server rejects before upgrading.

Test lookalike values to verify the parser:
- https://app.example.test.attacker.invalid
- https://attacker-app.example.test
- http://app.example.test
- https://app.example.test:8443
- null

Do not use `endsWith` checks or arbitrary wildcards. Do not target production endpoints in exercises.

## 27. Practice C — Cookies and CSWSH in a lab environment

Use two lab origins:
- Application with a session cookie.
- Test page on a different origin.

In an environment with fake accounts, check whether cookies are sent per browser policy and whether the server rejects Origins outside the allowlist.

Try temporarily removing Origin validation on the lab server to observe the risk, then restore the allowlist. Never do this with real accounts or third-party websites.

Note the differences between:
- Cookie SameSite.
- Origin allowlist.
- Session authentication.
- Per-message authorization.

## 28. Practice D — Proxies and WSS

Configure a staging reverse proxy for a WebSocket endpoint over WSS. Verify:
1. TLS certificate and hostname.
2. HTTP/1.1 Upgrade forwarding if using H1.
3. Extended CONNECT if the infrastructure uses H2/H3 and supports it.
4. Origin is forwarded intact.
5. Timeouts and heartbeats.
6. Connections do not fall back to ws.
7. Failed handshakes are logged without credentials.

Compare errors when Upgrade forwarding is missing, the path is wrong, Origin is rejected, and the certificate is invalid. Use staging servers and accounts.

## 29. WebSocket handshake review checklist

- [ ] Use wss:// in production.
- [ ] Valid certificate, SAN matching hostname, and browser-trusted chain.
- [ ] No fallback from WSS to WS.
- [ ] Endpoint, path, host, and port explicitly configured.
- [ ] HTTP/1.1 handshake properly handles GET, Upgrade, Connection, and version.
- [ ] Sec-WebSocket-Key validated per protocol; never used as a credential.
- [ ] Sec-WebSocket-Accept computed correctly per RFC 6455.
- [ ] Understand HTTP/2 RFC 8441 and HTTP/3 RFC 9220 use Extended CONNECT, not H1 Upgrade headers.
- [ ] Do not assume every successful handshake returns 101.
- [ ] Validate Origin with an exact server-side allowlist.
- [ ] Never reflect arbitrary Origins or use unsafe `endsWith` checks.
- [ ] Never treat Origin as authentication.
- [ ] Never use Access-Control-Allow-Origin instead of Origin validation.
- [ ] Understand WebSocket does not use CORS preflight like Fetch.
- [ ] Configure CSP `connect-src` with the exact WSS endpoint.
- [ ] Check cookie Domain, Path, Secure, HttpOnly, and SameSite.
- [ ] Defend against Cross-Site WebSocket Hijacking.
- [ ] Do not process business messages before authentication.
- [ ] Verify authorization per channel/action.
- [ ] Select subprotocols from the client-proposed list.
- [ ] Enable only necessary extensions and assess compression side-channels.
- [ ] Do not place long-lived access tokens in URLs or subprotocols.
- [ ] If using tickets, enforce short lifetime, single-use, audience binding, and log redaction.
- [ ] Revalidate sessions and close sockets on logout/revocation.
- [ ] Proxy supports Upgrade or Extended CONNECT per transport.
- [ ] Trust forwarded headers only from trusted proxies.
- [ ] Enforce timeouts, rate limits, connection limits, and message-size limits.
- [ ] Debug handshake statuses separately from WebSocket close codes.
- [ ] Never log cookies, tickets, Authorization, or sensitive payloads.
- [ ] Verify using DevTools and server logs in staging.

## 30. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| “WebSocket always returns HTTP 101.” | **False** | HTTP/1.1 Upgrade uses 101; Extended CONNECT over HTTP/2/3 uses status 200. |
| “Sec-WebSocket-Key is a password.” | **False** | It is a nonce for computing accept in the handshake. |
| “Sec-WebSocket-Accept authenticates the user.” | **False** | It confirms the protocol handshake, granting neither identity nor permissions. |
| “WebSocket uses CORS preflight like Fetch.” | **False** | WebSocket handshake does not use the CORS preflight flow. |
| “Access-Control-Allow-Origin protects WebSocket.” | **False** | The server must validate Origin directly during the handshake. |
| “SOP automatically blocks all cross-origin WebSocket connections.” | **False** | The server must decide which Origins to accept; browsers can attempt opening connections. |
| “Origin proves the user is logged in.” | **False** | Origin identifies the initiating page, not user authentication. |
| “Origin header cannot be spoofed in any client.” | **False** | Native/non-browser clients can craft the header; never use it instead of authentication. |
| “SameSite cookies are enough to stop all CSWSH.” | **False** | SameSite is a supplementary layer; Origin allowlists and server authentication are required. |
| “HttpOnly prevents XSS from using WebSocket.” | **False** | XSS can open a socket and the browser automatically sends matching cookies. |
| “Browser WebSocket constructor allows setting Authorization header.” | **False** | The browser API has no custom headers parameter. |
| “Putting tokens in the query is safe because WSS is used.” | **False** | URLs can still appear in logs and tooling. |
| “Subprotocol is an authentication mechanism.” | **False** | It negotiates the application protocol, without authenticating the user. |
| “Skipping compression always breaks the handshake.” | **False** | Compression extensions are optional negotiations. |
| “TLS proves the user is allowed into the room.” | **False** | TLS protects transport; the server still needs authorization. |
| “A 101 handshake means every subsequent message is valid.” | **False** | The server must validate messages, permissions, and limits after opening. |
| “Unregistering a proxy or changing DNS closes all sockets immediately.” | **False** | Open connections have their own lifecycle; explicit close/revocation and timeouts are needed. |

## 31. Summary

The WebSocket handshake is the negotiation step to transition from HTTP to a bidirectional connection. With HTTP/1.1, the browser sends GET with Upgrade, Connection, Sec-WebSocket-Key, and Sec-WebSocket-Version; the server accepts with 101 Switching Protocols and Sec-WebSocket-Accept computed per RFC 6455. With HTTP/2 and HTTP/3, WebSocket can use Extended CONNECT, where a successful response is 200 instead of 101.

The handshake is also a critical security boundary. Servers must check Origin via an allowlist, authenticate sessions or tickets, negotiate valid subprotocols/extensions, and enforce resource limits. WebSocket does not use CORS preflight like Fetch, so Access-Control-Allow-Origin does not replace Origin validation. SameSite and HttpOnly cookies mitigate some risks but do not replace authentication, authorization, and CSWSH defense.

Three principles to remember:

1. **Verify the handshake by protocol:** distinguish HTTP/1.1 Upgrade from HTTP/2/3 Extended CONNECT; validate key/version/accept and subprotocols per specification.
2. **Verify source and identity separately:** allowlist Origins to prevent connections from untrusted pages, while authenticating sessions/tickets and checking permissions per message.
3. **Protect the entire transport and infrastructure:** use WSS, configure proxies for the right transport, manage cookies/timeouts/rate limits, and never write credentials into logs.

When reviewing a WebSocket endpoint, ask: **is the browser using HTTP/1.1 Upgrade or Extended CONNECT, is the response status appropriate, is Origin in the allowlist, has the session been authenticated, are cookies sent per intended policy, which subprotocol/extension was negotiated, does the proxy forward properly, and does the server enforce permission checks before processing messages?** Clearly answering these questions establishes a secure WebSocket right from the handshake.
