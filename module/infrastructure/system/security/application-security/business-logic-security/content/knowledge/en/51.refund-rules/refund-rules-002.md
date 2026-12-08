# Refund amount limit: protecting refund amount limits

In the **Refund Rules** chapter, refund amount limits ensure that a refund request does not exceed the permitted value of the transaction and business rules. This condition is not simply `refundAmount <= orderTotal`: an order may have multiple captures, partial refunds, pending refunds, disputes, or compensation across multiple channels.

An actor authorized to request a refund may still try sending multiple concurrent requests, splitting a refund to bypass approval, or using multiple return cases for the same item. This lesson focuses on business invariants, object-level authorization, state machines, transactions, idempotency, and testing those abuse chains.

## 1. Objectives and starting scenario

After this lesson, you will be able to:

- Distinguish between captured amount, business-eligible refundable value, and remaining available amount to refund.
- Enforce limits by capture, order, line item, and refund basis, rather than comparing only against the order total.
- Account for reserved, in-progress, and unknown-outcome amounts to prevent multiple requests from consuming the same balance.
- Bind approval decisions to the exact verified amount and allocation.
- Handle timeouts, callbacks, and multiple payment transactions without over-refunding or duplicate refunding.

Suppose an order totaling 1,000,000 VND was successfully captured. The customer has already received 300,000 VND back, another 400,000 VND is currently processing, and 100,000 VND is on hold per policy due to a dispute on a separate portion of funds. Assuming these portions do not overlap, the amount remaining available to reserve for a new refund is only 200,000 VND.

If the API only subtracts completed refunds, it sees 700,000 VND and may allow over-compensation. If the API only compares each request against 1,000,000 VND, multiple small requests can each pass validation even though their sum exceeds the captured funds.

The examples in this lesson are illustrative design policies. Commercial terms, taxes, fees, and provider capabilities must be modeled per product; do not treat a single formula as the answer for every type of refund.

## 2. Distinguishing commonly confused amounts

| Quantity | Meaning | Must not be inferred as |
| --- | --- | --- |
| Order total | Value under the accepted order terms version | Does not prove funds were fully collected |
| Authorization | Amount approved to hold or reserve limit at the payment system | Not yet a capture for refund business logic in this model |
| Succeeded capture | Amount confirmed collected under the integration protocol | Does not mean every part of that amount is eligible for refund |
| Refund-eligible value | Value permitted by cancellation, return, or adjustment basis | Does not by itself prove remaining transaction balance to execute |
| Succeeded refund | Amount confirmed refunded by trusted evidence | Must be distinguished from merely accepting a request |
| Reserved or processing refund | Amount that has occupied budget but is not finalized | Must not be ignored when computing remaining capacity |
| Unknown-outcome refund | Operation that may have occurred externally but is not yet confirmed | Must not be treated as failed to refund again immediately |
| Compensation via another channel | For example, credit or adjustment recognized by policy | May consume the same business entitlement even if not a provider refund |

This lesson uses refund for returning funds from captured money. If funds are only authorized, releasing or voiding the authorization is a different operation. Do not put both into one counter and erase differences in source of funds and state.

Also distinguish **refund request permission**, **approval permission**, **payment-command dispatch permission**, and **payout destination**. The current order owner does not automatically have permission to change the refund destination of the person who paid.

## 3. Ways refund limits are abused

| Abuse method | Exploited flaw | Consequence |
| --- | --- | --- |
| Sending many small requests | Checking only per request | Total refunded exceeds limit |
| Sending two concurrent requests | Reading balance then writing without synchronization | Both claim the same balance |
| Timing out then changing idempotency key | Deduplicating only by key without reserving budget | Creates two refunds for the same funds |
| Choosing another order's capture | Checking permissions only on the order in the URL | Refunds from an out-of-scope transaction |
| Opening multiple cases for the same returned quantity | Limit attached only per individual case | One entitlement refunded multiple times |
| Editing amount after approval | Approval does not bind content version | Small amount approved, large amount sent |
| Splitting to stay below approval threshold | Threshold checks only each request's amount | Bypasses approval for total obligation |
| Changing currency or currency unit | Comparing raw numbers without context | Limit off by orders of magnitude |
| Re-applying discounts, fees, or rounding remainders | Each refund recomputes the formula independently | Accumulated refund value exceeds allocation |
| Duplicate callbacks or different IDs for same operation | Adding amounts per notification received | Wrong counters and duplicate side effects |
| Refunding to card then issuing credit for same basis | Channels use completely independent ledgers | Double compensation for one entitlement |
| Downgrading pending item to failed due to delay | Not reconciling external outcome | Releases funds for extra refund while prior one succeeded |

