# Price and Quantity Validation

## 1. Security Objectives of Price and Quantity Validation

Price and quantity validation is a set of requirements ensuring that prices, quantities, promotions, and totals of a transaction align with permitted business policy at execution time. A well-formed JSON request and a positive number can still produce an invalid transaction: buying seats outside one's tenant, using an expired price, splitting lines to bypass limits, or paying the right amount for a different product.

In the Business logic security chapter of the security requirements module, the goal is to describe conditions and evidence enabling the system to preserve transaction integrity. Risks must connect to data sources, permission models, quote/order states, calculations, and acceptance criteria. Rules must take effect across APIs, workers, and integration points creating side effects, even when the UI exposes only a small set of choices.

A learning platform may sell individual learning seats, multi-seat organization bundles, and spots in capacity-limited classes. Quantities across these three product types carry different meanings. An individual seat may be purchasable only once per person; an organization bundle may sell multiple seats; class spots also depend on actual capacity. A single rule `quantity > 0` cannot apply to all of them.

[OWASP WSTG — Test Business Logic Data Validation](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/10-Business_Logic_Testing/01-Test_Business_Logic_Data_Validation) emphasizes validating business logic alignment on the backend and at handoff boundaries. In this lesson, that is concretized into invariants covering price sources, limits, currencies, and side effects.

All products, prices, limits, and requirement IDs below are hypothetical examples. They illustrate how to write measurable specifications, not pricing policies, tax rules, or default thresholds for every system.

## 2. Establishing Sources of Truth and Trust Boundaries

Clients send purchase intent: which offer, which quantity, which recipient person or organization, and promo code if any. The server determines whether the offer exists, is sellable to the current subject, valid unit price, currency, promo eligibility, and payable amount. A field sitting in a hidden input, local storage, mobile app, or official frontend request remains client-modifiable.

Example quote-creation request for the platform:

```json
{
  "items": [
    {
      "offerId": "course-team-seat-01",
      "quantity": 2,
      "beneficiaryGroupId": "team-17"
    }
  ],
  "promotionCode": "LEARN10"
}
```

Buyer identity and tenant are determined from authentication context and authorization checks. `beneficiaryGroupId` is an object requiring usage permission checks; knowing an ID does not suffice to buy or grant seats into that group. If an API allows choosing currency, the chosen value must belong to the set permitted for the offer and market; it does not grant clients authority to alter amounts by swapping currency codes.

| Data | Authoritative Source in Example | Validation to Specify |
|---|---|---|
| Offer, entitlement type, selling unit | Managed catalog/offer service | Selling status, tenant/market, version, and purchase eligibility |
| Unit price, tier pricing | Server-side price list or valid contract | Exact offer, subject, timing, and currency |
| Requested quantity | Client-submitted per schema | Data type, unit bounds, aggregate limits, and capacity |
| Promo conditions/discount | Server-side promotion policy | Eligible audience, validity window, scope, cap, and usage count |
| Fees and other pricing components | Approved policy | Calculation order, basis, rounding, and version |
| Payable total | Server-side pricing service or module | Recomputed from trusted sources and bound to specific order |
| Payment outcome | Verified provider channel per contract | Exact merchant account, order, amount, currency, and status |

In the illustrative quote API, fields `unitPrice`, `discountAmount`, `total`, `paid`, and `overridePrice` are excluded from the allowlist and rejected. If another API needs to receive an amount the client saw to detect price changes, that field serves only as an expected-comparison condition; it does not replace the server price source.

Server-signed prices or hard-to-guess quote IDs help protect integrity but do not replace authorization and state checks. Quotes belonging to another tenant, expired quotes, changed versions, or already-consumed quotes still require policy handling. Do not turn a once-valid object into an indefinite right to purchase.

## 3. Specifying Syntax, Data Types, and Canonicalization

[OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) distinguishes syntactic validation from semantic validation. For prices and quantities, schemas must specify both: how numbers are represented and whether a value is valid for the current operation.

The seat-purchasing profile in this lesson defines `quantity` as a JSON number represented as a positive integer with no fractional part or exponent; each line ranges from 1 to 10. Strings `"2"`, `null`, booleans, arrays, `2.0`, `2e0`, negative numbers, and out-of-range numbers are rejected. This is a contract choice of this profile, even though some parsers treat `2.0` as numerically equivalent to an integer. When token representation checks are needed, adapters must preserve enough information without coercing types prior to validation.

