# Revoking a Client in HMAC Authentication: Operational Runbook, Effectiveness, and Verification

## 1. Context: Why Revoking a Client Differs From Rotating a Single Key

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a system authenticates HTTP requests using **HMAC and shared secrets**. The client sends a key identifier, timestamp, nonce, signature, and business fields. The server selects the candidate key, constructs a **canonical request** from method, URI/query, headers, and/or body digest per the signing contract, verifies the HMAC, and guards against replay. Once authentication succeeds, the system must still enforce **authorization** for route, tenant, resource, and action.

In real operations, a system must sometimes **revoke API access for an entire client**: a partner terminates a contract, a service account is compromised, an application loses a device storing secrets, anomalous transactions are detected, or a client deliberately violates policy. This action is not necessarily synonymous with revoking just one HMAC key.

For example, an internal client `payment-agent-A` has three keys:

```text
Client: payment-agent-A
  key-A1  RETIRING  (still in overlap)
  key-A2  ACTIVE
  key-A3  STAGED    (not yet used)
```

If an operator only revokes `key-A2`, the client might still sign with `key-A1` in `RETIRING`, or wait for `key-A3` to be activated. If the goal is to **prevent client A from producing any new authenticated requests**, a **client-level constraint** must be enforced across **all key versions, protocol versions, gateway instances, and routes** involved.

This lesson belongs to the **Operations** chapter, directly addressing **"Revoking a client."** After this lesson, you will be able to:

1. Distinguish client revocation from key revocation, secret rotation, permission removal, and endpoint disabling.
2. Define source of truth, state machine, revision, effective time, and enforcement scope of a revocation decision.
3. Execute planned or emergency revocation runbooks with approvals, auditing, and enforcement verification.
4. Design Spring MVC/WebFlux verification paths checking client status so caches/proxies/gateways cannot create bypasses.
5. Understand the limits of TTLs, pub/sub invalidation, and requests already authenticated before revocation takes effect.
6. Test multiple key versions, concurrent requests, key rotation, anti-replay, disconnects, and recovery.
7. Design metrics/alerts, 401/403/5xx error handling, and post-incident verification evidence.

> This lesson uses **illustrative** states and APIs. Field names, metrics, and timing guarantees must be validated by your organization against security policies, control-plane/data-plane architecture, and the actual HTTP HMAC contract. Never equate a database update command with "instant global revocation" without verifying all enforcement points.

## 2. Terminology and Boundaries of Revocation

### 2.1. Client, Key, Credential, and Authority

| Entity | Meaning | When Revoked |
|---|---|---|
| **Client / service principal** | Application or partner identity managed by the registry | None of the credentials belonging to that identity may produce new authenticated sessions per policy |
| **HMAC key version** | A shared secret and metadata with `keyId`, lifecycle, effective times | One key becomes unusable; other keys of the client might remain valid |
| **Credential binding** | Trusted registry relationship `key → client/tenant/scope` | Cuts off one specific credential path; does not automatically disable other clients |
| **Authority/grant** | Operational permission, e.g., `ORDER_CREATE` or tenant scope | Client may still authenticate via HMAC yet receive **403** on the removed action |
| **Algorithm/protocol policy** | Allowed canonical request versions and HMAC algorithms | Client may hold a valid key but cannot use a banned version/algorithm |
| **Authentication result** | Verification outcome of **a single request** | Not a permanent login session; never cache `Authentication` by key ID |
| **Already-launched business job** | Work created after a previously authenticated request | Does not auto-cancel simply because the client was later revoked; requires separate controls |

A request with a **cryptographically valid HMAC MAC** can still be rejected because the client is disabled, the key is revoked, the timestamp expired, the nonce was used, or permissions are insufficient. **Crypto correctness ≠ credential acceptance ≠ authorization**.

### 2.2. Frequently Confused Actions

| Action | Scope | When Used |
|---|---|---|
| `REVOKE_KEY(keyId)` | One key version | Specific secret exposed; replacement needed while client continues via another key |
| `ROTATE_KEY(clientId)` | Add new key, move old key through `RETIRING` to `REVOKED` | Routine secret replacement, migration with overlap |
| `DISABLE_CLIENT(clientRef)` | Entire client identity and all associated keys | Contract termination, client-level compromise, or severe policy breach |
| `SUSPEND_CLIENT(clientRef)` | Temporary lock across entire client per procedure | Investigation, potentially restorable upon approval |
| `REMOVE_AUTHORITY(clientRef, grant)` | One permission or tenant scope | Client still authenticates but loses that specific action |
| `DISABLE_ROUTE/INTEGRATION` | Route or connection channel | Temporary risk mitigation during system incidents |

**The focus of this lesson is client-level revocation.** Once deciding to revoke a client, all candidate keys must be blocked **by trusted client status**, not merely by a manually gathered list of a few `keyId` values.

### 2.3. Two Types of Revocation to Distinguish in Runbooks

**Planned revocation:** Ending access upon contract termination or migrating to a new service account. Scheduled, communicated, and checked against dependent workloads.

**Emergency revocation:** Discovering a leaked shared secret, anomalous behavior, or compromised principal. Prioritize **blocking the credential immediately per published guarantees**, isolating write paths, and preserving audits; do not wait for the client to reply to an email before acting.

## 3. Security Invariants When a Client Is Revoked

A sound revocation policy must state explicitly **what is strictly forbidden after the effective time**:

1. New requests signed with any key version of the revoked client **must not produce a successful `Authentication`**.
2. No fallback paths to old keys, old algorithms, or old canonicalization versions may bypass client-level status.
3. Gateways and backends must never grant identity from an externally self-declared caller header.
4. Failures loading client status must never default to `ACTIVE`.
5. The replay store must not be wiped unconditionally to "help" a revoked client retry.
6. Old permissions/grants must not be auto-restored if the client is later re-provisioned access.
7. Other clients must not be impacted simply for sharing a key ID name in another namespace or sharing an IP/NAT.
8. Audit trails capture who decided, when, reason/ticket ID, and which components enforced it.

### 3.1. State Precisely What "Revocation Effective" Means

There are at least three distinct commitment levels:

| Level | Precise Meaning | Required Implementation |
|---|---|---|
| **Control-plane committed** | Registry wrote `REVOKED` status and new revision | Atomic transaction, audit/outbox |
| **No new authentication decision** | Verifiers within commitment scope reject the client after a barrier/point | Strong revocation freshness, propagation/ack, or authoritative check |
| **No further business mutation** | In-flight commands also cannot commit changes past the point | Fencing/transaction checks/job cancellation at the business layer |

Simply updating a `status` column in a database achieves only **control-plane committed**. Even when verifiers reject all new requests, a previously authenticated request may still be executing in a controller, consumer queue, or asynchronous job. **Client revocation does not automatically terminate running tasks.**

To meet stricter guarantees, you may use a **client epoch/revision fencing token** and re-check status at data-mutation boundaries (commit, outbox enqueue, payment execution), or isolate related tenants/workloads. That is a dedicated architectural decision requiring testing—not something automatically granted by adding a `REVOKED` flag.

### 3.2. Do Not Conflate Status Codes With 401/403

