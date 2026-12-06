# Choosing Direct Source Reads for High-Correctness Decisions

## 1. A Right Decision Cannot Rely Solely on a Fast Copy

In the **DATA_CACHING** module, caches lower latency and load on data sources. We learn how to design cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching using Caffeine, Redis, and Spring Cache for operational efficiency. Yet there are moments when **the correctness of a decision matters more than the speed of fetching a copy**.

For example, a product page may display "about 5 items left" from cache. When a customer actually orders 3 units, the system must not simply read that number 5 and mark the order successful. While the user browsed the page, other transactions may have reserved or purchased inventory. Order acceptance must be verified and executed through the **authoritative source** with proper concurrency controls.

**Direct source reads** here mean that at decision time, the application reads or verifies state through the component holding authority over that data, rather than trusting a potentially stale cache copy. The authoritative source may be a primary database, an owning domain service, a ledger system, or an API executing conditional operations. Not every service needs direct database access to another service's tables.

An even stronger point:

> **Reading the authoritative source is necessary but insufficient.** If two requests both read a valid state and write afterward, the decision can still go wrong. For business invariants, **checking and writing** must be coordinated via transactions, conditional updates, locks, or guaranteed synchronization.

This lesson in the **Data Consistency** chapter covers identifying decisions needing authoritative paths, separating them from fast cached read paths, and verifying outcomes under concurrency, network errors, or lagging read sources.

## 2. Distinguishing Display Reads from Decision Reads

One piece of data can serve **two distinct purposes**, leading to two different consistency levels.

| Data and operation | Read for display or hints | Read to make consequential decisions |
| --- | --- | --- |
| Product price | Show reference price on catalog page | Finalize amount to charge |
| Inventory | Show "in stock" or estimated shipping time | Hold stock, deduct inventory, or confirm order |
| Account balance | Show recent balance on dashboard per policy | Authorize withdrawals/transfers and post ledger entries |
| Access permissions | Show or hide admin button in UI | Authorize downloading sensitive docs, deleting data, or privileged actions |
| Promo code | Show potentially eligible promo code | Redeem code with usage caps, expiry, or rules |
| API quota | Display approximate remaining quota | Permit consuming quota against a hard cap |

**Using the same value in two ways does not always mean hitting two separate databases.** A service can use caches for repeated display views and go straight through an authoritative verification path at the decision step.

### Classifying by Consequence of Stale Data

| Level | Consequence if stale | Starting policy |
| --- | --- | --- |
| Low | Descriptions or labels briefly outdated | Cache-aside with suitable TTL and invalidation |
| Medium | Users see un-updated info and must retry | Cache for display; re-verify at execution step |
| High | Wrong money, overselling, permission bypass, broken invariants | Decide at authoritative source with concurrency controls |
| Very high | Financial loss, data loss, or safety impact | Strong verification, durable writes, error control, and reconciliation per business needs |

This is an initial decision framework, not a fixed legal classification or technical SLA. Teams must define **tolerable staleness**, consequences of wrong decisions, fallback behavior when sources are unavailable, and recovery mechanisms.

## 3. Why TTL, Eviction, and Invalidation Are Not Proof Enough

### TTL Controls Copy Age Since Load

Suppose a product is cached at 10:00:00 with a 60s TTL showing stock 5. At 10:00:10, another transaction places an order leaving stock at 2. Without instant invalidation, a request at 10:00:20 still legitimately receives 5 per TTL.

TTL **does not** prove "5 is current stock." If an old loader writes the value back after cache deletion, the stale copy's lifetime restarts from `SET`.

### Invalidation Is Not One Transaction with Source Commits

A common write flow is **commit authoritative source → delete cache**. Between commit and delete, the cache can serve stale data; furthermore, reads that fetched stale data before commit can **SET it back after deletion**. Delayed double delete reduces some cases, yet cannot guarantee every old loader finishes before the final delete.

