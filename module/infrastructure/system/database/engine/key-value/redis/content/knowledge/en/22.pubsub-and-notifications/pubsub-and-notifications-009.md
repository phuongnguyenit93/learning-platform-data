# Designing Data Refresh Notifications and Client Synchronization with Redis

In a system spanning multiple applications or Java instances, data may live in a database, Redis, and per-process local caches. When a user updates their profile, inventory changes, or configuration shifts, other processes need to know **which data changed** to avoid serving stale values. A familiar option is **Redis Pub/Sub**: the writer emits a notification, listening processes receive it, and they refresh or invalidate their caches.

However, **Pub/Sub is not a guaranteed delivery system**. Redis keeps no message history for subscribers to catch up after disconnects, has no per-subscriber ACK mechanism, and does not automatically replay missed messages. Thus, a sound architecture cannot simply say "write, then `PUBLISH`, and every client is guaranteed to stay synced". You must design notification contracts, version checks, refresh strategies, race-condition protections, resynchronization paths, and alternatives when zero message loss is mandatory.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the Redis module, connecting with String, Hash, Set, Sorted Set, Streams, TTL, caching, replication, clustering, Java clients, and operational monitoring. The focus is **designing data refresh notifications and client synchronization**, progressing from a simple hands-on example to production decisions.

> **Scope:** Examples use a dedicated practice Redis instance and keys/channels starting with `demo:notify:` or `app:cache:`. Never enable keyspace notifications or alter shared Redis configurations without assessing impact and admin permissions. Java examples illustrate core principles; production apps must add security, monitoring, clean connection closing, and testing against real client versions.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the flow **write data → emit invalidation → subscriber updates cache → reader gets new version**.
2. Use `SUBSCRIBE`, `PSUBSCRIBE`, and `PUBLISH` to send notifications, understanding `PUBLISH` output **is not a business processing ACK**.
3. Distinguish **cache invalidation**, **refresh notifications**, **pushing full data**, and **versioned change signals**.
4. Explain Redis Pub/Sub's **at-most-once** semantics, message-loss scenarios, and disconnect limits.
5. Design compact payloads carrying `entity`, `id`, `version`, `action`, and safe metadata without leaking sensitive data unnecessarily.
6. Handle delayed, out-of-order notifications, in-flight stale fetches, and overwriting newer cache entries with older data.
7. Define **reconnect + resync + TTL fallback + reconciliation**, even when Pub/Sub appears healthy.
8. Distinguish application Pub/Sub from **keyspace notifications** and **server-assisted client-side caching (`CLIENT TRACKING`)**.
9. Choose when **Redis Streams/consumer groups or transactional outboxes** must replace Pub/Sub.
10. Write a Java Lettuce example with a dedicated subscriber connection, fast callbacks, and overload detection.
11. Understand global Pub/Sub vs. sharded Pub/Sub in Redis Cluster, plus fan-out bandwidth costs.
12. Test race conditions, disconnections, and operational metrics for data synchronization.

## 2. The client synchronization problem in multi-instance systems

Suppose an account management application has:

- **Database** as the authoritative source for display names, statuses, and permissions.
- **Redis** holding cached profiles under `user:42:profile`.
- **Java APIs A, B, C** maintaining local in-RAM caches to reduce Redis calls.
- **Browsers** connected to backends via HTTP, WebSockets, or Server-Sent Events (SSE).

When user 42 changes their name from `Linh` to `Linh Nguyễn`, any layer holding the old name must update or evict it.

```mermaid
flowchart LR
    Writer["API A: update profile"] --> DB["Primary data source"]
    DB --> Cache["Redis key user:42:profile"]
    Writer -->|"PUBLISH invalidate user:42, v18"| Pub["Redis Pub/Sub"]
    Pub --> B["API B: local cache"]
    Pub --> C["API C: local cache"]
    B -->|"cache miss / refetch"| Cache
    C -->|"cache miss / refetch"| Cache
    B --> Browser["WebSocket/SSE/HTTP to browser"]
```

This flow is merely the **typical happy path**, not a distributed transaction. If the database commits and the writer crashes before `PUBLISH`, other APIs won't be notified immediately. If a subscriber is temporarily disconnected, it misses Pub/Sub messages sent during that interval.

**Foundational rule:** notifications accelerate **convergence toward fresh state**, while the authoritative data source and resynchronization paths determine whether the system recovers accurately after failures.

### 2.1. Distinguishing cache layers

| Layer | Example | Appropriate refresh strategy |
| --- | --- | --- |
| Authoritative DB | PostgreSQL/MySQL or domain store | Transactions and record versions |
| Redis data cache | `user:42:profile` | Rewrite/invalidate per cache policy |
| JVM local cache | Caffeine/ConcurrentHashMap | Evict key or refresh upon signal |
| Browser state | Profile screen data | SSE/WebSocket or HTTP refetch |
| CDN/proxy cache | Public HTTP responses | Platform-specific TTLs and purge/invalidation |

A `PUBLISH` command to Redis **never pushes directly to browsers**. Browsers generally require a backend gateway authorized to subscribe to Redis and forward notices via WebSocket/SSE, or simply detect staleness and issue an HTTP refetch.

## 3. How does Redis Pub/Sub operate?

Core commands:

| Command | Function | Characteristics |
| --- | --- | --- |
| `SUBSCRIBE channel [channel ...]` | Watch specific channels | Keeps connection open to receive messages |
| `PSUBSCRIBE pattern [pattern ...]` | Watch channels via glob pattern | E.g., `app:cache:*` |
| `PUBLISH channel message` | Emit message | Persists no message history |
| `UNSUBSCRIBE [channel ...]` | Drop channel subscriptions | Issued on subscriber connection |
| `PUNSUBSCRIBE [pattern ...]` | Drop pattern subscriptions | Applies only to patterns |
| `PUBSUB CHANNELS [pattern]` | Inspect channels with active subscribers per scope | Not a message history list |
| `PUBSUB NUMSUB [channel ...]` | Inspect subscriber counts for queried channels | Does not prove anyone finished processing |

### 3.1. Minimal two-terminal lab

**Terminal A:** open a subscriber and keep the process running:

```bash
redis-cli SUBSCRIBE app:cache:invalidate
```

**Terminal B:** send a message:

```bash
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":18,"action":"invalidate"}'
```

Terminal A displays the channel and JSON text as a `message` event. Redis does not parse this JSON to figure out which keys to delete; **the subscriber decodes it and executes application logic**.

The `PUBLISH` reply is typically the count of clients targeted per Redis's publish/subscription semantics at that instant. Returning `1` **does not** prove the subscriber cleared its cache, read fresh data from the DB, or updated any browser UI.

