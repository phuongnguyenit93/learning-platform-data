# Distinguishing CONNECT Checks from SEND and SUBSCRIBE Authorization

## 1. The Problem: CONNECTED Does Not Mean Permission to Send and Listen to Every Message

Suppose Alice logs in at `https://app.example.com` and opens a realtime channel to `wss://api.example.com/ws`. The browser sends the session cookie in the HTTP handshake; the server authenticates Alice and accepts the WebSocket. Then a STOMP client sends a valid `CONNECT` and receives `CONNECTED`.

Is Alice permitted to perform the following actions?

- `SEND /app/orders.lookup` to view order 1001 belonging to Alice.
- `SEND /topic/admin` to spoof a system announcement.
- `SUBSCRIBE /topic/orders/2002` to track Bob's order.
- `SUBSCRIBE /user/queue/order-results` to receive results meant exclusively for Alice.

The answer **differs for each action**. STOMP `CONNECT` only opens a communication session at the messaging layer under authentication and CSRF policies; it does not grant unlimited permissions across every destination. Permission to **send commands** and permission to **subscribe to data** must be checked by message authorization, while permission on individual objects such as `orderId` or `tenantId` must be checked at the business layer.

This lesson belongs to the **WebSocket and STOMP** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, aimed at implementing HTTP and browser defense layers in Spring Security — from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection, for both Servlet and Reactive. The primary focus is distinguishing **STOMP CONNECT**, **STOMP SEND**, and **STOMP SUBSCRIBE** in **Spring WebSocket Message Broker on Servlet**; the final section contrasts **WebFlux native WebSocket**, where those STOMP commands do not exist by default.

### Learning Objectives

After this lesson, learners can:

1. Distinguish the HTTP WebSocket handshake from STOMP `CONNECT`, `SEND`, and `SUBSCRIBE`.
2. Explain how principal, token, and CSRF checks at CONNECT differ from message authorization at SEND/SUBSCRIBE.
3. Understand how Spring maps STOMP `SEND` to `SimpMessageType.MESSAGE` and `SUBSCRIBE` to `SimpMessageType.SUBSCRIBE`.
4. Configure `@EnableWebSocketSecurity` with `AuthorizationManager<Message<?>>` and matchers in a **safe order**.
5. Prevent clients from sending directly to broker destinations `/topic/**` or `/queue/**`.
6. Restrict SUBSCRIBE on public, admin, user-specific, and object-specific destinations by sensitivity.
7. Use server-side principals and object/tenant ACLs to prevent BOLA/IDOR.
8. Avoid confusing inbound message protection with outbound data protection and connection lifecycle.
9. Test scenarios where CONNECT is valid yet SEND/SUBSCRIBE are unauthorized, including verifying **no data leaks**.
10. Recognize the differences in SockJS HTTP fallbacks and WebFlux native WebSocket.

The `example.com` domains, orders, and role names are illustrative examples only. Sample code targets Spring Security Messaging using `@EnableWebSocketSecurity`; exact APIs and config order must be verified against your project's version.

## 2. Four Distinct Milestones of a Realtime Session

A STOMP-over-WebSocket application has these milestones:

| Milestone | Protocol | Question to Answer | Verification Mechanism |
| --- | --- | --- | --- |
| **HTTP handshake** | `GET /ws` and WebSocket Upgrade | Is the client allowed to open transport and who is the HTTP principal? | `SecurityFilterChain`, HTTP authentication, Origin validation |
| **STOMP CONNECT** | Inbound `CONNECT` frame | May the client establish this STOMP session? Are CSRF/credentials right? | `CsrfChannelInterceptor`, CONNECT authentication, and message security |
| **STOMP SEND** | Inbound `SEND` frame, mapped by Spring to message type `MESSAGE` | May the client send a command to this destination? Are payload/object authorized? | Message `AuthorizationManager`, `@MessageMapping`, business ACLs |
| **STOMP SUBSCRIBE** | Inbound `SUBSCRIBE` frame | May the client create a subscription to receive data at this destination? | Subscription matchers, topic/object ACLs, broker/user routing |

**Do not invert the relationship:** if CONNECT is rejected, no valid application message sending/subscribing flow may proceed. Yet CONNECT succeeding **does not guarantee** all subsequent SEND/SUBSCRIBE calls are valid.

### 2.1. Illustrating the Journey from Browser to Service

~~~mermaid
sequenceDiagram
    participant UI as Browser/STOMP client
    participant HTTP as Spring Security HTTP
    participant STOMP as STOMP inbound channel
    participant POLICY as Message AuthorizationManager
    participant APP as Service / Broker
    UI->>HTTP: GET /ws + Upgrade + Origin + Cookie
    HTTP->>HTTP: HTTP auth + Origin policy
    HTTP-->>UI: 101 Switching Protocols
    UI->>STOMP: STOMP CONNECT + native CSRF header
    STOMP->>STOMP: Check CONNECT principal/CSRF
    STOMP-->>UI: CONNECTED if valid
    UI->>STOMP: SEND /app/orders.lookup
    STOMP->>POLICY: MESSAGE + destination + authorities
    POLICY->>APP: Allow when rule matches
    APP->>APP: Check Alice has permission for orderId
    APP-->>UI: Result to valid user destination
    UI->>STOMP: SUBSCRIBE /topic/orders/2002
    STOMP->>POLICY: SUBSCRIBE + destination + Alice
    POLICY-->>UI: Reject if Alice does not own order 2002
~~~

The diagram depicts the logical flow; it does not claim every error emits the exact same `ERROR` frame or WebSocket close code. When testing, check **access decisions and actual data**, rather than inferring solely from HTTP status.

### 2.2. Each Step Checks a Different Kind of Identity or Permission

- **Authentication:** verifies who is connecting, usually from an HTTP session or a bearer token verified at CONNECT.
- **CONNECT CSRF:** checks the matching token to stop unfamiliar websites from abusing browser-managed credentials to open a STOMP channel.
- **Message authorization:** checks which **message types and destinations** the principal may send/subscribe to.
- **Object authorization:** checks which **specific resources** the principal may operate on or receive.
- **Outbound authorization/routing:** server broadcasts data only to authorized users/subscriptions at the right time.

Each step answers a different question; none replaces another.

## 3. The HTTP Handshake Only Opens Transport

From `https://app.example.com`, the frontend opens a WebSocket to `wss://api.example.com/ws`. In a typical HTTP/1.1 flow:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
Cookie: SESSION=<session-if-browser-allows>
~~~

If accepted, the response may be:

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Accept: <server-generated-value>
~~~

Spring Security HTTP can authenticate the session or bearer credentials at the handshake. The WebSocket endpoint must validate the browser Origin properly; `https://app.example.com` is **the origin of the page running the script**, not `wss://api.example.com` and not a user ID.

**Key limitations:**

- `101` proves only that transport opened, not STOMP CONNECTED.
- HTTP `authorizeHttpRequests` does not re-run on each STOMP SEND/SUBSCRIBE as new HTTP requests.
- Native WebSocket does not use Fetch CORS OPTIONS preflight/ACAO as a frame-control mechanism.
- Browser `new WebSocket(...)` does not support arbitrarily setting HTTP `Authorization` or `X-CSRF-TOKEN` headers.
- A non-browser WebSocket client can spoof Origin; Origin is **not** authentication.

If the HTTP handshake fails with 401, 403, or proxy/TLS/CSP errors, CONNECT has not yet reached the messaging layer. Never use an HTTP failure to conclude a STOMP SEND/SUBSCRIBE rule works.

## 4. CONNECT: Grants Entry to the STOMP Session, Not Full Data Access

### 4.1. Structure of a CONNECT Frame

After the handshake, the STOMP client sends:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<csrf-token-for-current-context>

^@
~~~

`^@` denotes the NUL byte terminating the frame. If accepted:

~~~text
CONNECTED
version:1.2

^@
~~~

STOMP `CONNECT` normally has no destination. Hence a `simpDestMatchers("/app/**")` rule cannot substitute for CONNECT protection.

