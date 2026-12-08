# Use time definition

## 1. When is “use time”?

In the **TOCTOU Defense** chapter of the business logic security module, *use time* is the point in the processing flow where the system actually relies on a permission, fact, or check result to accept a business-meaningful action.

TOCTOU is the gap between **time of check** and **time of use**: a fact is checked at one moment, but used after the relevant state may have changed. To defend this gap, we must first define precisely what “use” means.

For example, the UI checks a promo code at 10:00 and reports it is valid. The user places an order at 10:10, when the code has expired or run out of uses. If the system uses the 10:00 check result to produce the final price without a corresponding valid price commitment, the business rule is bypassed.

Yet we also cannot always conclude that the code must be rechecked at every subsequent step. If at order placement the system reserved a promo use and committed the price for the order, the code expiring before payment might not invalidate the committed price. This depends on the **chosen use point and business contract**, not solely on elapsed time.

“Use time” is first and foremost a **meaningful event**, not just a timestamp. Simply recording `usedAt` does not solve TOCTOU if the system has not defined which event is authorized to produce that value.

## 2. Separating commonly conflated milestones

| Milestone | Meaning | What it does not yet prove |
|---|---|---|
| Request received | The component received a request | The caller still has permission when the action takes effect |
| Preliminary check | Facts satisfy conditions at the check point | Conditions still hold at the later decision step |
| Conditional intake | The system accepted work for further evaluation | The work is authorized to execute or has produced effects |
| Use decision point | The system arbitrates conditions to apply permissions/resources per contract | All external effects are complete |
| Local commit | Changes in the transaction take effect in the database | External services have completed their side effects |
| External effect | Warehouse, payment gateway, or storage executes the operation | Every other workflow step succeeded |
| Response to user | The client receives the outcome | This is when the operation actually occurred |

We can denote these as:

```text
T_check       : checking a set of conditions.
T_decision    : deciding to use within a protected boundary.
T_commit      : committing local changes.
T_effect      : actual effect in another component, if any.
T_response    : caller observes the response.
```

Do not assume these milestones are identical. A transaction may commit while the response is lost. A request may sit in a queue long after a preliminary check. An external service may have executed while the internal system does not yet know the outcome.

When defining `T_use`, specify which milestone it corresponds to and for **which permission or resource**. “Using a promo code” and “executing a payment” do not necessarily share the same use point.

## 3. Writing a verifiable use definition

A useful definition must answer at least the following questions:

| Component | Question |
|---|---|
| Subject | Who is acting, on whose behalf, and within which tenant? |
| Object | Which exact object and data version are being used? |
| Action | Is it previewing, reserving resources, committing price, or executing? |
| Conditions | Which permissions, states, expiration, quotas, and approvals must hold? |
| Arbitration point | Which component/statement/transaction accepts the usage? |
| Effect | Which changes take effect if the decision commits? |
| Post-decision | Which conditions must still be checked at later steps? |
| Unknown outcome | Which data is used for reconciliation instead of re-executing? |

Example of a vague definition:

> The code must be valid when the user uses it.

A more concrete definition:

> For the order placement action, the code is evaluated at the protected admission point after loading and locking the relevant facts. One code use is reserved alongside the committed price and order record in the same transaction. If the transaction rolls back, no successful usage occurs. Code expiration is evaluated at this admission point; there is no guarantee that the transaction must commit before expiration.

Here, *admission* is the decision to accept the operation within the control boundary, not the moment the HTTP request arrives at the server. The definition above intentionally distinguishes expiration evaluation time from commit time. If the product requires “commit before expiration” or “pay before expiration”, a different contract must be chosen and implemented.

### 3.1. Foundational invariants

| ID | Invariant |
|---|---|
| U1 | The checked conditions must belong to the exact subject, tenant, object, version, and action being used |
| U2 | The decision at `T_use` relies on facts with appropriate consistency guarantees, not blindly trusting an old preliminary result |
| U3 | The use decision and related local effects must commit atomically within the chosen boundary |
| U4 | A reserved/committed right or resource only has the scope and lifetime that policy actually grants |
| U5 | Content changes that invalidate old evidence must be detected before using that evidence |
| U6 | Retries must not create another use simply because the previous response was not received |
| U7 | The system must not represent a local checkpoint as proof that effects in another service are controlled |

## 4. Walkthrough example: promo code from preview to payment

