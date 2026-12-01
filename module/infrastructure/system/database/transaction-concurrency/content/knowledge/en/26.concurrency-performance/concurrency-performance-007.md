# Splitting Contention Points and Trade-Offs for Business Invariants

When multiple transactions update the same row, key, or resource, the database must coordinate them. If all requests write to the same spot, throughput can stall even with plenty of spare CPU and application nodes. One way to scale capacity is splitting a **contention point** into multiple smaller points so transactions wait on each other less often.

However, splitting data can make a business invariant harder to enforce. For instance, replacing one inventory counter with 16 counters lets writers update in parallel, yet answering "can total inventory ever go negative?" now spans multiple rows. If code merely reads the total and then updates an arbitrary bucket, two transactions can still make decisions from a stale total.

Good design therefore answers two questions together: **which write point is causing contention, and across what data scope must the business rule hold?** This lesson covers techniques for splitting write points, invariant-preserving patterns such as quota/escrow and guard rows, and the trade-offs across consistency, latency, complexity, and recoverability.

## 1. What Is a Contention Point?

A contention point is a resource that multiple transactions must access in a way that cannot execute fully concurrently. That resource may be:

- A row updated by many requests, such as `inventory.quantity` or `account.balance`.
- A unique key in an index, such as the same email or order code.
- A summary row acting as a guard for a multi-row invariant.
- A page or index page touched by many writes.
- A partition, shard, sequence, or ID allocator.
- A queue row or job status claimed by many workers.

For example, a product with 10,000 requests incrementing its view counter:

```sql
UPDATE product_stats
SET view_count = view_count + 1
WHERE product_id = 42;
```

Addition in SQL is atomic on the updated row, yet every request for product 42 contends on the same row. The database must serialize conflicting updates on that row. Under heavy write rates, lock waits and log flushes can become bottlenecks.

A hotspot is not necessarily a design bug. If that row represents an account where every debit/credit must be serialized to uphold the balance invariant, contention may be a necessary cost. The goal is not eliminating all locks, but reducing contention where data can be split while preserving business rules.

## 2. Identifying Hotspots Before Splitting

Do not see a heavily updated row and immediately split it into multiple rows. First verify the true bottleneck.

Common signals include:

- High lock wait times or many transactions waiting on the same resource.
- Throughput failing to scale despite adding workers or application instances.
- A few keys/business keys absorbing most writes (hot key/skew).
- Short transactions accompanied by large lock wait times.
- Non-saturated CPU alongside high write latency.
- An index, sequence, or counter touched on almost every request.
- Queue consumers gaining no throughput when adding workers because all claim the same row.

Distinguish lock contention from other bottlenecks such as I/O, log flush, CPU, network, connection pools, or single-writer engine limits. Splitting rows helps little if the real cause is transactions holding locks during HTTP calls or user waits.

### Measuring by Key and Operation Type

A useful dashboard can track:

| Group | Metrics |
| --- | --- |
| Throughput | Write transactions/statements per second, updated rows |
| Latency | p50/p95/p99 of writes and lock wait duration |
| Skew | Share of requests hitting top keys, request distribution by tenant/product/account |
| Locks | Wait counts, wait duration, deadlocks, timeouts, and lock escalation |
| Transactions | Transaction duration, statement count, locked row count |
| Storage | Log write latency, IOPS, page/index contention, and checkpoint pressure |

Sample by business key or partition when the DBMS supports it. Table-wide averages can hide a hot key: 99% of products receive almost no writes while one single product takes 70% of traffic.

## 3. Business Invariants Bound How Far You Can Split

Before picking a technique, express the invariant as a testable condition.

Examples:

- A product's inventory cannot go negative: `quantity >= 0`.
- Total room reservations never exceed capacity: `SUM(reservation) <= capacity`.
- Account balance cannot go negative: `balance >= 0`.
- A coupon code can be redeemed at most 100 times: `used_count <= 100`.
- An email belongs to at most one account: `UNIQUE(email)`.
- Total allocated budget never exceeds approved budget.

