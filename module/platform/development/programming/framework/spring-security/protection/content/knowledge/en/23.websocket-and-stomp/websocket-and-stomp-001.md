# Protection Boundaries at the HTTP Handshake and at the Message Layer

## 1. The Problem: A Successful Handshake Does Not Mean Every Message Is Allowed

A system has a frontend at `https://app.example.com` and a real-time API at `wss://api.example.com/ws`. A logged-in user with a session cookie opens a WebSocket connection to receive order notifications and send order status lookup requests.

A development team checks that the HTTP handshake succeeds, sees `101 Switching Protocols`, and concludes “WebSocket is now protected by Spring Security.” That conclusion is **incomplete**:

- Once opened, a single connection can send **multiple messages** without creating a new HTTP request for each message.
- A client can try to `SEND` to a disallowed destination or `SUBSCRIBE` to a topic containing someone else's data.
- A WebSocket opened using a session cookie can be abused by an untrusted site if the server does not validate the connection origin and does not protect the STOMP layer.
- `HttpSecurity.authorizeHttpRequests(...)` only checks HTTP requests; it **does not automatically turn into authorization rules for individual STOMP frames**.
- If using WebFlux native WebSocket, the application needs to check permissions within the processing logic for each message; you must not assume that Servlet STOMP message broker configuration applies automatically.

In the **SPRING_SECURITY_HTTP_PROTECTION** module, we need to look simultaneously at the layers of CSRF, CORS and origin checks, security headers, CSP, HSTS/TLS, HTTP firewall, and session protection. This lesson focuses on the boundary between the **HTTP handshake** and the **message layer** in WebSocket/STOMP, with Spring Security Servlet configuration examples and a comparison with Reactive.

### After this lesson, learners can

1. Distinguish between an HTTP `GET Upgrade`, a WebSocket connection, and the STOMP frames `CONNECT`, `SEND`, `SUBSCRIBE`.
2. Understand the responsibilities of `SecurityFilterChain` for the handshake and `AuthorizationManager<Message<?>>` for inbound messages.
3. Explain why `Origin` validation for WebSocket is important, yet is **not** a standard CORS preflight.
4. Analyze Cross-Site WebSocket Hijacking (CSWSH), session cookies, and the CSRF token on STOMP `CONNECT`.
5. Write *deny by default* rules for the destinations to which clients can send or subscribe.
6. Check object/tenant access permissions in the business service instead of relying solely on destination names.
7. Design positive/negative tests for handshake, CONNECT, SEND, SUBSCRIBE, session loss, and mid-connection permission changes.
8. Know the parts specific to Spring WebSocket Messaging (commonly Servlet) versus native WebFlux WebSocketHandler.

The `example.com` URLs in this lesson are illustrative. Class names, APIs, and security context assumptions must be verified against the Spring version used during actual implementation.

## 2. WebSocket, STOMP, and Three Verification Points

**WebSocket** is a protocol that maintains a bidirectional connection once established. **STOMP** is a messaging protocol with frame types, destinations, and subscriptions that can be transported over WebSocket. The two protocols are not the same: WebSocket can carry custom JSON without **using STOMP at all**.

A typical STOMP-over-WebSocket flow:

~~~text
(1) HTTP GET /ws + Upgrade: websocket
    -> server checks HTTP/authentication/Origin
    <- HTTP 101 Switching Protocols if accepted

(2) On the same WebSocket connection:
    STOMP CONNECT with native headers
    -> checks identity/context, CSRF CONNECT if applicable
    <- CONNECTED when valid

(3) Client sends multiple frames:
    SUBSCRIBE destination:/user/queue/order-results
    SEND destination:/app/orders.lookup
    -> message authorization + business authorization

(4) Server sends MESSAGE to valid subscriptions
    -> client receives data according to designed permissions
~~~

### 2.1. Boundary Diagram

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant H as HTTP Security / Handshake
    participant M as STOMP inbound security
    participant A as Application / Broker
    B->>H: GET /ws, Upgrade, Origin, Cookie if allowed
    H->>H: Check Origin, authentication, HTTP path
    alt Handshake rejected
        H-->>B: 401/403 or HTTP error
    else Handshake succeeded
        H-->>B: 101 Switching Protocols
        B->>M: STOMP CONNECT + CSRF token if required
        M->>M: Authenticate context and validate CONNECT
        alt CONNECT rejected
            M-->>B: ERROR/close connection
        else CONNECT valid
            M-->>B: CONNECTED
            B->>M: SUBSCRIBE /user/queue/order-results
            M->>M: Check SUBSCRIBE permission
            B->>M: SEND /app/orders.lookup
            M->>M: Check MESSAGE permission by destination
            M->>A: Route to @MessageMapping
            A->>A: Check order owner/tenant
            A-->>B: MESSAGE sent to valid subscription
        end
    end
~~~

The diagram shows the logical flow. On the wire, the server and broker may handle `ERROR`, heartbeats, disconnects, and invalid session cases differently. The HTTP 101 code belongs only to the handshake step; it **does not** mean that STOMP `CONNECT` or any `SEND` has been permitted.

### 2.2. Responsibility Matrix

| Boundary | Input Data | Main Checks | What Is **Not** Guaranteed |
| --- | --- | --- | --- |
| HTTP handshake | URL `/ws`, GET/Upgrade method, Origin, cookie/token if present | HTTP authentication, path policy, Origin allowlist, TLS | Does not check permissions for all subsequent STOMP destinations |
| STOMP CONNECT | CONNECT frame and native headers | STOMP session identity, CSRF token when applicable, messaging session setup | Does not prove the user is authorized to view all topics |
| STOMP SEND | Message type MESSAGE, destination, payload, principal | Allow only valid send destinations, check roles and input data | Does not automatically enforce permissions on object IDs in the payload |
| STOMP SUBSCRIBE | Message type SUBSCRIBE, destination, principal | Allow subscribing only to valid destinations, prevent eavesdropping | Does not guarantee all future messages match the tenant if the server routes incorrectly |
| Business service/broker | Principal, object ID, tenant, business data | Check ownership/tenant; broadcast only to permitted destinations | Should not rely on Origin or client-declared destinations |
| Connection lifecycle | Session, logout, token expiry, heartbeat | Close/revalidate when needed, quotas/rate limits | A successful handshake does not guarantee permissions never change |

