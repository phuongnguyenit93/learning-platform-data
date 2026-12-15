# Recovery data partitioning

## 1. Why does account recovery data need partitioning?

Account recovery data partitioning organizes and routes data into storage domains with clear boundaries. Boundaries may be based on tenant, account, region, or time. The goal is to serve recovery flows accurately, limit access scope, and remain operable as data grows.

In a system supporting password, MFA, passkey, or authentication device recovery, recovery data comes in distinct kinds:

- Recovery requests and processing state.
- Tokens, challenges, and verification evidence.
- Risk decisions, cooldowns, and manual approvals.
- Revocation state for recovery authority and related sessions.
- Audit events, notifications, and anti-abuse data.

These kinds of data do not necessarily share the same lifecycle, access permissions, or consistency requirements. A pending token requires an exact decision on whether it remains valid; an old audit event may only need querying for investigations. Putting everything into one partitioning scheme easily lets the operational needs of one type weaken the safety requirements of another.

Running example throughout this lesson: a multi-tenant platform. A user loses the phone holding their MFA app, creates a recovery request, and must pass additional verification before enrolling a new device. The system must locate the right request, prevent requests from another tenant from being used, and ensure two concurrent requests cannot both complete recovery.

## 2. Distinguishing boundaries

| Concept | Role | What is not automatically guaranteed |
| --- | --- | --- |
| Logical partitioning | Separates data via keys, query policies, or tables | Does not create physical isolation by itself |
| Database partition | Splits a table into parts for management, querying, cleanup | Is not an authorization boundary by itself |
| Shard | Distributes data across different storage clusters or nodes | Does not prevent cross-tenant reads by itself |
| Data residency domain | Defines where data and replicas are allowed to reside | Does not depend solely on primary table placement |
| Cryptographic boundary | Separates decryption or verification authority via distinct keys | Does not replace business state checks |

A tenant may co-reside with another tenant on the same shard while still requiring strict logical isolation. Conversely, isolating a tenant into its own database remains unsafe if an endpoint accepts another tenant's recovery ID and skips context verification.

**Partitioning supports isolation; authority to perform recovery must still be verified on every operation.**

## 3. Invariants to preserve before choosing a partition key

### 3.1. A stable internal identity

Use an immutable internal identifier for the account, such as `subject_id`. Email addresses or phone numbers are mutable attributes; they should not be the sole source identifying the principal of an issued request.

In a multi-tenant system, the full identity is typically:

```text
principal = (tenant_id, subject_id)
```

If one person participates in multiple tenants, clarify whether recovery restores a shared identity or only the identity within a single tenant. That policy dictates the canonical key; never conflate the two scopes.

### 3.2. Recovery affects only the intended purpose

A request must bind to a specific subject, tenant, and purpose:

```text
recovery_scope = (
    tenant_id,
    subject_id,
    recovery_id,
    purpose
)
```

A password reset token does not implicitly permit deleting MFA, replacing a passkey, or changing a recovery email. Other actions may require different evidence and risk decisions.

### 3.3. A token has at most one successful state transition

There must exist an authoritative place deciding token consumption or request completion. Two replicas both reading `PENDING` must never act as two independent authorities accepting the token.

### 3.4. Expiration and revocation do not depend on cleanup schedules

A record still present in an old partition may already be expired. Acceptance checks must verify `expires_at`, state, and current revocation version. Deletion jobs serve only storage lifecycle hygiene.

### 3.5. Routing failures do not relax verification requirements

If the authoritative shard cannot be found or the routing version cannot be determined, the system must return a retryable error or fail safely. Never attempt to accept a token against another replica simply because the primary shard is unresponsive.

## 4. Choosing partition keys around authoritative operations

### 4.1. Tenant and account as the starting point

A conceptual routing scheme:

```text
bucket = stable_bucket(tenant_id, subject_id)
shard = routing_directory.resolve(bucket, routing_version)
```

`stable_bucket` creates stable logical groups. The directory maps logical groups to physical shards. This allows moving a group without forcing every record to change identity.

Including tenant in the routing key does not replace tenant checks in queries. One shard can still hold data for multiple tenants.

When an account's operational data lives in the same transactional domain, the following operations are easier to keep consistent:

- Consuming challenges and recording accepted evidence.
- Checking the account's revocation version.
- Transitioning recovery request state.
- Recording intent to apply credential or session changes.

This is a benefit of data co-location, not an automatic guarantee. If steps span multiple services or databases, an explicit coordination protocol is still required.

### 4.2. Why not hash only by recovery ID?

Random distribution by `recovery_id` can balance load per request, yet scatters requests for the same account across many shards. When all requests for an account must be cancelled, the system may need wide fan-out scans or multi-domain coordination.

