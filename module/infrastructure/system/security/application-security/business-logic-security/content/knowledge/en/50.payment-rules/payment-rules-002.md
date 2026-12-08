# Payment amount integrity

A technically successful payment request does not prove an order has been paid the right amount. A backend can receive a valid webhook signature yet match the wrong order, credit a single transaction twice, use the wrong currency unit, or mark a new order revision as paid using the amount from an old revision.

In the **Payment Rules** chapter, payment amount integrity is the requirement to keep the amount due, the amount authorized to collect, the amount actually collected, and the amount refunded in a business-valid relationship at all times. This is a business logic security problem: users can tamper with payloads, reorder API calls, send concurrent requests, or replay notifications to find a path that makes the system accept the wrong amount.

## 1. Objectives, scope, and assumptions

After this lesson, you should be able to:

- Identify the authoritative source of the payment amount and currency.
- Bind a payment attempt to the exact order, revision, receiving account, and payable obligation.
- Distinguish authorization, capture, settlement, and refund when deciding business state.
- Prevent under-collection, over-collection, or duplicate collection caused by retries, concurrent operations, and repeated callbacks.
- Design checks based on invariants and committed data rather than relying solely on payment gateway response codes.

The primary example is a prepaid order with one finalized commercial revision, one settlement currency, and one external amount to collect. The system may allow multiple captures, provided their total obeys the payable obligation. Deposits, installments, tips, incremental authorizations, or multi-currency models require explicit extension rules; do not infer them from this example.

This lesson focuses on amount correctness within the application flow. Signature verification mechanisms, status names, and specific parameter units depend on the provider integration; the adapter must translate them into defined internal semantics.

## 2. Amount tampering attacks and subtler variants

Suppose an order has a total payable of 1,200,000 VND, but the frontend sends:

```http
POST /orders/ord_701/payments
Content-Type: application/json

{
  "amountMinor": 1200,
  "currency": "VND",
  "orderRevision": 8,
  "paymentStatus": "PAID"
}
```

If the backend uses this amount directly to create the transaction and only checks that the transaction succeeded, the buyer can pay 1,200 VND for a 1,200,000 VND order.

The payment creation contract may accept only fields representing client intent and expectations:

```json
{
  "paymentMethodReference": "method_ref_29",
  "expectedOrderRevision": 8
}
```

The server validates order permissions, resolves the payable snapshot, and creates the payment attempt from that snapshot. If the API still accepts an amount to verify whether the UI is in sync, that value is strictly a matching precondition; it must never become the source determining the amount to collect.

Other variants must also be considered:

| Abuse method | Possible discrepancy |
| --- | --- |
| Changing currency while keeping the numeric value | Collected funds have a different economic value from the amount due |
| Modifying the order after creating a payment attempt | Paying for a cheap order while unlocking fulfillment of an expensive one |
| Replaying webhooks | Crediting one collection multiple times |
| Using a transaction from another receiving account | Marking paid even though funds went to the wrong party |
| Sending two parallel capture commands | Total collected exceeds limit even though each command looks valid alone |
| Treating an authorization result as a capture | Shipping goods without collecting funds under prepaid policy |
| Timing out and creating a new transaction | The old transaction may still succeed, causing duplicate collection |
| Sending negative, huge, or invalid decimal numbers | Bypassing limits, integer overflow, or wrong units |
| Applying an old callback to a new revision | Paid amount does not match the goods to be delivered |

## 3. Clearly define each type of amount

### 3.1. Payable amount of a revision

A simple model can define:

```text
committedPayableMinor =
    item total after discounts
  + payable tax
  + payable shipping fee
  + allowed fees
```

Discount ordering, tax calculation, and rounding must follow the system's commercial policy. For tax-inclusive prices, do not add tax a second time.

Once finalized, this amount belongs to a specific revision. If contents affecting the payable amount change, a new revision or controlled modification workflow is required; never mutate numbers underneath an in-flight payment attempt.

