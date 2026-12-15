# Server-side state validation — Verifying Business State on the Server

## 1. Security Goals of State Validation

Server-side state validation means the server checks authoritative state and business conditions before accepting an operation. The goal is to ensure a request executes only at a valid time, on the exact target object, by the right subject, and with still-valid facts.

A UI hiding the "Approve" button after a record is approved does not stop a client from resending the approval API call. A JSON field saying `"status": "APPROVED"` does not prove the object went through the approval workflow. Even values previously sent by the server may already be stale when the client reuses them.

In module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, this lesson turns those risks into concrete requirements:

- Which source is authoritative for determining current state?
- Who is permitted to perform which state transitions?
- Which business conditions must still hold at decision time?
- If state changes concurrently, which outcomes may commit?
- How do we prevent retries or late events from creating duplicate side effects?
- What evidence proves every write path obeys the rules?

The destination is verifiable requirements across design, implementation, and testing—not merely a generic reminder to "validate on the backend."

## 2. Distinguishing Validation Layers

| Validation Layer | Question | Example |
| --- | --- | --- |
| Input format validation | Does data match expected type and representation bounds? | Amount is a positive integer in currency minor units |
| Authentication | Who is the subject sending the command? | Valid login session or service identity |
| Authorization | Does the subject have permission for the object and action? | Approver belongs to the right tenant and holds approval permission |
| State validation | Is the operation valid in the current state? | May only approve records currently pending approval |
| Business invariant checks | What must always remain true after commit? | No self-approval; no spending over budget; no changing beneficiary after approval |
| Concurrency and replay control | Do concurrent or repeated commands break the above conditions? | Only one command transitioning the record to payout wins |

These layers complement one another. Someone authorized to approve still cannot approve a cancelled record. A record pending approval still cannot be approved by an unauthorized person.

Data type checks and token signatures do not replace checking current state. Likewise, a database transaction does not automatically understand business rules unless the application puts the right conditions inside the consistency boundary.

## 3. Running Example: Internal Payout Request

Consider a system managing payout requests with states:

```text
DRAFT → SUBMITTED → APPROVED → PAYOUT_PENDING → PAID
            |
            +→ REJECTED

DRAFT or SUBMITTED → CANCELLED
```

Example policy assumptions:

- The requester may edit draft records and submit them for approval.
- After submission, the content to approve is frozen into a defined revision.
- The approver must hold authority at decision time and must not be the requester.
- Approval binds to exact content revision, amount, and beneficiary.
- Only the payout processing service may move an approved record to awaiting payout outcome.
- Only verified and properly reconciled payment outcomes allow marking as paid.
- Cancellation via normal APIs is disallowed once payout processing has started.

This is an illustrative policy, not a mandatory workflow for every organization. Real systems may have multiple approval levels or adjustment steps, but must specify them as explicit state transitions.

### 3.1. State Object Must Hold Sufficient Information

```json
{
  "request_id": "payreq-482",
  "tenant_id": "tenant-07",
  "state": "SUBMITTED",
  "version": 12,
  "submission_revision": 3,
  "requester_id": "user-19",
  "amount_minor": 2500000,
  "currency": "VND",
  "beneficiary_ref": "beneficiary-91",
  "approved_revision": null,
  "payment_attempt_ref": null
}
```

This object merely illustrates the facts to consider. The JSON copy held by a client is not the final source of decision. The server must read or access authoritative state per the chosen consistency model.

Define the distinct meaning of each version field:

- `version`: concurrency version of the object, changing per specified updates.
- `submission_revision`: revision of content submitted for approval.
- `approved_revision`: revision of content that was approved.

Do not assume an update timestamp can replace a concurrency version. Multiple updates can fall within the same timestamp resolution or originate from different clocks.

### 3.2. Workflow State vs. Technical State

The business state `PAYOUT_PENDING` does not mean a network call is actively running on a specific worker. It may include cases where the command was sent but the final outcome is not yet known.

Technical states of an attempt, such as not sent, sent, outcome unknown, or confirmed, should be managed separately when needed. Do not move the record back to `APPROVED` merely because the client timed out; the provider may have already executed the payout.

