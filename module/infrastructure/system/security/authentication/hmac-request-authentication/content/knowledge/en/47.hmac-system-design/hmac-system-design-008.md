# Choosing Key Lifecycle for an HMAC HTTP Request Authentication System

## 1. The Design Problem: A Key Is Not Just a Secret String

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server share a **secret** to compute and verify HMACs over a **canonical HTTP request** comprising method, URI, headers, or body per the signing contract. HMAC verification proves only that the sender can use the corresponding secret; the system still requires timestamp/nonce replay protection, principal/scope-based authorization, and handling of proxy/gateway transformations.

**Key lifecycle** is the set of policies and operations governing a credential from provisioning request, key generation, distribution, activation, usage, rotation, suspension, revocation, and expiration through destruction of the secret material. **Choosing a key lifecycle** is an architectural decision: how many concurrent key versions are allowed, how they are generated and distributed, who controls state transitions, how long old keys stay accepted, and what consistency guarantees revocation requires.

For instance, if a payment partner's secret leaks, updating a config string on one pod is **insufficient**. An API gateway or service in another region might still verify against cached keys; the legacy key might remain `ACTIVE` in the credential registry; client devices might not yet hold the new key. An unconstrained lifecycle turns "rotation" into an extended window where forged requests remain accepted.

**Learning objectives**

1. Select a key lifecycle model based on blast radius, client update agility, API sensitivity, and availability requirements.
2. Design key versions, states, and consistent, audited transitions.
3. Distinguish routine rotation, suspension, emergency revocation, expiry, and destruction.
4. Structure key distribution, overlap, cache invalidation, and checks from the gateway to Java/Spring verifiers.
5. Validate the design with tests for cutover, replay, stale caches, multi-region behavior, lookup failures, and authorization.

## 2. Questions to Ask Before Picking a Policy

No single rotation cadence or grace window fits all systems. Architects must state assumptions and risk levels explicitly:

| Question | Impact on Key Lifecycle |
|---|---|
| Is a key scoped to **one client**, one device, one integration, one tenant, or system-wide? | The more parties sharing a secret, the larger the **blast radius** on leak and the harder isolated revocation becomes. |
| Who holds the secret: server-to-server app, gateway, IoT device, or external partner? | Dictates secure storage capability, key delivery, and automated cutover feasibility. |
| Can clients update synchronously, or do versions roll out slowly? | Determines whether multi-version overlap and maximum transition windows are needed. |
| Does the key sign read APIs or high-value money/write APIs? | Sensitive endpoints demand tighter auth limits and stricter revocation enforcement. |
| Does the server verify at the gateway, application, multiple regions, or multiple layers? | Shapes control plane, revisions, invalidations, and revocation gates. |
| When the credential registry/KMS fails, how much availability must remain? | Must balance **fail closed** against availability; stale caches create exposure windows. |
| Once a leak is detected, how fast must every verifier stop accepting the key? | Sets revocation SLOs and whether strongly consistent state reads are needed. |
| What audit, metadata, or secret retention rules apply for forensics? | Determines retention and destruction schedules; does not mean leaving authentication enabled. |

The parameters below are an **illustrative design**, not mandatory standard thresholds:

```text
Use case:             Server-to-server Merchant API
Credential scope:     1 credential family / merchant / environment
Key versions:         1 ACTIVE + at most 1 GRACE during normal rotation
HMAC algorithm:       HMAC-SHA-256, registered contract version
Secret generation:    32 random bytes from CSPRNG per key version
Rotation cadence:     per approved risk policy and operational schedule
Grace during rotation: short, bounded, and monitored
Emergency revocation: blocks old key immediately regardless of remaining grace
Replay control:       timestamp + shared atomic nonce store
Authorization:        tenant/scope/resource checked post-authentication
```

32 independent random bytes is a strong practical choice for HMAC-SHA-256; real security also depends on generation, protection, and usage. HMAC-SHA-512 or special requirements must follow algorithm-specific policies. Never treat the name `HmacSHA256` as an excuse to use short or human-guessable passwords as secrets.

## 3. Comparing Lifecycle Models

### 3.1. Static Keys, Manual Rotation, and Versioned Rotation

