# Availability of business operations

## 1. Lesson objectives

In the **Security Objectives** chapter, availability must be viewed from the perspective of work that authorized users are entitled to perform. A server returning fast HTTP responses does not mean customers can buy goods, staff can approve records, or a pending payment can reach a clear outcome.

Within Business Logic Security, the goal is to protect the ability to complete business operations against resource hoarding, feature abuse, unbounded work creation, and workflow deadlocks. This protection must go hand in hand with business invariants, object-level permissions, state machines, transactions, and idempotency.

After this lesson, you will be able to:

- Distinguish a service being up from a business operation being usable.
- Identify behaviors that exhaust business resources even when each individual request is valid.
- Set measurable targets for completion time, admission capacity, and recovery time.
- Select rate limits, concurrency limits, quotas, resource hold durations, and capacity partitioning.
- Design retries, queues, and graceful degradation without breaking other security rules.
- Write test cases demonstrating that legitimate users still make progress under abusive load within the design scope.

You should know HTTP, transactions, and basic state models. Numbers in this lesson are hypothetical for analysis and must be calibrated against measurements and real policies before deployment.

## 2. Availability must be tied to a business outcome

A useful statement is:

> Under defined load and dependency conditions, an authorized actor can execute a valid operation, receive an honest result within an acceptable time limit, and continue or recover when errors occur.

This statement contains four parts that must be clarified: **who is served**, **which operation**, **under what operating conditions**, and **within what time limit**. No finite system can promise to serve unbounded concurrent work; behavior when exceeding designed capacity must also be defined.

| Infrastructure signal | What may still be broken at the business layer |
| --- | --- |
| `/health` returns success | All booking slots have been held by a group of accounts without being used |
| Task-creation API responds very fast | Tasks sit in the queue forever and never finish before deadline |
| Database is still reachable | Long transactions hold locks on critical objects |
| Average CPU is low | Verification-code quota or provider call limit is exhausted |
| Users can still log in | Orders are stuck in a waiting state with no path forward |

Therefore, an honest `PENDING` response may be a valid step in an asynchronous workflow, but it does not by itself prove the operation is available as required by users. Reaching the final outcome must also be observed.

### 2.1. Both resource groups must be protected

**Technical resources** include worker threads, memory, database connections, queue capacity, CPU time, and outbound connections.

**Business resources** include sellable inventory, booking slots, processable records, promotional budgets, verification quotas, and approver time.

A system may have spare technical resources yet run out of business serving capacity. For example, goods are still in the warehouse, but all of them are held in carts with no intention to pay.

OWASP API6:2023 notes that excessive automation of flows such as purchasing or booking can deprive legitimate users of the opportunity to use the service. This depends on each business's policy, not just request counts. [Source: OWASP Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

### 2.2. Distinguishing safety and liveness

- **Safety — prohibited things do not happen:** do not oversell inventory, do not approve by the wrong person, do not record payment twice.
- **Liveness — work can make progress:** accepted requests do not wait forever; temporarily held resources are handled on expiration; failed work has a recovery path.

For example, locking the entire purchasing feature prevents overselling inventory but fails the availability objective. Conversely, skipping inventory checks so every request succeeds breaks correctness. Designs must specify liveness **within the safety conditions of the business**.

## 3. Running example: inventory hold and checkout flow

Suppose a marketplace supports multiple stores, each with a `tenantId`. A product has 40 sellable units. A customer creates an inventory hold before paying.

Assumed policy:

1. Each hold reserves at most 2 product units.
2. Each buyer has at most 2 open holds in a store.
3. A hold in `ACTIVE` state has a 120-second duration set by the server.
4. Upon expiration, the system targets reclaiming ordinary holds within the next 30 seconds.
5. Holds that have begun payment with an unknown outcome must be reconciled; do not mechanically apply the `ACTIVE` expiration rule.
6. Resending the same intent must not reserve more inventory or create another payment attempt.
7. Work to create new holds must not starve capacity for payment confirmation and resource release.

These limits do not prove all forms of bots are solved. Multiple accounts may belong to the same person. However, they make clear which units to measure, which states to manage, and where to place controls.

### 3.1. Availability loss scenario

