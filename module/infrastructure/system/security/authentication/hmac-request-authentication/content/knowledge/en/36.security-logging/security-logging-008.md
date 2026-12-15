# Audit Rotation: Auditing Lifecycle and Changes of HMAC Keys

## 1. What Problem Does Audit Rotation Solve?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients authenticate HTTP requests using **HMAC with a shared secret**. Signatures are computed over a **canonical request** agreed between client and server: method, URI/query, headers, and/or body digest. The verifier also checks timestamp/nonce against replay, key state, key rotation policy, proxy/gateway transformations, and client permissions after authentication.

Shared secrets have a lifecycle: provisioned, securely distributed, activated, replaced, retired, and revoked. A **rotation** is more than "swapping a secret value" in configuration. It is a **security-sensitive change affecting in-flight requests**, multiple services/clients, caches, gateways, and sometimes distinct tenants. Without an audit trail, operations teams struggle to answer:

- Who requested and who approved the key rotation? Which changes were actually applied?
- Which key was activated, which key started retiring, and which key was revoked?
- What is the effective time and acceptance overlap window for old/new keys?
- Why did `401` rates spike immediately after a rotation?
- Was a key activated outside procedure or accepted after being revoked?
- When one node or gateway updates slowly, which audit record pinpoints the offending change?

**Audit rotation** means producing a **structured, traceable, protected** audit history of HMAC key lifecycle changes. It differs from **log rotation** (rolling log files when full): log rotation manages log storage files, whereas audit rotation records key/secret changes. Both touch retention and durability, yet they must not be confused.

This lesson belongs to the **Security logging** chapter on the **Audit rotation** topic. After this lesson, learners will be able to:

1. Describe the HMAC key state machine and corresponding audit events.
2. Separate **key lifecycle** audits from per-request HTTP authentication logs and authorization denials.
3. Design audit schemas that never leak shared secrets, raw signatures, or signed data.
4. Persist audits and key metadata updates consistently using transactions/outboxes.
5. Track rotation across multiple instances/clients/gateways, handling rollbacks and emergency revocations.
6. Test traceability, completeness, resistance to forged logs, and effects on authentication/replay.

> **Scope:** Examples use Java and Spring Security in Spring Boot 3.x/Spring Security 6.x style. Key states, acceptance windows, and approval rules below form an **illustrative model**; production systems must establish their own key-management policies. No extra `SPECIAL_NOTE` applies to this lesson.

## 2. Distinguishing Three Event Types in an HMAC System

An application can emit three distinct event types during the same key change:

| Event Category | When Emitted | Questions Answered |
| --- | --- | --- |
| **Rotation/lifecycle audit** | Change in key state, acceptance schedule, or policy | Who changed which key, from what state to what state, when, and why? |
| **Authentication event** | Each time verifier accepts/rejects/errors on an HMAC signature | Did this request carry a valid key, canonical request, timestamp, and nonce? |
| **Authorization event** | Post-authentication check of endpoint/tenant/resource permissions | Is the authenticated identity permitted to perform this action? |

Example:

```text
2026-11-28 02:00 UTC  KEY_ACTIVATED          key_ref=key_v3
2026-11-28 02:00 UTC  KEY_RETIREMENT_STARTED key_ref=key_v2
2026-11-28 02:05 UTC  HMAC_AUTHN_SUCCEEDED   key_family_ref=fam_7d...
2026-11-28 02:05 UTC  AUTHZ_DENIED          policy_id=PAYMENT_CREATE
2026-11-28 04:00 UTC  KEY_REVOKED           key_ref=key_v2
```

These lines illustrate **timeline progression and event codes**, not a mandatory log format. Rotation audits are emitted **once per effective state change**, not repeated for every HTTP request. Conversely, authentication events may record verified key family/version stats without dumping key material.

When an HMAC request is valid yet lacks authority, the result is **authentication success and authorization denial (typically HTTP 403)**. Do not blame key rotation simply because it happened concurrently. When a request has a bad signature or revoked key, that is an authentication failure (**typically HTTP 401**), and rotation audits help explain the associated key change.

## 3. An Auditable Key Lifecycle Model

### 3.1. Key States and Acceptance Boundaries

A system may use the following states:

| State | Meaning | Does Verifier Accept It for New Requests? |
| --- | --- | --- |
| `STAGED` | New key version created and distributed per procedure, not yet permitted | **No**, except under an isolated, explicitly defined test mode |
| `ACTIVE` | Key permitted under current policy | **Yes**, once all HMAC/freshness/scope checks pass |
| `RETIRING` | Old key in transition window with an explicit stop deadline | **Possibly**, strictly within configured window and scope |
| `REVOKED` | Key revoked and unacceptable | **No** |
| `DESTROYED` (design-dependent) | Key material permanently destroyed/locked per procedure | **No**; metadata/audit retained per retention policy |

**Do not treat `RETIRING` as permitted indefinitely.** The verifier must check effective time, `acceptUntil` deadline, revocation status, key owner/scope, and policy version. Audits must make clear when the old key stops being accepted—not just state "rotated."

```mermaid
flowchart TD
    A["Create new key version"] --> B["STAGED"]
    B --> C{"Distribution / approval verified?"}
    C -- "Not yet" --> B
    C -- "Passed" --> D["ACTIVE"]
    D --> E["RETIRING"]
    E --> F["REVOKED"]
    B --> G["REVOKED: cancel unactivated key"]
    D --> H["REVOKED: emergency revoke"]
    F --> I["DESTROYED: if key material destruction exists"]
    H --> I
    G --> I
```

