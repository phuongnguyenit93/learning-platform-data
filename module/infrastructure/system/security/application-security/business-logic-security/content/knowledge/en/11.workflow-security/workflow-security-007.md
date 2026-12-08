# Workflow abandonment: protecting systems when workflows are abandoned

In the **Workflow Security** chapter, workflow abandonment is the situation where an initiated workflow is not continued to its final outcome by the user or a system component. The user may close the browser, change their mind, lose connectivity, or fail to return for a verification step. A worker may also stop after reserving resources without recording an outcome.

For the business logic protection module, the goal is not merely deleting draft data. An abandoned workflow can hold inventory, discount codes, quotas, or resource usage rights; it may also have sent a request with external side effects. An abuser can intentionally create many workflows and abandon them at the exact right step to exhaust resources or exploit faulty reclamation.

This lesson uses a checkout example with temporary inventory holds. The focus is distinguishing user presence, resource hold limits, and actual outcomes; and from there designing expiration, resumption, cancellation, and reconciliation while preserving business invariants.

After this lesson, you will be able to:

- Identify remaining resources and obligations in an abandoned workflow.
- Design server-controlled durations, extensions, and resumption conditions.
- Reclaim resources without creating races with payment or completion steps.
- Handle timeouts, restarted workers, and late external outcomes.
- Test intentional resource hoarding, extension abuse, and repeated reclamation.

## 1. Leaving the screen does not mean the workflow failed

Consider an order flow:

```text
Create checkout → Hold inventory → Initiate payment → Confirm outcome → Complete
```

The user closes the tab after holding inventory. The server receives no reliable signal indicating they will not return. The user might open the checkout on their phone or may simply have lost connectivity temporarily.

Conversely, if the tab is closed after the payment request was sent, the external transaction may still succeed. The frontend failing to call the final endpoint does not prove funds were not captured.

Three concepts must be separated:

| Concept | Meaning | Sufficient to release all resources? |
| --- | --- | --- |
| No further interaction | No new user action observed for a period of time | No |
| Resource hold expired | The time window policy permits temporary resource holding has elapsed | Only when release conditions of the resource and current step are met |
| Final outcome reached | Definitely known the workflow completed, cancelled, or failed per authoritative source | May convert or release corresponding resources |

Do not use tab-close events, JavaScript unload callbacks, or disconnect status as the sole decision source. Those signals can be missing, duplicated, or deliberately manipulated by the client.

## 2. What can remain held inside a workflow

Before picking a timeout number, inventory the resources and obligations of each step.

| Resource or data | Risk when workflow is abandoned | What must be defined |
| --- | --- | --- |
| Held inventory | Items cannot be sold to others | Hold duration, extension rights, and reclamation method |
| Promo code usage | Other customers cannot use codes even without orders | When temporarily held, genuinely consumed, or usage restored |
| Purchase or business limits | Limits occupied by incomplete requests | Distinguish held portion from used portion |
| Seats or appointments | Occupied slots reduce service capacity | Hold rules, queues, and confirmation timing |
| External payment or authorization requests | Funds or limits may have been affected | External operation status and reconciliation process |
| Uploaded files and draft data | Increases storage usage and data retention | Storage, access, and post-obligation deletion policies |
| Pending queued messages | Old worker may resume after workflow changed | Operation identifier, version, and execution conditions |

One workflow may hold multiple resources with different lifetimes. An inventory hold expiring does not mean payment evidence or idempotency records can be deleted immediately.

Specific durations are product decisions based on resource characteristics, UX, and reconciliation obligations. There is no single TTL value safe for every workflow.

## 3. Abuse pattern: creating many workflows and stopping at the right moment

A common scenario:

1. An actor creates checkouts for a scarce item.
2. The system holds item quantities before the customer commits to payment.
3. The actor does not complete checkout, instead calling extensions or continuously creating new checkouts.
4. Many units are held, causing legitimate customers to see out-of-stock.

This is business logic abuse even when every request is syntactically valid and each account stays under a tiny threshold.

Other variants include:

- Creating many drafts to consume system-wide promotion quotas.
- Using multiple tabs or accounts to bypass per-session hold limits.
- Simulating heartbeats to never be considered inactive.
- Calling release repeatedly so item counts are added back multiple times.
- Resuming an expired checkout while still using old prices or permissions.
- Causing an old worker to execute payment after the user already created a new workflow.

Therefore, abandonment protection must simultaneously control allocation, extension, side-effect execution, and reclamation. A nightly cleanup job addresses only a small fraction of the problem.

