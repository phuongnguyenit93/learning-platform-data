# New feature security checklist

## 1. Purpose and how to use it

A new feature can authenticate users properly, validate all input formats thoroughly, and still allow fraud. For example, a buyer submits a lower price, a requester self-approves a request, a staff member refunds more than the collected amount, or two concurrent requests spend the same balance. These are business logic security vulnerabilities: the system permits an outcome that violates the rules the business must protect.

This checklist is used when designing, implementing, and testing a new feature within the scope of **Business Logic Security**. The goal is to turn business requirements into conditions that the server actually enforces, even when the caller bypasses the UI, changes the operation order, replays API calls, or sends multiple concurrent requests.

The checklist does not replace business analysis. Every item marked complete must be tied to a specific rule, an enforcement location, and test evidence. A checkmark without evidence is not enough to conclude that a feature is secure.

### 1.1. Information to record for each feature

| Item | Questions to answer |
|---|---|
| Feature and action | Is the user placing an order, approving an expense, changing a plan, transferring funds, or issuing a refund? |
| Protected assets | Funds, inventory, limits, entitlements, customer data, or approval state? |
| Actors | Who is allowed to act, under which organization, with what role and relationship to the resource? |
| Trust boundaries | Which data comes from the browser, mobile app, another service, or a partner callback? |
| Business invariants | What must always remain true before and after the action completes? |
| State flow | Which state transitions are valid, performed by whom, and under what conditions? |
| Atomic scope | Which changes must succeed together or fail together? |
| External side effects | Does it call a payment gateway, ship goods, grant access, or emit events? |
| Owners and evidence | Who confirms the rules, who implements them, and which tests prove the rules hold? |

### 1.2. Marking conventions

- `[ ]`: incomplete or no evidence yet.
- `[x]`: applied and backed by verifiable evidence.
- `N/A — reason`: not applicable, with explanation and approver.

Do not mark `N/A` simply because the UI does not expose the corresponding action. An abuser can call the endpoint directly, use an older API version, or act through another flow.

## 2. Running example: refund request with approval

Suppose the system allows a staff member to create a refund request for a paid order. The approver must be different from the requester. Once approved, the system creates a refund command and sends it to the payment gateway.

Several rules must be protected:

1. The actor has permission for the exact order and the exact organization.
2. Only eligible orders can have a refund request created.
3. The refund amount must be positive and in the same currency as the original transaction.
4. The total refunded amount plus amounts currently reserved for refunds must not exceed the captured amount.
5. The requester must not self-approve, even if they hold both roles simultaneously.
6. The amount, original transaction, and beneficiary must not be silently altered after approval.
7. One refund action must produce at most one financial effect within the deduplication guarantee.
8. A partner timeout must not automatically be interpreted as a failed refund.

For a transaction with a captured amount `capturedAmount`, the limit condition can be expressed as:

```text
refundedAmount >= 0
reservedRefundAmount >= 0

refundedAmount + reservedRefundAmount <= capturedAmount

When reserving funds for a new request with amount:
amount > 0
refundedAmount + reservedRefundAmount + amount <= capturedAmount
```

`reservedRefundAmount` is the total amount of requests that have claimed part of the limit but have not yet finished. You must clearly define which states count toward this total. If only completed refunds are counted, two in-flight requests can both pass the check and both issue refunds.

The rules above are illustrative. Each product must define how to handle partial payments, multiple captures, fees, disputes, and exchange rates if those cases are within the feature's scope.

## 3. Scope and abuse model checklist

- [ ] Identified all entry points for the feature: UI, REST APIs, background jobs, imports, webhooks, admin tools, and still-supported API versions.
- [ ] Listed assets that could be stolen or manipulated.
- [ ] Described actors with incentive to abuse: customers, employees, compromised accounts, or integrated services.
- [ ] Distinguished a single valid operation from a sequence of operations that becomes harmful when combined.
- [ ] Considered calling the final step directly, skipping preparation steps, or reversing the call order.
- [ ] Considered using stale data, holding multiple sessions, changing roles, or switching organizations between steps.
- [ ] Determined the potential loss that could occur before the system detects it.
- [ ] Documented assumptions that must be enforced technically.

A useful way to write an abuse scenario:

> As a staff member with permission to create requests, I want to modify the request ID in the approval call to approve a request belonging to another organization; if successful, I can execute a refund outside my assigned scope.

