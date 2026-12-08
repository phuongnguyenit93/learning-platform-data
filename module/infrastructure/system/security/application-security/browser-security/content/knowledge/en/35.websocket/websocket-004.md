# Authentication

**WebSocket does not provide a built-in user authentication mechanism.** A WebSocket connection begins with an HTTP opening handshake and is then upgraded into a bidirectional channel. The application must identify the user during the handshake step or authenticate via an initial message after the connection opens.

In browsers, the WebSocket handshake can automatically send cookies matching the target URL. This is a common way to reuse an existing session, but it also creates the risk of **Cross-Site WebSocket Hijacking (CSWSH)**: a malicious page can open a socket to a logged-in victim's application and the browser will send cookies automatically. The server must strictly validate the Origin header on every handshake, authenticate the session, and allow only trusted origins.

If using tokens with the browser WebSocket API, the constructor only accepts a URL and a subprotocol list; it does not let JavaScript arbitrarily set an Authorization header. A suitable option is sending a short-lived token in the first authentication message over WSS. Before authentication succeeds, the server accepts only authentication messages, sends no protected data, and processes no business commands. Even after the connection is authenticated, the server must still check permissions for every message, subscription, and resource.

This lesson belongs to the **WebSocket** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). The content analyzes the boundary between browsers, origins, cookies, and web applications; focusing on handshake authentication, cookies/sessions, tokens, Origin validation, CSWSH, and authorization in long-lived connections.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why WebSocket has no built-in authentication protocol.
2. Describe the HTTP opening handshake and identify when the application must authenticate.
3. Compare cookie/session authentication at the handshake with token authentication in the first message.
4. Explain the limitations of the browser WebSocket constructor and why custom Authorization headers cannot be set directly.
5. Analyze CSWSH when browsers automatically send cookies during the WebSocket handshake.
6. Validate Origin with an exact allowlist and understand Origin's limitations with non-browser clients.
7. Distinguish Origin validation, CORS, browser permissions, and authentication.
8. Design unauthenticated/authenticated states, timeouts, token expiry, and logout handling for long-lived sockets.
9. Enforce per-message, per-subscription, and per-resource authorization instead of trusting an authenticated connection as sufficient.
10. Use Node.js and the ws library to practice handshake validation, message authentication, and role-based authorization.

## 2. Where does WebSocket authentication start?

WebSocket opens a connection using an HTTP request with protocol upgrade headers. With HTTP/1.1, the request typically looks like:

~~~http
GET /socket HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
Cookie: session=...
~~~

If the server accepts the handshake, it returns a 101 Switching Protocols response and both sides begin exchanging WebSocket frames. For browsers, cookies matching the endpoint may be sent in this request. The Origin header indicates the origin of the document that created the connection.

The WebSocket protocol does not define accounts, passwords, bearer tokens, sessions, or roles. Those belong to the application's authentication mechanism. The server can authenticate right inside the HTTP handshake before sending 101, or open the connection first and require an authentication message before allowing operations.

### 2.1. Two authentication timings

| Auth approach | Timing | Advantages | Controls needed |
| --- | --- | --- | --- |
| Handshake authentication | Before 101 response | Rejects early, avoids creating unauthenticated sockets | Cookie/session or credential must be available at handshake time |
| First-message authentication | After 101 response, before business messages | Fits browser tokens since WebSocket API disallows custom Authorization headers | Never send protected data before auth; cap pending wait time and resources |

There is no single choice for every application. If the website already uses secure session cookies, authenticating the session in the handshake is usually straightforward. If the browser client obtains an access token from a separate flow, first-message authentication over WSS may be a better fit.

### 2.2. Authentication and authorization are two separate things

- **Authentication:** who does this connection belong to? For example, user ID, session ID, or service identity.
- **Authorization:** what is that identity permitted to do on a specific resource? For example, which chat rooms it may subscribe to, which orders it may read, or which administrative commands it may invoke.

An authenticated socket does not mean every message sent over that socket is legitimate. The server must retrieve the principal from the connection's authenticated state and check permissions for every action. Never trust `userId`, `tenantId`, or `role` sent by the client in JSON messages.

## 3. Cookie and session authentication at the handshake

If the application already uses session-cookie login, browsers usually send cookies automatically when opening a WebSocket to a matching host/path. The server reads the cookie in the HTTP upgrade request, looks up the session server-side, and calls `handleUpgrade` only when the session is valid.

Example session cookie:

~~~http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning of the attributes:

- **Secure:** sends the cookie only over secure connections.
- **HttpOnly:** page JavaScript cannot directly read the cookie value.
- **SameSite=Lax or Strict:** reduces browsers sending cookies in cross-site contexts; this is a supplementary defense against CSWSH.
- **__Host- prefix:** requires Secure, Path=/, and no Domain attribute in supporting browsers, helping scope the cookie to the current host.
- **Opaque session ID:** random, unguessable value; identity and permission data are stored server-side.

Do not put roles or sensitive information inside cookies that the server trusts directly. A cookie should be a session identifier; the server looks up the session and obtains the principal from a trusted data store.

### 3.1. Cookie authentication flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as WebSocket server
    participant A as Session store
    B->>S: HTTP Upgrade + Cookie + Origin
    S->>S: Check Origin allowlist
    S->>A: Look up session from cookie
    A-->>S: Valid session and principal
    alt Session valid
        S-->>B: 101 Switching Protocols
        B->>S: WebSocket message
        S->>S: Check principal permissions
        S-->>B: Permitted response
    else Session invalid
        S-->>B: 401/403 and close handshake
    end
~~~

### 3.2. Example reading session before upgrade

The code below is server-side pseudocode; `getSession()` must query a real session store and check expiry/revocation:

~~~js
server.on('upgrade', async (request, socket, head) => {
  const origin = request.headers.origin;

  if (!ALLOWED_ORIGINS.has(origin)) {
    rejectUpgrade(socket, 403, 'Forbidden');
    return;
  }

  try {
    const sessionId = readCookie(request.headers.cookie, '__Host-session');
    const session = sessionId
      ? await getSession(sessionId)
      : null;

    if (!session || session.expiresAt <= Date.now()) {
      rejectUpgrade(socket, 401, 'Unauthorized');
      return;
    }

    wss.handleUpgrade(request, socket, head, (ws) => {
      attachPrincipal(ws, session.user);
      wss.emit('connection', ws, request);
    });
  } catch {
    rejectUpgrade(socket, 503, 'Service Unavailable');
  }
});
~~~

Do not send a 101 response before checking the session if the application wants complete handshake authentication. With the `ws` library, perform checks in the HTTP server `upgrade` event before `handleUpgrade`; do not use the legacy `verifyClient` callback when the library recommends handling it in the `upgrade` event.

### 3.3. Cookies do not prove a request came from a legitimate page

Cookies are sent automatically by browsers per cookie rules. If the server checks only the cookie without checking Origin, a malicious page can initiate a WebSocket to the endpoint and exploit the victim's session.

This is a major difference from a client explicitly attaching a bearer token to a message: cookies are ambient credentials that the browser can attach without the calling page's JavaScript needing to read the cookie value.

## 4. Cross-Site WebSocket Hijacking (CSWSH)

**CSWSH** is an attack where a page on an untrusted origin opens a WebSocket to a target application while the victim's browser automatically sends credentials, typically session cookies. If the server accepts the connection and allows data exchange, JavaScript on the malicious page can interact with the authenticated socket.

### 4.1. Attack scenario

~~~mermaid
sequenceDiagram
    participant V as Victim's browser
    participant M as Malicious page
    participant A as Application WebSocket
    Note over V,A: Victim is logged in, browser stores session cookie
    V->>M: Open attacker.example
    M->>V: JavaScript creates WebSocket to wss://app.example.com/socket
    V->>A: Handshake with matching cookie and Origin attacker.example
    A->>A: Server checks only cookie, ignores Origin
    A-->>V: 101 Switching Protocols
    M->>A: Send message over socket
    A-->>M: Account data over socket
~~~

The attacker's JavaScript does not need to read the HttpOnly cookie. The browser automatically sends the cookie in the handshake. If the server fails to verify Origin and accepts the session, the malicious page can send messages and read returned messages via the WebSocket object.

### 4.2. Validating Origin with an exact allowlist

The server must validate the Origin header on every browser handshake:

~~~js
const ALLOWED_ORIGINS = new Set([
  'https://app.example.com',
  'https://admin.example.com',
]);

function isAllowedOrigin(origin) {
  return typeof origin === 'string' &&
    ALLOWED_ORIGINS.has(origin);
}
~~~

Match scheme, hostname, and port strictly. Never use:

~~~js
origin.includes('example.com')
origin.endsWith('example.com')
origin.startsWith('https://app.example.com')
~~~

Loose checks can accept spoofed origins such as:

- https://app.example.com.attacker.test
- https://attacker-app.example.com
- https://app.example.com:8443
- http://app.example.com

An Origin consists of scheme, host, and port; default ports can be normalized per URL rules. Parse and compare against a normalized allowlist when multiple environments must be supported, instead of writing ad-hoc regexes.

### 4.3. Origin is not authentication

The browser sets Origin for WebSocket handshakes and JavaScript in the page cannot arbitrarily override this header. That makes Origin useful for defending against CSWSH.

However, an out-of-browser program such as a command-line client or server-to-server client can send a forged Origin itself. Therefore:

- An Origin allowlist protects browser endpoints from untrusted web pages.
- Sessions, tokens, mTLS, or other credentials authenticate client identity.
- Authorization checks that identity's permissions on every operation.

For browser-only endpoints, handshakes missing Origin or having Origin `null` can be rejected. If native clients must be supported, design a separate authentication mechanism and do not treat the Origin sent by that client as trusted proof.

### 4.4. SameSite cookies as a supplementary defense

Setting session cookies with `SameSite=Lax` or `Strict` helps browsers restrict sending cookies in cross-site requests and reduces CSWSH risk. Test behavior on target browsers and actual login flows; do not use SameSite as the sole defense.

Origin validation remains essential because:

- Some applications have cookies or credentials governed by different policies.
- Native clients can craft Origin headers themselves.
- Cookie misconfigurations or login flow changes can weaken SameSite coverage.
- An Origin allowlist explicitly states which websites are permitted to open sockets.

### 4.5. CORS does not replace Origin validation

The WebSocket opening handshake does not use CORS preflight like a typical fetch request. Adding `Access-Control-Allow-Origin` to the response does not replace server-side Origin checks.

The server must inspect Origin itself before upgrading. Do not reflect every received Origin into the allowlist or return a broad CORS header and assume the socket is secure.

## 5. First-message authentication

The browser WebSocket API has the constructors:

~~~js
new WebSocket(url)
new WebSocket(url, protocols)
~~~

The constructor accepts a URL and subprotocols, but has no parameter for custom request headers like Authorization. Therefore, browser code cannot write:

~~~js
// Not a valid browser WebSocket API:
new WebSocket(url, {
  headers: {
    Authorization: 'Bearer ...',
  },
});
~~~

Some WebSocket libraries for Node.js or native clients may support custom handshake headers. That is a capability of the library/client, not a standard capability of the browser WebSocket constructor.

### 5.1. First-message authentication flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as WebSocket server
    participant I as Identity/token service
    B->>S: Opening handshake over WSS + Origin
    S->>S: Check Origin and connection limits
    S-->>B: 101 Switching Protocols
    Note over B,S: Connection state = AUTH_PENDING
    B->>S: Authenticate message with access token
    S->>I: Verify token, expiry, audience, revocation
    I-->>S: Valid principal
    S->>S: Connection state = AUTHENTICATED
    S-->>B: Authenticated message
    B->>S: Business message
    S->>S: Check authorization
    S-->>B: Permitted response
~~~

In the `AUTH_PENDING` state, the server sends no account data, private events, or subscription results. Only authentication messages are allowed through.

### 5.2. Client sends token in the first message

~~~js
const socket = new WebSocket('wss://app.example.com/socket');

socket.addEventListener('open', () => {
  socket.send(JSON.stringify({
    type: 'authenticate',
    token: shortLivedAccessToken,
  }));
});

socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);

  if (message.type === 'authenticated') {
    console.log('WebSocket authenticated');
    return;
  }

  handleApplicationMessage(message);
});
~~~

The token must be transmitted over WSS, be short-lived, and have an audience matching the WebSocket service. Do not put access tokens in URL query strings because URLs can appear in access logs, monitoring, traces, or diagnostic tools. Also do not write tokens in message logs.

### 5.3. Server-side state machine

~~~text
CONNECTING
    |
    v
AUTH_PENDING ---- valid auth ----> AUTHENTICATED
    |                                  |
    | bad auth                         | logout / expiry / revoke
    | timeout                          |
    v                                  v
CLOSED <--------------------------- CLOSED
                                       ^
                                       |
                           policy violation / idle timeout
~~~

The server should enforce these rules:

