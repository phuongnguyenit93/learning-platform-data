# Business logic abuse

## 1. What is Business Logic Abuse?

**Business logic abuse** is the use of system features, workflows, or missing constraints to achieve outcomes contrary to approved business rules. A request may be well-formed, the caller may be authenticated, and each individual operation may appear valid, yet the outcome of the entire sequence of actions still harms the assets or interests of another party.

For example, a customer is permitted to request a refund for an order. If two requests are processed concurrently and each request only checks the previously refunded amount, both may be accepted, causing the total refunded amount to exceed the refundable amount. The issue lies in failing to preserve the business rule under concurrency, even though both requests have positive amounts and point to a real order.

In the **Business logic security** chapter of the security requirements module, the goal is to translate information security objectives and threat models into concrete, measurable, and verifiable requirements. For business logic, requirements must specify who is allowed to do what, on which object, in which state, within which limits, and what evidence must be retained.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify abuse scenarios based on assets, incentives, and sequences of actions.
2. Translate business rules into invariants and state transition conditions.
3. Specify server-side controls for values, identity, ordering, and execution counts.
4. Write requirements for concurrency handling, idempotency, and undetermined outcomes.
5. Link requirements to architecture, logs, investigation, and test cases.

## 2. Why Input Validation and Authentication Are Not Enough

Data type validation answers questions such as "is the amount a positive integer?". Authentication answers "who is the caller?". Object-level authorization answers "is this user allowed to access this order?". Business logic must also answer "is the order currently eligible to refund this amount, and what is the impact of this decision on the entire financial obligation?".

| Control Layer | Example | What Can Still Be Missed |
|---|---|---|
| Syntax and data types | Quantity is a positive integer | Total reserved quantity exceeds inventory |
| Authentication | Caller has a valid session | Valid account abuses promotions |
| Object authorization | Caller owns the order | Order has already been fully refunded or is unpaid |
| Action authorization | Staff has permission to approve refunds | Staff self-approves a request they created |
| Per-request rules | Promo code is unexpired | Code is reapplied or stacked contrary to policy |
| End-to-end invariants | Total refunded does not exceed refundable portion | Must hold under retries, concurrency, or dependency failures |

These layers complement one another. Business logic does not replace authorization checks; access control likewise does not replace constraints on amounts, states, or execution counts.

Not every anomalous behavior should simply be labeled fraud. A user may act quickly, retry due to network errors, or have many legitimate transactions. Specifications must distinguish **violation of a deterministic rule** from **a risk signal requiring further verification**. These two categories can lead to different actions.

## 3. Starting from Assets and Abuse Cases

An abuse case describes how a workflow can produce an unauthorized outcome. The actor may be an outsider, a compromised account, a legitimate customer, an internal employee, or a malfunctioning integrated service.

| Asset or Commitment | Abuse Scenario | Rules Requiring Clarification |
|---|---|---|
| Revenue and selling price | Submitting client-supplied prices or discounts | Final price computed from authoritative data and policy |
| Promotional budget | Applying offers multiple times or combining against rules | Usage scope, count limits, stackability, and budget |
| Payment funds | Refunding multiple times beyond refundable amount | Total refund limit and reservation for in-flight requests |
| Inventory | Repeatedly holding items with no intent to pay | Quantity, hold duration, and release conditions |
| Loyalty points or credits | Receiving benefits without reversing them on cancelled transactions | Grant, transfer, clawback, and duplicate-posting prevention rules |
| Approval workflow | Bypassing approval steps or modifying content after approval | Valid state transitions and scope of approved data |
| Trial entitlements | Reusing benefits outside policy scope | Entitlement unit, duration, and verification basis |
| Operational capacity | Generating high-cost, low-value work | Work budgets and limits per appropriate scope |

Each abuse case should include at minimum:

- The asset and the outcome to prevent.
- Roles, initial permissions, and assumptions about the actor's capabilities.
- Entry points, objects, and relevant states.
- Sequence of actions, including retries, concurrency, or reordering where applicable.
- Violated rule and business impact.
- Preventive controls, detection signals, and test criteria.

Do not limit analysis to the primary UI screen. Mobile APIs, legacy API versions, customer support tools, data imports, background jobs, and webhooks can all mutate the same asset. A rule enforced only in one interface does not provide system-wide assurance.

