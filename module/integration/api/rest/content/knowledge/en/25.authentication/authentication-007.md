# JWKS, Key Rotation, and Handling Key Fetch Failures

When a REST API receives `Authorization: Bearer <access_token>` as a digitally signed JWT, it must verify the signature before trusting the identity, permissions, and claims inside the token. **JSON Web Key Set (JWKS)** enables the resource server to obtain the issuer's **public keys**, while **key rotation** lets the issuer replace signing keys while the system continues verifying unexpired tokens. Both concerns must be designed together: if caching or rotation schedules are wrong, the API can reject masses of valid users; if key-fetch failures are mishandled, the API may inadvertently bypass verification or open a denial-of-service vector.

Running example: `orders-api` is a Java/Spring Boot REST API receiving JWT access tokens issued by `https://id.example.com/realms/shop`. The application accepts only tokens whose `iss` matches this issuer, whose `aud` contains `orders-api`, with a valid RS256 signature and valid lifetime. This is JWT validation at a **resource server**; the API does not hold the private key used to sign tokens.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the relationship among JWT/JWS, `kid`, JWK, JWKS, and `jwks_uri`; distinguish public verification keys from private signing keys.
2. Design key caching, refreshing, and handling of an unseen `kid` without triggering a JWKS fetch on every request.
3. Plan key rotation with an overlap window so tokens signed by both old and new keys are verified safely.
4. Handle timeouts, TLS errors, HTTP 5xx, malformed JWKS, and expired caches under the principle of **never skipping signature verification**.
5. Configure a Spring Security resource server to verify both signatures and critical claims, and write tests for key rotation and connection loss.

## 2. Trust Model: Tokens Carry Hints, Not Authority to Decide

A signed JWT typically has three parts `BASE64URL(header).BASE64URL(payload).BASE64URL(signature)`. The header and payload are **merely client-supplied data** until the signature is verified. An illustrative header:

```json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "shop-rsa-2026-11"
}
```

- `alg` states the algorithm the token **self-declares**; the resource server must enforce an allowed algorithm list, such as `RS256` only, and verify compatibility between the algorithm and key type. Never accept an algorithm just because the header asks for it; `alg: none` is never a fallback when key fetching fails.
- `kid` (key ID) is a **key selection hint** within the trusted issuer's JWKS. It does not prove who signed the token. Treat `kid` as untrusted data: bound its length and never pass it directly into file paths, SQL queries, URLs, logs, or arbitrary network lookups.
- `typ` can help distinguish token types under an issuer contract (for instance, the JWT access token profile specifies `at+jwt`). Never rely solely on `typ` to validate a token; all claims and signatures must still be verified.

A JWK represents one key in JSON. A JWKS holds a set of JWKs and is typically published over HTTPS:

```http
GET /realms/shop/protocol/openid-connect/certs HTTP/1.1
Host: id.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "shop-jwks-v8"

{
  "keys": [
    {
      "kty": "RSA",
      "kid": "shop-rsa-2026-10",
      "use": "sig",
      "alg": "RS256",
      "n": "<modulus-base64url-of-key-A>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "shop-rsa-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "<modulus-base64url-of-key-B>",
      "e": "AQAB"
    }
  ]
}
```

The `n` values in the example are **placeholders**, not real usable RSA keys. For RSA, `n` and `e` describe the public key; private components such as `d`, `p`, and `q` **must never** appear in a public JWKS. For EC, the public fields are `crv`, `x`, and `y`. `use: sig` indicates a signing key; a JWK may also use `key_ops` to restrict operations. Never use an encryption (`enc`) key to verify a JWS.