## 4. Threat Model and Invariants to Protect

| Scenario | Risk | Invariant or Requirement Direction |
| --- | --- | --- |
| Client sends target state directly | Bypasses mandatory steps | Only the server decides state transitions via supported commands |
| Requester sends self-approval command | Bypasses separation-of-duties control | Requester and approver must differ per policy |
| Client uses stale record copy | Approves modified data | Approval must bind to exact content revision |
| Two approve/cancel requests arrive concurrently | Both conflicting effects get recorded | Only valid outcome combinations may commit |
| Two records share remaining budget | Total exceeds limit despite individual checks passing | Check and reserve budget within appropriate consistency boundary |
| Retry after lost response | Creates two payout jobs | Command identity and deduplication rules at business level |
| Stale or unverified callback | Marks wrong object as paid | Verify source, attempt linkage, facts, and current state |
| Tenant tampers with object ID | Accesses or mutates another tenant's state | Lookups and writes are always scoped by authoritative tenant |
| Revoked permission with stale cache | Executes operation after losing authority | Define permission freshness and decision point |
| Batch path or admin tool writes directly | Bypasses main API guards | Every write path must enforce equivalent policy |
| Fallback to client state when primary store fails | Accepts untrusted facts | Never rely on client or insufficiently guaranteed cache for sensitive operations |

Good invariants can be verified across every committed state. For example:

```text
If state = APPROVED or at subsequent payout steps:
    approved_revision must exist and match payout-eligible content.

If state = PAID:
    a valid payment outcome must exist, bound to exact request and attempt.

For each request and approval revision:
    must not create multiple logical payout commands contrary to policy.
```

Invariants are not checked only upon entering an endpoint. Editing, recovery, data import, and event replay operations must not break them either.

## 5. Sources of Facts and Trust Boundaries

### 5.1. Which Facts Are Authoritative?

| Fact | Source to Use | What Must Not Be Trusted Directly |
| --- | --- | --- |
| Identity and tenant | Verified authentication context and valid membership | Arbitrary client-declared tenant or actor headers |
| Record state | Authoritative state store per consistency model | `status` field in request or long-open page |
| Roles and permissions | Policy and permission data meeting freshness requirements | Client-sent `isAdmin` flag or permission list |
| Approved amount and beneficiary | Server-managed approved content revision | Replacement values in payout execution command |
| Limits and reserved amounts | Limit ledger with appropriate concurrency guarantees | Client-computed totals or stale reads |
| Provider outcomes | Verified and reconciled events/responses | Success state in user's browser |

"Server-side" does not simply mean data resides on any arbitrary server. A lagged read replica or stale cache may be insufficient as the basis for sensitive state transitions.

Requirements must specify authoritative read/write paths, consistency level, and handling when sufficiently trustworthy data cannot be obtained.

### 5.2. Signed Tokens Can Still Be Stale

A signed token can prove content was issued by the key holder and not tampered with. It does not by itself prove internal state remains true at time of use.

For example, a confirmation token for content revision 3 must not approve revision 4. If using challenges or nonces, specify binding to subject, tenant, object, operation, revision, and expiration; and verify required current conditions.

Single-use nonces must also be consumed with appropriate concurrency guarantees. Two concurrent requests must not both treat a nonce as unused and both execute side effects.

### 5.3. UI Supports Experience Only

The server may send a list of available actions for UI display. That list is a hint as of response generation time, not an exemption from checks on future commands.

Every command must still be re-evaluated. If state changed, the API should return conflict or invalid-state results per contract so the client can reload or proceed appropriately.

## 6. Specifying State Transitions with Guards

A transition table should include at least source state, command, subject, conditions, and allowed effects.

