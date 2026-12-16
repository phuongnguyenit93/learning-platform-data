# Maintaining Multiple Derived Views Without a Consistent Update Mechanism

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **multiple derived views/projections** of the same data can make a system contradict itself, even when each structure looks valid in isolation.
2. Distinguish **source of truth** (canonical state), **derived data**, **cache**, **index**, **summary table**, **materialized view**, and **read model**.
3. Define cross-representation invariants across `ordersById`, `openOrderIds`, `paidTotalsByCustomer`, `totalPaidCents`, `ID→slot` indexes, and SoA columns.
4. Spot bugs from missed update branches, mid-operation exceptions, race conditions, stale caches, deletes/tombstones, mixed versions, and duplicate event processing.
5. Compare strategies: **recompute on read**, **incremental maintenance**, **batch rebuild**, **atomically published immutable snapshots**, **DB transactions**, and **asynchronous read-model sync**.
6. Design publication mechanisms so readers observe **one consistent version** instead of mixing old and new versions across indexes.
7. Explain why per-field `volatile`, separate `ConcurrentHashMap`s, or at-least-once event delivery **do not automatically form multi-field transactions**.
8. Write a **Java 17** example using canonical data and an `AtomicReference` to a multi-view snapshot with all-or-nothing batching and optimistic version checks.
9. Build **golden tests**, invariant checks, overflow/update/delete/concurrent-writer/snapshot-lifetime tests, and reconciliation jobs to catch divergence.
10. Choose derived-view strategies based on **query cost, update rate, freshness needs, memory, consistency, and recoverability**, not just fast single reads.
11. Connect this to Data-Oriented Programming (DOP) and Data-Oriented Design (DOD): explicit data contracts, minimal mutable state, decoupling layout from business logic, and optimizing ECS/SoA/batching while preserving identity and versions.
12. Plan remediation for a system with sprawling caches/indexes: measure drift, lock down the source of truth, add reconciliation, roll out safely, and keep rollback ready.

---

## 1. Common Pitfall: One Truth, Yet Multiple Places Claiming to Be Right

Suppose an order service maintains simultaneously:

- `ordersById: Map<OrderId, Order>` — individual order details.
- `openOrderIds: Set<OrderId>` — incomplete orders.
- `paidTotalsByCustomer: Map<CustomerId, Summary>` — paid order count and amount per customer.
- `totalPaidCents: long` — system-wide paid total.
- An ID-keyed response cache, or an analytical replica in another service.

All of these **derive from the same `Order`s**, yet lack atomic updates or version checks.

Transitioning order 90 from `OPEN` to `PAID` can leave:

```text
ordersById[90].status      = PAID      (updated)
openOrderIds.contains(90) = true      (forgot to remove)
paidTotalsByCustomer[7]  = 2500      (forgot to add 1200)
totalPaidCents           = 3700      (added 1200)
```

Every read "succeeds" with no exception. Yet the system simultaneously claims **order 90 is paid** and **order 90 is open**, while per-customer totals disagree with the global total.

This is the core failure of **"Maintaining Multiple Derived Views Without a Consistent Update Mechanism"** in the **Common Pitfalls** chapter of **DATA_ORIENTED_PROGRAMMING**.

In DOP, we want explicit data and rules, deterministic function inputs/outputs, and minimal duplicated mutable state. In DOD, we may use SoA, memory layout, ECS, batching, or SIMD for locality and throughput. Neither mindset permits an index that runs faster yet points to the wrong entity, or a fast summary query that contradicts canonical state.

### 1.1. How Does This Differ From "Normal Stale Caches"?

**Staleness can be acceptable** when the contract explicitly lets a read model lag by 30 seconds with a watermark/version and users know it is an older snapshot. **It is unacceptable** when:

- Within the same "snapshot," `order.status=PAID` while `openOrderIds` still lists that ID.
- A transaction confirmation reads old values despite a read-your-writes contract.
- A retry double-counts monetary totals.
- An API combines two projections from different versions without warning.
- Sync lags past its promised bound with zero alerting.

**The problem is not that every view must always be strictly instantaneous. The problem is that views must have an explicit, verified, and enforced consistency contract.**

## 2. Precise Definitions of Data Roles

| Concept | Role | Example | Rebuilt From What? |
|---|---|---|---|
| **Canonical state / source of truth** | Contractually authoritative data | `ordersById` in demo | Durable storage / backups |
| **Derived view / projection** | Value computed from canonical state | `openOrderIds` | Filtering `OPEN` orders |
| **Secondary index** | Fast access path to data | `idToSlot`, `statusToIds` | Scanning canonical records |
| **Aggregate / materialized summary** | Precomputed rollup | `paidTotalsByCustomer` | Grouping/summing orders |
| **Cache** | Temporary copy of read/computed result | `orderDtoCache` | Re-fetching/recomputing from source |
| **Read model** | Representation optimized for read use cases | Analytical columnar replica | CDC/backfill + policy |
| **Snapshot** | Point-in-time version observed consistently | `State(version=8, views...)` | Same canonical revision |
| **Event log** | Contracted event history | `OrderPaid(eventId, orderId...)` | System-dependent: source of truth or transport |

There is no universal rule that "the database is always the source of truth": in event sourcing, the log may be authoritative and tables/query models are projections; in a transactional service, the `orders` table is authoritative. **Explicitly decide** who holds authority and what arbitrates conflicts.

### 2.1. A Derived View Is a Function of Canonical State

Ideally:

\[
V_i = f_i(S),
\]

where:

- \(S\): canonical state at a single version.
- \(f_i\): rule generating view \(i\).
- \(V_i\): published view.

With versioned state:

\[
V_{i,v}=f_i(S_v).
\]

If a reader combines `V_1` from version 12 with `V_2` from version 11, the combination may not correspond to **any** valid `S_v`.

### 2.2. Not All "Duplicate Data" Is Bad

Denormalization, caches, indexes, and materialized views are often essential:

- Heavy queries paired with rare updates.
- Aggregations over billions of rows too costly to recompute per query.
- ECS needing separate columns for sequential scans.
- Search indexes requiring shapes different from DB rows.
- Read models shielding transactional DBs from heavy read load.

The mistake is not **having multiple views**, but **maintaining and reading them without designing updates, freshness, ownership, and recovery**.

## 3. From Business Invariants to Cross-Representation Invariants

A system can build 10 fast caches, yet without knowing what invariants must hold, nobody knows when it breaks.

### 3.1. Invariants for the Order Example

Demo rules:

- `Order` has positive ID and customer ID, and non-negative `amountCents`.
- `Status` is `OPEN`, `PAID`, or `CANCELLED`.
- `ordersById` is canonical state.
- `openOrderIds` holds **precisely** the IDs of `OPEN` orders.
- `paidTotalsByCustomer[c]` counts and sums `PAID` orders for customer `c`.
- `totalPaidCents` equals the sum of `amountCents` across all `PAID` orders.
- `CANCELLED` orders do not contribute to totals under **demo rules**.

We require:

\[
OpenIds(S)=\{o.id \mid o\in S,\ o.status=OPEN\}.
\]

\[
PaidCount(c,S)=|\{o\in S\mid o.customerId=c,\ o.status=PAID\}|.
\]

\[
PaidSum(c,S)=
\sum_{\substack{o\in S\\o.customerId=c\\o.status=PAID}}
o.amountCents.
\]

\[
TotalPaid(S)=\sum_{o:\,o.status=PAID}o.amountCents.
\]

And the cross-invariant:

\[
TotalPaid(S)=\sum_c PaidSum(c,S).
\]

**Note:** excluding `CANCELLED` orders and omitting refunds is an illustrative simplification, not general accounting law. Production must specify settlements, refunds, chargebacks, currencies, and time windows properly.

### 3.2. Identity Invariants Matter More Than Totals

Suppose two orders of 100 and 200 swap statuses or customer IDs. The global total still equals 300 while each customer's summary is wrong.

Thus checking only:

```java
assertEquals(sumOfCustomerTotals, totalPaidCents);
```

**is insufficient**. Verify per-ID, status, customer, and per-group aggregates. Matching totals can mask **self-cancelling symmetric bugs**.

### 3.3. SoA/AoS and ECS Invariants

Beyond business rules, columnar storage or ECS adds structural invariants:

```text
ids.length == x.length == y.length == enabled.length
idToSlot[ids[i]] == i
generation(handle) still valid
each entity matches its archetype's exact component set
```

A `swap-remove` bug might move `position[i]` without moving `velocity[i]`. Views stay "equal in length" yet **pair two different entities' data**. Per-ID content invariants must accompany array-length checks.

## 4. One Change, Many Easy-to-Forget Update Paths

### 4.1. Transitioning `OPEN → PAID`

A successful payment command may need to update:

1. `ordersById[orderId].status`.
2. Remove `orderId` from `openOrderIds`.
3. Increment count in `paidTotalsByCustomer[customerId]`.
4. Add amount to `paidTotalsByCustomer[customerId].sumCents`.
5. Add to `totalPaidCents`.
6. Invalidate `OrderView` cache.
7. Emit read-model event/delta at the same version.
8. Write audit/transaction records if required by contract.

A developer adds step (1) in a new code path and forgets (2)–(8); or an error throws at step (4) after (1)–(3) already mutated.

### 4.2. Updating an Already-`PAID` Order

If the amount changes from 1000 to 1200 cents (assuming business rules allow it), you cannot add 1200 **while forgetting to subtract 1000**. Correct delta:

\[
\Delta =1200-1000=200\text{ cents}.
\]

If `customerId` also changes, move both count and sum between customers. Once an order is invoiced/settled, production may **forbid mutating price directly** and require adjustment/refund records per contract.

### 4.3. Deleting an Order

If a `PAID` order is deleted from canonical state:

- Subtract its count and total from the customer summary per business rules.
- Subtract from the global total.
- Update secondary indexes.
- Stop caches from serving the deleted ID.
- Emit a tombstone/delete event so downstream read models drop the row.
- Enforce idempotency if the delete is redelivered.

Production often **forbids hard-deleting** paid orders for audit, retention, or accounting. Deletes should then be rejected and views updated for allowed transitions. Never let a demo storage pattern dictate legal or accounting rules.

### 4.4. Rollback or Exceptions

```java
ordersById.put(id, paid);
openOrderIds.remove(id);
paidTotalCents = Math.addExact(paidTotalCents, amount);
// If ArithmeticException throws here on overflow,
// the first two structures have already mutated!
```

Wrapping this in `synchronized` **does not roll back** mutations completed before an exception. It only stops other threads from entering while the lock is held.

You need **stage-then-commit**, transactions, proper undo logs, or consistent rebuilds from committed canonical state.

## 5. Types of Consistency Failures to Distinguish

| Failure | Symptom | Example | Detection Method |
|---|---|---|---|
| **Intra-snapshot divergence** | Views within one version disagree | PAID order still in OPEN set | Cross-view invariants |
| **Cross-version tearing** | Reader combines two versions | New ID map + old columns | Atomic snapshot/publish |
| **Misinterpreted expected staleness** | Valid replica lags source | Dashboard at offset 120, source 125 | Watermarks and freshness contracts |
| **Missed update** | Event never applied to view | Projection skipped `OrderPaid` | Offset/sequence reconciliation |
| **Duplicate update** | Event applied twice | Count or revenue doubled | Idempotency / event IDs |
| **Reordered update** | v8 applied before v7 | Final state reverts backward | Versioning / ordering |
| **Partial commit** | Only some indexes changed on error | Throws after mutating primary map | Failure injection |
| **Stale cache entry** | Cache keeps old value | API returns OPEN status | Invalidation / TTL / versioning |
| **Wrong-identity view** | Index points to wrong entity | Reused ECS slot | ID/generation checks |
| **Spec mismatch** | Two views apply different rules | One filters CANCELLED, one does not | Contract/spec versioning |

**Do not treat every issue with the same "flush cache."** A stale cache can be refreshed; a doubled monetary total from retries needs logic and source-of-truth reconciliation.

## 6. Why Updating Individual Maps or `volatile` Fields Is Not Enough

### 6.1. Multiple Writes Do Not Make One Atomic Write

```java
// Counterexample: each collection is thread-safe individually,
// yet the four-step update is not atomic.
ordersById.put(id, paidOrder);
openOrderIds.remove(id);
paidTotalsByCustomer.compute(customerId, ...);
totalPaidCents.addAndGet(amount);
```