### 4.2. Two Common Authentication Models

| Model | Where Principal Comes From | HTTP Handshake | CONNECT |
| --- | --- | --- | --- |
| **HTTP session inheritance** | Spring Security authenticates cookie/session on HTTP `GET /ws` and Spring WebSocket keeps `Principal` | `/ws` usually requires authenticated | Sends native CSRF token when Spring Messaging requires it |
| **Bearer at STOMP CONNECT** | Custom `ChannelInterceptor` verifies native `Authorization: Bearer ...` and attaches `Authentication` | May lack principal yet; handshake path must be scoped and controlled separately | Must verify bearer **before** authorization, while addressing active CONNECT CSRF policy |

You cannot take the session model's HTTP `/ws authenticated()` configuration and move the bearer token **solely** to STOMP CONNECT while expecting the handshake to succeed. HTTP authentication already ran before the CONNECT frame existed.

### 4.3. CONNECT CSRF Is an Independent Check

Spring Security WebSocket Messaging using `@EnableWebSocketSecurity` has a mechanism validating the CSRF token on inbound `CONNECT`, commonly via `CsrfChannelInterceptor` and expected-token info prepared from the HTTP/handshake context.

- The token must appear in a **native STOMP CONNECT header**.
- It is not an HTTP header on GET Upgrade.
- A CSRF token **does not** prove role USER/ADMIN or permission to view an order.
- A bearer access token (JWT) **is not automatically treated as a CSRF token**.
- If using bearer-only CONNECT without an HTTP session, design an explicit CSRF strategy fitting your Spring Security version and threat model; never assume JWT makes CONNECT CSRF vanish.
- If the token is missing/wrong, CONNECT is rejected even though HTTP 101 succeeded.

### 4.4. STOMP login/passcode Is Not the Default Principal

A client can self-declare:

~~~text
CONNECT
login:admin
passcode:whatever

^@
~~~

The `login`/`passcode` fields belong to the STOMP/broker relay protocol per matching configuration; they **do not automatically authenticate a Spring Security application user**. Never assign role ADMIN solely from client-sent headers.

### 4.5. What Can CONNECTED Do?

Upon receiving CONNECTED, the client can **attempt** subsequent SEND/SUBSCRIBE frames. Yet the server must inspect each message:

~~~text
CONNECTED
    |
    +-- SEND /app/orders.lookup -> check MESSAGE + role + order ACL
    |
    +-- SEND /topic/admin      -> block client direct broker publish
    |
    +-- SUBSCRIBE /topic/public -> per public rule
    |
    +-- SUBSCRIBE /topic/orders/2002 -> ownership/tenant ACL
~~~

**CONNECTED ≠ authorized SEND ≠ authorized SUBSCRIBE.**

## 5. SEND: Authorizing Actions and Command Destinations

### 5.1. STOMP SEND Becomes MESSAGE in Spring

A STOMP client sends:

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":1001}
^@
~~~

In inbound Spring Messaging, STOMP `SEND` normally corresponds to `SimpMessageType.MESSAGE`. Therefore, when writing a catch-all rule, use:

~~~java
.simpTypeMatchers(SimpMessageType.MESSAGE).denyAll()
~~~

not an enum named `SEND`. This is a common trap when developers guess message types from STOMP command names.

### 5.2. `/app/**` and `/topic/**` Serve Different Functions

A common broker setup:

~~~text
/app/orders.lookup   -> Spring @MessageMapping / service
/topic/public        -> broker broadcast destination
/queue/updates       -> broker queue destination
/user/queue/updates  -> Spring user destination prefix
~~~

Clients should normally SEND to **application destinations** so controllers and services validate payloads/auth before the server publishes to the broker.

Safe flow:

~~~mermaid
flowchart TD
    A["Client SEND /app/orders.lookup"] --> B["Inbound MESSAGE authorization"]
    B --> C["@MessageMapping"]
    C --> D["Service checks order/tenant"]
    D --> E["Server publishes result to user destination"]
    E --> F["Broker routes to right subscription"]
~~~

Anti-example:

~~~text
SEND
destination:/topic/orders/2002
content-type:application/json

{"status":"DELIVERED"}
^@
~~~

If the server lets clients SEND directly to the broker and the broker broadcasts payloads, Alice can spoof statuses or server-authenticated notifications. **Forbid client SEND to `/topic/**`/`/queue/**`** unless the business case truly requires it with equally secure validation/ACLs.

### 5.3. Role Checks Alone Do Not Protect orderId

Suppose a rule lets every role USER SEND `/app/orders.lookup`. Alice has role USER yet sends:

~~~json
{"orderId":2002}
~~~

Order 2002 belongs to Bob. The message layer may allow **entering the handler**, yet the service must verify Alice is allowed to read that order. Otherwise, that is Broken Object Level Authorization (BOLA)/IDOR.

**SEND authorization has at least two levels:**

1. *Destination/action level*: may Alice send lookup commands?
2. *Object/tenant level*: may Alice look up **order 2002**?

Never use a `hasRole("USER")` rule to claim you have object ACLs.

### 5.4. Input Validation and Rate Limiting Are Still Essential

Even when a user is authorized to SEND:

- Validate schema, data types, payload size, and field counts.
- Rate-limit command frequency, STOMP frame size, and concurrent commands.
- Avoid duplicate processing/side effects on client reconnect/retry; use idempotency when required.
- Never let clients send `role`, `tenantId`, or `userId` and trust it as identity.
- Log needed metadata without recording bearer/CSRF tokens or private data.
- Avoid publishing messages to the broker before transaction/authorization checks complete.

## 6. SUBSCRIBE: Authorizing Who Can Listen to Which Data

### 6.1. SUBSCRIBE Is Not SEND

A client creates a subscription:

~~~text
SUBSCRIBE
id:orders-2002
destination:/topic/orders/2002

^@
~~~

In Spring Messaging, this is `SimpMessageType.SUBSCRIBE`. It does not execute an update command like `SEND /app/...`, yet it can grant permission **to listen to future data**. If the topic holds personal data, unauthorized SUBSCRIBE can be as severe as reading a REST API lacking ownership checks.

### 6.2. Four Common Subscription Categories

| Destination | Illustrative Policy | Risk When Rule Is Too Broad |
| --- | --- | --- |
| `/topic/public` | May allow authenticated users (or truly public if CONNECT policy supports it) | Accidentally exposing private data |
| `/topic/admin` | Only role ADMIN, and must contain appropriate data | Regular users hearing admin notifications |
| `/user/queue/order-results` | Authenticated user; server routes by principal/session | Server broadcasting wrong content or username |
| `/topic/orders/{id}` | Check principal has permission for exact order/tenant at subscribe time | Alice listening to Bob's order 2002 |

**Do not** use:

~~~java
// Anti-example when /topic/orders/** carries private data:
.simpSubscribeDestMatchers("/topic/orders/**")
    .authenticated()
~~~

Because any logged-in user could listen to different order IDs unless another well-designed ACL is strictly enforced.

### 6.3. SUBSCRIBE Can Require Dynamic Permissions

For `/topic/orders/2002`, a specialized `AuthorizationManager<Message<?>>` can:

1. Obtain the message's authenticated principal.
2. Read the destination resolved by Spring.
3. Parse the order ID using a strict pattern; reject malformed destinations.
4. Query the active tenant/ownership/membership policy.
5. Permit the subscription only when the user has access.
6. Audit the decision without leaking sensitive data.

This dynamic check **supplements** general role/destination rules. If Alice loses access to order 2002 **after subscribing**, you need mechanisms to cancel the subscription, block publishers from sending, or revalidate before broadcasting. Never treat a single approved SUBSCRIBE as permanent permission.

### 6.4. User Destinations Do Not Eliminate Business ACLs

Clients commonly subscribe:

~~~text
SUBSCRIBE
id:my-results
destination:/user/queue/order-results

^@
~~~

Server sends:

~~~java
messaging.convertAndSendToUser(
    principal.getName(),
    "/queue/order-results",
    result
);
~~~

