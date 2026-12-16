# Distinguishing Mock Users from Tokens Verified Through Real Filters

## 1. Why Can Two Green Tests Provide Completely Different Levels of Assurance?

In the **Authentication and Authorization** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build CI-stable test suites. At the security layer, a serious mistake is **equating a user pre-attached to `SecurityContext` with a token actually verified by the application's authentication mechanism**.

Suppose an order-read endpoint requires the `orders:read` permission:

```http
GET /api/orders/ORD-42 HTTP/1.1
Authorization: Bearer <JWT>
Accept: application/json
```

Both of these tests can pass with HTTP `200`:

```java
// Testing controller/authorization with a mock identity:
@WithMockUser(username = "alice", authorities = "SCOPE_orders:read")
@Test
void testUsingMockPrincipal() throws Exception {
    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isOk());
}
```

```java
// Testing the real Bearer token path:
@Test
void testUsingSignedBearerToken() throws Exception {
    String token = signJwtForAlice("orders:read");

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk());
}
```

The first test pre-populates an `Authentication` in the test's security context. It **does not** prove that JWT signature, expiration, issuer, audience, or signing algorithm are checked. The second test **can** verify those, provided `MockMvc` has the real Spring Security filter chain registered, `JwtDecoder` is a real verifying implementation, and the test token enters through the `Authorization` header.

**Learning objectives:** After this lesson, you can:

1. Distinguish `authentication` (identifying the caller) from `authorization` (deciding access rights).
2. Distinguish `@WithMockUser`, `user()`, and `jwt()` from a signed JWT sent in an HTTP header.
3. Explain the journey of `Authorization: Bearer ...` through `SecurityFilterChain`, `BearerTokenAuthenticationFilter`, `JwtAuthenticationProvider`, and `JwtDecoder` in a Spring MVC Resource Server.
4. Use JUnit 5 + Spring TestContext + MockMvc to test valid, malformed, expired, wrong-issuer/audience, and insufficient-scope tokens.
5. Never confuse HTTP `401 Unauthorized` with `403 Forbidden`; understand the difference between `ROLE_` and `SCOPE_`.
6. Choose the right testing level for JWTs, sessions, OAuth2/OIDC, HTTPS, JWKS, databases, and Identity Providers (IdPs).
7. Design safe, deterministic, diagnosable fixtures, keys, clocks, and filter configurations in CI.

> **Rule:** `@WithMockUser`/`jwt()` are excellent tools for testing logic **after an identity already exists**. To prove a bearer token is properly accepted or rejected, you must send the **raw token string** in the header and let the **real filters and decoder/validators** process it.

## 2. Core Concepts: Authentication vs. Authorization

**Authentication:** "Who is calling? Is their identity proof valid?" With Bearer JWTs, systems typically verify:

- The header contains a token in an accepted format.
- The token has valid JWS structure and a signature matching a trusted public key.
- The `alg` header is in the allowlist, rejecting insecure algorithm choices.
- The token has not expired (`exp`), is not used before `nbf`, and satisfies applicable time rules.
- `iss` (issuer) belongs to a trusted issuer; `aud` (audience) includes the target app/API per policy.
- Other required claims such as tenant, client ID, or token type match security policy.

**Authorization:** "What is the authenticated identity allowed to do?" After authentication, Spring Security checks `GrantedAuthority`/scope/role, and services may enforce resource ownership rules:

- Does the caller have `SCOPE_orders:read` to invoke GET?
- Does the caller have `SCOPE_orders:write` to invoke POST?
- Can Alice view an order belonging to Bob?
- Does the API enforce tenant IDs, group data, states, or other business policies?

| Scenario | Authentication | Authorization | Typical outcome in a REST Bearer API |
| --- | --- | --- | --- |
| No token on a protected endpoint | No identity yet | Specific permissions not evaluated | HTTP `401`, Bearer challenge. |
| Token with bad signature | Fails | Cannot evaluate as a trusted user | HTTP `401`. |
| Expired token | Fails | Cannot grant access from an expired token | HTTP `401`. |
| Valid JWT lacking `orders:read` | Succeeds | Fails | HTTP `403`. |
| Valid JWT and scope, order belongs to another user | Succeeds | Fails at ownership rule | `403` or `404` per anti-disclosure contract. |
| Valid JWT, scope, and ownership | Succeeds | Succeeds | HTTP `200`/`201` per endpoint. |

These are **common** outcomes for a stateless Spring Security Resource Server, not universal invariants across every app. APIs using sessions, form login, proxies, or custom `AuthenticationEntryPoint`/`AccessDeniedHandler` beans may redirect or return different bodies/statuses. Tests must follow the **actual security contract**, never guessing from annotations alone.

### 2.1. A mock identity is not a credential

`SecurityContextHolder` can hold an `Authentication` marked as authenticated. Spring Security treats it as the current request's identity. When a test injects an `Authentication` into the context without passing credentials, **post-authentication** security still executes, yet this pipeline:

```text
Bearer token bytes
  -> validate signature
  -> validate issuer/audience/time
  -> map claims to authorities
  -> authenticated principal
```

is skipped. That difference determines whether your test guards **permission policy** or **token acceptance**.

## 3. Two Execution Paths in MockMvc

```mermaid
flowchart TB
    subgraph FAKE["A. Mock identity test"]
      TEST["JUnit @WithMockUser / user() / jwt()"]
      TEST --> CTX["Directly constructs Authentication for request"]
    end
    subgraph REAL["B. Bearer token through filter test"]
      CLIENT["MockMvc sends Authorization: Bearer <JWS>"]
      CLIENT --> CHAIN["Spring Security FilterChainProxy"]
      CHAIN --> EXTRACT["BearerTokenAuthenticationFilter"]
      EXTRACT --> PROVIDER["JwtAuthenticationProvider"]
      PROVIDER --> DECODER["Real JwtDecoder: signature + validators"]
      DECODER --> MAP["JwtAuthenticationConverter: claims -> authorities"]
    end
    CTX --> AUTHZ["AuthorizationFilter / method security"]
    MAP --> AUTHZ
    AUTHZ --> CTRL["Controller + service / repository"]
```

In Path A, the filter chain may still be wired to the request, yet **bearer token verification never happens** simply because the test pre-populated `Authentication`. In Path B, the JWT travels in the request header and is extracted, decoded, verified, and converted into a principal before access policies apply.

### 3.1. MockMvc does not open an HTTP socket, yet still runs real filters

`@SpringBootTest(webEnvironment = MOCK) + @AutoConfigureMockMvc` boots a full Spring application context and lets MockMvc invoke servlet filters and `DispatcherServlet` in-process. You do not need embedded Tomcat listening on a real TCP port to test `BearerTokenAuthenticationFilter`.

However, a MockMvc test with a real JWT **still does not prove** HTTPS/TLS configuration, reverse proxies, HTTP connectors/parsers, or network calls to an external Identity Provider. Those require real HTTP or separate contract/sandbox suites.

### 3.2. Minimum conditions to claim "tokens are genuinely verified"

All of the following must hold simultaneously:

1. The request traverses the `SecurityFilterChain` configured for that endpoint.
2. The JWT/Bearer filter actually reads the `Authorization` header (no test post-processor pre-populating context).
3. A real `JwtDecoder` verifies the signature against a public key/JWK under the configured algorithm (never a Mockito decoder returning a canned `Jwt`).
4. Token validators enforce issuer, audience, expiration/not-before, and required API claims.
5. Authorities are converted from token claims by the real converter.
6. Tests include **distinguishing failure cases**: bad signature, expired, and wrong issuer/audience must be rejected, while a valid token lacking scope returns forbidden.

If a test signs an RSA token and **never sends it through the filter**, creating the signature proves nothing. Conversely, sending the header while mocking `JwtDecoder` to return a fixed `Jwt` exercises the filter yet **verifies neither cryptography nor claim validation**.

## 4. `@WithMockUser`: Creating a Trusted Principal in Tests

