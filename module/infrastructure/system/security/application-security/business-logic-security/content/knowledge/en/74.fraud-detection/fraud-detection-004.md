# Fraud review queue

## 1. What problem does a review queue solve?

Not every suspicious transaction has enough basis for immediate rejection. An order with multiple anomalies may come from a legitimate customer; a normal-looking refund request may belong to a deliberate abuse chain. The system needs a place to gather cases requiring human judgment, track who is handling them, and turn review outcomes into controlled business actions.

A **fraud review queue** is a queue of cases awaiting review due to fraud risk signals. A case typically attaches to a specific business intent, such as making a payment, issuing a refund, or changing payout details. It contains assessment evidence, priority, deadlines, processing state, and a decision trail.

This queue is not synonymous with a message broker. A broker moves events between services; a review queue also manages access control, assignment, evidence, decision workflows, and reviewer accountability. Receiving a message does not prove a transaction was reviewed or completed.

In business logic security, the goal is to prevent the review workflow from becoming a bypass: never auto-allowing on timeout, never reusing old decisions for modified payloads, never letting two people trigger two side effects, and never letting reviewers act outside their assigned scope.

After this lesson, you will be able to:

- Distinguish risk signals, review cases, decisions, and execution commands.
- Design a state machine and time-bounded case claiming mechanism.
- Maintain consistency between review decisions and transaction state.
- Handle retries, duplicate event deliveries, changing evidence, and indeterminate external outcomes.
- Measure queue load and review quality without conflating internal decisions with fraud ground truth.

The scenarios, thresholds, and numbers below belong to a hypothetical commerce system. They illustrate design principles, not universal fraud detection policies.

## 2. Start with business invariants

Suppose a refund request needs review. A weak design might create a case while still allowing the refund API to execute immediately, or flip the status to "approved" if a worker fails to receive an outcome in time. The queue then becomes mere notes rather than real business protection.

Define invariants before building UI screens:

1. An intent held for review must not perform the gated action until release conditions are satisfied.
2. A case belongs to a single tenant and defined object scope; reviewers may view and act only within their authorization.
3. A decision applies only to the exact action, target object, and content revision evaluated.
4. Each case revision has at most one effective terminal decision in the workflow; reversing a decision requires a separate audited transition.
5. An allow decision never bypasses business invariants, such as total refunded amount not exceeding captured funds.
6. Retries and concurrent processing must not create multiple business commands for the same approved intent.
7. Expiration of a reviewer's lease never means the transaction is approved.
8. SLA breach, lack of reviewers, or infrastructure errors never auto-convert to `ALLOW` unless policy explicitly defines a separate exception.
9. Indeterminate outcomes from external services must not be treated as confirmed failures to retry under a new identifier.
10. Every decision and side effect is traceable to the actor, evidence, and policy version involved.

Hold scope must be clear. Holding a refund request does not implicitly lock every activity of the customer. If an entire account needs restriction, that must be a justified action with its own workflow. Conversely, closing one case must not accidentally lift unrelated restrictions on the same account.

## 3. Separating signals, cases, decisions, and effects

### 3.1. Four entities with distinct lifecycles

| Entity | Role | Example |
| --- | --- | --- |
| Risk assessment | Point-in-time evaluation from specific data and policy | Multiple payout detail changes before a refund request |
| Review case | Unit of work for a reviewer | Review case `case-401` for request `refund-71` |
| Review decision | Scoped and justified conclusion | Allow exact request revision 3 within validity window |
| Execution command | Command to execute an eligible action | Refund command `command-812` |

A risk score is not execution authority. A `DECIDED` case does not prove the command completed. An `ALLOW` outcome only permits proceeding under defined conditions; it does not make the transaction valid under all future circumstances.

### 3.2. Core case data

```text
ReviewCase
  case_id
  tenant_id
  subject_type, subject_id
  action_type, intent_id, intent_revision
  case_revision
  risk_assessment_id, risk_policy_version
  evidence_snapshot_id, evidence_captured_at
  priority, created_at, review_due_at, hold_expires_at
  queue_partition, required_reviewer_capability
  state
  claimant_id, claim_epoch, lease_expires_at
  terminal_decision_id
  version
```

