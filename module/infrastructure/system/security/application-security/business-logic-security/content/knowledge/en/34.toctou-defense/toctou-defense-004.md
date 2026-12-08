# Price recheck

## 1. Price recheck must protect the price-locking point

A buyer views a cart totaling 195,000 VND and clicks Place Order. Meanwhile, a product's price changes, a promo code runs out of uses, or another request modifies the cart. If the backend uses the client's stale total, the order may be sold at the wrong price. If the backend pulls the new price and automatically charges a higher amount, the effect no longer matches what the buyer confirmed.

**Price recheck** is verifying prices and pricing components using trusted data at a clearly defined decision point, then binding the result to the order and payment command. This is a TOCTOU defense: what was true when displayed or quoted is not guaranteed to remain true when used to produce business effects.

The goal is not merely calling `calculateTotal()` again. You must ensure:

- Applied prices originate from server-side authority and match sales policy.
- Exact products, variants, quantities, price entitlements, currency, and transaction conditions are verified.
- Comparing, consuming promotional rights, and finalizing the order do not leave a new concurrency gap.
- The order and payment command use the same finalized result rather than re-reading changed prices in a later step.
- Retries do not create extra orders or extra charges for the same purchase intent.

OWASP recommends validating cart details and recalculating totals server-side from trusted data before creating an order. [OWASP: Secure Integration of Third-Party Payment Gateways](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html)

State names, tables, and policies in this lesson are illustrative models. Amounts use VND in examples, not a convention for all currencies or all gateways.

## 2. An example of the gap between price display and use

Suppose a cart contains two items of the same product:

```text
Unit price at view time:         100,000 VND
Quantity:                              2
Subtotal:                        200,000 VND
Discount:                         20,000 VND
Shipping fee:                     15,000 VND
Displayed total:                 195,000 VND
```

An interleaved schedule:

| Time | Checkout A | Change B |
|---|---|---|
| T1 | Receives quote Q17: total 195,000 | |
| T2 | Buyer confirms Q17 | |
| T3 | | Unit price in price list changes to 110,000 |
| T4 | Creates order from unbound data | |
| T5 | Sends payment command | |

Under a policy that reprices at order acceptance, the current total would be 215,000 VND if other components stay the same. The backend must detect the discrepancy and request confirmation per product contract; it must neither treat the client-sent 195,000 as authoritative nor silently replace it with 215,000 and proceed to collect payment.

Under a different policy, Q17 might be a guaranteed quote held until a specified deadline. If Q17 is still valid, within scope, and meets accompanying conditions, accepting 195,000 can be completely valid even though the price list changed. Thus, “always take the latest price” is not a complete definition of safety.

Risk also arises when the final total does not change. For instance, another request swaps a product for a different variant whose total is still 195,000. Comparing a single number alone does not prove the buyer confirmed the exact order contents or is entitled to buy the new variant at that price.

## 3. Choose the pricing policy before implementing recheck

### 3.1. Recalculating at order acceptance time

Under the illustrative `REPRICE_AT_ORDER_ACCEPTANCE` policy, earlier cart prices are data for presentation and confirmation, while the server re-evaluates at the order finalization point. If material conditions differ from what was confirmed, the server returns a new quote and does not yet create a payment effect.

Typical flow:

```text
view cart -> receive quote Q17 -> confirm Q17
    -> recheck finds changes needed
    -> return new quote Q18, no payment order created yet
    -> buyer confirms Q18 with a new command
    -> recheck and finalize order if conditions remain valid
```

Do not let the client pass an `acceptAnyPrice=true` flag to skip necessary confirmation. If the product supports auto-accepting within a user-preauthorized price tolerance, the limit, scope, and validity must be part of a server-managed intent.

### 3.2. Honoring a quote until a defined deadline

Under `HONOR_VALID_QUOTE`, an immutable quote can lock the entitled price until a specified deadline or condition. Price recheck then verifies quote validity: subject/tenant, cart and content version, currency, expiration, promotional eligibility, policy-based revocability, and used status.

Do not blindly compare against the new price list and reject every old quote if policy promised to hold the price. Conversely, a cached total row does not automatically become a price-hold commitment. The server must distinguish estimated quotes from quotes valid for order acceptance.

### 3.3. Do not mix the two policies across layers

| Situation | Handling to define |
|---|---|
| Price list changes after quote | Recalculate or honor quote according to exact policy type |
| Quote expires before finalization | Issue new quote or reject per contract, never alter expiration silently |
| Coupon has limited uses | Did the quote reserve a use or only state conditions to recheck? |
| Buyer loses group pricing privilege | Is the quote still honored or must privilege exist at finalization? |
| New price is lower | Auto-apply savings within granted scope or require reconfirmation? |
| Shipping fee or address changes | Must re-evaluate facts affecting the transaction |
| Order already finalized, payment pending | Use finalized price or separate order-amendment workflow, do not reprice arbitrarily |

Policy is selected by the server based on transaction type, not taken from unverified client parameters. UI, order service, and payment worker must share the same finalization point—avoiding a frontend promising price lock while a worker reads the new price list.

## 4. Writing pricing invariants and data sources

### 4.1. Invariants to preserve

A checkout design may uphold these invariants:

1. Applied prices come from authoritative sources per policy, not client-declared totals.
2. Confirmed quotes bind to the exact buyer or granted scope, tenant, cart version, and material transaction data.
3. Finalized total equals the sum of components after applying identical calculation and rounding rules.
4. Finite promotional entitlements are neither consumed nor reserved beyond limits.
5. One checkout attempt does not create multiple logical orders via retries or swapping idempotency keys.
6. Payment attempts take amount, currency, and order reference from the finalized order.
7. A payment result completes only the matching order and payment attempt, with deduplication and reconciliation.

If inventory reservation is required, that is a related invariant distinct from pricing. A passing price recheck does not prove stock availability; a passing stock check does not prove correct pricing. The finalization point must coordinate required reservations per contract.

### 4.2. Facts that must be examined

| Fact | Authoritative source and constraint |
|---|---|
| SKU, variant, options, and quantity | Server-managed cart or validated input, versioned |
| Unit price, price list, and price group | Pricing source matching tenant, market, customer, and conditions |
| Internal/partner pricing eligibility | Trusted relationship or policy, never accept self-declared roles |
| Coupons and stacking rules | Server-side policy, usage state, and reservations when needed |
| Address, delivery method, and surcharges | Normalized content, versions, and trusted fee service |
| Taxes and additional charges | Transaction-appropriate rule set/service, with needed basis and versions |
| Currency and exchange rates if any | Explicit unit conventions, rate quotes, and corresponding expirations |
| Merchant/payment account | Server config matching tenant and authorized payment route |

Do not merely ignore client `total` while trusting `unitPrice`, `discountPercent`, or `customerTier` in the same request. The client may send those values for display comparison, but the server must derive or verify them via authoritative mechanisms.

### 4.3. Computing amounts under a deterministic rule

A general formula may be:

```text
subtotal       = sum of line amounts
discountTotal  = sum of policy-accepted discounts
grandTotal     = subtotal - discountTotal
                 + shippingTotal + taxTotal + feeTotal
```

Real systems must define discount application order and scope: per line, whole cart, shipping fee, or other components. Do not vary order across layers or use one rounding mode in quotes and another when creating payments.

Use exact monetary representations: integers in minor units or decimal types with explicit scale and rounding rules. Do not assume all currencies have two decimal places. If using Java `long`, check bounds and overflow when multiplying unit price by quantity, summing lines, or subtracting discounts; operations like `Math.multiplyExact` help catch overflow instead of silently producing wrong numbers.

Quantities must have proper types and bounds. Negative unit prices, negative quantities, out-of-range percentages, or discounts creating policy-violating totals must be handled per rule—not patched with `max(total, 0)` and treated as valid free orders. Zero price is allowed only with clear business basis.

## 5. Designing quotes bound to confirmed content

### 5.1. Quote as a business object

An illustrative quote for the cart above:

```json
{
  "quoteId": "quote-17",
  "quoteVersion": 1,
  "tenantId": "tenant-17",
  "buyerId": "buyer-42",
  "cartId": "cart-90",
  "cartRevision": 6,
  "pricingPolicy": "REPRICE_AT_ORDER_ACCEPTANCE",
  "currency": "VND",
  "lines": [
    {
      "sku": "SKU-A",
      "variantId": "variant-standard",
      "quantity": 2,
      "unitAmount": 100000,
      "lineAmount": 200000
    }
  ],
  "totals": {
    "subtotal": 200000,
    "discountTotal": 20000,
    "shippingTotal": 15000,
    "taxTotal": 0,
    "feeTotal": 0,
    "grandTotal": 195000
  },
  "pricingRevision": "pricing-42",
  "promotionRef": "promotion-11",
  "deliverySelectionRevision": 3,
  "expiresAt": "2026-11-22T10:05:00Z",
  "state": "AVAILABLE"
}
```

This is synthetic data; zero amounts are example values, not assertions about taxes or fees applicable to real-world transactions. Per-line discount allocations may be needed for reconciliation, refunds, and partial processing.

A quote must be immutable or increment its version properly when content changes. If using a purchase-intent fingerprint, it must cover material fields such as line items, quantities, delivery selections, currency, and buyer scope. Hashing only `grandTotal` does not identify that intent.

### 5.2. Signatures do not replace business validity

A signed or MAC-protected quote helps detect payload tampering, but does not confirm the presenter is authorized, the quote is unexpired, unrevoked, or unconsumed. The quote must also be verified against the exact tenant and customer scope per policy.

If a quote is single-use, checking unused status and marking used must coordinate atomically with order creation. Two requests verifying the same valid signature can still create two orders without appropriate state or deduplication constraints.

### 5.3. Reconfirming when material data changes

An appropriate message when Q17 is no longer acceptable could be: “Order price or terms have changed. New total is 215,000 VND; reconfirmation required.” The response should include the new quote and breakdown so the buyer understands what changed, while the backend has not created a charge command for the new amount.

Amount, currency, and material data must be bound to the corresponding confirmation step. OWASP emphasizes user awareness of transaction contents and protecting transaction data from alteration after authorization. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

In this illustrative model, a change requiring confirmation produces a new quote/confirmation command. Never let the client send `confirmed=true` with an arbitrary total to turn self-declared content into a server-accepted quote.
