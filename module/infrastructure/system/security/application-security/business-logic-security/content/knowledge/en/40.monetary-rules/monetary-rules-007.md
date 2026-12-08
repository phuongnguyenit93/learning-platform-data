# Financial correction policy

## 1. Why is financial correction a business logic security issue?

A wrongly recorded transaction usually cannot be handled safely by editing an amount in the database and continuing operations. The transaction may have generated ledger entries, changed balances, incurred fees, granted fulfillment rights, or dispatched external payouts. Editing one field does not undo all of those effects.

In the **Monetary Rules** chapter, a financial correction policy is the set of rules defining:

- Which cases qualify for correction, based on which transactions and evidence.
- Who may propose, approve, and execute on each specific object.
- Which amounts, currencies, accounts, and limits may be used.
- How new effects are recorded while keeping full historical traceability.
- How to prevent duplicate execution, limit overruns, approval bypass, or re-execution while outcomes remain unknown.

The security goal is preventing an exception-handling path from becoming a tool to mint money, refund unauthorized parties, or hide erroneous transactions. This lesson focuses on application design; concrete account types and entries must be defined in the product's business model.

## 2. Opening scenario: a transaction refunded twice

A customer paid 1,000,000 VND. Support creates a 700,000 VND refund request; concurrently, an incident-handling job creates a 600,000 VND refund request for the same transaction.

If both flows read that the remaining refundable amount is 1,000,000 VND and process independently, total refunded money can reach 1,300,000 VND. Each command may appear valid in isolation, the callers may be authenticated, and each journal may still balance. The bug lies in the aggregate invariant on the original transaction.

Another variant: an employee gets a 100,000 VND refund to the original payment source approved, then edits the payload to 1,000,000 VND or swaps the destination account before execution. If the system only checks `approved = true`, approval has been decoupled from what actually executes.

These two scenarios show the policy must be enforced at execution time via transactions, object-level authorization, approved content bindings, and deduplication. An internal form with an "Adjust" button does not constitute a safe policy.

## 3. Distinguishing operations before naming APIs

| Operation | Meaning | Key distinction |
| --- | --- | --- |
| Cancel before posting | Stop an intent that has not produced a final financial effect | If holds or external commands exist, cancel/release per their lifecycle |
| Reversal, `reversal` | Create new entries offsetting already-posted entries | Never deletes original transaction; does not prove external money was returned |
| Difference adjustment, `adjustment` | Record an additional effect bringing net outcome to the right value | Needs explicit adjustment kind, basis, direction, and offsetting accounts |
| Refund, `refund` | Return all or part of a payment per business rules | May require a provider refund command and async outcome tracking |
| Goodwill compensation | Supplementary payout under customer care policy | Has its own budget and approvals; never disguise as an original refund to bypass limits |
| Edit descriptive info | Add notes or edit data without changing monetary effects | Still requires change audit trail and must not alter posted financial contents |

The name `reversal` at a payment provider may carry a channel-specific meaning. In this lesson, "reversal" describes an internal ledger effect; integration adapters must map each provider's contract accurately.

### Example: wrong amount on internal books

Suppose an internal value transfer from A to B was posted as 100,000 while the correct amount is 80,000. Two ways to represent this if policy permits:

```text
Option 1: adjust the difference
  Original:            A -100,000, B +100,000
  Adjustment:          A  +20,000, B  -20,000
  Net effect:          A  -80,000, B  +80,000

Option 2: full reversal then repost
  Original:            A -100,000, B +100,000
  Reversal:            A +100,000, B -100,000
  Replacement tx:      A  -80,000, B  +80,000
  Net effect:          A  -80,000, B  +80,000
```

Plus/minus signs here illustrate value changes only, not Debit/Credit definitions for every accounting account type. Every adjustment line must link to a business basis and related transaction.

If B already withdrew funds to a bank, you cannot assume B still has enough balance for a reverse line. Policy must then specify collection, receivables, or an authorized variance-handling account. Never silently let a prepaid wallet go negative or take money from another customer.

## 4. Invariants of a correction policy

### 4.1. Historical and ledger invariants

1. Posted entries are never edited in amount, swapped in account, or deleted to hide prior effects.
2. Each correction carries a new identifier, original transaction link, and clear traceability relation.
3. Total Debit equals total Credit per currency within a complete journal under the chosen ledger model.
4. Balance movements and entries must match; no admin API may merely add directly to `balance`.
5. A wrong correction is fixed by a subsequent linked operation, never by erasing the wrong link from history.