If every account can hold inventory without limits and without expiration, a few API calls are enough to make all stock unavailable. CPU, bandwidth, and HTTP response rates may still look normal.

If holds have a duration but users can set `expiresAt` themselves or extend infinitely, hoarding continues. If an expiration job exists but shares a queue that is always full, "having an expiration mechanism" is still insufficient to guarantee inventory is returned on time.

A full causal chain needs analysis:

```text
Creating many syntactically valid holds
  → available inventory drops
  → other customers cannot buy
  → customers retry more often
  → hold creation/read load rises
  → expiration and confirmation jobs slow down
  → hoarding duration stretches even longer
```

Controls must break this chain at multiple points rather than simply adding more servers.

### 3.2. Invariants supporting availability

For a product in a model without restocking or manual inventory adjustments:

```text
available_quantity >= 0
held_quantity >= 0
sold_quantity >= 0

available_quantity + held_quantity + sold_quantity = initial total

open_holds(tenant, buyer) <= open hold limit

Each completed hold returns or consumes inventory only once.
```

These invariants keep data correct. The accompanying liveness objective is: eligible expired holds must be processed within the target window, and legitimate users must not wait indefinitely because another group monopolizes work.

`open_holds` must count holds currently in payment with an unknown outcome if they still occupy inventory. Counting only `ACTIVE` state would let a user push multiple holds into pending state and keep claiming more inventory.

## 4. Setting measurable and verifiable objectives

Avoid vague requirements like "checkout must always be available." A useful objective specifies load, valid outcomes, latency, response rate, and how failures are counted.

| Component | Example objective for the learning model |
| --- | --- |
| Admission | Under the tested load profile, the majority of valid intents receive an accepted or reasoned rejection result within 2 seconds |
| Completion | Track the rate of valid intents reaching the right final outcome within a defined time window |
| Expiration | At least 99% of eligible `ACTIVE` holds are reclaimed within 30 seconds after hold expiration |
| Fairness | One store or buyer generating high load does not deprive protected groups of all processing capacity |
| Recovery | After abusive load stops, latency, queue age, and completion rate return to target thresholds within a measured time |

This is a specification template. To become an actionable SLO, add measurement windows, missing percentage values, load distribution, concurrent clients, data scale, and dependency health assumptions.

### 4.1. Measure intents instead of counting every request equally

A customer resending the same command 5 times does not mean 5 independent purchase opportunities. Conversely, 5 successful responses for the same intent are not 5 completed transactions.

One can track the ratio:

```text
on-time completion rate =
    unique valid intents reaching correct outcome on time
    / unique valid intents with sufficient observation window
```

How intents, validity, and observation windows are identified must be defined beforehand. Do not define "valid" merely as requests that passed admission control, because wrongly blocked customers would disappear from the sample.

It is not always possible to distinguish bots from real users with certainty. One can combine verified customer cohorts, controlled synthetic check journeys, investigation samples, and false-positive metrics. Reports should state the identification scope rather than claiming perfect measurement of all legitimate users.

### 4.2. Do not let vanity metrics hide unserved demand

If all inventory is held, the success rate of remaining requests allowed to create holds might still appear high. Therefore, also observe out-of-stock rates caused by holds, hold age, hold-to-purchase conversion rate, and resource concentration by actor.

Similarly, a small queue may result from the system rejecting nearly all work. Acceptance rate, rejection rate, completion rate, and recovery time must be viewed together.

## 5. Limiting by operation meaning and cost

A limit of "100 requests per minute" does not tell how much work each request performs. A request creating 1 line item and a request processing 10,000 lines do not have the same cost.

OWASP API4:2023 highlights risks when missing limits on processing time, input size, operations in a batch, or consumption of paid services. Limits should be placed on actual units of work. [Source: OWASP Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/).

| Mechanism | Unit of limit | Problem addressed |
| --- | --- | --- |
| Rate limit | Count within a time interval | Rate of submitting commands or calling services |
| Concurrency limit | Number of in-flight jobs | Exhausting threads, connections, or dependency capacity |
| Business quota | Quantity/value of resource per actor and period | Hoarding inventory, booking slots, verification attempts, or budget |
| Size limit | Line count, item count, payload size | Single request causing excessive work |
| Deadline/timeout | Wait or processing time | Work holding resources too long |
| Queue limit | Job count or total queued size | Memory, storage, and latency growing unchecked |