Invariant scope may be:

1. **Single row:** enforceable via CHECK constraints and conditional UPDATEs.
2. **Single business key:** enforceable via PRIMARY KEY/UNIQUE or a uniqueness registry.
3. **Group of rows with a shared guard:** lock a representative row or update a summary counter.
4. **Multiple partitions/shards:** requires pre-allocated quotas, distributed transactions, a coordination service, or relaxing to weaker consistency.
5. **System-wide:** requires a global mechanism, or redefining business rules so the invariant decomposes into local bounds.

A splitting technique is safe only if it preserves the invariant. If you cannot prove that preservation, higher throughput trades off for business bugs like overselling inventory, overbooking capacity, over-redeeming coupons, or overspending budgets.

## 4. Baseline Example: A Single Hot Inventory Row

Suppose product 42 starts with 100 units in stock:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    version    BIGINT NOT NULL DEFAULT 0
);
```

Each order tries to claim one unit:

```sql
UPDATE inventory
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 42
  AND quantity >= 1;
```

Check affected rows: exactly one row means one unit was reserved; zero rows means out of stock or missing product. The statement is atomic, and `CHECK` acts as an extra safeguard.

The advantage of a single summary row is a simple invariant that is easy to reason about and audit. The drawback is that every request for product 42 updates the same row. Under extreme write load, that row becomes a hotspot.

Never drop the `quantity >= 1` predicate and pre-read quantity with SELECT. Two transactions can both read 1 and both subtract; without the conditional UPDATE or proper locking, the limit can be breached.

## 5. Partitioning by Business Key

The simplest technique partitions data by a key where transactions typically touch only one value.

For instance, instead of a system-wide counter:

```text
global_counter
```

store counters per tenant:

```text
tenant_counter(tenant_id, count)
```

Each tenant has its own row. Tenant A's requests never touch tenant B's row. When invariants only cap each tenant individually, this is a natural split that preserves local enforcement.

Example:

```sql
CREATE TABLE tenant_usage (
    tenant_id BIGINT PRIMARY KEY,
    used_bytes BIGINT NOT NULL DEFAULT 0,
    quota_bytes BIGINT NOT NULL,
    CHECK (used_bytes >= 0 AND used_bytes <= quota_bytes)
);

UPDATE tenant_usage
SET used_bytes = used_bytes + :delta
WHERE tenant_id = :tenant_id
  AND used_bytes + :delta <= quota_bytes;
```

Different tenants update different rows. However, if a system-wide quota exists alongside per-tenant quotas, the global invariant still needs enforcement elsewhere.

### Choosing a Partition Key

A good partition key should:

- Distribute workload reasonably evenly.
- Align closely with business invariant scope.
- Appear in critical queries and write paths.
- Rarely change after creation.
- Avoid creating an oversized hot partition from one giant tenant/product.

Choosing `tenant_id` works well when traffic spreads evenly across tenants, yet one huge tenant can still become a hot partition. Hashing IDs spreads storage more evenly, though per-tenant queries or aggregates may have to fan out across partitions.

## 6. Sharding or Hash Partitioning: More Write Points, Higher Aggregation Cost

Sharding splits data across multiple storage regions or nodes. Hash partitioning spreads keys more uniformly:

```text
shard = hash(product_id) mod N
```

Different products can be written on different shards, increasing parallelism when load is balanced and transactions stay within one shard.

However, sharding does not automatically split a single hot key. If 80% of requests update `product_id = 42`, hashing ID 42 still sends all those requests to the same shard. To split that hot key itself, add a bucket/subkey, such as:

```text
shard = hash(product_id, bucket_id) mod N
```

Adding buckets alters data scope and typically makes aggregation or limit enforcement harder.

### Trade-Offs of Sharding

| Benefit | Cost |
| --- | --- |
| Higher parallel write capacity across shards | Aggregate queries must fan out or read pre-aggregated data |
| Lower lock contention across distinct keys | Cross-shard transactions need coordination or distributed transactions |
| Capacity scales across nodes | Rebalancing, routing, migrations, and operations grow more complex |
| Workload isolation by tenant/key | A hot tenant/key can still overload one shard |
| Less pressure on a single index/node | Global unique constraints are hard to enforce across shards |

Sharding shines when transactions and invariants reside within a single shard. If every operation still hits a global counter or global uniqueness check, contention simply moves to that coordination service.

## 7. Bucketed Counters: Splitting One Counter into Multiple Rows

For statistical counters, you can split a single counter into multiple buckets:

```sql
CREATE TABLE product_view_counter (
    product_id BIGINT NOT NULL,
    bucket_id  INTEGER NOT NULL,
    view_count BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (product_id, bucket_id),
    CHECK (view_count >= 0)
);
```

The application selects a bucket by request, thread hash, or random choice:

```sql
UPDATE product_view_counter
SET view_count = view_count + 1
WHERE product_id = :product_id
  AND bucket_id = :bucket_id;
