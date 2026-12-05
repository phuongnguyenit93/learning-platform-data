# Inheriting Identity from the HTTP Connection

## 1. The Problem: Once a User Logs In Over HTTP, How Does WebSocket Know Who They Are?

In an order-tracking system, Alice logs in over HTTPS. The browser receives a server-issued session cookie. Then the frontend opens a realtime connection:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

Alice does not send her username in the statement above, yet the server can know the socket belongs to Alice. Spring's common mechanism is:

1. The browser sends the qualifying session cookie on the **HTTP WebSocket handshake**.
2. Spring Security processes the HTTP request, authenticates the session, and creates an `Authentication`/`Principal`.
3. Spring WebSocket takes the principal from the authenticated HTTP request and binds it to the **WebSocket session**.
4. When using Spring STOMP Messaging, this principal is propagated into the **inbound message context**.
5. The application can receive `Principal` in `@MessageMapping` methods and use it to check data permissions.

However, inheriting identity **does not** mean the connection is allowed to do everything:

- HTTP 101 only indicates the WebSocket transport was established.
- STOMP `CONNECT` still has its own checks, where Spring Security Messaging may require a CSRF token.
- STOMP `SEND` and `SUBSCRIBE` must have message authorization by type/destination.
- Modifying an order must still be checked by principal, object ID, and tenant on the backend.
- A previously opened WebSocket does not automatically update its principal/permissions immediately when a user logs out or a role changes.

This lesson belongs to the **WebSocket and STOMP** chapter of `SPRING_SECURITY_HTTP_PROTECTION`. Within this module protecting HTTP and browsers, the lesson connects authentication, CSRF, CORS and Origin validation, session protection, HTTP security headers, CSP, HSTS/TLS, and HTTP firewall. The main examples use **Spring Security Servlet + STOMP**, while contrasting **WebFlux native WebSocket**.

### Learning Objectives

After this lesson, you can:

1. Describe the flow `HttpServletRequest.getUserPrincipal()` → WebSocket session → STOMP messages → `@MessageMapping Principal`.
2. Understand the prerequisites for Spring to inherit authentication at the HTTP handshake, including session cookies and proxies.
3. Distinguish identity **inherited from HTTP** from **token authentication inside STOMP CONNECT**.
4. Explain why client-declared `login`, `passcode`, or `userId` in a frame does not automatically become a Spring Security principal.
5. Use `Principal` and `SimpMessagingTemplate.convertAndSendToUser(...)` to send notifications to the right person.
6. Separate HTTP handshake authentication, CSRF CONNECT, message authorization, and object-level authorization.
7. Test logout, role revocation, expiry, reconnect, and safety of long-lived WebSocket sessions.
8. Apply the equivalent in Reactive using `WebSocketSession.getHandshakeInfo().getPrincipal()`, without equating native WebFlux with a Servlet STOMP broker.
9. Design positive/negative tests for identity inheritance, forged user headers, and data access permissions.

The `example.com` domain names in this document are illustrative, not live endpoints.

## 2. Four Concepts to Distinguish

| Concept | Role | Automatically Inherited? |
| --- | --- | --- |
| **HTTP authentication** | Verifies identity on the handshake request via session cookie, HTTP credentials, or another configured mechanism | Main source of principal in the default model |
| **WebSocket session principal** | Identity attached to the WebSocket connection after handshake | Spring WebSocket usually copies it from the authenticated HTTP request |
| **STOMP message principal** | Identity Spring Messaging sees when handling inbound frames | Usually bound to the WebSocket session principal unless custom CONNECT authentication exists |
| **Authorization** | Checks which destinations and objects a user may SEND/SUBSCRIBE and access | **Never granted automatically just because a principal exists** |

**Authentication** answers “who is this?”. **Authorization** answers “what are they allowed to do?”. Propagating the principal from HTTP avoids trusting a user ID in every message, yet permissions still must be checked at the right layers.

### 2.1. Identity Is Server-Side, Not a Self-Declared Header

A STOMP client can send:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
login:admin
passcode:secret

^@
~~~

With the default Spring WebSocket Message Broker configuration, `login` and `passcode` **do not automatically authenticate an application user**. Those fields may relate to the protocol or broker relay configuration, but they must not be treated as proof that the caller has role ADMIN. Spring requires real verified authentication.

Similarly, a client sending JSON:

~~~json
{"username":"bob","orderId":2002}
~~~

does not switch the connection's principal from Alice to Bob. A username in the payload is **untrusted data**.

## 3. Identity Inheritance Flow Through the HTTP Handshake

When the frontend opens a WebSocket, the browser constructs an HTTP handshake (for example HTTP/1.1):

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
Cookie: SESSION=<alice-session-if-browser-allows>
~~~

Spring's logical flow can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant UI as Browser at app.example.com
    participant SEC as Spring Security HTTP
    participant HS as WebSocket Handshake
    participant MSG as Spring Messaging / STOMP
    participant APP as @MessageMapping / Service
    UI->>SEC: GET /ws + Upgrade + Origin + Cookie
    SEC->>SEC: Read session and authenticate Alice
    SEC->>HS: Request now has Principal Alice
    HS->>HS: Check Origin + create WebSocket session
    HS-->>UI: 101 Switching Protocols
    UI->>MSG: STOMP CONNECT + CSRF native header
    MSG->>MSG: Receive principal Alice and validate CONNECT
    MSG-->>UI: CONNECTED if valid
    UI->>MSG: SEND /app/orders.lookup, orderId=1001
    MSG->>MSG: Check message permission by destination
    MSG->>APP: Principal Alice + payload
    APP->>APP: Check Alice has permission for order 1001
    APP-->>UI: Send result to Alice's user destination
~~~

### 3.1. Each Stage Has a Distinct Responsibility

**Stage A — HTTP request:** the `GET /ws` request passes through Spring Security's HTTP filters. If the app uses sessions and a valid cookie, Spring Security can authenticate the user via the existing session. If using HTTP bearer authentication, token verification must also run at the handshake.

**Stage B — WebSocket handshake:** Spring WebSocket handles the upgrade. `DefaultHandshakeHandler` typically uses the `Principal` already present on the request, rather than taking a self-declared username from a STOMP frame. Endpoint Origin validation must also be enforced.

**Stage C — WebSocket session:** the principal is bound to the WebSocket session. The WebSocket can remain alive across many messages without re-running HTTP authentication per frame.

