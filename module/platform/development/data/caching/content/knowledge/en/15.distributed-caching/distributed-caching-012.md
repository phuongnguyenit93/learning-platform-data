# Defining Application Behavior During Cache Cluster Topology Changes

A stable Redis cluster can change topology at any time: adding nodes to expand capacity, migrating hash slots to another node, promoting a primary after an outage, restarting nodes for maintenance, or upgrading network configs. For an application using the cache, those changes are not merely infrastructure ops work. A request may already be heading to an old address, a key may shift ownership to another shard, open connections may drop, and thousands of cache misses can suddenly surge toward PostgreSQL.

**The task is to define application behavior during cache cluster topology changes upfront**, instead of hoping the client library handles everything or treating every Redis error as a cache miss. The application must know when to **follow redirects**, when to **refresh topology**, when to **perform bounded retries**, when to **bypass cache to read the origin**, when to **return errors rather than untrusted data**, and how to protect freshness/consistency during transitions.

This lesson belongs to the **Distributed Caching** chapter of the **DATA_CACHING** module. The module aims to design caches that cut latency and origin load while controlling correctness, freshness, and capacity—practicing cache keys, TTL, eviction, invalidation, cache stampede protection, distributed caching with **Redis, Caffeine, and Spring Cache**, and operational measurement. Here we focus on **topology changes** in distributed caches and read/write path behavior under real load.

## 1. "Cache cluster topology changes" can mean several things

Not all topology changes are alike:

| Situation | What actually changes | How the application must react |
| --- | --- | --- |
| **Scale-out** | Add Redis nodes, redistribute hash slots | Update slot → node map and accept temporary redirects |
| **Scale-in** | Drain node, move slots elsewhere | Never pin endpoints of departing nodes |
| **Resharding** | Subset of slots moves between primaries | Handle both `ASK` and `MOVED` per Redis Cluster semantics |
| **Failover** | Replica promoted to primary replacing failed node | Refresh topology, handle dropped connections and potentially unsynced writes/metadata |
| **Rolling restart/upgrade** | Subset of nodes temporarily unavailable | Bounded timeouts and retries; avoid triggering a cache stampede |
| **IP/DNS/endpoint change** | Connection or advertised address changes | Redis Cluster client must reach the actual advertised node addresses |
| **Partition or quorum loss** | Part of cluster cannot serve normally | Never treat all errors as misses; define degraded mode |
| **Replication/read-preference change** | Reads may hit replicas instead of primaries | Assess replication lag and freshness contract |
| **Deploy-time serializer/namespace change** | App key/value contract changes, not physical topology | Schema versioning and compatible rolling deploys |

In this lesson, the focus is **Redis Cluster** when slots, nodes, or primaries change. **Redis Sentinel** and single-node failover setups are also useful to know, yet must not be conflated with Redis Cluster's hash-slot partitioning.

### Three layers of change to separate

1. **Control plane:** infrastructure decides which nodes, slots, primaries, and endpoints exist.
2. **Client data plane:** where the app sends `GET`/`SET`; whether it follows redirects and refreshes topology.
3. **Application semantics:** whether returned values are still valid, whether retrying cache puts is safe, and how the app behaves if the cache is temporarily unavailable.

A solid Cluster client handles most **routing**, yet cannot decide on its own **whether checkout prices may be stale**, **whether Redis errors should return `NOT_FOUND`**, or **what to do when invalidations are lost**.

## 2. Redis Cluster locates keys using hash slots

Redis Cluster uses **16,384 hash slots**, numbered `0` through `16383`. Each key maps to a slot based on Redis's hash function and **hash tag** rules. The cluster assigns slots to primaries; owning nodes can change during resharding, scaling, or failover.

Conceptually:

\[
\text{slot}(key)=\text{CRC16}(\text{hash-key})\bmod 16384
\]

where `hash-key` is either the full key or the **valid hash tag** inside `{...}` per Redis Cluster rules.

Illustrative example:

```text
catalog:product:t:A:id:p-42 -> slot S -> primary A
catalog:product:t:A:id:p-43 -> slot T -> primary B
catalog:product:t:B:id:p-42 -> slot U -> primary C
```

Do not treat `S`, `T`, `U` above as **actual slot numbers**; they only represent a plausible spread.

```mermaid
flowchart LR
    APP[API Cluster-aware Redis client] --> MAP[Local slot routing table]
    MAP -->|slot 0..5460| A[(Redis primary A)]
    MAP -->|slot 5461..10922| B[(Redis primary B)]
    MAP -->|slot 10923..16383| C[(Redis primary C)]
    A --> AR[(Replica A')]
    B --> BR[(Replica B')]
    C --> CR[(Replica C')]
```

Slot ranges in the diagram are an **illustrative split**. In real clusters, a node need not own a single contiguous range and topology can shift between two requests.

### Applications should not pick primaries by modulo over node count

A design flaw:

```java
// DO NOT: app assumes node = hash(key) % nodeCount.
int nodeIndex = Math.floorMod(key.hashCode(), redisNodeCount);
sendRequest(redisNodes.get(nodeIndex), key);
```

When adding or removing nodes, `redisNodeCount` changes and huge batches of keys route to the wrong address. Redis Cluster already provides **hash slots and redirection protocols**; use a **cluster-aware client** to maintain the slot → node map rather than inventing modulo node selection.

## 3. Where does the client learn topology?

A Redis Cluster client typically starts with **one or more bootstrap endpoints**, fetches topology/slot ownership, caches a **local slot map**, and routes commands to the node currently owning each slot.

```text
Startup:
  seed endpoints -> fetch topology -> build slot map

GET key K:
  compute slot(K)
  look up currently known owner node
  send GET to that node

When topology changes:
  server may return redirect or transient error
  client refreshes map / re-routes
```

