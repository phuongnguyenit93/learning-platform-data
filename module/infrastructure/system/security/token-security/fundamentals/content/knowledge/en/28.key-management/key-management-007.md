# Grace period during key rotation

Suppose an OAuth 2.0 authorization server (AS) issues JWT access tokens signed with private key `K1`. At **10:00**, the AS begins signing new tokens with `K2`. The Orders API still has valid K1 tokens issued at **09:59** with a 15-minute lifetime. If the resource server (RS) **stops trusting K1 right at 10:00**, users holding completely valid tokens may receive `401 invalid_token`. If the RS keeps trusting K1 indefinitely, it continues accepting signatures from an old key that is no longer needed. And if private key K1 was stolen, the problem is far worse: an attacker can **mint forged JWTs** signed with K1.

A **grace period during key rotation** is a **bounded, measurable** transition window allowing genuinely valid tokens signed by the old key to keep verifying while the system switches to signing new tokens with the new key. It bridges timing gaps across **issuance, public key distribution, verifier caching, and token expiration**, yet **never** means allowing expired tokens, skipping signature checks, or continuing to trust a compromised key.

This lesson belongs to the **Key management** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The focus is the grace period for JWS/JWT signing keys in OAuth 2.0/OpenID Connect (OIDC), connecting JWTs, opaque tokens, access/refresh/ID tokens, `iss`, `aud`, and `scope` claims, storage, revocation, and preventing token theft/replay.

## 1. What problem does a grace period solve?

Rotating a signing key introduces asynchronous changes across components:

- **Authorization server** selects the key used to **sign new tokens**.
- **JWKS publisher** publishes public keys.
- **Resource server** uses a JWKS cache to verify JWTs.
- **OAuth client** holds already-issued, unexpired tokens.
- **OpenID Provider/Relying Party** may verify ID tokens or Logout Tokens signed by the same key ring.
- **Gateways/CDNs/multiple regions** update on different schedules and cache lifetimes.

| Scenario | Consequence |
|---|---|
| K2 starts signing before RSs load public K2. | New tokens rejected due to `unknown kid`. |
| K1 removed from trusted set right when K2 starts signing. | Unexpired K1 tokens rejected prematurely. |
| K1 is never retired. | Extended trust surface, weak key governance. |
| K1 is compromised yet kept for grace. | Forged K1-signed JWTs may be accepted by RSs. |
| Grace is misunderstood as extending `exp`. | Widens bearer token replay window. |

**A grace period applies only to normal key rotation when K1 remains trustworthy**, not a promise that all old tokens remain accepted under every circumstance.

## 2. Time milestones to define

| Symbol | Meaning |
|---|---|
| `T_publish_K2` | Public key K2 appears in the trusted JWKS. |
| `T_sign_K2` | AS starts signing new tokens with private K2. |
| `T_last_K1_sign` | **Actual last** timestamp all AS signers stopped minting K1 tokens. |
| `T_last_K1_exp` | Latest expiration across valid K1 JWTs per token profiles. |
| `T_retire_K1` | Timestamp when all RSs must stop trusting public K1. |

Additional variables: **maximum lifetime**, bounded clock skew, rollout margin, JWKS cache TTL, issuer consistency, and RS propagation.

```text
T_publish_K2  <  T_sign_K2
                    |
                    +--> K2 signs new tokens
                    +--> K1 only verifies valid old tokens
                                       |
                                       v
                                  T_retire_K1
```

Across multiple AS instances, `T_last_K1_sign` can occur **after** `T_sign_K2` due to rollout lag or rollbacks. Never assume a single deployment timestamp means K1 stopped signing system-wide.

## 3. Three distinct windows: pre-publish, overlap, and propagation

| Window | Goal | What to Keep/Update |
|---|---|---|
| **Prepublication window**: K2 published before signing. | RSs cache K2 in time. | Trusted JWKS holds K1 + K2; signer still uses K1. |
| **Verification grace/overlap**: after switching signer. | Valid unexpired K1 tokens remain verifiable. | K2 signs new tokens; public K1 stays verify-only. |
| **Retirement propagation**: withdraw K1 trust fleet-wide. | All RSs share the same trust state post-cutover. | Remove K1 from JWKS **and** invalidate caches/key configs if policy requires. |

**Clock-skew leeway on `exp`/`nbf` is a separate mechanism**: a small tolerance for clock drift, never an indefinite extension of token validity.

### Illustrative timeline diagram

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS
    participant RS as Orders API
    AS->>JWKS: Publish K2 public alongside K1
    RS->>JWKS: Preload/cached K1 + K2
    AS->>AS: Switch sign K1 to K2
    AS-->>RS: New token kid=K2
    RS->>RS: Verify K2, iss/aud/exp/scope
    Note over RS: K1 verify-only, unexpired K1 tokens still work
    AS->>AS: Confirm last K1 issuance
    AS->>JWKS: Retire K1 after calculated grace
    RS->>JWKS: Refresh trust and remove K1
    RS->>RS: Reject K1 per retirement policy
```

Exact milestones depend on the **system's token lifecycle and cache behavior**; there is no universal “10-minute grace” specified by an RFC.

## 4. Grace does not extend old token lifetimes

When an RS accepts a K1-signed JWT during grace, it must still check:

1. Valid signature under **trusted issuer's key K1**.
2. `alg` in allowlist; `kid` picks matching key type/kid for that issuer.
3. `iss` matches configured issuer.
4. `aud` includes the current resource server.
5. `exp`, `nbf`, and token lifetime per policy.
6. Valid token type: access token for the API, not an ID/refresh token.
7. Exact `scope`/authorities and user/tenant/object permissions.
8. Token/grant **not revoked**, if architecture requires checking.

| Token | Can K1 signature verify? | API permitted? |
|---|---|---|
| K1, `exp=10:12`, request at 10:11, valid scope/aud. | Yes within grace. | Possibly, if business permissions pass. |
| K1, `exp=10:05`, request at 10:10. | May still be mathematically valid. | **No**, expired. |
| K1, `aud=payments-api`, Orders request. | Possibly. | **No**, wrong audience. |
| K1, `scope=orders.read`, Approve request. | Possibly. | **No**, insufficient scope. |
| K1 revoked via grant/jti policy. | Possibly. | **No**, revocation enforcement. |
| K1 compromised. | Math can pass even on forged tokens. | **Must not keep normal grace**. |

**Never add “15 minutes after `exp`” just to avoid returning 401s.** Small leeway for clock skew requires its own policy and tests.

## 5. Calculating grace from token expiry and actual issuance

In normal rotation, the minimum condition to safely stop verifying K1 is that **no valid K1 token still requires that key**.

```text
T_safe_retire_K1 >=
    T_last_K1_exp
    + allowed_clock_skew
    + operational_safety_margin
