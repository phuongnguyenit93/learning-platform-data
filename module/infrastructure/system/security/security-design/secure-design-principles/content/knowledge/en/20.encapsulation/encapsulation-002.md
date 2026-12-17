# Encapsulating Sensitive State

## Learning Objectives

After this lesson, you will be able to:

- Explain **encapsulation** in secure design and distinguish **hiding data structures** from **protecting state invariants**.
- Categorize common types of **sensitive state**: secrets and keys, sessions, tokens, authorization decisions, per-tenant resources, nonces/replay counters, approval state, and security configuration.
- Identify who may **read, modify, transition, copy, cache, or publish** state; design APIs that allow only valid actions rather than granting direct field mutation.
- Recognize bugs caused by **mutable global state, shared references, serialization/logging, stale caches, race conditions, TOCTOU**, and fail-open error handling.
- Build interface contracts covering preconditions, postconditions, atomicity, permissions, lifecycle, and failure paths of state.
- Design negative and concurrency tests proving **state cannot be modified without authorization or leaked through secondary channels**.
- Combine encapsulation with **least privilege, secure defaults, fail secure, isolation, complete mediation**, and defense-in-depth layers.

## 1. What Is Encapsulating Sensitive State?

In programming, **state** is data reflecting the current condition of an object or system: an active session, document access permissions, invoice status, a signing key, an anti-replay counter, or a list of revoked tokens.

**Encapsulation** is organizing state and the behaviors that handle it behind **an interface boundary**, so external code can perform only published operations without needing to know or directly manipulate how state is stored internally.

For **sensitive state**, this boundary has specific security objectives:

1. **Restrict observation:** expose only information needed for business logic, never directly returning secrets, tokens, keys, or admin privileges.
2. **Restrict mutation:** callers must not modify sensitive fields arbitrarily; changes must go through methods that verify permissions and state.
3. **Preserve invariants:** every state transition must maintain conditions such as "once revoked, a session cannot authenticate with the old token" or "only an authorized approver may transition a request from `PENDING` to `APPROVED`."
4. **Control lifecycle:** expiration, rotation, revocation, cleanup, and auditing are managed consistently.
5. **Protect failure paths:** when evidence is insufficient, state must never transition to a less secure state merely to keep the system running.

> **Good encapsulation is not just marking variables** `private` **or renaming them to** `_secret`. It makes dangerous actions **difficult or impossible through supported APIs**, while using infrastructure permissions and testing to constrain bypass paths.

### Relatable Example

A payment management application has an object:

```text
Payment:
  owner_tenant
  amount
  status = PENDING
  approver
  audit_log
```

If any controller can execute `payment.status = "PAID"`, forgetting a single permission check in one endpoint can bypass approval. A better interface is `approvePayment(...)` and `markPaid(...)`, with explicit conditions on permissions, evidence, state, version, and atomicity.

Similarly, if every module can call `secretStore.getRawSigningKey()`, "keeping the key in `SecretStore`" offers little protection. An interface such as `signBoundedDownloadGrant(...)` restricts how the key is used, though the signer itself must still control callers and scope.

## 2. Types of Sensitive State That Need Protection

| State Type | Examples | Risk If Exposed or Arbitrarily Modified |
| --- | --- | --- |
| **Secret/cryptographic material** | API keys, private signing keys, database passwords | Forged signatures, service access, impersonation, or data leaks |
| **Authentication state** | Session ID, refresh token, login/MFA state | Session hijacking, using expired or revoked sessions |
| **Authorization state** | Roles, ACLs, tenant membership, policy revision | Granting access to wrong user, cross-tenant access, privilege escalation |
| **Security context** | Verified principal, active tenant, audience, scope | Using wrong identity or permissions across requests/jobs |
| **Workflow state** | `PENDING`, `APPROVED`, `PAID`, `QUARANTINED` | Bypassing approval steps, releasing unscanned content |
| **Anti-replay state** | Nonces, one-time tokens, idempotency keys, counters | Replaying requests, executing sensitive operations multiple times |
| **Resource metadata** | Owner, object version, storage key, classification | Reading wrong version, path spoofing, accessing another object |
| **Caching/security decisions** | `ALLOW`/`DENY` by principal–action–resource | Reusing `ALLOW` in wrong context, retaining permissions after revocation |
| **Security configuration** | Trusted issuers, trust anchors, control flags, IAM scope | Altering trust anchors, disabling verification, opening default permissions |
| **Audit/incident state** | Approval evidence, privilege usage history, revocation timestamps | Inability to prove actions, tampering with trails |

**Not all sensitive state must be encrypted or placed in a separate service.** The goal is to choose boundaries, access controls, and lifecycles proportional to the threat. For instance, a resource version is not a secret, yet unauthorized modification can defeat race-condition protections.

### Distinguishing "Secrets" from "Integrity-Critical State"

A bearer token requires **confidentiality**: anyone who learns the token can use it within its allowed scope. An `invoice.status` field is usually not secret, yet requires **integrity**. A nonce counter requires integrity and uniqueness; it need not be secret. Encapsulation choices must match the specific asset properties: **confidentiality, integrity, availability, authenticity, and accountability**, rather than relying solely on a "sensitive" label.

## 3. Security Invariants as the Core Module Contract

A stateful component must define **what always holds true after every successful or failed operation**.

Examples for login sessions and private files:

| State | Invariant | Methods That Must Enforce |
| --- | --- | --- |
| Session | Expired or revoked tokens can no longer authenticate | `authenticate`, `revoke`, `rotate` |
| Tenant membership | User A cannot edit tenant B roles without matching authority | `grantRole`, `removeMember` |
| Invoice | Only transitions `SUBMITTED → APPROVED` per approval roles/rules | `approve`, `reject` |
| Upload | Files in `QUARANTINED` cannot be downloaded/previewed by users | `scanAndRelease`, `download` |
| Signing key | Callers cannot read the private key through normal interfaces | `sign`, `verify`, `rotateKey` |
| Nonce | A consumed nonce cannot be accepted a second time | `consumeNonce` |
| Export job | Job uses only resources and actors within its approved scope | `createJob`, `executeJob` |
| Authz cache | `ALLOW` cannot be reused for another principal, action, resource, or permission version | `getDecision`, `invalidate` |

