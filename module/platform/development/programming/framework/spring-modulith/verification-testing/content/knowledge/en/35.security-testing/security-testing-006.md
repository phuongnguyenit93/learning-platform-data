# Mocking an External Identity Provider by Contract

## 1. Mock the right boundary: what the identity provider returns and what the app must trust

In a Spring Modulith system, the `orders` module's public API may only be invoked with a valid bearer JWT carrying the `orders.approve` scope. The JWT is issued by an **external identity provider (IdP)**, yet module tests should not depend on a live IdP, external network, or active client secrets.

An important distinction between two testing approaches:

- **Mocking `JwtDecoder` to return a pre-built `Jwt`:** suitable when only internal authorization needs testing. It **skips** fetching public keys, verifying signatures, issuer, audience, and lifetime.
- **Mocking the IdP at the HTTP protocol level:** using WireMock to serve **OIDC metadata**, **JWKS public keys**, and when needed an **OAuth2 token endpoint**. The application still runs the **real `JwtDecoder`** to verify a JWT signed with a **test private key**. This protects the contract at the application ↔ IdP boundary.

This lesson belongs to the **Security testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module's goal is to verify architectural boundaries with `ApplicationModules.verify()`, dependency rules, `@ApplicationModuleTest`, event/database/integration tests, and CI quality gates. This lesson focuses **exclusively** on **mocking an external identity provider by contract**, verifying the expectations the application relies on when talking to the IdP.

A useful test must answer:

1. **Issuer:** does the token's `iss` match the configured IdP?
2. **Key:** does the decoder locate the right public key by `kid` and verify the `RS256` signature?
3. **Audience:** was the token issued for the application's exact resource/API?
4. **Lifetime:** are expired or not-yet-valid tokens rejected?
5. **Authority mapping:** is the `scope` claim mapped to `SCOPE_orders.approve` properly?
6. **Business effect:** does a rejected token **fail to invoke** the public module API operation and cause zero side effects?

```mermaid
flowchart LR
    Client["HTTP bearer token"] --> Security["Spring Security filter chain"]
    Security --> Decoder["Real NimbusJwtDecoder"]
    Decoder --> IdP["WireMock IdP: JWKS public key"]
    Decoder --> Validators["issuer / audience / exp / nbf"]
    Validators --> Converter["scope → SCOPE_*"]
    Converter --> Module["orders.OrderCommands.approve"]
    Module --> Audit["ApprovalAuditPort"]
    Test["Contract integration test"] -.->|"JWT signed with test key"| Client
    Test -.->|"Spy / verify requests"| IdP
    Test -.->|"Assert allow and deny"| Audit
```

**Limitation:** this does not prove the real-world IdP is up or that its contract will never change. The test verifies the application conforms to **a versioned mock contract**; you still need a process to reconcile that contract with the IdP's published configuration/docs and monitor drift separately.

## 2. Lock down the contract before creating WireMock fixtures

To avoid tests that merely "mirror your own code," document the resource server's contract in a reviewable table:

| IdP / JWT component | Example contract | Failure expectation |
| --- | --- | --- |
| `issuer` | Issuer URL matches trusted configuration | Different `iss` → HTTP 401 |
| Discovery | `/.well-known/openid-configuration` publishes exact `issuer`, `jwks_uri`, `token_endpoint` | Missing/bad metadata → refuse misconfiguration |
| JWKS | `GET /jwks` returns RSA public key in JWK Set, with `kid` | Key not found / bad signature → 401 |
| Signature algorithm | Accepts only `RS256` per decoder policy | `none` or unsupported algorithm → 401 |
| Audience | `aud` contains `orders-api` | Token for another service → 401 |
| Expiry / not-before | `exp` still valid, `nbf` not blocking | Expired or premature token → 401 |
| Scope | `scope` is a space-delimited string | Missing `orders.approve` → 403 when authenticated |
| Subject | `sub` identifies principal, non-blank per app policy | Missing required claim → rejected by validator |
| Public API | `orders.OrderCommands.approve(UUID)` | When denied, `ApprovalAuditPort` is not called |
| Token endpoint (if app is an OAuth2 client) | `POST /oauth/token`, form `grant_type=client_credentials`, Basic client auth, JSON token response | 400/401/5xx handled per policy; never leak secret |

**401 vs. 403:** HTTP 401 generally represents missing or invalid authentication; HTTP 403 represents an authenticated caller lacking authorization. Exact statuses can be affected by custom `AuthenticationEntryPoint`/`AccessDeniedHandler` implementations, so tests must run through the real filter chain.