**The source of trust must come from system configuration:** the API trusts a configured issuer, obtains `jwks_uri` from configuration or validated issuer discovery metadata, fetches the JWKS over valid HTTPS, and selects a key from that set. Never follow `jku`, `x5u`, or any URL embedded in an unverified JWT: doing so opens SSRF or lets an attacker supply their own verification key.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as orders-api
    participant I as Issuer / JWKS
    C->>A: GET /v1/orders (Bearer JWT)
    A->>A: Bounded header read, check alg/kid
    alt Matching key not in cache
        A->>I: GET jwks_uri (HTTPS, timeout)
        I-->>A: JWKS containing public keys
    end
    A->>A: Select JWK matching kid + alg + kty
    A->>A: Verify signature and iss/aud/exp/nbf
    alt Token valid and authorized
        A-->>C: 200 OK
    else Invalid
        A-->>C: 401 Unauthorized or 403 Forbidden
    end
```

## 3. JWT Verification Pipeline in a REST API

Separate two questions: **"Who signed it, and was the token tampered with?"** is signature verification; **"Is the token meant for this API, still valid, and sufficiently privileged?"** is claim validation and authorization. Both are mandatory.

1. **Accept the token in the right context.** Read the bearer token only from the accepted source (`Authorization` header per contract), bound header/token size, JWS format, and segment count. Opaque tokens require introspection or a separate mechanism; never assume every bearer token is a JWT.
2. **Bind issuer and algorithm.** Accept only configured issuers; configure valid signing algorithms. Never mix keys from multiple issuers into one store keyed solely by `kid`: two issuers can share the same `kid`.
3. **Select the public key.** Look up the JWK in that issuer's JWKS cache by `kid`; validate `kty`, `use`/`key_ops`, key length/curve, and compatible algorithm. If multiple keys share a `kid` ambiguously, reject that keyset/config and alert operations—never pick one at random.
4. **Verify the signature with a standard library.** For RS256, use RSA and SHA-256 per JWS; for ES256, use EC P-256 in the exact JWS signature format. Never hand-roll signature math or decrypt with raw RSA primitives.
5. **Validate claims.** `iss` must match the expected issuer exactly; `aud` must contain the API identifier; `exp` must still be valid; `nbf` (if present) must not be in the future beyond allowed clock skew; enforce `iat`, token type, tenant, client, or scope requirements per system policy. Clock skew should be small and intentionally configured.
6. **Authorize by resource and action.** For instance, `GET /v1/orders/{id}` needs `orders:read` and must still verify the caller is allowed to view **that specific order**. A valid signature never automatically grants access to someone else's data.

Typical mistakes: only calling `Base64URL.decode(payload)` and trusting `sub`; accepting the wrong `aud`; ignoring `exp`; allowing `HS256` alongside `RS256` without strict separation; or trying every available key on an unknown `kid`. These flaws break trust boundaries even when the JWKS endpoint works flawlessly.

## 4. JWKS Caching and Key Refreshing

JWKS is typically fetched over HTTP and can be cached to reduce latency, cost, and dependence on issuer availability. Yet caching also delays when a resource server learns of newly published or revoked keys. The design must align across **the issuer, edge/cache/CDN, and all resource servers**.

| Situation | Recommended Behavior | Rationale |
|---|---|---|
| Cache holds matching key, JWKS is fresh | Verify immediately, no network call per request | Low latency; avoids turning the issuer into a bottleneck |
| Cache reaches refresh threshold | Reload JWKS once per request group with bounded concurrency; may revalidate via ETag | Prevents request thundering herds on TTL expiry |
| Token arrives with a new `kid` | May trigger an early refresh if minimum cooldown has passed; still rate-limited | Supports key rotation while blocking random-`kid` floods |
| `kid` absent even after valid refresh | Cannot verify token, reject | `kid` is not a guarantee that a key exists |
| Receive HTTP `304 Not Modified` for `If-None-Match` | Retain existing keyset and refresh freshness per HTTP policy | 304 carries no new keyset body |
| Receive malformed JWKS, anomalous duplicate `kid`, or weak key | Do not overwrite valid cache with broken data, raise alert | Prevents widespread outages from bad publications |

### Cache State Tiers

An operationally sound design defines at least:

- **Fresh:** keyset fetched and within `max-age`/internal TTL; used under normal verification policy.
- **Refresh due:** refresh threshold reached; only one JWKS fetch task (single-flight) runs at a time; concurrent requests may use the valid cache per configured policy.
- **Stale:** cache exceeded normal TTL. Whether to temporarily use *known keys* for a short window during an issuer outage is an explicitly bounded security decision, not a universal default across SDKs.
- **Empty/unusable:** no trusted keys ever fetched, or safe usage window elapsed; signatures cannot be verified with a matching key.

For example, if the issuer returns `Cache-Control: public, max-age=300`, each instance can keep the JWKS for **up to roughly five minutes under that policy**, unless early refresh is configured. ETags save bandwidth:

```http
GET /realms/shop/protocol/openid-connect/certs HTTP/1.1
Host: id.example.com
If-None-Match: "shop-jwks-v8"
```

```http
HTTP/1.1 304 Not Modified
ETag: "shop-jwks-v8"
Cache-Control: public, max-age=300
```

**Actual TTL behavior depends on the library.** Some JWKS verifiers have their own internal cache, do not honor every HTTP cache header automatically, or refresh only on an unknown `kid`. Read the documentation for your exact running version and verify with a mock JWKS server rather than assuming Spring/Nimbus enables every behavior in the table automatically.

### Preventing Refresh Storms and Random-`kid` Attacks

If every bearer token with an unknown `kid` immediately triggers an HTTP GET to the issuer, an attacker can send thousands of junk JWTs to cause **JWKS fetch amplification**. Recommended safeguards:

1. Set connect/read timeouts, bound response body size, restrict redirects (ideally never follow redirects outside the allowed domain), limit key count in JWKS, and bound `kid` length.
2. Use single-flight: multiple requests needing the JWKS wait on **one** refresh; bound waiting requests and HTTP concurrency.
3. Rate-limit unknown-`kid` refreshes with a cooldown (e.g., tens of seconds per SLA); apply backoff and jitter on endpoint errors. If the cache was just refreshed and still lacks the `kid`, reject immediately.
4. Keep a short-lived negative cache for nonexistent `kid`s, bounded in entry count and key length to prevent memory exhaustion. Never log unbounded client-supplied `kid` values.
5. Retain the last verified JWKS when a new fetch fails, but only use it within an approved **stale policy**. Never treat "fetch failed" as a reason to accept an unverified token.

Example pseudocode describing the **policy to implement/verify**, not built-in Spring code:

```text
verify(jwt):
    header = parse_bounded_jws_header(jwt)
    require header.alg in allowed_algs
    require valid_bounded_kid(header.kid)

    key = jwks_cache.find(issuer, header.kid, header.alg)
    if key == NONE and refresh_cooldown_expired():
        single_flight_refresh_jwks_with_timeout()
        key = jwks_cache.find(issuer, header.kid, header.alg)

    if key == NONE:
        reject_as_unverifiable()  # never skip signature check

    require key_allowed_for_signature(key, header.alg)
    require valid_jws_signature(jwt, key)
    require valid_issuer_audience_time_and_token_type(jwt)
    return authenticated_principal_with_scopes(jwt)
