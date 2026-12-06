# Passing Authentication Credentials and Handling Expiration on the Browser Side

Applications running in a browser can use RSocket over WebSocket to receive notifications, open request-streams, or exchange bidirectional data via request-channel. However, browsers impose constraints when opening a WebSocket: the standard WebSocket API only accepts a URL and a list of subprotocols, and does not allow JavaScript to attach arbitrary HTTP headers such as `Authorization`.

RSocket solves a different part of the problem: once the WebSocket handshake succeeds, the client and server exchange RSocket frames. Credentials can be sent in **SETUP metadata** or **per-request metadata**. Therefore, you must distinguish HTTP upgrade authentication from RSocket authentication; these two phases can share the same identity, yet they do not automatically replace one another.

A solid design chooses the right credential scope, stores tokens securely in the browser, refreshes tokens before expiration, handles active streams, and reconnects in a controlled manner. An RSocket connection can outlive an access token, so successfully opening a socket does not guarantee the socket stays authorized forever.

## 1. Two Distinct Authentication Phases

When a browser connects to RSocket over WebSocket, the process has two phases:

1. **WebSocket handshake:** the browser sends an HTTP Upgrade request to open the WebSocket. The server can inspect cookies, `Origin`, and handshake details sent automatically by the browser.
2. **RSocket SETUP and interactions:** after the WebSocket opens, the client sends a SETUP frame to negotiate the RSocket session. Here it can send authentication metadata per the RSocket extension. Subsequent requests can also carry their own metadata.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant W as WebSocket Endpoint
    participant R as RSocket Server
    participant S as Spring Security
    B->>W: HTTP Upgrade + Cookie + Origin
    W->>W: Validate handshake / Origin
    W-->>B: 101 Switching Protocols
    B->>R: RSocket SETUP + auth metadata
    R->>S: Authenticate credential
    S-->>R: Principal / reject
    R-->>B: SETUP accepted or connection rejected
    B->>R: Request + route + payload
    R->>S: Request authentication/authorization
    S-->>R: Allow or deny
    R-->>B: Response / stream
~~~

Cookies sent during the WebSocket handshake do not automatically turn into RSocket Bearer Token Authentication metadata. If an application wants to bind a cookie-based identity to an RSocket session, the server must explicitly integrate and verify how identity crosses the handshake boundary. With Spring Security RSocket, a direct approach is to send credentials via RSocket authentication metadata.

## 2. Why Can't the Browser Set an Authorization Header on WebSocket?

The Fetch API allows setting an `Authorization` header:

~~~javascript
await fetch("/api/profile", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

However, the standard WebSocket constructor only takes the form:

~~~javascript
const socket = new WebSocket(
  "wss://api.example.com/rsocket"
);
~~~

Or with subprotocols:

~~~javascript
const socket = new WebSocket(
  "wss://api.example.com/rsocket",
  ["rsocket"]
);
~~~

There is no `headers` or `options` parameter to set `Authorization`. Subprotocols exist to negotiate the application protocol and are not an appropriate place to stuff a Bearer token. Tokens placed in URL query strings also tend to leak into access logs, telemetry, browser history, or monitoring systems.

With RSocket, tokens can be sent in SETUP or request metadata after the WebSocket is upgraded. This keeps credentials inside the binary payload of the application protocol without needing custom HTTP headers.

## 3. Choosing Authentication at SETUP vs. Per Request

Spring Security supports authenticating RSocket at SETUP, per request, or both. The choice depends on how the application uses connections.

| Model | When suitable | How tokens are handled |
|---|---|---|
| SETUP authentication | One connection is bound to one user/device | Send the token when opening the RSocket session |
| Request authentication | One connection is shared across multiple users | Send the token in each request's metadata |
| Two-tier combination | Both gateway/service identity and user identity require authentication | Authenticate the connection at SETUP, and the user per request |

**One user per connection:** the browser fetches a fresh access token and creates an RSocket connection with the token in SETUP. If the token expires and policy requires a fresh token, the client refreshes the token, closes the old connection, opens a new connection, and restores subscriptions.

**One connection shared across multiple users:** never bind the connection to the first user's token and reuse it for everyone. Each request needs the corresponding user's credentials. This is especially important if a backend opens a single RSocket connection to a downstream service to serve multiple browser sessions.

**Two-tier combination:** SETUP can prove that the application/gateway is permitted to open a connection, while each request carries end-user credentials for per-user authorization.

No single choice fits every system automatically. Define who a connection represents and which identity each request must be checked against.

## 4. Sending a Bearer Token in RSocket SETUP with rsocket-js

The example below uses the **rsocket-js 0.x** API with composite metadata. RSocket JS has independent packages such as `rsocket-core` and `rsocket-websocket-client`. The `1.0 alpha` release is a TypeScript rewrite with API changes; do not mix 0.x examples with alpha APIs in the same project.

Install compatible packages from the same version line:

~~~bash
npm install rsocket-core@0.0.29-alpha.0 rsocket-websocket-client@0.0.29-alpha.0
~~~

Example creating a connection with a bearer token in SETUP:

~~~javascript
import {
  RSocketClient,
  BufferEncoders,
  JsonSerializer,
  IdentitySerializer,
  APPLICATION_JSON,
  MESSAGE_RSOCKET_COMPOSITE_METADATA,
  MESSAGE_RSOCKET_AUTHENTICATION,
  encodeCompositeMetadata,
  encodeBearerAuthMetadata
} from "rsocket-core";

import RSocketWebsocketClient
  from "rsocket-websocket-client";

function createSetupMetadata(accessToken) {
  return encodeCompositeMetadata([
    [
      MESSAGE_RSOCKET_AUTHENTICATION,
      encodeBearerAuthMetadata(accessToken)
    ]
  ]);
}

export async function connectRSocket(accessToken) {
  const client = new RSocketClient({
    serializers: {
      data: JsonSerializer,
      metadata: IdentitySerializer
    },
    setup: {
      keepAlive: 60000,
      lifetime: 180000,
      dataMimeType: APPLICATION_JSON.string,
      metadataMimeType:
        MESSAGE_RSOCKET_COMPOSITE_METADATA.string,
      payload: {
        metadata: createSetupMetadata(accessToken)
      }
    },
    transport: new RSocketWebsocketClient({
      url: "wss://api.example.com/rsocket"
    }, BufferEncoders)
  });

  return client.connect();
}
~~~

Points to note:

- `MESSAGE_RSOCKET_AUTHENTICATION` is the MIME type of the authentication metadata extension.
- `encodeBearerAuthMetadata(accessToken)` encodes the content in Bearer authentication format.
- `encodeCompositeMetadata(...)` wraps the authentication entry into composite metadata.
- `IdentitySerializer` preserves the pre-encoded metadata buffer; do not serialize composite metadata as JSON again.
- `BufferEncoders` helps the transport handle binary data according to the chosen `rsocket-js` version's API.
- `keepAlive` and `lifetime` are RSocket keepalive parameters, not JWT lifetimes.

This example assumes the token was obtained securely from the application's login flow. Never log tokens to the console or logs.

## 5. Spring Security Validating JWTs on the Server

On the server side, enable RSocket Security and configure a JWT decoder. Example:

~~~java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity security) {

        security
            .authorizePayload(authorize -> authorize
                .setup().hasRole("RSOCKET_CONNECT")
                .route("profile.me")
                    .hasAuthority("SCOPE_profile.read")
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            )
            .jwt(Customizer.withDefaults());

        return security.build();
    }

    @Bean
    ReactiveJwtDecoder jwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
            "https://identity.example.com"
        );
    }
}
~~~

Authorities in the example must match the claims and converter used by the application. `hasRole("RSOCKET_CONNECT")` typically checks for authority `ROLE_RSOCKET_CONNECT`; `hasAuthority("SCOPE_profile.read")` expects the corresponding authority mapped from the scope.

The configuration above demonstrates credentials at SETUP plus route authorization. `anyExchange().permitAll()` handles payloads without metadata; in a request-channel, subsequent payloads do not repeat the route metadata from the initial message opening the interaction. Therefore, handlers/domain services must still enforce permissions on each command. If using request authentication on a shared connection, configure SETUP according to gateway policy and require authentication per request instead of requiring every SETUP to carry an end-user role.