## 3. How Is the HTTP Handshake Boundary Protected by Spring Security?

### 3.1. The Handshake Starts as an HTTP Request

With WebSocket over HTTP/1.1, a browser typically sends a request like:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
Cookie: SESSION=<session-cookie-if-browser-allows>
~~~

The server may accept:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <server-generated-value>
~~~

Or reject with an appropriate HTTP status if unauthenticated, the Origin is not allowed, the request is malformed, or the route policy denies it. The handshake must go through the real reverse proxy and security chain to verify this behavior.

**Core point:** after upgrading the connection, STOMP frames **are no longer new HTTP GET/POST requests**. Therefore, HTTP URL authorization, CSRF on POST, or response security headers **are not automatically re-executed for each frame**.

### 3.2. Authentication at the Handshake

When using a session cookie:

1. The user logs in over HTTP first.
2. The browser decides whether to send the cookie to `wss://api.example.com/ws` based on host, `Secure`, `SameSite`, cookie policy, and page context.
3. Spring Security HTTP authenticates the session on the handshake request.
4. The principal is bound to the WebSocket session and can be propagated to the Spring Messaging layer.

When the frontend and API have different origins but are same-site, a `SameSite=Lax` cookie **may** still be sent if other conditions are met. When the frontend is on a different site, the browser may restrict third-party cookies even if the handshake URL and origin configuration are correct.

Do not put cookies/session IDs in the query string just to “make WebSocket connect”; query strings frequently appear in access logs, tracing, or observability history. For systems using bearer tokens, a dedicated authentication design for handshake/CONNECT is required, tested, and built to avoid token exposure.

### 3.3. HTTP SecurityFilterChain Only Protects the Handshake Request

Spring Security Servlet example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSocketHandshakeSecurity {

    @Bean
    SecurityFilterChain httpSecurityFilterChain(HttpSecurity http)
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

**Limitations of this snippet:**

- `requestMatchers("/ws", "/ws/**")` checks HTTP requests to the endpoint, including SockJS fallback paths if enabled elsewhere.
- `authenticated()` requires a principal at the **HTTP handshake**. If the API uses a bearer token present only in STOMP CONNECT and the HTTP handshake has no auth, this design will block the handshake before the token is processed; the authentication architecture must be consistent.
- The `authenticated()` rule **does not** protect `SEND destination:/app/orders.lookup` or `SUBSCRIBE destination:/topic/private`. Separate message authorization configuration is needed.
- This is an HTTP protection skeleton; a real application must add login/session or bearer auth mechanisms, CSRF/CORS policies for HTTP routes, and appropriate exceptions.
- HTTP firewall, TLS/HSTS, and security headers remain HTTP protection layers; they do not replace permissions at the message layer.

### 3.4. When Deploying Behind a Proxy

WebSocket over TLS uses `wss://`. The proxy must support upgrade/connection and forward the necessary information; with other transport variants, the handshake mechanism may differ from HTTP/1.1 Upgrade.

You must verify the **Origin sent by the browser**, the external URL, and the backend path after proxy rewriting. If the gateway returns 401/403 before Spring, modifying `SecurityFilterChain` alone is not enough. At the same time, the gateway must not accidentally allow all origins on a WebSocket branch while the HTTP API is tightly controlled.

## 4. Cross-Origin WebSocket Differs from Fetch CORS

A dangerous misconception is: “We already configured `http.cors(...)` for our REST API, so WebSocket is automatically protected from unfamiliar websites.”

**False.** A browser's native WebSocket handshake does not work like a Fetch CORS preflight OPTIONS:

- JavaScript on a website can attempt `new WebSocket("wss://api.example.com/ws")` to a different origin.
- The browser typically sends an `Origin` header on the handshake for the server to evaluate, but **does not apply the `Access-Control-Allow-Origin`/preflight mechanism like Fetch**.
- The server needs to **explicitly reject untrusted origins**, for example using Spring WebSocket endpoint configuration or an appropriate filter/interceptor.
- `Access-Control-Allow-Credentials` is not an authorization mechanism for native WebSocket frames.
- Non-browser clients can set/spoof the `Origin` header themselves; therefore, Origin validation **does not replace authentication and authorization**.

### 4.1. Cross-Site WebSocket Hijacking (CSWSH)

Suppose Alice is logged into `api.example.com`. An attacker-controlled page runs:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");

socket.addEventListener("open", () => {
  // The attacker will try to speak the application protocol after the handshake.
});
~~~

If the browser sends the session cookie to the API in that context and the server does not validate Origin/CSRF/message permissions, the connection can be used on Alice's behalf. When using STOMP, the attacker still has to send valid frames; if controls are missing, they can try subscribing to topics or sending commands.

This is **CSWSH**: a credentialed request automatically sent by the browser can establish a bidirectional channel that scripts on an untrusted site can read from and write to **if the handshake is accepted by the server**. Having an HTTP REST CORS allowlist does not automatically prevent this type of access.

### 4.2. Origin Validation in a Spring WebSocket Endpoint

Spring MVC/Servlet example with WebSocket message broker:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class RealtimeEndpointConfiguration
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

Meaning:

- `addEndpoint("/ws")` creates the HTTP handshake endpoint for STOMP-over-WebSocket.
- `setAllowedOrigins("https://app.example.com")` specifies which browser origins are accepted at the endpoint; it is **not** a rule for the REST API `/api/**`.
- `/app` is the prefix for clients to send messages to application controllers annotated with `@MessageMapping`.
- `/topic` and `/queue` are illustrative simple broker prefixes for message distribution; they **are not automatically protected** without SUBSCRIBE/SEND rules.
- `/user` supports user destinations; subscription permissions and content broadcast to each user must still be controlled.

**Do not** replace `setAllowedOrigins(...)` with an allow-all wildcard just to connect from any website when the API uses session cookies. If multiple frontends are needed, add each verified origin individually or use tightly governed patterns, and test negative cases.

### 4.3. Origin Is an Anti-Cross-Site Signal, Not an Identity

A non-browser native WebSocket client can deliberately send `Origin: https://app.example.com` even if it is not running on that frontend. Therefore:

- Origin validation helps protect against malicious websites in a browser.
- HTTP authentication or token verification determines what identity the client has.
- Message authorization and business services determine what that identity is allowed to do.
- Rate limiting, payload validation, and resource limits mitigate abuse, even from authenticated clients.

## 5. STOMP Is Another Protocol Layer After the HTTP Handshake

STOMP uses frames with commands, native headers, and a body. In Spring WebSocket Messaging, frames from the client are converted into `Message<?>` to pass through inbound channel interceptors and security.

### 5.1. Common Frame Types

| Client STOMP Frame | Typical Spring Messaging Type | Important Data | What Must Be Controlled |
| --- | --- | --- | --- |
| `CONNECT` | `SimpMessageType.CONNECT` | Native headers, session/principal, CSRF CONNECT when applicable | Only allow opening a valid messaging session |
| `SEND` | `SimpMessageType.MESSAGE` | `destination`, payload, principal | Send destination, action permission, and content |
| `SUBSCRIBE` | `SimpMessageType.SUBSCRIBE` | `destination`, subscription id, principal | Whether listening to data at that destination is allowed |
| `UNSUBSCRIBE` | `SimpMessageType.UNSUBSCRIBE` | Subscription id | Session context and cleanup |
| `DISCONNECT` | `SimpMessageType.DISCONNECT` | Session | Closing/cleanup/audit; may emit multiple events |
| Heartbeat | `SimpMessageType.HEARTBEAT` | Connection heartbeat | Timeouts, preventing resource leaks |

**STOMP CONNECT is not an HTTP `CONNECT` or HTTP `GET Upgrade`.** It is a frame transmitted **after the WebSocket is already open**. HTTP security filters do not see STOMP CONNECT as a new HTTP request.

### 5.2. Frame Illustrations

STOMP CONNECT can carry a CSRF token as a **native STOMP header**:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<csrf-token>

^@
~~~

A subscription:

~~~text
SUBSCRIBE
id:sub-1
destination:/user/queue/order-results

^@
~~~

A message sent by the client:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":2002}
^@
~~~

In the examples above, `^@` represents the NUL byte terminating a STOMP frame. These headers reside **inside the WebSocket payload**, not in the HTTP request headers of the handshake.

**Do not trust** `username`, `role`, `userId`, or `destination` values filled in by the client. Spring must obtain the principal from the authenticated context; the server must also verify permissions for the actual `orderId`.

## 6. Protecting STOMP Inbound Messages with Spring Security

With Spring WebSocket Message Broker (typically the Servlet stack), Spring Security can enforce authorization on the **client inbound channel**.

Example following the `@EnableWebSocketSecurity` configuration style:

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
class StompMessageSecurityConfiguration {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            // Messages without a destination (e.g., CONNECT)
            // still require an authenticated principal.
            .nullDestMatcher().authenticated()

            // Do not allow clients to SUBSCRIBE to application destinations.
            .simpSubscribeDestMatchers("/app/**").denyAll()

            // Allow subscriptions only to approved destinations.
            .simpSubscribeDestMatchers(
                "/topic/public",
                "/user/queue/order-results"
            ).authenticated()

            // Client SEND to the specified @MessageMapping.
            .simpDestMatchers("/app/orders.lookup").hasRole("USER")

            // All remaining MESSAGE/SUBSCRIBE frames are denied.
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()

            // Do not allow other frame types automatically.
            .anyMessage().denyAll()
            .build();
    }
}
~~~