**Stage D — STOMP CONNECT:** Spring Messaging converts frames into inbound messages. With Spring Security WebSocket Messaging, CONNECT is also subject to CSRF and appropriate authorization; HTTP 101 succeeding is not enough to conclude CONNECT is allowed.

**Stage E — SEND/SUBSCRIBE:** messages are checked for permissions by destination/type. Controllers/services receive the server-side principal and enforce object/tenant authorization themselves.

**Stage F — broadcasting data:** the application/broker must send messages to the right session/user/subscription, never accidentally broadcasting private data to a topic other users can subscribe to.

### 3.2. HTTP 101 Does Not Prove STOMP Is Authenticated

A response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <server-generated-value>
~~~

only completes the WebSocket protocol upgrade step. Afterward, the client still has to speak STOMP properly, such as sending `CONNECT`; if the CSRF token or permissions are invalid, the server may reply with STOMP `ERROR` or close the connection.

**Distinguish three outcomes:** “socket opened,” “STOMP CONNECTED,” and “business command processed successfully” are three separate milestones.

## 4. Cookies and Authentication in the HTTP Handshake

### 4.1. A Session Cookie Can Suffice to Identify the User

After a successful login, the server may issue:

~~~http
Set-Cookie: SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

When the browser connects to `wss://api.example.com/ws`, the cookie is sent **if** it satisfies Domain/Path, `Secure`, `SameSite`, and browser privacy restrictions.

- `HttpOnly` prevents scripts from reading the cookie via `document.cookie`; it **does not prevent** the browser from sending the cookie.
- `Secure` helps restrict the cookie to appropriately encrypted connections.
- `SameSite=Lax` generally does not block qualifying **same-site** requests between two HTTPS subdomains under `example.com`.
- If the frontend and API are **cross-site**, the browser may block third-party cookies or require appropriate cookie attributes.
- Handshake `Origin` describes the script-initiating page, **not** a user ID.

A cookie can be sent by the browser while frontend JavaScript **cannot read it**. This is the intended behavior for `HttpOnly` session cookies.

### 4.2. Browser WebSocket Constructor Has No Credentials Option Like Fetch

With cross-origin HTTP Fetch:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

Yet the WebSocket constructor **does not** accept a `credentials` or arbitrary `headers` object:

~~~javascript
// NOT standard WebSocket API in browsers:
new WebSocket("wss://api.example.com/ws", {
  credentials: "include",
  headers: {
    Authorization: "Bearer <access-token>"
  }
});
~~~

The browser manages handshake cookies per its own policy. If no principal is received, do not try to "fix" it with a nonexistent WebSocket option; inspect cookies, HTTP auth, TLS, proxy, and SecurityFilterChain.

### 4.3. Same-Origin Differs from Same-Site

Frontend `https://app.example.com` and API `https://api.example.com`:

- **Cross-origin** because the hosts differ.
- Usually **same-site** because they share the HTTPS scheme and registrable domain.
- May share browser-managed credentials per cookie policy, yet **do not** automatically share the same trust level.

An untrusted page at `https://usercontent.example.com` can also be same-site. Therefore `SameSite=Lax` does not replace **WebSocket handshake Origin allowlist**, CSRF CONNECT, and object authorization.

### 4.4. Do Not Put Session IDs in the URL to Bypass Cookie Config

Anti-example:

~~~javascript
// Not recommended:
new WebSocket(
  "wss://api.example.com/ws?sessionId=<sensitive-session-id>"
);
~~~

Tokens or session IDs in query strings easily get logged in reverse proxies, access logs, monitoring, and tracing systems. If the system uses short-lived tickets for WebSocket, design issuance, TTL, single-use, binding, and log redaction strictly, rather than substituting a long-lived session ID.

## 5. Spring Security Servlet: Requiring Authentication at Handshake

