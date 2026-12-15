# Hands-on Project: Adding Key Rotation to HTTP Request HMAC Authentication

## 1. Problem Statement and Required Deliverables

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an API authenticates HTTP requests using **HMAC with a shared secret**, computed over a **canonical request** defined by a contract covering method, URI, and selected headers/body. This project upgrades a system using **a single fixed secret per client** to **multiple key versions with explicit states, validity windows, and revocation**. Timestamp/nonce replay protection, proxy/gateway behavior, and post-authentication authorization must continue working uninterrupted.

**Problem:** An order management API receives `POST /v1/orders` from client `merchant-a`. Currently the client signs with key A, and the server only holds `merchant-a -> secretA`. Operations needs to issue key B, distribute B to the client, activate B, allow A and B to coexist during a short cutover window, retire A, and **revoke A or B immediately** if compromised.

This is a **hands-on implementation exercise**, not merely terminology explanations. Learners must create or update classes, schema migrations, tests, and runbooks in their Java/Spring project. Package names, SQL, endpoints, and durations below are **illustrative patterns**; they are not universal HMAC standards or secure-by-default production configurations.

### Expected Deliverables

1. A `KeyVersion` model and credential store **storing no raw secrets in the metadata table**, tracking `keyId`, state, validity window, and `revision`.
2. Controlled, audited, concurrency-safe management lifecycle `issue → distribute → activate/cutover → grace → retire` plus `revoke`.
3. An HMAC verifier selecting **the exact key specified by the request** after checking client/tenant ownership and state; never trying arbitrary secrets.
4. Timestamp/nonce replay protection and authorization continuing independently after signature and key checks pass.
5. Tests proving: A works pre-cutover; A/B both work within the overlap window; expired-grace A and revoked A are rejected **even when the MAC is valid**; B keeps working; backend errors never bypass security.
6. Deployment, rollout, monitoring, and rollback checklists that never re-enable revoked keys.

## 2. Freezing the HMAC Contract Before Changing Keys

Do not simultaneously change canonicalization algorithms, header names, and key rotation without a dedicated migration plan. To isolate the task, use an example contract **HMAC-REQUEST-V1**:

```http
POST /v1/orders?ref=X-21 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-a
X-Key-Id: key-a-2026-11
X-Timestamp: 1735689600
X-Nonce: nonce-001
X-Signature: hmac-sha256=<64-hex-characters>

{"orderId":"O-9","amount":1000}
```

The **canonical request** consists of UTF-8 lines joined by LF (`0A`) bytes, no BOM, no trailing newline:

```text
HMAC-REQUEST-V1
POST
/v1/orders?ref=X-21
x-client-id:merchant-a
x-key-id:key-a-2026-11
x-timestamp:1735689600
x-nonce:nonce-001
body-sha256:<lowercase-hex-sha256-of-exact-body-bytes>
```

Illustrative signing rule:

```text
signature = lowercaseHex(
    HMAC-SHA-256(secretBytesOfSelectedKeyId, UTF8(canonicalRequest))
)
```

**Implementation notes:**

- `X-Key-Id` and `X-Client-Id` appear inside the signed message. The server looks up the key using **untrusted** client/key hints, then builds the principal solely from the verified ownership record **once the HMAC validates**.
- Keys A and B hold **distinct secret material**, not merely renamed key IDs. When the client signs with B, `X-Key-Id` changes and the canonical bytes change too.
- The server uses the exact raw request target per contract (path/query and query ordering); proxy rewrites must follow explicit rules. Hash the body over **received bytes per contract**, never parsing JSON and re-stringifying to recompute.
- Missing, duplicate, malformed, or oversized critical headers must be rejected prior to lookup. Never allow an HTTP library to arbitrarily pick one of two distinct `X-Key-Id` headers.
- Timestamp `1735689600` is strictly **historical fixture data** (2025-01-01 UTC). In live validation tests, use a fake clock or fresh timestamps—never copy example literals into production requests.
- `X-Signature` is excluded from its own canonical text. Production contracts must specify signed header lists, canonicalization, encoding, digests, query handling, and proxy behavior, verified with independent client/server test vectors.

Changes to the **key lifecycle** must never weaken signature, replay, or authorization invariants. Switching to canonical V2 or a different HMAC algorithm requires a separate contract version and migration rather than letting the verifier probe multiple formats until one matches.

## 3. Target Architecture and Lab Structure

```mermaid
flowchart LR
    A[Partner client / SDK] --> B[Ingress / API gateway]
    B --> C[Spring HMAC authentication]
    C --> D[Key resolver]
    D --> E[Credential registry: state + revision]
    D --> F[Secrets manager: secret material]
    C --> G[Timestamp + nonce store]
    C --> H[Revocation consistency gate]
    H --> E
    C --> I[Authenticated client principal]
    I --> J[Authorization]
    J --> K[Order controller]
    L[Authorized control plane] --> E
    L --> F
    L --> M[Audit + invalidation events]
    M --> B
    M --> C
```

Java sources can be organized in an existing project by responsibility:

```text
security/hmac/
  CanonicalRequestBuilder.java
  HmacRequestAuthenticator.java
  HmacKeyResolver.java
  KeyVersion.java
  KeyLifecyclePolicy.java
  ReplayGuard.java
  RevocationGate.java
  HmacAuthenticationFilter.java          # Servlet, if used
  HmacAuthenticationWebFilter.java       # WebFlux, if used
security/hmac/admin/
  KeyLifecycleService.java
  KeyManagementController.java
  KeyLifecycleAudit.java
test/
  KeyLifecyclePolicyTest.java
  HmacKeyRotationIntegrationTest.java
  KeyRevocationConcurrencyTest.java
```

This is a **suggested layout** for learners to build in their project; both Servlet and WebFlux are not required together. If a gateway verifies HMAC in front of the app, define the trust boundary and prevent bypasses: the backend must accept principal/identity headers only over authenticated gateway connections, never trusting client-sent `X-Authenticated-Client` headers.

## 4. Key State Machine Design and Invariants

### 4.1. States of Each Key Version

| State | Does Verifier Accept New Requests? | When Used |
|---|---|---|
| `PENDING` | No. | Key B created, awaiting distribution/testing/activation. |
| `ACTIVE` | Yes, within validity window. | Primary key currently in use. |
| `GRACE` | Yes **until the earlier of grace cutoff or expiry**, if uncompromised. | Old key A during routine rotation. |
| `SUSPENDED` | No. | Paused for investigation; reopening requires policy/approval. |
| `REVOKED` | **Never** for that version. | Permanently untrusted due to compromise or severe incident. |
| `EXPIRED` | No. | Key reached its validity end; never extend by skewing clocks. |
| `RETIRED` | No. | Decommissioned after rotation; metadata may remain. |
| `DESTROYED` | No. | Key material purged per retention policy. |

```mermaid
flowchart LR
    A[PENDING] --> B[ACTIVE]
    B --> C[GRACE]
    C --> D[RETIRED]
    B --> E[REVOKED]
    C --> E
    A --> E
    B --> F[SUSPENDED]
    C --> F
    F --> E
    B --> G[EXPIRED]
    C --> G
    G --> D
    E --> D
    D --> H[DESTROYED]
```

These edges illustrate the main flows. Systems may permit `SUSPENDED → ACTIVE` only when a key is **uncompromised** under separate approval; `REVOKED` must be terminal for authentication rights even if metadata stays for auditing.

**Invariants to test:**

1. Never accept `REVOKED/SUSPENDED/PENDING/EXPIRED/RETIRED/DESTROYED` merely because the HMAC matches.
2. `ACTIVE` is valid only in `[notBefore, expiresAt)`; `GRACE` only in `[notBefore, min(graceUntil, expiresAt))`.
3. Every key version has an independent secret isolated by environment and tenant; never use a default secret or secret B to verify a request claiming A.
4. Metadata updates and invalidations must use monotonically increasing revisions; a delayed `ACTIVE rev=9` event arriving after `REVOKED rev=10` must never reopen the key.
5. Authentication never skips timestamp/nonce or authorization; nonces must not partition by key ID if doing so lets the same request replay across A/B.
6. The same key version must never transition `REVOKED → ACTIVE/GRACE` via job retries, rollbacks, or backup restores.

### 4.2. Time Window Convention

An illustrative policy:

```text
tenant        = tenant-vn-01
client        = merchant-a
key A         = key-a-2026-11
key B         = key-b-2026-12
T0           = 2026-12-01T00:00:00Z   # issue B as PENDING
T1           = 2026-12-02T00:00:00Z   # B ACTIVE, A GRACE
graceUntil   = 2026-12-02T00:30:00Z   # A stops being acceptable
expiresAt(A) = 2026-12-10T00:00:00Z
```

At `T1 - ε`, A is `ACTIVE` and B is `PENDING`, so valid requests using A pass while B fails. At `T1`, B is `ACTIVE` and A is `GRACE`; both are accepted during the overlap. At `graceUntil`, A stops being accepted **even if the background job transitioning its status to `RETIRED` is delayed**. These times use the server clock; request timestamp checks are a separate step.

## 5. Schema and Versioned Credential Storage

### 5.1. Reference SQL (PostgreSQL)

