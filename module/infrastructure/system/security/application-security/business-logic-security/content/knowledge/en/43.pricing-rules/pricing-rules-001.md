# Price source authority

## 1. Who decides which price is in effect?

**Price source authority** is the rule that determines which source has the authority to provide the price that the system uses to create a payment obligation, grant usage entitlements, or fulfill delivery.

In the **Pricing Rules** chapter of the **Business Logic Security** module, the question does not stop at "is the price a positive number?". The system must also determine:

- Which product, variant, selling unit, and transaction type does this price belong to?
- Who is allowed to use that price list or offer?
- During what time window is the price in effect?
- When multiple sources match, which source takes precedence?
- Is the displayed price locked, or must it be recalculated before placing an order?
- Can a quote be reused to create multiple orders or make a partial payment?

A well-formed request can still cause abuse if the server mistakenly trusts a client-submitted price, allows selecting an unauthorized price list, or executes against data that has changed.

The principle of recalculating security-sensitive values such as prices and permissions on the server side is also stated in the [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html). This lesson concretizes that principle using a model of price lists, quotes, and checkout confirmation.

### 1.1. Distinguishing different types of "price"

| Data type | Purpose | Does it automatically grant authority to collect payment or fulfill delivery? |
| --- | --- | --- |
| Price displayed on the product page | Helps users for reference | Not sufficient |
| List price in the catalog | A base price source | Only when selected in the right context and still in effect |
| Contract price | Commercial terms for the entitled party | Requires verifying the contract and scope |
| Promotional price | Campaign-based offer | Requires checking eligibility and combining conditions |
| Price in the cart | Calculation result at a cart version | May need recalculation or issuing a quote |
| Price in a locked quote | Commitment with conditions and expiration | Usable when the quote is valid and properly accepted |
| Price in a confirmed order | Snapshot of the accepted obligation | Serves as the basis for payment steps under policy |
| Amount from a request or HTML | Client-supplied data | Not an authoritative source |

A price source can be a database, a pricing service, or an approved commercial quote. Authority does not come from data being named "price", residing in an internal application, or having a hard-to-guess ID.

### 1.2. Three permission groups that must be separated

1. **Authority to set and publish prices:** who is allowed to create price lists, approve prices, and put prices into use.
2. **Entitlement to a price:** which customer, contract, or sales channel is eligible to apply that price.
3. **Authority to accept and execute:** which subject is allowed to confirm the obligation, pay, or grant usage entitlements at the finalized price.

An employee authorized to enter draft prices is not necessarily authorized to publish them. Someone who knows an enterprise price code does not necessarily belong to that enterprise. A payment provider accepting an amount also does not prove that the buyer paid the right price for the product.

## 2. Example: a valid price without authority

Suppose a software license has SKU JAVA-PRO-LICENSE:

~~~text
Retail price: 600,000 VND / license
Enterprise A contract price: 450,000 VND / license
Contract price condition: at least 10 licenses
~~~

The values in this lesson are for illustration only.

### 2.1. Trusting unitPrice from the client

A dangerous request if trusted directly by the backend:

~~~json
{
  "sku": "JAVA-PRO-LICENSE",
  "quantity": 2,
  "currency": "VND",
  "unitPriceMinor": "1000",
  "totalMinor": "2000"
}
~~~

Vulnerable code pattern:

~~~java
// Intentionally insecure.
long total = Math.multiplyExact(
    request.unitPriceMinor(),
    request.quantity()
);
paymentService.create(total, request.currency());
~~~

Checking quantity > 0, unitPrice > 0, and preventing integer overflow still does not fix the flaw. The calculation may be completely accurate while using an unauthorized price.

### 2.2. Looking up a price by ID without checking scope

Another backend does not accept an amount, but accepts a price ID:

~~~json
{
  "sku": "JAVA-PRO-LICENSE",
  "quantity": 2,
  "priceId": "enterprise-a-450k"
}
~~~

If the server only checks that the price ID exists and then reads the amount, a retail buyer can use A's contract price even without belonging to A and without meeting the minimum quantity.

Therefore:

~~~text
Price exists != price is applicable to this request.
Valid ID != entitlement to commercial terms.
~~~

### 2.3. Right product, wrong unit or billing cycle

A price ID may belong to the same product, yet be:

- A one-month price instead of a one-year price.
- A single-license price instead of a ten-license pack price.
- A renewal price instead of a new subscription price.
- A feature-limited trial price instead of a full package.
- A price for a different variant or market.

Matching product ID alone is not enough. The scope of the price source must match all conditions related to the price and the entitlement granted.

## 3. Authoritative price source model

### 3.1. A price record must carry semantics

A price source should minimally specify:

~~~text
tenant and seller
SKU / variant / selling unit
transaction type or service cycle
currency and amount
entitled party or contract
sales channel and market
quantity conditions
effective period
data and policy version
publication status
provenance and approval decision
~~~