```

This assumes `issuer`/`jwks_uri` are trusted from configuration, the cache stores only keys fetched from that URL, and using older keys honors freshness/staleness policy. When translating pseudocode into real code, distinguish token errors from JWKS dependency errors so HTTP responses and metrics are accurate.

## 5. Planned Overlapping Key Rotation

Token signers and token verifiers update on different cadences. If the issuer starts signing with key B **before** resource servers know key B, widespread 401s occur. If the issuer removes key A **before** the last token signed with A expires, the same outage happens. Separate **publishing the new key**, **starting to sign with the new key**, **stopping signing with the old key**, and **removing the old key** into distinct milestones.

```mermaid
flowchart LR
    P[1. JWKS publishes A + B] --> W[2. Wait for verifier caches to update]
    W --> S[3. Start signing tokens with B]
    S --> O[4. Keep A to verify old tokens]
    O --> R[5. Remove A after token A expiration]
```

Suppose the maximum verifier cache time is 5 minutes, maximum JWT lifetime is 30 minutes, and accepted clock skew is 1 minute. **Illustrative schedule**:

| Milestone | Issuer Signs With | JWKS Publishes | Expected at Resource Server |
|---|---|---|---|
| 09:00 | A | A + B | Caches begin learning key B |
| From 09:06 | B | A + B | Instances already have B before seeing new tokens |
| 09:06–09:37 | B | A + B | Unexpired A tokens still verify cleanly |
| After 09:37, once all valid A tokens expire | B | B | Key A can be removed per operational schedule |

09:37 assumes the **last A token was signed no later than 09:06**, lives at most 30 minutes, plus 1 minute clock skew. If multiple signing instances switch asynchronously, tokens live longer, JWT refresh tokens exist, or CDN caches lag, calculate from the worst case. In practice, add a safety margin and confirm via telemetry before removing A.

Design formulas:

```text
publish(B) <= first_sign(B) - max_key_propagation_delay

