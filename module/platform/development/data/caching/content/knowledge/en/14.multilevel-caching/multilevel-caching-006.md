# Handling Processes That Miss Invalidation Events

## 1. Scenario: Redis Is Fresh, Yet One JVM Still Serves Stale Data

In the **Multilevel Caching** chapter of **DATA_CACHING**, caching cuts latency and source load while requiring strict control over **correctness, freshness, and capacity**. A common architecture includes:

- **L1 — Caffeine:** in-memory cache **per JVM**, offering ultra-low read latency without automatic synchronization across JVMs.
- **L2 — Redis:** cache shared across application instances, typically configured with TTLs and `maxmemory` limits.
- **Database:** authoritative data store where write transactions commit.
- **Event channel:** notifies instances that a key or key group changed and must be invalidated.

Suppose three Spring Boot instances—A, B, and C—all cached product 42 as "Keyboard A" in Caffeine L1. Writer A renames it to "Keyboard B" and commits to the database. Redis L2 deletes the key properly, while B disconnects from the notification channel for a few seconds.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Database
    participant R as Redis L2
    participant E as Invalidation channel
    participant B as JVM B / Caffeine L1
    W->>DB: UPDATE Product 42, COMMIT revision 12
    W->>R: EVICT Product 42
    W->>E: Publish ProductChanged(42, rev12)
    Note over B: B disconnects, misses event
    E--xB: Invalidation missed
    B->>B: GET Product 42 -> L1 HIT revision 11
    Note over B: Serves stale data even though Redis L2 was evicted
~~~

**Core problem:** a process that missed events **cannot assume its L1 cache is valid simply because the connection just came back**. Every L1 hit bypasses Redis and the database, so L2 invalidation cannot rescue stale entries sitting in B's memory.

This lesson answers: how do we detect an out-of-sync JVM, handle L1 while disconnected, recover cleanly on reconnect, avoid creating a second gap during recovery, and verify consistency without losing all multilevel caching benefits?

### Learning Objectives

After this lesson, you will be able to:

1. Describe exact invalidation scopes across L1, L2, and source; spot paths where events are dropped.
2. Contrast **Redis Pub/Sub**, **replayable** streams/brokers, backup TTLs, and **revision/generation checks**.
3. Design an **L1 coherence gate**: stop trusting old L1 entries whenever full invalidation delivery is uncertain.
4. Recover processes via offset replay or version reconciliation, handling retention gaps and out-of-order events.
5. Solve stale-fill races, retries, stampedes, and key-group events across multi-instance clusters.
6. Measure stale duration, recovery lag, per-tier hit rates, DB QPS, Redis memory, and API p95/p99.

## 2. Distinguishing Data State Across Tiers

Caffeine L1, Redis L2, and the database have **distinct** lifetimes and invalidation mechanisms. No automatic ACID transaction binds all three tiers into an atomic unit.

| Component | Sharing Scope | When One Instance Calls Evict | Condition for Serving Correct Data |
| --- | --- | --- | --- |
| Database | Authoritative source, transactional | Unaffected by cache eviction | Reads committed version under proper isolation/consistency |
| Redis L2 | Shared across permitted JVMs/apps | Redis key deleted if command succeeds | Valid key/TTL/revision and no stale repopulation |
| Caffeine L1 of A | JVM A only | Entry cleared only if A actually evicts | No stale entry exceeding freshness contract |
| Caffeine L1 of B | JVM B only | **Not automatically cleared** when A evicts | B receives invalidation or re-verifies freshness |
| Browser/CDN (if present) | Outside application | Unaffected by Redis/Caffeine evictions | Needs dedicated HTTP cache policy/invalidation |

If writer A calls `cacheManager.getCache("productSummary").evict(key)` on A's Caffeine cache manager, only **A's Caffeine** is affected. Calling it on `RedisCacheManager` clears Redis, yet **Caffeine on B and C can retain stale entries**. Always know which manager/adapter owns which tier.

In **Spring Cache**, `CompositeCacheManager` **does not build** an L1 → L2 → DB read path or broadcast invalidations across instances. True two-tier behavior requires a dedicated adapter/service or a verified library covering read-through, population, TTLs, and fan-out.

### 2.1. L1 TTL Does Not Guarantee Immediate Cluster Synchronization

Suppose Redis L2 has a 120s TTL and Caffeine L1 has `expireAfterWrite(15s)`. When B misses a notification, L1 may keep serving the stale entry for the remainder of its TTL. Once expired, B queries Redis; if Redis evicted properly and the source load is consistent, B gets fresh data.

Understand the limits:

- **15 seconds counts from L1 write**, not from DB commit. If L1 reloads stale data from L2 or a lagging replica without revision checks, staleness extends further.
- `expireAfterAccess` resets on continuous hits and is unsuitable as the sole **data age limit** for hot keys.
- TTL only dampens missed-event exposure; it never replaces authorization checks or strict freshness for transactional pricing/inventory.
- Caffeine may evict early for capacity; unexpected eviction does not prove an event was received.

A **freshness contract** must declare how long users may observe stale data and how the system behaves when versions cannot be verified.

## 3. How Do Processes Miss Invalidation Events?

Event loss involves far more than "JVM shut down."

| Cause | What Happens | Why It Is Easily Missed |
| --- | --- | --- |
| Redis Pub/Sub disconnect | B misses messages while offline | Pub/Sub does not retain history for absent subscribers |
| Network partition while API B stays up | B keeps serving stale L1 hits | Successful requests keep HTTP health checks green |
| GC pause / blocked event loop | Consumer lags; buffers may drop | Propagation lag stays hidden if API metrics only track hits |
| Listener throws exception | Key eviction fails or message errors out | Swallowed errors make the system think processing succeeded |
| Consumer ACKs too early | Offset advances before L1 eviction finishes | Replay from new offset skips unapplied events |
| Restart / rolling deploy | New process starts with empty L1, event stream state unclear | Cannot assume lower tiers are fresh automatically |
| Stream read past retention | Older events trimmed/deleted | Cannot replay lost history |
| Shared consumer group across JVMs | Each event goes to **one** group member | Mistaking work queue for broadcast leaves B/C unnotified |
| Event lost right after DB commit | Event never persisted reliably | Even replayable brokers cannot recover unpublished messages |

There is also **wrong key or missing group dependencies**: the listener receives the event, evicts the detail key, and forgets list/search keys. That is an *invalidation scope* bug rather than message loss, yet users see the same symptom: stale data.

### 3.1. Redis Pub/Sub Is Live Delivery, Not Event History

Example:

~~~text
PUBLISH cache:invalidate '{"tenant":"t17","product":42,"revision":12}'
SUBSCRIBE cache:invalidate
~~~

A subscriber only receives messages while **actively subscribed and connected**. If B disconnects during `PUBLISH`, Redis keeps no replay cursor or ACK for that Pub/Sub message. Resubscribing does **not** make Redis redeliver missed notifications.

Thus, Pub/Sub works as a **fast-path accelerator**, yet recovering missed events across disconnects requires durable history, a trusted revision/generation authority, or safe L1 clearing on reconnect within acceptable staleness.

## 4. Process States: Trust L1 Only When Synchronization Is Proven

One design attaches an explicit **coherence state** to each process:

~~~text
STARTING      : JVM just booted; L1 is not yet trusted.
READY         : Subscription/replay/revision verified per policy.
SUSPECT       : Disconnect, lag exceeding SLO, apply failure, or gap detected.
CATCHING_UP   : Replaying / reconciling / clearing L1 to recover.
DEGRADED      : Unable to verify state; use safe read path or controlled errors.
~~~

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> CATCHING_UP: Initialize channel and sync
    CATCHING_UP --> READY: Sync checkpoint verified
    READY --> SUSPECT: Disconnect / gap / lag / apply failed
    SUSPECT --> CATCHING_UP: Replay or reconciliation possible
    SUSPECT --> DEGRADED: State unverifiable
    DEGRADED --> CATCHING_UP: Verification source recovers
    READY --> [*]: Process shutdown
~~~

**Golden rule:** in `SUSPECT`, `CATCHING_UP`, and `DEGRADED`, **never trust old L1 hits as fresh**. Bypass L1 to read Redis L2 (if trustworthy) or a sufficiently fresh source per policy. If fallback risks overloading the DB, enforce timeouts, bulkheads, rate limits, and concurrency caps rather than routing all traffic blindly to the source.

### 4.1. Detecting Disconnects Is Not Instantaneous

A lag often exists between a network failure and the Redis/broker client reporting a disconnect. Meanwhile, the process still believes it is `READY`. To shrink this blind spot:

- Monitor real consumer connection status, heartbeats, and **timestamp of latest confirmed event/heartbeat**.
- For durable streams, track consumer lag and publish-to-apply latency.
- For strict freshness data, verify watermarks/revisions at a reliable source as needed rather than waiting solely for disconnect alerts.
- Define maximum tolerable lag and behavior when verification fails.

Never treat "no messages for 5 minutes" as proof of dropped events—there may simply have been zero mutations. Rely on heartbeats/checkpoints or channel health checks rather than raw message counts.

## 5. Strategy A: Clear L1 When Connectivity Is Suspect or Restored

This is a simple baseline when L1 is relatively small and **Redis L2 freshness is properly managed**:

1. As soon as invalidation reception is in doubt, **close the L1 trust gate**.
2. Invalidate existing L1 entries; use a bounded fallback read path while out of sync.
3. Once connectivity and sync preconditions recover, reopen L1 only after confirming no unresolved gaps remain.
4. Let L1 warm gradually from traffic rather than preloading the whole hot set at once.

~~~text
On disconnect:
    l1Ready = false
    l1Fence += 1
    l1.invalidateAll()
    readPath = L2_OR_TRUSTED_SOURCE_WITH_LIMITS

On reconnect:
    establishReliableSubscriptionOrVersionBarrier()
    reconcileAnyGapOrClearAgain()
    verifyL2IsAcceptable()
    l1Fence += 1
    l1.invalidateAll()
    l1Ready = true
~~~

**Ordering warning:** calling `invalidateAll` **before** re-subscribing to Pub/Sub allows an event to arrive **between** the two steps and go missed again. For Pub/Sub + clear, establish a confirmed subscription **before** finalizing the clear and opening the gate, ensuring listeners buffer or apply incoming events during transition. Designs using durable streams or trusted source revisions are easier to prove than relying purely on subscribe timing.

Also, a loader started **before** the clear can finish **after** the clear and refill L1 with stale data. That is why a **fence/generation** or guarded put is essential—not just `invalidateAll()`.

### Trade-Offs

| Benefit | Trade-Off |
| --- | --- |
| No need to know which specific keys were missed once safely cleared | Loses all L1 hits; Redis/DB load rises |
| Simple recovery logic for small L1 caches | Risk of post-reconnect stampedes |
| Easy to implement with Caffeine `invalidateAll` | Does not fix stale L2, pre-broker lost events, or stale fills |
| L1 TTL provides fallback bound while disconnect goes undetected | No instant stale cap without revision checks |

This strategy **is not a strong consistency guarantee**. It is a risk-reduction pattern suitable when freshness SLOs tolerate detection and recovery delays.

## 6. Strategy B: Persist Events and Replay from Last Applied Offset

If every instance must receive all invalidations across short outages, use a **replayable, checkpointed** history: Redis Streams, Kafka, or an equivalent broker with adequate retention and ACKs.

Example event:

~~~json
{
  "eventId": "f13877e0-e296-45be-9bfd-fcd7f1c26f01",
  "eventType": "ProductMoved",
  "schemaVersion": 1,
  "tenantId": "t17",
  "productId": 42,
  "productRevision": 12,
  "oldCategoryId": 7,
  "newCategoryId": 9,
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

Consumers must track **up to which offset effects were actually applied**, not merely "which message was read." In a simple loop:

~~~text
lastAppliedOffset = durableCheckpoint(instanceOrSubscription)

loop:
    events = stream.readAfter(lastAppliedOffset)

    for event in events:
        validateSchemaAndScope(event)
        invalidateL2IfThisConsumerOwnsThatResponsibility(event)
        invalidateL1AndAffectedGroups(event)
        persistCheckpointAfterRequiredEffects(event.offset)
        lastAppliedOffset = event.offset
~~~

If a process crashes after evicting and before checkpointing, events may be reprocessed. **Per-key eviction should be idempotent** so replay is safe. If handlers run `INCR generation`, duplicate events can bump generations needlessly; either deduplicate atomically with side effects or use persistent source-issued revisions.

### 6.1. Redis Streams Is Not Redis Pub/Sub

Redis Streams stores an append-only log allowing consumers to read from specific IDs within retention:

~~~text
XADD cache:invalidations * eventId e-12 tenant t17 productId 42 revision 12
XREAD COUNT 100 BLOCK 5000 STREAMS cache:invalidations 0-0
~~~

`0-0` here only illustrates **reading from the start of the stream**. Production must resume from saved checkpoints and configure retention; reading from `0-0` on huge streams is prohibitively expensive. `XREAD` with per-reader cursors lets every JVM read the shared history, whereas `XREADGROUP` inside **one consumer group** distributes messages across consumers for work-sharing—**it does not broadcast each message to all JVMs**.

Kafka behaves the same way: consumers in **one group** divide partitions rather than delivering every invalidation to every JVM. To notify every L1, configure **per-instance subscriptions, unique groups, or an internal fan-out layer**, budgeting retention/cursor overhead per instance. Where instances churn constantly, starting fresh JVMs with empty L1s and revision barriers is often simpler than replaying history for dead ephemeral instances.

### 6.2. Replay Must Avoid Creating a "Second Gap"

Recovery flow on a durable stream:

1. Close the L1 read gate; mark `CATCHING_UP` and record the last **applied** offset.
2. Restart the consumer on the **same stream** from the checkpoint offset; never skip straight to `latest` just to catch up faster.
3. Apply idempotent invalidations, validating schema, keys, and dependent groups; checkpoint only after required effects complete.
4. Consume up to a stream **barrier/high-watermark** and prove all events prior to the barrier are applied.
5. Clear/validate L1 per policy, fence out in-flight loaders, then reopen L1; **the consumer must keep processing live events continuously** with no gap between replay and live tailing.
6. If replay is impossible due to trimmed events, lost offsets, or unclear scope, fall back to **full L1 invalidation + source version reconciliation** rather than pretending sync succeeded.

High-watermarks must match **exact stream/partition boundaries**; a single "max offset" cannot represent multi-partition progress in Kafka, where every partition tracks its own offset. Any barrier must guarantee events are applied before L1 hits resume.

A clean implementation **keeps L1 disabled throughout replay**; once past the barrier, reset/verify local state and reopen. Messages arriving as the gate opens must flow through the exact same ordered listener/cache synchronization without subscribe/replay gaps.

### 6.3. Handling Retention Gaps

If an instance stays offline past broker retention, older messages are deleted. Never assume "caught up" just because polling returns empty. You must:

- Detect when the checkpoint falls **outside retained history** or the broker rejects the offset as invalid.
- Clear L1 and reconcile against a trusted revision/generation authority; verify L2 was independently invalidated.
- For critical data, route reads to a sufficiently fresh source until recovery is verified.
- Emit `replay_gap_detected_total` and alert rather than silently resuming cache hits.

## 7. Strategy C: Trusted Revision/Generation Instead of Relying on Every Event

Alternatively, each record or key group carries an authoritative **revision/generation**. Readers accept L1 hits only when the entry matches the currently accepted version.

Example:

~~~text
authoritativeVersion(product:t17:42) = 12

L1 entry:
  key = product:t17:42
  version = 11
  value = "Keyboard A"

Reader checks version:
  11 < 12 -> L1 entry invalid, skip and reload
~~~

A variant embeds version directly in the key:

~~~text
product-summary:v2:tenant=t17:id=42:rev=12
~~~

A task loading rev 11 can only write to namespace rev 11, never polluting rev 12. However, the reader **must obtain revision 12 from a sufficiently fresh source**. If the revision itself is cached stale in L1 and events are missed, the problem persists.

### 7.1. Where to Keep the Version/Watermark

Revisions can live in the database or in Redis if Redis is reliably maintained and updated on DB mutations. Differences:

| Check Location | Benefit | Cost / Risk |
| --- | --- | --- |
| Source DB | Revision commits atomically with data | Hitting DB every time negates L1 benefits |
| Protected Redis version key | Faster than DB queries | Still costs an RTT; must handle DB→Redis crashes and Redis failover/eviction |
| Local version cache synced via events | Ultra-fast hits | Missed events leave local revisions stale too |
| Group-level revision | One version guards many list/search keys | One update invalidates a wide group, raising misses/churn |

**Never rely on Redis version keys that can be arbitrarily evicted or reset** if correctness depends on them. A version counter resetting to a prior value introduces **ABA** hazards: an old loader sees a matching token and writes stale data. Use non-reusable revisions, Redis restart recovery plans, and a durable authoritative source.

### 7.2. L1 Revalidation Frequency

Checking revisions in Redis **on every L1 hit** catches updates without waiting for Pub/Sub, yet adds one network RTT per request, eroding L1 latency gains. Revalidating every 5 seconds accepts a **potential staleness window** spanning check interval, version propagation lag, and DB commit timing.

A hybrid design:

- Use Pub/Sub or streams for **fast eviction** under normal operation.
- Keep short L1 TTLs or **explicitly bounded** periodic revision checks.
- When consumers disconnect or revision checks fail, close L1 and fall back safely.
- Use generation/guarded puts so pre-invalidation loaders cannot write post-invalidation.

Maximum staleness can only be stated after accounting for **every gap**: commit→version update, version update→reader check, disconnects, and read replica lag. Simply setting "5-second TTL" does not prove a 5-second SLO.

## 8. Java Pattern: L1 Coherence Gate and Single-JVM Stale-Fill Defense

This example illustrates **distrusting L1 once out of sync** while using a local `fence` to reject loads started prior to an invalidation. It assumes an injected Caffeine `Cache<String, ProductView>` and omits broker client setup.

~~~java
import com.github.benmanes.caffeine.cache.Cache;

public final class L1CoherenceGate {
    private final Object mutex = new Object();
    private final Cache<String, ProductView> l1;

    private long fence = 0;
    private boolean ready = false; // Fresh startup: sync not yet verified.

    public L1CoherenceGate(Cache<String, ProductView> l1) {
        this.l1 = l1;
    }

    public ProductView getIfTrusted(String key) {
        synchronized (mutex) {
            if (!ready) return null;
            return l1.getIfPresent(key);
        }
    }

    public long captureFence() {
        synchronized (mutex) {
            return fence;
        }
    }

    public boolean putIfStillTrusted(
            String key, long observedFence, ProductView loaded) {
        synchronized (mutex) {
            if (!ready || observedFence != fence) {
                return false; // Stale loader: do not populate L1.
            }
            l1.put(key, loaded);
            return true;
        }
    }

    public void onInvalidation(String key) {
        synchronized (mutex) {
            fence++;
            l1.invalidate(key);
        }
    }

    public void onConnectionLost() {
        synchronized (mutex) {
            ready = false;
            fence++;
            l1.invalidateAll();
        }
    }

    public void onVerifiedCatchUp() {
        synchronized (mutex) {
            // Call only after stream/revision/L2 verified per contract.
            fence++;
            l1.invalidateAll();
            ready = true;
        }
    }
}
~~~

**Important limitations of this example:**

- `fence` is a **JVM-wide fence**: simple to reason about, yet invalidating key B can reject an in-flight loader for key A. Production code can use per-key/group generations and finer-grained locking.
- `synchronized` establishes a verifiable boundary between `put` and `invalidate` **inside one JVM**; it does not span Redis or other JVMs. Never hold locks across DB or network calls.
- `getIfTrusted` only guarantees L1 aligns with **coherence state observed locally at read time**; events still incur delivery lag, and this does not provide linearizability with the DB.
- `onVerifiedCatchUp` **performs no verification itself**; the caller must replay/reconcile, ensure live listeners stay attached, and prove L2 safety before calling it.
- When `ready = false`, `getIfTrusted` returns null to bypass L1. Callers must distinguish "L1 untrusted" from "L1 miss" in metrics and avoid writing to L1 through side channels.
- Incrementing `long fence` needs overflow handling on ultra-long-lived systems; this is a learning model, not cluster-wide durable fencing.
- Under tight freshness requirements, `ProductView` should carry a `revision` compared against source watermarks on populate, not just a local fence.

### 8.1. Read Path Coordinated with the Gate

~~~text
readProduct(key):
    snapshotFence = l1Gate.captureFence()
    local = l1Gate.getIfTrusted(key)
    if local != null:
        return local

    shared = redisL2.getValidated(key)
    if shared != null:
        l1Gate.putIfStillTrusted(key, snapshotFence, shared)
        return shared  # Only if version/projection matches.

    loaded = db.loadFromSufficientlyFreshSource(key)
    publishToL2WithRevisionGuard(key, loaded)
    l1Gate.putIfStillTrusted(key, snapshotFence, loaded)
    return loaded
~~~

This is **pseudocode**. If L2 also missed an invalidation and retains stale data, `getValidated` must enforce trusted version or freshness rules—never return L2 merely because Redis GET succeeded. If `putIfStillTrusted` rejects, the caller must decide whether `loaded` may still be served to the current request or retried per freshness contract. **Blocking a bad cache write does not by itself ensure the returned value is the latest.**

## 9. Startup, Disconnect, and Reconnect: Procedures Without Gaps

### 9.1. Fresh JVM Startup

A new process lacks stale Caffeine entries (unless explicitly restoring snapshots), so it need not replay all L1 invalidation history from before it existed. Still, it must:

1. Establish event listeners or revision checks in a provably gap-free manner.
2. Verify Redis L2 does not hold stale data violating the contract (or rely on read-path version checks).
3. Mark L1 `READY` once safety preconditions hold.
4. Warm L1 with rate/concurrency caps to avoid deploy-time stampedes.

**Never flip `READY` before subscriptions are truly live**, then register listeners afterward. With durable brokers, pick an explicit start offset and consume forward continuously.

### 9.2. Running JVM Loses Connection to Event Channel

This is riskier than a restart: stale Caffeine L1 entries **are still sitting in RAM**. Upon detecting disconnect:

- Transition to `SUSPECT` and stop serving unverified L1 hits.
- Increment fence, clear L1, and block old loaders from populating L1.
- Serve via L2/DB using **circuit breakers, bulkheads, timeouts**, and loader caps if that path is trustworthy.
- Measure disconnect duration; alert and trigger business-appropriate safe modes if SLOs are breached.

If Redis L2 is simultaneously unavailable, never blindly "fail open" with stale caches on sensitive data. Data permitting staleness may use `stale-if-error` **within a published window**, explicitly checked and never extended indefinitely.

### 9.3. Reconnect

On recovery, **never open the gate before draining/verifying messages**:

~~~text
SUSPECT -> CATCHING_UP:
    pause L1 hits / block old in-flight puts
    establish confirmed stream subscription OR version authority
    replay pending invalidations to barrier / reconcile versions
    verify L2 coherence and event scope
    clear L1, advance local fence
    enable L1 only while listener continues uninterrupted
    monitor lag; fall back to SUSPECT on new failure
~~~

If replay cannot complete, never assume keys are still valid. Take the broader safe route: **clear L1 and start from a trusted version barrier**, or remain `DEGRADED` until verification sources recover.

## 10. Event Ordering, Idempotency, and Group Dependencies

A single event can impact more than one detail key. Suppose product 42 moves:

~~~text
E11: Product 42, rev11, category 7 -> 9
E12: Product 42, rev12, category 9 -> 12
~~~

If JVM B misses E11 and sees only E12, evicting detail 42 and categories 9/12 **leaves category 7 stale**. Even if replay delivers E12 before E11, listeners must not discard E11 completely just because `11 < 12` when E11 carries the only reference to category 7.

Group event requirements:

- Carry **tenant, product, old and new groups**, affected projections/lists/searches, plus revision and schema version.
- Key/group **eviction** is generally safe to repeat. Using `INCR` generation on every receipt lets duplicates bloat generations and RAM.
- If consumers **put/refresh** payloads from events, guard against older revisions overwriting newer ones atomically.
- Across multi-resource groups, **`productRevision` is not `groupRevision`**. Never skip a group invalidation using another product's watermark.
- On Redis Cluster, multi-key scripts/operations must honor hash-slot rules rather than assuming cross-node transactions are atomic.

### 10.1. Stale-Fill Race Even When Events Arrive

~~~text
R1 (JVM B): Cache miss -> reads DB Product rev11; pauses before put.
W1 (JVM A): DB commits rev12 -> evicts Redis and emits invalidation.
B: Receives event, invalidates L1.
R1: Wakes up, puts rev11 into L1 after invalidation.
~~~

Without a fence/generation, **the old entry returns** even though B processed the event cleanly. Event handling must pair with **guarded puts**, not just `invalidateAll`.

Watch the inverse too: a loader starting **after** L1 advanced its generation yet reading a lagging DB replica can still insert stale data if only generation is checked. Under strict freshness, enforce `loadedRevision >= requiredRevision` or read a sufficiently fresh source.

## 11. L2 Can Go Stale Too: Handling the DB Commit → Publish Gap

Suppose the writer executes:

~~~text
DB.commit(Product rev12)
process crash
redis.evict(Product 42) never runs
broker.publish(E12) never runs
~~~

Now not only L1, but L2 as well is stale. Even with every subscriber connected, **no event ever exists to process**.

A durable pattern is the **transactional outbox**:

~~~mermaid
flowchart LR
    W[Writer] --> TX[DB transaction]
    TX --> UP[Update product + revision]
    TX --> OB[Insert outbox event]
    UP --> CM[Commit]
    OB --> CM
    CM --> RELAY[Outbox relay / CDC]
    RELAY --> BROKER[Durable broker/stream]
    BROKER --> L2[Apply L2 invalidation]
    BROKER --> L1[Fan-out to JVM L1s]
~~~

The outbox persists the event inside the data mutation transaction, so a post-commit crash still leaves a record for the relay upon recovery. Still, relays can publish duplicates; consumers must be idempotent, retry safely, and ACK **after required effects complete**. Outbox does not make DB, Redis, and every Caffeine JVM an atomic transaction—propagation lag remains between commit and cache updates.

For strong read-after-write guarantees, cache-aside + async invalidation may be **insufficient**. Verify versions on the read path, bypass cache, or coordinate transactions/sources per business rules.

## 12. When Synchronization Fails: Choose Fail-Safe Over Resurrecting Stale Caches

Every process needs policies for broker, Redis, or DB unavailability:

| Failure | Protection Strategy | Constraint to State |
| --- | --- | --- |
| Pub/Sub down while Redis L2 remains trustworthy | Close L1 gate, bypass to L2; clear/reconcile before reopen | L2 must have proper invalidation and fresh loaders |
| Stream/broker disconnected, checkpoint intact | Disable L1, reconnect and replay from applied offset | Retention sufficient; detect any gaps |
| Stream trimmed past checkpoint | Full L1 clear + verify L2/revision, or read trusted source | Cannot prove complete replay |
| Redis L2 down while DB healthy | Bypass L2 with rate limits/single-flight per policy | Avoid dumping thousands of requests onto DB |
| Both Redis and verification source down | Controlled error or bounded stale if business allows | Never serve unverified permissions/sensitive prices |
| Poison message looping | Retry/backoff, monitored DLQ, gate per criticality | Moving to DLQ does not mean invalidation happened |
| Mass key eviction after reconnect | Warm hot set selectively with rate/concurrency caps | Avoid stampedes and RAM eviction churn |

### 12.1. Do Not Flush All of Redis by Reflex

If only JVM B missed events, **clearing B's L1 alone** beats flushing all of Redis or every JVM's L1. Broad clears tank hit rates and overload the DB. Broaden invalidation only when scope is unknown or Redis L2 itself is untrusted, paired with source load caps.

### 12.2. Preventing Load Multiplication When Many Instances Reconnect

If 20 JVMs disconnect and reconnect together, all 20 might clear L1 and reload hot keys simultaneously. Use:

- **In-JVM single-flight** for same-key loaders; `@Cacheable(sync = true)` helps per provider, yet does not synchronize across JVMs.
- **Distributed rate limits or coordinators** when Redis/DB cannot handle cluster-wide loaders.
- **TTL jitter** where freshness allows, avoiding synchronized expirations.
- **Bounded preloading**; never trigger "warm entire cache" immediately on reconnect.
- **Caffeine `maximumSize`/`maximumWeight`**, Redis `maxmemory`, and eviction/memory alerts.

A staleness defense that crashes the system under source load is not a successful design.

## 13. Observability: How Do You Know a Process Is Back in Sync?

Counting `invalidation_received_total` alone is insufficient: received messages might fail to apply, dropped messages go uncounted, or L1 might still hold stale data from late loaders.

| Category | Metric | What You Need to Know |
| --- | --- | --- |
| Connectivity | `invalidation_channel_connected`, reconnect count | Are instances holding active subscriptions? |
| State | `l1_coherence_state`, time in `SUSPECT`/`CATCHING_UP` | How long is L1 untrusted? |
| Latency | `commit_to_l1_visible_ms` p50/p95/p99 | After DB commit, how soon do L1s stop serving old data? |
| Stream | consumer lag, `last_applied_offset`, oldest pending age | Is replay actually catching up? |
| Gaps | `replay_gap_detected_total`, reconciliation result | Was any history unrecoverable? |
| Side effects | `invalidation_apply_failed_total`, retry count | Are evictions or generation bumps failing? |
| Freshness | `stale_read_over_slo_total`, sampled revision mismatch | Are users observing overly stale data? |
| Cache | L1/L2 hit rate, misses, evictions, Redis used memory | How do clears/reconnects impact efficiency? |
| Source | DB reads/s, connection pool saturation | Are bypasses/rebuilds overloading the DB? |
| Latency | API p95/p99, load duration, timeouts | Does tail latency spike during recovery? |
| Concurrency | stale-fill rejected, in-flight loads, stampede counts | Are old loaders writing post-invalidation? |

In Redis, `keyspace_hits` and `keyspace_misses` are **Redis-instance-wide** counters; instrument per application or L1/L2 layer when multiple workloads share Redis. Caffeine `recordStats()` tracks hits/misses/loads/evictions without directly revealing staleness.

Measuring `commit_to_l1_visible_ms` requires defining scope and proof: listener receipt does not mean in-flight requests or downstream browser/CDN caches stopped serving stale values. Never infer consistency guarantees solely from broker latency.

Avoid high-cardinality labels like `productId` or `eventId` on every request metric. Use sampled traces/logs for investigation while redacting tokens, PII, and sensitive payloads.

## 14. Testing: Force JVMs to Drop Events Instead of Hoping

Spin up two instances A and B sharing Redis L2 and a DB, warming Product 42 in both. In tests, use a network proxy or consumer adapter to **sever B's subscription while keeping B's HTTP API healthy**.

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Pub/Sub B offline | Drop B subscription, A commits rev12 & publishes | B cannot recover old Pub/Sub event upon reconnect |
| B stays HTTP healthy | B loses invalidation channel while serving traffic | Coherence gate blocks stale L1 once `SUSPECT` detected |
| Reconnect then clear | Interleave subscribe and clear timing | No gap lets new events slip past |
| Full stream replay | B has checkpoint, offline across E11/E12 | B applies retained events before turning `READY` |
| Misconfigured shared group | A/B share one work consumer group | Test exposes that not all JVMs receive every event |
| Trimmed retention | Keep B offline past retention | Gap detected; clear/reconcile or degrade, never silent `READY` |
| Event apply failure | Listener receives, evict throws | Does not checkpoint/ACK as succeeded |
| Duplicate messages | Replay same `eventId` twice | Idempotent eviction; generation does not runaway |
| Out-of-order group events | E12 arrives before E11, category 7→9→12 | Categories 7, 9, and 12 all cleared within contract |
| Stale-fill post-evict | R1 on B loads rev11, A commits rev12, B evicts, R1 puts | Fence/guard rejects stale loader |
| DB replica lag | B fetches L2 miss while replica has rev11 | Does not populate rev11 when rev12 is required |
| Stale Redis L2 | DB commits, writer crashes before evict | Outbox/reconciliation or version-checked reads recover |
| Fresh JVM startup | Empty Caffeine, event channel not ready | Never warms L1 with unverified data |
| Mass JVM reconnect | 10 instances clear/warm simultaneously | Global DB QPS, queues, and p99 stay within budget |
| Tenant-scoped events | A updates Product 42 for tenant t17 | Never evicts t18; never leaks t17 to t18 |

### 14.1. Barrier-Controlled Stale-Fill Test

Never use random `Thread.sleep` calls hoping a race happens. In Java, use `CountDownLatch`:

~~~java
CountDownLatch oldValueLoaded = new CountDownLatch(1);
CountDownLatch mayPublish = new CountDownLatch(1);

// Inside test loader:
ProductView view = repository.loadFromPrimary("t17", 42L);
long observedFence = l1Gate.captureFence();
oldValueLoaded.countDown();

if (!mayPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting to resume loader");
}

// Test thread has already committed writer update and run invalidation here.
boolean accepted =
    l1Gate.putIfStillTrusted("t17:42", observedFence, view);
~~~

The coordinator thread awaits `oldValueLoaded`, commits rev12, verifies the listener/gate advanced state, and then fires `mayPublish.countDown()`. Expect `accepted == false` when the fence changed. Also assert the **actual API return value** afterward, not merely mock `evict` calls.

This test snippet is illustrative; supply repository fixtures, Spring beans/imports, and real transactions. If a test method uses default rollback `@Transactional`, `@TransactionalEventListener(AFTER_COMMIT)` will not fire—use `TransactionTemplate` or explicit transaction commits.

### 14.2. Bounded-Time Connectivity and Recovery Tests

Every test should specify timeouts and verifiable assertions:

~~~text
Given: B warmed L1 to revision 11
When:
  disconnect B from event stream
  A commits revision 12
  B detects desync and closes L1 gate
  restore stream, replay to checkpoint/barrier

Then:
  B never serves rev11 beyond freshness SLO
  B does not enter READY prior to completing reconciliation
  B serves rev12 once channel syncs
  DB/Redis query count during recovery stays within budget
~~~

If a test checks only that Redis deleted the key, it has not proven B stopped serving stale Caffeine L1 entries.

## 15. Capstone Exercise and Self-Assessment

Build a Spring Boot app with:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

Configure **two JVMs with Caffeine L1**, one **shared Redis L2**, a database, and an invalidation channel that tests can disconnect on demand.

**Deliverables:**

1. **Define the freshness contract:** which data tolerates what staleness; when broker/Redis fails, specify bypass, load limits, or error responses.
2. **Design event/schema:** tenant, product ID, revision, old/new groups, stable event ID, and commit timestamp; exclude tokens and unnecessary PII.
3. **Build the L1 coherence gate:** distrust L1 on startup/disconnect/lag; support clear, fencing, and reopening only after verified catch-up.
4. **Pick a recovery strategy:** Pub/Sub + safe clear with stale bounds, checkpointed stream replay, or authoritative revision/generation checks. Explain latency, complexity, and memory trade-offs.
5. **Keep L2 accurate:** durable post-commit invalidation, stale-loader rejection, and out-of-order event handling.
6. **Inject faults:** B offline across E11/E12, stream retention expiry, subscriber reconnect, writer crash after commit, stale-fill loader, Redis timeout, and 10 JVMs warming concurrently.
7. **Measure operations:** commit→L1 visibility lag, stale reads over SLO, L1/L2 hit rates, p95/p99, DB QPS, replay counts, and memory.

### Self-Check Questions

- Why doesn't one Redis L2 delete clear Caffeine L1 entries sitting in another JVM?
- Does Redis Pub/Sub replay notifications missed by B while B was offline?
- If A and B both call `XREADGROUP` in one consumer group, does every event reach **both A and B**?
- Why can clearing L1 **before** re-subscribing open a new missed-event gap?
- When a checkpoint falls outside stream retention, why can't "no new events seen" mean "caught up"?
- What must be proven before calling `onVerifiedCatchUp()`?
- If a reader loaded revision 11 prior to invalidation, what stops it from putting revision 11 after B cleared?
- If L1 has a 15-second TTL yet reloads stale data from L2 or a DB replica, is 15-second max staleness guaranteed?
- When `ProductMoved 7→9` arrives after `9→12`, why shouldn't the older event be discarded entirely?
- If B cannot verify revisions for access-control data, may it "fail open" with stale L1 entries?

**Conclusion:** In **multilevel caching**, a process that misses an invalidation event can keep serving stale Caffeine results even after Redis L2 updates. The right solution is not merely "resubscribe," but **detecting loss of sync, suspending trust in L1, replaying/reconciling or verifying revisions, blocking stale loaders, and reopening L1 at a proven checkpoint**. Designs must also bound source loads, TTLs, and capacity so DATA_CACHING cuts latency without trading away correctness or freshness.
