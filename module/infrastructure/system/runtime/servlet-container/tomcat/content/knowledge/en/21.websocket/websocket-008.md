# Authentication, Authorization, and Origin Validation

WebSocket enables browsers or client applications to establish a long-lived bidirectional channel with Apache Tomcat. After the **HTTP handshake**, the connection can persist for minutes or hours and exchange consecutive messages without passing through traditional HTTP authentication on every message. This brings latency benefits, but also introduces clear risks: unauthorized connections, malicious websites abusing a user's cookies, or a logged-in client attempting to subscribe to another tenant's data.

To protect WebSocket, distinguish **three control layers**:

1. **Authentication:** who is establishing the connection, and what proof of identity is accepted?
2. **Authorization:** which endpoints is that identity allowed to connect to, which commands may it send, and which resources/tenants' data may it receive?
3. **Origin validation:** which web page origins are allowed to ask a browser to open a WebSocket to the server? This defends against *Cross-Site WebSocket Hijacking* (CSWSH), **not** as proof of identity.

This lesson walks from HTTP Upgrade to the Jakarta WebSocket API on Tomcat, covering cookie/token/mTLS strategies, Origin validation, per-message permission enforcement, and production security testing.

## 1. WebSocket begins with an HTTP handshake

In the common case over HTTP/1.1, the browser sends a connection upgrade request:

~~~http
GET /shop/ws/private/events HTTP/1.1
Host: shop.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://shop.example.com
Cookie: JSESSIONID=example-session-id
~~~

If conditions are valid, the server can reply:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Sample values follow the handshake format; they are not real credentials. `Sec-WebSocket-Key` is a handshake nonce, **not an authentication token**. `Sec-WebSocket-Accept` proves the server processed the nonce per protocol, **not that the client is authorized to access business data**.

Overall flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse proxy
    participant T as Tomcat
    participant S as Security/Identity
    participant E as Jakarta WebSocket Endpoint

    B->>P: HTTPS/WSS handshake + Cookie + Origin
    P->>T: Forward request to restricted backend
    T->>S: Authenticate and check permission to open endpoint
    S-->>T: Allow or deny
    T->>T: Validate Origin and WebSocket handshake
    alt Rejected before upgrade
        T-->>B: HTTP 401/403 or appropriate error
    else Permitted to upgrade
        T-->>B: HTTP 101 Switching Protocols
        T->>E: @OnOpen / Session
        B->>E: Subscribe/publish message
        E->>S: Check permission for action and resource
        S-->>E: Allow or deny
        E-->>B: Permitted message or policy close
    end
~~~

The diagram depicts the protection goal; the exact execution order of security filters, container authentication, WebSocket filters, and Configurator must be verified on your running Tomcat/framework version.

**Key distinction:** rejecting **before sending HTTP 101** prevents the WebSocket connection from forming. If you only close the connection inside `@OnOpen`, the upgrade already succeeded; at that point the server sends a WebSocket close frame (e.g., close code 1008) rather than HTTP 401/403.

## 2. Authentication, authorization, and Origin answer different questions

| Layer | Question | Example check | What it does not replace |
|---|---|---|---|
| Authentication | Who is the client? | Valid session cookie, principal, access token, client certificate | Does not by itself state which orders the user may view |
| Authorization | What is that identity permitted to do? | `VIEW_ORDER` permission, room membership, tenant ownership | Does not prove the request originated from a legitimate website |
| Origin validation | Which page initiated the connection in the browser? | Allowlist `https://shop.example.com` | Does not verify user or non-browser client |
| Transport security | Is the channel protected? | WSS/TLS, certificates, mTLS if needed | Does not decide application data permissions |
| Rate/size limits | Is the client exceeding allowed load? | Connections/user, message size, send rate | Does not replace authentication/authorization |

For instance, a user validly logged in at `shop.example.com` may still **not** be authorized to subscribe to room `tenant-B`. Similarly, a website with a valid Origin does not become an authenticated user if the request lacks valid credentials.

The secure model is **layered checks, never picking a single check alone**.

## 3. Why does WebSocket need Origin validation?

Browsers typically enforce Same-Origin Policy on many APIs such as `fetch`, yet **WebSocket is not automatically governed by the same CORS preflight and Access-Control-Allow-Origin mechanism as a normal fetch request**. JavaScript on one page can attempt to create a WebSocket to a different hostname.

If the server uses session cookies to identify users, the browser may send cookies per active cookie policy on the WebSocket handshake. A page controlled by an attacker could then attempt to open a socket to the logged-in application and read/send messages if the server does not check the origin.

Example:

~~~javascript
// Simulates dangerous behavior; never run in production.
// Executed on page https://attacker.invalid
const socket = new WebSocket(
  "wss://shop.example.com/shop/ws/private/events"
);
socket.onmessage = event => {
  console.log("Untrusted page received data:", event.data);
};
~~~

