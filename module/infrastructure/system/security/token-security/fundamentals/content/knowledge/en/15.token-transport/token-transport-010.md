# WebSocket or SSE tokens

An order-tracking app uses **WebSockets** for instant notifications, while a reporting page uses **Server-Sent Events (SSE)** to display processing progress. Both maintain connections far longer than a typical HTTP request. When adding authentication, developers are easily tempted to put access tokens in URLs, ignore token expiration once the connection opens, or check permissions only at startup and then broadcast events across every tenant. Every one of these mistakes can cause **token exposure, replay, or cross-privilege data access**.

This lesson belongs to the **Token transport** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The goal is to understand how to transport and verify access tokens over WebSockets and SSE in OAuth 2.0/OpenID Connect (OIDC): choosing among session cookies, `Authorization` headers, and short-lived tickets; validating JWT/opaque tokens, issuer, audience, and scope; securing the transport channel; handling connections after token expiration or revocation; authorizing every subscription, room, and event; and defending against token theft or replay.

## 1. New challenges when moving from REST to long-lived connections

In REST, each request is largely independent: the client sends `Authorization: Bearer ...`, the resource server verifies the access token, checks endpoint permissions, and closes the response. WebSockets and SSE introduce a **connection lifecycle**:

- **WebSockets** start with an HTTP handshake and upgrade into a bidirectional channel. After the handshake, traffic flows as **WebSocket frames/messages**, not a fresh HTTP request per message.
- **SSE** uses a streaming HTTP response, typically a `GET` with `Content-Type: text/event-stream`. The server pushes events unidirectionally; clients still use separate HTTP requests or another channel to send commands.
- A connection can **outlive the access token** used to establish it.
- Permissions for a subscription, room, tenant, or record can **change while the connection remains open**.
- Automatic reconnections can trigger **fresh authentication demands**, requiring proper handling when sessions expire or get revoked.

**Central question:** is the token evaluated at the **handshake**, in the **first message**, on **reconnect**, or on **every action/event**? The answer depends on protocol and design, yet every point consuming credentials must enforce a clear trust boundary.

## 2. Comparing WebSocket, SSE, and HTTP APIs

| Criterion | HTTP REST | WebSocket | SSE |
|---|---|---|---|
| Communication channel | Request/response | Bidirectional frames after handshake | Unidirectional server → client HTTP streaming |
| Initialization phase | HTTP request | HTTP Upgrade/handshake or equivalent HTTP mechanism | HTTP GET starting the stream |
| Can browsers set custom `Authorization` header? | Yes via `fetch` | **No** via the standard browser WebSocket constructor | **No** via the standard `EventSource` constructor |
| Session cookies | Yes, per browser policy | Can be sent on the handshake | Can be sent per credentials/cookie rules |
| Token recipient | API/RS | Handshake endpoint or message authentication layer | HTTP endpoint serving the stream |
| Ongoing authorization | Every request | Policy needed per message, subscription, and room | Policy needed to select/filter each emitted event |
| Token expiration after connect | Next request re-validates | **Does not auto-close** when `exp` passes | **Does not auto-stop** stream when `exp` passes |
| Reconnect | App initiates explicitly | App usually implements manually | `EventSource` has built-in reconnect |
| Specific risks | CSRF/XSS/logged headers | Cross-Site WebSocket Hijacking, handshake token leaks, room privilege escalation | Tokens in URLs, cross-tenant streams, `Last-Event-ID` and reconnect |

**Note:** Non-browser WebSocket clients can configure `Authorization` headers depending on the library. The "cannot set custom headers" limitation in the table applies specifically to the **browser WebSocket API**, not to the WebSocket protocol across all client types.

## 3. Trust model: the token is only part of the decision

In OAuth 2.0:

- The **Authorization Server (AS)** issues access tokens to clients, bounding audience, scope, lifetime, and grant.
- The **Client** presents the access token using a method supported by the endpoint.
- The **Resource Server (RS)** validates the token and enforces authorization before opening the connection or emitting messages.
- **OIDC ID tokens** let clients verify user authentication; **refresh tokens** go to the AS token endpoint. Never send either to WebSocket/SSE endpoints in place of an access token.

```mermaid
flowchart TD
    C[Browser / Mobile / Service Client] -->|Token or session| H[WebSocket handshake / SSE GET]
    H --> V{Verify credential against trust anchor}
    V -- No --> D[Do not open connection]
    V -- Yes --> A{Issuer, audience, type, time, scope}
    A -- No --> D
    A -- Yes --> S[Establish principal and connection context]
    S --> Q{Authorized to subscribe to room/tenant/resource?}
    Q -- No --> E[Reject subscription/event]
    Q -- Yes --> P[Receive/send authorized data]
    P --> L{Session, grant, and permissions still valid?}
    L -- No --> X[Close connection / stop stream]
    L -- Yes --> P
```

**Never trust a token string merely because it "looks like a JWT."** When receiving a JWT access token, the RS must verify its signature against configured trusted issuer keys, algorithm/key policies, `iss`, `aud`, `exp`/`nbf`, token type, and profile claims. When receiving an opaque token, the RS uses introspection or trusted state lookup from the AS to check `active` and required metadata.

**Do not confuse validation with authorization:** a valid token with `scope=orders.read` must still be denied subscription to another tenant's order room.

## 4. Browser WebSockets: cannot set Authorization headers in the constructor

The standard JavaScript WebSocket API looks like:

```javascript
const socket = new WebSocket(
  "wss://realtime.example.test/ws/orders",
  ["orders.v1"]
);
```