### 3.2. Authorization is not capture

| Concept | Meaning in the application model |
| --- | --- |
| Expected amount | Amount the system determines must be paid for a finalized scope |
| Authorized amount | Amount the provider confirms is permitted to be collected under authorization terms |
| Captured amount | Amount the provider confirms has undergone the collection step per integration semantics |
| Settled amount | Amount settled according to the provider's cycle and process |
| Refunded amount | Refunded amount confirmed by the provider |
| Net payout | Amount transferred to the account after fees, refunds, or related adjustments |

An authorization can expire, be canceled, or be only partially captured. In a prepaid model requiring capture, an "authorized" state is not sufficient to mark an order as paid.

Conversely, a system may allow order preparation after authorization under a separate policy. In that case, status names and fulfillment permissions must accurately reflect that policy rather than equating "ready for preparation" with "paid in full."

Gateway fees and net payout are not the amount the customer paid for the order. For example, if a customer pays 1,200,000 VND and the merchant receives 1,176,000 VND after fees, that does not mean the customer still owes 24,000 VND.

### 3.3. Event amounts may be cumulative or incremental

A webhook may contain the cumulative captured total to date, or only the value of one specific capture. These two data types must not be summed the same way.

For example, if the provider sends two snapshots with cumulative capture totals of 400,000 and 1,200,000 VND, adding them to get 1,600,000 VND is wrong. The adapter must distinguish cumulative state updates from independent financial operations.

## 4. Amount invariants

### 4.1. Right order, revision, currency, and account

Every payment used to recognize an obligation as satisfied must be bound to:

```text
tenant
orderId
orderRevision or payment snapshot
currency
provider
providerAccount or merchantAccount
providerPaymentReference
```

Transaction identifiers must be resolved within the provider's exact account namespace. Never assume an ID string can substitute for checking the receiving account or tenant.

The payment reference must be linked from the server-side attempt creation flow or from a controlled transaction import workflow. Never trust `orderId` in metadata that a client could modify.

### 4.2. Collection does not exceed granted permission

For a fixed authorization without incremental increases:

```text
0 <= cumulativeCapturedForAuthorization <= authorizedAmount
```

For a revision and system-managed capture operations:

```text
confirmedCapturedMinor + reservedCaptureMinor
<= expectedExternalMinor
```

`reservedCaptureMinor` is the budget currently held for collection commands without a definite outcome yet. It is not collected money and must not be used to mark an order as paid.

The second invariant must hold across all attempts associated with the same obligation, not merely per attempt. If each attempt were permitted to collect the full 1,200,000 VND, two attempts together could collect 2,400,000 VND.

### 4.3. Refunds do not automatically recreate collection permission

In a simple refund model:

```text
0 <= confirmedRefundedMinor <= confirmedCapturedMinor

confirmedRefundedMinor + reservedRefundMinor
<= refundableCapturedMinor
```

Actual refundability may also depend on disputes, processing deadlines, and payment method rules. The model must precisely determine `refundableCapturedMinor`.

Never mechanically apply the formula "remaining due = order value - captured + refunded." A refund after a return does not automatically create an obligation to re-collect from the customer. Historical paid state, refund state, and new payment obligations are separate concepts.

### 4.4. Conditions to recognize payment in full

In the example using only external payment funds:

```text
confirmedCapturedMinor == expectedExternalMinor
and currency, receiving account, and revision all match
and no discrepancy is blocking recognition under policy
```

Do not round a shortfall up to paid using an undefined "tolerance." Do not allow the customer to send a flag ignoring the difference.

If an unexpected over-capture is detected, record the transaction truthfully and route the discrepancy for handling. Do not subtract actual received funds from the data just to force the invariant back to true; nor should every excess automatically be treated as valid revenue.

## 5. Currency units, numeric types, and rounding rules

### 5.1. Same number does not mean same value