```sql
CREATE TABLE hmac_key_versions (
    environment     varchar(24) NOT NULL,
    tenant_id       varchar(100) NOT NULL,
    client_id       varchar(100) NOT NULL,
    family_id       varchar(100) NOT NULL,
    key_id          varchar(100) NOT NULL,
    state           varchar(20) NOT NULL
                    CHECK (state IN (
                        'PENDING', 'ACTIVE', 'GRACE', 'SUSPENDED',
                        'REVOKED', 'EXPIRED', 'RETIRED', 'DESTROYED'
                    )),
    algorithm       varchar(40) NOT NULL,
    contract        varchar(64) NOT NULL,
    secret_ref      text NOT NULL,
    not_before      timestamptz NOT NULL,
    expires_at      timestamptz NOT NULL,
    grace_until     timestamptz NULL,
    revision        bigint NOT NULL DEFAULT 1,
    revoked_at      timestamptz NULL,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (environment, tenant_id, client_id, key_id),
    CHECK (not_before < expires_at),
    CHECK (revision > 0),
    CHECK (state <> 'GRACE' OR (
        grace_until IS NOT NULL AND
        grace_until > not_before AND
        grace_until <= expires_at
    ))
);

-- At most one ACTIVE per family within each tenant/client/environment.
CREATE UNIQUE INDEX hmac_one_active_per_family
ON hmac_key_versions (environment, tenant_id, client_id, family_id)
WHERE state = 'ACTIVE';

CREATE INDEX hmac_key_lookup_by_family_state
ON hmac_key_versions (environment, tenant_id, client_id, family_id, state);
```

**Separated data model:**

- The metadata table stores only `secret_ref`, **never raw shared secrets** or derived key bytes; KMS/secrets manager/vault holds the secret material.
- Lookup keys comprise `environment + tenant_id + client_id + key_id`; never query by `key_id` alone when identifiers aren't globally unique.
- One client may hold distinct families for different APIs or scopes; enforce scoping in the key resolver.
- The index enforces **one `ACTIVE`** yet does not automatically cap `GRACE` versions; the policy service can enforce `maxGraceVersions=1` via family locking/transactions during rotation, or add a dedicated constraint/index for `GRACE` as needed.
- `revoked_at` and `revision` support auditing and propagation. Retain tombstones after destroying key material; **never reuse an existing `keyId`**.

Production databases also need audit tables, admin API idempotency, access control, transaction timeouts, and recovery plans; the SQL migration here is a conceptual template to adapt.

### 5.2. Generating Key B with CSPRNG and Storing Securely

```java
import java.security.SecureRandom;
import java.util.Arrays;

final class SecretIssuer {
    private static final SecureRandom RANDOM = new SecureRandom();

    static void createNewVersion(String secretRef, SecretVault vault) {
        byte[] secret = new byte[32]; // 256-bit random HMAC-SHA-256 key
        RANDOM.nextBytes(secret);
        try {
            vault.createVersion(secretRef, secret);
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    interface SecretVault {
        void createVersion(String ref, byte[] secret);
    }
}
```

`Arrays.fill` shrinks secret residency only in **this local array**, without guaranteeing erasure of all copies in the JVM, SDK, network, or vault. Define an authenticated secret delivery channel to partners with recipient authorization, auditing, and view limits; never expose raw secrets in logs, unencrypted emails, tickets, or Git commits. Never reuse key A or derive B arbitrarily via `hash(A)`.

## 6. Implementing the Control Plane: Issue, Cutover, Revoke

Key management is privileged; only explicitly authorized personnel/services may invoke it, with auditing and (where needed) multi-party approval. Never expose `revoke/activate` endpoints authenticated solely by the same HMAC credential at risk of compromise.

### 6.1. Expected Management APIs

| Operation | Illustrative Request | Preconditions |
|---|---|---|
| Issue B | `POST /internal/clients/{clientId}/keys` | Authorized admin; generates new `keyId`, new secret, `PENDING` state, audit. |
| Confirm delivery | `POST .../keys/{keyId}/delivery-ack` | Securely transmitted/received; never auto-activate solely on client claim. |
| Activate/cutover | `POST .../rotation/activate` | B `PENDING`, A `ACTIVE`, verifiers have B; transaction transitions A→`GRACE`, B→`ACTIVE`. |
| Immediate revoke | `POST .../keys/{keyId}/revoke` | Highest priority, terminal state; incident reason and revocation propagation. |
| Retire A | `POST .../keys/{keyId}/retire` | A no longer accepted; audit and secret retention policy enforced. |
| Read status | `GET .../keys/{keyId}` | Returns bounded metadata; never returns issued secrets. |

Endpoints are examples, not a mandatory REST contract. The control plane requires strong authentication/authorization, rate limiting, idempotency keys, and revision preconditions on updates to prevent misoperation from retries or concurrent calls.

### 6.2. Cutover Must Be a Transaction, Not Two Arbitrary Commands

Within a single transaction:

1. Lock the **family/credential aggregate** or use a CAS capable of updating both records atomically.
2. Verify A is still `ACTIVE`, B is `PENDING`, both share tenant/client/family, and B is distributed/ready.
3. Verify B satisfies `notBefore <= serverNow < expiresAt` and A is not `REVOKED`; set `graceUntil` not exceeding `expiresAt(A)`.
4. Transition A to `GRACE` incrementing its revision; then transition B to `ACTIVE` incrementing its revision. With a unique index on one `ACTIVE`, **transition A first** inside the transaction to avoid constraint violations.
5. Write the audit/outbox event in the same transaction; publish invalidation only after commit succeeds. If the transaction rolls back, both states remain unchanged.

Example SQL with revision checks (executed inside a transaction holding the family lock):