The second argument is a **list of subprotocols**, not an options object holding HTTP headers. Browsers offer no standard `new WebSocket(url, { headers: ... })` interface to set `Authorization: Bearer ...`. The following snippet **is not valid browser API usage**:

```javascript
// NOT valid standard browser WebSocket usage.
new WebSocket("wss://realtime.example.test/ws", {
  headers: { Authorization: "Bearer SOME_ACCESS_TOKEN" }
});
```

Used alternatives include:

1. **Secure session cookies** on the handshake, especially with a BFF/session backend.
2. **Short-lived, single-use dedicated tickets** issued over an authenticated HTTP endpoint; the handshake carries the ticket rather than longer-lived access/refresh tokens.
3. **Authentication in the first WebSocket message**, provided the server keeps unauthenticated connections restricted and blocks all subscriptions/actions until verified.
4. **`Authorization` headers** when the client is non-browser and the library/infrastructure supports them.

**Never abuse `Sec-WebSocket-Protocol` to smuggle an access token.** That header is meant for subprotocol negotiation. Some apps use it as a workaround, yet tokens can leak into handshake logs, be echoed back as the chosen protocol name, hit syntax constraints, and clash with real subprotocol handling. Any custom mechanism requires explicit security design and review; it is not a safe default.

## 5. WebSockets via session cookies: benefits and CSWSH

In apps with backend-managed sessions, browsers can send matching cookies when opening a WebSocket. The backend validates the **server-issued cookie/session** and binds the principal to the connection.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant APP as BFF / Session Backend
    participant WS as WebSocket Endpoint
    B->>APP: Sign in over HTTPS
    APP-->>B: Set-Cookie session HttpOnly, Secure, SameSite
    B->>WS: WebSocket handshake + allowed cookie
    WS->>APP: Verify authenticated session
    APP-->>WS: Principal / session state
    WS->>WS: Check Origin allowlist and connection policy
    WS-->>B: Upgrade succeeds if valid
    B->>WS: Subscribe orders/42
    WS->>WS: Check permission on orders/42
    WS-->>B: Emit authorized events only
```

**Benefit:** browser JavaScript never needs to read OAuth access or refresh tokens when the BFF holds them server-side. `HttpOnly` cookies keep credentials out of direct JavaScript access.

**Specific risk:** Cross-Site WebSocket Hijacking (**CSWSH**). A malicious website can open a WebSocket to the target app from the victim's browser. If the browser automatically attaches the session cookie and the server checks only the cookie, the malicious page can read or send messages over the upgraded WebSocket.

### Steps to protect cookie-based connections

- **Validate the `Origin` header on the server** against an allowlist of accepted web origins. Browsers send `Origin` on handshakes, yet **non-browser clients can spoof or omit `Origin`**; Origin checking protects browser flows and does not replace authentication.
- **Verify the session/cookie is genuinely active** before upgrading, not merely that a cookie exists.
- **Apply CSRF/CSWSH policies** suited to the application model, using dedicated handshake tokens where necessary rather than relying solely on `SameSite`.
- **Scope cookies tightly** with appropriate `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` attributes, avoiding session sharing with untrusted subdomains.
- **Never treat CORS as a WebSocket firewall.** WebSocket handshakes do not enforce `fetch`-style CORS; the server must enforce `Origin` policy itself.
- **Still authorize every message/subscription after the handshake**, never assuming every room belonging to the same user is permitted.

Concise handshake request example:

```http
GET /ws/orders HTTP/1.1
Host: realtime.example.test
Upgrade: websocket
Connection: Upgrade
Origin: https://app.example.test
Cookie: __Host-session=SESSION_PLACEHOLDER
Sec-WebSocket-Key: PLACEHOLDER_BASE64_KEY
Sec-WebSocket-Version: 13
```

This illustrates an HTTP/1.1 Upgrade rather than a verbatim full handshake. WebSockets over HTTP/2 work slightly differently depending on infrastructure; session and Origin protections remain mandatory in every case. Never write raw cookies, `Authorization` headers, or unmasked tickets to access logs.

## 6. Short-lived, single-use WebSocket tickets

When a client must authenticate via a Bearer access token yet the browser WebSocket API cannot set `Authorization`, an effective pattern is **exchanging the access token for a WebSocket-specific ticket** over an authenticated HTTP call.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant T as Ticket Service
    participant AS as Authorization Server
    participant WS as WebSocket Gateway
    B->>T: POST /realtime/ws-ticket with session/bearer auth
    T->>AS: Verify access token if needed
    AS-->>T: Verified state and claims
    T->>T: Check scope, tenant; issue short-TTL random ticket
    T-->>B: One-time ticket
    B->>WS: WSS handshake with ticket
    WS->>T: Atomically consume ticket
    T-->>WS: Principal, audience, scope, tenant, and expiry
    WS->>WS: Check Origin, policy, and enforce single-use
    WS-->>B: Connection opened
```

The ticket **must not be treated as a general OAuth access token**. It is an internal capability/credential scoped strictly for a specific channel:

| Attribute | Example | Why Is It Needed? |
|---|---|---|
| `ticket_digest` | Digest/HMAC of the ticket string | Avoids storing plaintext tickets in lookup stores when unnecessary. |
| `audience` | `realtime-ws` | Prevents using the ticket against other HTTP APIs. |
| `subject_ref` and `client_ref` | Verified principal | Never rely on a browser-asserted user ID. |
| `scope/permissions` | `orders.events.read` | Scoped solely to the specific realtime use case. |
| `tenant_id`, `resource_limits` | Tenant and permitted subscription types | Bounds what data the connection can receive. |
| `issued_at`, `expires_at` | E.g., 20-second TTL | Shrinks the ticket theft window. |
| `consumed_at` or CAS state | Unused / consumed | Ensures one ticket initializes at most one connection. |
| `session_ref` or `grant_ref` | Linked session/grant | Enables easy invalidation on logout or revocation. |