**Avoid vague contracts** like "JWT has role ADMIN." If the system expects `scope = "orders.approve"`, Spring Security may map it to `SCOPE_orders.approve`. Never assume `roles`, `groups`, or `realm_access` map automatically without a matching converter.

In production, if the IdP issues multi-tenant tokens, the contract must also cover `tenant_id`, membership, per-tenant audience, and active tenant selection; this lesson protects only the IdP contract for **order approval scope**, without repeating all tenant isolation tests.

## 3. Example public module API and HTTP entrypoint

Application structure used throughout this lesson:

```text
com.example.shop
├── ShopApplication.java
└── orders
    ├── OrderCommands.java                 # Public module API
    └── internal
        ├── OrderApprovalService.java      # @PreAuthorize
        ├── OrderHttpController.java       # HTTP adapter
        ├── OrderSecurityConfiguration.java
        ├── ApprovalAuditPort.java
        └── LoggingApprovalAudit.java
```

API in the module root package:

```java
// src/main/java/com/example/shop/orders/OrderCommands.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    void approve(UUID orderId);
}
```

Side-effect port kept in the implementation package:

```java
// src/main/java/com/example/shop/orders/internal/
// ApprovalAuditPort.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface ApprovalAuditPort {
    void approved(UUID orderId, String actorId);
}
```

Service:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderApprovalService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
class OrderApprovalService implements OrderCommands {

    private final ApprovalAuditPort audit;

    OrderApprovalService(ApprovalAuditPort audit) {
        this.audit = audit;
    }

    @Override
    @PreAuthorize("hasAuthority('SCOPE_orders.approve')")
    public void approve(UUID orderId) {
        if (orderId == null) {
            throw new IllegalArgumentException("orderId required");
        }

        String actor = SecurityContextHolder.getContext()
                .getAuthentication().getName();

        audit.approved(orderId, actor);
    }
}
```

Controller:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderHttpController.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderHttpController {

    private final OrderCommands orders;

    OrderHttpController(OrderCommands orders) {
        this.orders = orders;
    }

    @PostMapping("/{orderId}/approve")
    public ResponseEntity<Void> approve(
            @PathVariable("orderId") UUID orderId) {
        orders.approve(orderId);
        return ResponseEntity.noContent().build();
    }
}
```

A minimal adapter so the application has a real port implementation:

```java
// src/main/java/com/example/shop/orders/internal/
// LoggingApprovalAudit.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
class LoggingApprovalAudit implements ApprovalAuditPort {

    private static final Logger LOG =
            LoggerFactory.getLogger(LoggingApprovalAudit.class);

    @Override
    public void approved(UUID orderId, String actorId) {
        // Illustrative; production needs durable auditing and proper access control.
        LOG.info("Order approval action: orderId={}", orderId);
    }
}
```

In integration tests, `ApprovalAuditPort` will be replaced with Mockito to observe whether **the business method actually ran**. A bare HTTP 204 status does not prove the principal was forwarded properly or that side effects did not occur on error branches.

### Spring Security configuration used in the application

```java
// src/main/java/com/example/shop/orders/internal/
// OrderSecurityConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class OrderSecurityConfiguration {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(session ->
                        session.sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                .oauth2ResourceServer(resourceServer ->
                        resourceServer.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

The example uses a **stateless bearer-token API**; disabling CSRF must not be copied to session/cookie-based browser apps without CSRF analysis. For tokens to actually be checked, the filter chain needs a `JwtDecoder` compatible with the IdP; the tests below supply a decoder configured against WireMock.

For standard scopes, Spring Security's default `JwtAuthenticationConverter` reads `scope` or `scp` and produces authorities prefixed with `SCOPE_`. If the real IdP returns nested roles/groups, define a custom converter and test that exact mapping—never alter fixtures to match what code likes just to mask contract drift.

## 4. Local test IdP: JWKS RSA public key, OIDC metadata, and zero real secrets

Use `WireMockServer` on loopback with a dynamic port. Publish only the **RSA public key** via JWKS; the private key exists only in test memory to sign tokens.

JWKS contract:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "it-rsa-1",
      "alg": "RS256",
      "use": "sig",
      "n": "<base64url public modulus>",
      "e": "AQAB"
    }
  ]
}
```

`n`/`e` are **public key** components, not secrets. Never put the private exponent `d` or a full private JWK into endpoints, fixture files, test logs, or reports.

The test suite below uses Spring Boot Test, WireMock, and Nimbus JOSE + JWT (typically available via Spring Security OAuth2 JOSE). All examples in sections 4–6 live in **the same `IdpContractIT` class** inside package `orders.internal`.

### Top of class and local WireMock setup

