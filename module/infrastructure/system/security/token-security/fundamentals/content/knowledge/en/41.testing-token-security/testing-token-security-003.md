# Testing Issuer Mismatch

> **Chapter:** Testing token security  
> **Scope:** Testing trust models and access token verification in OAuth 2.0/OIDC; detecting tokens whose issuer does not match the authorization server trusted by the resource server.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the security meaning of the `iss` claim and why a resource server must match it against a configured issuer.
2. Distinguish issuer mismatch from signature errors, wrong audience, expired tokens, and missing scope.
3. Write unit tests for an issuer validator and tests using real signed JWTs to verify `JwtDecoder`.
4. Verify requests carrying a token with a mismatched issuer are rejected before business logic runs.
5. Design tests for multi-issuer systems without expanding the trust boundary based on untrusted token-supplied data.

## 1. Issuer Is Part of the Trust Model

In a JWT, the `iss` (issuer) claim identifies the party that issued the token. Example:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1900000900,
  "scope": "orders.read"
}
~~~

A resource server can be configured to trust only tokens issued by `https://identity.example.com`. Upon receiving a token, it must verify the signature using keys belonging to the trusted issuer and verify that the `iss` claim matches the configured issuer.

**Issuer mismatch** occurs when the `iss` value in the token differs from the issuer accepted by the resource server. For example, the API only trusts `https://identity.example.com`, yet the token declares `https://login.attacker.example`. The token must be rejected during authentication, even if it has not expired and carries matching scopes.

Two facts must be verified separately:

- **Trusted signing key source:** the resource server obtains verification keys from the configuration/JWKS belonging to a trusted issuer. The signature proves the token was signed by the corresponding key.
- **Issuer claim matches configuration:** the `iss` claim in the token must match the expected issuer. A valid signature does not substitute for this check.

The `iss` claim is simply data inside the token. An attacker can craft a payload containing any `iss` string. Therefore, you cannot merely read the claim and conclude the token came from that issuer.

### Access Token Verification Chain

~~~mermaid
flowchart TD
    A["HTTP request with Bearer token"] --> B["Read header and determine algorithm / key id"]
    B --> C["Verify signature with key from configured trusted issuer"]
    C -->|Invalid signature / key| X["401 Unauthorized"]
    C -->|Valid signature| D["Check iss matches expected issuer"]
    D -->|Issuer mismatch| X
    D -->|Matches| E["Check exp, nbf, aud, and token profile"]
    E -->|Invalid| X
    E -->|Valid| F["Create Authentication"]
    F --> G["Check scope, role, tenant, and resource permissions"]
    G -->|Insufficient permissions| H["403 Forbidden"]
    G -->|Allowed| I["Execute business logic"]
~~~

The exact execution order may depend on the decoder and configuration, but every security condition must be enforced. Never allow a request to run business logic before the token passes authentication.

## 2. Distinguishing Issuer Mismatch from Other Token Errors

The following errors can all cause a token to be rejected, but their causes and testing goals differ:

| Case | Failing Condition | Meaning |
| --- | --- | --- |
| Issuer mismatch | `iss` does not match configured issuer | Token does not belong to an issuer domain accepted by the API |
| Signature invalid | Signature fails verification against trusted key | Token was tampered with or signed with an untrusted key |
| Unknown signing key | `kid` does not map to a valid key | Matching key not found; may relate to key rotation or an unknown token |
| Audience mismatch | `aud` does not contain the API identifier | Token was issued for another resource server |
| Expired token | `exp` is in the past | Token lifetime has ended |
| Not-before violation | Current time is before `nbf` | Token is not yet valid for use |
| Invalid algorithm/profile | Algorithm or format violates policy | Token does not comply with the API's accepted profile |
| Missing scope | Token authenticates validly, but lacks operation permission | Caller is not allowed to perform the action |

Do not lump all of these into a single test named "invalid token". If an issuer mismatch test accidentally fails due to a bad signature, that test does not prove the issuer validator works.