**A 20-second TTL is only an example**, not a mandatory standard. Lifetimes should be long enough for legitimate handshakes while remaining tight relative to risk. Generate tickets with a high-entropy CSPRNG, **consume atomically** so concurrent handshakes cannot both succeed on one ticket, and forbid changing tenant/room post-issuance unless policy allows it.

### Can the ticket go in the URL?

Technically, a browser can open a WebSocket with a ticket in the query string:

```javascript
async function connectWithTicket() {
  const response = await fetch("/api/realtime/ws-ticket", {
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRF-Token": getCsrfToken() }
  });
  if (!response.ok) throw new Error("Cannot issue realtime ticket");

  const body = await response.json();
  const url = new URL("wss://realtime.example.test/ws/orders");
  url.searchParams.set("ticket", body.ticket);

  const ws = new WebSocket(url.toString(), ["orders.v1"]);
  return ws;
}
```

`getCsrfToken()` and the ticket endpoint are **application-implemented** components; the example assumes browser session cookies and CSRF tokens. If the client holds an access token, the HTTP call issuing the ticket can send `Authorization` via `fetch` per contract. **Never put raw access or refresh tokens into WebSocket URLs.**

A ticket in a URL **can still leak** into web server/gateway access logs, traces, observability, debuggers, and monitoring tools. Therefore:

- Block or redact ticket query parameters across logs, traces, and metrics.
- Connect strictly over `wss://`; never use `ws://` for protected traffic over the Internet.
- Issue tickets solely to verified principals/tokens, bound strictly to purpose, audience, and permissions.
- Keep TTL short, enforce single-use, and **reject any replay** after consumption.
- Never share tickets via links, emails, or analytics, and never accept them at other APIs.
- When a ticket expires or fails, request a fresh ticket with valid credentials rather than extending TTLs or skipping validation.

**Tickets reduce the value of a URL-exposed credential without eliminating URL risk completely.** If session cookies already fit cleanly and securely, cookies can replace tickets depending on your trust boundaries and app architecture.

## 7. WebSocket authentication via the first message

Some systems accept the handshake first, then have the client send an application-level `AUTH` message:

```json
{
  "type": "AUTH",
  "access_token": "ACCESS_TOKEN_PLACEHOLDER"
}
```

The server must transition from `UNAUTHENTICATED` to `AUTHENTICATED` only after validating the access token; all prior `SUBSCRIBE`, `PUBLISH`, `JOIN_ROOM`, or `SEND` messages must be rejected.

```mermaid
stateDiagram-v2
    [*] --> CONNECTED_UNAUTHENTICATED
    CONNECTED_UNAUTHENTICATED --> AUTHENTICATED: AUTH token verified
    CONNECTED_UNAUTHENTICATED --> CLOSED: Missing/invalid token or auth timeout
    AUTHENTICATED --> SUBSCRIBED: Authorized room subscription
    SUBSCRIBED --> AUTHENTICATED: Unsubscribe
    AUTHENTICATED --> CLOSED: Expiry/revoke/logout/close
    SUBSCRIBED --> CLOSED: Revoked or denied
    CLOSED --> [*]
```

**Risks to mitigate:** handshakes are accepted before identity is known, exposing resource exhaustion vectors; tokens can appear in message tracing; enforce strict auth timeouts, connection caps, message size limits, rate limits, and backpressure. Never push sensitive data to an unauthenticated socket.

Do not rely on clients attaching a token field in **every message** as unverified self-asserted identity. Keep the verified principal in the connection context and enforce per-action authorization; when re-authentication is required, build a dedicated protocol/state machine preventing unauthorized privilege switches.

## 8. SSE: native EventSource cannot set Authorization headers

SSE is commonly used to stream processing progress, notifications, or status feeds. Browsers consume events via:

```javascript
const source = new EventSource("/api/orders/events");

source.addEventListener("order-updated", (event) => {
  const data = JSON.parse(event.data);
  renderOrderUpdate(data);
});
```

The native browser `EventSource` does not let JavaScript attach custom `Authorization: Bearer ...` headers. For **same-origin** requests, matching cookies can be sent automatically per browser policy. For **cross-origin** requests with credential cookies, set `withCredentials: true` and configure valid CORS on the server:

```javascript
const stream = new EventSource(
  "https://realtime.example.test/api/orders/events",
  { withCredentials: true }
);
```

For credentialed cross-origin requests, the server cannot respond with `Access-Control-Allow-Origin: *`; it must allow the specific origin and set `Access-Control-Allow-Credentials: true` per CORS. Cookies remain governed by `SameSite`, `Secure`, and browser cookie rules. **`withCredentials: true` does not grant access on its own** and does not guarantee cookies will be sent in every environment.

### What does an SSE server return?

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache, no-store
X-Accel-Buffering: no

id: evt-941
event: order-updated
data: {"orderId":"42","status":"SHIPPED"}

