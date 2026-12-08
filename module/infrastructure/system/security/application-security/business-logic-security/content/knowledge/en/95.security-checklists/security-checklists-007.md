# Business logic audit checklist

## 1. Objective and how to use it

An API can authenticate users successfully, validate all data types thoroughly, and have zero injection flaws yet still let someone receive a double refund, self-approve their own request, or buy goods at a browser-supplied price. These are business logic security vulnerabilities: the system performs technically valid operations that violate product rules.

This lesson belongs to the **Security Checklists** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The goal is to provide an audit checklist for reviewing how a system protects business invariants, state machines, object-level authorization, transactions, and idempotency against abuse. The checklist traces from rules to protect down to enforcement evidence and attack scenarios, rather than merely checking off that a project has security middleware.

The checklist suits developers, testers, and design reviewers. Apply it to one specific flow—such as purchasing, refund approval, or quota allocation—and then expand to every entry point that modifies the flow's data.

### Rating conventions

| Result | How to use |
| --- | --- |
| Pass | Rule confirmed by business owner, enforced at data mutation points, and backed by appropriate test evidence. |
| Fail | A path exists that violates the rule, or current controls fail to protect an identified scenario. |
| Insufficient evidence | No flaw observed yet, but missing access, data, specifications, or test results needed to conclude. |
| Not applicable | State why the capability is out of scope; record verifier and conditions requiring re-review. |

Never mark "Pass" simply because the UI hides a button, one request returns `403`, source code has `@Transactional`, or an endpoint accepts `Idempotency-Key`. What must be proven is that business outcomes stay correct when swapping objects, skipping steps, replaying requests, or running concurrently.

Every checklist row should link to a rule ID and retrievable evidence. Example: `INV-REFUND-01`, refund processing code location, data constraints, test IDs, and sanitized result captures.

## 2. Preparing audit scope and dossier

### 2.1. Select valuable assets and actions

- [ ] List assets to protect: balances, inventory, limits, tenant data, access permissions, coupons, and approval states.
- [ ] List value-moving actions: creating orders, changing prices, reserving stock, capturing funds, refunding, approving requests, exporting data, or granting permissions.
- [ ] Identify actors: customers, object owners, operators, approvers, tenant admins, service accounts, and partner systems.
- [ ] Define harm when each rule breaks: financial loss, limit breach, resource hoarding, data leakage, or unauthorized approval.
- [ ] Choose application version, configuration, and authorized test environment; explicitly record out-of-scope paths.
- [ ] Use authorized test data and accounts; for payments and email, use agreed simulators or test targets.

A minimum account set usually includes: two distinct users in the same tenant, one user in another tenant, a requester, an approver, and a service account. Relying on a single admin account hides many object-level authorization and separation-of-duties flaws.

### 2.2. Map all entry points

- [ ] Document public APIs, internal APIs, admin UI, mobile apps, GraphQL mutations, and batch operations involved.
- [ ] List webhooks, queue consumers, scheduled jobs, data import tools, and manual recovery actions.
- [ ] Identify where data is actually written versus where requests are merely forwarded.
- [ ] Identify trust boundaries: browsers, other services, partners, brokers, and data stores.
- [ ] Check whether a secondary flow or legacy API version bypasses checks enforced by the main flow.
- [ ] Identify where decision-making data comes from: server-side prices, authenticated tenant identity, and current state from authoritative storage.

**Required evidence:** flow diagram or entry-point table, role list, object catalog, and rule enforcement locations. If a job can mutate orders yet is missing from the dossier, the audit conclusions do not cover that flow completely.

### 2.3. Recording template per item

| Field | What to record |
| --- | --- |
| Check ID | For example `AUD-REFUND-03`. |
| Rule | Explicit statement of what must not be violated. |
| Scope | Entry points, roles, tenants, object types, and states. |
| Protection mechanism | Permission checks, conditional updates, constraints, locks, or processing protocols. |
| Abuse scenario | What the request alters, in what order, and whether concurrent. |
| Expected outcome | Both response and persistent state, record counts, and side effects. |
| Evidence | Test IDs, reconciliation queries, sanitized traces, source locations, and version. |
| Conclusion | Pass, fail, insufficient evidence, or not applicable. |
| Follow-up | Owner, priority, and fix-verification criteria. |