Mechanisms complement one another. A low request rate can still exhaust resources if each job takes several minutes. Conversely, concurrency limits do not stop someone from holding all stock and leaving it idle.

### 5.1. Choosing properly scoped limit keys

Limits can be combined by user, store, hot object, operation, and whole system. User identity must come from the authentication context; a client-selected `tenantId` must be permission-checked before being used as a trusted business scope.

IP-based limiting is a supplementary signal. Many legitimate users may share an IP, while one attacker may use many IPs. Similarly, account-based limits must be evaluated alongside multi-account creation risks and product fairness goals.

The limiter's own state must also have bounded growth: do not store unbounded arbitrary keys created by clients, do not let key expiration cause traffic spikes, and do not execute an expensive query for every blocked request.

### 5.2. Aggregate limits must be enforced atomically

Two requests may both read "currently 1 hold, limit is 2," and then each creates one more hold. The result is 3 open holds even though each individual check passed.

If a quota is a hard condition, claiming quota and creating the resource require an appropriate consistency mechanism. An in-memory counter on each server does not itself form a cluster-wide quota.

## 6. Limiting concurrent work to protect processing capacity

### 6.1. Admission control decides before doing expensive work

**Admission control** decides whether to admit more work into a protected resource. When out of capacity, the system must return an intentional response or route to a bounded queue, rather than letting every request wait in memory.

For instance, a dedicated concurrency budget can be reserved for creating new holds. Reading payment status, processing confirmations, and expiring holds have separate budgets. This isolates the impact of one workload group, commonly called a **bulkhead**.

```mermaid
flowchart LR
    INPUT[Incoming request] --> EARLY[Input limits and identity check]
    EARLY --> ROUTE[Classify operation]
    ROUTE --> NEW[Hold creation budget]
    ROUTE --> FINAL[Payment confirmation budget]
    ROUTE --> FREE[Expiration and reconciliation budget]
    NEW --> RULE[Object permissions and invariants]
    FINAL --> RULE
    FREE --> RULE
    RULE --> DATA[Data transactions]
```

Branches may still share a database or external services. Separating threads at the application layer does not guarantee full isolation; connections, workers, and dependency capacity must also be allocated, and actual service levels measured.

### 6.2. Java example: local non-queuing concurrency gate

The following Java snippet is a standalone component using `Semaphore` to limit synchronous calls running concurrently through **a single instance**. It does not implement authentication, business quotas, or duplicate payment prevention.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class LocalBulkhead {
    private final Semaphore permits;

    public LocalBulkhead(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent must be positive");
        }
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> T execute(Callable<T> action) throws Exception {
        if (!permits.tryAcquire()) {
            throw new CapacityExceededException();
        }

        try {
            return action.call();
        } finally {
            permits.release();
        }
    }

    public static final class CapacityExceededException
            extends RuntimeException {
        public CapacityExceededException() {
            super("LOCAL_CAPACITY_EXCEEDED");
        }
    }
}
```

One shared instance can be configured for the hold-creation path per process, with permit count chosen from measured capacity. Do not create a new `LocalBulkhead` per request, as requests would not share the limit.

Per Java's contract, no-argument `tryAcquire()` attempts to acquire a permit immediately at call time; `release()` returns a permit. This non-blocking call itself does not guarantee fair ordering across users or tenants. [Java Semaphore documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html).

Limits to understand clearly:

- With 5 processes, each having 12 permits, up to 60 jobs can pass those gates; this is not a cluster-wide limit of 12.
- `finally` ensures releasing the permit when the call completes normally or throws; if work hangs forever, timeouts are still required at real resource layers.
- Do not wrap a method that simply returns a `Future` and assume the permit represents the entire asynchronous job: the method may return before resources are freed.
- Client-side cancellation does not prove server-side work has stopped. Permits must reflect actual occupancy time.
- A shared concurrency limit does not prevent one tenant from consuming all permits. Fairness requires separate allocation mechanisms.

### 6.3. Do not starve critical background work

Expiring holds, confirming outcomes, and reconciling all free up states that occupy resources. If they share a queue with new hold creation, abusive load can delay the recovery mechanism itself.

Dedicated workers, connections, or minimum reserved capacity can be allocated to completion operations. Priority does not mean skipping verification: an endpoint claiming to be a payment callback must still verify source and content before making changes.

## 7. Bounded holds require transactions and durable state

### 7.1. Claim quota and reserve inventory in one consistent operation

Suppose there is a `buyer_hold_budget` record per buyer in a store and an `inventory` record per product. Records have appropriate unique keys; counters are `NOT NULL` and non-negative. Initializing budget records must also handle concurrency via unique keys.

The parameterized SQL below illustrates the flow for a single product line. It must be orchestrated by application code; the comments checking row counts are mandatory conditions before executing the next step.

```sql
BEGIN;