```

If you do not maintain an inventory of every issued JWT, use a conservative upper bound:

```text
T_safe_retire_K1 >=
    T_last_K1_sign
    + max_lifetime_of_all_relevant_K1_token_classes
    + allowed_clock_skew
    + operational_safety_margin
```

### Concrete example

| Variable | Value |
|---|---:|
| **Actual** last K1-signed token | 10:00:00 |
| Max lifetime across tokens needing K1 verification | 15 minutes |
| Bounded clock skew | 30 seconds |
| Operational margin to verify propagation | 90 seconds |
| Calculated retirement milestone | **10:17:00** |

10:00 + 15 minutes + 30 seconds + 90 seconds = **10:17**.

This is an **illustrative milestone from an example policy**, not a mandatory OAuth TTL/grace. If ID tokens or other business tokens signed by K1 live **60 minutes**, recalculate the upper bound for verifiers that must still trust K1.

### Assumptions behind the calculation

- Max lifetime is **enforced** when issuing JWTs, not merely written in docs.
- `T_last_K1_sign` comes from telemetry across all regions, including rolled-back/slow-updating nodes.
- No old signer can be automatically re-enabled.
- Expirations are based on NumericDate (seconds since Unix epoch).
- Retirement is distributed and verified across all critical RSs.

If one node continues signing K1 for 4 extra minutes, **the upper bound must shift by at least 4 minutes**; never keep a retirement schedule anchored only to planned cutover.

## 6. Distinct lifetimes for access, ID, refresh, and opaque tokens

| Token Type | How does it relate to key grace? |
|---|---|
| **JWT access token** | RS needs public K1 to verify unexpired K1 tokens. |
| **OIDC ID token** | RP may need public K1 to check ID tokens per OIDC; lifetime may differ from access token. |
| **OIDC Logout Token** | RP checks OP event JWT; may share the same signing key ring with a different profile. |
| **JWT client assertion** | Uses the **client's** public key for client authentication, usually not the AS signing key. |
| **Opaque access token** | RS primarily uses RFC 7662 introspection; does not verify a JWS directly on the opaque string. |
| **Opaque refresh token** | AS manages grant/refresh; **never mechanically add a 30-day refresh token lifetime to K1 JWT grace**. |
| **JWT refresh token if used** | Token endpoint may need a **separate** key verification grace per issuer policy. Never assume refresh tokens are JWTs. |

A refresh token R1 valid for 30 days can exchange for a new JWT access token **signed with K2** post-cutover. R1 remaining valid does not force public K1 to stay trusted for 30 days unless **R1's security format truly depends on K1**.

## 7. Grace must be bounded and documented as policy

Deciding factors:

- Maximum token lifetime across **every JWT class using K1**.
- Timestamp the last issuer instance signed with K1.
- Small permitted clock skew.
- Time to verify rollout/monitoring, never an endless margin.
- Key cryptoperiod, sensitivity, and compliance.
- Actual JWKS cache behavior of SDKs, gateways, RPs/RSs.
- Time to propagate key retirement across all regions.
- Availability targets and error budgets.

**Never extend K1 grace indefinitely** because one old node failed to update. Report PARTIAL status, find the root cause, and let the risk owner decide if an extension is forced.

## 8. JWKS simultaneously holding public K1 and public K2

An issuer may publish:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "as-2026-10",
      "n": "OLD_RSA_MODULUS_BASE64URL_PLACEHOLDER",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "as-2026-11",
      "n": "NEW_RSA_MODULUS_BASE64URL_PLACEHOLDER",
      "e": "AQAB"
    }
  ]
}
```

This is only a JSON structural sample, **containing no real RSA public keys**. Private key fields `d`, `p`, `q`, or HMAC secret `k` **must never be published** in a public JWKS.

**K1 verify-only** means:
- Public key K1 stays trusted during the bounded overlap.
- AS **signs zero new JWTs** with K1.
- Private key K2 signs new tokens; JWS header carries `kid=K2`.
- RS checks issuer, algorithm, audience, expiry, type, and scope independently for both keys.
- K1 retires on schedule absent incidents; upon compromise, distrust early.

## 9. `kid` and trust anchors during the grace period

Token headers for K1 and K2:

```json
{"alg":"RS256","typ":"at+jwt","kid":"as-2026-10"}
```

```json
{"alg":"RS256","typ":"at+jwt","kid":"as-2026-11"}
```

**`kid` is a key-selection hint, not authority to choose a trust source.**

- Look up keys only in the JWKS of the **configured trusted issuer**.
- Never let JWT `jku`, `x5u`, or embedded `jwk` trigger fetching an attacker's key.
- Never let an unverified `iss` generate a new JWKS URL outside the issuer allowlist.
- Never use `kid` as an unvalidated file path or SQL query.
- Match the `alg` allowlist against key type, key usage, curve, and key status.
- Never reuse the same `kid` for two different key materials within an issuer.
- Multi-issuer caches must partition by issuer; `kid` is not a global ID.

**Grace period is no excuse to widen accepted algorithms.** An RS256-only resource server must reject `alg=none` or HS256, even when other tokens hit errors during rotation.

## 10. Pre-publishing K2 and JWKS caching

A workable coordination schedule:

1. **T_publish_K2:** public K2 appears in issuer JWKS while K1 remains present.
2. RS/gateway/RP update caches or prefetch trusted JWKS.
3. Canary-test with a **real K2-signed JWT** having valid issuer/audience/time/type.
4. Confirm CDN and all regions serve K2.
5. Switch the signer to K2.
6. Monitor `unknown kid` errors without bypassing signatures.
7. Retain public K1 only for the calculated verification grace.

**JWKS `Cache-Control: max-age=300` does not guarantee every SDK refreshes at 300 seconds.** Some libraries enforce internal caches, cooldowns, and stale-while-revalidate. Measure **actual behavior** rather than assuming from headers alone.

### Two symmetric cache errors

| Bug | Consequence |
|---|---|
| RS does not see K2 after AS signs K2. | New tokens rejected. |
| RS keeps caching K1 after a distrust decision. | K1 tokens can still verify — especially severe if K1 leaked. |