### 6.1. Reading the Policy Top-to-Bottom

Matchers are evaluated **in declaration order**. With the policy above:

- `CONNECT` without a destination is handled by `nullDestMatcher().authenticated()` when a principal already exists; the CSRF layer for CONNECT is also applied by Spring Security Messaging according to the configured mechanism.
- `SUBSCRIBE /app/orders.lookup` is rejected by `simpSubscribeDestMatchers("/app/**").denyAll()`.
- `SUBSCRIBE /topic/public` or `/user/queue/order-results` requires an authenticated user.
- `SEND /app/orders.lookup` requires role `USER`.
- `SEND /topic/public` is not allowed just because the topic is public; it falls into `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()`.
- `SUBSCRIBE /topic/admin` is rejected because there is no matching allow rule.
- All other messages are denied by default.

A policy like `.simpDestMatchers("/topic/**").permitAll()` can accidentally allow clients to **send** directly to broker destinations, not just subscribe. Therefore, you must distinguish *message type* and *destination* to avoid granting unnecessary permissions.

### 6.2. Do Not Let Clients Send Directly to Broker Destinations

If a client is allowed to `SEND destination:/topic/private`, the content can be broadcast by the broker to subscriptions listening on that topic **without going through the intended `@MessageMapping` business handler**. For chat or notifications, this poses a risk of notification spoofing or spam.

Standard design:

- Clients send commands to `/app/**`.
- Message security checks that `SEND` targets an allowed endpoint.
- `@MessageMapping` and the service validate permissions and data.
- **The server** then uses `SimpMessagingTemplate` to broadcast to `/topic/**`, `/queue/**`, or `/user/**` as appropriate.

Client `SUBSCRIBE` permissions for broker destinations are managed **separately**. A simple or relay broker does not automatically know each user's ownership unless the application implements checks.

### 6.3. Why Protecting the Inbound Channel Is the Focus

Spring Security Messaging primarily authenticates/authorizes **inbound messages coming from the client**. You should not assume that every **outbound MESSAGE** is re-checked by the same matchers.

Consequences:

1. Block unauthorized subscriptions right at inbound `SUBSCRIBE`.
2. Do not allow clients to SEND directly to protected broker destinations.
3. Before the server broadcasts data, verify identity and resource permissions.
4. If permissions change mid-connection, have a strategy to revoke subscriptions/close the connection or filter data by permissions at the broadcast point.
5. If using an external broker relay, configure permissions and credentials on the broker separately; Spring Security does not replace the external broker's security.

## 7. Destination-Based Message Authorization Is Not Enough: Check Object/Tenant

Suppose clients are allowed to send to `/app/orders.lookup`. Alice sends:

~~~json
{"orderId":2002}
~~~

However, order 2002 belongs to Bob. The `hasRole("USER")` rule only proves Alice has role USER; it **does not** verify that Alice is allowed to view order 2002.

### 7.1. Controllers Must Use the Server-Side Principal

Message handler example:

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderSummary(long orderId, String state) {}