## 4. From Rules to Verifiable Requirements

A rule such as "prevent refund abuse" must be decomposed into clear components:

| Component | Question to Answer |
|---|---|
| Subject | Who is permitted to initiate, approve, and execute? |
| Object | Which order, tenant, payout destination, or entitlement? |
| Preconditions | Is it paid, unexpired, unlocked, and within remaining budget? |
| Authoritative data | Where are prices, captured amounts, and state sourced from? |
| Invariant | Which quantity must never be exceeded or double-counted? |
| State transition | From which state to which state, and by whom? |
| Error semantics | Reject, hold for review, confirmed failure, or undetermined outcome? |
| Evidence | Which logs, policy versions, and data prove the decision? |

Example transformation:

> Unclear requirement: Do not allow users to refund multiple times.

> Clearer requirement: When accepting a refund request for execution, the server must reserve the corresponding amount atomically with checking the order's remaining refundable budget. The sum of succeeded refunds and reserved amounts must not exceed the refundable amount. Resubmitted requests or duplicate callbacks must not create new refunds beyond published idempotency semantics.

"Multiple times" is not necessarily wrong: an order may legitimately be partially refunded multiple times. The invariant must reflect exactly what is disallowed, rather than banning legitimate business behavior because it resembles abuse.

### Common Forms of Invariants

| Form | Example |
|---|---|
| Aggregate limit | Total active held quantity does not exceed available inventory |
| Uniqueness | A benefit is granted at most once for an eligible business event |
| Subject relationship | Approver must not be the creator in workflows requiring separation of duties |
| State constraint | Do not execute a request that is unapproved or has been recalled |
| Data binding | Approval is valid only for the exact reviewed content and revision |
| Value conservation | Value transfers do not create extra money or points outside permitted business rules |
| Time bound | Entitlements may only be used within the server-determined validity window |

Invariants must hold after every mutating operation and at the chosen commit boundary. If the architecture only converges after a delay, state the acceptable divergence window and handling mechanism; do not call a delayed aggregate update an immediate financial constraint.

## 5. Running Example: Refund Workflow

### 5.1. Simplified Model

Suppose a system permits partial refunds on captured orders in a single currency. Define:

```text
C = captured amount eligible as the refund basis per policy
R = total refunds confirmed as succeeded
P = total amount reserved for refund requests without a final outcome

Remaining budget = C - R - P
Invariant: 0 ≤ R + P ≤ C
```

`C` is not the remaining amount after subtracting `R`; defining it that way and then subtracting `R` again would double-count. Non-refundable fees, discounts, and eligible portions must be explicitly incorporated into the rules determining `C`.

This model does not cover every case such as payment disputes, post-settlement adjustments, or multi-currency. When those business cases exist, the ledger and allocation rules must be extended; do not treat the simplified formula as complete for all payment products.

Monetary amounts should be represented in minor currency units or exact decimal types with explicit rules. Specify currency, precision, and rounding mode. Do not add amounts of different currencies or use uncontrolled floating-point arithmetic for budget decisions.

### 5.2. Why Reserved Amounts Must Be Included

An order has `C = 1,000,000`, succeeded refunds `R = 200,000`, and no in-flight requests so `P = 0`. Two distinct requests both ask to refund `500,000`.

If each request reads only the refunded total, both see `800,000` remaining and proceed. Total refunds could become `1,200,000`, exceeding the refund basis.

If checked and reserved properly, only one request can reserve `500,000`. Then:

```text
R = 200,000
P = 500,000
Remaining budget = 300,000
```

The other request asking for `500,000` must be rejected or transitioned to a non-accepted state per contract, and must not be forwarded to the payment processor as sufficiently funded.

### 5.3. Converting Reservations into Outcomes

- When a refund succeeds and is verified, move the corresponding value from `P` to `R` within the same consistent internal state update.
- When a refund is confirmed failed with no side effects, release the corresponding value from `P`.
- When a timeout occurs and it is unknown whether the payment provider executed it, retain the undetermined state and keep accounting for that amount in `P` until reconciled.

A timeout is not evidence that the refund did not occur. Automatically returning budget immediately on timeout can allow a new refund while the prior one still succeeds at the external system.

## 6. Specifying the State Machine and Approval Scope

A reference model:

```text
PENDING_REVIEW → APPROVED → EXECUTING → SUCCEEDED
       ↓             ↓          ↓
   REJECTED        CANCELLED   OUTCOME_UNKNOWN
                                  ↓
                    SUCCEEDED or FAILED_CONFIRMED
```

States must have clear semantics:

| State | Meaning in Example |
|---|---|
| PENDING_REVIEW | Proposal recorded; execution eligibility not yet committed and budget not yet reserved |
| APPROVED | Approved for exact content and budget reserved via consistent operation |
| EXECUTING | Executing refund; reservation remains in effect |
| SUCCEEDED | Evidence confirms refund succeeded; budget recorded into `R` |
| FAILED_CONFIRMED | Verified no refund succeeded; reservation may be released |
| OUTCOME_UNKNOWN | Outcome undetermined; do not automatically release reservation |
| CANCELLED | Safely cancelled prior to effect or after required confirmations per contract |
| REJECTED | Proposal not approved; must not execute |

This example allows cancelling `APPROVED` when work has not yet been dispatched and the system confirms cancellation does not conflict with execution start. If cancellation is needed after dispatch, a separate workflow must be added; do not merely flip the status field.

### 6.1. State Transition Conditions

For each transition, document authorized actor, current preconditions, object version, budget impact, and mandatory audit. Calling the execution API directly must not bypass the approval step.

Current state must be verified at the time changes are committed. The fact that a user had the screen open while the request was valid does not grant execution authority after the request was recalled or its content changed.

### 6.2. Approval Must Bind to Content

Approval must bind to order, tenant, amount, currency, payout destination, and relevant sensitive fields. If those fields change, the old approval must not automatically apply to the new content.

One way to specify this is binding approval to an immutable revision of the proposal. The server checks that revision before transitioning to execution. Concrete implementations may vary, but must prove that the executed object is the exact object that was approved.

### 6.3. Separation of Duties

If policy requires the creator and approver to differ, specify the identity used for comparison. Two roles or two sessions do not necessarily represent two different people. Where an authoritative personnel mapping exists, use that exact identity per separation-of-duties policy.

Also consider splitting transactions to evade approval thresholds. If risk depends on aggregate value over a time window, define aggregation, subject scope, and evaluation window; a per-request threshold alone may not meet the objective.

## 7. Concurrency, Idempotency, and System Boundaries

### 7.1. Check and Update Must Form One Consistent Decision

Do not separate reading budget from reserving it if another transaction can interleave between the two steps. Conditional updates, locks, or serialization suitable for the architecture may be used. Requirements must state the invariant and scope of guarantee, rather than merely naming a technique and assuming safety.

Pseudocode illustrating intent:

```text
approve_refund(actor, refund_id, expected_version):
    begin local_transaction
        refund = load_current_refund(refund_id)
        require actor may approve this tenant and object
        require refund.state == PENDING_REVIEW
        require refund.version == expected_version
        require separation_of_duties_is_satisfied(actor, refund)
        require sufficient_refundable_budget(refund.order, refund.amount)

        reserve_refundable_budget(refund.order, refund.amount)
        set_state_and_approval(refund, APPROVED, actor)
        record_required_audit_and_execution_intent(refund)
    commit local_transaction
```

This is not complete implementation code. The actual mechanism must maintain consistency across concurrently mutable checks and handle failures when recording audit or execution intents.

### 7.2. Scoped Idempotency and Semantics

Idempotency ensures retries representing the same operation do not produce additional effects beyond contract. Specify:

- Which tenant, operation type, and identity the key is scoped to.
- How same key with different payload is handled.
- How concurrent requests with the same key are coalesced.
- Retention duration for outcomes and behavior after key expiration.
- What state the client receives if the operation is still running or outcome is undetermined.

An idempotency key does not replace budget invariants. Two different keys can still request an excessive total amount; both must undergo the same checks and reservation.

### 7.3. Payment Systems Are Outside Internal Transactions

An atomic commit in an internal database does not automatically cover a network call to a payment provider. The design must ensure execution intent is durably persisted, calls are identified, outcomes can be reconciled, and retries do not create duplicate refunds per integration contract.

Persisting intent alongside the transaction, such as via a transactional outbox, helps avoid losing work to dispatch. It does not by itself guarantee exactly-once effects at an external system. Integration-side idempotency semantics, outcome verification, and handling of undetermined states are still required.