### 3.2. Testing with no subscribers

Close Terminal A and re-run Terminal B:

```bash
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":19,"action":"invalidate"}'
```

With no matching subscribers, the reply can be `0`. The message **is not held back** so Terminal A could receive it upon re-subscribing.

This is Pub/Sub's intended design, not a failure Redis recovers via replay. Whenever every event must be retained and processed, choose a different model.

### 3.3. Pattern subscriptions

```bash
redis-cli PSUBSCRIBE 'app:cache:*'
```

A pattern subscriber receives notifications on `app:cache:invalidate`, `app:cache:refresh`, etc. Replies arrive as `pmessage` frames carrying the pattern, actual channel, and payload.

**Never open overly broad patterns** like `*` on a Redis shared by multiple services: it can flood the subscriber with massive traffic and leak metadata across apps. Pair channel namespaces with strict ACLs.

## 4. Delivery semantics: why design for missed messages?

Redis Pub/Sub has **at-most-once** semantics for emitted messages: notifications are never automatically re-emitted once missed by a client. Pub/Sub channels have no per-subscriber backlogs, delivery counters, pending lists, or `XACK`.

Scenarios causing missed messages:

- Subscriber starts **after** the message was published.
- Subscriber briefly loses network or is reconnecting right as the writer publishes.
- Subscriber processes slowly, falls behind, or is severed by buffer limits / server policy.
- API instance restarts, deploys, or gets killed.
- Redis failover/reconfiguration interrupts connections.
- Subscriber software receives the message yet crashes before invalidating.
- Callback thread doesn't block, but the local worker queue overflows and drops messages.

```mermaid
sequenceDiagram
    participant W as Writer
    participant R as Redis Pub/Sub
    participant B as API B
    W->>R: PUBLISH invalidate user:42 v18
    R-->>B: message v18
    B->>B: invalidate cache
    B-xR: disconnect
    W->>R: PUBLISH invalidate user:42 v19
    Note over R,B: B misses v19; Redis keeps no backlog
    B->>R: reconnect + SUBSCRIBE
    Note over B: Must resync/TTL fallback, not just wait for new messages
```

### 4.1. Naming the guarantees accurately

- **Pub/Sub delivers promptly while subscribed:** helpful for low-latency real-time hints.
- **No business ACK:** senders don't know if subscribers invalidated successfully.
- **No replay:** reconnecting subscribers won't receive past messages automatically.
- **No exactly-once:** if applications republish, notifications can execute multiple times.
- **Relative ordering:** messages on the same publish path/server may appear in service order, yet never infer **global order across multiple channels, writers, shards, and reconnects**.

For cache invalidation, **processing the same notification twice** is usually benign if invalidation is idempotent. **Missing a notification**, however, lets stale data linger; hence TTLs, versions, and resyncs are essential.

## 5. Choosing a notification pattern: invalidate, refresh, or push full data?

Three common payload styles:

### 5.1. Invalidation: signaling cache is no longer trustworthy

```json
{
  "type": "user.changed",
  "action": "invalidate",
  "entity": "user",
  "id": "42",
  "version": 18
}
```

Upon receipt, subscribers **evict or mark stale** `user:42:profile` in local cache. The next read loads the fresh copy from the source.

Pros:

- Small payload; avoids broadcasting entire profiles.
- Keeps sensitive user data off Pub/Sub channels.
- `invalidate(key)` is easily made idempotent.
- Subscribers decide when to fetch, avoiding wasted fetches for unread entries.

Cons: subsequent requests incur cache misses, or many instances fetching at once can cause a thundering herd on the source. Mitigate with single-flight/coalescing, concurrency caps, and sensible TTLs.

### 5.2. Refresh hint: proactively fetching fresh data

```json
{
  "type": "config.changed",
  "action": "refresh",
  "entity": "feature-config",
  "id": "checkout",
  "version": 31
}
```

Subscribers receive the message and schedule a **background fetch** on a dedicated queue. Suits hot caches that must stay warm or configs needing rapid propagation.

Cons: if 1,000 instances simultaneously refetch a large key, one publish triggers a **refresh storm**. Use debouncing, random jitter, concurrent-fetch caps, or tiered caching.

### 5.3. Pushing full data

```json
{
  "type": "config.changed",
  "action": "replace",
  "entity": "feature-config",
  "id": "checkout",
  "version": 31,
  "value": { "enabled": true, "rolloutPercent": 25 }
}
```

Saves a read-back round trip when payloads are small, non-sensitive to all subscribers, and don't need source revalidation. Risks:

- Large payloads multiplied by subscriber count consume heavy bandwidth.
- Delayed arrivals can overwrite newer versions.
- Sensitive fields broadcast to every connection.
- Every client must remain compatible with payload schema versions.
- Missed messages still require a separate resync path.

**Recommendation for most app caches:** start with **invalidation carrying entity ID + version**; push full payloads only with clear performance/consistency justification and strict access control.

## 6. Designing channels, payloads, and versions

### 6.1. Channel conventions

A clear convention:

```text
app:cache:invalidate
app:cache:refresh
app:config:changed
app:inventory:changed
```

**Channels are not Redis keys.** `PUBLISH app:cache:invalidate ...` creates no String/Hash key `app:cache:invalidate`, and `DEL app:cache:invalidate` deletes no Pub/Sub history because none exists.

Split channels by domain to limit fan-out. Avoid spawning per-secret or per-browser-socket channels without clear necessity and authorization controls.

### 6.2. Versioned envelope

Standardized example:

```json
{
  "schemaVersion": 1,
  "eventId": "profile-42-v18",
  "type": "user.changed",
  "entity": "user",
  "id": "42",
  "version": 18,
  "action": "invalidate",
  "publishedAt": "2026-11-29T01:30:00Z"
}
```

Each field serves a distinct purpose:

| Field | Meaning | Note |
| --- | --- | --- |
| `schemaVersion` | Event envelope format version | Distinct from the data record's version |
| `eventId` | Notification ID | Aids logging/dedup; creates no Pub/Sub replay |
| `type` | Business change type | Avoid packing sensitive details into `type` |
| `entity` / `id` | Record to invalidate | Validate to prevent evicting wrong namespaces |
| `version` | Update order **for this entity** | Must be assigned/incremented at source, not from local clocks |
| `action` | Invalidate, refresh, or replace | Subscribers must define behavior for each action |
| `publishedAt` | Emission timestamp for metrics | Clocks alone cannot determine which data is newer |

