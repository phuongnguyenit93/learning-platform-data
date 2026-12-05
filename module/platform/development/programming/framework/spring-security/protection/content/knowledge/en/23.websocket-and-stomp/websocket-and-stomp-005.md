# @EnableWebSocketSecurity and the Message Inspection Layer

## 1. Goal: Protecting Every Message After WebSocket Opens

A trading system uses Spring Security for HTTP and Spring WebSocket/STOMP for real-time data updates. Alice logs in with a session cookie and opens `wss://api.example.com/ws` from `https://app.example.com`. Spring Security allows the HTTP handshake and the server returns `101 Switching Protocols`.

Can Alice then send `SEND` to `/topic/admin` or `SUBSCRIBE` to one of Bob's topics? **No**, if the system is designed properly. Yet HTTP `SecurityFilterChain` **does not automatically check permissions on individual STOMP frames** after the handshake. That is the job of the **message** security layer and resource-level business checks.

For **Spring WebSocket Message Broker / STOMP on the Servlet stack**, `@EnableWebSocketSecurity` is the key configuration point integrating Spring Security with the **client inbound messaging channel**. It works with an `AuthorizationManager<Message<?>>` to evaluate the type, destination, and principal of messages sent by clients.

This lesson belongs to the **WebSocket and STOMP** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, where learners apply CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection across Servlet and Reactive. The main focus is the **message inspection layer**, while examples also highlight the HTTP handshake boundaries, CSRF on STOMP CONNECT, and WebFlux native WebSocket security.

### Learning Outcomes

After this lesson, you can:

1. Explain how `@EnableWebSocketSecurity` sets up message security differently from `HttpSecurity`.
2. Use `MessageMatcherDelegatingAuthorizationManager.Builder` to build a **deny by default** policy.
3. Distinguish `CONNECT`, `MESSAGE/SEND`, `SUBSCRIBE`, `UNSUBSCRIBE`, `DISCONNECT`, and destinationless message types.
4. Choose the right `simpDestMatchers`, `simpSubscribeDestMatchers`, `simpTypeMatchers`, and `nullDestMatcher`; understand matcher ordering impact.
5. Prevent clients from publishing directly to broker destinations and subscribing to private topics without authorization.
6. Combine HTTP-handshake-inherited principals, CSRF tokens on CONNECT, and custom CONNECT authentication when specifically needed.
7. Check permissions by **object ID/tenant** in services instead of relying only on roles/destinations.
8. Understand the **inbound** protection boundary, outbound risks, and permission changes in long-lived connections.
9. Design integration tests, negative cases, and diagnose SockJS, proxy, and WebFlux issues.

Domains, endpoints, and entities in this lesson are illustrative examples, not a complete application. Examples target Spring Security's `@EnableWebSocketSecurity` API and should be verified against the version used in your actual project.

## 2. Threat Model: Who Sends, Who Listens, and Who Receives Data?

Suppose an application has two users Alice/Bob, an admin portal, and these destinations:

| Destination | Intended Role | What Can Clients Do? |
| --- | --- | --- |
| `/app/orders.lookup` | Receives lookup commands via `@MessageMapping` | Valid users can `SEND`, yet service must check order ownership |
| `/app/chat.send` | Receives chat send commands | Only users authorized for the chat room can `SEND` |
| `/topic/public` | Broadcasts general updates decided by **server** | Clients may `SUBSCRIBE` per policy; cannot `SEND` directly to broker |
| `/topic/admin` | Admin notifications | Only authorized admins may `SUBSCRIBE` |
| `/topic/orders/2002` | Specific order updates | Only users authorized for order 2002 may listen |
| `/user/queue/order-results` | Private results per principal/session | Authenticated user may `SUBSCRIBE` to valid user destination |
| `/queue/**` | Broker queue destinations | Never open wildcard to all clients if private messages exist |

Three attack categories to watch for:

- **Unauthorized command sending:** an attacker connects and `SEND`s to a sensitive application destination or directly to broker `/topic/**`, trying to spoof announcements.
- **Subscription eavesdropping:** a client `SUBSCRIBE`s to `/topic/admin`, `/topic/orders/{id}`, or another destination they do not own.
- **Identity/data abuse:** a client sends `userId:"bob"`, `role:"ADMIN"`, or someone else's `orderId` in the payload hoping the server trusts self-declared data.

`@EnableWebSocketSecurity` configuration helps protect **messages entering the application from clients**, yet the application still must perform business checks and ensure it never broadcasts data to the wrong user.

### 2.1. Multi-Layer Control Boundaries

~~~mermaid
flowchart TD
    A["Browser/STOMP client"] --> B["HTTP handshake /ws"]
    B --> C["HTTP Authentication + Origin validation"]
    C --> D["WebSocket session and Principal"]
    D --> E["STOMP CONNECT"]
    E --> F["CSRF CONNECT + message authentication/authorization"]
    F --> G{"Frame from client"}
    G --> H["SEND /app/**"]
    G --> I["SUBSCRIBE broker/user destination"]
    H --> J["AuthorizationManager: MESSAGE + destination + role"]
    I --> K["AuthorizationManager: SUBSCRIBE + destination + role"]
    J --> L["@MessageMapping"]
    L --> M["Service: object/tenant ACL, payload validation"]
    M --> N["Server uses SimpMessagingTemplate"]
    K --> O["Register only allowed destinations"]
    N --> P["Broker → right subscription/session"]
    O --> P
~~~

The diagram depicts logical responsibilities, not every internal thread, interceptor, or external broker path. A frame can be rejected before reaching a handler. The **server → broker → client** path must be protected by routing/data design and subscribe permissions, rather than assuming it always passes through the same inbound policy.

## 3. HTTP Security and WebSocket Message Security Differ

### 3.1. The HTTP Handshake Runs Once

A browser may send:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
Cookie: SESSION=<session-if-allowed>
~~~

Spring Security HTTP checks the session/token on this request. The Spring WebSocket endpoint also must verify Origin. If allowed, the server may return:

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Accept: <server-generated-value>
~~~

From then on, the WebSocket connection persists and can carry many STOMP frames. **HTTP `authorizeHttpRequests` does not re-run as an HTTP request for each STOMP frame**.

### 3.2. STOMP CONNECT Is the Second Step

After the handshake, the client sends a STOMP frame:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<valid-token>

^@
~~~

If CONNECT is accepted, the client can receive `CONNECTED`. Then the client can send:

~~~text
SUBSCRIBE
id:sub-1
destination:/user/queue/order-results

^@
~~~

or:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":1001}
^@
~~~

In the examples, `^@` represents the NUL byte terminating a STOMP frame. Headers inside a STOMP frame **are not** HTTP headers of the GET Upgrade.

