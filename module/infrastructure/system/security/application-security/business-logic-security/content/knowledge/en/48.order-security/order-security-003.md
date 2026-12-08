# Order price snapshot: locking order prices and protecting the agreed amount

## 1. What problem does a price snapshot solve?

In the Order Security chapter of the business logic protection module, an **order price snapshot** is the record of pricing components that the system has accepted for an order at a specific point in time. It simultaneously answers two questions:

- Which items is the customer paying for, under what rules and conditions?
- Why does the payable amount equal the figure recorded on the order?

If an order stores only `productId` and `quantity`, and then fetches the current price from the catalog on every display or payment attempt, the transaction value can change after the buyer confirms. Conversely, if the server saves `unitPrice` or `total` directly from the request, an attacker can turn arbitrary data into the official price of the order.

A safe snapshot requires both properties: **generated from trusted calculations on the server** and **kept immutable for the locked pricing version**. Freezing a client-declared number does not make that number trustworthy.

The lesson objective is to design snapshots bound to business invariants, state machines, object-level authorization, transactions, and idempotency—preventing price tampering, invalid promotion reuse, and payment against stale data.

## 2. Distinguishing cart, quote, and order snapshot

| Object | Role | Mutability | What must be controlled |
|---|---|---|---|
| Catalog | Active prices and selling info | Changes per business policy | Never use current prices to rewrite committed transactions |
| Cart | Purchase intent: products, variants, quantities | Customer can edit | Any price-affecting edit must create a new version |
| Quote | Proposed pricing result for a set of inputs | Time-limited and scoped | Bound to subject, cart version, currency, and pricing conditions |
| Order price snapshot | Accepted price for an order version | Immutable once locked | Store sufficient data for explanation, payment, and reconciliation |
| Payment attempt | A single payment request | Has its own lifecycle | Fixed binding to the corresponding snapshot, amount, and currency |

Catalog prices do not have to equal order prices: a locked order may retain an older price within the payment window. This is valid when the price-lock policy is clearly defined and server-enforced.

A quote is not necessarily a price-lock guarantee either. Two common policies exist:

1. **Lock price until expiration:** a valid quote is honored at its calculated price even if the catalog changes immediately afterward. The system must ensure associated entitlements are reserved or still available under policy.
2. **Revalidate on lock:** the server re-verifies conditions and pricing source versions. If the result changes, return a new quote for customer confirmation.

Both approaches can be valid. Bugs appear when the UI promises a price lock while the backend silently reprices, or when the backend accepts an old quote without rules governing price and promotion changes.

## 3. Trust boundary: client sends intent, server decides price

A checkout request might look like:

```http
POST /orders
Idempotency-Key: checkout-7af2
Content-Type: application/json

{
  "cartId": "cart-41",
  "cartVersion": 7,
  "quoteId": "quote-92",
  "quoteVersion": 3,
  "shippingOptionId": "standard"
}
```

Account identity and tenant must come from the server-side authentication context. IDs in the request are references whose access rights must be checked, not proof that the caller owns the data.

The server retrieves or verifies:

- Exact SKU, variant, quantity, selling unit, and cart version.
- Price list designated for the corresponding account, tenant, market, or contract.
- Promotion eligibility, usage limits, and stackability rules.
- Address, delivery zone, and shipping option affecting price.
- Tax policy, currency, and rounding rules applicable to the quote.
- Quote expiration and the caller's permission to use the quote.

Values such as `unitPrice`, `discountAmount`, `taxAmount`, `shippingFee`, and `grandTotal` in the request have no authority to determine the charged amount. If the API accepts `expectedTotal` to detect UI drift, use it solely as a comparison check: the server rejects or requests reconfirmation when it differs from the authoritative result.

Hiding price fields in the UI, using HTML `readonly` inputs, or Base64-encoding a value creates no security boundary. Clients can send HTTP requests directly.

A signed quote also requires checking subject, tenant, expiration, version, and usage conditions. A signature proves the payload was not altered; it does not prevent replay, using another account's quote, or exceeding promotion quotas.

## 4. Business invariants that must hold

The following invariants should become checks in the business flow, appropriate storage constraints, and test criteria.

### 4.1. Invariants on pricing source and applicability scope

