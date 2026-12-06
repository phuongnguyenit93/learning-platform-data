# Client-Side Caching and Key Invalidation Tracking

## 1. The Problem: Redis Is Fast, Yet Every L1 Miss Still Costs a Network Trip

In the **Distributed Redis** chapter of the **DATA_CACHING** module, suppose a system runs 12 Spring Boot pods sharing Redis to cache catalog data. Each API request looks up several keys. Redis responds fast, yet at high request rates, round-trip latency, networking, parsing/deserialization, and Redis `GET` processing still add up.

One solution is **client-side caching**: keeping copies of Redis results in JVM memory, such as **Caffeine L1**, so subsequent requests on the same pod skip sending `GET`. The new challenge: when a writer modifies or deletes a Redis key, **how do pods holding local copies learn that the key changed?**

Redis provides **server-assisted client-side caching** via the `CLIENT TRACKING` command: Redis remembers which keys a client read or broadcasts prefix notifications, sending **invalidation messages** when relevant keys mutate. Receiving the signal, clients **evict or invalidate their local copies**. This cuts repeated Redis reads without manually emitting separate domain events for every change *observed by Redis*.

However, tracking does not turn Redis cache into a strongly consistent database, does not replace the source of truth, and **does not guarantee offline pods receive missed invalidations**. This lesson focuses on selecting and operating this mechanism responsibly.

### 1.1. Two Goals to Maintain Together

1. **Performance:** boost L1 hit rates, reduce `GET`s to Redis, lower network bytes and Redis CPU.
2. **Correctness:** after a Redis key changes, clients must not serve stale copies past allowed bounds; when connections drop or events go missing, recovery mechanisms must engage.

The broader DATA_CACHING scope also spans TTL, eviction, stampedes, cache keys, invalidation, consistency, Spring Cache, Caffeine, Redis, and observability. Here the core question is **how Redis notifies local caches that a key changed, and what clients must do to avoid misusing notifications outside their scope.**

### 1.2. What You Will Be Able to Do After This Lesson

- Distinguish **Redis client-side tracking**, app-published Redis Pub/Sub, and **keyspace notifications**.
- Explain default read-key tracking, `BCAST/PREFIX`, `OPTIN/OPTOUT`, `NOLOOP`, and `REDIRECT`.
- Distinguish **RESP3 push invalidations** from redirecting invalidations to a separate connection under RESP2.
- Build a two-client Redis experiment: read, mutate, and observe invalidation signals.
- Design a **Caffeine L1 + Redis L2** adapter with canonical keys, TTLs/freshness, connection state tracking, anti-stale-fill epochs, and clearing when events become untrusted.
- Analyze limits of tracking with **multiple pods, pooling, reconnects, evictions, Redis Cluster, and failovers**.
- Measure gains and costs via hit rates, notification lag, invalidation rates, tracking state, DB QPS, and p95/p99.

## 2. Scope: Who Knows Where Copies Live?

~~~mermaid
flowchart TD
    U["Users / load balancer"] --> A["Pod A: Caffeine L1"]
    U --> B["Pod B: Caffeine L1"]
    U --> C["Pod C: Caffeine L1"]
    A --> R["Redis L2 / primary"]
    B --> R
    C --> R
    W["Writer or consumer"] --> R
    W --> D["Database: source of truth"]
    R -.->|invalidation: key K| A
    R -.->|invalidation: key K| B
    R -.->|invalidation: key K| C
~~~

This diagram is a **conceptual model**; in **per-key tracking**, Redis only notifies eligible clients/connections, not necessarily every pod. In **broadcast** mode, notifications go to connections subscribed to prefixes regardless of whether a pod read the key yet. Clustered Redis also spans multiple nodes/shards rather than one machine.

### 2.1. Caffeine L1 Is Not Redis

If pod A caches `product:P123` on its heap, subsequent requests to pod A return immediately without touching Redis. Pod B holds a separate Caffeine object. The Redis server **never sees** L1 hits because no network `GET` occurs unless the client uses another synchronization path.

When pod A **reads Redis** over a tracked connection, the server records key dependencies for that client/connection. When the key is rewritten or deleted, Redis emits invalidations to eligible dependencies. **The client must actually consume signals and invalidate Caffeine**; enabling tracking on Redis never auto-deletes Java objects.

### 2.2. What Redis Knows vs. What Redis Cannot Infer

| What Redis Can Know via Tracking | What Redis Cannot Infer |
| --- | --- |
| A tracked connection read a monitored key | A request already holds a reference to an earlier Java snapshot |
| A Redis key mutated inside Redis | PostgreSQL just committed while Redis hasn't been invalidated yet |
| A prefix registered with `BCAST PREFIX` | What business revision/`freshUntil` the payload carries |
| Which connections should receive notifications per tracking mode | Another JVM cached the same entity under a differently canonicalized key |
| A connection dropped and its tracking state changed | Whether a pod finished processing all pushes during network glitches |

**Principle:** server-assisted tracking keeps L1 closer to *Redis state*, not guaranteeing L1/Redis always match the **database**. DB commits, outboxes, invalidation events, and revision/freshness guards remain an independent design layer.

## 3. How Redis Server-Assisted Client-Side Caching Works

Typical lifecycle:

1. Client establishes a compatible Redis connection and enables tracking.
2. Client reads key `K` from Redis. Depending on mode, Redis tracks the read key or relies on broadcast prefixes.
3. Application stores the value in a bounded-size, TTL-bounded local cache.
4. Another client runs `SET`, `DEL`, or another mutation affecting key `K`.
5. Redis emits an **invalidation notification** to clients eligible under the tracking mode.
6. Client receives the notification, canonicalizes the key, and evicts/invalidates the local entry.
7. Next request misses L1 and re-reads Redis (or origin if Redis misses).

~~~mermaid
sequenceDiagram
    participant A as Pod A Caffeine + tracked connection
    participant R as Redis
    participant W as Writer
    A->>R: CLIENT TRACKING ON
    A->>R: GET catalog:v4:t:42:p:P123
    R-->>A: Snapshot revision 20
    Note over A: Store copy in Caffeine
    W->>R: SET catalog:v4:t:42:p:P123 revision 21
    R-->>W: OK
    R-->>A: PUSH invalidate key P123
    Note over A: Delete local entry or mark invalid
    A->>R: GET key on next read
    R-->>A: Snapshot revision 21
~~~

### 3.1. Invalidate Instead of Pushing New Values

Tracking messages **are not full updated product snapshots**: their core meaning is "stop trusting your local copy of this Redis key." Instead of receiving fresh values directly into JVM memory, applications typically call `cache.invalidate(K)` so the next read reloads.

This is **invalidation-based coherence**: it avoids broadcasting payloads at the cost of post-invalidation cache misses. For hot keys across many pods, simultaneous misses can trigger a **refresh burst**; mitigate with Caffeine single-flight, origin caps, and Redis L2.

### 3.2. Never Call Tracking Absolute Cache Coherence

A signal can lag on the network, a connection can drop, or client event loops can stall before invalidating. Redis never creates an atomic transaction spanning **Redis writes + Java heaps across 12 pods + database commits**.

Every design therefore needs clear contracts: **how long may reads stay stale? When must origin be checked? What happens when push streams look suspect?** If "every request after DB commit must see the newest version," turning on client tracking and hoping pushes arrive fast is not enough.

## 4. Default Mode: Tracking Keys the Client Actually Reads

Redis provides:

~~~redis
CLIENT TRACKING ON
CLIENT TRACKINGINFO
~~~

In default per-key mode (without `BCAST`), Redis maintains metadata associating keys with tracked connections that read them. When a tracked key mutates, the client can be notified to invalidate its local copy.

~~~text
Pod A GET product:P123  -> tracks product:P123
Pod A GET product:P124  -> tracks product:P124
Pod B GET product:P125  -> tracks product:P125

Writer SET product:P123
→ Pod A is eligible for product:P123 invalidation.
→ Pod B does not need the signal since it never read P123.
~~~

### 4.1. Why Is Per-Key Mode Useful?

- Targets notifications to clients likely holding a copy of that key instead of blasting every mutation to every pod.
- Works well when each client's active read working set is **much smaller** than the whole namespace.
- Avoids needing apps to manually `PUBLISH` on every write just to report changes **occurring on the Redis key itself**.

### 4.2. Trade-Off: Metadata and Tracking Table Limits

Redis must track key–client/connection relationships; with many clients and huge read key sets, **server-side tracking metadata** grows. Servers can cap tracking table state per config and emit necessary invalidations when evicting tracked entries; apps must never assume infinite tracking tables.

Measure tracked connections, key cardinality, server memory, invalidation rate, and Redis CPU. If every pod reads nearly all keys across a massive namespace, evaluate `BCAST PREFIX` with local prefix invalidation, noting broadcast's own fan-out costs.

### 4.3. L1 Hits Never Register Fresh Reads with Redis