### 3.3. Comparing the Layers

| Layer | Typical Spring Configuration | Inputs Checked | What Is Not Guaranteed |
| --- | --- | --- | --- |
| HTTP handshake | `SecurityFilterChain` / `HttpSecurity` | URL, session/credentials, HTTP principal | Permission to send/subscribe to every STOMP destination |
| Origin on WebSocket endpoint | `setAllowedOrigins`, `setAllowedOriginPatterns` | Browser frontend Origin | Client identity/roles |
| CSRF on STOMP CONNECT | Spring Security Messaging integration | CONNECT token bound to valid context | Access permission to all orders/topics |
| Inbound message authorization | `@EnableWebSocketSecurity` + `AuthorizationManager<Message<?>>` | STOMP message type/destination/principal | Object ownership if policy checks path/role only |
| Business authorization | Service, method security, or custom ACL | Principal, action, object/tenant | Right routing if sent to wrong broker destination |
| Outbound/broker | Broker config and broadcast code | Destination, subscription, recipient | Automatic security just because inbound chain blocked |

HTTP Fetch CORS and CSP `connect-src` are additional complementary layers; they do not replace message authorization.

## 4. Spring Components Needed to Enforce Message Authorization

In Spring WebSocket Messaging, the core concepts are:

- `@EnableWebSocketMessageBroker`: activates Spring's STOMP message broker infrastructure.
- `WebSocketMessageBrokerConfigurer`: registers STOMP endpoints, application destination prefixes, and broker destinations.
- `@EnableWebSocketSecurity`: integrates Spring Security for inbound messaging.
- `AuthorizationManager<Message<?>>`: decides whether to grant or deny access for a message.
- `MessageMatcherDelegatingAuthorizationManager.Builder`: builds a chain of matchers and corresponding decisions.
- `SimpMessageType`: represents message types mapped from STOMP in Spring, such as `CONNECT`, `MESSAGE`, `SUBSCRIBE`.
- `MessageHeaderAccessor` / `StompHeaderAccessor`: accesses headers, command, destination, and principal of a message.
- `SecurityContextChannelInterceptor` and the corresponding channel authorization component: assist in handling security context/permissions on the inbound channel.

In the standard model, the application configures an `AuthorizationManager<Message<?>>` bean. The security infrastructure set up by the annotation uses that bean; developers **do not need to add a second authorization interceptor manually** for the same purpose, as doing so can duplicate checks or cause ordering bugs.

### 4.1. Inbound Messages Are Not Outbound Messages

When a client sends `SEND` or `SUBSCRIBE`, the message enters the **client inbound channel** and can be inspected. When the server uses `SimpMessagingTemplate` to broadcast a notification to the broker, that is not simply a client inbound message like `SEND` from a browser.

If the server itself broadcasts sensitive data onto `/topic/public`, Spring Security's inbound policy does not automatically prevent mis-broadcast data. Design securely:

1. Do not allow clients to SEND directly to broker destinations.
2. Authorize SUBSCRIBE on protected destinations.
3. Authorize object/tenant before the server broadcasts data.
4. Send only to truly authorized users/sessions/topics.
5. When permissions change, revoke or revalidate subscriptions/connections as required.

## 5. Configuring the STOMP Endpoint and HTTP Security Before the Message Layer

Example Spring MVC/Servlet application using session login and frontend `https://app.example.com`.

### 5.1. Endpoint Registration and Routing

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class WebSocketEndpointConfiguration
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

**Explanation:**

- `/ws` is the HTTP handshake endpoint.
- `setAllowedOrigins` permits only browser origin `https://app.example.com`; do not use `wss://api.example.com` as Origin.
- `/app` is where clients send commands for the application to handle via `@MessageMapping`.
- `/topic` and `/queue` are broker destinations, **not meaning all users may subscribe**.
- `/user` is the user destination prefix; it does not automatically protect object ownership.

### 5.2. HTTP SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HttpHandshakeSecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurityChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login").permitAll()
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/csrf").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

The example uses session/form login. A real application needs a user store and proper login configuration. If you want bearer tokens **only inside STOMP CONNECT**, the HTTP handshake has no principal yet; `authenticated()` on `/ws` will block the connection before CONNECT. These are two different architectures and must be chosen explicitly.

Never disable HTTP CSRF or open all HTTP paths just to make STOMP work. If using SockJS fallback, POST transport URLs need a specific, separately evaluated HTTP CSRF policy.

## 6. @EnableWebSocketSecurity and AuthorizationManager<Message<?>>

The core of this lesson is defining **inbound message access rules**.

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
            // Messages without a destination (CONNECT, DISCONNECT, ...)
            // still require an authenticated principal in this example.
            .nullDestMatcher().authenticated()

            // Clients cannot SUBSCRIBE to app destinations.
            .simpSubscribeDestMatchers("/app/**").denyAll()

            // Only specific broker/user destinations can be SUBSCRIBEd.
            .simpSubscribeDestMatchers(
                "/topic/public",
                "/user/queue/order-results"
            ).authenticated()

            // SEND to @MessageMapping requires role USER.
            .simpDestMatchers("/app/orders.lookup").hasRole("USER")

            // Remaining MESSAGE/SUBSCRIBE frames are denied.
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()

            // All other message types are also denied.
            .anyMessage().denyAll()
            .build();
    }
}
~~~

### 6.1. Why Configure Deny by Default?

Without the final **`anyMessage().denyAll()`** rule, an omitted policy might allow new message types/destinations to go unevaluated as intended. Deny-by-default creates an explicit workflow: to open a new destination, you must **add a specific rule and corresponding positive/negative test cases**.

For example, Alice sends:

~~~text
SEND
destination:/topic/public
content-type:text/plain

I am an administrator
^@
~~~

The rule `simpDestMatchers("/app/orders.lookup")` does not match. Then `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()` catches the `MESSAGE` frame and denies it. Thus clients cannot broadcast announcements onto the broker themselves.

### 6.2. Roles Are Not Object-Level Permissions

`hasRole("USER")` typically checks authorities using the role prefix convention such as `ROLE_USER`. It tells you the principal has the matching role; it **does not** tell you which order ID the user owns.

Therefore, Alice's `SEND /app/orders.lookup` can pass the message rule, yet the service must still reject payload `{"orderId":2002}` when order 2002 belongs to Bob.

### 6.3. What Should Be Done for Public Subscriptions?

If the business lets unauthenticated guests view a public informational topic, configuring `.simpSubscribeDestMatchers("/topic/public").permitAll()` can be valid **only when** the HTTP/CONNECT authentication policy and CSRF CONNECT are also designed for those guests. Do not think `permitAll()` on SUBSCRIBE automatically lets anonymous CONNECT bypass earlier rules.

