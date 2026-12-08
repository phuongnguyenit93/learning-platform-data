# Unrestricted Access to Sensitive Business Flows

An API may properly authenticate users, check permissions on every endpoint, and limit the number of requests per minute, yet still allow someone to automate legitimate operations to harm the business. For example: a script creates thousands of accounts to claim welcome promotions, holds all tickets for an event, repeatedly places and cancels orders, abuses referral codes, or submits multiple refund requests.

These requests may be syntactically valid, use valid tokens, and call the exact endpoints the user is permitted to use. The risk lies in how the system allows a sensitive business flow to be executed at an abnormal frequency, quantity, timing, or scale. This is the issue of *Unrestricted Access to Sensitive Business Flows* (insufficiently controlled access to sensitive business flows).

In the `SECURITY_API_SECURITY` module, API security must be tied to endpoints, data objects, and business flows. Therefore, it is not enough to inspect each request in isolation. The system needs to understand the entire journey from start to the point where value or side effects are generated, define reasonable limits, and detect automation or coordination of multiple requests to abuse business logic.

## Learning Objectives

After this lesson, learners can:

- Identify sensitive business flows and assets that can be abused.
- Distinguish business-flow abuse from authentication, authorization, and unrestricted resource consumption flaws.
- Build a threat model by actor, goal, business step, limit, and business impact.
- Design quotas, velocity limits, and eligibility rules across multiple dimensions instead of limiting by IP alone.
- Protect state transitions, reservations, payments, coupons, referrals, and operations with side effects.
- Combine idempotency, anti-replay, concurrency control, and transactions to prevent duplicate processing or race conditions.
- Use step-up verification, bot mitigation, and risk signals in a way that fits the user experience.
- Test, monitor, and respond to business-flow abuse behaviors.

## 1. What is a sensitive business flow?

A sensitive business flow is a sequence of API operations that can generate value, benefits, costs, or significant changes for the system and users. A single endpoint might not be sensitive, but a combined sequence of operations can create a major impact.

Examples:

| Business flow | Value to protect | Possible abuse behaviors |
|---|---|---|
| Registration and claiming promotions | Promotional budget, customer identity | Creating multiple accounts to claim promotions repeatedly |
| Ticket or seat booking | Limited tickets, seats, fair access opportunity | Bots bulk-holding seats, ticket scalping, or exhausting inventory |
| Checkout and payment | Goods, money, payment limits | Creating many orders, holding inventory, or probing multiple transactions |
| Coupons and referrals | Marketing costs, reward budget | Self-referral, creating account rings, or reusing codes multiple times |
| Voting and reviews | Integrity of results | Automatically submitting numerous votes or reviews |
| Refunds and claims | Money, goods, and support processes | Repeating refund requests or exploiting return policies |
| Appointment scheduling and service booking | Service capacity, specialist schedules | Occupying slots, repeatedly booking and canceling, or holding slots with no intent to use |
| Account recovery or sending OTP | Communication channels and provider costs | Sending bulk messages, spamming, or causing disruption to others |

A flow may include multiple APIs: viewing products, applying coupons, holding inventory, creating an order, paying, confirming, and canceling. If every endpoint is valid on its own, yet the system does not limit the number of holds or promotions per customer, the entire flow can still be abused.

### 1.1. When does a flow require special controls?

Consider increasing protection when a flow has one or more of the following characteristics:

- Generates economic benefits, credits, reward points, access rights, or scarce resources.
- Can send a third party a message or transaction that incurs cost.
- Has hard-to-reverse side effects such as transferring money, issuing tickets, confirming orders, or changing permissions.
- Can be automated at a much lower cost than the value the attacker receives.
- Relies on fairness, uniqueness, or usage limits.
- Has multiple steps where no single step alone can determine the final intent.

Not every endpoint needs a CAPTCHA or strict limits. The level of control should be based on impact, likelihood of abuse, and the cost of falsely blocking legitimate users.

## 2. Distinguishing business-flow abuse from other API flaws