### Eviction and Cache Misses Do Not Guarantee the Next Read Is Fresh Enough

A cache miss means only that no usable entry exists in the checked cache. If the app refills from a **lagging read replica**, an external service with its own copy, or an eventually consistent API, the newly loaded value can still trail the authoritative source.

### Caffeine and Redis Have Separate Consistency Boundaries

One instance's Caffeine L1 can differ from instance B's. Deleting Redis L2 does not clear all Caffeine L1s. Even though Redis is shared and single-key SET/DEL commands are atomic in Redis, **DB transactions and Redis commands do not automatically form an atomic cross-system transaction**.

Thus short TTLs, post-commit invalidation, versioned keys, and cache refreshes are great for **lowering stale probability**, yet decisions requiring accuracy right at commit time need stronger mechanisms.

## 4. Choosing the Right "Source" to Read Directly

The term **source of truth** makes people default to "the database." Across bounded contexts, the authoritative source is **the component owning decisions over that data and its invariants**, not necessarily a table the current app queries directly.

| Data | Possible authoritative source | Preferred path at decision time |
| --- | --- | --- |
| Available merchandise | Inventory service and datastore managing holds/deductions | Conditional **reserve/allocate** command at owning service |
| Spendable balance | Ledger or transactional account store | Atomic check-and-write debit/transfer command |
| Account permissions | IAM/authorization service or policy engine | Check current permissions matching revocation rules |
| Promo redemptions | Promotion service with redemption ledger | Redeem command enforcing limits and anti-replay |
| Rarely changing config | Configuration authority | Cacheable if stale consequences are accepted |

An API reading data from an owning service might still serve a lagging **read model** or the service's own cache. For strong decisions, API contracts must declare **consistency levels** and usually expose a conditional business command rather than only a snapshot GET.

### Reading Primary Does Not Solve Everything

Reading primary after commit generally avoids read-replica lag for primary-committed data, yet only within the consistency semantics offered by that DB and read path. A standalone primary read **does not guarantee** a later decision stays valid: another transaction can modify data between SELECT and UPDATE.

If decisions span multiple databases or services, verify whether invariants live in one place. Two APIs that are "both sources of truth" without a coordination protocol can return data true at different moments—insufficient for a combined decision.

## 5. Two-Path Model: Fast Reads and Authoritative Decisions

A sound design **separates UX-serving query paths from decision-making paths**:

~~~mermaid
flowchart TD
    U["Caller"] --> Q{"Access purpose"}
    Q -->|"Browse / search / recommend"| R["Query path"]
    R --> C["Caffeine L1 or Redis L2"]
    C -->|"Hit"| V["Display data; bounded staleness allowed"]
    C -->|"Miss"| DS["Data source / read model"]
    DS --> V
    Q -->|"Commit consequential action"| D["Decision / command path"]
    D --> A["Authoritative source"]
    A --> T["Verify invariants + conditional write / transaction"]
    T --> O["Accepted or rejected outcome"]
    T -.-> I["Invalidate / update cache"]
~~~

For example: a shopper sees "5 left" from Redis on the product page and clicks "Place Order." The order service invokes **InventoryService.reserve(sku, quantity, orderId)**. InventoryService checks available stock at the authoritative store and **holds items via a non-negative guarantee operation**. The reservation result—not the product page's cached count—decides whether the order is accepted.

This pattern lets you cache where it brings maximum value while keeping invariants in the owning system. Once reservation succeeds, the service emits changes so display copies refresh promptly; invalidation failures must never undo or corrupt the committed reservation at the source.

## 6. TOCTOU Risk: Reading Right Yet Still Deciding Wrong

**Time-of-check to time-of-use (TOCTOU)** is the race gap between checking a condition and acting on it. It occurs even when the initial read hits the primary database and returns a completely accurate value at that instant.