```

Illustrative response; buffering-control headers like `X-Accel-Buffering` depend on the specific proxy rather than being universal SSE requirements. Each event ends with a blank line. Never embed access/refresh tokens or unauthorized data inside `data:`, `id:`, or event names.

SSE remains a long-lived HTTP response. **Once HTTP 200 is sent and streaming begins, the server cannot retroactively change that response's status to 401** when the token expires; it must close/stop the stream and re-evaluate when the client opens a new request.

## 9. SSE with bearer access tokens: two implementation paths

When using Bearer access tokens instead of session cookies, two approaches are common.

### Approach A — using `fetch` streaming instead of native EventSource

`fetch` can send standard HTTP `Authorization` headers and read the response body as a stream:

```javascript
async function startAuthorizedEventStream(accessToken, signal) {
  const response = await fetch("/api/orders/events", {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "text/event-stream"
    },
    cache: "no-store",
    signal
  });

  if (!response.ok || !response.body) {
    throw new Error("Stream unavailable or not authorized");
  }

  const reader = response.body.getReader();
  try {
    while (true) {
      const item = await reader.read();
      if (item.done) break;
      // Pass bytes to a spec-compliant SSE parser before handling events.
      processEventStreamChunk(item.value);
    }
  } finally {
    reader.releaseLock();
  }
}
```

`processEventStreamChunk` is **application-provided**; this example only shows sending the Bearer header. Using `fetch` manually means the app must handle **compliant SSE parsing, reconnection, retries, `Last-Event-ID`, token refresh, stream cancellation, and error handling**. Never assume each read chunk equals one complete event; events can span multiple chunks.

### Approach B — using cookies or short-lived tickets for EventSource

Behind a BFF/session backend, `EventSource` can authenticate with session cookies. If tickets are required, the client obtains a ticket via an authenticated `POST`, then opens an `EventSource` URL carrying the short-lived, single-use ticket:

```javascript
async function openTicketedSse() {
  const response = await fetch("/api/realtime/sse-ticket", {
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRF-Token": getCsrfToken() }
  });
  if (!response.ok) throw new Error("No SSE ticket");

  const body = await response.json();
  const url = new URL("/api/orders/events", window.location.origin);
  url.searchParams.set("ticket", body.ticket);
  return new EventSource(url.toString());
}
```

Just like WebSockets, **a ticket in a query string remains a secret** subject to logging. Enforce redaction and one-time/short-lived semantics. An SSE-specific challenge is that **`EventSource` reconnects automatically** and may replay the same URL/ticket; if the ticket is truly **one-time**, automatic reconnect fails. Design explicitly: e.g., when a stream drops, close `EventSource` and fetch a fresh ticket over an authenticated endpoint, or use session cookies instead of tickets. Never disable single-use enforcement to "fix reconnect" without addressing replay risks.

**Never place raw access tokens or long-lived refresh tokens in SSE queries.** Query tokens leak straight into URL logs, monitoring, and debugging tools; tickets must never become "pseudo-access-tokens" accepted across general APIs.

## 10. SSE `Last-Event-ID` and authorization when replaying events

SSE supports an `id:` field on events. On reconnect, browser `EventSource` can send `Last-Event-ID` so the server resumes from a known point.

```text
event: order-updated
id: evt-941
data: {"orderId":"42","status":"SHIPPED"}

event: order-updated
id: evt-942
data: {"orderId":"43","status":"PAID"}

```

**An Event ID is not an access token, session ID, or authorization grant.** The server must never blindly replay every event after `evt-941` merely because the client sent `Last-Event-ID: evt-941`. Always:

- Verify the **current credential** on reconnect.
- Check the principal's permissions across the **replayed event set**, including per-event tenant/owner/ACL rules.
- Scope event cursors to the matching stream/tenant/channel; never let a client-supplied cursor jump to another stream.
- Cap retention/replay windows and replayed event counts to avoid unbounded queries or leaking out-of-scope history.
- Expect duplicates/delays per application semantics; `Last-Event-ID` does not guarantee business exactly-once delivery.
- Never embed credentials, internal data, or exploitable identifiers inside `id` values.

If a user loses permission to view an order after the stream started, historical events during replay must still be filtered out or the stream denied per policy. Events already delivered to a client **cannot be "clawed back"** merely by revoking a token.

## 11. WebSocket/SSE authorization by room, channel, and tenant

A frequent mistake is validating the token properly yet binding the principal to a connection permitted to subscribe to any room. For instance, a WebSocket client sends:

```json
{
  "type": "SUBSCRIBE",
  "channel": "tenant-b/orders",
  "orderId": "42"
}
```

The verified token carries `sub=user-a`, `scope=orders.read`, and `tenant_id=tenant-a`. **Never allow subscribing to `tenant-b`** unless policy explicitly authorizes cross-tenant access.

Sample decision matrix:

| Step | Question | On Failure |
|---|---|---|
| Token validation | Are JWT signature/introspection, issuer, audience, timestamps, and token type valid? | Refuse to open or terminate connection. |
| Endpoint authorization | Does the token hold `orders.events.read` or required policy scope? | Deny subscription or SSE stream. |
| Room authorization | May the principal join this channel/room per tenant and role? | Reject `SUBSCRIBE` or matching stream. |
| Resource authorization | Is the principal allowed to view `orderId=42`? | Do not emit events for that record. |
| Ongoing policy | Did permissions change, session/grant get revoked, or user log out? | Evict subscription, stop emitting, or close connection. |
| Message action | If WebSocket supports `PUBLISH`/`SEND`, is the principal authorized for that action? | Reject each unauthorized action individually. |

**Never trust room IDs, tenant IDs, or user IDs merely because a client included them in a message.** Those fields are **resource request inputs** requiring lookup and authorization against the trusted principal.

When WebSockets use STOMP, the server must protect not only `CONNECT` but also `SUBSCRIBE`, `SEND`, and destination mappings. `StompHeaders`, `simpDestination`, or self-asserted user fields in frames are not proof of authorization. In Spring Messaging, use appropriate authorization managers/interceptors binding destinations to the authenticated principal and business policy.

## 12. Token expires while the connection stays open

**This is the most serious lifecycle error:** the RS checks JWT `exp` during a WebSocket handshake at 09:00, yet the connection stays open until 12:00. The JWT expired at 09:15; if the server applies no post-handshake enforcement, the connection keeps streaming sensitive data for hours.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as WebSocket / SSE Server
    participant AS as Authorization Server
    C->>RS: Handshake/GET with AT expiring at 09:15
    RS->>RS: Verify AT at 09:00
    RS-->>C: Connection opened
    Note over C,RS: 09:15 AT expires
    RS->>RS: Timer/policy detects token expiry or state change
    RS-->>C: Close connection / stop SSE stream
    C->>AS: Refresh token via token endpoint (if valid)
    AS-->>C: New access token
    C->>RS: Open new connection with fresh credential
    RS->>RS: Re-validate and re-authorize
```