Authentication, schema validation, and rate limiting are useful. However, they do not by themselves prove that a unit of currency or entitlement has not already been consumed by another operation.

## 4. Invariant model by limit scope

### 4.1. Formula for a defined scope

For a limit scope `s` sharing the same currency and business meaning, let:

- `B_s`: permitted limit of the scope.
- `R_s`: amount confirmed consumed by refunds or compensations applied to that scope.
- `P_s`: amount reserved for unfinalized requests, including those awaiting approval if policy already reserves capacity.
- `X_s`: portion blocked or disallowed from further refund per policy, not yet counted in `R_s` or `P_s`.
- `q_s`: portion of the new request that will consume this scope.

Condition to accept a new refund portion:

```text
B_s >= 0
R_s >= 0, P_s >= 0, X_s >= 0
q_s > 0
R_s + P_s + X_s + q_s <= B_s

available_s = max(0, B_s - R_s - P_s - X_s)
```

`P_s` is not money held at the bank. It is the amount held in the internal limit ledger so other operations do not use the same remaining balance.

`X_s` is used only when the model includes corresponding blocks. Do not both add a disputed amount to `X_s` and count that same amount in `R_s`, subtracting it twice. Map items back to source funds or entitlements to determine overlap.

### 4.2. Scopes to check

| Scope | Typical limit | Purpose |
| --- | --- | --- |
| Capture | Verified capture value, after accounting for unavailable portions | Do not refund beyond the transaction's funds |
| Order or collection obligation | Total permitted compensation on the defined obligation | Prevent using multiple captures or channels to exceed total |
| Line item or entitlement unit | Value allocated to the validly cancelled or returned portion | Do not refund listed price higher than actual paid price |
| Refund case | Amount permitted by business basis and approval decision | Do not exceed the accepted reason |
| Approval group or operational limit | Total amount self-approvable under policy | Prevent splitting requests to bypass controls |

A request must satisfy all relevant scopes, without summing counters across multiple scopes into a new money total. The same 100,000 VND may be recorded in both the capture scope and the line-item scope to enforce two different invariants; it is still a single actual refund.

If a request uses only one capture and one basis, the amount may be bounded by the minimum of the respective remaining limits. If a request uses multiple captures, an allocation plan is needed: each portion must satisfy its own capture limit, and the sum of portions must satisfy order-level and basis limits. Do not take the minimum across all captures and treat that as the limit for the entire request.

### 4.3. Multi-capture example

Suppose all are in the same currency:

| Capture | Captured | Refunded | Reserved | Remaining |
| --- | --- | --- | --- | --- |
| A | 600,000 | 200,000 | 100,000 | 300,000 |
| B | 400,000 | 0 | 0 | 400,000 |

Total remaining source funds are 700,000 VND. If the return basis only permits refunding 550,000 VND, the new request must not exceed 550,000 VND even though the transaction sources have more.

A valid plan might reserve 300,000 VND from A and 250,000 VND from B, if allocation policy permits. It must not reserve 550,000 VND from A merely because the sum of the two captures is sufficient.

### 4.4. External events can create shortfalls

A dispute, adjustment, or refund performed directly in the provider's system may appear after a local decision. If the new event causes consumed and reserved amounts to exceed the known limit, record reality accurately, block new commands, and reconcile unissued items.

Do not truncate the event amount to make the formula look valid, nor delete succeeded refunds. Admission invariants govern decisions actively initiated by the application; they cannot strictly prevent external effects if those channels do not participate in the same protocol.

## 5. Determining eligible value from finalized data

### 5.1. Do not use current or listed prices

For example, a customer buys three items priced at 100,000 VND each and receives a total line discount of 30,000 VND. The actual paid value is 270,000 VND. In this evenly divisible example, each item carries a value of 90,000 VND.

If the customer returns one eligible item, the item value considered for refund is 90,000 VND per this allocation, not 100,000 VND. Whether shipping fees are refunded is a separate policy decision; do not automatically refund the entire shipping fee every time a new case is opened.

The server must rely on the finalized record and persistent allocations:

```text
Post-discount line value
  -> allocate down to eligible item portion
  -> apply fee rules, adjustments, and approved scope
  -> subtract consumed or reserved entitlement portions
  -> reconcile against refundable capture sources
```