Suppose stock has **1 unit left**. Two requests A and B both want to buy 1:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant D as Authoritative source
    A->>D: SELECT available = 1
    D-->>A: 1
    B->>D: SELECT available = 1
    D-->>B: 1
    A->>D: Record purchase of 1
    B->>D: Record purchase of 1
    Note over A,B: Relying only on SELECT can let both orders wrongly succeed
~~~

Both SELECTs were accurate when read, yet deciding "sell 1" must exclude awarding the same inventory unit twice. **Direct source reads solve stale copies, while conditional writes or synchronized transactions solve the check–use race.**

### Conditional Updates Preserve Invariants

With an inventory table tracking available quantity, use a conditional UPDATE:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

The application checks **updated row count**. If 1, deduction succeeded; if 0, either no matching row exists or stock is insufficient. Distinguish the two causes if the API contract requires detailed errors.

In a transactional database guaranteeing proper row updates, two concurrent UPDATEs on the same row coordinate through DB locking/write rules; `available >= quantity` is evaluated under DB concurrency rules. This preserves the **non-negative inventory** invariant within that single authoritative store. It does not handle other business steps like payment, releasing holds, emitting events, or duplicate-retry prevention by itself.

Preconditions of this example include: valid positive input quantity; execution at the inventory-owning source; properly configured DB transactions; and all critical stock-deducting flows obeying this same invariant.

## 7. Ways to Build Atomic Decision Points

Depending on data and backend, choose techniques replacing "SELECT then trust":

| Technique | Mechanism | When appropriate | Watch out for |
| --- | --- | --- | --- |
| **Conditional UPDATE / DELETE / INSERT** | Combines check and write in one statement or transaction | Inventory, quotas, redemptions | Affected row counts, unique constraints, retry logic |
| **Pessimistic lock** | Locks row/resource in transaction during check and write | Multi-step workflows on same data requiring exclusion | Lock contention, deadlocks, timeouts, lock ordering |
| **Optimistic concurrency** | Writes conditioned on unchanged version | Moderate contention, retries acceptable | Handling conflicts and not reapplying decisions from old snapshots |
| **Unique constraint** | Database rejects duplicate writes by business key | One coupon redemption, one order ID, idempotency keys | Transaction rollbacks and handling constraint violations |
| **Suitable transaction isolation** | Database controls read/write schedules within transaction | Invariants spanning multiple rows or queries | Isolation levels, serialization-failure retries, cost |
| **Business command at owning service** | Service encapsulates verification and commit under its own rules | Multi-service architectures | Never assume a prior GET before the command is safe |

**No universal isolation setting solves every invariant.** Under isolation permitting write skew, two transactions can read a shared multi-row condition and write different rows without colliding on row locks. Complex invariants require unique/check constraints, serializable isolation, explicit locks, or data models enforcing them directly per database capabilities.

### Version-Based Optimistic Locking

Suppose a record has **version = 7**. When reading to edit, the app remembers version 7. At commit:

~~~sql
UPDATE account_limits
SET daily_limit = :newLimit,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;
~~~

If the row already moved to version 8, UPDATE modifies zero rows. The app must report a conflict or **read the new state and re-evaluate the decision**, never blindly retrying with the old value.

Storing versions in cache helps spot stale copies, yet cached versions are not authoritative if they too can lag. The authoritative source must decide which updates succeed.

### Transaction Limits in Distributed Systems

Database transactions cover only resources enlisted in that transaction. An inventory-updating DB transaction **does not** make an external payment-gateway call atomic with the database. Multi-service workflows require reservations, state machines, sagas, idempotency, outboxes, or coordination suited to the problem. Authority must follow **where the invariant lives**.

## 8. Spring Illustration: Separating Cached Reads from Confirm Commands

A Spring Boot service can use Spring Cache for display paths while routing confirmations to the owning repository or service without reading cache.

~~~java
@Service
public class InventoryDisplayService {
    private final InventoryReadRepository reader;

    public InventoryDisplayService(InventoryReadRepository reader) {
        this.reader = reader;
    }