```sql
BEGIN;
-- Application must lock the family/aggregate (or managed advisory lock)
-- to prevent two concurrent rotations for the same client.

UPDATE hmac_key_versions
SET state = 'GRACE',
    grace_until = :grace_until,
    revision = revision + 1,
    updated_at = now()
WHERE environment = :env AND tenant_id = :tenant
  AND client_id = :client AND family_id = :family_id
  AND key_id = :old_key_id
  AND state = 'ACTIVE' AND revision = :old_expected_revision;
-- ASSERT affected rows = 1; otherwise ROLLBACK.

UPDATE hmac_key_versions
SET state = 'ACTIVE',
    revision = revision + 1,
    updated_at = now()
WHERE environment = :env AND tenant_id = :tenant
  AND client_id = :client AND family_id = :family_id
  AND key_id = :new_key_id
  AND state = 'PENDING' AND revision = :new_expected_revision
  AND not_before <= now() AND now() < expires_at;
-- ASSERT affected rows = 1; otherwise ROLLBACK.

-- INSERT audit/outbox event with both updated key revisions here.
COMMIT;
```

**Never copy this SQL blindly to production**: assertions, locking, operator permissions, family ownership, expiry/grace validation, and outbox insertion must be implemented in application code. Separate per-row CAS updates without a transaction or family lock can race with `revoke`. If `revoke(A)` commits first, the cutover's `state='ACTIVE'` and revision precondition must fail; never retry with "just set A=GRACE" and resurrect A.

### 6.3. Revoke Takes Highest Priority

```sql
UPDATE hmac_key_versions
SET state = 'REVOKED',
    revoked_at = now(),
    grace_until = NULL,
    revision = revision + 1,
    updated_at = now()
WHERE environment = :env AND tenant_id = :tenant
  AND client_id = :client AND key_id = :key_id
  AND revision = :expected_revision
  AND state IN ('PENDING', 'ACTIVE', 'GRACE', 'SUSPENDED');
-- ASSERT affected rows = 1. Write audit/outbox in the same transaction.
```

When CAS fails, **re-read the authoritative record**; if already `REVOKED`, return an idempotent success for duplicate requests. If a key was already retired/expired, clearly log the compromise event and audit without reviving the key in order to revoke it. When revoking an `ACTIVE` key B, **never automatically promote a `GRACE` key A back to `ACTIVE`**: A might be expired, suspected compromised, or scheduled for retirement. Restore availability by securely issuing a fresh key under approved policy.

## 7. Java 17: Key Version Validation Policy

A pure, easily unit-tested helper preventing cases where `state=ACTIVE` past `expiresAt` still verifies. Uses the server clock; registry/gate checks happen elsewhere.

```java
import java.time.Instant;
import java.util.Objects;

public final class KeyLifecyclePolicy {
    public enum State {
        PENDING, ACTIVE, GRACE, SUSPENDED,
        REVOKED, EXPIRED, RETIRED, DESTROYED
    }

    public record KeyVersion(
        String environment,
        String tenantId,
        String clientId,
        String keyId,
        State state,
        Instant notBefore,
        Instant expiresAt,
        Instant graceUntil,
        long revision,
        String secretRef
    ) {
        public KeyVersion {
            Objects.requireNonNull(environment);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(state);
            Objects.requireNonNull(notBefore);
            Objects.requireNonNull(expiresAt);
            Objects.requireNonNull(secretRef);
            if (!notBefore.isBefore(expiresAt) || revision <= 0) {
                throw new IllegalArgumentException("Invalid key metadata");
            }
            if (state == State.GRACE &&
                (graceUntil == null ||
                 !graceUntil.isAfter(notBefore) ||
                 graceUntil.isAfter(expiresAt))) {
                throw new IllegalArgumentException("Invalid grace window");
            }
        }

        public boolean canVerifyAt(Instant serverTime) {
            Objects.requireNonNull(serverTime);
            if (state != State.ACTIVE && state != State.GRACE) {
                return false;
            }
            if (serverTime.isBefore(notBefore) ||
                !serverTime.isBefore(expiresAt)) {
                return false; // [notBefore, expiresAt)
            }
            return state != State.GRACE ||
                   serverTime.isBefore(graceUntil);
        }
    }

    private KeyLifecyclePolicy() { }
}
```

**Helper limitation:** `canVerifyAt=true` indicates only that **this metadata snapshot** permits verification by state and time. It does not check key ownership, revocation consistency, HMAC, or replay. If a cache holds `ACTIVE rev=7` while the source is already `REVOKED rev=8`, the helper will return `true`; the verifier must enforce a **revocation consistency gate** or analyzed cache policy to block it.

## 8. Integrating the Resolver into HMAC Authentication

### 8.1. Authentication Flow Invariants to Preserve

