# External outage behavior — Preserving business rules when external services are disrupted

## 1. An outage is a business state that must be designed

Applications frequently depend on external payment, risk check, identity verification, authorization, or inventory management services. When these services are slow, time out, return errors, or become unreachable, the system must still decide which requests are accepted, which actions are executed, and which resources must remain reserved.

In the External Trust chapter of the business logic security module, **external outage behavior** is the predefined set of behaviors for situations where an external dependency fails to provide a trustworthy result. The goal is to preserve business invariants, object-level permissions, workflow ordering, and uniqueness of effects, even when certain features must be temporarily deferred.

Dangerous example:

```java
try {
    return externalRiskService.isAllowed(order);
} catch (Exception ignored) {
    return true;
}
```

This code turns ignorance into permission. If a partner, user, or traffic spike disrupts the risk service, a business protection condition can vanish precisely when the system is under pressure.

After this lesson, learners can:

- Distinguish business rejections, dependency disruptions, and unknown effect outcomes.
- Choose rejection, pending wait, or degraded functionality based on specific risk.
- Design state machines, transactions, reservations, and idempotency across timeouts.
- Test outages by observing durable effects beyond HTTP status codes and error messages.

## 2. Do not collapse all outcomes into a boolean

### 2.1. Distinct outcome categories

| Outcome | What is known | Business handling |
|---|---|---|
| Valid allow | Decision from authoritative source, for right object, and still valid | Proceed if internal conditions also hold |
| Valid deny | Authoritative source rejected the exact request | Do not continue the rejected action |
| No decision | Timeout or error before a usable decision arrived | Wait, temporarily reject, or apply defined fallback policy |
| Invalid result | Wrong tenant, wrong amount, unverifiable source, or conflicting structure | Do not use to allow; log integrity error and handle appropriately |
| Unknown effect | Request may have mutated the external system without a returned result | Keep operation identity and reconcile; do not arbitrarily create a new effect |

The last two rows differ: an invalid risk response cannot become an allow decision; a timeout after sending a payment can mean funds were captured.

### 2.2. A timeout does not prove failure

A call can unfold as follows:

```text
Application sends capture command
    → payment gateway executes successfully
    → response is lost or arrives after deadline
    → application receives timeout
```

If the application marks a definite failure, releases the reservation, and creates a new payment attempt, the user may be charged twice or internal balances become inconsistent.

HTTP 5xx from an intermediary also does not always prove no side effect occurred. Conversely, HTTP 200 only shows the HTTP-layer exchange succeeded; the body may simply indicate "accepted" or "processing." Interpret according to the specific contract and business state.

## 3. Choose degraded behavior per action

Do not configure a global `allowWhenExternalDown=true` flag for the entire application. One dependency may serve multiple functions with very different consequences.

| Action | Disrupted dependency | Potentially appropriate behavior |
|---|---|---|
| View public product description | Content service | Serve permitted cached version, showing update time if needed |
| View reference price | Pricing quote service | Display old price for reference only; do not use as checkout price |
| Lock order by quote | Authoritative pricing source | Wait or require a valid quote; do not trust client-side price |
| Submit request needing risk check | Risk service | Accept into waiting state if eligible and capacity remains |
| Disburse funds or grant sensitive rights | Mandatory authority/approval source | Do not execute when required decision is missing |
| Query payment after timeout | Payment gateway | Hold unknown status; reconcile using old identifier |
| Cancel an externally sent operation | Cancellation service | Record cancel request; do not treat as cancelled until confirmed |

**Fail closed** means not executing an action whose required permission or evidence is missing. It does not mandate halting the entire application. The system can still serve permitted reads, accept a pending intent, or display current status.

If a fallback flow is permitted, that flow must be a pre-approved business policy with explicit scope and limits. For example, allowing certain low-risk operations within a capped total budget can be a valid decision; unconditionally allowing all transactions inside a `catch` block lacks those guarantees.

## 4. Running scenario: ordering with risk checks and external payment

Suppose a commerce platform performs these steps:

1. Authenticate the user and check permissions for the cart, address, and relevant accounts.
2. Determine price, discounts, and currency from authoritative data.
3. Reserve inventory and promotional budgets per policy.
4. Obtain a risk-check decision for the exact order content.
5. Dispatch a payment command with a stable identifier.
6. Confirm the result and transition to order fulfillment.

In the example, the risk decision is mandatory before dispatching payment. The system does not automatically skip the check when that service fails.

Invariants to maintain:

- Users operate only on resources within their permitted scope; outages do not disable object-level authorization checks.
- Order checkout price is never taken from a client-sent `total` field or a quote-expired cache.
- A risk decision applies only to the exact user, order, amount, currency, and evaluated content.
- Payment is never dispatched if mandatory conditions are missing or reservations are no longer valid.
- One payment intent never creates a second charge due to timeout, crash, retry, or worker switch.
- An order is not considered paid merely because an outbox item was written or a request was sent.
- Resources are not released along a "failure" branch while a payment command might still succeed.
- Accepting multiple pending requests must not exceed inventory, promotional budgets, or defined capacity.

If inventory and promotions live in separate services, a single local transaction cannot automatically span both. Reserve through authoritative protocols, record progress, and handle compensation; timeouts on the reservation call itself may also require reconciliation.

## 5. The state machine must represent unknowns

```mermaid
stateDiagram-v2
    [*] --> PENDING_RISK: Valid intake and reservation
    PENDING_RISK --> PAYMENT_READY: Valid allow decision
    PENDING_RISK --> REJECTED: Valid deny decision
    PENDING_RISK --> EXPIRED: Expired before dispatch
    PAYMENT_READY --> PAYMENT_IN_FLIGHT: Durable dispatch record saved
    PAYMENT_READY --> PENDING_RISK: Re-evaluation needed before dispatch
    PAYMENT_IN_FLIGHT --> PAID: Evidence of payment success
    PAYMENT_IN_FLIGHT --> PAYMENT_FAILED: Evidence of final failure
    PAYMENT_IN_FLIGHT --> PAYMENT_UNKNOWN: Timeout or lost result
    PAYMENT_UNKNOWN --> PAID: Reconciliation confirms success
    PAYMENT_UNKNOWN --> PAYMENT_FAILED: Reconciliation confirms final failure
```

The diagram is an illustrative model. Real business flows must add cancellation, expiration, or manual handling branches. Each branch must define when reservations are released and who has authority to decide.

`PAYMENT_IN_FLIGHT` is durably persisted before the network call for crash recovery. That state does not assert the payment gateway received the command; it warns recovery flows not to treat an unseen response as proof nothing was sent.

`PAYMENT_UNKNOWN` is a state requiring ongoing management, not an error temporarily ignored. The order may need certain actions locked, its link to the prior payment attempt preserved, and routing to a reconciliation queue.

Do not allow `PENDING_RISK` to jump directly to `PAID` via a webhook or background job merely because the risk service is down. Every transition must verify actor, source state, record version, and corresponding evidence.

## 6. Fallback decisions and caches must be scoped

### 6.1. "Most recent result" is not necessarily a usable result

A cached result should bind to required attributes:

```text
Subject and tenant
Target object or set of evaluated objects
Permitted action
Amount, currency, and relevant content
Revision of required data/policy
Issuance time, expiry, and revocation conditions
Authoritative issuing source
```

For example, a decision allowing a 100,000 VND payment for order A does not apply to order B worth 5,000,000 VND. Changing address, recipient, payment method, or line items can invalidate prior decisions depending on policy.

A cache hit only means data was found, not that the data remains permitted for use. If business rules require revoked permissions to take effect immediately, an old grant decision cannot be used just because the authorization service lost connectivity.

### 6.2. Fallback policies must be bounded concretely

If the business accepts a fallback, specify:

- Which actions and target groups may use it.
- Mandatory conditions that must still come from trusted internal sources.
- Per-transaction limits and cumulative limits per user, tenant, or period.
- Maximum duration allowed to use stale data or operate in fallback mode.
- Risk indicators that forbid using the fallback.
- Audit data and re-verification requirements after service recovery.

Fallback limits must also remain atomic under concurrent requests. If each instance keeps a local counter without controlled budget allocation, the system total can exceed the allowed limit.