The lesson's main example chooses `authenticated()` for `/topic/public` to stay consistent with an HTTP handshake requiring login.

## 7. Understanding Matchers Precisely: Type, Destination, and Order

`MessageMatcherDelegatingAuthorizationManager.Builder` supports several matcher groups. How you choose them determines the effective policy.

| Matcher | Meaning | Example |
| --- | --- | --- |
| `nullDestMatcher()` | Messages without a destination | `CONNECT`, `DISCONNECT`, and certain control frames |
| `simpTypeMatchers(SimpMessageType.MESSAGE)` | Inbound messages of type MESSAGE (usually from STOMP SEND) | Block all unlisted SENDs |
| `simpTypeMatchers(SimpMessageType.SUBSCRIBE)` | Inbound subscriptions | Block all unlisted SUBSCRIBEs |
| `simpSubscribeDestMatchers(patterns)` | Matches only SUBSCRIBE to designated destinations | Allow `SUBSCRIBE /topic/public` |
| `simpDestMatchers(patterns)` | Matches destination without substituting for specific type checks | Allow SEND to `/app/orders.lookup` with role |
| `anyMessage()` | Fallback for messages not matching previous rules | `denyAll()` |

### 7.1. Matchers Have Priority by Declaration Order

The right mental model is that **the first matching rule** in the configuration is the decision applied. Thus critical specific/deny matchers must be placed before general matchers.

Beware of the anti-pattern:

~~~java
// DO NOT use broadly for sensitive data:
messages
    .simpDestMatchers("/topic/**").authenticated()
    .simpTypeMatchers(
        SimpMessageType.MESSAGE,
        SimpMessageType.SUBSCRIBE
    ).denyAll();
~~~

If a client sends a MESSAGE directly to broker `/topic/admin`, an overly broad destination-only matcher can catch the message **before** the type-denying rule below it. As a result, an authenticated client can bypass the intended policy.

A safer form is **allowing only SUBSCRIBE** to approved destinations and denying MESSAGE outside `/app/**`:

~~~java
messages
    .simpSubscribeDestMatchers("/topic/public")
        .authenticated()
    .simpDestMatchers("/app/orders.lookup")
        .hasRole("USER")
    .simpTypeMatchers(
        SimpMessageType.MESSAGE,
        SimpMessageType.SUBSCRIBE
    ).denyAll()
    .anyMessage().denyAll();
~~~

If `/topic/admin` contains sensitive data, add `simpSubscribeDestMatchers("/topic/admin").hasRole("ADMIN")` **before** the fallback deny, along with tests ensuring regular users cannot SUBSCRIBE.

### 7.2. Not Every STOMP Frame Has a Destination

STOMP `CONNECT`, `DISCONNECT`, `UNSUBSCRIBE`, or heartbeats may carry no destination. If you only define `simpDestMatchers("/app/**")` without an appropriate fallback, destinationless frames are not explicitly governed.

The `nullDestMatcher().authenticated()` rule expresses the principal requirement for destinationless messages in the example. Do not interpret it as the entirety of token authentication logic: `CONNECT` also has CSRF and potentially custom authentication.

### 7.3. STOMP Commands and SimpMessageType Differ from HTTP Methods

| STOMP Frame | Common SimpMessageType | Notes |
| --- | --- | --- |
| `CONNECT` | `CONNECT` | Establishes logical STOMP session after HTTP handshake |
| `SEND` | `MESSAGE` | Sends payload from client |
| `SUBSCRIBE` | `SUBSCRIBE` | Registers to receive broker messages |
| `UNSUBSCRIBE` | `UNSUBSCRIBE` | Cancels subscription |
| `DISCONNECT` | `DISCONNECT` | Closes messaging session |
| Heartbeat | `HEARTBEAT` | Maintains/monitors connection depending on transport |

Do not write HTTP `requestMatchers(HttpMethod.POST, "/topic/**")` believing it controls STOMP `SEND`. A WebSocket connection carries frames rather than issuing a new HTTP POST for each command.

### 7.4. Destination Patterns and Path Variables

A destination like `/topic/orders/2002` may match `/topic/orders/*` in matcher configuration yet **does not** mean the user is authorized for order 2002. Destinations can be chosen by the client. To authorize by object ID, verify:

- Server-side principal.
- Properly extracted and normalized ID.
- Role/scope and tenant.
- Current ownership/ACL of the resource.
- No destination variants that slip past the rule.
- Permissions still valid at the time data is broadcast.

## 8. Do Not Let Clients Send Directly to the Broker

### 8.1. Notification Spoofing Vulnerability

Suppose a client is allowed:

~~~text
SEND
destination:/topic/orders/2002

{"status":"DELIVERED"}
^@
~~~

If the broker broadcasts the payload to subscribers without passing through `@MessageMapping`/service, the client can spoof order status. That is why a secure design normally requires:

~~~text
Client SEND /app/orders.update
           |
           v
Message Authorization
           |
           v
@MessageMapping + service checks permissions/validation
           |
           v
Server publishes /topic/orders/{id}
           |
           v
Broker sends to authorized subscribers
~~~

Do not open `MESSAGE` to `/topic/**` or `/queue/**` for clients simply because `/topic` sounds “public.”

### 8.2. External Broker Relays Do Not Replace Spring Security

When using a broker relay (e.g., an external message broker), you must also consider:

- Connection privileges between the application and the broker.
- Credentials and TLS to the broker.
- Destination/queue/topic ACLs on the broker if supported.
- Multi-tenant routing and isolation.
- Preventing STOMP clients from arbitrarily creating destinations broadcast widely by the broker.
- Quotas, fan-out, and backpressure.

Message authorization in Spring is a necessary layer, yet does not automatically secure every external broker configuration.

## 9. Combining @MessageMapping and Service-Layer Authorization

Example order lookup command sent by Alice:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":1001}
^@
~~~

Spring `@MessageMapping` receives the authenticated principal:

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderView(long orderId, String status) {}

interface OrderQueryService {
    // Implementation must check principal/tenant/ownership.
    OrderView findVisibleOrder(String username, long orderId);
}

@Controller
class OrderMessageController {

    private final OrderQueryService orders;
    private final SimpMessagingTemplate messaging;

    OrderMessageController(
        OrderQueryService orders,
        SimpMessagingTemplate messaging
    ) {
        this.orders = orders;
        this.messaging = messaging;
    }

    @MessageMapping("/orders.lookup")
    void lookup(@Payload OrderLookup request, Principal principal) {
        // Identity comes from security context, not from payload.
        String username = principal.getName();

        OrderView view = orders.findVisibleOrder(
            username, request.orderId()
        );

        messaging.convertAndSendToUser(
            username,
            "/queue/order-results",
            view
        );
    }
}
~~~

