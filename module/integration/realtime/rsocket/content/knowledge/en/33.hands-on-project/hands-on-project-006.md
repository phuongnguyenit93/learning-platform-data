# Hands-On: Securing Services with JWT and Route-Based Authorization

In this hands-on lab, you build a Spring Boot RSocket service that authenticates clients using JSON Web Tokens (JWTs) issued by a trusted Identity Provider (IdP) and enforces per-route authorization. Clients can read orders when their token has the `orders.read` scope, but can create orders only when it also includes the `orders.write` scope.

You will implement an end-to-end security flow: the IdP issues an access token, the client sends the bearer token in RSocket authentication metadata, the server verifies the signature and claims, Spring Security builds an `Authentication`, and the authorization matcher decides whether the request may reach the `@MessageMapping` handler.

## 1. Learning Outcomes

Once completed, the application exposes two routes:

| Route | Required Scope | Behavior |
|---|---|---|
| `orders.read` | `orders.read` | Reads order details. |
| `orders.write` | `orders.write` | Creates a new order. |
| Other routes | Not granted by default | Denied. |

Cases to verify:

- A valid token with `orders.read` can invoke `orders.read`.
- A token with only `orders.read` cannot invoke `orders.write`.
- A token with both scopes can invoke both routes.
- Tokens with an invalid signature, expired timestamp, wrong issuer, or wrong audience fail authentication.
- Requests without a token or targeting an unauthorized route are rejected.

The lab scope uses one identity per RSocket connection and sends the JWT in `SETUP` metadata. An extension section at the end explains how to authenticate per request when multiple users share a single connection.

## 2. Architecture and Processing Flow

```text
Client application                  Identity Provider
       |                                   |
       |---- OAuth/OIDC token request ---->|
       |<----------- signed JWT -----------|
       |
       | RSocket SETUP + Bearer auth metadata
       v
Spring Boot RSocket server
       |
       v
PayloadSocketAcceptorInterceptor
       |
       +--> ReactiveJwtDecoder
       |      - verify signature/JWK
       |      - validate issuer, exp, nbf, audience
       |
       +--> Authentication + authorities
       |
       +--> route authorization
       |      - orders.read  -> SCOPE_orders.read
       |      - orders.write -> SCOPE_orders.write
       |
       v
@MessageMapping handler
```

A JWT is an access token issued and signed by an IdP. The RSocket server acts as a resource server: it verifies the token using the issuer's public keys/JWK and uses the verified claims to build authorities. The server never trusts scopes or roles self-asserted by the client in payloads.

## 3. Environment Preparation

You need:

- A JDK compatible with your project's Spring Boot version.
- Spring Boot with RSocket server support.
- An IdP supporting OAuth 2.0/OIDC and issuing JWT access tokens.
- A client capable of calling RSocket over TCP or WebSocket.
- An issuer URI, audience, and two scopes (`orders.read`, `orders.write`) configured at the IdP.

Create a resource/API in the IdP with audience `rsocket-api`. Configure the client or user to be allowed the following scopes:

| Scope | Meaning |
|---|---|
| `orders.read` | Permitted to read orders. |
| `orders.write` | Permitted to create/update orders. |

A suitable JWT access token conceptually contains these claims:

```json
{
  "iss": "https://identity.example/realms/rsocket-lab",
  "sub": "alice",
  "aud": ["rsocket-api"],
  "scope": "orders.read orders.write",
  "iat": 1900000000,
  "exp": 1900000300
}
```

This is an illustrative payload only, not a real token usable for authentication. The IdP must sign the token with a trusted key; the server validates signatures and claims using the issuer's metadata/JWK.

Provide configuration values via environment variables:

```text
JWT_ISSUER_URI=https://identity.example/realms/rsocket-lab
JWT_AUDIENCE=rsocket-api
```

Never hardcode client secrets, private signing keys, or access tokens in source code, committed configuration files, or logs.

## 4. Creating the Project and Adding Dependencies

Create a Spring Boot application with RSocket server and Spring Security. With Spring Boot 3.x, Gradle dependencies can be declared as follows:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-rsocket")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.security:spring-security-rsocket")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

