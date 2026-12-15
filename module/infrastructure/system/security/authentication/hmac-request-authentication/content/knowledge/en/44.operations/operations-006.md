# Handling Key Lookup Failures in HMAC Request Authentication Operations

## 1. What Is a Key Lookup Failure and Why Is It Dangerous?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs HTTP requests using HMAC with a **shared secret** over a **canonical request** that may include method, URI, headers, and body per the signing contract. To verify the signature, the server must select the right credential/secret for the client and key version. That retrieval step is called **key lookup**; it depends on the credential registry, secrets manager/KMS, caches, or identity services.

A **key lookup failure** is not limited to "key not found." It can also occur when:

- `X-Client-Id` or `X-Key-Id` does not exist, falls outside the tenant scope, has invalid format, or was altered;
- the key exists but is `REVOKED`, `SUSPENDED`, `EXPIRED`, or not yet valid;
- the credential registry times out, returns `5xx`, exhibits read-replica lag, cache fails, or a circuit breaker is open;
- the secrets manager returns metadata but cannot retrieve key material, or the key entry is missing or version-mismatched;
- the verifier service lacks permissions calling the secrets manager, encounters decryption errors, or has configuration drift across nodes/regions;
- key rotation recently cut over from key A to key B, yet the update has not propagated consistently.

When the permitted credential and exact secret cannot be determined with certainty, the verifier **has no basis to authenticate the HMAC**. The invariant is **never turning a lookup failure into an authentication bypass**. However, lumping every failure into a single generic cause makes it difficult for operations to distinguish a client sending an invalid key from an infrastructure outage causing widespread rejections.

Within the **Operations** chapter, this lesson focuses on designing **fail-closed** behavior, classifying errors, choosing safe caching/fallback strategies, observing incidents, and testing key-lookup disruptions. Related concerns—replay protection via timestamps/nonces, key rotation, proxies/gateways, and separating authentication from authorization—are positioned at their proper places in the pipeline.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish "credential does not exist" from "the system cannot determine whether the credential exists."
2. Design strongly typed lookup outcomes rather than returning `null` or treating every exception as `NOT_FOUND`.
3. Build fail-closed policies that balance availability with key revocation guarantees, especially when caches hold stale data.
4. Integrate into Java/Spring Security pipelines without bypassing HMAC, replay prevention, or authorization.
5. Author runbooks, dashboards, and fault-injection tests to verify behavior during lookup failures.

## 2. Dependency Map: What Does the Verifier Need to Accept a Request?

An illustrative HMAC design uses:

- `X-Client-Id`: registered client identifier;
- `X-Key-Id`: credential version belonging to the client;
- `X-Timestamp`, `X-Nonce`: replay-prevention fields;
- `X-Signature`: signature algorithm/version and MAC received from the client.

The header names and syntax above are examples only. Real contracts may use `Authorization` or other fields. Any field influencing identity, key selection, or target resource must be **consistently bound** to the canonical request; if `keyId` is merely used to look up the secret prior to verification, it must never be treated as proof that the client is authenticated.

```mermaid
flowchart TD
    A[HTTP request] --> B[Parse headers / validate limits]
    B --> C[Resolve clientId + keyId]
    C --> D{Lookup result}
    D -->|FOUND and usable| E[Build canonical request]
    D -->|ABSENT or DISABLED| R[Reject authentication]
    D -->|UNAVAILABLE| U[Fail closed / bounded recovery]
    E --> F[Verify HMAC]
    F -->|Mismatch| R
    F -->|Match| G[Timestamp + atomic nonce check]
    G -->|Pass| H[Recheck revocation / consistency gate]
    G -->|Fail| R
    H -->|Pass| I[Authenticated principal]
    H -->|Fail| R
    I --> J[Authorization policy]
    U --> K[Operational alert and retry guidance]
```

**Critical constraint:** when key lookup fails, there is no "default principal," "anonymous access allowed on sensitive routes," or "provisionally valid signature." A request reaches authorization only after HMAC is verified with a valid credential, timestamp/nonce satisfy requirements, and key status remains trusted at acceptance time.