This is the lesson's design choice. A real-world implementation example is TigerBeetle: created transfers are immutable, and error correction uses additional transfers to reverse or adjust prior effects. See [TigerBeetle: Correcting Transfers](https://docs.tigerbeetle.com/coding/recipes/correcting-transfers/).

Immutability applies to **recorded financial events**. Request drafts, processing states, and aggregate tables can evolve under a controlled lifecycle. Do not confuse this with demanding every column in the system be un-updatable.

### 4.2. Amount and scope invariants

For refunding an original collected payment, let:

```text
eligible_minor = original amount eligible for refund per policy
applied_minor  = total effective refunds in the same scope
reserved_minor = total reserved for refund requests without final outcome
remaining_minor = eligible_minor - applied_minor - reserved_minor
```

Conditions to uphold:

```text
eligible_minor >= 0
applied_minor >= 0
reserved_minor >= 0
applied_minor + reserved_minor <= eligible_minor
amount_minor > 0
amount_minor <= remaining_minor before accepting new processing
```

All quantities must share the same currency code, monetary component, and original transaction scope. For instance, fee refunds and item refunds may use separate budgets; never use leftover fee budget to raise refundable item principal unless policy permits it.

This bound applies to the refund type under consideration, not universally to all adjustment entries. Goodwill payouts or recording receivables may have different rules and must use separate operation types and budgets.

Channels that jointly reduce monetary entitlement on the original transaction must be accounted for together per policy. For example, refunds and chargebacks can overlap in returning funds to the customer. Never let each channel track an isolated counter without coordinating external events and reconciliation.

### 4.3. Authority and execution invariants

- Tenant, original transaction, accounts, and beneficiary must fall within permitted scope.
- Execution must match the exact approved version of contents.
- Never skip mandatory states or reuse another request's approval.
- Each approved business action produces effects only as many times as policy permits.
- Unknown outcomes must never be treated as confirmed failures to reopen limits and spend more.

A balanced ledger does not automatically prove the invariants above. A transaction taking the right amount from the wrong customer can still balance arithmetically.

## 5. Turning policy into verifiable data

A useful policy defines decision criteria rather than merely requiring "someone must approve."

| Policy component | What must be defined |
| --- | --- |
| Type and reason | E.g., duplicate charge, wrong fee, return, misallocation; each has distinct conditions and evidence |
| Eligible transactions | Collected/posted status, not exhausted, not under an incompatible dispute |
| Object scope | Tenant, business unit, account types, principals allowed to request |
| Permitted values | Per-request max, cumulative total, fee/tax components, currency code |
| Source and destination | Offsetting accounts per template; prefer returning to original source if policy requires |
| Approval | Roles, approver count, maker-checker separation, validity expiration |
| Timing | Request window, effective date, rules for closed periods |
| Execution and recovery | Internal vs. external, budget reservation, retries, unknown outcomes, reconciliation |
| Auditing | Evidence, policy version, identities, and transaction link chain |

For instance, an internal policy may require distinct maker and checker for refunds, and a senior approver for large amounts or exception destinations. These thresholds are product configuration, not values inferred from role names or a default legal rule.

If approval thresholds evaluate only single requests, users can split one large amount into several small ones. Policy must define relevant cumulative groupings, such as same transaction, case, beneficiary, or time window. Checking and consuming cumulative limits also requires concurrency control, not just a post-hoc report.

### Fields the client must never decide

The server must determine or verify tenant, original transaction, eligible amount, currency, account template, beneficiary, policy version, and approval set. The client may propose an amount or reason, yet must never set `approvedBy`, `approvalRequired = false`, `refundableAmount`, or `force = true` to bypass rules.

Debit/Credit accounts should not be arbitrary IDs on standard support APIs. The server selects them from operation type and original data; specialized accounting adjustment flows, if any, need separate permissions and policies.

## 6. Binding approval to the exact contents that will execute

Role-based access control answers only part of the question. Someone with a support role is not automatically permitted to refund every transaction or pick any recipient account.

### 6.1. Action- and object-level checks

An illustrative permission model:

| Action | Example conditions |
| --- | --- |
| Create proposal | Permission on tenant and transaction, allowed reason code |
| Approve | Within value tier and business unit, independent from creator per policy |
| Execute | Dedicated service, request approved and still eligible |
| View | Permission to view both the correction request and related transaction |
| Exception adjustment | Specialized permission, narrow scope, justification, heightened auditing |

Authorization checks must exist on the server and at the final execution gate. Admin APIs, batch jobs, consumers, and data-fix scripts must not use separate write paths to skip rules.

### 6.2. Approving a version, not approving a flag

Approved contents should include at minimum:

```text
correction_id, revision
origin_payment_id, root_id, correction_kind
amount_minor, currency, component
destination_reference, accounting_template
reason_code, evidence_reference
policy_version, expires_at
```

The system can persist an immutable snapshot of the revision and a hash of its canonicalized representation. Approvals reference that revision and hash. Hashes help detect differing contents, yet do not replace authorization or prove a valid person approved the data.

If amount, adjustment kind, source/destination, material evidence, or applicable policy version changes, create a new revision and re-run approvals per policy. Never carry `approved = true` onto the new version.

OWASP recommends protecting transaction data during confirmation, enforcing step ordering, and checking authorization immediately before execution. That is the basis for binding approvals to concrete contents in this design. See [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

An unexpired approval does not guarantee business data is still valid. Before execution, re-check remaining budget, dispute status, frozen accounts, and active restrictions. If a new policy invalidates an older approval, follow re-approval rules; never silently downgrade control requirements.

## 7. State machine for correction requests

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Submit request revision
    IN_REVIEW --> APPROVED: Sufficient approvals
    IN_REVIEW --> REJECTED: Declined
    IN_REVIEW --> DRAFT: Edit and create new revision
    APPROVED --> EXPIRED: Expired or invalidated
    APPROVED --> EXECUTING: Final checks and claim processing
    EXECUTING --> APPLIED: Internal recording succeeded
    EXECUTING --> EXTERNAL_PENDING: Accepted for external processing
    EXECUTING --> NEEDS_RECONCILIATION: Unknown outcome
    EXTERNAL_PENDING --> APPLIED: Reliable success outcome
    EXTERNAL_PENDING --> FAILED_FINAL: Confirmed final failure
    EXTERNAL_PENDING --> NEEDS_RECONCILIATION: Missing or conflicting outcome
    NEEDS_RECONCILIATION --> APPLIED: Reconciliation confirms success
    NEEDS_RECONCILIATION --> FAILED_FINAL: Confirmed no effect
    APPLIED --> [*]
    FAILED_FINAL --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

This is an illustrative application state machine, not a mandatory list of provider statuses. Some transitions can occur within the same transaction; there is no need to commit each arrow separately.

State transition rules must be checked against row versions or under appropriate locks. Never let clients send `status = APPLIED`. Never transition from `APPLIED` back to `APPROVED` to rerun. To fix an effective correction, create a new linked correction and continue the audit chain.

If allowing cancellation of approved but unexecuted requests, add a conditional transition and release held budgets exactly once. Once dispatched externally, cancel may only finalize after confirming cancellation genuinely took effect; never use an internal state change to assume funds were not moved.

## 8. Data to retain for traceability and preventing re-execution

Data can be separated into these groups:

```text
Correction request / revision:
  tenant_id, correction_id, case_id, action_id
  origin_payment_id, root_id, corrects_correction_id
  revision, kind, component, amount_minor, currency
  reason_code, evidence_reference, destination_reference
  accounting_template, policy_version, request_fingerprint
  state, capacity_state, created_by, created_at

Approval:
  correction_id, revision, approved_payload_hash
  approver_id, approval_scope, approved_at, expires_at

Execution:
  correction_id, execution_id, provider_operation_key
  provider_reference, result_code, last_observed_at

Posted journal:
  journal_id, correction_id, effect_kind
  immutable entries, recorded_at, effective_date
```

`root_id` preserves the shared business root across a chain of corrections. `corrects_correction_id` identifies the specific link being fixed. Block cross-tenant links, wrong roots, or cycles; never re-parent records to refresh budgets.

Useful unique constraints include:

- `(tenant_id, case_id, action_id)` identifies one approved action within a case.
- `(tenant_id, correction_id, effect_kind)` prevents posting the same ledger effect kind twice for one correction.
- Idempotency scope comprises tenant, caller, operation, and key.
- Provider event IDs are deduplicated within the right provider account/connection.

`action_id` must be assigned and governed by the case workflow, not merely a fresh string generated by the client each time. A case may have multiple valid actions, yet each action needs its own basis and bounds.

Idempotency keys and business action identities solve two distinct layers: the same key must replay safely; changing the key must still never re-execute an already applied action.

## 9. Reserving budget atomically to avoid over-correction

### 9.1. An illustrative budget table

The example below models only the refund budget for one monetary component of an original transaction. It does not replace the full ledger or accounting policy:

```sql
CREATE TABLE return_budget (
    tenant_id UUID NOT NULL,
    origin_payment_id UUID NOT NULL,
    component TEXT NOT NULL,
    currency CHAR(3) NOT NULL,
    eligible_minor BIGINT NOT NULL CHECK (eligible_minor >= 0),
    applied_minor BIGINT NOT NULL DEFAULT 0 CHECK (applied_minor >= 0),
    reserved_minor BIGINT NOT NULL DEFAULT 0 CHECK (reserved_minor >= 0),
    PRIMARY KEY (tenant_id, origin_payment_id, component, currency),
    CHECK (applied_minor <= eligible_minor),
    CHECK (reserved_minor <= eligible_minor - applied_minor)
);
```

Use the smallest currency unit supported by the product and overflow-checked arithmetic in the application layer. Never pass correction amounts through `double`. Facts like `eligible_minor` must be generated from authoritative business logic, never from client-declared values.

The constraints above check single rows. They do not guarantee multi-line journal Debit/Credit balance, caller permissions, or consistency between the budget and individual correction requests. Those invariants must be protected by the posting/transaction flow and data access controls.

### 9.2. Claiming capacity via conditional update

```sql
UPDATE return_budget
SET reserved_minor = reserved_minor + :amount_minor
WHERE tenant_id = :authenticated_tenant_id
  AND origin_payment_id = :server_origin_payment_id
  AND component = :server_component
  AND currency = :server_currency
  AND :amount_minor > 0
  AND eligible_minor - applied_minor - reserved_minor >= :amount_minor
RETURNING eligible_minor, applied_minor, reserved_minor;
```

`:...` parameters are bind parameters of the data-access layer. The statement runs after the server verifies the request and claims exclusive handling for the specific correction.

In this single-row example under PostgreSQL `READ COMMITTED`, if a contending update occurs, the `UPDATE` condition is re-evaluated after the earlier updating transaction commits. This prevents two requests from both consuming remaining allowance based on a stale read. See [PostgreSQL 18: Read Committed](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-READ-COMMITTED).

With an initial budget of 1,000,000 and two requests for 700,000 and 600,000, only one can reserve its share when sharing this budget row. Which one wins is non-deterministic. The other must be rejected or routed to an appropriate business flow; never shrink an approved amount to force it to fit remaining budget.

Zero rows returned means no budget matched all conditions or insufficient budget remained. Stop before creating monetary effects and classify the outcome within permitted data scope; never deduce the exact cause solely from a zero row count.

### 9.3. Reserving and releasing exactly once

The statement above does not by itself prevent duplicate reservations for the same correction. The caller flow must lock the correction record and transition `capacity_state` from `NONE` to `RESERVED` once, in the same transaction as incrementing `reserved_minor`.

Upon confirming the refund effect succeeded:

```text
RESERVED -> APPLIED
reserved_minor -= amount_minor
applied_minor  += amount_minor
```

Upon confirmed final failure with no payout effect:

```text
RESERVED -> RELEASED
reserved_minor -= amount_minor
applied_minor unchanged
```

Each transition and budget update must share a transaction and verify prior state. Duplicate callbacks or two competing workers must never repeat these additions/subtractions a second time.

On timeout or incomplete outcomes, keep the budget reserved and move to reconciliation. An internal timeout does not prove the provider did not pay out. To cancel, require valid cancellation confirmation before releasing.

When correcting an already-effective refund, never decrement `applied_minor` merely because an employee edited a record status. Reopening budget requires evidence that the prior payout effect was voided or recovered through an authorized operation with full entries and links.

If an event such as a chargeback alters refund eligibility, updates must go through the same coordination mechanism on the original transaction. When a new obligation conflicts with reserved amounts, freeze/reconcile per policy; never force counters past constraints to keep running.

## 10. Transaction boundaries when executing corrections

### 10.1. Corrections with internal-only effects

An execution flow can be organized as follows. This pseudocode describes responsibilities, not complete Java code:

```text
authenticate executor
normalize command and bound input size
verify access to correction and origin payment

BEGIN
  claim execution idempotency scope using a unique constraint
  if command fingerprint differs from saved command:
      reject key conflict
  if saved execution result exists:
      revalidate access, return saved result after transaction ends

  lock root payment / relevant budget rows in a stable order
  lock correction row
  verify state = APPROVED and expected revision matches
  verify approval payload, independent approvers and expiry
  verify currently applicable restrictions and policy conditions
  verify origin, currency, component and destination

  reserve allowed capacity once for this correction
  lock affected balance rows in a stable account order
  verify funds / account constraints for the chosen journal template
  create the correction journal and its balanced entries
  update balance projections consistently with the journal
  convert this correction capacity from RESERVED to APPLIED
  mark correction APPLIED and save execution result
  write business event and audit event to transactional outbox
COMMIT
return applied result
```

Flows touching the same set of objects must follow a consistent lock order, e.g., command idempotency record, original transaction/budget, correction, then accounts in ID order. With multiple budget rows, use a stable order too. Deadlocks or serialization errors may require rolling back and bounded retrying of the whole transaction with the same command identity.

If funds are insufficient in the debited account or ledger constraints fail, never commit only the recipient credit half. Shortfall handling must follow what the operation kind permits, such as routing to a defined receivables workflow; never silently drop balance checks.

If journal creation, projection updates, or outbox writes fail, roll back all internal effects of the execution branch. Return success only after commit. If connection drops around commit, outcome may be unknown; query or replay with the same command identity before concluding failure.

### 10.2. Limits of a local transaction

An internal transaction cannot wrap an HTTP call to a provider. Never hold database locks during network waits and assume local rollback will reverse money already transferred externally.

One way to split boundaries:

```text
Transaction A:
  verify revision and approvals
  reserve budget once
  persist stable execution_id and provider_operation_key
  write command to outbox
  record pending external execution/outcome
  COMMIT

External worker:
  send command with same provider_operation_key for same operation
  on timeout: query / retry per provider contract
  never invent a new operation because response is missing

Transaction B when reliable result arrives:
  lock original transaction/budget and correction under same rules
  apply exactly one outcome state transition
  update budget and corresponding entries
  persist outcome, events, and audit trail
  COMMIT
```

A model may record a payable obligation before funds are actually refunded if accounting policy requires. Those entries must have distinct types and states; never use them to claim the customer has already received funds.

## 11. Idempotency, callbacks, and unknown outcomes

### 11.1. Three identifier layers to coordinate

1. **API command key:** bound to tenant, caller, operation, and fingerprint, identifying retries of a command.
2. **Business action identity:** bound to request, revision, and approved action, blocking re-execution via different keys.
3. **External operation identifier:** stable across sending, querying, and callback handling for one refund execution.

Same key with changed amount, origin, revision, or operation kind must be rejected as a conflict. Same key and same command produce no new effects. The API may return the saved acceptance response while latest status comes from a query endpoint; the contract must state this clearly.

One retry-support example is Stripe's idempotency. Result caching and key lifetimes depend on API version, so adapters must adhere to the exact contract rather than assuming all providers behave alike. See [Stripe: Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

Once beyond a provider's key retention window, do not assume resending the same key string still deduplicates. Query and reconcile existing operations before deciding to issue a new command.

### 11.2. Callbacks must never become a policy bypass

When receiving an external event:

- Verify signature or origin mechanism per adapter on provider-specified payload bytes.
- Identify the exact provider account, tenant, and linked transaction; never trust arbitrary tenant or recipient fields in payloads.
- Match operation identifier, amount, currency, and acceptable statuses.
- Deduplicate events and guard correction state transitions.
- Record entries, consume/release budget, and mark the event processed within an appropriate transaction boundary.

If using an inbox to stage callbacks first, distinguish "durably received" from "fully processed." Errors applying the journal must not leave a processed marker that permanently skips redeliveries.

Late or out-of-order callbacks must never move `APPLIED` back to pending or wrongly release budget. When an outcome conflicts with finalized state, route to reconciliation and query the authoritative source before creating any new financial effect.

### 11.3. Distinguishing accepted command from completed refund

Successfully creating a refund object at a provider does not always mean money has completed every step. Stripe, for example, notes refunds can be pending or fail, and caps total refunds at the captured amount. See [Stripe: Refund and cancel payments](https://docs.stripe.com/refunds).

In UIs and APIs, use statuses reflecting actual evidence on hand, such as "accepted," "processing," "completed per provider," or "needs reconciliation." Never return "refund succeeded" merely because a row was written to an outbox.

## 12. Example API contract protecting approved contents

A correction proposal request can reference an action registered on a case:

```http
POST /payments/pay-42/corrections
Idempotency-Key: correction-request-92d1
Content-Type: application/json
```

```json
{
  "caseId": "case-18",
  "actionId": "return-overcharged-principal",
  "kind": "REFUND_PRINCIPAL",
  "requestedAmountMinor": 20000,
  "reasonCode": "OVERCHARGED_AMOUNT",
  "evidenceReference": "evidence-71"
}
```

The server checks that the action belongs to the case, the case relates to that exact transaction, and currency and destination come from authoritative data. Changing `caseId` or `actionId` on the client creates no new correction authority.

The approver reviews the server-provided snapshot and confirms a specific revision. The execute command only needs to reference approved contents, for example:

```http
POST /corrections/cor-93/execute
Idempotency-Key: correction-execution-44be
Content-Type: application/json
```

```json
{
  "expectedRevision": 3
}
```

Never re-accept amount or destination account to silently overwrite the snapshot on the execute API. If the revision no longer matches, the request must fail per contract instead of executing a newer revision the caller did not confirm.

For external effects, an HTTP `202 Accepted` response may confirm acceptance only:

```json
{
  "correctionId": "cor-93",
  "executionId": "exec-68",
  "state": "EXTERNAL_PENDING"
}
```

Specific HTTP status codes are API contract choices. Regardless of status code, states and messages must clearly separate processing acceptance from finalized outcomes.

## 13. Auditing, accounting periods, and subsequent corrections

### 13.1. Storing enough history to explain any figure

Every correction effect should trace back to:

- Original transaction, prior corrections, and the specific link being corrected.
- Reason, evidence, and rule version used in the decision.
- Creator, approver, executing service, timestamps, and relevant permission scopes.
- Approved snapshot, executed revision, and final outcome.
- Journal, accounts, amounts, currency codes, and provider references.

Sensitive evidence should live in appropriately access-controlled storage; business records keep references and needed verification info. Never place auth tokens, card details, or full personal documents in application logs.

Journal and audit data require restricted write privileges, tampering detection, and proper operational controls. A hash column in the same table editable by any admin does not create tamper-evident history on its own.

### 13.2. Distinguishing event time and recording time

It may be necessary to store:

```text
occurred_at    = when the business event occurred per evidence
recorded_at    = when the system recorded the event
effective_date = effective date per accounting period policy
```

`recorded_at` should not be backdated to conceal late discovery. If an older period is closed, handle adjustments per product rules, such as posting in an open period referencing the original period, or using an approved reopening workflow. Never let support APIs pick arbitrary dates to alter historical reports.

Reports may present net effects and adjusted states, yet authorized auditors must still see the original event and correction chain. Reporting projections can be rebuilt; original journals must never be edited to "clean up" history.

### 13.3. When a correction itself is wrong

If the correction is still a draft, edit via a new revision per lifecycle. If already posted internally, create a new justified correction to fix that effect. If paid out externally, restoring claim rights does not automatically recover paid money; a separate recovery workflow and tracking of actual outcomes are required.

Never use a "reverse then re-refund" loop to refresh budgets. The entire chain must remain bound to the same root, accounting for net economic effect, remaining eligible amount, and related pending amounts.

## 14. Testing logic abuse scenarios

Tests must verify amounts, ledger, states, budgets, and external effects rather than merely checking success or failure messages.

### 14.1. Object-level authorization and approved contents

| Scenario | Expectation |
| --- | --- |
| Use another tenant's transaction ID | Rejected; no info leaked or data altered across tenants |
| Creator self-approves when policy requires independence | Insufficient for approval |
| Use approver outside value tier or unit | Excluded from valid approval set |
| Increase amount or change destination after approval | Old revision does not apply to new contents; requires matching workflow |
| Call execute API directly from `DRAFT` | No monetary effect created |
| Reuse approval from another request | Rejected due to differing identity or snapshot |
| Approval expires or account freezes before run | Final execution gate handles per active policy |
| Split amounts to evade higher approval tier | Cumulative limits and grouping policies still enforced |

### 14.2. Budgets, fees, and monetary inputs

- Refund exact remaining amount: accepted if other conditions hold.
- Refund exceeding remaining by one minor unit: rejected, no journal or external command created.
- Two requests of 700,000 and 600,000 on a 1,000,000 budget: total `applied + reserved` never exceeds 1,000,000 across all committed states.
- Negative, zero, oversized, or wrong-currency amount: blocked before financial effects.
- Refunding fees from item-principal budget: rejected if policy separates components.
- Concurrent refund from API and background job: contend on the same original budget.
- Chargeback arrives while refund is pending: creates no extra refund rights; routes to coordinated/reconciliation handling per model.

Concurrency tests must use multiple independent connections and transactions against the target database. Use barriers or synchronization points to force contention rather than adding `sleep` and assuming race conditions were tested.

### 14.3. Duplicates, timeouts, and callbacks

| Scenario | Expectation |
| --- | --- |
| Same key, same command, sent concurrently | Only one receives processing with effect |
| Same key, different amount or revision | Conflict; never reassigns key to new intent |
| Different key, same already-executed action | Does not create a second application |
| Resend command after lost commit response | Finds existing outcome or reconciliation state |
| Provider accepted, worker crashed before saving response | Uses same ID to query/retry per contract; never invents arbitrary new operation |
| Duplicate callback | Journal and budget update only once |
| Out-of-order callback | Never downgrades finalized state or wrongly releases budget |
| Callback with invalid signature, amount, or transaction | Not applied; audit trail saved and exception handled |
| Prolonged timeout | Does not automatically release holds merely because timeout elapsed |
| Confirmed final failure processed repeatedly | Releases budget exactly once |

### 14.4. Mid-flight failures and end-to-end invariants

Intentionally inject failures after each critical step: reserving budget, writing journal, updating balance, saving result, writing outbox, and handling callbacks. For internal transactions, never leave half-committed effects. For external calls, state must allow querying and completing without paying out twice.

Useful assertions after every committed state:

```text
Every complete journal balances per currency.
No applied effect lacks a corresponding journal.
One correction/effect_kind is never posted twice.
Applied budget + reserved budget never exceeds the scope's limit.
Total reserved matches corrections with capacity_state = RESERVED.
Every execution traces to the exact revision and valid approval set.
Completed states are never reverted backward by stale callbacks.
Original entries remain unchanged across correction chains.
```

Also reconcile against provider outcomes and statements in integration tests; internal consistency alone does not prove external funds moved exactly once.

## 15. Operating policy and exception handling

Monitor correction values by kind, creator, approver, original transaction, and beneficiary; key conflict counts; wait times; items needing reconciliation; and drift between budgets, journals, and external outcomes. These metrics reveal process bugs and abuse such as splitting, key cycling, or misusing reason codes.

Reconciliation should distinguish at least three layers: business decision and budget, internal ledger effects, and provider money movement. An item can succeed in one layer while missing data in another. Remediation must supply the missing event or open a justified correction flow, rather than flipping every status to `APPLIED`.

Emergency flows, if permitted, need separate permissions, narrow scope and duration, reasons, auditing, and post-action review. They must still preserve core invariants like traceability, single application, and untouched original entries. A `"skip all checks"` flag is not an incident-handling mechanism.

When changing policies, persist versions and evaluate impacts on existing created, approved, budget-holding, and externally pending requests. Configuration changes must never drop pending items from reconciliation or re-execute them automatically under new rules.

## 16. Policy completion criteria

An enforceable, testable correction policy must clearly answer:

1. Are we cancelling an intent, fixing books, refunding, or paying goodwill; what actually changes?
2. Which transaction is the origin, and which currencies and components share the budget?
3. Who may propose, approve, and run on each object; which contents were approved?
4. Which conditions are re-verified at execution time?
5. Which mechanism stops concurrent requests from double-reserving or double-applying?
6. How is original history protected and linked to the correction chain?
7. On lost responses or conflicting outcomes, how does the system retain state and reconcile?
8. What evidence suffices to mark completion or release reserved budgets?

A policy holds real value when these answers live in the application's data model, state machines, authorization checks, and transaction boundaries. That ensures financial corrections protect business rules just as strictly as primary payment flows.