Every state transition edge should record at least: **authenticated actor**, authorization/approval, before/after state transition, key reference, effective timestamp, rotation ID, and audit event ID.

### 3.2. Do Not Collapse Every Step into `KEY_ROTATED`

A single `KEY_ROTATED` event code does not reveal whether the new key is ready or merely created. Event catalogs should distinguish:

| `event_action` | Actual Event | Notes |
| --- | --- | --- |
| `ROTATION_REQUESTED` | Key change request recorded | Has not yet changed keys accepted by verifier |
| `ROTATION_APPROVED` | Authorized principal approved request | Must record approval reference and distinct actor if dual control applies |
| `KEY_STAGED` | New key version stored in secure store | **Never** record key material in audit |
| `KEY_ACTIVATED` | New key becomes `ACTIVE` per policy | Record transition and effective time |
| `KEY_RETIREMENT_STARTED` | Old key moves to `RETIRING` | Record `acceptUntil` if applicable |
| `KEY_REVOKED` | Key no longer accepted | Distinguish planned retirement from emergency revocation via reason |
| `ROTATION_COMPLETED` | Rollout completion criteria confirmed | Do not infer solely from creating a new key |
| `ROTATION_FAILED` | Step failed before reaching expected state | Separate attempted vs. committed state |
| `ROTATION_CANCELLED` | Unapplied request intentionally cancelled | Must cite actor and approved reason |
| `ROTATION_POLICY_CHANGED` | Overlap duration, scope, or acceptance rules changed | Also a security-sensitive change |
| `EMERGENCY_KEY_REVOKED` | Key urgently revoked due to suspected leak/breach | Prioritize blocking usage system-wide |

One rotation can produce **multiple audit events** sharing a `rotation_id`, with each event naming the exact change that occurred.

## 4. Schema of a Rotation Audit Event

### 4.1. Recommended Fields

An event should follow a versioned, allowlisted schema:

| Field | Example | Security Notes |
| --- | --- | --- |
| `event_id` | Server-generated UUID | Used for idempotency/deduplication at audit sink |
| `event_version` | `1` | Audit schema version |
| `event_type` | `hmac.key_rotation` | Fixed event classification |
| `action` | `KEY_ACTIVATED` | Server-side enum, never verbatim user input |
| `outcome` | `SUCCEEDED`, `DENIED`, `FAILED` | **SUCCEEDED** means change committed; never log prior to DB commit |
| `rotation_id` | Opaque rotation identifier | Joins steps within a single rotation |
| `occurred_at` | Server UTC instant | When transition committed/took effect per contract |
| `actor_ref` | Authenticated operator principal or workload identity | Distinguishes humans vs. automation; never from untrusted headers |
| `actor_type` | `HUMAN`, `SERVICE`, `SCHEDULER` | Allowlisted value |
| `approval_ref` | Controlled change ticket/approval ID | Never dump sensitive ticket text |
| `key_ref` | Opaque key version reference | Never raw secrets or weak fingerprints |
| `key_family_ref` | Opaque family reference | Links key versions belonging to the same client/scope |
| `client_ref` | Registry opaque identity reference | Never self-asserted client ID prior to verification |
| `tenant_ref` | Controlled/sanitized tenant code | Only when needed for investigations and protected by audit read ACLs |
| `state_before` / `state_after` | `STAGED` → `ACTIVE` | Reflects actual state transition |
| `valid_from` / `accept_until` | UTC instants | Expresses allowed verification window |
| `policy_version` | `rotation-policy-v4` | Explains which policy governed the decision |
| `config_revision` | Monotonically increasing revision number | Reconciles control plane and data plane |
| `correlation_id` | Normalized Request ID/Trace ID | Links change job, gateway, and verifier |
| `reason_code` | `SCHEDULED_ROTATION`, `COMPROMISE_SUSPECTED` | Strictly from allowlist; confidential details stay in separate investigation system |
| `service` / `environment` | `hmac-key-control` / `prod` | Identifies emitting source |

Depending on scale, you can distinguish **`effective_at`** (intended activation time) from **`committed_at`** (when state persisted), without conflating them. A `ROTATION_REQUESTED` event may carry a future effective time; it **is not proof** that verifiers accepted the key at that instant.

### 4.2. Metadata-Only JSON Example

```json
{
  "event_type": "hmac.key_rotation",
  "event_version": 1,
  "event_id": "88f7c2b9-5139-4b54-abd9-d7413aa78f5c",
  "rotation_id": "rot-e4a0",
  "action": "KEY_ACTIVATED",
  "outcome": "SUCCEEDED",
  "occurred_at": "2026-11-28T02:00:00Z",
  "actor_type": "SERVICE",
  "actor_ref": "svc-rotation-controller",
  "approval_ref": "change-1842",
  "key_family_ref": "family_7c91",
  "key_ref": "key_version_004",
  "client_ref": "client_349a",
  "state_before": "STAGED",
  "state_after": "ACTIVE",
  "policy_version": "rotation-policy-v4",
  "config_revision": 187,
  "reason_code": "SCHEDULED_ROTATION",
  "service": "hmac-key-control",
  "environment": "prod"
}
```

All IDs here are synthetic illustrative values. Specifically, `key_ref` must be an **opaque reference** permitted by audit policy, containing no secrets and acting as no credential. Never embed raw key material in field names, trace IDs, exception messages, metric labels, or URLs.

### 4.3. Values That Must Never Be Logged