Having public endpoints on an API that do not require HMAC is a **pre-declared route policy**, never an exception triggered when the registry fails. Classify public vs private paths upfront under controlled configuration—never alter policies to work around lookup outages.

## 3. Classifying Lookup Results Into Explicit States

Returning `null` from `findSecret()` for all failures easily conflates three vastly different situations: missing credentials, revoked credentials, and failing backends. An internal contract should expose at least:

| Internal Outcome | Interpretation | Security Decision | Typical External Response* |
|---|---|---|---|
| `FOUND_USABLE` | Exact key found for client; status and time window permit usage. | Proceed to compute/compare HMAC, then check replay. | Undecided; depends on subsequent checks. |
| `NOT_FOUND` | Authoritative registry confirms `(clientId, keyId)` does not exist. | Reject authentication. | `401` or generic authentication error per contract. |
| `DISABLED/REVOKED` | Credential exists but is no longer trusted. | Reject immediately; no emergency grace period. | Generic authentication error; do not leak state details. |
| `EXPIRED/NOT_YET_VALID` | Invalid at request evaluation time. | Reject; never auto-select another key version. | Generic authentication error. |
| `LOOKUP_UNAVAILABLE` | Timeout, disconnect, `5xx`, open circuit, lost quorum. | **Fail closed**; apply bounded recovery only if policy permits. | Potentially `503` with `Retry-After`, per API and anti-leak rules. |
| `LOOKUP_FORBIDDEN` | Verifier lacks vault/KMS access or is denied by policy. | Fail closed; config/infra bug, not bad client secret. | Typically service-unavailable response once verified as backend fault. |
| `LOOKUP_INCONSISTENT` | Conflicting revision, missing key material, algorithm mismatch, corrupted record. | Fail closed, high-priority alert; never guess secrets. | Per standardized system error policy. |

*HTTP status codes are policy examples, not fixed rules of HMAC.* Specifically, public responses should not reveal the difference between a non-existent client and a revoked key. Internal telemetry can be finer-grained while still avoiding logging secrets, raw signatures, or sensitive data.

**`NOT_FOUND` is trustworthy only on a successful response from an authoritative lookup source.** A timeout must never be turned into `NOT_FOUND` and written into a negative cache. Likewise, a `401` from the secrets manager when the **service account** loses permissions does not mean the HTTP client's credential is missing; keep dependency status codes separate from request status codes.

### 3.1. Separating Client Errors, Credential Errors, and Backend Errors

Consider three requests:

1. Client sends non-existent `keyId=old-key`; registry responds `NOT_FOUND` in 8 ms. Verifier rejects authentication; dashboard increments `key_not_found`.
2. Client sends `keyId=key-a` which is `REVOKED`; registry returns revoked status. Verifier rejects **even if the HMAC is mathematically valid** under the historical secret; dashboard increments `key_revoked`.
3. Client sends valid `keyId=key-b`; registry disconnects and fails to respond. The system **cannot know** whether `key-b` is valid or revoked during the disconnect; dashboard increments `key_lookup_unavailable` and handles it per fail-closed policy.

Do not conclude a key was compromised merely because `NOT_FOUND` spikes. An SDK deploying the wrong `keyId`, case/Unicode identifier bugs, or replication lag during rotation can produce the exact same symptom. Correlate deployments, regions, dependencies, and error classes when investigating.

## 4. Security Invariants When Lookup Fails

**Invariant 1 — No silent substitute secrets.** Never use empty, zero-filled, hardcoded, "default tenant key," another client's secret, or an old revoked secret to force a match. Fallbacks like "try every key in cache" create cross-tenant vulnerabilities and undermine revocation.

**Invariant 2 — Exact lookup scope.** Fetch by `(tenant/clientId, keyId)` and registered algorithm type/version. Never retrieve keys by `keyId` alone unless globally unique, and never let unauthenticated client details access another tenant's data.

**Invariant 3 — Revocation takes highest priority.** A `REVOKED` record or revocation tombstone with a newer revision must override a stale cached `ACTIVE` entry. Invalidation delivery failures must never let a revoked key remain usable indefinitely.

