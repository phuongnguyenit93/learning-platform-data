# Credit approval: Protecting the credit approval workflow

## 1. Approval is a conditional business decision

In the **Credit Rules** chapter of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**, this lesson examines how to protect the credit approval workflow from logic abuse. The focus is software system correctness: who may decide, which data the decision relies on, which states permit a decision, and how to uphold those conditions under concurrent requests or retries.

An API `POST /credit-applications/{id}/approve` may authenticate the caller and accept valid JSON yet remain insecure. Callers might approve applications outside their managed scope, self-approve applications they created, act on stale decisions, or run parallel requests to exceed credit limits.

What needs protection is not just the field `status = APPROVED`. It is the relationship among **the immutable application at review time, the authorized decision-maker, the applicable policy, the credit limit source, and decision evidence**.

Monetary amounts, approver counts, and conditions in this lesson illustrate rules for a hypothetical product. They are not real-world credit underwriting criteria or legal regulations for an actual institution.

After this lesson, learners will be able to:

- Express an approval workflow using state machines and business invariants.
- Enforce per-application authorization and separate maker, checker, and disbursement duties.
- Bind decisions to exact data and policy versions.
- Use transactions, locks, and idempotency to prevent limit overruns and duplicate approvals.
- Design tests attacking ordering, data, permissions, and processing timing.

## 2. Scenario: two applications both appear valid

Suppose a customer has an internal limit of `100,000,000 VND`, used balance `30,000,000 VND`, and no existing reservations. Two applications A and B both request `50,000,000 VND`.

If each request simply reads data and checks independently:

```text
Request A: 70M remaining → enough for 50M → approve.
Request B: 70M remaining → enough for 50M → approve.
Result: 30 + 50 + 50 = 130M, exceeding the 100M limit.
```

No SQL was injected and no token signature was forged. The vulnerability lies in checking a business condition on data unprotected against concurrent modification.

Another bug can occur even with a single user:

1. Staff views an application requesting `20,000,000 VND` at version 7.
2. Another update path changes the amount to `80,000,000 VND`.
3. Staff clicks approve on the stale screen.
4. The backend approves the current application without verifying the version that was viewed.

The system then records consent for content the approver never actually saw. Therefore, concurrency control must cover both **application version** and **resources shared across applications**.

## 3. Defining data and trust boundaries

A minimal model may include:

| Component | Role in the decision |
| --- | --- |
| `CreditApplication` | Application, customer, organization, owning unit, state, and concurrency-control version |
| `SubmittedRevision` | Submitted content: amount, currency, tenor, product, documents, and terms needing approval |
| `ApprovalPolicy` | Authority rules, review criteria, approver counts, and validity window |
| `ApprovalVote` | One approver's decision on a specific revision and policy context |
| `CreditLimit` | Credit limit, used balance, and total reserved within customer and currency scope |
| `LimitReservation` | Portion of limit reserved for a completed approval decision |
| `Decision` | Final outcome and accompanying evidence |
| `IdempotencyRecord` | Command processing trail to return the same result on retries |
| `OutboxEvent` | Event persisted in the same transaction for downstream systems to receive after commit |

Distinguish `revision` from `version`:

- `revision` identifies the submitted business content. Submitted revision content must be immutable.
- `version` increments when the application aggregate changes, such as receiving another vote or changing state. It detects stale screens or requests.

The frontend may send `applicationId`, `expectedVersion`, `expectedRevision`, the approval choice, and an idempotency key. The backend must retrieve amount, customer, organization, processing scope, and creator from authoritative data.

Never accept values like these as basis for a decision:

```json
{
  "approvedAmount": 20000000,
  "isEligible": true,
  "requiredApprovals": 1,
  "approverRole": "SENIOR_APPROVER",
  "createdBy": "another-user"
}
```

If the business permits approving a different amount than requested, explicitly model proposed terms versus approved terms. Subsequent approvers must approve the same immutable set of terms; never silently alter the amount while collecting signatures.

## 4. Write invariants before writing endpoints

Invariants are conditions the system must preserve across all data mutation paths, including public APIs, admin tools, batch jobs, and background tasks.