```java
// src/test/java/com/example/shop/orders/internal/IdpContractIT.java
package com.example.shop.orders.internal;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.http.HttpHeaders;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Import(IdpContractIT.LocalDecoderConfiguration.class)
class IdpContractIT {

    static final String KID = "it-rsa-1";
    static final KeyPair TEST_KEYS = createRsaKeys();

    static final WireMockServer IDP =
            new WireMockServer(
                    WireMockConfiguration.wireMockConfig()
                            .dynamicPort()
            );

    static KeyPair createRsaKeys() {
        try {
            var generator = KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    static {
        IDP.start();

        // Put only the PUBLIC KEY into JWKS; never expose the private key.
        var publicJwk = new RSAKey.Builder(
                (RSAPublicKey) TEST_KEYS.getPublic()
        )
                .keyID(KID)
                .algorithm(JWSAlgorithm.RS256)
                .keyUse(com.nimbusds.jose.jwk.KeyUse.SIGNATURE)
                .build();

        IDP.stubFor(
                get(urlEqualTo("/jwks"))
                        .willReturn(okJson(
                                new JWKSet(publicJwk).toString()
                        ))
        );

        // Fixture for metadata contract and discovery-path tests.
        String base = IDP.baseUrl();
        String discovery = """
            {
              "issuer": "%s",
              "authorization_endpoint": "%s/authorize",
              "jwks_uri": "%s/jwks",
              "token_endpoint": "%s/oauth/token",
              "response_types_supported": ["code"],
              "subject_types_supported": ["public"],
              "id_token_signing_alg_values_supported": ["RS256"]
            }
            """.formatted(base, base, base, base);

        IDP.stubFor(
                get(urlEqualTo(
                        "/.well-known/openid-configuration"))
                        .willReturn(okJson(discovery))
        );
    }

    @DynamicPropertySource
    static void idpProperties(DynamicPropertyRegistry registry) {
        registry.add("test.idp.issuer", IDP::baseUrl);
        registry.add("test.idp.jwks-uri",
                () -> IDP.baseUrl() + "/jwks");
    }

    @AfterAll
    static void shutdownIdp() {
        IDP.stop();
    }

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ApprovalAuditPort audit;

    // Decoder bean, JWT builder, and @Test methods live in this class.
}
```

**Execution prerequisites:** Java 17+, compatible Spring Boot 3.x/Spring Framework 6.2+, Spring Security Resource Server + OAuth2 JOSE, Spring Web/MockMvc, WireMock 3.x, Nimbus JOSE JWT, JUnit Jupiter, and Spring Boot Test. `@MockitoBean` requires Spring Framework 6.2+; on older frameworks use the corresponding bean replacement mechanism.

The suite never touches a production IdP. `WireMock` provides a fresh loopback URL per class, and `@DirtiesContext` prevents accidentally reusing a context bound to a stopped local server. `@Testcontainers` is unnecessary because WireMock is an HTTP server running directly inside the test JVM.

**Note on metadata:** the fixture above provides the main discovery fields for this resource server example, without attempting to emulate every OpenID Provider capability (authorization flow, login, consent, userinfo). The `NimbusJwtDecoder.withJwkSetUri(...)` decoder test in the next section **does not perform OIDC discovery itself**. To verify the real discovery path, add a test using `JwtDecoders.fromIssuerLocation(localIssuer)` or have the application build its decoder from the issuer just as in production; do not merely stub metadata and claim the app uses discovery. Token verification below focuses on the JWKS/claims contract; section 7 shows how to add a discovery test.

## 5. Use a real JwtDecoder instead of mocking the decoder

Add this **nested test configuration** inside `IdpContractIT` (do not create a separate file). It points to the WireMock JWKS URI and validates issuer, audience, and expiry:

```java
@TestConfiguration(proxyBeanMethods = false)
static class LocalDecoderConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${test.idp.jwks-uri}") String jwksUri,
            @Value("${test.idp.issuer}") String issuer) {

        var decoder = NimbusJwtDecoder
                .withJwkSetUri(jwksUri)
                .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = token -> {
            if (token.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Wrong audience",
                            null
                    )
            );
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audience
                )
        );

        return decoder;
    }
}
```

Additional imports for the test class:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
```

**Verification milestones:**

- `NimbusJwtDecoder` fetches the JWKS HTTP response to verify the **real signature** of test JWTs.
- `JwtValidators.createDefaultWithIssuer(issuer)` checks `iss` and default timestamp validators.
- The dedicated audience validator checks that `aud` includes `orders-api`; do not assume the issuer validator automatically checks audience.
- `@PreAuthorize("hasAuthority('SCOPE_orders.approve')")` on the service continues checking **business authority** after the token is authenticated.
- Without a `JwtDecoder`, the resource-server configuration may fail to bootstrap; **never replace the decoder with a mock returning a valid token** in this contract test.

**How does production differ from tests?** Production might configure:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.invalid/issuer
          jwk-set-uri: https://idp.example.invalid/issuer/jwks
```