For **normal rotation**, retaining trust in K1 during bounded overlap is intentional. For **emergency compromise**, cached K1 must be blocked by **invalidation/deny policy**, never citing JWKS cache TTL to keep trusting it.

### Unknown `kid` must not cause DoS

Attackers can flood self-minted JWTs with random `kid`s. If every unknown `kid` triggers an HTTP JWKS fetch, the AS gets attacked through the verifier itself. Use cooldowns/rate limits, request coalescing, bounded sizes/timeouts; if still lacking a trusted key, **fail closed**.

## 11. Multi-region: grace starts from the last signer

```text
10:00  Region A already signs K2.
10:01  Region B still signs K1 due to slower rollout.
10:03  Region C already signs K2.
10:04  Region B actually stops signing K1.
```

Here `T_last_K1_sign=10:04`, not 10:00. With a 15-minute max K1 token TTL, do not retire K1 using calculations anchored to 10:00.

### Monitoring

- Issued JWT counts by issuer + token type + normalized kid + region.
- KMS/HSM Sign calls by key reference and workload identity.
- Public JWKS version across origin/CDN/regions.
- Unknown kid, signature failures, and 401 rates at RSs.
- RS trusted key state and cache age.
- Whether old rollbacks can still sign with K1.

**Never mark rotation complete solely because issuer config displays `activeKid=K2`.** Require evidence from both fleet signers and verifiers.

## 12. Logout, revocation, and grace period are related yet not interchangeable

- **Local logout** invalidates application sessions and clears client-managed credentials.
- **OIDC OP logout** ends the SSO session via supported mechanisms.
- **RFC 7009 revocation** revokes tokens/grants at the AS.
- **RS revoke enforcement** via denylist/introspection/grant status can reject access tokens before `exp`.
- **Key grace** only governs whether K1 may still verify K1 token signatures.

An unexpired K1 JWT access token that was revoked **must not be accepted** merely because public K1 remains trusted. Conversely, an unrevoked JWT whose key K1 was dropped from trust due to compromise **cannot be verified by RSs in the old way**.

For **opaque tokens**, RSs typically query the AS via RFC 7662; `active=false` after revocation is completely different from retiring a JWT signing key. Introspection caching can introduce its own lag.

## 13. Emergency compromise: skip normal grace

If private K1 leaks, an attacker can sign JWTs with any `sub`, `aud`, `scope`, and `jti` they choose. Therefore:

- Merely **switching AS signing to K2** is insufficient.
- Merely **revoking known token IDs** is insufficient; attackers can generate new `jti`s.
- Merely **removing K1 from the JWKS origin** is insufficient if RSs still cache and trust K1.
- You cannot “keep K1 15 more minutes for real tokens” unless you can distinguish real from forged using another trusted issuance source.

```mermaid
flowchart TD
    EVT[Need to replace K1] --> GOOD{Is private K1 still trustworthy?}
    GOOD -- Yes --> PUB[Prepublish K2]
    PUB --> SW[Switch signer K2]
    SW --> OVER[Bounded K1 verify grace]
    OVER --> EXP{Real K1 tokens expired?}
    EXP -- No --> OVER
    EXP -- Yes --> RET[Retire K1 trust]
    GOOD -- No --> STOP[Disable Sign K1 at AS/KMS]
    STOP --> K2[Activate trusted K2]
    K2 --> PURGE[Invalidate K1 trust across all RS/caches]
    PURGE --> REAUTH[Reissue tokens and reauthenticate as needed]
    REAUTH --> VALIDATE[Verify all critical APIs reject K1]
```

**Be ready to accept a safe interruption**, rather than an “availability grace” that lets attackers keep forging tokens.

An issuer-backed token ledger/allowlist helps only if it **cannot be forged by someone holding K1** and RSs actually query it. Do not assume it as a default solution for every architecture.

## 14. Signing-key grace differs from refresh-token rotation grace

OAuth providers also use “grace period” for **refresh-token rotation**, yet **with a different meaning**:

| Mechanism | Old Object | Why is there overlap? |
|---|---|---|
| **JWT signing-key grace** | Public K1 stays trusted. | Already-issued, unexpired K1 JWTs need verification. |
| **Refresh-token rotation leeway** | Refresh R1 just exchanged for R2. | Some providers allow very brief retry/race tolerance. |
| **Session-cookie key grace** | Old cookie MAC/encryption key. | Browsers still send previously issued cookies. |
| **JWE decryption grace** | D1 to decrypt older ciphertexts. | Older encrypted data still being processed. |

Refresh-token rotation leeway is **provider-specific**; RFC 9700 requires public clients to use sender-constrained refresh tokens or rotation per profile. It **does not imply a window for reusing R1 multiple times**. If an already-rotated R1 reappears, the AS must run reuse detection per family/risk policy.

```text
Valid R1 refresh -> AS issues R2.
R1 reappears -> legitimate retry/race OR token replay.
K1 remaining in JWT JWKS grants zero extra right to reuse R1.
```

## 15. HS256: verifiers holding the secret also have signing capability

With RS256/ES256/EdDSA, RSs hold only **public K1**. With HS256, RS and AS share the **same secret K1** for HMAC.

| Property | Asymmetric JWS | HS256 |
|---|---|---|
| RS holds | Public key. | Shared secret. |
| Can RS sign if its key leaks? | No, if holding public key only. | **Yes**, secret makes valid MACs. |
| Distribution | Trusted public JWKS. | Secret manager/confidential channel. |
| Grace existing at RS | Public K1 verify-only. | Secret K1 retains MAC creation capability. |
| Public JWKS | May publish public key. | **Never publish HMAC secret `k`**. |

Keeping HS256 K1 around long leaves multiple secret copies alive. If the secret leaks at one RS, skip **normal grace** and execute emergency trust removal. Never let a header's `alg=HS256` force an RS256 verifier to treat RSA public key bytes as an HMAC secret.

## 16. JWE and session cookie grace differ from JWS

- **JWS**: public K1 stays usable to **verify signatures** on old JWTs.
- **JWE**: decryption key D1 stays needed to **decrypt** old ciphertexts.
- **Session cookie key**: S1 may be needed to authenticate/decrypt old cookies after S2 activates.

Deleting D1 too early renders older encrypted data unreadable; keeping D1 too long after compromise hurts confidentiality. Some systems need **rewrap/re-encryption** rather than holding old keys forever.