This option can still work if an authoritative subject-state service exists and every token acceptance references it. The cost is extra dependencies, latency, and network failure handling.

Never trade away revocation checks to keep a shard layout simple.

### 4.3. Why not use email as the primary key?

Emails can change, be normalized inconsistently, or be recycled under system policy. Routing recovery by current email can cause an older request to lose its link to the principal at issuance time.

Separate two steps:

1. Look up identity from contact attributes within permitted scope.
2. Bind the request to the stable internal identifier and persist required bindings.

Never include raw emails or phone numbers in routing URLs, partition names, or operational logs.

### 4.4. What is time-based partitioning used for?

Time fits historical management, archiving, and lifecycle deletion. However, it is usually insufficient to define the transactional domain for an account.

A design can combine both:

```text
Operational routing: tenant + subject → shard
In-shard management: created_at → time partition
```

If active tokens can reside across multiple time partitions, the system still needs to locate the right record and enforce uniqueness within the business scope. Check the chosen database's limitations when implementing unique constraints on partitioned tables; never assume such constraints are automatically global.

## 5. Separating data domains by function

| Data domain | Primary access key | Key requirements |
| --- | --- | --- |
| Active recovery | Tenant, subject, recovery ID | Consistent state decisions |
| Tokens and challenges | Recovery ID, challenge ID | Secret protection, single-use, expiration |
| Subject revocation state | Tenant, subject | Checked before granting subsequent authority |
| Verification evidence | Recovery ID, evidence ID | Narrow read permissions, separate lifecycle |
| Audit | Recovery ID, timestamp, actor | Traceability, tamper resistance, no secret leakage |
| Anti-abuse data | Subject, device, network source, campaign | Visibility across shard boundaries |

Separating tables or stores does not mean splitting everything into microservices. You can start in one database with separated permissions and lifecycles, then scale out when needed.

Notification services usually need only the resolved destination address, notification type, and allowed content. They do not need read access to full identity evidence or all of an account's challenges.

Audit services do not need raw tokens to prove that a token consumption occurred.

## 6. Illustrative data model

The following model expresses business semantics, not DDL for a specific database engine.

```text
RecoverySubjectState
  tenant_id
  subject_id
  recovery_epoch
  credential_version
  updated_at
  primary_key = (tenant_id, subject_id)

RecoveryRequest
  tenant_id
  subject_id
  recovery_id
  purpose
  state
  issued_recovery_epoch
  created_at
  expires_at
  completed_at
  version
  primary_key = (tenant_id, subject_id, recovery_id)

RecoveryChallenge
  tenant_id
  subject_id
  recovery_id
  challenge_id
  verifier_digest
  verifier_key_version
  state
  expires_at
  consumed_at
  primary_key = (tenant_id, subject_id, recovery_id, challenge_id)

RecoveryOutbox
  event_id
  tenant_id
  subject_id
  recovery_id
  event_type
  payload_reference
  created_at
  delivery_state
```

References from challenges to requests must preserve the full tenant and subject scope. Checking only that `recovery_id` exists somewhere is insufficient.

`recovery_epoch` is a revocation counter or version owned by the subject. When policy requires invalidating all prior recovery requests, the system increments this version. Requests issued under an older version are rejected even if not yet deleted.

`credential_version` and session revocation versions serve different purposes. Never assume a single variable suffices to represent every policy. Incrementing the recovery version also does not automatically terminate sessions unless the session service checks or receives the corresponding revocation decision.

## 7. Finding the right shard from an external token

Users may open a recovery link while logged out. The backend must locate the corresponding record without relying on a client-claimed tenant or shard.

One token layout:

```text
token = opaque_locator + random_secret
```

- The locator helps the backend find the storage domain and record.
- A sufficiently strong random secret proves token possession.
- The locator conveys no recovery authority merely by pointing to the right place.

Locators should avoid containing PII. If a design embeds routing hints or versions, the backend must treat client-supplied data as untrusted and verify bindings against the canonical record. Even a signed locator still requires checking state, expiration, and the secret.

Two common lookup approaches:

| Lookup approach | Benefit | Points to address |
| --- | --- | --- |
| Locator resolved via directory | Move shards while preserving old links | Protect directory and handle stale routing data |
| Locator carrying protected routing hint | Saves one lookup in the happy path | Shard moves, key rotation, hint lifetime limits |

Never fan out and scan every shard whenever an arbitrary token arrives. Attackers could turn a cheap request into expensive cross-shard queries.

