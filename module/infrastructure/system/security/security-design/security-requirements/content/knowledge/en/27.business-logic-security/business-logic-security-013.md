# Idempotent business operation — Specifying Idempotent Business Operations

## 1. Why Is Business-Level Idempotency Needed?

A client sends a command, receives no response, and retries. That does not mean the first attempt did not run: the server may have committed yet lost the connection before returning the result.

If every submission creates a new effect, a network glitch can turn into two charges, two refunds, two promo redemptions, or two data-export jobs. Idempotency ensures re-executing the same logical command creates no additional business effects beyond contract.

In module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, requirements must go further than "the API must support an idempotency key." Specify:

- What constitutes the same business intent?
- Which tenant, subject, and operation types scope command identification?
- How is the same key with different content handled?
- Can concurrent submissions both slip past deduplication checks?
- After crashes, timeouts, or lost responses, which state is trustworthy?
- What remains guaranteed after outcome retention expires?
- When calling externally, what evidence confirms whether effects occurred?

This lesson uses partial refunds on a payment transaction. Numbers and policies are illustrative assumptions, not default values for every system.

## 2. Understanding the Exact Meaning of Idempotency

### 2.1. Idempotency Binds to the Same Command and Contract

Conceptually, for a fixed command `C` and state `S`:

```text
apply(C, apply(C, S)) has the same permitted business effects
as apply(C, S)
```

This does not require every response to be byte-identical. The first call may report newly created, subsequent calls may report existing outcomes. Response timestamps or per-call traces may also differ, provided no prohibited extra business effects occur.

Define which effects are covered by the commitment. Refunds must not repeat, yet the system can still record an audit event for each client retry. Conversely, if a legally or business-significant notification must not emit multiple times, it belongs inside the corresponding deduplication scope.

### 2.2. Idempotency Does Not Mean No-Op

A refund command alters balances and state. It remains idempotent if retrying the same command creates no second refund.

Similarly, "create account" is not naturally idempotent merely because duplicate emails are rejected. Contracts may require returning the prior creation result, checking read permissions, and distinguishing a fresh attempt from replaying an old command.

### 2.3. Related Concepts

| Concept | Main Guarantee | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Request deduplication | Detects some duplicate requests | Business effects do not repeat across all write paths |
| Idempotency key | Provides an identifier for retries of the same command | Key is properly scoped, durably stored, and content-bound |
| Unique constraint | Prevents duplicates across chosen columns | Those columns accurately model business meaning |
| Optimistic concurrency | Detects concurrent version changes | Two commands with different IDs do not jointly create prohibited effects |
| Message deduplication | Identifies already-processed messages | Two different message IDs do not represent the same logical operation |
| Rate limit | Limits call rate or frequency | A few permitted calls can still create duplicate effects |
| Authentication/authorization | Right subject and permissions | Retries create no extra effects |
| Security replay protection | Restricts reusing messages outside permitted conditions | All valid retries are processed idempotently |

An idempotency key is not a credential, not an access permission, and not automatically a complete protocol replay-protection mechanism.

## 3. Running Example: Partial Refund

Suppose `payment-719` has a refundable amount of 1,000,000 in the system's storage unit. Staff wishes to refund 200,000 for a business case `refund-case-42`.

Illustrative invariants:

```text
One refund_case may create one logical refund operation per policy.

Retries of the same operation create no additional refunds.

Total refunded + held for refund never exceeds refundable amount.

Each refund belongs to the exact tenant, transaction, and authorized subject.

An undetermined outcome from the payment provider is never treated as having no effect.
```

If business rules permit multiple partial refunds, two 200,000 refunds are not necessarily duplicates. They may be two independent decisions. Thus, never infer identical intent solely from amount and payment ID.

Conversely, a client changing the idempotency key must not create a new refund for the same `refund-case-42` if policy allows only one operation. That is the difference between API-layer deduplication and business-layer invariants.

### 3.1. Two Identifier Types to Distinguish

| Identifier | Role |
| --- | --- |
| Idempotency key | Links retries of a command across the API contract |
| Business operation ID | Identifies the business operation controlled across its lifecycle |
| Message/event ID | Identifies one delivery unit in event systems |
| Provider reference | Links to external processing attempts or outcomes |
| Correlation ID | Aids multi-step tracing; not itself a deduplication key |