Risk categories may appear together, but they answer different questions:

| Risk category | Primary question | Example |
|---|---|---|
| Authentication failure | Can the caller prove their identity? | Forged token or stolen credentials |
| Broken Function Level Authorization (BFLA) | Does the caller have permission to perform this function? | Regular user calls an administrative endpoint |
| Broken Object Level Authorization (BOLA) | Does the caller have permission on the specific object? | User reads someone else's order |
| Property-level authorization | Is the caller allowed to read/write this field? | User modifies their own `role` or `creditLimit` |
| Unrestricted Resource Consumption | Does the request consume technical resources beyond limits? | Request spawns thousands of CPU- or memory-intensive tasks |
| Unrestricted Access to Sensitive Business Flows | Can an actor automate or repeat a business flow to gain benefits or cause harm? | Creating multiple accounts to claim the same promotion |

Rate limits can help with both resource consumption and business-flow abuse, but they do not fully solve either problem. One request per second may still be too many if the business rule only allows one reward per person. Conversely, someone may send many requests to read public data without causing business abuse, yet still require resource limits.

## 3. Threat model for business flows

Do not start by asking "does this endpoint have a rate limit yet?". Describe the flow and the benefit the attacker wants to achieve.

### 3.1. Mapping the flow

For each sensitive flow, document:

1. **Actor:** regular user, partner, employee, workload, bot, or someone who has compromised an account.
2. **Goal:** obtaining money, coupons, tickets, slots, data, permissions, or inflicting costs on the organization.
3. **Steps:** which endpoints are called, in what order, and which steps can be skipped or repeated?
4. **Assets:** inventory, reward budget, balance, points, limits, booking schedule, or transaction state.
5. **Business rules:** how many times can each person perform it, within what timeframe, and under what conditions?
6. **Decision points:** where does the server check eligibility, reservation, payment, and confirmation?
7. **Impact:** what is the maximum damage if the flow is automated at scale?
8. **Signals:** what data helps distinguish normal behavior from abnormal behavior without over-collecting?

Example coupon claim flow:

```mermaid
flowchart TD
    A[Sign in or create account] --> B[Determine eligibility]
    B --> C[Check coupon quota]
    C --> D[Claim coupon]
    D --> E[Apply coupon to order]
    E --> F[Checkout and payment]
    F --> G[Mark as used]
```

Threat model questions:

- Can one person create multiple accounts?
- Is eligibility based on email, phone number, payment method, address, tenant, or another identifier?
- Can it be claimed multiple times by sending concurrent requests?
- Can a coupon be applied to multiple orders at the same time?
- If payment fails, how is the coupon or quota restored?
- Can user ID, tenant ID, or campaign code be swapped to bypass limits?

### 3.2. Defining business invariants

An invariant is a condition that must always hold true despite concurrent requests, retries, or a service failure. Examples:

- A promotion grants at most one benefit per eligibility identity within a campaign.
- Total tickets sold and currently held do not exceed capacity.
- A coupon cannot be used for two paid orders.
- Total refunded amount does not exceed the collected amount, after accounting for previous refunds.
- A reservation can only be confirmed once and must expire if not completed.
- A referral reward is only issued after the qualifying transaction is genuinely completed.

Invariants must be enforced on the server and at the appropriate storage layer. Merely displaying a "you have already used this offer" message on the frontend does not guarantee that condition.

## 4. Common abuse patterns

### 4.1. Automating a legitimate operation

Attackers use scripts, browser automation, or bots to call endpoints just like a normal client, but at high speed and scale. For example, sending numerous requests to claim tickets or book appointments the moment sales open.

Appropriate controls include business-based quotas, fair queues, limits on active reservations, automation detection, and additional verification when risk is present.

### 4.2. Splitting activity across multiple accounts

If limits are only by `userId`, an attacker can create multiple accounts to claim promotions or book slots. If only by IP, an attacker can use multiple IPs; conversely, many legitimate users may share a NAT or corporate network.

