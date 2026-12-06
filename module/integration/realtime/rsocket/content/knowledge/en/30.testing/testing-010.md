# Testing Authentication, Authorization, and Expired Tokens

## Lesson Objectives

An RSocket server may receive a protocol-valid request that must still be rejected because the caller is unauthenticated, the token is no longer valid, or the identity lacks permission to call the route. Security testing must verify all three layers while ensuring rejected requests never execute the business handler.

After this lesson, you will be able to:

- Distinguish authentication, authorization, and JWT expiration checks.
- Configure Spring Security for RSocket with `@EnableRSocketSecurity`.
- Send bearer tokens in SETUP metadata or per-request metadata.
- Write integration tests with `RSocketRequester`, `@SpringBootTest`, and `StepVerifier`.
- Test requests with missing tokens, invalid tokens, expired tokens, and missing authorities.
- Test route-based authorization rules and matcher ordering.
- Use `JwtTimestampValidator` with a fixed `Clock` for deterministic time tests.
- Distinguish tests using a fake decoder from tests verifying real JWT signatures.
- Test token refresh, clock skew, and behavior on shared connections.

## Three Security Questions That Must Be Tested Separately

| Layer | Question | Example Failure |
|---|---|---|
| Authentication | Who made the request? Are the credentials valid? | Missing token, invalid signature, expired token |
| Authorization | Is that identity permitted to call this route? | Valid token lacking `SCOPE_inventory.read` |
| Token validity | Does the JWT satisfy time bounds and required claims? | Past `exp`, future `nbf`, wrong `iss` or `aud` |

A properly signed token can still be expired. An unexpired token can still lack the required scope. Therefore, testing only that "a request with a token succeeds" does not prove the system is secure.

~~~mermaid
flowchart TD
    A[RSocket request] --> B{Has credentials?}
    B -->|No| X[Authentication failed]
    B -->|Yes| C{Valid JWT?}
    C -->|No| X
    C -->|Yes| D{Has route authority?}
    D -->|No| Y[Authorization denied]
    D -->|Yes| E[Spring handler]
    E --> F[Response]
~~~

## Configuring Spring Security for RSocket

Spring Security integrates with RSocket via `PayloadSocketAcceptorInterceptor`. For JWTs, the `.jwt(...)` DSL registers a converter to read bearer authentication metadata and uses `ReactiveJwtDecoder` to verify tokens.

Server configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.rsocket.EnableRSocketSecurity;
import org.springframework.security.config.annotation.rsocket.RSocketSecurity;
import org.springframework.security.rsocket.core.PayloadSocketAcceptorInterceptor;

@Configuration
@EnableRSocketSecurity
class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .authorizePayload(authorize -> authorize
                .route("inventory.read")
                    .hasAuthority("SCOPE_inventory.read")
                .route("inventory.admin")
                    .hasAuthority("SCOPE_inventory.admin")
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            )
            .jwt(Customizer.withDefaults());

        return rsocket.build();
    }
}
~~~

Rules are evaluated in declaration order; the first matching rule applies. Therefore, specific routes must precede catch-all rules.

In this example:

- `inventory.read` requires the `SCOPE_inventory.read` authority.
- `inventory.admin` requires the `SCOPE_inventory.admin` authority.
- Requests with metadata not matching a specific route must be authenticated.
- Exchanges without request metadata are permitted under this example policy.

If you want to require credentials upon opening the connection, add `.setup().hasRole("SETUP")`. Clients must then supply credentials with `ROLE_SETUP` in SETUP. Do not add this rule to per-request authentication tests if the goal is allowing unauthenticated connection setup and authenticating each request individually.

### Configuring ReactiveJwtDecoder

For issuers supporting discovery/JWK Sets, Spring Security can construct a decoder from the issuer URI:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoders;

@Configuration
class JwtConfiguration {

    @Bean
    ReactiveJwtDecoder jwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
            "https://idp.example.com/issuer"
        );
    }
}
~~~

A production decoder must verify signatures against trusted keys and validate required claims. Resource Server JWT validates timestamps like `exp`, `nbf`, and issuer by default when configured accordingly. If your system requires a specific audience, add a validator for `aud`; do not assume issuer validation checks every business claim automatically.