- `REVOKED` client: credential **not accepted** for new requests, typically **401** per the HMAC contract.
- `ACTIVE` client with valid MAC/freshness/nonce but lacking endpoint/resource permissions: **403**.
- Registry or revocation freshness service cannot return a reliable answer: **fail closed**, typically **503/5xx**, rather than silently granting an `Authentication`.

Public responses may intentionally avoid distinguishing "unknown key" from "revoked client" to prevent key/client enumeration; internal reason codes must remain distinct for investigation.

## 4. Designing the Source of Truth and Client Lifecycle

### 4.1. Illustrative State Model

```mermaid
stateDiagram-v2
    [*] --> PENDING: Client registration
    PENDING --> ACTIVE: Approval + key issuance
    ACTIVE --> SUSPENDED: Investigation/pause
    SUSPENDED --> ACTIVE: Controlled restoration approval
    ACTIVE --> REVOKED: Permanent revocation
    SUSPENDED --> REVOKED: Investigation conclusion
    REVOKED --> [*]: Archive records/audits per retention
```

In this lesson:

- `PENDING`: not yet allowed to create authenticated requests.
- `ACTIVE`: eligible to authenticate **only if** key, MAC, timestamp, nonce, scope, and policy are all valid.
- `SUSPENDED`: temporarily denied authentication; can be restored per procedure.
- `REVOKED`: permanently denied authentication; **never reverts automatically to ACTIVE** via a simple "undo."

A `REVOKED` client typically requires **creating a new identity/credential** via re-onboarding, re-granting least-privilege permissions, and linking to the old client for audit. If organizational policy permits un-revoking, treat it as a sensitive administrative action equivalent to onboarding—requiring approval, a new revision, and re-verification of secrets/grants, not an automatic inverse of revoke.

### 4.2. Client Registry and Key Registry Must Link via Trusted Data

Minimum data model:

```text
ClientRecord:
  internalClientRef      (opaque, immutable)
  tenantRef              (if applicable)
  lifecycleState         (PENDING/ACTIVE/SUSPENDED/REVOKED)
  lifecycleRevision      (monotonically increasing)
  stateEffectiveAt       (trusted time)
  revokedAt              (if applicable)
  revokedReasonCode      (internal enum)
  credentialEpoch        (changes on disable/re-onboard)
  policyRevision         (source-of-truth revision)

KeyRecord:
  keyId                  (selector, unique within defined scope)
  internalClientRef      (owner from registry)
  keyState               (STAGED/ACTIVE/RETIRING/REVOKED)
  notBefore/acceptUntil
  allowedProtocolVersion
  allowedAlgorithm
  secretRef              (never log raw secret)
  keyPolicyRevision
```

**`ClientRecord` is the final lock across the entire identity.** Even if a `KeyRecord` appears `ACTIVE` due to caching, the verifier must reject the request once the corresponding `ClientRecord` is `REVOKED` under the system's consistency guarantees.

Never identify a client from a caller-supplied `X-Client-Id`, IP address, User-Agent, or self-declared key ID. Derive `internalClientRef` from the trusted key→client mapping and bind it with a **valid MAC** before constructing a principal.

### 4.3. Revision, Effective Time, and Epoch Have Distinct Roles

| Field | Function | Cannot Replace |
|---|---|---|
| `lifecycleRevision` | Orders client state transitions | Freshness from authoritative source if a node disconnects |
| `stateEffectiveAt` | Policy effective time per trusted clock | Acknowledgment that all verifiers applied it |
| `policyRevision` | Identifies distributed policy snapshot | Data consistency absent propagation guarantees |
| `credentialEpoch` | Fences older sessions/credentials/workloads | Per-request MAC and nonce checks |
| `revokedAt` | Revocation timestamp trail | Guarantee of zero remaining business side effects |

Revisions should increment monotonically at the source of truth, with rules for handling out-of-order events. Never use **client-sent** timestamps to evaluate revocation effectiveness; signed HTTP request timestamps serve freshness only.

## 5. Where Should the HMAC Decision Flow Check Client Status?

```mermaid
flowchart TD
    A["HTTP request reaches protected route"] --> B["Validate key ID, signature, signed fields"]
    B --> C["Resolve key metadata via registry/cache"]
    C --> D{"Candidate key exists and state eligible?"}
    D -- "No" --> X["Reject authentication"]
    D -- "Yes" --> E["Canonical request + verify HMAC bytes"]
    E --> F{"MAC valid?"}
    F -- "No" --> X
    F -- "Yes" --> G["Resolve trusted client ref via key mapping"]
    G --> H["Check client ACTIVE + revocation freshness"]
    H --> I{"ACTIVE and sufficiently fresh?"}
    I -- "No / REVOKED" --> X
    I -- "Unknown due to outage" --> Y["Fail closed / dependency error"]
    I -- "Yes" --> J["Check timestamp and atomic nonce"]
    J --> K{"Fresh and not replayed?"}
    K -- "No" --> X
    K -- "Yes" --> L["Build Authentication from registry"]
    L --> M{"Authority/tenant/resource?"}
    M -- "No" --> N["403 Forbidden"]
    M -- "Yes" --> O["Controller/service"]
```

This is a **reference ordering**, not the only valid one. A system may check client state earlier than MAC to save CPU on revoked clients, provided it **does not authenticate the client from key ID** and does not leak sensitive state in responses. Regardless of order, the invariant is: **before deciding authentication succeeded, evidence of valid key, MAC, timestamp, nonce, and client state must all satisfy policy**.

### 5.1. "Found Key" Does Not Mean "Allowed Client"

Example:

```text
key resolver:       FOUND key-A2
key lifecycle:      ACTIVE
HMAC comparison:    MATCH
client lifecycle:   REVOKED
decision:           REJECT AUTHENTICATION
```

Never build an `Authentication` with old authorities expecting the authorization layer to block every endpoint. Client revocation is a **credential acceptance gate**, not simply removing one permission.

### 5.2. Never Cache Authentication by Key ID

Every HMAC HTTP request must verify **that exact request's** signature, freshness, and nonce. Caching `keyId → Authentication` or `clientId → SecurityContext` lets requests without a valid MAC inherit an authenticated identity. When metadata is cached for performance, client status must still meet the revocation freshness policy.

### 5.3. In-Flight Requests After Revocation

If request R finishes HMAC verification at T1, the operator commits revocation at T2, and the controller writes data at T3, **checking client status solely at T1** does not stop the side effect at T3. The system must explicitly specify:

- Are requests authenticated prior to revocation allowed to finish?
- For high-risk operations, are `credentialEpoch` or client state re-checked **inside the transaction**?
- Are queued async jobs tagged with `clientRef`/epoch and checked before execution?
- Who is authorized to cancel in-flight jobs, and are idempotency/compensation preserved?

Never promise "all requests halt instantaneously" when relying solely on an authn filter in front of controllers.

## 6. Planned Revocation Workflow (Planned Offboarding)

Planned revocation fits scenarios where a partner ends cooperation, an application is replaced, or a service account is decommissioned.

### 6.1. Preparation and Impact Assessment