Duplicate, late, or out-of-order callbacks must be handled consistently. Event deduplication keys must be scoped appropriately to provider and integration account; an already-processed event must not credit funds again. Stale events must not regress a succeeded state back to pending.

## 8. Authoritative Data and Trust Boundaries

### 8.1. The Server Decides Values and Eligibility

Clients may propose products, quantities, promo codes, or requested refund amounts. The server must compute and verify business-impacting values from authoritative sources.

Fields that must typically not be trusted directly from the client include final price, paid amount, approved discount, balance, approved status, staff role, and promo eligibility. Client-side signing or encryption does not prove data remains valid if business conditions have changed.

If prices or conditions can change between viewing and confirmation, define price locking, quote versioning, validity windows, and expired quote handling. Do not let clients keep using stale terms indefinitely merely because they once received them from the server.

### 8.2. Permissions Bind to Action and Current State

Authorization checks must cover subject, tenant, object, action type, and state. A user permitted to view an order is not automatically permitted to change the refund destination; someone permitted to create a request is not automatically permitted to approve it.

Public APIs, internal APIs, support tools, and batch jobs must enforce the same business invariants. They may use different roles but must not create direct update paths that bypass budget or state machine controls.

When acting on behalf of someone, audit logs must distinguish the executing service identity from the delegating human identity. Do not use shared technical accounts in ways that obscure who requested sensitive operations.

### 8.3. Verifying External Events

Webhooks must have their source verified per integration contract. Thereafter, the system must still match transaction ID, amount, currency, and linkage to the internal object. A notification from a valid source that does not match the transaction must not automatically alter another order's ledger.

Transaction tenant and ownership must be looked up from trusted internal mappings, not solely from self-declared fields in the payload. Valid callbacks must also obey duplicate-processing prevention and out-of-order transition rules.

### 8.4. Time and Configuration Are Also Business Inputs

Expiration conditions must rely on a system-designated clock or time source with clear time zone and window boundaries. Do not use user device time as the final basis for granting benefits.

Policy versions must be preserved when decisions depend on timing. For example, one may apply promo terms locked at purchase time or terms at refund request time; the organization must choose and document this clearly rather than letting services choose differently.

## 9. Applying the Same Thinking to Promotions and Entitlements

The refund example illustrates the role of budgets and state. For offers and promotions, specify at least four constraint groups:

1. **Eligibility:** eligible products, account types, source events, and timing.
2. **Usage scope:** per order, account, organization, or a clearly defined entitlement unit.
3. **Aggregate limits:** campaign redemption count or budget value.
4. **Combinability:** which offers stack, calculation order, and final value cap.

For example, a campaign has at most 1,000 redemptions and each eligible account may use it once. If the system counts only completed orders, orders holding the promo can push committed redemptions over budget. Define reservation, usage confirmation, and release on cancellation, similar to budget management in the refund example.

An invariant might be:

```text
confirmed redemptions + active valid holds ≤ 1,000
```

At the same time, the uniqueness constraint on the entitlement unit must hold under concurrent load. Checking "code unused" via a query prior to order creation is insufficient to prove that.

For loyalty points, define source events and relationships to cancellations or refunds. A duplicate payment callback must not award points twice. On refund, points to claw back must follow approved policy; do not assume the user has not spent the points yet.

If a product needs limits per individual rather than per account, define a valid identification basis and its reliability. Sharing an IP address does not prove the same person; multiple accounts also do not prove a violation. Linkage signals should be used per risk policy with appropriate data and access controls.

## 10. Controlling Velocity, Accumulation, and Abuse Cost

Value-conserving invariants prevent disallowed outcomes, but may not prevent a valid workflow from being used at harmful volume. Additional limits and behavioral controls may be needed.

| Control | Purpose | What Must Be Specified |
|---|---|---|
| Rate limits | Limit operation volume within a window | Subject, window, counting point, and response when exceeded |
| Cumulative limits | Control total value or benefits | Aggregation method, posting time, and handling of pending items |
| Concurrency limits | Reduce impact of many simultaneous jobs | Work unit and resource occupation lifecycle |
| Resource hold duration | Avoid indefinite holds on stock or benefits | Start point, expiration, and safe release |
| Step-up verification | Reduce risk before sensitive operations | Trigger signals, methods, and decision deadlines |
| Manual review | Handle cases lacking sufficient evidence | Queue, authorized reviewers, SLA, and status returned to user |