## 3. Business invariants checklist

A business invariant is a condition that must always hold at a defined observation boundary. It may apply within one transaction, across an object's lifecycle, or after a reconciliation window. Clarify this boundary: "every successful payment is recorded internally within window X" differs from "available balance is never negative."

### 3.1. Turn descriptions into verifiable conditions

- [ ] Each rule specifies target object, calculation scope, units, timing, and permitted exceptions.
- [ ] Rules are confirmed by business owners, especially for refunds, promotions, credits, and manual handling.
- [ ] Distinguish immutable historical facts from mutable data; never recalculate a confirmed order's price from a new price table if business contracts lock prices.
- [ ] For derived data such as balances or total refunded amounts, identify the authoritative source and how it reconciles against detail records.
- [ ] Exceptions have dedicated conditions, permissions, and audit trails; never use a `force=true` flag to bypass every rule.
- [ ] All data write paths preserve the same invariants, including operations tools and data-fix jobs.

Example rules in the refund domain:

```text
INV-REFUND-01:
  successful_refund_amount + reserved_refund_amount <= captured_amount
  Scope: one payment, one currency.
  reserved_refund_amount includes only funds held for unfinished refunds.
  On refund success, move the corresponding portion from reserved to successful.

INV-APPROVAL-01:
  approver differs from requester,
  and approver holds authority for the current tenant, object, and amount.

INV-APPROVAL-02:
  execution authority is valid only for the exact approved revision.

INV-IDEM-01:
  one command_id produces at most one logical refund,
  even if retried, sent via an equivalent endpoint, or redelivered from a queue.
```

In this example, `captured_amount` is successfully collected money, not merely authorized funds. If the business has fees or adjustments changing the ceiling, rewrite the rule accordingly rather than silently keeping an inaccurate formula.

### 3.2. Inspect enforcement locations

- [ ] Critical conditions are checked on the server at action execution time.
- [ ] Data mutable between read and write is guarded by an appropriate concurrency mechanism.
- [ ] Data constraints exist for appropriate local rules: foreign keys, `NOT NULL`, `CHECK`, unique keys, or conditional updates.
- [ ] Rules spanning multiple rows or tables have an explicit protection protocol; never assume a single-row `CHECK` controls totals across other rows.
- [ ] When a conditional update modifies zero rows, the program detects the conflict and stops generating side effects.
- [ ] Mid-step errors never leave half-added or half-subtracted values behind.

**Red flag to investigate:** code checking `remaining >= amount` and then inserting an independent refund row without locks, conditional updates, or serialization by payment. Two requests can both observe sufficient remaining balance and both pass.

## 4. State machine and approval workflow checklist

A useful state machine specifies who may transition states, what conditions must hold, and what data locks after transitioning. Simply listing state names in an enum does not demonstrate a safe workflow.

### 4.1. Build a state transition table

Simplified example for a refund request:

| From state | Action | To state | Key conditions |
| --- | --- | --- | --- |
| `DRAFT` | Submit request | `SUBMITTED` | Valid data, requester authorized on payment. |
| `SUBMITTED` | Approve | `APPROVED` | Authorized approver distinct from requester; record approved revision. |
| `SUBMITTED` | Reject | `REJECTED` | Reject permission, reason, and decision trail. |
| `APPROVED` | Place execution command | `EXECUTION_PENDING` | Revision matches, refund limit reserved, and durable command created. |
| `EXECUTION_PENDING` | Record result | `SUCCEEDED` | Partner confirms success, matching refund and amount. |
| `EXECUTION_PENDING` | Record final rejection | `FAILED` | Evidence partner did not execute; release reservation exactly once. |
| `EXECUTION_PENDING` | Outcome unknown | `RECONCILING` | Timeout or conflicting data; preserve info for lookup and reconciliation. |
| `RECONCILING` | Verify outcome | `SUCCEEDED` or `FAILED` | Authoritative outcome; update reservation consistently. |

This is an illustrative model, not a mandatory status list. The core point is that a timeout does not prove the external side did not execute. If cancellation is needed once a command is sent, define an explicit workflow; flipping internal status to `CANCELLED` does not undo partner side effects.