Combine multiple signals and identifiers suited to the business goal. No single identifier always accurately represents "one person." Email, phone number, payment instrument, device, address, or account have different levels of trustworthiness and sensitivity. Eligibility policies, handling of shared-device users, and appeals processes must be clearly defined.

### 4.3. Holding resources without completing the transaction

Bots may create reservations or pending orders to hold goods, tickets, or appointments, and then never pay. If reservations do not expire or have no cap on active holds, real resources are locked out for other users.

The design needs reservations with a TTL, caps on active reservations per principal and campaign, release upon expiry/cancellation, and mechanisms to prevent creating multiple concurrent reservations beyond the limit.

### 4.4. Coupon, referral, and loyalty abuse

Promotional programs often have rules like "once per person," "new customers only," or "only when the order is completed." If the server only checks whether the coupon code is valid, attackers can use multiple accounts, alter request ordering, or fabricate transactions to earn rewards.

Eligibility must be verified server-side at both claim time and redemption time. Rewards should be tied to verified completion conditions, include idempotency, and support clawback/adjustment when a transaction is canceled or fraud is confirmed.

### 4.5. Race conditions and concurrent requests

Two requests arriving nearly simultaneously can both read the "unused" state and both issue the coupon or refund. Checking in the controller before writing is insufficient without atomic guarantees.

Use transactions, unique constraints, conditional updates, or appropriate locking mechanisms to ensure only one request wins. Must be tested with real concurrent requests, not just sequential calls in unit tests.

### 4.6. Bypassing via out-of-order calls or skipping steps

A client might call the confirmation endpoint before the payment endpoint, directly submit `COMPLETED` status, or re-invoke an old endpoint after the flow has ended. The server must validate valid state transitions based on server-stored state, not UI sequence.

### 4.7. Exploiting cost-incurring operations

Sending OTPs, generating reports, sending emails, requesting third-party lookups, or creating verification sessions can incur costs even when no sensitive data is accessed. Apply quotas per user/client/tenant and system-wide budgets; enforce cooldowns and retry limits; only execute side effects after the request passes eligibility and risk checks.

## 5. Designing business-oriented limits

### 5.1. Distinguishing rate limits, quotas, and eligibility

These three control types serve different goals:

| Control | Meaning | Example |
|---|---|---|
| Rate limit | Limits request speed within a time window | Maximum 10 requests/second for a client |
| Quota/velocity limit | Limits total count or total value within a period | Each account can claim only one coupon in a campaign |
| Eligibility rule | Determines whether an actor qualifies to participate in the flow | Only verified customers with a completed order receive a referral reward |

A system usually needs all three. Rate limits stop bursts; quotas control total usage; eligibility ensures participants meet business rules.

### 5.2. Multi-dimensional limiting

Depending on the flow, limits can be applied by:

- Authenticated user/account ID.
- Client or workload identity.
- Tenant, organization, or project.
- Payment instrument or tokenized payment identifier.
- Device signal or login session.
- IP, subnet, or network reputation.
- Specific resource/campaign/event.
- Total active reservations.
- Total count or total value of transactions per day/week/month.
- System-wide, provider, or campaign budget.

For example, a ticket booking flow can limit tickets per account, active reservations, total tickets per payment instrument, and total event capacity. Every dimension must have a business rationale, data retention period, and a way to handle false positives.

Do not use IP as the sole identifier. IPs can change, be shared, or be masked through proxies. Also avoid invasive device fingerprinting or unnecessary sensitive data. Combine signals to assess risk and provide a support path for falsely blocked users.

### 5.3. Rate and volume limits

A limit of "5 requests per minute" does not prevent a user from sending 5 requests every minute for days if the business only allows it once. Conversely, limiting only the daily total can allow a burst that exhausts resources within seconds.

Define:

- Burst limit: operations within a few seconds/minutes.
- Sustained rate: average speed over a longer period.
- Daily/period quota: total count or value per day/campaign.
- Concurrent limit: operations currently running or reservations currently held.
- Global cap: total amount grantable across the entire system.

