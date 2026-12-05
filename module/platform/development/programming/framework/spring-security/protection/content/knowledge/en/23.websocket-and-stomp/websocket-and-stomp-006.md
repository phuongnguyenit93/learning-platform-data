# CSRF Token in STOMP CONNECT

## 1. The Problem: An Open WebSocket Does Not Mean STOMP CONNECT Is Safe

Suppose Alice logs in at `https://app.example.com`. The API at `https://api.example.com` maintains sessions via a session cookie; the frontend opens a realtime connection to `wss://api.example.com/ws` to receive transaction notifications. In many Spring applications, Alice's principal is inherited from the HTTP handshake into the WebSocket session.

An untrusted website could try running:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

The browser **does not perform a Fetch CORS OPTIONS preflight** before a native WebSocket as it does for an HTTP `PUT`. If the browser automatically sends Alice's session cookie and the server accepts handshakes from unfamiliar pages, scripts on that page have an opportunity to communicate bidirectionally with the backend. In a STOMP-based system, the attacker still has to pass the `CONNECT` frame before `SEND`/`SUBSCRIBE`. This is one surface of **Cross-Site WebSocket Hijacking (CSWSH)**.

Spring Security WebSocket Messaging protects the STOMP connection part by requiring a **valid CSRF token in inbound STOMP `CONNECT`** when using the appropriate security integration. The token proves the client could obtain a value bound to a trusted context/session from the application, rather than merely relying on the browser attaching cookies automatically. It is a complementary mechanism to Origin validation, not a replacement for authentication or message authorization.

**Core takeaways of this lesson:**

- HTTP `GET /ws` (handshake) and STOMP `CONNECT` are **two events at two protocol layers**.
- The STOMP `CONNECT` CSRF token is transmitted in a **native STOMP header inside a WebSocket/SockJS message**, not an HTTP header of the GET Upgrade.
- HTTP `101 Switching Protocols` does not prove STOMP CONNECT was accepted.
- With `@EnableWebSocketSecurity` in modern Spring Security Messaging, you must issue and send the CONNECT token matching the right security context; an `AuthorizationManager<Message<?>>` does not replace CSRF verification.
- After CONNECT, `SEND` and `SUBSCRIBE` still require destination, principal, and business-object authorization.
- When using SockJS XHR fallback, **HTTP CSRF on POST transports** is a separate issue from **CSRF on STOMP CONNECT**.

This lesson belongs to the **WebSocket and STOMP** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The scope covers HTTP and browser protection layers (CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions) and compares Servlet with Reactive. The lesson prioritizes **Spring MVC/Servlet + Spring WebSocket Message Broker** examples while explaining WebFlux native WebSocket to avoid mis-copying configs between stacks.

### Learning Objectives

After this lesson, learners can:

1. Accurately trace the path from HTTP handshake to STOMP CONNECT and the role of the token.
2. Explain the relationship among CSWSH, Origin, session cookies, SameSite, and CONNECT CSRF.
3. Distinguish `CsrfTokenRepository`, the token-issuing HTTP endpoint, and Spring Messaging's `CsrfChannelInterceptor`.
4. Configure `@EnableWebSocketSecurity` with deny-by-default message authorization rules.
5. Fetch the token for the right session over HTTP, then send it via `@stomp/stompjs` `connectHeaders`.
6. Handle reconnects, login/logout, and token rotation without reusing tokens from the wrong session.
7. Diagnose HTTP 401/403 errors, 101 handshakes failing STOMP CONNECTED, and SockJS fallback issues.
8. Test CONNECT with valid/missing/wrong/cross-session tokens and verify no data leaks occur.
9. Understand how to design equivalent protection on **WebFlux native WebSocket** without assuming it has default STOMP security.

The `example.com` domains and order data in examples are illustrative only, not live systems.

## 2. Four Layers to Keep Distinct

| Layer | Timing | Inspected Data | Primary Mechanism |
| --- | --- | --- | --- |
| **HTTP handshake** | `GET /ws`, before opening socket | Session cookie, HTTP credentials, URL | `SecurityFilterChain` / HTTP authentication |
| **WebSocket Origin** | At handshake time | `Origin` of script-initiating website | `setAllowedOrigins` / `setAllowedOriginPatterns` or handshake guard |
| **STOMP CONNECT** | After WebSocket/SockJS transport opens | STOMP native headers, principal, CSRF token | Spring Security Messaging; CONNECT CSRF and authorization |
| **STOMP SEND/SUBSCRIBE** | Multiple times after CONNECT | Message type, destination, principal, payload, object ID | `AuthorizationManager<Message<?>>` and business ACLs |

When the backend uses session cookies, the browser can automatically attach authentication info to the HTTP handshake. The CSRF token on CONNECT is a defense layer that distinguishes a legitimate client able to obtain the token from an unfamiliar site merely riding the cookie.

**CSRF does not identify who the user is.** Identity comes from authentication. **CSRF also does not determine which orders the user can view.** That belongs to authorization.

### 2.1. Complete Flow

~~~mermaid
sequenceDiagram
    participant UI as Trusted Frontend
    participant HTTP as HTTP Security + WebSocket handshake
    participant CSRF as HTTP CsrfToken endpoint
    participant MSG as STOMP inbound security
    participant SVC as Application service / broker
    UI->>CSRF: GET /api/csrf + session cookie
    CSRF->>CSRF: HTTP auth; supply token for session
    CSRF-->>UI: {headerName, token} + Cache-Control no-store
    UI->>HTTP: GET /ws + Upgrade + Origin + cookie
    HTTP->>HTTP: Check HTTP principal + Origin
    HTTP-->>UI: 101 Switching Protocols
    UI->>MSG: STOMP CONNECT + native X-CSRF-TOKEN
    MSG->>MSG: Check CONNECT token and principal
    alt Token wrong/missing
        MSG-->>UI: Reject CONNECT / ERROR / close
    else Token valid
        MSG-->>UI: CONNECTED
        UI->>MSG: SEND /app/orders.lookup
        MSG->>MSG: Check destination, role
        MSG->>SVC: Principal + orderId
        SVC->>SVC: Ownership/tenant authorization
        SVC-->>UI: MESSAGE only to valid user/subscription
    end
~~~

The order of fetching the token and opening the WebSocket can vary by client, provided the token is usable at CONNECT time and bound to the right session context. The diagram shows logical flow without forcing HTTP statuses onto STOMP errors: after HTTP 101, CONNECT errors are expressed via frames/connection closing rather than a new HTTP 403 response.

## 3. HTTP Upgrade and STOMP CONNECT Differ in Wire Format

### 3.1. HTTP WebSocket Handshake

A browser at `https://app.example.com` opening `wss://api.example.com/ws` may send:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
Cookie: SESSION=<cookie-if-browser-allows>
~~~

If allowed:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <server-generated-value>
~~~

This is WebSocket over HTTP/1.1; some infrastructures support WebSocket over HTTP/2 using a different mechanism. The invariant is that the **HTTP handshake** establishes transport and checks authentication/Origin per server policy.

The browser WebSocket constructor does not let JavaScript arbitrarily set an HTTP `X-CSRF-TOKEN` header like Fetch:

~~~javascript
// NOT the standard browser WebSocket constructor.
new WebSocket("wss://api.example.com/ws", {
  headers: { "X-CSRF-TOKEN": "..." }
});
~~~

Keep the token in the **STOMP frame**, rather than trying to force the browser to send arbitrary headers in HTTP Upgrade.

### 3.2. STOMP CONNECT Is a Frame Over the Opened Transport

A typical STOMP connect frame:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<valid-session-csrf-token>

^@
~~~

