# Authentication, Origin, and Security Boundaries of WebSocket

## 1. WebSocket Opens a Long-Lived Connection, Yet Does Not Authenticate Users Automatically

WebSocket enables clients and servers to exchange bidirectional data over a single connection after an HTTP handshake. Applications commonly use it for chat, real-time dashboards, notifications, online collaboration, and market data.

When placing Nginx in front of an application, the typical flow is:

```mermaid
flowchart LR
    C["Browser / WebSocket client"]
    N["Nginx<br/>TLS + HTTP Upgrade + policy"]
    A["WebSocket application"]
    C -->|"wss://, HTTP handshake"| N
    N -->|"HTTP/1.1 Upgrade"| A
    A <-->|"WebSocket frames"| N
    N <-->|"WebSocket tunnel"| C
```

Nginx can handle TLS, forward Upgrade, check Origin, invoke an authentication service at handshake time, limit connections, and log metadata. However, **the WebSocket protocol itself does not define user login or business authorization**. Returning `101 Switching Protocols` from a handshake only states that both sides successfully switched protocols; it does not prove the user has permission to read or modify data.

This lesson belongs to the **WebSocket** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

**Learning objectives:** distinguish authentication, Origin validation, and authorization; understand Cross-Site WebSocket Hijacking (CSWSH) risks; configure Nginx to proxy WebSockets securely; protect cookies/tokens and long-lived sessions; enforce per-message authorization; and test both allowed and rejected cases.

## 2. WebSocket Handshake: Where Can Authentication Happen?

In classic WebSocket over HTTP/1.1, the client sends an HTTP request asking to upgrade the protocol. Simplified example:

```http
GET /ws/notifications HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Cookie: session=...
```

If the server accepts, it replies:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: ...
```

After the 101 response, the connection switches to exchanging WebSocket frames per RFC 6455. The initial request/response is still an **HTTP handshake**, so Nginx can apply `location`, access modules, `auth_request`, rate limits, and logging.

Fields in the handshake serve different purposes:

| Header / Component | Purpose | Is It an Authentication Credential? |
| --- | --- | --- |
| `Cookie` | Sends session cookies per browser policy | Can carry a session credential |
| `Authorization` | Sends bearer/basic credentials if supported by client | Can be a credential |
| `Origin` | Indicates the origin of the page initiating the browser handshake | **No** |
| `Host` | Selects target virtual host | No |
| `Upgrade: websocket` | Requests protocol switch | No |
| `Connection: Upgrade` | Hop-by-hop control for HTTP/1.1 upgrade | No |
| `Sec-WebSocket-Key` | Nonce for the handshake mechanism | No |
| `Sec-WebSocket-Protocol` | Negotiates application subprotocols | Not automatically |
| TLS certificate | Authenticates endpoint; mTLS can authenticate client | Can authenticate client at TLS layer if required |

**Do not confuse handshake with login.** A client can initiate a WebSocket handshake without a session, or send forged headers if the server blindly trusts client-asserted values. The application must verify credentials before sending private data or processing sensitive messages.

## 3. Three Control Layers to Separate

A secure WebSocket endpoint typically combines three layers:

```mermaid
flowchart TD
    R["WebSocket handshake"]
    O["1. Origin policy<br/>Did the request originate from an allowed web origin?"]
    A["2. Authentication<br/>Which principal is the client?"]
    Z["3. Authorization<br/>What actions is the principal permitted to take?"]
    W["Upgrade 101 and exchange frames"]
    D["Reject / close connection"]
    R --> O
    O -->|Fails| D
    O -->|Passes| A
    A -->|Unauthenticated| D
    A -->|Passes| Z
    Z -->|Unauthorized| D
    Z -->|Passes| W
```

**Origin validation** is a browser-context control helping prevent unauthorized websites from opening connections using a user's automatically attached credentials. It does not authenticate identity, because non-browser programs can set the `Origin` header themselves.

**Authentication** identifies who is connecting: session cookie, token, mTLS certificate, or another mechanism. It must be verified by a trusted system with expiry and revocation state.

**Authorization** decides whether the principal may subscribe to a channel, access a tenant, send a message, or invoke a specific action. It must be enforced both at handshake time and throughout the connection lifecycle according to permission semantics.

A valid origin may contain an unauthenticated user. A client with a valid session might connect from an unauthorized origin. A logged-in user might still lack permission to enter someone else's room. You cannot collapse these three questions into one single check.

## 4. Origin and Cross-Site WebSocket Hijacking (CSWSH)

Browsers usually attach matching cookies for domain/path/SameSite automatically when opening a WebSocket. Consider this scenario:

1. A user logs into `https://app.example.test`; the browser stores a session cookie.
2. The user visits an untrusted website.
3. JavaScript on that site attempts to open a WebSocket to `wss://app.example.test/ws/private`.
4. The browser may automatically send the session cookie per cookie policy.
5. If the WebSocket server skips Origin verification and relies solely on cookies, the malicious site can use an authenticated connection backed by the victim's session.