- Every line item has a price generated or verified by the server-side pricing engine.
- The snapshot belongs to the exact order, subject, and tenant permitted to execute the transaction.
- All monetary components of a snapshot use the same currency and unit convention. Currency conversion must be an explicit step with stored exchange-rate source and rounding rules.
- An accepted quote must match the price-affecting inputs; changing an input such as quantity or shipping method requires re-evaluation.

### 4.2. Arithmetic invariants

In a tax-exclusive pricing model with order discounts allocated down to each line:

```text
lineGross[i] = unitPrice[i] × quantity[i]
lineNet[i]   = lineGross[i] − allocatedDiscount[i]
lineTotal[i] = lineNet[i] + lineTax[i]

subtotal    = Σ lineGross[i]
discount    = Σ allocatedDiscount[i]
tax         = Σ lineTax[i]
grandTotal  = subtotal − discount + tax + shippingFee
```

The model above assumes the shipping fee is a final amount without separate shipping tax. If business rules add fees or taxes to shipping, those components must be stored and added to the formula. With tax-inclusive pricing, tax is typically extracted from the inclusive price, so tax must not be added on top again.

Minimum conditions include positive quantities, amounts within accepted bounds, discounts not exceeding the discountable price, and non-negative totals. If loyalty points, e-wallets, or gift cards are involved, define whether they act as discounts or payment tender; never deduct the same amount at both layers.

### 4.3. Lifecycle invariants

- Once locked, the contents of an accepted snapshot must not be mutated in place.
- Each payment attempt references exactly one snapshot and its revision.
- Transitioning an order to paid must be backed by a valid transaction for the exact snapshot, exact currency, and sufficient amount under the order's payment model.
- Retrying the same checkout intent must not create another order or consume promotions again.
- Catalog price changes must not alter the snapshot of an already-locked order.

If split payments or multiple tender types are supported, payment invariants must evaluate the sum of confirmed payments and their allocation. Do not mechanically apply a single-attempt-equals-full-order rule to that model.

## 5. Example of price locking and preserving calculation trails

Suppose a store uses VND, tax-exclusive pricing, and an assumed 8% tax rule purely to illustrate the calculation. This is not a universal tax rate for all transactions.

| Component | Value |
|---|---:|
| Unit price | 150,000 VND |
| Quantity | 2 |
| Pre-discount line amount | 300,000 VND |
| Line discount | 30,000 VND |
| Post-discount tax base | 270,000 VND |
| Illustrative tax: 270,000 × 8% | 21,600 VND |
| Final shipping fee | 15,000 VND |
| Grand total payable | 306,600 VND |

The snapshot needs to keep both the resulting amounts and the explanatory facts: unit price, quantity, discount amount, tax base, tax rate, tax amount, and policy version. Storing only `grandTotal = 306600` tells you the total, but cannot explain disputes or allocate amounts during partial returns.

After the snapshot is accepted, a catalog price increase to 170,000 VND does not alter the order's total. Order details screens, payment requests, and confirmation notices continue using the 306,600 VND snapshot within the committed price-lock policy.

## 6. Data model: store results and rationale, avoid depending on current catalog

A design can separate order identity, snapshot contents, and payment attempts:

| Data group | Illustrative fields | Purpose |
|---|---|---|
| Order | `orderId`, `ownerId`, `tenantId`, `state`, `currentSnapshotId`, `version` | Control permissions, state, and update concurrency |
| Snapshot header | `snapshotId`, `orderId`, `revision`, `currency`, `currencyScale`, `acceptedAt`, `payBy` | Identify pricing version and payment deadline |
| Pricing source | `quoteId`, `quoteVersion`, `cartVersion`, `pricingPolicyVersion`, `roundingPolicyVersion` | Explain source and policies applied |
| Line items | `skuId`, `variantId`, `displayName`, `unitOfMeasure`, `quantity`, `unitPriceMinor` | Preserve commercial meaning at purchase time |
| Price breakdown | `grossMinor`, `discountMinor`, `taxBaseMinor`, `taxRate`, `taxMinor`, `lineTotalMinor` | Reconciliation and refund processing |
| Fees and totals | `shippingMinor`, relevant fees, `grandTotalMinor` | Authoritative source of amount for payment |
| Promotions | `promotionId`, `ruleVersion`, allocated amount, `reservationId` | Trace conditions and reserved benefit quantity |
| Payment | `attemptId`, `snapshotId`, `amountMinor`, `currency`, `providerReference`, `state` | Reconcile results against exact locked price |