1. **Identify `clientRef` from the registry**; never use client-supplied key IDs as the administrative source of identity.
2. Audit environments, tenants, all key versions, protocol versions, gateways/regions, and workloads using the credential.
3. List affected endpoints/permissions, scheduled jobs, webhooks/queues/outboxes, and post-lock data retention obligations.
4. Confirm requester, approver, change ticket ID, and effective time.
5. Notify the client owner per policy and prepare a migration plan to a new client if needed.
6. Prepare a **positive control** (another `ACTIVE` client) and a **negative control** (the client being revoked) using **test identities/fixtures**, never production secrets on personal machines.
7. Identify the supported propagation SLO/guarantee—for instance, "achieves `no new authn decision` within the approved window"—without inventing arbitrary numbers.

### 6.2. Execution via Controlled Administrative Command

A control-plane action should look like:

```text
Request:
  targetClientRef = internal-client-opaque-ref
  requestedAction = REVOKE_CLIENT
  reasonCode      = CONTRACT_TERMINATED
  changeTicket    = CHG-EXAMPLE-1042
  requestedBy     = authenticated-operator
  approvedBy      = authorized-approver
  idempotencyKey  = opaque-command-id
  expectedRevision= 17

Atomic state transition:
  require current state/revision match policy
  state = REVOKED
  lifecycleRevision = 18
  revokedAt = trusted-server-time
  append audit/outbox event for revision 18
```

This is an **operational contract pattern**, not a ready-made endpoint or script. The operation must be protected by administrative identity, authorization, and appropriate approvals. **Never expose a public API where holding only the suspected compromised client's HMAC key allows revoking or un-revoking clients arbitrarily.**

### 6.3. Distribution and Effectiveness Verification

After the transaction commits:

- Publish the event/revision using a transactional outbox or equivalent mechanism to prevent "DB update succeeded, event lost."
- Invalidate metadata/client-state caches at every verifier and gateway responsible for HMAC checks.
- Check heartbeats, revisions, refresh ages, and health of active traffic-serving instances.
- Run synthetic probes across **every affected route/region/algorithm profile** using test keys belonging to a client built specifically for testing.
- Confirm the revoked client can no longer establish authentication while other clients remain unaffected.
- Monitor rejected requests, key lookup errors, nonce-store health, and any in-flight tasks requiring handling.
- Save evidence/audit and close the change ticket only after published acceptance criteria pass.

Never treat "event published" or "`cache.invalidate()` returned true on one node" as proof the entire cluster has blocked the client.

## 7. Emergency Revocation on Suspected Client/Secret Compromise

Emergency revocation prioritizes cutting off an attacker's ability to keep signing requests while preserving forensic evidence.

### 7.1. Decision-Level Runbook

```mermaid
flowchart TD
    A["Detect compromise or misuse"] --> B["Verify clientRef, scope, severity"]
    B --> C["Select emergency revoke / suspend"]
    C --> D["Authorization + approval/break-glass audit"]
    D --> E["Commit REVOKED/SUSPENDED + revision + outbox"]
    E --> F["Propagation + revoke freshness barrier"]
    F --> G["Verify all verifiers/gateways/regions"]
    G --> H{"No new authn? In-flight handled?"}
    H -- "Not yet" --> I["Isolate traffic/routes and escalate"]
    I --> G
    H -- "Met" --> J["Investigate, assess data impact, notify & report"]
    J --> K["Re-onboard with new identity/key/grants if approved"]
```

1. **Triage:** use audits/registry to determine exact client identity, key versions, and routes used; never trust self-declared headers in suspicious requests.
2. **Containment:** when confidence requirements are high, lock at the source of truth first and immediately apply supplemental blocks at gateway/route/service via an audited break-glass procedure.
3. **Commit:** record state, revision, timestamp, and actor in one transaction. Outbox event follows commit.
4. **Propagation:** push updated policy to all data-plane instances; ensure unknown/stale status fails closed per policy.
5. **Verification:** test from actual traffic-ingress paths; never endlessly replay requests carrying suspected compromised production secrets as a "test."
6. **In-flight work:** halt/re-verify queued jobs, pending payments/transfers; evaluate fencing tokens and business-appropriate rollback/compensation.
7. **Forensics:** preserve audits, abuse indicators, key rotation timelines, and potentially affected transactions.
8. **Recovery:** create new client/keys/grants only after root-cause review, securing secret environments, and formal approval. Do not just rename a key in the registry and reopen the old client.

### 7.2. Do Not "Rotate Keys First" When the Goal Is Locking the Whole Client

Key rotation with overlap intentionally keeps the old key valid for a period. When a client identity is compromised, overlap preserves the attacker's signing capability. Client-level revocation must **override key-level state**; rotate keys only as part of a recovery plan with a safe new identity and secret.

### 7.3. When the Revocation Service Suffers an Outage

Never default clients to `ACTIVE` because the source of truth or cache is unavailable. Options depend on system guarantees:

- **Mandatory authoritative check:** unable to read sufficiently fresh state → block authentication/fail closed and return an appropriate dependency error.
- **Bounded offline policy:** allow snapshots within an approved freshness budget; once exceeded → fail closed.
- **Route isolation:** for sensitive write endpoints, pause ingress until client state is certain.

No TTL, cache, or pub/sub inherently guarantees "instant revocation," especially under network partitions. Emergency procedures must account for real architectural limits rather than making assumptions.

## 8. Revocation Synchronization: Control Plane, Data Plane, and Cache

### 8.1. The Stale Client Metadata Problem

A client is revoked in the registry while a node still caches `ACTIVE`:

```mermaid
sequenceDiagram
    participant O as Operator
    participant R as Client registry
    participant E as Policy event bus
    participant V as Verifier cache
    participant C as HTTP client
    C->>V: Signed request 1
    V->>R: Load client ACTIVE rev=21
    R-->>V: ACTIVE rev=21
    O->>R: Revoke client, commit rev=22
    R-->>E: Outbox/publish rev=22
    Note over V: Until rev 22 arrives/applies, cache stays ACTIVE
    C->>V: Signed request 2
    Note over V: Reading cached ACTIVE does not prove client is still active
    E-->>V: Invalidate/apply rev=22
    V-->>V: REVOKED rev=22
```

If a verifier relies solely on `expireAfterWrite(30s)`, a stale window can last nearly 30 seconds or longer during store/event failures. **TTL is not equivalent to a revocation guarantee.**

### 8.2. Synchronization Strategies and Their Limits

| Strategy | Advantage | What Must Be Controlled |
|---|---|---|
| No client-state caching; authoritative check per request | Latest state per store consistency | Latency/dependency cost; high load and outages |
| Short-TTL local cache | Fast, reduced registry dependency | Staleness up to TTL; fails strict emergency revocation SLAs |
| Pub/sub invalidation | Usually propagates quickly | Lost/delayed/out-of-order events, offline nodes, cache-load races |
| Revision watermark + reject stale snapshots | Blocks data older than **already known** revision | Disconnected nodes cannot learn of newer revisions |
| Barrier/ack across all verifiers in scope | Stronger guarantee once completed | Must handle un-acked nodes, ingress bypass, partitions, rolling deploys |
| Strongly consistent revocation/fencing check | Tightest guarantees for authn/mutation decisions | Availability/latency tradeoffs, explicit transaction design needed |