~~~text
Pod A GETs Redis K and populates L1.
Next 100,000 reads hit Caffeine L1.
Redis never sees those 100,000 GETs.
~~~

Tracking relies on initial Redis reads to learn dependencies. **Never measure tracked key counts and infer Caffeine hit rates**; they are completely different metadata. If local caches evict K, Redis may still hold tracking state temporarily; if Redis evicts the dependency, a fresh read over the tracked connection re-establishes it.

## 5. RESP3 Push and RESP2 Redirect: Choosing the Right Connection Model

Redis supports **RESP3** to deliver server-initiated notifications as **pushes** over the client's connection. With server-assisted caching, a client can read Redis and receive invalidations while the connection stays healthy and the driver supports it.

### 5.1. RESP3: Push Invalidations on the Tracked Connection

Conceptual flow:

~~~text
CLIENT (RESP3 connection A): CLIENT TRACKING ON
CLIENT (RESP3 connection A): GET K
REDIS -> A: value for K

WRITER (connection B): SET K updated
REDIS -> A: invalidate, [K] (push)
APPLICATION: local.invalidate(K)
~~~

Push frames are not ordinary GET replies; drivers must properly **demultiplex push notifications from command responses**. Never write custom client logic treating any arriving Redis frame as the reply to the last command.

### 5.2. RESP2: Redirecting Notifications to a Dedicated Listener Connection

For RESP2 clients or setups needing separate listeners, Redis supports **redirecting invalidations** via `REDIRECT`. Conceptual flow:

~~~text
Connection L: invalidation / Pub/Sub listener connection.
Connection L: CLIENT ID -> listenerClientId

Connection R: performs Redis reads.
Connection R: CLIENT TRACKING ON REDIRECT listenerClientId
Connection R: GET K -> registers tracking dependency for K

Writer: SET K updated
Redis -> Connection L: invalidate K
App listener: evicts K from local Caffeine.
~~~

Under RESP2, clients must follow the supported message protocol and channel/connection rules. A **listener connection** generally cannot simultaneously run normal commands if placed in subscription mode.

### 5.3. Design Considerations for Readers and Listeners

- Listeners must be **kept alive**, auto-reconnected, and health-checked; `REDIRECT` binds to a live connection ID, which becomes invalid on reconnect.
- When readers use a **connection pool**, each read connection may need its own tracking setup. Never enable tracking on one socket and assume the entire pool is tracked.
- If a connection recreates after failover, **re-enable tracking, re-establish redirects/subscriptions, and mark L1 untrusted**—not just TCP reconnect.
- Redis returning OK to `CLIENT TRACKING ON` does not prove Java listeners are consuming and applying events.
- Client libraries may offer abstractions handling these details; verify exact Redis versions, RESP modes, driver APIs, and deployments before rolling your own adapter.

## 6. Hands-On with redis-cli: Observing Invalidations When a Key Mutates

In a **local/test Redis**, open two terminals. For RESP3 clients, e.g., `redis-cli -3` (verify options for your redis-cli version).

**Terminal A — tracked reader:**

~~~text
redis-cli -3
127.0.0.1:6379> CLIENT TRACKING ON
OK
127.0.0.1:6379> GET lab:tracking:v1:P123
(nil)
~~~

**Terminal B — writer:**

~~~text
redis-cli
127.0.0.1:6379> SET lab:tracking:v1:P123 "revision-21" EX 60
OK
~~~

Observe Terminal A: RESP3-capable CLI/clients display an **invalidate** notification for `lab:tracking:v1:P123` per tracking mode and connection state. Note that even a `GET` returning nil can create a dependency under tracking semantics, and CLI clients obviously have no Caffeine object to evict.

Continue:

~~~redis
GET lab:tracking:v1:P123
CLIENT TRACKINGINFO
CLIENT TRACKING OFF
~~~

Try overwriting/deleting the key from Terminal B and compare. **Use only test namespaces**; never run `FLUSHDB` or `KEYS *` on systems with live data. Lab commands teach protocol mechanics, **not production Java code**.

### 6.1. What to Record During Experiments

1. Did A enable tracking on the **exact connection executing GET**?
2. Did B actually mutate the key with matching bytes/namespace?
3. Is A using RESP3 push or RESP2 redirect? Is a listener attached?
4. If A disconnects for 5 seconds, does it receive missed events after reconnecting?
5. If A hasn't read a key under tracking, does Redis send invalidation for that key by default?
6. With `NOLOOP` enabled, do writes on connection A still trigger self-invalidations?

These protocol checks matter far more than merely seeing Redis return `OK` to `CLIENT TRACKING ON`.

## 7. BCAST and PREFIX: Redis Need Not Remember Every Read Key

`BCAST` (*broadcast*) is an alternate mode: Redis emits invalidations for keys matching client-registered scopes **without maintaining per-GET key dependencies per client**. `PREFIX` narrows the broadcast scope by prefix.

~~~redis
CLIENT TRACKING ON BCAST PREFIX catalog:v4:
CLIENT TRACKINGINFO
~~~

When a writer edits `catalog:v4:tenant:42:product:P123`, BCAST clients with a matching prefix can be notified **even if they never ran GET on P123**. If a writer modifies `session:v2:user:U77`, clients tracking `catalog:v4:` ignore keys outside their cache region.

### 7.1. Per-Key Tracking vs. Broadcast

| Criterion | Default Per-Key Tracking | `BCAST PREFIX` |
| --- | --- | --- |
| Does Redis remember read keys? | Maintains dependency metadata | Does not maintain the same per-GET key–client dependencies |
| Does client receive notices for unread keys? | Normally no | Yes, if key matches prefix |
| Fan-out on write-heavy namespaces | Targeted mainly to clients that read the key | Can send many irrelevant events to local caches |
| Best fit | Each client reads a relatively narrow subset of keys | Clear prefixes, huge read sets, or reducing tracking-table overhead |
| Risk | Large server tracking state to manage | Network/event-loop/CPU fan-out, excessive unnecessary invalidations |
| App handling | Evict local entry by key | Evict if local cache holds key; do not insert on event |

### 7.2. PREFIX Matches Raw Redis Key Byte Prefixes, Not Wildcards

Example:

~~~redis
CLIENT TRACKING ON BCAST PREFIX catalog:v4:tenant:42:
~~~

This prefix is not SQL `LIKE`, regex, or glob syntax. Do not assume `catalog:v4:tenant:42:*` acts as a glob because of `*`; appending literal `*` alters matching behavior unexpectedly. Design key naming so prefixes form **stable leading segments** of namespaces.

### 7.3. Which Prefixes Should You Register?

A catalog app might hold:

~~~text
catalog:v4:tenant:42:product:...
catalog:v4:tenant:42:category:...
catalog:v4:tenant:99:product:...
auth:v2:tenant:42:...
~~~

If a pod serves only tenant 42's catalog, prefix `catalog:v4:tenant:42:` cuts traffic compared to `catalog:`. Yet if pods serve arbitrary tenants dynamically, registering dynamic prefixes/subscriptions can explode; check Redis/client limits and ops costs rather than registering prefixes per request.

**Correctness warning:** BCAST only announces changes seen by Redis **inside matching namespaces**. If writers upgrade schemas to `catalog:v5:...`, clients holding v4 caches won't learn v5 replaced v4 automatically; plan versioned keys and release migrations.

### 7.4. When Overly Broad Prefixes Backfire

Suppose each pod holds 10,000 hot keys while the namespace holds 20 million frequently mutated keys. An overly broad BCAST prefix can flood every pod with hundreds of thousands of events/second, only a tiny fraction matching local entries. Then:

- Redis burns bandwidth/CPU on fan-out.
- Driver event loops burn CPU parsing push frames.
- Local invalidation threads burn CPU running no-op `cache.invalidate` calls.
- Buffers back up; disconnects undermine reliability.
- L1 hit rates drop if hot keys are frequently modified.

Measure **prefix event rates, local-entry match ratios, queue lag, and network bytes**. "Shrinking the server tracking table" does not automatically shrink total system cost.

## 8. OPTIN and OPTOUT: Not Every Redis GET Warrants Tracking

A Java service may read multiple Redis key classes over one connection: catalog snapshots (kept in L1) and temporary session/coordination keys (never kept in L1). Tracking every GET wastes server metadata and spawns useless invalidations.

Redis offers:

~~~redis
CLIENT TRACKING ON OPTIN
CLIENT TRACKINGINFO
~~~

or:

~~~redis
CLIENT TRACKING ON OPTOUT
CLIENT TRACKINGINFO
~~~

Under `OPTIN`, tracking applies only to reads **explicitly opted in** per protocol. Under `OPTOUT`, tracking runs normally, while specific reads can be **explicitly excluded**. To toggle tracking for the next command in either mode, Redis provides `CLIENT CACHING YES|NO`.

### 8.1. OPTIN — Track Only GETs Intended for Local Caching

~~~redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET catalog:v4:tenant:42:product:P123
~~~