## 4. Defining states and reclamation conditions

A checkout example might use these states:

| State | Meaning | Handling when corresponding deadline passes |
| --- | --- | --- |
| `DRAFT` | Not yet holding critical resources | Close draft per policy |
| `HELD` | Holding inventory, no payment dispatch intent recorded yet | Can expire and return local resources if guards still hold |
| `PAYMENT_PENDING` | Durable payment intent recorded, may be sending or awaiting result | Reconcile or cancel operation per protocol; do not assume unpaid |
| `RECONCILING` | Clarifying external outcome | Continue reconciling and managing related resources |
| `COMPLETED` | Order and payment confirmed per workflow | Not handled by hold expiration mechanism |
| `EXPIRED` | Expired along a permitted branch | Reclamation must be completed or explicitly tracked via dedicated process |
| `CANCELLED` | Cancelled per rules of the corresponding step | Does not mean all external effects vanish automatically |
| `FAILED` | Confirmed definite failure | Release remaining holds per rules |

The lifecycle of resource holds should be modeled separately, for example:

```text
HELD → CONSUMED
HELD → RELEASED
```

`CONSUMED` means the hold converted into an official order commitment or allocation. `RELEASED` means the hold was returned. Both branches must never execute for the same hold.

In a single-database example, transitioning checkout from `HELD` to `EXPIRED` and releasing the hold commit together. If resources reside in another service, a pending reclamation state or task such as `RELEASE_PENDING` is needed; never report resources returned simply because a message was sent.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> HELD: valid inventory hold
    DRAFT --> EXPIRED: draft expires
    HELD --> EXPIRED: expire and reclaim locally
    HELD --> CANCELLED: cancel before sending payment
    HELD --> PAYMENT_PENDING: record payment intent
    PAYMENT_PENDING --> COMPLETED: confirm success
    PAYMENT_PENDING --> RECONCILING: unknown outcome
    PAYMENT_PENDING --> FAILED: confirm final failure
    RECONCILING --> COMPLETED: reconciliation succeeds
    RECONCILING --> FAILED: reconciliation fails finally
```

The diagram only depicts one business scope. If authorization voids, refunds, or cancelling confirmed orders exist, dedicated actions and evidence are needed rather than returning directly to `DRAFT`.

## 5. Invariants to preserve when workflows are abandoned

For a SKU in the example, model:

```text
sellable = onHand - committed - held

sellable >= 0
held >= 0
committed >= 0
```

Where:

- `onHand`: baseline quantity available for allocation in the inventory model in use.
- `committed`: quantity committed to valid orders.
- `held`: quantity still held by unconsumed and unreleased reservations.

When a reservation is consumed, the corresponding quantity moves from `held` to `committed`, never returning to sellable stock. When released, the corresponding quantity leaves `held` and can return to `sellable` per the inventory model.

Additional invariants:

1. A reservation is released or consumed at most once.
2. Checkout must not complete using an already-returned reservation.
3. A payment operation with an unknown outcome is not treated as never having occurred merely because the user stopped interacting.
4. Deadlines and extension decisions are server-controlled.
5. Workers, callbacks, and resume requests must match the exact checkout, organization, and operation generation.
6. Retry results must not create a new checkout or hold beyond the original intent.

An expired reservation not yet processed for reclamation must still be represented consistently in counts. Do not exclude it from `held` calculations in one place while still letting checkout consume it elsewhere.

## 6. Designing leases: time-limited temporary usage rights

A lease is a right to hold a resource for a bounded period. Data may include:

```text
reservationId
workflowId, tenantId, resourceId, quantity
state
createdAt
expiresAt
version or generation
releasedAt / consumedAt
```

The server computes `expiresAt`. The client may show a countdown but must not extend the deadline by sending a future timestamp.

An unambiguous rule is:

```text
valid when now < expiresAt
expired when now >= expiresAt
```

Completion, extension, and cleanup paths must share the exact same boundary semantics. Pick an authoritative time source and timestamp semantics aligned with the database; do not rely on browser clocks or skewed comparisons across machines.

Distinguish three types of limits:

| Limit | Purpose |
| --- | --- |
| Inactivity duration | Decide whether to remind or close a low-commitment draft |
| Resource hold duration | Bound how long a resource allocation is temporarily held |
| External outcome wait limit | Trigger checks or reconciliation, does not itself prove failure |

Do not reuse one timestamp column with three different meanings without per-state rules.

### Extensions must not turn into infinite holds

An extension policy may require:

- Caller has permission on that exact workflow and resource.
- Workflow remains in an extendable state and the lease has not expired.
- Server-verified business progress if policy requires it.
- Does not exceed extension count limits or maximum lifetime since initial grant.
- Does not exceed actor-level and system-wide resource hold limits.

Example of capping infinite lifetimes:

```text
newExpiresAt = min(now + extension, createdAt + maximumLifetime)
```

The formula is only part of the check. If `newExpiresAt` is no longer after `now`, or the lease already expired, do not silently revive the old reservation. Re-issuing must verify inventory, price, and permissions like a fresh allocation per policy.

Heartbeats, reopening the screen, or calling read APIs do not by themselves prove progress. If every request slides `expiresAt`, an automated client can hold resources forever.

## 7. Cleanup must race safely with completion and extension

Suppose checkout C is `HELD` and near expiration:

```text
Thread A: reads C, sees payment may begin
Thread B: reads C, sees reclamation deadline passed
Thread B: returns inventory to stock
Thread A: sends payment request and records order
```

The system could accept money for inventory already given to another customer. Checking time at the start of a request and writing unconditionally at the end does not resolve this race.

A single decision boundary is required. For example, all operations on the checkout lock the workflow row before deciding:

```text
start payment:
  lock workflow
  check permissions, state = HELD, version, and valid lease
  verify reservations are still HELD and belong to exact content
  write operationId and durable payment intent
  transition to PAYMENT_PENDING
  commit