`ConcurrentHashMap`, `ConcurrentSkipListSet`, and `AtomicLong` give individual operations thread safety—**they do not turn four operations into a single transaction**. Concurrent readers can observe partial state.

### 6.2. Two `volatile` Variables Do Not Make a Snapshot

```java
volatile Map<Integer, Order> orders;
volatile Set<Integer> openIds;

// Writer:
orders = newOrders;
openIds = newOpenIds;
```

Readers can see the new `orders` alongside the old `openIds`, because publication happens in **two steps**. `volatile` provides visibility/ordering for each field, not atomic multi-field publication.

### 6.3. Calling Separate Getters Does Not Guarantee the Same Version

```java
Map<Integer, Order> orders = service.orders();
Set<Integer> opens = service.openIds();
```

Even if each getter returns an immutable snapshot, a writer can commit between the two calls. To read multiple views consistently, callers need **a single combined snapshot object**, or a transaction/read-lock API spanning all reads.

### 6.4. Locks Work—When Scoped Properly

A single `synchronized` covering all reads and writes can protect compound invariants **if every path acquires the same lock** and code never leaves half-mutated state on exceptions. If a callback or reference to a mutable map escapes, the lock no longer suffices.

**Choosing one owner and one publication point** is usually easier to review than coordinating locks across independent derived collections.

## 7. When Should You Recompute on Read Instead of Caching?

Not every query needs a materialized view.

### 7.1. Derived on Demand: Less State, More Read CPU

With only canonical `ordersById`:

```java
long totalPaid(Map<Integer, Order> orders) {
    long sum = 0;
    for (Order order : orders.values()) {
        if (order.status() == OrderStatus.PAID) {
            sum = Math.addExact(sum, order.amountCents());
        }
    }
    return sum;
}
```

Advantages:

- No separate mutable `paidTotal` to go out of sync.
- Easy to verify against golden results.
- Always matches the input snapshot.
- No invalidation logic needed.

In exchange, each query scans `O(N)` records in the naive model; unsuitable for millions of orders with high QPS.

### 7.2. Materialized View: Fast Reads, Complex Updates

If `totalPaidCents` is precomputed:

- Near-`O(1)` in-RAM queries.
- Every update pays extra index/invariant maintenance.
- Higher memory/storage footprint.
- More complex recovery/rebuild logic.
- A missed update lingers until reconciled.

### 7.3. Questions to Decide

- How big is `N`? Does it fit in cache/RAM?
- How many reads and writes per second?
- Do queries fetch one record by ID or scan large groups?
- Must totals strictly reflect the latest committed transaction?
- What are the costs of recompute, incremental updates, and rebuilds?
- Can responses lag slightly or use TTL caches?
- Is there a reliable source of truth to rebuild from?
- Is there budget for memory, operations, logging, and monitoring?

Do not materialize an `O(10)` calculation just because "it is queried often"; nor should you force billion-row scans per request when genuine aggregation demand exists.

## 8. Common Update Strategies

### 8.1. Recompute on Read

Store only canonical state; derive views on demand.

```text
Canonical orders snapshot
          |
          v
pure filter / group / sum
          |
          v
query result
```

**Fits:** small data, rare queries, priority on simplicity, acceptable scan CPU.

### 8.2. Rebuild All Projections When Canonical State Changes

```text
Canonical S_v
    |
    +--> build openIds
    +--> build paidTotalsByCustomer
    +--> build totalPaid
    |
    v
publish State(v, all views)
```

**Fits:** moderate data, moderate updates, high priority on provable correctness; the lesson's Java demo uses this approach. Tradeoff: each update can take `O(N)` CPU/memory.

### 8.3. Incremental Maintenance Under One Transaction/Owner

Instead of rebuilding everything, apply deltas:

```text
old order -> new order
  remove old contribution
  add new contribution
  update indexes
  validate
  commit all changes as one unit
```

**Fits:** high update rates, large `N`, clear protocols. Must handle all transitions, duplicates, deletes, idempotency, overflows, conflicts, and rollbacks.

### 8.4. Materialized Views Inside a Database Transaction

When canonical and summary tables live in one transactional database, both can update inside **one transaction** with proper isolation/locking, or use engine-supported materialized views.

**Never assume every database updates materialized views in the same commit automatically**: some refresh manually/periodically, triggers have specific semantics, and read replicas lag. Read your exact engine's contract.

### 8.5. Asynchronous Projection From Event Log / CDC

Canonical source commits first; change logs update read models afterward:

```text
Source of truth --committed changes--> CDC / outbox
                                      |
                                      v
                               projection worker
                                      |
                                      v
                            search/columnar/read model
```

**Fits:** OLTP/OLAP separation, full-text search, large dashboards where eventual consistency and pipeline operations are acceptable. Requires sequences, checkpoints, idempotency, lag metrics, backfill, and reconciliation.

## 9. Comparison Decision Table

| Criterion | Recompute on Read | Rebuild + Atomic Snapshot | Sync Incremental | Async Replica |
|---|---|---|---|---|
| Stored state copies | Minimal | Canonical + derived snapshot | Canonical + indexes | Multiple systems |
| Read cost | Scan/group | Typically low | Typically low | Low per engine |
| Write cost | Low | Up to `O(N)` | Proportional to affected indexes | Fast source, separate pipeline |
| Freshness | At canonical snapshot | At latest published version | At transaction | Has lag |
| Atomicity | From source snapshot | Single atomic publish | Needs transaction/lock/owner | Per projection, not global |
| Recovery | Recomputed automatically | Straightforward rebuild | Needs reconcile or rebuild | Backfill/CDC/replay |
| Memory / Storage | Low | Grows with projections | Grows with projections | Can store large replicas |
| Main Risk | High read cost | Build / peak memory | Missed delta / partial update | Duplicates / lag / reordering / outages |
| When to Try | Small data / low read rate | Learning, moderate updates | High update throughput | Analytics / search / read isolation |

No option is permanently optimal. Benchmark realistic workloads, test correctness, and weigh operational cost.

## 10. A Versioned Snapshot Is an Essential Read Contract

When an API must return `ordersById`, `openOrderIds`, and totals together, design **one snapshot containing all of them**.

```text
                         +---------------------+
                         | AtomicReference     |
                         |        current      |
                         +----------+----------+
                                    |
                                    v
                 State(version=8)
                /        |         |          \
         ordersById  openIds   paidByCustomer  totalPaid
            |           |           |             |
          same version, same canonical base, immutable
```

Writer:

1. Read current `State_v`.
2. Build candidate canonical `S'` without mutating `State_v`.
3. Derive all views from `S'`.
4. Check validation, overflow, and invariants.
5. **Publish a single reference** to `State_{v+1}` with proper synchronization.
6. Readers grab `State` **once** and read all views from that object.

### 10.1. Why Does Single-Reference Publication Work?

If every field in `State` is immutable or privately owned and never mutated post-publish, a reader holding `State_v` sees views from **the exact same version**, even while a writer publishes `State_{v+1}` mid-read.

This gives **snapshot isolation for reads within this RAM instance** per defined scope—not an automatic distributed DB transaction.

### 10.2. `AtomicReference` Does Not Automatically Freeze Objects

Counterexample:

```java
record State(Map<Integer, Order> orders, Set<Integer> open) {}
AtomicReference<State> ref = ...;

// A writer can still mutate the inner Map:
ref.get().orders().put(5, newOrder);
```

The reference still points to the same `State`, yet its contents changed. `AtomicReference` guarantees atomic operations on the **reference**, not deep immutability on everything inside.

Requirements:

- State contents are immutable or never mutated after publish.
- Copies have clear ownership with no leaking mutable aliases.
- Validation precedes publication.
- Readers only consume the snapshot, never receiving buffers a writer may reuse.

### 10.3. Versioning and Lifetimes

If version is a `long`, define overflow behavior; the example refuses to wrap `version++`. Across multiple processes, local sequence numbers cannot impose global order; you may need transaction sequences, log offsets, source revisions, or vector clocks depending on topology.

**Never use wall-clock timestamps as strict global version order** when node clocks can skew or two commits land in the same millisecond.

### 10.4. Reading Multiple Views Consistently From an API

```java
State snapshot = store.view();
Order one = snapshot.ordersById().get(90);
boolean open = snapshot.openOrderIds().contains(90);
long paid = snapshot.totalPaidCents();
```

All three come from `snapshot.version()`. Avoid:

```java
Order one = store.view().ordersById().get(90);
boolean open = store.view().openOrderIds().contains(90);
long paid = store.view().totalPaidCents();
```

Three `view()` calls can fetch **three different versions**, even when every individual `State` is valid and immutable.

## 11. Incremental Updates: Only Optimize With Exact Delta Rules

Full rebuilds are easy to prove right, yet can burn too much CPU with millions of records and thousands of updates/s. Then you need **delta maintenance**.

### 11.1. Deltas Must Account for Both Old and New Values

Given `old` and `next` for an order, never just "add `next`." Define:

```text
removeContribution(old):
  if old OPEN, remove old.id from open set
  if old PAID, subtract 1 and amount from paid summary

addContribution(next):
  if next OPEN, add next.id to open set
  if next PAID, add 1 and amount to paid summary
```

Then `OPEN → PAID`, `PAID → CANCELLED`, or customer transfers all follow one uniform update path.

### 11.2. Separating Delta Computation From Application

A pure function can compute a `DeltaPlan`:

```text
DeltaPlan:
  oldOrder
  newOrder
  openIdsToAdd/remove
  customerSummaryChanges
  totalPaidChange
  cacheKeysToInvalidate
  expectedVersion
```

Still, `DeltaPlan` is only **data describing changes**; application must commit all changes atomically. Mutating two Maps and failing before the third still corrupts state despite a pure plan.

### 11.3. Never Subtract Then Add When Arithmetic Can Overflow or Underflow

For non-negative totals, deltas between old and new can be negative. Use `Math.subtractExact`/`addExact` or defined decimal/fixed-point arithmetic to prevent wrap. For multiple currencies, never combine into one total without a currency dimension or FX policy.

For example, `oldPaid=100` to `newPaid=120` gives delta `+20 cents`. If refunds/chargebacks require separate events, do not model them by casually "editing PAID amount downward" just for algorithmic convenience.

### 11.4. Every Index Adds an Ongoing Maintenance Obligation

Each new index incurs cost across:

- Create/update/delete code paths.
- Locking/version/snapshot constraints.
- Memory and fragmentation.
- Rebuilds/backfills.
- Transition tests.
- Drift monitoring and reconciliation procedures.

A cache that "shaves 2 ms off an API" while producing wrong numbers once a week is a bad tradeoff—especially for payments, inventory, or authorization.

## 12. Batch Updates and All-or-Nothing Semantics

A batch contains:

```text
Upsert(Order 90 -> PAID)
Delete(Order 30)
Upsert(Order 50 -> OPEN)
```

Within one assumed business transaction, the system must never publish:

- Order 90 as `PAID`,
- Order 30 still present in canonical state,
- Order 50 absent, and
- Totals half-updated.

**When contracts require atomic batches**, readers see either `State_before` or `State_after`, never half a batch.

### 12.1. Two-Phase Compute–Commit

```mermaid
flowchart TD
    A["Current immutable State(v)"] --> B["Copy/stage canonical state"]
    B --> C["Apply commands in order"]
    C --> D["Build all derived views"]
    D --> E{"Validation/overflow OK?"}
    E -->|No| F["Reject; current state unchanged"]
    E -->|Yes| G{"Expected revision & CAS OK?"}
    G -->|No| H["Conflict; retry/reload per policy"]
    G -->|Yes| I["Publish one State(v+1) reference"]
    I --> J["Readers see consistent State"]
```

### 12.2. Batch Ordering Is Part of the Contract

For example:

```text
Delete(90), Upsert(90, newOrder)
```

differs from:

```text
Upsert(90, newOrder), Delete(90)
```

when commands apply **in order**. If normalizing a batch into a set, specify duplicate/last-write-wins/conflict rules explicitly rather than silently dropping order.

### 12.3. No-Op Batches and Versioning

Clarify:

- Does an empty batch increment version?
- Does upserting an identical value increment version?
- Is deleting a nonexistent ID a no-op or an error?
- Does a rejected batch increment version?

This lesson's Java example chooses:

- Empty batch: leaves state and version unchanged.
- Successful non-empty batch: increments version **once**, even on identical-value upserts.
- Deleting a nonexistent ID: errors and **commits nothing**.
- Overflow: errors and **commits nothing**.
- Expected-version mismatch: conflict error and **commits nothing**.

This is a testable specification, not a mandatory rule for all systems.

## 13. Concurrency: CAS, Snapshots, Conflicts, and ABA

### 13.1. Two Writers Both Reading Revision 7

```text
Writer A: read State(v7) → build candidate A
Writer B: read State(v7) → build candidate B
Writer A: compareAndSet(v7, A_v8) → SUCCESS
Writer B: compareAndSet(v7, B_v8) → FAIL
```

If B overwrote `current = B` without CAS, A's update would be lost (*lost update*). CAS rejects updates built on stale snapshots. After failing, B can retry on the new snapshot **if contracted**, or return a conflict to the caller.

### 13.2. Should Retries Be Automatic?

Not every command can safely auto-retry:

- Incrementing a counter might commute in some domains.
- "Set total to X" could overwrite a newer decision.
- External payment side effects cannot be replayed blindly.
- Commands carrying a version precondition must fail when version changes.

In our example, `applyBatch(expectedVersion, commands)` takes an **explicit `expectedVersion`**, so another writer committing causes a conflict error. Never silently reapply onto new state unless the caller permits it.

### 13.3. ABA and Reference Identity

Reference CAS can suffer ABA if a value cycles `A→B→A` and identity checks miss the change. In this lesson's model, each commit allocates **a brand-new `State` object** with monotonically increasing version and never reuses old `State` objects as current, mitigating that risk within the protocol.

For caches or lock-free structures reusing references, look into stamped references, generation counters, or reclamation policies.

### 13.4. Readers Need Safe Publication

In Java, `AtomicReference.set/compareAndSet` provides memory-visibility guarantees for the reference and data built before publication, **provided state is never illegally mutated post-publication**.

Never let internal `byte[]`/`long[]` arrays escape for writers to reuse while assuming CAS makes reads safe.

### 13.5. Consistency Across Multiple Reads

One `view()` call returns a consistent snapshot. Yet:

```java
long before = store.view().totalPaidCents();
doOtherWork();
long after = store.view().totalPaidCents();
```

can read two different versions—which is normal. If a caller needs a multi-step operation on one snapshot, **store `snapshot` in a local variable** instead of calling `view()` repeatedly.

## 14. Domain Specification and Golden Data for the Java Example

To keep the implementation clear, the lesson uses Java 17:

- `OrderId` and `CustomerId` are represented as positive `int`s; production can wrap them in value types to avoid mix-ups.
- `amountCents` is non-negative `long` in one demo currency/unit.
- `OPEN`: present in `openOrderIds`.
- `PAID`: counted in `paidByCustomer` and summed into `totalPaidCents`.
- `CANCELLED`: excluded from both derived views.
- `Order` is immutable; views hold unmodifiable collections.
- Each batch applies commands sequentially and commits one snapshot via CAS.

### 14.1. Golden Fixture at Revision 0

| ID | Customer | Amount (cents) | Status |
|---:|---:|---:|---|
| 90 | 7 | 1,200 | OPEN |
| 10 | 7 | 2,500 | PAID |
| 30 | 8 | 600 | PAID |
| 40 | 7 | 300 | CANCELLED |

**Hand-calculated independent expectations:**

```text
version = 0
openOrderIds = {90}
paidByCustomer:
  7 -> (count=1, sumCents=2500)
  8 -> (count=1, sumCents=600)
totalPaidCents = 3100
```

### 14.2. Batch Update Revision 0 → Revision 1

```text
Upsert(90, customer=7, amount=1200, PAID)
Delete(30)
Upsert(50, customer=8, amount=700, OPEN)
```

After commit:

| ID | Customer | Amount (cents) | Status |
|---:|---:|---:|---|
| 90 | 7 | 1,200 | PAID |
| 10 | 7 | 2,500 | PAID |
| 40 | 7 | 300 | CANCELLED |
| 50 | 8 | 700 | OPEN |

Expected output:

```text
version = 1
openOrderIds = {50}
paidByCustomer:
  7 -> (count=2, sumCents=3700)
  8 -> absent, since no PAID orders remain
totalPaidCents = 3700
```

Note **collection contents and identity**: customer 8 still has an `OPEN` order yet has no entry in `paidByCustomer`. That is a valid distinction between "customer with orders" and "customer with paid orders."

### 14.3. Why Is This Golden Fixture Useful?

It covers:

- An `OPEN → PAID` transition.
- Deleting a `PAID` order.
- Creating an `OPEN` order.
- An untouched `CANCELLED` order.
- A customer vanishing from `paidByCustomer`.
- A customer accumulating two paid orders.
- Non-sequential IDs.
- An old version remaining intact while a writer publishes a new version.

Tests checking only global totals without checking `openIds` or per-customer paid summaries would miss many bugs.

## 15. Java 17: Designing an Immutable Snapshot Containing All Views

**`ConsistentViewsDemo.java`** uses one canonical map, three derived views, and `AtomicReference<View>` to publish consistent snapshots.

This is an **in-memory demonstration**. It does not replace DB transactions, durable logging, or distributed consistency. Its purpose is illustrating **contracts and compute–publish ordering**.

The `java` snippets across Sections 15–18 assemble sequentially into **a single file**, opening the public class once and closing it after `main`.

### 15.1. Domain Records and Immutable Data

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class ConsistentViewsDemo {
    private ConsistentViewsDemo() {}

    public enum Status {
        OPEN, PAID, CANCELLED
    }

    public record Order(
        int id,
        int customerId,
        long amountCents,
        Status status
    ) {
        public Order {
            if (id <= 0 || customerId <= 0) {
                throw new IllegalArgumentException(
                    "IDs must be positive"
                );
            }
            if (amountCents < 0) {
                throw new IllegalArgumentException(
                    "Amount cannot be negative"
                );
            }
            Objects.requireNonNull(status, "status");
        }
    }

    public record CustomerPaid(
        long count,
        long amountCents
    ) {
        public CustomerPaid {
            if (count <= 0 || amountCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid summary"
                );
            }
        }
    }
```

**Characteristics:**

- `Order`/`CustomerPaid` hold only primitives and enums, with no mutable collection references.
- `Order` is a value record, not an ORM entity with lazy loading.
- Units (`amountCents`) and status contracts are fixed upfront.
- There is no second mutable `isOpen` boolean inside `Order`: the single `status` field is canonical.

### 15.2. `View` as a Value Built Once

```java
    public static final class View {
        private final long version;
        private final Map<Integer, Order> ordersById;
        private final Set<Integer> openOrderIds;
        private final Map<Integer, CustomerPaid> paidByCustomer;
        private final long totalPaidCents;

        private View(
            long version,
            Map<Integer, Order> canonical,
            Set<Integer> openIds,
            Map<Integer, CustomerPaid> customerTotals,
            long totalPaidCents
        ) {
            if (version < 0 || totalPaidCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid version or total"
                );
            }

            this.version = version;
            this.ordersById = Map.copyOf(canonical);
            this.openOrderIds = Set.copyOf(openIds);
            this.paidByCustomer = Map.copyOf(
                customerTotals
            );
            this.totalPaidCents = totalPaidCents;
        }

        public long version() {
            return version;
        }

        public Map<Integer, Order> ordersById() {
            return ordersById;
        }

        public Set<Integer> openOrderIds() {
            return openOrderIds;
        }

        public Map<Integer, CustomerPaid> paidByCustomer() {
            return paidByCustomer;
        }

        public long totalPaidCents() {
            return totalPaidCents;
        }
    }
```

**Important:** `View`'s constructor is private; `Store` below creates `View`s solely via `rebuild`. `Map.copyOf`/`Set.copyOf` make collections unmodifiable through the public API, and `Order`/`CustomerPaid` values are immutable. No private array or mutable source map is reachable from `View`.

An immutable `View` **does not prove on its own** that the three derived collections are right; `rebuild` and invariant/golden tests ensure that.

### 15.3. Typed Commands: `Upsert` and `Delete`

```java
    public sealed interface Change
        permits Upsert, Delete {}

    public record Upsert(Order order)
        implements Change {

        public Upsert {
            Objects.requireNonNull(order, "order");
        }
    }

    public record Delete(int id)
        implements Change {

        public Delete {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Delete ID must be positive"
                );
            }
        }
    }
```

By modeling `Upsert` and `Delete` as **data describing changes**, we can:

- Validate the entire batch prior to publication.
- Replay the exact command sequence against a reference model in tests.
- Pass an explicit expected version.
- Separate deciding data changes from publishing state.

Commands are **not yet external effects**; they describe intended changes to an in-RAM demo store.

## 16. Rebuild All Views From Canonical State Before Publishing

### 16.1. Deterministic `rebuild` Function

```java
    private static View rebuild(
        long version,
        Map<Integer, Order> canonical
    ) {
        Set<Integer> openIds = new HashSet<>();
        Map<Integer, CustomerPaid> byCustomer =
            new HashMap<>();
        long total = 0L;

        for (Order order : canonical.values()) {
            if (order.status() == Status.OPEN) {
                openIds.add(order.id());
                continue;
            }

            if (order.status() == Status.PAID) {
                CustomerPaid old =
                    byCustomer.get(order.customerId());

                long oldCount =
                    old == null ? 0L : old.count();
                long oldAmount =
                    old == null ? 0L : old.amountCents();

                long nextCount = Math.addExact(
                    oldCount, 1L
                );
                long nextAmount = Math.addExact(
                    oldAmount, order.amountCents()
                );
                total = Math.addExact(
                    total, order.amountCents()
                );

                byCustomer.put(
                    order.customerId(),
                    new CustomerPaid(
                        nextCount, nextAmount
                    )
                );
            }

            // CANCELLED: contributes to none of the derived views above.
        }

        return new View(
            version,
            canonical,
            openIds,
            byCustomer,
            total
        );
    }
```

`rebuild` accepts canonical state and version and creates **fresh** derived views without mutating the input `Map`. If any addition overflows, `ArithmeticException` throws **before any reference is published**.

**General complexity:** `O(N)` time to scan canonical records and populate hash collections assuming average hashing cost; `O(N)` auxiliary memory in the worst case with many customers/open orders. With hash collisions or GC, real cost varies; measure on your workload.

### 16.2. `Store` Holds Only **One** Atomic Reference

```java
    public static final class Store {
        private final AtomicReference<View> current;

        public Store(Collection<Order> initial) {
            Objects.requireNonNull(initial, "initial");
            Map<Integer, Order> canonical =
                new HashMap<>();

            for (Order order : initial) {
                Objects.requireNonNull(order, "order");

                if (canonical.putIfAbsent(
                    order.id(), order
                ) != null) {
                    throw new IllegalArgumentException(
                        "Duplicate ID: " + order.id()
                    );
                }
            }

            current = new AtomicReference<>(
                rebuild(0L, canonical)
            );
        }

        public View view() {
            return current.get();
        }

        public View applyBatch(
            long expectedVersion,
            List<Change> changes
        ) {
            if (expectedVersion < 0) {
                throw new IllegalArgumentException(
                    "Expected version cannot be negative"
                );
            }

            // Defensive copy so caller cannot mutate command list
            // while the transaction processes.
            List<Change> commands = List.copyOf(
                Objects.requireNonNull(changes, "changes")
            );

            for (;;) {
                View before = current.get();

                if (before.version() != expectedVersion) {
                    throw new ConcurrentModificationException(
                        "Expected revision "
                        + expectedVersion
                        + ", actual " + before.version()
                    );
                }

                if (commands.isEmpty()) {
                    return before;
                }

                if (before.version() == Long.MAX_VALUE) {
                    throw new ArithmeticException(
                        "Version overflow"
                    );
                }

                Map<Integer, Order> candidate =
                    new HashMap<>(before.ordersById());

                for (Change command : commands) {
                    if (command instanceof Upsert upsert) {
                        Order order = upsert.order();
                        candidate.put(order.id(), order);
                    } else if (command instanceof Delete delete) {
                        if (candidate.remove(delete.id())
                                == null) {
                            throw new IllegalArgumentException(
                                "Missing ID: "
                                + delete.id()
                            );
                        }
                    } else {
                        throw new IllegalArgumentException(
                            "Unsupported command"
                        );
                    }
                }

                View after = rebuild(
                    before.version() + 1L,
                    candidate
                );

                // SINGLE commit/publication point.
                if (current.compareAndSet(before, after)) {
                    return after;
                }

                // Another writer published; next loop iteration
                // checks expectedVersion and throws conflict.
            }
        }
    }
