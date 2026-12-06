# Handling Duplicates, Retries, and Reconciliation for Post-Commit Updates

## Learning Objectives

After this lesson, you will be able to:

- Explain why a **database commit can succeed** yet **post-commit** cache updates/invalidations can still fail, duplicate, arrive late, or arrive out of order.
- Distinguish **retrying a business operation** from **retrying a post-commit task**, and design idempotency for each scope properly.
- Design a **transactional outbox → publisher → broker → consumer → cache** pipeline, knowing where ACKs, retries, timeouts, backoff, and dead-letters belong.
- Compare the safety of **repeated evicts** against **writing values from duplicated or stale events**, knowing when version/CAS/generation checks are required.
- Build **reconciliation** (*anti-entropy*) mechanisms to repair cache drift from the source even when notifications are lost.
- Apply these principles across **Spring Cache, Caffeine, and Redis**, measuring freshness, latency, origin load, and capacity impact.
- Write tests for crashes between commit and invalidation, ambiguous timeouts, duplicate/out-of-order events, and prolonged failures.

## 1. How Does the Post-Commit Problem Differ from a SQL Transaction?

In the **DATA_CACHING** module, caching lowers latency and origin load while preserving **correctness, freshness, and capacity**. Under cache-aside, writes usually proceed as:

1. Update the **authoritative source** inside a database transaction.
2. Only upon **successful commit**, request deletion or refresh of affected copies.
3. Subsequent reads missing the cache reload from the source per configured TTL, admission, and load limits.

However, the database and cache do not automatically participate in one transaction. Once the database commits, **cache update commands can fail without any standard way to roll back the business change**.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Product API
    participant D as Database
    participant C as Redis/Caffeine
    U->>A: Change price of product 42
    A->>D: UPDATE inside transaction
    D-->>A: COMMIT v18 succeeded
    A->>C: DEL price:t9:42
    Note over A,C: Timeout: unknown whether DEL executed
    A-->>U: Response per source-commit contract