Minimal policy example for request authentication, where SETUP does not authenticate the end user but every request with metadata must be authenticated:

~~~java
security
    .authorizePayload(authorize -> authorize
        .setup().permitAll()
        .anyRequest().authenticated()
        .anyExchange().permitAll()
    )
    .jwt(Customizer.withDefaults());
~~~

Only use `setup().permitAll()` when the architecture protects connection opening at another layer, such as gateway identity, quotas, and resource limits. Per-request authentication does not eliminate the need to control socket creation.

Spring Boot can auto-register the security interceptor when the appropriate RSocket Security dependency is present. If configuring the server manually, attach the interceptor to the RSocket server's `SocketAcceptor`.

JWTs are validated for signature, issuer, expiration, and other checks by the decoder/converter. Never trust claims sent by the browser unless they are inside a verified token.

## 6. Sending Tokens Per Request

If a connection is shared or requires a fresh token per interaction, the client can include authentication metadata alongside the route in the request payload.

~~~javascript
import {
  MESSAGE_RSOCKET_ROUTING,
  MESSAGE_RSOCKET_AUTHENTICATION,
  encodeCompositeMetadata,
  encodeRoute,
  encodeBearerAuthMetadata
} from "rsocket-core";

function requestMetadata(route, accessToken) {
  return encodeCompositeMetadata([
    [MESSAGE_RSOCKET_ROUTING, encodeRoute(route)],
    [
      MESSAGE_RSOCKET_AUTHENTICATION,
      encodeBearerAuthMetadata(accessToken)
    ]
  ]);
}

function findProfile(socket, accessToken) {
  return socket.requestResponse({
    data: { includePreferences: true },
    metadata: requestMetadata(
      "profile.me",
      accessToken
    )
  });
}
~~~

This example assumes the socket is already open and serializers are configured compatibly. When sending a request, the token is attached alongside the route in composite metadata. The server can authenticate the request with Spring Security before executing the handler.

When the token refreshes, new requests use the new token. However, an already-open request-stream or request-channel is not automatically re-authenticated simply because the browser updates an `accessToken` variable in JavaScript. The metadata of the request that opened the interaction does not mutate with that variable.

## 7. Access Tokens Expiring While the Connection Remains Open

JWTs typically carry an `exp` claim. An access token can expire while the WebSocket and RSocket session remain active.

Distinguish between:

- **Token expiry:** the credential is no longer valid to authenticate new requests.
- **RSocket keepalive:** mechanism for detecting unresponsive peers.
- **RSocket lifetime:** configured maximum time a peer waits for keepalive.
- **Application session expiry:** user login session expires or is revoked.
- **Stream lifetime:** duration of an active interaction.

These boundaries are independent. Token expiration does not mean the WebSocket closes immediately at `exp`. If the server authenticates at SETUP, do not assume Spring Security will automatically close the socket when a JWT expires mid-stream. You need an explicit session and subscription lifecycle policy.

### Policy to define

1. The client knows when the token expires or receives `expires_in` from the auth server.
2. Refresh the token before expiration with a buffer to account for clock skew.
3. If authenticating per request, use the new token for new interactions.
4. If authenticating at SETUP, open a new connection with the new token.
5. Cancel old streams and reopen them from the confirmed cursor/offset if data recovery is needed.
6. If refresh fails or the session is revoked, close the connection and redirect the user to login.

Do not wait until the token has already expired to start refreshing. The browser may be suspended in the background, timers throttled, or the network slow, causing refresh to run too late.

## 8. Refreshing Tokens over HTTPS

A common pattern is for the browser to call an HTTPS endpoint to obtain a new access token. The refresh token should be kept in a secure server/BFF mechanism or an `HttpOnly` cookie; JavaScript does not need to read the refresh token.

Example refresh flow:

~~~javascript
async function refreshAccessToken() {
  const response = await fetch("/auth/refresh", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": readCsrfToken()
    },
    body: "{}"
  });

  if (!response.ok) {
    throw new Error("Unable to refresh login session");
  }

  return response.json();
}
~~~

This example assumes the application uses an `HttpOnly` session/refresh cookie and an appropriate CSRF token. Endpoint path, header name, and token issuance format are application contracts, not mandatory RSocket APIs.

