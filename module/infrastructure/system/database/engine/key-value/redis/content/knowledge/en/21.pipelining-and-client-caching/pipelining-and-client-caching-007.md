# Client-Side Caching and Invalidation in Redis

## 1. Why Cache Inside the Application When Redis Already Exists?

Redis typically sits between a Java service and the primary database to accelerate reads. Even when data is already in Redis, every `GET` or `HGET` call still crosses the network and is processed by Redis. For values read repeatedly at high frequency, **a local cache inside the Java process** can eliminate most round trips.

For example, an online learning platform has 20 Java instances, each frequently reading course configuration:

```text
Without local cache:

HTTP request -> Java -> GET course:42:title -> Redis -> Java -> Response
HTTP request -> Java -> GET course:42:title -> Redis -> Java -> Response
HTTP request -> Java -> GET course:42:title -> Redis -> Java -> Response

With local cache:

HTTP request -> Java -> local cache HIT --------------------> Response
HTTP request -> Java -> local cache HIT --------------------> Response
HTTP request -> Java -> local cache MISS -> Redis -> cache -> Response
```

**The hard problem is not storing data, but evicting stale copies.** If an admin changes the title from "Redis Introduction" to "Redis in Practice", the JVMs holding the old title must learn that data changed.

Redis supports **server-assisted client-side caching**, known as **tracking**, starting in Redis Open Source 6.0. The server tracks keys a client may be caching or broadcasts notifications by prefix. When a key changes, the server sends an **invalidation** so the client evicts its local copy. The next read reloads from Redis.

**Lesson objectives**

1. Understand the relationship between Java in-process caching, Redis keys, invalidation messages, and TTLs.
2. Distinguish default tracking, `BCAST`, `OPTIN`, `OPTOUT`, `NOLOOP`, and `REDIRECT`.
3. Enable tracking over RESP3, and understand the two-connection RESP2 model where supported.
4. Design a bounded cache, handle races between read replies and invalidations, disconnects, and failovers.
5. Apply Java Jedis to cache read results and automatically evict stale entries.
6. Measure hit rate, invalidation traffic, RAM, p95/p99, and know when not to use it.

## 2. Two Cache Tiers and the Consistency Contract

A typical system has:

```text
        +-----------------------------------------+
        |             Java Service A              |
        |  Local cache: course:42:title = "..."   |
        +-------------------+---------------------+
                            |
                         cache miss
                            v
                       Redis primary
                            ^
                         writes
                            |
        +-----------------------------------------+
        |         Admin Service / Java B          |
        +-----------------------------------------+

Redis -- key invalidation push --> Java Service A
Java Service A -- evict local key --> next read reloads
```

Redis does not send new values as an automatic object-sync mechanism. **An invalidation message states that the held copy is no longer trustworthy**, not an updated payload. The client typically:

1. Reads a key from Redis and stores the result in local memory.
2. On a cache hit, returns the local value without querying Redis.
3. Receives an invalidation for the key → evicts all affected cache entries.
4. On the next read, fetches from Redis again and updates the local copy.

Key point: **`CLIENT TRACKING ON` only turns on server-side recording/emitting of invalidations.** It does not create a Java `HashMap`, does not turn `redis-cli GET` into a cache hit, and does not automatically delete objects inside your application. Storing the cache, bounding capacity, handling pushes, and recovering connections belong to the client library or application code.

### Does Client-Side Caching Provide Strong Consistency?

Never promise that every JVM instantly sees the exact same data version at every moment. A record may be modified while the invalidation push is still in transit; a Java request may already have begun processing with stale data. Redis tracking is an **invalidation notification mechanism**, not a distributed read-lock protocol or an ACID transaction across JVMs.

For account balances, recently revoked permissions, exact inventory, or strict read-your-writes requirements, define the source of truth and appropriate freshness checks; **bypass local caching** at critical decision points.

## 3. Support Matrix: Redis Version, RESP, and Java Clients

Redis environments can differ in version, protocol, and deployment mode.

| Deployment | Capabilities / Limits to Verify |
| --- | --- |
| Redis Open Source | Client-side tracking from Redis 6.0; RESP3 supports push on the data connection, RESP2 can redirect to a notification connection. |
| Redis Cloud / Redis Software | Per Redis compatibility docs, client-side caching requires database version 7.4+ and RESP3; **two-connection REDIRECT mode** from Redis Open Source is not supported. |
| Java Jedis | Supports client-side caching from Jedis 5.2+; modern Jedis 7.x builder API provides `CacheConfig` with RESP3. |
| Java Lettuce and other clients | Verify **automatic caching support** in your client version, not merely whether `CLIENT TRACKING` can be sent. |

Inspect on an authorized server:

```redis
INFO server
COMMAND INFO CLIENT
CLIENT TRACKINGINFO
```

`CLIENT TRACKINGINFO` arrived in Redis 6.2 and reports tracking status **of the calling connection itself**. If the client lacks permission to view info, handle `NOPERM` per ACL policy; never widen application account privileges just to experiment.

In `redis-cli`, connect using RESP3 with the corresponding flag:

```bash
redis-cli -3
```