The number `1200` can represent 1,200 currency units or 12 currency units if a parameter is specified in hundredths of a unit. Unit conventions must be explicit at every boundary.

Internally, one design stores integers in the smallest configured unit alongside the currency code. The adapter converts to the provider's specific parameter convention.

Do not assume every currency multiplies by 100. Nor assume standard library currency metadata is always sufficient to describe a specific payment API's conventions. Configure mappings and validate them against the integration contract in use.

### 5.2. Avoid precision loss and overflow

- Do not use `float` or `double` as an authoritative source for money.
- When using integers, check for overflow in both multiplication and summation.
- When calculating percentages with decimals, specify precision, rounding mode, and when conversion back to currency units occurs.
- Bound amounts by business and integration limits in addition to data type limits.
- Never truncate fractions, strip characters, or cast lossily just to make a request "valid."
- Parse numbers only in a defined machine format; locale-formatted display strings should not enter payment calculations directly.

Percentage discounts can leave remainders when allocated down to line items. The system needs a remainder-allocation rule so line totals sum to the finalized order amount and future refunds remain explainable.

### 5.3. Zero amount is a separate business flow

A valid order may have an external payable amount of 0 after promotions or after being paid by valid internal tender. In that case, the system can use a confirmation flow requiring no external collection.

Do not call a payment gateway with value 0 and treat any favorable response as proof the order was paid. Do not clamp negative values to 0 via `max(amount, 0)` to hide calculation bugs. Negative payable amounts must be rejected or handled in a dedicated credit/adjustment model.

### 5.4. Multi-currency requires an explicit agreement

If the displayed currency differs from the actual settlement currency, it must be clear which price is informational and which is committed. A conversion quote must bind source, target, expiration, rounding mode, and scope of use.

Never compare two integers from two different currencies as if they were equivalent. Never use the current exchange rate to rewrite the amount of an already accepted historical transaction.

## 6. Finalize the snapshot and lock payment scope

A payment snapshot may contain:

```text
PaymentSnapshot
  id, tenant_id, order_id, order_revision
  committed_payable_minor, expected_external_minor, currency
  pricing_revision, tax_revision
  internal_tender_allocations
  created_at, status
```

The payment attempt references this snapshot instead of re-reading a changing order:

```text
PaymentAttempt
  id, snapshot_id, provider, provider_account_id
  provider_payment_reference
  intended_amount_minor, currency
  state, version
```

An order-finalization flow might:

1. Lock or check the order version.
2. Validate payable status and caller permissions.
3. Recompute pricing, promotions, taxes, and fees per policy.
4. Create the snapshot and transition to a state disallowing edits to relevant contents.
5. Create the attempt along with the outgoing command or outbox record.
6. Commit before calling the provider.

Not every request has to keep the exact same state design, but there must be a clear boundary between still-editable data and the scope already used to collect funds.

### 6.1. Order changes while payment is in flight

If business rules allow edits while an old attempt exists, close the old revision or separate an adjustment workflow. Never just change the total on the same snapshot.

When an old callback arrives, it still belongs to the old snapshot. The system does not use that result to automatically mark the new revision paid. Depending on the model, reconciliation, cancellation, refund, or allocation of funds via an authoritative workflow may be needed; that allocation is never decided by the callback payload itself.

## 7. Transaction model for capture budget

### 7.1. Reserving budget for a collection command

Suppose the amount due is 1,200,000 VND and 800,000 VND has been captured. Two requests both try to capture an additional 400,000 VND.

If both read "400,000 remaining" and then call the payment gateway, the final total could become 1,600,000 VND. A transaction that only protects writing the result after the call is too late.

Budget must be reserved before sending the external command:

```text
Preparation transaction:
  lock payment obligation / snapshot
  check permissions, state, version, and idempotency
  check captured + reserved + requested <= expected
  check usable portion remaining on authorization
  create CaptureOperation with a stable identifier
  increase reservedCapture
  write outbox or intent to call provider
Commit

Dispatch step:
  use fixed provider idempotency key for CaptureOperation

Confirmation transaction:
  verify result belongs to the right operation
  convert reservation into confirmed capture exactly once
  update obligation state and related events
Commit
```

