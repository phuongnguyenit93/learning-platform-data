# Local Caching, Reconnects, and Stale Data Risks in Redis

In an online learning platform, the Java application constantly reads course titles, lesson lists, feature configs, and usage states. Redis enables fast access, yet if every request still calls Redis over the network, round-trip, connection, and decoding costs add up. **Client-side caching** allows keeping copies of selected Redis values directly in application memory, often called an **L1 cache**. When L1 holds valid data, Java skips sending `GET` to Redis altogether.

The catch is that **L1 does not update itself when Redis changes**. If another Java instance mutates a key, Redis expires a key, or a connection drops right when an invalidation fires, another instance may keep returning stale data. This is a **correctness bug**, not merely a performance issue.

This lesson belongs to the **Pipelining and Client-Side Caching** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its goal is understanding `CLIENT TRACKING` and invalidation notifications, distinguishing RESP3/RESP2, handling reconnects/failovers, preventing races between read replies and invalidations, combining TTLs, memory bounds, and Redis Cluster, and applying them in Java and self-verifying labs.

**Core principle:** A local cache is a **conditional copy**, never automatically the source of truth. Whenever validity cannot be confirmed, the application must bypass or invalidate it per the chosen consistency contract.

## 1. L1 Cache, Redis L2, and the Authoritative Data Source

```text
                  HTTP request
                       |
                Java API instance A
                 ┌──────────────┐
                 │ L1 in-memory │  Caffeine / in-JVM cache
                 └──────┬───────┘
                        │ cache miss
                        ▼
                   Redis (L2)
                        │
            Cache-aside / updated from source
                        ▼
               PostgreSQL / primary store

Java API instance B has its own L1 cache, even though it accesses the same Redis.
```

| Layer | Role | How Changes Are Detected |
| --- | --- | --- |
| L1 in the JVM | Serve hot reads fast, avoid network | Local TTL, invalidation, version |
| Redis | Shared key/value store across instances | Write execution, expiration, eviction |
| Database or business source | Manages authoritative state if architecture uses one | Transactions/commits, events, or CDC |

In some systems, Redis itself is the primary store. However, using Redis as a cache never implies L1 and Redis are automatically synced with the database. Identify clearly **which source decides right vs. wrong** for each business operation.

Vocabulary:

- **Cache hit:** Java returns the value from L1 without hitting Redis.
- **Cache miss:** must read Redis or another store.
- **Stale:** L1 holds a value no longer matching the freshness required by business logic.
- **Invalidation:** evicting or marking a cached copy invalid.
- **Refresh:** fetching fresh data from Redis to populate L1.
- **Generation/epoch:** version of a connection/tracking lifecycle, used to invalidate older entries.

## 2. How Does Stale Data Happen?

Course price example:

```text
T0: Redis course:42:price = "100"
T1: Java A GET -> "100", stored in L1
T2: Java B SET course:42:price "120"
T3: Java A serves L1 "100" even though Redis is already "120"
```

```mermaid
sequenceDiagram
    participant A as Java A and L1
    participant R as Redis
    participant B as Java B
    A->>R: GET price
    R-->>A: "100"
    Note over A: L1 = "100"
    B->>R: SET price "120"
    R-->>B: OK
    Note over A: Missed or ignored invalidation
    A-->>A: Cache hit = "100" (stale)
```

With only a 5-minute local TTL, the stale price can persist for nearly 5 minutes. Risk is especially high when multiple JVMs write to the same Redis, keys expire/get deleted, replicas lag, or the client loses its invalidation channel.

**Never equate a high cache hit rate with cache quality.** An L1 whose invalidation feed stopped can hit 99% while returning wrong data on nearly every affected request.

## 3. Redis Server-Assisted Client-Side Caching

Redis supports **server-assisted client-side caching** starting in Redis 6. When a client enables tracking, the server tracks read keys and sends **invalidations** if matching keys mutate.

```mermaid
flowchart LR
    A["Java + L1"] -->|"CLIENT TRACKING ON"| R["Redis"]
    A -->|"GET course:42"| R
    R -->|"value, tracking metadata"| A
    B["Other writer"] -->|"SET / DEL / expire"| R
    R -->|"Invalidation: course:42"| A
    A --> C["Evict L1 key, reload when needed"]
```

Division of responsibilities:

| Component | What It Does | What It Does Not Do Automatically |
| --- | --- | --- |
| Redis server | Tracks keys and emits key-change notices | Does not delete objects inside Java heap |
| Java Redis client | Receives/classifies push or Pub/Sub notices | Does not inherently know business staleness tolerance |
| L1 cache | Stores and evicts values per app policy | Does not guarantee constant alignment with Redis |

This feature **differs from keyspace notifications** driven by `notify-keyspace-events`. There is no need to turn every app into a subscriber to all Redis events if the goal is only tracking read keys.

### Preconditions Before Caching

1. The server actually supports `CLIENT TRACKING`.
2. The client has the protocol, listener, and permissions to receive invalidations.
3. Tracking is enabled **before** reading keys intended for L1.
4. The connection has not dropped; the cache is in a trusted state.
5. Policies exist for missing keys, TTLs, reconnects, and late events.

Merely calling `CLIENT TRACKING ON` without implementing L1, listeners, thread safety, and lifecycle **does not complete a client-side cache system**.

## 4. RESP3: Invalidation Notifications on the Read Connection

RESP3 supports **push messages**, meaning Redis can send data not tied to a normal command/response exchange. In Redis CLI:

```redis
HELLO 3
CLIENT TRACKING ON
CLIENT TRACKINGINFO
GET lab:cache:catalog:course:42
```

- `HELLO 3` selects RESP3 for that connection.
- `CLIENT TRACKING ON` enables default tracking.
- `CLIENT TRACKINGINFO` describes tracking state for **the current connection**.
- `GET` reads the key and registers it in the server's tracked set.

If another connection calls `SET` or `DEL` on the tracked key, Redis sends an invalidation notification to the client. The message primarily identifies **which key is no longer trustworthy**, rather than delivering an updated course DTO automatically.

### A RESP3 Push Is Not a GET Reply

For example, while Java pipelines commands:

```text
Pending commands: GET key1, GET key2
Incoming frames:
    reply(GET key1)
    push(invalidation key3)
    reply(GET key2)
```

A compliant client must separate **push frames** from the replies to those two commands. If a hand-written parser assigns every incoming frame to the next command, replies shift out of alignment and caches corrupt. Use a RESP3-tested SDK and verify push, pipeline, and reconnection behavior instead of assuming TCP frames arrive one response at a time.

## 5. RESP2: REDIRECT to a Dedicated Listener

RESP2 lacks RESP3-style push multiplexing on request/response connections. Redis supports forwarding invalidations to **a dedicated notification connection** via `REDIRECT`.

Three connections in the example:

| Connection | Role |
| --- | --- |
| N | Receives invalidations, subscribes to Redis tracking channel |
| A | Reads data and enables tracking redirected to N |
| B | Mutates the key for verification |

On connection **N**:

```redis
CLIENT ID
SUBSCRIBE __redis__:invalidate
```

Record the **actual ID** before `SUBSCRIBE`. Once subscribed, connection N is dedicated to consuming messages. On connection **A**, substitute the received ID:

```text
CLIENT TRACKING ON REDIRECT <id-of-N>
GET lab:cache:catalog:course:42
```

On connection **B**:

```redis
SET lab:cache:catalog:course:42 "Redis in Practice"
```

N receives the invalidation notice if tracking conditions match. A closed listener, vanished client ID, or unregistered redirect makes **the invalidation path untrustworthy**. In all those cases, invalidate the corresponding L1 cache—never just reconnect A and keep old values.

The `__redis__:invalidate` channel serves client tracking in this mode; it is **not** proof that Redis-wide keyspace notifications are turned on.

## 6. TRACKING Modes: Default, BCAST, OPTIN, OPTOUT, NOLOOP

| Mode | Meaning | Trade-Off |
| --- | --- | --- |
| `CLIENT TRACKING ON` | Tracks eligible read keys on the connection | Redis maintains tracking metadata |
| `CLIENT TRACKING ON BCAST` | Broadcasts invalidations | Can emit high message volume |
| `BCAST PREFIX prefix` | Scopes broadcast by **key prefix** | Broad prefixes add load and reveal key names |
| `CLIENT TRACKING ON OPTIN` | Tracks only when client explicitly opts in a read | Requires `CLIENT CACHING YES` coordination |
| `CLIENT TRACKING ON OPTOUT` | Tracks by default, allows opting out a command | Requires `CLIENT CACHING NO` coordination |
| `NOLOOP` | Suppresses self-invalidations for writes on that connection | Write path must update/evict L1 |
| `CLIENT TRACKING OFF` | Stops tracking | Entries relying on tracking can no longer be trusted |