| Option | How It Works | Advantages | Drawbacks / Selection Criteria |
|---|---|---|---|
| **Static shared key** | Single long-lived secret rotated manually when necessary. | Simple for PoCs/sandboxes. | Accumulates risk, hard to revoke cleanly without downtime, unsuitable for sensitive production systems. |
| **Manual scheduled rotation** | Operators issue new secrets periodically, coordinate with clients, then cut over. | Controlled workflow, fits very small client counts. | Error-prone, time-consuming, old secrets linger too long; requires audits and hard expiry. |
| **Versioned key lifecycle** | Each client has distinct key versions, explicit states/validity, bounded overlap. | Fits server-to-server integrations; supports canary/cutover/per-version revocation. | Requires credential registry, policy control plane, key distribution, and consistent caching. |
| **Short-lived credentials** | Keys issued with short lifetimes; clients refresh automatically. | Caps key lifetime if immediate revocation is impractical. | Needs reliable issuance, steady client connectivity, clock/skew policies; leaked keys still work until expiry. |
| **Derived per-purpose keys** | Keys derived from a root/master secret by tenant/purpose/version via a domain-separated KDF. | Reduces internal secret distribution in certain architectures. | Master compromise impacts many derived keys; adds domain/KDF/rotation complexity. Does not automatically replace independent per-client secrets. |

**Recommendation for multi-partner server-to-server APIs:** prefer a **versioned key lifecycle with dedicated secrets per client/environment**, automated rotation, and emergency revocation workflows. This serves as the reference model below without ruling out specialized designs needing short-lived or KDF-derived keys.

### 3.2. Key Identification and Scope Isolation

Never rely on `keyId` alone as identity or permission. Look up keys by **registered scope**:

```text
(environment, tenantId, clientId, keyId, algorithm/contractVersion)
    -> key metadata + protected secret reference
```

Rules:

- Isolate secrets across **production/staging/development**, clients, and trust domains. Staging keys must never authenticate production requests.
- `keyId` is a lookup identifier, **not a secret**; still bound its character set, length, and enumeration exposure.
- Bind `clientId`, `keyId`, and version inside the signed message per contract—e.g., in canonical headers—or enforce an equivalent tight key-selection binding. Prevent attackers from swapping key identifiers to switch principals/tenants.
- Principal attributes and roles/scopes must come from the trusted registry **after valid HMAC**, never straight from unauthenticated request headers.
- Every key version has a **fresh, independent secret**. Never alias one physical secret across multiple `keyId`s thinking they can be revoked separately: sharing material means compromise hits every identifier tied to it.

## 4. Control Plane and Data Plane Architecture

Cleanly separate **lifecycle management** from the **request verification path**:

```mermaid
flowchart LR
    A[Admin / Partner portal] --> P[Credential lifecycle API]
    P --> R[Authoritative credential registry]
    P --> S[Secrets manager / HSM / KMS]
    P --> E[Change event with revision]
    E --> G[API gateway / verifier cache]
    E --> J[Spring Servlet / WebFlux verifier]
    R --> V[Authoritative revocation gate]
    V --> G
    V --> J
    C[Client signs request] --> G
    G --> J
    J --> N[Timestamp + nonce store]
    J --> Z[Authenticated principal]
    Z --> U[Authorization and business API]
```

The **control plane** handles secret issuance, operator permissions, two-person approval where required, versioning, expirations, state transitions, audits, and invalidation events. The **data plane** receives HTTP requests, fetches the right key, validates state, builds canonical bytes, verifies HMAC, checks timestamp/nonce, and creates the authenticated principal.

The two planes often carry different consistency guarantees:

- The registry must have one **authoritative source of truth**, never letting pod A consider key A `ACTIVE` while pod B considers it `REVOKED`.
- Caches may reduce latency, yet **revisions/key states must advance monotonically**: receiving `REVOKED rev=18` must never be overwritten by a late `ACTIVE rev=17`.
- If the business demands near-instant revocation, place a sufficiently consistent **revocation gate**/state check on the request path or ingress; invalidation events and TTLs alone **do not prove** instant revocation.
- When the registry/gate is unavailable, HMAC-protected endpoints must **fail closed** per policy, never skipping auth or caching keys indefinitely. HA design, read performance, and rate limits help contain availability impact.

### 4.1. Choosing Where Secrets Live