If using Maven, add the equivalent dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rsocket</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-rsocket</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Let the Spring Boot BOM manage library versions. Do not mix incompatible major versions of Spring Security, Spring Framework, Reactor, and RSocket Java. With Spring Boot 4, the OAuth2 Resource Server starter is named `spring-boot-starter-security-oauth2-resource-server`; use the exact coordinates matching your project's major version.

## 5. Configuring the RSocket Server and JWT Issuer

Create `src/main/resources/application.yml`:

```yaml
spring:
  rsocket:
    server:
      port: 7000

app:
  security:
    jwt:
      issuer-uri: ${JWT_ISSUER_URI}
      audience: ${JWT_AUDIENCE:rsocket-api}
```

This example runs RSocket TCP on port `7000`. If your application needs WebSocket, configure the transport and mapping path per Spring Boot conventions; RSocket authentication and authorization still use the same security interceptor.

## 6. Verifying Signature, Issuer, Expiration, and Audience

Create `JwtDecoderConfiguration.java`:

```java
@Configuration
public class JwtDecoderConfiguration {

    @Bean
    ReactiveJwtDecoder jwtDecoder(
            @Value("${app.security.jwt.issuer-uri}") String issuerUri,
            @Value("${app.security.jwt.audience}") String audience) {

        NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder.withIssuerLocation(issuerUri).build();

        OAuth2TokenValidator<Jwt> issuerAndTimeValidator =
            JwtValidators.createDefaultWithIssuer(issuerUri);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(audience)) {
                return OAuth2TokenValidatorResult.success();
            }

            OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "Required audience is missing",
                null);
            return OAuth2TokenValidatorResult.failure(error);
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            issuerAndTimeValidator,
            audienceValidator));

        return decoder;
    }
}
```

Key imports:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
```

`withIssuerLocation(...)` discovers the issuer configuration/JWK Set URI via OIDC/OAuth metadata and verifies token signatures against trusted keys. `JwtValidators.createDefaultWithIssuer(...)` checks the issuer and default timestamp claims such as `exp`/`nbf`. The additional validator verifies that `aud` contains `rsocket-api` so tokens issued for other APIs cannot be misused against this RSocket service.

If your system relies on Spring Boot's default configuration without a custom audience validator, you can declare a `ReactiveJwtDecoder` via `ReactiveJwtDecoders.fromIssuerLocation(issuerUri)`. For production APIs, always enforce the expected audience explicitly.

## 7. Enabling RSocket Security and Route Authorization

Create `RSocketSecurityConfiguration.java`:

```java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .authorizePayload(authorize -> authorize
                .setup().authenticated()
                .route("orders.read")
                    .hasAuthority("SCOPE_orders.read")
                .route("orders.write")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
                .anyExchange().denyAll()
            )
            .jwt(Customizer.withDefaults());

        return rsocket.build();
    }
}
```

Key imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.rsocket.EnableRSocketSecurity;
import org.springframework.security.config.annotation.rsocket.RSocketSecurity;
import org.springframework.security.rsocket.core.PayloadSocketAcceptorInterceptor;
import org.springframework.security.config.Customizer;
```

Meaning of each rule:

1. `.setup().authenticated()` requires the connection to be authenticated during SETUP. The client must send a valid bearer token in SETUP authentication metadata.
2. `.route("orders.read").hasAuthority("SCOPE_orders.read")` allows only principals holding the read scope.
3. `.route("orders.write").hasAuthority("SCOPE_orders.write")` allows only principals holding the write scope.
4. `.anyRequest().denyAll()` denies requests that have routing metadata but match no explicit rule.
5. `.anyExchange().denyAll()` denies exchanges/payloads that do not match earlier rules, including those without routing metadata.
6. `.jwt(Customizer.withDefaults())` enables the JWT bearer authentication metadata converter and uses the `ReactiveJwtDecoder` bean to validate tokens.

Spring Security evaluates rules in declaration order; specific rules must precede catch-all rules. By default, the JWT authority converter maps scopes to authorities prefixed with `SCOPE_`. Thus, scope `orders.read` becomes `SCOPE_orders.read`.