```

Upon timeout, **two distinct realities** are possible:

- Redis never received `DEL`; the stale copy remains.
- Redis deleted the key, yet the response dropped; the caller thinks the command failed.

A timeout exception alone cannot tell you the cache's true state. Consequently, recovery mechanisms must **tolerate repeated execution** and include **verification/convergence** whenever individual command outcomes remain uncertain.

### Terminology

| Concept | Definition |
| --- | --- |
| **Post-commit action** | Work executed because a source mutation committed, such as invalidating a key |
| **At-least-once delivery** | An event may be delivered **one or more times**; consumers must tolerate redelivery |
| **Idempotent effect** | Repeating an operation with identical semantics introduces no extra erroneous business change |
| **Retry** | Re-attempting failed or ambiguous work under bounded policies |
| **Reconciliation** | Comparing cache state / event progress against authoritative source state and repairing drift |
| **Eventual consistency** | Once new writes stop and convergence/error-resolution finishes, copies settle to the correct state |
| **Outbox** | A persisted event-emission intent record committed **in the same transaction** as the source change |
| **DLQ / dead-letter** | Holding area for events unprocessable after retry budgets, enabling investigation, fixes, and replay |

## 2. Distinguishing Three Things Commonly Lumped Together as "Retry"

Consider updating a product price from 100,000 VND to 120,000 VND.

| What Is Retried | Trigger Condition | Risk on Repetition | Primary Safeguard |
| --- | --- | --- | --- |
| **Business-update HTTP command** | Client timeout, unsure whether source committed | Duplicate orders, double charges, double-incremented counters | Idempotency keys/unique constraints, versioning, or result lookup |
| **Post-commit event publish** | Broker timeout; broker may have received event | Broker/consumer sees the same event repeatedly | Stable event ID, publish retries, idempotent consumers |
| **Cache invalidation** | Redis timeout or offline instance | Repeated deletes usually add only misses; can trigger refill bursts | Idempotent evicts, backoff, concurrency limits, reconciliation |

These are **three distinct boundaries**. An event ID deduplicating consumers **does not stop** the API from executing a business operation twice if the client resends a command under a fresh ID. Conversely, an API idempotency key does not ensure Redis executes `DEL` strictly once.

### Example: Retrying Order Creation

Suppose a client sends `POST /orders`; the source transaction creates `order-17`, and the HTTP response drops. If the client resends it as a brand-new command, the database may create `order-18`. When business rules demand creating only one order, the API must bind requests to a **user/tenant-scoped idempotency key**, store the outcome in durable storage, and verify payload equivalence before replaying. Never use volatile RAM-cached `SETNX` as the sole proof that a business action ran once.

When the goal is simply **post-commit copy updates**, repeating `DEL` on the right key can be acceptable: deleting a nonexistent key leaves it nonexistent. Yet replaying an old event after a fresh key was loaded can wipe the fresh copy, causing **unnecessary misses**—whose cost must be measured.

## 3. Classifying Post-Commit Failures Before Choosing Recovery

| Failure Case | Source of Truth | Cache / Events | Recovery Direction |
| --- | --- | --- | --- |
| Rollback before commit | Source unchanged | Must not emit "changed" | Never run post-commit invalidation as if committed |
| Commit succeeded, process died before callback | Source is fresh | In-RAM-only events may be lost | Outbox/CDC or authoritative reconciliation |
| Broker timeout during publish | Source and outbox committed | Uncertain whether broker received | Re-publish **same event ID**; idempotent consumers |
| Consumer receives event twice | Source is fresh | Duplicate delivery | Guard repeated side effects; proper ACKs |
| Redis timeout on DEL | Source is fresh | Uncertain whether key deleted | Idempotent retry, backoff, monitoring, reconciliation |
| Event arrives out of order | Source holds higher version | Old event arrives after new event | Version guard; never write old values onto cache |
| Consumer stuck long-term | Source is fresh | Backlog/DLQ | Alert, preserve events, fix bug, then replay |
| Cache refill reads lagging replica | Primary source is fresh | Old copy loaded back | Read versioning/fencing or sufficiently fresh source |
| Caffeine process missed event | Source and Redis fresh | One instance retains stale L1 | Durable fan-out / generation reconciliation or bounded TTL |

**Never equate "zero pending events" with "all caches are accurate."** A publisher may have handed events to the broker while consumers are failing or a Caffeine instance is offline. Define exact pipeline **completion milestones**.

## 4. Transactional Outbox: Keeping Cache-Update Intent Durable with the Source

Calling `cache.evict` directly in an `AFTER_COMMIT` callback solves commit ordering, yet if the process dies right after commit, in-memory events vanish. **Transactional outbox** closes that gap via a record committed alongside the business mutation.

```mermaid
sequenceDiagram
    participant U as Client
    participant W as Write service
    participant DB as DB + Outbox
    participant P as Outbox publisher
    participant B as Broker
    participant I as Invalidator
    participant R as Redis/Caffeine
    U->>W: Change price
    W->>DB: UPDATE + INSERT outbox in same transaction
    DB-->>W: COMMIT succeeded
    W-->>U: Write outcome committed
    P->>DB: Read pending committed events
    P->>B: Publish stable eventId
    B-->>P: ACK publish
    P->>DB: Record published
    B->>I: Deliver event (may duplicate)
    I->>R: Evict / conditional update
    R-->>I: Provider ACK
    I-->>B: ACK processing success
```

Inside **one database transaction**:

```sql
BEGIN;

UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :productId;

-- Insert event only after confirming UPDATE affected exactly 1 record.
INSERT INTO outbox (
    event_id, event_type, tenant_id,
    aggregate_id, source_version, payload,
    created_at, publish_status
) VALUES (
    :eventId, 'ProductChanged', :tenantId,
    :productId, :newSourceVersion, :payload,
    CURRENT_TIMESTAMP, 'PENDING'
);