| Input | Outcome Under Profile | Rationale |
|---|---|---|
| `2` | May proceed to business validation | Correct type and within initial domain |
| `0`, `-1`, `11` | Reject | Outside per-line domain 1..10 |
| `1.5`, `2.0`, `2e0` | Reject | Does not match token form accepted by contract |
| `"2"`, `true`, `null` | Reject | Wrong type; no automatic coercion |
| Number with thousands of digits | Reject before expensive computation | Exceeds token/request size limits |
| Duplicate `quantity` fields | Reject in parser per verified configuration | Prevent one layer taking first value and another taking last |

If using forms or query parameters, define an explicit policy for repeated parameters; do not allow `quantity=1&quantity=10` to be interpreted differently between gateway and backend. Each API selects one documented data type; do not implicitly accept numbers, numeric strings, thousands separators, and locale-specific formats simultaneously.

Display formats like `299.000` in the UI must not be used directly as monetary protocol representations. Specify canonical decimal strings or integers in the chosen payment unit, along with currency code. Forbid or bound exponents, precision, scale, and length before constructing expensive numeric objects. Never accept `NaN`, infinity, or non-finite values through any adapter.

Limits must cover the overall request: for example, max 64 KiB body, 20 lines pre-normalization, 100 total units, and bounded lengths for offer/promo codes. These numbers are an illustrative profile only. Rejecting invalid input must occur before reserving capacity, consuming vouchers, or calling payment providers.

Normalization must follow published rules only. Do not take the absolute value of negative numbers, truncate decimals, turn invalid values into 0, or clamp over-limit quantities to the cap and treat it as user agreement. If the UI proposes an adjustment, the server returns clear results for explicit user re-confirmation.

## 4. Quantities Must Bind to Selling Units and Limit Scopes

Each offer must define its unit: one learning entitlement, one seat in a bundle, one class, one month, or one bundle with a fixed seat count. `quantity = 2` lacks complete meaning without knowing what unit is multiplied by two. For a 5-seat bundle, buying two bundles yields 10 seats; seat-based limits must examine converted seat counts, not bundle counts alone.

| Hypothetical Offer Type | Quantity Domain | Additional Checks |
|---|---|---|
| Non-transferable individual entitlement | Exactly 1 per person/course per policy | Existing entitlements, enrollment state, and beneficiary |
| Organization seats | 1..10 per line in retail profile | Beneficiary group, org total seats, and contract terms |
| Fixed 5-seat bundle | Integer bundles within offer domain | Seat conversion and aggregate cap within same business scope |
| Capacity-limited class | Integer within offer domain | Remaining spots, active holds, and concurrency contention |
| Permitted free offer | Per entitlement-type policy | Price 0 determined by server; never inferred from quantity 0 |

Limits may apply per line, cart, order, beneficiary, account, tenant, campaign, or time window. Document exact scope, statistics source, evaluation time, and which states consume quota. "At most 10 per person" must specify which verified account represents "person," whether pending orders count, and whether cancellations restore quota.

Do not validate lines individually while ignoring totals. Two lines for the same offer with quantities 6 and 6 are both under a line cap of 10 yet can exceed an offer cap of 10 in the cart. Key by canonical business group—such as offer + entitlement period + beneficiary scope—and sum quantities with overflow-checked arithmetic. Non-policy fields like display labels or client-supplied `lineId` must not split groups to evade limits.

Not all lines sharing an offer group the same way. Two different beneficiaries may have different eligibility; tiered pricing may calculate per organization or per user. Specifications must state grouping rules for pricing and grouping rules for limits. Both rules may use different keys, provided both rely on server-verified identities and relationships.

Endpoints for adding, updating, decrementing, removing, and resetting cart items must uphold the same invariants. If a decrement operation accepts `delta`, negative deltas must not accidentally increase quantity; if removing a line uses quantity 0, that is endpoint-specific deletion semantics, never turning 0 into valid input for purchase order creation. Validate the full cart after mutations and prior to checkout.

## 5. Money Representation, Numeric Bounds, and Rounding Rules

Monetary values must include currency and unit rules. Use integers in accepted minor units or exact decimals with defined scale/quantum. Do not assume all currencies or business domains have two decimal places. When integrating with providers, build explicit unit-mapping adapters and test both directions.

The example profile uses VND with quantum 1 as defined by application policy. Catalog prices, discount caps, and final amounts in examples follow that quantum. This is a choice for the learning scenario, not a complete specification of all currency or payment rules for VND.

When using integers, guard against overflow in `unitPrice × quantity`, summing lines, and bundle conversions. Never let integer overflow wrap into small or negative totals. When using `BigDecimal`, still bound precision, scale, length, and values; exact types do not eliminate resource exhaustion or absurd monetary amounts.

Per [Java BigDecimal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html), constructing from `double` retains the exact binary representation, which can differ from the intended decimal value. When inputs are decimal data, use exact decimal forms per contract. `compareTo` compares numeric value; `equals` also considers scale. Thus, monetary normalization and comparison rules must be specified separately.

