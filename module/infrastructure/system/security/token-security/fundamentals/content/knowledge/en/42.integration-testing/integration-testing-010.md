# Testing Key Rotation in JWT Systems

## 1. Objectives of Key Rotation Testing

**Key rotation** is the process of replacing an active token-signing key with a new key while keeping Resource Servers able to verify valid tokens during the transition window. For JWS-signed JWT access tokens, the Authorization Server holds the private signing key, and APIs/resource servers typically receive public keys via JWKS to verify signatures.

Integration tests must prove the entire chain works properly:

- The Authorization Server issues new tokens using the exact activated key version.
- The new public key is published and reachable by verifiers before new tokens are issued.
- Tokens signed with the old key continue to be accepted during the policy overlap window.
- Tokens signed with the new key are accepted once the signer switches keys.
- The old key is removed from signing eligibility and eventually retired from trust once no valid tokens need verification.
- A compromised key can be invalidated within the committed incident response SLA.
- Tenants, issuers, audiences, and algorithms are never confused during key transitions.

**A test that merely calls a JWT creation helper or inspects JWKS JSON is not a key rotation integration test.** You must exercise the flow across the signer/Authorization Server, the JWKS endpoint, the Resource Server's key cache, and an API that actually verifies tokens.

## 2. Terminology and Key States to Align On

| Component | Meaning in Rotation |
|---|---|
| **Signing key** | Private key used to sign JWTs; must be protected in KMS/HSM or a controlled key store |
| **Verification key** | Public key used to verify signatures; may be published via JWKS |
| **JWK / JWKS** | Representation of a public key / set of public keys |
| **kid** | Key ID in the JOSE header; helps select the public key from trusted keys |
| **Issuer (iss)** | Authorization Server issuing tokens; defines the trust namespace |
| **Audience (aud)** | Resource Server the token is issued for |
| **Key version** | Key version in the registry/KMS; not necessarily identical to `kid` |
| **Overlap window** | Period during which verifiers accept both the old key and the new key |
| **Emergency revocation** | Disabling a compromised key per incident response procedure |

A typical lifecycle:

```text
PENDING -> PUBLISHED -> ACTIVE -> VERIFY_ONLY -> RETIRED
                           |
                           +-> COMPROMISED / REVOKED
```

- **PENDING:** key has been created but not yet published or used.
- **PUBLISHED:** public key appears in JWKS; the signer may still be signing with the old key.
- **ACTIVE:** key is permitted to sign new tokens and verify tokens.
- **VERIFY_ONLY:** key stops signing new tokens but still verifies unexpired old tokens.
- **RETIRED:** key is no longer used for signing or verifying after the required window ends.
- **COMPROMISED/REVOKED:** key is suspected exposed; stop signing and remove from trust per emergency procedure.

Not every system must store states with these exact names, but equivalent states are needed to test transitions and operational permissions.

## 3. Normal Rotation Procedure and Mandatory Order

Suppose the Authorization Server currently signs with `K1` and prepares to switch to `K2`.

```mermaid
sequenceDiagram
    autonumber
    participant K as KMS / HSM
    participant AS as Authorization Server
    participant J as JWKS endpoint
    participant RS as Resource Server
    AS->>K: Create key K2
    K-->>AS: Key reference + public key
    AS->>J: Publish public K2, keep K1
    RS->>J: Refresh JWKS
    J-->>RS: K1 + K2
    Note over RS: Verifier already knows K2
    AS->>K: Switch signer to K2
    AS-->>RS: Issue new tokens signed with K2
    RS->>RS: Verify K2 tokens
    Note over AS,RS: K1 tokens remain valid during overlap
    AS->>J: Remove K1 after old tokens expire
    RS->>J: Refresh JWKS
    J-->>RS: Only K2 remains
```

Recommended sequence:

1. Create `K2` in KMS/HSM with an allowed algorithm and key type.
2. Store metadata and assign a new `kid`, unique within the resolver scope.
3. Publish **public key K2 before signing tokens with K2**.
4. Wait for or verify that Resource Servers can receive `K2` per JWKS refresh/cache policy.
5. Switch the signer to `K2`; from this point on, new tokens carry `kid=K2`.
6. Retain public key `K1` to verify unexpired old tokens.
7. After the last `K1` token expires, plus clock skew and cache/propagation margin per policy, remove `K1` from JWKS.
8. Verify that verifiers stop accepting `K1`.

**Never delete K1 immediately upon switching the signer.** Doing so causes still-valid `K1` access tokens to be rejected even though they were legitimately issued. Conversely, do not retain `K1` indefinitely once no verification need remains.

The retention formula for the old key must reflect real configuration:

```text
minimum_retention_for_K1 =
    latest_expiry_of_tokens_signed_by_K1
  + allowed_clock_skew
  + verifier_cache_and_propagation_margin
```

If token lifetimes vary by client or tenant, calculate from the **latest expiration time of tokens actually issued with K1**, not merely the current default TTL.

## 4. Integration Test Environment Architecture

An adequate test environment can consist of:

| Component | How to Set Up in Tests | What to Observe |
|---|---|---|
| Authorization Server / signer | Test instance or service running with a test key provider | Issued tokens have accurate `kid`, `iss`, `aud`, `exp` |
| KMS/HSM adapter | Fake/stub for integration tests; sandbox KMS for system tests | Key creation, signing, permissions, disabling, and failures |
| JWKS endpoint | Test HTTP server able to update responses across phases | Public keys published/removed, cache headers |
| Resource Server | Real application using JWT decoder/JWKS resolver | `K1`/`K2` tokens accepted/rejected |
| Clock | `FixedClock` or controllable clock | `exp` boundaries, overlap, and clock skew |
| Cache | Real library cache or test cache adapter | TTL, refresh, unknown `kid`, invalidation |
| Test observer | HTTP recorder, audit sink, and log capture | JWKS fetch count, no leaked private keys/tokens |

Split tests into three layers:

1. **Unit tests:** key registry states, tenant/key mapping, time calculations, and state transition policies.
2. **Component/integration tests:** signer, JWKS endpoint, JWT decoder, and cache communicating with each other.
3. **End-to-end/security tests:** issuing tokens via the Authorization Server, calling APIs through the security filter chain, rotating keys, and observing real HTTP results.

Never use production private keys in tests. Generate dedicated key pairs per test run or use test-only key fixtures. If using a sandbox KMS/HSM, isolate accounts/projects and IAM policies from production.

## 5. Token Fixtures to Prepare

A test suite should build tokens with controllable keys and claims:

| Token Fixture | Signing Key | Key Claims | Purpose |
|---|---|---|---|
| `T1-old` | K1 | Right `iss`, `aud=orders-api`, unexpired `exp` | Pre-rotation token |
| `T2-new` | K2 | Right `iss`, `aud=orders-api`, unexpired `exp` | Post-rotation token |
| `T-wrong-kid` | K1 or another key | Nonexistent `kid` | Unknown key test |
| `T-wrong-iss` | K2 | Different issuer from config | Issuer validation test |
| `T-wrong-aud` | K2 | Different API audience | Audience validation test |
| `T-expired` | K1 | Past `exp` | Expiration test |
| `T-forged` | Attacker-created key | May spoof `kid=K1` | Invalid signature test |
| `T-wrong-alg` | Incompatible key | Algorithm outside allowlist | Algorithm policy test |
| `T-tenant-A` | Tenant A key | `tid=A` | Tenant binding test |
| `T-tenant-B` | Tenant B key | `tid=B` | Cross-tenant rejection test |

Tokens must be signed using a real JOSE/JWT library. Do not edit the payload of an already-signed token and expect the signature to stay valid; to test different claims, build a new token fixture and sign it with the corresponding test key.

## 6. Testing Publish-Before-Sign

This is the most critical test to prevent a verification gap during key rotation.

**Setup:**

- Initial JWKS contains only public `K1`.
- Authorization Server is signing tokens with `K1`.
- Resource Server has fetched JWKS `K1` and cached it.

**Execution:**