Do not reuse the current cart calculation formula to recompute historical entitlements. Product prices, discount campaigns, or fee configurations may have changed since purchase.

### 5.2. Rounding must have deterministic remainders

Suppose 10,000 smallest currency units must be divided across three parts. Allocations of 3,333, 3,333, and 3,334 can be stored so the total remains 10,000. Each refund uses the portion allocated to the exact target object, rather than rounding one-third anew.

Use integers in the agreed smallest unit or a decimal type with controlled scale. Check for overflow when adding and restrict input domains. Do not use binary floating-point numbers and rely on approximate comparisons to decide whether a monetary limit is exceeded.

### 5.3. Refund bases must not duplicate entitlements

A return receipt can be evidence, but it should not create a new limit every time it is referenced. Link the basis to the source line, quantity, or entitlement unit and track the consumed portion.

If two cases both request a refund for one returned item, they must contend over that same entitlement. Simply capping each case at 90,000 VND will not stop two cases from refunding a total of 180,000 VND.

Cancellations, returns, post-purchase discounts, and compensation may have different bases. Define when they consume the same entitlement and when they stack under a separate decision; do not assume every new basis reopens the full order value.

## 6. Currency, compensation channels, and destination

Limits must include the currency code. Do not compare `100` across two different currencies as the same value. If the product supports refunds with currency conversion, define exchange-rate rules, timing, differences, and corresponding approval; do not add implicit conversions inside the limit formula.

Refunding to the original payment method and issuing store credit may consume the same commercial entitlement while having different fulfillment sources. For example, if a basis only allows 200,000 VND compensation: refunding 100,000 VND to card and issuing 100,000 VND in credit may have exhausted the entitlement, even though the capture technically still has refundable funds.

Goodwill support exceeding purchase value, if permitted by the product, must go through a separate budget and approval. Do not loosen `refund_limit` to turn refunds into a payout channel unmoored from the original basis.

Refund destination should be determined from the source transaction per integration policy. The client must not modify the recipient account or provider reference in the same request merely because the amount is within limit. Cases requiring transfer to a different destination need a separate verification and approval flow.

## 7. Object-level permissions and approval thresholds

Callers must have permission on the exact order, basis, and source transaction. A generic role such as `SUPPORT_AGENT` does not automatically grant permission to refund every order or select any merchant account.

| Principal | Permissions that may be granted | Mandatory accompanying controls |
| --- | --- | --- |
| Customer | Submit request for their own order or items | Current ownership, basis, viewable data scope |
| Support staff | Propose or intake refund amounts | Tenant, assigned group, proposal limits |
| Approver | Approve specific content | Thresholds, revision, separation of duties if required by policy |
| Refund service | Dispatch authorized commands | Reservation, approval, state, and provider mapping |
| Reconciliation job | Record outcome evidence or propose adjustments | Evidence source, adjustment permissions, and audit |

Relationships that must be verified server-side:

```text
verified actor and tenant
  -> order within permitted scope
    -> refund basis linked to exact order and entitlement portion
      -> capture actually funds the scope to be refunded
        -> operation sent to the right provider account
```

Do not load a capture solely by ID and trust that it belongs to the order in the URL. Foreign keys or equivalent constraints should enforce same-tenant relationships.

### 7.1. Approval must bind to immutable content

Approval should bind `refund_request_id`, revision, or a fingerprint of the amount, currency, basis, and allocation plan. After approval, changing any meaningful attribute must create a new revision and re-evaluate approval authority.

A flag `approved = true` is insufficient if the request still allows editing `amount` or source capture. Workers must verify the approval still matches the content about to be sent, not merely check that someone once approved the record.

### 7.2. Blocking splitting to evade thresholds

Suppose staff may self-handle up to 200,000 VND for an obligation under policy. Creating three 190,000 VND requests must not automatically become three independent items if they actually compensate the same basis or obligation group.

Define the aggregation scope for thresholds: by order, basis, time window, or specific adjustment group. Aggregation must include pending and approved items per policy. Do not pick an arbitrary time window and assume it stops every form of splitting.

Approval does not override financial limits: an authorized approver still cannot make a refund exceed source funds or entitlements. Extra support exceptions must use a separate business flow and budget.

## 8. State machine and when limits are reserved

