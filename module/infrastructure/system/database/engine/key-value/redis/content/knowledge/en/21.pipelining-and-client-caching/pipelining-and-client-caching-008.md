# CLIENT TRACKING, Push Notifications, and Tracking Modes in Redis

> **Chapter:** Pipelining and Client-Side Caching  
> **Scope:** Redis server-assisted client-side caching, `CLIENT TRACKING`, invalidation notifications via RESP3 push or `REDIRECT`, default/`OPTIN`/`OPTOUT`/`BCAST`/`PREFIX`/`NOLOOP` modes; interactions with pipelining, connection pools, Redis Cluster, Java Jedis, and data consistency.  
> **Context:** The `DATABASE_ENGINE_KEY_VALUE_REDIS` module explores Redis as a key–value data store with Strings, Hashes, Sets, Sorted Sets, Streams, TTLs, persistence, replication, clustering, and Java clients. This lesson examines **cutting Redis calls by caching inside the application process**, while still handling mutations from other clients.

A Java API might call `GET product:101` thousands of times per minute. Even though Redis executes `GET` quickly, each call incurs network round trips, pool overhead, serialization, and server load. The application can hold a copy of `product:101` in JVM RAM to respond faster. Trouble arises when another service edits `product:101`: how does the JVM know its cached copy expired?

Starting in Redis Open Source 6, **server-assisted client-side caching** uses *tracking* to alert clients that may be holding stale data. Redis records keys read by a connection and sends an **invalidation notification** when a key changes; upon receiving it, the client must evict the corresponding local cache entry. The next read queries Redis for the fresh copy.

```text
Java service A             Redis                     Java service B
--------------             -----                     --------------
GET product:101 ----------> Redis returns "book"
Store "book" in local cache
GET product:101 -> served from JVM RAM
                                                        SET product:101 "ebook"
                              <-------------------------
Redis sends invalidate -----> service A clears local cache
GET product:101 ----------> Redis returns "ebook"
Store "ebook" in local cache
```

**Distinction required:** `CLIENT TRACKING` only enables Redis-side tracking and notification delivery. To build a *real cache* in the JVM, the application or Jedis library must **store read results**, process every invalidation, flush on disconnect, and control race conditions. Running `CLIENT TRACKING ON` in `redis-cli` **does not automatically serve the next `GET` from a client-side cache**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **server-side Redis caching**, **application-local caching**, and `CLIENT TRACKING` invalidations.
2. Enable and verify `CLIENT TRACKING ON/OFF` on the right connection.
3. Explain per-key invalidation mechanics in default tracking mode.
4. Distinguish single-connection RESP3 **push messages** from two-connection RESP2 **Pub/Sub via REDIRECT**.
5. Use `CLIENT CACHING YES/NO` properly under `OPTIN`/`OPTOUT`.
6. Understand `BCAST`, `PREFIX`, and `NOLOOP` along with their CPU, RAM, and message-volume trade-offs.
7. Handle misses, updates, expirations, evictions, disconnects, failovers, and cache flushes.
8. Avoid races when reads and invalidation messages arrive over separate connections.
9. Understand the difference between **pipelining** and **client-side caching**.
10. Configure Jedis with RESP3 and `CacheConfig`, and verify cache hits and invalidations.
11. Build a production checklist covering Redis Open Source, Redis Cloud/Software, and Redis Cluster.
12. Measure cache hit rate, traffic, local memory, stale-read risk, and operational cost.

## 2. Three Commonly Confused Data Access Tiers

| Tier | Data Location | Example | Benefits and Limits |
| --- | --- | --- | --- |
| Source of truth | Business database | PostgreSQL storing prices/orders | Transactions, constraints, and audit |
| Redis server | In-memory Redis key-value store | `GET product:101` | Fast reads, still needs network hop to Redis |
| Client-side cache | Heap/cache inside the JVM | `client.get("product:101")` served locally | Can skip round trips; needs invalidation and RAM caps |

`CLIENT TRACKING` sits at the **Redis server ↔ JVM cache boundary**. It does not verify that Redis stays synced with PostgreSQL. If the database changed a price and the Redis update event was lost, both Redis and the JVM cache hold stale prices.

Similarly, Redis TTL and local cache TTL are distinct:
- Redis key TTL governs when the server key expires.
- Local cache TTL is a client-side safety net, not automatically configured by Redis.
- Server-assisted invalidation cuts refresh latency without removing the need for disconnect-handling policies.

### 2.1. When Is Client-Side Caching Worth Using?

Usually beneficial when:
- The exact same keys are read repeatedly at high frequency on the same instance.
- Data changes relatively infrequently.
- Network RTT or Redis QPS is a significant cost.
- Values are small enough to fit locally within RAM budgets.
- The application accepts asynchronous invalidation and has a disconnect strategy.

Less attractive when:
- Reads hit mostly different keys, giving a low hit rate.
- Keys mutate continuously (counters, live scoreboards), generating heavy invalidations.
- Client counts are huge and local copies are large.
- Every business step demands strict real-time consistency.
- Querying commands that the specific client cannot cache.

## 3. Version, Protocol, and Product Requirements

`CLIENT TRACKING` exists in **Redis Open Source 6.0+**, though **full usability** depends on the product, RESP protocol, client library, and configuration.

| Environment | Server Tracking | Same-Connection Notifications | REDIRECT / Two Connections |
| --- | --- | --- | --- |
| Redis Open Source 6.0+ | Yes | RESP3 | RESP2 or RESP3 with proper redirect |
| Redis Cloud (database 7.4+) | Supported per product capability | RESP3 | **REDIRECT not supported** per compatibility docs |
| Redis Software (database 7.4+) | Supported per product capability | RESP3 | **REDIRECT not supported** per compatibility docs |
| Older Redis or "Redis-compatible" services | Uncertain | Must verify | Must verify |
| Jedis built-in CSC | Supported from Jedis 5.2+, depending on client API | Usually requires RESP3 | Do not infer from client merely exposing `CLIENT TRACKING` |

Key note from current Redis docs: **Jedis built-in client-side caching requires RESP3**, and full compatibility with Redis Cloud/Software requires Redis 7.4+ databases. Redis 6 servers supporting the tracking protocol do not guarantee every Jedis version or managed Redis edition behaves identically.

Verify on the target endpoint with authorized credentials:

```redis
PING
INFO server
COMMAND INFO CLIENT TRACKING
```

`COMMAND INFO` is a general Redis command; display for compound commands depends on version. A more reliable check is running `CLIENT TRACKING ON` with a test config on a test connection and checking `CLIENT TRACKINGINFO` on Redis 6.2+.

**Do not grant broad admin permissions** just to enable tracking. `CLIENT TRACKING` belongs to connection-related commands, yet service ACLs should grant only the specific commands actually required.

## 4. CLIENT TRACKING: Syntax and Connection Scope

Redis syntax:

```redis
CLIENT TRACKING ON|OFF [REDIRECT client-id] [PREFIX prefix [PREFIX prefix ...]] [BCAST] [OPTIN] [OPTOUT] [NOLOOP]
```

Example enabling default tracking:

```redis
CLIENT TRACKING ON
```