The URIs above are **illustrative non-existent domains**. Use the real operations-managed issuer/JWKS URIs and configure an **audience validator** per the IdP contract. If your project defines a custom `JwtDecoder` bean, test **that actual configuration**, rather than inventing an unrelated test decoder with different production semantics.

## 6. Sign JWTs with a test-only private key and run HTTP end-to-end

Add helpers inside `IdpContractIT`:

```java
private static String signedJwt(
        KeyPair keys,
        String kid,
        String issuer,
        String audience,
        String scope,
        Instant expiresAt) throws JOSEException {

    var claims = new JWTClaimsSet.Builder()
            .issuer(issuer)
            .subject("synthetic-user")
            .audience(audience)
            .issueTime(Date.from(
                    Instant.now().minusSeconds(3600)))
            .expirationTime(Date.from(expiresAt))
            .claim("scope", scope)
            .build();

    var header = new JWSHeader.Builder(JWSAlgorithm.RS256)
            .keyID(kid)
            .build();

    var token = new SignedJWT(header, claims);
    token.sign(new RSASSASigner(
            (RSAPrivateKey) keys.getPrivate()
    ));

    return token.serialize();
}

private static String tokenFor(
        String issuer, String audience, String scope)
        throws JOSEException {

    return signedJwt(
            TEST_KEYS,
            KID,
            issuer,
            audience,
            scope,
            Instant.now().plusSeconds(600)
    );
}
```

**These are not production credentials.** The test generates a fresh RSA key pair in memory, publishes only the public key via WireMock, and uses the matching private key to sign JWTs. Never store private keys in source/fixtures, never log raw JWTs, and never call real token endpoints.

### Happy path: valid JWT reaches the public module API

```java
@Test
void acceptsValidIssuerAudienceSignatureAndScope()
        throws Exception {

    UUID orderId = UUID.randomUUID();
    String bearer = tokenFor(
            IDP.baseUrl(),
            "orders-api",
            "orders.approve"
    );

    mvc.perform(post("/api/orders/{orderId}/approve", orderId)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + bearer))
            .andExpect(status().isNoContent());

    verify(audit).approved(orderId, "synthetic-user");
}
```

**What this test verifies:**

1. MockMvc passes through the **real Spring Security filter chain**, without using the `jwt()` post-processor to bypass decoding.
2. The decoder fetches the public key from local JWKS and verifies the bearer token's `RS256` signature.
3. `iss` and `aud` are valid, and the token is unexpired.
4. Claim `scope="orders.approve"` maps to `SCOPE_orders.approve` via the active converter.
5. The method-security interceptor permits invoking the public module API.
6. The audit port receives the exact `orderId` and principal `synthetic-user`.

**Limitation:** this is **in-process** end-to-end from HTTP bearer token to module API + mocked audit port; there is no database, broker, or live network IdP. A live IdP smoke test, if required by your organization, is a separate operational test layer with strictly controlled access.

### Negative tests: invalid signature or audience must return 401; insufficient scope must return 403

```java
@Test
void wrongAudienceIsRejectedBeforeBusinessEffect()
        throws Exception {

    UUID orderId = UUID.randomUUID();
    String bearer = tokenFor(
            IDP.baseUrl(),
            "another-api",       // Not orders-api.
            "orders.approve"
    );

    mvc.perform(post("/api/orders/{orderId}/approve", orderId)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + bearer))
            .andExpect(status().isUnauthorized());

    verifyNoInteractions(audit);
}

@Test
void insufficientScopeIsForbidden()
        throws Exception {

    UUID orderId = UUID.randomUUID();
    String bearer = tokenFor(
            IDP.baseUrl(),
            "orders-api",
            "orders.read"        // Missing orders.approve.
    );

    mvc.perform(post("/api/orders/{orderId}/approve", orderId)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + bearer))
            .andExpect(status().isForbidden());

    verifyNoInteractions(audit);
}

@Test
void wrongSignatureIsRejected()
        throws Exception {

    UUID orderId = UUID.randomUUID();
    KeyPair attackerKeys = createRsaKeys();

    // Same kid as JWKS, but signed with a DIFFERENT private key.
    String forged = signedJwt(
            attackerKeys, KID,
            IDP.baseUrl(), "orders-api",
            "orders.approve",
            Instant.now().plusSeconds(600)
    );

    mvc.perform(post("/api/orders/{orderId}/approve", orderId)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + forged))
            .andExpect(status().isUnauthorized());

    verifyNoInteractions(audit);
}
```

