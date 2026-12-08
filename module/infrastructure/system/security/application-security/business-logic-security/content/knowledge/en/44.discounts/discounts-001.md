# Discount eligibility — Protecting discount eligibility conditions

## 1. Discount eligibility is a business rule

The fact that a discount code exists and is not expired does not mean every user is allowed to apply that code. The system must also determine whether the buyer, order contents, and time of execution satisfy the policy.

**Discount eligibility** is the decision of whether a principal is entitled to a specific promotion for a specific order, in a specific business context. This decision must be enforced on the server, at the place where a cart is turned into a commitment such as a confirmed order or a promotion hold.

In business logic security, a request can be completely valid in structure, sent by a signed-in account, and still violate the discount policy. For example:

- A long-standing account directly submits a code intended only for first-time buyers.
- A buyer retains an eligibility check result and then changes the address to an unsupported region.
- A cart has one product belonging to the campaign, yet the server discounts all products.
- Two concurrent requests both consume a customer's final promotional use.
- A user applies another account's personal coupon to their own order.

The goal of this lesson is to turn promotional conditions into verifiable rules, identify authoritative data sources, and place the decision in the proper transaction. The content focuses on **discount entitlement**; pricing formulas only appear when needed to prove that the system does not apply a promotion beyond its permitted scope.

## 2. Distinguishing eligibility, amount, and usage rights

The following three questions are closely related but do not replace one another:

| Question | Example | Common mistake |
| --- | --- | --- |
| Is it eligible? | Customer belongs to the invited group, cart meets the threshold, code is still valid | Only checking whether the code exists |
| Which items are discounted and by how much? | 10% off eligible line items, up to 100,000 VND | Discounting excluded items as well |
| Can the entitlement be held or consumed right now? | Campaign still has budget and customer still has remaining uses | Using a previous check result to bypass concurrent updates |

An eligibility decision does not by itself create a permanent right to use. The result returned when a user views their cart is usually only a **provisional quote**. When confirming the order, the server must re-evaluate and hold or consume the entitlement according to policy.

Similarly, knowing a coupon code does not mean owning the right to use that coupon. For individually issued promotions, the server must verify the relationship between the coupon, the recipient account, and the order owner.

## 3. Turning policy into invariants

Consider the illustrative campaign `WELCOME10` with clearly defined rules as follows. These figures are an example policy, not defaults for every system.

| Component | Illustrative policy |
| --- | --- |
| Target audience | Signed-in and verified account; promotion is issued individually to that account |
| First-time buyer | Never had an order reach `PAID` status; a subsequent refund does not restore new-customer eligibility |
| Scope | Order belongs to the same store and tenant as the campaign; shipped to Vietnam |
| Time window | `startsAt <= now < endsAt`, using server time |
| Eligible items | Products allowed by the campaign; excludes gift cards and out-of-scope line items |
| Threshold | Total of eligible lines after item-level promotions, before order-level promotions, excluding tax and shipping, at least 500,000 VND |
| Discount amount | 10% of the eligible base, capped at 100,000 VND, not exceeding the eligible base |
| Combining | Cannot be combined with other order-level promotions; item-level promotions remain allowed per the threshold definition above |
| Usage limit | At most one active held or consumed entitlement per account in the campaign |
| Cancellation and refund | Cancelling before payment releases the hold; after payment, a refund does not grant the use back |

From the policy table, we can write the invariant:

```text
Confirmed order with WELCOME10
  => actor is authorized to act on the order
  AND order owner is the promotion recipient
  AND campaign is active and in scope
  AND order owner has never reached PAID
  AND current cart meets the threshold based on the defined monetary basis
  AND no conflicting order-level promotion is present
  AND entitlement is successfully held or consumed within the transaction
  AND discount amount is allocated only to eligible lines
```

For usage rights, the invariant is more important than a display counter:

```text
Active HELD entitlements + CONSUMED entitlements for the same account/campaign <= 1
```

A held entitlement must not become a consumed entitlement after it has expired. When confirming payment, the system must atomically check the state and expiration of the hold.

