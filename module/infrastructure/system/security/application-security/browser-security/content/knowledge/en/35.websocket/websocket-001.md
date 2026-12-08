# WebSocket security

> **Chapter:** WebSocket  
> **Lesson:** WebSocket security — protecting bidirectional connections, handshakes, messages, and user sessions  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing the security boundary between browsers, origins, cookies, and web applications to understand Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and practical verification.

## Learning objectives

After this lesson, you will be able to:

1. Describe the WebSocket handshake and the transition from HTTP to a bidirectional connection.
2. Distinguish WebSocket from HTTP fetch, CORS, and Same-Origin Policy.
3. Accurately validate the Origin header during the handshake and prevent Cross-Site WebSocket Hijacking (CSWSH).
4. Set up WSS/TLS, verify certificates, and configure proxies securely.
5. Design authentication for connections and separate authorization for each message/action.
6. Validate message data against a schema, enforce size limits, and reject invalid input.
7. Control rates, connection counts, heartbeats, timeouts, and backpressure.
8. Protect sessions during login, logout, token expiration, or permission changes.
9. Restrict WebSocket endpoints using CSP `connect-src` and manage subprotocols.
10. Test, log, and handle incidents without leaking tokens or sensitive data.

## 1. What is WebSocket and where does the security boundary lie?

**WebSocket** is a bidirectional communication protocol over a persistent connection between a client and a server. Once the connection is established, both sides can proactively send messages without creating a separate HTTP request for each message.

WebSocket is commonly used for chat, live notifications, real-time dashboards, multi-user collaboration, and status updates. Holding long-lived connections changes how security is designed: the server must manage identity, permissions, state, and resource limits throughout the connection's lifetime.

A secure WebSocket requires multi-layered protection:

- **Transport:** encrypt and authenticate the server using TLS over `wss://`.
- **Handshake:** validate the connection request, Origin, path, subprotocol, and initial authentication.
- **Session:** bind the connection to a user/session, track expiration, and handle revocation.
- **Message:** validate the schema, message type, execution permissions, and size.
- **Resource:** limit connection counts, message rates, idle time, and memory.
- **Operations:** monitor, perform controlled logging, update, and close connections safely.

Encrypting the connection alone does not ensure application security. A WSS connection can still be abused if the server accepts untrusted Origins, skips authorization, or processes unvalidated messages.

### 1.1. WebSocket works differently from regular HTTP requests

With HTTP, the client sends a request and the server returns a response. With WebSocket, the client initiates a handshake over HTTP, after which both parties exchange frames under the WebSocket protocol over the upgraded connection.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as WebSocket server
    B->>S: HTTP Upgrade request + Origin
    S->>S: Validate path, Origin, auth, limits
    alt Handshake accepted
        S-->>B: 101 Switching Protocols
        loop Connection open
            B->>S: WebSocket message
            S->>S: Validate and authorize message
            S-->>B: WebSocket message
        end
    else Rejected
        S-->>B: HTTP error response
    end
```

The handshake is a critical checkpoint, but not the only check. A user can log out, permissions can change, and messages can request different actions while the socket remains open.

### 1.2. HTTP Upgrade handshake

For WebSocket running over HTTP/1.1, a browser typically sends a request similar to:

```http
GET /realtime HTTP/1.1
Host: app.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <random-base64-value>
Sec-WebSocket-Version: 13
Origin: https://app.example
Cookie: session=<browser-managed-session>
Sec-WebSocket-Protocol: app-events-v2
```

The server accepts the handshake with a `101 Switching Protocols` response along with the required WebSocket headers, including `Sec-WebSocket-Accept` computed from the request's key.

HTTP/2 and HTTP/3 have a mechanism to open WebSocket over extended CONNECT instead of HTTP/1.1 Upgrade. Proxy/load balancer infrastructure must properly support the mode in use. Do not assume every connection sees a literal HTTP/1.1 request like the example above.

### 1.3. Handshake is not authorization for every action

The handshake can identify the user and accept the connection. However, once the connection is open, the client can send many types of messages:

- Reading data from a chat room.
- Sending a message to a room.
- Adding or removing members.
- Changing configuration.
- Requesting data from another tenant.

Permission to connect does not mean permission to perform all actions. The server must check authorization for every message type and every target resource.

## 2. Origin, SOP, and CORS with WebSocket

A common misconception is thinking that WebSocket is protected by CORS like `fetch()`. That mechanism does not work that way.

### 2.1. WebSocket does not use CORS response headers like fetch

The browser WebSocket API does not perform standard CORS preflight checks, and the server does not use `Access-Control-Allow-Origin` as a mechanism to grant read permission for WebSocket as it does for fetch/XHR.

In a handshake from a browser, the `Origin` header tells the server which origin the page initiating the connection belongs to. The server must validate this header against an exact allowlist before accepting the connection.

Do not add `Access-Control-Allow-Origin: *` hoping to protect WebSocket. That header does not replace Origin validation in the WebSocket handshake.

### 2.2. Origin consists of scheme, host, and port

Examples of different origins:

| Page origin | Matches `https://app.example`? |
|---|---|
| `https://app.example` | Yes |
| `http://app.example` | No, different scheme |
| `https://app.example:8443` | No, different port |
| `https://admin.example` | No, different host |
| `https://app.example.attacker.invalid` | No, different hostname |