Strategies to combine:

1. **Close at `exp`:** upon detecting JWT expiration, close the WebSocket or SSE stream; the client reconnects using a valid access token or session.
2. **In-protocol re-authentication:** define dedicated token-update/reauth messages if the app must preserve the socket, verifying the new token before extending rights and preventing downgrades or privilege confusion.
3. **Maximum connection lifetime:** close unconditionally after a max duration, even if the backend session remains active.
4. **Periodic or pre-sensitive-event state/grant checks:** required for rapid revocation detection, keeping introspection/cache TTLs in mind.
5. **Push revoke/disable events:** upon reliable signals from the AS or session store, evict principals from rooms or close connections immediately across all nodes.

There is no single rigid rule stating "every WebSocket must drop at exact `exp`" across every architecture. However, an application must **explicitly define** when streaming privileges expire and test that enforcement. Never assume handshake-time validation covers the entire connection lifetime.

## 13. Revocation, logout, and multi-node connections

When a refresh token is revoked or a user logs out, already-issued JWT access tokens may remain within `exp` at an RS **if the RS only verifies signatures**. An opaque token may return `active=false` on fresh introspection, though cached `active=true` entries can delay detection.

For long-lived connections, systems need additional mechanisms:

| Mechanism | Benefit | Limitation |
|---|---|---|
| **Token-expiry timer** | Prevents holding connections past known `exp`. | Does not detect early revocation by itself. |
| **Session/grant revocation events** | Rapidly locates and closes affected connections. | Requires a reliable pub/sub bus reaching all nodes. |
| **Periodic session/grant checks** | Confirms privileges still exist. | Adds load and leaves a polling delay window. |
| **Per-subscription/event authorization** | Stops emitting data once object permissions change. | Evaluation overhead; requires accurate policy/caches. |
| **Distributed connection registry** | Tracks and terminates connections across gateways/pods. | Requires consistency, cleanup, and dead-node handling. |
| **Short-lived connections** | Bounds the active privilege window. | Increases handshake and reconnect frequency. |

### WebSockets

When rejecting a token during the **HTTP handshake**, return the appropriate HTTP status (typically `401` or `403`) and **do not upgrade**. Once upgraded, you cannot send an HTTP `401` for a frame. Close the WebSocket with an appropriate close status, such as **1008 — Policy Violation**, on policy breaches. Keep close codes and reasons consistent without leaking tokens or sensitive permission details.

### SSE

Before streaming begins, return HTTP `401/403` on validation or authorization failure. Once `200 text/event-stream` has started, the server can only **stop emitting and close the response**, or send a non-sensitive application event signaling status if defined by protocol. Because browser `EventSource` auto-reconnects, re-verify credentials on reconnect rather than resuming simply because `Last-Event-ID` is present.

**Note:** per the EventSource spec, a server can return HTTP `204 No Content` on a reconnect request to tell the client to stop reconnecting. Never assume an application event named `logout` automatically stops `EventSource`; client code must handle closing or state updates explicitly.

## 14. Spring Boot: securing WebSocket handshakes with sessions

Assume browsers use **BFF/session cookies**. An illustrative Spring Framework config registering a WebSocket endpoint and restricting origins:

```java
@Configuration
@EnableWebSocket
public class OrdersWebSocketConfig implements WebSocketConfigurer {
    private final WebSocketHandler ordersHandler;
    private final HandshakeInterceptor authHandshake;

    public OrdersWebSocketConfig(WebSocketHandler ordersHandler,
                                 HandshakeInterceptor authHandshake) {
        this.ordersHandler = ordersHandler;
        this.authHandshake = authHandshake;
    }

    @Override
    public void registerWebSocketHandlers(
            WebSocketHandlerRegistry registry) {

        registry.addHandler(ordersHandler, "/ws/orders")
            .addInterceptors(authHandshake)
            .setAllowedOrigins("https://app.example.test");
    }
}
```

A concise `HandshakeInterceptor` checking the principal from an authenticated session:

```java
@Component
public class AuthenticatedHandshakeInterceptor
        implements HandshakeInterceptor {

    @Override
    public boolean beforeHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler handler,
            Map<String, Object> attributes) {

        Principal principal = request.getPrincipal();
        if (principal == null) {
            response.setStatusCode(HttpStatus.UNAUTHORIZED);
            return false;
        }

        attributes.put("verifiedPrincipalName", principal.getName());
        return true;
    }

    @Override
    public void afterHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler handler,
            Exception exception) {
        // No-op in example.
    }
}
```