Bootstrap endpoints **do not have to own every key**. The client uses them to discover the cluster, then connects to the node addresses returned in topology metadata.

### Common networking bug in containerized environments

A Redis node may advertise `10.1.2.3:6379`, while the API can reach it only via another hostname/port. The app connects to the bootstrap endpoint yet **cannot reach advertised node addresses**, causing timeouts or errors whenever slots resolve there.

Verify:

- Are the addresses/ports advertised by Cluster **reachable from the API network**?
- Are TLS and ACLs/credentials valid across all nodes?
- Do DNS/service discovery and routing change properly on failover?
- Does Kubernetes/NAT/proxying cause advertised addresses to differ from client-reachable addresses?
- Does the client library support the resolver or endpoint-mapping config required in that environment?

**Never "fix" this by hardcoding one node and routing everything through it**, unless infrastructure provides a Cluster proxy with an explicit routing contract. A normal Redis Cluster node is not a universal proxy for all slots.

## 4. Resharding: keys move without stopping the API

Suppose the slot holding `catalog:product:t:A:id:p-42` initially lives on primary A. The cluster adds primary D and moves that slot from A to D to balance load.

```mermaid
sequenceDiagram
    participant APP as API / Redis Cluster client
    participant A as Old primary A
    participant D as New primary D
    Note over A,D: Slot S migrating A -> D
    APP->>A: GET key in slot S
    A-->>APP: ASK slot S -> D (possible mid-transfer)
    APP->>D: ASKING; GET key on same connection
    D-->>APP: Value or cache miss
    Note over A,D: Slot S ownership transfer completes
    APP->>A: GET key using stale slot map
    A-->>APP: MOVED slot S -> D
    APP->>D: GET key
    D-->>APP: Result
```

Crucial point: **`ASK` and `MOVED` do not mean the same thing.** Apps should never write a naive "retry endlessly on redirect" loop without understanding the distinction.

### `MOVED`: slot ownership has changed

A conceptual Redis Cluster reply:

```text
-MOVED 12345 10.0.0.24:6379
```

It tells the client **this slot is now owned by another node**. The client should route the command to that endpoint and **update or refresh its routing table** per library mechanics.

If a client keeps using the stale map, it hits repeated `MOVED`s, adding round trips and latency. A client with well-tuned adaptive/periodic topology refresh learns the new ownership.

### `ASK`: temporary forwarding while a slot is migrating

A conceptual reply:

```text
-ASK 12345 10.0.0.24:6379
```

Mid-migration, some keys have moved while **slot ownership has not officially switched yet**. The client must send `ASKING` followed by the command to the target node **on that connection** per Redis Cluster rules. Do not treat `ASK` as a reason to overwrite the permanent slot map immediately.

With a compliant Redis Cluster client, apps rarely send `ASKING` manually. The developer's job is to **select and configure a Redis Cluster-aware client**, monitor redirect rates, and test resharding.

### Are `MOVED`/`ASK` cache misses?

**No.** They are routing metadata, not proof a key does not exist.

Wrong:

```text
GET -> MOVED
catch exception -> return null
business layer -> treats null as NOT_FOUND
```

Better:

```text
GET -> client follows redirects/refreshes topology within budget
     -> receives value or genuine nil
     -> if unreachable within budget, report CACHE_UNAVAILABLE
     -> business layer applies fallback/consistency policy
```

## 5. Other errors during topology transitions

Not every Redis error is a self-healing redirect:

| Signal / symptom | Typical context | Application behavior |
| --- | --- | --- |
| `MOVED` | Slot owner changed | Client follows redirect, refreshes topology |
| `ASK` | Slot migrating | Client sends command to temporary target using `ASKING` semantics |
| `TRYAGAIN` | Transient state while slots/keys migrate or op cannot proceed immediately | **Bounded** retry with backoff, never busy-loop |
| `CLUSTERDOWN` | Cluster unable to serve requests per cluster state | Mark cache unavailable/degraded; avoid infinite retries |
| `READONLY` | Write sent to node no longer writable (e.g., role switched) | Refresh topology/connections; controlled retry if command is safe |
| Connection reset/timeout | Node restart, failover, or network drop | Command outcome may be **uncertain**; handle retry/idempotency carefully |
| `CROSSSLOT` | Multi-key command uses keys in different hash slots against Cluster rules | **Key/command design bug**, never fixed by retries |
| Auth/TLS failure | Wrong permissions, certs, or endpoint | Fix config/security; never retry forever or silently fall back |
| Redis returns valid `nil` | Key absent on valid node | **Genuine cache miss**; load origin per policy |

**Classify errors explicitly** instead of collapsing everything into `catch (Exception) { return null; }`. Otherwise, the app cannot distinguish a nonexistent key from an isolated Redis Cluster, causing bad negative caching, duplicate origin loads, and hidden outages.

### Why bound redirects?

When topology shifts rapidly, a client might bounce from endpoint A to B to C. Leaving redirects/retries unbounded lets requests hang and ties up connections/threads.

Reasonable budgeting requires:

\[
T_{\text{cache-budget}}
\geq
T_{\text{connect}}
+ T_{\text{command attempts}}
+ T_{\text{redirect/refresh}}
\]

This is a **budgeting framework**, not a naive sum across arbitrary timeout mechanisms. Enforce an **overall request timeout** and measure end-to-end, preventing every retry from getting a fresh full timeout like a brand-new request.

## 6. Distinguish cache reads from cache writes when retrying

A client may auto-retry certain commands after redirects or network drops. Yet **not every command is safe to repeat unconditionally**.

