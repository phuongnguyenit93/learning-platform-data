# Business logic abuse

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Common weakness mapping** chapter. It guides how to identify abuse of business rules, workflow sequences, and operational conditions of an application. An endpoint may validate authentication and input formats properly yet still allow users to produce unintended business outcomes. Therefore, business invariants must be modeled, state controlled on the server side, and testing conducted on sequences of operations that are technically valid yet misused.

## 1. What is business logic abuse?

**Business logic abuse** is exploiting how an application implements business rules, conditions, limits, or workflows to gain unauthorized benefits, cause damage, or corrupt system state. Attackers may use legitimate features in ways designers did not anticipate: invoking actions out of order, repeating actions, altering parameters, chaining multiple features, or exploiting timing windows between checks.

Unlike syntax errors or injection, business-logic-abusing requests may be completely valid in terms of HTTP, JSON, data types, and credentials. For example, an API accepts a valid coupon code, successfully authenticates the user, and returns HTTP 200, yet allows applying the same coupon multiple times via concurrent requests.

Commonly abused targets include:

- Pricing, discounts, fees, balances, limits, and inventory quantities.
- Coupons, loyalty points, referrals, credits, gifts, and free trials.
- Registration, identity verification, approval, and privilege-granting workflows.
- Transfers, payments, refunds, order cancellations, and fulfillment.
- Resource ownership, account states, and administrative operations.
- API quotas, rate limits, free tiers, and billing processes.

Business logic abuse can originate from regular users, compromised accounts, integration partners, or internal employees. Analysis must examine both individual operations and multi-endpoint action sequences.

## 2. Identifying common abuse patterns

| Abuse pattern | How it is carried out | Consequence |
|---|---|---|
| Value manipulation | Altering prices, fees, quantities, or discount amounts in requests | Revenue loss or balance discrepancies |
| Order bypass | Calling completion steps prior to verification or approval | Workflows finish without meeting preconditions |
| Operation replay | Resending requests to claim rewards, issue refunds, or create transactions | Side effects or benefits triggered multiple times |
| Race condition | Sending concurrent requests against the same balance or quota | Double spending, exceeding quotas, or duplicate rewards |
| Coupon/referral abuse | Combining accounts, devices, or referral codes to claim promotions repeatedly | Promotional costs exceed budget |
| State tampering | Sending client-controlled `approved`, `paid`, `verified`, or `role` fields | Bypassing checks or escalating privileges |
| Refund abuse | Canceling, returning, and requesting refunds in uncontrolled sequences | Refunds exceeding the paid amount |
| Resource abuse | Creating many accounts, jobs, or expensive requests within per-request limits | Resource exhaustion or elevated operating costs |
| Multi-feature chaining | Combining valid individual APIs to reach an outcome violating rules | Bypassing controls distributed across multiple services |

A limit may hold per request yet fail in aggregate. For instance, an API caps withdrawals at 1 million VND per transaction; without a daily aggregate limit and concurrency controls, a user can submit multiple requests to withdraw beyond the allowed total.

## 3. Modeling business rules and invariants

To uncover abuse, first document valid states and transition conditions. For each critical business flow, define:

- **Actor:** who can initiate or approve the operation?
- **Asset:** what funds, inventory, points, data, privileges, or services are impacted?
- **Precondition:** what conditions must hold prior to the operation?
- **Action:** which operation is allowed?
- **Invariant:** what condition must always hold true after every operation?
- **Limit:** what limits apply per user, tenant, time window, device, or system-wide?
- **Evidence:** what does the system record for reconciliation and investigation?

Example invariants for an order:

1. Total amount is calculated from server-managed pricing and promotion rules.
2. An order transitions to `PAID` only with valid payment verification evidence.
3. A fully refunded order cannot be refunded further.
4. Reserved or shipped inventory quantities must not exceed available stock per defined rules.
5. A coupon code may only be used up to its approved usage count and scope.

Invariants must be enforced at the business logic layer and protected via transactions or atomic updates under concurrent access. Checking only in the UI or gateway is insufficient because multiple endpoints may modify the same asset.

## 4. Workflow and state transition analysis