**Invariant 4 — Replay and authorization stay independent.** After successful lookup/HMAC, timestamp and nonce must be validated per contract; when the nonce store is unavailable for endpoints requiring anti-replay, never skip that check. Authentication success likewise does not grant resource authorization.

**Invariant 5 — No gateway/proxy bypasses.** If a gateway authenticates on behalf of the app or re-signs requests downstream, define trust boundaries and identity bindings strictly. A gateway experiencing a lookup error must never attach a forged "authenticated" header or route traffic straight to controllers.

**Invariant 6 — Observability values must not leak keys.** Metrics/logs record only error codes, request/correlation IDs, permitted key identifiers, durations, and dependency/region. Never log shared secrets, full HMACs, canonical requests with PII, or raw payloads.

## 5. Caching Policies When the Credential Registry Is Unavailable

Caching lowers latency and backend load, yet introduces a distinct HMAC hazard: a cached key may have been **revoked at the source** while invalidation is still in flight. Operations must explicitly select one of these models:

| Model | On Registry Failure | Risks / Conditions |
|---|---|---|
| **Strong revocation gate** | Every authentication verifies status/revision via a strongly consistent component. Gate fails → fail closed. | Stronger revocation safety at the cost of availability when the gate fails; demands HA and strict latency budgets. |
| **Positive cache + trusted revocation stream** | Use cached key only if revocation proof is fresh enough and within age limit; otherwise → fail closed. | Needs bounded staleness, monotonic revisions, handling for late/reordered events and restarts. Not instant without barriers. |
| **Conditional stale-while-error** | May serve last-known valid key within a **risk-approved** window alongside a reliable independent revocation gate. | Unsuitable if stale cache loses visibility into key revocations. Never enable ad-hoc during an incident. |
| **No caching** | No backend → reject all HMAC-protected requests. | Simpler, zero stale-credential fallback, though dependency availability requires strong HA design. |

No "always serve from cache on backend timeout" policy is inherently safe. Organizations must define **maximum revocation propagation lag**, **maximum positive cache age**, authoritative sources, and behavior when revocation streams drop—especially for financial/write APIs.

### 5.1. Cache Keys, Revisions, and Negative Caches

A positive cache entry may hold:

```text
scope:           clientId=partner-a, keyId=k-2026-11
state:           ACTIVE
stateRevision:   42
algorithm:       HmacSHA256
secretRef:       vault://.../version-7   (illustrative, not the secret)
loadedAt:        monotonic timestamp
expiresAt:       configured expiry
```

A cache must **never** revert from `REVOKED revision=43` back to `ACTIVE revision=42` when messages arrive out of order. Validate `keyId`, client/tenant, and revision on merge; revocation events must propagate across every gateway, pod, and region. If secrets are kept in memory caches, constrain lifetimes, access controls, and dump/log exposure.

**Negative caches** should record only `NOT_FOUND` confirmed by an authoritative source, with a short/bounded TTL, since newly provisioned keys might lag on replicas. Never cache timeouts or permission errors as `NOT_FOUND`. When provisioning or revoking credentials, evict or version-bump both negative and positive cache entries.

### 5.2. Key Rotation Pitfalls

Suppose a client cuts over from A to B. If one gateway has not yet seen B, it may return `NOT_FOUND` even though B exists; investigate replication/rollout and pause cutover if needed—**never try key A in place of B**. If A was emergency-revoked, never use routine grace periods to reopen A. Requests must be verified with the **exact key version specified in the contract**, not whichever secret produces a matching signature.

If `X-Key-Id` or `X-Client-Id` drives identity decisions, the canonicalization contract must bind them—for instance, in signed headers. Even if used only for pre-verification lookup, the verifier must still validate identity and mapping rules after signature verification; never allow swapping `keyId` to change tenant/role uncontrollably.

## 6. Timeouts, Retries, Circuit Breakers, and Bulkheads

A slow key lookup ties up threads/connections, stalls the entire API, and triggers a "retry storm" if clients, gateways, and apps retry unboundedly. Operational rules:

1. **Timeouts within request budgets.** Set registry/vault timeouts to match endpoint latency SLOs; enforce an overall deadline rather than giving every retry the full timeout budget.
2. **Bounded retries with jitter.** Retry only **transient** recoverable errors (e.g., connection reset, backend `503`), very few times within the deadline. Never retry `NOT_FOUND`, `REVOKED`, or service-account auth failures.
3. **Properly scoped circuit breakers.** When a dependency fails repeatedly, open the circuit to shed load; an open circuit yields `LOOKUP_UNAVAILABLE`, **never `FOUND`**. Half-open probes recover in a controlled manner.
4. **Bulkheads and concurrency limits.** Cap in-flight lookups per dependency; prevent one high-volume tenant/client from exhausting verifier resources for all other tenants.
5. **Rate limiting / abuse controls.** Block mass `keyId` enumeration; bound identifier length, syntax, and header sizes before lookup. Apply limits so the key store does not become an enumeration oracle.
6. **Single-flight / coalescing.** Concurrent lookups for the same key can share one backend fetch with proper cache design, ensuring `REVOKED` status is still enforced before accepting requests.

Budget calculation example (**illustrative** figures, not default SLOs): if total request budget is 200 ms, parser/canonical/HMAC/replay take up to 80 ms, and network overhead is 40 ms, lookup gets roughly 80 ms. Do not configure 3 retries of 150 ms each: that exceeds the budget and causes cascading failures. Use a total deadline and fail fast when the backend is unhealthy.

When the backend is genuinely down, return `503` with `Retry-After` (if permitted by contract and guaranteed not to leak per-credential status), paired with client backoff/jitter. Discourage clients from retrying non-idempotent business writes lacking an idempotency key or duplicate protection; timestamps/nonces can also cause old signatures to expire across retries.

## 7. Java/Spring Security Implementation Sketch

### 7.1. Separating the Resolver From the HMAC Verifier

The types below are **Java 17-like pseudocode** illustrating the contract, not built-in Spring Security classes. The goal is avoiding a `findKey()` method whose exceptions get caught and treated as anonymous access.

```java
// Application types: HmacCredential, LookupFailure, RequestData...
sealed interface KeyLookupResult
        permits KeyFound, KeyAbsent, KeyDenied,
                KeyUnavailable, KeyInconsistent { }

record KeyFound(HmacCredential key) implements KeyLookupResult { }
record KeyAbsent() implements KeyLookupResult { }
record KeyDenied(KeyState state) implements KeyLookupResult { }
record KeyUnavailable(String dependency, String reason)
        implements KeyLookupResult { }
record KeyInconsistent(String reason) implements KeyLookupResult { }

interface HmacKeyResolver {
    KeyLookupResult lookup(String clientId, String keyId, Instant now);
}

AuthenticationResult authenticate(RequestData request) {
    ParsedHeaders h = parseStrictly(request); // missing/duplicate -> reject
    KeyLookupResult lookup = resolver.lookup(
        h.clientId(), h.keyId(), clock.instant());

    if (lookup instanceof KeyAbsent) {
        metrics.increment("hmac_key_not_found");
        throw genericInvalidCredential();
    }
    if (lookup instanceof KeyDenied denied) {
        metrics.increment("hmac_key_denied", denied.state().name());
        throw genericInvalidCredential();
    }
    if (lookup instanceof KeyUnavailable unavailable) {
        metrics.increment("hmac_key_lookup_unavailable",
                          unavailable.dependency());
        throw hmacServiceUnavailable(); // Do not invoke controller.
    }
    if (lookup instanceof KeyInconsistent) {
        metrics.increment("hmac_key_lookup_inconsistent");
        throw hmacServiceUnavailable(); // Fail closed, alert required.
    }

    HmacCredential key = ((KeyFound) lookup).key();
    // Validate again: active/grace policy, tenant, version, expiry.
    if (!key.isUsableFor(h.clientId(), h.keyId(), clock.instant())) {
        throw genericInvalidCredential();
    }

    byte[] canonical = canonicalizer.buildFromRawRequest(request, h);
    byte[] supplied = signatureCodec.decodeAndCheckLength(h.signature());
    byte[] expected = hmacSha256(key.secretBytes(), canonical);
    if (!MessageDigest.isEqual(expected, supplied)) {
        throw genericInvalidCredential();
    }

    freshnessPolicy.requireValid(h.timestamp(), clock.instant());
    nonceStore.markOnceOrReject(h.clientId(), h.keyId(), h.nonce());

    // If caching is used, this gate must enforce revocation semantics
    // consistent with guarantees on key validity and revocation timing.
    if (!revocationGate.allows(
            h.clientId(), h.keyId(), key.stateRevision())) {
        throw genericInvalidCredential();
    }
    return AuthenticationResult.authenticated(key.clientId());
}
```