`^@` denotes the NUL byte terminating a STOMP frame. This is a **native header** sent by the STOMP library inside a WebSocket message, not an HTTP header. The browser does not run CORS preflight for frame contents.

Once Spring Security accepts CONNECT, the STOMP server may send:

~~~text
CONNECTED
version:1.2

^@
~~~

Conversely, if the token is invalid, the client may receive an `ERROR` frame or have the connection closed depending on configuration and error handling. **HTTP 101 may still have succeeded** before CONNECT was rejected.

### 3.3. STOMP CONNECT ≠ HTTP CONNECT ≠ HTTP GET Upgrade

Three similar-looking terms with different roles:

| Name | Protocol Type | When It Occurs | Carries STOMP Native CSRF Header? |
| --- | --- | --- | --- |
| HTTP GET Upgrade | HTTP/1.1 WebSocket handshake | Before socket opens | Not where standard browser CONNECT tokens are sent |
| HTTP CONNECT | HTTP method used for other purposes (e.g., tunnels) | Not STOMP CONNECT | No |
| STOMP CONNECT | A STOMP command/frame | **After** transport opens | **Yes**, when Spring Security requires it |
| STOMP SEND | STOMP command/frame | After CONNECT | Message/destination authorization, not an HTTP POST |
| STOMP SUBSCRIBE | STOMP command/frame | After CONNECT | Subscription authorization, not a new HTTP GET |

A `curl -X OPTIONS` command does not test STOMP CONNECT CSRF. A test checking only that `GET /ws` returns 101 has not tested CONNECT CSRF either.

## 4. Why Does Spring Security Require CSRF on STOMP CONNECT?

### 4.1. Threat Model: Browser-Managed Cookies

Alice logs into the API; the browser holds a session cookie:

~~~http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A script from another origin can attempt a WebSocket handshake. If the cookie is sent and the server allows that page source, the script can interact with Alice's session over the realtime channel. **Cross-Site WebSocket Hijacking** occurs when the backend treats having a session cookie as sufficient to open read/write data access without source and message defenses.

The CONNECT CSRF token requires the client to supply a value issued by the app in an appropriate authenticated context, instead of relying solely on ambient cookies. A cross-origin page not permitted by CORS to read the token-issuing endpoint cannot easily retrieve that token via Fetch; however, this **does not replace** Origin checks at the WebSocket handshake.

### 4.2. SameSite Does Not Mean Same-Origin

`https://app.example.com` and `https://api.example.com`:

- Have different **origins** (different hosts).
- Are usually **same-site** (same HTTPS scheme and registrable domain).
- May send same-site cookies per browser policy.

A user-managed subdomain, such as `https://usercontent.example.com`, can also be same-site. Thus `SameSite=Lax`/`Strict` cannot be used to identify a specific trusted frontend. Origin allowlists and CONNECT CSRF remain valuable.

`HttpOnly` stops JavaScript from reading cookies, **not** the browser from sending cookies in a handshake if cookie-sending rules match. `Secure` and TLS/WSS protect the transport; they do not replace message authorization.

### 4.3. Origin Checks and CONNECT CSRF Complement Each Other

| Defense | Prevents/Reduces Risk | Does Not Replace |
| --- | --- | --- |
| `setAllowedOrigins("https://app.example.com")` | Untrusted websites opening browser WebSockets | Authentication of non-browser clients spoofing Origin |
| CSRF token in CONNECT | Attackers riding ambient session cookies without a valid token | Roles and ownership |
| HTTP authentication | Identifying user at handshake (session model) | Message destination ACLs |
| STOMP message authorization | Unauthorized SEND/SUBSCRIBE by type/destination/role | Object ID/tenant ACLs if rules omit resources |
| Business authorization | Accessing unauthorized data | Connecting from unfamiliar Origin if endpoint is too broad |
| CSP `connect-src` | Restricts which endpoints frontend can connect to | Server-side authorization |

A non-browser client can spoof Origin, yet still needs appropriate identity and tokens if required by the backend. CSRF is **not** a mechanism to block all non-browser clients; authentication/authorization decide what they are permitted to do.

## 5. Where Does Spring Security Messaging Check CONNECT?

In modern Spring Security WebSocket Messaging, e.g., with `@EnableWebSocketSecurity`, the framework integrates components protecting the **client inbound channel** and requiring a valid CSRF token on receiving **STOMP CONNECT**. You may encounter a component named `CsrfChannelInterceptor` in the pipeline. It operates **after the HTTP handshake** on inbound messaging, unlike Servlet's `CsrfFilter` processing an HTTP POST.

### 5.1. Token Source and Verification Point

Responsibilities:

- `CsrfTokenRepository` (HTTP/Servlet): stores/issues the expected token per configured mechanism, e.g., session-bound.
- `CsrfToken`: describes header name, parameter name, and the token provided to the client.
- `CsrfTokenRequestHandler`: can participate in how tokens are exposed on requests and how tokens (especially masked/deferred tokens) are resolved.
- HTTP controller `GET /api/csrf`: **application-implemented**, returning the token to trusted frontend JavaScript.
- STOMP client `connectHeaders`: places the token into a native STOMP CONNECT header.
- Spring Security Messaging CONNECT CSRF handling: checks the token received on inbound STOMP CONNECT against the expected token/appropriate context.

**Do not confuse the two interceptors:** Servlet HTTP `CsrfFilter` protects state-changing HTTP requests; messaging CSRF applies to STOMP CONNECT. Putting `X-CSRF-TOKEN` on another HTTP GET **does not automatically carry** that value over to CONNECT.

### 5.2. @EnableWebSocketSecurity and Version Scope

With `@EnableWebSocketSecurity` configuration, do not assume there is a direct option like `http.csrf(csrf -> csrf.disable())` to disable CONNECT CSRF using the same HTTP lambda. Certain configuration styles or extension points vary by Spring Security version and legacy models; evaluate carefully before changing defaults since this is a CSWSH defense layer.

If an app does not use Spring STOMP Messaging (only WebFlux native WebSocket or a custom protocol), **there is no STOMP CONNECT for the framework to verify** via that mechanism. In that case, design dedicated protections for cookie-authenticated connections and individual messages.

## 6. Configuring Spring WebSocket/STOMP on Servlet

### 6.1. Registering the STOMP Endpoint and Origin Allowlist

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class RealtimeStompConfiguration
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
            .setAllowedOrigins("https://app.example.com");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

Explanation:

1. `/ws` is the HTTP handshake/WebSocket endpoint.
2. `setAllowedOrigins` lets only trusted pages perform browser handshakes; the frontend origin is `https://app.example.com`, not `wss://api.example.com/ws`.
3. `/app` routes client SENDs to `@MessageMapping`.
4. `/topic`, `/queue` are broker destinations; clients should not publish directly to server-controlled destinations.
5. `/user` supports user destinations; it does not automatically protect object ownership.

There is no authentication, CONNECT CSRF, or message authorization yet from this endpoint registration alone.

### 6.2. HTTP SecurityFilterChain Using Session/Form Login

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHttpSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/csrf").authenticated()
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            // Do not disable default HTTP CSRF.
            .build();
    }
}
~~~

In the model above, Spring Security HTTP accepts a valid session cookie on `GET /ws`, and Spring WebSocket typically inherits the authenticated principal into the WebSocket session/STOMP messages.

**Understand the limitations:**