**Rotating a session cookie key does not revoke OAuth access tokens**, and rotating a JWT signing key does not replace a JWE decryption key. Maintain separate inventories and policies for each.

## 17. DPoP/mTLS client keys are not AS signing keys

- **DPoP** (RFC 9449) uses a client key to sign proofs; tokens may carry `cnf.jkt`.
- **mTLS-bound tokens** (RFC 8705) bind to a client certificate.
- **AS signing key** authenticates the source that minted the JWT access token.

AS's K2 signing new access JWTs **does not shift the `cnf` binding** of an already-issued token from client key D1 to D2. If a client rotates its DPoP/mTLS key, a new token bound appropriately per profile is required. RSs must still check the proof/cert on every request.

## 18. Java 17: calculating K1 retirement time

This is a **planning calculation**, not JWT validation, and must never delay an emergency key compromise response.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class KeyGracePlanner {
    private KeyGracePlanner() {}

    public record RotationPlan(
            String issuer,
            String oldKid,
            Instant actualLastK1Issuance,
            Duration maxRelevantTokenLifetime,
            Duration allowedClockSkew,
            Duration operationalMargin) {
        public RotationPlan {
            Objects.requireNonNull(issuer);
            Objects.requireNonNull(oldKid);
            Objects.requireNonNull(actualLastK1Issuance);
            Objects.requireNonNull(maxRelevantTokenLifetime);
            Objects.requireNonNull(allowedClockSkew);
            Objects.requireNonNull(operationalMargin);
            if (issuer.isBlank() || oldKid.isBlank()
                || maxRelevantTokenLifetime.isNegative()
                || allowedClockSkew.isNegative()
                || operationalMargin.isNegative()) {
                throw new IllegalArgumentException("Invalid rotation policy");
            }
        }
    }

    public static Instant notBeforeNormalRetirement(
            RotationPlan p) {
        return p.actualLastK1Issuance()
            .plus(p.maxRelevantTokenLifetime())
            .plus(p.allowedClockSkew())
            .plus(p.operationalMargin());
    }

    public static void main(String[] args) {
        RotationPlan p = new RotationPlan(
            "https://id.example.test",
            "as-2026-10",
            Instant.parse("2026-11-23T10:00:00Z"),
            Duration.ofMinutes(15),
            Duration.ofSeconds(30),
            Duration.ofSeconds(90));
        System.out.println(notBeforeNormalRetirement(p));
        // 2026-11-23T10:17:00Z
    }
}
```

**Conditions:** the last K1 signing timestamp must come from trusted AS telemetry, never from a caller-sent unverified `iat`; TTL must cover every JWT class signed by K1; and it must be recalculated if a rollback causes a signer to emit K1 again. This milestone **does not** extend individual token `exp`s and does not replace RS cache/trust-retirement checks.

## 19. Separating new-signing state from old-key verification

An issuer-side design can use a state machine:

```java
// Pseudocode: application-defined types/methods.
enum KeyState {
    GENERATED, PREPUBLISHED, ACTIVE_SIGNING,
    VERIFY_ONLY, RETIRED, COMPROMISED
}

record KeyVersion(
    String issuer,
    String kid,
    String algorithm,
    String kmsKeyRef,
    KeyState state
) {}

KeyVersion selectSigningKey(String issuer, String tokenProfile) {
    KeyVersion key = inventory.findExactlyOneActiveSigner(
        issuer, tokenProfile);
    if (key.state() != KeyState.ACTIVE_SIGNING) {
        throw new SecurityException("No trusted signer");
    }
    requireAllowedAlgorithmAndKey(key, tokenProfile);
    return key;
}

List<PublicJwk> publishJwks(String issuer) {
    return inventory.keysOfIssuer(issuer).stream()
        .filter(k -> k.state() == KeyState.PREPUBLISHED
                  || k.state() == KeyState.ACTIVE_SIGNING
                  || k.state() == KeyState.VERIFY_ONLY)
        .map(k -> publicFieldsOnly(k))
        .toList();
}
```

This is not built-in Spring Authorization Server API. Production needs **atomic activation/versioning**, key purpose/alg checks, KMS permissions, and rollback guards. `VERIFY_ONLY` K1 **must never be signed with by the AS**; `COMPROMISED` K1 must be stripped of trust rather than published until an old grace deadline.

## 20. Spring Security 6.x: JWT decoder during the K1/K2 overlap phase

A Spring Security Resource Server can fetch the issuer's trusted JWKS containing K1 + K2. Example RS256 and audience check configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: "https://id.example.test"
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersJwtSecurity {
    private static final String ISSUER =
        "https://id.example.test";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> aud = jwt -> {
            boolean valid = jwt.getAudience() != null
                && jwt.getAudience().contains("orders-api");
            return valid
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Audience mismatch", null));
        };
        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER), aud));
        return decoder;
    }

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());
        http.oauth2ResourceServer(rs ->
            rs.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Sample limitations:** This decoder uses a trusted issuer and algorithm allowlist; audience checking is separate. Also add token type/profile validation (e.g., `typ=at+jwt` per RFC 9068), tenant/owner permissions, revocation/status, bounded clock skew, library-version-specific JWKS cache behavior, and multi-issuer handling. **A JWKS cache holding K1 can keep verifying K1 after the origin removes K1**; upon K1 compromise, implement trust invalidation at the decoder/gateway rather than assuming this snippet alone suffices.

Spring Security Test's `jwt()` only mocks a principal to test authorization; **real grace testing** needs JWTs signed by K1/K2 and a trusted test JWKS.

## 21. Emergency trust invalidation at the Resource Server

When private K1 is suspected exposed, updating the JWKS origin alone is insufficient because RSs may still cache K1. An advanced design can enforce a separate **key trust policy**:

```text
Trusted issuer: https://id.example.test
Allowed alg: RS256
Trusted JWKS URI: https://id.example.test/oauth2/jwks

Emergency banned key:
  issuer = https://id.example.test
  key ID = as-2026-10
  public-key fingerprint = INVENTORY_FINGERPRINT_PLACEHOLDER

Policy:
  K1 compromised -> refuse K1 even if stale cache contains K1.
  K2 verified via trusted issuer JWKS -> may accept if claims valid.
