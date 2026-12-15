# WireMock Discovery and JWKS

## Objectives

In OAuth 2.0/OIDC, a resource server often needs to read metadata from an identity provider (IdP) to locate the public key endpoint, then fetch the JSON Web Key Set (JWKS) to verify JWT signatures. If integration tests call a real IdP directly, results can depend on network connectivity, environment state, account data, and key rotation schedules.

**WireMock** lets you spin up a fake IdP over HTTP within test scope. You control discovery metadata, JWKS, network faults, and key changes while still using a real JWT library to verify signatures.

After this lesson, you will be able to:

- Distinguish discovery metadata from JWKS and explain the relationship between `issuer` and `jwks_uri`.
- Use WireMock to simulate the discovery endpoint and JWKS endpoint.
- Generate JWTs with test-only private keys and verify them using public keys served by WireMock.
- Test issuer, audience, `kid`, signature, and key rotation scenarios.
- Simulate malformed or incomplete metadata/JWKS, timeouts, and HTTP errors.
- Verify that the application rejects tokens when a trust chain cannot be established.

## 1. Discovery and JWKS Solve Two Separate Problems

Suppose the `orders-api` API trusts the issuer:

`https://identity.example.test`

The resource server needs to know which public key to use to verify JWTs. Instead of manually configuring every key, the application can fetch metadata from the discovery endpoint. The metadata points to `jwks_uri`, the URL hosting the public keys.

~~~mermaid
sequenceDiagram
    participant API as Resource Server
    participant META as Discovery Endpoint
    participant JWKS as JWKS Endpoint
    participant CLIENT as Client

    API->>META: GET OpenID Provider Metadata
    META-->>API: issuer, jwks_uri, metadata
    API->>JWKS: GET jwks_uri
    JWKS-->>API: JSON Web Key Set
    CLIENT->>API: Bearer JWT (header has kid)
    API->>API: Select public key by kid
    API->>API: Verify signature and claims
    API-->>CLIENT: Allow or reject
~~~

The two resources have distinct roles:

| Component | Example | Purpose |
| --- | --- | --- |
| Issuer | `https://identity.example.test` | Identifies the token issuer |
| Discovery metadata | `/.well-known/openid-configuration` | Publishes OpenID Provider configuration |
| `jwks_uri` | `/oauth2/jwks` | Location to fetch public keys |
| JWKS | JSON containing `keys[]` | Provides public keys, `kid`, algorithms, and key metadata |
| JWT header | `{"alg":"RS256","kid":"signing-key-2026"}` | Hint for selecting a key in JWKS |
| JWT claims | `iss`, `aud`, `sub`, `exp` | Issuer, intended recipient, subject, and expiration info |

**Discovery does not verify JWTs.** It helps the application locate configuration and keys. Then the JWT library uses the appropriate key to verify the signature; the application must still check issuer, audience, timestamps, and token profile.

**JWKS does not contain private keys.** The authorization server holds the private key to sign tokens. The resource server receives public keys to verify them. Never put production private keys in a discovery document or JWKS.

### Discovery Metadata Example

With the root issuer `https://identity.example.test`, metadata might look like this:

~~~json
{
  "issuer": "https://identity.example.test",
  "jwks_uri": "https://identity.example.test/oauth2/jwks",
  "authorization_endpoint": "https://identity.example.test/oauth2/authorize",
  "token_endpoint": "https://identity.example.test/oauth2/token",
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

A resource server typically needs `issuer` and `jwks_uri` to verify JWTs. Other fields serve their respective OAuth/OIDC flows; an API does not need to call the authorization endpoint or token endpoint merely to check an access token signature.

The discovery path depends on the metadata type and issuer. For an issuer without a path, OpenID Connect Discovery typically uses `/.well-known/openid-configuration` at the host. When an issuer includes a path, URL construction rules differ across discovery standards; let a standards-compliant library construct the URL or configure the exact URL per the IdP documentation. In tests, stub the exact URL the library actually calls rather than assuming all issuers share the same string concatenation rule.

## 2. JWKS and `kid`

A JWKS contains a `keys` array. Example RSA public key:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026",
      "alg": "RS256",
      "n": "public-modulus-base64url",
      "e": "AQAB"
    }
  ]
}
~~~