Success returns `OK`. Tracking applies to **the connection sending the command** and lasts until the connection closes or receives `CLIENT TRACKING OFF`. Other connections in the same Java process or pool do not automatically inherit tracking just because the first one enabled it.

```redis
CLIENT TRACKING OFF
```

`OFF` stops tracking; **if the application still holds old local cache entries, it must flush/disable that cache** because further invalidations will not arrive.

### 4.1. Meaning of Options

| Option | Function | Pitfall |
| --- | --- | --- |
| `ON` | Enables tracking on the connection | Does not create a local cache automatically |
| `OFF` | Disables tracking | Local cache must be invalidated |
| `REDIRECT id` | Forwards notifications to connection with that client ID | Must stay on same node, live listener; unsupported on Redis Cloud/Software |
| `BCAST` | Notifies on matching keys even if connection never read them | Can emit excessive unneeded messages |
| `PREFIX prefix` | Restricts BCAST scope by prefix | Not a glob; only usable with BCAST |
| `OPTIN` | Do not track reads by default; opt in per command | Requires `CLIENT CACHING YES` immediately before read |
| `OPTOUT` | Track reads by default; skip specific commands | Requires `CLIENT CACHING NO` immediately before read |
| `NOLOOP` | Suppress invalidations back to the writing connection | Local cache must self-update/evict cleanly; key can become untracked |

`OPTIN` and `OPTOUT` are mutually exclusive policies. Never use `PREFIX` without `BCAST`, and do not mix `BCAST` with opt-in/out arbitrarily unless server and client support that combination. To change `BCAST` prefixes or switch `OPTIN`/`OPTOUT`, typically run `CLIENT TRACKING OFF` and re-enable with the new settings—and flush the local cache on switchover.

## 5. Default Mode: Redis Tracks Only Keys Already Read

When running:

```redis
CLIENT TRACKING ON
GET lab:tracking:008:product:101
```

Redis records that this connection may be caching `lab:tracking:008:product:101`. When another connection runs `SET`/`DEL`/updates that key, Redis sends an invalidation to tracking connections.

Mechanism:

```mermaid
sequenceDiagram
    participant A as Client A with local cache
    participant R as Redis
    participant B as Client B
    A->>R: CLIENT TRACKING ON
    A->>R: GET lab:tracking:008:item
    R-->>A: v1
    Note over A: Store key->v1 in JVM cache
    A->>A: GET item from local RAM
    B->>R: SET lab:tracking:008:item v2
    R-->>B: OK
    R-->>A: PUSH invalidate item
    Note over A: Evict cache entry
    A->>R: GET lab:tracking:008:item
    R-->>A: v2
```

**Invalidation carries no new value.** The client only learns its copy is stale and must evict or reload it. Redis does not push `v2` directly into the local cache.

### 5.1. Redis Stops Tracking After One Invalidation

In default mode, once a key mutates, Redis removes that key's tracking entry from the invalidation table and notifies relevant clients. Only after the client reads the key from Redis again does Redis re-register it for future invalidations.

This matters if the application evicts its local cache, **never re-reads Redis**, and treats a locally recomputed value as valid: the server may no longer notify that client on the next mutation.

### 5.2. Tracking Is Per Key, Not Per Java Object

Suppose the JVM caches all of:

```text
GET user:42:name
HGET user:42:profile email
MGET product:101 product:102
```

A mutation to `user:42:profile` can require invalidating local values linked to **that entire Hash key**, not just the `email` field. Client libraries must map Redis keys ↔ multiple cached command results, especially for `MGET` and multi-field replies.

Never treat tracking as a per-*field* subscription or complex `FT.SEARCH` query watcher. It primarily binds to **accessed keys**.

## 6. RESP3 Push: Asynchronous Notifications on the Same Connection

**RESP3** introduces the **push message** type so Redis can deliver events outside direct command responses. With RESP3, a data-reading connection receives both command replies and invalidation notices.

Interactive example on test Redis:

**Terminal A** opens `redis-cli` with RESP3:

```bash
redis-cli -3
```

After connecting:

```redis
CLIENT TRACKING ON
GET lab:tracking:008:item
```

**Terminal B** on another connection:

```redis
SET lab:tracking:008:item new-value
```

Terminal A may print a push invalidation message. Exact rendering depends on `redis-cli`/RESP3 version; logically the payload names one or more keys to evict from cache.

### 6.1. A RESP3 Push Is Not a Second GET Response

Two message types must be kept apart:

```text
GET item      → data response from the GET command.
invalidate    → async push, not requested by a new GET.
```

A compliant RESP3 client needs a **parser/dispatcher** for push messages, rather than naively assuming "every socket write yields exactly one next response with no interleaved messages".

Hand-rolling a RESP3 client or using a library without push support risks misreading frames and corrupting the protocol stream. Prefer an official client library supporting client-side caching instead of parsing raw RESP bytes in business services.

### 6.2. Ordering on a Single Connection

Using one RESP3 connection for both requests and invalidations lets Redis preserve meaningful ordering along **the same byte stream**. This avoids one class of cross-socket races between data and invalidation sockets. Still, multithreaded apps must synchronize callbacks and cache updates, and disconnects/failovers still force flushing the local cache.

### 6.3. PUSH Is Not General Pub/Sub

Tracking invalidation pushes are tied to the connection and protocol. They are **not** public application `PUBLISH channel payload` broadcasts sent to arbitrary subscribers. Redis offers a RESP2 compatibility channel, yet routing remains governed by tracking semantics.

## 7. RESP2 and REDIRECT: Two Connections for Data and Invalidation

Redis Open Source offers a two-connection mode for RESP2 compatibility or when separating data reads from invalidation listeners:

1. Connection **I** (invalidation listener) obtains its ID via `CLIENT ID`.
2. In RESP2, I subscribes to the special channel `__redis__:invalidate`.
3. Connection **D** (data) enables `CLIENT TRACKING ON REDIRECT <I-client-id>`.
4. D issues read commands.
5. When a read key changes, invalidation is delivered to I.

### 7.1. Illustrative Commands on Standalone Redis Open Source

**Terminal I**:

```redis
CLIENT ID
```

Suppose it returns `42` (**example only**; use the real ID). On **the same Terminal I**:

```redis
SUBSCRIBE __redis__:invalidate
```

**Terminal D**, on a second connection:

```redis
CLIENT TRACKING ON REDIRECT 42
GET lab:tracking:008:item
```

**Terminal W**, a third writer connection:

```redis
SET lab:tracking:008:item changed
```

Terminal I receives the invalidation for the key. `CLIENT ID` is a **per-connection** ID—not a client count, and not a constant surviving reconnects. Never copy `42` if Redis returned a different ID.

### 7.2. The Special Channel Does Not Broadcast to All Subscribers

`__redis__:invalidate` looks like an ordinary Pub/Sub channel, yet under RESP2 `REDIRECT`, Redis routes notifications specifically to the **target client ID** registered by the data connection. Never assume every connection running `SUBSCRIBE __redis__:invalidate` receives invalidations from all other clients.

A notification payload can hold an **array of keys**. For full-database flush events, the protocol can send a special **null** message instructing the client to wipe its entire relevant cache.

