# Security checklist when adding a new administrative action

## 1. Objective and how to use it

A new administrative action may be an exceptional refund, limit change, account unlock, role assignment, approving a held order, or rerunning a failed job. These actions typically carry greater impact than normal functionality. Checking only that the caller holds the `ADMIN` role can still allow modifying the wrong object, bypassing approvals, executing one request multiple times, or breaking financial caps.

This lesson belongs to the **Security Checklists** group within application business logic security. The goal is to turn an admin button into a clearly constrained command: who can request it, which object it can affect, in which state, with what consequences, and with what evidence for traceability.

The checklist applies across UI, APIs, internal tools, background jobs, and batch actions. Practitioners mark each item after gathering corresponding evidence. Inapplicable items need a design-tied reason; for instance, an action that does not call external services does not need a provider outcome reconciliation process.

Not every action requires two approvers or step-up authentication. Those conditions must be determined by the action's consequences. However, every business-mutating action needs proper authorization, protected invariants, state transition rules, and error or retry handling.

### Running example

Suppose the system adds the `REQUEST_EXCEPTIONAL_REFUND` command: an operations specialist proposes a refund for an order held for fraud review. This system's illustrative policy is:

- Operate only within the assigned tenant and region.
- Every exceptional refund requires an authorized approver independent of the requester.
- Refunds of **5,000,000 VND or more** require a finance manager approver and valid step-up authentication bound to that exact approval request.
- Total refunded plus reserved-for-refund amounts must not exceed the actual captured amount.
- Funds may only be refunded to the original payment transaction; this request does not allow entering a new destination account.
- Unknown outcomes from the payment gateway must be reconciled before releasing reserved funds or creating a replacement refund.

The thresholds, role groups, and conditions above are assumptions to teach checklist design, not universal rules for every product.

## 2. Describe the exact action before writing the endpoint

A request such as "add edit-order functionality for admins" is too broad for security verification. Split it into business-meaningful commands: change address before shipping, cancel an uncaptured order, propose a refund, or approve an exception. Each command has distinct preconditions and consequences.

| Information to define | Example for exceptional refund | Required evidence |
|---|---|---|
| Command name | `REQUEST_EXCEPTIONAL_REFUND` | API contract or command specification |
| Target objects | Order and original payment transaction | Object relationships, tenant, region |
| Proposed data | Amount, reason code, case reference | Allowlist of permitted fields |
| Server-determined data | Requester, status, approver, timestamp | Rules for constructing trusted data |
| Preconditions | Funds captured, refundable balance remaining, supported order type | Invariants and state table |
| Consequences | Reserve amount, call payment gateway, update tracking ledger | Transaction diagram and side effects |
| Reversibility | A succeeded refund cannot be treated as never having happened | Adjustment or follow-up procedure |
| Business owner | Finance team owning refund policy | Person accountable for exception decisions |

### Action definition checklist

- [ ] Command name describes a specific business intent rather than granting arbitrary record editing.
- [ ] Identified assets to protect: funds, access permissions, order state, customer data, or service capacity.
- [ ] Listed all entry points that can trigger the same action: new APIs, legacy APIs, background jobs, imports, support tools, and batch operations.
- [ ] Determined which actions complete within one internal transaction and which must wait for external systems.
- [ ] Identified who owns the policy and who resolves uncovered edge cases.
- [ ] Provided permitted examples and denied examples for the same user across different objects.

## 3. Express business invariants as verifiable conditions

A **business invariant** is a condition that must always remain true for business data, even under errors, concurrent requests, or administrative actions. Admin privileges may allow following a designed exception path, but they do not implicitly allow dropping every invariant.

For refunds, let:

```text
C = actual captured amount of the original transaction
R = total successfully refunded amount
H = total amount currently reserved for refunds without a final outcome
A = amount of the new refund

Current condition: 0 <= R, 0 <= H, R + H <= C
Condition to accept a new refund: A > 0 and R + H + A <= C
```

All quantities must share the same currency and unit convention. For currencies with fractional units, use integers in minor units or decimal types with defined rounding rules; never use binary floating point to compare money limits. In the VND example, integer amounts represent dong.

When reservation succeeds, increase `H` by `A`. When refund success is confirmed, decrease `H` and increase `R` by the same amount `A` in one transaction. When a final failure result proves money was not refunded, decrease `H`. Network timeouts are insufficient to conclude final failure.