Identifiers can map to one another yet must not be arbitrarily swapped. A new correlation ID on each retry must not alter the operation ID.

### 3.2. Do Not Infer Intent Solely from Payload

Two commands with identical payloads may be two distinct valid transactions. One command with a different payload due to retry timestamp fields can still represent the same intent.

Requirements must identify attributes defining command meaning. Identifiers managed by the business workflow are often necessary when preventing clients from swapping keys to bypass controls.

## 4. From Threat Model to Requirements

| Scenario | Consequence | Requirement Direction |
| --- | --- | --- |
| Client retries after lost response | Two refunds for one intent | Durable result storage, lookup, and replay under same command |
| Two requests with same key arrive concurrently | Both see key nonexistent | Claiming processing authority must be atomic |
| Same key with increased amount | Alters content of already-received command | Bind key to server-computed fingerprint |
| Swap key while keeping same refund case | Exceeds business limits | Unique constraint or guard by operation ID |
| Another tenant uses guessable key | Leaks outcomes or hijacks command | Scope keys from auth context; authorize reads on replay |
| Token refresh shifts namespace | Retry misread as new command | Logical identity stable per contract, not tied to ephemeral tokens |
| Worker dies after effect before marker | Consumer re-executes effect | Marker and mutation commit together when in one data store |
| Lease expires while old worker still runs | Two workers concurrently create effects | Never treat expired leases as proof old task stopped |
| External processes then response drops | Sending new command causes extra refund | Unclear state, stable ID, and reconciliation |
| Purging dedup history too early | Old replay becomes new command | Retention and business invariants do not rely solely on result caches |
| Dedup store loses connectivity | System skips controls to continue | Explicit degradation policy; sensitive commands never run blind |
| Minting infinite new keys | Exhausts memory, storage, or metrics | Bound key length, traffic, and cardinality |

Idempotency must defend against both accidental faults and intentional retry abuse. However, it does not replace total refund limit checks or action authorization.

## 5. Idempotency Key Contract

### 5.1. Key Scope

A namespace may be specified as:

```text
scope = verified_tenant
      + contract_logical_identity
      + operation_type

dedup_identity = scope + idempotency_key
```

Logical identity can be user, client app, or service per policy. Decide clearly so rotating an access token does not inadvertently change the command, and someone else cannot read outcomes merely by knowing a key.

Tenant and principal must never come from arbitrary payload fields. If a system supports delegation or acting on behalf of others, specify actor, represented subject, and corresponding deduplication scope.

### 5.2. Generating and Reusing Keys

Clients must generate one key per intent and reuse that key when retrying. Never mint a new key on every timeout.

In the example, the contract accepts ASCII keys per published schema, 16 to 128 bytes long. Keys should come from suitable random sources or design-guaranteed unique generators; length alone does not prove unpredictability.

The server must still authenticate and authorize. Hard-to-guess keys reduce some risks yet never excuse skipping access checks.

### 5.3. When Recording Begins

Specify which errors are recorded as command outcomes and which occur prior to command acceptance.

An illustrative policy:

- Malformed or unauthenticated errors: perform no business logic; disclose no information about keys outside scope.
- Command accepted then rejected by a final business decision: persist rejection outcome if contract chooses so.
- Transient error prior to durable intake: client may retry with same key.
- Durable intent created yet effect outcome unknown: never auto-delete command; move to pending or unclear.

Never arbitrarily store every error as a permanent outcome. Nor delete every error to allow retries, since response failures can happen after effects committed.

### 5.4. Responses Need Not Be Byte-Identical

The same command can return a stable operation ID and consistent business outcome. Response codes or "already processed" indicators must follow the API contract.

If storing responses for replay, protect sensitive data and check current permissions before returning them. Stored responses must never become a bypass to read data after permissions were revoked.

## 6. Binding Keys to Command Content

### 6.1. Server-Determined Fingerprint

If the same key can be sent with different content, the server must detect conflicts rather than silently using or executing the new content.

Fingerprint input data may include:

```text
operation type
business operation ID
payment ID
normalized amount and currency
related recipient objects
revision or meaning-determining attributes
command semantic version when needed
```

The server computes the fingerprint from validated data. Never trust a client-sent fingerprint as proof of unchanged payload.

### 6.2. Canonicalization Must Follow Schema