### Refreshing before expiry

~~~javascript
async function ensureFreshToken(session) {
  const refreshSkewMs = 60_000;
  const now = Date.now();

  if (session.expiresAt - now > refreshSkewMs) {
    return session.accessToken;
  }

  const refreshed = await refreshAccessToken();

  session.accessToken = refreshed.access_token;
  session.expiresAt =
    Date.now() + refreshed.expires_in * 1000;

  return session.accessToken;
}
~~~

`expires_in` is calculated from the moment the response arrives. If the client reads `exp` from a JWT to schedule refreshes, that value is only for UI coordination; the server must still validate the token itself. Never rely on decoding a JWT payload in the browser to decide whether a token is valid.

Do not allow multiple tabs to refresh the same refresh token concurrently if the auth server uses token rotation. Coordinate via BFF, `BroadcastChannel`, or a single-flight lock to avoid cross-tab races.

## 9. Reconnecting After a SETUP Token Is Refreshed

If the token is sent only in SETUP, the simplest and most predictable approach is to open a new connection after refresh:

~~~mermaid
sequenceDiagram
    participant UI as Browser App
    participant Auth as Auth Server
    participant R as RSocket Server
    UI->>Auth: POST /auth/refresh
    Auth-->>UI: New access token
    UI->>R: WebSocket WSS + RSocket SETUP(new token)
    R->>R: Validate JWT
    R-->>UI: Connection accepted
    UI->>R: Subscribe from saved cursor
    R-->>UI: Replay subsequent events
~~~

A reconnect procedure:

1. Stop issuing new requests on the old connection.
2. Cancel or complete streams according to application policy.
3. Durably persist the last processed cursor/sequence.
4. Refresh the access token over HTTPS.
5. Close the old RSocket session using the close/dispose API matching the client version.
6. Create a new `RSocketClient` and send the token in SETUP.
7. Re-subscribe to streams from the confirmed cursor.
8. Use message IDs/idempotency keys to avoid duplicate processing after replay.

For streams carrying critical data, do not save only "the last item received." The cursor must reflect the last item committed at the business layer; otherwise, reconnecting could skip partially processed data.

## 10. Token Expiry While a Request-Stream or Request-Channel Is Running

A request-stream can stay open for minutes or hours. A request-channel may also continue receiving commands from the browser while the server streams responses.

Authentication metadata is usually sent in the payload that opens the interaction. Subsequent payloads in a channel do not necessarily repeat the route/auth metadata of the initial request. Therefore:

- A new token used for subsequent requests does not automatically replace the token on an already-running stream.
- Route-based authorization rules protect the moment the interaction opens.
- Subsequent commands in a channel must still verify business permissions and session state as required.
- If the session expires, the server must cancel the stream/subscription or require a reconnect.
- When reopening a stream, use a cursor or sequence so no data is missed.

If re-authentication mid-stream is required, design an explicit application protocol: for instance, a dedicated refresh/session-renew route where the new token is verified and the server updates session state or cancels the old stream and asks the client to reopen. Do not treat Metadata Push as a way to automatically replace a Spring Security-validated JWT across all active streams.

## 11. Cookies, BFF, and Storing Credentials in the Browser

Two patterns are common:

### Backend for Frontend (BFF)

The browser holds a session cookie with appropriate attributes; the BFF holds refresh tokens or OAuth credentials on the server side. When RSocket credentials are needed, the browser calls the BFF over HTTPS to obtain a short-lived access token or ticket per application policy.

Advantages:

- Refresh tokens stay out of JavaScript.
- `HttpOnly` cookies reduce the ability of scripts to read credentials.
- The server controls refresh, logout, and session revocation.
- Short-lived tokens scoped specifically for RSocket can be issued.

Cookies should be configured with `Secure`, `HttpOnly`, and an appropriate `SameSite` attribute. If state-changing HTTP requests exist, CSRF protection is still required per application architecture.

### SPA holding access tokens in memory

If an SPA performs OAuth Authorization Code + PKCE directly, prefer keeping access tokens in memory and using short lifetimes. Avoid storing bearer tokens or refresh tokens in `localStorage`/`sessionStorage`, because same-origin JavaScript can read them if XSS occurs.