| Command / scenario | Can retry safely? | Considerations |
| --- | --- | --- |
| `GET` | Usually retryable at cache layer | Value may have changed between attempts; still check freshness |
| `EXISTS`/`TTL` | Usually retryable | Result can legitimately vary due to time/eviction |
| Single-key `DEL` | Deletion is usually idempotent | Late old-event `DEL` can wipe a newer value, causing extra misses |
| `SET key value EX ...` | Repeating same payload can work, yet **resets TTL** and can overwrite newer state | Need source revision/CAS if concurrent writers exist |
| `INCR`/`DECR` | **Not** automatically safe to retry when server execution is unknown | Can double-count |
| `LPUSH`/`RPUSH` | Can insert duplicate items | Requires idempotency/dedup |
| Multi-field Lua script | Depends on script logic | Design replay-safe logic or tokens/idempotency |
| Acquiring lock via `SET NX` | Never treat timeout as "lock not acquired" | May have acquired lock while losing response; needs owner token logic |
| Lock release | Delete only when owner token matches | Never delete a newer holder's lock |

A `SET` timing out after a network glitch may already have **executed on the server** while the reply was lost. Therefore:

- **Never auto-retry all writes in one generic loop.**
- For versioned cache data, use **atomic put-if-fresh/CAS** so older versions never overwrite newer ones.
- If a retry could extend TTL, anchor hard deadlines from origin verification; never silently turn old data fresh.
- For non-idempotent side effects, use **idempotency keys**, re-read state, or move responsibility to the authoritative source.
- Keep metrics separate between **cache timeouts/ambiguous outcomes** and **cache misses**.

**Redis is a cache, not the sole decider of critical business transactions.** If Redis drops an increment during failover or double-counts on retry, the result cannot be treated like a durable DB transaction.

## 7. Failover: role changes differ from planned slot moves

In planned resharding, slots move from primary A to D. In **failover**, a primary stops serving and a replica is promoted to primary per deployment/quorum rules.

```mermaid
sequenceDiagram
    participant API as API / Cluster client
    participant OLD as Old primary A
    participant NEW as Replica A' -> Primary
    participant SRC as PostgreSQL
    API->>OLD: GET key
    OLD--xAPI: Connection reset / timeout
    Note over OLD,NEW: Cluster detects failure and switches roles
    API->>NEW: Reconnect/refresh topology via client
    NEW-->>API: Value, nil, or transient error
    Note over API: Check copy and freshness; bounded fallback
    API->>SRC: Load only if policy permits and needed
```

In typical Redis replication, primary-to-replica replication is **asynchronous**. On failover, writes close to the outage may **not have reached the promoted replica**. Never assume every previously ACKed `SET`/`DEL` survives every failover.

### Implications for caching

1. **Values can vanish:** previously hitting keys become misses post-failover.
2. **Old values can reappear:** if updates/invalidations did not reach the promoted replica, state can roll back relative to the old primary.
3. **Observed TTLs can shift:** never treat a timeout or failover as proof a key is still valid or deleted.
4. **Connections must re-establish:** old connection pools and topology maps may be invalid.
5. **Caffeine L1 does not know failover happened:** local entries persist and can go stale if invalidation infra was disrupted.

These risks matter even more if Redis stores **version floors, tombstones, or generations**. If a marker saying "revision 18 is known" disappears on eviction/failover, a reader carrying revision 17 may be accepted again. For strict consistency, store authoritative versions in **more durable registries** or verify at the origin before serving.

### Never promise absolute zero downtime

Topology refreshes, reconnects, and failovers can raise errors/latency over a window. Good design **bounds disruption duration, retries, and fallback load**, rather than pretending Cluster makes every transition invisible with zero failures.

## 8. Redis Cluster, Sentinel, and proxies: pick the right client mode

Deployment models use different discovery mechanics:

| Deployment model | How endpoints/owners are found | Suitable client |
| --- | --- | --- |
| Single-node Redis | Fixed or managed endpoint | Redis standalone client |
| Redis primary + replica via Sentinel | Sentinel tracks roles and resolves current primary | Sentinel-aware client or infra failover endpoint |
| Redis Cluster | Key → hash slot → node, `MOVED`/`ASK` redirects | **Cluster-aware Redis client** |
| Managed Redis behind contract-defined proxy | Proxy may hide routing/roles | Follow exact proxy docs and semantics; test failovers |

**Never point a standalone client at one Redis Cluster node** expecting that node to serve all keys. When requests hit slots owned elsewhere, non-cluster clients throw exceptions instead of following redirects.

Likewise, do not use Sentinel config expecting Redis Cluster slot redirects: Sentinel handles primary discovery for a replication group, not 16,384-slot partitioning.

Managed services may expose custom endpoints and topology abstractions. Verify **your actual environment's contract** instead of guessing from product names.

## 9. Spring Boot with Redis Cluster: configuring topology-aware clients

Spring Data Redis typically uses Lettuce or Jedis as its driver. For Redis Cluster, configure **cluster/bootstrap nodes, auth/TLS, timeouts, redirect budgets**, and **topology refresh** according to client capabilities.

Illustrative Spring Data Redis + Lettuce example (APIs may vary by library version):

```java
import java.time.Duration;
import java.util.List;

import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
class RedisClusterConfig {

    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        // Bootstrap endpoints must be reachable from the API.
        var cluster = new RedisClusterConfiguration(
            List.of("cache-0.internal:6379",
                    "cache-1.internal:6379",
                    "cache-2.internal:6379"));
        cluster.setMaxRedirects(5);

        var refresh = ClusterTopologyRefreshOptions.builder()
            .enablePeriodicRefresh(Duration.ofSeconds(30))
            .enableAllAdaptiveRefreshTriggers()
            .build();

        var clientOptions = ClusterClientOptions.builder()
            .topologyRefreshOptions(refresh)
            .maxRedirects(5)
            .build();

        var clientConfig = LettuceClientConfiguration.builder()
            .clientOptions(clientOptions)
            .commandTimeout(Duration.ofMillis(300))
            .build();

        return new LettuceConnectionFactory(cluster, clientConfig);
    }
}
```