- Set a short deadline for `AUTH_PENDING`, such as a few seconds.
- Limit unauthenticated connections per IP and appropriate signals.
- Cap message sizes directly at the WebSocket server.
- Reject business messages before authentication succeeds.
- Close the socket if the token is wrong, expired, or has the wrong audience.
- Do not emit protected data before authentication completes.
- Do not allow clients to send repeated authenticate messages to brute-force tokens.

### 5.4. Do not use query strings to hold bearer tokens

Avoid:

~~~js
new WebSocket(
  'wss://app.example.com/socket?access_token=' +
  encodeURIComponent(accessToken)
);
~~~

Query strings can be recorded in reverse proxy logs, access logs, APM traces, URL captures, or error reports. TLS does not prevent URLs from being logged at systems terminating TLS.

If infrastructure mandates handshake-time authentication and cookies cannot be used, a short-lived, single-use connection ticket issued over authenticated HTTPS and bound to audience/scope can be designed. This is still a credential in the URL if passed via query; assess log exposure risks, redact at every layer, and prefer first-message authentication when appropriate.

### 5.5. Do not turn subprotocols into a token hiding place

The `protocols` parameter of the WebSocket constructor negotiates subprotocols via `Sec-WebSocket-Protocol`. It is for declaring application protocols like `chat.v1` or `events.v2`, not a custom `Authorization` header. Do not stuff bearer tokens into subprotocol names; they can surface in logs/diagnostics and misuse protocol negotiation.

## 6. Tokens, sessions, and long-lived connections

WebSockets can outlive the HTTP request that opened them. A session can expire, a user can log out, permissions can be revoked, or an account can be locked while the socket remains open.

### 6.1. Checking expiry and revocation

Upon authentication, the server stores the principal and session/token reference bound to the connection. The server needs ways to detect:

- Session expiration.
- Access token expiration or revocation.
- User logout.
- Account lock or policy-driven password change.
- Role or tenant membership changes.
- Login sessions flagged as risky or requiring re-authentication.

Do not check the token once and let the socket live indefinitely. Revalidate periodically or use revocation events from the session service to close affected connections.

### 6.2. Logout must close related sockets

When a user logs out, the server should locate and close WebSocket connections associated with that session. A map from session ID/user ID to active connections can be maintained. When the session is revoked, send a close frame with an appropriate code and remove the mapping.

Example:

~~~js
function closeConnectionsForSession(sessionId) {
  const sockets = connectionsBySession.get(sessionId);

  if (!sockets) return;

  for (const socket of sockets) {
    socket.close(1008, 'Session expired');
  }

  connectionsBySession.delete(sessionId);
}
~~~

Do not send session IDs or tokens in the close reason. Close reasons can appear in client logs or telemetry.

### 6.3. Token refresh and re-authentication

For short-lived tokens, server and client need an explicit refresh protocol:

1. The server notifies that the token is about to expire without sending unnecessary sensitive info.
2. The client fetches a new token over HTTPS using the standard authentication flow.
3. The client sends a reauthenticate message over WSS.
4. The server verifies the new token, checks that it belongs to the same principal or follows an explicit identity-switch policy.
5. The server replaces the credential reference and expiration timestamp on the connection.
6. If refresh fails or times out, the server closes the socket.

Do not allow a connection belonging to user A to switch to user B merely by sending a new token unless the product has an explicitly designed identity-switching flow.

### 6.4. Ping/pong is not authentication

Ping/pong frames detect dead connections or inactive networks. They do not prove the user is still logged in or the token is still valid. Heartbeats and session revalidation solve two different problems.

## 7. Per-message authorization

After authentication succeeds, the server should attach the principal to the connection object or server-managed context:

~~~js
ws.principal = {
  userId: session.userId,
  tenantId: session.tenantId,
  roles: session.roles,
  sessionId: session.id,
};
~~~

This is data retrieved by the server from the verified session/token. Never accept a message like:

~~~json
{
  "type": "delete_order",
  "userId": "admin",
  "role": "administrator",
  "orderId": "order-123"
}
~~~

and use the client-sent `userId`/`role` as the basis of authority. The client should send only the action and resource identifier; the server derives identity and checks permissions itself.

### 7.1. Checking permissions per action

~~~js
function handleMessage(ws, message) {
  const principal = ws.principal;

  if (message.type === 'subscribe_order') {
    const order = getOrder(message.orderId);

    if (!order || !canReadOrder(principal, order)) {
      ws.send(JSON.stringify({
        type: 'error',
        code: 'FORBIDDEN',
      }));
      return;
    }

    subscribeConnectionToOrder(ws, order.id);
    return;
  }

  if (message.type === 'admin_delete_user') {
    if (!principal.roles.includes('admin')) {
      ws.send(JSON.stringify({
        type: 'error',
        code: 'FORBIDDEN',
      }));
      return;
    }

    deleteUserAccordingToPolicy(message.targetUserId, principal);
  }
}
~~~