Not every product is required to have every field. However, any factor that changes the price must reside in the decision model, not be hidden in a UI convention.

### 3.2. Context must be built from trusted data

A pricing context may include:

~~~text
tenant
buyer and represented organization
seller
SKU / variant
normalized quantity
allowed currency
contract assignment
verified customer segment
sales channel
market and relevant address type
purchase type / billing interval
pricing effective time
~~~

Different input sources require different levels of trust:

| Information | Appropriate determination method |
| --- | --- |
| Tenant, principal | Authentication and authorization context |
| Purchasing organization | Membership association and representation rights |
| SKU, variant | Catalog and valid selection |
| Quantity | Request validated for value domain and unit |
| Contract | Authoritative contract assignment for the buyer |
| Customer tier | Server-side membership/segment data |
| Sales channel | Authenticated application or integration context |
| Currency | Selection within supported scope and selling conditions |
| Effective time | Server-side clock according to policy |
| Market and related conditions | Business data verified for the intended purpose |

Do not accept `customerTier = VIP`, `channel = INTERNAL`, or `contractOwner = A` as proof merely because the request is authenticated.

Address or region may be user-declared, but the verification level and usage must align with policy. Locale, browser language, or a single network signal does not on its own grant entitlement to a different price list.

### 3.3. Authority by component

| Component | Authoritative decision source |
| --- | --- |
| Base unit price | Validly published catalog/price book |
| Negotiated price | Approved contract or offer within the proper scope |
| Quantity tier | Normalized quantity and server-side tier rules |
| Discount | Promotion engine and verified eligibility |
| Shipping fee | Shipping method and authoritative shipping rate source |
| Tax or surcharge | Engine and policy configured for the business |
| Currency conversion | Authoritative conversion quote if required by the product |
| Rounding | Versioned rounding policy |
| Total payable | Aggregated result of the pricing decision |

A client must not declare a component as 0 to exclude it from the total. Conversely, the backend must not add back an amount already included in the unit price because it failed to record which components the price includes.

## 4. Selecting a price source: eligibility first, precedence second

### 4.1. Do not default to the lowest price

Suppose there are four sources:

~~~text
Retail: 600,000
Campaign: 520,000
Enterprise contract: 450,000
Verified student offer: 420,000
~~~

There is no general rule that a customer always gets the minimum of the four prices. The buyer may not belong to the contract, may not hold student status, or the campaign may not apply to the selected SKU.

A pipeline might be:

~~~text
1. Build an authoritative context.
2. Filter by tenant, seller, SKU, and unit.
3. Filter by currency, purchase type, cycle, and time.
4. Check contract/offer entitlement.
5. Check quantity and business conditions.
6. Apply the defined precedence order.
7. Evaluate discounts and combining rules.
8. Calculate remaining components.
9. Finalize the result and provenance.
~~~

### 4.2. Illustrative precedence example

A product may specify:

~~~text
Approved negotiated offer
  > eligible enterprise contract
  > eligible campaign price
  > retail price
~~~

This is an example policy, not a mandatory order. What matters is that the order is clearly defined and consistently applied.

If two contracts both match at the same precedence level, an approved tie-breaking rule or a conflict error is needed. Do not accidentally pick the first record returned by the database, the newest record, or the cheapest level.

Do not treat "no contract price found" and "contract service unresponsive" as the same result. A source access failure must not silently turn into a conclusion that no terms apply.

### 4.3. Tiered pricing must define the calculation method

For a quantity of 10, two models can differ:

- **All-units:** once a tier is reached, the entire quantity uses that tier's single unit price.
- **Graduated:** each portion of the quantity is priced according to its corresponding tier.

A single `tierPrice` field is not enough to describe both. The server must keep the algorithm, quantity brackets, and version explicit.

Users must not be able to declare a pricing quantity different from the quantity for which entitlements are granted. If quantity is aggregated by SKU, contract, or period, splitting one line into multiple lines must not alter the aggregation scope outside policy.

### 4.4. Base price and discounts must not be double-counted

A contract price may already be the final price for merchandise and must not be stacked with a campaign discount. Another offer may allow combining.

The system must be able to store:

~~~text
selected source
base amount from the selected source
applied adjustments
excluded adjustments and reasons
final result
~~~

Do not subtract the offer a second time in the payment service just because that service also receives a coupon code from the client.

## 5. Publishing and changing prices is an authorized workflow

### 5.1. Lifecycle of a price version

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: Create or import version
    DRAFT --> APPROVED: Review and approve
    APPROVED --> PUBLISHED: Publish with authority
    PUBLISHED --> RETIRED: Retire from new decisions
    RETIRED --> [*]
~~~

