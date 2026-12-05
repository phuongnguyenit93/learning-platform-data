# HTTP-Layer CSRF Exemptions for Transports Within Compensating Protection Scope

## 1. Context: Why Does a SockJS POST Get 403 Even Though the App Isn't Sending an HTTP Business Command?

An order-management website uses Spring Security with session-cookie login, Spring WebSocket Message Broker with STOMP, and SockJS to support environments where native WebSocket does not work. A browser at `https://app.example.com` is logged in and opens the SockJS endpoint `/ws`. When SockJS selects the XHR fallback, DevTools records:

~~~http
POST /ws/173/abcXYZ/xhr_send HTTP/1.1
Host: app.example.com
Cookie: SESSION=<session-id>
Content-Type: text/plain;charset=UTF-8

["<encoded-STOMP-frame>"]
~~~

Response:

~~~http
HTTP/1.1 403 Forbidden
~~~

The cause may not be an unauthorized `STOMP SEND` command. **Spring Security's Servlet `CsrfFilter` checks the HTTP POST** before the request enters SockJS infrastructure. Some SockJS transports do not attach an HTTP CSRF token to the POST request the way standard REST apps do; the token is sent by the STOMP client inside the **STOMP `CONNECT` frame**.

Some teams reach for a “quick fix”:

~~~java
// DO NOT use this to fix a SockJS transport.
http.csrf(csrf -> csrf.disable());
~~~

As a result, cookie-authenticated REST/form POST/PUT/PATCH/DELETE endpoints can lose CSRF protection. This lesson introduces how to **exempt strictly scoped HTTP transport requests that genuinely need it**, while preserving **strong compensating controls**, especially Origin validation, authentication, CSRF at STOMP CONNECT, and message authorization.

This lesson belongs to the **WebSocket and STOMP** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module applies Spring Security HTTP/browser defense layers — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, session protection — on both Servlet and Reactive. The focus here is a **properly scoped HTTP CSRF exemption**, not dropping CSRF protection in general.

### Learning Objectives

After this lesson, you can:

1. Distinguish SockJS fallback POST HTTP CSRF from STOMP `CONNECT` CSRF and `SEND`/`SUBSCRIBE` permissions.
2. Identify the exact transport requests blocked by `CsrfFilter`, rather than loosening all of `/ws/**` blindly.
3. Write a `RequestMatcher` binding **HTTP method + transport path** and pass it to `csrf.ignoringRequestMatchers(...)` on Servlet.
4. Preserve HTTP CSRF for state-changing endpoints such as REST APIs, forms, and business operations.
5. Combine Origin allowlists, authenticated sessions, CONNECT CSRF, deny-by-default message ACLs, object/tenant ACLs, and rate limits.
6. Understand why Origin or CORS alone cannot replace all CSRF requirements.
7. Distinguish SockJS XHR POST, legacy iframes, native WebSocket, and HTTP REST.
8. Design positive/negative tests for matchers, HTTP transports, and STOMP end-to-end, including **no unauthorized side effects**.
9. Handle reverse proxies, context paths, cookie scope, multi-node setups, and browser fallbacks.
10. Understand limitations when moving to native WebFlux; never copy Servlet request matchers verbatim into Reactive security.

The `/ws` path, domains, and payload examples are illustrative only. Exact URLs, methods, and transports can vary by SockJS version and runtime; verify against your live system before creating an exemption.

## 2. Security Boundaries: Four Different Decision Points

A SockJS + STOMP app using session cookies can traverse four layers:

| Layer | Input | Protecting Component | Security Question |
| --- | --- | --- | --- |
| HTTP transport | `GET /ws/info`, `POST /ws/{server}/{session}/xhr_send`, handshake | Servlet `SecurityFilterChain`, `CsrfFilter`, HTTP auth, CORS | May this HTTP request be accepted? |
| WebSocket/SockJS Origin | `Origin` from browser initiating request | `StompEndpointRegistry#setAllowedOrigins` and matching same-origin mechanism | Which websites may connect via browser? |
| STOMP CONNECT | `CONNECT` frame inside transport | CONNECT CSRF, principal, optional verified bearer interceptor | Is the messaging session eligible to be established? |
| STOMP SEND/SUBSCRIBE | Frames after CONNECTED | `AuthorizationManager<Message<?>>`, `@MessageMapping`, service ACLs | What may the user do and which data may they listen to? |

**Exempting a transport POST from HTTP-layer CSRF does not mean exempting authentication, Origin checks, or CONNECT CSRF.** It only states that HTTP `CsrfFilter` does not require an HTTP CSRF parameter/header on that exact selected request.

### 2.1. Verification Flow Diagram

~~~mermaid
flowchart TD
    A["Browser / SockJS client"] --> B{"HTTP request to /ws/**"}
    B --> C["Authentication and HTTP authorization"]
    C --> D{"HTTP method + transport path?"}
    D -- "Approved POST xhr_send" --> E["Skip HTTP CSRF token check for transport"]
    D -- "Other state-changing HTTP" --> F["Servlet CsrfFilter checks token"]
    E --> G["SockJS transport handles payload"]
    F --> G
    G --> H{"Is STOMP CONNECT valid?"}
    H -- "No / wrong token" --> I["Reject messaging; process no commands"]
    H -- "Yes" --> J["MESSAGE/SUBSCRIBE authorization"]
    J --> K["Service checks object/tenant, validation"]
    K --> L["Publish to right user/subscription"]
~~~

The diagram assumes all transport requests still pass through properly configured authentication, Origin controls, and HTTP security. HTTP `GET` normally does not require a token under default CSRF protection, yet still needs authentication and Origin if the app is non-public.

### 2.2. There Is No Single “CSRF” Across All Protocols

| Scenario | Does HTTP `CsrfFilter` Process It? | Does Messaging CSRF Process It? |
| --- | --- | --- |
| REST `POST /api/orders` | Yes per HTTP CSRF policy | No |
| HTTP `POST /ws/.../xhr_send` | Yes, unless narrowly exempted | STOMP CONNECT inside the request may still undergo its own check |
| Native WebSocket `GET /ws` Upgrade | Ordinary GET does not require an HTTP CSRF token | Subsequent CONNECT is checked separately |
| STOMP `CONNECT` on WebSocket | Not a separate HTTP request | Yes when `@EnableWebSocketSecurity` integration requires it |
| STOMP `SEND` on socket | Does not re-run HTTP `CsrfFilter` | Checked by message authorization/service ACLs |
| STOMP `SUBSCRIBE` | Does not re-run HTTP `CsrfFilter` | Checked by subscription authorization |

Confusing the two columns leads to “turning off the wrong layer”: disabling HTTP CSRF system-wide or sending tokens in the wrong place.

## 3. Why Does SockJS Fallback Produce POST Transports?

### 3.1. Native WebSocket

In common native WebSocket, the HTTP handshake is a GET Upgrade request:

~~~http
GET /ws/123/xyz/websocket HTTP/1.1
Host: app.example.com
Connection: Upgrade
Upgrade: websocket
Origin: https://app.example.com
Cookie: SESSION=<session-id>
~~~

After `101 Switching Protocols`, data flows in WebSocket frames. STOMP `CONNECT`, `SEND`, and `SUBSCRIBE` **do not create new HTTP POSTs** per frame.

### 3.2. XHR Fallback

When browsers/networks cannot use native WebSocket, SockJS can use HTTP XHR streaming/polling:

~~~text
GET  /ws/info
GET  /ws/123/xyz/xhr_streaming
POST /ws/123/xyz/xhr_send
GET  /ws/123/xyz/xhr
...
~~~

In the example, HTTP `POST /ws/123/xyz/xhr_send` carries SockJS-encoded STOMP data. This is **data transport for the realtime protocol**, not `POST /api/orders` handled by a business controller.

However, with browser cookie authentication, it is still an HTTP POST, so `CsrfFilter` can apply default rules for unsafe methods. Some SockJS clients/transports cannot set custom HTTP CSRF headers the same way an app `fetch` does; the token for Spring Security Messaging is sent in a **STOMP CONNECT native header**.