1. Create `K2`.
2. Add public `K2` to JWKS while keeping `K1`.
3. Trigger a Resource Server JWKS refresh or simulate cache TTL expiration.
4. Verify the verifier sees `K2`.
5. Switch the signer to `K2`.
6. Issue `T2` and call a protected endpoint with `T2`.

**Assertions:**

- JWKS contains both `K1` and `K2` before the signer begins issuing `T2`.
- `T2` carries header `kid=K2`.
- The Resource Server verifies `T2` successfully.
- `T1` still verifies successfully during overlap.
- There is no window where new tokens receive 401 because the verifier does not yet know public `K2`.

Even if the system allows an unknown `kid` to trigger a JWKS refresh, that mechanism must still be tested as bounded and must not replace publish-before-sign ordering. Relying solely on unknown-kid refreshes can cause transient failures when the JWKS endpoint is slow or caches do not update.

## 7. Testing Overlap: Old and New Tokens Valid Simultaneously

After the signer switches to `K2`, the Resource Server must accept both unexpired `K1` tokens and new `K2` tokens.

| Time Point | JWKS | Issued Token | Required Result |
|---|---|---|---|
| Before rotation | K1 | T1 signed by K1 | T1 succeeds |
| K2 published | K1 + K2 | T1 signed by K1 | T1 succeeds |
| Signer switched | K1 + K2 | T2 signed by K2 | T2 succeeds |
| During overlap | K1 + K2 | T1 and T2 | Both succeed if claims are valid |
| After T1 expires | K1 + K2 | T1 | 401 due to expired token |
| K1 removed and cache updated | K2 | T2 | T2 succeeds; K1 tokens are rejected |

Test across multiple Resource Server instances as well. When multiple pods maintain independent JWKS caches, one pod might know `K2` while another still serves an old cache. Distributed tests should verify that the rollout/refresh strategy meets the SLA rather than testing only a single instance.

## 8. Testing JWKS Caching, Refresh, and Unknown `kid`

Resource Servers typically cache JWKS using HTTP cache headers or internal library caches. Rotation must be tested with real caching enabled.

Scenarios:

- **Fresh cache:** `K1` tokens are verified using the cached key without fetching JWKS on every request.
- **Expired cache:** the verifier fetches updated JWKS and verifies `K2`.
- **Unknown `kid`:** the verifier may execute one controlled refresh and reject if the key still does not exist.
- **Concurrent requests with unknown `kid`:** must not trigger hundreds of simultaneous JWKS fetches; requires single-flight/coalescing or rate limiting.
- **JWKS endpoint timeout:** must not accept tokens whose keys cannot be verified.
- **JWKS returns malformed JSON or invalid key schema:** the verifier rejects the refresh and does not overwrite a good cache with corrupted data.
- **JWKS has duplicate `kid`:** the resolver must reject or handle per explicit policy; never pick arbitrarily.
- **JWKS alters public key material while reusing `kid`:** must not treat the same `kid` as the same key if key material changed outside the rotation contract.

JWKS response example:

```http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=60
ETag: "jwks-version-2"

{"keys":[{"kty":"RSA","kid":"K1","use":"sig","alg":"RS256","n":"...","e":"AQAB"},{"kty":"RSA","kid":"K2","use":"sig","alg":"RS256","n":"...","e":"AQAB"}]}
```

Key parameters are abbreviated above. Tests should check `ETag`, `Cache-Control`, conditional requests (`If-None-Match`), and how the library handles 304 when HTTP caching is used. Do not assume all JWT decoders cache identically; verify the behavior of the running implementation.

**Unknown `kid` must never lead to trust-on-first-use.** Verifiers must never fetch arbitrary `jku`/`x5u` URLs from a token or download keys from caller-controlled domains. Use only the JWKS URI bound to the configured trusted issuer.

## 9. Testing Old Key Removal After Overlap

Once the last `K1` token has expired, the issuer can remove public `K1` from JWKS. Tests must check two conditions:

1. No valid tokens still require `K1` for verification per lifetime/clock skew policy.
2. Verifiers have refreshed their key set and no longer accept `K1` tokens.

Test procedure using a fixed clock:

- Issue `T1` at time t0 with a defined lifetime.
- Switch signer to `K2`.
- Keep `K1` in JWKS during overlap.
- Advance the test clock past `T1.exp + allowedClockSkew`.
- Remove `K1` from JWKS.
- Trigger or wait for cache refresh per contract.
- Call the API with `T1` and assert 401.
- Call the API with `T2` and assert it still succeeds.

Distinguish the reason for 401: once `T1` expires, requests fail due to `exp` even if `K1` remains in JWKS. Therefore, add a test where `T1` **is still unexpired yet `K1` has been removed**, proving the verifier no longer trusts the old key; use appropriate fixtures and clocks to verify the exact cause.

## 10. Testing Emergency Rotation on Key Compromise

Normal rotation permits an overlap window to avoid disrupting valid tokens. When a private key is compromised, the requirement changes: **stop trusting the exposed key as fast as possible per incident policy**, including still-unexpired signed tokens.

Steps to test:

1. Mark `K1` as `COMPROMISED`.
2. Block all new signing operations with `K1` at the KMS/HSM and signer.
3. Switch the signer to new key `K2` if already provisioned; otherwise generate a new key per incident procedure.
4. Remove `K1` from JWKS or emit a denylist/key-status signal to verifiers.
5. Invalidate caches/refresh key sets within the revocation SLA.
6. Confirm `T1` is rejected across all Resource Server instances.
7. Confirm `T2` signed by `K2` is accepted.
8. Confirm the system does not fall back to a shared key or another tenant's key.
9. Record audit events for compromise/disable/rotation without storing raw private keys or tokens.

**Offline JWT verification does not provide instant revocation by itself.** If Resource Servers cache public `K1` and verify signatures locally, `T1` can remain accepted until caches update or tokens expire. If strict emergency revocation is required, implement a mechanism such as a key denylist/status check, introspection, push invalidation, or very short token lifetimes combined with cache policy. Tests must measure the **elapsed time from marking compromise until every verifier rejects the token**, rather than merely checking that the JWKS endpoint dropped `K1`.

## 11. Testing Multi-Tenant Key Rotation

If each tenant has dedicated signing keys, rotation must preserve tenant binding:

- Tenant Acme has `K1-A` and `K2-A`.
- Tenant Northwind has `K1-N` and `K2-N`.
- JWKS may be shared or separated by issuer, yet the resolver must identify the exact trust namespace.
- `kid` must be unique within the resolver scope; the registry must track which tenant owns each key.
- Acme tokens must never verify with Northwind keys even if `kid` accidentally collides.
- Rotating Tenant A must not cause Tenant B's valid tokens to be rejected.
- Tenant A's KMS signer must never invoke Tenant B's key reference.

| Test | Expected Result |
|---|---|
| `T1-A` and `T2-A` during overlap | Both valid for Acme while claims are unexpired |
| `T1-N` while Acme rotates | Northwind is unaffected |
| Acme token sent to Northwind request | 403/401 per policy; no cross-tenant access |
| Duplicate `kid` across two namespaces | Resolver uses trusted issuer/namespace; never picks the wrong key |
| Acme KMS permission accessing Northwind key | Access denied and audited |
| Disabling Acme key | Only Acme is affected, unless a shared-key/issuer failure is explicitly defined |

Never select a tenant key solely from an unverified `tid` inside the JWT. Tenant context must come from the verified route/client/session; `kid` is only a selector within a trusted key set. After signature verification, verify `iss`, `aud`, and tenant claims match the request context.

## 12. Testing Algorithms, Key Types, and Key Confusion

Key rotation is also when bugs from switching algorithms or key types often appear. Include tests for:

- `RS256` → `RS256` with a new RSA key version.
- Changing key size/curve only when explicitly supported by both verifier and profile.
- `PS256`/`ES256` accepted only when configured in the allowlist.
- `alg=none` JWTs rejected.
- Tokens declaring an algorithm incompatible with the key type rejected.
- Never reusing the same `kid` for two different key materials in the same resolver namespace.
- Never trusting `jku`/`x5u` headers self-declared by tokens.
- Rejecting keys with inappropriate `use`/`key_ops` if the implementation checks those attributes.
- Never falling back to an HMAC secret when RSA verification fails, or vice versa.
- Never accepting an ID token as an access token merely because both are signed with the same key.

