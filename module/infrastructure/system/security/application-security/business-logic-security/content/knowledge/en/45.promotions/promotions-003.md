# Promotion quota

A promotion quota is a limit the system must uphold for a benefit: the number of gifts claimed, discounted orders, times an account may participate, or budget permitted to be spent. Protecting quotas is a business logic security problem because each individual request may appear valid in isolation, yet concurrent or replayed requests can produce total benefits exceeding the rules.

In the Promotions chapter, this lesson focuses on turning quotas into **business invariants enforced at the data write point**. Object-level authorization, state management, transactions, and idempotency must work together; an “out of quota” message in the UI provides no such guarantee.

## 1. Quotas must be defined before implementation

Suppose a hypothetical campaign `FLASH_GIFT` has the policy:

- The entire campaign has a maximum of 1,000 gift slots.
- Each account has at most two slots, with each eligible order receiving one slot.
- At checkout, the system holds one slot for five minutes.
- Valid business confirmation within the hold period consumes that slot.
- Cancelling before confirmation or expiring releases the held slot.
- Refunding after confirmation does not automatically restore participation uses.

This is an illustrative policy. The confirmation point may be successful payment or another milestone, but it must be clearly defined for the actual system.

### Common quota types

| Quota type | Example | Question to lock down |
| --- | --- | --- |
| Campaign-wide | 1,000 gift slots | Does a hold occupy a slot immediately? |
| Per subject | Two uses per account | Is the subject an account, organization, or issued entitlement? |
| Time-based | One use per day in campaign timezone | Calendar day or sliding window? |
| Per product or channel | 200 slots for one SKU or sales channel | Does it also draw from the campaign-wide limit? |
| Budget-based | Maximum monetary liability for offers | How are held, consumed, and refunded amounts counted? |
| Per allocation pool | One group allocated 100 slots | Can unused allocation transfer to another group? |

Usage quotas, monetary budgets, and physical inventory are distinct constraints. A promotion slot does not guarantee a gift remains in stock. If a campaign has 1,000 slots but inventory only has 800 units, the system must protect both conditions.

**Quotas also differ from rate limits.** Rate limits throttle request frequency; quotas bound total benefits granted within business scope. Sending requests very slowly can still exceed a quota if entitlement controls are flawed.

## 2. Defining the exact scope of a quota

A counter is meaningful only when its key accurately reflects policy. A quota bucket can be modeled as:

```text
(tenant_id, campaign_id, bucket_key)
```

For example:

```text
tenant_a / FLASH_GIFT / global
tenant_a / FLASH_GIFT / account:193
tenant_a / FLASH_GIFT / day:2026-11-22
```

Each participation may need to reserve across multiple buckets: one campaign-wide slot, one account slot, and one current-day slot.

Scoping principles:

1. Tenant, account, and action permissions must come from authenticated context.
2. Client-sent campaign codes are lookup inputs only; the server must verify the campaign applies to the subject and order.
3. Never let the client choose bucket keys, limit values, hold quantities, or consumed counts.
4. For daily quotas, the server determines the date using the timestamp and timezone locked in policy.
5. A retry must reference the original entitlement grant; never let it silently switch to a new day's bucket to create extra benefit.

Do not use IP addresses as the default identifier for “once per customer.” Multiple people may share a network and one person can switch networks. When the business requires quotas by an entity other than accounts, a dedicated identity model and policy are needed.

### Policy versions do not automatically mint new quota

Bumping a version from `v1` to `v2` to edit a description or condition does not mean the campaign gets another 1,000 slots. Quota scope and rule versions must be managed separately.

If the business intentionally launches a new wave, create an explicit wave identifier or entitlement grant. Do not rely on renaming a promo code to implicitly decide whether someone can benefit again.

## 3. Expressing invariants via reserved and consumed counts

For a bucket, let:

- `L`: granted quota limit.
- `R`: quantity currently reserved.
- `C`: quantity consumed and still counted toward quota per policy.

The fundamental invariant is:

```text
L >= 0
R >= 0
C >= 0
R + C <= L

available = L - R - C
```

When an operation touches multiple buckets, the invariant must hold for **each bucket**, not merely the campaign total.

