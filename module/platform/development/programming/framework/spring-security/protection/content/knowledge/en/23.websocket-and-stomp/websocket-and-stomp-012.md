# Limitations When Using Plain WebSocket or Other Reactive Models

## 1. Opening Scenario: Switching from STOMP to Plain WebSocket While Forgetting to Update Security

A Spring Security application uses WebSocket Message Broker with STOMP. The frontend opens `/ws`, sends STOMP `CONNECT` with a CSRF token, then `SEND /app/orders.lookup` or `SUBSCRIBE /user/queue/order-results`. The backend enables `@EnableWebSocketSecurity` with `AuthorizationManager<Message<?>>` to inspect those inbound messages.

The development team switches to native WebSocket to reduce broker dependency and changes the client to:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws/orders");

socket.onopen = () => {
  socket.send(JSON.stringify({
    type: "orders.lookup",
    orderId: 2002
  }));
};
~~~

The HTTP handshake returns `101 Switching Protocols` and text messages are sent successfully. Seeing `@EnableWebSocketSecurity` still present, developers assume `CsrfChannelInterceptor` and `simpDestMatchers("/app/**")` continue protecting this request. **That is a dangerous assumption:** native WebSocket does not automatically create STOMP `CONNECT`, `SEND`, `SUBSCRIBE`, native STOMP headers, or destination semantics. Spring Security Messaging matchers and interceptors designed for STOMP **do not automatically intercept a plain `WebSocketHandler`**.

Likewise, when moving to **Spring WebFlux native WebSocket**, HTTP security uses `SecurityWebFilterChain` while message handling uses `Flux`/`Mono`. You cannot copy Servlet `SecurityFilterChain` or STOMP security matchers verbatim and declare every frame authorized.

This lesson belongs to the **WebSocket and STOMP** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** learning service, covering HTTP and browser protections with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection across Servlet and Reactive. The lesson focuses on **limitations when using plain WebSocket or other Reactive models**, and how to build equivalent protection layers.

### Learning Objectives

After this lesson, learners can:

1. Compare Servlet/STOMP brokers, Servlet native `TextWebSocketHandler`, WebFlux native `WebSocketHandler`, and other Reactive models.
2. Explain precisely when `@EnableWebSocketSecurity`/`CsrfChannelInterceptor`/`simpSubscribeDestMatchers` do not apply.
3. Separate HTTP handshake security from authentication and authorization at the application-message level.
4. Preserve Origin allowlists, HTTP authentication, cookie protections, and CSWSH defenses in native WebSocket.
5. Design a protocol/state machine that processes no business messages until the principal is verified.
6. Authorize actions, resources, subscriptions, outbound data, tenants, and object ownership yourself.
7. Write Spring Servlet native and WebFlux native configurations/handlers aligned with trust boundaries.
8. Manage Reactor Context, backpressure, blocking calls, session expiry, logout, and revocation.
9. Contrast RSocket, GraphQL subscriptions, Socket.IO, and SSE with STOMP.
10. Test handshake/Origin, authentication, message ACLs, data leaks, and connection lifecycle using the right tools.

The `example.com` hosts, paths, and business entities are illustrative only. Code samples target modern Spring Framework/Security on Java 17+; verify versions and run integration tests in your actual project.

## 2. Technology Map: Sharing WebSocket Does Not Mean Sharing the Same Security Pipeline

| Model | Application Protocol | Typical Spring APIs | Message Security Mechanism |
| --- | --- | --- | --- |
| Spring MVC + STOMP broker | STOMP `CONNECT`/`SEND`/`SUBSCRIBE` | `@EnableWebSocketMessageBroker`, `StompEndpointRegistry`, `@MessageMapping` | `@EnableWebSocketSecurity`, CONNECT CSRF, `AuthorizationManager<Message<?>>` when properly configured |
| Servlet native WebSocket | App-defined text/binary messages | `@EnableWebSocket`, `WebSocketConfigurer`, `TextWebSocketHandler` | **App implements per-message security itself** |
| WebFlux native WebSocket | Reactive `Flux<WebSocketMessage>`; custom protocol | `WebSocketHandler`, `WebSocketSession`, `HandlerMapping` | **App implements per-message security itself** |
| RSocket over WebSocket | RSocket setup/request/stream/channel frames | RSocket framework and matching RSocket Security integration | By RSocket route/metadata/stream, **not STOMP** |
| GraphQL over WebSocket | GraphQL connection/operation/subscription messages | GraphQL server/WS subprotocol implementation | By connection, operation, field, and data |
| Socket.IO or custom protocol | Events, namespaces, rooms | Dedicated library/protocol | By namespace/event/room/tenant, not STOMP |
| SSE | Unidirectional HTTP response stream | MVC `SseEmitter` or WebFlux stream | HTTP auth + per-event data ACLs |

**WebSocket is only a transport.** Transport does not define who may send which command, listen to which topic, or access which order ID.

### 2.1. STOMP Verbs Do Not Naturally Exist in Raw WebSocket

~~~text
STOMP:
  CONNECT -> STOMP integration auth/CSRF
  SEND /app/orders.lookup -> MESSAGE destination authorization
  SUBSCRIBE /topic/orders/2002 -> SUBSCRIBE authorization

Plain WebSocket:
  HTTP Upgrade -> socket opens
  Text frame {"type":"orders.lookup","orderId":2002}
  Text frame {"type":"subscribe","topic":"orders/2002"}
  App-invented JSON actions/topics
~~~

A JSON field `"type":"connect"` **does not automatically become a STOMP CONNECT**. There is no built-in `SimpMessageType.MESSAGE` or `SUBSCRIBE` for Spring Security Messaging to evaluate if STOMP infrastructure is unused.

### 2.2. Layers Still Required in Every Model

- HTTP authentication, TLS, Origin validation, and browser cookie policy at the handshake.
- Schema validation, action allowlist, rate/size limits, and trusted principal.
- Object/tenant ACLs on business actions.
- Subscription/room membership checks by resource.
- Outbound data routing protection and handling permission changes.
- Session/token revocation, resource cleanup, and log redaction.

**Never equate “authenticated at handshake” with “every message is authorized.”**

## 3. Flow Tree: Which Security Remains and Which Must Be Rewritten?

~~~mermaid
flowchart TD
    A["Browser / non-browser"] --> B["HTTP handshake + Origin"]
    B --> C["HTTP auth, TLS, cookie, firewall"]
    C --> D{"Protocol?"}
    D -- "STOMP Spring broker" --> E["STOMP CONNECT + CSRF + Principal"]
    E --> F["MESSAGE/SUBSCRIBE AuthorizationManager"]
    F --> G["Service object ACL"]
    D -- "Servlet native WebSocket" --> H["TextWebSocketHandler"]
    H --> I["Custom action/subscribe authorization"]
    I --> G
    D -- "WebFlux native WebSocket" --> J["Reactive WebSocketHandler"]
    J --> K["Reactive action/subscribe authorization"]
    K --> G
    G --> L["Outbound filtering / revocation / resource limits"]
~~~

HTTP security integration can still protect the handshake, yet there is no automatic reason for a raw text frame to pass through `CsrfChannelInterceptor`, `MessageMatcherDelegatingAuthorizationManager`, or the user destination broker. That is a **different processing path** requiring review as a security-critical migration.

## 4. HTTP Handshake and Application Messages Must Be Separated

### 4.1. Illustrative Handshake

~~~http
GET /ws/orders HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
Cookie: SESSION=<cookie-if-browser-allows>
~~~

On HTTP/1.1 success:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <server-generated-value>
~~~

WebSocket over other HTTP versions may handshake differently, yet the core point stays the same: **HTTP request security runs before transport is ready**, and data sent post-upgrade does not consist of separate HTTP POST/PUT requests.

### 4.2. HTTP 101 Does Not Authorize Individual Business Actions