### 7.3. Product Restrictions Must Be Stated Clearly

Redis compatibility documentation states **Redis Cloud/Redis Software does not support two-connection/`REDIRECT` mode** for client-side caching; those products require database 7.4+ and RESP3. Thus, a `CLIENT TRACKING ON REDIRECT ...` lab passing on Redis Open Source **does not prove** it works on managed Redis offerings.

### 7.4. Multiple Data Connections Redirecting to One Listener

On Redis Open Source, multiple D connections can `REDIRECT` to the same I connection. This works for pooling, provided the application manages all of:
- Obtaining the new listener ID after reconnects.
- Updating all D connections configured with `REDIRECT`.
- Callbacks marking stale entries and clearing caches.
- Detecting listener death and marking local caches stale.
- Re-registering tracking across connection swaps or node failovers.

Without a library handling the entire lifecycle, DIY implementations introduce more race bugs than performance gains.

## 8. OPTIN: Tracking Only Selected Reads

`OPTIN` helps when an application performs many reads of which only **a small subset** fits local caching. By default, Redis tracks none of the keys read over that connection.

```redis
CLIENT TRACKING ON OPTIN
GET lab:tracking:008:hot
CLIENT CACHING YES
GET lab:tracking:008:hot
```

- The first `GET` **is not tracked** because it wasn't opted in.
- `CLIENT CACHING YES` flags **the next read command on the same connection** for tracking.
- The subsequent `GET` is recorded by the server for future invalidations.
- Reads after that revert to the default `OPTIN` policy (untracked) unless another `CLIENT CACHING YES` precedes them.

`CLIENT CACHING YES` **does not enable tracking permanently on the connection**. It controls one command in strict protocol order.

### 8.1. The Command Must Immediately Precede the Read

Wrong:

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
PING
GET lab:tracking:008:hot
```

`CLIENT CACHING YES` applies to the **immediately following command**. If `PING` or anything else slips in between, the `GET` is not opted in as intended.

With connection pools and concurrent requests, never send `CLIENT CACHING YES` on connection A and `GET` on connection B. An automated library must keep the command pair contiguous on the **same physical connection**.

### 8.2. When OPTIN Fits

- Caching only `GET`s for slow-changing catalogs/configs.
- Excluding counters, sensitive session tokens, or write-hot keys.
- Shrinking the number of keys the server has to track.
- Having an explicit client API to mark cacheable reads.

Do not turn on `OPTIN` assuming all `GET`s are cached. In current Jedis versions, server `OPTIN` exists in Redis, yet **built-in Jedis CSC does not expose general `OPTIN`/`OPTOUT` options**; never assume Jedis's default API works differently from its actual implementation.

## 9. OPTOUT: Track by Default, Skip Specific Commands

`OPTOUT` is the inverse: eligible read commands are tracked by default unless explicitly opted out.

```redis
CLIENT TRACKING ON OPTOUT
GET lab:tracking:008:config
CLIENT CACHING NO
GET lab:tracking:008:counter
```

- `GET config` is tracked.
- `CLIENT CACHING NO` prevents the **next read command** (`GET counter`) from being tracked.
- Further reads resume normal tracking unless preceded by another `CLIENT CACHING NO`.

### 9.1. Quick Comparison of OPTIN and OPTOUT

| Property | `OPTIN` | `OPTOUT` |
| --- | --- | --- |
| Track reads by default? | No | Yes |
| Exception command | `CLIENT CACHING YES` | `CLIENT CACHING NO` |
| When to use | Small fraction of reads cacheable | Most reads cacheable |
| Common mistake | Forgetting YES → no invalidations | Forgetting NO → tracking unneeded keys |
| Scope/duration | Connection policy; YES affects next command | Connection policy; NO affects next command |

**Neither replaces the local-cache storage decision.** If Redis skips tracking a read while the JVM still caches that response long-term, the JVM won't receive invalidations for it.

## 10. BCAST: Prefix Broadcasting Without Tracking Individual Reads

In default mode, Redis only notifies about keys a connection may have read. **Broadcasting mode** replaces that with "notify whenever any key matching a prefix changes".

```redis
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product:
```

From that point:
- Redis does not track individual `product` keys read by the connection.
- Any modification to a key starting with `lab:tracking:008:product:` emits an invalidation to the subscribed connection.
- The connection can receive notices for keys **not present in its local cache**.
- No notifications are sent for keys outside registered prefixes.

### 10.1. How Does BCAST Differ from Default Tracking?

| Aspect | Default Tracking | `BCAST PREFIX` |
| --- | --- | --- |
| Does Redis remember specific read keys? | Yes, in invalidation table | Not per read key; uses prefix subscriptions |
| Key unread by client gets modified | No notification needed | Notified if matching prefix |
| Tracking table memory | Scales with key/client pairs | Independent of read set; holds prefix table |
| Notification volume | Focused on previously read keys | Can surge if prefixes are write-hot |
| Best fit | Local cache across diverse repeated reads | Clear key namespaces and few prefixes |
| Common mistake | Missing invalidations on disconnect | Flood of invalidations with no local copy |

### 10.2. BCAST Without PREFIX Is Dangerous

```redis
CLIENT TRACKING ON BCAST
```

Without `PREFIX`, the client logically receives invalidations for **every modified key** in the relevant Redis scope. On multi-tenant or write-heavy instances, this creates massive notification traffic and CPU load—unsuitable as a default.

### 10.3. PREFIX Is a String Prefix, Not a Glob Pattern

`PREFIX product:` matches `product:1` and `product:abc`. It does **not** mean a wildcard pattern like `product:*` in `SCAN MATCH`. Avoid appending `*` to a prefix when you actually want keys starting with `product:`.

Multiple prefixes can be specified:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product: PREFIX lab:tracking:008:config:
```

Never register **overlapping** prefixes such as `product:` and `product:vip:` on the same subscription, as Redis rejects overlapping prefixes. A single broader prefix covers sub-prefixes at the cost of extra invalidations; design clean namespaces.

### 10.4. Changing Prefixes Requires Off Then On

