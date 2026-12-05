# Passing Tokens via STOMP Headers

## 1. The Problem: Browsers Cannot Send Arbitrary HTTP Headers, Yet STOMP Has Native Headers

A realtime system uses frontend `https://app.example.com` and backend `wss://api.example.com/ws`. The HTTP API authenticates with access tokens (e.g., JWT) and Spring WebSocket Message Broker receives commands over STOMP. A developer tries passing the token like Fetch:

~~~javascript
// Invalid in the browser WebSocket API: constructor does not accept a headers object.
new WebSocket("wss://api.example.com/ws", {
  headers: {
    Authorization: "Bearer <access-token>"
  }
});
~~~

That syntax **does not belong to the standard browser WebSocket constructor**. The HTTP `GET Upgrade` has no `Authorization` header added by JavaScript via such an object. However, STOMP libraries can send **native headers inside the STOMP `CONNECT` frame** after the WebSocket transport opens:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
Authorization:Bearer <verified-access-token>

^@
~~~

This is a **messaging-layer authentication** design: the server must read the native header, verify a real token, attach `Authentication` to the STOMP session, and then protect `SEND`/`SUBSCRIBE`. It is **not an automatic feature** merely because the client sends an `Authorization` string.

Another type of token is also frequently passed in STOMP `CONNECT`: the **CSRF token**. It helps defend against unintended browser session cookie usage, and is **not** an access token to identify a principal. This lesson points out the differences, especially when the app enables `@EnableWebSocketSecurity` and CONNECT CSRF.

This lesson belongs to the **WebSocket and STOMP** chapter of **SPRING_SECURITY_HTTP_PROTECTION**. The course scope covers HTTP and browser defense layers — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions — with Spring Security Servlet and Reactive. Here we focus on **passing tokens via STOMP headers**, following the Servlet/STOMP flow and contrasting with WebFlux native WebSocket.

### Learning Objectives

After studying, you can:

1. Distinguish HTTP handshake headers from STOMP native headers on `CONNECT`/`SEND`/`SUBSCRIBE`.
2. State the differences among access tokens, session cookies, CSRF tokens, and STOMP `login`/`passcode`.
3. Use `@stomp/stompjs` or SockJS to pass tokens via `connectHeaders`.
4. Implement the right approach to verify tokens in `ChannelInterceptor#preSend` on the client inbound channel.
5. Understand `StompHeaderAccessor#setUser(...)`, principal propagation, and **interceptor ordering before Spring Security authorization**.
6. Choose a consistent architecture between authenticated HTTP handshakes and bearer-authenticated STOMP CONNECT.
7. Handle CONNECT CSRF properly when `@EnableWebSocketSecurity` is enabled; never assume JWT disables CSRF.
8. Authorize `SEND`/`SUBSCRIBE` deny-by-default and enforce object/tenant permissions in services.
9. Manage token expiration, refresh/reconnect, logs, SockJS HTTP fallbacks, and long-lived connections.
10. Test valid/invalid tokens, spoofed Origins, subscribe permissions, logout/revocation, and WebFlux without STOMP.

The `example.com` domains and tokens in this lesson are illustrative only. Code snippets must be placed in a Spring Boot/Spring Security project with matching dependency versions and covered by integration tests before production deployment.

## 2. Which Token Is Passed at Which Layer?

Four forms of data are often collectively called “tokens” yet serve different functions:

| Value | Typical Transmission Point | Purpose | Must Not Replace |
| --- | --- | --- | --- |
| **Session cookie** `SESSION`/`JSESSIONID` | Cookie on HTTP handshake; browser sends per cookie policy | Lets HTTP Security authenticate the session and create principal | Does not replace CSRF or object permissions |
| **Access token** (e.g., JWT bearer) | HTTP `Authorization: Bearer ...` on non-browser handshake **or** STOMP native `Authorization` in CONNECT | Lets backend verify identity, scopes/authorities | Does not implicitly replace CONNECT CSRF |
| **CSRF token** | STOMP native header, usually `X-CSRF-TOKEN` on CONNECT; may also be used on matching HTTP requests | Prevents unwanted use of browser-attached credentials | Does not authenticate user/roles or grant ACLs |
| **STOMP login/passcode** | STOMP native headers `login`, `passcode` | Part of STOMP/broker relay protocol when applicable | Not default Spring Security application authentication |

Two architectures may exist, yet **must not be mixed randomly**:

**Model A — HTTP inheritance:** the user logs in over HTTP, the session cookie is sent on the handshake, Spring Security authenticates the principal, and Spring Messaging inherits that principal. The client may still need to send a native CSRF token in STOMP CONNECT, yet **does not need a bearer token to re-authenticate** if the server chooses HTTP sessions only.

**Model B — bearer in STOMP CONNECT:** the browser lacks a suitable session or the app intentionally uses token-only. The HTTP handshake may be unauthenticated; the client sends a bearer token in CONNECT, a custom interceptor verifies it and attaches the principal before message authorization runs. This design must explicitly address **default CONNECT CSRF, Origin, pre-auth permissions, rate limits, token expiry, and reconnect**.

**Important:** transmitting a token is a protocol action, whereas authentication is a server-side check. A frame containing `Authorization: Bearer abc` is just client-declared data until accepted by a verifier.

## 3. Processing Order: GET Upgrade First, Then STOMP CONNECT

### 3.1. HTTP WebSocket Handshake

Browser runs:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

Over HTTP/1.1, common handshake:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
Cookie: SESSION=<cookie-if-present-and-allowed>
~~~

If the server accepts:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <handshake-value>
~~~

The `Origin` header is the origin of **the page running JavaScript**, not a user identity. With session-cookie authentication, HTTP `SecurityFilterChain` typically authenticates right at this step. With bearer-only CONNECT, there may not yet be an authenticated principal during the handshake.

### 3.2. STOMP CONNECT Inside a WebSocket Frame

After HTTP 101, the STOMP library sends:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
Authorization:Bearer <access-token>
X-CSRF-TOKEN:<csrf-token-if-required>

^@
~~~

`^@` denotes the NUL byte terminating the STOMP frame. The `Authorization` and `X-CSRF-TOKEN` lines are **STOMP native headers**, not HTTP headers. At the CONNECT step, a token verifier can validate the bearer token and a Spring Security Messaging component can validate the CSRF token per policy.

If accepted, the client may receive:

~~~text
CONNECTED
version:1.2

^@
~~~

If CONNECT is rejected, the client may receive `ERROR`/close; **not a new HTTP 401/403** after 101.

### 3.3. Overall Flow

~~~mermaid
sequenceDiagram
    participant UI as Browser STOMP client
    participant HTTP as Spring HTTP / Handshake
    participant AUTH as Token ChannelInterceptor
    participant SEC as Messaging Security
    participant APP as Handler / Broker
    UI->>HTTP: GET /ws + Upgrade + Origin (+ Cookie if any)
    HTTP->>HTTP: HTTP Security, Origin, TLS/proxy
    HTTP-->>UI: 101 WebSocket established
    UI->>AUTH: STOMP CONNECT + native Authorization
    AUTH->>AUTH: Verify token, create Authentication, setUser
    AUTH->>SEC: CONNECT with authenticated principal
    SEC->>SEC: CSRF CONNECT per policy + authorization
    alt invalid token or CONNECT rejected
        SEC-->>UI: ERROR / close
    else CONNECT valid
        SEC-->>UI: CONNECTED
        UI->>SEC: SEND /app/orders.lookup
        SEC->>SEC: MESSAGE + destination + authority
        SEC->>APP: Principal + orderId
        APP->>APP: Ownership/tenant permission
        UI->>SEC: SUBSCRIBE /user/queue/order-results
        SEC->>SEC: SUBSCRIBE authorization
        APP-->>UI: MESSAGE only to valid subscription/user
    end
~~~

The diagram is a logical flow. Actual order of CSRF and authorization interceptors depends on config/version; what is mandatory when authenticating at CONNECT is that **the principal must be established before steps depending on authentication evaluate permissions**.