    @Cacheable(
        cacheNames = "inventoryPreview",
        key = "#tenantId + ':' + #sku",
        unless = "#result == null"
    )
    public InventoryPreview preview(String tenantId, String sku) {
        // Used for DISPLAY only, never decides stock holds.
        return reader.loadPreview(tenantId, sku);
    }
}
~~~

~~~java
@Service
public class InventoryReservationService {
    private final InventoryWriteRepository writer;

    public InventoryReservationService(InventoryWriteRepository writer) {
        this.writer = writer;
    }

    @Transactional
    public void reserve(String tenantId, String sku, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        int affected = writer.decrementIfAvailable(tenantId, sku, quantity);
        if (affected != 1) {
            throw new InsufficientInventoryException(sku);
        }
        // In real apps, persist reservation/order/idempotency
        // in the same transaction if sharing the owning datastore.
    }
}
~~~

~~~java
// Spring Data JPA example for the same authoritative source table.
@Modifying
@Query("""
    update InventoryEntity i
    set i.available = i.available - :quantity
    where i.tenantId = :tenantId
      and i.sku = :sku
      and i.available >= :quantity
    """)
int decrementIfAvailable(
        @Param("tenantId") String tenantId,
        @Param("sku") String sku,
        @Param("quantity") long quantity);
~~~

These Java snippets **illustrate flow**, assuming matching entities, repositories, exceptions, and transaction managers exist. Real systems also need request uniqueness, SKU/tenant validation, security, and cancellable reservation records. After bulk JPQL updates, the JPA persistence context can retain stale entities; manage context state if those entities are reused within the same transaction.

Notes:

- `@Cacheable` speeds up display lookups; it must never be called by the **reserve** decision path as the stock source.
- `@Transactional` establishes transaction boundaries only when Spring-managed and invoked through proper interception; self-invocation inside the same bean bypasses advice under standard proxies.
- If inventory belongs to a separate **InventoryService**, OrderService should call InventoryService's **reserve** API rather than bypassing ownership to query its tables directly.
- Successful quantity updates should trigger display-cache refresh/invalidation, yet **invalidation failures must never roll back or corrupt committed reservation logic**.

### Redis and Caffeine Still Have a Role

Caffeine can hold **inventoryPreview** inside one JVM for fast replies; Redis lets multiple instances share copies. Both fit display paths with TTLs and invalidation. Never use a Redis GET of potentially stale stock to authorize source deductions. If deliberately using Redis as the **authoritative store for reservations**, separately design and prove its atomicity, durability, recovery, and synchronization; Redis is then serving a role beyond basic cache-aside.

## 9. Pricing Scenario: Display Amount vs. Finalized Amount

Suppose the UI shows **100,000 VND** from Redis. A promotion just expired or the price sheet changed to **120,000 VND**. Two common bugs:

1. The service accepts a price from the client or cache and bills it without checking current prices.
2. The service reads the current price from the authoritative source, yet before creating the order the price changes again while business requires orders and price sheets to match at a consistent milestone.

The design must specify **pricing policy at order time**. Some systems honor issued quotes for a bounded window; quotes then need a **quote ID, version, expiry, and usage rules** controlled by the owning service. Others require the price active at commit time; pricing must then be verified in-transaction or via matching version/synchronization rules.

~~~mermaid
sequenceDiagram
    participant U as Customer
    participant P as Product Query
    participant C as Cache
    participant O as Order Service
    participant A as Pricing Authority
    U->>P: View product
    P->>C: Read display price
    C-->>P: Reference price (may be stale)
    P-->>U: Display price
    U->>O: Confirm order + idempotency key
    O->>A: Quote/validate price per contract
    A-->>O: Valid price/version or rejection
    O->>O: Create order under designed consistency conditions
    O-->>U: Confirmed price or ask to re-confirm
~~~

The decision point is **the price accepted by the authoritative system**, not what the client sent and not automatically the cached display price.