The example illustrates structure only. `canReadOrder()` must check tenant, ownership, resource state, and required business conditions. Having an admin role also does not automatically grant permission across all tenants if the system enforces tenant boundaries.

### 7.2. Subscription is also an authorized action

A client must not arbitrarily subscribe to:

- Another user's chat room.
- Admin or audit channels.
- Another tenant's event stream.
- Orders, accounts, or resources the user has no permission to read.

Check permissions at subscribe time and consider re-checking when permissions are revoked. If the server broadcasts by channel, the subscriber list must be built strictly from authorized subscriptions.

### 7.3. Never trust client-claimed identity fields

Do not use `userId`, `email`, `role`, `tenantId`, or `isAdmin` fields in payloads as identity. Those fields can be altered via DevTools or a custom WebSocket client.

Derive the principal from the authenticated context. If a message includes `tenantId` or a resource ID, the server must verify the resource belongs to a tenant the principal is permitted to access.

## 8. WSS, handshake, and supplementary controls

### 8.1. Use WSS in production

~~~js
const socket = new WebSocket('wss://app.example.com/socket');
~~~

WSS encrypts and protects data integrity in transit using TLS. Do not use `ws://` for login data, sessions, tokens, or production messages over untrusted networks.

If a page loads over HTTPS, browsers typically block `ws://` connections as mixed content. Configure WSS endpoints and reverse proxies properly.

### 8.2. Handshake does not replace message validation

A successful handshake only indicates the server agreed to upgrade the connection. It does not verify every subsequent message and does not prove the client is allowed to access every resource.

The server still needs to:

- Parse messages safely and handle malformed JSON.
- Allowlist message types.
- Validate schemas, data types, sizes, and encodings.
- Rate-limit by user, IP, connection, and action.
- Enforce payload limits and backpressure.
- Verify permissions before reading/writing data.
- Never render messages as untrusted HTML on the client.

### 8.3. Appropriate close codes

| Code | Common meaning |
| --- | --- |
| 1000 | Normal Closure |
| 1003 | Unsupported Data |
| 1008 | Policy Violation, suitable for auth/policy failures |
| 1009 | Message Too Big |
| 1011 | Internal Error |

Do not put tokens, cookies, session IDs, or internal details in the close reason.

## 9. Practice: WebSocket authentication with Node.js

This lab uses **Node.js 18 or newer** and the `ws` package. The lab demonstrates:

- Accepting only the exact Origin `http://localhost:3000`.
- Rejecting handshakes from other origins or missing Origin.
- Authenticating a token in the first message after the socket opens.
- Disallowing business messages before authentication succeeds.
- Applying timeouts, payload limits, and role-based message authorization.

Demo tokens are hard-coded for easy practice; use only in a local lab. Real applications need short-lived tokens with verified signatures/issuer/audience/expiry or a trusted session store.

### 9.1. Create the lab directory and install the package

~~~bash
mkdir websocket-auth-lab
cd websocket-auth-lab
npm init -y
npm install ws
~~~

### 9.2. Create server.mjs

~~~js
import { createServer } from 'node:http';
import { WebSocket, WebSocketServer } from 'ws';

const PORT = 3000;
const ALLOWED_ORIGINS = new Set([
  'http://localhost:3000',
]);

const DEMO_TOKENS = new Map([
  ['demo-user-token', {
    userId: 'user-100',
    role: 'user',
  }],
  ['demo-admin-token', {
    userId: 'admin-1',
    role: 'admin',
  }],
]);

const AUTH_TIMEOUT_MS = 5000;
const MAX_PAYLOAD = 16 * 1024;