```

This is a policy pattern, **not a built-in default Spring Security property**.

To apply safely:

1. Compromise decisions come from a **trusted key management/incident authority**, never from a client JWT.
2. Bind issuer + key ID/fingerprint to avoid `kid` collisions across issuers.
3. Enforce right at **trusted key selection/decoder**, or at an unbypassable key-policy layer.
4. Never merely check an unverified header `kid` and let other tokens pass.
5. Invalidate JWKS caches/decoder key sets, gateways, and nodes per emergency plan.
6. Verify each RS/region rejects K1; never judge solely from the JWKS origin.
7. Prevent key-policy rollbacks or loading stale configs on RS restart.

**Note:** Legitimate unexpired K1 tokens issued by the real AS may also be rejected during emergency rotation. That is an **intentional trade-off** to stop attackers from forging tokens with the same private key.

## 22. Normal grace runbook from preparation to closure

| Step | Action | Evidence / Gate |
|---|---|---|
| **N1** | Confirm K1 is uncompromised. | Key audit/IAM state and threat review pass. |
| **N2** | Check inventory: token classes, max TTL, clock skew, issuer, JWKS caching. | AS issuance docs and telemetry. |
| **N3** | Generate K2 in KMS/HSM or compliant secret store. | Key strength, algorithm, and permissions approved. |
| **N4** | Publish public K2 alongside K1. | All JWKS origins serve K1+K2 with zero private fields. |
| **N5** | Prewarm and run real-signed K2 canary JWT. | RS/RP validate K2, token type/audience/time accurately. |
| **N6** | Cut over signing K1 → K2. | AS instances have active signer K2. |
| **N7** | Establish actual `T_last_K1_sign`. | Per-region issuer/KMS telemetry. |
| **N8** | Calculate `T_safe_retire_K1` and monitor overlap. | Last issuance + max expiry + bounded skew + margin. |
| **N9** | After grace, remove public K1 from trusted verification set. | JWKS origin/caches/RS fleet consistent. |
| **N10** | Disable/destroy K1 private material per policy. | KMS/key inventory and audit record. |
| **N11** | Close rotation once both issuance and verification pass gates. | Zero out-of-policy K1 signers/verifiers; metrics stable. |

**Never trigger N9 while any issuer node is still signing K1.** Whenever telemetry detects drift or rollout rollback, immediately recalculate `T_last_K1_sign`. Completing N6 never means N9 can happen immediately.

### Measure real caches before cutover

A practical test:

- AS publishes public K2 in JWKS.
- RS runs production library/decoder versions, not mocks.
- K2 canary JWT carries valid issuer/audience/type/expiry.
- RS verifies successfully across every region and gateway path.
- Test valid K1 tokens to ensure overlap does not break active sessions.
- Test nonexistent `kid`, wrong `alg`, and forged JWTs to ensure key resolver opens no dangerous fallbacks.

## 23. Emergency runbook: skipping normal grace

When **private signing key K1 is leaked or strong evidence indicates it is no longer trustworthy**, prioritize integrity:

1. **Open incident** and identify exact affected issuer/key version/algorithm.
2. **Disable `Sign(K1)`** at AS and KMS/HSM; check all regions and workloads with signing rights.
3. Activate K2 or a clean standby key; if unavailable, **fail closed** on protected issuance.
4. **Remove K1 from trusted verification**, invalidating caches/decoders/gateways.
5. Verify RSs across all regions **reject K1-signed tokens**, even with unexpired `exp`.
6. Revoke grants/refresh families and OP/RP sessions when the threat model shows broader impact.
7. Require reauthentication or reissuance of valid tokens under K2.
8. Audit for forged JWTs, suspicious API calls, and anomalous permissions.
9. Rotate/restrict KMS IAM, build pipelines, signing permissions, and private key storage.
10. Close incident only once RS trust, AS signing, impacted users/clients, and residual risk are verified.

**Never** keep K1 in normal grace to prevent 401s once compromised. Never trust a per-`jti` denylist alone, since attackers can mint JWTs with new `jti`s.

### Gap between disabling the signer and RSs dropping trust

The following timeline can happen:

```text
10:00  Private K1 confirmed compromised.
10:01  AS stops signing K1, starts signing K2.
10:02  Public K1 removed from JWKS origin.
10:03  RS-A still caches K1 => attacker can forge K1 JWTs.
10:06  RS-A receives explicit trust invalidation.
```

**Forgery stops at RS-A when K1 trust is actually rejected**, not when the AS switches signers. This is why emergency monitoring must inspect **verifier acceptance state**.

## 24. JWKS outage during the grace period

The JWKS endpoint might time out or return 5xx mid-rollout.

| State | Safe Handling |
|---|---|
| RS holds trusted cached K1/K2 within trust policy. | Continue verifying JWTs per approved cache policy; keep checking claims. |
| JWT carries `kid=K2` while RS caches only K1. | Attempt bounded trusted refresh; if K2 still unavailable, **reject**. |
| JWKS origin serves K1 yet K1 was just compromised. | Do not use cached K1; prioritize emergency key invalidation. |
| Unknown kid flood drives continuous refreshes. | Rate-limit/backoff/coalesce; never fetch arbitrary URLs. |
| JWKS body contains private JWK fields or malformed JSON. | Reject key-set/publisher compromise, alert. |
| Cross-origin HTTP redirect or wrong TLS cert. | Never load keys outside trust boundary. |
| Gateway/RS applies old config after restart. | Readiness/security gate rejects or forces trust-state update. |

**Never use network errors as an excuse to accept unsigned tokens or disable signature verification.** Design availability via JWKS prepublication/caching/timeouts/protected failover.

## 25. Common mistakes when choosing grace duration

| Mistake | Why Is It Wrong? | How to Fix It |
|---|---|---|
| Setting grace to exactly 15 minutes from config change. | Other signers may sign K1 later. | Measure from **actual `T_last_K1_sign`**. |
| Using only access JWT TTL, ignoring ID tokens on the same key ring. | RPs may still need K1 longer. | Inventory every token class needing verification. |
| Keeping K1 for a 30-day max refresh-token lifetime. | Opaque refresh tokens have a different lifecycle. | Separate refresh grants from JWS key policy. |
| Extending token `exp` via key grace. | Widens bearer replay window. | Enforce `exp` independently with small skew. |
| Equating JWKS cache TTL with token lifetime. | Two durations with completely different meanings. | Measure readiness and verification overlap separately. |
| Removing K1 from origin and assuming fleet stopped trusting it. | Cached K1 at RS can still accept. | Verify per-region trust invalidation. |
| Keeping K1 grace after key compromise. | Attacker holding private K1 forges new JWTs. | Emergency revoke trust immediately. |
| Accepting `alg=none` on unknown K2 kid. | Drops integrity protection. | Fail closed. |
| Letting token headers pick arbitrary `jku`. | Attacker key substitution/SSRF. | Pin issuer/JWKS. |
| Reusing `kid` for K2. | Caches may confuse K1/K2. | Unique key ID per issuer. |
| Leaving K1 signing capability enabled post-cutover. | Issuer keeps minting K1 tokens, breaking deadlines. | KMS state/config guards. |
| Allowing rollback to compromised K1. | Reopens forgery window. | Disable key and enforce monotonic policy. |
| Using only `jwt()` mocks to test rotation. | Never tests real signatures/key caches. | Test genuinely signed K1/K2 JWTs. |
| Logging raw JWTs/private keys while debugging. | Credential/key exposure. | Reference IDs, redact logs. |

## 26. Control path inside the Resource Server

A resource server must never treat grace as full authorization:

```mermaid
flowchart TD
    T[Receive Bearer token] --> SOURCE[Trusted issuer config / key policy]
    SOURCE --> K{Key trusted including grace state?}
    K -- No --> D401[Reject invalid_token]
    K -- Yes --> SIGN{Signature verify with allowed alg?}
    SIGN -- No --> D401
    SIGN -- Yes --> TYPE{Correct token type/profile?}
    TYPE -- No --> D401
    TYPE -- Yes --> TIME{iss/aud/exp/nbf valid?}
    TIME -- No --> D401
    TIME -- Yes --> REV{Token/grant revoked?}
    REV -- Yes --> D401
    REV -- No --> AUTH{Scope / tenant / object policy?}
    AUTH -- No --> D403[Deny insufficient_scope or resource policy]
    AUTH -- Yes --> OK[Permit operation]