Limit keys must fit the threat scenario. IP-based limits can assist as one layer but do not replace limits by tenant or affected asset. Account-based limits also do not cover all multi-identity scenarios.

Do not let anti-abuse controls create a new harm vector. For example, allowing someone who merely knows another user's account ID to lock that account long-term is a risk requiring analysis. Decisions to step up verification, hold requests for review, or reject must have appropriate scope, duration, and resolution paths.

Suspicious signals should not automatically become conclusive proof. Requirements must distinguish rejections due to invariant violations from decisions based on potentially fallible risk models or rules. For the latter, define appeal/review, intervention authority, and reason trails.

## 11. Logging, Detection, and Recovery

### 11.1. Structured Business Decision Logging

Standard HTTP logs may show endpoints and response codes but lack business rationale. A decision record should capture appropriate fields:

- Operation code, object ID, and tenant within storable scope.
- Acting identity, delegated identity, and effective role.
- Before state, after state, object version, and policy version.
- Evaluated rules, accept/reject outcome, and reason code.
- Necessary business values, such as amount and currency, per data policy.
- Properly protected idempotency key or reference, integration transaction ID, and correlation ID.
- Decision timestamp, approver, and reconciliation evidence where relevant.

Do not log tokens, passwords, or full sensitive payment data merely for investigation convenience. Logs and ledgers serve different purposes: audit explains who decided what, whereas the ledger records authoritative business values. Do not treat an isolated log line as a substitute for consistent financial updates.

Permission to modify or delete audit logs must be controlled per policy. Specifications must also state behavior when mandatory evidence cannot be recorded: reject the operation or use a designed durable mechanism, rather than silently ignoring it.

### 11.2. Business-Meaningful Detection

Useful signals can include many requests near approval thresholds, repeated post-approval content edits, unusual duplicate callbacks, high volumes of undetermined outcomes, or attempts to execute from invalid states.

Each signal needs scope, window, source data, owner, and follow-up action. Do not assume every violation reflects malicious intent; integration bugs or product changes can produce similar patterns.

Metrics should clearly separate:

- Requests rejected by each deterministic invariant.
- Requests held for risk evaluation and review wait times.
- Items with undetermined outcomes, total reserved value, and backlog age.
- Discrepancies between internal state and external integrators via reconciliation.
- Blocked cases later verified as legitimate, with reviewed sample sets.

Do not label the total amount across rejected requests as "fraud prevented" without basis. The same operation may be retried many times; not every blocked request would have caused actual loss.

### 11.3. Controlled Recovery and Intervention

When discrepancies are detected, a process is needed to isolate scope, halt affected operation types if necessary, reconcile evidence, and restore state. Do not directly edit totals or counters to make them "look right" while bypassing source transactions.

Compensating operations must have authorization, rationale, reference to the original event, and duplicate-execution prevention. Having remediation permissions must not create a path bypassing all budget or audit controls.

`OUTCOME_UNKNOWN` items require an owner and review deadline. This deadline serves to escalate handling; it does not by itself prove it is safe to release reserved funds. Changing budgets still requires evidence per integration and business contracts.

## 12. Illustrative Security Requirements Set

The requirements below use the single-currency refund model from earlier sections. These are specification examples, not a universal financial policy for all systems.

| ID | Requirement | Key Acceptance Evidence |
|---|---|---|
| BL-01 | Server must determine tenant, object permissions, refund basis `C`, currency, and current state from authoritative sources | Requests with conflicting self-declared values do not alter authoritative data |
| BL-02 | Within modeled transactions, `R + P` must not exceed `C`; budget check and reservation must be an atomic decision within the commit boundary | Multiple concurrent requests with total exceeding budget |
| BL-03 | Only published state transitions may execute; every mutating call path must obey the same conditions | Direct calls to execution API, support API, and background jobs in invalid states |
| BL-04 | Approval must bind to exact content revision; disallow direct edits to sensitive fields on approved requests to inherit prior approval | Changing amount, currency, order, or recipient after approval |
| BL-05 | In workflows requiring separation of duties, creator must not self-approve per chosen authoritative identity | Using two roles or two sessions of the same identity |
| BL-06 | Same idempotency key within published scope does not create a second refund; same key with different content is rejected per contract | Sequential and concurrent retries, including when prior response is lost |
| BL-07 | Integration timeout does not mark refund failed and does not automatically release `P`; undetermined outcomes must be reconciled | External party succeeds while response is lost |
| BL-08 | Callbacks must have verified source and matched transaction; duplicate or out-of-order processing does not increment `R` again or regress state | Duplicate, late, mismatched-reference, and invalid callbacks |
| BL-09 | Transitioning from reservation to success or release must consistently update internal state and budget without creating a window for a new item to reuse the same value | Failures between update steps and worker restarts |
| BL-10 | Decisions on approval, execution, rejection, reconciliation, and intervention must be audited per policy; sensitive data must be restricted | Reconciling audit against transactions and checking read, edit, and export permissions |
| BL-11 | Business exceptions must have scope, approver, expiration, and revocation mechanisms; do not bypass foundational financial invariants | Expired exceptions, unauthorized config edits, and operational actions |