This is an interactive session on a test Redis. Do not mix an Open Source RESP2 `REDIRECT` example assuming it also works on every Redis Cloud product.

## 4. Default Tracking Mode: Only Remembering Read Keys

In default tracking mode, Redis records keys read by a tracking-enabled connection. When a key changes, Redis emits an invalidation to connections tracking that key.

```text
Java A / connection A            Redis                     Java B
        |                            |                           |
        | -- CLIENT TRACKING ON ---> |                           |
        | -- GET lab:profile:42 --> |                           |
        | <-- "An" ------------------|                           |
        | [cache 42 -> "An"]         |                           |
        |                            | <-- SET ... "Binh" --------|
        | <-- invalidate: 42 -------|                           |
        | [delete local cache]       |                           |
        | -- GET lab:profile:42 --> |                           |
        | <-- "Binh" ---------------|                           |
```

Minimal commands on one RESP3 connection:

```redis
CLIENT TRACKING ON
GET lab:profile:42
```

Another client writes:

```redis
SET lab:profile:42 "Binh"
```

The tracked connection receives an invalidate notification (in RESP3, a **push message**) if it read and tracked that key per command rules. The application must handle the notification and remove the local copy.

### What Changes Trigger Invalidation?

- Updating the key via `SET`, `HSET`, `INCR`, etc.
- Deleting the key or mutating key-related data per Redis semantics.
- Key expiration or memory-policy eviction.
- Broader invalidation events such as database flush; the client must handle full-cache clear signals when required by protocol.

Redis may emit invalidations **even if the local client never actually cached the value**, since the server only knows the key was read/registered. It is a notice to drop any cached copy, not proof that "the value actually changed" under every business rule.

### The Tracking Table Is Bounded

In default mode, Redis keeps an **invalidation table** mapping tracked keys to client IDs. When the table reaches its configured cap, Redis may proactively invalidate older keys to free tracking metadata. As a result, client caches may see extra misses rather than staying stale due to an oversized tracking table.

```redis
CONFIG GET tracking-table-max-keys
INFO memory
```

Permissions for `CONFIG GET` and tuning methods depend on the product. Never raise the tracking table limit in production without sizing RAM for key and client counts.

## 5. BCAST: Broadcasting Invalidations by Prefix Instead of Per-Read Keys

`BCAST` (*broadcasting mode*) replaces the "remember keys the client read" model with a "subscribe by prefix" model. Redis no longer tracks a table of every read key, yet sends notifications **for every mutation matching the prefix**, even if the application never cached that key.

```redis
CLIENT TRACKING ON BCAST PREFIX lab:catalog:
```

With this configuration, these writes:

```redis
SET lab:catalog:course:42 "Redis Fundamentals"
SET lab:catalog:course:77 "Computer Networks"
```

match the `lab:catalog:` prefix, so the subscribed connection receives invalidations. Changes to `lab:session:42` fall outside that prefix.

### Where Do BCAST and Default Tracking Differ?

| Criterion | Default Tracking | BCAST |
| --- | --- | --- |
| Does server remember keys the client read? | Yes. | No per-key→client table needed in this mode. |
| Does client get invalidations for unread keys? | Usually no. | Yes, if keys match a registered prefix. |
| Server-side tracking RAM | Grows with tracked keys/clients. | Usually saves tracking-table RAM, though prefix metadata still exists. |
| Invalidation network cost | Mostly for keys actually read. | Can be large if prefixes are broad and write rates high. |
| When suitable | Selective reads with manageable tracked count. | Clean namespaces, moderate writes, prefix-wide invalidation needs. |

Redis allows multiple `PREFIX` options with `BCAST`, though you must **avoid overlapping prefixes** in the same configuration, such as `foo` and `foobar`. Omitting `PREFIX` with `BCAST` widens the scope drastically; Redis can send invalidations for every mutated key. Never enable keyspace-wide `BCAST` on a write-heavy system merely to save tracking-table memory.

`PREFIX` is an option of `BCAST`, **not an arbitrary key-name filter for default tracking mode**.

## 6. OPTIN and OPTOUT: Selecting Which Reads to Track

Not every piece of data read from Redis is worth caching. A constantly changing view counter and a course config changing once a month require very different strategies.