Servlet's `SecurityFilterChain` or Reactive's `SecurityWebFilterChain` can require HTTP `GET /ws/orders` to be authenticated. However:

- HTTP `authorizeHttpRequests` or `authorizeExchange` does not re-run for each WebSocket text/binary frame.
- HTTP `CsrfFilter` or Reactive HTTP CSRF does not check each `orders.cancel` JSON frame like a REST POST.
- Browser WebSocket does not use Fetch CORS preflight OPTIONS like HTTP Fetch.
- HTTP 101 only proves transport opened, **not that the user may view Bob's order**.
- A WebSocket session can outlive changes in HTTP session/JWT/role state.

### 4.3. HTTP Error Responses Differ from Protocol Errors

| Observation | Stage |
| --- | --- |
| HTTP 401/302 | Login/auth entry point before handshake |
| HTTP 403 | HTTP authorization, Origin, or firewall before upgrade |
| CSP `connect-src` blocks | Browser policy before or during socket open |
| HTTP 101 yet later frame rejected | App protocol, per-message authorization |
| WebSocket close code `1008` | Policy violation post-handshake |
| Client receives another user's order | Service/outbound ACL, not HTTP status |

After HTTP 101, do not expect a new HTTP 403 response for each JSON frame. Handle errors with appropriate protocol responses/close semantics.

## 5. Servlet Native WebSocket: Registering Handler Without STOMP Broker

### 5.1. Basic WebSocketConfigurer

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration
@EnableWebSocket
class NativeWebSocketConfiguration implements WebSocketConfigurer {

    private final OrderNativeWebSocketHandler handler;

    NativeWebSocketConfiguration(OrderNativeWebSocketHandler handler) {
        this.handler = handler;
    }

    @Override
    public void registerWebSocketHandlers(
        WebSocketHandlerRegistry registry
    ) {
        registry.addHandler(handler, "/ws/orders")
            .setAllowedOrigins("https://app.example.com");
    }
}
~~~

`@EnableWebSocket` for Servlet native handlers **differs** from `@EnableWebSocketMessageBroker` for STOMP. `setAllowedOrigins` decides which browser websites may connect, not authenticating Alice or checking permissions on order IDs.

A non-browser client can spoof Origin, so authentication is still needed.

### 5.2. HTTP SecurityFilterChain Protects Only Handshake and APIs

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHandshakeSecurity {

    @Bean
    SecurityFilterChain chain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/ws/orders")
                    .authenticated()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(form -> form.permitAll())
            // Do not disable HTTP CSRF app-wide.
            .build();
    }
}
~~~

The example uses HTTP session authentication: the browser sends cookies on the GET handshake, and Spring Security verifies the principal. `formLogin` requires a real user store/login flow. Cookie-authenticated REST POSTs remain protected by HTTP CSRF per policy; **native WebSocket frames post-handshake are not automatically processed by HTTP CsrfFilter**.

If the client carries a bearer token only in the first JSON message with no HTTP cookie, `authenticated()` on the route will block before the first frame can be sent. Never combine two models without deliberate design.

### 5.3. Handler Receives Principal and Checks Object ACL

~~~java
import java.io.IOException;
import java.security.Principal;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

record OrderView(long orderId, String state) {}

interface OrderVisibilityService {
    // Implementation must verify real ownership/tenant.
    OrderView findVisible(String username, long orderId);
}

@Component
class OrderNativeWebSocketHandler extends TextWebSocketHandler {

    private final ObjectMapper mapper;
    private final OrderVisibilityService orders;

    OrderNativeWebSocketHandler(
        ObjectMapper mapper,
        OrderVisibilityService orders
    ) {
        this.mapper = mapper;
        this.orders = orders;
    }

    @Override
    protected void handleTextMessage(
        WebSocketSession session,
        TextMessage message
    ) throws IOException {
        Principal principal = session.getPrincipal();

        if (principal == null) {
            session.close(CloseStatus.POLICY_VIOLATION);
            return;
        }

        JsonNode data = mapper.readTree(message.getPayload());

        if (data == null || !data.isObject()
                || !"orders.lookup".equals(data.path("type").asText())
                || !data.path("orderId").isIntegralNumber()
                || !data.path("orderId").canConvertToLong()) {
            session.close(CloseStatus.BAD_DATA);
            return;
        }

        long orderId = data.path("orderId").asLong();

        OrderView result = orders.findVisible(
            principal.getName(),
            orderId
        );

        session.sendMessage(new TextMessage(
            mapper.writeValueAsString(result)
        ));
    }
}
~~~

**Example limitations:** This is an illustrative handler, not production-ready. Production needs error handling, deeper schema validation, payload/rate limits, concurrency-safe writes, close lifecycle, auditing, session revocation, and object checks in the service. `OrderVisibilityService` must never merely call `findById` and return any order.

### 5.4. Never Trust role/userId in JSON

~~~json
{
  "type": "orders.lookup",
  "orderId": 2002,
  "userId": "bob",
  "role": "ADMIN"
}
~~~

If Alice sends the payload above, the server still uses **Principal Alice** from authentication rather than taking `userId`/`role` as the identity source. Order ID 2002 belonging to Bob must be rejected if Alice lacks permission, even though Alice is logged in and the WebSocket handshake succeeded.

## 6. Servlet Native: Protocol Actions Replacing STOMP SEND/SUBSCRIBE

### 6.1. Defining a Command Allowlist

~~~text
orders.lookup       -> read authorized order
orders.cancel       -> conditional state change
orders.subscribe    -> receive updates for authorized order/tenant
orders.unsubscribe  -> cancel per-session subscription
chat.publish        -> send to room where user is a member
chat.subscribe      -> listen to permitted room
admin.broadcast     -> admin-privileged users only
unknown             -> deny
~~~

If a native handler checks only `session.getPrincipal() != null` and permits every `type`, regular users can send admin commands or listen to other tenants. Enforce separate permissions by **action and resource**.

### 6.2. Subscribe Grants Permission to Receive Future Data

~~~json
{"type":"orders.subscribe","orderId":2002}
~~~

Someone authorized to send `orders.lookup` is not automatically authorized to subscribe to updates for order 2002. For subscriptions, verify:

1. Principal is verified.
2. ID/resource/tenant are valid.
3. Subscribe permission at subscription time.
4. Subscription and fan-out quotas.
5. Permission changes post-subscribe.
6. Exact targets when the server broadcasts data.
7. Cleanup when the socket closes/logs out.

Never treat a single successful `subscribe` as “permanent permission.”

### 6.3. Native Has No Built-In User Destination Broker

In STOMP, `/user/queue/...` and `SimpMessagingTemplate#convertAndSendToUser` assist routing by principal/session. A plain `TextWebSocketHandler` has no equivalent built-in broker registry. The application must manage user→connections mapping, multi-tab/devices, multi-node brokers, and pre-outbound data checks itself.

## 7. WebFlux Native: Registering WebSocketHandler and Adapter

### 7.1. WebFlux Is Not Servlet STOMP Automatically

Native Spring WebFlux uses:

- `org.springframework.web.reactive.socket.WebSocketHandler`.
- `WebSocketSession` and `WebSocketMessage`.
- `HandlerMapping` mapping URLs to handlers.
- `WebSocketHandlerAdapter`/`WebSocketService` for the upgrade process.
- Reactor `Flux`/`Mono` to process messages.

There is no reason for these frames to automatically traverse STOMP's `CsrfChannelInterceptor` or `MessageMatcherDelegatingAuthorizationManager`.

### 7.2. Illustrative Mapping + Adapter

~~~java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.HandlerMapping;
import org.springframework.web.reactive.handler.SimpleUrlHandlerMapping;
import org.springframework.web.reactive.socket.server.support.WebSocketHandlerAdapter;

@Configuration
class NativeReactiveWebSocketConfig {