If the campaign has a global budget or total usage limit, those limits also require their own invariants and corresponding resource reservation mechanisms. Satisfying the per-account limit does not prove that global budget remains.

### 3.1. Precisely defining "new customer"

"New customer" could mean a newly registered account, never having completed a successful payment, never having received a delivery, or never having used a group of promotions. These definitions yield different results.

For the example policy, a monotonic marker such as `firstPaidAt` is needed: once an account has had an order reach `PAID`, a refund does not erase that history. Counting orders *currently in* `PAID` status will be wrong if they later transition to `REFUNDED`.

Account-based limits also only protect at the account level. If the business wants to limit by person, household, or payment method, a separate identity model and policy are required. Two different accounts must not be treated as conclusive proof of two different people; nor should a shared IP address be used as conclusive proof of the same person.

### 3.2. Precisely defining the monetary basis

Suppose a cart contains:

| Line item | Amount after item-level promotions | Counted toward WELCOME10? |
| --- | ---: | --- |
| Product A | 300,000 VND | Yes |
| Gift card | 300,000 VND | No |
| Shipping fee | 30,000 VND | No |

The total the customer has to pay before the coupon may be 630,000 VND, but the basis for checking the threshold is only 300,000 VND. This order does not meet the 500,000 VND threshold.

The server must use the exact same monetary basis definition when evaluating eligibility and calculating the discount. If the two steps use two different ways of filtering line items, an order can pass the threshold via excluded items or receive a discount on an unpermitted portion.

## 4. Trust boundaries and object-level authorization

The client can supply intent such as the promotion code to use, desired purchase quantity, or selected shipping address. The client has no authority to assert conclusions such as `isFirstOrder`, `eligible`, `discountAmount`, or `remainingUses`.

| Data | Source used for decision | What must be verified |
| --- | --- | --- |
| Actor identity | Server-side authentication context | Valid session; action is permitted |
| Order owner and tenant | Order record loaded by the server | Actor has authorization on the exact object |
| Coupon recipient | Server-side entitlement grant record or target audience list | Matches the subject required by policy |
| Payment history | Business data with an appropriate consistency mechanism | Do not infer from client flags or a stale cache |
| Prices and item scope | Pricing engine, catalog, and campaign configuration | Correct store, currency, price version, and line items |
| Destination | Loaded and validated order address | Authorized to select the address; region covered by campaign |
| Timestamp | Server-side clock | Consistent time convention and start/end boundaries |
| Remaining uses and budget | Entitlement ledger or atomically updated counter | Includes held entitlements per policy |

Address and quantity can still originate from the user. The difference is that the server stores, authorizes, validates, and uses their current versions in the decision. "Server-loaded data" does not mean every value in it is trustworthy without validation.

### Example confirmation request

```http
POST /orders/order-123/confirm
Idempotency-Key: checkout-attempt-456
Content-Type: application/json

{
  "promotionCode": "WELCOME10",
  "expectedOrderVersion": 12
}
```

The server obtains the actor from the authenticated session, loads `order-123`, checks authorization on the order, and only then evaluates the promotion. Do not use a `customerId` sent by the client to select the beneficiary account. If the API allows sending a discount amount field, the server must reject or ignore that field according to the API contract and recalculate it itself.

Authentication is a necessary condition for this example, but not sufficient. Account A must not confirm B's order merely by guessing an order ID or possessing a valid discount code. In a delegation model, staff or corporate accounts may act on behalf of a buyer; the policy must clearly state the actor's permissions and which subject the promotion belongs to.

## 5. Separating quotes from promotion commitment

A useful processing flow consists of two phases:

1. **Preview:** evaluates eligibility on the current cart and returns a quote. This phase does not guarantee uses remain when the customer confirms, unless the system creates a real hold.
2. **Commitment:** re-reads authoritative data, checks eligibility, and holds or consumes the entitlement within the confirmation transaction.

```mermaid
sequenceDiagram
    participant U as Buyer
    participant A as Checkout API
    participant D as Database
    U->>A: Preview price with promotion code
    A->>D: Read order, campaign, history
    A-->>U: Provisional quote + order version
    U->>A: Confirm order + version + idempotency key
    A->>D: Begin transaction; lock relevant data
    A->>D: Check authorization, eligibility, and hold use
    A->>D: Persist final price, policy version, order, and result
    A->>D: Commit
    A-->>U: Confirmation result from committed data
```