Parse and compare normalized origins. Do not use substring checks, suffixes without delimiters, or overly broad regexes.

### 2.3. Server-side Origin validation

Example conceptual logic in Node.js:

```js
const allowedOrigins = new Set([
  'https://app.example',
  'https://admin.example',
]);

function isAllowedWebSocketOrigin(origin) {
  if (typeof origin !== 'string' || origin === 'null') {
    return false;
  }

  try {
    const parsed = new URL(origin);

    // Only allow HTTPS and origins present in the exact allowlist.
    return parsed.protocol === 'https:' &&
      allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
```

In the handshake handler, reject the request if the Origin is invalid. Do not automatically reflect the client-supplied Origin into the response or add unknown Origins to the allowlist.

Some non-browser clients may not send an Origin or may set that header themselves. Therefore, Origin validation is a defense against abuse from a browser context, not proof of identity authentication for all client types. Native clients, services, or scripts still require separate authentication.

### 2.4. Origin differs from Host and IP address

- `Origin` indicates the origin of the page initiating the request in the browser.
- `Host`/`:authority` identifies the target host to which the request is directed.
- An IP is the network address of the client or server, not a web origin identity.

Do not infer a valid Origin merely because the request comes from an internal IP or has the right Host. Reverse proxies can alter connection metadata; the server must know which headers are generated by a trusted proxy and which are controlled by the client.

## 3. Cross-Site WebSocket Hijacking (CSWSH)

**Cross-Site WebSocket Hijacking (CSWSH)** occurs when a malicious website opens a WebSocket to the victim application's server using the user's browser, and the browser automatically attaches matching session cookies. If the server does not validate the Origin and lacks proper protections, the malicious website can use the connection under the user's identity.

This is especially critical when WebSocket uses cookie-based authentication.

### 3.1. Attack scenario

Suppose a user is logged into `https://app.example`. Then they open `https://attacker.invalid`. The malicious page runs:

```js
const socket = new WebSocket('wss://app.example/realtime');

socket.addEventListener('open', () => {
  socket.send(JSON.stringify({
    type: 'account.read',
  }));
});

socket.addEventListener('message', (event) => {
  // If the server returns sensitive data, the malicious page can read the message.
  console.log(event.data);
});
```

If the browser sends the session cookie to `app.example` and the server accepts the handshake without checking Origin, the socket can be created within the user's session. The attacker's website does not need to read `app.example`'s DOM; it communicates with the WebSocket endpoint and reads the messages the server sends back over that connection.

### 3.2. Preventing CSWSH

- Validate `Origin` using an exact allowlist during the handshake.
- Reject missing, `null`, or non-allowlisted Origins for browser endpoints that require an Origin.
- Use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies.
- Do not rely solely on SameSite cookies; browsers and deployments may have exceptions or different configurations.
- Require valid authentication and validate the session on the server.
- Enforce authorization for every message and resource.
- Restrict WebSocket endpoints strictly to their intended applications and use cases.
- Monitor rejected handshakes and unusual Origin patterns.

`SameSite=Lax` or `Strict` cookies can reduce cookie transmission in some cross-site contexts, but they do not replace Origin validation. If the product requires `SameSite=None` cookies, Origin validation becomes even more critical.

### 3.3. Origin validation does not replace authentication

Origin tells you which page initiated the connection, not who the user is. Many users can access the same valid origin simultaneously. A non-browser client can set the Origin header itself.

Therefore, a proper design must simultaneously:

1. Validate Origin to block untrusted browser pages.
2. Authenticate the user/session with valid credentials.
3. Check the user's permissions on every action.
4. Limit resources and messages to prevent abuse.

## 4. Authentication for WebSocket

Authentication answers the question "which user or service does this connection belong to?". The browser WebSocket API has certain limitations compared to fetch: the `new WebSocket()` constructor does not provide an option to set an arbitrary `Authorization` header.

Choose an authentication approach suited to your architecture and avoid placing long-lived credentials in the URL.

### 4.1. Session cookies

If the application already uses a same-origin session cookie, the browser can automatically send matching cookies during the handshake.

Session cookies should have appropriate attributes:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Secure; HttpOnly; SameSite=Lax; Path=/
```

- `Secure`: sent only over secure connections.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite`: reduces cookie transmission in certain cross-site contexts.
- `__Host-`: requires `Secure`, `Path=/`, and no `Domain`, helping scope the cookie to the host.

The server verifies the session during the handshake and binds the principal to the connection. Origin validation is still mandatory to prevent CSWSH; HttpOnly does not stop the browser from sending the cookie automatically and does not replace Origin validation.

### 4.2. Short-lived connection tickets (single-use ticket)

