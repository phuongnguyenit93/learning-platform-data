# Idempotent provisioning in PAM

## 1. Why can a single request become multiple privilege grants?

In a Privileged Access Management (PAM) system, provisioning is the process of turning an approved request into actual state: onboarding an account into a vault, assigning safe access, adding an account to an administrative group, creating a policy, or granting temporary privilege. Automation often coordinates multiple components with varying latencies and failure modes.

Suppose a workflow calls an API to grant read access to a service account credential. PAM records the privilege, yet the connection drops before the workflow receives the response. The workflow only knows the call timed out; it does not know whether privilege was granted. If it sends a fresh create command, the system might create a duplicate object, open an extra grant session, or extend access duration.

Idempotent provisioning solves this by ensuring repeated execution of the same intent creates no additional business side effects beyond those already authorized. The goal is not guaranteeing the network delivers only one request, but keeping the provisioning outcome stable when requests, messages, or reconciliation runs occur multiple times.

After this lesson, learners will be able to:

- Distinguish state idempotence, request deduplication, and exactly-once execution guarantees.
- Design resource identifiers, idempotency keys, and operation records for a provisioning API.
- Handle timeouts, partial execution, and races without duplicating or accidentally expanding privileges.
- Protect TTLs, credentials, and audit evidence throughout the PAM provisioning lifecycle.
- Build test scenarios demonstrating that retries never escalate privileges.

## 2. Defining the right scope of idempotence

### 2.1. Repeat operations, preserve meaningful outcomes

For an operation `F` and state `S`, the basic expression is:

```text
F(F(S)) = F(S)
```

For example, the operation "ensure user U has exact privilege R on resource A until timestamp E" must leave the system in the same managed state whether executed once or many times. After the first success, subsequent runs typically verify, return the prior outcome, or record that no change is needed.

Clearly define which state is under consideration. A retry may write extra logs or increment call counters; that does not necessarily break provisioning idempotence. Conversely, creating another grant, issuing another credential, or resetting expiry is a business side effect that must be controlled.

Idempotence also does not mean every call must return the exact same HTTP code or timestamp. One request might return an in-progress status while the next returns completion. What matters is referencing the same operation and the same approved effect.

### 2.2. Three concepts to keep separate

| Concept | Question answered | Limit to remember |
|---|---|---|
| Idempotent operation | Does re-executing the same intent cause extra business changes? | Must cover all effects needing protection, including privileges and TTLs. |
| Request deduplication | Was this exact request previously received and processed? | Remembering requests at ingress alone does not protect connector effects. |
| Exactly-once effect | Was the specific effect applied strictly once within the defined scope? | Cannot be inferred solely from having queues, transactions, or idempotency keys. |

For example, the API writes an idempotency key to its database, then calls a connector to create a user. If the connector finishes creating yet the process crashes before updating the database, the deduplication layer still lacks the final outcome. Recovery depends on finding and verifying the resource on the target system.

### 2.3. Operations that look similar but differ fundamentally

| Operation | Appropriate framing for retries | Common mistake |
|---|---|---|
| Create PAM-managed account | Ensure an account exists with defined identity and attributes. | Generating a new random name after every timeout. |
| Assign privilege | Ensure a specific grant exists with fixed scope and expiry. | Adding another grant or adding extra time on every run. |
| Revoke privilege | Ensure the specified grant is no longer effective. | Deleting the wrong grant just because names or roles match. |
| Rotate credential | Execute a uniquely identified and tracked rotation operation. | Generating yet another password on every retry. |
| Extend privilege | A new intent with a new version and new approval basis. | Treating extension as a side effect of an `ensure` operation. |

Therefore, an `ensure account` API should not automatically rotate passwords, unlock accounts, or reactivate revoked privileges. Changes with different sensitivities need separate intents and execution conditions.

## 3. Starting from intent and security invariants

### 3.1. Describing desired state

Rather than vague requests like "give admin rights to this person," a provisioning request should specify principal, resource, privilege scope, lifetime, and approval basis.

The illustration below is a hypothetical internal contract, not the schema of a specific PAM product:

```json
{
  "tenantId": "tenant-training",
  "intentId": "intent-2026-0042",
  "intentVersion": 3,
  "principalId": "principal-81",
  "targetId": "database-lab-02",
  "managedGrantId": "grant-0042",
  "role": "credential-reader",
  "permissions": ["credential.checkout"],
  "validFrom": "2026-11-27T02:00:00Z",
  "expiresAt": "2026-11-27T02:30:00Z",
  "approvalId": "approval-0042"
}
```