COMMIT;
```

This is **illustrative SQL**, not a complete production script. Applications must verify updated row counts, concurrent versions, `event_id` uniqueness, payload schema, and how `newSourceVersion` is obtained accurately inside the transaction. Any other state updates in the same database must join the same transaction per contract.

### Two Different ACKs

1. **Publisher receives broker ACK:** the broker accepted the event per broker durability/config. This **does not prove** caches were cleared.
2. **Consumer ACKs after processing:** the consumer finished invalidation/refresh within the systems it controls. It still **does not prove** offline Caffeine instances updated.

Because publishing and marking the outbox "sent" rarely share a distributed transaction with the broker, a publisher may emit successfully and crash before persisting status. On restart, it publishes the **same event again**—which is why consumers must be idempotent.

**Never remove recovery tracking before reaching the contracted milestone.** If only broker receipt is required, outbox rows may mark published upon broker ACK; if full cache convergence is needed, observe/reconcile on the consumer side instead of treating "published" as end-to-end completion.

## 5. Event Identity and Payload Design

Post-commit events should carry enough metadata for consumers to know **what changed**, **which version committed**, and **what scope to update**:

```json
{
  "eventId": "evt-7db0",
  "eventType": "ProductChanged",
  "schemaVersion": 1,
  "tenantId": "tenant-9",
  "productId": 42,
  "sourceVersion": 18,
  "committedAt": "2026-12-05T02:00:00Z"
}
```

This is an illustrative payload. Essential fields:

- **`eventId`:** immutable across publish/retry attempts of the same event; used as consumer dedup key where needed.
- **`tenantId` + `productId`:** uniquely locates the aggregate and prevents cross-tenant accidental deletes.
- **`sourceVersion`:** commit-ordered sequence **within the aggregate scope**; essential when consumers write values or block regressions.
- **`schemaVersion`:** tells consumers how to decode the event, distinct from source record versions.
- **`committedAt`:** useful for lag metrics, yet cross-service timestamps cannot provide strict global ordering under clock skew.

Distinguish **source record version**, **namespace generation**, and **event ID**. `eventId` detects duplicates, not version order. Across distinct products, `sourceVersion=18` on product A cannot be compared against `18` on product B.

When multiple projections need invalidation, events can describe the mutation type and let each cache's consumer compute its own key mappings—avoiding coupling Pricing to every key layout in Search, Cart, or Recommendations.

## 6. Idempotency: Deleting Keys Is Easier Than Writing Values

### 6.1. Repeated Invalidation

For a Redis key:

```redis
DEL price:v2:t9:42
DEL price:v2:t9:42
```

At the **key-absent** state, two `DEL` commands produce the same outcome as one when no writer intervenes. Repeated `cache.evict(key)` is similarly safe regarding entry removal.

Yet idempotency depends on context:

- If a stale event arrives after a reader loaded a **newer value**, repeated eviction deletes the new value, lowering hit ratio and adding origin load. It does not inject stale data, yet causes churn.
- If old and new events update **generation** pointers, **never `INCR` again** on redelivery; carry the committed generation and apply non-regression rules.
- When consumers fan out notifications to multiple Caffeine instances, handle notification repeats independently without assuming a Redis ACK covers all instances.

### 6.2. Repeated Value Updates

Greater danger arises when consumers run `SET` with payloads carried inside events:

```text
W1 COMMIT product42 version=18
W2 COMMIT product42 version=19

event v19 arrives first -> cache SET v19
event v18 arrives later -> cache SET v18   (WRONG: regression)
```

To update values safely, compare `incomingVersion` against a **trusted version reference** and write conditionally **atomically at the store**. Issuing `GET`, comparing in Java, and then `SET` is insufficient because another worker can interleave. Redis can use Lua scripts or appropriate CAS protocols; Caffeine uses per-key atomic compute operations within one JVM.

**Beware empty caches:** comparing `incomingVersion` solely against a currently cached value will not block v18 from being written after v19 was invalidated. Use **tombstones/minimum-version markers**, generation tokens, version floors, or coordination with the authoritative source; markers themselves require designed lifecycles and durability.

### 6.3. Event Deduplication Does Not Replace Version Guards

A consumer can store `processed(eventId)` to skip re-running the same event. Yet **two distinct events** for the same product can still arrive out of order, so deduplicating by event ID **does not prevent value regressions**.

Conversely, relying solely on `sourceVersion` to declare work finished also requires care: if one event updates multiple projections and only one succeeded, recording a global "done" watermark prematurely drops the remaining projections. Align the idempotency unit with the **protected side effect** (e.g., `consumer + eventId + projection`) or ensure replay continues until all required steps succeed.

## 7. Controlled Retries Without Causing Retry Storms

A tight "on error, retry forever immediately" loop can hurt source/cache systems worse than the initial failure. Classify post-commit errors:

| Error | Recoverability | Recommended Action |
| --- | --- | --- |
| Network timeout, Redis temporarily unreachable | Potentially transient | Retry with exponential backoff and jitter, time-bounded |
| Redis overloaded | Potentially transient, load-sensitive | Limit concurrency, backoff/circuit breaker; never pile on retries |
| Unrecognized event schema | Rarely self-healing | Route to quarantine/DLQ; fix schema or transform |
| Invalid key from mapping bug | Will not self-heal | Alert, patch code, replay after verification |
| Missing cache system permissions | Requires config/ACL fix | Alert and halt tight retries |
| Key absent during DEL | **Not an error** for eviction goals | Treat deletion as succeeded |
| Duplicate event already fully applied | Not an error | ACK per dedup/idempotency policy |

Bounded-retry pseudocode:

```text
process(event):
    if eventAlreadyFullyApplied(event.eventId):
        ackMessage()
        return

    try:
        applyIdempotentCacheEffect(event)
        markEventAppliedIfRequired(event.eventId)
        ackMessage()
    catch transientError:
        attempts = attempts + 1
        if withinRetryBudget(attempts, elapsedTime):
            retryAfter(backoffWithJitter(attempts))
        else:
            moveToRecoverableDeadLetter(event, errorContext)
            alertOperator()
    catch permanentError:
        moveToRecoverableDeadLetter(event, errorContext)
        alertOperator()