### 9.1. What Must Happen Inside OrderQueryService?

Business pseudocode:

~~~java
Order order = repository.findById(orderId)
    .orElseThrow(NotFoundException::new);

if (!order.ownerUsername().equals(authenticatedUsername)) {
    throw new AccessDeniedException("Forbidden");
}

return new OrderView(order.id(), order.status());
~~~

Actual repository/exception classes depend on the project. The key point is verifying permission **against the real order ID and authenticated principal**.

**Mistake:** letting every role USER run `/app/orders.lookup` and returning any order ID. This is Broken Object Level Authorization (BOLA)/IDOR; CORS, Origin, CSRF, and `hasRole("USER")` do not prevent it automatically.

### 9.2. User Destinations Help, Yet Do Not Automatically Authorize Content

Client subscribes:

~~~text
SUBSCRIBE
id:my-orders
destination:/user/queue/order-results

^@
~~~

Server calls:

~~~java
messaging.convertAndSendToUser(
    principal.getName(),
    "/queue/order-results",
    view
);
~~~

Spring resolves `/user` destinations by user/session. However:

- The server can still accidentally broadcast to the wrong username.
- A user may have **multiple connections**; sending to a user can affect multiple sessions depending on routing.
- Clusters or broker relays may require dedicated user destination routing configuration.
- If `view` contains unauthorized data, routing “to Alice accurately” does not eliminate the authorization flaw.
- For order-specific topics, SUBSCRIBE needs order/tenant ACL checks, not just role USER.

## 10. Authorizing SUBSCRIBE for Private Data

### 10.1. Why Is authenticated() Insufficient?

Suppose the application broadcasts status to `/topic/orders/2002`. The following policy is risky:

~~~java
// Anti-example: anyone logged in can listen to any order.
messages.simpSubscribeDestMatchers("/topic/orders/*")
    .authenticated();
~~~

Alice can attempt subscribing to Bob's order 2002. Alice's browser origin is valid and STOMP CONNECT has a valid CSRF token, yet she has no permission for that order.

### 10.2. Safer Designs

Depending on business needs:

1. **User-specific destination:** server sends results to `/user/queue/order-results`; clients receive data only for the authenticated principal, while the service still verifies the order.
2. **Custom message AuthorizationManager:** reads `SimpMessageHeaderAccessor`, destination, and `Authentication` to check membership/ACL for the order or room being SUBSCRIBEd to.
3. **Broker ACL/tenant isolation:** if using an external broker capable of authorization, configure permissions properly on both the broker **and** the application.
4. **Separate public/private labels:** `/topic/public` may be opened per policy, yet never lump `/topic/admin` or `/topic/orders/**` under the same wildcard.
5. **Subscription revocation:** when membership changes, cancel subscriptions/close connections or check permissions at broadcast time.

With complex ACLs, a general destination rule should act as the first layer; object/tenant decisions must be enforced where complete data and control exist.

### 10.3. What Not to Do

- Never rely on `Origin: https://admin.example.com` to grant admin SUBSCRIBE.
- Never trust `userId`/`tenantId` in client-sent native headers.
- Never treat a previously allowed `SUBSCRIBE` as permanent permission.
- Never rely only on role checks to protect topics holding per-user data.
- Never confuse `/user/queue/**` with a wildcard grant to all users.

## 11. CSRF on STOMP CONNECT Is a Separate Check

### 11.1. Why Is CSRF CONNECT Needed?

If users log in with session cookies, browsers can automatically send cookies in the HTTP WebSocket handshake (subject to cookie policy). An untrusted website can try opening a connection to the victim's API. This is the Cross-Site WebSocket Hijacking risk.

Native WebSocket **does not use Fetch CORS preflight OPTIONS**. Spring Security WebSocket Messaging with `@EnableWebSocketSecurity` requires a **valid CSRF token on inbound STOMP CONNECT** under the corresponding protection mechanism, strengthening defense against untrusted sites abusing sessions.

Points to remember:

- HTTP 101 **does not** mean CSRF CONNECT has passed.
- WebSocket handshake `Origin` checks and CSRF CONNECT protect different facets.
- The CSRF token must be sent in a **native STOMP CONNECT header**, not solely in another HTTP request.
- Arbitrarily disabling CSRF system-wide so CONNECT succeeds can expose business HTTP POST/PUT endpoints.

### 11.2. HTTP Endpoint for Frontend to Fetch CSRF Token

An application can implement:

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

**This is not a default endpoint in every Spring Boot application.** You must implement and protect it. If the frontend is cross-origin, HTTP `/api/csrf` needs its own CORS allowlist for trusted frontends; the WebSocket endpoint's `setAllowedOrigins` does not grant CORS to this API.

The token must be compatible with the application's `CsrfTokenRepository`, `CsrfTokenRequestHandler`, deferred/masked tokens, and session lifecycle. Never let shared CDN caches store token responses or write them to logs.

### 11.3. JavaScript Sending Native STOMP Header

`@stomp/stompjs` example:

~~~javascript
import { Client } from "@stomp/stompjs";