Redis has no command to remove one registered prefix piecemeal. When changing prefixes:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:config:
```

In a real client, **flush the local cache when switching modes** so values from old prefixes aren't kept without future notifications.

## 11. NOLOOP: Avoiding Self-Triggered Invalidations

Normally, a tracked connection mutating a key it tracked receives an invalidation to clear its own local copy. With `NOLOOP`, Redis **does not send invalidations back to the connection that executed the write**:

```redis
CLIENT TRACKING ON NOLOOP
```

This suits clients managing their own write-through cache: after `SET key newValue`, the client **already knows** the new value and updates or evicts its local cache itself, avoiding redundant self-invalidations.

**However:** `NOLOOP` does not turn a local cache into a write-through cache by itself. If the JVM fails to update its local cache after writing, it keeps serving the old value.

### 11.1. Critical NOLOOP Pitfall in Default Mode

In default tracking, modifying a key causes Redis to **remove that key from the invalidation table**, even when `NOLOOP` suppresses sending the notice back to the writing connection. Consequently, if the app updates and retains the local entry, the server may **no longer track that key** to warn about future writes from other clients.

Safer workflow:
1. After a confirmed write, update or evict the local cache appropriately.
2. **Re-read the key from Redis** to re-register tracking before trusting the cache against future changes.
3. Or use `BCAST` where appropriate and verified by library support, notifying by prefix independent of the read set.

### 11.2. Why Not Enable NOLOOP for Every Client?

Receiving invalidations from your own writes is a simple safety net. Without rock-solid write-through/invalidation logic, enabling `NOLOOP` **increases staleness risk** instead of optimizing anything—especially when a Redis client is shared across code layers where write paths don't know what caches hold.

## 12. Invalidations from SET, DEL, TTL, Eviction, and Flush

Redis emits invalidations whenever a tracked key changes or disappears, including:
- `SET` updating a String.
- `HSET` updating a Hash.
- `DEL`/`UNLINK` deleting a key.
- Key TTL expiring and Redis removing it from the keyspace.
- Key eviction under `maxmemory`.
- Database flushes invalidating the entire cache.

### 12.1. Invalidations Come from More Than Just Other Writers

Clients must not assume invalidations only follow `SET`. If the local cache keeps `session:42` after the Redis key expired, serving the local copy due to missed invalidation/TTL is a correctness bug.

When `FLUSHDB` or `FLUSHALL` runs (admin-only), the server can emit a special invalidation telling clients to **flush their entire cache**, not just one key name. In RESP2 redirected mode, a null payload signals clearing the local cache.

**Never run `FLUSHDB`/`FLUSHALL` on a shared environment to test notifications.** Test `DEL` on demo keys and simulate "clear all" in parser unit tests.

### 12.2. Do Not Use Tracking as a Change-Audit Log

Invalidations are hints to **drop stale copies**, not a durable event stream. They retain no record of who changed the key, old/new values, business commit times, or consumer ACKs. For audit trails or replay, use Redis Streams, a DB outbox, or an appropriate durable log.

### 12.3. Not the Same as Keyspace Notifications

Redis has a separate keyspace notifications feature using channels like `__keyevent@0__:expired` and `notify-keyspace-events`. That mechanism is **distinct from** server-assisted client-side caching: tracking sends invalidations automatically based on read sets/prefixes without enabling keyspace notifications.

## 13. Invalidation Table and Redis Server Memory Limits

In default tracking mode, Redis maintains an **invalidation table** mapping read keys to caching connections. This table consumes RAM/CPU and has a ceiling.

A common setting:

```redis
CONFIG GET tracking-table-max-keys
```

Redis documentation notes a default of about **1,000,000 keys** in many setups; verify exact numbers for your version and deployment. When the table needs room to track new keys, Redis can **evict older entries and proactively emit invalidations** as if those keys changed, removing their tracking records.

This protects correctness: caching clients drop local copies on receiving the invalidation, even though the value in Redis **never changed**.

### 13.1. The Table Limit Is Not the Local Cache Limit

| Resource | Where Used | Controlled By |
| --- | --- | --- |
| Tracking table | Redis server RAM | `tracking-table-max-keys` and server config |
| Prefix table (BCAST) | Redis server RAM | Registered prefixes and clients |
| Local cache | JVM heap | `CacheConfig`/policy and application |
| Network invalidations | Redis ↔ app | Write rate, fan-out, protocol |
| Redis replicas | Replica/AOF/RDB | Persistence/replication config |

Do not raise `tracking-table-max-keys` just to cut invalidations without measuring memory headroom, hit rate, and read-set size. On Redis Cloud/Software, configuration changes may go through the control plane instead of `CONFIG SET`.

### 13.2. Tracking Everything Can Be Expensive

If 10,000 connections each cache hundreds of thousands of rarely re-read keys, server memory for read sets grows substantially. Typical mitigations include shrinking local cache sizes, caching only hot keys, using `OPTIN` where supported, or using `BCAST PREFIX` for fitting workloads. No single configuration is universally optimal.

## 14. Race Condition When Data and Invalidations Travel on Two Sockets

In two-connection mode, a `GET` reply can arrive **after** a related invalidation notice.

```text
Connection D (data)              Connection I (invalidation)
-------------------              ---------------------------
GET foo sent to Redis
                                 receives invalidate foo
                                 deletes foo from cache
GET foo returns stale value
app puts stale value into cache
→ stale cache despite handling invalidation!
```

### 14.1. Why Can Invalidate Arrive Before the Response?

Network paths, buffering, and independent socket read schedules make delivery order between D and I non-deterministic in the application. Even if Redis processed `GET` before the writer updated the key, the data response can reach the client later than the invalidation on the other socket.

### 14.2. Placeholder/Generation Fence to Prevent Stale Caching

Illustrative algorithm:

```text
generation[key] = generation[key] or 0
g0 = generation[key]
mark(key, "loading", g0)
send GET key

on invalidate(key):
    generation[key] += 1
    remove local cache entry

on GET response(key, value, g0):
    if generation[key] == g0 and cache state is still loading(g0):
        cache[key] = value
    else:
        discard response for caching
        // Can return to caller per consistency policy,
        // but must NOT insert stale response into shared cache.
```

This is client-design pseudocode, not an official Jedis API. The core idea is **never populating the cache after an invalidation arrived during the read**.

On a single RESP3 connection, the protocol preserves stream order, yet Java synchronization is still required if invalidation callbacks and cache writers run on separate threads.

### 14.3. Synchronizing Local Caches for MGET/HGET

If `MGET` returns multiple keys, invalidating any key mid-load may require cancelling caching of the whole composite entry, or splitting into per-key entries with independent generations. For Hashes, an `HSET` changing another field can still require evicting cached `HGET` results for that same Redis key.

## 15. Disconnects, Broken Redirects, and Failovers: Always Flush Local Cache

A missed notification is far riskier than an ordinary cache miss. If a client loses its Redis connection while keeping its local cache and serving indefinitely, server updates may never show up.

**Safety rule:** whenever the data or invalidation connection drops, a Redis node/failover shifts, or tracking is re-enabled, **flush the affected local cache** before resuming cache usage.

### 15.1. Broken REDIRECT Handling

If listener I dies, Redis can emit a `tracking-redir-broken` notice in RESP3 or set the `broken_redirect` flag in `CLIENT TRACKINGINFO` on supporting versions. Never treat connection D still answering `GET` as proof the cache remains valid.

Recovery:
1. Mark local cache **untrusted** and flush.
2. Recreate a new listener and fetch its new `CLIENT ID`.
3. Subscribe to the appropriate channel (if RESP2 mode on OSS).
4. Reconfigure `CLIENT TRACKING ON REDIRECT new-id` on data connections.
5. Cache new data only after the listener is ready and tracking is active.

### 15.2. Notification Channel Health Checks

A connection can die half-open before TCP reports it. Clients need heartbeat/timeout logic and a **maximum window to serve local cache while the invalidation channel's liveness is unconfirmed**.

Redis documentation recommends monitoring the channel/connection and **flushing caches whenever reliable invalidation delivery can no longer be assumed**. Never rely solely on long TTLs when the channel is dead.

### 15.3. Reconnects Change Tracking Identity

A new connection gets a new client ID. Keys Redis remembered for the old connection **do not automatically transfer** across reconnects. That is why client libraries reconfigure tracking and typically flush caches whenever any pooled connection drops.

### 15.4. Replication/Failover and Staleness

Client-side caching does not build a consistency protocol across primary, replicas, and source databases. Reading from lagging replicas causes invalidations and re-reads to reflect older states than the primary. For strong read-your-writes decisions, design routing/consistency at the system level rather than relying on `CLIENT TRACKING`.

## 16. CLIENT TRACKINGINFO and Connection Diagnostics

Redis 6.2+ provides:

```redis
CLIENT TRACKINGINFO
```

It returns info **for the calling connection**, typically including:
- `flags`: `on`/`off`, `bcast`, `optin`, `optout`, `noloop`, `broken_redirect`, and `caching-yes`/`caching-no` state.
- `redirect`: target client ID or special value.
- `prefixes`: registered prefixes.

Do not run it in terminal B expecting it to describe terminal A's tracking; those are **two distinct client connections**.

Example:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product:
CLIENT TRACKINGINFO
CLIENT TRACKING OFF
CLIENT TRACKINGINFO
```