This is **Cross-Site WebSocket Hijacking (CSWSH)**. It shares CSRF's trait of browsers automatically sending credentials, except the post-handshake channel is a persistent bidirectional connection.

### What Does Origin Validation Help With?

The `Origin` header in a browser handshake typically contains the scheme, host, and port of the initiating page, for example:

- `https://app.example.test`
- `https://admin.example.test`
- `http://localhost:3000` in development environments

JavaScript inside a web page cannot arbitrarily alter the `Origin` header of the browser's WebSocket API. Servers can rely on it to allow only organization-approved web pages.

**Exact origin comparison:** validate scheme, hostname, and port together. `https://app.example.test` differs from `http://app.example.test`, from `https://app.example.test:8443`, and from `https://evil-app.example.test`.

Never use substring checks like Origin contains `example.test`, overly broad wildcards, or unbounded suffixes. For example, `evil-example.test` is not a trusted subdomain of `example.test`.

### Origin Does Not Replace Authentication

A Node.js script, `curl`, `wscat`, or custom client can send its own:

```http
Origin: https://app.example.test
```

Therefore, a valid Origin only proves **the header claims an origin on the allowlist**, not that the client is genuinely a browser running that page. A B2B API or service-to-service endpoint must still authenticate tokens/certificates/credentials separately.

### CORS Does Not Automatically Protect WebSocket

HTTP Fetch/XHR CORS policies do not replace Origin checks in a WebSocket handshake. Never assume `Access-Control-Allow-Origin` secures WebSockets. The application must enforce an allowlist at the WebSocket endpoint itself.

## 5. Building an Origin Allowlist with Nginx `map`

Place `map` in the **http context**:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;

    "https://app.example.test"   1;
    "https://admin.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

`$http_origin` holds the value of the `Origin` request header. Default `0` ensures empty Origin, `null`, wrong scheme/host/port, or any undeclared origin is rejected.

Inside the WebSocket `location`:

```nginx
location /ws/ {
    if ($ws_origin_allowed = 0) {
        return 403;
    }

    proxy_pass http://ws_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

Using `if` solely to `return` is a straightforward usage in the rewrite module. Origin rules should be enforced **before Nginx forwards the Upgrade**.

**Deciding on missing Origin:** the example above rejects requests without Origin. This fits browser-only endpoints with clear origins. If non-browser clients must be supported, create a dedicated hostname/route or policy, require distinct credentials, and allow absent Origin only by explicit design. Never silently allow empty Origins on cookie-authenticated endpoints.

With multiple environments, maintain per-environment allowlists. Never allow `http://localhost:*` or `https://*.example.test` in production merely for development convenience.

## 6. Authentication with Session Cookies

For traditional browser apps, session cookies are often convenient because the browser WebSocket API does not allow setting arbitrary HTTP headers like `Authorization` in its constructor.

A typical production session cookie looks like:

```http
Set-Cookie: session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: transmitted only over HTTPS/WSS.
- `HttpOnly`: JavaScript cannot read the cookie value directly.
- `SameSite=Lax` or `Strict`: reduces certain cross-site cookie sends by browsers; choose based on actual navigation/login flows.
- `Path` and `Domain`: restrict cookie scope appropriately.
- Session IDs must have sufficient entropy, be stored and validated server-side, and support expiration and revocation.

**SameSite does not replace Origin validation.** Cookie and browser behavior vary by context; explicit Origin verification at handshake time remains essential for cookie-authenticated WebSockets.

When Nginx proxies requests to an auth service, it can forward cookies for session verification. Cookies are secret credentials: do not log them in access logs, do not forward them to unnecessary backends, and never let clients inject trusted identity headers themselves.

## 7. Token Authentication: Browser WebSocket API Specifics

The standard browser WebSocket API lets you specify URLs and subprotocols, but lacks an option to attach custom `Authorization: Bearer ...` headers like `fetch()`.

Options to consider:

| Approach | Advantages | Risks/Conditions |
| --- | --- | --- |
| `Secure; HttpOnly` session cookie | Browser attaches automatically; easy server check | CSWSH risk without Origin check; manage session expiry |
| Token in query string | Easy for some clients | Leaks into URLs, proxy/access logs, telemetry; avoid long-lived tokens |
| One-time short-lived ticket | Issued over HTTPS then redeemed at handshake | Must expire quickly, be single-use, bind to user/origin, and avoid query logging |
| First auth message over WSS | Keeps token out of URLs | Server must not send private data before auth; bound unauthenticated connection lifetime |
| mTLS | Authenticates client/workload at TLS layer | Hard to deploy across all browsers; still needs authorization |

**Do not use `Sec-WebSocket-Protocol` as a hiding spot for bearer tokens** without a deliberate protocol design; subprotocols are negotiated, may appear in logs/debug traces, and do not substitute for proper credential checks.

If the token is sent in the first message after Upgrade, the server must:

1. Mark the connection as **unauthenticated**.
2. Accept only the authentication message with strict schema and size limits.
3. Refuse subscriptions, private data delivery, or command execution before authentication.
4. Set a short deadline for the authentication step; close the connection if exceeded.
5. Verify the token, issuer/audience/expiry/revocation, and bind the principal.
6. After authenticating, continue authorizing every action/message.
7. Never log tokens or entire messages containing tokens.

With one-time query tokens, address URL logging risks. If you cannot control logging across CDN, load balancer, Nginx, APM, and application layers, do not choose that option.

## 8. Handshake Authentication via Nginx `auth_request`

Nginx can query an authentication service before proxying a WebSocket. The `ngx_http_auth_request_module` issues an internal **subrequest**:

- Subrequest returns HTTP 2xx: allows the request to proceed.
- Returns HTTP 401 or 403: rejects with the corresponding status.
- Any other status: Nginx treats it as an authorization failure.

This module has been available since Nginx 1.5.4, yet **is not compiled by default in every binary**; check configure flags/modules if you see `unknown directive "auth_request"`.

### Sample Config: Origin Allowlist + Session Authentication + Upgrade

Place `map` and `upstream` in the `http` context:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

upstream auth_backend {
    server 127.0.0.1:9002;
}
```

