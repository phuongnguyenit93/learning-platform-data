# Allowed Origins in WebSocket or SockJS Configuration

## Introduction: Realtime Connections Must Have Their Own Origin Boundary

Suppose a Spring Security application serves real-time order notifications and status updates. The official frontend runs at `https://app.example.com`, the admin frontend is at `https://admin.example.com`, and the WebSocket/STOMP server is exposed at `wss://api.example.com/ws`. Users typically log in with a session cookie. An untrusted site at `https://evil.example.org` can also try opening a channel to that endpoint:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

If the server opens the connection for any website and the browser sends the session cookie, the realtime channel can be used in the wrong context, leading to **Cross-Site WebSocket Hijacking (CSWSH)**. Conversely, allowing only same-origin can prevent a legitimate frontend on another subdomain from connecting.

Spring provides `setAllowedOrigins(...)` and `setAllowedOriginPatterns(...)` to define accepted web origins during the handshake. With SockJS, the policy also affects HTTP/XHR fallback transports and CORS handling. This lesson must distinguish **Origin in the handshake**, **HTTP Fetch CORS**, **authentication**, **CSRF on STOMP CONNECT**, and **SEND/SUBSCRIBE authorization**.

This is part of **WebSocket and STOMP** in `SPRING_SECURITY_HTTP_PROTECTION` — the module covering HTTP and browser protection via CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, Servlet, and Reactive. The content uses Spring WebSocket Messaging examples on Servlet while contrasting native WebSocket in WebFlux. Hostnames under `example.com` are illustrative only.

### Learning Objectives

After this lesson, learners can:

1. Explain Origin as the scheme, host, and port of **the page running the script**, not the URL of the WebSocket server.
2. Configure `setAllowedOrigins` explicitly and evaluate the risks of `setAllowedOriginPatterns`.
3. Understand the impact of the default same-origin configuration and wildcards on native WebSocket.
4. Distinguish native WebSocket from SockJS XHR/iframe fallback, including CORS and HTTP CSRF.
5. Protect the handshake and STOMP CONNECT/SEND/SUBSCRIBE with mechanisms at the proper layers.
6. Test allowed origins, blocked origins, overly broad patterns, non-browser clients, and cookies.
7. Diagnose gateway issues, `X-Frame-Options`, CSP, CSRF, and overlapping security configurations.
8. Contrast Servlet/STOMP solutions with native WebFlux Origin validation.

## 1. Understanding Origin Correctly in a WebSocket Handshake

### 1.1. Same-Origin and Same-Site Are Not the Same

An HTTP(S) web page origin is defined by **scheme + host + port**. Path is not part of the origin.

| First Page | Second Page | Same-Origin? |
| --- | --- | --- |
| `https://app.example.com/a` | `https://app.example.com/b` | Yes |
| `https://app.example.com` | `https://api.example.com` | No: different host |
| `https://app.example.com` | `http://app.example.com` | No: different scheme |
| `https://app.example.com` | `https://app.example.com:8443` | No: different port |
| `https://app.example.com` | `https://app.example.com.evil.example.org` | No: different hostname |
| `http://localhost:5173` | `http://localhost:8080` | No: different port |

**Same-site** is a different concept, usually based on scheme and registrable domain when browsers enforce cookie `SameSite`. The two origins `https://app.example.com` and `https://api.example.com` are typically same-site. A subdomain containing user-controlled content may also be same-site, yet **is not necessarily trustworthy**.

Therefore:

- A `SameSite=Lax` cookie does not by itself prove the Origin is trusted.
- `HttpOnly` prevents JavaScript from reading the cookie, **not the browser from automatically sending the cookie** when eligible.
- An Origin allowlist is still needed if the backend uses session cookies and accepts WebSockets from browsers.
- Authentication and authorization cannot rely on two addresses being same-site.

### 1.2. Which Origin Does the Browser Send?

From `https://app.example.com`:

~~~javascript
const ws = new WebSocket("wss://api.example.com/ws");
~~~

A typical WebSocket handshake over HTTP/1.1:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
Cookie: SESSION=<session-id-if-browser-allows>
~~~

**`Origin: https://app.example.com`** is the frontend's origin, not `wss://api.example.com` and not the `/ws` path. If accepted, the server may return:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <server-generated-value>
~~~

A `101` response only confirms the handshake; it does **not** yet confirm STOMP CONNECT is valid or that the user is allowed to subscribe to any topic. Some modern infrastructures may support WebSocket over HTTP/2 with a different handshake mechanism; the example above describes the common HTTP/1.1 flow.

### 1.3. Browser WebSocket Does Not Perform Fetch CORS Preflight

Comparison:

| Aspect | HTTP Fetch/XHR | Native WebSocket |
| --- | --- | --- |
| Browser API | `fetch(url, options)` | `new WebSocket(url)` |
| Cross-origin | Governed by SOP/CORS when reading responses | Can attempt cross-origin handshake |
| `OPTIONS` preflight | Yes when required by method/headers | **Does not use Fetch CORS preflight** |
| `Access-Control-Allow-Origin` | Browser evaluates ACAO under CORS | **Not a prerequisite for reading WebSocket frames** |
| Where allowlist is enforced | CORS processor and browser | **WebSocket handshake server** |
| After connecting | Many independent HTTP requests | Many messages over one connection |
| Authentication | Per HTTP request/session | Handshake or application protocol/CONNECT |
| Authorization | Endpoint/object checks | Message destination and object permission checks |

