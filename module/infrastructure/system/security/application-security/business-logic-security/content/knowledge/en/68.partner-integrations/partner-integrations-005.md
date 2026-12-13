# Partner failure isolation — Isolating partner failures to protect business rules

## 1. Objectives and scope

In the **Partner Integrations** chapter, *partner failure isolation* is the design discipline ensuring that failures in one partner are bounded in resources, data, and business impact. A slow payment gateway, an unresponsive risk-scoring service, or duplicate webhooks must not cause the system to bypass approvals, alter prices, grant improper permissions, or execute transactions twice.

This lesson sits within business logic security: upholding **business invariants**—conditions that must always hold—across both happy paths and failure paths. Timeouts, circuit breakers, and queues are merely tools. The ultimate criterion is that business state remains valid when those tools trigger.

After this lesson, learners should be able to:

- Distinguish communication failures from confirmed business outcomes.
- Choose rejection, deferral, or graceful degradation while preserving invariants.
- Combine timeouts, bulkheads, circuit breakers, retries, and idempotency by operation type.
- Design state machines, transactions, and reconciliation for undetermined outcomes.
- Test scenarios involving slow partners, malformed responses, duplicate deliveries, and post-outage recovery.

The models, state names, and numbers below are an **illustrative design** for an ordering system. When implementing, verify each partner's actual API contract, status-lookup capabilities, and idempotency guarantees.

## 2. Why do partner failures become logic vulnerabilities?

Suppose an order must have a valid price, pass risk screening, and be paid before fulfillment. A dangerous error-handling pattern is:

```java
// Anti-pattern: each fallback mutates business conditions.
try {
    riskService.check(order);
} catch (Exception ex) {
    order.approve(); // Approved without a screening result.
}

try {
    paymentPartner.charge(order);
} catch (TimeoutException ex) {
    paymentPartner.charge(order); // May charge an additional time.
}
```

The first block turns "unverified" into "eligible." The second assumes a timeout means the remote party never processed the request. Both draw business conclusions from insufficient technical signals.

Attackers do not need to control the partner. They can flood expensive requests, exploit disruption windows, replay the same action across multiple endpoints, or intentionally induce errors to enter permissive fallback branches.

Example abuse chain:

1. A user submits multiple concurrent payment requests for the same order.
2. The partner captures funds for one request, but the response is lost.
3. The system records "failed," releases locks, and creates a new transaction.
4. The success callback for the first transaction arrives late.
5. The system records a second payment or ships goods twice.