Note that this code **only illustrates sequencing and error classification**: interfaces, parsing, secret management, error handling, signature versions, and anti-replay transactions must all be implemented per contract. Under strict concurrency for anti-replay and revocation, the order of `markOnceOrReject` and the revocation gate requires explicit atomicity/rollback policies; do not assume a trailing revocation check eliminates every race with an in-progress revocation commit.

In **Spring Security Servlet**, place authentication in a `OncePerRequestFilter` or an `AuthenticationProvider` wired to an appropriate filter. In **Spring WebFlux**, use `WebFilter`/`ReactiveAuthenticationManager` with async/non-blocking APIs—never make blocking backend calls on the event loop. Both stacks require identical policies:

- Absent/revoked credential → authentication fails; no authenticated `SecurityContext` created.
- Backend lookup unavailable → operational error response per contract; never fall back to success/permit-all.
- HMAC mismatch → reject authentication; timestamp/nonce processed strictly per anti-replay contract.
- Authentication succeeds → hand off to `AuthorizationManager` or equivalent policy for role/scope/tenant/resource checks.
- Requests not requiring HMAC → bypassed only if the route was **pre-configured** via explicit security configuration.

Use a dedicated handler mapping infrastructure key-lookup failures to `503` appropriately while ensuring proxies/caches do not cache error responses or expose `keyId` existence. For `401`, set headers matching the API's authentication scheme rather than copying internal `key not found`/`key revoked` details to the client.

### 7.2. Avoiding Two Common Implementation Mistakes

**Anti-pattern A — Catch and continue:**

```java
// WRONG: backend failure gets converted into skipping authentication.
try {
    key = resolver.find(clientId, keyId);
} catch (Exception ex) {
    filterChain.doFilter(request, response); // dangerous bypass
    return;
}
```

**Anti-pattern B — Default secret:**

```java
// WRONG: missing key -> falls back to a default shared secret.
byte[] key = resolver.find(clientId, keyId)
        .orElse(DEFAULT_SHARED_SECRET);
```

Instead, the handler must **terminate the authentication branch unsuccessfully** or throw a typed exception so the framework returns an error, emit minimal telemetry, and never call downstream business handlers. For backend errors, operations must see *which dependency failed* rather than just a rising `401` graph.

## 8. Observability, SLOs, and Production Alerting

Useful metrics (example names; adjust to your telemetry stack):

| Metric / Signal | Meaning and Notes |
|---|---|
| `hmac_key_lookup_total{outcome}` | Breakdown of `FOUND`/`NOT_FOUND`/`DENIED`/`UNAVAILABLE`/`INCONSISTENT`. |
| `hmac_key_lookup_duration_seconds{dependency,region}` | p50/p95/p99, timeouts, and dependency queue time. |
| `hmac_key_cache_hit_total{type}` | Cache hits/misses, negative hits, stale attempts/blocks; separate allowed vs blocked fallbacks. |
| `hmac_key_revocation_lag_seconds` | Lag from revocation commit until the last verifier applies the revision. |
| `hmac_auth_rejection_total{reason_class}` | Separates credential, signature, freshness, nonce, and authorization errors. |
| `hmac_key_lookup_dependency_health` | Circuit breaker state, connection saturation, permission errors, error budget. |
| `hmac_key_rotation_propagation_lag` | Time until a new key version becomes usable across all regions/verifiers. |

Avoid putting arbitrary `clientId`/`keyId` values into **high-cardinality metric labels**. For per-client analysis, use access-controlled logs or appropriately hashed/anonymized aggregations. Request logs need only request ID, environment, region, outcome, dependency, elapsed time, policy/canonical version, and bounded key identifiers. Never log raw secrets, full signatures, or payloads/canonical requests containing sensitive data.