Specify clearly:

- Numeric types, units, and representation forms.
- Which fields are mandatory and what defaults mean.
- Which element orderings matter and which do not.
- Whitespace or character handling per field type.
- Which attributes belong to business content.
- Which attributes are merely per-submission metadata.

Exclude per-retry trace IDs or transport timestamps from fingerprints when they do not alter command meaning. Conversely, omitting recipient, revision, or currency from fingerprints can collapse two different commands into one.

Do not normalize account names, object codes, or Unicode in ways that conflate distinct values. Sorting JSON keys alone is insufficient if the schema still suffers numeric-type or default-value ambiguities.

### 6.3. Same Key, Different Content

An illustrative behavior returns a conflict error per contract, executes no new effects, and leaves the old fingerprint unchanged.

Conflicts need appropriate metrics and trails, without logging full sensitive payloads. Fingerprints of low-entropy or predictable-structure data should also not be treated as fully anonymized.

## 7. Processing State Model

A minimal model that can be used:

| State | Meaning | Behavior on Same-Command Retry |
| --- | --- | --- |
| `IN_PROGRESS` | Durable intent exists or holding processing right per chosen model | Creates no new effects; returns status or bounded wait |
| `SUCCEEDED` | Contract business outcome durably recorded | Returns readable outcome |
| `REJECTED` | Final rejection decision recorded for this command | Returns decision per contract; never silently re-evaluates as new |
| `UNKNOWN` | Effect may have occurred but outcome undetermined | Looks up/reconciles; never treats as unexecuted |

This is an illustrative model, not mandatory state names. A strictly local-processing system might not need `UNKNOWN`. A multi-step system may need finer-grained states.

### 7.1. Final Rejection vs. Transient Errors

Suppose a command was accepted and rejected because business rules disallow the refund. If the contract records this as a final outcome, retrying the same command returns that decision.

If an authorized person wants a new business decision after conditions change, they must go through a new workflow with appropriate IDs and authority. Never simply swap keys to resurrect a disallowed request.

Conversely, a network glitch before durable command intake need not produce a `REJECTED` decision. Classify based on actual evidence.

### 7.2. Cancellation Is a Controlled Operation

Never cancel work by deleting the idempotency record. Deleting does not undo already-occurred effects and can let replays run as new commands.

If cancellation is allowed, provide a cancel command with permissions, guards, separate ID, and audit. An operation already dispatched externally may not cancel immediately; outcomes must be represented honestly.

### 7.3. Stale States Must Not Overwrite New Outcomes

Late workers or callbacks must not arbitrarily revert `SUCCEEDED` back to `IN_PROGRESS` or `REJECTED`. Updates require state conditions, versions, or equivalent guards.

An error response from an earlier attempt does not prove the command ultimately failed if another attempt or reconciliation already confirmed success.

## 8. Atomic Execution Within One Data Store

### 8.1. Check-Then-Execute Pattern with a Race

```text
Request A: key K absent → allow execution
Request B: key K absent → allow execution
A creates refund
B creates refund
A and B then record processed markers
```

Having a deduplication table is insufficient if claiming execution authority and effects are unprotected.

### 8.2. Unique Constraint for Command Identity

A conceptual structure might include:

```text
idempotency_command:
    tenant_id
    principal_scope
    operation_type
    idempotency_key
    payload_fingerprint
    business_operation_id
    state
    result_reference
    created_at
    completed_at
    result_retention_until

UNIQUE(tenant_id, principal_scope, operation_type, idempotency_key)
```

Define additional constraints by business operation ID per policy. Unique constraints must exist where competing requests actually coordinate; an in-memory map per instance does not protect the whole cluster.

### 8.3. Synchronous Pattern with Local Effects

When all related mutations reside in one store with suitable transactions, command recognition, business mutations, and outcomes can share one commit unit:

```text
authenticate_and_authorize(command)

begin transaction
    try claiming dedup_identity atomically
    if already present:
        verify fingerprint and read outcome per policy
        do not execute effects again
    if claim succeeded:
        check guards and reserve refund limit
        create unique refund operation per policy
        perform required local mutations
        write outcome, audit/audit intent, and required events
commit

return outcome after commit and durability conditions are met
```

This is pseudocode. Read behavior for competing requests depends on transactions and isolation levels. If the processor's row is uncommitted, another request may block or hit conflicts rather than always reading an `IN_PROGRESS` row.