This description identifies the actor, available capability, attack action, and impact. A statement like "need to test API security" is not specific enough to design protective controls.

## 4. Business invariants checklist

A **business invariant** is a business condition that must always remain true within a defined scope. Rules should be expressed in a verifiable form, rather than vague reminders such as "do not issue wrong refunds."

- [ ] Each invariant clearly specifies the target object, conditions, and relevant quantities.
- [ ] Rules cover boundary values: zero, negative, at the limit, over the limit, and expired.
- [ ] Money representation, units, and rounding rules are defined; binary floating-point numbers are not used directly to represent monetary values requiring exact precision.
- [ ] Authoritative data sources for calculating price, discount, tax, entitlements, or limits are explicitly identified.
- [ ] Invariants are checked on the server side for every data modification path.
- [ ] Critical rules are reinforced by appropriate data constraints if the database can express them.
- [ ] Rules involving multiple records, concurrent requests, or multiple services have been considered.
- [ ] When a rule cannot be verified due to a failed dependency, the system does not default to allowing value-creating actions.
- [ ] Business exceptions have their own conditions, permissions, and audit trails.

### 4.1. Turning vague requirements into verifiable conditions

| Vague requirement | Enforceable rule | Where to protect |
|---|---|---|
| Do not refund more than paid | Total refunded + reserved + new amount must not exceed captured amount | Limit update inside a transaction |
| Only managers can approve | Actor has approval permission on the resource and satisfies the requester-distinct rule | Authorization policy in the approve action |
| Do not edit approved requests | Changes to decision-affecting fields must be rejected or create a new version requiring re-approval | Edit API and approval flow |
| Do not refund twice | Each financial operation has a stable identifier and is deduplicated end-to-end across the flow | API, execution record, and partner integration |
| Only use valid promo codes | Valid actor, validity period, product scope, and usage limit | Pricing calculation and usage recording |

A single-row `CHECK` constraint can enforce a condition such as `amount > 0`. Conditions on a sum across multiple rows usually require additional update coordination, such as locking an aggregate record or performing a conditional update. Do not assume that a simple constraint protects all cross-record invariants.

## 5. Input data and server-determined values checklist

- [ ] APIs accept only the fields that the caller is actually allowed to choose.
- [ ] Requests are not mapped wholesale directly onto entities that contain permission, price, status, or approval result fields.
- [ ] Totals, final prices, discounts, and limits are calculated or verified from authoritative sources.
- [ ] Tenant, creator, and roles are derived from the authenticated context and server-side policy; client-sent values are only references to verify.
- [ ] Every referenced ID is checked for ownership/relationship: does the order belong to the customer, the line item to the order, and the transaction to that organization?
- [ ] Format validation is combined with business semantics validation.
- [ ] Unknown fields, duplicate fields, or ambiguous representations are handled under a consistent policy.
- [ ] Unit, currency, date/time, and rounding conversions have explicit rules.
- [ ] Quotes, operation tokens, or signed data are verified for proper scope, expiration, and reuse conditions.

For example, a request to create a refund request might contain:

```json
{
  "orderId": "ord-410",
  "amount": "250000",
  "currency": "VND",
  "reasonCode": "RETURN_ACCEPTED"
}
```

The server must still verify the order, original transaction, currency, and refundable balance. Fields such as `approvedBy`, `status`, `tenantId`, or `refundableBalance` must not become authoritative decisions merely because they appear in the JSON.

For purchasing features, if the client sends `unitPrice` for display or quote confirmation, the server needs a clear pricing policy. It can recalculate at order placement or use a quote bound to the product, actor, currency, and expiration. A valid signature only proves the data was not altered under the signing mechanism; it does not by itself prove the quote is still eligible for use.

## 6. State machine and approval checklist

A state machine helps describe valid states, but it is only useful when every action actually enforces the state transition conditions. Never let the client choose an arbitrary target state.

- [ ] Listed all states and the business meaning of each state.
- [ ] Each action has an allowed set of source states and target states.
- [ ] Each state transition has conditions on actor, data, limits, and timing.
- [ ] Approval steps cannot be bypassed by calling the execution API directly.
- [ ] The approver reviews and approves the exact version of the data that will be executed.
- [ ] Modifying critical data after approval invalidates the approval or is rejected.
- [ ] Defined behavior for duplicate requests, late-arriving requests, and actions on terminal states.
- [ ] Callbacks are only allowed to trigger defined state transitions.
- [ ] Established handling for unknown external outcomes and reconciliation.
- [ ] Admin, support, and recovery flows also adhere to state transition rules.