`CLIENT CACHING YES` runs on the **same connection** as the tracked read; in this mode it governs tracking of the next read command per Redis semantics. Unmarked reads do not create dependencies by default.

This helps when connections serve reads **never retained on JVM heap**. However, pooled/pipelined clients must ensure the marker stays immediately adjacent to the read on the **exact same connection without interleaving other requests**. Without that control, use dedicated connections/layers or official driver abstractions.

### 8.2. OPTOUT — Track Normally, Excluding Specified Reads

~~~redis
CLIENT TRACKING ON OPTOUT
CLIENT CACHING NO
GET transient:health:check
~~~

Under `OPTOUT`, the `NO` marker excludes the read per protocol. Mixing connections, omitting markers, or letting markers apply to the wrong command causes tracking non-cached data or **missing invalidations for locally cached entries**.

### 8.3. Never Mix Modes Without Verifying Compatibility

`BCAST`, `PREFIX`, `OPTIN`, `OPTOUT`, and `NOLOOP` carry syntax/behavioral constraints across Redis versions. Never splice flags from separate snippets assuming the server accepts them. Run `CLIENT TRACKINGINFO` and protocol tests to confirm active modes, prefixes, and redirects.

### 8.4. Choosing Modes by Ownership

| Scenario | Selection Direction |
| --- | --- |
| Service uses Redis solely for one clear cache region | Default tracking or benchmarked BCAST prefix |
| Many reads, only a subset populates L1 | `OPTIN` or dedicated connection for tracked reads |
| Most reads are cacheable, few lookups stay uncached | `OPTOUT` if client guarantees safe marker ordering |
| Pods read nearly every key, tracking table grows too large | Benchmark `BCAST PREFIX` against live event fan-out |
| Driver provides native client-side caching APIs | Prefer well-scoped library APIs over hand-wired raw commands |

If the target is just a few thousand hot keys with short Caffeine TTLs, **server-assisted tracking may be unnecessary**: domain invalidation events plus TTLs may suffice without added complexity. Choose based on traffic metrics and freshness contracts, not flags that sound fast.

## 9. NOLOOP: Suppressing Invalidations from the Connection's Own Writes

The `NOLOOP` option suppresses certain self-invalidations when the tracked client/connection itself mutates a key.

~~~redis
CLIENT TRACKING ON NOLOOP
GET catalog:v4:tenant:42:product:P123
SET catalog:v4:tenant:42:product:P123 "revision-21" EX 90
~~~

With `NOLOOP`, clients should not expect Redis to send them an invalidation solely because of **writes performed on that tracked connection**. This avoids redundant events when the app just updated its local cache cleanly, yet risks **stale local entries** if Redis writes and Caffeine updates aren't coordinated.

### 9.1. Trap: Getting OK on SET While Forgetting to Update L1

~~~text
Client A (tracked) holds local K = revision 20.
Client A enables NOLOOP.
Client A SETs Redis K = revision 21, gets OK.
Client A DOES NOT call local.invalidate(K) / update(K).
Next request to A still hits Caffeine revision 20.
~~~

**NOLOOP does not mean "always right because the client knows what it wrote."** An architecture can use it safely only if **every write path on that connection** properly manages L1, or if local caches never store written keys.

### 9.2. Multiple Connections in One JVM Still Require Analysis

A pool may separate writer and reader connections. `NOLOOP` applies to the **tracking connection and server-side detection**, not "all of Pod A's JVM skips events from its own writes." Never extrapolate scope across connections. Redirect listeners, reads tracked on other sockets, and races between local updates and incoming invalidations still matter.

### 9.3. When Should You Keep Self-Invalidations?

For read-heavy, write-light cache-aside, **keeping self-invalidations** is usually simpler and easier to reason about than optimizing them away. Writing Redis and updating Caffeine directly forces you to ensure matching revisions/TTLs and guard against arriving invalidation races. One extra event often costs less than a consistency bug.

## 10. Tracking Is Neither Domain Event Pub/Sub Nor Keyspace Notifications

All three mechanisms can trigger local cache eviction, yet **who emits them, what they represent, and delivery guarantees** differ.

| Aspect | Redis Client-Side Tracking | App-Published Redis Pub/Sub | Redis Keyspace Notifications |
| --- | --- | --- | --- |
| Signal origin | Redis tracks key reads/prefixes and key mutations | App explicitly `PUBLISH`es domain messages | Redis emits configured key/command events |
| Meaning | "Do not keep trusting old local copy of this Redis key" | "ProductChanged revision 21" or app-defined event | "A Redis key was set/del/expired..." per config |
| Knows business revision? | **No** | Can carry revision/domain metadata | No |
| Must modify writers to emit? | No, for Redis key mutations observed by tracking | Yes; prefer durable sources where needed | Usually no for supported commands |
| Auto-replay for offline subscribers? | Do not assume | Pub/Sub normally does not | No |
| Scope | Read key dependencies or prefixes | App-defined channels/topics | Keyspace/keyevent patterns per config |
| Best fit | Keeping L1 roughly aligned with Redis L2 | Invalidating by **business changes** across tiers | Conditional ops/automation, not domain events |

### 10.1. Example of Two Fundamentally Different Changes

**Change A:** a maintenance job runs `DEL catalog:v4:tenant:42:product:P123` to free memory. Tracking notifies clients to drop copies because the Redis key changed, even though the **DB did not change**.

**Change B:** PostgreSQL commits product revision 21, yet due to a relay outage, Redis L2 still holds revision 20 with **no Redis write/DEL**. Tracking cannot detect DB commits, so it emits no "P123 changed" signal.

Hence if L1 must invalidate whenever the **DB origin** changes, you still need transactions/outboxes/CDC/domain events or origin verification. Client tracking is an **additional coherence layer** between L1 and Redis.

### 10.2. Why Not Treat Expiration Events as Domain Updates?

Keys expiring by TTL are normal aging; memory evictions reflect capacity limits. Neither means `ProductPriceChanged` or `AccessRevoked` happened. Relying on keyspace notifications for business updates drops events on pod disconnects and confuses expirations with origin mutations.

### 10.3. Streams Do Not Automatically Broadcast to All L1s

Redis Streams support retention and consumer groups for **durable-ish event replay in targeted designs**, yet **a single shared consumer group divides work among consumers**. If every Caffeine JVM must receive **every** invalidation, never put all 12 pods in one consumer group assuming every pod sees every message. Use fan-out, per-pod consumer state, reconciliation, or revision validation instead.

## 11. Connection Loss: Invalidate Entire L1 Before Trusting New Tracking

Redis tracking state binds to a specific **connection/protocol/session**. A pod retains Caffeine entries even after its Redis socket closes and the server discards that connection's dependency state. If key `K` mutates during the disconnect, the pod **misses** the invalidation for `K`.

~~~mermaid
sequenceDiagram
    participant A as Pod A: local Caffeine
    participant R as Redis
    participant W as Writer
    A->>R: GET K with tracking ON
    R-->>A: revision 20
    Note over A: Caffeine stores revision 20
    A-xR: Network drops / tracked connection lost
    W->>R: SET K = revision 21
    R-->>W: OK
    Note over A: Pod misses invalidation for K
    A->>R: Reconnect, re-enable tracking
    Note over A: Must clear/revalidate local state that lost coherence
    A->>R: GET K
    R-->>A: revision 21
~~~

### 11.1. Why Reconnecting Does Not Recover Missed Events

Tracking is not a durable queue. Re-issuing `CLIENT TRACKING ON` after reconnect **does not replay missed invalidations** from while the connection was offline. To restore relative coherence with Redis, clients must stop trusting entries tied to the prior tracking session.

### 11.2. Recommended States in Client Adapters

~~~text
DISCONNECTED:
    tracked connection/listener lost;
    mark local cache UNTRUSTED.

CONNECTING:
    open new connection, verify auth/RESP mode/topology.

TRACKING_READY:
    CLIENT TRACKING ON installed on right connection;
    push listener/redirect verified active.

SERVING:
    L1 hits permitted only if cache generation is trusted
    and snapshot meets TTL/revision/freshUntil.
~~~

In a simple adapter, upon entering `DISCONNECTED` or any state **uncertain of missed notifications**, call **`invalidateAll` on Caffeine** and increment a generation token. Only after tracking is re-established and new reads use tracked connections should L1 repopulate.

Clearing only keys tied to a lost connection requires reliable **local-entry to tracking-session/connection mappings** plus concurrency handling. That adds major complexity; never optimize partial clears without formal proof.

### 11.3. Handling Conditions Beyond Socket Closure

- **Redis failover:** primary address/role shifts; clients must refresh topology, reconnect, and re-enable tracking.
- **Overloaded listener event loop:** events lag; if buffers overflow or ordering breaks, mark L1 untrusted.
- **Redirect listener dies before reader:** reader keeps working while invalidations stop arriving in Java; health checks must cover listeners, not just Redis `PING`.
- **Node restart:** server-side tracking table resets; never treat old-session local entries as still tracked.
- **Network partition:** requests may keep hitting L1 unaware of Redis/DB changes; allow serving only within stale contracts.
- **Client process pauses/GC:** push backlogs apply late; monitor lag and freshness rather than just connection status.