### Template for Writing Testable Invariants

```text
Asset: session S
Actor: holder of session token and authorized session administrator
Valid state:
  ISSUED → ACTIVE → REVOKED or EXPIRED

Invariant 1:
  S.status != ACTIVE => never grant an authenticated identity based on S
Invariant 2:
  no caller may directly modify S.expiresAt or S.subject
Invariant 3:
  rotate(S) issues a new token and invalidates the old token per contract
Invariant 4:
  if persisting/updating the session fails, never return the new token as valid
Invariant 5:
  audit logs never record the raw session token
```

To make invariants testable, specify **consistency and effective timing**. For example, "immediate revocation" in a multi-region system differs from "revocation takes effect within a published TTL." Do not promise properties that the underlying cache or replication infrastructure cannot guarantee.

## 4. Who Owns State and Who May Change It?

The most important question is not "which class holds the state?" but **which component holds authority** over that state.

### State Ownership

- **Request input:** client-supplied data is **untrusted** and cannot by itself become a role, tenant, or approved status.
- **Identity boundary:** the authentication component produces a verified identity after checking appropriate credential sources.
- **Authorization authority:** server policies and metadata decide permissions on assets.
- **Domain aggregate:** a use case/aggregate manages state transitions and business conditions.
- **Persistence boundary:** repository/database enforces atomic updates, versions, and data constraints.
- **Secret management boundary:** signing/decryption components or secret managers execute scoped operations instead of handing out secrets to all callers.
- **Operations boundary:** operators authorized to manage policies, keys, or recovery are separated from regular business users.

Logical diagram:

```mermaid
flowchart TD
    C["Client: untrusted input"] --> H["Transport + identity verifier"]
    H --> P["Verified principal / request context"]
    P --> UC["Application use case"]
    UC --> G{"Authz + domain invariant"}
    G -->|"DENY / error"| N["No sensitive state change"]
    G -->|"ALLOW and valid state"| AG["Aggregate / state transition"]
    AG --> R["Repository: atomic versioned update"]
    R --> DB[("Authoritative state")]
    UC --> SI["Narrow secret/capability interface"]
    SI --> KM[("KMS / Secret store")]
    AG --> A["Data-minimized audit event"]
    Q["Queue / worker"] --> UC
```

The diagram illustrates responsibility separation, not a mandate to deploy every component as a separate microservice. In distributed systems, where **state is actually persisted and atomicity is enforced** may reside in the DB, queue, secret store, or coordinator—not merely in-memory objects.

### State Interaction Permission Matrix

| Subject | What Information Can It Read? | How May It Modify State? | Must Not Do |
| --- | --- | --- | --- |
| Regular client | State filtered by permissions | Request operations on granted resources | Submit role, owner, `isApproved`, or raw secret expecting trust |
| Application use case | Authoritative metadata | Invoke commands through guards | Mutate DB fields bypassing invariants |
| Policy evaluator | Attributes needed for decision | Return decisions, manage own cache if needed | Serve private content directly to callers |
| Session manager | Session digest/expiry/status | Issue, verify, rotate, revoke | Expose raw session tokens in logs or session lists |
| Worker | Verified job scope | Transition job per state machine | Use machine identity to read any tenant from arbitrary input |
| Secret signer | Key and key-version metadata | Sign a purpose-bound payload | Return private keys, sign arbitrary data for unauthorized callers |
| Authorized admin | Required operational metadata | Change policies/keys per procedure | Read user data by default or skip auditing |

## 5. Anti-pattern: Mutable State Exposed to Callers

Exposing a mutable dictionary or object on a public API often creates state mutation paths the module can no longer control.

```python
# ANTI-PATTERN — do not use in production.
class SessionRegistry:
    def __init__(self):
        self.sessions = {}

    def get_session(self, session_id):
        return self.sessions[session_id]  # Returns mutable reference.


registry = SessionRegistry()
registry.sessions["s1"] = {
    "user_id": "alice",
    "tenant": "A",
    "is_admin": False,
    "expires_at": "2026-12-31",
}

session = registry.get_session("s1")
session["is_admin"] = True  # Bypasses all permission checks.
```

The flaw lies in **shared write access via reference**: a caller can change `is_admin` without invoking an administrative action. Renaming `sessions` to `_sessions` is only a convention in Python; it creates no privilege boundary against code in the same process. A `@property` returning the original dictionary or a shallow `copy()` of nested structures can still expose mutable references.

### Commonly Overlooked State Leaks

- Getters returning internal lists/dicts: callers `append` roles or alter status directly.
- ORM entities serialized verbatim to JSON: callers or other layers modify `owner_id`, `role`, `verified`.
- Shared singletons `currentUser` and `currentTenant`: new requests may inherit stale context.
- Global `lastAllow` variable or `"admin:" + userId` cache missing resource/tenant/action.
- Default logging calling `repr` on objects holding bearer tokens, passwords, or signed URLs.
- Exceptions carrying raw request headers, Authorization credentials, secrets, or key material.
- Workers receiving references to objects mutated while the job is queued.
- A `status` field left open to generic updates even though only a state machine should transition it.

**The right defense depends on the threat model:** use immutable snapshots, defensive copies, filtered outputs, guarded command APIs, scoped dependency injection, transactions, and runtime permissions. Language-level encapsulation **cannot isolate malicious code executing with equivalent privileges in the same process**.

## 6. Action-Oriented Interfaces, Not Field-Write Permissions

Instead of:

```text
getSession(id) -> MutableSession
setUserRole(userId, arbitraryRole)
updateInvoice(id, fields)
getSigningKey() -> bytes
resetNonceCounter(value)
```