Thus enabling `http.cors(...)` for the REST API is **not enough** to stop a browser from an unfamiliar website from opening a native WebSocket. And adding ACAO to the HTTP 101 response is not a substitute for `setAllowedOrigins`.

### 1.4. Origin Is a Page Source Signal, Not an Identity

Browser JavaScript cannot arbitrarily set the `Origin` header for `new WebSocket(...)`. This makes Origin useful for blocking untrusted pages.

However, a non-browser WebSocket client can spoof `Origin`; even a logged-in user on the official frontend can send unauthorized data. Hence Origin **does not prove** principal, role, scope, or ownership.

## 2. The `setAllowedOrigins` API and Spring Defaults

Spring WebSocket Messaging on Servlet lets you register STOMP endpoints via `StompEndpointRegistry`:

~~~java
@Override
public void registerStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/ws")
        .setAllowedOrigins("https://app.example.com");
}
~~~

The value to supply is **the origin of the trusted page**, not the WebSocket target.

### 2.1. Default Same-Origin Policy

Standard Spring WebSocket/SockJS endpoints **restrict to same-origin by default** when no configuration expands cross-origin access. That is a safe starting point, though it can block a valid frontend hosted on another subdomain from connecting to the API.

Example:

~~~text
Frontend page : https://app.example.com
WebSocket URL : wss://api.example.com/ws
Origin header : https://app.example.com
Result        : cross-origin relative to server api.example.com
~~~

If there is a legitimate business need, add the exact origin `https://app.example.com` instead of opening all origins. Verify actual behavior according to your framework version, SockJS options, and proxy layers.

### 2.2. Explicitly Allowing Two Frontends

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins(
        "https://app.example.com",
        "https://admin.example.com"
    );
~~~

This opens **handshake attempts** to those two origins. It does not automatically grant admin privileges to any user on `admin.example.com`, nor does it automatically make `/topic/admin` an allowed subscription.

**Configuration rules:**

- Do not include paths such as `https://app.example.com/dashboard`.
- Do not put `wss://api.example.com/ws` in the allowlist.
- Evaluate scheme and port separately; an HTTP dev origin must not implicitly become a production origin.
- Audit which origins are controlled by the development team and which contain third-party/user-controlled content.
- Also check `null` Origin or missing Origin per the application's browser/non-browser policy.

### 2.3. Wildcards Expand the Trust Boundary

Anti-example for an API with session cookies:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins("*");
~~~

A policy allowing every origin to open a handshake can give an untrusted page an opportunity to use the browser-attached session and communicate bidirectionally with the server. **Native WebSocket is not saved by Fetch's wildcard ACAO constraints.**

Do not use wildcards to work around cookie, CSP, or gateway issues. If a realtime API genuinely serves anonymous/public clients, specifically evaluate resource limits, read/write permissions, and the consequences of any origin sending/receiving frames.

## 3. `setAllowedOriginPatterns`: Flexible Yet Easy to Over-Broaden

In Spring versions supporting this API, patterns can be registered:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOriginPatterns(
        "https://*.trusted-ui.example.com"
    );
~~~

It is helpful when **the entire frontend namespace** is under trusted control. However, a pattern does not automatically guarantee:

- Every subdomain is operated by the same team.
- Preview deployments prevent users from publishing arbitrary JavaScript.
- There is no subdomain takeover via stale CNAME/DNS records.
- There is no tenant/user-content hosting.
- There are no weakly configured staging/dev domains.
- Every site matching the pattern has the same trust level as the production app.

### 3.1. Comparing Ways to Grant Access

| Configuration Approach | Benefits | Risks |
| --- | --- | --- |
| No cross-origin opened | Restricts page sources by default | Legitimate cross-origin frontends cannot connect |
| `setAllowedOrigins("https://app.example.com")` | Clear, easy to audit | Must be updated if frontend host changes |
| Multiple explicit origins | Supports app and admin | Each added origin widens the trust scope |
| `setAllowedOriginPatterns("https://*.trusted-ui.example.com")` | Supports many frontends in a namespace | One insecure subdomain can open a CSWSH path |
| `setAllowedOrigins("*")` | Minimal config | Any site can attempt handshake; very dangerous with cookies |
| Custom validation | Dynamic per-domain policy | Error-prone due to prefixes/host spoofing/canonicalization |

### 3.2. Avoid Matching with startsWith/contains

The two hand-written checks below are easily bypassed by spoofed hostnames:

~~~java
// UNSAFE:
boolean allowed = origin.startsWith("https://app.example.com");

// UNSAFE:
boolean allowed2 = origin.contains("example.com");
~~~

For example, `https://app.example.com.evil.example.org` is not the official frontend. Use Spring's standard allowlist API, constrained patterns, and negative tests: different scheme, different port, spoofed suffix, and `Origin: null`.

### 3.3. Comparing `setAllowedOriginPatterns` with HTTP CORS Patterns

Both HTTP CORS and WebSocket endpoints have origins/patterns concepts, yet **they apply to two separate processing pipelines**.

- `CorsConfiguration#setAllowedOriginPatterns` governs when HTTP responses need CORS.
- `StompEndpointRegistry#addEndpoint(...).setAllowedOriginPatterns(...)` governs origins of the WebSocket/SockJS endpoint.
- Do not assume an MVC `WebMvcConfigurer#addCorsMappings` configuration automatically replaces the WebSocket policy.
- Do not treat an HTTP API's `Access-Control-Allow-Credentials: true` as a condition for native WebSocket frames.