A valid denial must not be converted into a fallback allowance by deliberately inducing a timeout on the next call. Decision history and validity must be preserved per policy; an outage does not erase an active block.

## 7. Transactions protect invariants; network calls have their own lifecycle

### 7.1. Do not hold data locks across external calls

Do not hold order or budget locks inside a database transaction while waiting on an external service. Doing so causes contention, deadlocks, or lets an external outage cascade into the internal system.

One way to structure this when related data sits in the same database:

```text
Transaction A:
  verify permissions and internal invariants
  persist order in waiting state
  create bounded reservation
  write idempotency and outbox
  commit

Worker:
  claim work via durable claim mechanism
  call external service with appropriate deadline and identifier

Transaction B:
  lock/check order version
  check external outcome and current conditions
  transition state or record undetermined outcome
  commit
```

An outbox prevents losing processing intent after transaction A commits. It does not turn the database and payment gateway into one transaction, nor does it guarantee by itself that an external effect occurs only once.

### 7.2. Recheck at the decision point

While waiting, the user might edit the order, reservations might expire, grants might be revoked, or policies might change. Before creating a new effect, check conditions that may have changed and the constraints of external evidence.

Do not apply a late risk response to a new order revision. One approach binds the decision to the content hash or order revision sent out, then performs a conditional update matching that exact revision.

If business rules allow continuing an obligation accepted prior to permission revocation, an explicit policy and stored decision evidence are needed. That does not mean the user can initiate new requests or access data outside current permissions.

## 8. Illustrative Java flow: errors do not become permission

The snippet below is Java-style pseudocode. Result types, repositories, transactions, and locks describe responsibilities; implement according to real infrastructure.

```java
void handleRiskWork(RiskWork work) {
    // Snapshot created by system; never take total directly from client.
    RiskSnapshot snapshot = orders.loadRiskSnapshot(work.orderId());

    RiskOutcome outcome = evaluateRiskSafely(snapshot, work.stableRequestId());

    transaction.required(() -> {
        Order order = orders.lockWithinTenant(
                work.orderId(), work.tenantId());

        if (!order.isWaitingForRisk()) {
            return; // Duplicate job or state already handled.
        }

        if (!order.matchesRiskSnapshot(snapshot)) {
            riskWork.scheduleForCurrentRevision(order);
            return; // Old result does not apply to new content.
        }

        switch (outcome.kind()) {
            case ALLOW -> {
                evidence.requireTrustedAndBoundTo(outcome, order);
                policy.requireDecisionStillUsable(outcome, order);
                reservations.requireActive(order);
                order.markPaymentReady(outcome.decisionId());
                outbox.appendPaymentPreparation(order.id());
            }
            case DENY -> {
                evidence.requireTrustedAndBoundTo(outcome, order);
                order.rejectByRisk(outcome.decisionId());
                reservations.releaseBeforeAnyPaymentDispatch(order);
            }
            case UNAVAILABLE -> {
                // Example policy requires waiting, no allow fallback.
                order.recordRiskDeferred(outcome.safeReasonCode());
                retryPolicy.scheduleBoundedOrEscalate(order);
            }
            case INVALID -> {
                order.recordUntrustedRiskResult();
                incidents.recordEvidenceMismatch(order, outcome);
            }
        }
    });
}

RiskOutcome evaluateRiskSafely(RiskSnapshot snapshot, String requestId) {
    try {
        return riskClient.evaluate(snapshot, requestId);
    } catch (DependencyUnavailable error) {
        return RiskOutcome.unavailable(error.safeReasonCode());
    }
}
```

Conditions for this illustrative flow to remain sound:

- `DependencyUnavailable` represents only classified dependency failures; never catch every programming bug and turn it into an allow decision.
- Reading and processing work uses contention controls; duplicate jobs do not create multiple payment intents.
- `recordRiskDeferred` records only a waiting state, not a successful check.
- Retry scheduling, state transitions, and outbox writes must persist consistently per protocol. Make no network calls inside this transaction.
- If a reservation expires before payment is dispatched, the authoritative expiration flow must release it and terminate or require re-reservation per policy; do not hold indefinitely without monitoring.
- The payment worker still checks mandatory conditions at dispatch time. `PAYMENT_READY` does not mean every future condition stays true.
- Transitioning to `PAID` happens only from valid payment evidence matching the exact payment attempt, merchant, order, amount, and currency.