```

Selecting trusted keys from JWKS must enforce **issuer and algorithm policy**. Even when a signature verifies validly, an access token sent to the wrong audience, an expired token, an ID token used as an access token, or a revoked token must still be rejected.

### Signatures vs. Bearer replay

An attacker holding an **exact copy** of an unexpired K1 access JWT still presents a valid signature during grace. **Grace does not prevent replay directly.** You need TLS, secure token storage, short TTLs, least-privilege scope/audience, revocation, and sender constraints (DPoP/mTLS) where appropriate.

## 27. Key rotation grace period test matrix

Assume AS issuer `https://id.example.test` signs RS256 JWT access tokens for Orders API with audience `orders-api`. Key K1 has `kid=as-2026-10`, key K2 has `kid=as-2026-11`. Max JWT access TTL is 15 minutes, allowed clock skew 30 seconds, operational margin 90 seconds. For other token classes, adjust durations accordingly.

| ID | Scenario | Expected Outcome |
|---|---|---|
| G01 | Valid K1 JWT before cutover. | RS verifies and validates claims cleanly. |
| G02 | Publish public K2 before AS signs K2. | JWKS holds K1+K2; K1 tokens unaffected. |
| G03 | Real-signed K2 canary JWT prior to cutover. | RS verifies K2 via trust config. |
| G04 | AS switches signing K1 → K2. | New tokens carry `kid=K2` and K2 signature. |
| G05 | K1 transitions to verify-only. | Zero new K1 tokens; unexpired old K1 tokens pass. |
| G06 | Remove K1 at 10:00 while K1 token issued at 09:59 remains valid. | Test catches premature 401s. |
| G07 | Expired K1 token while K1 remains in JWKS. | Reject expired; never grace `exp`. |
| G08 | Valid K1 signature with `aud=payments-api`. | Orders rejects. |
| G09 | K1 token missing scope required by route. | Deny per scope policy. |
| G10 | K1 token revoked during normal grace. | RS denies per revocation policy. |
| G11 | K1 token with future `nbf`. | Reject prior to validity start. |
| G12 | K1 OIDC ID token sent to Orders API. | Reject token type/audience. |
| G13 | K1 token with wrong issuer despite signature verifying under another key. | Reject issuer. |
| G14 | New K2 JWT with valid type/issuer/audience/scope. | Verify + authorization pass. |
| G15 | RS caches only K1, K2 token arrives. | Trusted refresh; if K2 unavailable, fail closed. |
| G16 | Internal JWKS cache TTL differs from HTTP max-age. | Readiness test reflects real behavior. |
| G17 | JWKS origin A has K2, origin B lacks K2. | Gate prevents declaring cutover done. |
| G18 | Region B keeps signing K1 post-planned cutover. | `T_last_K1_sign` gets updated. |
| G19 | Deployment rollback re-triggers K1 signing. | Recompute grace; alert and audit. |
| G20 | K2 reuses K1's `kid`. | Inventory rejects ambiguous key ID. |
| G21 | Two issuers share `kid=k1`. | Caches isolated by issuer; zero cross-use. |
| G22 | `alg=none` token hits RS256-only API. | Reject. |
| G23 | HS256 MAC token computed with RSA public key bytes. | Reject algorithm confusion. |
| G24 | PS256 token sent to RS256-only API. | Reject alg mismatch. |
| G25 | JWT `jku` points to attacker JWKS. | Never fetch or trust attacker key. |
| G26 | JWT `x5u` points to internal host. | SSRF/key injection blocked. |
| G27 | Token embeds attacker's public `jwk`. | Never treat as issuer trust anchor. |
| G28 | `kid` contains path traversal/SQL injection. | Strict lookup/size validation. |
| G29 | 10,000 unknown kids per minute. | JWKS refresh rate-limited/bounded. |
| G30 | Oversized JWKS response or thousands of keys. | Bounded parser/key count. |
| G31 | Public JWKS accidentally includes RSA private `d`. | Security test fails and triggers incident response. |
| G32 | Public JWKS contains HMAC secret `k`. | Secret leak; rotate and revoke trust. |
| G33 | JWKS TLS certificate hostname mismatch. | Untrusted key fetch rejected. |
| G34 | JWKS cross-origin redirect to attacker host. | Never follow untrusted origins. |
| G35 | JWKS outage while RS holds cached trusted K1/K2. | Verify within cache policy, still check claims. |
| G36 | JWKS outage while K2 absent from trust cache. | Fail closed, never skip signature. |
| G37 | Grace ends past max K1 expiry + skew + margin. | Retire K1 per normal policy. |
| G38 | K1 ID token lives 60 min while access JWT is 15 min. | Retirement time covers ID token where needed. |
| G39 | Opaque refresh token lives 30 days. | Never treat 30 days as signing-key grace. |
| G40 | JWT refresh token genuinely depends on K1 at AS. | AS applies separate key policy at token endpoint. |
| G41 | Small policy clock skew near `exp`. | Bounded leeway only, never key grace extending exp. |
| G42 | AS/RS clock drift of 10 minutes. | Alert/fix clocks; never inflate skew indefinitely. |
| G43 | Retirement deadline uses planned 10:00 while last signer ran until 10:04. | Test catches miscalculated deadline. |
| G44 | Grace deadline takes unverified user-supplied `iat`. | Reject untrusted scheduling input. |
| G45 | Private K1 leaks mid-normal grace. | Switch to emergency, stop trusting K1. |
| G46 | AS signs K2 while RS still trusts compromised K1. | Incident incomplete. |
| G47 | Remove K1 from origin while RS caches K1 and still accepts. | Explicit trust invalidation mandatory. |
| G48 | Attacker signs forged K1 JWT with new `jti`. | Per-jti denylist insufficient; block K1. |
| G49 | K1 compromised; app rollback tries enabling `Sign(K1)`. | KMS/monotonic policy blocks. |
| G50 | RS-A blocks K1 while RS-B still accepts K1. | Incident PARTIAL, cross-region test fails. |
| G51 | Valid unexpired K1 token while K1 is compromised. | May require rejection to stop forgery. |
| G52 | K2 signer errors during emergency. | Fail closed/K3 per policy, never revert to K1. |
| G53 | Signed with K2 yet header says `kid=K1`. | Key selection/verification fails. |
| G54 | AS picks K1/K2 randomly because JWKS holds two keys. | Enforce exact `ACTIVE_SIGNING`. |
| G55 | HS256 secret K1 leaks at one RS. | Revoke shared secret at every verifier. |
| G56 | HS256 secret leaked yet only RSA key rotated. | Security test fails: signing capability remains. |
| G57 | Old JWE D1 retired before D1 ciphertexts expire. | Test catches decryption failure. |
| G58 | Session-cookie S1 retired too early. | Session test catches mass logouts. |
| G59 | DPoP key rotates D1 → D2 while token stays bound to D1. | RS rejects D2 proof on D1-bound token. |
| G60 | New mTLS cert mismatches old bound cert on token. | RS rejects certificate binding mismatch. |
| G61 | Valid K1 JWT signature on another tenant's order. | Object-level authorization denies. |
| G62 | Scope `orders.read-all` in token while route needs `orders.read`. | Never use substring matching. |
| G63 | RS checks signature/issuer without checking audience. | Integration test catches missing validator. |
| G64 | Spring Security Test `jwt()` passes despite missing K2 JWKS. | Never treat mocks as real crypto rotation tests. |
| G65 | User revokes K1 access JWT during normal grace. | RS denies despite valid signature. |
| G66 | Expired K1 token accepted because K1 stayed trusted. | Test fails; `exp` always enforced. |
| G67 | Metric labels carry raw JWT or unbounded `kid`. | Security/cardinality test fails. |
| G68 | Private key K1 exposed from backups/logs. | Incident, abort normal grace. |
| G69 | Post-retirement, CDN still serves JWKS with K1 in one region. | Detect trust-propagation inconsistency. |
| G70 | Dashboard claims “K2 active” while RS fails to verify K2. | Rollout PARTIAL, do not mark complete. |