### Spring Boot Auto-Registering the Security Interceptor

When using the proper Spring Boot RSocket and Spring Security RSocket dependencies, auto-configuration registers the security interceptor with the RSocket server. If you construct a server manually or bypass Boot auto-configuration, attach `SecuritySocketAcceptorInterceptor` to the `SocketAcceptor` pipeline according to your version's API. Declaring the configuration bean without wiring it into the server leaves requests unprotected by the security chain.

For customized Spring Boot servers, the standard integration approach is registering the Spring Security interceptor via `RSocketServerCustomizer`:

```java
@Bean
RSocketServerCustomizer springSecurityRSocketSecurity(
        SecuritySocketAcceptorInterceptor interceptor) {
    return server -> server.interceptors(registry ->
        registry.forSocketAcceptor(interceptor));
}
```

Do not add this customizer if auto-configuration has already registered the interceptor on the active server; avoid double registration. For manually managed server builders outside Boot, attach the same interceptor to `SocketAcceptor` before binding the transport.

Imports for the customizer example:

```java
import org.springframework.boot.rsocket.server.RSocketServerCustomizer;
import org.springframework.security.rsocket.core.SecuritySocketAcceptorInterceptor;
```

## 8. Creating DTOs for the Two Operations

Create simple records:

```java
public record OrderQuery(String orderId) {}

public record CreateOrder(String customerId, BigDecimal amount) {}

public record OrderView(
    String orderId,
    String customerId,
    BigDecimal amount,
    String createdBy
) {}
```

`OrderQuery` is the read payload. `CreateOrder` is the order creation payload. `OrderView` is the response returned to the client.

In a real project, add validation for IDs, amounts, currencies, and business limits, and enforce per-resource access control. Route scopes only establish whether a caller may invoke an operation type; they do not prove the caller is authorized to access every order or tenant.

## 9. Creating the RSocket Controller

Create `OrdersRSocketController.java`:

```java
@Controller
public class OrdersRSocketController {

    private final OrderService orderService;

    public OrdersRSocketController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.read")
    public Mono<OrderView> read(
            @Payload OrderQuery query,
            Principal principal) {

        return orderService.find(query.orderId(), principal.getName());
    }

    @MessageMapping("orders.write")
    public Mono<OrderView> create(
            @Payload CreateOrder command,
            Principal principal) {

        return orderService.create(command, principal.getName());
    }
}
```

The handler does not parse JWTs manually. The security interceptor validates bearer metadata and populates the principal in the security context before dispatching to the handler. You can use the authenticated principal to record the actor or enforce domain-level authorization.

An illustrative `OrderService` can return stubbed data in the lab:

```java
@Service
public class OrderService {

    public Mono<OrderView> find(String orderId, String username) {
        return Mono.just(new OrderView(
            orderId, "customer-1", new BigDecimal("125.00"), username));
    }

    public Mono<OrderView> create(CreateOrder command, String username) {
        return Mono.just(new OrderView(
            UUID.randomUUID().toString(),
            command.customerId(),
            command.amount(),
            username));
    }
}
```

This is a minimal service to keep the focus on security. When replacing it with a database, use reactive drivers and never execute blocking I/O directly on the Netty event loop.

## 10. Obtaining a JWT from the Identity Provider

The client needs an access token issued by the IdP for audience `rsocket-api` with the required scopes. For service-to-service workloads, Client Credentials may be used if allowed by the IdP. For user-facing applications, prefer Authorization Code + PKCE according to your OAuth/OIDC policy.

Example command using Client Credentials; exact endpoints and parameters depend on the IdP:

```bash
curl --fail --silent --show-error \
  --user "$CLIENT_ID:$CLIENT_SECRET" \
  --data "grant_type=client_credentials" \
  --data "scope=orders.read" \
  "$TOKEN_ENDPOINT"
```

Use a token with only `orders.read` to test the read route. Fetch another token with `orders.read orders.write` to test both routes. Do not enable the password grant just for the lab unless the IdP requires it; never place client secrets in commands captured in shell history or CI logs.

Inspect issued claims with an appropriate tool during development. Never treat visually decoding a payload as proof of a valid signature; only server-side verification of signature, issuer, audience, and expiration determines token acceptance.