| Source State | Command | Subject | Key Guards | Outcome |
| --- | --- | --- | --- | --- |
| DRAFT | Submit for approval | Authorized requester | Complete data, valid tenant, valid content | SUBMITTED; create submitted content revision |
| SUBMITTED | Approve | Authorized approver | No self-approval; matching revision; within policy limit | APPROVED; record approver and revision |
| SUBMITTED | Reject | Authorized approver | Matching revision; reason per policy | REJECTED; record decision trail |
| DRAFT or SUBMITTED | Cancel | Subject authorized to cancel | Payout not yet entered; matching current version | CANCELLED |
| APPROVED | Prepare payout execution | Authorized service | Approval still valid; matching snapshot; required resources/limits reserved | PAYOUT_PENDING; create durable logical payout command |
| PAYOUT_PENDING | Confirm paid | Trusted outcome processor | Matches attempt, amount, currency, beneficiary, and valid outcome | PAID; record outcome reference |

Cases absent from the table are not permitted by default. This includes transitioning from `REJECTED` to `PAID`, modifying amounts after approval, or changing state via generic field assignment.

If business rules allow resubmitting rejected records, define a new command and revision, plus rules invalidating prior approvals. Never silently reuse an approval from earlier content.

A generic update API should not allow clients to arbitrarily edit fields like `state`, `approved_by`, `approved_revision`, or `payment_attempt_ref`. Those fields are outputs of controlled business commands.

## 7. Command Processing Flow

A sound flow may consist of:

1. Validate input size, format, and structure.
2. Authenticate subject and establish authoritative tenant.
3. Look up object within tenant scope and verify action permissions.
4. If an idempotency key is present, handle per binding policy and permission to read current outcome.
5. Fetch state, content revision, and relevant facts from authoritative source.
6. Check guards: source state, revision, separation of duties, limits, and approval conditions.
7. Persist state transition along with related reservations or outcomes via an appropriate consistency mechanism.
8. Persist durable side-effect intent if external systems must be called.
9. Record audit and return a reconcilable response.

This is a responsibility model, not a mandate for one specific SQL sequence. In implementation, several steps must reside inside a transaction or be bound by atomic update conditions; checks passing at step 6 must not become invalid before step 7.

### 7.1. Defining the Decision Point

For sensitive operations, specify when permissions and facts must hold. For example:

> An approval command must be evaluated using permissions effective at the system-serialized decision point. A permission revocation effective before that point must be honored.

If the requirement is that revoking permission must stop even in-flight commands prior to commit, corresponding constraints must be designed. One cannot check permissions once at the start of a request and infer that a stronger policy is satisfied.

When permissions live in another service or are cached, specify acceptable effective lag, policy version, and behavior when verification fails. Do not promise "immediate" checks if the architecture only supplies eventually consistent data.

### 7.2. Failing Safely When Facts Are Missing

When authoritative state cannot be read, payout or approval operations must not fall back to client state to proceed.

The system may return a transient error, queue the command per contract, or ask for retry. If queued, state and permission conditions must be evaluated at execution time per policy; accepting a command does not equate to approving it.

## 8. Atomic Checks and Concurrency

### 8.1. Unconstrained Read-Then-Write Pattern

```text
A reads: record is SUBMITTED
B reads: record is SUBMITTED
A checks and approves
B checks and cancels
A writes APPROVED
B writes CANCELLED
```

If both A and B emitted side effects, the final state cannot reflect a valid history. Placing a guard only in an `if` statement before updating is insufficient.

This is the time-of-check to time-of-use problem: conditions can change between checking and using.

### 8.2. Conditional Updates and Optimistic Concurrency

Conceptual SQL example for a single-object state transition:

```sql
UPDATE payment_requests
SET state = 'APPROVED',
    approved_by = :verified_actor_id,
    approved_revision = submission_revision,
    version = version + 1
WHERE request_id = :request_id
  AND tenant_id = :verified_tenant_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND submission_revision = :expected_revision
  AND requester_id <> :verified_actor_id;
```

Actor and tenant parameters come from verified server context. The client may supply the expected version, but that version is a concurrency detection condition, not proof of authorization.

If zero rows are updated, the application must not consider it approved. It must map this to an appropriate outcome without leaking objects belonging to other tenants.

This example only illustrates a single-record guard. It does not by itself verify approval permissions, cross-record limits, audit, or event-emission intents. Those requirements must be incorporated into the full design.

### 8.3. Locks and Transactions

Another approach is locking required data inside a transaction, then checking and updating. Regardless of approach, specify:

- Which facts belong to the same consistency boundary.
- Whether guards still hold at commit.
- On conflict, whether the system rejects or retries.
- Whether retries re-evaluate state and permissions.
- Lock ordering, wait timeouts, and behavior on deadlock or timeout.

Do not pick an isolation level by name and skip verification. The proper mechanism depends on the data and invariants to protect.

### 8.4. Multi-Record Invariants

Suppose remaining limit is 100, and two different requests both spend 80. Each command may read 100 remaining and see it as valid, even though they do not update the same record.

Per-record versions do not prevent total spending from exceeding the limit. Reserving budget via conditional updates on a shared limit record, appropriate locking, or other serialization may be needed.

```text
Within the appropriate consistency boundary:
    verify record and permissions
    reserve budget if used + reserved + amount <= limit
    transition record state
    persist durable payout intent

If any step fails:
    do not commit a partial combination of updates
```

If data spans multiple services without a shared transaction, design explicit reservation, orchestration, and reconciliation. Do not claim the entire workflow is atomic merely because each service has local transactions.

## 9. Retries, Replay, and Side Effects

### 9.1. Idempotency Must Bind to Command Meaning

After a timeout, the client does not know whether the server processed it. Retries are normal; requirements must specify when repeated commands return old results and when they are rejected.

An idempotency design may bind the key to:

- Tenant and subject or defined identity scope.
- Operation type and object.
- Canonicalized command facts essential to business meaning.
- Durable outcome, processing state, and key retention duration.

If the same key is sent with a different payload, do not silently execute the new command. When returning an old result, still check permission to access the result per current policy; do not let guessable keys expose someone else's data.

Idempotency key expiration does not mean a prohibited duplicate payout command may be created anew. Object-level constraints, such as one logical payout command per approval revision, must persist for the business lifecycle.

### 9.2. Deduplication Not Only at the API Layer

Two requests with different keys can still attempt to pay out the same record. State transitions and business identifiers must be constrained, rather than relying solely on clients using a single key.

A unique constraint can be used for the logical payout command identifier per record and approval revision, combined with current state. However, inserting a unique row in the DB does not automatically ensure the external payment provider executes only once.

### 9.3. Persisting Intent Before Calling Externally

A common pattern is writing the state transition and command-dispatch intent record in the same transaction at the authoritative store. A worker then dispatches the command from that record.

```text
Local transaction:
    APPROVED → PAYOUT_PENDING
    create payment_operation with unique business identifier
    create outbox event
    commit

Worker:
    read event
    send command with supported identifier
    store result or undetermined state
    reconcile before deciding to resend when needed
```

An outbox avoids the gap between committing state and recording intent, but typically still involves at-least-once delivery. Consumers and external systems need appropriate deduplication or reconciliation.

Do not promise "exactly once" merely because a queue or outbox is used. If the external party received the command and the response dropped, the system needs a policy for undetermined states; never lower state to send a brand-new command.

### 9.4. Callbacks and Late Events

A callback with a verified source still requires content validation:

- Does it belong to the right environment, tenant, and mapped object?
- Does it match the created attempt or command identifier?
- Do amount, currency, and beneficiary match the confirmed scope?
- Is the outcome valid per protocol with sufficient evidence?
- Does current state allow applying that outcome?
- Is this a new, duplicate, or out-of-order event?

Stale events must not regress completed states. Mismatched events should be logged and routed to reconciliation rather than forcing state to "match" the received payload.

## 10. Error Contracts and Audit

### 10.1. Errors Must Have Stable Semantics

| Scenario | Behavior to Specify |
| --- | --- |
| Malformed input | Produce no side effects; return schema-compliant error |
| Unauthorized or cross-tenant | Do not disclose out-of-scope data; use consistent error policy |
| Stale version or unsuitable state | Return conflict/invalid result per contract; client may reload |
| Duplicate idempotency key with different payload | Do not re-execute with new content |
| Authoritative state source unreachable | Do not rely on client facts to proceed with sensitive operation |
| External command outcome unclear | Represent as awaiting reconciliation; do not assume failure equals no effect |

