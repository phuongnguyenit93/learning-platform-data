# Correctness of financial outcomes

## 1. The security objective is an accurate monetary outcome

In the **Security Objectives** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), correctness of financial outcomes is the objective of protecting what the system actually charges, pays out, refunds, records, or commits regarding money.

A transaction returning HTTP success does not prove this objective is met. The application can still:

- Charge the right person the wrong amount.
- Charge the right amount in the wrong currency.
- Charge twice due to retries or duplicate event handling.
- Refund more than the refundable amount.
- Send money to a recipient changed after approval.
- Display "paid" upon receiving only a client-side notice.
- Balance the ledger while tying the transaction to the wrong order or tenant.

These flaws can occur without SQL injection, stolen passwords, or memory corruption. An abuser only needs to alter a parameter, reorder API calls, or send concurrent requests to distort the business outcome.

**Target guarantee:** for every accepted monetary operation, the amount, currency, object, validity window, and effect count must match server-trusted policies and evidence; internal state must be explainable via reconcilable records.

This lesson focuses on defining objectives, stating invariants, and selecting required evidence. Mechanisms such as state machines, transactions, object-level permissions, and idempotency are the means to enforce that objective.

## 2. "Correct" has multiple dimensions, not just one number

| Outcome dimension | Question to answer | Violation example |
| --- | --- | --- |
| Amount | Does the charged or refunded value follow policy? | Client edits total from 930,000 down to 93,000 |
| Currency | Is the amount interpreted in the right currency and unit? | Minor-unit value misread as major unit |
| Object | Do money and records belong to the right customer, recipient, order, and tenant? | Callback for order A marks order B as paid |
| Multiplicity | Can the same obligation trigger multiple effects? | Retry causes two charges |
| Sequence and state | Do effects occur only after mandatory steps? | Payout executes before approval or after cancellation |
| Validity | Are quotes, limits, or authorizations still valid? | Reusing an expired quote outside allowed rules |
| Consistency | Do related records and systems reflect the same truth? | Payment gateway captured funds, yet app treats it as uncaptured |
| Explainability | Can the calculation and effect evidence be reconstructed? | Final total matches by accident, yet discount origin is unknown |

A system can be right along one dimension yet wrong along another. Transferring exactly 1,000,000 units to the wrong account is still a wrong outcome.

Therefore, "payments must be accurate" must be broken down into concrete, scoped, verifiable commitments.

## 3. Distinguishing commonly conflated concepts

### 3.1. Request accepted differs from money collected

A payment creation request may only create a **payment intent**. Depending on the integrated system, the process may also involve authorization, capture, and settlement.

Do not collapse everything into a single `paid = true` flag without defining what it means.

For example:

```text
PAYMENT_CREATED: intent created
PAYMENT_PENDING: awaiting outcome
CAPTURE_CONFIRMED: capture evidence exists per integration contract
PAYMENT_UNKNOWN: outcome undetermined after communication failure
PAYMENT_FAILED: reliable failure result obtained
```

Actual state names may vary. What matters is that each name carries clear meaning and evidence. Having capture evidence also does not implicitly mean the funds are settled or immune to later adjustments.

### 3.2. Displayed value differs from authoritative value

The frontend may show an estimated total to assist users. The server must compute or validate quotes from authoritative sources before creating a monetary obligation.

Fields such as `unitPrice`, `discount`, `shippingFee`, `currency`, and `grandTotal` in a request do not become truth merely because the request carries a valid login session signature.

### 3.3. A balanced ledger differs from a valid business transaction

A transaction with balanced journal entries can still:

- Use the wrong recipient.
- Link to the wrong order.
- Apply out-of-policy fees.
- Be recorded twice.
- Be created by an unauthorized actor.

Ledger balance is a necessary invariant in a proper accounting model, yet it does not replace checks on authority and business meaning.

## 4. Running example: order and partial refunds

### 4.1. Illustrative policy

Suppose an order uses VND, expressing amounts in whole dong:

| Component | Calculation | Value |
| --- | --- | ---: |
| Item A | 2 × 300,000 | 600,000 |
| Item B | 1 × 400,000 | 400,000 |
| Item subtotal | 600,000 + 400,000 | 1,000,000 |
| Order-wide discount | Per server-accepted promotion | 100,000 |
| Shipping fee | Per accepted quote | 30,000 |
| Payable | 1,000,000 − 100,000 + 30,000 | 930,000 |

Prices are locked at a server-managed quote version. Subsequent catalog price changes do not automatically change a finalized order's price.

In this example:

- Each order has only one successful capture.
- Multiple partial refunds are allowed.
- The 30,000 shipping fee is non-refundable under this example's agreed policy.
- Order-wide discount is allocated proportionally by item value: A receives 60,000, B receives 40,000.
- Chargebacks, reversals, and subsequent adjustments fall outside this simple balance model; systems supporting those flows must extend the model accordingly.

The post-discount merchandise amount is 900,000. If refunding both units of item A, item A's refund value is 540,000 per the stored allocation, rather than 600,000 at the pre-discount price.

This is why financial objectives must include allocation rules, not just the initial total.

### 4.2. Which changes must invalidate approval?

If the workflow includes approvals, evidence must bind to money-affecting content:

```text
orderId
contentRevision
line items and quantities
locked prices
discounts and allocations
fees
currency
recipient or destination account, if applicable
total payable
```

After changing any data within the decision scope, the system must act per policy: recalculate, increment revision, invalidate the old decision, or require re-approval.

Keeping `approved = true` when changing the payout account breaks the meaning of approval, even if the amount stays unchanged.

## 5. Translating objectives into verifiable invariants

### 5.1. Pricing calculation invariants

```text
subtotal = Σ(quantity_i × acceptedUnitPrice_i)

payable = subtotal - acceptedDiscount + acceptedFees

payable >= 0

All components in the same summation must share the same currency,
or be converted by a defined process before adding.
```

"Accepted price" must be established by a quote version or trustworthy snapshot, not a client-chosen number.

### 5.2. Payment capture invariants

In this lesson's single-successful-capture-per-order model:

```text
A capture result binds to the exact paymentIntent and order.

capturedCurrency = orderCurrency

capturedAmount = acceptedPayable

Recorded successful captures for the same obligation <= 1.
```

If the system supports split captures or multiple payment methods, invariants must be replaced with appropriate sum relationships. Do not leave single-capture assumptions in code once the business model changes.

### 5.3. Refund invariants

Define:

- `capturedConfirmed`: amount captured with confirmed evidence.
- `refundableLimit`: maximum refundable total per policy, established from the original transaction.
- `refundedConfirmed`: sum of completed successful refunds.
- `refundReserved`: total held for in-flight refund commands lacking final results.

Within the stated model:

```text
0 <= refundableLimit <= capturedConfirmed

refundedConfirmed >= 0
refundReserved >= 0

refundedConfirmed + refundReserved <= refundableLimit
```

For the example order, `capturedConfirmed = 930,000` and `refundableLimit = 900,000`.

Pending holds must be included. Deducting only already-succeeded refunds lets two concurrent requests both go out before the first result comes back.

### 5.4. Authority and object invariants

```text
Every accepted capture, refund, or payout command
must execute within the right tenant,
on the right object,
by an actor authorized for that action,
for an amount within permitted limits.
```

An employee authorized to refund branch A orders is not automatically authorized to refund branch B orders. A callback with a valid signature must also not be applied to any accompanying `orderId` if the mapping is not verified.

### 5.5. Explicitly state the boundaries of each guarantee

Local invariants can be maintained after each transaction commit. Alignment between the internal database and external services typically requires confirmation or reconciliation workflows.

Do not claim two independent systems are "always instantly synchronized" when real mechanisms rely on messages and retries. A more accurate commitment is:

> Never conclude failure while outcomes are undetermined; every confirmed effect is recorded without duplication, and divergences enter a tracked reconciliation workflow.

## 6. Representing and calculating money without losing information

### 6.1. Always carry currency and unit

The number `930000` by itself lacks meaning. It could be dong, cents, or another unit depending on the contract.

A minimal money type should bind:

```text
Money = (currency, amountInDefinedUnit)
```

Do not assume every currency has two decimal places. Decimal-digit rules and integration units must come from trusted system metadata and contracts.

Two common representations:

- Integer in an agreed minor unit, with overflow checks.
- Exact decimal with defined scale and rounding rules.

Avoid `float` or `double` as the source of truth for monetary values requiring precision in defined units. The problem is not merely display; tiny inaccuracies can affect equality checks, allocations, or remaining refundable balances.

### 6.2. Java example with overflow-checked integers

The following example computes order totals in a single currency. `Money` permits negative values to support intermediate arithmetic; non-negativity rules are checked where business logic applies them.

```java
import java.util.Currency;
import java.util.List;
import java.util.Objects;

record Money(Currency currency, long minor) {
    Money {
        Objects.requireNonNull(currency);
    }

    Money add(Money other) {
        requireSameCurrency(other);
        return new Money(currency, Math.addExact(minor, other.minor));
    }

    Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(currency, Math.subtractExact(minor, other.minor));
    }

    Money multiply(long quantity) {
        return new Money(currency, Math.multiplyExact(minor, quantity));
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other);
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
    }
}

record PricedLine(long quantity, Money acceptedUnitPrice) {
    PricedLine {
        Objects.requireNonNull(acceptedUnitPrice);
        if (quantity <= 0 || acceptedUnitPrice.minor() < 0) {
            throw new IllegalArgumentException("INVALID_LINE");
        }
    }
}

final class OrderPricing {
    static Money payable(
            List<PricedLine> lines,
            Money acceptedDiscount,
            Money acceptedFee) {
        Objects.requireNonNull(lines);
        Objects.requireNonNull(acceptedDiscount);
        Objects.requireNonNull(acceptedFee);

        if (lines.isEmpty()
                || acceptedDiscount.minor() < 0
                || acceptedFee.minor() < 0) {
            throw new IllegalArgumentException("INVALID_PRICING_INPUT");
        }

        Money subtotal = new Money(acceptedDiscount.currency(), 0);
        for (PricedLine line : lines) {
            subtotal = subtotal.add(
                    line.acceptedUnitPrice().multiply(line.quantity()));
        }

        Money discounted = subtotal.subtract(acceptedDiscount);
        if (discounted.minor() < 0) {
            throw new IllegalArgumentException("DISCOUNT_EXCEEDS_SUBTOTAL");
        }

        return discounted.add(acceptedFee);
    }
}
```

`Math.*Exact` operations throw errors when results exceed `long` bounds instead of silently producing wrong numbers. The application layer must reject the operation and roll back related writes when an error occurs.

This code only protects arithmetic and currency matching. It does not prove prices, fees, and discounts are authoritative. `accepted...` values must come from server-side quotes and policies, not by renaming fields copied straight from the request.

If receiving decimal inputs, validate scale before converting to integer units. Do not truncate fractional parts or implicitly round just to let a request pass.

### 6.3. Rounding and allocation are part of policy

Suppose a discount of 100 minor units must be allocated across three equally weighted lines. One cannot give each line exactly one-third of the final unit in an integer model.

One deterministic approach is:

```text
Initial integer shares: 33, 33, 33
Remainder: 1
Distribute remainder in stable order: 34, 33, 33

Total allocated = 100
```

What must be specified:

- Rounding at line level or order level.
- Rounding mode.
- Remainder distribution rule.
- Stable tie-breaking order when lines share equal remainders.
- Preserving allocations during partial refunds.

With unequal ratios, allocate integer portions first and distribute remainders by largest fractional part with a deterministic tie-breaker. Multiplications or divisions used for proportions must also avoid overflow and precision loss.

Do not recalculate refunds from current catalog prices or active promotions. Use the original transaction, accepted allocations, and corresponding refund policy.

### 6.4. Currency conversion requires a contextual transaction

Never directly add 100 USD and 100 VND. If conversion occurs, records must reflect at least source and target currencies, exchange rate or quote version, effective timestamp, rounding rule, and related fees.

Store both original inputs and accepted results for reconstruction. A converted figure without context makes reconciliation and refund handling ambiguous.