If there are changes affecting price or eligibility, the API should return a new quote for the customer to confirm per the product contract. Never silently charge a higher amount than the quote the customer accepted.

### 5.1. Changes that must invalidate a previous result

- Adding, removing, or changing product quantities.
- Changing product variant, seller, store, or tenant.
- Changing shipping address, destination country, or shipping method if the policy depends on them.
- Adding another promotion or changing reward points used.
- Changes in price, currency, campaign status, or customer segment.
- Another paid order occurring that causes the buyer to lose new-customer status.
- A hold expiring, remaining uses changing, or the campaign running out of budget.

The order version detects cart changes, but does not detect every change external to the order. Campaign version, customer history, and hold status must also be verified at commitment time.

### 5.2. What does a signed quote token protect?

A signed token can protect quote contents from tampering. If used, the token must be bound to the order owner, tenant, order, order version, currency, campaign version, and expiration timestamp.

A signature does not prove that current eligibility still holds. A token does not by itself prevent a customer from having used the promotion on another order, does not reserve budget, and does not prevent replay. The server must still check current state or validate an active hold referenced by the token.

## 6. Java example: eligibility decision on normalized data

The example below expresses the pure decision logic, using `record` types available in Java 17. It assumes the application layer has already verified order authorization and built a snapshot from server-side data. This is not a DTO received directly from HTTP.

`eligibleBaseAfterItemDiscounts` is the amount after item-level promotions for permitted line items, excluding tax and shipping. The example only handles VND with rounding to whole dong using `HALF_UP`; multi-currency systems require separate currency unit and rounding rules.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.Objects;

public final class WelcomeEligibility {
    private static final BigDecimal MIN_BASE = new BigDecimal("500000");
    private static final BigDecimal RATE = new BigDecimal("0.10");
    private static final BigDecimal MAX_DISCOUNT = new BigDecimal("100000");

    public enum Reason {
        ELIGIBLE,
        INVALID_CONTEXT,
        OUT_OF_SCOPE,
        UNAVAILABLE,
        CUSTOMER_NOT_VERIFIED,
        NOT_ASSIGNED,
        NOT_FIRST_PURCHASE,
        DESTINATION_NOT_SUPPORTED,
        BELOW_MINIMUM,
        CONFLICTING_PROMOTION
    }

    public record Context(
        String customerId,
        String orderTenantId,
        String orderStoreId,
        boolean customerVerified,
        boolean assignedToCustomer,
        boolean everPaid,
        String destinationCountry,
        String currency,
        BigDecimal eligibleBaseAfterItemDiscounts,
        boolean hasOtherOrderPromotion
    ) {}

    public record Campaign(
        String id,
        long version,
        String tenantId,
        String storeId,
        boolean active,
        Instant startsAt,
        Instant endsAt
    ) {}

    public record Decision(Reason reason, BigDecimal discount) {
        public boolean eligible() {
            return reason == Reason.ELIGIBLE;
        }
    }

