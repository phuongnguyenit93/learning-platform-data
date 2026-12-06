# Integrating `@EnableRSocketSecurity` and `PayloadSocketAcceptorInterceptor`

Spring Security provides a security layer for RSocket interactions. `@EnableRSocketSecurity` enables the RSocket security infrastructure; `RSocketSecurity` is the DSL for configuring authentication and authorization; `PayloadSocketAcceptorInterceptor` applies those rules to the server's connection acceptance and payload flow.

A critical integration point is that the interceptor must be attached to the RSocket server's `SocketAcceptor`. Merely declaring a `PayloadSocketAcceptorInterceptor` bean is insufficient if the server does not use that interceptor. When registered properly, the server can authenticate credentials in authentication metadata and check route access permissions before dispatching requests to Spring handlers.

## 1. RSocket Security Components

| Component | Role |
|---|---|
| `@EnableRSocketSecurity` | Enables Spring Security configuration for RSocket and provides the components needed to build the security interceptor. |
| `RSocketSecurity` | DSL for declaring authentication mechanisms and authorization rules for SETUP, routes, and payloads. |
| `PayloadSocketAcceptorInterceptor` | Intercepts socket/payload acceptance to enforce authentication and authorization. |
| `ReactiveAuthenticationManager` | Authenticates credentials reactively and returns an `Authentication`. |
| `RSocketRequester` | Client-side builder that creates requests and attaches authentication metadata to SETUP or payloads per configuration. |
| `@MessageMapping` | Business handler invoked after a request passes security checks. |

Server-side processing flow:

```text
RSocket client
     |
     | SETUP / REQUEST + authentication metadata
     v
RSocket server SocketAcceptor
     |
     v
PayloadSocketAcceptorInterceptor
     |
     +--> Authentication: verify credentials/token
     |
     +--> Authorization: check setup, route, and permissions
     |
     v
Spring RSocketMessageHandler
     |
     v
@MessageMapping handler
```

Authentication determines who the caller is. Authorization decides which interactions that caller is permitted to perform. These two steps are related, but neither replaces the other.

## 2. Adding Dependencies

The application needs the Spring Security RSocket module compatible with the Spring Security version in use. With Gradle and Spring Boot dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.security:spring-security-rsocket")
}
```

With Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-rsocket</artifactId>
    </dependency>
</dependencies>
```

Let the Spring Boot BOM manage versions so Spring Framework and Spring Security modules remain compatible. Do not mix a `spring-security-rsocket` version from a different line than the rest of the security modules.

## 3. Enabling RSocket Security

Place `@EnableRSocketSecurity` on a Spring configuration class:

```java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {
}
```

This annotation activates the security infrastructure for RSocket. By itself, the annotation neither defines which routes are accessible nor attaches the interceptor to the server. The application must declare a `PayloadSocketAcceptorInterceptor` from `RSocketSecurity` and register the interceptor with the RSocket server.

## 4. Creating PayloadSocketAcceptorInterceptor with RSocketSecurity

A common configuration allows SETUP so clients can establish connections, then requires authentication for business routes:

```java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .authorizePayload(authorize -> authorize
                .setup().permitAll()
                .route("orders.read").hasRole("USER")
                .route("orders.write").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .simpleAuthentication(Customizer.withDefaults());

        return rsocket.build();
    }
}
```

In this configuration:

- `setup().permitAll()` allows the SETUP frame to complete connection establishment. This rule only applies to SETUP; it does not make business requests public.
- `route("orders.read").hasRole("USER")` requires the caller to hold `ROLE_USER` when calling the order-read route.
- `route("orders.write").hasRole("ADMIN")` requires `ROLE_ADMIN` for the write route.
- `anyRequest().authenticated()` requires authentication for remaining payloads/requests.
- `simpleAuthentication(...)` enables decoding username/password authentication metadata.
- `rsocket.build()` constructs the `PayloadSocketAcceptorInterceptor` carrying the configured rules.

Matchers are evaluated in declaration order. Place specific rules before general rules so a broad matcher does not shadow a specific rule. For deny-by-default systems, use `.anyRequest().denyAll()` and explicitly open only permitted routes.

## 5. Distinguishing SETUP Authorization and Request Authorization

RSocket uses a `SETUP` frame to initialize a connection, followed by requests such as request-response, request-stream, fire-and-forget, or request-channel. Spring Security lets you define separate rules for both stages:

| Matcher | Scope | Example |
|---|---|---|
| `setup()` | Connection setup frame | Allow clients to open connections, or require SETUP to be authenticated. |
| `route("...")` | Requests with routing metadata matching the route | Only role USER can invoke `orders.read`. |
| `anyRequest()` | Requests not matching preceding matchers | Require authenticated or deny by default. |