### 4.2. State transition checklist

- [ ] Every transition has source, target, actor, preconditions, and side effects documented.
- [ ] Server determines target state from valid actions; never trusts a client-supplied `status` field.
- [ ] Execution endpoint verifies current state; never assumes users came from the approval screen.
- [ ] Tested step skipping, reversed order, jumping to final step, repeating steps, and moving backward.
- [ ] Terminal states cannot be reopened by generic edit APIs, imports, stale events, or unguarded admin tools.
- [ ] Approval decisions bind to approved data: revision, amount, recipient, scope, and required expiration.
- [ ] Modifying critical data after approval voids prior approval or is rejected.
- [ ] Two competing transition commands cannot both succeed when the business allows only one branch.
- [ ] Updating state and recording decisions, limit reservations, or next-step commands share a consistent transaction boundary.
- [ ] Multi-level approvals are counted by exact distinct principals and order; one person cannot cast multiple votes to meet thresholds.
- [ ] Emergency or override permissions have dedicated reasons, scopes, and trails; non-overridable invariants still hold.

### 4.3. Core test scenario

Create a 100,000 VND refund request, submit it, and approve it at revision 3. Then edit it to 1,000,000 VND at revision 4 and call the execution endpoint using the old approval decision. Expected outcome: no refund command is created for revision 4; the request must be re-approved or the edit rejected. Seeing `APPROVED` status alone is not proof that the current amount was approved.

For UIs reading from caches or replicas, verify that write paths re-check conditions against the authoritative data store. A stale state snapshot must not authorize a new mutation.

## 5. Object-level, tenant-level, and task authorization checklist

Authorization must be evaluated over **actor + action + object + state + context**. Having role `APPROVER` is only one piece: an approver may be limited to one tenant, one organizational unit, or amounts below a cap.

### 5.1. Access and action permissions

- [ ] Every entry point verifies read and mutation permissions on the exact object.
- [ ] Effective tenant is derived from authenticated identity and verified membership; any client-selected tenant is re-validated.
- [ ] Tested swapping IDs to objects owned by another user in the same tenant and in another tenant.
- [ ] Child objects must belong to the right parent: `refundId` under `paymentId`, `itemId` under `orderId`, payout account under authorized profile.
- [ ] Batches validate every element under the same policy; explicitly define all-or-nothing vs. partial results, preventing unauthorized mutations before detecting errors.
- [ ] Search, data export, and file download endpoints enforce the same access scope as single-object read endpoints.
- [ ] GraphQL, internal APIs, and legacy endpoints have no authorization bypass paths.
- [ ] Service accounts carry specific business scopes; "calling from internal network" does not replace authorization decisions.
- [ ] Error responses and payloads never inadvertently leak sensitive fields or out-of-scope object details.

### 5.2. Field-level authorization and separation of duties

- [ ] Input DTOs use an allowlist of editable fields; strip or reject fields like `ownerId`, `tenantId`, `approvedBy`, `paidAmount`, and `role` if caller lacks authority.
- [ ] Changing recipient, payout account, or owner has a separate flow if it alters business risk.
- [ ] Creators cannot self-approve via another endpoint, inherited permissions, or unguarded impersonation.
- [ ] Permission checks reflect factors requiring validity at decision time; document decision validity windows for async jobs.
- [ ] If permissions are revoked or a member switches units, new actions follow current policy and already-queued decisions follow published rules.
- [ ] Admin privileges do not implicitly permit altering transaction history or bypassing total refunded limits.
- [ ] Audited temporary delegation and acting-on-behalf-of actions; log both real actor and represented principal.

**Required evidence:** role–action–object matrix, authorization decision code, and ID-swapping test results. Unpredictable UUIDs only reduce ID guessing; they do not prove a caller is authorized for a known ID.

## 6. Pricing, quantity, and value-transfer checklist

### 6.1. Price-determining data