In the database, store a verifier of the secret rather than the raw token. For sufficiently strong random secrets, a cryptographic hash or HMAC can be used per the chosen protection design. HMAC adds key-management dependencies; it does not substitute for secret entropy. Short verification codes still require strict attempt limits and tight lifetimes.

## 8. Challenge consumption flow in the authoritative write domain

```mermaid
flowchart TD
    A[Receive token and recovery context] --> B[Validate format and request limits]
    B --> C[Resolve locator via trusted routing]
    C --> D[Read in authoritative write domain]
    D --> E[Verify tenant, subject, purpose, secret, and expiration]
    E --> F[Check recovery epoch and risk conditions]
    F --> G[Consume challenge and transition state conditionally]
    G --> H[Write outbox event in same transaction]
    H --> I[Execute follow-up effects idempotently]
```

The pseudocode below assumes challenges, requests, subject state, and outbox reside in a single transactional domain. It is an algorithmic description, not a specific database API.

```text
completeRecovery(command):
    route = trustedDirectory.resolve(command.opaqueLocator)
    if route is not authoritative:
        return RETRYABLE_UNAVAILABLE

    transaction(route.shard):
        subject = lockSubjectState(route.tenantId, route.subjectId)
        request = lockRecoveryRequest(route.recoveryId)
        challenge = lockRecoveryChallenge(route.challengeId)

        requireSameScope(subject, request, challenge, route)
        require request.purpose == command.expectedPurpose
        require request.state == READY_TO_COMPLETE
        require request.issuedRecoveryEpoch == subject.recoveryEpoch
        require authoritativeNow() < request.expiresAt
        require authoritativeNow() < challenge.expiresAt
        require challenge.state == PENDING
        require verifySecret(command.secret, challenge.verifierDigest)
        require recoveryPolicySatisfied(request)

        mark challenge as CONSUMED
        mark request as COMPLETED
        advance subject.recoveryEpoch according to policy

        insertOutboxOnce(
            eventId = completionEventId(request),
            type = RECOVERY_COMPLETED,
            scope = request.scope
        )

    return COMPLETED
```

Every write path modifying `recovery_epoch` must follow the same synchronization mechanism for subject state. Locking only the challenge while another task can alter the epoch outside the protocol leaves a race window.

Locks may be replaced by conditional updates or other concurrency controls, provided only one valid state transition is guaranteed. Reading from a replica and issuing two unconstrained writes fails this requirement.

If a challenge's goal is solely to prove control of one channel, the post-step state should reflect the exact evidence level achieved, such as `CHANNEL_VERIFIED`. Do not call recovery completed while approvals or cooldowns are still missing.

## 9. Recovery completion and cross-service effects

Successfully consuming a token does not mean all credentials or sessions have been updated successfully.

For example, the recovery database committed, yet the call to the session service timed out. If the application logs and ignores it, a lost device's session may remain active.

One coordination pattern is writing an outbox event in the recovery-completion transaction, then processing side effects with idempotent consumers:

```text
RECOVERY_COMPLETED
  → apply credential change decision
  → revoke sessions per policy
  → revoke temporary recovery grants
  → notify appropriate channels
```

An outbox prevents losing event emission intent; it does not make external effects happen instantaneously. During the waiting window, the system must clearly define which permissions are in effect.

For sensitive operations, hold an intermediate state and grant account access only after required effects are confirmed. For existing sessions, an authoritative revocation-version check point may be needed. Choose the mechanism matching the actual session model.

Retries must return results tied to the exact already-processed operation. Never interpret a used token as a fresh authentication, and never issue additional recovery grants just because the client resent the same request.

## 10. Migrating shards without creating two token-accepting authorities

Migrating active recovery data is harder than migrating audits because legacy and target data may coexist during copying.

A conceptual migration sequence:

1. Identify the bucket or set of subjects to move and the current routing version.
2. Copy the snapshot and incremental changes under a controlled mechanism.
3. Establish a write fence so the legacy writer loses authority after handoff.
4. Confirm the target has received all required state, including consumptions and revocations.
5. Switch the directory to the target with a new routing version.
6. Allow clients with stale routing to re-resolve or perform checked internal redirection.
7. Retain handoff traces for the required duration before cleaning up the source.

What must be guaranteed is that at any point in time, only one writer holds authority for the same recovery scope. Handoff locks, leases with fencing tokens, or an equivalent mechanism must be enforced at the write destination; an in-memory flag in a router is insufficient to stop stale writers.

Deleting consumed token records immediately at the source risks letting an old copy make them reappear as unused after a rollback or restore. Consumption traces, revocation versions, and recovery plans must be treated as safety-critical data, not auxiliary data.

Never use uncontrolled dual writes and accept tokens from whichever side responds faster.