    public static Decision evaluate(
        Context context, Campaign campaign, Instant now
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(campaign);
        Objects.requireNonNull(now);
        Objects.requireNonNull(campaign.startsAt());
        Objects.requireNonNull(campaign.endsAt());

        if (!campaign.startsAt().isBefore(campaign.endsAt())) {
            throw new IllegalArgumentException("Invalid campaign interval");
        }

        BigDecimal base = context.eligibleBaseAfterItemDiscounts();
        if (context.customerId() == null
                || context.customerId().isBlank()
                || context.orderTenantId() == null
                || context.orderStoreId() == null
                || base == null
                || base.signum() < 0) {
            return reject(Reason.INVALID_CONTEXT);
        }

        if (!context.orderTenantId().equals(campaign.tenantId())
                || !context.orderStoreId().equals(campaign.storeId())
                || !"VND".equals(context.currency())) {
            return reject(Reason.OUT_OF_SCOPE);
        }

        if (!campaign.active()
                || now.isBefore(campaign.startsAt())
                || !now.isBefore(campaign.endsAt())) {
            return reject(Reason.UNAVAILABLE);
        }
        if (!context.customerVerified()) {
            return reject(Reason.CUSTOMER_NOT_VERIFIED);
        }
        if (!context.assignedToCustomer()) {
            return reject(Reason.NOT_ASSIGNED);
        }
        if (context.everPaid()) {
            return reject(Reason.NOT_FIRST_PURCHASE);
        }
        if (!"VN".equals(context.destinationCountry())) {
            return reject(Reason.DESTINATION_NOT_SUPPORTED);
        }
        if (base.compareTo(MIN_BASE) < 0) {
            return reject(Reason.BELOW_MINIMUM);
        }
        if (context.hasOtherOrderPromotion()) {
            return reject(Reason.CONFLICTING_PROMOTION);
        }

        BigDecimal discount = base.multiply(RATE)
            .min(MAX_DISCOUNT)
            .min(base)
            .setScale(0, RoundingMode.HALF_UP);

        return new Decision(Reason.ELIGIBLE, discount);
    }

    private static Decision reject(Reason reason) {
        return new Decision(reason, BigDecimal.ZERO);
    }
}
```

With an eligible base of 500,000 VND, the decision returns a discount of 50,000 VND. With a base of 1,500,000 VND, the discount is capped at 100,000 VND. A base of 499,999 VND is ineligible even if the total including shipping exceeds 500,000 VND.

This function does **not yet** atomically check usage count, budget, or holds. Nor does it prove on its own that `everPaid` or `assignedToCustomer` were read from the authoritative source. Safety depends on how the application layer constructs the context and places the decision inside a transaction.

Do not use `double` to represent money in this flow. With `BigDecimal`, construct monetary constants from strings and compare values with `compareTo`. With integer minor-unit monetary models, check for overflow on addition, multiplication, and conversion.

## 7. Moving eligibility into transactions and state machines

### 7.1. Why "check then update" can fail

Two requests can both read that the customer has not yet used the promotion:

```text
Request A: reads used = 0
Request B: reads used = 0
Request A: confirms order A with discount
Request B: confirms order B with discount
```

Each request individually passes the check, yet the overall outcome violates the one-use limit. Placing both operations in a transaction can still be insufficient if they only read data without locks, constraints, or an appropriate conflict-handling mechanism.

### 7.2. A concrete entitlement model

For the example campaign, one entitlement record can be used per `(tenant_id, campaign_id, customer_id)` tuple, protected by a database unique constraint. The record exists stably, is locked on change, and has states:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE: Grant promotion
    AVAILABLE --> HELD: Confirm and hold use
    HELD --> CONSUMED: Payment accepted
    HELD --> AVAILABLE: Cancel or hold expired
    AVAILABLE --> REVOKED: Revoke entitlement
```

`AVAILABLE` only states that the entitlement is not currently held or consumed; it does not guarantee the campaign is still active or that the account remains eligible. Those conditions are still evaluated when transitioning to `HELD`.

A held record requires at least `held_order_id`, `hold_expires_at`, and a hold generation or version number. When an old hold expires and is then held again for another order, an old callback must not consume the new hold. Therefore, the consume operation must match the exact order, exact hold generation, exact status, and expiration window.

If a campaign allows multiple uses, multiple entitlement records or conditionally updated counters may be required. Do not apply a "one record equals one permanent use" constraint to every campaign.

### 7.3. Confirmation transaction skeleton

The following is **pseudocode** intended to illustrate order and responsibilities. It does not correspond to any specific library API or framework.