**This config is for learning the concepts**, not default settings for every deployment. Integrate TLS/credentials via secret management, test your exact Spring Data Redis/Lettuce version, configure connect/socket timeouts, and check which options the driver supports. If Spring Boot auto-configures `RedisConnectionFactory`, adding a custom bean may override/affect auto-configuration; adapt to your app.

### Two topology refresh modes

- **Periodic refresh:** client polls topology on a schedule, learning changed slot owners even with low redirect rates.
- **Adaptive/event-driven refresh:** client triggers refresh on topology signals such as redirects or connection state; configure throttling to avoid refresh storms.

Not every request should trigger a full topology fetch. Continuous refreshing during cluster flaps creates **excessive control-plane load**. Tune intervals and triggers using client throttling, then measure redirects/topology refreshes under real traffic.

### Separate Cluster client config from cache strategy

`RedisCacheManager`, `@Cacheable`, and cache-region TTLs use Redis through the connection factory. They **do not automatically decide** what the app does when cache is unavailable, turn Redis into the transactional origin, or enforce business freshness/correctness.

Responsibilities should be clear:

1. **Driver:** Cluster routing, redirects, connections, TLS, timeouts.
2. **Cache adapter:** error classification, TTL, serialization, admission, version guards, metrics.
3. **Business service:** fallback/read-your-writes, authorization, deciding when authoritative origin reads are mandatory.

## 10. Cache miss must stay distinct from cache unavailable

A cache-aside read path needs **two distinct branches**:

```mermaid
flowchart TD
    A[GET via Cluster-aware client] --> B{Access outcome?}
    B -->|Valid value| C[Check revision/TTL/auth and return]
    B -->|Genuine Redis nil| D[Cache miss]
    B -->|Redirect/transient error| E[Driver retries/refreshes topology within budget]
    E --> F{Result obtained?}
    F -->|Yes| B
    F -->|Budget exhausted| G[Cache unavailable]
    D --> H[Load origin with single-flight/limits]
    G --> I{Business allows fallback?}
    I -->|Yes| H
    I -->|No| J[Return error/degraded response per policy]
    H --> K[Populate cache only if safe]
    K --> L[Return valid origin data]
```

Both **miss** and **unavailable** can trigger origin reads, yet they require **separate metrics and load caps**. If Redis goes down and 20,000 requests/second bypass straight to PostgreSQL, the DB can collapse even though cache was "only an optimization."

### Budgeting fallbacks

Suppose:

```text
API traffic:          12,000 requests/second
Caffeine L1 hit:      80%
Redis L2 requests:     2,400 requests/second

Redis temporarily unavailable:
  If all L1 misses bypass directly -> ~2,400 req/s to DB
  If DB safely handles 300 req/s -> hard limit required
```

This is a quantitative illustration: in practice, requests may run multiple SQL queries, and L1 hit rates shift when caches stop refreshing.

Safeguards include **per-key single-flight, bulkheads/semaphores, bounded queues, timeouts, rate limits, retry budgets, and endpoint prioritization**. Display content may serve stale **within hard deadlines**; checkout prices/inventory or sensitive permissions must never rely on stale copies for decisions.

## 11. When topology changes, should we flush the entire cache?

**Usually no.** Adding nodes or moving slots is not a business mutation of origin data. If a key still exists and remains valid post-resharding, the app need not delete it merely because its slot moved.

What to do instead:

- **Refresh routing tables**, rather than invalidating all business keys.
- **Keep TTLs and freshness metadata** per contract while values remain valid.
- Monitor actual misses/evictions induced by migration/failover.
- Spread workloads or canary topology changes to avoid spikes.
- If cache state becomes **untrustworthy** (e.g., lost invalidations, lost version floors, post-failover data rollback), handle via targeted **reconciliation/generations** instead of assuming every key is right.

### When should you proactively bump generations?

For example, after a major incident, the app determines some keys may hold pre-commit data because invalidations were lost. You can switch namespaces:

```text
catalog:product:v3:gen:81:t:A:id:p-42
catalog:product:v3:gen:82:t:A:id:p-42
```

New readers read generation 82 while generation 81 expires naturally. However, the current generation pointer must be stored and read via a mechanism reliable enough for your chosen consistency level. If the generation pointer itself lives in Redis and rolls back on failover, generation bumps **alone** cannot protect strong commitments.

**Never bump global generations just to fix a normal `MOVED`.** That turns millions of keys cold, spikes DB QPS, and destroys cache efficiency needlessly.

## 12. Multi-key commands and atomicity when slots move

Caches sometimes touch multiple keys together: value + version floor, value + lock, or related fields.

In Redis Cluster, multi-key operations must **obey hash-slot rules** for commands/transactions/scripts. Example:

```text
product:{t-A:p-42}:value
product:{t-A:p-42}:floor
product:{t-A:p-42}:refresh-lock
```

Sharing hash tag `{t-A:p-42}` maps all three keys to **the same slot** per Cluster rules, enabling multi-key Lua/transactions within Redis limits.

Conversely:

```text
product:t-A:p-42:value
product:t-A:p-42:floor
```

Two keys without matching hash tags **are not guaranteed** to share a slot, regardless of similar names.

### Critical warnings

- Multi-key `MGET`/`MSET` across different slots cannot be treated as cross-shard atomic. Some clients split into per-slot commands, yet results **do not gain joint atomicity**.
- Redis Lua scripts reading/writing multiple keys in Cluster must follow Redis's slot/key-declaration constraints; never assume scripts span arbitrary nodes.
- `WATCH`/`MULTI`/`EXEC` do not create cross-shard atomic transactions.
- Putting **an entire tenant in one hash tag** to co-locate all keys creates a **hot slot**, defeating distribution.
- While a slot is migrating, even same-slot multi-key commands can return transient errors like `TRYAGAIN` if keys sit mid-transfer; clients/apps need bounded retries.

