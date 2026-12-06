# Keeping Critical Transactional Decisions at the Authoritative Source

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the **authoritative source** (*source of truth*), **command-owning system**, **read replicas**, and **Caffeine/Redis caches**; determine where final business decisions are permitted to be made.
- Write concrete **transactional invariants** such as no overselling inventory, no double-debiting balances, no locking in expired prices, and no granting revoked permissions.
- Recognize why a cache hit, TTL, invalidation, a Redis distributed lock, or a replica read **does not replace** a transaction or atomic conditional update at the source.
- Design a fast display read path alongside a **command path that revalidates** data, versions, and permissions, handling concurrent requests as well as ambiguous timeout outcomes.
- Illustrate this with SQL conditional updates, unique constraints, idempotency keys, optimistic locking, and Spring `@Transactional`; know when to call the owning service instead of writing directly to Redis.
- Distinguish single-database consistency from multi-service workflows using outbox, inbox, saga/compensation, and reconciliation.
- Define freshness contracts for prices, inventory, balances, entitlements, and public data; test races, failover, replica lag, retries, and crashes before production.

## 1. Caches Speed Up Read Paths; They Do Not Become Decision Authorities

In the **DATA_CACHING** module, caching reduces latency and source load while still controlling correctness, freshness, and capacity. Caffeine, Redis, Spring Cache, TTL, eviction, and invalidation are all important tools. However, optimizing read speed **must not shift where business invariants are enforced**.

For example, a product page might display:

```text
Name: Work Desk
Reference price: 1,490,000 VND
Availability: In stock

[Buy now]
```

These display fields can be cached in Caffeine/Redis with bounded staleness. However, when the user clicks **Buy now**, the system must consult the authoritative sources for **applicable pricing, active promotions, purchasing eligibility, and reservable stock**, and then perform a conditional write operation. **An "in stock" cache hit does not authorize deducting inventory or confirming an order.**

### Foundational Rule

> A cache can answer: "Based on the copy available here, what appears to be true?" The authoritative source must decide: "At the moment this command is accepted, what action is permitted to commit?"

This does not mean every request must query the database directly. Systems can still use read models, local caches, Redis, HTTP caching, and precomputation for **read paths that carry no strong commitment**. The boundary lies at operations that **create obligations, move money, reserve capacity, alter permissions, or persist business state**.

## 2. Four Data Roles That Must Be Explicitly Named

| Role | Example | What is it allowed to do? | What does it not guarantee on its own? |
| --- | --- | --- | --- |
| **Authoritative source** | Inventory DB, Ledger DB, Pricing service owning pricing rules | Accept or reject changes according to invariants and persist final state | Does not automatically synchronize all caches simultaneously |
| **Command owner** | Inventory/Checkout/Payment service | Validate commands, enforce transactions/idempotency, and return outcomes | Not necessarily the fastest place to serve display views |
| **Read replica/read model** | PostgreSQL replica, search index, CQRS projection | Serve search, dashboards, and listing pages | May lag behind commits, omit fields, or hold an older snapshot |
| **Application/HTTP cache** | Caffeine, Redis, CDN | Serve precomputed values/representations by key and TTL | Does not inherently provide transaction isolation or real-time permissions |

A single service can play multiple roles at once. For instance, Catalog owns product descriptions and exposes a public read model. Meanwhile, Pricing may be the **authoritative source for checkout prices**, Inventory for stock reservations, and Payment/Ledger for settlement. **It is not implied that a single database serves as the source of truth for every business domain.**

### Distinguishing the "Authoritative Source" from a "Primary Node"

An **authoritative source** is a business boundary, command interface, and enforced set of invariants—not necessarily just a single server:

- A primary database may execute commits and enforce constraints.
- A command-owning service may orchestrate transactions and verify policies.
- A ledger system may use an immutable event log/ledger as its source of truth.
- In a distributed consensus topology, the authoritative source may be a group of nodes governed by a consensus protocol.

Reading from **a Redis primary** does not make Redis an authoritative source for inventory if the Inventory service/database owns the stock reservation operation.

## 3. Separating Informational Read Paths from Side-Effecting Command Paths

```mermaid
flowchart TD
    U[Customer] --> P[GET product page]
    P --> C[Caffeine / Redis / CDN]
    C --> V[Display reference price and quantity]
    U --> B[POST confirm purchase]
    B --> G[Authentication + authorization]
    G --> Q[Pricing owner confirms price/quote]
    Q --> I[Inventory owner reserves atomically]
    I --> O[Order owner records order state]
    O --> M[Payment owner records payment outcome]
    M --> R[Return transaction status / operation ID]
    O -.post-commit event.-> E[Outbox / event]
    E -.reconcile/invalidate.-> C
```

This flow illustrates **ownership boundaries**; it does not imply a single SQL transaction spanning Pricing, Inventory, Order, and Payment. When multiple services participate, the design must define the workflow, intermediate states, retries/idempotency, timeouts, and compensation. A product page served from a CDN before purchase can legitimately show slightly stale stock counts; the purchase command must rely on a fresh decision from Inventory.

### Two Questions for Every Endpoint

1. **Is this a view/advice or a commitment?** "Displaying 3 items left" differs from "Reserving 1 item for 10 minutes."
2. **Who is responsible if two concurrent requests conflict?** If the answer is "the Redis TTL will expire" or "the frontend disables the button," the invariant is not protected.

## 4. Define Invariants Before Choosing Caching Technologies

An **invariant** is a condition that must always hold across every accepted state of the system within its defined transactional boundary.

| Domain | Example Invariant | Where checked/written atomically |
| --- | --- | --- |
| Inventory | `available >= 0`; reserved quantity never exceeds sellable supply | Inventory command + transactional store |
| Balance | Never debit beyond available limit; never apply the same debit operation twice | Ledger/Account source |
| Order | One operation ID creates at most one order per contract; valid state transitions only | Order DB, unique key, and state transition guard |
| Payment | Never record success twice for the same payment attempt | Payment owner/PSP reconciliation + ledger idempotency |
| Committed price | Applied price/promotion must still be valid and confirmed by Pricing | Pricing quote or pricing source with version/validity |
| Access control | Only a principal authorized **at decision time** may execute the action | AuthZ/policy source matching required freshness |
| Voucher | Total redemptions never exceed quota; per-user limit not exceeded | Promotion/Redemption transactional store |
| Booking | Never grant two exclusive reservations for the same resource/time range | Booking DB, unique/exclusion constraint, or owner serialization |

**Never write vague invariants** such as "cache is mostly accurate" or "it's fine if updates are fast." Translate them into verifiable conditions: `available - requestedQty >= 0`, `state = PENDING`, `expectedVersion = currentVersion`, `validUntil > decisionTime`, `requestId unique`.

## 5. Classifying Data by the Severity of Staleness