If sharing the same frontend allowlist, maintain unified governance over **policy data**, while ensuring each stack enforces its own boundary.

## 4. Complete Configuration for Servlet STOMP-over-WebSocket

Example Spring WebSocket Message Broker allowing only two frontends:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class SecureStompEndpointConfiguration
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
            .setAllowedOrigins(
                "https://app.example.com",
                "https://admin.example.com"
            );
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

**Distinguishing responsibilities:**

1. `addEndpoint("/ws")` creates the entry point for HTTP WebSocket handshakes.
2. `setAllowedOrigins(...)` restricts browser page origins permitted to open a channel.
3. `/app` routes client SENDs to the matching `@MessageMapping` handlers.
4. `/topic`/`/queue` are broker destinations; **they do not apply authorization automatically**.
5. `/user` supports user destinations; the server still must route to the right principal and verify object ownership.

The code above is **not a complete security configuration**: it neither authenticates sessions nor authorizes STOMP frames. The following sections are needed.

### 4.1. Separating Endpoints by Trust Level

You can declare two endpoints with independent origins:

~~~java
@Override
public void registerStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/ws/app")
        .setAllowedOrigins("https://app.example.com");

    registry.addEndpoint("/ws/admin")
        .setAllowedOrigins("https://admin.example.com");
}
~~~

However, an endpoint URL **is not a role**: a regular user can know or call `/ws/admin` if auth does not block them. When multiple endpoints share a broker, separate message authorization and role/tenant checks are required; HTTP security chains must match the exact handshake paths.

## 5. SockJS: Same Origin Policy, Multiple Transports

SockJS gives the frontend a WebSocket-like interface and can select a fallback when native WebSocket is blocked/unavailable.

Enabling SockJS on an endpoint:

~~~java
@Override
public void registerStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/ws")
        .setAllowedOrigins("https://app.example.com")
        .withSockJS();
}
~~~

**This is an alternative to a native-only endpoint**; do not register two endpoints on the same path arbitrarily.

### 5.1. SockJS Can Use HTTP Requests

A SockJS session can hit URLs structured like (depending on transport/version):

~~~text
GET  /ws/info
GET  /ws/<server-id>/<session-id>/websocket
POST /ws/<server-id>/<session-id>/xhr_send
GET  /ws/<server-id>/<session-id>/xhr_streaming
GET  /ws/<server-id>/<session-id>/xhr
...
~~~

When using native WebSocket transport, the browser performs a WebSocket handshake. When using **XHR streaming/polling**, the browser executes **HTTP requests**, so you must also account for:

- CORS and `Access-Control-Allow-Origin` on HTTP responses.
- Preflight OPTIONS if required by method/request headers.
- `Access-Control-Allow-Credentials` if the transport uses cookies in the appropriate credentials mode.
- HTTP CSRF protection on POST transport paths.
- Cookie/SameSite, HTTP authentication, and gateway forwarding.
- HTTP security headers affecting iframe/script-based legacy transports.

### 5.2. Origin Restrictions Can Limit Some Fallback Transports

Some legacy transports cannot reliably verify Origin restrictions. Therefore, when Spring SockJS allows only **same-origin** or a **specific set of origins**, the framework may disable transports that cannot satisfy that policy, such as iframe-based transports in certain configurations/versions.

This means changing `setAllowedOrigins` can change the **transport matrix**, not just the HTTP handshake status. Do not conclude that a legacy browser can use all fallbacks after setting an allowlist.

Identify which browser/SockJS clients truly need support and check the corresponding Spring/SockJS version documentation. Never open `*` just to preserve a legacy fallback when doing so breaks the trust boundary.

### 5.3. SockJS HTTP Fallback Uses CORS, Native WebSocket Does Not

For example, a cross-origin SockJS `GET /ws/info` may receive an HTTP response with appropriate CORS headers:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

With another XHR fallback, if the request requires preflight, the browser might send:

~~~http
OPTIONS /ws/123/session1/xhr_send HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

The URL here illustrates only the transport path; use an **existing** SockJS session/route for real testing. Valid responses depend on the SockJS server and gateway policies.

**Key difference:** ACAO/ACAC here apply to the **HTTP fallback transport**. They are not a mechanism native WebSocket requires browsers to check before exchanging frames.

### 5.4. CORS Headers Can Be Processed Twice

An application might simultaneously declare:

- An Origin policy on the STOMP/SockJS endpoint.
- Spring MVC CORS mappings.
- `HttpSecurity.cors(...)` or a standalone Servlet `CorsFilter`.
- CORS rules at the reverse proxy/CDN/API gateway.

Spring SockJS can add the necessary CORS headers for HTTP transports, and has logic to avoid adding duplicates when headers are already present. Yet if multiple layers emit conflicting policies, the final response may be wrong or contain **multiple ACAO values**, causing the browser to reject it.

The solution is not “the more CORS filters, the safer.” Determine which layer is responsible for `/ws/**` and align the policy/gateway, especially for 401/403 and OPTIONS responses.

## 6. SockJS HTTP Transport CSRF and STOMP CONNECT CSRF Are Two Different Issues

### 6.1. An XHR POST Can Hit HTTP CSRF

SockJS fallback can issue an HTTP POST to `/ws/.../xhr_send`. If Spring Security HTTP CSRF protection applies to this request and lacks an HTTP CSRF token, the response may be 403 even though native WebSocket works.

The wrong reaction is turning off all CSRF:

~~~java
// Anti-example: DO NOT use as a blanket fix for SockJS.
http.csrf(csrf -> csrf.disable());
~~~

If the transport genuinely requires an exception, scope it to **the exact controlled group of SockJS HTTP URLs**, keeping CSRF for other business POST/PUT endpoints and continuing to protect STOMP CONNECT. Any exception design must test the real security matcher rather than assuming all `/ws/**` requests are safe across every application.

### 6.2. STOMP CONNECT Happens After Transport

Once a WebSocket/SockJS transport channel exists, the STOMP client sends a frame:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<csrf-token>

^@
~~~

This is a **STOMP native header**, not an HTTP header on GET Upgrade or XHR POST. When Spring Security WebSocket Messaging requires CSRF on inbound CONNECT, the token must bind to a valid authenticated session/context.

Do not confuse:

1. HTTP CSRF on SockJS fallback POST requests.
2. The CSRF token of STOMP CONNECT inside the transport.
3. CSRF on independent HTTP REST APIs.

An HTTP exception for SockJS transport **must not** turn into disabling protection for CONNECT or REST APIs.

### 6.3. Iframe Fallback and Security Headers

Some legacy SockJS iframe-based transports are affected by:

~~~http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
~~~

These are anti-framing/clickjacking defenses. If a legacy browser cannot use the iframe transport because of this policy, do not relax `X-Frame-Options`/CSP across the **entire application**. Verify which transport is truly needed, and if it must be supported, design narrow boundaries/defenses fitting your version and browsers.

`X-Frame-Options: SAMEORIGIN` does not mean allowing iframes from every origin listed in WebSocket `setAllowedOrigins`. HTTP framing policy and WebSocket Origin policy are two separate boundaries.

## 7. Cookies, SameSite, and CSWSH

### 7.1. Browser WebSocket Has No `credentials: "include"` Option

Fetch can use:

~~~javascript
fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

Yet the browser WebSocket constructor has no `credentials` object or arbitrary `headers` like Fetch:

~~~javascript
// NOT valid standard WebSocket API syntax:
new WebSocket("wss://api.example.com/ws", {
  credentials: "include",
  headers: { Authorization: "Bearer <token>" }
});
~~~

Handshake cookies are managed by the browser according to Domain/Path, `Secure`, `SameSite`, and browser policies. When a cookie is absent, do not try to fix it with a nonexistent WebSocket option.

### 7.2. SameSite Does Not Replace Origin Allowlist

Example cookie:

~~~http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `HttpOnly` prevents JavaScript from reading the cookie directly, not the browser from sending the cookie.
- `Secure` helps restrict sending cookies to encrypted connections.
- `SameSite=Lax` mitigates some cross-site requests, yet `https://app.example.com` and `https://api.example.com` are usually same-site.
- A user-controlled site at `https://usercontent.example.com` can also be same-site with the API, despite being untrusted.
- Cross-site cookies may be blocked by the browser even when server allowed origins are configured properly.

**Do not treat a same-site subdomain as a trusted origin by default.** In particular, `setAllowedOriginPatterns("https://*.example.com")` easily over-expands if the namespace contains user content or preview apps.

### 7.3. Cross-Site WebSocket Hijacking

An untrusted site can try:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");

socket.onopen = () => {
  // Unfamiliar page tries to exchange messages if the server accepts the handshake.
};
~~~

If the browser sends the victim's cookie, the server allows any origin, and the message layer is unchecked, the attacker can abuse the connection to access realtime data.

To block in depth across layers:

1. Narrow Origin allowlist right at the handshake.
2. Clear HTTP authentication or token verification.
3. Valid CSRF token in STOMP CONNECT when required by Spring Security.
4. MESSAGE/SUBSCRIBE authorization by principal and destination.
5. Object/tenant checks before reading/writing/broadcasting data.
6. Logout/revocation, message rate limits, and connection quotas.

## 8. Spring Security HTTP Handshake: Authentication Is a Separate Boundary

A Servlet `SecurityFilterChain` can require authentication for the WebSocket endpoint:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class RealtimeHandshakeSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

- HTTP auth checks **principal/session** at the handshake.
- WebSocket allowed origins checks **page source**.
- Message security checks **destination and action** after the handshake.
- Business services check **role, object ownership, tenant**.

`authenticated()` on `/ws` **does not** automatically authorize STOMP messages. It can also block an architecture intending to authenticate bearer tokens **only at STOMP CONNECT**, because no principal exists yet at the HTTP handshake. If using CONNECT-tokens, design handshake/CONNECT and interceptors consistently rather than opening all endpoints unconditionally.

### 8.1. Origin Is Not a Role

Anti-example:

~~~java
// WRONG: A valid Origin does not grant administrative privileges.
if ("https://admin.example.com".equals(origin)) {
    grantRole("ADMIN");
}
~~~

Non-browser clients can spoof Origin, and a user on the admin frontend might still lack an admin role. All roles must come from server-side authentication/authorization.

## 9. Spring Security Messaging: Do Not Stop at HTTP 101

