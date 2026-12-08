# Coupon redemption eligibility

A coupon code that exists and has not expired is not enough to conclude that the requester is entitled to the promotion. Eligibility also depends on the subject, order, products, participation history, stacking rules, and transaction state at confirmation time.

In business logic security, **coupon redemption eligibility** is the server-side set of conditions that determines whether a discount entitlement may be applied to a specific transaction. The goal is to prevent using someone else's code, tampering with cart values, reusing an already-consumed entitlement, or bypassing a check by calling the final API directly.

## 1. Distinguishing coupon code, issued entitlement, and usage

A system may contain the following objects:

| Object | Meaning |
| --- | --- |
| Campaign | The campaign containing policy, scope, and limits |
| Coupon code | The string entered by the user to look up or request a promotion |
| Coupon grant | An entitlement issued to a subject, if the program issues personal entitlements |
| Eligibility decision | The evaluation outcome for a subject and order version |
| Reservation | A temporary hold on an entitlement or quota before completion |
| Redemption | A record of an entitlement that has been used |
| Order | An order with its own owner, version, line items, and state |

A public code may be entered by many users, yet each user may only benefit once. Conversely, a personal coupon may only be used by the granted account, even if someone else knows the exact code string.

Do not assume all coupons have an individual owner. Shared coupons, personal coupons, and transferable coupons require different policies. For transferable coupons, an explicit transfer workflow is needed; submitting a new subject ID in a request does not constitute a valid transfer.

**Knowing a code does not mean having entitlement.** Similarly, a code with a valid signature only proves that some data was signed, not that the entitlement has not been revoked, already used, or remains valid for the current order.

## 2. Example policy: personal coupon LEARN20

Suppose the system has a simulated program:

| Condition | Example rule |
| --- | --- |
| Scope | Applies only within an approved, active tenant and campaign |
| Subject | Coupon issued to account 193 |
| Target audience | Account must still belong to the eligible segment at confirmation time |
| Usage count | Once per grant, and at most once per account within the campaign |
| Products | Only line items in eligible categories; gift cards excluded |
| Minimum spend | 500,000 VND across eligible line items |
| Calculation base | Selling price after product-level discounts, before coupon; excludes tax and shipping |
| Discount amount | 20%, capped at 100,000 VND |
| Stacking | Not combinable with other coupons; product discounts allowed per policy |
| Time window | Within the valid-from timestamp up to before the valid-until timestamp |
| Order | Within authorized scope and in a state that permits coupon application |
| Refunds | Does not automatically restore the used entitlement in this example policy |

These conditions are illustrative learning assumptions, not universal defaults for every product.

### Cart example

| Component | Server-determined value | Counted toward threshold? |
| --- | --- | --- |
| Course A | 400,000 VND | Yes |
| Course B | 200,000 VND | Yes |
| Gift card | 150,000 VND | No |
| Shipping fee | 30,000 VND | No |

The eligible base is 600,000 VND. The proportional discount is 120,000 VND, capped at 100,000 VND.

If Course B is removed, the base drops to 400,000 VND and fails the threshold, even though the total including the gift card and shipping remains over 500,000 VND. Trusting a cart total sent by the client breaks this condition.

## 3. Each condition group requires authoritative data

| Check group | Where data should come from | Untrusted inputs |
| --- | --- | --- |
| Identity | Authenticated session or token | `accountId` in body |
| Order authorization | Owner and authorized relationships in server data | A syntactically valid `orderId` |
| Tenant scope | Authentication context and resource relationships | Client-selected `tenantId` |
| Grant owner | Issuance or valid transfer record | Whoever holds the code string |
| Customer segment | Managed attribute source and freshness policy | `isStudent`, `isVip` in request |
| Products and prices | Server-side catalog, prices, and order version | `eligibleSubtotal` or `unitPrice` from client |
| Participation history | Redemption ledger and entitlement records | `usedCoupon` flag in local storage |
| Time | Authoritative server clock | Time on the user's device |
| Stacking | Order's active promotions and combination rules | An `allowStacking` flag sent by client |

The client may submit the coupon code, order ID, or expected order version. These are inputs for the server to look up and verify, not proof of entitlement.