Spring supports user destination resolution by principal/session, yet:

- A publisher can still send to the wrong username or include unauthorized payloads.
- One user can hold multiple WebSocket sessions across tabs or devices.
- Multiple server nodes and broker relays require proper routing/user registry configuration.
- Object access permissions must still be checked before the server broadcasts data.
- A valid subscription does not mean the user stays authorized after roles/membership are revoked.

## 7. Placing Policies in the Right Spring Security Layers

Spring Servlet/STOMP has several distinct components:

| Component | Function |
| --- | --- |
| `SecurityFilterChain` / `HttpSecurity` | Protects HTTP handshake paths, HTTP auth/session/CSRF/CORS |
| `StompEndpointRegistry#setAllowedOrigins` | Restricts browser origins allowed to handshake WebSocket/SockJS |
| `@EnableWebSocketMessageBroker` | Enables STOMP Message Broker infrastructure |
| `@EnableWebSocketSecurity` | Enables Spring Security integration for client inbound messaging |
| `CsrfChannelInterceptor` | Checks CSRF token on inbound STOMP CONNECT per integration |
| `AuthorizationManager<Message<?>>` | Decides access on inbound messages by principal, type, and destination |
| `@MessageMapping`/service | Parses commands, validates payloads, checks object-level permissions |
| `SimpMessagingTemplate`/broker | Broadcasts data to right users/subscriptions and manages routing |
| Application lifecycle/revocation | Closes or rechecks connections/subscriptions when permissions change |

**Principle:** do not install an extra interceptor duplicating security functions already provided by `@EnableWebSocketSecurity` just to feel “safer.” Execution order and principal/token sources must stay consistent.

## 8. Servlet/STOMP Configuration from Endpoint to HTTP Security

### 8.1. Configuring the STOMP Endpoint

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

`/ws` is the HTTP handshake endpoint. `/app` processes SEND through the application; `/topic`/`/queue` are broker destinations; `/user` is for user-based routing. This configuration **does not yet** authorize messages.

### 8.2. HTTP SecurityFilterChain with Session Login

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HttpHandshakeSecurityConfiguration {

    @Bean
    SecurityFilterChain securityChain(HttpSecurity http)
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

This is an HTTP session model: the browser sends cookies in the handshake, HTTP Security authenticates the principal, and Spring WebSocket inherits the principal into the messaging session. Production needs a user store, entry point/login form, HTTP CORS for REST APIs, and matching session configuration.

The `authenticated()` rule on `/ws` **does not grant SEND/SUBSCRIBE permissions**. It also blocks a bearer-only CONNECT model if the browser **does not** carry credentials on the HTTP handshake: the token in STOMP CONNECT never gets a chance to be sent. The two architectures must be chosen consistently.

### 8.3. Origin and CSRF Are Two Different Defenses

`setAllowedOrigins("https://app.example.com")` checks browser origin at the handshake. When session cookies are sent automatically by the browser, Spring Security Messaging can require a native CSRF token at STOMP CONNECT to reduce CSWSH risk.

The browser WebSocket API does not send Fetch CORS OPTIONS preflight like a cross-origin HTTP Fetch; REST CORS does not automatically protect WebSocket. Likewise, Origin does not authenticate principals and CSRF tokens do not validate roles. Each layer keeps its proper job.

## 9. Message AuthorizationManager: Safely Separating SEND and SUBSCRIBE

### 9.1. Complete Destination-Level Deny-by-Default Policy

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
class RealtimeMessageSecurityConfiguration {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            // CONNECT and destinationless control messages
            // require an authenticated principal in this example.
            .nullDestMatcher().authenticated()

            // Disallow clients from SUBSCRIBING to application destinations.
            .simpSubscribeDestMatchers("/app/**").denyAll()

            // An admin destination: disallow regular USERs.
            .simpSubscribeDestMatchers("/topic/admin")
                .hasRole("ADMIN")

            // Approved user/public subscriptions.
            .simpSubscribeDestMatchers(
                "/topic/public",
                "/user/queue/order-results"
            ).authenticated()

            // Approved SEND commands.
            .simpDestMatchers("/app/orders.lookup")
                .hasRole("USER")
            .simpDestMatchers("/app/orders.cancel")
                .hasRole("USER")

            // Disallow direct broker SENDs or other SUBSCRIBEs.
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()

            // Remaining undeclared message/control types -> deny.
            .anyMessage().denyAll()
            .build();
    }
}
~~~

The configuration above illustrates **destination-level** permissions. For private order topics, dynamic ACLs are also needed; therefore they are **not** opened with a broad wildcard. Mind role conventions: `hasRole("USER")` typically expects an authority like `ROLE_USER` (depending on role prefix config).

### 9.2. Explaining Each Matcher Group

- `nullDestMatcher().authenticated()`: checks principal for destinationless messages, including CONNECT and certain control messages. This step **does not** replace CONNECT CSRF.
- `simpSubscribeDestMatchers("/app/**").denyAll()`: blocks clients from subscribing to application destinations.
- `simpSubscribeDestMatchers("/topic/admin").hasRole("ADMIN")`: applies only to **SUBSCRIBE**, not to sending admin messages.
- `simpSubscribeDestMatchers("/topic/public").authenticated()`: governs **listening** permission, not granting clients **publishing** to the public topic.
- `simpDestMatchers("/app/orders.lookup").hasRole("USER")`: allows messages targeting this destination per matcher; place the `/app` SUBSCRIBE deny rule **before** this to avoid accidentally allowing SUBSCRIBE to application destinations.
- `simpTypeMatchers(MESSAGE, SUBSCRIBE).denyAll()`: rejects all unapproved SEND/SUBSCRIBE frames.
- `anyMessage().denyAll()`: closes everything else following allowlist principles.

### 9.3. Matcher Ordering Directly Affects Outcomes

Matchers are normally evaluated **in declaration order**, applying the decision of the first matching matcher. Anti-example:

~~~java
// Wrong when /topic/** contains broker destinations:
messages
    .simpDestMatchers("/topic/**").authenticated()
    .simpTypeMatchers(
        SimpMessageType.MESSAGE,
        SimpMessageType.SUBSCRIBE
    ).denyAll();
~~~

An inbound SEND to `/topic/admin` can match `simpDestMatchers("/topic/**")` **before** the MESSAGE deny rule. An authenticated user could send directly into the broker contrary to intent.

Replace with a **subscribe-specific** rule:

~~~java
messages
    .simpSubscribeDestMatchers("/topic/public")
        .authenticated()
    .simpTypeMatchers(
        SimpMessageType.MESSAGE,
        SimpMessageType.SUBSCRIBE
    ).denyAll()
    .anyMessage().denyAll();
~~~

And allow SEND only to `/app/**` destinations with matching handlers/authorization. Run regression tests every time a new pattern is added.

### 9.4. Why Not Share One Rule for Both SEND and SUBSCRIBE?

One destination can be declared by clients across multiple message types. Writing overly broad destination-only rules easily permits unintended actions. Ideally, policy should explicitly state:

| Action | Destination | Policy |
| --- | --- | --- |
| SEND | `/app/orders.lookup` | USER + object ACL |
| SEND | `/app/orders.cancel` | USER + state/ownership check |
| SEND | `/topic/public` | Deny |
| SEND | `/topic/admin` | Deny |
| SUBSCRIBE | `/topic/public` | Authenticated per example |
| SUBSCRIBE | `/topic/admin` | ADMIN |
| SUBSCRIBE | `/app/orders.lookup` | Deny |
| SUBSCRIBE | `/topic/orders/{id}` | Dynamic object/tenant ACL if supported |

**The same destination path does not mean SEND and SUBSCRIBE share the same permissions.**

## 10. Mapping STOMP Commands to SimpMessageType

Do not confuse STOMP commands with HTTP verbs or Spring enums:

| Client STOMP Command | Typical Spring `SimpMessageType` | Checks to Watch |
| --- | --- | --- |
| `CONNECT` / `STOMP` | `CONNECT` | Principal, CONNECT CSRF, authentication strategy |
| `SEND` | `MESSAGE` | Destination/action role and object ACL |
| `SUBSCRIBE` | `SUBSCRIBE` | Topic/user/object ACL |
| `UNSUBSCRIBE` | `UNSUBSCRIBE` | Subscription lifecycle and control policy |
| `DISCONNECT` | `DISCONNECT` | Cleanup/control policy |
| Heartbeat | `HEARTBEAT` | Connection lifecycle and rate/resource limits |

Some control messages have no destination. Do not imagine `simpDestMatchers("/app/**")` covers CONNECT or DISCONNECT. Conversely, do not imagine `simpTypeMatchers(MESSAGE).denyAll()` rejects SUBSCRIBE: you must specify both MESSAGE and SUBSCRIBE to block both.

Spring Messaging mapping inbound STOMP SEND to `SimpMessageType.MESSAGE` is a decisive detail in common security configs.

## 11. Dynamic SUBSCRIBE Authorization by orderId and Tenant

### 11.1. Limitations of Static Path Matchers

Example:

~~~text
/topic/orders/1001  -> owned by Alice
/topic/orders/2002  -> owned by Bob
/topic/orders/3003  -> viewable only by tenant B members
~~~

A `/topic/orders/*` pattern checks only **path shape**, not who owns the order. Nor does `hasRole("USER")` know whether Alice belongs to tenant B.

If the system wants to permit subscribing to individual order topics, dynamic authorization is needed.

### 11.2. AuthorizationManager<Message<?>> Skeleton for Subscriptions

The example below illustrates reading the destination and checking an ACL against the principal. `OrderVisibilityService` is an interface **the application must implement**, usually querying a database/policy service for permission to subscribe to that order.

~~~java
import java.util.function.Supplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageHeaderAccessor;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.core.Authentication;

interface OrderVisibilityService {
    boolean canSubscribe(Authentication user, long orderId);
}

final class OrderSubscriptionAuthorizationManager
        implements AuthorizationManager<Message<?>> {

    private static final Pattern DESTINATION =
        Pattern.compile("^/topic/orders/([1-9][0-9]{0,17})$");

    private final OrderVisibilityService orders;

    OrderSubscriptionAuthorizationManager(OrderVisibilityService orders) {
        this.orders = orders;
    }

    @Override
    public AuthorizationDecision check(
        Supplier<Authentication> authentication,
        Message<?> message
    ) {
        Authentication user = authentication.get();

        if (user == null || !user.isAuthenticated()
                || user instanceof AnonymousAuthenticationToken) {
            return new AuthorizationDecision(false);
        }

        String destination =
            SimpMessageHeaderAccessor.getDestination(
                message.getHeaders()
            );

        Matcher m = DESTINATION.matcher(
            destination == null ? "" : destination
        );

        if (!m.matches()) {
            return new AuthorizationDecision(false);
        }

        long orderId = Long.parseLong(m.group(1));

        return new AuthorizationDecision(
            orders.canSubscribe(user, orderId)
        );
    }
}
~~~

This snippet is intentionally an **illustrative skeleton**, omitting timeouts, caching, ACL persistence, exception mapping, and event-loop/thread-model tuning. It reads the destination **resolved in Spring message headers**, not a self-declared `userId` in the payload. The regex is anchored to prevent suffix spoofing and constrains numeric format. An AuthorizationManager on the inbound channel must respond quickly and avoid overwhelming the database if a client spams SUBSCRIBE.

### 11.3. Attaching the Dynamic Manager After Other Specific Rules

One way to organize:

~~~java
@Bean
AuthorizationManager<Message<?>> messageAuthorizationManager(
    MessageMatcherDelegatingAuthorizationManager.Builder messages,
    OrderVisibilityService orders
) {
    return messages
        .nullDestMatcher().authenticated()
        .simpSubscribeDestMatchers("/app/**").denyAll()
        .simpSubscribeDestMatchers("/topic/public")
            .authenticated()
        .simpSubscribeDestMatchers("/topic/orders/*")
            .access(new OrderSubscriptionAuthorizationManager(orders))
        .simpDestMatchers("/app/orders.lookup")
            .hasRole("USER")
        .simpTypeMatchers(
            SimpMessageType.MESSAGE,
            SimpMessageType.SUBSCRIBE
        ).denyAll()
        .anyMessage().denyAll()
        .build();
}
~~~

This example is an **alternative** to the message authorization bean in section 9; do not register both beans in the same role simultaneously. Real source needs full imports, implemented beans/services, matching API versions, and integration tests.

How to read the rules:

1. SUBSCRIBE `/topic/orders/2002` checks ACL via `orders.canSubscribe(Alice, 2002)`.
2. SEND `/topic/orders/2002` **does not** match the subscription-specific rule; caught by MESSAGE fallback deny.
3. Malformed SUBSCRIBE paths are denied.
4. SEND `/app/orders.lookup` still needs a service-level check on the order ID inside the payload.

### 11.4. At What Point Are Permissions Checked?

Dynamic authorization on SUBSCRIBE runs at **subscription time**. If order 2002 changes owner or the user loses membership 5 minutes later, the subscription may still exist. Depending on sensitivity, you must:

- Revoke/cancel the subscription or close the WebSocket when permissions change.
- Check permissions right before the publisher broadcasts data.
- Prefer user-specific destinations over public topics containing object IDs.
- Use broker/tenant isolation when needed.
- Have auditing and integration tests for mid-connection role/ownership changes.

**Subscription authorization is not a guarantee of permanent permission.**

## 12. @MessageMapping: Checking Business Permissions After SEND

### 12.1. Handler Receives the Server-Side Principal

~~~java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookupCommand(long orderId) {}
record OrderView(long orderId, String state) {}

interface OrderQueryService {
    // Implementation checks user/tenant/ownership.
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
    void lookup(@Payload OrderLookupCommand command, Principal principal) {
        // Principal is server-authenticated, not from payload.
        String username = principal.getName();

        // Service must reject when username lacks permission for order.
        OrderView result = orders.findVisibleOrder(
            username,
            command.orderId()
        );

        messaging.convertAndSendToUser(
            username,
            "/queue/order-results",
            result
        );
    }
}
~~~

The code uses Java records (fitting Java 17+); `OrderQueryService` is an illustrative interface. The controller runs only after the message passes message authorization and the principal is established.

### 12.2. Never Trust Client-Supplied username/tenantId/role

Anti-example:

~~~json
{
  "orderId": 2002,
  "username": "bob",
  "role": "ADMIN",
  "tenantId": "other-tenant"
}
~~~

Alice can send such a payload herself. The service layer must take identity from `Principal`/`Authentication`, look up the real order and tenant from server-side data, and decide permit/deny. Never use JSON `username` to pick the sender or recipient unchecked.

### 12.3. Service Object ACL

Pseudocode:

~~~java
Order order = ordersRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);

if (!order.tenantId().equals(currentTenantId(principal))
        || !order.canBeViewedBy(principal)) {
    throw new AccessDeniedException("Forbidden");
}

return new OrderView(order.id(), order.state());
~~~

If a user is authorized to SEND `/app/orders.lookup` yet lacks permission for a specific order, the service must reject **before** the server broadcasts any private data. When processing asynchronously, ensure publishing occurs after both authorization and transaction checks.

### 12.4. Method Security Helps, Yet Does Not Replace Matchers

`@PreAuthorize`/method security can reinforce service-layer checks when designed properly, yet does not automatically replace:

- CONNECT authentication and CSRF.
- SUBSCRIBE permissions on private broker destinations.
- Blocking direct SEND to the broker.
- Origin validation.
- Outbound routing and revocation.

Layers stack cumulatively.

## 13. CONNECT CSRF: Issuing and Passing the Token in the Right Place

### 13.1. The Token in CONNECT Is Not an HTTP Upgrade Token

Browser API:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

has no option to set an arbitrary HTTP `X-CSRF-TOKEN` header. With `@stomp/stompjs`, use `connectHeaders` to pass a native STOMP header:

~~~text
CONNECT
X-CSRF-TOKEN:<valid-session-token>

^@
~~~

This token is checked by Spring Messaging at CONNECT when protection is enabled, not automatically reused on every SEND.

### 13.2. HTTP Endpoint Issuing the CSRF Token

The application can create a controller:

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

`/api/csrf` is an **application-created** endpoint, not emitted automatically by Spring Boot. In the session-based example, it must be authenticated, return the token from the right session, have matching HTTP CORS for cross-origin frontends, and never let shared proxies cache or log the token.

Configurations of `CsrfTokenRepository`, deferred/masked tokens, and `CsrfTokenRequestHandler` can affect the exposed token versus the expected token checked by the messaging layer; test live with a STOMP client on the same session.

### 13.3. JavaScript Client: SEND/SUBSCRIBE Only After CONNECTED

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

    // Subscribe/send commands only upon receiving CONNECTED.
    onConnect: () => {
      client.subscribe("/user/queue/order-results", message => {
        console.log("Result:", message.body);
      });

      client.publish({
        destination: "/app/orders.lookup",
        body: JSON.stringify({ orderId: 1001 })
      });
    },

    onStompError: frame => {
      console.error("STOMP rejected:", frame.headers.message);
    },

    onWebSocketClose: event => {
      console.log("WebSocket closed:", event.code);
    }
  });

  client.activate();
  return client;
}
~~~

`connectHeaders` are STOMP native headers; the HTTP handshake does not automatically get an `X-CSRF-TOKEN`. In the session-based model, browser cookies travel on the handshake per cookie policy. If frontend and API are cross-origin, HTTP `/api/csrf` CORS must also be right.

### 13.4. Subscribe and Send Ordering on the Client Matters Too

In the example, the client subscribes to `/user/queue/order-results` before sending the lookup command. Even so, broker/client processing is asynchronous: the application may need a `RECEIPT` or appropriate protocol acknowledgment if it must guarantee the subscription was registered on the server before publishing data.

A STOMP `RECEIPT` has semantics confirming the frame was processed by the receiver per protocol/implementation; it **does not substitute** for committed business state or object permissions. Never treat the timing of a frontend callback as proof the server granted subscribe permission without testing and observing real behavior.

## 14. Token Authentication at CONNECT: Does Not Replace CSRF or MESSAGE ACLs

### 14.1. When HTTP Handshake Has No Principal Yet

An SPA may keep only a JWT bearer in JavaScript. The browser WebSocket constructor disallows adding an arbitrary HTTP Authorization header; the token is sent via native STOMP CONNECT:

~~~text
CONNECT
Authorization:Bearer <access-token>
X-CSRF-TOKEN:<csrf-token-if-required-by-policy>

^@
~~~

Spring **does not** by default treat the STOMP `Authorization` header as verified authentication. You need a custom `ChannelInterceptor` with a token verifier calling `StompHeaderAccessor#setUser(Authentication)` after verifying the token and ensuring the interceptor runs **before** security interceptors needing the principal.

### 14.2. CONNECT Authentication Skeleton

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.core.Authentication;

interface VerifiedTokenService {
    Authentication verifyBearer(String nativeAuthorization);
}

final class ConnectAuthenticationInterceptor implements ChannelInterceptor {

    private final VerifiedTokenService tokens;

    ConnectAuthenticationInterceptor(VerifiedTokenService tokens) {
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
            Authentication auth = tokens.verifyBearer(
                accessor.getFirstNativeHeader("Authorization")
            );

            if (auth == null || !auth.isAuthenticated()) {
                throw new org.springframework.security
                    .authentication.BadCredentialsException(
                        "Invalid STOMP credentials"
                    );
            }

            accessor.setUser(auth);
        }

        return message;
    }
}
~~~

This is an **explanatory skeleton**, not a complete token verifier: production must check signature, issuer, audience, expiry, token type/scopes, revocation, duplicate native headers, error handling, and resource limits. `@EnableWebSocketSecurity` does not automatically drop CONNECT CSRF upon seeing JWT; bearer-only designs need a supported, tested CSRF strategy per framework version/threat model.

### 14.3. CONNECT Authentication and SEND/SUBSCRIBE Authorization Are Independent

Even when the interceptor authenticates Alice:

~~~text
CONNECT Authorization:Bearer validAliceToken -> Principal Alice
SEND /app/orders.lookup                  -> check MESSAGE + role + order ACL
SUBSCRIBE /topic/admin                   -> check SUBSCRIBE + ADMIN
SEND /topic/public                       -> block direct broker publish
~~~

A verified token does not grant permission for Bob's order, nor does it lift the block on direct broker SENDs.

### 14.4. Do Not Allow SEND/SUBSCRIBE Before Verified CONNECT

In a token-only model, the HTTP handshake may be narrowly permitted because the token hasn't arrived yet. Yet the server must:

- Block all business MESSAGE/SUBSCRIBE frames while the principal is unauthenticated.
- Verify the bearer on CONNECT, never trusting self-declared STOMP `login`/`userId`.
- Keep the Origin allowlist tight and rate-limit anonymous handshakes/CONNECTs.
- Handle CONNECT CSRF per chosen policy without disabling it arbitrarily.
- Verify custom interceptor ordering relative to `@EnableWebSocketSecurity` via integration tests.

## 15. Outbound Messages Are Not Automatically Protected Like Inbound

Spring Security Messaging focuses on protecting the **client inbound channel**. Data the server sends out may pass through different broker/outbound infrastructure. If the server itself publishes:

~~~java
messaging.convertAndSend("/topic/public", secretOrderDetails);
~~~

a rule blocking client SEND `/topic/public` does not fix the bug. A user allowed to subscribe to public can receive private data mistakenly broadcast by the server.

Outbound design must consider:

1. Publishers broadcast only authorized data without exposing unneeded fields.
2. Choosing the right destination: public, tenant, order-specific, or user-specific.
3. Subscriber authorization matching the destination's privacy level.
4. Permission changes post-subscribe reflected before broadcasting further data.
5. External broker relays/clusters having TLS, credentials, ACLs, and routing isolation.
6. Multiple sessions per username and multi-node propagation.
7. Never logging sensitive raw payloads/tokens in brokers or tracing.

**Checking SEND, checking SUBSCRIBE, and checking publish are three distinct responsibilities.**

## 16. Logout, Role Revocation, and Long-Lived Connections

### 16.1. A Valid CONNECT Can Persist for a Long Time

Suppose Alice became CONNECTED at 09:00. At 10:00:

- Alice logs out over HTTP.
- Her JWT expires.
- Her ADMIN role is revoked.
- Alice leaves the tenant or room.
- The order transfers to another user.

Never assume Spring automatically closes all WebSocket connections the instant the HTTP session changes, or that the `Authentication` attached to the socket updates its authorities after every change.

### 16.2. Separating Lifecycle Policies

| Event | What Does Past CONNECT Still Mean? | Action Needed |
| --- | --- | --- |
| Logout/session invalidation | Must not be treated as permanent permission | Close/expire/revalidate sockets and subscriptions |
| JWT expired | A previously valid token does not guarantee current validity | Bound connection TTL or reconnect/revalidate |
| Role USER → no longer USER | Matchers may still see stale authorities | Revoke and check current permissions |
| Left room/tenant | Previously approved SUBSCRIBE may still exist | Cancel subscription/stop publishing/recheck ACL |
| Order owner changed | Old topic dynamic ACL may be stale | Check before publishing and revoke as needed |
| Multiple tabs/devices | Multiple sessions share the principal | Revoke all sessions in scope |
| Multi-node broker | Registries and ACLs change across nodes | Synchronize sessions/ACLs and routing |

CONNECT CSRF and authentication occur at setup time; message authorization and business ACLs must still hold when data is processed or broadcast.

### 16.3. Old `authenticated()` Rules May Not Be Enough

The principal on a WebSocket session can hold a snapshot of authorities from handshake time. For sensitive business domains, do not rely solely on that role snapshot if privileges can change over long periods. Consider checking current permissions in services and revoking connections/subscriptions.