Reserving budget does not mean the provider has collected the funds. Upon confirmed success, decrease the corresponding reservation and increase captured within the same transaction, ensuring an amount is never counted in both buckets or in neither.

### 7.2. Conditional update example

Assuming the obligation table already has non-negative amount constraints and parameters are bounded to avoid overflow:

```sql
UPDATE payment_obligations
SET reserved_capture_minor = reserved_capture_minor + :amount_minor,
    version = version + 1
WHERE id = :obligation_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND state = 'COLLECTING'
  AND version = :expected_version
  AND :amount_minor > 0
  AND confirmed_captured_minor <= expected_external_minor
  AND reserved_capture_minor
      <= expected_external_minor - confirmed_captured_minor
  AND :amount_minor
      <= expected_external_minor
         - confirmed_captured_minor
         - reserved_capture_minor;
```

Verify that exactly one row was updated. Create the operation and command result in the same transaction; if a later step fails, the reservation also rolls back.

This query illustrates the obligation-level budget; it does not yet check an attempt's authorization budget. If multiple operations share the same authorization, that part also needs locking or a conditional update on the corresponding shared resource.

### 7.3. Do not hold transactions open across network calls

Providers can be slow, time out, or process asynchronously. Do not rely on holding database locks across network calls to make an external system part of a local transaction.

Instead, persist the intent and state first, call using a stable identifier, and confirm in a separate transaction. Other write paths must respect that reservation and uncertain state.

## 8. Java example: domain check for capture amount

The snippet below only validates the amount domain of a capture request. Values must come from internal snapshots and operations under the application's concurrency control.

```java
import java.util.Objects;

public final class CaptureAmountRules {
    public static void requireCaptureFits(
            String expectedCurrency,
            long expectedExternalMinor,
            long confirmedCapturedMinor,
            long reservedCaptureMinor,
            String captureCurrency,
            long requestedMinor,
            long availableOnAuthorizationMinor) {

        Objects.requireNonNull(expectedCurrency);
        Objects.requireNonNull(captureCurrency);

        if (!expectedCurrency.equals(captureCurrency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        if (expectedExternalMinor < 0
                || confirmedCapturedMinor < 0
                || reservedCaptureMinor < 0
                || availableOnAuthorizationMinor < 0) {
            throw new IllegalStateException("Invalid payment state");
        }
        if (requestedMinor <= 0) {
            throw new IllegalArgumentException("Capture must be positive");
        }

        long alreadyCommitted = Math.addExact(
                confirmedCapturedMinor, reservedCaptureMinor);

        if (alreadyCommitted > expectedExternalMinor) {
            throw new IllegalStateException("Payment budget inconsistent");
        }

        long afterReservation = Math.addExact(
                alreadyCommitted, requestedMinor);

        if (afterReservation > expectedExternalMinor) {
            throw new IllegalArgumentException("Capture exceeds amount due");
        }
        if (requestedMinor > availableOnAuthorizationMinor) {
            throw new IllegalArgumentException("Authorization insufficient");
        }
    }

    private CaptureAmountRules() {}
}
```

`availableOnAuthorizationMinor` must reflect both confirmed captures and unresolved reservations on that same authorization; do not pass the original authorization amount on every call.

This method does not check access permissions, merchant account, revision, authorization expiration, idempotency, or provider limits. Returning normally does not reserve the budget by itself: the service must still perform the conditional write or lock the same data inside a transaction.

`Math.addExact` detects `long` overflow; business limits and integration limits are typically lower than `long` bounds and require separate checks. Arithmetic or domain errors must be handled cleanly, rolling back when needed rather than being masked by truncating the amount.