### Atomicity of version guards

A cache pattern needs:

```text
onSourceCommit(rev=18):
  atomic:
    floor = max(floor, 18)
    if value.revision < floor: delete value

onCacheFill(candidate=rev17):
  atomic:
    if candidate.revision < floor: reject
    else if candidate.revision < value.revision: reject
    else: put
```

If `floor` and `value` do not share a slot, or `floor` is lost on failover, correctness breaks. For strict consistency, store origin revisions in a store more durable than cache, or verify at the origin. **Proper topology routing does not make versions right.**

## 13. Does Caffeine L1 help or hinder during Redis topology changes?

Per-JVM Caffeine L1 can **reduce Redis dependency over short windows**: L1 hits avoid Redis entirely during cluster resharding or failovers.

```text
Client -> Caffeine L1 -> Redis Cluster L2 -> PostgreSQL
             |
             +-- hit: zero Redis network call
```

Yet L1 also carries risks:

1. A writer commits and emits Redis Pub/Sub invalidation while Redis fails over, causing some nodes to miss the notification.
2. An instance retains stale heap entries even after Redis holds newer versions.
3. A newly restarted instance lacks L1 and fires extra GETs at a struggling Redis.
4. A nearly expired L2 value gets loaded into L1 and accidentally **resets its hard age** from the origin.
5. A slow request writes an old value back into L1 after a newer invalidation arrived.

### Local TTL must never extend origin deadlines

Suppose Redis L2 loads revision 17 at T=0 with hard deadline T=60. At T=55, L1 misses, reads L2, and applies `expireAfterWrite(20s)`. Without preserving metadata, L1 can return stale data at T=70.

Keep an envelope:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "tenantId": "A",
    "productId": "p-42",
    "priceMinor": 250000
  }
}
```

Every tier checks `hardExpiresAt` per policy without resetting on copy. Note that **age since source check** also cannot prove the origin hasn't changed right after; invalidation/revisions are still needed for tight freshness SLOs.

### Never assume Caffeine gets broadcast automatically

A Kafka record delivered to **one consumer in a consumer group** does not reach all Caffeine instances. Pub/Sub fans out to connected subscribers, yet is not a durable channel guaranteeing offline nodes receive missed messages. During Redis topology shifts, enforce **L1 TTLs, generation checks, reconnect reconciliation, or durable event streams** matching business freshness.

## 14. Invalidation during topology shifts: more critical than redirects

Suppose a writer commits a new price in PostgreSQL and a consumer runs `DEL` on Redis Cluster right as the key's slot moves from node A to node D.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant E as Invalidation consumer
    participant A as Redis primary A
    participant D as Redis primary D
    W->>DB: UPDATE price + COMMIT rev=18
    E->>A: DEL product key
    A-->>E: ASK/MOVED/transient error
    E->>D: Retry/redirect via Cluster client
    D-->>E: Delete succeeded or key confirmed absent
    E->>E: Ack event only after sufficient handling
```

If the consumer hits `MOVED`, **ignores the failure**, and ACKs anyway, the cache keeps the stale price until TTL—or even longer if TTLs are misconfigured. Design so that:

- Consumers use a **cluster-aware client** just like readers.
- **Idempotent invalidations** have retry budgets without infinite loops.
- **Offsets/events ACK only after successful execution** per pipeline contract.
- Persistent errors or bad events route to retry queues/DLQs/quarantine with a **recovery runbook**, never silently dropped.
- When multiple dependent keys exist, partial invalidation supports **idempotent retries** and tracks missed keys/regions.
- TTL/hard deadlines stay as a safety net for delayed events, never as a substitute for strict freshness guarantees.

**A `DEL` returning 0 is not necessarily an error:** the key may have expired, been evicted, or already been deleted. Never infer from `0` that "all L1 copies were cleared."

### Post-reshard race to test

Reader A reads DB rev 17 before writer commits rev 18. The post-commit consumer invalidates the key; slow Reader A finishes and `SET`s rev 17 onto the new owner. Routing worked flawlessly, yet **the cached value is wrong**.

Topology handling and **version-aware cache puts** are two independent layers of defense. Never confuse "followed `MOVED` cleanly" with "wrote the right revision."

## 15. Scale-out and scale-in: what changes in the application?

### During scale-out

Infra adds primaries and moves slots to new nodes. The application may observe:

- Higher `MOVED`/`ASK` rates during migration.
- Temporary Redis GET/SET p95/p99 spikes from redirects/networking.
- Certain multi-key commands needing bounded retries.
- New connections opening to new nodes; DNS/TLS/ACLs must work.
- Shifts in per-node CPU, network, and memory load.
- Hot keys still concentrating in one slot despite extra nodes.

**Never assume scale-out automatically splits one hot key across multiple primaries.** A single key stays in one slot; L1 or key/representation changes are better fits.

### During scale-in

Departing nodes drain slots elsewhere per infra procedures. If the API still hardcodes old endpoints, requests fail after nodes shut down.

Ensure:

1. Redundant bootstrap nodes or proper endpoint discovery.
2. Clients can refresh topology and connection pools.
3. Monitor error rates toward draining endpoints.
4. Reshard completely before shutting down nodes.
5. Remaining primaries/replicas meet availability policies.
6. Bound cache fallbacks as traffic shifts to remaining nodes.

This makes the app **resilient to topology changes**, rather than expecting the app itself to issue add/remove Redis node commands.

## 16. When failover happens mid-write

Consider a cache update:

```text
T0 API sends SET key=rev18 EX 60 to primary A
T1 Primary A may have already processed SET
T2 Connection drops; API receives no response
T3 Replica A' is promoted
T4 API retries against A'
```

At least two possibilities exist:

- `SET` did not run on A: retry is the first write.
- `SET` ran on A, reply was lost: retry is a **repeat write**, potentially resetting TTL or writing a version no longer fresh.

