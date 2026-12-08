# Replay detection storage

## 1. Why do we need to store anti-replay traces?

A previously valid request can still cause harm when sent again. For example, an employee received approval to issue a promotional voucher to a customer. If the same approval proof is replayed multiple times, the system might issue extra vouchers even though the signature, account, and request data are all valid.

**Replay detection storage** is where evidence is kept that a nonce, message, or operation has already been accepted or processed. It enables the server to distinguish a new request from one that previously appeared, even when the request hits a different process or returns after an outage.

Signatures confirm integrity and origin under the authentication model; they do not remember usage counts. Timestamps limit the acceptance window; they do not prevent two submissions within the same window. A unique nonce only achieves single use when the server has a mechanism to record and arbitrate its consumption.

Running example: the server issues a confirmation request carrying `approval_id`, `operation_id`, a nonce, and an expiration deadline. Upon execution, the system must ensure one approval issues only the permitted number of vouchers, the caller still has object-level permission, and retries create no additional effect.

This lesson focuses on store design and the protocol for using the store. Signature checks, authorization, and business rules must still execute at appropriate boundaries; a nonce table does not replace those steps.

## 2. Defining required guarantees before choosing technology

### 2.1. Distinguishing three goals

| Goal | What must be guaranteed | What must the store support? |
|---|---|---|
| Prevent reuse of single-use proof | The same proof cannot open another new execution | Atomic acceptance arbitration by trusted identity |
| Handle valid retries | Client can retrieve the result or progress of the old operation | Link traces to operations and durable state |
| Preserve business invariants | One approval does not issue extra vouchers beyond allowed scope | Business constraints and execution protocol, not just marking nonces |

Rejecting every repeated request may be right for one kind of single-use proof, yet is not always good UX when a client loses a response. You can replay the old operation's result to a caller who still has permission without allowing the effect to execute a second time.

Conversely, someone might send multiple different nonces for the same approval. If business logic permits that approval to be used only once, bind by `approval_id` or business intent, not by nonce alone.

### 2.2. Illustrative invariants

1. Within the defined scope, a nonce is accepted for only one defined content.
2. An `operation_id` has only one valid processing execution at the controlled write boundary.
3. Voucher issuance effects do not increase solely because a request or message is resent.
4. Traces must continue protecting throughout the entire window an old request can still be accepted.
5. Failing to find a trace after data loss is insufficient proof that the operation did not occur.
6. Querying old results must still check tenant, principal, and object-level permissions.
7. When an outcome cannot be determined, the system must reconcile rather than creating a new execution.

## 3. Designing identifiers and storage scope

### 3.1. Keys must have an explicit namespace

A logical key can be:

```text
(tenant_id, replay_scope, nonce_digest)
```

Here `replay_scope` represents a defined anti-replay domain, such as an issuer and an action type at an audience. There is no single field combination right for every protocol; what is necessary is that the scope matches the single-use semantics of the proof.

Scope components must come from trusted context or authenticated content. If a client can alter `tenant_id`, action type, or audience without those fields being bound to the proof, it can make the same nonce appear under multiple distinct keys.

Avoid accidentally slicing namespaces too narrowly. For example, if the same proof remains valid across multiple equivalent endpoints or multiple signing keys during key rotation, changing endpoints or `key_id` must not open extra uses outside policy. Rotating signing keys does not implicitly reset business usage history.

### 3.2. Nonces, fingerprints, and business identifiers play different roles

- **Nonce:** identifier of the proof or request instance whose replay must be detected.
- **Fingerprint:** trace of meaningful content, used to detect the same nonce attached to different content.
- **Operation ID:** links a request to an in-progress or completed operation.
- **Business identifier:** represents the approval, command, or intent that invariants must protect.

The fingerprint must cover fields affecting the outcome, such as target object, quantity, action type, and approval version. Canonicalization must be consistent. Hashing raw JSON verbatim may treat equivalent representations as different; conversely, normalization that drops critical fields can merge two requests with different meanings.

If a nonce acts as sensitive data or an access capability, do not log raw nonces. The store can save a digest or derived value per security design. Hashing does not hide all links to a user, and store read permissions must still be controlled.

Unpredictable nonces help prevent guessing or pre-claiming in protocols needing that property. However, randomness does not replace recording usage: a very long nonce can still be replayed intact if captured.

### 3.3. Minimal record model

```text
replay_guard
    tenant_id
    replay_scope
    nonce_digest
    request_fingerprint
    operation_id
    accepted_at
    retain_until
    revision

business_operation
    tenant_id
    operation_id
    approval_id
    state
    owner_epoch
    lease_until
    result_reference
```