`spring-security-test` provides `@WithMockUser`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
        username = "alice",
        authorities = {"SCOPE_orders:read"}
)
void aliceCanReadOrdersWhenIdentityAlreadyTrusted()
        throws Exception {
    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

Spring Security Test uses this annotation to populate `SecurityContext` for the test. By default, it creates a synthetic authentication **with no JWT to verify**. It is useful when testing controller or use-case behavior as Alice without repeatedly signing tokens.

It **does not verify**:

- That the `Authorization` header is parsed properly.
- That tampered-signature tokens are rejected.
- That expiration, issuer, and audience are validated.
- That `scope`/`scp` claims map to the expected authorities.
- That JWKS endpoints, key rotation, or HTTPS IdPs work.

### 4.1. `roles` and `authorities` are not the same

`@WithMockUser(roles = "ADMIN")` normally generates authority `ROLE_ADMIN`. Meanwhile, an OAuth2 Resource Server using JWT scopes may generate `SCOPE_orders:read`. These two representations **are not automatically equivalent**.

```java
@WithMockUser(roles = "ADMIN")
// authorities normally contain ROLE_ADMIN

@WithMockUser(authorities = "SCOPE_orders:read")
// authorities contain literal SCOPE_orders:read
```

If an endpoint checks `hasAuthority("SCOPE_orders:read")`, a mock user with only `ROLE_ADMIN` receives `403` despite being named "admin." Inspect the real policy and converter mapping rather than piling on arbitrary roles/scopes to turn tests green.

### 4.2. When is `@WithMockUser` the right choice?

- Testing that an endpoint permits authenticated users and blocks anonymous callers.
- Testing that a controller returns user-specific data based on authenticated username.
- Testing service/method security authorization rules once identity is trusted.
- Exercising ownership/tenant isolation against real services/repositories with multiple mock principals when the scope is **authorization**, not credential verification.

It keeps tests fast, stable, and readable. You do not need to turn **every** API test into a JWT-signing exercise—simply name each test accurately and claim only what it proved.

## 5. `user()` and `jwt()`: Request Post-Processors Are Still Synthetic

Alongside annotations, Spring Security Test offers MockMvc request post-processors:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/orders/ORD-42")
        .with(user("alice").authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/orders/ORD-42")
        .with(jwt()
            .jwt(builder -> builder
                    .subject("alice")
                    .claim("scope", "orders:read"))
            .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

This code assumes `SimpleGrantedAuthority` is imported from Spring Security core and `MockMvc` has Spring Security Test configured. `user()` creates a `UserDetails`-style principal; `jwt()` creates a synthetic `Jwt`/`JwtAuthenticationToken` for the request.

**Pay special attention to the name `jwt()`:** it does not mean the test sent a compact JWS over `Authorization` and verified a signature. It builds a **JWT-shaped authentication** for testing—allowing you to set claims, scopes, and authorities—without invoking `JwtDecoder` to parse or verify a real token.

### 5.1. What can `jwt()` hide?

For example:

```java
.with(jwt()
    .jwt(builder -> builder.claim("scope", "orders:read"))
    .authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
```

Here the test **specifies the authority directly**, so even if the production `JwtAuthenticationConverter` mistakenly maps `scope` to `ROLE_orders:read`, the test still passes. Without a real decoder, it also misses wrong-issuer or expired tokens.

When the goal is "does the controller enforce `SCOPE_orders:read`?", the post-processor makes sense. When the goal is "does the app verify and extract authorities from an IdP token properly?", send a Bearer header processed by the real decoder and converter.

### 5.2. `@WithSecurityContext` does not verify credentials by default either

A custom `@WithSecurityContext` can build a production-like `Authentication` carrying a tenant ID and custom principal. That is helpful for context-based authorization tests. Unless the test itself passes credentials through the real authentication mechanism, constructing `Authentication` directly still bypasses signatures, password checks, or OAuth2 introspection.

## 6. Real Header with Mocked Decoder: A Frequently Misunderstood Middle Ground

A test might send:

```java
mvc.perform(get("/api/orders/ORD-42")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer synthetic-token"))
        .andExpect(status().isOk());
```

with context configuration:

```java
@MockitoBean JwtDecoder jwtDecoder;

// Stub decoder to return a Jwt with desired sub/scope.
```

If stubbing matches, the test proves `BearerTokenAuthenticationFilter` extracted the header token and called the provider/decoder, and verifies exception mapping/authorization post-decode. Yet **because the decoder is mocked**, the test does not verify signatures, `exp`, `iss`, or `aud`.

This is a valid test level when intentionally isolating cryptographic verification; name it clearly as `Bearer filter routing with stub decoder`, not `JWT signature validation IT`.

| Identity construction | Filter reads Bearer header? | Real decoder? | Real signature/claims validation? | Appropriate goal |
| --- | --- | --- | --- | --- |
| `@WithMockUser` | Not required | Not required | No | Authorization/controller with mock user. |
| `user()` | Not required | Not required | No | Per-request principal/role. |
| `jwt()` request post-processor | Not required | Not required | No | Post-auth JWT claims/authorities when intentionally mocked. |
| Bearer header + mocked `JwtDecoder` | Yes | **No** | No | Token extraction, provider wiring, stubbed error mapping. |
| Bearer header + real `JwtDecoder` + local test keys | **Yes** | **Yes** | **Yes** with test keys/validators | App filter/crypto/claims/authority mapping. |
| Bearer header + real local HTTP JWKS server | **Yes** | **Yes** | **Yes**, plus JWK retrieval | Key resolution/`kid`, algorithm, and test cache behavior. |
| End-to-end with IdP sandbox | Yes | Yes | Yes against real provider | Discovery/JWKS/network/provider interoperability at test time. |

A string formatted like `aaa.bbb.ccc` does not automatically carry a valid signature. Treating a bearer header as cryptographic proof without inspecting the decoder and running negative tests is an incomplete inference.

## 7. Spring Security Resource Server Through Real Filters

In the Spring MVC Servlet stack, the typical path is:

```mermaid
sequenceDiagram
    participant C as MockMvc / HTTP client
    participant F as SecurityFilterChain
    participant B as BearerTokenAuthenticationFilter
    participant P as JwtAuthenticationProvider
    participant D as JwtDecoder
    participant A as AuthorizationFilter
    participant H as Handler / Service
    C->>F: GET + Authorization: Bearer <JWT>
    F->>B: FilterChainProxy applies matching chain
    B->>P: BearerTokenAuthenticationToken
    P->>D: decode(raw token)
    D->>D: Verify JWS signature + time/iss/aud validators
    D-->>P: Validated Jwt or error
    P-->>B: JwtAuthenticationToken + GrantedAuthorities
    B->>A: SecurityContext holds authentication
    A->>A: Check hasAuthority("SCOPE_orders:read")
    A->>H: Request permitted
    H-->>C: HTTP 200 + JSON
```

Key details:

- `FilterChainProxy` selects the matching `SecurityFilterChain`. If an endpoint sits outside every chain or matches an earlier chain first, the assumptions below may not hold.
- `BearerTokenAuthenticationFilter` extracts the token per the configured resolver.
- `JwtAuthenticationProvider` delegates decoding and verification to `JwtDecoder`.
- Default `JwtAuthenticationConverter` converts scope claims to `SCOPE_...` authorities; custom claim/role mappings require custom configuration.
- Authentication failures flow to Spring Security's entry point / exception handler; post-auth permission failures flow to the access-denied handler.
- `AuthorizationFilter` enforces request-level policies; when method security is enabled, `@PreAuthorize`/service checks add a deeper gate.

Tests should distinguish **"a filter chain ran"** from **"all production security rules were properly loaded."** Full-context MockMvc gives stronger evidence than an MVC slice, yet test profiles or configs can still alter filter order, decoders, or request matchers.

### 7.1. Illustrative `SecurityFilterChain` configuration

Example for a REST API using **Bearer tokens in the `Authorization` header** without cookie sessions:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(s -> s.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a
                        .requestMatchers(
                                HttpMethod.GET, "/api/orders/**")
                        .hasAuthority("SCOPE_orders:read")
                        .requestMatchers(
                                HttpMethod.POST, "/api/orders/**")
                        .hasAuthority("SCOPE_orders:write")
                        .anyRequest().denyAll())
                .oauth2ResourceServer(o ->
                        o.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

Here `csrf` is disabled **strictly for a stateless Bearer API with no cookie login**. If your application uses cookies, sessions, browser flows, or ambient credentials, **never disable CSRF out of habit**; evaluate and test the real CSRF policy. `anyRequest().denyAll()` locks down paths outside the declared GET/POST routes so new routes are not left open accidentally.

With multiple `SecurityFilterChain` beans, `@Order` and `securityMatcher` determine which chain applies. Never assume every request hits a given chain by looking at one bean in isolation.

### 7.2. Minimal endpoint to observe the authenticated identity

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderEndpoint {

    @GetMapping("/{orderId}")
    Map<String, String> getOrder(
            @PathVariable String orderId,
            Authentication authentication) {

        return Map.of(
                "orderId", orderId,
                "subject", authentication.getName());
    }
}
```

This endpoint is intentionally minimal: it returns `subject` so tests can observe the principal. In real applications, **never expose arbitrary sensitive claims** in responses. This endpoint also lacks order ownership checks, which belong in dedicated integration tests later.

### 7.3. Required dependencies

To run a Spring Boot Servlet JWT Resource Server example, include version-compatible dependencies:

- Spring MVC/web starter and Spring Boot Test / JUnit Jupiter.
- Spring Security, `spring-security-oauth2-resource-server`, and `spring-security-oauth2-jose` (or equivalent starters/modules) for JWT/JWS handling.
- `spring-security-test` for `@WithMockUser`, `jwt()`, and request post-processors.
- Nimbus JOSE/JWT (managed transitively by Spring Security) for RSA-signing test JWTs.
- Jackson if tests or endpoints process JSON.

Do not rely on memorized library versions when the codebase uses a different version; match imports and annotations to the project's actual Spring Boot / Spring Security versions. These examples follow Spring Security 6.x and JUnit Jupiter.

## 8. Creating Real Test JWTs with a Test-Only RSA Key Pair

To verify signatures without depending on a real Identity Provider, tests can generate an RSA key pair at runtime:

- **Test private key** signs JWS tokens via `NimbusJwtEncoder`.
- **Test public key** configures `NimbusJwtDecoder` to verify signatures.
- Never commit production private keys or copy production tokens into fixtures.
- Give the fixture key a fixed `kid` if testing key selection; a decoder wired directly to one RSA public key does not yet test JWKS or key rotation.

A compact JWT has three Base64URL-encoded segments separated by dots:

```text
base64url(header).base64url(payload).base64url(signature)
```

**A JWS-signed JWT is not encrypted confidential data.** Payload claims can usually be read via Base64URL decoding, so never place passwords, secrets, or unnecessary PII inside a JWT. Genuine JWT tests must verify signatures and validators rather than merely decoding payloads into JSON.

### 8.1. Creating the test-only key pair and `JwtEncoder`

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class LocalJwtTestConfig {

    static final String ISSUER = "https://issuer.example.test";
    static final String AUDIENCE = "orders-api";
    static final String KID = "local-it-rsa-key-1";

    private static final KeyPair KEYS = makeKeyPair();

    private static KeyPair makeKeyPair() {
        try {
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    @Bean
    JwtEncoder jwtEncoder() {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) KEYS.getPublic())
                .privateKey((RSAPrivateKey) KEYS.getPrivate())
                .keyID(KID)
                .build();

        return new NimbusJwtEncoder(
                new ImmutableJWKSet<>(new JWKSet(jwk))
        );
    }

    // Real JwtDecoder added in the next subsection.
}
```

This is a **test-only** `@TestConfiguration`. In real applications, Resource Servers normally hold only public keys/JWKS for verification and never possess the Identity Provider's private key. Having both in tests lets us construct valid and invalid tokens cleanly without calling an IdP.

### 8.2. Real `JwtDecoder` with issuer/audience and timestamps

Add to `LocalJwtTestConfig` above:

```java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Bean
JwtDecoder jwtDecoder() {
    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(
                    (RSAPublicKey) KEYS.getPublic())
                    .build();

    OAuth2TokenValidator<Jwt> issuerAndTimestamp =
            JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains(AUDIENCE)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                        "invalid_token",
                        "Unexpected audience",
                        null));
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    issuerAndTimestamp, audience));
    return decoder;
}
```

**Points to understand:**

1. `NimbusJwtDecoder.withPublicKey(...)` verifies the JWS signature using the RSA public key and configured/supported algorithms. Tests sign tokens with the matching private key.
2. `JwtValidators.createDefaultWithIssuer(...)` combines default timestamp validators with the issuer validator per Spring Security's API. Clock skew tolerance and defaults can vary across versions; keep expiry test offsets wide enough for stability.
3. Audience **must not be assumed automatic just because a token contains `aud`**. The example adds an `OAuth2TokenValidator<Jwt>` requiring the API's audience.
4. If the API also mandates `exp`, `nbf`, tenant, `client_id`, or token type, add validators checking **presence and values** rather than relying on validators that "check only if present."
5. Decoder errors must translate into authentication failures; a JWT with a bad signature or issuer must never silently become a valid principal.

We **do not mock `JwtDecoder`** in this example. Replacing the decoder with Mockito removes token verification from integration coverage.

### 8.3. Signing a compact JWS with full claims

In the test class, use `JwtEncoder` and a helper:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;

private String signedJwt(
        String subject,
        String scope,
        String issuer,
        List<String> audience,
        Instant issuedAt,
        Instant expiresAt) {

    JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject(subject)
            .audience(audience)
            .issuedAt(issuedAt)
            .expiresAt(expiresAt)
            .claim("scope", scope)
            .build();

    JwsHeader header = JwsHeader
            .with(SignatureAlgorithm.RS256)
            .keyId(LocalJwtTestConfig.KID)
            .build();

    return jwtEncoder.encode(
            JwtEncoderParameters.from(header, claims)
    ).getTokenValue();
}
```

This helper **does not inject a mock user into `SecurityContext`**. It simply produces a signed JWS string for the test to send in the HTTP header—the key contrast with `@WithMockUser` and `jwt()`.

Happy-path tokens typically use generous lifetimes:

```java
Instant now = Instant.now();
String token = signedJwt(
        "alice",
        "orders:read",
        LocalJwtTestConfig.ISSUER,
        List.of(LocalJwtTestConfig.AUDIENCE),
        now.minusSeconds(60),
        now.plusSeconds(600)
);
```

Give happy-path tests wide validity windows instead of 1–2 second expirations; CI runners experience scheduling delays. For expired tokens, set expiration **far in the past**, well outside clock skew.

## 9. JUnit 5: Separating Mock Users from Real Bearer Tokens in One Harness

A Spring Boot/MockMvc test harness should load the exact security config from Section 7 and test decoder from Section 8. Example using a minimal `TestApplication` to limit out-of-scope dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.oauth2.jwt.JwtEncoder;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        classes = JwtBearerSecurityIT.TestApplication.class
)
@AutoConfigureMockMvc(addFilters = true)
class JwtBearerSecurityIT {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({
            ApiSecurityConfig.class,
            OrderEndpoint.class,
            LocalJwtTestConfig.class
    })
    static class TestApplication {
    }

    @Autowired MockMvc mvc;
    @Autowired JwtEncoder jwtEncoder;

    // signedJwt(...) method from Section 8.3 and @Test methods below.
}
```

Snippets from Sections 7–9 combine into one test setup: `ApiSecurityConfig`, `OrderEndpoint`, and `LocalJwtTestConfig` belong in an appropriate test package, and `signedJwt(...)` is a helper on `JwtBearerSecurityIT`. Add remaining imports for each test. This is an **illustrative harness**; in a real application, prefer loading production security configuration and replacing only **key material/issuer/JWKS endpoints** with safe fixtures.

### 9.1. Test A: permitted mock user — proves authorization only

```java
import org.springframework.security.test.context.support.WithMockUser;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;

@Test
@WithMockUser(
        username = "alice",
        authorities = "SCOPE_orders:read"
)
void mockedIdentityCanAccessController()
        throws Exception {

    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("ORD-42"))
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

There is no `Authorization: Bearer` header in this request. The test proves the policy allows a principal with `SCOPE_orders:read` to reach the endpoint; it does not prove the Bearer filter or decoder works. It is a **valid test** for logic after identity is established.

### 9.2. Test B: `jwt()` post-processor does not verify signatures either

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void syntheticJwtAuthenticationPassesAuthorization()
        throws Exception {

    mvc.perform(get("/api/orders/ORD-42")
                    .with(jwt()
                            .jwt(builder -> builder
                                    .subject("alice")
                                    .claim("scope", "orders:read"))
                            .authorities(
                                    new SimpleGrantedAuthority(
                                            "SCOPE_orders:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

Here a synthetic `JwtAuthenticationToken` is injected directly by the post-processor. Although the Spring Security filter chain runs, no compact JWS forces `JwtDecoder` to verify a signature. Even `authorities(...)` was granted manually, so this also does not test the production converter's `scope`/`scp` mapping.

### 9.3. Test C: real signed JWT via `Authorization` header — positive path

```java
import java.time.Instant;
import java.util.List;

@Test
void validSignedBearerTokenPassesThroughRealFilter()
        throws Exception {

    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(
                            HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("ORD-42"))
            .andExpect(jsonPath("$.subject").value("alice"));
}
```

In Test C:

1. JUnit signs a JWT with the fixture's private key.
2. The request carries only the **token string** in `Authorization`; no mock user is attached.
3. The Spring Security filter chain extracts the token from the header.
4. `JwtDecoder` verifies the signature with the real public key and runs validators.
5. `JwtAuthenticationProvider`/converter builds `Authentication`/authorities from claims.
6. Authorization checks `SCOPE_orders:read`; the controller returns `subject`.

**What is proved:** the local-key JWT signature/claims/authorization flow works inside the test context's Spring Security Servlet filter chain. **What is not yet proved:** remote JWKS discovery, real TLS/IdP, token refresh, web server networking, and business ownership/database checks.

## 10. Negative Tests: You Cannot Test Only Valid JWTs

A security suite with only a `200` happy path is weak: the endpoint might be accidentally public, or the decoder mocked to accept any string. The negative cases below catch configurations that accept invalid tokens.

### 10.1. Missing Bearer token → 401

```java
@Test
void missingTokenReturns401() throws Exception {
    mvc.perform(get("/api/orders/ORD-42"))
            .andExpect(status().isUnauthorized());
}
```

In a default REST Bearer Resource Server, the response usually contains `WWW-Authenticate: Bearer`; if your contract requires that challenge, assert the header:

```java
import static org.hamcrest.Matchers.containsString;

mvc.perform(get("/api/orders/ORD-42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("Bearer")));
```

If a tokenless test returns `200`, check endpoint matchers, number of security chains, filter registration, and `permitAll`/`anonymous` rules before suspecting JWT cryptography.

### 10.2. Valid token lacking scope → 403

```java
@Test
void validTokenWithWrongScopeReturns403()
        throws Exception {

    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:write", // Missing orders:read
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isForbidden());
}
```

This tests an **authorization failure**: the token authenticated cleanly, yet lacks `SCOPE_orders:read`. If you get `401`, check issuer/audience/key/expiry first because authentication may have failed; if you get `200`, check matchers or converters granting unintended authorities.

### 10.3. Wrong-issuer token → 401

```java
@Test
void wrongIssuerReturns401() throws Exception {
    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            "https://other-issuer.example.test",
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isUnauthorized());
}
```

The RSA signature **is still valid** because the same test private key signed it. This isolates the rule: even with a valid signature, an unapproved issuer must be rejected.

### 10.4. Wrong-audience token → 401

```java
@Test
void wrongAudienceReturns401() throws Exception {
    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of("other-api"),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isUnauthorized());
}
```

Audience is easy to miss: a validly signed JWT issued by the same issuer for **another API** must not automatically work against this API. This guards Section 8.2's custom audience validator. Without that validator, the happy path stays green while this negative test catches acceptance of wrong-audience tokens.

### 10.5. Expired token → 401

```java
@Test
void expiredTokenReturns401() throws Exception {
    Instant now = Instant.now();
    String token = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(10_800),  // issued 3 hours ago
            now.minusSeconds(7_200)    // expired 2 hours ago
    );

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + token))
            .andExpect(status().isUnauthorized());
}
```

Expiring **two hours** prior avoids flakiness from clock skew of a few dozen seconds. For contracts requiring exact boundary handling around `exp`/`nbf`, use a controllable clock or dedicated validator test rather than live CI timing.

### 10.6. Tampered-signature token → 401

A clean way to craft a JWS with a bad signature **while preserving valid three-part structure** is to sign normally and then flip one bit in the signature bytes:

```java
import java.util.Base64;

