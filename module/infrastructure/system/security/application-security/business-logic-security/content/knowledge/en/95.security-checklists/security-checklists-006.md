# Release review checklist — Business logic security

## 1. Purpose of the release review

A release review is the checkpoint before putting a change into production. For business logic security, the central question is: **after this change, will the system still uphold business rules when callers deliberately operate outside the intended flow?**

An API returning the right HTTP status code, a UI working smoothly, or standard happy-path tests passing does not suffice to answer that question. Users can submit their own requests, swap object identifiers, replay older steps, send two operations concurrently, or hold a request from a prior version and replay it post-deployment.

This checklist evaluates changes within the business logic security module: protecting approval workflows, pricing and limits, object-level authorization, state transitions, transactions, idempotency, and both synchronous and asynchronous processing paths. It does not replace business sign-off or the organization's overall release process.

**The required output** is an evidence-backed decision: approved for release, approved for release with signed-off restrictions, or blocked until specific issues are resolved.

## 2. When must the checklist be used?

Apply the checklist when releasing a change that can affect execution preconditions or business outcomes, even if the change does not directly edit security-check code.

Examples:

- Adding APIs to approve, cancel, pay, refund, or export data.
- Changing calculations for prices, discounts, fees, limits, or promo eligibility.
- Adding roles, object sharing, ownership transfers, or multi-tenant support.
- Changing transactions, locks, concurrency handling, caches, or data-reading paths.
- Moving processing to queues; adding retries, webhooks, or scheduled jobs.
- Modifying schemas, migrating data, toggling feature flags, or changing business configs.

Evaluate proportionally to the change's impact. An inapplicable item may be marked **N/A**, but it must state a reason tied to actual scope. Never skip the entire checklist merely because a release is labeled a "minor fix."

## 3. Input dossier and how to record evidence

Before the review session, prepare a description of the change, diagrams of affected flows, rules to preserve, and corresponding test results. Each checklist item should have a tracking entry like this:

| Field | What to record |
| --- | --- |
| Check item | Item ID and the rule being controlled |
| Scope | Related endpoints, commands, workers, webhooks, or data |
| Result | PASS, FAIL, or N/A |
| Evidence | Internal links to changes, test results, sanitized logs, or reports |
| Owner | Person able to explain and resolve findings |
| Open items | Closure criteria, deadline, and approver if an exception exists |

PASS must demonstrate both expected behavior and post-action data state. A UI error screenshot does not prove balances, inventory, or approval status did not change underneath.

Good evidence typically includes:

1. Initial state and actor identity.
2. Submitted request or sequence of actions.
3. Observed response.
4. Final state in the authoritative data source.
5. Side effects: messages, charges, emails, limit changes, or audit events.

Do not include access tokens, secret keys, full payment details, or unnecessary personal data in review records.

## 4. Running context example

Suppose the system has an order workflow:

~~~text
DRAFT -> SUBMITTED -> APPROVED -> PAYMENT_PENDING -> PAID -> FULFILLED
                      │                │
                      └─> CANCELLED    └─> PAYMENT_FAILED
~~~

This is a simplified diagram; cancellation, payment retry, and refund conditions must be specified separately. Never assume a transition is permitted simply because the state names look reasonable.

Example rules:

- Total amount must be computed by the server from authoritative data.
- Approvers must have permission for the exact order and exact tenant.
- Creators cannot self-approve if the process requires separation of duties.
- Editing approval-affecting fields invalidates prior approval.
- An order has at most one successful capture for its initial payment obligation.
- Total succeeded refunds plus reserved amounts for in-progress refund requests must not exceed the refundable amount.
- A rejected action must not leave behind partial business mutations.

These rules illustrate how to conduct reviews. The implementation team must document product-specific rules, including business-permitted exception cases.

## 5. Checklist A — Change scope and abusable surface

- [ ] **A1.** Listed all affected entry points: public APIs, internal APIs, admin UI, batches, imports, webhooks, queues, and scheduled jobs.
- [ ] **A2.** Described business assets to protect: funds, inventory, limits, approval authority, data, or promo entitlements.
- [ ] **A3.** Specified which fields are caller-supplied and which are server-determined.
- [ ] **A4.** Documented dependencies: pricing service, payment gateway, inventory, identity, authorization policy, and configuration.
- [ ] **A5.** Considered legacy paths still active during rollout and requests created prior to the release.
- [ ] **A6.** Obtained business owner confirmation for rule changes or exceptions.