For architectures needing a dedicated token for WebSocket, a common pattern is:

1. The page calls an authenticated HTTPS endpoint to request a connection ticket.
2. The server generates a random, very short-lived, single-use ticket bound to the user, audience, permissions, and endpoint.
3. The browser opens the WebSocket and sends the ticket using the designed mechanism.
4. The WebSocket server exchanges the ticket for a connection session, marks the ticket as used, and rejects replays.

The browser WebSocket API does not allow setting arbitrary headers. Some systems pass the ticket in the query string or send an initial authentication message after the handshake. Both approaches require controls:

- The ticket must be short-lived, single-use, audience-restricted, and without broad permissions.
- If the ticket is in the URL, proxies, load balancers, APM, and access logs must redact that query parameter.
- Do not use long-lived access tokens or refresh tokens in the URL.
- If sending the ticket in the first message, an unauthenticated connection must stay in a pending state, unable to receive data or perform actions before authentication completes.
- Set a short timeout for the pending state and close the socket if authentication fails.
- Protect the ticket-issuing endpoint against CSRF if it uses session cookies.

Example of a ticket in the URL solely to illustrate the flow, requiring log redaction:

```js
const ticket = await fetch('/api/realtime-ticket', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken,
  },
  body: JSON.stringify({ purpose: 'notifications' }),
}).then((response) => {
  if (!response.ok) throw new Error('Ticket request failed');
  return response.json();
});

const socket = new WebSocket(
  'wss://app.example/realtime?ticket=' + encodeURIComponent(ticket.value)
);
```

In production, verify that the ticket does not appear in logs, traces, error reports, or telemetry. If the system cannot guarantee that, choose another more suitable credential transport method.

### 4.3. First-message authentication

One option is to open the socket first and then send the token/ticket in the first message. This avoids placing credentials in the URL, but creates an unauthenticated connection phase.

During this phase:

- Do not send application data to the client.
- Do not allow subscribing, publishing, or invoking business actions.
- Accept only one authentication message with a bounded schema and size.
- Use a short timeout.
- Limit pending connections per IP and per resource.
- Close the connection if the credential is wrong, expired, or reused.

Do not treat a socket as authenticated merely because the TCP/WebSocket handshake succeeded.

### 4.4. Do not use subprotocols as an access token carrier

`Sec-WebSocket-Protocol` is used to negotiate a subprotocol, such as a message schema version or application protocol. It should not be used as a general credential channel: the value can be logged, reflected in the response, or processed by proxies in unexpected ways.

Choose subprotocols that contain no secrets:

```js
const socket = new WebSocket(
  'wss://app.example/realtime',
  ['app-events-v2']
);
```

The server only accepts supported subprotocols and returns a matching protocol in the handshake.

### 4.5. Session validation throughout the lifecycle

A session can expire or be revoked while the socket is still open. The server must:

- Bind the connection to the authenticated session ID or principal.
- Track token/session expiration.
- Close or downgrade the connection when the session is revoked.
- Handle logouts from other tabs or devices.
- Re-check permissions before sensitive operations.
- Never retain a stale principal indefinitely after a user is locked or changes roles.

A session registry, pub/sub, or appropriate revocation mechanism can be used to notify WebSocket nodes holding connections.

## 5. Per-message authorization

Authorization answers the question "what is this principal allowed to do with which resource?". This is a mandatory server-side check, even when the handshake succeeded with authentication.

### 5.1. Never trust client-supplied user IDs or roles

Messages should not determine identity or authority based on `userId`, `role`, or `tenantId` supplied by the client.

Example of a dangerous message:

```json
{
  "type": "invoice.read",
  "userId": "user-admin",
  "tenantId": "tenant-other",
  "invoiceId": "inv-123"
}
```

The server must derive the principal from the authenticated session, then check whether the user has permission to read that invoice within the corresponding tenant. Fields sent by the client are merely request parameters, not proof of authority.

### 5.2. Separate message types and handlers

Use a message type allowlist:

```js
const handlers = {
  'chat.send': handleChatSend,
  'chat.subscribe': handleChatSubscribe,
  'presence.update': handlePresenceUpdate,
};

async function handleMessage(connection, message) {
  const handler = handlers[message.type];

  if (!handler) {
    throw new Error('Unsupported message type');
  }

  return handler(connection.principal, message);
}
```

Each handler must enforce authorization by resource and action. Do not let the client pick arbitrary function names, internal event names, or methods for direct dispatch.

### 5.3. Check permissions on the target resource

For example, when subscribing to a room:

1. Identify the principal from the connection.
2. Parse the room ID and validate its format.
3. Load membership/ACL from a trusted source.
4. Verify the principal is allowed to join the room.
5. Only then add the connection to the subscription group.
6. Perform similar permission checks when sending messages or fetching history.

Do not use the fact that a user was allowed to subscribe to a room as proof that they have permission to administer the room or remove members.

### 5.4. Tenant isolation