| Invariant | How it can be broken | Where to protect |
|---|---|---|
| Do not refund beyond captured amount | Two admins simultaneously read the old balance | Transaction and concurrency control on money data |
| Do not act across tenants | Swapping `orderId` or `tenantId` in request | Scoped queries and object-level permission checks |
| Requester cannot self-approve | Calling the approval endpoint directly | Approval policy in the service layer |
| Approval is valid only for reviewed content | Approving first then modifying the amount | Immutable request data and binding to approval |
| One request produces one refund effect | Retries, queue redelivery, worker restart | Business identifiers, unique constraints, and idempotency |
| Do not release reservation while outcome is ambiguous | Timeout treated as non-execution | State machine and reconciliation workflow |

### Invariants checklist

- [ ] Explicit formulas or conditions exist for monetary caps, quantities, quotas, and state relationships.
- [ ] Distinguished unbreakable invariants from conditions waivable via a clearly documented exception permission.
- [ ] Server recalculates critical data from trusted sources; never accepts client-supplied prices, totals, effective roles, or `approved` flags as truth.
- [ ] Normal flows and administrative flows share the same protection mechanism for shared resources.
- [ ] Expressible database constraints are added as a defense layer alongside business checks.
- [ ] Defined how legacy data violating invariants is handled, rather than silently continuing to mutate it.

A `CHECK` looking only at a single row does not automatically protect a sum spread across multiple rows. If refunds are stored across multiple records, design a coordination point such as the original transaction's balance row, a uniform locking protocol, or an equivalent concurrency control.

## 4. Action-level and object-level authorization

Successful login identifies who the caller is. Execution permission also depends on action, object, tenant, region, and current conditions. Default-deny principles and per-request authorization, including specific objects, are covered in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### Illustrative permission matrix

| Actor | Propose exceptional refund | Approve others' requests | Execute external transaction | View history |
|---|---|---|---|---|
| Support specialist | No | No | No | Within assigned cases |
| Refund ops specialist | Yes, within assigned scope | No | No | Within assigned scope |
| Finance approver | Per separately granted permission | Yes, within limit and scope | Not directly | Within assigned scope |
| Finance manager | Per separately granted permission | Yes, including high threshold when eligible | Not directly | Within assigned scope |
| Refund worker | Cannot accept arbitrary proposals | No | Only eligible requests | Only data needed for processing |

One person holding both propose and approve permissions must not be allowed to approve requests they created. If policy requires two independent people, use a human identity fitting organizational rules; comparing two different account IDs does not prove two different human beings.

### Authorization checklist

- [ ] Separate permissions exist for sensitive commands such as propose, approve, cancel, assign roles, and execute exceptions.
- [ ] Object scope is checked after loading trusted data, not just URL access permissions.
- [ ] Tenant is derived from the authenticated context or verified against membership; never trust `tenantId` in arbitrary bodies or headers.
- [ ] Queries, caches, history, and status read endpoints obey the same security scope.
- [ ] Requesters cannot self-approve if policy requires independence.
- [ ] Verify the approver's limit matches the amount and action type.
- [ ] Rules when an account is locked or permissions are revoked while pending are clearly defined.
- [ ] If impersonation exists, log both the real actor and the impersonated identity; never turn impersonated identity into admin privilege.
- [ ] Service accounts and workers carry only permissions needed for their task, not blanket `SUPER_ADMIN` privileges.

In the example, before starting execution, the system re-verifies that the requester's and approver's permissions remain valid along with current policy. If no longer eligible, the request must not transition to `EXECUTING`. Once calling the payment gateway has begun, permission revocation cannot automatically undo external effects; the system must still track and reconcile the outcome.

For role-granting features, dedicated invariants are needed: a granter cannot grant beyond delegated scope, elevate themselves outside policy, or swap approvers to self-approve a pending action.

## 5. Bind approval to the exact content and state

An "approved" record lacking linkage to approved content can be reused for another action. Server enforcement, step ordering, protecting data post-approval, and final pre-execution verification are described in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

In the illustrative design, a created request's content cannot be edited in place. To change the amount or target, cancel the request while permitted and create a new one. This ensures the approver always sees the exact data that will be executed.

### Data to bind to approval

```text
action_request_id
action_type
tenant_id
target_order_id
original_payment_id
amount + currency
reason_code + case_reference
requester_identity
relevant_business_version
policy_version
approver_identity + approved_at + approval_expires_at
```

`relevant_business_version` represents the version of data affecting the decision, such as captured amount, source transaction, or hold status. It need not increment on every display-field edit. Even if the version matches, execution time must still check current balance and current permissions.