| Data | Is caching useful? | When must the source be re-queried? |
| --- | --- | --- |
| Public product name/description | Yes; TTL and invalidation are usually sufficient | On publish/unpublish or under strict freshness contracts |
| Total view counts, reference ratings | Eventual consistency is acceptable | Do not use as a checkout condition |
| "Only a few left in stock" | Useful as a UI signal | Must query Inventory when reserving/placing an order |
| Reference catalog price | Can be cached with version/TTL | When issuing a quote or committing checkout price via Pricing owner |
| Displayed balance | Cacheable if backed by a freshness contract and clear staleness indicator | Must use Ledger/Account owner when debiting or transferring |
| Entitlements/roles for UI rendering | Cacheable according to policy | Must verify current permissions per contract on sensitive actions |
| Valid promo codes | Public lists/rules can be cached | Must check expiry/quota/eligibility atomically on redemption |
| Login sessions/revocation | Cacheable under a vetted architecture | When immediate revocation is mandatory, cannot rely on long TTLs |

The same piece of data can have both a stale-tolerant read path and a **stale-intolerant command path**. Therefore, you should not remove all caches simply because one endpoint requires strong consistency. Design by **use case and failure impact**, not merely by database table name.

## 6. Classic Bug: Checking Inventory in Cache Before Writing a Command

Suppose the cache reports `available=1`:

```text
T0  Redis: stock:sku42 = 1
T1  Buyer A: GET Redis => 1; allowed to buy 1
T2  Buyer B: GET Redis => 1; allowed to buy 1
T3  A: sends create-order command
T4  B: sends create-order command
T5  If both are confirmed merely because cache == 1:
    the system sold 2 units when the source only had 1
```

Adding a 100 ms TTL, single-flight, Lua lock release, or faster Redis calls **does not fix the invariant on its own** if the final database write lacks an atomically enforced condition.

### "Checking the Source First" Is Still Not Necessarily Enough

```java
int available = inventoryRepository.getAvailable(sku);
if (available >= qty) {
    inventoryRepository.setAvailable(sku, available - qty);
}
```

If two transactions both read `available=1` and both write `0`, two valid reservations may be created at the application layer even though the final stored stock is `0`. This is a **check-then-act race / lost update** caused by an unguarded source update.

Instead of separating unprotected reads and writes, let the source **evaluate the condition within the write step itself**.

## 7. Conditional Update in the Inventory Database

A PostgreSQL example for a SKU/tenant:

```sql
CREATE TABLE inventory (
    tenant_id       text NOT NULL,
    sku_id          text NOT NULL,
    available       bigint NOT NULL,
    source_version  bigint NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, sku_id),
    CONSTRAINT inventory_nonnegative CHECK (available >= 0)
);
```

A command to reserve 1 unit can start with:

```sql
UPDATE inventory
SET available = available - :qty,
    source_version = source_version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND :qty > 0
  AND available >= :qty
RETURNING available, source_version;
```

In PostgreSQL under appropriate transaction semantics, `UPDATE` acquires row-level locking/concurrency control; competing transactions cannot simultaneously pass the predicate on the same row and over-deduct stock. If no row is returned, the caller must distinguish between a missing SKU, insufficient stock, invalid quantity, or other policy issues.

**The `available >= :qty` condition lives inside the SQL `UPDATE`**, not beforehand in a Redis `GET`. The `CHECK (available >= 0)` constraint adds an extra layer of source protection, though it does not by itself satisfy all requirements such as idempotency or reservation integrity.

### Invariants Must Cover the Entire Reservation Model

If the system also tracks `reserved`, `on_hand`, `damaged`, and `allocated`, stock reservation may require defining:

\[
\mathrm{available}=
\mathrm{onHand}-\mathrm{reserved}-\mathrm{allocated}-\mathrm{unavailable}.
\]

This is a **hypothetical model**, not a mandatory schema. All commands capable of modifying these components must uphold the corresponding invariant at the source. Never update only an `available` column if another service can independently modify `reserved` and drive supply negative.

## 8. The Transaction Must Include the Commitment Record

Decrementing `available` without inserting a reservation or order line in the same transaction can leave stock deducted with **no evidence of who holds it** if the process crashes right after the statement.

A single-database design might persist:

```sql
-- Illustrative schema; add indexes, timestamps, and constraints per domain.
CREATE TABLE inventory_reservation (
    reservation_id  uuid PRIMARY KEY,
    tenant_id       text NOT NULL,
    request_id      text NOT NULL,
    sku_id          text NOT NULL,
    quantity        bigint NOT NULL CHECK (quantity > 0),
    state           text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, request_id)
);
```

```text
BEGIN transaction in Inventory owner
  Validate identity, permission, qty, product policy
  Claim request idempotency key (tenant + requestId)
  Conditional UPDATE inventory WHERE available >= qty
  INSERT/UPDATE reservation outcome and state
  INSERT outbox event for downstream consumers
COMMIT
```

This is a **conceptual sequence**, not a guarantee that executing isolated SQL statements alone eliminates every race condition. You must still handle unique-constraint conflicts, transaction retries, prior command states, and consistent rollbacks. The idempotency boundary must ensure that **two concurrent requests with the same key cannot both deduct stock**.

If Inventory and Order reside in **two separate databases/services**, do not implicitly assume they share one `@Transactional`. In that case, you need a workflow with intermediate states, outbox, idempotent commands, timeouts, and compensation/expiry.

## 9. Idempotency: Preventing Double-Apply on Client Retries

A client sends `POST /reserve`, the server commits successfully, but the response is lost. The client retries after timing out. If the handler simply re-runs `UPDATE available = available - qty`, stock could be deducted **twice**.

Therefore, side-effecting commands require an **idempotency key**:

```http
POST /api/v1/inventory/reservations HTTP/1.1
Idempotency-Key: req-2026-12-05-00042
Content-Type: application/json

{"sku":"desk42","quantity":1}
```

The authoritative source stores a unique constraint within the appropriate namespace (tenant + operation ID) along with the recorded outcome state:

| Scenario | Handling |
| --- | --- |
| New command, key does not exist | Execute in transaction, persist outcome bound to key |
| Retry with same key, matching payload | Return prior outcome or in-progress status per contract |
| Same key with different SKU/quantity | Reject invalid key reuse; never merge two distinct commands |
| Two concurrent requests with same key | Unique constraint/locking/owner transaction admits one; other caller does not double-debit |
| Timeout after commit | Query status by operation ID; do not infer "not committed" |
| Event retry toward downstream | Consumer maintains inbox/dedup or performs idempotent sink writes |

Idempotency does not mean every HTTP request runs once or that the whole system achieves "exactly-once delivery." It guarantees that **the business effect is applied once per designed key and scope**, even when the transport retries or duplicates messages. Key retention must match retry windows and reconciliation needs.

## 10. Optimistic Locking and `@Version`

When updating a low-contention aggregate, optimistic locking protects updates using a version column:

```sql
UPDATE customer_profile
SET display_name = :displayName,
    version = version + 1
WHERE tenant_id = :tenantId
  AND customer_id = :customerId
  AND version = :expectedVersion;
```

If 0 rows are updated, the caller knows the version changed, the record does not exist, or the condition failed. With JPA, `@Version` provides optimistic locking per provider/transaction semantics, but it does not automatically capture external changes outside the ORM, bulk SQL updates, or related tables unless they participate in the aggregate's version semantics.