## 9. Retries and idempotency when outcomes are unknown

### 9.1. One intent, one stable identifier

Create the operation identifier before the first send and persist it durably. For example:

```text
paymentOperationId = identifier of one business payment attempt
providerIdempotencyKey = stable value bound to paymentOperationId
```

Retries due to timeout, worker switch, or process restart must keep the exact same identifier and command content. Do not generate a new `paymentOperationId` for each network attempt.

The command fingerprint or immutable payload must cover the right merchant, order, amount, currency, method, and effect-relevant parameters. Reusing a key with different content must be blocked, not sent as a valid retry.

When receiving requests from users or partners, the idempotency namespace must also bind to tenant, subject, and appropriate action so results never leak across parties. API-level deduplication and gateway-level deduplication are two related but distinct layers.

### 9.2. External idempotency is conditional

Know whether the payment gateway supports idempotency, what the key scope is, how long keys are retained, and what it returns on duplicates or in-flight calls. Do not assume keys stay valid forever.

If the idempotency window expires while the old outcome remains unknown, do not simply resend just because you use the same key string. Reconcile via operation identifier, transaction reference, or supported lookup workflows provided by the external system.

If an external service lacks idempotency or sufficiently strong lookup support, you cannot claim a single-effect guarantee through HTTP retries. Design must reflect that limit, possibly requiring automatic stopping, manual handling, or changing the integration protocol.

### 9.3. Retries must be classified and bounded

| Situation | Retry behavior |
|---|---|
| Transient error on side-effect-free read | Retry with deadline, backoff, and jitter within defined budget |
| Valid denial decision | Do not retry hunting for a favorable answer without permitted changes |
| Integration credential or configuration error | Alert and fix configuration; do not hammer with unbounded retries |
| Side-effecting command timed out | Reconcile or retry with same identity per protocol guarantees |
| Command never sent because circuit breaker is open | May queue with bounds, preserving unsent status |
| Command sent with unknown result, then breaker opens | Keep unknown outcome status; open breaker does not prove prior call failed |

A client-side cancel request does not guarantee the external service cancelled the effect. An expired deadline or closed connection stops waiting on one side only; execution externally may continue.

## 10. Reservations, expirations, and cancellations must not conflict with payment

### 10.1. Before dispatch

While still awaiting risk checks and definitely prior to any payment command, requests may expire and reservations be released per policy. Expiration handling must synchronize with workers preparing to dispatch so one side does not release while the other sends payment.

For example, lock the same order record or update conditionally on state and `recordVersion`. Checking `expiresAt` outside a transaction and calling payment afterward does not prevent this race.

### 10.2. After dispatch becomes possible

Once a command exists that the external system might execute, do not automatically release related financial obligations based solely on the initial TTL. Confirmed failure, confirmed cancellation, or an appropriate reconciliation result is required.

For inventory, strategies can vary by business rules: continue holding, route to exception handling, or accept compensating if a late payment succeeds. Policy must explicitly state the tradeoff and never deduce that "hold time expired" means "no money was captured."

Do not hold resources with unknown outcomes indefinitely without operational bounds. Monitor reservation age, reconciliation deadlines, owners, and controls to pause new intake when unresolved obligations grow excessively.

### 10.3. Cancellation is a distinct workflow

```text
User requests cancellation
    → verify permissions and current state
    → if not dispatched: cancel atomically with appropriate release
    → if possibly dispatched: record cancellation request and reconcile
    → confirm final outcome or route to compensation workflow
```

Do not return "cancelled successfully" when only recording a request. If payment succeeded yet business rules require order cancellation, refunding is a new operation with its own permissions, approvals, idempotency, and reconciliation.

## 11. Circuit breakers and queues protect capacity, not grant permission

Circuit breakers prevent continuing to call heavily failing dependencies. Bulkheads cap resources a dependency may use. Queues decouple intake rate from processing rate. None of the three produce evidence that a business request is allowed.