    @Bean
    HandlerMapping webSocketMapping(
        AuthorizedReactiveOrderHandler handler
    ) {
        SimpleUrlHandlerMapping mapping =
            new SimpleUrlHandlerMapping();
        mapping.setUrlMap(Map.of("/ws/orders", handler));
        mapping.setOrder(-1);
        return mapping;
    }

    @Bean
    WebSocketHandlerAdapter webSocketHandlerAdapter() {
        return new WebSocketHandlerAdapter();
    }
}
~~~

This is routing infrastructure; it **does not** automatically create authentication, Origin validation, or business authorization. If Spring Boot/framework already provides an appropriate `WebSocketHandlerAdapter`, avoid arbitrarily creating duplicate beans in the same role; verify actual HandlerMapping priority.

### 7.3. Reactive WebSocketHandler with Permission Check

~~~java
import java.security.Principal;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.socket.WebSocketHandler;
import org.springframework.web.reactive.socket.WebSocketMessage;
import org.springframework.web.reactive.socket.WebSocketSession;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

interface ReactiveOrderService {
    // Parse/validate message, check action, order/tenant ACL.
    Mono<String> authorizeAndReply(
        Principal user, String rawText
    );
}

@Component
class AuthorizedReactiveOrderHandler implements WebSocketHandler {

    private final ReactiveOrderService orders;

    AuthorizedReactiveOrderHandler(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @Override
    public Mono<Void> handle(WebSocketSession session) {
        return session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")
            ))
            .flatMap(user -> {
                Flux<WebSocketMessage> replies = session.receive()
                    .concatMap(frame -> {
                        if (frame.getType() !=
                                WebSocketMessage.Type.TEXT) {
                            return Mono.error(
                                new IllegalArgumentException(
                                    "Unsupported frame"
                                )
                            );
                        }

                        if (frame.getPayload()
                                .readableByteCount() > 8192) {
                            return Mono.error(
                                new IllegalArgumentException(
                                    "Message too large"
                                )
                            );
                        }

                        return orders.authorizeAndReply(
                                user, frame.getPayloadAsText()
                            )
                            .map(session::textMessage);
                    });

                return session.send(replies);
            });
    }
}
~~~

`ReactiveOrderService` is only an interface. Production requires protocol-appropriate schema/payload limits, output queue limits, rate limits, error redaction, cancellation, auth expiry, and tenant permissions. `concatMap` partially serializes processing yet does not replace security, quotas, or flow control. If using blocking database/API calls in the service, switch to nonblocking I/O or isolate blocking work on a bounded scheduler.

### 7.4. Avoid Manual subscribe() and Returning Mono.empty()

Anti-example:

~~~java
// Wrong because unmanaged subscriptions and lifecycle detach from handler.
session.receive().subscribe(frame -> {
    service.execute(frame.getPayloadAsText()).subscribe();
});
return Mono.empty();
~~~

The handler can complete prematurely, losing cancellation, errors, and Reactor Context, causing resource leaks. **Return a reactive composition** such as `session.send(replies)`; never spawn nested subscriptions just to process “faster.”

## 8. Reactive SecurityWebFilterChain Only Protects the HTTP Handshake

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class NativeReactiveHttpSecurity {

    @Bean
    SecurityWebFilterChain securityChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/ws/orders")
                    .authenticated()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            // HTTP CSRF still follows the application's policy.
            .build();
    }
}
~~~

The example uses session-based HTTP authentication. `ServerHttpSecurity` is not responsible for parsing/authorizing an `orders.lookup` JSON frame. Reactive HTTP CSRF does not replace protocol-level CSRF/Origin protection and object authorization.

If the architecture sends a bearer token only **after** the socket opens, HTTP `authenticated()` cannot receive that token at the handshake. You need a narrow handshake policy for token-first, with timeouts/connection quotas and zero business access prior to verification.

## 9. Origin Policy for Native WebSocket Differs from HTTP CORS

### 9.1. REST CORS Does Not Automatically Cover WebSocket

A cross-origin HTTP `fetch` may need CORS and OPTIONS preflight. Native browser WebSockets do not run Fetch CORS preflight the same way. Browsers may send `Origin` in the handshake; the server must validate Origin when defending against unfamiliar sites abusing session cookies.

- Default same-origin should not be assumed for every raw WebSocket endpoint without inspecting the handshake implementation.
- `CorsWebFilter` or `http.cors()` for HTTP APIs does not automatically inspect all WebSocket frames.
- CORS is not user authentication.
- Non-browser WebSocket clients can spoof Origin.
- Same-site cookie policies do not equate to same-origin Origin validation.

### 9.2. Reactive WebFilter Origin Guard for a Browser-Only Endpoint

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.WebFilter;

@Configuration
class NativeReactiveOriginPolicy {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter webSocketOriginGuard() {
        return (exchange, chain) -> {
            String path = exchange.getRequest()
                .getPath().pathWithinApplication().value();

            if (!"/ws/orders".equals(path)) {
                return chain.filter(exchange);
            }

            String origin = exchange.getRequest()
                .getHeaders().getOrigin();

            if (!"https://app.example.com".equals(origin)) {
                exchange.getResponse()
                    .setStatusCode(HttpStatus.FORBIDDEN);
                return exchange.getResponse().setComplete();
            }

            return chain.filter(exchange);
        };
    }
}
~~~

This illustrative policy **supports only browsers at the specified app origin**, so it rejects missing/wrong Origins on that exact path. If legitimate non-browser clients exist, define a separate authentication/Origin policy instead of trusting client-declared Origins. Verify paths behind reverse proxies and filter ordering; the WebFilter above checks every HTTP request to that path, not solely WebSocket Upgrades, so the URL must be dedicated to WebSocket if using this sample verbatim.

### 9.3. Same-Site and Same-Origin Differ

| Parent Page | Endpoint | Notes |
| --- | --- | --- |
| `https://app.example.com` | `wss://app.example.com/ws/orders` | Sensible public same-origin deployment |
| `https://app.example.com` | `wss://api.example.com/ws/orders` | Different host, needs matching Origin policy |
| `http://localhost:3000` | `ws://localhost:8080/ws/orders` | Different port |
| `https://app.example.com` | `ws://app.example.com/ws/orders` | Mixed content/downgrade; unsuitable for production |

`SameSite=Lax` cookies may work in same-site contexts across subdomains, yet never substitute them for browser Origin validation.

## 10. CSRF and Cross-Site WebSocket Hijacking with Plain WebSocket

### 10.1. Session-Cookie Threat Model

Alice logged into the backend with an HTTP session cookie. An untrusted website tries:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws/orders");

socket.onopen = () => {
  socket.send(JSON.stringify({
    type: "orders.lookup",
    orderId: 1001
  }));
};
~~~

If the browser sends the ambient cookie per policy, the backend allows the handshake from an unfamiliar Origin, and the raw handler trusts the session alone, the attacker can read/write under the victim's identity. This is the **Cross-Site WebSocket Hijacking (CSWSH)** risk.

### 10.2. No CsrfChannelInterceptor for Raw JSON

In Spring Servlet/STOMP, `@EnableWebSocketSecurity` can check a CSRF token on native STOMP `CONNECT`. Yet when the protocol is raw JSON:

- There is no built-in STOMP CONNECT.
- No native STOMP `X-CSRF-TOKEN` header is parsed automatically.
- `CsrfChannelInterceptor` does not inspect JSON `{"type":"auth"}` automatically.
- HTTP `CsrfFilter`/Reactive HTTP CSRF does not run per frame.
- Spring Security does not automatically generate a token-binding rule for custom messages.

**If dropping STOMP, re-evaluate CSWSH defenses for your custom protocol.**

### 10.3. Strategies to Consider