Model workflows as state machines. Each state has valid actions and specific transition conditions. Example order workflow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit and validate order
    PENDING_PAYMENT --> PAID: verify payment
    PENDING_PAYMENT --> CANCELLED: valid cancellation
    PAID --> FULFILLING: create fulfillment request
    FULFILLING --> COMPLETED: confirm delivery
    PAID --> REFUND_PENDING: valid refund request
    REFUND_PENDING --> REFUNDED: confirm refund
    CANCELLED --> [*]
    COMPLETED --> [*]
    REFUNDED --> [*]
```

This diagram is illustrative. Real workflows may include shipping states, partial refunds, disputes, or manual handling. Crucially, do not allow clients to pick the next state. The server must load the current state from an authoritative source, verify actor permissions, and check transition conditions.

For each endpoint, create a state transition table:

| Current state | Action | Condition | Next state |
|---|---|---|---|
| DRAFT | Submit | Order valid, inventory reservable | PENDING_PAYMENT |
| PENDING_PAYMENT | Confirm payment | Payment outcome verified | PAID |
| PENDING_PAYMENT | Cancel | Unpaid and permitted by policy | CANCELLED |
| PAID | Request refund | Proper permissions, refundable amount remains | REFUND_PENDING |
| REFUND_PENDING | Confirm refund | Provider confirms refund transaction | REFUNDED |

Reject invalid state transitions with an appropriate response and log the event. Do not rely on hidden UI buttons or clients only displaying the intended steps.

## 5. Controlling business values and limits

### Server-side calculation

Clients should only send information needed to request an action, such as product IDs, quantities, and shipping addresses. The server fetches prices, fees, taxes, discounts, stock status, and promotion rules from authoritative data sources. Do not trust totals, balances, permissions, or states submitted by the client.

### Multi-dimensional limits

Apply appropriate limits by account, tenant, IP, device, payment method, time window, and total campaign budget. Do not throttle solely by endpoint call count. For instance, a coupon may be limited to one per account and an overall campaign cap; a newly created account should not automatically qualify as an independent new user if the program enforces anti-abuse rules.

### Duplicate-submission controls

For order creation, payments, transfers, rewards, or refunds, use idempotency keys or unique transaction identifiers. Keys must be scoped to the principal and operation; reusing the same key with a different payload must follow an explicit policy. Retain processed results long enough to prevent retries or replays from causing duplicate side effects.

### Separating initiation and approval privileges

For high-impact transactions or changes, apply separation of duties. Requesters should not necessarily self-approve. Step-up authentication, independent approval, role-based limits, or extra verification steps may be required when values exceed thresholds.

## 6. Race conditions and TOCTOU

**Race conditions** occur when multiple operations read or modify state concurrently and outcomes depend on execution order. **TOCTOU (time-of-check to time-of-use)** occurs when a condition is checked at one point, yet state changes before the operation acts upon that check.

For example, an account has 100 reward points. Two concurrent requests both read a balance of 100, each checks that 80 points are sufficient, and both deduct points and issue rewards. Without atomic execution, the user receives two rewards despite having points for only one.

Technical controls include:

- Using transactions to group related checks and updates into a single atomic unit.
- Using row locks or optimistic concurrency via versions/ETags to detect conflicting updates.
- Using conditional updates, such as deducting points only when current balance remains greater than or equal to cost.
- Enforcing unique constraints on event IDs, coupon redemptions, or non-repeatable transactions.
- Designing idempotent handlers and bounded retry handling.
- Coordinating external side effects via outbox patterns, sagas, or proper reconciliation mechanisms.

Do not lock solely in the UI or use an in-memory lock on a single instance, as applications may run across multiple processes or nodes.

## 7. Example: loyalty points abuse

Suppose customers can redeem 80 points for a voucher. The endpoint accepts `rewardId`, while the server must determine point cost from the catalog and read the balance from the database. A weak design reads the balance, checks sufficiency, and updates in two separate statements. Two concurrent requests can both pass the check.

A secure flow must verify the principal, redemption rights, program status, and account eligibility. It then performs the point deduction, records a unique redemption, and creates the voucher inside a transaction or recoverable consistent workflow.

```text
redeem_reward(principal, reward_id, request_key):
    reward = load_active_reward(reward_id)
    authorize(principal, "reward:redeem", reward)

    begin_transaction()
    if redemption_exists(principal.id, request_key):
        return stored_result(principal.id, request_key)

    updated = conditional_debit_points(
        account_id = principal.reward_account_id,
        amount = reward.points_cost,
        condition = "balance >= points_cost"
    )

    if not updated:
        rollback_transaction()
        return insufficient_points()

    redemption = insert_unique_redemption(
        principal_id = principal.id,
        reward_id = reward.id,
        request_key = request_key
    )
    voucher = create_voucher_for(redemption)
    commit_transaction()
    return voucher