private String corruptSignature(String signedJwt) {
    String[] parts = signedJwt.split("\\.");
    if (parts.length != 3) {
        throw new IllegalArgumentException("Expected compact JWS");
    }

    byte[] signature = Base64.getUrlDecoder()
            .decode(parts[2]);
    signature[0] ^= 0x01;

    String brokenSignature = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(signature);

    return parts[0] + "." + parts[1] + "." + brokenSignature;
}

@Test
void invalidSignatureReturns401() throws Exception {
    Instant now = Instant.now();
    String valid = signedJwt(
            "alice",
            "orders:read",
            LocalJwtTestConfig.ISSUER,
            List.of(LocalJwtTestConfig.AUDIENCE),
            now.minusSeconds(60),
            now.plusSeconds(600)
    );
    String tampered = corruptSignature(valid);

    mvc.perform(get("/api/orders/ORD-42")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer " + tampered))
            .andExpect(status().isUnauthorized());
}
```

This directly proves that **tokens without valid signatures are rejected**, rather than only checking issuer or scopes. Avoid trying to "edit payload keeping original signature" via naive string replace that may not match real JSON serialization; flipping a bit in the signature bytes produces an intentional signature failure fixture.

### 10.7. Future tokens, missing required claims, unsupported algorithms

When required by policy, also add:

- Future `nbf` (beyond allowed clock skew) → `401`.
- Token missing `exp` if policy **mandates** expiry → `401` via custom validator.
- Token with malformed `aud` or multiple audiences → verify real rules.
- Token carrying role/scope claims in a different format from production → verify converter does not over-grant permissions.
- JWS signed with another key, disallowed `alg`, or `kid` with no matching key → `401`.
- `iss` looking textually similar yet representing an untrusted URL/tenant → `401` per configured validator.

Some validations run only if you **explicitly configure** them (e.g., required audience, token type, tenant); never assume the name `JwtDecoder` automatically enforces all business claims.

## 11. Reading `401` and `403` Outcomes as Diagnostic Signals

```mermaid
flowchart TD
    A["HTTP request to protected endpoint"] --> B{"Has Bearer token?"}
    B -->|No| U["401: missing credentials"]
    B -->|Yes| C{"Can filter read token?"}
    C -->|No| E["401 or custom entry point"]
    C -->|Yes| D{"Signature/exp/iss/aud valid?"}
    D -->|No| F["401: invalid_token"]
    D -->|Yes| G["Authentication constructed"]
    G --> H{"Has required authority?"}
    H -->|No| I["403: access_denied"]
    H -->|Yes| J{"Ownership/tenant rule holds?"}
    J -->|No| K["403 or 404 per API contract"]
    J -->|Yes| L["Controller/service executes"]
```

| Observation | Check first | Do not do |
| --- | --- | --- |
| Tokenless request returns 200 | Matcher, `permitAll`, `addFilters=false`, filter chain order | Blame JWT signatures. |
| Bad-signature token returns 200 | Mocked decoder, `jwt()` post-processor, bypassed filter | Claim JWT is protected. |
| Valid token returns 401 | Key pair mismatch, issuer/aud/time, header format | Disable issuer/audience validation to pass. |
| Valid token with wrong scope returns 401 | Authentication may fail before authorization | Change expected status to 401 without investigating. |
| Valid token with wrong scope returns 200 | Overly broad matcher, `permitAll`, over-granting converter | Add fake authorities in test. |
| Valid token with right scope returns 403 | `ROLE_`/`SCOPE_` mix-up, method security, ownership rule, CSRF on POST | Turn off all filters. |
| Request to another route unprotected | Multiple `SecurityFilterChain`s, ordering, route exclusions | Assume one `/api/orders` test covers every endpoint. |

**Do not assert the full `WWW-Authenticate` message verbatim across versions** unless exact wording is part of a strict contract; error descriptions can change across Spring Security configs. For security-critical APIs, assert status, challenge scheme, and published fields while avoiding exposing internal validation details.

## 12. Scope/Role Mapping: Positive and Negative Tests Must Go Together

Spring Security's default JWT converter reads scopes from `scope` or `scp` and prepends `SCOPE_`. Other IdPs place permissions in structures like:

```json
{
  "sub": "alice",
  "scope": "orders:read orders:write",
  "realm_access": {
    "roles": ["order-admin"]
  }
}
```

Never assume Spring Security automatically turns `realm_access.roles` into `ROLE_order-admin` or maps proprietary role claims. If production uses a custom `JwtAuthenticationConverter`, test:

1. Valid token with only `scope=orders:read` → GET permitted.
2. Valid token with only `scope=orders:write` → GET gets `403`.
3. Valid token with roles but no read scope → outcome per policy, never auto-granted read.
4. Token with whitespace/multi-value `scope` → converter parses properly.
5. Validly signed token missing a required claim → authentication or authorization failure at the right gate.
6. Token with an unauthorized tenant claim → cannot read another tenant's data.

### 12.1. Why doesn't `jwt().authorities(...)` protect the converter?

`jwt().authorities(...)` assigns test-chosen authorities directly, **skipping the production decoder and converter**. It is good for decoupling authorization rules from claim mapping. To protect real mapping, send a signed token with valid/invalid claims via the Bearer header and let the filter/provider/converter run.

### 12.2. `hasRole` vs. `hasAuthority`

`hasRole("ADMIN")` normally checks `ROLE_ADMIN`; `hasAuthority("SCOPE_orders:read")` checks the literal scope authority. An API can combine roles and scopes per policy, provided conventions are explicit and both token conversion and service rules are tested. Never write `@WithMockUser(roles="ADMIN")` and assume real IdP JWTs will yield `ROLE_ADMIN` without a configured mapping.

## 13. Ways Real Filters Accidentally Stop Running

### 13.1. `@AutoConfigureMockMvc(addFilters = false)`

Example:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class ControllerOnlyTest {
    // ...
}
```

This option prevents auto-configuration from adding servlet filters to `MockMvc`. It can suit **controller-only** tests when another security suite exists, yet is **invalid** for claiming Spring Security blocked forged tokens.

Never "fix" a `401`/`403` test into `200` by disabling filters and calling it a bugfix. Investigate the true authentication/authorization cause. For security tests, use default `@AutoConfigureMockMvc` or explicit `addFilters = true`.

### 13.2. `MockMvcBuilders.standaloneSetup` does not load the full security context

Example:

```java
MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrderEndpoint())
        .build();
```

This can test controller mappings, yet does not automatically include production's `SecurityFilterChain`. To test security through the Spring MVC context:

```java
MockMvc mvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` is a Spring Security Test helper requiring a context with the real `FilterChainProxy`. Calling it alone still proves nothing about real decoding if `JwtDecoder` is mocked or the chain matcher is wrong.

### 13.3. `@WebMvcTest` loads only an MVC slice

`@WebMvcTest(OrderEndpoint.class)` suits web-layer tests, yet may omit services, decoders, and full production configurations. If you write:

```java
@WebMvcTest(OrderEndpoint.class)
class OrderEndpointSliceTest {

    @Autowired MockMvc mvc;
    @MockitoBean JwtDecoder jwtDecoder;
}
```

the test can check web-slice MVC/security contracts, yet with a mocked decoder **no real signature verification occurs**. `@MockitoBean` is the newer Spring Framework 6.2+ override API; older Spring Boot versions used `@MockBean`. Pick the annotation matching your actual version rather than copying snippets blindly.

Do not turn `@WebMvcTest` into a mock-laden pseudo-full-context and call it end-to-end authentication. Keep narrow MVC/authorization tests clearly separated from full filter/JWT verification tests.

### 13.4. Multiple `SecurityFilterChain`s and request matchers

When an application defines:

```text
/public/**       -> chain A: permitAll
/api/admin/**    -> chain B: admin access
/api/**          -> chain C: JWT resource server
```

chain ordering, `securityMatcher`, and `requestMatchers` can route requests into an unintended chain. A bad-signature token may never be verified if its path falls into a public chain. Write a **route matrix**: every protected endpoint must reject anonymous and invalid tokens—not just one representative GET.

Likewise, when a custom filter applies only to a specific servlet path, test the real production URL and method; do not hit a path outside the security matcher and conclude the decoder is leaking tokens.

### 13.5. Never accidentally apply a mock identity to negative tests

Do not put `@WithMockUser` at the **class level** when methods underneath must prove "missing Bearer returns 401," unless tests explicitly reset/anonymize context per framework rules. A test-supplied principal changes behavior relative to an unauthenticated request.

Guidelines to prevent false-green tests:

- Start every negative token test with an **unmocked security context**.
- Send only the Bearer header under test.
- Verify the filter chain is registered.
- Assert status and, when required, the Bearer challenge.
- Never combine `jwt()`/`user()` on the same request when testing token validation.

## 14. Real JWKS via a Mock HTTP Server: From Fixed Key to Key Resolution

Section 8's decoder used a directly supplied test RSA public key. That tests cryptographic signatures and claims, yet **does not test fetching JWKS** from a URL, `kid`-based key lookup, caching, or rotation.

In production, JWT Resource Servers commonly obtain public keys from a **JSON Web Key Set (JWKS)**. The JWT carries `kid` in its JWS header, and the decoder selects the verification key matching `kid` and trusted algorithms.

```mermaid
flowchart LR
    C["Bearer token (kid=key-1)"] --> D["NimbusJwtDecoder"]
    D --> J["HTTP GET mock JWKS endpoint"]
    J --> K["JWK Set: RSA public keys"]
    K --> D
    D --> V["Verify signature + issuer/audience/exp"]
    V --> A["JwtAuthenticationToken"]
```

### 14.1. Creating a JWKS containing only public keys

Using the same RSA test key material:

```java
RSAKey jwkWithPrivateKey = new RSAKey.Builder(publicKey)
        .privateKey(privateKey)
        .keyID("local-it-rsa-key-1")
        .build();

String publicJwks = new JWKSet(
        jwkWithPrivateKey.toPublicJWK()
).toString();
```

**Put only the public JWK in the HTTP JWKS response.** Never serialize private JWK parameters onto a test endpoint; confirm responses contain no `d`, `p`, `q`, or other RSA private parameters.

### 14.2. Stubbing a JWKS URL and fetching over HTTP with a real decoder

Standalone MockWebServer example:

```java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody(publicJwks));

String jwkSetUri =
        server.url("/oauth2/jwks").toString();

NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri(jwkSetUri)
        .build();

decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(
                        "https://issuer.example.test"),
                audienceValidator));

Jwt jwt = decoder.decode(validSignedJwt);
assertThat(jwt.getSubject()).isEqualTo("alice");

RecordedRequest jwksRequest =
        server.takeRequest(3, TimeUnit.SECONDS);
assertThat(jwksRequest).isNotNull();
assertThat(jwksRequest.getMethod()).isEqualTo("GET");
assertThat(jwksRequest.getRequestUrl().encodedPath())
        .isEqualTo("/oauth2/jwks");
```

This is a **standalone illustration**, assuming `server`, `publicJwks`, `audienceValidator`, `validSignedJwt`, and corresponding imports are prepared. An end-to-end filter/JWKS test can swap Section 8's decoder bean for this implementation and send the `Authorization` header through MockMvc.

**Added coverage:** beyond signature and claim verification, the real decoder fetched public keys from a simulated HTTP JWKS endpoint. **Still unproved:** production IdP TLS, OIDC discovery, live provider availability, token refresh, or key rotation under deployment cache policies.

### 14.3. `issuer-uri` and `jwk-set-uri` are not synonymous

A Resource Server can:

- Use `issuer-uri` to run discovery against a metadata endpoint and establish issuer policy.
- Use `jwk-set-uri` directly to download JWKS without startup discovery.
- Combine issuer/audience configurations and validators per framework version capabilities.

If a test builds its decoder via `withJwkSetUri`, it **does not prove discovery from `issuer-uri`**. To test discovery, serve valid metadata from a stub/IdP and configure the app via the discovery path. Tokens signed with a test key require no Internet call to an IdP when the public key is injected or served locally.

### 14.4. Key rotation and `kid`

A JWKS can publish multiple RSA public keys with distinct `kid` values. When an IdP rotates keys:

1. Old tokens signed with key A remain valid until expiry per policy.
2. New tokens carry `kid` B and use private key B.
3. JWKS publishes both A and B during the transition window if needed.
4. The Resource Server refreshes/caches keys according to library and configuration behavior.

Rotation tests must manage decoder caches and JWKS response ordering explicitly; never assume every JWT request re-fetches JWKS. A unit test holding two local public keys without fetching JWKS does not guard network/cache refresh. For hard-to-reproduce rotations, split tests by risk across unknown `kid`, decoder cache, refresh behavior, and provider contracts.

## 15. Session Login, Basic Auth, and Opaque Tokens: The Same Principle Applies

The title contrasts **mock users with tokens through real filters**, yet the principle "a mock principal does not prove credentials were verified" applies to other mechanisms too:

| Mechanism | Convenient mock path | More realistic credential-verification path |
| --- | --- | --- |
| Session/form login | `@WithMockUser`, `user()` | Submit real form login, run authentication manager, check cookie/session and CSRF per policy. |
| HTTP Basic | `@WithMockUser` | Send `Authorization: Basic ...`, let `BasicAuthenticationFilter` and `AuthenticationProvider`/`PasswordEncoder` run. |
| JWT Bearer | `jwt()` post-processor | Send compact JWS in Bearer header through real decoder and validators. |
| Opaque bearer token | `opaqueToken()` post-processor | Send token in Bearer header through real `OpaqueTokenIntrospector`/HTTP introspection per config. |
| OAuth2 login/OIDC | Mock OAuth2 login user/context | Redirect/authorization-code/token exchange and ID token validation via test/sandbox IdP. |

### 15.1. Opaque tokens are not verified with `JwtDecoder`

An opaque access token typically lacks three JWS parts for offline decoding. A Resource Server can call an OAuth2 introspection endpoint to determine whether the token is active along with its scopes and metadata. Using `opaqueToken()` creates a synthetic `BearerTokenAuthentication`, which proves nothing about real HTTP introspection.

When verifying opaque token integration, use an HTTP provider/introspection stub server, a real introspector, and test:

- Active token with right scope → accepted.
- Inactive/revoked token → `401`.
- Introspection endpoint errors / network timeouts → handled per policy.
- Missing scope → `403`.
- Proper client authentication to the introspection endpoint without logging secrets.

Never use JWT signature tests to stand in for opaque-token introspection: they are fundamentally different token models.

### 15.2. `@WithMockUser` does not check passwords

For Basic or form login, `@WithMockUser(username="alice")` never exercises `PasswordEncoder`, user lookup, MFA, session fixation protection, or account lockout. It remains very useful for testing **post-login permissions**, while login/authentication flows need dedicated tests when in scope.

## 16. Spring WebFlux Does Not Use the Servlet Filter Chain

In the reactive WebFlux stack, Spring Security uses `SecurityWebFilterChain`, reactive web filters, and `ReactiveJwtDecoder`; it **does not** use Servlet MVC's `BearerTokenAuthenticationFilter`.

Spring Security Test provides:

```java
webTestClient
        .mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice")
                        .claim("scope", "orders:read")))
        .get()
        .uri("/api/orders/ORD-42")
        .exchange()
        .expectStatus().isOk();
```

`mockJwt()` is a post-processor creating a **mock** authentication in reactive tests. It helps test authorization/handlers, not verifying compact JWS strings via a real `ReactiveJwtDecoder`.

To test real tokens in WebFlux:

- Configure a real `SecurityWebFilterChain` and `ReactiveJwtDecoder` with test public keys/JWKS/validators.
- Send `Authorization: Bearer <signed JWT>` via `WebTestClient` instead of `mockJwt()`.
- Test valid signatures, issuer/audience/expiry, and scopes as `200`/`401`/`403` cases.
- When real HTTP sockets are needed, use `WebTestClient.bindToServer()` against `RANDOM_PORT`; for mock-bound clients, explicitly note the lack of network transport.

Never copy a Servlet `@AutoConfigureMockMvc` test into WebFlux and claim the Reactive Security chain was tested. The frameworks have distinct auth conversion and lifecycles; tests must match the app's real stack.

## 17. Protecting Access to Real Resources, Not Stopping at Scopes

A valid token with `orders:read` **does not mean the user can view every order**.

Suppose PostgreSQL stores:

```text
Order ID  | Tenant | Owner
----------|--------|------
ORD-001   | T-A    | alice
ORD-002   | T-A    | bob
ORD-003   | T-B    | carol
```

A validly signed JWT for Alice:

```json
{
  "iss": "https://issuer.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant": "T-A"
}
```

passes endpoint-level `hasAuthority("SCOPE_orders:read")`, yet the service/repository must still enforce ownership and tenant isolation. **Having the right scope does not equal permission for every ID.**

### 17.1. Data-level authorization test matrix

| Token | Resource | Expected outcome | What it guards |
| --- | --- | --- | --- |
| Alice, tenant A, read scope | Alice's ORD-001 | HTTP `200` | Happy path. |
| Alice, tenant A, read scope | Bob's ORD-002 | `403`/`404` per policy | Object-level authorization. |
| Alice, tenant A, read scope | Tenant B's ORD-003 | `403`/`404` per policy | Tenant isolation. |
| Alice, tenant A, no read scope | ORD-001 | `403` | Endpoint-level scope. |
| Bad-signature token with "right" sub/tenant | Any order | `401` | Never trust unverified claims. |
| Anonymous | Any protected order | `401` | Deny uncredentialed access. |

**Note:** Section 7's `OrderEndpoint` controller returned only `orderId` and `subject` without querying a DB or checking ownership. That works for isolating **filter + JWT validation**, but is **not a complete production implementation for protecting order data**. Real work requires service/repository authorization using the verified principal and real data.

### 17.2. Integration testing with PostgreSQL Testcontainers

To prove object-level access control:

1. Use `@SpringBootTest + @AutoConfigureMockMvc` with the real security chain and decoder.
2. Use PostgreSQL Testcontainers with real schema/migrations and fixtures for three orders across distinct tenants and owners.
3. Sign a test JWT for Alice with tenant A and `orders:read`.
4. Send the Bearer header to the real API for each order.
5. Assert Alice reads ORD-001 and **cannot read ORD-002/ORD-003** (matching the 403 or 404 contract).
6. Confirm responses leak none of Bob's or tenant B's data and produce no unauthorized side effects.

Example explicitly scoped repository query:

```java
Optional<PurchaseOrder> findByIdAndTenantIdAndOwnerId(
        UUID id, String tenantId, String ownerId);
```

This illustrative Spring Data JPA method assumes the entity defines `tenantId` and `ownerId`. Never rely on `repository.findById(id)` and return the order once scope passes without checking tenant/owner. If admins can view across owners per business rules, model that policy explicitly and test both allowed and disallowed access.

### 17.3. Never let test transactions mask outcomes

For services writing audits or outbox rows when reading or updating orders, note that `@Transactional` on a MockMvc test causes the service to join the test-managed transaction. Assertions may see **uncommitted** rows, and rolling back at the end does not prove business commits are durable.

When testing only JWT security filters, no DB is needed. When testing that unauthorized users **cause zero side effects**, observe the DB/broker at the proper transaction boundary using unique fixture IDs, and avoid mocking repositories when data boundaries are under test.

### 17.4. Method security and self-invocation

If the app uses `@EnableMethodSecurity`/`@PreAuthorize`, services must run through real Spring proxies so security advice triggers. Calling `new Service()` manually or self-invoking within the same class can bypass proxy advice in certain designs.

Thus `@WithMockUser` on a direct unit call to a service method does not necessarily protect the production proxy policy. When proving method security works, invoke the Spring bean from outside the proxy with realistic principals/tokens and include negative tests.

## 18. Real MockMvc Filters Still Differ from Real HTTP Sockets

A `@SpringBootTest(MOCK) + @AutoConfigureMockMvc` test exercises the Spring Security filter chain without opening a real HTTP port. When you need to verify the embedded server, cookies, HTTP parsing, sessions, proxy headers, or network/TLS behavior, run:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RealHttpJwtIT {

    @LocalServerPort int port;

    @Autowired TestRestTemplate http;

    @Test
    void bearerHeaderTravelsOverHttpSocket() {
        String token = signedTestToken();

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);

        ResponseEntity<String> response = http.exchange(
                "http://localhost:" + port + "/api/orders/ORD-42",
                HttpMethod.GET,
                new HttpEntity<>(headers),
                String.class
        );

        assertThat(response.getStatusCode().value()).isEqualTo(200);
    }
}
```

This assumes `signedTestToken()`, decoder/test keys, and Spring Security config are wired into the real HTTP test context, `TestRestTemplate` is configured for your Spring Boot version, and `HttpHeaders`, `HttpMethod`, `HttpEntity`, `ResponseEntity`, and `LocalServerPort` are imported. `RANDOM_PORT` sends requests over a socket to the local embedded server; it **does not verify** HTTPS/TLS, ingress, load balancers, or live IdPs.

If security policies depend on forwarded headers or proxy authentication, test in an environment simulating that proxy. Never treat a valid local token over plaintext HTTP as proof of production HTTPS transport security.

## 19. Fixtures and CI Stability for Token Validation

### 19.1. Generate RSA keys in tests, never use production private keys

A sound test suite:

- Generates test RSA key pairs at runtime or manages non-sensitive test keys per project policy.
- Shares the exact same key pair between encoder and decoder within the **same test context**; never regenerate random keys separately for signing and decoding.
- Uses fixed `kid`/issuer/audience in tests, avoiding external JWKS servers when unnecessary.
- Never prints raw compact JWTs or private keys to test logs or artifacts; even test tokens can model sensitive claim patterns.
- Never configures the decoder to skip signature verification just to turn tests green.

### 19.2. Reducing flakiness in `exp`/`nbf` timestamps

Never create a JWT expiring in 1 second and hope JUnit/CI finishes fast enough. Use wide margins:

| Case | Suggested fixture | Reason |
| --- | --- | --- |
| Valid token | `iat` 1 minute ago, `exp` 10 minutes ahead | Safe buffer for CI scheduling. |
| Expired token | `iat` 3 hours ago, `exp` 2 hours ago | Well clear of multi-second clock skew. |
| Not-before future | `nbf` 2 hours ahead, `exp` 4 hours ahead | Separates not-yet-valid from expiry. |
| Wrong issuer | Properly signed and unexpired | Confirms only the issuer validator rejects it. |
| Wrong audience | Properly signed and unexpired | Confirms the audience validator rejects it. |
| Wrong signature | Corrupt only signature bytes | Isolates crypto failure from claim errors. |

When testing exact 1-second boundaries, use a validator accepting an injected `Clock` or controllable clock source; avoid depending on CI machine wall clocks, especially across runners with varying timezones or clock sync.

### 19.3. Never reuse principals across tests

Spring Security Test includes test execution listeners that manage security context lifecycles, yet manually modifying `SecurityContextHolder` without clearing it causes contamination, especially on shared threads. Never share a mutable `SecurityContext` or global test user. Clean up manual changes in `@AfterEach` or via framework listeners; never place class-level `@WithMockUser` over negative JWT tests.

### 19.4. Do not require Docker for simple signature checks

Testing local RSA JWT/issuer/audience/scope with MockMvc **does not require Testcontainers**. Only when verifying PostgreSQL ownership/tenant isolation, Kafka audit/outbox, or a containerized Identity Provider should you start those containers and assert **at those boundaries**.

Never attach a broker or database to every 401 test just to "increase integration"; it slows CI and adds failure points without helping verify token decoding.

### 19.5. Protecting information in logs

When login or token tests fail, log only:

- Test name, route/method, expected/actual status.
- Error category: missing bearer, invalid signature, expired, wrong issuer/audience, missing authority.
- Active Spring Security configuration/profile (without secrets).
- Harmless JWT header `alg`/`kid` metadata when needed for diagnostics—never the full token.
- Request correlation ID, without dumping PII-bearing claims arbitrarily.

When storing mock IdP/JWKS request journals, redact tokens, credentials/client secrets, session cookies, and user data, and enforce appropriate retention and artifact access rules.

## 20. Diagnosing Failures by Security Layer

A failing security integration test must be categorized accurately: **request matcher**, **filter chain**, **token decoder**, **claim validator**, **authority mapping**, or **resource authorization**?

| Symptom | Where to look first | Clues and investigation steps |
| --- | --- | --- |
| Anonymous gets `200` | Is the endpoint protected? | Check `anyRequest`, `requestMatchers`, `securityMatcher`, `@Order`, and `addFilters`. |
| `@WithMockUser` green, real Bearer JWT gets `401` | Decoder/signature/issuer/audience/time | Mock user skipped credential validation; inspect root cause and token fixture. |
| `jwt()` post-processor green, real Bearer JWT gets `403` | `JwtAuthenticationConverter` | Does `scope` map to `SCOPE_orders:read`? Did the post-processor assign authority manually? |
| Wrong-signature token gets `200` | Is the decoder real? | Check `@MockitoBean JwtDecoder`, post-processors, filter chains, and negative tests. |
| Valid signature, wrong issuer gets `200` | Issuer validator | Are `JwtValidators.createDefaultWithIssuer`/custom validators attached to the real decoder? |
| Valid signature, wrong audience gets `200` | Audience validator | Never assume audience is checked automatically; add validator if API requires it. |
| Expired token gets `200` | Time validator/clock | Are expirations checked? Is `exp` typed properly? Is a mock context bypassing it? |
| Valid token gets `401` | Key ID, public key, token format, issuer, audience | Verify matching key pair, RS256, `kid`, timestamps, Bearer header; do not disable validators. |
| Valid token gets `403` | Authorization rule | Right `SCOPE_`/`ROLE_`? Method security, ownership rule, or CSRF on POST? |
| JWKS JWT test never fetches key | Decoder caching? Using `jwk-set-uri`? | Direct-public-key decoders never fetch; JWKS cache changes HTTP request counts. |
| Passes localhost, fails sandbox | Live IdP config differs from fixture | Compare issuer, audience, algorithm allowlist, JWKS rotation, claims, network/TLS. |
| Fails only in CI near expiry | Clock/skew or short token validity | Set `exp` far enough from now; record clock source/versions. |
| Alice reads Bob's order | Object-level authorization / DB query | Check owner/tenant filters and control data; right scope **is not enough**. |

### 20.1. 7-step triage workflow for unexpected JWT test statuses

1. **Check the request:** Are method, path, and `Authorization` header right; are `@WithMockUser` or `jwt()` accidentally active on a negative test?
2. **Check the filter chain:** `@AutoConfigureMockMvc(addFilters = true)`, chain matches the endpoint, no accidental `permitAll`.
3. **Check the decoder bean:** Real `NimbusJwtDecoder` or Mockito? Does it hold the test's real public key or JWK URL?
4. **Check signature/algorithm:** Matching key pair and `kid`, RS256, malformed compact JWS, and tampered signature.
5. **Check validators:** `exp`, `nbf`, `iss`, `aud`, required claims, and clock skew.
6. **Check authority conversion:** Do `scope`/`scp`/custom claims map to the expected `GrantedAuthority` values?
7. **Check deeper authorization:** Method security, owner/tenant scope, transaction/data sources, and response policy.

Change implementation or test expectations only after classifying the cause. Never turn `403` into `200` by disabling CSRF/filters, and never turn `401` into `403` just to pass if the token was never verified.

### 20.2. Enable security logging only under control

While investigating locally/in test, you can raise Spring Security logging:

```properties
logging.level.org.springframework.security=DEBUG
```

Never enable deep tracing or print raw request headers in CI against sensitive data without redaction. Logging "token expired" or "signature invalid" suffices for triage without printing the full bearer token. Resource server errors from the framework may intentionally withhold details from clients; keep diagnostics in **controlled test logs**, never expanding public error bodies just for debugging convenience.

## 21. Anti-Patterns Creating a False Sense of Security

1. **Using `@WithMockUser` and claiming JWTs are tested.** No token bytes or signature verification run.
2. **Using `jwt()` and assuming `JwtDecoder` executed.** Post-processors inject synthetic authentication directly.
3. **Sending a Bearer header while `@MockitoBean JwtDecoder` returns a dummy `Jwt`.** Tests partial wiring, not cryptography.
4. **Disabling filters via `addFilters=false`.** Broken tokens never hit the real auth path.
5. **Testing only valid tokens returning 200.** An accidentally `permitAll` endpoint stays green.
6. **Skipping tests for bad signatures, expiry, issuer, and audience.** Missing or disabled validators go unnoticed.
7. **Granting authorities manually and assuming scope mapping works.** `jwt().authorities(...)` hides converter bugs.
8. **Equating `ROLE_ADMIN` with `SCOPE_orders:read`.** Prefixes and claim semantics differ.
9. **Letting anyone with `orders:read` read any order.** Omits owner/tenant isolation.
10. **Putting `@WithMockUser` at class level over a negative token suite.** "No-credential" tests are no longer clean.
11. **Using production private keys in JUnit/CI.** Unnecessary and risks leaking critical keys.
12. **Putting 2-second token lifetimes into fixtures on shared CI.** Flaky under scheduling jitter.
13. **Ignoring JWKS/caching/rotation while claiming full IdP coverage.** Local public keys cover only a narrow slice.
14. **Applying Servlet `BearerTokenAuthenticationFilter` tests to WebFlux.** Their security stacks differ.
15. **Putting HTTPS in the issuer string and claiming TLS was tested.** `iss` is a claim, not a network connection.
16. **Dumping bearer tokens/PII via debug logging into CI artifacts.** Leaks security data.
17. **Calling a mocked-repository test an authorization/data-isolation integration test.** Provides zero proof scoped SQL runs on a real DB.
18. **Equating `flush`/in-transaction visibility with a real commit.** Observing post-transaction DB state requires checking the proper boundary.

## 22. Case-Based Exercises with Solution Guidance

### Scenario A — `@WithMockUser` is green, yet tampered tokens pass

The team has:

```java
@WithMockUser(authorities = "SCOPE_orders:read")
@Test
void readsOrder() {
    // Expect 200
}
```

In production, the app is accidentally misconfigured to skip JWT signature checks, yet the unit test stays green.

**Question:** Is the existing test wrong? What should be added?

**Guidance:** The original test remains valid for its narrow claim ("a user with authority may read an order"), yet it does not guard token validation. Add full-filter tests with a valid Bearer JWT and negative cases for bad signature, expired token, wrong issuer, and wrong audience returning 401. Keep the mock-user test—**rename it and stratify your claims** accurately.

### Scenario B — Valid token returns 403 even though `@WithMockUser(roles="ADMIN")` passes

Spring Security rule:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders:read")
```