## 9. Idempotency in internal commands and provider commands

### 9.1. Two deduplication layers with distinct purposes

| Layer | Purpose |
| --- | --- |
| Internal API idempotency key | Recognize that the client is resending the same intent |
| CaptureOperation identifier | Represent one stable internal collection operation |
| Provider-side idempotency key | Help the provider recognize retries of the same operation per integration contract |
| Recorded financial transaction constraint | Prevent the same outcome from being booked twice |

Do not generate a new provider idempotency key on every retry of the same CaptureOperation. Likewise, do not reuse one key for two different amounts or two semantically different transactions.

The API key should be bound to tenant, actor or authorized scope, command type, target object, and content fingerprint. Same key with a different amount, currency, attempt, or revision must be detected.

### 9.2. Timeout is an unknown outcome, not a definite failure

If a capture command is sent and times out, the provider may have already collected the funds. Immediately marking the operation failed, releasing the reservation, and creating a new operation can cause duplicate collection.

The operation needs a state like `UNKNOWN` or `PENDING_RECONCILIATION`. Hold the uncertain budget until evidence is strong enough to record success or release per the integration contract.

A simplified state machine for an operation:

```mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> SENT: Sent with stable identifier
    SENT --> SUCCEEDED: Capture success confirmed
    SENT --> FAILED_DEFINITIVE: Confirmed unable to collect under operation
    SENT --> UNKNOWN: Result lost or timeout
    UNKNOWN --> SUCCEEDED: Verified result retrieved or received
    UNKNOWN --> FAILED_DEFINITIVE: Sufficient evidence of non-collection finality
```

"Definite failure" must have a meaning aligned with the provider. A network error message or not seeing a webhook yet does not prove the operation cannot succeed later.

Idempotency keys may have their own retention periods and scopes. When a key expires or its validity is unclear, query and reconcile the old operation before deciding on a new one. Do not promise "exactly once" merely because an idempotency header exists.

## 10. Verify and process webhooks with accurate amounts

A valid signature protects message origin and integrity per the integration mechanism; it does not by itself prove the transaction paid the right amount for the target order.

A conceptual pipeline:

1. Verify the notification per the integration mechanism, on the exact raw data if required by the signature scheme.
2. Identify the valid provider account using controlled configuration.
3. Identify the event and persist it to a durable inbox or process in a transaction before acknowledging receipt per contract.
4. Look up the attempt/operation from known bindings, rather than blindly trusting client-embedded metadata.
5. When needed, query authoritative status from the provider.
6. Reconcile target object, account, currency, amount, and authorization/capture/refund semantics.
7. Lock relevant data, prevent duplicate accounting, record the result, and update the obligation.
8. Write the outbox entry for follow-up actions, then commit.

### 10.1. Event deduplication differs from transaction deduplication

The inbox can use a unique key consisting of provider, account, and event ID to block redelivery of the same event.

However, one capture transaction can appear across multiple distinct events. Deduplicating only by event ID can still double-credit the same collection. A financial business identifier for the capture/refund scoped to the right account, or a non-additive cumulative state update mechanism, is required.

Example:

```text
Event E1: capture C9 succeeded, 1.200.000 VND
Event E2: payment updated, still referencing capture C9
```

The system must record C9 once, not treat E1 and E2 as two independent sums of money.

### 10.2. Event order is not state order

An older webhook can arrive after a newer webhook. Do not let an "in progress" event overwrite a confirmed capture result just because it arrived later.

A valid state machine, identified financial data, and a lookup process for conflicts are needed. Refunds and disputes are new business operations, not reasons to rewrite a historical capture as "never collected."

### 10.3. Mismatched amounts must be retained for investigation

If a verified notification reports a different collected amount from the snapshot, do not automatically mark the order paid just because the event says "success." Save the event, record the financial reality in the appropriate model, set a discrepancy state, and block dependent steps if policy requires.