**Key rotation does not equal algorithm rotation.** If you must also change algorithms, separate that into a migration with its own compatibility matrix and dedicated tests. Changing key, algorithm, issuer, and token profile simultaneously makes pinpointing verifier rejections difficult.

## 13. Testing KMS/HSM and Signing Permissions

For signers backed by KMS/HSM, integration tests must verify key access permissions rather than just checking that a JWT was produced.

| Test Case | Expected Result |
|---|---|
| Signer authorized for tenant's `ACTIVE` key | Signing succeeds |
| Signer calls unactivated `PENDING` key | Rejected |
| Signer calls `VERIFY_ONLY`/`RETIRED` key | Cannot sign new tokens |
| Tenant A signer calls Tenant B key | Access denied |
| Disabled/compromised key | Signing command fails |
| KMS throttling/timeout | Issuer fails closed; no shared fallback used |
| KMS returns public key mismatching key reference | Key not published or used |
| KMS rotates version while registry is unupdated | Does not issue tokens with wrong `kid`/key mapping |
| KMS audit log | Records principal, key reference, operation, timestamp; no private keys/tokens |

You do not need a production KMS for every test. Use a fake adapter for component tests, then run a controlled suite of smoke/integration tests against a sandbox KMS/HSM. Fakes must simulate success, permission denied, timeout, and disabled keys so no failure modes are missed.

## 14. Spring Security Test Example via Mock JWKS Endpoint

A Spring Security Resource Server can configure its JWT decoder against a test JWKS endpoint. Exact setup depends on the Spring Security/Nimbus version and HTTP mock server used.

Illustrative pseudocode:

```java
@Test
void acceptsOldAndNewKeysDuringOverlap() {
    // JWKS initially contains K1.
    jwksServer.publish(publicJwk(k1));
    resourceServer.startWithJwkSetUri(jwksServer.uri());

    String oldToken = tokenSignedBy(k1, "K1", clock.instant().plusSeconds(600));
    assertStatus(resourceServer.get("/api/orders", oldToken), 200);

    // Publish K2 before switching signer.
    jwksServer.publish(publicJwk(k1), publicJwk(k2));
    resourceServer.refreshJwks();

    signer.activate(k2);
    String newToken = tokenSignedBy(k2, "K2", clock.instant().plusSeconds(600));

    assertStatus(resourceServer.get("/api/orders", newToken), 200);
    assertStatus(resourceServer.get("/api/orders", oldToken), 200);
}
```

This is **pseudocode**, not a compile-ready test class. In real tests, wire `jwksServer`, `resourceServer`, `signer`, and helpers to your real application or project test harness. The key is that tests traverse **real HTTP resource endpoints and the real JWT decoder**, rather than calling a `verifySignature()` helper directly and concluding rotation works.

An additional test group:

```java
@Test
void rejectsOldKeyAfterEmergencyRevocation() {
    jwksServer.publish(publicJwk(k1), publicJwk(k2));
    resourceServer.refreshJwks();

    String oldToken = tokenSignedBy(k1, "K1", futureExpiry());

    keyRegistry.markCompromised("K1");
    jwksServer.publish(publicJwk(k2));
    resourceServer.invalidateKeyCache();

    assertStatus(resourceServer.get("/api/orders", oldToken), 401);
}
```

The pseudocode above assumes the verifier has a sufficiently strong invalidation/status mechanism. If the implementation uses only offline JWKS caching without push invalidation, tests must simulate the exact TTL/refresh behavior and measure actual latency; never insert an imaginary `invalidateKeyCache()` call that does not exist and claim instant revocation.

## 15. Testing Observability and Rollout Operations

During rotation, telemetry must reveal status without exposing credentials.

You can log:

```json
{
  "event": "jwt_key_rotation",
  "issuerId": "auth-prod",
  "keyId": "K2",
  "keyState": "ACTIVE",
  "operation": "signing_key_activated",
  "timestamp": "2026-11-23T10:00:00Z",
  "correlationId": "rotation-123"
}
```

