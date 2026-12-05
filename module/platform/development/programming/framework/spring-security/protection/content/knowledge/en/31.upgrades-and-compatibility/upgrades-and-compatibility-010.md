# Migrating Legacy WebSocket Configurations to Supported Models

## 1. Context of the Upgrade

This lesson belongs to the **Upgrades and Compatibility** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module focuses on HTTP and browser defense layers in Spring Security—from CSRF, CORS, security headers, CSP, HSTS, and the HTTP firewall to sessions—across both Servlet and Reactive. In this topic, the specific problem is **upgrading WebSocket/STOMP security in a Servlet application** while preserving existing authentication, authorization, and cross-origin protections.

Many Spring MVC projects previously secured STOMP by extending **AbstractSecurityWebSocketMessageBrokerConfigurer** and declaring rules in **MessageSecurityMetadataSourceRegistry**. Spring Security 5.8 introduced configuration via **AuthorizationManager**, combining the **@EnableWebSocketSecurity** annotation with an **AuthorizationManager<Message<?>>** bean. The legacy APIs were removed in Spring Security 7, so inheritance-based configuration is no longer a viable upgrade path.

The migration goal is to preserve the security contract across these boundaries:

1. The HTTP request initiating the **WebSocket handshake** must be authenticated, and only allowed origins may be accepted.
2. STOMP **CONNECT** must carry authentication inherited properly from HTTP and a valid CSRF token by default.
3. Every **SEND/MESSAGE** or **SUBSCRIBE** frame must be checked by frame type, destination, and user role/resource permissions.
4. Clients must never send directly to broker-only destinations or subscribe to another user's data.
5. Session, cookie, HTTPS, reverse-proxy, and frontend protections must continue functioning after changing the authorization mechanism.

**Scope limitation:** this Spring Security WebSocket message-broker configuration targets **Spring Messaging/STOMP over WebSocket in the Servlet stack**. It does not automatically protect raw JSR-356 WebSocket handlers, WebFlux `WebSocketHandler`, or external brokers connected via custom protocols. Those environments require their own dedicated protection designs.

## 2. Identifying Legacy APIs and Upgrade Targets

| Project status | Common APIs | Action |
|---|---|---|
| Legacy app before Spring Security 5.8 | `AbstractSecurityWebSocketMessageBrokerConfigurer`, `configureInbound`, `MessageSecurityMetadataSourceRegistry` | Migrate rules to `AuthorizationManager` and re-test |
| Spring Security 5.8 and 6.x | Legacy APIs deprecated; `AuthorizationManager` and `@EnableWebSocketSecurity` available | Migrate incrementally ahead of the next major upgrade |
| Spring Security 7 and later | Both legacy configuration classes removed | Use `@EnableWebSocketSecurity` and `AuthorizationManager<Message<?>>`, or officially documented messaging extensions |
| Plain WebSocket without STOMP/Spring Messaging | `WebSocketHandler`/JSR-356 or custom frame handling | Design handshake and message controls separately; never apply STOMP config mechanically |

These milestones refer to **Spring Security** and do not imply every Spring Boot version is compatible with every Spring Security version. During an upgrade, select a dependency set and Java/Jakarta baseline matching the official BOM or compatibility guide for your deployed release.

### Two Independent Protection Layers

A STOMP-over-WebSocket connection undergoes at least two distinct security evaluations:

~~~mermaid
sequenceDiagram
    actor U as Browser
    participant H as HTTP SecurityFilterChain
    participant W as WebSocket / STOMP
    participant M as Spring Messaging inbound
    U->>H: HTTP GET /ws + cookie + Origin (Upgrade)
    H->>H: Check authentication and HTTP policies
    H->>W: Accept handshake when valid
    U->>W: STOMP CONNECT with native CSRF header
    W->>M: Check CONNECT CSRF and Principal
    M-->>U: STOMP CONNECTED when accepted
    U->>M: STOMP SEND /app/chat.send
    M->>M: AuthorizationManager for MESSAGE
    U->>M: STOMP SUBSCRIBE /topic/rooms/general
    M->>M: AuthorizationManager for SUBSCRIBE
~~~

**SecurityFilterChain** protects the HTTP handshake; **WebSocket message authorization** protects inbound frames after the connection upgrades. A successful handshake never grants blanket permission to send to or subscribe to arbitrary destinations.