A real-world model may add SCHEDULED or REJECTED. Ensure that drafts cannot be used by the resolver as active selling prices.

A published version should have immutable price data. Changing an amount, currency, or eligibility through a new version supports traceability and prevents a historical price ID from silently changing meaning.

### 5.2. Permission to edit prices does not mean permission to bypass all conditions

Controls that may be needed:

- Sellers may only edit prices in catalogs within their scope.
- Support staff may only create adjustments within allowed bounds.
- Offers exceeding thresholds require an approver with appropriate authority.
- When required by policy, the creator and approver must be independent.
- Scheduled publication must use server-side time.
- Price-import service accounts may only update their granted scope.
- Changing precedence or fallback sources also requires authorization because it affects money.

A `PATCH product` endpoint that accepts the entire entity can create a mass assignment path to `published`, `approvedBy`, or `unitPrice`. Update DTOs must restrict fields to the specific action and must not map the raw payload onto a privileged model.

### 5.3. Zero price is a decision that must be justified

Free products, gifts, or trials may have a total of 0. It is not always necessary to forbid all zero prices, but a valid source and clearly defined entitlements are required.

A missing price, parse error, pricing service timeout, or cache miss must not be treated as a price of 0. Authority to fulfill free of charge must come from an authoritative decision, not from a variable's default value.

## 6. From pricing decision to an acceptable quote

### 6.1. Storing the result along with its provenance

A pricing decision should not merely return the number 1,130,000. It must be able to explain why that amount was applied.

Example of a retail order:

~~~text
2 licenses * 600,000 = 1,200,000
Valid discount       =   100,000
Shipping fee         =    30,000
Tax in example       =         0
Total payable        = 1,130,000 VND
~~~

The example does not describe tax rules for any specific jurisdiction. Components must be determined by the appropriate engine and policy.

A quote may store:

~~~json
{
  "quoteId": "pq-842",
  "tenantId": "tenant-a",
  "buyerId": "buyer-19",
  "checkoutIntentId": "checkout-301",
  "cartId": "cart-78",
  "cartVersion": 12,
  "purpose": "NEW_PURCHASE",
  "currency": "VND",
  "pricingDecisionId": "pd-917",
  "pricingReleaseId": "release-31",
  "pricingPolicyVersion": "pricing-policy-v7",
  "roundingPolicyVersion": "money-policy-v3",
  "lines": [
    {
      "lineId": "line-1",
      "sku": "JAVA-PRO-LICENSE",
      "unit": "LICENSE",
      "quantity": 2,
      "priceSourceKind": "RETAIL",
      "priceRecordId": "retail-java-pro",
      "priceVersion": 12,
      "unitPriceMinor": "600000",
      "subtotalMinor": "1200000"
    }
  ],
  "discountMinor": "100000",
  "shippingMinor": "30000",
  "taxMinor": "0",
  "payableMinor": "1130000",
  "createdAt": "2026-11-22T03:00:00Z",
  "expiresAt": "2026-11-22T03:05:00Z",
  "state": "ISSUED"
}
~~~

IDs and timestamps are illustrative. Amounts use integer strings in this JSON to avoid precision loss on clients with limited numeric representation ranges.

A real quote also needs references to discount allocation, shipping selection, and price-affecting inputs. Object versions or canonical digests can be used instead of exposing all sensitive data.

### 6.2. Two contracts regarding price changes

There are two different design approaches:

**Recalculate on confirmation:** the price on the cart is only an estimate. Upon confirm, the server calculates the current price; if conditions or totals change, the client must receive the new result and accept it according to the product flow.

**Lock price until quote expiration:** the server issues a time-bounded commitment. A valid confirm uses that exact snapshot, without recalculating with a new price simply because the catalog was just updated.

This lesson uses the second model. The quote is issued from a valid source; the example's expiry does not exceed the source's allowed window for issuing commitments. Upon confirmation, the system checks current buying rights, binding, status, expiry, and defined revocation conditions.

Newly published catalog prices do not automatically alter old quotes. Conversely, if a quote is revoked due to a severe error or revoked contract entitlement, there must be an explicit policy and state; do not mutate the amount of an already-issued quote.

### 6.3. A quote is a price commitment, not necessarily a reservation of all resources

A quote does not by itself prove:

- Inventory is still in stock.
- Coupons still have remaining redemptions.
- Credit limits are still sufficient.
- The order has been approved.
- Payment has been collected.

If the price commitment depends on these resources, specify when reservations are made and how they are released. If not yet reserved, confirm must check or atomically reserve under policy and be able to reject when conditions no longer hold.

Do not promise an unconditionally locked price in the UI if the backend can still drop an offer without requiring re-acceptance of the amount.

### 6.4. Quote IDs and signatures do not replace authorization

The client may send a quote ID or a payload signed by the pricing service. In both cases, it is still necessary to verify:

~~~text
correct issuer / authoritative source
correct tenant and buyer
correct checkout intent and cart version
correct purpose, quantity, currency, and critical inputs
valid expiration and status
not yet accepted for another order
~~~

A signed token protects integrity, but it does not prevent replay or misuse across subjects if the system fails to check the conditions above.

Do not accept pricing response JSON sent back by the client and assume it has the same authority as a response fetched directly by the backend from an authenticated service.

## 7. Invariants of the pricing flow

In a simple model where discounts only deduct from merchandise:

~~~text
subtotalMinor = sum of validly calculated merchandise lines

0 <= discountMinor <= subtotalMinor
shippingMinor >= 0
taxMinor >= 0

payableMinor =
    subtotalMinor - discountMinor + shippingMinor + taxMinor

payableMinor >= 0
~~~

Products with shipping discounts, tax-inclusive pricing, or multi-step calculations must be modeled accordingly. Do not apply the example formula to every case.

Authority invariants:

1. Every line has a valid price source for the exact context.
2. All components in the total share the same currency and unit convention.
3. The billed quantity matches the fulfilled quantity or granted entitlement.
4. The quote is bound to the right intent, cart, and version.
5. The confirming actor has authority over the buyer and related objects.
6. The order snapshot equals the accepted quote, not an arbitrary amount from the request.
7. One checkout intent creates only one order in this lesson's model.
8. One quote can be accepted for only one order.
9. A consumed cart cannot be confirmed again with a new intent.
10. Payment requests are built from the order snapshot and reconciled accurately when confirming the result.
11. Success is returned only upon full commit.

Points 7 through 9 prevent deduplication from relying solely on an HTTP key. Creating a new cart for a genuinely new purchase is a separate action that must go through the normal process.

## 8. Quote lifecycle and checkout confirmation

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: Issued from valid source
    ISSUED --> ACCEPTED: Create order and consume intent
    ISSUED --> EXPIRED: Expired
    ISSUED --> SUPERSEDED: New quote selected
    ISSUED --> REVOKED: Revoked per policy
    ACCEPTED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
    REVOKED --> [*]
~~~

ACCEPTED means the price has been accepted into an order. It does not mean the order is PAID.

### 8.1. When the cart changes

Changes that may affect a quote include:

- SKU, variant, selling unit, or quantity.
- Represented buyer, contract, or relevant address.
- Shipping method.
- Coupons or promotional conditions.
- Purchase type, service cycle, or currency.

The server must increment the appropriate version or update the snapshot binding. Do not merely match the quote against the cart ID and ignore changed contents.

If a new quote is issued, updating the selected quote for the intent and marking the old quote SUPERSEDED must be consistent. Users must not be able to arbitrarily use an older, more favorable quote after the cart has changed.

### 8.2. Expiration must be checked at acceptance time

The condition is:

~~~text
quote.state == ISSUED
serverDecisionTime < quote.expiresAt
~~~

An EXPIRED-updating job that has not run yet does not extend validity. If a transaction waits on locks for a long time, a fresh check timestamp must be taken before claiming, rather than using a timestamp from the start of the request.

This lesson's model treats the time the quote is claimed within a short transaction as the point of acceptance. Do not place slow network calls between checking and recording the decision.

## 9. API and Java service example

### 9.1. Client sends selection and reconciliation conditions

~~~http
POST /checkout-intents/checkout-301/confirm
Idempotency-Key: 2aa5029e-895f-4a8e-bba5-afbb7dc0487a
Content-Type: application/json

{
  "quoteId": "pq-842",
  "expectedCartVersion": 12,
  "expectedCurrency": "VND",
  "expectedPayableMinor": "1130000"
}
~~~

The expected amount is a condition to detect that the client is confirming different data from the quote. It does not become a price source.

If the current quote differs from the amount the user just saw, the server must neither treat `expectedPayableMinor` as the amount to collect nor silently increase the amount without the user's consent.

### 9.2. Confirmation transaction outline

The pseudocode below assumes the intent, cart, quote, and required reservations reside in the same database. The repositories and policies represent contracts to be implemented, not an immediately compilable application.