### 6.1. Sample state transition table

| Action | Source state | Key conditions | Target state |
|---|---|---|---|
| Submit request | `DRAFT` | Complete data, valid permission, eligible order | `PENDING_APPROVAL` |
| Approve | `PENDING_APPROVAL` | Different from requester, valid permission, matching version, limit reserved | `APPROVED` |
| Reject | `PENDING_APPROVAL` | Valid permission, policy-compliant reason | `REJECTED` |
| Create execution command | `APPROVED` | Reservation still valid, no existing command for it | `PROCESSING` |
| Confirm success | `PROCESSING` or `UNKNOWN` | Partner outcome verified and matches transaction | `SUCCEEDED` |
| Confirm non-execution | `PROCESSING` or `UNKNOWN` | Terminal evidence that no refund was created | `FAILED` |
| Record unknown outcome | `PROCESSING` | Timeout or inconclusive result | `UNKNOWN` |

In this example, limit reservation occurs upon approval. On success, the reserved amount is moved to the refunded total within the same atomic update. Only when there is definitive evidence of failure does the system release the reservation. While the outcome remains `UNKNOWN`, do not release the limit simply because an HTTP timeout occurred.

If a system chooses to reserve at a different step, it must clearly document when limits are claimed and released, expiration behavior, and the impact of in-flight requests. Do not mix two policies in the same flow.

### 6.2. Binding the approval decision

An approval decision can be bound to:

```text
requestId
requestVersion
amount
currency
sourcePaymentId
beneficiaryReference
requesterId
approverId
approvedAt
```

The field list must accurately reflect the data affecting the decision. If the amount or beneficiary changes and the decision remains usable, the system is allowing content changes after consent was granted.

## 7. Object-level and tenant-level authorization checklist

Role checks answer the question "what kind of permissions does this person have?" Object-level authorization must also answer "does that permission apply to this specific resource and this specific action?"

- [ ] Every read, create, edit, approve, cancel, and execute action has appropriate authorization checks.
- [ ] Authorization checks use the authenticated identity and relationship to the resource.
- [ ] Tenant scope is enforced in queries and checked on related resources.
- [ ] Considered ID substitution in URLs, query parameters, bodies, headers, and ID lists.
- [ ] Batch APIs check authorization per object and have a clear failure policy.
- [ ] View permission does not automatically grant edit or approval permission.
- [ ] Separation of duties between requester and approver is checked by identity, not solely by role name.
- [ ] Permissions are re-evaluated at sensitive actions if they can be revoked between steps.
- [ ] Background jobs receive sufficient business context and verify required conditions before execution.
- [ ] Admin or service accounts have clear scopes; actions beyond normal scope leave an audit trail.

Example check combining multiple conditions:

```text
canApprove(actor, refund) =
    actor belongs to refund's tenant
    AND actor has refund.approve permission on the resource scope
    AND actor.id differs from refund.requesterId
    AND refund is in PENDING_APPROVAL
    AND approved version matches current version
```

Unpredictable IDs reduce guessability, but they do not replace these checks. Someone can obtain a valid ID from history, logs, shared links, or readable data.

For ownership changes or transferring a resource to another organization, check both transfer-out and transfer-in permissions. Checking only the pre-transfer or post-transfer resource can leave a gap.

## 8. Transaction, concurrency, and TOCTOU checklist

**TOCTOU** is the gap between checking a condition and using the check result. For example: two requests both read a remaining refundable balance of 300,000 VND, and each reserves 200,000 VND.

- [ ] Condition reads and critical state writes are treated as a single unit.
- [ ] Identified constraints that can be broken when two requests run concurrently.
- [ ] Checks and updates are performed atomically using an appropriate mechanism.
- [ ] If using locks, all competing flows adhere to the chosen locking scope and lock order.
- [ ] If using optimistic locking, conflicts are detected and handled before creating external side effects.
- [ ] If retrying a transaction, all relevant conditions are re-read and re-evaluated.
- [ ] Unique constraints exist for business identifiers that must be unique.
- [ ] Caches or read replicas are not assumed to reflect the latest state for funding or authorization decisions.
- [ ] Failed actions do not leave behind partial records, limits, or states that violate business rules.
- [ ] Tested concurrency using multiple connections or processes under conditions close to production.