| Strategy | Context | Protection and Limitations |
| --- | --- | --- |
| HTTP authentication + exact Origin allowlist | Browser session/cookie | Mitigates cross-origin browser attacks; still needs business ACLs and XSS defense |
| Session-bound proof in first message | Cookie-based custom protocol | Verify expected token from server/session; never trust client-declared values |
| Verified bearer in first message | Token-only, no ambient cookies | Does not replace Origin guard, token expiry/revocation, or object ACLs |
| HTTP Authorization on handshake | Non-browser client supporting custom headers | Standard browser `new WebSocket` disallows arbitrary headers like Fetch |
| Short-lived one-time connection ticket | When browser token-only cannot send HTTP headers | Short TTL, audience/scope, replay prevention, and log redaction |

Avoid passing long-lived access tokens as WebSocket query strings whenever possible. URLs can be logged by proxies/tracing. `Sec-WebSocket-Protocol` is also not a general credential carrier; it exists for subprotocol negotiation.

### 10.4. CSRF Token Is Not a Bearer Token

A valid CSRF token does not authenticate Alice as an admin or allow reading Bob's orders. A valid bearer access token does not automatically enable CSRF token verification on a native handler. Both mechanisms need explicit goals and independent testing.

## 11. Token-First Authentication: State Machine Must Process No Commands Before Verification

### 11.1. Protocol Explicitly Defines First Message

If the backend allows anonymous HTTP handshakes on **a narrow path**, the frontend can send:

~~~json
{"type":"auth","accessToken":"<short-lived-token>"}
~~~

Only after server-side verification are business frames allowed:

~~~json
{"type":"orders.lookup","orderId":1001}
~~~

A secure state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_AUTH
    PENDING_AUTH --> AUTHENTICATED: auth token verified
    PENDING_AUTH --> CLOSED: invalid/missing auth or deadline
    PENDING_AUTH --> CLOSED: business action before verification
    AUTHENTICATED --> AUTHENTICATED: permitted action + object ACL
    AUTHENTICATED --> CLOSED: expired/revoked/forbidden/close
    CLOSED --> [*]
~~~

### 11.2. Pseudocode for First-Message Gate

~~~text
onOpen:
    state = PENDING_AUTH
    arm short authentication deadline
    do not subscribe private topics

onMessage(frame):
    reject malformed/oversized payload

    if state == PENDING_AUTH:
        if frame.type != "auth": close policy violation
        auth = verify(frame.accessToken)
        if invalid: close policy violation
        atomically set server principal and state = AUTHENTICATED
        send minimal auth.ok
        return

    if state == AUTHENTICATED:
        decision = authorize(principal, frame.action, objectId)
        if denied: reject without side effect
        else: execute and route only permitted data

onClose:
    cancel subscriptions/timers
    release resources
    clear session-bound state
~~~

**Important:** when a client sends `auth` followed immediately by a business message, verification may be asynchronous. The handler must never let the second message run before auth finishes. Serialize/gate state transitions, bound queues, or reject early messages; never allow a race between authenticated state and side effects.

### 11.3. A Token Verifier Is Not Just a Claims Parser

The verifier must validate signature, issuer, audience, token type, expiration/not-before, revocation/scopes, and current user/tenant state. Never treat client-declared `{"role":"ADMIN"}` or `{"userId":"bob"}` in JSON as permissions.

### 11.4. Pending-Auth Handshakes Must Be Resource-Limited

An unauthenticated client could open sockets and never send auth. Enforce an authentication deadline, max connections, per-IP/user rate limits, message size caps, and idle timeouts. Never open `permitAll()` for all HTTP APIs just because a token-first endpoint needs a pre-auth handshake.

## 12. Permissions on Actions, Subscriptions, Objects, and Outbound

### 12.1. Example Policy Table

| Raw Action | Action-Level Permission | Resource-Level Permission |
| --- | --- | --- |
| `orders.lookup` | ROLE_USER or READ scope | Order belongs to principal's tenant/ACL |
| `orders.cancel` | CANCEL scope | Ownership, order state, business rules |
| `orders.subscribe` | LISTEN scope | Permission to listen to order/tenant at subscribe time and afterward |
| `chat.publish` | Member role | Room membership, input moderation |
| `chat.subscribe` | Member role | Current room membership/tenant |
| `admin.broadcast` | ADMIN | Matching tenant and content constraints |
| Unknown action | **DENY** | Do not process |

A user who passed HTTP authentication does not automatically gain access to every action.

### 12.2. Object-Level Authorization Is Mandatory

Alice sends:

~~~json
{"type":"orders.lookup","orderId":2002,"userId":"bob"}
~~~

The server must use verified Principal Alice and check ownership/tenant of order 2002; never use client-declared `userId` or `tenantId` to bypass permissions. If the service returns Bob's order merely because Alice has ROLE_USER, that is a BOLA/IDOR flaw.

### 12.3. Subscriptions Grant Future Data Access

~~~json
{"type":"orders.subscribe","orderId":2002}
~~~

Check permissions on subscribe and implement revocation/revalidation when a user leaves a tenant, an order changes owner, or the user logs out. With a raw WebSocket, there is no STOMP broker managing `/user/queue` automatically; the app must own the connection registry and routing/ACLs.

### 12.4. Inbound and Outbound Are Two Distinct Layers

A handler may strictly check incoming commands while a publisher still emits private data onto a public topic. Send permissions, subscribe permissions, and server publish permissions all must be verified. Never treat a past `authorized subscribe` as permanent permission once data or roles change.


## 13. Reactor Context and Asynchrony: Where Can the Principal Get Lost?

### 13.1. Servlet Thread-Local Is Not Reactor Context

In Servlet, Spring Security typically stores `SecurityContextHolder` on the HTTP request thread; when hopping to another executor or callback, do not assume the thread-local security context remains intact. Spring WebSocket/STOMP has integrations maintaining principals in the messaging context, yet a custom native handler does not inherit all messaging interceptors by default.

In WebFlux, Spring Security works with **Reactor Context**; `ReactiveSecurityContextHolder` can provide the reactive security context when pipelines are wired properly. That is not equivalent to reading `SecurityContextHolder.getContext()` from an arbitrary event-loop thread.

### 13.2. Pass Principal Explicitly into Services

Example:

~~~java
interface ReactiveOrderPolicy {
    Mono<Boolean> canRead(
        Principal principal, long orderId
    );
}

interface ReactiveOrderService {
    Mono<String> authorizeAndReply(
        Principal principal, String rawText
    );
}
~~~

The handler extracts the principal from the HTTP handshake and passes it into services as a parameter. This reduces reliance on implicit context propagation across schedulers or callbacks. Services still must check tenant, role, and ownership at operation time; a principal may be a snapshot and does not mean the user still holds all permissions.

### 13.3. Avoid Nested subscribe()

Anti-example:

~~~java
// Anti-pattern: detaches execution from the WebSocket lifecycle.
session.receive().subscribe(message -> {
    service.handle(message.getPayloadAsText()).subscribe();
});
return Mono.empty();
~~~

Issues: unmanaged subscriptions, lost cancellation/error propagation, premature handler completion, missing backpressure, and context loss risks. Compose `receive()`, bounded-concurrency `concatMap()`/`flatMap()`, and `session.send(...)` into a single reactive pipeline returned so the framework owns its lifecycle.

### 13.4. Do Not Block the Event Loop

A WebFlux handler calling blocking JPA/HTTP:

~~~java
// Never put blocking I/O directly on the event-loop path:
Order order = blockingRepository.findById(orderId).orElseThrow();
~~~

can stall many connections simultaneously. Prefer reactive database/client APIs and nonblocking permission checks; if impossible, isolate blocking work onto a bounded scheduler and monitor load. Avoid calling `block()` inside `WebSocketHandler#handle`.

### 13.5. Security Context Does Not Auto-Update Permission Changes