### 3.4. What Must Not Be Inferred

- HTTP 101 **does not mean** STOMP CONNECT is authenticated.
- STOMP CONNECTED **does not mean** all SEND/SUBSCRIBE are allowed.
- A valid access token **does not mean** the user owns every order or belongs to every tenant.
- A token valid at CONNECT **does not mean** the connection stays authorized forever after the token expires or the user is revoked.
- A valid Origin **does not mean** the browser or client is an ADMIN user.

## 4. Why Not Use HTTP Authorization from JavaScript WebSocket?

### 4.1. Browser WebSocket API Has Intentional Limits

The standard browser API takes a URL and a list of subprotocols:

~~~javascript
const socket = new WebSocket(
  "wss://api.example.com/ws",
  ["v12.stomp"]
);
~~~

The second argument **is not HTTP request headers**. There is no arbitrary `headers` object, `credentials: "include"`, or `Authorization` like HTTP Fetch.

That differs from:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  headers: { Authorization: "Bearer <access-token>" }
});
~~~

The browser manages sending cookies on the handshake according to `Domain`, `Path`, `Secure`, `SameSite`, and privacy restrictions. When using STOMP token-auth in a browser, establish a transport first, then send the token **inside STOMP CONNECT**.

### 4.2. Non-Browser Clients May Differ

A Java, Node.js, or command-line WebSocket client may support custom HTTP handshake headers, including `Authorization`. If the server authenticates at the HTTP handshake, a non-browser client can send a bearer token directly at the HTTP layer; it does not always need a bearer in STOMP CONNECT.

**Do not conflate the two mechanisms:** tokens in HTTP Authorization are processed by HTTP security filters; tokens in STOMP CONNECT require a messaging interceptor/verifier or dedicated integration. They may share the same JWT issuer, yet differ in timing and principal propagation.

### 4.3. Do Not Substitute a Query String Token

Anti-example:

~~~javascript
// Not recommended to put a long-lived access token in the URL.
new WebSocket(
  "wss://api.example.com/ws?access_token=<bearer-token>"
);
~~~

URLs can appear in gateway/access logs, APM traces, diagnostics, and monitoring records. If a system genuinely needs a connection ticket in the URL, consider a **short-lived, one-time, audience/connection-bound ticket** with strict log redaction instead of a long-lived JWT access token.

Another workaround uses `Sec-WebSocket-Protocol` to smuggle tokens; that header is meant for subprotocol negotiation and has its own semantics and logging behavior. Do not treat it as a safe default without thorough design and verification. STOMP native CONNECT headers are the natural mechanism when the app actually uses STOMP.

## 5. STOMP Native Headers: Framing and Reading Data

STOMP provides commands `CONNECT`, `SEND`, `SUBSCRIBE`, `UNSUBSCRIBE`, and `DISCONNECT`. Each frame has a command, native headers, a blank line, and an optional body.

### 5.1. Authorization Belongs on CONNECT to Establish the Principal

~~~text
CONNECT
accept-version:1.2
host:api.example.com
Authorization:Bearer eyJ...<redacted>

^@
~~~

The server must verify the token upon receiving CONNECT before trusting the user/session. Do not merely attach a token to every `SEND` while leaving CONNECT anonymous; that can let other SUBSCRIBE/frames slip past defenses if policies have gaps.

For a system choosing CONNECT token-auth, the design should clearly specify:

- Exact header name, e.g., `Authorization`.
- Exact scheme, e.g., `Bearer ` followed by the token.
- Rejecting duplicate headers or malformed formats.
- The verifier returning a Spring Security `Authentication` with mapped authorities.
- Missing/invalid tokens rejected before business handlers.
- Frames after CONNECT using the verified principal, **never** taking usernames from new frames.

### 5.2. The CSRF Token on CONNECT Is a Different Token

~~~text
CONNECT
accept-version:1.2
Authorization:Bearer <access-token-if-this-architecture-uses-it>
X-CSRF-TOKEN:<csrf-token-when-required>

^@
~~~

`Authorization` authenticates user/token-based scopes. `X-CSRF-TOKEN` serves the STOMP CONNECT CSRF layer if Spring Security integration requires it. **Never stuff an access token into the CSRF field assuming it will be valid.** Likewise, never treat a CSRF token as proof the user holds `ROLE_ADMIN`.

With session-based HTTP authentication, CONNECT may only need the native CSRF header, since the principal was inherited from the HTTP handshake; a bearer header is design-dependent, not both mandatory by default.

### 5.3. `login` and `passcode` Are Not Automatically Spring Security Identity

Example:

~~~text
CONNECT
login:admin
passcode:123456

^@
~~~

This does not mean the application authenticated `admin`. Those fields may be used for the protocol/broker relay per configuration, while the Spring Security application principal still must come from HTTP authentication or a dedicated verifier. Never grant roles by directly reading STOMP `login` or `userId`.

### 5.4. Tokens in SEND/SUBSCRIBE: Do Not Trust Without Verifying

A client can add another native header to SEND:

~~~text
SEND
destination:/app/orders.lookup
Authorization:Bearer <some-token>
content-type:application/json

{"orderId":1001}
^@
~~~

Yet if the server authenticates tokens only at CONNECT, a header on SEND is not automatically verified or used to switch principals; it remains client-declared data. You can design per-message reauthentication, but it must be done **intentionally**, ensuring every frame type undergoes the right policy and never letting clients swap identities mid-stream.

## 6. Frontend with @stomp/stompjs: Sending Tokens via connectHeaders

Suppose the frontend has an access-token manager governing login/refresh with a `getValidAccessToken()` function. That function is an **illustrative application interface**, not a built-in `@stomp/stompjs` API.

### 6.1. Bearer-Token Connection at CONNECT

~~~javascript
import { Client } from "@stomp/stompjs";

// App implements fetching a valid token.
// Never log tokens or put tokens in URLs.
async function getValidAccessToken() {
  return await authSession.getAccessToken();
}

async function openStompConnection() {
  const token = await getValidAccessToken();

  const client = new Client({
    brokerURL: "wss://api.example.com/ws",
    connectHeaders: {
      Authorization: "Bearer " + token
    },

    // Depending on policy, refresh token for each new CONNECT.
    reconnectDelay: 3000,

    onConnect: () => {
      client.subscribe(
        "/user/queue/order-results",
        message => {
          const order = JSON.parse(message.body);
          console.log("Order result:", order);
        }
      );

      client.publish({
        destination: "/app/orders.lookup",
        body: JSON.stringify({ orderId: 1001 })
      });
    },

    onStompError: frame => {
      console.error("STOMP connection or message rejected",
        frame.headers.message);
    },

    onWebSocketClose: event => {
      console.warn("WebSocket closed", event.code);
    }
  });

  client.activate();
  return client;
}
~~~

This snippet illustrates how `connectHeaders` passes headers to STOMP CONNECT. It **does not** authenticate on the backend by itself and **does not** guarantee Spring Security's default CONNECT CSRF is satisfied. `authSession` must be implemented in the app with accurate TTL/revocation. Never print access tokens to console logs.

### 6.2. Tokens Should Not Be Frozen Across Reconnects

A common mistake is fetching the token once when creating `Client`, after which the client auto-reconnects for hours. The JWT may have expired while CONNECT keeps sending the stale string.

When your `@stomp/stompjs` version supports asynchronous `beforeConnect`, you can refresh headers:

~~~javascript
import { Client } from "@stomp/stompjs";

const client = new Client({
  brokerURL: "wss://api.example.com/ws",
  reconnectDelay: 3000
});

client.beforeConnect = async () => {
  const token = await authSession.getAccessToken();

  client.connectHeaders = {
    Authorization: "Bearer " + token
  };
};

client.onConnect = () => {
  client.subscribe("/user/queue/order-results", frame => {
    console.log(frame.body);
  });
};

client.activate();
~~~