UPDATE buyer_hold_budget
SET open_hold_count = open_hold_count + 1
WHERE tenant_id = :trusted_tenant_id
  AND buyer_id = :authenticated_buyer_id
  AND open_hold_count < :server_max_open_holds;

-- Application must verify affectedRows = 1; otherwise, ROLLBACK.

UPDATE inventory
SET available_quantity = available_quantity - :validated_quantity,
    held_quantity = held_quantity + :validated_quantity
WHERE tenant_id = :trusted_tenant_id
  AND sku_id = :sku_id
  AND available_quantity >= :validated_quantity;

-- Application must verify affectedRows = 1; otherwise, ROLLBACK.

INSERT INTO reservation (
    id, tenant_id, buyer_id, sku_id, quantity,
    state, created_at, expires_at
) VALUES (
    :server_reservation_id, :trusted_tenant_id,
    :authenticated_buyer_id, :sku_id, :validated_quantity,
    'ACTIVE', :server_now, :server_expiry
);

COMMIT;
```

Preconditions before entering the flow:

- Authenticated, store-level permissions checked, and input cost bounded.
- Quantity is an integer within policy bounds, e.g., 1 to 2; do not trust negative, zero, or oversized values.
- Hold duration and quota limits are determined by the server.
- Idempotency integrated: retries with an existing result do not re-run quota deduction. Acquiring the key and internal mutations must be consistent.

If inventory is insufficient, the earlier budget update must roll back. If creating the reservation record fails, both budget and held inventory must roll back. Never return a successful hold result before committing.

For multiple products or multiple counters, consistent access/locking order across all write paths, row count limits, and deadlock handling with finite retries are needed. Do not let one large request lock arbitrarily many hot objects.

### 7.2. Expiration is a state transition, not just a timestamp

Having `expires_at` does not mean resources have been returned. A reclamation operation must guarantee:

1. The hold is within scope and still `ACTIVE`.
2. It is due according to the authoritative time source defined by the system.
3. Transitioning to a terminal state succeeds only once.
4. Inventory is returned and `open_hold_count` decremented in the same transaction as the state transition.

If a worker reruns or two workers process the same record, only the attempt winning the condition may return inventory. An increment-inventory statement not tied to the state transition outcome can refund stock twice.

Indexes should support finding eligible holds by state and expiration, processing in bounded batches, tracking oldest record age, and allowing resumption after worker stops. Continuous full-table scans can turn expiration jobs into a source of overload.

### 7.3. Action permissions must protect both claiming and releasing

Unauthorized actors must not create holds for others, extend their durations, cancel another customer's hold, or directly edit states. Availability attacks can come from destroying resources belonging to legitimate users, not just claiming extra resources.

Unguessable object IDs do not substitute for checking user–hold and organization relationships. System jobs have different permissions from customers, yet must still obey state preconditions and record evidence.

## 8. Queues must be bounded and aligned with business deadlines

Putting work into a queue only moves where it waits; it does not create additional processing capacity.

Suppose a worker pool steadily processes 20 jobs per second and 1,000 equivalent jobs are ahead. In a simple error-free model, processing just that backlog already takes around 50 seconds. If the operation must finish within 10 seconds, continuing to accept jobs while still promising the deadline is inappropriate.

If arrival rate continuously exceeds completion rate, backlog keeps growing. At a minimum, limit job count, storage size, job age, and contribution per tenant or operation type.

### 8.1. Contract when admitting asynchronous work

- Only report accepted once intent is durably stored per design, e.g., in the same transaction as an outbox.
- Return an operation ID so authorized actors can look up results without recreating work.
- Define timeout rules: cancel if no effect occurred, keep reconciling if outcome is unclear, or escalate to supervised handling.
- Failing jobs must not retry endlessly and block the entire group. Quarantine is needed along with handling or controlled replay workflows.
- If no queue capacity remains, reject early before creating unrecoverable resources or ensure an explicit compensating transaction.

A durable outbox that goes unconsumed can still fill up the database. Publish lag, processing rate, and capacity must be measured; apply backpressure to work-creating operations when needed.

### 8.2. Fairness must appear at both admission and processing

Per-tenant admission quotas help little if one tenant already has a massive backlog ahead of every other group in a single queue. Separate per-group queues, weighted scheduling, or protected minimum capacity may be needed.

Do not prioritize based on client-supplied fields like `priority: urgent`. Priority must be decided by the server from operation type and verified policy. Also monitor starvation of lower-priority groups; do not let "not your turn yet" become an infinite state.

## 9. Deadlines, retries, and idempotency must be designed together

### 9.1. Deadlines must cover the entire operation

Time budget can be consumed waiting for permits, connections, locks, queries, network connects, and reading responses. Setting a timeout on only one segment does not guarantee total time stays within the limit.

Remaining time should be propagated down to dependencies, and expensive steps should not start once the budget is exhausted. Set appropriate transaction and lock-wait timeouts; avoid holding database locks while waiting for users or long network calls.

A timeout usually only means the caller stopped waiting. It does not prove the callee did not commit, did not send a message, or did not process a payment.

### 9.2. Retries can amplify load

If three layers each allow up to 3 attempts for an operation, calls to the bottom layer can reach `3 × 3 × 3 = 27`. This is the bound in an example where every attempt traverses all three layers; real configurations must clearly distinguish total attempts from additional retries.

An appropriate policy usually needs:

- Explicitly choose which layer is responsible for retrying.
- Only retry errors classified as likely transient; do not automatically retry permission, price, or state errors.
- Cap total attempts and total elapsed time, using backoff with jitter to avoid synchronized client retries.
- Maintain a retry budget and reduce or halt retries when they only overload dependencies further.
- Keep the same intent identifier when retrying operations with side effects.

Risks of retries, deadlines, and lost responses after side effects are analyzed in [Amazon Builders’ Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

### 9.3. Idempotency reduces duplicate work but is not free

Idempotency keys must be scoped by actor, organization, and operation, bound to meaningful parameters. Same key with different content must be rejected. Acquiring the key must be atomic so two concurrent requests do not both execute.

Returning a stored result still requires permission checks and appropriate retrieval rate limits. Without limits, status-lookup endpoints or idempotency caches can also be used to exhaust resources.

New keys must not bypass business quotas. Continually rotating idempotency keys can fill up key tables without bounds and retention policies. After keys expire, business constraints and required history must still block duplicate effects.

## 10. Recovering stuck work without breaking invariants

An appropriate state machine must distinguish unpaid holds from operations that have caused external effects:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> EXPIRED: Expire and reclaim atomically
    ACTIVE --> CANCELLED: Cancel with valid permission
    ACTIVE --> COMMITTING: Begin payment before deadline
    COMMITTING --> CONSUMED: Verify payment succeeded
    COMMITTING --> RELEASED: Verify ended and cannot succeed late
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
    RELEASED --> [*]
```