Even when the principal propagates properly, Alice may leave a tenant or lose a role after the socket opens. You need current object ACLs, revocation signals, subscription cleanup, or forced reconnects. **Context propagation is not authorization revalidation.**

## 14. Backpressure, Bounded Queues, and Resource Protection

### 14.1. Reactive Streams Do Not Automatically Prevent Floods

Reactor supports composition and backpressure, yet that does not stop a malicious WebSocket client from exhausting resources. An attacker can:

- Open many unauthenticated WebSocket connections.
- Send thousands of JSON frames per second.
- Send oversized payloads or malformed JSON to burn parser CPU/memory.
- Create thousands of subscriptions or room joins.
- Read slowly to pile up outbound buffers.
- Trigger expensive N+1 ACL database queries.
- Reconnect continuously after rejections.

`concatMap` in the example partially serializes inbound handling, yet you still must bound queues, rates, and concurrent operations at the appropriate layers. Never use unbounded `onBackpressureBuffer()` as a “fix” for burst traffic.

### 14.2. Limits That Should Exist

| Surface | Risk | Protection to Consider |
| --- | --- | --- |
| Handshake | Connection flood | Rate limits, max concurrent connections/IP/user |
| Pending-auth | Unauthenticated sockets holding resources | Very short deadline, connection caps |
| Inbound frame | Payload/JSON abuse | Max frame/message size, schema validation |
| Application commands | DB/service flooding | Per-user/action rate limits, quotas |
| Permission checks | N+1 ACL queries | Bounded concurrency, properly invalidated caches |
| Subscriptions | Fan-out and memory bloat | Max subscriptions/connection, membership ACLs |
| Outbound queue | Slow consumer | Bounded buffers + deliberate drop/close policy |
| Ping/pong/idle | Zombie connections | Heartbeats, idle timeouts |
| Authentication retries | Reconnect storm | Backoff, jitter, halt when revoked |
| Multi-node | Excess broker traffic | Per-tenant quotas and observability |

### 14.3. Close Codes Are Not HTTP Statuses

After HTTP 101, errors are no longer new HTTP 403s per JSON frame. A server can use WebSocket close code `1008` for policy violation, `1009` for message too big, or send a protocol JSON error and close. Never put stack traces, tokens, detailed object permissions, or user secrets into close reasons.

### 14.4. Bounding Outbound Data

If a user consumes realtime notifications slowly, buffered messages must not grow unboundedly. Consider bounded buffering, conflation of skippable states, or closing overloaded connections. Drop policies must fit business semantics: critical commands need REST/transactions + reconciliation rather than hoping every WebSocket event arrives in order.

## 15. Authentication Expiry, Logout, and Revocation on Long-Lived Sockets

### 15.1. One Valid Handshake Does Not Grant Permanent Access

Example:

~~~text
09:00 Alice logs in and opens WebSocket.
09:20 Alice subscribes to tenant A's room.
10:00 Alice logs out in another tab.
10:05 Admin removes Alice from tenant A.
10:10 Another node emits a private tenant A notification.
~~~

If the server checked permissions only at 09:00 and 09:20, the old socket can keep receiving data despite changed permissions. This cannot be fixed solely by HTTP CSRF or `Origin`.

### 15.2. Ways to Handle It

- Close sockets when the HTTP session is invalidated, or when access tokens expire/are revoked (per supported model).
- Define max connection lifetime and periodic/triggered revalidation.
- Check membership at subscribe time and right before publishing sensitive data.
- Broadcast revocation events to the connection registry/broker when permissions change.
- Cancel subscriptions and tasks when the socket closes, user switches tenants, or logs out.
- Never send private data after a session has become anonymous.
- Test multi-tab/device cases; logging out in one place may require closing all related sessions.

### 15.3. JWT Expiration After First-Message Auth

A JWT verified when the socket opened does not make the framework automatically close the socket at `exp`. Custom protocols must define policies: close on expiry, require verified reauth, or cap socket TTL. For private data, deny whenever user state/tenant membership is no longer valid even if the principal snapshot remains.

### 15.4. Never Use Self-Declared Auth Refresh

~~~json
{"type":"auth.refresh","userId":"admin","role":"ADMIN"}
~~~

is not reauthentication. If allowing in-socket refresh, verify the new credentials, guarantee atomic transitions, and prevent messages from running with the wrong principal. A simpler, more auditable approach may be closing the old socket and reconnecting with valid credentials.

## 16. HTTP and Browser Defense Layers Still Matter

### 16.1. CORS Differs from WebSocket Origin

A cross-origin HTTP Fetch may need CORS/OPTIONS preflight. Native browser WebSockets do not use Fetch CORS preflight the same way. The WebSocket server needs its own Origin policy when relying on cookie sessions/browser clients. `Access-Control-Allow-Origin` does not replace message authentication or authorization.

### 16.2. HTTP CSRF Does Not Inspect Text Frames

`CsrfFilter`/Reactive HTTP CSRF applies to HTTP requests per policy. Post-upgrade, a native `orders.cancel` does not become an HTTP POST to receive HTTP CSRF validation. When using ambient browser credentials, assess CSWSH and consider session-bound proofs in the first message if the threat model demands it.

### 16.3. CSP connect-src

~~~http
Content-Security-Policy: connect-src 'self' wss://api.example.com
~~~

Frontend CSP restricts which endpoints scripts may connect to. This is a **browser-side control**, not a server-side ACL. XSS inside a trusted frontend can still exercise sockets/tokens with the user's permissions; XSS defenses, CSP, and server-side authorization are all needed.

### 16.4. TLS, HSTS, and Cookies

Use HTTPS/WSS and HSTS where applicable. Cookies should carry architecture-appropriate `Secure`, `HttpOnly`, `SameSite`, Domain/Path. Same-site does not mean same-origin; subdomains may be same-site yet hold different trust levels.

### 16.5. Framing Headers and SockJS Iframes

`X-Frame-Options`, CSP `frame-ancestors`, and `frame-src` govern HTML iframe embedding. For native WebSocket using no iframes, relaxing XFO/CSP usually does not fix a JSON protocol error. Only legacy SockJS iframe transports require dedicated framing evaluation.

### 16.6. HTTP Firewall Does Not Replace Message Parsers

Spring Security's HTTP firewall can block malformed HTTP URLs/headers before the handshake, yet does not validate JSON schemas, `orderId` permissions, or rate limits on raw WebSocket frames. Protocol parsing and business ACLs belong to the app.

## 17. How Do RSocket, GraphQL WS, Socket.IO, and SSE Differ from STOMP?

### 17.1. RSocket Over WebSocket

RSocket has semantics like `request-response`, `fire-and-forget`, `request-stream`, and `request-channel` alongside setup/metadata. It can use WebSocket as transport, yet **is not STOMP CONNECT/SEND/SUBSCRIBE**.

Security requirements:

- Authenticate RSocket setup/metadata per stack integration and version.
- Route/method authorization for every request/stream.
- Object/tenant permissions and scopes.
- Stream cancellation, backpressure, and rate/concurrency limits.
- Authentication expiry and revocation on long-lived connections.
- HTTP handshake Origin policy when communicating via browser WebSocket.

You cannot rename `simpDestMatchers` and apply it to RSocket routes; you need **RSocket Security** and matching service authorization.

### 17.2. GraphQL Subscriptions Over WebSocket

A GraphQL WebSocket implementation may use a subprotocol like `graphql-transport-ws` with `connection_init`, `subscribe`, `next`, and `complete` messages. Exact names/semantics depend on the library.

**`connection_init` is not STOMP CONNECT.** Payload authorization counts only when verified server-side. Once a client is authenticated, every operation/field/selection still needs ACLs: users must not fetch another tenant's data merely by holding a valid WebSocket session.

GraphQL subscriptions can remain open for a long time and emit continuously: enforce operation authorization, per-emission filtering, revocation, depth/complexity limits, and subscription quotas.

