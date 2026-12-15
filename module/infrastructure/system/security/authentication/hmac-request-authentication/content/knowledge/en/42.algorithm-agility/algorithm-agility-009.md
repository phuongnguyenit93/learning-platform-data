# Rollback algorithm in HMAC Request Authentication

## 1. Why does an authentication algorithm need a rollback plan?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, clients use a **shared secret** to sign canonicalized HTTP request bytes; the server recomputes the HMAC to verify the sender and the integrity of signed fields. The contract can include HTTP method, URI/query, headers, body digest, timestamp, and nonce. Only after authentication does the server decide whether the principal is authorized to access the resource.

Suppose an API currently uses HMAC-SHA-256 and deploys a new profile using HMAC-SHA-512. During canary rollout, some clients report authentication errors because their SDK produces a mismatched canonical path behind a reverse proxy. Without controlled rollback, the server might silently try the old algorithm whenever the new signature fails; an attacker able to send arbitrary requests could exploit that branch to force acceptance of a weaker mechanism or a signing contract missing critical headers.

**Rollback algorithm** is an intentional operational action reverting a cohort of clients or a service from a new signing/verification profile back to a **previously approved, still sufficiently secure legacy profile**, within controlled scope, time bounds, and policy. The goal is restoring interoperability when a rollout fails without sacrificing cryptographic bindings, anti-replay, key identification, or authorization.

Rollback is an action **controlled by trusted configuration/policy**; it is never a right for unauthenticated requests to pick an arbitrary algorithm.

## 2. Distinguishing rollback from fallback, downgrade, and key rotation

| Term | Meaning | HMAC scenario |
| --- | --- | --- |
| **Algorithm rollback** | System operators proactively let a principal return to a still-permitted legacy profile. | Temporarily accepting `hmac-v1` for Partner A after a broken `hmac-v2` rollout. |
| **Automatic fallback** | Verifier silently tries another algorithm/profile when the initial check fails. | Receiving `hmac-v2`, failing HMAC-SHA-512, then automatically trying HMAC-SHA-256. **Forbidden**. |
| **Downgrade attack** | Attacker forces both sides to accept a weaker mechanism than policy requires. | Client is pinned to v2, yet request version is mutated so the server verifies as v1. |
| **Key rotation** | Replacing key ID/shared secret while potentially keeping algorithm and canonical contract unchanged. | Moving from `key-2026-a` to `key-2026-b` under the same `HmacSHA256`. |
| **Application rollback** | Reverting to a prior software build; may or may not change permitted signature profiles. | Redeploying the previous server build while keeping anti-downgrade policy intact. |
| **Protocol/contract rollback** | Reverting to the older version's canonicalization or signed field set. | Old profile omitted `X-Tenant-Id`, carrying different risk from merely swapping HmacSHA512 to HmacSHA256. |

Failures can happen in SDKs, proxy configs, canonicalization ordering, key lookup services, or software deployments even when the HMAC algorithm itself is fine. Always identify the **failing layer** before picking rollback: reverting code, gateway config, signing profile, or keys has different security consequences.

> Non-negotiable principle: **never roll back to an algorithm/profile marked insecure or non-compliant with system security/regulatory policy**. If the old profile was disabled due to key compromise, missing authorization-field bindings, or canonicalization flaws, fix forward on the new profile (*fix-forward*), rotate keys, or temporarily reject requests; never reopen the broken old profile just to reduce 401s.

## 3. Defining profiles so rollback never relies on guesswork

A **profile** must lock down not only the HMAC algorithm name, but the entire signing ruleset. Illustrative example for this lesson, not a default standard HMAC protocol:

| Attribute | `hmac-v1` | `hmac-v2` |
| --- | --- | --- |
| MAC primitive | `HmacSHA256` (32 bytes) | `HmacSHA512` (64 bytes) |
| Wire signature | Unpadded Base64url of MAC | Unpadded Base64url of MAC |
| Body digest | SHA-256 over raw body bytes per contract | SHA-256 over raw body bytes per contract |
| Canonical data | Profile ID, algorithm ID, method, path, query, signed headers, body digest, key ID, timestamp, nonce | Same field group, with distinct version and algorithm IDs |
| Encoding | UTF-8; LF between lines; path/query normalization per version contract | Fixed per published v2 specification |
| Key scope | Key ID bound to one principal, provisioned secret/version | Separate provisioned key ID/principal and secret/version |
| Policy | Verified only for principals permitted v1 | Verified only for principals permitted v2 |