Add one more case: a token signed with the fixture's **valid private key** but referencing a `kid` not published in JWKS. The decoder must also reject it rather than arbitrarily picking another key.

```java
@Test
void unknownKeyIdIsRejected() throws Exception {
    UUID id = UUID.randomUUID();
    String token = signedJwt(
            TEST_KEYS, "unknown-key-id",
            IDP.baseUrl(), "orders-api", "orders.approve",
            Instant.now().plusSeconds(600)
    );

    mvc.perform(post("/api/orders/{orderId}/approve", id)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isUnauthorized());

    verifyNoInteractions(audit);
}
```

A token with a forged signature can still have Base64-decodable `iss`/`aud`/`scope` claims that look valid. Tests must use the **real decoder** to prove the signature does not match the public key. Replacing `JwtDecoder` with a Mockito stub that always returns a valid `Jwt` causes negative tests to **pass falsely**.

### Remaining rejection cases

Add using the same `signedJwt(...)` helper:

```java
@Test
void wrongIssuerIsRejected() throws Exception {
    UUID id = UUID.randomUUID();
    String token = tokenFor(
            "https://different-issuer.example.invalid",
            "orders-api",
            "orders.approve"
    );

    mvc.perform(post("/api/orders/{orderId}/approve", id)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
            .andExpect(status().isUnauthorized());

    verifyNoInteractions(audit);
}

@Test
void expiredTokenIsRejected() throws Exception {
    UUID id = UUID.randomUUID();
    String expired = signedJwt(
            TEST_KEYS, KID,
            IDP.baseUrl(), "orders-api", "orders.approve",
            Instant.now().minusSeconds(900)
    );

    mvc.perform(post("/api/orders/{orderId}/approve", id)
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + expired))
            .andExpect(status().isUnauthorized());

    verifyNoInteractions(audit);
}

@Test
void missingBearerTokenCannotReachModule() throws Exception {
    UUID id = UUID.randomUUID();

    mvc.perform(post("/api/orders/{orderId}/approve", id))
            .andExpect(status().isUnauthorized());

    verifyNoInteractions(audit);
}
```

**About clocks:** JWT validators may apply default clock skew (leeway). Test expiry **15 minutes** in the past to avoid cases just milliseconds past `exp` becoming sensitive to leeway or thread scheduling. When testing `nbf`, set `notBeforeTime` further in the future than allowed skew and assert 401. Never use `Thread.sleep` to wait for a token to expire.

## 7. OIDC discovery, JWKS rotation, and fail-closed when the IdP errors

### Independent OIDC metadata check

In section 4 we stubbed the discovery endpoint. A **contract sanity test** can parse the mock IdP's response and assert the committed fields:

```java
@Test
void discoveryMetadataMatchesPublishedContract()
        throws Exception {

    var raw = org.springframework.web.client.RestClient.create()
            .get()
            .uri(IDP.baseUrl()
                    + "/.well-known/openid-configuration")
            .retrieve()
            .body(String.class);

    JsonNode body = new ObjectMapper().readTree(raw);

    assertThat(body.path("issuer").asText())
            .isEqualTo(IDP.baseUrl());
    assertThat(body.path("authorization_endpoint").asText())
            .isEqualTo(IDP.baseUrl() + "/authorize");
    assertThat(body.path("jwks_uri").asText())
            .isEqualTo(IDP.baseUrl() + "/jwks");
    assertThat(body.path("token_endpoint").asText())
            .isEqualTo(IDP.baseUrl() + "/oauth/token");
}
```

**Watch scope:** the snippet above only verifies **the fixture matches the agreed contract**, not that the application actually discovers metadata. If production uses OIDC issuer discovery, test the path where the application initializes its decoder from the issuer—for example constructing a fresh decoder:

```java
JwtDecoder discoveryDecoder =
        org.springframework.security.oauth2.jwt.JwtDecoders
                .fromIssuerLocation(IDP.baseUrl());

Jwt decoded = discoveryDecoder.decode(
        tokenFor(IDP.baseUrl(), "orders-api", "orders.approve")
);

assertThat(decoded.getIssuer().toString())
        .isEqualTo(IDP.baseUrl());
```

