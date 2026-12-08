# Authorization

## Lesson objectives

After this lesson, you will be able to:

- Distinguish identity authentication during the WebSocket handshake from authorizing individual operations after connecting.
- Choose an appropriate authentication method for WebSocket in the browser, where the `WebSocket` API does not allow setting arbitrary HTTP headers such as `Authorization`.
- Prevent Cross-Site WebSocket Hijacking (CSWSH) through `Origin` validation, appropriate cookies, and session controls.
- Design authorization by user, resource, action, and tenant for every message, subscription, and data emission.
- Handle session expiration, permission revocation, logout, reconnects, and long-lived WebSocket connections.
- Test unauthorized access cases and capture evidence using DevTools and server-side logs.

## 1. Authentication and authorization in WebSocket

WebSocket starts with an HTTP opening handshake. If the server accepts the protocol upgrade request, the connection switches to bidirectional frame exchange. After this step, the application can send many messages over the same connection over a long period.

Two security questions must be handled separately:

- **Authentication:** which user, service, or client does the connection belong to? How does the server establish identity and session?
- **Authorization:** which actions, on which resources, in which tenant, and at what time is that identity allowed to perform?

A valid handshake only indicates that the server accepted the connection and may have established identity. It does not mean the user is allowed to read every room, subscribe to every channel, send every command, or access every object referenced by the client in messages.

For example, a user may be allowed to open a WebSocket to receive personal notifications without having permission to subscribe to `admin-events`. A user belonging to tenant A may be allowed to read tenant A's tickets, but must not be able to change `tenantId` in a message to read tenant B's tickets. The server must check permissions for every operation and every resource, rather than relying on the fact that the connection was accepted.

## 2. Stages of a protected connection

A secure workflow typically includes these steps:

1. The browser opens a `wss://` connection to the intended endpoint.
2. The server validates the endpoint, `Origin`, connection policy, and authenticates the session or ticket.
3. The server upgrades the connection after the handshake passes mandatory checks.
4. Every message is parsed, validated against a schema, mapped to an action/resource, and checked for permissions on the server.
5. Every subscription or room join is authorized separately.
6. When sending data to a client, the server verifies the client still has permission to receive that data.
7. When the session expires, the user logs out, or permissions change, the server stops related operations and closes or updates the connection.

```mermaid
sequenceDiagram
  participant B as Browser
  participant S as WebSocket server
  participant A as Auth / policy service
  B->>S: HTTP Upgrade + Cookie + Origin
  S->>A: Authenticate session, validate Origin
  A-->>S: Identity + session context
  S-->>B: 101 Switching Protocols
  B->>S: Message subscribe(resourceId)
  S->>A: Authorize(identity, action, resource)
  A-->>S: Allow / Deny
  alt Allow
    S-->>B: Subscription accepted
  else Deny
    S-->>B: Error / close per policy
  end
```

The diagram illustrates a flow using session cookies. If the system authenticates after connecting, the handshake creates only an unauthenticated state; the server must restrict that state and require an authentication message before accepting any business actions.

## 3. Authentication in the WebSocket handshake

### 3.1. Using session cookies

For same-site web applications, a common approach is using a secure session cookie. The browser can automatically send matching cookies during the WebSocket handshake according to its cookie rules and privacy policies. Session cookies should be configured with the minimum scope needed:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires the cookie to be set from a secure origin, have `Path=/`, and omit the `Domain` attribute. `HttpOnly` prevents JavaScript from reading the cookie; `Secure` restricts transmission to HTTPS/WSS. `SameSite` helps reduce certain cross-site requests carrying cookies, but should not be used as the sole defense against CSWSH. Choose `Lax` or `Strict` based on the application's navigation and login flows; do not relax to `None` unless necessary and backed by additional controls.

The server must verify the session at handshake time, check that the session is still active, and map the session to an identity and tenant context. Never trust a `userId` sent by the client in a query or message to determine the connection owner.

### 3.2. Limitations of the browser WebSocket API