Mock user test uses:

```java
@WithMockUser(roles = "ADMIN")
```

**Question:** Does `ROLE_ADMIN` automatically equal `SCOPE_orders:read`?

**Guidance:** Not automatically. Use `@WithMockUser(authorities="SCOPE_orders:read")` to test the scope rule; with real JWTs, test converter mapping from `scope/orders:read`. If business rules require ADMIN always to have read access, express that **in the policy** and test admin access without fake token shortcuts.

### Scenario C — Properly signed JWT issued for another API

JWT:

```json
{
  "iss": "https://issuer.example.test",
  "aud": ["billing-api"],
  "sub": "alice",
  "scope": "orders:read"
}
```

The team thinks a valid issuer and signature suffice to view orders.

**Guidance:** Audience identifies which resource the token was issued for. The orders API requires `aud` to include `orders-api`; add an audience validator and test that a validly signed token with the right scope but wrong audience returns 401. Never conflate audience validation with role mapping.

### Scenario D — Expired token still accepted by `jwt()` test

A test builds a synthetic `Jwt` with a past `exp` and uses `jwt()`, and still gets 200.

**Question:** Should you fix the test or fix `JwtDecoder`?

**Guidance:** `jwt()` injects authentication directly without calling the decoder. To prove expiration validation, sign a compact JWS with `exp` far in the past, send `Authorization: Bearer ...` through the filter, and assert 401. Reserve `jwt()` for tests that only need a simulated principal.