reclaim expired:
  lock workflow
  re-read authoritative state and time
  only reclaim HELD branch if expired
  and no pending payment intent exists to handle
  release reservations exactly once
  transition to EXPIRED
  commit
```

If the payment branch wins, cleanup may no longer apply direct `HELD` reclamation rules. If cleanup wins, the payment step no longer has valid reservations to consume.

Extensions must also participate in the same protocol. A job may have found due checkouts from an earlier query, yet after acquiring processing rights must re-check because a valid request may have extended it.

Conditional updates on state, version, and deadline can replace pessimistic locking. What is mandatory is that only one competing decision commits, and every write path obeys the chosen mechanism.

## 8. Reclaiming exactly once in a local database

The SQL below illustrates the transaction structure; exact syntax and locking must fit the database management system in use.

```sql
BEGIN;

SELECT id, state, version, expires_at, payment_operation_id
FROM checkout
WHERE id = :checkout_id
  AND tenant_id = :authorized_tenant_id
FOR UPDATE;

-- Application re-checks:
-- state = HELD
-- expires_at <= :authoritative_now
-- no unhandled payment intent exists
-- then locks and reads related reservations.

UPDATE reservation
SET state = 'RELEASED',
    released_at = :authoritative_now,
    version = version + 1
WHERE id = :reservation_id
  AND checkout_id = :checkout_id
  AND tenant_id = :authorized_tenant_id
  AND state = 'HELD';

-- Adjust held quantity only if UPDATE reservation affected exactly one row.
UPDATE inventory
SET held_qty = held_qty - :reserved_quantity
WHERE sku_id = :sku_id
  AND tenant_id = :authorized_tenant_id
  AND held_qty >= :reserved_quantity;

-- Require exactly one inventory row updated; otherwise roll back.

UPDATE checkout
SET state = 'EXPIRED',
    version = version + 1
WHERE id = :checkout_id
  AND tenant_id = :authorized_tenant_id
  AND state = 'HELD'
  AND version = :locked_version;

-- Write mandatory audit, release state, and outbox in the same transaction.
COMMIT;
```

The application must branch on the updated row count of each statement. If the reservation is already `RELEASED` or `CONSUMED`, do not run the `held_qty` subtraction again. If the inventory condition does not match, that may be a consistency error requiring rollback and investigation, not a reason to skip and report success.

For checkouts with multiple reservations, process the full resource set under a consistent locking protocol and mark expired only once local model conditions complete. Creating holds, consuming, and releasing must collectively protect inventory figures.

Do not use an in-memory worker flag to remember "already returned stock." Workers can restart, have multiple replicas, or receive the same job again. Durable state and conditional updates are the basis against duplicate reclamation.

## 9. Java illustration: choosing action when deadline passes

The code below distinguishes local expiration from needing reconciliation. This is a decision function over loaded server data; it does not replace transactions, permission checks, or release operations. The example uses Java 14+ switch expressions.

```java
import java.time.Instant;
import java.util.Objects;