```

**Note on ACK when moving to DLQ:** ACK the original message **only after** the DLQ/recovery path has durably stored the event per contract. If that handoff cannot be guaranteed, use appropriate replay/offset mechanics so work is never dropped.

### Illustrative Backoff and Jitter

Suppose base delay is 200 ms, multiplier 2, cap 30 seconds:

\[
\operatorname{delay}(n) = \min(30\,000,\ 200\times 2^{n-1})\ \text{ms}
\]

Add jitter (such as full jitter between 0 and delay) so consumers do not retry in lockstep. Treat this merely as an **experimental baseline**: in real systems, tune retry budgets to freshness SLOs, broker throughput, and Redis capacity—bounding **attempt counts**, **total event age**, and **concurrent tasks**. Retrying after an ambiguous outcome must always stay safe via idempotency.

## 8. Reconciliation: Fixing Drift Even When Events Never Arrive

Retries handle **known errors where an event still exists to retry**. Yet if a write path omitted events, a past bug dropped data, or an offline Caffeine instance missed pub/sub, consumer retries alone are insufficient.

**Reconciliation** is a periodic or event-triggered process:

1. Identify the **authoritative source and comparison scope**.
2. Fetch trusted **version/generation watermarks** from the source.
3. Check samples or potentially drifted key sets within an explicit load budget.
4. Where the cache lags behind valid versions or uses an obsolete namespace, **evict** or refresh using regression guards.
5. Record detected drift, repaired items, remaining pending keys, and root causes.

```mermaid
flowchart TD
    A[Scheduled reconciliation / backlog alert] --> B[Read authoritative version source]
    B --> C[Select key/namespace/tenant scope to check]
    C --> D[Read cache metadata or sample]
    D --> E{Cache holds valid version?}
    E -->|Yes| F[No-op or record metric only]
    E -->|No| G[Conditional evict / refresh]
    G --> H[Bounded re-verification]
    H --> I[Emit metrics and report unresolved drift]
```

**Reconciliation differs from TTL:** an entry with 5 minutes remaining on its TTL can still be stale relative to the source; checking versions catches drift before TTL expires. TTL is a safety net, yet does not prove "never stale past TTL" if caches refill from lagging replicas or get overwritten after invalidation.

### Three Common Reconciliation Styles

| Approach | Best Suited For | Limitations |
| --- | --- | --- |
| **Sample cache–source versions** | Large caches wanting stale-rate estimates | Statistical confidence only; does not prove all drift fixed |
| **Scan changed aggregates via watermark/CDC** | Source has change logs/versions and known dependent keys | Needs checkpoint management, backfill, and projection mapping |
| **Namespace generation/version reconciliation** | One mutation impacts vast key sets | Switching generations causes broad misses, memory churn, and refill load |

Never blindly run `KEYS *` on production Redis or dump the entire database every minute to compare key by key. On large Redis clusters, bound load, use shard/node-scoped `SCAN` if truly needed, and remember `SCAN` is non-atomic and can encounter mid-scan mutations. Many systems are better off reconciling **from changed-aggregate logs** rather than scanning the entire cache.

## 9. Maintaining Reconciliation Checkpoints and Watermarks

To repair missed events across an interval, systems can track `sourceVersion`, commit sequence, CDC offsets, or outbox checkpoints.

Example:

```text
lastReconciledCommitSequence = 1500
source changed records:
  seq=1501 product42 version18
  seq=1502 product77 version6
  seq=1503 product42 version19
```

Reconciliation must process **all eligible committed records** in scope and never "advance the checkpoint" past unfinished work:

- If `seq=1502` fails yet the checkpoint advances to 1503, product77's event can be lost permanently.
- If the checkpoint persists after executing cache effects, a crash can cause re-execution; cache effects must stay idempotent.
- When keys have independent versions, never confuse per-aggregate `productVersion` with global **commit sequence**. Some sequences are meaningful only per aggregate.
- With CDC, verify log replay capability and retention policies; a consumer stopped past retention needs **backfill/reconciliation**.

Checkpoints belong in storage matching recovery needs—not merely Caffeine process RAM. When multiple workers handle partitions, track checkpoints per partition or via mechanisms guaranteeing zero skipped events.

## 10. Spring Example: Writing Source and Outbox Together

Assume the application has repositories incrementing `sourceVersion` in the DB and persisting outbox records. Symbols like `ProductRepository`, `OutboxRepository`, and `ProductChangeCommand` are application-defined abstractions; the example focuses on **transaction boundaries**.

```java
record ProductChanged(
    String eventId,
    String tenantId,
    long productId,
    long sourceVersion
) {}