### 6.1. BCAST and PREFIX

```redis
CLIENT TRACKING ON BCAST PREFIX lab:cache:catalog:
```

This mode notifies on keys matching the prefix, **not just keys the connection previously `GET`**. `PREFIX` matches a **string prefix**, not glob `*` or `SCAN MATCH` patterns. Choose specific namespaces, especially in multi-tenant systems; an overly broad `PREFIX lab:cache:` generates noisy, unhelpful traffic.

### 6.2. OPTIN / OPTOUT

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET lab:cache:catalog:course:42
```

In `OPTIN`, `CLIENT CACHING YES` marks the **next** eligible read for tracking; it does not turn on tracking for all future `GET`s forever. In `OPTOUT`, `CLIENT CACHING NO` excludes the next read. In Java, especially with pipelines, preserve exact call ordering on **the same connection**.

### 6.3. NOLOOP Easily Causes Self-Induced Stale Reads

If A reads `price = 100` into L1, and then **connection A itself** runs `SET price 120` while tracking has `NOLOOP`, Redis **may not send an invalidation back to connection A**. Java itself must:

- update L1 to `120` after confirmed write success **when well-founded**;
- or evict the entry so the next read reloads;
- on timeout where write execution is uncertain, evict the entry instead of keeping unconfirmed data.

Never enable `NOLOOP` just thinking "fewer messages" while ignoring the app's own write paths.

## 7. Disconnects: Invalidations Can Be Missed

```text
T0: Client A tracks key, GET -> "v1", stored in L1
T1: Connection A disconnects
T2: Client B SET key "v2"
T3: Redis cannot send invalidation to offline A
T4: A reconnects successfully
T5: A still returns "v1" if L1 wasn't cleared -> STALE
```

```mermaid
sequenceDiagram
    participant A as Java A with L1
    participant R as Redis
    participant B as Java B
    A->>R: GET key with tracking
    R-->>A: "v1"
    Note over A: L1 stores "v1"
    Note over A,R: Connection lost
    B->>R: SET key "v2"
    R-->>B: OK
    Note over A: Missed invalidation while offline
    A->>R: Reconnect + TRACKING ON
    R-->>A: OK
    Note over A: Old L1 stays wrong unless invalidated
```

**Reconnects do not guarantee replaying missed invalidations.** A fresh connection does not validate an old L1 copy. `PING = PONG` only proves network reachability, not that keys remained untouched during the outage.

### Safe Recovery Procedure

1. When an invalidation connection drops, **mark the corresponding L1 untrusted**.
2. Increment **generation** or wipe all old entries (`invalidateAll`).
3. Rebuild the connection; in RESP2, recreate the listener and re-establish `REDIRECT` with the new client ID.
4. Register `CLIENT TRACKING` and verify the notification path is ready.
5. Transition the client to `READY` and cache new reads only after step 4.
6. If the listener fails again, repeat the sequence; never preserve stale cache to "keep hit rates up".

For large caches, **generation/epoch** logically invalidates all entries from older generations without looping over every key. Still bound memory so stale entries are eventually reclaimed.

## 8. Connection State Model and L1 Serving Policy

```text
DISCONNECTED
    |
    v
TRACKING_SETUP (create listener/RESP3, enable tracking)
    |
    v
READY (allowed to cache new reads)
    |
    | network failure / listener error / failover
    v
DEGRADED (invalidate generation, stop serving old L1)
    |
    +----> DISCONNECTED / reconnect