Server block:

```nginx
server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-key.pem;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        auth_request /_ws_auth;
        auth_request_set $auth_user $upstream_http_x_auth_user;

        proxy_pass http://ws_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }

    location = /_ws_auth {
        internal;
        proxy_pass http://auth_backend/verify;

        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Cookie $http_cookie;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
    }
}
```

**How it works:**

1. Nginx receives the handshake request for `/ws/`.
2. `map` evaluates Origin. If not on the allowlist, Nginx returns 403 without contacting the WebSocket backend.
3. `auth_request` triggers a subrequest to `/_ws_auth`; this location is marked `internal` so clients cannot invoke it directly.
4. The auth service inspects the session/token and returns 2xx or 401/403.
5. `auth_request_set` extracts the `X-Auth-User` header from the auth subrequest response into `$auth_user`.
6. Nginx overwrites `X-Authenticated-User` when forwarding to the WebSocket backend.
7. The backend uses the verified principal to authorize individual messages.

The auth service must verify the session against a session store and return the principal header only after passing checks. The WebSocket backend must accept requests solely from Nginx (e.g., loopback/private network binding and firewall rules); if clients can hit the backend directly and spoof `X-Authenticated-User`, the trust boundary collapses.

`proxy_set_header X-Authenticated-User $auth_user;` overrides any same-named header sent by the client when Nginx proxies upstream. `proxy_pass_request_body off` and `Content-Length ""` suit auth subrequests needing only cookies/headers rather than a body. The example uses loopback HTTP for a lab; if the auth service sits on another host, secure that hop with TLS and proper authentication.

## 9. `auth_request` Authenticates Only the Handshake, Not Individual Messages

`auth_request` runs **at handshake time**. Once Nginx receives a 101 response and opens the tunnel, individual WebSocket frames do not re-enter the Nginx HTTP access phase to run fresh auth subrequests.

This means:

- A user allowed to subscribe when opening the connection might lose permission later.
- A session cookie might expire while the WebSocket stays open.
- A user might log out on the website while the socket remains alive.
- Tenant/room/document permissions can change after the handshake.
- One client can send multiple command types over the same socket.

The backend must implement **message-level authorization**. For example, a user allowed to read notifications might not be allowed to execute `admin.deleteUser`. Never deduce that "authenticated connection" means "authorized for every action."

Measures:

1. Identify the principal at handshake time and bind it to the server-side socket/session.
2. For every message, parse against a schema, identify the action/resource, and verify permissions.
3. Enforce tenant/resource ownership, not just coarse roles.
4. When a session expires or is revoked, close associated sockets.
5. On logout, locate and close sockets belonging to that session/user.
6. For long-lived connections, periodically revalidate session/credential state and refresh per policy.
7. Never push sensitive events/data to a socket merely because it opened validly earlier.

### Commonly Used Close Codes

| Close code | WebSocket Meaning |
| --- | --- |
| `1000` | Normal Closure |
| `1001` | Going Away |
| `1008` | Policy Violation, usable when permission is lost |
| `1009` | Message Too Big |
| `1011` | Internal Error |

Close codes are protocol signals to the client; never embed access tokens, private content, or internal details in close reasons.

## 10. Nginx Forwards Upgrade Without Inspecting Frame Contents

Once the backend returns 101, Nginx transitions to a tunnel. It relays WebSocket bytes between client and backend per proxy mechanics; **Nginx HTTP `location` does not re-execute for each frame**.

```text
Handshake:
Client -- HTTP GET + Upgrade --> Nginx -- HTTP GET + Upgrade --> Backend

After 101:
Client <====== WebSocket frames via tunnel ======> Backend
                 forwarded by Nginx
```

Consequently:

- Nginx can enforce Origin, cookies, headers, `auth_request`, and rate/connection policies prior to Upgrade.
- Nginx access logs reflect the handshake/connection, not individual message payloads.
- Nginx does not parse JSON messages itself to validate `action`, rooms, tenants, or permissions.
- Standard WAFs/proxies inspecting only the HTTP handshake cannot inspect frame contents after Upgrade.
- The WebSocket backend is responsible for parsing, validating, authorizing, per-user/action rate limiting, and business audit logging.

If payload inspection is required at the gateway, choose a component capable of parsing WebSocket frames and enforcing matching policies; do not mistake a plain HTTP reverse proxy for a WebSocket application firewall.

## 11. Protecting Cookies and Long-Lived Sessions

Session cookies can be sent automatically by browsers during handshakes. Therefore:

- Generate strong random session IDs without user IDs or predictable values.
- Use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies; enforce HTTPS/WSS in production.
- Rotate sessions after login/privilege elevation; revoke on logout or suspected compromise.
- Validate the session server-side at handshake, not merely cookie presence.
- Enforce exact Origin allowlists to counter CSWSH.
- Close WebSockets from the backend on session expiration, logout, or account lock.
- Track multiple sockets per user/session for synchronized revocation.

A WebSocket can outlive the original access token or session. **Never grant perpetual permissions to a socket** simply because the initial handshake passed. Set a max connection lifetime, re-auth events, or periodic server-side validation; on expiration, require clients to reconnect with fresh credentials or close the socket with a policy code.

`SameSite=Lax`/`Strict` mitigates some cross-site cookie-bearing requests, but does not replace Origin validation and session authorization. If a product requires `SameSite=None` for cross-site cases, `Secure` and Origin checks become even more critical.

## 12. Origin for Browsers vs. Non-Browser Clients

Browser WebSocket APIs attach Origin automatically; CLI tools, services, or custom libraries can pick any value they choose. Policy must account for client types:

| Client | Origin Policy | Authentication |
| --- | --- | --- |
| First-party browser app | Require exact Origin allowlist match | Cookie/session or short-lived ticket |
| Multi-domain browser app | Allowlist each approved scheme/host/port | Session + authorization |
| Mobile app | Do not assume Origin is trusted proof; may be absent | Token/attestation or app credentials |
| Service-to-service | Origin is not an identity mechanism | mTLS, OAuth client credentials, or signed tokens |
| CLI/test tool | Can spoof Origin | Dedicated credentials in test environments |

Do not create a permissive Origin rule for CLI tools that accidentally exposes cookie-authenticated browsers cross-site. Separate endpoints/hostnames, apply distinct policies, and always enforce authentication. For non-browser clients, accepting an empty Origin must never mean skipping authentication.

**`null` Origin:** can appear in certain sandboxed/opaque origin contexts. Never add `null` to an allowlist as a "quick fix" without understanding the request source and threat model.

## 13. Limiting Handshakes, Connections, and Messages

WebSocket connections are long-lived, allowing clients to hold resources without sending new HTTP requests. Enforce limits across multiple layers:

- **Handshake rate:** throttle socket open attempts per IP/principal.
- **Concurrent connections:** cap simultaneous sockets per user or device.
- **Message rate:** cap messages/second or commands per user/action at the backend.
- **Payload size:** cap frame/message sizes to prevent memory exhaustion.
- **Idle timeout/heartbeat:** detect dead or abandoned connections.
- **Backpressure:** never queue unbounded messages in memory for slow consumers.
- **Upstream capacity:** bound sockets and worker/backend resources.

Example handshake limiting in Nginx under `http`:

```nginx
limit_req_zone $binary_remote_addr zone=ws_handshake_rate:10m rate=5r/s;
limit_conn_zone $binary_remote_addr zone=ws_connections:10m;
```

Applied inside location:

```nginx
location /ws/ {
    limit_req zone=ws_handshake_rate burst=10 nodelay;
    limit_conn ws_connections 20;

    # Origin/auth_request/Upgrade proxy rules go here.
}
```

`limit_req` throttles handshake request rates per key. `limit_conn` limits concurrent requests/connections per module semantics. For WebSockets, the Upgrade request holds the connection for the tunnel's duration; verify exact behavior and counters on your Nginx version.

IP-based limits have drawbacks: multiple users behind NAT/proxies share one IP; if Nginx sits behind an LB, `$remote_addr` may be the LB's IP. Configure Real IP/trusted proxies properly before using IP keys. **Per-user/session limits in the application are usually more accurate**, since Nginx does not know business principals unless securely provided.

### Payloads, Heartbeats, and Backpressure in the Application

The backend should enforce a max payload (e.g., 64 KiB if fitting the protocol), validate schemas, and limit message rates and queue depths. For binary messages, verify formats/file signatures instead of trusting client-declared metadata.

Ping/Pong heartbeats detect dead clients or broken network paths. When the server sends periodic pings, Nginx also receives upstream data and can reset `proxy_read_timeout`. Avoid excessively frequent heartbeats that cause unnecessary overhead across tens of thousands of sockets.