@Service
public class ProductWriteService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriteService(
            ProductRepository products,
            OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void changePrice(
            String tenantId, long productId, BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        // Repository executes UPDATE and returns new sourceVersion determined
        // inside transaction; throws if record does not exist.
        long newVersion = products.updatePriceAndBumpVersion(
            tenantId, productId, newPrice);

        ProductChanged event = new ProductChanged(
            UUID.randomUUID().toString(),
            tenantId, productId, newVersion
        );
        outbox.insertPending(event);
        // Spring transaction manager commits both data and outbox
        // when the method finishes normally and commit succeeds.
    }
}
```

Key notes:

1. `outbox.insertPending` must share the **same transaction and database** as `products.updatePriceAndBumpVersion`. Writing to another system outside the transaction reopens the event-loss window.
2. Self-invocation inside the same bean bypassing the Spring proxy can stop `@Transactional` from taking effect.
3. Generating a new UUID on each **retry of the business method** does not make the business command idempotent. Where clients retry, use a command/idempotency key with unique constraints or command deduplication.
4. Normal Java method return alone is not proof; the transaction interceptor still has to commit. If commit fails, the API must not report the event as committed.
5. If mutations occur via batch jobs or out-of-band SQL outside this service, ensure those write paths also emit events or are covered by CDC.

### Decoupled Publisher and Consumer

A publisher reads `PENDING` outbox rows, claims with proper concurrency controls, publishes **the exact same event ID**, and marks published **after broker ACK**. If it publishes and crashes before marking, duplicate delivery occurs—which must be accepted as normal.

The consumer receives `ProductChanged` and applies cache effects:

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    public void onMessage(ProductChanged event) {
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("productById"),
            "Cache productById is not configured"
        );

        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);

        // Broker ACK should happen only after the system confirms
        // required effects succeeded per contract.
        // If evict times out or fails, let the consumer adapter retry.
    }
}
```

**Never assume `Cache.evict` deletes simultaneously across all instances.** With Redis, eviction hits the remote provider over the network; with Caffeine, it affects only the local JVM. For L1/L2 caches, add fan-out or version/generation checks so other instances do not keep hitting stale entries. This illustrative code omits broker listener/ACK wiring, outbox schemas, key maps, and retry controls—these two classes alone are not a runnable standalone app.

## 11. When Writing New Values Instead of Evict-Only

In **cache-aside**, deleting keys post-commit is usually easier to keep correct than **pushing event payloads directly into cache**. Because stale events can arrive late, unconditional `SET` regresses versions.

If adopting *write-through* or event-driven materialized projections, enforce:

```text
apply(event):
    validate schema + tenant
    if event.sourceVersion < authoritativeMinimumVersion:
        ignore stale payload (or verify at source)
    else:
        atomically update only if incoming version is newer
```

Additional safeguards:

- **Version comparison must be atomic** at the value store; use Redis Lua/CAS or suitable atomic APIs, never separate GET + SET.
- When the cache lacks a value, you still need a **version floor**: a v18 event may arrive after v19 evicted the entry, so "cache empty" does not authorize writing v18.
- Some events **do not carry full data**, signaling only that an entity changed; refreshing must read a fresh source and account for replica lag.
- If v18/v19 events carry non-commutative deltas (e.g., increments/decrements), never apply blindly in arrival order; enforce ordering, deduplication, and authoritative source checks.
- When using **namespace generations**, advance the generation pointer using committed versions with non-regression checks, never `INCR` per delivery attempt.

For checkout pricing, inventory, or access permissions, caching still does not replace source operations backed by appropriate transaction guarantees.

## 12. Multi-Tier Caches During Reconciliation

Example architecture:

```text
Client -> Caffeine L1 instances A/B/C -> Redis L2 -> Pricing database
```