### OPTIN: Do Not Track by Default, Opt In Specific Commands

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET lab:course:42:title
GET lab:metrics:views
```

`CLIENT CACHING YES` affects **the very next command** on the same connection, so `GET lab:course:42:title` is opted in. The subsequent `GET lab:metrics:views` **is not automatically opted in**. To cache another key, opt in again before its read command.

When the command immediately following `CLIENT CACHING YES` is `MULTI` or a Lua script, tracked scope follows specific Redis rules; never assume an intermediate pipelined command preserves opt-in for your intended read.

### OPTOUT: Track by Default, Exclude Specific Reads

```redis
CLIENT TRACKING ON OPTOUT
GET lab:course:42:title
CLIENT CACHING NO
GET lab:metrics:views
GET lab:course:77:title
```

`CLIENT CACHING NO` excludes the **next** read from tracking. Both title reads are tracked by default; the `views` counter read is skipped. This is server-side; to keep the counter out of the local cache, the client must also choose **not to store** that response locally.

### Which Mode Should You Pick?

- **OPTIN** suits a small set of very hot, rarely changing keys; minimizes metadata and messages.
- **OPTOUT** suits workloads where most queries benefit from caching and only a few reads need exclusion.
- **Default tracking** is simpler when the client caches many reads and wants automatic server tracking.
- **BCAST** makes a different trade-off: skip tracking individual read keys in exchange for prefix-based invalidation traffic.

The modes supported by a **client library** may be narrower than raw Redis protocol options. Never inject `CLIENT CACHING YES` into a connection managed automatically by a cache library without knowing how it handles state.

## 7. NOLOOP: Suppressing Invalidations Caused by Your Own Writes

Suppose a Java instance reads `lab:course:42` and writes a new value itself. Receiving an invalidation immediately from its own write can unnecessarily evict the local copy it just updated.

```redis
CLIENT TRACKING ON NOLOOP
```

`NOLOOP` tells Redis **not to send invalidations back to that connection for changes performed by that same connection**. It works with both default tracking and BCAST.

**Important pitfall:** in default tracking mode, when a key is modified by your own connection, Redis still removes the existing tracking entry for that key even though `NOLOOP` suppressed the message. To keep receiving invalidations when **another client** writes later, the client must **re-read/re-track the key**.

Never treat `NOLOOP` as a blank check to keep local cache entries after every write:

- If the write fails, a pre-updated local cache becomes wrong.
- If two clients write consecutively, ordering and external invalidations must still be respected.
- If a write modifies multiple fields or TTL, the local cache needs the full effect, not just one String.
- If Redis fails over or the connection drops, untrusted local entries must be evicted.

With Java libraries that already provide invalidation/write-through mechanics, use the library's configuration instead of manually toggling `NOLOOP` without understanding tracking lifecycles.

## 8. RESP3 Push and RESP2 Redirect Differ

### RESP3: Receiving Invalidations on the Same Connection

RESP3 supports **push messages**, allowing one connection to receive normal command replies alongside async notifications. This is usually the cleanest integration path for caching-capable clients:

```redis
HELLO 3
CLIENT TRACKING ON
GET lab:course:42:title
```

When another client runs `SET lab:course:42:title ...`, the tracked connection receives an invalidate push. The Java client needs a protocol decoder that **distinguishes pushes from pending command replies**.

### RESP2: Two-Connection Model in Redis Open Source

RESP2 lacks RESP3-style multiplexed push frames. Redis Open Source supports routing notifications to a separate connection via `REDIRECT`:

```text
Connection I (notification, RESP2):
    CLIENT ID                  -> e.g. 18
    SUBSCRIBE __redis__:invalidate

Connection D (data, RESP2):
    CLIENT TRACKING ON REDIRECT 18
    GET lab:course:42:title

Connection W (writer):
    SET lab:course:42:title "New Title"

Connection I receives invalidation notifications for tracked keys.
```

**This diagram shows three separate connections**: client ID `18` is only an example—use the real ID returned by Redis on connection I. Messages on `__redis__:invalidate` are routed **to the designated connection**, not broadcast like a regular Pub/Sub channel to every subscriber.

The notification payload can contain a list of keys, so never parse it as a single String key. A flush event can carry a *null* signal instructing the client to clear its entire cache.

**Product restriction:** per current compatibility documentation, Redis Cloud/Redis Software **does not support REDIRECT/two-connection mode** and requires RESP3, so you cannot copy this RESP2 example blindly across all environments. Check target product capabilities before choosing a notification-connection architecture.

## 9. Invalidation Is Not Keyspace Notifications or Business Pub/Sub

Redis also has keyspace notifications and `PUBLISH`/`SUBSCRIBE`, serving different purposes from tracking:

| Mechanism | Goal | What to Note |
| --- | --- | --- |
| **CLIENT TRACKING** | Server-assisted invalidation for client caches. | Bound to read connections/prefixes; supports push or redirect depending on product. |
| **Keyspace notifications** | Watch selected keyspace event types per Redis config. | Different config, event types, and scope; unaware of which local cache entries exist. |
| **Business Pub/Sub** | Broadcast app-generated events like "course published". | Requires active producer publishing and custom disconnect/subscriber handling. |
| **Self-managed local TTL** | Evict cache after a duration. | Blind to immediate Redis changes; values stay stale until expiry. |

Tracking does not guarantee delivering replayable **business events**. An invalidation is a hint to drop a local copy, not a replayable changelog. If you need audits, event streams, or durable message delivery, use Redis Streams or an appropriate messaging system.

Never build business actions like "deduct balance on invalidation"; notifications can arrive multiple times or for changes that don't mean what the client assumes.

## 10. Race Condition Between GET Responses and Invalidations

A dangerous bug occurs in **two-connection** setups: connection D reads data while connection I receives invalidations.

```text
T1: D -> Redis: GET foo          (reads "old" value)
T2: Writer -> Redis: SET foo new
T3: I -> Java: invalidate foo   (Java deletes local cache foo)
T4: D -> Java: "old"            (reply arrives late)
T5: Java caches "old" again     (BUG: resurrected stale data)
```

If the app simply waits for a `GET` reply and puts it into the cache, it can store a stale value **after invalidation already ran**.

### Protection Pattern: Reservation + Generation/Version

A client-side design places a *loading* placeholder or captures the key's **generation** before sending `GET`:

```text
onCacheMiss(key):
    generationAtStart = generation[key]
    markFetchInProgress(key, generationAtStart)
    sendGET(key)