If the browser sends an active cookie and the server relies solely on cookies, that channel becomes authenticated as the victim. This risk is called **Cross-Site WebSocket Hijacking (CSWSH)**, similar to CSRF but more severe because the attacker can exchange bidirectional data.

**Origin validation** lets the server recognize that the page initiating the WebSocket is not in the list of allowed origins.

## 4. What form does the Origin header take?

Suppose an HTML page is opened at:

~~~text
https://shop.example.com/orders
~~~

When the page's JavaScript opens:

~~~javascript
new WebSocket("wss://ws.example.com/shop/ws/private/events");
~~~

Origin is typically:

~~~http
Origin: https://shop.example.com
~~~

**Origin expresses the origin of the page initiating the connection, not necessarily the hostname of the WebSocket endpoint.** It comprises scheme, host, and port if non-default; it excludes URL path/query. Examples:

| Page opening WebSocket | Typical Origin value |
|---|---|
| `https://shop.example.com/cart` | `https://shop.example.com` |
| `https://shop.example.com:8443/cart` | `https://shop.example.com:8443` |
| `https://admin.example.com/` | `https://admin.example.com` |
| `http://localhost:3000/` | `http://localhost:3000` |
| Page with opaque origin | May be `null` |
| Non-browser client | May omit Origin or set any arbitrary value |

Because an HTTPS page's Origin starts with `https://`, do **not** mechanically compare Origin against the string `wss://shop.example.com`.

If the product serves only one official web site, allow that **exact origin** rather than every subdomain or any value containing the substring "example.com". Origin `https://shop.example.com.attacker.invalid` is clearly not equivalent to `https://shop.example.com`.

## 5. Origin is not an authentication method

Browsers normally control how JavaScript sets the Origin value. However, a non-browser client (CLI, bot, service) can manually send:

~~~http
Origin: https://shop.example.com
~~~

Therefore:

- `Origin` is a **signal to defend against browser cross-site requests**, not a signature or credential.
- A valid Origin is insufficient to grant connection access.
- A client sending no Origin might be a legitimate non-browser client, or it might be a spoofing tool.
- For **browser-only** endpoints, require Origin to be present and match the allowlist.
- For **machine-to-machine** endpoints, build dedicated authentication (mTLS, bearer tokens via header-capable clients...) and explicitly decide whether Origin is relevant.

Never write code saying “if Origin is our domain, skip session/token checks.”

## 6. Checking Origin in Jakarta WebSocket Configurator

Jakarta WebSocket API supports `ServerEndpointConfig.Configurator.checkOrigin(String originHeaderValue)`. It can be overridden to apply a fixed allowlist per endpoint.

Example on Tomcat 10.1 using the `jakarta.websocket` namespace:

~~~java
package com.example.ws;

import jakarta.websocket.server.ServerEndpointConfig;
import java.util.Set;

public final class AllowedOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    private static final Set<String> ALLOWED_ORIGINS = Set.of(
        "https://shop.example.com",
        "https://admin.example.com"
    );

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        // Policy: this endpoint is for browsers only.
        // Reject absent Origin, null, and values not in the allowlist.
        return originHeaderValue != null
            && ALLOWED_ORIGINS.contains(originHeaderValue);
    }
}
~~~

When a client comes from another Origin or omits Origin, Configurator returns `false` so the container rejects the handshake. The exact HTTP code returned by Tomcat/proxy must be observed in practice; do not depend on a single error code.

**Design notes:**

- The allowlist above is sample data; move approved values into appropriate environment configuration if needed.
- Exact matching is safer than substring checks like `endsWith("example.com")` or `contains("example.com")`.
- Distinguish `http://` vs `https://`, and non-default ports.
- Never allow `*` on channels using sensitive cookies/credentials.
- Never allow `null` merely because it can appear in certain browser contexts.
- When the web app and WebSocket server sit on different domains, allowlist **the origin of the legitimate web page**, not just the WebSocket endpoint hostname.
- Do not store user data in **mutable fields of the Configurator**: a Configurator instance may be shared across many connections.

On Tomcat 9 and legacy Jakarta WebSocket applications, imports may be `javax.websocket.*`; Tomcat 10.1 uses `jakarta.websocket.*`. Do not mix the two namespaces in the same WAR.

## 7. Attaching Configurator to a WebSocket endpoint

Endpoint example:

~~~java
package com.example.ws;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.security.Principal;

@ServerEndpoint(
    value = "/ws/private/events",
    configurator = AllowedOriginConfigurator.class
)
public class PrivateEventsEndpoint {

    @OnOpen
    public void onOpen(Session connection) throws IOException {
        Principal principal = connection.getUserPrincipal();

        if (principal == null) {
            // Additional defense: handshake already upgraded.
            // Prefer rejecting HTTP before 101 at the authentication layer.
            connection.close(new CloseReason(
                CloseReason.CloseCodes.VIOLATED_POLICY,
                "Authentication required"
            ));
            return;
        }

        connection.setMaxIdleTimeout(120_000L);
        connection.setMaxTextMessageBufferSize(16 * 1024);
        connection.getUserProperties()
                  .put("principalName", principal.getName());
    }