### 11.4. Clearing All L1s Can Trigger a Stampede

If 12 pods reconnect together after failover and every pod calls `invalidateAll()`, the cluster's hot set vanishes simultaneously. Apply:

- Deadlines/bulkheads protecting Redis L2 reads and origin fallbacks.
- Per-key local Caffeine single-flight on cold misses.
- No unbounded DB retries when Redis is temporarily unavailable.
- Hot-key prewarming with concurrency budgets and jitter if genuinely needed.
- **Stale-grace TTLs** only for business data tolerant of brief staleness, never for access permissions or origin-checked transactions.

**Correctness first, bounded availability:** when L1 is untrusted and Redis/origin are unreachable, returning clean errors beats unknowingly serving wrong data.

## 12. Races Between GET, Invalidation, and Populating Caffeine

Receiving an invalidation does not prevent code from putting back an old value: an in-flight loader may finish right as the notification arrives.

### 12.1. Read–Invalidate–Put at L1

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis
    participant W as Writer B
    participant N as Tracking listener
    participant L as Caffeine L1
    A->>R: GET K
    R-->>A: Snapshot v20
    Note over A: Pauses before local.put
    W->>R: SET K v21
    R-->>W: OK
    R-->>N: invalidate K
    N->>L: invalidate K
    A->>L: put K v20
    Note over L: L1 can revert to v20
~~~

`Caffeine.invalidate(K)` and `Caffeine.put(K,v20)` are both valid calls. Without coordination, **completion order** undoes invalidation.

### 12.2. Epoch/Generation Guard

One solution **within a JVM** attaches an **epoch** to local state:

~~~text
Before Redis GET(K):
    observedEpoch = epoch[K]

On invalidation(K):
    atomically relative to local publish(K):
        epoch[K]++
        local.invalidate(K)

After Redis GET(K) returns value V:
    atomically relative to invalidation(K):
        if epoch[K] != observedEpoch:
            reject V; bounded reload
        else if V is stale by freshUntil/revision:
            reject V
        else:
            local.put(K, V)
~~~

**Crucial requirement:** the epoch check and `local.put` must synchronize atomically **with respect to the invalidation handler**. If you check in one place and put elsewhere outside the gate, events still slip between.

Still, this guard only protects against invalidations that **actually arrived and ran** in the JVM. It **cannot** fix events dropped on disconnect, Redis rollbacks after failover, or DB origin mutations that never touched Redis.

### 12.3. Per-Key Epochs and Metadata Lifecycles

An unbounded `ConcurrentHashMap<Key, Long>` holding epochs for every read key leaks memory. Evicting an epoch entry while a loader is still in flight risks **ABA bugs** (state recreated with the same counter).

Manage per-key state using entries with stable generation/identity while loads are active, bounded retention, reference counting, or a simpler **global generation** at lower volumes. Global generations force **all keys'** in-flight loads to re-check after any invalidation, adding wasted work and contention; it trades performance for simpler reasoning, not mandatory optimization.

### 12.4. "After Event Handled" Differs from "After DB Commit"

Even with a flawless per-key guard:

~~~text
DB commit v21       -> 12:00:00.000
Redis SET v21       -> 12:00:00.015
Push to pod A       -> 12:00:00.020
Handler invalidates -> 12:00:00.025
~~~

Before `12:00:00.025`, pod A can still hit Caffeine v20. If the freshness contract tolerates 30 ms of staleness, that is fine; if strict read-after-write is required for the user or right after commit, use source revisions/session tokens/bypasses at decision points. Redis tracking carries no global commit barrier.

## 13. Key Identity: Matching Invalidations to Caffeine's Exact Keys

Redis tracking reports **physical Redis keys** (bytes/strings sent by clients). Meanwhile, Caffeine may use Java objects like `ProductKey(tenant,locale,productId)`.

Example:

~~~text
Redis key:
  catalog:v4:tenant:42:locale:vi:product:P123

Caffeine key:
  ProductKey(tenantId="42",locale="vi",productId="P123")

Tracking invalidate payload:
  "catalog:v4:tenant:42:locale:vi:product:P123"
~~~

Applications must map **one-to-one** or **controlled one-to-many** from physical keys to local keys. Prefix parsing bugs leave stale entries sitting in local caches even when notifications arrive on time.

### 13.1. Simpler Option: Share the Canonical Redis Key String

~~~java
record ProductKey(String tenantId, String locale, String productId) {}

String redisKey(ProductKey key) {
    return "catalog:v4:tenant:" + encode(key.tenantId())
        + ":locale:" + encode(key.locale())
        + ":product:" + encode(key.productId());
}
~~~

`encode` must give every valid tuple a unique representation without collisions even if IDs contain delimiters. Options include **restricted domain alphabets**, structured percent/base64url encoding, or length-prefixing, applied uniformly across producers/consumers. `encode` is omitted here because key standards vary by system.

If Caffeine also keys by the **exact Redis key string** instead of a wrapper object, invalidations become `local.invalidate(redisKey)` directly. This removes parsing, provided serializers/namespaces/versions stay uniform across all read/write paths.

### 13.2. One Redis Key Can Feed Multiple Local Views

Suppose Redis String snapshot `P123` is parsed into:

~~~text
L1 ProductDetails(P123)
L1 ProductPrice(P123,VND)
L1 ProductSearchSummary(P123,vi)
~~~

Invalidating the physical Redis key must invalidate **all derived L1 entries**. Clearing only `ProductDetails` leaves prices or summaries stale. Options:

- Avoid overlapping local cache regions; cache one immutable root snapshot and derive on read.
- Maintain a `redisKey → set of local keys` dependency index with bounded memory/concurrency handling.
- Emit richer domain events to invalidate derived caches lacking one-to-one key mappings.

### 13.3. Never Rely on Client Tracking to Prevent Cross-Tenant Leaks

Cache keys must encode tenant/locale/authorization scopes. Redis tracking only signals physical key mutations; it **never checks whether the app picked the right key**. If two tenants collide onto one key, invalidations run "perfectly" while data leaks across **wrong users**.

### 13.4. Handling Global Invalidations and Unrecognized Keys

Occasionally clients receive signals meaning **all keys are affected** (e.g., server/client state requiring local flush) or keys outside known schemas. Adapters must handle these per protocol/driver instead of assuming every push names a single string key.

Whenever **invalidation scope cannot be reliably determined**, safely mark L1 untrusted and clear affected cache regions. Never parse unfamiliar payloads blindly or swallow errors silently.

## 14. Java Example: Caffeine L1 Adapter with Generation Guard

To avoid assuming specific Lettuce/Spring Data Redis version APIs for tracking, isolate the **protocol layer** behind an interface. Below is an **implementable Java skeleton** demonstrating cache and concurrency rules; to run against live Redis, implement the interface with a version-verified tracking/notification Redis driver.

### 14.1. Invalidation-Aware Adapter Contract

~~~java
interface TrackedRedisReader {
    // Performs GET solely over a connection with tracking enabled.
    // Returns null on true Redis MISS; timeouts/network failures must throw.
    String get(String redisKey);

    // Invoked only after tracked read connection + notification
    // listener/redirect are genuinely ready.
    void onTrackingReady(Runnable callback);

    // Invoked whenever missed notifications are possible:
    // disconnect, reconnect, failover, dropped push/redirect.
    void onTrackingUntrusted(Runnable callback);

    // Callback for specific key invalidations.
    void onInvalidate(java.util.function.Consumer<String> callback);
}
~~~

This interface is not a built-in Spring Data Redis API; names and callbacks are an **illustrative design** forcing implementations to state explicitly when tracking is active and when it lost reliability.

### 14.2. Values Carrying Revisions and Hard Deadlines

~~~java
import java.time.Instant;

record VersionedProductSnapshot(
    String productId,
    long sourceRevision,
    Instant freshUntil,
    long displayPriceMinor
) {
    boolean isFresh(Instant now) {
        return now.isBefore(freshUntil);
    }
}
~~~

Values should be immutable with key-affecting fields explicitly modeled. `freshUntil` carries the copy's origin-bounded validity, **never reset when Redis serves the same snapshot to a new pod**.

### 14.3. Global-Generation Client-Side Cache (Simple, Safety-Biased)

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.util.Objects;