Both Java snippets are **illustrative components**, omitting imports and `SecurityFilterChain`/session setup. Never assume `request.getPrincipal()` is populated unless session authentication or security filters are properly configured. `setAllowedOrigins` checks `Origin`; you still need session/CSRF/CSWSH policies and message authorization. Non-browser clients do not obey browser Origin rules, so separate policies may apply to them.

**Post-handshake protection is indispensable.** `verifiedPrincipalName` does not authorize subscribing to arbitrary rooms. Inside `WebSocketHandler` or the messaging layer, check every `SUBSCRIBE`/`SEND` message against the principal, tenant, and live resource state. Never build a principal from a client-supplied `userId` field.

If an endpoint uses access tokens rather than cookies, the interceptor must validate the token/ticket via a service enforcing trust anchors, audience, type, expiry, and scope—never Base64-decode a JWT and trust its payload.

## 15. Spring MVC SSE: opening streams after authorization

In Spring MVC, `SseEmitter` can stream events. This example assumes the endpoint receives an **already authenticated principal** from Spring Security requiring scope `orders.read`:

```java
@RestController
@RequestMapping("/api/orders")
public class OrdersEventsController {

    private final AuthorizedEventsService eventsService;

    public OrdersEventsController(AuthorizedEventsService eventsService) {
        this.eventsService = eventsService;
    }

    @GetMapping(
        path = "/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public SseEmitter events(Authentication authentication) {
        return eventsService.openStreamFor(authentication);
    }
}
```

`AuthorizedEventsService` is a hypothetical service. It must scope events by **principal, issuer, tenant, and order permissions**, handle timeouts, emitter completion and errors, clean up subscriptions on disconnect, and enforce policy updates when permissions change. **This snippet omits post-open checks**, so it is not a complete security implementation.

When using **session cookies** instead of OAuth access tokens directly, apply policies matching the session principal and roles; do not assume session auth automatically grants `SCOPE_orders.read`. When using **Bearer JWTs or opaque tokens**, Spring Security Resource Server must validate issuer, audience, type, scope, and object permissions before entering the controller.

### Proxies and buffering for SSE

Configure reverse proxies and load balancers for streaming so responses are not buffered, dropped by idle timeouts, or delayed:

- `Content-Type: text/event-stream` and `Cache-Control` forbidding caching of sensitive streams.
- Disable proxy buffering/compression where they delay events; test end-to-end on real infrastructure.
- Send periodic heartbeat comments/events if needed, noting **heartbeats do not replace token validation**.
- Unregister subscribers on disconnect, and enforce queue bounds, backpressure, and total connection limits.
- Never log sensitive event contents or query URIs carrying tickets/credentials.

## 16. HTTP statuses, close codes, and client error handling

| Stage | Failure | Appropriate Outcome |
|---|---|---|
| HTTP ticket issuance request | Missing access/session credential | HTTP `401` before issuing ticket. |
| HTTP ticket issuance request | Valid credential lacking permission | HTTP `403`, no ticket issued. |
| WebSocket handshake | Invalid cookie/session/ticket | HTTP `401`/`403`, no upgrade. |
| Open WebSocket | Expired/revoked token or unauthorized subscribe | Reject message or close socket, e.g., status `1008` per policy. |
| SSE GET before streaming | Wrong `aud` or expired token | HTTP `401`. |
| SSE GET before streaming | Disallowed scope/tenant | HTTP `403` or `404` per policy. |
| Active SSE stream | Token/session expired or revoked | Stop emitting and close stream; client reconnects with valid credential. |
| SSE reconnect | Already-consumed one-time ticket | Request a fresh ticket via authenticated call; never reuse old ticket. |
| Any channel | Auth source unavailable | Never default to `PERMIT` when unable to verify tokens. |

For regular Bearer HTTP requests, RFC 6750 defines `WWW-Authenticate: Bearer`, `invalid_token`, or `insufficient_scope` as appropriate. **Once a WebSocket upgrades or an SSE response begins streaming, HTTP status codes can no longer report per-message application errors.** Define a consistent client error protocol without returning raw tokens or sensitive claims in error messages.

## 17. Real-world risks during token transport

| Design Flaw | Why It Is Dangerous | Mitigation |
|---|---|---|
| Raw access/refresh tokens in `ws://...?...` or SSE queries | Lands in logs, telemetry, and monitoring; `ws://` is unencrypted. | Use `wss://`/HTTPS, sessions, or short-lived tickets; redact URLs. |
| Using `Sec-WebSocket-Protocol` as a "secret Authorization header" | Subprotocol/handshake may be logged or echoed; violates protocol semantics. | Use sessions/tickets or explicit app-level auth. |
| Cookie-based WebSockets without `Origin` checks | Malicious sites can attempt CSWSH via victims' browsers. | Origin allowlist, session checks, and CSRF/CSWSH policy. |
| Checking tokens only at handshake | Connections keep receiving data past `exp` or revocation. | Enforce connection lifetimes, revalidation, and policy-driven closing. |
| Allowing WebSockets to subscribe to any room post-login | Users can read another tenant's data. | Destination/room/resource policies checked on join and emit. |
| SSE replay via `Last-Event-ID` without tenant filtering | Leaks another tenant's historical events. | Verify principal and event permissions during replay. |
| Infinite retries on used tokens/tickets | Increases replay risk, load, and credential exposure. | Bounded retries; fetch fresh tickets from protected endpoints. |
| API accepts ID tokens or refresh tokens as access tokens | Token confusion and privilege misuse. | Enforce token-type/profile validation and exact audiences. |
| Trusting gateway-forwarded self-asserted user headers | Direct service access bypasses authentication. | Protect internal hops; never trust unverified headers. |
| Unbounded queues/missing backpressure | Slow or malicious clients exhaust server RAM. | Cap connections, rooms, rates, and queues; enforce timeouts and cleanup. |
| Logging raw `Authorization`, cookies, or tickets | Credentials can be copied and replayed. | Redact, restrict log access, and audit via safe references. |