`setup().permitAll()` is commonly used when an application wants transport connections to be created first while all business routes still require authentication. If policy mandates that an identity must be present immediately upon connection establishment, consider `.setup().authenticated()` and ensure clients send authentication metadata in SETUP.

Do not confuse `setup().permitAll()` with disabling all of RSocket Security. Subsequent requests still pass through authorization matchers.

## 6. Providing ReactiveAuthenticationManager

Authentication metadata is just credential data sent over the protocol. The server still needs a mechanism to verify credentials. For username/password, you can use `ReactiveUserDetailsService` and `UserDetailsRepositoryReactiveAuthenticationManager`:

```java
@Configuration
public class AuthenticationConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    ReactiveUserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails user = User.withUsername("alice")
            .password(encoder.encode("change-this-password"))
            .roles("USER")
            .build();

        UserDetails admin = User.withUsername("ops")
            .password(encoder.encode("change-this-admin-password"))
            .roles("USER", "ADMIN")
            .build();

        return new MapReactiveUserDetailsService(user, admin);
    }

    @Bean
    ReactiveAuthenticationManager authenticationManager(
            ReactiveUserDetailsService users,
            PasswordEncoder encoder) {

        UserDetailsRepositoryReactiveAuthenticationManager manager =
            new UserDetailsRepositoryReactiveAuthenticationManager(users);
        manager.setPasswordEncoder(encoder);
        return manager;
    }
}
```

This is an in-memory user store for demonstration. In production, replace it with an appropriate user store, store passwords hashed via a password encoder, manage rotation, and never hardcode passwords in source code. `ReactiveAuthenticationManager` can be replaced by token authentication or the system's identity provider.

## 7. Sending Username/Password Authentication Metadata from the Client

With simple authentication, the client sends `UsernamePasswordMetadata` in SETUP metadata. The standard RSocket authentication MIME type is `message/x.rsocket.authentication.v0`.

```java
MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

RSocketRequester requester = RSocketRequester.builder()
    .setupMetadata(
        new UsernamePasswordMetadata("alice", "change-this-password"),
        authenticationMimeType)
    .tcp("localhost", 7000);
```

`setupMetadata(...)` attaches credentials to the SETUP frame. The server decodes the metadata via the simple authentication mechanism, and the resulting security context can be used when checking requests per configured policy.

The MIME type and metadata structure must match the authentication decoder on the server. Do not pack username/password into arbitrary JSON expecting simple authentication to parse it automatically; use the metadata types and codecs supported by Spring Security.

Credentials in the example are strictly for local/test environments. Over untrusted networks, protect the transport with TLS and manage credentials as secrets. Never log username/password metadata or tokens.

## 8. Registering the Interceptor with the RSocket Server

`PayloadSocketAcceptorInterceptor` must be installed into the socket acceptor pipeline. For a Spring Boot RSocket server, `RSocketServerCustomizer` can be used:

```java
@Configuration
public class RSocketServerSecurityIntegration {

    @Bean
    RSocketServerCustomizer securitySocketAcceptor(
            PayloadSocketAcceptorInterceptor interceptor) {

        return server -> server.interceptors(registry ->
            registry.forSocketAcceptor(interceptor));
    }
}
```

`RSocketServerCustomizer` customizes the server created by Spring Boot. `forSocketAcceptor(interceptor)` registers the interceptor at the acceptor boundary where connections and requests are accepted. When the server binds its transport, connections flow through this interceptor.

If the application builds an RSocket server manually instead of using Boot auto-configuration, attach the interceptor to the builder before binding:

```java
RSocketServer server = RSocketServer.create(socketAcceptor)
    .interceptors(registry -> registry.forSocketAcceptor(interceptor));

server.bind(TcpServerTransport.create("0.0.0.0", 7000));
```

Package names and builder overloads may vary by RSocket Java/Spring Boot version. Use `RSocketServerCustomizer` when integrating with a Boot-managed server; for self-managed servers, check the API of the dependencies in use and ensure the interceptor is in the `SocketAcceptor` chain.

A key configuration check: verify both that the `PayloadSocketAcceptorInterceptor` bean is created and that the running server actually receives it. A bean present in the `ApplicationContext` but not registered on the server will not protect incoming requests.

## 9. Handlers Protected by Route Authorization