Never log private keys, secrets, raw JWTs, sensitive full claims, or token responses. `kid` is usually not a secret, yet evaluate whether it reveals internal tenant/key structure before emitting it into public logs.

Metrics to monitor:

- Tokens issued by `kid`/issuer/tenant.
- Verification success/failure rates by key ID and reason.
- Unknown-kid refresh counts and JWKS fetch latency.
- Cache age, JWKS version/ETag, and count of verifiers holding the new key.
- KMS signing latency, throttling, and permission errors.
- Unexpired tokens still signed with the old key.
- Completion time of normal rotation and emergency revocation.
- Anomalous 401 rates at each rollout step.

Test rollouts across multiple Resource Server replicas, multiple regions if applicable, and independent caches. One instance succeeding does not prove every instance has received the new key. In multi-region setups, measure propagation and set rollout gates based on empirical data.

## 16. Comprehensive Test Matrix

| Group | Core Test | Expectation |
|---|---|---|
| Initial state | K1 signs and verifies | K1 tokens succeed |
| Publish | K2 appears in JWKS before signing | No key gap |
| Switch signer | T2 carries `kid=K2` | T2 succeeds |
| Overlap | T1 and T2 both unexpired | Both succeed |
| Retire | T1 expires, K1 removed from JWKS | T1 rejected, T2 still succeeds |
| Unknown `kid` | Unknown `kid`, bounded JWKS refresh | Untrusted keys rejected |
| JWKS outage | Endpoint fails when cache expires | Fail closed per policy |
| Cache | Multiple verifiers/replicas with different caches | All converge within SLA |
| Compromise | K1 disabled/denylisted | K1 tokens rejected within revocation SLA |
| Tenant | A rotates while B keeps operating | No cross-tenant access; other tenants unaffected |
| Algorithm | `alg` outside allowlist, wrong key type | Rejected |
| KMS | Permissions/timeouts/disabled keys | No fallback to wrong keys |
| Observability | Logs/traces/metrics | No leaked tokens/private keys |
| Recovery | Signer rollback or JWKS recovery per runbook | No trust gaps or compromised key usage |

Every test should assert **HTTP status**, **WWW-Authenticate/error category**, **fixture token headers/claims**, **JWKS fetch count**, **key state**, and **audit events** where appropriate. Do not assert only 200/401 status codes; confirm whether rejections occurred due to expiration, unknown key, issuer mismatch, or tenant mismatch.

## 17. Pre-Completion Checklist for Rotation

1. New key is created in KMS/HSM with unique metadata and key ID.
2. New public key is published in JWKS before the signer uses the new key.
3. Resource Servers can fetch the new key; cache/propagation timing is measured.
4. New tokens are signed with the right key version and carry the exact `kid`.
5. Old and new tokens both verify during normal overlap.
6. `K1` stops signing new tokens while remaining valid for verification as long as needed.
7. `K1` is removed after old tokens expire and the cache window closes.
8. Unknown `kid`, JWKS outages, and malformed JWKS do not cause verifiers to fail open.
9. Emergency compromise tests prove all verifiers reject the old key within SLA.
10. Multi-tenant tests confirm Tenant A's key never verifies Tenant B's tokens.
11. KMS/HSM permission tests confirm signers use only granted keys.
12. Logs, traces, metrics, and audits contain no tokens or private keys.
13. Runbooks exist for normal rotation, emergency revocation, and recovery.
14. Rollout is verified across all relevant replicas and regions.

**Core Principle:** Rotation succeeds when the issuer signs with the new key only after the public key has been distributed, verifiers accept both old and new tokens strictly during overlap, and the old key is retired from trust on schedule. Upon compromise, prioritize disabling the key within SLA and measuring results across all Resource Servers rather than checking only the JWKS endpoint.

### Reference Standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature structure and JOSE headers.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK and JWKS.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and expiration.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): Authorization Server metadata and discovery.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithms, issuer, audience, and JWT validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