Rounding requirements must state:

- Whether rounding applies at unit price, discount, line, total, or specific components.
- Target quantum/scale and rounding mode at each step.
- How order-level promotions allocate across lines when needed for reconciliation or refunds.
- How allocated parts maintain sum equality with the order total/discount.
- Remainder distribution and deterministic ordering rules so clients cannot pick orderings for extra gain.

For example, three lines of 1 monetary unit each at 50% off can yield different totals depending on whether rounding happens per line or at the total. A single sentence saying "use HALF_UP" never settles where rounding occurs. Specifications must choose the policy and sample outputs; all services must use the same policy version.

Monetary bounds must cover unit price, line, cart total, and provider transaction. For paid offers in the later Java example, max unit price is 1,000,000,000 and max single-line subtotal is 10,000,000,000. Higher values are rejected or routed to a separate specified flow; never silently shrink values to fit a data type.

## 6. Recomputing Prices and Promotions Through a Deterministic Pipeline

An illustrative model for a single-currency cart:

```text
gross_i = trusted_unit_price_i × validated_quantity_i
subtotal = sum(gross_i)

eligible_base = basis selected by promo policy from eligible lines
discount = value calculated per policy, with specified cap and rounding
fees_and_other_components = valid components per approved policy
payable = subtotal - discount + fees_and_other_components
```

Clarify formulas per offer type. Tiered pricing may apply to the entire quantity or marginal tiers; bundles may price per package; discounts may apply before or after other components. Do not let UI, pricing service, and payment adapter each pick their own interpretation.

Example: a seat offer has unit price 299,000, quantity 2. Campaign `LEARN10` discounts 10% on the subtotal of eligible seats up to a max of 50,000 per order. In this scenario, other fee components are 0 per test data:

```text
subtotal        = 299,000 × 2 = 598,000
raw_discount    = 598,000 × 0.10 = 59,800
capped_discount = min(59,800, 50,000) = 50,000
payable         = 598,000 - 50,000 = 548,000
```

Unit prices and policies are fetched by the server. A client changing `total` to 1 or sending a larger `discountAmount` does not alter valid results; in the example schema, those fields are rejected. A 100% discount is valid only when permitted by server policy, never because payable computed negative and got clamped to 0.

Promotions must have an owner, scope, validity window, eligible audience, offer types, usage count limits, caps, and stacking rules. For example, single-use vouchers need stateful reservation/consumption; checking availability at quote time is insufficient to guarantee availability at checkout. Whether cancelling or expiring a hold restores usage is a documented decision.

Define strictly `0 <= discount <= eligible_base` for normal discount profiles, along with payable bounds by transaction type. Credits, subsidies, or refunds may follow separate models; never mix an arbitrary negative line into a purchase cart to create a balance. If policy produces an out-of-range result, halt transaction creation and log a configuration error rather than silently fixing it.

For order-level promotions, per-account or per-organization usage limits must not reset whenever the client splits lines. If a campaign limits per order and allows multiple orders, that is the real policy; if the goal is a per-person daily limit, specify and enforce it at that exact scope. Rate limits aid abuse defense but do not replace business quota ledgers.

## 7. Quotes Must Bind to Version, Subject, and Timestamp

A quote should contain or reference a server-managed snapshot: buyer subject, tenant, offers and beneficiaries, normalized quantities, currency, price components, promotion, policy version, creation timestamp, expiration, state, and price-lock terms. Quote IDs must contain no payment secrets and be readable/usable only by authorized subjects.

Example policy: quotes expire in 10 minutes; prices are locked during that window provided eligibility and quota conditions still hold at checkout. Changing quantities, beneficiary groups, or promo codes creates a new quote version. Clients must confirm the corresponding amount before order creation. This is the example's choice; other systems may recompute fully at checkout, but must notify and request re-confirmation when price terms change.

A time-valid quote does not automatically hold class seats or voucher uses. If reservation is needed, create a separate hold object with scope and expiration linked to quote/order. If policy does not hold capacity, responses must state so accurately and checkout must handle sold-out conditions.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> QUOTED: Server computes and stores snapshot
    QUOTED --> QUOTED: Create new version on change
    QUOTED --> EXPIRED: Expires before checkout
    QUOTED --> ORDERED: Validate conditions and controlled checkout
    ORDERED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAID: Verify transaction matches expectations
    PAID --> FULFILLED: Grant exact entitlements and quantities