### 3.3. POST Does Not Mean the Business Command Is Authorized

A SockJS POST body may contain:

~~~text
["CONNECT\nX-CSRF-TOKEN:<valid-token>\n\n\u0000"]
~~~

or a `SEND` frame from an already-CONNECTED STOMP session. **The server must reject every business command that has not passed authentication and STOMP policy**, even though the transport HTTP POST bypassed `CsrfFilter`.

Never place a business controller like `POST /ws/admin/delete` inside the same exempted namespace lacking separate CSRF protection. A transport exemption is a very narrow condition.

### 3.4. Not Every Fallback Is a POST

| Observed Path | Common HTTP Method | Needs Default HTTP CSRF Exemption? |
| --- | --- | --- |
| `/ws/info` | GET | Usually no; GET is a safe method in HTTP CSRF policy |
| `/ws/123/xyz/websocket` | GET Upgrade | Usually no |
| `/ws/123/xyz/xhr_streaming` | GET | Usually no |
| `/ws/123/xyz/xhr` | GET | Usually no |
| `/ws/123/xyz/xhr_send` | POST | May need exemption if no HTTP CSRF token is sent |
| Legacy `jsonp_send` or other transports | Version-dependent | Evaluate only after confirming active transport |
| `/api/orders` | POST/PUT/DELETE | **Must keep HTTP CSRF** when using cookie credentials |

Never exempt all HTTP methods merely because URLs start with `/ws`. For unlisted transports, verify version and browser behavior before widening further.

## 4. Threat Model Before Exempting

### 4.1. What Can an Attacker Do?

Suppose Alice is logged in and her browser holds a session cookie. An untrusted website `https://evil.example.net` tries issuing a cross-origin request to `/ws/.../xhr_send`. Depending on cookie `SameSite`, browser policy, and HTTP method/content-type, a cross-site request may **be sent** even when CORS stops JavaScript from reading the response.

If HTTP CSRF is exempted while the server also permits unfamiliar Origins and accepts unauthenticated STOMP data, the attacker could try issuing commands on Alice's behalf. Thus an HTTP exemption must be paired with genuine compensating defenses.

### 4.2. Critical Compensating Protections

A cookie/session STOMP design can rely on:

1. **HTTP authentication**: transport requests still must belong to a valid session; never put `permitAll("/ws/**")` just because CSRF is exempted.
2. **Origin policy**: only trusted browser frontends may use the endpoint. With same-origin deployment, keep the strict default; when cross-origin, use an explicit allowlist.
3. **STOMP CONNECT CSRF**: backend accepts messaging sessions only with a valid native CSRF token per security integration.
4. **Message authorization**: reject un-allowlisted SEND/SUBSCRIBE, especially direct client SENDs to the broker.
5. **Object/tenant ACLs**: services and broker subscriptions never grant access solely on `ROLE_USER`.
6. **Zero side effects before CONNECT**: a transport POST never becomes a business mutation by itself; business messages run only when protocol and policy allow.
7. **Session lifecycle + rate limits**: defend against transport/CONNECT spam, long-lived resources, and revoked permissions.
8. **Logging redaction/TLS**: never expose cookies/CSRF/bearer tokens via logs or URLs.

**Compensating protections do not mean two mechanisms have identical effect.** When removing CSRF on the transport HTTP POST, the HTTP layer no longer proves the client held a token on that individual request. Remaining policies must prove **no sensitive operation happens before STOMP CONNECT and authorization are checked**.

### 4.3. Origin Does Not Replace Authentication

A non-browser HTTP client can declare `Origin: https://app.example.com`. Hence an Origin allowlist is valuable against browser-based cross-origin abuse, yet is not proof of who is a user or admin. CORS is not server-side authorization either.

### 4.4. CONNECT CSRF Does Not Replace Object Permissions

Alice sends a valid CONNECT then `SEND /app/orders.lookup` with Bob's `{"orderId":2002}`. If the application returns Bob's data after checking only role USER, that is still a BOLA/IDOR vulnerability. HTTP CSRF, STOMP CSRF, and Object ACLs answer different questions.

## 5. Prerequisite: Separating the SockJS Endpoint Namespace

For example, place all SockJS routes under:

~~~text
/ws                  -- SockJS base endpoint
/ws/info             -- transport discovery
/ws/{server}/{id}/...-- SockJS transport paths
~~~

Place REST APIs in a separate namespace:

~~~text
/api/orders
/api/users
/api/admin
/api/csrf
~~~

Never place business endpoints like `POST /ws/payment` or `POST /ws/admin/approve` inside a namespace slated for an HTTP CSRF exemption.

### 5.1. What Should Define the Exemption Scope?

A high-quality exemption should specify:

- **HTTP method**: e.g., strictly `POST`.
- **SockJS transport path**: e.g., `/ws/{server-id}/{session-id}/xhr_send`.
- **URL normalization and context path**: use the exact path representation per servlet mapping rather than unchecked raw string matching.
- **Version and transport set**: only transports actually supported by client/server.
- **No business side effects in the transport handler** before STOMP security verifies.
- **Audits/tests on lookalike paths** to guarantee REST or admin endpoints are never accidentally exempted.

A `/ws/**` exemption can be acceptable in some framework guides when that namespace is **exclusively** reserved for SockJS, all side effects flow through STOMP security, and the scope is protected/tested. Still, for hardening requirements, a **narrower method+path matcher** is easier to audit and avoids unnecessary relaxation.

### 5.2. URL Variables Are Not Security Credentials

`server-id` and `session-id` in SockJS paths are **routing identifiers**, not JWTs or CSRF tokens. Never trust a session ID in a URL as proof the user is authenticated. Browsers can guess/send URLs; session/Origin/STOMP checks remain essential.

## 6. Configuring the SockJS Endpoint and Origin on Servlet

### 6.1. WebSocketMessageBrokerConfigurer

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class RealtimeSocketConfiguration implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
            // Example when frontend is deployed under same public origin:
            // default same-origin policy is the baseline choice.
            .withSockJS();
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

With a cross-origin frontend, add an explicit allowlist **only after verifying the transport set**:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins("https://app.example.com")
    .withSockJS();
~~~

**Do not place both registrations simultaneously for the same endpoint**; they are two deployment alternatives. Explicit allowed-origin policies can cause certain legacy SockJS iframe transports to be disabled due to Origin verification limits. Test with real browsers and support only needed transports.

### 6.2. Do Not Turn Off All Origin Checking

Anti-example:

~~~java
// Do not use to fix HTTP CSRF or fallback 403s.
registry.addEndpoint("/ws")
    .setAllowedOrigins("*")
    .withSockJS();
~~~

Opening a wildcard widens the CSWSH surface in session-cookie apps, does not make STOMP CONNECT CSRF work automatically, and does not fix iframe CSP/X-Frame-Options errors.

### 6.3. HTTP Transport ≠ STOMP Destination

`/ws/.../xhr_send` is an **HTTP transport URL**. `/app/orders.lookup` is a **STOMP message destination**. They are inspected at different layers. An HTTP `RequestMatcher` on `/ws` cannot replace `simpDestMatchers("/app/**")` in messaging security.

## 7. Building a Narrow HTTP CSRF Exemption RequestMatcher

### 7.1. Why Are Both Method and Path Needed?

If you only write:

~~~java
// Too broad if the /ws/** namespace gains other endpoints.
.csrf(csrf -> csrf.ignoringRequestMatchers("/ws/**"))
~~~

then any unsafe HTTP methods matching `/ws/**` skip token checks. Even if the namespace is currently SockJS-only, a future maintainer might add a business endpoint under `/ws` without noticing the existing exemption.

To narrow the scope, the example below exempts **only POSTs to a verified SockJS XHR send route shape**. This is illustrative code for a Spring Security Servlet app with a `/ws` namespace and verified SockJS URL pattern.

### 7.2. Strictly Validating Java RequestMatcher