```mermaid
flowchart TD
    A[Request arrives] --> B[Strictly parse signed headers]
    B --> C[Resolve env + tenant + client + keyId]
    C --> D{Key metadata found and trusted?}
    D -->|No / unavailable| X[Reject / fail closed]
    D -->|Yes| E{State and validity window OK?}
    E -->|No| X
    E -->|Yes| F[Fetch exact secret version]
    F --> G[Canonical bytes + HMAC constant-time compare]
    G -->|Mismatch| X
    G -->|Match| H[Timestamp freshness]
    H --> I[Atomic shared nonce check]
    I --> J[Revocation consistency gate]
    J -->|Deny / unavailable| X
    J -->|Allow| K[Authenticated principal from registry]
    K --> L[Authorization]
    L --> M[Business handler]
```

Crucial property: a request claiming `X-Key-Id=B` uses **only `secretB`**. If looking up B fails, **never try `secretA`** to see if the MAC matches. HMAC comparison must compare valid-length/format MAC bytes, such as via `MessageDigest.isEqual`; never log secrets, raw/expected signatures, or canonical bodies holding PII.

### 8.2. Verifier Pseudocode (Servlet/WebFlux Integration)

`TrustedKeyResolver`, `SignedRequestParser`, `HmacVerifier`, `NonceStore`, and `RevocationGate` below are application interfaces, **not built-in Spring Security APIs**. `environment` and `tenantId` must come from trusted ingress/route context or be bound in the signed request contract; never let an unsigned tenant header switch security scope.

```java
AuthenticationResult authenticate(HttpRequest http) {
    SignedRequest r = parser.parseStrictly(http);
    // Reject duplicate/malformed X-Client-Id, X-Key-Id,
    // X-Timestamp, X-Nonce, X-Signature before lookup.

    KeyVersion meta = resolver.findAuthoritativeOrFailClosed(
        r.environment(), r.tenantId(), r.clientId(), r.keyId());

    if (!meta.canVerifyAt(clock.instant()) ||
        !meta.clientId().equals(r.clientId()) ||
        !meta.tenantId().equals(r.tenantId())) {
        throw invalidCredentials();
    }

    byte[] secret = secretStore.fetchRequired(meta.secretRef());
    byte[] canonical = canonicalizer.buildFromRawRequest(r);
    byte[] expected = hmacSha256(secret, canonical);
    byte[] supplied = signatureCodec.decodeExactHmacSha256(r.signature());
    if (!MessageDigest.isEqual(expected, supplied)) {
        throw invalidCredentials();
    }

    freshness.requireValid(r.timestamp(), clock.instant());
    // Shared per-client scope, not per keyId: stop A/B replay.
    nonceStore.insertOnceOrReject(
        r.tenantId(), r.clientId(), r.nonce(), r.timestamp());
    revocationGate.requireCurrentUsable(
        r.tenantId(), r.clientId(), r.keyId(), meta.revision());

    // One authenticated client; authorization is a separate decision.
    return AuthenticationResult.client(meta.clientId());
}
```

This function illustrates **decision logic only**, not complete copy-paste code. You must manage secret byte lifetimes, body buffering (especially in WebFlux), idempotency, key scopes, KMS dependencies, classified lookup errors, algorithm allowlists, canonical versions, and races between revocations and in-flight requests.

**Nonce lifetime:** if timestamps are accepted in `[now - W, now + W]` and a nonce is recorded when a request arrives at earliest at `timestamp - W`, that request remains valid until `timestamp + W`. Thus TTL must cover **at least 2W plus safety margin** from first acceptance unless exact timestamp-based expiration is used. Never set `TTL = W` when future timestamps are allowed.

A Redis-like atomic nonce store can run `SET nonceKey 1 NX PX ttlMs` and accept only on success; keys must include proper tenant/client scope while omitting `keyId` if doing otherwise allows cross-version replay. If Redis/nonce store disconnects, **fail closed**; never allow "rotation exceptions skipping nonces". Multi-region replay protection must preserve atomicity across all verifiers able to handle the same request.

**Revocation barrier:** when keys must be blocked immediately after a revocation commits, invalidation events alone may not suffice due to lag, caching, and in-flight requests. Define the exact linearization point between verification and revocation, consider a strongly consistent gate, check before sensitive business side effects, and test races. Checking `revision` once at the end does not by itself guarantee absence of concurrent revocation.

In **Spring Servlet**, integrate the resolver/verifier via `OncePerRequestFilter` and `AuthenticationProvider`; in **Spring WebFlux**, use `WebFilter`/`ReactiveAuthenticationManager` with async key/secret stores, avoiding blocking the event loop. On success, pass principal/scopes from the registry to Spring Security authorization. On lookup/revoked-key/signature failure, never create an authenticated `SecurityContext`. Public endpoints bypass HMAC only when declared upfront by route policy, never due to registry timeouts.

## 9. JUnit 5: Time Boundary and State Tests

The following tests exercise `KeyLifecyclePolicy` from Section 7 without requiring a database or vault. Place them in a JUnit Jupiter test source directory.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;

class KeyLifecyclePolicyTest {
    static final Instant START =
        Instant.parse("2026-12-02T00:00:00Z");
    static final Instant GRACE_END =
        Instant.parse("2026-12-02T00:30:00Z");
    static final Instant EXPIRES =
        Instant.parse("2026-12-10T00:00:00Z");