### 17.3. Socket.IO

Socket.IO has its own protocol for events, namespaces, rooms, and transports. Although it can run over WebSocket, a raw `new WebSocket` sending JSON does not automatically speak Socket.IO protocol.

When using a Socket.IO-compatible stack, room membership permissions, event types, namespace middleware, JWT/sessions, and server publish routing belong to that framework. Spring STOMP `@EnableWebSocketSecurity` does not protect Socket.IO events if they bypass the STOMP pipeline.

### 17.4. Server-Sent Events

SSE uses a **unidirectional server → client** HTTP response stream. If an application mainly needs server push notifications, SSE can be simpler than a full-duplex WebSocket.

- SSE GET authentication/authorization is HTTP.
- Cross-origin EventSource involves CORS/credential considerations.
- The server still must filter events by user/tenant and check permissions across long-lived streams.
- State-changing client commands use separate HTTP POST/PUT/DELETE requests; enforce HTTP CSRF with cookie auth.
- Event IDs/replay/reconnect and caching must be controlled.

SSE does not automatically replace STOMP SEND or native bidirectional messaging.

### 17.5. Quick Comparison

| Technology | Client Actions | Where Authorization Lives |
| --- | --- | --- |
| Spring Servlet STOMP | SEND/SUBSCRIBE destinations | Message AuthorizationManager + service ACLs |
| Servlet native WS | Custom text/binary commands | Handler and service |
| WebFlux native WS | Reactive custom commands | Reactive handler/service |
| RSocket | Routes/request streams | RSocket security integration + service |
| GraphQL WebSocket | Operations/subscriptions/fields | GraphQL connection + operation/data ACLs |
| Socket.IO | Events/rooms/namespaces | Protocol middleware and business ACLs |
| SSE | Receiving server events | HTTP endpoint + per-event data ACLs |

## 18. Choosing a Consistent Authentication Architecture

### 18.1. HTTP Session Inheritance

~~~text
HTTP login -> authenticated session cookie
GET /ws/orders + cookie -> HTTP Principal Alice
Origin guard -> trusted browser origin
Native handler -> uses Principal Alice
Every command -> action + resource authorization
Logout/revocation -> close/revalidate socket
~~~

This model uses session cookies; the HTTP handshake can require authenticated. Ambient cookie/CSWSH risks call for Origin policies and potentially custom-protocol proofs depending on threat model. Session principals do not guarantee current permissions hours later.

### 18.2. First-Message Bearer

~~~text
GET /ws/orders -> narrow, may be unauthenticated
state = PENDING_AUTH
first frame -> verify bearer -> authenticated principal
business frames -> action/object/tenant ACL
expiry/revocation -> close/revalidate
~~~

This model demands a state gate, timeouts, token signature/issuer/audience verification, and quotas. HTTP handshake `authenticated()` is incompatible if credentials arrive only after the socket opens.

### 18.3. HTTP Bearer in Non-Browser Clients

A Java/Node.js client can set an HTTP Authorization header on the WebSocket handshake if its client library supports it. The standard browser WebSocket constructor disallows setting arbitrary Authorization headers like Fetch; never assume both clients share the same capabilities.

### 18.4. Never Trust Self-Declared Identity Fields

~~~json
{"type":"auth","userId":"alice","role":"ADMIN","tenantId":"other"}
~~~

Never treat this as verified identity. The server must check credentials, build principals/authorities from trusted sources, and check tenant/object ACLs in business logic.

## 19. Reverse Proxies, Multi-Node, and Outbound Routing

### 19.1. WebSocket Through a Reverse Proxy

Ensure the proxy:

- Supports HTTP/1.1 Upgrade or the matching WebSocket mechanism.
- Routes public URLs accurately to the backend.
- Preserves or handles Origin, Cookies, and authentication headers properly.
- Never trusts client-declared `X-Forwarded-Host`/`X-Forwarded-Proto`; trust only trusted proxies.
- Never logs bearer/CSRF tokens or session IDs.
- Enforces appropriate connection idle timeouts, TLS/WSS, and size limits.
- Never turns a WS endpoint into a plain HTTP GET controller via bad route rewriting.

If HTTP 101 fails, check proxy/TLS/auth/Origin before inspecting application JSON policies.

### 19.2. Multiple Nodes Need a Connection Registry

Native WebSocket connections normally stick to one backend node. When Alice's event occurs on another node, the app needs to know which connections are listening:

- Redis/pub-sub/broker or distributed event bus when needed.
- Authenticated per-user/per-tenant connection registry.
- Synchronization of role/membership/revocation.
- Consistent session stores/token verifier keys across nodes.
- Controlled fan-out and bounded output queues.
- Subscription cleanup when nodes/sockets disconnect.
- Never use sticky routing as authorization.

STOMP broker/user destination infrastructure includes built-in abstractions; native handlers **do not automatically have a `SimpUserRegistry` equivalent**.

### 19.3. Logging and Metrics Without Tokens

Track handshake accepts/rejects, Origin mismatches, active connections, auth failures, close codes, message rates, permission denials, outbound queue sizes, subscription counts, and reconnect storms.

Never log raw `Cookie`, `Authorization`, CSRF tokens, private JSON payloads, or URLs containing query credentials; log non-sensitive identifiers and redact during debugging.

## 20. Test with the Right Tool; Never Substitute HTTP Tests for WebSocket Tests

### 20.1. Tool Scopes

| Tool | Useful For | Insufficient For |
| --- | --- | --- |
| `MockMvc` | Servlet HTTP auth, CSRF, CORS, routes | End-to-end WebSocket frames |
| `WebTestClient` | Reactive HTTP SecurityWebFilterChain | Full custom WS message authorization |
| `WebSocketClient` / `ReactorNettyWebSocketClient` | Real upgrades and text/binary frames | Browser CSP/SOP/cookie behaviors |
| Browser DevTools/automation | Origin/cookie/CSP, WS frames | Server-side ACLs without asserting data/state |
| Service/handler unit tests | Action policies, object/tenant checks, malformed input | Real handshakes/filters/proxies |
| Load/chaos integration | Buffering, revocation, multi-node, reconnect | Cryptographic credential checks unless tested |

### 20.2. Reactive WebSocketClient Test Skeleton

~~~java
import java.net.URI;

import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.socket.client.ReactorNettyWebSocketClient;

// Setup portion for an integration test against a real server:
ReactorNettyWebSocketClient client =
    new ReactorNettyWebSocketClient();

HttpHeaders headers = new HttpHeaders();
headers.setOrigin("https://app.example.com");
headers.add(HttpHeaders.COOKIE, "SESSION=" + aliceSessionCookie);

URI endpoint = URI.create(
    "ws://localhost:" + port + "/ws/orders"
);

// Mono<Void> testSession = client.execute(
//     endpoint,
//     headers,
//     session -> {
//         // Send valid and unauthorized frames; receive responses/close.
//         // Assert within a bounded timeout.
//         return ...;
//     }
// );
~~~

This is not yet a standalone runnable unit test; it requires a test server, session cookie/auth, handlers, StepVerifier/await assertions, and timeouts. Non-browser clients can spoof Origin or custom headers, so they do not replace browser tests.

### 20.3. Testing Handshake Separately from Messages

~~~text
HTTP handshake:
  - Alice session + valid Origin -> accept
  - Missing session when handshake requires login -> reject
  - Valid Alice session + evil Origin -> reject
  - HTTPS frontend, WSS URL matching CSP -> browser connects

Protocol:
  - Correct identity -> allowed action + owned object -> allowed
  - Correct identity -> other tenant's object -> deny
  - Missing/invalid custom bearer -> no business messages accepted
  - Message prior to first-message verification -> deny
  - Unknown message type -> deny
  - Session/token revoked -> no more protected outbound
~~~