```

| State | Allowed to Serve Old L1? | Recommended Behavior |
| --- | --- | --- |
| READY | Yes, if entry is valid | Hit/miss per TTL and invalidation |
| TRACKING_SETUP | **No** | Wait until ready or read directly without caching |
| DEGRADED | **Not by default** | Drop old L1; fall back per business contract |
| DISCONNECTED | **Not by default** | Return error, use alternate source, or bounded stale-if-error |

Non-sensitive data like a course catalog may allow *stale-if-error* for up to 30 seconds during Redis outages. When doing so, define max staleness, metrics, status flags, and when to stop serving stale data. **Never apply by default** to checkout prices, access permissions, token revocations, or balances.

## 9. Race: An Old GET Completes After Invalidation

A subtle bug can happen even without a disconnect:

```text
T1: Java starts GET key, L1 miss
T2: Redis already sent reply "v1", Java callback queued
T3: Another client executes SET key "v2"
T4: Java processes invalidation, deletes key from L1
T5: Delayed GET callback runs, cache.put(key, "v1")
T6: L1 gets repopulated with stale data after invalidation
```

**Calling `cache.invalidate(key)` in the listener is not enough** if an in-flight read request can still unconditionally call `put`.

### Generation and Per-Key Invalidation Version

Before sending `GET`, record:

- current `generation` of the tracking path;
- `keyVersion`: incremented every time Java processes an invalidation for that key.

After `GET`, cache the result only if:

```text
state == READY
and generation == generation when GET was sent
and keyVersion == keyVersion when GET was sent
```

**Condition check and `cache.put` must synchronize atomically** with the invalidation callback, e.g., under a matching lock or CAS. Checking versions first and letting a callback delete the key before `put` reintroduces the race.

```mermaid
flowchart TD
    A["L1 miss"] --> B["Capture generation + keyVersion"]
    B --> C["GET over tracking connection"]
    C --> D{"Generation/keyVersion still match?"}
    D -->|"No"| E["Do not cache reply; re-read if needed"]
    D -->|"Yes"| F["Atomic check + put under lock/CAS"]
    F --> G["Fresh entry in L1"]
    H["Push invalidation"] --> I["Increment keyVersion, delete L1"]
    I --> D
```

This avoids **re-caching a value already known to be invalidated**, rather than guaranteeing strict linearizable reads. A propagation delay still exists between server mutation and Java receiving the notice. For operations needing strict freshness, **do not base business decisions on L1**.

## 10. Redis TTL, Local TTL, and Negative Caching

Redis enforces key-level TTLs, while Java L1 has its own TTL:

```redis
SET lab:cache:catalog:course:42 "Redis Fundamentals" EX 60
TTL lab:cache:catalog:course:42
GET lab:cache:catalog:course:42
```

If the Redis key expires after 60 seconds while L1 retains a 5-minute copy, that copy turns stale if an invalidation doesn't arrive or isn't processed.

| Mechanism | What It Protects | What It Does Not Guarantee |
| --- | --- | --- |
| `EXPIRE` / `SET EX` | Redis key lifetime | Does not set TTL on a Java Map |
| Local TTL | Caps L1 entry age | Does not detect early Redis edits immediately |
| Tracking invalidation | Signals key changes per config | Does not guarantee client stays online |
| Maximum size | Caps Java heap | Does not make data fresher |
| Generation/keyVersion | Blocks old values across reconnects/invalidations | Does not validate the external business source |

**Combined strategy:** use short local TTL as a secondary defense, tracking to evict early on change, generation flushes on disconnect, and populate L1 only while tracking is ready.

### Negative Caching: Storing Nil Results Too

L1 may cache "key does not exist" to cut repeated queries for invalid IDs:

```text
GET course:999 -> nil
L1 records "absent"
Client B creates course:999
If L1 retains negative cache -> API wrongly reports missing
```

Distinguish **Redis nil**, **empty string**, and **real values**. Test `GET` on an absent key followed by another client creating it, watching tracking/invalidation; if using negative caching, enforce short TTLs and proper invalidation policies.

## 11. Which Data Can Be Cached Locally?

| Data | Is L1 Suitable? | Conditions |
| --- | --- | --- |
| Public course names and descriptions | Usually yes | Tolerates brief staleness, with invalidation |
| Image lists, catalog metadata | Usually yes | Local TTL + max-size + reconnect tests |
| Low-sensitivity feature flags | Possibly | Define propagation delay tolerance |
| Account lock states, access permissions | Very cautious | May require reading authoritative store |
| Checkout prices, stock, remaining seats | **Never** use L1 as commit authority | Check conditions atomically on write |
| Financial balances and transactions | Never as decision source | Transactional ledger/database |
| Analytics dashboards | Usually yes | Include update timestamp, tolerate lag |

For example, the UI might display "1 seat left" from L1 if product accepts it, yet actual enrollment must rely on an **atomic check-and-update** at the right source (Redis command, Lua/Functions, database transaction)—never on a stale Java `GET`.

## 12. Java: Cache Architecture with Generation and Listener

Jedis, Lettuce, and Spring Data Redis differ by version in RESP3, push handlers, `CLIENT TRACKING`, and Redis Cluster support. The snippet below is **illustrative pseudocode**, not directly compilable Java:

```java
class TrackedL1Cache {
    enum State { DISCONNECTED, TRACKING_SETUP, READY, DEGRADED }