Define explicit operational targets:

- **Lookup availability:** what percentage of valid key lookups return an authoritative result within deadline?
- **Lookup latency:** does p95/p99 lookup fit within the overall request budget?
- **Revocation freshness:** how long from source revocation taking effect until every verifier rejects the old key?
- **Rotation readiness:** how long from issuing key B until all nodes accept B?
- **Authentication correctness:** under fault injection, does any path skip HMAC or accept revoked keys?

Real SLOs are system-specific decisions—do not apply one uniform threshold across all APIs. Base alerts on spikes in `UNAVAILABLE`, latency, open circuits, stale positive caches, and revocation lag; correlate with recent deploys/rotations to minimize false alarms.

## 9. Key Lookup Incident Response Runbook

### Step 1 — Confirm Symptoms and Impact Scope

Determine whether affected requests concentrate on one client, one region, one node, or globally. Break down by `NOT_FOUND`, `REVOKED`, `UNAVAILABLE`, and `INCONSISTENT`. Estimate error rate, endpoint types, start time, and correlation with deploys/certs/credential rotations.

**Do not** diagnose `NOT_FOUND` as a backend outage if the registry is answering authoritatively; likewise **do not** blame client key errors when every node times out simultaneously. Check health of secrets manager, credential registry, DNS/TLS, service-account permissions, quotas/throttles, connection pools, and clock skew.

### Step 2 — Maintain Fail Closed and Isolate the Fault

Confirm security filters/chains continue blocking unverified requests. If a gateway/proxy or service contains a bypass branch on backend failure, immediately disable that branch and block sensitive ingress per incident playbook. Never "lower security" by skipping signatures or revocation checks.

Cap retries/concurrency, trip circuit breakers if designed, scale dependency capacity, or fail over to a replica/region **with authoritative key state and up-to-date revocations**. Never switch to an old backup holding `ACTIVE` keys that may have been `REVOKED`.

### Step 3 — Inspect Propagation and Rotation

Compare `(clientId, keyId)` revision/status between the authoritative source and each gateway/node without querying or printing raw secrets. If new key B returns `NOT_FOUND` after cutover, inspect invalidation, negative caches, replication, ID configs, and activation timestamps. If old key A is revoked, **never re-enable A** just to restore success rates.

Check the actual `X-Key-Id`, `X-Client-Id`, and signed headers the verifier sees behind the proxy. Gateway URI/header rewrites can trigger HMAC mismatches **after a successful lookup**; do not misdiagnose those as lookup failures. Both error classes can occur concurrently, so diagnose stage by stage.

### Step 4 — Phased Recovery and Verification

Once the dependency stabilizes, let circuit breakers half-open under controlled probing; monitor latency, `FOUND` rate, rejection reasons, and cache age. Run signed test requests with valid HMAC for an `ACTIVE` key and fresh nonce/timestamp, test a `REVOKED` key with a **valid signature to ensure rejection**, test a non-existent key, and test insufficient resource permissions.

During an outage, failed requests may be retried by clients. For write operations, evaluate idempotency, nonce state, and transactions before replaying business requests; never blindly re-accept requests just because the backend recovered.

### Step 5 — Postmortem and Prevention

Record the incident timeline, impacted verifiers, dependency errors, root cause, cache policies applied, revocation/rotation lag, and fail-closed evidence. Assign owners to follow-up actions: secret store HA/permission monitoring, TTL/negative-cache policies, deadlines, canaries, chaos tests, and rollback runbooks that **never resurrect compromised secrets**.

## 10. Failure Testing Matrix and Completion Criteria

Testing only a missing `keyId` is insufficient. Actively inject failures at every layer while using **valid signatures** whenever proving a block comes from lookup/credential state rather than an invalid HMAC masking other bugs.