### Optimistic Locking Solves a Different Problem from Idempotency

- **Version checks** prevent a writer operating on stale state from overwriting a newer state.
- **Idempotency keys** prevent the same command from applying duplicate effects upon retry.
- **Business constraints** like `available >= qty` protect quantity invariants.
- **Authorization** controls who is allowed to issue the command.

Do not substitute a Redis lock for these four mechanisms. They complement one another depending on the use case.

## 11. A Redis Distributed Lock Is Not a Source Transaction

Some designs execute:

```redis
SET lock:inventory:{tenant9:sku42} "random-owner-token" NX PX 5000
```

Then a worker reads stock and updates the database. `SET ... NX PX` only grants a **TTL-bounded lease** on the current Redis instance; it does not:

- Stop an old worker from continuing execution after the lease expires.
- Cancel already-dispatched HTTP or JDBC operations.
- Guarantee lock survival across a Redis primary failover under asynchronous replication.
- Commit database and Redis changes inside one atomic transaction.
- Prevent a client from resubmitting the same payment or reservation command.
- Automatically block source records from being mutated in violation of invariants.

### Failure Timeline

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis lock
    participant B as Worker B
    participant D as Inventory source
    A->>R: Acquire lease token A, TTL 5s
    R-->>A: OK
    A->>A: GC pause 8s
    Note over R: Lease A expires
    B->>R: Acquire token B
    R-->>B: OK
    B->>D: Conditional reserve/commit
    D-->>B: Accepted
    A->>D: Arrives late, tries reserving with stale data
    D-->>A: Rejected if source guard/constraint is no longer valid
```

**Safety comes from the guard at the Inventory source**, not from trusting Worker A to halt when a Redis TTL expires. If the workload is simply refreshing a product description, a Redis lease can reduce duplicate loads, though a `sourceVersion`/generation guard is still required when writing to the cache.

### Fencing Tokens When Resources Require Them

In workflows where workers hold long leases, the destination write path can require a **monotonically increasing fencing token** and reject writes carrying a token lower than the latest accepted one. A random UUID owner token used solely to compare-and-delete a lock **is not an ordered fencing token**.

A sequencer built with `INCR` on a single Redis primary with asynchronous replication does not by itself guarantee non-decreasing tokens across failovers. Where correctness relies on fencing, the token issuer and sink need appropriate guarantees (such as an authoritative transactional source or consensus coordinator), and **the sink must validate the token atomically during the write**.

## 12. Replica Lag and "I Just Saw Fresh Data" Are Different Things

A PostgreSQL read replica or Redis cache might not yet reflect a commit on the primary/source. For example:

```text
T0 Inventory primary: stock=1, version=20
T1 Buyer A reserves successfully, committing stock=0, version=21
T2 Replica has not replayed yet, still reports stock=1/v20
T3 Buyer B reads replica and UI displays "in stock"
T4 Buyer B submits reserve command
T5 Inventory primary conditional UPDATE rejects it
```

This can be completely valid behavior when the UI tolerates staleness and the command revalidates at the source. It is **incorrect** if the system accepts Buyer B's command merely because the replica read at T3 showed stock available.

Stricter requirements may call for:

- A session-scoped `minimumVersion` or commit position/fence to avoid reading backward after a write.
- Routing decision paths to the primary/source with the required consistency guarantee.
- Bounded waiting for replica catch-up or returning a "syncing" state instead of silently lowering the version floor.
- Comparing version/generation at the write boundary and on read paths when read-your-writes is required by contract.

Reading from a Redis primary can also be stale because **Redis is still just a cached copy** awaiting invalidation or refill after commit; the label "primary" on Redis does not elevate cached values into transactional truth.

## 13. Display Prices vs. Checkout Prices

Catalog may cache a public `ListPrice` in Redis, yet an order may depend on multiple conditions:

- Market/currency and VAT/tax rules.
- Quota-bounded and time-bounded promotions.
- Customer-tier pricing, B2B contracts, or coupons.
- Shipping fees, rounding, and payment terms.
- Price version and price validity window.

If the UI shows 1,490,000 VND from cache just after a promotion expires, **do not lock in 1,490,000 merely because the cache entry still has remaining TTL**.

### Price Quote Pattern

```text
Quote issued by Pricing owner:
  quoteId
  tenantId / customerScope
  sku + quantity + currency
  amount + tax/discount breakdown
  pricingPolicyVersion
  issuedAt + validUntil
  signature/reference to authoritative persisted state
```

When Checkout uses a quote, Pricing or the owning system must verify **scope, signature/reference, validity, and replay/quota rules** per contract. A signed quote alone does not resolve promotion quota exhausted concurrently by another buyer; redemption may still require a transaction at the Promotion owner.

Quote validity differs from Redis cache TTL. An entry's presence in cache does not prove the quote is still valid; the application must check `validUntil` and all other domain constraints.

## 14. Access Control: UX Caching Is Not a Security Decision

Systems can cache display names, avatars, navigation menus, or certain UI entitlements. However, a permission revoked at the source might not yet have reached Redis or Caffeine. If an endpoint that deletes reports or transfers funds relies solely on a cached role still within TTL, a caller could perform the action **after revocation**.

```text
GET /ui/menu:
  May use cached entitlements per UI policy.

POST /admin/delete-report:
  Authenticate caller.
  Authorize action against source/policy and required freshness.
  Execute conditionally inside the domain owner.
  Audit result.
```

### Extra Caution When Caching Authorization Decisions

- Cache keys must include **principal, tenant, resource, action, and policy scope/version** whenever they affect the decision.
- Permission revocation needs an explicit effectiveness SLA; TTL must never exceed the allowed staleness budget for sensitive actions.
- A cache hit must not bypass mandatory checks **placed only inside a `@Cacheable` method body**, since Spring Cache skips method execution on a hit.
- If the authorization source is unavailable and business rules demand current permissions, **fail closed** or reject temporarily; never fall back to stale granted roles by default.
- With OAuth/JWT, token expiry, claims, version, and revocation semantics must be evaluated explicitly; a valid signature does not automatically prove all resource permissions remain active.

**Do not turn every API into a synchronous authorization lookup unless policy requires it**, but critical security decisions must carry clearly specified and tested guarantees.

## 15. Balances, Ledgers, and Payments: Cache Is for Display Only

A dashboard may display `availableBalance=2,000,000` from a read model. Meanwhile, two transfer commands of `1,500,000` each arrive concurrently. If both read the cached balance and issue independent debits without source constraint checks, the account can become overdrawn.

```text
GET /accounts/{id}/balance
    -> cache/read model with documented freshness
    -> for display only, not an authorization to debit funds.

POST /transfers
    -> authenticate + authorize + validate amount/currency
    -> Ledger/Account owner accepts operation ID
    -> transaction/constraint checks available funds
    -> writes debit/credit or reconciled workflow state
    -> commits and returns transferId/status