~~~java
import java.util.regex.Pattern;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.util.matcher.RequestMatcher;

final class SockJsXhrSendPostMatcher implements RequestMatcher {

    // Example makes explicit assumptions:
    // /ws/{3-digit-server-id}/{session-id}/xhr_send
    private static final Pattern SOCKJS_SEND = Pattern.compile(
        "^/ws/[0-9]{3}/[A-Za-z0-9_-]{1,128}/xhr_send$"
    );

    @Override
    public boolean matches(HttpServletRequest request) {
        if (!"POST".equals(request.getMethod())) {
            return false;
        }

        // Standard Servlet mapping; some setups use pathInfo.
        String path = request.getServletPath();
        if (request.getPathInfo() != null) {
            path += request.getPathInfo();
        }

        return SOCKJS_SEND.matcher(path).matches();
    }
}
~~~

Intentional constraints:

- Does not exempt `PUT`, `PATCH`, or `DELETE`.
- Does not exempt `POST /api/orders`, `POST /ws/admin`, or `POST /ws/123/abc/anything_else`.
- Does not exempt `POST /ws/123/abc/xhr_send/extra`.
- Does not match paths if server/session ID violates the pattern.
- Assumes `server-id` is 3 digits and session ID uses matching characters; **must be verified in practice**. If a SockJS version or custom setup uses a different format, the matcher will **fail closed** with 403 rather than accidentally widening. Adjust with verification.

**Never copy this matcher assuming every deployment has `getServletPath()` equal to the entire request path.** With context paths, custom servlet mappings, or gateway rewrites, test the exact `servletPath`/`pathInfo` passed by the Servlet container into the security chain.

### 7.3. Why Not Use getRequestURI().startsWith("/ws")?

Example:

~~~java
// Anti-pattern: looks only at prefix, ignoring method, context path,
// or similar paths like /ws-admin.
return request.getRequestURI().startsWith("/ws");
~~~

Drawbacks:

- `getRequestURI()` includes context path, causing mis-matching.
- Prefix `/ws` can accidentally match `/ws-admin`.
- Opens all HTTP methods if method isn't checked.
- Path encodings, matrix parameters, proxy rewrites, and servlet mappings can cause matching discrepancies.
- Fails to prove confinement to a supported SockJS transport.

Keep `StrictHttpFirewall`/path normalization policies safe and test path variants. Never double-decode paths or permit encoded slashes that allow one URL to be interpreted two ways.

### 7.4. What If There Are Multiple POST Transports in Practice?

Do not open all of `/ws/**` immediately. First inspect DevTools or staging traces to see which HTTP POST requests SockJS actually issues. If another legacy POST transport is officially product-supported, create **its own explicit matcher** and write negative tests for it.

URLs like `jsonp_send` may appear in older models; do not grant an exemption merely from seeing a transport name in historical docs. Enabling legacy transports also requires evaluating browser support, CORS, Origin, framing, and cookie risks.

## 8. Attaching the Exemption to HTTP SecurityFilterChain, Keeping CSRF Elsewhere

### 8.1. Servlet Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class HttpTransportSecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        return http
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository()
                )
                // Exempt HTTP token only for verified transport.
                .ignoringRequestMatchers(
                    new SockJsXhrSendPostMatcher()
                )
            )
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login").permitAll()
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/csrf").authenticated()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

### 8.2. Key Takeaways from This Configuration

1. `ignoringRequestMatchers(...)` only **skips HTTP CSRF validation** for requests matching the matcher; it **does not set `permitAll()`** or drop authentication.
2. `/ws` and `/ws/**` remain protected by `authenticated()` under the session login model.
3. `POST /api/orders` still must present a valid HTTP CSRF token unless another exemption applies.
4. `HttpSessionCsrfTokenRepository` is shown explicitly to illustrate session-bound tokens; not every app needs to override the default repository.
5. `cors(Customizer.withDefaults())` uses the app's proper CORS configuration; it does not open all Origins automatically.
6. Form login is one choice for the example; a real project needs a user store, session strategy, and matching API/login behavior.
7. Spring Security Messaging's CONNECT CSRF is a **separate check**, never skipped merely because `CsrfFilter` exempts the transport POST.

### 8.3. When There Are Multiple SecurityFilterChains

If the app has separate chains for `/api/**`, `/ws/**`, and form login, **only the first matching chain** runs for each HTTP request. The exemption must reside in the chain **actually handling the SockJS POST**; business API chains must keep CSRF if they use cookie credentials.

Never write a chain like:

~~~java
// Wrong for systems lacking a replacement auth design:
.securityMatcher("/ws/**")
.authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
.csrf(csrf -> csrf.disable())
~~~

believing `@EnableWebSocketSecurity` makes every HTTP endpoint under `/ws/**` safe. Before messaging even starts, there are handshakes, transport state, session cookies, Origin, resource consumption, and potentially other routes.

### 8.4. RequestMatcher or Wildcard Path?

Using `.ignoringRequestMatchers("/ws/**")` can be acceptable in systems where `/ws/**` is **exclusively** for SockJS, all side effects occur via STOMP security, and the scope is guarded/tested. Still, it is **broader** than matching only `POST xhr_send`. Be explicit about the tradeoff: simpler to configure, yet wider CSRF-exempt surface and riskier when routes evolve.

## 9. STOMP CONNECT CSRF Is an Essential Compensating Layer

### 9.1. Token Sent in STOMP Frame, Not HTTP POST Header

After SockJS sets up the transport, the STOMP client can send:

~~~text
CONNECT
accept-version:1.2
host:app.example.com
X-CSRF-TOKEN:<current-session-token>

^@
~~~

`^@` denotes the NUL byte terminating the frame. `X-CSRF-TOKEN` is a **native STOMP header** inside the SockJS message, not an HTTP header on `POST /ws/.../xhr_send`.

When `@EnableWebSocketSecurity` is enabled with proper Spring Security Messaging integration, `CsrfChannelInterceptor` compares the native CONNECT token against the expected token/HTTP handshake context. Missing or invalid tokens must cause CONNECT to be rejected per policy.

### 9.2. Different Nature of the Two Token Checks

| Check | When Does It Run? | Where Does Token Come From? | Still Active After Transport POST Exemption? |
| --- | --- | --- | --- |
| HTTP `CsrfFilter` | Each unsafe HTTP request covered by CSRF policy | HTTP header/parameter per handler/repository | **No** for the exact exempted POST request |
| STOMP `CsrfChannelInterceptor` | Inbound STOMP CONNECT | Native STOMP header + expected token/context | **Yes**, if Messaging security is enabled/wired properly |
| AuthorizationManager | Inbound MESSAGE/SUBSCRIBE/controls | Principal/authorities/destination | **Yes** if message security configured |
| Business ACL | Inside handler/service/publisher | Principal + object/tenant data | **Must be implemented explicitly** |

**Avoid false claims:** “Skipping HTTP CSRF for the transport provides identical CSRF protection on every POST.” The compensating layer runs at a **different point** in the protocol; tests must prove zero business mutations happen before CONNECT and no bypass occurs when sending multiple transport POST requests.

### 9.3. HTTP Endpoint Issuing the Token to Frontend