`review_due_at` is the SLA target timestamp. `hold_expires_at` bounds how long the intent or resource may be held under business policy. `lease_expires_at` is how long a reviewer holds exclusive handling rights on the case. These three deadlines do not substitute for one another.

`intent_revision` identifies business content such as amount, currency, and refund destination. `case_revision` identifies review content, which may change when significant evidence arrives. The system must define which changes invalidate decisions or require re-review.

### 3.3. Evidence needs provenance and timestamps

Evidence can include event history, transaction state, verification outcomes, and relevant signals. Distinguish system-verified data from user- or reviewer-entered text.

For example, "customer stated this payout account is theirs" is a statement in the case, not verified proof of ownership. Likewise, a shared IP or device change is a contextual signal, not proof of fraud.

Store source references, capture timestamps, and snapshots sufficient to explain decisions. If the UI only renders live current data, post-review mutations make it impossible to see what the reviewer saw. Snapshots require access and retention policies; never copy passwords, tokens, OTP codes, or secret payment credentials into cases.

## 4. Enqueueing cases without creating protection gaps

### 4.1. Holding intent and creating cases consistently

A conceptual intake flow:

```text
Receive business intent
  -> check authorization and basic validity
  -> evaluate risk per policy
  -> if review needed:
       set intent's execution gate to PENDING_REVIEW
       create or update case at right revision
       persist durable event
  -> return pending-review status
```

When records reside in the same database, updating the execution gate and creating the case should share a transaction. Never commit an executable intent first and try sending a case-creation message afterward. If using an outbox, write the outbox entry inside the transaction before publishing externally.

In multi-service architectures, use a protocol where the executor will not act without an eligible outcome. Atomic cross-service transactions cannot be assumed. Define the authoritative gatekeeper for business holds and recovery steps when any step is interrupted.

### 4.2. Two-layer deduplication

Events may be delivered multiple times. Use receipts with event IDs to deduplicate message handling, alongside business constraints on `(tenant_id, intent_id, action_type, intent_revision)` so duplicate active cases are not created for the same intent if the model forbids it.

Deduplicating solely by customer ID is too broad: one customer can have multiple legitimate intents needing separate reviews. Deduplicating solely by event ID can be insufficient when two distinct events represent the same business intent.

Counting suspicious attempts must also remain separate from deduplicating side effects. Multiple requests may create no new commands yet still signal submission behavior. Define clearly whether the metric counts attempts, intents, or actual transactions to avoid corrupting risk data.

### 4.3. When new signals arrive after case creation

If significant new evidence arrives, increment `case_revision` or trigger a fresh evaluation per the chosen model. A reviewer with a stale page open must not save a decision as if nothing changed. The UI must indicate the case updated and require reviewing the relevant changes.

If the action already executed, never transition the transaction backward to `PENDING_REVIEW` to pretend it did not happen. Open an investigation case or separate remediation command. Actions like revoking access, offsetting balances, or requesting verification have their own lifecycles and permissions.

## 5. Queue state machine

### 5.1. Illustrative case states

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> CLAIMED: Reviewer claims case
    CLAIMED --> READY: Released or lease expired
    CLAIMED --> WAITING_INFORMATION: Needs more info
    WAITING_INFORMATION --> READY: Valid new info received
    CLAIMED --> ESCALATED: Escalated for review
    ESCALATED --> READY: Routed to authorized group queue
    CLAIMED --> DECIDED: Valid terminal decision recorded
    READY --> EXPIRED: Hold expiration policy applied
    CLAIMED --> EXPIRED: Hold expiration policy applied
    WAITING_INFORMATION --> EXPIRED: Hold expired
    ESCALATED --> EXPIRED: Hold expired
    READY --> CANCELLED: Intent validly cancelled
    CLAIMED --> CANCELLED: Intent validly cancelled
    WAITING_INFORMATION --> CANCELLED: Intent validly cancelled
    ESCALATED --> CANCELLED: Intent validly cancelled