**Verification question:** If a user bypasses the UI and calls APIs directly, what other paths remain to produce the same business effect?

A new endpoint checking all preconditions does not protect the entire workflow if legacy endpoints, imports, or workers still allow writing terminal states directly. Entry points may use different mechanisms, but all must uphold the corresponding rules.

## 6. Checklist B — Business invariants and authoritative data

A business invariant is a condition that must always hold at defined business boundaries. For asynchronous processing, clarify which conditions must hold immediately upon commit and which are eventually fulfilled, within what window, and via what recovery mechanism.

| ID | What to confirm | Appropriate evidence |
| --- | --- | --- |
| B1 | Every critical rule is written as a verifiable condition | Condition specs, input data, and enforcement boundaries |
| B2 | Server calculates or re-validates price, fees, tax, limits, and promo terms | Cases tampering with price, quantity, currency, or promo code in requests |
| B3 | Negative values, zero, huge values, and arithmetic precision follow rules | Boundary cases for quantity, amount, and rounding |
| B4 | Aggregate rules hold across multiple related records | Multiple refunds, multi-order promo uses, or total limit breaches |
| B5 | Changes to critical data invalidate prior decisions when required | Editing order post-approval or changing signed-off values |
| B6 | Dependency failures do not turn into unconditional acceptance | Timeouts or errors reading policy, pricing, or limits |
| B7 | Business configurations have access controls and validity checks | Bad config inputs or changing config mid-processing |

### Example: client-side price tampering

~~~json
{
  "orderId": "O-663",
  "quantity": 3,
  "unitPrice": 1,
  "approved": true,
  "total": 3
}
~~~

The review must determine whether the endpoint accepts fields like `unitPrice`, `approved`, or `total`. If the caller lacks authority over them, the server must reject or ignore them per explicit API contract, then pull price and status from authoritative sources.

If the product allows price overrides via special privilege, that is a distinct business action: it needs permission checks, scope, limits, and reason logging. Do not mix that capability into generic order-update APIs.

For time-limited quotes, confirm exactly when prices lock, how they expire, and what data binds to the quote. "Always fetch the latest price" can also be wrong if the business contract guarantees holding a price for a window.

## 7. Checklist C — State machine and approval workflow

- [ ] **C1.** List of states and permitted transition table exist.
- [ ] **C2.** Every transition defines actor, preconditions, and side effects.
- [ ] **C3.** Server verifies current state from an authoritative source.
- [ ] **C4.** No generic update API lets callers directly edit fields like `status`, `approvedBy`, `paidAt`, or `approvalVersion` outside permitted flows.
- [ ] **C5.** Impossible to skip steps, move backward, or replay a step to gain extra benefits.
- [ ] **C6.** Separation of duties is checked where applicable.
- [ ] **C7.** Approval binds to the exact version or content being approved.
- [ ] **C8.** Clear decisions exist for expired, revoked, or invalidated approvals.
- [ ] **C9.** Callbacks, workers, and admin tools follow the same state transition rules.
- [ ] **C10.** Two competing actions cannot both succeed when their outcomes are mutually exclusive.

Example transition table:

| Action | Source state | Additional conditions | Target state |
| --- | --- | --- | --- |
| Submit for approval | DRAFT | Required fields complete | SUBMITTED |
| Approve | SUBMITTED | Approval permission; separation of duties met | APPROVED |
| Initiate payment | APPROVED | Approval still valid; amount determined | PAYMENT_PENDING |
| Confirm payment | PAYMENT_PENDING | Valid event; matching transaction, amount, and currency | PAID |
| Fulfill | PAID | Eligible for fulfillment and effect not yet executed | FULFILLED |

**Case to prove:** requester submits order, someone else approves it, then requester edits quantity. Behavior must match the spec: either block the edit, or void approval and require re-approval. Never retain an old approval for new content the approver never reviewed.

## 8. Checklist D — Object-level, tenant-level, and action-level authorization