Suppose code `PROMO-100` has a limited number of uses, an active time window, and product scope. A buyer may only place orders from a cart belonging to their tenant and account.

```mermaid
sequenceDiagram
    participant U as Buyer
    participant A as Application
    participant D as Database
    participant P as Payment Service
    U->>A: Preview cart and promo code
    A->>D: Read data to compute estimate
    A-->>U: Estimated price, no code use reserved yet
    U->>A: Place order for reviewed cart revision
    A->>D: Protect facts, evaluate at T_use
    A->>D: Reserve use + save committed price + create order + outbox
    D-->>A: Commit
    A-->>U: Order created, price committed per policy
    A->>P: Request payment in separate flow
    P-->>A: Result or unknown outcome
```

Preview helps the user understand the expected outcome. Without reserving resources or issuing a valid commitment, preview is not proof that promo uses remain at order placement time.

### 4.1. What can change after preview

- The user modifies the cart, address, or quantities.
- Product prices or promotion terms change.
- Someone else consumes the remaining quota of the code.
- The code expires or is revoked.
- The account is locked or loses access to the cart.

The server must load authoritative facts and apply the right contract at order placement. Do not simply accept `discountAmount` or `validated=true` back from the client.

### 4.2. Holding a price and repricing are different contracts

**Estimated price:** preview makes no commitment. At order placement, the server recomputes from current valid facts; if they differ from what the user confirmed, request reconfirmation per policy.

**Guaranteed price:** the server issues a quote with an explicit version, object, scope, expiration, and conditions. If the quote needs to hold quota, that reservation must have a real mechanism. When using the quote, verify it is still valid and matches the cart/action; do not infer from a signature that all related resources were reserved.

Both models can be valid. Bugs appear when the UI promises a guaranteed price while the backend only stores an estimate, or when a quote for an old cart is used to place a new cart.

## 5. A workflow often has multiple use times

There is no need to seek a single `T_use` for the entire system. List each step that creates a new obligation or grants a new right.

| Workflow | Use points to distinguish | Policy questions |
|---|---|---|
| Order with promo code | Reserve code use, commit price, accept payment | At which step must the code be unexpired? How long is the use held? |
| Disbursement approval | Record vote, reach quorum, accept for execution, transfer funds | Which conditions freeze after approval, which must be rechecked? |
| Document download | Issue grant, issue URL, start content request, resume | Does losing permission after grant issuance block new download attempts? |
| Import | Upload, preview, approve revision, apply each unit | Is upload-time permission sufficient for apply-time? |
| Attachments | Attach to dossier, approve version, use dossier in decision | Does changing content invalidate prior approval? |
| File deletion | Accept request, revoke read access, delete object/version | At which step must retention conditions hold? |

One step may grant permission to the next step only within a narrow scope. Permission to create a job does not automatically grant permission to receive data later. Approving one version does not automatically approve content swapped under the same ID.

### 5.1. Admission is not always the final effect

If a service's `T_use` is when it accepts a durable intent, that service's guarantee may only be “the intent was validly accepted”. It does not automatically prove an external system will use current permissions when executing minutes later.

To protect the external step, an additional use point must be defined at the executing component, or a durable authorization with explicit conditions must be granted. This is a business and protocol choice, not just renaming a timestamp.

## 6. Choosing the post-check validity model

### 6.1. Rechecking current permission at each new use

This model fits when permissions must reflect current state. For example, each new request to download a portion of a document must check policy permissions, even if a grant was issued earlier.

Clarify whether “new use” means each HTTP request, each download session, or each processing batch. A stream currently sending bytes and a new Range request may have different revocation guarantees.

### 6.2. Committed snapshot or authorization

A valid decision can create a right or obligation held within a defined scope. For example, a committed reservation allows an order to hold a promo use during the payment window, even if the code stops accepting new orders.

To use this model, you need a trustworthy authorization/reservation object bound to the exact recipient, resource, version, operation, expiration, and revocation rules. A boolean `wasChecked=true` cannot serve as a complete business commitment.

Revoking a code for new orders and canceling existing reservations are two different actions. If policy allows revoking existing reservations as well, later steps must participate in checking that state.

### 6.3. Continuous validation or staged checks

Some long-running tasks need checks at defined continuation points, such as before each import unit or before each new download request. Holding database locks for minutes is not necessary to achieve this.

If running tasks must also be stopped, appropriate cancellation/fencing/gateway mechanisms are needed. Bytes already sent or effects already executed cannot be recalled merely by the next check.