enum CheckoutPhase {
    DRAFT,
    HELD,
    PAYMENT_PENDING,
    RECONCILING,
    COMPLETED,
    EXPIRED,
    CANCELLED,
    FAILED
}

enum DeadlineAction {
    KEEP,
    EXPIRE_LOCAL,
    RECONCILE,
    NO_OP
}

final class AbandonmentPolicy {
    private AbandonmentPolicy() {
    }

    static DeadlineAction decide(
            CheckoutPhase phase,
            Instant deadline,
            Instant authoritativeNow) {
        Objects.requireNonNull(phase);
        Objects.requireNonNull(deadline);
        Objects.requireNonNull(authoritativeNow);

        return switch (phase) {
            case COMPLETED, EXPIRED, CANCELLED, FAILED ->
                    DeadlineAction.NO_OP;
            case DRAFT, HELD ->
                    authoritativeNow.isBefore(deadline)
                            ? DeadlineAction.KEEP
                            : DeadlineAction.EXPIRE_LOCAL;
            case PAYMENT_PENDING, RECONCILING ->
                    authoritativeNow.isBefore(deadline)
                            ? DeadlineAction.KEEP
                            : DeadlineAction.RECONCILE;
        };
    }
}
```

`deadline` carries per-state meaning: draft limit, hold limit, or timestamp when payment reconciliation is needed. The data layer must pass the corresponding field. Never arbitrarily pass an old hold deadline as evidence that a pending payment failed.

The function assumes the state invariant is maintained: once payment intent is recorded, the workflow may no longer stay in `HELD`. The executing service still must verify reservations, operations, and versions after acquiring update rights. Discovering `HELD` alongside an unknown-outcome payment is an inconsistent state needing resolution, never using `EXPIRE_LOCAL` to ignore the contradiction.

Terminal states return `NO_OP` for this deadline task. If unreclaimed resources or post-terminal reconciliation obligations exist, they must have dedicated tracking processes; `NO_OP` does not prove no work remains across the entire system.

## 10. Stale workers and work executing after lease changes

A worker may read a workflow, pause long due to network issues, and then resume after the workflow expired or was reassigned. If the worker only holds an ID, it can apply a stale decision onto a new version.

Example:

```text
Worker A receives work for generation 8
A's lease expires
Worker B receives generation 9 and processes per new data
Worker A resumes from generation 8 data
```

A common mechanism is a monotonically increasing generation token or fencing token. When the worker writes results, the authoritative target checks it still holds the matching generation. Internal updates can include a condition:

```sql
UPDATE workflow_task
SET state = :next_state,
    version = version + 1
WHERE id = :task_id
  AND generation = :claimed_generation
  AND state = :expected_state;