onInvalidation(key):
    generation[key] = generation[key] + 1
    removeCachedValueAndInFlightReservation(key)

onGETReply(key, value, generationAtStart):
    if generation[key] != generationAtStart:
        doNotStore(value)
        optionallyRefetch(key)
    else:
        storeWithLocalTTL(key, value)
```

**Key takeaway:** if an invalidation happens after a read starts but before its reply is processed, **do not insert the old reply into the cache**. What value you return to the current caller also depends on your chosen consistency contract; sensitive flows may re-read or require versions/checkpoints.

On a single RESP3 connection, reply and push order is preserved on the protocol stream, sharply reducing **cross-connection** reordering. Yet when apps use thread pools, async callbacks, or shared caches across multiple connections, you still need synchronization in Java. Never assume "using RESP3" alone prevents all concurrency bugs in code.

## 11. Disconnects, Reconnects, and Failovers: Fail Safe

If the invalidation connection drops, Java can keep serving local copies without **knowing** which keys changed on Redis. This easily produces long-lived stale caches.

**Safety rule:** whenever the invalidation channel is lost or suspected compromised, **clear all cache state depending on that channel**, cancel/discard in-flight loads, re-establish tracking, and only resume caching once the channel is ready.

```text
Tracking OK:
   local cache ENABLED
          |
          +-- disconnect / heartbeat timeout / broken redirect
          v
   local cache FLUSH
          |
   reconnect + re-enable tracking
          |
   reload on cache miss
          v
   local cache ENABLED
```

With connection pools, identify **every connection participating in tracking**; losing one connection can drop tracking for a subset of keys. Well-designed cache libraries flush when a relevant connection drops; do not try deleting only entries tagged to one connection ID unless you can prove the mapping is exact.

### Signals to Detect

- TCP/TLS disconnect, timeout, reconnect, or node switch.
- Redirect target connection gone (`broken_redirect` in `CLIENT TRACKINGINFO` where supported).
- Missing heartbeats/PING beyond allowed threshold.
- Failover or Redis Cluster resharding changing connections and tracking state.
- Full-cache invalidation signals such as database flush.

**Never** rely on a long local TTL as the sole defense for a dead notification channel. Max TTL is an extra guardrail; when tracking loss is detected, flush immediately.

## 12. TTLs, Negative Caching, and Invalidation Scope

### Redis TTL and Java TTL Are Two Separate Clocks

```redis
SET lab:course:42:title "Redis Introduction" EX 300
TTL lab:course:42:title
```

The Redis key expires in 300 seconds. If the JVM caches it **without knowing or respecting TTL**, it can retain expired data if notifications arrive late or get missed.

A safe policy typically enforces:

```text
localExpireAt <= min(redisExpireAt (if known), now + maxLocalTTL)
```

Never assume Redis `GET` returns TTL automatically. To read TTL, clients can use `PTTL` or library mechanisms; because those are separate commands, account for races and pick conservative policies. Never rely on a stale previously-read TTL to guarantee the key's deadline hasn't shifted since.

### Negative Caching

When `GET` returns nil because a key doesn't exist, the local cache might want to record "not found" to avoid hammering Redis. However, another client can `SET` that new key right afterward.

Only negative-cache when the tracking library/contract guarantees invalidations for read-but-absent keys, paired with a **short local TTL** and reconnect flushing. Never treat "nil on an earlier read" as proof a key will never exist.

### Invalidations Are Per-Key, While Local Entries May Be Per-Query

A Hash can be queried via:

```redis
HGET lab:profile:42 name
HGET lab:profile:42 city
HGETALL lab:profile:42
```

An application/library may cache responses keyed by **command + arguments**, rather than just `key` as the cache entry name. When the Hash key mutates, the client must evict **all cached responses depending on that key**, not just `HGET name`.

Likewise, `MGET a b` and `MGET b a` are two queries with differently ordered results. An invalidation for `a` must evict cached results referencing `a` regardless of query shape. Use a cache client with proper dependency indexing instead of writing a naive map that misses query variants.

## 13. Connecting Pipelining and Client-Side Caching

**Pipelining** and **client-side caching** both cut communication overhead, yet solve different problems:

```text
Pipeline:
   send multiple commands -> cut round trips / sequential reply waits
   server still executes every command sent

Client-side cache:
   cache HIT -> sends NO read command to Redis at all