- Old or new HMAC shared secrets, decrypted key material, wrapped/encrypted secret blobs, and key-derivation inputs.
- Request HMAC signatures, expected signatures, full canonical requests, or raw request bodies holding business data.
- Secret delivery contents: key provisioning responses to clients, vault access tokens, internal paths containing secrets, config exports holding credentials.
- Raw nonces, raw `Authorization` headers, session cookies, and untrusted forwarded authentication assertions.
- Stack traces/exception messages that might expose key registry contents, secret-store requests, or sensitive tenant data.
- Full names of people/tenants/clients when an opaque reference suffices for auditing.

**Never log secrets expecting masking to catch them.** Design audit DTOs with allowlists at creation time, and test final JSON encoder outputs to block sensitive fields emitted by loggers or MDC.

## 5. Who Is Authorized to Rotate Keys, and Where Does Actor Identity Come From?

Rotation is a **control-plane** operation; the verifier processing daily HMAC requests sits in the **data plane**. A client holding a key to sign business API calls **is not automatically authorized to rotate** system keys.

| Actor | Example | Required Permission Check |
| --- | --- | --- |
| Operator | SRE/Security staff logged in via admin auth | Authorized to create/request/approve changes within scope |
| Rotation controller | Workload identity of key-rotation job | Scoped strictly to authorized key families/tenants and workflow steps |
| Key-owning client | Machine-to-machine service | Allowed self-service rotation API only if explicitly designed by policy |
| Auditor | Security/compliance reviewer | Read-only scoped audit access; cannot alter history |
| Emergency responder | Principal authorized for incident response | Controlled emergency revocation with post-incident review |

Principles:

1. **Authenticate actors via trusted control-plane mechanisms** (SSO/MFA, workload identity, mTLS, etc.). Never trust client-supplied `X-Operator-Id` or `X-Approved-By` headers from the Internet.
2. **Scope authorization by key family/tenant**: permission to rotate keys for tenant A must not affect tenant B's keys.
3. **Separation of duties** when risk warrants it: the requester must not be the approver; automation proceeds only with a valid approval.
4. **Log denied attempts too** using a reason code and minimal actor/reference without logging raw inputs.
5. **Never treat audit logs as authorization to change keys**: auditing is evidence; execution requires independent transaction and authorization enforcement.

For instance, an unauthorized rotation call must log `ROTATION_ACTIVATION_DENIED` or `ROTATION_REQUEST_DENIED`—**never** `KEY_ACTIVATED`. When control-plane authentication fails, the actor is unverified: leave `actor_ref` empty or set a policy-defined unattributed value.

### 5.1. HMAC and Non-Repudiation Limits

HMAC uses a **shared secret**: any party holding the same secret can compute a valid signature. An HMAC signature proves the request came from *some* holder of the key per contract, **not strong non-repudiation like a digital signature with a separately held private key**.

Therefore, auditing "which actor performed a rotation" must rely on **control-plane identity, approvals, trust boundaries, and log integrity**, not merely on a request having a valid HMAC. An event showing `actor_ref=alice` is worthless if copied from an unverified `X-User` header.

## 6. Safe Rotation Workflow and Mandatory Audit Milestones

### 6.1. Phase 1 — Request and Preparation

1. Confirm key family, client/tenant scope, rotation goal, and active policy.
2. Authenticate the requesting actor; enforce approval workflows per policy, such as two-person approval for sensitive changes.
3. Generate the new secret with approved entropy; store it in a controlled vault/KMS/secret store.
4. Assign a **new key ID/version**; never overwrite the old secret under the same ID if the protocol selects secrets by key ID.
5. Emit `ROTATION_REQUESTED`, `ROTATION_APPROVED`, and `KEY_STAGED` as each step actually commits.

Audits record **key metadata** and change tickets, never secret bytes or secret-delivery payloads. When distributing secrets to clients, use a separate TLS-secured, tightly access-controlled provisioning channel; audit only **delivery attempt/result metadata** as needed.

### 6.2. Phase 2 — Activating the New Key and Overlap

In a typical zero-downtime plan, the backend accepts the new key from an agreed effective time while moving the old key to `RETIRING` for a short, bounded overlap window.

```mermaid
gantt
    title Illustrative HMAC Key Acceptance Window
    dateFormat YYYY-MM-DD
    section Old key v2
    ACTIVE            :done, 2026-11-20, 8d
    RETIRING overlap  :active, 2026-11-28, 3d
    section New key v3
    STAGED            :done, 2026-11-26, 2d
    ACTIVE            :active, 2026-11-28, 7d
    section Audit milestones
    KEY_ACTIVATED     :milestone, 2026-11-28, 0d
    KEY_REVOKED (v2)  :milestone, 2026-12-01, 0d
```

Timelines in the diagram are illustrative only, not a prescribed overlap duration. Overlap length must reflect client rollout speed, clock skew, RTO, cache invalidation latency, and secret exposure risk.

Each transition must audit the **committed state**:

```text
KEY_ACTIVATED:
  key_ref = new_key_ref
  state_before = STAGED
  state_after = ACTIVE
  config_revision = 187

KEY_RETIREMENT_STARTED:
  key_ref = old_key_ref
  state_before = ACTIVE
  state_after = RETIRING
  accept_until = 2026-12-01T02:00:00Z
  config_revision = 187
```

Do not declare a rotation complete simply because the new key is `ACTIVE`. While clients still rely on the old key, the old key remains unrevoked, or gateways cache stale policies, rollout monitoring must continue.

### 6.3. Phase 3 — Stopping Acceptance of the Old Key

Before the deadline, track requests verified per key version/family via **bounded-cardinality metrics** and appropriate audit metadata. When the old key expires:

- Transition `RETIRING` → `REVOKED` (or equivalent).
- Emit `KEY_REVOKED` with exact timestamp and config revision.
- Invalidate verifier/gateway caches promptly via an adequately fast mechanism.
- Verify across backend instances that the old key is no longer accepted.
- Monitor `401`s post-revocation to catch straggler clients or missed configurations.

**Never accept a signature from a revoked key simply because the request timestamp predates revocation.** A client could replay an old request inside a timestamp/nonce window. Enforce validity/revocation policy at **verification time** alongside replay checks.

### 6.4. Emergency Revocation Differs from Scheduled Rotation

When shared-secret compromise is suspected, do not retain an overlap window by default just to "keep traffic smooth." Incident response may require immediate revocation, cluster-wide policy updates, and disabling gateway bypasses.

Audits should distinguish:

- `reason_code=COMPROMISE_SUSPECTED` or a safe internal incident code.
- Who triggered the emergency procedure, when, and under which policy/approval.
- `effective_at`, `config_revision`, and when each region confirmed enforcement.
- Impacted clients/key families and unverified events during the incident window.

Do not embed forensic details or leaked secret fragments directly inside routine audit events. Link to an access-controlled incident record when needed.

## 7. Consistency Between State Changes and Audits

### 7.1. The "Logged Key Rotation Without Database Change" Bug

Unsafe example:

```java
auditLogger.info("KEY_ACTIVATED");
keyRepository.activate(newKeyId); // Might fail or roll back
```

If the key update fails, the audit claims success even though nothing committed. The reverse order is also dangerous:

```java
keyRepository.activate(newKeyId);
auditLogger.info("KEY_ACTIVATED"); // Lost if process crashes
```

If the process crashes after commit before logging, a security change exists **with no audit record**.

### 7.2. Transactional Outbox

When key metadata and the audit outbox reside in the **same database supporting real transactions**, both can update atomically:

```mermaid
flowchart LR
    A["Rotation service / policy check"] --> B["DB transaction"]
    B --> C["Update key metadata & revision"]
    B --> D["Insert audit outbox event"]
    C --> E["COMMIT same transaction"]
    D --> E
    E --> F["Outbox dispatcher"]
    F --> G["Audit sink: append-only / durable"]
    G --> H["Reader/Alert/Compliance"]
```

Transaction commit guarantees: **whenever metadata changes commit, the corresponding event is durably recorded in the outbox**. A publisher then relays events to the audit sink:

- The publisher retries when the sink fails, keeping events marked undelivered.
- Real-world delivery is usually **at-least-once**, since a publisher can crash after sending but before marking sent.
- The audit sink/consumer uses unique `event_id` to **deduplicate**, never assuming idealized "exactly-once" delivery.
- Outbox records must not be deleted prior to durable acknowledgment/retention rules.
- When key material lives in an **external vault outside the database**, a single DB transaction does not cover vault creation/rotation. Design a **workflow/saga + reconciliation** across vault state, metadata, revision, and audit; emit "activated" only when defined commit conditions actually hold.

**A `SUCCEEDED` event must describe a committed transition**, while a rejected/rolled-back attempt emits a separate `DENIED`/`FAILED` event. Never log `SUCCEEDED` inside a transaction that later rolls back, nor emit it to an external logger before commit.

### 7.3. Failure Events and Transaction Rollbacks

A rolled-back transaction erases any outbox insert inside that transaction. Consequently, audits for **rejected attempts** or **failed transactions** must be recorded **after learning of the failure**, via a separate audit channel with an explicit policy (e.g., an isolated transaction with minimal metadata).

Do not mark an error-auditing method `@Transactional` if it joins the rolling-back transaction and still expects the event to survive. Never swallow errors and return HTTP 200 if auditing fails; define **fail-closed** rules for key control and emergency procedures when the audit sink is unavailable.

## 8. Java/Spring: Example Updating State and Saving to Audit Outbox

This example focuses on **metadata transitions and auditing**. Vault/KMS secret generation/distribution, operator authentication, approval checks, and gateway propagation are independent components. The interfaces below define minimal contracts implementable with Spring Data/JPA/JDBC.

### 8.1. Models and Repository Interfaces

```java
import java.time.Instant;
import java.util.UUID;

enum HmacKeyState {
    STAGED, ACTIVE, RETIRING, REVOKED
}

record HmacKeyMetadata(
    String keyRef,
    String keyFamilyRef,
    HmacKeyState state,
    long revision
) {}

record TrustedRotationActor(
    String actorRef,
    boolean canActivate,
    String approvedChangeRef
) {}

record ActivateRotationCommand(
    String rotationId,
    String oldKeyRef,
    String newKeyRef,
    Instant oldKeyAcceptUntil
) {}

record RotationAuditOutboxEvent(
    UUID eventId,
    String rotationId,
    String action,
    String outcome,
    String actorRef,
    String approvalRef,
    String keyRef,
    String keyFamilyRef,
    HmacKeyState stateBefore,
    HmacKeyState stateAfter,
    long configRevision,
    Instant occurredAt
) {}

interface HmacKeyMetadataRepository {
    // Database adapter holds row lock or CAS inside the transaction.
    HmacKeyMetadata lockByRef(String keyRef);
    void changeState(String keyRef, HmacKeyState next, long newRevision);
}

interface RotationAuditOutboxRepository {
    // Same transaction/database as key metadata.
    void insert(RotationAuditOutboxEvent event);
}
```

Note: `oldKeyAcceptUntil` is a policy-calculated/approved deadline; the code below omits persisting the deadline field since that depends on storage schema. In production systems, persist the deadline and key state atomically; the audit must reflect the same policy/effective time, not just state names.