Wait times must be finite. After wait timeouts, never drop locks to run an independent duplicate copy.

### 8.4. Markers and Effects Must Bind Together

Creating a refund and recording the marker in a separate transaction opens a crash window allowing duplicates.

Recording `SUCCEEDED` before creating effects can cause crashes in between to make retries skip uncompleted work.

For local effects, final markers and business mutations must commit together or use proven equivalent mechanisms. Never treat the call order of two functions as an atomicity guarantee.

### 8.5. Limit Contention Still Needs Separate Control

Two commands with different operation IDs can both be valid yet jointly exceed the refundable total. Idempotency does not prevent this because they are not the same command.

Preserve the invariant:

```text
refunded + held_for_refund + new_amount ≤ refundable_amount
```

Check and update limits via appropriate consistent mechanisms. Per-refund versions do not protect payment-level aggregates.

## 9. Workers, Leases, and Asynchronous Processing

### 9.1. Durable Intake Differs from Business Completion

In asynchronous models, intake can commit `IN_PROGRESS`, the business operation, and queue-enqueuing intent in one local transaction.

Clients receive an operation ID for lookup. This response must not be presented as refund completed.

Workers subsequently enforce guards, mutations, and outcomes per designed model. If business conditions or permissions require re-evaluation at execution time, the contract must state so and workers must execute it.

### 9.2. Leases Do Not Replace Deduplication

Leases or distributed locks assist work assignment, yet a worker may hang, disconnect, or run slowly while its lease expires. A new worker may get assigned while the old worker is still executing.

If both can create effects, protect where effects are recorded, via conditional updates, unique identifiers, or suitable execution-owner controls.

Never conclude "lease expired so old job definitely did not run." Nor revert `IN_PROGRESS` back to runnable merely because a timer elapsed.

### 9.3. Duplicate Messages Must Route to the Same Operation

Queues can redeliver the same message. Producers can also mint new message IDs for the same business operation.

Consumers must identify by exact business semantics. For effects in the same DB, recording processed markers and mutations must bind atomically. For external effects, use strategies from the next section.

### 9.4. Restarts and Takeovers

After restarting, workers must read durable state, outcomes, and reconciliation facts. Never use stale memory or "no response seen" as proof no effect occurred.

Takeover procedures need conditions, permissions, audits, and plans for when old owners return. Uncertain jobs must be observable with clear owners.

## 10. Effects in External Systems

### 10.1. Local Transactions Do Not Cover Providers

A marker in the DB does not automatically make an external refund call atomic with the DB.

Two gaps to consider:

```text
Mark succeeded first → process dies, external party never called.

Call external party first → external refunded, process dies before saving outcome.
```

Outboxes persist dispatch intent alongside internal data commits, yet do not eliminate duplicate deliveries or duplicate effects at receiving systems.

### 10.2. Keep Stable Identifiers When Retrying

If the provider supports idempotency, use stable keys or operation references per their contract, bound to exact content.

Identify:

- Provider's key scope.
- How long they retain deduplication outcomes.
- Behavior for same key with different payload.
- Ability to query status after timeout.
- How callbacks reconcile to internal operations.
- Behavior when retries exceed the provider's guarantee window.

An internal 24-hour idempotency window does not extend external guarantee windows. If the external party guarantees less, never blindly retry outside that window and claim safety.

### 10.3. `UNKNOWN` Needs a Reconciliation Path

If responses drop after the external party may have received the command, state must reflect uncertainty. The system may query by reference, await verified callbacks, or reconcile via approved channels.

Never automatically release reserved funds and accept a new operation that could over-refund while the prior attempt may still succeed.

When mechanisms cannot verify or deduplicate external effects, document design limits and handling procedures. Never promise "end-to-end exactly once" merely because your own API uses idempotency keys.

### 10.4. Duplicate and Out-of-Order Callbacks

Callbacks must have verified sources and link to exact operation, root transaction, amount, currency, and current state.

Duplicate callbacks must not re-credit refunded amounts. Old callbacks must not regress confirmed states. A validly signed callback may belong to another operation or arrive late; source authenticity does not excuse skipping business checks.

## 11. Retention, Caching, and Recovery

### 11.1. Separate Response Retention from Constraint Retention

