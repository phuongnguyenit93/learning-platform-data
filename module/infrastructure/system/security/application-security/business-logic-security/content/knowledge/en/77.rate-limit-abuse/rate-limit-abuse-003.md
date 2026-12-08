# Inventory claim velocity — Controlling the rate of inventory holds

## 1. Problem: the system is up, yet customers have nothing left to buy

In the **Rate Limit Abuse** chapter of the business logic security module, inventory claim velocity is the rate at which a subject or group of subjects creates holds on inventory, tickets, seats, or service slots. The asset to protect is legitimate users' access to finite supply.

A hold request can satisfy schema validation, be authenticated, and stay below normal request rate limits. Yet a sequence of hold-and-abandon requests can keep items continuously unavailable while the system sells almost nothing.

OWASP API6 lists bulk purchasing of items and hoarding reservation slots as examples of abusing sensitive business flows. This shows that protecting server resources alone is insufficient to protect purchasing opportunity. See [API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

After this lesson, learners will be able to:

- Distinguish request rate, claim creation rate, active held quantity, and total purchased quantity.
- Write invariants for inventory, quotas, and hold durations.
- Choose appropriate limit scopes, time algorithms, and counting units.
- Combine transactions, state machines, object-level authorization, and idempotency to resist abuse.
- Test concurrent contention, retries, expiration, and identity changes.

Numbers and data models in this lesson are **design examples**, not universal thresholds for every product. The SQL section illustrates a single authoritative inventory source; multi-region distributed systems require dedicated allocation mechanisms.

## 2. Defining the right counted action

### 2.1. Claims differ from requests and completed orders

In this lesson, a **claim** is a record holding a number of inventory units for a subject for a defined duration. A new claim is only considered successful once the transaction creating the claim and reserving inventory has committed.

| Quantity | Unit | Example |
| --- | --- | --- |
| Request velocity | Requests per interval | 30 calls to the hold API in one minute |
| Claim velocity | New claims or newly held units per interval | 6 units granted holds within a 60-second window |
| Active held units | Units currently accounted as held | Currently holding 2 items total |
| Committed purchase units | Units finalized for purchase per policy | Purchased 2 items in the sale event |
| Hold duration | Duration a resource remains held | One claim holds inventory for at most 120 seconds |

A single request with `quantity=20` can tie up more supply than 20 requests each holding one unit. Thus, for inventory, counting by units is often necessary alongside counting claims.

A retried request may be a new HTTP transmission yet still belong to the same hold operation. It must not create another claim or extend the hold again.

### 2.2. Three budgets to keep separate

1. **Request admission budget:** protects CPU, connections, authentication, and queries.
2. **Time-based claim creation budget:** restricts continuously obtaining new holds.
3. **Occupancy and purchase budget:** bounds currently held units and total finalized purchases.

Canceling a claim can return items to stock and decrease active held units. It must not necessarily refund the claim creation budget within the time window. If every cancellation erased claim history, an abuser could hold, cancel, and re-hold without limit.

Similarly, "buy at most two items" does not by itself prevent an account from holding two items and abandoning them hundreds of times.

## 3. Abuse example and business impact

Suppose a sale has 200 items, hold duration is 120 seconds, and each account may hold at most 2 items. A group of 100 accounts creates one claim holding 2 items each. Just 100 requests can make all 200 items temporarily unavailable.

Each account may still sit far below 30 requests/minute. The system is not necessarily overloaded, yet genuine buyers still cannot obtain stock.

Variants often requiring review:

| Behavior | Why simple limits fall short | Controls to combine |
| --- | --- | --- |
| One request holding a very large quantity | Request counting ignores quantity weight | Cap quantity and granted unit counts |
| Repeatedly holding and canceling | Refunding full quota enables cycling | Claim history not deleted on cancellation |
| Holding until near expiration and renewing | Each renewal can extend indefinitely | Absolute cap measured from initial creation |
| Changing IP or using multiple sessions | IP keys fail to track the true subject | Limit by actor and inventory pool |
| Calling via web, mobile, and GraphQL | Each endpoint has separate counters | Single policy at the business service |
| Using multiple accounts | Per-account quota misses coordinated clusters | Relationship analysis, queues, and fairer allocation |
| Sending parallel requests | Requests read remaining quota simultaneously | Atomic check and update |
| Confirming after expiration | Stale claim may contend for stock already reallocated | State machine and expiration check under lock |

Do not infer that every user who holds and abandons has malicious intent. Buyers can change their minds, lose connectivity, or hit payment errors. Responses must rest on clear policy and observed impact.

## 4. Writing invariants before picking a rate limiter

### 4.1. Inventory invariant

For simplicity, consider a fixed stock pool without restocking, returns, or transfers:

```text
S = available_units + held_units + committed_units

available_units >= 0
held_units >= 0
committed_units >= 0
```

Where:

- `S` is the total units allocated to the stock pool in the example.
- `available_units` is what can be newly claimed.
- `held_units` is what is accounted to claims in the HELD state.
- `committed_units` is what moved from held to finalized purchase.

When creating a claim of quantity `q`: available decreases by `q`, held increases by `q`. On confirmation: held decreases by `q`, committed increases by `q`. On cancellation or expiration release: held decreases by `q`, available increases by `q`.

This is the lesson's allocation model and does not replace full physical warehouse accounting. Shipments, returns, and supply adjustments require separate business transitions.

### 4.2. Subject and sale invariants

An illustrative policy:

```text
1 <= quantity_per_claim <= 2
held_units_per_actor <= 2
held_units_per_actor + purchased_units_per_actor <= 2
new_claim_units_in_rolling_60s + requested_quantity <= 6
initial_hold_duration = 120 seconds
absolute_hold_lifetime <= 180 seconds
```

These limits are scoped to the same tenant, sale, and stock pool. Total purchase limits must never reset merely because a user creates a new cart or switches devices.

The 180-second cap applies only if the product allows conditional extensions. If no renewal workflow exists, stick to the 120-second limit; do not create a renew endpoint just because a model can support it.

### 4.3. Authorization and data invariants

- Actor and tenant come from authenticated context, not arbitrary client-sent fields.
- SKUs, variants, and warehouses map to authoritative stock pools on the server.
- Only authorized subjects may read, confirm, or cancel a claim.
- Price, discounts, and purchase eligibility are determined from server data.
- A claim can have only one effective terminal state transition.
- Retrying the same operation creates no extra claim, adds no extra stock, and preserves the original creation timestamp.

A low risk score, a valid queue ticket, or a solved CAPTCHA must never carve out exceptions to these invariants.

## 5. Choosing properly scoped limit keys

URL-only keys are usually too shallow; account-only keys can inadvertently mix unrelated sales. Policies must be expressed with explicit data scopes.

| Scope | Purpose |
| --- | --- |
| `tenant + actor + sale + stock_pool` | Controls velocity and occupancy of one subject on one stock pool |
| `tenant + actor + sale` | Caps total purchases across multiple SKUs if product rules specify |
| `tenant + sale + stock_pool` | Protects allocation capacity and throttles pool-wide contention |
| Trusted network source | Sheds request load or supplements risk signals |
| Evidenced identity cluster | Detects coordinated account groups; requires dedicated governance |

`stock_pool` is a server identifier for the actual supply source. If multiple SKU aliases point to the same pool but each alias has its own quota, users can cycle aliases to exceed limits.

If the quota is "two items for the entire sale," SKU-scoped keys are insufficient. A sale-level budget is needed, and all relevant budgets must be protected within the allocation protocol.

IP does not reliably represent one person. Offices, campuses, and mobile networks put many people behind one IP; one person can also change IPs. Account quotas also do not enforce human-level quotas if creating multiple accounts is allowed.

## 6. Measuring velocity over time consistently

At decision time `t`, one way to define newly claimed units is:

```text
C(actor, t, Δ)
  = sum of quantity across successfully created claims
    with created_at in (t - Δ, t]

Condition to admit new claim:
C(actor, t, 60 seconds) + requested_quantity <= 6
```

This interval excludes the left boundary and includes the right boundary. `created_at` is the authoritative server-recorded decision timestamp, never a client-passed timestamp.

Canceled, expired, or finalized claims still contribute to claim-creation history until they age out of the window. Current state determines occupancy; creation history determines velocity. Never substitute one counter for both.

### 6.1. Count before or after the transaction?

Name quantities clearly:

- `attempt_count`: number of tries, which may increment even when rejected.
- `admission_units`: units permitted by the limiter to proceed, which might not yet create a claim.
- `created_claim_units`: units belonging to committed claims.
- `active_held_units`: units still accounted as held.

If taking Redis tokens beforehand and the claim-creation transaction fails, consumed tokens do not become a "successful claim." Conservative consumption can be accepted to deter continuous probing, provided its semantics are documented and tracked separately.

In the transaction model below, mandatory limits rely on claim history inside the same database. Failed claim creation does not increment `created_claim_units`; an independent attempt limit can still record that try.

### 6.2. Choosing algorithms by commitment semantics

| Algorithm | Characteristics | What to understand |
| --- | --- | --- |
| Fixed window | Easy to implement, low storage | Can produce spikes at boundaries between windows |
| Weighted sliding log | Sums quantities of claims still in window | Requires storing history and atomic operations |
| Approximate sliding window | More compact than full log | Has error; acceptable overshoot must be defined |
| Token bucket | Allows bursts and refills at a rate | Not equivalent to a hard cap over every sliding window |
| Admission queue | Throttles entry into high-contention zone | A queue ticket is not a guaranteed hold on inventory |

For example, a token bucket with capacity `B=2` units and refill rate `r=6` units/minute can admit roughly `B + r × T` units over a long period `T` starting full. Thus, it does not carry the same guarantee as "at most 6 units in every 60-second window."

You can combine a short limit to curb bursts, a long limit to deter cycling, and a cap on concurrent occupancy. Each limit needs its own name, scope, and unit.

## 7. Multi-layered claim creation flow

An illustrative flow:

```mermaid
flowchart TD
    A["Hold request"] --> B["Ingress limits and authentication"]
    B --> C["Normalize SKU, quantity, and check authorization"]
    C --> D["Transaction: claim and lock idempotency"]
    D --> E{"Result already exists?"}
    E -->|"Yes"| F["Return result per current permissions"]
    E -->|"No"| G["Lock actor guard then stock pool"]
    G --> H["Read timestamp and verify current eligibility"]
    H --> I["Check velocity, occupancy, and purchase quota"]
    I --> J["Reserve inventory and create claim"]
    J --> K["Save idempotency result and outbox"]
    K --> L["Commit and return claim with expires_at"]
```

Rejection branches must return accurate reasons without altering inventory. Ingress limits can still affect replay requests under overload; that must not remove the ability to look up an already-created claim.

### 7.1. No step replaces another

- Rate limiters do not prove sufficient stock remains.
- Stock checks do not prove the user is still within quota.
- Idempotency does not stop a user from deliberately generating new keys.
- Authentication does not imply authorization to cancel arbitrary claims.
- A valid session does not make client-sent prices authoritative.

Every path creating or increasing holds—including carts, express checkout, partner APIs, and internal tools—must follow the same business rules or an equivalently authorized and controlled workflow.

If quantity edits are allowed, increasing from 1 to 2 must request 1 additional unit through corresponding checks. Never let an "update cart" endpoint increase held inventory without passing allocation controls.

### 7.2. Binding idempotency to command semantics

Idempotency keys must be scoped to tenant, actor, and operation type. The server computes a fingerprint from the normalized payload, including stock pool, sale, quantity, and fields altering business impact.

- Same key, same fingerprint, claim created: return that claim's result.
- Same key, different fingerprint: reject with conflict.
- Two concurrent requests with same key: one executes; the other waits or receives in-progress status per contract.
- New key with same actor and pool: still checked for velocity, occupancy, and quota.

Replays do not alter `created_at`, `expires_at`, or quantity. Stored results may reflect an already-passed expiration; clients must treat it as the historical operation result and can query current state. Never mint a new claim just to keep an old replay "valid."

## 8. An authoritative transaction design

This section illustrates a PostgreSQL model under **READ COMMITTED** isolation, with a single authoritative writer per stock pool and a locking protocol obeyed by all write paths.

### 8.1. Minimal data model

| Table | Responsibility |
| --- | --- |
| `inventory_stock` | Available, held, and committed counts per stock pool |
| `actor_inventory_guard` | Stable lock row plus actor's held and purchased totals |
| `inventory_claim` | Owner, quantity, creation time, hold expiration, and state |
| `idempotency_operation` | Fingerprint and durably persisted operation outcome |
| `outbox_event` | Events to publish after commit |

The guard's unique key must match the quota scope, in this example `(tenant_id, actor_id, sale_id, stock_pool_id)`. If no guard row exists yet, create it safely using a unique-constraint insert with contention handling; never use an unprotected "SELECT missing then INSERT" sequence.

### 8.2. Locking the guard row before reading history

The following SQL statements are part of the **same transaction**, with parameters bound via the data-access library:

```sql
-- 1. Guard row must exist, match scope, and be locked.
SELECT held_units, purchased_units
FROM actor_inventory_guard
WHERE tenant_id = :tenant_id
  AND actor_id = :actor_id
  AND sale_id = :sale_id
  AND stock_pool_id = :stock_pool_id
FOR UPDATE;

-- 2. Lock stock pool in consistent system-wide order.
SELECT available_units, held_units, committed_units
FROM inventory_stock
WHERE tenant_id = :tenant_id
  AND sale_id = :sale_id
  AND stock_pool_id = :stock_pool_id
FOR UPDATE;

-- 3. Capture decision timestamp after acquiring required locks.
SELECT clock_timestamp() AS decision_at;

-- 4. Use exact decision_at for the history query.
SELECT COALESCE(SUM(quantity), 0) AS claimed_units
FROM inventory_claim
WHERE tenant_id = :tenant_id
  AND actor_id = :actor_id
  AND sale_id = :sale_id
  AND stock_pool_id = :stock_pool_id
  AND created_at > :decision_at - INTERVAL '60 seconds'
  AND created_at <= :decision_at;
```

The history query **does not filter by current state**. Claims transitioned to CANCELLED, EXPIRED, or CONFIRMED still represent holds once granted.

Under READ COMMITTED, the history query is a separate statement executed after acquiring the guard. When all claim creations in the same scope lock the guard first, two transactions cannot concurrently read the same budget and exceed the cap together.

Merely placing `@Transactional` around a `SELECT SUM` and `INSERT` without a proper synchronization protocol provides no such guarantee. Locking the guard also does not stop another write path that bypasses it.

PostgreSQL documents that `FOR UPDATE` locks selected rows and holds the locks until the transaction ends. The design still requires consistent lock ordering to minimize deadlocks. See [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

### 8.3. Using timestamps aligned with decision time

Never take timestamps from the client. If a transaction waits on a lock, the transaction start time may already be stale by the time allocation runs.

In PostgreSQL, `CURRENT_TIMESTAMP` reflects transaction start time, whereas `clock_timestamp()` reflects current wall time when called. The example picks one timestamp after acquiring locks and reuses it consistently. See [PostgreSQL — Current Date/Time](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

Define clearly "when it was granted." Here, `created_at` is the decision timestamp under lock, saved within the transaction; event emission or response receipt times do not replace it.

Transactions should be short—never call payment gateways or wait for user input inside them. Set lock wait timeouts and define retry policies for contention errors. If time sources drift abnormally, never let future timestamps or backward jumps expand quota outside policy.

### 8.4. Conditional inventory update

After checking quotas:

```sql
UPDATE inventory_stock
SET available_units = available_units - :quantity,
    held_units = held_units + :quantity
WHERE tenant_id = :tenant_id
  AND sale_id = :sale_id
  AND stock_pool_id = :stock_pool_id
  AND available_units >= :quantity;
```

The application must verify exactly one row was updated. Zero updated rows means stock could not be allocated from that pool or the target row does not exist; do not proceed to insert a successful claim.

Within the same transaction, the application must also:

1. Increment `held_units` on the guard by the matching quantity.
2. Insert exactly one claim in HELD state.
3. Save server-determined `created_at` and `expires_at`.
4. Save the idempotency result.
5. Append the outbox event.

If any step fails, all hold modifications must roll back. CHECK constraints for positive quantities and non-negative balances can be added; they act as defense-in-depth rather than replacing full transaction logic.

### 8.5. Orchestration illustrated in Java-style pseudocode

The snippet below is **Java-style pseudocode**. Repositories and types represent contracts to implement, not a complete runnable program.

```java
ClaimResult createClaim(AuthenticatedActor actor, ClaimCommand cmd) {
    NormalizedClaim input = normalizeAndValidate(actor, cmd);
    authorizeCreate(actor, input);

    return database.inReadCommittedTransaction(tx -> {
        Operation op = tx.lockOrCreateOperation(
                actor.tenantId(),
                actor.id(),
                "CREATE_INVENTORY_CLAIM",
                cmd.idempotencyKey(),
                fingerprint(input));

        op.requireSameFingerprint(fingerprint(input));

        if (op.completed()) {
            authorizeReadResult(actor, op.result());
            return op.result();
        }

        tx.ensureGuardExists(input.scope());
        Guard guard = tx.lockGuard(input.scope());
        Stock stock = tx.lockStock(input.stockScope());

        Instant decisionAt = tx.databaseTimeAfterLocks();
        Policy policy = tx.loadApplicablePolicy(input.saleId());
        requireSaleOpenAndEligible(actor, input, decisionAt, policy);

        long recentUnits = tx.sumCreatedUnits(
                input.scope(),
                decisionAt.minusSeconds(60),
                decisionAt);

        if (recentUnits + input.quantity() > 6) {
            return tx.rejectAndComplete(op, "CLAIM_VELOCITY_EXCEEDED");
        }

        if (guard.heldUnits() + guard.purchasedUnits()
                + input.quantity() > 2) {
            return tx.rejectAndComplete(op, "ACTOR_ALLOCATION_LIMIT");
        }

        if (stock.availableUnits() < input.quantity()) {
            return tx.rejectAndComplete(op, "STOCK_UNAVAILABLE");
        }

        tx.moveAvailableToHeldOrFail(
                input.stockScope(), input.quantity());
        tx.incrementActorHeld(input.scope(), input.quantity());

        Claim claim = tx.insertHeldClaim(
                input,
                decisionAt,
                decisionAt.plusSeconds(120));

        ClaimResult result = ClaimResult.created(claim);
        tx.completeOperation(op, result);
        tx.appendOutbox("inventory.claim.created", claim);
        return result;
    });
}
```

Thresholds are hardcoded here for clarity; real implementations should pull them from versioned policies aligned with schemas, key scopes, and effective windows.

Here, `rejectAndComplete` persists the rejection for the current operation without modifying stock. If the API chooses this contract, replaying the same key returns the stored rejection; trying a new operation after waiting requires a new key. Another contract may choose not to durably store certain transient errors, which must be clearly specified and tested.

Unexpected failures such as insert errors, constraint violations, or connection drops must never turn into success results. When commit status is unknown, query or retry with the same key to determine the outcome; do not rush to mint a new key.

## 9. State machine for hold, confirmation, and release

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold granted
    HELD --> CONFIRMED: Eligible and unexpired
    HELD --> CANCELLED: Authorized cancellation
    HELD --> EXPIRED: Expired and released
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Valid renewals, if supported, only update expiration on claims still in HELD. They never recreate initial state or alter `created_at`.

### 9.1. Time expiration is not the same as stock return accounting

When `now >= expires_at`, the claim can no longer be used to confirm a purchase. However, if the cleanup worker has not processed it yet, its quantity may still sit in `held_units`.

In this model, stock returns to available only when a release transaction transitions state and updates balances. Worker lag can temporarily reduce sellable supply, yet it must never be "fixed" by simultaneously treating stock as auto-returned and letting the worker add it back again.

Redis key TTLs or key disappearances do not automatically execute database stock-return transactions. The authoritative datastore must record that transition.

### 9.2. Confirmation and expiration must contend on the same claim

All confirmation, cancellation, and expiration paths follow the designed lock order: guard, stock pool, then claim. When multiple entities of the same kind need locking, use a consistent ID order.

Once locked:

- If state is no longer HELD, never reapply balance transitions.
- If confirming while `decision_at < expires_at` and all purchase rules hold, move held to committed.
- If time equals or exceeds expiration, never confirm from this claim; run the release path per policy.
- If release wins first, a subsequent confirmation request must never resurrect the claim.
- If valid confirmation wins first, a subsequent expiration worker must never add stock back.

An update clause like `WHERE state = 'HELD'` combined with checking affected row count helps prevent duplicate execution. All claim, stock, and guard updates must still commit together.

### 9.3. Payment is a separate business step

If payment requires external service calls, never keep database inventory transactions open across network calls. Define payment authorization, verified callbacks, idempotency, and reconciliation explicitly.

Payment success after claim expiration does not automatically permit taking stock from a released claim. The product must have workflows such as requesting reallocation if stock remains, refunding, or routing to reconciliation; avoid finalizing purchases by driving stock negative.

If time protection is needed for in-flight payments, use explicitly designed states or bounded hold extensions. Never let starting payment create an infinite hold.

## 10. Blocking cancellation and renewal cycling

Upon canceling a 2-unit claim:

```text
active_held_units decreases by 2
available_units increases by 2
created_claim_units in current window does not decrease
```

If a new claim is immediately created afterward, the new grant continues consuming velocity budget. This stops using the same inventory amount to generate unlimited holds.

If renewals are permitted, an illustrative formula is:

```text
new_expires_at
  = min(current_expires_at + allowed_extension,
        original_created_at + absolute_max_lifetime)
```

Verify under lock that the claim is still HELD and eligible for renewal. Replaying the same renewal operation must not add extra time again. Both renewal count and total duration can be capped; this formula alone does not decide who is authorized to renew.

Beyond instantaneous caps, cancellation counts, purchase conversion rates, and cumulative hold duration can be tracked over longer windows. For example, holding 2 items continuously across many cycles can still cause harm even if each short window stays under threshold. Such signals require proportionate responses, avoiding punishing buyers over a single payment glitch.

## 11. Multiple nodes, Redis, and boundaries of atomicity

### 11.1. Per-node in-memory counters do not create a shared quota

If each node lets an actor claim 6 units/minute, four independent nodes can allow 24 units/minute total. Sticky sessions are not a business guarantee since requests reroute, nodes restart, and clients use multiple access paths.

If a quota is a mandatory commitment, an authoritative decision store or a budget-allocation mechanism with proven global bounds is required. Local caches can help shed load, but must never grant additional allocation rights.

In this lesson's model, claim history and guards live in the authoritative write database. Never read mandatory quotas from lagging replicas and assume values remain valid at write time.

### 11.2. Redis counters require atomic operations

A sequence like the following is error-prone:

```text
GET counter
if counter is still small then allow
INCR counter
EXPIRE counter
```

Multiple requests can read the old value together; or a process can crash after INCR but before EXPIRE. Redis documents the risk of splitting increment and expiration, along with grouping logic via transactions or scripts. See [Redis INCR — Pattern: rate limiter](https://redis.io/docs/latest/commands/incr/#pattern-rate-limiter).

Identify precisely which admission checks, updates, and TTL operations must be atomic. For weighted limits, reading usage, checking `used + quantity`, and consuming budget must never be split into race-prone steps.

A counter with a TTL set on first use does not automatically become a sliding window. Do not refresh the TTL on every request unless policy deliberately intends an activity-extended window.

### 11.3. Redis and databases do not share a transaction by default

If Redis admits and the database rolls back, the two cannot be assumed to stay synchronized automatically. Design options include:

- Using Redis as a conservative attempt/admission limiter, accepting consumed tokens even if no claim commits.
- Keeping mandatory quotas inside the same database transaction as the allocation operation, as shown earlier.
- Designing dedicated budget reservation and reconciliation protocols if decoupling systems is genuinely required.

Never refund tokens merely because a client reports a timeout: the claim transaction may have committed. Unverified refunds can let the same operation gain extra budget and keep hoarding inventory.

Atomic scripts protect single-execution semantics at the execution node, without guaranteeing counters survive failover, eviction, or data loss. Deployment configs and failure policies must align with whether a quota is mandatory or best-effort risk reduction.

If a mandatory limit cannot be checked, reject temporarily or queue requests per policy. Never silently drop limits just to keep success rates high.

### 11.4. Multi-region inventory needs dedicated allocation budgets

Two regions both seeing "200 items left" and each granting 200 is broken even if each region's rate limiter works correctly.

One model allocates regional stock quotas so total grantable units never exceed supply. Another routes allocation decisions to a single authoritative writer. Transferring authority across regions, failing over, and fencing stale writers require dedicated protocols.

Rate limiting cannot fix inventory-partitioning bugs. Before optimizing throughput, define where balance deductions are authoritative and how two sites are prevented from allocating the same unit.

## 12. Fairer allocation when demand exceeds supply

Per-account quotas can still be bypassed with multiple accounts. Aggressive IP limits risk blocking entire groups of legitimate users sharing a network.

Controls can combine:

- Server-signed or server-managed queue tickets bound to session or actor per contract.
- Capping how many shoppers enter the claim-creation zone concurrently.
- Atomic consumption of queue tickets to prevent replay across entries.
- Active-hold and total-purchase limits at the inventory service even after clearing the queue.
- Evaluating evidenced behavioral clusters with recoverable verification steps.
- Product-appropriate allocation methods, such as batches or lotteries with transparent rules.

A queue ticket grants a right to attempt the flow, not a guarantee inventory remains. Availability checks must still happen at hold-grant time.

Do not force users into lengthy CAPTCHAs or verification after already holding inventory without strict time budgets; that step itself can prolong occupancy. If verification is needed prior to holding, the ticket or proof must be bound to the operation and expire.

Wholesale partners or operational tools may have separate policies, but must be identified through explicit permissions and contracts. Never accept client-asserted headers like `X-Trusted-Client: true` to bypass quotas.

## 13. Client responses and retry behavior

Clients need to distinguish rejection reasons to avoid generating extra load or misinterpreting outcomes.

| Outcome | Semantics | Appropriate client behavior |
| --- | --- | --- |
| Claim created | Reserved quantity until returned expiration | Store claim ID, idempotency key, and expires_at |
| Replayed prior result | No new hold created | Use existing claim and query status if needed |
| `CLAIM_VELOCITY_EXCEEDED` | Cannot create more holds within window yet | Wait per guidance; do not loop immediately |
| `ACTOR_ALLOCATION_LIMIT` | Already holding or bought enough within scope | Display existing claim or purchase cap |
| `STOCK_UNAVAILABLE` | Unable to allocate from pool at decision time | Do not present as an account error |
| `CLAIM_EXPIRED` | Claim no longer usable for confirmation | Do not auto-extend; start a new operation if permitted |
| Idempotency conflict | Key already bound to different payload | Fix operation tracking; do not retry endlessly |
| Unknown due to timeout | Final outcome unknown | Poll status or retry using the same key |

HTTP 429 can be used for velocity limits alongside `Retry-After` per API contract. Out-of-stock, total quota, and state errors need distinct business codes; HTTP status mapping should be consistent across the product.

With weighted windows, earliest retry time depends on requested quantity and when existing claims leave the window. A "10 seconds remaining" hint does not guarantee stock will be obtained in 10 seconds, since supply and contention may shift.

Clients should use jittered backoff for transient errors and honor retry guidance. Retries due to lost responses must preserve the same key; only genuinely new hold intents use a new key. Never treat rotating keys continuously as a way to handle 429s.

Do not rate-limit valid cancellations in ways that stop customers from returning stock. Cancellation endpoints still require authorization and separate load control, but should enable reducing occupancy safely.

## 14. Observing control impact accurately

### 14.1. Events should carry business semantics

A claim-created event may contain:

```json
{
  "event_id": "evt-claim-410",
  "event_type": "inventory.claim.created",
  "schema_version": 1,
  "tenant_id": "tenant-07",
  "actor_ref": "actor-ref-19",
  "sale_id": "sale-11",
  "stock_pool_id": "pool-23",
  "claim_id": "claim-508",
  "operation_id": "op-724",
  "quantity": 2,
  "created_at": "2026-11-22T09:00:00Z",
  "expires_at": "2026-11-22T09:02:00Z",
  "state_after": "HELD",
  "policy_version": "claim-policy-v4"
}
```

Success events go through an outbox tied to the committed transaction. Consumers deduplicate by event ID; redelivering the same event is not a new claim.

Additional events include rejected, confirmed, canceled, and expiration-released claims. Distinguish reason codes `VELOCITY`, `ALLOCATION_LIMIT`, `STOCK_UNAVAILABLE`, and system errors.

Do not log access tokens, session cookies, or payment payloads inside hold evidence. Actor references and device links need access controls, retention periods, and clear investigative purpose.

### 14.2. Metrics to monitor together

| Metric | Meaning |
| --- | --- |
| Requests received / claims created | Separates API traffic from inventory impact |
| Newly claimed units by actor and window | Verifies actual granted velocity |
| Held / allocated supply | Shows occupancy ratio |
| Average and percentile hold duration | Identifies lingering holds |
| Claim-to-purchase conversion rate | Detects shifts needing investigation |
| Cancellation and expiration rates | Tracks cycling and UX friction |
| Release lag past expires_at | Evaluates inventory stuck due to workers |
| Lock and transaction latency | Pinpoints contention hotspots |
| Discrepancy across stock, guard, and claims | Detects accounting bugs |
| Legitimate customer throttling rate | Evaluates policy cost |

When computing purchase conversion rates, use cohorts of claims given enough observation time. Newly created claims awaiting payment should not be immediately counted as failures.

You can also measure **units × hold duration** to spot groups holding small amounts per claim yet maintaining persistent occupancy. Lowering total requests alone does not prove purchasing fairness improved.

Operational metrics should have bounded labels such as policy, outcome, and managed sale IDs. Per-actor detail stays in the event store; never create unbounded labels for accounts or idempotency keys.

## 15. Business logic protection test matrix

The scenarios below serve as test specifications in controlled environments. Verify API responses, claim state, balances, and allocation history simultaneously.

| Scenario | Guaranteed outcome |
| --- | --- |
| Quantity 0, negative, too large, or wrong type | Rejected before allocation; balances unchanged |
| Client alters actor, tenant, price, or hold expiration | Data ignored for bypassing authorization or policy |
| Two requests with same key and payload | At most one new claim and one deduction from available |
| Same key with different quantity | Conflict; does not mutate original claim |
| Lost response after commit | Retry with same key retrieves result; no second allocation |
| New key generated on every request | Still governed by actor velocity and quotas |
| History has 5 units; two parallel requests each ask for 1 | Only one request succeeds under the example cap of 6 |
| Multiple actors contend for the last unit | Total allocated never exceeds stock; only winner holds that unit |
| Already holding 1 and bought 1, requesting 1 more | Rejected per total allocation cap of 2 |
| Cancel claim then recreate immediately | Held units drop, yet velocity history still counts prior claim |
| Claim expires then recreate | New allocation continues through velocity checks |
| Replay old claim after cancellation or expiration | Does not resurrect claim or refresh expires_at |
| Create claim right on window boundary | Adheres to defined `(t - Δ, t]` interval |
| Wait on lock past expires_at | Uses fresh check timestamp under lock; never confirms using stale time |
| Confirm concurrently with cancel or expire | Only one state transition affects balances |
| Expire worker reruns or receives duplicate events | Never adds available back multiple times |
| Repeated renewal with same operation | Does not add extra time on replay |
| Renew past absolute cap | Never exceeds original_created_at plus lifetime cap |
| Cache TTL expires while DB claim unreleased | Never assumes both sides returned inventory |
| Node or Redis restarts | Does not open mandatory quotas indefinitely |
| Interleave calls across web, mobile, and other APIs | Business policy still aggregates the same scope |
| Multiple SKU aliases sharing one stock pool | Does not multiply quotas across different input names |
| Many legitimate users sharing an IP | Does not infer a single person from IP alone |
| Two tenants with identical local IDs | Never mixes quotas, history, or object permissions |
| Transaction fails after stock update before claim insert | Entire hold rolls back |
| Payment succeeds after claim expires | Follows dedicated recovery workflow; never drives stock negative |
| Policy changes mid-sale | Applied version is explicit; never mixes thresholds and accounting |
| Release worker stops then restarts | Inventory released cleanly; no leaks or double returns |

Contention tests must use real transactions or connections with synchronization barriers to hit exact concurrency points. Mocking a counter value does not test database locking protocols.

Time tests require controllable evaluation clocks or test timestamps. Verify just before, exactly at, and immediately after the 60-second, 120-second, and any renewal-cap boundaries.

## 16. Timeline verifying window semantics

Consider one actor, one stock pool, cap of 6 units in a 60-second sliding window. Each claim in this example holds 2 units and is canceled right after creation; no purchases are finalized.

| Elapsed time | Action | Outcome |
| --- | --- | --- |
| 0 seconds | Create claim A for 2 then cancel | Window history is 2 |
| 10 seconds | Create claim B for 2 then cancel | History is 4 |
| 20 seconds | Create claim C for 2 then cancel | History is 6 |
| 30 seconds | Request claim D for 2 | Denied even though zero units are currently held |
| 60 seconds | Request a new operation for 2 | A sits on the left boundary so it exits the window; eligible if other checks pass |
| 65 seconds | Replay claim A's key | Returns operation A's result; creates no new hold |

This table verifies only one condition of the example. Having velocity budget does not guarantee stock remains, total quota remains, or the user stays authorized.

If using fixed windows or token buckets, boundary outcomes will differ. When changing algorithms, update guarantees, documentation, and tests together; never just swap libraries while leaving interpretations untouched.

## 17. Rollout and incident response

An appropriate rollout sequence:

1. Identify authoritative stock pools, counting units, and quota scopes.
2. Ensure state machines, oversell prevention, and idempotency work before adding behavioral rules.
3. Measure attempts, admissions, new claims, and active holds separately.
4. Observe new thresholds to assess legitimate customer impact and promotional behavior.
5. Enable limits on a small scope; monitor wait times and checkout completion.
6. Verify release workers, balance reconciliation, and recovery procedures.
7. Tune with versioning, clear ownership, and rollback capability to prior configs.

Already-enforced mandatory limits must remain protected while testing a new policy in observation mode. Disabling a detection rule must never simultaneously disable inventory constraints or authorization checks.

For history queries, ensure indexes match scopes and timestamps. Data backing mandatory windows must not be purged before calculation needs expire; claim states and idempotency proof have their own retention requirements. Optimizing via summary tables must preserve semantics and atomicity, never silently turning hard quotas into delayed metrics.

If reconciliation reveals mismatches across stock, guard, and claims, use an authoritative repair procedure with audit trails. Never arbitrarily reset counters to zero, as that can simultaneously grant extra stock and erase purchase limits.

Under extreme load spikes, admission into the hold flow can be throttled, queues capped, or new claims paused. The goal is preserving accurate balances and allocation rules while communicating actual status to users.

## 18. Design smell checklist

- Using requests/minute as the sole control for finite supply.
- Limiting only active held items while letting cancellations refund full velocity budget.
- Resetting TTL or creation time on every retry.
- Allowing quantity-increase endpoints to skip incremental allocation checks.
- Reading quota and updating it in two unsynchronized steps.
- Treating per-node counters as system-wide quotas.
- Filtering only HELD claims when computing claim creation history.
- Treating cache key expiration as inventory returned to the authoritative source.
- Letting expiration workers add stock back without verifying state transition.
- Protecting only claim creation while neglecting confirm, cancel, and renew paths.
- Letting internal privileges or client-asserted flags bypass invariants.
- Measuring success by blocked request counts without measuring occupancy duration and purchase fairness.

An inventory claim velocity control achieves its goal when it can answer: **who may request a hold, how many units are granted per time window, how much is currently occupied, how holds terminate, and whether every contention case preserves exact balances**.