    KeyLifecyclePolicy.KeyVersion key(KeyLifecyclePolicy.State state) {
        return new KeyLifecyclePolicy.KeyVersion(
            "prod", "tenant-vn-01", "merchant-a", "key-a-2026-11",
            state, START.minusSeconds(3600), EXPIRES, GRACE_END,
            12, "vault://merchant-a/key-a"
        );
    }

    @Test
    void activeUsesHalfOpenValidityWindow() {
        var key = key(KeyLifecyclePolicy.State.ACTIVE);
        assertTrue(key.canVerifyAt(START));
        assertTrue(key.canVerifyAt(EXPIRES.minusNanos(1)));
        assertFalse(key.canVerifyAt(EXPIRES));
    }

    @Test
    void graceStopsAtCutoffEvenIfNotRetiredYet() {
        var oldKey = key(KeyLifecyclePolicy.State.GRACE);
        assertTrue(oldKey.canVerifyAt(GRACE_END.minusNanos(1)));
        assertFalse(oldKey.canVerifyAt(GRACE_END));
        assertFalse(oldKey.canVerifyAt(EXPIRES.minusSeconds(1)));
    }

    @Test
    void revokedMustFailEvenBeforeExpiry() {
        var revoked = key(KeyLifecyclePolicy.State.REVOKED);
        assertFalse(revoked.canVerifyAt(START));
    }