## 11. Sending the JWT in RSocket SETUP Metadata

In the single-user/service-identity-per-connection model, send the token when establishing the connection. Spring Security supports the Bearer Token Authentication Metadata Extension.

```java
MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

BearerTokenMetadata bearerToken = new BearerTokenMetadata(accessToken);

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .setupMetadata(bearerToken, authenticationMimeType)
    .connectTcp("localhost", 7000);
```

Key imports:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import io.rsocket.metadata.WellKnownMimeType;
```

`BearerTokenMetadata` wraps the JWT in the bearer authentication metadata format. The MIME type is `message/x.rsocket.authentication.v0`. The token is authenticated during SETUP; subsequent requests on that connection inherit the authenticated identity.

Never share a requester authenticated with Alice's token for Bob's requests when the server uses SETUP-level authentication. Every request on that connection will carry Alice's security context.

## 12. Calling Protected Routes

Once connected, the client invokes routes normally:

```java
RSocketRequester requester = requesterMono.block();

Mono<OrderView> order = requester
    .route("orders.read")
    .data(new OrderQuery("order-1001"))
    .retrieveMono(OrderView.class);
```

If the token holds the `orders.read` scope, the authorization matcher allows the request. To invoke the write route:

```java
Mono<OrderView> created = requester
    .route("orders.write")
    .data(new CreateOrder("customer-1", new BigDecimal("125.00")))
    .retrieveMono(OrderView.class);
```

If the token holds only `orders.read`, the write request is rejected before `OrderService.create(...)` is invoked. Never rely on the UI hiding a write button; the server must always enforce authorization.

In production code, avoid calling `.block()` on event-loop threads or inside reactive request paths. Blocking here only illustrates the connection boundary in a synchronous client program. If the client is also reactive, compose `Mono<RSocketRequester>` with downstream requests instead of blocking.

## 13. Testing with Various Token Scenarios

Write integration tests using tokens issued by a test IdP or test fixtures signed with a test private key. Never use fake JWTs consisting of three base64 segments without a valid signature to claim authentication works.

Test matrix:

| Token | Route | Expected Outcome |
|---|---|---|
| Valid, scope `orders.read` | `orders.read` | Succeeds. |
| Valid, scope `orders.read` | `orders.write` | Denied. |
| Valid, scope `orders.write` | `orders.write` | Succeeds. |
| Valid, both scopes | Both routes | Succeeds. |
| Missing bearer metadata | SETUP | Connection authentication fails. |
| Invalid signature | SETUP | Token rejected. |
| Expired token | SETUP | Token rejected. |
| Mismatched issuer | SETUP | Token rejected. |
| Audience missing `rsocket-api` | SETUP | Token rejected. |
| Valid token, undeclared route | Other route | Denied by deny-by-default. |

### Route Authorization Test Example

Assuming a helper `connectWithToken(...)` builds a requester using SETUP bearer metadata and a token signed by the test IdP:

```java
@Test
void readScopeCanReadButCannotWrite() {
    RSocketRequester readOnly = connectWithToken(readToken);
    try {
        StepVerifier.create(readOnly
                .route("orders.read")
                .data(new OrderQuery("order-1001"))
                .retrieveMono(OrderView.class))
            .expectNextMatches(order -> order.orderId().equals("order-1001"))
            .verifyComplete();

        StepVerifier.create(readOnly
                .route("orders.write")
                .data(new CreateOrder("customer-1", new BigDecimal("10.00")))
                .retrieveMono(OrderView.class))
            .expectError()
            .verify();
    } finally {
        readOnly.rsocket().dispose();
    }
}
```

The exact exception type observed on the client can vary by RSocket/Spring Security version and the phase at which the server rejects the exchange. In integration tests, assert that the request fails and the service performs no side effects; do not couple tests to internal error message strings.

### Verifying the Handler Does Not Run When Denied

Mock `OrderService` and assert that the write route never invokes the service when the token has only read scope:

```java
verify(orderService, never()).create(any(), anyString());
```

This check is critical: authorization must execute before the handler. Checking only that the client receives an error without verifying the service fails to prove side effects were blocked.

## 14. Authenticating at SETUP or Per Request?

Spring Security RSocket supports authentication at SETUP, per request, or both. The choice depends on how connections are shared.

| Model | How JWT Is Sent | When Appropriate |
|---|---|---|
| One user per connection | Send bearer metadata in SETUP. | Mobile/browser sessions or service connections tied to one identity. |
| Multiple users sharing a connection | Send bearer metadata on each request. | Gateways/downstream services multiplexing requests for many users over one connection. |
| Connection identity + user identity | Credentials in SETUP plus per-request user JWT. | When both the calling application and end user must be authenticated. |

With request-time authentication, the server can allow SETUP without a user token and then verify authentication metadata on each request. Conceptual policy example:

```java
rsocket.authorizePayload(authorize -> authorize
    .setup().permitAll()
    .route("orders.read").hasAuthority("SCOPE_orders.read")
    .route("orders.write").hasAuthority("SCOPE_orders.write")
    .anyRequest().denyAll()
    .anyExchange().denyAll()
).jwt(Customizer.withDefaults());
```

Client attaches the token to each request:

```java
MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