## 7. Protecting the source of truth and approval decisions

### 7.1. The server determines authoritative data

A checkout request may only need to send:

```text
productId
quantity
couponCode
quoteId or expectedPricingRevision
authorized payment method identifier
idempotencyKey
```

The server loads relevant data, verifies the quote, and recalculates the total. If the client sends an expected total to detect price changes, that field is only an expectation to compare against, not an instruction setting the actual charge.

Negotiated prices or signed quotes must also be checked for scope, target object, currency, expiration, and reusability per policy. A valid signature does not automatically allow using another customer's quote.

### 7.2. Checking permissions on the exact monetary operation

Permission to "view order" does not mean "refund." Permission to "refund up to 100,000" does not mean "full refund."

A decision may require:

```text
canRefund(actor, order, refundRequest)
=
    right tenant
    ∧ permission to refund this specific order
    ∧ sufficient monetary limit
    ∧ permitted order state
    ∧ refund reason and line items comply with policy
    ∧ no violation of requester/approver separation if applicable
```

When approval rests on a monetary amount, editing the amount after approval must invalidate the old decision. If approval also covers the recipient, changing the recipient must be handled similarly.

### 7.3. Binding amount to the payment intent

Do not compare totals alone. The intent record must properly link:

```text
tenantId
orderId
pricingRevision
amount
currency
payer or payment scope per policy
providerAccount or corresponding integration configuration
providerReference
```

This ensures a valid result from a provider cannot be misapplied to another order or another account configuration.

When the order amount changes, a clear workflow is needed to invalidate, replace, or reconcile old intents. Never simply edit the order total in the database and continue accepting callbacks from the initial intent as if they still matched.

## 8. Preserving refund limits under concurrent operations

### 8.1. Why check-then-send is insufficient

Suppose nothing has been refunded yet and the limit is 900,000:

| Time | Request A | Request B |
| --- | --- | --- |
| 1 | Reads 900,000 remaining | |
| 2 | | Reads 900,000 remaining |
| 3 | Checks 500,000 refund, passes | |
| 4 | | Checks 500,000 refund, passes |
| 5 | Sends refund command | Sends refund command |

Together the two commands total 1,000,000. Each request was individually consistent with what it read, yet the combined outcome is wrong.

### 8.2. Reserving within a local transaction

"Sufficient funds remaining to refund" must become a decision that claims limit capacity.

A conditional update pattern:

```sql
UPDATE payment_position
SET refund_reserved_minor = refund_reserved_minor + :amount_minor,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND payment_id = :payment_id
  AND currency = :currency
  AND capture_status = 'CAPTURE_CONFIRMED'
  AND :amount_minor > 0
  AND :amount_minor <= (
      refundable_limit_minor
      - refunded_confirmed_minor
      - refund_reserved_minor
  );
```

The application creates a new refund command only when exactly one row is updated. Reserving, creating the refund record, and writing to the outbox must sit in the same transaction if they are local writes for the same decision.

This pattern assumes non-null, non-negative columns, values within representation bounds, and all balance-updating paths obeying the same consistency mechanism. Constraints can add further protection:

```text
refundableLimit <= capturedConfirmed
refundReserved <= refundableLimit
refundedConfirmed <= refundableLimit - refundReserved
```

The specific concurrency mechanism must match the database engine and isolation level in use. Locking the payment-position record, then reading, checking, and updating inside one transaction is another valid implementation.

Total caps do not replace granular checks: refunded line quantities, line-item values, and actor permissions must still be valid. If those limits live in other records, they too must be protected consistently.

### 8.3. Finalizing or holding reservations

Suppose a refund reserved 500,000:

| Confirmed outcome | Local change |
| --- | --- |
| Refund succeeded | Decrease reserved by 500,000, increase refundedConfirmed by 500,000 in same transaction |
| Final failure, certainly no effect | Release reserved via valid state transition |
| Timeout or undetermined outcome | Keep pending-verification state; never release merely because no response arrived |

Releasing immediately on timeout when the external side actually succeeded allows a new command to reuse the limit and breach the cap.