### 6.4. Avoid mixing models unintentionally

Do not claim “losing permission immediately blocks all new uses” while the distribution endpoint accepts live signed bearer URLs without rechecking. Do not claim “price is locked” while payment silently recalculates discounts from the current promo code.

Endpoint names, UI messages, domain states, and tests must all reflect the chosen contract. An intentional exception must be modeled explicitly; exceptions arising from caches or delayed queues are sources of vulnerabilities.

## 7. Wall-clock time and business ordering

### 7.1. Choosing an authoritative time source

The client may send `checkedAt` or `requestedAt`, but must not decide when a code is valid. The server needs a policy-approved time source with appropriate precision and skew handling.

In a contended transaction, reading `now` before waiting for a lock can make the value stale by the time it reaches the decision point. If the contract requires evaluation at admission after protecting facts, read the time right at that point—do not reuse time from the controller or a pre-created message.

Some database time mechanisms return a timestamp bound to transaction start or statement start, rather than real-time on every call. When implementing, verify the semantics of the time source in use; do not assume all functions meaning “now” behave identically.

### 7.2. Expiration boundary conventions

For example, policy may stipulate:

```text
validFrom <= decisionTime < expiresAt
```

At exactly `expiresAt`, the right is no longer accepted for a new admission. Choose consistent storage and comparison precision; do not compare seconds in one place and milliseconds in another, creating hard-to-explain windows.

Use a time representation with an explicit timezone convention. If the business says “until end of day in a local timezone”, translate that rule into a boundary timestamp in the specified timezone; do not rely on dates from the user's machine producing the same result.

### 7.3. Checking before expiration does not guarantee committing before expiration

Suppose admission checks at 09:59:59.900, the code expires at 10:00:00, and the transaction commits at 10:00:00.100. Under the check-at-admission contract stated above, the order can still be valid if the transaction completes; policy does not require committing before expiration.

If the true requirement is “commit must occur before expiration”, a code-level time comparison before commit does not prove that. Appropriate mechanisms and commit/deadline semantics at the authoritative system are needed, or the contract must be adjusted. Do not label check time as commit time to mask the gap.

Similarly, sending a payment before expiration does not prove the payment gateway executes before expiration. Define which party evaluates expiration and which event that party recognizes.

### 7.4. Arbitration order differs from timestamp order

Revocation and usage can be arbitrated via the same lock or atomic mechanism. The resulting decision order is then more reliable than comparing two timestamps from two services that may have clock skew.

A monotonic clock is useful for measuring wait intervals within a single process, but is not a shared expiration authority across machines. Do not use latency-measuring time as business validity time.

## 8. Binding checks to the use point with enforcement mechanisms

Correctly defining `T_use` is only the first step. You must ensure that changes invalidating conditions cannot slip in between check and use decision in violation of the contract.

| Mechanism | What it can protect | Limitations to watch |
|---|---|---|
| Locking relevant facts | Keeps checked state stable during transaction | Does not stop time from passing; does not auto-lock external services |
| Conditional update / CAS | Only one party uses the exact source state or version | Does not cover conditions outside the predicate/protocol |
| Immutable snapshot | Binds usage to exact committed content | Does not prove current permission or resource availability |
| Reservation | Holds quota/resources by object and expiration | Must actually arbitrate resources, with expiration/release rules |
| Scoped grant/authorization | Passes a defined right to a later use step | Revocation effectiveness depends on enforcement at execution point |
| Idempotency and ledger | Recognizes already-committed uses on retry | Does not replace authorization or conditions for a new use |

### 8.1. Conditional quota update example

After protecting the right facts and determining the admission point per policy, an update can carry conditions such as:

```sql
UPDATE promotion_budget
SET reserved_uses = reserved_uses + 1,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND promotion_id = :promotion_id
  AND enabled = TRUE
  AND version = :expected_version
  AND reserved_uses < total_quota
  AND valid_from <= :admission_time
  AND :admission_time < expires_at;
```

This SQL illustrates only the promotion budget portion, not the entire checkout. `admission_time` is determined by an authoritative system under the chosen contract, not client-supplied time. If the transaction waited for a lock, do not reuse a time read before waiting.

Only when exactly one row is updated is the use considered acquired under those predicates. Per-customer limits, product conditions, cart permissions, and committed price must still be protected within the same decision unit. Do not read customer quota separately and allow concurrent transactions to exceed that limit.