Timestamps in the example use UTC for study purposes only. In real systems, the backend must verify the request against policy and authoritative approvals; never blindly trust client-submitted `approvalId`, `role`, or expiration times.

### 3.2. Invariants that must always hold

Before picking a database or locking mechanism, define the invariants:

1. One privilege-grant intent creates at most one managed grant for that scope.
2. Effective privileges never exceed the set approved for the operation.
3. Retries never push `expiresAt` to a later timestamp.
4. An old request never resurrects a grant that was revoked or superseded by a newer version.
5. No credentials leak through request logs, operation outcomes, or error messages.
6. Only authorized automation may modify resources within its managed scope.
7. Every change traces back to intent, approval, and verification evidence.

Idempotence is an operational property within those constraints. A script that avoids creating duplicate accounts yet keeps adding broader privileges is still not safe PAM provisioning.

## 4. Three identifier types and their distinct roles

### 4.1. Resource identifier

Resource identifiers answer "which object is this." Prefer stable target system IDs and immutable business keys managed by the source system.

For example, a service account might have a source key combining tenant, target system, and inventory service account ID. Once created successfully, store the mapping from source key to the real ID returned by the target system.

Display names like `svc-backup` are rarely enough: identical names can exist in two domains; an old account might have been deleted and a new one recreated. When recovering from timeout, verify identity, domain or target, ownership attributes, and permitted correlation trails.

If the target supports a uniquely constrained external reference, use it to identify the source operation or resource. If only an unindexed, non-unique notes field exists, finding a matching value is insufficient to prove it is the exact resource.

### 4.2. Idempotency key

Idempotency keys answer "is this a resend of the same operation." The client generates the key before the first send, persists it durably in the workflow, and reuses that key for all retries of the same intent.

```text
Same intent + same business payload + same scope → reuse key
New intent or altered business payload          → new operation/key
Timeout                                         → keep same key
```

Never generate a fresh random key inside each retry loop. Never embed passwords, private keys, or access tokens into the key. Nor should you use a service account name alone as the key for every change across its entire lifecycle: creation, role change, and revocation are distinct intents.

The uniqueness scope of keys must be explicit, such as `(tenant_id, operation_type, idempotency_key)` in a privilege-grant API. Beyond that scope, records must bind to the authorized caller or workflow. Keys are not bearer tokens and do not grant permission to read operation results.

### 4.3. Correlation ID and operation ID

Correlation IDs assist tracing flows across services. Operation IDs are backend-issued identifiers for execution and status lookup. Both aid observability, though neither prevents duplicate execution on its own.

| Identifier | Example | Should not substitute for |
|---|---|---|
| Resource ID | `grant-0042` | Idempotency key for all future changes. |
| Idempotency key | `req-73b1...` | Authentication or authorization proof. |
| Operation ID | `op-9f2...` | Proof that the connector executed only once. |
| Correlation ID | `trace-f61...` | Unique key of a grant. |

## 5. Designing a deduplicating API contract

### 5.1. Receiving requests and binding keys to payloads

An illustrative API may receive:

```http
POST /training-api/provisioning/grants
Authorization: Bearer <workload-token>
Idempotency-Key: req-73b1-example
Content-Type: application/json

{
  "intentId": "intent-2026-0042",
  "intentVersion": 3,
  "managedGrantId": "grant-0042",
  "principalId": "principal-81",
  "targetId": "database-lab-02",
  "role": "credential-reader",
  "expiresAt": "2026-11-27T02:30:00Z",
  "approvalId": "approval-0042"
}
```

The server authenticates the workload, authorizes the call, loads matching policies and approvals, then constructs a canonical representation of the business payload. The payload fingerprint must include privilege-affecting attributes: tenant, principal, target, role, expiry, intent version, and relevant constraints.

Canonicalization must follow schema semantics. Whitespace or JSON key ordering differences may be ignored; sort lists only if the schema defines them as unordered sets. Never collapse `null`, omitted fields, and default values if they carry distinct meanings.

Do not accept and trust a client-computed fingerprint. The server computes and compares it. Omit credentials from payloads whenever a secure reference works. For secrets that must be handled, never use plain hashes to mask guessable values; design proper storage, encryption, and redaction.