Once the interceptor is installed, Spring handlers are declared as usual:

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.read")
    public Mono<OrderSummary> read(@Payload OrderQuery query) {
        return orderService.read(query.orderId());
    }

    @MessageMapping("orders.write")
    public Mono<OrderReceipt> write(@Payload CreateOrder command) {
        return orderService.create(command);
    }
}
```

The security interceptor checks routes and authentication before requests reach the handler. Clients cannot self-grant roles by adding a header or route segment; authorities must come from the server-verified `Authentication`.

If a handler needs to know the caller to enforce resource-level rules, it can accept `Principal` or `Authentication` via the appropriate Spring argument resolvers:

```java
@MessageMapping("orders.read")
public Mono<OrderSummary> read(
        @Payload OrderQuery query,
        Principal principal) {

    return orderService.readForUser(query.orderId(), principal.getName());
}
```

Route authorization answers whether the caller can invoke that category of operation. Per-order or per-tenant permission checks still belong in the service or a resource-level authorization manager.

## 10. Route-Based Permissions and Deny-by-Default

A clear policy declares specific routes first and defines explicit behavior for unknown routes:

```java
rsocket.authorizePayload(authorize -> authorize
    .setup().permitAll()
    .route("orders.read").hasAnyRole("USER", "ADMIN")
    .route("orders.write").hasRole("ADMIN")
    .route("telemetry.subscribe").hasAuthority("SCOPE_telemetry.read")
    .anyRequest().denyAll()
);
```

In this example:

- `USER` and `ADMIN` can read orders.
- Only `ADMIN` can create or update orders.
- Callers must have authority `SCOPE_telemetry.read` to subscribe to telemetry.
- Undeclared routes are denied.

`hasRole("ADMIN")` typically checks authority `ROLE_ADMIN`; `hasAuthority(...)` matches the exact authority name. Ensure the authentication provider supplies authorities in the expected format. Do not confuse roles with route names or client-supplied metadata.

## 11. Authentication Metadata in SETUP vs. Per Request

RSocket can carry metadata in the SETUP frame and in each request's payload. These two locations have different lifecycles:

| Location | Scope | Example Usage |
|---|---|---|
| SETUP metadata | When establishing a connection | Authenticate the connection identity via username/password or token. |
| Request metadata | Per interaction | Send credentials/tokens or context checked per request, if supported by the security configuration. |

When using `setupMetadata(...)`, credentials bind to connection establishment. If the application needs per-request re-authentication or supports token changes while a connection stays open, explicitly design credential placement and configure decoders/authorization accordingly. Do not assume tokens sent in SETUP refresh automatically upon expiration.

For JWT, Spring Security supports configuring JWT authentication for RSocket via an appropriate decoder. Configure `ReactiveJwtDecoder`, validate issuer/audience/expiry, and use the proper bearer authentication metadata format. Do not swap a JWT decoder for a simple username/password decoder or parse tokens manually in handlers.

## 12. Security Context and Reactive Execution

Reactive Spring Security stores `SecurityContext` in Reactor Context rather than relying on `ThreadLocal` as in traditional synchronous processing. Therefore, never assume an RSocket request always executes on the same thread.

In reactive pipelines, preserve context using standard Reactor operators and avoid jumping onto arbitrary callbacks/threads without propagating the required context. Spring Security integrates with the reactive chain so authorization steps and principal lookups operate per subscription.

If spawning tasks outside the pipeline—such as calling `subscribe()` manually or offloading work to a separate executor—carefully consider how the security context is propagated and avoid copying the full `Authentication` uncontrollably. Prefer composing `Mono`/`Flux` and returning publishers to the framework.

## 13. Testing Authentication and Authorization

Tests must verify both permitted and denied scenarios:

1. A client without credentials calling a protected route is rejected.
2. Invalid credentials fail to create an authenticated principal.
3. A user with role `USER` calls `orders.read` successfully.
4. A user with role `USER` calling `orders.write` is rejected.
5. An `ADMIN` calls `orders.write` successfully.
6. Undeclared routes are rejected when the policy uses `anyRequest().denyAll()`.
7. SETUP is permitted, yet business requests still pass through authorization matchers.
8. Missing, wrong-MIME-type, or malformed metadata is treated as an authentication error rather than unintentionally falling back to anonymous access.
9. Verify the interceptor is genuinely attached to the running server.

Example testing request-response from an authenticated client:

```java
StepVerifier.create(
        requester.route("orders.read")
            .data(new OrderQuery(orderId))
            .retrieveMono(OrderSummary.class))
    .expectNextMatches(summary -> summary.orderId().equals(orderId))
    .verifyComplete();
