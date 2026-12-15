# Audit Revocation: Auditing the Revocation of HMAC Credentials

## Lesson Objectives

The **Audit revocation** lesson belongs to the **Security logging** chapter within the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module designs HTTP request authentication via HMAC using **shared secrets** and a **canonical request** covering method, URI, headers, or body per the signing contract. Learners must verify signatures, prevent replay with timestamp/nonce, rotate keys, test gateways/proxies, and distinguish **authentication** from **authorization**.

In HMAC, if a shared secret leaks, an unauthorized party can compute valid signatures for fresh requests. **Revocation** is the system's decision that a specific key/credential is no longer accepted, even when a MAC computed with the old secret remains cryptographically valid. **Audit revocation** is the ability to record and prove *who requested it, who approved it, what was revoked, when the decision took effect, which verifiers received the decision, and how subsequent requests were handled*.

After this lesson, learners will be able to:

1. Distinguish revocation commands, credential state changes, propagation notifications, and rejection records for requests using revoked keys.
2. Design comprehensive audit events to trace revocations by client, tenant, key ID, and gateway/backend hops without logging secrets, signatures, or sensitive bodies.
3. Place state changes and audit events inside **the same durable transaction**, using a transactional outbox when publishing events to external systems.
4. Define revocation effective times, potential stale-cache windows, fail-closed behavior, and evidence confirming verifiers loaded the new state.
5. Keep public authentication failure responses uniform (typically HTTP 401), reserving detailed reasons for access-controlled audits/logs.
6. Build alerts, audit queries, and negative tests for race conditions, retries, key rotation, and gateway rewrites.

## 1. How Does Audit Revocation Differ from Ordinary Application Logs?

Suppose at 09:00 an authorized operator revokes key `partner-a-k3` due to suspected leakage. At 09:01, a fresh request signed with that key's secret still produces a mathematically valid HMAC-SHA256. If the verifier checks only the MAC without reading active/revoked key state, the request passes. If the verifier relies on a stale credential cache, it can also mistakenly accept it.

A log line like `"key disabled"` cannot explain an incident. Auditors must link the full chain of evidence:

- **Intent:** who proposed revocation, within which tenant/client scope, with what reason and ticket?
- **Decision:** who had authority to approve/execute, which policy applied, was two-person approval required?
- **Execution:** where did the authoritative state actually change, at what state version, and at what commit timestamp?
- **Propagation:** when did gateways, backends, and verifier caches observe the new version; were any nodes lagging or failing?
- **Post-verification:** were requests using the revoked key rejected after the effective timestamp, or are there anomalous authentication successes needing investigation?

| Record | Purpose | Reliability and Lifecycle |
|---|---|---|
| Application log | Debugging app errors, performance, request handling | Subject to sampling, rotation, or loss under overload |
| Security event/metric | Attack detection, counts of rejected requests | Often aggregated/sampled; insufficient as proof of revocation commands |
| **Revocation audit record** | Proves administrative action and credential state change | Must be durable, bind actor/target/time/version, and prevent out-of-band modification/deletion |
| Propagation acknowledgment | Proves a verifier ingested a state version | Proves synchronization at a point in time; does not by itself prove every request was handled properly |
| Authentication decision record | Proves a verifier's allow/deny decision for a request | Must link to credential, decision time, and state version used |

**Crucial boundary:** a `credential.revoked` record proves state changed at the *source of truth*. It **does not automatically prove** that every gateway and backend stopped accepting that key at the exact same instant. Proving system-wide enforcement requires explicit cache design, synchronization, and testing.

## 2. Which Events Must Be Audited?

HMAC credentials may belong to clients, tenants, or internal gateways. A credential exposes a `keyId` for secret lookup, yet the shared secret must never appear in audits. Use an **immutable internal `credentialId`** to link all events, revealing key ID/tenant/owner only to authorized viewers.

Sample event set:

| Event Type | When Recorded | Required Details |
|---|---|---|
| `credential.revocation.requested` | Valid request enters workflow | Request ID, actor, target credential, reason code, ticket, timestamp |
| `credential.revocation.approved` | Policy requires approval and authorized approver grants it | Approver, policy/role, target, matching request |
| `credential.revocation.denied` | Request rejected prior to execution | Actor, decision, reason code; key not updated |
| **`credential.revoked`** | Authoritative state transitions to revoked and commits | Credential, old/new state, old/new version, effective timestamp |
| `credential.revocation.publish_requested` | Outbox schedules publishing the change to distribution | Event ID, version, destination/topic |
| `credential.revocation.propagated` | Verifier confirms loading the required version | Node/hop, version, `observedAt`, result |
| `credential.revocation.propagation_failed` | Publishing or applying the event fails | Node/hop, retry count, safe error class |
| `hmac.authentication.rejected` | Verifier rejects request per credential policy | Route, hop, claimed key reference, internal reason, request ID |
| `hmac.authentication.accepted` | Verifier permits request after authentication | Verified credential ID, `decisionAt`, credential state/version (if safely loggable) |

Not **every** authentication attempt needs to be stored as an infinitely retained durable audit event: volume can be huge, and detailed logging carries PII risks. Administrative commands and state transitions require durable storage; request-level security logs may go to an observability pipeline with published retention and completeness guarantees. Systems legally requiring proof of every auth decision need an architecture tailored to store those events.