const html = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>WebSocket authentication lab</title>
</head>
<body>
  <h1>WebSocket authentication</h1>
  <label>
    Demo token
    <select id="token">
      <option value="demo-user-token">User</option>
      <option value="demo-admin-token">Admin</option>
      <option value="invalid-token">Invalid token</option>
    </select>
  </label>
  <button id="connect">Connect and authenticate</button>
  <button id="profile">Get profile</button>
  <button id="admin">Admin action</button>
  <button id="close">Close</button>
  <pre id="log">Disconnected</pre>
  <script>
    let socket;
    const log = document.querySelector('#log');
    function write(value) {
      log.textContent += '\\n' + value;
    }

    document.querySelector('#connect').addEventListener('click', () => {
      if (socket && socket.readyState <= WebSocket.OPEN) {
        write('Socket is already connecting or open.');
        return;
      }

      socket = new WebSocket('ws://localhost:3000/socket');

      socket.addEventListener('open', () => {
        write('Handshake accepted. Sending authentication message.');
        socket.send(JSON.stringify({
          type: 'authenticate',
          token: document.querySelector('#token').value,
        }));
      });

      socket.addEventListener('message', (event) => {
        write('Server: ' + event.data);
      });

      socket.addEventListener('close', (event) => {
        write('Closed: ' + event.code + ' ' + event.reason);
      });

      socket.addEventListener('error', () => {
        write('WebSocket error. Inspect Network and server console.');
      });
    });

    document.querySelector('#profile').addEventListener('click', () => {
      if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: 'get_profile' }));
      }
    });

    document.querySelector('#admin').addEventListener('click', () => {
      if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: 'admin_action' }));
      }
    });

    document.querySelector('#close').addEventListener('click', () => {
      socket?.close(1000, 'User closed');
    });
  </script>
</body>
</html>`;

const server = createServer((request, response) => {
  if (request.url === '/') {
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    response.end(html);
    return;
  }

  response.writeHead(404);
  response.end('Not found');
});

const wss = new WebSocketServer({
  noServer: true,
  maxPayload: MAX_PAYLOAD,
  perMessageDeflate: false,
});

function rejectUpgrade(socket, status, reason) {
  socket.end(
    'HTTP/1.1 ' + status + ' ' + reason + '\\r\\n' +
    'Connection: close\\r\\n' +
    'Content-Length: 0\\r\\n\\r\\n'
  );
}

server.on('upgrade', (request, socket, head) => {
  const url = new URL(request.url, 'http://localhost:3000');
  const origin = request.headers.origin;

  if (url.pathname !== '/socket') {
    rejectUpgrade(socket, 404, 'Not Found');
    return;
  }

  if (!ALLOWED_ORIGINS.has(origin)) {
    rejectUpgrade(socket, 403, 'Forbidden');
    return;
  }

  wss.handleUpgrade(request, socket, head, (ws) => {
    wss.emit('connection', ws, request);
  });
});

wss.on('connection', (ws) => {
  let principal = null;

  const authTimer = setTimeout(() => {
    if (!principal && ws.readyState === WebSocket.OPEN) {
      ws.close(1008, 'Authentication timeout');
    }
  }, AUTH_TIMEOUT_MS);

  ws.on('message', (raw, isBinary) => {
    if (isBinary) {
      ws.close(1003, 'Text messages only');
      return;
    }

    let message;
    try {
      message = JSON.parse(raw.toString());
    } catch {
      ws.close(1008, 'Invalid message');
      return;
    }

    if (!message || typeof message !== 'object' ||
        typeof message.type !== 'string') {
      ws.close(1008, 'Invalid message shape');
      return;
    }

    if (!principal) {
      if (message.type !== 'authenticate' ||
          typeof message.token !== 'string') {
        ws.close(1008, 'Authentication required');
        return;
      }

      const identity = DEMO_TOKENS.get(message.token);
      if (!identity) {
        clearTimeout(authTimer);
        ws.close(1008, 'Authentication failed');
        return;
      }

      principal = Object.freeze({ ...identity });
      clearTimeout(authTimer);

      ws.send(JSON.stringify({
        type: 'authenticated',
        userId: principal.userId,
        role: principal.role,
      }));
      return;
    }

    if (message.type === 'get_profile') {
      ws.send(JSON.stringify({
        type: 'profile',
        userId: principal.userId,
        message: 'Profile returned for authenticated principal.',
      }));
      return;
    }

    if (message.type === 'admin_action') {
      if (principal.role !== 'admin') {
        ws.send(JSON.stringify({
          type: 'error',
          code: 'FORBIDDEN',
        }));
        return;
      }

      ws.send(JSON.stringify({
        type: 'admin_result',
        message: 'Admin action permitted.',
      }));
      return;
    }

    ws.send(JSON.stringify({
      type: 'error',
      code: 'UNKNOWN_MESSAGE',
    }));
  });

  ws.on('close', () => {
    clearTimeout(authTimer);
  });
});

server.listen(PORT, () => {
  console.log('Open http://localhost:3000');
});
~~~

### 9.3. Run the lab

~~~bash
node server.mjs
~~~

Open http://localhost:3000. Select User or Admin and click Connect and authenticate.

### 9.4. Observe the results

| Experiment | Expected result |
| --- | --- |
| Origin localhost:3000 and valid user token | Handshake accepted; server sends authenticated |
| User calls get_profile | Server returns authenticated user's profile |
| User calls admin_action | Server returns FORBIDDEN |
| Admin calls admin_action | Server permits |
| Invalid token | Socket closes with policy violation after receiving auth message |
| No auth message sent | Server closes socket after timeout |
| Different Origin or missing Origin | Server rejects before 101 response |
| Business message sent before auth | Server closes socket for authentication required |

### 9.5. Testing invalid Origins

To test CSWSH defense, run a test page from a different origin, such as a static server on port 3001, then open a WebSocket to localhost:3000. The browser automatically sends `Origin http://localhost:3001`. The lab server must return 403 before upgrading.