```

To test an unauthorized user, build a requester with `USER` credentials and call `orders.write`; verify the publisher terminates with the appropriate authorization error. Do not only check status inside the handler because a rejected request may never reach the handler.

## 14. Observing and Handling Security Errors

Authentication and authorization errors should be observed on the server using controlled logs/metrics. Record the route, correlation ID, error category, and verified identity if policy allows; never log passwords, bearer tokens, or raw authentication metadata.

Common failure categories:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| All requests are rejected | Interceptor improperly attached, auth manager failing, or overly broad matcher. | Check server customizer, actual route, auth manager, and security logs. |
| SETUP succeeds but routes are rejected | Setup permitted, yet request lacks a valid principal/credentials or misses authority. | Check authentication metadata placement and authorities. |
| Client sends credentials but server does not authenticate | Mismatched MIME type or metadata encoding. | Check `MESSAGE_RSOCKET_AUTHENTICATION` and metadata decoders. |
| User authenticates but cannot call route | Role/authority mismatch against policy or route matcher. | Check `ROLE_` prefix, authorities, and route string. |
| Handler still runs despite thinking security is enabled | Interceptor bean not attached to the live `SocketAcceptor`. | Verify `RSocketServerCustomizer` or builder interceptor chain. |
| Requests fail after token rotation | Connection holds stale authentication context or token expired. | Design explicit refresh/reconnect or per-request authentication. |

Never return internal authentication provider details to the client. Clients only need to know a request is unauthenticated or unauthorized; server logs can retain filtered details for investigation.

## 15. Common Integration Mistakes

| Mistake | Why Is It Wrong? | Resolution |
|---|---|---|
| Adding only `@EnableRSocketSecurity` | The annotation enables infrastructure without defining a policy or guaranteeing interceptor registration. | Build `PayloadSocketAcceptorInterceptor` from `RSocketSecurity` and attach it to the server. |
| Creating the interceptor bean without registering it on the server | Requests may bypass the security chain. | Use `RSocketServerCustomizer` or configure interceptors on the server builder. |
| Permitting SETUP and assuming all requests are public | SETUP and requests have separate matchers. | Declare explicit route authorization and fallback rules. |
| Using `anyRequest().authenticated()` when intending deny-by-default | Every undeclared route remains open to authenticated users. | Use `anyRequest().denyAll()` and explicitly permit required routes. |
| Sending username/password with an arbitrary MIME type | Simple authentication decoder cannot recognize the metadata. | Use the standard authentication MIME type and matching metadata class. |
| Treating client-sent metadata as roles/authorities | Clients can spoof values. | Authorities must come from a trusted authentication provider. |
| Checking permissions only by route | Users with route permission may access another tenant's resources. | Check resource permissions in the service/domain layer. |
| Logging raw credentials or tokens | Secrets leak into logs/traces. | Redact sensitive metadata and enforce TLS. |
| Calling `subscribe()` manually inside handlers | Security context and cancellation can detach from the reactive request. | Compose and return `Mono`/`Flux` to the framework. |

## 16. Implementation Checklist

Before deploying RSocket Security to production, verify:

- `spring-security-rsocket` dependency matches the Spring Security version line.
- `@EnableRSocketSecurity` is placed on a Spring configuration class.
- `ReactiveAuthenticationManager` and credential/token verifiers are configured.
- `PayloadSocketAcceptorInterceptor` is created via `RSocketSecurity`.
- The interceptor is registered in the running server's `SocketAcceptor` pipeline.
- SETUP matchers and route matchers accurately reflect policy.
- A clear fallback exists, preferring deny-by-default for undeclared routes.
- Clients send authentication metadata using the right MIME type and placement.
- TLS is enabled whenever credentials/tokens traverse untrusted networks.
- Tests cover authenticated, unauthenticated, forbidden, and unknown-route cases.
- Logs/metrics contain no raw passwords, bearer tokens, or authentication payloads.
- Business-layer authorization checks permissions on specific target resources.

## References

- [Spring Security Reference — RSocket](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html) — `@EnableRSocketSecurity`, authorization, and authentication for RSocket.
- [Spring Security Javadoc — RSocketSecurity](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/config/annotation/rsocket/RSocketSecurity.html) — RSocket security configuration DSL.
- [Spring Security Javadoc — PayloadSocketAcceptorInterceptor](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/rsocket/core/PayloadSocketAcceptorInterceptor.html) — interceptor protecting `SocketAcceptor`.
- [Spring Boot Reference — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html) — RSocket server configuration in Spring Boot.
- [RSocket Protocol](https://rsocket.io/about/protocol/) — SETUP, authentication metadata, and interaction models.

## Conclusion

`@EnableRSocketSecurity` enables the RSocket security infrastructure; `RSocketSecurity` describes authentication and authorization; `PayloadSocketAcceptorInterceptor` enforces rules on the incoming request path. Applications must build the interceptor via `rsocket.build()` and attach it to the server's `SocketAcceptor` pipeline, such as via `RSocketServerCustomizer` in Spring Boot. Configure authentication metadata and `ReactiveAuthenticationManager`, separate SETUP permissions from route permissions, establish safe fallbacks, and test both authenticated and forbidden requests. When properly integrated, Spring handlers only receive interactions that have cleared both authentication and authorization.