If a rule type is unrecognized by the evaluator or required data is unavailable, never default to treating the condition as satisfied.

### Object-level authorization is an independent condition

Having permission to call the checkout API does not mean permission to check out any order. Authorization must be checked for **the specific order and grant being requested**.

For example, account 193 has a personal coupon but submits account 204's order ID. Owning the coupon does not grant permission to modify order 204. Conversely, permission to assist with an order does not necessarily allow applying another customer's personal coupon.

For customer support workflows, lock down delegation permissions, impact scope, and actor audit trails; do not bypass checks with a parameter like `admin=true`.

## 4. Building an explainable eligibility decision

Do not collapse every outcome into a contextless boolean. You can distinguish:

- **ELIGIBLE:** All required conditions pass within the scope and at the evaluation timestamp.
- **INELIGIBLE:** A specific business condition fails.
- **UNDETERMINED:** Cannot conclude yet, for example when a customer segment verification source is unavailable.

`UNDETERMINED` must not default to allow. You can ask for a retry or follow an approved fallback mechanism for that policy. At the same time, do not flag a user as abusive merely because a dependency service failed.

An internal decision record might log:

```json
{
  "decision_id": "dec_731",
  "outcome": "ELIGIBLE",
  "reason_codes": [],
  "order_id": "ord_816",
  "order_version": 7,
  "campaign_id": "LEARN20",
  "policy_version": "v3",
  "audience_revision": "aud_29",
  "evaluated_at": "2026-11-22T03:15:10Z",
  "eligible_subtotal_minor": 600000,
  "discount_minor": 100000,
  "currency": "VND"
}
```

This is an internal data example. The decision must bind subject, tenant, and grant context in authoritative storage, though not all fields need to be returned to the client.

### Stable reason codes

Codes such as `NOT_ASSIGNED_TO_SUBJECT`, `AUDIENCE_NOT_ELIGIBLE`, `MINIMUM_NOT_MET`, `ALREADY_REDEEMED`, `STACKING_NOT_ALLOWED`, and `ORDER_VERSION_CHANGED` aid investigation and testing.

Public responses can be less detailed than internal records. Never disclose that a code exists or which account owns it to an unauthorized caller. Balance helpfulness for legitimate customers with limiting code guessing and account information inference.

Check ordering should also be intentional: verify authentication and permissions before reading or disclosing sensitive details, then perform the necessary business checks.

## 5. Evaluating at quote, reservation, and confirmation

A common flow has three moments with different guarantees:

| Moment | Purpose | What is not yet guaranteed |
| --- | --- | --- |
| Preview or quote | Display applicability and estimated discount | Entitlement or quota may not yet be held |
| Reservation | Hold entitlement and resources per policy | Order may still change or conditions may require re-evaluation |
| Commit redemption | Officially record consumption and benefit | Must not rely on a stale, invalidated result |

```mermaid
flowchart LR
    A[Authenticated request] --> B[Verify order authorization]
    B --> C[Server-side evaluation and pricing]
    C --> D[Version-bound quote]
    D --> E[Hold entitlement if policy requires]
    E --> F[Verify conditions at confirmation checkpoint]
    F --> G[Transaction records redemption and benefit]
```

The confirmation API must enforce all mandatory conditions even if the client skips the preview API. Never rely on UI step sequence as a security boundary.

### A quote is not a permanent entitlement

A quote should be bound to the subject, tenant, order, order version, policy, and expiration time. If signed, the signature prevents tampering with the signed payload but does not handle revocation or concurrent consumption.

When a customer modifies a cart from version 7 to 8, a quote for version 7 must be handled per policy: reject the stale version or recalculate and require acceptance of the new result. Never blindly apply the old discount amount to the new order contents.

For held entitlements, clearly specify which conditions are guaranteed until the hold expires and which must be re-checked. For example, budget may be held while still requiring the order to meet the minimum spend at confirmation.

### Policy changes during checkout

Two approaches are valid if clearly designed:

1. Honor the version and certain committed rights in the reservation until expiration.
2. Re-evaluate against the active version for conditions designated as mutable.