async function connectRealtime() {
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

`connectHeaders` live inside the **STOMP CONNECT frame**, not as an HTTP headers object used by the browser on the WebSocket handshake. The browser WebSocket API does not support arbitrary `Authorization`/`X-CSRF-TOKEN` HTTP handshake headers like Fetch.

When reconnecting after logout/login or token rotation, the client must fetch a new token per design rather than reusing stale tokens indefinitely.

### 11.4. CONNECT Protection Integration Is Not a .simpDestMatchers Rule

`STOMP CONNECT` normally has no destination. Thus `simpDestMatchers("/app/**")` does not replace verifying the CSRF token on CONNECT. `nullDestMatcher().authenticated()` can check the principal for destinationless messages, while the CSRF token must be handled by the corresponding CONNECT security mechanism.

If CONNECT fails, distinguish errors from **CSRF token**, **principal/authentication**, **authorization rules**, and **transport/session**. Do not adjust destination allowlists before knowing which step rejected it.

## 12. Authenticating at STOMP CONNECT and ChannelInterceptor Ordering

### 12.1. Default: Principal Inherited from HTTP Handshake

With session login:

~~~text
HTTP login -> session cookie
    -> GET /ws, Spring Security HTTP authenticates Alice
    -> WebSocket session holds Principal Alice
    -> STOMP CONNECT/SEND/SUBSCRIBE use Principal Alice
    -> AuthorizationManager checks type/destination/authorities
~~~

STOMP headers `login`/`passcode` or `username` in payloads **do not automatically replace** the authenticated principal.

### 12.2. When an SPA Only Has a Bearer Token in JavaScript

The browser WebSocket constructor does not allow setting an arbitrary HTTP `Authorization` header. Some architectures choose to pass a bearer token in a **STOMP CONNECT native header** and verify it in a `ChannelInterceptor`.

This is a **different authentication model** from HTTP inheritance:

- If HTTP `/ws` requires authenticated while tokens are only sent in CONNECT, the handshake will be blocked beforehand.
- If the HTTP handshake is permitted while waiting for CONNECT, all SEND/SUBSCRIBE must be blocked until the token is verified and the principal is attached.
- `@EnableWebSocketSecurity` by default requires CSRF at CONNECT; a bearer-token-only design must address this requirement appropriately for its Spring Security version and threat model. **Do not** assume a native `Authorization` header automatically disables CONNECT CSRF.
- Decide policies for reconnect, expiry/revocation, and limiting anonymous handshakes.

### 12.3. Illustrative ChannelInterceptor Pattern

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.core.Authentication;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;

interface VerifiedConnectTokenService {
    // Implementation must validate signature/issuer/audience/
    // expiry/revocation and authorities.
    Authentication authenticate(String bearerHeader);
}

class ConnectBearerAuthenticationInterceptor
        implements ChannelInterceptor {

    private final VerifiedConnectTokenService tokens;

    ConnectBearerAuthenticationInterceptor(
        VerifiedConnectTokenService tokens
    ) {
        this.tokens = tokens;
    }

    @Override
    public Message<?> preSend(Message<?> message, MessageChannel channel) {
        StompHeaderAccessor accessor =
            MessageHeaderAccessor.getAccessor(
                message, StompHeaderAccessor.class
            );

        if (accessor != null
                && StompCommand.CONNECT.equals(accessor.getCommand())) {
            String bearer = accessor.getFirstNativeHeader("Authorization");

            // Service must throw when token is missing or invalid.
            Authentication authenticated = tokens.authenticate(bearer);
            accessor.setUser(authenticated);
        }
        return message;
    }
}
~~~

This code is **only a skeleton** showing where to verify and attach the principal: it lacks a real token verifier, error mapping, CSRF strategy, expiry handling, or interceptor registration. Do not trust raw `login`, `role`, `userId`; only call `setUser(...)` after **real token verification**.

### 12.4. Interceptor Ordering Is Part of Security

If the CONNECT authentication interceptor runs **after** Spring Security message authorization, permissions may be evaluated before the principal is attached. Worse, if a component trusts that authorization already ran, inconsistent execution flows can happen.

Register the CONNECT authentication interceptor on the **client inbound channel** earlier than Security interceptors. In Servlet Messaging configurations, a common pattern uses a high-precedence `WebSocketMessageBrokerConfigurer` adding the interceptor in `configureClientInboundChannel(...)`, though **exact ordering depends on version and existing configurers**. End-to-end tests must confirm that CONNECT with an invalid token is rejected, valid CONNECT carries the expected principal, and no MESSAGE runs before authentication.

Avoid creating multiple `ChannelInterceptor`s mutating the principal from different sources without explicit verification and precedence rules.

## 13. SecurityContext, Principal, and Asynchronous Tasks

Spring Security Messaging can populate authentication into the security context when inbound messages are processed. However:

- `SecurityContextHolder` uses a thread-bound context in many Servlet scenarios; do not assume other asynchronous threads automatically inherit the same authentication.
- `@MessageMapping` can accept `Principal` directly; that is explicit and easy to test.
- Services can enable method security with `@EnableMethodSecurity` when appropriate, yet must verify invocation through Spring proxies, context propagation, and business ACLs.
- `@Async`, executors, or scheduled jobs require proper principal/context propagation mechanisms, never reading a username from a singleton field.
- If principal/authorities change while the socket remains open, do not implicitly assume the security context updates.

Prefer passing the verified principal/identity **explicitly** into permission-checking services. Never store a "currentUser" shared across multiple WebSocket sessions.

## 14. Session Lifetime, Logout, and Broadcast-Time Authorization

A WebSocket can live longer than an HTTP request. Alice can open a socket while holding role USER, and later:

- Log out on the frontend.
- Have her HTTP session invalidated.
- Have her JWT expire.
- Have role ADMIN revoked.
- Leave a room or lose tenant membership.
- Have the server switch nodes during deployment/load balancing.

**Never** treat the principal bound at handshake as permanent authorization.

A strategy suitable for sensitive data:

1. **On logout:** close related WebSocket sessions if infrastructure supports it, or mark permissions revoked to block subsequent messages/outputs.
2. **When roles/ACLs change:** revalidate on SEND/SUBSCRIBE and before the server broadcasts data.
3. **When JWT expires:** require reconnect or reauthentication per design; never continue indefinitely on the initial principal.
4. **When membership changes:** cancel room/tenant subscriptions, or enforce permissions at publish time.
5. **In multi-node setups:** keep session/user registries and broker routing synchronized; do not rely on wrongly scoped local state.
6. **On close/timeout:** release subscriptions, counters, rate-limiter state, and network resources.

Spring Session can support WebSocket session scenarios in corresponding setups; do not assume every Spring Security application automatically closes all connections immediately upon HTTP logout.

## 15. SockJS Fallback and HTTP CSRF: Do Not Fix the Wrong Layer

If the endpoint enables SockJS:

~~~java
@Override
public void registerStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/ws")
        .setAllowedOrigins("https://app.example.com")
        .withSockJS();
}
~~~

SockJS can use native WebSocket or HTTP fallbacks like XHR streaming/polling.

| Path | Mechanisms Involved |
| --- | --- |
| Native WebSocket handshake | Origin validation, HTTP authentication, TLS/proxy |
| SockJS `/ws/info` | HTTP routing/auth, Origin/CORS depending on transport |
| SockJS XHR `POST /ws/.../xhr_send` | HTTP CORS, cookies, HTTP CSRF per policy |
| STOMP CONNECT inside SockJS | CSRF CONNECT, authentication, and messaging security |
| STOMP SEND/SUBSCRIBE inside SockJS | Message authorization and object/tenant ACL |

### 15.1. Two Different Kinds of CSRF

If SockJS uses an HTTP POST transport, the Spring Security HTTP CSRF filter may block that transport request because it does not carry an HTTP CSRF token the way business APIs do. STOMP CONNECT, by contrast, carries the token **inside the STOMP frame**.

Never disable CSRF for the entire HTTP application. If the framework and transport truly require an exception, limit it **precisely** to controlled transport URLs, preserving CSRF for REST POST/PUT and protecting STOMP CONNECT.

### 15.2. Allowed Origins and Security Headers Also Affect SockJS