Illustrative controller:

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
    ResponseEntity<Map<String, String>> token(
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

`/api/csrf` is **application-created**; Spring Boot does not expose this URL automatically. The endpoint requires authentication/sessions matching your model, must never be cached on shared CDNs, and HTTP CORS must let only allowed frontends read the token when cross-origin.

If using a custom `CsrfTokenRepository`, deferred generation, or masked-token request handler, test the exact value exposed by the endpoint against what STOMP CONNECT expects. Do not assume every repository binds to sessions identically to `HttpSessionCsrfTokenRepository`.

### 9.4. Sending the Native Token via @stomp/stompjs

~~~javascript
import SockJS from "sockjs-client";
import { Client } from "@stomp/stompjs";

async function startRealtime() {
  const response = await fetch("/api/csrf", {
    credentials: "same-origin"
  });

  if (!response.ok) {
    throw new Error("Failed to fetch session CSRF token");
  }

  const { headerName, token } = await response.json();

  const client = new Client({
    webSocketFactory: () =>
      new SockJS("/ws"),

    // This is a STOMP CONNECT header, not an HTTP xhr_send header.
    connectHeaders: {
      [headerName]: token
    },

    onConnect: () => {
      client.subscribe(
        "/user/queue/order-results",
        message => console.log(message.body)
      );
    },

    onStompError: frame => {
      console.error("STOMP ERROR:", frame.headers.message);
    }
  });

  client.activate();
  return client;
}
~~~

The snippet assumes a public same-origin proxy. `new SockJS("/ws")` and `fetch("/api/csrf")` share the same public origin, so session cookies are normally sent per browser cookie policy. For cross-origin deployments, supply full URLs, `credentials: "include"` on the token endpoint, CORS for the HTTP token response, SockJS allowed-origin policy, and matching cookie config.

### 9.5. Principles on Reconnect/Logout

A client fetching the token once may auto-reconnect after session rotation, user logout/re-login, or expected token changes. Use `beforeConnect` to re-fetch the current session's token if supported by the library, and stop/re-auth if the HTTP endpoint returns 401.

Never use `CSRF token` as an access token; never send tokens in query strings; never log raw CONNECT headers.

## 10. Message Authorization Remains Mandatory on CONNECTED Sessions

### 10.1. @EnableWebSocketSecurity and Deny-by-Default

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
            // CONNECT and destinationless control messages.
            .nullDestMatcher().authenticated()

            // No SUBSCRIBE to application destinations.
            .simpSubscribeDestMatchers("/app/**").denyAll()

            // Allow only explicitly published destinations.
            .simpSubscribeDestMatchers(
                "/user/queue/order-results",
                "/topic/public"
            ).authenticated()

            // Inbound SEND normally maps to SimpMessageType.MESSAGE.
            .simpDestMatchers("/app/orders.lookup").hasRole("USER")

            // Block SEND to broker /topic, /queue and other
            // unapproved SUBSCRIBEs.
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()

            .anyMessage().denyAll()
            .build();
    }
}
~~~

`@EnableWebSocketSecurity` and `AuthorizationManager<Message<?>>` belong to **messaging security**, distinct from `SecurityFilterChain`. Never install duplicate copies of the framework's CSRF interceptor “to compensate”; use the supported integration and test CONNECT.

### 10.2. Why Block Client SEND to the Broker?

If a client is permitted:

~~~text
SEND
destination:/topic/admin
content-type:application/json

{"message":"Spoofed system announcement"}
^@
~~~

a broker can broadcast the payload to subscribers without passing through `@MessageMapping`/service. The rules above permit SEND only to `/app/orders.lookup` by role, while direct SEND to `/topic/**` hits fallback deny.

### 10.3. SUBSCRIBE Has No Default Object Permissions

User Alice can try `SUBSCRIBE /topic/orders/2002` even though order 2002 belongs to Bob. `authenticated()` or `hasRole("USER")` is insufficient to check permissions per ID. If exposing per-object topics, enforce dynamic authorization by principal/order/tenant and revoke subscriptions when permissions change. Prefer user destinations for private responses.

### 10.4. Process No Business Frames Before Valid CONNECT

If a SockJS POST is exempted from HTTP CSRF and a client sends STOMP SEND prior to STOMP CONNECTED, the backend must **process no business commands**. This is a security invariant that must be tested, not merely an expectation based on the frame order “well-behaved” clients send.

## 11. Service ACLs: HTTP Exemption Never Permits Unauthorized Business Mutations

Example command:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":2002}
^@
~~~

Handler:

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderView(long orderId, String state) {}

interface OrderQueryService {
    // Implementation must verify permissions on real orderId/tenant.
    OrderView findVisibleOrder(String username, long orderId);
}

@Controller
class OrderRealtimeController {

    private final OrderQueryService orders;
    private final SimpMessagingTemplate messaging;

    OrderRealtimeController(
        OrderQueryService orders,
        SimpMessagingTemplate messaging
    ) {
        this.orders = orders;
        this.messaging = messaging;
    }