The native browser WebSocket API accepts a URL and a subprotocol list:

```js
const socket = new WebSocket(
  "wss://app.example.com/realtime",
  ["app-events-v1"]
);
```

This API has no parameter for applications to arbitrarily set the `Authorization` HTTP header or custom headers in the opening handshake. Thus, the following example is not valid syntax for the browser WebSocket API:

```js
// Not supported by the WebSocket API in browsers.
const socket = new WebSocket("wss://app.example.com/realtime", {
  headers: { Authorization: "Bearer token" }
});
```

Some server-side WebSocket libraries or Node.js environments allow configuring headers; that does not mean the browser API has this capability. When designing web clients, choose an authentication method compatible with browser constraints.

### 3.3. Short-lived single-use tickets

If you cannot or do not want to rely directly on session cookies, the application can call an authenticated HTTPS endpoint to obtain a short-lived WebSocket ticket. The ticket must:

- Have a very short lifetime and be strictly single-use.
- Be bound to the user, tenant, purpose, and intended endpoint.
- Be consumed atomically on the server so two connections cannot reuse the same ticket.
- Not grant broader permissions than the connection needs.
- Never appear in logs, analytics, or error messages; reverse proxy logs must mask queries containing tickets.

Client example:

```js
async function connectRealtime() {
  const response = await fetch("/api/realtime-ticket", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": readCsrfToken()
    },
    body: JSON.stringify({ purpose: "notifications" })
  });

  if (!response.ok) {
    throw new Error("Cannot obtain a WebSocket ticket.");
  }

  const { ticket } = await response.json();
  const url = new URL("/realtime", location.origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.searchParams.set("ticket", ticket);

  return new WebSocket(url, ["app-events-v1"]);
}
```

This snippet illustrates one option, not a reason to skip protecting the ticket-issuing endpoint. The HTTPS endpoint must authenticate the session, enforce appropriate CSRF protection, and issue tickets only after verifying the user is authorized to use the realtime feature. Because the ticket is in the URL, the server and infrastructure must redact query strings from access logs, traces, and telemetry. Single-use and short-lived tickets limit the impact of exposure, but do not completely eliminate URL logging risks.

Do not put long-lived access tokens or refresh tokens into the query string. URLs can appear in proxy logs, APM, debugging tool histories, and error reports. Avoid using long-lived query tokens for WebSocket authentication.

### 3.4. Do not use subprotocols as a place to store secrets

The second parameter of `WebSocket` is for subprotocol names, such as `app-events-v1`. The server can choose a subprotocol during the handshake to agree on a message format. Do not stuff bearer tokens into the subprotocol: this value participates in the handshake, can be logged, and is not a dedicated credential management mechanism.

## 4. Preventing Cross-Site WebSocket Hijacking (CSWSH)

CSWSH occurs when a malicious website causes a victim's browser to open a WebSocket to another application and the browser automatically sends the target application's session cookies. If the server accepts the connection without verifying the initiating source, the malicious page can use that connection to perform actions under the victim's identity. If the server sends private data over the connection, the malicious page can also receive that data.

The WebSocket handshake does not use CORS preflight and is not protected solely by `Access-Control-Allow-Origin`. The server must enforce its own policy on the WebSocket endpoint.

### 4.1. Server-side Origin validation