The anti-replay store does not have to hold all business data. However, it must carry sufficient links to distinguish "accepted", "processing", "completed", and "unknown outcome" if the contract supports those states. Setting a `used=true` column and forgetting all progress makes failure recovery very difficult.

## 4. Choosing storage by required guarantees

| Storage option | Strengths | Limitations to consider |
|---|---|---|
| Single-process memory | Simple, fast access | Lost on restart; invisible to other processes; insufficient for multiple independent workers |
| Shared cache | Can support conditional writes and automatic TTL expiry | Eviction, failover, and data loss can forget traces; not in the same transaction as business data elsewhere |
| Database with unique constraints | Can arbitrate contention and write in the same transaction as local business data | Requires designing indexes, capacity, pruning, and partitioning |
| Durable key-value store with conditional operations | Fits key-lookup patterns at high scale | Must verify consistency, durability, and behavior during partitions or failover |
| Probabilistic filters | Memory efficient, can reduce some queries in suitable designs | Does not replace an authoritative decision source and atomic arbitration |

You cannot choose based solely on single-read latency. For workflows granting privileges, approving commands, or issuing valuable vouchers, losing a single trace can directly reopen unauthorized execution.

Caches remain useful to speed up lookups, yet on a cache miss the write path must go through an authoritative source or an equivalent business barrier. If the database holds evidence while the cache is out of sync, do not re-execute merely because the cache returned empty.

For filters like Bloom filters, positives can be false positives and require verification to avoid false rejections. Negatives from a stale replica also do not prove an operation never appeared. Even with complete filter data, two concurrent requests still require arbitration at an authoritative source.

## 5. Acceptance must be an atomic operation

### 5.1. Why read-then-write is insufficient

An error-prone implementation:

```text
if nonce not found:
    execute business logic
    save nonce as used
```

Two requests can both fail to see the nonce and both execute the effect. Moving the nonce save before the effect still does not fully address crashes and coupling with the business transaction.

What is required is an atomic arbitration point: only one request establishes the operation for that logical key. For example, a unique constraint can be:

```sql
UNIQUE (tenant_id, replay_scope, nonce_digest)
```

Only one insert for the same key is accepted under database semantics. Losing requests must not change the nonce and continue on their own as a new operation. They must be handled per the duplicate or conflict request policy.

### 5.2. Authenticate before allocating traces

Before writing an authoritative trace, verify format, size, authentication proof, scope, and required time windows. If anyone can write an unauthenticated nonce, an attacker can pre-claim nonces or fill the store.

Afterward, checking current permissions, approval state, and related invariants must coordinate with the enforcement boundary. Early checks reduce load; they do not eliminate checking conditions that can change before commit.

Key collision errors must also be handled per the transaction semantics of the database engine in use. Do not assume you can catch an insert error and continue running queries inside the same aborted transaction.

## 6. Binding traces to transactions and operation state

### 6.1. Business logic entirely within the same database

For a short operation writing only local data, one transaction can write the trace and effect together:

```text
authenticate request, check scope and time window

begin transaction
    establish replay_guard via unique key
    check permissions and approval state at enforcement boundary
    establish operation by business identifier
    record effect with corresponding unique constraint
    record result and outbox if needed
commit
```

If the transaction is confirmed rolled back and there are no external effects, the trace written in that transaction also rolls back. Policy may permit retrying because the business action never occurred. If security policy requires consuming a proof immediately upon acceptance even when business logic fails, a separate acceptance model recording the failure outcome is needed; do not accidentally pick a policy merely by where the insert statement sits.

Do not call an external service and rely on this transaction rollback to claw back the effect. Local transaction boundaries do not cover external effects.

### 6.2. Durable command acceptance followed by background processing

For long-running operations, acceptance can commit first:

1. In a transaction, record the trace, create the durable operation or command, and record the enqueue intent if needed.
2. A worker claims processing ownership of the operation by state and version.
3. The worker records effects, checkpoints, and state within appropriate transaction boundaries.
4. Retries look up the same operation; no additional command is created for the same proof.

The "received" record must now point to recoverable work. If only the trace is written and a crash occurs before creating the command, all retries may be rejected even though the business action was never executed. Writing the trace and command in the same transaction prevents that local gap.

A unique constraint on the operation is not enough to prevent one worker from executing it twice. Effect-producing steps also need identifiers, processing ownership, and corresponding unique constraints or conditional checks.