### 8.2. Activating a New Key Version Use Case

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ActivateHmacRotationService {

    private final HmacKeyMetadataRepository keys;
    private final RotationAuditOutboxRepository outbox;
    private final Clock clock;

    public ActivateHmacRotationService(
        HmacKeyMetadataRepository keys,
        RotationAuditOutboxRepository outbox,
        Clock clock
    ) {
        this.keys = keys;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public void activate(
        ActivateRotationCommand command,
        TrustedRotationActor actor
    ) {
        if (actor == null || !actor.canActivate()) {
            throw new AccessDeniedException("Rotation denied");
        }
        // In a real app: verify approval_ref, rotation_id,
        // key-family scope, and idempotency record from control plane.
        if (actor.approvedChangeRef() == null) {
            throw new AccessDeniedException("Approval required");
        }

        HmacKeyMetadata oldKey = keys.lockByRef(command.oldKeyRef());
        HmacKeyMetadata newKey = keys.lockByRef(command.newKeyRef());

        if (!oldKey.keyFamilyRef().equals(newKey.keyFamilyRef()) ||
            oldKey.state() != HmacKeyState.ACTIVE ||
            newKey.state() != HmacKeyState.STAGED) {
            throw new IllegalStateException(
                "Invalid HMAC key rotation state"
            );
        }

        long revision =
            Math.max(oldKey.revision(), newKey.revision()) + 1;
        Instant now = clock.instant();

        // Adapter must simultaneously persist the approved acceptUntil.
        keys.changeState(newKey.keyRef(), HmacKeyState.ACTIVE, revision);
        keys.changeState(oldKey.keyRef(), HmacKeyState.RETIRING, revision);

        outbox.insert(new RotationAuditOutboxEvent(
            UUID.randomUUID(),
            command.rotationId(),
            "KEY_ACTIVATED",
            "SUCCEEDED",
            actor.actorRef(),
            actor.approvedChangeRef(),
            newKey.keyRef(),
            newKey.keyFamilyRef(),
            HmacKeyState.STAGED,
            HmacKeyState.ACTIVE,
            revision,
            now
        ));
        outbox.insert(new RotationAuditOutboxEvent(
            UUID.randomUUID(),
            command.rotationId(),
            "KEY_RETIREMENT_STARTED",
            "SUCCEEDED",
            actor.actorRef(),
            actor.approvedChangeRef(),
            oldKey.keyRef(),
            oldKey.keyFamilyRef(),
            HmacKeyState.ACTIVE,
            HmacKeyState.RETIRING,
            revision,
            now
        ));
    }
}
```

**Mandatory implementation notes** for this example:

1. `@Transactional` protects atomicity only when key metadata and outbox repositories **share the same transaction manager/database**, and the adapter actually locks rows or uses CAS with revision checks. Without row locking/CAS, concurrent rotation requests can overwrite each other.
2. `lockByRef(...)` and `changeState(...)` are **example abstractions**, not built-in Spring Data methods. Locking order should be consistent or backed by appropriate deadlock retries.
3. The illustrative snippet does not persist `acceptUntil`. Production systems must validate the deadline, persist it in the same transaction, and include it in the audit event. Never deploy this literal snippet to production without that step.
4. `TrustedRotationActor` must be built strictly from verified control-plane authentication and authorization, never bound directly from a JSON request. `approvedChangeRef` is not valid merely by being non-null; validate the real approval, actor, expiry, and scope.
5. `rotationId` needs **idempotency uniqueness** and policies preventing retries from emitting duplicate activations/outbox events. A unique constraint or state-transition guard is required; this example focuses on the happy path.
6. Audits record only **key references/metadata**, with zero secret fields. Access to the event/audit store still requires RBAC, retention, and redaction.
7. If the transaction rolls back on any error, both state updates and outbox inserts must roll back. `ROTATION_FAILED` events for investigation must be recorded outside the failed transaction per design policy.

### 8.3. Dispatching Audit Events from the Outbox

A dispatcher reads unshipped outbox rows, serializes them as allowlisted JSON, and sends them to the audit sink:

```text
for each unshipped event ordered by stable cursor:
  publish(event.event_id, allowlisted_json)
  await durable acknowledgement
  mark event as delivered (or advance cursor) in DB

on delivery failure:
  keep event pending
  record internal error metric without secret
  retry with bounded backoff and dead-letter policy
```

This is delivery-protocol pseudocode. Never call `delete(event)` right after an async enqueue before receiving a durable acknowledgment. Because events may redeliver, the audit consumer must **deduplicate by `event_id`**. Cross-partition/instance ordering is not automatic; to reconstruct a key family's timeline, rely on `config_revision`, `rotation_id`, and trusted `committed_at` rather than collector ingestion timestamps alone.

## 9. Auditing Across Backend Instances, Gateways, and Caches

An HMAC architecture typically has multiple layers caching keys and policies:

```mermaid
flowchart TD
    A["Control plane: rotate key metadata + outbox"] --> B["Key registry / secret store"]
    B --> C["Key cache of verifier node A"]
    B --> D["Key cache of verifier node B"]
    B --> E["Gateway HMAC verifier (if any)"]
    A --> F["Rotation audit + config revision"]
    C --> G["HTTP authn events / key accept metrics"]
    D --> G
    E --> G
    G --> H["Compare adoption, 401 errors, stale-key alerts"]
    F --> H
```

### 9.1. Control-Plane Commit Differs from Data-Plane Propagation

`KEY_REVOKED` in the control plane **does not prove** every verifier node has stopped accepting the old key. A node with a stale cache or lost connectivity can continue trusting old data if invalidation is loose.

Track two layers via audits and telemetry:

- **Lifecycle state committed:** Key changed state in the registry; event carries revision and commit timestamp.
- **Propagation observed:** Each critical component loaded/applied the new revision, or expired cache under strict policy.

For example, a `KEY_POLICY_REVISION_APPLIED` event at a verifier/gateway must emit only after the node **actually applies** the revision, not upon merely receiving a notification. When near-instant revocation is required, the policy must shrink/invalidate caches, query directly, or fail closed if key freshness cannot be proven.

### 9.2. Key IDs and Canonical Requests Behind Proxies

A client sends `X-Hmac-Key-Id` and signature, yet a gateway may alter the URI, `Host`, header casing, signed-header values, or body. Do not conclude "key rotation broke" from a `401` spike if canonicalization actually drifted between client and backend.

Investigations should correlate:

1. Rotation ID and key-family revision.
2. Canonical request version used by client and backend.
3. Route template and trusted request ID across the gateway.
4. Key version **verified** by the verifier or masked candidate key in rejection events.
5. Distinct reasons: `SIGNATURE_INVALID`, `KEY_NOT_ACCEPTED`, `TIMESTAMP_OUT_OF_WINDOW`, or `NONCE_REPLAY`.

Never log raw full canonical requests or raw signed headers for debugging, especially when they carry sensitive queries/bodies. Use test vectors in non-production environments and metrics/opaque references in production.

### 9.3. Rotation and Replay Protection Are Independent Policies

During overlap, both old and new keys may be accepted by the verifier. The system must still:

- Verify timestamp/nonce on **every request**.
- Use a nonce store with **atomic check-and-record** across all instances.
- Define nonce scope explicitly (typically per client/key per contract).
- Never flush the nonce store solely because key rotation occurred if doing so allows replaying requests signed under the old window.
- Consider cases where the new key shares the same client identity: duplicate requests could be signed under two different keys; a per-key replay cache does not replace **business idempotency/deduplication** on writes.

Audit rotation is not an anti-replay store. A request rejected for `NONCE_REPLAY` is an **authentication event**, whereas changing a key is a **lifecycle event**; keep them distinct so alerts point to the right root cause.

## 10. Protecting Audit Trail Integrity

### 10.1. Append-Only, Retention, and Access Control

Key lifecycle audits are especially sensitive: they reveal key-family structures, rotation schedules, and access-control changes. You should:

- Keep audits **append-only** at the business layer; corrections/cancellations emit compensating events or new records rather than silently editing old records.
- Segregate permissions across operators, auditors, secret-store administrators, and logging-pipeline admins.
- Encrypt in transit and at rest with explicit retention aligned to organizational policy.
- Restrict exports/downloads, queries, and searches by tenant/scope.
- Support detecting missing, out-of-order, or altered events matching compliance/risk requirements.
- Never rely on ephemeral local pod/container files as the sole audit source.

For stronger integrity guarantees, use immutable storage, hash chains, or signatures issued by a **separate audit system** anchored/checkpointed independently. A **bare hash chain** alone cannot stop someone with permission to rewrite the entire chain and recompute hashes without an external anchor/trust boundary.

### 10.2. Audit Events Are Not Credentials

A `KEY_ACTIVATED` log event does not authorize a verifier to accept a key outside policy. The data plane must still check current key state, effective time, client scope, signature, and replay. Never use "an activation event exists in logs" to **bypass key registry checks**.

Similarly, a service authorized to write audit events does not automatically hold permission to rotate keys. If an event publisher is compromised, it might emit fake events yet must be unable to mutate key state; reconcile committed state against audit history regularly.

### 10.3. Periodic Reconciliation

A reconciliation process can cross-check:

| Data Source | What Is Reconciled |
| --- | --- |
| Key registry | Current state/revision of each key family |
| Rotation metadata | Rotation ID, approvals, effective time, deadline |
| Audit outbox | Does an event exist for every committed transition? |
| Audit sink | Are all `event_id`s from the outbox present without tampering or gaps? |
| Gateway/verifier telemetry | Applied revisions, count of old-key acceptances post-revocation |
| Client adoption metrics | Migration progress from old key to new key |

When metadata shows a newer revision lacking a matching audit event, flag an audit incident for investigation; never fabricate a backdated `KEY_ACTIVATED` event pretending it fired on time. If backfilling is required, emit a distinct `AUDIT_GAP_RECONCILED` event linking evidence and the performing actor.

## 11. Edge Cases: Rollback, Retries, Concurrency, and Incidents

### 11.1. Rollback Is Not "Restoring the Old Secret"

If a new key causes errors because client rollout is incomplete, you may need to pause activation, extend overlap **if policy permits**, or shift traffic per incident plans. However:

- Keys marked **compromised/revoked** must never be auto-reactivated for rollback.
- Any deadline or state change requires a new audit transition, approver, and reason.
- Never overwrite an old activation event from `SUCCEEDED` to `FAILED` to "erase history."
- If rolling back requires creating another key version, execute it as a new rotation with its own rotation ID and state transitions.

### 11.2. Retries Must Be Idempotent

The control plane may time out after transaction commit, prompting admin clients to retry the same request. Without a `rotation_id`/idempotency key and state checks, retries could mint extra key versions, double-log audits, or corrupt overlap windows.

Design:

- Enforce unique constraints on rotation requests by scope and idempotency key.
- On retry, return the state/reference of the already-committed operation instead of emitting new activation events.
- If a command carries different parameters under the same idempotency key, reject the conflict rather than rewriting history.
- Audit retry attempts only when operationally necessary, never duplicating **business transition events**.

### 11.3. Two Operators Rotating the Same Key Family Concurrently

If two threads both observe the old key as `ACTIVE`, each might try activating a different new key. Use row locks/CAS, config revisions, or controlled leases. The losing thread records `DENIED`/`FAILED` in the appropriate channel—never `SUCCEEDED` for an uncommitted transition.

Never rely on an in-memory mutex on one instance assuming it serializes rotation cluster-wide. Monotonic versions and transition logs enable post-hoc race detection.

### 11.4. Clock Skew, Effective Time, and Event Order

Client anti-replay timestamps are not the clock determining when key rotation committed. Event `occurred_at` must use a trusted server clock; transaction revisions/sequence numbers provide a better ordering source across nodes with clock skew.

If a job schedules `effective_at` in the future, distinguish:

- `ROTATION_SCHEDULED` — merely scheduled.
- `KEY_ACTIVATED` — activation actually in effect per policy.

A log collector may receive events late or out of order; auditors should examine `rotation_id`, `config_revision`, and commit/effective timestamps rather than sorting solely by collector arrival time.

## 12. Testing Audit Rotation from Service to Verifier

### 12.1. Business and Audit Test Matrix

| Scenario | Expected Key State/Authorization | Expected Rotation Audit |
| --- | --- | --- |
| Authorized operator requests rotation | Accepted key unchanged | `ROTATION_REQUESTED` once |
| Request requires approval but lacks it | Not activated | Denied/attempt event, no `KEY_ACTIVATED` |
| Approved job stages new version | New key `STAGED`, not yet accepted | Committed `KEY_STAGED` |
| Activate new key succeeds | New `ACTIVE`; old `RETIRING` with deadline | `KEY_ACTIVATED` + `KEY_RETIREMENT_STARTED`, sharing rotation ID/revision |
| State update transaction fails/rolls back | Old state unchanged | **No** committed success outbox event; separate failure audit if policy requires |
| Outbox publisher redelivers an event | State unchanged | Audit sink displays single logical event per `event_id` |
| Two operators activate concurrently | Exactly one valid transition per version | No two conflicting success transitions |
| Retry same rotation ID after timeout | No extra keys/transitions created | No new business success event |
| Old key expires and is revoked | Old key rejected by verifier | `KEY_REVOKED` with accurate metadata |
| Node cache lacks revocation revision | Detected and handled per fail-safe policy | Alert on propagation lag and stale revision |
| Compromise-driven rotation | Overlap not extended arbitrarily | `EMERGENCY_KEY_REVOKED`, actor/incident ref |
| Rollback requested on revoked key | Not auto-reactivated | Audited denial or new rotation workflow |
| Valid HMAC, client lacks authority | HMAC succeeds, HTTP 403 | Authentication/authorization events, **not** rotation failure |
| Invalid HMAC due to proxy URI rewrite | HTTP 401 or gateway error per contract | No fabricated lifecycle event; authn signature error observed |
| Nonce replay during overlap | Replayed request rejected | Authentication replay event, no false key rotation log |
| Secret sentinel injected into input | Audit contains no secret | Redaction/allowlist test PASS |
| Audit sink disrupted | Outbox remains pending/retrying | Monitoring/audit-delivery error per policy |

### 12.2. Testing Transitions and Outbox Atomicity

Conceptual test with JUnit/Spring transaction testing:

```java
@Test
void activationCommitsTwoTransitionsAndTwoOutboxEvents() {
    // given: old ACTIVE, new STAGED, valid approval
    rotationService.activate(command, trustedActor);

    assertThat(keyStore.stateOf(command.newKeyRef()))
        .isEqualTo(HmacKeyState.ACTIVE);
    assertThat(keyStore.stateOf(command.oldKeyRef()))
        .isEqualTo(HmacKeyState.RETIRING);

    assertThat(outbox.eventsFor(command.rotationId()))
        .extracting(RotationAuditOutboxEvent::action)
        .containsExactlyInAnyOrder(
            "KEY_ACTIVATED", "KEY_RETIREMENT_STARTED"
        );
}
```

This snippet belongs to a test class with project-defined fixtures `rotationService`, `keyStore`, `outbox`, `command`, and `trustedActor`. Tests **must run against real DB transactions** and check post-commit state rather than mocking repositories and assuming atomicity. If a test class uses auto-rolling-back `@Transactional`, run a real transaction boundary or `TestTransaction`/post-commit check to prove outbox durability.

A rollback test must simulate `outbox.insert(...)` failing and verify **no new key state committed**; a post-commit crash test must simulate dispatcher failure and confirm the outbox record persists for retry.

### 12.3. Sentinel Check: Secrets Never Appear in Any Event

Create a synthetic secret with an identifiable sentinel:

```text
SECRET_MATERIAL_DO_NOT_LOG_ROTATION_TEST
EXPECTED_HMAC_SIGNATURE_DO_NOT_LOG
RAW_BODY_WITH_PRIVATE_DATA_DO_NOT_LOG
```

Have the fixture provide the secret via the vault adapter, run rotation, and capture **serialized audit events from the final encoder**. Assertions should confirm:

- No secret/signed request body/signature appears in event payloads, MDC, exception messages, or transport headers sent to the audit sink.
- Key references in events are opaque IDs, not secrets or secret substrings.
- Actor comes from the trusted control-plane principal, never an unverified `X-Operator` header.
- Denied events never claim success/approval when operations are rejected.
- Under concurrent rotation jobs, each committed state transition has a matching audit event and consistent `config_revision`.
- When the publisher retries, the audit sink deduplicates accurately by `event_id`.

### 12.4. End-to-End Across Gateway and Data Plane

A robust integration test should:

1. Issue a new key through the audited provisioning workflow.
2. Verify requests signed with the `STAGED` key are rejected.
3. After activation, verify requests signed with the new key succeed when timestamp/nonce and permissions are valid.
4. During overlap, verify the old key works strictly within its window.
5. Post-revocation, verify the old key is rejected across **all verifier/gateway instances**, including newly restarted or cached nodes.
6. Correlate rotation events, policy revisions, authentication success/rejection metrics, and 401/403 responses.
7. Repeat through a path-rewriting/header-normalizing proxy to separate canonicalization errors from key lifecycle errors.
8. Confirm 403 insufficient-authority errors never emit `KEY_REVOKED` or `ROTATION_FAILED`.

Never rely solely on `@WithMockUser` to conclude the HMAC verifier works: it can inject an `Authentication` without executing signature verification. Use real HMAC test vectors with fixture secrets, fixed canonical requests, controlled clocks, and an atomic test nonce store.

## 13. Alerting and Post-Rotation Operations

A rotation dashboard should display two data groups:

**Control plane:** Rotation counts by state, durations from request → approve → activate → revoke, overdue deadlines, outbox/delivery errors, percentage of nodes running the latest config revision.

**Data plane:** HMAC authentication success/failure rates by sanitized key family/version, `KEY_NOT_ACCEPTED` post-revocation, `SIGNATURE_INVALID` post-gateway deploy, `NONCE_REPLAY`, and 401/403s by route template.

Useful alerts:

| Alert | Signal | Investigation Action |
| --- | --- | --- |
| Old key accepted after revoke | Authn success on a `REVOKED` key version | Check caches, data-plane revisions, gateway bypasses, and effective-time rules |
| Rotation without approval | Transition lacks valid approval | Inspect control-plane workflow and rotation controller permissions |
| Pending outbox too long | Committed event lacks durable ack | Inspect publisher, sink, queues, and retention |
| Revision propagation lag | Gateway/node has not applied target revision | Check cache invalidation, registry connectivity, and fail-safe policy |
| Surge in signature failures after activation | Spike in `SIGNATURE_INVALID` | Check client rollout, key ID, canonicalization, and body/proxy transforms |
| Unexpected 403 after rotation | Authn succeeds yet `AUTHZ_DENIED` rises | Check key→client authority mappings, tenant scopes, and permission caches |
| Late or missing revoke | `RETIRING` key past `acceptUntil` | Check scheduler, policy, and data-plane acceptance logic |

Never use raw key IDs, nonces, request IDs, or client-supplied URIs as unbounded metric labels. Use `key_family_ref`/`policy_version` within cardinality limits and restrict telemetry access.

### 13.1. When an Audit Gap Is Detected

If a state changed yet an event is missing:

1. Pause new automated rotations if policy/risk warrants it.
2. Inspect the outbox, transaction logs, registry revisions, secret-store audits, and publisher status.
3. Reconcile timestamp, actor, approval, key family, and revision using authoritative sources.
4. Emit a new **reconciliation event** citing evidence references and outcome—never fabricate the original event as if emitted on time.
5. Remediate the root cause and monitor until event delivery/retention recover.

For suspected compromise incidents, prioritize blocking use of the exposed key; never delay revocation waiting for a text logger to recover. Behavior when the audit store is unavailable must be decided upfront under change-control policies and break-glass procedures.

## 14. Audit Rotation Design Checklist

1. **Separate concepts:** Key rotation auditing differs from log rotation; lifecycle events differ from authentication/authorization events.
2. **Define the state machine:** `STAGED`, `ACTIVE`, `RETIRING`, `REVOKED` with allowed transitions, deadlines/effective times, and emergency revocation policies.
3. **Establish trusted actors and approvals:** Control-plane RBAC/authn, tenant scoping, separation of duties, and events for denied attempts.
4. **Use an allowlisted schema:** `event_id`, `rotation_id`, `action`, `outcome`, `key_ref`, `state_before`/`state_after`, revision, and timestamp; never log secrets.
5. **Persist state and audits atomically where possible:** Use same-DB transactions/outboxes, idempotency, and deduplication; reconcile when the secret store is external.
6. **Reconcile control plane and data plane:** Track revision rollout, stale caches, gateways, and when the old key truly stops being accepted.
7. **Never weaken replay protection:** Timestamp/nonce checks remain mandatory on every request and every permitted key during overlap across all instances.
8. **Distinguish 401 vs. 403 accurately:** Unacceptable keys/bad signatures are authentication failures; valid HMAC lacking permission is an authorization denial.
9. **Protect the audit trail:** Append-only, RBAC, encryption, retention, missing/tampered event detection, and verifying final outputs omit sensitive data.
10. **Test hard scenarios:** Transaction rollbacks, publisher retries, concurrent rotations, denied approvals, emergency revocations, stale key caches, and gateway rewrites.

**Key Takeaway:** Audit rotation provides **evidence of changes to HMAC key acceptance**, not secret storage and not request verification itself. A trustworthy audit links **verified actor, committed transition, policy/version, effective time, and verifier propagation results**. Combined with HMAC verification, timestamp/nonce anti-replay, key rotation policies, and independent authorization, the system can accurately explain *who changed which key, when requests under that key became accepted, and why a request was rejected*.