A **per-entity monotonically increasing version** or source-managed sequence keeps stale events from overwriting newer data. `publishedAt` helps measure lag, yet **is not** a reliable version key: host clocks drift and publish time does not reflect commit order.

### 6.3. Never make messages the primary data source

An `invalidate` event must correspond to a **re-readable data source**: database, Redis key, or versioned API. If subscribers know "data changed" yet have nowhere to fetch the latest state, Pub/Sub won't supply it.

Ask before deploying: "If a subscriber loses network for 30 minutes and returns, where does it get the exact current state?" Without an answer, recovery is incomplete.

## 7. Update flows and write → publish ordering

A simple approach when **Redis also holds the latest data**:

```text
1. Write user:42:profile version=18 to Redis.
2. PUBLISH app:cache:invalidate (user,42,18).
3. Subscribers evict JVM cache and reload on demand.
```

**Never announce "updated" before the new data is actually readable.** Publishing before writing causes subscribers to refetch while the source still holds the old version.

### 7.1. Two separate commands are not a transaction

Example with two independent commands:

```bash
redis-cli HSET demo:notify:user:42 name 'Linh Nguyen' version 18
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":18,"action":"invalidate"}'
```

There is a gap between `HSET` and `PUBLISH`; the process could crash after writing and before publishing. Other subscribers' caches then converge only via TTLs, resyncs, or fallback paths.

### 7.2. When data and publish share Redis, MULTI/EXEC can group them

In **the same interactive `redis-cli` session**:

```redis
MULTI
HSET demo:notify:user:42 name "Linh Nguyen" version 19
PUBLISH app:cache:invalidate {"entity":"user","id":"42","version":19,"action":"invalidate"}
EXEC
```

Redis queues both commands and executes them sequentially on `EXEC` without interleaving other clients' commands. Because `PUBLISH` follows `HSET`, subscribers reacting to the message can read updated data from the appropriate primary.

However:

- `MULTI/EXEC` **does not roll back prior commands** if a later command errors at runtime.
- If the client loses the `EXEC` reply, it cannot know automatically whether the transaction ran.
- Redis Pub/Sub still **does not replay** messages to absent subscribers.
- `version 19` in the lab is hardcoded; multi-writer systems need atomic increments or compare-and-set.
- If subscribers read from a **replica**, asynchronous replication may serve stale data even after the primary updated.

**Transactions organize co-located Redis operations**; they do not turn Redis Pub/Sub into a durable queue.

### 7.3. When the primary source is an external database

Suppose PostgreSQL commits a change and Java calls Redis `PUBLISH`. No Redis transaction can atomically bind **PostgreSQL COMMIT + Redis PUBLISH**.

For latency-saving cache hints, missing an occasional publish is acceptable via TTL/resync fallbacks. If **every committed change must emit an event**, consider a **transactional outbox**:

```text
Database transaction:
  UPDATE user version=18
  INSERT outbox(eventId, entityId, version, type)
COMMIT

Outbox relay (retryable):
  read outbox -> write event to durable stream/broker
  mark transferred (idempotent)

Consumers:
  read stream/broker -> apply idempotently -> ACK
  optionally also PUBLISH invalidate as a fast path
```

Outboxes close the "DB committed but event never recorded" gap. Because relays themselves can redeliver, consumers still need idempotency. **Calling only `PUBLISH` from an outbox** without a durable consumer channel still cannot guarantee every subscriber receives it.

## 8. Correct cache invalidation: incoming events must not overwrite newer entries

A minimal rule when caches store both values and versions:

```text
Local cache currently holds user:42, version=18.

Receive invalidate version=19:
  if cached.version < 19:
      evict / mark stale user:42
  else:
      ignore since cache is already at least as new
```

Pseudocode example:

```text
onInvalidation(event):
    validate(event.schemaVersion, event.entity, event.id)
    key = localKeyFor(event.entity, event.id)
    latestNotifiedVersion[key] =
        max(latestNotifiedVersion[key], event.version)

    cached = localCache.get(key)
    if cached != null && cached.version < event.version:
        localCache.invalidate(key)
```

Never take event payloads from untrusted clients and use them directly as arbitrary keys or privileged actions. Parse, bound payload sizes, and validate schemas strictly.

### 8.1. Old notifications arriving after newer ones

Suppose a cache holds version 21, and a delayed version 20 message arrives:

- With **invalidation**, evicting v21 cache is wasteful work; correctness holds, performance dips.
- With **push replacement**, overwriting v21 with v20 data is **wrong**.

Therefore, push replacements must perform conditional updates:

```text
if event.version > cached.version:
    replace(event.value, event.version)
else:
    ignore
```

This guards against out-of-order stale messages. It does not detect missed messages on its own; resyncs and authoritative versions remain essential.

### 8.2. Versions must bind to data commits, not just messages

If writers A and B update the same entity concurrently, an external event counter might avoid duplicates yet still misrepresent actual commit order. Versions must be issued/enforced on the consistent write path—such as DB optimistic locking or conditional Redis updates.

Never rely on publisher machine timestamps expecting the largest timestamp to always represent the latest data.

## 9. Race condition: invalidation while a request is loading data

This bug easily slips past simple tests:

```mermaid
sequenceDiagram
    participant Q as Request
    participant C as Local Cache
    participant D as Data Source
    participant S as Subscriber
    Q->>C: cache miss, start loading user:42
    Q->>D: GET profile (reads v17)
    Note over Q,D: Slow load of v17
    S->>C: invalidate user:42 v18
    C->>C: remove entry (if present)
    D-->>Q: returns v17
    Q->>C: put v17 after invalidate
    Note over C: Cache reverts to stale data without a guard
```

The subscriber invalidated properly, yet the slower in-flight request **populated the stale version** afterward. Calling `cache.invalidate(key)` alone in the callback **is not enough**.

### 9.1. Guarding with generations/epochs

One design:

1. Each local key tracks a `generation` or `invalidationEpoch`.
2. Before loading from the source, the request captures the current generation.
3. On invalidation, increment the generation and record the minimum acceptable version.
4. When the load returns, populate the cache only if the **generation has not changed** and the fetched data version meets the minimum.
5. If generation changed, discard the stale cache fill or re-read per policy.

```text
load(key):
    capturedGeneration = generation[key]
    data = source.read(key)

    if generation[key] != capturedGeneration:
        discard cache fill
        return retryOrReadLatest()

    if data.version < minAcceptableVersion[key]:
        discard cache fill
        return retryOrReadLatest()

    localCache.put(key, data)
    return data
```

This is **pseudocode**, not a real atomic `ConcurrentHashMap` operation. Checking and populating the cache must be coordinated so a subscriber cannot invalidate **between check and put** and still allow a stale write. Use per-key locks, conditional compute operations, or immutable version metadata inside the cache structure.

