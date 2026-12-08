# Protect Logic Flows, Not Just Request Rate Limits

Rate limiting helps cap the number of requests within a time window, yet it does not prove a user is performing valid business operations. An attacker can call APIs slower than the threshold and still abuse the process: applying discount codes multiple times, placing and canceling orders in bulk, submitting repeated refund requests, receiving OTPs continuously across multiple accounts, or calling the final step of a workflow without completing mandatory prerequisites.

Therefore, API security must protect the **logic flow**: step ordering, valid states, transition conditions, business limits, relationships between objects, and the cumulative impact of multiple requests. An individual request may be syntactically valid, authenticated, and within rate limits, yet a sequence of requests can still produce an outcome the business forbids.

In this lesson, flow protection is treated as a combination of authentication, authorization, state machines, business invariants, context-aware quotas/velocity, anti-replay, concurrency control, automation detection, and behavioral monitoring. The goal is to ensure every step of a process is valid across the entire business lifecycle.

After this lesson, readers can:

- Distinguish request-layer rate limiting from business-layer limits and conditions.
- Model processes using states and permitted state transitions.
- Protect business invariants such as inventory, limits, coupon usage counts, and refund eligibility.
- Design quotas/velocity rules by user, tenant, device, resource, and action.
- Prevent replays, duplicate requests, race conditions, and step-skipping in workflows.
- Test abusive behavioral chains even when every individual request returns success.

## 1. Why is rate limiting not enough?

Rate limiting typically answers the question: "How many requests is an identity or caller source allowed to send within a period?" It is useful for reducing brute force, spam, scraping, and resource exhaustion. However, it does not fully answer business questions:

- Does the user have permission to perform this action on this object?
- What state is the object currently in? Is transitioning to the new state valid?
- Has the user already exhausted their limit or entitlement?
- Has this operation already been executed previously?
- Was the mandatory sequence of steps completed in the proper order?
- Does the cumulative impact of multiple requests exceed business limits?
- Is this request competing with another request to consume the same resource?

For example, an API allows at most 10 requests/minute per IP. A bot can use multiple IPs or call 1 request per minute to create hundreds of accounts and claim promotions. Every request stays below the rate limit threshold, yet the business rule "each new customer receives only one offer" is broken.

| Control | Primary question | Example |
|---|---|---|
| Rate limit | Is request frequency too high? | Maximum 30 endpoint calls/minute |
| Business quota | Is any entitlement/resource allocation remaining? | Each customer can use only one coupon |
| Velocity rule | Is a behavior repeating abnormally over time? | One account creates 20 orders in 5 minutes |
| State machine | Is the action valid in the current state? | Cannot ship an order before packing |
| Business invariant | Does the global condition still hold after the operation? | Never oversell inventory |
| Idempotency | Does a resent request create duplicate effects? | One payment key creates only one transaction |
| Authorization | Does the subject hold rights on the object and action? | Only order owner or assigned staff can cancel |

These layers complement one another. A secure API must select the right control layers for each risk and enforce them on the server.

## 2. Analyzing workflows and assets to protect

Before writing middleware or choosing anti-bot tools, describe the business process end-to-end. For each step, identify:

1. Who initiates the step: end user, employee, service, or background job?
2. Which objects are read or mutated?
3. What are the current state and next state?
4. Which preconditions must hold?
5. Which resources or entitlements are consumed: money, inventory, coupons, attempt counts, quotas, reward points, or staff time?
6. If the request is resent, times out, or runs concurrently, what should the outcome be?
7. Are there any approval, additional verification, or separation-of-duties steps?

Example order placement flow:

```mermaid
flowchart TD
    A[Shopping cart] --> B[Verify price and inventory]
    B --> C[Place order]
    C --> D[Await payment]
    D --> E{Payment succeeded?}
    E -->|Yes| F[Paid]
    E -->|No| G[Payment failed or expired]
    F --> H[Packing]
    H --> I[Shipping]
    I --> J[Completed]
    F --> K{Cancel/refund requested?}
    K -->|Eligible| L[Refunding]
    K -->|Not eligible| F
```

Not every state transition is allowed from every point. For instance, a completed order cannot revert to `PENDING_PAYMENT`; an order in transit cannot be canceled like an unpaid order if the process requires retrieving the goods first. These state transitions must be enforced at the business service, not only on the frontend.