Never completely ignore an actual transaction just because the application did not expect it. Discrepancies can come from out-of-band actions, misconfiguration, or vulnerabilities; they require reconciliation and auditable handling.

## 11. Partial payments and multiple funding sources

### 11.1. Distinguish discounts from payment tenders

Coupons reduce the payable value according to policy. Wallet balances or gift cards are typically tenders used to satisfy the obligation, with a corresponding ledger model. Never subtract the same value in both discounts and payments.

If valid internal tender has been recorded:

```text
expectedExternalMinor =
    committedPayableMinor - committedInternalTenderMinor
```

Verify the result is non-negative and do not treat a merely reserved internal amount as completed. If a workflow has only reserved a wallet or gift card, the snapshot may anticipate the tender allocation, but the "paid in full" condition must still wait for that internal tender to commit successfully.

### 11.2. Multiple captures still share one obligation

For an external payable of 1,200,000 VND:

```text
Capture C1 succeeded: 400.000
Capture C2 succeeded: 800.000
Total recognized:     1.200.000
```

A 400,000 VND capture does not make the order paid in full. Capture C2 requires the remaining budget, while C1 must not be repeated under another event.

If multiple people pay one order or multiple methods are used, share an obligation and allocation so each flow does not think it can collect the full amount. Do not merely sum results at the end and discover an overage afterward.

### 11.3. Deposits and collecting the balance

A 20% deposit is not an underpayment if that is the finalized policy. Model separate obligation milestones: due amount, future amount, and fulfillment conditions for each milestone.

Do not let the client choose a small percentage and then use a "payment success" status to unlock full shipping rights. Ratios, due dates, and unlocked entitlements must be determined by business rules.

## 12. Refunds, cancellations, and disputes

A refund command must cross-check the original capture, currency, remaining refundable balance, and actor permissions. If two refunds run concurrently, reserve refund budget so the total cannot exceed the allowed limit.

For example, 1,200,000 VND was captured and 800,000 VND was refunded. Two requests each trying to refund another 400,000 VND must not both be granted budget.

Refund commands also need stable operations, idempotency, and an uncertain state on timeout. Do not reduce revenue or increase the refunded total twice when receiving repeated callbacks.

After a partial refund due to a return, update the return workflow and corresponding refund state. Never automatically set the order back to unpaid and re-collect the refunded amount.

Chargebacks or disputes have their own rules and cash flows and are not always equivalent to an application-initiated refund. They must be recorded separately and routed to appropriate risk, reconciliation, or fulfillment-hold policies.

## 13. Authorization and less obvious write paths

Buyer-facing APIs are not the only ones that can corrupt amounts. Write paths include:

- Order-based or authorization-based collection APIs.
- Admin pages for adjustments and manual captures.
- Retry, reconciliation, and timeout-handling jobs.
- Webhooks, transaction import files, or accounting integrations.
- Customer support tools and remediation tasks.

Each path needs object-level and operation-level permissions. Permission to view an order does not imply permission to collect additional funds or issue refunds. Tenant and merchant account must be established from authorized scopes, not arbitrary fields in the payload.

If exceptions for collecting differences, changing prices post-approval, or refunding above normal limits are needed, design dedicated commands with corresponding authority, reason, and approval workflows. Do not add a `skipAmountCheck` flag for ordinary clients.

Direct table edits to set `paid = true` break the link between commercial state and financial evidence. Remediation workflows must record why the change happened, who authorized it, and which obligation or transaction was recognized.

## 14. Testing business logic attack scenarios

Tests must inspect the snapshot, operations, reservations, recorded transactions, and fulfillment permissions after transactions complete.