Full responses may be kept for only 24 hours, yet key links or tombstones, operation IDs, and business outcomes must remain as long as policy forbids replays.

A tombstone is a minimal record showing an identifier was used and how to locate outcomes or reject replays; it does not prove outcomes alone without trustworthy links.

Retaining every full payload forever is not mandatory. Balance replay prevention, privacy, storage, and defined retention policies.

### 11.2. Cannot Forget All Evidence and Promise Replay Detection

Deleting keys, tombstones, operation IDs, and all related business constraints can leave the system unable to tell old requests from new ones.

Contracts must state post-expiration guarantees, remaining detection sources, and their limits. If guaranteed only within a window, state so explicitly. If business rules forbid repetition longer, maintain a corresponding durable constraint layer.

Never use cache expiration time as an automatic permission to re-refund the same refund case.

### 11.3. Cache Is Not the Sole Source of Truth

Caches can speed up outcome replay but can drop, evict, or diverge across instances. For sensitive operations, cache misses must not turn into authority to create extra effects.

Execution decisions must rely on authoritative deduplication stores and states per chosen model. When using a separate store, analyze atomicity gaps between that store and where business effects occur.

### 11.4. Backups and Restores Must Preserve Relationships

Restoring business data without restoring or reconciling deduplication markers can cause old commands to re-run. Conversely, markers saying succeeded while business data reverted pre-commit can drop work.

Recovery plans must preserve consistent points or provide reconciliation against trusted sources, especially for already-occurred external effects. Never blindly replay entire queues after restore without checking operations and actual outcomes.

## 12. Error Behavior, Authorization, and Observability

### 12.1. Illustrative Response Contract

| Condition | Required Behavior |
| --- | --- |
| Same command succeeded | Return outcome or stable reference within permitted scope |
| Same command in progress | Return processing status or bounded wait |
| Same key, different content | Conflict error; do not alter old command |
| Lacking current permissions | Do not disclose outcome content merely because key exists |
| Dedup store unreachable | Do not run sensitive operations blind; return transient error or handle per approved safe model |
| External outcome undetermined | Return reconciling status; never report completed or unattempted |
| Full response expired | Follow contract based on remaining evidence; never default to creating new effects |

HTTP 202 or 409 may suit some branches, yet specific codes depend on API design. Pay attention to payload, lookup permissions, and retry conditions, not HTTP codes alone.

### 12.2. Permissions Must Be Checked on Replay

A valid command created yesterday does not allow a caller today to re-read sensitive data after their permissions were revoked.

Separate "may it create additional effects" from "may the caller view the outcome." Denying outcome reads does not mean deleting the operation or allowing re-execution.

### 12.3. Signals to Observe

- New command counts, replay counts, and content conflicts.
- `IN_PROGRESS` operation counts and ages.
- `UNKNOWN` operation counts, ages, and reconciliation times.
- Health of dedup store, constraints, and outcome write paths.
- Actual effect counts per business operation, not request counts alone.
- Takeover counts, returning stale workers, and late events.
- Verification results post-cleanup or post-restore.

Never use raw idempotency keys, sensitive payloads, or arbitrary IDs as unbounded metric labels. Trails need linkage yet require cardinality, access, and retention controls.

Retry storms must not flood logs. Aggregate metrics and control per-attempt logs while preserving mandatory business audits per policy.

## 13. Illustrative Security Requirements Set

The following requirements apply to the described refund workflow. Implementation scope, data sources, and provider limits must be filled with project specifics before real acceptance.