### 6.3. Server-pre-issued nonces

If the server already stored the nonce when issuing proof, usage can be a conditional update:

```sql
UPDATE issued_action
SET state = 'ACCEPTED',
    operation_id = :operation_id,
    revision = revision + 1
WHERE tenant_id = :trusted_tenant
  AND action_id = :verified_action_id
  AND state = 'ISSUED'
  AND expires_at > :authoritative_now;
```

This is illustrative SQL. Constraints on principal, target object, fingerprint, and authorization must also be enforced by design. Any updated row count other than 1 forbids executing the effect; distinguish used, expired, nonexistent, or unauthorized proof without leaking disallowed information.

If using durable acceptance, creating the operation must share the transaction with this state transition. If using a direct transaction, local effects and nonce consumption must coordinate within the chosen boundary.

## 7. What failure windows do two stores create?

Suppose a cache holds nonces while a separate database holds voucher issuance. Two separate commands do not automatically become a single joint transaction.

| Order and failure point | Potential consequence |
|---|---|
| Write cache as used, then crash before business write | Retries are blocked even though no voucher was issued |
| Commit business write, then crash before cache write | Retries miss the trace and issue extra vouchers |
| Write cache, business execution takes longer than TTL | Cache expires while effect is still processing; another request restarts |
| Cache failover loses confirmed records | Old requests look like new requests |
| Delete cache entry when worker reports timeout | Effect may have committed or is running elsewhere |

An operation like "create key only if absent, with TTL" can be a good arbitration point within that store, yet does not prove business data in another store shares the same fate.

This can be resolved by placing the authoritative trace and local command/effect in the same database; or using a fully designed durable command-handling protocol, effect identifiers, and reconciliation. Do not force strong guarantees out of an ephemeral cache key when the business model can arbitrate in the operation ledger.

If using leases to coordinate workers, lease expiry only permits considering ownership transfer. The old worker may still be running. Monotonically increasing fencing tokens or equivalent checks are needed at relevant write points. That mechanism only protects places that actually check it, and does not recall an already-sent external call.

## 8. Operation states and handling repeated requests

An illustrative state machine for an accepted operation:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROCESSING: Claim processing ownership
    PROCESSING --> SUCCEEDED: Effect confirmed succeeded
    PROCESSING --> FAILED_NO_EFFECT: Confirmed no effect
    PROCESSING --> UNKNOWN: Outcome cannot be determined
    UNKNOWN --> SUCCEEDED: Reconciliation confirms succeeded
    UNKNOWN --> FAILED_NO_EFFECT: Reconciliation confirms no effect
```

These are operation states, not client-submitted state transitions. Old proof must never revert `SUCCEEDED` back to `ACCEPTED`.

When encountering the same logical key:

| Condition | Handling |
|---|---|
| Different fingerprint | Reject conflict; do not execute new content |
| Same content, processing | Return progress/reference or reject duplicate per contract |
| Same content, succeeded | May replay result to authorized caller; do not re-execute |
| Unknown outcome | Route to lookup or reconciliation, do not treat as unhappened |
| Confirmed failure with no effect | Apply chosen policy: preserve failure or allow controlled retry |
| Trace exists but outcome data missing | Treat as a recovery issue; do not delete trace to blindly retry |

A network error after commit is a classic example of an unknown outcome to the caller. Logging "timeout" does not prove the transaction rolled back. Similarly, a worker reporting failure must not overwrite a succeeded status established by another valid execution.

## 9. Retention: how long to keep traces?

### 9.1. Relationship to the proof acceptance window

If proof carries an authenticated `expires_at` and every accepting endpoint enforces that deadline, traces must survive at least past the latest time old proof could still be accepted per policy.

Qualitative example:

```text
latest possible acceptance mark
    = proof deadline
      + time tolerance allowed by protocol

trace pruning eligibility mark
    must lie after the latest acceptance mark
    and satisfy operation state, queue, and recovery retention requirements