design around **capabilities and business intent**:

```text
authenticate(sessionToken, requestContext) -> VerifiedPrincipal | Error
revokeSession(verifiedAdmin, sessionId, reason) -> RevocationResult
grantTenantRole(verifiedActor, targetUser, role, tenant, expectedVersion)
approveInvoice(verifiedApprover, invoiceId, expectedVersion)
signInvoiceDownloadGrant(verifiedActor, invoiceId, method, expiry)
consumeOneTimeNonce(scope, nonce) -> Consumed | AlreadyUsed | Error
```

In the second design, callers cannot mutate state directly. Each operation has a clear place to enforce **authorization, validation, state transition, and auditing**. However, function names alone are insufficient; verify implementations and whether lower-level call paths remain accessible at runtime.

### "Read Models" Also Need Encapsulation

You can let callers view restricted state without granting write access:

```python
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SessionSummary:
    session_id: str
    subject_id: str
    created_at: datetime
    expires_at: datetime
    is_current: bool
    # Does not contain raw bearer token, secret hash, or sensitive device fingerprint.
```

`frozen=True` helps discourage accidental mutation in normal Python usage, **without creating an absolute security boundary**. The contained data must also be safe to disclose; if a field holds a nested mutable object, freezing the outer dataclass does not make the entire data tree immutable.

## 7. Python Example: Encapsulating Session State with Guarded Actions

The snippet below is a **single-process educational model** illustrating state ownership, lifecycle, and atomicity. It is not a production session store: it lacks multi-replica support, persistence, infrastructure brute-force protection, key encryption, or web cookie/protocol controls.

### 7.1. Designing Internal Records and Read-Only Outcomes

```python
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from hashlib import sha256
from secrets import token_urlsafe
from threading import RLock


class SessionStatus(Enum):
    ACTIVE = "active"
    REVOKED = "revoked"


@dataclass(frozen=True)
class SessionRecord:
    subject_id: str
    tenant_id: str
    expires_at: datetime
    status: SessionStatus
    version: int


@dataclass(frozen=True)
class AuthenticatedSession:
    subject_id: str
    tenant_id: str


class InvalidSession(Exception):
    pass


class SessionManager:
    def __init__(self):
        self._lock = RLock()
        self._records = {}  # token digest -> SessionRecord

    def issue(self, subject_id: str, tenant_id: str, now: datetime):
        # Must only be called after appropriate authn/authz in an outer layer.
        if not subject_id or not tenant_id:
            raise ValueError("invalid subject or tenant")
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")

        token = token_urlsafe(32)  # High-entropy CSPRNG token.
        digest = sha256(token.encode("utf-8")).digest()
        record = SessionRecord(
            subject_id=subject_id,
            tenant_id=tenant_id,
            expires_at=now + timedelta(minutes=30),
            status=SessionStatus.ACTIVE,
            version=1,
        )
        with self._lock:
            self._records[digest] = record
        return token  # Issued once over a protected channel.

    def authenticate(self, token: str, now: datetime):
        if not isinstance(token, str) or not token:
            raise InvalidSession()
        digest = sha256(token.encode("utf-8")).digest()
        with self._lock:
            record = self._records.get(digest)
            if (record is None
                    or record.status is not SessionStatus.ACTIVE
                    or now >= record.expires_at):
                raise InvalidSession()
            return AuthenticatedSession(
                subject_id=record.subject_id,
                tenant_id=record.tenant_id,
            )

    def revoke(self, token: str):
        digest = sha256(token.encode("utf-8")).digest()
        with self._lock:
            record = self._records.get(digest)
            if record is None:
                return False
            self._records[digest] = replace(
                record, status=SessionStatus.REVOKED,
                version=record.version + 1,
            )
            return True
```

**What this code demonstrates:**

- No getter returns a mutable record or the `_records` table.
- `AuthenticatedSession` returns only needed attributes, never the stored raw token.
- `authenticate` accepts only `ACTIVE` and unexpired sessions.
- `revoke` replaces the record with a new one inside the lock.
- `RLock` protects operations across **multiple threads in the same process**; it does not solve multiple servers/regions.
- Stores a **digest of a high-entropy random token** instead of the raw token; do not use `sha256` like this for user passwords. Passwords require dedicated password hashing.

**What this code does not guarantee:** resistance to hijacking if the raw token leaks via cookies/logs, CSRF interactions, session fixation, post-authentication token issuance rules, caller authorization for `revoke`, untrusted system clocks, session rotation, multi-replica revocation, RAM protection, and persistence. `issue`/`revoke` must sit behind proper **authentication/authorization** on privileged APIs. A caller allowed to invoke `issue` arbitrarily can still mint forged sessions; encapsulation alone cannot fix missing authorization.

### 7.2. Why Omit Raw Tokens from Admin APIs?

An "active sessions list" page only needs `session ID`, sanitized device type, creation/expiration timestamps, and status; it **never needs the raw bearer token** for display. An active token exposed via logs, admin APIs, exceptions, or JSON objects can be replayed as a credential.

The design should separate:

- **`issueSession`**: generates the token and returns it **once** over a protected channel to the authenticated principal.
- **`listSessions`**: returns filtered metadata that cannot be used to impersonate.
- **`revokeSession`**: verifies the actor has authority to revoke that session and updates conditionally.
- **`authenticate`**: verifies token and state at the specified time.

### 7.3. Improvements for Multi-Instance Deployments

For multi-replica systems, a shared state store or suitable session mechanism is needed, such as:

- Transactions or compare-and-swap on revoke/rotate.
- TTLs and expiration cleanup policies.
- Cross-region propagation semantics; never assume every instance immediately sees a revocation.
- Session tokens transmitted via HTTPS/properly configured cookies; never logged or placed in URLs.
- Monitoring of privileged operations, rate limiting, and auditing.
- Clearly defined verification timing and freshness guarantees.

**Do not copy an in-memory lock into a distributed system and assume it is safe**. Python locks do not protect state spanning multiple processes or databases.