If A' never received A's update before failover, the new primary lacks rev18. That is a **cache durability/replication issue**, never to be confused with PostgreSQL commit state.

### Safety rules for applications

- **Never treat a Redis cache write ACK as proof a business transaction committed.**
- For versioned puts, use CAS/floors when preventing lower versions from overwriting.
- Never extend origin hard deadlines just because a `SET` retried.
- When side-effect outcomes are uncertain, use idempotency or re-read/verify state.
- When Redis version floors can disappear on failover, **reassess consistency claims** and plan recovery.
- Never make final business decisions like checkout prices or inventory reservations from an unverified Redis entry.

For pure cache-aside reads, if Redis fails to respond, reading the origin with load limits is reasonable since the origin remains authoritative—safe only when **fallback load is bounded** and latency/freshness contracts hold.

## 17. Cache error-handling paths need explicit budgets and outcomes

An API can define an internal contract:

```java
public sealed interface CacheLookup<T>
        permits CacheHit, CacheMiss, CacheUnavailable {}

public record CacheHit<T>(T value) implements CacheLookup<T> {}
public record CacheMiss<T>() implements CacheLookup<T> {}
public record CacheUnavailable<T>(String reason)
        implements CacheLookup<T> {}
```

Key point: **`CacheMiss` and `CacheUnavailable` are distinct states.** This Java sketch may need adjustments for generics/sealed types matching your Java version and style guide, yet stops exceptions from collapsing into `null`.

### Read-path pseudocode with authoritative source

```text
readProduct(actor, tenantId, productId, minRevision):
    authorize(actor, tenantId, productId)
    key = normalizedKey(tenantId, productId)

    result = redisClusterLookup(key, totalBudget=300ms)

    if result is CacheHit and
       result.version >= minRevision and
       freshnessPolicy.allows(result):
        return result.value

    if result is CacheMiss:
        return loadWithSingleFlightFromSource(key, minRevision)

    if result is CacheUnavailable:
        if policy.allowsFallback and sourceBulkhead.hasCapacity:
            return loadWithSingleFlightFromSource(key, minRevision)
        return SERVICE_UNAVAILABLE_OR_DEGRADED_RESULT

    # Hit, yet revision or TTL failed requirements:
    return loadFromSourceWithRequiredConsistency(key, minRevision)
```

**The 300 ms timeout is only an example**, not a standard threshold. Tune to your SLOs, ensuring combined retries/redirects never exceed the overall request deadline.

If the origin fails:

- Display metadata may serve stale **within disclosed limits** if allowed.
- Financial/sensitive permission data must **return errors** instead of deciding from expired copies.
- Never negative-cache a **timeout**, `CLUSTERDOWN`, or `MOVED` as `NOT_FOUND`.
- Never treat cache unavailability as permission to open thousands of concurrent DB connections.

## 18. Cache keys and hash tags during topology changes

Good keys are both business-accurate and Redis Cluster-friendly:

```text
catalog:prod:product:v3:t:tenant-A:id:p-42
catalog:prod:product:v3:t:tenant-B:id:p-42
```

Keys should capture service, environment, schema version, tenant, ID, and dimensions affecting output.

When two keys need **same-slot atomic operations**:

```text
catalog:prod:product:v3:{t-A:p-42}:data
catalog:prod:product:v3:{t-A:p-42}:revisionFloor
```

**Hash tags are a co-location tool, not a business-sync mechanism.** They merely route two keys to one slot; atomic compare-and-set still requires appropriate scripts/transactions and failure handling.

### Key-design bugs often exposed during resharding

1. Putting `{tenant-A}` on every key, cramming a hot tenant onto **one slot**.
2. Running `MGET` over IDs in different slots and hitting `CROSSSLOT`.
3. Running Lua scripts touching dynamically computed keys undeclared/unmanaged in Cluster mode.
4. Changing key schemas without versioning, causing older clients to mis-decode newer payloads.
5. Invalidating `product:id` while forgetting derived lists/searches/summaries.
6. Omitting tenant from keys, leaking another tenant's data for matching IDs.
7. Putting raw tokens/PII in keys and emitting full keys into metrics/logs.

Resharding/failover does not necessarily **create** these bugs, yet easily exposes them via error paths or untested concurrency timings.

## 19. Value sizes and hot shards when topology fluctuates

A hot key can draw tens of thousands of GETs/second. In Redis Cluster, adding primaries spreads **multiple keys**, yet a single key stays in one slot on one primary. With a 128 KiB payload at 5,000 GET/s:

\[
B \approx 5{,}000\times128\text{ KiB/s}
\approx 625\text{ MiB/s}
\]

That is returned payload alone—before protocol, replication, TLS, and client copies. During resharding, the **hot shard** may move from node A to node D, yet load on the hot key itself **does not vanish**.

Mitigations by bottleneck:

| Issue | Solutions to evaluate |
| --- | --- |
| Redis node overloaded by **hot-key hits** | Caffeine L1, shrink payloads, CDN where fitting, read replicas if consistency permits |
| DB overloaded by **hot-key misses** | Single-flight, bounded refresh, distributed coordination when needed |
| Oversized values | Projections, pagination, object storage, admission byte caps |
| Many keys expiring together post-migration | TTL jitter, concurrency caps, refresh scheduling |
| One tenant hogging resources | Quotas, policy isolation, key scoping, rate limits |
| Redis shard CPU spikes from aggressive adaptive topology refresh | Tune throttling/periodic refresh; never query topology on every GET |

**Never use distributed locks to fix 5,000 cache hits/second** when nothing is missing: locks do not reduce `GET`s on valid keys.

## 20. Observing topology and user impact

Monitor **Redis Cluster, client libraries, and the application together**. One "Redis up = 1" metric is insufficient.