Not every system needs all of these fields. The principle is to store enough data to explain the transaction without re-running current pricing rules. Do not store excessive personal data merely for pricing audit trails; addresses or tax details should only be kept as needed for business and retention policies.

Useful storage constraints include:

- Unique constraint on `(orderId, revision)` and a foreign key from payment attempt to snapshot.
- Check constraints for positive quantities and non-negative monetary fields per the chosen model.
- Unique constraint on the idempotency key scoped by subject, tenant, and operation type.
- Unique constraint on payment provider event IDs or transaction IDs scoped by provider account.

Row-level constraints do not prove the order total equals the sum of its lines. That aggregation invariant still requires enforcement in business logic, appropriate storage mechanisms, or reconciliation processes.

Write access to snapshots must pass through a controlled business flow. Do not let a general order-update API overwrite `unitPriceMinor`, `grandTotalMinor`, or `currentSnapshotId` via mass assignment. If database triggers or permissions restrict snapshot edits, explicitly design the write path for new revisions and valid audits.

## 7. Currency, rounding, and discount allocation

### 7.1. Do not use binary floating-point for money

`double` and `float` approximate decimal numbers, causing comparisons and accumulations to diverge from monetary expectations. Two common approaches in Java are:

- Store integers in the defined smallest currency unit, such as 306600 VND or 1099 cents for 10.99 USD.
- Use `BigDecimal` with explicitly specified scale and rounding mode.

Never assume all currencies have two decimal places. Some payment providers also have their own API unit conventions; the integration layer must explicitly convert between internal units and provider-required units.

The example below calculates tax on a tax base already represented as an integer in the smallest currency unit:

```java
long taxMinor = BigDecimal.valueOf(taxBaseMinor)
        .multiply(new BigDecimal("0.08"))
        .setScale(0, RoundingMode.HALF_UP)
        .longValueExact();
```

This is an illustrative policy, not the right rounding mode for every market. Define whether rounding occurs per unit, per line, or per order; store the result used and the policy version. Construct `BigDecimal` from decimal strings or exact decimal data, avoiding `new BigDecimal(0.08)`.

### 7.2. Allocated totals must match the granted discount

A 10,000 VND coupon across three units can be allocated as 3,334, 3,333, and 3,333 VND if the allocation rule permits. Rounding all three parts to 3,333 loses 1 VND.

Remainder handling rules must be deterministic, stable, and stored thoroughly enough to refund exact shares. Across lines of different prices, proportional allocation can be used with the remainder assigned by a fixed rule. Never let the client pick which line receives the largest discount after knowing which item will be returned.

Similarly, if tax and discounts are computed at the line level but the business allows per-unit returns, define how allocation breaks down to each unit or partial refund. The key invariant is that the sum of allocated parts matches the locked discount, and total refunds never exceed the eligible captured amount remaining after prior refunds.

## 8. Java example: aggregating a snapshot from server-priced data

The snippet below is pure total aggregation. It uses the example model above: all discounts are already allocated to lines; line taxes are determined by the pricing engine; shipping fee is the final amount. The limits of 100 lines and 1,000 units per line are purely illustrative.