| Where Drift Can Occur | Cause | Detection / Repair |
| --- | --- | --- |
| **Caffeine L1 A** | A missed event or loaded pre-commit | Durable fan-out, L1 TTL, version watermark |
| **Caffeine L1 B** | B was down when pub/sub fired | On-start/reconnect generation/version reconciliation |
| **Redis L2** | Timeout or failed evict | Retry/backoff, version reconciliation, TTL |
| **Source read replica** | Replica lag after primary commit | Read primary when fresh version required or bounded wait |
| **Publisher/broker** | Backlog or redelivered events | Monitor outbox pending and consumer lag/offsets |
| **Dependent projection caches** | Product price changed while lists/carts were not invalidated | Dependency mapping, domain events, namespace reconciliation |

**Reconciling L2 alone does not prove L1 is accurate.** Because L1 answers hits before checking Redis, fresh Redis does not stop B from serving stale values. When implementing multi-instance invalidation events, state clearly what consumer ACK means: shared cache cleared, notification sent to instances, or acknowledgment received from every active instance?

A durable event bus lets consumers catch up after restarts, yet **newly started or reconnecting instances** still need synced generation state; avoid holding local caches indefinitely after extended disconnects.

## 13. Do Not Rely Solely on TTL to "Self-Heal"

TTLs are a secondary defense when invalidation fails. For example, a 5-minute Redis L2 TTL and 30-second Caffeine L1 TTL limit how long physical copies stay valid per provider. Still:

- If a reader **reloads a stale value from a lagging replica**, a fresh TTL starts on stale source data.
- Under **expire-after-access**, every read extends entry lifetime, removing any hard bound since source mutation.
- With **stale-while-revalidate/stale-if-error**, read paths can serve stale entries under policies beyond physical TTL.
- For keys sensitive to **permission revocation**, you cannot casually "just wait for TTL" when security policies mandate faster enforcement.

**Anchor freshness to the source** via versions, checkpoints, lag tracking, and staleness contracts; never infer from TTL alone that "every cache is accurate after N seconds."

## 14. Preventing Cache Stampedes During Bulk Replays

Suppose the broker recovers from a 10-minute outage and replays 100,000 invalidation events. If every event deletes a key, many hot keys miss simultaneously, slamming the database or search service.

Mitigations:

1. **Coalesce duplicate events per aggregate** where contract permits; one evict after multiple updates on the same key may suffice, provided changes affecting other projections are not skipped.
2. **Bound consumer concurrency/rate:** prevent retries and replays from sweeping all keys at once while monitoring lag.
3. **Single-flight for read-through/cache-aside:** concurrent misses on one key should share origin loads within appropriate scope.
4. **Batch loads and backpressure:** group missed keys into bounded origin queries instead of N+1 storms or unbounded parallel queries.
5. **Selective warm-up:** after mass invalidation, warm only hot keys rather than every historical key.
6. **Admission/eviction:** avoid stuffing one-hit keys or oversized values into RAM during recovery.
7. **Version tracking:** when replaying many old events, skip needless churn if evidence shows the cache already holds a valid newer version.

Note that throttling invalidations **must never drop mandatory updates**. If cache entries must be revoked immediately due to revoked permissions, delaying replay to protect QPS may be unacceptable; verify permissions directly against the authoritative source.

## 15. Designing Reconciliation by Criticality Tier

Tiered approach:

| Tier | Typical Requirement | Solution |
| --- | --- | --- |
| **Catalog descriptions** | Short staleness tolerated | Outbox + retries, TTL, sampling reconciliation |
| **Display prices** | Needs relatively fresh values with lag SLO | Outbox/CDC, commit-to-evict tracking, version reconciliation |
| **Checkout prices** | Cannot make decisions on wrong cached price | Verify/commit at authoritative Pricing service |
| **Balances/ledgers** | Must never lose ACKed writes per source policy | Authoritative source transactions; cache is advisory only |
| **Access permissions** | Revoked within strict security/business window | Decision path verifies compliant source; invalidate/bypass |

When scheduling reconciliation, answer:

- Can you scan **all changed aggregates** by commit sequence, or only sample caches?
- How quickly must a **lost event** be detected and repaired?
- When reconciliation finds a version mismatch while Redis lacks the key, must it refresh or just confirm the cache miss is already safe?
- During source outages, is serving stale entries allowed, and for how long?
- How much reconciliation QPS and how many key scans per batch can each tenant/namespace tolerate?

Reconciliation exists to **restore correctness per contract**, not to act as a massive unbounded job that crashes the source during incidents.

## 16. Metric Suite for Retries, Idempotency, and Reconciliation