```text
confirmOrder(actor, orderId, expectedVersion, code, idempotencyKey):
    begin transaction

    load order in actor's tenant
    authorize actor to confirm this order

    claim idempotency record scoped to actor + tenant + operation
    bind key to a fingerprint of this confirmation intent
    if completed with same fingerprint:
        return persisted result
    if same key has a different fingerprint:
        reject conflicting reuse

    lock stable customer checkout guard, then order, in a fixed lock order
    verify order state and expectedVersion
    load campaign using code within the order's tenant and store
    load and lock the entitlement for order.customerId + campaign
    load current pricing, assignment, destination and first-paid history
    evaluate eligibility using server time
    reject if the decision is not eligible

    if an old hold is expired:
        expire it with a conditional state transition
        invalidate its order's ability to use that hold
    claim an AVAILABLE entitlement as HELD for this order and generation
    reject if the conditional claim did not succeed
    reserve campaign budget atomically if this campaign has a budget

    persist final price and discount allocation per eligible line
    persist campaign version, eligible base and entitlement reference
    transition order to the allowed confirmed state
    persist the idempotent result
    commit transaction
    return the persisted result
```

Other execution paths that mutate customer history, promotion entitlements, or order state must follow the corresponding locking and state-transition protocol. A lock only works for operations that actually contend on the locked data.

Specifically for the first-time buyer condition, locking the entitlement record only prevents two uses of the same campaign. It does not by itself prevent another order not using the campaign from transitioning to `PAID`. A shared coordination point—such as a customer guard record—is needed for steps that update the payment milestone and steps that commit promotion entitlements; or another consistency mechanism with equivalent guarantees must be chosen.

If the entitlement does not yet exist, locking an empty query result is not a universal guarantee across all databases and isolation levels. The entitlement record can be pre-provisioned when distributing the promotion, or created via an operation protected by a unique constraint with insert contention handling. A contention error must result in reloading or rejecting per policy, not continuing to apply the discount.

When multiple locks are acquired, all flows must use the same lock order and handle bounded transaction retries on deadlocks or conflicts. Never hold a database transaction open while waiting on a user or making network calls to a payment gateway.

### 7.4. Choosing when eligibility is finalized

The system must decide from what point the promotion is guaranteed:

- **Finalize at order confirmation:** eligibility is checked when the hold succeeds. The promotion is guaranteed until the hold expires; changes that invalidate the order must be controlled. Another order paid after this point does not automatically cancel a validly held entitlement if the policy committed to that guarantee.
- **Finalize at payment acceptance:** prior confirmation only creates a provisional state. Required conditions must be re-evaluated to verify they still hold, and consumption must be atomic when transitioning the order to payment-accepted status.

The example policy finalizes at confirmation and holds the entitlement. `firstPaidAt` is checked at that milestone; flows updating it must coordinate to establish a clear ordering. Do not describe the policy to users as "must never have paid at the moment of paying" if the system actually locks eligibility at prior confirmation.

If a payment callback arrives after the hold expires, `AVAILABLE` or a new hold must not be transitioned directly to `CONSUMED`. Payment state must be reconciled and handled according to a defined workflow, such as attempting a new valid commitment or voiding/refunding the payment. The workflow must avoid both shipping goods at the discounted price and ignoring an expired entitlement.

If the campaign expires or is disabled after an entitlement is held, policy must specify whether active holds are honored. This mechanism must be consistent with the displayed commitment and entitlement revocation, regardless of which code branch runs first.

### 7.5. When data lives across multiple services

The pseudocode above assumes critical data can be coordinated within a single transaction boundary. In a multi-service architecture, reading history from a customer service and writing a coupon in another service cannot be treated as an atomic transaction.

An entitlement-owning service may be needed with conditional hold/consume APIs, explicit data versions, and compensation flows when subsequent steps fail. Events emitted after commit require appropriate delivery and duplicate-handling mechanisms. Eventually consistent data is only suitable for display hints if it cannot protect invariants at commitment time.

## 8. Idempotency and usage limits solve two different problems

Idempotency allows the same confirmation intent to be retried without creating additional side effects. For example, a customer clicks confirm, the server commits successfully, but the response is lost; the retried request must receive the result of the already-confirmed order.

One design approach:

- Key scope includes the authenticated principal, tenant, and operation type.
- Fingerprint is bound to the intent, such as order, expected version, and requested promotion.
- Same key with a different fingerprint is rejected.
- Concurrent requests with the same key are protected by a unique constraint or equivalent mechanism.
- Successful result is persisted in the same transaction as the order and usage entitlement if in the same database.
- Record retention duration is defined according to the retry window; business state still prevents re-confirmation after the retention record expires.