To prove the Origin guard works, test **an unfamiliar origin with a valid session cookie**; a cookie-less HTTP 401 does not prove Origin validation.

## 21. Test Matrix for Messages, Subscriptions, and Lifecycle

| Case | Principal / State | Action | Expectation |
| --- | --- | --- | --- |
| A1 | Authenticated Alice | `orders.lookup` Alice's order 1001 | Allowed |
| A2 | Authenticated Alice | `orders.lookup` Bob's order 2002 | Deny, no leak |
| A3 | Authenticated Alice | `orders.cancel` Bob's order | Deny, no side effect |
| A4 | Alice ROLE_USER | `admin.broadcast` | Deny |
| A5 | PENDING_AUTH | `orders.lookup` before auth | Deny/close, do not execute |
| A6 | Alice | Unknown `type` or malformed JSON | Reject |
| A7 | Alice | JSON exceeding size budget | Reject/close appropriately |
| S1 | Alice in tenant A | Subscribe tenant A order | Allow if ACL permits |
| S2 | Alice not in tenant B | Subscribe tenant B order | Deny |
| S3 | Alice leaves tenant A post-subscribe | New outbound private event | Receives no unauthorized data |
| S4 | Alice self-declares `tenantId:"tenantB"` | Subscribe tenant B room | Does not alter server identity |
| O1 | Publisher emits private data onto public channel | Any inbound state | Must be caught and prevented by tests |
| L1 | JWT expires after first-message auth | Business request | Close/revalidate per policy |
| L2 | Logout from another tab | Old socket receives event | Must leak zero data |
| C1 | Valid Alice session, evil Origin | Open socket | Reject |
| C2 | Non-browser spoofs app Origin, wrong token | First-message auth | Reject |
| C3 | Proxy rewrites wrong route | HTTP handshake | Diagnose at HTTP/proxy, never widen ACLs |

**Critical assertion:** an error frame emitted after private data was sent or order state was mutated without permission **is not** a passing test. Verify both outputs and side effects.

## 22. Troubleshooting: Old STOMP Assumptions Breaking Native/Reactive

| Symptom | Possible Cause | Remediation Direction |
| --- | --- | --- |
| Kept `@EnableWebSocketSecurity` yet native JSON bypasses rules | Native handler skips STOMP inbound pipeline | Per-message auth in handler/service |
| HTTP 101 then Bob's order lookup succeeds | Only handshake checked | Object/tenant ACLs |
| No STOMP CONNECTED in DevTools | Protocol is raw WebSocket without STOMP | Inspect custom auth/state response |
| Browser WS fails to send HTTP Authorization object | Constructor disallows custom headers | Session handshake or verified first-message |
| `/ws` HTTP 401 before token-first message | HTTP chain enforces authenticated too early | Narrow handshake path + first-message gate |
| HTTP CORS right yet WS opens from unfamiliar Origin | REST CORS is not a WebSocket Origin guard | Exact Origin policy |
| `ReactiveSecurityContextHolder` null | Split pipeline/context | Compose Mono/Flux, explicit Principal |
| Event loop stalls | Blocking I/O in Reactive chain | Nonblocking service or bounded scheduler |
| Pending-auth sockets exhaust resources | Missing deadline/caps | Timeouts and connection limits |
| JWT expired yet socket keeps getting data | No expiry/revocation policy | Revalidate/close |
| Alice subscribes to tenant B data | Missing per-subscription ACL | Principal/tenant checks |
| Public topic broadcasts private data | Wrong outbound routing | Filter data before publishing |
| Multi-node fails to reach right user | Missing distributed registry | Broker/registry/revocation propagation |
| RSocket routes all open despite setup auth | Missing route authorization | RSocket-specific security |
| GraphQL connection_init passes, subscriptions leak data | Missing operation/data ACLs | Authorize each operation/field |
| Socket.IO client won't talk to raw WebSocket server | Different protocol | Use matching implementation |
| SSE stream leaks events | Auth only at GET, missing per-event ACL | Outbound checks |
| SockJS XHR POST 403 | HTTP CSRF/CORS fallback | Do not confuse with native WebSocket |
| CSP `connect-src` blocks WSS | Browser policy | Permit exact WSS endpoint |
| XFO DENY on legacy iframe | SockJS iframe framing policy | Do not relax for native WS |
| Proxy never returns 101 | Upgrade/TLS/auth/routing | Check HTTP handshake first |
| Logs expose tokens | Raw headers/messages logged | Redact credentials/payloads |

### 22.1. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Native/Reactive WS failed"] --> B{"Was HTTP handshake accepted?"}
    B -- "No" --> C["TLS, CSP, Origin, cookie, HTTP Security, proxy"]
    B -- "Yes" --> D{"Is principal or first-message auth valid?"}
    D -- "No" --> E["Verifier, deadline, state gate, session"]
    D -- "Yes" --> F{"Are action/resource ACLs satisfied?"}
    F -- "No" --> G["Handler/service authorization"]
    F -- "Yes yet wrong data" --> H["Outbound routing, tenant ACL, revocation"]
    F -- "Yes yet unstable connection" --> I["Backpressure, blocking, quotas, proxy, multi-node"]
~~~

Never fix JSON business permission errors by turning off HTTP CSRF or adding `permitAll()` app-wide. Never fix Origin errors by trusting `userId` in the payload.

## 23. Should You Choose STOMP, Native WebSocket, or Another Reactive Protocol?

### 23.1. When to Keep Spring Servlet STOMP

Prefer when needing broker destinations, multiple subscriptions, user destinations, and `@EnableWebSocketSecurity` integration for STOMP inbound. STOMP reduces custom protocol overhead, yet still requires object ACLs, outbound routing, CSRF/cookie strategy, and session revocation.

### 23.2. When to Choose Servlet Native

Fits when handling only a few commands or specialized binary payloads/protocols. The team must own the parser, action allowlist, authentication state (if token-first), object/tenant ACLs, subscriptions, concurrency-safe writes, quotas, error semantics, and revocation.

### 23.3. When to Choose WebFlux Native

Fits when the project already uses reactive I/O, needs natural Reactor data streams, and accepts managing nonblocking services/backpressure. **Reactive does not automatically provide application-message security**; build equivalent security.

### 23.4. When to Use RSocket/GraphQL/SSE

- RSocket when needing explicit stream/channel semantics with matching RSocket security integration.
- GraphQL subscriptions when APIs/domains use GraphQL, while still authorizing every operation/field/data item.
- SSE when needing primarily server→client pushes and wanting straightforward HTTP authorization.
- Socket.IO if genuinely needing its specific features/protocol with matching client/server stacks.

A decision diagram:

~~~mermaid
flowchart TD
    A["Need realtime updates"] --> B{"Server -> client only?"}
    B -- "Yes" --> C["Consider SSE"]
    B -- "No" --> D{"Need STOMP broker/destination semantics?"}
    D -- "Yes" --> E["Spring Servlet STOMP + Messaging Security"]
    D -- "No" --> F{"Existing Reactive application?"}
    F -- "Yes" --> G["WebFlux native or RSocket/GraphQL per protocol"]
    F -- "No" --> H["Servlet native WebSocket"]
    G --> I["Custom message auth + ACL + lifecycle"]
    H --> I
~~~

This is an initial guide; final choices depend on browser support, proxies, scale, team expertise, and threat model.

## 24. Security Migration Checklist from STOMP to Native/Reactive