- `authenticated()` on `/ws` requires credentials verified **at the HTTP handshake**. If an SPA sends a bearer token only inside STOMP CONNECT, the HTTP request lacks a token and will be blocked before CONNECT; that is a different authentication model that must be designed explicitly.
- `http.cors(...)` is for HTTP REST/XHR. Native WebSocket handshakes must have an independent origin policy.
- In this example, form login, session management, user store, and real authentication entry points must be completed in the project.
- `GET /api/csrf` needs to be allowed by CORS when the frontend is cross-origin from the API. That CORS **does not** come automatically from `/ws`'s `setAllowedOrigins`.
- If enabling SockJS and using HTTP POST fallbacks, you may need narrow HTTP CSRF conflict handling; never disable CSRF across all routes by default.

### 6.3. HTTP CORS Only for the Token-Issuing API

Spring MVC CORS configuration example for the official frontend (not CORS for native WebSocket):

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class CsrfEndpointCorsConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/csrf")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET")
            .allowedHeaders("Content-Type")
            .allowCredentials(true)
            .maxAge(600);
    }
}
~~~

Because frontend `https://app.example.com` and API `https://api.example.com` are cross-origin, Fetch requires appropriate CORS response headers for JavaScript to read the token. With `credentials: "include"`, the browser requires ACAO to be an explicit origin and ACAC when sharing credentialed responses; `Access-Control-Allow-Origin: *` is invalid.

This policy applies only to HTTP `/api/csrf`, and does not determine handshake permission at `/ws`.

## 7. @EnableWebSocketSecurity and Message Authorization

Enable security for client inbound STOMP messages with:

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
class StompInboundSecurityConfiguration {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            // CONNECT and destinationless frames
            // still require an authenticated principal.
            .nullDestMatcher().authenticated()

            // Do not let clients subscribe to application destinations.
            .simpSubscribeDestMatchers("/app/**").denyAll()

            // Allow a per-user subscription.
            .simpSubscribeDestMatchers(
                "/user/queue/order-results"
            ).authenticated()

            // Allow clients to send this command only if they have role USER.
            .simpDestMatchers("/app/orders.lookup").hasRole("USER")

            // All remaining MESSAGE/SUBSCRIBE frames are blocked.
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()

            .anyMessage().denyAll()
            .build();
    }
}
~~~

### 7.1. CONNECT CSRF Is Not a simpDestMatchers Rule

STOMP CONNECT usually carries no destination, so `simpDestMatchers("/app/**")` does not inspect it. `nullDestMatcher().authenticated()` requires a principal for destinationless frames in this config, yet **does not replace** verifying the CSRF token.

When `@EnableWebSocketSecurity` activates the CONNECT protection pipeline, a CONNECT missing/invalid token can be rejected **even when** a principal was inherited from the HTTP handshake and the authenticated matcher allows that principal.

### 7.2. Permissions After CONNECT Must Still Be Checked

Commands:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":2002}
^@
~~~

and:

~~~text
SUBSCRIBE
id:sub-7
destination:/topic/admin

^@
~~~

must undergo separate message authorization:

- `SEND /app/orders.lookup` allows only users with role USER and still must verify the order ID.
- `SUBSCRIBE /topic/admin` is caught by the fallback deny in the policy above.
- Clients cannot `SEND /topic/**` directly to the broker to spoof notifications.
- Subscribing to private topics requires per-principal/tenant ACLs, not just authenticated.
- When permissions change mid-connection, the server must revalidate or revoke connections/subscriptions per design.

## 8. Issuing the CSRF Token to JavaScript Over HTTP

### 8.1. Illustrative HTTP Endpoint

A Spring MVC controller can return the current token:

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenEndpoint {

    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> getToken(
        @RequestAttribute("_csrf") CsrfToken csrf
    ) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", csrf.getHeaderName(),
                "token", csrf.getToken()
            ));
    }
}
~~~

**Implementation notes:**

- The `/api/csrf` endpoint is **application-defined**; Spring does not automatically expose this HTTP URL for every project.
- HTTP Security configuration must protect the endpoint per the app's login/token model. In this example, `authenticated()` requires a valid session.
- Responses containing tokens must not be stored in shared proxies/CDNs/caches; `Cache-Control: no-store` helps mitigate that risk.
- Never write tokens, cookies, or full JSON into public access logs/monitoring.
- If the frontend is cross-origin, CORS config in section 6.3 must allow the exact trusted origin to read the response.
- Use `csrf.getHeaderName()` instead of hardcoding the header name because it can be customized.
- If using a custom `CsrfTokenRepository` or `CsrfTokenRequestHandler`, especially masked/deferred tokens, verify the returned value matches how Spring Messaging validates CONNECT; run integration tests with a real STOMP client.

### 8.2. Sample HTTP Request/Response

Frontend sends:

~~~http
GET /api/csrf HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=<alice-session>
~~~

Server returns illustrative data:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{"headerName":"X-CSRF-TOKEN","token":"<session-csrf-token>"}
~~~

This is an **HTTP JSON response**. JavaScript extracts the token and passes it into a **STOMP native CONNECT header** itself. Do not expect the browser to perform that transfer automatically.

### 8.3. Why Not Put the Token in the URL/Query?

Example to avoid:

~~~javascript
// Avoid: sensitive token in URL can be logged.
const url = "wss://api.example.com/ws?csrf=" + csrfToken;
const socket = new WebSocket(url);
~~~

URLs are easily recorded in reverse proxy access logs, tracing, diagnostics, and monitoring tools. STOMP native headers are not guaranteed "invisible" to all logs either, yet avoiding putting tokens in URLs upfront is important. Apply sensitive redaction to STOMP frames as well when debug logging is enabled.

### 8.4. Fetch the Token Before or After Opening the Socket?

There is no rule requiring HTTP `GET /api/csrf` to always run **before** the handshake. The strict requirement is that **before STOMP CONNECT is validated**, the client has obtained a valid token per Spring's mechanism.

A straightforward order:

1. HTTP login → session cookie created.
2. Fetch `/api/csrf` with cookie.
3. Open WebSocket/SockJS transport.
4. Send STOMP CONNECT with token.
5. Only upon CONNECTED, allow SEND/SUBSCRIBE.

This reduces opening sockets only to fail for a missing token and eases troubleshooting when the session is not yet valid.

## 9. Frontend @stomp/stompjs: Sending the Token Properly

### 9.1. Initial Client Connection

~~~javascript
import { Client } from "@stomp/stompjs";

async function startRealtime() {
  const response = await fetch(
    "https://api.example.com/api/csrf",
    { credentials: "include" }
  );

  if (!response.ok) {
    throw new Error("Failed to fetch CSRF token");
  }

  const { headerName, token } = await response.json();

  const client = new Client({
    brokerURL: "wss://api.example.com/ws",

    // This is a NATIVE HEADER of STOMP CONNECT.
    connectHeaders: {
      [headerName]: token
    },

    reconnectDelay: 3000,

    onConnect: () => {
      client.subscribe(
        "/user/queue/order-results",
        message => {
          const result = JSON.parse(message.body);
          console.log("Order result:", result);
        }
      );

      client.publish({
        destination: "/app/orders.lookup",
        body: JSON.stringify({ orderId: 1001 })
      });
    },

    onStompError: frame => {
      console.error("STOMP CONNECT/message error:",
        frame.headers.message);
    },

    onWebSocketClose: () => {
      console.log("WebSocket closed");
    }
  });

  client.activate();
  return client;
}
~~~

**Important:** `connectHeaders` does not add an arbitrary HTTP request header to `GET /ws`. It puts the token inside STOMP CONNECT after `new WebSocket` opens the transport.

If `fetch` uses `credentials: "include"` yet the browser omits the cookie due to `SameSite`/third-party policy, `/api/csrf` may return 401/redirect; do not drop authentication just to fetch the token.

### 9.2. Do Not Confuse with SockJS