```

### 16.3. Why Is There No Partial Commit?

Changes happen on `candidate`, a private `Map`:

- If a `Delete` misses an ID, an exception throws and `current` stays untouched.
- If `rebuild` overflows, an exception throws and `current` stays untouched.
- If another writer wins CAS, `after` is discarded; the next loop sees the revision mismatch and throws conflict.
- Only when **every** command and `rebuild` succeed does CAS swap `current` to a complete `View`.

### 16.4. Do Not Call This an ACID Database

This example ensures internal consistency of **a single in-RAM `Store` instance** using one reference and immutable objects. It does not:

- Persist across crashes.
- Span transactions across multiple tables/databases.
- Handle network timeouts or external side effects.
- Synchronize across multiple JVMs/processes.
- Guard external systems outside `Store` not following this commit protocol.

In production, you can build transactional adapters using the same **validate/compute before commit** pattern, while the real database engine provides transaction and isolation guarantees.

### 16.5. Tradeoffs of Full Rebuild and Copy

Every non-empty batch:

1. Copies the canonical map.
2. Applies commands.
3. Rescans all orders.
4. Builds summary sets/maps.
5. Copies collections into `View`.
6. Publishes.

This design makes correctness easy to prove, though it is not the final choice for workloads doing thousands of updates/s on millions of records.

A natural optimization once contract tests pass is moving to **persistent data structures**, **chunked copy-on-write**, **owned incremental delta maintenance**, or **DB materialized views**—keeping snapshot/atomicity semantics intact while measuring build cost, GC, and peak memory.

## 17. Consistent Reads and Preventing Representation Leakage

### 17.1. Read One Snapshot and Hold It

```java
Store store = ...; // Assume initialized.
View snapshot = store.view();

Order order = snapshot.ordersById().get(90);
boolean isOpen =
    snapshot.openOrderIds().contains(90);
CustomerPaid totals =
    snapshot.paidByCustomer().get(7);
long paidAcrossAllCustomers =
    snapshot.totalPaidCents();
```

**Every read shares `snapshot.version()`**, even if a writer commits after `store.view()` returns.

Never rely on `HashMap/Map.copyOf` iteration order: if an API promises output order, sort/project by key or store order under an explicit contract.

### 17.2. Never Expose a Mutable Map

Counterexample:

```java
class BadView {
    Map<Integer, Order> orders;

    Map<Integer, Order> ordersById() {
        return orders; // Live mutable Map.
    }
}
```

Callers can `put` a new `Order` without updating `openIds` or `paidTotals`. Even single-threaded, invariants break.

If an API needs a small defensive copy:

```java
return Map.copyOf(internalMap);
```

Still ensure **values** are immutable or ownership-cloned. `Map.copyOf` does not deep-freeze object values.

### 17.3. Long-Lived Snapshots Consume Memory

A reader holding `View_v` for minutes keeps the old canonical `Map` and derived collections alive; Java GC cannot reclaim them immediately.

This enables **snapshot consistency**, yet raises peak heap under heavy commits and slow readers. Therefore:

- Bound snapshot retention lifetimes.
- Never cache full version history unboundedly.
- Measure retained heap and allocations.
- Use chunking/structural sharing when warranted.
- Never let API responses retain references to an entire dataset when only a slice is needed.

**Invariants and performance must be measured together; never assume "immutable is always cheap."**

## 18. Golden Tests Across Multiple Views in One Transaction

The test suite below also lives in `ConsistentViewsDemo.java` below `Store` from Section 16. It uses **hand-calculated expected values from Section 14**, never calling `rebuild` to generate expectations.

### 18.1. Assert Helpers and Golden States

```java
    private static void equal(
        Object expected,
        Object actual,
        String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                label
                + "\nExpected: " + expected
                + "\nActual: " + actual
            );
        }
    }

    private static void expectThrows(
        Class<? extends RuntimeException> type,
        Runnable action
    ) {
        try {
            action.run();
        } catch (RuntimeException thrown) {
            if (type.isInstance(thrown)) {
                return;
            }
            throw new AssertionError(
                "Wrong exception: " + thrown,
                thrown
            );
        }
        throw new AssertionError(
            "Missing exception: " + type.getSimpleName()
        );
    }

    private static List<Order> initialOrders() {
        return List.of(
            new Order(90, 7, 1_200, Status.OPEN),
            new Order(10, 7, 2_500, Status.PAID),
            new Order(30, 8, 600, Status.PAID),
            new Order(40, 7, 300, Status.CANCELLED)
        );
    }

    private static void checkInitial(View view) {
        equal(0L, view.version(), "initial version");
        equal(Set.of(90), view.openOrderIds(),
            "initial open IDs");
        equal(
            Map.of(
                7, new CustomerPaid(1, 2_500),
                8, new CustomerPaid(1, 600)
            ),
            view.paidByCustomer(),
            "initial paid customers"
        );
        equal(3_100L, view.totalPaidCents(),
            "initial total paid");
        equal(4, view.ordersById().size(),
            "initial order count");
        equal(
            new Order(40, 7, 300, Status.CANCELLED),
            view.ordersById().get(40),
            "initial cancelled untouched"
        );
    }

    private static void checkAfter(View view) {
        equal(1L, view.version(), "version after batch");
        equal(Set.of(50), view.openOrderIds(),
            "open IDs after batch");
        equal(
            Map.of(7, new CustomerPaid(2, 3_700)),
            view.paidByCustomer(),
            "paid customer after batch"
        );
        equal(3_700L, view.totalPaidCents(),
            "total paid after batch");
        equal(4, view.ordersById().size(),
            "number of orders after batch");
        equal(null, view.ordersById().get(30),
            "deleted order should be absent");
        equal(
            new Order(90, 7, 1_200, Status.PAID),
            view.ordersById().get(90),
            "order 90 must be PAID"
        );
        equal(
            new Order(50, 8, 700, Status.OPEN),
            view.ordersById().get(50),
            "new open order"
        );
    }
```

### 18.2. Why Do `checkInitial` and `checkAfter` Check More Than Aggregates?

They simultaneously verify:

- Version.
- Exact `OPEN` ID set.
- Every per-customer paid summary.
- Global total.
- Canonical order count.
- Deleted, added, and status-changed IDs.
- `CANCELLED` untouched.

If an implementation sums money properly yet forgets to drop an ID from `openIds`, the golden test still **FAILS**.

### 18.3. Successful Batch, Immutable Old Snapshot, and Mid-Batch Errors

```java
    private static void runContractTests() {
        Store store = new Store(initialOrders());
        View original = store.view();

        checkInitial(original);

        View updated = store.applyBatch(0L, List.of(
            new Upsert(
                new Order(90, 7, 1_200, Status.PAID)
            ),
            new Delete(30),
            new Upsert(
                new Order(50, 8, 700, Status.OPEN)
            )
        ));

        checkAfter(updated);
        checkAfter(store.view());

        // Old snapshot remains intact across commit.
        checkInitial(original);

        // Collections are read-only via the public API.
        expectThrows(
            UnsupportedOperationException.class,
            () -> original.openOrderIds().clear()
        );
        expectThrows(
            UnsupportedOperationException.class,
            () -> updated.ordersById().clear()
        );

        // Empty batch is a no-op per contract.
        View afterEmpty = store.applyBatch(
            1L, List.of()
        );
        equal(1L, afterEmpty.version(),
            "Empty batch bumped version");
        checkAfter(store.view());

        // Valid command followed by a failing Delete.
        // First mutation must NOT persist.
        expectThrows(
            IllegalArgumentException.class,
            () -> store.applyBatch(1L, List.of(
                new Upsert(new Order(
                    10, 7, 9_999, Status.PAID
                )),
                new Delete(999)
            ))
        );
        checkAfter(store.view());

        // Rebuild overflows after staging.
        expectThrows(
            ArithmeticException.class,
            () -> store.applyBatch(1L, List.of(
                new Upsert(new Order(
                    60, 7, Long.MAX_VALUE,
                    Status.PAID
                ))
            ))
        );
        checkAfter(store.view());

        // Stale expected revision => conflict.
        expectThrows(
            ConcurrentModificationException.class,
            () -> store.applyBatch(0L, List.of(
                new Delete(10)
            ))
        );
        checkAfter(store.view());

        // Duplicate ID in initial input must be rejected.
        expectThrows(
            IllegalArgumentException.class,
            () -> new Store(List.of(
                new Order(1, 1, 100, Status.OPEN),
                new Order(1, 2, 200, Status.PAID)
            ))
        );

        Store empty = new Store(List.of());
        equal(0L, empty.view().version(),
            "Empty initial version");
        equal(Set.of(), empty.view().openOrderIds(),
            "Empty open set");
        equal(Map.of(), empty.view().paidByCustomer(),
            "Empty paid summary");
        equal(0L, empty.view().totalPaidCents(),
            "Empty total");

        // Ensure empty-to-nonempty transition works cleanly.
        View one = empty.applyBatch(0L, List.of(
            new Upsert(new Order(
                1, 4, 500, Status.PAID
            ))
        ));
        equal(500L, one.totalPaidCents(),
            "Empty -> paid");
        equal(1L, one.version(),
            "One committed batch should increment once");
    }
```

Key checks:

- **Atomic commit:** three commands, single new version.
- **Snapshot lifetime:** reader holding `original` still sees version 0 data.
- **No leaked mutability:** public collections on `View` reject mutation.
- **Failure atomicity:** failing on the second command or on total overflow leaves no residue from earlier commands.
- **Optimistic conflict:** stale expected version is rejected.
- **Empty state:** empty store is uniformly represented with no special-case query hacks.
- **Duplicate identity:** `Map.put` must never silently overwrite duplicate input IDs.

### 18.4. Reassigning a `PAID` Order to Another Customer

Testing only `OPEN → PAID` lets incremental implementations hide bugs when a `PAID` order changes amount or customer. Add this test:

```java
    private static void checkReassignment() {
        Store store = new Store(initialOrders());

        store.applyBatch(0L, List.of(
            new Upsert(new Order(
                90, 7, 1_200, Status.PAID
            )),
            new Delete(30),
            new Upsert(new Order(
                50, 8, 700, Status.OPEN
            ))
        ));

        // PAID order #10 moves from customer 7 to 8,
        // while amount changes 2500 -> 900.
        View revised = store.applyBatch(1L, List.of(
            new Upsert(new Order(
                10, 8, 900, Status.PAID
            ))
        ));

        equal(2L, revised.version(),
            "Reassignment version");
        equal(Set.of(50), revised.openOrderIds(),
            "Open set must not change");
        equal(
            Map.of(
                7, new CustomerPaid(1, 1_200),
                8, new CustomerPaid(1, 900)
            ),
            revised.paidByCustomer(),
            "Reassignment must transfer count/sum"
        );
        equal(2_100L, revised.totalPaidCents(),
            "Paid total after reassignment");

        // Customer 7 must no longer have count=2.
        equal(new CustomerPaid(1, 1_200),
            revised.paidByCustomer().get(7),
            "Old customer retained wrong summary");

        // Transition OPEN #50 to CANCELLED.
        View cancelled = store.applyBatch(2L, List.of(
            new Upsert(new Order(
                50, 8, 700, Status.CANCELLED
            ))
        ));
        equal(Set.of(), cancelled.openOrderIds(),
            "Cancelled order stayed OPEN");
        equal(2_100L, cancelled.totalPaidCents(),
            "Cancelling OPEN order must not alter paid");
        equal(3L, cancelled.version(),
            "Cancel version");
    }

    public static void main(String[] args) {
        runContractTests();
        checkReassignment();
        System.out.println(
            "Consistent derived views: PASS"
        );
    }
}
```

Note: `checkReassignment()` does not imply production should arbitrarily edit settled payment amounts. It is a **general transition test for index algorithms**, not an accounting rule. In production, immutable adjustment/refund events may be required instead of mutating `PAID` orders.

### 18.5. Assembling and Running the Java File

Place **only these implementation blocks** in order inside `ConsistentViewsDemo.java`:

1. `15.1`: imports, class declaration, `Order`, and `CustomerPaid`.
2. `15.2`: `View`.
3. `15.3`: `Change`/`Upsert`/`Delete`.
4. `16.1`: `rebuild`.
5. `16.2`: `Store`.
6. `18.1`: assertions, fixtures, and golden checks.
7. `18.3`: success/fail/no-op tests.
8. `18.4`: reassignment test and `main` closing the class.

**Do not** include the standalone anti-pattern snippets from Sections 10, 11, and 17—they illustrate mistakes and are not part of the runnable program.

Commands with JDK 17+:

```bash
javac --release 17 ConsistentViewsDemo.java
java ConsistentViewsDemo
```

**Expected** output when all tests pass:

```text
Consistent derived views: PASS
```

This is **expected output**, not a claim of having compiled or executed it during authoring. Compile and run it in your target JDK/environment before relying on it.

### 18.6. Intentional Limitations of the Example

- Every update rebuilds all views; not yet tuned for massive scale.
- No DB, WAL, replication, crash recovery, or filesystem.
- No multi-Store or cross-process transactions.
- No business authorization, tenant scoping, or payment integration.
- Single currency only, simplified accounting rules.
- `applyBatch` takes sequential upserts/deletes without event-ID idempotency.
- `AtomicReference` guarantees consistent publication only inside **one JVM instance**.
- Tests do not replace full concurrency stress or property-based suites.
- Calling getters across **two separate `view()` calls** does not promise a shared snapshot.

The central lesson is demonstrating **a single commit point for all derived views**, rather than updating each structure independently and hoping they stay aligned.

## 19. Designing Invariant Tests to Catch Bugs Masked by Aggregates

### 19.1. Verify Every View Against an Independent Reference Model

A thorough test suite keeps a simple reference function:

```text
referenceFromCanonical(orders):
  openIds = {id | status OPEN}
  paidRows = all orders with status PAID
  paidByCustomer = group paidRows by customer
  totalPaid = exact sum paidRows
