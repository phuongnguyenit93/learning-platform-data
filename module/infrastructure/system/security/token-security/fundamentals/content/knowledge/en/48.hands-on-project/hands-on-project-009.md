# Handle Key Rotation via JWKS

## Project Objectives

You will build a lab consisting of a **simulated Authorization Server** and a **Resource Server** to practice JWT signing key rotation via a JSON Web Key Set (JWKS). The project simulates the normal key lifecycle: generating a new key, publishing the public key, switching the signer to the new key, keeping the old key during an overlap window, and retiring the old key after related tokens have expired.

A distributed JWT verification system may cache JWKS across multiple resource servers. If the authorization server switches to signing with a new key before the new public key is published and distributed, valid requests may be rejected. If the old key is removed too early, already-issued tokens may be rejected inconsistently across APIs. If the old key is retained too long, the trust surface and exposure window upon key compromise increase.

After this project, you can:

- Generate RSA signing key pairs and identify each key with a **kid**.
- Publish a JWKS containing public keys only, while keeping private keys isolated.
- Configure a resource server to fetch JWKS and verify JWTs by issuer/audience.
- Execute rotation across phases: publish, overlap, switch signer, and retire.
- Test caching, unknown `kid`, token lifetimes, and behavior when JWKS fails.
- Distinguish planned periodic rotation from emergency handling when a private key is compromised.
- Record operational events and design rollbacks that do not resurrect a compromised key.

## 1. Lab Problem and Architecture

Build two applications:

- **issuer-lab:** issues JWT access tokens and provides a JWKS endpoint.
- **orders-api:** receives Bearer access tokens, downloads public keys from JWKS, and protects order endpoints.

In the lab, RSA keys are generated in memory for easy observation. Production must use KMS/HSM or an equivalent key management system; never store private keys in source code, container images, repositories, or JWKS.

~~~mermaid
flowchart LR
    C["Client"] -->|"1. Request access token"| I["Issuer Lab"]
    I -->|"2. JWT signed with private key K1/K2"| C
    C -->|"3. Bearer JWT"| API["Orders API"]
    API -->|"4. GET JWKS"| I
    I -->|"5. Public keys: K1/K2"| API
    API -->|"6. Verify signature + claims"| API
    API -->|"7. Protected response"| C
~~~

### Verification Flow

The JWT header specifies the algorithm and **kid**. The resource server uses `kid` to look up the matching public key in the JWKS fetched from the trusted issuer. After verifying the signature, the API must also validate issuer, audience, lifetime, token type, and permissions.

Example header:

~~~json
{
  "alg": "RS256",
  "kid": "orders-signing-2026-01",
  "typ": "JWT"
}
~~~

Example claims:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456300
}
~~~

If implementing JWT access tokens per RFC 9068, use token type `at+jwt` and comply with the full profile. Lab examples may use `typ=JWT` when illustrating general JWTs; production resource servers must validate the exact agreed-upon access token profile.

### Suggested Technologies

- Java 17 or project-supported version.
- Spring Boot and Spring Security OAuth2 Resource Server.
- Nimbus JOSE + JWT for generating RSA JWKs, signing JWTs, and exporting JWKS.
- JUnit 5 and WireMock for HTTP integration tests.
- Gradle or Maven per project structure.

Keep Spring Security and Nimbus versions compatible with your current dependency management. Builder APIs may differ slightly across versions; preserve verification principles and test directly against your target version.

## 2. Security Rules Before Starting

1. Allow only configured algorithms, e.g., RS256; never read the algorithm from the token and accept it arbitrarily.
2. Each key has a unique `kid` within the issuer's scope, and a `kid` is never reused for another key.
3. JWKS publishes public keys only. No private RSA parameters such as `d`, `p`, `q`, `dp`, `dq`, `qi`, or `oth`.
4. The resource server fetches JWKS only from a trusted configured issuer/URL. Never load keys from `jku` or `x5u` declared by the JWT itself.
5. Validate exact `iss`, `aud`, lifetime, and token profile; a valid signature alone does not prove the token is meant for the current API.
6. Private keys must have least-privilege access, auditing, backup/restore, and dedicated rotation procedures.
7. Never log private keys, access tokens, or refresh tokens.
8. If the signature cannot be verified using a trusted key, the resource server fails closed.

## 3. Designing the Key Lifecycle

Use four logical states for each signing key:

| State | In JWKS? | Signs New Tokens? | Purpose |
| --- | --- | --- | --- |
| PREPARED | Not yet or pending publish | No | Key generated and verified before use |
| ACTIVE_SIGNING | Yes | Yes | Current key used to sign new tokens |
| VERIFY_ONLY | Yes | No | Old key still needed to verify already-issued tokens |
| RETIRED | No | No | Key removed from the trust set after verification needs end |

Only one key should hold the active signer role at a time. When switching the signer, the transition must be atomic in the key manager so no request ever signs with K2's private key while stamping K1's `kid`, or vice versa.

### Normal Rotation Sequence

~~~mermaid
stateDiagram-v2
    [*] --> K1_Signing
    K1_Signing --> K1_Overlap: Publish K2
    K1_Overlap --> K2_Signing: Switch signer to K2
    K2_Signing --> K2_Only: K1 tokens expired
    K2_Only --> Retired: Remove K1 from JWKS
~~~

| Phase | Published JWKS | Key Signing New Tokens | Tokens Requiring Verification |
| --- | --- | --- | --- |
| Initial | K1 | K1 | Tokens signed with K1 |
| Publish overlap | K1 + K2 | K1 | Tokens signed with K1 |
| Switch signer | K1 + K2 | K2 | Old K1 tokens and new K2 tokens |
| Retire K1 | K2 | K2 | K2 tokens; K1 tokens have expired |
| Complete | K2 | K2 | New tokens signed with K2 |

**Key takeaway:** publish K2 before signing with K2. Then retain K1 until the last token signed with K1 has expired, accounting for system clock skew.

### Calculating When to Remove K1

Do not calculate solely from the moment the signer switches. Find the maximum expiration timestamp among all access tokens signed with K1:

~~~text
lastK1TokenExpiry = max(exp of tokens issued with K1)

removeK1After >=
    lastK1TokenExpiry
    + maximumClockSkew
    + operationalPropagationMargin
~~~

If the system enforces a maximum TTL for access tokens, you can estimate using:

~~~text
switchTime
+ maximumAccessTokenLifetime
+ maximumClockSkew
+ propagationMargin
~~~

The formula based on `switchTime` holds only if no requests are signed with K1 after that point and the maximum TTL is enforced. In systems with multiple issuer instances or token-issuing queues, verify all signers have switched to K2.

JWKS caching must also be accounted for. Resource servers may continue holding K1 in cache after K1 is removed from JWKS. Thus, simply deleting K1 from the endpoint does not guarantee every instance stops trusting K1 immediately. In normal rotation, waiting until K1 tokens expire before removing K1 avoids an early-refreshing instance rejecting a token while another instance still validates it.

## 4. Generating RSA Keys and Public JWKs

Use Nimbus JOSE + JWT in the lab. Example generating a 2048-bit RSA key with a distinct `kid`:

~~~java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;

RSAKey createSigningKey(String kid) throws Exception {
    return new RSAKeyGenerator(2048)
        .keyID(kid)
        .keyUse(KeyUse.SIGNATURE)
        .algorithm(JWSAlgorithm.RS256)
        .generate();
}

RSAKey key1 = createSigningKey("orders-signing-2026-01");
RSAKey key2 = createSigningKey("orders-signing-2026-02");
~~~

An in-memory `RSAKey` on the issuer contains both private and public parameters. Always use `toPublicJWK()` when publishing:

~~~java
import com.nimbusds.jose.jwk.JWKSet;
import java.util.List;

String jwksJson = new JWKSet(
    List.of(key1.toPublicJWK(), key2.toPublicJWK())
).toString();
~~~

During the initial phase, JWKS contains only K1. When preparing overlap, publish K1 and K2. Never expose the private JWK JSON of `key1` or `key2` on the endpoint, as that would leak the private key.

### Pre-Publish JWKS Checks

- Each public JWK has `kty=RSA`, `use=sig`, `alg=RS256`, and the right `kid`.
- Contains public components such as `n` and `e`.
- Contains none of `d`, `p`, `q`, `dp`, `dq`, `qi`, or `oth`.
- No two keys share the same `kid`.
- JWKS JSON parses cleanly and contains the expected number of keys.
- Endpoint returns the proper JSON `Content-Type` and does not cache longer than policy permits.

## 5. Building the JWKS Endpoint in issuer-lab

Example Spring controller returning public JWKS:

~~~java
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RestController
class JwksController {