When SockJS is enabled in Spring:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins("https://app.example.com")
    .withSockJS();
~~~

the frontend uses the **HTTP(S)** URL of SockJS:

~~~javascript
import SockJS from "sockjs-client";
import { Client } from "@stomp/stompjs";

function createStompClient(csrfHeaderName, csrfToken) {
  return new Client({
    webSocketFactory: () =>
      new SockJS("https://api.example.com/ws"),
    connectHeaders: {
      [csrfHeaderName]: csrfToken
    }
  });
}
~~~

SockJS selects WebSocket or an HTTP/XHR fallback transport automatically. Regardless of transport, STOMP CONNECT needs the proper native header per Spring Messaging policy. HTTP POST fallbacks may need separate **HTTP CSRF** handling — not placing the STOMP token in the same place as HTTP headers.

### 9.3. Reconnects and Tokens That Can Change

An example creating a client and auto-reconnecting after 3 seconds with an **old token** can fail when:

- The session expires or is regenerated.
- The user logs out and back in.
- `CsrfTokenRepository` rotates the token.
- Security config changes the token handler/repository.
- Browser cookie policy changes.
- Backend revokes the session or reconnects via another node with a different session store.

With STOMP libraries providing a `beforeConnect` hook, you can refresh the token on each CONNECT:

~~~javascript
import { Client } from "@stomp/stompjs";

const client = new Client({
  brokerURL: "wss://api.example.com/ws",
  reconnectDelay: 3000
});

client.beforeConnect = async () => {
  const response = await fetch(
    "https://api.example.com/api/csrf",
    { credentials: "include" }
  );

  if (!response.ok) {
    throw new Error("Invalid session or CSRF token");
  }

  const { headerName, token } = await response.json();

  // STOMP will use the new headers on the next CONNECT attempt.
  client.connectHeaders = {
    [headerName]: token
  };
};

client.onConnect = () => {
  client.subscribe("/user/queue/order-results", frame => {
    console.log(frame.body);
  });
};

client.activate();
~~~

Hooks and async support must be verified against the **exact `@stomp/stompjs` version** your project uses. Production also needs backoff, stopping infinite reconnects on logout, proper auth refresh, lifecycle cleanup, and token fetch error handling.

### 9.4. Logout Should Intentionally Disconnect

When a user explicitly logs out:

1. Call `client.deactivate()` to disconnect via the library API.
2. Call HTTP logout per app policy to invalidate/revoke the session.
3. Clear frontend state/identity.
4. Never reuse tokens or subscription state from the old user.
5. If the application server needs to revoke sockets of the same session in other tabs, implement server-side closing/revalidation.

**Closing the socket on the frontend alone is not enough** to ensure another session in another tab cannot keep accessing data once privileges are revoked.

## 10. CONNECT with Wrong Token: What Happens?

### 10.1. Key Scenarios

| Case | HTTP Handshake | STOMP CONNECT | Expectation |
| --- | --- | --- | --- |
| Valid session, valid Origin, valid token | May return HTTP 101 | Token matches session | CONNECTED |
| Valid session, valid Origin, **missing token** | HTTP 101 can still occur | No CSRF header | CONNECT rejected |
| Valid session, wrong token | HTTP 101 | Header has mismatched token | CONNECT rejected |
| Alice's session, Bob's session token | HTTP 101 as Alice | Token does not belong to Alice | CONNECT rejected in proper session-bound token mechanism |
| Expired session cookie | Rejected by HTTP auth if `/ws` requires login | Never reaches CONNECT | Socket cannot be used |
| Unfamiliar Origin, valid session | Handshake blocked by Origin policy | Never reaches CONNECT | Connection does not open |
| Anonymous HTTP handshake allowed (different architecture) | Transport can open | Must have dedicated auth/CSRF strategy | No private messages received pre-auth |
| Valid STOMP token yet missing role | May become CONNECTED | SEND/SUBSCRIBE blocked by ACL | Cannot access unauthorized content |

A request blocked at the HTTP handshake **does not prove** CONNECT CSRF works. Each layer must be tested separately.

### 10.2. Header Name/Case and Masked Tokens

Usually the token is sent via a header name like `X-CSRF-TOKEN`, though applications may customize `CsrfTokenRepository`, token handlers, or token presentation. To reduce mistakes:

- Have the API return both `headerName` and `token`.
- Have the client use that exact `headerName` in `connectHeaders`.
- Fetch the token from the **exact right session**.
- Never arbitrarily trim/encode/escape the token in a way that alters its value.
- Never compare tokens from two sessions as if they should match.
- If Spring Security uses masked/deferred tokens or swaps handlers, run real integration tests rather than assuming from a `CsrfTokenRepository` unit test.

When diagnosing, log “CSRF mismatch” without **writing raw tokens** to logs.

### 10.3. What Errors Does the Browser Observe?

After HTTP 101, you may observe:

- An `ERROR` frame with a message from the STOMP server.
- The `onStompError` callback invoked, depending on client.
- WebSocket closing and `onWebSocketClose` running.
- Never receiving `CONNECTED`.
- Client auto-reconnecting and repeating errors when reusing an old token.

Do not claim Spring always returns the exact same status/code/reason across every version or interceptor order. The key assertion is that **CONNECT is rejected and no SEND/SUBSCRIBE/private data is processed**.

## 11. Do Not Confuse HTTP CSRF with STOMP CONNECT CSRF

### 11.1. HTTP CSRF in Spring Security

For an HTTP form POST/PUT using a session cookie, Spring Security Servlet `CsrfFilter` may require a token per `CsrfTokenRepository` and request handler. A state-changing HTTP request can carry `X-CSRF-TOKEN` in an **HTTP header**.

For **native WebSocket**, STOMP SEND is not a new HTTP POST; it is a frame inside the connection. Thus HTTP `CsrfFilter` does not automatically re-run for each STOMP frame.

### 11.2. CONNECT CSRF in Messaging

STOMP CONNECT can contain:

~~~text
CONNECT
X-CSRF-TOKEN:<valid-token>

^@
~~~

This header is handled in **Spring Messaging inbound**, not by HTTP `CsrfFilter` as if the frame were a POST. With modern Spring Security Messaging, CONNECT CSRF is an essential defense layer for channels carrying browser sessions.

Calling `.csrf(csrf -> csrf.disable())` on `HttpSecurity` affects HTTP CSRF, **not the right action to resolve CONNECT token checks**. Furthermore, carelessly disabling HTTP CSRF can open vulnerabilities on REST/form endpoints.

### 11.3. CORS on the Token-Issuing Endpoint Is Another Layer

`GET /api/csrf` from `https://app.example.com` to `https://api.example.com` is a **cross-origin HTTP Fetch**. The browser checks CORS headers on the HTTP response before letting JavaScript read the token.

`new WebSocket("wss://api.example.com/ws")` has no equivalent Fetch CORS preflight/ACAO; the server protects the handshake via Origin validation. Once the transport opens and STOMP CONNECT is sent, the token is checked separately.

Think in three questions:

~~~text
GET /api/csrf:
  HTTP Authentication + HTTP CORS + issues CsrfToken to allowed app?

GET /ws:
  HTTP Authentication + WebSocket Origin validation + TLS?

STOMP CONNECT:
  Valid principal + right native CSRF token + message security?
~~~

Only when all three are satisfied do you have a sound foundation for realtime operation.

## 12. SockJS Fallback: HTTP POST Transport Can Trigger CSRF Conflicts

If `.withSockJS()` is enabled, clients do not always use native WebSocket. In some environments, SockJS uses XHR streaming/polling:

~~~text
GET  /ws/info
GET  /ws/<server-id>/<session-id>/xhr_streaming
POST /ws/<server-id>/<session-id>/xhr_send
...
~~~

Some transports use HTTP POST and may be blocked by Spring Security's HTTP CSRF filter if transport requests do not carry an HTTP token the way form submissions do. Hence you may observe:

~~~text
Native WebSocket: HTTP 101, STOMP CONNECTED.
SockJS XHR: HTTP POST /ws/.../xhr_send returns 403 before CONNECT.
~~~

### 12.1. Distinguishing the Cause

An HTTP 403 on XHR POST **is not necessarily** a CONNECT CSRF mismatch. If the HTTP transport is rejected, STOMP CONNECT has not reached the messaging pipeline or has not completed.

In DevTools, check:

- Which SockJS transport is actually selected.
- The HTTP method and `/ws/...` URL.
- CORS OPTIONS preflight if any.
- Transport HTTP response status and body.
- Origin header and cookies.
- HTTP CSRF matchers in SecurityFilterChain.
- Whether a STOMP `CONNECT` frame/`CONNECTED` or `ERROR` appears after the transport opens.

### 12.2. If You Must Exempt SockJS Transports from HTTP CSRF

When required by the framework/transport, you can configure a **narrow HTTP CSRF exception** for verified SockJS POST transport paths. However:

- Never disable `http.csrf` for the entire application.
- Never drop CSRF for business REST POST/PUT endpoints.
- Never treat all of `/ws/**` as safe if that namespace holds business HTTP endpoints.
- Never remove CONNECT CSRF in messaging.
- Test all real SockJS transport paths, including reverse-proxy rewrites.
- If target browsers allow native WebSocket only, consider avoiding unnecessary fallbacks.

Conceptual **policy** matcher example (do not use verbatim before verifying transport routes):

~~~text
HTTP CSRF exception:
  only POST to framework-generated SockJS transport URLs
  matched by a tight request matcher.

HTTP CSRF still mandatory:
  POST/PUT/PATCH/DELETE of REST APIs or business endpoints.

STOMP CONNECT CSRF:
  still verifies native header in inbound STOMP CONNECT.
~~~

### 12.3. Framing Headers, CORS, and Iframe Transports

Some legacy iframe-based SockJS transports can be blocked by `X-Frame-Options` or CSP `frame-ancestors`. XHR fallbacks are subject to CORS; native WebSocket is subject to its own Origin handshake policy. Never relax all security headers or open a wildcard Origin just to fix a legacy transport unless it is truly required for the product.

## 13. Bearer Token Authentication at CONNECT: Do Not Equate with CSRF

An SPA may hold only an access token in JavaScript without a session cookie. Browsers disallow setting an arbitrary HTTP `Authorization` header via the WebSocket constructor, so an alternative architecture sends the bearer token in native STOMP `CONNECT`:

~~~text
CONNECT
accept-version:1.2
Authorization:Bearer <access-token>

^@
~~~

**Self-declared STOMP headers do not auto-authenticate.** The application needs a `ChannelInterceptor` to verify the token and bind `Authentication` to the message/session via the official mechanism.

### 13.1. Choose One Consistent Model

| Model | Where Principal Comes From | HTTP Handshake Policy | CONNECT |
| --- | --- | --- | --- |
| **Session-based / HTTP inheritance** | Authenticated HTTP `GET /ws`, inherited by WebSocket session | `/ws` requires authenticated | Session-bound CSRF token and message security |
| **Bearer in STOMP CONNECT** | Token verifier in messaging inbound interceptor | May need to allow a narrow handshake scope before principal is known | Mandatory token verification before SEND/SUBSCRIBE; CSRF strategy evaluated per version/framework/threat model |
| **HTTP-authenticated non-browser client** | HTTP credentials/mTLS/token verified at handshake | Requires HTTP auth | Model-dependent messaging policy; never drop CONNECT security implicitly |

If HTTP `/ws` mandates authenticated while tokens arrive only inside STOMP CONNECT, the handshake will be rejected **before the token is sent**. That is not a Spring bug; it is an inconsistent design.

### 13.2. CONNECT Authentication Interceptor Must Run in the Right Order

A custom `ChannelInterceptor` can:

1. Catch only `StompCommand.CONNECT`.
2. Read the native `Authorization` header.
3. Verify signature/issuer/audience/expiry/revocation/scopes of the bearer token.
4. Construct a verified `Authentication`.
5. Call `StompHeaderAccessor#setUser(authentication)`.
6. Be registered **before** Spring Security authorization interceptors.
7. Reject missing/invalid tokens.
8. Handle token expiry/revocation on long-lived connections.

Skeleton example:

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.core.Authentication;

interface StompBearerVerifier {
    Authentication verify(String authorization);
}

class ConnectAuthenticationInterceptor implements ChannelInterceptor {

    private final StompBearerVerifier verifier;

    ConnectAuthenticationInterceptor(StompBearerVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    public Message<?> preSend(Message<?> message, MessageChannel channel) {
        StompHeaderAccessor accessor =
            MessageHeaderAccessor.getAccessor(
                message, StompHeaderAccessor.class
            );

        if (accessor != null
                && StompCommand.CONNECT.equals(accessor.getCommand())) {
            String raw =
                accessor.getFirstNativeHeader("Authorization");

            Authentication principal = verifier.verify(raw);
            accessor.setUser(principal);
        }

        return message;
    }
}
~~~

This is a **skeleton** missing a real `StompBearerVerifier`, registration, interceptor ordering, error handling, and reconnect/revocation. Crucially: **bearer CONNECT does not automatically turn off `@EnableWebSocketSecurity`'s default CONNECT CSRF**. If choosing a stateless-token model for non-browsers or SPAs only, define a policy fitting your Spring Security version rather than weakening security implicitly.

### 13.3. The CSRF Threat Model Changes Yet Does Not Vanish

If the server **uses no ambient browser credentials**, and every CONNECT requires a bearer token an unfamiliar website cannot obtain, the CSWSH risk differs from the session-cookie model. However:

- Origin validation remains helpful to restrict allowed browser websites.
- XSS inside the official frontend can still access tokens in JavaScript.
- Tokens must be verified and protected from logs/leaks.
- With `@EnableWebSocketSecurity`, CONNECT CSRF checks may still be active; you cannot simply assume “using JWT means no CSRF header is needed.”
- Changing/disabling CSRF checks requires a security review and explicit framework-supported configuration.

## 14. SEND/SUBSCRIBE Authorization and Object Ownership After CONNECT

### 14.1. Example Handler Using the Principal

Once STOMP CONNECTED, Alice sends:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":2002}
^@
~~~

The server uses the authenticated `Principal`, ignoring any `userId` field in the payload:

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderResult(long orderId, String status) {}

interface OrderService {
    // Check principal has permission for orderId/tenant.
    OrderResult findVisible(String username, long orderId);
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
        OrderResult order = orders.findVisible(
            principal.getName(), input.orderId()
        );

        messaging.convertAndSendToUser(
            principal.getName(),
            "/queue/order-results",
            order
        );
    }
}
~~~

`OrderService` is an illustrative interface; implementations must enforce real ownership/tenant/role checks. Even with a valid CSRF token on CONNECT, Alice must not read Bob's order. **CSRF ≠ authorization.**

### 14.2. SUBSCRIBE Is Also a Sensitive Surface

If Alice can `SUBSCRIBE /topic/orders/2002` solely because she is authenticated, she can receive Bob's data. Permissions must be checked when the subscription is created and/or before the server broadcasts data, depending on architecture.

Do not use broad rules:

~~~java
// Risky if each topic holds private data:
messages.simpSubscribeDestMatchers("/topic/orders/**")
    .authenticated();