### Layered testing

- **Unit:** grace calculator, actual-last-issuance, max JWT lifetime, skew, key-state transitions.
- **Cryptography:** real JWTs signed by K1/K2, algorithm/key mismatch, tampering, and token profiles.
- **JWKS integration:** publish/cache/refresh, unknown kid floods, redirects/TLS, issuer-bound trust.
- **RS integration:** signature, `iss`, `aud`, `exp`, `typ`, scope, revocation, and tenant/object authorization.
- **Emergency drill:** disable `Sign(K1)`, trust invalidation across all RSs/regions, forged-token rejection.
- **Other credentials:** opaque introspection, refresh family rotation, JWE decrypt overlap, DPoP/mTLS binding.
- **Observability:** key issuance metrics, cache age, retirement evidence, raw-token log redaction.

**A unit test mocking only JWT claims does not prove key rotation.** Realistic testing requires **JWTs signed with private test keys**, a trusted test JWKS, and a resource-server decoder matching production.

## 28. Applied scenarios

### A. Deleting K1 right when K2 starts signing

AS switches signing to K2 at 10:00. A K1 token issued at 09:59 has 15 minutes of lifetime left, yet public K1 is deleted immediately.

**Conclusion:** This is a **verification grace** bug. In normal rotation, retain K1 verify-only for valid K1 tokens until their window closes per policy.

### B. Region B keeps signing K1

Region A signs K2 from 10:00, while Region B stops signing K1 only at 10:04.

**Conclusion:** Calculate the deadline from **`T_last_K1_sign=10:04`**, not the planned 10:00 cutover.

### C. K1 exposed before grace ends

Private K1 leaked publicly with 10 minutes of normal grace remaining.

**Conclusion:** **Abort normal grace**, disable the K1 signer, and block K1 at RSs including caches. Reauthentication/reissuance with K2 may be needed.

### D. K1 still in JWKS, token expired

K1 token has `exp=10:05`, request arrives at 10:14; K1 retires at 10:17.

**Conclusion:** Reject the token. Trusting K1 does not extend token lifetimes.

### E. K2 published too late

K2 public key appears at 09:58 while RSs hold a 5-minute JWKS cache; AS signs K2 from 10:00.

**Conclusion:** This is a **prepublication readiness** gap, not missing K1 grace. Publish earlier or add controlled prewarming and readiness gates.

### F. Opaque refresh token valid for 30 days

Access JWT K1 lives at most 15 minutes, while opaque refresh token R1 lives 30 days.

**Conclusion:** Do not automatically keep K1 for 30 days. Refresh grant/rotation is separate from the signing-key lifecycle; newly refreshed access tokens can be signed with K2.

### G. K1 compromised and attacker invents new `jti`s

Attacker holds private K1, RS caches K1, and AS denylists known token IDs.