| ID | Condition to preserve | Typical enforcement |
| --- | --- | --- |
| I1 | Only permitted states may accept approval votes | State machine and checks inside the transaction |
| I2 | Approver is authorized for the exact application, product, unit, and amount tier | Object-level authorization using server-side data |
| I3 | Creator does not self-approve; one person never counts as multiple approvers | Compare canonical individual identities, enforce segregation of duties |
| I4 | Each vote binds to a specific revision and policy context | Immutable submission, store identifiers and input trails |
| I5 | Total used balance plus reservations never exceeds controlled limit | Lock shared limit source and update atomically |
| I6 | Each revision has at most one final decision | Lock application and enforce unique constraint on decision |
| I7 | Retrying the same command creates no extra votes, decisions, or holds | Idempotency combined with data constraints |
| I8 | Decision, reservation, audit, and corresponding event commit or roll back together | Transactions and transactional outbox |
| I9 | Disbursement consumes only a valid approval matching exact terms | Check in disbursement service, not only approval UI |

In this lesson's simple model:

```text
available = limit - used - reserved

0 <= used
0 <= reserved
used + reserved <= limit

On final approval of amount X:
    reserved' = reserved + X
    used' = used

On disbursing X from the held amount:
    reserved' = reserved - X
    used' = used + X
```

Monetary values must use exact numeric types such as integers in minor units or fixed-scale decimals. Reject negative values, zero if disallowed by the product, currency mismatches, and out-of-range amounts. Never use `float` or `double` for credit limit arithmetic.

If an overarching limit spans multiple currencies, products, or legal entities, the formula above is insufficient. The system needs explicit FX conversion and aggregation rules while protecting that shared overarching limit. Locking per currency alone does not prevent exceeding a multi-currency aggregate limit.

## 5. Use a state machine to block step skipping

An illustrative workflow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit immutable revision
    SUBMITTED --> IN_REVIEW: Start review
    SUBMITTED --> CANCELLED: Valid cancellation
    IN_REVIEW --> IN_REVIEW: Record vote, criteria not yet met
    IN_REVIEW --> APPROVED: Sufficient votes and limit reserved
    IN_REVIEW --> REJECTED: Valid rejection decision
    IN_REVIEW --> CANCELLED: Valid cancellation
    IN_REVIEW --> EXPIRED: Review timed out
    APPROVED --> EXPIRED: Expired before disbursement
    APPROVED --> CANCELLED: Valid revocation before disbursement