| Operation | Primary condition | Change in R | Change in C |
| --- | --- | --- | --- |
| Hold q slots | q > 0 and available >= q | +q | 0 |
| Confirm held slots | Reservation still eligible to transition | -q | +q |
| Cancel before confirm | Reservation still in held state | -q | 0 |
| Expire | Held reservation has reached deadline | -q | 0 |
| Retry completed operation | Matches already-processed operation | 0 | 0 |

Transitioning from held to consumed does not increase `available`: that entitlement already occupied quota from the moment it was held.

### Example quantity progression

Suppose `L = 1,000`, `R = 18`, `C = 982`. No available slots remain.

- Confirm three slots: `R = 15`, `C = 985`, available remains 0.
- Release two expired slots: `R = 13`, `C = 985`, available equals 2.
- Refund a confirmed order: under the example policy, quota stays unchanged; monetary adjustments are recorded separately.

If the system increments available quota upon confirmation, or releases an already-confirmed reservation, total benefits can exceed the limit.

### Quantities must have explicit units

Use integers for usage counts or minor currency units; validate value bounds and prevent integer overflow. Never accept negative quantities to turn “hold -1 slot” into increasing available quota.

For monetary quotas, specify currency, rounding mode, and which liabilities count. Never add VND and USD budgets directly into the same counter.

## 4. Why check-then-act easily overshoots quotas

Suppose only one slot remains. Two requests A and B run concurrently:

```text
A reads available = 1
B reads available = 1
A grants one slot
B grants one slot
```

Each request saw a valid condition at read time, yet two slots are granted out of one remaining. This is a race condition between checking and using the condition.

The following approaches do not solve the problem on their own:

- Disabling the claim button after the first click.
- Checking quota via one API and calling a separate benefit-granting API.
- Reading remaining counts from a cache and trusting them at write time.
- Using an in-process lock when the application runs across multiple instances.
- Using idempotency keys without protecting quotas across distinct operations.
- Counting orders and then inserting a new order without corresponding concurrency control.

The decisive requirement is that **claiming quota must be atomic with respect to competing operations**, and consistent with the entitlement record.

A “10 slots left” display on a landing page may be approximate. The final benefit-granting outcome must be confirmed against the authoritative data source.

## 5. Reservation lifecycle must be a state machine

A minimal model:

```mermaid
stateDiagram-v2
    [*] --> HELD: quota held successfully
    HELD --> COMMITTED: confirmed with valid conditions
    HELD --> CANCELLED: cancelled before confirmation
    HELD --> EXPIRED: hold period expired
```

In the example policy, terminal states never transition back to `HELD`. If retrying a hold after expiration is allowed, the system creates a new hold linked to the same business entitlement after verifying the prior one was resolved.

A reservation should link to:

| Data | Purpose |
| --- | --- |
| Reservation ID | Identify the specific hold |
| Tenant, campaign, subject | Verify scope and object-level authorization |
| Order or entitlement | Prevent creating multiple benefits for the same business object |
| State and record version | Control concurrent state transitions |
| Expiration timestamp | Determine whether confirmation is still allowed or release is needed |
| Order and policy version | Know which conditions were active when held |
| Allocation list | Know exact quantities held in each bucket |
| Idempotent operation reference | Return exact result when request is retried |

An unpredictable reservation ID still does not replace authorization checks. Every confirm, cancel, or view API must verify the actor is permitted to operate on that reservation.

### Expiration time passing does not mean counters auto-updated

If a reservation is past due but the cleanup job has not run yet, that quota remains in `R` until the system atomically transitions the state and decrements the counter.

This may temporarily deny valid customers while unfreed quota sits held, but it prevents overselling. Latency can be improved via expiration workers or reclaiming expired reservations inside an appropriate transaction.

Never both treat expired reservations as “no longer occupying quota” at read time and let a worker later decrement `R` again. Two inconsistent accounting methods will corrupt the ledger.

### Contention between confirmation and expiration

Both the confirmation path and expiration path must lock or conditionally update the same root state. Only one state transition can win.

The timestamp used to check expiration must be obtained from an authoritative source after acquiring processing control of the record. For transactions waiting long on locks, do not rely on a timestamp captured very early and treat the reservation as still valid.

Define deadline semantics clearly: for example, confirmation is permitted if it is still unexpired when checked under the lock. That differs from requiring the HTTP response to reach the client before the deadline.

## 6. Atomic updates in the database

The following PostgreSQL example illustrates a quota bucket:

```sql
CREATE TABLE promotion_quota_bucket (
    tenant_id   TEXT NOT NULL,
    campaign_id TEXT NOT NULL,
    bucket_key  TEXT NOT NULL,

    quota_limit BIGINT NOT NULL CHECK (quota_limit >= 0),
    reserved    BIGINT NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    consumed    BIGINT NOT NULL DEFAULT 0 CHECK (consumed >= 0),

    PRIMARY KEY (tenant_id, campaign_id, bucket_key),

    CHECK (reserved <= quota_limit),
    CHECK (consumed <= quota_limit - reserved)
);
```

Database constraints act as a defense-in-depth layer. Only properly designed and authorized write paths should update this table.

### Reserving with a conditional UPDATE

```sql
UPDATE promotion_quota_bucket
SET reserved = reserved + :quantity
WHERE tenant_id = :tenant_id
  AND campaign_id = :campaign_id
  AND bucket_key = :bucket_key
  AND :quantity > 0
  AND :quantity <= quota_limit - reserved - consumed
RETURNING quota_limit, reserved, consumed;
```

Parameters must be bound; `quantity` is derived and validated server-side. Never concatenate client input into SQL statements or arbitrary bucket names.

If a row is returned, the operation claimed quota in that bucket within the current transaction. If no row is returned, the bucket may not exist or lacks sufficient quota; the business layer must handle this properly rather than auto-creating buckets with large default limits.

**Never announce success externally before the transaction commits.** A successful `UPDATE` does not guarantee subsequent entitlement creation succeeds.

When concurrent transactions update the same row, PostgreSQL enforces row locking and update checks per isolation level. Under isolation levels or situations yielding serialization failures or deadlocks, the application must safely retry the entire transaction without skipping checks.

### Multiple buckets must succeed together

For one participation by account 193:

```text
BEGIN
  verify action authorization and order state
  lock business entitlement record
  claim 1 slot in global bucket
  claim 1 slot in account:193 bucket
  create reservation and allocations
  persist idempotent result and outbox event
COMMIT
```

If the account bucket lacks quota, the global bucket hold must roll back as well. Never commit buckets independently and hope a compensation job always finishes later.

Flows accessing multiple records must follow a consistent lock ordering across entitlement records, reservations, and buckets. For bucket lists, deterministic ordering by key reduces cross-lock contention.

Commit errors or dropped connections leaving the client unsure of the outcome must be resolved via operation identity, not by unconditionally creating a new operation.

### Confirming and releasing within the same transaction

When confirming a reservation:

1. Check authorization on the order and reservation, then lock records per shared convention.
2. Re-read state, expiration deadline, and conditions that must still hold.
3. For each allocation, move quantity from `reserved` to `consumed`.
4. Transition reservation from `HELD` to `COMMITTED` and create the order benefit exactly once.
5. Record operation result and outbox, then commit.

When cancelling or expiring:

1. Win the state transition from `HELD`.
2. Decrement `reserved` by the exact allocation quantities.
3. Move to the corresponding terminal state and record the event.
4. Commit all changes together.

No path may decrement held quota for a reservation already `COMMITTED`. If a request arrives again, return the existing state or result without re-executing effects.

## 7. Idempotency protects repeated requests; business locks protect entitlements

These two layers solve different problems.

**Idempotency** ensures repeating the same operation produces only one effect. Keys must be scoped, for example:

```text
(tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

**Business locks** prevent distinct operations from granting duplicate disallowed entitlements. With a one-slot-per-order policy, an entitlement record with a unique key can be used:

```text
(tenant_id, campaign_id, order_id, benefit_type)
```

This record tracks the active hold and whether the benefit has already been granted. An expired hold may be replaced by a new hold if policy allows; an already-granted benefit must never be created again simply because a request carries a new key.

| Scenario | Required outcome |
| --- | --- |
| Same key, same payload, first request committed | Return stored result, do not hold again |
| Same key, different payload | Report conflict, do not reuse key for new operation |
| Different key, same order already has benefit | Do not create second benefit |
| Same key arrives at two instances simultaneously | Business effect executes only once |
| Response lost after commit | Retry retrieves previous result |
| Retry after reservation expired | Do not silently reserve a new slot via the old operation |

Content fingerprints should rely on normalized request data and operation scope. Store the policy and state snapshot used at execution separately. Never treat an identical retry as a new operation merely because current prices or wall-clock time changed.

A stored idempotent result may describe the initial hold; status lookup APIs must indicate whether the reservation is still valid. Replaying the old reservation-creation response must never be interpreted as extending that reservation.

### Transaction boundary of the hold operation

The following pseudocode illustrates processing order, not a function to paste verbatim into an application:

```text
reservePromotion(authenticatedContext, request, idempotencyKey):
    validate format and normalize request content

    begin transaction
        load or insert idempotency record via unique key
        claim processing ownership per chosen concurrency mechanism

        if fingerprint mismatches:
            abort without granting benefit

        if completed result already exists:
            return stored result without re-running effects

        load and authorize access to order
        verify campaign, participation conditions, and order version
        lock business entitlement record
        verify no granted benefit or conflicting active hold

        compute per-bucket allocations from server policy
        update quota for each bucket within same transaction
        if any bucket is insufficient:
            roll back all business changes

        create reservation and insert allocations
        link hold to business entitlement record
        persist idempotent result
        write outbox if event emission is needed
    commit

    return success only after commit
```

“Load or insert” operations must rely on a unique constraint and true conflict handling. A naive `SELECT` finding nothing followed by an unguarded `INSERT` can still race.

If an operation fails and rolls back, do not leave an “in progress” record stuck indefinitely. Whether to persist business failure results or allow retries must be explicitly designed, and partial quota must never remain held.

Idempotency retention periods must also align with retry windows and transaction lifecycles. Once idempotency records are purged, the business lock remains the defense preventing duplicate grants for completed orders.

## 8. Holding quota does not freeze all business conditions

A reservation only proves the system held a quota quantity within a specific scope. It does not prove every order condition remains valid forever.

For instance, a customer holds a slot for an eligible order, then:

- Removes eligible items.
- Transfers ownership or processing scope of the order.
- Changes quantities, altering the allowed gift count.
- Adds an unstackable promotion.
- Submits confirmation from a different account.

At confirmation, the server must apply the agreed re-evaluation policy. It may require an unchanged order version, or recalculate eligibility and reissue the reservation if needed. Never treat client-submitted earlier values as sufficient proof.

Action authorization must be checked at every step: hold, view, confirm, cancel, and extend. A cancel API lacking ownership checks could be abused to release someone else's slot and snatch it.

### Extensions must be a dedicated operation

If simply resending a request extends the expiration clock, someone could hold a slot indefinitely. When extensions are allowed, lock down:

- Which states are eligible for extension.
- Maximum total hold duration.
- Whether order conditions must still hold.
- Extension count limits and active reservation limits.
- Coordination with expiration workers and confirmation requests.

Extensions must update under concurrency control with an audit trail; retrying the same operation must not grant a second extension.

## 9. Late payments, cancellations, and refunds

Promotions often interact with payment services or external systems, but database transactions should never be held open while waiting on external network calls.

A possible flow:

```mermaid
sequenceDiagram
    participant U as Customer
    participant A as Application
    participant Q as Quota database
    participant P as Payment

    U->>A: Start checkout
    A->>Q: Hold quota and create reservation
    Q-->>A: Reservation committed
    A->>P: Initiate payment
    P-->>A: Result or notification
    A->>Q: Verify and confirm reservation
    Q-->>A: COMMITTED or no longer eligible to confirm
    A-->>U: Determined business outcome