The final call shows tracking disabled (per version/protocol). Re-verify if a client pool manages tracking internally, as a manual `CLIENT TRACKING OFF` breaks the library's contract.

### 16.1. CLIENT ID Is Not a Cache Entry ID

`CLIENT ID` is only a connection identifier for `REDIRECT`/administration. It changes on reconnect. It is neither a Redis key ID, a user ID, nor a data version.

## 17. Java Jedis: Enabling Client-Side Caching with CacheConfig

Current Redis Jedis documentation recommends configuring **RESP3** and passing a `CacheConfig` when creating the client. Jedis supports CSC starting in 5.2.0; from Jedis 7.2, `RedisClient` is the new pooled connection API replacing older class patterns in modern docs.

Example for a **test** standalone Redis, using Java with Jedis `RedisClient.builder` and `CacheConfig`:

```java
import redis.clients.jedis.CacheConfig;
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.RedisProtocol;

public final class LocalCacheDemo {
    public static void main(String[] args) {
        // Test environment. Production loads endpoint/TLS/credentials
        // from secure config, never hardcoding passwords in source.
        var redisConfig = DefaultJedisClientConfig.builder()
                .protocol(RedisProtocol.RESP3)
                .build();

        CacheConfig cacheConfig = CacheConfig.builder()
                .maxSize(1000)
                .build();

        try (RedisClient client = RedisClient.builder()
                .hostAndPort(new HostAndPort("127.0.0.1", 6379))
                .clientConfig(redisConfig)
                .cacheConfig(cacheConfig)
                .build()) {

            String key = "lab:tracking:008:jedis";
            client.set(key, "v1");

            String first = client.get(key);   // typically cache miss
            String second = client.get(key);  // typically cache hit

            System.out.println(first + " / " + second);

            // Test from ANOTHER redis-cli connection:
            // SET lab:tracking:008:jedis v2
            // After the client processes push invalidation, the next get
            // fetches v2 from Redis and caches the new copy.
        }
    }
}
```

**Example limitations:** specific to the modern Jedis API and local test Redis, not a complete production template. If your dependency uses another Jedis version, check class names and builders for your version. `CacheConfig.maxSize(1000)` caps local entry count per library policy and does not alter server-side `tracking-table-max-keys`.

### 17.1. Manually Evicting Local Cache

Modern Jedis exposes the cache object via `client.getCache()` to delete a Redis key locally or flush everything:

```java
client.getCache().deleteByRedisKey("lab:tracking:008:jedis");
client.getCache().flush();
```

This **only touches the JVM cache**, never running `DEL` or `FLUSHDB` on the Redis server. It is a sensible safeguard whenever the app detects the local cache is no longer trustworthy.

### 17.2. Built-In Jedis Does Not Equal Every CLI Mode

Per current Redis Jedis guidance, **server `OPTIN`/`OPTOUT` and `BCAST` are not exposed as customizable modes in built-in Jedis CSC**. Therefore:
- Use `CacheConfig` for settings supported by the library.
- When learning `BCAST PREFIX` or `OPTIN`, experiment via `redis-cli`/RESP3 or a compatible client.
- Never manually send `CLIENT TRACKING ON BCAST` on a Jedis-managed pooled connection expecting its internal cache to keep working normally; you risk breaking library-managed tracking state.

### 17.3. Pools and Connection Lifecycles

A `RedisClient` may maintain multiple physical connections. Redis tracking operates **per connection**, while the local cache can be shared across the client. The library must manage enabling tracking on needed connections and synchronizing invalidations. Per Jedis docs, if any participating connection drops, the library may **flush the entire local cache** to prevent staleness.

Never run `CLIENT TRACKING ON` once on a random `JedisPool` connection assuming every connection borrowed later tracks keys. Use official cache APIs or manage connection lifecycles meticulously.

## 18. Interaction with Pipelining: Two Distinct Optimizations

**Pipelining** allows sending multiple commands over the network without having to wait for each command's individual response before sending the next command. **Client-side caching** allows some reads to **send no Redis commands at all** thanks to the local cache.

| Characteristic | Pipelining | Client-Side Caching |
| --- | --- | --- |
| Primary goal | Reduce RTT for command **batches** | Eliminate network round-trips for **cache hits** |
| Where does the data live? | Redis still executes the commands | JVM holds a copy |
| Needs invalidation? | Not a core function | **Yes** |
| Needs many independent commands? | Can be beneficial | Not required |
| Makes the batch atomic? | **No** | **No** |
| Suitable for | Read/write batches, imports, updates | Hot keys read repeatedly and updated infrequently |
| Risks | Output/input queues, memory, long pipelines | Stale cache, push loss, local memory |

### 18.1. Pipelining Does Not Guarantee Transactions

```text
Client A pipeline: GET k1, GET k2, GET k3
Client B: SET k2 ...
```

Redis may process some commands from client B in between the stages where the server receives A's commands, depending on the network/event loop. Do not treat a pipeline as `MULTI/EXEC`, and do not assume multi-key data is an atomic snapshot.

### 18.2. CLIENT CACHING in a Pipeline Needs the Correct Order

`CLIENT CACHING YES/NO` affects **the next command on the same connection**. If a pipeline library batches commands out of order, accidentally inserts another command, or splits commands across multiple connections, tracking will not mean what is expected.

Similarly, a RESP3 pipeline can receive invalidation pushes interleaved with replies according to the protocol; the client library must parse them properly and not assume there are only plain replies matching the command list.

### 18.3. Combining Deliberately

One strategy:
- Read hot configs using client-side caching.
- Use pipelining for concurrent batch writes or data unsuitable for local caching.
- Use a non-caching connection/client for highly volatile commands.
- Do not create overly large batches that cause the server to buffer replies, increasing memory and p99.

**Measure in practice** across options; do not conclude "pipeline + caching is always fastest".

## 19. What Gets Cached and What Does Not?

Redis server tracking can record many read commands that access keys, even when the command processes data such as `STRLEN`. However, a **client library** may only support caching the results of a specific set of commands.