Transitioning from pending to succeeded must check state or version conditions so two success notifications never convert the reservation into refunded money twice.

## 9. Preventing duplicate effects through layered defenses

### 9.1. Command identity and business identity

An idempotency key identifies resubmissions of the same logical command. A business identifier specifies the obligation or effect being protected.

For example:

| Identifier | Role |
| --- | --- |
| `orderId` | Order |
| `paymentIntentId` | Payment intent for a defined content and amount |
| `refundId` | Specific refund request |
| `idempotencyKey` | Links retries of the same command |
| `providerReference` | Links to effect at the provider |
| `eventId` | Identifies inbound or outbound events within defined scope |

Never rely on a random client-supplied key as the sole protection. Abusers can rotate keys. A single-capture model also needs uniqueness per obligation; a multi-refund model needs total caps, per-line limits, and per-refund state tracking.

### 9.2. Consistent idempotency handling

A local flow can:

1. Authenticate actor, tenant, and operation scope.
2. Claim key ownership using a uniqueness mechanism.
3. Compare command fingerprint, including target object, amount or pricing source content, currency, and key parameters.
4. If a committed result exists for the same command, verify read permissions and return it per contract.
5. If it is a new command, evaluate guards on protected data, execute effects, and persist results consistently.

Concurrent requests with the same key must coordinate; simply reading "key does not exist" and proceeding is insufficient. Key scope and retention duration must be explicit.

When retrying provider calls, reuse a stable identifier aligned with their idempotency contract. Do not generate a fresh external key for each network attempt of the same refund.

### 9.3. Do not promise "exactly once" from one component alone

- API idempotency does not deduplicate event consumers.
- An outbox does not prevent duplicate side effects at the provider.
- Unique event keys do not stop two different events from describing the same transaction.
- A `SUCCEEDED` status is not enough if a handler still appends ledger entries every time a notification arrives.

Layers must connect via the same business identifiers. For example, consumers must transition a refund from pending to succeeded only once; recording processed events and local mutations must be atomic.

If the system replays the same data during recovery or reconciliation, that path must enforce equivalent constraints.

## 10. Confirming truth from external systems

### 10.1. Do not treat client-reported outcomes as evidence

The browser returning to a `payment-success` page or submitting `status = SUCCESS` only shows a client-side flow occurred. It does not prove funds were captured.

Evidence must come from trusted server-side channels, such as authenticated notifications or status queries to the integrated system per contract.

### 10.2. Verifying messages across multiple dimensions

A valid message must be verified appropriately for the protocol:

- Origin and integrity, e.g., signatures and required authentication details.
- Integration account scope and environment.
- Transaction identifier and mapping to the internal object.
- Effect type: intent creation, authorization, capture, refund, or adjustment.
- Amount and currency compared against authoritative records.
- Duplication, ordering, and current state.

A valid signature proves what the authentication mechanism was designed to prove. It does not replace cross-checking amount, currency, and object.

For instance, an authenticated notification for a 93,000 VND capture must not mark a 930,000 VND order as paid in full. Record the discrepancy and route to appropriate handling; never silently alter original records to match.

### 10.3. Late or out-of-order events

Suppose:

```text
1. Receive capture succeeded.
2. Order recorded as captured.
3. Receive an old pending notification.
```

Handlers must not blindly assign status from the latest message received. "Arriving later" does not mean "happened later."

Use state machines and per-event semantics. An old pending event must not roll back a captured state. Valid refunds, reversals, or chargebacks are distinct operations requiring separate states and ledger entries per the model.

Timestamps alone are often insufficient to resolve ordering, especially when systems use different clocks. Rely on identifier relationships, event types, versions, or authoritative status queries provided by the protocol.

### 10.4. Unknown outcomes are a state to manage

When a capture or refund call times out:

```text
No response
⇒ outcome unknown

No response
⇏ guaranteed failure
```

Persist identifiers, retain active constraints, and query or retry per contract. If processing time limits apply, track the age of unknown states and escalate to incident handling when thresholds are exceeded.

Never mark failed just to permit creating a new action. That can turn communication glitches into duplicate captures or duplicate refunds.