```

For 100 unread keys, pipelining `MGET` or multiple `GET`s optimizes the network trip. If 90 keys already have valid local copies, client-side caching skips 90 reads altogether. The two combine nicely, though pipelining provides no invalidation.

### Points to Test When Combining Both

1. **RESP3 pushes can interleave with replies**: the library must decode properly and never mistake an invalidate push for a pipelined `GET` reply.
2. With `OPTIN`/`OPTOUT`, `CLIENT CACHING YES/NO` applies to the next command **on the same connection**; send order must be strictly preserved.
3. `MGET` returns one result spanning multiple keys: invalidating any participating key must evict the corresponding entry.
4. Pipelining is **not atomic** and not a transaction; mutations can interleave while commands execute.
5. Never use huge pipelines and local caches to mask invariants that actually require `MULTI/EXEC` or Lua.

For workloads dominated by **cache hits**, pipelining helps less because few Redis commands remain. For batched cache-miss workloads, combining pipelining/multi-key commands cuts reload latency.

## 14. Java Jedis: Enabling Real RESP3 Client-Side Caching

Jedis provides client-side caching in supported versions. The example below uses the **Jedis 7.x API** with `RedisClient` and `CacheConfig` on a Redis Open Source/Redis deployment supporting RESP3 tracking. Keys use the `lab:` test namespace.

```java
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.RedisProtocol;
import redis.clients.jedis.csc.Cache;
import redis.clients.jedis.csc.CacheConfig;

public class RedisClientSideCacheExample {
    public static void main(String[] args) {
        var protocolConfig = DefaultJedisClientConfig.builder()
                .protocol(RedisProtocol.RESP3)
                .build();

        CacheConfig cacheConfig = CacheConfig.builder()
                .maxSize(1000)
                .build();

        try (RedisClient client = RedisClient.builder()
                .hostAndPort(new HostAndPort("localhost", 6379))
                .clientConfig(protocolConfig)
                .cacheConfig(cacheConfig)
                .build()) {

            String key = "lab:course:42:title";
            client.set(key, "Redis co ban");

            String first = client.get(key);   // Cache miss: reads Redis.
            String second = client.get(key);  // Cache hit if not invalidated.

            System.out.println("first = " + first);
            System.out.println("second = " + second);

            // Proactively evict local responses depending on key.
            Cache cache = client.getCache();
            cache.deleteByRedisKey(key);

            // Next read reloads from Redis.
            System.out.println("after local eviction = " + client.get(key));

            // When needing to reset the entire local cache:
            cache.flush();
        }
    }
}
```

**Explanation and limitations:**

- `CacheConfig.builder().maxSize(1000)` bounds entry count per client mechanism—**not 1,000 bytes**, and it does not cap JVM RAM at a fixed byte limit.
- `RedisProtocol.RESP3` enables receiving pushes/invalidations via the library; the library must also handle connection-close transitions.
- The first `client.get()` hits Redis, while the second can be served from local cache. A cache hit only occurs if the cache wasn't invalidated between the two calls.
- `cache.deleteByRedisKey(key)` deletes **locally**, not `DEL key` on Redis.
- `cache.flush()` clears the client cache, not Redis `FLUSHDB`/`FLUSHALL`.
- Across multiple JVMs, each instance manages its own local cache; invalidations must be received and processed by each instance independently.

The example omits a password because it targets a local test Redis. **Production** must configure auth/ACL, TLS, timeouts, pooling, and cache policy per infrastructure. Exact APIs/capabilities vary across Jedis 5.x, 6.x, 7.x, and 8.x; pin dependencies and verify Javadocs for your exact version.

### Testing Invalidation Between Two Java Clients

For automated verification, keep the caching client **open**, then modify the key from another connection:

```redis
SET lab:course:42:title "Redis nang cao"
```

Once the client **receives and processes the invalidation**, the next `client.get(key)` call should fetch the new value. Never run the Java snippet above and close the client immediately before writing from Redis CLI: there would be no live client left to observe notifications.

An integration test should use synchronization/bounded waiting instead of a fixed `Thread.sleep(100)` assuming it always suffices. Network push delivery and handler threads should be verified with events or deadline-bounded polling.

## 15. Testing with redis-cli: Three Connections and One Mutation

**Preparation:** use a test Redis, Redis Open Source 6+ with tracking support, and a `redis-cli` supporting RESP3. The commands below run **in separate terminals**, not pasted sequentially into one connection, to simulate multiple clients.

### Terminal C — Reading Connection with Tracking

```bash
redis-cli -3
```

In terminal C:

```redis
CLIENT TRACKING ON
GET lab:tracking:hello
CLIENT TRACKINGINFO
```

To see a real value, set the key beforehand from terminal W. If the key does not exist yet, `GET` returns nil; tracking still follows Redis's read-key tracking rules.

### Terminal W — Independent Writer

```bash
redis-cli -3
```

In terminal W:

```redis
SET lab:tracking:hello "version-1"
SET lab:tracking:hello "version-2"
```

Terminal C may display invalidate pushes for the tracked key. After receiving an invalidation, read again to re-register tracking:

```redis
GET lab:tracking:hello
```

**Note:** interactive `redis-cli` helps **observe the protocol**, but Redis CLI does not implement a local cache like Jedis. When C sends `GET` again, that command still goes to Redis; never mistake it for a cache hit.

### Testing BCAST with an Unread Key

On another RESP3 connection:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:catalog:
```

From the writer:

```redis
SET lab:catalog:course:42 "updated"
```

The `BCAST` connection receives an invalidation even without ever running `GET lab:catalog:course:42`. This clearly contrasts with default tracking.