In-memory storage does not eliminate XSS risk: malicious scripts running on the page can still read tokens or issue requests on the user's behalf. Enforce CSP, Trusted Types where appropriate, dependency hygiene, and output encoding.

Never embed client secrets or high-privilege API keys inside the JavaScript bundle. Any secret packaged into the frontend can be extracted by users.

## 12. Cookies and Protecting the WebSocket Handshake

Browsers may automatically send matching cookies during the WebSocket handshake. This is convenient for session-based auth, but increases Cross-Site WebSocket Hijacking risk if the server accepts connections from untrusted Origins.

The server should:

- Use WSS in production environments.
- Validate `Origin` against an exact allowlist.
- Avoid wildcards or loose substring checks.
- Use `SameSite` cookies matching the login flow.
- Add CSRF protection when cookie flows require it.
- Authenticate the session before granting access to data.
- Close connections on logout or session revocation.

Origin is a browser handshake defense signal, not absolute proof of authentication. Non-browser clients can spoof Origin. The server still requires application-layer authentication and authorization.

CORS does not replace Origin validation on the WebSocket handshake. Configuring CORS on HTTP token endpoints does not automatically protect the WebSocket upgrade endpoint.

## 13. Token Transmission Practices to Avoid

| Practice | Problem | Remedy |
|---|---|---|
| `Authorization` header on WebSocket constructor | Browser API does not support custom headers | Use RSocket authentication metadata or cookies/BFF |
| Token in query string | Can leak into logs, history, and monitoring | Use SETUP/request metadata or one-time tickets |
| Token in subprotocol | Misuses protocol negotiation, easily exposed in handshake logs | Use the metadata extension |
| Refresh token in `localStorage` | Readable by JavaScript/XSS | Keep on the BFF or in an `HttpOnly` cookie |
| SETUP token used forever | Session may outlive the token | Refresh + reconnect or use per-request authentication |
| Sending token in every data payload | Mixes credentials into business DTOs, easy to log accidentally | Use authentication metadata |
| Retrying forever with stale tokens | Creates error loops and unnecessary load | Refresh once, then require login if it fails |

## 14. Handling Auth Errors, Network Errors, and Reconnect

Not every connection error is an expired token. The browser must distinguish:

- WebSocket handshake rejected.
- RSocket SETUP rejected by the server.
- Request failed with an authentication/authorization error.
- Network dropped or tab changed state.
- Server restarted or proxy closed an idle connection.
- Stream cancelled because the user left the screen.

Reference policy:

| Error | Action |
|---|---|
| Token about to expire | Refresh before issuing new requests |
| Authentication failed due to expired token | Refresh over HTTPS, open new request/connection |
| Refresh token revoked | Clear local state and prompt re-login |
| Authorization denied | Show permission error; do not auto-retry |
| Temporary network loss | Reconnect with exponential backoff and jitter |
| Server closed connection | Check session, refresh if needed, then reconnect |
| Write request outcome unknown | Use idempotency key or query status before retrying |

Do not retry indefinitely on authentication errors. If the server rejects a refreshed token or the refresh endpoint returns a session error, stop reconnecting and direct the user to the login flow.

For write operations, a timeout can happen after the server committed but before the browser received the response. On retry, use an idempotency key to prevent executing side effects twice.

## 15. Logout and Session Revocation

When a user logs out:

1. Call the logout endpoint over HTTPS to invalidate the session/refresh token per policy.
2. Cancel open subscriptions and request-channels.
3. Close the RSocket connection.
4. Clear access tokens and `expiresAt` values from application memory.
5. Clear sensitive state from UI/caches appropriately.
6. Notify other tabs if the application supports multiple tabs.
7. The server cancels streams and rejects further requests using the revoked credential.

If a connection serves only one user, logout should close that connection. If a connection is shared among multiple users, cancel the interactions bound to the logged-out user without disrupting other users.

Do not merely delete the token from JavaScript and treat the session as terminated. The server must enforce credential revocation or expiration.

## 16. Keepalive, Lifetime, and Token Expiry Are Different Things

The `keepAlive` and `lifetime` parameters in RSocket SETUP control the `KEEPALIVE` cadence and how long a peer waits for a response. They are not login session timeouts.