If order creation or reservation recording fails, the quota update must also roll back. If the update count is 0, do not strip the version/time predicates and rerun an unchecked increment.

### 8.2. Checked content must be the used content

Locking quota does not prevent the client from swapping the cart. Check cart revision, quote reference, and scopes required by policy. If a dependency such as price or product group changes without changing the parent version, you need versions/locks/snapshots for that dependency.

An `approved=true` flag or a signature on an ID alone is insufficient if the content under the ID can still change. Bindings must cover the exact facts that form the business decision.

## 9. Java pseudocode for a use point at admission

The following snippet is pseudocode, not runnable implementation. It adopts the contract: **code expiration is evaluated using authoritative time at protected admission; the code use and committed price take effect only if the transaction commits**. This is not a guarantee of committing or paying before code expiration.

Assumptions:

- Cart, quota, reservation, order, ledger, and outbox share the same database.
- Permission facts, promotion terms, and pricing are protected by appropriate locks/versions/snapshots.
- Flows changing permissions, policies, and releasing reservations participate in corresponding synchronization mechanisms.
- No payment service calls occur inside this transaction.

```java
OrderReceipt placeOrder(
        AuthenticatedPrincipal principal,
        VerifiedTenantContext tenant,
        PlaceOrderCommand command) {

    return transactions.required(() -> {
        AuthorizationContext authority = access.protectCurrentCheckoutFacts(
            principal, tenant);
        Cart cart = carts.lockByTenantAndId(tenant.id(), command.cartId());
        access.requireCanCheckout(principal, cart, authority);

        CommandClaim claim = commands.claimOrLoadWithinTransaction(
            tenant.id(), principal.id(), "PLACE_ORDER",
            command.idempotencyKey(), fingerprints.forCheckout(command));

        if (claim.alreadyCommitted()) {
            return claim.authorizedReceipt();
        }

        cart.requireOpenAtRevision(command.cartRevision());
        Promotion promotion = promotions.lockByTenantAndId(
            tenant.id(), command.promotionId());
        promotion.requireVersion(command.promotionRevision());
        CustomerUsage usage = usages.lockOrCreateWithinTransaction(
            tenant.id(), principal.id(), promotion.id());

        AgreedTerms terms = pricing.buildFromProtectedData(cart, promotion);
        pricing.requireMatchesConfirmedTerms(command.confirmedTermsReference(), terms);
        eligibility.requireProtectedNonTemporalConditions(
            principal, cart, promotion, usage, authority);

        // Policy expiration evaluation point, taken after relevant lock waits.
        Instant admissionTime = timeAuthority.readForAdmission();

        boolean reserved = promotions.reserveOneIfEligibleAt(
            promotion, usage, admissionTime);
        if (!reserved) {
            throw new PromotionNotApplicable();
        }

        Reservation reservation = reservations.createForOrderAttempt(
            cart.id(), claim.operationId(), promotion.id(),
            admissionTime, terms.reservationDeadline());
        usage.recordReservedUse(reservation.id());
        usages.save(usage);

        Order order = orders.createAtAgreedTerms(
            principal.id(), tenant.id(), cart, terms, reservation);
        cart.markOrdered(order.id());
        carts.save(cart);

        audit.appendOrderAdmitted(order, admissionTime, promotion, reservation);
        outbox.appendOrderAccepted(order.id(), claim.operationId());
        OrderReceipt receipt = receipts.from(order);
        commands.complete(claim, receipt);
        return receipt;
    });
}
```

`readForAdmission` must have well-defined semantics and be implemented accurately against the real time source. In the example, that timestamp represents the milestone chosen by policy to check expiration; it must not be labeled as commit time. Steps after admission must not unlock and alter decision content before the same transaction ends.

`reserveOneIfEligibleAt` must protect total quota and corresponding time/state conditions. Per-customer quota is checked on an arbitrated usage record, not an out-of-transaction count. Lock/claim methods must enforce real constraints and database contention handling.

Order pricing comes from authoritative `AgreedTerms`, not client-declared amounts. A terms reference from preview may only be used if content and confirmed pricing model still match; preview itself does not hold quota.

If the code cannot obtain suitable time, protect permission dependencies, or persist the reservation, it must not report promo usage success. If the transaction rolls back, no reservation succeeded; if it committed and the response was lost, reconcile the ledger rather than reserving another use.