If producers send faster than consumers read, the backend must apply backpressure: bound queues, drop droppable messages, coalesce state, or disconnect slow clients. Otherwise, memory can grow even while connection limits are not yet reached.

## 14. Configuring Nginx to Proxy WebSocket over HTTPS/WSS

In production, browsers should connect using `wss://`. Nginx terminates external TLS and opens a separate upstream connection; the backend can receive WebSockets over internal HTTP or separate HTTPS depending on trust boundaries.

Example with HTTPS server and HTTP WebSocket backend:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}

upstream ws_pool {
    server 10.0.1.20:9001;
    server 10.0.1.21:9001;
}

server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        # Add auth_request here if handshake requires session/token check.
        proxy_pass http://ws_pool;

        # RFC 6455 Upgrade uses HTTP/1.1.
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header Origin $http_origin;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }
}
```

`map` and `upstream` above live in the `http` context; `server` lives in `http`; proxy directives go inside `location`.

**Regarding `proxy_http_version`:** explicitly specifying `1.1` ensures compatibility with older Nginx versions. Nginx documentation notes that from **1.29.7**, the default proxy HTTP version switches to 1.1; prior to that, the default was typically 1.0. Never rely on defaults across mixed versions.

### When the Upstream Also Requires TLS

If Nginx must encrypt the leg to the backend, use an HTTPS upstream and verify certificates:

```nginx
location /ws/ {
    proxy_pass https://ws_backend_tls;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_ssl_server_name on;
    proxy_ssl_name ws-backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
}
```

The backend must hold a valid certificate for `ws-backend.internal.example`, and its CA must be trusted in `internal-ca.pem`. `proxy_pass https://` alone **does not mean** Nginx verified the upstream certificate; configuring `proxy_ssl_verify on`, SNI, and the trust chain is essential.

### HTTP/2 and WebSocket

The classic Upgrade configuration above targets WebSocket handshakes over HTTP/1.1 per RFC 6455. WebSocket over HTTP/2 uses Extended CONNECT (RFC 8441), a different mechanism. Never infer that enabling `http2 on;` or proxying HTTP/1.1 automatically supports Extended CONNECT; verify capabilities across client, Nginx version/modules, and backend.

## 15. Timeouts, Ping/Pong, and Tunnel Lifecycle

An Nginx WebSocket tunnel can close if the backend sends no data within the default `proxy_read_timeout` (typically 60 seconds). This directive measures **the interval between consecutive reads from upstream**, not the total socket lifetime.

Example:

```nginx
location /ws/ {
    proxy_pass http://ws_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
}
```

- `proxy_read_timeout`: maximum interval between consecutive reads from upstream before Nginx closes the connection.
- `proxy_send_timeout`: maximum interval between consecutive writes to upstream.
- Neither directive is an absolute timer for total connection lifetime.

The backend can send periodic **WebSocket ping frames**. When Nginx receives data from upstream, `proxy_read_timeout` resets. Nginx does not generate WebSocket heartbeats on behalf of the application; backend and client must coordinate ping/pong, idle timeouts, and dead-socket closure.

**Do not set infinite timeouts reflexively.** Hung connections or vanished clients can hold FDs, worker slots, and backend state longer than necessary. Tune heartbeats and timeouts to your network, proxy chain, real-time needs, and resources; test abrupt client disconnects.

## 16. Logging: Access Logs Do Not Capture Individual WebSocket Messages

Nginx can log handshake metadata:

```nginx
log_format websocket_diag
    '$remote_addr "$request_method $uri" status=$status '
    'origin="$http_origin" upgrade="$http_upgrade" '
    'host="$host" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';

server {
    access_log /var/log/nginx/websocket-access.log websocket_diag;
    error_log  /var/log/nginx/websocket-error.log warn;
}
```

Use `$uri` instead of `$request` when avoiding accidental query-string logging. If the app passes one-time tickets in queries, ensure consistent redaction across CDN, load balancer, Nginx, APM, and application.

Nginx access logs are usually written when the request ends; for WebSockets, that may happen **when the tunnel closes**, not immediately at the 101 handshake. Nor do they log individual frame contents. Add application logging for:

- Connection open/close, timestamps, and close codes.
- Authenticated principal/user ID, not raw tokens/session IDs.
- Checked Origin, IP per trust policy, and endpoint/channel.
- Authentication/authorization failures.
- Rate-limit, payload validation, and protocol errors.
- Session expiry/logout triggering closure.

**Never log full message payloads**, cookies, bearer tokens, session secrets, or private data. If message investigation is needed, log event/action types and minimal metadata under retention policy.

## 17. Lab: Building an Auth Service and WebSocket Backend in Node.js

The lab runs on localhost to observe boundaries between Nginx, the auth service, and the WebSocket application. Use unencrypted HTTP/WS **strictly on the lab machine's loopback**; production requires `wss://` and TLS to backends if dictated by the threat model.

### Prepare the Directory

```bash
mkdir -p "$HOME/nginx-ws-auth-lab"
cd "$HOME/nginx-ws-auth-lab"
npm init -y
npm install ws
```