~~~java
@Transactional
public CheckoutResult confirm(
        Principal principal,
        ConfirmCheckoutCommand cmd) {

    CheckoutRef ref = intents.findAccessibleRef(
        principal, cmd.checkoutIntentId()
    );
    permissions.requireCheckoutAccess(principal, ref);

    String fingerprint = fingerprints.forConfirm(
        principal.tenantId(), principal.clientId(),
        cmd.checkoutIntentId(), cmd.quoteId(),
        cmd.expectedCartVersion(),
        cmd.expectedCurrency(), cmd.expectedPayableMinor()
    );

    OperationClaim op = operations.claimOrLoad(
        principal.tenantId(), principal.clientId(),
        "CONFIRM_CHECKOUT", cmd.idempotencyKey(), fingerprint
    );

    if (op.completed()) {
        return op.savedResult();
    }

    CheckoutIntent intent = intents.lock(
        principal.tenantId(), cmd.checkoutIntentId()
    );
    Cart cart = carts.lock(principal.tenantId(), intent.cartId());
    PriceQuote quote = quotes.lock(principal.tenantId(), cmd.quoteId());

    intent.requireUnconfirmedAndSelectedQuote(quote.id());
    cart.requireNotConsumed();
    cart.requireVersion(cmd.expectedCartVersion());
    quote.requireBoundTo(principal, intent, cart);
    quote.requireExpectedTotal(
        cmd.expectedCurrency(), cmd.expectedPayableMinor()
    );

    permissions.requireCurrentBuyingRights(principal, cart, quote);
    pricingPolicies.requireAuthoritativeAndNotRevoked(quote);
    approvals.requireValidFor(cart, quote);

    // Only internal operations that can roll back with the transaction.
    benefits.reserveIfRequired(quote, intent.id());
    fulfillmentPolicies.requireOrderCanBeAccepted(cart, quote);

    Instant decisionTime = time.authoritativeNowAfterLocks();
    quote.requireIssuedAndUnexpiredAt(decisionTime);

    Order order = orders.insertUniqueForIntent(
        intent, cart, quote.immutableSnapshot()
    );
    quote.markAccepted(order.id(), decisionTime);
    intent.markConfirmed(order.id());
    cart.markConsumed(order.id());

    if (order.payableMinor() > 0) {
        outbox.appendPaymentRequested(order);
    } else {
        pricingPolicies.requireAuthorizedZeroPrice(order);
        outbox.appendNoPaymentRequiredOrder(order);
    }

    return operations.complete(op, order);
}
~~~

Key points:

- Do not take unitPrice or total from the request to build the order.
- Do not require the quote to match the latest catalog version if policy validly locks the price.
- Every special price entitlement must be checked against the quote and policy conditions, not merely cart-view permission.
- Idempotency claim, reservation, order creation, quote/intent/cart consumption, and outbox must commit together.
- Failures after reservation must roll back everything; rollback configuration must cover actual exception types.
- Retries with the same key must not re-run reservation or order creation.
- Permission to view the result must be checked before returning a stored result.

If fulfillment or payment is an external service, write a request to the outbox instead of making a network call inside this transaction. Pending states and compensation handling must be modeled for external resources.

### 9.3. Database constraints supporting deduplication

Minimal PostgreSQL example:

~~~sql
CREATE TABLE checkout_order (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    checkout_intent_id UUID NOT NULL,
    cart_id UUID NOT NULL,
    quote_id UUID NOT NULL,
    currency VARCHAR(3) NOT NULL,
    subtotal_minor NUMERIC(20, 0) NOT NULL CHECK (subtotal_minor >= 0),
    discount_minor NUMERIC(20, 0) NOT NULL CHECK (discount_minor >= 0),
    shipping_minor NUMERIC(20, 0) NOT NULL CHECK (shipping_minor >= 0),
    tax_minor NUMERIC(20, 0) NOT NULL CHECK (tax_minor >= 0),
    payable_minor NUMERIC(20, 0) NOT NULL CHECK (payable_minor >= 0),
    PRIMARY KEY (tenant_id, order_id),
    UNIQUE (tenant_id, checkout_intent_id),
    UNIQUE (tenant_id, cart_id),
    UNIQUE (tenant_id, quote_id),
    CHECK (discount_minor <= subtotal_minor),
    CHECK (
        payable_minor
        = subtotal_minor - discount_minor + shipping_minor + tax_minor
    )
);
~~~

Uniqueness on cart is a choice of the one-cart-one-confirmation model. An application may use a different model, but must maintain a stable business identifier for the same checkout attempt.

A complete schema needs tenant-scoped foreign keys to intent, cart, and quote, plus order lines with provenance. The CHECK constraints above do not by themselves prove that line sums equal subtotal or that price sources are authorized; protection is needed in the transaction and business layer.

Quote refresh, cancel, and confirm flows must follow a compatible lock order. If optimistic locking is used, a conflict must roll back and retry the entire operation, never overwriting a newer snapshot with stale data.

## 10. Caches, replicas, and pricing service failures

### 10.1. Caches do not become an authority on their own

A cache may serve display prices or hold a versioned snapshot. However, it must be clear whether the cache represents:

- A reference price.
- A copy of published prices with a freshness contract.
- A valid quote already issued by the pricing authority.

An entry in session or localStorage is insufficient as a decision source. A server-side copy also needs clear version, context, and validity rules.

Cache keys must cover factors that alter the result, such as tenant, SKU/variant, unit, currency, purchase type, quantity tier, channel, eligible contract/group, and policy/release version.