Some iframe-based legacy SockJS transports can be restricted by `X-Frame-Options` or CSP `frame-ancestors`. XHR fallbacks are also subject to CORS. Browsers can be blocked by CSP `connect-src` before HTTP/WebSocket requests ever reach the server.

When troubleshooting errors, inspect the specific transport, headers, and Origin policy. Never relax `X-Frame-Options`, CSP, or CORS **system-wide** merely to serve a fallback that has not been proven necessary.

## 16. Reactive/WebFlux: Message Security Does Not Reuse Servlet Annotations Verbatim

Native Spring WebFlux uses `WebSocketHandler`, `WebSocketSession`, and Reactor. It **is not automatically a Spring STOMP Message Broker** with `@EnableWebSocketMessageBroker` and `@EnableWebSocketSecurity` like the Servlet examples.

With native WebFlux:

- `ServerHttpSecurity` protects the **HTTP handshake route**.
- Origin must be checked at the handshake via an appropriate adapter/handler/WebFilter.
- `WebSocketSession.getHandshakeInfo().getPrincipal()` provides the principal in the Reactive model.
- Handlers/services must **parse, validate, and authorize each message** (text/binary) by principal and content.
- If the app genuinely implements STOMP on Reactive via a separate solution, apply that stack's own security APIs; do not assume copying Servlet annotations suffices.

### 16.1. HTTP Handshake with ServerHttpSecurity

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHandshakeSecurityConfiguration {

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

The configuration above does not automatically verify Origin or JSON messages after the handshake.

### 16.2. WebSocketHandler Pattern Authorizing Each Message

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeCommandService {
    // Must parse, validate, and check object/tenant/action ACL.
    Mono<Void> validateAuthorizeAndHandle(
        Principal principal,
        String payload
    );
}

class AuthorizedReactiveWebSocketHandler {

    static WebSocketHandler create(RealtimeCommandService commands) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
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

This is an **illustrative skeleton** lacking `HandlerMapping`/`WebSocketHandlerAdapter` registration, outbound frame sending, backpressure, payload sizes, or error handling. Key point: a principal authenticated at handshake **does not replace per-message permission checks**.

Never use Servlet's `SecurityContextHolder` as the sole source for a Reactive pipeline; propagate principal/context properly.

## 17. Test Matrix for @EnableWebSocketSecurity

### 17.1. Tests by Message Type and Destination

| Case | Input | Principal | Expectation |
| --- | --- | --- | --- |
| H1 | HTTP handshake `/ws` from app origin | Authenticated Alice | WebSocket opens if HTTP/Origin valid |
| H2 | HTTP handshake without session | Anonymous | Rejected by HTTP auth |
| H3 | Handshake from evil origin with valid session | Alice | Rejected by Origin policy |
| C1 | STOMP CONNECT with valid CSRF token | Alice | CONNECTED if policy satisfied |
| C2 | STOMP CONNECT missing/invalid CSRF token | Alice | Not CONNECTED when CSRF CONNECT required |
| C3 | CONNECT with self-declared bearer token rejected by verifier | Anonymous/invalid | No principal attached, no messages allowed |
| M1 | SEND `/app/orders.lookup` | Alice with role USER | Passes message rule, service checks order next |
| M2 | SEND `/topic/public` | Alice | Rejected |
| M3 | SEND `/app/orders.lookup` | Bob without role USER | Rejected |
| M4 | SEND `/app/admin.execute` | Alice role USER | Rejected |
| S1 | SUBSCRIBE `/topic/public` | Authenticated Alice | Allowed per example policy |
| S2 | SUBSCRIBE `/user/queue/order-results` | Alice | Allowed per example policy |
| S3 | SUBSCRIBE `/app/orders.lookup` | Alice | Rejected |
| S4 | SUBSCRIBE `/topic/admin` | Alice | Rejected |
| S5 | SUBSCRIBE Bob's order topic | Alice | Rejected by ACL/object authorization |
| B1 | SEND lookup Bob's order with role USER | Alice | Service rejects, **no data leak** |
| L1 | Alice's role revoked after CONNECT | Alice on old socket | Revocation/revalidation policy takes effect |
| R1 | WebFlux native sends unauthorized JSON command | Authenticated | Handler/service rejects |

Do not rely solely on HTTP status `101`; it does not prove cases C/M/S passed.

### 17.2. Testing Rejection Behavior and Business Impact

When attempting to read Bob's order from Alice's socket, tests must verify:

1. Handler/service receives principal **Alice**, ignoring `userId:bob`.
2. Request is rejected before private data is broadcast.
3. No message leaks Bob's order details to Alice's user destination.
4. No side effects alter Bob's data.
5. Logs/audit record the rejection without leaking session/CSRF tokens.
6. Other users are unaffected by the rejection.

A STOMP `ERROR` appearing after data was already mistakenly broadcast **is not** a secure outcome.

## 18. Integration Testing: MockMvc Does Not Replace WebSocketStompClient

### 18.1. Layering Testing Tools

| Tool | Good at Testing | Does Not Replace |
| --- | --- | --- |
| `MockMvc` | HTTP login, CORS/CSRF endpoint, SecurityFilterChain matchers | Full WebSocket upgrade and STOMP frames |
| `WebSocketStompClient` + test server | Real handshake, CONNECT, SEND, SUBSCRIBE, STOMP ERROR | 100% browser SOP/cookie/CSP |
| Browser DevTools | Origin, Cookie, HTTP 101, Frames/Messages, CSP/TLS | Server-side permission tests via UI observation alone |
| Non-browser WebSocket client | Custom Origin header, auth/bearer, protocol edge cases | Browser SOP behavior |
| Service/unit tests | Object/tenant ACLs, validation, read/write side effects | Proper Message/Handshake pipeline wiring |
| `WebTestClient` / Reactive WebSocket client | Reactive HTTP and native WebSocket integration per harness | Servlet STOMP broker absent in native WebFlux |

### 18.2. End-to-End Servlet Integration Scenario

A test server with principal Alice should run in sequence:

~~~text
Given:
  - Spring Boot test server running on a test port.
  - User Alice authenticated via HTTP with a session cookie.
  - CSRF token from the same session.
  - Server uses @EnableWebSocketMessageBroker and @EnableWebSocketSecurity.
  - Endpoint /ws accepts only https://app.example.com.
  - Alice owns order 1001; Bob owns order 2002.

Positive:
  1) Connect WebSocket with app Origin + Alice's Cookie.
  2) Send STOMP CONNECT with valid native CSRF header.
  3) Await STOMP CONNECTED.
  4) SUBSCRIBE /user/queue/order-results.
  5) SEND /app/orders.lookup with {"orderId":1001}.
  6) Assert Alice's OrderView arrives at her user destination.