Authenticating callers only answers who they are. Release review must also confirm they are permitted to perform the specific action on the specific object in the current context.

- [ ] **D1.** Permissions are checked on the server for each business action.
- [ ] **D2.** Identifiers in paths, queries, bodies, and child records are verified for ownership or access scope.
- [ ] **D3.** Trusted tenant is derived from authenticated context and matched against the object; never trust an arbitrary client-supplied `tenantId`.
- [ ] **D4.** Generic roles such as "manager" do not automatically grant access to every object.
- [ ] **D5.** Field-level permission checks exist where sensitive attributes require separate authority.
- [ ] **D6.** Batches and imports verify each item; partial-success handling is clearly defined.
- [ ] **D7.** Temporary permissions, sharing, ownership transfers, and permission revocations have defined behavior.
- [ ] **D8.** Workers explicitly define whether they rely on recorded authorization or re-verify current permissions, per operation policy.
- [ ] **D9.** Denied access never leaks data or triggers unauthorized side effects.
- [ ] **D10.** Service accounts have appropriate scope; using a service account never bypasses business-context verification.

Minimum test matrix:

| Identity and target | Example to test |
| --- | --- |
| Owner, right tenant | Perform valid action on own order |
| Different user, same tenant | Swap ID to edit or read an unshared order |
| User with right role, wrong tenant | Approve another tenant's order |
| User whose permission was revoked | Replay action after revocation or ownership transfer |
| Read-only user | Attempt edit, approve, cancel, or refund |
| Service account | Send command missing context or targeting out-of-scope object |

Unpredictable IDs are not proof of authorization. Tests must use real IDs of objects the caller is not permitted to manipulate.

## 9. Checklist E — Transactions, concurrency, and consistency boundaries

A classic bug pattern is "read condition, see valid, then update" while another request modifies the condition in between. Checks that work in single requests can still fail when run concurrently.

- [ ] **E1.** Specified which data must change atomically within the same transaction.
- [ ] **E2.** Critical condition checks and updates are guarded by appropriate concurrency controls.
- [ ] **E3.** Conflict handling exists: reject, re-read and re-evaluate, or bounded retry.
- [ ] **E4.** Database constraints guard suitable rules such as unique records per business key.
- [ ] **E5.** Rules spanning multiple rows have dedicated protection; single-row checks are not treated as sufficient.
- [ ] **E6.** Do not rely on caches or lagged replicas for conditions needing immediate consistency.
- [ ] **E7.** Mid-flight failure tests prove no partial data remains after rollback.
- [ ] **E8.** External side effects have documented consistency and recovery strategies.
- [ ] **E9.** Retries never repeat irreversible side effects.
- [ ] **E10.** Locking mechanisms work properly across multiple instances, not just single-process in-memory locks.

### Example: two concurrent approvals

A conditional update can serve as part of the control mechanism:

~~~sql
UPDATE orders
SET status = 'APPROVED',
    approved_by = :actor_id,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version;
~~~

The application must inspect the updated row count. Zero rows means conditions no longer hold or the object is out of scope; never continue emitting side effects as if approval succeeded.

This SQL snippet does not replace permission checks or separation of duties. If conditions depend on other data, transactions, locks, or version controls must protect all relevant data per chosen rules.

### Example: two refund requests

A payment can be refunded at most 1,000,000 VND. Two 700,000 VND refund requests both read refunded amount as 0. If both check independently and write, total refunds can reach 1,400,000 VND.

Reviews need evidence that the system atomically reserves or updates the refund limit before creating external side effects. When a request fails, the reservation is released only after determining actual status; timeouts do not automatically prove the gateway did not refund.

## 10. Checklist F — Idempotency, replay, and duplicate requests

Idempotency for a business command ensures resending the same operation intent creates no extra unintended effects. It does not permit bypassing authentication, authorization, or business rules.