Per Redis guidance on CSC:
- Many pure read commands can use the local cache, such as `GET`, `HGET`, and other deterministic read operations supported by the client.
- Some *non-deterministic* commands such as `HRANDFIELD`, `HSCAN`, `ZRANDMEMBER` should not be cached in the same way.
- Redis Search `FT.*` commands such as `FT.SEARCH` are not among the common client-side caching commands of official clients.
- Some frequently updated probabilistic/time-series types are not automatically cached by CSC libraries.
- Write commands such as `SET`/`HSET` are not cache read operations; the library must handle write invalidation/consistency.

Do not assume that because Redis records a command as "key was read", **Jedis will definitely cache the response** for that command. Check the command/cacheability table for the exact client/version.

### 19.1. Cached Null/Missing Keys Need Management

If `GET` targets a nonexistent key, the application may want negative caching to reduce load. However, when another client creates that key, invalidation must be handled properly. The scope of support for caching null/missing values depends on the library; do not write a custom long-lived negative cache without a mechanism to update when the key is created.

### 19.2. Do Not Cache Results Requiring Immediate Freshness

Although `GET session:42` is a read command, some use cases must never serve stale tokens, access permissions, or balances. The "cacheable" decision depends on **business semantics**, not just the command type. You can set a short local max age or disable CSC on sensitive read paths.

## 20. Redis Cluster and Per-Node Tracking

In Redis Cluster, keys are distributed across hash slots/nodes. Tracking on a connection is tied to the Redis node serving the commands; at the protocol level, invalidations are handled per relevant node/connection. When topology changes due to `MOVED`/`ASK`, resharding, or failover:
- The client may switch to a new node or open a new connection.
- Server tracking state on the old node/connection is not automatically transferred as a cluster-wide snapshot.
- The local cache may have to flush and re-register per new node.
- Do not infer from "having one live RESP3 connection" that every shard key is already being tracked properly.

With modern Jedis `RedisClusterClient` supporting CSC, prefer the library-managed API and verify behavior during slot migration/failover. If building your own tracking layer, you need key-to-node routing, subscriptions on the necessary nodes, redirect handling, and flushing when topology changes.

### 20.1. No Need to Put Every Key into One Hash Tag Just for Caching

`CLIENT TRACKING` does not require all cached keys to be in the same hash slot. Putting every key under a single tag like `{cache}` can create a hot slot/hot node, reducing Redis Cluster's distribution capability.

### 20.2. Multi-Key Reads and Shard Boundaries

Multi-key commands such as `MGET` are subject to slot rules depending on mode/client. If a cluster-aware client splits the command into multiple requests, the local cache must handle invalidation per **individual original key** and handle cases where one shard fails. Do not treat an `MGET` response as atomically consistent across multiple nodes if the client splits the request itself.

## 21. Security: Key Names, Tenants, and ACLs

Invalidation messages contain **Redis key names**, so the namespace itself can leak information. Do not put emails, phone numbers, secret tokens, or sensitive document names directly in keys if listeners/telemetry can see key names.

### 21.1. Namespaces and Redis Permissions

- Restrict ACLs to the command groups and key patterns actually needed.
- Do not allow end users to freely send `CLIENT TRACKING` or configure `BCAST` on the system's pooled connections.
- Use tenant/service key prefixes with authorization checks in the application.
- In multi-tenant setups, do not use prefixless `BCAST` on a shared instance.
- Configure Redis TLS/ACL for production; do not hardcode credentials in source code.
- Do not log the entire invalidation key list if it contains sensitive data.
- Redis tracking does not turn read access into authorization: who can read a key depends on Redis ACLs/the app, not on the cache mode.

### 21.2. BCAST PREFIX Is Not a Security Boundary

`BCAST PREFIX tenant42:` only selects the notification scope; it does **not** automatically restrict a client from calling `GET tenant43:...` if the ACL permits it. For sensitive user data, enforce permission checks at the right layer and use cache keys with full scope/role so results are never mixed.

## 22. Monitoring: Measuring Hit Rate, Invalidations, and Stale-Risk

Do not optimize by gut feeling ("the cache is running, so it's fast"). Measure before and after enabling:

| Metric | Measured At | Meaning |
| --- | --- | --- |
| `client_cache_hit_rate` | Jedis/application metrics | Reduction in network round-trips |
| `client_cache_misses` | Local cache | Reads still going to Redis |
| `client_cache_size`/bytes | JVM | Heap/GC cost and OOM risk |
| `tracking_total_keys`/items/prefixes | `INFO` if the version provides it | Server tracking overhead |
| `invalidation_messages_sec` | Client callback/transport | Fan-out and write churn |
| `invalidation_queue_lag_ms` | Client | Risk of serving stale data due to slow processing |
| `cache_flushes_total` | Client | Reconnect/topology/health-trigger |
| `reconnects_total` | Client | Sign of tracking state being frequently reset |
| Redis `cmdstat_get`/QPS | Redis `INFO commandstats` | Reduction in actual GETs hitting the server |
| Redis network in/out, CPU | Server exporter | Benefit and cost of pushes |
| p50/p95/p99 API latency | Application tracing | Whether the optimization actually helps users |
| JVM GC pauses/heap | Java metrics | Whether growing the local cache adds GC pressure |

`INFO` may expose tracking stat fields, though exact fields vary across versions and managed services. Cache-specific metrics must come from the client library or custom instrumentation.

### 22.1. Verifying Effectiveness with MONITOR Only on Test Redis

In a test environment monitoring terminal:

```redis
MONITOR
```

Run Java Jedis `get(key)` twice:
- Without local caching: Redis sees two `GET`s.
- With CSC enabled and valid entry: Redis typically sees only the first `GET`; the second is served locally so `MONITOR` shows no second `GET`.

`MONITOR` carries heavy overhead and exposes payloads/commands; **never run it on busy production Redis** just to benchmark CSC. Use metrics, tracing, or test workloads instead.

### 22.2. Estimating Local Memory

Suppose local memory cap is 16 MiB and an average entry (key + value + overhead) is ~1 KiB. Entry count may fit tens of thousands or fewer depending on Java object overhead and cache metadata; measure via real heap profiling rather than treating Redis `MEMORY USAGE key` as Java object size.

When hit rates are low and evictions high, raising `maxSize` can add GC pressure without improving throughput.

## 23. Lab Exercises: Testing Default Mode, OPTIN, BCAST, and NOLOOP

**Prerequisites:** standalone test Redis Open Source 6.2+ supporting RESP3, and multiple `redis-cli` connections. Only write keys under `lab:tracking:008:...`. On Redis Cloud/Software, skip `REDIRECT` and test RESP3; never alter ACLs or server-wide `CONFIG` in production.

### 23.1. Prepare Test Data

**Terminal W**:

```redis
SET lab:tracking:008:item v1
SET lab:tracking:008:hot h1
SET lab:tracking:008:counter 100
SET lab:tracking:008:product:101 book
SET lab:tracking:008:config:theme light
```

### 23.2. Default Mode Over RESP3

**Terminal A:** open `redis-cli -3` and run:

```redis
CLIENT TRACKING ON
CLIENT TRACKINGINFO
GET lab:tracking:008:item
```

**Terminal W:**

```redis
SET lab:tracking:008:item v2
```