```

In double-entry accounting, debit/credit balance, posting identity, and settlement states must obey the ledger model. You cannot simply run `SET cachedBalance = cachedBalance - amount` and treat a money transfer as complete.

### Do Not Share One DB Transaction Across Distinct Owning Systems

If Ledger, Payment Service Provider, and Bank Transfer API are distinct sources, annotating Checkout code with `@Transactional` does not make an HTTP capture call and a SQL commit participate in one atomic transaction.

The design requires:

- Idempotency keys and unique operation/entry references.
- Explicit `PENDING`, `SUCCEEDED`, `FAILED`, and `UNKNOWN` states per contract.
- Webhook/callback verification, event deduplication, and provider reconciliation.
- Retries with deadlines and backoff; never blindly repeat payment captures after timeouts.
- Compensation or refund workflows if a subsequent step fails, per business policy.
- An audit trail/ledger that is never replaced by a Redis key.

When an HTTP call to a PSP times out, the client **cannot know for sure** whether the charge occurred. Query status by operation ID before retrying or canceling; the "unknown" state must be explicitly modeled.

## 16. Spring Boot: Separating Query Services from Command Services

Code structure should make the two contracts unmistakable:

```text
ProductQueryService:
    browseProducts()
    getStockHint()           // staleness permitted
    getPublicPriceHint()     // not a committed checkout price

InventoryCommandService:
    reserveStock()           // authoritative decision
    releaseReservation()
    confirmReservation()

PricingCommandService:
    issueQuote()
    verifyQuoteForCheckout()
```

**Never place a reservation command inside a `@Cacheable` method.** Revoked callers or cache hits could skip validation and side effects, causing severe bugs.

### Application Query Cache Example

```java
public record StockHint(
    String sku,
    long estimatedAvailable,
    long sourceVersion,
    Instant loadedAt,
    Instant hardExpiresAt
) {}

@Service
public class InventoryQueryService {
    private final InventoryReadRepository readRepository;

    public InventoryQueryService(InventoryReadRepository readRepository) {
        this.readRepository = readRepository;
    }

    @Cacheable(
        cacheNames = "stockHints",
        key = "#tenantId + ':' + #sku",
        unless = "#result == null"
    )
    public StockHint getStockHint(String tenantId, String sku) {
        return readRepository.loadStockHint(tenantId, sku);
    }
}
```

`StockHint` explicitly communicates that this is only a **display estimate**. The Caffeine/Redis cache manager must bound TTL, key cardinality, and value size, and reject entries past `hardExpiresAt` when required; `@Cacheable` does not enforce hard deadlines on hits by itself.

### Command Always Routed Through the Source Owner

```java
@Service
public class InventoryCommandService {
    private final InventoryReservationRepository reservations;
    private final InventoryChangePublisher outbox;

    public InventoryCommandService(
            InventoryReservationRepository reservations,
            InventoryChangePublisher outbox) {
        this.reservations = reservations;
        this.outbox = outbox;
    }

    @Transactional
    public ReservationResult reserve(ReservationRequest command) {
        // Atomic idempotency claim / payload hash check runs at the source.
        ReservationClaim claim = reservations.claimRequest(command);
        if (claim.isDuplicate()) {
            return reservations.replayExistingResult(claim, command);
        }

        // DB conditional UPDATE available >= qty; 0 rows => reject.
        ReservationResult result =
            reservations.tryReserveAtomically(command, claim.id());

        // INSERT event in the same database transaction when using outbox.
        outbox.recordInventoryDecision(result);
        return result;
    }
}
```

This is a **structural pattern**, not complete production code: `ReservationRequest`, `ReservationClaim`, `ReservationResult`, both repositories, and `outbox` are abstractions that must share **the same authoritative transaction manager and datasource**. Specifically:

- `claimRequest` must handle concurrent duplicates via DB unique constraints/atomic claims—not just `findByRequestId` followed by a racy `insert`.
- `replayExistingResult` must handle in-flight/non-final requests and compare payload hashes, never returning results from a different command.
- `tryReserveAtomically` must persist both inventory and reservation outcomes within the transaction, never deducting stock outside it.
- If `result` represents a valid rejection state, the emitted event must reflect that outcome; if an exception triggers rollback, never publish a false "reserved" event.
- Calls to `reserve` must go through the Spring proxy for `@Transactional` to take effect; self-invocation bypasses advice.
- An Inventory transaction **does not cover** an HTTP call to Pricing or Payment.

## 17. PostgreSQL Illustration of Idempotency Claim and Conditional Update

One transaction pattern combining a unique key and guarded `UPDATE`. The statements below are **not a production copy-paste block**; column names and conflict/payload/state handling must match your schema:

```sql
-- Inside the source transaction, claim the request on first attempt.
-- On conflict, do not proceed with stock deduction; read the
-- existing operation outcome and verify payload hash in code/transaction.
INSERT INTO inventory_reservation (
    reservation_id, tenant_id, request_id, sku_id, quantity, state
)
VALUES (
    :reservationId, :tenantId, :requestId, :skuId, :qty, 'PENDING'
)
ON CONFLICT (tenant_id, request_id) DO NOTHING
RETURNING reservation_id;
```

If the `INSERT` returns **no rows**, the transaction must follow the duplicate-key branch and **must not proceed to deduct stock**. If `INSERT` succeeds:

```sql
UPDATE inventory
SET available = available - :qty,
    source_version = source_version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND available >= :qty
  AND :qty > 0
RETURNING available, source_version;
```

If no row is updated, the reservation transitions to `REJECTED_INSUFFICIENT_STOCK` (or another domain status) inside the transaction with **no stock debit**. If a row is returned, mark the reservation `RESERVED` and record the outbox entry:

```sql
UPDATE inventory_reservation
SET state = :finalState
WHERE reservation_id = :reservationId
  AND state = 'PENDING';

INSERT INTO inventory_outbox (
    event_id, tenant_id, reservation_id,
    event_type, created_at
)
VALUES (
    :eventId, :tenantId, :reservationId,
    :eventType, now()
);
```

Tables and outbox schemas beyond `inventory` and `inventory_reservation` in this lesson are **illustrative models**, not complete DDL definitions. Real implementations require unique indexes, payload fingerprints, state-transition guards, authorization checks, accounting constraints, retry/deadlock handling, reservation hold durations, and exact expiration/release logic.

### Conflict Race Caution

When two transactions use the same `requestId`, the unique index can cause one transaction to **wait** until the other finishes. Never treat `ON CONFLICT DO NOTHING` returning 0 rows as proof that the existing reservation has already reached a final state. When replaying results, re-read in an appropriate transaction/snapshot or expose a post-commit status query API. If a duplicate request carries a different payload, return a conflict rather than silently merging them.

### Handling Multi-SKU Orders

An order reserving 3 SKUs cannot simply invoke three independent endpoints and assume success if the third SKU fails. If all SKUs live in the same Inventory database and require atomic all-or-nothing semantics, use **one transaction with consistent lock ordering**. Across different owners, use a reservation workflow with expiry/compensation and idempotent releases.

## 18. Transaction Propagation, Commits, and Cache Invalidation

A Spring writer:

```java
@Transactional
public ReservationResult reserve(ReservationRequest command) {
    // Repository executes conditional update and records outcome
    // within the same authoritative source transaction.
    return reservationRepository.reserveAtomically(command);
}
```

Obligations on the caching path:

- Never put an **uncommitted** version into Redis/Caffeine as accepted truth.
- After commit, invalidate or publish updated versions/generations to read models.
- If the database commits successfully but Redis times out, **never pretend the database rolled back**.
- With multiple Caffeine L1 instances, a Redis `DEL` from node A does not automatically clear L1 on nodes B or C.
- If a reader loads a pre-commit snapshot and writes it after invalidation, enforce a version/generation guard.

### Post-Commit Event Example

```java
public record InventoryChanged(
    String tenantId,
    String sku,
    long sourceVersion
) {}