```

Do not assign one default TTL to all nonces. Calculate from the actual cutoff the protocol uses, including cases where a nonce was issued well in advance and used very late.

If there is no trustworthy acceptance deadline, deleting all traces after a finite TTL opens the door to late replays. In that case, still-protected business identifiers or a different acceptance policy are required. Unauthenticated client-modifiable timestamps do not create a safe bound.

### 9.2. Acceptance differs from queued execution

A request can be accepted before its deadline and processed by a worker after the deadline. If policy permits that, the worker must process the established command rather than re-treating it as a brand-new unseen request.

Retaining acceptance proof may not cover the full internal retry duration. Operation state or effect identifiers must also be retained as long as queues can redeliver. If operators can replay jobs days later, request age at the API gateway does not bound internal message age.

### 9.3. Pruning responses and pruning traces are two separate tasks

Response bodies can be pruned earlier to save storage or drop sensitive data, while keeping a minimal record linking the nonce to the operation. This minimal record is often called a tombstone.

Do not delete in-progress or unknown-outcome operations merely because they are old. High age may be a signal needing reconciliation. Terminal state, acceptance deadlines, internal replay windows, and recovery requirements must all be evaluated before final evidence pruning.

Cleanup must also re-check conditions when deleting. A candidate list read earlier may have become stale because another request extended or transitioned state. Use appropriate version/state conditions and coordinate with the write protocol; do not unconditionally delete by a stale ID list.

## 10. Multiple processes, multiple regions, and disaster recovery

### 10.1. Every node allowed to accept must share arbitration

If two servers are both allowed to accept the same proof while each uses a local nonce set, two concurrent requests can both pass. Syncing nonce sets afterward cannot erase an effect that already happened.

Across multiple regions, replicating traces via eventual consistency may fail to meet global single-acceptance requirements. Appropriate choices are needed, such as routing a scope to a single authoritative writer with safe failover, or using a cross-region consistent arbiter meeting requirements. The label "distributed cache" does not automatically guarantee this.

### 10.2. Not found after restore does not mean never used

A backup might have been taken before a voucher was issued. Restoring traces back to that point while an external system still holds the voucher can allow old requests to be accepted again.

Recovery plans must preserve or reconcile the operation ledger, effect identifiers, inbox/outbox, and relevant anti-replay traces. When data completeness after recovery cannot be determined, sensitive actions in the affected scope may need temporary blocking until a safe state is established.

Revoking or rotating auth keys can bound some old proofs, yet does not automatically reconcile already-accepted commands or already-sent external effects. Handle each boundary rather than treating key rotation as erasing all replay risks.

## 11. Store outages, overload, and information leaks

### 11.1. What to do when arbitration is unavailable?

For sensitive actions such as granting permissions, using single-use approvals, or issuing valuable vouchers, if the authoritative arbitration source is unreachable, never silently skip anti-replay checks. Temporarily reject, ask to retry, or accept into another durable store only if that store itself upholds required invariants.

If the business database with strong constraints and state remains reachable, a cache failure does not necessarily force a full system halt. However, that means falling back to an explicitly designed equivalent protection mechanism, not letting every request pass unchecked.

Store read errors must be distinguished from "record not found". Turning a connection exception into an empty result can directly allow old requests to execute again.

### 11.2. Do not let callers fill the store

An attacker can send many distinct nonces to consume storage even when individual requests are not replays. Limit request sizes, nonce length, operation creation rate, pending job counts, and resources per tenant or principal as appropriate.

Do not rely solely on short TTLs to solve overload: shrinking TTL below the window needing protection turns a capacity issue into a business logic security flaw. Reject excess work before expensive allocations, prune large responses first, or allocate quotas per policy.

If the server pre-issues nonces, also cap unconsumed issued nonces. Simply issuing nonces without causing effects can still fill the `issued_action` table.

### 11.3. Observability data and access control

Track duplicate counts, fingerprint conflicts, unknown-outcome operations, store latency, arbitration errors, cleanup backlog, and records exceeding expected age. Do not use nonces, tokens, or personal data as unbounded-cardinality metric labels.

Logs should prefer `operation_id`, appropriate scope identifiers, and result codes. Do not log raw approval proofs or secrets. APIs returning repeated-request responses must filter by authorization; never allow probing a nonce to discover whether another tenant's transaction or object exists.

## 12. Anti-replay across messages and external services

### 12.1. Inbox and effects in the same transaction

When a consumer receives a message, a common pattern is writing an inbox record by event identifier and writing local effects in the same transaction:

```text
begin transaction
    establish inbox by trusted source and event_id
    check version, state, and business rules
    write local effect
    write outbox for next step if any
commit