```

Instead of every request updating one row, updates spread across N rows. Total views are:

```sql
SELECT COALESCE(SUM(view_count), 0)
FROM product_view_counter
WHERE product_id = :product_id;
```

### When Bucketed Counters Fit

This works well for additive metrics where summing on read is acceptable, such as:

- Product view counts.
- Click counts.
- Processed event counts.
- Telemetry or metric counters.
- Invocation counters not used to enforce strict caps.

It cuts write contention when buckets receive balanced traffic. Reading the total scans multiple rows or relies on a periodically refreshed rollup. If N is too large, aggregation queries also consume noticeable CPU/I/O.

### Why Bucketed Counters Do Not Automatically Protect Quotas

Suppose a coupon has 5 uses left and is split across 5 buckets, each incrementing independently. If every bucket thinks uses remain, the sum can exceed 5. A per-bucket CHECK like `used_count <= 5` caps each row individually—it does not cap the sum across all 5 rows.

A bucketed counter only distributes writes; it does not enforce a global sum invariant. When a counter participates in deciding "how much allowance remains?", you need quota allocation or another coordination mechanism.

## 8. Escrow/Quota Allocation: Splitting Usage Rights Rather Than Just Counters

Escrow pre-allocates shares of a resource's usage rights across multiple buckets/partitions. Each partition executes operations within its assigned quota without consulting a global counter on every request.

Suppose total inventory is 100. The system allocates selling rights:

| Bucket | Allocated Quota |
| --- | ---: |
| A | 25 |
| B | 25 |
| C | 25 |
| D | 25 |
| **Total** | **100** |

Each bucket sells within its own quota. The invariant holds because:

```text
quota_A + quota_B + quota_C + quota_D <= 100
sold_i <= quota_i  for every bucket i
```

Since total quota does not exceed 100 and no bucket sells past its quota, total sales cannot exceed 100:

```text
SUM(sold_i) <= SUM(quota_i) <= 100
```

This turns a global invariant into independent local bounds that can be checked locally.

### Allocating and Consuming Quotas

A simple schema:

```sql
CREATE TABLE inventory_quota (
    product_id BIGINT NOT NULL,
    bucket_id  INTEGER NOT NULL,
    quota      INTEGER NOT NULL,
    sold       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (product_id, bucket_id),
    CHECK (quota >= 0),
    CHECK (sold >= 0 AND sold <= quota)
);
```

Each sale updates only the routed bucket:

```sql
UPDATE inventory_quota
SET sold = sold + :requested
WHERE product_id = :product_id
  AND bucket_id = :bucket_id
  AND sold + :requested <= quota;