Negative:
  A) Direct SEND /topic/public -> rejected.
  B) SUBSCRIBE /app/orders.lookup -> rejected.
  C) SUBSCRIBE /topic/admin -> rejected.
  D) SEND /app/orders.lookup with orderId=2002 -> rejected by service.
  E) CONNECT missing/wrong CSRF -> not CONNECTED.
  F) Valid Alice Cookie yet evil Origin -> handshake rejected.
  G) No Cookie yet app Origin -> rejected by HTTP authentication.
  H) Role/permission revoked -> stops broadcasting unauthorized data.
~~~

Asynchronous STOMP operations require timeouts, frame handlers, listening for ERROR/connection close, and state isolation in tests. This is a **test design**, not a suite already executed in a project.

### 18.3. Illustrative Test Client Initialization

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

// Setup portion inside an integration test, not a standalone test:
WebSocketStompClient client = new WebSocketStompClient(
    new StandardWebSocketClient()
);

WebSocketHttpHeaders handshakeHeaders = new WebSocketHttpHeaders();
handshakeHeaders.setOrigin("https://app.example.com");
handshakeHeaders.add(
    HttpHeaders.COOKIE, "SESSION=" + validTestSessionCookie
);

StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add("X-CSRF-TOKEN", validCsrfToken);

// Needs handler, test server URI, and completion/timeout assertions:
// client.connectAsync(uri, handshakeHeaders, connectHeaders, handler);
~~~

`validTestSessionCookie` and `validCsrfToken` are placeholders supplied by test setup from the **same session**. To make the code run, populate them, start the test server, handle SessionHandler, register subscriptions, and assert outcomes. Client API names may differ across Spring Framework versions; verify against your actual project.

### 18.4. Testing Matcher Order Can Catch Policy Bypasses

Deliberately attempt a client `SEND /topic/admin` while the principal has role USER, and concurrently test `SUBSCRIBE /topic/public`. If an overly broad destination-only rule sits ahead of `simpTypeMatchers(MESSAGE).denyAll()`, the test will reveal the ability for clients to publish unexpectedly.

This is the single most important regression test after adding any new destination pattern.

## 19. Debugging by Stage: Handshake, CONNECT, MESSAGE, SUBSCRIBE

| Symptom | Layer to Inspect | Investigation Direction |
| --- | --- | --- |
| WebSocket gets no HTTP 101 | HTTP handshake, Origin, session, proxy/TLS/CSP | Check HTTP status, Cookie, `Origin`, CSP `connect-src` |
| HTTP 101 yet CONNECT fails | CSRF CONNECT or principal | Check native STOMP headers and token source |
| CONNECT works yet SEND `/app/**` rejected | Message type/destination/role rule | Check `simpDestMatchers`, authorities, and matcher order |
| SUBSCRIBE `/topic/admin` allowed for USER | Overly broad subscribe rule | Check `simpSubscribeDestMatchers`, avoid blanket `/topic/**` |
| Client SENDs directly to broker and message broadcasts | Faulty destination-only matcher | Deny MESSAGE to broker destinations |
| Alice reads Bob's order | Missing object/tenant authorization | Check service, verify data is not broadcast |
| Message fails when principal is anonymous | Unauthenticated HTTP handshake or CONNECT verifier didn't setUser | Check session and interceptor order |
| Principal disappears in async task | Context not propagated | Propagate Principal/SecurityContext properly |
| Evil origin can open socket | Endpoint allowedOrigins too wide | Tighten WebSocket handshake Origin |
| Browser reports ACAO on SockJS fallback | XHR transport HTTP CORS | Check SockJS path, OPTIONS, gateway/CorsFilter |
| SockJS XHR POST returns 403 | Transport HTTP CSRF or CORS | Check narrow matcher, preserve REST CSRF |
| Anonymous client not CONNECTED | HTTP auth, CSRF CONNECT, or message nullDest rule | Pinpoint exact rejecting layer |
| Server itself broadcasts private data to `/topic/public` | Outbound routing/data isolation | Fix publisher/business logic; inbound rules aren't enough |
| Role changes yet old socket keeps old privileges | Stale session principal/lifecycle | Close/revalidate connection, check permissions at publish time |
| Re-logged in yet old socket stays anonymous | Principal does not auto-upgrade post-login | Reconnect or dedicated reauth protocol |
| Multiple nodes deliver user destinations inconsistently | User registry/broker route/affinity | Check cluster setup |
| All frames denied after adding a rule | Matcher order or early catch-all | Put specific allows before `anyMessage().denyAll()` |
| Resource leak when spamming SUBSCRIBE | Missing quotas/rate limits | Cap sessions, destinations, payloads, timeouts |
| Spring REST CORS valid yet WS origin still blocked | Two independent origin policies | Check `setAllowedOrigins` on endpoint |
| WebFlux native does not apply annotations | Misused Servlet messaging integration | Write per-message auth on Reactive handler |

### 19.1. Quick Debugging Workflow

~~~mermaid
flowchart TD
    A["Client reports realtime error"] --> B{"Did HTTP handshake succeed?"}
    B -- "No" --> C["HTTP auth, Cookie, Origin, TLS, CSP, Gateway"]
    B -- "Yes" --> D{"Got STOMP CONNECTED?"}
    D -- "No" --> E["CSRF CONNECT, Principal, inbound interceptor order"]
    D -- "Yes" --> F{"Did SEND or SUBSCRIBE fail?"}
    F -- "SEND" --> G["MESSAGE matcher, destination, role + service ACL"]
    F -- "SUBSCRIBE" --> H["SUBSCRIBE matcher, topic ACL + user destination"]
    F -- "No, yet wrong data" --> I["Publisher, outbound routing, ownership, lifecycle"]
~~~

Never fix an error at one layer by turning off all of Spring Security, opening Origin `*`, or dropping application CSRF.

## 20. Production Deployment Checklist