### 5.2. Response rules

| Situation | Handling in illustrative contract |
|---|---|
| Key absent, valid request | Persist durable operation, return `202 Accepted` with operation ID. |
| Key exists, matching fingerprint, in progress | Return same operation ID and current state. |
| Key exists, matching fingerprint, completed | Return safe outcome of prior operation, do not create new grant. |
| Key exists, mismatched fingerprint | Return conflict error, e.g., `409 Conflict`; do not execute new payload. |
| Caller unauthorized to access operation | Deny per API policy; do not disclose another caller's data. |
| Prior operation no longer allowed to execute | Transition to appropriate state like `canceled` or `expired`; do not re-grant. |

Specific response codes must be documented for the organization's API. Never infer that every API with an idempotency header uses identical HTTP codes or key retention windows.

Replaying historical results must never produce new side effects. If a privilege was granted and later revoked, the old outcome may indicate the earlier operation succeeded, but must never be interpreted as the grant still being active. Lookup APIs should separate operation status from current resource state.

### 5.3. GET, PUT, and POST do not replace business design

HTTP defines `PUT` and `DELETE` with idempotent semantics regarding intended effect, yet using those method names does not fix implementation side effects. A `PUT` endpoint that silently rotates a password on every call still causes provisioning problems.

`POST` can be designed for safe repeatability via explicit keys and contracts. For endpoints using client-specified resource IDs, `PUT` can express desired state enforcement, though concurrency protection, authorization, and target-side handling are still required.

## 6. Durable operation storage and concurrency management

### 6.1. Minimum data fields

An operation record may include:

```text
operation_id
tenant_id
operation_type
idempotency_key
request_fingerprint
intent_id, intent_version
requester_identity, approval_reference
managed_resource_key, target_resource_id
desired_state_reference
state, last_confirmed_step
created_at, updated_at
worker_lease_owner, lease_until, concurrency_version
safe_result_reference, last_error_category
```

`desired_state_reference` points to protected, versioned data; `safe_result_reference` holds no plaintext credentials. Organizations must restrict read access to operation records and enforce appropriate evidence retention policies.

Unique constraints in the data store must protect the idempotency key scope. When two requests arrive concurrently, never use a naive "SELECT not found then INSERT" sequence without unique constraints or equivalents. Both requests could simultaneously observe non-existence.

### 6.2. An operation has only one valid execution owner

Workers acquire ownership via atomic operations, such as version-conditioned updates. Time-bounded leases enable recovery when workers die, but also create scenarios where an old worker keeps running past lease expiry.

If fencing tokens are used, the command-receiving system must actively validate the token or version to reject stale commands. Merely incrementing a token in an internal database does not stop an external connector from applying an already-sent request.

For target systems lacking tokens, conditional updates, or unique constraints, design per-resource serialized execution, recovery mechanisms, and uncertain-outcome handling. Never claim all races are eliminated simply because a distributed lock exists.

Distinct intents modifying the same resource also need concurrency control. Key-based deduplication only merges retries of the same intent; it does not resolve conflicts between a version 3 grant request and a version 4 revocation.

### 6.3. High-level processing flow

The snippet below is flow pseudocode, not a directly runnable program:

```text
handleProvision(request, caller):
    authenticate(caller)
    authorizeRequestScope(caller, request)
    validateSchema(request)
    intent = loadAndValidateApprovedIntent(request)
    fingerprint = fingerprintOfCanonicalBusinessPayload(intent)

    operation = atomicInsertOrLoadByScopedKey(
        request.idempotencyKey, fingerprint, intent
    )

    authorizeOperationAccess(caller, operation)
    if operation.fingerprint != fingerprint:
        return CONFLICT
    if operation.isTerminal:
        return safeHistoricalResult(operation)

    scheduleDurably(operation.id)
    return ACCEPTED(operation.id)

execute(operation):
    ownership = acquireExecutionOwnership(operation)
    validateIntentStillApplicable(operation.intentVersion)
    observeTargetStateWithoutMutation()
    plan = computeChangesWithinManagedScope()
    applyWithRecoveryEvidence(plan, ownership)
    observeTargetStateAgain()
    if approvedPostconditionsHold():
        persistVerifiedSuccess()
    else:
        persistRecoverableOrBlockedState()
```

Pre-execution checks must confirm the intent remains valid, unexpired, and unreplaced. Recording authorization at intake is vital for auditing, but insufficient to let a job queued for hours grant an already-cancelled privilege.