Do not mix the two arbitrarily. An emergency revocation also needs explicit rules for held entitlements, redeemed entitlements, and in-flight payments.

If coupon issuance requires approval, only approved and active states may be used. An `active` flag on a draft must not serve as a bypass around the approval workflow.

## 6. Computing monetary and product conditions with server data

Eligibility evaluation should be split into two steps:

1. Identify eligible line items and the eligible subject.
2. Compute the threshold, discount amount, and allocation according to that policy.

Do not sum all line items when checking the threshold if only part of the cart falls within the coupon's scope.

Details that must be finalized include:

- Whether values are evaluated before or after product discounts.
- Whether tax, shipping, and tips count toward the threshold.
- Excluded items, prepaid goods, or gift cards.
- Maximum eligible quantity per line item.
- Rounding rules and cap application.
- How discounts are allocated down to line items for partial refunds.
- Currency and store-scope conditions.

For the LEARN20 example:

```text
eligible_subtotal =
    sum of eligible line items
    after product discounts, before coupon

meets threshold when eligible_subtotal >= 500000 VND

discount =
    min(floor(20% of eligible_subtotal), 100000 VND)
```

Floor rounding here belongs only to the example. Production systems must use the agreed rule with integers or appropriate exact decimal types, never binary floating-point numbers for money decisions.

If other coupons exist, do not evaluate each coupon solely in isolation. Two promotions may each be valid on their own yet have their combination prohibited or alter each other's calculation base. Stacking policies must clearly specify ordering and exclusion groups.

## 7. Time windows, customer segments, and purchase history

### 7.1. Time intervals with clear boundaries

An easily testable convention is:

```text
valid_from <= checked_at < valid_until
```

The start time is inclusive; the end time is exclusive. If the UI displays “valid through the 22nd,” translate the calendar date and campaign timezone requirement into an exact timestamp rather than arbitrarily picking 23:59:59.

Client device time is not the source of truth. The authoritative clock must also be operated consistently.

Coupon expiration and reservation expiration are distinct conditions. An unexpired reservation does not implicitly override campaign expiration unless the policy explicitly guarantees that for held entitlements.

When a transaction waits long on a lock, the time check must use an appropriate timestamp taken after acquiring record ownership. Specify that the decision holds at the protected checkpoint, rather than implicitly requiring network response latency to also beat the deadline.

### 7.2. Customer segment: at issuance or at redemption?

There are two different policies:

- **Issuance snapshot:** Eligible when receiving the grant, retaining the right for the committed validity period.
- **Current status:** Must still belong to the eligible segment at confirmation time.

The LEARN20 example chooses the second approach. Therefore, an already-issued coupon does not prove the account still qualifies at redemption.

If checking segment membership via another service, define freshness, version, evidence expiration, and revocation handling. A stale attribute inside a validly signed token does not become current truth.

You cannot guarantee “always up-to-date state” across two services using two disconnected API calls. If strict consistency is required, use an appropriate protocol or authoritative decision point. If a time-bounded snapshot is acceptable, the policy must state that guarantee clearly.

### 7.3. “New customer” and “first order” are prone to race conditions

This is a common extended condition, though not part of the LEARN20 policy above.

Suppose the condition is having zero prior successful purchases. If two checkouts concurrently read a successful order count of 0, both may conclude they are eligible.

Define upfront:

1. Does a successful purchase mean order placement, payment captured, delivery, or another milestone?
2. Do cancellations and refunds restore new-customer eligibility?
3. Is the scope platform-wide, tenant, store, or campaign?
4. Which authoritative record determines business ordering when external notifications arrive late?

Locking only the coupon record can prevent reusing a grant, but does not prevent another purchase path from changing the account's history. Flows affecting the same condition must pass through a shared coordination mechanism.

One design uses a customer state record or “first-purchase” entitlement controlled at the same authoritative confirmation point. If holding the right before payment is required, provide a corresponding hold-and-confirm protocol.

Never rely on a detached `COUNT(*) = 0` query and consider the condition protected against concurrent transactions.

When a confirmation request is retried, return the original result before treating it as a new purchase. If the first attempt already updated history successfully, the retry must not be rejected simply because that purchase made the customer no longer new.