Example:

~~~javascript
setup: {
  keepAlive: 60000,
  lifetime: 180000,
  dataMimeType: APPLICATION_JSON.string,
  metadataMimeType:
    MESSAGE_RSOCKET_COMPOSITE_METADATA.string
}
~~~

- `keepAlive`: interval for sending `KEEPALIVE`.
- `lifetime`: maximum time a peer waits for a `KEEPALIVE` response before treating the peer as dead.
- JWT `exp`: timestamp when the credential expires.
- Application session timeout: login session duration managed by the application.

Setting a short `keepAlive` does not make a JWT expire sooner. Setting a long `lifetime` does not extend user access rights. These boundaries must be managed separately.

## 17. Testing Credentials and Token Expiry

Test the browser handshake, RSocket authentication metadata, and stream lifecycle together.

| Scenario | Expected outcome |
|---|---|
| Browser opens WSS without session | Handshake or SETUP rejected per policy |
| Origin not in allowlist | WebSocket handshake rejected |
| Valid JWT in SETUP | Connection authenticated |
| JWT with invalid signature/issuer | SETUP or request rejected |
| JWT expired before opening connection | Authentication fails |
| JWT expires while stream is running | Stream/session handled according to explicit expiry policy |
| New request carries new token | Server validates the new token |
| Shared connection with two users | Each request resolves to the right principal |
| User logs out | User's streams cancelled and credentials revoked |
| Refresh endpoint fails | No infinite retries; login prompted |
| Reconnect after refresh | New SETUP uses the new token |
| Resubscribe after reconnect | Resumes from committed cursor |
| Write request times out then retries | Idempotency prevents duplicate side effects |
| Tab moves to background then resumes | Client checks expiry before using connection |

Use integration tests with real RSocket client/server instances to test authentication metadata and security interceptors. Browser automation can verify the WebSocket handshake, Origin, cookies, and tab offline/online behavior. Do not only mock the refresh function, because bugs often occur at the boundary between HTTP handshake, RSocket SETUP, and request metadata.

## 18. Implementation Checklist

- Distinguish WebSocket handshake from RSocket SETUP.
- Do not try to set an `Authorization` header via the browser `WebSocket` constructor.
- Choose SETUP auth or per-request auth based on the connection model.
- Use composite metadata and Bearer Authentication metadata with the right MIME type.
- Configure Spring Security JWT decoder and route authorization.
- Use WSS and validate Origin.
- Never place tokens in the URL or subprotocol.
- Keep refresh tokens on the BFF or in `HttpOnly` cookies whenever possible.
- Keep access tokens in memory with short lifetimes.
- Refresh before `exp` with clock-skew buffer.
- Implement reconnect and cursor-based resubscribe policies.
- Handle token expiry for active streams.
- Cancel connections/streams on logout or revocation.
- Never retry infinitely on auth/authorization failures.
- Use idempotency keys for retryable write requests.
- Test multiple tabs, background tabs, network drops, and expired tokens.

## 19. Conclusion

Browsers cannot attach an `Authorization` header during the WebSocket handshake using the standard WebSocket API. With RSocket over WebSocket, applications can transmit Bearer tokens in authentication metadata during SETUP or per request. SETUP authentication fits connections bound to a single user; request authentication fits connections shared across multiple users.

Access tokens can expire while an RSocket session remains open. Therefore, refresh tokens over HTTPS, define clear handling for active streams, reconnect with fresh credentials, and resubscribe from confirmed cursors. Combine WSS, an Origin allowlist, secure cookies, XSS/CSRF protections, logout/revocation, and idempotency so browser credentials have a well-defined lifecycle without disrupting business data.

References:
- [MDN – WebSocket constructor](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/WebSocket)
- [MDN – Writing WebSocket servers and Origin validation](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API/Writing_WebSocket_servers)
- [RSocket JS 0.x Client Guide](https://rsocket.io/guides/rsocket-js/client/)
- [Spring Security – RSocket Authentication and JWT](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [RSocket JS GitHub repository and version notes](https://github.com/rsocket/rsocket-js)
- [RSocket JS issue – Bearer authentication metadata example](https://github.com/rsocket/rsocket-js/issues/88)