remove(A) >= last_sign(A) + max_access_token_lifetime
             + accepted_clock_skew + operational_margin
```

`max_key_propagation_delay` covers JWKS TTL, proxy/CDN delays, polling intervals, and rollout lag. `last_sign(A)` must account for every issuer instance, not just when one node changed config. Never reuse the same `kid` for different key material: caches keyed by `kid` may keep picking the old key and produce hard-to-trace failures.

### Multiple Issuers, Multiple Regions, and Rotation Modes

If the API accepts tokens from multiple issuers, configure **one trust source set per issuer** and scope key lookup to the corresponding issuer. Across multi-region deployments, verify JWKS propagation lag across regions, per-node reloads, and CDN behavior. One issuer using RSA and another using EC need separate algorithm/key-type rules; never loosen rules globally just to get through a rotation.

**Scheduled rotation** can overlap keys. **Emergency revocation due to private-key compromise** has different constraints: keeping A around to support old tokens also allows tokens forged with the compromised key. When compromise is suspected, prioritize blocking A, actively updating or invalidating verifier caches, revoking sessions/tokens if supported by the architecture, assessing impact, and accepting controlled disruption. Self-contained JWTs lack built-in instant revocation: deleting A from JWKS **is not enough** if the API keeps A cached or accepts stale keys.

## 6. When Fetching JWKS Fails: Choose Clear and Safe Responses

Key fetching is an infrastructure dependency of authentication. Distinguish a **genuinely invalid token** from an **API temporarily lacking the data to verify a token**. Regardless of status code, never allow a request into business handlers when the signature has not been verified.

| Event | Verifiable with Existing Trusted Keys? | API Action |
|---|---|---|
| JWKS returns valid 200; signature and claims valid | Yes | Proceed to authorization; may return 2xx |
| Token expired, invalid signature, wrong `iss`/`aud` | Invalid | `401 Unauthorized`, optionally `WWW-Authenticate: Bearer error="invalid_token"` |
| Valid token lacking permission on resource | Yes, but lacks permission | `403 Forbidden` |
| JWKS HTTP 500 or timeout; **fresh** cache has the key | Yes | Verify normally from cache; record refresh failure metric |
| JWKS fails; only **stale** key remains | Depends on bounded stale policy | Accept known keys only within an explicit limit if risk model permits; reject once expired |
| Cold start: empty cache, cannot fetch JWKS | None available | Block business access; may return `503 Service Unavailable` when auth dependency is confirmed down |
| Token with unknown `kid`; freshly refreshed JWKS still lacks key | No | Reject, typically `401`; never try other keys or fetch URLs from token |
| JWKS returns bad JSON, missing `keys`, invalid key, or bad TLS | No trustworthy new keyset | Retain prior valid cache per policy, alert; block requests if unverifiable |

**HTTP conventions must be published consistently:** `401` is for missing/invalid credentials, `403` is for authenticated users lacking permission, and `503` may be used when the system cannot complete authentication due to a temporary key-service outage (such as a cold start with no keys). Do not promise that every JWKS error returns `503`: SDKs/Spring may map fetch failures to `401` by default, and an unknown `kid` can also be junk traffic crafted by an attacker. To expose `503` operationally, map **only errors provably caused by the dependency**, avoid turning HTTP statuses into an attacker oracle, avoid leaking keys/endpoints/stack traces, and test offline behavior.

Example response for an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Access token is invalid or expired"
}
```