| Model | When Appropriate | Trade-offs |
|---|---|---|
| Secret manager with runtime verifier retrieval | Client-server HMAC needs shared secret and verifiers compute MACs locally. | Secrets exist in verifier RAM; requires least privilege, TTLs, dump/log protection, and caching strategy. |
| Centralized key-service verifying MACs | Limit secret spread across app services. | Adds network hop, latency, throughput/availability dependency; must pass exact canonical bytes and key/algorithm context. |
| HSM/KMS supporting HMAC verification | Centralize crypto operations inside dedicated hardware/key service. | Verify exact APIs and how shared secrets are provisioned; non-exportable keys aren't natively "shared" with clients. Do not assume all KMS offerings behave identically. |

Even when secrets are KMS-wrapped in a DB, **metadata state** still requires checking. Wiping secret material from one node is not cluster-wide revocation; conversely, flipping metadata to `REVOKED` does not erase copies lurking in backups or caches.

## 5. Designing the Key Version State Machine

Key versions and client identities are distinct entities. A client may have **one key actively signing** and **one older key in a transition acceptance window**, yet each key's lifecycle is managed independently.

| State | Can Verify **New** Requests? | Meaning |
|---|---|---|
| `PENDING` | No. | Secret generated/provisioned, not yet activated. |
| `ACTIVE` | Yes, within validity window and valid contract. | Currently authorized signing/verification key version. |
| `GRACE` | Yes **within allowed overlap window**; clients discouraged from continuing to sign with it. | Legacy key during planned non-compromised rotation. |
| `SUSPENDED` | No. | Temporarily paused for investigation or ops; resuming requires approval/policy check. |
| `REVOKED` | **No, permanently for this version.** | Key lost trust; terminal state for authentication rights. |
| `EXPIRED` | No. | Reached end of lifetime; issue new version rather than extending unexpectedly. |
| `RETIRED` | No. | Acceptance ended; metadata kept for audit/retention. |
| `DESTROYED` | No. | Secret material purged/unusable; minimal tombstone metadata kept per policy. |

**Illustrative** transition graph (not every possible permitted edge):

```mermaid
flowchart LR
    P[PENDING] --> A[ACTIVE]
    A --> G[GRACE]
    A --> S[SUSPENDED]
    G --> S
    S --> A
    A --> X[EXPIRED]
    G --> X
    A --> R[REVOKED]
    G --> R
    S --> R
    P --> R
    X --> T[RETIRED]
    G --> T
    S --> T
    R --> T
    T --> D[DESTROYED]
```

In a real state machine, `SUSPENDED → ACTIVE` is allowed only once the suspension reason is resolved **and the credential was never declared compromised**; compromise requires moving to `REVOKED` with no reactivation. Never extend an `EXPIRED` key by altering DB timestamps. Other transitions (such as `PENDING → DESTROYED` on cancelled provisioning) must be defined explicitly in policy.

### 5.1. Critical Invariants

1. **No resurrection:** a `REVOKED` version never returns to `ACTIVE/GRACE` via rollbacks, delayed events, or rotation jobs.
2. **No overtime:** `ACTIVE` never verifies past `expiresAt`; `GRACE` never verifies past **either** `graceUntil` or `expiresAt`.
3. **No cross-tenant use:** a key resolved for tenant A never authenticates tenant B.
4. **No secret reuse:** issuing a new version generates an independent secret rather than relabeling an old secret.
5. **No unapproved keys:** `PENDING`/`SUSPENDED` keys never verify even if the MAC matches mathematically.
6. **Never skip anti-replay:** valid key state + valid HMAC still require timestamp/nonce checks and authorization.
7. **Server clock governs state:** validity bounds use trusted server time; request timestamp skew is a separate policy.
8. **All transitions carry revisions/audits:** updates are atomic, avoiding lost updates when an admin revokes concurrently with a rotation scheduler.

## 6. Lifecycle Metadata and Control APIs

Example metadata for **one key version**, omitting raw secrets:

```json
{
  "environment": "prod",
  "tenantId": "tenant-vn-01",
  "clientId": "merchant-a",
  "keyId": "hmac-2026-11-b",
  "credentialFamily": "merchant-a-orders",
  "algorithm": "HmacSHA256",
  "canonicalContract": "hmac-request-v2",
  "secretRef": "secrets-manager://merchant-a/orders/version-b",
  "state": "ACTIVE",
  "revision": 27,
  "createdAt": "2026-11-28T00:00:00Z",
  "notBefore": "2026-11-28T02:00:00Z",
  "expiresAt": "2027-02-28T02:00:00Z",
  "graceUntil": null,
  "revokedAt": null,
  "lastRotatedBy": "credential-rotation-service"
}
```