In this example, the system reserves the budget when accepting a valid request awaiting approval. This is a design choice; products that reserve budget at approval time must re-check everything thoroughly at that point.

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: Validate and reserve limit
    PENDING_APPROVAL --> READY: Approve exact content
    PENDING_APPROVAL --> REJECTED: Reject and safely release limit
    READY --> SUBMITTING: Record start of dispatch
    READY --> CANCELLED: Not yet dispatched and safely cancelled
    SUBMITTING --> PROCESSING: Provider accepted
    SUBMITTING --> UNKNOWN: Dispatch outcome unclear
    SUBMITTING --> SUCCEEDED: Verified completion succeeded
    SUBMITTING --> FAILED_FINAL: Verified final failure
    PROCESSING --> SUCCEEDED: Completion succeeded
    PROCESSING --> FAILED_FINAL: Confirmed no refund
    UNKNOWN --> PROCESSING: Reconciliation shows still processing
    UNKNOWN --> SUCCEEDED: Reconciliation confirmed succeeded
    UNKNOWN --> FAILED_FINAL: Confirmed final failure
    REJECTED --> [*]
    CANCELLED --> [*]
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

`PENDING_APPROVAL`, `READY`, `SUBMITTING`, `PROCESSING`, and `UNKNOWN` all continue to occupy `P_s` in this policy. Status names at the provider may differ; map the semantics, not just character strings.

| Event | Limit change |
| --- | --- |
| Accept and reserve amount `q` | `P_s += q` across all consumed scopes |
| Approve or send command | Do not reserve again |
| Confirm completion | `P_s -= q`, `R_s += q` exactly once |
| Reject before dispatch is possible | `P_s -= q` |
| Final failure with conclusive basis | `P_s -= q` |
| Timeout or unclear response | Keep `P_s` unchanged |
| Redeliver already-processed notification | Do not change counters |

Do not release limits merely because `updated_at` is old or a worker's lease expired. Lease expiration only speaks to worker processing rights, not whether the provider refunded the money.

Reserving capacity before approval also carries the risk of abuse to exhaust limits. You can cap pending proposals and expire proposals that have definitely not been dispatched. Do not apply that same expiration mechanism to operations that may already have gone external.

## 9. Data model for limits and audit trail

```text
captures
  id, tenant_id, order_id
  provider_id, provider_account_id, provider_capture_ref
  captured_amount_minor, currency, state

refund_entitlements
  id, tenant_id, order_id
  source_type, source_reference
  order_terms_version, policy_version
  eligible_amount_minor, currency
  version

refund_budget_scopes
  id, tenant_id, scope_type, scope_reference
  currency
  limit_minor
  consumed_minor
  reserved_minor
  blocked_minor
  version

refund_requests
  id, tenant_id, order_id, entitlement_id
  amount_minor, currency
  plan_version, plan_fingerprint
  state, requested_by

refund_allocations
  refund_request_id, budget_scope_id
  amount_minor, currency
  reservation_state

refund_operations
  id, tenant_id, refund_request_id, capture_id
  amount_minor, currency
  provider_idempotency_key, provider_refund_ref
  state, accounting_applied_version

refund_approvals
  refund_request_id, plan_version, plan_fingerprint
  approved_by, approved_amount_minor, approved_at

refund_ledger_events
  event_id, refund_request_id, operation_id, budget_scope_id
  event_type, amount_minor, evidence_reference

command_idempotency
  tenant_id, actor_id, command_type, idempotency_key
  request_fingerprint, result_reference

outbox_events
  event_id, aggregate_id, event_type, payload, published_at

provider_inbox
  provider_id, provider_account_id, external_event_id
  received_at, processing_result
```

The model above illustrates responsibilities, not a complete schema. A request using multiple captures has multiple child operations; budget allocations must represent which portion corresponds to which operation so partial successes can be recorded.

`consumed_minor` may reflect provider refunds in a capture scope, while also reflecting recognized credits in an order-level entitlement scope. Define the meaning of each scope type, and do not sum all scopes as total actual money spent.

Useful data constraints include non-negative amounts, currency matching scope, unique idempotency keys, same-tenant relationships, and unique operation or provider refund identifiers within the integration account scope. Per-row constraints do not by themselves protect total allocations across multiple captures; transactions or equivalent coordination mechanisms are required.

Choose a clear source of truth: the ledger and counters must be updated consistently, or counters must be derived data with a defined recovery mechanism. Do not let one endpoint rely on the ledger and another rely on a stale cache while both issue commands.

## 10. Reserving limits inside a transaction

### 10.1. The race to prevent

Suppose 500,000 VND remains:

```text
T1 reads available = 500,000, wants to refund 400,000
T2 reads available = 500,000, wants to refund 400,000
T1 checks sufficient, creates request
T2 checks sufficient, creates request
Total newly reserved = 800,000, exceeding remaining capacity
```