Limits must be checked where side effects are performed. If the API Gateway enforces rate limits but backend workers can receive messages directly, business quotas must be protected at the service that owns the state.

### 5.4. Quotas must be updated atomically

Do not implement "read usage count, if remaining then increment" as two independent operations without a transaction or synchronization mechanism. Two concurrent requests could both see remaining quota and both grant the benefit.

Conditional updates or unique constraints can be used. For example, a claims table has a unique key on campaign and eligibility identity:

```sql
CREATE UNIQUE INDEX uq_campaign_claim_identity
ON campaign_claims (campaign_id, eligibility_key);
```

When creating a claim, the database allows only one record per campaign/identity pair. `eligibility_key` must be derived from a verified identity and appropriate business rules; do not use arbitrary client-submitted values.

Example of a conditional quota update:

```sql
UPDATE campaign_quota
SET claimed = claimed + 1
WHERE campaign_id = :campaign_id
  AND claimed < claim_limit;
```

The application must check the number of updated rows. If it is 0, the quota is exhausted or the campaign is no longer valid. When creating the claim and incrementing the quota span multiple tables, perform them in an appropriate transaction to avoid incrementing the quota without a claim existing, or vice versa.

## 6. Protecting the state machine and business order

### 6.1. State must be server-managed

For an order, the state machine might look like:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> RESERVED: hold inventory
    RESERVED --> PENDING_PAYMENT: start payment
    PENDING_PAYMENT --> PAID: confirm payment
    PENDING_PAYMENT --> EXPIRED: expired
    RESERVED --> EXPIRED: hold expired
    PAID --> FULFILLING: start fulfillment
    FULFILLING --> COMPLETED: completed
    DRAFT --> CANCELLED: cancel
    RESERVED --> CANCELLED: valid cancel
    PAID --> REFUND_PENDING: request refund
    REFUND_PENDING --> REFUNDED: confirm refund