**Important:** the table above illustrates only the structure to specify. A production profile must publish full canonical line ordering, query encoding (including duplicates and `%2F`), duplicate header rules, gateway body handling, and **golden vectors** with exact canonical bytes/MACs per version. You cannot implement from a summary table alone.

### 3.1. Binding version and algorithm into signed data

Under the illustrative profile, the client sends:

```http
POST /v1/orders?tenant=alpha HTTP/1.1
X-HMAC-Version: hmac-v2
X-HMAC-Algorithm: hmac-sha-512
X-HMAC-Key-Id: alpha-v2-01
X-HMAC-Timestamp: 1795851000
X-HMAC-Nonce: 3ce015b8b90c4be2b8df61fb3194e164
X-Content-SHA256: <64-char-lowercase-hex-body-digest>
X-HMAC-Signature: <base64url-of-64-byte-mac>
```

**Version, algorithm ID, key ID, timestamp, nonce, HTTP method, canonical URI, semantically binding headers, and body digest** must all be included in canonical bytes per the profile. `<...>` values are format placeholders, not a sendable signed request. The signature header itself is excluded from the signed data. If a signature format uses a single scheme identifier for both profile and algorithm, a separate algorithm header may be omitted as long as every choice is fixed and bound by the MAC.

Profile IDs must map **one-to-one** to an immutable spec and tested algorithm. For example, `hmac-v2` always maps to `HmacSHA512`; reject requests claiming `hmac-v2` alongside `hmac-sha-256`. Header algorithm values must **never** go directly to `Mac.getInstance()` without passing an allowlist and policy check. Reject duplicate, missing, or ambiguously encoded headers before selecting a profile.

### 3.2. Invariants preserved across every rollback

1. **Each request verifies under only one declared, policy-permitted profile**; on MAC failure, reject without trying another profile.
2. **Profile and algorithm are protected by that very MAC**, so changing version/algorithm while keeping an old signature must fail verification.
3. **Version policy binds to the real principal/key**, never solely to an unverified client ID supplied in the request.
4. **Shared secrets are never inferred from requests**. When maintaining both profiles, prefer distinct keys per profile or deliberately designed, approved context-separated key derivation; store secrets in a key store and never log them.
5. **Timestamps and nonces remain mandatory**, even during rollback. Replay state must stop the same nonce from being reused within the defined principal scope even when signed under a different profile.
6. **Authorization does not change:** a valid HMAC proves only secret possession and signed-field integrity; it never grants tenant/resource access.
7. **Canonicalization is never "loosened" to fit both profiles**. URI, query, headers, and body are processed strictly per the pinned profile.

## 4. When may you roll back, and when must you fix-forward?

### Decision table

| Observed issue | Algorithm rollback allowed? | Preferred action |
| --- | --- | --- |
| v2 SDK signs wrong query order; v1 still protects all required fields and remains approved | **Conditionally yes** | Temporarily allow v1 for affected client cohort; ship fixed v2 SDK. |
| New proxy rewrites path breaking v2 canonical request | **Conditionally yes** | Consider rolling back gateway config first; open v1 only if v1 avoids that bug. |
| Algorithm misconfiguration on one replica; v1 still safe | **Conditionally yes** | Fix deployment/roll back build; scope v1 policy per client if truly needed. |
| Client lacks v2 key due to incomplete provisioning | **Conditionally yes** | Finish key provisioning or keep v1 briefly for that client; never use stray keys or skip MAC. |
| v1 profile secret leaked or revoked | **No** | Keep v1 blocked, rotate/revoke keys, recover using a secure profile/key. |
| v1 omits `X-Tenant-Id` while routing/authorization trusts that header | **No**, if tenant/permissions can be tampered | Fix signing contract, bind tenant; never reopen an integrity-bypassing path. |
| Legacy algorithm banned by policy, fails compliance, or deemed cryptographically inadequate | **No** | Fix-forward or temporarily block; perform formal risk review before alternative designs. |
| Nonce store/Redis unavailable | **Not an algorithm bug** | Fail-closed for replay-protected requests; restore dependency. |
| Verifier rejects falsely due to timestamp drift | Usually **unnecessary** | Sync clocks and test window boundaries; never disable timestamp checks. |