Spring Boot can auto-configure parts of RSocket Security when the relevant dependencies are in the application context. Without Boot auto-configuration, register `SecuritySocketAcceptorInterceptor` with the RSocket server customizer.

## Sending Tokens in SETUP or Per Request?

RSocket supports authentication metadata at two scopes.

### Authentication at SETUP

Use this when a connection represents a single identity, such as a mobile device or a service account:

~~~java
import io.rsocket.metadata.WellKnownMimeType;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.security.rsocket.metadata.BearerTokenAuthenticationEncoder;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;

MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
);

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies ->
        strategies.encoder(new BearerTokenAuthenticationEncoder())
    )
    .setupMetadata(new BearerTokenMetadata(accessToken), authenticationMimeType)
    .tcp("localhost", 7000);
~~~

`BearerTokenMetadata` is the wrapper provided by Spring Security; `BearerTokenAuthenticationEncoder` encodes it per the Bearer Authentication Metadata Extension. Register this encoder in `RSocketStrategies` when clients send bearer tokens through Spring's API.

The token authenticates the connection during SETUP. Subsequent requests use the session-bound identity according to security configuration.

### Authentication at Request Time

Use this when a connection is shared across multiple users or when tokens can change between requests:

~~~java
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import reactor.core.publisher.Mono;

MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
);

Mono<InventoryView> result = requester
    .route("inventory.read")
    .metadata(new BearerTokenMetadata(accessToken), authenticationMimeType)
    .data(new InventoryQuery("SKU-42"))
    .retrieveMono(InventoryView.class);
~~~

With this approach, each request can carry its own token. This is well suited for testing expired tokens or differing permissions over a single RSocket connection.

**Note on expired tokens:** when a token is sent only during SETUP, the JWT expiring after the session is authenticated does not automatically close the RSocket connection or re-authenticate every request. If you need token expiration enforced on every operation, send credentials at request time or implement an explicit session-lifetime and re-authentication policy.

## Creating Handlers to Test

Example service exposing two routes with different permissions:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record InventoryQuery(String sku) {}
record InventoryView(String sku, int available) {}

@Controller
class InventoryController {

    @MessageMapping("inventory.read")
    Mono<InventoryView> read(InventoryQuery query) {
        return Mono.just(new InventoryView(query.sku(), 12));
    }

    @MessageMapping("inventory.admin")
    Mono<InventoryView> adminRead(InventoryQuery query) {
        return Mono.just(new InventoryView(query.sku(), 12));
    }
}
~~~

In the tests, `inventory.read` and `inventory.admin` share the same payload types while requiring different authorities. This lets you test authorization independently of business logic.

## Testing Against a Real RSocket Server in Spring Boot

Unit tests for validators or authorization rules are helpful, but integration tests over a transport also confirm metadata encoding, server payload reception, security interceptor registration on the RSocket server, and actual route blocking.

Typical test dependencies include:

- `spring-boot-starter-rsocket` for the RSocket server and requester.
- `spring-boot-starter-security` for Spring Security core.
- `spring-security-rsocket` and `spring-security-messaging` for RSocket authentication/authorization integration.
- `spring-boot-starter-oauth2-resource-server` for the JWT decoder and signature/claims verification.
- `spring-boot-starter-test` for JUnit Jupiter, AssertJ, and Spring Test.

Maven example (versions managed by the Spring Boot BOM):

~~~xml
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
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-messaging</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Use Spring Boot dependency management to keep Spring Framework, Spring Security, Reactor, and RSocket at compatible versions.

### Starting the Server on a Random Port

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.rsocket.server.LocalRSocketServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import io.rsocket.metadata.WellKnownMimeType;
import org.springframework.security.rsocket.metadata.BearerTokenAuthenticationEncoder;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = "spring.rsocket.server.port=0")
@Import(TestJwtDecoderConfiguration.class)
class RSocketSecurityIntegrationTests {

    private static final MimeType AUTHENTICATION_MIME =
        MimeTypeUtils.parseMimeType(
            WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
        );

    @LocalRSocketServerPort
    int port;

    RSocketRequester requester;

    @BeforeEach
    void connect(@Autowired RSocketRequester.Builder requesterBuilder) {
        requester = requesterBuilder
            .rsocketStrategies(strategies ->
                strategies.encoder(new BearerTokenAuthenticationEncoder())
            )
            .tcp("localhost", port);
    }