```

The client only requests actions such as "cancel order" or "start payment." The server checks the current state and decides the next state itself. Do not accept `status=PAID` or `status=COMPLETED` from the client as proof that a transaction is completed.

### 6.2. Checking transitions at the state-owning service

A transition should verify:

- The principal has permission to perform the action on the object.
- The current state is within the set of allowed states.
- Prior conditions are met, e.g., the payment provider confirmed the transaction.
- Amount, currency, order ID, and tenant information are consistent.
- The transition has not been processed previously or has a valid idempotency key.
- Downstream side effects are created within an appropriate transaction/outbox.

Do not let the API Gateway or frontend be the sole enforcer of ordering. The service owning the data must validate transitions because other services may call it directly.

### 6.3. Time-bounded reservations

For tickets, goods, or appointments, use a `HELD`/`RESERVED` state with an `expiresAt`. When the hold period ends without completion, the reservation is released. Both proactive expiration handling and read/update-time validation logic are needed so a delayed worker does not hold resources indefinitely.

Set active reservation limits per actor and total limits per resource. When payment fails, is canceled, or expires, release exactly once. The release operation also needs to be idempotent and safe when workers retry.

## 7. Idempotency, replay protection, and concurrency handling

### 7.1. Idempotency for side-effecting operations

Clients may retry on timeout without knowing whether the server processed the request. For operations creating orders, claiming coupons, making reservations, or issuing refunds, provide an idempotency key per the contract:

```http
POST /api/orders/ord-1001/payments
Idempotency-Key: 2f3c2d9a-7e34-4a7b-a3f8-0c2f5f9c81a2
Content-Type: application/json
```

The server stores the key bound to the principal, operation, and request fingerprint. When receiving the same key and same request again, return the recorded result instead of creating the side effect again. If the same key has a different payload, reject it per the contract. Do not use the idempotency key as a credential or proof of authorization.

Idempotency records need a retention period suited to the business, must be written atomically with processing state, and must handle concurrent requests using the same key. Uniqueness scope must be clearly defined, e.g., by tenant + user + operation, to avoid one principal's key colliding with or reading another principal's result.

### 7.2. Replay protection is a different problem

Idempotency prevents an operation from being executed repeatedly due to retries with the same key. Replay protection prevents an old request or message from being resent in a context where repetition could have an impact. For webhooks or signed requests, use timestamps, nonces/event IDs, and processed state. A request with a valid signature can still be an old event being replayed.

### 7.3. Handling concurrency and event ordering

When multiple requests modify a resource concurrently, choose the right mechanism:

- Unique constraints for uniqueness conditions.
- Conditional updates or optimistic locking for state transitions.
- Transactions to update multiple related records.
- Outbox/inbox pattern to reliably synchronize database and messages.
- Idempotent consumers so message retries do not create duplicate side effects.
- TTL-based reservations/leases for temporarily held resources.

Do not assume a queue always delivers exactly once or in order unless the system provides that guarantee. Design consumers to tolerate duplicate and out-of-order events according to business rules.

## 8. Step-up verification and bot mitigation

### 8.1. Risk-based step-up verification

For high-value or anomalous operations, step-up authentication such as password re-verification, MFA, device confirmation, or transaction confirmation may be required. Escalation should be based on risk and impact, for example:

- Changing payment details or payee information.
- Large refund requests or requests exceeding normal behavior.
- Claiming high-value promotions from a newly created account.
- Logging in and performing multiple sensitive operations within a short period.
- Unusual device/location changes right before an important transaction.

Step-up does not replace permission and eligibility checks. A user who passes MFA still cannot exceed quotas or receive coupons outside eligibility conditions.

### 8.2. Layered bot mitigation

No single signal distinguishes bots from real humans perfectly. You can combine:

- Velocity and behavior: frequency, request cadence, time between steps, cancellation and retry rates.
- Account signals: account age, verification status, transaction history, and trust level.
- Device/session signals: consistency of session, device, and behavior, within privacy policy boundaries.
- Network signals: IP reputation, ASN, proxy/VPN, or anomalous traffic sources.
- Challenges: CAPTCHA, lightweight proof-of-work, or additional verification when risk is sufficiently high.
- Queue/fairness: controlled queues, reservation limits, and fair opportunity distribution.

CAPTCHA only raises the cost of automation; CAPTCHA-solving services, browser automation, and real devices can still bypass it. Do not rely on CAPTCHA as the sole defense layer. Also do not permanently block solely based on a single signal like IP or fingerprint; support legitimate users and consider accessibility.

### 8.3. Risk-score-based limits need clear policies

If using a risk score, define input signals, thresholds, actions, and effective duration. For example, low-risk requests are processed normally; medium-risk requests are rate-limited or challenged; high-risk requests require additional verification or review. Do not use scores as an unexplainable black-box decision; log reason codes, track false positives, and provide an appeals mechanism.

## 9. Design example: ticket holding and payment

Suppose an event only has 1,000 tickets. A user can hold at most 2 tickets for 5 minutes and must pay to confirm.

### 9.1. Business rules

- A verified account can hold at most 2 active tickets.
- An event's total sold and currently held tickets cannot exceed 1,000.
- Each reservation has a 5-minute expiration.
- A reservation can only be paid/confirmed once.
- Payment callbacks must be verified from the provider and match the reservation, amount, and currency.
- When a reservation expires or payment fails, tickets are returned to inventory exactly once.

### 9.2. Processing flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Ticket API
    participant D as Database
    participant P as Payment Provider

    U->>A: POST /events/{id}/reservations + Idempotency-Key
    A->>A: Authenticate, authorize, risk and quota checks
    A->>D: Transaction: verify capacity and active-hold limit
    D-->>A: Create HELD reservation with expiresAt
    A-->>U: Reservation ID and expiry
    U->>A: POST /reservations/{id}/checkout
    A->>D: Verify ownership, state and expiry
    A->>P: Create payment with provider idempotency key
    P-->>A: Payment reference
    A-->>U: Payment instructions
    P->>A: Signed payment webhook
    A->>A: Verify signature, event ID and payment details
    A->>D: Atomic transition HELD -> CONFIRMED
    D-->>A: Commit once
```