```

The diagram shows only the primary path. Failures, cancellations, undetermined outcomes, and refunds need separate states/flows. Prices bound to an order must not change when payment callbacks return merely because the current catalog updated; payment reconciliation relies on the order's locked expectations and adjustment contracts.

Signed quotes must sign the right set of fields, version, and usage context; do not sign only `total` and let clients swap offers or recipients. With server-stored snapshots, still check permissions, version, and state at transition time. Signatures do not by themselves prevent replay, double-submit, or cross-account quote use.

## 8. Safely Locking Quantities and Promotions Under Concurrency

Two requests both passing a "one spot left" check can both create orders. Two quote checkouts both seeing an unused voucher can both apply the discount. Checking first and updating later via separate operations fails to hold limits under concurrent requests.

Requirements must identify the point where limits are reserved or consumed and the mechanism ensuring it at that point. Within a single database, transactions, conditional updates, locks, or appropriate constraints can be used. What must pass acceptance is the final invariant and competing-request states, not merely seeing a `transaction` keyword in code.

Example for a fixed-capacity class:

```text
confirmed_seats + active_reserved_seats <= class_capacity

Each seat is counted in exactly one group at a time.
Converting reservation to confirmed does not double-count the same seat.
Expired or cancelled reservations release under controlled rules.
```

Single-use voucher limits need the same property: consumed uses plus valid active holds must not exceed the limit within policy scope. Never lock solely by browser session; multiple sessions, devices, workers, and instances must obey the same constraint at the authoritative source.

If quota, inventory, and orders live in different systems, a local transaction does not make them jointly atomic. Use reservation/commit/compensation protocols or equivalent designs with intermediate states and reconciliation. Never issue seats exceeding approved counts merely because payment succeeded in an earlier step.

Idempotency handles double-clicks and retries but does not replace business limits. Same key and same content must return the same business outcome per contract; same key with different payload must be detected. Keys should be scoped by subject/tenant and operation, linked to quote version or order, durably persisted, and retained long enough for realistic retry windows.

Two different idempotency keys can still compete for the same seat or voucher. Thus both identifier deduplication and shared limit update controls are needed. If a quote may convert into at most one order in this profile, that state/relationship must also hold when two submits use two different keys.

Timeouts after commit require querying or reconciling order/payment by stable identifiers. Never default to creating a new order, dropping reservations, or returning vouchers merely because the client saw no response. Every expiration mechanism must handle late outcomes so resources belonging to valid transactions are not freed.

## 9. Binding Locked Prices and Quantities to Payment and Fulfillment

Server-computed prices protect only up to order creation. If payment verification trusts `success=true` from a return URL or checks only that any payment succeeded, an abuser can pay for a cheap order and claim entitlements of an expensive one.

[OWASP Third Party Payment Gateway Integration Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html) recommends computing totals on the backend, verifying payment outcomes server-side, and matching amount, currency, and order ID. For the example platform, payment additionally binds to the exact merchant/account/provider and locked order snapshot.

Conditions for recording valid payment must include:

- Provider channel/outcome authenticity verified per integration contract; browser redirect parameters assist navigation only and create no proof of payment.
- Transaction identifier belongs to the exact payment intent/order, exact merchant account, and cannot be reassigned to another order contrary to contract.
- Currency and monetary units convert accurately. Amount must exactly match expectations in a single-payment profile; never treat slight underpayment as acceptable due to floating-point error.
- Provider status reaches the step meeting business conditions, such as captured funds per contract. `created`, `pending`, or an unmet authorization is not equivalent to completed payment.
- Order update, event emission, and entitlement-granting workflows deduplicate by durable identifier, even on redelivered callbacks.

Validly signed payloads still require semantic validation. A provider may send an authentic event belonging to another order, another currency, or a non-fulfillable status. For partial payments or multiple captures, use an accumulation ledger and dedicated conditions; do not fold them into a single-payment profile by checking `paidAmount >= expected` without handling remainders and fund sources.

Entitlements or seats granted must come from locked order lines, not from a client-supplied quantity in a redirect/callback. When fulfillment receives an event, it checks the order and appropriate state rather than multiplying seats by an arbitrary field in the message. If converting bundles to seats, use the exact rule version saved with the order.

A quote expiring for new transactions does not mean every late payment notification is invalid. Reconcile actual payment and decide to fulfill, refund, or route to exception handling based on current state. Never grant entitlements twice due to out-of-order events, and never ignore actually received funds merely because a webhook arrived after a timeout screen.

## 10. Separating Purchase, Line Removal, Free Offers, and Refunds

Negative prices or negative quantities in a shopping cart often create unauthorized balance credits or deductions. Refund workflows need their own objects, permissions, and ledger. Never use a product line with `quantity = -1` to represent a refund inside a purchase API and expect purchase rules to protect the whole domain.

| Operation | Amount/Quantity Source | Specific Conditions |
|---|---|---|
| Create purchase order | Server prices and policy, valid quantity | Purchase permission, active offer, limits, and checkout conditions |
| Remove cart line | Line ID belonging to user's cart | Must not directly affect payment ledger |
| Free / sponsored | Approved free or subsidy policy | Eligibility evidence; still enforce permissions and quantity limits |
| Cancel before payment | Current order/payment/reservation | Handle races with late payment and release exactly once |
| Post-payment refund | Captured amounts and refund policy | Never exceed remaining refundable amount, authorized and reconciled |
| Manual adjustment | Authorized admin API/workflow | Reason, scope, approval if policy requires, and audit |

For an order in the same currency, a refund invariant can state that total completed refunds plus amounts currently held for refund do not exceed eligible captured funds. The two groups must be disjoint so the same amount is not counted twice. Concurrent refund requests must enforce this invariant at the decision or limit-hold point, rather than checking only in an admin UI.

For partial quantity refunds, specify which units are refunded, which entitlements are revoked, and how order-level discounts were allocated. Never refund at new catalog unit prices when the old order price differed, unless an explicit adjustment policy exists. Sum of allocated parts must reconcile with locked amounts; rounding must not create extra money or entitlements across many small refunds.

Transactions with payable 0 may be valid for free courses or full discounts. Allow only when the server determines the exact transaction type and conditions; never create a fake payment to set `PAID`. Use a status like settled via promo/free per business model, with separate evidence.

Price override permissions must stay separate from regular buyer APIs. Staff authorized to edit the catalog are not automatically authorized to refund or grant free access. Each admin permission needs tenant/product scope, limits, change history, and traceability. Never bind public requests directly to entities containing `adminPrice`, `discountApproved`, or `paid` fields.

## 11. Java Example for a Calculation with Explicit Data Domains

The Java snippet below illustrates the calculation for **one LEARN10-eligible line** in the paid profile: quantity 1..10, VND at quantum 1, 10% discount capped at 50,000, rounding discount once at quantum 1 using `HALF_UP`. Input price must be fetched from a catalog already verified for permissions, state, currency, precision, and storage bounds; the function does not load catalogs or check eligibility for the system.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class ExamplePricing {
    private static final BigDecimal MAX_UNIT_PRICE =
            new BigDecimal("1000000000");
    private static final BigDecimal MAX_LINE_SUBTOTAL =
            new BigDecimal("10000000000");
    private static final BigDecimal RATE = new BigDecimal("0.10");
    private static final BigDecimal DISCOUNT_CAP = new BigDecimal("50000");

    public record Amounts(
            BigDecimal subtotal,
            BigDecimal discount,
            BigDecimal payable) {}

    // Adapter invokes only with raw JSON number token.
    // JSON strings, booleans, null, and duplicate fields are blocked at parser/schema.
    public static int parseQuantityToken(String rawNumericToken) {
        if (rawNumericToken == null
                || rawNumericToken.length() > 2
                || !rawNumericToken.matches("[1-9][0-9]?")) {
            throw new IllegalArgumentException("INVALID_QUANTITY_FORMAT");
        }
        int quantity = Integer.parseInt(rawNumericToken);
        if (quantity > 10) {
            throw new IllegalArgumentException("QUANTITY_OUT_OF_RANGE");
        }
        return quantity;
    }

    public static Amounts quoteEligibleLine(
            BigDecimal trustedCatalogPrice, int quantity) {
        if (quantity < 1 || quantity > 10) {
            throw new IllegalArgumentException("QUANTITY_OUT_OF_RANGE");
        }
        if (trustedCatalogPrice == null
                || trustedCatalogPrice.signum() <= 0
                || trustedCatalogPrice.compareTo(MAX_UNIT_PRICE) > 0) {
            throw new IllegalArgumentException("INVALID_CATALOG_PRICE");
        }

        // Catalog already bounded precision/scale prior to this step.
        BigDecimal unitPrice = trustedCatalogPrice.setScale(
                0, RoundingMode.UNNECESSARY);
        BigDecimal subtotal = unitPrice.multiply(
                BigDecimal.valueOf(quantity));
        if (subtotal.compareTo(MAX_LINE_SUBTOTAL) > 0) {
            throw new IllegalArgumentException("LINE_AMOUNT_LIMIT");
        }

        BigDecimal discount = subtotal.multiply(RATE)
                .min(DISCOUNT_CAP)
                .setScale(0, RoundingMode.HALF_UP);
        if (discount.signum() < 0 || discount.compareTo(subtotal) > 0) {
            throw new IllegalStateException("INVALID_DISCOUNT_RESULT");
        }
        BigDecimal payable = subtotal.subtract(discount)
                .setScale(0, RoundingMode.UNNECESSARY);
        if (payable.signum() <= 0) {
            throw new IllegalStateException("INVALID_PAID_OFFER_TOTAL");
        }
        return new Amounts(subtotal, discount, payable);
    }
}
```