| Layer | Metrics / signals | Questions to answer |
| --- | --- | --- |
| **Cluster** | `cluster_state`, assigned slots, node roles, unreachable nodes | Is the cluster serving as expected? |
| **Cluster** | Slot distribution, resharding progress, failover events | Where are keys moving, how long left? |
| **Redis node** | CPU, network, `used_memory`, `evicted_keys`, latency | Did another node become a hot shard? |
| **Client** | `MOVED`/`ASK` counts/rates | Are routing maps stale or migrations dragging on? |
| **Client** | Topology refresh attempts/successes/failures | Are clients learning new owners? |
| **Client** | Connection resets, timeouts, `TRYAGAIN`, `CLUSTERDOWN`, `READONLY`, `CROSSSLOT` | Transient faults or design errors? |
| **Client** | Redirect/retry counts and exhausted budgets | Are requests stuck in redirect loops? |
| **Cache** | Distinct hits/misses/unavailable | Is flaky Redis being miscounted as misses? |
| **Cache** | `cache_put_rejected_older_total`, revision gaps | Are stale loaders running post-failover/reshard? |
| **L1** | Hit ratio, entry age, invalidation delivery, reconnects | Is Caffeine masking Redis outages with stale data? |
| **Origin** | DB QPS, origin p95/p99, bulkhead rejections | Are fallbacks flooding the origin? |
| **User** | API p95/p99, 5xx/degraded rates, commit-to-visible | How much are customers impacted? |

**Never attach every cache key/tenant ID as metric labels**; unbounded cardinality breaks monitoring. For hot keys, use periodic top-K sampling, proper hashing/anonymization, and access-controlled traces.

### Measure each phase

```text
T0 resharding/failover starts
T1 Cluster updates slots/primaries
T2 Clients learn new topology
T3 MOVED/ASK/timeout rates return to baseline
T4 Cache hits and DB QPS stabilize
T5 User freshness meets SLO
```

**T2 does not equal T5.** Accurate routing does not prove every cache entry holds the right revision. For important data, sample and compare origin revisions or monitor commit-to-visible across real read paths.

## 21. Runbook for Redis cluster topology changes

### Before planned scale/reshard

1. **Capture baseline:** traffic, hits/misses, Redis/DB QPS, node CPU/memory, p95/p99, event lag, freshness SLO.
2. **Verify cluster-aware client:** bootstrap, slot routing, `ASK`/`MOVED`, max redirects, adaptive/periodic refresh.
3. **Check networking:** all advertised nodes reachable from app, TLS/ACLs/secrets accurate.
4. **Audit multi-key ops:** hash tags, Lua, `MGET`, locks/floors, and cross-slot bounds.
5. **Set fallback caps:** DB QPS budget, concurrency, timeouts, retries/backoff, circuit breakers.
6. **Prepare rollback:** if errors rise, tighten/enable origin load guards and coordinate infra halt/recovery per runbook.
7. **Verify L1 coherence:** TTL, invalidation fan-out, and missed-event handling.

### During topology transitions

- Watch redirect rates, timeouts, `TRYAGAIN`, and topology refreshes.
- Never automatically flush the whole cache upon seeing `MOVED`.
- Never raise retries infinitely to "wait out cluster stabilization."
- If misses/fallbacks surge, cap origin load before DB overloads.
- When slots become unreachable, treat as **cache degraded/unavailable**, never false `NOT_FOUND`.
- Keep sensitive decision paths on authoritative sources; return policy errors if unverifiable.
- When invalidation consumers error, **never ACK and drop events** if processing guarantees are required.

### Post-transition

1. Verify clients learned slot owners and redirects/errors returned to baseline.
2. Measure cache hits/misses, evictions, memory, and hot shards under new placement.
3. Monitor DB QPS/origin latency to avoid "Redis errors stopped yet DB is still stampeding."
4. Check L1 invalidation/reconnects, version gaps, and commit-to-visible.
5. Reconcile failed or delayed invalidation events.
6. Confirm zero duplicate side effects from retried non-idempotent commands.
7. Update capacity baselines and capture lessons from incidents/drills.

## 22. Resiliency and consistency test matrix

| Scenario | Expected behavior |
| --- | --- |
| Key's slot moves A → D during `GET` | Client follows `ASK`/`MOVED`; never treats redirect as `NOT_FOUND` |
| Client holds stale routing table post-reshard | Adaptive/periodic refresh or redirects teach new owner |
| 100 slots migrating simultaneously | Bounded redirects/backoff within budget; API never hangs indefinitely |
| Multi-key `MGET` spanning multiple slots | App/driver follows exact semantics or rejects; never expects atomic cross-slot |
| Lua needs value+floor yet keys span slots | Test fails clearly, fix hash tags/design; never retry pointlessly |
| New Redis Cluster node advertises unreachable IP | Client catches network error; never fakes cache miss |
| Primary lost mid-`GET` | Budgeted retry/failover; bounded fallback after budget |
| Primary lost after `SET` ran before ACK | Never assume un-executed; safe retry via revision/idempotency |
| `INCR` times out when server may have run it | Never retry unconditionally causing double increments |
| Failover loses recent Redis invalidation | Freshness contract recovers or bounds staleness |
| Redis version floor vanishes | Stop promising monotonicity beyond protection; fall back to origin checks |
| Consumer hits `MOVED` on `DEL` | Follows redirect, ACKs only after proper completion |
| One Caffeine instance misses invalidation | TTL/generation/reconciliation bounds staleness per SLO |
| Cluster-wide Redis unavailable | DB protected by single-flight/bulkheads/rate limits |
| Redis recovery triggers cold-miss storm | Load caps, selective prewarm, jittered retries apply |
| Hot key migrates to new node | Monitor hot shard, node CPU/network, and p99 |
| 5 MiB value replicated across many L1s | Admission/weight stays within RAM budget |
| Standalone client pointed at Redis Cluster | Tests catch unhandled redirects |
| Bootstrapping through a retired node | Redundant bootstrap/discovery handles seamlessly |
| Rolling deploy changes serializer | Key version/schema prevents mis-decoding old values |
| Lagging Redis/DB read replica | Never treats stale copy as meeting `minRevision` |
| Quota/ACL changes as cluster adds nodes | All nodes enforce consistent auth/connection rules |
| TLS cert or DNS shifts during failover | Client detects broken connections with alerts and runbooks |
| Invalidation event replayed after topology switch | Idempotent deletes/revision guards never roll cache backward |