### 8.1. Conditional limit update

One approach is to store the refunded amount and reserved amount on the payment record and perform a conditional update. Illustrative SQL example with bound parameters:

```sql
UPDATE payment
SET reserved_refund_amount = reserved_refund_amount + :amount,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND status = 'CAPTURED'
  AND :amount > 0
  AND refunded_amount + reserved_refund_amount + :amount
      <= captured_amount;
```

Only when exactly one row is updated should the system proceed to record the corresponding reservation. Updating the limit, recording the reservation, transitioning the request state, and writing necessary events must belong to the same transaction; if any step fails, roll back everything.

This illustrates the limit reservation mechanism, not the entire approval function. The approval function must also check authorization, source state, and the request version. You can lock the request record before processing or use a conditional state transition to ensure two approval commands do not both claim limits for the same request.

Checking in Java and then calling `save()` does not automatically provide an equivalent guarantee. Lock effectiveness, isolation level, and ORM flush behavior must be verified against the actual implementation.

### 8.2. Cross-service side effects

Do not hold a database transaction open while waiting for a payment gateway in an attempt to simulate atomicity. A common pattern:

1. In a local transaction, create the refund command, reserve the limit, and write to an outbox.
2. A worker reads the outbox and sends the command with a stable deduplication identifier.
3. Record the verified outcome, then update the reservation and status.
4. Reconcile unknown outcomes; apply compensation according to business rules when needed.

An outbox ties local data changes to the intent to publish an event. It does not by itself prevent duplicate publishing or guarantee that external side effects happen only once. Consumers and partner integrations still need deduplication.

## 9. Idempotency, retry, and replay checklist

**Idempotency** is the ability to re-process the same operation without producing additional unintended business effects beyond the contract. It does not mean every request with identical content is the same operation.

- [ ] Specified which actions require idempotency: placing orders, charging, refunding, reserving inventory, or granting access.
- [ ] Idempotency keys are scoped appropriately by tenant, authenticated actor or client, and operation type.
- [ ] A key is bound to the business-meaningful content of the request.
- [ ] Same key with different content is rejected per the API contract.
- [ ] Two concurrent requests with the same key cannot both produce effects.
- [ ] Idempotency records are coordinated atomically with local business changes.
- [ ] Defined responses when an operation is in progress, succeeded, failed, or has an unknown outcome.
- [ ] Retries after a timeout have a way to retrieve the result or resume the exact prior operation.
- [ ] Key retention duration aligns with retry windows, reconciliation, and replay risk.
- [ ] Keys sent to external systems remain stable across retries of the same command.
- [ ] Business identifiers and unique constraints protect against key rotation aimed at repeating prohibited actions.
- [ ] Retrieving a prior result still checks current identity and permissions; a key must not become a ticket to read unauthorized data.

### 9.1. Sample handling contract

| Scenario | Behavior to define |
|---|---|
| New key, valid request | Record the operation and process within the chosen atomic scope |
| Same key, same content, in progress | Return in-progress status or a conflict response with retry guidance |
| Same key, same content, completed | Return the stored result per contract, after checking authorization |
| Same key, different content | Reject; do not interpret as a new operation |
| Timeout calling partner | Keep the old operation ID, query status, or resend per partner commitment |
| Key past retention period | Apply clearly documented policy; do not claim indefinite deduplication |

The request fingerprint should be computed from a canonical representation of the business data after valid parsing. Hashing raw JSON bytes may treat two equivalent field orderings as different payloads. Conversely, omitting the amount or beneficiary from the fingerprint may treat two distinct operations as the same one.

A client-supplied key is not proof of authorization. A replayed request must still go through authentication and required permission checks.

### 9.2. Idempotency differs from limit abuse prevention

If someone changes the key on every submission, key-based idempotency treats them as new operations. Therefore:

- "Each order can receive this promotion only once" requires a constraint scoped by order and promotion.
- "Total refunds must not exceed captured amount" requires atomic limit protection.
- "Each approved request has at most one refund command" requires a unique command identifier per request or executable version.

Do not use an idempotency key to replace all of these rules.

## 10. Webhooks, background jobs, and integration checklist