### 9.2. Preventing refresh storms

If 500 instances receive event v18 and immediately reload the profile, the source suffers a traffic spike. Options:

- **Lazy invalidation**, reloading only on actual incoming reads.
- **Single-flight**: concurrent requests for the same key share one source fetch.
- **Debouncing** rapid consecutive events per entity within a short window.
- **Small jitter** on proactive refreshes.
- **Bounding in-flight fetches** and applying backpressure.
- Reading from an intermediate Redis data cache rather than hitting the DB directly when appropriate.

Never add multi-minute jitter that keeps known-wrong data around for security-critical operations (like access control). For sensitive data, query a stronger-consistency source.

## 10. Reconnect, resubscribe, and resynchronization

**Key rule:** reconnecting only restores **the channel for future messages**; it never backfills messages emitted while offline.

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Subscribed: Connect + subscribe OK
    Subscribed --> Suspect: Disconnect, callback error, or queue overflow
    Suspect --> Reconnecting: Backoff
    Reconnecting --> Resyncing: Re-subscribe
    Resyncing --> Subscribed: Verify / reload data
    Reconnecting --> Reconnecting: Bounded retries with jitter
```

### 10.1. What should happen after reconnect?

At least three strategies exist:

**A. Clear the entire local cache and reload on demand**

- Simple; guarantees no pre-outage entries stay trusted.
- Can cause post-reconnect miss bursts; pair with lazy reloads / single-flight.

**B. Compare versions and fetch only changed records**

- Source exposes entities whose versions exceed the last known sync checkpoint.
- Requires reliable query APIs; Pub/Sub will not tell you what changed offline.

**C. Replay from a durable log**

- Use Redis Streams, a database change log, or an offset-based outbox/broker.
- Recover missed changes, then resume real-time notifications.

Choose based on cache size and stale-data severity. For a few thousand keys, **clear-on-reconnect** is straightforward. For millions of keys, use version reconciliation or tiered caches.

### 10.2. Order of resubscribe and full resync

A sound sequence:

1. Mark the cache **suspect/stale** immediately on disconnect or queue overflow.
2. Re-establish the Pub/Sub connection and **confirm subscription ACKs**.
3. Run full resync or local invalidation; any messages arriving during this step must be buffered/applied with proper version checks.
4. Mark `HEALTHY` only once reads are guaranteed not to serve unverified stale entries.
5. Keep monitoring disconnects/overflows and repeat whenever needed.

Avoid "resync first, then subscribe" without reconciliation, as updates occurring in between would be missed. Likewise, never clear cache once while **ignoring messages arriving mid-fetch**; versions/generations must still apply.

### 10.3. TTL fallback and periodic reconciliation

If an invalidation is missed, a finite local cache TTL eventually expires the entry; this sets an **approximate upper bound on staleness assuming proper refreshes**, not an instant SLA provided by Pub/Sub.

Combine:

- Finite local cache TTLs.
- TTL jitter so keys don't all expire simultaneously.
- Periodic refreshes/version checks for critical keys.
- Alerts when subscribers disconnect or resync stalls.
- Read-through from source when cache versions are uncertain.

**Never set infinite/extremely long local TTLs** for permissions, balances, or strict state if best-effort Pub/Sub is the sole refresh path.

## 11. Distinguishing application Pub/Sub from keyspace notifications

Redis has two easily confused concepts:

- **Application Pub/Sub:** the app explicitly `PUBLISH`es payloads matching its own contract.
- **Keyspace notifications:** Redis emits alerts about **key events**, such as expirations or deletions, when configured.

Keyspace notifications also run over Pub/Sub, offering **no replay or durable delivery guarantees**.

### 11.1. Enabling key-expiration notifications in lab Redis

Only run when you hold admin rights on an isolated lab environment:

```bash
redis-cli CONFIG GET notify-keyspace-events
redis-cli CONFIG SET notify-keyspace-events Ex
```

In `Ex`:

- `E`: enables **keyevent channels**, e.g., `__keyevent@0__:expired`.
- `x`: selects **expired** events.

Open Terminal A:

```bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
```

In Terminal B:

```bash
redis-cli SET demo:notify:expire-example value EX 3
```

When Redis processes the key's expiration, the subscriber can receive a payload holding `demo:notify:expire-example`. Arrival time **does not necessarily match the exact instant TTL hits 0**, because Redis expiration is not a millisecond-exact event scheduler.

### 11.2. Critical caveats

- `notify-keyspace-events` adds overhead; **do not enable all event types** needlessly.
- Keyevent/keyspace notifications are **best effort**. Offline clients miss them.
- `expired` events omit the expired key's value.
- `DEL` differs from `expired`; capturing deletions requires enabling generic delete flags.
- The database number in the channel (e.g., `@0`) must match the active DB; Redis Cluster restricts databases per Cluster rules.
- Never use keyspace notifications as a **guaranteed on-time job scheduler** or complete audit log.
- `CONFIG SET` may be disabled by managed Redis/ACLs; apps should not alter production config on startup.

When the goal is simply invalidating caches right after application commits, **versioned application events** express business semantics much more clearly than raw keyspace events.

## 12. CLIENT TRACKING: server-assisted client-side caching

Since Redis 6.0, Redis supports **server-assisted client-side caching** via `CLIENT TRACKING`. It addresses a similar cache invalidation problem, yet differs from application Pub/Sub:

- Redis tracks or infers which keys a client may be caching.
- When a key changes, Redis sends an **invalidation message** per tracking configuration.
- The application/driver manages local cache entries and handles invalidations.
- Services do not need to manually `PUBLISH` on every write **when tracking fits**.
- It **does not** eliminate application consistency requirements, reconnects, TTLs, or invalidating data originating outside Redis.

### 12.1. Tracking keys read by the client

Use a **dedicated String key** so `GET` and `SET` operate on a consistent type. Prepare in Terminal C:

```bash
redis-cli SET demo:notify:tracking:profile:42 '{"name":"Old"}'
```

Open **Terminal A** with a RESP3 client supporting invalidation push frames, enable tracking, and read the key:

```redis
CLIENT TRACKING ON
GET demo:notify:tracking:profile:42
```

**Terminal B** modifies that same String key:

```bash
redis-cli SET demo:notify:tracking:profile:42 '{"name":"New"}'
```

Connection A receives an invalidation for the read key as supported by client/RESP. To observe the flow cleanly, **enable tracking before `GET` and run `SET` only after `GET` completes**. With `redis-cli`, enable RESP3 via `redis-cli -3` where supported, and drivers must handle push frames rather than assuming one reply per request.

### 12.2. Operational modes

| Option | Goal | Trade-off |
| --- | --- | --- |
| `CLIENT TRACKING ON` | Track keys accessed by client | Server maintains per-client tracking metadata |
| `BCAST` | Broadcast invalidations by prefix rather than tracking exact keys read | More invalidations; less server per-key state |
| `PREFIX` | Restrict namespaces in broadcast mode | Requires designing prefixes to avoid unwanted overlaps |
| `OPTIN` | Track only commands explicitly flagged by client | Needs client API coordination (`CLIENT CACHING YES`) |
| `OPTOUT` | Track by default except excluded commands | Can over-track if left unchecked |
| `NOLOOP` | Suppress invalidations caused by the client's own writes | Client must update/evict local cache on its own writes |
| `REDIRECT` | Redirect invalidations to a separate connection, helpful for RESP2 | More complex receiver and reconnect management |

**Distinction:** `CLIENT TRACKING` is a Redis-managed invalidation feature, **not** "subscribers to `app:cache:invalidate` automatically receiving every Hash/String mutation".

### 12.3. When to use tracking vs. application Pub/Sub?

Prefer evaluating tracking when:

- Cached values correspond directly to real Redis keys and you only need to know which keys changed.
- Drivers support RESP/Push or compatible invalidation handling.
- Local cache size and access patterns suit tracking modes.
- You do not need domain payloads like `order.status.changed` or `entityVersion` from external DBs.

Prefer application Pub/Sub when:

- Events carry domain meaning (permission updates, config rollouts).
- One DB change invalidates multiple derived cache keys by business rules.
- Subscribers are services executing lightweight droppable actions, not just caches.

Whenever **events cannot be missed**, both best-effort tracking and best-effort Pub/Sub need supplemental recovery or replacement by a durable log.

## 13. Redis Streams and outbox: when missed notifications are unacceptable

"Config changed, re-read when convenient" tolerates Pub/Sub + TTLs. However, "every payment must reconcile", "every order must reach the warehouse", or "every mutation must be audited" cannot rely solely on Pub/Sub.

### 13.1. Pub/Sub vs. Streams

| Property | Redis Pub/Sub | Redis Streams |
| --- | --- | --- |
| Store messages for re-reading | No | Yes, per Stream retention and lifecycle |
| Offline consumer gets past events | Not automatically | Can read by ID/offset while data remains |
| Consumer-group ACK | No | Yes via `XACK` |
| Pending Entries List | No | Yes with consumer groups |
| Broadcast one message to all current listeners | Suitable | Multiple consumer groups/readers read independently |
| Worker task distribution | Not a durable work queue | Consumer groups distribute tasks |
| At-most-once like Pub/Sub | Yes | Apps can build at-least-once; not auto exactly-once |
| Crash recovery | Only outside Pub/Sub | Offset/PEL/retries while retention holds |
| Suitable for | Fast invalidation, lightweight hints | Work needing replay/ACK/stronger durability |

Redis Streams still require persistence config, retention sizing, idempotency, and consumer-group monitoring. A Stream trimmed too aggressively can still drop payloads before workers process them.

### 13.2. Hybrid architecture: durable log + real-time Pub/Sub

```mermaid
flowchart LR
    DB["Database + outbox"] --> Relay["Outbox relay"]
    Relay --> Stream["Redis Stream / durable broker"]
    Relay --> Pub["Redis Pub/Sub: hint"]
    Pub --> Cache["API local cache<br/>fast invalidation"]
    Stream --> Worker["Consumer with ACK + replay"]
    Worker --> DB
    Cache -->|"Miss / resync"| DB