Metadata may also carry `reasonCode`, `incidentId`, `issuedBy`, `lastUsedAt`, `clientAckAt`, `regionRevision`, and retention policies. Never treat `lastUsedAt` as sole proof of client activity: events can lag, drop, or be generated by attackers.

**Classifying timestamps:**

- `createdAt`: when material/record was generated; does not grant acceptance.
- `notBefore`: earliest instant new requests may verify; server clock decides.
- `expiresAt`: hard end of key verification validity, half-open `[notBefore, expiresAt)`.
- `graceUntil`: cutoff **at or before expiresAt** for an old key in `GRACE` post-rotation.
- `revokedAt`: timestamp of revocation commit at the authoritative source; never pod local time.
- `destroyAfter` (if present): material purge schedule based on retention/evidence; **not** when verification stops (which happens earlier).

Control-plane operations might include `issueKeyVersion`, `ackDelivery`, `activate`, `startGrace`, `suspend`, `revoke`, `retire`, and `destroy`. Each API requires dedicated authorization, admin idempotency keys where appropriate, auditing, and conditional revision/ETag updates.

### 6.1. Why CAS and Revisions Matter

Suppose a rotation job plans `ACTIVE rev=40 → GRACE rev=41` right as security personnel execute `ACTIVE rev=40 → REVOKED rev=41`. A blind write ignoring revision could re-open a revoked key.

Illustrative update contract:

```text
revoke(tenantId, clientId, keyId, expectedRevision=40, incidentId)
  -> atomically state=REVOKED, revision=41, revokedAt=serverTime

startGrace(tenantId, clientId, keyId, expectedRevision=40, graceUntil)
  -> conflict if revision no longer equals 40
```

On conflict, the control plane must **re-read authoritative state and re-evaluate**, never blindly retrying `startGrace` on a `REVOKED` key. `REVOKED` is terminal for authentication, even if metadata or backup secrets persist for forensics.

## 7. Provisioning, Activation, and Delivering Secrets to Clients

### 7.1. Provisioning

Typical workflow:

1. **Identify the client:** confirm business entity, tenant, environment, allowed endpoints/scopes, recipient, and delivery channel.
2. **Generate secret:** use a CSPRNG with sufficient entropy for an independent key; allocate a new `keyId` and `PENDING` metadata. Never use passwords, UUIDs, timestamps, or simple hashes of client IDs as shared secrets.
3. **Store safely:** write material to the secret manager/KMS/HSM with least privilege; store only `secretRef` in metadata. Never copy secrets into config repos, logs, issue trackers, or plain email.
4. **Deliver to client:** use a secure channel scoped to the exact recipient, limiting view counts/revoking retrieval tokens; audit delivery events. Because shared-secret HMAC requires the client **to hold the secret**, securing delivery and client-side storage is a real operational risk.
5. **Pre-activation verification:** have the client configure their SDK and sign a test request matching the exact canonical contract (method, raw URI, signed headers, body bytes).
6. **Conditional activation:** once verifiers/gateways can look up the new version, move to `ACTIVE` at the scheduled `notBefore`; never enable auth merely because a secret was created or sent.

### 7.2. Rules for Secret Material

Example Java key generation for **lab/provisioning code**:

```java
import java.security.SecureRandom;
import java.util.Arrays;

final class HmacSecretProvisioning {
    private static final SecureRandom RANDOM = new SecureRandom();

    static void issueNewVersion(SecretStore secretStore, String secretRef) {
        byte[] keyBytes = new byte[32]; // 256 random bits for HmacSHA256
        RANDOM.nextBytes(keyBytes);
        try {
            // SecretStore is an illustrative interface; never log keyBytes.
            // Real APIs must transmit securely and confirm exact version.
            secretStore.createSecretVersion(secretRef, keyBytes);
        } finally {
            Arrays.fill(keyBytes, (byte) 0);
        }
    }

    interface SecretStore {
        void createSecretVersion(String ref, byte[] keyBytes);
    }
}
```

`Arrays.fill` only shortens the lifetime of the **managed array**; it cannot guarantee erasing every copy inside the JVM, client SDK, or secret store. Internal APIs may copy arrays; memory dumps, tracing, and exceptions still require protection. Never generate production keys in unit tests using production data. Provisioning should live in a dedicated control-plane service rather than inside the request verifier.

## 8. Planned Rotation: Choosing the Right Overlap Window

Planned rotation distinguishes **which key the client signs with** from **which keys the server accepts**. Clients can migrate gradually to B while the server briefly accepts A, yet after the grace cutoff A must be rejected.