This is an **addition inside a JUnit method that may throw exceptions**, using the JWKS/discovery stub from section 4. `JwtDecoders.fromIssuerLocation` validates the issuer per decoder mechanics; to protect **audience**, you still must attach an audience validator as in section 5. **Do not treat an isolated discovery test as proof that the whole resource server validates audience.**

### Key rotation

IdPs regularly rotate keys and change `kid`. A controlled test plan:

1. Initially JWKS publishes only `kid=key-1`; JWTs signed by private key 1 must be accepted.
2. JWKS publishes **both** key 1 and key 2; JWTs signed by key 2 with `kid=key-2` must be accepted.
3. After the transition window, JWKS drops key 1; confirm key-1 tokens are rejected **according to the decoder's cache policy and token validity**.
4. A token claiming `kid=key-2` yet signed with private key 1 must be rejected.
5. Never expose private key 1 or 2 in JWKS responses or logs.

**Subtlety:** Nimbus/Spring Security performs **JWKS caching**. Updating a WireMock stub and immediately asserting the decoder rejects the old key can be flaky or semantically wrong. When tests require exact cache boundaries, use a **fresh decoder/context** or controlled cache/clock mechanisms; test with bounded conditional checks rather than guessing with `Thread.sleep`. Do not claim an unknown `kid` forces an HTTP fetch at a fixed moment across all versions.

### When IdP/JWKS is unavailable

Never design a fallback like "if JWKS fails to load, trust the token header." Enforce **fail-closed**:

- Fresh decoder with no cached public key and JWKS returning 503 → block requests from causing business effects.
- `kid` not found → reject; never treat a public key embedded in the token header as trusted.
- Metadata issuer mismatch → reject configuration/token, never bypass the issuer validator.
- JWKS timeouts must be bounded; never let HTTP requests hang indefinitely or retry excessively.
- Once valid JWKS are cached, a temporary IdP outage may **not immediately reject all valid tokens**. Tests must state cache state explicitly before simulating an outage.

A good fault test constructs a **fresh decoder** to test cold-start failure, or intentionally uses a `kid` absent from cache, then asserts **zero side effects**. Do not simulate an outage against a warm-cached decoder and mistakenly conclude it is fail-open if valid tokens still pass via the cached key.

## 8. If the app is an OAuth2 client: mock the token endpoint by contract

Not every application only **receives** JWTs. An adapter may act as an **OAuth2 client** acquiring access tokens via `client_credentials` to call downstream services. In that case, the contract must protect **outbound requests to the token endpoint** and **response parsing**.

Example request received by the IdP:

```http
POST /oauth/token
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client-id:client-secret)>

grant_type=client_credentials&scope=orders.read
```

This is an **HTTP contract**, not real Authorization header values. Never store real secrets in fixtures. Local tests can use synthetic client IDs/secrets and verify how the adapter builds requests.

Add an independent test in `IdpContractIT`:

```java
@Test
void clientCredentialsTokenEndpointContractIsStable()
        throws Exception {

    // Stub using completely synthetic client credentials.
    IDP.stubFor(post(urlEqualTo("/oauth/token"))
            .withBasicAuth(
                    "synthetic-client", "synthetic-client-secret")
            .withHeader("Content-Type",
                    containing("application/x-www-form-urlencoded"))
            .withRequestBody(
                    containing("grant_type=client_credentials"))
            .withRequestBody(
                    containing("scope=orders.read"))
            .willReturn(
                    okJson("""
                        {
                          "access_token": "synthetic-opaque-token",
                          "token_type": "Bearer",
                          "expires_in": 300,
                          "scope": "orders.read"
                        }
                        """)
            ));

    String body =
            org.springframework.web.client.RestClient.create()
                    .post()
                    .uri(IDP.baseUrl() + "/oauth/token")
                    .headers(headers ->
                            headers.setBasicAuth(
                                    "synthetic-client",
                                    "synthetic-client-secret"))
                    .contentType(
                            org.springframework.http.MediaType
                                    .APPLICATION_FORM_URLENCODED)
                    .body("grant_type=client_credentials"
                            + "&scope=orders.read")
                    .retrieve()
                    .body(String.class);

    JsonNode tokenResponse =
            new ObjectMapper().readTree(body);

    assertThat(tokenResponse.path("token_type").asText())
            .isEqualTo("Bearer");
    assertThat(tokenResponse.path("expires_in").asInt())
            .isEqualTo(300);
    assertThat(tokenResponse.path("scope").asText())
            .isEqualTo("orders.read");

    IDP.verify(
            postRequestedFor(urlEqualTo("/oauth/token"))
                    .withRequestBody(
                            containing("grant_type=client_credentials"))
    );
}
```