The decisive factor is the **current security posture of the old profile at rollback time**, not that it "used to work fine". Both HMAC-SHA-256 and HMAC-SHA-512 are primitives usable safely when designed properly; picking one does not automatically prove the other weak. Real risks usually reside in key strength, signed field coverage, canonicalization, client policy, and replay store operations. Never judge security solely from `"v1"`/`"v2"` labels.

```mermaid
flowchart TD
    A[Failure detected after deploying new HMAC profile] --> B{Root cause in signing/verifying profile?}
    B -- No --> C[Fix faulty component or roll back deployment]
    B -- Yes --> D{Is old profile still secure and policy-approved?}
    D -- No --> E[Fix-forward, rotate keys, or fail closed safely]
    D -- Yes --> F{Can it be scoped by principal, key, and deadline?}
    F -- No --> E
    F -- Yes --> G[Apply explicit rollback policy for a short window]
    G --> H[Canary, contract/security tests, and monitoring]
    H --> I{Do SLOs and security invariants pass?}
    I -- No --> E
    I -- Yes --> J[Restore service and schedule v1 retirement]
```

## 5. Policy-driven rollback control model

### 5.1. Dual support does not mean unrestricted downgrade

During safe transitions, the server can keep verification code for both profiles while policy strictly partitions which cohort may use which version:

| Principal / key scope | Before incident | During controlled rollback | Post-remediation |
| --- | --- | --- | --- |
| Partner A, `key-a-v1` | Migrating to v2; v1 temporarily allowed | Allow **v1 only for key and principal A** until expiration | Block v1 once A migrates cleanly. |
| Partner A, `key-a-v2` | v2 only | Continue accepting v2 if working properly | v2 only. |
| Partner B, v2-only | v2 only | **Still v2 only** | v2 only. |
| New clients | v2 only | **Still v2 only** | v2 only. |

Having `HmacSHA256` code in the server never entitles arbitrary callers to use it. A `v2-only` client sending a **valid v1 MAC** must still be rejected. Even during rollback, generating v1 signed requests comes from **trusted deployed signer config** for Partner A, never an automatic reaction to `401`.

### 5.2. Illustrative rollback configuration

```yaml
hmac:
  profiles:
    hmac-v1:
      macJcaName: HmacSHA256
      tagBytes: 32
      state: verify-only
    hmac-v2:
      macJcaName: HmacSHA512
      tagBytes: 64
      state: active
  policies:
    partner-a:
      allowedKeyProfiles:
        key-a-v1: [hmac-v1]
        key-a-v2: [hmac-v2]
    partner-b:
      allowedKeyProfiles:
        key-b-v2: [hmac-v2]
  temporaryRollback:
    enabledFor: [partner-a]
    reason: "INC-EXAMPLE: canonical path mismatch in v2 SDK"
    expiresAtUtc: "2027-01-15T12:00:00Z"
```

This is purely a **configuration model**, not built-in Spring Security property names. A real system must define how key IDs bind to principals, who can edit policy, signed/audited configs, distribution to replicas, automatic expiration, and failure modes when updates fail. `verify-only` means the server verifies v1 requests for the allowed cohort; new clients must never automatically issue v1. The date above merely illustrates a timestamp field, not a general recommended window.

To avoid split-brain where one replica blocks v1 while another accepts it, version policies and distribute updates consistently. Once policy expires, the server must reject the old profile even if local config or key caches haven't refreshed; if refreshing fails, fail closed per design. Never use an uncontrolled global environment variable kill switch to reopen v1 system-wide.

### 5.3. Single-algorithm verification flow

Pseudocode illustrating **policy binding and algorithm selection** (helpers such as `canonicalize`, `checkTimestamp`, `verifyBodyDigest`, and `recordNonceAtomically` must be implemented and tested separately):