In multi-service checkout flows, checking price via GET and writing the order seconds later creates TOCTOU. A **held valid quote** or **atomic pricing-and-order command at the authoritative boundary** may be needed depending on business rules.

## 10. Access Permissions: Never Let Cache Keep Revoked Access Alive

Suppose an employee had access to download a report yesterday. Today an admin revokes access. A cached `permission:employee-42:report-9` entry with a 10-minute TTL can keep returning **ALLOW** even though the source policy changed.

Distinguish two uses:

| Usage | Rule |
| --- | --- |
| Show/hide download button in UI | Cached permissions can optimize UX; not a security enforcement boundary |
| Authorizing actual report download | Must verify current permissions under chosen security contract |

However, **checking permissions once does not eliminate all races**. Access can be revoked right after the check yet before the data streams out. The system must define the **linearization point** and concurrent-revocation rules: is checking at request start enough, or must checks re-run / bind policy inside resource access?

In distributed IAM architectures, permission APIs may also rely on lagging tokens or replicas. When **immediate revocation** is required, choose an authoritative check path matching the contract; an unexpired JWT alone might not reflect mid-flight revocation. Short-lived tokens, token introspection, session/revocation versions, or similar controls can be used, provided exact revocation timing is specified.

**Never trust client-supplied permission claims** merely because cache keys are user-scoped. Partitioned keys prevent cross-user leakage, without replacing identity and authorization checks.

## 11. Balances, Quotas, and Single-Use Codes: Prefer Atomic Commands

Several decisions reduce cleanly to **invariants**:

- **Available balance stays non-negative** after accepting a withdrawal.
- **Consumed quota never exceeds limit** for a billing window.
- **Single-use promo codes redeem at most once**.
- **Inventory reservations never exceed available units**.

Instead of exposing only "GET remaining" followed by "POST consume," build a **single consume/redeem/debit command** combining check and update within the authoritative boundary.

Quota example in one database:

~~~sql
UPDATE quotas
SET used = used + 1
WHERE tenant_id = :tenantId
  AND window_id = :windowId
  AND used < quota_limit;
~~~

If one row updates, quota had capacity at write time; if zero, reject or diagnose cause. Include constraints and window-creation handling so missing rows or concurrent window creations don't break.

For money, balances may derive from ledger entries; never simplify deductions into a cached counter. Ledgers must uphold invariants and durability per accounting/consistency models.

### Preventing Retries from Duplicating Decisions

When a request times out, the client retries, unaware the first attempt **already committed**. Direct source reads alone do not stop double execution. For consequential commands, use an **idempotency key** backed by unique constraints and persist outcomes inside the appropriate transaction.

~~~text
POST /reservations
Idempotency-Key: order-123-reserve

Inside the authoritative business boundary:
    look up committed result for this key
    if found -> return stored result
    if absent -> claim key uniquely
                 atomically verify and reserve stock
                 persist result tied to key
                 commit
~~~

Checking "key absent" and inserting the reservation must prevent races via unique constraints, locks, or atomic equivalents; an unguarded `SELECT` then `INSERT` can still duplicate under concurrent requests.

## 12. Read Replicas, Multi-Tier Caches, and Source Freshness

When decisions require the latest committed data, "bypassing Redis" yet reading an **asynchronous replica** can still fail:

~~~text
T1: Primary commits available = 0
T2: Replica hasn't applied change, still shows available = 1
T3: Service bypasses cache, SELECTs replica -> 1
T4: Service accepts order based on SELECT -> wrong decision
~~~

Here Redis misses or Caffeine clears don't help. The system must specify which queries read primary, which replicas carry freshness guarantees, or which conditional commands execute at the owning service.

### Name Commitment Levels Accurately