If using a digest to identify content, the server must compute it from a canonically serialized representation with explicit rules. A digest does not replace authentication, authorization, or storing original content. A hash sent by the client is not proof that authorized personnel approved the data.

### Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Eligible distinct person approves
    REQUESTED --> REJECTED: Reject
    REQUESTED --> CANCELLED: Cancel before execution
    APPROVED --> CANCELLED: Cancel before execution starts
    APPROVED --> EXECUTING: Final check and reservation succeed
    EXECUTING --> SUCCEEDED: Confirm refund completed
    EXECUTING --> FAILED_FINAL: Confirm no refund effect
    EXECUTING --> OUTCOME_UNKNOWN: Outcome undetermined
    OUTCOME_UNKNOWN --> SUCCEEDED: Reconciliation confirms success
    OUTCOME_UNKNOWN --> FAILED_FINAL: Reconciliation confirms non-execution
```

`EXECUTING` covers the phase after recording execution intent while waiting for worker processing. The diagram intentionally omits any path from `REQUESTED` straight to `SUCCEEDED`, or from `OUTCOME_UNKNOWN` to a brand-new independent refund.

A retransmission to the provider, if supported by their protocol, still belongs to the same request and uses the same deduplication identifier. It is not a new business refund. If a worker stalls in `EXECUTING` too long, monitoring must move the request into an outcome-checking workflow rather than defaulting to releasing the reservation.

### Approval and state checklist

- [ ] Valid states and transitions are defined on the server side.
- [ ] Every transition has conditions on actor, data, expiration, and side effects.
- [ ] Clients send commands like `approve` or `cancel`, never arbitrary target states for the server to record.
- [ ] Approval binds to the exact request, action, object, amount, and currency.
- [ ] Changing critical data forces creating a new request or invalidating approval per published rules.
- [ ] Approval expiration and step-up authentication are verified at usage time using server time.
- [ ] Cancellation and starting execution are arbitrated by locking or conditional updates; both cannot win.
- [ ] Succeeded, canceled, or rejected requests cannot be returned to pending via a generic update API.
- [ ] Expired or policy-invalidated requests have a clear terminal outcome; they never hang indefinitely unmonitored.

## 6. Constrain inputs and design confirmation UI

An endpoint accepting a database entity directly as its body makes it easy for callers to inject fields like `approvedBy`, `tenantId`, `status`, or `refundCompleted`. This is excessive field binding, even when the caller is authorized to access the feature.

Example proposal creation contract:

```http
POST /admin/orders/order-123/exceptional-refund-requests
Idempotency-Key: refund-case-742-attempt-1
Content-Type: application/json

{
  "amountVnd": 6000000,
  "reasonCode": "VERIFIED_CUSTOMER_CLAIM",
  "caseReference": "CASE-742"
}
```

The server resolves requester identity, permitted tenant, original payment transaction, and required approval policy. `amountVnd` is only a proposal; the server still validates it against refundable balance and limits. The body cannot set `APPROVED` or pick a fake approver.

### Input and UI checklist

- [ ] DTOs or schemas allow only designed business fields; sensitive out-of-contract fields are rejected per API policy.
- [ ] Validate negative values, zero, overflow, lengths, currency, and rounding rules before calculations.
- [ ] Reason codes and case references are structured for traceability; a free-text reason never grants extra permissions.
- [ ] Confirmation screen displays canonical server data: object, tenant, amount, currency, and impact.
- [ ] Approvers review the persisted request content rather than approving an arbitrary client-supplied summary.
- [ ] APIs use appropriate methods for state changes; opening a `GET` link never executes an administrative action.
- [ ] For browser cookie-authenticated sessions, proper CSRF defenses are in place; confirmation dialogs do not replace CSRF protection.
- [ ] Reason text is rendered safely, preventing user-entered notes from becoming executable code in admin screens.
- [ ] UI distinguishes "submitted," "approved," "executing," and "succeeded."
- [ ] Error messages do not disclose out-of-scope objects or leak unnecessary sensitive information.

Disabling a button after clicking helps user experience. The server must still withstand direct API calls, multiple tabs, and multiple sessions.

## 7. Transaction protection and concurrency handling

Suppose an order captured 10,000,000 VND with zero refunded. Two requests to refund 6,000,000 VND both read the 10,000,000 VND balance. If each checks outside a transaction and writes independently, both can be accepted and total refunds reach 12,000,000 VND.

Sufficient funds must be checked alongside the reservation operation at the single point every refund path obeys.

### Sketch of database reservation operation

The following SQL illustrates only part of the protocol, assuming the system maintains aggregate totals on the payment transaction row. Parameters are passed via data-access library binding.

```sql
UPDATE payment_balances
SET refund_reserved_vnd = refund_reserved_vnd + :amount,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND payment_id = :verified_payment_id
  AND currency = 'VND'
  AND :amount > 0
  AND refunded_vnd + refund_reserved_vnd + :amount <= captured_vnd;