```

After every batch, verify:

```text
actual.openOrderIds == reference.openIds
actual.paidByCustomer == reference.paidByCustomer
actual.totalPaidCents == reference.totalPaid
actual.ordersById == expectedCanonical
```

**Never use `Store.rebuild` itself as the oracle** for a differential test—it can share the exact same bug. Section 14's golden fixture plus an independent reference implementation reduces *common-mode failure*.

### 19.2. Critical Edge Cases

| Input / Transition | Risk to Catch |
|---|---|
| Empty store | Nulls, missing summaries, version |
| Single `OPEN` order | Does open index hold the exact ID? |
| `PAID` order with amount 0 | Count increments while sum stays unchanged |
| Multiple `PAID` orders per customer | Accurate counts and sums |
| `PAID` reassigned customer A → B | Removing old contribution |
| `PAID` amount decreased or increased | Accurate total adjustment |
| `OPEN → CANCELLED` | Removed from open set |
| `CANCELLED → PAID` | Added to paid summary |
| Delete `PAID` | Subtract contribution / tombstone |
| Delete nonexistent ID | Error / no-op per contract |
| Two upserts for same ID in one batch | Command ordering / last operation |
| Delete then Upsert same ID | Recreate per policy |
| Amounts near `Long.MAX_VALUE` | Arithmetic overflow, rollback |
| Invalid status / nulls / IDs | Validation |
| Snapshot held across commits | Contents stay unchanged |
| Two writers on same revision | Zero lost updates |
| Copies across two versions | Readers never mix versions |
| Permuted input order | ID mappings and aggregates unaffected |
| Retried identical `eventId` | Never double-counted when idempotent |
| `N` around chunk/SIMD widths | No dropped tails |

### 19.3. Deliberate Fault Injection (Mutation Testing)

Mutation tests can intentionally break code by:

- Removing `openIds.remove` on `PAID` transitions.
- Forgetting to subtract old contributions before adding new ones.
- Keying the Map with the wrong `customerId`.
- Skipping one row during rebuild.
- Updating `totalPaid` without updating `paidByCustomer`.
- Removing `Math.addExact` to let overflow wrap.
- Publishing `ordersById` before derived maps finish building.
- Calling `Map.put` silently on duplicate input IDs.

If no test fails on any of these injected bugs, the test suite is not strong enough for layout changes.

## 20. Concurrency Testing: Reading One Snapshot or Torn Fragments?

A reader displays:

```text
Order #90: PAID
Open order count: 1
Total paid: 3700
```

Each field could be valid at a different instant, yet **they do not form a consistent snapshot** if one field came from version 0 and two came from version 1.

### 20.1. What Stress Tests Should Verify

- Multiple readers holding individual `View`s across many writer commits.
- Every `View` internally consistent with its own `ordersById`.
- A `View`'s version never changing post-publication.
- No mutable collection mutating after `View` is returned.
- Two writers targeting the same `expectedVersion`: at most one non-empty batch succeeds.
- Readers observe only **complete before/after snapshots**, never intermediate states.
- Concurrent candidate building by competing writers causes zero races; failed CAS leaves zero residue.

### 20.2. Test Interleavings Rather Than Just "Spawning Threads"

Running a stress test for a few seconds may miss rare races. Where possible:

1. Use a barrier so two writers both read revision 0.
2. Have both build candidates.
3. Have both race to CAS.
4. Assert exactly one winner and one conflict.
5. Assert the final snapshot matches the winner and all invariants.
6. Repeat across deletes, overflows, and varied command types.

Use test-only barriers/hooks or controlled model checkers. **Never use `Thread.sleep` as an ordering guarantee**; delays do not establish happens-before.

### 20.3. Read Isolation Is Not Global Freshness

A reader holding `View_v` for 5 seconds continues seeing old data even after a writer commits `View_{v+1}`; that is **the snapshot contract**, not tearing. If an app must always read the latest state on a call, change how snapshots/versions are fetched rather than mutating old snapshots under active readers.

### 20.4. Version Visibility Across the Network

Across multiple processes, a local `AtomicReference` cannot stop a client from reading revision 100 from pod A and then revision 98 from pod B. Read-your-writes / monotonic reads require session/version routing or matching storage/replication policies.

## 21. Reconciliation and Self-Healing When Views Have Drifted

A production system may have stored multiple projections for a long time. Once drift is discovered, saying "starting today the update code is fixed" is not enough: **historical data is still wrong**.

### 21.1. Reconciliation Job

A reconciliation job can:

1. Pick a canonical snapshot and checkpoint/version.
2. Recompute derived views independently.
3. Compare counts, sums, and every ID/partition.
4. Report bounded mismatches without leaking sensitive data.
5. Flag partitions/views needing rebuild.
6. Rebuild in staging.
7. Swap/activate the new view only after verifying version/offset.
8. Monitor drift as new changes continue syncing.

### 21.2. Why a Single Global Checksum Is Insufficient

Two bugs can cancel out in a sum; hashes can collide; bad canonicalization can hide duplicates. Therefore:

- Compare counts per status, customer, and partition.
- Compare identity mappings, not just totals.
- Use per-chunk checksums/hashes **as a filter**, with drill-down to rows/fields on mismatch.
- Record source revision, projection revision, and schema/policy versions.
- Watch numeric types, currencies, timezones, and collations during reconciliation.

### 21.3. Rebuilding While Source Data Keeps Changing

If the snapshot starts at log offset 1000 while updates 1001..1500 keep arriving, design:

```text
source snapshot @ offset 1000
            |
            v
build projection baseline
            |
            v
replay events 1001..current
            |
            v
verify watermark / atomic cutover
```

Prevent gaps between snapshot read and CDC start, and guard against duplicate replays at the seam. A naive "rebuild then swap" that ignores updates arriving mid-rebuild can **revert the system to an older state**.

### 21.4. Classify Mismatches by Risk

- **Payment / revenue / authorization errors:** top priority; may require halting operations or rolling back per runbooks.
- **Search index lagging a few seconds within budget:** monitor lag and queue depth.
- **Dashboard summary missing a partition:** checkpointed rebuild or backfill.
- **Display cache showing stale UI:** invalidate/TTL and trace root cause.

Never alter the canonical source just to "match" a derived cache unless the source itself is proven wrong. Usually the projection must be rebuilt, governed by your authority contract.

## 22. Database Transactions: In What Sense Are Multiple Tables Updated Together?

In production, canonical data and derived views may live in the same database or across systems.

### 22.1. Same Database, Same Transaction

Suppose we have:

```text
orders(id, customer_id, amount_cents, status, version)
customer_paid_summary(customer_id, paid_count, amount_cents)
```

An update path might run:

```sql
BEGIN;

-- Illustrative SQL only, not a complete portable transaction.
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status = 'OPEN';

-- Proceed ONLY if the UPDATE above modified exactly 1 row.
-- Summary table must reflect exact old/new contributions.
UPDATE customer_paid_summary
SET paid_count = paid_count + 1,
    amount_cents = amount_cents + :amount_cents
WHERE customer_id = :customer_id;

COMMIT;
```

**Warning:** this SQL is conceptual only. It omits creating missing summary rows, concurrent changes, numeric/constraint overflow, affected-row checks, failures, event emission, and isolation levels. Never copy it verbatim into production.

When both updates sit inside **one proper DB transaction** with suitable isolation, locking, and constraints, transactional readers avoid dirty/partial states. Still verify:

- Do SQL queries read both tables from a single consistent snapshot?
- Are lost updates / write skew prevented under concurrent writers?
- Does the summary row have unique constraints and clear null policies?
- Do deletes/rollbacks update summaries?
- Can application transaction retries double-apply?
- If the second SQL write fails, does the whole transaction roll back cleanly?
- Do read replicas or CDC introduce lag?

### 22.2. Transactions Do Not Catch Wrong Business Logic

If code **forgets to update `customer_paid_summary`**, the transaction happily commits `orders.status=PAID` while the summary stays stale.

ACID guarantees atomicity/durability at the DB level—it **does not know your domain's `paidSum` formula**. You still need constraints, engine materialized views, tested triggers, or tests/reconciliation.

### 22.3. Triggers Help Yet Create Hidden Write Paths

Triggers can maintain summaries whenever an `orders` row changes state, centralizing update rules at the DB boundary.

Risks:

- Teams unaware of triggers assume they are writing only one table.
- Impact on write latency and lock contention.
- Trigger edge cases on multi-row updates, rollbacks, and recursion.
- Schema migrations breaking triggers on new columns/cases.
- Backfills/replays firing triggers unintentionally or missing them.

Use triggers only when contracts and operations are clear—not as magic shielding against all consistency bugs.

### 22.4. Automatic vs. Batch-Refreshed Materialized Views

Some engines maintain materialized views incrementally; others require `REFRESH MATERIALIZED VIEW` or batch jobs. That difference governs:

- Promised freshness.
- Visibility inside the same transaction.
- Peak CPU/IO during refresh.
- Atomic swaps vs. readers seeing empty/stale windows.
- Blocking/locking and write amplification.

**Never assume from the name "materialized view" that it updates in the source transaction.** Check your exact DBMS engine and version.

### 22.5. DBMS-Managed Indexes Differ From Hand-Rolled Caches

A DBMS B-tree or secondary index updates inside the storage engine's transaction semantics. A hand-rolled `Map<CustomerId,Total>` cache in app memory **inherits zero transaction guarantees** merely because the source lives in a DB.

Often a DB **index or covering index** provides plenty of speed with far less risk than building a mutable projection in application memory. Check query plans first.

## 23. Asynchronous Read Models: Allowed to Lag, Never Allowed to Lie

Suppose an OLTP DB is the source of truth and analytics/search views update via CDC or outbox.

### 23.1. Define Freshness via Offsets/Watermarks

```text
source committed offset:       1200
projection applied offset:     1195
projection lag (by offset):       5 events
```

"5 events" of lag does not equal "5 seconds": event rates vary. Track:

- Source commit offset/time.
- Applied offset/time.
- Queue backlog / oldest message age.
- Wall-clock lag where clocks/timestamps allow.
- Errors, retries, dead letters, and throughput.
- Contracts for read-after-write, max staleness, or snapshot consistency.

A dashboard capped at 30 seconds lag must monitor **time lag**, not event count alone.

### 23.2. Idempotency for At-Least-Once Events

Suppose `OrderPaid(eventId=E7,orderId=90,amount=1200)` is redelivered after a timeout. Projection worker:

```java
// Counterexample:
paidTotal += event.amountCents();
```

Two deliveries → `paidTotal` grows by 2400 for one business event.

Safer protocol:

```text
apply(event):
  check eventId/aggregateVersion against durable checkpoint
  if duplicate: skip
  else:
    validate order/version/transition
    compute new canonical projection state
    update derived views
    persist state + dedupe marker/checkpoint atomically