~~~

Prefer user destinations or a custom AuthorizationManager for per-object/tenant topics. **Spring Security Messaging protects inbound**, and does not automatically ensure outbound messages go only to the right person if server routing is wrong.

## 15. WebFlux Native WebSocket: No Default STOMP CONNECT

This is where configurations are easily mis-copied between Servlet and Reactive.

Spring WebFlux provides `WebSocketHandler`/`WebSocketSession` to process text/binary frames. An app using native WebFlux WebSocket **does not automatically include** a STOMP broker, `@EnableWebSocketMessageBroker`, or Servlet Spring Security Messaging's CONNECT CSRF interceptor.

If a native WebFlux system uses session cookies, design equivalent protections matching the threat model:

- Authentication at the HTTP handshake via `ServerHttpSecurity`.
- Strict Origin validation.
- When needed, tokens or session binding at handshake/first application message per the chosen protocol.
- Per-message authorization and ownership checks.
- Connection/session revocation and rate limits.

### 15.1. ServerHttpSecurity Protects the Handshake

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHandshakeConfiguration {

    @Bean
    SecurityWebFilterChain webSocketHttpSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

This code only requires a principal on the HTTP handshake; it **does not automatically validate Origin or individual WebSocket frames**.

### 15.2. An Origin Guard in WebFlux

~~~java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.WebFilter;

@Configuration
class ReactiveWebSocketOriginConfiguration {

    private static final Set<String> ALLOWED =
        Set.of("https://app.example.com");

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter originGuard() {
        return (exchange, chain) -> {
            if (!"/ws".equals(
                    exchange.getRequest().getPath().value())) {
                return chain.filter(exchange);
            }

            String origin = exchange.getRequest()
                .getHeaders().getOrigin();

            if (origin == null || !ALLOWED.contains(origin)) {
                exchange.getResponse()
                    .setStatusCode(HttpStatus.FORBIDDEN);
                return exchange.getResponse().setComplete();
            }

            return chain.filter(exchange);
        };
    }
}
~~~

This guard illustrates a **browser-only** policy, deliberately rejecting missing Origin. For valid non-browser clients, design separate authentication and Origin policies rather than dropping checks. Real apps must consider proxy path rewriting, upgrade request detection, and filter ordering.

### 15.3. Handler Checking Each Message

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeCommandService {
    // Validate command type, payload, principal, object/tenant ACL.
    Mono<Void> validateAuthorizeAndHandle(
        Principal principal, String payload
    );
}

class SecureReactiveSocketHandler {

    static WebSocketHandler create(RealtimeCommandService commands) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(frame ->
                        commands.validateAuthorizeAndHandle(
                            principal, frame.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

The example is a skeleton lacking handler mapping, sending/backpressure, or first-message token checks. **Never call a JSON message STOMP CONNECT** if the application does not use STOMP. With native WebFlux, per-message authorization is the responsibility of the handler/service or a custom-built security pipeline.

## 16. CONNECT CSRF Test Matrix

A test suite should separate three conditions: **HTTP handshake/Origin**, **STOMP CONNECT token**, and **message authorization**.

### 16.1. Handshake

| Code | HTTP/WebSocket Request | Expectation |
| --- | --- | --- |
| H1 | App Origin + valid Alice session | HTTP handshake allowed per policy |
| H2 | Unfamiliar Origin + valid Alice session | Rejected by Origin policy |
| H3 | App Origin + no session | HTTP authentication rejects if `/ws` requires login |
| H4 | App Origin + expired session | Not treated as authenticated |
| H5 | Non-browser client spoofing app Origin, no auth | Cannot bypass HTTP authentication |

**To prove H2 is an Origin check**, test with a valid session. A 401 due to a missing cookie does not verify the allowlist works.

### 16.2. STOMP CONNECT

| Code | Principal from HTTP | Native CSRF Header | Expectation |
| --- | --- | --- | --- |
| C1 | Alice | Token matching session, right header name | CONNECTED |
| C2 | Alice | Missing token | CONNECT rejected |
| C3 | Alice | Random/wrong token | CONNECT rejected |
| C4 | Alice | Token taken from another session (Bob) | Rejected under proper session-bound token repository |
| C5 | Alice | Old token after session changed/rotated | Rejected once expected token changed |
| C6 | Alice | Valid token yet lacking permission for subsequent SEND | CONNECT may succeed; SEND rejected |
| C7 | No authenticated principal in HTTP-login-required model | Plausible-looking token | Never treat token as authentication replacing principal |
| C8 | Token sent on another HTTP request yet absent from STOMP CONNECT | Missing native header | CONNECT rejected |
| C9 | Valid token yet client declares `login:admin` | Self-declared native header | Does not automatically grant role ADMIN |
| C10 | Reconnect after logout/login using old session's token | Token does not belong to new session | Not CONNECTED if expected token differs |

### 16.3. After CONNECT

| Code | Message | Expectation |
| --- | --- | --- |
| M1 | SEND `/app/orders.lookup` with Alice's order | Processed if principal has role and permission |
| M2 | Direct SEND `/topic/public` | Rejected by message authorization |
| M3 | SUBSCRIBE `/topic/admin` with role USER only | Rejected |
| M4 | SEND lookup Bob's order as Alice | Service rejects, no Bob data broadcast |
| M5 | Logout/role revocation while old socket stays open | Stops executing/receiving unauthorized data |

Checking only CONNECTED without M2–M5 leaves the realtime application's defense layers unproven.

## 17. Practical Integration Testing Strategy

### 17.1. MockMvc Checks the Token-Issuing Endpoint

In Servlet, `MockMvc` can verify `GET /api/csrf` enforces authenticated access, returns `headerName`/`token` JSON, and sets appropriate `Cache-Control`. However, **MockMvc does not fully simulate WebSocket Upgrade and STOMP CONNECT**.

Assertions should include:

~~~text
Given user alice is authenticated via HTTP:
  GET /api/csrf
Then:
  HTTP 200
  JSON has non-empty headerName and token
  Cache-Control: no-store (or equivalent policy)
  CORS allows app Origin only when cross-origin

Given unauthenticated request:
  GET /api/csrf
Then:
  Rejected by authentication entry point per policy
  (401, login redirect, etc. depending on configuration)
~~~

Never expose real tokens in screenshots/CI logs during testing.

### 17.2. WebSocketStompClient Tests Real CONNECT

In Spring WebSocket/STOMP Servlet integration tests, `WebSocketStompClient` can be used with `StandardWebSocketClient`:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

// Skeleton illustrating test setup (not a complete test):
WebSocketStompClient client = new WebSocketStompClient(
    new StandardWebSocketClient()
);

WebSocketHttpHeaders handshakeHeaders = new WebSocketHttpHeaders();
handshakeHeaders.setOrigin("https://app.example.com");
handshakeHeaders.add(
    HttpHeaders.COOKIE,
    "SESSION=" + validTestSessionCookie
);

StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add(csrfHeaderName, validCsrfToken);

// client.connectAsync(uri, handshakeHeaders, connectHeaders, handler);
// Then await CONNECTED/ERROR/close and assert within timeout.
~~~

`validTestSessionCookie`/`validCsrfToken` must be obtained by test setup from the **same session**. The skeleton omits the test server, bean configuration, STOMP session handler, asynchronous assertions, and protocol message converter. Check client APIs against your current Spring version.

### 17.3. End-to-End Test Scenario

~~~text
Setup:
  - Test server running on a random port.
  - HTTP login as user Alice, save session cookie.
  - GET /api/csrf with Alice's cookie, retrieve token and header name.
  - Spring /ws endpoint requires authenticated, allows app Origin only.
  - @EnableWebSocketSecurity enables CONNECT CSRF + message ACL.

Positive:
  1) HTTP handshake app Origin + Alice cookie.
  2) STOMP CONNECT has Alice's native CSRF token.
  3) Await CONNECTED.
  4) SUBSCRIBE /user/queue/order-results.
  5) SEND /app/orders.lookup with Alice-owned order.
  6) Assert response reaches Alice accurately.