- [ ] **F1.** Identified which operations need anti-duplication: payment creation, refunds, promo claims, inventory deduction, or entitlement issuance.
- [ ] **F2.** Key scope binds to tenant, actor or appropriate permission scope, and operation type.
- [ ] **F3.** Same key with different payload is detected under defined normalization rules.
- [ ] **F4.** Claiming key ownership is atomic and works across multiple instances.
- [ ] **F5.** State model covers in-progress, succeeded, known failure, and unknown outcome.
- [ ] **F6.** Duplicates arriving while the first request is running have a defined response.
- [ ] **F7.** After crash or timeout, retries can retrieve the outcome or safely reconcile.
- [ ] **F8.** Key retention matches retry windows, late callbacks, and replay risks.
- [ ] **F9.** After key expiration, business rules still prevent invalid side effects.
- [ ] **F10.** Reading back old results still verifies current caller permissions.
- [ ] **F11.** Key rotation aimed at repeating one-time benefits is controlled.
- [ ] **F12.** Provider keys and business references are used properly in external calls.

Distinguish two protection layers:

| Layer | Scenario handled |
| --- | --- |
| Idempotency key | Client retries the same request after losing the response |
| Business rule or business unique key | Client intentionally uses a new key to repay the same obligation or re-claim benefits |

Same key with same payload may return the stored result per API contract. Same key with different payload must be handled as a conflict per contract rather than silently reusing a mismatched result.

Never rely solely on "save key after completion." Two requests can both miss the key, both create side effects, and then write outcomes. Similarly, saving a key in the database does not make external gateway calls atomic. Combine orchestration, provider keys where available, intermediate states, and reconciliation.

## 11. Checklist G — Workers, webhooks, and external side effects

- [ ] **G1.** Webhooks verify sender identity per integration mechanism; payloads are still matched against business data.
- [ ] **G2.** Duplicate events or callbacks produce no additional side effects.
- [ ] **G3.** Out-of-order or late events do not illegally roll back states.
- [ ] **G4.** Payment events match transaction, order, receiving account, amount, and currency per integration contract.
- [ ] **G5.** Workers verify conditions at execution time per defined policy.
- [ ] **G6.** Messages carry only necessary data; object IDs are never treated as authorization tickets.
- [ ] **G7.** Retries and dead-letter queue handling cannot infinitely recreate side effects.
- [ ] **G8.** Outbox, inbox, or equivalents have clear commit boundaries and deduplication.
- [ ] **G9.** Mechanism exists to locate and resolve unknown states when the external system received a request before the app saved the outcome.
- [ ] **G10.** Reconciliation, compensation, or message replay actions have appropriate permissions and audits.

An outbox helps persist business changes and publish intent in the same database transaction. Relays can still redeliver messages, so receivers need appropriate deduplication. Never cite "exactly once" as evidence without specifying the exact boundaries where that guarantee actually holds.

A mandatory review scenario: payment gateway collected funds, application timed out before receiving the response. Safe behavior must distinguish "unknown outcome" from "payment failed," then query or reconcile before creating a new collection attempt.

## 12. Checklist H — Testing logic abuse scenarios

Every critical rule needs both valid cases and deliberate violation cases. When concurrency is involved, evidence must show requests truly overlapping at the contention point; firing two requests sequentially quickly does not prove it.

| Scenario | How to trigger | What to observe |
| --- | --- | --- |
| Skip approval step | Call payment or fulfillment directly from DRAFT | Rejected; state and side effects unchanged |
| Price tampering | Change price, total, or discount percentage in request | Decision uses authoritative rules and data sources |
| Object swap | Change order ID, line ID, or parent ID | No out-of-scope read or mutation |
| Self-approval | Requester calls approve command when prohibited | Rejected and no approval saved |
| Post-approval edit | Modify approved content | Blocked or requires re-approval per spec |
| Duplicate send | Same key, same payload, run concurrently | One business effect; contract-compliant responses |
| Key conflict | Same key, different amount or target | Conflict detected |
| Key rotation | Multiple keys for a one-time benefit | Business rule still prevents extra grants |
| Limit race | Two requests consume the final limit slice simultaneously | Total usage or reservation does not exceed limit |
| Cancel and pay | Two actions racing on the same order | Outcome matches policy; no contradictory state |
| Permission revoked | Enqueue job then revoke permission before worker runs | Behavior matches task's permission policy |
| Stale callback | Resend success event after cancel or refund | Does not roll back state or re-grant benefits |
| Lost response | Trigger effect then drop connection | Retry retrieves or reconciles outcome without doubling |
| Mid-transaction failure | Inject failure after partial updates | Transactional data rolls back cleanly |
| Post-commit failure | Inject failure before message delivery | Processing intent stays durable and resumable |
| Mixed-version rollout | Requests hit old and new app versions | No bypass path around new rules |