**Failure isolation tip:** create a token validly signed with a test key trusted by the decoder, set `iss` to a different issuer, and confirm the decoder rejects it during validation. This isolates the issuer match check. A separate test uses a different key to test signature verification.

In real systems, a different issuer usually also has its own JWKS/keys. The resource server must never fetch keys from an unknown issuer just because the token self-declares that `iss`.

## 3. Configuring Issuer Validation in Spring Security

When using Spring Boot Resource Server, you can configure the issuer URI:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com
~~~

With standard Resource Server configuration, Spring Security uses the issuer to discover metadata and verification keys via the corresponding mechanism, while configuring validation for the issuer and token timestamps. In production systems, metadata/JWKS endpoints must come from identity provider infrastructure verified and configured as trusted by the organization.

If constructing a `JwtDecoder` manually, attach an issuer validator explicitly. For example:

~~~java
@Bean
JwtDecoder jwtDecoder(RSAPublicKey trustedPublicKey) {
    NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey(trustedPublicKey)
            .build();

    decoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(
                    "https://identity.example.com"
            )
    );

    return decoder;
}
~~~

`JwtValidators.createDefaultWithIssuer` combines token timestamp validation with issuer validation. If the application uses a custom validator, it must preserve necessary default checks rather than accidentally replacing them with a validator that only checks one claim.

The issuer must be configured to match the authorization server's contract exactly. Under JWT issuer comparison rules, the value is a case-sensitive string. Do not normalize URIs on the fly during validation. The following strings must be treated as distinct unless configuration/the issuing authority defines them as equivalent:

~~~text
https://identity.example.com
https://identity.example.com/
http://identity.example.com
https://identity.example.com/tenant-a
~~~

Do not strip trailing slashes, convert HTTP to HTTPS, change letter casing, or alter paths to "fix" the claim. The configured issuer must match the exact value published and issued by the identity provider.

### Validate Audience Independently

Issuer answers "who issued the token?". Audience (`aud`) answers "which resource server was the token issued for?". The orders API may require `aud` to contain `orders-api`.

A token with a valid issuer that is only meant for `billing-api` must still be rejected at the orders API. Conversely, a valid audience does not compensate for a wrong issuer. Write separate tests for each condition so test failures pinpoint exactly which trust boundary is protected.

## 4. Writing Tests with Real Signed JWTs

A test that merely builds a `Jwt` object with a builder or uses Spring Security Test's `jwt()` can be useful for testing controller-layer authorization. However, those approaches typically bypass token decoding and signature/issuer verification in the Resource Server filter chain.

To test issuer validation, generate a signed JWT using a test RSA key and pass the compact token string directly into the configured `JwtDecoder`. The example below uses the Nimbus encoder to sign tokens in memory; no external identity provider call is needed.

Common test dependencies:

~~~gradle
testImplementation("org.springframework.boot:spring-boot-starter-test")
testImplementation("org.springframework.security:spring-security-test")
~~~

Example with JUnit 5, AssertJ, and Spring Security OAuth2 JOSE:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import com.nimbusds.jose.jwk.source.JWKSource;
import com.nimbusds.jose.proc.SecurityContext;

import org.junit.jupiter.api.Test;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.security.oauth2.jwt.JwtValidationException;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

class IssuerMismatchTest {

    private static final String TRUSTED_ISSUER =
            "https://identity.example.test";

    private static final String OTHER_ISSUER =
            "https://untrusted.example.test";

    private static final String AUDIENCE = "orders-api";

    @Test
    void acceptsTokenFromConfiguredIssuer() throws Exception {
        RSAKey trustedKey = newTestKey();
        JwtDecoder decoder = decoderFor(trustedKey);

        String token = signedToken(trustedKey, TRUSTED_ISSUER);
        Jwt jwt = decoder.decode(token);

        assertThat(jwt.getClaimAsString("iss"))
                .isEqualTo(TRUSTED_ISSUER);
        assertThat(jwt.getAudience()).contains(AUDIENCE);
    }