```

In the same transaction, the server must lock or conditionally update the request row to guarantee it is `APPROVED`, verify approval remains valid, re-check permissions and business conditions, and only then reserve funds. If the reservation statement does not affect exactly one row, do not proceed to record the refund task.

The transaction also inserts an internal effect record uniquely identified by `action_request_id`, transitions status to `EXECUTING`, and writes an outbox event. If any step fails, the entire transaction must roll back. Across multiple resources, flows must follow the same lock order to reduce deadlock risk.

Do not simply add `@Transactional` and assume all concurrency issues vanish. Specify which data is locked, which updates are conditional, which isolation level is used, and how conflicts are handled. If using optimistic locking, stale writes must be rejected; retries must re-read and re-evaluate business conditions.

### Transaction checklist

- [ ] Checking mutable conditions and updating resources occur under a unified concurrency protocol.
- [ ] Check affected row counts or expected versions; zero affected rows is never treated as success.
- [ ] Appropriate unique constraint enforces at most one internal effect per request.
- [ ] Other paths such as automated refunds, support tools, and reconciliation jobs protect the exact same invariants.
- [ ] Conflicts or deadlocks have bounded retries; retries preserve original intent and re-evaluate fresh data.
- [ ] Do not execute long network calls while holding a database transaction open waiting for external responses.
- [ ] Support confirming pending requests when a client disconnects right as the server commits.

A matching order version does not guarantee payment balance remains sufficient. If two independent resources jointly affect the decision, protect both or use a common coordination point.

## 8. Deduplication and managing external system outcomes

**Idempotency** lets the same intent be resent without creating additional business effects. It does not automatically detect two requests with different IDs trying to abuse the same object.

### Separate two deduplication layers

| Layer | Illustrative identifier | Scenarios to handle |
|---|---|---|
| Receiving admin command | Tenant + requester + command type + idempotency key | Double clicks, timeout during request creation |
| Executing stored request | `action_request_id` and corresponding effect ID | Queue redelivery, worker restart, gateway timeout |

At the command intake layer, the server stores a normalized content fingerprint alongside the key scope. Same key, same content returns the existing request. Same key with different amount or target must be rejected as a conflict rather than silently executing the new content.

Before returning the prior outcome, still authenticate and verify current read permission for the request. An idempotency key is not an access-granting secret. Define key retention duration and ensure key expiration never removes anti-re-execution constraints on an existing request.

If the user changes keys, key-based deduplication no longer prevents creating a new request. Balance invariants, aggregate caps, business case policies, and abuse monitoring must remain enforced. If each case may have at most one active request, enforce that rule explicitly even when two create commands arrive concurrently.

### Protocol with the payment gateway

1. Internal transaction validates conditions, reserves funds, records `EXECUTING` and outbox, then commits.
2. Worker picks up the committed event and calls the payment gateway using the request's stable identifier.
3. Upon receiving a trustworthy result, another transaction records the effect once and adjusts `R` and `H` accordingly.
4. On timeout or worker crash post-call, the system preserves verification-needed state; check status at the provider or reconcile per designed protocol.
5. Release the reservation only when a final conclusion confirms no refund effect occurred and no in-flight call can complete late.

An outbox ensures committed intent can be forwarded, but it does not make an external API "execute exactly once." If the provider supports idempotency, understand key scope, TTL, and how in-progress requests are handled. If no suitable mechanism exists, do not blindly resend after timeouts; switch to outcome querying or reconciliation.

Webhooks can also be delivered multiple times or out of order. The system must authenticate origin, match transaction ID and content against the stored request, and record outcomes through the same deduplication mechanism. Never let a stale notification revert `SUCCEEDED` back to `EXECUTING`.

### Idempotency and side-effects checklist

- [ ] Keys have clear scope, content fingerprints, and atomic claiming.
- [ ] Same key with different content is rejected without modifying the existing request.
- [ ] An in-progress request returns accurate status rather than being interpreted as failure prompting the client to issue a new command.
- [ ] Internal effects have deduplication constraints lasting the full business lifecycle.
- [ ] Every retransmission to external systems uses the same business identifier where protocol permits.
- [ ] Unknown-outcome states, monitoring deadlines, and reconciliation owners exist.
- [ ] Duplicate or out-of-order callbacks never record funds twice or reverse terminal states.
- [ ] Downstream notifications, emails, and emitted events also have appropriate deduplication strategies.

## 9. Batch actions, blast-radius limits, and emergency exceptions

Batch operations are not simply calling an admin function in a loop. A filter such as "all pending orders" can match different objects between preview, approval, and execution.

### Batch checklist

- [ ] Define an explicit object list or verifiable snapshot at approval time, with count and total value caps.
- [ ] If the target set is recomputed at runtime, policy defines that scope and blocks exceeding the approved scope.
- [ ] Check permissions and conditions per object; permission to run a batch does not imply permission on every row.
- [ ] Explicitly define all-or-nothing vs. partial success; reports never hide rejected rows.
- [ ] If partial processing is allowed, each item has its own identifier, outcome, and retry capability without repeating succeeded items.
- [ ] Cap total impact per user, tenant, command type, and appropriate time window.
- [ ] If an aggregate cap is a hard condition, cap consumption is concurrency-controlled rather than tallied after the fact.
- [ ] Ability to pause accepting or executing additional items while still tracking already-launched ones.

Per-request approval thresholds can be bypassed by splitting. In the example, a requester could create multiple requests under 5,000,000 VND to evade manager approval. Policy must specify when to aggregate per order, case, or beneficiary, along with an appropriate aggregation window. Every item still needs an independent approver per the initial assumption.

### Emergency access checklist

- [ ] If an emergency ("break-glass") mechanism exists, specify activation conditions, granted permissions, scope, duration, and accountable owner.
- [ ] Emergency privileges waive only explicitly listed conditions; core invariants such as never refunding beyond captured funds stay protected.
- [ ] Activating and using emergency privileges generates a dedicated trail and notifies accountable contacts per organizational process.
- [ ] Post-use review and expiration-based revocation steps exist.

If the product has not designed an emergency mode, never add a `force=true` flag to silently skip every check.

## 10. Audit, observability, and recovery

Logs must answer: who proposed, who approved, which action, on which object, under which policy, what effect occurred, and why anything was rejected. A log entry reading "admin updated order" is insufficient to reconstruct an exceptional refund.

### Minimum contextual audit data

| Category | Examples |
|---|---|
| Identity | Requester, approver, executing service, impersonated identity if any |
| Scope | Tenant, object, original transaction, action type |
| Decision | Before/after state, reason code, policy version, failed condition |
| Correlation | Request ID, action request ID, effect ID, provider transaction ID |
| Timing | Proposed, approved, started, and outcome-confirmed timestamps |
| Impact | Amount and currency, permission changes, or related state changes |

### Audit and recovery checklist

- [ ] Successful audits are recorded consistently with state changes, or via a designed durable forwarding mechanism.
- [ ] Rejections due to unauthorized access, wrong state, or tampering with approved content also leave necessary traces.
- [ ] Never log tokens, passwords, one-time verification codes, or full sensitive payment payloads.
- [ ] Users with business-action permissions cannot delete or alter their own audit history.
- [ ] Metrics and alerts exist for blocked self-approvals, limit breaches, cross-tenant calls, duplicate requests, and prolonged unknown states.
- [ ] Action-pausing procedures distinguish halting new requests from completing and reconciling in-flight work.
- [ ] Clear owner, lookup mechanism, and resolution path exist when the provider returns conflicting outcomes.
- [ ] Compensation is a new business command with authorization and audit; never delete history or edit states to pretend an effect never happened.

Rolling back a code deployment does not undo refunded money, sent emails, or permissions granted in other systems. Recovery capability must be described in terms of real business consequences.

## 11. Logic attack test scenario matrix

The table below is a test plan for the designed feature, not test results from a specific system. Inspect both API responses and persistent data, external service call counts, reserved amounts, and audit history.

| Scenario | How to construct scenario | Observed outcome required |
|---|---|---|
| No functional permission | Support account calls propose API directly | Rejected; no request or side effects created |
| Cross-tenant access | Valid user swaps ID to another tenant's order | Cannot read or modify order; no sensitive data leaked |
| Out-of-region access | Same tenant but outside assigned scope | Rejected per object policy |
| Inject privileged fields | Send extra `approvedBy`, `status`, `tenantId` | Cannot overwrite server-managed fields |
| Skip approval | Call execute while request is still `REQUESTED` | No reservation; no payment task created |
| Self-approval | Requester calls approve API using own session | Rejected even when holding both permission groups |
| Threshold evasion | Test 4,999,999, 5,000,000, and 5,000,001 VND | Exact boundary enforced from 5,000,000 VND upward |
| Post-approval edit | Change amount, order, or original transaction | Old approval unusable for modified content |
| Expired approval | Execute past server-side expiration | Effect not started; clear status returned |
| Permission revoked while waiting | Lock account or remove role before start | Does not transition to `EXECUTING` per example policy |
| Two requests racing balance | Simultaneously refund two 6,000,000 amounts on 10,000,000 VND balance | At most one reserved; invariant still holds |
| Cancel racing execution | Synchronize two threads acting on the same request | Only one transition wins; never canceled yet still executed |
| Duplicate with same key | Send identical requests concurrently | One logical request; no multiple effects |
| Reuse key for different content | Keep key while changing amount or target | Conflict rejected; existing request unmodified |
| Key rotation for business replay | Create different-key requests for same case | Case rules, limits, and approvals still hold |
| Lost response after commit | Server commits then drops client connection | Resend or lookup returns the exact existing request |
| Timeout after provider processed | Provider refunded but response lost | No blind re-refund; reserved funds kept and reconciled |
| Worker crash mid-step | Stop after outbox commit or after external call | Progress recovered without doubling effects |
| Duplicate or late callbacks | Send same event repeatedly, out of order | Funds recorded once; terminal state does not regress wrongly |
| Split to evade approval tier | Multiple requests below threshold for same aggregation scope | Defined aggregation policy enforced |
| Batch with unauthorized objects | Mix valid IDs with unauthorized IDs | Exact all-or-nothing/partial rule; no unauthorized mutation |
| Feature toggled off mid-flight | Stop new executions while unknown outcomes exist | In-flight jobs remain tracked and reconciled |

For concurrency tests, use synchronization primitives to force threads to arrive at the same contention point. Two sequential calls do not prove race-condition resilience. Transaction and unique constraint tests must run against a database behaving like production; mocks returning "success" cannot prove atomicity.

Example properties to assert after a group of concurrent requests:

```text
refunded_vnd >= 0
refund_reserved_vnd >= 0
refunded_vnd + refund_reserved_vnd <= captured_vnd