Parameters of the idempotency contract, evidence retention windows, audit read permissions, and reconciliation schedules must be finalized per product. If not finalized, mark them as open items in the implementation specification rather than hiding them behind phrases like "retain long enough" or "check periodically."

## 13. Acceptance Criteria and Test Data

### 13.1. Two Requests Exceeding Budget Together

```gherkin
Given an order with C = 1,000,000, R = 200,000 and P = 0
And two distinct proposals both request a refund of 500,000 in the same currency
And all other authorization and approval conditions are valid
When both approval operations reach the budget check simultaneously
Then at most one proposal is accepted to reserve 500,000
And the other proposal is not dispatched for execution as an approved item
And R + P does not exceed 1,000,000
And decisions of both operations can be reconciled via evidence
```

Use synchronization points so two threads genuinely compete for budget. Simply sending two requests sequentially does not prove invariant preservation under race conditions. Verify both internal data and actual requests sent to the integrator.

### 13.2. Retrying the Same Operation

```gherkin
Given a refund request for 500,000 with an idempotency key scoped to tenant A
When the client resends the same key and same payload multiple times
Then calls reference the same business operation
And no additional reservation or refund is created

When the client reuses the same key but changes the amount to 600,000
Then the system rejects the content conflict per contract
And data of the original operation is unchanged
```

Repeat with concurrent requests and dropped initial responses. Using a new key for a different proposal must still undergo budget check BL-02; idempotency is not permission to bypass aggregate limits.

### 13.3. Modifying Content After Approval

```gherkin
Given an approved proposal with a defined amount, destination, and revision
When the client requests direct modification of a sensitive field on the approved proposal
Then the edit is rejected per BL-04
And the old approval still references only the original content
And changing content requires creating a new revision or proposal per workflow
```

If the product allows modification via a separate workflow, criteria must describe invalidating approval and safely handling reservations. Do not merely verify that the edit button is hidden in the UI.

### 13.4. Step Skipping and Self-Approval

Create a proposal in `PENDING_REVIEW`, then call the execution API directly using an ineligible user or service. The result must produce no financial impact and must not transition straight to `EXECUTING`.

With separation-of-duties policy, attempt approval using another session of the same identity that created the request. The action must still be rejected. Then test a valid approver, a recalled proposal, and a stale version to prove decisions rely on current state.

### 13.5. Timeout and Late Callback

Hold the payment provider's response while the provider has recorded the refund as succeeded. The internal system must transition to or maintain an undetermined state per contract and retain the amount in `P`.

Send a valid callback twice afterward. After processing, the amount must move from `P` to `R` only once. Sending an older event afterward must not regress state or reopen budget. Invalid callbacks or those belonging to other transactions must not affect this refund.

### 13.6. Failures Between Internal Update and External Execution

Scenarios to include:

1. Writing reservation fails prior to committing the internal transaction.
2. Internal transaction committed, but worker has not yet sent the external request.
3. External party processed it, but outcome is not yet recorded internally.
4. Worker restarts and picks up the same job again.
5. Mandatory audit cannot be written via the chosen mechanism.

Outcomes must follow contract: never dispatch an unfunded item, never lose committed intent, never create duplicate effects, and never treat undetermined state as confirmed failure. Reconcile ledger, request state, durable jobs, and integrator transactions.

### 13.7. Boundary and Alternate Entry-Point Testing