```

If zero rows update, the worker is no longer considered a valid owner of that decision. It must not fetch the new version and automatically retry an intent that may already be obsolete.

A token only works where it is checked. If a worker calls an external payment API that does not understand fencing tokens, checking generation in the database after the call cannot undo captured funds.

For external effects, stable operation identifiers, recipient idempotency if available, outbox, and proper reconciliation are needed. Worker lease expiration does not by itself prove the old worker never sent the request.

Distinguish inventory-hold leases from worker-assignment leases. Extending processing authority for a task must never silently extend the customer's inventory-holding right.

## 11. Payment results arriving after user abandonment

When external outcome evidence arrives, reconcile:

- Organization, checkout, and related transaction.
- Operation identifier created before dispatch.
- Corresponding amount, currency, and content revision.
- Notification source, authenticity, and event-processed state.
- Current operation outcome and prior reconciliation decisions.

Do not simply look up a checkout by email or current cart and mark it succeeded. The user may have created another checkout after the previous session expired.

Distinguish scenarios:

| Scenario | Handling approach |
| --- | --- |
| User closed tab but payment succeeded | Complete the exact identified operation using authoritative data; do not depend on frontend return |
| Timeout on send, outcome unknown | Retain unknown state and reconcile, do not release resources along the not-sent branch |
| Confirmed definite failure | Release holds per protocol and persist outcome durably |
| Success callback redelivered | Do not consume reservation or record funds a second time |
| Success arrives for an old operation in an abnormal state | Record evidence, reconcile, and run appropriate remediation; do not ignore just because workflow closed |

If the system genuinely receives funds after inventory can no longer be allocated, that is a business exception requiring handling such as fulfilling per policy or refunding. Do not alter data to pretend funds were never received, and do not assign that outcome to a new checkout.

Before releasing resources of a dispatched operation, require grounds that the effect did not occur or was invalidated per protocol. "No callback received after some time" is not sufficient grounds.

## 12. Resumption, cancellation, and recreation are three distinct intents

### Resuming a still-valid workflow

When the user reopens the link, the server checks object-level permissions, state, version, and deadline. The server returns real state rather than resuming based on the last screen the browser remembers.

If still resumable, permit only currently valid actions. Price, discount eligibility, or expired verifications may need re-checking per policy; valid resource hold duration does not guarantee all other data remains valid.

### Explicit cancellation

Cancellation requires authentication, object-level permission, and state-dependent conditions. Cancelling a `HELD` checkout before recording payment intent differs from requesting cancellation while payment is pending.

With an external operation in progress, the API can record the cancellation request and enter the corresponding processing flow. Do not return "completely cancelled" if the system has only just begun requesting cancellation at the provider.

### Recreating after expiration

A new checkout requires a fresh check of resources, price, permissions, and promotions. Do not resurrect a released reservation by resetting the old status.

Users may be allowed to copy cart contents, but copied data is an input suggestion, not authority to keep using old prices or holds. The old workflow must still be retained long enough to handle retries and late outcomes.

## 13. Control resource holding right at allocation time

Good reclamation is still insufficient if one actor can continuously re-grab all resources right as they are released.

Control layers can include:

| Control | Purpose |
| --- | --- |
| Limit concurrent workflows or held quantities | Bound simultaneous occupancy |
| Rate limit creations and extensions | Prevent continuous hold cycling |
| Maximum lifetime | Block eternal holds via heartbeats or extensions |
| Quotas on scarce resources | Prevent a group of actors from exhausting one SKU or appointment slot |
| Allocate resources when needed | Avoid holding scarce resources at a low-commitment draft step |
| Queues or appropriate allocation mechanisms | Reduce contention for grabbing resources via request speed |
| Risk checks at allocation or extension | Increase abuse cost based on real signals |

Do not count solely by session if users can easily create new sessions. Depending on the model, combine account, organization, business object, and risk signals. Shared IPs or shared devices should not be treated as conclusive proof of the same person.

Checking quotas and then granting reservations also needs race protection. Two requests both reading "currently holding 0" must not both exceed the permitted limit. Limits must rely on authoritative data, including holds awaiting external outcomes.

Tracking total duration and quantity of held resources is often more informative than just counting expired checkouts. A legitimate customer may abandon a few drafts; another actor may continuously hold large quantities while looking normal on any single request.

## 14. Durable cleanup: rescanning, retrying, and tracking reclamation

A cleanup job must not treat an initially queried ID list as final authority. The list is only candidates; each workflow must be re-read and verified at execution time.

An operational design can include:

- Querying candidates by state and deadline with appropriate indexes.
- Processing in bounded batches, avoiding long locks over large sets.
- Claiming processing rights and re-checking conditions before updating.
- Controlled retries for transient errors.
- Periodic sweeping to catch items missed when workers stopped.
- Tracking cross-service reclamation operations until confirmed.
- Routing unresolvable errors to an investigation or reconciliation queue.

Cache TTLs do not perform these steps. A Redis key or cache entry disappearing does not mean inventory in the database was returned, promo codes were restored, or external payments were voided.

If a separate inventory service handles release messages, a stable reservation identifier and idempotent release operation are required in that service itself. A transaction recording checkout state does not automatically create an atomic transaction with the inventory database.

Do not delete the workflow first and send reclamation requests afterward. Losing linking evidence can leave the application unable to tell which resources to return or which callbacks to reconcile.

## 15. Idempotency, trails, and data deletion

A checkout creation request may have succeeded while the response was lost. If the checkout subsequently expires, a client retrying with the same idempotency key should not automatically create a new checkout and hold inventory again.

Rules must be clear:

```text
same identified intent → return existing corresponding result or object
new intent → new key and fresh resource-allocation checks per API contract
```

When the workflow has expired, the API can indicate the old object expired or return the saved result together with how to query current state. Do not use the old result to assert the reservation is still valid today.

Retain enough data or tombstones per policy to:

- Recognize already-created or already-released operations.
- Prevent reprocessing duplicate events and requests within the supported window.
- Reconcile late outcomes by old identifiers.
- Explain resource and payment decisions.

Retention periods for idempotency, processed events, payment data, and drafts may differ. Delete unnecessary sensitive data per retention policy while preserving minimal identifiers and evidence needed for invariants and reconciliation obligations.

An expired idempotency cache must not drop long-term constraints such as "this reservation is released at most once" or "this payment operation creates no additional order." Those constraints require appropriate durable business data.

## 16. Testing abandonment and race scenarios

### Testing expiration and resumption

| Scenario | Result to preserve |
| --- | --- |
| Close tab while `HELD` | Does not depend on browser signals; server handles by lease |
| Call resume before deadline | Verify permissions and current conditions, do not create duplicate reservation |
| Call exactly at `expiresAt` | Behavior matches published `now >= expiresAt` rule |
| Client sends future deadline or forged clock | Does not alter authoritative deadline |
| Call extension after already released | Does not resurrect old reservation |
| Continuous heartbeats exceeding max lifetime | Does not hold resources infinitely |
| Open another person's or org's checkout | Blocked by object-level authorization |

### Testing atomicity and duplicate handling

| Scenario | Result to preserve |
| --- | --- |
| Two workers concurrently reclaim one reservation | Transitions to `RELEASED` only once, quantity returned exactly once |
| Crash between reservation and inventory updates | Transaction rolls back or completes atomically per design |
| Cleanup reads candidate then user validly extends | Cleanup re-checks and does not use stale deadline |
| Cleanup runs concurrently with payment start | Only one branch wins decision rights, never both returning stock and starting valid payment |
| Completion runs concurrently with release | Never both `CONSUMED` and `RELEASED` for the same reservation |
| Retry creating checkout with old key after expiration | Does not silently create a new hold |
| Release message delivered repeatedly | Resource-holding service does not return stock a second time |

### Testing external effects and stale workers

- Send payment successfully but lose response: do not release solely because of timeout.
- Old-generation worker resumes after new worker claimed work: stale updates blocked at authoritative target.
- Success callback arrives after user already created a new checkout: reconcile only against the old operation.
- Duplicate or out-of-order callbacks: do not create extra orders or consume resources again.
- Inventory service temporarily down when receiving release request: process keeps tracking unreturned resources.
- Cleanup job stops for a period and restarts: catches up on overdue holds.
- Concurrent creations and extensions across multiple sessions: overall actor and resource limits still hold.

For time tests, use a controllable clock at the policy layer and integration-test transaction boundaries against the system's real time source. Merely waiting with `sleep` and checking a sequential request does not prove races are resolved.

When an operation is rejected, check reservation, inventory, outbox, payment transactions, and success audits as well. An HTTP error is insufficient if side effects were created beforehand.

## 17. Observability to distinguish natural abandonment from abuse

Metrics should attach to resources and stages:

| Metric | What it helps detect |
| --- | --- |
| Count and total duration of held resources | Actual occupancy levels |
| Overdue holds not yet finished reclaiming | Cleanup lag or cross-service errors |
| Creation, extension, and completion rates per actor group | Behavior of holding resources while rarely completing |
| Extension and re-allocation counts for the same resource | Continuous hold-cycling loops |
| Age of operations undergoing reconciliation | Risk of prolonged unknown external outcomes |
| Updates blocked due to stale version or generation | Contention, slow workers, or flawed work-claiming design |
| Discrepancy between reservations and inventory figures | Violated data invariants |

Audits should record workflow, reservation, operation, actor, before–after states, versions, deadline used, and decision reason. Clearly distinguish "reclamation requested" from "resource return confirmed."

High abandonment rates can also stem from poor UX or payment failures. Use combined signals to investigate and tune policy, rather than treating every expired checkout as an attack.

## 18. How to apply this to your workflow

1. List every point where the workflow creates temporary resources, temporary privileges, or external obligations.
2. For each point, define completion, cancellation, expiration, and reconciliation conditions.
3. Define invariants across held, consumed, and released resources.
4. Choose server-controlled durations and extension caps; distinguish resource hold limits from outcome wait limits.
5. Design a consistent protocol for allocation, extension, consumption, and reclamation.
6. Bind workers, events, and retry requests to exact objects, versions, and operation identifiers.
7. Retain evidence long enough for resumption, reconciliation, and deduplication; delete data under a separate policy.
8. Test abandonment at every boundary, including before commit, after commit, and after dispatching external effects.

A secure workflow must uphold business rules even when nobody keeps clicking buttons. Resource holds need limits, reclamation must execute at most once, and unknown outcomes must be reconciled rather than turned into failures by a timer alone.