HTTP 403, 404, 409, or other codes must be chosen per specific API policy. Status codes are not substitute controls; what matters is zero unauthorized transitions or side effects and zero information leakage.

### 10.2. Trails Must Suffice to Verify Decisions

An audit record may include:

```json
{
  "event_type": "payment_request.approval_decision",
  "request_id": "payreq-482",
  "tenant_id": "tenant-07",
  "actor_id": "user-37",
  "command_id": "cmd-a73",
  "state_before": "SUBMITTED",
  "state_after": "APPROVED",
  "version_before": 12,
  "version_after": 13,
  "submission_revision": 3,
  "policy_version": "approval-policy-8",
  "outcome": "committed",
  "correlation_id": "trace-912"
}
```

Record `committed` only when the outcome actually committed. If a decision is rejected, provide an appropriate categorized reason without logging secrets, tokens, or full sensitive payloads.

For operations requiring durable audit, the design must ensure no gap exists between persisting state and persisting evidence per policy. Application logs written prior to commit can still exist if the transaction subsequently rolls back; do not rely on them alone as evidence that the record transitioned state.

## 11. Illustrative Acceptance Requirements Set

The following requirements apply to the described payout request workflow. Actual thresholds and policies must be confirmed by business and security owners.

| ID | Requirement | Owner | Passing Evidence |
| --- | --- | --- | --- |
| SSV-01 | Every workflow-mutating command must derive tenant, subject, state, and permissions from designated sources; clients must not directly assign state or approval outcome fields. | Application | Attempts to modify system fields and tenant ID; zero unauthorized updates across all inventoried write paths. |
| SSV-02 | Every state transition must obey the approved source–command–guard table; unlisted transitions are rejected and produce no side effects. | Business/Application | Matrix of valid and invalid transitions; tests covering APIs, workers, batches, and admin tools. |
| SSV-03 | Approval is valid only for the specified content revision; changing amount or beneficiary must follow a workflow invalidating prior decisions. | Business | Old-revision approval does not apply to new content; audit links exact revision. |
| SSV-04 | Requester must not self-approve in the example policy; approval authority must hold at decision time per specified revocation rules. | Security | Tests for self-approval, role changes, permission revocation, and in-flight commands under controlled ordering. |
| SSV-05 | Concurrent object guards must be protected via conditional updates, locks, or equivalent; no commit combination violates the transition table. | Application/Data | Parallel tests for approve–cancel, approve–approve, edit–submit, verifying final state and side effects. |
| SSV-06 | Multi-record limits must be checked and reserved via a mechanism preserving aggregate invariants; failures leave no partial state. | Data/Business | Two commands competing for insufficient budget cannot both exceed total; reconcile held and used portions. |
| SSV-07 | Retries of the same command must have published idempotent semantics; changing payload with the same key creates no new command; returning results still enforces read permissions. | Application | Retries before/after timeout, same key different content, and accessing results as another subject. |
| SSV-08 | Each record and approval revision has logical payout commands only per policy; retries, queues, and duplicate callbacks must not increase unauthorized effects. | Application/Integration | Count business records, dispatched commands, and reconciliation outcomes; do not count API responses alone. |
| SSV-09 | External outcomes must be verified and bound to exact command, facts, and current state; stale events must not regress state. | Integration | Tests for spoofed source, wrong reference, mismatched facts, duplicate callbacks, and out-of-order events. |
| SSV-10 | When sufficiently reliable state or permissions cannot be obtained, sensitive commands must not proceed using client facts; queued commands must re-evaluate at execution. | Security/Application | Disconnect authoritative store, supply stale cache, and delay command past permission revocation. |
| SSV-11 | Decisions and transitions must be traceable via actor, tenant, command, revision, commit outcome, and policy version where applicable. | Operations/Application | Audit matches DB and side effects; no false success records upon rollback. |
| SSV-12 | Adding new states, commands, or write paths requires updating the transition table, invariants, permissions, and tests prior to release. | Service Owner | Inventory of endpoints/consumers/batches; design review and test evidence for changes. |

"Every write path" requires a concrete inventory. One cannot verify only the public API while a consumer or operational script still assigns state directly.

### Detailed Specification Template