Spring Session can support WebSocket session lifecycles in matching configurations; never claim every application closes sockets automatically upon logout without configuring and testing it.

## 17. SockJS Fallback: HTTP Transport and STOMP Authorization Still Differ

If enabled:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins("https://app.example.com")
    .withSockJS();
~~~

SockJS may choose WebSocket or HTTP XHR streaming/polling.

### 17.1. SockJS Has Separate HTTP Requests

Example URLs you may see:

~~~text
GET  /ws/info
GET  /ws/<server-id>/<session-id>/websocket
POST /ws/<server-id>/<session-id>/xhr_send
GET  /ws/<server-id>/<session-id>/xhr_streaming
...
~~~

In XHR fallback, HTTP CORS and sometimes HTTP CSRF can block requests **before** STOMP CONNECT reaches the messaging pipeline. Native WebSocket has no Fetch CORS preflight like XHR.

**Distinguish:**

- HTTP `POST /ws/.../xhr_send` 403 may be Servlet `CsrfFilter`, HTTP auth, or a gateway.
- HTTP 101 followed by rejected STOMP `CONNECT` may be CONNECT CSRF/authentication.
- STOMP `CONNECTED` followed by rejected SEND/SUBSCRIBE is message authorization or business ACL.

### 17.2. Do Not Fix the Wrong Layer

If SockJS XHR POST hits HTTP CSRF 403, do not turn off CSRF for all REST POST/PUTs. If an exemption is needed, scope it strictly to your app's exact SockJS transport URLs and **keep CSRF on STOMP CONNECT**.

If the browser reports CSP `connect-src` or `X-Frame-Options`/CSP `frame-ancestors` on iframe fallback, do not relax security headers system-wide just to “get CONNECTED.” Verify required transports and modern alternatives.

### 17.3. Native Headers Remain STOMP Headers

A `@stomp/stompjs` client using SockJS passes `connectHeaders` inside STOMP frames; it **does not** automatically attach HTTP Authorization/CSRF headers to every XHR fallback request. Cookie/HTTP transport authentication design must still align with server HTTP security chains.

## 18. Native WebFlux: No Built-In STOMP Commands

Spring WebFlux native WebSocket provides `WebSocketHandler` and `WebSocketSession` for text/binary frames. A WebFlux app exchanging only JSON **does not by default have**:

- STOMP CONNECT/SEND/SUBSCRIBE.
- `@EnableWebSocketMessageBroker` and `@EnableWebSocketSecurity` as on Servlet.
- `CsrfChannelInterceptor` for STOMP CONNECT.
- `simpSubscribeDestMatchers` to automatically authorize JSON topics.

### 18.1. Protecting the HTTP Handshake with ServerHttpSecurity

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
            .authorizeExchange(auth -> auth
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

This configuration requires a principal at the HTTP handshake; it **does not** automatically check JSON messages or WebSocket Origin. If the system wants first-message authentication, the HTTP handshake policy and per-message state machine must be designed differently.

### 18.2. Native Message Authorization Inside the Handler

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface ReactiveRealtimeService {
    // Implementation parses command, distinguishes subscribe/send,
    // checks permissions by principal/object/tenant, and handles message.
    Mono<Void> authorizeAndHandle(
        Principal principal,
        String payload
    );
}

class SecureReactiveHandler {

    static WebSocketHandler create(ReactiveRealtimeService service) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(frame ->
                        service.authorizeAndHandle(
                            principal,
                            frame.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

This is a skeleton lacking handler mapping, outbound sending, backpressure, schema validation, and limit handling. If the app defines its own JSON `connect`/`publish`/`subscribe` commands, it must authorize each command following the same principles presented here, **yet never call that default STOMP Security**.

## 19. Test Matrix: CONNECT, SEND, and SUBSCRIBE Must Be Tested Separately

### 19.1. Handshake and CONNECT

| Case | Input | Expectation |
| --- | --- | --- |
| H1 | HTTP handshake app Origin + valid Alice session | Transport permitted per HTTP/Origin policy |
| H2 | Evil Origin + **valid Alice session** | Rejected by Origin validation |
| H3 | HTTP handshake without cookie when `/ws authenticated()` | Rejected by HTTP auth |
| C1 | Alice handshake, CONNECT has right CSRF token | CONNECTED per policy |
| C2 | Alice handshake, CONNECT missing CSRF token | CONNECT rejected if CSRF required |
| C3 | Alice handshake, CONNECT wrong/cross-session token | CONNECT rejected per repository/context |
| C4 | Bearer-only CONNECT bad/expired token | CONNECT rejected, no principal attached |
| C5 | STOMP header `login:admin` from regular user | Does not grant ADMIN principal |

To prove H2 is the Origin guard, use **the same authenticated session** while changing Origin. If a cookie-less request gets HTTP 401, you have not proven Origin validation works.

### 19.2. SEND

| Case | Principal | Frame | Expectation |
| --- | --- | --- | --- |
| M1 | Alice ROLE_USER | `SEND /app/orders.lookup` Alice's order 1001 | Message processed; service allows |
| M2 | Alice ROLE_USER | `SEND /app/orders.lookup` Bob's order 2002 | Service rejects, no data broadcast |
| M3 | Alice ROLE_USER | `SEND /topic/public` | Rejected by message authorization |
| M4 | Alice ROLE_USER | `SEND /topic/admin` | Rejected even though Alice is CONNECTED |
| M5 | User lacking role USER | `SEND /app/orders.lookup` | Rejected by message authorization |
| M6 | Alice | `SEND /app/unknown` | Fallback deny |
| M7 | Alice, payload self-declares `role:ADMIN` | Command requiring admin | Never elevates role from client-provided data |
| M8 | Alice, oversized/malformed payload | Command allowed to SEND | Validation/limits safely reject |

### 19.3. SUBSCRIBE

| Case | Principal | Frame | Expectation |
| --- | --- | --- | --- |
| S1 | Authenticated Alice | `SUBSCRIBE /topic/public` | Allowed per policy |
| S2 | Alice ROLE_USER | `SUBSCRIBE /topic/admin` | Deny |
| S3 | Admin ROLE_ADMIN | `SUBSCRIBE /topic/admin` | Allowed if other conditions met |
| S4 | Alice | `SUBSCRIBE /app/orders.lookup` | Deny |
| S5 | Alice | `SUBSCRIBE /user/queue/order-results` | Allowed per policy; routed to right user |
| S6 | Alice | `SUBSCRIBE /topic/orders/1001` | Allowed if ACL confirms Alice owns order |
| S7 | Alice | `SUBSCRIBE /topic/orders/2002` | Deny since order belongs to Bob |
| S8 | Alice loses permission post-subscription | Next MESSAGE emitted | Never receives unauthorized private data |
| S9 | Alice | Malformed private topic path | Deny, no regex prefix bypass |

### 19.4. Verifying “No Data” Is What Matters

When testing an unauthorized command, confirm:

1. The user receives no data belonging to another user on any subscription.
2. No side effects modify another user's orders/messages.
3. No broker publish occurs before the service rejects.
4. Audits log the real principal, never client-declared `role`/`userId`.
5. Properly subscribed other clients are not inadvertently disrupted by the test client's error.
6. Revoked permissions take effect on open connections per designed policy.

A STOMP `ERROR` after data was already mistakenly broadcast **is not** a secure outcome.

## 20. Integration Testing on Servlet/STOMP

### 20.1. Testing Tools and Scope

| Tool | Helpful For | Does Not Replace |
| --- | --- | --- |
| `MockMvc` | HTTP login, CORS/CSRF token endpoint, handshake route security matchers | Real STOMP CONNECT/SEND/SUBSCRIBE |
| `WebSocketStompClient` + test server | Real handshake, STOMP frames, principal, subscriptions, ERROR/close | Browser SOP/CSP/cookie-policy edge cases |
| Browser DevTools | Origin, Cookie, `101`, Frames/Messages, CSP/TLS errors | Server-side ACL decision assertions |
| `AuthorizationManager` unit test | Rule ordering, principal/destination decisions | Wiring and actual broker behavior |
| Service tests | Object/tenant ACLs, side effects, output | WebSocket handshake/CSRF |
| Broker/integration tests | Routing, user destinations, multi-node behavior | Token verifier correctness unless tested separately |

### 20.2. Initializing the STOMP Test Client

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

// Integration test setup skeleton; requires test server and assertions.
WebSocketStompClient client = new WebSocketStompClient(
    new StandardWebSocketClient()
);

WebSocketHttpHeaders httpHeaders = new WebSocketHttpHeaders();
httpHeaders.setOrigin("https://app.example.com");
httpHeaders.add(
    HttpHeaders.COOKIE,
    "SESSION=" + testSessionCookie
);

StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add(testCsrfHeaderName, testCsrfToken);

// client.connectAsync(uri, httpHeaders, connectHeaders, sessionHandler);
// Await CONNECTED/ERROR/close before SEND/SUBSCRIBE.
~~~

Test variables are placeholders that must be supplied by test setup from the **same HTTP session**. This snippet cannot run standalone: you need a random-port server, session handler, message converters, async assertions, error callbacks, and timeouts. STOMP client overloads may vary by Spring version.

### 20.3. Secure Test Scenario

~~~text
Given:
  - User Alice ROLE_USER, user Bob ROLE_USER, user Admin ROLE_ADMIN.
  - Alice owns order 1001, Bob owns order 2002.
  - /ws allows only Origin https://app.example.com.
  - @EnableWebSocketSecurity and message AuthorizationManager are enabled.
  - CSRF token issued for Alice's session.

Connect:
  1) Connect WebSocket with app Origin and Alice Cookie.
  2) STOMP CONNECT right native CSRF token.
  3) Await CONNECTED.

SEND:
  4) Alice SEND /app/orders.lookup orderId=1001.
  5) Assert right order received on /user/queue/order-results.
  6) Alice SEND /app/orders.lookup orderId=2002.
  7) Assert zero Bob data and zero side effects.
  8) Alice direct SEND /topic/public.
  9) Assert broker never broadcasts Alice's spoofed message.