- [ ] Prices, fees, taxes, discounts, and totals are calculated or confirmed on the server from authorized sources.
- [ ] Client total fields are used only per defined contract, such as detecting price changes; they never become the default charged or refunded amount.
- [ ] Quotes carry identity, usage scope, content, expiration, and required revision; accepting a quote validates all of those conditions.
- [ ] Currency units and currency codes are stored, checked, and reconciled end-to-end; never compare numbers across two different currencies.
- [ ] Use exact numeric types: integers in minor units or decimals with clear scale and rounding rules.
- [ ] Reject negative values, invalid zeros, excessive values, excess precision, and invalid representations before creating business effects.
- [ ] Additions and multiplications handle overflow, magnitude bounds, and consistent rounding; technical bugs must never turn prices negative or abnormally cheap.
- [ ] Store price snapshots at commitment time if business requires; subsequent price-table updates must not rewrite historical transaction meaning.

### 6.2. Promotions, limits, and resources

- [ ] Coupons check actor, eligible products, timeframe, usage count, and combinability with other offers.
- [ ] Coupon usage caps, purchase limits, or reward limits update atomically under concurrent load.
- [ ] Daily, account, customer, or group thresholds specify time zones and identity keys used for metering.
- [ ] Splitting one large operation into many small ones cannot evade approval thresholds, minimum fees, or cumulative caps required by business.
- [ ] Reserving, releasing, and confirming purchases never allocate the same inventory unit to two orders.
- [ ] Order cancellations, refunds, and rollbacks never credit back promos, loyalty points, or inventory multiple times.
- [ ] New-customer, trial, and referral mechanics have appropriate abuse models; document limits of detecting multiple accounts belonging to one person.
- [ ] Free yet resource-intensive actions, such as holds or export generation, have quotas and expiration mechanisms.

**Sample scenario:** create a cart with two items, tamper with `unitPrice`, `discount`, `currency`, and quantity in the request, then confirm. Inspect both the amount sent to the payment gateway and final persisted data; a response displaying the right total is insufficient if the gateway payload still used the client-supplied total.

## 7. Transaction, concurrency, and TOCTOU checklist

TOCTOU is the gap between checking data and using it. Example: two workers both see 100,000 VND remaining refundable balance, and each creates an 80,000 VND refund. Each check was accurate on what it read, yet the combined result is wrong.

### 7.1. Atomic boundaries

- [ ] Every invariant maps to the dataset requiring atomic updates or the chosen consistency protocol.
- [ ] Explicitly identify isolation levels and actual behavior of the database in use; never assume `@Transactional` alone blocks all race conditions.
- [ ] Reads and writes share a single protection mechanism: row locks, conditional updates, version checks, or equivalent serialization.
- [ ] Competing write paths adhere to the same mechanism; locking a payment in one endpoint does not protect another endpoint writing a refund without locking the payment.
- [ ] Inspect `affected rows` or version outcomes; conflicts are never treated as success.
- [ ] Necessary unique constraints exist in the database; "select-then-insert" does not guarantee uniqueness under concurrency.
- [ ] Deadlocks and serialization errors have bounded retry policies; retries never double external effects.
- [ ] Lock acquisition order is consistent whenever an operation touches multiple objects.
- [ ] Cache-only data or lagged replicas are never used as the final arbiter for hard limits.
- [ ] Long external work does not hold transactions open if it can be structured as durable commands processed asynchronously.

### 7.2. Example reserving refund limit via conditional update

The following SQL illustrates part of the mechanism, not a complete implementation:

```sql
UPDATE payment_balance
SET reserved_refund_minor = reserved_refund_minor + :amount_minor,
    version = version + 1
WHERE payment_id = :payment_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND :amount_minor > 0
  AND captured_minor - successful_refund_minor - reserved_refund_minor
      >= :amount_minor;
```

Proceed only when exactly one row is updated. `payment_id` needs appropriate uniqueness; payment authorization, payment state, and approval revision must still be verified under consistent semantics in the same operation. Data types and value bounds must prevent overflow.

Within the same local transaction, persist the refund in a pending state, attach a uniquely constrained `command_id`, conditionally transition request state, and record the outbound command. If creating the refund or recording the command fails, the reservation must roll back with it. Never commit a reservation hoping the refund insert will always succeed.