    State state = State.DISCONNECTED;
    long generation = 0;
    Cache<Key, Entry> cache = boundedCacheWithTtl();
    Map<Key, Long> keyVersions = new HashMap<>();

    synchronized void onConnectionLost() {
        generation++;
        state = State.DEGRADED;
        cache.invalidateAll();
    }

    void onConnectionReady(RedisConnection connection) {
        synchronized (this) {
            generation++;
            state = State.TRACKING_SETUP;
            cache.invalidateAll();
        }
        connection.enableResp3PushHandlerAndTracking();
        synchronized (this) {
            state = State.READY; // only after tracking is truly ready
        }
    }

    synchronized void onInvalidation(Key key) {
        keyVersions.merge(key, 1L, Long::sum);
        cache.invalidate(key);
    }

    Value read(Key key) {
        long g, kv;
        synchronized (this) {
            if (state != State.READY) return fallbackWithoutL1OrFail(key);
            Entry hit = cache.getIfPresent(key);
            if (hit != null) return hit.value();
            g = generation;
            kv = keyVersions.getOrDefault(key, 0L);
        }

        Value value = redisGet(key); // network call outside lock
        synchronized (this) {
            if (state == State.READY && generation == g &&
                keyVersions.getOrDefault(key, 0L) == kv) {
                cache.put(key, new Entry(value));
            }
        }
        return value;
    }
}
```

**These classes/methods are architectural placeholders.** Real code must handle null/negative caching, pruning `keyVersions` so the Map doesn't grow forever, out-of-order events, unready listeners, multiple connections, timeouts, retries, and SDK thread safety. Never hold locks across network I/O.

**Two boundaries must stay synchronized:** (1) invalidation vs. version-check/L1 `put`; (2) connection loss vs. serving stale L1. Otherwise, slow read callbacks can still re-inject outdated data into the cache.

## 13. Memory Protection, Cache Stampedes, and Recovery Speed

Upon reconnecting and wiping L1, hundreds of requests can simultaneously read a hot key:

```text
Reconnect -> invalidateAll
100 concurrent HTTP requests GET course:42
Without coordination -> 100 Redis GETs
```

Appropriate mitigations:

1. **Single-flight:** only one request fetches a key while peers await the shared future when business contracts permit.
2. **Max-size/max-weight:** prevent the JVM from caching unbounded keys and unbounded payloads.
3. **Local TTL + jitter:** avoid mass simultaneous expirations.
4. **Bounded warm-up:** preload genuinely hot keys; avoid pipelining millions of keys right on reconnect.
5. **Backpressure/rate-limiting:** cap concurrent fetch requests.
6. **Timeouts and circuit breakers with explicit contracts:** never serve stale data forever just to boost availability.

| Risk | Consequence | Prevention |
| --- | --- | --- |
| Oversized L1 | OOM, long GC | Bounded cache, weight limits |
| Slow listener | Delayed invalidation, higher staleness | Queue bounds, lag metrics, DEGRADED on lost guarantees |
| Mass JVM reconnects | Redis hit by stampede of misses | Jitter, single-flight, warm-up |
| Broad BCAST prefix | Invalidation flood | Narrow prefix scope |
| Huge values/DTOs | Heavy heap and deserialization | Cap cache item sizes |
| Cache key missing tenant | Cross-tenant data leak | Namespace isolation and access control |

## 14. Combining Pipelining with L1

**Pipelining** reduces network waits when multiple commands must be sent; **client-side caching** reduces **how many commands need sending** on cache hits.

A request needing 50 courses:

1. Look up L1 by tenant + course ID: 30 hits, 20 misses.
2. Pipeline the 20 missing `GET`s to Redis.
3. Receive the 20 `GET` replies in command order while separating RESP3 push frames.
4. Store replies in L1 only if generation and `keyVersion` remained unchanged.
5. Return results per freshness contract; never assume all 50 values form an **atomic transaction snapshot**.

| Technique | Main Optimization | Does Not Provide |
| --- | --- | --- |
| Pipeline | Cuts RTT across multiple commands | Creates no L1, no multi-command atomicity |
| Local cache | Skips Redis GET on hit | Handles no invalidation automatically |
| `CLIENT TRACKING` | Signals data changed | Deletes nothing from Java cache automatically |

**Commands/replies stay ordered on one connection**, whereas invalidation pushes sit outside the request/response sequence. In multi-node Redis Cluster, no natural global order spans connections. Pipelining does not turn `GET`s into a transaction blocking concurrent writers.

## 15. Redis Cluster, Replicas, Failovers, and Access Control

### Cluster and Node Switching

Redis Cluster distributes keys by hash slot. Cluster-aware clients open **multiple connections** to different nodes, so tracking and reconnects must be handled **per participating connection/node**, not as a single application-wide TCP socket.

During failover, resharding, or `MOVED`/`ASK`:

- Old tracking connections can become invalid.
- Clients must re-register tracking along new read paths.
- L1 entries loaded under old generations must be invalidated if invalidations are no longer guaranteed.
- Multi-node tracking/notification mechanics must be verified on your exact Redis and client versions.

Never assume a standalone Redis test fully proves Cluster behavior.

### Replication Lag

```text
Primary: price = 120
Replica: price = 100 (replication lagging)
Java L1 miss -> GET replica -> 100 -> cached into L1
```

Even when Java handles tracking flawlessly, **a replica read can still be stale**. If read-your-writes or strict business accuracy is needed, route reads properly and enforce authoritative versions; tracking does not replace replication consistency models.

### Security and Namespaces

```text
Insufficient: localCache["course:42"]
Better:       localCache["tenant:acme:course:42:v1"]
```

Isolate tenants in namespaces and include user/role scope if needed. `CLIENT TRACKING`/`BCAST` can expose **key names** via invalidations; never log sensitive names carelessly or treat tracking as an authorization mechanism.

## 16. Metrics and Diagnostics

Do not measure hit rate alone:

| Metric | Meaning |
| --- | --- |
| L1 hit/miss, size/weight | Effectiveness and heap cost |
| Tracking ready/disconnected | Whether the invalidation path is trustworthy |
| Invalidations received/processed | Whether the listener keeps up |
| Reconnect/failover count | Frequency of generation resets |
| Cache flush after reconnect | Confirms old-generation values were dropped |
| Dropped in-flight GETs | Replies discarded because invalidation/generation changed |
| L1 entry age/freshness | Staleness exposure of cached entries |
| Redis GETs and API p95/p99 | Real user-facing impact |
| Stale-read incidents | Discrepancies vs. Redis/authoritative store |
| Listener backlog, JVM GC, memory | Risk of delayed invalidation processing |

Useful Redis CLI commands:

```redis
INFO server
INFO clients
INFO stats
CLIENT TRACKINGINFO
CLIENT ID
TYPE lab:cache:catalog:course:42
TTL lab:cache:catalog:course:42
GET lab:cache:catalog:course:42
```

`CLIENT TRACKINGINFO` only reports tracking for **the calling connection**, not another Java connection. `CLIENT LIST` helps investigate connections when permitted, though it carries network metadata and should be used carefully. Server metrics alone do not prove Java **processed** an invalidation; emit listener-side metrics too.

## 17. Redis CLI Lab: Receiving Invalidations and Simulating Reconnects

Run only on a **dedicated practice Redis**. CLI tools render asynchronous RESP3 pushes differently across versions; if nothing prints immediately on screen, inspect CLI behavior and socket handling instead of concluding Redis didn't emit an invalidation.

### Step A — Start Lab Redis and Two Connections

```bash
docker pull redis:7.4
docker run --name redis-client-cache-lab --rm -d redis:7.4
docker exec redis-client-cache-lab redis-cli PING
```

The container publishes no Redis ports to the host. Open **two terminals** and run in each:

```bash
docker exec -it redis-client-cache-lab redis-cli -3
```

`-3` selects RESP3 on supporting `redis-cli` versions. If your CLI differs, check `redis-cli --help` or send `HELLO 3` on an appropriate connection.

### Step B — A Tracks Key, B Modifies Value

**Terminal B**:

```redis
SET lab:cache:catalog:course:42 "v1"
```

**Terminal A**:

```redis
CLIENT TRACKING ON
CLIENT TRACKINGINFO
GET lab:cache:catalog:course:42
```

`GET` returns `"v1"`. Assume a corresponding JVM stored `v1` in L1.

**Terminal B**:

```redis
SET lab:cache:catalog:course:42 "v2"
```

**Terminal A** observes the invalidation if displayed by the CLI, then runs:

```redis
GET lab:cache:catalog:course:42
```

Reading Redis directly returns `"v2"`. Redis CLI **does not build a Java L1 cache**; an application would still serve `v1` unless its listener evicted the copy.

### Step C — Negative Cache: Key Created After Nil GET

**Terminal A**:

```redis
GET lab:cache:catalog:new-course
```

Result is nil. **Terminal B**:

```redis
SET lab:cache:catalog:new-course "new"
```

**Terminal A** checks for the notification and re-reads:

```redis
GET lab:cache:catalog:new-course
```

New result is `"new"`. If L1 caches nil indefinitely, the API wrongly reports the course missing even after creation in Redis.

### Step D — BCAST with PREFIX

**Terminal A**:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON BCAST PREFIX lab:cache:catalog:
CLIENT TRACKINGINFO
```