```

**Crucial:** checking duplicates and writing the marker in separate transactions still leaves race or crash gaps. Dedupe checkpoints and state updates need the same atomic boundary or equivalent idempotency.

### 23.3. Reordering and Per-Entity Versions

```text
Order 90:
  v7 = OPEN
  v8 = PAID
  v9 = CANCELLED
```

If the projection processes `v9` before `v8` and later applies `v8` as current, state reverts to `PAID`.

Options:

- Enforce per-entity-key ordering.
- Check `expectedVersion` and buffer missing events.
- Apply last-write-wins **only when semantics and time sources are valid**.
- Rebuild from canonical source upon detecting gaps.
- Proper snapshot/compaction rules.

Never trust `event.timestamp` alone if clocks across processes skew or event time differs from commit order.

### 23.4. Deletes, Tombstones, and TTLs

When an order is deleted or disappears, read models must define:

- Immediate delete vs. tombstone marker.
- Can delete arrive before an older update?
- When can tombstones be purged without letting old events resurrect deleted rows?
- Does replaying history recreate deleted data?
- Retention, audit, and privacy rules.

A projection "resurrecting" a deleted record from a late-arriving old event is a classic bug when tombstones/versions are forgotten.

### 23.5. Outbox Does Not Make the Whole Pipeline Exactly-Once

A transactional outbox stores business state and event intent in one DB transaction. Relays can still resend after crashes, and consumers can still receive duplicates. Projections still need consumer-side idempotency.

A pipeline seeming "exactly once" inside one engine may guarantee it only within part of the boundary. Always state **the exact scope of guarantees**.

### 23.6. Reports Must Not Mix Snapshots

If a revenue report pulls `orders` from replica version 1000, `refunds` from version 995, and `currencies` from version 980, the combined figures may represent no real point in time.

Use common watermarks/snapshots or explicit contracts stating acceptable cross-source skew. Without cross-source transactions, publish freshness clearly and avoid treating results as an instantaneous ledger.

## 24. Cache Invalidation: TTLs Do Not Replace Correctness Contracts

An API caches:

```text
order:90 -> {id=90,status=OPEN,amount=1200}
customer:7:paidTotal -> 2500
```

After `OPEN → PAID`, canonical state updated while caches may stay stale. Choose a strategy:

### 24.1. Cache-Aside

```text
Read:
  get from cache
  if miss -> fetch canonical -> populate cache

Write:
  commit canonical
  invalidate/update relevant keys
```

Race risk:

```text
Reader A: cache miss, starts fetching old version
Writer B: DB commits new version, invalidates key
Reader A: fetch finishes, repopulates cache with old version
```

**Deleting cache after write does not prevent stale-fill races.** Mitigate with versioned cache entries, conditional sets, leases/generations, or other mechanisms matching your consistency contract.

### 24.2. Write-Through and Write-Behind

- **Write-through:** intermediary writes cache and source per protocol; not automatically atomic across two systems.
- **Write-behind:** writes cache/queue first and flushes asynchronously; carries data-loss, reordering, crash, and read-consistency risks.
- **Cache-aside:** app manages invalidation/reads; straightforward yet requires checking races and invalidation coverage.

Never name a pattern and assume consistency follows automatically.

### 24.3. TTL Bounds Cache Age, Not Transaction Guarantees

A 60-second TTL **may** fit product recommendations. For payment status, authorization, or inventory reservations, 60-second-old data breaks business rules.

Nor does TTL guarantee caches refresh **at exactly 60 seconds** everywhere: lazy expiration, background eviction, replication, and clocks depend on the cache engine.

### 24.4. Cache Keys Must Include Full Context

Reads often depend on:

- Tenant/customer permissions.
- Currency/timezone/locale.
- Policy / feature-flag versions.
- Data snapshot/revision.
- Query filters/pagination.
- Schema version.

If a key contains only `orderId` while responses vary by tenant or role, cross-tenant data leaks or authorization bypasses occur. **Never dismiss cross-tenant cache leaks as "merely stale"**; they are security vulnerabilities.

### 24.5. Cache Stampedes and Old Versions

When a hot key expires, thousands of readers rebuild it simultaneously, slamming DB/CPU. Use request coalescing, bounded concurrency, stale-while-revalidate (if contracted), prewarming, or versioned snapshots.

With stale-while-revalidate, honor freshness contracts; never enable it for strict read-after-write paths.

## 25. SoA/ECS: Every Column Is a Derived View of the Same Identity

In Data-Oriented Design, splitting data into columns optimizes access patterns while complicating structural mutations.

### 25.1. Sparse-Set Example

```text
denseIds:   [A, B, C, D]
posX:       [1, 2, 3, 4]
velX:       [5, 6, 7, 8]
enabled:    [T, T, F, T]
idToSlot:   A→0, B→1, C→2, D→3
```

After `swap-remove(B)`:

```text
denseIds:   [A, D, C]
posX:       [1, 4, 3]
velX:       [5, 8, 7]
enabled:    [T, T, F]
idToSlot:   A→0, D→1, C→2
```

Swapping `denseIds` and `posX` while leaving `velX` unmoved leaves equal-length arrays where entity D holds B's velocity.

### 25.2. Never Let Multiple Systems Mutate Shared Structure Without Barriers

```text
MovementSystem writes pos[]
HealthSystem deletes entities and swap-removes slots
RenderingSystem reads pos[] using a cached slot index
```

Without ownership/scheduler conflict rules, slots shift mid-pass. Enforce:

- Explicit component read/write schedules.
- Structural command buffers.
- Synchronization/barriers or epochs/versions.
- Generational handles on slot reuse.
- Consistent updates across all columns and indexes.
- Tests for stale handles and delayed readers.

### 25.3. Pick the Source of Truth in ECS

Some ECS engines treat archetype chunks as canonical component storage, making `idToLocation` a derived index—without a separate canonical `Map<EntityId,EntityObject>`.

**Do not maintain both an object graph and SoA in parallel** "for API convenience" without an update protocol. Build typed projections/views from the ECS source, or designate one authoritative owner and version-sync the rest.

### 25.4. SIMD and Batching Do Not Solve Atomicity

A vectorized kernel can compute `newPosX[]` rapidly, yet if entities are deleted or migrate mid-pass, outputs corrupt. Separate:

1. Input snapshots/ownership.
2. Pure batch transforms or staged outputs.
3. Validation and tail handling.
4. Structural changes/commits at barriers.
5. Version publication and cache/index invalidation.

**Scan speed and system-wide consistency are two distinct problems.**

## 26. Cost of Multiple Views: Read Speed Is Not Total Cost

A materialized aggregate cuts query latency, while adding system costs:

- Initial view build.
- Per-update/delete maintenance.
- Index/cache memory.
- Allocation/GC or write amplification/compaction.
- Version checks and synchronization.
- Backfills/rebuilds and reconciliation.
- CDC pipeline I/O and CPU.
- Inconsistency risk and recovery labor.
- Tail write latency when maintaining many projections.

### 26.1. General Cost Model

Over a measurement interval:

- \(Q\) reads.
- \(W\) updates.
- \(T_{\text{scan}}\): CPU/time to compute from source per read.
- \(T_{\text{lookup}}\): cost to read a prebuilt view.
- \(T_{\text{maint}}\): view maintenance cost per write.
- \(T_{\text{build}}\): scheduled build/rebuild cost.

A **conceptual** comparison:

\[
C_{\mathrm{onDemand}}\approx Q T_{\mathrm{scan}}.
\]

\[
C_{\mathrm{materialized}}\approx
T_{\mathrm{build}}+QT_{\mathrm{lookup}}+WT_{\mathrm{maint}}.
\]

Memory, GC, storage, recovery, and consistency do not convert automatically into the same units here; measure or price them transparently alongside CPU time.

### 26.2. **Hypothetical** Numerical Example

Suppose in one second:

- 500 summary queries.
- 10 updates.
- Recompute scan: 12 ms/query.
- Materialized lookup: 0.2 ms/query.
- Full view rebuild: 20 ms/update.

**Recompute on read:** \(500\times12=6,000\) ms cumulative compute per second.

**Materialize + rebuild per update:** \(500\times0.2+10\times20=300\) ms cumulative.

Under these **assumptions**, materialization looks attractive. Never equate cumulative work to 6 s or 0.3 s request latency: work runs across cores, contends on caches/locks, and alters peak RAM. These numbers are not benchmarks.

### 26.3. Heavy Writes Flip the Tradeoff

If updates rise from 10 to 1,000/s, full rebuilds at 20 ms/update demand **20,000 ms of cumulative work/s**—unsustainable within tight budgets. Candidates then include:

- Incremental maintenance.
- Batching updates before rebuilding once.
- COW/persistent state with structural sharing.
- Materializing only truly hot projections.
- Async read models if freshness contracts allow.
- Database engine indexes/queries instead of custom caches.

Bigger batches are not always better: huge batches inflate **writer latency, peak memory, and publication delay**.

### 26.4. Memory Budget and Retained Snapshots

If one `View` version holds 200 MB of derived data and readers hold 10 versions concurrently, retained RAM vastly exceeds one version even with structural sharing.

Measure:

- Peak heap/RSS.
- Retained old snapshots.
- GC pauses / allocation rates.
- Build/rebuild p95/p99 durations.
- Active snapshot version count.
- Write backlogs and application throughput.
- Page cache / DB index size for disk-backed views.

### 26.5. Consistency Level Is Also a Product Target

An analytics summary can often lag 10–60 seconds. A withdrawal authorization check needs tighter consistency. Never apply the same eventual-consistency policy to both just because they share a caching framework.

## 27. Case Study: Per-Warehouse Inventory and Derived Tables

An inventory service holds canonical data:

```text
StockByWarehouse(productId, warehouseId, quantity, revision)
```

For UI and operations, it maintains:

- `stockByProduct[productId]`: sum across warehouses.
- `outOfStockProductIds`: products with zero total stock.
- `availableByWarehouse[warehouseId]`: in-stock products per warehouse.
- `searchIndex`: "in stock" filter.
- `inventoryCardCache`: fast UI response cards.
- `lowStockAlerts`: alert list for ops staff.

### 27.1. Routine Restock Event

```text
SKU P1 at warehouse W2:
  quantity: 0 -> 15
```

If canonical stock updates while `outOfStockProductIds` forgets to drop P1, the product page still says out of stock. If `searchIndex` lags, search and detail pages contradict each other.

### 27.2. Not Every View Must Update in the Same Transaction

Choose per requirement:

- **Order placement / reservation:** read authoritative state with proper locking/versioning and strict consistency.
- **Homepage product cards:** tolerate seconds-old cache if product approves.
- **Search index:** eventual consistency with published lag.
- **End-of-day low-stock report:** scheduled batch rebuild.
- **Critical stock alerts:** dedicated delivery/idempotency pipeline.

The key is **separating authoritative paths from approximate read paths**, rather than forcing search indexes into the OLTP database transaction on every restock.

### 27.3. Concurrency Easily Corrupts Derived Totals

Two requests selling 7 and 9 units out of 15 in stock:

```text
A: read available = 15; wants 7
B: read available = 15; wants 9
A: write available = 8
B: write available = 6
```

Both think they succeeded even though `7 + 9 = 16 > 15`. This is **lost update / oversell**; keeping derived caches in sync cannot save it if authoritative reservation is non-atomic.

One DB-dependent approach is conditional update:

```sql
-- Illustrative: DB must check affected rows,
-- transactions, locking/isolation, and constraints.
UPDATE stock
SET quantity = quantity - :reserved
WHERE product_id = :product
  AND warehouse_id = :warehouse
  AND quantity >= :reserved;
```

Once the source transaction succeeds, update read models per designed protocol. Multi-warehouse/multi-row reservations require transactions spanning all affected rows and preconditions.

### 27.4. Cascade From One Stale View

```mermaid
flowchart TD
    A["Canonical stock commit"] --> B["Derived total updated"]
    A --> C["Out-of-stock index missed update"]
    C --> D["Product listing shows wrong status"]
    D --> E["Search/read model caches wrong listing"]
    E --> F["Customer sees contradictory availability"]
    F --> G["More retries/support requests"]