## 10. Use points with queues or external services

### 10.1. Time inside a message is not current permission

A message containing `validatedAt` only describes a prior check. The worker must know whether it is receiving:

- A request that must be rechecked at execution time.
- Or a durably granted obligation/authorization with specific scope and usage conditions.

Do not assume the latter solely because the message came from an internal service. A worker's credentials grant infrastructure access; business authority still requires a proper basis.

### 10.2. Checking right before a network call still leaves a gap

```text
Service A checks permission is valid.
Permission is revoked.
Service A sends request to service B.
Service B executes using A's infrastructure credentials.
```

Merely adding a `checkPermission()` call right before the network call does not create atomicity across two services. If current permission is required at B, B or an authoritative gateway must participate in an appropriate checking/arbitration mechanism.

If the design uses a committed authorization, B must check the exact authorization, action, object, version, expiration, and reusability. The actual validity/revocation window must then be disclosed; do not call it instant permission checking if it does not meet that standard.

### 10.3. External effects must have their own confirmation point

Outbox connects local commit to send intent, but does not prove the effect at the destination. Use a stable operation ID, destination-side idempotency when available, and an unknown state when responses are lost.

For payments on orders with committed pricing, policy must clarify whether a valid reservation suffices or additional conditions apply at payment intake. Do not blindly reapply all promo rules and break a validly granted price commitment.

## 11. Revocation, expiration, and continuation points

### 11.1. Revocation before use point

If the contract requires current permission, a revocation taking effect before the arbitrated use point must block the action. To prove this, revocation and usage need a shared appropriate ordering mechanism.

For example, both lock the relevant guard, then update permission or accept the action within a transaction. If only the usage path locks the object while revocation freely updates the permission table, the guarantee can still be broken.

### 11.2. Revocation after use point

Once an obligation has been validly accepted, revocation may block only new admissions or also invalidate pending obligations, depending on policy.

For an order with held pricing, a separate reservation cancellation action may be needed. For a file whose bytes have been sent, bytes the user already received cannot be recalled. For an external task already accepted by the destination, a stop-request or compensation workflow may be necessary.

Do not flip state to `REVOKED` and conclude all prior effects were undone. Explicitly document the scope that the change actually controls.

### 11.3. Expiration is not a data lock

Time continues to pass while a transaction holds locks. A lock protecting a record from mutation does not keep a grant unexpired.

Therefore, obtain and check time at the policy-chosen point. If a task has multiple new use points, each point must have corresponding conditions. If policy permits continuing a session admitted before expiration, that is an explicitly defined right—not an accidental omission of expiry.

## 12. Retries must not arbitrarily redefine use time

### 12.1. Replaying a committed use

If order placement already committed, retrying the same command returns the receipt subject to current view permissions without reserving another promo use. The original admission timestamp still describes the original decision; do not overwrite it with retry time to make history look like a new use.

Permission to view a receipt and permission to execute a new operation are two different decisions. Do not skip checking whether the account is currently locked or no longer allowed to view the order just because a receipt exists.

### 12.2. Retrying a rolled-back transaction

If it is certain the transaction had no effect and policy permits retrying, that is a new evaluation. It needs fresh facts and appropriate time at the new admission point; the promo code may have expired while waiting to retry.

Do not reuse `admissionTime` from a rolled-back transaction to keep accepting a code past expiration. If the business wants to preserve retry rights, there must be a real durable reservation or grant, not an in-memory time variable.

### 12.3. Unknown outcomes

A post-commit timeout can hide an existing order and reservation. Query the command/operation from an authoritative source before deciding to claim a new use. A stale replica read is insufficient to conclude no effect occurred.

An idempotency key alone is also insufficient if the caller swaps keys to reorder the same cart. Cart state, business operation identifier, and related constraints must prevent accepting the same intent twice when the system allows only once.

## 13. Testing the use point definition

Tests must prove the written contract, not merely prove “the check function was called again”. Prepare a controllable clock at the time authority layer, versioned data, and pauses at transaction boundaries.