**Conclusion:** An attacker can mint forged JWTs with fresh `jti`s. Stop trusting K1 or require an issuer-backed issuance state that K1 cannot forge.

### H. HS256 key resides on three resource servers

Secret K1 leaks from one RS; the AS wants to keep the old secret on the other RSs during grace.

**Conclusion:** HS256 verifiers hold a **signing-capable secret**. Once K1 leaks, skip normal overlap; rotate/revoke across all RSs.

### I. Validly signed JWT with wrong scope

K1 JWT verifies during grace with `scope=orders.read`, yet the request approves an order.

**Conclusion:** Deny, because **authorization is never broadened by key grace**. Check scope and object/tenant permissions.

### J. System reports K2 active yet RSs have not received K2

AS already signs K2, while an RS still serves from a JWKS containing only K1 and returns mass 401s.

**Conclusion:** Rotation is incomplete. You may need to pause normal cutover, widen prepublication, and inspect caches; **never bypass signatures**.

## 29. Self-assessment questions

1. Why is signing-key grace necessary even after the AS switches to signing K2?
2. How do the prepublication window and verification overlap differ in purpose?
3. Why calculate grace from actual last K1 issuance rather than planned cutover?
4. How must the retirement timestamp account for max token lifetime, skew, and margin?
5. May an expired K1 token be accepted merely because K1 stays in JWKS?
6. How do ID tokens and access tokens sharing K1 with different TTLs affect retirement?
7. Does a 30-day opaque refresh token require keeping K1 verification for 30 days?
8. How does refresh-token rotation grace differ from JWS signing-key grace?
9. Why is JWKS cache TTL not identical to key-grace duration?
10. When encountering an unknown `kid`, from where is an RS permitted to fetch keys?
11. Why must key IDs be bound to an issuer?
12. When K1 is compromised, may overlap be retained to avoid user 401s?
13. Why can a per-`jti` denylist fail if private K1 leaks?
14. What risk does HS256 key grace carry compared to public RSA key grace?
15. How does JWE decryption key overlap differ from JWS verification key overlap?
16. Does a client's DPoP/mTLS key rotate automatically alongside the AS signing key?
17. In Spring Security, is `issuer-uri` sufficient to guarantee audience and scope?
18. Under what circumstances is rolling back K2 → K1 permitted, and when is it forbidden?
19. Which metrics prove every RS stopped trusting K1?
20. Is a rotation job returning success enough proof that grace has finished?

## 30. Implementation checklist

### Before cutover

- [ ] Confirm K1 remains trustworthy with zero signs of compromise.
- [ ] Inventory issuer, token types, enforced maximum TTLs, and clock skew.
- [ ] Pre-publish public K2 alongside K1 on all trusted JWKS origins.
- [ ] Ensure K1/K2 `kid`s are distinct and alg/key type/size comply with policy.
- [ ] Canary RS verifies real-signed K2 JWTs and valid K1 tokens.
- [ ] Verify actual JWKS cache/refresh behavior in your framework version.
- [ ] Track signing key usage metrics per region and test rollback.

### During cutover and normal grace

- [ ] AS issues new tokens with K2; K1 moves to verify-only.
- [ ] Record actual `T_last_K1_sign`.
- [ ] Grace deadline = last issuance + max relevant lifetime + bounded skew + margin.
- [ ] RS still enforces `iss`, `aud`, `exp`, type, scope, and revocation.
- [ ] Never bypass signatures or auto-trust attacker `jku`/`x5u`.
- [ ] Confirm zero signers/regions continue signing K1 outside plan.

### Ending grace

- [ ] All last valid K1 tokens have passed their acceptance window.
- [ ] K1 removed from trusted verification sets and caches verified.
- [ ] KMS/HSM no longer permits `Sign(K1)`.
- [ ] No region/verifier keeps accepting K1 against policy.
- [ ] Owner confirms audit, metrics, and completion status.

### Emergency when private K1 is exposed

- [ ] Skip normal grace; disable K1 signer/KMS `Sign(K1)`.
- [ ] Do not just drop from JWKS origin — invalidate K1 trust across RSs/gateways/caches.
- [ ] Issue K2/K3 under a secure plan; reauthenticate/reissue as required.
- [ ] Block K1 tokens at all critical resources, even if unexpired.
- [ ] Never roll back to K1; report PARTIAL if any node still accepts.
- [ ] Investigate source of compromise and revoke affected grants/credentials as needed.

## 31. Key takeaways

- **Key rotation grace periods are bounded verification overlap**, never extending `exp`.
- **Publish K2 before signing with K2** so verifiers learn the new public key.
- **K1 stops signing before it stops verifying** during normal rotation so unexpired valid K1 tokens do not break early.
- **Calculate deadlines from actual last K1 issuance**, max lifetime across all relevant token types, bounded skew, and margin.
- **JWKS caches are not key trust policies**: the origin dropping K1 does not prove RSs stopped trusting K1.
- **Every JWT in grace must still pass signature, `iss`, `aud`, `exp`, token type, `scope`, tenant, and revocation checks.**
- **If private K1 is compromised, normal grace must yield to emergency trust invalidation.**
- **HS256 verifiers hold a signing-capable secret**, unlike RSA/EC/EdDSA public verification keys.
- **Signing-key grace differs from refresh-token rotation leeway**, session-cookie/JWE decryption overlap, and client DPoP/mTLS key rotation.
- **Never treat token `kid` or `jku` as trust anchors**; issuer and algorithm allowlists must be configured.
- **Measure completion from both AS and RS**, including last signing timestamp, K2 acceptance, and per-region K1 retirement.
- **Never log raw JWTs, keys, or secrets** while investigating rotation.

### Standard references

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected headers, signing, and verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, key IDs, public key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): RS256, PS256, ES256, HS256, and key constraints.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): issuer, audience, expiration, and NumericDate.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm confusion, typing, issuer/key trust.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt`, claims, and RS validation.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted discovery and `jwks_uri`.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) and [OIDC Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html): ID Token validation, OP JWKS.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token theft, refresh rotation, sender constraints.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) and [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): revocation/status independent of key grace.
- [RFC 7516 — JSON Web Encryption](https://www.rfc-editor.org/rfc/rfc7516): decryption-key overlap distinct from signature grace.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptoperiods and key lifecycle.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): trusted issuer, JWKS, and JWT validation.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): configuring JWKSource/AS signer per version.