## 7. State machine and recovery after timeouts

### 7.1. Distinguishing in-progress from unknown outcomes

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Applying
    Applying --> Verifying
    Applying --> Unknown: Timeout after sending command
    Unknown --> Reconciling
    Reconciling --> Verifying: Found outcome
    Reconciling --> Applying: Proven safe to retry
    Reconciling --> Blocked: Cannot determine safely
    Verifying --> Succeeded: Postconditions met
    Verifying --> Blocked: Drift needing handling
    Accepted --> Canceled: Intent cancelled
    Applying --> Blocked: Error or unauthorized change
    Succeeded --> [*]
    Canceled --> [*]
    Blocked --> [*]
```

The diagram illustrates a single operation. Revoking after successful issuance is typically a separate operation linked to the corresponding grant and intent version.

`Unknown` does not equal `Failed`. When no response arrives, the command may not have reached the target, may still be running, or may have finished. Handling every timeout by recreating resources causes workflows to duplicate accounts or privileges.

### 7.2. Four common failure points

| Failure point | Remaining evidence | Recovery approach |
|---|---|---|
| Crash before persisting operation | No operation and no target command sent. | Re-ingest using the same key. |
| Operation persisted, connector not yet called | Durable intent exists and no dispatch step occurred. | New worker acquires ownership and continues. |
| Connector processed, response lost | Dispatch step exists; target outcome unconfirmed. | Query and reconcile via stable identifiers before further changes. |
| Target verified, success not persisted | Resource and evidence may already exist. | Re-read target, verify postconditions, then complete the same operation. |

It is not always possible to cleanly distinguish "not yet sent" from "sent before checkpoint written" when logging and dispatching cannot share a transaction. Recovery models must accept this gap and rely on reconciliation or target-side idempotence.

### 7.3. Target outcomes must be verified

For example, after an account-creation error, the connector finds an account with the same name. It cannot be assumed successful yet. Verify exact target, source ID or reliable external reference, account type, and ownership.

If multiple candidates exist or an account belongs to someone outside automation, move to a state requiring attention. Never claim ownership of an object merely because its name matches the desired account.

When checking privileges, do not look only at HTTP 200. Postconditions may include right principal, right role, right scope, right expiry, and absence of extra privileges added by the operation itself. If the target API has propagation delay, use bounded polling and a verifying state; never issue duplicates simply because the first read did not show the change yet.

## 8. Reconciliation: compare state then apply delta

### 8.1. Four steps of a reconciliation cycle

A safe reconciliation cycle comprises:

1. Load the latest authoritative intent and check its version.
2. Read current state along with ownership metadata.
3. Compute the diff strictly within automation-managed scope.
4. Conditionally apply changes, re-read, and record evidence.

For example, a grant needs permission set `D`, while the current permission set actually owned by automation is `A`. When policy allows reconciling that exact grant's permissions:

```text
Permissions to add    = D minus A
Permissions to remove = A minus D
```

This calculation applies solely to the managed scope. Never take all of a user's permissions on the target system as `A` and delete everything outside `D`; the user may hold valid grants from other workflows.

Conversely, if a resource has broader privileges than expected without clear ownership, never ignore the drift and report success. Log the drift and handle per policy. "This operation's grant is right" differs from concluding "the user has no other privileges."

### 8.2. Create-if-absent is insufficient

This pattern can produce duplicates:

```text
Worker A: GET account → not found
Worker B: GET account → not found
Worker A: CREATE account
Worker B: CREATE account
```

Combine measures according to real capabilities: target-side unique constraints, stable external IDs, conditional creates, per-resource locking, and handling conflicts by re-reading. Where targets lack reliable outcome identification, automated creation after uncertain results must be restricted or routed to controlled handling.

### 8.3. Beware of merge vs. replace

Patch APIs that "add this role" can leave overly broad old privileges behind. Replace APIs replacing the whole role list can accidentally strip privileges owned by other workflows. Before implementing, determine which fields automation owns, which endpoints support version preconditions, and whether changing roles requires re-approval.

For shared resources, per-intent separate grant models are usually easier to trace than multiple workflows editing one untracked permission list.

## 9. TTL, JIT, and preventing stale privilege resurrection

### 9.1. Expiry must bind to intent

A pattern prone to privilege extension:

```text
On every run: expiresAt = current time + 30 minutes
```

If retried after 20 minutes, the deadline shifts forward by 20 minutes. A recurring job can keep privileges from ever expiring.

An appropriate pattern for an approved grant:

```text
When intent is accepted: lock expiresAt per policy and approval
On every retry: reuse the locked expiresAt
If expiresAt has passed: do not issue privilege; record expired
To extend: create a new intent and verify matching authorization/approval
```

Expiry must also be enforced at the right layer. A database timestamp does not automatically revoke directory memberships. If the target supports native expiry, verify that setting. If a revocation job is needed, monitor and alert when jobs fail to complete.

### 9.2. Versioning, revocation, and tombstones

Suppose intent version 3 grants access, then version 4 revokes it. An old message for version 3 is redelivered from a queue later. If a worker merely sees the grant missing and performs create-if-absent, the revoked privilege comes back to life.

Check current version and lifecycle state before making changes. Retain tombstones or revocation records long enough to know absence is the desired outcome, not a missing resource to recreate.

Tombstones do not replace concurrency control: workers executing old versions must also be blocked from writing via version preconditions, serialization, or target-side rejection of stale commands. For connectors lacking such features, document limits and maintain procedures for grant/revoke races.

### 9.3. Revoking does not mean all active access has vanished

Deleting a grant may block new access without terminating already-issued sessions or tokens. Revocation contracts must clarify scope: drop membership, revoke lease, invalidate credentials, terminate sessions, or coordinate multi-step actions.

Revoke retries must also be safe: if the exact grant is already absent, postconditions may hold, whereas lack of read permissions or an offline connector must never be interpreted as "revoked."

## 10. Multi-step provisioning and sensitive credentials

### 10.1. Per-step checkpoints

An account onboarding flow may include:

```text
A. Create or identify account on target
B. Register account in vault
C. Attach rotation policy
D. Create access grant per approval
E. Verify and record evidence
```

Never treat these five steps as one atomic transaction if they span multiple systems. Each step needs stable identifiers, postconditions, and recovery info.

If step C fails, retries must identify the account and vault entry from A and B rather than creating another account. If step D exposes access to users, design it to execute only after necessary protective controls are verified.

### 10.2. Compensation must respect ownership

Not every error should roll back by deleting everything. An account might already be used by services or have existed before the operation. Deleting it can cause outages outside provisioning scope.

Compensation touches only resources and changes the operation owns or is authorized to handle. For hard-to-reverse changes, keep an incomplete state, restrict access, alert, and continue controlled recovery.

Compensation commands themselves must handle safe repetition. Never assume one cleanup call succeeds, nor treat cleanup errors as safe restoration.

### 10.3. Do not regenerate secrets when responses are lost

An especially dangerous scenario:

```text
1. Generate credential A.
2. Update account on target with A.
3. Connection fails before vault records A.
4. Retry generates credential B without knowing if target uses A or B.
```

This is a credential-and-state coordination problem, not mere duplicate account creation. Flows must match target and vault capabilities: use dedicated rotation operations, stage candidate credentials in protected storage where appropriate, track application, and verify before publishing the active credential version.

If required info cannot be safely recovered, transition to controlled remediation or rotation. Never report success just because metadata was saved.

Idempotent outcomes typically return resource IDs, operation IDs, or authorized secret references rather than storing plaintext secrets to replay responses. If a product has one-time secret display, design a separate handover protocol for lost client responses; never silently generate new secrets on every client retry.

### 10.4. What does a transactional outbox protect?

An outbox keeps recording the operation in the database and recording the outgoing message in the same transaction, preventing accepted requests from never dispatching jobs. However, publishers can redeliver messages after acknowledgment failures.

Consumers still need deduplication or reconciliation. An outbox does not turn external connector calls into an exact-once effect, nor resolve targets changing secrets before vaults sync.

## 11. Bounded retries and error classification

A retry policy should distinguish these categories:

| Scenario category | Example | Action |
|---|---|---|
| Transient, target state unchanged or determinable | Rate limit, service temporarily busy. | Follow API contract, bounded backoff, reuse key. |
| Unknown outcome | Timeout after sending grant creation command. | Reconcile first; retry only when recovery allows. |
| Invalid data or approval | Disallowed role, expired approval. | Terminate or block, do not retry indefinitely. |
| Key conflict | Old key with altered payload. | Return conflict and require a new valid intent. |
| Resource or version conflict | Resource modified by another workflow. | Reload state, re-evaluate, or block. |
| Authentication or authorization | Workload unpermitted to modify target. | Fix root cause; never auto-escalate privileges to bypass errors. |

Apply exponential backoff and jitter appropriately, cap attempts or total time, and honor target API retry hints if specified. These reduce system pressure without replacing idempotence.

Retry deadlines must also respect intent expiry. If a grant has only seconds left while the target suffers prolonged outages, continuing to grant after privilege expiration violates business rules.

When reconciliation budgets expire, hold clear states like `BLOCKED` or `NEEDS_RECONCILIATION`. Never mark success to clear a queue, nor delete the key and resubmit as a brand-new operation.

## 12. Key retention and late replays

Idempotency record retention must cover client retry windows, queue retention or redelivery windows, workflow recovery durations, and evidence rules. No single number fits all systems.

Once deduplication records expire, an old request may appear new. Therefore, resources still require durable identifiers, intent/version checks, unique constraints, and lifecycle data like tombstones when needed.

Separate two needs: hot storage to deduplicate incoming requests and long-term audit evidence retention. You may omit full responses from hot stores while still retaining enough data to recover and prove changes without exposing credentials.

Never assume idempotency keys are full security replay protection. Workload authentication, token audience and scope restrictions, authority checks, and intent status still must be enforced. A leaked key must never become an access path to another tenant's secrets or outcomes.

## 13. Auditing and operational observability

### 13.1. Evidence to record

Every operation should answer: which user or workload requested, under which approval, what change was intended, what commands were sent, how the target confirmed, what final effective privileges exist, and who handles blocked states.

Useful details include operation ID, intent/version, resource ID, approval reference, timestamps, step progress, retry counts, reconciliation outcomes, and sanitized before/after diffs.

Events can be distinguished such as:

```text
PROVISION_REQUEST_ACCEPTED
DUPLICATE_REQUEST_OBSERVED
TARGET_COMMAND_DISPATCHED
TARGET_OUTCOME_UNKNOWN
RECONCILIATION_MATCHED
PROVISION_POSTCONDITION_VERIFIED
PROVISION_BLOCKED
```

Recording events for duplicate requests does not mean reapplying target effects. Under heavy retries, aggregate appropriately so trails stay traceable without flooding logs.

### 13.2. Metrics to read together

- Duplicate request rate vs. actually newly created operations.
- Operations in unknown target outcome state and duration spent there.
- Key/payload conflicts and resource version conflicts.
- Duplicate grants created, overdue still-active grants, and privilege drift.
- Latency from intake to postcondition verification.
- Incomplete revocation rate or unsynchronized credentials.

Never watch HTTP success rates alone. A system always returning 200 while leaving overdue grants or skipping scope verification is still malfunctioning.

Never log `Authorization` headers, plaintext passwords, private keys, checkout tokens, or secret contents. Operation lookup APIs require authorization and redaction matching other administrative APIs.

## 14. End-to-end scenario: timeout when granting checkout access

### Context

A workload is approved to grant principal `principal-81` credential checkout access on `database-lab-02`, with grant `grant-0042` expiring at 02:30 UTC. The backend accepted intent version 3 and key `req-73b1-example`.

### Progression and handling

| Timestamp | Event | Right decision |
|---|---|---|
| 02:00 | Initial request arrives. | Persist operation with fingerprint and fixed expiry. |
| 02:01 | Connector creates grant yet response lost. | Transition to unknown outcome; do not mark success. |
| 02:02 | Client resends same key and payload. | Return same operation ID; do not spawn independent execution. |
| 02:03 | Recovery worker locates grant via stable ID. | Verify principal, target, scope, ownership, and 02:30 expiry. |
| 02:04 | Postconditions satisfied. | Complete operation, store reconciled evidence. |
| 02:10 | Client sends old key with broader role. | Reject payload conflict, leave grant untouched. |
| 02:15 | Revocation intent version 4 arrives. | Revoke via new operation and prevent version 3 re-issuance. |
| 02:20 | Stale version 3 message reappears. | Recognize intent was superseded; do not recreate grant. |

Had the backend searched only by name or set expiry to `now + 30 minutes`, the 02:03 recovery could have issued wrong privileges or extended access to 02:33. A seemingly successful retry would have altered approved boundaries.

If the grant is not immediately visible due to read lag, the worker should not recreate it instantly. It performs bounded reconciliation, uses target identification or deduplication capabilities, and only then decides whether sufficient proof exists to retry or block.

## 15. Testing idempotence by business effect

Tests must inspect target state and evidence, not merely compare response bodies. Use mock connectors in test environments to intentionally drop responses, delay reads, or inject failures between checkpoints.

| Test case | Action | Must prove |
|---|---|---|
| Sequential retries | Send same key and payload multiple times. | One operation, one grant, unchanged expiry. |
| Concurrent retries | Send concurrent requests with same key. | Unique constraints and ownership prevent uncontrolled execution. |
| Misused key | Keep key, swap target or role. | Conflict; resource unchanged. |
| Crash after target processes | Create grant successfully then kill before checkpoint. | Worker reconciles cleanly without creating new grant. |
| Eventual read lag | Target hides grant briefly after creation. | No duplicate issued; ends verified or clearly blocked. |
| Intent expires in queue | Let worker run past expiry. | Does not create expired privilege. |
| Revoke then replay | Grant v3, revoke v4, replay v3. | Privilege does not resurrect. |
| Same-named resource, different owner | Pre-existing account with matching name exists. | Does not claim ownership or alter that account. |
| Lost secret-bearing response | Simulate credential handover failure. | Does not mint or replay secrets outside designed protocol. |
| Key retention expired | Replay old request after purging deduplication cache. | Lifecycle checks and target IDs still block invalid effects. |
| Over-scoped grant | Target returns broader permissions than expected. | Does not mark success while ignoring drift. |
| Different caller queries operation | Submit another workload's key or operation ID. | Cannot read results outside granted permissions. |

For retry tests, keep the same intent and relevant conditions; time still advances and new intents may arrive, so separately test expiry or revocation changing valid state.

A crucial criterion is that privileges never grow across retries: grant count does not grow, scope does not widen, expiry does not move later, and credentials are not extra-rotated outside defined operations.

## 16. Design anti-patterns to avoid

| Common pattern | Why problematic | Better design |
|---|---|---|
| Generating new UUID inside each retry loop | Backend treats each send as a new intent. | Generate and persist key before first send. |
| Marking success right after HTTP 200 | Response does not prove right privilege and expiry. | Re-read and verify postconditions per target capability. |
| Deleting key upon timeout | Loses correlation to effects that already happened. | Retain operation and reconcile unknown outcomes. |
| Always adding TTL from current time | Retries can keep privileges alive indefinitely. | Persist absolute expiry per approved intent. |
| Ensuring account also rotates secret | Retries can change credentials multiple times. | Separate rotation into its own stateful operation. |
| Using display name to match resources | Risks grabbing wrong account or grant. | Use stable IDs and verify ownership. |
| Internal lock then assuming target cannot race | Stale worker or in-flight command may proceed. | Use real conditional writes/fencing where supported and reconcile on recovery. |
| Reconciling all of a user's privileges | Can strip valid grants owned by other systems. | Scope to managed grants and fields. |
| Retrying all errors indefinitely | Keeps old jobs running past cancellation or expiry. | Classify errors, set deadlines, and check latest intent. |
| Caching secrets inside response cache | Opens extra credential exposure surface. | Store safe outcomes and authorized references. |

## 17. Design exercise

Design a workflow onboarding a service account into PAM and granting checkout access to a workload for 20 minutes. The target API provides stable account IDs but lacks idempotency key support; the account-creation API can time out after succeeding.

Specify:

1. Business key for the account, key for the grant, and idempotency key scope at the internal API layer.
2. Business fields required in the fingerprint, including expiry and intent version.
3. Sufficient evidence to identify an account created before a timeout; when to block.
4. Checkpoints across account creation, vault registration, policy attachment, and grant issuance.
5. How to ensure retries do not extend privileges, re-rotate credentials, or re-grant after revocation.
6. Audit data that can be stored without plaintext secrets.
7. Cases safe for automatic recovery vs. cases requiring operator intervention.

A sound design recognizes target limitations: stable IDs only help once the right resource is located. If an operation-created account cannot be distinguished from another account, no client-side idempotency key solves that gap by itself.

The core of idempotent provisioning in PAM is keeping an approved intent stable across executions: right resource, right privilege, right lifetime, and sufficient verification evidence. Request deduplication, state management, and reconciliation must work together so retries never turn into extra privilege grants.