| ID | Verifiable Requirement | Owner | Passing Evidence |
| --- | --- | --- | --- |
| IDEM-01 | API must identify commands from tenant, principal scope, operation type, and key per contract; refreshed tokens must not turn retries into new commands. | Application/Security | Retries across new valid sessions/tokens map accurately; other tenants/subjects cannot read/claim out-of-scope commands. |
| IDEM-02 | Keys must follow schema, e.g., 16–128 ASCII bytes; server never treats keys as access authority and controls key-creation traffic. | API Owner | Malformed, oversized, guessable keys, and key-creation load tests; no auth bypass or unbounded resource growth. |
| IDEM-03 | Keys bind to server-computed fingerprints from canonical content; same key with meaningful content changes rejected without altering received commands. | Application | Altered amount, currency, payment ID, or operation ID detected; meaningless metadata changes handled per contract. |
| IDEM-04 | Claiming processing rights for a dedup identity is atomic across deployment scope; competing requests never jointly create prohibited local effects. | Data/Application | Synchronize multiple requests at claim point; only one execution authority granted or one valid business commit exists per design. |
| IDEM-05 | For local effects, business mutations and final markers/outcomes commit together or use proven equivalents; no crash windows duplicate or drop work. | Data | Fault-inject pre/post each write point and restart; reconcile markers with real effects. |
| IDEM-06 | Each refund case in example creates one logical refund operation per policy, even with different API keys or message IDs; totals still obey independent limits. | Business/Application | Swapping keys bypasses no constraints; distinct cases never exceed refundable total. |
| IDEM-07 | Responses distinguish processing, succeeded, final rejection, and unclear; durable intake is never presented as refund finished. | API Owner | Contract tests against actual states and business outcomes at each milestone. |
| IDEM-08 | Replay outcomes retained at least 24 hours in example; cleanup must not erase business deduplication constraints while still effective. | Data/Service Owner | Retries before/after response retention create no prohibited effects; verify tombstones or remaining constraint sources. |
| IDEM-09 | `IN_PROGRESS` or `UNKNOWN` must not auto-retry merely on lease or TTL expiration; takeovers obey guards and handle still-running stale workers. | Platform/Application | Expire lease while old worker runs; zero duplicate effects, takeover trail present. |
| IDEM-10 | All external provider calls bind to one stable operation; timeouts or retries outside their guarantee window go through approved lookup/reconciliation policy. | Integration | Simulate external receiving command then losing response; no arbitrary new commands or blind retries past guarantees. |
| IDEM-11 | Duplicate callbacks and messages must be verified, bound to exact operation, and state-checked; never re-credit or overwrite final outcomes with stale facts. | Integration/Application | Duplicate, wrong-ref, wrong-facts, and out-of-order tests; states and amounts preserve invariants. |
| IDEM-12 | Outcome replay checks current read permissions; dedup store failures must not let sensitive operations skip controls. | Security | Revoke permissions then replay; drop dedup store during client retry; no unauthorized leaks or new effects. |
| IDEM-13 | Metrics, audits, and owners exist for stuck/unclear operations; logs and metric labels must not grow unbounded from client-generated keys. | Operations | Observe operation ages, alerts, and audit data; load test replays and fresh keys. |
| IDEM-14 | All execution paths and restore plans preserve operation–marker–effect relationships; retention, provider, or queue changes require re-evaluating guarantees. | Service Owner | Inventory APIs, workers, batches, admin tools, and recovery drills; no blind post-restore replay. |

Alerting requirements need concrete deadlines. For example, check operations every minute, flag `IN_PROGRESS` over 5 minutes for investigation, and alert within 2 minutes of detection. This is merely an observability threshold; it does not authorize auto-rerunning operations after 5 minutes.

`UNKNOWN` needs reconciliation deadlines and owners suited to the provider. If their valid confirmation time is longer, specify separately rather than using the threshold above to conclude failure.

### Detailed Specification Template

```text
ID: IDEM-05
Goal: crashes neither duplicate nor drop local refund effects
Risk: R-IDEM-03 — effects and processed markers lack shared durability
Scope: refund operation and limit data within designated store
Mandatory facts:
  - Dedup identity and fingerprint
  - Business operation ID per policy
  - Business mutations, related reservations/limits
  - Final outcome and required event/audit intents
Conditions:
  - Mandatory change set commits together or takes no effect together
  - Crash then retry creates no second local effect
  - Never report SUCCEEDED when mandatory effects are unmet
Out of scope:
  - Do not infer atomicity with external services
Owner: data team, coordinating with application team
Tests: T-IDEM-03, T-IDEM-04, T-IDEM-05
Evidence: failpoints, markers, operations, amounts, and responses
```

## 14. Acceptance Test Matrix

Execute in controlled environments with synthetic data and external mocks or sandboxes. Concurrency tests need synchronization points or observable execution schedules; raising request volume without hitting failures does not prove atomicity.