Upon receiving success, move the corresponding amount from `reserved_refund_minor` to `successful_refund_minor` in the same transaction that finalizes the refund. Upon definitive failure, release the reservation. Both paths require state conditions so duplicate processing never adds or subtracts twice. When partner outcome is unknown, maintain reconciliation state per design rather than auto-releasing and issuing a new command.

### 7.3. Controlled concurrency testing

- [ ] Prepare multiple requests that each satisfy the initial condition individually yet exceed the limit if all succeed.
- [ ] Synchronize start timing via a barrier or equivalent test mechanism; sequential testing does not prove race safety.
- [ ] Test two different competing actions on the same object, such as cancel vs. execute, or two refund amounts.
- [ ] After all workers and related tasks settle, read state from authoritative storage and recompute the invariant.
- [ ] Verify command counts, records, notifications, and partner calls; do not merely count successful responses.
- [ ] If contention cannot be reproduced or final outcomes cannot be observed, record "Insufficient evidence."

Do not assume every losing request must return the exact same HTTP code. Some may receive conflicts, some existing outcomes, and some controlled retries. The invariant criterion is that aggregate business outcomes never exceed authorized limits.

## 8. Idempotency, retries, and duplicate requests checklist

Idempotency ensures repeating a logical operation does not add business effects beyond the contract. It does not automatically make network calls "exactly once." Across multiple services, systems still need command identity, deduplication, state management, and reconciliation.

### 8.1. Idempotency key contract

- [ ] Identify which entry points need keys: payments, refunds, order placement, or other value-bearing actions.
- [ ] Define key scope using tenant, actor or business client, and operation type; someone else's key must never return unauthorized data.
- [ ] Authenticate and check permissions before disclosing stored outcomes; response caching must not bypass access control.
- [ ] Bind key to a fingerprint of business-meaningful data: target object, amount, currency, recipient, and relevant revision.
- [ ] Same key with different payload is rejected per contract; never return an "old success" for a different command.
- [ ] Fingerprints are computed from a stable canonical representation distinguishing meaningfully different values rather than depending on arbitrary JSON field order.
- [ ] Claiming initial ownership of a key is atomic with an appropriate unique constraint.
- [ ] Two in-flight requests with the same key follow defined behavior: bounded wait, in-progress status, or retryable conflict.
- [ ] Idempotency results and state are persisted durably per commit boundaries, not solely in single-instance memory.
- [ ] Specify when errors are cached, when retries are allowed, and how unknown outcomes are queried.
- [ ] Key retention derives from retry windows, event redelivery, and audit obligations; business protections remain after keys expire.
- [ ] Cap key length, key count, and stored response size to prevent resource abuse.

A client-generated key identifies only an attempt. If a client intentionally rotates keys for the same refund command, HTTP idempotency keys cannot stop duplicates. Add business identifiers such as `refund_request_id` or `command_id`, request state, and proper unique constraints. Conversely, two valid refunds for the same payment are not necessarily duplicates; uniqueness rules must distinguish commands from parent objects.

### 8.2. Failure windows to test

| Failure or retry timing | What must be proven |
| --- | --- |
| Two requests arrive before key saved | Only one request owns execution of that logical command. |
| Client times out after server commit | Retry retrieves outcome or status of the old command. |
| Committed but response unsent | No extra refund, inventory hold, or charge on next attempt. |
| Worker dies after sending partner command | New worker queries or retries with the same command ID per partner contract. |
| Same key, altered amount or recipient | New command never executes under old command's outcome. |
| Rotated key keeping same business request | Business deduplication still blocks the second effect. |
| Key expired or dedup data purged | Long-term business rules still hold; closed actions cannot reopen. |

**Required evidence:** idempotency contract, key storage schema, unique constraints, purge policy, and failure tests at commit boundaries. Seeing a header in requests is not evidence.

## 9. External integrations, webhooks, and asynchronous tasks checklist

### 9.1. Origin authentication and business linkage