With price `new BigDecimal("299000")` and quantity 2, the output is subtotal 598,000, discount 50,000, payable 548,000. For a quantity token `2.0`, the profile's adapter must reject it before casting to `int`. If it receives an object already coerced by the framework into `2`, the token parser cannot recover the input representation to validate it.

A fractional price violating the quantum causes `setScale(..., UNNECESSARY)` to fail; in a real system, classify that as a catalog data/configuration error rather than silently changing it to price 0 or a user-facing password error. Service boundaries must translate exceptions into stable responses without leaking stack traces or full internal data.

The function above does not sum multiple lines and does not implement order-level discounts. Do not call it per line and apply the 50,000 cap multiple times if real policy specifies an order-wide cap. The overall program must group by proper scope, calculate and allocate discounts once per policy, validate totals, and save the snapshot. Reservations, transactions, idempotency, and payment verification remain necessary in the checkout flow.

## 12. Error Responses, Audit, and Handling Missing Pricing Data

Errors must help clients fix requests without creating channels to leak contract prices or other tenants' data. Example public codes per API contract might be `INVALID_QUANTITY`, `OFFER_NOT_AVAILABLE`, `QUOTE_EXPIRED`, `QUOTE_VERSION_CONFLICT`, or `CHECKOUT_TEMPORARILY_UNAVAILABLE`. Do not return the entire internal price list when a user attempts an offer they are not permitted to view.