Mono<OrderView> response = requester
    .route("orders.read")
    .metadata(new BearerTokenMetadata(userAccessToken), authenticationMimeType)
    .data(new OrderQuery("order-1001"))
    .retrieveMono(OrderView.class);
```

Do not mix the two models inadvertently. On a shared connection, never cache the first user's principal at connection scope and reuse it for other users. If you need to restrict both the connecting application and individual user permissions, configure two-tier authentication/authorization per Spring Security RSocket documentation.

## 15. JWT Scope, Role, and Authority

Spring Security authorizes based on `GrantedAuthority`. With the default JWT resource server configuration, `scope` or `scp` claims are mapped to authorities prefixed with `SCOPE_`.

| Claim in JWT | Default Authority |
|---|---|
| `scope: "orders.read"` | `SCOPE_orders.read` |
| `scope: "orders.read orders.write"` | `SCOPE_orders.read`, `SCOPE_orders.write` |

`hasAuthority("SCOPE_orders.read")` matches the exact authority string. `hasRole("ADMIN")` typically checks for `ROLE_ADMIN`, so it is not interchangeable with `hasAuthority("SCOPE_orders.read")`.

If the IdP emits custom claims such as `roles: ["ADMIN"]`, configure a converter that maps that claim into the expected authorities. Do not assume Spring automatically understands arbitrary custom claim structures. For this lab, stick to standard scopes to keep configuration clear and testable.

## 16. Handling Token Expiration and Reconnects

JWT access tokens expire. If a token expires while a connection remains open, SETUP-time authentication is not refreshed automatically. Depending on policy and implementation, requests on an already-authenticated session may continue using the prior security context; therefore, SETUP authentication should not be treated as immediate per-request revocation.

When tokens must be validated on every request or permission changes must take effect promptly, use request-time authentication or close/re-authenticate connections by policy. Clients should:

1. Obtain access tokens from an OAuth/OIDC client that securely manages refresh tokens.
2. Establish a new connection with a fresh token when tokens expire or identity changes.
3. Restore subscriptions after authentication succeeds.
4. Never retry infinitely with a rejected or stale token.
5. Never write access tokens into logs, exception messages, or telemetry.

If an RSocket connection drops and the client resumes the session, explicitly define the security semantics of resumed sessions. Upon permission changes or token revocation, you may need to close the session and establish a new one rather than resuming the old identity.

## 17. Transport Protection and Sensitive Data

A signed JWT does not mean its payload is encrypted. Avoid placing sensitive data inside claims unnecessarily, and use TLS to protect tokens in transit over the network.

Security checklist:

- Use TLS for TCP or `wss://` for WebSocket in untrusted networks.
- Accept only signing algorithms agreed upon between the IdP and server; never let clients pick algorithms.
- Verify signature, issuer, audience, and expiration timestamps.
- Apply least-privilege scoping.
- Never accept scopes/roles from client business payloads.
- Never log bearer tokens or authentication metadata.
- Store refresh tokens and client secrets in a proper secret manager.
- Enforce resource-level authorization in the service/domain layer in addition to route-level authorization.
- Define policies for token expiration, revocation, and locked principals.