Include zero, negative, representation-overflowing amounts, differing currencies, rounding boundaries, exact remaining budget, and one minor unit over budget. Verify rules based on published monetary representations, not just displayed data.

Repeat core invariants across mobile APIs, support tools, imports, and relevant background jobs. Include cross-tenant cases, altered object IDs, and permissions revoked per policy. One unchecked call path can compromise the assurance of the entire workflow.

## 14. Tracing Requirements to Architecture and Development Lifecycle

| Abuse Case | Related Requirements | Enforcement Point to Identify | Test Evidence |
|---|---|---|---|
| Two refunds sharing the same budget | BL-02, BL-09 | Reservation transaction and internal ledger | Concurrent execution schedule and `R + P` sum |
| Self-elevation or tenant switching | BL-01, BL-03, BL-05 | Identity layer, authorization, and business service | Unauthorized requests across every entry point |
| Changing content after approval | BL-04 | Proposal revision and execution start step | Comparing approved content against executed content |
| Retries creating extra refunds | BL-06, BL-07 | Idempotency store, worker, and integration | One source operation, one effect per contract |
| Duplicate callbacks inflating refund total | BL-08, BL-09 | Callback verification, deduplication, and state update | Duplicate and out-of-order events |
| Editing data to hide discrepancies | BL-10, BL-11 | Audit authorization, reconciliation, and intervention actions | Change trail and access controls |

During analysis, work with business process owners to determine what is truly disallowed. Do not infer critical rules solely from how the current UI behaves.

During design, specify state representations, invariants, data sources, and transaction boundaries. For actions across external systems, describe network errors, undetermined outcomes, and reconciliation rather than only the happy path.

During implementation and acceptance, link requirement IDs to checkpoints, data updates, and test cases. Negative scenarios, action sequences, and concurrent execution must be verified alongside valid use cases.

During operations, maintain audits, reconciliation schedules, backlog owners, and exception policies. When adding promotions, changing refund rules, adding currencies, or opening new APIs, re-evaluate invariants and abuse cases. A small business change can render old controls insufficient.

## 15. Common Specification Pitfalls

| Error-Prone Specification | Problem | How to Clarify |
|---|---|---|
| "User is logged in so can refund" | Ignores object permissions and current conditions | Specify subject, object, state, and budget |
| "Hiding the button is enough" | API can still be called directly | Enforce conditions server-side on all mutating paths |
| "Check amount before updating" | Leaves concurrency gap for simultaneous transactions | Preserve invariant via consistent check-and-record decision |
| "Each request has its own key so it is safe" | Different keys can still exceed total funds | Combine idempotency with resource or value invariants |
| "Timeout returns budget" | External party may have succeeded | Hold undetermined state and reconcile |
| "Once approved, any content can use it" | Approval gets shifted to another object | Bind approval to exact revision and sensitive fields |
| "Two accounts mean two people" | Separation of duties may exist only on paper | Choose authoritative identity aligned with policy |
| "Minute-by-minute aggregation blocks overspending" | Observed metrics may lag behind execution decisions | Use consistent authoritative data for business admission |
| "Valid callback source means credit immediately" | May be duplicate, wrong transaction, or out of order | Verify, match, and update state per rules |
| "Support staff can edit directly to fix issues" | Creates control bypass and loses trail | Use authorized intervention operations with references and audit |

## 16. Self-Check Exercise

A retail system allows customers to submit a refund amount along with an order. The server checks that the caller owns the order and the amount is less than the paid total. The system does not count in-flight items, allows staff to change the payout destination after approval, and automatically releases budget after waiting 30 seconds on the payment provider. Callbacks update the refunded total by directly adding the received amount.

Perform the following tasks:

1. Write at least four abuse cases based on assets and action sequences.
2. Define `C`, `R`, `P`, and the authoritative source for each quantity.
3. Build a state machine, transition conditions, and budget reservation point.
4. Write requirements for content approval, separation of duties, and data modification permissions.
5. Specify idempotency, duplicate callbacks, and undetermined outcomes.
6. Write one concurrency test and one test where the response is lost while the payment provider succeeded.
7. Identify audit records, reconciliation data, and the party responsible for handling backlogs.

A complete solution must preserve value invariants, action permissions, and state semantics in both happy paths and failure scenarios. Security requirements for business logic are valuable when disallowed business outcomes are clearly described and there is verification evidence that every execution path maintains those constraints.