```

This is the case state machine; holds, payments, or refunds maintain their own state models. Transitions must coordinate so an active case cannot remain open for a cancelled intent while a worker could still execute it.

`DECIDED` references a verdict such as `ALLOW` or `REJECT`. "Needs info" and "escalated" are workflow actions, not temporary allowances. `EXPIRED` does not implicitly mean `ALLOW` or `REJECT`; its effect on the intent must follow an explicitly defined expiration policy.

### 5.2. Lease expiration differs from case expiration

If a reviewer disconnects, their lease may expire so someone else can claim the case. The case still needs review; original SLA and hold expiration timestamps must not reset automatically.

When an intent's hold expires, take an explicit business action such as cancelling the unexecuted intent and releasing permitted resources. Never release funds or resources automatically while external outcomes are indeterminate. Reconciliation must precede any step risking contradictory effects.

Do not silently extend `hold_expires_at` whenever reviewers rotate. Extending a hold is a bounded, justified decision that may require higher authority.

## 6. Authorization for claiming cases and making decisions

### 6.1. Claiming work does not grant extra business permissions

A reviewer may have read access to a case without permission to inspect raw evidence or approve all transaction types. Separate capabilities such as:

```text
fraud.case.read
fraud.case.claim
fraud.evidence.reveal
fraud.case.request_information
fraud.case.escalate
fraud.decision.allow
fraud.decision.reject
fraud.hold.extend
fraud.policy.manage
```

Permissions pair with tenant, intent type, queue partition, and authority limits. Someone with `allow` permission in tenant A must not use a lease on case B to approve tenant B. Being the current claimant only proves assignment; it does not replace live authorization checks.

Listing, search, statistics, evidence download, and export endpoints must enforce the same boundaries. Do not protect only the decision-save endpoint while letting count or preview APIs leak another tenant's data.

Sensitive operations may require dual control. The requester or proposer must not act as final approver when policy demands separation of duties. Nor may someone alter risk thresholds and immediately use that change to approve their own case.

### 6.2. Leases for work coordination

A lease grants temporary exclusive handling rights on a case, with an expiration and claim epoch. For example:

```text
case_id = case-401
claimant_id = reviewer-17
claim_epoch = 8
lease_expires_at = server timestamp
```

Each new claim increments `claim_epoch`. When saving or renewing, requests must match both the current claimant and epoch. The epoch acts as a fencing token distinguishing claims; it is not an auth secret and grants no privileges.

Suppose reviewer A claims epoch 8 and loses connectivity. After the lease expires, B claims epoch 9. A comes back on a stale tab and clicks allow. The server must reject epoch 8 even if A remains a valid reviewer. Checking only role or `CLAIMED` state would let both save outcomes.

### 6.3. Claiming cases via conditional update

Illustrative PostgreSQL using bound parameters and server-derived scope:

```sql
UPDATE fraud_review_case
SET state = 'CLAIMED',
    claimant_id = :actor_id,
    claim_epoch = claim_epoch + 1,
    lease_expires_at = :new_lease_expires_at,
    version = version + 1
WHERE case_id = :case_id
  AND tenant_id = :authorized_tenant_id
  AND queue_partition = :authorized_partition
  AND (
       state = 'READY'
       OR (state = 'CLAIMED' AND lease_expires_at <= :now)
  )
  AND hold_expires_at > :now