### Scenario E — Getting 200 after `@AutoConfigureMockMvc(addFilters=false)`

Initially, a bad-signature JWT returned 401. Someone added `addFilters=false` and saw the controller return 200 in tests that had a mock security context.

**Guidance:** That is not a bugfix—it disabled the security path under test. Re-enable filters and inspect the public key, token fixture, decoder, and validators. If controller-only tests are desired, isolate them in a separate class/group and never call them JWT verification integration tests.

### Scenario F — Real `JwtDecoder` passes, yet JWKS key rotation fails

Tests use `NimbusJwtDecoder.withPublicKey(publicKeyA)`; production downloads JWKS containing keys A and B, yet new tokens with `kid=B` fail.

**Guidance:** Local-key decoders never exercise JWKS fetching, caching, or `kid` resolution. Stand up a local JWKS server serving public JWKs A and B, configure the decoder with `withJwkSetUri`, and test token B. Verify cache refresh behavior for your framework version, and add provider contract/sandbox tests if rotation carries high risk.

### Scenario G — Alice has read scope yet views Bob's order

Alice's JWT is validly signed, the endpoint enforces `hasAuthority("SCOPE_orders:read")`, and the service calls `repository.findById(id)` without checking ownership.

**Guidance:** Successful authentication and scope-level authorization **are insufficient** for object-level authorization. Use PostgreSQL Testcontainers with orders across multiple owners/tenants, and test Alice's Bearer JWT reading Bob's or Tenant B's order—expecting 403 or 404 per policy. Fix the query/service scoping rather than adding more roles.