`COMMITTING` represents a payment intent that has started and has no verified final conclusion yet. It must not be reclaimed merely because the clock passed the initial `ACTIVE` hold's `expires_at`.

### 10.1. Expiration and payment initiation can race

When a buyer starts payment, the operation must check simultaneously:

```text
correct organization and authorized actor
AND state = ACTIVE
AND expires_at > trusted decision timestamp
```

Transitioning to `COMMITTING` together with creating the payment intent/outbox must be consistent. Expiration workers only claim holds still `ACTIVE` and past due. Locking or conditional updates must make it impossible for both paths to claim decision rights on one hold.

If expiration wins, payment must not start under that hold. If starting payment wins, the expiration worker must not return its inventory as an unpaid hold.

All terminal paths must update inventory and quotas exactly once. `CONSUMED` moves held quantity to sold; refunding terminal states move held quantity back to available. In both cases, `open_hold_count` is decremented in the same transaction when the hold is no longer open.

### 10.2. Do not use timeouts as proof of failed transactions

Suppose the payment system processed the charge but the response was lost. Returning inventory immediately and letting someone else buy can give two customers valid claims to the same stock.

A controlled recovery path needs:

1. Persist the intent identifier before calling externally.
2. Retry with the same identifier per the provider's idempotency contract, or query status by that identifier.
3. Reconcile amount, currency, object, and result source before finalizing.
4. Keep unknown states separate from verified failures.
5. Escalate to supervised handling when exceeding target time; enforce permissions and evidence for remediation decisions.