Checking a second time on the same unprotected data can still fail. The sufficient-limit decision and the reservation write must sit inside the same consistency boundary.

### 10.2. Illustrative intake flow in Java

This is pseudocode, not a complete compilable Java implementation. The example assumes the decision data resides within the same transaction domain.

```java
RefundReceipt requestRefund(Principal principal, RefundCommand command) {
    Actor actor = authenticatedActor(principal);
    NormalizedRefundCommand cmd = normalizeAndValidate(command);

    return transaction.run(() -> {
        Replay replay = idempotency.claimOrReplay(
            actor.tenantId(), actor.id(), "REQUEST_REFUND",
            cmd.idempotencyKey(), fingerprintOfCommand(cmd)
        );
        if (replay.isCompleted()) {
            return replay.minimalReceipt();
        }

        // Lock order, basis, and all shared scopes in a canonical order.
        RefundContext context = refundContexts.lockGraphInCanonicalOrder(
            actor.tenantId(), cmd.orderId(), cmd.entitlementId()
        );
        requireCanRequestRefund(actor, context);
        requireCorrectObjectRelationships(context);
        requireCurrentRefundBasis(context);
        requireExpectedVersion(context, cmd.expectedEntitlementVersion());
        requirePositiveAmountAndCurrency(cmd, context);

        RefundPlan plan = planner.allocateOnServer(
            context, cmd.requestedAmountMinor()
        );
        requirePlanTotalMatchesRequest(plan, cmd);
        requirePlanWithinEveryBudget(plan, context);
        requireApprovalPolicyApplicable(actor, plan, context);

        RefundRequest request = refunds.createImmutablePlan(plan, actor);
        for (BudgetUse use : plan.normalizedBudgetUses()) {
            budgets.reserve(use.scopeId(), request.id(), use.amount());
            ledger.append(reservationCreated(request, use));
        }

        audit.append(refundRequested(actor, request, context));
        outbox.append(refundAwaitingApproval(request.id()));

        RefundReceipt receipt = receiptOf(request);
        idempotency.complete(receipt);
        return receipt;
    });
}
```

Points to preserve when implementing:

- `requestedAmountMinor` is the caller's desire, not an approved amount. The server validates and builds the source and budget plan.
- Normalize lines and allocations before checking totals. If the payload repeats a capture or item portion, reject or merge with overflow checks; do not check each element individually while ignoring the sum.
- Lock all related shared scopes, not just the new request. Two requests with different IDs sharing the same capture or entitlement must still contend.
- If part of the plan is ineligible, the example rolls back the entire intake. If a product allows partial outcomes, the API must explicitly describe the accepted portion rather than silently reducing the amount.
- Creating the request, reserving limits, writing the ledger, idempotency, and events must commit together or roll back together.
- Do not call the payment provider inside the limit-reservation transaction. External commands are dispatched from committed intent with proper approval.

### 10.3. Conditional update for a single scope

Another way to claim budget is a conditional update:

```sql
UPDATE refund_budget_scopes
SET reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :scope_id
  AND currency = :currency
  AND version = :expected_version
  AND :amount_minor > 0
  AND limit_minor - consumed_minor - reserved_minor - blocked_minor
      >= :amount_minor;
```

Check that exactly one row was updated. If not, reload and resolve the conflict or reject based on the new state; do not proceed as if funds were reserved.

This SQL only protects one scope. A multi-scope plan still requires a transaction: if updating the capture succeeds but the entitlement scope fails, the former must roll back. Authorization, refund basis, approval, and data relationships are also not proven by this SQL statement alone.

A consistent lock ordering helps reduce deadlocks. If a transaction must be retried due to conflict, re-run checks against current data; do not replay a decision based on a stale balance.

## 11. From approval to provider: do not re-reserve and do not release early

Upon approval, the request transitions to `READY` with the exact `plan_version` and `plan_fingerprint`. That amount already occupies budget, so do not add to `P_s` again when the worker begins sending.

A worker flow may:

1. Load the request, approval, and child operations; verify tenant, content, and state.
2. In a transaction, verify the reservation is still valid and sensitive conditions have not been invalidated. Record the operation as preparing to send with a stable identifier and commit.
3. Call the mapped provider account, refunding against the exact capture and amount stored on the operation.
4. Record the evidenced response in the next transaction. An acceptance response transitions to processing only if that is the protocol's meaning.
5. When a final outcome arrives, move the amount from reserved to consumed or release it exactly once.