## 3. Legacy Configuration Example Before Migration

This is a **historical** example solely for recognizing structures that must be migrated. Never copy it into a Spring Security 7 project:

~~~java
// Legacy code: illustrates config before migrating to AuthorizationManager.
@Configuration
public class LegacyWebSocketSecurityConfig
        extends AbstractSecurityWebSocketMessageBrokerConfigurer {

    @Override
    protected void configureInbound(
            MessageSecurityMetadataSourceRegistry messages) {
        messages
            .nullDestMatcher().authenticated()
            .simpDestMatchers("/app/chat.send").hasRole("USER")
            .simpSubscribeDestMatchers(
                "/topic/rooms/*", "/user/queue/**"
            ).hasRole("USER")
            .simpTypeMatchers(
                SimpMessageType.MESSAGE, SimpMessageType.SUBSCRIBE
            ).denyAll()
            .anyMessage().denyAll();
    }
}
~~~

Read legacy rules **in order**, as the first matching matcher can decide the outcome. The example requires senders/subscribers to have `ROLE_USER` and denies any unlisted `MESSAGE`/`SUBSCRIBE` frames.

Items typically inventoried before replacing:

- Handshake paths like `/ws`, `/chat`, `/socket`, or SockJS paths `/ws/**`.
- Application prefixes like `/app/**`, broker prefixes like `/topic/**` and `/queue/**`, and user destination prefix `/user/**`.
- Rules using `nullDestMatcher`, `simpDestMatchers`, `simpSubscribeDestMatchers`, `simpTypeMatchers`, and `anyMessage`.
- Any SpEL expressions, custom `PermissionEvaluator`, or `SecurityExpressionHandler` from the legacy config.
- Authentication sources from session cookies, SSO, tokens, and HTTP login/logout handling.
- Client CSRF token transmission in `CONNECT` frames, including over SockJS fallback transports.
- Allowed cross-origin endpoints, reverse proxies, WSS, and broker relay routes.

Do not merely search for deprecated classes and delete them. Preserve evidence of **permissions per frame type**, because mis-converting a matcher can allow clients to send directly to broker topics or subscribe to unauthorized queues.

## 4. Separating STOMP Transport Config from Security Config

Spring Framework registers STOMP endpoints, application destinations, and broker prefixes. Spring Security handles authentication and authorization. When removing legacy security inheritance, keep STOMP routing inside a Spring Messaging configuration class.

Example chat application with handshake endpoint `/ws`:

~~~java
package example.chat;

import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
public class StompTransportConfig
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        // Never open wildcard origins out of habit.
        registry.addEndpoint("/ws");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setUserDestinationPrefix("/user");
    }
}
~~~

In this configuration:

- Clients open WebSocket on `/ws` and then send STOMP frames.
- `SEND` frames to `/app/chat.send` route to application handlers annotated with `@MessageMapping("/chat.send")`.
- `/topic/**` and `/queue/**` destinations are handled by the simple broker; clients normally **SUBSCRIBE** there when authorized.
- User destinations `/user/queue/**` route private messages to the matching session/user; using this prefix **does not replace** subscription permission checks.
- The simple broker suits basic environments, not distributed/clustered guarantees or full external broker features.

If SockJS is needed, swap the registration below and re-test HTTP CSRF and framing policies:

~~~java
registry.addEndpoint("/ws").withSockJS();
~~~

**Origin note:** endpoints restrict origins by default per Spring WebSocket policy. If the product genuinely requires a cross-origin frontend, explicitly configure trusted origins/patterns—for example `setAllowedOriginPatterns("https://app.example.test")`—and test the real handshake. Never confuse WebSocket `Origin` checks with standard `fetch` CORS preflight.

## 5. Migrating to `@EnableWebSocketSecurity` and `AuthorizationManager`

Supported releases use an `AuthorizationManager<Message<?>>` bean with `MessageMatcherDelegatingAuthorizationManager.Builder`:

~~~java
package example.chat;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageType;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.config.annotation.web.socket.EnableWebSocketSecurity;
import org.springframework.security.messaging.access.intercept.MessageMatcherDelegatingAuthorizationManager;