Only release via the `RELEASED` branch when there is basis that the intent can no longer succeed late under the integration protocol. If funds were processed and need refunding, that is a separate compensation or refund flow; do not pretend the earlier effect never happened.

While external confirmation is unavailable, creating new intents may need to be restricted to avoid accumulating unknown states. This is a practical boundary of availability: the system must keep data accurate and help work recover, not promise completion of what cannot be proven.

### 10.3. Durations and extensions also need anti-abuse controls

If hold extensions are allowed, permissions, extension counts, maximum total duration, and extension conditions must be defined. Do not take a far-future timestamp from the client as the official deadline.

Extensions, cancellations, expirations, and payment starts must contend on the same controlled state. A late-running job must not act on stale data and return inventory for a hold that was validly extended or moved to payment.

## 11. Graceful degradation

**Graceful degradation** is reducing non-essential functionality or service levels by policy when resources or dependencies face issues, while still protecting operations that can be executed accurately.

| Condition | Possible response | Condition that must still hold |
| --- | --- | --- |
| Recommendation engine slow | Drop recommendations, show basic catalog | Do not let recommendations become a hard dependency of purchasing |
| Hold creation overloaded | Reject excess new requests early; protect capacity to finish existing holds | Do not report held before committing |
| Payment gateway result unclear | Show stored status, limit new creations, prioritize reconciliation | Do not guess success or failure |
| Authorization source unavailable | Use permitted cached policy if still valid, or reject/delay sensitive operations | Do not skip permission checks to boost success rate |
| Lack of reliable inventory data | May show reference data with clear semantics, pause accepting new holds | Do not treat stale cache as confirmation of an inventory hold |
| Large reports competing for resources | Temporarily restrict report exports or move to bounded scheduling | Protect core transaction processing capacity |

### 11.1. Response statuses must be honest

Distinguish for clients cases that require different handling: policy-limited, temporarily overloaded, object expired, permission error, and operation still being verified.

Retry guidance is only helpful when it does not cause clients to create new intents or pile load onto the exact same instant. Result-lookup endpoints also need their own budget; do not instruct all clients to poll continuously without bounds.

For overload rejections where work was not accepted, clients must know no new operation was created. For timeouts after the durable admission point, an identifier and lookup path are needed to resolve uncertainty.

### 11.2. Circuit breakers need appropriate scope

A circuit breaker can temporarily pause sending additional calls to a consistently failing dependency and then probe recovery in a bounded way. It does not cancel already-running work, does not prove payment outcomes, and does not substitute for quotas or object-level permissions.

Too broad a scope can let a local fault block all tenants. Too narrow a scope causes tracked state to grow unchecked. Choose based on dependency topology, measure false blocking, and limit probe calls during recovery.

## 12. Controls themselves can be abused to lock out business operations

Availability must also be considered when designing anti-abuse measures. A control may protect the system yet inadvertently hand attackers the power to disrupt a victim's work.

### 12.1. Locking accounts or quotas using unverified data

If anyone can submit a victim's username to increment a counter and lock the entire account, brute-force protection becomes a targeted denial-of-service tool.

Similarly, do not consume a buyer's important quota based solely on a `buyerId` in a request without proven authority to act on their behalf. Distinguish caller source, targeted object, and authenticated actor, then choose limits aligned with the protection goal.