## 8. Protecting single-use conditions with state and transactions

For personal coupons, two lifecycles can be separated:

| Object | Illustrative states |
| --- | --- |
| Grant | ISSUED, REDEEMED, REVOKED |
| Reservation | HELD, COMMITTED, RELEASED, EXPIRED |

A grant that has expired by time must still be rejected even if no background worker has updated a persisted status yet. Never rely solely on background jobs to enforce expiration.

An expired reservation also does not automatically mean the grant was consumed. If policy permits retries, the grant may remain unconsumed, but all prior holds must be properly resolved and never unlawfully resurrected.

### Constraints to coordinate

- A grant has at most one valid consumption.
- An account may benefit only as many times as allowed by campaign policy.
- An order must not receive additional coupons violating stacking rules.
- A reservation, if required, must still be usable by the operation being confirmed.
- All updates to entitlements, orders, and related limits must be consistent.

Different idempotency keys do not create new entitlements. Two requests with different keys can still compete for the same grant or the same per-account single-use entitlement.

### Conditional UPDATE example

The SQL snippet below uses PostgreSQL syntax and illustrates only consuming a personal grant. Assume the table has a unique key on `(tenant_id, grant_id)`.

```sql
UPDATE coupon_grant
SET status = 'REDEEMED',
    redeemed_order_id = :order_id,
    redeemed_at = :checked_at
WHERE tenant_id = :tenant_id
  AND grant_id = :grant_id
  AND campaign_id = :campaign_id
  AND owner_subject_id = :authenticated_subject_id
  AND status = 'ISSUED'
  AND valid_from <= :checked_at
  AND :checked_at < valid_until
RETURNING grant_id;
```

`checked_at` must come from an authoritative time source per transaction convention. Subject and tenant come from the authentication context; the order has already passed permission and state checks.

A returned row only proves this operation won the grant condition within the current transaction. It **does not prove** product, audience, stacking, or limit eligibility. Those checks and updates must still reside in the appropriate processing unit.

If no row is returned, never drop the status predicate and retry an unconditional UPDATE. Inspect the original operation's result or return the appropriate business conflict.

### Enforcing once-per-account within a campaign

If policy allows multiple grants to be issued yet only one redemption within the campaign, a unique lock per grant is insufficient.

You can maintain a `coupon_campaign_consumption` table with a unique constraint:

```text
UNIQUE (tenant_id, campaign_id, subject_id)
```

Within the same transaction:

```sql
INSERT INTO coupon_campaign_consumption (
    tenant_id,
    campaign_id,
    subject_id,
    redemption_id
)
VALUES (
    :tenant_id,
    :campaign_id,
    :authenticated_subject_id,
    :redemption_id
)
ON CONFLICT (tenant_id, campaign_id, subject_id)
DO NOTHING
RETURNING redemption_id;
```

If a new consumption record cannot be created, the transaction must handle the conflict and roll back other new updates, unless it is returning the exact existing result of the original operation.

Constraint scope must mirror policy. Never add `policy_version` to the key merely to avoid conflicts if changing the version does not reissue the entitlement.

For limits greater than one, use an appropriate counter or entitlement allocation model. Never alter a single-use constraint by removing concurrency protection and counting in application memory.

### Idempotency is a separate protection layer

Idempotency records should bind tenant, authenticated subject, operation type, and key, while storing a request fingerprint.

- Same key, same content: return original result.
- Same key, different content: reject conflict.
- Different key, same grant or single-use right: still governed by business constraints.
- Response lost after commit: retry creates no new redemption.

Before returning persisted data, still verify the caller has permission to access that result. The idempotency cache must never become a read path for another user's results.

## 9. Server-side confirmation flow

The client can send a concise request such as:

```http
POST /orders/ord_816/coupon-redemptions
Idempotency-Key: req_027
Content-Type: application/json

{
  "couponCode": "LEARN20-PERSONAL",
  "expectedOrderVersion": 7,
  "quoteId": "quote_318"
}
```

Do not accept decision-making fields such as `isEligible`, `discountAmount`, or `grantOwnerId` from the client as the basis for granting benefits.

A confirmation workflow may consist of:

1. Authenticate caller, validate request schema, and canonicalize the code per agreed rules.
2. Prepare external evidence if needed, under policy-accepted version and freshness contracts.
3. Begin transaction; claim the idempotency record via a unique-constraint-backed mechanism.
4. Check permission to access prior results; if the exact operation already completed, return the original result.
5. Lock and load required data in a consistent order: order, grant, entitlement, and related resources.
6. Verify tenant, owner, order status, version, policy status, and customer segment evidence.
7. Capture authoritative evaluation timestamp; verify time window and reservation if applicable.
8. Recalculate or verify pricing base from server snapshot; verify product conditions and stacking.
9. Atomically claim consumption entitlement and limits; update grant and order benefit.
10. Persist redemption, idempotent result, and outbox event if publishing; commit.
11. Return success only after commit.

“Lock” or “claim” operations in this description must have real implementations, not an in-memory flag on one instance. Handle deadlocks or serialization errors by retrying the full transaction unit with the appropriate operation identity.

Avoid holding database locks long while waiting on network calls. If an external condition cannot be protected via versioned evidence or an appropriate protocol, acknowledge the consistency limitation and redesign the decision point.

### Failed transactions must not leave partial benefits

If updating the grant succeeds but claiming the campaign quota fails, roll back the grant update as well. Similarly, never commit a redemption and then adjust the order total in an independent operation without an appropriate recovery mechanism.

An outbox keeps event publication aligned with committed data. Consumers must still process duplicate messages safely; receiving an event twice must not count as a new coupon usage.

## 10. Edge cases requiring explicit policies

### Public codes and personal codes

Public codes do not rely on secrecy for safety; usage rights must still be enforced by policy. Personal codes must not be protected solely by unpredictability.

If a code acts as a transferable bearer right, model holding the code accordingly and add consumption, revocation, and transfer controls. Do not mix rules for non-transferable personal coupons.

### Code string canonicalization

Decide upfront whether codes are case-sensitive, whether leading/trailing whitespace is trimmed, and which character set is accepted. Use the same rule across issuance, lookup, and uniqueness checks.

Do not canonicalize differently across APIs, causing variants of the same entitlement to be counted or controlled inconsistently. Limit input lengths and use parameterized queries, remembering that syntax protection does not replace eligibility checks.

### Payments arriving after the hold expires

If the system awaits payment after holding a coupon, specify how late payment notifications are handled.

Never resurrect an expired reservation if quota or hold capacity has already been allocated to another transaction. You may need to retain capacity via a different design, attempt a newly validated allocation, or compensate per policy.

Never silently charge extra money, strip a committed promotion, or implicitly allow exceeding limits to resolve mismatches. Policies on price locking, coupon consumption, and payment confirmation must be designed together.

Payment notifications must be verified and bound to the right transaction. A browser callback is not sufficient proof of successful payment.

### Refunds, cancellations, and reissuance

In LEARN20, refunds do not restore coupon usage rights. The redemption remains; financial adjustments are recorded separately.

If a different policy restores usage rights, require an operation with an identifier, reason, and reference to the original usage, ensuring duplicate refund events do not restore twice.

Issuing a new grant also does not automatically erase a “once per account per campaign” limit. If the business wants to grant an exception, that is a separate governed and audited business permission.

### Order modifications after coupon application

Do not allow an independent order-edit endpoint to invalidate coupon conditions while keeping the discount. Changes such as removing line items, changing quantities, or switching channels must pass through re-evaluation, repricing, or agreed adjustments.

For completed orders, never silently alter historical price snapshots. Preserve the ability to explain the original discount and subsequent adjustments.

## 11. Testing with business logic scenarios

Tests should combine seemingly valid inputs with invalid states or sequences. Do not test only valid codes and invalid codes.