With STOMP on Spring WebSocket Message Broker, `@EnableWebSocketSecurity` and `AuthorizationManager<Message<?>>` allow controlling inbound messages:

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
class RealtimeMessageSecurity {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            .nullDestMatcher().authenticated()
            .simpSubscribeDestMatchers("/app/**").denyAll()
            .simpSubscribeDestMatchers(
                "/user/queue/updates",
                "/topic/public"
            ).authenticated()
            .simpDestMatchers("/app/commands.submit")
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

Reading the policy top-to-bottom:

- CONNECT and destinationless messages can require a principal from HTTP/CONNECT authentication.
- Clients cannot subscribe to application destinations `/app/**`.
- Only a few user/broker destinations may be subscribed to.
- Only SEND to the approved application command is allowed.
- Direct SENDs to `/topic/**` cannot freely enter the broker.
- Any message not explicitly permitted is denied.

**Note:** Spring Security Messaging focuses on protecting the client inbound channel. Do not rely on the assumption that the same ACL automatically checks all outbound broker messages. When the server broadcasts data, business logic must choose the right user/topic and corresponding permissions.

### 9.1. CSRF on STOMP CONNECT

When using Spring Security WebSocket Messaging with CONNECT protection required, the STOMP client must send a valid token in a **native header**:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<valid-token>

^@
~~~

`^@` represents the NUL byte terminating a STOMP frame. This STOMP header **is not** an HTTP header of `GET /ws`.

If the frontend needs to fetch the token from a cross-origin HTTP API, the application can expose an `/api/csrf` endpoint over HTTPS requiring a principal and separate HTTP CORS for trusted origins. Token generation/reading must be compatible with the `CsrfTokenRepository`, deferred/masked tokens, and session lifecycle in use. Do not assume the framework provides `/api/csrf` out of the box.

### 9.2. SockJS + STOMP Client Example

~~~javascript
import SockJS from "sockjs-client";
import { Client } from "@stomp/stompjs";

async function connectRealtime() {
  const response = await fetch(
    "https://api.example.com/api/csrf",
    { credentials: "include" }
  );
  if (!response.ok) {
    throw new Error("Failed to fetch CSRF token");
  }

  const { token, headerName } = await response.json();

  const client = new Client({
    webSocketFactory: () =>
      new SockJS("https://api.example.com/ws"),
    connectHeaders: {
      [headerName]: token
    },
    reconnectDelay: 3000,
    onConnect: () => {
      client.subscribe("/user/queue/updates", frame => {
        console.log("Realtime:", frame.body);
      });
    },
    onStompError: frame => {
      console.error("STOMP ERROR:", frame.headers.message);
    }
  });

  client.activate();
  return client;
}
~~~

**Use the right URL type:** the SockJS client uses `https://api.example.com/ws`, whereas native WebSocket uses `wss://api.example.com/ws`. `connectHeaders` are STOMP headers **inside the transport**; they do not automatically add HTTP `Authorization` or `X-CSRF-TOKEN` to the browser WebSocket handshake. The example assumes an application-implemented HTTP CSRF token endpoint and a valid session cookie.

### 9.3. Object-Level Authorization

Suppose Alice has role USER and is allowed to SEND to `/app/commands.submit`, yet the payload requests Bob's order. Role USER and the app origin are both valid; the service must still reject:

~~~java
// Business pseudocode:
Order order = orderRepository.findById(command.orderId())
    .orElseThrow(NotFoundException::new);

if (!order.belongsTo(authenticatedPrincipal)) {
    throw new AccessDeniedException("Forbidden");
}

publishToAuthorizedUser(authenticatedPrincipal, order);
~~~

A `SUBSCRIBE /topic/orders/2002` can also leak data if only authenticated status is checked without checking who owns order 2002. Destination/object authorization and server routing are **separate** requirements from the Origin allowlist.

## 10. WebFlux Native WebSocket: Applying the Same Principles via Different APIs

`setAllowedOrigins(...)` on `StompEndpointRegistry` is an API of Spring WebSocket Message Broker, typically used with the Servlet stack. **WebFlux native** apps have `WebSocketHandler`/`WebSocketSession` and do not inherently carry the same STOMP broker and message security as Servlet.

With WebFlux:

- `ServerHttpSecurity` protects the HTTP handshake route.
- Origin must be checked at the handshake via an appropriate adapter/handler/WebFilter.
- `CorsWebFilter` handles HTTP CORS on applicable requests; it **does not authorize individual WebSocket messages**.
- Services validate the content and permissions of **every message**.
- If actually using a Reactive STOMP solution, verify the APIs and security of that specific solution.

### 10.1. Reactive HTTP Security

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHandshakeSecurity {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

This rule requires authentication at the **HTTP handshake**, without yet checking Origin/messages.

### 10.2. Sample WebFilter Origin Guard

~~~java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.WebFilter;

@Configuration
class ReactiveOriginGuard {

    private static final Set<String> ALLOWED =
        Set.of("https://app.example.com");

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter websocketOriginGuard() {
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

This is an illustrative policy for a browser-facing route, **deliberately rejecting missing Origin as well**. If non-browser clients are allowed, design separate authentication and Origin policies for them. In a real app, verify handshake detection, path rewriting, canonicalization, and WebFilter ordering.

### 10.3. Message Validation in the Handler

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeCommandService {
    Mono<Void> validateAndAuthorize(
        Principal principal,
        String payload
    );
}

class SecureReactiveSocketHandler {

    static WebSocketHandler create(RealtimeCommandService service) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(message ->
                        service.validateAndAuthorize(
                            principal, message.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

`RealtimeCommandService` must parse input, enforce size/rate limits, verify principal and object/tenant ACLs, and emit responses only to authorized sessions. The example does not yet include handler registration, `session.send(...)`, or backpressure policies.

## 11. Test Matrix for Origins and Transports

### 11.1. Origin Handshake Tests

| Case | Origin | Authentication | Expectation |
| --- | --- | --- | --- |
| W1 | `https://app.example.com` | Valid | Allowed if all policies are satisfied |
| W2 | `https://admin.example.com` | Valid | Allowed only if in endpoint allowlist |
| W3 | `https://evil.example.org` | Valid | Rejected |
| W4 | `http://app.example.com` | Valid | Rejected due to different scheme |
| W5 | `https://app.example.com:8443` | Valid | Rejected if port not listed |
| W6 | `https://app.example.com.evil.example.org` | Valid | Spoofed hostname rejected |
| W7 | `null` | Valid | Do not allow opaque origin by default |
| W8 | Valid origin | No session/token | Rejected by authentication |
| W9 | Non-browser spoofing valid Origin | No auth | Still rejected by authentication |
| W10 | Missing Origin on non-browser request | Has auth | Follows designed policy; never infer role from Origin |

**Important:** to reliably test **Origin validation**, test an unfamiliar origin with a **valid test session**. If cookies are missing and HTTP authentication returns 401, you have not yet proven the WebSocket allowlist works.

### 11.2. SockJS Transport Tests

| Transport | Request Type | What to Check |
| --- | --- | --- |
| Native WebSocket | GET Upgrade or equivalent WebSocket handshake | Origin, HTTP auth, TLS/proxy |
| SockJS WebSocket transport | WS handshake on SockJS URL | Origin, cookie, message security |
| XHR streaming/polling | HTTP GET/POST | CORS, preflight when applicable, HTTP CSRF, cookies |
| Legacy iframe/script transports | Iframe/script + HTTP | Transport availability, X-Frame-Options/CSP, origin policy |
| STOMP over any transport | CONNECT/SEND/SUBSCRIBE frames | CSRF CONNECT, destination/object ACL |

### 11.3. Security Invariants to Test

- Untrusted origins **must not** open a browser channel authorized to read data.
- Cross-origin SockJS preflight/XHR must not receive wrong ACAO or wildcard credentials.
- HTTP 101 does not mean STOMP CONNECT succeeded.
- Valid CONNECT does not allow subscribing to an admin topic.
- Clients cannot SEND directly to broker destinations.
- User A cannot listen to User B's data.
- Session/logout/role revocation takes effect per design even when the connection is already open.

## 12. Browser Testing from Two Origins

Create two test pages on domains owned by the organization:

- `https://app.example.com/ws-test.html` — allowed origin.
- `https://evil.example.org/ws-test.html` — disallowed origin.

Same code:

~~~html
<button id="connect">Open WebSocket</button>
<pre id="out"></pre>

<script>
  document.querySelector("#connect")
    .addEventListener("click", () => {
      const out = document.querySelector("#out");
      const socket = new WebSocket("wss://api.example.com/ws");

      socket.onopen = () => {
        out.textContent += "Opened\n";
      };
      socket.onerror = () => {
        out.textContent += "Connection error\n";
      };
      socket.onclose = (event) => {
        out.textContent += "Closed: " + event.code + "\n";
      };
      socket.onmessage = (event) => {
        out.textContent += "Message: " + event.data + "\n";
      };
    });
</script>
~~~

This code tests the **native handshake** without sending STOMP CONNECT. The socket may open and close because the server expects CONNECT and the client sends none. To test end-to-end STOMP, use the `@stomp/stompjs` client with the appropriate token.

### 12.1. Inspecting DevTools

1. Did the browser issue the WebSocket request or did CSP `connect-src` block it first?
2. What is the `Origin` header? Does it match scheme, host, and port?
3. Did the HTTP handshake get 101, 401, 403, or a TLS/proxy error?
4. Is Cookie present on the request if session-based auth requires it?
5. If 101 was returned, does the Frames/Messages tab show STOMP `CONNECT`, `CONNECTED`, `ERROR`?
6. With SockJS, which transport was selected? Are there `/ws/info`, XHR requests, and OPTIONS preflights?
7. Does any private data appear in an unauthorized origin/session/subscription?

Never use real user sessions or production data when testing untrusted origins.

## 13. Curl, Non-Browser WebSocket, and Testing Limitations

### 13.1. Curl Checks Part of the Handshake

~~~bash
curl -i --http1.1 "https://api.example.com/ws" \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://evil.example.org"
~~~

This command **is not** a full STOMP/WebSocket client. Without a session, 401 can happen before the Origin check. If the gateway/handshake sees an invalid request, the server may also return 400/403. Do not treat HTTP 101 as proof of message authorization.

On older Windows PowerShell, use `curl.exe` to avoid the `curl` alias.

### 13.2. Checking the SockJS Info Endpoint

If the endpoint enables SockJS:

~~~bash
curl -i "https://api.example.com/ws/info" \
  -H "Origin: https://app.example.com"
~~~

And an unfamiliar origin:

~~~bash
curl -i "https://api.example.com/ws/info" \
  -H "Origin: https://evil.example.org"
~~~

Results are affected by HTTP authentication, the SockJS service, and the gateway. Inspect both the status **and CORS response headers**. An unauthenticated `/ws/info` request may return 401 because Security blocks it, which does not prove the Origin policy right or wrong.

When debugging XHR POST, use an **existing session/transport URL** chosen by the SockJS client rather than fabricating a URL and mistaking 404 for a CORS result.

### 13.3. Non-Browser Client Spoofing Origin

A specialized WebSocket tool can set any Origin. Try:

- Valid app Origin, **no authentication** → must be rejected by auth.
- Evil Origin, valid test session → must be rejected by Origin policy.
- App Origin, valid auth, CONNECT missing CSRF → rejected by STOMP security if required.
- App Origin, valid CONNECT, SEND to `/topic/admin` → blocked.
- App Origin, Alice attempts Bob's subscription or object ID → Bob's data not broadcast.

This proves Origin **is not being used in place of authentication**.

## 14. Spring Integration Testing Plan

For Servlet/STOMP, use a real test server and a WebSocket/STOMP client such as `WebSocketStompClient` paired with `StandardWebSocketClient`. Scenarios need at least:

~~~text
Given:
  - Spring Boot test server running on a random port.
  - Authenticated test account with a valid session.
  - /ws endpoint configured with setAllowedOrigins.
  - Valid CSRF token for the same session.

Positive tests:
  A) Handshake from Origin https://app.example.com is accepted.
  B) STOMP CONNECT with correct token returns CONNECTED.
  C) SUBSCRIBE and SEND with right destination/ownership receive expected messages.

Negative tests:
  D) Same session, Origin https://evil.example.org has handshake blocked.
  E) Origin with wrong scheme/port, spoofed hostname, null Origin are rejected.
  F) CONNECT missing/wrong CSRF token is rejected.
  G) Client SEND directly to /topic/** or unauthorized SUBSCRIBE to private topic fails.
  H) User Alice never receives Bob's object data.
  I) After logout/role revocation, old session stops receiving unauthorized data.
~~~

This is a **test design**, not yet run in a project. Real test code must handle handshake headers, cookies/sessions, timeouts, asynchronous STOMP frames, ERRORs, and connection closes.

### 14.1. Do Not Use MockMvc as a Full WebSocket Test

`MockMvc` is very useful for HTTP authentication, CSRF endpoints, and request matchers, yet a `GET /ws` through MockMvc does not substitute for a real WebSocket upgrade connection and STOMP frame flow. You must have integration tests through a WebSocket client or browser.

### 14.2. Separating Origin Tests from Authentication Tests

If an evil-Origin request without a cookie returns 401, you cannot conclude the Origin policy blocked evil; auth may have rejected it first. Use **the same valid session** for allowed and forbidden origins, then compare handshake outcomes. Next, test a request with a valid Origin but missing session to verify authentication independently.

### 14.3. Testing the SockJS Fallbacks Actually Supported

A SockJS test using only the WebSocket transport does not prove XHR streaming/polling works. In supported browsers and an appropriate test harness, test the transports the application requires, observing CORS/preflight, cookies, HTTP CSRF, STOMP CONNECT, and received data. Do not force legacy iframe support via wildcards if the risk outweighs the benefit.

## 15. Error and Remediation Table

| Symptom | Possible Cause | Diagnostic Approach |
| --- | --- | --- |
| REST Fetch has proper CORS yet WebSocket from unfamiliar origin opens | Missing WebSocket Origin policy | Check `setAllowedOrigins` |
| App origin rejected | App and API are cross-origin, not yet declared properly | Add exact HTTP(S) frontend Origin |
| Using `wss://api.example.com` in allowlist | Confusing server URL with frontend origin | Inspect `Origin` header from browser |
| Lookalike spoofed host accepted | Custom validator using faulty prefix/contains | Test lookalike hostname, use standard allowlist |
| Cookie does not reach WS handshake | SameSite, Secure, Domain/Path, or browser policy | DevTools request Cookie, session |
| Handshake 401 | Missing/invalid HTTP authentication | Check SecurityFilterChain and principal |
| Handshake 403 | Disallowed Origin, proxy/security block, or malformed request | Compare Origin, logs, and responding layer |
| HTTP 101 yet CONNECT blocked | Missing/wrong CSRF token in STOMP CONNECT | Check STOMP native headers and session |
| CONNECTED yet SEND/SUBSCRIBE fails | Inbound authorization | Check type/destination rules |
| User receives another user's data | Missing object/tenant ACL or misrouting | Test that data is not broadcast, not just status |
| Native WebSocket works, SockJS XHR fails | CORS/HTTP CSRF/transport policy | Inspect `/info`, XHR/OPTIONS, and response headers |
| Iframe fallback blocked | X-Frame-Options/CSP or disabled transport | Verify legacy need; do not widen globally |
| Browser reports CSP `connect-src` | Frontend blocks connection | Allow exact trusted `https://`/`wss://` targets |
| HTTPS page opening `ws://` fails | TLS/mixed content | Use `wss://` |
| Gateway 400/426 before Spring | Proxy does not support Upgrade/routing | Check Upgrade/Connection/TLS |
| Duplicated ACAO on SockJS HTTP | Multiple CORS filters/gateway adding headers | Unify policy and emission point |
| `setAllowedOriginPatterns("https://*.example.com")` lets user-content slip through | Namespace too broad | Audit subdomains and narrow pattern |
| Non-browser spoofs Origin and fetches data | Origin used instead of auth/ACL | Verify token/session, enforce object authorization |
| Logged out yet WS keeps receiving messages | Connection/subscription not revoked | Close or revalidate |
| XHR POST returns CSRF 403 | HTTP CSRF applies to SockJS transport | Design narrow exception, preserve CONNECT CSRF |

## 16. Pre-Production Checklist

- [ ] WebSocket/STOMP endpoint Origin allowlist is explicitly declared.
- [ ] Origin values are frontend `https://...`, not `wss://...` URLs.
- [ ] Scheme/host/port are matched accurately without arbitrary prefix checks.
- [ ] No wildcards on endpoints carrying private data or session cookies without special rationale/controls.
- [ ] All subdomains matching patterns belong to the same trust scope; subdomain takeover/user-content assessed.
- [ ] Tested valid origin, unfamiliar origin, different scheme/port, spoofed hostname, and `null`.
- [ ] HTTP handshake authentication does not rely on Origin; sessions/tokens are verified.
- [ ] Native WebSocket and SockJS HTTP fallbacks are tested separately.
- [ ] SockJS XHR has proper CORS/preflight/credentials response headers without duplicate ACAO.
- [ ] SockJS HTTP transport CSRF is handled with narrow scope without disabling all CSRF.
- [ ] STOMP CONNECT carries the proper token when Spring Security Messaging requires it.
- [ ] Inbound SEND/SUBSCRIBE are deny by default and prevent clients from publishing directly to broker destinations.
- [ ] Object/tenant ACLs are checked before broadcasting data.
- [ ] Browser cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, Domain/Path.
- [ ] CSP `connect-src` allows exact HTTP/WSS APIs; TLS/HSTS/proxy are not carelessly relaxed.
- [ ] Legacy iframe fallbacks do not force opening X-Frame-Options/CSP system-wide.
- [ ] Strategy exists for expiring/revoking connections, sessions, and subscriptions.
- [ ] Limits set on payload size, SEND rate, subscriptions, and idle timeouts.
- [ ] Tested non-browser clients spoofing Origin cannot bypass auth/authorization.
- [ ] Negative tests verify no side effects or data leaks occur, not just HTTP 403.

## 17. Applied Questions and Answers

**Scenario 1.** Frontend is at `https://app.example.com`, WebSocket URL `wss://api.example.com/ws`. What value should `setAllowedOrigins` be set to?

**Answer:** `https://app.example.com`, which is the Origin of the page running JavaScript; not the WSS server URL.

**Scenario 2.** Spring REST API has proper `http.cors(...)`. WebSocket from `evil.example.org` still opens. Is this a contradiction?

**Answer:** No. Native WebSocket does not use Fetch CORS preflight/ACAO; Origin must be checked at the WebSocket handshake.

**Scenario 3.** A team uses `setAllowedOrigins("*")` on a system with session cookies and personal data to “avoid CORS errors.” What is the risk?

**Answer:** Untrusted sites can open WebSockets using the session cookie if sent by the browser, leading to CSWSH when message security is weak. Use a specific allowlist.

**Scenario 4.** Using `setAllowedOriginPatterns("https://*.example.com")` when the organization has user-created subdomains. Is it safe?

**Answer:** It cannot be considered safe by default. The pattern can match untrusted sites; narrow the namespace or use a verified allowlist.

**Scenario 5.** Native WebSocket works yet SockJS XHR returns an ACAO mismatch. What needs checking?

**Answer:** HTTP fallback transport CORS, headers generated by SockJS/Security/gateway, and the actual Origin. Native WebSocket does not require ACAO under the same mechanism.

**Scenario 6.** SockJS XHR POST gets 403 from HTTP CSRF. Should CSRF be disabled system-wide?

**Answer:** No. If a transport exception is needed, scope it to exact URLs, keep HTTP CSRF for business APIs, and keep STOMP CONNECT protection.

**Scenario 7.** A legacy browser reports the SockJS iframe is blocked by `X-Frame-Options: DENY`. Should framing be opened for the whole app?

**Answer:** No. Confirm whether the iframe transport is still needed; evaluate modern transports and narrow safe exceptions if truly mandatory.

**Scenario 8.** A non-browser WebSocket client spoofs `Origin: https://admin.example.com`. Should it receive admin privileges?

**Answer:** No. Origin does not authenticate identity; verify principal and roles/ACLs server-side.

**Scenario 9.** HTTP handshake returns 101, yet STOMP CONNECT is rejected. Why?

**Answer:** 101 only confirms the WebSocket transport. STOMP CONNECT also has its own CSRF token and principal/message security.

**Scenario 10.** Origin is valid and STOMP CONNECT is valid, yet Alice SUBSCRIBEs to Bob's topic. What must block it?

**Answer:** Message authorization and business/object ACLs must check SUBSCRIBE/ownership/tenant; Origin does not authorize data.

**Scenario 11.** App Origin is right yet the handshake has no cookie. Can `credentials: "include"` be added to `new WebSocket`?

**Answer:** No. Browser WebSocket does not support that option. Inspect cookie attributes and the authentication architecture.

**Scenario 12.** A WebFlux native WebSocket app uses `ServerHttpSecurity.pathMatchers("/ws").authenticated()`. Does that automatically protect Origin and every message?

**Answer:** No. An Origin guard at the handshake and per-message checks in the handler/service by principal and data permissions are required.

---

**Remember:** `setAllowedOrigins(...)` restricts **which browser page sources** Spring WebSocket accepts at the handshake; `setAllowedOriginPatterns(...)` is more flexible yet can widen the trust boundary. With SockJS, the policy also affects HTTP/XHR fallbacks and transport availability, so check CORS, HTTP CSRF, and security headers alongside native WebSocket. **Allowed origin is not authentication, HTTP 101 is not STOMP authorization, and REST CORS does not automatically protect WebSocket.** Combine an exact allowlist, sessions/tokens, STOMP CONNECT CSRF, inbound message ACLs, business ownership, CSP, TLS, and tests from both browsers and non-browser clients.