```java
VerificationResult verify(HttpRequest request) {
    // Reject duplicate required headers, bad encoding, oversized lengths.
    SignatureEnvelope e = parseStrictly(request);

    // Profile ID serves only as initial selector, untrusted so far.
    HmacProfile p = approvedProfiles.get(e.version());
    if (p == null || !p.algorithmId().equals(e.algorithmId())) {
        return reject("unsupported_profile");
    }

    // Key ID points to record binding principal, key state, and profile.
    // Lookup must enforce input length limits, timeouts, and quotas.
    KeyRecord key = keyStore.findBounded(e.keyId());
    if (key == null || !policy.allows(key.principal(), key.id(), p.id())) {
        return reject("profile_not_allowed");
    }
    if (!checkTimestamp(e.timestamp(), trustedClock)) {
        return reject("expired_or_future");
    }

    byte[] canonical = canonicalizeStrictly(request, p);
    // Canonical bytes include version, algorithm ID, key ID, timestamp,
    // nonce, method, URI, signed headers, and body digest per profile.
    if (!verifyBodyDigest(request, e.digest())) {
        return reject("body_digest_mismatch");
    }

    byte[] supplied = strictBase64urlDecode(e.signature());
    if (supplied.length != p.tagLength()) {
        return reject("invalid_tag_length");
    }
    byte[] expected = macWithFixedAlgorithm(p.jcaMacName(), key.secret(), canonical);
    if (!java.security.MessageDigest.isEqual(expected, supplied)) {
        return reject("bad_mac"); // Never try another profile.
    }

    // Use a replay namespace spanning versions per policy;
    // claim nonce atomically with TTL covering the full timestamp acceptance window.
    if (!replayStore.recordNonceAtomically(key.principal(), e.nonce(), e.timestamp())) {
        return reject("replay_or_replay_store_unavailable");
    }
    return authenticated(key.principal()); // Check authorization next.
}
```

The code illustrates **flow**, not a copy-paste-safe implementation: you must handle Servlet/WebFlux raw body extraction, size limits, revoked key checks, fail-closed store errors, exact canonical formatting, fixed-length tag validation, and bounded logging. Most importantly, **there is no `if HMAC v2 fails, try v1` branch**. The profile is picked early from public identifiers, yet becomes trusted only after the signature matches and key/principal policies pass.

## 6. Runbook for executing a controlled rollback

### Phase A — Assess the incident and contain blast radius

1. **Identify symptoms:** spike in `401`s, MAC mismatches, key-provider latency, timestamp errors, or replays; group by principal, signature version, key state, and proxy route. Never log shared secrets, sensitive raw bodies, or customer signatures.
2. **Isolate root cause:** compare canonical bytes on sanitized fixtures, body digests, and method/path/query/headers at signing vs. verification points. If a gateway rewrite caused it, consider rolling back the gateway rather than the algorithm.
3. **Verify whether the old profile is still permitted:** review key compromise history, signed field coverage, compliance rules, and prior retirement dates. If forbidden, switch to fix-forward.
4. **Freeze further new rollout:** pause onboarding additional clients onto the buggy profile; keep healthy v2 clients on v2.

### Phase B — Apply policy and verify

5. **Pick minimal scope:** exact principal + key ID + profile + region/endpoint if needed. Create an incident ID, owner, expiration time, revocation trigger, and review schedule; apply via authorized, audited configuration tooling.
6. **Roll out on server before changing clients:** confirm only allowlisted keys/profiles are accepted, replicas sync policy, and the shared replay guard remains active. When reverting a client signer, select the profile via trusted versioned config, never by retrying an older version automatically on error.
7. **Run canary with golden vectors:** send validly signed legacy-profile requests for scoped clients; send a **valid** legacy signature from a v2-only client to prove rejection; send requests altering version/algorithm while keeping the MAC to prove signature binding.
8. **Monitor at minimum:** authentication rates by version/principal, `401`/`429`/`5xx`, p95/p99 latency, replay rejection rates, cache/key lookups, off-policy requests, and policy convergence across replicas.

### Phase C — Remediate and close the rollback

9. **Fix the root cause and release repaired v2:** validate canonical requests, proxy rewrites, body handling, and signed headers using contract tests through the real gateway.
10. **Migrate clients back to the target version:** use canaries and per-client quotas; once v2 stabilizes, stop issuing v1 requests. Never reuse signed nonces when switching profiles.
11. **Expire the rollback policy:** automatically block v1 at the configured deadline; probe with a **valid v1 MAC** to confirm actual rejection. Evaluate revoking old keys and deleting legacy profile code once no clients depend on it.
12. **Record the postmortem:** document root cause, scope, duration, risk-acceptance decisions, test results, before/after metrics, and approvers. Turn the incident case into contract/security regression tests.