## 11. Ledgers and outcome reconstructability

### 11.1. Recording meaningful monetary events

A `balance` field updated in place cannot explain why the balance holds its current value.

Effect records should link to the originating business operation, e.g.:

```text
businessOperationId
tenantId
orderId or paymentId
effect type
amount and currency
status and confirmation evidence
providerReference if any
relevant timestamps
link to original effect if refund or adjustment
```

When using double-entry ledgers, total debits must equal total credits per currency within each posted transaction per the chosen chart of accounts. Never sum different currencies to create a meaningless balance.

In a simple internal wallet transfer model with no fees and identical currency:

```text
Before: wallet A = 1,000, wallet B = 200
Transfer: 100 from A to B
After:  wallet A =   900, wallet B = 300

Total balance before = total balance after = 1,200
```

This illustrates conservation in a closed system under stated assumptions. With top-ups, withdrawals, fees, or external interactions, those flows must be modeled via corresponding accounts or entries; one cannot apply conservation across two wallets while ignoring the rest.

### 11.2. Recording state and evidence consistently

If payment status, effect records, and ledger entries reside in the same database for the same decision, transactions must prevent:

- Captured status without a capture record.
- Ledger entry existing while the command appears unexecuted and gets re-run.
- Refund succeeded without decreasing reserved balance.
- Entries posted twice when the same event is redelivered.

If the ledger lives in another service, model propagation lag and use durable publishing, deduplication, and reconciliation. Do not assume local transactions cover another service's database.

### 11.3. Adjusting via audited actions

When a recorded amount needs correction, deleting history or directly editing old values destroys explainability.

A design can preserve original records and create linked reversal or adjustment transactions with proper approval authority and reasons. Exact structure depends on the ledger and business model, yet the relationship between original and adjustment events must be preserved.

Simply calling a table "append-only" does not make data unalterable. Enforce write permissions, controlled adjustment paths, and evidence for reconciliation.

## 12. Reconciliation is part of the security objective

### 12.1. Why API-correct transactions still need reconciliation

System boundaries can fail mid-way:

```text
Provider captured successfully
→ response lost
→ app stays pending

App records refund intent
→ provider processes
→ callback has not arrived yet
```

Reconciliation compares authoritative sources to detect and resolve mismatched states. It completes correctness when no single transaction spans all parties.

### 12.2. Compare across sufficient dimensions, not just net totals

With a simple capture-and-refund model:

```text
netCollected = confirmedCaptures - confirmedRefunds
```

However, matching net totals is not enough. One excess capture of 100 and one excess refund of 100 leave the net total unchanged while still violating correctness.

Reconciliation should compare by transaction identifier and currency while separating:

- Captures and refunds.
- Gross amounts and associated fees.
- Succeeded, failed, and unknown transactions.
- Transaction data and settlement data if the system has both.

Do not compare net payouts transferred by a provider after fees directly against gross customer charges while ignoring fee structures. Differences may have valid explanations, yet those explanations must be modeled.

### 12.3. Handling discrepancies

| Discrepancy | Required handling direction |
| --- | --- |
| External succeeded, internal pending | Verify object and update through deduplicated processing path |
| Internal paid, no matching evidence found | Investigate state transition source and integration data |
| Amount or currency mismatch | Quarantine mismatched case, avoid granting further entitlements as if paid in full |
| Same effect recorded multiple times | Identify original record, block reapplication, and adjust with audit trail |
| Pending too long | Query, retry safely, or escalate to incident handling per design |

A reconciliation process can also rerun or receive duplicate data. It must obey the same invariants and business identifiers, never unconditionally "patch balances" just to make two sides look equal.

## 13. Testing the wrong outcomes abusers want to create

### 13.1. Scenario matrix