Negative:
  A) Identical connection omitting CSRF native header.
  B) Replace token with wrong string.
  C) Send token from Bob's session.
  D) Reconnect with old token after session rotation.
  E) Valid CONNECT then direct SEND /topic/public.
  F) Valid CONNECT then SUBSCRIBE /topic/admin.
  G) Valid CONNECT yet Alice requests Bob's order.
  H) Evil Origin + Alice cookie blocked at handshake.

Assertions:
  - A–D never receive CONNECTED; no business messages processed.
  - E–G never broadcast unauthorized data; no side effects.
  - H never opens transport.
~~~

Because processing is asynchronous, manage timeouts, `ERROR` frames, connection closes, and verify messages are **not** broadcast. Never use an HTTP `101` to conclude negative cases passed.

### 17.4. Testing in Browser DevTools

With a test frontend:

1. Network → inspect HTTP `GET /api/csrf` and response CORS, status, cookies.
2. Network → WS → inspect `GET /ws` request, `Origin` header, Cookie, and HTTP status.
3. Frames/Messages → locate STOMP `CONNECT` and native `X-CSRF-TOKEN`.
4. Confirm `CONNECTED` when token is right; `ERROR`/close when wrong.
5. Send allowed and disallowed SEND/SUBSCRIBE frames.
6. Test logout and reconnect.
7. If SockJS fallback is used, inspect HTTP `/ws/info` and XHR POST/OPTIONS separately.

Never use real production user sessions/tokens. When taking screenshots or collecting traces, redact tokens and cookies.

## 18. Common Troubleshooting Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| HTTP handshake 401/302 | No session, cookie blocked by browser, wrong auth chain | Cookies, SameSite/Domain/Path, SecurityFilterChain |
| HTTP handshake 403 from unfamiliar site | Origin policy rejects | `setAllowedOrigins` and actual Origin |
| Browser reports `connect-src` | CSP blocks before sending request | Frontend CSP, `wss://` target |
| HTTP 101 yet not CONNECTED | CONNECT CSRF, principal, or protocol/frames | Native STOMP headers and server messaging logs |
| Token returned on HTTP GET yet CONNECT still misses it | Client didn't pass via `connectHeaders` | Inspect actual STOMP frame |
| CONNECT header is `X-CSRF-TOKEN` yet server expects another name | Custom `CsrfTokenRepository` | Use `csrf.getHeaderName()` from response |
| Token well-formed yet still mismatches | Wrong session, masked/deferred token handler, token rotation | Compare repository/request handler and cookie; test same-session |
| First CONNECT succeeds, repeated reconnects fail | Session/token rotated while client reuses old token | Refresh token in beforeConnect |
| Browser has cookie yet server sees no user | Wrong cookie domain/path, different backend session store, proxy | HTTP auth principal and Spring Session |
| Token fetch returns 401 or redirect | Not logged in, cookie not sent | Authentication and HTTP `/api/csrf` CORS |
| Fetch `/api/csrf` fails CORS | Wrong HTTP CORS Origin/credentials | Specific ACAO, ACAC, `Vary: Origin` |
| Native WS 101 yet frontend hits CORS error fetching token | Two different mechanisms | CORS on GET token, Origin guard on WS |
| STOMP CONNECT from non-browser rejected | Missing CONNECT CSRF/token per policy | Distinguish from HTTP Origin/auth |
| SockJS XHR POST 403 before CONNECT | Transport HTTP CSRF or gateway | XHR transport path, HTTP filter, CORS |
| Disabled HTTP CSRF yet CONNECT still rejected | CONNECT is checked in Messaging | Never disable system-wide; issue right STOMP token |
| STOMP CONNECTED yet SEND returns error | Destination/role or business authorization | `AuthorizationManager<Message<?>>` and handler/service |
| User receives another user's data | Weak subscription ACL/outbound routing | Check object/tenant before broadcast |
| Old socket still receives messages after logout | Connection/subscriptions not revoked | Session lifecycle and revalidation |
| Gateway adds duplicate ACAO on SockJS XHR | Overlapping CORS policies | Designate a single policy emission point |
| Multiple nodes cause token mismatch | Inconsistent session store/affinity | Spring Session/shared store, LB routing |
| Client sends `login:admin` yet stays unauthenticated | Native STOMP login is not default app auth | HTTP principal or CONNECT verifier |
| Debug logs leak token | Logging raw STOMP frames/headers | Redact tokens/cookies/Authorization |
| Native WebFlux lacks CONNECT CSRF | No STOMP broker protocol | Design dedicated Origin/first-message auth |

### 18.1. Troubleshooting by Connection State

~~~mermaid
flowchart TD
    A["No realtime connection"] --> B{"Did HTTP handshake succeed?"}
    B -- "No" --> C["TLS/CSP/Origin/Cookie/HTTP authentication"]
    B -- "Yes" --> D{"Received STOMP CONNECTED?"}
    D -- "No" --> E["Native CSRF header, session, @EnableWebSocketSecurity, interceptor order"]
    D -- "Yes" --> F{"Are SEND/SUBSCRIBE allowed?"}
    F -- "No" --> G["Message matcher, role/destination, business ACL"]
    F -- "Yes yet wrong data" --> H["Object/tenant ownership, outbound routing, lifecycle"]
~~~

Never tweak HTTP `CorsFilter` when the root cause is STOMP CONNECT missing a token. Never loosen CONNECT CSRF when the root cause is a client lacking a session cookie.

## 19. Production Operations: Tokens, Sessions, Proxies, and Resource Limits

### 19.1. Safe Token Management and Logging

- Keep the CSRF token in frontend memory only as needed; never put it in URLs or persist unnecessarily.
- Avoid logging raw STOMP CONNECT frames, `Authorization`, `X-CSRF-TOKEN`, or session cookies.
- Use HTTPS for token-issuing endpoints and WSS for WebSocket over TLS.
- Never cache responses containing tokens on shared CDNs or public proxies.
- In multi-node setups, token repositories and session stores must be consistent, or configure sticky sessions appropriately.
- Track CONNECT error rates by **error category**, without logging actual tokens.

### 19.2. Long-Lived Connections and Changing Permissions

CONNECT CSRF only checks when the client connects to STOMP. After CONNECT, a socket can persist for a long time:

- User logs out or session is invalidated.
- Access token expires.
- Role/tenant membership changes.
- User is locked or object permission is revoked.
- Subscriptions remain active after the user loses authorization.

You need strategies to close connections, cancel subscriptions, and revalidate permissions on SEND/SUBSCRIBE and when broadcasting sensitive messages. **A valid CSRF token at CONNECT does not grant perpetual permission for all subsequent messages.**

### 19.3. Quotas and Abuse Mitigation

Add limits:

- Concurrent WebSocket connections per user/IP.
- STOMP frame/payload size.
- Subscriptions per session.
- SEND/CONNECT/reconnect rates.
- Heartbeats, inactivity timeouts, and send buffers.
- Broker fan-out limits.
- Controlled error messages that do not leak session/token details.

These are controls **beyond CSRF**, yet essential for production realtime systems.

## 20. Implementation Checklist