| Test ID | Test Condition | Expected Outcome | Traceability |
| --- | --- | --- | --- |
| T-IDEM-01 | Resend same command and key after outcome exists; refresh token while keeping logical identity. | Maps to exact command; no extra refund; response follows contract and current permissions. | IDEM-01, 07, 12 |
| T-IDEM-02 | Same key altering amount, currency, payment ID, or operation ID; separate run alters only trace ID. | Detects semantic change; handles metadata per schema; leaves old command untouched. | IDEM-03 |
| T-IDEM-03 | Have multiple instances hit claim point of one dedup identity simultaneously. | Zero prohibited duplicate local effects; bounded wait/conflict with evidence. | IDEM-04, 05 |
| T-IDEM-04 | Crash after marker, after business mutation, after outcome, and pre/post-commit across runs. | Post-recovery, markers match effects; no dropped work or extra executions outside policy. | IDEM-05 |
| T-IDEM-05 | Commit succeeds then sever response; client retries same key. | Returns existing outcome or valid lookup path; no second refund. | IDEM-05, 07, 08 |
| T-IDEM-06 | Use different keys or message IDs for same refund case; race two cases against remaining total. | Business constraints and limits still hold, not relying solely on API keys. | IDEM-06, 11 |
| T-IDEM-07 | Expire response retention and run cleanup; retry old operation; hold one `UNKNOWN` past TTL. | Creates no prohibited effects; `UNKNOWN` does not lose protection; post-expiry behavior matches contract. | IDEM-08, 09 |
| T-IDEM-08 | Expire lease while old worker stalls; new worker takes over then old worker resumes. | Only permitted outcome recorded; effects not doubled; stale owner detected or blocked per design. | IDEM-09 |
| T-IDEM-09 | External receives command then response drops; retry near and past their idempotency window. | Retains operation/reference, shifts to reconciliation when needed; no blind new commands past guarantees. | IDEM-10 |
| T-IDEM-10 | Duplicate, wrong-operation, wrong-amount, or out-of-order callbacks. | Never re-credits refund or overwrites final outcome with unsuitable events. | IDEM-11 |
| T-IDEM-11 | Another tenant/user reuses same key; original owner loses rights then replays. | No out-of-scope outcome leaks or hijacks; never deletes operation to permit re-execution. | IDEM-01, 12 |
| T-IDEM-12 | Drop cache, disconnect dedup store, halt workers or reconciliation streams in separate runs. | Never runs blind; accurate states and alerts; never claims completed without evidence. | IDEM-12, 13 |
| T-IDEM-13 | Mint many new keys, oversized keys, heavy replays, and arbitrary labels. | Input/resource limits hold; metrics/logs create no new exhaustion vectors. | IDEM-02, 13 |
| T-IDEM-14 | Restore DB and queues per scenario; external effect occurred prior to restore. | Reconciles operation–marker–effect before reopening processing; no blind queue replay. | IDEM-14 |

Evidence needs application version, schema, scope/fingerprint policy, failpoint timing, linked identifiers, markers, and actual effects. For external systems, reconcile references and verified outcomes.

Do not conclude passing merely because responses match. Two identical responses can hide two effects. Conversely, responses with different codes tied to one operation and zero new effects can be contract-compliant.

## 15. Traceability Across the Development Lifecycle

Minimum traceability chain:

```text
Security objectives and operation semantics
    → Duplication, content-tampering, or lost-outcome risks
    → Command identifiers and business invariants
    → Requirements IDEM-xx
    → Scope, fingerprint, states, and commit boundary
    → Tests T-IDEM-xx
    → Audit, metrics, reconciliation, and recovery
```

| Objective | Risk | Requirement | Design/Verification |
| --- | --- | --- | --- |
| No double refunds on retries | Lost responses or races | IDEM-04, 05, 07 | Atomic claims and durable outcomes; T-IDEM-03, 04, 05 |
| No altering old command meaning | Same key, different amount/recipient | IDEM-03 | Fingerprints from authoritative schema; T-IDEM-02 |
| No bypassing invariants via new keys | Multiple keys for same refund case | IDEM-06 | Operation IDs and business guards; T-IDEM-06 |
| No outcome leaks via replay | Knowing key without permissions | IDEM-01, 12 | Trusted scope and current authorization; T-IDEM-11 |
| No duplicates post-cleanup/restore | Forgotten markers while effects persist | IDEM-08, 14 | Layered retention and reconciliation; T-IDEM-07, 14 |
| No blind external calls when unclear | Timeout after external received command | IDEM-09, 10 | `UNKNOWN`, stable references, and reconciliation; T-IDEM-08, 09 |