Common mistakes:

```text
Breaker open → skip risk check → continue payment
Queue full → process synchronously via bypass path
Worker error → return success to stop partner retries
```

Appropriate behavior may be temporary rejection, read-only mode, bounded pending intake, or asking to retry. Each branch still requires truthful state and must never broaden permissions.

Set capacity limits by business impact:

- Pending request count per user, partner, and tenant.
- Total money, promotions, or resources currently reserved.
- Maximum age before expiration, reconciliation, or escalation.
- Retry counts and call budgets per dependency.
- Backlog drain rate when a dependency recovers.

Example condition incrementing pending counts in a local quota ledger:

```sql
UPDATE tenant_pending_budget
SET pending_count = pending_count + 1,
    reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND currency = :currency
  AND :amount_minor > 0
  AND pending_count < max_pending_count
  AND max_reserved_minor - reserved_minor >= :amount_minor;
```

Verify exactly one row was updated and persist in the same transaction as request intake when in the same database. Enforce value constraints and overflow protection appropriately. When a request is recognized as a retry, do not increment counters or reserve again.

Do not rely solely on request rate limits to protect business budgets. Even a single request can reserve huge inventory or money amounts.

## 12. Outages can become a logic abuse vector

| Abuse method | Vulnerable design | Control to preserve |
|---|---|---|
| Flood risk checks with load | Timeouts trigger allow fallback | Do not turn errors into permissions; explicit limits and fallback policy |
| Send many small requests in degraded mode | Only per-transaction cap exists | Atomic cumulative limits |
| Alter amount after risk decision | Cached results keyed only by user ID | Bind decisions to exact content and revision |
| Deliberately drop response then send new key | No business-level invariant | Stable operation identity and durable amount/quantity controls |
| Request cancel immediately after timeout | Local cancel releases all obligations | Distinguish unsent from unknown outcome; reconcile before release |
| Use fallback endpoints or old API versions | Only main path checks external conditions | Centralize controls in domain and effect-creation points |
| Send fake webhooks while system is failing | Skip source checks to clear backlog | Verify source, scope, object, and event semantics as usual |
| Fill queue to trigger special processing | Emergency path uses broad service permissions | Keep source identity and same business rules |
| Use revoked permissions while auth service is down | Stale cache keeps allowing by default | Authoritative validity and revocation policy |

Emergency operational flows also need dedicated permissions, scope, expiration, reason, and audit. An unbounded "bypass check" toggle can become a long-lived privilege escalation path after the outage ends.

## 13. Recovery after an outage carries its own risks

When health checks turn green, you cannot assume unknown-outcome transactions are resolved. Retry loads and backlogs can disrupt a newly recovered dependency again.

A recovery procedure should:

1. Confirm connectivity and authoritative data sources are operational.
2. Prioritize reconciling unknown-outcome effects, especially payments.
3. Drain backlogs at a bounded rate while preserving original identifiers and active policies.
4. Recheck mutable data: permissions, state, limits, and reservations.
5. Advance only requests still valid; expire or handle exceptions per workflow.
6. Reconcile amounts, quantities, reservations, and external outcomes before closing the incident.

Late-arriving webhooks may confirm the outcome of a command under reconciliation. Webhook handling and active querying must update through the same state machine, with deduplication and rules resolving conflicting information.

Do not let late arrivals arbitrarily overwrite final states. For example, an old "processing" response must not pull an order from `PAID` back to `PAYMENT_UNKNOWN`. If two authoritative sources conflict, route to verification instead of choosing the last-arrived response.

## 14. User-facing responses must match real state

Messages and response codes should distinguish:

- Not permitted or rejected by business rules.
- Not accepted because system capacity is exhausted.
- Proposal accepted and awaiting dependency.
- Effect dispatched and verifying outcome.
- Definitely completed.

HTTP 202 can suit certain asynchronous flows if the contract clearly defines polling and retry rules; it does not mean payment succeeded. Do not return "payment failed, please pay again" when the outcome remains unknown.

Provide stable request identifiers and status lookup within current permission boundaries. Disabling a resubmit button in the UI only prevents accidental clicks; the server must still block duplicates and unauthorized calls when users hit APIs directly.