| Commitment | Plain meaning | Is direct reading alone enough? |
| --- | --- | --- |
| **Eventual consistency** | Once updates stop and copies converge, values eventually match | May read stale versions prior to convergence |
| **Read-your-writes** | A session sees updates it performed itself | Needs routing or min-version; not automatic via replicas |
| **Monotonic reads** | Within a session, never reverts to older version after seeing newer | Needs version/source management, especially across nodes |
| **Linearizability** | Operations appear atomic at a point between start and completion | Needs systems and operations providing that guarantee |
| **Serializable transactions** | Concurrent transactions produce results equivalent to a serial order | Needs DB and transaction design; distinct from replica lag |

These terms are not interchangeable. **Serializable** addresses serial equivalence among transactions; **linearizable** covers real-time ordering across operations. Never claim "strong consistency" merely because an endpoint reads primary or carries `@Transactional`.

In multi-region setups or during failovers, even calls labeled "primary" must be checked against actual database/cluster semantics. For critical decisions, state the real quorum/leader/transaction mechanism rather than assuming an endpoint name suffices.

## 13. When the Authoritative Source Is Slow or Down: Failing Is Better Than Confirming Wrongly

Caches create the illusion data is always ready to return. Yet for decisions needing current state, **unavailability of the authoritative source** must be handled explicitly.

| Failure | Display path | Decision path |
| --- | --- | --- |
| Redis timeout | May read source directly under load caps | Still calls authoritative source; Redis isn't evidence |
| Authoritative source timeout | May show stale data if policy allows and flags it | Never confirm success from stale copies; return indeterminate or contract error |
| Replica lag | Temporarily tolerable on dashboards | Read fresh-enough source or run command at primary/authority |
| Lock timeout / serialization failure | Usually unrelated to display queries | Bounded retry if safe and idempotent, or report conflict/retry |
| Indeterminate remote command due to lost response | May display processing status | Query outcome via idempotency key or reconciliation; never blindly issue a new command |

**Failing closed on decisions** means refusing to authorize or confirm an action when required conditions cannot be verified. It does not always mean returning 403. For infrastructure faults, **`503`**, **`PENDING`**, or "status unknown, please check status" may be semantically right depending on the API.

For example, a payment provider receives a request yet the response times out. "No response received" **does not prove the transaction failed**. Retrying without idempotency risks double charging; query status by ID or reconcile instead.

### Protecting the Authoritative Source When Bypassing Cache

Decision paths must not become unbounded DB floods. Cut costs while preserving correctness:

- Query **only columns/rows needed for the decision**, index by business keys, keep transactions short.
- Use **conditional updates** to eliminate extra SELECT-then-UPDATE round trips.
- Cap concurrency, connection pools, timeouts, and use backoff retries; prevent retry storms.
- Place commands inside **the data-owning service** to colocate checks and commits.
- Cache **immutable/reference portions** while verifying only decision-critical mutable fields.

The goal is optimizing authoritative paths—never lowering consistency requirements just for higher cache hit rates.

## 14. Quantifying Latency, Freshness, and Cost Trade-Offs

Suppose a product-view endpoint gets **2,000 calls/sec**, while **20 calls/sec** are inventory-reservation commands. Hypothetical numbers:

- Reading copy from Caffeine/Redis: ~**2–5 ms**.
- Reading at primary database: ~**20 ms** uncontended.
- Conditional reservation command: ~**25 ms** normally.

If all 2,000 views hit the database directly, origin load surges compared to caching display pages. Yet if only the **20 confirmations/sec** traverse the atomic decision path, the system keeps almost all caching gains while protecting inventory invariants.

Do not treat these numbers as benchmarks for real Caffeine, Redis, or databases. Real latency depends on data size, load, indexes, network RTT, isolation levels, and transaction contention. **p95/p99 on decision paths** can spike under locks or hot rows even at low request counts.

### Metrics to Watch