- [ ] Webhooks are authenticated per partner contract; signatures are verified on the exact data specified by the signing scheme.
- [ ] Signing secrets, partner accounts, and environments are separated properly; test webhooks cannot update live payments.
- [ ] Replay protection policy exists per protocol capabilities; checking signatures alone does not prevent replaying a valid event.
- [ ] Match transaction ID, receiving account, tenant, target object, amount, and currency before recording outcomes.
- [ ] Never trust browser redirect pages as sole proof that payment succeeded.
- [ ] Every identified event is deduplicated within exact partner, account, and environment scope.
- [ ] Stale or out-of-order events never roll back state or re-execute already-completed side effects.
- [ ] When data conflicts, resolve via authoritative sources and reconciliation rules rather than picking the latest-arriving event blindly.

### 9.2. Delivery and effects outside transactions

- [ ] Outbound commands are persisted durably in the same transaction as business changes, e.g., via transactional outbox or equivalent.
- [ ] Workers may redeliver commands; receivers use stable identifiers and matching duplicate handling.
- [ ] Event deduplication and local data mutations commit consistently so no gap causes lost or double processing.
- [ ] Webhook acknowledgements are sent only after durable persistence of required data; unprocessed items have queues and clear recovery paths.
- [ ] Retries have caps, backoff, and error classification; a retry must never change command identity causing the partner to treat it as new.
- [ ] Terminal job failures have tracking and reprocessing mechanisms; manual handling preserves permissions, invariants, and trails.
- [ ] Compensation steps are also idempotent, business-bounded, and traceable to final outcome.
- [ ] Reconciliation exists for unknown states: partner executed while internal system missed it, or internal system recorded before sufficient proof.

A transactional outbox prevents losing send intent after local transaction commit. It can still deliver multiple times, so it does not replace receiver deduplication or idempotency. Likewise, database rollbacks do not recall sent emails or bank transfers already completed in another system.

### 9.3. Sample scenario

Deliver a successful refund webhook three times, then send an older `pending` event for the same transaction. Expected outcome: the refund stays cleanly finalized, total refunded increases once, reserved amount decreases once, and no extra refund command is created. Any related notifications or ledger entries must obey the defined deduplication contract.

A webhook with a valid signature whose amount or partner account mismatches must route to appropriate conflict handling; never mark succeeded based solely on a `status` field.

## 10. Abuse of legitimate flows and detection capability checklist

Not every harmful behavior requires tampering with payloads. Abusers can send many valid requests, split transactions, hold resources unused, or combine features in unintended ways.

- [ ] Define dedicated business limits for sensitive actions: request counts, cumulative amounts, held slots, promo redemptions, or heavy tasks.
- [ ] Identity-based limits fit the rules rather than relying solely on IP addresses; consider multi-account abuse where required without assuming the system can always link one human across accounts.
- [ ] Rate limits and quotas share consistent scope across instances and interchangeable entry points.
- [ ] Inspect how splitting or combining operations could evade approval thresholds, minimum fees, or cumulative limits.
- [ ] Held resources have expirations and safe release paths; cleanup jobs never accidentally release already-consumed resources.
- [ ] Audit trails record who did what, on which object, which tenant, before/after states, reason, and request correlation IDs.
- [ ] Async jobs preserve command origin and initiating actor for investigation, rather than showing only worker names.
- [ ] Logs avoid tokens, secrets, payment data, or unnecessary sensitive payloads; view permissions and retention are controlled.
- [ ] Signals detect key patterns: bulk permission denials, idempotency conflicts, multiple commands on one object, prolonged reconciliation states, and aggregate value discrepancies.
- [ ] Alerts link to owners, reconciliation queries, and concrete remediation steps; logs alone do not protect invariants.

Rate limits slow exploitation down, but they cannot fix broken rules. If someone can self-approve requests, limiting them to one call per minute still allows one unauthorized approval per minute.

## 11. Logic attack test scenario matrix