final class TrackingAwareProductCache {
    private final Object gate = new Object();
    private final Cache<String, VersionedProductSnapshot> local =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(10))
            .recordStats()
            .build();

    private final TrackedRedisReader redis;
    private final ProductSnapshotCodec codec;
    private final Clock clock;

    // Guarded by gate; no volatile needed when accessed strictly under gate.
    private long generation = 0;
    private boolean trusted = false;

    TrackingAwareProductCache(
        TrackedRedisReader redis,
        ProductSnapshotCodec codec,
        Clock clock
    ) {
        this.redis = Objects.requireNonNull(redis);
        this.codec = Objects.requireNonNull(codec);
        this.clock = Objects.requireNonNull(clock);

        redis.onTrackingReady(this::trackingReady);
        redis.onTrackingUntrusted(this::trackingLost);
        redis.onInvalidate(this::invalidationReceived);
    }

    void trackingReady() {
        synchronized (gate) {
            generation++;
            local.invalidateAll();   // Discard all entries from prior session.
            trusted = true;
        }
    }

    void trackingLost() {
        synchronized (gate) {
            trusted = false;
            generation++;
            local.invalidateAll();
        }
    }

    void invalidationReceived(String redisKey) {
        synchronized (gate) {
            generation++;
            local.invalidate(redisKey);
        }
    }

    VersionedProductSnapshot get(String redisKey) {
        long startedAtGeneration;
        synchronized (gate) {
            if (!trusted) {
                throw new TrackingUnavailableException();
            }

            VersionedProductSnapshot existing =
                local.getIfPresent(redisKey);
            if (existing != null &&
                    existing.isFresh(clock.instant())) {
                return existing;
            }
            startedAtGeneration = generation;
        }

        // Must use tracked connection; never block event handlers
        // while awaiting Redis I/O.
        String raw = redis.get(redisKey);
        if (raw == null) return null; // MISS, not Redis outage.

        VersionedProductSnapshot loaded = codec.decode(raw);
        synchronized (gate) {
            if (!trusted || generation != startedAtGeneration) {
                // Event/reconnect intervened between GET and local.put.
                // Caller runs bounded retry or fails per policy.
                throw new TrackingStateChangedException();
            }
            if (!loaded.isFresh(clock.instant())) {
                throw new ExpiredSourceSnapshotException();
            }
            local.put(redisKey, loaded);
            return loaded;
        }
    }
}
~~~

`ProductSnapshotCodec` and the three exceptions are app-defined **domain types/adapter contracts**; `TrackedRedisReader` must faithfully implement Redis connection lifecycles. This example deliberately uses **one global generation and one gate** to make atomic points obvious; it is not throughput-optimal for every workload.

### 14.4. Why Not Hold the Gate Across Redis I/O?

If `synchronized (gate)` wrapped `redis.get` through a 2-second timeout, notification handlers would block for 2 seconds unable to invalidate other keys promptly. Thus the example **releases the gate before I/O**, captures the generation, and re-verifies under the gate before publishing.

However, a global generation increments whenever **any key** invalidates: an in-flight load of `P123` can be rejected due to an event for `P999`. Under high invalidation rates, this causes **false rejections**, inflating retries. High-throughput implementations can use per-key state with lifecycle/ABA guards or finer state machines; **always measure simplicity vs. throughput trade-offs**.

### 14.5. Explicitly Documented Skeleton Limitations

1. **Protocol-incomplete:** omits Redis network code, reconnect loops, RESP3 push decoders, redirect setup, metrics, and ACLs.
2. **No origin fallback:** `null` is Redis MISS; DB loaders still need single-flight and bulkheads. Redis timeouts must throw distinct errors rather than becoming MISS.
3. **Does not check latest origin revision:** if Redis lags the DB, decoders and local expiry won't notice.
4. **No per-key in-flight coalescing:** concurrent L1 misses can call Redis together. Add Caffeine `Cache.get(key, loader)` or a single-flight adapter coordinated **with event handlers**; never swap APIs blindly and reintroduce stale-fill races.
5. **No strict linearizability:** pushes can arrive after local hits. Returning a pre-invalidation snapshot cannot revoke references callers already hold.
6. **Does not solve `NOLOOP`:** if writers share that connection with self-invalidation disabled, adapters must explicitly invalidate/update locally.
7. **Does not handle "flush all caches" signals alone:** driver adapters must map those signals to `trackingLost()` or reliable invalidate-all callbacks.
8. **No built-in retry caps:** `TrackingStateChangedException` needs bounded reloads; never spin infinitely on write-heavy namespaces.

### 14.6. Per-Key Guard Variant for High Throughput

Refining state per key:

~~~text
state[K] = {epoch, cacheValue, activeLoads, lifecycleToken}

On loading K:
    capture (epoch, lifecycleToken)
    perform Redis GET outside critical section
    acquire per-key gate
    only publish if state epoch/token unchanged

On invalidate K:
    acquire SAME per-key gate
    increment epoch
    invalidate local K
~~~

When pruning per-key state, never delete entries while an active loader holds a token, lest recreated state reuse the same epoch. Use reference-counted state, higher-level monotonic generations, or timed tombstones. Unmanaged **Java-side tracking metadata** itself becomes an unbounded memory leak.

## 15. Spring Cache, Lettuce, and Redis Client Responsibilities

Java/Spring stacks span multiple layers:

~~~text
@Cacheable / Spring Cache abstraction
        |
        v
CaffeineCacheManager or RedisCacheManager
        |
        v
Redis client library (e.g., Lettuce)
        |
        v
Redis protocol: RESP3 tracking / RESP2 redirect
~~~

**Enabling Spring Cache does not enable Redis client-side tracking.** `RedisCacheManager` typically backs **entries stored in Redis**, while `CaffeineCacheManager` manages local JVM caches; a `@Cacheable` method targets its chosen cache manager rather than automatically wiring L1 + L2 and tracking fan-out.

### 15.1. Bounded-TTL and Bounded-Size Caffeine Bean

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Duration;
import org.springframework.context.annotation.Bean;

@Bean
Cache<String, VersionedProductSnapshot> productL1() {
    return Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofSeconds(10))
        .recordStats()
        .build();
}
~~~

Local caches merely hold entries; listeners receiving tracking invalidations must call `invalidate(redisKey)` on time, and origin freshness checks must block expired snapshots. When mixing direct caches and Spring Cache, prevent accidental **double caching** with conflicting TTL/invalidation rules.

### 15.2. RedisTemplate and Connection Pooling

`StringRedisTemplate`/`RedisTemplate` wrap Spring Data Redis commands, **never guaranteeing the underlying pooled/multiplexed socket** is a properly configured tracked connection. Using OPTIN markers or RESP3 pushes requires knowing:

- Which connection runs `CLIENT TRACKING ON`?
- Which connection executes actual `GET`s?
- Who owns the notification subscription and listener callbacks?
- When connections drop, what Java component clears Caffeine?
- If `CLIENT CACHING YES` precedes the next command, does the wrapper preserve **connection affinity and command ordering**?
- Does your library/version provide official APIs for tracking and reconnects?

An illustrative `redisTemplate.execute(conn -> conn.serverCommands()...)` call never wires push listeners automatically; avoid pseudocode implying Spring Cache turns on tracking with a single annotation flag.

### 15.3. Lettuce: Verify APIs and Versions

Lettuce is common in Spring stacks. Versions differ in RESP3 support, tracking events, push listeners, connection state hooks, topology refreshes, and cache frontends. **Never assume guessed method names remain stable across releases.**

A proper adapter implementation must:

1. Check **Redis server version**, RESP mode, and tracking options.
2. Verify **Lettuce/Spring Data Redis versions** and supported event listener APIs in your deployment.
3. Test push/redirect listeners against real Redis; confirm GETs travel over tracked connections.
4. Wire **connection lost/reconnect** callbacks to mark local caches untrusted.
5. Benchmark throughput, memory, queue backpressure, and driver event-loop latency.
6. Test failover/resharding, not solely local standalone Redis.