Changes to fingerprint schemas, namespaces, identity providers, retention, queues, or external providers can alter guarantees even if endpoints stay unchanged.

When versioning, define policies for old keys and commands: under what semantics they continue being recognized, whether old outcomes remain readable, and whether migrations preserve business constraints.

Exceptions need scope, expiration, residual risk, compensating controls, and approvers. Never exclude workers or admin tools from scope merely because they bypass public APIs.

## 16. Common Specification Pitfalls

| Writing or Implementation | Why It Is Insufficient | How to Improve |
| --- | --- | --- |
| "Adding `Idempotency-Key` header is enough." | Omits scope, durability, concurrency, and content | Specify complete contract and execution paths |
| "Same payload means same command." | Two independent intents can share identical data | Use appropriate business-intent identifiers |
| "New key means allowed to run anew." | May belong to a non-repeatable business item | Business operation ID constraints and independent limits |
| "`SELECT` missing then `INSERT` later." | Two requests both see missing | Atomic claims across the whole system needing protection |
| "Lock expired means safe to retry." | Old worker may still produce effects | Guards at effect write points and controlled takeovers |
| "Timeout means unexecuted." | May have committed or external received | Outcome lookup and `UNKNOWN` representation when needed |
| "Storing keys in cache suffices." | Caches can drop or evict | Durable stores and appropriate consistency boundaries |
| "TTL expired so delete and rerun." | Business history may still forbid repetition | Separate response retention from deduplication constraints |
| "Knowing key returns old response." | Can leak data post-revocation | Check current read permissions and scope |
| "Outbox ensures end-to-end exactly once." | Delivery and external effects can repeat | Stable identifiers, idempotent consumers, and reconciliation |
| "Two identical responses prove idempotency." | Underlying effects may have doubled | Measure actual business effects |
| "After restore, rerun the entire queue." | Markers and external effects may sit at different recovery points | Reconcile before resuming processing |

## 17. Practice Exercise

A platform supports creating orders, capturing payments, and partial refunds. The mobile app generates a new key on every timeout. Workers save markers in a cache after calling the payment provider. The cache has a 30-minute TTL; the payment provider has its own idempotency contract not yet verified by the engineering team.

Perform the following:

1. List at least five scenarios capable of duplicating effects or dropping work.
2. Identify idempotency keys, business operation IDs, and provider references for each operation type.
3. Design scope and fingerprint; explain which fields carry business meaning.
4. Write six requirements with IDs, scope, pass conditions, retention durations, and owners.
5. Propose a state model for accepted, processing, succeeded, rejected, and undetermined.
6. Design tests for concurrency, crashes, lost responses, TTL expiration, and duplicate callbacks.
7. Explain how to protect permissions when returning replay outcomes and how to handle dedup store outages.
8. Point out what must be verified with the payment provider before committing to zero duplicate charges/refunds.
9. Propose how to restore data and queues without re-running already-occurred external effects.

A good solution must prove retries map to the exact intent, deduplication facts persist across the needed window, and actual effects never double under failures.

## 18. Requirements Acceptance Checklist

- Is "same logical command" distinguished from same payload and same message?
- Does scope use trustworthy, contract-stable tenants and identities?
- Do keys have clear schemas, bounds, and reuse rules?
- Are fingerprints server-generated and covering all meaningful content?
- Is same key with different content handled as a conflict without altering the old command?
- Are claiming and local effect recording protected atomically?
- Do business invariants and limits still hold when clients swap keys?
- Do `IN_PROGRESS`, final outcomes, and `UNKNOWN` have clear semantics?
- Do timeouts, lease expirations, or TTL expirations avoid being misread as no effect?
- Is response retention decoupled from business deduplication lifecycles?
- Do external boundaries have verified stable identifiers, guarantee windows, and reconciliation paths?
- Does outcome replay check current permissions?
- Do metrics, audits, and alerts observe effects without causing unbounded cardinality?
- Do cleanup, migrations, and restores preserve marker–operation–effect relationships?
- Do tests verify actual effect counts across every execution path?

Business operations are idempotent when retries bind to exact intent, execution authority and outcomes are managed durably, and undetermined states always have a verification path rather than being turned into a new command.