- [ ] Understand HTTP handshake and STOMP CONNECT are two separate steps.
- [ ] `@EnableWebSocketSecurity` applies to the right Spring STOMP Messaging stack/version.
- [ ] WebSocket endpoint Origin allowlist includes trusted frontends only; no careless wildcards with private sessions.
- [ ] HTTP `/ws` enforces authentication matching the architecture.
- [ ] HTTP `/api/csrf` is implemented by the app and restricts token retrieval to valid users/frontends.
- [ ] Token endpoint returns `headerName` and `token` matching the app's `CsrfTokenRepository`/handler.
- [ ] Token response has a safe cache policy and is never logged.
- [ ] HTTP CORS for `/api/csrf` is configured separately with an explicit ACAO origin when credentialed.
- [ ] STOMP client sends token in a **native CONNECT header**, not in the URL or mistaken for an HTTP GET header.
- [ ] CONNECT with missing token, wrong token, or another session's token is rejected when policy requires it.
- [ ] Valid CONNECT pairs with an authenticated principal; never treat a CSRF token as identity.
- [ ] On reconnect/login/logout/token rotation, the client fetches a token matching the current session.
- [ ] Inbound SEND/SUBSCRIBE are authorized deny-by-default and forbid direct SEND to broker destinations.
- [ ] Services enforce object/tenant ACLs before returning data, ignoring payload `userId`.
- [ ] User destinations and outbound routing never broadcast unauthorized data.
- [ ] SockJS XHR fallbacks, if used, are tested for **HTTP CSRF/CORS** separately from **CONNECT CSRF**.
- [ ] HTTP CSRF is never disabled app-wide just to make SockJS transports work.
- [ ] Browser cookies have appropriate `Secure`/`HttpOnly`/`SameSite`/Domain/Path.
- [ ] CSP `connect-src`, TLS/HSTS, and HTTP firewall are not loosened to mask CSRF errors.
- [ ] Multi-node session/token repository and broker routing are tested.
- [ ] WebFlux native WebSocket is not confused with Servlet STOMP CONNECT security.
- [ ] End-to-end tests confirm **no CONNECTED, no data leaks, and no side effects** when rejected.
- [ ] Logs/metrics omit tokens/session IDs and alert on CONNECT/reconnect failure spikes.

## 21. Applied Questions and Answers

**Scenario 1 — HTTP 101 Succeeded.** The browser sees `101 Switching Protocols`. Can we conclude the STOMP CONNECT CSRF token was verified?

**Answer:** Not yet. HTTP 101 belongs to transport. STOMP CONNECT and the CSRF native header are verified afterward.

**Scenario 2 — Token Fetched Earlier.** The frontend called `GET /api/csrf` successfully, yet STOMP CONNECT omits the token. Will it get CONNECTED?

**Answer:** No, when CONNECT CSRF is enabled and requires a token. The client must put the token in `connectHeaders` so it appears on STOMP CONNECT.

**Scenario 3 — Token in URL.** A developer appends the token to `wss://api.example.com/ws?csrf=...` to skip STOMP native headers. Should they do this?

**Answer:** No. URLs are prone to logging/tracing; Spring Messaging does not by default read query parameters for CONNECT CSRF. Use native headers and supported APIs.

**Scenario 4 — Bob's Token.** Alice opens a socket with Alice's cookie yet sends Bob's token. Is it valid?

**Answer:** No, in a token repository bound to Alice's session/context. Run cross-session tests to prove it.

**Scenario 5 — Right Origin.** The browser is on a trusted frontend with a valid cookie, yet CONNECT lacks a token. Does the Origin allowlist replace CSRF?

**Answer:** No. Origin validation and CONNECT CSRF are two complementary layers.

**Scenario 6 — SameSite=Lax.** A user-controlled subdomain is also same-site with the API. Can Origin/CONNECT CSRF be skipped due to the SameSite cookie?

**Answer:** No. Same-site is not same-origin. Cookies may be sent in a same-site context; a narrow Origin allowlist and CONNECT protection are required.

**Scenario 7 — Bearer Token at CONNECT.** Sending native `Authorization: Bearer ...` automatically authenticates and disables default CSRF?

**Answer:** No. You need a real token verifier/interceptor and an explicit CONNECT CSRF policy matching your framework/threat model.

**Scenario 8 — Socket Connected Before Login.** A user logs in over HTTP after an anonymous WebSocket is already open. Does the socket automatically gain the new principal and new CSRF token?

**Answer:** Do not assume so. Normally you must reconnect or use a custom-designed reauthentication flow.

**Scenario 9 — SockJS POST 403.** Native WebSocket works yet SockJS XHR POST gets 403 before CONNECT. Is this definitely a CONNECT CSRF failure?

**Answer:** No. It could be HTTP CSRF/CORS or auth on the transport POST. Check request path/method to see if it even reached Messaging.

**Scenario 10 — Disabling http.csrf.** A dev turns off HTTP CSRF app-wide to fix a CONNECT error. What is the security result?

**Answer:** Risk of exposing business HTTP POST/PUT endpoints, while CONNECT may still be checked by Spring Messaging. Fix token issuance/delivery and create narrow SockJS exceptions if needed.

**Scenario 11 — Reconnect Error.** Initial CONNECT succeeds, yet after logout/login the client auto-reconnects with the old token and fails. Why?

**Answer:** The token and session changed. Refresh the session-bound token before every CONNECT and handle reconnect/logout appropriately.

**Scenario 12 — CONNECTED Yet Alice Reads Bob's Order.** CSRF works properly yet data still leaks. What is missing?

**Answer:** Object/tenant authorization and subscription/outbound routing. CSRF does not replace resource permission checks.

**Scenario 13 — Client Sends login:admin.** Can the username from the STOMP `login` header replace the HTTP-authenticated principal?

**Answer:** No. Client-declared headers are not application authentication unless verified by a server-side mechanism.

**Scenario 14 — CSRF Endpoint CORS Error.** WebSocket `/ws` allows the right Origin, yet Fetch `/api/csrf` is blocked by browser CORS. Should `/ws`'s `setAllowedOrigins` be changed?

**Answer:** That is not the primary fix. Configure separate HTTP CORS for the token endpoint, along with cookies/authentication and the proper credentials mode.

**Scenario 15 — Native WebFlux.** An app has only WebFlux text/binary `WebSocketHandler` without STOMP. Does adding `@EnableWebSocketSecurity` create CONNECT CSRF automatically?

**Answer:** No. There is no STOMP CONNECT in that native model. Protect HTTP handshake, Origin, and the app's own protocol/messages.

**Scenario 16 — Token Leaked via Debug Log.** The server logs full CONNECT frames to investigate CSRF. Is this good practice?

**Answer:** No. Tokens can leak into logs; log only error names/statuses and non-sensitive metadata, redacting native headers.

**Scenario 17 — Negative Result Insufficient.** A test sees CONNECT rejected yet a notification of Bob's was still sent to Alice during a race. Does it pass?

**Answer:** No. Prove there are no data leaks/side effects, even under asynchronous processing and multiple subscriptions.

---

**Remember:** **STOMP CONNECT CSRF is verified after the HTTP handshake** and requires a **valid token in a native STOMP CONNECT header**, not an HTTP GET Upgrade header. With Spring WebSocket Messaging/`@EnableWebSocketSecurity`, issue the token via a protected HTTP endpoint, pass it via `connectHeaders`, test with the right session, and refresh on reconnect. Keep **Origin allowlist, HTTP authentication, API HTTP CSRF, message authorization, and object/tenant ACLs** as distinct layers. If using SockJS, separate HTTP POST fallback CSRF from CONNECT CSRF; if using WebFlux native WebSocket, design equivalent protection because there is no default STOMP CONNECT.