SUBSCRIBE:
  10) Alice SUBSCRIBE /topic/public -> allowed.
  11) Alice SUBSCRIBE /topic/admin -> deny.
  12) Alice SUBSCRIBE /topic/orders/2002 -> deny.
  13) Admin SUBSCRIBE /topic/admin -> allowed per policy.
  14) Revoke Alice's membership, check old subscription/outputs.

Negative CONNECT:
  15) Same cookie yet CONNECT missing CSRF.
  16) Wrong/cross-session token, assert not CONNECTED.
~~~

When testing unauthorized SUBSCRIBE, **do not wait solely for an ERROR frame**: depending on policy/broker/client, rejection behavior can differ. Assert that the unauthorized subscription never receives protected MESSAGEs and no unauthorized state is created.

### 20.4. Unit Testing Rule Ordering

A test looking only at HTTP status misses severe bugs:

~~~java
// Anti-example:
.simpDestMatchers("/topic/**").authenticated()
.simpTypeMatchers(SimpMessageType.MESSAGE).denyAll()
~~~

Test `MESSAGE /topic/admin` under principal USER and assert **deny**. If the rule above accidentally allows it, switch to `simpSubscribeDestMatchers` for the subscription allowlist and keep the MESSAGE deny fallback.

Also test `SUBSCRIBE /app/orders.lookup`; a rule allowing SEND to an application destination must never open subscriptions there.

## 21. Troubleshooting: Finding the Exact Rejecting Layer

| Symptom | Where to Look | Investigation Hint |
| --- | --- | --- |
| No HTTP 101 | TLS/CSP/Origin/HTTP auth/proxy | Origin header, Cookie, `connect-src`, Upgrade |
| HTTP 101 yet no CONNECTED | CONNECT CSRF, principal, token-auth interceptor | Native CONNECT headers, security logs |
| CONNECTED yet SEND `/app/**` denied | `SimpMessageType.MESSAGE`, destination/role | Check matcher order/authorities |
| CONNECTED yet SUBSCRIBE `/topic/admin` denied | `SUBSCRIBE` rule | Check role and destination policy |
| USER SENDs `/topic/admin` and broker broadcasts | Overly broad destination-only matcher | Block client MESSAGE to broker |
| User sees another order's data | Missing object ACL or topic/subscription policy | Test owner/tenant, outbound routing |
| Client self-declares `login:admin` without privilege elevation | Not default authentication | HTTP principal or verified CONNECT bearer |
| CSRF token on HTTP GET yet CONNECT rejected | Token missing from native CONNECT | Use `connectHeaders` |
| Wrong HTTP token endpoint CORS | REST/XHR CORS | Separate config for `/api/csrf` |
| SockJS XHR POST 403 before CONNECT | HTTP CSRF/Origin/CORS/proxy | Check transport paths |
| Native WebSocket from unfamiliar origin opens | WebSocket Origin allowlist too broad | Tighten `setAllowedOrigins` |
| Role changes, old subscription keeps getting data | Missing lifecycle and revalidation | Revoke subscription/connection, check at publish |
| Server broadcasts secret to public topic | Outbound routing/data leak | Fix publisher; inbound rules aren't enough |
| Null principal in message handler | Anonymous HTTP handshake or buggy token CONNECT interceptor | Check session/auth and interceptor order |
| `@Async` loses principal | SecurityContext not propagated | Propagate principal/context safely |
| `simpDestMatchers` unintentionally opens SUBSCRIBE | Matcher doesn't constrain type | Put `simpSubscribeDestMatchers("/app/**").denyAll()` earlier |
| Bad destination path slips past ACL | Overly broad parse/pattern | Anchor regex; test malformed/encoded paths |
| Multiple server nodes route messages to wrong user | Inconsistent broker routing/user registry | Check cluster, session affinity |
| Outbound still received after logout | Main token/session checked only at CONNECT | Revalidate/close old sockets |
| Native WebFlux lacks CONNECT/SUBSCRIBE matchers | Misused Servlet STOMP API | Build per-message security for Reactive |

### 21.1. Quick Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Client reports realtime error"] --> B{"Did HTTP handshake succeed?"}
    B -- "No" --> C["HTTP auth, Origin, Cookie, CSP, TLS, Gateway"]
    B -- "Yes" --> D{"Received STOMP CONNECTED?"}
    D -- "No" --> E["CONNECT CSRF, principal, token verifier"]
    D -- "Yes" --> F{"Which frame was rejected?"}
    F -- "SEND" --> G["MESSAGE matcher, role, service object ACL"]
    F -- "SUBSCRIBE" --> H["SUBSCRIBE matcher, object/tenant ACL"]
    F -- "No, yet wrong data" --> I["Publisher/outbound routing, lifecycle/revocation"]
~~~

Never fix SEND or SUBSCRIBE errors by turning off CONNECT CSRF. Never fix CONNECT errors by opening all broker destinations. Pinpoint the exact stage and rejecting source.

## 22. Implementation and Security Review Checklist