### 8.1. Illustrative Timeline

| Phase | Key A (Old) | Key B (New) | Required Actions |
|---|---|---|---|
| T0 — Normal | `ACTIVE` | Does not exist | Client signs with A. |
| T1 — Issue | `ACTIVE` | `PENDING` | Generate B, distribute B securely, test golden vectors. |
| T2 — Warm-up | `ACTIVE` | `PENDING` | Gateways and verifiers can resolve B; confirm client readiness and replication. |
| T3 — Activate B | `GRACE` | `ACTIVE` | Client begins signing with B; A remains accepted during approved window. |
| T4 — End grace | `RETIRED/EXPIRED` | `ACTIVE` | A stops verifying new requests; scan for legacy traffic and stale caches. |
| T5 — Retention cleanup | Metadata kept per policy, material may be destroyed | `ACTIVE` | Destroy secret A once no longer needed for evidence/retention. |

For example, a system picks a **30-minute** grace period due to regional deployments and auto-cutover partner SDKs. That is a **hypothetical parameter for discussion**, not a fixed recommendation. If clients stay offline for days, extending grace indefinitely widens exposure; use device-update plans, cohort separation, or short-lived credentials instead.

**Dual-key verification differs from dual signing.** During normal rotation, the client sends **one** HMAC signature with `keyId` A or B; the server selects the matching valid key without requiring two signatures per request. Dual signing (two MACs on one request) is needed only for specific migration contracts or shadow testing. Either way, never loop through arbitrary keys until a MAC happens to match.

### 8.2. Cutover Safeguards

Prerequisites for promoting B to `ACTIVE`:

- Registry and all verification points hold B's metadata/secret or lookup path; client has verified secret receipt and signing contract.
- Canonicalization contract for B is explicit; any algorithm or signed-header changes have their own contract version/golden vectors.
- The replay store is not inadvertently split across A/B in a way that allows reusing the same nonce twice; timestamp/nonce remain signed per contract.
- Dashboards track request share per key version **without logging raw signatures**, with alerts if A remains active near grace expiry.
- If B fails, the response is **pause cutover, approved rollback if A remains trustworthy**—never resurrecting a `REVOKED` key A.

Grace expiry must be enforced on the **request path** using server clock and state checks, not merely waiting for a DB cron job. Scheduler delays must never stretch A's acceptance beyond policy.

## 9. Emergency Revocation, Suspension, and Destruction

### 9.1. Emergency Revocation Is a Security-First Decision

When a shared secret leaks or misuse is suspected:

1. Pinpoint exact `clientId/keyId` and **every reference sharing the same physical secret**. If multiple clients shared it, expand the compromise blast radius accordingly.
2. Transition affected versions to `REVOKED` at the authoritative source via atomic/audited update; never wait for `graceUntil`.
3. Trigger revocation events/gates and verify all gateways, verifiers, regions, replicas, and caches reject the old key—even for requests **validly signed** with it.
4. Lock down key-issuance APIs if client or operator accounts might be compromised, stopping attackers from minting replacement keys.
5. Audit executed requests, derived tokens/sessions, queues, and business transactions inside the suspect window; revocation does not undo past side effects.
6. Remediate the leak, re-verify the recipient, and issue a **brand-new secret**—never reuse compromised material.

`SUSPENDED` works as a temporary pause while investigating unresolved incidents. Once compromise is confirmed and `REVOKED` is set, never use "unsuspend" to reopen it.

### 9.2. Revocation Effectiveness Window

Explicitly define:

```text
revocationEffectivenessWindow =
  time the last verifier stops accepting the key
  - time revocation commits at the authoritative source
```

With a 5-minute cache TTL, **you cannot claim immediate revocation** just because the DB updated. Solutions can pair invalidation events with monotonically increasing revisions; stricter SLAs demand a consistent revocation gate/barrier on the request path that fails closed if unreachable. Specifically test offline nodes rejoining, read-replica lag, and out-of-order events.

For in-flight requests, reading `ACTIVE` right before revocation and verifying HMAC right after can race. For sensitive write APIs, define the exact acceptance point, apply appropriate synchronization/barriers, consider checking revision before committing side effects, and track in-flight work; a simple "double check" without concurrency semantics is not an absolute guarantee.

### 9.3. Retire and Destroy