Create `auth-server.js`, `ws-server.js`, and `ws-client.js` in the lab directory. Never place real sessions or production credentials into sample code.

### Auth Service: Verify Cookie and Return Principal

```javascript
const http = require("node:http");

const sessions = new Map([
  ["lab-session", "lab-user"]
]);

function readSession(cookieHeader = "") {
  const pair = cookieHeader
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith("session="));

  return pair ? decodeURIComponent(pair.slice("session=".length)) : "";
}

http.createServer((req, res) => {
  if (req.method !== "GET" || req.url !== "/verify") {
    res.writeHead(404);
    res.end();
    return;
  }

  const user = sessions.get(readSession(req.headers.cookie));
  if (!user) {
    res.writeHead(401);
    res.end();
    return;
  }

  res.writeHead(204, { "X-Auth-User": user });
  res.end();
}).listen(9002, "127.0.0.1", () => {
  console.log("Lab auth service at 127.0.0.1:9002");
});
```

A fixed session map lets us reproduce successes and failures. Production requires a session store, expiry, revocation, rotation, and real account status checks; never hardcode session IDs.

### WebSocket Backend: Trust Headers Only from Nginx and Authorize Actions

```javascript
const http = require("node:http");
const { WebSocketServer } = require("ws");

const server = http.createServer();
const wss = new WebSocketServer({
  noServer: true,
  maxPayload: 64 * 1024,
  perMessageDeflate: false
});

server.on("upgrade", (req, socket, head) => {
  const user = req.headers["x-authenticated-user"];

  // Lab backend only accepts requests authenticated by Nginx.
  if (!user) {
    socket.write(
      "HTTP/1.1 401 Unauthorized\r\nConnection: close\r\n\r\n"
    );
    socket.destroy();
    return;
  }

  wss.handleUpgrade(req, socket, head, (ws) => {
    ws.user = user;
    wss.emit("connection", ws, req);
  });
});

wss.on("connection", (ws) => {
  ws.on("message", (raw, isBinary) => {
    if (isBinary) {
      ws.close(1003, "Binary not supported");
      return;
    }

    let message;
    try {
      message = JSON.parse(raw.toString());
    } catch {
      ws.close(1007, "Invalid message");
      return;
    }

    if (message.action === "echo") {
      ws.send(JSON.stringify({ type: "echo", data: message.data }));
      return;
    }

    if (message.action === "read:private" && ws.user === "lab-user") {
      ws.send(JSON.stringify({ type: "private-data", user: ws.user }));
      return;
    }

    ws.send(JSON.stringify({ type: "error", error: "forbidden" }));
  });
});

server.listen(9001, "127.0.0.1", () => {
  console.log("Lab WebSocket backend at 127.0.0.1:9001");
});
```

The backend binds to loopback so external clients cannot call it directly. `X-Authenticated-User` is trusted only when overwritten by Nginx and no bypass path reaches the backend. Production requires mapping principals/roles/tenants from a trusted registry and full authorization for each action.

## 18. Lab Nginx Configuration and Test Client

### Nginx Config

Place `map`/`upstream` blocks in the `http` context, then add `server` to an included site:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

upstream auth_backend {
    server 127.0.0.1:9002;
}

server {
    listen 127.0.0.1:8080;
    server_name _;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        auth_request /_ws_auth;
        auth_request_set $auth_user $upstream_http_x_auth_user;

        proxy_pass http://ws_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location = /_ws_auth {
        internal;
        proxy_pass http://auth_backend/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Cookie $http_cookie;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Original-URI $request_uri;
    }
}
```

The `127.0.0.1:8080` listener and loopback upstreams keep the lab on the same host. If Nginx runs in a different container from Node.js, use appropriate service names/networks and firewall restrictions; never swap in a public address.

Validate before reloading:

```bash
sudo nginx -t
sudo nginx -T
```

Reload only after `nginx -t` passes. `auth_request` must be built into the binary; if Nginx reports `unknown directive`, check the `ngx_http_auth_request_module` module and configure flags.

### Test Client

Create `ws-client.js`:

```javascript
const WebSocket = require("ws");

const origin = process.env.ORIGIN === undefined ? "https://app.example.test" : process.env.ORIGIN;
const cookie = process.env.COOKIE || "session=lab-session";

const ws = new WebSocket("ws://127.0.0.1:8080/ws/notifications", {
  headers: { Origin: origin, Cookie: cookie }
});

let received = 0;

ws.on("open", () => {
  console.log("WebSocket connected");
  ws.send(JSON.stringify({ action: "read:private" }));
  ws.send(JSON.stringify({ action: "admin.deleteUser" }));
});

ws.on("message", (data) => {
  console.log(data.toString());
  received += 1;
  if (received >= 2) ws.close(1000, "lab complete");
});

ws.on("unexpected-response", (_request, response) => {
  console.error("Handshake rejected:", response.statusCode);
  response.resume();
});