| Scenario | Outcome and invariants to verify |
| --- | --- |
| Client alters amount to less than order total | Attempt creation amount still follows snapshot or request is rejected |
| Client changes currency while keeping number | Funds in another currency are not used to satisfy the obligation |
| Sending negative, disallowed zero, invalid fraction, or oversized numbers | No lossy casting, no overflow, no shipping entitlement created |
| Creating attempt for another user's order | Object-level authorization is enforced |
| Using transaction from another tenant or merchant account | Collection is not misassigned |
| Changing revision after creating attempt, then receiving old callback | Only the corresponding revision is recorded per valid workflow |
| Authorization succeeded without capture | Not marked collected under a capture-required model |
| Two captures contending for the remaining budget | Only the valid amount is reserved and dispatched |
| Two different attempts both paying the full order | Shared obligation prevents granting two full budgets |
| Response lost after capture succeeds | Retrying the same operation does not create a new collection |
| Timeout with unknown outcome | Reservation is not released without basis |
| Same idempotency key with altered amount or currency | Conflict; new content is not executed |
| Same event delivered multiple times | No duplicate accounting |
| Two different event IDs referencing one capture | Capture is recorded only once |
| Two events carrying cumulative capture totals | Snapshots are not summed as two incremental transactions |
| Old callback arrives after newer state | State does not regress and confirmed financial details are not lost |
| Gateway fee makes net payout lower than capture | Customer is not treated as owing the deducted fee |
| Two refunds contending for remaining refundable amount | Total refunded and reserved never exceeds refundable authority |
| Failure after reserving budget but before creating operation | Local transaction rolls back completely |
| Unexpected capture confirmed as real | Discrepancy recorded and reconciled; reality is not hidden |

For concurrency tests, synchronize two threads at the point where both prepare to reserve budget. After completion, inspect total captured, reserved, operation count, provider identifiers, and outbox; do not check only that one request returned an error.

Additional sequence to test:

```text
finalize snapshot
→ create capture
→ timeout
→ retry same operation
→ success webhook
→ replay webhook with different event ID
→ partial refund
→ receive old capture webhook
```

The final state must show exactly one capture, the corresponding refund, and the policy-compliant obligation state—never double-crediting or reopening a new debt.

## 15. Reconciliation and audit evidence

Useful records for an amount-related operation include:

- Tenant, order, revision, snapshot, attempt, and operation.
- Provider, account, and financial identifier within the appropriate scope.
- Amount, currency, representation unit, and transaction type.
- Actor or event source, operation permission, and adjustment reason.
- Version, before/after states, and budget portion transferred.
- Correlation ID, idempotency result, and confirmation evidence source.

Do not log authentication tokens, card details, or unnecessary sensitive payloads. Audit logs must reflect committed transactions; a "capture succeeded" log before a transaction rolls back can mislead investigations.

Reconciliation must distinguish customer-paid amounts, refunds, disputes, fees, and settled payouts. Do not use bank account balances alone to infer backward whether each order was paid in full.

Alerts can focus on currency mismatches, captures without corresponding operations, reservations stuck in unknown states too long, the same provider reference appearing on multiple orders, or obligations marked satisfied without sufficient evidence.

## 16. Design self-check

Before considering a payment flow safe regarding amounts, clearly answer:

1. Where is the amount due calculated, and which revision is it bound to?
2. How are currency and units preserved across frontend, backend, adapter, and provider?
3. Does a callback prove authorization, capture, or some other state?
4. Which transactions may be summed into the same obligation, and what key deduplicates them?
5. How are two requests trying to collect the remaining balance arbitrated before sending external commands?
6. On timeout, what evidence permits releasing a reservation or creating a new operation?
7. If an order uses a wallet, gift card, or partial payment, can any amount be counted twice?
8. Can refunds and disputes be mistaken for an obligation to collect again?
9. Do admin, retry, and reconciliation paths uphold the same invariants as the main API?

Amount integrity must be maintained from the moment the payable amount is finalized through transaction recognition and adjustment handling. When amounts come from an authoritative source, every operation has a stable scope, and every result is matched with exact semantics, tampering with requests, resending commands, or reordering callbacks will not trick the system into recognizing an obligation as satisfied with the wrong amount.