    @MessageMapping("/orders.lookup")
    void lookup(@Payload OrderLookup input, Principal principal) {
        OrderView order = orders.findVisibleOrder(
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

The service must query server-side data and confirm Alice is allowed to access the requested order. Never treat client-supplied `username` or `tenantId` in JSON as proof of permission.

**Three separate checks:**

1. Does the transport HTTP POST match the right endpoint, Origin/auth/session, and narrow exemption?
2. Does STOMP CONNECT have a valid token/principal, and does SEND have an allowed destination/role?
3. Does the object/tenant ACL allow Alice to see order ID 2002?

A request may pass (1) and (2) and still be rejected at (3). That is secure behavior.

## 12. Origin, CORS, and Cookie Policies Needed as Alternatives Must Be Verified

### 12.1. Origin Allowlist Is Part of CSWSH Defense

In a browser, scripts from an unfamiliar origin can attempt WebSocket/SockJS requests. If the browser attaches session cookies automatically and the backend allows cross-origin connections, Cross-Site WebSocket Hijacking risk rises.

Keep the default same-origin policy when frontend and backend share a public origin, or an explicit allowlist of trusted frontends when cross-origin. Never open wildcards just because the transport POST was exempted from HTTP CSRF.

### 12.2. XHR Fallback CORS Differs from Native WebSocket

- Cross-origin SockJS XHR POST/GET may involve HTTP CORS, preflight, and credentialed requests.
- Native WebSocket handshakes do not use Fetch CORS OPTIONS preflights the way XHR does.
- `Access-Control-Allow-Origin: *` is invalid for browsers reading credentialed HTTP responses; specify explicit origin allowlists and ACAC when using cookies.
- CORS does not replace authentication and does not prevent cross-origin requests from being **sent** in all cases.
- Multiple places adding ACAO simultaneously (gateway, SockJS, CorsFilter) can produce duplicate headers or wrong `Vary`.

A “CORS error” in DevTools prior to CONNECT must be distinguished from a STOMP `ERROR` after the transport opens.

### 12.3. SameSite Is Not Same-Origin

`https://app.example.com` and `https://api.example.com` are cross-origin even though they may be same-site. A `SameSite=Lax` cookie may be sent in same-site contexts, and less-trusted subdomains still require scrutiny.

Keep appropriate `Secure`, `HttpOnly`, `SameSite`/Domain/Path; never loosen cookie policies recklessly just to let SockJS send transport requests.

### 12.4. Missing or Spoofed HTTP Origin

Non-browser clients can declare any Origin. If the product serves browsers only, you can reject invalid/missing Origins per policy. If official non-browser clients exist, require dedicated authentication and allowances rather than treating Origin as identity.

A simple cross-origin HTTP POST from an unfamiliar site can reach the server even if the browser denies scripts from reading the response. **Therefore never rely on CORS as the sole compensating layer for an HTTP CSRF exemption.**

## 13. SockJS Iframe Fallback and Security Headers

Some legacy SockJS transports require an iframe. That introduces another boundary with `X-Frame-Options` and Content Security Policy (CSP).

### 13.1. X-Frame-Options DENY and SAMEORIGIN

Spring Security normally defaults to:

~~~http
X-Frame-Options: DENY
~~~

This policy prevents clickjacking, yet also blocks legacy SockJS iframe documents from being embedded. If iframe fallback is mandatory and frontend + iframe document share the same origin, `SAMEORIGIN` may be needed on that exact response:

~~~http
X-Frame-Options: SAMEORIGIN
~~~

**SAMEORIGIN evaluates scheme + host + port**, not shared registrable domain. Page `https://app.example.com` cannot frame `https://api.example.com` via SAMEORIGIN alone; nor does CORS make them same-origin.

### 13.2. CSP Must Be Checked on Both Parent and Iframe

- CSP `frame-src` on parent: which iframe URLs may the parent embed?
- CSP `frame-ancestors` on iframe response: which parent origins may frame the document?
- CSP `script-src` inside iframe: can the SockJS client library load?
- CSP `connect-src` on connection-initiating page: are HTTP/WSS URLs permitted?

If the product needs legacy iframes, prefer serving the SockJS iframe through the **same public origin/reverse proxy**, keeping strict XFO/CSP on other pages. A separate `SecurityFilterChain` for SockJS can apply `headers.frameOptions(frame -> frame.sameOrigin())` within proper scope; never **open all admin pages** just for SockJS.

### 13.3. Allowed Origins Can Disable Iframe Transports

When Spring SockJS has explicit allowed-origin restrictions, certain iframe-based transports cannot verify Origin as required and may be disabled by the framework. Do not assume `setAllowedOrigins("https://app.example.com")` makes all legacy iframes work; check your version and supported transports. An HTTP CSRF exemption **does not automatically enable** iframes.

### 13.4. Do Not Confuse Framing with HTTP CSRF Exemptions

If the browser says “Refused to frame due to X-Frame-Options: DENY,” that occurs before STOMP CONNECT. Editing `csrf.ignoringRequestMatchers(...)` **cannot fix** XFO/CSP. Conversely, `frameOptions.sameOrigin()` **cannot fix** HTTP `CsrfFilter` rejecting `POST /xhr_send`.

## 14. When Using Bearer Tokens at STOMP CONNECT

An SPA without an HTTP session cookie may send:

~~~text
CONNECT
Authorization:Bearer <access-token>

^@
~~~

Yet this is a **different** architecture from session-based + CSRF token:

- HTTP `/ws authenticated()` will block the handshake if the browser has no HTTP-layer credentials.
- The native bearer header **is not verified automatically by Spring** without a custom interceptor/token verifier.
- `@EnableWebSocketSecurity` may still require a CSRF token at STOMP CONNECT; a bearer access token **does not automatically turn off** CSRF.
- Without ambient session cookies, the CSRF threat model differs; the CONNECT policy must be explicitly designed per framework version rather than inferred from the word “JWT.”
- Exempting the transport HTTP POST **does not** grant privileges to an anonymous connection.
- Rate limits/timeouts are required for sockets that finish the handshake yet never send an authenticated CONNECT.

### 14.1. CONNECT Authentication Skeleton

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.core.Authentication;

interface VerifiedTokenService {
    // Verifier must check signature, iss, aud, exp, scopes, revocation.
    Authentication authenticateBearer(String nativeHeader);
}

final class BearerConnectInterceptor implements ChannelInterceptor {

    private final VerifiedTokenService verifier;

    BearerConnectInterceptor(VerifiedTokenService verifier) {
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
            Authentication verified = verifier.authenticateBearer(
                accessor.getFirstNativeHeader("Authorization")
            );

            if (verified == null || !verified.isAuthenticated()) {
                throw new org.springframework.security.authentication
                    .BadCredentialsException("Invalid token");
            }

            accessor.setUser(verified);
        }
        return message;
    }
}
~~~

This is a skeleton missing registration/ordering, duplicate header handling, expiry/revocation, and the verification implementation. If using a custom CONNECT authentication interceptor, register it **before Spring Security message authorization** needing the principal and test with valid/invalid CONNECTs. This lesson does not advise switching to bearer-only merely to “avoid” an HTTP CSRF exemption when the system already uses session cookies.

## 15. Unit Testing RequestMatcher: Preventing Exemption Creep

### 15.1. Cases the Matcher Must Pass

For `SockJsXhrSendPostMatcher` in section 7, test `matches(...)` directly with mock HTTP requests. Illustrative code:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

class SockJsXhrSendPostMatcherTest {

    private final SockJsXhrSendPostMatcher matcher =
        new SockJsXhrSendPostMatcher();

    private MockHttpServletRequest request(
        String method, String servletPath
    ) {
        MockHttpServletRequest req =
            new MockHttpServletRequest();
        req.setMethod(method);
        req.setServletPath(servletPath);
        return req;
    }

    @Test
    void matchesOnlyApprovedSockJsPost() {
        assertTrue(matcher.matches(
            request("POST", "/ws/173/abcXYZ/xhr_send")
        ));
        assertFalse(matcher.matches(
            request("GET", "/ws/173/abcXYZ/xhr_send")
        ));
        assertFalse(matcher.matches(
            request("POST", "/ws/173/abcXYZ/xhr_streaming")
        ));
        assertFalse(matcher.matches(
            request("POST", "/ws/173/abcXYZ/xhr_send/extra")
        ));
        assertFalse(matcher.matches(
            request("POST", "/ws/admin/delete")
        ));
        assertFalse(matcher.matches(
            request("POST", "/api/orders")
        ));
        assertFalse(matcher.matches(
            request("DELETE", "/ws/173/abcXYZ/xhr_send")
        ));
        assertFalse(matcher.matches(
            request("POST", "/ws-admin/173/abcXYZ/xhr_send")
        ));
        assertFalse(matcher.matches(
            request("POST", "/ws/173/abcXYZ/jsonp_send")
        ));
    }
}
~~~

This is a unit test of matcher logic **under assumed `servletPath` conditions**. When deploying behind a context path/custom Servlet mapping/proxy, run integration tests for real path extraction. A passing mock test does not prove the SockJS session transport works.

### 15.2. Testing Other Route Formats

Test cases:

- URL missing session ID.
- Server ID not strictly 3 digits (if policy mandates 3 digits).
- Session ID containing slashes, dots, or unusual encoding characters.
- Paths with double slashes or semicolons/matrix params.
- Rewritten paths behind a gateway.
- Different `contextPath` and `pathInfo` across environments.
- Non-standard HTTP methods or method spoofing.
- Requests with unexpected trailing slashes.

The goal is ensuring **fail closed** when URLs do not belong to a recognized transport. If a legitimate client gets 403 because its real route format differs from assumptions, add **one verified pattern** with matching negative tests rather than opening wildcards unconditionally.

## 16. Testing HTTP SecurityFilterChain: Other APIs Still Have CSRF

### 16.1. HTTP Request Matrix

| Case | HTTP Request | Cookie/User | HTTP CSRF Token | Expected |
| --- | --- | --- | --- | --- |
| H1 | `POST /ws/173/abcXYZ/xhr_send` | Authenticated Alice | Missing | Not rejected by **`CsrfFilter`** solely for missing token; SockJS handler may return another error if session/frames are invalid |
| H2 | `POST /api/orders` | Authenticated Alice | Missing | **403 by HTTP CSRF** |
| H3 | `POST /api/orders` | Authenticated Alice | Valid | Passes CSRF layer, proceeds to authorization/business |
| H4 | `PUT /api/orders/1001` | Authenticated Alice | Missing | 403 per HTTP CSRF |
| H5 | `DELETE /api/orders/1001` | Authenticated Alice | Missing | 403 per HTTP CSRF |
| H6 | `POST /ws/admin/delete` | Authenticated Alice | Missing | Not exempted, keeps HTTP CSRF |
| H7 | `POST /ws/173/abcXYZ/other_transport` | Alice | Missing | Not exempted |
| H8 | `POST /ws/173/abcXYZ/xhr_send` | Unauthenticated | Any | Never gains transport/business access from exemption |
| H9 | `GET /ws/info` | Per auth policy | Not needed | HTTP GET normally skips CSRF check, yet auth and Origin still apply |
| H10 | `POST /ws/173/abcXYZ/xhr_send/extra` | Alice | Missing | Not exempted |

**H1 must be interpreted precisely:** the request may return 404/400/403 because **the SockJS session does not exist yet**, wrong Origin, auth, routing, or malformed content. Do not assert “must return HTTP 200” just to prove the CsrfFilter exemption; test the matcher separately plus a valid end-to-end SockJS POST scenario.

### 16.2. MockMvc Verifying REST Remains Protected

Skeleton example:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// With MockMvc wired via @AutoConfigureMockMvc and Spring Security:
mockMvc.perform(
        post("/api/orders")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{}")
    )
    .andExpect(status().isForbidden());
~~~

In a real test suite, you need matching controllers/API routes and clear exception handling. If a request can also fail authorization or validation with 403, asserting status 403 alone **does not prove CSRF was the cause**. Combine matcher unit tests, with/without-token tests, and test-environment filter diagnostics/logs.

### 16.3. Do Not Use 200 Status as the Sole Security Criterion

An HTTP POST SockJS transport exempted from the CSRF layer need not return 200 in every situation. If the session ID does not exist, rejecting it is right. What matters is:

1. Only the exact transport request is exempted from **HTTP CSRF validation**.
2. HTTP authentication/Origin policy still runs.
3. STOMP CONNECT still requires token and principal.
4. Unauthorized SEND/SUBSCRIBE creates zero side effects/data leaks.
5. No raw POST bypasses into a business controller.

## 17. End-to-End SockJS and STOMP Testing

### 17.1. Do Not Substitute Native WebSocket Tests for Fallback Tests

A `WebSocketStompClient` using `StandardWebSocketClient` can test STOMP over native WebSocket. Yet it does not prove XHR `POST /xhr_send` is handled properly. To test the HTTP exemption, use a test client/browser that genuinely selects **XHR fallback**.

With the SockJS JavaScript client, a version-dependent conditional test approach:

~~~javascript
import SockJS from "sockjs-client";
import { Client } from "@stomp/stompjs";

const client = new Client({
  webSocketFactory: () =>
    new SockJS("/ws", null, {
      transports: ["xhr-polling"]
    }),
  connectHeaders: {
    "X-CSRF-TOKEN": csrfToken
  }
});

client.activate();
~~~

`csrfToken` must be fetched from the right session before CONNECT. Depending on browser/SockJS version, transport options may vary; verify in DevTools that **POST `/xhr_send` actually appears**. A test passing in Chrome via native WebSocket does not test that exemption.

### 17.2. Positive E2E Scenario

~~~text
Given:
  - Frontend and SockJS endpoint behind public same-origin proxy.
  - Alice's HTTP session logged in.
  - GET /api/csrf issues a valid token for Alice's session.
  - SockJS client forced/selected onto supported xhr-polling.
  - HTTP CSRF ignores only verified POST .../xhr_send.
  - @EnableWebSocketSecurity and message AuthorizationManager enabled.

When:
  1) Client GETs /ws/info and sets up SockJS transport.
  2) DevTools observes POST /ws/{server}/{session}/xhr_send.
  3) Transport HTTP request proceeds without requiring
     HTTP X-CSRF-TOKEN header on that individual POST.
  4) Client sends STOMP CONNECT with valid native X-CSRF-TOKEN.
  5) Receives STOMP CONNECTED.
  6) SUBSCRIBEs to /user/queue/order-results.
  7) SENDs /app/orders.lookup for Alice's order.