- [ ] Distinguished HTTP `GET /ws` from STOMP `CONNECT`, `SEND`, `SUBSCRIBE`.
- [ ] HTTP handshake has matching authentication and a narrow WebSocket Origin allowlist.
- [ ] STOMP CONNECT carries a valid CSRF token when required by `@EnableWebSocketSecurity`.
- [ ] If bearer at CONNECT, verifier and `setUser(Authentication)` run before message authorization with an explicit CSRF strategy.
- [ ] Never trust client-declared STOMP `login`/`passcode`, `userId`/`role`/`tenantId`.
- [ ] `AuthorizationManager<Message<?>>` has separate rules for MESSAGE/SEND and SUBSCRIBE.
- [ ] Do not confuse `StompCommand.SEND` with `SimpMessageType.MESSAGE`.
- [ ] `nullDestMatcher` defines principal policy for control messages; never treat it as the entirety of CONNECT CSRF.
- [ ] `simpSubscribeDestMatchers("/app/**").denyAll()` precedes destination-only SEND allows where needed.
- [ ] No broad `/topic/**` matcher covering both SEND and SUBSCRIBE.
- [ ] Application SEND commands have proper role/scope and payload validation.
- [ ] Clients never SEND directly to server-controlled broker destinations.
- [ ] Private subscriptions enforce object/tenant ACLs, not merely `authenticated()`.
- [ ] Services check principal against order/room/tenant IDs before processing.
- [ ] User destinations and `convertAndSendToUser` route to the right principal/session, including multi-tab.
- [ ] Server never publishes private data to public topics or wrong tenants.
- [ ] Role/membership/logout/token expiry have close/revalidate and subscription cancellation mechanisms.
- [ ] SockJS HTTP fallbacks, if used, have matching HTTP CORS/CSRF paths.
- [ ] HTTP CSRF and STOMP CONNECT CSRF are never globally disabled due to one transport error.
- [ ] Browser CSP `connect-src`, TLS/WSS, HSTS, and HTTP firewall are configured per responsibility.
- [ ] Rate limits, message size/subscription count quotas, and idle timeouts are in place.
- [ ] Logs/audits redact cookies, bearer tokens, CSRF tokens, and sensitive payloads.
- [ ] Integration tests verify valid CONNECT combined with unauthorized SEND/SUBSCRIBE.
- [ ] Negative tests assert **no data leaks and no side effects**.
- [ ] Native WebFlux has its own per-message authentication/authorization without assuming Servlet annotations work.

## 23. Applied Questions and Solutions

**Scenario 1 — What Does CONNECTED Mean?** Alice receives STOMP CONNECTED. Is she authorized to listen to `/topic/admin`?

**Answer:** Not yet. CONNECT only allows the STOMP session to exist. SUBSCRIBE `/topic/admin` requires ADMIN role or the matching policy.

**Scenario 2 — What Does Spring Call SEND?** Why do security rules use `SimpMessageType.MESSAGE` instead of `SimpMessageType.SEND`?

**Answer:** Spring Messaging maps STOMP SEND to inbound message type MESSAGE. Catch-all deny rules for SEND must match MESSAGE.

**Scenario 3 — Only HTTP SecurityFilterChain.** `GET /ws` requires authenticated. Does that automatically block a client from `SEND /topic/admin`?

**Answer:** No. HTTP filters protect the handshake; message authorization must block SEND to the broker.

**Scenario 4 — Right CSRF Token.** Alice has the right token in CONNECT. Can she read Bob's order 2002?

**Answer:** No. CSRF proves CONNECT conditions, not object access rights. Service/subscription ACLs must reject it.

**Scenario 5 — Destination-Only Matcher.** Rule `simpDestMatchers("/topic/**").authenticated()` sits ahead of MESSAGE deny. What is the risk?

**Answer:** A MESSAGE from STOMP SEND to a broker topic can match the broad rule and be permitted. Use subscription-specific matchers and deny direct broker SEND.

**Scenario 6 — Rule for /app.** Does `simpDestMatchers("/app/orders.lookup").hasRole("USER")` guarantee clients cannot SUBSCRIBE to `/app/orders.lookup`?

**Answer:** No, if the destination matcher does not constrain type. Put `simpSubscribeDestMatchers("/app/**").denyAll()` beforehand and test.

**Scenario 7 — Authenticated Private Topic.** Any logged-in user can SUBSCRIBE `/topic/orders/*`. Is this safe?

**Answer:** No, if each topic holds private data. Verify the principal has permission for that exact order/tenant at SUBSCRIBE and/or before publishing.

**Scenario 8 — User Destination.** Server calls `convertAndSendToUser("alice", "/queue/order-results", data)`. Does that automatically verify `data` belongs to Alice?

**Answer:** No. That method handles routing; the service must check business ACLs before sending.

**Scenario 9 — Cross-Origin Browser.** REST CORS allows the app, yet WebSocket is blocked. Should only REST `CorsFilter` be edited?

**Answer:** No. Native WebSocket Origin policy lives at the WebSocket handshake; inspect `setAllowedOrigins` and HTTP auth/cookies.

**Scenario 10 — HTTP 101 Then STOMP ERROR.** A client calls CONNECT missing CSRF and gets ERROR; was SEND rejected?

**Answer:** It never reached SEND. That is a CONNECT/CSRF/principal issue and must be tested separately.

**Scenario 11 — Token Only in STOMP CONNECT.** HTTP `/ws` mandates authenticated yet the client has no cookie/HTTP bearer. Why HTTP 401 before CONNECT?

**Answer:** HTTP auth runs before messaging. Choose either session inheritance or a narrow handshake + verified CONNECT token with an explicit CSRF policy.

**Scenario 12 — Username in Payload.** Alice sends `{"username":"bob"}` to issue commands/receive messages as Bob. Can the server switch principals?

**Answer:** No. Principals come from verified authentication, never arbitrary payload/native headers.

**Scenario 13 — Sending Fake Notification.** A client does `SEND /topic/public` and the broker publishes it. Which layer is missing?

**Answer:** Message authorization for MESSAGE/SEND to broker destinations. Block direct publishing and route clients through `/app/**` handlers/services.

**Scenario 14 — Role Revoked.** Alice previously subscribed to a private order, then loses permission yet keeps receiving messages. Is CONNECT CSRF wrong?

**Answer:** No. That is lifecycle/subscription/outbound authorization. Revalidate or revoke subscriptions/connections.

**Scenario 15 — SUBSCRIBE Gets No ERROR and No Messages.** Is that enough to prove the deny policy works?

**Answer:** Not yet. Test with an actual protected message broadcast to confirm the unauthorized client receives nothing, while checking broker/subscription state appropriately.

**Scenario 16 — SockJS XHR POST 403.** Native WebSocket works yet SockJS XHR POST is rejected. Is the bug definitely in message SUBSCRIBE?

**Answer:** No. HTTP CSRF/CORS/transport auth can block before CONNECT. Inspect the exact request and security layer.

**Scenario 17 — Native WebFlux.** App has only a `WebSocketHandler` receiving JSON `{"action":"subscribe"}`. Does `simpSubscribeDestMatchers` run automatically?

**Answer:** No. That is not Spring Servlet's STOMP inbound pipeline. Reactive handlers/services must authorize each action/object themselves.

**Scenario 18 — Test Denies Yet Side Effect Occurs.** Alice's SEND returns ERROR after Bob's order was updated. Does the test pass?

**Answer:** No. Authorization must prevent unauthorized side effects, not merely emit an error message.

**Scenario 19 — Public Topic.** Should `permitAll()` be opened on `/topic/public` in a system requiring authentication at HTTP handshake/CONNECT?

**Answer:** Only when the design genuinely serves anonymous users and CONNECT/CSRF/auth layers share a consistent policy. `permitAll()` on SUBSCRIBE does not bypass earlier requirements.

**Scenario 20 — Tenant Authorization.** Alice in tenant A uses role USER to subscribe to tenant B's `/topic/orders/3003`. Is role USER enough?

**Answer:** No. Dynamic ACLs must verify tenant/ownership for order 3003, blocking cross-tenant subscriptions and outbound leaks.

---

**Remember:** **CONNECT, SEND, and SUBSCRIBE are three separate security decisions**. CONNECT determines whether the STOMP session has sufficient authentication/CSRF to join. SEND checks **which command types and destinations** the client may send to, after which services verify permissions on real resources. SUBSCRIBE checks **which topics/user destinations** the client may listen to, including object/tenant ACLs when needed. Use `@EnableWebSocketSecurity` and `AuthorizationManager<Message<?>>` with type-accurate, properly ordered, **deny-by-default** matchers; forbid direct client SENDs to the broker, never open wildcard subscriptions holding private data, and never treat inbound policies as outbound/lifecycle guarantees. With SockJS, separate HTTP transport security from STOMP security; with native WebFlux, implement equivalent principles directly for your actual protocol.