When returning a cached result, authentication and object-level authorization must still be checked. Do not allow a guessable key to serve as a mechanism for reading someone else's result.

Idempotency does not replace usage limits. A user can send two different keys for two different orders. The entitlement ledger and transactions must protect invariants even in that case.

Payment callbacks, entitlement consumption, hold release, and refunds also need idempotent handling. A redelivered callback must not consume an additional use; a re-run expiration job must not release an already-consumed entitlement.

## 9. Abuse scenarios to test

Execute the scenarios below only in authorized test environments and accounts. The objective is to prove invariants, not merely verify UI messages.

| Scenario | How to set up in testing | Observed outcome required |
| --- | --- | --- |
| Bypassing UI | Send confirmation request directly even though UI hides the code | Server still evaluates all conditions completely |
| Spoofing new-customer state | Send extra `isFirstOrder=true` or tamper with equivalent client data | Decision still relies on server-side history |
| Someone else's coupon | Use a code individually issued to account B on account A's order | Rejected; no hold created for A or B |
| Someone else's order | A calls confirm with B's order identifier | Blocked at object-level authorization |
| Wrong tenant or store | Same code name exists in another scope | Does not pick the wrong campaign or entitlement |
| Artificial threshold | Cart only crosses threshold by adding gift cards, tax, or shipping | Ineligible per the defined monetary basis |
| Exact monetary boundaries | Bases of 499,999, 500,000, and 500,001 VND | Only the latter two meet the threshold |
| Exact time boundaries | Test at `startsAt`, right before `endsAt`, and at `endsAt` | Accepted at start; rejected at exact end time when creating a new hold |
| Using stale quote | Preview price then change cart or address | Old result cannot be used to commit |
| Promotion conflict | Reverse the order of adding two non-stackable order-level promotions | Neither order produces the forbidden combination |
| Duplicate confirmation | Two requests with same key and same fingerprint | Single commitment, same result on retry |
| Two different keys | Same customer concurrently confirms two orders with two keys | At most one active held or consumed entitlement |
| Customer just paid another order | Coordinate two contending threads around the new-customer check | Outcome conforms to the chosen commitment point and concurrency protocol |
| Replayed old hold | Hold expires and is re-held for another order; send callback for old hold | Does not mistakenly consume or release the new generation |
| Mid-transaction failure | Inject failure after holding use but before order commit | No orphaned hold or discounted order left in the same transaction |
| Commit with lost response | Allow commit to succeed then simulate connection drop | Retry returns persisted result, creates no new entitlement |
| Eligibility source unavailable | History or policy service times out | Does not infer "not found" as eligible |
| Refund then reuse | Refund an order that reached `PAID`, then try WELCOME10 | Does not restore entitlement under the example policy |

### 9.1. Concurrency tests must force contention

A loop sending two sequential requests does not prove concurrency controls work. In integration tests, a synchronization barrier can be used so two transactions both advance to the contention step and proceed together.

After execution, read committed state to verify:

```text
active held + consumed <= 1 for the same account/campaign
each confirmed order references the exact entitlement and hold generation
each held entitlement references a valid order
total discount equals sum of discount allocations across permitted lines
no excluded line receives an allocation from the campaign
```

If the data resides in the same database, transaction tests should use constraints and isolation levels matching the deployment environment. Mock repositories typically cannot simulate lock contention, duplicate inserts, or commits.

### 9.2. Useful property checks

Under the illustrative policy and holding other factors constant:

- Adding an excluded line item does not increase the campaign's threshold basis or discount amount.
- If the only change is reducing the quantity of an eligible line, the eligible basis must not increase.
- Discount amount is non-negative, does not exceed 100,000 VND, and does not exceed the eligible basis.
- Changing `everPaid` from `false` to `true` makes a request to create a new hold ineligible.
- Changing line item order does not change the eligibility conclusion or total discount; remainder allocation rules must be deterministic by design.

These properties complement scenario tests. They do not replace object-level authorization, state machine, and transaction tests.

## 10. Error handling and decision monitoring

### 10.1. Distinguishing business rejection from inability to evaluate