### 9.3. Reservation pseudocode

```text
function reserveTickets(actor, eventId, quantity, idempotencyKey):
    require(actor.isAuthenticated)
    require(actor.accountVerified)
    require(quantity >= 1 and quantity <= 2)
    require(eventPolicy.canReserve(actor, eventId))
    enforceVelocityLimits(actor, eventId)

    return transaction:
        prior = findIdempotentResult(actor, "ticket.reserve", idempotencyKey)
        if prior exists:
            return prior

        require(activeHoldCount(actor, eventId) + quantity <= 2)
        updated = decrementAvailableIfEnough(eventId, quantity)
        require(updated == 1)

        reservation = createHold(
            actor, eventId, quantity, expiresAt = now + 5 minutes
        )
        saveIdempotencyResult(actor, idempotencyKey, reservation)
        return reservation
```

This is illustrative pseudocode. `decrementAvailableIfEnough` must be an atomic operation or protected by appropriate transactions/locking; `activeHoldCount` must be protected against concurrent requests so it does not exceed the limit. In production implementations, a reservation table and unique/conditional constraints can be used instead of relying solely on a count before insert.

### 9.4. Handling payment callbacks

Webhooks must verify signature, timestamp, and event ID; then verify payment reference, reservation ID, amount, currency, and status. Only transition from a valid state to `CONFIRMED`; duplicate events must return an idempotent result. Do not confirm tickets merely because the client redirected to a "success" page.

## 10. Monitoring and detecting abuse

To detect business-flow abuse, log every critical step with a correlation ID and business entity ID. Do not just count HTTP requests; measure flow outcomes.

Metrics to track:

- Flow initiation-to-completion ratio.
- Claim, checkout, payment, cancellation, and reservation expiration rates.
- Number of accounts, devices/sessions, or payment instruments participating in the same campaign/resource.
- Number of active reservations, average hold duration, and expiration count.
- Rate of rejected, reversed, or duplicate-detected coupons/referrals.
- Rate of retries, idempotency conflicts, and concurrent requests.
- Step-up/challenge count and post-challenge completion rate.
- Monetary value, resource quantity, and third-party costs incurred per principal/campaign.

Notable indicators:

- Multiple new accounts claiming the same promotion or using the same payment method.
- One account repeatedly holding and letting multiple reservations expire.
- High initiation rate with abnormally low completion rate.
- A client calling an exact endpoint sequence with near-machine timing cadence.
- Rapid spikes in refunds, referrals, or coupon usage beyond baseline.
- Multiple concurrent requests targeting the same resource or sudden spikes in idempotency conflicts.
- One tenant/client consuming most of a campaign's budget or resources.

Signals are only grounds for investigation or tuning risk policy, not definitive proof of fraud. Set thresholds based on baselines, monitor false positives, and avoid collecting unnecessary personal data. Logs must not contain tokens, secrets, full payment data, or sensitive content beyond monitoring needs.

## 11. Security testing for business flows

Testing must simulate both a legitimate user and an automated or multi-request coordinated actor. Test end-to-end flows, not just unit tests of individual controllers.