```

In this example, `APPROVED` means the approval decision is complete and an active limit reservation exists. It does not yet mean funds have been disbursed. Disbursement state and loan lifecycle should be modeled separately.

Each transition arrow must define preconditions and permitted actors. A generic endpoint accepting `{"status":"APPROVED"}` blurs command semantics and easily skips checks. Prefer explicit commands such as `submit`, `start-review`, `record-approval`, `reject`, `cancel`.

Key points to lock down in the state machine:

- Never approve directly from `DRAFT`, `CANCELLED`, `REJECTED`, or `EXPIRED`.
- During review, submitted revision data must never be edited in place.
- Changing terms requires canceling or closing the old review round and creating a new revision per workflow. Old votes do not carry over to a new revision.
- An initial vote that does not yet satisfy the plan keeps state `IN_REVIEW`; do not emit a final approval event.
- After disbursement, never transition an approval to cancelled to release consumed limit. Handle it via the debt lifecycle instead.

If disbursement and an expiration task run concurrently, both must coordinate on the same approval or reservation record. Only one side may transition an active reservation to consumed or released.

## 6. Approval permissions must bind to objects and duties

### 6.1. Roles are only part of the condition

`hasRole("CREDIT_APPROVER")` is not enough to decide a specific application. A user with that role may still lack authority because:

- The application belongs to another organization, branch, or customer portfolio.
- The product is outside their assigned scope.
- The amount exceeds their approval authority tier.
- They are the application's creator or share a relationship barred from self-approval.
- Their permissions were revoked or delegation expired.
- The application requires an approver from another tier or a separate control unit.

Obtain `tenantId`, `branchId`, and creator info from verified records. Never use `tenantId` from the request body to establish authority. Filtering applications by tenant should be part of the query while still checking all remaining conditions.

Work queues help users locate applications but do not replace authorization checks when recording a decision. Guessing an ID or previously viewing an application does not confer approval permission.

### 6.2. Maker-checker and multiple approvers

Maker-checker requires the creator or preparer not to perform the independent check themselves. For a two-approver rule:

```text
makerPrincipal != approver1Principal
makerPrincipal != approver2Principal
approver1Principal != approver2Principal
```

Here `principal` represents a stable individual identity. If one person holds two accounts or two roles, the system must not count them as two independent approvers. Delegation mechanisms must record both actor and delegator; policies must define which relationships fail independence checks.

Do not merely count `COUNT(votes) >= 2`. Verify each vote is active, on the same revision, within the same decision context, from distinct individuals, and in the required authority groups. When policy requires two different groups, two people from the same group cannot substitute simply by meeting headcount.

Broad system admin privileges do not automatically confer business approval authority. If exceptions are needed, design a dedicated exception command requiring explicit authority and evidence; never add a `skipApprovalChecks` flag to ordinary endpoints.

## 7. Binding decisions to the viewed data

An approval vote can store fields such as:

```text
application_id, submitted_revision_id, decision_context_id
actor_id, human_principal_id, acting_for_id
outcome, reason_code, decided_at
policy_version, evidence_snapshot_id
```

`decision_context_id` identifies the set of terms and policy used for review. If storing hashes to detect tampering, define canonical serialization before hashing. Hashes do not replace source data, access control, or change management.

Vote requests should carry `expectedVersion` and `expectedRevision` just read by the UI. The backend compares them against the locked state. If mismatched, abort the command and prompt a reload; never silently upgrade the request into approving a newer version.

### 7.1. Which policy takes effect at decision time?

Clearly specify whether policy is locked at submission or must follow the current version at approval time. One illustrative choice in this lesson:

1. Each review round binds to an immutable policy version.
2. A control record determines whether that version remains usable for new decisions or has been invalidated.
3. If a mandatory change requires re-review, the system creates a new context and invalidates old votes for the new decision round.

Storing `policy_version` is merely decorative if the backend does not actually enforce that version's rules. Nor should an active business block be bypassed simply because an application started under an older version.

### 7.2. Checks require a consistent boundary

TOCTOU occurs when checking a condition and then using the result after the condition changed. Example: reading an unblocked customer outside a transaction, then approving even though the customer was blocked right before commit.

For internal data that must hold through commit, approval and data-mutation paths must coordinate via locking, atomic version checks, or appropriate isolation levels. In a lock-based design, policy, permission, and customer status control records are protected alongside decision records; revocation or blocking paths must use the corresponding lock protocol.

Re-reading data multiple times without coordination still leaves a gap between the final read and commit. Define the linearization point: a permission revocation taking effect earlier must block decisions after it; if the decision committed earlier, the audit must reflect that order.

For data from external services, local transactions cannot keep the outside world immutable. Collect a versioned, time-bounded snapshot or attestation beforehand and re-verify freshness inside the transaction. If policy demands stronger guarantees, use a protocol supported by the source service. Stale or failed evidence must never default to eligible.

## 8. Transactions: finalizing decisions and reserving limits together

### 8.1. Locking the right shared resource

Locking only the `CreditApplication` row stops two requests from mutating the same application simultaneously. It does not prevent two different applications from consuming the same credit limit.

With limits scoped by `(tenant_id, customer_id, currency)`, every operation modifying limit, used balance, or holds must coordinate on that scope's limit record. If an operation spans multiple limits, lock all of them in a deterministic order.

Example shared lock ordering across intersecting business paths:

```text
Policy/permission/customer control records
    → Credit limits in sorted key order
    → Applications in sorted ID order
    → Related votes and reservations