@Configuration
@EnableWebSocketSecurity
public class StompMessageSecurityConfig {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
            MessageMatcherDelegatingAuthorizationManager.Builder messages) {

        messages
            .nullDestMatcher().authenticated()
            .simpMessageDestMatchers("/app/chat.send").hasRole("USER")
            .simpSubscribeDestMatchers(
                "/topic/rooms/*", "/user/queue/**"
            ).hasRole("USER")
            .simpTypeMatchers(
                SimpMessageType.MESSAGE, SimpMessageType.SUBSCRIBE
            ).denyAll()
            .anyMessage().denyAll();

        return messages.build();
    }
}
~~~

Matchers and behavior here:

| New configuration | Covered frames | Meaning |
|---|---|---|
| `nullDestMatcher().authenticated()` | `CONNECT`/`DISCONNECT` and frames lacking a matching destination | Requires an authenticated user; `CONNECT` CSRF is additionally checked by STOMP protection |
| `simpMessageDestMatchers("/app/chat.send").hasRole("USER")` | `MESSAGE` sent to the application | Only `ROLE_USER` may send chat messages to the handler |
| `simpSubscribeDestMatchers("/topic/rooms/*", "/user/queue/**").hasRole("USER")` | `SUBSCRIBE` | Only `ROLE_USER` may subscribe to permitted destinations |
| `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()` | Remaining `MESSAGE` or `SUBSCRIBE` | Denies sending or subscribing to undeclared destinations |
| `anyMessage().denyAll()` | Any other unmatched frame | Deny-by-default fallback policy |

**Why use `simpMessageDestMatchers` instead of `simpDestMatchers`?** `simpDestMatchers` matches destinations regardless of `SimpMessageType`, whereas `simpMessageDestMatchers` matches `MESSAGE` only. For `/app/**` destinations meant for client `SEND`, tightening by frame type reduces the risk of unintended `SUBSCRIBE` access. If the goal is preserving exact legacy semantics for both `MESSAGE` and `SUBSCRIBE`, retain `simpDestMatchers` with tests confirming impact; changing matcher types is a policy change requiring review.

**Rule order matters.** Putting `anyMessage().authenticated()` first renders subsequent `denyAll` rules ineffective. Putting a broad `simpDestMatchers("/topic/**").authenticated()` lets clients `SEND` directly to broker prefixes; the common safe pattern allows `SUBSCRIBE` only on needed topics while denying direct `MESSAGE` frames to the broker.

### HTTP Handshake Authentication Remains Separate Configuration

For a session/form-login model, a simple `SecurityFilterChain` requires users to authenticate before reaching the endpoint:

~~~java
package example.chat;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login").permitAll()
                .requestMatchers("/ws", "/ws/**").authenticated()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
~~~

The code above illustrates a cookie-session setup. After login, the browser stores the session cookie per server/container config; when opening WebSocket, the handshake request sends that valid cookie and Spring WebSocket inherits the `Principal` from `HttpServletRequest`. Never expect native STOMP `login`/`passcode` headers alone to create Spring Security `Authentication`: they do not automatically replace configured HTTP login.

For stateless bearer tokens, OAuth2, or frontend tokens, design handshake/channel authentication explicitly. Browser WebSocket APIs do not allow setting arbitrary HTTP `Authorization` headers on handshakes like `fetch`; if passing tokens in STOMP `CONNECT`, implement a custom channel interceptor and test trust boundaries thoroughly. Never put sensitive JWTs into query strings just to pass them through a WebSocket URL.

## 6. Preserving CSRF Protection on STOMP `CONNECT`

Unlike standard `fetch`, WebSockets are not constrained by the browser's Same-Origin Policy in the same way. An external page can attempt to open a WebSocket to your server, and the browser may automatically attach cookies per cookie policy. Therefore, **Origin validation at handshake and CSRF tokens on STOMP `CONNECT`** must work together.

When using `@EnableWebSocketSecurity` in typical setups, Spring Security requires a **valid CSRF token in the native STOMP headers of the `CONNECT` frame**. An HTTP header on the handshake request does not replace STOMP CSRF.

For SPAs, the server can expose a same-origin endpoint for authenticated users to fetch the current token:

~~~java
package example.chat;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfEndpoint {
    @GetMapping("/csrf")
    CsrfToken csrf(CsrfToken token) {
        return token;
    }
}
~~~

Frontend example using `@stomp/stompjs`:

~~~javascript
async function connectStomp() {
    const response = await fetch("/csrf", {
        credentials: "same-origin",
        cache: "no-store"
    });
    if (!response.ok) {
        throw new Error("Failed to fetch CSRF token");
    }
    const csrf = await response.json();

    const client = new StompJs.Client({
        brokerURL: "wss://" + window.location.host + "/ws",
        connectHeaders: {
            [csrf.headerName]: csrf.token
        },
        reconnectDelay: 5000
    });

    client.onConnect = () => {
        client.subscribe("/topic/rooms/general", onMessageReceived);
    };
    client.activate();
    return client;
}
~~~

This is an illustrative integration: `StompJs` and `onMessageReceived` must be provided by the frontend. Protect `/csrf` so it responds only to authorized origins/users and is never publicly cached. Pair this with your `CsrfTokenRepository`, CSRF request handler, token rotation on login/logout, and reconnect logic. If the frontend lives on another origin, design token exchange safely across cross-origin boundaries with valid CORS/credentials.

**Three CSRF boundaries to distinguish:**

1. HTTP `POST`/`PUT`/`DELETE` through the Servlet CSRF filter remains protected per `HttpSecurity`.
2. STOMP `CONNECT` is verified for CSRF at the messaging layer when WebSocket Security is enabled.
3. With **SockJS HTTP fallbacks**, `POST` requests made by the transport may need an HTTP CSRF exemption **scoped strictly to the transport path**, while keeping CSRF enforcement on STOMP `CONNECT`.

A narrowly scoped Servlet exemption when SockJS genuinely requires it:

~~~java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/ws/**")
);
~~~

This exemption is **not a default for every WebSocket app**; apply it only after verifying the exact SockJS paths. Never use `csrf.disable()` application-wide or extend the exemption to other business controllers. If standard WebSocket works without fallbacks, consider omitting SockJS to reduce complexity.

Per Spring Security guidance, versions using `@EnableWebSocketSecurity` may not expose a direct Java config switch to disable **STOMP `CONNECT` CSRF**. When special cross-origin connections are required, check your exact version and official extension points; never assume a legacy `sameOriginDisabled()` method still exists. Disabling or replacing `CONNECT` CSRF must be paired with strong origin/authentication verification and tests against cross-site WebSocket hijacking.

## 7. Controlling `SEND`, `SUBSCRIBE`, and User Destinations Properly

Migrating APIs while keeping a naive rule like `anyMessage().authenticated()` lets any logged-in user send to non-client destinations or subscribe to unauthorized data.

In our chat example:

| Client STOMP frame | Destination | Permission in example | Why |
|---|---|---|---|
| `CONNECT` | No destination | Authenticated + valid CSRF | Establishes connection with a trusted `Principal` |
| `SEND` | `/app/chat.send` | `ROLE_USER` | Dispatches message to application controller |
| `SUBSCRIBE` | `/topic/rooms/general` | `ROLE_USER` | Subscribes to channel permitted by example policy |
| `SUBSCRIBE` | `/user/queue/notifications` | `ROLE_USER` | Subscribes to user-destination queue |
| `SEND` | `/topic/rooms/general` | Denied | Clients must not publish as the broker |
| `SUBSCRIBE` | `/queue/private-user` | Denied | Prevents clients from bypassing user-destination prefixes |
| `SEND` | `/app/admin.delete` | Denied | Unlisted, avoiding exposing unintended handlers |
| `SUBSCRIBE` | `/topic/rooms/general` unauthenticated | Denied | Lacks `ROLE_USER` |

**Pay close attention to data-level authorization:** the `ROLE_USER` rule on `/topic/rooms/*` in the example checks only a role—it **does not check per-room membership**. If room X is private, verify the user's permission for X using a dedicated `AuthorizationManager` or service logic. Never trust a client-supplied destination string as proof the user can read that room.

Example controller reading sender identity from `Principal` instead of trusting a username field in the payload:

~~~java
package example.chat;

import java.security.Principal;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;

@Controller
class ChatMessageController {

    @MessageMapping("/chat.send")
    void send(ChatRequest body, Principal principal) {
        // Read verified identity from principal.getName().
        // Check room access permissions against server-side data.
        // Never trust senderName or roles sent by the client in body.
    }
}
~~~

`ChatRequest` is an application-defined DTO. This skeleton illustrates where business checks belong; persistence and broadcasting logic are omitted.

Spring Security enforces message authorization on **`clientInboundChannel`**. It does not automatically re-authorize every outbound message on `clientOutboundChannel`. Lock down `SUBSCRIBE`, validate destinations, and target recipients carefully when broadcasting from the server. Test subscribing directly to broker prefixes and another account's user queue to catch overly broad rules.

## 8. Migrating SpEL Expressions and Custom Permissions

Legacy applications may use access expressions like `hasRole('ADMIN')`, `hasPermission(...)`, or a custom `SecurityExpressionHandler` on the old registry. When moving to `AuthorizationManager`, distinguish:

- **Simple rules:** use `hasRole`, `hasAuthority`, `authenticated`, `permitAll`, or `denyAll` directly on the builder.
- **Rules based on dynamic destinations or business data:** implement `AuthorizationManager<MessageAuthorizationContext<?>>` checking resources and `Principal` against server-side data, with dedicated unit tests.
- **Complex SpEL expressions hard to replace immediately:** use the expression integration supported by the **running version's** documentation as an interim step, then refactor to clear, independently testable implementations.

Example requiring `ROLE_ADMIN` for admin subscriptions:

~~~java
messages
    .simpSubscribeDestMatchers("/topic/admin/**").hasRole("ADMIN")
    .simpSubscribeDestMatchers("/topic/rooms/*").hasRole("USER")
    .simpTypeMatchers(
        SimpMessageType.MESSAGE, SimpMessageType.SUBSCRIBE
    ).denyAll();
~~~

For `/topic/rooms/{roomId}` subscriptions, if policy requires **room membership**, `hasRole("USER")` alone is insufficient. A custom `AuthorizationManager` can extract the principal and `roomId`, verify server-side membership, and return grant/deny. Also define behavior when a user is locked out, removed from a room, or holds an open connection after permissions change.

In particular, extensions subclassing `AbstractSecurityExpressionHandler` and overriding `createEvaluationContextInternal` or `createSecurityExpressionRoot` are not invoked the old way under `AuthorizationManager`. Migrating those requires redesigning the evaluation logic rather than merely updating imports.

## 9. Do Not Confuse Servlet STOMP with Reactive WebSocket

The Spring Security HTTP Protection module also covers Reactive. However, the model here **cannot be dropped verbatim into WebFlux**:

| Platform | Typical approach | What cannot be copied verbatim |
|---|---|---|
| Spring MVC + Spring Messaging/STOMP | `@EnableWebSocketMessageBroker` + `@EnableWebSocketSecurity` + `AuthorizationManager<Message<?>>` | This is the model covered in this lesson |
| Plain Spring MVC `WebSocketHandler` | HTTP handshake + handshake interceptor + app-defined frame rules | Has no built-in STOMP destination/message matchers |
| JSR-356 WebSocket endpoint | Custom integration for handshake and messages | Spring Security does not automatically authorize messages on arbitrary JSR-356 endpoints |
| Spring WebFlux `WebSocketHandler` | `SecurityWebFilterChain` secures HTTP; separate Reactive WebSocket logic | Does not use Servlet `HttpSecurity`/`AbstractSecurityWebSocketMessageBrokerConfigurer` |
| External broker via relay | Protect inbound STOMP in app plus corresponding broker ACLs | Brokers have their own accounts, destinations, and connection controls |

Clarify the protocol, framework, and enforcement point before choosing a configuration. Systems using RSocket, GraphQL subscriptions, or other messaging protocols must consult their respective security mechanisms.

## 10. Accompanying Changes When Upgrading the System

### 10.1. Spring Boot, Java, and Jakarta

Bumping Spring Security's major version often pulls in changes to Spring Framework, Spring Boot, Servlet APIs (`javax.servlet` vs. `jakarta.servlet` across generations), Java baselines, and test dependencies. Align versions consistently via your project BOM. Avoid fixing deprecated WebSocket classes while manually mixing 5.x, 6.x, and 7.x dependencies into a conflicting classpath.

### 10.2. HTTP Security and CSRF Must Remain Active

Updating inbound messaging security does not replace `HttpSecurity` for login, logout, session fixation, security headers, HTTPS redirects, HSTS, CSP, CORS, cookies, and the HTTP firewall. With cookie sessions, the HTTP handshake must use the same trusted authentication and session store. STOMP `CONNECT` CSRF is an extra layer—not a replacement for HTTP endpoint protection.

### 10.3. Reverse Proxies Must Support Upgrade

Proxies must forward HTTP `Upgrade`/`Connection` headers properly alongside public host, scheme, and port. Clients should connect via **`wss://`** on HTTPS pages. Mishandled `Forwarded`, `X-Forwarded-Proto`, or timeouts can break connections or trigger redirect loops even when MockMvc authorization rules pass.

### 10.4. Long-Lived Sessions and Connections

WebSockets remain open after the handshake; changes to login state, logout, or permissions while a connection is open may not immediately update the cached `Principal`. Design a strategy to close connections on logout, re-authenticate on reconnect, and verify business permissions on critical messages rather than authenticating only once upfront.

### 10.5. SockJS Fallbacks and Frame Options

Some legacy SockJS transports rely on iframes. If used, default CSP `frame-ancestors` or `X-Frame-Options` can block valid SockJS frames. Only when necessary, adjust `SAMEORIGIN` or CSP appropriately with clickjacking tests. Never disable all frame protections over an undiagnosed fallback error.

## 11. Pre- and Post-Migration Testing Strategy

You cannot declare “WebSocket is secure” merely because the project compiles with `@EnableWebSocketSecurity`. Run a **behavioral matrix** on both old and new versions:

| ID | Action | Expectation |
|---|---|---|
| W01 | Handshake `/ws` without valid session | Blocked by HTTP policy; no authenticated STOMP connection granted |
| W02 | Handshake with valid session | Correct `Principal`; allowed `Origin` accepted |
| W03 | Handshake with disallowed `Origin` | Rejected per endpoint configuration |
| W04 | STOMP `CONNECT` missing native CSRF header | Fails to connect under default policy |
| W05 | STOMP `CONNECT` with invalid or expired CSRF | Rejected; no active subscriptions |
| W06 | STOMP `CONNECT` with valid CSRF/session token | `CONNECTED`, then frame permissions enforced |
| W07 | `ROLE_USER` `SEND` `/app/chat.send` | Passes authorization; controller invoked for valid payload |
| W08 | `ROLE_USER` `SUBSCRIBE` `/topic/rooms/general` | Accepted per example policy |
| W09 | Anonymous `SUBSCRIBE` `/topic/rooms/general` | Rejected |
| W10 | Client `SEND` `/topic/rooms/general` | Rejected (broker prefix not open to client sends) |
| W11 | Client `SUBSCRIBE` `/queue/private-user` | Rejected |
| W12 | Client `SEND` `/app/admin.delete` | Rejected as unlisted |
| W13 | User A tries `SUBSCRIBE` to user B's private queue | Receives none of B's messages |
| W14 | Non-member tries subscribing to private room | Rejected by additional membership check |
| W15 | Logout then attempt reconnect with old session | Unauthenticated; tokens and sessions revoked per design |
| W16 | SockJS HTTP fallback, if supported | Valid connection succeeds with STOMP CSRF; HTTP CSRF remains on normal APIs |
| W17 | `wss://` behind reverse proxy | Upgrade, `Origin`, cookies, and public scheme align |
| W18 | Paths matching no explicit rule | Denied; no overly broad default destination open |

### Appropriate Test Layers

**`AuthorizationManager` unit tests:** build messages with matching `SimpMessageType` and destinations, supply `Authentication` with or without `ROLE_USER`, and assert decisions. Test every matcher and rule order; no real socket is needed.

**Spring Messaging integration tests:** boot the app with a test broker, connect via `WebSocketStompClient` using a real authenticated session, send `CONNECT` with/without CSRF tokens, and exercise `SEND` and `SUBSCRIBE`. Inspect controller calls, subscriptions, and security events. Never stop at HTTP `101` handshake checks, since a valid handshake does not prove STOMP `CONNECT` or inbound authorization works.

**Browser end-to-end:** log in via the UI, obtain CSRF tokens like a real client, connect over `wss://`, subscribe, reload/reconnect, log out, and attempt access again. Inspect cookies/`SameSite`/`Secure`, Network, and `Origin`.

**Proxy/broker integration:** run through production-like TLS termination and public routing. With a broker relay, also verify broker credentials, publish/subscribe ACLs, network errors, and reconnect handling. Spring Security on `clientInboundChannel` does not enforce every external broker rule.

### Run the Same Matrix Against Both Versions

While the legacy branch still runs, record inputs, statuses, and logs for W01–W18. Re-run on the migrated branch and diff results. If a case changed from “previously allowed, now blocked”, verify whether it is an intentional policy tightening or a migration bug; if “previously blocked, now allowed”, treat it as a bug to investigate before release.

## 12. Common Error Diagnosis

| Symptom | Likely cause | Verification and resolution |
|---|---|---|
| Compile error: `AbstractSecurityWebSocketMessageBrokerConfigurer` not found | Upgraded to Spring Security 7 with legacy API still in code | Migrate to `@EnableWebSocketSecurity` and `AuthorizationManager` |
| HTTP 101 succeeds yet STOMP `CONNECT` fails | Missing/invalid native CSRF header or invalid `Principal` | Inspect STOMP `CONNECT` headers and session; look beyond handshake |
| Cross-origin frontend connection rejected | Origin policy differs from API CORS | Inspect real `Origin`, allowed origins, and cross-site design |
| Mock HTTP API works yet WebSocket is unauthenticated | Handshake lacks cookies/`Principal`, or client relies on STOMP login headers | Check `SecurityFilterChain` and actual handshake request |
| `SEND` `/app/chat.send` rejected | Wrong matcher type/destination, missing role, or different app prefix | Check `SimpMessageType`, destination, and session authorities |
| `SUBSCRIBE` `/topic/rooms/general` rejected | Missing `simpSubscribeDestMatchers` or mismatched pattern | Check rule order, destination, and `SUBSCRIBE` type |
| Users can `SEND` directly to `/topic/**` | Policy checks only `authenticated` without frame types | Permit `MESSAGE` only to `/app/**`; deny `MESSAGE` to broker prefixes |
| User A sees User B's messages | Overly broad subscription without user-destination or membership checks | Tighten subscriptions; enforce per-user/resource checks server-side |
| SockJS fallback `POST` returns 403 | HTTP CSRF blocking transport or missing STOMP CSRF | Separate layers; add narrow HTTP CSRF exemption for SockJS path only if needed |
| Production `wss://` fails behind proxy | Missing Upgrade headers, TLS, forwarded scheme/host, or timeouts | Inspect proxied request and container upgrade logs |
| Old connections still receive messages after logout | Long-lived WebSocket session was never closed | Close active sessions on logout, require re-auth, and re-check permissions |
| Custom SpEL rules stop working as before | Extension relied on legacy expression handler | Write a dedicated `AuthorizationManager` or supported adapter |
| Tests pass with mock `Principal` yet browsers fail | Tests skipped real login, cookies, and CSRF | Add `WebSocketStompClient`/browser tests with real sessions |

When diagnosing, specify whether failure occurred at **HTTP handshake, STOMP `CONNECT`, `MESSAGE`, `SUBSCRIBE`, or broker response**. Each point has different defenses and evidence; the same symptom “WebSocket won't connect” can stem from TLS, origin, authentication, or CSRF.

## 13. Controlled Migration Process

1. **Lock target versions:** verify the compatibility matrix across Spring Boot/Spring Security/Spring Framework and `spring-messaging`/`spring-websocket`.
2. **Freeze the contract:** document handshake URLs, prefixes, message types, roles, custom expressions, room memberships, and Origin/CSRF requirements; capture the baseline test matrix.
3. **Separate transport configuration:** use `WebSocketMessageBrokerConfigurer` for endpoints and brokers; ensure removing the legacy security class does not drop registrations.
4. **Swap security APIs:** remove `AbstractSecurityWebSocketMessageBrokerConfigurer`; add `@EnableWebSocketSecurity` and an `AuthorizationManager<Message<?>>` bean; migrate rules in order, tightening by frame type intentionally.
5. **Migrate custom expressions:** move simple rules to the builder; write unit-tested `AuthorizationManager` beans for dynamic data permissions.
6. **Preserve handshake auth and STOMP CSRF:** verify session cookies/`Principal`, CSRF bootstrap endpoints, native `CONNECT` headers, and strictly scoped SockJS HTTP exemptions if required.
7. **Run multi-layer tests:** `AuthorizationManager` unit tests, messaging integration tests, browser tests with cookies/CSRF, `wss://`/proxy environments, and broker relays.
8. **Deploy with observability:** monitor handshake failures, rejected `CONNECT`s, HTTP 403s, authorization denials, reconnect rates, and redacted logs.
9. **Prepared rollback:** retain the ability to revert the application and compatible dependency set; never treat re-enabling classes removed in the new runtime as a valid rollback.

### Post-Migration Configuration Review

A review checklist should confirm:

- Only **one authorization registration** governs the inbound channel.
- `SecurityFilterChain` covers handshake URLs accurately, including SockJS paths if used.
- STOMP `CONNECT` requires CSRF and clients send the native header per current token policy.
- `MESSAGE` reaches only intended application destinations; broker prefixes deny direct `SEND`.
- `SUBSCRIBE` separates user/topic paths and enforces membership on private data.
- Messages matching no rule are denied per policy.
- Frontends handle reconnects, logout, session expiry, and 403/close events cleanly.
- Proxies forward HTTPS/`wss`, `Origin`, and `Upgrade` accurately, with appropriate session cookie attributes.

## 14. Hands-On Exercise: Upgrading a Legacy Chat Config

**Scenario:** a Spring MVC app on an older Spring Security version extends `AbstractSecurityWebSocketMessageBrokerConfigurer`. Chat clients use session cookies, endpoint `/ws` (with SockJS fallback), send to `/app/chat.send`, and subscribe to `/topic/rooms/{roomId}` and `/user/queue/notifications`. The team is upgrading to Spring Security 7; chat rooms can be internally public or private rooms requiring membership.

**Tasks:**

1. Rewrite `SecurityFilterChain` for the handshake and separate `WebSocketMessageBrokerConfigurer`.
2. Replace the legacy class with `@EnableWebSocketSecurity` and an `AuthorizationManager<Message<?>>` bean.
3. Permit only `ROLE_USER` to `SEND` `MESSAGE` to `/app/chat.send`; deny direct `SEND` to `/topic/**` or `/queue/**`.
4. Permit only `ROLE_USER` to `SUBSCRIBE` to `/user/queue/notifications`; for private rooms, add an `AuthorizationManager` checking membership by `roomId`.
5. Preserve STOMP `CONNECT` CSRF. For SockJS, evaluate an HTTP CSRF exemption scoped to `/ws/**` without disabling CSRF on other APIs.
6. Test unauthenticated clients, insufficient roles, invalid CSRF tokens, cross-room subscriptions, logout/reconnect, and reverse-proxy connections.
7. Compare security outcomes before and after upgrading, justifying every intentional change.

**Completion criteria:** the new config no longer depends on either removed legacy class, prevents clients from sending directly to broker destinations, allows only authorized subscriptions, enforces `CONNECT` CSRF, uses a valid handshake `Principal`, and passes the STOMP/browser/proxy test matrix. Never treat successful compilation as a substitute for behavioral testing.

## Version-Accurate Reference Documentation

- [Spring Security Reference – WebSocket Security](https://docs.spring.io/spring-security/reference/servlet/integrations/websocket.html): HTTP auth, inbound authorization, `CONNECT` CSRF, SockJS, and migration.
- [Spring Security API – EnableWebSocketSecurity](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/config/annotation/web/socket/EnableWebSocketSecurity.html): annotation and `AuthorizationManager` bean.
- [Spring Security API – MessageMatcherDelegatingAuthorizationManager.Builder](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/messaging/access/intercept/MessageMatcherDelegatingAuthorizationManager.Builder.html): matchers distinguishing destination and message type.
- [Spring Framework Reference – Enable STOMP](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/enable.html): endpoint and broker routing config.

When consulting documentation, select the reference branch matching your deployed version, as APIs and migration examples may differ across 5.8, 6.x, and 7.x.