```

- Pub/Sub is the **fast path** for online clients to drop caches quickly.
- Stream/broker is the **recoverable path** for mandatory tasks.
- Outbox preserves atomicity between database commits and emitted events.
- Consumers need idempotency since replays/claims can re-deliver events.
- Never emit from a stream lacking version checks when data accuracy is critical.

### 13.3. Example creating durable notifications in a Stream

```bash
redis-cli XADD demo:notify:changes '*' \
  entity user id 42 version 20 action invalidate
redis-cli XRANGE demo:notify:changes - +
```

Stream entries carry IDs and remain readable until deleted/trimmed. However, **`XADD` does not automatically publish into Pub/Sub channels**; for a fast path, the application or relay must also publish and manage partial-failure modes between the two calls.

## 14. Redis Cluster: global and sharded Pub/Sub

Redis Cluster supports two distribution modes:

### 14.1. Global Pub/Sub with `PUBLISH`/`SUBSCRIBE`

Global Pub/Sub lets messages published on one node reach matching subscribers on other nodes via Cluster propagation. Depending on topology and node counts, cluster-wide broadcasting adds inter-node traffic.

Never assume cost equals a single send in every system, especially with high channel/message volumes and large subscriber counts.

### 14.2. Sharded Pub/Sub from Redis 7.0

Redis 7.0 adds **sharded Pub/Sub** with:

- `SSUBSCRIBE shard-channel [shard-channel ...]`
- `SPUBLISH shard-channel message`
- `SUNSUBSCRIBE` and related shard-subscription inspection commands.

Shard channels map to hash slots, scoping distribution to the slot-owning shard (and related nodes) instead of broadcasting cluster-wide. Lab illustration on Redis Cluster:

**Terminal A (cluster-aware):**

```bash
redis-cli -c -p 7000 SSUBSCRIBE 'notify:{tenant42}:invalidate'
```

**Terminal B:**

```bash
redis-cli -c -p 7000 SPUBLISH 'notify:{tenant42}:invalidate' '{"id":"user:42","version":21}'
```

Lab notes:

- `7000` is an **illustrative** port; real nodes and slots depend on your Cluster.
- Clients/libraries must support sharded Pub/Sub commands, slot routing, and reconnects.
- `SPUBLISH` is not an automatic drop-in alias for `PUBLISH`; ordinary `SUBSCRIBE` listeners do not match `SSUBSCRIBE` listeners.
- Sharded Pub/Sub limits fan-out scope; it **does not make notifications durable or replayable**.
- Hash tags determine slots and distribution; never collapse all tenants under `{global}`, which creates a hot shard.

### 14.3. Versioning, ordering, and reconnects in Cluster

Across multiple shards/connections, Pub/Sub guarantees no cross-entity global ordering. Designing **per-entity versions** and source recovery matters far more than relying on arrival order across connections.

When using sharded Pub/Sub in multi-tenant setups, monitor shard balance, hot channels, topology changes, and client re-subscription after failovers.

## 15. Java Lettuce: dedicated subscriber and lightweight callbacks

This example uses **Lettuce** on standalone Redis with Java 17. A Pub/Sub connection handles subscriptions; a normal connection handles publishing and data reads/writes. Inside callbacks, messages are merely queued into a bounded queue—never running slow database or blocking Redis calls on the client's event thread.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RedisInvalidationDemo {
    private static final String CHANNEL = "app:cache:invalidate";

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisPubSubConnection<String, String> subscriber =
                     client.connectPubSub();
             StatefulRedisConnection<String, String> writer =
                     client.connect()) {

            BlockingQueue<String> inbox = new ArrayBlockingQueue<>(128);
            AtomicBoolean resyncRequired = new AtomicBoolean(false);

            subscriber.addListener(new RedisPubSubAdapter<String, String>() {
                @Override
                public void message(String channel, String message) {
                    if (CHANNEL.equals(channel) && !inbox.offer(message)) {
                        // Never drop silently when local queue overflows.
                        resyncRequired.set(true);
                    }
                }
            });

            // Subscribe before test publish.
            subscriber.sync().subscribe(CHANNEL);

            writer.sync().hset("demo:notify:user:42", "name", "Linh");
            writer.sync().publish(
                    CHANNEL,
                    "{\"entity\":\"user\",\"id\":\"42\","
                    + "\"version\":1,\"action\":\"invalidate\"}"
            );

            String event = inbox.poll(3, TimeUnit.SECONDS);

            if (resyncRequired.get()) {
                System.out.println("Local queue overflow; resync required");
            } else if (event == null) {
                System.out.println("No event observed; check connection");
            } else {
                // Demo prints only. Production must parse JSON, validate version,
                // and invalidate or schedule cache refresh.
                System.out.println("Invalidation event: " + event);
            }

            subscriber.sync().unsubscribe(CHANNEL);
        } finally {
            client.shutdown();
        }
    }
}
```