Verify the `beforeConnect` API against your exact library version. In production, also handle `getAccessToken()` failures, token refresh races, retry/backoff, logout, and breaking infinite reconnect loops once credentials are revoked.

**If Spring Security Messaging requires CSRF at CONNECT**, `beforeConnect` must also fetch and attach a **valid CSRF token** per configuration. Having a bearer token alone does not guarantee CONNECTED.

### 6.3. Avoid Tight Retry Loops on Invalid Credentials

If a token is revoked, a client reconnecting every few seconds can create a connection/log storm:

~~~text
CONNECT with invalid token
  -> ERROR / close
  -> auto-reconnect
  -> CONNECT with same invalid token
  -> ERROR / close
  -> ...
~~~

Detect unrecoverable credential errors and stop the client or transition to login/refresh flows instead of repeatedly connecting with an invalid token. The backend should also rate-limit failed handshakes/CONNECTs.

## 7. Passing the CSRF Token via STOMP CONNECT as Well

In many Spring Security apps using session cookies, the primary token needed in STOMP CONNECT is the **CSRF token**, not a JWT bearer.

### 7.1. Controlled HTTP Endpoint Issuing the CSRF Token

An illustrative Spring MVC controller:

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {

    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> csrf(
        @RequestAttribute("_csrf") CsrfToken csrfToken
    ) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", csrfToken.getHeaderName(),
                "token", csrfToken.getToken()
            ));
    }
}
~~~

The application **implements this endpoint itself**; Spring does not expose `/api/csrf` automatically in every project. It must be protected by appropriate authentication/sessions, HTTP CORS for trusted frontends only when cross-origin, and never cached on CDNs/shared proxies.

In modern Spring Security, check `CsrfTokenRepository`, `CsrfTokenRequestHandler`, and how deferred/masked tokens behave. The token issued to the frontend and the token Spring Messaging verifies on CONNECT must match **the exact session/context**.

### 7.2. Client Carrying Native CSRF Header

~~~javascript
import { Client } from "@stomp/stompjs";

async function connectWithSessionCsrf() {
  const response = await fetch(
    "https://api.example.com/api/csrf",
    { credentials: "include" }
  );

  if (!response.ok) {
    throw new Error("Unauthenticated or failed to fetch CSRF token");
  }

  const { headerName, token } = await response.json();

  const client = new Client({
    brokerURL: "wss://api.example.com/ws",
    connectHeaders: {
      [headerName]: token
    },

    onConnect: () => {
      client.subscribe(
        "/user/queue/order-results",
        frame => console.log(frame.body)
      );
    }
  });

  client.activate();
  return client;
}
~~~

`connectHeaders` contains **STOMP native headers**, not browser HTTP headers. In the session model, Spring HTTP Security authenticates the principal from the cookie on the handshake; STOMP CONNECT uses the CSRF token to protect the messaging step.

### 7.3. If the Architecture Genuinely Uses Both Bearer and CSRF

A client can set:

~~~javascript
const headers = {
  Authorization: "Bearer " + accessToken,
  [csrfHeaderName]: csrfToken
};

client.connectHeaders = headers;
~~~

However, **design preconditions** must be clear: the access token is verified by the verifier to authenticate the user; the CSRF token belongs to the exact repository/session used by Spring Security Messaging; the HTTP handshake has a matching policy; and interceptor ordering allows both checks to succeed. Never mix tokens from two different users or sessions expecting the framework to “figure it out.”

### 7.4. CSRF Token Does Not Replace Role or Object Permission

A valid CONNECT with a valid CSRF token does not mean:

- `SUBSCRIBE /topic/admin` is allowed.
- `SEND /topic/private` is allowed.
- User Alice can view Bob's order 2002.
- The session keeps permissions after logout or role revocation.

Inbound message authorization and service-layer authorization are the subsequent steps.

## 8. SockJS + STOMP: Same Native Headers, Different Transport

If the server has:

~~~java
@Override
public void registerStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/ws")
        .setAllowedOrigins("https://app.example.com")
        .withSockJS();
}
~~~

then the frontend uses `sockjs-client` like this:

~~~javascript
import SockJS from "sockjs-client";
import { Client } from "@stomp/stompjs";

function newSockJsStompClient(token) {
  return new Client({
    webSocketFactory: () =>
      new SockJS("https://api.example.com/ws"),
    connectHeaders: {
      Authorization: "Bearer " + token
    }
  });
}
~~~

For SockJS, the URL uses `https://`/`http://`, whereas native WebSocket clients use `wss://`/`ws://`. Whether SockJS chooses WebSocket or an XHR fallback transport, `connectHeaders` **remain** native STOMP headers inside the message stream.

### 8.1. SockJS Does Not Let JavaScript Set HTTP Authorization Either

Some SockJS transports are built on browser XHR or legacy fallback mechanisms; never assume a `connectHeaders.Authorization` entry is attached to every `/ws/**` HTTP request. It resides in the STOMP CONNECT frame, while HTTP authentication, CORS, cookies, and transport CSRF are handled **separately**.

This is especially critical when the backend enforces `authenticated()` on `/ws/**` at the HTTP layer: without a session cookie and with the bearer token arriving only at CONNECT, the HTTP route can be rejected beforehand. Choose an HTTP handshake/transport strategy matching token-only if needed, and scope it strictly to controlled WebSocket/SockJS paths.

### 8.2. SockJS HTTP XHR POST Has Its Own CSRF

Some fallback transports issue requests like:

~~~text
GET  /ws/info
GET  /ws/<server-id>/<session-id>/xhr_streaming
POST /ws/<server-id>/<session-id>/xhr_send
~~~

HTTP `CsrfFilter` may reject POST `xhr_send` if it does not carry an HTTP CSRF token under the current configuration. That is **HTTP transport CSRF**, distinct from **CSRF on STOMP CONNECT**.

If the framework/transport needs an exception, exempt **only those exact transport HTTP paths** after verification; never disable CSRF for the entire REST API. Keep checking STOMP CONNECT and SEND/SUBSCRIBE.

### 8.3. SockJS CORS Headers Are Not Native WebSocket Origin Either