In multi-tenant applications, every message must be checked for tenant context. Do not trust `tenantId` in the payload. Derive the tenant from the session or verify the relationship between the principal and the tenant the request wants to access.

Check authorization across all paths: subscribe, publish, broadcast, private reply, history, presence, and administrative events. A bug in broadcast fan-out can leak messages to connections belonging to other tenants.

### 5.5. Permissions can change while the socket is open

When a user is removed from a room, changes roles, or is locked, the server must update or revoke permissions on the affected connections. Do not assume permissions at handshake time remain valid forever.

Permissions can be checked on every message, or an ACL cache with a short TTL and explicit invalidation mechanism can be used. For sensitive actions, check the authoritative permission source directly.

## 6. Validating and limiting message payloads

WebSocket messages are untrusted data, even when the connection is authenticated. The client can be modified, compromised by XSS, or be a custom-written program.

### 6.1. Validate schema and data types

Example message schema:

```json
{
  "type": "chat.send",
  "requestId": "req-8f13",
  "roomId": "room-42",
  "text": "Xin chào"
}
```

The server must validate:

- The message parses cleanly according to the chosen format.
- `type` is in the allowlist.
- `requestId` has the right type and a bounded length.
- `roomId` matches the format and exists.
- `text` is a string, has a length limit, and does not exceed quota.
- No extra fields outside the schema if the protocol requires strict validation.
- Fields are validated in business context, not just JSON syntax.

Successful JSON parsing does not mean the message is valid.

### 6.2. Enforce size limits before processing

Set frame/message limits in the server or WebSocket library before parsing the full payload whenever possible. Limits should reflect actual functionality; a few-KB chat message does not need to accept tens of MB of payload.

Additionally limit:

- Messages per second per connection.
- Bytes per second per connection.
- Concurrent connections per IP, user, and tenant.
- Subscriptions/rooms per connection.
- JSON nesting depth and complexity.
- Maximum processing time per handler.

Do not enforce limits only on the frontend. A client can bypass any UI check.

### 6.3. Safe JSON validation

Example message processing:

```js
function parseClientMessage(raw, maxBytes = 16 * 1024) {
  if (typeof raw !== 'string') {
    throw new Error('Text messages are required');
  }

  if (new TextEncoder().encode(raw).byteLength > maxBytes) {
    throw new Error('Message too large');
  }

  let message;

  try {
    message = JSON.parse(raw);
  } catch {
    throw new Error('Invalid JSON');
  }

  if (!message || typeof message !== 'object' || Array.isArray(message)) {
    throw new Error('Message must be an object');
  }

  if (typeof message.type !== 'string' ||
      message.type.length > 64) {
    throw new Error('Invalid message type');
  }

  return message;
}
```

This is only the preliminary parsing and checking step. Each message type still requires full schema validation, field validation, authorization, and business limits.

### 6.4. Output encoding and XSS

If the server relays user-sent messages, the client must render the content as text or sanitize it according to context. Never insert messages directly into `innerHTML`.

Example:

```js
messageElement.textContent = receivedMessage.text;
```

WebSocket does not automatically strip malicious HTML or JavaScript from payloads. If messages contain rich text, use a parser/sanitizer designed for that format and apply CSP/Trusted Types where appropriate.

## 7. Resource limits and DoS protection

WebSocket keeps connections open for long periods. A malicious client can open many connections, send messages continuously, send oversized payloads, or cause server queues/buffers to grow without bound.

### 7.1. Connection limits

Set appropriate limits for:

- New handshakes per IP over a time window.
- Open connections per IP, account, and tenant.
- Unauthenticated connections.
- Connections per user/session.
- Total connections per node and across the cluster.

Do not rely solely on IP as an identifier because many users may share a NAT/proxy. Combine IP with user/session after authentication and define explicit exceptions for trusted infrastructure.

### 7.2. Message and byte rate limiting

Limit message rates, byte rates, and processing cost by message type. A `chat.send` message may be cheap, whereas a search or data export message can be far more expensive in CPU/DB usage.

Token bucket or leaky bucket algorithms can be used per connection, principal, and tenant. For broadcasts, limit both recipient count and payload size. When thresholds are exceeded, reject the message or close the connection according to policy; do not let the client fill server queues.

### 7.3. Payload and processing time limits

- Set `maxPayload` on the WebSocket server/library.
- Limit array element counts, JSON depth, and string lengths.
- Set timeouts for handshakes, pending authentication, and message handlers.
- Limit subscriptions and rooms per connection.
- Cancel work when the connection closes if possible.
- Avoid synchronous CPU-heavy work on the event loop.

Checking size in the application after the entire payload has been received may be too late if the library already allocated large amounts of memory. Prefer enforcing limits at the protocol/library layer.

### 7.4. Backpressure and queues

If the server sends faster than the client receives, queues can grow and consume memory. The server must:

- Monitor buffered amount or queue length.
- Cap pending outbound bytes.
- Drop stale real-time messages if business logic permits.
- Coalesce multiple updates into a single message.
- Disconnect slow clients when thresholds are exceeded.
- Avoid keeping unbounded message history in connection memory.