**Intentional limitations of this example:**

- `hset` and `publish` are **two separate commands**, hence non-atomic. If source data also lives in Redis and you need a grouped update + publish boundary, use `MULTI/EXEC` or an appropriate script/Function after validation.
- `inbox.offer` does not block the callback, yet sets `resyncRequired` if full. Real apps need metrics and a continuous consumer worker.
- This snippet receives a single message; it **is not a production subscription daemon**, lacking reconnect/resubscribe and cache versions/generations.
- A `poll` timeout does not prove Redis lost the message; check subscriber readiness, channels, ACLs, and connection state.
- Subscriber connections consume resources; manage lifecycles and channels per service rather than opening a connection per HTTP request.
- Java drivers may dispatch callbacks on I/O/event threads, so **never block callbacks** with HTTP, DB calls, or sleeps.
- Redis Cluster requires `RedisClusterClient` and compatible subscription APIs; never assume a standalone `RedisClient` handles all shards.

### 15.1. Service-layer processing instead of console logging

Pseudocode:

```text
subscriptionCallback(message):
    if queue.offer(message) == false:
        markCacheSuspect()
        incrementMetric("invalidation_dropped")
        requestResync()

workerLoop():
    while running:
        message = queue.take()
        event = parseAndValidate(message)

        if !authorizedNamespace(event):
            rejectEvent()
            continue

        if event.action == "invalidate":
            updateMinimumVersion(event.entity, event.id, event.version)
            invalidateIfOlder(event.entity, event.id, event.version)

        if event.action == "refresh":
            enqueueBoundedRefresh(event.entity, event.id, event.version)

onReconnect():
    markCacheSuspect()
    resubscribeAndConfirm()
    fullOrIncrementalResync()
    markCacheHealthy()
```

Keep cache, receiver, and resync management inside a single cohesive component rather than scattering subscribe logic across Java controllers.

## 16. From backend to browser: WebSocket, SSE, and HTTP cache

Never hand Redis connection info or ACL credentials to browsers so they can subscribe directly. Backends receive Pub/Sub events and decide which browsers are authorized to see updates for each entity.

### 16.1. Recommended flow

```text
Java backend subscribes to Redis
    -> validates type/id/version
    -> enforces tenant/user permissions
    -> sends compact WebSocket/SSE event to relevant browser sessions
    -> browser marks data stale
    -> browser calls authorized HTTP GET for fresh copy
```

Emit only a minimal event:

```json
{
  "type": "profile.updated",
  "id": "42",
  "version": 18
}
```

Avoid pushing full sensitive profiles over broad broadcasts. Because browsers can disconnect while offline, WebSocket/SSE clients **also need reload triggers** on reconnect, tab open, or window focus.

### 16.2. HTTP caches and client state

Even after a browser receives an event and calls `GET`, CDNs or browser HTTP caches may return stale responses if TTLs, ETags, or cache keys are misconfigured. Use:

- ETags or explicit versions controlled by the HTTP API.
- `Cache-Control` headers suited to data sensitivity.
- Conditional requests / validation when using HTTP caching.
- UI logic that never lets a slower older response overwrite a newer one.
- Refetches after reconnect or visibility changes when fresh state matters.

Pub/Sub is an architectural signal; **it does not automatically flush HTTP, CDN, or React/Vue query caches**.

## 17. Authorization, tenant isolation, and notification security

Pub/Sub can leak enough metadata to infer user behavior. In multi-tenant apps, unrelated subscribers should not receive events for every tenant.

Design controls:

1. Split channels by domain or tenant when appropriate and restrict subscribers.
2. Enforce Redis ACLs with command and **channel pattern** permissions per Redis version.
3. Never include access tokens, cookies, card details, or full personal profiles in messages.
4. Validate `schemaVersion`, `entity`, `id`, `version`, and payload byte sizes.
5. Never construct key/channel names directly from unvalidated user input.
6. Backends pushing to browsers must check authorization both at **push time** and on **HTTP refetch**.
7. Log event ID/type/version rather than raw sensitive payloads.
8. When auditing is required, log to a durable system; Pub/Sub never replaces an audit trail.

For example, `app:tenant42:invalidate` narrows delivery scope, yet **channel names do not enforce authorization**. ACLs and application checks must still control who publishes and reads.

## 18. Performance: fan-out, payloads, and subscriber bottlenecks

If a publisher sends 100 messages/s, 2 KB each, to 500 matching subscribers:

\[
100 \times 2{,}000 \times 500
= 100{,}000{,}000\ \text{byte/s}
\]

That equals roughly **100 MB/s of payload delivered to subscribers** in a simplified model, excluding protocol overhead, Cluster routing, TLS, and node distribution. Small messages quickly become heavy network traffic under high fan-out.