**Specific limitation:** the method above tests the **fixture's HTTP contract** using a minimal test `RestClient`. It does not yet test an application `OAuth2AuthorizedClientManager` or real adapter, because the `orders` example in section 3 is only a **resource server**. If your real application is an OAuth2 client, configure the **real OAuth2 client registration/authorized client manager** pointing at the local `token-uri` and test that directly. Never use a fixture check to claim an untested adapter also satisfies the contract.

Error branches needed for outbound OAuth clients:

| Token endpoint response | What to prove |
| --- | --- |
| 200 + complete JSON | Client parses `access_token`, `token_type`, `expires_in`, `scope` accurately |
| 400 + `{"error":"invalid_scope"}` | Never treated as "valid token"; error is properly classified |
| 401 + `invalid_client` | Never logs client secret or Basic header |
| 429 + retry hint | Bounded retries/backoff enforced per policy |
| 503/timeout | Fails closed; never uses empty tokens or expired cache |
| Malformed JSON / missing `access_token` | Never proceeds to call downstream with invalid credentials |

Never mock a token endpoint so that "every request returns 200." Contract mocks must include **request matching** on grant type, content type, client authentication, and scope, alongside negative cases. **The synthetic bearer token from this endpoint only tests parsing**, not the JWT verified by the decoder in section 6.

## 9. Choose the right test layer: `@ApplicationModuleTest` cannot replace IdP contract integration

Keep the two goals separate:

**A. Testing module logic post-authentication:**

```java
// Separate example, not part of IdpContractIT.
@ApplicationModuleTest
class OrdersAuthorizationModuleTests {

    @Autowired
    OrderCommands orders;

    @MockitoBean
    ApprovalAuditPort audit;

    @Test
    @WithMockUser(
        username = "synthetic-user",
        authorities = "SCOPE_orders.approve"
    )
    void permittedCallerCanApprove() {
        UUID id = UUID.randomUUID();
        orders.approve(id);
        verify(audit).approved(id, "synthetic-user");
    }
}
```

This is a **directional snippet**: it requires imports for `OrderCommands`, `UUID`, `@Test`, `@WithMockUser`, and Mockito, and `@EnableMethodSecurity` must be bootstrapped in the module context. `@WithMockUser` **does not call WireMock**, nor does it check signatures, JWKS, or issuers. It is useful for testing business authorization through the Spring proxy without HTTP networking.

**B. Testing the IdP contract / bearer authentication:**

- Use `@SpringBootTest + @AutoConfigureMockMvc`, **never** the `jwt()` post-processor to bypass decoding.
- Send a **raw `Authorization: Bearer` header** containing a token signed with the test private key.
- Keep the **real `JwtDecoder`**, pointing to WireMock JWKS.
- Verify **issuer, audience, signature, lifetime, scope**, and blocked side effects.
- When production uses dynamic discovery, test discovery; when acting as an OAuth2 client, test the token endpoint adapter separately.

```mermaid
flowchart TD
    PR["Change in authentication / module policy"] --> MODULE["@ApplicationModuleTest + WithMockUser"]
    PR --> CONTRACT["WireMock IdP + real JwtDecoder"]
    MODULE --> METHOD["@PreAuthorize and module behavior"]
    CONTRACT --> CRYPTO["JWKS signature + issuer/audience/time"]
    CONTRACT --> HTTP["MockMvc Bearer 401/403/204"]
    METHOD --> GATE["Required CI checks"]
    CRYPTO --> GATE
    HTTP --> GATE
    ARCH["ApplicationModules.verify()"] --> GATE
```

**Spring Modulith note:** another module calling `orders.OrderCommands` in Java bypasses HTTP filters; if method security lives only on the controller rather than the public API service, internal callers can bypass it. Enforce policies at the public API boundary and test with `@ApplicationModuleTest`. IdP integration tests only protect **entrypoint authentication** and identity handoff into the API; they do not automatically prove every internal call path is safe.

## 10. Common mistakes, negative-test matrix, and CI checklist

### Mistakes that produce false greens