## 3. Using state machines to lock step order

A state machine defines valid states and allowed state transitions. Each request must verify the current state, requested action, and transition conditions.

Order example:

| Current state | Action | Next state | Conditions |
|---|---|---|---|
| `DRAFT` | `submit` | `PENDING_PAYMENT` | Valid cart, price calculated server-side |
| `PENDING_PAYMENT` | `payment_succeeded` | `PAID` | Provider verifies transaction and amount |
| `PENDING_PAYMENT` | `expire` | `EXPIRED` | Payment deadline elapsed |
| `PAID` | `pack` | `PACKING` | Inventory reserved and staff authorized |
| `PACKING` | `ship` | `SHIPPED` | Valid shipping details present |
| `SHIPPED` | `deliver` | `COMPLETED` | Delivery proof present per policy |
| `PAID` | `request_refund` | `REFUND_PENDING` | Order eligible for refund |

A request like `POST /orders/42/ship` must not be accepted merely because the caller has permission to hit the endpoint. The server must check that the order is in `PACKING`, the caller has rights on the order, goods are packed, and shipping conditions are met.

Example service method:

```java
@Transactional
public OrderResponse ship(UUID orderId, ApiPrincipal actor) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(OrderNotFoundException::new);

    authorizationService.requireCanShip(actor, order);
    order.requireStatus(OrderStatus.PACKING);
    order.requirePackageReady();

    order.ship(clock.instant());
    return mapper.toResponse(order);
}
```

`requireCanShip` checks function and object permissions; `requireStatus` and `requirePackageReady` check flow rules. Both checks and updates must be protected against concurrent requests. A controller checking only the `warehouse:write` role without checking order status can still allow out-of-order calls.

### 3.1. Do not trust client-declared states

Clients must not submit target states directly for the server to persist:

```json
{
  "status": "COMPLETED",
  "paid": true,
  "approved": true
}
```

Clients should send meaningful commands such as `submit`, `cancel`, or `requestRefund`. The server determines the next state from current state, verification results, and policy. Fields like `paid`, `approvedBy`, `shippedAt`, or `balance` must be generated from authoritative sources.

### 3.2. Protecting indirect state-transition paths

Primary endpoints are not the only things changing state. Payment webhooks, timeout jobs, admin tools, message consumers, and batch imports can also mutate objects. All of them must share the same state transition rules or an authoritative domain service. If a webhook can change `PENDING_PAYMENT` to `PAID`, it must verify the signature, merchant/account, order reference, amount, currency, and transaction status before transitioning.

## 4. Protecting business invariants

A business invariant is a condition that must always hold before and after every operation, even under concurrent requests. This is a critical defense layer because an individual request can look valid while the combined effect violates business rules.

Examples:

- Sold quantity must never exceed allocatable inventory.
- Balances must never go negative if the product does not allow overdrafts.
- A coupon must never be used beyond its usage limit or outside its validity window.
- A payment must never be recorded multiple times.
- Total refunded amount must never exceed collected amount minus prior refunds.
- A user must never hold more accounts/promotions than policy permits.
- An approval request must never be self-approved by its creator if the process requires separation of duties.

Do not read a value, check it in Java, and then write later in a separate statement. Two requests can read the stale value simultaneously and both pass the check. Use transactions, locks, optimistic locking, database constraints, or conditional update statements to ensure atomic invariants.

Example of reserving inventory using a conditional statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity,
    reserved_quantity = reserved_quantity + :quantity
WHERE product_id = :productId
  AND available_quantity >= :quantity;