Never silently alter quantity or total and create a payment at an unconfirmed price. When recomputation is required due to quote expiration or changed terms, return a new quote and require confirmation per defined flow. If a request is rejected by validation, leave behind no reservations, consumed voucher uses, or issued entitlements as leftover side effects.

When catalog, promotion, or quota services are unavailable, do not fall back to client prices or default to price 0. Still-valid quotes/snapshots may be used if policy permits and verifiable conditions hold; otherwise, pause checkout temporarily. Unverifiable data sources must be kept distinct from genuinely free offers.

Audit should link quote, order, payment, fulfillment, and refunds via controlled identifiers. Record price-list/promotion versions, check outcomes, state changes, actor IDs, and override reasons. Key milestones include pricing config changes, quota holds/consumption, order checkout, payment verification, entitlement issuance, and refunds.

Do not log provider credentials, cookies, tokens, card data, or full callback bodies by default. Contract pricing data and buyer IDs also need appropriate access controls and retention. Metrics should use bounded-cardinality labels; request IDs or order IDs belong in managed traces/logs rather than creating millions of metric labels.

Useful alerts include amount/currency mismatches against expectations, negative or out-of-range totals, repeated attempts to alter price fields, fulfillment lacking valid payment/free basis, and granted entitlements exceeding order quantities. Alert labels alone do not prove fraud; reconcile configuration errors, adapter bugs, and user behavior alike.

## 13. Linking Risks to Verifiable Requirements

The following risk set can be used for the learning platform model:

| ID | Risk |
|---|---|
| R-PQ-01 | Client alters price, currency, or total to underpay or swap products |
| R-PQ-02 | Out-of-range quantity, wrong unit, or splitting lines/orders to bypass limits |
| R-PQ-03 | Rounding, coercion, precision, or overflow skews monetary amounts |
| R-PQ-04 | Stale quote, wrong subject, or wrong version used at checkout |
| R-PQ-05 | Concurrent requests over-consume spots, vouchers, or create duplicate orders |
| R-PQ-06 | Payment/callback not properly bound to order leads to wrong or duplicate fulfillment |
| R-PQ-07 | Refund/override creates funds or entitlements beyond approved scope |
| R-PQ-08 | Pricing source errors or missing audit leave invalid transactions undetected |