ws.on("error", (error) => {
  console.error("WebSocket error:", error.message);
});
```

Run three processes in three terminals: Nginx, the auth service, and the WebSocket backend.

```bash
node auth-server.js
```

```bash
node ws-server.js
```

```bash
node ws-client.js
```

Expected output with valid lab Origin and cookie:

- The handshake is allowed by Nginx and returns 101.
- Message `read:private` receives a `private-data` response because the principal is `lab-user`.
- Message `admin.deleteUser` is rejected by the backend with `forbidden` because it is outside the demo permissions.


**Disallowed Origin:**

```bash
ORIGIN="https://evil.example" node ws-client.js
```

Expect Nginx to return 403 before either the auth service or WebSocket backend receives Upgrade.

**Invalid session cookie:**

```bash
COOKIE="session=invalid" node ws-client.js
```

Expect the auth service to return 401 and Nginx not to forward the request to the WebSocket backend.

**Omitting Origin:**

```bash
ORIGIN="" node ws-client.js
```

Expect rejection because the map defaults to 0. In PowerShell, set the environment variable via `$env:ORIGIN="..."` before running Node, then clear/reset the variable after the test.

**Bypassing Nginx to call the backend directly:** the backend binds only to `127.0.0.1`, so clients from other hosts cannot reach it. On the same host, calling it directly without `X-Authenticated-User` should return 401 from the backend. This demonstrates why the backend must be protected from bypass paths.

The lab does not implement real sessions/roles, public TLS, distributed revocation, or session expiry. Its goal is observing the Origin gate, handshake authentication, and message authorization separately.
## 19. Troubleshooting Handshake Failures and Trust Boundaries

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP 403 before Upgrade | Origin not in allowlist, empty Origin, or `null` | Record exact scheme/host/port; check map entries and browser environment |
| HTTP 401 on handshake | Missing, expired, or invalid session/token | Check auth service, cookie scope, expiry, and session store |
| HTTP 500 when using `auth_request` | Auth subrequest returned status outside 2xx/401/403, timed out, or module error | Check error log and auth service status/latency |
| `unknown directive "auth_request"` | Module not built/loaded | Check `nginx -V` and configure flags/package modules |
| Backend returns 400/426 instead of 101 | Missing Upgrade/Connection headers or wrong HTTP version | Check `proxy_http_version`, `Upgrade`, `Connection`, and backend logs |
| HTTP 502 | WebSocket upstream not running, wrong port/network, or upstream TLS error | Check `upstream_addr`, error log, connectivity from Nginx host |
| Socket closes after ~60 seconds of silence | `proxy_read_timeout` expired because upstream sent no data | Check ping/pong, read gap timeout, and backend heartbeat |
| Socket remains open after logout | Backend did not revoke/close sockets by session | Check session → connections mapping and logout event |
| Backend receives spoofed `X-Authenticated-User` | Bypass path around Nginx or backend trusts client headers | Bind/private network, ACL, and proxy header overwrite |
| Access log appears late | Nginx logs when request/tunnel completes | Check application connection events and real-time metrics |
| Client sends valid Origin yet still lacks access | Origin is only a browser-context check | Check authentication and authorization separately |
| Node/CLI test with unknown Origin gets 403 while browser test succeeds | Real browser cookie flow unchecked or another endpoint exists | Test with a logged-in browser from another origin you control |

### Testing CSWSH Properly

A Node.js client can set `Origin` itself, so CLI tests only verify whether Nginx compares the header. To test CSWSH, use a **real browser** in an authorized lab:

1. Log into the lab application so the browser holds a session cookie.
2. Open a lab page on a different origin under your control.
3. From that page, try opening a WebSocket to the lab endpoint.
4. Observe the browser Network/WebSocket handshake and whether the cookie is sent per SameSite policy.
5. The endpoint must reject Origins outside the allowlist before sending private data.
6. Repeat with a valid origin while the user is logged out to verify authentication is still enforced.

Do not use Node/CLI Origin spoofing as proof that browsers are protected; browsers generate Origin themselves and enforce cookie policies differently from custom clients.

## 20. Self-Test Exercises and Suggested Answers

**Exercise 1.** A WebSocket handshake returns 101. Does that prove the user is logged in and authorized to read data?

*Hint:* No. 101 only confirms the protocol upgrade. Authentication and authorization must be enforced separately.

**Exercise 2.** Why is a valid Origin not an authentication credential?

*Hint:* Browsers attach Origin automatically, whereas non-browser clients can set the header freely. Origin only helps enforce browser-context control.

**Exercise 3.** An unknown website opens a WebSocket to the app; the browser automatically attaches the session cookie. What is the risk?

*Hint:* CSWSH. Validate Origin against an exact allowlist and authenticate the session.

**Exercise 4.** Can configuring CORS `Access-Control-Allow-Origin` alone protect WebSockets?

*Hint:* No. Fetch/XHR CORS does not replace Origin validation during a WebSocket handshake.

**Exercise 5.** Why should you not allow every Origin ending in `example.test` with a simple regex?

*Hint:* Unanchored matching can accept fake hostnames such as `evil-example.test`. Compare exact scheme, host, and port.

**Exercise 6.** Nginx uses `auth_request` and receives 204 from the auth service. What happens?

*Hint:* 2xx lets the request proceed; 401/403 rejects it; other statuses are treated as authorization subrequest errors.

**Exercise 7.** After Upgrade, does each WebSocket message invoke `auth_request` again?

*Hint:* No. The backend must authorize each action/message and manage session expiry/logout.

**Exercise 8.** Why must `X-Authenticated-User` be overwritten at Nginx and backend bypasses blocked?

*Hint:* Otherwise, a client could forge the header directly and trick the backend into treating it as a verified principal.

**Exercise 9.** Does `proxy_read_timeout 1h` mean the socket closes automatically after exactly one hour?

*Hint:* No. It is the wait interval between consecutive reads from upstream. Upstream heartbeats reset the timeout.

**Exercise 10.** Does Nginx's access log record every JSON message after 101?

*Hint:* No. It logs handshake/request metadata; the application must log required message/authz events without logging secrets or sensitive payloads.

**Exercise 11.** The browser WebSocket API does not allow setting an arbitrary Authorization header. Should you put long-lived tokens in the query string?

*Hint:* No. URLs can be logged in proxies/APMs/logs. Prefer protected session cookies or short-lived single-use tickets; authenticating via the first message is possible as long as no data is sent before verification.

**Exercise 12.** Why can IP-based rate limits impact multiple legitimate users?

*Hint:* Users may share a NAT or sit behind the same LB. Configure Real IP/trusted proxies properly and prefer per-principal quotas in the application.

**Exercise 13.** A user logs out yet the socket keeps receiving events. Which layer is missing?

*Hint:* Session lifecycle/revocation and a mechanism to close associated sockets on logout or session expiry.

**Exercise 14.** A WebSocket server receives large binary frames and parses them directly. What must be added?

*Hint:* Max payload limits, data-type validation, schema/format checks, rate limiting, and backpressure.

**Exercise 15.** Nginx proxies WebSocket over HTTPS, while `proxy_pass` uses HTTP to a backend on another host. Is the internal leg encrypted?

*Hint:* No. WSS protects only client → Nginx. Use upstream HTTPS and verify certificates if the threat model requires it.

## 21. Deployment Checklist and Conclusion

- [ ] Use `wss://` in production; define clearly whether TLS terminates at CDN/LB or Nginx.
- [ ] Forward HTTP/1.1 Upgrade with `Upgrade` and `Connection` properly; verify Nginx and upstream versions.
- [ ] Build an Origin allowlist matching exact scheme, hostname, and port; reject unknown/disallowed Origins per policy.
- [ ] Never treat Origin, Host, `Sec-WebSocket-Key`, or `Sec-WebSocket-Protocol` as credentials.
- [ ] Authenticate the handshake using sessions/tokens/mTLS or `auth_request` as appropriate.
- [ ] Protect cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags and clear session lifecycles.
- [ ] Keep long-lived tokens out of query strings; redact logs if using one-time tickets.
- [ ] Backend trusts identity headers only when overwritten by a trusted proxy; block bypass paths.
- [ ] Authorize every message/action/resource/tenant; never infer permissions from handshake success.
- [ ] Close/revalidate sockets on logout, session expiry, revocation, or account lock.
- [ ] Limit handshake rates, concurrent connections, message rates, payloads, and queue/backpressure.
- [ ] Align ping/pong and `proxy_read_timeout` with inactivity intervals; avoid reflexive infinite timeouts.
- [ ] Log handshakes, connection lifecycles, and security events without logging cookies, tokens, or full message payloads.
- [ ] Test valid/invalid Origins, valid/invalid sessions, per-message permissions, logout, and connection timeouts.
- [ ] Verify `nginx -t`, upstream reachability, and auth modules before reloading; prepare rollback.

**Conclusion:** Securing WebSocket requires three separate layers: **Origin validation** protects browser context and mitigates CSWSH; **authentication** establishes the principal at handshake time; and **authorization** governs every message/action throughout the socket's lifetime. Nginx can check Origin, invoke `auth_request`, forward Upgrade, enforce connection limits, and log metadata, yet after 101 it forwards frames through a tunnel without enforcing application permissions on message contents. The backend must validate every action, manage session expiry/logout, cap payloads/rates, and close connections when access is revoked. A connection is secure only when credentials, origin, business permissions, and the path to the backend all stay within well-designed trust boundaries.

### References

- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): HTTP/1.1 Upgrade, hop-by-hop headers, and `proxy_read_timeout`.
- [NGINX — ngx_http_auth_request_module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html): authorization subrequests and 2xx/401/403 status handling.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy headers and upstream timeouts.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): handshake, Origin, and WebSocket framing.
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html): CSWSH, authentication, message authorization, resource limits, and logging.
- [OWASP Web Security Testing Guide — WebSockets](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side/10-WebSockets): testing Origin allowlists and Cross-Site WebSocket Hijacking.