acknowledge message after knowing commit succeeded
```

If the consumer commits and crashes before acknowledging the message, the broker may redeliver. The inbox helps the next delivery recognize the old result. If acknowledging first before committing, a crash can drop the work.

Event identity must bind to trusted source and content per contract. If the sender keeps the same event yet generates a new `event_id` on every retry, the consumer also needs a business identifier to prevent the same intent from creating extra effects.

### 12.2. Outbox does not recall already-sent effects

An outbox preserves send intent within the local transaction, yet the dispatcher can send successfully and crash before marking sent. The receiver must still handle repeated messages.

Inbox or lock retention at the receiver must suit the sender's replay horizon. If the receiver has already forgotten the key, resending with the same identifier can also cause a new effect depending on its contract. For unknown outcomes, look up by business reference or route to reconciliation; do not invent a new identifier to retry.

If the external party does not support mechanisms necessary to prove an effect occurs only as intended, the system must not promise that guarantee based solely on a local nonce store. Identify limits, defer effects, or establish appropriate compensation procedures.

## 13. Design flaws vulnerable to exploitation

| Flaw | Attack or failure scenario | Control |
|---|---|---|
| Storing nonces in per-machine memory | Send same request to two servers | Use shared arbiter or consistent acceptance routing |
| Non-atomic read-then-write | Send two requests simultaneously | Use conditional operations or unique constraints |
| Marking only after effect | Crash after issuing voucher before recording nonce | Bind trace and effect/command in an appropriate durable boundary |
| Marking beforehand without recovery command | Crash after marking blocks all retries | Write trace and work in the same transaction |
| Cache miss treated as unexecuted | Eviction or failover wipes trace | Query authoritative source and business constraints |
| Deleting trace on timeout | Replay an already-committed effect | Preserve unknown-outcome state and reconcile |
| Deduplicating only by nonce | Use multiple nonces for the same single-use approval | Protect approval ID or business intent as well |
| Client-chosen namespace | Change tenant, audience, or action type to evade records | Bind scope to trusted context and proof |
| TTL shorter than acceptance window | Wait for trace expiry then resend still-valid proof | Align proof deadline, retention, and processing paths |
| Bypassing on store disconnect | Overload store then replay requests | Distinguish errors from absence; maintain equivalent protection |
| Replaying results without authorization check | Use old key after permissions are revoked | Check current authorization before returning data |

## 14. Testing replay detection storage

Tests must induce concrete execution schedules, not merely send two requests sequentially. Inject pause points before insert, after trace write, before commit, after commit before response, and before message acknowledgment.

| Scenario | What to verify |
|---|---|
| Two requests with same nonce arrive concurrently | At most one new acceptance within defined scope |
| Same nonce, different content | Second content not executed; conflict reported per authorization |
| Same nonce via equivalent endpoints | Does not open additional uses outside protocol scope |
| Different nonces, same single-use approval | Business invariant still prevents over-issuance |
| Two processes or two regions accepting together | Do not rely on isolated nonce sets or unsynced replicas to both accept |
| Crash after trace write, before command creation | No state permanently blocking retries without recoverable work |
| Crash after commit, before response | Retry recognizes old operation; voucher count does not increase |
| Old worker continues after lease expires | Does not write out of authority or duplicate effects uncontrollably |
| Cache eviction | Authoritative source still blocks duplicate operations |
| Store disconnected | Does not turn error into not-found and proceed |
| Trace near pruning mark | Proof still eligible for acceptance remains protected |
| Cleanup racing with updates | Does not delete based on stale version or state |
| Very late replay from queue | Operation or effect identifier still handled per contract |
| Restoring old backup | Does not assume effects still present elsewhere never occurred |
| Revoke permissions then replay | Does not leak old results or allow unauthorized continuation |
| Submit many invalid nonces | Does not pre-claim trusted nonces or create unbounded records |
| Key rotation during overlap window | Same business intent does not gain extra uses from changing verification key |

Assertions should rely on effective effect counts, approval links, operation state, inbox/outbox, and data remaining after crash. Two requests receiving different error codes do not sufficiently prove invariants hold.

## 15. Decisions to finalize during implementation

- Is single-use scope defined by nonce, approval, intent, or which combination?
- Where is the authoritative arbitration point, and do all nodes allowed to accept use it?
- Is the trace written together with the effect or with a recoverable durable command?
- After a timeout, what data indicates success, no effect, or reconciliation needed?
- Until when can proof still be accepted, and how are traces retained accordingly?
- When caches lose data or stores become unreachable, which invariants remain protected?
- Are repeated requests rejected or returned old results, and where is read authorization checked?
- Do queues, external services, and recovery flows preserve business identifiers?
- Does cleanup re-check conditions and avoid deleting barriers for unfinished work?

Reliable replay detection storage requires combining accurate identifiers, atomic arbitration, appropriate durability, and coupling with the business lifecycle. Storing a set of nonces is only one part; the final guarantee must be proven at both acceptance and effect-creation boundaries.