In the browser, `WebSocket.bufferedAmount` reports the number of bytes queued to be sent by the client. The client should pause or throttle sending when this value exceeds a threshold. This is a supplementary control; the server must still enforce independent limits.

### 7.5. Heartbeats and idle timeouts

The server can use WebSocket Ping/Pong control frames to detect dead connections or dropped networks. Browsers handle Pong automatically at the protocol layer; browser JavaScript cannot directly generate or receive control Ping/Pong frames via the standard WebSocket API.

If an application-layer heartbeat is needed, define dedicated messages like `heartbeat.ping` and `heartbeat.pong`, rate-limit them, and do not let them replace session validation.

Set a reasonable idle timeout, while avoiding closing active connections just because a proxy has a shorter timeout. Configure heartbeats, proxy idle timeouts, and client reconnects into a consistent policy.

## 8. WSS, TLS, and network infrastructure

### 8.1. Use WSS in production

`wss://` is WebSocket running over TLS. TLS protects confidentiality and integrity in transit while authenticating the server with a certificate.

In production:

- Expose only WSS endpoints.
- Use valid certificates with automated renewal.
- Do not let clients ignore certificate errors.
- Redirect/disable unencrypted WS endpoints at the appropriate infrastructure layer.
- Avoid mixed content: HTTPS pages should not connect to unencrypted WS endpoints.

WSS does not verify user permissions and does not prevent CSWSH. It protects transport, while Origin/authentication/authorization remain the application's responsibility.

### 8.2. Reverse proxies and load balancers

If WebSocket traffic passes through a proxy, the proxy must support upgrade or extended CONNECT depending on the HTTP version. For HTTP/1.1, upgrade/connection headers must be forwarded properly per the proxy product's configuration.

Verify:

- Idle timeouts and maximum connection duration.
- Connection draining during deployments.
- TLS termination and proxy-to-backend connections.
- Sticky sessions or shared session state if required by the architecture.
- Header forwarding and trust boundaries.
- Edge connection/request limits.
- Avoiding buffering incompatible with bidirectional streams.

Do not trust `X-Forwarded-For`, `X-Forwarded-Proto`, or self-declared client headers if the request has not passed through a configured trusted proxy. Only accept forwarded metadata from the exact trusted proxy hop.

### 8.3. CSP connect-src

CSP `connect-src` controls which URLs scripts can connect to using WebSocket, fetch, XHR, EventSource, and certain other APIs.

Example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.example wss://realtime.example; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

If the application uses WebSocket on the same host, declare the corresponding WSS source according to CSP and target browsers. Test in real browsers because scheme source and port interpretation must be exact.

`connect-src` restricts where JavaScript is allowed to connect; it does not authenticate users and does not replace server-side Origin checks.

### 8.4. Related security headers

In addition to CSP, consider:

- HSTS to force browsers to use HTTPS for declared hosts.
- `X-Content-Type-Options: nosniff` for appropriate HTTP resources.
- `frame-ancestors` in CSP to restrict which websites can embed the page.
- Cookie flags `Secure`, `HttpOnly`, and `SameSite`.
- Separate CORS policies for HTTP APIs called by the application.

No single generic HTTP response header replaces authorization for WebSocket messages after the handshake completes.

## 9. Subprotocols, compression, and message formats

### 9.1. Subprotocol negotiation

A subprotocol defines the message format or semantics understood by both sides. For example, `app-events-v2` can represent schema version 2.

The server must:

- Allowlist supported subprotocols.
- Reject incompatible protocols if the application requires a specific protocol.
- Never reflect arbitrary subprotocol strings into the response.
- Maintain compatibility during rollouts between client and server versions.
- Never put credentials or sensitive data into subprotocols.

### 9.2. Considering permessage-deflate

The `permessage-deflate` extension can reduce bandwidth but consumes CPU/memory and in certain designs can introduce side-channel risks when secrets and attacker-controlled data are compressed in the same context.

Enable compression only when there is a measurable need. Evaluate what data is compressed together, inspect context takeover settings, and consider disabling compression for endpoints carrying secrets or sensitive payloads.

### 9.3. Versioned message protocols

Define a clear message envelope, for example:

```json
{
  "version": 2,
  "type": "chat.send",
  "requestId": "req-8f13",
  "payload": {
    "roomId": "room-42",
    "text": "Xin chào"
  }
}
```

The server should reject unsupported versions, invalid message types, and non-conforming fields. Request IDs can be used to correlate responses and prevent duplicate business processing, but a request ID is neither a credential nor proof of authorization.

## 10. Closing connections and lifecycle management

Long-lived connections must be closed when no longer valid or when the server needs to reclaim resources.

### 10.1. Close codes

Use appropriate standard close codes and brief reasons without internal details:

| Code | Common meaning |
|---|---|
| `1000` | Normal Closure |
| `1001` | Going Away |
| `1002` | Protocol Error |
| `1003` | Unsupported Data |
| `1008` | Policy Violation |
| `1009` | Message Too Big |
| `1011` | Internal Error |