| Metric | What to Know |
| --- | --- |
| `outbox_pending_count`, `oldest_pending_age` | Are emission intents stuck too long after commit? |
| `publisher_attempts/retries/failures` | Is the broker accepting events smoothly? |
| `consumer_delivery_count`, `duplicate_event_count` | How frequent are redeliveries and how effective is dedup? |
| `cache_invalidation_attempts/failures` | Are Redis/L1 evicts failing, timing out, or ambiguous? |
| `retry_attempts_by_reason`, `retry_queue_age` | Transient faults or permanent bugs? Are retries causing storms? |
| `dlq_size`, `oldest_dlq_event_age` | Are unresolved events approaching SLO limits? |
| `commit_to_invalidation_lag_ms` | How long from commit until affected caches converge? |
| `reconciliation_scanned/checked/repaired` | How much did reconciliation inspect and fix? |
| `version_mismatch_rate` | Share of cache/samples older than trusted source |
| `source_qps`, `source_latency_p95/p99` | Are retries/evicts/refills overloading the source? |
| `cache_hit_ratio`, `evictions`, `memory_used` | Churn and memory footprint during replays |
| `post_commit_unresolved_age` | Maximum age of committed updates lacking confirmed processing per contract |

**Distinguish two metrics:**

- **Event delivered/ACKed:** proves broker/consumer protocol milestones.
- **Cache/source version mismatch:** proves **reconciled** data divergence, usually over samples or aggregate sets.

Never claim all caches are accurate solely because `outbox_pending_count=0`. Sampled reconciliation can miss rare bugs, so state measurement scope and confidence explicitly. Avoid placing `eventId`, `productId`, or full cache keys into metric labels to prevent cardinality explosion; use sampled logs/traces and group by namespace/error category.

`commit_to_invalidation` latency must specify **the measurement endpoint**: Redis evicted, all L1 instances notified, or read paths no longer returning old versions. These levels differ and must be distinguished in SLO reports.

## 17. Testing Failures and Retries

Critical tests must **control timing** of commit, publish, ACK, cache effects, and crashes; sequential "UPDATE then GET" runs are not enough.

| Test | Forced Scenario | Expected Outcome |
| --- | --- | --- |
| **Rollback** | DB update then roll back | No committed outbox event or invalidation as a successful change |
| **Crash after commit** | DB commits, stop API before callback | Outbox preserves committed intent; publisher resumes after restart |
| **Ambiguous publish timeout** | Broker received yet publisher lost ACK | Event re-publishes with same `eventId`; consumer handles duplicate |
| **Crash before marking published** | Broker ACKed yet DB outbox unchanged | Re-publishes after restart; no lost event |
| **Duplicate DEL** | Deliver same event twice | Cache stays valid per evict goal; no business corruption |
| **Redis timeout after DEL** | DEL executed yet response lost | Retry does not reintroduce stale data |
| **Out-of-order events** | v19 arrives before v18 | v18 never overwrites v19 |
| **Empty cache key** | v19 evicted, then v18 event arrives | Empty key is never taken as permission to write v18 |
| **DLQ** | Permanently invalid event schema | Event preserved in recovery path, alerted, replayable |
| **Mid-batch checkpoint failure** | One event in batch fails | Checkpoint never skips past unprocessed event |
| **Read-fill race** | Reader loads v18, writer commits v19/evicts, reader puts v18 | Blocked by version/generation or bounded staleness proved |
| **Multi-instance Caffeine** | Instance B offline while A processes event | B reconciles/catches up on return or never serves stale past contract |
| **Replay storm** | Replay 100,000 events simultaneously | Consumer and source enforce rate/concurrency limits |
| **Client command retry** | DB commits yet HTTP response drops | No duplicate business mutation when API promises idempotency |
| **Lagging source replica** | Cache miss post-commit while loader reads old version | Old version never stored as meeting newer milestone if forbidden |

### Timeline Test for Retry After Timeout

```text
Given:
    DB.product42 = version 18
    Redis.product42 = version 17
    Outbox contains ProductChanged(eventId=E, version=18)

When:
    Consumer sends DEL and Redis executes it
    Network drops DEL response
    Consumer retries the same event E

Then:
    Redis key remains absent after repeated DEL
    Consumer can ACK after the operation is considered complete
    Source remains version 18
    No duplicate business UPDATE has happened
```

If a reader happened to load version 18 between the two `DEL`s, the retried `DEL` clears a **valid entry unnecessarily**; tests should also measure extra misses/refills. Never describe that as "system-wide idempotency" when concurrent actors interleave.

## 18. Hands-On Exercise: Interrupted Post-Commit Pipeline