Never declare "blocked across all instances" based on acks from some nodes while the load balancer still routes traffic to unsynchronized nodes. Disconnected or un-acked nodes must be pulled from traffic by the control plane or forced to **fail closed** per policy.

### 8.3. Race Condition: "Load Before, Invalidate During, Stale Load Overwrites"

```text
T1: Verifier starts loading ClientRecord revision=41 (ACTIVE)
T2: Registry commits REVOKED revision=42
T3: Verifier receives revision=42 event and evicts cache
T4: Load from T1 finishes; writes ACTIVE revision=41 into cache
T5: New request reads ACTIVE revision=41
```

A simple `cache.invalidate(clientRef)` at T3 cannot stop this race. Combine:

1. Monotonically increasing watermark (`highestKnownRevision`) checking `loadedRevision >= requiredRevision`.
2. Never store or use snapshots lower than the watermark.
3. Coalesced loads with concurrency-safe ordering/invalidation.
4. Separate `revoked client tombstone` with strict expiry policies if needed, without treating local tombstones as permanent truth.
5. When current watermark cannot be determined within strict-guarantee scopes → fail closed or fall back to an authoritative check.

**A local watermark cannot detect a revocation event the node never received.** Strict commitments require a trusted revocation state source and mechanisms preventing stale nodes from serving traffic.

### 8.4. Multiple Regions and Independent Gateways

If gateway A verifies HMAC itself while backend B trusts identity assertions from the gateway, revoking only at the backend is insufficient while gateway A caches `ACTIVE`. Maintain:

- A complete inventory of points that **authenticate** or **accept asserted authentication**.
- Revision/epoch mapping per component, region, and environment.
- Gateway → backend protection via mTLS/network policy and validated metadata; strip Internet-originated `X-Verified-Client` headers.
- Verification that direct backend access cannot bypass gateway authn.
- Distinction between config-distribution acks and verifiers actually running the new revision.

## 9. Java/Spring: Client-State Gate Model in the Verifier

The snippets below are **design illustrations** using Spring Security 6, not complete production code ready for copy-pasting without adding repositories, cryptography, error mapping, monitoring, and security review.

### 9.1. Metadata and Query Contracts

```java
import java.time.Instant;
import java.util.Optional;

enum ClientState {
    PENDING, ACTIVE, SUSPENDED, REVOKED
}

record ClientSnapshot(
    String internalClientRef,
    ClientState state,
    long lifecycleRevision,
    long credentialEpoch,
    Instant stateEffectiveAt
) {}

record HmacKeySnapshot(
    String keyId,
    String internalClientRef,
    boolean keyIsAcceptable,
    long keyRevision
) {}

interface HmacKeyRegistry {
    Optional<HmacKeySnapshot> findCandidateById(String keyId);
}

interface ClientStateRepository {
    // Must enforce revocation freshness/consistency contract.
    // Throw exception on infrastructure failure; never return ACTIVE by default.
    ClientSnapshot requireFreshSnapshot(String internalClientRef);
}
```

`keyId` is untrusted input; validate format and length limits **before lookup**. `HmacKeySnapshot` omits the secret to avoid conflating metadata with key material. Key material comes from a separately authorized secret provider; never expose it in `toString()`, audits, exception messages, or metrics.

### 9.2. Checking Client Status Only From Trusted Registry

```java
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.AuthenticationServiceException;

final class ClientAcceptancePolicy {
    private final ClientStateRepository repository;

    ClientAcceptancePolicy(ClientStateRepository repository) {
        this.repository = repository;
    }

    ClientSnapshot requireAcceptable(String trustedClientRef) {
        final ClientSnapshot client;
        try {
            client = repository.requireFreshSnapshot(trustedClientRef);
        } catch (RuntimeException dependencyFailure) {
            // Never return ACTIVE/permitAll when registry fails.
            throw new AuthenticationServiceException(
                "Client state could not be verified",
                dependencyFailure
            );
        }

        if (client == null ||
            !trustedClientRef.equals(client.internalClientRef()) ||
            client.state() != ClientState.ACTIVE) {
            // Public responses may use a generic message to prevent enumeration.
            throw new BadCredentialsException("Invalid HMAC credentials");
        }
        return client;
    }
}
```

`requireFreshSnapshot(...)` is a **security-critical contract**: if the data source is not sufficiently fresh per the guarantee, it must error rather than return a stale `ACTIVE` snapshot. `ClientAcceptancePolicy` verifies `clientRef` and `ACTIVE`, yet **cannot detect cache staleness itself** if the repository feeds it an outdated snapshot.

### 9.3. Integrating Into the HMAC Verification Sequence

```java
// Domain service pseudocode; methods defined by the application.
ParsedHmacRequest parsed = parser.parseAndValidate(request);
HmacKeySnapshot key = keyRegistry
    .findCandidateById(parsed.keyId())
    .orElseThrow(() -> invalidCredentials());

keyPolicy.requireAcceptable(key, parsed);
byte[] canonicalBytes = canonicalizer.build(parsed, request);
byte[] expectedMac = secretProvider.signForVerification(
    key, canonicalBytes
);
if (!constantTimeMacComparator.matches(
    expectedMac, parsed.signatureBytes())) {
    throw invalidCredentials();
}

// Only trusted clientRef from the key registry is used here.
ClientSnapshot client = clientAcceptancePolicy
    .requireAcceptable(key.internalClientRef());

freshnessPolicy.requireFresh(parsed.signedTimestamp());
nonceStore.reserveAtomicallyOrReject(
    client.internalClientRef(), parsed.nonce()
);

Authentication authentication =
    principalFactory.createFromTrustedMetadata(client, key);
return authentication; // Authorization handled afterward.
```

This illustrates verifying **MAC before creating the principal**. If checking client status earlier to save HMAC CPU when a client is already revoked, continue guarding against timing/key enumeration and never treat `keyId` as authenticated identity. Regardless of ordering, the core rule is: **never build an `Authentication` if the client is not `ACTIVE` or lacks freshness**, even when the key is `ACTIVE` or the MAC matches.

When revocation commits **between** `requireAcceptable` and `return authentication`, enforcing "no new authn after commit" demands stronger decision/linearization mechanisms than a single cache read; for strict guarantees, use authoritative decisions/barriers or token/epoch fencing by design.

### 9.4. State-Update Service With Revisions and Outbox

The control plane should update client state and audit/outbox **in the same transaction**. Architectural example:

```java
// Control-plane pseudocode, not copy-pasteable JPA code.
@Transactional
public RevocationReceipt revokeClient(RevokeCommand cmd) {
    // Authorization/approval checked at admin ingress API and here.
    // idempotencyKey is bound to actor+target+action.
    ClientEntity client = clients.lockByInternalRef(cmd.clientRef());
    requireExpectedRevision(client, cmd.expectedRevision());
    requireApproval(cmd.actor(), cmd.approvalReference());

    if (client.isRevoked()) {
        return receipts.forExistingRevocation(client, cmd);
    }

    long nextRevision = revisions.nextForClient(client.ref());
    client.markRevoked(serverClock.instant(), nextRevision);
    clients.save(client);

    auditOutbox.append(RevocationEvent.of(
        client.ref(), nextRevision, "CLIENT_REVOKED",
        cmd.reasonCode(), cmd.actor(), cmd.changeTicket()
    ));
    return receipts.created(client.ref(), nextRevision);
}
```