Recovery procedures must be rehearsed before an incident: if admin tooling fails to propagate policy promptly or caches diverge, prefer throttling rollout, reverting to a stable server build, or failing safely per plan. Never "restore service" by skipping MAC checks, turning off timestamps/nonces, or bypassing authorization.

## 7. Preserving replay protection, key rotation, and authorization during rollback

### 7.1. Replay state must not "reset" per algorithm

In HMAC request authentication, valid requests typically include signed `timestamp` and `nonce`. The replay store can key logically on **principal and nonce** within the defined scope, rather than solely `(profile, nonce)`; splitting caches by profile without linkage lets the same nonce pass once under v1 and once under v2 if the caller re-signs the same operation.

```text
Example (same principal and same nonce N):
  Request A: HMAC v2, nonce N -> ACCEPT, record (principal, N)
  Request B: HMAC v1, nonce N -> REJECT replay

Unlinked design:
  Cache key (principal, hmac-v2, N) != (principal, hmac-v1, N)
  -> Risk of the same nonce passing through two profiles.
```

Exact design must consider nonce namespace, key rotation, principal scope, and business logic. TTL must cover **up to the latest acceptable timestamp expiration**, accounting for clock skew; `SET NX` with TTL (or equivalent unique constraint) must be atomic across nodes. Record the nonce **only after MAC and body digest verify cleanly**; invalid MACs must never occupy nonces belonging to valid requests. If a required replay store fails, fail closed per policy.

### 7.2. Old keys and old algorithms are two separate decisions

- If rollback requires using `key-a-v1`, check active status, expiry, principal binding, and why it was ever revoked. Compromised or revoked keys cannot be resurrected simply by reopening an algorithm.
- When v1 and v2 coexist, prefer separate secrets or well-designed context-separated KDFs; sharing identical secret bytes across two profiles requires risk review and domain/version binding inside signed messages.
- During key rotation, signers use one provisioned key ID/profile; verifiers never loop over old and new keys until a MAC matches. Look up strictly by bounded key ID and validate bindings, with timeouts/quotas against key-ID churn.
- When ending rollback, revoke or disable only v1-dedicated keys per credential lifecycle rather than accidentally deleting keys serving other profiles.

### 7.3. Authentication is not authorization

A server can authenticate HMAC v1 cleanly and still return `403` if the principal lacks permission to invoke the API or access the tenant/resource. If profile v1 omitted an authorization-critical header like `X-Tenant-Id` or `Host`, reopening v1 can be a severe design flaw even if HMAC-SHA-256 remains cryptographically sound. In that case, fix the profile or derive the tenant strictly from authenticated identity; never treat a valid signature as proof that unsigned headers were untouched.

## 8. Contract testing and security testing for rollback

Every algorithm agility change needs **independent golden vectors** per profile, covering canonical bytes (with version/algorithm ID), body digest, and MAC. Client SDKs and servers/gateways must test against the same fixtures without sharing a single canonicalization implementation that might fail identically on both sides.