A Pricing service runs three instances. PostgreSQL is the authoritative source; Redis L2 caches display prices with a 5-minute TTL, and each instance has Caffeine L1 with a 30-second TTL. An outbox publisher emits `PriceChanged(eventId, tenantId, productId, version)` and consumers delete price keys. Orders lock prices via the Pricing source, never via display caches.

**Scenario:**

1. Pricing commits a product 42 price change from `v17` to `v18` and inserts `E18` into the outbox.
2. The publisher sends `E18` to the broker yet crashes **before marking the outbox published**.
3. The first consumer receives `E18`, executes Redis `DEL` successfully, yet **the response drops**.
4. The publisher recovers and resends `E18`; the consumer retries invalidation.
5. Next, Pricing commits `v19`, yet due to a slow worker, a consumer receives `E19` **before** `E18` on another replay branch.
6. Instance B was offline throughout and then restarts.

**Requirements:**

1. Explain why the outbox must share the **same transaction** as the update and why `E18` can appear multiple times without being a broker bug.
2. Distinguish **publish ACK** from **cache-processing ACK**. At step 3, does a dropped `DEL` response prove the key still exists?
3. Explain why retrying `DEL` on the same key is generally safer than sending `SET` with a value from `E18`.
4. Propose how the consumer stops `E18` from overwriting `v19` if value updates were used instead of evicts.
5. Specify retry deadlines, backoff/jitter, concurrency limits, and DLQ states; define when an event must not be ACKed/marked done.
6. For instance B, what mechanism keeps it from serving old L1 values upon return? Is Redis eviction alone sufficient?
7. Design a version reconciliation pass over products changed since a checkpoint; state how to avoid skipping events on batch failures.
8. List at least seven metrics detecting outbox backlogs, invalidation errors, duplicate events, version mismatches, memory, and origin QPS.
9. If a client times out after Pricing commits `v19` and retries the price-update request, does event deduplication prevent re-executing the business command? What must be added at the API?

**Hint:** Outbox can duplicate publishes on crashes after broker ACK; consumers tolerate repeats and ACK after appropriate effects. Repeated Redis `DEL` does not reintroduce old prices, yet can add misses if a fresh value loaded in between. Old events used for `SET` must obey version rules even on empty keys. B's L1 needs sync/reconciliation; source reconciliation by version/checkpoint catches drift even when event pipelines fail.

## 19. Pre-Production Checklist

- [ ] Authoritative source and business **commit** point are clearly defined.
- [ ] Separated retries for **business commands**, **event publishing**, and **cache effects**.
- [ ] Command idempotency exists where clients can resend non-idempotent writes.
- [ ] Outbox persists in the same transaction as source updates; `eventId` stays stable across retries.
- [ ] Publishers mark published only after broker ACK per contract; understand published does not prove cache convergence.
- [ ] Consumers tolerate at-least-once/duplicate delivery and ACK only after required effects complete.
- [ ] Repeated evicts behave acceptably; value updates enforce atomic ordering/`sourceVersion` guards.
- [ ] Empty cache keys are never treated as proof an old event may write.
- [ ] Retry budgets, exponential backoff, jitter, concurrency limits, and durable DLQ/replay paths are configured.
- [ ] Checkpoints/offsets never skip incomplete events when zero loss is required.
- [ ] Version/commit-sequence or sampling reconciliation exists rather than relying solely on TTL.
- [ ] Invalidation/reconciliation covers Redis, multi-instance Caffeine, and dependent projections.
- [ ] Under lagging replicas or read-fill races, stale versions never enter cache violating the contract.
- [ ] Replay/batch invalidations cap origin load and protect against cache stampedes.
- [ ] Test rollbacks, post-commit crashes, ambiguous timeouts, duplicate/out-of-order events, DLQ, and multi-instance flows.
- [ ] Monitor outbox age, consumer lag, retries/DLQ, version mismatches, staleness, latency, origin QPS, and memory.

## Conclusion

**Updating caches after commit is a process that can fail independently of the source transaction.** Ensuring data converges eventually without breaking business rules requires **safe replay**, **bounded retries**, and **authoritative reconciliation**. Transactional outbox preserves post-commit intent; `eventId` and idempotency handle duplicate delivery; `sourceVersion` and conditional writes prevent regressions; retry/backoff/DLQ manage extended failures; and reconciliation catches drift when notifications are missed. Caffeine, Redis, and Spring Cache execute copy operations rather than replacing source commit boundaries. Ultimate effectiveness must be proved via freshness, latency, origin load, recoverability, and capacity budgets.