## 8. Encapsulating Approval Workflow State

Security-sensitive state is not limited to secrets or sessions. **Business state** often represents authorization: `PENDING`, `APPROVED`, `REJECTED`, `PAID`, `QUARANTINED`.

### Approval State Machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit by valid principal
    SUBMITTED --> APPROVED: approve by authorized approver
    SUBMITTED --> REJECTED: reject by authorized approver
    REJECTED --> DRAFT: revise per policy
    APPROVED --> PAID: valid payment reconciliation
```

**Example invariants:**

- Only `SUBMITTED` may transition to `APPROVED`.
- The requester cannot self-approve if policy requires separation of duties.
- The amount/tenant of a request cannot be modified after approval while keeping status `APPROVED`.
- An invoice cannot be marked `PAID` without valid payment evidence.
- Every successful action records a new version and proper audit; a failed request never leaves a "half-approved" state.

### Anti-pattern: Overly Broad Setter

```python
# ANTI-PATTERN — any controller holding the repository can
# bypass approval policy by modifying status directly.
def update_payment(payment_id, fields, repository):
    repository.update_fields(payment_id, fields)
    # Example fields={"status": "PAID", "approver_id": "anyone"}
```

### Invariant-Preserving Action and Atomic Update

```python
# PSEUDOCODE: repository must support conditional updates/transactions.
def approve_payment(actor, payment_id, expected_version, repo, policy):
    payment = repo.get_authoritative(payment_id)
    if payment is None:
        raise NotFoundOrForbidden()

    decision = policy.evaluate(
        principal=actor,
        action="payment:approve",
        resource=payment.id,
        context={
            "tenant": payment.tenant_id,
            "initiator": payment.initiator_id,
        },
    )
    if decision != "ALLOW":
        raise NotFoundOrForbidden()

    if payment.status != "SUBMITTED":
        raise InvalidTransition()
    if payment.version != expected_version:
        raise Conflict()

    changed = repo.compare_and_set_status(
        payment_id=payment.id,
        old_status="SUBMITTED",
        expected_version=expected_version,
        new_status="APPROVED",
        approver_id=actor.id,
    )
    if not changed:
        raise Conflict()
    return "APPROVED"
```

Two important layers are shown here:

1. **Use case/aggregate** verifies caller, action, resource, and state.
2. **Repository/transaction** protects atomicity and version preconditions before persisting changes.

If code only checks state with an `if` and then issues an unconditional `UPDATE`, two concurrent requests can both observe the old state and write inconsistent outcomes. Use storage-level status/version conditions, transactions, optimistic locking, or an equivalent mechanism.

**Do not treat the pseudocode above as a complete implementation:** you must also prevent edits to other fields after approval, handle races between policy changes and updates according to required consistency, record audit/outbox reliably, restrict DB roles, and handle system-specific failures.

## 9. Encapsulating Secrets: Providing Capabilities Instead of Returning Keys

A key-management component should **minimize how many places touch raw keys**, rather than hiding danger behind an API named `KeyVault` that still returns raw keys to callers.

### Anti-pattern

```python
# ANTI-PATTERN — secret usage privilege exposed too broadly.
class KeyManagerUnsafe:
    def __init__(self, secret_key: bytes):
        self.secret_key = secret_key

    def get_key(self) -> bytes:
        return self.secret_key


def any_controller(key_manager):
    key = key_manager.get_key()
    # Key can be logged, copied, or misused.
```

### Capability-Oriented Design

Instead of `getRawPrivateKey()`, provide **purpose-bound operations**:

```text
signDownloadGrant(
    verifiedActor,
    resourceId,
    action = "download",
    expiresAt,
    audience
) -> BoundedGrant

rotateSigningKey(verifiedKeyAdministrator, reason)
getPublicVerificationKeys() -> PublicKeySet
```

Inside the issuer:

- Check whether the actor is authorized to issue a grant for the object/action.
- Enforce scope, TTL, and audience limits from server policy.
- Call KMS/HSM or a vetted crypto library to sign; never roll custom cryptography.
- Never expose raw private keys via APIs, exceptions, audits, or `repr`.
- Enforce key rotation, usage authorization, and appropriate **metadata** logging.

A `sign(data: bytes)` interface open to any caller can still be dangerous: even if the private key cannot be read directly, callers permitted to sign **arbitrary messages** can forge various unauthorized artifacts. Restrict **what may be signed** and **who may request signing**.

### Secret Lifecycle Is Part of Encapsulation

| Stage | Controls |
| --- | --- |
| Creation/provisioning | Proper entropy source and provisioning procedure |
| Storage | Secret store/KMS/HSM or equivalent mechanism, narrow read permissions |
| Transmission | Protected channel, delivered only to exact workload if genuinely needed |
| Usage | Scoped API; never log raw secrets; separate keys by purpose |
| Rotation | Key versioning, grace window for old keys, and consumer updates |
| Revocation | Define when old credentials/grants lose validity |
| Deletion/destruction | Cleanup, retention, and plan for handling copies/backups |

**Zeroization limitations:** in garbage-collected languages with immutable strings like Python, you cannot easily prove every copy of a secret in memory has been securely erased. Minimize lifetime, copy count, process privileges, logs, and core dumps; when appropriate, delegate cryptographic operations to KMS/HSM so the application never holds the private key. Never claim "marking a variable private protects memory."

## 10. Permission State and Caches: Avoiding Cross-Context `ALLOW` Reuse

An authorization cache is sensitive state because a cached `ALLOW` can be reused to access assets. If the cache key is too simple, another request can **inherit permissions** that do not belong to it.

**Anti-pattern:**

```python
# Wrong: caching permission decisions by user_id, omitting resource/action/tenant.
last_allow = {}


def can_access_unsafe(user_id, resource_id):
    if last_allow.get(user_id):
        return True
    return policy_check(user_id, resource_id)