"Ineligible because threshold not met" differs from "unable to access payment history". The second case is missing data needed for a decision, not proof that the customer has never paid.

When a required condition cannot be evaluated, the system must not grant the promotion as if all conditions passed. It may keep the cart for retry or offer an unpromoted quote for the buyer to actively confirm, per the product contract. Never silently switch from a discounted quote to charging full price without corresponding acceptance.

If writing the order and writing the hold in the same transaction fails, roll back both. If an external service has already been called, recognize the unknown state and reconcile; do not assume a timeout means the external side did nothing.

### 10.2. Returning helpful reasons without leaking others' entitlements

Users may receive specific messages such as "Minimum purchase amount not reached for eligible items". For individually issued codes or unauthorized objects, messages must avoid revealing which account received the code or another person's purchase history.

The server may log more detailed internal reason codes than what is displayed. The API should clearly define version conflict, exhausted usage, and transient error responses so clients can handle them appropriately.

### 10.3. Data to retain to explain a decision

A decision record or audit event may include:

- Request ID, order identifier, tenant, actor, and order owner per log access permissions.
- Campaign identifier and version; order version at evaluation time.
- Decision timestamp, eligible monetary basis, currency, and discount amount.
- Outcome and reason code; entitlement reference and hold generation if committed.
- Masked or hashed idempotency reference where appropriate.

Do not log authentication tokens or full payment details. Individually issued coupon codes may be sensitive data; prefer internal identifiers or masked values. Do not copy full street addresses into logs merely to prove an eligible region.

Monitoring rejection rates by reason, hold contention, history lookup errors, and late callbacks helps detect policy bugs or abuse. Rate limiting helps reduce code enumeration and abnormal load, but does not make an ineligible order safe.

## 11. Implementation patterns that easily introduce vulnerabilities

| Implementation pattern | Why guarantees are missing | Remediation |
| --- | --- | --- |
| Hiding the code in the UI for ineligible customers | Client can send requests directly | Validate at the API and commitment step |
| Trusting `eligible=true` or `discountAmount` from the client | Client asserts policy conclusions | Build context and compute outcome on the server |
| Checking only that the coupon exists and is unexpired | Ignores target audience, scope, cart, and usage limits | Model all conditions completely |
| Using cart total including all lines for the threshold | Excluded items help pass the threshold | Use the same eligible basis for threshold and discount calculation |
| Placing only `@Transactional` around read-then-write | Does not automatically stop two transactions from both passing the check | Add appropriate locks, constraints, or conditional updates |
| Using an idempotency key as a one-use limit | Two intents with different keys both succeed | Additionally protect with an entitlement or business counter |
| Storing an unversioned eligibility flag | Cart and external data may change | Re-evaluate and verify relevant versions |
| Handling refunds by deleting history or used counts | Creates a path to restore promotions against policy | Separate history, refund status, and re-grant policy |
| Using an admin endpoint to bypass all checks | Creates a path that does not protect invariants | Explicit override permissions, narrow scope, and audit trail |
| Catching all exceptions and letting the code apply | Data errors become a way to grant promotions | Classify errors; grant only with sufficient evidence |

Legitimate overrides are a separate policy part. If staff are permitted to grant compensatory promotions, specify which conditions they may alter, monetary limits, and who holds approval responsibility. Do not implement this via an arbitrary client-supplied `skipEligibility=true` flag.

## 12. Applying this when reviewing a checkout flow

First, write the eligibility conditions in business language that yields a clear true or false conclusion: who receives the promotion, on which order, on what monetary basis, and at what point in time. Then trace a confirmation request from authentication context to the order persistence transaction.

Identify the data source for each condition, where object-level authorization is checked, which data points can mutate, and what mechanism preserves invariants when two requests run concurrently. For every change—such as changing address, cancelling an order, hold expiration, or refunding—determine the outcome for the entitlement and committed price.

A well-protected flow does not just return the right result when entering a coupon in the UI. It preserves the rules when clients call the API directly, replay requests, use two different keys, exploit stale data, or create contention across business steps. That is the security evaluation criterion for discount eligibility in checkout.