    private final KeyRing keyRing;

    JwksController(KeyRing keyRing) {
        this.keyRing = keyRing;
    }

    @GetMapping(
        value = "/.well-known/jwks.json",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    Map<String, Object> jwks() {
        List<RSAKey> publicKeys = keyRing.keysPublishedForVerification()
            .stream()
            .map(RSAKey::toPublicJWK)
            .toList();

        return new JWKSet(publicKeys).toJSONObject();
    }
}
~~~

`KeyRing` is the lab component managing key states. The `keysPublishedForVerification()` method returns only keys allowed to be published, e.g., K1 initially, K1+K2 during overlap, and K2 after retiring K1.

The JWKS endpoint does not require user authentication because resource servers need to read public keys; however, it requires rate limiting, HTTPS in production, appropriate cache headers, and must return only approved public keys.

Example cache header for JWKS:

~~~http
Cache-Control: public, max-age=300
Content-Type: application/json
~~~

`max-age` in the example is illustrative. Choose TTL based on rotation frequency, propagation requirements, refresh behavior on unknown `kid`, and issuer load. A TTL that is too long delays adoption of new keys or removal of retired keys; a TTL that is too short increases request load on the issuer.

## 6. Signing Access Tokens with the Active Key

The key manager must return a consistent pair of the private key and `kid` from the same key record. Never read the active key and active `kid` from two independent configuration sources that might change mid-flight.

Example using Nimbus:

~~~java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.time.Instant;
import java.util.Date;

String issueAccessToken(RSAKey activeKey) throws Exception {
    Instant now = Instant.now();

    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer("https://identity.example.test")
        .subject("user-42")
        .audience("orders-api")
        .issueTime(Date.from(now))
        .notBeforeTime(Date.from(now.minusSeconds(5)))
        .expirationTime(Date.from(now.plusSeconds(300)))
        .claim("scope", "orders:read")
        .build();

    JWSHeader header = new JWSHeader.Builder(JWSAlgorithm.RS256)
        .keyID(activeKey.getKeyID())
        .build();

    SignedJWT jwt = new SignedJWT(header, claims);
    jwt.sign(new RSASSASigner(activeKey));

    return jwt.serialize();
}
~~~

The example access token lives for 5 minutes to limit exposure if leaked. Production TTL must be based on threat model, UX requirements, and revocation capabilities. If using RFC 9068, add the proper token type and mandatory profile claims.

When the signer switches from K1 to K2, the issuance function must obtain both private key K2 and `kid` K2 from the same snapshot/version of the key manager. Every signed token must carry the `kid` of its corresponding public key.

## 7. Configuring orders-api to Verify from JWKS

The resource server must fetch the JWKS URI from the issuer's trust configuration. Never build the URL from unverified claims in the token.

Spring Security example:

~~~java
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withJwkSetUri(
        "https://identity.example.test/.well-known/jwks.json"
    ).build();

OAuth2TokenValidator<Jwt> issuerAndTime =
    JwtValidators.createDefaultWithIssuer(
        "https://identity.example.test"
    );

OAuth2TokenValidator<Jwt> audience =
    new AudienceValidator("orders-api");

decoder.setJwtValidator(
    new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience)
);
~~~

`AudienceValidator` is an application-defined validator checking that `aud` contains `orders-api`. Retain the default time and issuer validators. If the project has custom validators for token type, tenant, or access-token profile, compose them into the validation chain rather than replacing it with a single validator.

An endpoint requiring a scope can use authorities mapped from the `scope` claim:

~~~java
@GetMapping("/api/orders")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
List<OrderDto> listOrders() {
    return orderService.listOrders();
}
~~~

When a token has a valid signature but its audience is `billing-api`, the API must still reject it. When the audience is right but `orders:read` is missing, the token passes authentication but fails authorization for the endpoint.

## 8. Practicing Rotation Phase by Phase

### Phase 0 — Baseline with K1

- Create K1 with `kid=orders-signing-2026-01`.
- Key manager marks K1 as `ACTIVE_SIGNING`.
- JWKS publishes only public K1.
- Issuer issues tokens with header `kid` K1.
- Orders API fetches JWKS and verifies tokens.

Expected result: K1-signed tokens are accepted; forged tokens or wrong issuer/audience tokens are rejected.

### Phase 1 — Create and Publish K2