```

The diagram does not imply payment and quota share a distributed transaction. Handling when they do not finish simultaneously must be designed.

### Success notification after reservation expires

Never transition `EXPIRED` to `COMMITTED` merely because payment just reported success. The released slot may already have been reserved by someone else.

Depending on design, the system may:

1. Attempt to issue a new reservation with full quota and entitlement checks.
2. Use a flow designed to hold quota through an appropriate payment milestone.
3. Move the transaction to an exception-handling state and execute compensation or refund per business workflow.

Never silently strip an entitlement promised to a customer. The resolution path must be defined in checkout policy and operational playbooks before incidents occur.

Payment notifications must also be source-verified, bound to the exact order, and idempotently processed. Client-sent “paid” flags from the browser are insufficient to confirm benefits.

### Cancelling before vs. after consumption are two different operations

- **Cancelling while held:** release `R`, if the state transition succeeds.
- **Cancelling or refunding after consumption:** handle financial and benefit adjustments per policy; do not reuse the held-reservation release function.

If the business permits restoring quota after a refund, there must be a dedicated adjustment command referencing the original entitlement with a unique identifier. Receiving the same refund notification twice must never decrement `C` twice.

Whether quota is restored also does not determine whether a physical gift returns to inventory. Inventory, money, and participation rights are related ledgers with distinct rules.

## 10. Multiple services, caches, and multi-region deployments

### When quotas reside in a single database

Prefer a single transaction spanning relevant buckets and entitlement records when architecture allows. This is the most direct way to simultaneously protect campaign-wide and account-level quotas.

A single campaign-wide quota row can become a contention hotspot under high traffic. Before sharding counters, measure lock wait time, transaction duration, and the exact operations requiring protection.

### When quota and inventory live in separate services

Two HTTP calls cannot be assumed to form a transaction. Identify-bound reserve, confirm, and compensate protocols are needed; each service guards its own invariants.

For example:

```text
hold quota -> hold inventory -> confirm per policy
                 |
                 +-> failure: release held resources via idempotent compensation
```

While awaiting compensation, the system may temporarily hold more resources than needed. That is an availability issue to recover from, not a reason to bypass limits and oversell.

A saga does not automatically make steps atomic. Account for every stopping point, failed compensations, and redelivered messages; irreversible effects require dedicated business handling.

### Redis or caches are not automatically the source of truth

An atomic Redis script only protects operations within its atomicity scope and deployment model. It does not commit alongside an order write in another database.

If using Redis for quota decisions, explicitly design persistence durability, state loss handling, failover, partitioning, and recovery. Never let key deletion or eviction make a campaign appear unused.

If Redis only serves fast reads, final decisions must still pass through the authoritative quota store. Never use stale cache numbers to skip conditional updates.

Cache key TTLs also differ from individual reservation deadlines. Deleting a counter key does not properly terminate all associated holds.

### Allocating quota across multiple processing locations

Across multiple regions or data shards, non-overlapping quota allocations can be pre-assigned, such as 600 slots to region A and 400 slots to region B.

The invariant to maintain is that total allocations do not exceed the global limit, and no location exceeds its allocation. Rebalancing allocations between locations requires a protocol preventing both from spending the same slice.

Sharding by account while giving every shard a local limit of 1,000 fails to protect a campaign-wide quota. Reading asynchronous replicas is likewise insufficient to guarantee a hard limit.

If the authoritative quota source is unavailable, never default to granting benefits when the requirement is never to exceed the limit. Retries, queuing, or an agreed business fallback may be used.

## 11. Preventing slot hoarding without completion

Even without exceeding `L`, a system can be abused by holding all slots and never completing purchases.

Additional mitigations include:

- Checking eligibility before holding scarce resources.
- Capping active holds per subject.
- Using appropriate TTLs and restricting extensions.
- Preventing parallel holds for the same entitlement or order.
- Rate-limiting new hold creation while distinguishing valid retries.
- Monitoring hold-to-expiration ratios by campaign and subject.
- Holding only at the step where truly needed, rather than on every page view or cart add.

Do not rely solely on an IP threshold against hoarding. Consider users sharing networks, and prevent unauthenticated requests from choosing arbitrary accounts as rate-limit keys.

An overly short TTL increases late-payment failures; an overly long TTL deprives legitimate customers. This choice should reflect real checkout times and payment policies, not merely a desire to sweep counters faster.

Correct quota enforcement does not equal fair distribution. If a campaign requires queues or lotteries, that is a separate allocation mechanism; fairness cannot be inferred from an atomic `UPDATE`.

## 12. Testing invariants and contention points

Tests must inspect both entitlement records and counters. Checking API status codes alone misses cases where an error response was returned yet quota stayed held.

| Scenario | Expectation |
| --- | --- |
| 50 valid requests racing for five slots, no cancels or expirations in test | Absent technical faults, exactly five holds succeed; never more than five granted |
| One request sent concurrently multiple times with same key | One reservation, one allocation set, one quota effect |
| One order using multiple different idempotency keys | Does not create multiple benefits violating policy |
| Same key with altered request payload | Conflict, does not change original operation's outcome |
| Campaign bucket has room but account bucket is full | Roll back all changes; no campaign-wide slot leak |
| Confirm and expiration worker run simultaneously | Only one state transition takes effect, per time condition under concurrency control |
| Multiple cancel requests sent | Only the first transition from HELD decrements R |
| Cancel sent after COMMITTED | Does not release consumed quota via hold-cancellation path |
| Response lost right after commit | Retry retrieves result, grants no extra slots |
| Instance crashes after UPDATE before commit | Transaction rolls back, no partial reservation |
| Instance crashes after commit before publishing event | Outbox enables redelivery without recreating entitlement |
| Date rolls over during request retry | Original result still references used bucket, does not consume new day's bucket |
| Negative, oversized, or overflowing quantity | Rejected before business effects |
| Confirming someone else's reservation | Rejected by object authorization, counters unchanged |
| Payment succeeds after slot granted to someone else | Does not revive expired reservation to overshoot quota |
| Two tenants sharing the same campaign ID | Quotas and entitlements remain properly isolated |

To create meaningful contention, synchronize request start points using an appropriate test mechanism; sequential loops do not reproduce the same race conditions.

After each test, verify:

```text
reserved >= 0
consumed >= 0
reserved + consumed <= quota_limit