### 15.4. Spring `@Cacheable(sync=true)` Is Not a Fan-Out Solution

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:t:' + #p0 + ':p:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` can coalesce per-key loaders locally if the provider supports it, yet **creates no Redis tracking, receives no invalidation pushes for other pods, emits no outbox events, and builds no distributed locks**. Under Spring proxy mode, self-invocation even skips the interceptor.

### 15.5. When Is Tracking Unnecessary in Spring?

If a service uses short Caffeine TTLs (e.g., 5 seconds), low write rates, and clean domain events, integrating/troubleshooting tracking can cost more than it returns. When hundreds of thousands of Redis GETs/sec re-fetch unchanged keys across 12 pods and stale windows matter, tracking merits benchmarking. **Decide from traffic data and freshness contracts**, not by turning it on everywhere by default.

## 16. Redis Cluster, Sentinel, and Failover: Tracking by Real Topology

Standalone Redis with two terminals works for learning, yet **distributed Redis** deployments use Sentinel (primary–replica failover) or Cluster (hash-slot sharding with per-primary replicas).

### 16.1. Redis Sentinel: Primaries Can Change

In a Sentinel primary–replica group, readers may target the currently discovered primary. On primary failure, topology changes:

~~~text
T0  Pod A performs tracked GET K on old primary.
T1  Network/primary fails; connection A loses trust.
T2  Sentinels elect/promote replica per protocol.
T3  Lettuce/Spring client discovers new primary.
T4  New connection must re-enable CLIENT TRACKING and listener.
T5  Allow L1 usage again only after proper invalidation/revalidation.
~~~

Standard Redis replication is **asynchronous**; an ACKed `SET` on the old primary might not replicate prior to failover. The new primary can miss keys or hold older revisions. Tracking from the **old primary** never proves the **new primary** matches the latest database state.

**Consequence:** on tracking connection loss, clearing/revalidating L1 is necessary, yet still insufficient to verify latest DB revisions. Preserve `sourceRevision`/`freshUntil` or verify trusted origin metadata at decision boundaries.

### 16.2. Redis Cluster: Multiple Shards Emit Invalidations

Redis Cluster distributes keys across **16,384 hash slots** among primaries. Each node connection holds server-side tracking state/notifications scoped to that node and driver routing; never enable tracking on one shard and expect keys on other shards to be monitored.

~~~mermaid
flowchart LR
    P["Spring Boot Pod / Caffeine L1"] --> C["Cluster-aware Redis client"]
    C --> A["Primary shard A"]
    C --> B["Primary shard B"]
    C --> D["Primary shard C"]
    A -.->|invalidate keys owned by A| C
    B -.->|invalidate keys owned by B| C
    D -.->|invalidate keys owned by C| C
    C -.->|fan-in invalidations| P
~~~

This diagram shows an **architectural requirement**, not an assertion that every Redis client auto-fans-in tracking events across all nodes. Confirm your driver implements topology-wide tracking/notifications and subscribes/redirects across shards properly.

### 16.3. Resharding and Redirects

In Redis Cluster, clients receive `MOVED`/`ASK` to update routing. Keys shifting shards or connections recreating require addressing:

- Which node held the tracking dependency?
- When a tracked GET redirects to a new node, does that node's connection have tracking ON?
- Can in-flight notifications from an old connection arrive after the key was re-cached?
- Does the client distinguish `MOVED`/`ASK` from Redis MISS rather than turning all exceptions into "missing key"?
- When topology is uncertain, does L1 go untrusted with bounded refills?

Never conflate Redis Cluster redirects with client-tracking invalidations: **command routing redirects** and **local cache invalidations** are separate streams.

### 16.4. Hash Tags Do Not Solve Fan-Out

Redis Cluster supports hash tags like `catalog:{tenant:42}:product:P123` to co-locate related keys in one hash slot for multi-key commands/scripts. That aids same-slot transactions/scripts, **does not enable tracking across all nodes**, and must not force a large tenant's hot keys into one slot merely for multi-key convenience.

### 16.5. Replica Reads and Stale Caches

Cluster-aware clients can be configured to read from replicas. Replicas can **lag** behind primaries. If a pod loads snapshot v20 from a replica when the primary already holds v21, local tracking never proves v20 was latest. Depending on Redis version/client/connection role, tracking and notification semantics vary; test directly and choose read policies per consistency contract.

Especially for checkout prices, inventory deductions, or permission revocations, **never rely solely on replica reads + tracking** to claim immediate freshness.

## 17. Tracking Costs: Fewer GETs vs. More Notifications and Metadata

Not every workload benefits from tracking. Keeping L1 increases hit rates while adding invalidation traffic, callback CPU, and disconnect-handling obligations.

### 17.1. Simple Estimation

Suppose:

- `R = 20,000 requests/s` across 12 pods.
- Average 2 logical key lookups per request.
- `H_L1 = 90%` using Caffeine + tracking.
- One Redis `GET` transfers roughly 0.8 KiB payload+protocol by assumed measurement.

Without L1: roughly `20,000 × 2 = 40,000` Redis lookups/second.

With 90% L1 hit: roughly `40,000 × (1 - 0.90) = 4,000` Redis lookups/second, all else equal.

\[
\text{GET reduction} \approx 40{,}000 - 4{,}000 = 36{,}000\ \text{requests/second}
\]

Estimated Redis traffic savings can be large, **before subtracting**:

- Invalidation pushes (potentially huge with broad BCAST prefixes).
- Client event processing/queue/buffer memory.
- Redis-side tracking table overhead (per mode).
- Per-JVM L1 memory/GC and serialize/decode CPU.
- L1 cold-miss surges on disconnects/failovers/namespace invalidations.
- Database attempts if Redis L2 misses simultaneously.

This model is a capacity-planning approximation, **not a benchmark**. Run your actual workload to measure net gain.

### 17.2. Write Rates Govern Fan-Out Cost

Suppose a namespace handles 8,000 writes/s:

~~~text
Per-key tracking:
  Writer updates K -> notifies clients that read K,
  subject to dependency state and connection health.

BCAST PREFIX:
  Writer updates K -> can notify all subscribers
  matching the prefix, even pods without K.
~~~

With 12 BCAST pods, potential deliveries approach `8,000 × 12 = 96,000` events/second **before protocol batching/client delivery nuances**. This multiplication illustrates fan-out scale, not guaranteed packet counts.

A shared BCAST prefix on a write-heavy cache can burn more callback CPU than GET reduction saves. Measure **invalidations matching live local entries**, not just received message counts.

### 17.3. Do Not Track Every Key for One Small Cache Region

If a JVM caches 1,000 keys in Caffeine while that Redis connection runs millions of `GET`s for **non-L1** items, default tracking on that socket builds wasted dependency state. Use `OPTIN`, separate connections, or selective tracking frontends to curb state.

### 17.4. Caffeine Memory Limits Differ from Redis Tracking Tables

~~~text
Caffeine.maximumSize(10_000)
≠ limit on distinct Redis keys read over the connection.

Redis maxmemory + eviction policy
≠ JVM Caffeine heap limit.
~~~

Local Caffeine runs its own eviction. Server-side Redis tracking metadata needs separate sizing/observation, and BCAST traffic needs dedicated quotas/monitoring. **Multi-tier caches have at least two separate memory budgets**: Redis-side and JVM-side; server-assisted tracking adds metadata/network overhead on top.

## 18. Metrics and Alerts: Measuring Benefits Alongside Stale Windows

### 18.1. Signals to Monitor

| Group | Metrics/Signals | Question |
| --- | --- | --- |
| Caffeine L1 | Hits/misses, evictions, estimated size, GC, heap | Does tracking truly cut Redis GETs without blowing heap? |
| Redis reads | Command counts, `GET` QPS, bandwidth, p95/p99 | Did Redis network trips actually drop? |
| Tracking | Tracked connections, mode/prefix, tracking table pressure | Is every connection tracking cleanly with server headroom? |
| Invalidation | Events received, keys processed, local hits/misses | How many notices actually evicted a live L1 entry? |
| Event lag | Time from Redis write/event to handler (where measurable) | What are max and percentile observed stale windows? |
| Connections | Disconnects/reconnects, redirect failures, topology refreshes | How long is tracking untrusted? |
| Coherence | Clear-on-loss counts, epoch-rejected stale loads, missed-signal checks | Do clients block stale fills and recover cleanly? |
| Source correctness | Served revisions, origin revision mismatches, `freshUntil` violations | Are Caffeine/Redis serving bad revisions or expired data? |
| Resilience | DB load concurrency, retries, breakers, fallbacks | Do L1 resets cause DB stampedes? |
| User impact | API p50/p95/p99, error rates | Did lower Redis traffic actually improve SLOs? |

### 18.2. Redis Commands and Observation Scope

~~~redis
CLIENT TRACKINGINFO
CLIENT LIST
INFO clients
INFO stats
INFO memory
INFO replication
~~~

`CLIENT TRACKINGINFO` inspects the **current connection**; running it from a non-tracking CLI socket does not reflect JVM reader sockets. `CLIENT LIST` aids debugging yet exposes sensitive metadata and adds overhead on high-connection clusters; restrict usage per ops policy. Tracking metrics vary by Redis version/managed provider, so **never hardcode unverified INFO field names**.

### 18.3. How to Measure Event Lag

Tracking invalidation payloads typically carry only **keys**, lacking DB commit timestamps. To measure lag **from Redis write to notification handling**, instrument writers/readers in test environments with correlation/test IDs or controlled tracing spans. Never claim "Redis tracking pushes carry sourceRevision and timestamps" when the protocol provides neither.

In production, measure:

- Handler queue delay from push arrival to Caffeine invalidation.
- Frequency of UNTRUSTED transitions and reconnection durations.
- Sampled `sourceRevision`/age comparisons against origin within allowed quotas.
- Outbox/domain event lag separately, never conflating it with Redis tracking push lag.

### 18.4. Express SLOs in User Outcomes

Saying "client tracking is up 99.99%" is insufficient. Evaluate:

~~~text
L1 lookup hit rate: measured per cache region
Redis GET reduction: % vs. same-workload baseline
Stale response age: <= business budget for the endpoint
Cache-related API p99: <= latency SLO
Tracking-untrusted window: <= recovery target
DB QPS during forced L1 clear: <= origin budget
~~~

For revoked permissions, inventory, and financial transactions, stale budgets may forbid relying on local caches for decisions. Partition endpoints by **risk level**; never apply one global TTL/fallback rule everywhere.

### 18.5. Avoid Metric Cardinality Explosions

Never attach unbounded raw Redis keys, product IDs, user IDs, or tenant IDs as per-event labels. Use cache region, node/shard, mode, connection state, event reason, failure category, and deployment version. For specific keys, use access-controlled sampled traces/logs.

## 19. Testing Races and Failures Beyond Seeing Redis Return OK

### 19.1. Test A — Tracked Read Receives Invalidation for Read Key

~~~text
Given:
  Client A holds RESP3 connection, CLIENT TRACKING ON.
  Client B is an independent writer.
When:
  A GET lab:tracking:K -> v20.
  A caches v20 locally.
  B SET lab:tracking:K v21 EX 30.
Then:
  A receives invalidation for K per tracking semantics.
  Handler causes local K miss.
  Next read A GET K -> v21.
  Never mistake invalidate payload for the new snapshot.
~~~

Verify **exact key bytes/serializer**, active tracked socket, and actual push/redirect type. If A read key `J` while B mutated `K`, default mode need not notify A without a dependency on `K`.

### 19.2. Test B — OPTIN and OPTOUT

~~~text
OPTIN:
  A: CLIENT TRACKING ON OPTIN
  A: GET K1 (not opted in)
  A: CLIENT CACHING YES
  A: GET K2
  B: SET K1 ...; SET K2 ...
  Verify: Only K2 belongs to A's opted-in reads.

OPTOUT:
  A: CLIENT TRACKING ON OPTOUT
  A: CLIENT CACHING NO
  A: GET K3
  A: GET K4
  B: SET K3 ...; SET K4 ...
  Verify: K3 is not tracked via the excluded read;
          K4 is tracked per mode rules.
~~~

Keep markers and reads sequential on the **same connection** without pool interleaving. Where versions/connection states differ, inspect `CLIENT TRACKINGINFO` and align assertions to verified contracts.

### 19.3. Test C — BCAST PREFIX Receives Only Matching Namespaces

~~~text
A: CLIENT TRACKING ON BCAST PREFIX catalog:v4:
B: SET catalog:v4:tenant:42:product:P123 value
B: SET session:v2:user:U77 value

Assert:
  A can receive invalidation for catalog key
  even without ever calling GET P123.
  Session key is not treated as belonging to registered prefix.
~~~

Measure notification volume under heavy namespace writes vs. per-key mode. Never use `BCAST` counts to infer hit rates, as notices arrive even for keys absent locally.

### 19.4. Test D — NOLOOP and Self-Writes

~~~text
1. Enable CLIENT TRACKING ON NOLOOP on connection A.
2. A GETs K over tracked socket -> caches v20 locally.
3. A SETs K v21 over that exact connection.
4. Verify local v20 is not relying on self-invalidation to clear.
5. Application explicitly invalidates/updates local K before serving.
6. Subsequent requests never receive v20 if policy requires v21.
~~~

Also test writers using a separate socket in the same JVM; never assume `NOLOOP` scopes to "the whole pod" when Redis tracks per connection.

### 19.5. Test E — Read–Invalidate–Put

~~~text
1. GET K returns revision 20; loader A pauses before local put.
2. Writer SETs K revision 21.
3. Tracking listener receives invalidate K and bumps epoch.
4. Resume A.
5. Assert:
   A must not put v20 into L1 after invalidation processed.
   If retrying: max attempts/deadlines remain bounded.
~~~

Use latches/barriers or fake tracked readers to force the timeline instead of flaky sleeps. Assert **the value returned to requests**, not merely `cache.getIfPresent(K) == null` right after the event.

### 19.6. Test F — Disconnect Between Two Writes

~~~text
1. Pod A tracked GET K, populates L1 v20.
2. Cut reader/listener connections to Redis.
3. Writer B SETs Redis K v21.
4. Pod A reconnects, re-enables tracking/redirects.
5. Assert:
   Local v20 is cleared / no longer trusted.
   Client DOES NOT expect v21 event to replay from tracking.
   GET over new tracked socket loads fresh snapshot.
~~~

If Redis stays down for 10 seconds, specify policy for stale local entries. Never allow unbounded DB fallbacks simply because L1 cleared.

### 19.7. Test G — Redis Failover and Revision Rollback

~~~text
1. Origin DB committed revision 21.
2. Old Redis primary SET v21, ACKed without replicating.
3. Primary fails; replica holding v20 promotes.
4. Pod loses tracking connection, clears local.
5. GET from new Redis may return v20.
6. Assert:
   If correctness contract demands >= v21,
   reader uses reliable revision floor/origin check,
   not merely trusting "GET from new primary."
~~~

Live failover tests may not hit the race every run; use fault adapters for deterministic version regression, backed by real topology/reconnect integration tests.

### 19.8. Test H — Slow Tracking Listener or Queue Overflow

~~~text
1. Write-heavy BCAST prefix.
2. Slow down consumer callbacks or bound test queue.
3. Watch push backlog/handler lag.
4. Inject overflow/drops or listener disconnect.
5. Assert: Adapter marks L1 UNTRUSTED.
6. L1 clears/revalidates rather than silently retaining stale entries.
~~~

Never block Redis driver event loops with DB loads or heavy object serialization inside listeners. Keep handlers lightweight with backpressure and fail-safe clearing.

### 19.9. Test I — Metadata/Connection Pooling

~~~text
1. Pool contains R1 (tracking ON) and R2 (tracking OFF).
2. Request GETs K via R2, then puts K locally.
3. Writer SETs K v21.
4. Assert: Do not assume K registered a tracking dependency.
5. Fix adapter so all eligible reads use tracked sockets
   or tested client-managed tracking APIs.
~~~

With `OPTIN` (`CLIENT CACHING YES`), verify markers cannot accidentally apply to another request's command—a bug easily missed in single-threaded tests.

### 19.10. Test J — Derived Caches and Global Invalidations

~~~text
1. Redis key K builds local ProductDetails and ProductPrice L1 entries.
2. Writer mutates K; listener gets invalidate K.
3. Assert: Both derived local entries become invalid.
4. Inject an invalidate-all / ambiguous protocol signal.
5. Assert: clears reliably instead of dropping only one arbitrary key.
~~~

If dependency mapping cannot be proven, cache one immutable root snapshot and derive on read, or use dedicated domain events for derived indexes.

### 19.11. Test K — Memory/Fan-Out Efficiency

With 12 pods each reading 1,000 hot keys inside a 1-million-key namespace, compare three setups:

1. Caffeine TTL-only, no server tracking.
2. Caffeine + Redis per-key tracking.
3. Caffeine + Redis BCAST prefix.

Hold workload, database, key distribution, and write rate constant. Measure L1 hit ratio, Redis reads/s, invalidation matches/s, client event-loop CPU, Redis memory/CPU, DB QPS, and p99. The winner depends on numbers and freshness budgets; **never assume BCAST is always faster** simply because Redis trims tracking metadata.

## 20. Integrated Exercise: Catalog with Caffeine and Redis Tracking

### 20.1. Context and Contracts

A DATA_CACHING system has:

- 12 Spring Boot pods, each with Caffeine L1.
- Shared Redis L2 keys `catalog:v4:tenant:{id}:product:{id}`.
- PostgreSQL as source of truth, carrying `product.revision`.
- 2,000 hot products generate 80% of read volume alongside a long tail.
- Displayed product details have a **maximum 30-second** freshness budget from `sourceReadAt`.
- Checkout prices and permission checks must verify business sources, never local caches alone.
- Redis may run standalone in dev and Sentinel/Cluster in ops; clients must match live topology.

**Goal:** cut Redis `GET`s via L1 without serving stale snapshots past business contracts, including across writer updates and pod reconnects.

### 20.2. Task A — Choosing Tracking Mode

Compare:

| Workload | Per-Key Tracking | `BCAST PREFIX` | Decision to Justify |
| --- | --- | --- | --- |
| Each pod reads 1,000/1,000,000 keys | Selective fan-out | Many irrelevant events | Measure metadata vs. event rate |
| Each pod reads nearly all keys in a region | Tracking metadata grows large | BCAST cuts metadata | Check writes/s and event loop |
| Socket shared across Redis types, caching only catalog | Risk of over-tracking | Prefixes isolate scope | Try `OPTIN` / separate tracked socket |
| Client library lacks stable tracking support | Hard to integrate safely | Also hard to integrate | TTL + domain events may be simpler |

Write **one** primary choice, one fallback choice, plus metric-based switchover criteria. If picking BCAST, define exact prefixes and measure non-matching invalidations.

### 20.3. Task B — Running the Protocol Lab

In a Redis test namespace:

~~~text
Terminal A (RESP3):
    CLIENT TRACKING ON
    GET lab:tracking:v1:P123

Terminal B:
    SET lab:tracking:v1:P123 v21 EX 30

Terminal A:
    observe invalidation push, re-GET key,
    CLIENT TRACKINGINFO.
~~~

Repeat with `BCAST PREFIX lab:tracking:`, then `OPTIN` and `NOLOOP`. Record the **exact tracked reader socket**, actual notification counts, and when local caches must invalidate. Never run test commands on production Redis.

### 20.4. Task C — Designing the Java Adapter

Proposed components:

~~~text
RedisTrackingConnectionManager
    - configure tracking on each eligible connection
    - subscribe to push/redirect
    - report READY / UNTRUSTED

RedisKeyCanonicalizer
    - encode/decode key namespace per schema
    - map physical Redis key -> Caffeine key(s)

LocalCacheCoordinator
    - bounded Caffeine L1
    - handle invalidate(key), invalidate-all
    - race guard for GET -> event -> put

SourceLoader
    - distinguish Redis MISS from UNAVAILABLE
    - enforce timeout, single-flight/bulkhead/retry budget
    - validate sourceRevision/freshUntil

Metrics
    - L1 hit/miss, Redis reads, event lag,
      source QPS, stale rejections, reconnects
~~~

Specify **each interface's responsibilities** and what makes "READY" strong enough to permit populating L1. Never treat a passing `PING` as proof invalidation listeners work.

### 20.5. Task D — Triggering Intentional Races

Run three timelines:

1. **GET–invalidate–put:** reader received v20, writer writes v21, listener invalidates, then reader puts late. Verify epoch guard.
2. **Connection loss:** pod A holds v20, disconnects while writer writes v21, reconnects and clears local. Never expect lost events to replay.
3. **Failover:** Redis primary switches; tracked connection reconnects yet reads v20 from new replica while DB is at v21. Verify `sourceRevision/freshUntil` and origin guards.

Every case must assert **response snapshot revision**, invalidation handler state, retry budget, and DB attempts—not merely HTTP status codes.

### 20.6. Task E — Concluding with a Dashboard

Measure at 1,000, 5,000, and 20,000 API requests/s (per lab capacity; numbers illustrative):

~~~text
baseline Redis GET/s
with-tracking Redis GET/s
Caffeine hit/miss ratio
tracking invalidation count + local hit match ratio
tracking untrusted/reconnect count
per-key stale-fill rejection count
DB queries/s, active connections, timeouts
Redis network bytes and CPU
API p50/p95/p99, error rate
served snapshot age vs freshness budget
~~~

Plot curves before/during/after failover or forced listener disconnects. If Redis GETs drop 90% while even one response breaches the hard freshness budget, the design **fails**. If freshness holds yet every disconnect L1 clear overloads the DB, strengthen origin protection and recovery.

## 21. Operational Checklist, Common Misconceptions, and Self-Check

### 21.1. Pre-Enablement Checklist for Live Environments

| Item | Mandatory Check |
| --- | --- |
| Cache scope | Which logical items live in L1, where is the source of truth? |
| Redis keys | Do readers, writers, and listeners use identical canonical keys/serializers/prefixes? |
| Local cache | Does Caffeine enforce `maximumSize`/`maximumWeight`, TTLs, and immutable values? |
| Protocol | Does the driver use RESP3 push or RESP2 redirect? Verified on target version? |
| Tracking mode | Per-key/BCAST/OPTIN/OPTOUT/NOLOOP chosen by workload? |
| Connection ownership | Is `CLIENT TRACKING ON` applied to the exact tracked read connections? |
| Selective tracking | Does `CLIENT CACHING YES/NO` bind to the next read on the exact socket? |
| Listener | What consumes invalidations? Monitored for queue depth, parse errors, event-loop health? |
| Key mapping | Does one Redis key invalidate every derived local entry? |
| Global invalidation | Are global signals or ambiguous messages handled fail-safely? |
| Stale-fill race | Are epoch/generation checks and puts atomic relative to handlers? |
| Connection loss | Does L1 transition to untrusted and clear/revalidate whenever signals may be lost? |
| Reconnect | Are tracking modes, prefixes, listener redirects, and topology re-applied? |
| Redis Cluster | Are all routed nodes/shards requiring tracking handled properly? |
| Redis failover | Are DB revisions checked on cache rollback/replica lag? |
| NOLOOP | Are self-writes explicitly invalidated/updated locally? |
| Domain updates | Do DB commits still drive outboxes/events or origin checks beyond Redis tracking? |
| Origin protection | Do mass cold misses have single-flight, bulkheads, deadlines, and retry budgets? |
| Monitoring | Are L1/Redis QPS, push rates, event lag, stale age, p99, and reconnects graphed? |
| Security | Are Redis ACL/auth/TLS and tenant isolation solid? No raw keys in metric labels? |

### 21.2. Common False Assumptions

1. **"Enabling tracking makes all pods auto-delete Caffeine entries."** No; apps need listeners mapping Redis keys to local entries.
2. **"Tracking knows when PostgreSQL commits."** No; it sees Redis key state, not DB transactions.
3. **"CLIENT TRACKING ON on one socket tracks the whole pool."** Never assume; verify per socket/driver.
4. **"BCAST only notifies pods holding the key."** No; prefix BCAST can notify clients that never read the key.
5. **"PREFIX supports globs or regex."** No; it matches Redis byte-prefix rules.
6. **"OPTIN markers can go over any pooled socket."** No; markers must bind to the exact tracked read per protocol.
7. **"NOLOOP puts fresh data into Caffeine automatically."** No; `NOLOOP` suppresses self-invalidations on self-writes.
8. **"After reconnecting, Redis replays missed invalidations."** No; tracking is not a durable log.
9. **"Once GET finishes, invalidate always beats put."** No; late loaders can overwrite after invalidation.
10. **"Local epochs prove post-DB-commit freshness."** No; pods may miss events or Redis may regress on failover.
11. **"Redis Cluster has one cluster-wide tracking stream."** Never assume; dependencies/notices bind per node, socket, and driver.
12. **"Evicting a Redis key equals a business change."** No; eviction is cache memory management.
13. **"99% hit rate means the cache is correct."** No; measure revisions/freshness and latency.
14. **"Clearing L1 on reconnect is free."** False; mass pod reconnects cause cold-miss/DB spikes.
15. **"@Cacheable(sync=true) is Redis client tracking."** No; it is Spring/provider local load synchronization.

### 21.3. Self-Check Questions

1. What problem does Redis server-assisted client-side caching solve when Caffeine L1 already has TTLs?
2. After what kind of events does per-key Redis tracking know a client needs invalidation?
3. What is the fundamental difference between default tracking and `BCAST PREFIX`?
4. What are the pros and cons of BCAST on write-heavy namespaces?
5. Which mode uses `CLIENT CACHING YES` and why does connection affinity matter?
6. When does `OPTOUT` cut tracking metadata?
7. How can `NOLOOP` leave local entries stale after self-writes?
8. How do RESP3 pushes differ from RESP2 `REDIRECT` in delivering notifications?
9. Why does a successful Redis `PING` not prove tracking listeners are working?
10. After Redis connection loss, why clear/revalidate L1 instead of just reconnecting?
11. Can a request still put v20 locally after a listener already received invalidate v20? How does an epoch guard stop it?
12. Why can a global generation guard cause more false rejections than a per-key guard?
13. How must per-key epoch metadata manage its lifecycle to avoid ABA bugs and memory leaks?
14. When Redis key K feeds multiple derived cache entries, what must invalidating K clear?
15. Why might a DB commit without a Redis write produce no client tracking signal?
16. Does one Redis Streams consumer group broadcast every invalidation to all 12 pods?
17. If Redis fails over to a lagging replica, does tracking restore the latest DB version automatically?
18. How does Redis Cluster resharding complicate tracked connections and notifications?
19. Why are `refreshAfterWrite` or short Caffeine TTLs not strict consistency guarantees?
20. Which metrics prove Redis traffic dropped without increasing stale responses, p99, or DB QPS?

### 21.4. Conclusion and Application Principles

**Client-side caching** lets Caffeine L1 skip repeated Redis round-trips; **Redis `CLIENT TRACKING`** lets the server push **key or prefix invalidations** so JVMs know when to stop trusting local copies. Using it safely requires distinguishing RESP3 push vs. RESP2 redirect, per-key/BCAST/OPTIN/OPTOUT/NOLOOP options, keeping listeners bound to live connections/topologies, and handling disconnects by **refusing to trust caches from sessions that missed invalidations**.

No tracking flag solves DB transactions, stale origin revisions, read–invalidate–put races, Redis failovers, or post-clear stampedes on its own. Combine **canonical keys, immutable snapshots, `freshUntil`/revisions, atomic local publish guards, origin load budgets, and domain events/outboxes where required**, then verify via metrics and fault injection. Only then does **DATA_CACHING** cut latency and Redis/origin load while keeping correctness, freshness, and capacity under control.