```

This is an illustrative design choice; all approval, cancellation, disbursement, expiration, and limit-adjustment paths must share a consistent order. You may pre-read identifiers to locate rows to lock, but after locking, verify the application still belongs to that exact limit source. Never alter the customer or currency of a submitted revision.

### 8.2. Illustrative processing flow

The following is **Java pseudocode** showing transaction boundaries and preconditions; functions represent business contracts, not off-the-shelf library APIs:

```java
DecisionResponse recordApproval(Actor actor, ApproveCommand command) {
    return transactions.required(() -> {
        // Only one transaction may claim this key within the defined scope.
        var key = idempotency.claimOrLock(
            actor.tenantId(), actor.id(), "RECORD_CREDIT_APPROVAL",
            command.idempotencyKey());
        key.requireSameFingerprint(fingerprint(command));

        // Still verify access permissions when returning a completed outcome.
        if (key.isCompleted()) {
            authorization.requireReceiptAccess(actor, key.resourceId());
            return key.savedResponse();
        }

        var routing = applications.readRoutingInTenant(
            actor.tenantId(), command.applicationId());
        var context = controls.lockDecisionContext(actor, routing);
        var limit = limits.lock(routing.limitKey());
        var app = applications.lock(routing.applicationId());

        app.requireSameRouting(routing);
        app.requireState(IN_REVIEW);
        app.requireVersion(command.expectedVersion());
        app.requireRevision(command.expectedRevision());

        var revision = revisions.loadImmutable(app.submittedRevisionId());
        context.requireActiveAndFreshAtDecisionTime();
        authorization.requireCanApprove(actor, app, revision, context);
        segregation.requireIndependentHuman(actor, app);
        eligibility.requireSatisfied(revision, context);
        votes.requireNoVoteBySameHuman(app, context, actor.humanId());

        votes.insertApproval(app, context, actor);
        if (!approvalPlan.isSatisfied(app, context)) {
            app.incrementVersion();
            audit.appendVoteRecorded(app, actor, context);
            return key.complete(DecisionResponse.voteRecorded(app));
        }

        // Only the final qualifying vote reserves the credit limit.
        limit.reserveOrThrow(revision.amount(), revision.currency());
        reservations.insertUniqueActive(app, revision);
        var decision = decisions.insertUniqueApproval(app, context);
        app.markApprovedAndIncrementVersion(decision.id());
        audit.appendApproved(app, actor, decision);
        outbox.appendApproved(decision);
        return key.complete(DecisionResponse.approved(app, decision));
    });
}
```

Key contracts in the example:

- `claimOrLock` uses a unique constraint and appropriate waiting or locking. Checking if a key exists before inserting without a unique constraint still suffers from race conditions.
- `lockDecisionContext` must protect internal conditions requiring consistency, not merely return cached reads.
- `approvalPlan.isSatisfied` evaluates the full combination of valid votes per policy, including independence and context, not just vote count.
- `reserveOrThrow` checks and updates the limit source within the same transaction.
- All writes in the example share one local transaction. If limit reservation fails, the vote inserted during this call rolls back too.

The example chooses to roll back the final vote if the limit cannot be reserved. Previously committed votes remain, while the application stays `IN_REVIEW`. If a product needs to record consent even without available limit, create a separate waiting state and forbid disbursement from that state.

### 8.3. Conditional limit updates

One defensive layer is an equivalent SQL statement running inside the decision transaction:

```sql
UPDATE credit_limit
SET reserved = reserved + :amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND currency = :currency
  AND :amount > 0
  AND limit_amount - used - reserved >= :amount;
```

Require affected row count to equal **1**. If 0, do not proceed to create an `APPROVED` decision; roll back or return a business error per contract. This statement does not replace state, permission, revision, or decision-uniqueness checks.

In the two-applications-requesting-50M example, the first transaction reserves 50M, leaving 20M remaining. The second transaction must observe that update and fail when requesting another 50M. Choose an isolation level and retry mechanism suited to your database; do not assume all databases handle locking and contention identically.

### 8.4. Data-layer constraints

Useful constraints include:

```text
Decision:
    UNIQUE(application_id, submitted_revision_id)

ApprovalVote:
    UNIQUE(application_id, submitted_revision_id,
           decision_context_id, human_principal_id)

LimitReservation:
    UNIQUE(decision_id)

IdempotencyRecord:
    UNIQUE(tenant_id, actor_id, operation, idempotency_key)
```

These keys assume application IDs and decision IDs are globally unique. If IDs are only unique per tenant, include `tenant_id` in keys and foreign-key references accordingly.

Add check constraints for amount domains, `used >= 0`, `reserved >= 0`, and total caps if the data model permits. Do not use a single-row check constraint to pretend to protect sums across multiple rows. Invariants spanning multiple applications still require transactions and shared synchronization points.

If the architecture allows a limit to drop below current usage, provide a separate over-limit state model and rules blocking new issuance. You cannot both permit that behavior and claim `used + reserved <= limit` always holds.

## 9. Idempotency: retries do not create duplicate decisions

A lost response does not mean the operation failed. The server may commit while the connection drops before the client receives the response.

Example request:

```http
POST /credit-applications/app-482/approval-votes
Idempotency-Key: 29be2fa3-917f-4d80-8d57-996e4be9c6d3
Content-Type: application/json