| ID | Illustrative Requirement | Risk | Acceptance Evidence |
|---|---|---|---|
| PQ-01 | Quote API accepts only schema fields; prices and totals computed server-side from authoritative sources | R-PQ-01 | Send price/total/paid fields directly and observe zero side effects |
| PQ-02 | Quantity matches profile token type, 1..10 per line; duplicate fields and coercion blocked | R-PQ-02, R-PQ-03 | Numeric boundary suite and parser/schema tests |
| PQ-03 | Cart max 20 lines pre-normalization and 100 units; offer/tenant limits evaluated on business scope after grouping | R-PQ-02 | Split-line tests, varying lineIds, and multiple requests |
| PQ-04 | All calculations use exact representations with documented caps, rounding, and versions | R-PQ-03 | Reference outputs and overflow/scale tests |
| PQ-05 | Promotions checked for eligibility, window, scope, cap, and use count at consumption point | R-PQ-01, R-PQ-05 | Wrong-scope code tests and racing for the last voucher |
| PQ-06 | Quote binds to subject, tenant, normalized data, and version; profile TTL is 10 minutes | R-PQ-04 | Wrong-subject quote, expired quote, and modified version tests |
| PQ-07 | Changing quantity/beneficiary/promo does not retain old quote version to check out different data | R-PQ-01, R-PQ-04 | Replay quote after cart change; inspect order snapshot |
| PQ-08 | Checkout preserves capacity/quota invariants under concurrent requests; idempotency does not replace limit locks | R-PQ-05 | Count reservations/confirmed seats and order count |
| PQ-09 | Payment meets business eligibility with exact amount/currency/order and merchant prior to granting entitlements | R-PQ-06 | Spoofed callback, payment from other order, and underpayment |
| PQ-10 | Fulfillment uses locked order quantities with durable deduplication | R-PQ-06 | Duplicate/out-of-order callbacks; count granted entitlements |
| PQ-11 | Free/refund/override use dedicated flows and permissions; never express refunds via negative purchase quantities | R-PQ-07 | Negative purchase, unauthorized free offers, and admin permissions |
| PQ-12 | Completed and held refunds do not exceed refundable portion; concurrent updates controlled | R-PQ-07 | Two concurrent refunds and ledger reconciliation |
| PQ-13 | When pricing sources fail conditions, never use client price or default to 0 at checkout | R-PQ-08 | Fault-inject catalog/promotion/quota and inspect orders |
| PQ-14 | Audit links price version, order, and side effects; omits credentials/unnecessary payment data | R-PQ-08 | Sample records and end-to-end transaction reconciliation |

A detailed specification for quantity control can be written as follows. This is a requirement document template, not a framework configuration:

```yaml
id: PQ-08
scope: limited-capacity-class-checkout
risk_refs: [R-PQ-02, R-PQ-05]
preconditions:
  - buyer_and_beneficiary_scope_authorized
  - quote_and_policy_version_valid_for_checkout
  - quantity_valid_for_offer_unit_and_aggregate_limits
required_behavior:
  - reserve_or_consume_capacity_at_an_authoritative_controlled_update
  - keep_confirmed_plus_active_reserved_within_class_capacity
  - do_not_count_one_seat_in_both_groups
  - bind_reservation_to_the_correct_quote_or_order_and_tenant
  - prevent_multiple_orders_from_one_single_use_quote
  - reconcile_unknown_results_before_releasing_or_recreating_work
acceptance:
  - with_one_remaining_seat_and_twenty_simultaneous_distinct_attempts
    at_most_one_attempt_gets_a_new_valid_one_seat_reservation
  - rejected_attempts_create_no_payment_or_fulfillment_side_effects
  - retry_with_the_same_idempotency_context_does_not_consume_again
verification:
  - observe_authoritative_capacity_and_reservation_records
  - include_multiple_instances_and_independent_sessions
  - inject_timeout_after_the_reservation_commit
owner: commerce_domain_team
```

In real requirement documents, the "20 attempts" fixture must define synchronization points, instance count, shared class/scope, reservation expiration time, and initial state. Outcomes must be proven at the authoritative source, not solely by counting successful responses on the client.

## 14. Test Matrix from Data to Side Effects

Testing must cover every point capable of modifying cart, quote, order, payment, or granted entitlements. Use permitted accounts and provider sandboxes. The cases below represent a requirement verification plan, not claims of completed test runs in this lesson.