Do not use a custom WebSocket client that can set Origin itself to conclude browser protection works; non-browser programs can spoof this header. CSWSH tests must be performed using a real browser from an unauthorized origin.

### 9.6. Lab limitations

- Demo tokens are hard-coded without expiry/revocation; never use in production.
- The lab uses `ws://localhost` to learn the handshake; production must use WSS.
- The lab authenticates via the first message, so the server still keeps the socket open for up to a few seconds before auth timeout.
- The Origin allowlist contains only localhost:3000 and intentionally rejects clients without Origin.
- Role authorization is simplified; real applications must check tenant, ownership, and per-resource permissions.
- There is no database, session store, token issuer, or refresh flow in the lab.

## 10. Inspecting authentication and CSWSH in DevTools

### 10.1. Network panel

In DevTools → Network, filter by WS and select the connection request:

- Request URL and endpoint.
- Status 101 if the handshake succeeded.
- Request headers such as Origin, Cookie, Sec-WebSocket-Protocol.
- Handshake response headers.
- Messages/Frames after connecting.

Cookies may be partially hidden in DevTools depending on the browser and privacy settings. Never copy session cookies or tokens into bug reports.

### 10.2. Inspecting rejected handshakes

If the server rejects before upgrade, the browser may only display a generic connection error. Check server logs to determine whether the handshake was rejected due to Origin, session, or policy. Never return session existence/non-existence details to untrusted clients.

### 10.3. Testing CSWSH

In a browser already logged into the application:

1. Open a page from an origin not in the allowlist.
2. Open a WebSocket to the application endpoint.
3. Observe the Origin sent automatically by the browser.
4. Verify the server rejects before the 101 response.
5. Repeat with a valid origin and verify normal authentication.

Checking only the connection status is insufficient. If a socket opens, test whether the server sends protected data before auth or permits business messages while unauthenticated.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming WebSocket authenticates users automatically | Server may accept anonymous sockets | Design authentication at handshake or first message |
| Checking only cookies | Vulnerable to CSWSH from malicious pages | Validate exact Origin on every browser handshake |
| Trusting Origin as identity | Native clients can spoof the header | Authenticate using sessions/tokens or real credentials |
| Using CORS headers instead of Origin validation | Handshakes can still be accepted from unknown origins | Validate Origin on the server before upgrade |
| Using substrings for allowlist | Spoofed origins can bypass the check | Match exact scheme, host, and port |
| Putting bearer tokens in query strings | Tokens can leak into access logs and traces | Send tokens in the first message over WSS or use session cookies |
| Putting tokens in subprotocols | Mixes credentials with protocol negotiation and can leak in logs | Use subprotocols for their intended purpose and authenticate separately |
| Believing browsers can set Authorization headers | WebSocket constructor does not support custom headers | Use session cookies or first-message authentication |
| Sending protected events right after 101 | Unauthenticated clients can read data | Send data only after the principal is authenticated |
| Authorizing only at handshake time | Users can invoke actions or subscribe beyond permissions | Enforce authorization for every message, channel, and resource |
| Ignoring session expiry | Sockets remain active after logout or revocation | Revalidate, close sockets, and manage connections by session |
| Logging full messages | Tokens, sessions, and personal data leak | Log metadata/events and redact sensitive payloads |

## 12. WebSocket authentication implementation checklist