{
  "expectedVersion": 12,
  "expectedRevision": 3,
  "outcome": "APPROVE",
  "reasonCode": "CONDITIONS_MET"
}
```

Keys are scoped by tenant, caller, and command type. The fingerprint must include application ID, revision, expected version, and fields affecting decision meaning, normalized consistently.

| Scenario | Required behavior |
| --- | --- |
| Same key, same payload, prior commit succeeded | After verifying current access permission, return stored result |
| Same key, different payload | Reject for key conflict; do not execute new command |
| Two concurrent requests with same key | Only one claims execution; the other waits or receives in-progress status per contract |
| Prior attempt rolled back completely | No committed effect exists; may retry per retry contract |
| Different key but same person voting on same revision | Vote constraints and policy still block extra vote |
| Different key after application already approved | State checks and unique decision prevent creating a new decision |

Lookup of a completed idempotent outcome must occur before checking `expectedVersion` for a new command. Checking the stale version first after commit could give the client a conflict even though the original operation succeeded.

Do not treat an idempotency key as access authorization. Someone who learns a key must still authenticate and hold permission to view the receipt. If permission was revoked, the system may refuse returning the contents; idempotency still requires not re-executing the business effect.

Idempotency also does not replace data-layer protection. Key records may expire per retention policy, yet decisions and reservations must not be recreated merely because an old key was purged. Define retention and long-term retry rules fitting the application lifecycle.

## 10. Approval, notifications, and disbursement

### 10.1. Never emit events before commit

If `CreditApproved` is published to a message broker before transaction commit, consumers might start disbursing while the transaction later rolls back. Publishing after commit without an outbox risks crashing in between and losing the event.

A transactional outbox stores the event in the same transaction as the decision and limit hold. A worker publishes after commit and may retry on error. Consumers must deduplicate by `eventId` or an appropriate decision identifier; an outbox does not by itself guarantee exactly-once delivery.

Emit `CreditApproved` only upon a final decision. Events for intermediate approval votes need distinct names and contracts so consumers never mistake one vote for a final decision.

### 10.2. Disbursement must re-verify its own preconditions

Before disbursing, the service must confirm:

- The decision matches the customer, revision, amount, currency, and permitted terms.
- Approval has not expired, been revoked, or been consumed beyond allowed scope.
- The reservation is active and belongs to the right decision.
- Required disbursement-time conditions remain satisfied per product policy.

For single full disbursement, transitioning `reserved → used` and marking the reservation consumed must be atomic. For partial disbursements, track remaining drawable amount and deduplicate each drawdown; a boolean `disbursed` flag is insufficient.

If credit limits and decisions reside in two services or databases, a single local transaction cannot span them like the pseudocode above. One design pattern creates a tokenized, time-bounded reservation via an idempotent command, then finalizes the decision with an explicit recovery protocol. A `PENDING_RESERVATION` state may be required; publish `APPROVED` only once commitment conditions are met.

When the limit-reservation service times out, query outcome by command identifier rather than assuming no hold occurred. Reservation compensation or expiry must avoid releasing funds currently used by a decision or disbursement.

## 11. Common logic-attack vectors

| Abuse method | System flaw | Required control |
| --- | --- | --- |
| Swap ID to another branch's application | Checking only generic role | Object-level and data-scope authorization |
| Call approve endpoint before submission | Hiding UI button only | Validate state transitions on backend |
| Inject `status`, `approvedAmount`, `requiredApprovals` into payload | Mass assignment onto entity | Field-restricted command DTO and server-authoritative data |
| Self-approve one's own application | Incomplete creator check or ignoring secondary accounts | Segregation of duties by canonical identity |
| Submit two votes using two roles of the same person | Counting roles or vote rows | Independent approvers and uniqueness by principal |
| Edit amount after approver reviewed | Decision not bound to revision | Immutable submissions and version checks |
| Run parallel applications to exceed limit | Each application checks remaining independently | Lock or atomically update shared limit |
| Split requests to dodge higher approval tier | Policy inspects only one application at a time | If policy requires aggregation, check the full group of related obligations |
| Retry after timeout to get multiple holds | Missing deduplication and unique constraints | Idempotency plus decision and reservation constraints |
| Cancel approval concurrently with disbursement | Both paths assume rights to the reservation | Conditional, atomic reservation state transitions |
| Use admin tools to mutate status directly | Internal path bypasses business service | Share business commands and restrict direct data edits |

For splitting applications, do not automatically assume every obligation of a customer belongs to the same approval threshold. Derive grouping rules by product, obligation, timeframe, or relationship from real policy, then protect the corresponding aggregation.

## 12. Attack-oriented testing

Tests must verify post-processing data, not just HTTP status codes. An error response can still accompany a saved vote or leaked hold if transaction boundaries are wrong.

### 12.1. Permissions, ordering, and integrity

| Scenario | Result to confirm |
| --- | --- |
| Approver has right role but wrong tenant or branch | No vote, decision, or reservation recorded; no unauthorized data leaked |
| Creator approves via secondary account of same person | Not counted as an independent approver |
| Approve from `DRAFT`, `CANCELLED`, `REJECTED`, or `EXPIRED` | No state transition, no limit hold |
| Inject `approvedAmount` or `requiredApprovals` | Does not alter server-determined terms or approval plan |
| Approve with stale revision or version | Does not auto-approve new data; prompts reload |
| Policy change invalidates old context | Old votes cannot finalize a new decision |
| Mandatory evidence expired or unavailable | Never defaults to eligible |
| Only first vote in a two-person plan | Remains `IN_REVIEW`, no decision or final approval event |
| Two people from same group when two distinct groups required | Does not satisfy approval plan |

### 12.2. Concurrency, retries, and rollbacks

**Shared-limit test:**

```text
Given:
    limit = 100, used = 30, reserved = 0
    A and B share the limit source, each requesting 50
    Both meet all other criteria to finalize approval