- Create K2 with a new `kid`.
- K2 is in `PREPARED` state; not yet used to sign tokens.
- JWKS returns both public K1 and public K2.
- Wait for resource servers to refresh JWKS per cache policy; verify critical APIs see K2.
- K1 remains `ACTIVE_SIGNING`.

Do not switch the signer in the same operation as publishing if resource servers cache JWKS and do not guarantee refresh on unknown `kid`. Wait times must be based on `max-age`, refresh policies, propagation, and actual observation.

### Phase 2 — Switch Signer to K2

- Atomically switch the active signer to K2.
- K2 becomes `ACTIVE_SIGNING`.
- K1 transitions to `VERIFY_ONLY`.
- JWKS continues publishing both K1 and K2.
- Issue a new token and verify the header `kid` is K2.
- Verify older K1 tokens are still accepted while unexpired.

During the overlap phase, both public keys must remain in JWKS. Never remove K1 immediately after K2 begins signing.

### Phase 3 — Retire K1

- Determine the maximum expiration timestamp of tokens signed with K1.
- Wait until after that timestamp plus clock skew and propagation margin.
- Verify no signer instances are still using K1.
- Remove public K1 from JWKS.
- K1 transitions to `RETIRED`; its private key is archived or destroyed per key retention policy.
- Verify K2 tokens remain valid and K1 tokens have expired.

Do not retain old private keys simply because public keys are still cached. Archiving or destroying private keys must follow key management policy and audit requirements; if no longer needed for signing or recovery, restrict access and dispose per approved procedures.

## 9. Mandatory Test Matrix

| ID | JWKS State | Token | Expected Result |
| --- | --- | --- | --- |
| K01 | K1 | Signed with K1, `kid=K1`, valid claims | Accepted |
| K02 | K1 | Signed with another key but `kid=K1` | Signature rejected |
| K03 | K1 | Nonexistent `kid` | Rejected after valid refresh/lookup |
| K04 | K1+K2 | Unexpired K1 token | Accepted |
| K05 | K1+K2 | New K2 token | Accepted |
| K06 | K1+K2 | `kid=K2` but signed with private K1 | Signature rejected |
| K07 | K1+K2 | Valid signature but `aud=billing-api` | Rejected |
| K08 | K1+K2 | Valid signature but wrong `iss` | Rejected |
| K09 | K1+K2 | `alg` outside allowlist | Rejected |
| K10 | K2 after retire | Unexpired K2 token | Accepted |
| K11 | K2 after retire | Unexpired K1 token intentionally retained by test fixture | Rejected after JWKS refresh; observe cache impact |
| K12 | JWKS error/timeout, no matching cached key | Token with unknown `kid` | Fail closed |
| K13 | K1+K2 | JWKS has duplicate `kid` for two public keys | Configuration rejected/not published |
| K14 | K1+K2 | JWKS contains private parameters | Publish test must fail |

K11 tests what happens when a key is removed before old tokens expire. In normal rotation, never deploy this state; the test illustrates why removing a key early causes inconsistent errors. Once a K1 token expires, it must be rejected even if public key K1 remains cached, because `exp` checks must still run.

### Unit Test for Public-Only JWKS

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import org.junit.jupiter.api.Test;

class JwksPublicationTest {

    @Test
    void publishesPublicKeysOnly() throws Exception {
        RSAKey key = createSigningKey("key-test-1");

        JWKSet jwks = new JWKSet(key.toPublicJWK());
        String json = jwks.toString();

        assertTrue(json.contains("key-test-1"));
        assertFalse(json.contains("\"d\""));
        assertFalse(json.contains("\"p\""));
        assertFalse(json.contains("\"q\""));
    }
}
~~~

The test above is a basic check. You can parse the JWKS into a `JWKSet` and verify every key lacks private parameters rather than checking JSON substrings. Use test-generated key fixtures; never use production private keys.

### Integration Test with WireMock

Use WireMock to control the JWKS endpoint:

1. Stub JWKS containing only K1.
2. Initialize a new decoder and verify a K1 token.
3. Update the response to K1+K2.
4. Verify the resource server fetches the updated JWKS and validates a K2 token.
5. Update the response to K2.
6. Refresh the decoder/cache through a controlled test mechanism and verify post-K1-retirement behavior.
7. Stub 500, timeout, malformed JSON, and empty JWKS; verify tokens with unknown keys are rejected.