This uses placeholder interfaces to illustrate transactions. Production code must consistently resolve the order of **idempotency check vs optimistic-lock revision**: a retry with the same idempotency key should return the prior receipt, while a new command with a stale `expectedRevision` must yield a conflict rather than overwriting. `@Transactional` guarantees atomicity only when the database and outbox share the same transaction manager and participate in the transaction; publishing directly to an external event bus inside the transaction **does not** provide this guarantee.

Never log the entire `RevokeCommand` object if it contains sensitive references or admin tokens; audits should keep only approved fields.

## 10. Spring MVC: SecurityFilterChain and Error Handling

### 10.1. HMAC Authentication and Authorization Are Two Separate Stages

In Spring MVC/Spring Security, a custom `OncePerRequestFilter` or `AuthenticationFilter` can invoke the domain verifier, obtain an `Authentication`, and store it in `SecurityContext` for the request. Next, `AuthorizationFilter` and method/service security enforce route/resource authorities.

Illustrative configuration:

```java
@Bean
SecurityFilterChain hmacChain(
    HttpSecurity http,
    HmacAuthenticationFilter hmacFilter,
    AuthenticationEntryPoint hmacEntryPoint,
    AccessDeniedHandler accessDeniedHandler
) throws Exception {
    http.securityMatcher("/internal/**")
        .csrf(csrf -> csrf.disable()) // Only in reviewed stateless APIs.
        .sessionManagement(sm -> sm.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS
        ))
        .exceptionHandling(ex -> ex
            .authenticationEntryPoint(hmacEntryPoint)
            .accessDeniedHandler(accessDeniedHandler)
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/internal/orders/**")
                .hasAuthority("ORDER_READ")
            .requestMatchers(HttpMethod.POST, "/internal/orders")
                .hasAuthority("ORDER_CREATE")
            .anyRequest().denyAll()
        )
        .addFilterBefore(
            hmacFilter, UsernamePasswordAuthenticationFilter.class
        );
    return http.build();
}
```

`csrf.disable()` is purely illustrative for a stateless HMAC API analyzed for CSRF; never copy it blindly into cookie/session applications. Imports and bean implementations are omitted for brevity. Ensure matcher/chain ordering protects **requests missing HMAC headers too**, not only requests carrying signature headers.

### 10.2. Watch Out for Exceptions From Custom Authentication Filters

An authentication filter executing **before** `ExceptionTranslationFilter` cannot simply throw `BadCredentialsException` and assume the downstream `ExceptionTranslationFilter` will catch it. The filter must handle `AuthenticationException` per the Spring Security filter pattern used, or **invoke `AuthenticationEntryPoint` directly** and halt the filter chain.