| Case | Input / condition | Expected |
| --- | --- | --- |
| R01 — v2 active | Key allowed v2, valid v2 request, valid timestamp/nonce | Authenticated; authorization handled independently. |
| R02 — v1 rollback for A | Principal A temporarily allowlisted, v1 key active, valid v1 MAC | Authenticated within rollback window. |
| R03 — valid v1 outside scope | Principal B is v2-only; sends **valid** v1 MAC with matching test key/identity | Rejected because profile is disallowed. |
| R04 — unknown profile | Unknown, missing, duplicate, or mismatched version/algorithm headers | Rejected; never calls `Mac.getInstance()` with arbitrary strings. |
| R05 — downgrade tampering | Change `hmac-v2` to `hmac-v1` in header while keeping v2 MAC | Rejected; no fallback. |
| R06 — bad MAC | Valid key ID and allowed profile, yet 1 byte altered in body, URI/query/signed header, or MAC | Rejected; never tries a second algorithm. |
| R07 — rollback expiry | Test clock advances past `expiresAtUtc` | v1 rejected even with valid v1 MAC. |
| R08 — profile removed | Old profile banned by policy or key revoked | Rejected regardless of any rollback flag. |
| R09 — key binding | Key ID of another principal, or key used with wrong profile | Rejected; never maps to request-declared principal. |
| R10 — cross-profile replay | Same principal + nonce validly signed sequentially as v2 then v1 | Second request blocked per published replay policy. |
| R11 — concurrent replay | Multiple valid requests with same nonce hit replicas simultaneously | At most one authenticated / nonce claimed. |
| R12 — timestamp skew | Old, future, and both boundary timestamps | Handled strictly per profile policy; rollback never widens window. |
| R13 — dependency outage | Key store or nonce store fails while rollback enabled | Fail-closed; never returns authenticated via bypass. |
| R14 — proxy compatibility | Same signed request through gateway rewriting path/host/query/body | Canonical bytes match contract or rejected; never loosen normalization. |
| R15 — authorization | Valid HMAC v1 yet unauthorized resource/tenant | Authentication succeeds; authorization denies with zero unauthorized side effects. |
| R16 — cross-replica policy | One replica gets new policy while another has stale cache or dropped rollout link | No node continues accepting expired versions beyond published SLA. |
| R17 — observability | Canary rollback and post-expiry rejection | Metrics/logs show version, controlled principal, outcome; zero leaks of secrets or raw MAC/nonces. |

### Illustrative Java test: policy blocking fallback