## 16. Designing a Safe Local Cache for a Java Service

If implementing or customizing a cache, decide at least six components:

| Component | Design Question |
| --- | --- |
| **Cache key** | Keyed by Redis key or command + args? Dependent on tenant/locale/schema version? |
| **Value encoding** | Do Strings, Hash fields, or JSON DTOs need separate serializers/versions? |
| **Capacity** | Entry count and heap byte limits, LRU/LFU or TTL eviction? |
| **Lifetime** | Max local TTL, Redis TTL, and how TTL updates are handled? |
| **Invalidation** | Who receives pushes, key→cache-entry index, flush/null handling, GET races? |
| **Recovery** | Reconnect/failover, pool disconnects, tracking state, generation, and cache clearing? |

### A Sound Cache Strategy

```text
cacheKey = (tenantId, redisKey, command, orderedArguments, schemaVersion)
cacheEntry = (value, expireAt, generation)

get():
    if entry exists and unexpired -> return entry
    else -> read from tracking-enabled Redis
            receive reply safely relative to invalidation
            store with TTL and memory cap
```

Never let users supply raw Redis keys into a cache without validating tenant/authorization scope. A cache shared across accounts leaks data if the cache key omits permission scope or reuses one user's response for another.

### Cache Stampede After Invalidation

A hot key like `catalog:homepage` might be cached across 100 JVMs. When it changes, all 100 JVMs evict their local copies simultaneously and hit Redis together, causing a **thundering herd**.

Mitigations:

- Use single-flight/request coalescing within **each JVM** when multiple threads miss simultaneously.
- Add refresh jitter or controlled warm-up for measured ultra-hot keys.
- Keep sensible local TTLs and avoid expiring all keys at the exact same instant.
- Consider read-through cache clients and batching on reload.
- Where stale-while-revalidate is allowed, document **staleness bounds** explicitly and exclude security/settlement data.

## 17. Measuring Effectiveness: Cache Hits, Network, and Invalidation Cost

You cannot conclude client-side caching works well merely because a second `GET` looks faster. Measure on a production-like workload:

```text
cacheHitRate = localHits / (localHits + localMisses)
missRate     = 1 - cacheHitRate
```

For example, out of 1 million reads in a window, 850,000 hit locally and 150,000 query Redis:

```text
hitRate = 850000 / 1000000 = 85%
```

Roughly 85% of reads in that measurement avoided running Redis queries (assuming proper client integration and no extra commands per hit). Yet do not assume Redis CPU drops by exactly 85%, because:

- Writes still go to Redis.
- Misses may trigger additional related commands.
- Invalidation pushes and tracking metadata still generate load.
- Cached values vary in bytes and CPU cost.
- Effects on queues, networks, Redis pipelining, and connection pools can be non-linear.

**Recommended metrics**

| Metric | What to Observe |
| --- | --- |
| Local hits/misses and hit rate | Fraction of reads avoiding Redis, by endpoint/key class. |
| Invalidations received/sec | How often cached keys mutate and push overhead. |
| Local evictions by TTL/capacity | Are we caching too many rarely reused keys? |
| Reconnect/flush count | Stability of the tracking channel. |
| Cache memory bytes and entry count | Heap/GC pressure and OOM risk. |
| Redis ops/sec, network bytes/sec | Did Redis/network load actually drop? |
| API p50/p95/p99 latency | Request experience, especially during invalidation bursts. |
| Redis `INFO memory`, `INFO clients` | Server resource and connection tracking. |

`MONITOR` on a test Redis can verify whether repeated `GET`s still hit the server. **Never leave `MONITOR` enabled in production** just to measure hit rate: it adds heavy overhead and exposes commands containing sensitive data.

### Comparing Four Configurations

1. No local cache.
2. Local cache with fixed TTL only.
3. Default tracking with client cache.
4. `BCAST` with targeted prefixes (only where supported by client/deployment).

Measure under identical load, key sets, read/write ratios, value sizes, and warm-up durations. Specifically test workloads with keys that are both very hot and frequently updated; low hit rates plus heavy invalidations can make tracking **worse** than no cache at all.

## 18. Cluster, Replication, Security, and Multi-Instance Deployments

### Redis Cluster

Redis Cluster shards keys across hash slots on multiple nodes. When a client reads across primaries/replicas, cache tracking and invalidations must work across the **topology the client is connected to**. Never assume `CLIENT TRACKING ON` on one socket tracks keys on every node as desired.

Pick a **cluster-aware client with CSC support**, verifying specifically:

- Per-node connections and tracking state after `MOVED`/`ASK`.
- Failovers, slot migrations, replica reads, and reconnects.
- Any invalidation fan-out or cache flush behavior implemented by the library.
- Read requests already in flight during topology changes.

If you cannot prove keys on new nodes remain properly tracked and invalidated, the safe rule is to **flush cache and re-establish tracking** on topology changes.

### Replication and Freshness

When using replica reads, replicas can trail the primary due to asynchronous replication. Client-side caching does not make replica data "strictly current", even when invalidation works. Distinguish **staleness from replication lag** from **staleness from an un-invalidated local cache**.

### Security/ACL and Sensitive Data