Delays, step-up verification, and access recovery mechanisms must be evaluated alongside false-positive rates. Do not automatically unlock permissions against policy to solve this difficulty.

### 12.2. Modifying or canceling another person's objects

A hold-cancellation endpoint missing ownership checks can continually cancel real customers' carts. In an approval workflow, a recall or return endpoint with broken permissions can stop users from ever completing their work.

Thus, protecting availability includes protecting the right to **continue and finish** a workflow belonging to an authorized actor. Object permissions, state, and version must all be checked on edits or cancellations.

### 12.3. Exclusive handlers becoming bottlenecks

In an approval workflow, an assigned person may be absent or deliberately unresponsive. Handling SLAs, alternates, reassignment permissions, and notification or escalation paths must be defined.

Expiration does not mean automatic approval. Alternate paths must still preserve rules like no self-approval, right organization scope, and exact content under review. If someone is processing concurrently, reassignment needs versioning or locks to avoid two conflicting decisions.

## 13. Observing signs of availability loss and recovery

### 13.1. Measuring valid completed work

**Business goodput** can be understood as the amount of valid work producing correct outcomes within target deadlines. It differs from total processed requests, since duplicate requests or late results can consume resources without adding value.

Metric groups to track:

- Completion rate and latency of valid intents by operation type.
- Requests rejected by admission control or quotas, along with false-positive indicators.
- Open holds, hold age, hold-to-purchase conversion rate, and concentration by actor group.
- Expiration lag past deadline; age of unresolved `COMMITTING` states.
- Job count, size, and oldest item age in queues/outboxes.
- Running job counts, connection/lock wait times, and per-dependency load.
- Retry amplification factor, dedup counts, and idempotency conflict counts.
- Time to return to target thresholds after the load source stops.

Do not turn every user ID or hold ID into unbounded metric labels. Observability cardinality can also exhaust memory or drive up cost. Use bounded aggregation dimensions for metrics and trace details through appropriately controlled logs.

### 13.2. Evidence needed for investigation without becoming an overload source

For critical decisions, trace actor, tenant, operation, object, version, outcome, reason, and correlation ID. Do not log authentication secrets or unnecessary sensitive payment data.

For high volumes of rejected requests, use aggregate counters and rate-limited logs per policy. Mandatory evidence for committed business changes must still be persisted durably; do not apply arbitrary sampling that loses mandatory decision history.

### 13.3. Operational runbooks must protect what unsticks the system

When availability loss occurs:

1. Identify affected operations and customer groups via business outcomes, not just server health.
2. Locate the bottleneck: held inventory, quotas, data locks, queues, or slow dependencies.
3. Shed work-creating inputs at the right scope; protect capacity for confirmation, expiration, and reconciliation.
4. Handle uncertain states according to the state machine; never delete counters or manually inflate inventory to make metrics look clean.
5. Reopen gradually when both latency and backlog recover, while watching client retries.
6. Perform final reconciliation across resources, intents, and outcomes to catch leaks or duplicate effects.

If special operational interventions are needed, they require permissions, execution conditions, and audit trails. An admin backdoor bypassing all invariants creates new risks right when the system is hardest to observe.

## 14. Testing availability via business outcomes

Tests should run with defined load profiles and datasets, with both stress flows and legitimate flows observed independently. The table below lists design test cases, not measured results of a specific deployment.

| Scenario | What must be proven |
| --- | --- |
| One buyer creates holds continuously | Does not exceed open hold quota; other customers can still create and complete purchases within target load |
| One request contains too many lines or oversized quantity | Blocked before expensive work; leaves no partial resources held |
| Two requests race at quota boundary | Open holds never exceed limit; losing request does not leak counter |
| Two requests race for the last unit | No negative inventory, no two holds claiming the same unit |
| High hold-creation load | Confirmation, expiration, and reconciliation flows retain their protected capacity share |
| Expiration worker pauses then resumes | Eligible `ACTIVE` holds are reclaimed; inventory is not incremented twice |
| Expiration races with payment start | Only one branch wins per time and state conditions; never both expired and paid |
| Payment gateway slow or unresponsive | Concurrent work capped at threshold; unknown states properly reconciled |
| Full queue | No false acceptance reported; waiting work does not grow unbounded |
| Synchronized client retries | Retries are bounded; same intent creates no extra holds or payments |
| Multiple application instances | Local limits and global quotas are distinguished; no quota bypass by hitting another server |
| One tenant consumes heavy resources | Protected tenants are not starved per defined objectives |
| Cancel action targeting someone else's hold | Blocked by object permissions; legitimate customers keep their workflow |
| Process crash between quota claim and hold insert | Transaction rolls back or recovers consistently; quota is not permanently lost |
| Abusive load source stops | Queues drain, resources free up, and goodput recovers within target time |