Watch Terminal A receive the push invalidation if your `redis-cli`/version displays it. Then re-read:

```redis
GET lab:tracking:008:item
```

Expect the new value `v2`. Note this demonstrates **server tracking**; `redis-cli` keeps no local result cache to return `v2` without sending `GET`.

### 23.3. OPTIN Tracking Only One Read

**Terminal A**, start the new policy:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON OPTIN
GET lab:tracking:008:hot
CLIENT CACHING YES
GET lab:tracking:008:hot
CLIENT TRACKINGINFO
```

**Terminal W:**

```redis
SET lab:tracking:008:hot h2
```

Because `GET hot` immediately followed `CLIENT CACHING YES`, A registered tracking for that key. To verify a **non-opted-in** key, read another key **without** calling `CLIENT CACHING YES` first; when W modifies it, A receives no invalidation for that key.

### 23.4. OPTOUT Skipping One Read

**Terminal A:**

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON OPTOUT
CLIENT CACHING NO
GET lab:tracking:008:counter
GET lab:tracking:008:item
```

`counter` is untracked due to `CLIENT CACHING NO`; `item` is tracked under default `OPTOUT`. When W updates both keys, an invalidation for `item` can appear, while `counter` produces no notification from that opted-out `GET`.

### 23.5. BCAST by Prefix

**Terminal A:**

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product:
CLIENT TRACKINGINFO
```

A does not need to read `product:101` beforehand. **Terminal W**:

```redis
SET lab:tracking:008:product:101 ebook
SET lab:tracking:008:config:theme dark
```

A receives an invalidation for `product:101` despite never reading it, yet receives none for `config:theme` because it falls outside the `product:` prefix.

### 23.6. NOLOOP on a Self-Writing Connection

**Terminal A:**

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON NOLOOP
GET lab:tracking:008:item
SET lab:tracking:008:item v3
```

A receives **no** invalidation for its own write. Yet in default mode, the write removed the key from A's tracking. To see invalidations from client W next time, A must:

```redis
GET lab:tracking:008:item
```

Then W runs:

```redis
SET lab:tracking:008:item v4
```

Now A receives the invalidation because it re-read/re-tracked the key. Without re-reading, don't be surprised when A receives no alert for W's subsequent write.

### 23.7. Testing REDIRECT Only on Redis Open Source

**Terminal I:** in RESP2, fetch `CLIENT ID` (e.g., 57), then `SUBSCRIBE __redis__:invalidate`.

**Terminal D:**

```text
CLIENT TRACKING ON REDIRECT <Terminal-I-ID>
GET lab:tracking:008:item
```

**Terminal W:**

```redis
SET lab:tracking:008:item v5
```

Terminal I receives the corresponding invalidation. Replace `<Terminal-I-ID>` with the real ID—never paste the placeholder into `redis-cli`. On Redis Cloud/Software, **do not** attempt `REDIRECT` as it is unsupported per compatibility docs.

### 23.8. Clean Up Keys and Disable Tracking on the Right Connection

On **Terminal A/D** where tracking was enabled:

```redis
CLIENT TRACKING OFF
```

On the test Redis, after terminals finish:

```redis
UNLINK lab:tracking:008:item lab:tracking:008:hot lab:tracking:008:counter
UNLINK lab:tracking:008:product:101 lab:tracking:008:config:theme
UNLINK lab:tracking:008:jedis
```

Delete only lab keys you own. Never run `FLUSHALL`, `FLUSHDB`, or alter server-wide tracking-table configs to set up a demo.

## 24. Common Errors and Diagnostics

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| `CLIENT TRACKING` unrecognized | Too old Redis / incompatible server | `INFO server`, release/edition, smoke test |
| `CLIENT TRACKING ON` returns OK yet Java calls Redis on every GET | No local cache or library lacks `CacheConfig` | Configure Jedis, monitor in test |
| No push visible in `redis-cli` | Using RESP2 without REDIRECT, didn't GET key, CLI rendering | `redis-cli -3`, `TRACKINGINFO`, and 2-connection test |
| `REDIRECT` rejected | Cloud/Software unsupported, wrong client ID, dead listener | Compatibility, `CLIENT ID`, listener state |
| No invalidation after `CLIENT CACHING YES` | Another command slipped between YES and GET | Same connection, exact ordering |
| `BCAST` floods traffic | Prefix too broad or missing PREFIX | Narrow prefix and check write rate |
| `PREFIX` fails to filter right | Used `*` wildcard or overlapping prefixes | Use literal string prefixes, OFF/ON reset |
| After `NOLOOP`, misses invalidations from other writers | Key became untracked after self-write | Re-GET to re-register or change mode |
| Cache returns stale data after reconnect | Forgot to flush local cache / re-enable tracking | Flush-on-disconnect, reconnect lifecycle |
| Client receives null invalidation | Full database flush or mass-invalidation event | Flush local cache per protocol |
| Redis memory climbs from tracking | Large read set, high table limit | `tracking-table-max-keys`, policy/cache size |
| JVM OOM / high GC | Too many cached objects/metadata | Local maxSize/memory, profiling |
| Low HIT rate despite cache enabled | Few repeated reads, frequent updates, heavy eviction | Profile workload; skip caching write-hot paths |
| Redis Cluster reshard makes cache stale | Connection/node routing shifted | Cluster-aware library, flush/re-register |
| Cache leaks another tenant's data | Missing key prefix or auth filter | Tenant isolation/ACL, never cache unscoped keys |
| Heavy `MONITOR` on prod | Left MONITOR debugging on too long | Use metrics/tracing; MONITOR in test only |
| Invalidations arrive yet cache still stale | D/I race or slow callback | Generation fence, serialized callbacks, flush on signal loss |

## 25. Scenario and Self-Check Questions

**Q1.** Why doesn't `CLIENT TRACKING ON` automatically make every `redis-cli GET` return from a local cache?

**Q2.** Which keys does default Redis tracking remember, and when must you re-read to keep receiving invalidations?

**Q3.** How does a RESP3 push message differ from a `GET` reply? Why must client parsers distinguish the two?

**Q4.** In Redis Open Source RESP2, which connections does `REDIRECT` require? Why call `CLIENT ID`?

**Q5.** From which version does Redis Cloud/Software support CSC per compatibility docs? Does it support `REDIRECT` or RESP2?

**Q6.** `CLIENT TRACKING ON OPTIN` + `GET foo`, without calling `CLIENT CACHING YES`. Is `foo` tracked?

**Q7.** Does `CLIENT CACHING YES` followed by `PING` then `GET foo` track `foo` under `OPTIN`?

**Q8.** How does `OPTOUT` differ from `OPTIN`? Does `CLIENT CACHING NO` last forever?

**Q9.** Does `BCAST PREFIX user:` require the client to have run `GET user:123` first? Which costs rise?

**Q10.** Why is `BCAST` without `PREFIX` dangerous on a Redis shared across multiple services?

**Q11.** With `CLIENT TRACKING ON NOLOOP`, after a client runs `SET foo` itself, why might it need to run `GET foo` again to receive future invalidations?

**Q12.** A JVM holds a local cache, and the invalidation connection dies. May it keep serving the cache indefinitely?

