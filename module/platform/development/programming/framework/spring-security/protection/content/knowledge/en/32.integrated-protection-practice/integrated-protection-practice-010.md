# Protecting STOMP CONNECT and Authorizing Connection Messages

## 1. Practice Context and Expected Outcomes

This lesson belongs to the **Integrated Practice** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Beyond protecting HTTP requests with CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, and sessions, a Spring Security application must also guard **WebSocket connections and every STOMP frame flowing across them**.

Scenario: A portal at `https://portal.example.test` provides real-time chat and notifications. Users log in with session cookies, open a WebSocket at `wss://portal.example.test/ws`, send payloads to `/app/chat.send`, subscribe to public authenticated announcements at `/topic/general`, and receive private replies at `/user/queue/replies`. The server runs Spring MVC and Spring Messaging with STOMP. `example.test` domains are illustrative only.

**Learning objectives:**

1. Distinguish the HTTP handshake, STOMP `CONNECT`, and STOMP `SEND`/`SUBSCRIBE`, identifying which component secures each step.
2. Apply user authentication from the HTTP session, restrict `Origin`, and verify CSRF tokens in **STOMP `CONNECT` native headers**.
3. Use `@EnableWebSocketSecurity` and `AuthorizationManager<Message<?>>` to permit only valid send and subscribe actions.
4. Prevent clients from sending directly to broker destinations, reading unauthorized queues, or spoofing senders in payloads.
5. Design tests covering both valid and rejected frames across real handshakes, `CONNECT`, messaging, and subscriptions.
6. Diagnose common failures across HTTP CSRF, SockJS, proxies, sessions, CORS/CSP, and Reactive stacks.

**Completion criteria:** Legitimate browsers can connect, send, and receive the right data; unauthenticated callers, untrusted origins, `CONNECT` frames with missing/invalid CSRF, and unauthorized destinations are blocked at their respective layers. Conclusions must rest on observable HTTP, STOMP, and business-state evidence.

## 2. Why Does WebSocket Need Dedicated Protection?

In standard HTTP, every request passes through a Spring Security filter chain. With WebSockets, the server handles an initial HTTP handshake, after which a long-lived bidirectional channel exchanges many STOMP frames. Receiving `101 Switching Protocols` proves only that the WebSocket upgrade succeeded; **it does not prove STOMP `CONNECT` was accepted**.

~~~mermaid
sequenceDiagram
    participant Browser as Browser
    participant HTTP as HTTP Security / Handshake
    participant Inbound as clientInboundChannel
    participant Auth as Spring Messaging Security
    participant Handler as @MessageMapping
    participant Broker as Broker / Outbound

    Browser->>HTTP: GET /ws (Upgrade, Cookie, Origin)
    HTTP-->>Browser: HTTP 101 if handshake valid
    Browser->>Inbound: STOMP CONNECT + CSRF native header
    Inbound->>Auth: Check principal + CSRF + permissions
    Auth-->>Browser: STOMP CONNECTED if valid
    Browser->>Inbound: SUBSCRIBE /topic/general
    Inbound->>Auth: Check SUBSCRIBE permission
    Auth->>Broker: Subscribe if permitted
    Browser->>Inbound: SEND /app/chat.send
    Inbound->>Auth: Check MESSAGE permission
    Auth->>Handler: Invoke @MessageMapping
    Handler->>Broker: Send event with sender from Principal
    Broker-->>Browser: STOMP MESSAGE to valid subscriptions
~~~

### 2.1. Three Distinct Control Points

| Stage | Received Data | Defense Layer | What Must Be Proved |
|---|---|---|---|
| HTTP handshake | `GET /ws`, `Upgrade`, `Origin`, cookie | HTTP `SecurityFilterChain`, HTTP auth, endpoint allowed origins, TLS/proxy | Disallowed users/origins never receive unauthorized connections |
| STOMP `CONNECT` | Frame with `accept-version` and native CSRF header | Spring Security Messaging interceptor on `clientInboundChannel` | `CONNECT` missing/bad CSRF never reaches `CONNECTED`; principal matches session |
| STOMP `SEND`/`SUBSCRIBE` | Command, destination, payload, headers | `AuthorizationManager<Message<?>>`, controller, business checks | Cannot forge messages, subscribe to private data, or bypass role/room membership |

**HTTP CSRF and STOMP CSRF are two separate checks.** The HTTP CSRF filter protects HTTP requests; when configuring Spring Security for STOMP via `@EnableWebSocketSecurity`, `CONNECT` is also checked for CSRF at the messaging layer. With SockJS POST fallbacks, exempt HTTP CSRF **strictly for the transport endpoint** while keeping token enforcement on STOMP `CONNECT`.

### 2.2. Threat Model