quantities in the allocation ledger match the counters
every granted benefit traces to a valid quota consumption source
every repeated operation creates no additional side effects
```

Beyond happy paths, test mid-step failures, deadlocks or serialization errors, worker retries, and out-of-order events. Technical retries must rerun the appropriate full transaction unit using the same operation identifier.

## 13. Operational reconciliation and observability

Counters support fast decisions; reservation and allocation ledgers explain why those numbers are right.

Under the example policy without quota restoration on refunds:

```text
R_expected =
    sum of allocation quantities for reservations in HELD state

C_expected =
    sum of allocation quantities for reservations in COMMITTED state
```

When computing `R_expected`, reservations past their expiration time that have not yet transitioned out of `HELD` are still counted. This reconciles stored counters; a separate metric can track overdue holds needing cleanup.

Reconciliation must read from a consistent snapshot or a defined processing watermark. Comparing two tables read at different times while transactions run can create false discrepancies.

If another policy allows quota restoration adjustments, the formula must include the identified adjustment ledger rather than inspecting reservation states alone.

### Useful metrics

| Category | Examples |
| --- | --- |
| Availability | Remaining slots, new holds rejected due to quota exhaustion |
| Lifecycle | Active holds, expiration rate, age of overdue reservations |
| Integrity | Counter vs. allocation discrepancies, illegal state transitions |
| Contention | Lock wait times, deadlocks, serialization errors, retry counts |
| Recovery | Outbox backlog, failed expiration jobs, incomplete compensations |
| Customer experience | Checkout errors, late payments, hold-to-completion conversion |

Exhausting quota per policy is a normal business outcome, distinct from storage failures or authorization errors. Log distinct reason codes so running out of slots does not trigger infrastructure outage alerts.

Events should contain tenant, campaign, reservation ID, entitlement, transition type, impact quantity, and operation identifier. Do not log payment tokens or secret data. Avoid using high-cardinality order IDs or subject IDs as metric labels; inspect details via authorized data sources.

If counters must be corrected due to an identified discrepancy, investigate the root cause, control concurrent writes, and record an explicit adjustment. Never run an ad-hoc “reset remaining count” based on an old snapshot while the system continues issuing slots.

## 14. Changing quota limits is also a sensitive operation

An API that updates `quota_limit` can nullify every checkout protection if admin permissions are overly broad or clients can tamper with configuration.

Controls needed:

- Modification permissions scoped by tenant, campaign, and operation type.
- Approval step if required by workflow, including blocking direct calls to the apply step without valid approval.
- Configuration versioning to prevent stale updates from overwriting newer decisions.
- Reason, actor, and before/after value history.
- Validity of the new limit against currently held and consumed quantities.

If `R + C = 900`, setting `L = 800` breaks the invariant. The system may reject the reduction, pause new holds while awaiting resolution of active holds, or run a designed adjustment workflow. Never delete consumed counts to force checks to pass.

Daily quotas should create new-day buckets per locked policy; never delete history to “reset” while prior-day reservations or retries still exist.

A complete design must explain the chain: **who is eligible to participate → which quota is held → how the hold transitions state → which benefit is granted → which effects were recorded exactly once**. When this chain is protected by transactions, business locks, and idempotency, retried or concurrent requests cannot mint extra promotional slots.