### 2.1. Distinguishing Claimed Entities from Verified Entities

If a request carries `X-Key-Id: partner-a-k3`, that is merely the **caller-claimed key ID**. Prior to MAC verification, the server has not proven the request came from that key's owner. If the key is already revoked and the verifier rejects during credential lookup, never log an event like:

```text
client=partner-a authenticated=true action=attempt_after_revocation
```

A more accurate representation:

```json
{
  "eventType": "hmac.authentication.rejected",
  "internalReason": "claimed_credential_revoked",
  "claimedKeyRef": "restricted-pseudonym",
  "authenticatedClientId": null,
  "authenticationSucceeded": false,
  "httpStatus": 401
}
```

When a signature verifies against an active credential, you can record `verifiedCredentialId`, `verifiedClientId`, and `verifiedTenantId` from the trusted registry. Never assign verified identity from client-supplied headers, source IP, or event text.

## 3. Revocation Lifecycle, Key Rotation, and Effective Time

A simple credential state model may consist of:

| State | Accept New HMAC? | Notes |
|---|---|---|
| `ACTIVE` | Yes, if MAC/timestamp/nonce and other policies pass | Secret stored in protected credential store |
| `REVOKED` | **No** | Terminal state for this key ID; never reactivate arbitrarily |
| `EXPIRED` | No | May derive from expiration time; audit policy changes or extensions |
| `DISABLED` or `SUSPENDED` (if supported) | No, per distinct policy | Temporary halt; distinct from permanent revocation |

Approval workflows should reside on a **separate request/approval object** so `PENDING_APPROVAL` is never confused with a revoked credential. In all cases, the backend determines active status from trusted credential state and validity fields.

```mermaid
flowchart TD
    A["ACTIVE credential"] --> B["Revocation request"]
    B --> C{"Policy / approval"}
    C -- "Denied" --> A
    C -- "Approved" --> D["Commit ACTIVE → REVOKED + audit + outbox"]
    D --> E["Publish version to verifiers"]
    E --> F["Gateway/backend updates cache"]
    F --> G["Requests using old key rejected"]
    D --> H["Never reuse old keyId/secret"]
```

### 3.1. `effectiveAt` Must Be Explicitly Defined

Several timestamps must not be conflated:

- `requestedAt`: revocation request received.
- `approvedAt`: approval completed, if applicable.
- **`effectiveAt` / `committedAt`**: when the authoritative state committed as `REVOKED`.
- `publishedAt`: event published from outbox onto the bus.
- `observedAt`: a verifier loaded the new state or successfully read the new version from the registry.
- `decisionAt`: when the verifier decided pass/fail for a request.

Example:

```text
09:00:00.000  Operator requests revoking key K
09:00:01.120  DB commit: K=REVOKED, version=18
09:00:01.400  Outbox event version=18 published
09:00:02.010  Gateway A acks version=18
09:00:03.600  Gateway B acks version=18
09:00:05.000  Dashboard shows all tracked nodes acked
```

If Gateway B continues passing requests until 09:00:03.500 due to a stale cache, the system **did not achieve instantaneous revocation** as of 09:00:01.120. Audits must reflect that lag honestly; never rewrite `effectiveAt` to make metrics look cleaner. Guaranteeing "zero new authentication successes after commit" requires strong state verification—such as querying authoritative state at the decision boundary or strict epoch/freshness checks that fail closed when freshness cannot be proven. Asynchronous event broadcast alone cannot provide an absolute guarantee.

### 3.2. Rotation Is Not Revocation

During key rotation, old and new keys may both remain **ACTIVE** across a transition window:

```text
partner-a-k3  ACTIVE   (old, migration window)
partner-a-k4  ACTIVE   (new)
partner-a-k3  REVOKED  (after client migrates or on incident)
partner-a-k4  ACTIVE
```

Audits must specify **which key ID** was revoked. Never log "client revoked" when disabling a single key version, and never inadvertently disable all keys of a tenant. If revoking **all credentials of a client or tenant**, that is a broader operation requiring a logged target list/snapshot or batch ID to prove complete execution.

For a compromised key, revoke immediately per incident policy; do not wait for a rotation window to finish before rejecting signatures from the old secret. A revoked key never returns to active merely because a client sends a valid HMAC.

## 4. Audit Event Schema: Answering Audit Questions

A trustworthy event needs enough metadata to connect approvals, source state, and verification hops. Never stuff everything into an arbitrary `message` field.

| Data Group | Recommended Fields | Trusted Source |
|---|---|---|
| Event identity | `eventId`, `eventType`, `schemaVersion` | Generated by audit service, never Internet requests |
| Target credential | internal `credentialId`, `credentialKind`, `tenantId`, `ownerId` | Access-controlled credential store |
| State | `previousState`, `newState`, `previousVersion`, `newVersion` | DB record inside the transaction |
| Actor | `actorId`, `actorType`, `approvalId`, `policyId` | Control-plane authentication/authorization |
| Reason & linkage | allowlisted `reasonCode`, controlled `ticketRef`, `commandId` | Administrative workflow |
| Time | `occurredAt`, `committedAt`, or `effectiveAt` | Server/DB clock, UTC |
| Correlation | `requestId`, `traceId`, `causationId`, `correlationId` | Minted at trusted ingress and propagated across system |
| Outcome | `outcome`, `failureClass`, `nodeId`, `observedVersion` | Processing actor at the respective hop |