**Retire** ends authentication eligibility; **destroy** purges secret material per policy after audit/retention windows. Never wipe forensic evidence prematurely just to stop accepting a key. Conversely, keeping old secrets forever in unbounded backups increases exposure. Establish retention limits, access controls, evidence handling, and approved purge/crypto-erase procedures.

Never reuse a retired `keyId`, as old snapshots, caches, or logs could cause state confusion. Retain tombstones/revocation metadata per policy so nodes restoring from backups cannot resurrect revoked keys as active.

## 10. Integrating Lifecycle into Java/Spring Request Authentication

Lifecycle rules only hold when **every HTTP authentication path** enforces the same checks. Minimum pipeline:

1. Parse contract, identifiers, and signed headers strictly; reject missing/duplicate/invalid values.
2. Look up exact key version per client/tenant; verify `ACTIVE/GRACE` and validity window from a trustworthy source without falling back to other secrets.
3. Retrieve material from the secret manager/key service; build **exact canonical bytes** of method, raw URI, signed headers, and body per contract; verify HMAC with exact algorithm, encoding, length, and appropriate byte comparison like `MessageDigest.isEqual` after input validation.
4. Check timestamp freshness and atomically *insert-if-absent* the nonce in the proper scope; claim nonces only after required signatures validate.
5. Validate state/revision via the revocation gate per consistency requirements; never turn gate/lookup/nonce errors into permit-all.
6. Build the principal from the verified credential, then check authorization (tenant, role, scope, resource). HMAC never implies blanket permissions.

### 10.1. Java 17: Key Window Policy

The snippet below illustrates a **pure state-evaluation function**, not a complete HMAC verifier:

```java
import java.time.Instant;
import java.util.Objects;

final class HmacKeyLifecyclePolicy {
    enum State {
        PENDING, ACTIVE, GRACE, SUSPENDED,
        REVOKED, EXPIRED, RETIRED, DESTROYED
    }

    record KeyVersion(
        String clientId,
        String keyId,
        State state,
        Instant notBefore,
        Instant expiresAt,
        Instant graceUntil,
        long revision
    ) {
        KeyVersion {
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(state);
            Objects.requireNonNull(notBefore);
            Objects.requireNonNull(expiresAt);
            if (!notBefore.isBefore(expiresAt)) {
                throw new IllegalArgumentException("Invalid key validity window");
            }
            if (state == State.GRACE &&
                (graceUntil == null || !graceUntil.isAfter(notBefore) ||
                 graceUntil.isAfter(expiresAt))) {
                throw new IllegalArgumentException("Invalid grace window");
            }
            if (revision < 0) {
                throw new IllegalArgumentException("Negative revision");
            }
        }

        boolean mayVerifyAt(Instant serverNow) {
            Objects.requireNonNull(serverNow);
            if (state != State.ACTIVE && state != State.GRACE) {
                return false;
            }
            // Half-open interval [notBefore, expiresAt).
            if (serverNow.isBefore(notBefore) || !serverNow.isBefore(expiresAt)) {
                return false;
            }
            // Grace must stop at the earlier of graceUntil and expiresAt.
            return state != State.GRACE || serverNow.isBefore(graceUntil);
        }
    }
}
```

`mayVerifyAt` **does not query authoritative state**, perform CAS, verify ownership/`clientId`, or execute HMAC, nonce, or authorization checks. It is solely a local predicate: the verifier must still resolve the right record and satisfy revocation consistency before proceeding. Production objects and timestamps must come from registry validation; `notBefore` and `expiresAt` use **server clock**, never request headers.

### 10.2. Java/JUnit 5: State and Time-Boundary Tests