    @OnMessage
    public void onMessage(String message, Session connection)
            throws IOException {
        // Demo accepts only one harmless command.
        // Business commands need per-message authorization.
        if (!"ping".equals(message)) {
            connection.close(new CloseReason(
                CloseReason.CloseCodes.VIOLATED_POLICY,
                "Unsupported command"
            ));
            return;
        }
        connection.getBasicRemote().sendText("pong");
    }
}
~~~

The example demonstrates a two-layer protected WebSocket endpoint: `AllowedOriginConfigurator` checks Origin and `@OnOpen` checks for a Principal. **It does not yet provide a mechanism to create the Principal.** For complete protection, configure authentication on the HTTP handshake path (Servlet container/Realm, security framework, or a verified handshake layer). If authentication does not run before upgrade, `getUserPrincipal()` can be `null` even when the browser has cookies.

`connection.getUserProperties()` belongs to **the current connection's WebSocket Session**, making it preferable to storing user data in shared fields or `ServerEndpointConfig.getUserProperties()` and assuming per-handshake isolation.

## 8. Rejecting before HTTP 101 is preferred

If unauthenticated users should receive `401` or under-privileged users `403`, checks should execute **during the HTTP request before upgrade**.

Approaches depend on stack:

- **Container-managed authentication:** configure a Realm/login mechanism and `security-constraint` for the WebSocket URL.
- **Framework security:** protect the HTTP handshake path with a filter chain properly integrated with Tomcat WebSocket.
- **Custom handshake guard:** a Filter or equivalent component only after confirming it executes **before WebSocket Upgrade is accepted**.
- **API gateway:** verify identity at the edge, while ensuring the backend validates/trusts the channel and prevents client bypass.

Do not assume every `@WebFilter` declared in a WAR intercepts the handshake in your desired order when Tomcat or a framework registers its own WebSocket filter. Verify actual filter ordering and responses for unauthenticated/unauthorized clients.

Using `@OnOpen` to close an unauthorized connection is **defense-in-depth**, not a replacement for rejecting prior to handshake.

## 9. Example restricting URLs with Servlet security-constraint

If the application uses **container-managed authentication**, you can protect WebSocket URLs via the deployment descriptor matching your Servlet version.