## 18. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| SETUP rejected immediately | Missing bearer metadata, wrong MIME type, or invalid token. | Verify `MESSAGE_RSOCKET_AUTHENTICATION`, token, and issuer. |
| Properly signed token rejected | Issuer/audience mismatch or token expired. | Inspect `iss`, `aud`, `exp`, `nbf`, and server clock. |
| Authenticated, but read route denied | JWT lacks `orders.read` or converter maps authorities differently. | Inspect `scope` claim and `SCOPE_orders.read` authority. |
| Write route allowed with read-only token | Wrong route matcher, wrong rule order, or interceptor not registered. | Check route strings, rule order, and server security interceptor. |
| Handler still executes when denied | Security chain not wrapping the active server. | Verify auto-configuration/dependencies and interceptor registration. |
| Client sends token in payload, server misses it | JWT must be in authentication metadata with the right MIME type. | Use `BearerTokenMetadata` and `MESSAGE_RSOCKET_AUTHENTICATION`. |
| New token ineffective on existing connection | Identity was authenticated at SETUP time. | Open a new connection or switch to request-time auth. |
| Requests without routes still processed | Fallback authorization rules missing deny-all guards. | Declare `anyRequest().denyAll()` and `anyExchange().denyAll()`. |

Never return signature verification details, JWKs, or internal IdP diagnostics to clients. Server logs may record sanitized error categories and correlation IDs, but never tokens.

## 19. Lab Completion Criteria

The lab is complete once you verify all of the following:

- [ ] The RSocket server starts and accepts connections.
- [ ] `ReactiveJwtDecoder` fetches keys from the issuer/JWK and verifies tokens.
- [ ] Tokens with wrong issuer, audience, signature, or expiration are rejected.
- [ ] The client sends bearer tokens in RSocket authentication metadata.
- [ ] A token with only `orders.read` can call the read route.
- [ ] A token with only `orders.read` is denied on the write route.
- [ ] A token with `orders.write` can call the write route.
- [ ] Undeclared routes and exchanges without metadata are denied.
- [ ] Handlers/services do not execute when authorization fails.
- [ ] Clients do not log or hardcode tokens/secrets.
- [ ] Documentation clearly specifies whether SETUP or request-time authentication is used.

## 20. Extensions

After completing the core lab, try these enhancements:

1. Add an `orders.cancel` route and `orders.cancel` scope.
2. Write a custom authority converter for a `roles` claim issued by the IdP.
3. Enforce tenant/order ID ownership checks inside `OrderService`.
4. Switch from TCP to WebSocket and verify bearer metadata works independently of transport.
5. Share one connection across multiple users and switch JWT validation to request-time authentication.
6. Combine connection-level `SETUP` identity with per-request user JWTs.
7. Test behavior on token expiration, token refresh, and reconnects.
8. Add negative tests for unknown routes, missing metadata, and routeless request payloads.
9. Add audit logs recording only subject, route, allow/deny decision, and sanitized correlation ID.

## References

- [Spring Security — RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html) — JWT bearer metadata, SETUP/request authentication, and route authorization.
- [Spring Security — Reactive OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html) — `ReactiveJwtDecoder`, issuer, JWK, and token validation.
- [Spring Boot — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html) — dependencies, server auto-configuration, and `RSocketRequester`.
- [RSocket Protocol](https://rsocket.io/about/protocol/) — authentication metadata extension and interaction models.

## Conclusion

You have secured an RSocket service using JWTs issued by a trusted IdP, verifying signatures and claims with `ReactiveJwtDecoder`, and enforcing route-based authorization via scope authorities. Bearer tokens travel in RSocket authentication metadata, while `PayloadSocketAcceptorInterceptor` integrates authentication and authorization into the pipeline before handlers execute. For one user per connection, SETUP-time authentication is straightforward; for multi-user shared connections, per-request authentication is required. Deny-by-default rules, audience validation, TLS, secure token handling, and negative authorization tests are essential parts of a reliable deployment.