```

A single missed derived view can generate cascading load and operational cost, not just a single wrong number.

### 27.5. Remediation Plan for the Inventory System

1. Designate versioned `StockByWarehouse` as canonical source—never UI caches.
2. Take a consistent source snapshot and define `stockByProduct`/`outOfStock` deterministically.
3. Add reconciliation per warehouse/product/ID.
4. Embed versions/watermarks into every projection/read model.
5. Use transactions/atomic publication for views requiring strict consistency.
6. Use CDC/outbox with dedup/ordering for eventual views.
7. Instrument lag, mismatch, missing keys, and backlog metrics.
8. Shadow-compare during rollout without duplicating stock movements.
9. Canary with rollback/rebuild/repair procedures.
10. Re-measure write latency, memory, GC, search lag, p99, and oversells/errors.

## 28. Observing Consistency: Which Metrics Actually Help?

Do not measure only "99% cache hit rate." Cache hits can still serve stale or wrong data.

### 28.1. Suggested Metrics

| Conceptual Metric | Scope | Purpose |
|---|---|---|
| `projection_source_version` | Source partition/aggregate | Know canonical version |
| `projection_applied_version` | Each projection | Spot lag and regressions |
| `projection_lag_seconds` | Source→view | Track freshness in time |
| `projection_rebuild_duration_seconds` | Rebuild job | Monitor rebuild cost |
| `projection_rebuild_failures_total` | Pipeline | Alert on failed rebuilds |
| `projection_reconcile_mismatch_total` | Sample/partition | Surface divergence |
| `projection_reconcile_checked_total` | Same denominator | Compute meaningful mismatch rates |
| `projection_event_duplicates_total` | Consumer | Verify retries/dedup |
| `projection_event_out_of_order_total` | Consumer | Detect sequence gaps |
| `projection_backlog_oldest_age_seconds` | Queue | Catch freshness SLO breaches |
| `cache_stale_read_total` | Cache/read path | Track observed stale reads |
| `snapshot_retained_versions` | In-memory store | Catch old view retention |
| `projection_publish_conflicts_total` | CAS/transaction | Monitor update contention |

These are **illustrative names**, not claiming any exporter provides them out of the box. Pick counters, gauges, histograms, and bounded label cardinality appropriately.

### 28.2. Does "Mismatches = 0" Really Mean PASS?

If the reconciliation job never ran, `mismatches = 0` proves nothing. Pair it with:

- Records/partitions checked.
- Time since last completed run.
- Source revision and projection revision.
- Sampling strategy.
- Regions skipped due to errors/timeouts.
- Policy/version-approved discrepancies.
- Total un-reconciled views/partitions.

Never trust a green "0 errors" dashboard when the reconciliation job is hung.

### 28.3. Sampling, Security, and Cardinality

Logging every order/customer mismatch leaks personal data or explodes metric cardinality. Instead:

- Use aggregate counts/histograms rather than IDs as metric labels.
- Keep ID/event correlation in authorized, redacted traces/logs.
- Save synthetic reproducers for debugging.
- Sample payloads strictly per security policy.
- Rate-limit backfills/reconciliation to avoid overloading the source.

### 28.4. A Meaningful Alert

Instead of `"projection lag > 0"` (always true on eventual replicas), alert on:

> "Dashboard read model lags past the 60s limit for 5 minutes, backlog is growing, and 2 partitions failed reconciliation."

Combine **threshold, duration, scope, and product impact** to eliminate noisy alerts.

## 29. Remediation Roadmap for Systems With Sprawling Caches and Indexes

### Step 1 — Inventory Every Representation

For each view, record:

- What source does it derive from?
- Who owns it and where do updates run?
- Can any other code path mutate it directly?
- Who handles create/update/delete/rollback/retry?
- What source rebuilds it?
- Which consumers need strict vs. eventual consistency?

### Step 2 — Lock Down Contracts and Versioning

Specify:

- Identity, schema, currency/units, and null/duplicate policies.
- Source revisions/log offsets.
- Freshness SLOs.
- Transaction/atomicity boundaries.
- Which reads serve critical transactions.
- Retry/idempotency and event ordering.
- Behavior on source/projection mismatch.

### Step 3 — Build Golden/Reference Checks and Reconciliation

- Write small independent expected cases.
- Compare per ID and per group, not just global totals.
- Run dry-run diffs on identical snapshots.
- Measure mismatch rate, sample size, and rebuild cost.
- Capture root causes and minimal reproducers.

### Step 4 — Establish One Authoritative Write Path

- Stop mutating the same fact from unmanaged code paths.
- Designate one transaction/owner/source and one logical commit point.
- Place derived views behind a versioned boundary.
- Add precondition checks; never mutate state on failure.

### Step 5 — Backfill/Rebuild Projections at Exact Revisions

- Capture a source snapshot.
- Build the derived view in staging.
- Catch up on deltas/CDC arriving during the build.
- Verify invariants and watermarks.
- Swap/activate atomically or serve per policy.
- Keep fallback/rollback to a known-good view.

### Step 6 — Controlled Rollout

- Shadow reads/diffs without double side effects.
- Canary by partition/tenant/traffic where appropriate.
- Monitor lag, mismatches, CPU/GC, memory, and read/write latencies.
- Halt rollout if correctness or SLOs degrade.
- Trace and repair historically drifted records/views.

### Step 7 — Prune Unneeded Redundant State

Remove obsolete views **only after** confirming all consumers migrated and no legacy read/write paths remain. Every view removed eliminates:

- One place that can drift.
- One update obligation.
- One recovery scenario.
- Memory/storage and test burden.

**Simplification can be the best optimization**, especially when datasets are small or engine indexes suffice.

## 30. Anti-Patterns: "Optimizations" That Desynchronize Views

| Wrong Practice | Why It Is Risky | Fix |
|---|---|---|
| Storing mutable `isPaid` alongside `status` | Two competing truths | One canonical status, derived predicate |
| Updating multiple `Map`s in every controller | Easy to miss one write path | Single owner / commit protocol |
| Using `ConcurrentHashMap` everywhere as a "transaction" | Per-op thread-safe, not compound-atomic | Locks / transactions / immutable snapshots |
| Making each view field `volatile` | Readers see mixed old/new views | Publish one `State` reference |
| Writing canonical first, computing derived later | Exceptions leave partial state | Compute/validate before commit |
| Incrementing count by `+1` on every event | Retries double-count | Idempotency and versioning |
| Adding only `new.amount` on updates | Fails to subtract old contribution | Delta `old→new` |
| Monitoring only global totals | Masks per-customer / identity bugs | Golden per-ID / per-group checks |
| Converting lists to `Set` during comparison | Drops duplicates, hides missing rows | Bag/multiset/unique-ID checks |
| Mutating maps returned from getters | Bypasses invariants and versions | Immutable views / no aliasing |
| Calling `Map.copyOf` with mutable values | Shallow copy only | Deep immutability / ownership |
| Using slots as domain IDs | Swap-remove/reuse breaks identity | Stable IDs and generation mapping |
| Deleting records without tombstones | Old events resurrect rows | Version/tombstone policies |
| 60s TTL on payment status | Stale reads violate contract | Strong reads or version barriers |
| Keying cache by `orderId` without tenant/role | Auth leaks and wrong data | Auth context and policy version |
| Invalidating after write ignoring stale-fill races | Reader re-populates old value | Versioned conditional fills |
| Treating outbox as end-to-end exactly-once | Relays still duplicate | Consumer idempotency |
| Treating timestamps as global commit order | Clock skew / duplicate timestamps | Versions / sequences / offsets |
| Backfilling then swapping while dropping mid-build events | Reverts view to older state | Snapshot offset + CDC catch-up |
| Measuring only cache-hit rate | Cache can hit yet lie | Lag / mismatch / invariant metrics |
| Checking only `mismatch total = 0` | Unknown if job even ran | Checked count / coverage / last run |
| Editing source to match cache on drift | Inverts authority | Verify source then rebuild view |
| Adding 10 derived tables for one query | High write/memory/recovery cost | Scan or query DB where reasonable |
| Rebuilding everything on every large update | CPU/GC/peak RAM spike | Batching / incremental / chunked views |
| Requiring read-after-write on async projections | Contract unachievable | Route by consistency requirements |
| Summing multiple currencies into one total | Meaningless total | Currency dimension and FX policy |
| Dropping `Math.addExact` to optimize | Overflow silently corrupts totals | Exact numeric policies |
| Conflating refunded/cancelled | Summary breaks accounting | Domain spec, audited transitions |
| Changing view schema without versioning | Consumers misparse | Schema evolution / golden fixtures |
| Testing only happy path | Misses deletes/retries/overflows/races | Contract + failure-injection tests |
| Claiming "SoA is fast" while ignoring index/rebuild | Compares two different problems | End-to-end cost models |
| Deleting old code before data rollback works | Unrecoverable on mismatch | Expand–migrate–contract |

### 30.1. Three Questions to Review Any New Derived View

Before approving a PR adding a Map, cache, index, or summary:

1. **"Which source of truth is this view a function of, and at which version?"**
2. **"Who handles create, update, delete, rollback, and retry?"**
3. **"If lost or drifted, can we detect, rebuild, and recover without guessing?"**

If these cannot be answered, do not let the new view drive critical business logic.

## 31. Practice Exercises

### Exercise 1 — Spot the Broken Invariant

```text
ordersById[90] = Order(90, customer=7, amount=1200, PAID)
openOrderIds = {90}
```

**Requirement:** pinpoint the contradiction and write an automated assertion to catch it.

**Hint:** `openOrderIds` must match **exact** IDs with `status==OPEN`, not an approximate set.

### Exercise 2 — Compute Initial Golden State

Given the four orders in `14.1`:

**Requirement:** compute `openIds`, `paidByCustomer`, and `totalPaidCents` per demo rules.

**Hint:** `{90}`; customer 7 `(1,2500)`, customer 8 `(1,600)`; total `3100`.

### Exercise 3 — Three-Change Batch

Apply `Upsert(90→PAID)`, `Delete(30)`, `Upsert(50→OPEN)`.

**Requirement:** recompute all derived views and version; explain why customer 8 vanishes from `paidByCustomer`.

**Hint:** open `{50}`; customer 7 `(2,3700)`; total `3700`; version `1`.

### Exercise 4 — Updating a `PAID` Order

Order #10 (`PAID`) changes amount from `2500` to `900`, and customer from `7` to `8`.

**Requirement:** compute per-customer summaries and total after the change, starting from Exercise 3's state.

**Hint:** customer 7 becomes `1200`; customer 8 becomes `900`; total `2100`.

### Exercise 5 — Bugs Without Exceptions

The system forgets to update `openIds` yet keeps returning HTTP 200.

**Requirement:** why are exception logs and error-rate metrics insufficient? Pick three useful metrics/assertions.

**Hint:** invariant drift, stale count, missing/extra IDs, reconciliation coverage.

### Exercise 6 — Multiple Thread-Safe Maps

A service uses `ConcurrentHashMap` for orders and summaries plus `AtomicLong` for total.

**Requirement:** explain why readers still observe partial updates. Draw a timeline with one writer and one reader.

**Hint:** individual operations are atomic; multiple operations share no commit point.

### Exercise 7 — Two `volatile` Variables

Writer assigns `orders=newOrders` then `openIds=newOpenIds`; a reader reads between them.

**Requirement:** how does the reader observe torn results? Propose a snapshot design.

**Hint:** `AtomicReference<View>` or a shared single-owner lock.

### Exercise 8 — Mid-Batch Exception

A batch updates `Order 10`, then tries deleting nonexistent `ID=999`.

**Requirement:** under all-or-nothing API semantics, what state must remain after the error? Write a test.

**Hint:** version and all views match pre-batch state.

### Exercise 9 — Overflow

`totalPaidCents=3700`; add a `PAID` order with `amount=Long.MAX_VALUE`.

**Requirement:** what must happen under an exact arithmetic contract? Why forbid wrapping?

**Hint:** `ArithmeticException` and zero commit.

### Exercise 10 — No-Op Version

`applyBatch(expectedVersion=1, List.of())`.

**Requirement:** does version increment in the example? If another system chooses to increment, where must that be documented?

**Hint:** demo keeps version 1; differing policies require explicit contracts and tests.

### Exercise 11 — Old Snapshot

A reader holds `View(version=0)` while a writer commits version 1.

**Requirement:** may the reader ever observe version 0 changing? Which test catches mutable aliases?

**Hint:** no; re-assert version 0 against expected values after subsequent commits.

### Exercise 12 — Two Writers Competing via CAS

A and B both read version 7 and build differing candidates; A wins CAS.

**Requirement:** what must B do when `expectedVersion=7` is a command precondition?

**Hint:** report conflict; auto-retry only if permitted by contract.

### Exercise 13 — Old Contribution

A `PAID` order changes `amount=1000` to `1200`. An incremental updater naively adds `1200`.

**Requirement:** how big is the error? Write the exact delta and propose a test.

**Hint:** should rise by `200`, not `1200`; subtract old then add new.

### Exercise 14 — Customer ID Transfer

A `PAID` order moves from customer A to B with unchanged amount.

**Requirement:** global total stays unchanged, so how must `paidByCustomer` update?

**Hint:** subtract count/amount from A, add to B; identity-based tests.

### Exercise 15 — Deletes and Tombstones

`Delete(version=9)` arrives before `Update(version=8)`.

**Requirement:** how do you prevent resurrecting the record when v8 arrives late?

**Hint:** per-entity version/tombstone tracking and replay policies.

### Exercise 16 — Duplicate Delivery

`OrderPaid(E7, amount=1200)` arrives twice.

**Requirement:** if a projection executes `total += amount` blindly, how does the total drift? Design a dedup checkpoint.

**Hint:** `+2400` instead of `+1200`; dedup markers and state updates must commit atomically.

### Exercise 17 — Rebuild With CDC

Source snapshot is taken at offset 1000 while events 1001..1500 arrive during the view build.

**Requirement:** design cutover without dropping or duplicating events.

**Hint:** baseline snapshot + catch-up log + verified watermark + atomic activation.

### Exercise 18 — TTL and Read-After-Write

Payment status caches for 60s; a client pays and immediately queries, receiving `OPEN`.

**Requirement:** analyze the contract violation and propose routing/query fixes.

**Hint:** authoritative read, version routing, or cache invalidation supporting read-after-write.

### Exercise 19 — Stale-Fill Race

Reader misses cache, writer commits and invalidates, reader finishes fetching stale data and writes it into cache.

**Requirement:** draw the timeline and propose at least two fixes.

**Hint:** versioned cache entries, conditional populate/leases, or invalidation generations.

### Exercise 20 — Cache Keys and Tenants

A cache key contains only `orderId`, yet two tenants share overlapping local IDs with distinct data.

**Requirement:** analyze the security bug and design a proper cache key.

**Hint:** include tenant/authorization scope, policy/schema versions, and query context.

### Exercise 21 — ECS Swap-Remove

Given `denseIds=[A,B,C,D]`, `posX=[1,2,3,4]`, `velX=[5,6,7,8]`, delete B by swapping D.

**Requirement:** write the correct updated arrays/index and point out the bug if only `posX` updates.

**Hint:** `[A,D,C]`, `[1,4,3]`, `[5,8,7]`; `D→slot 1`.

### Exercise 22 — Multi-Source Snapshots

A report pulls `orders` version 100, `refunds` version 98, and `currencyPolicy` version 96.

**Requirement:** can this be called one transactional snapshot? What contract is needed?

**Hint:** common watermarks, temporal consistency / declared lag, or reconciliation.

### Exercise 23 — Deciding Whether to Materialize

A 100-row table is queried once per minute yet updated 100 times per second.

**Requirement:** explain why recomputing on read beats maintaining an eager materialized view.

**Hint:** update and recovery overhead far exceeds scanning 100 rows once a minute.

### Exercise 24 — Example Cost Calculation

500 queries/s, 10 updates/s; scan costs 12 ms, materialized lookup 0.2 ms, full rebuild 20 ms/update.

**Requirement:** calculate cumulative cost using `26.2`; explain why that is not p99 latency.

**Hint:** `6000 ms` vs. `300 ms` cumulative work/s; concurrency and contention are not modeled.

### Exercise 25 — Higher Write Throughput

Updates rise from 10/s to 1,000/s with 20 ms full rebuilds.

**Requirement:** compute cumulative rebuild work/s alone and name three alternatives.

**Hint:** `20,000 ms/s`; incremental updates, batching, persistent structures/chunking, or async projections if contracted.

### Exercise 26 — Multi-Currency Totals

An aggregate sums 100 USD cents and 100 EUR cents into 200 "cents."

**Requirement:** identify the missing contract and design proper canonical grouping.

**Hint:** group by currency or apply versioned/timestamped FX conversion—never add directly.

### Exercise 27 — Testing Reconciliation

A job checks 0 records due to a config bug, leaving the mismatch metric at 0.

**Requirement:** why is a green dashboard wrong, and which metrics/gates must be added?

**Hint:** checked count, last success timestamp, coverage, and source/projected versions.

### Exercise 28 — Transactional DB Triggers

A trigger updates paid summary on `UPDATE orders`, yet a bulk migration imports data bypassing triggers.

**Requirement:** where will the system diverge? What tests/backfills are required?

**Hint:** source rows are right while materialized totals are wrong; rebuild/reconcile and audit all write paths.

### Exercise 29 — Designing a Search Read Model

Search pages tolerate 30s staleness; checkout purchase checks must never be stale.

**Requirement:** design query routing, watermarks, and metrics.

**Hint:** eventual search vs. transactional authoritative stock reservations; measure lag and expose when appropriate.

### Exercise 30 — Pruning Redundant Derived Views

A service maintains 7 custom caches and 3 indexes, 2 of which have zero remaining consumers.

**Requirement:** propose a safe removal sequence, tests, and rollback.

**Hint:** inventory consumers, shadow compare, feature-flag off writers/readers, monitor SLOs, delete once verified.

## 32. Checklist for Reviewing Multiple Derived Views

### 32.1. Canonical State and Contracts

- [ ] Source of truth, owner, and authoritative write path defined.
- [ ] Every derived view has a clear formula/semantics from canonical source.
- [ ] Version/snapshot or consistency window specified.
- [ ] ID, customer/tenant, currency, rounding, and null/duplicate policies explicit.
- [ ] No two mutable fields serve as competing "sources of truth" for one fact.
- [ ] Read paths classified as strict vs. eventual consistency.
- [ ] Authorization never relies on stale/incomplete projections against contract.

### 32.2. Updates and Publication

- [ ] All creates, updates, deletes, and transitions verified.
- [ ] Incremental deltas subtract old contributions before adding new ones.
- [ ] Validation/overflow/commit errors leave zero partial updates.
- [ ] Scoped atomic publication, DB transactions, or owner barriers enforced.
- [ ] Readers can fetch **a single snapshot** when reading multiple views together.
- [ ] Collections and values leak zero mutable aliases post-publication.
- [ ] Optimistic concurrency checks expected versions at commit.
- [ ] Empty/no-op batches, retries, and conflict semantics defined.
- [ ] Never mistake per-Map thread safety for compound transactions.
- [ ] Never use separate `volatile` fields for co-read versioned views.

### 32.3. Async Caches, CDC, and Read Models

- [ ] Every event carries identity/sequence for dedup and ordering.
- [ ] Checkpoints and effect application share an atomic/idempotent boundary.
- [ ] Tombstones/deletes and replay/backfill policies defined.
- [ ] Source offsets and applied offsets/watermarks monitored.
- [ ] Cache keys include tenant, policy, query, and schema context.
- [ ] Cache invalidation prevents stale-fill races where contracted.
- [ ] TTL / stale-while-revalidate used strictly within freshness budgets.
- [ ] Rebuilds never drop events arriving mid-build.
- [ ] Recovery plans exist when projectors stall or schemas change.

### 32.4. Testing, Cost, and Operations

- [ ] Independent golden fixtures verify before/after states.
- [ ] Tests check per ID, field, count, and group totals—not just global sums.
- [ ] Failure tests cover overflow, duplicates, missing deletes, and conflicts.
- [ ] Concurrency tests and snapshot-lifetime tests included.
- [ ] ECS mapping, generation, and chunk/SIMD tail tests included if used.
- [ ] Reconciliation tracks checked count/coverage, not just `mismatch=0`.
- [ ] Monitored lag, errors, backlog, rebuild duration, and stale reads.
- [ ] Measured CPU, GC, peak memory, update latency, and query p95/p99.
- [ ] Compared on-demand, rebuild, incremental, and async on real workloads.
- [ ] Canary, recovery, rollback, and PII-redacted logging in place.
- [ ] Unused derived views safely retired.

## 33. Glossary

| Term | Explanation |
|---|---|
| **Source of truth / canonical state** | Contractually authoritative state |
| **Derived view / projection** | Representation computed from the canonical source |
| **Secondary index** | Structure for fast lookup by key/attribute |
| **Materialized view** | Precomputed stored query result |
| **Cache** | Temporary copy serving fast repeated reads |
| **Reconciliation** | Comparing projections against canonical data |
| **Rebuild / backfill** | Reconstructing derived data from source/history |
| **CDC** | Change Data Capture; streaming committed changes |
| **Outbox** | Storing event intent alongside business state in one transaction |
| **Watermark / offset** | Progress position along a log/source |
| **Idempotency** | Repeating a command/event causes no extra effects beyond contract |
| **Atomic publication** | Exposing a complete state transition at one point |
| **CAS** | Compare-and-set against a previously read reference/version |
| **Snapshot isolation** | Reading a consistent snapshot within engine/protocol scope |
| **Read-your-writes** | A client observes its own committed writes per contract |
| **Eventual consistency** | Replicas may lag yet converge under assumptions/contracts |
| **Tombstone** | Deletion marker preventing resurrection during replay |
| **TTL** | Intended lifetime limit of a cache entry |
| **Cache stampede** | Many readers missing simultaneously and overloading rebuilds |
| **Ownership** | Rules governing who may mutate or retain a data region |
| **Immutable snapshot** | A version whose contents never change after publication |
| **SoA / AoS** | Column-separate vs. record-grouped memory layouts |
| **ECS** | Entity–Component–System; entities, components, and systems |
| **Swap-remove** | Deletion by moving the last element into the freed slot |
| **Write amplification** | Physical bytes/operations written exceeding logical writes |
| **Golden fixture** | Small, independently verified inputs and expected outputs |

## 34. Takeaways

- **Never keep two unowned sources of truth**: designate canonical state and define each derived view as a versioned function of it.
- **Fast reads alone are not enough**: specify who updates views on creates, deletes, retries, rollbacks, reorderings, and overflows.
- **Thread-safe individual Maps do not form a multi-Map transaction**; separate `volatile` fields do not form a shared snapshot.
- **One `AtomicReference` to an immutable `State`** cleanly models consistent multi-view reads inside one JVM; it does not replace DB transactions or distributed consistency.
- **Compute and validate before committing** prevents half-updates on errors; expected versions and CAS prevent lost updates within protocol scope.
- **Track both old and new contributions** in incremental updates rather than merely adding new values to summaries.
- **Staleness can be valid when contracted**, provided watermarks/lags/versions are explicit and lagging replicas never serve critical transactions.
- **CDC/outbox can redeliver events**, requiring idempotency, ordering, tombstones, and atomic/replay-safe checkpoints.
- **Cache invalidation has races**; TTL or cache-aside alone never guarantees read-after-write.
- **SoA/ECS add identity constraints**: columns, slot mappings, generations, and structural edits must synchronize at barriers.
- **Golden tests and reconciliation are mandatory**: verify per ID, per group, states/versions, and errors—not just global checksums or totals.
- **Measure total cost**, including rebuilds, incremental maintenance, memory/GC, write latency, lag, recovery, and operations—not query time alone.
- **Fewer derived views are often more reliable** when workloads tolerate recomputation or existing database indexes suffice.

In Data-Oriented Programming, data forms a trustworthy foundation only when **views derived from it never contradict one another on identity, values, or versions**. Separating processing into explicit functions and optimizing layouts with SoA, ECS, batching, or SIMD are valuable, yet cannot replace **consistent update, publication, verification, and rebuild mechanisms**. Keep one clear source of truth, match consistency levels to each use case, and treat every new index, cache, or summary as **an ongoing commitment across the entire data lifecycle**.