## 11. Cross-partition anti-abuse controls

Per-shard limits can be bypassed if a distributed campaign spreads requests across many tenants or accounts.

Separate signal layers:

- Per subject: request counts and failed verification attempts for one account.
- Per tenant: spikes across an organization.
- Per source: behavior from related devices, networks, or infrastructure.
- System-wide: campaigns spanning multiple shards.
- Per step: sending notifications, guessing short codes, submitting evidence, and contacting support.

Never collapse everyone behind the same IP into a single identity. Shared networks may contain many legitimate users; combine signals and apply appropriate load shedding.

Anti-abuse signaling systems can tolerate latency in certain aggregations. Token consumption decisions still require write-domain consistency. If a limit is hard, choose a counting or quota mechanism that enforces that hard limit rather than relying on delayed aggregations and calling it a hard limit.

Public responses must also avoid revealing tenant, shard, or account existence through detailed error messages.

## 12. Lifecycles, copies, and restoring from backup

### 12.1. Expiration does not mean immediate deletion

Distinguish:

```text
expires_at       = point when acceptance stops
consumed_at      = point when successfully used
retention_until  = milestone to retain data for a defined purpose
```

Do not apply the same retention period to tokens, identity evidence, and audits just because they were created in the same request. Sensitive evidence may require a shorter lifecycle than minimal audit data.

Drop an entire partition only when every record inside satisfies deletion conditions per policy. If a partition contains active requests or retained data, change how data is organized or handle those records separately.

### 12.2. Account for copies outside the primary table

Data scope also includes replicas, backups, CDC streams, analytics stores, logs, queues, and support exports. Placing the primary table in the right region is insufficient if verification evidence is replicated to a store without matching policy.

Separate routine operational access from access to sensitive evidence. Encrypting backups does not replace controlling who is permitted to restore and use that data.

### 12.3. Old backups can resurrect old authority

A backup taken before a token was consumed may still contain state `PENDING`. After restore, never immediately reopen recovery endpoints assuming all old state remains valid.

Recovery plans need a reliable way to re-establish revocation state, or invalidate recovery grants that could be resurrected before resuming service. If the entire epoch state was also restored to an older version, comparing epochs solely within the restored backup does not solve the problem.

When verifier keys or encryption keys have rotated, define clearly how long old tokens remain verifiable and when the entire affected token set must be invalidated. Never extend token validity just to avoid errors after a system restore.

## 13. Design decision example

Suppose tenant A and tenant B reside on the same shard. Account `subject-42` in tenant A creates a request to remove an old MFA device. At the same time, there is a password reset request and a recovery link issued before the account was flagged for risk.

A sound design must handle each boundary:

| Scenario | Required handling |
| --- | --- |
| Client alters tenant ID in request | Verify scope against locator and canonical record; reject on mismatch |
| Two requests use the same challenge | At most one conditional state transition commits |
| Old token remains in partition | Reject based on current state, expiration, or epoch |
| Password reset token submitted to MFA removal step | Reject for wrong purpose or missing policy-required evidence |
| Shard is migrated mid-verification | Only the authoritative write domain processes; controlled re-routing |
| Session service has not received event | Maintain access limits per chosen protocol and continue idempotent processing |
| Restoring a backup from before consumption | Re-establish revocations or invalidate old grants before reopening service |

This example shows that balancing record counts across shards is only part of the problem. The design must answer who holds decision authority and how that decision cannot be reversed by stale copies.

## 14. Common design mistakes

**Treating a client-sent shard ID as proof of tenant.** A shard is a storage location; tenant and recovery authority must be verified independently.

**Assuming a token with a unique ID cannot be used twice.** Identifier uniqueness does not stop two concurrent requests from both seeing an unused state.

**Putting recovery in monthly partitions and relying on cleanup for expiration.** Records not yet deleted must still be rejected as soon as they expire.

**Incrementing recovery epoch while verifying against a lagging replica.** Decisions may continue accepting revoked authority.

**Using audit logs as the sole operational state source.** Investigative logs lack locking, transition conditions, or latency suitable for token consumption.

**Storing the same secret in databases, logs, and internal notifications.** Partitioning reduces no risk if every domain holds a copy of the secret.

**Migrating shards without fencing legacy writers.** Two copies of data can become two independent authorities accepting the same grant.

**Assuming recovery completion automatically revokes all sessions.** Session validity depends on revocation enforcement mechanisms and the session service's state.

A sound recovery data partitioning design preserves tenant and subject boundaries, routes to the right authoritative write domain, protects single-use and revocation semantics, and allows data cleanup and infrastructure migration without resurrecting invalidated authority.