Example record **after commit**:

```json
{
  "schemaVersion": 1,
  "eventId": "9df1030f-b7f2-4a9e-8be9-0b4dfecc3a10",
  "eventType": "credential.revoked",
  "credentialId": "c-83a1",
  "credentialKind": "CLIENT_HMAC",
  "tenantId": "tenant-17",
  "previousState": "ACTIVE",
  "newState": "REVOKED",
  "previousVersion": 17,
  "newVersion": 18,
  "actorId": "ops-24",
  "actorType": "HUMAN_OPERATOR",
  "approvalId": "approval-550",
  "reasonCode": "SUSPECTED_SECRET_EXPOSURE",
  "ticketRef": "SEC-2041",
  "commandId": "53d62a86-96a7-4d31-9b8c-2fd64478195a",
  "committedAt": "2026-11-28T02:00:01.120Z",
  "outcome": "APPLIED",
  "requestId": "req-40b1"
}
```

IDs and timestamps in this example are synthetic. `tenantId` and `actorId` may require access control: **permitted in an RBAC-protected audit store**, yet not automatically allowed in public responses, metric labels, or general debug logs across environments.

### 4.1. Distinguishing Emitted Events from Propagated Events

`credential.revoked` emits when the state change **commits**. `credential.revocation.propagated` is recorded by each verifier once it applies at least that version. The two events carry distinct meanings:

```json
{
  "eventType": "credential.revocation.propagated",
  "causationId": "9df1030f-b7f2-4a9e-8be9-0b4dfecc3a10",
  "credentialId": "c-83a1",
  "newVersion": 18,
  "verifierId": "gateway-b",
  "hop": "client-to-gateway",
  "observedVersion": 18,
  "observedAt": "2026-11-28T02:00:03.600Z",
  "result": "APPLIED"
}
```

If a node merely receives a message without updating its cache, it must not log `APPLIED`. If a node queries the DB on every request, the proof is that it verified against the authoritative version at decision time; push acknowledgments are not required. Dashboards must accurately state the measurement method, covered nodes, and proof limits of each evidence type.

## 5. Recording State and Audit in One Transaction: Avoiding "Revoked Without a Trace"

Common implementation bug:

```text
update credential set status='REVOKED'
commit
publish audit event
// Process crashes right after commit → audit event never sent
```

Or reversed order:

```text
publish "credential.revoked"
update DB
// DB update fails → event claims revoked while state stays ACTIVE
```

You need an **authoritative state source** and loss-resistant auditing. In a relational database, update the credential, insert the audit record, and insert a **transactional outbox** entry within a single DB transaction. A post-commit worker reads the outbox to dispatch events with retry/idempotency.

```mermaid
flowchart LR
    A["Authorized revoke command"] --> B["DB transaction"]
    B --> C["Credential: ACTIVE → REVOKED, version + 1"]
    B --> D["Audit record (append-only)"]
    B --> E["Outbox event"]
    E --> F["Publisher retry / dedup"]
    F --> G["Event bus"]
    G --> H["Gateway / Backend updates state"]
    H --> I["Audit ack / lag monitoring"]
```

### 5.1. Minimal DB Design

Sample tables in PostgreSQL syntax; adapt table names and data types to your project:

```sql
CREATE TABLE hmac_credential (
    id             UUID PRIMARY KEY,
    tenant_id      TEXT NOT NULL,
    key_id         TEXT NOT NULL UNIQUE,
    state          TEXT NOT NULL CHECK (state IN ('ACTIVE', 'REVOKED')),
    version        BIGINT NOT NULL DEFAULT 0,
    revoked_at     TIMESTAMPTZ,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE security_audit_event (
    event_id       UUID PRIMARY KEY,
    event_type     TEXT NOT NULL,
    credential_id  UUID NOT NULL,
    actor_id       TEXT NOT NULL,
    reason_code    TEXT NOT NULL,
    command_id     UUID NOT NULL,
    old_state      TEXT NOT NULL,
    new_state      TEXT NOT NULL,
    old_version    BIGINT NOT NULL,
    new_version    BIGINT NOT NULL,
    committed_at   TIMESTAMPTZ NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE security_outbox (
    event_id       UUID PRIMARY KEY,
    event_type     TEXT NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at   TIMESTAMPTZ
);
```

These tables store no shared secrets. The actual secret store has separate controls; audits hold version metadata and IDs. Production constraints typically add foreign keys, unique keys for idempotency/commands, partitioning and retention, query indices, `INSERT`-only application privileges on the audit table, and protections against unauthorized `UPDATE`/`DELETE`. A separate event table can record approval requests and denials instead of forcing every event type into the state-transition schema.

### 5.2. Spring Transaction Example (Java 17+)

This snippet focuses on **state and audit consistency**, using abstract interfaces connected to repositories on the same database. Repository, policy, and exception implementations must be provided by the application; this example does not claim to be a standalone runnable app.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