```

After the statement, inspect the affected row count. If it is 0, inventory is insufficient or the product is unavailable; do not create an order in an inventory-reserved state. If multiple products are involved, handle all within one transaction or have a clear compensating mechanism to avoid holding partial stock when the order fails.

For example, coupons need unique constraints or conditional updates by user/campaign, rather than checking `usedCount < maxUses` in the application layer and incrementing a counter afterward. Data constraints must protect against concurrent requests.

## 5. Business-context quotas and velocity rules

Rate limits typically rely on IP or endpoint. Business quotas should rely on the object and entitlement being consumed. Depending on the flow, you can combine:

- **By user:** newly created orders, OTP sends, password reset requests.
- **By tenant/organization:** member accounts, total storage, exports, or total transaction value.
- **By resource:** coupon redemptions, payment attempts per order, refund requests.
- **By device/session:** account creation rate, identity changes, or claiming entitlements from the same device.
- **By IP/network:** detecting automated sources, scanning, or brute force.
- **By payment instrument/shipping address/anti-fraud identifier:** detecting requests split across multiple accounts.

Do not rely on a single key. IP rate limits can falsely block users behind shared NATs; user-based limits can be bypassed by creating multiple accounts. Combine multiple signals, set risk-appropriate limits, and monitor false positives.

### 5.1. Distinguishing quotas from rate limits

| Example | Rate limit | Business quota |
|---|---|---|
| Sending OTP | Max 5 requests/minute | Max 10 OTPs/day per phone number per policy |
| Creating orders | Max 20 requests/minute | Cap on unpaid orders or daily total value |
| Coupons | Limit coupon-check requests | Each user may redeem once and campaign has a total cap |
| Exports | Limit requests/minute | Cap on exported rows/volume per tenant |
| Refunds | Limit endpoint/minute | Total refunded never exceeds collected amount and policy limits |

Quotas should be recorded in consistent storage with explicit scope keys and cycles. When a quota is exhausted, the API returns a stable business error; do not return `429` alone if the cause is an exhausted entitlement. You can use `409 Conflict` or `422` per contract, while `429` fits when request frequency limits are exceeded.

### 5.2. Velocity rules and anomaly detection

Velocity rules examine frequency and action sequences across one or more dimensions. Examples:

- One user creates multiple accounts within a short period.
- Multiple users share the same payment instrument or shipping address to claim promotions.
- One account tries multiple payment methods on the same order.
- A coupon is probed from many accounts and then redeemed in rapid succession.
- One account repeatedly creates, cancels, and re-places orders to hold inventory.

Not every anomaly should trigger an immediate block. Depending on risk level, the system can require additional verification, apply temporary throttling, route to review, or reject. Rules need reasons, durations, and tuning capability to avoid locking out legitimate users.

## 6. Anti-replay and duplicate requests

Clients can retry on timeouts, dropped connections, or missing responses. Attackers can also replay an observed request. For operations creating transactions, issuing refunds, changing states, or consuming entitlements, define which requests are permitted to execute once.

### 6.1. Idempotency keys

For operations such as creating a payment or submitting an order, the client sends a unique key for the business intent:

```http
POST /api/payments HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 7d5e3c80-7f5a-4d77-9a90-3b0ef6fdbf91
Content-Type: application/json