| Metric | Meaning |
| --- | --- |
| Cache hit rate on **query paths** | How much display traffic is served fast |
| Source QPS and transaction latency | Load and cost generated by decision paths |
| p95/p99 **decision latency** | How long users wait for acceptance/rejection |
| Conflicts / conditional updates rejected | How many decisions were rejected due to changed state |
| Lock waits, deadlocks, serialization retries | Contention bottlenecks at the source |
| Replica lag and stale-version reads | Whether any decision path still reads lagging data |
| Invalidation lag and cache freshness | How fast display copies converge after writes |
| Duplicate commands / idempotency reuse | Whether retries cause duplicate execution or ambiguity |
| Invariant violations and reconciliation mismatches | Whether the system truly upholds business correctness |

**High hit rate never replaces correctness metrics.** A 99% cache hit rate that grants revoked permissions fails requirements regardless of ultra-low latency.

## 15. Intentional Testing for Critical Decisions

Sequential read-then-write tests are insufficient. Build reproducible interleavings using latches/barriers, fake repositories, or suitable integration environments.

### A. Two Users Ordering the Last Unit

1. Initialize inventory at 1.
2. Dispatch two concurrent **reserve(1)** calls, synchronized at start.
3. Verify **only one** succeeds and remaining stock is 0.
4. Confirm no order is marked confirmed if reservation failed.

### B. Stale Cache Yet Right Decision

1. Display cache holds stock 5.
2. Authoritative source dropped to 2, intentionally left un-invalidated.
3. Submit request to reserve 3.
4. Verify authoritative decision **rejects**, despite the page displaying 5.

### C. Just-Revoked Permission

1. Cache holds **ALLOW** in Redis/Caffeine.
2. Revoke permission at authoritative source while keeping stale cache.
3. Call sensitive operation API; verify decision path ignores stale ALLOW.
4. Test behavior during IAM timeouts and concurrent revocation.

### D. Lagging Replica and Failover

1. Primary holds version 8, replica holds version 7.
2. Exercise both display and decision endpoints.
3. Verify decision path goes through fresh-enough authority and rejects v7.
4. Simulate source unavailability; responses must never imply success when outcome is unknown.

### E. Retried Requests

1. Submit command with **idempotency key K** and let transaction commit.
2. Simulate dropped response so client retries with K.
3. Verify **only one** reservation/debit occurred and system returns stored result or reconcilable status.

### F. Race Between SELECT and UPDATE

1. Have two transactions both read the same valid snapshot.
2. Coordinate both to attempt writes.
3. Verify conditional updates, locks, or isolation prevent invariant violations.
4. Test transaction failure/rollback and retries to catch reuse of stale decisions.

Tests must inspect **final source state**, caller outcomes, and side effects like emitted events or charges; a single HTTP 200 does not prove correctness.

## 16. Comprehensive Design Scenario: Checkout with Changing Price and Inventory

An e-commerce system runs multiple Spring Boot instances using **Caffeine L1** and **Redis L2**. Product pages must respond quickly, while checkout demands high correctness. Assume InventoryService owns stock; PricingService owns price rules; OrderService orchestrates order creation.

### Product Browsing Flow

1. Client calls Product API for product details and approximate stock status.
2. Product API checks Caffeine/Redis scoped by **tenant, productId, locale, data version**, and per-type TTL.
3. On miss, query path loads from a read model or suitable source and populates cache.
4. User sees display data; UI never treats this stock count as guaranteed purchaseable.

### Checkout Confirmation Flow