```java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class HmacKeyLifecyclePolicyTest {
    private static final Instant START = Instant.parse("2026-11-28T00:00:00Z");
    private static final Instant GRACE_END =
        Instant.parse("2026-11-28T00:30:00Z");
    private static final Instant EXPIRES =
        Instant.parse("2026-11-28T01:00:00Z");

    private static HmacKeyLifecyclePolicy.KeyVersion key(
            HmacKeyLifecyclePolicy.State state) {
        return new HmacKeyLifecyclePolicy.KeyVersion(
            "merchant-a", "hmac-a",
            state, START, EXPIRES, GRACE_END, 21);
    }

    @Test
    void activeKeyWorksInsideWindowNotAfterExpiry() {
        var active = key(HmacKeyLifecyclePolicy.State.ACTIVE);
        assertFalse(active.mayVerifyAt(START.minusNanos(1)));
        assertTrue(active.mayVerifyAt(START));
        assertTrue(active.mayVerifyAt(EXPIRES.minusNanos(1)));
        assertFalse(active.mayVerifyAt(EXPIRES));
    }

    @Test
    void graceStopsAtCutoffEvenBeforeExpiry() {
        var old = key(HmacKeyLifecyclePolicy.State.GRACE);
        assertTrue(old.mayVerifyAt(GRACE_END.minusNanos(1)));
        assertFalse(old.mayVerifyAt(GRACE_END));
    }

    @Test
    void revokedAndSuspendedMustNeverVerify() {
        assertFalse(key(HmacKeyLifecyclePolicy.State.REVOKED)
            .mayVerifyAt(START.plusSeconds(10)));
        assertFalse(key(HmacKeyLifecyclePolicy.State.SUSPENDED)
            .mayVerifyAt(START.plusSeconds(10)));
    }
}
```

In Spring Security Servlet, the state guard can live in the `AuthenticationProvider`/verifier invoked by `OncePerRequestFilter`; WebFlux uses `ReactiveAuthenticationManager` or `WebFilter` with non-blocking lookup. Never block the event loop calling the registry/secrets manager, and never consume the body twice if canonicalization needs raw bytes. Both stacks must reject `REVOKED` keys even with valid MACs, sharing the same nonce store and revocation policy.

### 10.3. Error Responses and Auditing

Clients sending nonexistent or revoked keys typically receive a contract-defined authentication error (e.g., `401` with appropriate scheme). Unavailable backend lookup/gate calls may return operational errors (e.g., `503`), **never authenticating the request**. Internal details—`KEY_REVOKED`, `KEY_NOT_FOUND`, `LOOKUP_UNAVAILABLE`, `MAC_MISMATCH`, `REPLAY`—belong in controlled internal metrics/audits; public responses must avoid acting as key-enumeration oracles.

Never log shared secrets, raw signatures/expected MACs, canonical requests with sensitive payloads, or full `Authorization` headers. Log request ID, route template, permitted key version, reason class, latency, and revision. Bound cardinality when putting client/key IDs in metric labels.

## 11. Selecting Policies Across Three Typical Scenarios

| Scenario | Lifecycle Options to Consider | Mandatory Controls |
|---|---|---|
| **B2B payment API**, partners run own servers | Dedicated key versions per merchant/environment, scheduled rotation with short overlap, risk-aligned revocation gate. | Anti-replay, idempotency, client-side secret protection, order/merchant authorization. |
| **Internal service-to-service**, fully automated deploys | Short-lived secrets or per-workload automated provisioning, rotation, and central registry/KMS. | If infra supports workload identity/mTLS, evaluate whether shared-secret HMAC is even needed rather than keeping it by default. |
| **Device/offline clients**, intermittent connectivity | Per-device keys, cohort overlap/cutover, revocation policy, update path for offline devices. | Never stretch grace indefinitely; be ready to trade off availability of un-updated devices for security. |

These are **decision patterns**, not mandatory uniform implementations. From a systems-design view, the essential criteria are knowing **who holds secrets**, **which keys remain valid**, **how quickly old keys stop working**, and **how compliance across all verification points is proven**.

## 12. Pre-Production Lifecycle Test Matrix