    @Test
    void rejectsTokenWithDifferentIssuer() throws Exception {
        RSAKey trustedKey = newTestKey();
        JwtDecoder decoder = decoderFor(trustedKey);

        // Same trusted key to isolate the issuer claim error.
        // Signature is valid, but iss does not match configuration.
        String token = signedToken(trustedKey, OTHER_ISSUER);

        assertThatThrownBy(() -> decoder.decode(token))
                .isInstanceOf(JwtValidationException.class);
    }

    @Test
    void rejectsTokenSignedByUntrustedKey() throws Exception {
        RSAKey trustedKey = newTestKey();
        RSAKey attackerKey = newTestKey();
        JwtDecoder decoder = decoderFor(trustedKey);

        // Issuer matches, but signature was created with a different key.
        String token = signedToken(attackerKey, TRUSTED_ISSUER);

        assertThatThrownBy(() -> decoder.decode(token))
                .isInstanceOf(JwtException.class);
    }

    private static JwtDecoder decoderFor(RSAKey trustedKey)
            throws JOSEException {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withPublicKey(trustedKey.toRSAPublicKey())
                .signatureAlgorithm(SignatureAlgorithm.RS256)
                .build();

        decoder.setJwtValidator(
                JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER)
        );

        return decoder;
    }

    private static String signedToken(RSAKey signingKey, String issuer)
            throws JOSEException {
        JWKSource<SecurityContext> jwkSource =
                new ImmutableJWKSet<>(new JWKSet(signingKey));

        JwtEncoder encoder = new NimbusJwtEncoder(jwkSource);
        Instant now = Instant.now();

        JwtClaimsSet claims = JwtClaimsSet.builder()
                .issuer(issuer)
                .subject("user-42")
                .audience(List.of(AUDIENCE))
                .issuedAt(now.minusSeconds(5))
                .expiresAt(now.plusSeconds(300))
                .claim("scope", "orders.read")
                .build();

        JwsHeader header = JwsHeader
                .with(SignatureAlgorithm.RS256)
                .keyId(signingKey.getKeyID())
                .build();

        return encoder.encode(
                JwtEncoderParameters.from(header, claims)
        ).getTokenValue();
    }

    private static RSAKey newTestKey() throws JOSEException {
        return new RSAKeyGenerator(2048)
                .keyID(UUID.randomUUID().toString())
                .generate();
    }
}
~~~

The two negative tests prove two different layers:

- `rejectsTokenWithDifferentIssuer`: the signature verifies, yet the `iss` claim does not match the configured issuer. The decoder must throw `JwtValidationException`.
- `rejectsTokenSignedByUntrustedKey`: the issuer claim matches, yet the signature was not created with a trusted key. The decoder must reject the token.

The positive test is crucial. If a decoder rejected every token, both negative tests would still pass while the system would be unusable. The positive test proves a token with a valid issuer, valid signature, and valid lifetime is accepted.

This example tests at the decoder layer. It does not verify that Spring Security wires the decoder into the HTTP filter chain; that requires a separate integration test.

## 5. Testing Through the HTTP Resource Server

Once decoder tests exist, include at least one integration test confirming that an actual request carrying a Bearer token with a wrong issuer receives HTTP 401 and does not invoke the business service.

Example test structure with MockMvc (beans and endpoints depend on the application):

