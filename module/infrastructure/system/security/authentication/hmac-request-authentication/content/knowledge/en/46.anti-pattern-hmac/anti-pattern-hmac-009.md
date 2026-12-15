# Not Rotating Keys: The Anti-Pattern of Keeping HMAC Shared Secrets Forever

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to sign HTTP requests with HMAC. Both sides agree on a **canonical request** including HTTP method, URI/query, signed headers, and/or body digest. The verifier selects the key, recomputes the HMAC, checks timestamp/nonce against replay, and builds an authenticated identity so **authorization** can decide what the client may do. Gateways/proxies may sit between client and backend, requiring all components to agree on the signed representation.

A particularly dangerous anti-pattern is **not rotating keys**: the system issues a shared secret to a client at onboarding and continues using that same secret for months or years, with no lifecycle, expiration date, replacement plan, or rehearsed revocation procedure.

Example:

```text
T0: Onboard partner A, generate shared secret K0.
T1: Put K0 into client and backend configuration.
T2: Deploy across environments, copy K0 to multiple services.
T3: Staff changes; backups, devices, and scripts accumulate copies of K0.
T4: Potential exposure of K0 is discovered, yet nobody dares change it
    because every client/backend instance depends on the same key.
T5: Continue using K0 to "maintain stability."
```

HMAC-SHA256 can still be **cryptographically valid** at T5. The problem is **excessively long credential lifetime and broad exposure**: anyone holding K0 and knowing the signing contract can create **fresh requests with valid signatures**, not merely replay old ones. Timestamp/nonce replay checks **do not block** someone holding the shared secret from generating fresh nonces and signing new requests.

The **"Not Rotating Keys"** lesson belongs to the **HMAC Anti-patterns** chapter. After this lesson, learners will be able to:

1. Identify the anti-pattern of immutable, overly broad secrets and "fearing rotation due to downtime."
2. Distinguish key rotation, key revocation, client-level revocation, algorithm migration, and authorization.
3. Build a key lifecycle `STAGED → ACTIVE → RETIRING → REVOKED` with effective times, bounded overlap, and safe rollback.
4. Enforce key ID, owner, version, and acceptance policies in the verifier without falling back to trying all secrets.
5. Execute planned rotation and emergency compromise runbooks, verifying propagation across gateways/backends/caches.
6. Write Java, Spring MVC/WebFlux, anti-replay, and multi-instance tests covering both old and new keys.
7. Monitor metrics/audits without leaking secrets, enforce cutoffs, and prove the old key is no longer accepted.

> **There is no fixed rotation cadence universally applicable to all systems.** Frequency is determined by threat model, organizational policy, business sensitivity, automation capability, and credential exposure. Periodic rotation **does not replace** secure secret storage, least privilege, accurate canonicalization, replay protection, TLS, and emergency revocation.

## 2. Why Is Not Rotating Keys an Anti-Pattern?

### 2.1. HMAC Does Not Solve Credential Lifecycles

HMAC relies on a shared secret `K` and message `M`:

\[
\operatorname{MAC}=\operatorname{HMAC}_{K}(M)
\]

For HTTP requests, `M` must be the **exact canonical request bytes**; altering method, path, signed headers, or body changes the signature. However, if an attacker knows `K`, they can compute HMAC for **any message within the scope that key is allowed to sign**.

| What is in place | What it protects | What it cannot protect |
| --- | --- | --- |
| HMAC over canonical request | Detects tampering of signed bytes while secret stays confidential | Attacker holding secret creating new requests |
| TLS | Protects payload in transit within TLS trust model | Secret leaked via repos, backups, client machines, or logs |
| Timestamp | Bounds request age | Holder of secret generating fresh timestamps |
| Atomic nonce store | Blocks nonce reuse within defined scope | Holder of secret generating fresh nonces |
| Key rotation with cutoff | Bounds lifespan a key version is accepted | `ACTIVE` key can still be compromised |
| Key revocation | Blocks suspected leaked key once propagated | Cannot automatically roll back already-executed actions |
| Per-client/tenant authorization | Limits what the client is permitted to do | Cannot prevent secret holder from exercising client's granted permissions |

"HMAC is strong enough so keys never need rotation" is a false conclusion: **a strong primitive does not turn a long-lived secret into an uncompromisable credential**.

### 2.2. Cumulative Exposure Over Time and Copies

Independent leakage paths accumulate over time:

- Keys sitting in application configs, environment variables, deployment files, backups, or snapshots.
- Keys copied across staff, devices, teams, vendors, and environments.
- A debug bug accidentally logging full configs, request headers, or secret references.
- Legacy client SDKs lacking key-reload capability, forcing the old key to stay alive.
- Automation scripts using unowned, uninventoried secrets.
- Operators lacking visibility into which key versions actually carry live traffic.

You cannot infer leak probability purely from key age. Nevertheless, **a long-lived, widely copied secret that cannot be safely replaced** cripples containment when an incident strikes. Rotation is an **operational capability**, not merely a compliance checkbox.

### 2.3. One Key Shared Across Many Clients

```text
Client A  --+
Client B  --+--> same shared secret K_GLOBAL
Client C  --+
```

If clients share `K_GLOBAL`, a secret leak at one client lets an actor impersonate other clients if the registry/protocol lacks true key-owner isolation. Even when HMAC signs `clientId`, **anyone knowing the shared secret can sign another `clientId` value**.

Better design:

```text
Client A -> key-A-v1, key-A-v2
Client B -> key-B-v1, key-B-v2
Client C -> key-C-v1, key-C-v2

keyId -> trusted clientRef/tenantRef/scopes from registry
```

This enables independent per-client rotation/revocation and limits blast radius. **Key ID is not a secret** and alone does not prove an authenticated client.

## 3. Signs a System Has This Anti-Pattern

| Symptom | Hidden problem | Consequence |
| --- | --- | --- |
| Single `hmac.shared-secret` config variable for entire API | No key ID/owner/version | Cannot revoke per client or rotate concurrently |
| Keys hard-coded or committed to Git | Long-term secret exposure | Cannot assume key was never copied |
| All SDKs use same shared secret | No tenant/client isolation | One client leak compromises multiple identities |
| No `keyId` in signed contract | Difficult to pick key version | Temptation to "try each key" |
| No `notBefore`/`acceptUntil` | No validity schedule/cutoff | Old keys accepted indefinitely |
| Rotating by editing secret and restarting all nodes | No overlap/rollout | Mass 401s during staggered deploys |
| On 401, verifier tries all historical secrets | Policy-less fallback | Banned keys can keep working |
| Registry caches `ACTIVE` forever | Missing revocation freshness | DB revocation never reaches data plane |
| Unknown which keys still carry traffic | Missing metrics/audits | Fear of disabling old keys |
| Revoking a key wipes the nonce store | Conflates credential lifecycle and replay | Can open a replay window |
| Disabling HMAC checks at gateway during migration | "Fixing downtime" by failing open | Requests lose protection |

An operational litmus test: **"If we must invalidate client A's shared secret today, how do we make every gateway/verifier stop accepting it and prove it?"** If the answer is "edit an env var, redeploy, and hope," the system needs refactoring.

### 3.1. Flawed Design Example: An Immutable Secret