RETURNING case_id, case_revision, claim_epoch, lease_expires_at;
```

Claiming succeeds only if exactly one row returns. Initialize `claim_epoch` non-null and increment monotonically under control. Timestamps and lease durations come from the server; clients must never request infinite leases.

This SQL only illustrates claim contention. The service must still verify permissions, partition eligibility, intent state, and other preconditions before confirming the claim. After long lock waits, re-check expiration using current time at acceptance rather than an outdated `now` value that could lease an unprocessable case.

Renewal endpoints update only while the lease is still valid, claimant and epoch match, the reviewer still holds authorization, and the case still needs handling. A heartbeat from an old tab must not resurrect a lost lease. Renewing a lease also does not extend the transaction's hold expiration.

At scale, candidates may be selected via database locking patterns that skip already-locked rows. Selection strategies must still prevent case starvation and never assign out-of-scope work. Never let clients edit priority to push their own cases to the front.

## 7. Deciding on current content

### 7.1. Illustrative API contract

```http
POST /fraud-review/cases/case-401/decisions
Idempotency-Key: decision-case-401-example
Content-Type: application/json

{
  "expectedCaseRevision": 4,
  "expectedIntentRevision": 3,
  "claimEpoch": 8,
  "verdict": "ALLOW",
  "reasonCode": "VERIFIED_CONTEXT",
  "evidenceReferences": ["evidence-81", "evidence-84"],
  "reviewerNote": "Verified per current verification procedure"
}
```

The actor comes from the authenticated session. The server never accepts `approvedBy`, arbitrary tenants, payment statuses, or new amounts from the decision payload. Evidence references must belong to the exact case and be authorized; never trust an ID list merely because the client submitted it.

Reason codes should have clear meanings matching the verdict type. Free-text notes help explain decisions but do not replace required evidence. Never require reviewers to paste sensitive secrets into notes to prove they checked the data.

### 7.2. Decision persistence transaction

Conceptual algorithm:

```text
Authenticate reviewer and validate request schema

Begin local transaction
  verify authorization and authoritative security status
  claim idempotency record for decision-save intent
  synchronize case and related business gate
  verify claimant, claim_epoch, and active lease
  verify case_revision, intent_revision, and required evidence
  verify current scope, hold deadline, and verdict authority
  verify independent approval if required
  write immutable decision for the exact revision
  transition case to DECIDED and end lease
  update business gate per valid decision
  create command when workflow requires execution
  write audit, idempotency result, and outbox