interface OrderService {
    // Must check ownership/tenant in the implementation.
    OrderSummary findVisibleOrder(String username, long orderId);
}

@Controller
class OrderMessageController {

    private final OrderService orders;
    private final SimpMessagingTemplate messaging;

    OrderMessageController(
        OrderService orders,
        SimpMessagingTemplate messaging
    ) {
        this.orders = orders;
        this.messaging = messaging;
    }

    @MessageMapping("/orders.lookup")
    void lookup(@Payload OrderLookup input, Principal principal) {
        // Do not use self-declared userId/role in the STOMP payload.
        OrderSummary order = orders.findVisibleOrder(
            principal.getName(), input.orderId()
        );

        // Broadcast results only to this authenticated user.
        messaging.convertAndSendToUser(
            principal.getName(),
            "/queue/order-results",
            order
        );
    }
}
~~~

`OrderService.findVisibleOrder` is an illustrative interface; a real implementation must **deny or return not found** when the principal does not have permission on the order/tenant, avoiding leaking content or sensitive information. Do not consider a message handler safe simply because it has `@MessageMapping` or requires role USER.

### 7.2. User Destinations and Subscriptions

The client subscribes:

~~~text
SUBSCRIBE
destination:/user/queue/order-results
id:my-results

^@
~~~

`/user/queue/order-results` is a **user destination** mapped by Spring according to principal/session. With proper design, the server uses `convertAndSendToUser(principal.getName(), ...)` rather than letting the client choose the target username.

However, if data is broadcast to the wrong user or the service returns unauthorized data, the `/user` prefix does not fix the vulnerability on its own. Permissions must be checked before broadcasting.

### 7.3. Room/Tenant Topics Need Custom SUBSCRIBE Authorization

Suppose the application has `/topic/orders/2002` and `/topic/orders/1001`. A generic rule:

~~~java
// Risky if each order/topic contains private data:
messages.simpSubscribeDestMatchers("/topic/orders/*").authenticated();
~~~

only requires the user to be logged in; it **does not check permission by orderId**. Alice can try subscribing to Bob's order topic.

For private topics, you should:

- Have a custom `AuthorizationManager<Message<?>>` that checks the message destination and principal against ACL/tenant membership, or a permission-controlled subscription creation flow.
- Verify destination count, patterns, and segments to prevent path variants from bypassing matchers.
- Close or revoke subscriptions that no longer have permission; consider permission changes after a long-lived connection is established.
- Prefer user destinations when the business data is truly private to a single principal.

Do not put a `permitAll("/topic/**")` example into production if topics contain personal data.

## 8. CSRF on STOMP CONNECT: Different from HTTP CSRF

### 8.1. Why Does STOMP CONNECT Need Protection?

A WebSocket handshake using a session cookie can be sent automatically by the browser. Without cross-site origin and message-layer controls, a malicious website could attempt to open a socket using the victim's session.

In Spring Security WebSocket Messaging configuration with `@EnableWebSocketSecurity`, Spring Security documentation/mechanisms require a **valid CSRF token on inbound STOMP `CONNECT`** for same-origin protection. This is a boundary **after the HTTP handshake**: standard CORS preflight is not used to protect native WebSocket handshakes.

The token must be in a **STOMP native header** of the CONNECT frame. It does not necessarily appear in the HTTP GET Upgrade because the browser WebSocket API does not let JavaScript set arbitrary HTTP request headers.

### 8.2. Fetching the CSRF Token via a Protected HTTP Channel

An SPA can fetch the CSRF token via an HTTP endpoint implemented by the application:

~~~java
import java.util.Map;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenEndpoint {

    @GetMapping("/api/csrf")
    Map<String, String> token(
        @RequestAttribute("_csrf") CsrfToken token
    ) {
        return Map.of(
            "headerName", token.getHeaderName(),
            "token", token.getToken()
        );
    }
}
~~~

Operational conditions:

- The `/api/csrf` endpoint **must be implemented and have appropriate access permissions**; Spring does not automatically create this endpoint simply because WebSocket is enabled.
- For a cross-origin frontend, HTTP CORS for `/api/csrf` must allow trusted origins to read the response; **this differs** from the WebSocket endpoint allowlist.
- The token is tied to the session context and the chosen CSRF repository/request handler mechanism. With deferred/masked tokens, you must test how the token is issued for your Spring Security version.
- Do not log the token or allow untrusted origins to read responses containing the token.
- If the token/session changes after login/logout, the client needs to fetch a new token or reconnect according to the designed mechanism.

### 8.3. JavaScript STOMP Sending the Token on CONNECT

Example using the common API of the `@stomp/stompjs` library:

~~~javascript
import { Client } from "@stomp/stompjs";