    @AfterEach
    void close() {
        if (requester != null) {
            requester.dispose();
        }
    }
}
~~~

`spring.rsocket.server.port=0` asks the operating system for an available port. `@LocalRSocketServerPort` injects the actual port into the test. The requester can be reused to send multiple requests with different tokens.

### Helper to Send Requests With or Without a Token

~~~java
private Mono<InventoryView> call(String route, String token) {
    RSocketRequester.RequestSpec request = requester.route(route);

    if (token != null) {
        request = request.metadata(
            new BearerTokenMetadata(token),
            AUTHENTICATION_MIME
        );
    }

    return request
        .data(new InventoryQuery("SKU-42"))
        .retrieveMono(InventoryView.class);
}
~~~

This is a helper method on the test class above. The default metadata format of Spring's requester is composite metadata, allowing routing and bearer authentication to coexist in a single request.

## Authentication and Authorization Test Matrix

A baseline test suite should cover:

| Scenario | Credentials | Authority | Expected Outcome |
|---|---|---|---|
| No token sent | None | None | Rejected |
| Invalid or undecodable token | Invalid | Unknown | Rejected |
| Valid token calling read route | Unexpired | `SCOPE_inventory.read` | Succeeds |
| Read token calling admin route | Unexpired | Only `SCOPE_inventory.read` | Rejected |
| Admin token calling admin route | Unexpired | Has `SCOPE_inventory.admin` | Succeeds |
| Expired token calling read route | Expired | Read scope in claims | Rejected |
| Token with future `nbf` | Not yet valid | Has scope | Rejected |
| Token with wrong issuer or audience | Invalid claim | Has scope | Rejected per validator |

Successful authentication does not imply successful authorization. The "read token calling admin route" test is crucial to catch configurations that check only `authenticated()` while forgetting specific route authorities.

### Testing a Valid Token and Right Authority

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void readScopeCanAccessInventoryRead() {
    StepVerifier.create(
        call("inventory.read", "valid-read")
    )
    .assertNext(view -> {
        assertThat(view.sku()).isEqualTo("SKU-42");
        assertThat(view.available()).isEqualTo(12);
    })
    .verifyComplete();
}
~~~

This verifies the request passed authentication, route authorization, payload decoding, and the handler.

### Testing Missing Tokens

~~~java
@Test
void anonymousRequestCannotAccessProtectedRoute() {
    StepVerifier.create(
        call("inventory.read", null)
    )
    .expectError()
    .verify(Duration.ofSeconds(5));
}
~~~

Testing an undecodable token:

~~~java
@Test
void unknownTokenCannotAccessProtectedRoute() {
    StepVerifier.create(
        call("inventory.read", "not-in-test-token-map")
    )
    .expectError()
    .verify(Duration.ofSeconds(5));
}
~~~

RSocket does not return an HTTP 401 status like a REST endpoint. Security failures become RSocket interaction errors; on the client, you typically observe an exception from the remote peer. Therefore, tests should verify the interaction fails and check server logs or diagnostics when distinguishing authentication from authorization failures.

### Testing a Valid Token Lacking Authority

~~~java
@Test
void readScopeCannotAccessAdminRoute() {
    StepVerifier.create(
        call("inventory.admin", "valid-read")
    )
    .expectError()
    .verify(Duration.ofSeconds(5));
}
~~~

The token authenticates successfully yet lacks `SCOPE_inventory.admin`. The admin handler must not execute. To verify this, you can spy/mock the business service and assert the method was never called.

### Testing Admin Authority

~~~java
@Test
void adminScopeCanAccessAdminRoute() {
    StepVerifier.create(
        call("inventory.admin", "valid-admin")
    )
    .assertNext(view ->
        assertThat(view.available()).isEqualTo(12)
    )
    .verifyComplete();
}
~~~

These tests reuse one connection while changing tokens per request. That proves authorization is evaluated against the credentials attached to each request.

## Creating Test JWTs with Deterministic Expiration

Do not scatter independent `Instant.now()` calls throughout expiration tests. Real clocks make tests flaky when execution slows down or CI runners experience clock drift.