- [ ] Identify exact active protocol and security pipeline.
- [ ] Never assume `@EnableWebSocketSecurity` protects plain `WebSocketHandler`.
- [ ] Never assume `CsrfChannelInterceptor` checks raw JSON without STOMP CONNECT.
- [ ] HTTP handshake enforces matching authentication and WebSocket Origin allowlist.
- [ ] HTTP CORS is never used in place of Origin validation.
- [ ] TLS/WSS, HSTS, and `Secure`/`HttpOnly`/`SameSite` cookies evaluated.
- [ ] Clear architecture: authenticated HTTP session or verified first-message token.
- [ ] If token-first, `PENDING_AUTH` state has timeouts, race-safe gating, and resource quotas.
- [ ] Never send long-lived credentials in URLs or trust self-declared roles/userIds.
- [ ] Parser enforces schema, action allowlist, size/rate limits, and denies unknown types.
- [ ] Every action verifies role/scope and object/tenant ownership.
- [ ] Subscriptions/room joins enforce ACLs and revoke when permissions change.
- [ ] Publishers verify data/tenant before sending outbound, never leaking publicly.
- [ ] Authentication expiry/logout/revocation handles open sockets.
- [ ] WebFlux never blocks event loops, avoids nested subscribes, and composes context cleanly.
- [ ] Bounded queues, connection quotas, subscription caps, heartbeats, and idle timeouts.
- [ ] Proxy Upgrade/Origin/cookies/TLS/forwarded headers respect trust boundaries.
- [ ] Multi-node has connection registry/broker routing and revocation propagation.
- [ ] Never log raw bearer tokens, CSRF tokens, session cookies, or private payloads.
- [ ] Browser CSP `connect-src` opens only trusted HTTP/WSS endpoints.
- [ ] HTTP CSRF preserved for unsafe REST requests when using cookies.
- [ ] If SockJS fallback exists, separate HTTP XHR CSRF/CORS and iframe XFO/CSP.
- [ ] HTTP security tests covered via MockMvc/WebTestClient.
- [ ] WebSocket client E2E tests cover both handshake and messages.
- [ ] Browser tests cover Origin/CSP/cookie behaviors.
- [ ] Negative tests prove zero business side effects/data leaks.
- [ ] For RSocket/GraphQL/SSE/Socket.IO, review actual protocol integration instead of STOMP assumptions.

## 25. Applied Questions and Answers

**Scenario 1 — Keeping Old Annotation.** A team switches from STOMP client to raw WebSocket JSON yet keeps `@EnableWebSocketSecurity`. Does `simpDestMatchers` automatically inspect JSON?

**Answer:** No. Raw handlers are outside the STOMP inbound pipeline. Implement per-message authorization in handlers/services or the new protocol's security integration.

**Scenario 2 — Missing CONNECTED.** A client uses only `new WebSocket` and never receives STOMP `CONNECTED`. Is this definitely a bug?

**Answer:** No. Native WebSocket has no STOMP CONNECT/CONNECTED. Inspect your custom protocol and state machine if any.

**Scenario 3 — HTTP 101.** Alice gets HTTP 101; can she read Bob's order?

**Answer:** No. The HTTP handshake only opens transport per HTTP/Origin rules. Object ACLs must check every request.

**Scenario 4 — HTTP CSRF.** WebFlux `ServerHttpSecurity` keeps CSRF enabled. Is a JSON `orders.cancel` frame automatically checked by HTTP CSRF?

**Answer:** No. It is not a new HTTP POST. You need an Origin/CSWSH strategy and per-message authorization.

**Scenario 5 — CORS.** REST CORS is tight yet WebSocket allows unfamiliar Origins. Is that enough against CSWSH?

**Answer:** Not yet. WebSocket Origin validation and server-side authentication/ACLs are required.

**Scenario 6 — Browser Authorization.** Frontend passes `headers:{Authorization:"Bearer ..."}` to `new WebSocket`. Is this like Fetch?

**Answer:** No. Browser WebSocket constructors disallow arbitrary HTTP headers; choose session handshakes or a protected token-first protocol.

**Scenario 7 — Auth Race.** Client sends auth token then `orders.lookup` immediately before verification finishes. May the server process lookup?

**Answer:** No. `PENDING_AUTH` must block business messages until the verified principal is set atomically.

**Scenario 8 — Payload Declares Role.** Client sends `{"role":"ADMIN"}`. May it be used as an authority?

**Answer:** No. The server takes roles from verified tokens or trusted records, never client fields.

**Scenario 9 — Expired JWT.** A socket authenticated 2 hours ago and its JWT has expired. Does the framework close the raw socket automatically?

**Answer:** Not by default. You need TTL/revalidation/revocation policies.

**Scenario 10 — Reactor Context.** Nested `subscribe()` loses context. How to fix?

**Answer:** Compose Mono/Flux, avoid unmanaged subscriptions; pass `Principal` explicitly and check Reactor Context as needed.

**Scenario 11 — Blocking DB.** A WebFlux handler calls blocking JPA directly. What is the harm?

**Answer:** It can stall event loops, spike latency, and exhaust resources. Use reactive I/O or bounded schedulers for blocking calls.

**Scenario 12 — Order Subscribe.** Alice is logged in yet wants to subscribe to Bob's order. Is it allowed?

**Answer:** No, without object/tenant permission. Check subscribe permissions and check again before broadcasting sensitive data.

**Scenario 13 — Outbound Public.** App blocks unauthorized inbound, yet a publisher emits private orders to a public topic. Is it safe?

**Answer:** Not yet. Outbound routing/ACLs are a separate layer; stop data leaks before publishing.

**Scenario 14 — RSocket.** App uses RSocket over WebSocket and copies STOMP's `CsrfChannelInterceptor`. Is it automatically protected?

**Answer:** No. RSocket has its own setup/metadata/route security; integrate and test for RSocket specifically.

**Scenario 15 — GraphQL.** GraphQL `connection_init` succeeds; can the client subscribe to all tenants?

**Answer:** No. Every operation/field/data source still requires authorization.

**Scenario 16 — Socket.IO.** A Socket.IO client cannot talk to a raw WebSocket handler. Is this definitely an auth error?

**Answer:** No. Wire protocol formats differ; first use matching client/server implementations.

**Scenario 17 — SSE.** App wants only status pushes. Can SSE act as a bidirectional replacement for SEND?

**Answer:** No. SSE is server→client; business commands still go through HTTP APIs or another channel.

**Scenario 18 — Logout.** Alice logs out in tab A, while tab B's socket still gets data. Why?

**Answer:** Missing session/connection revocation or revalidation; handshake-only auth is insufficient.

**Scenario 19 — Proxy.** No HTTP 101 occurs. Should JSON message ACLs be modified first?

**Answer:** No. Check HTTP auth, Origin, Upgrade, proxy, and TLS first.

**Scenario 20 — 401 Test.** Unauthenticated clients are blocked, yet evil Origin with a valid cookie wasn't tested. Have you proven the Origin guard works?

**Answer:** Not yet. Separate authentication from Origin by testing with a valid session.

**Scenario 21 — ERROR Yet Side Effect.** Server returns an error after Bob's order was already canceled. Does the test pass?

**Answer:** No. Prove zero data leaks and zero unauthorized side effects.

**Scenario 22 — WebTestClient.** All HTTP tests pass. Does that prove native WS messages are secure?

**Answer:** Not yet. You need real WebSocket E2E, browser tests, and service ACL tests.

---

**Remember:** **Plain WebSocket and WebFlux native WebSocket do not automatically inherit Spring Security Messaging mechanisms built specifically for STOMP.** `@EnableWebSocketSecurity`, `CsrfChannelInterceptor`, and `simpDestMatchers` apply only in the corresponding STOMP pipeline, not automatically to raw text/binary frames. Separate **HTTP handshake authentication/Origin** from **protocol-level authentication**, **per-message action/object authorization**, **outbound isolation**, and **session/revocation lifecycle**. Reactive code also requires nonblocking I/O, proper Reactor context, backpressure/quotas, and cancellation. When moving to RSocket, GraphQL WebSocket, Socket.IO, or SSE, select protections matching the actual protocol. A system is secure only when negative tests prove valid users **cannot send commands or receive data beyond their privileges**, even after the socket opens successfully.