```java
import java.util.List;
import java.util.Objects;

record ServerPricedLine(
        long unitPriceMinor,
        int quantity,
        long allocatedDiscountMinor,
        long taxMinor) {
}

record SnapshotTotals(
        long subtotalMinor,
        long discountMinor,
        long taxMinor,
        long shippingMinor,
        long grandTotalMinor) {
}

final class SnapshotCalculator {
    static SnapshotTotals calculate(
            List<ServerPricedLine> lines,
            long shippingMinor) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty() || lines.size() > 100 || shippingMinor < 0) {
            throw new IllegalArgumentException("Invalid order size or shipping");
        }

        long subtotal = 0;
        long discount = 0;
        long tax = 0;

        for (ServerPricedLine line : lines) {
            Objects.requireNonNull(line, "line");
            if (line.quantity() <= 0 || line.quantity() > 1_000
                    || line.unitPriceMinor() < 0
                    || line.allocatedDiscountMinor() < 0
                    || line.taxMinor() < 0) {
                throw new IllegalArgumentException("Invalid priced line");
            }

            long gross = Math.multiplyExact(
                    line.unitPriceMinor(), (long) line.quantity());
            if (line.allocatedDiscountMinor() > gross) {
                throw new IllegalArgumentException("Discount exceeds line gross");
            }

            subtotal = Math.addExact(subtotal, gross);
            discount = Math.addExact(discount, line.allocatedDiscountMinor());
            tax = Math.addExact(tax, line.taxMinor());
        }

        long afterDiscount = Math.subtractExact(subtotal, discount);
        long withTax = Math.addExact(afterDiscount, tax);
        long grandTotal = Math.addExact(withTax, shippingMinor);

        return new SnapshotTotals(
                subtotal, discount, tax, shippingMinor, grandTotal);
    }
}
```

With one line `new ServerPricedLine(150_000, 2, 30_000, 21_600)` and shipping fee `15_000`, the resulting total is `306_600`.

`Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact` fail the operation upon `long` overflow instead of silently producing wrapped results. This failure must fail order creation and roll back the transaction; never catch the error and substitute 0. Production systems also need total caps suited to business rules and payment provider limits.

The calculator class does not verify quote ownership, coupon validity, tax rates, or unit price origins. `ServerPricedLine` must be constructed by a trusted pricing engine; never bind it directly from user JSON. Currencies across all lines must be verified before calling this class, since the illustrative record does not carry a currency field.

## 9. Locking a snapshot within a consistency boundary

A common mistake is checking a cart first, waiting some time, and then creating a snapshot from a cart that has already been modified. This is a time-of-check to time-of-use bug.

A flow can be organized as follows:

```text
Receive request and authenticate caller
  → Normalize inputs, compute fingerprint for checkout intent
  → Start transaction in database owning the order
      → Claim idempotency key via unique constraint
      → Read cart and quote within authorized owner/tenant scope
      → Lock or check cart version per chosen concurrency mechanism
      → Verify quote, version, inputs, expiration, and price-lock policy
      → Reserve/consume promotion entitlements via appropriate atomic operation
      → Create order and immutable snapshot from accepted prices
      → Create payment attempt referencing snapshot
      → Write outbox for payment initiation request
      → Attach order result to idempotency record
  → Commit
  → Worker sends payment request from outbox
```

This is a flow description, not production transaction code. Clearly identify which boundaries share the same database and which resources belong to other services.

### 9.1. Locks and versions must protect the right resources

You can lock the cart at finalization, or use optimistic locking with `cartVersion` and conditional updates. Every line-editing path must follow the same mechanism; locking the cart record does not help if another API edits line items without coordinating.

If checkout may convert one cart into at most one order, a dedicated invariant is needed—such as changing cart state via a conditional update or a corresponding unique constraint. Request-level idempotency does not prevent two requests with two different keys from creating two orders from the same cart.

Quota-limited promotions must be reserved or consumed via race-resistant operations. Two transactions both reading "one use remaining" and both applying the discount is a bug even if each order's snapshot is arithmetically accurate.

### 9.2. Do not assume one transaction spans multiple services

If pricing, coupons, or payments live in separate services, local transactions do not make network calls atomic. Durable quotes, promotion hold tokens, reservation expirations, and compensation mechanisms on order failure can be used. Hold and release operations also require idempotency.

Under a revalidation policy, there must be a way to bind versions or accept a quote atomically at the price owner. Calling a pricing API and comparing once does not guarantee the catalog will not change right after that comparison. Under a price-lock policy, what is accepted is the quote commitment under defined rules, so there is no need to pretend catalog prices stay static.

Never hold a database transaction open across a call to a payment gateway. Outbox commits the order state and outbound request intent atomically. Workers may deliver repeatedly; the integration side must still use payment-attempt idempotency keys and reconcile when it is uncertain whether the provider received the request.