Excerpt from `WEB-INF/web.xml`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Private WebSocket</web-resource-name>
        <url-pattern>/ws/private/*</url-pattern>
    </web-resource-collection>

    <auth-constraint>
        <role-name>APP_USER</role-name>
    </auth-constraint>

    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<security-role>
    <role-name>APP_USER</role-name>
</security-role>
~~~

This XML snippet is only meaningful inside a `web-app` configuration with the right namespace/schema. You must also configure an appropriate **Realm, authentication method, and role mapping**; adding `security-constraint` alone does not tell Tomcat who is logged in.

Check the actual path: if the app has context path `/shop`, the pattern in the descriptor is normally `/ws/private/*`, **excluding** the `/shop` context prefix.

If TLS terminates at a reverse proxy, secure the backend and ensure Tomcat receives accurate `scheme/secure` via **proxy metadata with a trust boundary**; otherwise `CONFIDENTIAL` can cause unexpected redirects or loops. Never set `secure=true` on an HTTP Connector directly reachable from untrusted networks just to satisfy constraints.

## 10. Using HttpSession cookies for authentication

For web apps with login and `JSESSIONID` cookies, the typical flow:

1. User logs in over HTTPS via application/framework mechanism.
2. Server creates a valid authenticated session; browser holds the session cookie.
3. JavaScript opens `wss://...` to the WebSocket endpoint.
4. Browser sends the cookie if Domain/Path/SameSite/Secure policies permit.
5. Before upgrade, the security layer maps the cookie to server-side identity and roles.
6. The WebSocket handshake succeeds only if **authentication + authorization + Origin** are all valid.
7. Once connected, every sensitive command is still authorized individually.

Do not call `request.getSession()` merely to check identity, as it can create a new session for unauthenticated clients. If inspecting the session from the HTTP handshake, use a non-creating check such as `getSession(false)` or the framework's equivalent API.

### HttpSession and WebSocket Session are two distinct objects

| Object | API | Lifecycle |
|---|---|---|
| HTTP session | `jakarta.servlet.http.HttpSession` | User's HTTP requests; idle timeout/container manager |
| WebSocket connection session | `jakarta.websocket.Session` | One WebSocket connection from open to close |
| Principal | `java.security.Principal` | Identity attached by container/security layer to the connection/request |

Never use WebSocket's `Session.getId()` as if it were `JSESSIONID`. WebSocket Session ID is not the session cookie ID.

An HttpSession can expire or be invalidated while a WebSocket remains open. **Do not assume the container automatically closes all corresponding WebSockets the instant a user logs out.** Implement a revocation/close policy on logout, absolute expiration, or permission changes, especially for long-lived channels.

## 11. Cookie SameSite, Secure, and CSWSH

Cookie authentication is safe only when multiple controls work together:

- `Secure`: cookie is only sent by browsers over appropriate HTTPS/WSS connections.
- `HttpOnly`: page JavaScript cannot read the cookie via `document.cookie`.
- `SameSite`: restricts cookie transmission in certain cross-site contexts.
- Domain/Path: narrows where the cookie is sent.
- Session ID rotation: rotate ID on successful login to mitigate session fixation.
- Server-side logout: invalidate HttpSession and related credentials.

Deployment descriptor example:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

`SameSite` policy can be configured via Tomcat's `CookieProcessor` or framework depending on version. When UI and WebSocket endpoint reside on **two different origins**, test SameSite/cookie/Origin interactions; never blindly switch cookies to `SameSite=None` just to make connection errors go away.

**SameSite does not replace Origin validation.** Two subdomains can have different origins while still being same-site under cookie rules; a compromised page on a subdomain can still pose a CSWSH risk if WebSocket accepts any origin within the site.

## 12. Browser JavaScript cannot arbitrarily set Authorization headers

Standard browser WebSocket API:

~~~javascript
const socket = new WebSocket(
    "wss://shop.example.com/shop/ws/private/events"
);

socket.addEventListener("open", () => {
    socket.send("ping");
});

socket.addEventListener("message", event => {
    console.log(event.data);
});

socket.addEventListener("close", event => {
    console.log("close code", event.code);
});
~~~

Unlike `fetch`, the `new WebSocket(...)` constructor **does not allow JavaScript to set arbitrary HTTP headers**, such as `Authorization: Bearer ...`. This shapes authentication design:

- Browser apps typically use protected session cookies.
- Non-browser clients can explicitly send `Authorization` if the client library supports it.
- You can issue a **single-use, very short-lived connection ticket** from an HTTPS API before opening WebSocket.
- Another design sends an initial authentication message after upgrade, granting zero data send/receive rights until authentication completes.

Avoid stuffing sensitive access tokens into the URL query as a default habit: URLs readily appear in access logs, proxy logs, telemetry, or debug tools. Do not abuse `Sec-WebSocket-Protocol` to carry secrets; that header is meant for subprotocol selection, not a general credential channel.

If forced to pass a connection ticket via URL, make it short-lived, single-use, narrowly scoped, stripped from logs/telemetry, protected by WSS, and replay-resistant. Never use long-lived access tokens there.

## 13. Token authentication for non-browser clients and service-to-service

A backend service or CLI can open a WebSocket with credentials when its library allows customizing handshake headers:

~~~http
GET /shop/ws/private/events HTTP/1.1
Host: shop.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: example-base64-nonce
Authorization: Bearer REDACTED_TOKEN
~~~

This is an illustrative request; real clients must generate valid nonces. The security layer must verify:

- Token signature/MAC, issuer, audience, and expiration.
- Service or user identity and scope permissions.
- Revocation/rotation and handling of expired tokens on long-lived connections.
- Quotas, rate limits, concurrent connection counts.
- Server TLS certificates and network policies.

A token valid at handshake time is not guaranteed to remain valid forever. For multi-hour channels, enforce re-authentication, absolute lifetimes, revocation, or periodic permission re-checks. Do not check `exp` solely at socket open and leave the connection open indefinitely.

## 14. Mutual TLS when device or service authentication is needed

For internal systems or service-to-service communication, **mTLS** can authenticate clients by certificate during the TLS handshake.

~~~text
Service A -- WSS + client certificate --> TLS endpoint
                                         |
                                         v
                              Verify CA/cert/identity
                                         |
                                         v
                              Tomcat WebSocket endpoint
~~~

If Tomcat handles TLS/mTLS directly, client identity can be exposed via the corresponding Servlet/container APIs/attributes depending on config. If TLS terminates at a reverse proxy:

- The proxy must verify the client certificate.
- The backend must accept connections only from trusted proxies.
- If passing certificate/principal metadata in headers, the proxy must **strip client-supplied headers** and emit verified metadata.
- The backend must never directly trust `X-Client-Cert` or `X-User` from the Internet.
- The application still needs to map certificates to user/service accounts and specific roles/tenants.

mTLS excels at service/client identification, yet does not decide which tenant rooms that endpoint is authorized to subscribe to.

## 15. Authorization must happen before and after Upgrade

Two kinds of authorization are needed:

**Endpoint-opening authorization:** is the user allowed to open `/ws/private/events`? Checked at HTTP handshake via the appropriate security layer; e.g., role `APP_USER`.

**Data and command authorization:** once the socket is open, is the user allowed to `SUBSCRIBE order:123` or `SEND room:tenant-B`? Decided in handlers/backends per action and resource.

Example policy table:

| Action | Required check |
|---|---|
| Open private endpoint | Authentication, endpoint access permission, Origin allowlist |
| Subscribe to a user's room | Matching user ID or server-verified membership |
| Subscribe to a tenant's room | Active tenant membership, role, and topic view permission |
| Send message to another user | Send permission, anti-spam, and recipient check |
| Modify order status | Order permission, data validation, transaction/idempotency |
| Receive admin notifications | Admin role, appropriate scope, and audit channel |
| Switch active subscription | Reauthorize; never trust client's old membership claims |

Never treat `roomId`, `tenantId`, or `userId` sent by the browser as proof of ownership. They are only **resource identifiers** to look up and verify against the principal.

## 16. Command handling pattern by resource permissions

Pseudocode example for a `SUBSCRIBE` message with a JSON payload:

~~~text
onWebSocketMessage(connection, rawMessage):
    user = getAuthenticatedUser(connection)
    if user is null or user is revoked:
        close(connection, policy_violation)
        return

    command = parseAndValidate(rawMessage)

    if command.type == "SUBSCRIBE":
        resource = loadResource(command.resourceId)

        if resource is null:
            sendGenericNotFound(connection)
            return

        if !authorizationService.canView(user, resource):
            sendGenericForbidden(connection)
            return

        subscribe(connection, resource.channelId)
        sendAck(connection, command.requestId)
        return

    if command.type == "UPDATE":
        if !authorizationService.canUpdate(user, command.resourceId):
            sendGenericForbidden(connection)
            return

        updateInTransactionWithIdempotency(command)
        sendAck(connection, command.requestId)
        return

    close(connection, unsupported_command)
~~~

This is **pseudocode**, not runnable Java code. `canView` and `canUpdate` decisions must execute server-side from authenticated identity and current data, never from client-supplied flags like `isAdmin` or `owner`.

If a connection can switch from tenant A to tenant B, reauthorize subscriptions. When permissions are revoked, actively cancel subscriptions and stop sending matching events.

## 17. Preventing data leaks during broadcast and subscribe

A common bug is protecting the endpoint with login yet broadcasting every message to every connection:

~~~text
User A -> subscribe("orders")
User B -> subscribe("orders")
Server -> broadcast(Order A) to both A and B
~~~

If `orders` holds multi-tenant or multi-user information, this leaks data. Instead:

- Scope channels by **user/tenant/resource**.
- Bind membership to the real principal, never self-declared client strings.
- Check permissions at subscribe time and when permissions change.
- Verify publisher permissions per resource.
- Never publish sensitive content to shared public topics.
- Clean up subscriptions on connection close, session expiry, or user revocation.
- Protect logs/metrics so secret message contents are not recorded.

When scaling multiple Tomcat instances, an external broker/pubsub can distribute events, yet the broker must also enforce ACLs and tenant-scoped message routing. Never treat messages arriving from a trusted worker as proof that all subscribers are allowed to read them.

## 18. Permissions changing while WebSocket remains open

A WebSocket can outlive the HttpSession or access token used to establish it. Meanwhile:

- The user may log out.
- Backend sessions may expire.
- An admin may revoke project access.
- The user may be removed from a room/tenant.
- Tokens may be revoked.
- The connection may fail over on reconnect.

Therefore define a session policy for WebSockets:

| Mechanism | Purpose |
|---|---|
| Absolute connection lifetime | Force reconnect/re-authentication after a set period |
| Periodic identity check | Detect expired credentials or locked accounts |
| Per-command authorization | Never substitute connection-open permission for business permissions |
| Subscription revocation | Stop emitting events as soon as membership is revoked |
| Logout propagation | Close the socket or invalidate permissions on the server |
| Reconnect authentication | Re-verify everything when establishing a new connection |

Balance latency against revalidation cost. For sensitive financial, healthcare, or administrative data, verify permissions more frequently and close connections immediately upon revocation events.

**Never assume `HttpSession.invalidate()` automatically sends close frames to all WebSocket connections**: test and implement coordination via a registry/auth service or framework.

## 19. Safe inspection order for a WebSocket request

A verification chain should look like:

~~~text
1. TCP/TLS or WSS established
           |
           v
2. Only valid proxies/hosts reach backend
           |
           v
3. HTTP request reaches the target WebSocket endpoint
           |
           v
4. Check authentication and endpoint access permissions
           |
           v
5. Validate Origin per browser client policy
           |
           v
6. Validate WebSocket handshake and resource limits
           |
           v
7. Return 101 Switching Protocols
           |
           v
8. @OnOpen: defense-in-depth checks, attach per-connection state
           |
           v
9. Each message: validate + authorize + rate limit
           |
           v
10. @OnClose/@OnError: cleanup + audit
~~~

Execution order across steps 4–6 depends on container/framework; **what matters is that required checks finish before granting access or sending data**. Relying only on `@OnOpen` to authenticate means the server already accepted the WebSocket handshake and must clean up by closing afterward.

## 20. Proxies, WSS, and HTTP Upgrade

In production, WebSocket typically traverses a reverse proxy:

~~~text
Browser -- WSS --> Nginx / Load balancer
                       |
                       | HTTP/1.1 Upgrade or TLS to backend
                       v
                  Tomcat Connector
                       |
                       v
                @ServerEndpoint
~~~

Minimal Nginx example for WebSocket, with `map` placed inside the `http` block:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-chain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location /shop/ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_read_timeout 75s;
    }
}
~~~

This is a directional example, omitting full connection limits, trusted client IPs, default-server rejection of unknown hosts, or production TLS policies.

**Checks to perform:**

- Reverse proxy forwards `Upgrade` and `Connection` headers properly per HTTP/1.1 when using this handshake style.
- Backend Connector is not unintentionally exposed publicly; e.g., loopback only holds if the proxy is on the same host.
- Proxy **must never overwrite a malicious page's Origin with a valid Origin**. Doing so defeats Origin validation.
- Proxy must validate hostnames and sanitize `X-Forwarded-*`; backend never trusts client-supplied headers directly.
- `proxy_read_timeout` and heartbeats must align so idle sockets are not closed unexpectedly.
- If using HTTP/2 between client and proxy, WebSocket over HTTP/2 may need Extended CONNECT and matching support; do not assume all proxies/Tomcats behave identically. Test your real WebSocket flow.

Never fix CSWSH by hardcoding `Origin: https://shop.example.com` at the proxy for **every** request; Origin must reflect the page initiating the connection.

## 21. What do WSS and certificates protect?

`wss://` is WebSocket over TLS. It protects the connection in transit and verifies the server certificate when the client validates trust chains, SANs, and hostnames.

A WebSocket over `ws://` travels unencrypted and can be observed or tampered with on the wire. In production serving browsers, use WSS for endpoints carrying sensitive data or cookies.

However:

- WSS does not authenticate the user.
- WSS does not grant room/tenant access.
- WSS does not validate Origin in place of the app/container.
- If the proxy terminates TLS and sends internal HTTP, the proxy → Tomcat leg still needs secure networking/ACLs or TLS re-encryption per policy.
- Clients must verify certificates; disabling TLS verification is never a safe fix.

If using mTLS or identity headers at the proxy, verify the system cannot be bypassed by hitting the Tomcat port directly.

## 22. Size limits, connection caps, and message rate limits

An authenticated WebSocket can still overload the server if the client sends too many messages, holds too many connections, or sends oversized payloads.

Combine these controls:

| Control | Example | Purpose |
|---|---|---|
| Connections/user or IP | Limit by authenticated identity | Prevent opening thousands of sockets per account |
| Handshake rate limit | Upgrades allowed per minute | Mitigate brute force/reconnect storms |
| Max text/binary message size | Use Jakarta WebSocket Session limits | Block abnormal payloads |
| Idle timeout/heartbeat | Appropriate timeouts and Ping/Pong | Reclaim dead sockets; avoid infinite retention |
| Send queue/backpressure | Bound outbound pending messages | Prevent unbounded heap growth on slow clients |
| Validation/authorization | Check every command/resource | Prevent unauthorized access on valid sockets |
| Absolute lifetime | Force periodic re-authentication | Prevent connections holding stale rights indefinitely |

Example in `@OnOpen`:

~~~java
connection.setMaxIdleTimeout(120_000L);
connection.setMaxTextMessageBufferSize(16 * 1024);
connection.setMaxBinaryMessageBufferSize(64 * 1024);
connection.getAsyncRemote().setSendTimeout(5_000L);
~~~

These numbers are **for illustration and discussion**, not universal recommendations for every workload. A file-transfer app requires different binary sizes and streaming policies from a small-notification app.

Proxy rate limits help only partially: after HTTP Upgrade, messages are no longer individual HTTP requests, so standard HTTP request rate limits do not cap message rates. Enforce quotas inside WebSocket handlers or messaging services.

## 23. Connection state and shared mutable state pitfalls

Never store current identity in a static field on the Endpoint:

~~~java
// WRONG: all clients can access/overwrite this state concurrently.
private static String currentUserId;
~~~

Concurrent connections will mix up user identities, even sending events to the wrong user. Use `Session.getUserProperties()` on **the current WebSocket session**, or a dedicated connection context keyed by connection ID.

Notes on `ServerEndpointConfig.Configurator`:

- Never store user info in a mutable field on Configurator to read later in `@OnOpen`; Configurator is not guaranteed to be dedicated to a single handshake.
- Be cautious with `ServerEndpointConfig.getUserProperties()` inside `modifyHandshake`: endpoint config may be shared depending on implementation, so do not treat it as per-user state without verifying the contract/implementation.
- Prefer reading the container-attached Principal on the WebSocket Session, then building per-connection state.
- Connection-management maps must be thread-safe, cleaned up in `@OnClose/@OnError`, and retain no closed references.

If the endpoint needs an authentication service, integrate via framework-supported dependency injection/lifecycle rather than uncontrolled global mutable singletons.

## 24. Logging and monitoring WebSocket access

WebSocket creates one handshake request then sends many messages over that connection. Normal HTTP access logs do not capture the full lifecycle and per-message payloads. Combine metrics/logs across both proxy and WebSocket layers:

| Signal | Meaning |
|---|---|
| Handshake attempts and rejections | Detect auth, Origin, or policy failures |
| HTTP status prior to upgrade | 401/403/400/404/101 in context |
| Active connections | Live WebSockets per node/user |
| Messages in/out | System load and anomalies |
| Authorization denials | Rejected commands/rooms/resources |
| Close codes | 1000 normal, 1008 policy, 1009 too big... |
| Reconnect rate | Proxy timeouts, node deploys, or client bugs |
| Send queue/latency | Slow consumers and backpressure |
| Session revocations | Connections needing close/unsubscription |
| Origin mismatches | Probing or frontend misconfiguration |

**Never log** `JSESSIONID` cookies, bearer tokens, connection tickets, Authorization headers, or sensitive message contents. Use correlation IDs/connection IDs decoupled from credentials to tie handshakes to subsequent events.

If 403 handshakes spike, distinguish CSWSH attacks from a new frontend config or missing port in Origin. Investigate using filtered/protected data rather than turning on full-header logs containing secrets.

## 25. Testing handshakes and Origin on staging

Verification must prove not only that “browsers can connect,” but also that unauthorized connections are rejected.

Test matrix:

| Case | Expected outcome |
|---|---|
| Valid Origin + valid cookie/credential + right role | Upgrade accepted; valid messages work |
| Disallowed website Origin + valid credential | Rejected before upgrade by Origin policy |
| Valid Origin + missing credential | Rejected before upgrade by authentication |
| Valid Origin + user lacks role | Rejected before upgrade by authorization |
| Missing Origin on browser-only endpoint | Rejected per endpoint policy |
| Non-browser client spoofs valid Origin without token | Rejected; proves Origin is not authentication |
| User A subscribes to user/tenant B's resource | Rejected after resource authorization check |
| User logs out while socket open | Socket closed or loses permissions per policy |
| Token/session expires while socket open | Re-authenticated/closed per designed lifetime |
| Oversized or excessive messages | Bounded without degrading the system |
| Backend proxy port directly reachable from Internet | **Forbidden** by network design |

### Using curl to observe HTTP handshakes (not a full WebSocket client)

Example **rejection test** on your own staging system:

~~~bash
curl --http1.1 -i -N \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://attacker.invalid" \
  "https://shop.example.com/shop/ws/private/events"
~~~

If configured with an exact-origin allowlist, this request must be rejected before `101`, even when the endpoint is deployed. Some stacks choose `403` or another error code; most importantly, **no WebSocket connection is accepted**.

`curl` here is only for inspecting the HTTP Upgrade response, **not acting as a complete WebSocket client** to send/receive frames after 101. To test messages, close codes, and reconnects, use a proper WebSocket test client or browser script.

With a valid origin yet no cookie/token, changing `Origin` must never turn the request into an authenticated one.

## 26. Tomcat lab: protected endpoint and CSWSH test

**Context:** application `/shop` on Tomcat 10.1 serves logged-in users; WebSocket `/ws/private/events` pushes order notifications. The legitimate page runs at `https://shop.example.com`. An external site `https://attacker.invalid` must not connect using the user's cookie.

Run on staging:

1. Create `AllowedOriginConfigurator` with allowlist `https://shop.example.com`.
2. Declare `@ServerEndpoint` attaching the Configurator on the exact path.
3. Integrate authentication at HTTP handshake via container/framework matching your stack, requiring role `APP_USER`.
4. Ensure the frontend uses only `wss://` and session cookies have appropriate Secure/HttpOnly/SameSite policies.
5. Log in with a test account, open WebSocket from the legitimate page, observe `101`, `ping/pong` messages, and Principal.
6. Open a test page on another Origin using the same browser profile and attempt to open the socket; must be rejected by Origin policy.
7. Test a non-browser client with no credentials yet spoofing the valid Origin; must be rejected by auth.
8. Test a valid user lacking permission to view a specific `orderId` or `tenantId`; verify subscription is rejected.
9. Log out, invalidate the session, and observe the socket close/unsubscription policy.
10. Through Nginx/proxy, confirm Origin preserves the true source rather than being unconditionally rewritten to the allowlist.
11. Check connection/Origin/auth rejection metrics, close codes, and confirm logs leak no secrets.
12. Roll back the staging release if handshake/auth breaks after deployment.

Pass criteria hold only when **all three layers** — authentication, authorization, and Origin validation — are verified independently. A demo that only checks Origin and then accepts every message from any user does not meet security standards.

## 27. Common errors and troubleshooting

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Browser sends cookie yet gets 401 | Wrong cookie Domain/Path/SameSite, expired session, or handshake bypassed auth layer | Browser network tab, session store, filter/container auth |
| User logged in yet `getUserPrincipal()` is null | Framework stores identity in separate attribute/context without bridging to container principal | Handshake security integration, framework config |
| Valid user rejected for Origin | Mismatched scheme/port, frontend on different subdomain, outdated allowlist | Actual `Origin` header, allowlist policy |
| External website still connects | Missing Origin check or proxy rewrites Origin to valid value | Configurator, proxy header forwarding, CSWSH test |
| Non-browser client spoofs Origin and gets data | Server treats Origin as auth | Add authentication and separate permissions |
| Upgrade returns 101 then socket closes 1008 | Auth checked only inside `@OnOpen` | Move HTTP auth check before upgrade; keep close 1008 as fallback |
| User A reads tenant B's data | Missing per-resource authorization or room membership validation | Command handler, subscription registry, tenant policy |
| Logged out yet socket still receives messages | Active WebSocket subscriptions not revoked/canceled | Session lifecycle, connection registry, authorization refresh |
| Socket closes repeatedly after tens of seconds | Proxy idle timeout, insufficient heartbeat, or overly short token lifetime | Proxy read timeout, ping/pong, close reason |
| `403` only via proxy | Proxy/Origin/Host/trusted headers differ from direct path | TLS termination, Origin forwarding, Host, ACL |
| WebSocket fails to upgrade after adding proxy | Missing HTTP/1.1 Upgrade/Connection handling or wrong route rewrite | Nginx/ingress config, handshake logs |
| Many sockets inflate heap | Too many connections or unbounded send queues | Per-user limits, idle timeout, backpressure |
| Large messages error/close | Exceeded text/binary buffer or app parser/decoder limit | Session buffer size, message codec, 1009 close code |
| Valid WSS connects to wrong domain | Public Host/SNI/Origin and Catalina Context mapping misaligned | DNS/SNI, host policy, proxy route, endpoint path |

Never fix a 403 error by making `checkOrigin()` always return `true` when the app uses cookies. Doing so can turn a frontend misconfiguration into a CSWSH vulnerability.

## 28. Production checklist for WebSocket authentication and authorization

- [ ] Every endpoint has an explicit authentication policy (session cookie, token, or mTLS).
- [ ] Verified security layer runs **before HTTP 101** for unauthorized clients.
- [ ] `@OnOpen` has defensive checks if Principal is missing and sends no data when invalid.
- [ ] Browser endpoints enforce an exact scheme/host/port Origin allowlist.
- [ ] Null/missing Origin has an explicit policy; never permitted by default on private browser endpoints.
- [ ] Never use Origin as identity proof for non-browser clients.
- [ ] Never expect CORS preflight to protect WebSocket automatically.
- [ ] Session cookies use appropriate Secure, HttpOnly, and SameSite; CSWSH is tested.
- [ ] Browsers are not forced to pass long-lived access tokens in query URLs or subprotocols.
- [ ] Every subscribe/publish/update verifies permissions per resource, user, and tenant.
- [ ] Room membership never trusts client-declared userId/tenantId.
- [ ] Policies exist for logout, token expiry, permission revocation, and reconnect.
- [ ] Long-lived connections enforce absolute lifetime/reauth and appropriate heartbeats.
- [ ] WebSocket Session state is isolated; never store identity in static mutable fields.
- [ ] Limits exist for connections/user, message size/rate, and send queue/backpressure.
- [ ] Proxies preserve Origin, Upgrade, and Host without allowing header spoofing.
- [ ] Backend Tomcat cannot be accessed directly bypassing trusted proxies/gateways.
- [ ] WSS certificates are valid; mTLS/trusted identity headers are verified if used.
- [ ] Tested invalid Origin, missing token, wrong role, cross-tenant subscribe, and logout.
- [ ] Access logs/metrics record handshake denials and close codes without leaking secrets.
- [ ] Failover/reconnect tests and rollback plan exist for auth or proxy policy changes.

**Conclusion:** in Apache Tomcat, protecting WebSocket begins **before HTTP Upgrade** through authentication and endpoint access checks, paired with **Origin validation** to prevent untrusted websites from abusing browser cookies. Once connected, every subscription, command, and data-read right must still be checked per user/tenant/resource; long-lived sockets must also react to logout and revoked permissions. Origin is not a credential, WSS is not authorization, and a one-time check at handshake does not replace full-lifecycle connection controls.