```text
ID: SSV-05
Goal: prevent conflicting outcomes from both being accepted under concurrency
Risk: R-BL-03 — guard holds at read time but no longer holds at write time
Scope: approve, cancel, and prepare payout for payment_request
Source of truth: designated state store; do not use payload as basis
Conditions:
  - Source state and version must remain suitable at write point
  - Approval revision must match content
  - Permissions and related invariants must follow chosen consistency policy
Outcomes:
  - Only valid state transitions commit
  - Losing commands emit no unauthorized side effects
  - Retries must re-evaluate conditions, not blindly repeat old actions
Owner: application team, in coordination with data team
Tests: T-SSV-04, T-SSV-05, T-SSV-06
Evidence: parallel execution schedule, state, audit, and external effects
```

## 12. Acceptance Test Matrix

Test in a controlled environment with synthetic data and an appropriate external mock or sandbox. Concurrency tests must control ordering or create synchronization points to prove guard contention, rather than merely sending many requests hoping to trigger a race.

| Test ID | Test Condition | Expected Outcome | Traceability |
| --- | --- | --- | --- |
| T-SSV-01 | Client sends `state`, `approved_by`, or another tenant in payload across all inventoried write paths. | Cannot set system fields; cannot access other tenants' objects; zero unauthorized side effects. | SSV-01, 02 |
| T-SSV-02 | Send each command from every state, including terminal states and skipped transitions. | Only transitions with satisfied guards commit; all others follow error contract. | SSV-02 |
| T-SSV-03 | Take an old revision, change amount/beneficiary via valid flow, then attempt to approve or pay out using the old revision. | Old approval is not used for new content; audit reflects exact revision. | SSV-03 |
| T-SSV-04 | Have two commands both read before writing: approve–cancel, approve–approve, and prepare payout–cancel. | Only transition-table-permitted outcome exists; losing command creates no unauthorized side effects. | SSV-05, 08 |
| T-SSV-05 | Two different records compete for a limit sufficient for only one. | Total used/reserved does not exceed limit; no partial commit between budget and record. | SSV-05, 06 |
| T-SSV-06 | Inject faults between state update, command record creation, outbox write, and commit. | Atomic facts are not split; audit does not report success for rolled-back parts. | SSV-05, 08, 11 |
| T-SSV-07 | Retry same key after lost response; reuse key with different payload; send different key for same business item. | Returns outcome per contract; creates no prohibited logical payout commands or unauthorized result leaks. | SSV-07, 08 |
| T-SSV-08 | Repeat callbacks, alter references, facts, or event ordering. | Only valid outcomes apply; no state regression or misattributed payout recording. | SSV-09 |
| T-SSV-09 | Requester self-approves; revoke permission before decision point; run request across permission change. | Enforces separation of duties and permission validity policy; outcomes have audit trail. | SSV-04, 11 |
| T-SSV-10 | Disconnect state/permission store; supply stale cache or seemingly valid client payload. | Sensitive commands do not proceed on untrusted sources; responses follow degradation policy. | SSV-10 |
| T-SSV-11 | Enqueue command then change state, revision, or revoke permission before worker processes it. | Worker evaluates conditions at execution time; prior acceptance does not become execution authority. | SSV-02, 03, 04, 10 |
| T-SSV-12 | External party receives command but response drops; worker or consumer restarts. | Holds unclear state and reconciles; does not create new command causing duplicate payout; state and audit match verified outcome. | SSV-08, 09, 11 |

Acceptance must inspect committed data and actual side effects, not just HTTP codes. Two error responses do not prove safety if two payout commands were still dispatched.

Evidence should record application version, schema, policy, execution schedule, command IDs, before/after state, and reconciliation results. Unclear cases must be reported as failed or requiring investigation, never lumped into passing results.

## 13. Tracing Requirements in the Development Lifecycle

An appropriate traceability chain:

```text
Security objective
    → Abuse or race scenario
    → Invariants and state transition table
    → Requirement SSV-xx
    → Source of truth, transactions, and integration protocol
    → Test T-SSV-xx
    → Audit, metrics, and reconciliation process
```