Common fields:

- `kty`: key type, such as `RSA` or `EC`.
- `use`: key purpose, typically `sig` for signing/verification.
- `kid`: key identifier. The JWT header usually carries `kid` so the resource server can locate the corresponding key.
- `alg`: algorithm associated with the key if published.
- `n`, `e`: RSA public key components in Base64URL form.
- For EC, key fields have a different structure, such as `crv`, `x`, `y`.

`kid` is a key selection hint, **not proof of trust**. The server must fetch keys from the JWKS of a configured trusted issuer and verify the signature. Do not fetch URLs self-declared by a JWT in `jku` or `x5u` unless the application has an explicit trust policy for those headers.

A JWKS can publish multiple keys during a key rotation window: the old key to verify still-valid tokens, and the new key to verify newly issued tokens. Do not assume a JWKS always has only a single element.

## 3. WireMock in Integration Tests

WireMock creates a local HTTP server and lets you define responses based on URL, headers, method, or body. In this lesson, we use it to simulate:

- The discovery endpoint returning metadata.
- The JWKS endpoint returning public keys.
- Error responses such as 404, 500, invalid JSON, or slow endpoints.
- JWKS updates when the issuer rotates keys.

WireMock controls the **HTTP dependency**. It does not replace `JwtDecoder`, does not fake successful signature verification, and does not prove the application validates JWTs properly. To test the real chain, generate JWTs signed with a test private key and let the decoder verify them using the public key fetched via WireMock.

### Illustrative Dependencies

Example using JUnit 5, WireMock, and Spring Security OAuth2 Resource Server. Choose versions compatible with your project's Spring Boot/Spring Security version:

~~~xml
<dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <version>WIREMOCK_VERSION</version>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    <scope>test</scope>
</dependency>
~~~

The examples below assume Java supports text blocks and a WireMock version compatible with the JUnit/server API in use. If the project manages dependencies with Gradle, declare the corresponding dependencies in the test source set.

### Initializing a Dynamic Server

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class DiscoveryAndJwksIntegrationTest {

    private WireMockServer wireMock;

    @BeforeEach
    void startWireMock() {
        wireMock = new WireMockServer(wireMockConfig().dynamicPort());
        wireMock.start();
    }

    @AfterEach
    void stopWireMock() {
        if (wireMock != null) {
            wireMock.stop();
        }
    }

    // Tests and helpers are placed in this class.
}
~~~

Use a dynamic port to avoid collisions when running tests in parallel or in CI. Do not hardcode production ports, and do not open Internet connections. Each test should spin up its own server and clean up afterward.

## 4. Generating Test Keys and Really Signed JWTs

To test JWKS, the test needs a key pair:

- Private key used only to sign JWTs in tests.
- Public key published via the mock JWKS endpoint.

Example using Nimbus JOSE + JWT:

~~~java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.util.Date;

RSAKey signingKey = new RSAKeyGenerator(2048)
    .keyID("test-key-1")
    .generate();

String publicJwks = new JWKSet(signingKey.toPublicJWK()).toString();
~~~

`publicJwks` contains only the public key. The private key stays inside `signingKey` and is used only within the test suite.

Creating an access token:

~~~java
String createAccessToken(
    RSAKey signingKey,
    String issuer,
    String audience,
    String keyId
) throws Exception {
    Date now = new Date();

    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer(issuer)
        .subject("user-42")
        .audience(audience)
        .issueTime(now)
        .notBeforeTime(new Date(now.getTime() - 5_000))
        .expirationTime(new Date(now.getTime() + 300_000))
        .claim("scope", "orders:read")
        .build();

    JWSHeader header = new JWSHeader.Builder(JWSAlgorithm.RS256)
        .keyID(keyId)
        .build();

    SignedJWT jwt = new SignedJWT(header, claims);
    jwt.sign(new RSASSASigner(signingKey));

    return jwt.serialize();
}
~~~