1. OrderService validates customer, tenant, order payload, and **idempotency key**.
2. Calls PricingService to **finalize price or obtain an active quote** per defined pricing policy.
3. Calls InventoryService to execute a **conditional durable reserve**, instead of GETting stock from cache.
4. Persists order state and orchestrates payment via state machine/saga if services lack a single transaction. Failure steps must release reservations / compensate.
5. Returns **CONFIRMED**, **REJECTED**, or **PENDING** based on actual known outcomes; never infers success from cached values.
6. Emits change events so display caches invalidate/refresh; TTL acts as fallback if events lag.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Customer
    participant P as Product API
    participant C as Cache
    participant O as Order Service
    participant PR as Pricing Authority
    participant IV as Inventory Authority
    U->>P: Browse product
    P->>C: GET display data
    C-->>P: HIT copy
    P-->>U: Reference price/stock
    U->>O: Confirm order + idempotency key
    O->>PR: Finalize price/valid quote
    PR-->>O: Authoritative price or rejection
    O->>IV: Conditional quantity reservation
    IV-->>O: Reservation succeeded or failed
    O->>O: Persist/orchestrate order state
    O-->>U: Confirmed, rejected, or pending
    O-->>C: Invalidation event once change takes effect
~~~

This diagram is simplified, omitting full payment, returns, cancellation, or reliable event processing details. The key distinction is **Product API returns cached data for viewing**, while **Pricing/Inventory Authorities decide** accepted prices and stock at checkout.

### Limits to State Clearly

Reading PricingService and then reserving InventoryService does not create one atomic transaction across both services. When price, stock, and order state must align under a very strict contract, add time-bounded quotes/reservations, confirmation steps, or appropriate coordination protocols. "Using the authoritative source" is the starting point, not a complete solution for multi-service atomicity.

## 17. Checklist Before Deciding to Use or Bypass Cache

Every high-correctness decision should have a concise summary of invariants and control points:

| Question | Example required answer |
| --- | --- |
| **What decision is being made?** | Accept holding 3 stock units for order X |
| **What happens if stale data causes a mistake?** | Overselling stock, forcing order cancellation or refunds |
| **Who is the authoritative source?** | InventoryService with its transactional datastore |
| **What invariant must hold?** | Reserved quantity never exceeds available quantity |
| **Where is the atomic decision point?** | Conditional UPDATE + reservation inside transaction |
| **Where is caching permitted?** | Product view pages, availability hints |
| **Is there lagging-replica read risk?** | Reserve path runs at authority, never on eventual replicas |
| **How are source failures and retries handled?** | Return indeterminate/processing state, idempotency, reconciliation |
| **How are caches refreshed after commit?** | Reliable invalidation/events; fallback TTL |
| **How are invariants tested and monitored?** | Concurrency tests, conflicts, oversell count, decision p99 |

Example architecture-level design contract:

~~~yaml
# Design description example, not runnable Spring configuration
decision: reserve-inventory
authority: inventory-service
invariant: reserved-quantity-must-not-exceed-available
displayPath:
  cache: [caffeine-L1, redis-L2]
  staleness: explicitly-allowed-for-preview
decisionPath:
  cacheAsAuthority: false
  operation: conditional-reservation-command
  atomicBoundary: inventory-service-transaction
  replicaReadsForDecision: disallowed-without-freshness-guarantee
failureMode: do-not-confirm-if-decision-not-known
retry: idempotency-key-and-bounded-retry
cacheRefresh: invalidate-after-commit
observe:
  - reservation-conflicts
  - violated-invariant-count
  - decision-p99
  - stale-preview-rate
  - invalidation-lag
~~~

## 18. Practical Conclusion

**Caches optimize data-access paths, not guarantee authority for every business decision.** Reading from Caffeine, Redis, or Spring Cache suits display, search, and recommendations very well, provided staleness bounds are explicit and controlled via TTL, invalidation, eviction, and operational monitoring.

For high-consequence decisions, **go through the authoritative source**, placing **checking and writing within an atomic boundary or suitable domain protocol**. Directly reading a snapshot and acting later still risks TOCTOU; reading replicas or lagging read-model services can still be stale; retrying after timeouts can still duplicate side effects. Invariants, consistency levels, and failure policies must be designed explicitly.

Sound design in **DATA_CACHING** means **caching what may be stale, verifying what must be accurate, writing results with concurrency protection, and updating copies so everyday reads stay fast**. Track p95/p99, origin load, and hit ratios, yet always treat preserving business invariants as the final acceptance criterion.