- [ ] Callbacks are verified using the partner's mechanism; success state does not rely solely on client-forwarded data.
- [ ] Transaction ID, order ID, amount, currency, and partner are matched against the internal command.
- [ ] Duplicate events are handled using an identifier scoped to the sender's scope.
- [ ] Recording a processed event is tied atomically to local business updates.
- [ ] Out-of-order events do not illegally roll back state.
- [ ] Workers retrying the same job do not produce additional financial effects or entitlement grants.
- [ ] Timeouts, transient errors, definitive rejections, and unknown outcomes are distinguished.
- [ ] Reconciliation processes exist when internal state diverges from the partner's state.
- [ ] Manual resolution requires permission checks, reason, evidence, and an audit trail.
- [ ] User notifications are not used as proof that a transaction has completed.

For example, a `SUCCEEDED` callback arriving twice must not add to the refunded total twice. An old callback reporting an in-progress status arriving after success must not transition state from `SUCCEEDED` back to `PROCESSING`.

If a partner can later adjust or reverse a transaction, model the adjustment event separately according to the business contract. Do not simply ignore every new event just because the resource is in a state called "terminal."

## 11. Abuse of legitimate functionality checklist

A sequence of actions can be valid at the individual request level yet harmful in aggregate. Examples: creating multiple accounts to claim rewards, repeatedly reserving and canceling inventory, splitting transactions to evade approval thresholds, or brute-forcing promo codes.

- [ ] Identified scarce resources and the cost of each operation.
- [ ] Limits are scoped meaningfully: account, customer, organization, campaign, device, or payment method when justified.
- [ ] Splittable operations are evaluated against totals over an appropriate time window.
- [ ] Strict limits are checked and updated atomically.
- [ ] Reservation, expiration, cancellation, and restoration policies do not enable prolonged hoarding.
- [ ] Refund, cancellation, exchange, or plan-change flows do not create unintended profit loops.
- [ ] Rate limits help control velocity but do not replace business limits.
- [ ] Exceptions and limit overrides are controlled, time-bounded when needed, and audited.

For example, a rule that "transactions of 10 million VND or more require two approvers" can be bypassed with multiple small transactions if the real intent is to control total payouts to the same beneficiary. Confirm the exact requirement with the business owner and define the aggregation scope; do not add arbitrary restrictions without clear purpose.

## 12. Audit, monitoring, and recovery checklist

- [ ] Record actor, tenant, action, resource, outcome, and timestamp.
- [ ] Able to link request, approval decision, execution command, events, and partner transaction.
- [ ] Critical changes capture before and after state or version, within necessary data minimization limits.
- [ ] Business rejection reasons are categorized to detect abuse patterns.
- [ ] Do not log authentication secrets, full tokens, or unnecessary sensitive data.
- [ ] Logs and business records have appropriate access controls, retention periods, and protections.
- [ ] Defined alerts for notable signals: self-approval attempts, limit breaches, lock conflicts, or abnormal failure spikes.
- [ ] Able to pause sensitive side-effect generation when an issue is detected while preserving data for investigation and reconciliation.
- [ ] Recovery, replay, or job reruns perform deduplication checks and do not violate invariants.
- [ ] Distinguished durable business records from operational logs that may be sampled.

A log line reading "refund successful" does not prove who approved which exact amount, on which version, and what external effect occurred. Those questions must be answerable using linkable, reconcilable data.

## 13. Logic attack test scenario matrix

The scenarios below serve as inputs for feature testing. HTTP responses are only part of the evidence; verify data state, balances, external commands, and related events.