**TLS is mandatory on channels carrying credentials**, yet does not stop XSS, cookie hijacking, post-leak token replay, or cross-tenant access bugs. Enforcement boundaries belong at the application layer as well.

## 18. WebSocket and SSE test matrix

Assume `orders-api`, `realtime-ws`, issuer `https://id.example.test`; event streaming requires `orders.events.read`, and users may view only orders in their own tenant.

| ID | Scenario | Expected Outcome |
|---|---|---|
| W01 | Browser WebSocket opens with valid session cookie and allowed Origin. | Passes handshake if session/CSWSH checks and policy pass. |
| W02 | Valid cookie yet `Origin` belongs to an unknown website. | Reject handshake. |
| W03 | Cookie header lacks a valid session. | HTTP `401`/`403` before upgrade. |
| W04 | Browser tries setting `Authorization` via WebSocket constructor. | Tests/docs confirm standard browser API does not support this. |
| W05 | Non-browser sends Bearer header to WebSocket. | Server accepts only if route supports it and full token validation passes. |
| W06 | Validly signed JWT with `aud=payments-api`. | `orders-api` WebSocket/SSE rejects. |
| W07 | Valid token missing `orders.events.read`. | Reject subscription/stream. |
| W08 | Valid token and scope attempting to subscribe to another tenant's room. | Reject room and emit zero data. |
| W09 | WebSocket client sends `SUBSCRIBE` before `AUTH` in auth-first-frame model. | Action blocked; timeout and resource bounds enforced. |
| W10 | First-frame auth with invalid JWT signature. | Close socket/reject; no principal set. |
| W11 | Short-lived ticket expires before handshake. | Reject and require a new ticket. |
| W12 | Two connections race to consume the same ticket. | At most one connection succeeds via atomic consume. |
| W13 | Raw access token appears in query URL or logs. | Security test fails; switch to session/ticket and redact. |
| W14 | Token expires while WebSocket is open. | Close or reauth per policy; never stream indefinitely. |
| W15 | User revoked while receiving events across multiple pods. | All related connections stop emitting within SLA latency. |
| W16 | Open WebSocket sends unauthorized `PUBLISH` message. | Message rejected regardless of valid handshake. |
| S01 | Same-origin SSE `EventSource` with valid session cookie. | Stream opens if principal is authorized. |
| S02 | Cross-origin credentialed SSE where server returns `Access-Control-Allow-Origin: *`. | Browser blocks reading stream; test flags misconfiguration. |
| S03 | Native `EventSource` needs custom `Authorization` header. | Unsupported directly; use cookies, tickets, or `fetch` streaming. |
| S04 | SSE via `fetch` with valid Bearer token. | Server validates issuer/aud/scope; client parses and reconnects properly. |
| S05 | `EventSource` reconnect reuses a one-time ticket. | Reject ticket replay; client must fetch new ticket or use sessions. |
| S06 | `Last-Event-ID` references another tenant's event. | Zero cross-tenant events returned during replay. |
| S07 | Order read permission revoked mid-stream. | Server stops emitting related events or closes stream per policy. |
| S08 | SSE sent `200`, then token expires. | Do not try returning HTTP `401` on active stream; close and recheck on reconnect. |
| S09 | Proxy buffers hundreds of events before flushing late. | Streaming/latency test detects buffering instead of assuming realtime. |
| S10 | Slow reader causes unbounded server queue growth. | Buffer/backpressure bounds and cleanup verified. |
| T01 | Opaque token introspection returns `active=false`. | Refuse to open WebSocket/SSE. |
| T02 | Introspection times out or AS is unreachable. | Fail closed; never permit by default. |
| T03 | ID token or refresh token sent instead of access token. | Reject wrong token type/audience. |
| T04 | User logs out while WS/SSE is active. | Stop emitting via session/revocation mechanism; new connections re-verify. |

**Testing note:** Spring `@WithMockUser` or fake principals prove **authorization mapping only**, not JWT signature validation or introspection. Run integration tests against a test AS/JWKS or strict mock introspection contract, test real browser Origin/cookie flows, and verify post-`exp`/logout behavior across multiple server nodes.

## 19. Audit and monitoring design without leaking credentials

Key events include `CONNECTION_ATTEMPT`, `AUTH_SUCCESS`, `AUTH_FAILURE`, `SUBSCRIBE_DENIED`, `STREAM_OPEN`, `STREAM_CLOSED`, `TOKEN_EXPIRED`, `GRANT_REVOKED`, and `REPLAY_TICKET_DETECTED`.

Safe fields to log:

- Internally generated `trace_id`, `connection_id`, and `event_id`;
- Verified issuer/subject/client/tenant references **after validation**, audience, and requested scope category;
- Destination/room/resource at the minimum level permitted by data policies;
- `PERMIT`/`DENY` decision, reason code, policy version, and UTC timestamp;
- Connection counts, auth latency, reconnect rates, event volume, queue pressure, and revocation propagation status.