| Test Case | Setup and Fault Injection | Expected Result |
|---|---|---|
| Valid key | Registry returns `ACTIVE`, matching client/version/secret, fresh timestamp/nonce. | HMAC passes, then proceeds to authorization per policy. |
| Unknown key | Registry returns authoritative `NOT_FOUND`. | Reject authentication; no default secret and no business execution. |
| Revoked key | Key exists, `REVOKED`; request signed **validly with old secret**. | Still rejected; no grace/fallback transition. |
| Wrong client key | Same `keyId` in another tenant or attempting to use client A's secret as client B. | No cross-tenant key usage; authentication fails. |
| Lookup timeout | Delay exceeds deadline; circuit still closed. | Outcome `UNAVAILABLE`; fail closed and accurate telemetry. |
| Backend 5xx | Registry returns `503` or resets connection. | Bounded retries within deadline, then fail closed; never mapped to `NOT_FOUND`. |
| Backend 401/403 | Verifier service account lacks secret access. | Report infrastructure/permission error; do not treat client key as missing. |
| Circuit open | Lookup short-circuited by breaker. | Fail closed without flooding backend; controlled half-open recovery later. |
| Stale cache | Cache holds A `ACTIVE rev10`, source has A `REVOKED rev11`. | Revision/gate prevents A from being accepted. |
| Out-of-order event | Rev11 arrives before rev10. | Cache does not overwrite revoked state with older active state. |
| Negative cache post-issuance | B newly created; prior `NOT_FOUND` cached. | Invalidation/TTL lets B become usable within rollout SLO. |
| New key rotation | Client switches to B; stale replica unaware of B. | Reject safely and alert propagation lag; never try key A instead. |
| Nonce store outage | Lookup + HMAC succeed, but nonce persistence fails. | Do not skip anti-replay on mandatory routes. |
| Invalid signature | `ACTIVE` key resolved successfully, bad signature. | Authentication fails; do not blame lookup. |
| Authorization failure | Lookup/HMAC succeed, but principal lacks permissions. | Deny via authorization; do not report key lookup failure. |
| Gateway rewrite | URI/headers altered at ingress. | Distinguish HMAC/canonical mismatch from lookup error. |
| Concurrent load | Many key misses and slow lookups simultaneously. | Thread pools stay healthy; bulkheads, rate limits, circuits hold. |
| Multi-region outage | One region loses registry while another stays healthy. | Failing region fails closed; failover targets only trusted revocation sources. |

**Acceptance criteria** for the practical exercise:

1. Typed lookup results distinguish `FOUND`, `NOT_FOUND`, `DENIED`, `UNAVAILABLE`, and `INCONSISTENT`; these states are never swallowed by a generic catch-and-proceed block.
2. No request lacking a trustworthy credential is **ever authenticated**, calls sensitive controllers, or receives an authorized principal.
3. `REVOKED` keys are never accepted from stale positive caches; timeouts never enter negative caches; rotation never reactivates old keys.
4. Fault injection proves timeouts/retries/circuit breakers honor deadlines without triggering retry storms.
5. Dashboards separate lookup, signature, freshness, replay, and authorization failures; on-call operators have recovery runbooks that never weaken security.

### Practical Exercise

Simulate a Spring Security service verifying HMAC requests from two clients `merchant-a` and `merchant-b`. The resolver queries a credential registry backed by a local cache. Build a test suite with a fake clock, fake nonce store, and fake registry:

- Send a valid request from `merchant-a`, then make the registry time out while the cache still holds the old key: describe the system's chosen policy (fail closed vs cached usage **paired with a trusted revocation gate**), specifying the stale-window bound.
- Emergency-revoke `merchant-a`'s key at revision 12, then inject an `ACTIVE rev11` event into the cache after `REVOKED rev12`; prove a request validly signed with the old secret is still rejected.
- Provision a new key version for `merchant-b` with a pre-existing negative cache entry; test invalidation, rollout latency, and distinguishing `NOT_FOUND` from backend `UNAVAILABLE`.
- Send a valid HMAC request lacking required scope; demonstrate this is an **authorization failure**, not a key lookup failure.

A successful implementation **never bypasses authentication when lookup is untrustworthy**, rapidly diagnoses infrastructure faults, handles key rotation/revocation cleanly, and avoids confusing lookup issues with canonical request, nonce, or authorization errors.