Example when the **verification dependency is genuinely unavailable** and the API explicitly maps it to 503:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Authentication is temporarily unavailable"
}
```

Use `Retry-After` only with a sensible retry interval; clients must not retry infinitely or all at once. Gateways/backends need bounded timeouts, proper circuit breakers, exponential backoff with jitter for JWKS calls, and readiness reflecting real verification capability. Never tie liveness probes to the issuer always being reachable: that can cause every pod to restart simultaneously during an issuer outage, amplifying the incident.

### Stale Keys: Balancing Availability Against Key Revocation

Some systems permit **stale-if-error** for keys *previously fetched safely and still matching `kid`*, e.g., an extra 2 minutes during an issuer outage. This keeps existing tokens working while creating a window where revoked keys could still be accepted. To deploy safely:

- Enforce an absolute `max-stale` limit measured from when the key was fetched; never extend indefinitely on repeated timeouts.
- Never use stale mode to accept unseen `kid`s, invalid signatures, expired tokens, or wrong `iss`/`aud`.
- For sensitive resources or suspected key compromise, force **fail closed immediately once fresh cache expires**; availability must not override security requirements.
- When the issuer announces a compromise, actively invalidate caches/denylists and push config to all regions; any scheduled stale policy must have an emergency kill switch.

Remember the distinction: **fail closed** means requests do not execute without successful verification, not necessarily that every network error becomes `401`. Which status code is returned is part of the API contract and exception mapping.

## 7. Configuring a Java/Spring Security Resource Server

Spring Security OAuth2 Resource Server provides built-in library-backed JWT validation. The example below illustrates configuring **one trusted issuer** and a fixed JWKS URL; replace hostnames, audiences, and scopes per environment. Maven dependencies typically require `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server` (plus the corresponding JOSE module for your Spring dependency set).

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com/realms/shop
          jwk-set-uri: https://id.example.com/realms/shop/protocol/openid-connect/certs
```