1. **Use WSS:** encrypt the handshake and all frames in production.
2. **Choose the auth point:** session cookies at handshake or short-lived tokens in the first message.
3. **Validate Origin:** use an exact scheme/host/port allowlist; reject unknown Origins and enforce explicit policy for missing/null Origins.
4. **Never treat Origin as a credential:** authenticate sessions/tokens independently.
5. **Protect cookies:** Secure, HttpOnly, SameSite, and host-only where appropriate.
6. **Prevent CSWSH:** combine Origin allowlists with SameSite and appropriate CSRF controls.
7. **Keep tokens out of URLs:** avoid query strings and never use subprotocols to carry bearer tokens.
8. **Restrict AUTH_PENDING:** timeouts, rate limits, and payload limits.
9. **Send no data before auth:** accept only `authenticate` messages until the principal is attached to the socket.
10. **Fully validate tokens:** signature/issuer/audience/expiry/revocation per the identity system.
11. **Per-message authorization:** check role, tenant, ownership, subscription, and resource.
12. **Handle long-lived sessions:** expiry, refresh, revocation, and logout must affect the socket.
13. **Limit resources:** max payload, connection counts, rate limits, idle timeouts, and backpressure.
14. **Log safely:** record Origin, principal ID, auth result, close code, and violations; never log tokens/cookies/sensitive messages.
15. **Test with real browsers:** test valid Origin, malicious origin, missing Origin, expired session, and unauthenticated messages.

## 13. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| “WebSocket has its own login mechanism.” | The WebSocket protocol does not define user authentication; applications integrate sessions/tokens themselves. |
| “Browser WebSocket allows setting Authorization headers.” | The standard constructor accepts only URL and optional subprotocols. |
| “HttpOnly cookies prevent CSWSH.” | HttpOnly stops JavaScript from reading cookies; the browser can still send cookies automatically in handshakes. |
| “A valid Origin proves the user is logged in.” | Origin only identifies the initiating page in the browser; sessions/tokens authenticate identity. |
| “CORS protects the WebSocket handshake.” | Origin must be checked on the server; CORS response headers do not replace that check. |
| “SameSite is the only protection needed.” | SameSite is defense-in-depth; Origin and session must still be validated. |
| “After 101, every message is trustworthy.” | Messages remain untrusted input; parse, validate, and authorize every action. |
| “Roles sent by the client in JSON can be used for authorization.” | Principals and permissions must come from authenticated server-side sessions/tokens. |
| “An alive socket means the session is still valid.” | A session can expire or be revoked while the socket stays open. |
| “Ping/pong proves the user is still logged in.” | Ping/pong checks connectivity only; session validation is a separate task. |

## 14. Self-assessment questions

**Question 1.** Where is WebSocket authentication performed?

**Suggested answer:** Applications can authenticate before 101 in the HTTP handshake or after the socket opens via the first message; the WebSocket protocol does not authenticate users itself.

**Question 2.** Why can session cookies cause CSWSH?

**Suggested answer:** Browsers can automatically send cookies during the handshake to the server; a malicious page can open a socket using the victim's session if the server does not check Origin.

**Question 3.** Why must Origin be compared exactly?

**Suggested answer:** Loose substring or suffix checks can accept spoofed domains, different schemes, or different ports.

**Question 4.** Does Origin replace authentication?

**Suggested answer:** No. Non-browser clients can spoof Origin; sessions/tokens verify identity.

**Question 5.** Why do browser token clients often authenticate via the first message?

**Suggested answer:** The standard WebSocket constructor does not let JavaScript set custom Authorization headers; the first message over WSS is a way to send tokens without putting them in the URL.

**Question 6.** What must the server do before message authentication succeeds?

**Suggested answer:** Accept only authentication messages, limit time/resources, and avoid sending protected data or processing business commands.

**Question 7.** Why is per-message authorization needed?

**Suggested answer:** Authentication establishes identity only; each action, subscription, and resource can require different permissions.

**Question 8.** How does logout affect an open WebSocket?

**Suggested answer:** The server must revoke the session and close connections tied to that session; never wait for the client to close on its own.

## References

- OWASP — [WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).
- OWASP — [Web Security Testing Guide: Testing WebSockets](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side/09-WebSockets/).
- MDN — [Writing WebSocket servers](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API/Writing_WebSocket_servers).
- MDN — [WebSocket() constructor](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/WebSocket).
- MDN — [WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API).
- IETF — [RFC 6455: The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455).
- CWE — [CWE-1385: Missing Origin Validation in WebSockets](https://cwe.mitre.org/data/definitions/1385.html).