### Scenario H — Test fails sporadically only in CI

Valid tokens use `exp=now+1s`, and RSA key pairs are generated separately in two places, causing some suites to mismatch encoder and decoder.

**Guidance:** Manage one consistent test key pair per context, give valid tokens generous lifetimes, and put negative expired tokens far in the past. When failures occur, separate bad signature from expiry via exception category without printing raw JWTs into CI logs.

### Scenario I — 401 JWT error mistaken for missing permission

A JWT has `scope=orders:read` yet the wrong `iss`. A developer loosens authorization rules instead of fixing the issuer.

**Guidance:** `401` means credentials were rejected under the sample policy before reaching authority checks. Only when the JWT verifies cleanly and lacks `SCOPE_orders:read` should you normally see `403`. Isolate each negative condition independently to diagnose the exact layer.

### Comprehensive practice exercise: Designing an evidence matrix

For `GET /api/orders/{id}` and `POST /api/orders`:

1. **Mock identity tests:** Use `@WithMockUser` to guard GET/POST permissions with valid/invalid authorities. Name tests clearly as authorization with mock identities.
2. **JWT post-processor tests:** Use `jwt()` to test handlers reading `sub` and custom principal claims **without** requiring signatures.
3. **Bearer JWT cryptographic tests:** Generate a test RSA key pair, configure a real `NimbusJwtDecoder`, sign valid tokens, and send headers. Assert valid GET → 200, missing token → 401, wrong scope → 403, and wrong issuer/audience/expired/tampered signature → 401.
4. **JWT mapping tests:** Send JWT claims `scope=orders:read` and custom scopes/roles, verifying the real authority converter never grants out-of-policy permissions.
5. **JWKS tests:** Serve public JWK via MockWebServer/WireMock; let the real decoder fetch JWKS, verify `kid`-tagged tokens, and assert the HTTP JWKS request.
6. **Data ownership tests:** Use PostgreSQL Testcontainers with Alice/Bob and Tenant A/B; Alice's token cannot read others' orders and responses leak no data.
7. **Real HTTP smoke:** When needed, run `RANDOM_PORT` and send Bearer headers over a socket for server/transport evidence.
8. **Security-negative gates:** Confirm authentication suites never set `addFilters=false`, never mock the decoder, and never place class-level `@WithMockUser` over negative cases.