```

Failure scenario: user A has read permission on document A1, and the cache returns `True` for A; immediately afterward, A requests document B1 belonging to tenant B. If the cache keys only on user, the system may permit reading B1.

### Authorization Decision Cache Contract

A key must include **all attributes that affect the decision** under policy, such as:

```text
principal_id
action
resource_id / tenant_id
policy_revision / membership_version if applicable
relevant context (e.g., fresh MFA requirement, sharing state)
```

Additional design considerations:

- TTL and invalidation based on sensitivity and revocation requirements.
- Never cache `ALLOW` indefinitely simply because the policy connection failed.
- Distinguish `DENY`, `INDETERMINATE`, and errors in the cache; never turn a cache miss into `ALLOW`.
- How to handle tenant/role changes between check and use.
- Ensure the cache never shares mutable objects unintentionally across requests.
- Observe cache behavior effectively without logging claims or sensitive data.

**No single "standard" cache key fits every policy.** If access depends on document state or time conditions, the key/TTL must reflect them or the system must re-evaluate. Adding `policy_revision` alone is insufficient if resource state changes without incrementing the policy revision.

## 11. Race Conditions, TOCTOU, and State Consistency

Class-level encapsulation can control **who may call a setter**, but does not guarantee that state operations are **atomic** under concurrency.

### Three Typical Failure Modes

1. **Lost update:** request A reads version 5, request B also reads version 5; both update without a version condition, losing or overwriting one change.
2. **TOCTOU:** policy allows reading an object at T1, but the object's owner/tenant changes before reading its content at T2.
3. **Replay/retry:** an approval or payment request succeeded, but the response was lost; retry runs the operation twice.

### Protection Mechanisms by State Location

| Where State Lives | Protections That May Be Needed |
| --- | --- |
| Single-threaded object | Method guards, immutable snapshots |
| Multi-threaded memory | Locks/atomic primitives, avoid returning mutable references |
| Multiple processes/pods | Shared transactional store, CAS/optimistic versioning |
| Replicated database | Transaction isolation, versioning, consistency contract |
| Queue/worker | Idempotency keys, authoritative job state, atomic transitions |
| Split storage and metadata systems | Object versions, conditional operations, short-lived scoped grants, rechecks |
| Regional failover | Document replication limits and revocation propagation; never assume instant sync |

**In-process locks do not protect distributed database transactions**. **Database transactions** also do not automatically provide atomicity across message queues and object storage. When an operation spans multiple systems, the design needs intermediate states, result publication conditions, transactional outbox, or appropriate coordination mechanisms.

### Example: One-Time Nonces

A nonce generated to prevent replay of sensitive requests needs an **atomic check-and-consume** operation:

```text
consumeNonce(scope, nonce):
  if already consumed:
    return ALREADY_USED
  else:
    mark consumed immediately at authoritative source
    return CONSUMED
```

If two workers execute `checkNonce` and `setUsed` as two separate operations, both can observe "unused" and accept the request. Use conditional updates, unique constraints, transactions, or the store's native atomic primitives.

**Never treat a nonce as authorization**: a request with a valid nonce still needs permission for the action, and the nonce scope must bind to the exact principal/action/resource when required by policy.

## 12. Sensitive State in Queues, Workers, and Distributed Systems

In asynchronous systems, state moves from request context into job stores, messages, and workers. If a message carries `authorized=true` or a client-supplied `tenantId`, a worker can turn input data into unauthorized storage access.

### Safer Job Design

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Export API
    participant P as Policy
    participant J as Job store
    participant Q as Queue
    participant W as Worker
    participant S as Private storage
    U->>API: Export [A1, B1]
    API->>P: Check action + each resource
    P-->>API: A1 ALLOW, B1 DENY
    API-->>U: Reject or allow only permitted subset per policy
    Note over API,S: No valid job contains unauthorized B1
    U->>API: Export [A1]
    API->>P: Check A1
    P-->>API: ALLOW
    API->>J: Store actor, scope, status, version
    API->>Q: Publish trusted job reference
    Q->>W: jobId
    W->>J: Read authoritative job record
    W->>P: Check effective permission if required
    P-->>W: ALLOW / DENY / ERROR
    alt ALLOW
        W->>S: Read only resources in scoped job
        W->>J: Save private output state
    else DENY / ERROR
        W->>J: Fail without releasing data
    end
```

Workers do not necessarily have to re-check permissions **in the exact same way** in every product; a grant with valid scope, version, and expiry can be used per policy. However, **a worker's machine privilege never substitutes for the job creator's permissions**, and a message queue cannot create an approved state on its own.

### State That Workers Must Encapsulate

- `JobState`: `CREATED → RUNNING → COMPLETED/FAILED` statuses and transition preconditions.
- `AuthorizedScope`: actor, action, object list, tenant, expiry/version.
- `OutputArtifact`: owner, private status, when download permission applies.
- `RetryState`: attempt count, idempotency key, prior result, duplicate handling.
- `RevocationState`: validity commitments while the job is queued.
- `AuditState`: evidence of who ran what under which authority, without recording secrets.

Workers should never expose mutable job fields directly to untrusted plugins/extensions. When sharing state via events, define **schema, provenance, integrity, update permissions, and replay protection**.

## 13. Encapsulation Does Not Replace Isolation and Least Privilege

A class with `private` fields still runs inside a process or container that may have vulnerabilities. If a service account has read access to an entire bucket, naming a method `readScoped` does not enforce scope.

| Control | What It Protects | What It Does Not Protect Alone |
| --- | --- | --- |
| Private fields / module exports | Reduces accidental out-of-contract state mutation by normal callers | Code with equivalent runtime privileges or reflection/unsafe APIs |
| Immutable DTO/snapshot | Prevents mutation via ordinary references | Forged data provenance or shared nested mutable state |
| State-machine methods | Business preconditions and transition ordering | Races if DB updates are non-atomic |
| Authentication + authorization | Who may perform an action on a resource | Leaked machine keys/credentials or alternative bypass paths |
| Scoped IAM / DB role | Limits effective privilege of a workload | Logic bugs over resources still inside the allowed scope |
| Network isolation | Limits connectivity paths to state stores | Process granted a valid network path but misusing permissions |
| KMS/HSM | Protects key material and restricts crypto operations | Callers allowed to sign out-of-scope payloads if app policy is too broad |
| Audit/monitoring | Detects and aids investigation of misuse | Does not replace access blocking at execution time |