| Test | Setup / Scenario | PASS Criterion |
|---|---|---|
| New `PENDING` key | Client has B, computes valid MAC before activation. | Rejected; `notBefore` not bypassed. |
| Activation boundary | Server clock just before/at `notBefore`. | Rejected before boundary, accepted per policy at boundary. |
| Normal ACTIVE | B `ACTIVE`, valid canonical contract, fresh timestamp/nonce. | Authentication passes, then authorization checked. |
| End expiry | B `ACTIVE` yet `serverNow >= expiresAt`. | Rejected even if scheduler has not flipped to `EXPIRED`. |
| Rotation overlap | A `GRACE`, B `ACTIVE`, distinct secrets. | Both A and B with matching keyIds succeed in window; secrets never mixed. |
| Grace cutoff | Validly signed by A when `serverNow >= graceUntil`. | Rejected even if DB still shows `GRACE`. |
| Emergency revoke | A `REVOKED`, fresh timestamp, fresh nonce, **valid** HMAC. | Rejected across all verifiers, gateways, and regions. |
| Revocation race | Rotation scheduler and security operator update same revision. | CAS/conflict guarantees `REVOKED` is never overwritten with `GRACE`. |
| Out-of-order events | Cache receives `REVOKED rev18` then `ACTIVE rev17`. | Keeps newer state and rejects key. |
| Node restart/restore | New pod reads pre-revocation snapshot. | Checks authoritative revision before accepting. |
| Registry outage | Cannot look up key state. | Fails closed per policy, no default-key attempt. |
| Key material unavailable | Metadata has B, secret manager fails. | Does not skip HMAC; returns operational error with telemetry. |
| Wrong tenant/algorithm | Client spoofs another tenant's keyId or unsupported version. | No cross-tenant access, no arbitrary algorithm fallback. |
| Proxy rewrite | Gateway modifies raw URI, headers, or body along signing path. | Signature mismatch diagnosed per canonical contract; checks never skipped. |
| Cross-version replay | Same nonce sent once with A then again with B. | Atomic nonce store in proper scope stops replay across rotation. |
| Concurrency | Multiple requests with same nonce / during revocation. | No double-spend; revocation window measured and reported honestly. |
| Authz separation | Valid HMAC with B lacking scope. | Authentication passes, authorization denies. |
| Destroyed key | Version A material destroyed; request or old backup references A. | Never resurrected as `ACTIVE` and never authenticates. |

Revocation tests **must send requests validly signed with the revoked secret**; sending a bad signature gives a 401 that proves nothing about state enforcement. Time tests use fake clocks; test request **timestamp freshness** and **key validity windows** separately to avoid conflating causes. Use fresh nonces per independent trial; replay tests deliberately reuse a nonce.

## 13. Decision and Operations Runbook

**For new designs**, architects should maintain an Architecture Decision Record specifying:

1. **Credential scope:** what client/workload/tenant a key family covers, and isolation across environments/APIs.
2. **Cryptography:** HMAC algorithm, key entropy/length, canonical contract version, `keyId` format, and ownership binding.
3. **Lifecycle:** state machine, validity bounds, rotation cadence, max grace, concurrency rules, and transition approvals.
4. **Storage/distribution:** secret generator, secret store/KMS, client delivery channel, authorized viewers, retention/destruction.
5. **Data plane:** lookup/verify location (gateway/app), cache TTL, gate/revision, dependency-outage behavior, replay store.
6. **SLOs:** new-key activation propagation, cluster-wide revocation effectiveness time, p95/p99 latency, alert thresholds, disruption budget.
7. **Recovery:** rollback when B fails while A remains trusted; strict non-rollback for revoked A; in-flight requests and derived tokens/sessions.

**During routine rotation**, monitor client readiness, regional versions/states, legacy key traffic share, missing-nonce events, canonical errors, and key lookup errors. Cut off A when grace ends per policy rather than waiting for manual intervention. Never extend grace merely to make a `401` chart look prettier without a risk review.

**During incidents**, prioritize confirming revocation is live on every auth path, isolating unsynced points, issuing new secrets over a fresh channel if the old delivery path is suspect, assessing side effects, and recording the timeline. Never declare success just because one DB row says `state=REVOKED`.

### Design Exercise

Suppose a platform serves 200 merchants using HMAC on a transaction creation API. There are three regions, an API gateway verifies first, Spring WebFlux can also verify, and legacy clients take anywhere from minutes to days to update configs. Operations wants minimal rotation disruption yet requires emergency blocking of leaked keys.

Propose a **concrete key lifecycle**: choose per-merchant/per-environment key families; define `PENDING/ACTIVE/GRACE/REVOKED`, expirations, and bounded grace; outline B warm-up, A→B cutover, invalidation/gate mechanics, key-lookup timeout handling, testing a valid signature from A post-revocation, and secret/signature-free auditing. Then explain what changes if 20 merchants are discovered sharing **one physical secret**.

**Evaluation criteria:** the design must enforce the "revoked never resurrects" invariant, independent replay and authorization checks, strict client `keyId`-to-principal binding, zero silent fallbacks to old keys, measured cluster-wide revocation effectiveness, and a recovery plan preserving forensic evidence.

**Conclusion:** A sound lifecycle does not mean "rotating keys as often as humanly possible." It is a **testable operational contract** combining narrow credential scope, high-entropy secrets, explicit key versions and states, bounded rotation, true revocation across all verifiers, anti-replay, and full authorization. Only when those preconditions are established can an HMAC system replace keys without weakening authentication during migrations or incidents.