The decoder may cache JWKS. Do not assume every request hits the endpoint. To test initial loading, create a fresh decoder. To test refresh on unknown `kid`, rely on the library's actual cache/refresh behavior and verify WireMock requests. Do not hardcode brittle request counts if the library may retry or cache.

## 10. Caching and Unknown kid

Resource servers typically cache JWKS to reduce network requests. Upon encountering a token with an unknown `kid`, some implementations may refresh the key set; this behavior depends on the library and configuration.

Check:

- Whether JWKS cache TTL and HTTP cache headers align.
- When a new `kid` appears, whether the decoder refreshes JWKS.
- Whether refresh attempts are rate-limited so an attacker sending random `kid` values cannot trigger a request storm.
- When the JWKS endpoint times out, under what conditions stale cached keys continue to be used.
- When a key is removed, what the maximum time is that a resource server retains the key.
- Whether multiple instances share the same trust configuration and cache policy.

Never let every token with a random `kid` trigger an unbounded request to the issuer. Rate limiting or refresh throttling per library capabilities is required. Never use JWKS fetch errors as an excuse to skip signature verification.

### Cache and K2 Publish Timing

Suppose JWKS cache TTL is 5 minutes. If the issuer publishes K2 and immediately starts signing with K2, a resource server still caching K1 may not find K2. If the library immediately refreshes on unknown `kid`, the token might still succeed, but you should not rely on unverified behavior.

Safe approach for planned rotation:

1. Publish K2 alongside K1.
2. Wait at least the distribution/cache window required by policy.
3. Observe or verify that resource servers have received K2.
4. Only then switch the signer.

Actual TTLs must be determined from HTTP caching, libraries, gateways, and deployment timing. Do not use a single fixed number for every system.

## 11. Rollback and Emergency Handling

### Rollback When K2 Has Operational Issues

If K2 is not accepted by resource servers due to configuration or deployment errors, and K1 has not been compromised:

- Switch the signer back to K1 via a controlled operation.
- Keep both K1 and K2 in JWKS if tokens signed with K2 have already been issued.
- Fix discovery/JWKS/cache/configuration issues.
- Retire K2 only after K2-signed tokens expire or are handled via revocation policy.
- Record timestamp, operator, reason, and rollback outcome.

Never delete K2 immediately during a rollback if unexpired tokens signed with K2 exist. Resource servers still need public K2 to verify those tokens.

### When a Private Key Is Compromised

This is not a normal rotation. If private key K1 is leaked, an attacker can forge tokens signed with K1. Do not wait for K1 access tokens to expire under a normal overlap workflow.

An emergency procedure must be designed and rehearsed separately:

1. Stop signing with K1 immediately.
2. Switch to a clean key K2 and confirm private K2 is unaffected.
3. Remove K1 from JWKS per incident policy.
4. Refresh/invalidate caches at resource servers using prepared operational mechanisms.
5. Revoke or reject K1-signed tokens via denylist, introspection, issuer policy, or appropriate emergency controls.
6. Assess related refresh tokens/sessions and require re-authentication where needed.
7. Preserve audit evidence, investigate the scope of compromise, and rotate related secrets if there are signs of broader exposure.
8. Record detection time, signing-stop time, time resource servers stopped trusting K1, and any remaining lag windows.

Removing K1 from JWKS does not guarantee all resource servers immediately stop trusting K1 because caches may still hold the public key. Therefore, cache invalidation or emergency policies are required at every trust boundary. Never claim all tokens are revoked without verification evidence from resource servers.

## 12. Observability for Key Rotation

Log security/operational events at each step:

| Event | When Logged |
| --- | --- |
| `signing_key_created` | New key created and registered |
| `jwks_key_published` | New public key appears in JWKS |
| `signing_key_activated` | New key becomes active signer |
| `signing_key_demoted` | Old key transitions to verify-only |
| `jwks_key_removed` | Old public key removed from JWKS |
| `signing_key_retired` | Key ends its lifecycle |
| `jwks_publish_failed` | Unable to publish JWKS per policy |
| `key_rotation_rollback` | Rotation rolled back under control |

Suggested metrics:

- JWKS fetch success/failure counts.
- JWT validation failures by reason enum.
- Requests encountering unknown `kid`.
- Time from publish until resource servers confirm seeing the new key.
- Rotation duration from publish to signer switch.
- Number of published keys and number of active signers.

`kid` is a public identifier, yet arbitrary request-supplied values should never be used as metric labels. Use bounded-cardinality issuer alias, environment, and outcome; `kid` can be recorded in audit events for investigation.