**Defense in depth** here means maintaining both **language/API boundaries** and **runtime/infrastructure permissions**. If a controller forgets a guard, storage or database policies can still limit impact. Never claim "two independent layers" if both trust the same tampered mutable `isAdmin` flag.

## 14. Preventing State Leakage Through Serialization, Logs, and Debug Interfaces

Even when setters are hidden, state can still **leak** through unexpected channels:

- JSON serialization of entities exposing `passwordHash`, `refreshToken`, `storageKey`.
- Default `toString`/`repr` printing secrets in exceptions or structured logs.
- Traces/metrics sending raw `Authorization` headers or signed URLs to external services.
- Debug endpoints dumping `sessionStore` or `config`.
- Stack traces, crash dumps, backups, and temporary files containing keys/tokens.
- Audit logs recording the entire request body instead of required fields.
- Queue events carrying raw secrets instead of scoped references.

### Rules for Designing Observable Interfaces

1. Create **dedicated public DTOs** containing only fields allowed for output.
2. Use **allow-lists** during serialization rather than dumping all internal entity fields.
3. Redact tokens, secrets, cookies, bearer URLs, and sensitive identifiers in logs/traces.
4. Never rely on `repr=False` in a dataclass as the sole safeguard; secrets may appear in exceptions, dicts, or third-party logs.
5. Audit access controls on debug/admin endpoints and observability platforms receiving data.
6. Store only necessary audit fields: actor ID, action, resource ID, decision, policy version, correlation ID, timestamp; do not record private file contents.

**Balance:** audits need enough detail for investigation without turning log systems into broadly accessible copies of confidential data.

## 15. Failure Semantics and Secure Defaults for Sensitive State

A state-encapsulating module must specify **what happens when a dependency or state transition fails**.

| Failure | Anti-pattern | Safer Behavior |
| --- | --- | --- |
| Policy timeout | Return `True` to avoid blocking users | Do not grant access; return appropriate transient failure |
| Session store unreadable | Authenticate solely on valid token signature, skipping required revocation | Follow session design; never drop state checks automatically |
| DB transaction failure | Return "approved" before commit | Report success only after durable state satisfies conditions |
| KMS unavailable | Fall back to hard-coded key | Do not issue new signatures; fail/recover in a controlled manner |
| Authz cache error | Use context-poor `lastAllow` | Re-evaluate against authoritative source or halt |
| Queue publish failure | Mark job `COMPLETED` despite never running | Keep state consistent with outbox/idempotency design |
| Worker crashes after writing output | Leave ZIP public without owner | Keep artifacts private until job is validly confirmed |
| Data migration | Default all statuses to `ACTIVE` | Default to restricted state and require guarded transitions |
| Missing config | Initialize module with `allowAll=true` | Fail startup or deny mode when mandatory controls are missing |

**Fail secure** does not mean every error must return HTTP `403`. `503` or a `FAILED` job status may be more accurate when a security dependency is unavailable. The core invariant is **never granting access or triggering unauthorized side effects due to an error**.

### Operation Ordering Must Be Verified

Bad example:

```text
1. Generate valid signed URL for object B.
2. Call authorizer for user A.
3. Authorizer denies; API returns 403.
```

Even though the API returned `403`, a URL was already created. If that URL was recorded in logs, caches, or queues before step 2, data exposure risk still exists. Interfaces must enforce **authorization before capability issuance**, while also protecting output data and artifacts via storage-level permissions.

## 16. Threat Modeling Sensitive State

Build a table listing **points that can affect state** and **invariants that can be broken**, rather than just inventorying fields marked `private`.

| Scenario | Impact Path | Threatened Invariant | Defense and Evidence |
| --- | --- | --- | --- |
| User A modifies B's role via generic update | API → DB | Only scoped admins may alter roles | Guarded commands; DB/ACL; cross-tenant tests |
| Controller mutates session object directly | Mutable reference | Revoked tokens cannot stay `ACTIVE` | Never return mutable records; revocation tests |
| Request B inherits A's `currentTenant` | Global state | Never mix tenants across requests | Request-scoped immutable context; concurrency tests |
| Cache returns `ALLOW` for another resource | Under-scoped cache key | Permissions bind to principal/action/resource | Proper keys/versions; interleaved two-tenant tests |
| Worker trusts `approved=true` in job | Queue payload | Jobs cannot exceed granted scope | Authoritative job store; worker validation |
| Service returns raw signing key | Secret getter | Never expose keys to callers | Purpose-bound signer, KMS IAM, log review |
| Two simultaneous approvals | TOCTOU/lost update | Only one valid transition from old version | CAS/transaction, concurrent tests |
| Old token used after rotation | Session lifecycle | Revoked tokens cannot authenticate | Pre/post-rotation tests, cache/replica checks |
| Unscanned file downloaded | State guard bypassed | `QUARANTINED` bytes never served | API/storage access tests |
| Exception logs raw session | Debug/serialization | Bearer tokens never leak in telemetry | Log redaction tests |
| Signed URL issued before authz | Side-effect ordering | Never issue unauthorized capabilities | Spy issuer/URL registry + E2E tests |
| Compromised service reads all-tenant storage | Overbroad machine identity | Blast radius must be bounded | Least-privilege IAM, segmentation tests |
| Migration sets wrong default state | Config/migration | Never auto-enable `ACTIVE`/`ALLOW` | Migration rehearsal + rollback |
| Nonce used twice | Check-then-set race | One-time actions cannot be replayed | Atomic consume + concurrency tests |