**Terminal B**:

```redis
SET lab:cache:catalog:course:99 "BCAST test"
SET lab:cache:private:secret "outside-prefix"
```

A's `BCAST` notifications only cover `lab:cache:catalog:`, excluding `lab:cache:private:`. Never pick overly broad prefixes on multi-tenant Redis instances.

### Step E — NOLOOP: Self-Write Without Self-Invalidation

**Terminal A**:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON NOLOOP
GET lab:cache:catalog:course:42
SET lab:cache:catalog:course:42 "v3"
GET lab:cache:catalog:course:42
```

Direct `GET` still returns `v3` because CLI always queries Redis. A real L1 cache must update/evict the key itself on connection writes; do not expect `NOLOOP` to send an invalidation back.

### Step F — Disconnect, Writer Updates Data, Then Reconnect

**Terminal A**:

```redis
QUIT
```

While A is offline, **terminal B**:

```redis
SET lab:cache:catalog:course:42 "v4"
```

Reopen terminal A with a new `redis-cli -3`, then:

```redis
CLIENT TRACKING ON
GET lab:cache:catalog:course:42
```

Redis returns `v4`. If this were a JVM still holding `v3` in L1 from before the disconnect, **simply re-enabling tracking is not enough**: the old generation must be invalidated before serving cache hits again.

### Step G — TTL and Exact Cleanup of Lab Keys

**Terminal B**:

```redis
SET lab:cache:catalog:ttl "temporary" EX 5
TTL lab:cache:catalog:ttl
```

**Terminal A**:

```redis
GET lab:cache:catalog:ttl
```

Once the Redis key expires, the server no longer holds `"temporary"`; the application needs tracking/local TTL policies to avoid serving stale data.

Clean up exact lab keys:

```redis
UNLINK lab:cache:catalog:course:42 lab:cache:catalog:course:99 lab:cache:catalog:new-course lab:cache:catalog:ttl lab:cache:private:secret
```

Never run `FLUSHDB`/`FLUSHALL` on shared Redis. Exit CLI with `QUIT` and stop only the lab container you created via `docker stop redis-client-cache-lab` from the host terminal.

## 18. Common Issues and Troubleshooting

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| L1 serves `v1` despite Redis holding `v2` | Tracking disabled / not receiving pushes | Inspect `CLIENT TRACKINGINFO` and listener |
| Cache stale after reconnect | Kept L1 from old connection | Invalidate old generation before READY |
| Cache invalidated then reverted to `v1` | Delayed GET callback `put` after invalidation | Version + atomic check-and-put |
| Redis CLI doesn't show invalidation | RESP2/CLI doesn't display push as expected | RESP3, inspect client, socket, and listener |
| RESP2 listener misses notifications | Wrong REDIRECT ID or channel subscription | Verify listener and `__redis__:invalidate` |
| BCAST floods notifications | PREFIX too broad | Narrow namespace |
| OPTIN doesn't track | Missing `CLIENT CACHING YES` immediately before read | Verify command sequence on connection |
| NOLOOP leaves stale data on writing client | Write path didn't update L1 | Invalidate/update L1 after write |
| Key expired TTL yet L1 keeps returning value | Long local TTL or missed notification | Reasonable local TTL, invalidate on reconnect |
| Negative cache reports absent forever | New key creation unhandled | Tracking + short TTL for nil |
| Cluster failover leaves L1 inconsistent | Tracking node/connection changed | Re-register and invalidate generation |
| Replica read still stale after L1 miss | Replication lag | Read source matching consistency needs |
| Redis load spikes after L1 flush | Cache stampede | Single-flight, measured warm-up, backpressure |
| Cross-tenant data leak | Cache key lacks tenant/scope | Namespace partitioning, ACL controls |

### Java Adoption Checklist

- Define source of truth and **allowed staleness** for each data class.
- Enable tracking on the right connection **before** reads that populate L1.
- Use a RESP3 push handler or RESP2 listener + `REDIRECT` properly.
- Handle invalidation for both existing keys and negative cache entries.
- On listener error, disconnect, reconnect, or failover: **invalidate old-generation L1**.
- Guard async `GET` vs. invalidation races with generation/version + synchronized `put`.
- If using `NOLOOP`, handle L1 state after that connection's writes yourself.
- Combine local TTL, max-size, single-flight, in-flight caps, and freshness metrics.
- Never rely on L1 as commit authority for access control, payments, or inventory.
- Test on your target Redis Cluster/replica/SDK versions before rollout.
- With RESP3 pipelining, separate **pushes** from **command replies**.

## 19. Self-Check Questions

1. How does an L1 cache in the JVM differ from a Redis key? Why doesn't Redis `SET` update a Java Map directly?
2. Does `CLIENT TRACKING ON` store Java objects automatically or only help the client receive invalidation signals?
3. Why must a RESP3 push never be treated as the next reply of a `GET` pipeline?
4. In RESP2, how do `CLIENT ID`, `REDIRECT`, and `SUBSCRIBE __redis__:invalidate` work together?
5. How does `BCAST PREFIX` differ from default tracking in scope and cost?
6. Under `OPTIN`, when is `CLIENT CACHING YES` required?
7. Why does `NOLOOP` require the write path to update/evict the cache itself?
8. Connection drops for 10 seconds, reconnects, and `PING` succeeds: may you retain the old L1?
9. What happens if `GET v1` finishes **after** the `v2` invalidation arrives? How do `generation` and `keyVersion` help?
10. Does a 5-minute local TTL guarantee no stale reads if the Redis key changes after 10 seconds?
11. Why can caching nil results also become stale when a new key is created?
12. When Redis caches a database, does consistency between L1 and Redis automatically prove the database is synced?
13. Why can replica lag still produce stale reads even with client tracking enabled?
14. When a reconnect triggers 100 concurrent cache misses on one key, how do you curb Redis load?
15. Cache hit rate is 99% yet wrong values appear frequently: what additional metrics should you inspect?
16. How can pipelining and client-side caching work together without turning multiple `GET`s into an atomic snapshot?

**Key Takeaway:** Local caching cuts Redis round trips at the risk of **staleness**. `CLIENT TRACKING` delivers invalidation alerts, while the **Java application** must evict/mark L1 and manage listeners. RESP3 uses pushes, RESP2 can use `REDIRECT`; `BCAST`/`PREFIX`, `OPTIN`/`OPTOUT`, and `NOLOOP` alter notification scope. **Disconnects can lose invalidations**, so reconnects must invalidate old-generation caches and re-register tracking. Races between `GET` and invalidation require versions and synchronized check-and-put. TTLs, memory bounds, and single-flight improve reliability without turning L1 into a source of truth or a transaction.

### Official References

- [Redis client-side caching — tracking and invalidation](https://redis.io/docs/latest/develop/using-commands/client-side-caching/).
- [CLIENT TRACKING — BCAST, PREFIX, NOLOOP, REDIRECT](https://redis.io/docs/latest/commands/client-tracking/).
- [CLIENT CACHING — OPTIN and OPTOUT](https://redis.io/docs/latest/commands/client-caching/).
- [CLIENT TRACKINGINFO — connection status](https://redis.io/docs/latest/commands/client-trackinginfo/).
- [Redis pipelining — reply ordering and batching commands](https://redis.io/docs/latest/develop/using-commands/pipelining/).
- [Redis Cluster specification — hash slots, failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