The JUnit 5 snippet below tests only the **profile selection policy function**; it is a selector unit test, **not a substitute** for HMAC signing/verifying, canonical byte, replay store, and real Spring Security filter tests.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RollbackProfilePolicyTest {
    record Profile(String id, String jcaAlgorithm) {}

    static final Map<String, Profile> PROFILES = Map.of(
        "hmac-v1", new Profile("hmac-v1", "HmacSHA256"),
        "hmac-v2", new Profile("hmac-v2", "HmacSHA512")
    );

    static Profile choose(String claimedVersion, Set<String> allowedVersions) {
        Profile requested = PROFILES.get(claimedVersion);
        if (requested == null || !allowedVersions.contains(claimedVersion)) {
            throw new SecurityException("signature profile denied");
        }
        return requested;
    }

    @Test
    void v2OnlyClientCannotUseValidV1() {
        assertThrows(SecurityException.class,
            () -> choose("hmac-v1", Set.of("hmac-v2")));
    }

    @Test
    void rollbackAllowsOnlyExplicitClientScope() {
        Set<String> partnerA = Set.of("hmac-v1", "hmac-v2");
        Set<String> partnerB = Set.of("hmac-v2");
        assertEquals("HmacSHA256", choose("hmac-v1", partnerA).jcaAlgorithm());
        assertThrows(SecurityException.class,
            () -> choose("hmac-v1", partnerB));
    }

    @Test
    void unsupportedProfileIsNeverGuessed() {
        assertThrows(SecurityException.class,
            () -> choose("HmacSHA1", Set.of("hmac-v1", "hmac-v2")));
    }
}
```

In production, `allowedVersions` must come from **policy bound to the verified key record/principal**, incorporating key state, scope, and expiration—never straight from the request. The decisive test is **a valid v1 signature** rejected for a v2-only client: testing only fake/wrong MACs cannot prove downgrade protection.

### Testing through Spring Security and gateway

For Servlet apps, use `MockMvc` or real HTTP integration tests exercising the HMAC filter followed by Spring Security authorization; for WebFlux, use `WebTestClient` through the real authentication `WebFilter`. Verify exact-byte body caching/streaming, filter ordering, and that principals are created only after valid MAC and nonce checks. Add end-to-end tests through the load balancer/reverse proxy to catch URI rewrites, percent-encoding, forwarded hosts, and content encodings breaking canonical requests. Run the compatibility matrix across v1/v2 clients and pre-/during-/post-rollback policies per contract.

## 9. Observability during rollback and incident closure criteria

A successful rollback restores interoperability while **never widening signature acceptance scope**. Dashboards should track at least:

- Request counts by `signature_profile`, `decision` (`accepted`, `bad_mac`, `profile_denied`, `replay`, `expired`, `key_revoked`), and bounded principal cohort, with controlled cardinality.
- MAC mismatch rates, 401/403/429/5xx, and p95/p99 latency for valid requests; compare the rollback canary against unaffected v2 cohorts.
- Key lookup errors, cache staleness, nonce store latency, replay rejection rates, and policy version skew across replicas.
- Share of clients still sending v1, count of off-allowlist v1 requests blocked, and time remaining until `expiresAtUtc`.
- Audit trail for every rollback enable/disable: approver, incident ID, reason, scope, and expiration time.

Avoid logging shared secrets, raw signatures, full nonces, sensitive bodies, or unvalidated key IDs. Record categorized error codes, safe request/correlation IDs, and minimal version details for troubleshooting. Once the expiration deadline hits, retest with a **valid v1 MAC** across all replicas; "seeing zero v1 traffic" does not prove the server actually rejects v1.

## 10. Practical scenario: v2 SDK canonical path bug behind proxy

**Context:** An API sits behind a gateway. Legacy `hmac-v1` uses HmacSHA256, and new `hmac-v2` uses HmacSHA512; both have shared secrets/key IDs and bind timestamps/nonces. The team rolls out the v2 SDK to 10% of partners. Requests with paths containing `%2F` are canonicalized differently by the SDK than by the post-gateway verifier, failing with `401`.

**Decision:** first confirm the defect lies in canonicalization/path rewriting rather than SHA-512 cryptography. If v1 **still covers every required signed field, remains secure, and is permitted by policy**, open a short-term rollback for the v1 keys of the affected partner cohort. Keep unaffected v2 partners on v2. If v1 previously omitted post-gateway paths or routing headers controlling tenants, do not open v1; fix the SDK/gateway and redeploy v2.

**Required evidence:** independent fixtures proving `%2F` produces expected canonical bytes; valid v1 requests from allowlisted partners authenticate; valid v1 requests from v2-only partners are rejected; mutating version headers while keeping MACs fails; concurrent nonces across replicas are blocked; authenticated requests still pass normal authorization. Once the patched SDK deploys, observe 401 rates returning to baseline, expire the rollback, and confirm no replica still accepts v1 outside policy.

**Check questions:**

1. Why does dropping from HmacSHA512 to HmacSHA256 **not automatically** weaken security, whereas reverting to a profile omitting the tenant header is dangerous?
2. Why is a verifier trying HmacSHA256 after HmacSHA512 fails a downgrade path, while an operator-configured allowlist rollback can be acceptable?
3. If the Redis nonce store disconnects while rollback is enabled, can you "temporarily skip replay checks" to restore success rates? What is the security impact?
4. What outcome must a client sending a valid v1 MAC receive after rollback expires? Which test layer proves this cluster-wide?
5. During rollback, which signed fields, key ID/principal, timestamp/nonce, gateway paths, and permissions must be checked together to confirm zero bypasses?

## 11. Checklist before declaring rollback safe

- [ ] Incident root cause isolated and confirmed that rolling back the **profile** fixes the right layer.
- [ ] Old profile remains approved for algorithm, canonicalization, signed fields, key state, and compliance.
- [ ] Only designated principals/keys may use the old version, with deadline, owner, incident ID, and audit log.
- [ ] Version/algorithm/key ID are MAC-bound; verifier picks exactly **one** profile and never falls back on bad MAC.
- [ ] v2-only clients are rejected even when sending valid v1 MACs; zero automatic downgrade branches exist.
- [ ] Body digest, timestamp, nonce, and distributed replay guard remain active; dependency outages fail closed.
- [ ] Revoked/compromised keys remain blocked; key rotation and algorithm rollback are managed separately.
- [ ] HTTP method, URI/query/headers/body across the gateway verify strictly per canonical contract without normalizing away ambiguity.
- [ ] Authentication and authorization are tested independently; tenant/resource cannot be altered via unsigned fields.
- [ ] Golden vectors, contract tests, replay/concurrency tests, policy expiration tests, and cross-replica monitoring are in place.
- [ ] A plan exists to fix the root cause, close the rollback, and verify the system rejects valid v1 signatures afterward.

**Conclusion:** Algorithm agility delivers value only when a system can switch HMAC profiles under an explicit contract and controlled policy. Safe rollback is a temporary, scoped, verifiable change; regardless of which profile is active, the server must still accurately verify canonical requests, signatures, timestamps/nonces, keys/principals, and authorization.