**Risk assessment** must consider confidentiality (data exposure), integrity (tampered roles/state), availability (cache/quota exhaustion, mass revocation), and accountability (deleted/altered audits).

## 17. Multi-Level Testing of Encapsulation and Invariants

### 17.1. Unit Tests for State Machines and APIs

Essential cases:

- Callers receiving `SessionSummary` cannot alter stored records by mutating the snapshot.
- `REVOKED` or `EXPIRED` sessions do not produce `AuthenticatedSession`.
- Denials and authz errors never call persistence to change roles/state.
- `approvePayment` with wrong role or wrong state does not update the DB.
- `consumeNonce` succeeds at most once in the controlled model.
- Signer module has no public API returning raw keys.
- DTOs and exceptions contain no tokens or secrets.

### 17.2. Contract/Integration Tests

- Real adapters handle `DENY`, `INDETERMINATE`, timeouts, and malformed responses with correct semantics.
- DB enforces optimistic locking or conditional updates.
- Multi-instance session stores enforce revocation/expiry per contract.
- Signer/worker storage and IAM permissions do not exceed defined scope.
- Serialization/logging strips secret fields even when internal entities hold them.
- Redis/cache invalidation never reuses `ALLOW` across wrong principals or tenants.

### 17.3. E2E and Side-Effect Tests

| ID | Scenario | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| E01 | A uses own valid token/session | Authenticates as A, no tenant mix-up | API + identity trace |
| E02 | A modifies `isAdmin` in payload | No role escalation / no DB write | API + DB roles |
| E03 | A attempts to change tenant B role | Out-of-scope ACL unchanged | Policy + DB + audit |
| E04 | Session revoked then old token used | Does not authenticate per validity contract | Session store + API |
| E05 | Two approve/reject requests on same version | No invariant-violating transition | DB status/version |
| E06 | Authz timeout before signed URL issuance | No valid URL or artifact created | Issuer + storage |
| E07 | Worker receives forged/untrusted event | Does not advance job or read out-of-scope files | Queue + job store + storage |
| E08 | Export job includes A1 and unauthorized B1 | B1 absent from ZIP | Artifact bytes |
| E09 | Cache `ALLOW` for A1 then A requests B1 | `ALLOW` is not reused | Cache + policy + response |
| E10 | Nonce used concurrently twice | At most one effective execution | DB/nonces + side effect |
| E11 | Error logging for tokens/secrets | Contains no raw bearer credentials | Structured logs |
| E12 | Failover while state is unsynchronized | Revocation/permission contract holds | Region test + store |
| E13 | Preview requested for `QUARANTINED` file | No bytes or URL served | API + cache/storage |
| E14 | Restricted worker credentials | Cannot read out-of-scope objects | IAM/storage test |

**Negative tests** must inspect **resources after the request**, not just the response. An API returning `403` after enqueueing a job or mutating a DB field still violates the invariant.

### Python Test Example for Session State

```python
# pytest example using the SessionManager class above.
from datetime import datetime, timedelta, timezone
import pytest


def test_revoked_token_is_not_authenticated():
    manager = SessionManager()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    token = manager.issue("user-A", "tenant-A", now)
    assert manager.authenticate(token, now).subject_id == "user-A"

    assert manager.revoke(token) is True
    with pytest.raises(InvalidSession):
        manager.authenticate(token, now + timedelta(seconds=1))


def test_expired_token_is_not_authenticated():
    manager = SessionManager()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    token = manager.issue("user-A", "tenant-A", now)
    with pytest.raises(InvalidSession):
        manager.authenticate(token, now + timedelta(minutes=31))


def test_session_result_does_not_expose_token():
    manager = SessionManager()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    token = manager.issue("user-A", "tenant-A", now)

    result = manager.authenticate(token, now)
    assert result.subject_id == "user-A"
    assert not hasattr(result, "token")
```

These are unit tests for a **simplified model**. They do not verify who is authorized to call `issue/revoke`, nor do they test multiple servers, cookies, databases, IAM, or defenses against process compromise. Those properties must be tested in integration/E2E and real infrastructure tests.

### Concurrency Testing for Permissions and Versions

For persistent state, launch two tasks that both read version 5 and attempt to transition status. **Only one operation** may commit under `expectedVersion=5`; the other must report a conflict or re-read before deciding. Do not rely on arbitrary `sleep` calls to trigger races; use barriers, hooks, or transaction synchronization in the test environment to reproduce the interleaving reliably.

## 18. Review Process for State Encapsulation Design

An architecture review can follow eight steps:

1. **Inventory sensitive state:** secrets, sessions, authz caches, roles, owners, policies, workflows, jobs, and audits.
2. **Identify authoritative sources:** whether state lives in memory, DB, KMS, or external services; who may create/modify it?
3. **Write invariants:** what must never happen, even when an actor has a valid identity but lacks permission.
4. **Map all access paths:** APIs, GraphQL, queues/workers, admin tools, direct storage, backups/caches, and failover.
5. **Design interfaces:** expose meaningful commands and necessary immutable snapshots; never expose raw secrets or mutable records.
6. **Restrict infrastructure permissions:** IAM/DB roles, UIDs, volumes, network, service identities; never rely solely on `private`.
7. **Test failures, races, and side effects:** revocation/expiry, concurrent updates, stale caches, retries, timeouts, serialization, logging.
8. **Record decisions and residual risks:** owners, acceptance criteria, and re-review triggers.

### Sample Architecture Decision Record