| ID | Attacker Capability | Risk | Defense Requirement |
|---|---|---|---|
| W01 | Controls a page on another Origin while victim is logged into portal | Cross-Site WebSocket Hijacking: browser auto-sends cookies on connection open | Restrict `Origin` on handshake and require CSRF token in `CONNECT` |
| W02 | Holds a TCP/WebSocket connection without sending valid `CONNECT` | Sends STOMP frames trying to bypass messaging auth | No `CONNECTED` frame; `SEND`/`SUBSCRIBE` never execute |
| W03 | Sends `CONNECT` missing token or carrying another session's token | Crosses user session boundaries | Reject `CONNECT`; create no subscriptions or commands |
| W04 | Tampers with `login`/`passcode` or `sender` field in payload | Impersonates another user | Derive trusted principal from HTTP/authenticator; server sets sender |
| W05 | Sends `SEND destination:/topic/general` | Spoofs server broadcast to all subscribers | Block client `MESSAGE` to broker prefixes; permit only defined `/app/**` |
| W06 | Subscribes directly to `/queue/**` or another user's queue | Reads private messages | Permit only valid user destinations; deny other broker destinations |
| W07 | Subscribes to a room the user does not belong to | Leaks room data | Enforce per-room membership in inbound subscription rules |
| W08 | Sends oversized JSON, malformed data, or message floods | Resource exhaustion or handler errors | Size limits, validation, rate limiting, timeouts, monitoring |
| W09 | HTTP session logs out while older WebSocket stays open | Continues sending/receiving after losing access | Policy closing sockets on logout/expiry or re-checking permissions |
| W10 | Proxy/CDN mishandles `Origin`, TLS, or `Upgrade` | Insecure connections or bypassed controls | Test over WSS end-to-end and verify real proxy behavior |

The browser's same-origin policy for `fetch` **does not mean** WebSockets are automatically blocked cross-origin. The server must inspect `Origin` explicitly. `Origin` can also be spoofed by non-browser clients, so **never use `Origin` as a user authentication mechanism**.

## 3. Distinguishing Handshake Auth from STOMP Permissions

For a Spring MVC app using form login:

1. The browser logs in over HTTP and receives a session cookie.
2. The browser opens `wss://portal.example.test/ws`, sending the cookie per browser/session policy.
3. Spring Security authenticates the HTTP request and binds the HTTP `Principal` to the WebSocket session.
4. Spring Messaging propagates that principal to messages on the session for security policies and `@MessageMapping`.

STOMP `login` and `passcode` headers originate from STOMP brokers (like STOMP over TCP); **Spring STOMP over WebSocket does not use them to authenticate users by default**. If an app chooses bearer tokens in `CONNECT` instead of HTTP cookies, register a `ChannelInterceptor` that validates the token, calls `accessor.setUser(authenticatedPrincipal)` before the authorization interceptor, and redesign CSRF per threat model. Putting `Authorization: Bearer ...` in `CONNECT` without a validating interceptor provides zero authentication.

**Sessions and authorization:** destination authorization alone does not replace data-level checks. `ROLE_USER` may authorize subscribing to `/topic/general`, yet it does not prove a user may subscribe to `/topic/rooms/other-team` or act on another user's orders. Enforce those constraints with business data and the real principal.

## 4. Configuring STOMP Endpoints and Broker on Servlet

Spring Framework example using `@EnableWebSocketMessageBroker` and `WebSocketMessageBrokerConfigurer`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
public class ChatWebSocketConfig implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
                .setAllowedOrigins("https://portal.example.test");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setUserDestinationPrefix("/user");
    }
}
~~~

Meaning:

- `/ws` is the HTTP/WebSocket handshake endpoint—**not** a STOMP destination for sending chat messages.
- `/app/chat.send` routes to `@MessageMapping("/chat.send")` controllers.
- `/topic/general` and `/queue/**` belong to the broker; the server publishes events there for subscribers.
- `/user/queue/replies` is a user destination resolved by Spring per session/user, never allowing clients to subscribe arbitrarily to another user's physical queue.
- `setAllowedOrigins(...)` restricts the browser handshake `Origin`; specify the **HTTP(S) origin** of the calling page (e.g., `https://...`), not `wss://...`.
- Never replace `setAllowedOrigins(...)` with wildcard `*` in cookie-authenticated apps. In staging, verify the real host and proxy match the expected origin.

For modern-only clients, plain WebSocket as above works cleanly. Add `.withSockJS()` only when the product genuinely needs fallback transports and you have tested the associated HTTP CSRF/iframe exceptions.

## 5. HTTP SecurityFilterChain for Handshake and Token Endpoint