### 18.1. Common sources of load

| Source | Impact | Mitigation |
| --- | --- | --- |
| Payloads containing full large documents | Network/buffer growth multiplied by subscribers | Publish ID + version or slim projections |
| Each update publishing to many duplicate channels | Redundant invalidations | Coalesce by entity/version |
| Very broad wildcard subscriptions | Subscribers process unneeded events | Specific namespaces, ACLs, patterns |
| Subscribers running DB calls in callbacks | Blocks I/O threads, slows reads | Bounded queue + async workers |
| Unbounded local queues | JVM heap growth, OOM | Cap capacity and apply backpressure/resync |
| 1,000 clients refreshing one key at once | Thundering herd on Redis/DB | Lazy invalidation, single-flight, jitter |
| Hot channel on Cluster | Concentrated network/CPU | Sharded Pub/Sub where appropriate |
| Synchronized client reconnects | Subscribe burst + reload spike | Backoff jitter and staggered resyncs |
| Very long local cache TTLs | Missed messages cause prolonged staleness | Shorter TTLs + reconciliation / strong-read paths |

Never trade a stale-data bug for an overly aggressive refresh loop that overwhelms Redis or the database.

### 18.2. Prefer invalidation before eager refresh

If an entity is rarely read, **invalidate and lazy-reload** saves substantial work. If tiny config entries are read by every request, **bounded eager refresh** keeps latency steady. Base your choice on:

- Write-to-read ratio.
- Object size.
- Subscriber count.
- Maximum staleness budget.
- Source datastore capacity.
- Miss rate following invalidations.

## 19. Monitoring and diagnosing notifications

Measuring only `PUBLISH` counts is not enough.

### 19.1. Inspection commands on lab Redis

```bash
redis-cli PUBSUB CHANNELS 'app:cache:*'
redis-cli PUBSUB NUMSUB app:cache:invalidate
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
```

Meanings:

- `PUBSUB CHANNELS` lists channels with active subscriptions within scope, **not past messages**.
- `PUBSUB NUMSUB` reports subscriber count per channel within server/command scope; in Cluster, mind node-local scope and never infer end-user counts.
- `INFO clients` monitors client connections without proving caches were invalidated.
- `INFO commandstats` and `INFO stats` expose command/message counters available in your Redis version.
- `SLOWLOG` flags slow Redis commands, not full Java callback latency or browser load.

### 19.2. Java and business metrics

| Metric | Why it matters |
| --- | --- |
| Subscriber connected / subscribed | Identifies which instances can receive messages |
| Reconnect count / duration | Exposes disconnection windows |
| Messages received by type / channel | Estimates inbound load |
| Callback queue depth and dropped events | Detects local overload |
| Invalidations applied / ignored by version | Separates useful updates from stale arrivals |
| Cache hit / miss rate | Measures cache efficiency |
| Refresh success / error / timeout | Detects source fetch failures |
| Resync duration and suspect-cache time | Quantifies staleness windows |
| Version lag / stale-read sampling | Measures real-world convergence quality |
| p95/p99 request latency | Measures user-facing impact |
| Fan-out and payload size | Estimates CPU/network load |
| Browser reconnect / refetch | Spots UI convergence issues |

**Redis Pub/Sub has no per-subscriber ACK.** To confirm "all 50 API instances received and applied v18", build your own application acknowledgment protocol or use a durable system. A high `PUBLISH` return count is no substitute.

### 19.3. Checklist when caches remain stale

1. Confirm the source data actually committed with the new version.
2. Verify the writer published **after** the new data became readable.
3. Check channel names and namespaces on both publisher and subscriber.
4. Confirm subscribers were online when emitted, or ran resync after reconnecting.
5. Verify publish/subscribe ACLs and Cluster/sharded Pub/Sub routing.
6. Inspect JSON parse errors, version checks, and callback queue processing.
7. Confirm old cache entries were evicted and not repopulated by in-flight stale fetches.
8. Check browser/WebSocket/SSE or HTTP/CDN caches if stale data shows up in UI.
9. Inspect dropped events, overflows, reconnects, and resync metrics.
10. If zero-loss is required, migrate the flow to a Stream/outbox/ACK consumer.

## 20. Comprehensive lab: two subscribers and one data source

### Step 1. Open two subscribers in separate terminals

**Terminal A:**

```bash
redis-cli SUBSCRIBE app:cache:invalidate
```

**Terminal B:**

```bash
redis-cli SUBSCRIBE app:cache:invalidate
```

### Step 2. Write data and emit notification

**Terminal C:**

```bash
redis-cli HSET demo:notify:user:42 name 'Linh' version 1
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":1,"action":"invalidate"}'
```

With A and B subscribed, both receive the message. `PUBLISH` returns `2` when those two subscribers match, yet this **is not an ACK** that either updated its cache.

### Step 3. Create a new version

```bash
redis-cli HSET demo:notify:user:42 name 'Linh Nguyen' version 2
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":2,"action":"invalidate"}'
redis-cli HGETALL demo:notify:user:42
```

Expected subscriber handling logic:

```text
Receive user:42 version=2
  cache holds version=1 -> invalidate
  cache holds version=2 -> ignore
  cache holds version=3 -> ignore older event
Next read -> load fresh version from source
```

### Step 4. Simulate disconnection

1. Close Terminal B.
2. In C, write version 3 and publish.
3. Reopen B with `SUBSCRIBE`.
4. Observe B **does not automatically receive** the missed version 3 notification.
5. Per application policy, run **clear-on-reconnect or version resync**.

```bash
redis-cli HSET demo:notify:user:42 name 'Linh v3' version 3
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":3,"action":"invalidate"}'
```

### Step 5. Verify final state

```bash
redis-cli HGETALL demo:notify:user:42
redis-cli PUBSUB NUMSUB app:cache:invalidate
```

Additionally run an API request in your app to verify the local cache serves version 3 after resync. **Inspecting Redis CLI output alone never proves JVM/browser caches are accurate.**

### Step 6. Clean up lab data

```bash
redis-cli UNLINK demo:notify:user:42
```

Exit subscribers in their respective terminals. `UNLINK` removes only the **lab key**; there is no "delete Pub/Sub channel" because channels store no messages as keys. Never run `FLUSHDB` or `FLUSHALL` on shared Redis.

## 21. Exercises and answers

**Q1.** API A calls `PUBLISH` and Redis returns `3`. Can you conclude three subscriber APIs successfully refreshed their caches?

**Answer:** No. Publish return count is not a business ACK. Subscribers may have received without processing yet, failed in callbacks, or crashed right after receipt.