**Never log** raw access tokens, refresh tokens, ID tokens, `Authorization` headers, session cookies, tickets, or DPoP private keys. When correlating tickets or tokens across events, use digests/HMACs or safe references governed by key and retention policies, never turning audits into a credential store.

Nor does a handshake `AUTH_SUCCESS` **prove** the legitimate user is personally operating the connection: a Bearer token or cookie could have been stolen. Investigations must distinguish credential authentication from actual client control.

## 20. Hands-on scenarios

### Scenario A — access token in WebSocket URL

An SPA calls `wss://realtime.example.test/ws?access_token=...`, the gateway logs full request URIs, and support teams can read logs.

**Question:** Is WSS secure enough?

> **Not yet.** WSS protects transit over the wire, yet does not stop gateways/loggers from recording query strings. Use BFF sessions or single-use short-TTL tickets while redacting URL logs and restricting log access.

### Scenario B — cookie-based WebSocket without Origin validation

A user is signed into App A; Website X opens a WebSocket to A and the browser attaches the session cookie.

**Question:** Does checking the cookie prevent CSWSH?

> **Insufficient.** The server must validate `Origin` for browser clients, verify the session is active, and apply proper CSWSH/CSRF policies. `fetch` CORS does not automatically protect WebSockets.

### Scenario C — token expired while socket stays active

The JWT expired at 09:15; the WebSocket opened at 09:00 and kept streaming data until 11:00.

**Question:** Is the JWT signature wrong, or is the connection policy wrong?

> The initial signature may have been completely valid. The bug lies in **connection authorization lifecycle management**: the server failed to close or re-check authorization when the token expired per policy.

### Scenario D — SSE token ticket and reconnect

`EventSource` opens using a one-time ticket. The network blips, and the browser automatically reconnects to the exact same URL with the old ticket.

**Question:** Should the old ticket be allowed again?

> Never relax one-time ticket rules just to support reconnect. Build a reconnect flow that obtains a fresh ticket using valid session/credentials—or switch to cookie sessions—while re-authenticating and re-authorizing.

### Scenario E — right audience, wrong room

A token has `aud=realtime-ws` and `scope=orders.events.read`, yet a Tenant A user subscribes to `tenant-b/orders`.

**Question:** Is checking `aud` and `scope` enough?

> **No.** The server must enforce tenant/room/resource permissions on every subscription and event. A valid token never authorizes reading Tenant B's data.

### Self-assessment questions

1. Why cannot the browser WebSocket API be used like `fetch` with an `Authorization` header?
2. What extra checks does cookie-based WebSocket authentication require to mitigate CSWSH?
3. What risks do short-lived, single-use tickets reduce, and where can they still leak?
4. Which actions must first-message authentication block before a principal is established?
5. How does `EventSource` differ from `fetch` streaming regarding Bearer headers and reconnection?
6. Why is `Last-Event-ID` not proof of authorization to replay historical events?
7. Why does a connection not automatically close when a JWT access token expires?
8. What is the difference between returning `401/403` before a WebSocket upgrade vs. closing the socket after upgrade?
9. When a grant or token is revoked at the AS, how do you ensure every pod holding open connections stops emitting?
10. Why is successful token validation insufficient to let a user subscribe to every room?

## 21. Key Takeaways

- **WebSockets** maintain a bidirectional channel; **SSE** maintains a unidirectional HTTP stream. Both require authentication and authorization plans **across the entire connection lifecycle**, not just at connect time.
- **Standard browser WebSockets and `EventSource` do not support arbitrary `Authorization` headers.** Choose secure session cookies, single-use tickets, or explicit application-layer auth with clear boundaries; `fetch` streaming is an option when SSE needs Bearer headers.
- **Never put raw access/refresh tokens in URLs.** Even tickets in query strings remain secrets: keep TTL short, single-use, narrow in audience/scope, atomically consumed, and redacted.
- **Cookie-based WebSockets must defend against CSWSH**: validate sessions, enforce `Origin` allowlists, and apply session/CSRF policies; CORS does not replace WebSocket Origin rules.
- **JWT/opaque validation remains mandatory**: issuer, signature or introspection, token type, audience, expiration, and scope. ID/refresh tokens never replace RS access tokens.
- **Room/tenant/event authorization is mandatory.** An authenticated connection must never permit subscribing to or emitting out-of-scope data.
- **Expiration, revocation, and logout** must propagate to open connections via `exp`-based closing, periodic re-checks, pushed revocation events, and re-authentication on reconnect.
- **SSE `Last-Event-ID` is merely a cursor**, not a credential. Reconnection/replay still requires validation and per-event authorization under current permissions.
- **WSS/HTTPS, redaction, rate limits, backpressure, and safe auditing** mitigate token theft/replay and protect realtime infrastructure.

### Referenced standards and guides

- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): HTTP handshake, subprotocols, Origin, and close codes.
- [WHATWG WebSockets Standard](https://websockets.spec.whatwg.org/): browser WebSocket API.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): EventSource, event streams, reconnection, and Last-Event-ID.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens and token endpoints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport and API errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token state and metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) and [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation, audience, issuer, and preventing token confusion.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): minimizing token exposure and protecting grants/tokens.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens where supported by the architecture.
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html): preventing CSWSH, authentication, authorization, and resource bounds.
- [Spring Framework — WebSocket](https://docs.spring.io/spring-framework/reference/web/websocket.html), [Spring MVC Asynchronous Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html), and [Spring Security WebSocket Security](https://docs.spring.io/spring-security/reference/servlet/integrations/websocket.html): handshake config, `SseEmitter`, and messaging security in Java.