Browsers send the `Origin` header in the WebSocket handshake. For endpoints serving only known web applications, the server should match strictly against an origin allowlist:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function isAllowedBrowserOrigin(request) {
  const origin = request.headers.origin;
  return typeof origin === "string" && allowedOrigins.has(origin);
}
```

Never use string checks like `origin.endsWith("example.com")`; that can accept spoofed hosts like `attackerexample.com` or uncontrolled subdomains. Parse/match the exact origin consisting of scheme, hostname, and port. Never reflect an arbitrary origin back to the client and treat that as validation.

The `Origin` header is an important signal for browser clients, but not universal proof of identity. Non-browser clients can craft this header themselves. The server must still authenticate credentials independently. If an endpoint serves both browsers and service clients, define explicit policies for clients that do not send `Origin` and use credentials/mTLS or an equivalent mechanism to authenticate them.

### 4.2. Combining cookies and SameSite

`SameSite=Lax` or `Strict` cookies can prevent cookies from being sent in many cross-site contexts, depending on how the connection is initiated and browser policies. `SameSite=None` cookies can be sent in cross-site contexts if they satisfy `Secure` requirements and are not blocked by third-party cookie policies. Because behavior depends on the browser, site relationships, and cookie settings, treat SameSite as a supplementary defense.

For cookie-authenticated endpoints:

- Validate `Origin` before upgrading the connection.
- Authenticate the session cookie and verify session state on the server.
- Use appropriate `SameSite` settings and do not scope cookies broader than necessary.
- Do not accept `Origin: null` or missing origin for browser endpoints unless there is an explicitly designed requirement.
- Never rely on CORS response headers to protect WebSocket.

## 5. Post-connection authentication

Some systems establish the WebSocket first and then send the first message to authenticate. This can be used when infrastructure makes handshake-level credential verification inconvenient, but it creates an unauthenticated connection state. The server must enforce strict limits:

- Accept only an `authenticate` message type during this phase.
- Set a short timeout; if authentication fails to complete, close the connection.
- Limit the size and count of pre-authentication messages.
- Disallow subscribing, publishing, requesting data, or invoking business actions prior to authentication.
- Never log credentials or secret payloads.
- After authentication, bind the identity to a server-managed context; do not re-read identity from client-supplied fields on subsequent messages.

Example message flow:

```json
{
  "type": "authenticate",
  "ticket": "short-lived-single-use-ticket"
}
```

The server verifies the ticket, consumes the single-use ticket, creates the session context, and only then accepts business messages. If the ticket is invalid, expired, or already used, the server closes the connection per policy. Tickets must not grant permanent permissions; the identity's permissions must still be checked for every action.

## 6. Per-message authorization

After authentication, every message remains untrusted input. Clients can modify JavaScript, send raw frames manually, replay messages, or alter IDs in payloads. The server must determine the action, resource, and principal from trusted context and then enforce authorization.

A business message might have this structure:

```json
{
  "type": "ticket.update",
  "requestId": "req-8f3a",
  "ticketId": "ticket-1042",
  "changes": {
    "status": "in_progress"
  }
}
```

The server must never trust `userId`, `role`, `tenantId`, `isAdmin`, or permissions put into the message by the client. These values must come from the session context or server-side authorization data. `ticketId` is merely an object identifier; knowing an ID does not imply permission to access it.

Message checking workflow:

1. Check text/binary frame type, enforce size limits, and parse safely.
2. Validate schema, message type, data types, and required fields.
3. Resolve the action from a server-side allowlist, such as `ticket.read`, `ticket.update`, or `notifications.subscribe`.
4. Retrieve principal, tenant, and session from the context bound to the connection.
5. Load the resource on the server and determine its actual owner/tenant/state.
6. Check permissions on the action and resource per active policy.
7. Execute changes inside a transaction if needed, re-check business conditions, and guard against replay/idempotency as appropriate.
8. Send results or broadcasts only to clients authorized to receive the data.

Illustrative example with the `ws` library in Node.js:

```js
async function handleMessage(connection, rawMessage) {
  if (!connection.principal) {
    throw new Error("UNAUTHENTICATED");
  }

  const message = JSON.parse(rawMessage.toString());
  validateMessageSchema(message);

  if (message.type === "ticket.read") {
    const ticket = await ticketRepository.findById(message.ticketId);
    if (!ticket) throw new Error("NOT_FOUND");

    await policy.require({
      principal: connection.principal,
      action: "ticket.read",
      resource: ticket
    });

    connection.socket.send(JSON.stringify({
      type: "ticket.data",
      requestId: message.requestId,
      ticket: toClientTicket(ticket)
    }));
    return;
  }

  throw new Error("UNSUPPORTED_MESSAGE");
}
```

`connection.principal` must be set by the server after authentication, never assigned from client payloads. `validateMessageSchema`, `ticketRepository`, `policy`, and `toClientTicket` are application components you must implement. In production, handle errors gracefully, avoid returning internal details, and prevent unhandled exceptions from crashing the process.

## 7. Authorization for rooms, channels, and subscriptions

Many real-time applications let clients subscribe to rooms or channels. This is an action requiring separate authorization. Clients should not be allowed to join a room merely by sending its name.

Example request:

```json
{
  "type": "room.subscribe",
  "roomId": "tenant-17:orders"
}
```

The server must:

- Resolve the room from server-side data, never using the client-sent string as proof of permission.
- Verify the principal belongs to the corresponding tenant and has permission to subscribe to that event type.
- Check that the resource is active and the user is still permitted to view it.
- Bind the subscription to server-side context and store metadata so it can be revoked.
- Check permissions before broadcasting; do not check only once at subscribe time and let the connection live indefinitely.
- Remove subscriptions on logout, session expiration, leaving the tenant, or permission revocation.

With multi-tenant rooms, namespaces help organize data but are not a security mechanism. For example, `tenant-17:orders` is unsafe if a client can choose `tenant-18:orders` and the server does not verify membership.

When broadcasting, filter recipients by current permissions. A user may be removed from a project while the socket remains open; if the server keeps pushing project events to that socket, the initial permission check has become stale.

## 8. Tenant and resource ownership authorization

Multi-tenant applications must verify the tenant on the server for every operation. Never use a tenant ID from a message as the source of truth. A tenant context stored in the session after the user selects a tenant can be used, provided the server still verifies the user remains a member and permissions have not been revoked.

A policy can evaluate multiple conditions:

| Component | Example questions |
| --- | --- |
| Principal | Which user or service is performing the operation? |
| Action | Are they permitted `document.read`, `document.update`, or `room.subscribe`? |
| Resource | Does the object exist, who owns it, and what is its state? |
| Tenant | Does the resource belong to the tenant permitted for access? |
| Context | Is the session still valid? Is MFA required? Is the connection within rate limits? |
| Time/state | Is the resource locked, closed, or past its action deadline? |

For example, `document.update` permission might require the user to be a member of the tenant owning the document and hold the editor role in that workspace. An `editor` role in tenant A does not automatically grant permission to edit tenant B's documents.

Permission checks should be coupled with data queries whenever possible. Instead of loading an arbitrary object by ID and trusting the client not to tamper with IDs, scope queries by tenant/user and continue checking action permissions. This helps mitigate IDOR/BOLA (Insecure Direct Object Reference / Broken Object Level Authorization) vulnerabilities.

## 9. Session management, expiration, and permission revocation

WebSocket is a long-lived connection. A session can expire or user permissions can change while the connection remains open. If authentication occurs only at the handshake, the connection can continue operating with stale permissions.

The system should have a clear lifecycle strategy:

- Track session expiration timestamps and close the connection or require re-authentication when expired.
- Upon logout or session revocation, locate connections tied to that session and close them.
- When a user is removed from a tenant/project/room, revoke related subscriptions immediately or within a defined bounded window.
- When roles/permissions change, update the policy context and re-evaluate existing subscriptions/connections.
- Disallow automatic reconnects using expired or revoked authentication tokens.
- If credential refresh is needed, use an HTTPS endpoint to issue new tickets with scoped permissions and short lifetimes.
- When the server restarts or the connection drops, the client must re-authenticate and re-subscribe under the latest policy; never trust old state cached on the client.

One implementation pattern is maintaining an index from session ID or user ID to active sockets in a server or distributed connection registry. When a session is revoked, the server sends a close frame to the corresponding connections. In multi-node deployments, logout and permission-change events must be distributed via internal messaging so every node updates the connections it manages.

Do not simply close the connection on logout while ignoring previously transmitted data. Data already delivered to the client cannot be erased from client memory, screenshots, or logs. Therefore, send only data the user is authorized to receive and limit the sensitivity of real-time payloads.

## 10. Protecting messages and connections from abuse

Correct authorization must still be paired with input and resource controls. WebSocket lets clients stream many frames continuously, so a legitimate connection can be abused to cause overload or trigger repeated side effects.

Apply these controls:

- Cap frame/message sizes, messages per second, connections per user/IP, and subscriptions per connection.
- Parse JSON safely, validate schemas, reject unsupported fields, and cap nesting depth/collection sizes.
- Validate binary messages by format and size limits; never trust client-declared MIME types.
- Use request IDs and idempotency keys for operations with side effects to reduce duplicate processing on reconnects or retries.
- Apply dedicated rate limits for login/authenticate, subscribe, publish, and sensitive actions.
- Enforce timeouts for handshakes, unauthenticated states, and incomplete business requests.
- Manage backpressure; if a client cannot keep up reading, cap buffers or close the connection instead of holding unbounded memory.
- Use library-supported ping/pong or heartbeats to detect dead connections and clean up resources.
- Avoid sending stack traces, SQL errors, session IDs, or internal policies in error messages to clients.

When delivering events to multiple recipients, check permissions at publish time and/or fan-out time. Never use a single permission check on the sender to infer that all recipients are permitted to view the payload.

## 11. Example handshake control with Node.js and `ws`

The following snippet illustrates checking Origin and session before upgrading a connection. Cookie reading, session authentication, and policy functions must be provided by the application:

```js
import { WebSocketServer } from "ws";