## 10. State machine: when can prices change?

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> QUOTED: Price per current inputs
    QUOTED --> QUOTED: Create new quote version
    QUOTED --> PENDING_PAYMENT: Accept and create snapshot
    PENDING_PAYMENT --> PAID: Confirm valid payment
    PENDING_PAYMENT --> EXPIRED: Expire per policy
    PENDING_PAYMENT --> CANCELLED: Cancel per policy
    EXPIRED --> QUOTED: Reprice and require confirmation
    PAID --> REFUND_PENDING: Accept refund request
    REFUND_PENDING --> PARTIALLY_REFUNDED: Partial refund
    REFUND_PENDING --> REFUNDED: Full eligible refund
```

The diagram is a learning model; real systems may separate commercial states from payment states. Key rules to preserve:

- **Before acceptance:** changing quantities, address, coupon, or shipping option invalidates the old quote if inputs no longer match.
- **Accepted, awaiting payment:** keep the snapshot unchanged. If the business allows editing the order, create a new revision, obtain reconfirmation, and handle the old payment attempt under clear rules.
- **Expired:** do not silently switch to a new price and charge it. When repricing, keep the old snapshot for audit and create a new snapshot after re-acceptance.
- **Paid:** use audited adjustments, additional charges, or refunds. Do not update the unit price of the original snapshot to hide transaction history.

If an old payment attempt is not guaranteed void at the provider, changing `currentSnapshotId` alone is not safe. Webhooks for old attempts must be identified and reconciled against the old revision, never automatically applied to the new snapshot.

Expiration jobs and payment webhooks can also run concurrently. Serialize decisions on the order/payment attempt via locks or conditional state updates, and define how to handle real payments that occurred before or after expiration. A locally `EXPIRED` order does not prove the customer was not charged.

## 11. Idempotency and payment confirmation

### 11.1. Checkout retries must return the prior result

An idempotency key should be scoped at least by subject, tenant, and operation type. The record must bind the input fingerprint to the created result:

| Scenario | Desired behavior |
|---|---|
| Same key, same fingerprint, completed | Return the same order and snapshot after verifying access permission |
| Same key, same fingerprint, in progress | Return pending status or controlled retry error per API contract |
| Same key, different fingerprint | Reject conflict; do not reuse result for a different intent |
| Two concurrent requests with same key | Unique constraint decides one owner; the other reads result per retry mechanism |
| Two different keys for same already-checked-out cart | One-time-checkout invariant on cart determines outcome |

The fingerprint must cover transaction-affecting inputs such as cart/version, quote/version, and shipping choice. Hashing the request only helps identify intent; it does not validate client-declared amounts.

When returning the result of a completed checkout, do not reprice merely because the original quote has since expired. A retry result represents an already-committed transaction, not a fresh price acceptance. Idempotency retention duration and business constraints must suffice so late retries do not duplicate effects after keys are purged.

### 11.2. Payment amount originates from the snapshot

When initiating a request with the provider, the server takes `amount` and `currency` from the snapshot referenced by the payment attempt. Never take them from the latest client request or recompute from the catalog.

Before recording payment success, the handler flow must:

1. Verify the event source using the provider's mechanism; when needed, query transaction status over a trusted channel.
2. Reconcile the receiving merchant account, transaction ID, and created payment attempt.
3. Verify status, amount, currency, and the corresponding snapshot/revision.
4. Deduplicate using event and transaction identifiers within the proper scope.
5. Record the event alongside the business state transition within the appropriate transaction boundary.

In this example's single-full-payment model, paying 1 VND or 306,600 in another currency does not satisfy a 306,600 VND snapshot. A browser redirect or "success" page callback is not sufficient evidence to move the order to `PAID`.

If funds were actually captured but do not match the current revision, record the transaction and route it to reconciliation, refund, or exception handling per policy. Never silently alter the order total to match a webhook, nor drop the money trail because the order state could not transition.

## 12. Business logic attack scenarios and blocking points

| Scenario | Consequence without controls | Blocking point |
|---|---|---|
| Modify `unitPrice` to 1 in request | Forged unit price becomes official snapshot | Server prices and ignores/rejects client price fields |
| Use quote of another account or tenant | Gain unauthorized contract prices or discounts | Object-level authorization and binding quote to subject |
| Keep quote for one item then swap SKU or quantity | Price applied to mismatched inputs | Bind all price-affecting inputs to quote/version |
| Edit cart concurrently with checkout | Snapshot and purchased goods diverge | Locking or versioning enforced across all edit paths |
| Run two requests to claim last coupon use | Exceeds promotion quota | Atomic, idempotent benefit hold/consumption |
| Overflow unit price times quantity | Wrong or negative total | Business bounds and overflow-checked arithmetic |
| Tamper with payment amount after order creation | Underpay locked order amount | Payment attempt reads amount from immutable snapshot |
| Replay webhook or retry | Multiple shipments or benefit consumptions | Deduplication and conditional state transitions |
| Change revision then send old payment result | New order treated as paid by old transaction | Bind payment attempt to snapshot and reconcile revision |
| Call admin API to directly overwrite total | Bypasses approval and audit workflows | Action/object permissions and dedicated adjustment workflows |

Correct access permissions do not replace invariant checks: the legitimate owner of an order can still attempt to tamper with prices, replay requests, or bypass reconfirmation. Conversely, accurate arithmetic does not replace authorization: another user's quote remains unauthorized data.

## 13. Testing against business outcomes

Tests must observe order data, snapshots, promotion usage counts, and payment side effects; checking only HTTP status codes often misses side effects executed before an error was returned.

| Category | Setup and action | Outcome to prove |
|---|---|---|
| Happy path | Use example data and finalize order | Total 306,600 VND; components match and payment attempt points to exact snapshot |
| Price tampering | Inject price 1 or total 0 into payload | Forged data does not dictate amount; API rejects or uses server price per contract |
| Authorization | Use quote of another user or tenant | No order created, no coupon consumed, no quote contents leaked |
| Catalog change | Update catalog after lock | Order details and payment request continue using accepted snapshot |
| Stale quote | Change `cartVersion`, address, or shipping option | Mismatched quote rejected; new price confirmation required when needed |
| Quote expiration | Test before, at exact boundary, and after expiration | Follows time convention, e.g., `now < expiresAt`, using server clock |
| Concurrency | Truly run cart edit and checkout simultaneously | One consistent data combination accepted; the other detects conflict |
| Promotion quota | Two checkouts racing for last use | Only valid count held/consumed; quota not exceeded |
| Retry | Send concurrently with same key then resend after commit | Only one order, one locked snapshot, and one promotion consumption effect |
| Key conflict | Reuse key with different quote or `cartVersion` | Rejected; old fingerprint or result not overwritten |
| Arithmetic | Test limits, overflow, discount exceeding price, remainder allocation | Fails safely or yields policy-compliant results; parts always sum to total |
| Webhook | Duplicate event, wrong currency, underpayment, wrong revision | No extra shipment; no invalid `PAID` transition; money exceptions still recorded for reconciliation |
| Expiration race | Run expire job alongside success webhook | Result follows chosen policy without losing real transactions |
| Post-commit failure | Simulate worker sending request before marking outbox | Retry creates no new business payment request for same attempt |
| Partial refund | Return items partially across multiple requests | Uses original transaction allocation and never refunds beyond eligible captured balance |

Concurrency tests should have synchronization points so two requests enter the hazard window simultaneously; running two requests sequentially does not prove race-condition safety. Expiration tests should use controllable clocks instead of waiting in real time.

## 14. Audit and reconstructing a pricing decision

A useful audit record links request, order, snapshot revision, quote version, pricing policy, promotion reservation, and payment attempt. For manual adjustments, also log the actor, permission or approval used, reason, and adjustment transaction.

Signals to monitor include quote expiration rates, version conflicts, payloads attempting price tampering, idempotency conflicts, payment amounts diverging from snapshots, and webhooks for old revisions. Logs need sufficient identifiers for investigation without containing payment secrets or unnecessary sensitive data.

Snapshot checksums or signatures can assist tamper detection if designed for the right threat model. A hash sitting in the same database, editable by the same account, does not protect against someone with full access to modify both data and hash. Nor does it replace authorization, invariants, transactions, or audits.

When evaluating an order price snapshot design, trace a transaction end to end: who was permitted to use that price, which inputs were accepted, how the total was derived, which version was paid, and how history remains explainable after the catalog changes. Only when every question has clear data and rules does a snapshot truly protect the order's price agreement.