AWS notes that timeouts or errors do not prove side effects did not occur; retries can also amplify load on an overloaded system. This is why **unknown outcomes** must be separated from **confirmed rejections**. [Source: AWS Builders’ Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

## 3. Start with invariants and blast radius

Before picking a resilience library, write down what the system must never violate.

| Invariant | Must hold even when partners fail | Violating behavior |
| --- | --- | --- |
| Only valid principals operate on orders | Enforce tenant, user, and object permissions server-side | Retry endpoint only requires order ID |
| Payment confirmed only from valid evidence | Match partner account, operation, amount, and currency | HTTP 200 or timeout treated as paid |
| One payment obligation is not double-charged | Manage the logical operation and its attempts | Each retry generates a new transaction ID |
| Prices and currencies cannot change out-of-band | Store server-accepted price snapshots | Fallback uses client-sent price or defaults to 0 |
| Mandatory controls cannot be bypassed | Wait for checks or route to manual review per policy | Risk service errors trigger auto-approval |
| Duplicate results do not duplicate effects | Protect both event records and business effects | Two distinct event IDs trigger two fulfillment commands |
| One partner's failure does not exhaust shared capacity | Resource quotas and fairness across request groups | All partners share an unbounded queue |

"Isolation" spans three dimensions:

- **Resources:** threads, connections, CPU, memory, queue capacity, in-flight request counts.
- **Permissions and data:** tenants, partner accounts, secrets, business records, and callback handling rights.
- **Business logic:** money, inventory, approvals, entitlements, fulfillment, and refunds.

A system may isolate threads well yet still fail in business logic if an open circuit breaker branch returns "approved." Conversely, preserving state correctness while letting one partner exhaust the database connection pool still causes widespread outage.

## 4. How should integration boundaries be structured?

Applications should not let controllers invoke partner SDKs and infer outcomes ad hoc. A clear integration boundary ensures all paths follow shared rules.

```mermaid
flowchart TD
    U["Authenticated user"] --> A["Object-level permission checks"]
    A --> D["Invariant and state machine checks"]
    D --> T["Transaction: save operation and outbox"]
    T --> R["Return accepted status"]
    T --> W["Load-bounded worker"]
    W --> I["Per-partner and per-operation adapter"]
    I --> P["Partner API"]
    P --> E["Normalize and verify outcome"]
    E --> C["Transaction: update state and single effect"]
    P --> H["Webhook: verify origin and bind object"]
    H --> C
    Q["Reconcile undetermined outcomes"] --> P
```

Role of each component:

- **Business layer** decides when to charge, confirm orders, or escalate to manual review.
- **Adapters** translate partner protocols into meaningful outcomes, bound payload sizes, and prevent raw status codes from dictating business logic.
- **Execution layer** enforces time budgets, concurrency limits, retries, and circuit breakers.
- **Operation store** persists stable identifiers, states, versions, and evidence for crash recovery.
- **Webhooks and reconciliation** feed results into the exact same verification and state-transition mechanism.

Synchronous calls can follow this same structure. When an outcome cannot be confirmed within the response window, return an operation ID for client lookup and continue processing via durable workers. Report "accepted" only after the processing intent is durably persisted.

## 5. Classify outcomes by certainty

Never collapse all exceptions into a single `FAILED` value.

| Outcome class | What is known | Illustrative handling |
| --- | --- | --- |
| `NOT_DISPATCHED` | Call was blocked before sending, e.g., failed to acquire permit | Queue or reject intake per quota |
| `CONFIRMED_SUCCEEDED` | Valid success evidence matching contract and operation | Transition state through business guards |
| `CONFIRMED_REJECTED` | Partner confirmed operation declined with no corresponding effect | Record rejection; handle reservations per policy |
| `UNKNOWN` | Request may have been processed without final proof | Reconcile or retry under verified idempotency guarantees |
| `INVALID_RESPONSE` | Response unverifiable or contradictory | Quarantine data; operation outcome may still remain unknown |

Points to preserve clearly:

- A circuit breaker rejecting before adapter dispatch proves only **that specific attempt** never went out. It does not erase uncertainty from prior attempts.
- Connection errors count as unsent only if the transport layer provides strong evidence; a generic exception is insufficient.
- HTTP 200 may carry an "in progress" status or a business error. Inspect schemas, status fields, and contract semantics.
- HTTP 429 or 5xx does not automatically prove "no side effect." Classify per endpoint protocol, not solely by HTTP status family.
- A success response with wrong amount, currency, payee account, or operation ID must never confirm an order.
- `NOT_FOUND` from a lookup API is not necessarily final rejection if partner read views lag behind writes.

This classification is a recommended application policy. SDKs may throw finer-grained exceptions, yet the application must still map them to an appropriate certainty level before mutating state.

## 6. Choose fallbacks by business risk

**Fail closed** means withholding a protected step until preconditions hold. It does not require halting the entire application. Requests may be queued, clearly labeled stale data shown, or independent operations allowed to continue.

| Dependency | Acceptable degradation | Conditions and limits |
| --- | --- | --- |
| Mandatory risk screening | Move to `RISK_PENDING` or manual review queue | No fulfillment, no sensitive privileges granted |
| Payment gateway | Show verification-in-progress | Do not prompt re-payment as if the prior attempt definitely failed |
| Pricing quote service | Keep valid existing quote or ask to retry | Snapshot bound to exact object, version, and expiry |
| Shipping fee estimator | Allow saving cart, block checkout | Never default fee to 0 to proceed with payment |
| Email sender | Enqueue bounded retry job | Email failure does not reverse an already succeeded transaction |
| Decorative metadata | Hide section or serve from cache | Never use this cache as authorization evidence |

Every valid fallback must answer four questions:

1. Where does the substitute value or decision come from?
2. Is it still valid and bound to the right tenant, account, and order?
3. Does it uphold mandatory preconditions for the next step?
4. When wait timers expire, who decides closure, cancellation, or escalation?

When caching price quotes, cache keys must include all price-affecting dimensions such as tenant, product, region, currency, and policy version. Never reuse another user's cached quote merely because the product ID matches. Pricing rules must be re-enforced server-side before finalizing.

Policies accepting bounded risk during verification outages must be designed upfront with explicit limits, scopes, and audits. A `catch` block hardcoding "approved" is not such a policy.

## 7. Time bounds and retries without amplification

### 7.1. End-to-end operation budget

A request may wait on connection acquisition, DNS resolution, handshake, payload exchange, queue delays, and retries. Set an overall deadline and verify which phases client configurations actually bound.

Example **800 ms design budget** for a synchronous path:

| Component | Illustrative budget |
| --- | --- |
| Queueing and permit acquisition | Up to 40 ms |
| First call attempt | Up to 250 ms |
| Retry backoff interval | Up to 90 ms |
| Second call attempt, only if safe | Up to 250 ms |
| Persist state and build response | Reserve 120 ms |
| Buffer | 50 ms |

These figures are not universal defaults. Each attempt must budget against remaining time; never start a new call if remaining time cannot cover both the call and persistence. Async workflows still require per-attempt deadlines and overall job age limits.

Caller-side timeouts are not partner-side rollbacks. Cancelling a future does not prove a charge was cancelled. If underlying I/O continues running, count that work toward active concurrency limits; releasing permits early creates unbounded background calls.

### 7.2. When is retrying safe?

For the payment example, retry automatically only when all hold:

- Error is classified as potentially transient per contract.
- Read operation is safe, or write operation is protected by strong partner idempotency.
- Exact same logical operation identifier and payload are reused.
- Deadline, attempt count, and retry budget remain.
- No final outcome or confirmed cancellation exists.
- Other layers are not independently retrying unexpectedly.

Designate a single layer responsible for retries. For example, if three layers each permit up to three attempts, one inbound request can trigger up to `3 × 3 × 3 = 27` downstream calls. Inventory SDKs, gateways, workers, and message redelivery together.

Backoff and jitter spread attempts over time, but do not make a charge operation idempotent. AWS details these patterns alongside warnings about retrying under overload and remote side effects. [Source: timeouts, retries, and jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

Illustrative full-jitter formula for retry `n`, starting at 0:

```text
delay(n) = random(0, min(cap, base × 2^n))
actual_delay <= remaining permissible wait time
```

If a partner requires waiting beyond synchronous budgets, move work to durable scheduled processing or return a pending state. Never sleep user-serving threads for tens of seconds. Exhausting retry budgets transitions to reconciliation or review per policy, never to assumed success.

## 8. Bulkheads and circuit breakers solve different problems

### 8.1. Bulkhead: preventing resource exhaustion

Bulkheads bound concurrent execution; Resilience4j offers semaphore-based and fixed-thread-pool with bounded-queue variants. [Source: Resilience4j Bulkhead](https://resilience4j.readme.io/docs/bulkhead).

Illustrative design:

- Partner A gets at most 12 concurrent write calls per instance.
- Partner A's lookup tasks have dedicated capacity so reconciliation still runs when writes saturate.
- Partner B has independent quotas; slowness in A cannot consume B's allocation.
- Queues bound element count, total byte size, and task age.
- Each tenant has an intake quota so one tenant cannot fill an entire partner queue.

Semaphore limits alone do not guard every shared resource. If A still exhausts the HTTP connection pool or database pool, blast radius spreads. Enforce limits across connection targets, workers, buffers, bandwidth, and storage paths.

With 10 instances, a limit of 12 per instance allows roughly 120 concurrent calls total. Reconcile against partner-wide quotas; partition quotas or add distributed coordination as needed. Never treat an in-memory limiter as a cluster-wide quota.

Do not dynamically spawn unbounded pools or circuit breakers keyed by arbitrary client-supplied `partnerId`. Partner lists, routes, and configurations must be server-managed. For large tenant counts, use sharded groups and bounded quotas rather than creating unmanaged per-input resource sets.

### 8.2. Circuit breaker: pausing calls to failing paths

Circuit breakers typically have three states:

- `CLOSED`: permits calls and collects outcome metrics.
- `OPEN`: rejects new calls within the protected scope.
- `HALF_OPEN`: permits limited probe calls to assess recovery.

Resilience4j's CircuitBreaker does not itself limit concurrent calls; combine it with a Bulkhead where concurrency bounds are required. [Source: Resilience4j CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker).

Breaker scope may be `partner + credential/account + operation class`, matching actual failure domains. Separate write and lookup paths where contracts and infrastructure allow, without assuming distinct endpoint names never share backends.

Do not count every business decline toward infrastructure failure rates. For example, insufficient customer funds should not trip the payment breaker for all customers. Conversely, HTTP 200 responses with broken schemas or mismatched accounts must count as integration failures, not successes merely due to status code.

Never let users bypass breakers via query parameters. Forced open/close overrides require operator permissions, expirations, and audits.

**An open breaker only decides whether to dispatch a call. It has no authority to alter pricing rules, approvals, or payment confirmations.**

### 8.3. Intentional ordering of controls

Recommended execution sequence per attempt:

1. Check deadline and runtime permission to execute the stored operation.
2. Check whether the circuit breaker permits an attempt.
3. Acquire a bulkhead permit with a bounded wait.
4. Call the adapter with the remaining deadline.
5. Record the true outcome in the breaker and attempt log.
6. Schedule retries only after releasing resources from the finished attempt.

If the bulkhead rejects prior to dispatch, do not record it as a partner network failure. If a breaker permit was acquired but the call did not run, handle permit release/completion per library API. In half-open state, leaked permits can wedge probing paths.

## 9. State machines for undetermined outcomes

Separate **partner operation** state from **order** state. A pending operation does not make an order paid.

```mermaid
stateDiagram-v2
    [*] --> READY: Valid intent persisted
    READY --> DISPATCHING: Worker claims dispatch rights
    READY --> CANCELLED: Cancelled before dispatch
    DISPATCHING --> SUCCEEDED: Valid success evidence
    DISPATCHING --> DECLINED: Final decline evidence
    DISPATCHING --> UNKNOWN: Timeout or worker lost track
    UNKNOWN --> SUCCEEDED: Callback or lookup confirms
    UNKNOWN --> DECLINED: Final confirmation of no effect
    UNKNOWN --> REVIEW: Reconciliation window exceeded
    REVIEW --> SUCCEEDED: Valid evidence found
    REVIEW --> DECLINED: Valid evidence found
    SUCCEEDED --> [*]
    DECLINED --> [*]
    CANCELLED --> [*]
```

In this model:

- `READY` means no worker holds dispatch rights yet; cancellation here must race-guard against claiming via transaction or compare-and-set.
- `DISPATCHING` means dispatch rights were claimed. The worker may crash before or after actually calling the partner.
- `UNKNOWN` preserves the obligation awaiting clarification. Never spawn a new payment obligation "just to try again."
- `REVIEW` is a workflow state requiring intervention, not proof of failure or success.
- `SUCCEEDED` cannot be downgraded to `UNKNOWN` by a late "pending" callback.
- A decline transitions to `DECLINED` only if the contract defines it as final for that exact operation.

When resending from `UNKNOWN`, record a new transport attempt under the **same logical operation**, reusing the same partner key while idempotency holds. Keep business state undetermined until evidence arrives; never reset the order to "never paid."

Post-success refunds, chargebacks, or reversals are separate workflows with their own state machines. The diagram above does not imply financial transactions never reverse; it models the outcome of the initial capture operation.

While payment outcome is unknown, do not automatically release all locks/reservations and permit new payments. Expiration policies must account for late-arriving success, such as holding cases in an exception queue and issuing controlled refunds if fulfillment is no longer possible.

## 10. Transactions, outbox, and operation ownership

### 10.1. Separate internal transactions from network calls

Never hold order locks or database transactions open while waiting on partners. Local database transactions cannot roll back charges captured externally.

A recommended three-phase flow:

**T1 — Intake in a short transaction**

1. Authenticate caller and check permissions on the exact order within the right tenant.
2. Verify order state, required approvals, and valid price snapshot.
3. Create or load the logical operation with a server-managed identifier.
4. Bind amount, currency, partner, and partner account to the operation.
5. Prevent two active charge operations for the same payment obligation.
6. Write an execution outbox entry in the same transaction.
7. Commit and return the operation ID and acceptance status.

If intake capacity is exhausted, never return "accepted" when the task was not persisted. Intake quotas must count aged queued tasks, not solely active requests.

**External call outside transaction**

Workers claim the operation via conditional update, recording a lease/version, then call the partner. Immediately before claiming, recheck mutable preconditions per policy, such as whether the order was cancelled or approval revoked.

Workers act strictly within the persisted operation's scope. Queue payloads must never alter payee account, amount, or tenant. Before dispatching, verify server-managed routing and immutable intent fields.

**T2 — Apply outcome in a short transaction**

Lock or compare-and-set the operation and related obligation; verify evidence, state machine, and version. Update state, business ledger, and next-step outbox in one transaction.

In this lesson, callbacks follow the exact same T2 mechanism. Synchronous calls, webhooks, and reconciliation must not have three divergent confirmation rule sets.

Transactional outbox binds internal data updates to event records in one transaction, avoiding gaps between database writes and message emission. Relays can still redeliver, so receivers must remain idempotent. [Source: AWS Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Outboxes do not turn the database and payment gateway into one atomic transaction. If a worker crashes after partner capture but before storing the result, stable identifiers, idempotency, and reconciliation remain essential.

### 10.2. Minimum persisted data

| Group | Illustrative fields | Purpose |
| --- | --- | --- |
| Ownership | tenant, order, obligation, initiator | Avoid mixing objects or tenants |
| Routing | partner, merchant account, operation type | Select proper account and isolation path |
| Immutable intent | minor-unit amount, currency, payload fingerprint | Prevent intent drift on retries |
| Identifiers | internal operation ID, partner idempotency key, partner reference | Link all attempts and outcomes |
| Coordination | state, version, lease owner, lease expiry | Prevent conflicting concurrent worker updates |
| Recovery | dispatch time, attempt count, next check time | Pace retries and detect stuck operations |
| Evidence | event ID, normalized outcome, observed timestamp, source | Audit and resolve conflicts |

Store monetary amounts using exact representations suited to currency and contract; never use binary floating-point numbers to compare payment amounts.

Illustrative data constraints:

```text
UNIQUE (tenant_id, operation_id)
UNIQUE (partner_id, merchant_account_id, partner_idempotency_key)
UNIQUE (partner_id, merchant_account_id, event_id)
UNIQUE (operation_id, ledger_action)
UNIQUE (order_id, fulfillment_action)
```

This describes constraints, not a full schema. Also prevent multiple active charge operations for the same `obligation_id`, e.g., a locked obligation record pointing to the active operation. Uniqueness on `operation_id` alone does not stop callers from creating two separate operations for one debt.

Ledgers and fulfillment commands need separate constraints because two valid events with different event IDs can still attest to the same effect. Single outbox emission alone is insufficient if consumers ignore effect uniqueness.

### 10.3. Leases and fencing do not cancel in-flight calls

Leases prevent multiple workers from actively processing the same record. Fencing/versions reject stale internal updates from workers that lost ownership.

However, an old worker may already have dispatched a request before losing its lease. Database version tokens do not force partners to abort processing unless the partner explicitly supports that protocol.

When a `DISPATCHING` lease expires:

- Treat the operation as potentially already sent.
- Prefer status lookup or idempotency-safe redelivery.
- Never mint a new key merely because a new worker picked up the task.
- Record late callbacks by operation identity rather than dropping them just because the worker lease expired.

## 11. Idempotency must span both sides of the boundary

Separate at least three deduplication layers:

| Layer | Key or constraint | Protected effect |
| --- | --- | --- |
| Internal API | Tenant, operation type, client key, and fingerprint | Duplicate submissions create no new business intent |
| Partner API | Partner key stable across logical operation | Network retries create no extra external side effects |
| Outcome application | Inbox, state, unique ledger, and unique effect | Duplicate callbacks/lookups do not double-record or double-execute |

At the internal API:

- Same key and payload: return the same operation after checking current permissions.
- Same key, different payload: reject as conflict; never silently alter amounts.
- New key for same order: still gated by the invariant "no conflicting active charge operation."
- Another user guessing the key: cannot read results or retrigger out-of-scope operations.

Fingerprints should derive from normalized, server-validated business content. Hashing raw JSON treats field reordering as distinct payloads; hashing only `orderId` misses amount or currency changes.

For partner APIs, verify key scope, retention window, concurrent request handling, and parameter matching rules. For instance, Stripe API v1 can return even a saved 500 error for the same key, and pruned keys may be treated as new requests if reused. Never generalize one provider's behavior across all providers or API versions. [Source: Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

Accordingly:

- Never rotate keys merely to escape a stored error.
- Never blindly replay after a partner's deduplication window expires if the prior outcome is unknown.
- Retain internal records long enough for reconciliation windows and replay risks.
- Purge deduplication data per lifecycle policy; never set arbitrary TTLs shorter than event redelivery horizons.

A client-supplied `Idempotency-Key` does not automatically guarantee partner-side deduplication. When a partner lacks idempotency support, use status lookups, agreed alternative deduplication, or manual intervention. Never promise "exactly once" from a local key alone.

## 12. Callbacks, late responses, and applying evidence

### 12.1. Source authentication alone does not authorize arbitrary order updates

Verify callbacks strictly per partner protocol, including signatures and replay defenses where supported. For raw-body signatures, never parse and re-serialize before verifying. Stripe also notes webhooks may duplicate and arrive out of order. [Source: Stripe Webhooks](https://docs.stripe.com/webhooks).

After source verification, still validate:

1. Which partner and merchant account the signing secret/account maps to.
2. Which internal operation the external transaction ID maps to.
3. Which tenant and order own that operation per server data.
4. Whether event type, amount, currency, and status semantics match the stored intent.
5. Whether the proposed state transition is valid from current state.
6. Whether the business effect was already applied.

Never treat payload `tenantId` or `orderId` as final authority. A valid signature from partner A does not authorize updating arbitrary system orders.

If signature verification fails, never enter an "incident mode" skipping verification. If an event cannot be mapped yet, quarantine it in a bounded store for investigation or reconciliation; never auto-create orders from raw payloads.

### 12.2. Java pseudocode for applying outcomes

The snippet illustrates business boundaries, not drop-in framework code. `VerifiedEvidence` is constructed only by adapters after protocol verification. Repositories, locks, and transactions must be implemented in application infrastructure.

```java
void applyPartnerEvidence(VerifiedEvidence evidence) {
    database.inTransaction(() -> {
        // Lock in consistent order, including related obligation and operation.
        Operation op = operations.lockByPartnerReference(
            evidence.partnerId(),
            evidence.merchantAccountId(),
            evidence.partnerReference()
        );

        requireBoundAccountAndObject(op, evidence);
        requireExactAmountAndCurrency(op, evidence);

        // Both marker and effects reside in the same transaction.
        InboxResult inboxResult = inbox.registerOrFind(
            evidence.deliveryIdentity(),
            evidence.payloadFingerprint()
        );

        if (inboxResult.isSameDeliveryAlreadyCommitted()) {
            return;
        }
        if (inboxResult.isIdentityReusedWithDifferentPayload()) {
            securityAudit.recordConflict(op, evidence);
            reconciliation.requestReview(op);
            return;
        }

        Transition decision = stateMachine.decide(op.state(), evidence);

        if (decision.requiresReview()) {
            securityAudit.recordConflict(op, evidence);
            reconciliation.requestReview(op);
            return;
        }

        operations.applyVersionedTransition(op, decision);

        if (decision.firstConfirmsSuccess()) {
            ledger.recordCaptureOnce(op);
            OrderDecision orderDecision =
                orders.applyConfirmedPaymentUnderGuards(op);

            if (orderDecision.mayFulfill()) {
                fulfillmentOutbox.enqueueOnce(op.orderId());
            } else {
                recoveryOutbox.enqueueOnce(op.operationId());
            }
        }
    });
}
```

Intentional guarantees shown in this pseudocode:

- No network API calls inside this transaction.
- Unverified data never enters the state machine directly.
- Deduplication and side effects commit together; crashes before commit preserve retryability.
- Even when receiving a new event, an already succeeded state produces no second effect.
- Conflicting results are recorded and routed to reconciliation rather than overwritten on a last-writer-wins basis.
- `applyConfirmedPaymentUnderGuards` checks current obligations, approvals, and fulfillment conditions. If the order was cancelled or can no longer be fulfilled, capture is still recorded accurately, yet recovery—not fulfillment—is triggered.

In real implementations, distinguish "inbox durably received" from "inbox finished processing." If an endpoint stores and returns 2xx, workers need processing states, retries, and stuck-record detection. Never set a `seen=true` flag upon receipt that skips all subsequent processing.

### 12.3. Ordering and freshness of evidence

Never treat HTTP arrival time at the server as business ordering. If the partner commits to scoped versions or sequences, use them within their valid scope. Otherwise rely on state machines and supplementary lookups on conflicts.

For example, if `SUCCEEDED` was confirmed and `PROCESSING` arrives later for the same operation, log the trace without regressing state. If financially contradictory results arrive, open a reconciliation case rather than deleting old capture records.

Timestamps help with expirations and audits, but do not alone establish which event is authoritative. Lookup results must likewise be checked for account match, reference match, and potential partner data lag.

## 13. Partner failover and compensation

### 13.1. Never fail over payment gateways merely on timeout

Dangerous pattern:

```text
Call partner A -> timeout
Immediately call partner B -> succeeds
Callback from A -> also succeeds
Result: same obligation may be charged twice
```

Using the same idempotency key string does not prevent this because A and B do not share deduplication stores.

Write-operation failover policies must define:

- When evidence proves A never received the call or issued a final decline.
- How obligation ownership is locked so only one route may initiate.
- Conditions for voiding/cancelling at A if the contract permits.
- How undetermined outcomes at A are handled.
- How all external references are linked to detect double-capture.

If A accepted or may have accepted, hold for reconciliation rather than automatically routing to B. Switch to B only after designed safety conditions hold. A UI "try another gateway" button must never bypass server-side guards.

Read failover can be simpler yet must preserve semantics: two providers may differ in units, data coverage, quote lifetimes, or identifiers. Never swap quote sources while retaining labels certified by the old source.

### 13.2. Compensation is a new operation that can fail

If payment was captured yet goods cannot ship, refunding is a compensating workflow. It needs its own identifiers, permissions, limits, state machine, idempotency, and reconciliation.

Never treat a database rollback as a refund. Never mark `REFUNDED` before corresponding refund evidence arrives. If a refund times out, hold the **refund operation** in an undetermined state rather than spawning bursts of new refund requests.

Compensation paths must also isolate resources. An outage generating mass refund requests can exhaust connection pools if an unbounded emergency path is used.

## 14. Bounded reconciliation and recovery

Reconciliation is a normal design path when distributed outcomes are unclear, not merely manual post-incident ops work.

Recommended flow:

1. Query `UNKNOWN` or lease-expired `DISPATCHING` operations with bounded batch sizes.
2. Claim lookup tasks, rate-limited per partner/account.
3. Query status using contract-defined operation ID or reference.
4. Route results through the exact same adapter and evidence-application mechanism.
5. If still non-final, schedule next check with backoff.
6. If business deadlines expire, move to `REVIEW`, preserve traces, and expose appropriate status.

Lookup paths need protected capacity; queuing behind millions of writes stalls stuck operations. Yet "reconciliation priority" still needs quotas to avoid overloading recovering partners.

When a partner recovers, do not drain the entire backlog at once. Ramp load cleanly considering cluster-wide quotas, task age, and fresh error rates. Expired tasks must not execute automatically as if the original intent remained valid.

Systems also need user-comprehensible states:

| Internal state | Appropriate message |
| --- | --- |
| Saved, not dispatched | Request received; awaiting processing |
| Payment outcome unclear | Verifying; do not request re-payment yet |
| Confirmed declined | Payment declined; follow policy for next steps |
| Exception review needed | Request under review; provide tracking reference |
| Verified success | Display confirmation tied to exact order and operation |

When using HTTP 202 for async acceptance, API documentation must specify how to poll status and interpret terminal states. When rejecting due to overload before acceptance, clients must retain identifiers across retries; an overload response is not a directive to generate a new business key.

Manual interventions must record operator, evidence, reason, and before/after versions. High-risk adjustments may require dual approval per policy. Never expose a generic "force success" endpoint for all incidents.

## 15. Observing business impact

Measuring only latency and HTTP 5xx rates misses critical failures. Link technical metrics to business states.

| Monitoring group | Examples | Alert meaning |
| --- | --- | --- |
| Resources | In-flight counts, rejected permits, active connections | One route is nearing capacity exhaustion |
| Queues | Depth, byte volume, oldest item age | Intake outpaces processing capacity |
| Throttling | Retry counts, remaining budget, open breakers | Amplification loops or unrecovered partner |
| Correctness | `UNKNOWN` counts, unknown age, conflicting evidence | Unresolved financial obligations |
| Deduplication | Duplicate deliveries, fingerprint conflicts, blocked duplicates | Replays, broken integrations, or abuse |
| Controls | Operations blocked by permissions/price/approvals | Failure branch being exploited |
| Recovery | Reconciliation outcomes, compensation backlog, expired cases | Need capacity prioritization or intervention |

Example alert design: operations stuck in unknown outcome over 10 minutes spike while HTTP success remains high. This may indicate broken callback mapping or orphaned post-crash tasks rather than network errors.

Logs should contain operation ID, correlation ID, partner, operation type, old/new state, and transition reason. Never log secrets, tokens, card details, or full sensitive payloads.

Use bounded-cardinality metric labels such as managed partner, operation group, and error class. Never use unbounded order IDs, operation IDs, or tenants as metric labels; specific identifiers belong in access-controlled logs and traces.

## 16. Testing logic attacks and failure scenarios

Tests must assert **state and side effects**, not just HTTP codes. Use partner stubs and fault injection at concrete boundaries.

| Scenario | Setup | What must be proven |
| --- | --- | --- |
| Partner A hangs | Hold A connections past deadline | A hits in-flight cap; independent flow B retains capacity |
| Risk check failure | Induce timeout on mandatory check | Order is not auto-approved or fulfilled |
| Lost response after capture | Partner records capture then drops connection | Operation enters `UNKNOWN`; no new obligation or lock created |
| Concurrent duplicates | Multiple requests with same key and payload | One logical operation; all callers still checked for permissions |
| Payload swap on retry | Reuse key with altered amount or currency | Conflict reported; original intent unmodified |
| Key swap to bypass dedup | Two distinct keys for same obligation | Never two active charge operations |
| Duplicate callbacks | Repeatedly send valid event | Recorded once with one business effect |
| Multiple events for one outcome | Two event IDs confirming one transaction | No duplicate ledger capture or fulfillment command |
| Cross-object callback | Valid signature with order from another tenant | Does not update object via client/partner-declared fields |
| Mismatched-amount callback | Success with wrong amount/currency | Order not confirmed; evidence kept for reconciliation |
| Out-of-order callbacks | Success first, pending second | Confirmed state does not regress |
| Crash before T1 commit | Kill process during outbox creation | No accepted operation lacking matching durable intent |
| Crash after external side effect | Capture succeeds, crash before T2 | Recovers under same identifier without arbitrary recharge |
| Crash mid-outcome apply | Crash after state update before commit | State, inbox, and effects roll back or commit atomically |
| Lease expires during active call | New worker picks up, old callback arrives | Lease expiry not treated as proof partner never ran |
| Failover to B while A unclear | A times out, request switches immediately to B | Guards block double-charge failover |
| External idempotency expiry | Replay old undetermined operation | Never assumes old key still prevents duplicates |
| Cancelled order gets late capture | Block/hold callback arriving after valid cancellation | Records capture fact; does not ship cancelled order; triggers recovery |
| Post-outage recovery | Build large backlog then restore partner | Drain rate bounded; cluster quotas respected |
| Operational path abuse | Normal user calls force-success | Rejected and audited per policy |

For lost-response cases, the stub must actually persist the side effect before timing out the client. Simply throwing an exception pre-send fails to test the highest-risk scenario.

Properties to verify end-to-end across event chains:

- No valid fulfillment command exists without valid pricing, approval, and payment preconditions.
- For one obligation, the application never initiates two conflicting charge operations.
- Repeated evidence never produces duplicate ledger captures or fulfillment effects.
- No partner account modifies objects outside its bound scope.
- Every undetermined outcome retains a lookup path or review queue rather than vanishing when retries exhaust.
- Error branches never grant permissions that success paths deny.

These tests verify application behavior against modeled stubs. External guarantees still depend on partner contracts; run dedicated integration tests against actual partner idempotency, retention windows, and lookup APIs.

## 17. Applied exercise

Design a `POST /orders/{id}/pay` API for a payment gateway with webhooks. Assume charge requests can time out after already being processed.

Describe:

1. Identifiers for obligation, operation, attempt, and event; which keys remain stable across retries.
2. Data verified and persisted during the intake transaction.
3. How unsent attempts are distinguished from post-dispatch unknown outcomes.
4. Policies when deadlines expire, bulkheads saturate, and breakers open.
5. How callbacks and reconciliation share guards to avoid double-recording.
6. Conditions permitting failover to a backup gateway and handling late callbacks from the primary.
7. How prolonged undetermined operations are observed and resolved.

Trace your design against this timeline:

```text
t0: Order approved; operation committed with outbox.
t1: Worker claims and dispatches request with stable key.
t2: Partner captures payment; response lost.
t3: Application records UNKNOWN; user clicks pay again.
t4: Success callback arrives concurrently with lookup result.
t5: Another event confirming the same transaction arrives again.
```

A sound solution keeps the same operation on the user's retry, verifies user permissions, applies outcomes atomically, and produces exactly one business effect. If your design mints a new charge key at `t3`, re-examine your assumptions around unknown outcomes.

## 18. Decisions to finalize before implementation

- Which invariants apply to each partner operation, and who may authorize exceptions?
- Which errors give sufficient proof of non-dispatch versus requiring `UNKNOWN`?
- At which layers are timeouts, resources, retries, and task age enforced?
- Do partner idempotency and lookup contracts cover expected recovery windows?
- What prevents two workers or two partners from executing the same obligation?
- Where are callbacks verified, object-bound, and deduplicated against effects?
- When an order is cancelled yet funds arrive late, what are the recording and compensation flows?
- When a partner recovers, which queued tasks remain valid and in what order may they run?

A complete design answers these questions with concrete states, constraints, and policies. Merely adding timeouts or circuit breakers while letting error branches skip business preconditions leaves system rules unprotected.