XHR fallbacks may involve `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and OPTIONS preflights. Native WebSocket does not use Fetch CORS preflight/ACAO in the same way. Spring SockJS can emit CORS headers for matching transports; overlapping reverse proxy or HTTP CORS filters can produce invalid responses.

If SockJS XHR reports CORS errors while native WebSocket runs, do not touch the native STOMP token verifier before checking the HTTP transport. Conversely, if the HTTP transport returns 200 yet CONNECT is rejected, inspect the STOMP frame/CSRF/token authentication.

## 9. Servlet/STOMP Server: Endpoint Registration and Origin Policy

A basic Spring WebSocket Message Broker configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class StompEndpointConfiguration implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry endpoints) {
        endpoints.addEndpoint("/ws")
            .setAllowedOrigins("https://app.example.com");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry broker) {
        broker.setApplicationDestinationPrefixes("/app");
        broker.setUserDestinationPrefix("/user");
        broker.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

`addEndpoint("/ws")` is the HTTP handshake entry point. `setAllowedOrigins(...)` guards page sources when browsers open WebSockets, not user roles. `/app` is for client commands routed to handlers; `/topic` and `/queue` are for broker broadcasting.

**Never use a wildcard Origin just because the app sends a bearer token.** Another origin could still attempt to connect; even if the verifier rejects bad tokens, restricting trusted browser origins reduces the attack surface and protects against CSWSH in cookie/session flows.

## 10. Choosing an HTTP SecurityFilterChain Consistent with the Token Type

### 10.1. If Inheriting an HTTP Session Principal

A model using session/form login:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SessionHandshakeSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/csrf").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

Spring HTTP Security authenticates the session on `GET /ws`, and Spring WebSocket inherits the principal. The STOMP client primarily needs the native CSRF header for CONNECT per Spring Messaging policy.

Conditions: the browser sends cookies and the backend has a matching session store/login mechanism; `/api/csrf` has proper HTTP CORS if frontend/API are cross-origin.

### 10.2. If the Bearer Token Arrives Only in STOMP CONNECT

This is a **different architecture**. If HTTP `/ws` still mandates `authenticated()` while clients lack cookies/HTTP bearer, the handshake will receive 401/redirect before STOMP CONNECT is transmitted. For a native-only `/ws` endpoint, the HTTP layer may permit a **controlled unauthenticated handshake** so the verifier can authenticate on CONNECT.

Sketch of a **narrow chain applying solely to the handshake endpoint**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerConnectHandshakeSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain wsHandshakeChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/ws")
            .authorizeHttpRequests(auth -> auth
                // Transport step only; DOES NOT grant message permissions.
                .anyRequest().permitAll())
            .build();
    }
}
~~~

**Critical architectural warnings:**

- This is only a **partial sketch**, not a complete production configuration. All other HTTP APIs need separate security chains; never let a default chain accidentally open access.
- The HTTP GET handshake may open anonymously, yet **no STOMP SEND/SUBSCRIBE or private data broadcast may be accepted until the CONNECT bearer token is verified**.
- Origin allowlist, TLS, handshake/connection caps, and rate limits must be in place before/at this point.
- If SockJS is enabled, `/ws/**` paths also carry HTTP transport requests with different cookies/CORS/CSRF; never open `permitAll("/ws/**")` or blanket-disable HTTP CSRF without analysis.
- Spring Security WebSocket Messaging configuration may **still require CSRF at CONNECT**. Allowing an anonymous handshake does not automatically decide where the CSRF token comes from. Evaluate and test the policy for your exact version/framework/threat model; never infer JWT disables CSRF automatically.
- If the app has multiple `SecurityFilterChain` beans, verify matcher ordering and entry points on real requests.

### 10.3. A Hidden Boundary: Token-Only May Lack an HTTP Session CSRF

In a token-only model without session cookies, an HTTP-session-backed `CsrfTokenRepository` might not yet hold a session-bound token for the client to fetch before CONNECT. When using `@EnableWebSocketSecurity`, CONNECT CSRF verification still must be resolved cleanly under a supported security configuration.

**Do not blindly paste a "JWT-only + @EnableWebSocketSecurity" snippet expecting CONNECT to work without CSRF.** Choose deliberately:

1. Design a compatible HTTP/session or token repository CSRF source if protecting CONNECT by default.
2. Or use a configuration/security integration supported by your Spring Security version when the threat model genuinely uses no ambient cookie credentials — backed by review and positive/negative tests.
3. In both cases preserve proper authentication, Origin validation, deny-by-default messaging, ownership ACLs, and revocation.

Never turn off all HTTP CSRF or disable all message authorization just to get past a CONNECT error.

## 11. Server-Side ChannelInterceptor Verifying the Native Bearer Token

This is what determines the security of bearer-at-STOMP-CONNECT architecture. Client-declared native headers are untrusted input; the interceptor must **genuinely verify**, then attach the principal properly before messaging authorization.

### 11.1. Verifier Contract

Create a dedicated service:

~~~java
import org.springframework.security.core.Authentication;

interface StompAccessTokenVerifier {

    // Return an authenticated Authentication only when token is truly valid.
    // Missing/invalid/expired/revoked token -> throw AuthenticationException.
    Authentication verifyBearerHeader(String authorizationHeader);
}
~~~

A JWT implementation must enforce or configure:

- Signature verification with proper key material and allowed algorithms; never trust token-proposed `alg` unchecked.
- Verification of `iss` (issuer), `aud` (audience) for the realtime resource, `exp`, `nbf`, and clock skew.
- Verification of the exact intended **access token** use/scopes; reject ID tokens or refresh tokens used as access tokens.
- Handling locked users, revoked tokens, permission changes, and tenant membership per risk level.
- Controlled mapping of JWT claims to Spring Security authorities; never accept self-declared role strings in STOMP frames.
- No token logging; return generic errors and minimal audit metadata.
- Reject blank tokens, tokens missing exact `Bearer ` format, oversized tokens, and duplicate native headers.

If using Spring Security OAuth2 Resource Server, `JwtDecoder` and `JwtAuthenticationConverter` are helpful building blocks, yet require **configuring proper JWT validators**; having a decoder alone does not prove audience/tenant/scopes were verified for the realtime target.

### 11.2. Interceptor Attaching Authentication at CONNECT

~~~java
import java.util.List;

import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;

final class BearerConnectInterceptor implements ChannelInterceptor {

    private final StompAccessTokenVerifier tokens;

    BearerConnectInterceptor(StompAccessTokenVerifier tokens) {
        this.tokens = tokens;
    }

    @Override
    public Message<?> preSend(Message<?> message, MessageChannel channel) {
        StompHeaderAccessor accessor =
            MessageHeaderAccessor.getAccessor(
                message, StompHeaderAccessor.class
            );

        if (accessor == null
                || !StompCommand.CONNECT.equals(accessor.getCommand())) {
            return message;
        }

        // STOMP native header; NOT HTTP Authorization.
        List<String> values =
            accessor.getNativeHeader("Authorization");

        if (values == null || values.size() != 1) {
            throw new BadCredentialsException(
                "Missing or ambiguous STOMP credentials"
            );
        }

        // Return Authentication only once verifier validates the token.
        Authentication verified =
            tokens.verifyBearerHeader(values.get(0));

        if (verified == null || !verified.isAuthenticated()) {
            throw new BadCredentialsException(
                "Invalid STOMP credentials"
            );
        }

        accessor.setUser(verified);
        return message;
    }
}
~~~

This snippet shows the **verification point**, not a full JWT verifier implementation. `getNativeHeader` enables detecting multiple values; taking only the first value while ignoring the rest can introduce ambiguity across processing layers.

`StompHeaderAccessor#setUser(authentication)` lets Spring Messaging bind the verified principal to the STOMP session so message authorization/handlers see the right user. It **does not re-run Spring HTTP SecurityFilterChain** on CONNECT, and does not resolve CONNECT CSRF by itself.

### 11.3. Registering the Interceptor Before Spring Security Messaging

Spring Servlet Messaging example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.messaging.simp.config.ChannelRegistration;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@Order(Ordered.HIGHEST_PRECEDENCE + 99)
class ConnectAuthenticationChannelConfiguration
        implements WebSocketMessageBrokerConfigurer {

    private final StompAccessTokenVerifier tokens;

    ConnectAuthenticationChannelConfiguration(
        StompAccessTokenVerifier tokens
    ) {
        this.tokens = tokens;
    }

    @Override
    public void configureClientInboundChannel(
        ChannelRegistration registration
    ) {
        registration.interceptors(
            new BearerConnectInterceptor(tokens)
        );
    }
}
~~~

The order value above is a **common guiding pattern** for registering a custom CONNECT authentication interceptor ahead of Spring Security messaging interceptors. Verify actual ordering against your Spring/Security version and existing configurers. Do not install extra interceptors that alter the principal after authorization.

If the interceptor runs **after** message authorization, Spring may evaluate `CONNECT` or `SEND` while the principal is still anonymous, causing CONNECT failures or inconsistent behavior. Tests must prove proper ordering with **one valid CONNECT token and one invalid CONNECT token** before moving to production.

### 11.4. How CONNECT Authentication Affects Subsequent Frames

Once CONNECT is verified and the principal is attached:

~~~text
CONNECT Authorization:Bearer valid
     -> Authentication alice (ROLE_USER)
     -> CONNECTED

SEND /app/orders.lookup
     -> Message security sees principal alice
     -> Controller receives Principal alice
     -> Business service verifies Alice owns orderId

SUBSCRIBE /topic/admin
     -> Message security rejects if alice lacks ROLE_ADMIN
~~~

A user cannot change principals by sending `username:bob` in SEND. Token expiration after CONNECT also requires a revalidate/reconnect/close design; never expect an interceptor catching only CONNECT to handle token expiry hours later automatically.

## 12. Spring Security Message Authorization Must Protect CONNECT/SEND/SUBSCRIBE

An application can enable Spring Security WebSocket Messaging and declare:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageType;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.config.annotation.web.socket.EnableWebSocketSecurity;
import org.springframework.security.messaging.access.intercept.MessageMatcherDelegatingAuthorizationManager;

@Configuration
@EnableWebSocketSecurity
class StompInboundAuthorization {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            .nullDestMatcher().authenticated()

            .simpSubscribeDestMatchers("/app/**")
                .denyAll()

            .simpSubscribeDestMatchers(
                "/user/queue/order-results",
                "/topic/public"
            ).authenticated()

            .simpDestMatchers("/app/orders.lookup")
                .hasRole("USER")

            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()

            .anyMessage().denyAll()
            .build();
    }
}
~~~

### 12.1. Why Are These Rules Needed for Token-Auth?

The token verifier only knows whether the token is valid and which authorities to attach. It **does not know** which STOMP destinations are permitted. Message authorization:

- Requires a principal when handling destinationless control frames in this example.
- Allows clients to SUBSCRIBE only to approved destinations.
- Allows SEND only to application destinations with matching roles.
- Blocks clients from sending directly to broker `/topic/**`, preventing message spoofing.
- Denies remaining MESSAGE/SUBSCRIBE frames and defaults to deny.

Matchers are evaluated in order; never place `simpDestMatchers("/topic/**").authenticated()` before the MESSAGE deny rule, as it can grant direct send access to the broker.

### 12.2. CONNECT CSRF Remains an Independent Check

In Spring Security Messaging with `@EnableWebSocketSecurity`, CONNECT CSRF is a separate layer. `nullDestMatcher().authenticated()` proves the principal is authenticated, **not** replacing `CsrfChannelInterceptor` or appropriate CSRF token verification.

A cookie-less bearer-only design may have a different CSRF threat model, yet that **does not mean** `@EnableWebSocketSecurity` automatically detects and drops CSRF. Inspect your Spring Security version's configuration, token repository/handler behavior, and real CONNECT tests; any policy change must be intentionally reviewed.

### 12.3. Roles Are Not Object Permissions

`hasRole("USER")` only allows the user to send commands to `/app/orders.lookup`. It does not decide which specific orders the user may read. The service must also check principal, orderId, tenant, scopes/membership, and current permission status.

### 12.4. Inbound Protection Does Not Automatically Protect Outbound Routing

Spring Security Messaging focuses on inspecting the **client inbound channel**. If the server mistakenly broadcasts Bob's content to `/topic/public` or targets the wrong user destination, inbound authorization does not fix the bug automatically.

For private data, guard `SUBSCRIBE`, check permissions prior to publishing, and route to the exact authorized user/session/tenant.

## 13. Controller and Business Permissions After Token Verification

Example `@MessageMapping` receiving the principal from the messaging context:

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderSummary(long orderId, String state) {}

interface OrderService {
    // Real implementation must reject when user/tenant mismatches.
    OrderSummary findVisibleOrder(String username, long orderId);
}

@Controller
class OrderRealtimeController {

    private final OrderService orders;
    private final SimpMessagingTemplate messaging;

    OrderRealtimeController(
        OrderService orders,
        SimpMessagingTemplate messaging
    ) {
        this.orders = orders;
        this.messaging = messaging;
    }

    @MessageMapping("/orders.lookup")
    void lookup(@Payload OrderLookup input, Principal principal) {
        String username = principal.getName();

        OrderSummary result = orders.findVisibleOrder(
            username, input.orderId()
        );

        messaging.convertAndSendToUser(
            username,
            "/queue/order-results",
            result
        );
    }
}
~~~

If Alice is authenticated with a bearer token yet sends Bob's `{"orderId":2002}`, `findVisibleOrder` must deny it. Never take `userId` from the payload in place of the principal. The server must check permissions against the real data, not merely URI/destination.

### 13.1. User Destinations Are Not Public Data

Client Alice subscribes:

~~~text
SUBSCRIBE
id:sub-1
destination:/user/queue/order-results

^@
~~~

`/user` supports user-based destinations in Spring Messaging. However, one user may hold multiple WebSocket sessions; the server must decide whether to broadcast to **all of the user's sessions** or a single session, and test multi-node routing.

If using an external broker relay, also protect the connection to the broker, broker ACLs, tenant routing, and logging. Relay `login`/`passcode` headers do not replace application authentication.

### 13.2. Never Grant Permissions by Origin

Both Alice and Bob may connect from `https://app.example.com`. A non-browser client can even spoof `Origin: https://app.example.com`. Therefore never use Origin to identify users or grant role ADMIN. Token verifiers and business ACLs govern those permissions.

## 14. Token Expiry, Refresh, Logout, and Revocation in Long-Lived WebSockets

This is a critical limitation of **authenticating only at CONNECT**.

### 14.1. JWT Expires After CONNECT

Suppose Alice's JWT expires at 10:00 while the STOMP session was established at 09:50. If the server verifies the JWT only at CONNECT and retains the principal on the socket, token expiration **does not automatically close the WebSocket or cancel subscriptions**.

Options:

- Bound connection lifetime by token/session TTL.
- Close the connection upon token expiration and require a fresh CONNECT with a valid token.
- Revalidate authorities/permissions on sensitive SEND/SUBSCRIBE actions.
- When broadcasting private data, check current membership/ACLs or revoke subscriptions whose permissions expired.
- Use revocation events to close sessions tied to revoked users/tokens.
- Track token ID/expiry in safely managed session state, avoiding raw tokens in logs.

### 14.2. Refresh Should Not Arbitrarily Send New Tokens Inside SEND

Some teams try sending:

~~~text
SEND
destination:/app/auth.refresh
Authorization:Bearer <new-access-token>

^@
~~~

expecting Spring Messaging to automatically swap the principal. **False** unless the app implements a thoroughly verified reauthentication protocol. A simpler recommendation: refresh tokens via the appropriate HTTP auth flow, then **reconnect STOMP** with the new bearer token and close the old connection. If in-place reauth is required, verify atomicity, session safety, replay protection, and message ordering completely.

### 14.3. Logout

An appropriate logout flow:

1. Frontend cancels subscriptions / deactivates the STOMP client.
2. Application revokes session/access/refresh tokens per the active strategy.
3. Backend revokes or closes old WebSocket connections if needed to ensure no further data delivery.
4. Frontend clears identity state and disables auto-reconnect with revoked tokens.
5. Services verify current permissions on sensitive operations/publishes.

Merely calling HTTP logout **does not automatically** make a WebSocket holding an old principal vanish across every topology. Spring Session provides WebSocket session management integration in suitable setups; test it rather than assuming.

### 14.4. Multiple Tabs and Multiple Server Nodes

A user can open multiple WebSocket sessions with different tokens. A load balancer may route SockJS HTTP fallback requests across backend nodes. Ensure:

- Consistent session store/affinity.
- Consistent token verifier keys/issuer/audience across nodes.
- Propagation of revocation/role changes.
- `SimpUserRegistry` and user destinations route properly with your broker/cluster.
- Never leak data when a user switches tenants across tabs.

## 15. Token Security in Logs and Infrastructure

### 15.1. TLS and Logging Restrictions

Use `wss://` and `https://` in production with valid certificates, proper proxy routing, and HSTS where applicable. Never enable raw STOMP frame logging at a level that dumps entire `CONNECT` frames in production, because frames can hold bearer/CSRF tokens.

Redact:

- `Authorization` native STOMP headers.
- `X-CSRF-TOKEN` and custom security headers.
- HTTP `Cookie`/`Set-Cookie`.
- Query strings holding tokens/connection tickets.
- Private order/chat/message payloads.
- Unnecessary token introspection results/JWT claims.

Logs may record message type, correlation ID, appropriate internal user ID, destination, and sanitized rejection reasons; never log raw tokens.

### 15.2. Resource Limits and Abuse

Native WebSocket can be opened cross-origin if the server allows it. With unauthenticated token-only handshakes, attackers could open many connections before CONNECT. Enforce:

- Handshake/connection rate limiting by IP/network/user once authenticated.
- Timeouts for connections that fail to send a valid CONNECT.
- Caps on concurrent connections/threads/session resources.
- Caps on frame payload size and STOMP header size.
- Caps on SUBSCRIBE count and SEND/CONNECT/reconnect rates.
- Backpressure/send buffers/heartbeats/idle disconnects.
- Rejection of unknown destinations and malformed native headers.

These controls **do not replace token verification**, yet protect availability.

### 15.3. CSP and CORS Have Distinct Responsibilities

- Frontend CSP `connect-src` restricts which HTTP/WebSocket targets the page can call. It is **not** server-side authorization.
- HTTP CORS on CSRF/access-token endpoints determines whether cross-origin JavaScript can read the response.
- Native WebSocket handshakes **do not use Fetch CORS preflight/ACAO**; they use the WebSocket endpoint's Origin validation.
- SockJS XHR fallbacks may be governed by HTTP CORS/CSRF.
- HTTP firewall handles malformed HTTP handshakes; it is not a JWT/STOMP token verifier.

## 16. Reactive/WebFlux Native WebSocket: No Built-In STOMP CONNECT

Native Spring WebFlux provides `WebSocketHandler`/`WebSocketSession` for text/binary frames. It **is not by default a Servlet STOMP Message Broker**. If a WebFlux app uses only native WebSocket, you cannot attach `@EnableWebSocketSecurity` expecting it to read `Authorization` from a nonexistent CONNECT frame.

### 16.1. HTTP Handshake Security with ServerHttpSecurity

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveWebSocketHttpSecurity {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

This configuration assumes authentication already exists on the HTTP handshake (e.g., session cookie or non-browser bearer). The browser WebSocket constructor does not add an HTTP Authorization header automatically; if tokens arrive only in the first message, `authenticated()` on the route will block the handshake beforehand. Choose a consistent model just as in Servlet.

### 16.2. Origin Guard and Message Security Are Separate Layers

In WebFlux, implement an Origin guard at the handshake/`WebFilter`/adapter appropriately. A native handler should retrieve the principal from the handshake when HTTP authentication is used:

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeMessageService {
    Mono<Void> validateAuthorizeAndHandle(
        Principal principal, String payload
    );
}

class SecureNativeWebSocketHandler {

    static WebSocketHandler create(RealtimeMessageService service) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(frame ->
                        service.validateAuthorizeAndHandle(
                            principal, frame.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

This code is an illustrative skeleton lacking `HandlerMapping`/adapters, outbound sending, backpressure, and parsing. When an app needs **first-message token authentication** instead of an HTTP principal, build a dedicated protocol: let other messages proceed only after verification succeeds. Never treat a self-declared `userId` JSON field as the principal.

### 16.3. Distinguishing Three Options in Reactive

| Case | Authentication Mechanism |
| --- | --- |
| WebFlux native + session login | Principal from HTTP handshake; verify cookie/session with Reactive Security |
| WebFlux native + token in first message | Build message token verification + gating/CSRF strategy + Origin guard |
| STOMP over an external Reactive solution | Follow that specific library/broker; never copy Servlet `WebSocketMessageBrokerConfigurer` verbatim |

`CorsWebFilter` and HTTP security do not automatically check permissions on individual text/binary frames after the socket opens.

## 17. Test Matrix for Tokens in STOMP Headers

### 17.1. Handshake/Origin

| Code | Condition | Expectation |
| --- | --- | --- |
| H1 | App Origin, valid session under HTTP-inheritance model | Handshake accepted |
| H2 | Evil Origin, same valid session | Rejected by Origin policy |
| H3 | HTTP-inheritance model, no session | Rejected by HTTP authentication |
| H4 | Token-only model, app Origin, HTTP handshake unauthenticated | Transport may open if policy permits; no message access granted |
| H5 | Non-browser spoofing app Origin, no valid bearer | Cannot pass CONNECT authentication |
| H6 | CSP blocks `wss://api.example.com` | Browser may not send handshake; do not mistake for JWT bug |
| H7 | Gateway does not support Upgrade | Transport fails to open; never reaches CONNECT |

### 17.2. Token Verifier on CONNECT

| Code | Native Authorization Header | Expectation |
| --- | --- | --- |
| T1 | `Bearer <valid-access-token>` right issuer/audience/scope | Authenticates principal, then CONNECT depends on CSRF/policy |
| T2 | Missing header | Rejected by token-auth interceptor |
| T3 | Empty `Bearer ` or malformed format | Rejected |
| T4 | Invalid signature | Rejected |
| T5 | Expired `exp` or premature `nbf` | Rejected |
| T6 | Untrusted `iss` | Rejected |
| T7 | Wrong `aud` for realtime service | Rejected |
| T8 | JWT ID token/refresh token used as access token | Rejected per token-use policy |
| T9 | Valid token yet insufficient scope | CONNECT or SEND/SUBSCRIBE rejected per rule |
| T10 | Two native `Authorization` headers | Rejected due to ambiguous format |
| T11 | Client sends `login:admin` yet bearer belongs to Alice | Principal does not change to admin |
| T12 | Bob's session/user token inside Alice's connection when binding policy applies | Rejected per binding policy; never trust client-provided ID |
| T13 | Revoked token | Rejected per revocation policy |
| T14 | HTTP 101 succeeded yet bad CONNECT token | Never receives CONNECTED; no business messages processed |
| T15 | Valid bearer, missing CSRF when Spring Messaging requires it | CONNECT rejected by CSRF layer |

### 17.3. After CONNECT

| Code | Scenario | Expectation |
| --- | --- | --- |
| M1 | Alice's `SEND /app/orders.lookup` with role USER | Checked by object ACL |
| M2 | Client direct `SEND /topic/public` | Deny |
| M3 | Client `SUBSCRIBE /topic/admin` without role ADMIN | Deny |
| M4 | Alice sends Bob's `{"orderId":2002}` | Service rejects, no Bob data broadcast |
| M5 | Alice self-declares `username:bob` in SEND | Principal remains Alice |
| M6 | Alice's token expires after CONNECT | Revocation/revalidation/reconnect policy takes effect |
| M7 | Logout/tenant change while socket stays open | Stops receiving unauthorized data |
| M8 | Client spams CONNECT with invalid tokens | Rate limits and resource controls take effect |

**Critical assertion:** a negative test must prove **no data leak, no side effects**, rather than relying solely on an `ERROR` frame.

## 18. Integration Tests with Spring WebSocketStompClient

A proper test suite should run a real HTTP/WebSocket server and use `WebSocketStompClient` with `StandardWebSocketClient` for the Servlet/STOMP stack.

### 18.1. Distinguishing the Tools

| Tool | Good at Testing | Does Not Replace |
| --- | --- | --- |
| `MockMvc` | HTTP authentication, CORS, CSRF endpoint, HTTP matchers | End-to-end WebSocket Upgrade + STOMP CONNECT/SEND/SUBSCRIBE |
| `WebSocketStompClient` | Real HTTP handshake, native STOMP CONNECT headers, CONNECTED/ERROR, SEND/SUBSCRIBE | Browser-specific CSP/SOP/cookie behavior |
| Browser DevTools | Origin, Cookie, handshake status, frames, CSP errors | Server-side authorization assertions |
| Non-browser WebSocket client | Custom Origin/HTTP headers, malformed STOMP frames | Browser SOP |
| Token verifier unit tests | JWT signature/issuer/audience/expiry/scopes | Interceptor wiring/ordering |
| Service ACL tests | BOLA/IDOR/tenant ownership | Transport and CONNECT flow |

### 18.2. Preparing the Test Connection

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

// Skeleton for an integration test with a real test server:
WebSocketStompClient client = new WebSocketStompClient(
    new StandardWebSocketClient()
);

WebSocketHttpHeaders httpHeaders = new WebSocketHttpHeaders();
httpHeaders.setOrigin("https://app.example.com");

// Cookie only needed in the HTTP session model.
httpHeaders.add(HttpHeaders.COOKIE, "SESSION=" + testSessionCookie);

StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add("Authorization", "Bearer " + testAccessToken);

// If Spring Security Messaging requires CONNECT CSRF:
connectHeaders.add(testCsrfHeaderName, testCsrfToken);

// client.connectAsync(uri, httpHeaders, connectHeaders, sessionHandler);
// Await CONNECTED / ERROR / closed and assert within timeout.
~~~

`testSessionCookie`/`testAccessToken`/`testCsrfToken` must be issued properly by test setup; **never** hardcoded copied values. In a bearer-only token model, the HTTP handshake may have no cookie; in a session model, STOMP `Authorization` may not be needed. The skeleton is not standalone runnable code, and method overloads/handler details depend on Spring version.

### 18.3. Testing ChannelInterceptor Ordering

Crucial test:

~~~text
Given:
  - Spring WebSocket /ws endpoint active.
  - BearerConnectInterceptor registered on inbound channel.
  - @EnableWebSocketSecurity + message AuthorizationManager enabled.
  - Token verifier returns Alice ROLE_USER for valid tokens.
  - CONNECT CSRF setup matches real policy.

Positive:
  1) Handshake with valid Origin.
  2) STOMP CONNECT has valid native bearer.
  3) Verify CONNECTED and server receives principal Alice.
  4) SEND /app/orders.lookup for Alice's order.
  5) Verify handler sees Alice and returns right data.

Negative:
  A) CONNECT without bearer -> rejected.
  B) CONNECT with wrong bearer -> rejected, no Authentication.
  C) CONNECT with duplicate bearer header -> rejected.
  D) CONNECT with right bearer yet missing CSRF when enabled -> rejected.
  E) Valid CONNECT, SEND /topic/public -> rejected.
  F) Valid CONNECT, Alice requests Bob's order -> returns no data.
  G) Expired, revoked, wrong audience/issuer token -> rejected.

Acceptance:
  - Auth interceptor runs before authorization.
  - No SEND/SUBSCRIBE executes before a verified CONNECT.
  - No data leaks/side effects on denial.
~~~

**Do not assert only HTTP 101.** HTTP 101 can succeed before CONNECT is rejected. Tests must also avoid race conditions when verifying allowed vs. denied messages.

### 18.4. Testing Two Browser Origins

From two team-owned frontend test origins, use a STOMP client and observe:

1. HTTP `GET /ws` carries the exact `Origin` and cookies if any.
2. Whether CSP `connect-src` or TLS errors occur before requests reach the server.
3. Whether the HTTP handshake succeeds or is rejected by Origin/HTTP auth.
4. Whether the STOMP CONNECT frame carries native `Authorization` and native CSRF header if required.
5. `CONNECTED` when tokens are right; `ERROR`/close when wrong.
6. Post-CONNECT, SEND/SUBSCRIBE follow policy and data routes to the right user.
7. Browsers on unfamiliar origins cannot bypass the Origin allowlist even if a token was accidentally leaked/passed by a client.

Never use production accounts/data or share raw tokens in DevTools screenshots.

## 19. Common Pitfalls and How to Fix Them

| Symptom | Where to Investigate | Remediation |
| --- | --- | --- |
| HTTP handshake 401/302, token only in STOMP CONNECT | HTTP Security requires auth before CONNECT | Choose a consistent handshake architecture; do not open unrelated APIs |
| Browser does not attach HTTP Authorization | WebSocket constructor does not support arbitrary headers | Use STOMP native `connectHeaders` with server-side verifier |
| HTTP 101 yet not CONNECTED | Bearer verifier/CSRF CONNECT/message policy | Read STOMP frame and reason, not just HTTP |
| Client has native Authorization yet Principal is null | ChannelInterceptor unregistered/wrong order | Check `configureClientInboundChannel` and `setUser` |
| Client with wrong token still gets CONNECTED | Verifier fails to reject or missing policy | Check signature/issuer/audience/exp and negative tests |
| Valid token yet missing role | Wrong claims-to-authorities mapping | Check scope/role conversion; never use self-declared roles |
| JWT with wrong `aud` still passes | Insufficient decoder validators | Add audience validation for the realtime API |
| CONNECT has duplicate headers and app picks first | Ambiguous format | Reject duplicate and oversized native headers |
| Valid bearer CONNECT yet CSRF fails | `@EnableWebSocketSecurity` CONNECT CSRF still active | Fetch/send right token or design reviewed CSRF strategy |
| Masked/deferred CSRF token mismatch | HTTP repository/handler differs from Messaging context | Test matching session/token format |
| Reconnect sends old JWT and loops on error | Token captured at constructor without refresh | Use `beforeConnect` and stop when credentials are revoked |
| SockJS XHR POST 403 while native WS works | Transport HTTP CSRF or gateway | Inspect SockJS URLs/CORS and very narrow exception |
| Fetch `/api/csrf` fails CORS | HTTP CORS differs from WebSocket Origin policy | Right ACAO/ACAC for frontend; avoid wildcards |
| Browser CSP `connect-src` blocks WSS | Frontend CSP | Add only trusted endpoints to connect-src |
| Connections from unfamiliar websites accepted | Missing/overly broad WebSocket Origin allowlist | Tighten `setAllowedOrigins` and add negative tests |
| Non-browser spoofing app Origin receives admin data | Origin used instead of auth/ACL | Server-side token verifier and object permissions |
| Client SENDs `/topic/admin` and broker broadcasts | Overly broad destination-only message matcher | Deny inbound MESSAGE to broker |
| Alice receives Bob's order despite valid JWT | Missing business object ACL | Check ownership/tenant before sending |
| WebSocket keeps working after logout | Token auth only at CONNECT, lacking revocation | Close/revalidate sessions and subscriptions |
| External broker logs contain tokens | Logging CONNECT/STOMP frames | Redact native headers, enable TLS and broker ACLs |
| Native WebFlux ignores CONNECT token | No STOMP protocol/broker | Design native first-message auth or proper HTTP auth |

### 19.1. Diagnosis by Four Milestones

~~~mermaid
flowchart TD
    A["Realtime client failed"] --> B{"Was HTTP handshake accepted?"}
    B -- "No" --> C["TLS/CSP/Origin/Cookie/HTTP Security"]
    B -- "Yes" --> D{"STOMP CONNECTED?"}
    D -- "No" --> E["Native Authorization, verifier, interceptor order, CSRF CONNECT"]
    D -- "Yes" --> F{"Are SEND/SUBSCRIBE allowed?"}
    F -- "No" --> G["Message type, destination, role, matcher order"]
    F -- "Yes yet wrong data" --> H["Principal, object/tenant ACL, outbound routing, revocation"]
~~~

Never fix a CONNECT error by turning off all HTTP CSRF or `@EnableWebSocketSecurity`. Never fix a missing-cookie handshake error by opening `setAllowedOrigins("*")`.

## 20. Production Deployment Checklist

- [ ] Clearly chose model: **HTTP session inheritance** or **bearer authentication at STOMP CONNECT**.
- [ ] Browser WebSocket cannot add arbitrary HTTP headers; STOMP `connectHeaders` are native protocol headers.
- [ ] Never arbitrarily place long-lived JWTs/session IDs in WebSocket URLs or `Sec-WebSocket-Protocol`.
- [ ] WebSocket endpoint checks exact Origin, never using wildcards with private data.
- [ ] HTTP handshake security has matchers/paths/entry points matching the architecture.
- [ ] Bearer CONNECT verifier rejects missing/expired/invalid/revoked tokens, wrong issuer/audience/token type.
- [ ] STOMP CONNECT `Authorization` header has exact format and rejects duplicates.
- [ ] JWT authorities/roles/scopes are mapped from verified claims, never from `login`/payload.
- [ ] `ChannelInterceptor` runs before Spring Security messaging authorization and calls `setUser` only after verification.
- [ ] `@EnableWebSocketSecurity`/`AuthorizationManager<Message<?>>` are applied properly to the Spring Servlet/STOMP stack.
- [ ] CONNECT CSRF is explicitly resolved per version/security config, including token-only models.
- [ ] If session-based, CSRF tokens are issued via an HTTP endpoint with authentication, CORS, and safe cache policy.
- [ ] SEND/SUBSCRIBE are deny by default; clients blocked from publishing directly to `/topic/**`.
- [ ] Services check object/tenant ACLs against the server principal before broadcasting data.
- [ ] Session/token expiry, logout, and role revocation have close/reconnect/revalidate strategies.
- [ ] Clients refresh tokens on reconnect and never loop infinitely on rejected credentials.
- [ ] SockJS fallbacks are tested separately for CORS, HTTP CSRF, cookies, and paths.
- [ ] CSP `connect-src`, TLS/WSS, HSTS, and HTTP firewall are not relaxed to hide token errors.
- [ ] Caps set on connections, CONNECT rate, subscriptions, frame size, heartbeat, and send buffering.
- [ ] External broker relays have their own TLS/credentials/ACLs and logging redaction.
- [ ] Native WebFlux has matching HTTP/first-message auth and per-message authorization, never assuming STOMP exists.
- [ ] Integration tests cover bad/duplicate/expired tokens and confirm no data broadcasts upon rejection.
- [ ] Logs exclude raw bearer/CSRF/session tokens or unnecessary private payloads.

## 21. Applied Questions and Explanations

**Scenario 1 — Browser Cannot Send HTTP Authorization.** An SPA tries passing a `headers` object to `new WebSocket` and fails. How to fix when the backend uses STOMP?

**Explanation:** Browser WebSocket constructor does not accept arbitrary HTTP headers. Use the STOMP client's `connectHeaders` to send the bearer in native CONNECT, paired with a proper server-side verifier interceptor.

**Scenario 2 — Is Native Authorization Enough?** Client sends `Authorization:Bearer ...` in CONNECT; does Spring automatically authenticate the user?

**Explanation:** Not by default. A native header is just client data; you need a verifier validating the token and calling `StompHeaderAccessor#setUser(Authentication)` in proper order.

**Scenario 3 — Mismatched HTTP Auth.** Handshake `/ws` requires authenticated while the client sends the bearer only in CONNECT, causing 401. Why?

**Explanation:** The HTTP request runs before CONNECT. Choose a consistent architecture: HTTP session/token-auth at the handshake, or a narrow transport handshake plus CONNECT verification prior to all messages.

**Scenario 4 — Does JWT Replace CSRF?** `@EnableWebSocketSecurity` is on, CONNECT has a valid bearer yet no CSRF. Is CONNECT guaranteed to succeed?

**Explanation:** No. Spring Messaging's default CONNECT CSRF may still require a separate token; configure/test according to your version and threat model.

**Scenario 5 — Client Sends Token on SEND.** A client connects anonymously then adds Authorization to SEND hoping for admin rights. Is this safe?

**Explanation:** No, unless the backend has a designed per-message reauthentication and gating scheme. Normally authenticate CONNECT and block all SEND/SUBSCRIBE beforehand.

**Scenario 6 — login:admin.** A STOMP client sends `login:admin` and `passcode:123`. Does it become a Spring ADMIN principal?

**Explanation:** Not by default. Those native headers do not replace HTTP authentication or an application-side token verifier.

**Scenario 7 — Interceptor Ordering.** The token verifier runs after Spring Security authorization. What can go wrong?

**Explanation:** Authorization inspects messages before the principal is attached, causing false rejections or inconsistent states. The authentication interceptor must run first, confirmed by integration tests.

**Scenario 8 — Duplicate Authorization.** A CONNECT frame carries two native `Authorization` headers. The server reads the first and ignores the second. What is the risk?

**Explanation:** Inconsistent handling across layers can create ambiguity or bypasses. Reject duplicate headers, cap size, and validate format.

**Scenario 9 — JWT Wrong Audience.** A token has a valid signature and is unexpired, yet `aud` targets another service. Should it become CONNECTED?

**Explanation:** No. The token verifier must check the audience intended for the realtime API, along with issuer, expiry, token type, and scopes.

**Scenario 10 — Reconnecting with Old Token.** A client fetches a JWT once and auto-reconnects an hour later. Why does CONNECT fail repeatedly?

**Explanation:** The token may have expired/been revoked. Refresh the token before each CONNECT; halt infinite reconnects when re-authentication fails.

**Scenario 11 — SockJS Using XHR.** Native WebSocket works yet SockJS `xhr_send` gets HTTP 403. Is the bearer STOMP header wrong?

**Explanation:** Likely HTTP CSRF/CORS on the fallback transport before STOMP CONNECT is processed. Separate HTTP transport checks from the messaging layer.

**Scenario 12 — Token Leaked in Logs.** Ops turns on debug logging for full CONNECT frames to troubleshoot. What is the issue?

**Explanation:** Bearer/CSRF tokens can leak. Redact native headers and log only non-sensitive metadata/errors.

**Scenario 13 — XSS in Frontend.** The server allows only the app Origin. If the frontend suffers XSS, does the Origin policy stop malicious scripts from grabbing the token to send CONNECT?

**Explanation:** No; malicious scripts execute directly inside the trusted Origin. XSS defenses, CSP, safe token handling, server-side authorization, and revocation are required.

**Scenario 14 — CONNECTED Yet Data Leaks.** Alice authenticates with a valid bearer, then reads Bob's order. Where is the bug?

**Explanation:** Missing object/tenant authorization and/or subscription/outbound isolation. Token verification does not grant permission to read every object.

**Scenario 15 — Expired Token on Old Connection.** A JWT expires after Alice CONNECTED, yet the socket still receives messages. Does Spring close it immediately by default?

**Explanation:** Do not assume so. You need close/reconnect/revalidate/revocation policies for long-lived sockets.

**Scenario 16 — Native WebFlux.** A WebFlux handler reads only JSON frames without STOMP. Can `@EnableWebSocketSecurity` be copied to make it read CONNECT Authorization?

**Explanation:** No. Native WebFlux has no built-in STOMP CONNECT. You need HTTP auth or custom first-message token verification and per-message authorization.

**Scenario 17 — Client Self-Declares Role.** Alice's CONNECT bearer is valid, yet SEND body has `{"role":"ADMIN"}`. Can that ADMIN role be trusted?

**Explanation:** No. Authorities must map from verified tokens or server-side account/ACLs; client payloads must never escalate privileges.

**Scenario 18 — Spoofed Origin from Non-Browser.** An HTTP WebSocket client sends `Origin: https://app.example.com` and then CONNECTs with a bad token. Will it be processed?

**Explanation:** No. Origin defends against untrusted browser pages; non-browser clients can spoof headers. CONNECT authentication/ACLs must reject independently.

---

**Remember:** **STOMP native headers live inside the STOMP `CONNECT` frame after the WebSocket handshake, not in HTTP request headers.** Browsers cannot attach HTTP `Authorization` via `new WebSocket`, yet STOMP clients can send `Authorization: Bearer ...` via `connectHeaders`. To truly authenticate, the server must **verify the token, build an `Authentication`, and call `StompHeaderAccessor#setUser(...)` before Spring Security message authorization**. The CSRF token on CONNECT is a distinct mechanism from the access token and must not be silently skipped when using JWT. Always protect Origin, HTTP transport, SEND/SUBSCRIBE, object/tenant permissions, token lifetime, SockJS fallbacks, logs, and connection lifecycle; native WebFlux needs its own equivalent pipeline if not using STOMP.