Do not share private contract price results with retail buyers. For truly public prices independent of the customer, cache under an explicitly defined public scope rather than adding unnecessary personal data.

### 10.2. One decision requires consistent data sources

Reading line A's price from an old release and line B's from a new release can create a combination never published by any policy.

One design approach is to use immutable pricing releases: the resolver selects a single release and related versions and stores the release ID in the decision. Contract prices, promotions, and other components also need appropriate versions/provenance.

If the pricing service is remote, it can be asked to issue an authoritative quote bound to the request context and cart version. The order service verifies provenance, binding, and validity before saving. There is no need to hold database locks on the cart across the network call.

When the cart or context changes while waiting for a pricing response, the old response must not be attached to the new version. This must be detected and trigger a recalculation.

### 10.3. Fallbacks must be pre-approved

When a source fails, the system may:

- Pause issuing new quotes.
- Use a snapshot still within allowed conditions.
- Switch to a defined backup source.
- Continue showing reference prices while disallowing confirmation.

Do not fall back to a client amount, zero price, price from another tenant, or indefinitely stale data. If a fallback changes the price or drops an offer, display it and require re-acceptance per the product contract.

Read replicas may be suitable for display, but must not rely on stale state to bypass quote revocation, customer permissions, or whether an intent has already been confirmed. Those decisions require authoritative data under the chosen consistency model.

## 11. Payment integration must not create another arbitrary price source