Marking as submitting is a local boundary distinguishing commands that can still be safely cancelled from commands that may have gone external. A worker stopping right afterward might not have sent yet, but the system should not use that guess to release capacity and create a new refund.

If the process crashes after the provider executed but before recording, use the same operation identifier or query the outcome. An external refund cannot be rolled back by rolling back the database.

If approval or policy is revoked before dispatch, an unsent command can be blocked. If it may already have been sent, reconcile and handle according to actual capabilities, without promising that local revocation will retrieve refunded money.

## 12. Idempotency protects retries; limits protect even new keys

Illustrative idempotency scope:

```text
(tenant_id, actor_id, command_type, idempotency_key)
```

The request fingerprint includes order, basis, expected version, requested amount, currency, and meaningful choices. The allocation plan decided by the server on the first run is saved immutably with the request.

When replaying the same already-accepted command, return the minimal receipt of the old request. Do not recompute current remaining balance and silently alter the plan. If content changes, it must be a new decision and still subject to limits.

| Case | Expected behavior |
| --- | --- |
| Same key, same actor, same content | Same request or receipt |
| Same key but changed amount, currency, or basis | Reject due to differing content |
| Two requests with same key arrive concurrently | Single acceptance via unique constraint or equivalent reservation mechanism |
| New key while old request is still `UNKNOWN` | Old funds still occupy budget; not treated as unrefunded |
| Worker resends same operation | Use stable provider identifier per integration contract |
| Different actor uses same key string | Does not receive original actor's private data |
| Key retention expires | Ledger, state, and limits still protect business outcome |

Application-side keys and provider-side keys are two separate layers. Do not assume every provider has the same deduplication scope or retention window. If safe resending cannot be assured, prefer querying, reconciling, or exception handling over dispatching a new command.

For requests using multiple captures, each child operation needs its own stable identifier. If operation A succeeded while B failed definitively, handle only part B under an appropriate decision; do not re-issue the entire total as a new refund.

## 13. Callbacks, partial outcomes, and reconciliation

### 13.1. Recording outcomes exactly once

Authenticating the callback source is the first condition, not sufficient by itself to credit the ledger. The receiving flow must:

1. Verify the message under the integration protocol and identify the right provider account.
2. Map to the stored internal operation, capture, tenant, amount, and currency.
3. Verify status semantics and final-outcome evidence.
4. In a transaction, write to inbox, lock the operation and related reservations, and apply the change only if not already applied.
5. Move the exact `P_s` portion to `R_s`, or return `P_s` if definitely final-failed.
6. Write ledger, state, and notification outbox within the same consistency boundary.

The inbox deduplicates identical event IDs, yet providers can send multiple event IDs for the same refund. Therefore add protection via operation state, external refund identifier, and an accounting-applied marker.

A success callback arriving after a successful API response is not a new refund. Likewise, an API response merely confirming acceptance must not increment `R_s` before completion evidence.

Once success is recorded, a stale or conflicting notification does not automatically revert to failure and reopen limits. Reconciliation or a separate authoritative adjustment event is required, never rewriting history to manufacture a new balance.

### 13.2. Do not use a single overall status to release all parts

Consider a 550,000 VND refund plan comprising A: 300,000 and B: 250,000. If A succeeded while B is outcome-unknown:

| Scope | Consumed from plan | Still reserved from plan |
| --- | --- | --- |
| Capture A | 300,000 | 0 |
| Capture B | 0 | 250,000 |
| Shared refund basis | 300,000 | 250,000 |

The overall request can display partially refunded and awaiting the remainder. Do not mark the entire 550,000 VND succeeded, nor release everything because one branch failed.

If B fails finally, return only the 250,000 VND reservation across the corresponding scopes. Part A remains consumed. If B succeeds, transition only the 250,000 VND to consumed; do not transition 550,000 VND again.

### 13.3. External sources of change must enter the same ledger

Refunds from the provider dashboard, other support tools, or legacy systems also consume capture funds. If they do not participate in the local protocol, an ingestion and reconciliation mechanism is needed.

When ingesting an external refund, check via trusted mapping whether it is actually an internal operation currently `UNKNOWN`. If it is the same operation, update the old outcome instead of recording another refund. If it is genuinely another item, record it accurately and reduce subsequent refundable capacity.

Even if it is not yet known which commercial basis an out-of-band item corresponds to, still reflect that it consumed capture funds and block the scopes needing investigation per policy. Do not ignore it simply because mapping is incomplete.