async function openRealtime() {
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
    connectHeaders: {
      [headerName]: token
    },
    reconnectDelay: 3000,

    onConnect: () => {
      client.subscribe(
        "/user/queue/order-results",
        frame => {
          const data = JSON.parse(frame.body);
          console.log("Order result:", data);
        }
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

**Important distinction:** `connectHeaders` are **STOMP CONNECT native headers**, not HTTP request headers of the WebSocket handshake. The HTTP handshake's `Origin` is generated by the browser from the origin of the running page; scripts cannot arbitrarily set the HTTP `Origin` header to bypass the allowlist.

The frontend snippet assumes the application has an `/api/csrf` endpoint, the user is logged in, the cookie policy allows sending the session, and the Spring backend has STOMP/security properly enabled. The sample does not include UI, logout handling, reconnecting after token rotation, or full retry backoff.

### 8.4. Do Not “Fix” Failed CONNECT by Disabling All CSRF

If the HTTP handshake succeeds but STOMP CONNECT is rejected, you need to distinguish:

- Was the token issued for the right session?
- Was the token placed in the **right STOMP native header**?
- Do the CSRF repository/request handler and STOMP security share the same context?
- Does the connection have an authenticated principal?
- Is the frontend on an allowed origin and is the cookie sent by the browser?
- Is a gateway/broker relay handling headers/protocols differently than expected?

Disabling CSRF on all HTTP endpoints just to make the connection succeed can expose other POST/PUT APIs to risk. If using SockJS fallback, the HTTP requests generated by transports have special characteristics; any CSRF exemption must be **very narrow** when truly necessary, while continuing to protect STOMP CONNECT as designed. Do not treat an HTTP exception as turning off message-layer CSRF.

## 9. Which Layer Handles the Principal and Bearer Token?

### 9.1. Spring by Default Typically Uses the HTTP Handshake Principal

In the session model:

~~~text
HTTP login -> session cookie
    -> WebSocket GET /ws, Spring Security authenticates HTTP
    -> Principal attached to WebSocket session
    -> inbound STOMP CONNECT/SEND/SUBSCRIBE use that principal
~~~

Native STOMP headers like `login` and `passcode` sent by the client **are not by default Spring Security authentication** for the application. You must not treat `login:admin` or `userId:42` in a frame as proof of authentication.

### 9.2. Bearer Token in STOMP CONNECT Is a Different Design

The browser WebSocket API does not allow scripts to add an arbitrary HTTP `Authorization` header to the handshake. Some applications send a bearer token in a **STOMP CONNECT header**, then use a custom `ChannelInterceptor` to:

1. Extract the token from the CONNECT frame.
2. Verify signature, issuer, audience, expiry, and token claims.
3. Build a verified principal.
4. Attach the principal/authorities properly to the messaging session before Spring Security checks permissions.
5. Order interceptors properly so authorization never runs before authentication.
6. Handle token expiration, logout, and reconnection.

This is not a capability enabled automatically just by putting `.authenticated()` on HTTP `/ws`. If the handshake requires authentication while the bearer token only arrives in STOMP CONNECT, the handshake will be blocked beforehand; the design must be consistent.

You should not pass access tokens via URL query strings or STOMP `login` assuming Spring authenticates them automatically. Protect logs/metrics and the TLS connection path.

### 9.3. Initial Authentication Does Not Mean Permanent Permissions

A WebSocket connection can stay open for hours. A user might get locked out, have roles revoked, have a token expire, or lose access to a room/tenant. Checking only once at the handshake lets an old connection keep receiving data.

A sensitive system needs to consider:

- Checking permissions on critical message actions and at data broadcast time.
- Closing connections or canceling subscriptions upon logout/session/permission revocation.
- Limiting session duration, idle time, heartbeat, and message send rate.
- Avoiding storing `SecurityContext`/principal with the wrong scope across sessions.
- Clearly defining how to reconnect and re-authenticate after token expiration.

## 10. Testing Both Boundaries with a Positive/Negative Matrix

A useful WebSocket/STOMP test suite must have **at least two assertion layers**: handshake and message layer.

| Code | Scenario | Expectation | Handling Layer |
| --- | --- | --- | --- |
| H1 | App origin, valid session, proper GET Upgrade | Handshake accepted | HTTP + handshake |
| H2 | Unauthenticated, GET `/ws` | Blocked if HTTP policy requires login | HTTP Security |
| H3 | Origin `https://evil.example.org`, valid session | Handshake rejected by origin policy | Handshake |
| H4 | Look-alike Origin `https://app.example.com.evil.example.org` | Rejected | Handshake |
| H5 | App origin but `http` instead of `https` or different port | Rejected if not in allowlist | Origin policy |
| H6 | Non-browser client spoofing valid Origin without token/session | Cannot bypass authentication | HTTP Security |
| M1 | Handshake succeeded, STOMP CONNECT has valid CSRF token | CONNECTED when principal/security valid | STOMP CONNECT security |
| M2 | Handshake succeeded, CONNECT missing/invalid CSRF token | Rejected when CSRF CONNECT is enabled | STOMP CONNECT security |
| M3 | SEND `/app/orders.lookup` with role USER | Passes destination authorization; still must check object | Inbound MESSAGE + business |
| M4 | SEND `/topic/public` from client | Rejected | Inbound MESSAGE |
| M5 | SUBSCRIBE `/topic/public` when authenticated | Allowed per example policy | Inbound SUBSCRIBE |
| M6 | SUBSCRIBE `/topic/admin` | Rejected | Inbound SUBSCRIBE |
| M7 | SUBSCRIBE `/app/orders.lookup` | Rejected | Inbound SUBSCRIBE |
| M8 | Alice looks up Bob's order | Rejected by business authorization, no Bob data broadcast | Business service |
| M9 | User logs out/role revoked while connection open | Revocation/connection-close policy takes effect as designed | Lifecycle |
| R1 | WebFlux native connection, unauthorized message | Rejected by handler/service; not relying on STOMP annotations | Reactive message handling |

**Negative outcome tests** are essential: not only verify that `SEND` returns `ERROR`, but also verify that **no sensitive data is broadcast to subscriptions** and no business side effects occur.

## 11. Verifying the HTTP Handshake with Real HTTP and WebSocket Tools

### 11.1. Curl Only Simulates the HTTP Upgrade

A command to check headers/routes at the HTTP/1.1 layer:

~~~bash
curl -i --http1.1 "https://api.example.com/ws" \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://evil.example.org"
~~~

**Notes:**

- The example carries no session, so HTTP authentication may reject **before** the origin policy is evaluated; a 401 does not prove Origin validation is working.
- `curl` does not become a full STOMP/WebSocket client; it does not automatically send/read frames according to the application protocol like a WebSocket library.
- Do not conclude HTTP 101 means `CONNECT` or `SUBSCRIBE` is allowed.
- On older Windows PowerShell, use `curl.exe` if `curl` is an alias for `Invoke-WebRequest`.

To test origin rejection independently of auth, you need a test account with a valid session or a test environment configured with appropriate authentication and inspect the actual response.

### 11.2. Testing the Handshake from Two Browser Origins

Prepare two test pages owned by the team:

- `https://app.example.com`: allowed.
- `https://evil.example.org`: disallowed.

Each page runs:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");

socket.addEventListener("open", () => {
  console.log("HTTP handshake/WebSocket opened");
});

socket.addEventListener("error", event => {
  console.error("Connection rejected/network error", event);
});

socket.addEventListener("close", event => {
  console.log("Connection closed:", event.code, event.reason);
});
~~~

The code above only tests the **WebSocket handshake** and does not perform STOMP CONNECT. Therefore, you may see the socket open and quickly close because the server is waiting for a STOMP frame or times out. To prove end-to-end STOMP, use `@stomp/stompjs` and send CONNECT with the appropriate token.

In DevTools, inspect the `/ws` WebSocket request, the 101/401/403 response, and `Origin`. Once open, check the Messages/Frames tab to verify `CONNECT`, `CONNECTED`, `SUBSCRIBE`, `SEND`, and `ERROR`. Do not use real production data.

### 11.3. Automated Testing with a WebSocket STOMP Client

In a Servlet integration environment, use a test client that executes both the HTTP handshake and STOMP frames, such as `WebSocketStompClient` with `StandardWebSocketClient`. Assertions should include:

1. Unauthenticated handshake is rejected per HTTP policy.
2. Disallowed Origin is rejected **even with a valid test session**.
3. Valid session + correct CSRF CONNECT receives `CONNECTED`.
4. CONNECT missing/invalid CSRF is not accepted.
5. SEND to `/topic/public` is rejected.
6. SUBSCRIBE `/topic/admin` is rejected.
7. SUBSCRIBE to the appropriate user destination and SEND `/app/orders.lookup` for the user's own order returns the correct result.
8. Querying another user's order returns no information and creates no side effects.

STOMP-layer assertions typically require timeouts, `ERROR` handlers, connection close states, and asynchronous synchronization mechanisms; **do not** substitute HTTP 200/101 for frame outcomes.

`MockMvc` is useful for testing HTTP authentication, the CSRF endpoint, and request matchers in a Servlet app, but `MockMvc GET /ws` alone **does not fully simulate WebSocket upgrade and all STOMP frames**. Integration tests via a WebSocket client are required.

## 12. STOMP/SockJS Fallback and HTTP CSRF: Controlled Exceptions

Some frontends use SockJS to support fallback transports, such as XHR streaming/polling. When `.withSockJS()` is enabled on the endpoint:

- Actual paths can be `/ws/info`, `/ws/{server}/{session}/{transport}`, and other HTTP requests.
- Some transports use **HTTP POST**, causing Spring Security HTTP CSRF protection to reject them if it treats them as state-changing POSTs.
- Browser CORS for XHR fallback **may** be involved, unlike native WebSocket handshakes.
- `setAllowedOrigins(...)`/SockJS origin policies need to be evaluated for both WebSocket and fallback transports.
- Cookies, SameSite, CORS, and proxy headers may behave differently across transports.

**Do not disable CSRF for all URLs** just to make SockJS work. If the design strictly requires exempting CSRF on HTTP transport URLs generated by SockJS, the exception must be scoped to **exact endpoints/transports** and must continue protecting **STOMP CONNECT** and message authorization.

Similarly, having default HTTP CSRF enabled does not prove STOMP `SEND` frames are checked for CSRF/authorization. You must test at the proper layer.

For new security policies or well-controlled environments, consider supporting only native WebSocket to simplify the attack surface; decide based on actual client requirements.

## 13. Reactive WebFlux Comparison: Native WebSocket Is Not Servlet STOMP Broker

Spring WebFlux provides `WebSocketHandler` with `WebSocketSession` and Reactive APIs. This is an interface for handling text/binary WebSocket messages; it **does not automatically provide STOMP broker routing via `@EnableWebSocketMessageBroker`** like the Servlet configuration above.

If a WebFlux application uses native WebSocket:

- `ServerHttpSecurity` protects the HTTP handshake route.
- Origin allowlist must be enforced at the handshake or an appropriate WebFilter/adapter.
- `WebSocketHandler` must **parse, validate, and authorize each message**, including action type, target object, and resource limits.
- If the application needs STOMP semantics on Reactive, you must choose an appropriate library/broker/bridge implementation and build a separate message security policy; do not copy Servlet's `@EnableWebSocketSecurity` and assume it applies.
- `CorsWebFilter` and `ServerHttpSecurity.cors(...)` handle CORS for HTTP/WebFlux routes when appropriate; they are **not** automatic checks for all native WebSocket messages.

### 13.1. HTTP Handshake Security Configuration for WebFlux

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveWebSocketHandshakeSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

Just like Servlet, `authenticated()` requires login credentials on the HTTP handshake. It **does not check permissions inside individual text/binary frames** after the connection is established.

### 13.2. Example WebFilter Blocking Origins Outside the Allowlist

An illustrative example for route `/ws` serving only browsers on one trusted origin:

~~~java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.WebFilter;

@Configuration
class ReactiveWebSocketOriginSecurity {

    private static final Set<String> ALLOWED_ORIGINS =
        Set.of("https://app.example.com");

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter webSocketOriginFilter() {
        return (exchange, chain) -> {
            String path = exchange.getRequest().getPath().value();

            if ("/ws".equals(path)) {
                String origin =
                    exchange.getRequest().getHeaders().getOrigin();

                if (origin == null || !ALLOWED_ORIGINS.contains(origin)) {
                    exchange.getResponse().setStatusCode(HttpStatus.FORBIDDEN);
                    return exchange.getResponse().setComplete();
                }
            }

            return chain.filter(exchange);
        };
    }
}
~~~

This is **one illustrative option**, not the only Origin validation mechanism in WebFlux. It assumes the `/ws` route is solely for browser WebSockets, so it also rejects requests missing an Origin. Real systems need to verify routing behind proxies, Origin normalization, supported transports, and WebFilter ordering. Non-browser clients can still spoof Origin; **authentication is mandatory**.

Do not use substring matching like `origin.contains("example.com")` because it can let look-alike hosts slip through. When the system has multiple valid origins, maintain a finite allowlist.

### 13.3. Handler Pattern Checking Each Message

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeCommandService {
    // Implementation must parse, validate, and authorize each command
    // according to principal + requested object/tenant.
    Mono<Void> validateAuthorizeAndHandle(
        Principal principal,
        String payload
    );
}

class AuthorizedWebSocketHandlers {

    static WebSocketHandler handler(RealtimeCommandService commands) {
        return session ->
            session.getHandshakeInfo().getPrincipal()
                .switchIfEmpty(Mono.error(
                    new AccessDeniedException("Login required")))
                .flatMap(principal ->
                    session.receive()
                        .concatMap(message ->
                            commands.validateAuthorizeAndHandle(
                                principal,
                                message.getPayloadAsText()
                            ))
                        .then()
                );
    }
}
~~~

The example focuses on the checkpoint: **every message must have its syntax validated, size/rate limited, and authorized by the service according to principal + target data**. `RealtimeCommandService` is an illustrative interface without an implementation; the code needs to be integrated with the corresponding `HandlerMapping` and `WebSocketHandlerAdapter` in a real application.

When sending messages back to the client, permissions must be checked and data must not be sent to another session due to misrouting. For endpoints with sensitive data, add ways to close the connection when violations are detected and control backpressure/rate limiting.

## 14. Common Implementation Pitfalls

| Symptom | Layer to Investigate | How to Diagnose |
| --- | --- | --- |
| HTTP handshake 401/302 | HTTP authentication | Was cookie/token sent? Is `/ws` in the right SecurityFilterChain? |
| HTTP handshake 403 from unfamiliar browser origin | Origin policy | Check `Origin` and `setAllowedOrigins`/WebFilter |
| Handshake 101 then STOMP CONNECT rejected | Message security/CSRF CONNECT | Inspect CONNECT frame, principal, and CSRF native header |
| Valid STOMP CONNECT but SEND denied | Destination/role matcher | Read `simpDestMatchers` and rule ordering |
| Client can send directly to `/topic/**` | Overly broad inbound MESSAGE policy | Block SEND to broker destinations |
| Regular user can subscribe to `/topic/admin` | Overly broad SUBSCRIBE policy | Allow only intended destinations, check tenant |
| User A receives User B's order | Business authorization/routing | Check ownership before broadcasting and user destination |
| After logout socket still receives messages | Session lifecycle/revocation | Close session, revoke subscriptions, and revalidate permissions |
| Browser REST CORS is right yet WebSocket from unfamiliar origin still opens | Confusing CORS with WebSocket Origin validation | Check handshake Origin independently of ACAO |
| SockJS fallback 403 while native WebSocket works | HTTP CSRF/CORS on fallback transport | Check transport POSTs, cookies, Origin, and narrow exception |
| Browser does not send session cookie on handshake | Cookie policy | SameSite, Secure, domain/path, cross-site restrictions |
| Proxy returns 400/426 or does not reach 101 | WebSocket upgrade/routing | Upgrade headers, TLS termination, HTTP version |
| STOMP auth using `login:admin` not accepted | Mistakenly trusting native headers | Authenticate principal from HTTP or interceptor validating real bearer token |
| WebFlux handler passed HTTP auth but accepts unauthorized commands | Missing per-message authorization | Parse, validate, and authorize every message in the service |
| Connection closed due to oversized frame | Message size/resource limits | Check size, send buffer, timeouts, and rate limiting |
| Browser console shows CSP `connect-src` violation | Frontend CSP | Add `wss://api.example.com` if permitted |
| Fake notifications appear even without send permission | Server lets client publish directly to broker | Route through `/app/**` and business handler |
| Cross-origin WebSocket from non-browser still connects with spoofed Origin | Origin is not authentication | Require valid token/session and server-side authorization |

### 14.1. Diagnostic Hints by Stage

1. **No 101 yet:** check HTTP handshake, TLS/proxy, Origin policy, and HTTP authentication.
2. **Got 101, no CONNECTED yet:** check STOMP CONNECT, native CSRF header, principal, and inbound interceptors.
3. **Got CONNECTED, SEND rejected:** check MESSAGE destination, role, and business authorization.
4. **Got CONNECTED, SUBSCRIBE rejected:** check SUBSCRIBE destination/tenant permissions.
5. **SUBSCRIBE succeeded but receiving wrong data:** check server routing, owner/tenant, outbound data isolation, and lifecycle.
6. **Fails only behind proxy/SockJS:** check transport, HTTP routes, Origin/cookie forwarding, and gateway timeouts.

Never solve an error at one stage by turning off security at another stage.

## 15. Combining with Other HTTP Protection Layers

| Mechanism | Responsibility Boundary |
| --- | --- |
| **CORS for HTTP REST** | Browser may read cross-origin responses of HTTP requests; does not automatically protect native WebSocket |
| **Origin validation at handshake** | Restricts which websites a browser can use to open WebSocket; does not replace identity |
| **CSRF on STOMP CONNECT** | Protects establishing a messaging session when the browser may send credentials automatically |
| **Message authorization** | Restricts `SEND`/`SUBSCRIBE` by type, destination, principal |
| **Business authorization** | Ownership, role, scope, tenant, permissions on the real object |
| **HTTP authentication/session** | Verifies identity on handshake when using HTTP session/token |
| **CSP `connect-src`** | Frontend only connects to allowed `wss://`/HTTP endpoints; not server-side authorization |
| **TLS/WSS, HSTS** | Protects transport and HTTPS policy; WSS avoids sending data over unencrypted WebSocket |
| **HTTP firewall** | Rejects malformed HTTP handshakes; does not directly parse all STOMP payloads |
| **Cookie attributes** | `Secure`, `HttpOnly`, `SameSite`, Domain/Path help limit session cookie usage |
| **Rate limit/quotas** | Mitigates SEND spam, subscription fan-out, memory exhaustion, slow clients |
| **Cache-Control** | Protects HTTP responses carrying session/CSRF tokens; does not replace message-layer authorization |

**XSS is a special risk:** if an attacker executes JavaScript inside a trusted frontend, that script can exercise that user's WebSocket/STOMP permissions. CSP and XSS defenses reduce this risk, while the backend must still enforce permissions per object/action.

## 16. WebSocket/STOMP Security Implementation Checklist

- [ ] HTTP handshake has authentication and proper route matchers for `/ws`, including fallback paths if SockJS is enabled.
- [ ] Native WebSocket endpoint has an exact Origin allowlist; do not confuse with HTTP REST ACAO.
- [ ] Browsers only use `wss://` in production over TLS; proxy supports upgrade and preserves required routes/Origin.
- [ ] Session cookies have appropriate `Secure`, `HttpOnly`, `SameSite`/Domain/Path; avoid uncontrolled query tokens.
- [ ] STOMP CONNECT is CSRF-protected per the Spring Messaging configuration in use, and the client sends the token in the right native STOMP header.
- [ ] If authenticating with a bearer token in STOMP CONNECT, an interceptor validates the token, sets the principal in proper order, and handles token expiry.
- [ ] MESSAGE/SUBSCRIBE rules are **deny by default**, preventing clients from sending directly to broker destinations.
- [ ] `SUBSCRIBE` to private topics/user destinations is restricted by principal and appropriate ownership/tenant.
- [ ] `@MessageMapping`/service verifies role, action, object ID, and tenant against server data.
- [ ] Never use `Origin`, STOMP `login`, or `userId` in payloads as proof of identity.
- [ ] Have a plan to close sessions/revoke subscriptions upon logout, permission revocation, or token expiration.
- [ ] Set limits on payload size, rate, subscription count, heartbeat, timeout, and backpressure control.
- [ ] With an external broker relay, broker ACLs/credentials and routing are also evaluated.
- [ ] Test HTTP 101/401/403, STOMP CONNECT/ERROR, SEND/SUBSCRIBE, and actual received data separately.
- [ ] Test unfamiliar origins, non-browser clients spoofing Origin, missing roles, other users' objects, and revoked sessions.
- [ ] WebFlux native WebSocket is protected with `ServerHttpSecurity` **and** per-message checks in handler/service, not assuming Servlet `@EnableWebSocketSecurity` works.
- [ ] CSP `connect-src`, TLS/HSTS, HTTP CSRF, HTTP firewall, and other security headers are not arbitrarily relaxed to work around a handshake error.

## 17. Scenario Questions and Solutions

**Scenario 1 — Checking Only 101.** A logged-in user opens WebSocket successfully; the dev team sees HTTP 101 and declares all messages safe. What is missing?

**Solution:** Verification of STOMP CONNECT, CSRF on CONNECT when applicable, inbound SEND/SUBSCRIBE authorization, business ownership/tenant checks, and connection lifecycle management.

**Scenario 2 — REST Has a CORS Allowlist.** `http.cors(...)` for HTTP REST accepts only the app origin. An unfamiliar site still tries `new WebSocket(...)` to `/ws`. Why is extra Origin validation needed?

**Solution:** Native WebSocket handshakes are not protected by Fetch CORS preflight/ACAO like HTTP APIs. The server needs separate Origin validation to prevent CSWSH, alongside authentication and message authorization.

**Scenario 3 — Spoofed Header.** A non-browser client sends `Origin: https://app.example.com` in the handshake even though it is not the app page. Does this authenticate it?

**Solution:** No. Origin is a source signal that helps block malicious websites in browsers; non-browser clients can spoof it. You must verify tokens/sessions and check permissions on the server.

**Scenario 4 — CSRF CONNECT.** HTTP handshake returns 101, but STOMP CONNECT is rejected. The client already sent `X-CSRF-TOKEN` in another HTTP Fetch request. Is that enough?

**Solution:** No. When Spring Security Messaging requires CSRF on STOMP CONNECT, the client must send a valid token as a **native STOMP CONNECT header** bound to the right session; a token in another request does not automatically appear inside the frame.

**Scenario 5 — Sending Directly to a Topic.** A client SENDs to `/topic/public` and all subscribers receive the message as if the server announced it. Where is the bug?

**Solution:** Message authorization allowed SEND directly to a broker destination. Only allow clients to SEND to designated `/app/**` endpoints so the handler/business service validates it before the server broadcasts.

**Scenario 6 — Subscribing to Another User's Data.** Alice has role USER and can subscribe to `/topic/orders/*`; Alice picks Bob's order. Why is role-only insufficient?

**Solution:** Role USER does not prove ownership of the order ID. You must authorize subscriptions by order/tenant and verify data before broadcasting, or use user destinations with secure routing.

**Scenario 7 — Still Receiving Notifications After Logout.** Alice logs out over HTTP, yet her open WebSocket keeps receiving messages. Does CORS fix this?

**Solution:** No. The connection has its own lifecycle; you need a mechanism to close/revalidate sessions, revoke subscriptions, and check permissions at broadcast time.

**Scenario 8 — Browser Disallows Authorization Handshake.** An SPA has a bearer token and wants to add an HTTP Authorization header to `new WebSocket(...)`. Why can't it do that like Fetch?

**Solution:** The browser WebSocket API does not support arbitrarily setting request headers like Fetch. A clear authentication design is needed (session cookie at HTTP handshake, or token verified in STOMP CONNECT/appropriate transport) while avoiding exposing tokens in URLs.

**Scenario 9 — SockJS POST Gets 403.** Native WebSocket succeeds, while SockJS fallback XHR POST is blocked by HTTP CSRF. Should we disable all CSRF?

**Solution:** No. Distinguish HTTP transport requests from STOMP CONNECT, scope any needed exception precisely, and keep protecting business HTTP POSTs, CONNECT, and message authorization.

**Scenario 10 — WebFlux Native Handler.** WebFlux configured `ServerHttpSecurity.pathMatchers("/ws").authenticated()`, yet a client sends a text JSON command to delete someone else's account. Is it automatically protected?

**Solution:** No. The security chain protects the handshake, whereas each WebSocket message must be parsed, validated, and authorized by the handler/service according to principal, action, and target resource.

**Scenario 11 — CSP.** The frontend has CSP `connect-src 'self'` and JavaScript cannot open `wss://api.example.com/ws` even though the server allows the Origin. What needs to be fixed?

**Solution:** Frontend CSP can block the connection before the handshake. Add the `wss://api.example.com` endpoint to `connect-src` only when truly trusted; do not drop Origin/auth/message authorization on the backend.

**Scenario 12 — Client Self-Declares Role.** A STOMP SEND has body `{"role":"ADMIN","orderId":2002}` from Alice. Can this role be relied on to grant admin data?

**Solution:** No. Roles and principals must come from the server-side authenticated context; the service checks permissions on the real order/tenant. The payload is untrusted input.

---

**Remember:** **The HTTP handshake only decides whether to open the WebSocket channel and attach an initial identity; STOMP CONNECT and SEND/SUBSCRIBE frames have their own security boundaries.** REST CORS does not automatically protect native WebSocket, Origin validation does not replace authentication, and `authenticated()` on `/ws` does not replace authorization at the message/object layer. Use Spring Security WebSocket Messaging with CSRF CONNECT and a strict destination allowlist for Servlet STOMP; with WebFlux native WebSocket, check the handshake **and every message** in the Reactive pipeline. Always coordinate TLS/WSS, cookies/sessions, CSRF, CSP, HTTP firewall, and end-to-end testing.