**Q13.** Why do races occur when `GET` replies and invalidations arrive on two sockets? Describe a generation fence/placeholder.

**Q14.** Where does `tracking-table-max-keys` cap memory? Is it the same as max entries in Java Jedis?

**Q15.** Can Redis emit an invalidation even if the key's value never changed? Why, when the tracking table needs room?

**Q16.** What must clients do to local caches on `DEL`, key expiration, and server eviction?

**Q17.** Does `CLIENT TRACKINGINFO` describe all Redis clients or only the calling connection?

**Q18.** In what two ways do pipelining and client-side caching cut RTT? Do either make multi-key commands atomic?

**Q19.** What configuration does Jedis need to enable automatic CSC? Why shouldn't you manually change tracking mode on a Jedis-managed pooled connection?

**Q20.** Why doesn't a 1-minute Redis key TTL mean a local cache is always safe to keep for 1 minute?

**Q21.** Can a client cache serve stale prices after PostgreSQL changed while Redis wasn't updated yet? Does `CLIENT TRACKING` solve that?

**Q22.** An app keys its cache by `userId` even though the result also depends on role/tenant. What is the risk and fix?

### Suggested Answers

1. Tracking is a server invalidation signal; local caching must be implemented by the client library/application.
2. Keys read over the connection (eligible reads); after invalidation, re-read to re-register tracking.
3. Asynchronous push, not the current command's reply; parser must route events to the cache handler.
4. Data connection D and invalidation listener I; needs I's real ID for `REDIRECT`.
5. Cloud/Software database Redis 7.4+ with RESP3; no `REDIRECT`/two-connection mode.
6. No.
7. No; `YES` only applies to the very next command.
8. `OPTIN` skips tracking by default, `OPTOUT` tracks by default; `NO` applies to one command.
9. No; receives prefix notifications even without reading, increasing invalidation volume.
10. Broadcasts every mutated key, raising bandwidth/CPU and potentially exposing key names.
11. Own write clears tracking entry; `NOLOOP` only suppresses the notification, requiring re-read.
12. No; flush cache and re-establish tracking/connection health.
13. Invalidation can arrive before an older `GET` response; generation fence blocks caching if generation changed.
14. Redis server tracking table, separate from JVM local cache caps.
15. Yes; Redis proactively emits invalidations when evicting tracking entries to reclaim RAM.
16. Evict cache entry and re-read if needed.
17. Only the calling connection.
18. Pipelining batches commands to cut RTT; caching skips requests on hits; neither creates transactions.
19. RESP3, `CacheConfig`, supported Jedis; library manages connection state/pushes internally.
20. Redis TTL and local cache invalidation/heartbeat lifetimes are separate.
21. Yes; tracking reflects Redis mutations, unaware of unpropagated PostgreSQL updates.
22. Cross-tenant/role leakage; cache keys must include full authorization scope.

## 26. Pre-Production Checklist

| Item | Condition to Satisfy | Evidence |
| --- | --- | --- |
| Server capability | `CLIENT TRACKING` supported on real endpoint | Smoke test + server version/edition |
| Protocol | RESP3 push works with real library | 2-client integration test |
| Product compatibility | Not relying on `REDIRECT` on Cloud/Software | Verified compatibility matrix |
| Client library | Jedis version/`CacheConfig`/cacheable commands | Dependencies and tests |
| Connection lifecycle | Flush on listener/connection loss, re-register on reconnect | Chaos/reconnect test |
| Race prevention | Never cache stale response after invalidation | Deterministic concurrency test |
| Mode selection | Default/`OPTIN`/`OPTOUT`/`BCAST` chosen for workload | Cache hit rate, invalidation QPS |
| `NOLOOP` | Self-write consistency and re-tracking verified | Unit/integration tests |
| Memory | Local heap and Redis tracking-table within budget | Heap profile + `INFO` metrics |
| Cluster | Failover/reshard does not serve long-lived stale cache | Cluster test |
| Security | ACL, tenant isolation, key names, TLS | Review + penetration tests |
| Data lifecycle | TTL, delete, eviction, full cache flush | Expiration/invalidation tests |
| Performance | Hit rate, p95/p99, Redis GET QPS, invalidation overhead | Representative load test |
| Rollback | Disabling caching safely falls back to reading Redis | Feature flag and playbook |
| Monitoring | Alerts for disconnects, invalidation backlog, hit-rate drops | Dashboards/alerts |

**Key acceptance criterion:** in a two-client test, one connection reads/caches `v1`, another writes `v2`, and the first receives the invalidation and reloads `v2`. When the invalidation connection drops, the client **must not keep trusting** local `v1` forever. Enable CSC only after verifying both happy paths and failure modes.

## References

- [Redis CLIENT TRACKING — ON/OFF, REDIRECT, BCAST, OPTIN/OPTOUT, PREFIX, NOLOOP syntax](https://redis.io/docs/latest/commands/client-tracking/)
- [Redis CLIENT CACHING — opt in or out of tracking for the next command](https://redis.io/docs/latest/commands/client-caching/)
- [Redis CLIENT TRACKINGINFO — connection flags, redirect, prefixes](https://redis.io/docs/latest/commands/client-trackinginfo/)
- [Redis client-side caching — technical docs on tracking, redirect, races, disconnects](https://redis.io/docs/latest/develop/use/client-side-caching/)
- [Redis client-side caching introduction — how it works and cacheable commands](https://redis.io/docs/latest/develop/clients/client-side-caching/)
- [Redis Software/Cloud compatibility — RESP3 7.4+, no REDIRECT support](https://redis.io/docs/latest/operate/rs/references/compatibility/client-side-caching/)
- [Redis Jedis — creating clients with RESP3, CacheConfig, and local cache](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Redis RESP protocol specification — push messages](https://redis.io/docs/latest/develop/reference/protocol-spec/)
- [Redis CLIENT ID — connection ID](https://redis.io/docs/latest/commands/client-id/)
- [Redis CONFIG GET — reading configuration within granted permissions](https://redis.io/docs/latest/commands/config-get/)
- [Redis INFO — server/client/memory/commandstats](https://redis.io/docs/latest/commands/info/)
- [Redis MONITOR — observing commands, controlled lab use only](https://redis.io/docs/latest/commands/monitor/)
- [Redis pipelines — sending multiple commands without awaiting each reply](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis Cluster specification — hash slots, routing, and failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis EXPIRE — key TTL and data lifecycle](https://redis.io/docs/latest/commands/expire/)

**Key Takeaway:** `CLIENT TRACKING` lets Redis support **client-side cache invalidation**, rather than creating a local cache itself. Default mode tracks read keys; `OPTIN`/`OPTOUT` select reads via `CLIENT CACHING YES/NO`; `BCAST PREFIX` notifies by namespace without requiring prior reads; `NOLOOP` suppresses self-write notices at the risk of **losing tracking after writes**. RESP3 pushes share the connection; RESP2 on Redis Open Source uses `REDIRECT` across two connections and requires race handling. Solution reliability depends on **the cache library, connection lifecycle, flush-on-disconnect, RAM bounds, security, and failure testing**—not merely issuing `CLIENT TRACKING ON`.