To isolate each condition, tests should keep the private key, issuer, timestamps, and token profile unchanged, varying only one factor such as `kid`, `aud`, or `iss`. When testing an invalid signature, generate a token signed with a different key pair whose public key is not in JWKS.

## 5. Stubbing Discovery and JWKS

With the root issuer running at WireMock, the test can set up metadata and JWKS as follows:

~~~java
String issuer = wireMock.baseUrl();
String jwksUri = issuer + "/oauth2/jwks";

wireMock.stubFor(get(urlEqualTo("/.well-known/openid-configuration"))
    .willReturn(okJson("""
        {
          "issuer": "%s",
          "jwks_uri": "%s"
        }
        """.formatted(issuer, jwksUri))));

wireMock.stubFor(get(urlEqualTo("/oauth2/jwks"))
    .willReturn(okJson(publicJwks)));
~~~

Points to keep consistent:

1. `issuer` in discovery must exactly equal the issuer the application is configured to trust.
2. `jwks_uri` must point to the stubbed WireMock endpoint.
3. The JWT must have an `iss` matching that issuer.
4. `kid` in the JWT header must match a key in JWKS.
5. The JWT signature must be created using the private key corresponding to the public key in JWKS.
6. `aud` must be the resource server's audience if the test is checking the token acceptance flow.

Discovery metadata does not necessarily need every OAuth endpoint for a resource server to verify JWTs. Only stub the fields actually required by the library and configuration. If the library sends a request to a different discovery URL, inspect the actual request and adjust the stub to match the standard the library uses.

### Creating a Decoder from Issuer

With Spring Security, `JwtDecoders.fromIssuerLocation` can build a decoder based on issuer metadata:

~~~java
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtDecoders;

JwtDecoder decoder = JwtDecoders.fromIssuerLocation(issuer);

String token = createAccessToken(
    signingKey,
    issuer,
    "orders-api",
    "test-key-1"
);

Jwt decoded = decoder.decode(token);

assertThat(decoded.getSubject()).isEqualTo("user-42");
assertThat(decoded.getIssuer().toString()).isEqualTo(issuer);
~~~

This snippet illustrates the discovery → JWKS → signature verification flow and the decoder's default validators. **You must configure a separate audience validator** for the resource server if the current framework/configuration does not already perform audience checks. Do not treat successful decoding as proof that `aud` is valid.

To prove the HTTP dependency was used:

~~~java
wireMock.verify(getRequestedFor(
    urlEqualTo("/.well-known/openid-configuration")
));

wireMock.verify(getRequestedFor(
    urlEqualTo("/oauth2/jwks")
));
~~~

Some libraries cache discovery metadata or JWKS. If tests share a decoder across multiple tests, requests might not be sent on every run. To test initial loading, create a new decoder or an independent fixture for the test; do not write assertions assuming every decode must fetch JWKS.

## 6. Checking Issuer, Audience, and Signature

Discovery and JWKS only supply data for verification. The resource server must still check:

- Signature using a key selected from the trusted issuer's JWKS.
- `iss` exactly matching the configured issuer.
- `aud` containing an accepted resource server identifier.
- `exp`, `nbf`, and time conditions per policy.
- Token matches the type/profile accepted by the API.
- Scope/role before executing business operations.

Example configuring an additional audience validator in Spring Security:

~~~java
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withIssuerLocation(issuer).build();

OAuth2TokenValidator<Jwt> issuerAndTime =
    JwtValidators.createDefaultWithIssuer(issuer);

OAuth2TokenValidator<Jwt> audience =
    new AudienceValidator("orders-api");

decoder.setJwtValidator(
    new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience)
);
~~~

`AudienceValidator` here is a validator matching the `aud` claim against the API. If the application already has validators for token profile, timestamps, or tenant policy, combine the necessary validators; do not accidentally overwrite the default validator with one that only checks audience.