| Scenario | Expected result |
| --- | --- |
| Another account knows the exact personal code | Cannot consume a grant it does not own |
| Grant owner submits another account's order | Rejected based on order authorization |
| Grant and order belong to different tenants | Cannot be applied across scopes |
| Client sends `isEligible=true` and larger discount amount | Server ignores them as decision basis and evaluates independently |
| Cart total meets threshold but eligible items do not | Minimum spend condition rejected |
| Eligible base equals exactly 500,000 VND | Meets the example threshold |
| Eligible base is 499,999 VND | Fails the threshold |
| Confirmation at exact `valid_until` | Expired under the half-open interval |
| Client alters device clock or timezone | Does not alter eligibility |
| Quote version 7 submitted for order version 8 | Does not blindly apply stale result |
| Calling confirmation API without preview | Still undergoes all mandatory checks |
| Campaign still in draft or lacking approval | Cannot be applied merely because a code exists |
| Audience revoked while policy requires current status | Does not rely on stale status to confirm |
| Audience source fails with no acceptable evidence | Outcome undetermined; no benefit granted |
| Two requests for same grant with different keys | At most one grant consumption |
| Two different grants for same account, once-per-campaign policy | At most one campaign consumption |
| Same idempotency key with different payload | Conflict reported; no new side effect created |
| Retry after commit due to lost response | Returns existing result; no extra redemption |
| Two individually valid coupons prohibited from stacking | Prohibited combination not confirmed |
| Coupon revoked concurrently with confirmation | Protected ordering outcome; no half-applied state |
| Refund notified multiple times | Does not restore unlawfully or restore repeatedly |
| Another user's quote or reservation replayed | Does not become the sender's entitlement |
| Purchase history changes in another flow during new-customer coupon application | Condition protected per chosen coordination mechanism |

For concurrency tests, establish simultaneous start points or control wait points between steps. Sending sequential calls does not reproduce the same race condition.

After tests, verify data state:

```text
no successful redemption for an unauthorized subject
no grant consumed beyond allowed count
no account exceeding campaign entitlement limits
no order receiving a prohibited coupon combination
discount amount matches policy and confirmed order version
failed operations leave no partial benefit updates
repeated operations do not increase usage count or discount further
```

In particular, test connection drops before and after commit. A client observing a network error does not prove the transaction rolled back; the idempotency layer must resolve this uncertain state.

## 12. Recording sufficient evidence for investigation

Each decision or usage should be traceable:

- Authenticated subject, tenant, and relevant action permissions.
- Grant, campaign, policy version, and audience evidence used.
- Order, order version, and pricing base snapshot.
- Evaluation timestamp, outcome, and reason codes.
- Reservation, redemption, and idempotent operation reference.
- State transitions and recorded monetary amounts.

Distinguish events for “eligibility evaluated,” “entitlement held,” and “redeemed.” If all are logged as `coupon_success`, operations may mistake a preview for a granted benefit.

Do not log secret personal codes, session tokens, or full payment details. Use grant IDs and authorized lookup identifiers; if a fingerprint of a guessable value is needed, consider an appropriately keyed mechanism instead of treating a plain hash as full protection.

Alerts should prioritize evidence-backed anomalies: double-consumed grants, subject mismatches, or discounts exceeding policy. Repeated minimum-threshold failures may simply be a user experimenting with their cart, not proof of malicious activity.

## 13. An end-to-end walkthrough

Account 193 uses LEARN20 on order version 7 with 600,000 VND of eligible items. Preview returns a 100,000 VND discount.

The customer then removes a line item, bumping the order to version 8 and dropping the eligible base to 400,000 VND. The client still submits the quote from version 7.

A safe flow will:

1. Verify the caller has permissions on the order and grant.
2. Detect that the quote no longer matches the order version.
3. Recalculate or require a new quote per policy.
4. Conclude the new order fails the threshold and record no redemption.
5. If a hold exists, resolve the hold via the state machine without double consumption or duplicate release.
6. Return an appropriate reason so the customer knows to adjust the cart, while persisting internal evidence.

If the customer resends the request or changes the idempotency key, the eligibility conclusion for order version 8 must remain unchanged. If the customer adds valid items and initiates a new operation, the system can re-evaluate; that is a legitimate business change, not a control bypass.

Coupon redemption eligibility must therefore be bound to **the right person, right resource, right order contents, right policy, and right time**. The final decision holds value only when checking and recording the benefit are coordinated so they cannot be bypassed by tampering with requests, reordering steps, or running concurrently.