- Application accounts need permissions for the tracking/cache commands used and allowed keys; never grant full admin rights.
- Local caches keep data inside JVM heap, increasing exposure in heap dumps, logs, or memory inspection. Never cache tokens, secrets, or sensitive sessions by default without explicit protection policies.
- Partition caches by tenant/authorization whenever the same Redis key could be interpreted differently per user.
- For recently revoked permissions, enforce authoritative security checks rather than assuming instant invalidation delivery.

## 19. Common Errors and Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `CLIENT TRACKING ON` returns `OK`, yet Java still sends every `GET`. | Server tracking enabled without client-side local cache configured. | Use a client/cache implementation that actually caches; check hit rate. |
| No invalidate push visible in `redis-cli`. | Not using RESP3, key not tracked, already invalidated earlier, or wrong connection. | Run `redis-cli -3`, re-read key, inspect `CLIENT TRACKINGINFO`. |
| `CLIENT TRACKINGINFO` does not exist. | Older Redis version or incompatible endpoint. | Check `INFO server`; verify version compatibility. |
| `REDIRECT` works on OSS but fails on Cloud. | Product restricts to RESP3 and omits two-connection mode. | Use product-compatible RESP3 CSC. |
| `BCAST` pushes too many notifications. | Prefix too broad or omitted. | Narrow prefixes, measure write rate; consider default tracking. |
| `PREFIX` rejected. | Used without `BCAST` or overlapping prefixes. | Check syntax/prefix overlap and selectivity. |
| `OPTIN` misses expected key tracking. | Missing `CLIENT CACHING YES` immediately before read or wrong connection. | Check command order and connection affinity. |
| `OPTOUT` still caches counters. | Client stored reply even though server skipped tracking. | Exclude in both client cache policy and server tracking. |
| `NOLOOP` retains stale data after another writer updates. | Failed to re-track key after own connection wrote. | Re-read/re-track or use a cache library handling it properly. |
| Received invalidate yet stale data cached afterward. | Delayed GET reply arrived after invalidate across two connections. | Placeholder/generation check before storing reply. |
| After network outage Java serves stale data for long time. | Failed to flush cache when invalidation channel dropped. | Fail-safe flush, reconnect, and re-enable tracking. |
| Cache exhausts JVM memory. | No max size, huge values, or too many command/arg variants. | Cap cache bytes/entries, set TTLs, eviction policy. |
| `MGET` returns partially stale data. | Local cache fails to invalidate entries depending on mutated key. | Key-dependency index, test multi-key queries. |
| Redis latency climbs after enabling CSC. | High invalidation rate, many tracked keys/clients, broad BCAST prefixes. | Measure traffic and tracking table; narrow cached objects. |
| Cluster failover corrupts cache freshness. | Tracking not re-established on new topology. | Use cluster-aware client, flush/reconfigure on failover. |
| Changed title yet dashboard shows old value. | Additional cache/CDN/app layers or wrong cache key. | Audit all cache layers and authorization scope. |

## 20. Choosing a Solution by Workload

| Data Type | Initial Recommendation | Reason |
| --- | --- | --- |
| Course config, slow-changing product metadata | Try default tracking or `OPTIN` client cache. | High read repetition, rare invalidations. |
| Hot user profiles with occasional updates | Try tracking with capped local TTL. | Saves round trips while protecting tenant/auth scope. |
| Leaderboards changing every second | Skip caching or tiny TTL per SLA; benchmark carefully. | Heavy invalidation churn, low hit rate. |
| API quota counters / transactions | Prefer direct authoritative reads/writes. | Decisions need accuracy; local cache can be stale. |
| Namespaced catalog with prefix, moderate writes | Try `BCAST` if supported. | Avoids per-key server tracking, trades off notification traffic. |
| Millions of sparsely read keys | Skip caching or use selective `OPTIN`. | Low hit rate, bloated metadata and heap. |
| App requiring Redis Cloud compatibility | RESP3 with supported CSC client API; avoid `REDIRECT`. | Product feature differences. |
| Sensitive data with instant access revocation | Never rely solely on local cache. | Async invalidation is not a strong access check. |

Decision flow:

```text
Are there truly many repeated reads of the same data?
        |
       No ----> CSC not needed yet
        |
      Yes
        v
Do values change rarely and tolerate very brief staleness?
        |
       No ----> Read directly / choose stronger consistency
        |
      Yes
        v
Do Server + Java client support compatible protocol/CSC?
        |
       No ----> Self-managed TTL cache or controlled upgrade
        |
      Yes
        v
Test tracking / OPTIN / BCAST for the workload
        |
        v
Verify races, reconnects, failovers, cache bounds, p95/p99
        |
        v
Meets SLO and actually cuts Redis traffic? -> Deploy with monitoring
```

## 21. Lab Exercises and Self-Check Questions

### Exercise A — Observe Tracking and Invalidation

On a test Redis Open Source instance:

1. Open terminal C with RESP3, enable `CLIENT TRACKING ON`.
2. Read `lab:lesson:title:42` from C, noting the result.
3. From terminal W, update the key with `SET`.
4. Observe the invalidation in C and re-run `GET`.
5. Explain why `redis-cli` still has to send `GET` even with tracking enabled.