**Q2.** API B loses connectivity for 20 seconds and re-subscribes. Does it receive Pub/Sub messages sent during the offline window?

**Answer:** Not automatically. Redis Pub/Sub has no backlog/replay. You need resyncs, TTL fallbacks, or a durable log.

**Q3.** When merely signaling that user 42's profile changed, should you broadcast the full profile with email, birth date, and address?

**Answer:** Usually no. An `entity/id/version/action=invalidate` payload is smaller, limits data exposure, and lets subscribers refetch via authorized paths.

**Q4.** Redis Cluster has multiple nodes. Are `SPUBLISH` and `PUBLISH` completely identical?

**Answer:** No. `SPUBLISH/SSUBSCRIBE` belong to sharded Pub/Sub (Redis 7+) and use hash slots/channel shards to narrow propagation; global Pub/Sub uses `PUBLISH/SUBSCRIBE`. Neither auto-replays missed messages.

**Q5.** A subscriber receives `invalidate v18` while a request is fetching `v17`. Why isn't evicting the cache immediately enough?

**Answer:** The request may complete afterward and write `v17` back into cache. You need generation/fencing and version comparisons before populating cache.

**Q6.** Why shouldn't `publishedAt` be the primary data version?

**Answer:** Host clocks drift, publish order can differ from commit order, and replays can arrive late. Versions should tie to entity commits at the source.

**Q7.** Does `__keyevent@0__:expired` guarantee firing at the exact second TTL hits 0 and reaching every subscriber?

**Answer:** No. Redis emits events when expiration runs, and keyspace notifications remain best-effort Pub/Sub. Never treat them as guaranteed schedulers or audit logs.

**Q8.** Can `CLIENT TRACKING` replace all application Pub/Sub?

**Answer:** Not in all cases. Tracking suits invalidating cached Redis keys; application Pub/Sub carries domain events and updates from external DBs. Both still need reconnect/resync designs when correctness matters.

**Q9.** After a database commit, the process crashes before `PUBLISH`. Does Redis `MULTI/EXEC` guarantee events reach every client?

**Answer:** No. Redis transactions cannot span external DB commits, and Pub/Sub stores no events for replay. When zero event loss is required, use outbox + durable log/broker.

**Q10.** If a subscriber's local cache holds version 23 and receives an `invalidate v22` notice, should it overwrite with v22?

**Answer:** No. The cache is already newer than the event; ignore or leave it intact. For push replacements, never overwrite newer versions with older payloads.

**Q11.** A channel sends 100 messages/s, 2 KB payloads, to 500 subscribers. Why shouldn't you publish entire documents?

**Answer:** Fan-out equals about 100 MB/s of payload per the illustrative math before overhead; subscribers and networks bear heavy loads. Compact invalidations are usually far more efficient.

**Q12.** Should "every payment transaction must be processed and ACKed by a consumer" use plain Pub/Sub?

**Answer:** No. Redis Streams with consumer groups and proper retention, or a durable broker with outbox/idempotency, suits far better than at-most-once Pub/Sub.

## 22. Production design checklist

Before shipping client synchronization to production, verify:

1. **Primary source:** where does authoritative data live, and where do subscribers refetch after gaps?
2. **Semantics:** are events droppable invalidation hints or mandatory work items?
3. **Payload:** includes `entity`, `id`, `version`, `action`, `schemaVersion`, and bounded byte size?
4. **Security:** proper channels/ACLs/tenant rules, no sensitive data sent to unrelated subscribers?
5. **Ordering:** versions tied to commits and compared on late arrivals?
6. **Concurrency:** slow stale fetches cannot populate cache post-invalidation without generation checks?
7. **Write/publish:** assessed the gap between DB commit and PUBLISH? Is an outbox needed?
8. **Connections:** subscriber uses a dedicated connection with confirmed reconnect/resubscribe?
9. **Resync:** after offline gaps or queue overflows, do you clear cache, check versions, or replay a log?
10. **TTL:** do local caches have finite TTLs with jitter or read-through safeguards?
11. **Thundering herds:** implemented single-flight, debouncing, bounded refreshes, and rate limits?
12. **Keyspace events:** if enabled, configured exact event flags, DBs, and accounted for best-effort delivery?
13. **CLIENT TRACKING:** if used, does the driver handle RESP2/RESP3 invalidations and `NOLOOP`?
14. **Cluster:** selected global vs. sharded Pub/Sub properly for topology; Redis 7+ for sharded?
15. **Java:** fast callbacks, bounded queues, overflow handling, never blocking I/O threads?
16. **Browser:** HTTP/WebSocket/SSE enforce authorization and refetch on reconnect/visibility change?
17. **Observability:** metrics for reconnects, queue drops, resync durations, stale reads, and cache version lag?
18. **Tests:** simulated disconnects, 0-subscriber publishes, duplicates/out-of-order, and in-flight fetches?
19. **Durability:** if every event must arrive, used Streams/outbox/durable broker with ACK/idempotency?
20. **Operations:** rollback plan when event schemas or Redis drivers change?

## 23. Key takeaways

- **Redis Pub/Sub is a fast signaling mechanism, not a durable event history.** Offline subscribers miss messages and reconnects do not auto-replay.
- **`PUBLISH` return counts are not business processing ACKs.** Subscribers receiving messages can still fail before applying them.
- **Invalidation notifications should usually carry ID + version rather than full documents**, reducing bandwidth, sensitive-data exposure, and merge bugs.
- **Versions must tie to data commits** and be compared on delayed arrivals; timestamps cannot replace reliable versions.
- **Races between slow stale fetches and fresh invalidations** require generations/epochs or conditional checks before populating caches.
- **Reconnects require resynchronization**—TTL fallbacks, full clears, or log replays—never just re-subscribing and trusting old caches.
- **Keyspace notifications are also best effort**; `expired` events are not guaranteed-delivery timers.
- **`CLIENT TRACKING`** is Redis-assisted per-key invalidation, distinct from application-published domain events over Pub/Sub.
- **Redis Streams/consumer groups/outboxes** fit whenever work must not be dropped or requires ACKs/replay.
- **Sharded Pub/Sub in Redis 7+** narrows broadcast scope by slot without making delivery durable.
- **Java subscribers need dedicated connections and lifecycles**, non-blocking callbacks, bounded queues, and overflow handling.
- **A notification is a prompt to check/sync**, never proof every client holds fresh data.

Sound designs use Pub/Sub to accelerate client data convergence, while **long-term correctness relies on versioned data sources, resync paths, race-condition guards, and durable delivery mechanisms where business rules demand them**.

### Redis reference documentation

- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/)
- [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/)
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