```

This is pseudocode. Real implementations must define unique constraints, idempotency result storage, transaction boundaries, and handling when voucher creation calls an external service. If external side effects exist, use an outbox or saga to avoid deducting points without issuing a voucher, or issuing multiple vouchers on retry.

## 8. Detecting abuse via behavioral sequences

A single request may appear normal. Signs of abuse often emerge when inspecting sequences of behavior over time or across accounts:

- Many coupon, referral, or refund attempts within a short period.
- Multiple accounts sharing devices, payment methods, or anomalous information patterns.
- Spikes in cancellation, return, chargeback, or failed transaction rates.
- Requests transitioning states rapidly or calling endpoints in rare orders.
- Many transactions hovering just below limits or split to evade check thresholds.
- Activity surging outside normal hours or diverging from a tenant's baseline.

Monitoring should combine business rules, rate limits, event-sequence analysis, and manual investigation. An anomalous signal does not automatically prove fraud; evaluate context to avoid locking out legitimate users. For high-impact decisions, record rationale and evidence to support appeals.

## 9. Testing business logic abuse

Testing must derive from business rules and states rather than endpoint lists alone. Build abuse cases for every valuable asset and test single requests, repeated requests, concurrent requests, and multi-step sequences.

Scenarios to include:

1. Alter prices, fees, quantities, balances, states, or permissions in request bodies and confirm the server recalculates or rejects.
2. Call later steps before earlier ones, such as completing an order before payment; state must remain unchanged.
3. Resend the same request key and send the same key with a different payload; outcomes must adhere to idempotency policy.
4. Send concurrent requests for redemptions, coupons, withdrawals, or orders; balance and quota invariants must hold.
5. Attempt to exceed limits across accounts, tenants, devices, campaigns, and total budgets.
6. Combine multiple valid endpoints to check whether distributed rules can be bypassed.
7. Revoke permissions or change account status while a workflow is pending; confirm subsequent actions enforce current policy.
8. Attempt refunds, cancellations, shipments, and completions in abnormal orders; no contradictory state may arise.
9. Test retries, timeouts, and external service failures to ensure side effects are neither lost nor duplicated.
10. Verify auditing captures actor, transaction, before/after states, and denial reasons.

After testing, reconcile balances, inventory, totals, quotas, redemptions, transactions, and workflow states. An HTTP success response alone does not prove business correctness; verify final results in authoritative data stores.

## 10. Business logic abuse mitigation checklist

- [ ] Business rules and invariants are explicitly documented.
- [ ] Every workflow has a state machine and list of valid transitions.
- [ ] The server computes prices, balances, permissions, quotas, and states from authoritative sources.
- [ ] Permissions are checked by actor, resource, tenant, and action.
- [ ] Limits are enforced per account and globally across campaigns/systems.
- [ ] Operations with side effects support appropriate idempotency and replay protection.
- [ ] Concurrent updates are protected with transactions, locks, or conditional updates.
- [ ] Sensitive operations require step-up authentication or independent approval when needed.
- [ ] Retries, queues, outboxes, and external side effects have recovery procedures.
- [ ] Behavioral-sequence monitoring, anomaly alerting, and investigable auditing are in place.
- [ ] Abuse cases are tested with repeated, concurrent, out-of-order, and chained endpoints.
- [ ] Processes exist to review rules whenever promotions, pricing, or workflows change.

## Conclusion

Business logic abuse occurs when an application allows a sequence of operations to yield outcomes violating business rules even though individual requests appear technically valid. Model states and invariants, keep critical decisions server-side, execute concurrent operations atomically, cap obtainable benefits, and test anomalous behavioral sequences. This approach protects assets, privileges, and workflow integrity.