Run tests **on a real or realistic Redis Cluster** with multiple API instances and continuous traffic. In-memory mocks cannot validate `ASK`/`MOVED`, slot migration, connection resets, or role promotions.

## 23. Design exercise: Redis Cluster scale-out during flash sale

System specifications:

```text
API: 16 Spring Boot instances
Caffeine L1: TTL 10s, cap 128 MiB/instance
Redis Cluster L2: 3 primaries + replicas, TTL 60s
PostgreSQL: authoritative source

Traffic:
  GET product-card: 12,000 req/s
  90% of requests target 100 product hot keys
  Some endpoints read category-page and price-view

Requirements:
  Display price: 99% of changes visible within 10s of commit
  Checkout price: verified at authoritative source
  Redis failover/resharding must not overload DB

Plan:
  Add 2 Redis primaries, migrate subset of slots off node A
  Mid-transition: MOVED/ASK spike, some Redis client timeouts
  A writer commits product p-42 rev 18 right as its slot moves
  Invalidation consumer hits redirect
```

### Questions

1. Why is a **standalone Redis client** pointing only at node A unsuitable for Redis Cluster?
2. How does `MOVED` differ from `ASK`? With `ASK`, why not update the permanent slot map immediately?
3. When Redis returns `TRYAGAIN`, what bounds should the retry policy enforce?
4. If the consumer hits a redirect on `DEL p-42`, may it ACK the event before invalidation actually finishes?
5. If `SET rev=18` times out during failover, does the app know for sure Redis didn't execute it? What should retries guard?
6. Why doesn't `MOVED` mean `NOT_FOUND`? What business bug comes from confusing them?
7. If 10% of traffic misses L1 while Redis is unavailable, how many requests/second could try bypassing to the origin? How should origin limits be set?
8. If L1 still holds rev 17 while Redis L2 was invalidated, how do you meet the 10-second freshness target?
9. If value and revision floor live in two keys, how should hash tags be designed for atomic comparison?
10. When Redis Cluster adds nodes, does one hot key automatically split GETs across two nodes? If not, what works better?
11. Which signals distinguish "client routing hasn't refreshed" from "DB slow due to cache miss storm"?
12. Post-scale-out, what must you measure to confirm **routing stabilized and data is fresh**, beyond `cluster_state=ok`?

### Calculation hints

With 90% L1 hits across 12,000 req/s, roughly:

\[
12{,}000\times(1-0.90)=1{,}200\text{ req/s}
\]

reach Redis L2. If Redis goes unavailable and all of those **automatically** bypass to the DB, the origin faces ~**1,200 loads/second**—before retries and secondary queries. You need single-flight, bulkheads/rate limits, and business-aligned fallbacks, **never unbounded origin load**.

For `p-42`, the consumer must use a Cluster client following `ASK`/`MOVED`; on prolonged errors, retry with backoff and keep the event un-ACKed until done. Caffeine L1 needs its own TTL/invalidation or version checks. For checkout pricing, cache is only a hint, **never the final verification source**.

### Acceptance checklist

- [ ] Client configured in Redis Cluster mode with redundant bootstrap endpoints.
- [ ] Distinguishes `MOVED`, `ASK`, `TRYAGAIN`, `CLUSTERDOWN`, `READONLY`, timeouts, and `CROSSSLOT`.
- [ ] Topology refresh and redirect limits configured and tested.
- [ ] All advertised node addresses reachable; TLS/ACLs correct.
- [ ] Never turns cache unavailability into `NOT_FOUND` or negative cache entries.
- [ ] Retry budget covers both redirects and timeouts without hanging requests infinitely.
- [ ] Cache writes enforce versions/idempotency where replays can happen.
- [ ] Multi-key commands and Lua obey hash slots; never assume cross-shard atomicity.
- [ ] Post-commit invalidations run through Cluster client with proper retries/ACKs.
- [ ] Never assumes Caffeine L1 was invalidated merely because Redis ran `DEL`.
- [ ] Enforces hard age and `minRevision` per freshness policy.
- [ ] Bounded DB fallbacks and anti-stampede controls during Redis outages.
- [ ] Tracks node CPU/network, `MOVED`/`ASK`, topology refreshes, retries, and cache unavailable.
- [ ] Tracks API p95/p99, DB QPS, cache hits/misses, and commit-to-visible.
- [ ] Drilled scale-out, scale-in, failover, and rollback.

## Conclusion

**Cache cluster topology changes are routine infrastructure events, yet application behavior during them must be engineered and tested proactively.** Redis Cluster can move slots, switch primaries, or go temporarily unavailable; clients must **route by slot, handle `MOVED`/`ASK` properly, refresh topology, reconnect, and perform bounded retries**. Applications must distinguish **genuine cache misses** from **cache unavailability**, avoid unconditionally repeating side-effecting writes, and prevent fallbacks from overloading the origin.

More importantly, **correct routing does not guarantee correct data**. Invalidations can lag, stale requests can populate caches right after slots move, version floors can disappear on failover, and Caffeine L1 can keep serving old copies. Combining **source revisions/CAS where needed, TTL/hard deadlines, post-commit invalidation, stampede controls, capacity caps, and commit-to-visible monitoring** lets distributed caches evolve topology while honoring promised freshness and latency bounds.