New disputes or adjustments may overlap with already-refunded portions. Cross-check source identifiers and related amounts to avoid double-counting. When classification is uncertain, block new commands in the affected scope and escalate to reconciliation; do not assume the sum of two notifications always represents distinct amounts.

## 14. APIs reporting remaining amounts and changing conditions

An API may let the client preview the refundable amount:

```http
GET /orders/{orderId}/refund-quote?entitlementId=entitlement-example
```

Illustrative response:

```json
{
  "currency": "VND",
  "maxRequestableMinor": 200000,
  "entitlementVersion": 7,
  "quoteReference": "quote-example"
}
```

This is a preview based on permissions and data at read time, not a reservation. When accepting the actual command, the server must re-check and reserve budget consistently:

```http
POST /orders/{orderId}/refund-requests
Idempotency-Key: refund-example
Content-Type: application/json

{
  "entitlementId": "entitlement-example",
  "requestedAmountMinor": 200000,
  "currency": "VND",
  "expectedEntitlementVersion": 7
}
```

Actor and tenant come from verified context. The client does not dictate `consumedMinor`, `reservedMinor`, provider reference, status, approver, or refund destination arbitrarily.

Even if the basis version has not changed, the capture limit may have changed due to another request. Thus the quote's version does not replace checking all current scopes.

When the requested amount is no longer available, return a conflict or business error per contract. Do not automatically lower the amount confirmed by the user and send a different sum without notice. If supporting refunding up to the remaining maximum, that must be an explicit command type with clear semantics and proper confirmation.

Internal error codes may distinguish `AMOUNT_EXCEEDS_AVAILABLE`, `ENTITLEMENT_ALREADY_USED`, `PLAN_CHANGED`, `APPROVAL_REQUIRED`, and `RESULT_UNKNOWN`. External APIs must avoid exposing the existence of transactions or bases the actor is not authorized to view.

## 15. Audit and monitoring to reconstruct decisions

A limit-reservation event may record:

```json
{
  "eventType": "REFUND_BUDGET_RESERVED",
  "eventId": "event-example",
  "tenantId": "tenant-T",
  "orderId": "order-example",
  "refundRequestId": "refund-example",
  "entitlementId": "entitlement-example",
  "amountMinor": 200000,
  "currency": "VND",
  "planVersion": 1,
  "planFingerprint": "fingerprint-example",
  "actorId": "support-user-example",
  "policyVersion": "refund-policy-v3",
  "correlationId": "correlation-example"
}
```

Detailed ledgers must link each scope, operation, delta, timestamp, evidence, and before–after state where needed. Approvals must trace who approved which exact version. Manual adjustments require a reason and dedicated permission, not merely editing counters directly.

Do not log provider secrets, cookies, payment method tokens, or full sensitive financial data for convenience in investigation. Events can use internal IDs and references to protected evidence.

Useful signals include:

- Repeated over-limit requests or changing amounts while reusing keys.
- Multiple cases for the same source entitlement or multiple amounts just under approval thresholds.
- Long-lived `UNKNOWN` items, reservations without matching operations, or vice versa.
- Discrepancies between ledger and counters, or between captures and refunds at the provider.
- Out-of-band refunds appearing after a request already reserved the same balance.
- Outcomes mismatching currency, provider account, or planned amount.

Alerts support investigation and detecting broken processes. Do not automatically raise limits or mark items failed just to make alerts disappear.

## 16. Testing logic attack chains

Tests must verify ledger, reservations, request state, operations, and outbound command counts. Seeing only HTTP 200 or 409 does not prove money was not refunded twice.