@Component
public class StockHintInvalidator {
    private final StockHintCache cache;

    public StockHintInvalidator(StockHintCache cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(InventoryChanged event) {
        cache.invalidate(event.tenantId(), event.sku(),
            event.sourceVersion());
    }
}
```

When the event is published within the appropriate Spring transaction, the `AFTER_COMMIT` listener runs after commit succeeds. However, an in-memory event can be lost if the process crashes **between commit and callback**, Redis may be unavailable, and Caffeine on other JVMs may retain stale data.

When crash-recoverable consistency is needed, a **transactional outbox** persists the intent to emit an event inside the source transaction. Publishers and consumers may replay events, so they must be idempotent and handle out-of-order delivery. **Never describe an outbox as an atomic commit across Redis and DB.**

### Advice Ordering Caution

`@Transactional` and `@CacheEvict`/`@CachePut` in Spring typically operate through proxy advice; evicting upon method return **does not automatically imply the DB has committed** under every interceptor order. Use a transaction-aware cache manager or a tested post-commit mechanism rather than relying on annotation declaration order in source files.

## 19. Acceptable Eventual Consistency Must Be Bounded

A system reading from Caffeine/Redis after a commit may briefly observe an older version. **Eventual consistency** is a contract to be defined explicitly, not an excuse to ignore discrepancies:

```text
Stock hint:
  UI may display data delayed by at most 30 seconds.
  Checkout reserve always verifies against the Inventory source.

Published product description:
  Stale at most 5 minutes unless unpublished or banned.

Price quote:
  Quote validUntil is governed by the Pricing owner.
  Never auto-extend merely because the Redis entry remains cached.

Permission revocation:
  Sensitive commands must never honor revoked cached grants.
```

These values are **illustrative policy examples**, not default TTL recommendations for real businesses. For legal, financial, authorization, and promotional data, business owners must approve the boundaries.

### Soft TTL and Hard TTL

- **Soft TTL**: threshold where refresh should begin; stale responses may be served **only if business policy allows**.
- **Hard TTL/deadline**: point beyond which stale copies must never be served.
- **Business validity**: domain rules such as `quote.validUntil` or entitlement revocation, which override any cache TTL.

If Redis L2 has already held a snapshot for 110 seconds out of a 120-second hard deadline from source load time, when Caffeine L1 pulls that snapshot from Redis, L1 has at most **10 seconds of remaining validity**—it must not reset to another 60 seconds. Similarly, CDN `s-maxage` must never exceed business deadlines on time-sensitive endpoints.

## 20. Stale Refill After Commit: Timely Invalidation Alone Is Not Enough

A common race condition:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant D as Inventory source
    participant W as Writer W
    participant C as Redis cache
    R->>C: GET stock hint
    C-->>R: MISS
    R->>D: SELECT stock version 20
    D-->>R: stock=1, v20
    Note over R: Pause before PUT
    W->>D: COMMIT reserve, stock=0, v21
    W->>C: Invalidate stock hint
    R->>C: PUT stock=1, v20
    Note over C: v20 resurrects without a guard
```

**Committing and running Redis `DEL` does not automatically block older readers.** If R read v20 before commit, eviction for v21 can happen before R puts; once the key has been deleted, the cache no longer holds v21 to reject v20.

### Options

| Mechanism | Meaning | Limitation |
| --- | --- | --- |
| `sourceVersion` in value | Enables version comparison while both values exist | After `DEL`, v21 is gone for comparison |
| Version floor/tombstone | Retains minimum acceptable version independently of payload | Floor must not be lost or regress below contract |
| Namespace generation | Newer readers query new generation key; old loader writes only to old generation | Generation pointer must be reliable and cleaned up |
| CAS at cache sink | Atomic version check + put | Must account for Redis failover and Cluster hash slots |
| Bypass cache for decisions | Always query owner at action point | Higher latency, preserves invariants |

In Redis Cluster, multi-key Lua check-and-put scripts must touch keys in the same hash slot to execute atomically within one script. Asynchronous Redis replication can lose metadata during failover; for strict correctness, fall back to the authoritative owner or fail closed if version markers cannot be trusted.

**Crucially:** even if R writes v20 into the cache due to a race, Buyer B's reservation command must still be rejected by the source. Version guards keep **the read path accurate**, while the transactional source protects **the invariant**.

## 21. CQRS and Read Models: Do Not Turn Projections into Command Authorities

CQRS separates:

- The **Write/command model**, enforcing rules and invariants.
- **Read models/projections**, updated asynchronously for fast queries, often suited for caches or search indexes.

```text
Inventory owner COMMITS reservation (source v21)
          |
        outbox
          |
          v
Events / CDC / consumer (at-least-once)
          |
          v
Redis stock hint / Search index / Analytics projection
          |
          v
Fast UI GET
```

Read models can lag, rebuild, drop events under misconfiguration, or receive duplicates. Consumers need idempotency, monotonic versioning, and replay/reconciliation. If a command enforces an invariant in Inventory, **do not move decision authority into a Search index or Redis merely because it sits closer to the client**.

A valid exception arises only when an architecture **deliberately transfers ownership**: for instance, using Redis as a primary state machine with proven durability, replication, failover, fencing, and a transactional model satisfying the invariant. At that point, Redis is no longer a "convenience cache" but an engineered authoritative datastore. You cannot achieve that role transfer just by tweaking a TTL.

## 22. Multi-Service Workflows: Local Commits and Sagas

Checkout typically involves:

1. Order owner creates `PENDING`.
2. Inventory owner reserves stock.
3. Pricing owner validates the quote.
4. Payment owner authorizes/captures funds.
5. Order owner transitions to `CONFIRMED`; on failure, release/compensate.

Never hold an open database transaction or distributed Redis lock across long-running HTTP calls while waiting on a PSP, because:

- Database transactions, connections, and row locks stay held too long.
- Processes can crash mid-flight.
- Remote calls can terminate with **unknown** outcomes.
- Retries can produce duplicate side effects.
- There is no shared atomic commit across separate services.

### Explicit State Machine Pattern

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PENDING: Create idempotent order request
    PENDING --> STOCK_RESERVED: Inventory owner accepted
    PENDING --> REJECTED: Out of stock / ineligible
    STOCK_RESERVED --> PAYMENT_PENDING: Initiate payment operation
    PAYMENT_PENDING --> CONFIRMED: Provider confirmed + source recorded
    PAYMENT_PENDING --> REVIEW_REQUIRED: Unknown outcome / deadline exceeded
    PAYMENT_PENDING --> REJECTED: Payment definitively failed
    REVIEW_REQUIRED --> CONFIRMED: Reconciliation succeeded
    REVIEW_REQUIRED --> REJECTED: Reconciliation failed; release per policy
    REJECTED --> [*]
    CONFIRMED --> [*]
```

This is **an illustrative model**; not every saga shares identical states or transitions. Every event or command needs an operation ID, issuer, version, deadline, retry/dedup policy, and audit trail.

### Compensation Is Not an Instant Rollback

If Inventory reserved stock but Payment fails, a `releaseReservation` command is a **compensating action** running in its own transaction—it can fail, require retries, and must be idempotent. It does not turn the entire distributed chain into one ACID SQL transaction.

Delayed compensation must be monitored; never treat expiration of a Redis stock hint TTL as evidence that a reservation was actually released at the source.

## 23. State Reconciliation Instead of Trusting Cache Signals

If Inventory commits a reservation but the outbox publisher crashes:

- The Inventory source holds a `RESERVED` reservation.
- The Redis stock hint has not been invalidated.
- The Order service remains `PENDING` because no event arrived.
- The client times out without receiving a response.

A **reconciliation job** can inspect states by operation ID / `sourceVersion` across owners to detect:

1. Reservations present while the order lacks an outcome.
2. `CONFIRMED` orders missing payment records or stuck in unknown outcomes.
3. Outbox events unpublished past threshold.
4. Consumer lag or version regressions.
5. Expired reservations not yet released.

Reconciliation needs clear action policies (retry, compensate, manual review, alert); never "self-heal" by arbitrarily overwriting balances or patching cache entries to desired values.

Redis and caches can serve as **observability signals**, but final transactional proof must come from **authoritative sources and business logs**.

## 24. Handling Source Failures: Fail Closed, Fail Open, or Degraded?

When Redis is unavailable while Inventory remains healthy, the command path can continue calling Inventory directly. Conversely, when the Inventory source is unavailable, you must not rely on cached `stockHint=5` to auto-confirm reservations.

| Situation | Read / Display Path | Decision Path |
| --- | --- | --- |
| Redis miss/timeout | Load source under a bulkhead if feasible; may serve valid stale | Call authoritative source owner |
| Stale Caffeine L1 | May show estimate with freshness label if policy permits | Never use as reserve/charge proof |
| Inventory DB/source down | May display product while indicating inability to commit | **Never auto-confirm** reservation; return unavailable/pending per contract |
| Pricing unavailable | May display clearly marked reference price | Do not issue new quotes if required policy cannot be verified |
| AuthZ source unavailable | UI depends on policy; never grant new privileges | Sensitive paths: deny or defer per approved policy |
| Payment timeout | Show `PROCESSING/UNKNOWN` if appropriate | Look up operation ID / reconcile; never blindly re-capture |
| Event bus/outbox lag | Read model may stay stale within deadline | Command owner still protects invariants; monitor lag |

**Fail closed** does not always mean returning HTTP 500; it may return 409, 423, 429, 503, a processing status, or an appropriate domain response. Always avoid reporting "transaction succeeded" without authoritative confirmation.

### Do Not Open Fallback Paths That Trigger Stampedes

If Redis L2 goes down and 20 JVMs route every read straight to the database, source load can surge dramatically. Essential protections include:

- Per-JVM single-flight for hot keys.
- Connection and concurrency caps on read fallbacks.
- Bounded queues, deadlines, and retry budgets.
- Error-typed circuit breakers that avoid conflating business rejections with infrastructure outages.
- Serving stale **only on permitted read paths**, never on commit paths.
- Metrics separating cache bypass, source commands, background refreshes, and retries.

These controls protect **availability and cost**, and must never be used to relax invariants.

## 25. Designing Keys, TTLs, and Versions Without Mixing Decision Authority

When caching reference data:

```text
stockHint:v3:
  tenant=t9:
  warehouse=wh1:
  sku=desk42

priceHint:v5:
  tenant=t9:
  currency=VND:
  region=HCM:
  sku=desk42:
  customerClass=public
```

Cache keys must capture every **input affecting the representation**. Yet **a complete key still does not turn a cached value into a valid decision authority**.

### Cached Value with Metadata

```java
public record StockHint(
    String tenantId,
    String warehouseId,
    String sku,
    long estimatedAvailable,
    long sourceVersion,
    Instant loadedAt,
    Instant hardExpiresAt
) {}
```

On read requests, the app can enforce `now < hardExpiresAt`, a version floor, and tenant scope. On reserve commands, the app **never reads `estimatedAvailable` to skip a conditional update**, even if the hint was loaded 1 ms earlier.

### Do Not Use Cache Versions as Source Versions

A `redisVersion=42` might only count how many times a key was written in Redis, proving nothing about whether the Inventory DB committed `sourceVersion=42`. Similarly, a Catalog entity's `@Version` may not reflect stock across distinct warehouses.

When designing version guards:

- Versions must have a clear **origin and comparison scope**.
- Do not combine two differently owned aggregates into one version number without explicit rules.
- Do not reset or decrement versions across failovers if algorithms rely on monotonicity.
- Do not reuse old `sourceVersion` values after `DEL` without a floor or generation barrier.
- Do not log tokens or PII inside high-cardinality metric labels.

## 26. Testing Correctness Under Contention, Not Just Cache Hits

A unit test that mocks `repository.getAvailable()` returning 1 and asserts `reserve()` succeeds **does not prove overselling is impossible**. You need concurrency and failure tests against real transactional sources.

| Test Case | Scenario | Expected Result |
| --- | --- | --- |
| **Two buyers compete for 1 item** | A and B concurrently reserve `qty=1` when `available=1` | At most one reservation accepted; `available` never negative |
| **100 buyers compete for 10 items** | 100 concurrent requests with distinct IDs, 1 each | At most 10 succeed; source invariant holds |
| **Idempotent retry** | Client submits same key/payload repeatedly | Only one stock debit; consistent response/replay |
| **Same key, different payload** | Same key with different SKU or quantity | Conflict rejected; commands never merged |
| **Commit with lost ACK** | Source commits, HTTP response times out | Retry checks operation status; no double-debit |
| **Crash before COMMIT** | Kill process after UPDATE before COMMIT | Transaction rolls back; no phantom reservation |
| **Crash after COMMIT before event** | Process dies before notifying Redis | Outbox retains event for retry; source state valid |
| **Redis hit v20 after v21 commit** | Cache not yet evicted | UI obeys freshness contract; command ignores v20 |
| **Stale refill** | Reader loads v20, writer commits v21 and evicts, reader puts late | Guard rejects or read path refuses v20 |
| **Replica lag** | Read replica at v20, primary at v21 | Command uses source owner; `requiredVersion` respected |
| **Lease owner pause** | A holds Redis lease then GC pauses > TTL, B acquires lease | Source conditional update/fencing blocks conflict |
| **Redis primary failover** | Unreplicated lock/invalidation lost during failover | Source invariant remains intact |
| **Role revocation** | Old token/cached role used after policy revocation | Sensitive command rejected per contract |
| **Expired quote** | Cache holds quote past `validUntil` | Checkout refuses expired price |
| **Voucher quota** | Concurrent users redeem final coupon | Quota never exceeded; deduped per operation/user |
| **Multi-SKU reservation** | Third SKU lacks stock | All-or-nothing or workflow compensation runs |
| **Payment unknown** | PSP captures funds then times out | No blind re-capture; operation reconciled accurately |
| **Multi-JVM stale L1** | Node A evicts Redis, Node B retains Caffeine entry | Command correctness unaffected; read contract bounded |
| **Cache outage burst** | L2 down, L1 cold across 20 JVMs | Source protected from unbounded flood |

### Barrier-Synchronized Concurrency Test

```text
Given:
    inventory(t9, sku42).available = 1
    2 clients A/B with different operation IDs
    both start reserve at a shared barrier
When:
    both call authoritative Inventory reserve
Then:
    acceptedCount = 1
    rejectedOrNotReservedCount = 1
    finalAvailable = 0
    acceptedReservationCount = 1
    no duplicate debit for each operation ID
```

Passing a single run is **not enough**; repeat tests under real isolation/concurrency and inject pauses and timeouts at race points. For source verification, run integration tests against the actual database engine and transaction manager rather than an embedded database with different locking semantics.

## 27. Interpreting Metrics to Avoid Optimizing the Wrong Layer

| Metric | Layer | Question Answered |
| --- | --- | --- |
| `inventory_reserve_accepted_total` / `rejected_total` | Source command | How many actual reservations succeeded or failed? |
| `inventory_invariant_violation_total` | Authoritative DB | Were any invariant breaches detected? |
| `command_idempotency_replay_total` | Owner | How are duplicate retries handled? |
| `command_conflicting_payload_total` | Owner | Are clients reusing request IDs for differing commands? |
| `db_transaction_commit/rollback_total` | DB | How many source transactions committed vs. rolled back? |
| `source_command_latency_p95/p99` | Owner | What is the true latency cost of authoritative decisions? |
| `payment_unknown_age_seconds` | Payment workflow | Which outcomes require reconciliation? |
| `outbox_oldest_pending_age` / `consumer_lag` | Event | How far behind are invalidation and read models? |
| `cache_valid_hit_ratio` / `cache_bypass_total` | Caffeine/Redis | How many reads were served validly from cache? |
| `sourceVersion_mismatch_total` | Cache validation | How many cached copies fell below `requiredVersion`? |
| `stale_refill_rejected_total` | Cache sink | How many late loaders were blocked? |
| `ui_stock_hint_age_ms` | Read model | How stale are hints shown in the UI? |
| `authz_decision_source_unavailable_total` | Security | Were fail-closed rejections triggered? |
| `origin_qps/latency/connections` | DB | Are cache outages overloading the source? |
| `api_latency_p95/p99` / `error_rate` | API | What latency and error rates do callers observe? |

**Distinguish "cache miss/error" metrics from "source invariant violation" metrics.** A high cache hit ratio paired with oversold inventory is a critical failure. A lower hit ratio where the source remains accurate is a performance tuning issue, not a broken transaction.

### Recommended Alerts

- Source invariant violation or inventory/ledger discrepancy.
- Growing count of `UNKNOWN` operations exceeding reconciliation thresholds.
- Increasing outbox backlog or stalled consumers.
- Spikes in rejected stale writes after deploy or failover.
- Rising source command p99 alongside lock contention.
- DB connection pool saturation triggered by cache outages.
- Authorization source unreachable on sensitive command paths.

Never place raw idempotency keys, tokens, account numbers, or tenant-specific PII into high-cardinality metric labels. Use outcome, operation type, source owner, error class, and instance/partition; keep detailed logs and traces properly protected.

## 28. Decision Table: Can This Operation Use a Cache?

| Question | If "Yes" | Design Direction |
| --- | --- | --- |
| Is the result display/advice only, where small bounded staleness creates no commitment? | Caching may fit | Define stale window, key/scope, TTL, and age telemetry |
| Does the result confirm asset transfers, bookings, or quotas? | Cache cannot be the authority | Route command to owner enforcing transactions and constraints |
| Can multiple clients act concurrently on the same resource? | Check-then-act risk | Atomic conditional update or lock/serializable strategy at source |
| Can clients retry after timeouts? | Duplicate side-effect risk | Idempotency key/unique operation and status lookup |
| Do updates span multiple services? | No default single SQL commit | Saga/state machine, outbox, inbox, compensation |
| Could a paused worker resume after lease TTL expires? | Stale side-effect risk | Source validation or sink fencing |
| Can read replicas or caches lag? | Stale displays possible | Freshness contract, `requiredVersion`, primary/owner on decision paths |
| Does the cached value hold roles/permissions? | Delayed revocation risk | Policy-compliant authorization at action boundary |
| Is a command marked succeeded when Redis eviction fails? | DB may have committed | Decouple source outcome from cache cleanup; event retry/repair |
| Is audit/reconciliation required? | Cache is no valid record | Persist operations, outcomes, and ledger records at source |

### Summary by Guarantee Level

**Level A — Display Data:** Caffeine/Redis/CDN, TTL, negative caching, stale-while-revalidate if policy permits. Track `lastUpdatedAt` and clearly communicate when copies may be incomplete.

**Level B — Version-Constrained Reads:** Caffeine/Redis serve only when meeting `minimumVersion`, hard deadline, and authorization scope. Otherwise read from a sufficiently fresh source/replica without silently downgrading consistency.

**Level C — Invariant-Guarded Commands:** Source owners enforce transactions, constraints, conditional updates, permissions, and idempotency; cached values may aid UI or prechecks **but never replace commit decisions**.

**Level D — Cross-System Workflows:** Each owner protects its local transactions, exchanging durable operation IDs/events with retries, idempotent consumers, saga/compensation, and state reconciliation. Never rely on a Redis lock to promise cluster-wide atomic commits.

## 29. Design Exercise: Flash Sale, Coupons, and Payments

An e-commerce platform runs **12 Spring instances**. The read tier has per-JVM Caffeine L1, shared Redis L2, and a CDN caching product pages. Inventory PostgreSQL is the authoritative stock store; Pricing issues price quotes; Promotion manages voucher quotas; Payment calls an external PSP. Product `desk42` has only **10 units left**; a voucher has a quota of **5 redemptions**. During a flash sale, traffic reaches **30,000 requests/second**, including 500 checkout requests/second.

Current state:

```text
Product read model:
  cached stock hint = 10
  cached list price = 1,490,000 VND
  loadedAt = 10:00:00
  hardExpiresAt = 10:01:00

Inventory source:
  available = 10
  sourceVersion = 28

Promotion source:
  remainingRedemptions = 5

Checkout:
  payment timeout occasionally 3 seconds
  multiple client retries on network error
```

**Failure timeline to analyze:**

1. At 10:00:05, 100 concurrent requests read Redis and all observe `stockHint=10`.
2. All 100 send `POST /checkout`; several reuse the same idempotency key due to retries.
3. Buyer A reserves one unit; Inventory commits version 29.
4. Instance B's Caffeine still holds stock hint version 28.
5. Inventory's read replica remains at version 28 while the primary is at version 29.
6. A cache worker read version 28 before commit, paused, and put version 28 after invalidation.
7. Pricing updates a discount policy; voucher quota is nearly exhausted.
8. PSP capture succeeds yet returns a timeout; the client retries `POST /checkout`.
9. The outbox publisher loses connectivity to Redis and the broker for 30 seconds.
10. A Redis failover occurs right after a client acquires a distributed lock.

**Requirements:**

1. Identify the authoritative owner and specific invariant for Inventory, Promotion, Pricing, Order, and Payment.
2. Contrast `GET product page` (stale-tolerant) with `POST checkout` (cannot decide from cache).
3. Design the guarded SQL update ensuring Inventory never reserves more than 10 units across 100 concurrent requests.
4. Design the idempotency key scope, unique constraint, and payload hash preventing double-debits on retries.
5. If a duplicate idempotent request already committed before response loss, what should the endpoint return or allow querying?
6. Describe how Promotion enforces the 5-redemption quota inside its source transaction; why is Redis `GET remaining=5` insufficient?
7. If the cached reference price differs from Pricing's valid quote, how should Checkout respond or reconcile?
8. When PSP times out after capture, why must you not issue another capture using a new operation ID?
9. Design the `PENDING → STOCK_RESERVED → PAYMENT_PENDING → CONFIRMED` state machine and failure/compensation paths.
10. Redis L2 evicted version 28 while Caffeine B still holds version 28: how do you prevent B from making decisions on it, and how is the UI read path handled?
11. A reader loaded version 28 before commit 29 and wrote late: describe an appropriate version floor, generation, or CAS guard.
12. Read replica lag can cause users to still see `10 left` after one unit is bought. Which behaviors remain safe, and which are incorrect?
13. If a Redis lock has a 5s TTL and worker A pauses 8s in GC, what must the source protect on its own?
14. After a process crash, how does the outbox support invalidation/read-model recovery, and why can events arrive repeatedly?
15. If Redis becomes completely unavailable, specify **two separate policies** for product `GET` and checkout `POST`; explain origin limits and fail-closed behavior.
16. List at least 10 metrics/alerts covering invariants, idempotency, source p99, cache age, outbox backlog, unknown payments, and stale refills.

### Design Check Hints

- Only the Inventory source may confirm `reservation accepted`—never a cache.
- An `UPDATE` with `WHERE available >= :qty` and source constraints prevents overselling on the target row.
- An idempotency key backed by a unique constraint and payload fingerprint stops duplicate execution.
- Pricing and Promotion hold separate authority; quotes and quotas must be validated per policy.
- A PSP timeout may mean **processed with lost ACK**; persist the operation ID and reconcile.
- Redis, Caffeine, and CDNs may still display slightly stale information within contract; they **never grant commit authority**.
- Version guards reduce stale reads and refills, while conditional source updates stop invalid invariants.
- Outbox durably records **event intent** inside the DB transaction without creating a single atomic transaction spanning Redis and the PSP.

## 30. Pre-Deployment Checklist

- [ ] Every data group has a documented **authoritative owner** and write boundary, never mistaking a Redis read cache for the source.
- [ ] Views/read hints are clearly separated from side-effecting, commitment-bearing commands.
- [ ] Business invariants are written as testable conditions (`available >= 0`, quotas, state transitions, uniqueness).
- [ ] Invariants are enforced **at the authoritative source on write**, not merely via Redis/Caffeine `GET`.
- [ ] Concurrent commands use proper SQL conditional updates/CAS/locking/isolation and are tested against the real DB engine.
- [ ] Supporting DB constraints exist in case application checks err or external writers bypass the service.
- [ ] Idempotency keys are scoped per tenant/operation with unique constraints, payload fingerprints, and outcome replay.
- [ ] Client timeouts are treated as **potentially unknown outcomes**, never triggering new operation IDs to retry side effects blindly.
- [ ] Payment and balance operations maintain ledgers/transactions/audits at the owner, never debiting based on cached balances.
- [ ] Final prices and voucher quotas are confirmed by Pricing/Promotion; quotes include scope, version, and validity.
- [ ] Sensitive permission checks validate against policy freshness requirements, never accepting stale grants when revocation must apply.
- [ ] Read replica or Redis lag cannot cause command paths to treat stale reads as commit decisions.
- [ ] Caffeine/Redis/CDN cache keys incorporate tenant, policy, locale, currency, and visibility dimensions.
- [ ] Soft TTLs, hard TTLs, and business deadlines are never reset when copying across L1/L2/CDN.
- [ ] Invalidation runs post-commit or via outbox; Redis `DEL` is not treated as an atomic SQL commit.
- [ ] Version floors, tombstones, generations, or CAS prevent stale refills where read freshness requires it.
- [ ] Multi-JVM Caffeine fan-out, TTLs, and reconciliation cover Redis failovers per failure model.
- [ ] Distributed locks are scoped to understood guarantees; stale workers outliving TTLs are stopped by source guards/fencing.
- [ ] Multi-service workflows define explicit states, operation IDs, sagas/compensation, and idempotent retries/reconciliation.
- [ ] Long source transactions are not held open across external PSP HTTP calls or long distributed locks unintentionally.
- [ ] Source unavailability policies exist (fail closed/defer cleanly), never confirming commands from cache.
- [ ] Cache outages and cold starts cannot flood the source; bulkheads, timeouts, bounded concurrency, and retry budgets are enforced.
- [ ] Integration tests cover concurrency races, duplicates, rollbacks, post-commit crashes, failovers, and replica lag.
- [ ] Teams distinguish clearly between a "valid cache hit," "source transaction accepted," and "payment confirmed."
- [ ] Dashboards and alerts monitor invariants, outbox lag, idempotency, reconciliation, source QPS/p99, cache staleness, and unknown states.

## Conclusion

**Caches accelerate information reads; the authoritative source decides whether a transaction is accepted and committed.** In **DATA_CACHING** systems using Caffeine, Redis, or Spring Cache, remaining TTL, high hit ratios, active distributed locks, or recent replica reads **do not replace** invariant checks, authorization, idempotency, and transactions at the domain owner. For inventory, prices, quotas, payments, and permissions, push decision conditions into atomic updates, constraints, or the owning service; for multi-service workflows, rely on explicit state machines, outbox, safe retries, compensation, and reconciliation. Caches serve read views under bounded freshness contracts, while every critical business effect rests on authoritative proof and reliable commits.