### Minimum Test Matrix

| Scenario | Discovery/JWKS | JWT | Result |
| --- | --- | --- | --- |
| Right key, right issuer | Succeeds | Valid signature, `kid` present in JWKS | Passes verification; proceeds to audience/authorization |
| Wrong audience | Succeeds | Valid signature and issuer, `aud` of another API | 401 |
| Wrong issuer | Trusted issuer discovery | Valid signature, but different `iss` | 401 |
| Nonexistent `kid` | Valid JWKS | No matching key found | 401 |
| Invalid signature | Valid JWKS | Signed with a different private key | 401 |
| Expired token | Valid JWKS | `exp` in the past | 401 |
| Not-yet-valid token | Valid JWKS | `nbf` in the future beyond clock skew | 401 |
| Discovery error | Cannot retrieve metadata | Any token | Cannot authenticate |
| JWKS error | Metadata read, but key endpoint fails | Any token | Cannot authenticate |

When testing audience mismatch, use a token signed with the right private key, right issuer, and valid expiration. If the token simultaneously has a bad signature and wrong audience, the test does not prove the audience validator ran.

## 7. Testing Discovery Failures

An incorrect discovery document can cause an application to pick the wrong issuer or fail to locate JWKS. Use WireMock to simulate each failure individually:

| Case | WireMock Response | Expectation |
| --- | --- | --- |
| Endpoint does not exist | 404 | Decoder initialization or authentication fails |
| Temporary IdP error | 500 | Does not accept tokens without valid trust configuration |
| Malformed JSON | Corrupted JSON body | Metadata is not used |
| Missing `issuer` | Metadata missing field | Reject configuration |
| Missing `jwks_uri` | Metadata lacks key URL | Cannot verify JWT |
| `issuer` mismatch | Metadata returns different issuer | Reject due to issuer mismatch |
| Invalid `jwks_uri` | Malformed URI | Cannot load keys |
| Slow response | Delay exceeds timeout | Authentication fails per timeout policy |

Example of issuer mismatch metadata:

~~~java
wireMock.stubFor(get(urlEqualTo("/.well-known/openid-configuration"))
    .willReturn(okJson("""
        {
          "issuer": "https://attacker.example.test",
          "jwks_uri": "%s/oauth2/jwks"
        }
        """.formatted(wireMock.baseUrl()))));
~~~

The application must not accept metadata merely because the endpoint returned HTTP 200. The `issuer` value must match the trusted issuer configured on the server exactly. If metadata does not match, never silently overwrite the configured issuer with the received value.

### Preventing Discovery from Becoming SSRF

Issuer and discovery URLs are trust configuration data. Do not accept an arbitrary issuer from a query parameter or JWT and call that URL directly. If an attacker controls the discovery URL or `jwks_uri`, the server can be forced to access internal addresses.

Mitigations:

- Only allow issuers registered in server configuration.
- Use HTTPS and validate TLS in production.
- Control host/egress of `jwks_uri` according to IdP policy.
- Do not follow redirects to disallowed hosts if the library/client allows configuration.
- Set connect/read timeouts, bound response sizes, and handle errors explicitly.
- Do not use JWT `jku`/`x5u` headers as replacement URLs for trusted JWKS.

In tests, running WireMock on localhost HTTP is appropriate for network isolation; this does not mean production should skip TLS.

## 8. Testing JWKS Errors and Key Selection

The JWKS endpoint might return HTTP-valid data yet lack the required key. Critical tests:

| Case | JWKS or Token | Expectation |
| --- | --- | --- |
| Empty JWKS | `{"keys":[]}` | Key not found; reject token |
| Malformed JWKS JSON | Unparseable body | Cannot verify |
| JWKS 500 | Server error | Cannot verify unless a valid cached key exists per policy |
| Unknown `kid` | Token has nonexistent `kid` | Reject after the library's valid refresh procedure |
| Wrong key type | RS256 JWT, but JWKS lacks a suitable RSA key | Reject |
| Disallowed algorithm | Token uses an algorithm outside policy | Reject |
| Multiple keys | JWKS has old and new keys | Select the right key by `kid` |
| Signature mismatch | `kid` exists, but token signed with a different key | Reject |