const allowedOrigins = new Set([
  "https://app.example.com"
]);

const wss = new WebSocketServer({ noServer: true, maxPayload: 64 * 1024 });

httpServer.on("upgrade", async (request, socket, head) => {
  try {
    const origin = request.headers.origin;
    if (!origin || !allowedOrigins.has(origin)) {
      socket.end("HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n");
      return;
    }

    const session = await authenticateSessionFromCookie(request.headers.cookie);
    if (!session || session.revoked || session.expiresAt <= Date.now()) {
      socket.end("HTTP/1.1 401 Unauthorized\r\nConnection: close\r\n\r\n");
      return;
    }

    wss.handleUpgrade(request, socket, head, (ws) => {
      ws.principal = {
        userId: session.userId,
        tenantId: session.activeTenantId,
        sessionId: session.id
      };
      wss.emit("connection", ws, request);
    });
  } catch {
    socket.destroy();
  }
});
```

This is an integration skeleton, not a complete server. In practice, handle socket errors, timeouts, safe cookie parsing, session lookup, proxy trust, and closing connections upon session revocation. If the endpoint accepts non-browser clients, create an intentional separate authentication branch; never skip `Origin` for all requests just because some clients do not send this header.

After the handshake, message handlers must still invoke policy checks for each action/resource. The `ws.principal` property is only the server-established identity context; permissions can change over time and must be re-evaluated.

## 12. Testing authorization

Testing must focus on what the server actually permits, not merely whether the UI hides a button. Use test accounts across different roles and tenants.

| Scenario | How to test | Expected result |
| --- | --- | --- |
| No session | Open a WebSocket to the endpoint without sending credentials. | Server rejects handshake or holds unauthenticated state with strict timeouts and limits. |
| Expired/revoked session | Use an expired session cookie or log out, then attempt a new connection. | Server rejects the connection. |
| Disallowed Origin | From a lab page on another origin, open a WebSocket to a cookie-authenticated endpoint. | Server rejects before upgrading the connection. |
| Spoofed or missing Origin | Try an allowlist lookalike origin, `null`, or missing header. | Server enforces exact policy; never accepts via loose string matching. |
| User A reads B's resource | Connect as A and send `ticket.read` with B's ID. | Server returns a non-disclosing error or denies per policy. |
| Tampered tenant ID | Hold a tenant A session while sending tenant B's `tenantId`. | Server uses trusted tenant context and denies access to B. |
| Subscribe to admin room | Regular user sends a subscribe message for an admin room. | No subscription created and no admin events received. |
| Permissions revoked while connected | Open socket, then remove user from project or downgrade role. | Subscription is revoked and subsequent operations are denied. |
| Action replay | Resend the same state-changing message multiple times. | Idempotency or state checks prevent unintended repeated side effects. |
| Message flood | Send oversized frames or continuous rapid messages. | Server enforces limits, keeps resources stable, and closes abusive connections. |
| Reconnect after logout | Log out and let client auto-reconnect with old credentials. | New connection is rejected; client must re-authenticate. |
| Cross-tenant broadcast leak | Emit a tenant A event while a tenant B socket is subscribed. | Only authorized tenant A clients receive the event. |

### 12.1. Inspecting with DevTools

In Chrome/Edge DevTools, open Network and filter by WS. Select a connection to inspect the handshake request, `101 Switching Protocols` status on success, request headers, response headers, and the frame list. Note:

- The Network panel displays handshakes and frames for debugging; this does not mean scripts have permission to read `HttpOnly` cookies.
- Verify `Origin`, whether cookies were sent, rejection statuses, and subscribe/action frames.
- Never share HAR files or screenshots containing cookies, tickets, session IDs, or personal data.
- Cross-check server logs to see which actions were authorized/denied, ensuring logs mask credentials and sensitive payloads.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Authenticating only at handshake and trusting every message | Valid users can invoke unauthorized actions or read unauthorized resources. | Authorize every action/resource and subscription. |
| Trusting `userId`, `role`, or `tenantId` from payloads | Clients can impersonate users or switch tenants. | Derive principal/tenant from server-side context and verify membership. |
| Allowing every `Origin` when using session cookies | Malicious websites can open connections under the victim's session (CSWSH). | Enforce an exact origin allowlist before upgrade, combined with proper cookies. |
| Assuming CORS headers protect WebSocket | WebSocket handshakes do not rely on CORS preflight like Fetch/XHR. | Perform Origin validation and authentication directly on the WebSocket server. |
| Putting long-lived access tokens in the URL | Tokens can leak into logs, traces, or telemetry. | Use secure cookies or single-use short-lived tickets and redact logs. |
| Letting clients choose any room/channel | Allows reading other users' or tenants' events. | Authorize every subscription and filter recipients on broadcast. |
| Failing to re-check permissions on session changes | Long-lived connections continue using revoked permissions. | Monitor session/permission state and close or update sockets/subscriptions. |
| Only hiding buttons in the UI | Clients can craft messages directly and bypass the UI. | Enforce server-side authorization for every message. |

## 14. Practice exercise

Build a test WebSocket endpoint for a notifications application with two tenants and at least two roles. Use fake accounts, fake data, and a local/staging environment.

1. Set up a `wss://` or appropriate local HTTPS endpoint; document the allowed origins.
2. Authenticate the session at handshake and validate `Origin` against an exact allowlist.
3. Create two message types: `notifications.subscribe` and `ticket.read`. Never let clients send roles or user IDs to assert permissions.
4. Establish policies by tenant and resource ownership. Verify a tenant A user cannot read tickets or subscribe to rooms belonging to tenant B.
5. Revoke the session or role while the socket is open; confirm the server closes the connection or denies subsequent operations.
6. Test connecting from an unauthorized origin, without a session, with an expired session, and with a previously used ticket.
7. Test schema-invalid messages, oversized frames, and floods; confirm limits trigger properly.
8. Record handshake requests, frames, allow/deny decisions, and redacted evidence with sensitive data masked.

Complete the exercise once you can demonstrate where the server establishes identity, how permissions are verified per action and resource, how connections are revoked when sessions or roles change, and that a page on an unauthorized origin cannot leverage a user's cookies to hijack a WebSocket session.