Commit
```

Cases, business gates, and shared records require proper synchronization. If permissions are revoked, the intent is cancelled, or re-review triggers concurrently, the system must define precedence and the point of decision acceptance. Checking only at the gateway before writing later fails to protect against concurrent mutations.

A unique constraint on `(case_id, case_revision)` for terminal decisions prevents two effective decisions on the same revision. Constraints by tenant, intent, revision, and action type on commands prevent duplicate business effects. Use proper data models; a unique constraint alone does not enforce authorization or state machines.

### 7.3. Dual control or changing decisions

When dual control is needed, the first review can create a proposal bound to the snapshot and revision, then route to an authorized group. The second reviewer handles their assigned task under their own lease, verifying the proposal and current conditions. Persist the terminal decision only when independent requirements are met; never treat the first proposal as a temporary `ALLOW`.

Never overwrite an old verdict to erase history. Reconsideration requires an authorized action referencing the prior decision and checking whether side effects already occurred. If unexecuted, invalidate the pending decision or command through controlled state transitions. If already executed, use a dedicated remediation flow rather than flipping a column to `REJECT` and pretending money or privileges returned automatically.

### 7.4. New signals between decision and execution

Decisions should bind to the authoritative risk evaluation version or business gate. At execution acceptance, check that the decision still applies to the current intent, has not expired, and has not been invalidated by new policy conditions.

For instance, a reviewer approves refunding to the original method. Then a request arrives changing the destination. The old decision must not apply to the new content; require a new revision and matching evaluation. Even with a valid decision, the refund service must still verify remaining refundable amount, currency, and global limits.

In distributed systems, database locks cannot span every external call. Define the execution commitment point and policy for signals arriving after it. New signals can stop unsent commands or open an investigation, but cannot automatically undo an external effect that already occurred.

## 8. Retries, outbox, and indeterminate external outcomes

### 8.1. Do not let network failures create two decisions or two effects

A client may lose the response after a decision commits. The same idempotency key and identical payload must return the prior decision subject to current read permissions. The same key with a different verdict, revision, or evidence must return a conflict without altering the saved decision.

Two different keys can still target the same case revision. Thus both request idempotency and business constraints against duplicate terminal decisions are needed. An in-memory record on one instance is insufficient across multiple instances or restarts.

Writing the decision, gate update, and outbox in the same transaction prevents losing execution events post-commit. Consumers receiving duplicates must recognize existing or processed commands. Marking a message as received does not replace durable command outcome persistence.

### 8.2. Timeout does not prove non-execution

For example, a worker sends a refund command to a provider and times out. If the provider actually processed it, creating a new command could refund twice. Keep business identifiers stable across retries, use receiver-side idempotency where supported, and reconcile indeterminate outcomes.

Never release a hold or reservation simply because a network call failed. Converting reserved funds to refunded or releasing after a confirmed failure must be atomic and happen once. A case's `DECIDED` state does not replace this processing state.

Customer notifications must also match verified facts: queued for review, decision reached, and transaction completed are three distinct events. Retrying notifications must never re-run business logic.

## 9. Priority, SLAs, and overload control

### 9.1. Multi-factor prioritization with clear provenance

Consider potential impact, urgency, case age, and required expertise. Never rank solely by risk score or highest amount; doing so can starve older cases and smaller transactions.

| Factor | Illustrative usage | Boundary to maintain |
| --- | --- | --- |
| Potential impact | Route high-consequence actions to specialized teams | Never equate transaction value with fraud proof |
| Remaining hold time | Alert and route before expiration | Never auto-allow just to clear backlog |
| Case age | Bounded priority boost or dedicated capacity | Never drop risk or authority checks |
| Reviewer capability | Assign to qualified groups | Never assign outside tenant or allowed scope |
| Evidence readiness | Avoid leaving ready cases idle unnecessarily | Do not incentivize cherry-picking easy cases over hard ones |

Priority and deadlines are set by server policy. Customers, support staff, or reviewers must not arbitrarily edit priority to bypass workflows.

### 9.2. Backlog is an operational condition to design for

Suppose 30 new cases arrive per hour, with four reviewers each completing five cases per hour on average. Average capacity is 20 cases per hour; holding conditions constant without other relief, backlog grows by roughly 10 cases per hour. This is a simplified capacity calculation and does not capture variance or varying case difficulty.

Increasing retry counts does not add reviewer capacity; it may add noise. Better measures include routing to qualified teams, adding staffing, improving input evidence quality, and adjusting intake policy via an approved process.

When SLA is breached, alert, escalate, and apply hold-expiration policies. Any policy auto-allowing a low-risk segment must be an explicit, conditional, separately governed risk decision; never let it emerge implicitly from a full queue.

Also bound held resources: inventory, limits, or pending intent counts. Limits need clear scopes and safe handling when reached. Never hold resources unboundedly just to maintain the illusion that the queue is healthy.

## 10. Reviewer UI must support right decisions

A review screen should display the held object and action, tenant, revision, snapshot timestamp, key signals, current state, and remaining time. Reviewers must be able to distinguish verified data from unverified notes or statements.

Details directly affecting workflow safety include:

- Clearly display amount, currency, and relevant destination before deciding.
- Notify when the case changes, lease expires, or someone else already decided.
- Distinguish "request more info", "escalate", "allow", and "reject" with unambiguous actions.
- Reveal raw data only when genuinely necessary and authorized; audit sensitive accesses.
- Require impact-appropriate confirmation, especially with keyboard shortcuts or batch actions.
- Display the server response after saving; never assume success merely from clicking a button.

Client-side countdowns only assist time awareness; they do not grant or revoke leases. The server still checks upon save. A stalled tab can show stale data, so request payloads must carry revisions and epochs to verify.

User-submitted notes, files, and links are untrusted data. Render safely, limit uploads, and prevent case contents from executing code or hijacking reviewer sessions. Never require reviewers to download secrets to their machines to finish a workflow.

For customer-impacting decisions, notifications must follow product policy and offer info-submission or appeal paths where appropriate. Never expose full signal details or detection thresholds in public responses; likewise, never use vague messages to replace precise internal business states.

## 11. Measuring effectiveness without equating decisions with truth

### 11.1. Measuring workflow throughput

Useful operational metrics include:

| Metric | Question answered |
| --- | --- |
| New cases, completed cases per period | Is capacity keeping up with demand? |
| Backlog by age, tenant, action type | Where are cases accumulating? |
| Time from intake to claim | How long do cases wait for a reviewer? |
| Handling time and waiting-for-info time | Is the bottleneck evaluation or missing data? |
| Time to decision, e.g., p50 and p95 | Does wait experience have a long tail? |
| Cases past SLA or nearing hold expiration | Where is urgent routing needed? |
| Lease expirations, re-claims, revision conflicts | Are coordination mechanisms or tooling failing? |
| Decided cases with incomplete commands | Is the issue in review or execution? |

Reassigning reviewers or escalating must not erase a case's true age. Preserve original intake timestamps and store waiting periods separately. Measuring only from the latest claim can make dashboards look healthy while customers wait far too long.

Never evaluate reviewers solely on closed-case counts. Single metrics incentivize picking easy cases, rejecting hastily, or closing cases to shrink backlog without resolving the business intent.

### 11.2. Measuring decision quality

A queue's `REJECT` rate is not the system-wide fraud rate. Queued cases are pre-selected and do not represent all transactions. Reviewer decisions are not independent ground-truth labels either.

Measuring quality requires clear definitions and suitable outcome sources, which may arrive late: subsequent investigations, independent verification results, resolved disputes, or other business evidence. Define observation windows and how unresolved cases are treated.

For instance, a decision overturned after a customer provides extra info does not prove the original reviewer erred if policy at that time forbade approval. Conversely, lack of complaints does not prove a rejected transaction was fraudulent. Evaluation must consider information available at decision time.

Track overturn rates, inter-reviewer consistency, and impact on legitimate transactions using verified data. If using review outcomes to train models or tune policies, avoid feedback loops where the system merely learns its own unverified guesses.

## 12. Audit and post-incident recovery

### 12.1. Retaining enough to reconstruct the decision chain

An audit chain should link:

```text
risk assessment
  -> case and revision
  -> claims, renewals, releases, or escalations
  -> evidence used
  -> proposals and independent approvals if any
  -> terminal decision
  -> execution command
  -> actual business outcome