| Category | Test action | Observed outcome required |
|---|---|---|
| Value tampering | Change amount to 0, negative, or above refundable balance | Rejected; no limit change or command created |
| Data mixing | Use original transaction from another order | Invalid relationship rejected |
| Wrong tenant | Replace ID with a resource belonging to another tenant | Cannot read data or trigger unauthorized side effects |
| Wrong object | Use another user's resource within the same tenant without permission | Object-level policy enforced |
| Self-approval | Requester also holds approver role and approves own request | Separation of duties preserved |
| Step skipping | Call execute directly from `DRAFT` or `PENDING_APPROVAL` | No refund command created |
| Post-approval edit | Change amount or beneficiary after approval | Rejected or requires approving a new version |
| Stale data | Approve an older version after the request was edited | Conflict detected; wrong content not approved |
| Concurrent approval | Two people approve the same request simultaneously | Only one state transition and one reservation |
| Limit race | Two different requests together exceed remaining limit | Total reserved + refunded stays within limit |
| Duplicate request | Send same key and content concurrently | One effect; responses comply with contract |
| Payload swap | Keep key but increase amount | Payload conflict rejected |
| Key rotation | Send different keys to re-execute the same request | Business constraints still block invalid commands |
| Lost response | Drop connection after commit and resend | Prior operation found; no additional execution |
| Mid-flight failure | Error after limit update but before saving request | Transaction rolls back; no orphaned reservation |
| Partner timeout | Partner accepted, but client received no response | Keep unknown state; reconcile using old identifier |
| Duplicate callback | Resend the same event multiple times | Do not double-add refunded total or grant benefits again |
| Out-of-order callback | Send old event after success | Do not roll back state against rules |
| Permission revocation | Revoke permission before approval or execution step | Apply permission policy at the specified point in time |
| Job rerun | Rerun worker or replay events | Maintain exact command count and business effects |
| Cumulative limit | Split transaction into multiple small parts | Control total per confirmed policy |

### 13.1. Meaningful concurrency testing

Do not merely run a loop sending requests sequentially. Arrange for two or more tasks to cross the race-prone point simultaneously:

1. Prepare a captured transaction of 300,000 VND with no refunds or reservations.
2. Create two distinct refund requests, each for 200,000 VND.
3. Use independent connections coordinated so both approvals contend for the same limit.
4. Wait for both operations to finish.
5. Verify that at most one request reserves 200,000 VND.
6. Verify that total refunded plus reserved does not exceed 300,000 VND and no extra command exists.

A concurrency test passing once does not prove every execution schedule is safe. Evidence must be combined with the chosen atomic mechanism and verification that every write path uses that mechanism.

### 13.2. Properties to verify

```text
For every accepted sequence of actions:
- Amounts and reservations are non-negative.
- Total refunded + reserved does not exceed captured amount.
- Each approval references the right version and a valid approver.
- Each state transition belongs to the allowed transition set.
- Each financial effect has a traceable business identifier.
- Retries and duplicate callbacks do not increase effects beyond contract.
```

Table-driven tests, action-sequence generation, or property-based testing can explore many combinations. Prioritize sequences with financial impact, permission changes, or tenant boundary crossings.

## 14. Rule evidence template

Use one row per critical rule so the checklist does not remain paper-only:

| Field | Example |
|---|---|
| Rule ID | `REFUND-INV-01` |
| Description | Total refunded and reserved must not exceed captured amount |
| Authoritative data | Payment transactions and reservation records in the system |
| Enforcement point | Approve action; conditional limit update inside transaction |
| Paths that must comply | Staff API, admin API, batch jobs, and recovery tasks |
| Evidence | Test with two 200,000 VND requests racing on a 300,000 VND limit; verified post-run data |
| Operational signals | Rejections due to insufficient limit; lingering reservations needing reconciliation |
| Owner | Refund business owner and implementation team |
| Status | Complete or specific remaining issues to address |

No need to copy entire source code into the table. Include enough information for someone else to locate the exact enforcement mechanism and reproduce the test.

## 15. Completion criteria for the new feature checklist

- [ ] Rules affecting funds, permissions, data, and scarce resources have been confirmed by the business owner.
- [ ] A state diagram or table and authorization rules exist for each sensitive action.
- [ ] Every write path goes through the appropriate enforcement mechanism.
- [ ] Concurrency and deduplication requirements have concrete designs, including scope and retention commitments.
- [ ] Handling for partial failures, timeouts, unknown outcomes, and reconciliation is documented.
- [ ] Test matrix covers step skipping, data tampering, wrong object, replay, and concurrency.
- [ ] Test evidence verifies both responses and data/external side effects.
- [ ] Non-applicable items have justification; incomplete items have clear owners and resolution decisions.
- [ ] Observability, pausing of sensitive effects, and recovery aligned with business rules are in place.
- [ ] Go-live decision is based on remaining risk and evidence, not merely on the count of checked boxes.

A checklist has value when it turns a requirement like "only refund the right amount after approval" into conditions the system preserves across every entry point, every retry, and every moment when multiple operations happen at once.