Use `Clock.fixed(...)` to control verification time. `JwtTimestampValidator` lets you configure both the clock and clock skew:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class JwtExpiryTests {

    private static final Instant NOW =
        Instant.parse("2030-01-01T12:00:00Z");

    @Test
    void rejectsExpiredJwt() {
        Jwt expired = Jwt.withTokenValue("expired-token")
            .header("alg", "RS256")
            .subject("alice")
            .issuedAt(NOW.minusSeconds(300))
            .expiresAt(NOW.minusSeconds(1))
            .claim("scope", "inventory.read")
            .build();

        JwtTimestampValidator validator =
            new JwtTimestampValidator(Duration.ZERO);

        validator.setClock(Clock.fixed(NOW, ZoneOffset.UTC));

        assertThat(validator.validate(expired).hasErrors()).isTrue();
    }
}
~~~

Here the token expired one second before the fixed timestamp. Zero clock skew ensures results do not depend on a default tolerance window.

You can test an unexpired token similarly:

~~~java
@Test
void acceptsJwtWithinItsValidityWindow() {
    Jwt valid = Jwt.withTokenValue("valid-token")
        .header("alg", "RS256")
        .subject("alice")
        .issuedAt(NOW.minusSeconds(300))
        .expiresAt(NOW.plusSeconds(300))
        .claim("scope", "inventory.read")
        .build();

    JwtTimestampValidator validator =
        new JwtTimestampValidator(Duration.ZERO);

    validator.setClock(Clock.fixed(NOW, ZoneOffset.UTC));

    assertThat(validator.validate(valid).hasErrors()).isFalse();
}
~~~

These two tests verify the timestamp validator. They do not verify JWT signatures because the `Jwt` objects were built directly in the test. Signatures must be verified in dedicated tests using a real decoder and test keys.

## Wiring Expiration Checks into RSocket Integration Tests

You can replace the production decoder with a specialized test decoder to focus on the RSocket authentication and authorization flow. The test decoder builds `Jwt` fixtures and runs the timestamp validator against a fixed clock.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;

import reactor.core.publisher.Mono;

@TestConfiguration
class TestJwtDecoderConfiguration {

    static final Instant NOW =
        Instant.parse("2030-01-01T12:00:00Z");

    @Bean
    @Primary
    ReactiveJwtDecoder testJwtDecoder() {
        JwtTimestampValidator timestamps =
            new JwtTimestampValidator(Duration.ZERO);

        timestamps.setClock(Clock.fixed(NOW, ZoneOffset.UTC));

        Map<String, Jwt> tokens = Map.of(
            "valid-read",
            jwt("valid-read", "alice", "inventory.read",
                NOW.plusSeconds(300)),
            "valid-admin",
            jwt("valid-admin", "admin", "inventory.admin",
                NOW.plusSeconds(300)),
            "expired-read",
            jwt("expired-read", "alice", "inventory.read",
                NOW.minusSeconds(1))
        );

        return token -> {
            Jwt jwt = tokens.get(token);

            if (jwt == null) {
                return Mono.error(new BadJwtException("Unknown test token"));
            }

            OAuth2TokenValidatorResult result = timestamps.validate(jwt);

            if (result.hasErrors()) {
                return Mono.error(new BadJwtException("JWT timestamp invalid"));
            }

            return Mono.just(jwt);
        };
    }

    private static Jwt jwt(
            String token,
            String subject,
            String scope,
            Instant expiresAt) {

        return Jwt.withTokenValue(token)
            .header("alg", "RS256")
            .subject(subject)
            .issuedAt(NOW.minusSeconds(60))
            .expiresAt(expiresAt)
            .claim("scope", scope)
            .build();
    }
}
~~~

The test configuration was attached to the integration test via `@Import(TestJwtDecoderConfiguration.class)` in the server setup.

Expired token test:

~~~java
@Test
void expiredTokenCannotAccessProtectedRoute() {
    StepVerifier.create(
        call("inventory.read", "expired-read")
    )
    .expectError()
    .verify(Duration.ofSeconds(5));
}
~~~

The decoder in this example is a test fixture: the token string acts purely as a lookup key for pre-built `Jwt` objects, and the validator checks timestamp claims. It does not verify signatures, issuer, or audience. This isolates authentication metadata propagation over RSocket and checks the decision to reject expired tokens.

Never use a fake decoder as proof that production JWT verification is secure. Add real-decoder tests as described next.

## Testing Signatures, Issuer, and Audience with a Real Decoder