Configuring both `issuer-uri` and `jwk-set-uri` lets the application validate the configured issuer and know the key URL directly; this can avoid startup dependency on discovery metadata in Spring Boot/Security versions supporting that combination. If you define a custom `JwtDecoder` bean as below, **your bean controls the actual runtime behavior**. Use only the verified issuer's `jwk-set-uri`, never one from a request.

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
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
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated());

        http.oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer,
            @Value("${spring.security.oauth2.resourceserver.jwt.jwk-set-uri}")
            String jwksUri) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder.withJwkSetUri(jwksUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> defaultValidators =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience() != null
                    && jwt.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(new OAuth2Error(
                    "invalid_token", "Required audience is missing", null));
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                defaultValidators, audienceValidator));
        return decoder;
    }
}
```

Items to verify when using this code:

- `SignatureAlgorithm.RS256` is an **intentional allowlist**; if the issuer uses ES256, agree on it and switch the configuration to the matching key type rather than widening algorithms unconditionally. The library must verify the JWS signature before returning a principal.
- `JwtValidators.createDefaultWithIssuer(issuer)` checks the issuer and standard timing conditions for your Spring version; `audienceValidator` is added so tokens intended for another service cannot be used on `orders-api`.
- Spring Security normally maps authorities from `scope`/`scp` claims to `SCOPE_...`; the exact mapping depends on token format and converter. If the issuer uses a custom permission claim, configure the converter explicitly and still enforce per-resource permissions in the service layer.
- This snippet focuses on JWTs. Session/CSRF/CORS settings depend on client and API type (especially cookie-using apps); never disable other protections mechanically.
- Caching, HTTP timeouts, automatic unknown-`kid` refresh behavior, HTTP error mapping, and stale policies **are not defined by this bean**. Check the capabilities of your exact Spring Security/Nimbus version, add client/cache or operational layers if your SLA requires them, and test against a mock JWKS endpoint.

### Controlling Connection Timeouts and the JWKS Endpoint

In production, pick an HTTP client with bounded connect/read timeouts, TLS protection, redirect/body limits, and fetch-count instrumentation. With `NimbusJwtDecoder`, customizing the HTTP client/cache uses different APIs across Spring Security versions; verify your project version before writing extra configuration. For example, some versions expose `restOperations(...)` or `cache(...)` builders, yet these do not automatically implement all the negative-caching, single-flight, and stale-if-error rules above.

On the issuer side, ensure `jwks_uri` is publicly reachable and highly available, returns the proper `Content-Type`, never leaks private keys into JSON, sets sensible cache headers, uses valid TLS, and publishes A+B early enough. Making JWKS public **does not** mean anyone can update it; the key-publishing pipeline must be strictly access-controlled and audited.

## 8. Testing at the Right Layer: Controller Tests Alone Are Insufficient

`MockMvc` tests with `spring-security-test` can verify request matchers and scopes without a running issuer:

```java
// Illustrative inside a MockMvc test with a /v1/orders/{id} controller.
mockMvc.perform(get("/v1/orders/123")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mockMvc.perform(get("/v1/orders/123")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile"))))
    .andExpect(status().isForbidden());
```

Requests using `jwt()` here **inject a mock `Authentication`**, so they do not prove that the JWKS endpoint, signature, or `aud` is truly verified. Tests need the controller and matching permission data; if the service also checks order ownership, the fixture must satisfy ownership to get 200.

To test cryptographic verification and key rotation, write an **integration test** running the real `JwtDecoder` against a mock HTTP server (WireMock/MockWebServer) and test-generated RSA keypairs, signing JWSs with private keys A/B. In tests, point `jwk-set-uri` to the mock server's localhost **via trusted test configuration**, never from the JWT. Use a controllable/fixed clock when testing `exp`, `nbf`, and TTL boundaries precisely.

| Test Scenario | Data and Conditions | Expected Outcome to Verify |
|---|---|---|
| Valid A | JWKS has A; JWT signed by private key A, right iss/aud, unexpired | Authentication succeeds with expected scopes |
| Forgery blocked | JWT declares `kid=A` but is signed by private key X | Invalid signature, rejected |
| Unknown kid after rotation | Cache has only A, endpoint then publishes A+B and token is signed with B | After valid refresh, token B verifies per retry/cooldown policy |
| Overlap | JWKS has A+B; both tokens A and B are unexpired | Both verify |
| Key A removed | JWKS has only B and cache has updated | Token A no longer verifies with A; stale handled per policy |
| Invalid claims | Valid signature but another API's `aud`, unknown `iss`, past `exp`, future `nbf` | Rejected before reaching controller |
| JWKS returns 500/timeout | Fresh cache with A vs. empty cache | Fresh cache can still verify A; empty cache blocks requests |
| JWKS returns 304 | Cache previously held A; server returns 304 for known ETag | Keeps using A; does not try to parse 304 body as JSON |
| Malformed JWKS data | Invalid JSON, empty `keys`, ambiguous duplicate `kid`, incompatible key | Rejects broken keys; keeps prior valid cache per policy |
| Unknown-kid flood | Hundreds of tokens with random `kid`s | JWKS fetch count is bounded, no thread/memory exhaustion |
| Malicious header URL | JWT has `jku: http://169.254.169.254/...` | Zero outbound requests to the token-supplied URL |
| TLS/redirect error | Expired certificate or redirect to unknown host | Never silently disables TLS or trusts new host |

Tests should assert **fetch counts** and timestamps via mock-server metrics/counters, not just API status codes. If a library version lacks the expected refresh/stale behavior, adjust the configuration or mechanism rather than altering the test to hide the discrepancy.

### Manual HTTP Testing (With a Valid Signed Test Token)

```bash
# 1) Valid token with orders:read
curl -i -H "Authorization: Bearer $VALID_ACCESS_TOKEN" \
  https://api.example.com/v1/orders/123

# 2) Expired or tampered-signature token: expect 401
curl -i -H "Authorization: Bearer $INVALID_ACCESS_TOKEN" \
  https://api.example.com/v1/orders/123

# 3) No token: expect 401 if endpoint requires authentication
curl -i https://api.example.com/v1/orders/123
```

Never put real access tokens in logs, public issues, or shared shell history. For `403`, use a **validly authenticated** token missing `orders:read` or lacking permission on the order; an invalid-signature token cannot test authorization.

## 9. Observability, Alerting, and Runbook for Rotation Failures

Minimum metrics should partition by configured `issuer` (bounded label, avoid arbitrary `kid` labels):

- `jwks_fetch_total{outcome=success|not_modified|timeout|http_error|invalid_body|tls_error}`; latency histogram, retry count, and last successful fetch timestamp.
- Cached keyset age, count of instances on older keysets, unknown-`kid` refresh count, and cooldown/rate-limit rejections.
- `jwt_validation_total{reason=signature|issuer|audience|expired|nbf|unknown_kid|jwks_unavailable|success}` using bounded reason categories.
- 401/403/503 rates by endpoint/region; watch for spikes immediately after issuer key changes.

Never attach full tokens, sensitive payloads, unsanitized `kid` values, or JWK private material to logs/traces. You may log normalized/truncated `kid`s in controlled environments or hashes to correlate across instances; always bound metric cardinality.

**Quick runbook** when 401s spike right after rotation:

1. Confirm `iss`, `aud`, and `kid` of a sample token via a secure channel; compare against configured issuer and `jwks_uri`. Never share raw tokens.
2. Inspect the JWKS endpoint over HTTPS from each region: status/cache headers, whether key B is present, whether `kid` is unique, and whether `alg/kty` match.
3. Check the verifier's last JWKS refresh time, effective TTL, and fetch error categories; distinguish stale caches from bad signatures/claims.
4. If the issuer started signing with B too early, restore A+B publication and synchronize controlled cache refreshes; avoid deleting A while old tokens remain valid. Never disable signature verification as a "hotfix."
5. If it is a key compromise, trigger emergency revocation, invalidate caches holding the compromised key, evaluate issued tokens, and monitor for forgery.
6. After recovery, test both A and B tokens, record actual propagation and switchover times, and tune rotation schedules, TTLs, cooldowns, and alerts.

## 10. Practice Exercises

### Exercise 1 — Planning a Key Rotation Schedule

`payments-api` has a maximum JWKS cache of 8 minutes, maximum JWT access-token lifetime of 20 minutes, and 2 minutes of clock skew. The issuer runs two signing clusters across two regions; the slower cluster stops signing with A at 11:15. Propose the **latest** time to publish B before signing with B begins at 11:00, and the **earliest** time A may be removed. Add considerations if a CDN can serve stale JWKS beyond the expected TTL.

*Check hint:* if propagation truly takes at most 8 minutes, publish B no later than **10:52**; A should only be removed **after 11:37** (11:15 + 20 + 2 minutes), plus safety margin and cache propagation time if needed. Because the slower region still signs with A until 11:15, you cannot calculate from the faster region's 11:00 cutoff. If a CDN extends propagation, publish B correspondingly earlier.

### Exercise 2 — Designing a Policy for JWKS Failures

Write a decision table for four cases: `(a)` fresh cache has A + token signed with A; `(b)` empty cache + issuer timeout; `(c)` cache stale for 15 minutes + new `kid=B` token; `(d)` fresh cache has A + token claims `kid=A` with an invalid signature. Pick appropriate HTTP status codes, metrics to record, and specify which case may use stale-if-error.

*Check hint:* `(a)` verify normally; `(b)` fail closed, consider 503 for broken dependency; `(c)` cannot use A to verify B, reject and refresh per cooldown; `(d)` 401 due to invalid signature. Stale-if-error only applies to **known** keys, within policy bounds, and when no compromise alert is active.

### Exercise 3 — Configuration and Integration Tests

Build `orders-api` with Spring Security per the example, adding a mock JWKS server supporting 200, 304, 500, and timeouts. Generate RSA keypairs A/B in tests, sign tokens with valid/wrong `aud`, and observe refreshes when `kid=B` appears. Verify that `jwt()` in `MockMvc` authorization tests **does not** replace real signature-decoding integration tests.

*Passing criteria:* at least one wrong-signature test, one wrong-`aud` test, one A+B overlap validity test, one empty-cache-during-JWKS-failure test, one JWKS fetch-count measurement under an unknown-`kid` storm, and one malicious `jku` URL test producing zero outbound requests.

### Exercise 4 — Security Incident Analysis

Operations discovers that private key A may have been exposed; the issuer already switched to B, yet the API uses a stale cache of A for 60 more minutes. Analyze the risk of forged tokens signed with A and provide an ordered response across issuer, API, gateway, monitoring, and affected users. Explain why "deleting A from JWKS" does not immediately invalidate all A tokens.

*Check hint:* verifiers need active cache/key-A invalidation, token/session restriction or revocation, temporary tightening of stale policy, monitoring of 401/503s, and impact assessment of forged tokens. Key A remaining in caches can still verify tokens until caches are replaced or purged.

## 11. Production Readiness Checklist

| Group | Self-Check Question |
|---|---|
| Trust | Are `issuer` and `jwks_uri` configured from trusted sources using valid HTTPS/TLS? Are `jku`/`x5u` from JWTs ignored? |
| Crypto | Is there an algorithm allowlist, validation of `kty`, `kid`, use/key_ops, and rejection of invalid signatures/claims? |
| Claims | Are `iss`, `aud`, `exp`, `nbf`, token type, scopes, and per-resource permissions verified accurately? |
| Rotation | Is the new key published early enough before signing? Is the old key kept until the last token expires? Is there an emergency revocation plan? |
| Availability | Are cache/TTL measured? Are timeouts, cooldowns, single-flight, backoff/jitter, body limits, and key-count limits in place? |
| Failure | Do cold starts, unknown `kid`s, timeouts, TLS errors, and malformed JWKS fail closed? Are stale policies bounded with an emergency kill switch? |
| Operations | Are there per-issuer/region metrics, post-rotation alerts, real signature tests, and an incident runbook? |

## 12. Recommended Standards Reading

- **RFC 7517 — JSON Web Key (JWK):** structure of JWK/JWKS and the `keys` field.
- **RFC 7515 — JSON Web Signature (JWS):** signatures and headers in compact serialization.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure and registered claims such as `iss`, `aud`, `exp`, and `nbf`.
- **RFC 8725 — JWT Best Current Practices:** guidance against algorithm confusion, cross-JWT confusion, and verification flaws.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** how authorization servers publish metadata (including `jwks_uri`).
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token usage and `WWW-Authenticate` messages.
- **Spring Security Reference — OAuth 2.0 Resource Server JWT:** decoder behavior, validators, issuer/JWK Set configuration, and version-specific customization.

The core principle of the architecture is that **the issuer holds private keys to sign, the REST API trusts only public keys from the configured issuer's JWKS, and every request passes signature + claim + permission checks**. Successful key rotation requires overlapping issuance and verification windows; resilient key-fetch handling requires bounded caching, tested recovery, and zero authentication bypasses.