Messages do not need to leak internal details or confirm resource existence outside permissions. "Unable to process right now" also should not mask states where a financial obligation already exists and requires tracking.

## 15. Testing outages via business effects

### 15.1. Failure points to simulate

Simulate failures before sending, after sending but before receiving the response, after the external side succeeded and before local persistence. Add slow responses, duplicate responses, webhooks arriving before synchronous responses, and crashes after outbox commit.

For permissions or risk, test connection errors, invalid decisions, expired cache entries, order content edits, and grant revocations mid-flight.

### 15.2. Test matrix

| Scenario | Outcome to observe |
|---|---|
| Risk service times out | Payment command not dispatched without mandatory decision |
| Valid deny followed by timeout on next call | Does not automatically switch to fallback allow |
| Allow result belongs to another tenant or amount | Result not used; no effect created |
| Order changes while waiting | Old result does not apply to new revision |
| Reservation expires concurrently with worker preparing dispatch | No branch both releases and dispatches violating invariants |
| Two concurrent requests compete for pending budget | Cumulative limit not exceeded |
| Payment succeeded externally but response lost | Holds unknown state then confirms one capture; no second capture created |
| Crash after writing outbox but before sending | Work recovered; intent not lost |
| Crash after sending but before writing result | Recovers with same identity and reconciles per protocol |
| Provider key retention expired | Does not auto-resend while prior outcome is unknown |
| User cancels while payment unknown | Does not report definite cancellation or improperly release obligation |
| Breaker open and queue full | Does not activate permission or approval bypass paths |
| Webhook and reconciliation query both confirm success | One state transition and one result record |
| Permission revoked during wait | Permission not re-granted from cache or queue metadata |
| Dependency just recovered with large backlog | Rate-limited drain without retry storm |
| Old response arrives after final outcome | Does not regress state or recreate effects |

Inspect order records, payment attempts, idempotency records, reservations, outboxes, and related ledgers. A correct error message can still accompany an improperly committed side effect.

Mocking a function to throw a timeout only tests one handler branch. To verify transaction boundaries, concurrency races, and lost post-effect responses, integration testing or fault injection at the actual effect points in an appropriate environment is required.

## 16. Observability, auditing, and deployment checklist

Monitor both dependency health and business consequences:

- Pending request count, oldest pending age, and reservation duration.
- Total funds or resources held for unknown-outcome operations.
- Retries per operation, idempotency conflicts, and actual external dispatches.
- Cache/fallback usage rates by action, tenant, and policy revision.
- Count of wrong-scope, expired, or unverifiable decisions.
- Outbox backlog, reconciliation queue size, and unknown-outcome resolution rate.
- Indicators of invariant violations such as double-credited funds or exceeded budgets.

Audits should link subject, tenant, resource, content revision, permission/risk decision, external command identifier, and before/after states. Do not log tokens, signing keys, or sensitive payment data. Manual actions must record the actor and explicit reason.

Pre-production checklist:

- [ ] Every dependency classifies allow, deny, no-decision, and invalid-data outcomes.
- [ ] Every externally side-effecting command has an unknown-outcome state and reconciliation workflow.
- [ ] Outages do not disable object-level permissions, approvals, or amount/quantity rules.
- [ ] Fallbacks and caches have explicit scope, limits, validity windows, and revocation policies.
- [ ] Transactions protect internal invariants; network calls do not hold long-lived locks.
- [ ] Retries use stable identities and respect real guarantees of the external service.
- [ ] Expirations, cancellations, and reservation releases coordinate with dispatch points.
- [ ] Queues, retries, and pending budgets are bounded by business impact.
- [ ] Recovery prioritizes reconciliation and avoids retry storms.
- [ ] UI and APIs reflect true certainty levels of outcomes.
- [ ] Tests cover effects that occurred with lost responses, not only pre-send failures.

External-service disruption behavior is well controlled when the system continues distinguishing what is known, what is unknown, and what is not yet permitted. From there, permissions, state machines, transactions, reservations, and idempotency keep protecting business rules until enough evidence exists to complete or handle exceptions.