```java
// Anti-pattern: illustrates the risk, DO NOT use in production.
final class BadHmacVerifier {
    // Takes only a single global key from config at startup;
    // no registry, version, owner, or cutoff.
    private final byte[] sharedSecret;

    BadHmacVerifier(byte[] globalKeyFromConfiguration) {
        this.sharedSecret = globalKeyFromConfiguration.clone();
    }

    boolean accepts(byte[] canonical, byte[] signature) {
        byte[] expected = hmacSha256(
            sharedSecret,
            canonical
        );
        return MessageDigest.isEqual(expected, signature);
    }
}
```

This snippet illustrates the anti-pattern concept, not a standalone compiling Java class. It has no key ID, client owner, key lifecycle, route scope, freshness, nonce, or policy revision. Controlled rotation and distinguishing client credentials are impossible. Adding timestamp/nonce **does not fix the lack of a secret lifecycle**.

## 4. Distinguishing Rotate, Revoke, Disable Client, and Algorithm Change

| Action | Target | Outcome |
| --- | --- | --- |
| **Rotate key** | Key versions of one client/key family | New key gradually takes traffic; old key stays accepted only during bounded overlap |
| **Revoke key** | One key version | That key is rejected, even with a valid MAC |
| **Suspend/disable client** | Entire client identity | All key versions blocked by client-level policy |
| **Change grants** | Authority/tenant/resource permissions | Client still authenticates yet may receive 403 |
| **Algorithm migration** | HMAC-SHA256 → HMAC-SHA512 or new format | Changes primitive/contract with allowlist; does not automatically rotate secrets |
| **Canonicalization migration** | Signed bytes, header set, query normalization | Needs versioning/golden vectors; not synonymous with key replacement |
| **Secret re-issuance** | Issuing a new key upon suspected compromise | Requires revoking old key and auditing secret storage |

**Key rotation does not replace client-level revocation** when the entire identity/host holding secrets has been compromised. Conversely, disabling a client is not the normal way to perform routine secret rotation when continuous service is needed.

### 4.1. Signing Key vs. Verification Keys

- **Preferred signing key:** The key the client SDK chooses to sign new requests.
- **Accepted verification keys:** Keys the server still accepts during migration, with explicit state/time bounds.

At a given moment there can be **one preferred signing key** and **two verifier-accepted keys**. That is valid when overlap is **time-bounded**, never an excuse to keep two keys `ACTIVE` forever.

## 5. Proper Key Lifecycle: States and Invariants

```mermaid
stateDiagram-v2
    [*] --> STAGED: Generate/register new version
    STAGED --> ACTIVE: Approval + effective time
    ACTIVE --> RETIRING: New key becomes preferred
    RETIRING --> REVOKED: acceptUntil reached
    STAGED --> REVOKED: Abort
    ACTIVE --> REVOKED: Emergency compromise
    RETIRING --> REVOKED: Emergency compromise
    REVOKED --> [*]: Metadata retained; material retired by policy
```

| State | Sign new requests? | Verifier accepts? | Meaning |
| --- | --- | --- | --- |
| `STAGED` | Not yet | **No** | Generated/distributed prior to activation |
| `ACTIVE` | **Yes**, if preferred | **Yes**, when key, client, scope, signature, freshness, and nonce pass | Live key |
| `RETIRING` | **Should not** post-cutover | **Conditionally** before `acceptUntil` | Bounded overlap |
| `REVOKED` | **No** | **No**, even with valid MAC | Revoked key |

`RETIRING` is not `REVOKED`. While the verifier still accepts `RETIRING`, anyone holding the old secret can still **sign valid new requests** during the overlap. Thus, overlap is an **intentional risk window** that must stay short, monitored, and strictly terminated on schedule.

### 5.1. Invariants

1. One key ID binds to **exactly one key version/owner** in its namespace; never silently repoint it to a new secret.
2. Key ID, algorithm, and protocol version are bound in **canonical bytes and/or policy**; never fall back to trying other secrets on MAC failure.
3. `STAGED` or `REVOKED` keys never produce a successful `Authentication`.
4. `RETIRING` keys are never accepted at or after `acceptUntil`, even if the signed timestamp precedes cutoff.
5. `SUSPENDED`/`REVOKED` clients cannot authenticate with any key.
6. Keys outside permitted algorithms/routes/tenants/scopes must be rejected even when cryptographically valid.
7. Metadata revision/staleness follows policy; registry/cache errors **never default to ACTIVE**.
8. Never create `Authentication` before key, MAC, freshness, nonce, and client state all pass policy.

### 5.2. Retaining Metadata, Retiring Key Material per Policy

`REVOKED` keys do not necessarily need raw secrets kept indefinitely. However, retain metadata/audits covering owner, activation, cutoff, revocation, and policy revision per retention policy to explain history. Destroying key bytes must coordinate across secret managers, backups, incident forensics, and compliance; never delete audit trails simply because a key was revoked.

## 6. Key ID and Canonical Request: Preventing Rotation from Creating Fallback Paths

### 6.1. Illustrative HTTP Signing Contract

```http
POST /internal/orders?tenant=t1 HTTP/1.1
Content-Type: application/json
X-Hmac-Key-Id: client-a-key-2026-b
X-Hmac-Timestamp: 2026-11-28T08:00:00Z
X-Hmac-Nonce: nonce-lab-1001
X-Hmac-Signature: <hex-hmac-sha256>

{"orderId":"ORD-1001","amount":100}
```

Canonical representation for this **example protocol**:

```text
HMAC-V1
POST
/internal/orders?tenant=t1
content-type:application/json
x-hmac-key-id:client-a-key-2026-b
x-hmac-nonce:nonce-lab-1001
x-hmac-timestamp:2026-11-28T08:00:00Z
<sha256-raw-body-hex>
```

`<sha256-raw-body-hex>` is a placeholder, **not a known signature vector**. When writing tests, lock down raw body bytes, digest, LF/CRLF joining, and expected MAC via an independent oracle.

In this contract, `X-Hmac-Key-Id` sits inside the signed bytes. Swapping the key ID while keeping the signature triggers a MAC mismatch; the registry selects the secret/owner for the sent ID and then verifies the signature.

### 6.2. Wrong: Falling Back to Trying Every Key

```java
// Anti-pattern: extends old-key lifetime, bypasses key-id policy.
for (SecretKey key : allHistoricKeysForClient) {
    if (signatureMatches(key, canonicalBytes, suppliedSignature)) {
        return authenticatedClient;
    }
}
```

Consequences: hard to guarantee `REVOKED` keys are blocked, risks accepting disallowed algorithms/scopes, increases compute and timing differences, blurs key ID binding, and hinders auditing which key version authenticated a request.

Correct design:

```text
parse single keyId + strict format
  → resolve exactly one key version from trusted registry
  → validate key lifecycle, client state, time, scope
  → build canonical bytes for declared supported contract
  → calculate MAC with only selected key
  → constant-time byte comparison
  → validate signed timestamp, atomically reserve nonce
  → create Authentication from trusted metadata
  → authorization separately
```

Never rely **solely** on key ID to identify a client: key ID is an **untrusted selector** prior to MAC verification. Never use client-sent `X-Role`/`X-Tenant` headers to grant authorities even when signed; permissions come from the policy server.

### 6.3. Duplicate Key IDs and Parser Differentials

`X-Hmac-Key-Id`, `X-Hmac-Timestamp`, `X-Hmac-Nonce`, and `X-Hmac-Signature` should enforce a **single-value contract**. Two occurrences or comma-joined `key-a,key-b` off-contract can be interpreted differently by gateways vs. backends. Reject ambiguous requests; never assume `getHeader(...)` returning one string proves no duplicates exist if proxies merge headers.