enum CredentialState { ACTIVE, REVOKED }

record Credential(
        UUID id,
        String tenantId,
        CredentialState state,
        long version) {}

record AuthenticatedOperator(String operatorId, String tenantId) {}

record RevokeCommand(
        UUID commandId,
        UUID credentialId,
        String reasonCode,
        String approvalId) {}

record RevocationResult(
        UUID credentialId, long version, boolean changed) {}

record RevokedEvent(
        UUID eventId,
        UUID commandId,
        UUID credentialId,
        String actorId,
        String reasonCode,
        String approvalId,
        CredentialState oldState,
        CredentialState newState,
        long oldVersion,
        long newVersion,
        Instant committedAt) {}

interface CredentialRepository {
    // Locks row via SELECT ... FOR UPDATE in the active transaction.
    Optional<Credential> lockForUpdate(UUID credentialId);

    // Updates in same DB transaction; must verify row count == 1.
    void markRevoked(UUID id, long expectedVersion, long nextVersion, Instant at);
}

interface RevocationPolicy {
    // Authorizes using authenticated actor, tenant, and actual DB credential.
    void requireCanRevoke(AuthenticatedOperator actor, Credential credential);

    // Validates reason code and approval per policy; never echoes sensitive data.
    void requireValidApproval(RevokeCommand command, Credential credential);
}

interface AuditEventRepository {
    void append(RevokedEvent event);
}

interface OutboxRepository {
    void add(RevokedEvent event);
}

@Service
public final class HmacCredentialRevocationService {
    private final CredentialRepository credentials;
    private final RevocationPolicy policy;
    private final AuditEventRepository audit;
    private final OutboxRepository outbox;
    private final Clock clock;