Use recoverable data and execute only within authorized scope. Every scenario must document preconditions, steps, expected outcome, and queries observing final effects. These checks focus on business properties; HTTP codes are only part of the evidence.

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| `BL-01` | Call execute directly when request is `DRAFT` or `SUBMITTED`. | No external command, reservation, or illegal state transition. |
| `BL-02` | Requester calls approve endpoint on own request. | Separation of duties upheld across all entry points. |
| `BL-03` | Approve then alter amount, recipient, or revision before execution. | Prior decision never authorizes new data. |
| `BL-04` | Swap ID to another user's object in the same tenant. | No reading, editing, or triggering side effects beyond object scope. |
| `BL-05` | Swap tenant and ID to an object in another tenant. | Zero cross-tenant data or effects. |
| `BL-06` | Send `ownerId`, `approvedBy`, `status`, or chosen price to generic edit API. | Only permitted fields take effect; authorization and pricing rules hold. |
| `BL-07` | Concurrently refund 80,000 VND and 80,000 VND when only 100,000 VND remains. | Total succeeded plus reserved does not exceed 100,000 VND. |
| `BL-08` | Send multiple concurrent requests with same key and payload. | One logical command; response or status matches idempotency contract. |
| `BL-09` | Keep key while changing amount or recipient. | Payload conflict detected; no different command emitted. |
| `BL-10` | Change key while keeping same `refund_request_id`. | No second refund for the same business command. |
| `BL-11` | Disconnect after commit then retry. | Outcome retrieved; value-transfer count does not increase. |
| `BL-12` | Send duplicate, out-of-order, and mismatched-data webhooks. | No double crediting, no backward state regression; conflicts handled explicitly. |
| `BL-13` | Cancel and execute simultaneously. | Only valid branch wins; states and side effects stay consistent. |
| `BL-14` | Change user permissions before a new action or while command is pending. | Decision matches specified permission-validity policy. |
| `BL-15` | Split transactions to evade thresholds or redeem coupon from parallel requests. | Cumulative limits and usage caps hold. |
| `BL-16` | Let idempotency key expire then resend completed command. | Long-term mechanisms still block unauthorized duplicate effects. |
| `BL-17` | Invoke same action via legacy API, batch, or ops tool. | No write path bypasses invariants or permissions. |
| `BL-18` | Kill worker between partner success and internal recording. | Recoverable, queryable, or reconcilable without creating a new transaction. |

### Given–When–Then scenario template

```text
Given:
  Payment P belongs to tenant T, captured 100,000 VND.
  Total succeeded refunds = 0, refund reservation = 0.
  Two distinct requests R1 and R2, each for 80,000 VND,
  validly approved by authorized personnel.

When:
  Two workers start executing R1 and R2 concurrently from the same barrier.
  Collect results after processing and related tasks stabilize.

Then:
  successful_refund + reserved_refund <= 100,000 VND.
  At most one of the two requests reserves sufficient funds to execute.
  Never emit two successful 80,000 VND refund commands to the partner.
  The losing request has a status and reason operators can understand.
  Refund records, reservations, outbox, and audit trail remain consistent.
```

For tests to carry weight, observe real data and external effects using appropriate test harnesses. A test mocking every repository to return "sufficient funds" cannot prove database concurrency controls. A test inspecting only responses can also miss the server already sending funds before returning an error.

## 12. End-to-end audit example: refund approval and execution

### 12.1. Assumed model

The system has `refund_request`, `approval_decision`, `refund`, a payment aggregate balance table, and an outbox. Support creates requests, managers approve within their limits, and workers send commands to the partner. An approval decision applies only to the approved revision. Requests entering execution cannot have value fields edited in place.

Audit records for this flow must link:

1. `refund_request_id`, tenant, and source payment.
2. Revision containing amount, currency, recipient, or permitted destination details.
3. Requester identity, approver identity, and authority at decision time.
4. Stable `command_id` along with refund row and outbox command.
5. Partner transaction ID, received events, and reconciliation outcomes.

### 12.2. Execution sequence for design verification

This is pseudocode for audit verification, not runnable Java code. "Lock" means the design selects a concurrency control that genuinely protects the object; naming a function does not create atomicity on its own.

```text
executeRefund(actor, requestId, idempotencyKey, payload):
  authenticate actor, validate input structure and bounds

  begin local transaction
    load request scoped by tenant and lock/coordinate version per design
    verify actor has permission to execute this request

    claim idempotency key within appropriate scope
    if existing key:
      verify fingerprint and permission to access result
      return existing result/status per contract, creating no new effect

    if this business command already exists:
      link attempt to existing command and return appropriate status
    else:
      check state allows execution
      check approval decision matches revision and validity conditions
      check monetary amounts and currency from server source
      atomically reserve refund limit
      create refund with unique command_id
      conditionally transition request to EXECUTION_PENDING
      write outbox with same command_id

    record command acceptance outcome and link in idempotency record
  commit

  return command ID and committed status

worker sending outbox:
  use same command_id when calling or querying partner
  record definitive success/failure via conditional state transition
  on unknown timeout: route to lookup/reconciliation path
```