```yaml
# Illustrative document, not a production configuration.
decision_id: ADR-ENCAPSULATION-002
title: encapsulate-authentication-and-payment-state
status: proposed
sensitive_state:
  - session-status-and-expiry
  - payment-approval-state
  - signing-keys
invariants:
  - revoked-session-cannot-authenticate
  - no-approval-without-verified-authority
  - no-raw-signing-key-exposed
  - no-allow-on-policy-error
interfaces:
  - authenticate-revoke-rotate-session
  - approve-payment-with-expected-version
  - issue-purpose-bound-grant
enforcement:
  - request-identity-verification
  - object-level-authorization
  - database-conditional-update
  - workload-iam-and-kms-policy
verification:
  - session-lifecycle-tests
  - cross-tenant-authorization-tests
  - concurrent-state-transition-tests
  - log-redaction-and-fault-tests
residual_risks:
  - distributed-revocation-latency
  - privileged-runtime-compromise
  - storage-and-policy-consistency
owner: security-platform-team
```

## 19. Hands-On Exercise: Encapsulating Session and Approval State

**Context:** A multi-tenant payment platform stores sessions in Redis and payment order state in PostgreSQL. A `SecurityContext` class has public fields `currentUser`, `tenantId`, and `isAdmin`; the API returns this object in debug mode. Controllers directly mutate `payment.status`, while a worker reads `{"paymentId": "P1", "approved": true}` and uses a service account with permission to update all tenants. When Redis times out, middleware continues using `lastSession` from the previous request. A helper `SigningKeyStore.getKey()` returns the raw private key to any calling module.

### Tasks

1. **Inventory sensitive state** and identify the authoritative source for sessions, identities, roles, statuses, job scopes, and keys.
2. **Write at least six invariants**, covering session revocation, tenant isolation, role-appropriate approval, non-export of raw keys, rejecting stale context, and never writing state when policy fails.
3. **Draw boundary diagrams** for client → identity → use case → Redis/DB → worker → storage/KMS; identify every possible bypass path.
4. **Redesign interfaces** for `SessionManager`, `PaymentApprovalService`, `JobManager`, and `PurposeBoundSigner`. Define trusted inputs, actions, errors, and postconditions.
5. **Propose atomicity protections** when two approvers act on the same payment concurrently, and anti-replay defenses for worker events.
6. **Design at least eight negative tests**, covering user modifying `isAdmin`, revoked token, cross-tenant request, Redis timeout, two requests on same version, forged event, key logged, and signed grant issued before authorization.
7. **Analyze trade-offs** between a single process and separated services; state limits of `private`, immutable dataclasses, and thread locks.
8. **Write an ADR** documenting revocation policy, session/key lifecycles, least-privilege machine permissions, and uneliminable residual risks.

### Solution Hints

- Do not return mutable `SecurityContext` or maintain global `lastSession`; construct a **verified principal** per request from valid credential sources.
- Redis/DB manage authoritative sessions and versions; `revoke` is a state transition, not a direct controller mutation. When a session cannot be verified, never reuse a previous user's context.
- APIs call `approvePayment` only with a verified actor; policy checks role, tenant, and duties; DB performs a **conditional update** to prevent races.
- Workers rely on trusted job records with verified scope/actor/state; never trust `approved=true` flags in messages. Service accounts hold only truly needed permissions.
- Key managers expose **purpose-bound signing** restricted by action/object/expiry; minimize raw private key access and logging paths.
- Tests must observe **Redis/DB, queues, artifacts, KMS usage, and logs**, not only HTTP status codes.

## 20. Sensitive State Encapsulation Checklist

- [ ] Identified all state related to identity, authorization, secrets, workflows, queues, caches, and sensitive configuration.
- [ ] Assets, subjects, actions, context, and security invariants are documented as testable conditions.
- [ ] Every piece of state has a clear authoritative source and owner; client-claimed role/tenant/approved values are never trusted.
- [ ] No mutable references or entities with sensitive fields are returned to callers that do not need them; read models use field allow-lists.
- [ ] Public interfaces favor **guarded actions/commands**, without arbitrary status setters or `readAny`.
- [ ] No shared mutable globals like `currentUser`, `currentTenant`, `lastAllow`, `lastSession` without protected lifecycles.
- [ ] Per-action/resource/tenant authorization runs before mutating state or releasing data.
- [ ] Only valid `ALLOW` proceeds; `DENY`, `INDETERMINATE`, and errors never grant access or trigger unauthorized side effects.
- [ ] Sessions have explicit expiry, revocation, rotation, and consistency policies; raw tokens never appear in list/debug/logs.
- [ ] Secrets/keys are used through purpose-bound operations, protected by IAM/KMS and rotation/revocation procedures.
- [ ] Signing interfaces never allow signing arbitrary payloads or issuing mis-scoped capabilities.
- [ ] Authz caches have keys, TTLs, invalidation, and context matching revocation requirements.
- [ ] State transitions enforce valid preconditions, expected version, transactions/CAS, or equivalent atomic primitives.
- [ ] Nonce, idempotency, and job-replay semantics are explicitly defined and concurrency-tested.
- [ ] Queues/workers never promote unverified payloads into authority; job scopes have durable authoritative backing.
- [ ] Verified backups, logs, exceptions, serialization, traces, debug endpoints, and audits do not leak sensitive state.
- [ ] `private`, `frozen`, containers, thread locks, or method names are never treated as absolute security boundaries.
- [ ] IAM/DB roles/storage/network limit impact if a module or worker is compromised.
- [ ] Unit, contract, integration, E2E, and fault-injection tests cover negative permissions, failures, TOCTOU, and side effects.
- [ ] Distributed risks, machine privileges, data copies, and unverified bypass paths have owners, evidence, and re-review triggers.

## Conclusion

**Encapsulating sensitive state** is a vital application of **encapsulation** in secure design: state is not merely tucked inside a class, but **owned, modified, observed, and used under contracts that preserve invariants**. Action-oriented APIs, trusted context, least-privilege machine permissions, fail-secure error handling, atomic updates, and explicit lifecycles prevent controllers, workers, or other requests from inadvertently turning internal state into unauthorized privilege paths. Combining encapsulation with **least privilege, secure defaults, fail secure, complete mediation, isolation, and defense in depth** shrinks the attack surface, limits blast radius, and provides testable grounds to evaluate architectural decisions before deployment.