| Objective | Risk | Requirement | Design/Verification |
| --- | --- | --- | --- |
| Prevent skipping approval | Client sets target state | SSV-01, 02 | Command APIs and server-side guards; T-SSV-01, 02 |
| Approve exact content | Modifying data after reviewer viewed it | SSV-03, 05 | Revisions and approval snapshot; T-SSV-03, 04 |
| Do not exceed limits | Two records share budget | SSV-06 | Concurrency-safe reservation; T-SSV-05 |
| Prevent duplicate payouts | Retries, queues, and timeouts | SSV-07, 08, 09 | Business identity, outbox, and reconciliation; T-SSV-07, 12 |
| Preserve permission revocation | Stale permission data or queued commands | SSV-04, 10 | Decision points and execution-time checks; T-SSV-09, 11 |

When adding new states, changing content edit rules, altering caching, or swapping external providers, re-evaluate invariants and tests. Even on the same endpoint, switching the read source to a lagged replica can change the security conclusion.

Exceptions require scope, expiration, residual risk, compensating controls, and approver. Never omit a write path from the inventory merely because applying the same guards as the main API is inconvenient.

## 14. Common Specification Mistakes

| Writing or Implementation | Problem | Improvement |
| --- | --- | --- |
| "Frontend disabled the button." | Client can still send commands directly | Check guards server-side on every command |
| "Signed token means state is valid." | Signature does not prove state is still current | Check state source and revision binding |
| "Permissions checked so can change state." | Authorization alone does not satisfy workflow conditions | Check state, content, and invariants too |
| "Reading status then updating is enough." | Conditions can change between read and write | Atomic guard or appropriate locking/serialization |
| "Per-record version prevents exceeding quota." | Aggregate invariants can span multiple records | Protect quota data separately or use reservations |
| "Timeout means total failure." | External effects may have occurred | Unclear state, stable ID, and reconciliation |
| "Idempotency key stops all duplicates." | Different keys can still duplicate business intent | Deduplication constraints at object and revision level |
| "Validly signed callback updates immediately." | May target wrong object, facts, or order | Verify command linkage and current state |
| "Internal worker needs no validation." | Queued command may be stale or malformed | Enforce equivalent policy on every write path |
| "Success log proves commit." | Transaction may roll back after logging | Tie audit to actual durable outcomes |

## 15. Practice Exercise

A platform allows creating orders, applying promo codes, paying, and requesting refunds. The client sends both the order total and order status. Two refund requests can arrive concurrently; payment outcomes arrive via webhook.

Perform the following:

1. Identify authoritative sources for prices, totals, state, permissions, and payment outcomes.
2. Draw a state transition table with subjects and guards for each command.
3. State at least four invariants, including total refunds not exceeding refundable amount and promo codes not exceeding usage limits.
4. Write six requirements with IDs, scope, decision points, conflict behavior, and acceptance evidence.
5. Design tests for client-modified totals, stale revisions, parallel refunds, duplicate webhooks, and lost responses.
6. Explain handling when an external command was dispatched but the outcome is undetermined.
7. Inventory APIs, workers, batch jobs, and admin tools capable of mutating state.

A good solution must state what must hold at commit, which facts require consistency, and how to prove side effects stay within permitted scope.

## 16. Requirements Acceptance Checklist

- Are authoritative sources for state, permissions, and business facts specified?
- Are clients restricted from setting server-managed outcome fields?
- Does the transition table list source states, subjects, guards, and allowed effects?
- Are approvals or confirmations bound to exact content revisions?
- Are decision points and permission revocation effects clear?
- Do guards hold at commit, including contention across multiple records?
- Are retries, idempotency, and business deduplication specified separately?
- Do timeouts or unclear outcomes avoid blindly recreating side effects?
- Are callbacks verified across source, content, linkage, and ordering?
- Do queued commands, workers, batch jobs, and admin tools enforce the same validation requirements?
- Does audit accurately reflect decisions, revisions, and commit outcomes?
- Do tests inspect actual data and side effects rather than responses alone?

Server-side state validation provides security value when every command binds to still-valid state and facts, invariants are protected under concurrency, and all side effects can be reconciled against permitted decisions.