Never log private keys, access tokens, or refresh tokens. Audit events need actor/service, timestamp, key reference, action, result, and correlation ID per policy.

## 13. Deliverables and Completion Criteria

The project should include the following components:

~~~text
key-rotation-lab/
  issuer-lab/
    keyring/
    token/
    jwks/
  orders-api/
    security/
    orders/
  integration-tests/
    jwks/
    rotation/
    failure/
  docs/
    rotation-runbook.md
~~~

This structure is a suggestion; you can use a multi-module Gradle build or two separate Spring Boot applications.

### Deliverables

1. Key manager with states `PREPARED`, `ACTIVE_SIGNING`, `VERIFY_ONLY`, `RETIRED`.
2. JWKS endpoint publishing public keys only.
3. Token issuer signing with the active key and setting the matching `kid`.
4. Orders API verifying signature, issuer, audience, lifetime, and scopes.
5. Integration tests simulating publishing K2, overlap, switching signer, and retiring K1.
6. Tests for cache/unknown `kid`, JWKS failure, and key mismatch.
7. Rotation runbook documenting conditions for publish, switch, remove, rollback, and emergency.
8. Audit events/metrics sufficient to track progress and errors.

### Acceptance Criteria

- K1 tokens validate when JWKS contains K1.
- After publishing K1+K2 and resource servers receive K2, K2 tokens validate.
- During overlap, unexpired old K1 tokens and new K2 tokens both validate.
- After K1 tokens expire and K1 is removed, K2 tokens remain valid.
- Tokens with wrong issuer, audience, signature, algorithm, or `kid` are rejected.
- JWKS never contains private key parameters.
- When JWKS cannot provide an unknown key, the API does not skip verification.
- Rotation and rollback never create two unintended active signers.
- No tokens/private keys appear in logs, metrics, or traces.
- Runbook distinguishes planned periodic rotation from emergency compromise.

## 14. Production Deployment Checklist

- [ ] Signing keys are created in KMS/HSM or a protected key management environment.
- [ ] Each key has a unique `kid` and an explicit algorithm allowlist.
- [ ] JWKS contains public JWKs only.
- [ ] K2 is published before becoming the signer.
- [ ] Resource servers have received K2 before switching the signer.
- [ ] K1 remains published throughout the overlap window.
- [ ] Last K1 token expiry and maximum clock skew are determined.
- [ ] K1 is never removed before K1 tokens expire during normal rotation.
- [ ] JWKS cache TTL, unknown `kid` refresh, and rate limiting are tested.
- [ ] Issuer, audience, token type, timestamps, and signature are all validated.
- [ ] Tested across multiple APIs/resource servers and multiple instances.
- [ ] Rollback plan retains keys needed to verify unexpired tokens.
- [ ] Emergency key compromise procedure and cache invalidation plan are in place.
- [ ] Audit events and alerts exist for publish/switch/remove failures.
- [ ] Never write private keys, access tokens, or refresh tokens into telemetry.

## Key Takeaways

- JWKS is where public keys are published; private keys stay solely within issuer/signing infrastructure.
- `kid` helps select a key; it does not create trust on its own.
- Normal rotation follows the order **publish K2 → overlap K1/K2 → switch signer → wait for K1 tokens to expire → remove K1**.
- Resource servers may cache JWKS; test TTLs and unknown `kid` refresh behavior.
- On rollback, keep public keys for all unexpired tokens.
- On private key compromise, execute the emergency procedure; do not wait out normal rotation overlap windows.
- A valid signature is not enough: always validate issuer, audience, lifetime, token type, and authorization.

### Reference Standards

- **RFC 7517 — JSON Web Key (JWK):** JWK and JWKS structure.
- **RFC 7515 — JSON Web Signature (JWS):** JWT signatures and the `kid` header.
- **RFC 7519 — JSON Web Token (JWT):** claims `iss`, `aud`, `iat`, `exp`, `nbf`.
- **RFC 8725 — JWT Best Current Practices:** issuer/audience validation, algorithm restrictions, and key trust.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile.
- **OpenID Connect Discovery:** metadata and `jwks_uri` of an OpenID Provider.
- **Spring Security Resource Server JWT documentation:** configuring decoders, JWKS, and validators.
- **Nimbus JOSE + JWT documentation:** generating RSA JWKs, signing JWTs, and exporting JWKS.