## 7. Zero-Downtime Planned Rotation

```mermaid
sequenceDiagram
    participant O as Operator/Control plane
    participant R as Key registry
    participant C as Client SDK
    participant V as Gateway/Verifier cluster
    O->>R: Create K2 STAGED, owner/scope/version
    R-->>C: Deliver K2 via secure channel
    O->>R: K2 ACTIVE, K1 RETIRING, revision N
    R-->>V: Propagate revision N, invalidate cache
    C->>C: Select K2 as preferred signing key
    C->>V: Signed request keyId=K2
    V-->>C: Authn PASS if HMAC/freshness/nonce valid
    Note over O,V: Bounded K1 overlap, monitor residual use
    O->>R: K1 REVOKED at acceptUntil
    R-->>V: Propagate revoke + verify applied
    C->>V: Signed request keyId=K1
    V-->>C: Authentication rejected
```

### 7.1. Detailed Runbook

1. **Inventory:** Identify verified `clientRef`, key versions, SDK versions, routes/tenants, deployment regions, secret locations, and owners.
2. **Define policy:** Approved rotation window, `notBefore`/`acceptUntil`, accepted algorithms, key IDs, nonce scope, revocation freshness SLO.
3. **Generate K2:** CSPRNG and secret manager; never use low-entropy secrets or log raw keys in Git/tickets/logs.
4. **Register STAGED:** K2 gets immutable key ID and owner/scope; verifiers still reject K2 signatures prior to activation.
5. **Distribute:** Client receives K2 over a controlled secret-delivery channel; SDK can switch preferred key.
6. **Prepare data plane:** Gateways/backends understand new metadata/contracts and apply corresponding policy revisions.
7. **Activation:** Set K2 `ACTIVE` and K1 `RETIRING` transactionally, with audit and outbox.
8. **Client cutover:** Client signs new requests with K2 and fresh nonces; verify HMAC, replay, principal, permissions, and body end-to-end.
9. **Monitor K1:** Track accepted usage via aggregate/opaque references, locate unmigrated callers; never extend overlap indefinitely.
10. **Revoke K1:** At cutoff, block all K1 requests even with valid MACs; do not wipe client nonce state.
11. **Verify:** Run synthetic signed K1/K2 requests across all gateways/regions/verifiers; check applied revisions and side effects.
12. **Close change:** Record evidence, cleanup/retention, and schedule next rotation.

### 7.2. Bounded Overlap, Never Rescuing Old Keys via Timestamp

An overlap balances K2 distribution time, server/gateway rollouts, in-flight requests, timestamp freshness, clock skew, and the risk that the old key can still sign new requests.

Suppose:

```text
fresh iff now-maxPast <= signedAt <= now+maxFuture
K1 accepted iff now < K1.acceptUntil
```

then every K1 request is blocked as soon as `now >= acceptUntil`, **regardless** of whether `signedAt` is still fresh or signed before cutoff. To let in-flight K1 requests finish reaching the backend, size `acceptUntil` appropriately based on rollout/transport/freshness policy; however, **you cannot distinguish a genuine pre-cutoff signed request from one backdated within the freshness window by an attacker holding K1** using `signedAt` alone. Compromised keys need an emergency cutoff, not a normal overlap.

### 7.3. Reference Timeline

```text
T0: K2 STAGED, not yet accepted
T1: K2 ACTIVE; K1 RETIRING; verifier can accept both
T2: Client A switches preferred signing key to K2
T3: Assess residual K1 traffic and coverage across all clients/regions
T4: K1 REVOKED; verifiers must enforce new policy revision
T5: Prove K1 rejected at all verification points, K2 continues PASSING
```

Seeing zero K1 traffic for a single day does not guarantee every client migrated: offline jobs, sampled jobs, weekly/monthly batches, or low-traffic regions may still use K1. Base cutoff on inventory, acknowledgments, coverage, deadlines, and policy.

## 8. Emergency Rotation on Suspected Secret Compromise

Planned overlap and emergency compromise **must not unconditionally share the same runbook**.

### 8.1. Indicators Requiring Emergency Response

- Secret appears in a public repo, bug report, or unprotected artifact.
- Machine, CI runner, or secret store holding K1 is compromised.
- Valid HMAC requests originate from unusual routes/client contexts.
- Key was shared with personnel/vendors who no longer hold authorization.
- Client/tenant exhibits fraudulent behavior requiring disabling the whole identity rather than rotating one key.

Keeping K1 `RETIRING` to "avoid 401s" lets anyone holding K1 keep signing fresh valid requests during the overlap. Decide per threat model; you may need to **revoke K1 immediately**, temporarily block endpoints, degrade features, or suspend the entire client, accepting controlled availability impact.

### 8.2. Emergency Runbook

```mermaid
flowchart TD
    A["Signal of K1 leak/compromise"] --> B["Verify key owner, scopes, severity"]
    B --> C{"Only K1 or full client identity compromised?"}
    C -- "Key only" --> D["Emergency revoke K1"]
    C -- "Client identity" --> E["Suspend/revoke entire client"]
    D --> F["Commit revision + audit/outbox"]
    E --> F
    F --> G["Propagate + barrier/fail closed"]
    G --> H["Test all gateways/verifiers/regions"]
    H --> I{"Old credential still accepted?"}
    I -- "Yes/uncertain" --> J["Isolate node/route, escalate"]
    J --> H
    I -- "No" --> K["Issue new K2/identity post-investigation"]
    K --> L["Forensics, business impact, regression"]
```

1. **Triage:** Identify key ID, verified `clientRef`, scopes, and incident window—never infer identity from unauthenticated headers.
2. **Contain:** Revoke at source of truth, enforce gateway/route controls while propagation settles.
3. **Propagate:** Refresh/invalidate caches, check applied revisions at all acceptance points; stale nodes must fail closed or be drained of traffic.
4. **Verify:** Send test-only K1-signed requests against authorized verification points; assert zero `Authentication` creation and zero side effects.
5. **Recover:** Issue new keys once credential storage/identity is deemed safe; fix the leak root cause.
6. **Investigate:** Reconcile audits, replay attempts, and transactions; assess in-flight jobs/compensation.
7. **Close:** Record approvals/break-glass audits, regression tests, and alerts.

### 8.3. Rotation Does Not Roll Back Executed Transactions

A K1-signed request accepted prior to revocation may have already enqueued a job or committed a transaction. Subsequent revocation **does not erase business effects**. If you must guarantee zero commits post-revocation, enforce **credential epoch fencing** or re-check client/key state at commit/job-execution time. A one-shot security filter alone does not provide this guarantee.

## 9. Registry, Secret Store, and Propagation

### 9.1. Minimum Key Metadata

```text
HmacKeyVersion:
  keyId                unique within namespace
  clientRef            immutable owner
  tenantRef            if policy is tenant-scoped
  secretReference      secret manager ref; never log raw secret
  lifecycleState       STAGED | ACTIVE | RETIRING | REVOKED
  notBefore            trusted instant
  acceptUntil          trusted instant / null per state
  allowedAlgorithms    allowlist
  allowedProtocols     canonicalization versions
  allowedRoutes        scopes
  keyPolicyRevision    monotonically increasing revision
  createdAt / activatedAt / revokedAt
  revokeReasonCode

Client:
  clientRef
  state                ACTIVE | SUSPENDED | REVOKED
  clientPolicyRevision
  credentialEpoch      if fencing is required
```