### 14.1. Use measurements suited to each layer

Unit tests suit checking expirations, state transitions, retryable error classification, and decisions against known quotas. Use controllable clocks instead of forcing tests to wait several real minutes.

Database integration tests verify conditional updates, locks, rollbacks, and unique constraints. Create independent transactions and synchronize contention points; repository mocks do not prove real atomicity.

Actor-grouped load tests verify limits, fairness, and goodput. Record server configurations, datasets, instance counts, incoming load, and dependency states so results are comparable.

Fault and recovery tests simulate slowness, dropped responses, worker restarts, duplicate events, and overdue jobs. After recovery, verify both performance and inventory, quota, and payment invariants.

### 14.2. Do not test only that load generators are blocked

A control blocking all requests achieves a high abuse-block rate while reducing availability to zero. Maintain a cohort of legitimate intents with reasonable expectation of service and measure their actual completion.

Do not count overload responses as successful purchases just because they returned quickly. Separate at least three outcomes: business completion, policy-compliant rejection, and failure to complete due to unavailability. Uncertain cases must keep being tracked during the observation window.

## 15. Objective specification and acceptance criteria template

A concise specification should clearly state:

```text
Critical operation:
  Who is allowed to do what, and what is the final business outcome?

Contested resources:
  Inventory, slots, quotas, connections, locks, workers, or external budgets?

Load profile:
  Legitimate load, bursts, abusive load, actor count, instance count,
  data scale, and dependency assumptions.

Limits and fairness:
  Which limits per user, tenant, object, and whole system?
  Which capacity slice is protected for completion/recovery work?

Observability targets:
  Completion rate, latency, expiration lag, queue age,
  false-positive rate, and time to return to normal.

Correctness:
  Invariants, object permissions, state machine,
  transactions, business locks, and idempotency to preserve.

Overload or dependency failure:
  Which paths reject, delay, degrade, or reconcile?
  What must never be skipped to raise response rates?

Recovery and evidence:
  Who or which worker handles overdue work?
  How to verify resources freed accurately with no duplicate effects?
```

### 15.1. Example of clearly scoped acceptance criteria

Suppose a test environment has 1,000 inventory units, legitimate customers buy 1 unit per intent, and legitimate load is 2 intents per second for 5 minutes. The stress group consists of 10 authenticated accounts that only create and abandon holds, sending 100 requests per second total. This group does not pay, cannot create more accounts, and cannot change verified identities.

With a limit of 2 open holds per account and 2 units per hold, the stress group can simultaneously hold at most 40 units. Maximum legitimate demand during the run is 600 units, so the example has enough stock to observe load effects without confusing them with genuine supply exhaustion.

Criteria for this run can be set as:

- At least 99% of legitimate intents complete the simulated payment flow accurately within 5 seconds; the simulator has a fixed response time in the test profile.
- Hold limits are never exceeded and inventory counters never go negative.
- At least 99% of eligible abandoned `ACTIVE` holds are reclaimed within 30 seconds after expiration.
- After stopping stress load, queue age and legitimate-flow latency return to defined baseline thresholds within at most 60 seconds.
- Replaying the same intent generates no additional holds or payments.

These are testing criteria, not a claim that any system passes. Specific configurations and baseline thresholds must be recorded before running. If expanding adversaries to many new accounts, multiple tenants, or failing payment dependencies, the load profile must expand and corresponding controls be added; results from a narrow scenario do not prove all cases.

Business availability is demonstrated through **valid work still completing, resources being allocated within bounds, and error states having clear recovery paths**. Every anti-abuse control must be evaluated on both its ability to protect resources and its ability to serve legitimate actors, while preserving the workflow's safety conditions.