```

Key fields include real actor, tenant, case ID, intent ID and revision, claim epoch, verdict, reason code, evidence references, policy version, timestamps, and correlation ID. Also record critical rejections such as wrong tenant, stale lease, or self-approval attempts.

Never log session tokens, verification codes, secret payment credentials, or unnecessary customer content. Session references in audits should contain no secrets usable for login. Staff authorized to handle cases must not be allowed to alter or delete their own decision trails.

Audits for committed changes should persist atomically with the transaction or via a durable outbox. Rejections from rolled-back transactions need a dedicated write path so they are not lost on rollback. Slowness in external log shipping must not cause the system to emit a second decision for the same revision.

### 12.2. Recovering without breaking invariants

After worker or application restarts, identify states needing continuation: cases with expired leases, decisions without dispatched commands, commands with indeterminate outcomes, and holds nearing expiration. Recovery jobs must be idempotent and enforce the same authorization, state machine, and business constraints.

A script to "auto-approve all old cases" may shrink backlog while breaking controls. Bulk policy changes require scoped targeting, approval, policy versioning, and per-item auditing. Never patch final states directly while skipping commands, reservations, or derived data.

During incident investigations, separate undecided cases from decided-but-unexecuted cases. The two groups need different recovery paths; re-running everything from scratch can cause duplicate side effects.

## 13. Logic attack testing

Tests should assert database state and side effects, not just HTTP status codes. An API returning an error while still emitting an execution outbox event is a business protection failure.

| Scenario | Test setup | Outcome to guarantee |
| --- | --- | --- |
| Cross-tenant access | Reviewer A reads or claims B's case | No data leaked or unauthorized mutation |
| Verdict privilege escalation | Read-only reviewer submits `ALLOW` | No terminal decision recorded |
| Mass assignment | Add `tenantId`, `state`, `approvedBy` to payload | Server-managed fields unchanged; reject extra-contract inputs |
| Concurrent claim race | Two requests contend for one READY case | At most one valid lease granted |
| Stale reviewer returns | A uses old epoch after B claimed | Cannot save or renew with old claim |
| Lease expires at exact boundary | Save at `now == lease_expires_at` | Rejected per time-interval convention |
| Renew after permission revoked | Revoke permission then send heartbeat | Does not extend handling rights |
| New evidence arrives | Increment case revision before stale page saves | Old decision conflicts or requires re-evaluation |
| Intent modified | Change amount or destination post-review | Old decision cannot apply to new content |
| Self-approval | Proposer also approves in dual-control flow | Ineligible to produce terminal decision |
| Competing verdicts | Send ALLOW and REJECT for same revision | At most one terminal decision takes effect |
| Retry with same key | Resend identical payload after lost response | Returns old decision, creates no second command |
| Same key, different payload | Change verdict or revision with old key | Reports conflict without altering saved decision |
| Different keys, same intent | Multiple requests save and execute same revision | Business constraints prevent duplicate effects |
| Duplicate input events | Replay event or send two events for same intent | Does not duplicate active cases contrary to model |
| Review gate bypassed | Call execution API directly while PENDING_REVIEW | Does not execute held action |
| SLA breached | Let case exceed review deadline | Alerts or escalates per policy, never auto-ALLOW |
| Hold expired | Case still waiting when hold expires | Applies valid transition, never blindly releases while external state unknown |
| ALLOW violating invariants | Approve refund exceeding remaining refundable amount | Business service still blocks |
| Duplicate worker delivery | Replay processed outbox event | Produces no new effect |
| External timeout | Receiver processed request but response lost | Preserves old ID and reconciles; never starts fresh command |
| Cancel racing with decision | Cancel intent concurrently with reviewer allow | Outcome obeys defined validity point and state machine |
| Failure between case and outbox | Inject failure before commit | No partial decision or gate update in local transaction |
| Restart recovery | Stop worker between claim and completion | Resumes safely from durable state |
| Read result after losing access | Use idempotency key after read permission revoked | Does not leak cached sensitive response |

Use controllable clocks to test leases, SLAs, hold expirations, and decision validity windows. For concurrency, deliberately force overlapping execution using barriers or test synchronization primitives. Two sequential requests do not prove atomicity.

After each scenario, inspect the case, decision, business gate, command, reservation, outbox, audit, and effect count at the mock external service. These checks uncover bugs that UI responses fail to reveal.

## 14. Design exercise

A multi-tenant system routes refund requests with risk signals into a review queue. Reviewers have varying tenant scopes and authority limits. Some cases require dual control; evidence can arrive late, and the payment provider can time out after processing.

Design the following deliverables:

1. List of invariants for the review gate, refund amount, revisions, and duplicate-effect prevention.
2. Data model separating risk assessment, case, evidence snapshot, decision, and execution command.
3. State machine distinguishing pending review, reviewer lease, decision, and execution result.
4. Authorization matrix for read, claim, reveal raw evidence, allow, reject, escalate, and extend hold.
5. Claiming mechanism with leases and fencing tokens; how to reject reviewers using stale pages.
6. Decision persistence transaction, idempotency, unique constraints, and outbox.
7. Policies for new signals, SLA breaches, hold expirations, and indeterminate payment outcomes.
8. Minimal dashboard and at least eight tests covering scope, revision, race, retry, and overload failures.

The design must explain why a valid reviewer still cannot approve out of scope, use an old lease, approve changed content, or trigger two refunds. At the same time, every case must have a clear path to progress or terminate without turning operational pressure into permission to bypass business invariants.