    public HmacCredentialRevocationService(
            CredentialRepository credentials,
            RevocationPolicy policy,
            AuditEventRepository audit,
            OutboxRepository outbox,
            Clock clock) {
        this.credentials = credentials;
        this.policy = policy;
        this.audit = audit;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public RevocationResult revoke(
            RevokeCommand command,
            AuthenticatedOperator operator) {

        // Operator comes from verified control-plane security context.
        // Never take actorId/tenantId from arbitrary request headers.
        Credential current = credentials.lockForUpdate(command.credentialId())
                .orElseThrow(() -> new IllegalArgumentException(
                        "Credential is not accessible"));

        policy.requireCanRevoke(operator, current);
        policy.requireValidApproval(command, current);

        if (current.state() == CredentialState.REVOKED) {
            // Command retry: idempotent result; do not re-emit
            // ACTIVE -> REVOKED transition event. May audit repeat attempt separately.
            return new RevocationResult(
                    current.id(), current.version(), false);
        }

        Instant now = clock.instant();
        long nextVersion = Math.addExact(current.version(), 1);

        credentials.markRevoked(
                current.id(), current.version(), nextVersion, now);

        RevokedEvent event = new RevokedEvent(
                UUID.randomUUID(),
                command.commandId(),
                current.id(),
                operator.operatorId(),
                command.reasonCode(),
                command.approvalId(),
                current.state(),
                CredentialState.REVOKED,
                current.version(),
                nextVersion,
                now);

        audit.append(event);
        outbox.add(event);
        return new RevocationResult(current.id(), nextVersion, true);
    }
}
```

**Conditions for the transaction to meet its goal:**

- `CredentialRepository`, `AuditEventRepository`, and `OutboxRepository` must participate in **the same transaction manager/DB transaction**. Adding `@Transactional` does not make an external HTTP call to an audit service atomic.
- `lockForUpdate` or optimistic version checks must prevent two operators from writing inconsistent states/versions. `markRevoked` should enforce affected row count = 1, failing on version mismatch.
- Configure transaction rollback whenever audit/outbox insertion fails; never report "revoke succeeded" before commit. Conversely, events count as committed only after the transaction completes.
- Retrying after network timeouts needs idempotency keyed by `commandId` (independent of key ID), especially when auditing every request attempt. `changed=false` only states the credential is already revoked; do not infer the earlier command came from the same actor.
- Java's `now` is illustrative metadata close to commit time, **not guaranteed equal to the DB commit instant**. For strict audits, use DB commit timestamps or DB-generated authoritative timestamps and document the effective-time definition.
- Only authenticated and policy-authorized actors may invoke revocation; deleting secrets in Vault, disabling tenants, or blocking gateway keys may require separate workflows with their own matching audit trails.

### 5.3. The Outbox Publisher Must Handle At-Least-Once Delivery

A publisher reads unpublished outbox rows, dispatches messages, and then marks `published_at`. Crashing between sending and marking causes duplicate delivery. Verifiers need an **idempotent consumer** keyed by `eventId` or `(credentialId, newVersion)`.

```text
Consumer receives credential c-83a1 version=18:
  if localObservedVersion >= 18:
      ack idempotently; do not apply older state
  else:
      load new state/source version
      update cache atomically
      record observedVersion=18 and observedAt
      send propagation ack
```

If version 19 arrives before version 18, never overwrite newer state with a lower version. Still, **receiving an event alone does not authenticate authoritative state**: consumers must verify source/version, event channel signature/ACL, and source authorization policy. In multi-tenant systems, never let unverified external events mutate arbitrary credentials.

## 6. Backend and Gateway Must Enforce Revoked State

An HMAC verifier typically performs:

```text
Receive HTTP request
  → validate header sizes and syntax
  → look up credential by keyId
  → verify credential is ACTIVE + within validity window
  → build canonical request per published signing contract
  → compare body digest and HMAC using constant-time comparison
  → verify timestamp and claim nonce atomically
  → construct verified principal/authentication
  → authorize by scope, tenant, and resource
  → handler
```

Exact ordering of timestamp checks, body reads, and lookups can vary for optimization; what matters is that **no request is accepted when a key is no longer valid**, nonces are never claimed before MAC verification, and revocation checks are never skipped just because the MAC matched.

### 6.1. Logging Decisions When a Key Is Revoked

Event at the verifier hop:

```json
{
  "eventType": "hmac.authentication.rejected",
  "requestId": "req-51d8",
  "hop": "client-to-gateway",
  "routeTemplate": "/partner/orders/{id}",
  "claimedCredentialRef": "restricted-key-ref",
  "credentialStateVersion": 18,
  "internalReason": "claimed_credential_revoked",
  "decisionAt": "2026-11-28T02:00:06.000Z",
  "httpStatus": 401,
  "authenticated": false
}
```

`claimedCredentialRef` is purely a reference **never treated as proof of sender identity**. It may be computed with a dedicated audit HMAC using an independent pseudonymization key, or stored as an internal credential ID inside an access-controlled store. Never use plain SHA-256 of a predictable ID assuming it is anonymous. When correlating the same key across hops, standardize controlled pseudonym generation and never put the audit pseudonym key into requests or logs.

**Public HTTP responses** for revoked-credential requests must remain a generic authentication error per contract, e.g.:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-51d8

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid."
}
```

`HMAC` in `WWW-Authenticate` is an illustrative API-defined scheme that must be documented for clients. Never disclose "this key exists but was just revoked," expected MACs, rotation schedules, internal validity windows, or secret-store names. Errors like `unknown_key`, `invalid_mac`, and `expired_timestamp` should return public responses with **the same authentication-failure semantics**, while carrying distinct internal reasons for investigation.

### 6.2. Do Not Confuse Revocation with Authorization or Infrastructure Failures

| Scenario | Primary Outcome | Appropriate Audit/Log |
|---|---|---|
| Non-existent key, revoked key, or invalid MAC | **401 Authentication failure** | Classified internal reason; never exposed via public API |
| Valid HMAC with active key, but missing tenant/resource permission | **403 Forbidden** (or 404 per resource-hiding policy) | Authorization denied with verified principal |
| Registry/DB/KMS unreachable so key active state unknown | **503/5xx**, fail-closed | Dependency unavailable; do not mislog as "revoked" |
| Nonce store error/timeout | **503/5xx**, fail-closed | Replay check unavailable; never assume nonce is unused |
| Nonce already recorded from prior valid request | **401 Replay rejection** | Internal reason `nonce_replay` |
| Body exceeds safe limit | **413 Content Too Large** | Request-size policy; do not blame key |
| Gateway holds stale credential cache | Enforcement incident requiring action/monitoring | Cache version/age, node, and request decision |

**Revocation only governs whether a credential remains eligible for authentication.** An active key + valid HMAC does not automatically grant access to every endpoint or tenant; the principal must still pass authorization. Conversely, rejecting a revoked key does not prove the sender actually owned that key.

### 6.3. Requests Authenticated Just Before Revocation

Race condition to specify in contracts:

```text
T1: Gateway reads key K = ACTIVE, begins verify
T2: Control plane commits K = REVOKED
T3: Gateway completes verify using read state, forwards request
```

If the system uses snapshot caches without re-checking freshness at authentication completion, a request may succeed after commit. Audits must record `decisionAt`, `credentialStateVersion`, and revocation timestamps so this window is observable. Strictly guaranteeing zero **newly accepted** requests post-revocation requires a linearization point between verify and revoke (e.g., sharing authoritative state/locks or synchronous final version checks). HMAC timestamps or Redis nonces alone do not solve this race.

A request admitted **before** revocation may also still be executing business logic post-revocation. Systems must define explicitly whether revocation aborts in-flight operations or governs only new authentication decisions. High-risk transactions can re-check credential/permission status prior to business commit—an application policy rather than an inherent property of HMAC.

## 7. Propagating Revocation Across Gateways, Proxies, and Multiple Nodes

Across hops:

```mermaid
sequenceDiagram
    participant O as Security operator
    participant DB as Credential DB
    participant G as Gateway
    participant B as Backend
    participant A as Audit/Outbox
    O->>DB: Revoke client key K
    DB->>DB: Commit K=REVOKED, version=18
    DB->>A: Audit + outbox in same transaction
    A-->>G: Event version=18
    G->>G: Invalidate cache/load new state
    G-->>A: Ack observed version=18
    Note over G: Requests with client key K get 401
    G->>B: Forward only validly authenticated requests
    Note over B: Authorization by principal/tenant
```

Checkpoints per architectural model:

- **Gateway verifies client HMAC; backend trusts gateway via internal signature:** client-key revocation must be enforced at the gateway. If the gateway retains an `ACTIVE` cache, the backend could receive requests with a valid gateway MAC despite the client key being revoked. Enforce freshness at the gateway or have the backend verify credential version claims if the threat model demands it.
- **Backend verifies client HMAC directly:** the backend and every replica must receive revocation state. Proxy rewrites of method/raw URI/body can cause 401 MAC mismatches; distinguish these from `revoked_key` in telemetry.
- **Gateway re-signs requests:** the gateway→backend key has an independent revocation lifecycle from client→gateway keys. If the **gateway key** leaks or is revoked, the backend must reject it even if forwarded client/tenant claims look valid.
- **Multi-tenant/multi-client:** never use Internet-supplied tenant headers to choose which key to revoke; targets come from the verified registry via authorized control-plane actions. Events must bind owner/scope to avoid accidentally revoking another tenant's credentials.
- **Key rotation:** keep separate logs for old/new key IDs; once the old key is revoked, signed requests using it must fail while requests using the active new key succeed if other checks pass.

### 7.1. Cache TTL and Freshness Policies

Relying solely on a 5-minute TTL leaves nearly a 5-minute window where a verifier may remain unaware of revocation, depending on cache timing and entry age. Invalidation events lower typical latency yet **offer no guarantee** when consumers disconnect.

Choose a policy matching risk tolerance:

| Policy | Characteristics | Limitations |
|---|---|---|
| Query authoritative registry per authentication | Strong revocation enforcement if store and sync protocol support it | Higher latency, availability dependency |
| Short cache + event invalidation/version | Low latency, common operationally | Stale window exists; must measure, alert, and handle missed events |
| Cache with minimum epoch/version freshness and fail-closed | Verifier rejects if required freshness cannot be proven | Must manage trusted epochs/tokens/versions and disconnect policy |
| Gateway as single verification point with trusted backend | Centralizes client key enforcement at ingress | Gateway becomes critical; backend must authenticate gateway and bind claims |

When rapid revocation is required, never treat "event published" or "dashboard green" as a substitute for verifying which version verifiers actively enforce. Define SLOs like P99 propagation latency per credential kind/hop, measured from commit to valid ack, and alert when any node lags or drops offline.

## 8. Protecting Audit Reliability and Integrity

Revocation audits are security assets, yet the audit system itself can suffer attacks or faults. Account for scenarios such as:

- An operator with revocation rights trying to delete audit events afterward.
- A compromised app injecting fake `credential.revoked` events or altering `actorId`.
- An event bus duplicating, reordering, or dropping messages.
- Clock skew across nodes making timelines appear inconsistent.
- Audit backend overload causing pipeline event loss.
- Free-form logs injected with CR/LF or forged JSON fields from user data.

**Appropriate controls:**

1. Isolate security audit store permissions from accounts managing credentials. Apps generally get **append/insert-only** access, operators get scoped read access, and edits/deletes require extraordinary controls.
2. Use consistent transactions with an outbox for critical administrative events. Consumers must be idempotent and reject version regressions.
3. Consider append-only/WORM storage, signed checkpoints, or **hash chaining**—e.g., `H_n = SHA-256(H_(n-1) || canonicalEventBytes_n)`. Specify canonical serialization and an independent checkpoint anchor. A bare hash chain **does not guarantee absolute immutability** if an attacker can rewrite the whole chain and terminal hash.
4. Synchronize clocks reliably; record authoritative DB/control-plane timestamps alongside node observation times. Account for skew and rely on event/version ordering rather than timestamps alone across systems.
5. Enforce retention, RBAC, encryption at rest/in transit, incident investigation workflows, and policy-compliant deletion. Never retain request-level logs indefinitely simply by calling them "audit."
6. Configure fixed-schema JSON logs and sanitize untrusted input; never concatenate unvalidated headers into free-form log lines. For authoritative audits, never mark an event succeeded if persistence fails or hasn't committed.

### 8.1. Should Revocation Proceed If the Audit System Fails?

Separate two pipelines:

- **State change + durable audit/outbox:** one atomic unit. If mandatory auditing fails to persist, the revocation transaction **must not report success**, accompanied by an emergency procedure for blocking compromised credentials if audit infrastructure fails.
- **Shipping logs/events to SIEM or analytics post-commit:** retry asynchronously from the outbox; losing SIEM connectivity must never revert a revoked credential to `ACTIVE`. Alert on backlog, lag, and near-full outboxes.
- **Request-level security telemetry:** when a log sink slows down, use bounded queues, policy-approved sampling, or fallback channels—never let logger failures make the verifier skip revocation checks. If organizational policy mandates complete auditing of every authentication decision, design the system explicitly to satisfy that requirement.

Do not turn every audit-sink failure into HTTP 401, as it is not a credential error. On admin revocations, DB commit failures return server errors with internal traces; on HMAC requests, unknown credential state must **fail closed** rather than defaulting to `ACTIVE`.

## 9. Preventing Secret and Sensitive Data Leaks in Audits

Data classification table:

| Data | Durable Audit | Routine Logs / Metrics | Public Response |
|---|---|---|---|
| Internal credential ID | Yes, with RBAC and retention | Pseudonym if needed | No |
| `keyId` | Optional per access policy | Prefer hidden/encrypted or keyed pseudonym | Never reveal key status |
| Verified tenant/client | Yes in access-controlled store | Per separate policy; bound cardinality | Never echo sensitive data unnecessarily |
| Revoke actor, approval, ticket, reason code | Yes in control-plane audit | Usually trace/correlation only | No |
| Raw signature / expected HMAC | **No** | **No** | **No** |
| Shared secret, reusable secret hash, API token | **No** | **No** | **No** |
| Full canonical request and raw body | Avoid storing; if forensic proof is mandatory, use separate controlled mechanism | Never log sensitive data | No |
| Request nonce/timestamp | Raw nonce unnecessary in revocation records | Bucketed skew allowed; omit raw nonce | No |
| Event ID, decision outcome, state version | Yes | Optional | Public Request ID if policy permits |

For low-entropy or predictable key IDs, bare `SHA-256(keyId)` is weak anonymization due to dictionary guessing. When cross-system linkage without exposing original IDs is needed, use `HMAC(auditPseudonymKey, canonicalKeyId)` with a **dedicated, secured key**, governing pseudonym key lifecycle and access to reversal/mapping tables.

Ensure request IDs are generated or enforced at trusted ingress. If clients send `X-Request-Id`, validate/overwrite it to block log injection; correlation IDs are never authentication material.

## 10. Metrics, Alerts, and Gap-Detection Queries

Metrics should use **bounded reason codes**, route templates, and hops; never insert full key IDs, nonces, arbitrary tenants, or request IDs into high-cardinality labels.

Example metrics:

| Metric | Meaning | Alert Signal |
|---|---|---|
| `hmac_credential_revocations_total{kind,outcome}` | Applied/failed revocations | Abnormal revocation spikes or sustained failures |
| `hmac_revocation_propagation_seconds{hop}` | Commit to qualified ack latency | P95/P99 breaches SLO |
| `hmac_revocation_unacked_nodes{hop}` | Verifiers not yet on required version | Stale node or lost heartbeat |
| `hmac_auth_rejected_total{reason,hop}` | Requests rejected during auth | Spike in claimed revoked keys, replays, or invalid MACs |
| `hmac_auth_accepted_stale_version_total{hop}` | Success decisions using policy-outdated version | **High priority**; investigate enforcement |
| `hmac_revocation_outbox_backlog` | Events unpublished/unacked | Risk of prolonged propagation lag |
| `security_audit_write_failures_total` | Audit/transaction write failures | Evidence loss or blocked revocations |

### 10.1. Querying: "Did a Revoked Key Still Succeed?"

Suppose authentication decision telemetry records `verifiedCredentialId` for **successful authentications**, `decisionAt`, and `stateVersion`. Join against `credential.revoked` events:

```sql
-- Illustrative SQL; timestamps across systems must be synchronized and checked for skew.
SELECT
    a.request_id,
    a.verifier_id,
    a.decision_at,
    a.state_version,
    r.committed_at AS revoked_at,
    r.new_version
FROM auth_decision_audit AS a
JOIN credential_revocation_audit AS r
  ON a.verified_credential_id = r.credential_id
WHERE a.decision = 'ACCEPTED'
  AND a.decision_at >= r.committed_at
  AND a.state_version < r.new_version;
```

This query surfaces **candidates for investigation**, not conclusive proof of bypass: clock skew, delayed batch ingestion, permitted race windows, requests verified before commit whose decision logged late, or differing version semantics can cause false positives. Check authoritative timestamps, "accepted" criteria, and in-flight policies before concluding a bypass occurred.

Strong policies can mandate **zero new `ACCEPTED` outcomes** with `stateVersion < revokedVersion` once all verifiers ack. Audits must then explicitly record the verifier set, ack timestamps, deadlines, and node health—never mask an offline node by counting only heartbeating nodes.

## 11. Testing Audit Revocation

Test both **revocation correctness** and **subsequent provability**. Use DB integration tests, mock secret stores, fake clocks, multiple verifier instances, and a gateway/proxy test harness.

| Scenario | Expected Result | Required Audit Evidence |
|---|---|---|
| Authorized operator revokes ACTIVE key | DB transitions to `REVOKED`, version increments once | One `credential.revoked` event linking actor, approval, target, version |
| Operator lacks tenant permission | Key unchanged | Admin request denied in security channel; no `revoked` event emitted |
| Mandatory approval missing | Not executed | Request/denial audited; no committed revocation |
| Two operators concurrently revoke same key | Single `ACTIVE → REVOKED` transition | One state-transition event; duplicate command does not bump version needlessly |
| Outbox insert fails mid-transaction | DB rolls back; revocation fails | No orphaned `REVOKED` state |
| Publisher crashes after send, before marking | Redelivers; idempotent consumer | Version never rolls back/overwrites; accurate ack |
| Version=18 arrives after version=19 | State does not regress to older version | Outdated event detected/logged; local version remains 19 |
| Gateway B still caches ACTIVE post-revocation | Rejects/fails closed under strict freshness policy | Stale-version metric, lag event, or test proving non-acceptance |
| Key revoked yet request has valid HMAC from old secret | Generic 401; handler skipped | Internal reason `claimed_credential_revoked`; no verified client assigned |
| Registry/Redis unavailable | 503/5xx; never fails open | Dependency error; never mislogged as revoked/replay |
| Nonce replay with active key | 401; no business execution | Internal reason `nonce_replay`; credential state untouched |
| Client key revoked at gateway; backend checks gateway MAC | Gateway rejects before forwarding | Decision/event at gateway hop; zero new backend successes |
| Gateway key revoked at backend | Backend rejects gateway MAC despite plausible client claims | Accurate `credentialKind` and audience/hop |
| Rotate old/new key, revoke old | Old gets 401; new continues if authorized | Two distinct `credentialId`s; never logs "tenant revoked" |
| Public response for unknown/revoked/bad MAC | Identical status/challenge/error schema | Reason stays in internal audit only |
| Revoke command retried after timeout | Idempotent; no fake transition event | `commandId` links to original record |
| User enters newline in reason/ticket | Zero log injection | Allowlisted `reasonCode`, validated `ticketRef` |
| SIEM or audit shipping temporarily disconnected | Outbox retries and alerts; revocation not reverted | Backlog and recovery traceable |

### 11.1. Critical Assertions

Beyond HTTP status, verify:

1. **Atomicity:** after a successful revocation transaction, the DB holds the exact state/version and matching audit/outbox events. Forcing audit insert failure rolls back the transaction.
2. **Immutability:** routine operational accounts cannot `UPDATE`/`DELETE` audit rows; procedural corrections are recorded separately.
3. **Authorization:** a tenant A actor cannot revoke a tenant B credential even if knowing the credential ID.
4. **Freshness:** once revocation commits at version V, strict verifiers reject older versions; measure and bound lag windows under eventual consistency.
5. **Secrecy:** scan test logs, responses, and audit JSON to confirm zero shared secrets, raw signatures, expected MACs, full canonical requests, or raw bodies appear.
6. **Meaningful statuses:** revoked key → 401; missing permission post-auth → 403; nonce/credential store error → 5xx. Signature mismatches from proxy rewrites are categorized distinctly from revoked credentials in telemetry.
7. **Concurrency:** requests verifying concurrently with revocation obey defined in-flight policy, reflected via timestamps/versions/decision events.
8. **Durability:** restarts or publisher retries neither lose nor duplicate revocation effects, and audit chains/retention remain verifiable.

## 12. Lab: Auditing Partner Key Revocation

Assume a system with clients `partner-red` and `partner-blue`, each with its own HMAC key; a gateway verifies client signatures over a canonical request containing method, raw URI, timestamp/nonce headers, and body SHA-256. The gateway then re-signs requests to the backend using a separate gateway key. The API uses HTTPS, a shared Redis nonce store, and a DB credential store.

**Lab tasks:**

1. Create credential `partner-red-k1` as `ACTIVE` at version 7; send `POST /partner/orders` with valid HMAC, fresh timestamp, and unused nonce. Verify the handler receives the right client principal and tenant policy.
2. Issue a revoke command with `commandId`, `reasonCode=SUSPECTED_SECRET_EXPOSURE`, and valid approval. Inside one DB transaction, transition to `REVOKED`, version 8, inserting the audit and outbox events. Cross-check IDs, versions, and timestamps.
3. Run two gateway instances, one holding a stale key-state cache. Test propagation, version 8 ack, and the chosen stale-cache policy. Record `decisionAt`/`observedVersion` for effectiveness queries.
4. Sign a fresh request with a new nonce using the **old secret**. Verify a generic 401 response (with appropriate challenge) and no handler execution; logs record only `claimed_credential_revoked` because the signature did not authenticate a valid principal.
5. Test a repeated revoke command, two concurrent revoke commands, and a publisher crash after emitting the event. Prove version increments once and consumers ignore older versions.
6. Revoke the internal gateway key at the backend while keeping the client key active; separate audits at client → gateway vs. gateway → backend and confirm which side must reject.
7. Simulate registry or Redis nonce store outages: confirm fail-closed behavior, an infrastructure-appropriate response, and no misleading "client key revoked" log.

**Self-Check Questions:**

- What does a `credential.revoked` record prove, and what does it not yet prove?
- Why should `effectiveAt` and each gateway's `observedAt` never be conflated?
- Why must a request claiming a revoked key never be logged as coming from an **authenticated** client?
- Why must a cryptographically valid HMAC still receive 401 after revocation?
- Why does a transactional outbox require deduplication/idempotent consumers?
- When is a short cache TTL still insufficient for immediate revocation requirements?
- How do you investigate an `ACCEPTED` request occurring after `committedAt` without misattributing clock skew or in-flight races?
- Why can logging a plain hash of a predictable key ID still expose identity via dictionary guessing?
- Once a key is revoked, who should be authorized to view actor, approval, and tenant in the audit?

**Expected Outcome:** learners design an end-to-end evidence chain—**request → approval → revoke commit → outbox/propagation → authentication decision**—separating request-level logs from durable audits; trace events across gateway and backend; prove revocation boundaries; detect stale caches; and keep secrets and sensitive claims out of responses and uncontrolled logs.