| Attacked objective | Scenario to test | Outcome to prove |
| --- | --- | --- |
| Right amount | Alter price, total, or fee in request | Server rejects or computes from authoritative data |
| Right discount | Use out-of-scope, expired, or over-used coupon | Creates no payable amount outside policy |
| Right currency | Swap currency or mismatch integration unit | Never applies transaction with wrong monetary meaning |
| Valid representation bounds | Large quantity and price causing multiplication or addition overflow | Rejects, commits no wrong amount |
| Right allocation | Split discount with remainder, then partially refund | Allocations sum accurately; per-line refunds stay within permitted share |
| Right recipient | Change destination account after approval | Old decision cannot be reused for new recipient |
| Right authority | Actor holds role in wrong tenant, wrong order, or above limit | Creates no monetary effect outside authority |
| No duplicate capture | Lost response after capture followed by retry | Same obligation is not charged again |
| No refund over cap | Two 500,000 refund requests race against 900,000 limit | Total reserved and confirmed never exceeds 900,000 |
| No duplicate line refund | Submit two commands with different keys for same items | Per-line quantity and value caps hold |
| Right evidence | Client self-reports success | Never marks captured from client data alone |
| Right mapping | Validly signed callback with wrong amount, currency, or order | Never attaches wrong outcome; creates discrepancy record |
| Tolerates duplicate events | Resend same callback or two events for same effect | Never records money or ledger entries twice |
| Tolerates out-of-order events | Old pending event arrives after succeeded | Never rolls back state or recreates effects |
| No lost limit while outcome unknown | Timeout after external side accepted refund | Never releases reserved balance merely on timeout |
| Local atomicity | Inject failure after partial writes before commit | Leaves no dangling state, balance, or outbox |
| Safe recovery | Run reconciliation repeatedly over same data | Creates no extra effects once already applied |

### 13.2. Verify balances and records, not only response codes

An API returning an error may still have committed before the connection dropped. An API returning success may also ignore that an update statement affected zero rows.

After tests, inspect relevant persisted data:

```text
Accepted prices and allocations
Order status and content revision
Payment intents and confirmed outcomes
refundedConfirmed and refundReserved
Refund counts in business records and at provider
Related ledger entries, idempotency records, and outboxes
```

Concurrency tests should run against an appropriate database and coordinate scheduling via synchronization primitives rather than relying solely on sleep. Different winning orderings may be acceptable, yet every committed outcome must preserve invariants.

For external integrations, use controlled mocks to simulate "executed but response lost," duplicate events, and out-of-order delivery. Calculation unit tests do not prove these properties.

### 13.3. What to measure in operations?

Useful signals may include:

- Counts of amount, currency, or object mismatches.
- Pending or unknown transactions exceeding defined handling thresholds.
- Constraint violations and limit-exceeded rejections.
- Capture, refund, and ledger discrepancies during reconciliation.
- External effects with evidence not yet recorded internally.

High request success rates or low latency do not prove financial outcomes are right. Finding zero discrepancies is also insufficient if reconciliation jobs stalled or check scope omits critical flows.

## 14. Specifying an acceptable objective

For this lesson's example, an objective can be written as:

> Each order with a payable amount of 930,000 VND under an accepted quote is marked paid in full only when evidence matches the exact object, currency, and amount. In the single-capture model, the same obligation must never generate an additional successful capture. Total confirmed refunds plus reserved refund amounts must not exceed the 900,000 VND limit under the order's policy.

Accompanied by execution conditions:

| Component | What must be nailed down |
| --- | --- |
| Scope | One tenant, order, payment intent, and related refunds |
| Source of truth | Server-side price and allocation snapshot; effect evidence from trusted integration channel |
| Authority | Object-level permissions, limits, and approvals for exact content |
| Local atomicity | Guards, holds, state transitions, and related writes within chosen consistency boundary |
| Anti-duplication | Per-command idempotency, business uniqueness, and conditional state transitions |
| External systems | Stable identifiers, unknown-state management, deduplication, and reconciliation |
| Evidence | Test results covering values, authority, concurrency, mid-flight failures, and reconciliation |

If adding split payments, refundable fees, chargebacks, or currency conversion, update objectives and models before extending handlers. Assumptions that no longer hold must not linger as scattered conditionals in code.

Correctness of financial outcomes is judged by the final truth the system can prove: what money was computed, who authorized it, which effects occurred, how many times they occurred, and how records explain them.