### What to inspect beyond HTTP responses

- Business record counts and final states.
- Total captured, refunded, or reserved amounts.
- Remaining inventory and limits.
- Actual messages, entitlements, or fulfillment orders created.
- Audit events linkable to actor and action.
- Ability to resume processing after a process restart.

Use authorized test data and environments, especially when integrations could trigger real charges or effects. Release records must separate live-sandbox evidence from mock results; mocks do not fully prove provider retry behavior.

## 13. Checklist I — Migrations, feature flags, and deployment compatibility

- [ ] **I1.** Existing data satisfies new invariants or has a clear migration, quarantine, or rejection plan.
- [ ] **I2.** Migrations and backfills do not blindly validate already-violating states.
- [ ] **I3.** Handling exists for objects mid-workflow during deployment.
- [ ] **I4.** Coexisting application versions do not write data violating each other's rules.
- [ ] **I5.** Legacy workers, old messages, and old cron schedules are accounted for.
- [ ] **I6.** Enabling or disabling a feature flag does not create a bypass around mandatory checks.
- [ ] **I7.** Default config when missing or failing to load is defined for each sensitive action.
- [ ] **I8.** Application rollback plans consider reading data and states created by the new version.
- [ ] **I9.** Irreversible actions have pause, reconciliation, or compensation plans.
- [ ] **I10.** Permission and operational config changes have accountable owners.

**Example:** the new version requires persisting `approvalVersion`, while the old version permits payment simply upon seeing `status = APPROVED`. During mixed-version coexistence, requests hitting old instances could bypass the new invariant.

The release plan must close that transition gap, such as deploying compatibility checks first, migrating data per confirmed rules, and only then enabling behavior relying on the new invariant. Specifics depend on the system; what must be proven is the absence of a rule-bypass window.

Code rollback does not automatically refund captured money, recall shipped goods, or revoke granted entitlements. Review records must separate technically reversible operations from business side effects requiring reconciliation or compensation.

## 14. Checklist J — Observability, kill switches, and incident response

- [ ] **J1.** Audits record actor, tenant, object, action, timestamp, and outcome; references link all steps.
- [ ] **J2.** Critical state changes have appropriate trails, including before and after values where needed.
- [ ] **J3.** Denials from unauthorized access, invalid state, version conflicts, or idempotency conflicts are recorded.
- [ ] **J4.** Metrics detect violated invariants and duplicate side effects.
- [ ] **J5.** Alerts specify thresholds, measurement windows, and concrete recipients.
- [ ] **J6.** Ability to pause damaging actions, along with procedures for in-flight requests.
- [ ] **J7.** Ability to identify affected objects and reconcile against external systems.
- [ ] **J8.** Access to logs, audits, and data-correction tools is controlled.
- [ ] **J9.** Sensitive data in logs is minimized and masked appropriately.
- [ ] **J10.** Runbooks list owners, how to halt, how to recover, and re-enabling criteria.

Useful signals:

| Signal | Investigation meaning |
| --- | --- |
| Repeated rejected state transitions on the same object | Possible step-skipping attempts, buggy client, or out-of-order callbacks |
| One idempotency key paired with multiple payloads | Possible abuse or client bug |
| Refunded plus reserved total exceeds allowed amount | Invariant likely breached |
| Multiple successful captures for the same obligation | Possible duplicate side effects needing pause and reconciliation |
| Jobs stuck in unknown state too long | Requires reconciliation or runbook intervention |
| Spike in rejected cross-tenant accesses | Possible permission probing or integration bug |

A single signal does not establish attack root cause. Monitoring aids detection and response; it does not replace preventing violations before commit or before emitting external effects.

## 15. Release decision rules

Decisions are based on impact severity and available evidence, not on the count of checked boxes.

### Block release

Block when any release-scoped issue remains among the following:

- Unspecified invariants for high-impact actions.
- Any path allowing approval bypass, unauthorized price tampering, or cross-object/cross-tenant manipulation.
- Potential to exceed limits, double-charge, or double-grant entitlements.
- Known race conditions capable of breaking business rules.
- Inability to handle retries after unknown-outcome states.
- Migrations, rollbacks, or mixed-version rollouts creating control bypasses.
- Missing evidence for a critical control the release relies upon.

Never use a "known risk" note to turn a critical flaw into PASS.

### Release with approved restrictions

Consider only when the risky portion is isolated by a control that truly prevents its effects, and the enabled portion still satisfies all mandatory rules.

Example: disabling a new refund endpoint while releasing history viewing, while verifying every path to that endpoint is blocked server-side. Simply hiding a UI button does not isolate functionality.

Document restriction scope, authorized approver, expiration date, monitoring plan, and re-enabling criteria. If the organization lacks a proper exception approval process, keep that portion blocked.

### Approved for release

May proceed when:

- Applicable items have adequate evidence.
- Zero release-blocking findings remain.
- N/A items have reasons verified by accountable owners.
- Deployment, monitoring, pause, and recovery rules are concrete enough to operate.
- Business, technical, and relevant stakeholders have signed off per organizational process.

## 16. Release review record template

~~~text
Release / change ID:
Feature scope:
Affected business flows and data:
Business owner:
Technical owner:
Operations owner:

Critical invariants:
- Condition description:
- Boundary to guarantee:
- Protection mechanism:
- Evidence:

Object-level and tenant-level permissions:
New or modified state transitions:
Transactions and concurrency controls:
Idempotency, duplicate callbacks, and unknown outcomes:
External side effects and reconciliation plan:
Migrations, version coexistence, and rollback:

Results across groups A–J:
- PASS:
- FAIL:
- N/A and reasons:

Release-blocking findings:
- Issue:
- Business impact:
- Owner:
- Closure criteria:

Approved restrictions or exceptions, if any:
- Scope:
- Effect-prevention control:
- Approver:
- Expiration:
- Re-enabling criteria:

Rollout plan and monitoring metrics:
Halt conditions:
Alert recipients:
Handling for in-flight requests:
Reconciliation or compensation plan:

Decision:
Decision maker:
Timestamp:
Evidence links:
~~~

## 17. Example review conclusion for a refund change

**Change:** add a partial-refund API processed via a worker.

**Findings:** idempotency keys worked for identical requests, but two requests using different keys could both pass the remaining-refundable-amount check. Furthermore, the worker marked refunds failed immediately upon payment gateway timeouts.

**Decision:** block release of the new refund feature.

**Criteria to reconsider:**

1. Implement atomic reservation of refund limits, including in-flight requests.
2. Two concurrent requests cannot push total refunded plus reserved over the permitted amount.
3. Timeouts persist as unknown outcomes and enter a reconciliation flow.
4. Retries after crashes do not produce a second refund side effect.
5. Evidence covers object-level permission tests, duplicate callbacks, and late callbacks.
6. Backlog monitoring metrics, reconciliation tooling, and accountable incident owners exist.

This example shows why checking "has transactions" and "has idempotency" is insufficient. Reviews must tie each mechanism to the rule it protects and the scenarios that could break it.

## 18. Common mistakes when using the checklist

| Review mistake | Proper approach |
| --- | --- |
| Inspecting only the UI | Send out-of-order and unauthorized requests directly |
| Checking only roles | Also test objects, tenants, actions, and context |
| Reading validation code only | Cross-check persistent data results and side effects |
| Testing requests sequentially only | Test concurrent requests at the contention point |
| Assuming idempotency solves all duplicates | Verify both request keys and business-level uniqueness rules |
| Treating timeouts as definite failures | Record unknown outcomes and reconcile |
| Considering only code rollback | Account for new data, in-flight messages, and external effects |
| Marking N/A without reason | Tie reasons to scope and identify the verifier |
| Using alerts to accept broken invariants | Fix or isolate the violating path before enabling |
| Using a rigid fixed checklist for every release | Tailor items to scope and add scenarios from the specific change |

A useful release review enables others to answer three questions with evidence: which rules must hold, who or what scenario could break them, and which mechanisms are proven to uphold them within the release scope.