| Case | Data or Operation | Outcome to Prove |
|---|---|---|
| T01 — Client prices | Add unitPrice, total, discountAmount, or paid to quote creation | Rejected per schema; creates no order or entitlement |
| T02 — Quantity bounds | 0, -1, 1, 10, 11 for profile line 1..10 | Exact domain enforcement without silent clamping |
| T03 — Quantity types | Numeric string, null, boolean, array, 2.0, 2e0 | No coercion or loss of token representation before validation |
| T04 — Duplicate params | Duplicate JSON keys or repeated query/form parameters | Consistent interpretation across all layers |
| T05 — Size limits | Oversized token, oversized body, over 20 lines | Blocked before expensive computation/reservation |
| T06 — Selling units | Buy bundles, seats, and individual entitlements with same quantity | Applies correct conversion and per-type policy |
| T07 — Line splitting | Two 6+6 lines sharing limit scope 10, different lineIds | Cannot bypass limit via line splitting |
| T08 — Cart total | Multiple individually valid offers exceeding 100 total units | Blocked per specified aggregate limit |
| T09 — Wrong subject | Offer/beneficiary group/quote of another tenant | Cannot read private prices or check out/grant unauthorized access |
| T10 — Currency/units | Swap currency code or send amount in wrong provider unit | No bad comparisons or mismatched payment expectations |
| T11 — Precision/overflow | Huge price, many digits, invalid scale | No wraparound, silent rounding, or resource exhaustion |
| T12 — Reference numeric case | Price 299,000, quantity 2, example LEARN10 | Subtotal 598,000, discount 50,000, payable 548,000 |
| T13 — Rounding/allocation | Small numbers near half-quantum, multiple lines, partial refund | Policy-compliant results; allocation sum conserves money |
| T14 — Promotions | Expired, wrong user, wrong offer, cap, disallowed stacking | Does not apply offer merely because code exists |
| T15 — Quote changed | Edit quantity/beneficiary/promotion after receiving quote | Old version cannot check out new data |
| T16 — Quote expired | Checkout before/after exact 10-minute boundary per clock policy | Time-accurate behavior; re-quote does not auto-create payment |
| T17 — Last spot | 20 requests across multiple instances competing for one spot | Never exceeds capacity; proper states for losing requests |
| T18 — Last voucher | Multiple requests competing for one redemption | Never consumes beyond limit scope |
| T19 — Double-submit | Same quote with same and different idempotency keys | Never creates duplicate orders or repeated consumption |
| T20 — Post-commit timeout | Response lost after order/reservation creation | Reconciles same ID; does not wrongly release or recreate |
| T21 — Spoofed redirect | Browser sends success=true or larger quantity | Does not mark PAID or grant entitlements from redirect data |
| T22 — Different payment | Valid payment but wrong order, merchant, amount, or currency | Grants no entitlements; enters appropriate reconciliation state |
| T23 — Duplicate/late webhook | Duplicate, out-of-order callbacks, or arriving after quote expiry | No duplicate fulfillment; actual funds reconciled properly |
| T24 — Unauthorized free | Client creates payable 0 or quantity 0 | Does not become free order without corresponding policy |
| T25 — Concurrent refunds | Two refunds competing for remaining refundable portion | Never exceeds valid remaining funds/entitlements per ledger |
| T26 — Override | Regular user sends admin field or calls adjustment API | Price unchanged; admin permissions verified and audited |
| T27 — Pricing source fault | Catalog/promotion/quota timeout or out-of-range data | No fallback to client price or 0 |
| T28 — Fulfillment | Message carries quantity differing from order snapshot or replayed | Grants exact entitlements/quantities from locked source only |

Beyond specific cases, property-based generation can verify: rejected inputs produce no side effects; each order has uniform currency per profile; sum of allocations equals locked total; fulfillment never exceeds order entitlements/seats; refunds never exceed refundable remainder. Without promotions or tiered pricing, `subtotal = unitPrice × quantity` can be checked across the valid domain.

Do not assume payable always increases monotonically with quantity: tiered pricing or threshold promotions can create different rules. Use monotonicity properties only when committed by policy. Similarly, reordering lines yields the same result only if cart allocation and grouping rules are order-independent.

End-to-end evidence should connect sanitized input requests, quote/order snapshots, policy versions, reservation/voucher records, expected vs. actual payments, granted entitlements, and refund ledgers. Under concurrency tests, observe final outcomes and relevant intermediate states at authoritative sources. Checking HTTP status codes or UI display alone will miss many violations.

## 15. Maintaining Policy Across the Development Lifecycle

During requirements, business owners define selling units, quantity domains, free conditions, discounts, price locking, and refunds. Security translates abuse possibilities into invariants and abuse cases; engineering identifies enforcement points and evidence. Each rule needs an owner and version to explain why a transaction was priced that way.

In design and implementation, connect boundary validation to pricing, reservation, order, payment, and fulfillment. Constraining data in one place does not exempt checking permissions and state where side effects occur. Use a single policy definition or clear sharing/versioning mechanism so services do not compute different totals.

When changing products, adding currencies/providers, changing rounding, adding multi-seat bundles, launching promotions, or changing limit scopes, update reference examples and acceptance criteria accordingly. Even staff-configured catalog/promotion data must be validated for domain, edit permissions, and validity; internal data can be wrong due to operational mistakes or compromised accounts.

Signs of insufficient specification include "price must be positive" without naming the price source; "max quantity 10" without stating unit and scope; "backend calculates total" without stating version and rounding; "payment succeeded" without matching amount/currency/order; or "use idempotency" without protecting shared quotas. Each sentence needs conditions, scope, state, and evidence added.

Price and quantity validation achieves its goal when every transaction-creating path upholds the same rules: right subject, right product and unit, right pricing terms, right permitted quantity, and right reconciled side effects. Those rules must continue to hold under direct requests, stale data, retries, concurrency, and integration failures.