Integration tests with a real decoder must use JWTs signed with a test private key and a decoder trusting only the corresponding public key, or use a test Authorization Server / JWK Set. Never use `alg=none` tokens or a decoder that accepts any signature.

Cases to test:

- Valid signature matching a trusted key.
- Tampered signature or token signed with an untrusted key.
- Valid and invalid `iss`.
- `aud` containing or missing the RSocket service's audience.
- Unexpired and expired `exp`.
- Already-valid and future `nbf`.
- Signing key rotation: decoder fetches new keys from the JWK Set as configured.

Production-style decoder from issuer:

~~~java
@Bean
ReactiveJwtDecoder jwtDecoder() {
    return ReactiveJwtDecoders.fromIssuerLocation(
        "https://idp.example.com/issuer"
    );
}
~~~

If an audience is required, add an `OAuth2TokenValidator<Jwt>` validating the `aud` claim alongside the default issuer and timestamp validators. Use the production decoder configuration in integration tests to verify real signatures and claims. The fixture decoder shown earlier is meant only for testing the RSocket security flow.

## Testing Clock Skew and Expiration Boundaries

Machines in distributed systems can experience clock drift. Spring Security uses `JwtTimestampValidator` to validate `exp` and `nbf`, with configurable clock skew.

Example configuring a 30-second tolerance:

~~~java
JwtTimestampValidator timestamps =
    new JwtTimestampValidator(Duration.ofSeconds(30));
~~~

When clock skew is enabled, a token just past `exp` within the skew window may still be accepted. Therefore, tests should cover:

| JWT Timestamp Relative to Clock | Clock Skew | Expected Result |
|---|---:|---|
| Valid for 60 seconds | 0 seconds | Valid |
| Expired 1 second ago | 0 seconds | Invalid |
| Expired 10 seconds ago | 30 seconds | May still be accepted within skew |
| Expired 31 seconds ago | 30 seconds | Invalid |
| `nbf` 1 second in the future | 0 seconds | Not yet valid |
| `nbf` 31 seconds in the future | 30 seconds | Not yet valid |

Clock skew should reflect realistic clock drift in your infrastructure. Never raise the skew merely to make tests pass or hide time-synchronization issues.

## Testing Authentication at SETUP and Request Time

Both models need dedicated test suites.

### SETUP Authentication

Verify:

1. Clients without credentials are rejected immediately on connection open when policy requires a SETUP authority.
2. Valid SETUP credentials establish a session.
3. SETUP credentials lacking the required authority cannot open a session.
4. Tokens already expired at SETUP are rejected.
5. When a token expires after the session opens, behavior matches the application's session-lifetime and re-authentication policy.

### Request-Time Authentication

Verify:

1. A connection can open if policy permits unauthenticated SETUP.
2. Requests without a token are rejected.
3. Requests with a valid token are processed.
4. Tokens lacking required authorities are rejected per route.
5. Expired tokens are rejected even while the connection stays open.
6. A new token works on the subsequent request once the client refreshes it.
7. Two users with different permissions on the same connection still receive distinct authorization decisions.

For shared connections, request-time authentication tests are especially critical. Never assume the identity of the first user who opened the connection applies to everyone sharing it.

## Testing Token Refresh

Suppose a frontend or service obtains a new access token after the old one expires. The client should send the new token on subsequent requests:

~~~java
Mono<InventoryView> readWithToken(
        RSocketRequester requester,
        String token) {

    return requester
        .route("inventory.read")
        .metadata(new BearerTokenMetadata(token), AUTHENTICATION_MIME)
        .data(new InventoryQuery("SKU-42"))
        .retrieveMono(InventoryView.class);
}
~~~

A refresh test can simulate:

1. Sending a request with a valid token and succeeding.
2. Sending a request with an expired token and verifying rejection.
3. Replacing the token with a newly issued valid token.
4. Sending the request again over the still-open connection and succeeding.

Never blindly retry a business request merely because a token expired. Refresh credentials first, then retry according to the operation's idempotency policy; if the server might have committed before the response was lost, use a command ID or idempotency key.

## Distinguishing Authentication and Authorization Failures in Tests

Both failures can surface as RSocket remote errors on the client, yet their root causes differ:

| Scenario | Rejecting Component | How to Diagnose |
|---|---|---|
| No token | Authentication | Check metadata and `authenticated` policy |
| Invalid signature | JWT decoder | Check keys, algorithms, and decoder |
| Expired token | Timestamp validator | Check `exp`, clock, and skew |
| Wrong issuer/audience | JWT claim validator | Check `iss`, `aud`, and service config |
| Valid token lacking scope | Authorization | Check authority mapping and route rules |
| Token has scope but wrong route | Route mapping or authorization matcher | Check route metadata and rule ordering |

Do not rely solely on client exception message strings, as error wrapping can vary by version and transport. Combine pass/fail assertions on the client with inspections of decoders, security events, or server logs to verify the exact cause.

## Common Configuration Mistakes

### Placing `permitAll()` Before Protected Routes

Authorization rules are evaluated in order. A broad matcher placed early can match before specific routes. Place sensitive routes first and also test routes without explicit rules.

### Checking Only `authenticated()` Without Authorities

`authenticated()` checks only that an identity was authenticated. It does not ensure the user holds the required scope or role. Use `hasAuthority`, `hasRole`, or appropriate custom authorization.

### Using the Wrong MIME Type

Bearer tokens must use the RSocket Authentication Metadata Extension:

```text
message/x.rsocket.authentication.v0
```

Use the standard MIME type from `WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION`. Do not use the deprecated `BearerTokenMetadata.BEARER_AUTHENTICATION_MIME_TYPE` constant.

### Expired Token Yet Connection Remains Usable

If you authenticate only during SETUP, later requests may continue under the session's established identity per session policy. If every call must enforce expiration, attach tokens in request metadata and test over the same connection.

### Testing Only with a Fake Decoder

A fake decoder checks routing and security interceptors, but never validates JWT signatures, issuers, audiences, or JWK rotation. Add tests using a real decoder and test keys.

### Using the Real Clock in Expiry Tests

Tests become flaky under slow runs or clock skew. Use `Clock.fixed` and configure explicit clock skew.

### Confusing RSocket Errors with HTTP 401/403

RSocket TCP has no HTTP status codes. Clients receive interaction or protocol errors; do not write assertions expecting HTTP status codes in TCP tests. With WebSocket, HTTP statuses apply only during the handshake and do not replace authorization errors after the RSocket session is established.

## Pre-Production Testing Checklist

1. Are requests without tokens rejected on protected routes?
2. Are malformed or undecodable tokens rejected?
3. Are signatures, issuer, and audience verified by a real decoder?
4. Are expired tokens and tokens before `nbf` rejected?
5. Is clock skew tested with a fixed clock?
6. Are valid tokens lacking required scopes rejected?
7. Are tokens with matching scopes permitted on their routes?
8. Are admin routes protected from broad earlier matchers?
9. Do business handlers stay uninvoked when authentication or authorization fails?
10. Are SETUP auth and request-time auth tested separately?
11. Is token refresh tested over an open connection?
12. Are client errors cross-checked against server-side causes?
13. Do integration tests traverse a real RSocket transport rather than calling handler methods directly?
14. Are fake-decoder tests separated from production signature and claims tests?

RSocket security testing must confirm that tokens are authenticated, routes are authorized, and JWT expiration is enforced at the intended connection or request scope. Use integration tests with `RSocketRequester` to exercise real flows, `StepVerifier` to verify reactive outcomes, and a fixed `Clock` for stable expiry tests. Pairing a fake decoder for security-flow tests with a real decoder for signatures and claims catches both RSocket wiring bugs and JWT verification flaws.

## References

- [Spring Security Reference: RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [Spring Security API: RSocketSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/rsocket/RSocketSecurity.html)
- [Spring Security Reference: OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [Spring Security API: JwtTimestampValidator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/JwtTimestampValidator.html)
- [Spring Framework Reference: RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Boot API: LocalRSocketServerPort](https://docs.spring.io/spring-boot/docs/3.2.11/api/org/springframework/boot/test/rsocket/server/LocalRSocketServerPort.html)
- [Spring Boot Reference: Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot RSocket security integration test example](https://github.com/spring-projects/spring-boot/blob/main/spring-boot-tests/spring-boot-smoke-tests/spring-boot-smoke-test-rsocket/src/test/java/smoketest/rsocket/SampleRSocketApplicationTests.java)