```java
// Pseudocode inside a custom authentication filter.
final Authentication verified;
try {
    verified = hmacVerifier.authenticate(request);
} catch (AuthenticationException authFailure) {
    SecurityContextHolder.clearContext();
    if (!response.isCommitted()) {
        entryPoint.commence(request, response, authFailure);
    }
    return; // Stop here; do not invoke downstream filters/handlers.
}

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(verified);
SecurityContextHolder.setContext(context);
try {
    filterChain.doFilter(request, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

This is a **flow illustration**, not a complete `doFilterInternal` implementation: catch `AuthenticationException` solely from the **authentication step** before running downstream; exceptions thrown by subsequent filters/handlers must never be misclassified as "invalid HMAC credentials." Ensure `AuthenticationServiceException` maps to a different status from credential errors if the contract specifies `5xx`. In real applications, prefer filters/handlers with semantics supported by Spring Security, properly managing `SecurityContext` lifecycle and error handlers per application config.

When a client is `REVOKED`, the verifier **does not** create an `Authentication`. When a client is `ACTIVE` but lacks permissions, authentication succeeds and `AccessDeniedHandler` returns 403. Never assign `ROLE_ADMIN` from a client-signed header unless policy permits self-granted privileges.

### 10.3. Secure HTTP Responses

Example public response for rejected credentials:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

Never return `client_id`, key state, full key lists, expected MAC, canonical request, or details like "this key exists but the client is revoked" that assist enumeration. Align `401` and `403` with the API contract and test via the gateway to prevent intermediate hops from altering status codes or stripping `Cache-Control`.

## 11. Spring WebFlux: Client Revocation in a Reactive Pipeline

WebFlux uses `SecurityWebFilterChain`, `AuthenticationWebFilter`, and `ReactiveSecurityContextHolder`. Never store principals in `ThreadLocal` across asynchronous stages.

### 11.1. Publisher-Based Client State Check

```java
// Pseudocode: each helper returns a non-blocking Mono.
return reactiveHmacVerifier.verifyMac(exchange)
    .flatMap(verified -> reactiveClientPolicy
        .requireAcceptable(verified.trustedClientRef())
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

This example emphasizes **never calling `block()` on the Netty event loop** to fetch client state or Redis nonce records, and never manually calling `subscribe()` to run policy checks outside the request subscription. The Reactor publisher must complete successfully **before** entering authorized downstream logic.

If `requireAcceptable` fails due to stale/unavailable state, the publisher must fail closed and route through the reactive `ServerAuthenticationEntryPoint` or appropriate error handler; never use `onErrorResume(e -> Mono.just(activeClient))`.

### 11.2. Reactive Context Is Not a Client Cache

An authenticated request passes its `SecurityContext` along that single request's Reactor pipeline; it must not be cached across requests. Key tests:

- `ACTIVE` client → signed request receives the right principal downstream.
- `REVOKED` client → new requests never enter controllers.
- Two concurrent requests from different clients never cross-contaminate identities across thread hops.
- Body buffers hashed for HMAC are faithfully replayed to handlers within memory bounds.
- Cancellation/timeout of client-state lookup never opens downstream access.
- If streams/jobs started prior to revocation, check business fencing where strong commitments apply.

## 12. Key Rotation, Algorithm Agility, and Replay During Client Revocation

### 12.1. Revoked Client Must Override All Key States

| Client State | Key State | MAC | Authentication Result |
|---|---|---|---|
| `ACTIVE` | `ACTIVE` | Valid | May succeed if freshness/nonce/scope are valid |
| `ACTIVE` | `RETIRING` within window | Valid | May succeed per overlap policy |
| `ACTIVE` | `STAGED` | Valid | Rejected because key is not yet active |
| `ACTIVE` | `REVOKED` | Valid | Rejected because key is revoked |
| **`REVOKED`** | `ACTIVE` | Valid | **Rejected because client is revoked** |
| **`REVOKED`** | `RETIRING` | Valid | **Rejected**; no overlap bypass |
| **`REVOKED`** | `STAGED` | Valid | **Rejected**; disallow future activation |
| `SUSPENDED` | `ACTIVE` | Valid | Rejected while suspended |
| `ACTIVE` | `ACTIVE` | Invalid | Rejected due to MAC mismatch |

If the registry auto-promotes `STAGED → ACTIVE`, that process **must never** reactivate a `REVOKED` client. Client-level state must be enforced both at final verification and within control-plane key management operations.

### 12.2. Changing Algorithms Must Not Revive a Client

A client might sign with HMAC-SHA256 or HMAC-SHA512 if policy supports both. Once the client state is `REVOKED`, trying another algorithm, another canonicalization version, or falling back to a legacy parser must never change the outcome. Avoid:

```java
// DO NOT DO THIS:
if (clientRevoked() && legacyHmacSha256SignatureMatches()) {
    return authenticateForCompatibility();
}
```

Algorithm agility governs **acceptable formats/primitives**, never providing a "temporary login" backdoor for a revoked identity.

### 12.3. Nonce Store and Idempotency

Anti-replay still requires:

- Signed timestamp/nonce inside the canonical request.
- Atomic check-and-record scoped to the **verified client** or threat-model-defined boundary.
- Nonce records persisting across the full freshness window across all verifying instances.
- Never resetting/wiping the shared nonce store when revoking one client if doing so allows replays for other clients.

Client revocation is not business idempotency. Valid requests that already initiated payments or jobs may still be running after revocation; the business layer requires transaction constraints, idempotency, and cancellation/fencing matching the committed guarantee.

## 13. Auditing and Permissions for Revocation Actions

### 13.1. Who Can Revoke a Client?

Not every operator with monitoring access should be allowed to revoke clients. Policy may separate:

| Role | Example Permission |
|---|---|
| Support observer | View redacted state, submit request |
| Security operator | Propose or execute revocation within permitted scope |
| Approver | Approve planned changes or break-glass actions |
| Incident commander | Coordinate emergencies, never bypass auditing |
| Service owner | Confirm dependencies and re-onboarding plans |
| Auditor | Access audit trail under least privilege |

Design against **self-approval** for sensitive actions when four-eyes rules apply; break-glass actions require alerts, justification, and post-action review. Never grant administrative revocation rights based on a role header self-signed by an HMAC client.

### 13.2. Fields Needed in an Audit Event

```json
{
  "eventType": "HMAC_CLIENT_REVOKED",
  "eventVersion": 1,
  "targetClientRef": "opaque-client-ref",
  "previousState": "ACTIVE",
  "newState": "REVOKED",
  "previousRevision": 31,
  "newRevision": 32,
  "reasonCode": "SUSPECTED_CREDENTIAL_COMPROMISE",
  "changeTicket": "INC-EXAMPLE-407",
  "actorRef": "operator-opaque-ref",
  "approvalRef": "approval-opaque-ref",
  "effectiveAt": "2026-11-28T08:00:00Z",
  "commandId": "opaque-idempotency-id"
}
```

This is an **illustrative schema**; strictly exclude shared secrets, full canonical requests, HMAC signatures, raw nonces, or admin credentials from events. `targetClientRef` and `actorRef` may still be sensitive: enforce access controls, retention, masking, and integrity protections.

### 13.3. Auditing "Intent" and "Enforcement" Are Two Distinct Proofs

Distinguish:

- `CLIENT_REVOCATION_REQUESTED`: who initiated the request.
- `CLIENT_REVOCATION_APPROVED`: who approved it.
- `CLIENT_REVOKED_COMMITTED`: registry committed the new revision.
- `CLIENT_POLICY_APPLIED`: data-plane instance/gateway applied policy.
- `CLIENT_REVOCATION_VERIFIED`: synthetic probe/security assertion evidence collected.
- `CLIENT_REONBOARDING_APPROVED`: new identity issuance workflow, if applicable.

A "committed" event does not prove all verifiers enforce it; an "applied" event does not automatically prove all business jobs have stopped.

### 13.4. Reliability of the Audit Trail

To minimize lost events:

- Persist state and **transactional outbox** in the same database transaction where supported.
- Equip publishers with retries/idempotency, event IDs, and ordering/revision controls.
- Enforce proper access partitioning/retention and tamper protection.
- Synchronize clocks and log who/when/why/what; never use client timestamps as audit time.
- Monitor audit delivery lag/errors; for ultra-sensitive operations, define explicit policies if auditing is unavailable.

## 14. Failure Semantics and Client Behavior After Revocation

### 14.1. Illustrative HTTP Contract

| Scenario | Internal | Typical HTTP | What the Client Should Do |
|---|---|---|---|
| Key ID does not exist | `KEY_NOT_FOUND` | 401 | Verify credential config via support channel |
| Key ACTIVE but client REVOKED | `CLIENT_REVOKED` | 401 | **Stop** continuously retrying the same credential |
| Client SUSPENDED | `CLIENT_SUSPENDED` | 401 | Contact administration per procedure |
| Bad MAC/expired timestamp/replay | `SIGNATURE_INVALID` / `NONCE_REPLAY` | 401 | Fix signing/timestamp/nonce if still authorized |
| Registry/revocation check unavailable | `CLIENT_STATE_UNAVAILABLE` | 503/5xx | Back off; do not drop HMAC or fall back keys |
| HMAC+client ACTIVE but missing permission | `AUTHZ_DENIED` | 403 | Request appropriate grants; do not blindly rotate keys |
| Other client ACTIVE and authorized | `VERIFIED` | 2xx/3xx per API | Continue per business contract |

Public caller responses typically avoid returning explicit `CLIENT_REVOKED` if that leaks client existence. Keep detailed reason codes **inside access-restricted internal telemetry**, using a consistent Problem Details/response schema.

### 14.2. Do Not Auto-Retry 401 With Old Keys

SDKs/gateways must never execute:

```text
401 -> try key A1
401 -> try key A2
401 -> try legacy algorithm
401 -> omit timestamp/nonce
```

to "maintain compatibility." That behavior can bypass revocation policies or amplify load during incidents. On `503` dependency outages, retry with limits/backoff and **never reuse an already-reserved request nonce** without considering idempotency; a timeout might occur after backend execution finished.

### 14.3. Idempotency and Retries of Revoke Commands

The **control-plane API** itself must handle duplicates:

| Scenario | Expectation |
|---|---|
| Repeated revoke command with same `idempotencyKey`, actor/target/action | Return prior receipt; do not duplicate side effects |
| New revoke command when already `REVOKED` | Never auto-reactivate; return already-revoked state or idempotent result per contract |
| Two operators mutate state concurrently | Optimistic locking/transaction serialization; no lost updates |
| Revoke command with stale `expectedRevision` | Conflict; must re-read current state and re-decide |
| Outbox event redelivered | Consumer deduplicates by event ID/revision; never applies stale state |
| Event `ACTIVE rev=10` arrives after `REVOKED rev=11` | Never regress state back to `ACTIVE` |

Do not equate "revocation succeeded" with a `200` from the admin API if the transaction has not committed or data-plane nodes have not met the enforcement criteria.

## 15. Test Plan: Confirming the Client Is Locked on Every Path

### 15.1. Test Fixtures and Prerequisites

Example test environment setup:

```text
Client A / tenant A:
  key-A1 RETIRING
  key-A2 ACTIVE
  key-A3 STAGED
  authority ORDER_READ, ORDER_CREATE

Client B / tenant B:
  key-B1 ACTIVE
  authority ORDER_READ

2 verifier instances + 1 gateway
shared nonce store
revisioned client/key registry
fixed clock and test audit sink
```

Create **known HMAC signature vectors** with dummy shared secrets and fixed canonical bytes. Tests must verify valid requests from A succeed **before revocation**; if the baseline signature is wrong or the nonce already expired, subsequent 401s do not prove client-level revocation.

### 15.2. Test Matrix

| ID | State / Scenario | Expected |
|---|---|---|
| REV-01 | Client A `ACTIVE`, `key-A2 ACTIVE`, valid MAC/freshness/nonce | Authentication succeeds before revocation |
| REV-02 | A `REVOKED`, `key-A2` still `ACTIVE` in cache | Rejected; no `Authentication` built |
| REV-03 | A `REVOKED`, `key-A1 RETIRING` still in overlap | Rejected; old key unusable |
| REV-04 | A `REVOKED`, `key-A3` auto-promoted to `ACTIVE` by scheduler | Rejected by client-level gate |
| REV-05 | A `REVOKED`, request uses legacy algorithm/contract version | Rejected; no fallback |
| REV-06 | Client B remains `ACTIVE` after revoking A | B continues authenticating and checked independently |
| REV-07 | A `REVOKED`, uses forged `X-Verified-Client: B` header | No gateway/backend trust bypass |
| REV-08 | A `REVOKED`, hits verifier nodes 1, 2, and gateway | Every verification point in scope rejects per guarantee |
| REV-09 | Revoke event delayed/lost on one node | Stale node pulled from traffic/fails closed or alerts violation |
| REV-10 | Stale load `ACTIVE rev=10` finishes after `REVOKED rev=11` | Stale snapshot rejected by revision/freshness policy |
| REV-11 | Client-state repository times out | Fail closed/5xx; never defaults `ACTIVE` |
| REV-12 | Key registry outage | No `Authentication` created; dependency error |
| REV-13 | Authn passed pre-revoke, job still running | Verify in-flight policy and business fencing |
| REV-14 | Client `ACTIVE` yet missing `ORDER_CREATE` | `403`, never confused with `CLIENT_REVOKED` |
| REV-15 | A just revoked, replays old nonce | Rejected; replay state not improperly reset |
| REV-16 | Revoke A while gateway retries signed `POST` | No duplicate side effect violating idempotency |
| REV-17 | Repeated revoke API call with same command ID | No duplicate state transition; returns matching receipt |
| REV-18 | Two operators concurrently revoke/suspend | Final state respects revision/approval policy |
| REV-19 | Lower-revision event arrives late | Does not overwrite higher revision |
| REV-20 | Revoked client attempts unapproved API "undo" | Reject re-activation |
| REV-21 | Re-onboarding creates new client/key per policy | Only newly granted permissions usable |
| REV-22 | Audit outbox commit fails | Atomic transaction does not persist state while dropping event |
| REV-23 | Audit publisher duplicates event | Consumer handles idempotently |
| REV-24 | HTTP/1.1 and HTTP/2 across proxy rewrites | Revocation consistent at exact verification point |
| REV-25 | Raw key ID/nonce/signature in test logs/metrics | Zero sensitive leakage |
| REV-26 | Route alias/trailing slash/matcher bypass | No protected route lets A through |
| REV-27 | Cached snapshot exceeds freshness budget | Fail closed before building `Authentication` |
| REV-28 | Region/network partition | Meets declared guarantee or explicitly reports loss of enforcement |

Tests must assert more than HTTP status: **no identity created, controller unexecuted, side-effect count unchanged, accurate audit reason code**, and verifier policy revision applied. Restrict cross-region/partition tests to authorized staging/lab environments.

### 15.3. Client-State Gate Unit Test

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.AuthenticationServiceException;

class ClientAcceptancePolicyTest {

    @Test
    void revokedClientIsNeverAccepted() {
        ClientStateRepository repo = ref ->
            new ClientSnapshot(
                ref, ClientState.REVOKED, 12, 4,
                Instant.parse("2026-11-28T08:00:00Z")
            );

        ClientAcceptancePolicy policy = new ClientAcceptancePolicy(repo);
        assertThrows(BadCredentialsException.class,
            () -> policy.requireAcceptable("client-a"));
    }

    @Test
    void dependencyOutageFailsClosed() {
        ClientStateRepository repo = ref -> {
            throw new IllegalStateException("registry unavailable");
        };

        ClientAcceptancePolicy policy = new ClientAcceptancePolicy(repo);
        assertThrows(AuthenticationServiceException.class,
            () -> policy.requireAcceptable("client-a"));
    }

    @Test
    void activeClientCanProceedToOtherChecks() {
        ClientStateRepository repo = ref ->
            new ClientSnapshot(
                ref, ClientState.ACTIVE, 13, 5,
                Instant.parse("2026-11-28T08:00:00Z")
            );

        ClientAcceptancePolicy policy = new ClientAcceptancePolicy(repo);
        assertEquals(ClientState.ACTIVE,
            policy.requireAcceptable("client-b").state());
    }
}
```

This test covers only the **client gate**. It does not prove real MAC validity, timestamp/nonce correctness, authoritative freshness, or propagation. Those require the integration/distributed tests below.

### 15.4. Spring MVC and WebFlux Integration

With `MockMvc`/`WebTestClient`, execute the real `SecurityFilterChain` and test:

1. Validly signed request pre-revoke → succeeds with registry principal/permissions.
2. Commit revoke, ensure policy revision applies at test verifier → same client signs a new request with a **fresh nonce** → `401`/no `Authentication`.
3. Test both `ACTIVE` and `RETIRING` keys plus supported algorithm/contract versions → all blocked.
4. `ACTIVE` client B continues operating per policy; avoid tests creating global outages.
5. Valid HMAC yet missing authority → `403`, verifying tenant/resource ownership in service layer.
6. Nonce store failure → fail closed; handler uncalled; do not misclassify as `401` signature failure.
7. Gateway rewriting raw target/body and header ambiguity → canonical contract behavior, never masking revocation status.

In `MockMvc`, never use `@WithMockUser` to "prove" HMAC/client-state gates because the annotation bypasses authentication by injecting `Authentication` directly. In WebFlux, never call `block()`/`subscribe()` manually to bypass reactive security stages.

### 15.5. Distributed Freshness and In-Flight Tests

A valuable test includes:

- Run **two separate app processes** (not two objects sharing one in-memory cache) plus a test gateway.
- Warm client A `ACTIVE` caches on both nodes.
- Commit `REVOKED` revision 20; intentionally delay the event to node B or take node B offline in the lab.
- Send new requests from A to both nodes. Validate the **guarantee**: node B must refresh, fail closed, or be removed from traffic before the committed SLA expires.
- Complete a stale `ACTIVE rev=19` load after invalidation `rev=20` to surface races.
- Send requests that already passed authn before committing business side effects; verify fencing/cancellation policy if the system guarantees "no further mutation."

Never declare success merely because "after 30 seconds the cache TTL expired." If the runbook promises guarantees tighter than TTL, tests must prove the underlying enforcement mechanism.

## 16. Monitoring, Alerting, and Post-Revocation Playbook

### 16.1. Metrics to Maintain

| Illustrative Metric | Meaning | Label Notes |
|---|---|---|
| `hmac_client_revocation_commands_total` | Revoke/suspend commands succeeded, failed, conflicted | Bounded `action/outcome` |
| `hmac_client_state_rejections_total` | Requests rejected due to client state | Allowlisted `state/reason/region` |
| `hmac_client_policy_revision_applied` | Active revision at verifier/gateway | Bounded `component/region` |
| `hmac_client_policy_refresh_age_seconds` | Age since last policy refresh | Alerts on stale nodes |
| `hmac_client_policy_refresh_errors_total` | Registry/invalidation propagation errors | Distinguishes infra vs credential failures |
| `hmac_authentication_total` | Authentication success/failure | Separates `CLIENT_REVOKED` from `SIGNATURE_INVALID` internally |
| `hmac_authorization_denied_total` | Authenticated client lacking permission | Never merge with revoked |
| `hmac_key_lookup_duration_seconds` | Key metadata lookup latency | Surfaces load spikes from invalidation |
| `hmac_nonce_store_errors_total` | Replay store indeterminate results | Fail-closed errors |
| `hmac_audit_outbox_lag_seconds` | Undistributed audit/events | Prevents evidence loss |

Metric names are illustrative. **Never use raw `clientRef`/`keyId`/nonce/signature/body/query as Prometheus labels**, even hashed if cardinality still grows with clients/keys. Use access-controlled audit trails with opaque references for per-client investigation.

### 16.2. Priority Alerts

1. **Revoked client achieves authentication success** past the committed deadline: top-priority security incident; inspect verify pipeline, caches, and bypasses.
2. Verifier/gateway fails to apply revocation revision within policy SLA: inspect events/acks, ingress traffic, stale caches, and network partitions.
3. A revoked client triggers **business mutation** where in-flight blocking is committed: inspect fencing/jobs and transactional boundaries.
4. Spike in key/client lookup errors after bulk invalidation: inspect cache stampedes, registry saturation, and backoff.
5. Audit outbox stops publishing or out-of-order events go unhandled: risk of lost evidence/propagation gaps.
6. `403` `AUTHZ` spikes without `AUTHN` failures: likely grant/scope change rather than client revocation.

### 16.3. Incident Response When Revocation Verification Fails

```text
Signal:
  REVOKED client still succeeding authentication at gateway/region B.

Triage:
  1. Confirm clientRef/identity from trusted audits.
  2. Compare source-of-truth revision against each node's applied revision.
  3. Check ingress, direct backend bypasses, gateway assertion trust.
  4. Check stale caches, lost events, load-after-invalidate races.

Contain:
  5. Isolate non-compliant nodes/regions/routes.
  6. Confirm no fail-open fallback on registry failure.
  7. Block sensitive writes/in-flight work per policy.

Recover:
  8. Restore replication/invalidation or authoritative checks.
  9. Re-verify with safe signed synthetic fixtures.
  10. Archive evidence and fix regression tests/monitoring.
```

Never "fix" an incident by re-enabling the client or turning off HMAC verification. If legitimate client B fails due to cache-policy tightening, remediate availability separately while preserving **revocation invariants**.

## 17. Restoring or Re-Issuing a Client: Never an Undo of Revocation

### 17.1. `SUSPENDED` and `REVOKED` Have Different Recovery Paths

**`SUSPENDED`** may be reactivated when:

- Root cause is verified and risk eliminated.
- Approvals, change ticket, and updated state/key policy exist.
- Client/gateway/revision/caches are confirmed synchronized.
- Re-acceptance tests and post-reopen monitoring are active.

**`REVOKED`** should generally never revert to `ACTIVE` with the same identity/old secret. For compromise-related incidents:

1. Investigate how the secret leaked and isolate old secret storage.
2. Create a **new client identity/credential epoch** per policy.
3. Issue a fresh shared secret over a secure channel; never reuse old key bytes.
4. Re-grant least-privilege authorities/tenant scopes rather than blindly copying old permissions.
5. Update SDK/gateway mappings and exact canonicalization/algorithm contract versions.
6. Test positive requests with the new key and negative requests across all old keys.
7. Retain revocation/audit trails of the old client per retention policy.

Never delete revocation history just to tidy up dashboards. A revoked client may carry data, reconciliation, or contractual obligations required under organizational compliance.

### 17.2. When Is Key Rotation Enough?

If only one key version leaked while the **client identity and trusted host environment remain uncompromised**, revoking that key, issuing a new key, and keeping the client `ACTIVE` may suffice. However, if an attacker gained access to secret-management systems or can request new keys for that same identity, **client-level revocation and re-onboarding** is generally required. Base the decision on the threat model, not 401 counts.

## 18. Client Revocation Operational Checklist

1. **Classify the action properly:** Client revocation differs from key revocation, algorithm deprecation, and authority removal.
2. **Identify trusted identity:** internal `clientRef` from registry, all key versions, tenants/scopes, routes/gateways/regions.
3. **Establish guarantee level:** Control-plane commit, no new authn, and whether no in-flight mutation is required.
4. **Lock down approvals/actors/tickets:** Admin RBAC, four-eyes/break-glass, and auditing.
5. **Commit state + revision + audit outbox:** Transaction, idempotency key, optimistic locking.
6. **Do not rely solely on cache invalidation:** Handle lost/out-of-order events, load races, policy watermarks, stale nodes, and freshness guarantees.
7. **Ensure verifier fails closed:** Key/secret/client-state/nonce checks must never bypass on dependency outages.
8. **Block all key versions and algorithms:** `ACTIVE`/`RETIRING`/`STAGED`, v1/v2 canonicalization, and edge/backend verifiers.
9. **Preserve authentication vs authorization:** Revocation fails authentication; missing authority returns `403`.
10. **Verify replay/idempotency:** Do not improperly wipe the nonce store; apply explicit policy to in-flight jobs/payments.
11. **Align gateway and backend:** Trusted assertions, mTLS/network boundaries, reject spoofed `X-Verified-Client`.
12. **Test before and after:** Valid HMAC baseline, negative revoked-client probes across all instances, positive controls for other clients.
13. **Monitor and alert:** Applied revisions/refresh age, revoked-client authn successes, audit lag, key/nonce store failures.
14. **Protect secrets:** Never log/export shared secrets, signatures, raw nonces, raw bodies, or client payloads beyond audit needs.
15. **Handle in-flight work:** Apply fencing/transaction checks if runbooks promise zero post-revoke mutation.
16. **Controlled recovery:** `SUSPENDED` may reopen on approval; `REVOKED` typically requires re-onboarding and new credentials.
17. **Archive evidence:** Actor, approval, reason, revision, `effectiveAt`, confirmed verification points, and post-verification results.
18. **Never declare done prematurely:** "DB updated" ≠ "every verifier rejects" ≠ "every job stopped."

**Takeaway:** **Revoking a client** in an HMAC system must lock the **application identity at the server-side policy level**, not merely delete one shared secret or wait out a cache TTL. It requires a revisioned source of truth, audited administrative operations, freshness enforcement at every verification point, blocking across all key/protocol versions, preserved anti-replay, and multi-instance/gateway verification. A trustworthy runbook states explicitly **when new authentications stop**, how already-running work is handled, and provides test evidence backing each guarantee.