Some codes are reserved and must not be sent directly in a close frame. Check the RFC and server library before selecting a code. Never send stack traces, tokens, session IDs, or detailed authentication failure reasons in the close reason.

### 10.2. Controlled reconnects

Clients may reconnect when the network drops. Use exponential backoff with jitter, cap retry attempts, and reset backoff once the connection stabilizes.

Do not reconnect continuously at high speed when the server is overloaded or has rejected authentication. Inspect close codes and application state to distinguish transient errors from policy/credential failures.

### 10.3. Logout, revocation, and deployments

During logout, token expiration, account lock, or server deployment:

- Revoke connections associated with the session/user as needed.
- Clear runtime subscriptions and memberships.
- Cancel connection timers, queues, and background tasks.
- Send an appropriate close code and non-sensitive reason.
- Require clients to re-authenticate before reconnecting.
- Never keep old connections open once permissions have been revoked.

## 11. Server example: validating handshake before upgrade

The following example illustrates the structure using Node.js and the `ws` library. Session authentication, permission checks, and rate limiters are application components that must be implemented according to the actual system.

```js
import { WebSocket, WebSocketServer } from 'ws';

const wss = new WebSocketServer({
  noServer: true,
  maxPayload: 16 * 1024,
  perMessageDeflate: false,
});

const allowedOrigins = new Set([
  'https://app.example',
]);

function rejectUpgrade(socket, status, reason) {
  if (socket.destroyed) return;

  socket.end(
    'HTTP/1.1 ' + status + ' ' + reason + '\r\n' +
    'Connection: close\r\n' +
    'Content-Length: 0\r\n' +
    '\r\n'
  );
}

server.on('upgrade', async (request, socket, head) => {
  try {
    const url = new URL(request.url, 'https://app.example');

    if (url.pathname !== '/realtime') {
      rejectUpgrade(socket, 404, 'Not Found');
      return;
    }

    const origin = request.headers.origin;
    if (!origin || !allowedOrigins.has(origin)) {
      rejectUpgrade(socket, 403, 'Forbidden');
      return;
    }

    const principal = await authenticateSession(request);
    if (!principal) {
      rejectUpgrade(socket, 401, 'Unauthorized');
      return;
    }

    if (!await mayOpenRealtime(principal)) {
      rejectUpgrade(socket, 403, 'Forbidden');
      return;
    }

    wss.handleUpgrade(request, socket, head, (ws) => {
      ws.principal = principal;
      wss.emit('connection', ws, request);
    });
  } catch {
    rejectUpgrade(socket, 400, 'Bad Request');
  }
});
```

Key points to preserve:

- Validate path and Origin before upgrading.
- Authenticate the session on the server; do not take a user ID from the query string.
- Verify permission to open the realtime endpoint.
- Configure payload limits directly on the WebSocket server.
- Disable compression unless needed and risk-assessed.
- Never return internal exception details to the client.

This skeleton illustrates the order of checks. In a real application, handle already-closed sockets, per-IP handshake limits, subprotocol validation, authentication timeouts, and session revocation integration.

### 11.1. Handling messages after connecting

Conceptual example:

```js
wss.on('connection', (ws) => {
  ws.on('message', async (data, isBinary) => {
    try {
      if (isBinary) {
        ws.close(1003, 'Unsupported data');
        return;
      }

      const message = parseClientMessage(data.toString());

      if (!messageRateLimiter.allow(ws.principal.id)) {
        ws.close(1008, 'Rate limit exceeded');
        return;
      }

      await dispatchAuthorizedMessage(ws.principal, message, ws);
    } catch (error) {
      // Log redacted metadata; do not log raw payloads or tokens.
      auditWebSocketFailure({
        userId: ws.principal?.id,
        category: classifyWebSocketError(error),
      });

      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: 'error',
          code: 'MESSAGE_REJECTED',
        }));
      }
    }
  });
});
```

`dispatchAuthorizedMessage` must perform schema validation and authorization for each message type, resource, and tenant. Do not let a generic function dynamically execute methods based on client data.

## 12. Logging, monitoring, and incident response

A WebSocket can stay open for hours. Logging only at handshake time is insufficient to detect message abuse or connections kept open after session revocation.

### 12.1. What should be logged?

You can log:

- Connection open/close timestamps.
- Validated Origin (per logging policy).
- Authentication outcome and generalized reason category.
- Appropriate internal principal ID, without credentials.
- Message/byte counts, message types, and grouped latencies.
- Close codes, timeouts, and rate-limit events.
- Connection counts per node, user, and tenant.
- Authorization denials by action/resource category.

### 12.2. Do not log sensitive data

Do not log:

- Session cookies, access tokens, refresh tokens, or tickets.
- Raw query strings that may contain credentials.
- Chat content, personal payloads, or files unless there is a business need and explicit retention policy.
- Full authentication headers.
- Stack traces or internal details in messages returned to clients.