| Scenario | Expected outcome under this lesson's admission model |
|---|---|
| Valid preview, order placed after expiration | Does not use preview to bypass new admission conditions |
| Valid at request arrival, expires while waiting for lock | Uses time after protecting facts; does not use old `now` |
| Admission time equals `expiresAt` | Does not accept new use per defined interval |
| Admission before expiration, commit after expiration | Can be accepted if transaction commits, matching check-at-admission contract |
| Transaction rolls back after incrementing quota | No mismatched reservation/order/successful use remains |
| Retry rolled-back transaction after expiration | New admission evaluation; does not reuse old time |
| Response lost after commit, retry after expiration | Does not create extra use; returns original receipt per current view permission |
| Cart modified after preview | Detects mismatched revision/terms; does not apply old cart discount |
| Price or product group changes | Locks/versions/snapshots protect exact dependencies required by policy |
| Two users race for last promo use | Only allowed number of uses accepted; does not rely on two valid previews |
| Same customer races personal limit | Individual quota is not exceeded even when total quota has room |
| Permission revoked before arbitrated admission | Does not create order with old permission |
| Revoked after reservation created | Behavior follows policy on existing reservations, no guesswork |
| Queue holds work too long | Worker does not treat check time in message as current permission |
| Grant expires between two content requests | New request obeys chosen use point for download model |
| External service executed but response timed out | Preserves/reconciles unknown outcome, does not re-execute with new key |
| Client spoofs `requestedAt` or `validatedAt` | Does not alter time source or validity decision |

### 13.1. Controlling both time and concurrency properly

Place a barrier so the request waits for a lock, advance the clock past expiration, then let it proceed. If the implementation read `now` in the controller, the test will catch it accepting a new admission with stale time.

For quota, use two independent transactions/connections competing for the same use. For revocation, test both orderings: revocation arbitrated first, and admission arbitrated first. Results must follow the contract, not which thread happened to log first.

Do not use random `sleep` as primary proof. If only the Java clock is faked while real conditions use the database clock, the test has not controlled the authoritative time source.

### 13.2. Also verify what is allowed to continue

TOCTOU defense does not mean every subsequent change must fail the task. Also test that a validly committed price continues to be honored, or that a session allowed to continue under policy does not have its rights altered outside the contract.

What needs protection is the defined boundary of rights and obligations. Rechecking too late, on the wrong object, or under a different policy can also cause business logic errors.

## 14. Auditing to prove the exact use point

A decision record may need:

```text
subjectId, tenantId, action
objectId, objectRevision, policyRevision
operationId, reservationId or grantId
usePointKind = CHECKOUT_ADMISSION
decisionTime, timeAuthority
conditionsEvaluated, decisionOutcome
committedResultReference
```

Record timestamps according to exact semantics. `decisionTime` must not be renamed to `committedAt` if it is only condition evaluation time. When recording commit observation or audit ingestion time, name it to reflect observation scope and do not treat it as external effect time.

Distinguish preliminary decisions, admissions effective via commit, destination-confirmed effects, and unknown outcomes. A “coupon valid” log from preview is not proof a code was validly used to create an order.

During investigations, correlate using versions, operations, and reservations—not timestamps alone. Do not log tokens, cookies, signed URLs, or full sensitive payloads just to prove a condition was checked.

Signals worth monitoring include repeated use of old previews, commands attempting mismatched revisions, long pre-admission wait times, post-expiration retries, out-of-scope quote usage, and unreconciled external effects. They help locate misdefined or misimplemented use points.

## 15. Exercise: turning a vague requirement into an executable contract

A system currently has the rule “a promo code must be valid when used”. The preview API returns `valid=true`; the client caches that result. The order placement API can wait several seconds for locks, while payment is executed by a worker minutes later. On timeout, the client retries with a new key.

Answer and design:

1. Does preview make any commitment or is it only an estimate?
2. Which event is the code's use point: reserving a use, creating an order, payment intake, or another event?
3. Which conditions must be current, and which are fixed in a quote/reservation?
4. Which time source evaluates expiration, and does the validity window include the exact expiration instant?
5. If expiration occurs while waiting for locks or after admission before commit, which outcomes are allowed?
6. How are code uses, reservations, pricing, and orders committed atomically?
7. How does retrying after rollback differ from retrying after a commit whose response was lost?
8. What does the system prove at the external payment step, and what still requires reconciliation?

After choosing your answers, write invariants, state transitions, time predicates, and corresponding tests. Do not start by adding a `checkedAt` field and considering the requirement clear.

A satisfactory design must be able to answer: **“At which event does the system actually use this permission or condition, and which mechanism guarantees that decision matches the committed content, time, and scope?”** The answer must live in the business contract and execution boundaries, not just in a timestamp.