An `ACTIVE` key is not automatically accepted: the client may be revoked, route/algorithm forbidden, or timestamp/nonce invalid. Never create an ambiguous `isValid` boolean replacing full policy checks.

### 9.2. Atomic State Transitions and Auditing

```text
BEGIN TRANSACTION
  lock/check client + key-family revision
  validate approval and K2 STAGED
  set K2 ACTIVE, effectiveAt = trustedNow
  set K1 RETIRING, acceptUntil = approvedCutoff
  increment policyRevision
  append audit event + transactional outbox
COMMIT
```

Use command idempotency keys, optimistic locking/CAS, or database constraints to prevent two operators from activating conflicting keys simultaneously. Publishers can deliver events at-least-once; consumers must deduplicate by event ID/revision. Never publish messages before DB commit and assume both stay consistent.

### 9.3. Stale Caches, Event Reordering, and Refresh Races

```text
T1: Verifier loads K1 ACTIVE revision=20
T2: Registry commits K1 REVOKED revision=21
T3: Verifier receives invalidate rev=21
T4: Load from T1 finishes, writes stale ACTIVE rev=20 into cache
T5: New request uses stale ACTIVE rev=20
```

`cache.invalidate(keyId)` at T3 is insufficient. Maintain a `highestSeenRevision` watermark so older snapshots never overwrite newer ones; use atomic cache replacement, bounded freshness, event deduplication/ordering, and policy barriers or authoritative revocation checks where strictness demands.

**Local watermarks cannot detect revisions a node has never received.** Pub/sub or TTLs do not automatically ensure instantaneous revocation. On registry/event outages, define an explicit staleness budget; past the budget, fail closed.

### 9.4. Secret Delivery Differs from Metadata Broadcast

Key ID/state/revision metadata can be distributed to many verifiers; **shared secret bytes** require a separate path:

- Authenticated, encrypted, permission-scoped secret manager/HSM/delivery channel.
- Delivered strictly to the rightful client identity and authorized verifiers.
- Never transmit secrets via event buses/audits/logs/metrics.
- Never commit K2 into config repos/tickets.
- Confirm client receipt without forcing clients to echo the secret back over insecure channels.

If using a remote MAC service/HSM instead of loading keys into app memory, test latency/failure semantics and avoid creating bypasses when the service is unavailable.

## 10. Java: Enforcing Key State Against a Trusted Clock

### 10.1. Immutable Models for Policy and Unit Testing

Java 17+ example:

```java
import java.time.Instant;
import java.util.Set;

enum KeyState {
    STAGED, ACTIVE, RETIRING, REVOKED
}

enum ClientState {
    ACTIVE, SUSPENDED, REVOKED
}

record HmacKeyMetadata(
    String keyId,
    String trustedClientRef,
    KeyState state,
    Instant notBefore,
    Instant acceptUntil,
    Set<String> allowedAlgorithms,
    Set<String> allowedRoutes,
    long policyRevision
) {}

record HmacClientMetadata(
    String clientRef,
    ClientState state,
    long policyRevision
) {}
```

These records contain **metadata only**, no key material. Secrets are retrieved from a **secret provider** via trusted key references when policy permits. Request-supplied `keyId` is a candidate selector, not an authenticated identity.

### 10.2. Key Acceptance Policy Does More Than Ask "Does MAC Match?"

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import org.springframework.security.authentication.BadCredentialsException;

final class HmacKeyAcceptancePolicy {
    private final Clock clock;

    HmacKeyAcceptancePolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    void requireAllowed(
        HmacKeyMetadata key,
        HmacClientMetadata client,
        String algorithm,
        String trustedRouteId
    ) {
        if (key == null || client == null ||
            key.trustedClientRef() == null ||
            !key.trustedClientRef().equals(client.clientRef()) ||
            client.state() != ClientState.ACTIVE) {
            throw invalidCredentials();
        }

        Instant now = clock.instant();
        if (key.state() != KeyState.ACTIVE &&
            key.state() != KeyState.RETIRING) {
            throw invalidCredentials();
        }

        if (key.notBefore() == null ||
            now.isBefore(key.notBefore())) {
            throw invalidCredentials();
        }

        // RETIRING must have a cutoff; ACTIVE may have a separate expiry.
        if (key.state() == KeyState.RETIRING &&
            key.acceptUntil() == null) {
            throw invalidCredentials();
        }
        if (key.acceptUntil() != null &&
            !now.isBefore(key.acceptUntil())) {
            throw invalidCredentials();
        }

        if (key.allowedAlgorithms() == null ||
            key.allowedRoutes() == null ||
            !key.allowedAlgorithms().contains(algorithm) ||
            !key.allowedRoutes().contains(trustedRouteId)) {
            throw invalidCredentials();
        }
    }

    private BadCredentialsException invalidCredentials() {
        // Public response never leaks whether key exists or is revoked.
        return new BadCredentialsException(
            "Invalid HMAC credentials"
        );
    }
}
```

**Points to note:** `now` is an injected **server clock**. Even if the signed timestamp sits inside the freshness window, a `REVOKED` key or one past `acceptUntil` is rejected. `notBefore` is checked against verification time; if the contract also forbids `signedAt` before activation, define and test that rule **explicitly**.

In production, the repository must supply a **sufficiently fresh snapshot** per revocation freshness guarantees. This code alone does not detect a stale `ACTIVE` snapshot. You must still validate metadata, key-owner mappings, policy revisions, client/tenant/route scopes, algorithms, and canonicalization versions. Also consider races where a key is revoked **between** reading the snapshot and creating `Authentication`; guarantees stricter than bounded staleness require authoritative checks/barriers or fencing.

### 10.3. JUnit 5: Before, At, and After Cutoff

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;

class HmacKeyAcceptancePolicyTest {
    private static final Instant NOW =
        Instant.parse("2026-11-28T08:00:00Z");
    private final HmacKeyAcceptancePolicy policy =
        new HmacKeyAcceptancePolicy(
            Clock.fixed(NOW, ZoneOffset.UTC)
        );

    private HmacKeyMetadata key(KeyState state, Instant cutoff) {
        return new HmacKeyMetadata(
            "client-a-key-v2", "client-a",
            state,
            NOW.minusSeconds(3600),
            cutoff,
            Set.of("HS256"),
            Set.of("POST_INTERNAL_ORDERS"),
            7L
        );
    }

    private HmacClientMetadata client(ClientState state) {
        return new HmacClientMetadata("client-a", state, 5L);
    }

    private void verify(
        HmacKeyMetadata key,
        HmacClientMetadata client
    ) {
        policy.requireAllowed(
            key, client, "HS256", "POST_INTERNAL_ORDERS"
        );
    }

    @Test
    void activeKeyCanBeAcceptedWithValidClientAndScope() {
        assertDoesNotThrow(() ->
            verify(key(KeyState.ACTIVE, null),
                   client(ClientState.ACTIVE)));
    }

    @Test
    void retiringKeyIsAcceptedOnlyBeforeCutoff() {
        assertDoesNotThrow(() ->
            verify(key(KeyState.RETIRING, NOW.plusSeconds(1)),
                   client(ClientState.ACTIVE)));

        assertThrows(BadCredentialsException.class, () ->
            verify(key(KeyState.RETIRING, NOW),
                   client(ClientState.ACTIVE)));

        assertThrows(BadCredentialsException.class, () ->
            verify(key(KeyState.RETIRING, NOW.minusSeconds(1)),
                   client(ClientState.ACTIVE)));
    }

    @Test
    void revokedAndStagedKeysAreRejected() {
        for (KeyState state : Set.of(
                KeyState.REVOKED, KeyState.STAGED)) {
            assertThrows(BadCredentialsException.class, () ->
                verify(key(state, null),
                       client(ClientState.ACTIVE)));
        }
    }

    @Test
    void revokedClientWinsOverActiveKey() {
        assertThrows(BadCredentialsException.class, () ->
            verify(key(KeyState.ACTIVE, null),
                   client(ClientState.REVOKED)));
    }

    @Test
    void wrongAlgorithmOrRouteIsRejected() {
        assertThrows(BadCredentialsException.class, () ->
            policy.requireAllowed(
                key(KeyState.ACTIVE, null),
                client(ClientState.ACTIVE),
                "HS512",
                "POST_INTERNAL_ORDERS"
            ));

        assertThrows(BadCredentialsException.class, () ->
            policy.requireAllowed(
                key(KeyState.ACTIVE, null),
                client(ClientState.ACTIVE),
                "HS256",
                "DELETE_INTERNAL_ORDERS"
            ));
    }
}
```