A payment provider may accept a price ID or price data sent by the backend when creating a payment session. For example, [Stripe Create a Checkout Session](https://docs.stripe.com/api/checkout/sessions/create) has line items referencing a Price and quantity.

The application must determine those references from authoritative data. The fact that a provider accepts a Price ID does not prove that the Price belongs to the right SKU, tenant, cycle, or customer entitlement.

### 11.1. Two mapping patterns to protect

**Using a pre-created provider Price ID:**

~~~text
internal offer/version
  -> managed mapping
  -> provider account + provider Price ID
  -> matching currency, unit, cycle, and conditions
~~~

The client may choose an offer from an allowed list, but the server must resolve and verify the mapping. Never forward an arbitrary provider Price ID sent by the client.

**Using a backend-constructed amount:**

~~~text
accepted order snapshot
  -> amount/currency adapter
  -> payment request
~~~

Do not take the amount from the browser at this step. The adapter must preserve units and currency, and must not recalculate from current catalog prices.

### 11.2. Define who finalizes the last components

If the system has already locked the entire payable amount, the payment session configuration must match that amount.

If the provider is delegated to calculate a final component such as tax or shipping, the prior quote must accurately represent the unfinalized portion. A flow is required to receive the final result, verify it, and record corresponding acceptance. Do not simultaneously treat an old total as immutable and let the provider add unmodeled charges.

### 11.3. Reconcile results before granting benefits

When confirming payment, verify:

- The provider account and transaction object are linked to the right order/payment attempt.
- The actual amount and currency match the payable obligation.
- The status meets the criteria for recording success.
- The event or operation has not already been applied.
- The granted benefits match the purchased product, quantity, and cycle.

A redirect to a success URL is not proof of full payment. Webhooks also require source and context verification; do not simply accept a `paid = true` flag from an unauthenticated payload.

If the amount is lower than the order total, do not automatically mark PAID just because the provider reports that the transaction succeeded. A successful transaction can be for an amount that does not satisfy the obligation.

### 11.4. Timeouts do not turn a locked price into a new price

Suppose a payment request was sent but the response was lost. The client should not create a new order from the current catalog to "retry".

Keep the order and payment attempt, query status, or retry under the provider's idempotency contract. Do not conclude that money was not collected based solely on a network error. Late-arriving results must be reconciled back to the original order snapshot.

## 12. Idempotency and preventing quote reuse

### 12.1. Each key represents one confirmation intent

An idempotency scope can be:

~~~text
(tenant_id, client_id, operation_type, idempotency_key)
~~~

The fingerprint includes the intent ID, quote ID, and reconciliation conditions affecting the action. Amounts must be normalized according to published conventions; do not hash an approximate floating-point number.

| Scenario | Expected behavior |
| --- | --- |
| Same key, same payload, already committed | Return the same order if the caller is authorized to view it |
| Same key, different payload | Conflict |
| Same key, two concurrent requests | One executes; the other waits or retries per contract |
| Different key, same intent | Do not create a second order |
| Different intent using an already consumed cart | Do not re-confirm the same cart |
| Quote already accepted for another order | Do not reuse |
| Response lost after commit | Look up or retry to receive the created order |
| Key retention period expires | Intent/cart/quote constraints still protect against duplication |

The TTL of the idempotency store is not the TTL of the business obligation. An existing order does not disappear simply because an old cache key expired.

### 12.2. Quote refresh must not bypass completion state

Once an intent is CONFIRMED, the refresh endpoint must not:

- Re-issue a quote as if no order existed.
- Reset the cart to unconsumed.
- Create a new payment attempt unlinked from the existing order.
- Replace the order snapshot with the current catalog.

If the user wants to place a similar order again, create a new purchase intent through the workflow. Changing IDs must not be usable as a way to bypass checks on the current checkout.

### 12.3. Side effects outside the database need stable identifiers

The outbox may be replayed after a crash. Consumers that create payment sessions, issue licenses, or fulfill deliveries need stable operation identifiers and a mechanism to record prior application.

A single price confirmation does not by itself guarantee that only one license is issued if the fulfillment service handles duplicates unsafely. Benefit grants must be tied to the order/line/fulfillment obligation, not solely to the message delivery ID.

## 13. Refunds and order modifications must respect the original price source

Suppose an order paid 600,000 VND for one license. Later, the retail price drops to 500,000 or increases to 700,000.

A refund on the original transaction does not default to the current catalog price. The basis is the collected amount, allocated discounts/fees, refund conditions, and amounts already refunded or pending refund.

Common invariants needed:

~~~text
Total successful and pending refunds
    <= refundable portion of the original capture

Each refund obligation
    -> matches order/capture/currency
    -> complies with required policy and approval
~~~

For plan upgrades, exchanges, or prorated billing, a new pricing decision may be needed. Distinguish adjustments to the old transaction from new purchases; never silently alter historical price sources.

A support agent authorized to issue a refund does not automatically have authority to change the order price or reopen a quote to grant additional benefits. Those actions carry different authorities and require separate auditing.

## 14. Abuse vectors and where to block them

| Abuse vector | Weakness | Appropriate control |
| --- | --- | --- |
| Modifying unitPrice/total in the request | Client acts as price source | Calculate from authoritative source and quote |
| Selecting another organization's contract price | Only checks ID existence | Check price entitlement and binding |
| Using a monthly price for an annual entitlement | Mapping lacks purchase type/cycle | Verify full offer and entitlement |
| Changing quantity after receiving a quote | Quote bound only to cart ID | Version and snapshot critical inputs |
| Splitting lines to reach a tier or stack offers improperly | Aggregation scope unprotected | Normalize and enforce policy server-side |
| Using a draft or unapproved price version | Resolver ignores publication state | Publication workflow and authorization |
| Sending approved or published fields when editing an entity | Mass assignment | Action-specific DTOs and authorization checks |
| Caching enterprise prices for retail buyers | Cache key lacks context | Policy-aligned scope and key |
| Source failure defaulting to price 0 | Unauthorized fallback | Explicit error policy, never fabricate prices |
| Using an old quote after cart modification | Missing supersede/version check | Selected quote tracking and state machine |
| Sending multiple keys to confirm the same purchase | Relies solely on idempotency cache | Unique constraints on intent/cart/quote |
| Paying a small amount while claiming a large package | Payment success not reconciled against order | Check amount/currency/benefit binding |
| Employee enters an offer and self-approves beyond authority | Incomplete separation of duties | Approval matching threshold and principal |
| Refunding at a current price more favorable than paid | Order provenance not retained | Refund based on original transaction and policy |

Rate limiting and anomaly detection are useful, but do not replace object-level authorization or price invariants. Even a single request can purchase at the wrong price if the decision source is unprotected.

## 15. Testing pricing decisions and action sequences

The following scenarios are for a controlled test environment. When implementing, inspect data state, order snapshots, and side effects—not just HTTP status codes.

### 15.1. Test matrix

| Category | Scenario | What must be proven |
| --- | --- | --- |
| Authority | Client modifies unitPrice or total | Does not change the effective price |
| Authority | Client sends a valid price ID belonging to another buyer | Rejected or not selected per API contract |
| Context | Change tenant, seller, or contract | Out-of-scope price list is not used |
| Context | Right product but wrong variant, unit, or cycle | No wrong-priced entitlement granted |
| Eligibility | Claim VIP/student/enterprise in request | Server uses verified status |
| Precedence | Multiple sources qualify | Selected by policy, not query order |
| Ambiguity | Two equal-priority sources without a tie-breaker | Reports conflict instead of picking randomly |
| Quantity | At/below tier threshold; all-units and graduated | Result matches published model |
| Combining | Contract price ineligible for campaign stacking | No extra discount deducted outside policy |
| Publication | DRAFT or APPROVED price not yet PUBLISHED | Not used for new quotes |
| Time | now equals validUntil or expiresAt | Defined validity boundary is enforced |
| Zero price | Valid free source vs. price lookup failure | Only authorized cases create a 0-total order |
| Quote | Change quantity, relevant address, or currency | Old quote unusable for new context |
| Price lock | Catalog changes after valid quote is issued | Commitment preserved per price-lock policy |
| Revocation | Quote revoked or buying rights canceled | Cannot confirm outside defined conditions |
| Consent | Expected total differs from quote | Never silently charges either value |
| Cache | Cached contract price accessed by another user | Private price neither leaked nor applied |
| Failure | Pricing service timeout or stale replica | Never falls back to client price/0 or drops completion state |
| Retry | Same key and payload after lost response | Same order returned, no duplicate reserve or creation |
| Conflict | Same key with changed quote/intent | Conflict, no out-of-scope result returned |
| Concurrency | Two keys for the same intent or same cart | At most one order |
| Concurrency | Quote refresh and confirm simultaneously | Only one valid outcome per state/version |
| Atomicity | Failure after reserve before order creation | All changes in transaction rolled back |
| Atomicity | Commit succeeds but outbox not yet published | Order exists consistently, worker can continue |
| Provider | Payment succeeds with wrong amount/currency | Obligation not marked fully paid |
| Provider | Timeout followed by late success webhook | Bound to right attempt/order, no new order created |
| Refund | Catalog price changes before refund | Refund entitlement follows original transaction and policy |

Concurrency tests require multiple database transactions/connections and synchronized starting points. Mocking a resolver or repository does not prove unique constraints, locking, or commit behavior.

### 15.2. Assertions after each scenario

~~~text
Every order has an authorized pricing decision and quote.
Every line has appropriate source/version and context.
Order amount/currency matches the accepted snapshot.
Component sum matches payable per policy.
Granted entitlement quantity matches purchased quantity.
Each intent/cart/quote creates at most one order in this lesson's model.
No reservation or benefit grant is applied multiple times.
No other tenant's data is read or modified without authority.
Order transitions to paid status only when evidence matches.
~~~

For monetary calculations, use integer minor units or exact decimals per policy, checking overflow and rounding points. Do not use an arbitrary epsilon to mask discrepancies between server totals and locked amounts.

### 15.3. Sequence testing rather than isolated endpoint tests

Sequences to pay attention to:

~~~text
Create cart -> get quote -> edit quantity -> confirm old quote
Get contract quote -> revoke org permissions -> confirm
Get quote -> catalog publishes new price -> confirm within window
Confirm -> lose response -> retry with new key -> refresh quote
Create payment -> timeout -> receive webhook -> retry consumer
Pay -> catalog changes -> partial refund -> retry refund
~~~

After each step, verify state, provenance, order count, reservations, and benefit grants. Reordering requests can expose flaws that happy-path tests miss.

## 16. Auditing and operating price sources

An order must be traceable along the chain:

~~~text
Eligible buyer and context
  -> selected price source and version
  -> precedence/combining policy
  -> pricing decision
  -> quote and acceptance
  -> order snapshot
  -> related payment and fulfillment
~~~

Data to store includes source kind/ID/version, contract or offer reference, quantity, currency, monetary components, policy/release version, quote expiry, principal, approval reference, and idempotency operation.

It is unnecessary to log full personal data to prove the price source. Use references and control read access to private commercial data; do not log payment tokens or authentication secrets.

Monitor signals such as:

- Repeated requests for unauthorized price IDs.
- Expected totals consistently lower than quotes.
- Spikes in quote conflicts, replays, or refreshes after confirm.
- Unusual increases in zero prices, overrides, or fallbacks.
- Caches returning wrong segments or decisions missing source/version.
- Unusual changes to price publication, precedence, or contract assignments.
- Order totals mismatching payment amounts or benefit grants.
- Hanging reservations and long-unverified payment attempts.

Reconciliation jobs can detect decisions lacking provenance, mismatched totals, or duplicate fulfillment. They do not replace proper transaction protection from the start.

If an incorrect price is found to have been used, a justified and authorized revocation or adjustment workflow is needed. Never directly edit historical order prices just to make reports match the current catalog.

## 17. Design completion criteria

A price source authority design must clearly answer:

1. Which sources are authorized to issue prices and who has permission to publish or override?
2. On what data is a buyer's entitlement to that price source based?
3. Are SKU, variant, unit, quantity, currency, and cycle axes thoroughly verified?
4. How are precedence and combining rules determined when multiple sources match?
5. Is the displayed price indicative or a commitment; when is re-acceptance required?
6. How is a quote bound to the intent and context version?
7. How are source failures, stale caches, or revoked permissions handled?
8. Which transactions and unique constraints prevent duplicate confirmation?
9. Do payment and fulfillment execute against the exact accepted snapshot?
10. Can every amount in an order be explained by source, policy, and approval?

A business-safe price is one selected from the right source for the right subject and conditions, then executed under a traceable decision. Validating amount format or price ID existence is only a small part of that protection.