| Category | Scenario | Outcome to prove |
| --- | --- | --- |
| Normal flow | Capture has funds, valid basis, one approved refund | Budget reserved properly, success moves `P` to `R` once |
| Source limit | Authorization only, not yet captured | Not used as refund source in this model |
| Exceeds capture | Basis permits more than remaining capture funds | Does not refund beyond source funds |
| Exceeds entitlement | Capture has ample funds, basis permits less | Commercial limit still enforced |
| Anomalous amount | Negative, zero, wrong scale, or overflow-inducing | Blocked before reserving limit |
| Currency mismatch | Currency does not match scope | No raw-number comparison or implicit conversion |
| Wrong relationship | Capture or basis from another order | No command dispatched, no out-of-scope data leaked |
| Different tenant | Actor or transaction outside tenant | Does not reserve or consume unauthorized source |
| Two concurrent requests | 500,000 left, two requests of 400,000 each | Cannot reserve 800,000 total |
| Different-key requests | Two new keys compensating one entitlement | Shared limit still blocks, not relying only on key |
| Duplicate lines | Same capture or item portion repeated in payload | Total normalized or rejected, does not bypass via per-line check |
| Two return cases | Same entitlement unit placed into two cases | Limit does not double when creating a new basis |
| Approval splitting | Multiple amounts below threshold for same obligation group | Aggregated per policy scope and approval enforced |
| Post-approval edit | Change amount or capture after approval | Old approval no longer matches, worker does not send |
| Stale quote | Another request consumes balance after quote fetch | Actual command re-checks, does not trust stale displayed figure |
| Timeout after processing | Provider refunded but response lost | Kept `UNKNOWN`, not released to create a new item |
| Retry same key | Response lost after committed intake | Same request, no extra limit reserved |
| Content change same key | Change amount, currency, or basis | Rejected due to different fingerprint |
| Duplicate callback | Same event ID arrives multiple times | Reservation moves to consumed once |
| Callback different ID | Two events report the same refund | `R` not incremented twice |
| Mis-mapped callback | Genuine message with wrong capture, amount, or currency | Not recorded against mismatched operation |
| Notification ordering | Success recorded then stale notification arrives | State does not regress to reopen limit |
| Partial outcome | Capture A succeeded, B unclear | Only A moves to consumed; B retains reservation |
| Single-branch failure | A succeeded, B failed finally | Only part B released; whole request not re-issued |
| Multiple channels | Card refund then credit issued for same basis | Total entitlement does not exceed accepted scope |
| Discounts and rounding | Refund multiple parts in different orders | Total does not exceed persistent allocation |
| Transaction failure | Failure after reserving first scope before second scope | Unaccepted plan rolls back together |
| Out-of-band refund | Provider has refund not yet recorded locally | Ingested or reconciled; consumed source not ignored |
| Overlapping dispute | Same funds have multiple notification types | Not double-subtracted; unclassified amounts controlled appropriately |
| Destination change | Actor edits recipient account in normal request | Right to change destination not inferred from sufficient balance |
| Cancel in-flight request | Worker may already have dispatched command | Not released merely because user clicked cancel |

For races, use controlled synchronization points so transactions hit the balance check-and-reserve point simultaneously. Do not merely send two requests and hope the OS schedules the exact race.

Verify properties across command sequences: non-negative amounts, no new command accepted exceeding remaining capacity, each operation applies its change once, capture allocations sum to the refundable portion, and scopes consistently reflect consumed portions. For external events causing shortfalls, verify the system records reality, blocks new dispatches, and escalates to reconciliation rather than masking discrepancies.

## 17. Practice exercise

Given the initial design:

```java
void refund(String orderId, long amount) {
    requireSupportRole();
    Order order = orders.find(orderId);
    if (amount <= order.total() - order.refundedAmount()) {
        provider.refund(order.paymentReference(), amount);
        order.setRefundedAmount(order.refundedAmount() + amount);
        orders.save(order);
    }
}
```

Analyze:

1. Does the order total prove funds were captured and remain refundable?
2. Does `refundedAmount` represent succeeded items or also processing ones? Where do timed-out items sit?
3. What will two requests of 400,000 VND each against 500,000 VND remaining cause?
4. Are capture, basis, and actor bound to the right tenant and scope?
5. When the provider succeeds but `save` fails, what will a retry do?
6. If an order has multiple captures, multiple discounts, and multiple return cases, which scopes is the formula above missing?
7. Where are approval and permission to change payout destination controlled?

A fix needs a refund basis, immutable allocation plan, shared scopes, transactional reservation, version-bound approval, stable operations, idempotency, callbacks, and reconciliation. Use both the two-concurrent-requests case and the case where one operation succeeds while another is unclear to prove no funds can be improperly reused.

## 18. Key takeaways

- Maximum refund amount must satisfy both capture sources and business entitlements; order total is insufficient as the sole limit.
- Reserved, processing, and unknown-outcome amounts all reduce the remaining refundable capacity.
- Two requests with different IDs must still contend on the same capture or source entitlement to prevent over-refunding.
- Approved amounts and allocations must bind to versions; splitting requests must not bypass thresholds for the same obligation.
- Success moves limit from reserved to consumed; only conclusive failure permits release, and each change applies once.
- Multiple captures, multiple compensation channels, and external events require ledgers and reconciliation to preserve fund boundaries and decision history.