These tests verify only **the policy class**. They do not verify HMAC primitives, key registry freshness, canonical builders, timestamps, nonces, or Spring Security filters; those layers require separate tests.

## 11. HMAC Verifier Must Select Exactly One Key Version

### 11.1. Reference Verification Order

```mermaid
flowchart TD
    A["Request enters protected route"] --> B["Parse: single key ID, signature, timestamp, nonce"]
    B --> C["Lookup exact single key candidate"]
    C --> D["Load sufficiently fresh trusted key/client policy"]
    D --> E{"Key ACTIVE/RETIRING unexpired, client ACTIVE, scope matches?"}
    E -- "No" --> X["Reject authn 401 per contract"]
    E -- "Registry unavailable" --> Y["Fail closed 5xx / dependency error"]
    E -- "Yes" --> F["Canonical bytes + HMAC with that key's secret"]
    F --> G{"MAC valid, format/length valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Signed timestamp freshness"]
    H --> I{"Fresh?"}
    I -- "No" --> X
    I -- "Yes" --> J["Atomic reserve nonce by verified client"]
    J --> K{"Reserved?"}
    K -- "Replay" --> X
    K -- "Store error" --> Y
    K -- "Yes" --> L["Authentication from trusted metadata"]
    L --> M{"Authorization grants route/tenant/resource?"}
    M -- "No" --> N["403 Forbidden"]
    M -- "Yes" --> O["Business handler"]
```

### 11.2. Service Pseudocode

```java
// Services/DTOs are project-defined contracts.
ParsedSignedRequest signed = parser.parseStrict(request);
HmacKeyMetadata key = keyRegistry
    .resolveExactlyOneKey(signed.keyId());
HmacClientMetadata client = clientRegistry
    .requireFreshFor(key.trustedClientRef());

keyAcceptancePolicy.requireAllowed(
    key, client, signed.algorithm(), routePolicy.routeId()
);

byte[] canonical = canonicalBuilder.buildForVersion(
    signed.protocolVersion(), request, signed.signedFields()
);
byte[] computed = hmacService.macWithSelectedKey(
    key.keyId(), signed.algorithm(), canonical
);
byte[] supplied = signatureDecoder.decodeStrictly(
    signed.signature(), signed.algorithm()
);
if (!MessageDigest.isEqual(computed, supplied)) {
    throw invalidCredentials();
}

freshnessValidator.requireFresh(signed.timestamp());
nonceStore.reserveAtomicallyOrReject(
    client.clientRef(), signed.nonce()
);
return principalFactory.authenticationFromRegistry(client, key);
```

This is **pseudocode**, not a built-in Spring API. Secrets come from the secret provider; checking key state before MAC saves work on banned credentials while ensuring public errors never leak key state. Some format checks can run early, yet **never reserve a client's nonce before a valid MAC** if that lets forged requests consume a legitimate client's nonces.

`MessageDigest.isEqual` compares MAC bytes instead of an early-exit custom loop; it does not make the entire verifier constant-time. Never log computed MACs, supplied signatures, or secrets.

### 11.3. Race When a Key Is Revoked Mid-Flight

Suppose the verifier reads K1 `ACTIVE` at T1, revocation commits at T2, and `Authentication` is created at T3. A single metadata read at T1 cannot guarantee "no new authn decision after T2." Explicitly declare your model:

- **Bounded staleness:** some nodes may remain stale within an allowed bound; monitor and fail closed past the freshness budget.
- **Strong revocation barrier:** prevent stale nodes from serving traffic until confirming the new revision; use authoritative checks/barriers/fencing accordingly.
- **No further business mutation:** enforce fencing/state re-checks at commit or job-execution time, not solely in the authn filter.

Never claim "instant revocation" if relying solely on Redis pub/sub, local TTLs, or asynchronous event queues.

## 12. Spring MVC and WebFlux: Rotation Must Not Bypass the Security Chain

### 12.1. Spring MVC with Custom Authentication Filter

A `OncePerRequestFilter`/`AuthenticationFilter` can invoke the HMAC service and populate `Authentication` in `SecurityContext`. During rotation, verify:

- `SecurityFilterChain` protects routes/methods even when requests **omit signatures**.
- Valid-MAC `ACTIVE` K2 creates a principal from K2's **trusted owner**.
- `RETIRING` K1 past cutoff creates no principal and the controller never runs.
- Unknown/REVOKED key IDs never fall back to old secrets.
- Context is built **per request**; never cache `Authentication` by key ID.
- HTTP authn errors are handled properly at the filter/entry point, distinguishing 401, 403, and dependency 5xx.
- Bodies read for hashing are replayed to handlers using exact raw bytes, within size bounds.

Example `MockMvc` test (helpers implemented by the test project):

```java
@Test
void oldKeyRejectedAfterCutoffNewKeyStillWorks() throws Exception {
    // Test Clock fixed past K1.acceptUntil.
    SignedFixture oldSigned = fixtures.validSignedOrder(
        "client-a-key-v1", "nonce-old-001"
    );
    SignedFixture newSigned = fixtures.validSignedOrder(
        "client-a-key-v2", "nonce-new-001"
    );

    mockMvc.perform(oldSigned.toMockMvcRequest())
        .andExpect(status().isUnauthorized());

    mockMvc.perform(newSigned.toMockMvcRequest())
        .andExpect(status().isCreated());

    assertThat(orderRepository.countForRequest(
        oldSigned.requestId())).isZero();
}
```

This is a **contract-test fragment**, not standalone compiling code: `fixtures`, `SignedFixture`, `toMockMvcRequest`, `orderRepository`, and the test registry/clock are project-supplied. Ensure both K1 and K2 carry **valid MACs under their own test secrets and fresh nonces**; if the K1 fixture had a bad MAC, a 401 would not prove the cutoff works. Assert the internal reason `KEY_NOT_ACCEPTED` via a redacted test hook.

### 12.2. Key Rotation Is Not Authorization

A `REVOKED` client/key must fail **authentication**. Never build a principal and rely on `hasAuthority` to block routes: `permitAll` endpoints or other business APIs could accidentally accept the revoked principal.

Conversely, a valid K2 client lacking `ORDER_CREATE` receives **403 Forbidden**; that is an authorization denial, not a rotation error. Authorities come from server policy, not client-signed `X-Role` headers.

### 12.3. WebFlux: Never Block and Never Cache Principals by Key

In WebFlux:

- `SecurityWebFilterChain` and `ReactiveSecurityContextHolder` carry security context; never use `ThreadLocal` `SecurityContextHolder` for reactive principals.
- Registry, secret provider, and nonce reservation should be non-blocking or offloaded off the Netty event loop.
- Never call `block()` or `subscribe()` to try multiple keys/algorithms.
- `Flux<DataBuffer>` can be read-once; verifiers reading raw bodies must buffer/replay with bounds and proper release.
- Never create `Authentication` before key state, MAC, freshness, and nonce all pass.

```java
// Pseudocode: helpers are reactive application services.
return reactiveKeyVerifier.resolveAndVerifySelectedKey(exchange)
    .flatMap(verified -> reactiveClientPolicy
        .requireActiveAndFresh(verified.trustedClientRef())
        .thenReturn(verified))
    .flatMap(verified -> reactiveReplayGuard
        .verifyFreshAndReserve(verified)
        .thenReturn(verified))
    .flatMap(verified ->
        chain.filter(verified.replayableExchange())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    verified.authentication()
                )
            )
    );
```

`resolveAndVerifySelectedKey(...)` must choose **exactly one key version** and verify MAC with that key. `reactiveReplayGuard` reserves the nonce only after a valid MAC. The snippet only illustrates ordering; failure/cancellation handling must follow the real application's semantics.

## 13. Gateway/Proxy: Rotating in the Registry Alone Is Not Enough

### 13.1. Inventory Every Verification Point

```text
Public client
   ↓
API Gateway (verifies HMAC or forwards)
   ↓
Ingress/Reverse Proxy
   ↓
Spring MVC/WebFlux verifier
   ↓
Authorization + business
```

If **the gateway verifies HMAC** and the backend trusts identity assertions, you must also rotate/revoke **the gateway verification policy**. Updating the backend key registry will not stop a gateway using a stale K1 cache from minting `X-Verified-Client` headers trusted by the backend.

If **the backend verifies**, the gateway must preserve method, path/query, signed headers, and body representation per contract. Never fix mismatches by omitting path/body from signatures or trying old secrets.

### 13.2. HTTP/2 and Rewrites

| Change | Risk | Test |
| --- | --- | --- |
| Rewrite `/public/orders` → `/internal/orders` | Client signs external path, backend sees internal path | Specify signed target and trusted rewrite mapping |
| HTTP/2 lowercase header names | Canonical names diverge | Normalize per protocol contract |
| Query sorting/percent re-encoding | Raw URI bytes differ | KAT/real proxy with duplicate params |
| `Content-Type` adds charset | Signed value changes | Preserve or normalize per version |
| Body decompression/JSON re-serialization | Raw body digest changes | Verify before transform or use explicit contract |
| Gateway caches key registry | `REVOKED` key remains `ACTIVE` at edge | Applied revision, cache freshness/barrier |
| Dual verify edge+backend | Same nonce reserved twice | Single nonce-consumption point or hop-specific contracts |
| Caller sends `X-Verified-Client` | Backend trusts forged identity | Strip/overwrite, authenticate gateway via mTLS/policy |

HTTP/1.1 and HTTP/2 need not share identical wire framing; what must stay consistent is the **canonical representation** at the verification point.

### 13.3. "New Key Works on One Node" Is Not Completion

A successful rollout must verify:

- Gateways A/B and backends in regions 1/2 all know K2 at activation.
- Post-revocation, **every authentication point in scope** rejects K1.
- Stale/offline nodes stop serving outside guarantees or fail closed.
- Direct-to-backend routes cannot bypass gateway policy.
- Telemetry reports **applied revisions**, not merely published revisions.

## 14. Anti-Replay Across Key Versions and Business Retries

### 14.1. Nonce Scope by Verified Client

```text
Request 1: client A + key K1 + nonce N + MAC1
Request 2: client A + key K2 + nonce N + MAC2
```

The two MACs differ despite the repeated nonce. If the nonce store scopes by `(keyId, nonce)` while the threat model requires **one nonce per client**, the second request may be accepted unintentionally.

Under a client-scoped policy:

```text
nonceKey = opaqueEncode(trustedClientRef, nonce)
```

with atomic reserve-if-absent-with-expiry inside a **shared consistency domain** across all key versions/protocols/backend instances. If deliberately scoping per key/algorithm, justify the risk and maintain separate idempotency—never let scope changes happen accidentally due to rotation.

### 14.2. Timestamp Window and TTL

Suppose:

\[
\text{now}-\text{maxPast}\leq\text{signedAt}\leq\text{now}+\text{maxFuture}
\]

A nonce reserved when `signedAt` is near the future edge can remain fresh for **maxPast + maxFuture**. TTL must cover the full time the request remains acceptable, plus a margin for clock/transport policy. Records must not expire while signed requests are still fresh.

Rotation **must never** clear old nonce namespaces, split stores across K1/K2 contrary to policy, let bad MACs reserve nonces, or skip replay checks because the backend currently accepts two keys.

### 14.3. Gateway Retries Are No Reason to Drop Anti-Replay

```mermaid
sequenceDiagram
    participant C as Client
    participant V as Verifier
    participant S as Nonce store
    participant B as Business
    C->>V: Signed POST K1, nonce N
    V->>S: Reserve (client,N)
    S-->>V: CREATED
    V->>B: Business transaction
    B-->>V: Committed
    Note over C,V: Response lost in transit
    C->>V: Retry exact signed POST, nonce N
    V->>S: Reserve (client,N)
    S-->>V: ALREADY_EXISTS
    V-->>C: Replay rejected
```

This is the **correct** anti-replay behavior. To retry a logical operation, the client builds a **new** request with a fresh timestamp/nonce/signature carrying an `Idempotency-Key` bound into signing/policy; business idempotency ensures zero second side effects.

Never delete nonce reservations after 403/500 to "let the client retry": the request credential was consumed regardless of business outcome.

## 15. Failure Semantics and Safe Rollback

### 15.1. Classify Before "Rescuing Requests"

| Scenario | Authentication/Authorization | Example HTTP |
| --- | --- | --- |
| Unknown key ID | Authn fail | 401 |
| K1 `STAGED` or `REVOKED` | Authn fail | 401 |
| K1 `RETIRING` past `acceptUntil` | Authn fail | 401 |
| Client `REVOKED` even if K2 `ACTIVE` | Authn fail | 401 |
| Right K2 yet MAC/canonical mismatch | Authn fail | 401 |
| Expired timestamp/nonce replay | Authn fail | 401 |
| Registry/nonce store unavailable | Insufficient auth evidence; fail closed | 503/5xx |
| Valid K2, authenticated, missing `ORDER_CREATE` | Authz denied | 403 |
| Valid K2, authorized | Authn+authz success | Business response |

Never let SDKs fall back automatically to K1 on 401 because the failure may stem from client `REVOKED`, nonce replay, or bad signature. Key selection must follow an **explicit pre-verification migration policy**, never "try until the server accepts."

### 15.2. Code Rollback Must Never Un-Revoke

Suppose K1 was revoked due to compromise and K2 is `ACTIVE`. Rolling back backend code may leave the older build **unable to understand K2**. Never "restore service" by re-enabling compromised K1:

- Deploy verifiers supporting K2 **before** clients switch preferred signing keys.
- Ensure rollback builds still honor new revocation/policies, or prepare an alternative migration plan.
- If unable to serve safely, fail closed/degrade functionality in a controlled way.
- Audit all policy acceptance changes and run security regression tests.