For every case, specify **Given – When – Then**, stating keys/issuer/audience/clock, real vs. mocked beans/filters, expected HTTP status, DB/broker side effects (if any), what remains unproved, and test lifetime bounds.

## 23. Checklist Before Publishing JWT Integration Test Results

- [ ] Distinguished **authentication** and **authorization** in test objectives and naming.
- [ ] `@WithMockUser` tests are described strictly as testing **mock identities**, never claiming token verification.
- [ ] `jwt()` tests are never misconstrued as exercising a real `JwtDecoder` or JWS signature verification.
- [ ] When sending Bearer headers, verified the filter chain covers the endpoint and `addFilters=true`.
- [ ] `JwtDecoder` is a real implementation (not Mockito) in tests claiming signature/claim verification.
- [ ] Test tokens are signed with a test private key paired with the decoder's test public key; zero production secrets.
- [ ] Asserted valid signed tokens pass and missing tokens return `401`.
- [ ] Asserted tokens with bad signature, issuer, audience, or expiry return `401` per policy.
- [ ] Added validators and negative tests for `nbf`/`exp`/tenant/token type whenever required by policy.
- [ ] Valid tokens lacking scope/authority return `403`, never confused with authentication failure.
- [ ] Verified `SCOPE_`/`ROLE_` conversion from real claims, not only authorities manually supplied via `jwt()`.
- [ ] No class-level mock user shadows missing-token or invalid-token tests.
- [ ] Security matchers and chain order protect all routes requiring auth; no accidental `permitAll`.
- [ ] If using CSRF/sessions/cookies, tested against real policies rather than disabling CSRF unconditionally.
- [ ] If testing JWKS, covered fetch/`kid`/caching/rotation within scope; acknowledged local public keys do not prove discovery.
- [ ] For WebFlux apps, used reactive security chains and real `ReactiveJwtDecoder` instead of Servlet filters.
- [ ] For opaque tokens, tested real introspection within scope rather than a JWT decoder.
- [ ] For data protection, tested owner/tenant isolation on a real DB with control rows; scopes alone are insufficient.
- [ ] DB transactions and fixtures are isolated, avoiding mistaking uncommitted writes for committed state.
- [ ] JWT fixtures use wide lifetimes, and negative expired tokens sit well clear of clock skew—no time flakiness.
- [ ] CI never stores raw JWTs, private keys, access tokens, session cookies, or PII; logs are redacted yet diagnosable.
- [ ] JUnit reports confirm actual execution of valid/invalid signature, expiry, issuer, audience, scope, and route-protection tests.
- [ ] Conclusions explicitly state the evidence tier: local test keys/MockMvc filter chain, JWKS stub, real HTTP server, or live IdP are **distinct levels of proof**.

## Conclusion

**Mock users** and **genuinely verified tokens** solve two different testing goals. `@WithMockUser`, `user()`, and `jwt()` inject principals and authorities cleanly to test controllers, authorization rules, or business logic once identity is known; they **do not** prove a bearer token passed signature and claim validation. Conversely, sending signed JWTs in `Authorization: Bearer ...` through a real Spring Security filter chain, `JwtDecoder`, and validators tests signature, `exp`, `iss`, `aud`, authority conversion, and `401` vs. `403`. Negative tests are essential evidence, not an optional extra beside happy paths. When JWKS, live Identity Providers, HTTP transport, sessions, PostgreSQL tenant/ownership, or Kafka audits matter, add the appropriate integration test at each corresponding boundary. A trustworthy CI suite does more than turn green: it makes explicit **how identity was created, which component verified credentials, and what the limits of that evidence are**.