```

If one row updates, the bucket had sufficient quota. Otherwise, that bucket is exhausted; the system can try another bucket or request reallocation.

### Transferring Quota Between Buckets

If bucket A runs out while B has spare capacity, quota can move from B to A without increasing the total:

```text
BEGIN
  lock quota B and A in a consistent lock order
  verify quota_B - sold_B >= transfer_amount
  quota_B = quota_B - transfer_amount
  quota_A = quota_A + transfer_amount
COMMIT
```

Both updates must share the same transaction. If quotas sit on separate shards, you need a distributed transaction or a stateful, idempotent transfer workflow so network failures never create or lose quota.

### Escrow Advantages and Costs

- **Advantages:** everyday requests write to only one bucket; total invariant holds via the sum of allocated quotas.
- **Costs:** quota can get stranded in low-traffic buckets while hot buckets deplete, requiring quota transfers.
- **Latency:** normal operations are fast, whereas rebalancing requires coordination.
- **Complexity:** must handle crashes mid-transfer, retries, unreachable buckets, and quota reconciliation.

Escrow fits resources divisible into finite usage rights where pre-allocation is acceptable—such as inventory, coupons, credit limits, or booking slots. It does not fit indivisible units or cases requiring instantaneous global decisions per unit.

## 9. Guard Rows: Keeping an Intentional Coordination Point

Splitting write points is not always wise. If a multi-row invariant must be verified immediately against the total, a guard row can be the simplest and safest option.

For example, each room has a `room_capacity` row. Every booking transaction updates that row before inserting a reservation. The guard row serializes bookings for the same room while distinct rooms still proceed in parallel.

```sql
UPDATE room_capacity
SET reserved_count = reserved_count + :guests
WHERE room_id = :room_id
  AND reserved_count + :guests <= capacity;