Example empty JWKS stub:

~~~java
wireMock.stubFor(get(urlEqualTo("/oauth2/jwks"))
    .willReturn(okJson("""
        {"keys": []}
        """)));
~~~

Example error endpoint:

~~~java
wireMock.stubFor(get(urlEqualTo("/oauth2/jwks"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"error":"temporarily_unavailable"}
            """)));
~~~

Do not catch every exception and return a fake `Jwt` to keep tests passing. JWKS retrieval errors must cause verification to fail, unless the library still holds a valid cached key and policy allows using it.

## 9. Testing Key Rotation

In operations, an IdP may rotate signing keys. A transition window normally includes both the old key and the new key in JWKS:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "key-old",
      "alg": "RS256",
      "n": "old-public-modulus",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "key-new",
      "alg": "RS256",
      "n": "new-public-modulus",
      "e": "AQAB"
    }
  ]
}
~~~

Tests should simulate these phases:

1. **Before rotation:** JWKS has only `key-old`; tokens signed with the old key are accepted.
2. **Overlap phase:** JWKS has both `key-old` and `key-new`; tokens signed with either key are accepted if claims are valid.
3. **After rotation:** JWKS has only `key-new`; new tokens are accepted once the decoder has loaded the new key set.
4. **Key no longer published:** tokens signed with `key-old` must be rejected after the cache refreshes and the old key is no longer trusted.

Example updating the JWKS response:

~~~java
import java.util.List;

wireMock.stubFor(get(urlEqualTo("/oauth2/jwks"))
    .willReturn(okJson(new JWKSet(
        List.of(
            oldSigningKey.toPublicJWK(),
            newSigningKey.toPublicJWK()
        )
    ).toString())));
~~~

Then change the stub to only `newSigningKey.toPublicJWK()` and verify the decoder's behavior according to the library's cache policy.

### Caching Notes

JWKS clients typically cache key sets to reduce requests. Consequently:

- A token signed with the old key may still verify while the old key remains in cache.
- When encountering an unknown `kid`, some libraries proactively refresh JWKS; refresh behavior and timing depend on the library.
- Do not write brittle tests tied to an exact HTTP request count if caching is not controlled.
- Use a fresh decoder or dedicated test cache configuration when verifying initial loading.
- For refresh tests, check verification results after refresh according to the library's API/cache behavior; do not assume all libraries refresh identically.
- Cache policy must balance performance against key revocation latency. Removing a key from JWKS does not guarantee every resource server stops using it immediately.

If immediate token revocation is required, key rotation alone may be insufficient due to caching and token lifetime. Consider access token lifetimes, introspection, denylists, or a revocation mechanism fitting the architecture.

## 10. Verifying Fail-Closed Behavior

A resource server must not accept tokens when it cannot verify signatures against a valid trust configuration. Tests must prove that dependency errors do not cause the application to fall back to trusting tokens.

Scenarios:

- Discovery endpoint unreachable when decoder initialization is needed.
- JWKS endpoint times out or returns an error and the cache has no matching key.
- JWKS does not contain the token's `kid`.
- Discovery returns a different issuer than configured.
- JWKS is loaded, but the signature does not match.
- Token has an `alg` outside the allowed list.

In each case, the expectation is that the request is rejected; business controllers and services do not execute. Do not use a public key embedded in the token, do not skip signature checks, and do not accept any issuer to "keep the service running."

You can verify side effects using a mock service or test database:

~~~java
mockMvc.perform(get("/api/orders")
        .header("Authorization", "Bearer " + tokenWithUnknownKid))
    .andExpect(status().isUnauthorized());

verify(orderService, never()).listOrders(any());
~~~

If discovery/JWKS errors occur during application startup, tests must verify the application does not start in a weakened authentication state. If discovery/JWKS are fetched lazily on incoming requests, tests must verify requests fail without producing side effects.

## 11. Common Mistakes When Writing Tests

| Mistake | Why It Is Insufficient | How to Fix |
| --- | --- | --- |
| Mocking `JwtDecoder` to return a valid JWT | Bypasses discovery, JWKS, and signature checks | Use a real decoder and JWTs signed with test keys |
| Stubbing only JWKS without testing discovery | Fails to test whether metadata points to the right JWKS | Stub and verify both endpoints |
| JWT without a real signature | Fails to test public key selection | Sign with a test private key |
| `kid` does not match JWKS | Tests fail before exercising the intended logic | Align `kid` or change it intentionally |
| Metadata issuer differs from token issuer | Tests may fail for multiple reasons | Pin the right issuer; vary only the condition under test |
| Asserting only HTTP 401 | Does not prove there were no side effects | Verify controller/service/database did not run |
| Using a real issuer on the Internet | Tests depend on network and external IdP | Use a localhost WireMock issuer |
| Sharing a decoder across rotation tests | Caching makes results unpredictable | Isolate decoders/caches or test cache per contract |
| Believing key removal from JWKS takes effect instantly | Public keys may remain in cache | Test cache lifetime and refresh behavior |
| Ignoring audience because signature is valid | Tokens issued for another API could be accepted | Attach a dedicated audience validator |
| Using localhost HTTP in production | Fails to protect metadata/JWKS on real networks | Use HTTPS and TLS validation in production |

## 12. Integration Test Completion Checklist

- [ ] WireMock runs on a dynamic port and is cleaned up after tests.
- [ ] Discovery metadata returns the right `issuer` and `jwks_uri` pointing to the mock endpoint.
- [ ] JWKS publishes only public keys, with `kid` matching the JWT.
- [ ] JWT is signed with a real test private key.
- [ ] Real decoder performs discovery, fetches JWKS, and verifies the signature.
- [ ] Tests verify issuer, audience, timestamps, and token profile.
- [ ] Tests cover issuer mismatch, audience mismatch, unknown `kid`, and bad signature.
- [ ] Tests cover discovery 404/500, corrupted/incomplete metadata, and JWKS failures.
- [ ] Tests cover multiple keys and key rotation per cache policy.
- [ ] Discovery/JWKS failures cause authentication to fail without falling back to unsafe trust.
- [ ] Rejected requests do not invoke controllers/services or create side effects.
- [ ] No production tokens, private keys, or JWKS are used in fixtures.
- [ ] Production uses HTTPS, an issuer allowlist, timeouts, and an appropriate cache policy.

## Key Takeaways

- Discovery metadata answers **where to fetch configuration and JWKS**; JWKS answers **which public keys can verify signatures**.
- `kid` only aids key selection; trust comes from the configured issuer, metadata/JWKS retrieved over a trusted channel, and verified signatures.
- WireMock simulates HTTP; decoders and signatures must still run for real in integration tests.
- Negative token tests should isolate one condition at a time so results pinpoint the exact cause.
- JWKS caching affects when new keys are picked up or removed keys are dropped; tests must reflect the actual cache policy.
- When discovery or JWKS cannot provide trusted keys, the resource server must fail closed.

### Standards and References

- **OpenID Connect Discovery:** OpenID Provider metadata and `jwks_uri`.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery metadata mechanism for authorization servers.
- **RFC 7517 — JSON Web Key (JWK):** JWK and JWKS formats.
- **RFC 7515 — JSON Web Signature (JWS):** signature structure and headers such as `kid`.
- **RFC 7519 — JSON Web Token (JWT):** claims such as `iss`, `aud`, `exp`, `nbf`.
- **RFC 8725 — JWT Best Current Practices:** binding issuer, audience, algorithms, and avoiding token confusion.
- **Spring Security Resource Server JWT documentation:** configuring issuer discovery, JWKS, and JWT validators.
- **WireMock documentation:** HTTP stubbing, request verification, and testing dependency failures.