For each action_request_id:
  recorded business refund effects <= 1

For each confirmed successful refund:
  exact proposed content, valid approval at start,
  and outcome ID reconciles against original transaction
```

Distinct valid refund commands can still produce multiple effects on the same order if policy allows partial refunds. Therefore, a "one refund per order" constraint is not a universal substitute for the aggregate amount invariant.

## 12. Checklist template for a change proposal

The template below can be placed into a change description or design document. Each checked box should link to concrete evidence such as a permission matrix, API contract, state diagram, data constraints, or test results for the corresponding feature.

```text
Action name:
Business owner:
Target objects and impact scope:
Worst-case impact:

[ ] Action has a specific goal and clear allowlist of input fields.
[ ] Invariants and exception conditions are described separately.
[ ] Action, tenant, and object-level permissions are checked on the server.
[ ] Requester/approver/executor roles are separated.
[ ] Conditions requiring independent approval or step-up auth are defined.
[ ] Approval binds to content, relevant version, and expiration.
[ ] State machine blocks step-skipping, out-of-order calls, and arbitrary state edits.
[ ] Transactions and concurrency controls protect shared resources.
[ ] Retries, idempotency, and deduplication constraints are fully designed.
[ ] External side effects handle timeouts and unknown outcomes.
[ ] Batches and cumulative limits have rules if applicable.
[ ] Audits, alert signals, and incident owners are defined.
[ ] Pause and recovery paths match business consequences.
[ ] Relevant logic attack scenarios have test evidence.

Inapplicable items and reasons:
Remaining risks, accountable owners, and mitigation plan:
Evidence links:
```

A checklist has value when readers can trace from every security condition to its enforcement point and test case. For an exceptional refund action, the critical evidence chain is: object-level authorization, unchanged approved content, valid final preconditions, atomic fund reservation, deduplicated effect execution, and reconcilable outcomes.