If message investigation is needed, log request ID, type, size, outcome, and correlation ID instead of raw payloads. Redact at the edge, proxy, APM, and application; redacting only at the final logger is not enough.

### 12.3. Metrics to monitor

- Handshake success/rejections by Origin and endpoint.
- Connection count and connection duration.
- Pending unauthenticated connections.
- Message rate, byte rate, and payload-size distribution.
- Authorization denials and schema-validation failures.
- Close code distribution.
- Event-loop lag, CPU, memory, and queue/buffer growth.
- Reconnect rates and proxy timeouts.
- Session revocation propagation delay.

Create alerts for anomalous spikes, while avoiding alerting on every single malformed message if it creates excessive noise.

### 12.4. When abuse is detected

1. Identify the affected endpoint, Origin, principal, node, and message types.
2. Temporarily throttle or block malicious Origins or narrow the endpoint per operational procedures.
3. Revoke compromised sessions/tickets and close associated sockets.
4. Inspect auth failures, message types, channel subscriptions, and volume.
5. Verify whether private data was sent to unauthorized Origins.
6. Check reverse proxy, WAF, load balancer, and logs to trace the source of handshakes/messages.

## 13. Troubleshooting WebSocket security issues

### 13.1. Handshake returns 403

Check:

- Does the Origin match the exact scheme, host, and port?
- Is the Origin in the exact allowlist for the environment?
- Did a proxy modify or strip headers?
- Is the request from a browser extension, sandboxed frame, or `Origin: null`?
- Did the endpoint confuse a public hostname with an internal hostname?

Do not fix this by allowing all Origins. Identify the exact legitimate page and update the allowlist through review.

### 13.2. Handshake returns 401 or 403 even when the user is logged in

Check whether the cookie is sent, whether the session expired, whether path/domain/SameSite match, and whether the proxy forwards cookies. If using a ticket, verify expiry, audience, single-use status, and clock skew.

Do not put long-lived tokens into the query string for quick testing in production.

### 13.3. Connection opens but messages are rejected

The handshake only authenticates the connection. Check message schema, message type, resource ACL, tenant context, subscription permissions, and session expiration. Inspect generalized error codes alongside server-side audit events.

### 13.4. Connections close frequently

Check heartbeats, idle timeouts, proxy timeouts, load balancer draining, network switching, and client reconnect policies. Correlate close codes with connection lifetimes.

### 13.5. Client cannot connect from an HTTPS page

Check whether the URL uses `wss://`, whether the certificate is valid, whether CSP `connect-src` allows the endpoint, and whether the proxy supports WebSocket upgrade/extended CONNECT.

### 13.6. Messages are delayed or memory grows

Check backpressure, queue length, consumer speed, broadcast fan-out, message size, compression, and subscription counts. Throttle sending or close slow clients per policy instead of growing buffers indefinitely.

## 14. Practice A — Testing Origin allowlist and CSWSH

Perform this on two test origins you control, without using real sessions or user data.

### Step 1: Create two pages

- WebSocket application: `https://app.dev.example`.
- Untrusted test page: `https://attacker.dev.example`.

The application opens `wss://app.dev.example/realtime` using a test session cookie.

### Step 2: Allow only the application Origin

The server accepts only:

```text
https://app.dev.example
```

From the application page, open a WebSocket and verify the handshake succeeds.

### Step 3: Test from the untrusted page

From `https://attacker.dev.example`, try opening the same endpoint. Observe the server rejecting the handshake because the Origin is not in the allowlist.

### Step 4: Test invalid cases

Try these values in the test environment:

- `http://app.dev.example`.
- `https://app.dev.example:8443`.
- `https://app.dev.example.attacker.invalid`.
- `null` or missing Origin.

Expected result: only the approved exact origin is accepted. Do not use wildcards to make the lab pass.

## 15. Practice B — Testing per-message authentication and authorization

Use two test accounts with different permissions and two simulated rooms/tenants.

1. Log in as account A and open a WebSocket.
2. Verify the server binds principal A to the connection.
3. Send a subscribe message for room A that the user is permitted to access.
4. Send a subscribe message for room B that the user is not permitted to access.
5. Change `userId` or `tenantId` in the payload to another account's value.
6. Verify the server still uses the authenticated principal and denies the unauthorized action.
7. Revoke A's membership while the socket remains open and try sending more messages.
8. Verify permissions are updated or the connection is closed per policy.

Expected result: authentication establishes identity; authorization is checked per action/resource and takes effect when permissions change.

## 16. Practice C — Testing payloads, rate limits, and backpressure

In staging:

1. Send a valid JSON message and verify the server handles it properly.
2. Send malformed JSON, missing fields, unknown message types, and wrongly typed fields.
3. Send a message exceeding the configured byte limit.
4. Send messages faster than the rate limit during the test window.
5. Simulate a slow consumer to observe queues/buffers.
6. Verify the server rejects or closes the connection per policy without unbounded memory growth.
7. Verify logs contain only redacted metadata, with no raw tokens or sensitive payloads.