Suppose the app uses Spring MVC, Spring Security, and session-based login. A simple `SecurityFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HttpHandshakeSecurityConfiguration {

    @Bean
    SecurityFilterChain httpSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/csrf").authenticated()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

### 5.1. What This Rule Guarantees

- The HTTP handshake to `/ws` requires the user to be authenticated by Spring Security.
- If SockJS is enabled, the `/ws/**` matcher helps cover HTTP transport paths underneath the endpoint.
- The CSRF token API `/api/csrf` in the example also requires an authenticated user.
- `formLogin` is a session-based login model; a real application also needs a user store, login UI, and HTTP CORS configuration for cross-origin REST endpoints.

### 5.2. What This Rule Does Not Guarantee

- `authenticated()` does not create a WebSocket Origin allowlist.
- HTTP authorization does not determine which destinations a user can `SEND` or `SUBSCRIBE` to.
- It does not automatically put a CSRF token into STOMP CONNECT.
- It does not stop a valid user from querying someone else's order.
- It does not guarantee the socket closes immediately when the user logs out on another HTTP request.

**HTTP authentication is the first step to obtain a principal, not a complete realtime authorization system.**

### 5.3. When the Handshake Misses the Intended SecurityFilterChain

If there are multiple `SecurityFilterChain` beans using `securityMatcher`, `@Order` configuration, or a gateway responding before Spring Security, `GET /ws` may traverse a different policy than expected.

Verify the **actual** HTTP method/path of the handshake and SockJS fallbacks, not just the endpoint name in code. A misconfiguration can yield HTTP 101 on an anonymous connection, resulting in a null `Principal` inside STOMP.

## 6. Spring STOMP Endpoint: Keeping the Principal Bound to the WebSocket Session

Registering an endpoint with the STOMP broker:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class RealtimeWebSocketConfiguration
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

### 6.1. DefaultHandshakeHandler Uses the Principal from the Request

In the default model, Spring WebSocket determines the WebSocket session's user from the `Principal` already attached to the HTTP request. Thus when Spring Security authenticates Alice during the HTTP handshake, the WebSocket session normally carries principal Alice.

There is no need to re-send a `username:alice` field in every frame to “pass identity.” Doing so is also dangerous if the server trusts client-declared data.

If handshake customization is needed, distinguish:

- **HandshakeInterceptor**: typically used to inspect/add attributes to the handshake; attributes do not automatically become an authenticated principal.
- **DefaultHandshakeHandler#determineUser(...)**: can be customized to determine the principal, but should keep an authenticated identity source rather than trusting raw headers/query parameters.
- **ChannelInterceptor** on STOMP inbound: can be used for authentication at CONNECT under a dedicated architecture.

**Never arbitrarily override the principal from an authenticated request** without clear rationale and verification.

### 6.2. Can Origin Be Treated as a Principal?

No. `Origin: https://app.example.com` is the source page running scripts in a browser. A non-browser WebSocket client can spoof Origin. Hence an Origin allowlist helps prevent CSWSH, yet does not prove which user logged in, whether they hold admin privileges, or whether they can read a resource.

### 6.3. Do Not Open All Origins to “Fix Null Identity”

If the browser is not sending the session cookie, replacing:

~~~java
.setAllowedOrigins("https://app.example.com")
~~~

with:

~~~java
.setAllowedOrigins("*")
~~~

does not make a principal appear. It also increases the CSWSH attack surface. Investigate sessions, cookies, and the authentication path separately.

## 7. How Does the Principal Enter the STOMP Message Controller?

After the handshake, Spring Messaging processes inbound STOMP frames through the client inbound channel. If the WebSocket session has a principal, the messaging context lets handlers receive the authenticated user.

Example client send:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":1001}
^@
~~~

The server receives `Principal` as a parameter in `@MessageMapping`:

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderView(long orderId, String state) {}

interface OrderService {
    // Implementation verifies the principal can view this order.
    OrderView findVisibleOrder(String username, long orderId);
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
    void lookup(@Payload OrderLookup request, Principal principal) {
        // Principal comes from the authenticated WebSocket/STOMP context.
        String username = principal.getName();

        // The service layer must check permission by orderId/tenant.
        OrderView order = orders.findVisibleOrder(
            username, request.orderId()
        );

        messaging.convertAndSendToUser(
            username,
            "/queue/order-results",
            order
        );
    }
}
~~~

### 7.1. What Must Not Be Trusted?

Do not use:

~~~java
// Anti-example: the client can declare any username.
@MessageMapping("/orders.lookup")
void lookup(OrderLookupWithUser request) {
    String username = request.username(); // Untrusted.
}
~~~

The client can alter payloads, JSON fields, or native STOMP headers. **Principal** must come from HTTP authentication or a token verified at CONNECT; the service uses that principal to check permissions on real data.

### 7.2. Role USER Does Not Solve Object Ownership

A legitimate Alice might try sending:

~~~json
{"orderId":2002}
~~~

while order 2002 belongs to Bob. Even though Alice has role `USER` and is allowed to SEND to `/app/orders.lookup`, the service must refuse to read Bob's data.

Example business condition:

~~~java
// Pseudocode for OrderService implementation:
Order order = repository.findById(orderId)
    .orElseThrow(NotFoundException::new);

if (!order.ownerUsername().equals(username)) {
    throw new AccessDeniedException("Forbidden");
}

return new OrderView(order.id(), order.state());
~~~

This is **object-level authorization (BOLA/IDOR prevention)**, not the responsibility of the Origin allowlist or CSRF token.

### 7.3. User Destinations and convertAndSendToUser

Alice's client can subscribe:

~~~text
SUBSCRIBE
id:my-orders
destination:/user/queue/order-results

^@
~~~

The server uses:

~~~java
messaging.convertAndSendToUser(
    principal.getName(),
    "/queue/order-results",
    orderView
);
~~~

Spring uses the user destination mechanism to resolve routing by principal/session. `SimpUserRegistry` can provide information on users and sessions known to the messaging infrastructure.

However:

- User destinations do not automatically fix a service returning unauthorized data.
- Never broadcast private user data onto `/topic/public`.
- With multiple WebSocket connections sharing the same username, a user destination can involve multiple sessions; understand your application's delivery semantics.
- With multiple server instances/external brokers, configure appropriate routing/user registries and test in a cluster, not just single-node.
- When sending private data, clarify whether to send to **all connections of the user** or only a specific session.

## 8. Authorizing Inbound Messages with Spring Security Messaging

Having a principal is a necessary condition, yet you still must decide which STOMP destinations are allowed.

Deny-by-default configuration example:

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
class StompAuthorizationConfiguration {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            .nullDestMatcher().authenticated()
            .simpSubscribeDestMatchers("/app/**").denyAll()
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

### 8.1. Reading Matchers in Order

- `nullDestMatcher().authenticated()` requires a principal for messages without a destination, such as CONNECT once authenticated at handshake.
- `simpSubscribeDestMatchers("/app/**").denyAll()` prevents clients from subscribing to application destinations.
- `simpSubscribeDestMatchers("/user/queue/order-results")` allows only authenticated subscriptions to the appropriate user destination.
- `simpDestMatchers("/app/orders.lookup").hasRole("USER")` allows SEND to the application command only with the matching role.
- `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()` blocks all remaining client MESSAGE/SUBSCRIBE frames.
- `anyMessage().denyAll()` avoids accidentally letting unexamined message types pass.

**Security point:** do not let clients `SEND` directly to broker destinations like `/topic/**` if those messages should be validated by a handler/service. Also do not open all of `/topic/orders/**` to every authenticated user when each topic carries private order/tenant data.

### 8.2. Inbound Channel Security Does Not Automatically Protect All Outbound Messages

Spring Security Messaging protects messages **coming in from clients**. If the application itself sends personal data onto a public topic, a rule blocking client SENDs does not prevent the mis-broadcast.

Therefore:

1. Check permissions when SUBSCRIBING to private destinations.
2. Check permissions and data inside `@MessageMapping`/service.
3. Control routing when the server broadcasts messages.
4. Handle permission changes after a subscription has been created.

### 8.3. SecurityContext in Message Handling

In Spring Security Messaging, the inbound message's principal can be wired to the security context for authorization on the message thread. However, do not assume the `SecurityContextHolder` from the **HTTP request thread** remains intact inside arbitrary asynchronous work.

Prefer:

- Accepting valid `Principal` or `Authentication` in handlers where supported by the framework.
- Explicitly passing identity/authorization context down to services.
- For `@Async`, executors, or Reactor, using stack-appropriate security context propagation strategies, avoiding stale or misused ThreadLocals.
- Never creating a singleton storing a "current username" shared across WebSocket sessions.

## 9. CSRF on STOMP CONNECT and Session Continuity

In the Spring Security WebSocket Messaging model with `@EnableWebSocketSecurity`, inbound **STOMP CONNECT** requires a valid CSRF token under the corresponding default protection mechanism. This helps prevent an untrusted site from opening a messaging session using browser-attached credentials.

### 9.1. Two Separate Steps

**Step 1 — HTTP handshake:**

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=<alice-session>
Upgrade: websocket
Connection: Upgrade
~~~

Spring Security identifies Alice from the cookie/session.

**Step 2 — STOMP CONNECT:**

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<valid-token>

^@
~~~

The token in CONNECT is a **STOMP native header** inside a WebSocket frame, not an HTTP request header of the handshake. Having principal Alice at the handshake does not mean CONNECT skips CSRF.

### 9.2. Issuing the Token via a Protected HTTP Endpoint

Example application-defined endpoint issuing a CSRF token for an SPA:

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
    ResponseEntity<Map<String, String>> token(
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

Notes:

- `/api/csrf` **does not exist automatically** just because WebSocket is enabled; examples must be implemented in the app.
- If the frontend is cross-origin, the token-issuing HTTP API needs an **independent CORS allowlist** solely for trusted frontends; WebSocket `setAllowedOrigins(...)` does not grant CORS to this GET.
- The token must come from the **exact session/context** that will be used for WebSocket.
- Spring Security may use deferred or masked CSRF tokens. Token issuance/reading must fit the actual `CsrfTokenRepository` and `CsrfTokenRequestHandler`.
- Never write CSRF tokens/session IDs to logs or let shared CDN caches store them.

### 9.3. STOMP Client Sending the Token in the Right Place

Frontend example using `@stomp/stompjs`:

~~~javascript
import { Client } from "@stomp/stompjs";

async function connectRealtime() {
  const res = await fetch(
    "https://api.example.com/api/csrf",
    { credentials: "include" }
  );

  if (!res.ok) {
    throw new Error("Failed to obtain CSRF token");
  }

  const { headerName, token } = await res.json();

  const client = new Client({
    brokerURL: "wss://api.example.com/ws",
    connectHeaders: {
      [headerName]: token
    },
    reconnectDelay: 3000,

    onConnect: () => {
      client.subscribe(
        "/user/queue/order-results",
        frame => console.log(JSON.parse(frame.body))
      );

      client.publish({
        destination: "/app/orders.lookup",
        body: JSON.stringify({ orderId: 1001 })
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

**`connectHeaders` does not add HTTP headers to the WebSocket handshake.** It creates native STOMP headers inside the CONNECT frame. The browser still handles Cookies on the handshake itself.

In a real app you must also handle reconnecting after token rotation, logout/session expiry, and CSRF token fetch errors, rather than reusing old tokens indefinitely.

### 9.4. Do Not Disable All CSRF to “Make WebSocket Work”

If the handshake returns 101 yet CONNECT is rejected, check the token, principal, repository, and interceptor ordering. Turning off HTTP CSRF for every POST/PUT is the wrong way to fix STOMP CONNECT.

If the app uses **SockJS XHR fallback**, some transports use HTTP POST and may need a separate transport HTTP CSRF policy. If an exception must be made, scope it strictly to the exact transport paths and **keep STOMP CONNECT protection and business APIs intact**.

## 10. When There Is No Principal at the HTTP Handshake

Not every system uses session login. Many SPAs hold only a bearer token in JavaScript memory with no session cookie.

Browsers do not let JavaScript arbitrarily add an HTTP `Authorization` header in the WebSocket constructor:

~~~javascript
// NOT standard browser WebSocket API:
new WebSocket("wss://api.example.com/ws", {
  headers: { Authorization: "Bearer <token>" }
});
~~~

If the token is sent only inside STOMP `CONNECT`, then the HTTP handshake **does not yet have credentials to authenticate**.

### 10.1. Two Models to Choose Explicitly

| Model | Where Does Identity Come From? | Points to Control |
| --- | --- | --- |
| **HTTP Inheritance** | Spring Security authenticates session/token right at the handshake | HTTP `/ws` requires authenticated; principal is automatically used in messaging |
| **Authenticate at STOMP CONNECT** | Client sends bearer token in native CONNECT header; interceptor verifies and sets principal | HTTP handshake policy may have to allow a narrow scope pre-auth; CONNECT must reject invalid tokens before processing SEND/SUBSCRIBE |
| **Dedicated Connection Ticket** | Server issues short-lived/one-time ticket over an authenticated flow | TTL, binding, log redaction, replay prevention, verification before granting realtime access |

**Do not mix them blindly:** if HTTP `SecurityFilterChain` requires `/ws` to be authenticated while clients only send tokens in STOMP CONNECT, connections will be blocked **before the token arrives**. Conversely, if allowing an anonymous handshake to wait for CONNECT, ensure no sensitive messages/subscriptions are accepted before token verification.

### 10.2. What Must a CONNECT-Authenticating ChannelInterceptor Do?

If an app genuinely chooses bearer-token CONNECT, the interceptor must:

1. Handle only inbound `CONNECT` matching the right message type.
2. Extract the native header containing the token without logging the token.
3. Verify the signature or validate the token against a trusted issuer/introspection, checking audience, expiry, revocation, and scopes.
4. Build a valid `Authentication` from the verification result.
5. Attach the principal via a messaging-compatible mechanism, e.g., `StompHeaderAccessor#setUser(authentication)`.
6. Register the interceptor **before** Spring Security message authorization and related CONNECT processing.
7. Reject CONNECT with missing/invalid tokens using appropriate errors.
8. Clearly define how token expiration/revocation is handled on long-lived connections.

Pseudocode illustrating the core part, **not an implementation to copy into production**:

~~~java
// PSEUDOCODE: tokenVerifier must be securely implemented by the app.
Message<?> preSend(Message<?> message, MessageChannel channel) {
    StompHeaderAccessor accessor =
        MessageHeaderAccessor.getAccessor(
            message, StompHeaderAccessor.class
        );

    if (accessor != null &&
            StompCommand.CONNECT.equals(accessor.getCommand())) {
        String raw = accessor.getFirstNativeHeader("Authorization");

        Authentication authenticated =
            tokenVerifier.verifyAndAuthenticate(raw);

        accessor.setUser(authenticated);
    }

    return message;
}
~~~

To make this runnable Java, import the Messaging/Security classes, implement `tokenVerifier`, define error handling, and register the `ChannelInterceptor` via `WebSocketMessageBrokerConfigurer#configureClientInboundChannel` with the proper order. Never accept `login:admin`, `userId`, or raw tokens without verification.

### 10.3. HTTP Inheritance Does Not “Fail” When Architecture Intentionally Authenticates at CONNECT

In a token-only model, the handshake carrying no principal is **an architectural decision**, not proof that Spring WebSocket is broken. What matters is:

- The message layer enforces authentication before granting permissions.
- Unauthenticated connections cannot read/send data.
- Spring Security Messaging sees the verified `Authentication`.
- Non-browser clients spoofing Origin cannot bypass authentication.

## 11. Logout, Role Changes, and Long-Lived WebSocket Sessions

This is an area frequently misunderstood when talking about “inheriting identity.”

### 11.1. The Principal Is Attached at Connection Establishment

Suppose Alice opens a WebSocket at 09:00. At 10:00, an admin revokes Alice's role or Alice logs out over HTTP. The WebSocket may still be open carrying the initial principal.

You must not assume every change to the HTTP session will:

- Close the WebSocket immediately.
- Automatically update authorities inside the principal attached to the connection.
- Automatically revoke all created subscriptions.
- Automatically re-check permissions before every outbound MESSAGE.

### 11.2. A Revocation Strategy Is Needed

Depending on sensitivity, the system can:

1. Upon logout/session invalidation, proactively close corresponding WebSocket sessions if the infrastructure supports it.
2. When room/tenant permissions change, cancel subscriptions or reject new messages.
3. Check authorization against **current permissions** in the service before every critical business action.
4. Check permissions right before the server broadcasts sensitive data, not just at SUBSCRIBE time.
5. Limit connection age, idle duration, and token TTL.
6. Force reconnect/reauthentication when the session or token expires.
7. Handle multiple sessions of the same username and cluster nodes properly.

Spring Session has WebSocket integration capabilities in certain configurations, yet one should not claim every Spring Security app automatically closes sockets when HTTP sessions expire. Configure and test against your real architecture.

### 11.3. Re-Logging In Does Not Automatically Change an Old Connection's Principal

If a browser connects via WebSocket before logging in (in a system allowing anonymous handshakes), and the user later logs in via HTTP in another tab, the old connection **does not automatically turn into an authenticated connection**. Depending on the model, close and open a new connection or implement an explicitly designed reauthentication protocol.

Likewise, never reuse a stale `SecurityContext` in a background executor after permissions have been revoked.

## 12. SockJS Fallback: Multiple HTTP Requests, Same Identity Goal

When enabled:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins("https://app.example.com")
    .withSockJS();
~~~

SockJS can use WebSocket or HTTP fallbacks like XHR streaming/polling. Paths may include:

~~~text
GET  /ws/info
GET  /ws/<server-id>/<session-id>/websocket
POST /ws/<server-id>/<session-id>/xhr_send
GET  /ws/<server-id>/<session-id>/xhr_streaming
...
~~~

Difference from native WebSocket: fallbacks can involve **multiple HTTP requests**, so cookies, CORS, HTTP CSRF, and authentication of each transport request can affect behavior.

### 12.1. Risks to Identity Continuity

- Cookies are not sent by the browser on XHR fallback even while native WebSocket works.
- A gateway enforces auth on `/ws/info` or POST transports differently from `/ws`.
- A load balancer routes requests of the same SockJS session to multiple nodes that do not share state properly.
- A custom HTTP filter creates different principals across transport paths.
- Logout/session invalidation happens while a transport is active.
- A gateway HTTP CORS processor blocks SockJS preflight before Spring receives the request.

Therefore test both the **actual transport paths** and the principal inside message handlers, not just HTTP 101 on native WebSocket.

### 12.2. CORS/XHR Is Not Authentication

SockJS HTTP fallbacks may need valid `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials` for browsers to use XHR. Yet having valid ACAO **does not prove** the request carries an authenticated principal. Cookie policy, HTTP Security, and message authorization remain independent layers.

### 12.3. If HTTP CSRF Exceptions Are Needed for SockJS

Some SockJS HTTP transports use POST. If Spring Security HTTP CSRF protects that POST and conflicts, create an exception strictly for **the exact SockJS transport URLs** only when proven necessary. Do not disable all HTTP CSRF just to let clients connect. STOMP CONNECT still needs corresponding CSRF and every message still needs authorization.

## 13. WebFlux Native WebSocket: Principal from Reactive Handshake

Spring WebFlux has `WebSocketHandler`, `WebSocketSession`, and `HandshakeInfo`. This is a **native WebSocket** model; it does not by default use a STOMP broker, `@EnableWebSocketMessageBroker`, and `@EnableWebSocketSecurity` like the Servlet examples.

### 13.1. ServerHttpSecurity Protects the HTTP Handshake

Example requiring authentication for the route:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHandshakeSecurityConfiguration {

    @Bean
    SecurityWebFilterChain webSecurityChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

The app must configure an appropriate authentication mechanism (e.g., session login) and handler mapping/adapter for `/ws`. The rule above **does not automatically verify origin** or message-level permissions.

### 13.2. Receiving the Principal in WebSocketHandler

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface ReactiveOrderCommands {
    // Parse, validate, and check permissions by principal/object.
    Mono<Void> validateAuthorizeAndHandle(
        Principal principal,
        String messageText
    );
}

class AuthorizedReactiveWebSocketHandler {

    static WebSocketHandler create(ReactiveOrderCommands commands) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Login required")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(message ->
                        commands.validateAuthorizeAndHandle(
                            principal, message.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

`session.getHandshakeInfo().getPrincipal()` returns the handshake principal in the appropriate WebFlux model. Never use a Servlet `ThreadLocal` to infer identity inside a Reactive pipeline.

This is an **illustrative skeleton** missing `HandlerMapping`, `WebSocketHandlerAdapter`, `session.send(...)` responses, backpressure, and payload limits. `ReactiveOrderCommands` must check permissions on every message, not rely solely on an authenticated principal.

### 13.3. Origin Validation Remains an Independent Mechanism

A native WebFlux endpoint should validate the handshake Origin through a stack-appropriate mechanism, such as a route-specific WebFilter, alongside enforcing HTTP authentication.

~~~java
// Illustrative policy, not authentication:
boolean acceptedOrigin =
    "https://app.example.com".equals(origin);
~~~

If there are user-controlled subdomains or non-browser clients, design appropriate trust boundaries; never reflect Origin arbitrarily, and never treat a valid Origin as meaning a principal exists.

### 13.4. Reactive Security Context Is Not Servlet ThreadLocal

With Reactor, the security context travels through the reactive context via Spring Security Reactive mechanisms, rather than relying on the HTTP Servlet thread's `SecurityContextHolder`. When designing handlers, retrieving the principal from `HandshakeInfo` and passing it into services is straightforward and avoids mixing up principals across requests and threads.

## 14. Test Matrix for Identity Inheritance

A solid test suite needs to prove **the right principal appears** and **the principal cannot be replaced by the client**, while independently verifying authorization.

| Code | Scenario | Expectation |
| --- | --- | --- |
| H1 | User Alice logs in via HTTP, handshake with valid cookie | Socket opens; connection principal is Alice |
| H2 | Anonymous handshake when `/ws` requires auth | Rejected via HTTP (401/redirect depending on entry point) |
| H3 | Expired/invalid cookie | No authenticated principal; handshake rejected if required |
| H4 | Unfamiliar Origin, valid Alice cookie | Rejected by WebSocket Origin policy |
| H5 | App Origin yet non-browser client has no auth | Cannot use Origin to bypass HTTP authentication |
| C1 | Alice handshake, CONNECT has right CSRF | CONNECTED per policy |
| C2 | Alice handshake, CONNECT missing/wrong CSRF token | CONNECT rejected when protection enabled |
| M1 | Alice sends valid SEND to `/app/orders.lookup` | `@MessageMapping Principal#getName()` is Alice |
| M2 | Alice sends `username:bob` in payload/STOMP header | Principal remains Alice, cannot read Bob's order |
| M3 | Alice SENDs directly to broker `/topic/**` | Rejected by inbound message authorization |
| M4 | Alice SUBSCRIBEs to Bob's private destination | Rejected by subscription/object ACL |
| M5 | Alice asks for Bob's order 2002 despite role USER | Rejected by service ownership check |
| L1 | Alice logs out over HTTP while old connection stays open | Revoked/closed or revalidated per policy, no unauthorized data broadcast |
| L2 | Alice's role is revoked | New permissions take effect for sensitive actions/data broadcasts |
| L3 | New login in another tab while old socket is anonymous | Old socket does not automatically inherit new principal |
| S1 | SockJS XHR fallback with valid session | Messaging principal matches HTTP identity; CORS/HTTP CSRF handled properly |
| R1 | Authenticated WebFlux WebSocket | `HandshakeInfo#getPrincipal()` provides matching principal |
| R2 | WebFlux message contains spoofed userId | Handler/service still uses server-side principal |

### 14.1. Tests Must Verify Data, Not Just Status

A test sending to Bob's order needs to assert:

1. The server does not return private order data to Alice.
2. No messages are mistakenly broadcast to Alice's topic/session.
3. No side effects modify Bob's data.
4. Audit/logs correctly identify principal Alice and the rejected request.

Receiving only STOMP `ERROR` while data was still broadcast to the broker is a security failure.

## 15. Servlet Integration Testing: Handshake and STOMP Frames

### 15.1. MockMvc Does Not Replace WebSocketStompClient

`MockMvc` can help test HTTP login, HTTP SecurityFilterChain, and CSRF token endpoints. Yet it does not fully simulate a WebSocket handshake upgrade with STOMP CONNECT/SEND/SUBSCRIBE.

To test identity inheritance end-to-end, run the app on a test port with a client like `WebSocketStompClient` + `StandardWebSocketClient`, passing the session cookie in the handshake and the CSRF token in STOMP CONNECT.

Illustrative test request setup example:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.messaging.WebSocketStompClient;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.messaging.simp.stomp.StompHeaders;

// Pseudocode illustrating test input data:
// sessionCookie and csrfToken must be issued from the same test session.
WebSocketStompClient client = new WebSocketStompClient(
    new StandardWebSocketClient()
);

WebSocketHttpHeaders handshakeHeaders = new WebSocketHttpHeaders();
handshakeHeaders.setOrigin("https://app.example.com");
handshakeHeaders.add(HttpHeaders.COOKIE, "SESSION=" + sessionCookie);

StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add("X-CSRF-TOKEN", csrfToken);

// connectAsync(uri, handshakeHeaders, connectHeaders, handler)
// then await CONNECTED/ERROR, verify Principal in @MessageMapping.
~~~

The snippet above is an **integration skeleton**, not an immediately runnable test: you need a real server, STOMP handlers, valid sessions/tokens, timeouts, and assertions. Across framework versions, connect methods/client configuration may vary.

### 15.2. Meaningful Test Sequence

~~~text
Given: user alice is logged in over HTTP, has session cookie and CSRF token.
When:
  1) Open WebSocket with app Origin and Alice's session Cookie.
  2) STOMP CONNECT with matching CSRF token.
  3) Client SEND to /app/orders.lookup with Alice's orderId.
Then:
  - HTTP handshake succeeds.
  - STOMP CONNECTED.
  - Handler sees Principal alice.
  - Result is routed properly to Alice's user destination.

Negative:
  4) Same Alice handshake yet client claims username=bob.
     -> Principal unchanged; Bob's data unreadable.
  5) Handshake without Cookie.
     -> Blocked by HTTP authentication.
  6) Valid Cookie yet disallowed Origin.
     -> Blocked by handshake origin policy.
  7) CONNECT with wrong CSRF.
     -> Not CONNECTED.
  8) SUBSCRIBE/SEND to unauthorized destination/role.
     -> Blocked by message authorization.
~~~

Important: test negative Origin **with a valid session** if you need to prove the Origin validator genuinely works. A 401 due to a missing cookie does not prove the origin was disallowed.

### 15.3. Verifying the Principal Is Not Spoofed

In a test environment, a handler can emit the username from the message principal to compare against the logged-in HTTP user. Avoid broadcasting full principals or sensitive data onto public topics; use private test destinations or assertions inside the integration test only.

Verify that `SimpMessagingTemplate` never sends Bob's data when Alice tries altering userId in the frame, and never trusts STOMP `login`/`passcode` as an application role.

## 16. Testing with Browser and DevTools

### 16.1. Preparing the Right Source for Cookies and CSRF Tokens

On frontend `https://app.example.com`, log into the API via a valid session mechanism, then fetch the CSRF token from the trusted HTTP endpoint and connect STOMP as in section 9.3.

With browser Developer Tools:

1. Open the **Network** tab, locate `/api/csrf` and the `/ws` WebSocket request.
2. Verify the token-issuing HTTP API allows only trusted Origins (separate CORS).
3. Verify the handshake request includes `Origin: https://app.example.com`.
4. Check whether Cookie is attached; if absent, inspect SameSite/Secure/Domain/Path and privacy restrictions.
5. Check whether the handshake response is `101` or 401/403.
6. After 101, inspect STOMP `CONNECT` and `CONNECTED`/`ERROR` in the Frames/Messages tab.
7. Verify the native STOMP CSRF header is right (avoid saving tokens in shared logs).
8. Try authorized and unauthorized SEND/SUBSCRIBE calls and observe outcomes.
9. Log out, then retry both a new connection and the old connection per revocation policy.

### 16.2. Using Two Test Accounts

Create Alice and Bob with separate orders:

| Test | Expectation |
| --- | --- |
| Login Alice, Alice socket, send Alice's order | Succeeds with valid role and token |
| Login Bob, Bob socket, send Bob's order | Succeeds |
| Alice socket, payload self-declaring Bob | Server still receives principal Alice |
| Alice socket, request Bob's order | Rejected |
| Bob socket, SUBSCRIBE Alice's private destination | Rejected or receives no data |
| Logout Alice, keep old socket | Revoked/closed/revalidated per policy; stops broadcasting private data without permission |

Never use real production user sessions/data or copy cookies/tokens into public reports.

### 16.3. Curl and Non-Browser Clients

An HTTP client can set `Origin` arbitrarily in a WebSocket handshake, so never use Origin as identity. Example inspecting part of an HTTP handshake:

~~~bash
curl -i --http1.1 "https://api.example.com/ws" \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://app.example.com"
~~~

This command **does not** perform STOMP CONNECT and carries no session cookie. If HTTP Security returns 401/redirect, that is an authentication outcome, not a STOMP test. Use a full WebSocket/STOMP client to verify principal inheritance.

## 17. Troubleshooting Principal and Permission Issues

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| HTTP handshake 401/302 when frontend is logged in | Cookie not sent, different session store, wrong auth chain | DevTools Cookie, session, SecurityFilterChain |
| Handshake 101 yet `Principal` is null | Anonymous HTTP handshake, custom handler drops identity, token auth only at CONNECT | Inspect HTTP user principal and handshake handler |
| Browser sends cookie yet server remains anonymous | Invalid session, wrong cookie host/path, proxy/backend using different session store | Trace session without exposing IDs, Spring Session/config |
| Handshake 403 on app Origin | Origin allowlist missing app or proxy rewrites Origin | Check WebSocket endpoint policy and actual Origin |
| STOMP CONNECT rejected despite HTTP 101 | Missing/wrong CSRF CONNECT, invalid principal, wrong interceptor order | Inspect native CONNECT headers, security logs |
| STOMP `login:admin` does not grant role | Not default Spring Security authentication | Use HTTP principal or CONNECT auth interceptor with real verification |
| SameSite cookie blocks cross-site app | Browser cookie policy restriction | Check SameSite/Secure/third-party restrictions |
| `@MessageMapping Principal` is right yet retrieves another user's order | Missing object-level ACL | Check service with principal and orderId |
| Inbound SEND to `/topic/private` broadcast by broker | Overly broad MESSAGE rule | Deny broker destinations for clients |
| User destination delivers to wrong session/user | Wrong username/session routing or cluster config | Check SimpUserRegistry, destinations, and server nodes |
| Logged out yet socket still active | Long-lived WebSocket session not revoked | Close/revalidate connection/subscriptions |
| Role revoked yet old socket still uses old role | Principal/authorities bound at handshake not refreshed | Check current permissions in service, reconnect/close |
| Async handler reports wrong principal | SecurityContext ThreadLocal not propagated properly | Pass explicit Principal, configure safe executor context |
| SockJS native fine, XHR fallback fails 401/403 | Multiple HTTP requests, different CORS/CSRF/session paths | Check /ws/info, xhr transport, proxy, and CSRF policy |
| Backend A authenticates, Backend B does not | Session not shared or improper sticky affinity | Spring Session/shared store, LB routing |
| WebFlux `HandshakeInfo.getPrincipal()` empty | Handshake unauthenticated or security filter didn't run | Check ServerHttpSecurity and principal |
| WebFlux loses auth after `@Async` or thread switch | Reactor Context mishandled | Propagate principal/context safely down the pipeline |
| Another HTTP login succeeds yet old socket stays anonymous | WebSocket does not auto-upgrade identity after login | Reconnect or dedicated reauthentication protocol |
| REST CORS right yet WebSocket from unfamiliar origin connects | REST CORS does not govern native WebSocket | Origin validation at handshake |
| Browser CSP blocks socket before HTTP | `connect-src` missing `wss://` endpoint | Narrowly adjust CSP, keep server security |

### 17.1. Troubleshooting by Milestone

~~~text
Milestone 1: No 101
  -> TLS/CSP/Origin/proxy/HTTP auth and Cookie.

Milestone 2: Got 101, no CONNECTED
  -> Principal, native STOMP CONNECT CSRF, interceptor order.

Milestone 3: CONNECTED, SEND/SUBSCRIBE blocked
  -> Role/message destination authorization.

Milestone 4: SEND/SUBSCRIBE allowed yet wrong data
  -> Object/tenant ACL, user destinations, broker routing.

Milestone 5: After logout/revocation still receiving data
  -> Connection lifecycle and revalidation/revocation.
~~~

Never fix an error at one layer by opening wildcards or disabling CSRF/authorization at another layer.

## 18. Production Checklist

- [ ] HTTP `/ws` and required SockJS paths traverse the right Spring Security HTTP chains.
- [ ] Authentication model is explicitly chosen: **HTTP handshake principal** or **STOMP CONNECT token**.
- [ ] Under HTTP inheritance, Cookies/tokens can be authenticated during the handshake.
- [ ] `DefaultHandshakeHandler`/WebSocket session retains the principal from the authenticated HTTP request; never takes raw usernames from clients.
- [ ] WebSocket/SockJS Origin allowlist includes only trusted frontends; not conflated with REST CORS.
- [ ] Cookies have model-appropriate `Secure`, `HttpOnly`, `SameSite`, Domain/Path, without exposing sessions in URLs/logs.
- [ ] Native STOMP CONNECT CSRF is enforced per Spring Security Messaging and the matching session.
- [ ] If verifying tokens at CONNECT, interceptors are registered in proper order and raw tokens are never trusted unverified.
- [ ] Inbound SEND/SUBSCRIBE are deny by default, disallowing clients from publishing directly to protected broker destinations.
- [ ] `@MessageMapping` accepts server-side `Principal` and never trusts payload userId/role.
- [ ] Services enforce object/tenant ACLs before returning or broadcasting data.
- [ ] `convertAndSendToUser` and user destinations are tested across multiple WebSocket sessions/nodes.
- [ ] Logout, session expiry, token expiry, and role revocation have connection/subscription closure or revalidation mechanisms.
- [ ] Async/Reactive tasks do not rely on an ended request's ThreadLocal; principals are propagated safely.
- [ ] SockJS fallbacks are tested separately for cookies, CORS, HTTP CSRF, and affinity/sessions.
- [ ] CSP `connect-src`, TLS/WSS, HSTS, HTTP firewall, and security headers are independently verified.
- [ ] Limits set on message size, send rate, subscriptions, idle time, heartbeat, and connection count.
- [ ] End-to-end tests with Alice/Bob prove no BOLA/IDOR or message leaks exist.
- [ ] Logs exclude session IDs, CSRF tokens, bearer tokens, and unnecessary personal data.

## 19. Applied Questions and Answers

**Scenario 1 — Alice Logs In Over HTTP.** When Alice opens `wss://api.example.com/ws` and the browser sends the session cookie, where does Spring get the WebSocket user from?

**Answer:** Spring Security authenticates the HTTP handshake into principal Alice. Spring WebSocket typically attaches the HTTP request's principal to the WebSocket session; Spring Messaging then supplies that principal to STOMP handlers.

**Scenario 2 — HTTP 101.** The browser receives `101 Switching Protocols`. Are STOMP CONNECT and SEND guaranteed to be allowed?

**Answer:** Not yet. 101 only confirms transport; CONNECT still has CSRF/security, and SEND/SUBSCRIBE have separate authorization.

**Scenario 3 — Client Claims User Bob.** Alice logged in over HTTP yet sends a frame containing `username:bob`. Which value should `@MessageMapping` use?

**Answer:** Use the server-side authenticated `Principal` Alice; never trust the client-supplied Bob value.

**Scenario 4 — Role USER Yet Reading Bob's Order.** Alice has role USER, valid CSRF CONNECT, SENDs to an allowed endpoint, and requests Bob's order 2002. What must block it?

**Answer:** Service/business object-level authorization must verify Alice does not own/have access to order 2002 and refuse to return data.

**Scenario 5 — Bearer Only in CONNECT.** HTTP `/ws` requires authentication, yet the browser cannot add an arbitrary Authorization header, causing a 401 handshake. Is this a framework bug?

**Answer:** No. The authentication model is inconsistent. Either use HTTP sessions or design a scoped handshake combined with a CONNECT authentication interceptor verifying real tokens before message authorization.

**Scenario 6 — Login Header.** A STOMP client sends `login:admin`, `passcode:123`. Does it become Spring Security ADMIN?

**Answer:** Not by default. Client-declared STOMP headers are not an application principal; the server must verify authentication separately.

**Scenario 7 — CSRF CONNECT.** Handshake with Alice's session succeeds yet STOMP CONNECT missing `X-CSRF-TOKEN` is rejected. Should HTTP CSRF be disabled across the whole app?

**Answer:** No. CONNECT has its own CSRF layer. Fetch the appropriate token and send it in the native STOMP CONNECT header; do not broadly weaken HTTP POST protections.

**Scenario 8 — Logout.** Alice logs out via HTTP yet her WebSocket stays open and keeps receiving notifications. Can the Origin allowlist fix this?

**Answer:** No. You must design connection closing/revalidation, subscription cancellation, and broadcast-time permission checks. Origin does not manage session lifetime.

**Scenario 9 — User Destination.** The server calls `convertAndSendToUser("alice", "/queue/order-results", ...)`. Does that automatically guarantee the payload belongs to Alice's order?

**Answer:** No. It routes by username/session; the service still must check order permissions before sending.

**Scenario 10 — Same-Site.** Frontend app and API are on different subdomains yet same-site. Does a `SameSite=Lax` cookie mean every subdomain is trusted?

**Answer:** No. Same-site does not mean same-origin or equal privileges. WebSocket Origin allowlist, CSRF CONNECT, and authorization are still required.

**Scenario 11 — Async Worker.** A `@MessageMapping` dispatches work on another executor and reads `SecurityContextHolder`, finding no Alice. Should it take the username from the payload instead?

**Answer:** No. Propagate principal/security context safely using the appropriate executor/Reactive mechanism, never trusting a client-sent user ID.

**Scenario 12 — SockJS XHR.** Native WebSocket has principal Alice, yet SockJS XHR fallback is unauthenticated. What should be checked?

**Answer:** Check cookies on each HTTP transport request, SameSite/CORS, SecurityFilterChain paths, HTTP CSRF, session store, and load balancer affinity.

**Scenario 13 — WebFlux.** A WebFlux handler receives a WebSocket connection via HTTP authentication. How do you retrieve the principal?

**Answer:** Use `WebSocketSession.getHandshakeInfo().getPrincipal()` and pass the principal to the handler/service to authorize each message, without relying on Servlet ThreadLocals.

**Scenario 14 — Principal Altered on CONNECT.** A custom ChannelInterceptor calls `setUser(...)` with an unverified raw username. What is the risk?

**Answer:** An attacker can spoof identity; only set `Authentication` after verifying real tokens/credentials and register the interceptor in the right order relative to message security.

**Scenario 15 — Role Revoked.** When someone's ADMIN role is removed, an earlier open WebSocket still holds a principal with the old authorities. What must be done?

**Answer:** Design connection revocation/closing/reconnection and check current permissions on sensitive operations as well as when broadcasting data; never assume old authorities refresh automatically.

---

**Remember:** **Spring WebSocket typically inherits the `Principal` authenticated by Spring Security at the HTTP handshake**, after which Spring Messaging supplies that identity to STOMP handlers. Inheriting a principal **does not** mean inheriting all permissions, does not automatically validate client-sent native headers, and does not automatically update old connections when sessions/roles change. Protect **HTTP handshake, Origin, CSRF at STOMP CONNECT, SEND/SUBSCRIBE, object-level ACLs, and connection lifecycle**; in WebFlux native, retrieve the principal from `HandshakeInfo` and authorize each message.