| Test category | Scenario | Expected result |
|---|---|---|
| Eligibility | Unverified account claims an offer meant for verified customers | Rejected before creating benefit |
| Per-account quota | One account claims beyond allowed count | Not granted beyond quota |
| Multi-account abuse | Multiple accounts sharing one eligibility identity per policy | Limit enforced consistently |
| IP/NAT fairness | Many legitimate users sharing an IP | No bulk blocking solely due to shared IP |
| Burst and sustained | Send bursts and sustain requests over a long period | Corresponding limit layers operate |
| Concurrent claim | Multiple requests simultaneously claiming a coupon/ticket | Only valid quantity granted; invariant not broken |
| Reservation expiry | Payment not made before `expiresAt` | Resource released exactly once |
| State transition | Sending confirmation before payment or sending status from client | Invalid transition rejected |
| Idempotency | Retry with same key and same payload | Same result returned, no new side effect created |
| Idempotency conflict | Same key with different payload or different principal | Rejected; does not leak another request's result |
| Replay | Resending an already processed webhook/event | No second transaction or reward generated |
| Payment integrity | Callback with wrong amount, currency, or reservation | Order/ticket not confirmed |
| Coupon/referral | Cancellation or chargeback after issuing reward | Adjustment/clawback policy enforced |
| Resource cost | Repeatedly sending OTP/email or generating reports | Quota and cost budget protected |
| Queue behavior | Duplicate, delayed, or out-of-order messages | Idempotent consumer and safe state transitions |
| Bot mitigation | Automation rotating IP/device or speed | Multiple signals combined; not reliant on one indicator |
| Failure mode | Redis, quota store, or risk service failure | Sensitive flow has defined fail-safe behavior, does not silently drop limits |

For critical limits, run concurrency and fault injection tests. Verify the database, events, payment provider, inventory, and notifications to ensure no side effects exceed limits. Tests should also verify legitimate users being challenged or limited to measure false positives.

## 12. Responding when abuse is detected

When flow abuse is detected, the response should be based on scope and impact:

1. Identify the affected campaign, endpoint, tenant, principal, and resources.
2. Throttle or pause benefit/reservation creation operations if needed; ensure legitimate in-flight transactions are not broken.
3. Tighten quotas or require step-up per risk policy; avoid locking all users based on a single weak signal.
4. Inspect generated side effects: tickets, orders, coupons, referrals, refunds, messages, and provider costs.
5. Cancel or claw back fraudulent benefits following business and audit procedures; do not automatically delete investigation data.
6. Fix the missing invariant or control point, add regression tests, and monitor after reopening.
7. Document the impact, false positives, and update the threat model.

Reversal operations require separate permissions, auditing, and idempotency. Do not use a broad administrative endpoint to directly edit data while bypassing the state machine.

## 13. Pre-release checklist

- [ ] Identified sensitive business flows, attacker goals, assets, and maximum impact.
- [ ] Documented eligibility and invariants such as limits per account, campaign, resource, or payment instrument.
- [ ] Rate limits, velocity limits, quotas, and eligibility are tailored to their specific goals.
- [ ] Limits are applied across multiple dimensions; IP is not the sole identifier.
- [ ] State machine and transitions are validated at the state-owning service.
- [ ] Clients cannot self-assign payment, approval, or completion states.
- [ ] Reservations have a TTL, concurrent hold limits, and are released exactly once.
- [ ] Quotas and claims are updated atomically with appropriate unique constraints or conditional updates.
- [ ] Side effects have idempotency; webhooks/messages have replay protection and idempotent consumers.
- [ ] Step-up and bot mitigation are triggered by risk, with false-positive handling mechanisms.
- [ ] Timeouts, concurrency limits, budgets, and quotas exist for cost-incurring operations.
- [ ] Telemetry exists for initiation/completion rates, cancellations, expirations, retries, and business value.
- [ ] Tests cover end-to-end, concurrency, replay, multi-account, and failure modes.
- [ ] Response, reversal, and audit procedures exist when abuse is detected.
- [ ] Monitoring data is minimized, protected, and retained for an appropriate period.

## Conclusion

Unrestricted access to sensitive business flows occurs when an actor can automate or repeat legitimate operations to capture benefits, exhaust scarce resources, or inflict costs and harm on the business. Effective defense requires modeling the entire flow, defining invariants, verifying eligibility, enforcing multi-dimensional limits, protecting state transitions, and handling concurrency atomically. Combining idempotency, risk-based step-up, bot mitigation, telemetry, and end-to-end testing enables APIs to protect business outcomes rather than just individual requests.