Do not run stress tests on production. Use fake data, cap the load, and monitor staging resources.

## 17. Practice D — Testing TLS, CSP, and session revocation

1. Open the application over HTTPS.
2. Verify the client connects via `wss://` with a valid certificate.
3. Test a CSP `connect-src` that disallows the endpoint and observe the browser blocking the connection.
4. Add the exact WSS endpoint to the policy and verify the connection works.
5. Open a socket with a test session.
6. Log out or revoke the session on the server.
7. Verify the server closes the socket or rejects subsequent messages.
8. Verify client reconnect requires fresh authentication and cannot reuse an old ticket.

## 18. WebSocket security review checklist

| Item | Question to answer |
|---|---|
| Transport | Does production use WSS exclusively with verified certificates? |
| Handshake | Are path, method, version, Origin, and subprotocol validated? |
| Origin | Is there an exact scheme/host/port allowlist; are unknown, null, or missing Origins rejected per policy? |
| CSWSH | Are session cookies protected and is Origin validation enforced on the server? |
| Authentication | Is the connection bound to a verified principal? |
| Ticket | Are tickets short-lived, single-use, audience-bound, and redacted from logs? |
| Session | Do expiry, logout, revocation, and account lock close/downgrade connections? |
| Authorization | Is every message/action/resource checked for permissions? |
| Tenant | Are client-sent tenant IDs untrusted; is broadcast/fan-out isolated? |
| Schema | Are message type, fields, types, lengths, and version validated? |
| Payload | Is max frame/message size enforced at the protocol/library layer? |
| Rate | Are handshake, connection, message, and byte rates limited? |
| Backpressure | Are queues/buffers bounded and slow consumers handled? |
| Heartbeat | Are Ping/Pong, idle timeouts, and proxy timeouts aligned? |
| Compression | Has `permessage-deflate` been assessed against payloads and secrets? |
| CSP | Does `connect-src` permit only necessary WebSocket endpoints? |
| Proxy | Are Upgrade/extended CONNECT, TLS termination, and forwarded headers configured trustworthily? |
| Logging | Are cookies, tokens, tickets, raw payloads, and query secrets excluded from logs? |
| Monitoring | Are handshake, close code, latency, rate limit, and resource metrics tracked? |
| Testing | Have wrong Origins, CSWSH, authz denials, oversized payloads, rates, and revocation been tested? |
| Recovery | Are there procedures for closing connections, revoking credentials, and rolling back? |

## 19. Self-check questions

**1.** How does WebSocket differ from regular HTTP requests?  
**Answer:** After the handshake, WebSocket maintains a bidirectional connection so the client and server can send messages over the same connection.

**2.** Which status does an HTTP/1.1 WebSocket handshake typically return on success?  
**Answer:** `101 Switching Protocols`.

**3.** Does WebSocket use CORS preflight like fetch?  
**Answer:** No. The server must validate Origin itself during the handshake; `Access-Control-Allow-Origin` does not replace this mechanism.

**4.** What components make up an Origin?  
**Answer:** Scheme, host, and port.

**5.** What is CSWSH?  
**Answer:** A malicious website opens a WebSocket to a server using the user's browser and exploits automatically sent cookies/sessions if the server lacks Origin checks and proper authentication.

**6.** Does Origin validation replace authentication?  
**Answer:** No. Origin identifies the initiating page in the browser; the server must still authenticate the user or client.

**7.** Why should long-lived access tokens not be placed in the WebSocket URL?  
**Answer:** URLs can appear in proxies, access logs, telemetry, and monitoring systems, exposing credentials.

**8.** Does an authenticated handshake mean every message is permitted?  
**Answer:** No. The server must authorize every message, action, and resource.

**9.** Why must tenant/resource IDs be verified from a trusted source?  
**Answer:** Clients can tamper with payloads to access another user's or tenant's data.

**10.** How can WebSocket be DoS'd?  
**Answer:** Opening too many connections, sending oversized messages/payloads, sending too rapidly, or causing unbounded queue/buffer growth.

**11.** Which CSP directive restricts where scripts can open WebSockets?  
**Answer:** `connect-src`.

**12.** Why must a socket be closed when a session is revoked?  
**Answer:** Long-lived connections can retain old principals or permissions after the session is no longer valid.

## Key takeaways

**WebSocket security requires checking both the handshake and every message throughout the connection's lifetime.** Use WSS to protect transport, an exact Origin allowlist to prevent CSWSH from browser contexts, authentication to establish the principal, and per-action/per-resource authorization. CORS response headers do not replace Origin validation in the WebSocket handshake.

Treat every message as untrusted input: validate schema, size, permissions, and rate. Limit connections, queues, heartbeats, and processing time to prevent DoS; manage logout, session revocation, proxy timeouts, and updates explicitly. Restrict endpoints with CSP `connect-src`, redact credentials in logs, and test invalid Origins, tenant isolation, oversized payloads, rate limits, and session revocation in staging.