~~~java
@Test
void requestWithIssuerMismatchReturns401() throws Exception {
    String token = signedToken(testSigningKey, OTHER_ISSUER);

    mockMvc.perform(get("/api/orders")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(orderService);
}
~~~

Conditions for this test to be meaningful:

- `mockMvc` must run with the application's real Spring Security filter chain.
- The `JwtDecoder` in context must be configured with issuer validation and trust the corresponding test key.
- `signedToken` must return a genuinely signed compact JWT.
- Do not use `SecurityMockMvcRequestPostProcessors.jwt()` in this test, because that helper pre-creates an authentication and skips decoding the Bearer token.
- Mock the service to verify the request is blocked before business logic runs.

The expected outcome is **401 Unauthorized** because the token fails authentication. HTTP 403 is generally reserved for cases where authentication succeeded but permissions to perform the action are lacking. Do not return 403 for issuer mismatch, as that could disclose that the API accepted the identity/token at some level.

The response does not need to disclose which issuers are trusted. Internal logs can record an error code such as `invalid_issuer`, resource server name, and request correlation ID; never log raw Bearer tokens or refresh tokens.

## 6. Multi-Issuer Systems

A system may integrate multiple identity providers, such as an internal issuer and a partner issuer. In this case, a "valid issuer" must be defined by a **pre-configured allow-list**:

| Configured Issuer | Trusted JWKS/Metadata | Allowed Audience |
| --- | --- | --- |
| `https://id.company.example` | Key endpoint managed by the company | `orders-api` |
| `https://partner-id.example` | Approved partner key endpoint | `orders-api` |

Upon receiving a token, the system selects the validation configuration from the trusted list and checks the signature, issuer, audience, and corresponding policy. Never take an unverified `iss` claim and dynamically download metadata/JWKS from that URL. Doing so can open SSRF, confuse trust boundaries, or allow an attacker to supply their own keys into verification.

With Spring Security, a resolver mechanism for multiple issuers can be used, but the resolver must only accept approved issuers and bind each issuer to its own validation configuration. Do not turn any URL present in `iss` into an allowed issuer.

### Multi-Issuer Test Suite

| Scenario | Expected Result |
| --- | --- |
| Token from issuer A, valid signature and audience | Accept per policy A |
| Token from allow-listed issuer B, valid signature and audience | Accept per policy B |
| Token declares non-allow-listed issuer C | Reject |
| Token declares issuer A, signed with B's key | Reject |
| Valid issuer A, but audience is only for another API | Reject |
| Valid issuer B, but tenant claim lacks access to requested tenant | Token authentication succeeds, tenant authorization denies |
| Valid issuer, insufficient scope | Authentication succeeds, return 403 for forbidden action |

Issuer and tenant are two separate dimensions. One identity provider may issue tokens for multiple tenants; successful issuer validation does not prove the subject holds membership in the tenant being accessed. Test tenant boundaries independently after the token has been authenticated.

## 7. Testing Opaque Access Tokens

Opaque tokens do not contain a JWT payload for the resource server to verify `iss` on its own. The API typically sends the token to a configured introspection endpoint to retrieve token status and attributes.

Test points include:

- The introspection endpoint must belong to a configured trusted authorization server and be called over a secure channel.
- If the response has `active: false`, the API rejects the token.
- In a multi-issuer system, it must be known which issuer domain the token is introspected against; do not pick an endpoint arbitrarily based on untrusted data.
- RFC 7662 makes several introspection response attributes optional. Do not assume every server returns an `iss` claim; if the application requires issuer in the response, specify the contract explicitly and test it.
- Opaque token status, scope, audience, and tenant must be validated against the same contract as JWT access tokens.

You can mock the introspection server in integration tests to verify active responses, issuer (if part of the contract), audience, and scope. Do not mock authorization directly at the controller layer and conclude that introspection has been tested.

## 8. Mistakes That Cause Issuer Mismatch Tests to Yield False Results

**Checking only the claim string:** a test calls `jwt.getClaimAsString("iss")` and asserts with AssertJ. This only checks data inside the object; it does not prove the decoder rejects tokens with a wrong issuer.

**Using tokens without a valid signature:** the decoder may reject for an invalid signature before running the issuer validator. The negative test passes for the wrong reason. Use a trusted key to isolate issuer mismatch.

**Using mock authentication in HTTP tests:** Spring Security Test's `jwt()` helper constructs an authentication directly, bypassing Resource Server Bearer token verification. Use a test decoder or send a real signed token through the filter chain.

**Having only negative tests:** a misconfigured issuer or a decoder that rejects every token will still make negative tests pass. Always include a positive test with a valid issuer.

**Varying issuer and audience together:** the two claims serve different purposes. Tests must vary each condition independently to catch validator bugs.

**Fetching JWKS from an unverified issuer:** tests might accidentally call unexpected URLs or use attacker keys. Test fixtures should generate keys in memory or use an explicitly configured local JWKS server.

**Ignoring token timestamps:** a test token with a past `exp` or future `nbf` will be rejected before the issuer is checked. Generate tokens with valid lifetimes, and use a fixed clock if tests need deterministic timing.

**Testing only JWTs:** if the application also accepts opaque tokens, test introspection according to the actual implementation.

## 9. Recommended Test Matrix

A minimal issuer test suite should include the following cases:

| ID | Token / Configuration | Expected Result | Layer Under Test |
| --- | --- | --- | --- |
| ISS-01 | Matching issuer, valid signature, valid lifetime | Decode succeeds | JwtDecoder |
| ISS-02 | Different issuer, signed with trusted test key | JwtValidationException | Issuer validator |
| ISS-03 | Matching issuer, signed with untrusted key | Token exception | Signature verification |
| ISS-04 | Matching issuer, wrong audience | Token rejected | Audience validator |
| ISS-05 | Matching issuer, expired token | Token rejected | Timestamp validator |
| ISS-06 | Matching issuer, token before `nbf` | Token rejected | Timestamp validator |
| ISS-07 | Issuer with trailing slash differing from config | Reject if strings do not match | Issuer validator |
| ISS-08 | Issuer not in allow-list | Reject, do not fetch JWKS from unknown URL | Multi-issuer resolver |
| ISS-09 | HTTP Bearer token with wrong issuer | 401, service not invoked | Security filter chain |
| ISS-10 | Valid issuer token lacking scope | 403 for scope-protected endpoint | Authorization |
| ISS-11 | Valid issuer token with mismatched tenant | Reject per tenant policy | Tenant authorization |
| ISS-12 | Inactive opaque token or untrusted introspection | Reject | Introspection client |

Not all cases need to live in the same test class. Splitting tests across validator, decoder, filter chain, and policy pinpoints exactly which layer is failing.

## 10. Practice Exercise

**Context:** The `orders-api` API only trusts issuer `https://id.company.test`. A request sends a JWT containing:

~~~json
{
  "iss": "https://partner.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "exp": 1900000900,
  "scope": "orders.read"
}
~~~

Assume the token has a valid signature created with a test key trusted by the decoder, and its lifetime is still valid.

1. Why must the API still reject this token even though audience and scope match?
2. Design one negative test isolating issuer validation and one positive test.
3. If the token is changed so `iss` is correct but the signature is created with a different private key, which failure is being tested?
4. If the token has a valid issuer but the tenant claim does not match the tenant in the route, at which layer should the request be blocked?
5. Why does an HTTP test using `jwt()` fail to prove that the Resource Server rejects issuer mismatch?

**Suggested Answers:**

1. The issuer does not belong to the API's trust domain; audience/scope do not substitute for issuer validation.
2. Use the same trusted RSA key for both tokens, changing only `iss`; the matching-issuer token must decode successfully, while the other-issuer token must throw `JwtValidationException`.
3. Signature verification, not the issuer claim.
4. After token authentication, the tenant authorization layer must verify the active tenant and resource permissions; a valid issuer must never be treated as tenant access permission.
5. The helper creates an authentication directly and bypasses the decoder/filter handling Bearer tokens; a genuinely signed compact JWT must be sent through the filter chain.

## Key Takeaways

- `iss` must match the exact trusted issuer configured on the resource server.
- The issuer claim is data to be verified; the claim by itself does not prove origin.
- Signature, issuer, audience, lifetime, and scope are separate conditions; test each independently.
- Use genuinely signed JWTs to test decoders and filter chains; mock authentication is only suitable for higher-layer authorization tests.
- With multiple issuers, accept only an approved allow-list and bind each issuer to its own metadata/JWKS/audience.
- A valid issuer does not imply a valid tenant or that the subject has permission on all resources.

### References

- [RFC 7519 — JSON Web Token (JWT), Section 4.1.1 Issuer](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.1)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