Never treat rising HTTP 200s after re-enabling K1 as success.

### 15.3. Public Responses Must Not Reveal Key State

Callers do not need to see "this key exists yet is revoked," version lists, or expected MACs. Authn failure responses use generic messages; permission-scoped internal telemetry records reason codes like `KEY_NOT_ACCEPTED`/`CLIENT_REVOKED` for investigation.

## 16. Monitoring: Knowing When It Is Safe to Shut Off the Old Key

| Illustrative metric | Purpose | Label note |
| --- | --- | --- |
| `hmac_verification_total{key_state,outcome,reason}` | Accepted/rejected by lifecycle | State/reason are enums |
| `hmac_rotation_old_key_use_total{route_id,region}` | Residual K1 traffic | Never attach raw key ID |
| `hmac_key_policy_revision_applied{component,region}` | Which revision node/gateway enforces | Applied revision |
| `hmac_key_policy_refresh_age_seconds` | Metadata snapshot age | Detect staleness |
| `hmac_key_registry_errors_total` | Key lookup unavailable | Separate 5xx/fail-closed |
| `hmac_nonce_replay_total` | Replays during overlap | Never log nonces |
| `hmac_signature_invalid_total{route_id}` | Canonical/signature errors | Compare gateway/cutover |
| `hmac_authz_denied_total{route_id}` | Authn passes yet lacks permission | Never merge with 401 |
| `hmac_rotation_audit_outbox_lag_seconds` | Audit/event propagation lag | Track evidence |

Metric names are **examples**, not Micrometer defaults. Never put raw key IDs, client IDs, nonces, signatures, full URLs/queries, or request IDs into high-cardinality Prometheus labels. Audit storage may hold opaque key references under access controls and retention.

### 16.1. Key Signals

1. **K1 still succeeds past cutoff:** security bug—inspect stale gateway/verifier caches and direct-to-backend bypasses.
2. **K2 rejections spike post-rollout:** inspect key delivery, policy revisions, proxy signed target, MAC format, and timestamp/nonce rather than assuming crypto bugs.
3. **Zero K1 traffic observed yet low coverage:** insufficient proof—check offline/seasonal jobs, sampling, and alternative routes.

### 16.2. Audit Event Schema

```json
{
  "eventType": "HMAC_KEY_ROTATION_TRANSITION",
  "eventVersion": 1,
  "clientRef": "opaque-client-a",
  "keyRef": "opaque-key-a1",
  "fromState": "ACTIVE",
  "toState": "RETIRING",
  "policyRevision": 35,
  "effectiveAt": "2026-11-28T08:00:00Z",
  "acceptUntil": "2026-11-28T09:00:00Z",
  "actorRef": "opaque-operator",
  "approvalRef": "opaque-approval",
  "changeTicket": "CHG-EXAMPLE-451"
}
```

The illustrative schema **excludes** shared secrets, key bytes, signatures, nonces, and raw canonical requests. Audits should be recorded alongside state transitions via transactional outbox or equivalent guarantees, with idempotent consumers, revision ordering, and retention.

## 17. Practical Tests Must Prove K1 Is Blocked

### 17.1. Test Fixtures

```text
Client A (tenant A):
  K1 RETIRING; acceptUntil = T
  K2 ACTIVE; notBefore <= T
Client B (tenant B):
  KB ACTIVE

2 backend verifier processes + 1 gateway
shared atomic nonce store
key registry with revisions/caching
Clock.fixed in unit/integration
test secrets and dummy business fixtures
```

**Both K1 and K2 must carry valid signatures** using their own test secrets. If K1 gets 401 due to a bad MAC or expired timestamp, cutoff is not proven; verify the internal reason via a redacted spy/test hook.

### 17.2. 32-Scenario Test Matrix

| ID | Test case | Expected |
| --- | --- | --- |
| ROT-01 | K1 `ACTIVE`, valid signed request | Authn PASSES pre-rotation |
| ROT-02 | K2 `STAGED`, valid MAC | Rejected prior to activation |
| ROT-03 | K2 `ACTIVE`, valid MAC, fresh, unused nonce | Authn PASSES |
| ROT-04 | K1 `RETIRING`, `now < acceptUntil` | PASSES per overlap policy |
| ROT-05 | K1 `RETIRING`, `now = acceptUntil` | Rejected right at boundary |
| ROT-06 | K1 `RETIRING`, `now > acceptUntil` | Rejected |
| ROT-07 | K1 `REVOKED`, valid MAC | Rejected due to key state |
| ROT-08 | K2 `ACTIVE` yet client `REVOKED` | Rejected due to client state |
| ROT-09 | K1 revoked yet legacy algorithm/contract tried | Rejected, no downgrade |
| ROT-10 | Key ID K2 yet signed with secret K1 | Rejected MAC mismatch |
| ROT-11 | Unknown key ID with dummy MAC | Rejected, does not try all secrets |
| ROT-12 | Duplicate `X-Hmac-Key-Id` | Ambiguity rejected |
| ROT-13 | Signed method/path/query altered, keeping MAC | Rejected per canonical contract |
| ROT-14 | Raw JSON body altered, keeping MAC | Rejected when signing raw body |
| ROT-15 | Signed timestamp/nonce altered, keeping MAC | Rejected |
| ROT-16 | K1 just revoked, verifier cache holds stale `ACTIVE` | Rejected per revocation guarantee/fail closed |
| ROT-17 | Event revision N-1 arrives after N | Does not overwrite newer snapshot |
| ROT-18 | `ACTIVE` cache load finishes after `REVOKED` invalidation | Never accepts stale snapshot |
| ROT-19 | Gateway self-verifies K1 yet backend registry revoked | No path accepts K1 |
| ROT-20 | Gateway rewrites signed URI/headers/body | Follows contract; never skips checks |
| ROT-21 | Client A uses same nonce N with K1 then K2 | Duplicate nonce rejected if client-scoped |
| ROT-22 | Signed K2 request sent twice | Second call blocked as replay |
| ROT-23 | Two instances concurrently reserve nonce N | At most one succeeds |
| ROT-24 | Nonce store timeout | Fail closed, no `Authentication` created |
| ROT-25 | Key registry/secret provider unavailable | Fail closed, no default secret |
| ROT-26 | Key `ACTIVE` yet algorithm/route disallowed | Rejected despite valid MAC |
| ROT-27 | Key `ACTIVE`, valid HMAC, missing authority | **403** instead of rotation error |
| ROT-28 | Signed POST K1 committed, gateway retries | Zero duplicate side effects |
| ROT-29 | K1 revoked while business job running | Follows in-flight/fencing guarantee |
| ROT-30 | Client B remains `ACTIVE` after A rotates | B unaffected |
| ROT-31 | K1 `REVOKED` then backend code rolled back | Never re-enables banned key |
| ROT-32 | Logs/metrics with sentinel secret/signature | Zero sensitive data leaked |

For genuine multi-instance testing, run at least **two processes/containers with separate caches** sharing the key registry/nonce store per consistency contract. Two objects sharing one in-memory map inside one JVM **do not** prove distributed revocation/replay.

### 17.3. Spring MVC and WebFlux Tests

With `MockMvc` wired to the real `SecurityFilterChain` or `WebTestClient` wired to the real `SecurityWebFilterChain`:

1. Send valid K1-signed request before T: PASSES during overlap.
2. Freeze `Clock` at T: K1 rejected **despite valid MAC** and fresh nonce.
3. Send valid K2 after T: PASSES, verified principal/authorities from registry.
4. Valid Client B continues working.
5. K2-signed request targeting tenant B resource when client A lacks permission: **403/404** per authz policy.
6. Vary HTTP/1.1–HTTP/2, path rewrites, duplicate headers, and raw bodies through gateway tests.

Never use `@WithMockUser` as proof of key rotation because it injects `Authentication` directly, bypassing the HMAC verifier.

## 18. Broken Ways People Try to "Fix" the Anti-Pattern

### 18.1. Changing One Environment Variable and Rolling Restarting Everything

Changing the server first triggers 401s for old clients; changing clients first triggers 401s against old servers. Without key versions/overlap/effective times, zero-downtime is nearly impossible. Use a key registry and activation/cutoffs.

### 18.2. K1 and K2 Sharing the Same Secret Bytes

Renaming does not reduce compromise risk. MACs differ if key ID is signed, yet anyone knowing the old secret **still knows the new secret**. True rotation generates **independent new key material**.

### 18.3. Leaving K1 `RETIRING` Forever

This merely renames the anti-pattern. Require mandatory `acceptUntil`, verifier enforcement, metrics, and an actual end date.

### 18.4. Treating Key ID as `Authentication`

Key ID is an unverified selector; build the principal only after MAC, freshness/nonce, and policy. Signed `X-Role: ADMIN` never lets clients grant themselves authorities.

### 18.5. Falling Back to a Shared Secret on Registry Errors

Dangerous fail-open: every client could acquire a principal from one default key or bypass policy. Dependency errors must fail closed, mapped to 5xx per contract.

### 18.6. Treating Cache TTL as Instant Revocation

A key `REVOKED` in DB can remain `ACTIVE` in caches; pub/sub also suffers lost events and races. Only advertise guarantees you have tested, backed by revisions/freshness/barriers and stale-node handling.

### 18.7. Clearing Nonces During Rotation

Deleting nonces still inside the freshness window allows replays to be accepted. Rotation and anti-replay retention must remain independent.

### 18.8. Letting Timestamp "Rescue" a Revoked Key

A K1 request with `signedAt` prior to cutoff **must not automatically pass** after `REVOKED`; an attacker holding the secret can backdate within the freshness window.

### 18.9. Checking Only 401/200

401s can stem from canonical mismatches, clock skew, or replay. Verify internal reasons, policy revisions, positive/negative signed fixtures, and business side effects.

### 18.10. Only Changing the Algorithm

HMAC-SHA256→HMAC-SHA512 is an algorithm migration; it **does not resolve a leaked key** or overly broad sharing. Anyone holding the old secret can compute MACs under the new algorithm if key bytes are reused.

## 19. Modernizing a Legacy System That Never Rotates Keys

### 19.1. Do Not Swap All Secrets at Once Without Foundation

1. **Assess risk:** if compromise evidence exists, switch immediately to the emergency runbook.
2. **Inventory:** clients, secrets, SDKs, routes, gateways, environments, and copy locations.
3. **Define versioned contract:** key ID, canonical binding, timestamp/nonce, strict parser, and legacy scope.
4. **Build key registry/secret provider:** owner/scope, lifecycle, effective times, revisions, and audit/outbox.
5. **Deploy verifier first:** bound legacy support with a deadline alongside policy-governed new key versions.
6. **Issue independent K2 per client:** never reuse global secret bytes; secure delivery.
7. **Canary:** K2-signed requests through gateway/backend checking crypto, replay, authz, and side effects.
8. **Cohort rollout:** track residual legacy traffic, policy revisions, and false rejections.
9. **Cutoff/revoke legacy:** shut off old keys and legacy mode on schedule, with zero permanent fallback.
10. **Sustain capability:** automate inventory, approvals, delivery, activation, monitoring, auditing, and drills.

If the legacy format does not sign the key ID, **you cannot merely add an unsigned key ID header outside canonical bytes and claim credentials are key-ID-bound**. You may need a new canonicalization version with a signed key ID while isolating legacy mode via dedicated route/client policies for an approved window.

### 19.2. Gates

| Gate | Condition before proceeding |
| --- | --- |
| G0 — Baseline | Known clients/routes/key copies; golden vectors, current authn/authz |
| G1 — Registry | Owner/version/state/effective times, audit/outbox, fail-closed tested |
| G2 — Verifier | Scoped legacy K1, K2 supported; no fallback/duplicate handling |
| G3 — Canary | K2 crypto + freshness/nonce + authz PASS through real gateway |
| G4 — Distributed | Cache revisions, revoke freshness, nonce atomicity, rollback plan |
| G5 — K1 cutoff | K1 rejected at all verification points, K2 PASSES, zero secret logging |
| G6 — Sustain | Owners, schedules, alerts, emergency revocation drills |

Expand rollouts only when **security invariants** hold, not merely when HTTP 200 rates rise. A candidate accepting `REVOKED` keys is a security regression regardless of low error rates.

## 20. Checklist to Avoid the "Not Rotating Keys" Anti-Pattern

1. **Per-client keys:** no global shared secrets spanning tenants.
2. **High-entropy secrets:** CSPRNG, secret manager, and secure delivery.
3. **Explicit key ID/version:** immutable owner/tenant/scope, key ID bound in signed contract.
4. **Lifecycle with cutoff:** `STAGED`, `ACTIVE`, `RETIRING` with `acceptUntil`, `REVOKED`.
5. **No key-byte reuse:** K2 is fresh material, not an alias for K1.
6. **Planned rotation runbook:** delivery, activation, canary, overlap, cutoff, verification.
7. **Emergency revoke runbook:** never keep compromised K1 alive for uptime.
8. **No fallback:** select strictly one key/algorithm/version; signature mismatch rejects.
9. **Fresh caches:** policy revisions, load-invalidation race prevention, stale nodes fail closed.
10. **Client-level state:** client revocation overrides all key versions.
11. **Accurate canonical requests:** method, URI/query, signed headers/body, encoding, proxy transforms.
12. **Cross-key anti-replay:** signed timestamp/nonce, atomic shared store, sufficient TTL, client nonce scope per policy.
13. **Separate authorization:** HMAC/keys only authenticate; tenant/resource permissions checked separately.
14. **Test K1 and K2:** before/after cutoff, `STAGED`/`REVOKED`, client `REVOKED`.
15. **Test all gateways/instances:** HTTP versions, stale caches, regions, and direct routes.
16. **Independent KATs:** RFC/golden canonical fixtures separating crypto from policy bugs.
17. **Discreet observability:** key state usage, applied revisions, 401/403/5xx, never log keys/nonces/MACs.
18. **Auditing:** actor, approval, reason, old/new revisions, effective times, verification.
19. **Rollback without downgrading:** never re-enable compromised keys or banned protocols.
20. **Rotation as a routine capability:** owners, automation, drills, and deadlines.

**Key takeaway:** **Not rotating keys** turns HMAC shared secrets into a long-lived liability. Even when HMAC signatures are computed properly, anyone holding the secret can generate valid new requests until the credential is genuinely revoked. The fix is neither "renaming keys" nor "trying old keys to avoid downtime," but designing **key versions with clear owners, lifecycles, and cutoffs**, delivering new secrets securely, verifying propagation across all gateways/verifiers, preserving timestamp/nonce and authorization, and maintaining emergency runbooks and tests proving old keys are blocked. A system only truly escapes this anti-pattern when **replacing and revoking shared secrets is a routine, verified, and safely repeatable operation**, rather than a manual step everyone fears touching.