When:
    Two transactions start contending at the limit-reservation step

Then:
    Only one application becomes APPROVED
    used = 30, reserved = 50
    Only one new reservation and one final approval decision
    used + reserved <= limit
```

Use barriers or coordination mechanisms to force true contention between two transactions; never rely on random `sleep` calls. Run against the target database or an environment with equivalent transaction semantics, as mocked repositories do not prove locking behavior.

Additional cases to include:

- Two requests with the same idempotency key produce exactly one effect and return the same committed receipt per contract.
- Same key with swapped application or changed content returns conflict, writing no extra data.
- Two different keys from the same person do not create two valid votes.
- Simulate lost connection after commit then retry: returns old result without increasing `reserved` again.
- Inject failure after reserving limit but before writing outbox: entire operation rolls back, leaving no orphan reservation.
- Two approvers concurrently submit the same `expectedVersion`: one may get a conflict; after reloading and submitting a new command, the decision still finalizes only once.
- Permission revocation or customer freeze racing approval: outcome obeys the designed linearization point.
- Disbursement racing expiration: reservation is consumed or released only once, never both converted to debt and restored to available.
- Outbox redelivering the same event: consumer neither disburses nor creates obligations twice.

For complex models, generate valid and invalid command sequences such as submit, approve, re-approve, cancel, expire, and disburse. After each sequence, verify invariants on decision counts, vote validity, and limit equations.

## 13. Auditing and decision explainability

A decision must carry sufficient evidence to answer: who acted, on which application, which revision, under which policy, based on what evidence, and how the credit limit changed.

Audits should record decision ID, revision, context, actual actor, canonical identity, delegation relationship if any, server-generated timestamp, reason, before/after state, linked reservation, and correlation ID. Avoid dumping sensitive full dossiers or auth tokens into operational logs.

Business audits of successful operations must commit alongside the decision. Rejections due to unauthorized access or failed preconditions may need a separate security logging channel so they do not vanish on transaction rollback; this channel must create no approval side effects.

Restrict audit edit/delete permissions, monitor access, and apply retention matching system requirements. A log line saying "approved" does not prove a decision actually committed.

Useful operational signals include version conflict counts, cross-scope approval attempts, blocked self-approvals, key reuse with different payloads, overdue reservations, and mismatches between detailed reservation sums and limit counters. When reconciliation finds drift, use controlled remediation commands; never manually reset `reserved = 0` just to silence alerts.

## 14. Design self-check

Before considering an approval flow adequately secured, verify you can answer:

1. Is the endpoint executing a business command or merely mutating a `status` value?
2. Is the approver authorized for the specific application and independent of the creator?
3. Can you prove the approver consented to the exact revision and terms?
4. With multiple votes, do all belong to the same valid context and satisfy the exact authority combination?
5. Are two distinct applications contending on the same shared limit protected?
6. If response delivery fails after commit, does retrying return the right outcome without reserving more limit?
7. If any write step fails, do decision, reservation, audit, and outbox roll back together?
8. When cancel, expire, and disburse run concurrently, who has authority to transition the reservation and what ensures a single outcome?

A trustworthy approval workflow maintains these conditions across every data-write path. Confirmation dialogs, login authentication, and role checks provide only partial coverage; ultimate correctness rests on the state machine, object-level authorization, immutable data, and consistent commit mechanics.