| Anti-pattern | Why it is wrong | Test needed to catch it |
| --- | --- | --- |
| `@MockitoBean JwtDecoder` always returning a valid token | Skips JWK, signature, issuer, audience | Raw Bearer + real decoder |
| Using Spring Security Test's `jwt()` and claiming IdP was tested | Directly injects authentication | Raw HTTP Authorization tests |
| Asserting only that JWT payload Base64-decodes | Any attacker can write claims | Token signed with wrong key → 401 |
| Testing `scope` without testing `aud` | Tokens for other APIs can be accepted | Wrong-audience → 401 |
| Testing only valid tokens | Entire validator could be disabled | Wrong issuer/exp/signature must return 401 |
| JWKS fixture containing a **private JWK** | Secrets can leak via HTTP or logs | Export only public `n/e`, never `d` |
| Using a real sandbox client secret | Active credentials enter source/CI | Synthetic credentials + local endpoint |
| Stubbing token endpoint to return 200 for all requests | Client with wrong grant/scope still passes | WireMock request matching + error responses |
| Changing `scope` to `roles` without updating converter | Runtime 403 even while module tests pass | JWT claim mapping integration |
| Updating JWKS and asserting rotation instantaneously | Decoder caching makes tests flaky or wrong | Fresh decoder / controlled cache |
| Trusting `kid`/`jku` in JWT as a URL to fetch keys | Token dictates its own key source | Decoder trusts only fixed configured JWKS URI |
| Code trusts tokens when IdP returns 503 | Fail-open authentication | Cold decoder/outage → deny, no side effects |
| Running WireMock against production URLs | Risks hitting live services, burning quota | Bind loopback/dynamic port, block egress |
| Checking only HTTP status | Side effects might run before failing | `verifyNoInteractions(audit)` |
| Skipping JWT tests because `ApplicationModules.verify()` is green | Architecture checks do not verify cryptography | Run both architecture and security gates |

### Minimum verification matrix

| Case | JWT / IdP | Expected HTTP | Audit effect |
| --- | --- | --- | --- |
| V1 | Valid signature, issuer/audience/scope match | **204** | Once with `synthetic-user` |
| V2 | Valid signature, wrong audience | **401** | None |
| V3 | Valid signature, wrong issuer | **401** | None |
| V4 | Signed with wrong private key, same `kid` | **401** | None |
| V5 | Expired token | **401** | None |
| V6 | Valid signature, missing `orders.approve` | **403** | None |
| V7 | Missing bearer token | **401** | None |
| V8 | Token `kid` not found | **401** | None |
| V9 | JWKS 503 during decoder cold-start | Reject/fail closed per configuration | None |
| V10 | Token endpoint 400/401/503 | Client classifies error, never uses invalid token | No downstream calls |
| V11 | Future `nbf` claim | **401** when beyond allowed skew | None |
| V12 | JWKS rotates `kid` | Accepted/rejected per policy and cache | Only valid tokens succeed |

### Pre-merge checklist

- **Pinned contract:** issuer, discovery URL, JWKS URL, signing algorithm, audience, and scope mapping are documented and reviewed.
- **Local IdP:** WireMock on loopback with dynamic port; endpoints return proper status, content-type, and schema.
- **Test keys:** RSA private keys exist only in test memory; JWKS contains only public keys; no real signing keys or client secrets used.
- **Raw bearer:** at least one integration test goes through the Spring Security filter chain with a **real `JwtDecoder`**, no mocks or `jwt()` bypasses.
- **Negative tests:** wrong issuer/audience/signature, expired/missing tokens, insufficient scope, and **zero business side effects**.
- **OIDC discovery:** if the app uses discovery, test **initializing the decoder from the issuer**, not just JSON fixture shape.
- **Token endpoint:** if the app is an OAuth2 client, verify grant, client auth, scope, response fields, and errors through the **real adapter**.
- **Cache & rotation:** define JWKS TTL/refresh, handling of new `kid`s and outages per policy, with controlled tests.
- **Module API:** `@EnableMethodSecurity` and `@PreAuthorize` protect the public service; module tests invoke the Spring proxy.
- **Architecture:** `ApplicationModules.verify()` and dependency rules run independently and are not confused with JWT tests.
- **CI:** unit/module tests and IdP integration tests are discovered by the runner; `*IT` classes have Maven Failsafe or a Gradle integrationTest task as needed.
- **Fail gates:** failures or timeouts turn required checks red; no `@Disabled` or `continue-on-error: true` on mandatory tests; bearer tokens are never logged.

Reference build commands, **effective only when the corresponding test tasks are configured**:

```bash
./mvnw test
./mvnw verify

./gradlew test
./gradlew check
```

**Conclusion:** Mocking an external identity provider **by contract** does not mean returning a pre-authorized principal. Mock the IdP's **protocol and public keys**, mint JWTs with **test keys**, let the real `JwtDecoder` verify signature, issuer, audience, and lifetime, and let Spring Security map scopes to the public module API. Test both **authorized 204** and **401/403 with zero side effects**, and isolate OAuth2 client token endpoint tests when needed. Combine with `@ApplicationModuleTest`, `ApplicationModules.verify()`, and CI required checks to catch both IdP contract drift and internal authorization flaws in Spring Modulith.