{
  "orderId": "ORD-200",
  "paymentMethodId": "PM-18"
}
```

The server stores the key scoped to caller/tenant, action, request fingerprint, and outcome. When receiving the same key again:

- If the request fingerprint matches and it completed, return the stored result.
- If the request is processing, return an in-progress status or instruct the client to retry per contract.
- If the same key has a different payload, reject due to conflict.
- If the key retention period expired, handle per explicit policy; do not ambiguously reuse old keys.

Keys must be scoped to subject or tenant and endpoint/action. Do not use a client-chosen key as proof of authentication or access rights. The server must still validate authorization, business invariants, and quotas.

### 6.2. Nonces, timestamps, and webhooks

For webhooks or digitally signed requests, verify the signature over the exact raw payload, ensure the timestamp is within the acceptance window, and check that the nonce/event ID is unprocessed. Store event IDs with a unique constraint to stop the same event from being applied multiple times. A valid signature does not prevent replay if the system does not record processed events.

Do not use a timestamp alone as an anti-replay mechanism: two identical requests can arrive within the same time window. A unique identifier and persisted processing state are required.

## 7. Controlling concurrent updates and race conditions

A flow can be abused when multiple concurrent requests pass a condition simultaneously. For example, a coupon has one redemption left, yet two requests both read `remainingUses = 1`; both see availability and both apply the coupon.

Control methods:

- **Optimistic locking:** use a version column; updates succeed only if the version has not changed.
- **Pessimistic locking:** lock rows or resources inside a transaction when contention is high and lock duration is short.
- **Conditional updates:** combine condition and mutation in one SQL statement, checking affected row counts.
- **Unique constraints:** prevent one subject from claiming an entitlement multiple times, e.g., unique `(campaign_id, user_id)`.
- **Idempotency records:** guarantee one business intent produces one outcome.

Example constraint for coupons:

```sql
CREATE UNIQUE INDEX uq_coupon_redemption_per_user
ON coupon_redemptions (campaign_id, user_id);
```

This constraint enforces the rule of one coupon redemption per user even under concurrent requests. If policy allows multiple redemptions per order, the key must reflect the right scope such as `(campaign_id, user_id, order_id)`.

For multi-service flows, local database transactions cannot guarantee the entire workflow alone. Use sagas or workflow orchestration to track completed steps and execute compensation if a later step fails. For instance, if inventory was reserved yet payment failed, release the reservation in a separate idempotent operation. Do not assume a rollback in the payment service automatically rolls back the inventory database.

## 8. Additional verification and separation of duties

Some high-impact operations require extra verification steps or approvers. Examples:

- Changing email/phone requires verifying the new channel.
- Changing password or disabling MFA requires re-authentication (step-up authentication).
- Transfers above thresholds require additional confirmation or two-person approval.
- Employees creating refund requests cannot self-approve those requests if policy requires separation of duties.
- Modifying admin roles requires dedicated actor permissions and full auditing.

Do not check only a `role=ADMIN` claim. Check action permissions, objects, value limits, state, recent verification methods, and separation-of-duties rules. For two-person approvals, requester and approver must be distinct subjects per policy; this check must be enforced on the server inside a transaction.

Additional challenges must bind to the right user, right action, right object, and have an expiration. Do not accept an OTP used for another action or a stale verification step for a new transaction.

## 9. Anti-automation and workflow abuse prevention

Bots can execute valid steps at near-human speeds or distribute across many IPs. Therefore, anti-automation must combine signals and flow rules:

- Track action sequences: create account → verify → claim offer → place order → cancel order.
- Evaluate velocity and volume across multiple keys: account, device, IP, phone, payment instrument, tenant, and resource.
- Use challenges/risk-based verification on high-value or anomalous steps; do not rely on challenges on every request as the sole defense.
- Limit attempt counts and enforce cooldowns on OTPs, password resets, verification codes, coupons, and payment methods.
- Detect creating multiple accounts sharing signals or splitting behaviors to evade quotas.
- Provide review/hold mechanisms for high-risk transactions rather than auto-rejecting every unusual case.
- Protect pre-action lookup endpoints, such as coupon validation or account existence checks, since they can be used for enumeration.

CAPTCHA can raise the cost of automation, yet does not replace authentication, authorization, quotas, state machines, or business invariants. Attackers can hire CAPTCHA solvers or hit the API directly.

## 10. Webhooks, callbacks, and external event sources

Payment, shipping, or partner webhooks can trigger critical state changes. Never trust a payload merely because it arrives at a callback endpoint.

Before applying an event:

1. Verify the signature per the provider's specification, using the exact raw body and corresponding secret/public key.
2. Check timestamp or validity window if the provider supports it.
3. Verify the event ID has not been processed and store it idempotently.
4. Cross-check merchant/account, order reference, amount, currency, and transaction status against system records.
5. Verify the current state transition is valid; late or out-of-order events must be handled per policy.
6. Only after verification should side effects such as shipping, awarding points, or unlocking resources be triggered.

For example, a `payment.succeeded` webhook should not automatically set any order to `PAID` based solely on `orderId` in the body. Verify the transaction belongs to the right merchant, right order, right amount/currency, and has not already been applied.

## 11. Testing logic flows with action sequences

Unit tests per endpoint are necessary yet insufficient. Flow bugs often appear only when multiple requests are called in a specific sequence or run concurrently. Design tests around end-to-end scenarios.

| Scenario | Request sequence | Expected result |
|---|---|---|
| Skip payment step | Create order → call ship while unpaid | Rejected, order state unchanged |
| Reuse coupon | Redeem same coupon twice | Applied only per quota; subsequent attempt rejected or idempotent result returned |
| Race last coupon | Two concurrent requests use the final redemption | Only one request consumes successfully |
| Replay payment | Resend same payment request/event | Never creates a second transaction or credits funds twice |
| Cancel after delivery | Ship → deliver → cancel | Rejected or routed to appropriate return process |
| Exceed limit | Send requests slowly under rate limit yet total exceeds daily quota | Business quota blocks |
| Split accounts | Multiple accounts share a payment instrument to claim promotions | Risk/eligibility rules handle per policy |
| Forge state | PATCH `status=COMPLETED` | Cannot alter state directly |
| Out-of-order webhook | `succeeded` arrives after transaction was refunded | Does not resurrect closed state |
| Approver equals requester | User creates and self-approves request | Rejected per separation of duties |
| Retry on timeout | Resend with same idempotency key | Single business outcome |
| Mid-saga failure | Stock held successfully, payment fails | Reservation released exactly once |

### 11.1. Concurrency testing

For critical invariants, run multiple concurrent requests against the same fixture. Do not assert only that one response succeeded; inspect the final aggregate state. For example, when one coupon remains, after two concurrent requests there must be exactly one redemption, no negative counters, and no two orders receiving the discount.

### 11.2. Property and state-transition testing

Property-based testing or model-based testing can generate many action sequences. For state machines, verify every accepted sequence obeys the defined transition set and no final state violates invariants. Keep regression tests for every discovered abuse sequence.

### 11.3. Failure and retry testing

Simulate timeouts after database commit yet before the response reaches the client; resend the request and verify no second effect occurs. Simulate duplicate message delivery, repeated webhooks, worker restarts, and downstream service failures mid-flight. These are real-world scenarios that can cause duplicate business effects even without an attacker.

## 12. Business-level monitoring and incident response

Logs and metrics must help operations understand behavior at the flow level, not just count requests. For a critical workflow, record:

- Actor, tenant, object, and action (appropriately minimized identifiers).
- Before/after state and transition outcome.
- Applied quotas/limits and allow/deny decision.
- Idempotency key as a safe identifier or hash; never log tokens.
- Correlation ID linking steps across services and message queues.
- Internal rejection reasons, risk signals, and challenge/approval outcomes.

Track indicators such as failed state transition rates, coupon redemptions by user/tenant/device, repeated order create-cancel cycles, payment retries, refunds/chargebacks, failed OTP attempts, stuck workflows, and failed compensations. Alerts should rely on trends and signal combinations rather than single isolated requests.

When abuse is detected:

1. Restrict or pause only the affected action/resource/actor.
2. Preserve audit trails and correlation IDs for investigation.
3. Inspect generated side effects: money, inventory, coupons, points, notifications, and object states.
4. Revoke or invalidate related tokens/keys if signs of compromise exist.
5. Perform business-level compensation and verify no duplicate effects are created.
6. Add regression tests and tune rules/thresholds once root cause is understood.

## 13. Business flow protection checklist

- [ ] Mapped the workflow, identifying actors, objects, consumed resources, and step conditions.
- [ ] Explicit state machine or state transition rules exist server-side.
- [ ] Never trust client-declared status, price, balance, approval, or entitlements.
- [ ] Every step checks authentication, function permissions, object permissions, and properties as appropriate.
- [ ] Business invariants are protected via transactions, conditional updates, locking, or constraints.
- [ ] Quotas are enforced by user/tenant/resource/entitlement; rate limits have appropriate dimensions.
- [ ] Velocity/risk rules cover repeated or distributed behavioral sequences.
- [ ] Retryable operations have idempotency keys or anti-duplicate mechanisms.
- [ ] Webhooks/callbacks verify signature, event ID, amount, and state before applying.
- [ ] Multi-service workflows have clear sagas/compensation and retry handling.
- [ ] Sensitive actions have step-up authentication or separation of duties where needed.
- [ ] Caches, logs, and audits neither leak data nor bypass policy.
- [ ] Tests cover skipped steps, reordered steps, replays, race conditions, quotas, and failures/retries.
- [ ] Workflow-level metrics/alerts and side-effect remediation procedures exist for incidents.

## Conclusion

Rate limiting controls request frequency; logic flow protection controls what is allowed to happen across the entire business sequence. Model states, validate transition conditions, protect invariants with atomic operations, enforce entitlement-based quotas, and prevent replays/race conditions. When testing with behavioral chains, concurrent requests, and retry/failure scenarios, systems can uncover abuse vectors that single-endpoint checks or basic request limits fail to see.