Then:
  - STOMP CONNECTED with exact principal Alice.
  - Business command runs only after CONNECT.
  - Received data matches authorized user and object.
  - /api/orders still requires HTTP CSRF for unsafe methods.
~~~

### 17.3. Critical Negative E2E Cases

| Case | Change from Positive | Outcome to Verify |
| --- | --- | --- |
| N1 | Omit native CSRF token on CONNECT | Not CONNECTED; zero business side effects |
| N2 | Wrong CONNECT token or Bob's session token | Not CONNECTED per expected token/session policy |
| N3 | HTTP POST xhr_send without Cookie/auth | Never processed as an authenticated STOMP session |
| N4 | Origin from untrusted site with valid Cookie | Blocked by HTTP/SockJS Origin policy per design |
| N5 | Direct STOMP SEND `/topic/admin` | Rejected by message authorization |
| N6 | Alice looks up Bob's order | Rejected by service/object ACL, no data leak |
| N7 | SUBSCRIBE to Bob's private topic | Rejected by subscription ACL |
| N8 | Forged POST to `/api/orders` lacking HTTP CSRF | Still rejected by REST CSRF |
| N9 | Lookalike POST `/ws/173/abcXYZ/xhr_send/extra` | Not matched by CSRF exemption |
| N10 | POST `/ws/admin/delete` lacking CSRF | Does not slip into transport exemption |
| N11 | CONNECT first then logout/revoke permissions | Stops receiving unauthorized sensitive data |
| N12 | Spam many malformed CONNECT/transport POSTs | Rate limits/timeouts/quotas take effect |

**Negative tests must prove zero data leaks and zero side effects**, not merely observe STOMP `ERROR`. An error occurring after the server already published Bob's data is still a security failure.

### 17.4. Testing Non-Browser Clients

Non-browser clients can set HTTP Origin/Cookie headers arbitrarily and send malformed payloads. That is why you never use “Origin looks right” or “CORS is enabled” as authentication. Tests must also verify the Spring Security principal, token verifier or session authentication, and message ACLs.

## 18. HTTP CORS/CSRF and Iframe Fallback in the Same Application

SockJS picks among multiple transports, so security failures can arise in **different places**.

### 18.1. XHR Fallback

XHR HTTP `POST /xhr_send` can encounter:

- HTTP authentication.
- HTTP `CsrfFilter` if not exempted.
- HTTP CORS/OPTIONS if cross-origin.
- Cookie SameSite/credentials rules.
- Reverse proxy path rewrites.

An exemption strictly for HTTP CSRF does not fix CORS or cookies.

### 18.2. Legacy Iframe Fallback

Iframe transports may require an iframe document from the SockJS endpoint. Browsers check:

- `X-Frame-Options: DENY` or `SAMEORIGIN` on the iframe response.
- CSP `frame-ancestors` on the iframe.
- CSP `frame-src` on the parent page.
- CSP `script-src` for the SockJS client library.
- Same-origin relation between parent and iframe.

Never relax `X-Frame-Options` globally just for an XHR POST 403 error; those are two errors at two different layers. If iframes truly need SAMEORIGIN, scope headers narrowly to the resource and keep DENY on sensitive pages. Certain explicit allowed-origins policies in Spring SockJS can disable legacy iframe transports; test version/transports.

### 18.3. Native WebSocket

An HTTP GET Upgrade blocked by TLS, CSP `connect-src`, proxy, or Origin is unrelated to the `POST /xhr_send` CSRF exemption. If native WebSocket works fine yet XHR fallback returns 403, normally inspect HTTP transport/request matchers rather than editing message authorization first.

## 19. Reverse Proxies, Context Paths, Load Balancers, and URL Matching

### 19.1. Proxies Can Alter Public Paths

Example:

~~~text
Browser: POST https://app.example.com/realtime/ws/173/abc/xhr_send
Proxy:   POST http://spring:8080/ws/173/abc/xhr_send
Spring:  servletPath="/ws/173/abc/xhr_send"
~~~

The matcher in `SockJsXhrSendPostMatcher` inspects the **post-proxy Servlet path**, not the browser URL. If the proxy does not strip `/realtime`, `servletPath` may differ and the matcher won't match. That safely **fails closed with 403**, yet breaks fallback in production. Verify actual request attributes in staging and adjust the matcher with control.

Never blindly concatenate client-sent `X-Forwarded-Prefix` into a path matcher without a trusted proxy boundary.

### 19.2. Shared Session Stores and Affinity

SockJS HTTP transports can issue multiple requests for the same session. When a load balancer distributes them across backend nodes, ensure consistent session/transport state per your architecture, or proper sticky routing. Stale/missing state can cause 404/403 unrelated to HTTP CSRF.

If the CSRF repository uses HTTP sessions, token-fetching requests and SockJS handshakes must share compatible session contexts. Never “fix” mismatches with a wildcard exemption across the entire API.

### 19.3. Resource Limits Are Especially Important When Transport POST Is Exempted

Even though STOMP CONNECT CSRF prevents business actions, attackers can still try using the HTTP transport layer to:

- Spawn many un-CONNECTed SockJS sessions.
- Spam malformed POSTs consuming CPU/parser memory.
- Hold streaming connections open for long periods.
- Create thousands of subscriptions post-CONNECT if quotas are missing.
- Flood the backend with retries or reconnect storms.