The portal continues using Spring Security Servlet to guard login, issue CSRF tokens, and initiate the WebSocket handshake.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/css/**", "/js/**", "/error")
                    .permitAll()
                .requestMatchers("/csrf", "/ws", "/ws/**")
                    .authenticated()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());

        return http.build();
    }
}
~~~

This is a minimal example for a session-based portal. With multiple `SecurityFilterChain` beans or custom servlet context paths, confirm the handshake and `GET /csrf` hit the right chain. Never disable HTTP CSRF app-wide just to get STOMP connected.

Previous HTTP defense layers still matter:

| Defense Layer | Role Here | Limitation |
|---|---|---|
| TLS and HSTS | Browsers access portal via HTTPS and WebSocket via WSS | HSTS does not replace authentication or STOMP permissions |
| `Secure`/`HttpOnly`/`SameSite` session cookies | Limits cookie exposure and unwanted auto-sending | A valid handshake cookie is not enough for every message |
| Handshake `AllowedOrigins` | Prevents other browser origins from opening WebSockets | `Origin` does not replace tokens and principals |
| HTTP CSRF | Guards state-changing HTTP POSTs; affects SockJS fallbacks | Not the same as STOMP `CONNECT` CSRF |
| CSP `connect-src` | Restricts page JS from opening WSS to unexpected targets | Does not protect the server against non-browser clients |
| HTTP firewall | Validates Servlet handshake paths/requests | Does not replace STOMP destination authorization |

For instance, the portal page's CSP may need `connect-src 'self' wss://portal.example.test`. Test in real browsers because `'self'` matching against WebSocket schemes varies across environments, and the HTML document's headers govern script CSP.

## 6. Protecting STOMP CONNECT with a CSRF Token

### 6.1. CSRF Must Appear in STOMP CONNECT Native Headers

With `@EnableWebSocketSecurity`, Spring Security requires a valid CSRF token on STOMP `CONNECT` as same-origin protection. The token comes from the HTTP security context, yet **clients must pass it as a native header inside the STOMP `CONNECT` frame**, not only in the HTTP Upgrade request.

Example valid protocol frame (exact header/token names follow app config):

~~~text
CONNECT
accept-version:1.2
host:portal.example.test
X-CSRF-TOKEN:<token-for-this-session>

^@
~~~

`^@` denotes the STOMP frame terminator byte `NUL (0x00)`, not literal `^` and `@` characters on the wire. Use a STOMP client library to build frames rather than hand-crafting strings.

A frame missing the token, carrying a bad token, or using another session's token **must never reach STOMP `CONNECTED`**. Depending on version and transport closure, clients see an `ERROR` frame, close event, handshake failure, or exception—do not expect HTTP 403 here since the HTTP handshake already returned 101.

### 6.2. Exposing the Token to JavaScript via an HTTP Endpoint

A verifiable pattern uses a JSON endpoint restricted to signed-in users:

~~~java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfTokenController {

    @GetMapping("/csrf")
    public CsrfToken csrf(CsrfToken csrfToken) {
        return csrfToken;
    }
}
~~~

Spring Security returns JSON containing `headerName`, `parameterName`, and `token`. Clients should use the returned `headerName` dynamically, as it varies by `CsrfTokenRepository`.

Security requirements for this endpoint:

- Restrict to authenticated users when appropriate; never grant CORS read access to untrusted origins.
- Responses containing tokens must never enter shared caches; configure cache headers and verify through the proxy.
- Never place tokens in query strings, WebSocket URLs, logs, telemetry, or shipped source files.
- On login, logout, or CSRF token rotation, fetch a fresh token before the next `CONNECT`.

### 6.3. Browser STOMP Client Fetches a Token Before Each CONNECT

Example using `@stomp/stompjs`:

~~~javascript
import { Client } from "@stomp/stompjs";

const client = new Client({
  brokerURL: "wss://portal.example.test/ws",
  reconnectDelay: 5000,

  // Invoked before both initial CONNECT and subsequent reconnects.
  beforeConnect: async () => {
    const response = await fetch("/csrf", {
      credentials: "same-origin",
      cache: "no-store"
    });
    if (!response.ok) {
      throw new Error("Unable to obtain CSRF token for STOMP CONNECT");
    }

    const csrf = await response.json();
    client.connectHeaders = {
      [csrf.headerName]: csrf.token
    };
  },

  onConnect: () => {
    client.subscribe("/topic/general", (frame) => {
      // Parse validated data and render via textContent.
      console.log("Message received", frame.headers["message-id"]);
    });
  },

  onStompError: (frame) => {
    console.error("STOMP rejected", frame.headers.message);
  },

  onWebSocketClose: () => {
    console.info("WebSocket closed");
  }
});

client.activate();
~~~

Notice the critical **ordering**: valid HTTP session → fetch token from that session → put token in `connectHeaders` → send `CONNECT` → wait for `onConnect` before calling `SUBSCRIBE`/`SEND`.

`onStompError` is not guaranteed on every failure: a server or proxy may drop the WebSocket without sending an `ERROR` frame. Tests must check STOMP `ERROR`, close events, failed connections, and confirm handlers never ran.

With a SockJS client, replace `brokerURL` with `webSocketFactory: () => new SockJS("/ws")` while still sending CSRF in `connectHeaders`. Never stuff CSRF tokens into HTTP Upgrade headers or query parameters to satisfy `CONNECT` CSRF.

## 7. Authorizing MESSAGE and SUBSCRIBE on `clientInboundChannel`

### 7.1. Configuring `AuthorizationManager<Message<?>>`

Spring Security authorizes messages by STOMP command type and destination. For our chat design:

~~~java
import static org.springframework.messaging.simp.SimpMessageType.MESSAGE;
import static org.springframework.messaging.simp.SimpMessageType.SUBSCRIBE;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.config.annotation.web.socket.EnableWebSocketSecurity;
import org.springframework.security.messaging.access.intercept
        .MessageMatcherDelegatingAuthorizationManager;

@Configuration
@EnableWebSocketSecurity
public class MessagingSecurityConfig {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
            MessageMatcherDelegatingAuthorizationManager.Builder messages) {

        messages
            .nullDestMatcher().authenticated()
            .simpDestMatchers("/app/chat.send").hasRole("USER")
            .simpSubscribeDestMatchers(
                "/topic/general",
                "/user/queue/replies"
            ).hasRole("USER")
            .simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()
            .anyMessage().denyAll();

        return messages.build();
    }
}
~~~

Explanation:

- `nullDestMatcher().authenticated()` requires an authenticated principal for destinationless messages (including connection-control frames); `CONNECT` CSRF is enforced separately by messaging CSRF handling.
- `simpDestMatchers("/app/chat.send")` permits `ROLE_USER` to send to that specific application destination. Because no other app endpoints exist here, avoid opening `/app/**` broadly.
- `simpSubscribeDestMatchers(...)` permits subscribing only to the two listed destinations. It does not permit `SEND` to those destinations.
- `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()` blocks all remaining `SEND`/`SUBSCRIBE` frames—specifically preventing clients from sending straight to `/topic/**` or subscribing to `/queue/**`.
- `anyMessage().denyAll()` denies any undeclared command as a fallback. When adding legitimate commands like `UNSUBSCRIBE` or receipts in production, write explicit rules instead of opening everything.

**Matcher ordering is critical:** specific rules must precede fallback `denyAll`. Adding `.anyMessage().permitAll()` to fix a "cannot subscribe" error can unintentionally open dangerous message types.

Spring Security guards **`clientInboundChannel`** directly; it does not filter individual frames on `clientOutboundChannel`. Therefore **`SUBSCRIBE` rules must be right upfront**—once a client subscribes to a sensitive broker destination, waiting to block outbound messages is too late.

### 7.2. Broker Destinations vs. User Destinations

| Client Frame | Destination | Policy Decision | Reason |
|---|---|---|---|
| `SEND` | `/app/chat.send` | Allow for `ROLE_USER` | Payload routes through controller |
| `SUBSCRIBE` | `/topic/general` | Allow for `ROLE_USER` | Shared topic for valid members |
| `SUBSCRIBE` | `/user/queue/replies` | Allow for `ROLE_USER` | User destination for private replies |
| `SEND` | `/topic/general` | Deny | Client must not impersonate server broadcasts |
| `SEND` | `/queue/replies` | Deny | Direct broker queue sends disallowed |
| `SUBSCRIBE` | `/queue/replies` | Deny | Direct broker prefixes are not client-owned |
| `SUBSCRIBE` | `/topic/admin` | Deny | No rule grants access to sensitive topic |
| `SEND` | `/app/admin.reset` | Deny | Admin controller not exposed under general access |
| `SUBSCRIBE` | `/topic/rooms/secret` | Deny | Dynamic room lacks explicit permission |

If the system uses channels like `/topic/rooms/{roomId}`, writing `.simpSubscribeDestMatchers("/topic/rooms/**").authenticated()` is insufficient. Verify **the principal is a member of that room** via a destination-aware authorization manager or trusted interceptor before allowing the subscription. When a user loses access while connected, enforce subscription teardown, socket closure, or re-authorization.

## 8. Message Handlers Must Validate Business Data

Destination controls stop many bypasses, yet handlers still need payload validation and principal-derived senders:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record ChatCommand(
    @NotBlank @Size(max = 500) String text
) {}

record ChatEvent(String sender, String text) {}

@Controller
public class ChatController {

    private final SimpMessagingTemplate messaging;

    public ChatController(SimpMessagingTemplate messaging) {
        this.messaging = messaging;
    }

    @MessageMapping("/chat.send")
    public void send(@Valid @Payload ChatCommand input,
                     Principal principal) {
        String sender = principal.getName();
        ChatEvent event = new ChatEvent(sender, input.text());
        messaging.convertAndSend("/topic/general", event);
    }
}
~~~

Add validation dependencies if absent. Enforce length limits, anti-spam/rate limits, and input checks server-side; render user strings safely on the client (e.g., `textContent`).

**Never trust client-supplied `sender`, `userId`, or `roomId` fields for authorization.** If a payload says `{"sender":"admin","text":"..."}`, the server must never broadcast using the payload's sender. For private rooms, re-verify membership on send in the controller, while blocking unauthorized `SUBSCRIBE` frames inbound **before the broker registers the subscription**.

Sending privately to a user:

~~~java
messaging.convertAndSendToUser(
    recipientUsername,
    "/queue/replies",
    replyPayload
);
~~~

Clients subscribe to `/user/queue/replies`; never let clients subscribe directly to physical queues containing another user's session ID. In multi-tenant systems, verify principal, tenant ID, and room ID explicitly rather than inferring from path prefixes.

## 9. SockJS Fallback and HTTP CSRF Conflicts

When legacy browsers/transports require fallbacks:

~~~java
@Override
public void registerStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/ws")
            .setAllowedOrigins("https://portal.example.test")
            .withSockJS();
}
~~~

SockJS may use HTTP POST requests to transport frames instead of pure WebSocket. Those POSTs traverse the **HTTP CSRF filter** and can be blocked before STOMP frames are even parsed because the SockJS client cannot easily attach a custom HTTP CSRF header to every transport call.

When **genuinely using SockJS**, Spring Security documentation directs bypassing HTTP CSRF solely for the SockJS transport path, because STOMP `CONNECT` still enforces CSRF:

~~~java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/ws/**")
);
~~~

This is a **narrowly scoped exception** for SockJS transport under `/ws/**`; verify that every route under that prefix serves only SockJS, with no state-changing REST endpoints mixed in. Never call `csrf.disable()` across the whole portal and never disable STOMP `CONNECT` CSRF just to avoid connection errors.

Some SockJS fallbacks use a same-origin iframe. If supporting those transports, `X-Frame-Options: DENY` or CSP `frame-ancestors 'none'` will block them. Relax to `SAMEORIGIN` / `frame-ancestors 'self'` only if genuinely required after evaluating clickjacking risks. Never open iframes to external origins.

**What to test:** Native WebSocket success does not prove SockJS POST/iframe fallbacks work. Force fallback transports on staging or in a matching browser test and inspect HTTP statuses, `CONNECT` CSRF, frame headers, and framing policies.

## 10. Using Bearer Tokens in STOMP CONNECT

Some SPAs or mobile clients do not use session cookies. The browser WebSocket API does not let JavaScript set arbitrary HTTP `Authorization` headers during the handshake, whereas STOMP libraries allow native headers in `CONNECT`. In that case, register a `ChannelInterceptor` handling `CONNECT`:

~~~java
// Skeleton illustrating the mechanism, not a full JWT validator.
@Override
public Message<?> preSend(Message<?> message, MessageChannel channel) {
    StompHeaderAccessor accessor =
        MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);

    if (accessor != null &&
            StompCommand.CONNECT.equals(accessor.getCommand())) {
        String authorization =
            accessor.getFirstNativeHeader("Authorization");

        // Must validate structure, signature, issuer, audience,
        // expiration, permissions, and revocation per policy.
        Authentication authentication =
            authenticateBearerToken(authorization);

        accessor.setUser(authentication);
    }
    return message;
}
~~~

This is a **sketch**: `authenticateBearerToken(...)` must be implemented or backed by a real JWT decoder or `AuthenticationManager`. Never build a `Principal` from an unverified token string. Register the authentication interceptor **before Spring Security's authorization interceptor**, e.g., on an independent `WebSocketMessageBrokerConfigurer` ordered with `@Order(Ordered.HIGHEST_PRECEDENCE + 99)` per documentation.

**CSRF boundary:** `@EnableWebSocketSecurity` still enforces CSRF on `CONNECT` by default. Documented Spring Security releases do not expose a simple toggle on that annotation to disable `CONNECT` CSRF; if a bearer-only app has a sound technical reason to omit `CONNECT` CSRF, configure messaging security manually per official docs and re-audit `Origin`, token storage/handling, permissions, and sessions. Never drop CSRF or loosen `Origin` simply to silence client errors.

Never put bearer tokens in WebSocket query parameters; URLs leak into access logs, proxies, and monitoring. Never log full tokens in frame debug logs.

## 11. Designing a Three-Layer Test Suite

Technical verification must cover **HTTP handshake**, **STOMP `CONNECT`**, and **message authorization**. Mocking HTTP endpoints alone checks login and `Origin` without proving STOMP handlers are guarded. Conversely, unit-testing `AuthorizationManager` rules alone does not prove browsers send the right token.

### 11.1. Positive and Negative Test Matrix

| ID | Precondition / Action | Expected Result | Evidence |
|---|---|---|---|
| H01 | Logged-in user, valid `Origin`, opens `wss://portal.example.test/ws` | HTTP handshake succeeds (typically 101) | Network handshake, redacted cookie/`Origin` |
| H02 | Unauthenticated caller opens `/ws` | Denied valid user access (302/401/403 per HTTP chain) | HTTP response and no STOMP `CONNECTED` |
| H03 | Foreign-origin page tries opening WS with victim's cookie | Handshake rejected per allowed origins | Browser/HTTP response; connection never opens |
| C01 | Valid handshake, STOMP `CONNECT` missing CSRF | Never receives `CONNECTED` | STOMP `ERROR`/close and logs free of tokens |
| C02 | `CONNECT` with wrong CSRF token | Never receives `CONNECTED` | `ERROR`/close |
| C03 | `CONNECT` with token from another session | Never receives `CONNECTED` | `ERROR`/close; pre-check session mismatch |
| C04 | `CONNECT` with valid token for the logged-in session | Receives STOMP `CONNECTED` | Connected event and expected principal |
| A01 | `ROLE_USER` subscribes to `/topic/general` | Allowed, receives valid messages | Subscriber callback receives event |
| A02 | `ROLE_USER` subscribes to `/user/queue/replies` | Allowed, receives only own messages | Callbacks for users A and B |
| A03 | `ROLE_USER` sends valid payload to `/app/chat.send` | Handler runs, broadcasts with real sender | Broker event and audit record |
| A04 | Client sends directly to `/topic/general` | Rejected, no broadcast occurs | Zero side effects on subscribers |
| A05 | Client subscribes directly to `/queue/replies` | Rejected, cannot read physical queue | Receives zero private messages |
| A06 | Client subscribes to `/topic/admin` | Rejected | `ERROR`/close or no active subscription |
| A07 | Payload declares `sender=admin` while principal is regular user | Output event sender still equals real principal | Received payload and test logs |
| A08 | Empty, oversized, or malformed JSON payload | Validation rejects; no error broadcast | Exception/error handler + zero side effects |
| A09 | User A attempts subscribing to User B's room | Rejected per membership | Receives zero events belonging to B |
| S01 | Logout/expiry occurs while WebSocket is open | Per policy: closes session or blocks further sensitive traffic | Session lifecycle + post-logout requests/frames |
| K01 | SockJS fallback if enabled | HTTP transport works; `CONNECT` still verifies token | Network HTTP POST + STOMP frames |
| P01 | Through live WSS and reverse proxy | Upgrade/Origin/TLS/session work; frame policy holds | Final responses and correlation-ID logs |

**Interpreting statuses:** H03 may end in HTTP 403 or a handshake failure. C01–C03 happen **after** a successful handshake, so do not expect an HTTP 403 at STOMP `CONNECT`; verify the frame outcome and confirm handlers/subscriptions did not run. Because an error often closes the entire session, open a fresh connection per negative case so tests stay independent.

### 11.2. Testing the HTTP Handshake and Token Endpoint

Use browser DevTools Network or a WebSocket tool capable of sending `Origin`, cookies, and STOMP frames. Confirm the token endpoint enforces access rules and avoids shared caching:

~~~bash
curl -i "https://portal.example.test/csrf"
~~~

When **no login session is present**, expect the endpoint to withhold tokens per Section 5 policy (redirecting to login or returning 401). When logged into a test environment, call with the same cookie jar to fetch the token; never print tokens into CI logs or store credentials in the repository.

Never treat `curl -H "Origin: ..."` as final browser proof: HTTP clients can spoof `Origin`. Verify the handshake directly in browsers across both origins.

### 11.3. Integration Testing with Spring `WebSocketStompClient`

Spring Framework provides `WebSocketStompClient` to send STOMP `CONNECT` against a running server. Test structure for Spring Framework 6+:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.messaging.simp.stomp.StompSession;
import org.springframework.messaging.simp.stomp.StompSessionHandlerAdapter;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;
import org.springframework.web.socket.WebSocketHttpHeaders;

// In a real-server integration test, obtain cookie/token via
// HTTP login with a test account before creating the STOMP client.
WebSocketStompClient stomp =
    new WebSocketStompClient(new StandardWebSocketClient());

WebSocketHttpHeaders handshake = new WebSocketHttpHeaders();
handshake.add(HttpHeaders.COOKIE, sessionCookieHeader);
handshake.setOrigin("https://portal.example.test");

StompHeaders connect = new StompHeaders();
connect.add(csrfHeaderName, csrfToken);

StompSession session = stomp.connectAsync(
    "ws://localhost:" + port + "/ws",
    handshake,
    connect,
    new StompSessionHandlerAdapter() {}
).get(5, TimeUnit.SECONDS);

// Future completes once STOMP CONNECTED arrives.
assert session.isConnected();
session.disconnect();
~~~

This snippet assumes `sessionCookieHeader`, `csrfHeaderName`, `csrfToken`, and `port` were obtained from an actual HTTP login step. Connecting to `ws://localhost` is only for local integration tests; staging/production must test `wss://` behind the proxy. Custom message converters/handlers and appropriate test timeouts may be required.

Negative cases repeat the setup with empty `connect` headers, a bad token, and another session's token. On negative cases, assert `ERROR`, WebSocket closure, or failed future completion. A negative case passes only when **`CONNECTED` is never received and zero side effects occur**—never accept "timed out because the server wasn't running" as a pass.

### 11.4. Two-User Messaging Tests

A realistic test uses two independent sessions A and B:

1. A logs in, gets a token, completes STOMP `CONNECTED`, and subscribes to `/topic/general` and `/user/queue/replies`.
2. B logs in with a separate session, connects, and subscribes to matching channels.
3. A sends `/app/chat.send` with a valid payload. Verify subscribers receive the broadcast with sender set by the server from principal A.
4. A attempts sending directly to `/topic/general`. Confirm zero unauthorized broadcasts arrive at subscribers.
5. Server sends a private event to B via `convertAndSendToUser("B", "/queue/replies", event)`. B receives it; A does not.
6. A attempts subscribing to `/queue/replies` or a private destination belonging to B. Confirm zero events leak.
7. A sends a forged payload `sender: "B"`. Confirm output sender remains A or validation rejects it.
8. If private rooms exist, A attempts subscribing to B's room. Confirm membership checks block it before sensitive events broadcast.

To avoid false passes, give every test event a **unique ID**, assert by ID, and wait over a bounded timeout. "Saw no message in 1 ms" proves nothing; verify subscription rejection, broker state, and delivery to the legitimate recipient.

### 11.5. Real Browser and Foreign-Origin Page

Create a test page at `https://attacker.example.test/ws-check`:

~~~html
<button id="probe">Probe cross-origin WebSocket</button>
<script>
document.getElementById("probe").onclick = () => {
  const ws = new WebSocket("wss://portal.example.test/ws");
  ws.onopen = () => console.log("UNEXPECTED: handshake opened");
  ws.onerror = () => console.log("WebSocket rejected");
  ws.onclose = (event) => console.log("closed", event.code);
};
</script>
~~~

Open this page in a browser holding an active portal login session and verify the server rejects the non-allowlisted `Origin`. The fixture page must allow outbound WSS in **its own CSP**; otherwise the browser blocks it at `connect-src` and creates a false pass for server `Origin` enforcement.

Note: same-origin XSS can read valid tokens; CSRF/`Origin` defenses do not replace XSS protection. Keep CSP, output encoding, and validation enforced on the portal.

### 11.6. Testing Permissions at the `AuthorizationManager` Layer

Alongside integration tests, unit-test individual rules of the `AuthorizationManager<Message<?>>` bean using synthetic `Message<?>` instances carrying `SimpMessageType`, destinations, and authentications. Confirm:

- `MESSAGE` to `/app/chat.send` with `ROLE_USER` is granted.
- `SUBSCRIBE` to `/topic/general` or `/user/queue/replies` with `ROLE_USER` is granted.
- `MESSAGE` to `/topic/general` is denied.
- Direct subscribes to `/queue/**` or `/topic/admin` are denied.
- Missing/anonymous authentication is denied when login is required.

Manager unit tests catch matcher-ordering bugs. **They do not verify `CONNECT` CSRF** or HTTP-session principal propagation—those require integration tests with `WebSocketStompClient` or a browser.

## 12. Reactive/WebFlux: Scope Limits

The examples above use Spring MVC/Servlet and Spring Messaging's broker with `@EnableWebSocketMessageBroker` and `@EnableWebSocketSecurity`. Do not slap this pattern onto a WebFlux app using `org.springframework.web.reactive.socket.WebSocketHandler` and assume STOMP authorization is active.

If a Reactive system uses a custom `WebSocketHandler` or implements STOMP separately:

- The HTTP handshake traverses `SecurityWebFilterChain` and Reactive security contexts per implementation.
- Authenticate the user/channel, validate `Origin`, and design CSRF suited to browser auto-sent cookies.
- Handlers must authorize **every message type and business destination** and prevent clients from choosing recipients arbitrarily.
- Spring Messaging's `clientInboundChannel` classes and rules do not automatically exist inside a raw WebFlux `WebSocketHandler`.
- Use `WebTestClient` for HTTP routes and reactive filter chains, plus a networked WebSocket client to verify live handshakes and messages just like Servlet.

If the project runs Spring Messaging STOMP through another integration layer, first identify which component actually parses STOMP and which middleware enforces permissions, then test **that real path**. HTTP CORS and WebSocket handshake `Origin` checks are distinct mechanisms.

## 13. Diagnosing Common Failures

| Symptom | Primary Hypothesis | How to Verify |
|---|---|---|
| HTTP handshake returns 101, yet `onConnect` never fires | `CONNECT` missing/bad CSRF, unauthenticated messaging user, malformed frame | Network → WebSocket frames, token/session, security logs |
| Only connects when CSRF is disabled app-wide | Client omits token on STOMP `CONNECT` or HTTP CSRF blocks SockJS POST | Separate HTTP POST from STOMP `CONNECT`; inspect `connectHeaders` |
| `CONNECT` includes `Authorization`, yet principal is anonymous | Spring ignores native bearer headers by default | Check token-validating `ChannelInterceptor` and interceptor ordering |
| Denied subscribing to `/topic/general` after connecting | Wrong `SUBSCRIBE` rule, role, destination, or matcher | Inspect message type, principal, and rule order before `denyAll` |
| `SEND /topic/general` succeeds and others receive it | Broker prefix rule too broad | Deny `MESSAGE` on `/topic/**` and `/queue/**`; open only controller destinations |
| A reads B's queue | Direct broker queue subscription allowed or broken membership check | Block direct `/queue/**` subscribes, use user destinations, run two-user tests |
| Cross-origin browser still opens WS | `setAllowedOrigins("*")`, proxy mutating `Origin`, or wrong endpoint config | Inspect incoming `Origin` and matched endpoint bean |
| SockJS fallback POST gets HTTP 403 | HTTP CSRF blocks SockJS POST before STOMP | Add narrow `/ws/**` exemption for SockJS while keeping `CONNECT` CSRF |
| SockJS iframe blocked | Incompatible `X-Frame-Options` or `frame-ancestors` | Allow same-origin framing only if transport requires it |
| WSS breaks behind proxy while local WS works | Missing `Upgrade`/`Connection` headers, timeouts, TLS, sticky sessions | Inspect edge responses, proxy logs, and HTTP session stickiness |
| Old socket keeps receiving messages after logout | WS session outlives HTTP logout with no close/revocation policy | Test logout while socket is open; implement close/revocation |
| CSP logs `connect-src` violation | HTML CSP blocks WSS or socket origin | Inspect HTML document CSP and WSS URL |
| Flaky pass/fail tests | Subscription race, event sent before subscription completes, short timeout | Sync on subscription callbacks/receipts and correlation IDs |

**Error-handling note:** some servers close the socket immediately upon rejecting a frame, so never assume a STOMP `ERROR` frame will always arrive. On connection failures, step sequentially through HTTP handshake, `Origin`/cookie, STOMP `CONNECT` frame, CSRF, principal, authorization matchers, handler, and broker rather than toggling settings at random.

## 14. Practice Verification Reporting and Residual Risk

Report template per test case:

~~~yaml
testId: "C01"
threatId: "W03"
environment: "staging"
buildRevision: "<app-build>"
configurationRevision: "<security-config>"
session: "Logged in as user A; cookie redacted"
action: "STOMP CONNECT missing CSRF header"
expected:
  stompConnected: false
  handlerExecuted: false
observed:
  stompConnected: "<true-or-false>"
  connectionEvent: "<ERROR|CLOSE|TIMEOUT|CONNECTED>"
  handlerExecuted: "<true-or-false>"
evidence:
  - "stomp-frames-redacted.txt"
  - "authorization-logs-redacted.txt"
verdict: "<PASS|FAIL|INCONCLUSIVE>"
residualRisk: "<describe-residual-risk>"
~~~

**Never mark PASS from expected outcomes.** A timeout from a dropped proxy, unstarted server, or sessionless fixture is `INCONCLUSIVE`. A broken positive control is also a failure needing investigation. Always record the build/config revision and network path.

Evidence should include:

1. Handshake request/response with cookies and tokens redacted.
2. Summary of STOMP `CONNECT`/`CONNECTED`/`ERROR`/`CLOSE` frames, frame types, and destinations (no secrets/tokens).
3. Verified principal/roles (or anonymous label), subscription permissions, and rejection reason.
4. Correlation IDs for sent/received messages plus pre/post handler state on side effects.
5. Two-session test proving private queues do not leak.
6. Real browser foreign-origin test results and WSS checks behind the proxy.

### 14.1. Acceptance Criteria

The practice is complete when all applicable conditions hold:

- Handshake permits only approved origins and users; `Origin` is never used instead of authentication.
- `CONNECT` missing a token, carrying a bad token, or carrying another session's token never gets `CONNECTED`; valid `CONNECT` gets `CONNECTED`.
- Authorization blocks direct client sends to broker destinations and subscriptions to unapproved channels.
- Handlers ignore client-declared senders, use the trusted principal, and validate payloads.
- Private messages reach only authorized recipients; private rooms/tenants enforce membership.
- Tests cover valid and invalid cases, verify side effects, and never rely on a single status code or timeout.
- When SockJS is enabled, fallback HTTP POSTs work within a narrow exemption while STOMP `CONNECT` remains protected.
- Logout, session expiry, and WSS/proxy failure behaviors follow an explicit policy.
- Business HTTP endpoints retain CSRF, broker subscriptions avoid wildcards, and logs never store tokens.

## 15. Self-Check Exercises

**Exercise 1 — Protecting CONNECT.** In a test environment, log into the portal with two sessions A and B. Fetch session A's CSRF token and attempt `CONNECT` with no token, a fake token, token A, and token A paired with cookie B. Record the HTTP handshake, STOMP outcome, and reason. Explain why an HTTP 101 handshake does not imply `CONNECT` succeeded.

**Exercise 2 — Broker Destination Authorization.** Start two authenticated STOMP clients. Have A subscribe to `/topic/general` and `/user/queue/replies`, then `SEND /app/chat.send`. Try sending `SEND /topic/general` and subscribing to `/queue/**`; verify zero unauthorized broadcasts or leaks occur.

**Exercise 3 — Detecting Sender Spoofing.** Send JSON containing `sender=admin` from a normal account and prove the server uses the real principal. Add oversized-payload and unauthorized-room tests, verifying business state remains untouched.

**Exercise 4 — SockJS and Browsers.** If SockJS is enabled, force POST or iframe fallback in staging. Diagnose where HTTP CSRF, STOMP CSRF, `X-Frame-Options`, or CSP applies, configuring only the narrowest necessary exception.

**Exercise 5 — Session Lifecycle Analysis.** While STOMP is connected, perform HTTP logout, revoke user roles, or expire the session. Verify whether the socket closes and whether sensitive messages can still be sent or received. Propose regression tests and a revocation policy matching your product.

## 16. References

- [Spring Security — WebSocket Security (Servlet)](https://docs.spring.io/spring-security/reference/servlet/integrations/websocket.html)
- [Spring Framework — STOMP Authentication](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/authentication.html)
- [Spring Framework — Token Authentication for STOMP](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/authentication-token-based.html)
- [Spring Framework — STOMP Client](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/client.html)
- [Spring Framework — Annotated Controllers and @MessageMapping](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/handle-annotations.html)
- [Spring Framework — User Destinations](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/user-destination.html)
- [OWASP — Cross-Site WebSocket Hijacking (WebSocket Security Cheat Sheet)](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