**Expected answer:** tracking tells Redis which keys need invalidations emitted; `redis-cli` does not cache and serve results locally like a Java CSC library.

### Exercise B — OPTIN, OPTOUT, and BCAST

On a supporting test Redis:

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET lab:config:a
GET lab:config:b
```

Why is only the read immediately after `CLIENT CACHING YES` opted in? Compare with:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:config:
```

When a writer updates `lab:config:c` (never read before), why can `BCAST` still emit an invalidation? Discuss network cost when a prefix receives millions of writes per minute.

### Exercise C — Two-Connection Race

Draw the timeline:

```text
GET foo sent -> Redis returns old
Writer SET foo new -> invalidate arrives on I
GET reply old arrives on D -> Java caches old
```

Design a fix using a **generation token** or placeholder. Write a test simulating an invalidation arriving between request and response, confirming the cache never stores `old` after being invalidated.

### Exercise D — Jedis Integration Test

Run the Java class in section 14 with Jedis configured with `CacheConfig`. Add another writer thread or connection, keep the caching client alive, and update `lab:course:42:title`. Observe:

1. First read is a cache miss.
2. Second read is a cache hit.
3. After receiving invalidate, the next read returns the new data.
4. When closing/losing the tracking connection, the cache is cleared before serving subsequent reads.

Compare the `GET` count observed on the test Redis with caching off vs. on; never leave `MONITOR` running long-term in production.

### Exercise E — Choose Architecture by SLO

A service has 60 JVMs, each serving 3,000 requests/second, reading 100,000 keys where 5% of keys drive 80% of reads. Half of the keys change hourly, while the other half change several times per second.

Propose how to partition keys into cacheable vs. non-cacheable groups, choose default tracking vs. `BCAST`/`OPTIN`, set max entries/bytes and local TTLs. Compute expected Redis `GET` rate at a 90% hit rate, then list **at least five factors** that make real performance differ from the back-of-the-envelope estimate.

### Exercise F — Test Reconnect and Security

Suppose the invalidation connection drops for 10 seconds while an admin revokes content access. Why is a 30-minute local TTL unacceptable as the sole defense? Design fail-safe flushing, re-enabling tracking, authoritative permission checks, and alerting via `cache_invalidation_channel_down`.

### Review Questions

1. Does running `CLIENT TRACKING ON` create a cache inside the JVM?
2. What is the difference between invalidation and pushing the new value automatically?
3. In default mode, does Redis send notifications only to clients that read the key or to all clients?
4. Why can `BCAST` emit useless invalidations while saving tracking-table memory?
5. How many commands does `CLIENT CACHING YES` affect in `OPTIN` mode?
6. Does `NOLOOP` keep a key tracked forever after the client's own write?
7. How does RESP3 push differ from the RESP2 `REDIRECT` model?
8. Why can't you assume `REDIRECT` works on Redis Cloud?
9. What happens when an invalidation arrives before a `GET` reply across two connections?
10. Why must the cache be flushed when the invalidation channel drops?
11. Are Redis TTL and local TTL automatically identical?
12. Why can `HGET name` and `HGET city` be distinct cache entries yet both require invalidation?
13. Can pipelining replace client-side caching for skipping Redis reads on cache hits?
14. Why should a continuously `INCR`ed counter probably not be cached?
15. Why does a high cache hit rate not automatically guarantee lower p99 latency or sufficient RAM?
16. In Redis Cluster, how can topology changes make a tracked local cache untrustworthy?

## 22. Conclusion

**Client-side caching** reduces round trips and Redis load when applications repeatedly read slowly changing data. Redis **tracking** provides invalidations so clients know when to evict local copies; the **Java library or application itself** stores the cache, bounds memory, and processes notifications. Default tracking watches read keys; `BCAST` broadcasts by prefix; `OPTIN`/`OPTOUT` select which reads to track; `NOLOOP` suppresses self-write invalidations at the risk of losing post-write tracking.

To implement properly, use a client with genuine protocol support (preferring RESP3 in compatible environments), guard races between `GET` and invalidation, flush cache on reconnect/failover, cap local TTL, and bound heap usage. **Pipelining** reduces wait trips for commands that still must be sent; **client-side caching** avoids sending reads served locally. The two complement each other without replacing correctness, security, and operational observability requirements.

### References

- Redis Docs — [Client-side caching introduction](https://redis.io/docs/latest/develop/clients/client-side-caching/).
- Redis Docs — [Client-side caching reference](https://redis.io/docs/latest/develop/reference/client-side-caching/).
- Redis Commands — [CLIENT TRACKING](https://redis.io/docs/latest/commands/client-tracking/), [CLIENT TRACKINGINFO](https://redis.io/docs/latest/commands/client-trackinginfo/), [CLIENT CACHING](https://redis.io/docs/latest/commands/client-caching/).
- Redis Docs — [Jedis connection and client-side caching](https://redis.io/docs/latest/develop/clients/jedis/connect/).
- Redis Docs — [Redis Software/Cloud client-side caching compatibility](https://redis.io/docs/latest/operate/rs/references/compatibility/client-side-caching/).