Enforce limits on concurrent sessions, payload sizes, headers, heartbeats/idle timeouts, rates per origin/user/IP, and message broker quotas. Logging raw frames can expose CSRF/bearer tokens, so apply redaction.

## 20. When Using Reactive/WebFlux: Do Not Copy the Servlet Exemption

Native Spring WebFlux WebSocket uses `WebSocketHandler`/`WebSocketSession` and reactive Spring Security `ServerHttpSecurity`. It **does not by default** include Servlet Spring SockJS `withSockJS()`/`@EnableWebSocketMessageBroker` and `CsrfChannelInterceptor` for STOMP CONNECT.

### 20.1. If Using Only Native WebFlux WebSocket

You can protect the HTTP handshake:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHandshakeSecurity {

    @Bean
    SecurityWebFilterChain securityChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

This code does not create a SockJS XHR POST transport, does not check Origin for the app, and does not automatically authorize native WebSocket text/binary messages. There is no reason to add an HTTP CSRF exemption for a nonexistent `/xhr_send` route.

### 20.2. If Using a Custom-Designed Reactive HTTP Fallback

If another solution uses HTTP POST to transport realtime messages on WebFlux:

- Use **Reactive `ServerWebExchangeMatcher`/`ServerHttpSecurity`** fitting your version; never copy Servlet `RequestMatcher`.
- Identify exact POST transport paths and side effects.
- Enforce authentication, Origin/same-site policies, token/first-message security, and matching message ACLs.
- Allow zero business actions before protocol authentication.
- Test with `WebTestClient` and real transport clients.
- Evaluate CSP/framing and cookie rules if iframes are involved.

Never claim the framework automatically provides STOMP CONNECT CSRF for a custom JSON-first-message protocol.

### 20.3. Per-Message Authorization in Native WebFlux

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface NativeRealtimeService {
    Mono<Void> authorizeAndHandle(
        Principal principal, String messageText
    );
}

class SecureReactiveHandler {

    static WebSocketHandler create(NativeRealtimeService service) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(frame ->
                        service.authorizeAndHandle(
                            principal, frame.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

This is an illustrative skeleton missing origin guard, handler mapping, outbound sending, backpressure, and JSON schema validation. Remember that **per-message protection** does not appear automatically merely because the HTTP handshake was authenticated.

## 21. Common Implementation Pitfalls

| Symptom | Potential Cause | How to Diagnose |
| --- | --- | --- |
| Native WebSocket works, XHR fallback POST 403 | HTTP CsrfFilter blocks transport POST | Network method/path, CSRF logs, matcher |
| Added `/ws/**` exemption then new `/ws/admin` API loses CSRF | Scope too broad | Switch to method+exact transport path matcher, regression tests |
| POST xhr_send matcher never matches | Proxy/context path/servletPath differs from assumption | Print test requests, check real servletPath/pathInfo |
| Matcher matches business routes | Shared namespace/faulty pattern | Separate namespaces, add negative tests |
| XHR POST passes HTTP CSRF yet CONNECT fails | Missing/wrong STOMP CONNECT CSRF | Native STOMP headers and expected-token context |
| CONNECTED yet user views another's order | Missing business object ACL | Check principal, tenant, order ownership |
| Cookie-less HTTP POST xhr_send processed by handler | Wrong auth chain | Check SecurityFilterChain order and authenticated rule |
| Unfamiliar site connects | Wide/missing Origin allowlist | Test with valid session from untrusted origin |
| Browser reports CORS on XHR | ACAO/ACAC/OPTIONS/gateway | HTTP CORS response; do not tweak CSRF matcher first |
| Browser reports frame blocked | Legacy iframe XFO/CSP | Iframe response and parent CSP |
| Native CONNECT missing CSRF passes | Security Messaging off/wrong context | Check `@EnableWebSocketSecurity` and negative tests |
| Valid JWT CONNECT bearer yet null principal | Custom interceptor out of order | Call setUser after verify, order before message authorization |
| SockJS /info returns 302 login | HTTP auth missing cookie or matching chain | Login, cookie scope, session |
| GET /ws/info OK, POST xhr_send 404 | Missing session ID/transport state | Use real SockJS client, multi-node routing |
| REST POST missing CSRF returns 200 | CSRF disabled globally or broad exemption | Regression test tokenless REST POST |
| `/api/csrf` returns token yet CONNECT mismatches | Session changed/different repository/handler | Check same session, masked/deferred token |
| Reconnect loops POST with stale token | Session/token rotation | beforeConnect refresh; stop retry when revoked |
| Gateway strips/rewrites Origin | Proxy config/header ownership | Check received Origin and trusted proxies |
| HTTP logs contain tokens | Raw headers/frames logged | Redact Cookie/Authorization/X-CSRF-TOKEN |
| WebFlux has no xhr_send | Native WebFlux lacks Servlet SockJS fallback | Do not apply this lesson's Servlet exemption |
| Socket keeps receiving messages post-logout | Missing session revocation/ACL revalidation | Close connections, check permissions before publishing |

### 21.1. Debugging Flow

~~~mermaid
flowchart TD
    A["Realtime failed"] --> B{"Which transport was chosen?"}
    B -- "Native WebSocket" --> C["HTTP Upgrade / Origin / Cookie / CSP / TLS"]
    B -- "SockJS XHR" --> D{"Is HTTP POST xhr_send blocked by CSRF?"}
    B -- "Legacy iframe" --> E["XFO/CSP framing and library"]
    D -- "Yes" --> F["Check method+path matcher; keep REST CSRF"]
    D -- "No" --> G["Auth, Origin, CORS, SockJS session state"]
    C --> H{"STOMP CONNECTED?"}
    E --> H
    F --> H
    G --> H
    H -- "No" --> I["Native CONNECT CSRF, Principal, token verifier"]
    H -- "Yes" --> J["SEND/SUBSCRIBE ACL, object ownership, outbound routing"]
~~~

Only add an exemption when you confirm HTTP `CsrfFilter` is rejecting a legitimate SockJS transport POST. If the issue is handshake auth or Origin, a CSRF exemption is not the answer.

## 22. Review Checklist Before Opening an Exemption

- [ ] Confirmed SockJS actually selects HTTP POST fallback, not solely native WebSocket.
- [ ] Confirmed the request is rejected by Servlet `CsrfFilter`, not CORS/auth/proxy/handler.
- [ ] Exempted **only the observed and supported HTTP method + transport path**.
- [ ] SockJS namespace is completely separate from REST/form/business actions.
- [ ] Matcher fails closed on malformed paths, path encoding, prefix collisions, and context paths.
- [ ] Never used `http.csrf().disable()` app-wide.
- [ ] `POST /api/**` and unsafe methods remain protected by HTTP CSRF when using cookie credentials.
- [ ] SockJS transport requests still traverse proper HTTP authentication and authorization.
- [ ] WebSocket/SockJS Origin allowlist is tight; never use wildcards to mask CSRF errors.
- [ ] Never rely on CORS alone to block all cross-origin POSTs from being sent.
- [ ] Session cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, Domain/Path.
- [ ] `@EnableWebSocketSecurity` enabled properly on Servlet/STOMP stack; CONNECT CSRF checked.
- [ ] Frontend sends CSRF token via **native STOMP CONNECT header** fetched from the right session.
- [ ] Zero business side effects before valid STOMP CONNECT and authentication.
- [ ] `AuthorizationManager<Message<?>>` is deny-by-default for SEND/SUBSCRIBE.
- [ ] Clients blocked from direct SEND to broker destinations carrying server notifications.
- [ ] Private subscriptions and services enforce object/tenant ACLs.
- [ ] Publishers/outbound routing never emit private data to public topics.
- [ ] Token expiry/logout/role revocation have session/subscription close/revalidation mechanisms.
- [ ] Iframe transports, if needed, have narrowly scoped XFO/CSP without opening admin pages.
- [ ] Reverse proxy/path rewrites, multi-node session stores, and cookie scopes tested.
- [ ] Rate limits, frame size limits, timeouts, connection quotas, and log redaction active.
- [ ] Matcher unit tests prove only the exact transport POST is exempted.
- [ ] HTTP integration tests prove REST CSRF still works.
- [ ] Browser/SockJS E2E test exercises **real XHR transport** and proves CONNECT token is still required.
- [ ] Negative tests verify **zero data leaks and zero side effects**.
- [ ] If using native WebFlux, never copy Servlet matchers or STOMP assumptions.

## 23. Applied Scenarios and Solutions

**Scenario 1 — HTTP 403 on xhr_send.** Browser is logged in, native WS works, yet SockJS `POST /ws/123/abc/xhr_send` gets 403. What should be done first?

**Solution:** Inspect request method/path and HTTP filter diagnostics to confirm `CsrfFilter` actually blocked it for a missing token. If so, consider an exemption for that exact transport route while preserving compensating layers; never disable CSRF app-wide.

**Scenario 2 — Dropping CSRF System-Wide.** A dev uses `http.csrf(csrf -> csrf.disable())` to make SockJS work. What is the risk?

**Solution:** Cookie-authenticated unsafe REST/form requests can lose CSRF protection. Exempt only transport requests proven necessary, keeping CSRF for APIs.

**Scenario 3 — Wildcard Matcher.** App uses `.ignoringRequestMatchers("/ws/**")` and later adds `POST /ws/admin/delete`. What can go wrong?

**Solution:** The new endpoint sits inside the CSRF-exempt scope despite being a business mutation. Separate namespaces and use a method+exact transport matcher with regression tests.

**Scenario 4 — Does the Exemption Open Anonymous Access?** `POST /ws/.../xhr_send` is CSRF-exempted. Can an unauthenticated user automatically establish a STOMP session?

**Solution:** No. `ignoringRequestMatchers` is not `permitAll`; HTTP authentication and STOMP CONNECT authentication/CSRF policies must still be enforced.

**Scenario 5 — Token on HTTP POST.** Client can send a token via STOMP CONNECT yet lacks HTTP `X-CSRF-TOKEN` on `xhr_send`. Are the two token checks identical?

**Solution:** No. HTTP `CsrfFilter` checks the HTTP request; Spring Security Messaging checks native STOMP CONNECT. Exempting the HTTP transport does not drop CONNECT CSRF.

**Scenario 6 — CONNECT Missing Token.** The HTTP POST transport passed, yet STOMP CONNECT omits CSRF. Should it receive CONNECTED?

**Solution:** No, when CONNECT CSRF policy requires it. That is the core compensating layer; test zero business side effects when the token is missing.

**Scenario 7 — Client Tests Only Native.** A native `WebSocketStompClient` integration test reaches CONNECTED. Does that prove the `xhr_send` CSRF exemption works?

**Solution:** Not yet. Exercise real SockJS XHR fallback to generate the transport HTTP POST, alongside matcher unit tests.

**Scenario 8 — Exempted HTTP POST Transport Does Not Return 200.** The matcher returns true yet the request returns 404 because the SockJS session does not exist. Is the matcher wrong?

**Solution:** Cannot conclude that. The CSRF exemption affects only the filter; the SockJS transport handler may reject missing sessions/paths/payloads. Test the full transport flow instead of firing an isolated POST.

**Scenario 9 — WebSocket Origin Differs from Frontend.** An unfamiliar site sends Alice's Cookie and a different `Origin`. Since transport CSRF is exempted, will it pass?

**Solution:** No under a browser-only policy. The Origin allowlist must block untrusted websites, backed by STOMP CONNECT CSRF/authentication and ACLs.

**Scenario 10 — Is Wildcard CORS Enough?** A dev puts `Access-Control-Allow-Origin: *` on XHR fallback, assuming compensating CSRF is done. Is that right?

**Solution:** No. CORS is not authentication; simple cross-origin requests can still be sent even without reading responses. Keep Origin/credentials security, CONNECT CSRF, and ACLs.

**Scenario 11 — Session Cookie SameSite.** Frontend and API use different subdomains yet are same-site. Can SameSite alone justify dropping Origin/CONNECT CSRF?

**Solution:** No. Same-site is not same-origin; cookies may be sent in same-site contexts. Keep a strict Origin allowlist and session-verified CONNECT tokens.

**Scenario 12 — Proxy Has Prefix.** Browser POSTs `/realtime/ws/.../xhr_send`; Spring matcher expects `/ws/.../xhr_send` and returns 403. How to fix?

**Solution:** Check actual post-proxy `servletPath`/`pathInfo`, context path, and servlet mapping; adjust the pattern deliberately. Never open `/**` as a quick patch.

**Scenario 13 — Dynamic Order.** Alice is CONNECTED, SENDs a lookup for Bob's order, and the service returns data. Is the transport CSRF exemption the sole cause?

**Solution:** No. The primary bug is missing object-level authorization; every command must verify principal/tenant/ownership in the service.

**Scenario 14 — Direct Broker SEND.** Client SENDs directly to `/topic/admin` and the broker broadcasts the message. Which layer needs tightening?

**Solution:** Inbound MESSAGE authorization must deny direct broker destinations, allowing clients to send application commands only through handlers/services.

**Scenario 15 — Another User's SUBSCRIBE.** Alice SUBSCRIBEs to Bob's order topic after CONNECTED. Does CONNECT CSRF block it?

**Solution:** CSRF does not grant subscription ACLs. Enforce per-topic/object/tenant permissions on SUBSCRIBE or before publishing, plus revocation mechanisms.

**Scenario 16 — Iframe Gets DENY.** A legacy browser reports `X-Frame-Options: DENY`. Should the CSRF matcher be changed?

**Solution:** No. That is a framing issue; relax XFO/CSP strictly on the iframe resource if needed and same-origin, keeping clickjacking protection on other pages.

**Scenario 17 — Multiple SecurityFilterChains.** The matcher exemption is configured in the API chain, yet SockJS POST hits another chain. Result?

**Solution:** The exemption may not apply. Check security matcher precedence; place the policy in the chain actually handling transport, keeping business APIs protected separately.

**Scenario 18 — Token-Only CONNECT.** An SPA sends JWT only in STOMP CONNECT; HTTP `/ws authenticated()` returns 401. Is the CSRF exemption too narrow?

**Solution:** No. HTTP handshake requires auth before native JWT arrives. Choose a consistent token-only architecture with a CONNECT verifier and reviewed CSRF strategy; never open REST CSRF.

**Scenario 19 — Logout.** Alice logs out yet her old WebSocket still receives messages. Does the exemption grant permanent permissions?

**Solution:** No, yet CONNECT/CSRF are only initial checks. You need session revocation, socket closing, or subscription/outbound revalidation when permissions change.

**Scenario 20 — Native WebFlux.** An app uses only WebFlux `WebSocketHandler` without SockJS XHR routes. Should a Servlet `SockJsXhrSendPostMatcher` be created?

**Solution:** No. There is no matching transport POST; protect the handshake and native frames per the Reactive stack. If using a custom Reactive HTTP fallback, use `ServerWebExchangeMatcher` and its own policy.

---

**Remember:** **Exempting HTTP CSRF for a SockJS transport is a conditional exception, not disabling CSRF protection app-wide.** Only verified transport HTTP POSTs (e.g., `/ws/{server}/{session}/xhr_send`) should be exempted via a matcher checking **method and path**; unsafe REST/form requests still need HTTP CSRF. Compensating controls must include **Origin allowlists, HTTP authentication, CSRF at STOMP CONNECT, deny-by-default message authorization, object/tenant ACLs, and resource/lifecycle limits**. Because the HTTP exemption does not provide identical per-POST token checks, negative E2E tests must prove zero business mutations occur before CONNECT and zero data leaks occur afterward. For SockJS legacy iframes, CSP/XFO are a separate layer; for native WebFlux, never copy Servlet policies when no matching SockJS transport exists.