    @Test
    void nonActiveStatesMustFail() {
        for (var s : KeyLifecyclePolicy.State.values()) {
            if (s != KeyLifecyclePolicy.State.ACTIVE &&
                s != KeyLifecyclePolicy.State.GRACE) {
                assertFalse(key(s).canVerifyAt(START), s.name());
            }
        }
    }
}
```

**Unit test limitation:** passing these tests does not prove the API prevents replay or enforces system-wide revocation. Add integration tests using **independent test secrets A/B**, in-memory/fake vaults, fake clocks, fake key resolvers, and a test nonce store; crucially, send **a request with a valid HMAC signed by key A** after A is revoked to prove rejection came from lifecycle state rather than a bad MAC.

## 10. Integration Test and Fault-Injection Matrix

The scenario assumes key A is the old version and key B is the new version, both belonging to `merchant-a` with distinct random test secrets. Ensure parsing/canonicalization actually signs key IDs and client ID.

| # | State and Action | Expected Outcome |
|---|---|---|
| 1 | A `ACTIVE`, B `PENDING`; request validly signed with A. | Authentication passes, authorization by scope. |
| 2 | B `PENDING`; request validly signed with B. | Authentication fails, despite valid math HMAC. |
| 3 | Cutover T1; A `GRACE` and B `ACTIVE`, separate A/B requests, fresh nonces. | Both A and B pass during grace, each processed once. |
| 4 | At exact `graceUntil`, request validly signed with A. | Rejected even if scheduler hasn't marked retired yet. |
| 5 | After `graceUntil`, valid B request. | B continues operating. |
| 6 | A `REVOKED` during grace; request with **valid MAC using secretA**. | Rejected across all regions; no fallback. |
| 7 | B `REVOKED` while A is `GRACE`. | B rejected; never auto-promote A to `ACTIVE`. |
| 8 | Cached `ACTIVE rev9` for A while source is `REVOKED rev10`. | Revocation gate/invalidation blocks A; never trust stale cache indefinitely. |
| 9 | Event `REVOKED rev10` arrives before `ACTIVE rev9`. | Stale event never overwrites tombstone/revocation. |
| 10 | Two operators run cutover and revoke A concurrently. | CAS/transaction/lock prevents resurrecting revoked key. |
| 11 | Validly signed with B, sends `X-Key-Id=A` keeping B's signature. | Rejected; never tries other secret. |
| 12 | Uses keyId A from another client and spoofs `X-Client-Id=merchant-a`. | No cross-tenant/client authentication. |
| 13 | A and B sign same request/nonce under their respective keyIds sequentially. | Second rejected by replay guard under shared scope. |
| 14 | Two requests with same nonce hit two nodes concurrently. | Only one atomic operation succeeds; business logic runs at most once. |
| 15 | Registry timeout / KMS error when looking up B. | Fail closed; never try A or skip HMAC. |
| 16 | Nonce store unavailable while MAC is valid. | Fail closed; never disable anti-replay. |
| 17 | Timestamp outside skew yet MAC is valid. | Freshness check rejects; distinct from lifecycle error. |
| 18 | Proxy rewrites URI, query, headers, or body after signing. | Canonical mismatch detected; verification never skipped. |
| 19 | Valid MAC, merchant lacks `orders:write`. | Authentication passes; authorization denies. |
| 20 | Verifier restarts with pre-revocation cache snapshot. | Re-checks authoritative revision/gate; key stays blocked. |
| 21 | Client uses B but omits `X-Key-Id` or sends duplicate headers. | Reject malformed; never guess keyId from signature. |
| 22 | Past `expiresAt` while state still reads `ACTIVE`. | Rejected; metadata label never overrides validity times. |

**Test runner design:** use `MockMvc` for Spring Servlet or `WebTestClient` for WebFlux; optionally dispatch real HTTP requests via a gateway/proxy to verify raw URI, header normalization, and payload bytes. Use a fake clock to jump to `T1`/`graceUntil`/`expiresAt` without wall-clock dependencies; use *fresh nonces* for non-replay cases and intentionally reuse nonces only for replay cases. Anti-pattern tests must supply a **valid MAC** from the revoked key rather than sending a broken signature and claiming revocation worked.

### 10.1. Automated Acceptance Metrics to Measure

Test reports should tag exact causes: `KEY_PENDING`, `KEY_GRACE_EXPIRED`, `KEY_REVOKED`, `KEY_NOT_FOUND`, `LOOKUP_UNAVAILABLE`, `MAC_MISMATCH`, `TIMESTAMP_STALE`, `REPLAY`, `AUTHORIZATION_DENIED`. Public responses may collapse these into a generic authentication error to prevent leaking key state; internal audits must distinguish them for diagnostics.

Never leak raw signatures, secrets, expected MACs, or canonical requests containing sensitive payloads in production test logs. Use test keys only in fixtures and control log capture.

## 11. Multi-Node / Multi-Region Deployment Runbook

### Phase A — Preparation (Before T0)

1. Inventory all clients, key families, API endpoints, and gateways/verifiers performing HMAC checks.
2. Ensure every server version accepts `X-Key-Id`, distinguishes secret versions, and blocks invalid states **before** enabling cutover. Legacy clients lacking `keyId` need a time-boxed migration contract; never force a silent default-key fallback.
3. Define authoritative metadata source, secret manager, revision/invalidation events, revocation gate, time skew, and shared nonce store.
4. Prepare dashboards sliced by `keyVersion`/cohort/region (avoiding unbounded high-cardinality labels) and SLOs for lookup/revocation propagation.
5. Run canonicalization golden vectors across both client and server, including the real proxy.

### Phase B — Issue B and Warm-Up (T0 to T1)

Generate key B via CSPRNG in `PENDING` state. Store in vault and distribute securely to `merchant-a`. Client prepares to sign with B; verifiers/gateways ingest B's metadata and verify readiness via staging/prep probes **without enabling business authentication while B is non-`ACTIVE`**. If testing B signatures before activation, use an isolated sandbox endpoint with dedicated permissions—never disable lifecycle guards on production routes.

Monitor `PENDING` issue counts, verify distribution, and check region readiness. Never cut over while any verifier still lacks the right contract or key metadata.

### Phase C — Cutover and Grace (T1 to `graceUntil`)

Control plane atomically updates `A→GRACE`, `B→ACTIVE` and emits revisioned events post-commit. Clients switch to sending B; keep A only for the approved overlap window. Monitor remaining A traffic, mismatches, key lookup failures, replay failures, and authorization errors. Never extend grace indefinitely just because `401`s rise; follow up with straggling clients explicitly.

Measure **state propagation lag** across every verifier/gateway; strict revocation SLAs require stronger gates than async events alone. If one region lags, pause rollout or drain that region per runbook—never bypass HMAC.

### Phase D — Completion and Cleanup

At `graceUntil`, A is rejected via policy timestamps even if cleanup jobs lag. Next transition A to `RETIRED`/`EXPIRED`, preserve metadata/tombstones, and destroy key material per retention, incident, and legal requirements. Never purge full audit logs prematurely. Update configs, dashboards, and SDK samples to B and remove obsolete legacy paths.

### Phase E — Incidents and Rollback

If B fails **before cutover**, halt T1 and fix client/secret distribution. If B fails **during grace** while A remains trusted, execute an approved, time-bounded, audited rollback; never let clients pick modes or alter state unchecked.

If A or B is `REVOKED` due to compromise, **never roll back to re-enable that key**. Issue key C over a trusted channel and recover per approved policy; accept brief downtime rather than admitting forged requests. Investigate requests accepted during the suspicion window, nonces/replays, and side effects—revocation does not undo committed business actions.

## 12. Monitoring, Security, and System Optimization

| Signal | Analysis | Alert |
|---|---|---|
| `hmac_auth_total{key_state,outcome}` | Accepted/rejected requests by state and reason. | Error rate spikes post-cutover, or revoked keys show acceptance. |
| `hmac_key_lookup_duration_seconds{region}` | Latency, timeouts, cache misses. | p95/p99 spikes, circuit opens. |
| `hmac_rotation_old_key_requests` | Clients still sending A during grace. | A traffic fails to drop near end of grace. |
| `hmac_revocation_propagation_lag_seconds` | Time from revoke commit until all verifiers block. | Exceeds committed risk threshold. |
| `hmac_replay_rejected_total` | Replays across A/B and regions. | Spikes or nonce store errors. |
| `hmac_key_state_revision_lag` | Verification points lagging on revisions. | Gateways/nodes hold pre-revocation snapshots. |
| `hmac_authorization_denied_total` | Valid HMAC lacking scope. | Unexpected role/scope drift post-provisioning. |

**Never put raw signatures, secrets, or canonical bodies into logs**; log only request ID, route template, policy-approved version/key ID, outcome, revision, and latency. Avoid unbounded `keyId`/`clientId` cardinality in metric labels. Verify all gateways, reverse proxies, CDNs, apps, and APM/tracers apply consistent redaction. Secrets may live briefly in verifier RAM but must never spill into logs or dumps.

Agreed illustrative SLOs: **activation propagation deadline**, **revocation effectiveness window**, **maximum grace**, credential lookup and nonce store availability, and p99 HMAC latency. Never hard-code arbitrary defaults for all systems. A short cache TTL does not equal instant revocation under high security requirements; define the availability trade-offs of a fail-closed revocation gate explicitly.

## 13. Handover Checklist and Project Grading Criteria

### Implementation Checklist

- [ ] Each client/environment has at least two **independent key versions**, with `keyId` signed inside the canonical request.
- [ ] Key B is generated via CSPRNG, stored in a vault/secrets manager, and delivered securely; zero secrets in metadata DB or logs.
- [ ] State machine blocks `PENDING/SUSPENDED/REVOKED/EXPIRED/RETIRED/DESTROYED`; grace and expiry enforce exact boundaries.
- [ ] Cutover transaction updates `A→GRACE` and `B→ACTIVE` consistently; revocations take priority using CAS/revisions.
- [ ] Verifier resolves exact client/key scope; never falls back across keys, algorithms, or canonical versions.
- [ ] Timestamp/nonce and cross-version anti-replay remain active and never skip during outages.
- [ ] Spring Security authentication stays separate from authorization; public headers never forge principals.
- [ ] Gateways, Servlet/WebFlux, caches, and regions share consistent key/revocation policies.
- [ ] Tests prove validly signed requests with a revoked key are rejected; race/cutover, replay, registry outage, and proxy rewrite tests included.
- [ ] Dashboards, alerts, audits, rollback guides, and post-compromise key issuance procedures are documented.

### Rubric (100 Points, Practice Project Only)

| Category | Max Points | Critical Criteria |
|---|---:|---|
| HMAC contract + exact key selection | 20 | Exact canonical request, signed `keyId`/`clientId`, no fallback keys. |
| Lifecycle model and storage | 20 | State/time/revision/ownership, per-version secrets, no raw secrets in DB. |
| Rotation/revocation and concurrency | 20 | Cutover transaction, grace cutoff, non-resurrecting revoke, propagation policy. |
| Replay and authorization | 15 | Shared atomic nonce, timestamp freshness, independent authorization. |
| Realistic testing and fault injection | 15 | Valid HMAC post-revocation fails, races, gateway, lookup outages. |
| Operations, audit, monitoring | 10 | Runbooks, alerts, recovery, zero secret/MAC leakage in logs. |

**Automatic disqualifiers regardless of score:** authenticating with a `REVOKED` key, bypassing HMAC on key lookup failures, verifying with a key other than the specified `keyId`, skipping anti-replay on protected endpoints, or granting permissions from unverified `clientId`.

## 14. Extension Exercises: Rehearsing Both Rotation Types

**Part 1 — Routine rotation:** execute the full A→B scenario at T1 with a 30-minute grace period (lab parameter only). In tests, advance the fake clock across `T1−1 ms`, `T1+1 ms`, and `graceUntil+1 ms`; capture A/B states, authentication outcomes, and legacy traffic volume. Prove the old key stops working via policy rather than waiting on a scheduler tick.

**Part 2 — Emergency compromise:** simulate A compromised at `T1+5 minutes` while A is in `GRACE`. Send a validly signed request using A with a fresh timestamp/nonce and confirm every verifier rejects once revocation takes effect. Try sending a stale `ACTIVE rev9` event to the gateway after `REVOKED rev10` and confirm A does not resurrect. Issue key C, verify the new delivery channel, avoid reusing secret A, and investigate side effects within the exposure window.

**Part 3 — Running behind a proxy:** enable ingress path rewriting or query reordering in the lab. Prove incompatible canonical bytes break signatures; pick one unified contract (client signs ingress raw target, or a pre-specified canonicalization) instead of dropping URI protection. Ensure key rotation never masks canonicalization bugs by testing HMAC across diverse request shapes.

**Self-assessment questions:** if the key cache TTL is 5 minutes yet the revocation SLO requires blocking within seconds, what architectural element must change? If 10 merchants accidentally share one physical secret across 10 `keyId`s, how do the revocation list and investigation scope change? If the Redis nonce store is partitioned between two regions, can replay protection still be considered complete?

**Conclusion:** Completing key rotation is not merely letting the server read two secrets. A safely operable HMAC system requires **key versions with verifiable states and validity windows**, **atomic audited state transitions**, **consistent revocation across every verifier**, and a request pipeline preserving canonicalization, HMAC, timestamp/nonce, gateway trust boundaries, and authorization. Those are the core criteria for signing off this hands-on project.