```

If a single guard row covers the entire system, all tenants contend on that row. Decompose guards to the smallest invariant scope possible: per account, room, warehouse, tenant, or campaign. Independent groups then never wait on one another.

A guard row is an intentional contention point. It is often worth keeping when invariants require immediate decisions and quota splitting costs more complexity than current lock overhead.

## 10. Shard by Invariant Scope, Not Only Data Distribution

A good partition key does more than balance bytes; it keeps invariant enforcement local within a single partition.

For example, a room-booking system can partition by `room_id`. All reservations and capacity state for a room live in the same partition. Booking transactions coordinate within that partition alone; Room 1 and Room 2 never share a guard.

Conversely, partitioning by `reservation_id` scatters a single room's reservations across shards. Checking total capacity then requires querying multiple shards or keeping a global counter. Partitioning by reservation ID might balance storage yet complicates room-level invariants.

Choose a partition key based on:

1. The entity over which business invariants apply.
2. Operations that typically share a transaction.
3. Traffic distribution across those entities.
4. Risk of a single entity becoming a hot key.
5. Cross-partition query and reporting needs.

If one entity grows too hot, combine entity-level partitioning with buckets/escrow inside that entity.

## 11. Per-Key Serial Queues or Actors: Serializing Within One Key

Another way to curb lock contention routes commands mutating the same business key into a serial queue, while distinct keys run concurrently.

Example:

```text
Queue account-100:  debit -> credit -> fee -> adjustment
Queue account-200:  credit -> debit -> refund
Queue account-300:  debit -> fee
```

Each account has an actor/worker processing its commands sequentially, while separate accounts run in parallel. This fits aggregates with local invariants, such as order state machines or per-account balances.

### Caveats

- Queues must be durable or recoverable if a worker crashes.
- Commands need unique IDs for deduplication on broker redelivery.
- If one transaction modifies two accounts, coordinate both keys; you cannot simply enqueue to two queues and assume atomicity.
- Message ordering within a partition/queue must match business ordering rules.
- A single hot key still has a single serial execution lane; queues do not parallelize work on the same key.

Per-key serial queues shift coordination from database locks to command scheduling. They help enforce ordering and absorb bursts, provided delivery, retries, idempotency, and multi-key commands are carefully designed.

## 12. Unique Constraints and Invariants Under Sharding

A database unique constraint typically enforces uniqueness only within the index/database it manages. When data is split across independent shards, two shards can accept the same value unless a global registry coordinates them.

For example, email must be unique:

```text
Shard A: INSERT email = user@example.com -> succeeds
Shard B: INSERT email = user@example.com -> succeeds
```

Without a shared unique index across shards, the invariant is broken.

Common solutions:

- **Route by unique key:** hash the normalized email so all records for the same email always land on the same shard.
- **Global uniqueness registry:** a central table or service claims key ownership before writing the entity.
- **Distributed transaction:** write registry and entity atomically if infrastructure supports appropriate XA/2PC.
- **Reservation/claim protocol:** create stateful claims with leases and idempotency, handling recovery when a step fails.
- **Global identifiers:** UUID/ULID reduces collision risk, yet cannot replace unique constraints for user-chosen emails, usernames, or business codes.

Random UUIDs practically never collide, yet prove nothing about uniqueness of user-supplied emails, usernames, or business codes.

## 13. Migrating Safely from One Counter to Multiple Buckets

Suppose initial inventory is 100. You can transition in stages:

### Stage 1: One Authoritative Row

All sales update one `inventory` row. This is the simplest model, easy to audit and verify.

### Stage 2: Measure Hotspots

Identify which products show high contention, lock wait times, and request skew. Target only hot products for splitting experiments.

### Stage 3: Allocate Quotas

Create buckets and allocate quotas whose sum does not exceed actual stock—for example, 4 buckets of 25 each.

### Stage 4: Shift Write Traffic

Route each request to a bucket and sell only within its quota. Record the sale/ledger entry and increment `sold` inside the same local transaction.

### Stage 5: Controlled Quota Transfers

When a bucket depletes, transfer quota from a bucket with surplus using a locked/coordinated transaction. Record a unique transfer ID so retries never transfer quota twice.

### Stage 6: Reconcile

Periodically verify:

```text
SUM(quota) <= authoritative_stock
SUM(sold) = total recorded sales quantity
SUM(quota - sold) = remaining sellable allowance
```

For returns, cancellations, or inventory adjustments, define quota-return rules explicitly. Do not blindly add quota back on refund if the order has not truly been canceled or items are not restockable.

## 14. Global Invariants and Coordination Cost

A global invariant can force coordination across partitions. Examples include "total withdrawals across all accounts never exceed a 1 billion budget" or "at most 1,000 vouchers issued across the whole campaign." If each partition checks only a local snapshot, the global total can overshoot the cap.

Options include:

1. **Keep one global coordinator:** easy to prove correct, though potentially a bottleneck.
2. **Quota/escrow allocation:** removes per-request coordination; requires quota transfers and reconciliation.
3. **Distributed transactions:** preserves cross-resource atomicity; adds latency and recovery complexity.
4. **Eventual consistency + reconciliation:** tolerates temporary drift; valid only when business allows and can compensate.
5. **Change the business model:** split limits by tenant/region/partition where business permits instead of demanding an instantaneous global cap.

No technique eliminates coordination completely while guaranteeing every instantaneous global invariant under arbitrary distributed failures. If a decision needs an exact global total at commit time, the system needs a matching synchronization mechanism.

## 15. Eventual Consistency and Reconciliation

Some data can update asynchronously—such as view counts, analytics, or dashboard totals. Here, lagging aggregate counts by a few seconds is often acceptable.

However, distinguish:

- **Observation-only metrics:** totals can lag without affecting business authorization.
- **Decision-making counters:** stale totals can cause quota overruns or overselling.

When adopting eventual consistency, specify:

- Maximum acceptable lag.
- Where authoritative data lives.
- How events are deduplicated.
- How out-of-order events are handled.
- How consumers recover after downtime.
- How reconciliation detects and repairs discrepancies.
- Whether temporary limit overruns are permitted.

Reconciliation does not replace concurrency control when overruns cause irreversible harm. Post-hoc detection cannot un-use a redeemed ticket, un-disburse credit, or revoke a confirmed customer booking.

## 16. Choosing Techniques by Data Type

| Data / Rule Type | Common Fit | Why |
| --- | --- | --- |
| Views, clicks, telemetry | Bucketed counters, queue/stream aggregation | Additive and tolerates lagged totals |
| Finite inventory | Guard row, atomic conditional update, or escrow quota | Must never sell past available stock |
| Room booking capacity | Per-room guard or bounded bucket quotas | Invariant scopes to one room; parallelizes by room |
| Account balance | Per-account aggregate/guard, per-key serialization | Every balance change must serialize per account |
| Campaign-wide coupon cap | Partitioned escrow quotas or global coordinator | Total redemptions must obey global cap |
| Unique username/email | Unique index/registry and routing by unique key | Requires a single authoritative uniqueness check |
| Order state | Partition/actor by order ID | State transitions for one order require strict ordering |
| Organization-wide budget | Departmental quotas or global coordination | Must preserve total spending ceiling |

## 17. Trade-Offs Across Throughput, Latency, and Correctness

Splitting write points usually raises throughput while complicating aggregation and coordination.

| Design | Write Throughput | Write Latency | Invariant Accuracy | Operational Complexity |
| --- | --- | --- | --- | --- |
| Single authoritative row | Lower on hot keys | Can climb due to lock waits | Easy to guarantee via atomic update/constraints | Low |
| Multi-bucket counter | Higher for additive updates | Lower if traffic distributes evenly | Does not auto-enforce global sum limits | Medium |
| Per-aggregate guard | High across aggregates; serial per aggregate | Waits within the same aggregate | High if all write paths use the guard | Low to medium |
| Escrow/quota | High within local quota | Low while quota lasts; higher on rebalance | Preserves global sum if quota invariants hold | High |
| Per-key queue/actor | High across keys; serial per key | Can grow with queue backlog | High if all commands pass through the owner | Medium to high |
| Eventual consistency | High for ingestion | Fast writes, lagged totals | Can temporarily overshoot without quotas | High |
| Distributed transaction | Limited by coordination and network | Usually higher | Cross-resource atomicity when configured properly | High |

These ratings reflect general tendencies, not absolute benchmarks. Real outcomes depend on the database, indexes, isolation level, network, batch size, and key distribution.

## 18. Design and Rollout Workflow

1. **Write the invariant:** express the rule formally and state when it must hold.
2. **Identify scope:** single row, aggregate, tenant, partition, or system-wide.
3. **Measure hotspots:** find keys, indexes, or resources with heavy lock waits and skew.
4. **Isolate causes:** confirm the bottleneck is contention rather than I/O, log flushes, or long transactions.
5. **Choose the minimal split:** partition by business key first; bucketize an individual hot key only when needed.
6. **Pick protection mechanisms:** constraints, conditional updates, guards, versioning, escrow, or serializable/distributed coordination.
7. **Prove the invariant:** write inequalities or reasoning showing no valid transactions can breach the cap.
8. **Design retry/idempotency:** handle deadlocks, timeouts, duplicate messages, and failures mid-transfer.
9. **Roll out reversibly:** start with a subset of keys/tenants and compare metrics before/after.
10. **Reconcile:** verify buckets, quotas, ledgers, and authoritative sources match.
11. **Monitor:** track lock waits, bucket skew, quota exhaustion, reallocation latency, duplicates, and invariant violations.

## 19. Concurrency Testing for Split Designs

Tests must run genuinely concurrent connections or workers. A sequential loop cannot prove contention was distributed or invariants hold under race conditions.

### Testing Bucketed Counters

1. Initialize N buckets for a product.
2. Send concurrent increment requests routed via the chosen algorithm.
3. Confirm load distributes reasonably across buckets.
4. Read SUM and compare against confirmed requests.
5. Verify retrying the same event ID never increments twice.

### Testing Escrow Quotas

1. Allocate total quota equal to authoritative stock.
2. Send concurrent sales across all buckets.
3. Intentionally deplete one bucket while others still have surplus.
4. Run quota transfers concurrently with incoming sales.
5. Inject failures before/after commit during transfers and retry with the same transfer ID.
6. Assert `SUM(quota) <= stock` and `sold_i <= quota_i` always hold.
7. Assert total sales never exceed stock.

### Testing Guard Rows

1. Send concurrent bookings for the same room.
2. Send requests across different rooms.
3. Confirm same-room requests serialize while different rooms proceed concurrently.
4. Add a negative test path that intentionally bypasses the guard in test mode to prove tests catch invariant breaches.

### Testing Partitions and Unique Keys

1. Submit the same email to two routing nodes concurrently.
2. Confirm both reach the same registry/shard or global uniqueness coordinator.
3. Inject failures between key claiming and entity persistence.
4. Retry with the same key and confirm zero duplicates or unrecoverable orphaned claims.

### Testing Workload Skew

Run both uniform workloads and heavily skewed workloads where one hot key takes most traffic. Compare throughput, p95/p99 latency, lock waits, queue backlog, and bucket distribution. A design that flies under uniform keys can still stall when one hot key receives 80% of traffic.

## 20. Common Mistakes

- **Splitting a counter and assuming invariants stay intact:** `SUM(buckets)` has no atomicity if writers update independently.
- **Using random buckets without measuring skew:** random hashing can still leave hot buckets, especially with few buckets or skewed workloads.
- **Choosing a partition key misaligned with aggregates:** forces queries and invariants to fan out across shards.
- **Routing every request through one global coordinator:** data is sharded, yet a single contention hotspot remains at the coordinator.
- **Non-atomic quota transfers:** crashes can duplicate or lose quota.
- **Using eventual consistency for hard limits:** reconciliation detects breaches only after damage is done.
- **Relying on caches or analytics metrics for selling decisions:** data can be stale or updated asynchronously.
- **Retrying without idempotency:** the same request can increment counters, transfer quotas, or write ledger entries multiple times.
- **Ignoring hot tenants:** even hash partitioning by key count does not guarantee balanced traffic volume.
- **Benchmarking only throughput:** p99 latency, lock waits, reallocation overhead, and recoverability also define design quality.

## 21. Key Takeaways

- A contention point is a row, key, index, or resource that multiple transactions update in conflicting ways.
- Split only after measuring hot keys and verifying the real bottleneck.
- Business invariants govern how far data can be split; determine whether scope is row, aggregate, partition, or global.
- Partitioning by business key lets independent aggregates run in parallel while keeping invariants local.
- Bucketed counters boost additive metric throughput, yet summing buckets does not enforce global quotas automatically.
- Escrow/quota allocation pre-distributes usage rights so total quota never exceeds authoritative stock; each bucket spends only within its quota.
- Quota transfers need transactions/coordination, idempotent IDs, and reconciliation so allowances are neither duplicated nor lost.
- Guard rows keep an intentional coordination point; decompose guards by room, account, tenant, or aggregate to isolate independent groups.
- Sharding helps a hot key only if that key itself is split with buckets/subkeys; hashing the same ID still hits the same shard.
- Unique constraints typically apply only within one index/database; cross-shard uniqueness requires key routing, a registry, or global coordination.
- Per-key queues/actors serialize commands within one aggregate while running distinct keys in parallel; queues need durability, idempotency, and multi-key handling.
- Eventual consistency suits metrics and lag-tolerant data, not hard limits where overruns cause irreversible damage.
- Evaluate designs across throughput, p95/p99 latency, lock waits, quota exhaustion, reallocation, skew, and recoverability.