Here, command acceptance does not equal refund success. The API must express that distinction. If idempotency is handled in a separate transaction or store, the audit must also inspect gaps between the two commits, race arbitration, worker ownership, and crash recovery. Steps cannot be assumed atomic merely because they sit next to each other in code.

### 12.3. Example finding and remediation proposal

**Current state:** the execute endpoint reads `APPROVED`, sums existing refunds to check remaining balance, then calls the partner and only afterward inserts the refund. No lock on payment, no unique `command_id`, and no send intent persisted before calling the partner.

**Scenario:** two approved requests both see enough funds. Both call the partner. Or one request succeeds at the partner but the process crashes before saving, causing the next attempt to send a brand-new transaction.

**Impact:** exceeding total refundable amount, missing internal trail, or duplicate refunds after timeout.

**Remediation:** atomically reserve limit before dispatching commands; persist refund, state transition, and outbox inside the transaction; assign stable command IDs; handle duplicates per partner contract; add reconciliation for unknown outcomes. Retain both approval revision checks and payment authorization rather than only fixing the race condition.

**Fix verification criteria:** concurrent scenario holds the invariant; post-commit retries create no extra commands; crashes after partner execution recover via lookup or same-ID retry; final data and audit trails reconcile cleanly.

## 13. Recording findings and prioritizing severity

Each finding must describe one violated rule and a concrete reproduction path. "Missing validation" or "should add a lock" is too vague for developers to know what needs protection.

```text
ID: BL-AUD-017
Rule: INV-REFUND-01
Scope: refund execution via API and worker
Preconditions: two valid requests on the same payment already approved
Reproduction steps: run two commands concurrently with total exceeding remaining balance
Expected: reserve only within limit; never dispatch commands exceeding total
Observed: two commands sent; total succeeded refunds exceed captured_amount
Evidence: test data, command_id, trace, final records, application version
Impact: financial loss; repeatable on any payment meeting preconditions
Remediation: protect invariant in transaction and command-dispatch path
Fix verification: repeat scenario and inspect data, external commands, and audit trail
```

Prioritization relies on impact, exploitability, affected object scope, and recoverability. A flaw requiring only a standard account and enabling unauthorized fund transfers typically warrants urgent remediation. A logging gap has a different impact, yet can raise risk if it prevents detecting and reconciling losses. Never substitute ease of fixing for severity assessment.

When lacking evidence about partner mechanisms or unable to run concurrency tests, clearly document what remains unverified. Never infer from unseen bugs that a rule is protected.

## 14. Conclusion gate for the checklist

Before concluding on the audited flow, the auditor must be able to answer the following:

- [ ] Scope and write paths are listed; exceptions and untested portions are explicitly documented.
- [ ] Every critical invariant has an owner, exact definition, enforcement mechanism, and evidence.
- [ ] State machine prevents step-skipping, reusing stale approvals, and illegal state transitions.
- [ ] Permissions are verified on objects, tenants, data fields, and real tasks.
- [ ] Pricing, limits, and value-transfer data have authoritative sources and consistent calculation rules.
- [ ] Concurrency evidence exists for invariants that sequential tests cannot prove alone.
- [ ] Retries, duplicate requests, duplicate events, and cross-system failures create no unauthorized second business effect.
- [ ] Timeouts and unknown states have recovery paths, reconciliation, and accountable owners.
- [ ] Findings include reproduction evidence, priority, and fix-verification criteria.
- [ ] Conclusions clearly distinguish "Pass," "Fail," "Insufficient evidence," and "Not applicable"; never use checked-box percentages to mask a broken critical invariant.

A checklist only has value when answers are backed by evidence. Ultimately, what must be protected are the business rules and the outcomes observable by users, systems, and partners across every path examined.