- [ ] HTTP `/ws` traverses the right SecurityFilterChain and has proper authentication.
- [ ] WebSocket endpoint Origin accepts trusted frontends only; not confused with REST CORS.
- [ ] `@EnableWebSocketMessageBroker` and `@EnableWebSocketSecurity` are present in the Servlet/STOMP stack properly.
- [ ] `AuthorizationManager<Message<?>>` bean is registered in the right context without duplicate interceptors.
- [ ] `MessageMatcherDelegatingAuthorizationManager.Builder` defines rules by type and destination.
- [ ] Specific rules precede `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()` and `anyMessage().denyAll()`.
- [ ] Clients only SEND to approved `/app/**` endpoints, **never** directly to broker destinations.
- [ ] SUBSCRIBE to `/topic/admin`/private destinations has appropriate role/object ACLs.
- [ ] `nullDestMatcher` and control frames have explicit policies.
- [ ] STOMP CONNECT enforces CSRF matching Spring Security Messaging and the credential model.
- [ ] If using token-auth at CONNECT, interceptor verifies real tokens and runs before authorization; never implicitly skips CONNECT CSRF.
- [ ] Principal comes from server-side authentication; never trusts `userId`/`login`/`role` in payloads/headers.
- [ ] Handlers/services check object/tenant ACLs by principal for all private data.
- [ ] User destinations/`convertAndSendToUser` are verified for right username/session and cluster routing.
- [ ] Broker relay, if any, has its own TLS/credentials/ACLs and resource limits.
- [ ] Logout/session expiry/role revocation have connection and subscription closing/revalidation mechanisms.
- [ ] SockJS HTTP fallbacks are tested for CORS, cookies, route-specific HTTP CSRF, and CSP/frame headers.
- [ ] With native WebFlux, handlers inspect every message without assuming Servlet annotations apply.
- [ ] Limits set on payloads, rates, subscription counts, connection lifetimes, and heartbeats.
- [ ] Integration tests verify what must **not** happen: no data leaks and no unauthorized side effects.
- [ ] Logs/audits never store raw bearer tokens, session cookies, CSRF tokens, or unnecessary sensitive payloads.

## 21. Applied Questions and Solutions

**Scenario 1 — Is HTTP 101 Enough?** The frontend receives HTTP 101 when opening a WebSocket. Does that mean `SEND /app/admin.execute` is allowed?

**Explanation:** No. HTTP 101 only confirms transport; message authorization must check type/destination and role, and the business service checks actual permissions.

**Scenario 2 — Only Enabling @EnableWebSocketMessageBroker.** The app has `@MessageMapping` and a broker, yet no inbound policy. Should all topics be assumed protected?

**Explanation:** No. You must configure Spring Security Messaging with `@EnableWebSocketSecurity` and an appropriate `AuthorizationManager<Message<?>>`, plus business permission checks.

**Scenario 3 — Broad Destination Matcher.** Rule `simpDestMatchers("/topic/**").authenticated()` sits before the MESSAGE-denying rule. What is the risk?

**Explanation:** A MESSAGE/SEND to a broker destination can match the first rule and be allowed. Use `simpSubscribeDestMatchers` for subscriptions and deny client MESSAGE frames to broker destinations.

**Scenario 4 — User Has Role USER.** Alice `SEND`s `/app/orders.lookup` with Bob's order ID. The message rule lets it through because Alice has USER. Is there a bug?

**Explanation:** Yes, if the service returns Bob's data. Message authorization checks the entry point, while object/tenant authorization must check the real order ID against the principal.

**Scenario 5 — Subscribing to Admin Topic.** Alice is allowed to `SUBSCRIBE /topic/public`, yet tries to SUBSCRIBE to `/topic/admin`. With deny-by-default configuration, what happens?

**Explanation:** The public rule does not match, so the fallback `simpTypeMatchers(SUBSCRIBE).denyAll()` blocks it.

**Scenario 6 — STOMP CONNECT Missing CSRF.** The HTTP handshake authenticates Alice and returns 101, yet CONNECT without a token is rejected. Is role USER insufficient?

**Explanation:** CSRF on CONNECT is an independent layer. A valid token must be sent in a native STOMP header from the same session context.

**Scenario 7 — Sending X-CSRF-TOKEN in HTTP WebSocket Handshake.** Can browser JS set this HTTP header directly with `new WebSocket`?

**Explanation:** Not via the standard WebSocket API; the STOMP client uses `connectHeaders` to send a **native STOMP CONNECT header**.

**Scenario 8 — Header login:admin.** A client adds `login:admin` to CONNECT and gets granted the admin role. Is this safe?

**Explanation:** No. Client-declared native headers are not authentication. Roles must derive from a verified session/token.

**Scenario 9 — Bearer Only at CONNECT.** HTTP SecurityFilterChain requires authenticated on `/ws`, yet there is no cookie and the bearer token is sent only in CONNECT. Why does the handshake fail?

**Explanation:** The token never reaches the HTTP layer. Choose a coherent architecture with a CONNECT authentication interceptor blocking messages until authenticated, while handling CSRF per policy.

**Scenario 10 — Role Changed.** An admin revokes Alice's role, yet an already-open connection keeps delivering data. Does `@EnableWebSocketSecurity` close the socket automatically?

**Explanation:** Do not assume it does. You need session/role revocation mechanisms and permission checks when broadcasting sensitive data.

**Scenario 11 — SockJS POST 403.** Native WebSocket works yet SockJS XHR POST is blocked by HTTP CSRF. Should all CSRF be dropped?

**Explanation:** No. Inspect HTTP transport paths and create a narrow exception if truly necessary, keeping other HTTP APIs and CSRF CONNECT protected.

**Scenario 12 — Native WebFlux.** An app uses only WebFlux `WebSocketHandler` and adds `@EnableWebSocketSecurity` from a Servlet example. Does it automatically authorize JSON messages?

**Explanation:** No. Native WebFlux does not automatically have that STOMP broker pipeline; you must protect the handshake and every message inside the Reactive handler/service.

**Scenario 13 — @MessageMapping After Async.** A handler offloads processing to an executor and loses `SecurityContextHolder`. Should it read the username from the payload?

**Explanation:** No. Propagate the principal/security context safely across the executor or pass the explicit principal down to the service. Never trust a client-provided username.

**Scenario 14 — User Destination.** Does `convertAndSendToUser("alice", "/queue/order-results", ...)` prevent Bob's data from being sent to Alice?

**Explanation:** It routes by user; the service still must verify object ownership and content before broadcasting.

**Scenario 15 — Insufficient Test.** A test sees a STOMP `ERROR` for an unauthorized command. Is that enough to prove no data leaked?

**Explanation:** Not yet. You must verify that no sensitive message was broadcast to any subscription and no business side effects occurred, including asynchronous cases.

---

**Remember:** **`@EnableWebSocketSecurity` protects client inbound messaging**, while `AuthorizationManager<Message<?>>` decides which STOMP messages are allowed based on **type, destination, and principal**. Write matchers in the right order, favor **deny by default**, never let clients SEND directly to the broker, and restrict SUBSCRIBE on private topics. HTTP handshake/Origin, CSRF on STOMP CONNECT, object-level ACLs, outbound data, and session lifecycle are **complementary boundaries that must not be skipped**. For **WebFlux native WebSocket**, build a dedicated per-message authorization pipeline; never copy Servlet STOMP configuration verbatim assuming you are protected.
