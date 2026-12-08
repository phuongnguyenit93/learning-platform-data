# Expiration Events and Emission Timing Limitations

## 1. The problem: receiving notifications when a Redis key expires

Redis allows attaching a time to live (*TTL*) to many key types: String, Hash, Set, Sorted Set, Streams, and more. For example, a temporary login session stored for 30 minutes:

~~~redis
SET lab:session:demo active EX 1800
~~~

When the duration elapses, the application may want to:

- Record that a session is no longer valid.
- Clean up auxiliary state in cache.
- Update a WebSocket UI on a **best-effort** basis.
- Warn about a resource/lease no longer held by Redis.
- Trigger an action once the deadline passes.

Redis provides **keyspace notifications**, including an `expired` event emitted over Pub/Sub when a key is deleted due to expiration. That sounds like a complete scheduler, yet that interpretation is dangerous: **Redis does not promise to emit `expired` at the exact instant TTL hits 0, and Pub/Sub does not store notifications for offline clients**.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the Redis module, focusing on when expiration events actually fire, how to configure/subscribe to channels, why notifications can arrive late or be missed, and how to design Java applications that avoid misusing notifications.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish *expiration deadline*, logical key expiration, and the `expired` event.
2. Explain Redis's **passive/lazy expiration** and **active expiration** mechanisms.
3. Configure `notify-keyspace-events` and properly subscribe to `__keyevent@N__:expired` / `__keyspace@N__:<key>`.
4. Distinguish `expire`, `expired`, `del`, and `evicted` events.
5. Understand the effects of TTL, `PTTL`, `PERSIST`, `SET`, Redis restarts/failovers, and Cluster.
6. Explain why Pub/Sub is **at-most-once/best-effort** rather than an ACK/replay queue.
7. Choose the right alternative when tighter deadlines, retries, auditing, or durable execution are required.
8. Implement a Java Lettuce subscriber example and diagnostic checklist.

## 2. Two timelines that must be separated

Suppose a key is given a 3-second TTL at `t = 0`:

~~~text
t = 0 s     SET key value EX 3
t = 1 s     key still valid
t = 3 s     expiration deadline reached per Redis clock
t = 3.2 s   an access command or active-expire cycle deletes the key
t = 3.2 s   Redis emits expired (if notifications are configured accordingly)
~~~

`3.2 s` in the example is purely **illustrative**, not a latency bound guaranteed by Redis.

Core takeaways:

- **Deadline** is the timestamp after which the key is no longer considered valid.
- **Physical key deletion** occurs when Redis detects that it is past due.
- **The `expired` notification** is tied to **Redis deleting the key due to expiration**, not hard-scheduled at the deadline.
- Afterward, Pub/Sub also incurs network latency and Java listener processing time.

Therefore:

\[
t_{\mathrm{event}}\ \text{can be greater than}\ t_{\mathrm{deadline}}.
\]

In architecture, **never turn a commonly observed delay into a guaranteed upper bound**. Events can arrive significantly late when many keys expire simultaneously, the server is busy, or no client accesses trigger passive expiration.

## 3. How does Redis store deadlines?

When setting:

~~~redis
SET lab:expire:clock value PX 2500
~~~

Redis manages an expiration time for the **key**; TTL is evaluated against the server's clock. Modern Redis stores expiration as an absolute timestamp at millisecond resolution. **Do not** assume Redis creates a dedicated thread or exact timer for **every** key.

Inspecting:

~~~redis
TTL lab:expire:clock
PTTL lab:expire:clock
~~~

| Command | Reply | Meaning |
|---|---|---|
| `TTL key` | Non-negative integer | Remaining time to live, in seconds |
| `PTTL key` | Non-negative integer | Remaining time to live, in milliseconds |
| `TTL/PTTL key` | `-1` | Key exists with **no TTL** |
| `TTL/PTTL key` | `-2` | Key **does not exist** for the operation |

`TTL` operates in seconds, so do not infer millisecond-level remaining time from it. `PTTL` is finer-grained, yet **does not mean** notification listeners will receive events with millisecond precision.

### Server time can still affect behavior

Redis deadlines tie to the system clock. Clock skew, restarts, host migrations, or failovers can affect when keys are deemed expired. For business logic requiring auditable deadlines, store an `expiresAt` field in an authoritative data store instead of relying solely on a Pub/Sub event.

## 4. Passive expiration: keys checked on access

Redis has **passive/lazy expiration**: when a command accesses a key whose TTL has elapsed, Redis detects that the key is invalid and deletes it.

Example:

~~~redis
SET lab:expire:passive alive PX 1500
~~~

After the deadline passes, a client runs:

~~~redis
GET lab:expire:passive
~~~

Redis checks expiration and normally returns **nil** instead of the expired value. That check can delete the key and emit `expired` on the node responsible for handling expiration, if notifications are enabled.

**Common confusion:** accessing a key can **trigger** event emission, but Redis does not have to wait for application access to delete keys. Redis also runs an active mechanism.

### Operational consequence

Two keys set with the same TTL at the same instant can emit `expired` at different times:

~~~text
Key A: continuously GETted -> easily detected right after deadline
Key B: untouched -> may wait for an active expiration cycle
~~~

Access frequency can influence when notifications are observed. Never rely on the `expired` event order of two keys to infer exact deadline order when precision matters.

## 5. Active expiration: Redis periodically samples and sweeps expired keys

Redis does not leave expired keys sitting in memory forever simply because no client accesses them. It runs **active expiration**, executing periodic background cycles to locate and delete keys past their TTL.

Conceptual model:

~~~mermaid
flowchart LR
    A["Key with TTL"] --> B{"Past deadline?"}
    B -->|"No"| C["Keep key"]
    B -->|"Yes"| D{"Accessed?"}
    D -->|"Yes"| E["Passive expiration"]
    D -->|"No"| F["Active expiration detects"]
    E --> G["Delete key"]
    F --> G
    G --> H["Emit expired if notifications enabled"]
~~~

This diagram illustrates the **two detection paths**, not a rigid internal Redis execution sequence.

Redis caps the CPU budget spent on active expiration so the server does not spend all its time scanning TTLs. With many keys expiring simultaneously or under heavy load, some keys may be deleted **after their deadline**.

### Active expiration is not an exact-time appointment

Never assume Redis schedules an independent 1-ms-accurate job for every TTL. Even `PX 1000` only sets a millisecond expiration threshold; it does not guarantee a Java callback receives `expired` exactly 1,000 ms after `SET` completes.

## 6. When is the expired event actually generated?

Design rule:

> The `expired` event is generated when Redis **deletes the key because it expired**, not at the theoretical instant the TTL reaches 0.

This leads to several outcomes:

1. A key has a 2-second TTL, yet the listener receives the event after more than 2 seconds.
2. Two keys with identical TTLs do not emit events simultaneously.
3. An unaccessed key may be caught by active expiration later than a frequently read key.
4. If the listener disconnects, events emitted meanwhile **are not saved by Pub/Sub** for backfill.
5. If deleted before the deadline via `DEL`, that is an ordinary deletion, not a key `expired` event.

In application code, separate:

~~~text
business deadline  -> authoritative data source
Redis key TTL      -> invalidation / cleanup mechanism
expired event      -> best-effort signal that Redis removed a key
~~~

**Do not invert this dependency** by treating the key-cleanup event as the sole proof that a business deadline arrived.

## 7. What are keyspace notifications?

Redis can emit Pub/Sub events when keys are modified, deleted, expired, or evicted due to memory policies. This feature is collectively called **keyspace notifications**.

There are two channel families:

**Keyspace notifications** focus on the key name:

~~~text
__keyspace@<db>__:<key>
~~~

The payload is the **event name**, e.g., `expired`.

**Keyevent notifications** focus on the event name:

~~~text
__keyevent@<db>__:<event>
~~~

The payload is the **key name**, e.g., `lab:expire:sample`.

| Type | Example channel | Example payload |
|---|---|---|
| Keyspace | `__keyspace@0__:lab:expire:sample` | `expired` |
| Keyevent | `__keyevent@0__:expired` | `lab:expire:sample` |

The `0` is the logical database index, **not a shard number**. In Redis Cluster, normally only database 0 exists; yet that does not mean all Cluster nodes push all events into one unified shared channel.

### When to use which?

- To receive **all expired keys** in a DB: listen to `__keyevent@0__:expired`.
- To observe **all changes to a specific key/prefix**: listen to `__keyspace@0__:prefix*` with suitable flags.
- To filter by prefix on **keyevent**: inspect the message payload in application code, because the channel carries only the event name.

## 8. Configuring notify-keyspace-events

By default, Redis typically **disables keyspace notifications** to avoid unnecessary overhead. Check on lab Redis:

~~~redis
CONFIG GET notify-keyspace-events
~~~

Example empty reply:

~~~text
notify-keyspace-events
""
~~~

Configuration uses a string of flag characters:

| Flag | Meaning |
|---|---|
| `K` | Emit **keyspace** channels |
| `E` | Emit **keyevent** channels |
| `x` | Enable **expired** events |
| `e` | Enable **evicted** events |
| `g` | Enable generic key commands, e.g., expire/del per classification |
| `$` | String events |
| `h` | Hash events |
| `l` | List events |
| `s` | Set events |
| `z` | Sorted Set events |
| `A` | Alias for common event groups per version; **does not** replace `K`/`E` |

To listen specifically for `expired` events via keyevent:

~~~redis
CONFIG SET notify-keyspace-events Ex
~~~

To listen to both channel families for expired:

~~~redis
CONFIG SET notify-keyspace-events KEx
~~~

Character order generally does not matter; **at least one of `K` or `E`** must accompany desired event flags. Enabling `x` without `K`/`E` results in no notifications being emitted.

### Do not alter production configs arbitrarily

`CONFIG SET notify-keyspace-events Ex` **replaces the current setting**; if another service relies on other event flags, setting `Ex` drops the notifications it depends on. On production or managed Redis, follow change-management processes, ACLs, load evaluation, and preserve existing required flags.

Some managed Redis services restrict `CONFIG GET/SET`; use the provider's parameter console or deployment configuration instead.

## 9. Two-terminal lab: SUBSCRIBing to the expired channel

On a **test Redis** where config changes are permitted:

**Terminal A – enable notifications first:**

~~~redis
CONFIG SET notify-keyspace-events Ex
~~~

**Terminal A or B – open a separate Redis CLI and subscribe:**

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Keep this listener terminal open. In **another terminal** connected to **the same Redis node and database**, create a key with a TTL:

~~~redis
SET lab:expire:demo hello EX 3
TTL lab:expire:demo
~~~

After the deadline, when Redis deletes the key for expiration, the subscriber can receive:

~~~text
channel: __keyevent@0__:expired
message: lab:expire:demo
~~~

**Right expectation:** `lab:expire:demo` should appear, without demanding it arrive **exactly** 3.000 seconds after `SET`. If nothing arrives, verify config, node/DB, subscription timing, active TTL, and the Pub/Sub connection.

### Why must you subscribe first?

Redis Pub/Sub **does not replay** old events. If a key expired and Redis emitted the message before the listener connected, the new listener will not receive that event.

### A Pub/Sub connection differs from a GET/SET connection

In RESP2 subscribed mode, clients are restricted to subscription-related commands and cannot run normal `GET`/`SET` commands. Use a **dedicated connection** for the listener and a separate connection for producers. RESP3 relaxes some rules, yet mixing them in basic examples is discouraged.

## 10. Watching keyspace instead of keyevent

To listen to events for keys prefixed with `lab:expire:`, enable keyspace flags:

~~~redis
CONFIG SET notify-keyspace-events Kx
~~~

Then:

~~~redis
PSUBSCRIBE __keyspace@0__:lab:expire:*
~~~

When `lab:expire:demo` expires and Redis deletes it, the message looks like:

~~~text
pattern: __keyspace@0__:lab:expire:*
channel: __keyspace@0__:lab:expire:demo
message: expired
~~~

Compared with keyevent:

~~~text
keyevent:
  channel = __keyevent@0__:expired
  message = lab:expire:demo

keyspace:
  channel = __keyspace@0__:lab:expire:demo
  message = expired
~~~

These are two representations of the **same event type**, not two independent expirations. If `KEx` is enabled and you subscribe to both, the listener can receive **two notifications representing a single deletion**. Do not count them as two expired keys.

## 11. Easily confused event names: expire, expired, del, evicted

Similar-looking names with **different triggers and timing**:

| Event | When emitted per Redis semantics | Equivalent to `expired`? |
|---|---|---|
| `expire` | When a TTL is set/updated via generic key operations | **No** |
| `expired` | When Redis deletes a key because its TTL elapsed | **Yes** |
| `del` | When a key is deleted by a deletion operation, e.g., `DEL` | **No** |
| `evicted` | When a key is reclaimed by an eviction policy under memory pressure | **No** |

Example:

~~~redis
SET lab:expire:events value
EXPIRE lab:expire:events 10
~~~

`EXPIRE` **sets the deadline**; it does not mean the key was deleted. A subscriber listening only for `expired` will not treat `expire` as "key expired".

~~~redis
DEL lab:expire:events
~~~

This explicitly deletes the key and emits `del` when generic notifications are enabled, not `expired`.

### EXPIRE with non-positive duration

When an expiration request is already due or in the past (e.g., non-positive TTL), Redis can **delete the key immediately**, and per Redis documentation the emitted notification is `del` rather than `expired`. Therefore:

~~~redis
EXPIRE lab:expire:events 0
~~~

is not a reliable trick to "force Redis to emit `expired` right now". Past-deadline operations must be treated as immediate deletions with distinct semantics.

## 12. Ways a key might never emit an expired event

A key that once had a TTL may later **never emit `expired`** because:

1. `DEL` or `UNLINK` deleted the key before the deadline.
2. `PERSIST` stripped the TTL so the key no longer expires.
3. `SET` overwrote a String key without retaining the TTL per command semantics.
4. `EXPIRE`/`PEXPIRE` was called again, extending the deadline.
5. Redis evicted the key under memory pressure before expiration.
6. The instance restarted/failed over, the event fired while the subscriber was offline, or another node owned the key.
7. Notifications were disabled or the caller subscribed to the wrong channel type, DB, or node.

Receiving no `expired` event **does not prove** the key still exists; nor does it prove the deadline hasn't passed.

### When overwrite resets TTL

~~~redis
SET lab:expire:reset old EX 10
SET lab:expire:reset new
TTL lab:expire:reset
# -1 if the key exists with no expiry
~~~

Applications must inspect write-command contracts, especially `SET ... KEEPTTL` or update paths that preserve TTLs. Never design listeners assuming a key will definitely expire if other writers can clear or extend its TTL.

## 13. TTL applies to the key, not independently to every field/member

Example:

~~~redis
HSET lab:expire:hash a 1 b 2
EXPIRE lab:expire:hash 60
~~~

This sets the **TTL of the entire Hash key**, so expiration removes the entire structure. Likewise, attaching `EXPIRE` at the key level on Streams/Lists/Sets expires the entire key.

Certain newer Redis versions support **field-level expiration on Hashes** via dedicated commands; do not assume `__keyevent@0__:expired` for whole keys shares the exact contract of individual field expirations. Check your exact version and command semantics before using field-level TTLs or specialized notifications.

### JSON documents

If Redis runs RedisJSON and a JSON document sits in a key with a TTL, `expired` is still the expiration of the **Redis key**. It contains neither JSONPaths of removed fields nor a snapshot of the pre-deletion value.

## 14. Expired events carry only the key name, not the lost value

When a keyevent subscriber receives:

~~~text
__keyevent@0__:expired
lab:session:demo
~~~

the key's value may **already be deleted**:

~~~redis
GET lab:session:demo
# (nil)
~~~

You cannot determine:

- Who owned the session, if that info lived only inside the deleted value.
- The business reason for expiration, without separate metadata.
- The key's exact deadline, merely from the message receipt timestamp.
- The pre-deletion value, because payloads contain no value snapshot.

If the application needs metadata to act, you can:

- Store authoritative data outside the self-expiring key.
- Persist a durable event record with required processing info before the deadline.
- Use structured **PII-free** key names to identify resource types, without treating them as a database substitute.
- Use another scheduler/queue model whenever payloads must be read and retried.

**Never pack emails, tokens, phone numbers, or sensitive info into key names** just so listeners can read them from `expired`.

## 15. Pub/Sub is best-effort delivery with no replay

Redis Pub/Sub delivers messages to matching, connected subscribers **at emission time**. For a subscriber:

~~~text
T0: key expires, Redis emits expired
T1: subscriber loses network
T2: subscriber reconnects
~~~

If the subscriber wasn't online at emission time, Redis does not hold the message in Pub/Sub for redelivery like a durable queue.

Characteristics:

- No built-in **consumer groups**, **ACKs**, **pending lists**, or **redelivery**.
- No cursor-based history reading like Redis Streams.
- No exactly-once delivery guarantee.
- Slow subscribers risk buffer buildup, output limits, or disconnects.
- Across listener restarts, events fired during the gap can be permanently lost from the channel.

Redis describes Pub/Sub delivery semantics as **at-most-once**: emitted messages are not saved for redelivery. Thus, even if TTLs were infinitely precise, notifications still **cannot** replace retry/ACK schedulers in critical workflows.

## 16. Distinguishing "late event" from "lost event"

Two phenomena often lumped together as "Redis isn't working":

**Delayed:**

~~~text
deadline: 10:00:00
key deleted by Redis: 10:00:03
listener receives: 10:00:03.010
~~~

The subscriber sees the message, only **late** relative to the deadline.

**Lost to the subscriber:**

~~~text
deadline: 10:00:00
Redis deletes and emits: 10:00:01
subscriber disconnected: 09:59:59..10:00:05
subscriber reconnects: 10:00:05
~~~

No replay. The subscriber cannot ask `SUBSCRIBE` to "resend every expired between 10:00 and 10:05".

### Diagnostics must ask the right questions

- Were notifications configured **before the key expired**?
- Was the key actually deleted due to expiration, or via `DEL`/eviction?
- Was the subscriber online at the right time and on the right node?
- Was Redis overloaded, delaying active expiration?
- Was the key's TTL extended or stripped?

Merely comparing `SET EX` timestamps with Java callback times is insufficient to pinpoint the cause.

## 17. Events are not necessarily emitted in deadline order

Example:

~~~text
Key A: deadline 10:00:00.000
Key B: deadline 10:00:00.100
~~~

If Redis catches B via a client read before catching A in active expiration, subscribers can observe **B before A** even though A had the earlier deadline.

Hence, never use `expired` order to:

- Assign order sequence numbers.
- Conclude A always expired before B in an auditable schedule.
- Prove transactions processed in business order.
- Synchronize state across shards under a total order.

If strict ordering matters, store **business deadlines and sequences** in an authoritative source and let workers enforce auditable rules.

## 18. When many keys expire at the same time

Applications may create bursts of keys sharing the same TTL:

~~~text
Every second: 50,000 session keys with EX 3600
Exactly 1 hour later: huge batch hits deadline together
~~~

Redis may face heavy expiration work. Active expiration consumes CPU and notifications add Pub/Sub load. If tens of thousands of subscribers match a broad pattern, factor in delivery cost and per-client buffers.

### Do not optimize by listening to everything by default

~~~redis
CONFIG SET notify-keyspace-events KEA
~~~

This is a **broad** example configuration on supported versions, not a good production default. When only expired keyevents are needed, `Ex` is typically sufficient, cheaper, and clearer.

Evaluate:

1. Expiring keys per second at peak.
2. Subscriber count per event type.
3. Redis CPU, memory, output buffers, and network.
4. Java callback latency and processing queue capacity.
5. Acceptable event-loss tolerance if subscribers overload.

Notifications are great for observability, but overly broad settings add load right when the system is under pressure.

## 19. Redis Cluster: notifications are node-local

Redis Cluster partitions keys by **hash slot**. Keyspace notifications **are not emitted as an automatically aggregated cluster-wide stream** visible from a single node.

Example:

~~~text
Redis Cluster
   node A: session:{tenant1}:...
   node B: session:{tenant2}:...
   node C: session:{tenant3}:...
~~~

If a listener subscribes to `__keyevent@0__:expired` only on node A, it **will not automatically** receive expirations happening on B and C.

### Designing subscribers in Cluster

- Identify primary nodes owning the slots/keys of interest.
- Establish subscriptions to all responsible nodes, not one arbitrary endpoint.
- Monitor topology, resharding, and failovers; handle reconnects and node shifts.
- Keep compatible `notify-keyspace-events` configs across all monitored nodes.
- Accept that **topology transitions can leave observation gaps** because Pub/Sub has no replay.

Sharded Pub/Sub in Redis Cluster is a separate specialized Pub/Sub feature; **do not** infer that standard keyspace notifications automatically convert into a unified/sharded expiration stream suitable as a cluster-wide timer.

## 20. Replication, primary, and failover

Redis replication is normally **asynchronous**. The primary orchestrates data expiration, while replicas follow specific rules to maintain consistency upon receiving mutations/expirations.

Depending on version and configuration, `expired` notifications are emitted on the node executing expiration; a subscriber attached to a replica **must not assume** it observes the identical event stream as the primary just because the replica holds the keys.

During failover:

~~~text
primary A        -> emits expired right before failover
replica B        -> promoted to primary
listener         -> slow to reconnect / still attached to A
~~~

Critical notifications can be missed by the subscriber, while post-failover keyspace state also depends on replication/persistence depth.

**Never promise that subscribing to "a single Redis endpoint" receives every `expired` event.** Verify behavior in your target deployment, design topology/reconnect handling, and back critical actions with an independent data source.

## 21. Redis restarts and keys expiring while offline

Suppose Redis uses persistence and holds a key expiring at 10:00:00:

~~~text
09:59:00   Redis stores key with TTL.
09:59:30   Redis stops.
10:00:00   Deadline passes while Redis is down.
10:02:00   Redis restarts from persisted data.
~~~

Redis re-evaluates expired keys during recovery/operation. Yet a Pub/Sub listener cannot rely on this to guarantee receiving **one** `expired` event for every key that passed its deadline while offline.

### What can happen?

- Already-expired keys are invalid when Redis returns.
- Redis may purge expired entries during loading/checking.
- Listeners are usually disconnected or unsubscribed while the server is down.
- Pub/Sub notifications are not persisted as an event log for backfill.

Consequently, workflows requiring post-deadline actions need **startup/reconnect reconciliation** against authoritative deadlines rather than asking Redis to "replay expired events from downtime".

## 22. Pub/Sub notifications differ from Redis Streams

Both mechanisms deliver info to applications, yet their contracts differ sharply:

| Criterion | Keyspace notifications + Pub/Sub | Redis Streams |
|---|---|---|
| Event source | Emitted automatically by Redis on key ops | Producer explicitly calls `XADD` |
| Data in expired message | Mostly key name or event name | Application-written field/values |
| History retained for re-reading | **No** | Yes, per retention/persistence |
| Read cursor | No | Entry IDs |
| Consumer groups, pending, ACK | No | `XREADGROUP` / `XACK` and related primitives |
| Guaranteed deadline firing | **No** | Streams are not schedulers either |
| Suitable for | Telemetry, best-effort invalidation | Durable events, retries, and backfills |
| Limitations | Events lost offline; imprecise expiry timing | Requires managing retention, ACK, replay, idempotency |

**Key point:** merely switching from Pub/Sub to Streams **does not** turn a deadline into an on-time job. Without a reliable producer calling `XADD` when due, Streams won't conjure entries on their own. Pair with an authoritative deadline store and worker/scheduler.

### Never call PUBLISH to fake missing expired events

If an application misses an event, manually calling `PUBLISH __keyevent@0__:expired key` after reconnecting confuses **authentic Redis notifications** with synthetic app messages. If reliable business events are needed, use a **dedicated** application-owned channel/Stream and event schema.

## 23. Comparison with client-side caching and invalidation

Redis offers **server-assisted client-side caching with CLIENT TRACKING**, letting the server send invalidation signals to clients caching keys. Its goal is reducing stale local caches after key mutations.

Do not confuse:

~~~text
Keyspace notification:
    __keyevent@0__:expired

Client tracking invalidation:
    notifications for keys tracked by client tracking
~~~

They have **different registration models, payloads, connections, and policies**. Setting `notify-keyspace-events Ex` does not enable client tracking; enabling tracking does not turn `expired` into a durable event history.

When combining local caches with expiration listening, design:

- Local cache invalidation per the tracking contract.
- Local safety TTLs when tracking is interrupted.
- Cache reset/rebuild rules on reconnect.
- Never relying on a single `expired` event as proof all client caches are clean.

## 24. When are expired notifications appropriate?

Suitable use cases share the trait that **missing a few events does not break system correctness**:

1. **Best-effort observability and metrics:** dashboards counting keys cleaned by Redis, noting counts are approximate.
2. **Secondary cache-cleanup hints:** notifications prompting services to recheck caches that already have TTLs or reconciliation.
3. **Non-critical UI updates:** updating UI states sooner while actual reads still validate against the authoritative source.
4. **Opportunistic optimization:** act early if the event arrives, while a periodic scheduler/cleanup covers missed ones.

Session example:

~~~text
Redis session key expires
       |
       +--> Expired event -> WebSocket "session may be expired"
       |
       +--> Next API request must verify session/expiry itself
~~~

Never use this notification as the sole trigger to **revoke access**. Auth middleware must reject expired sessions on every request even if zero subscribers are online.

## 25. When should expired events NOT be the primary trigger?

Never rely solely on `expired` for durable business effects:

- Charging or refunding money at a deadline.
- Transitioning orders to "cancelled" needing strict audit trails.
- Reassigning work after lease timeouts if missing once loses the job.
- Fulfilling strict compliance obligations with tight SLAs.
- Sending mandatory emails requiring retries/ACKs.
- Deleting data across multiple systems needing completion confirmation.
- Writing ledgers or deciding ownership of high-value resources.

### Why isn't TTL enough?

An invalid Redis key is merely **cache/memory state**. It does not guarantee:

~~~text
deadline arrived
  => subscriber received event
  => business worker succeeded
  => database committed
  => side effect audited
~~~

This chain **is not guaranteed by Redis Pub/Sub**.

## 26. Designing authoritative deadlines

When deadlines matter, store them as **business data**:

~~~json
{
  "reservationId": "r-102",
  "status": "PENDING",
  "expiresAt": "2026-11-29T10:15:00Z",
  "version": 3
}
~~~

The source of truth can be a transactional database, synced with Redis per your application model.

When an API checks whether a reservation is still valid:

~~~text
if now >= expiresAt and status == PENDING:
    reject invalid action
~~~

This check is not a full scheduler, yet **never depends on whether an `expired` listener received a message**.

### Using Redis TTL as cache/guard

Redis remains helpful for:

- Caching active reservations to reduce database load.
- Auto-cleaning expired keys.
- Holding short-lived sessions or temporary tokens.
- Emitting best-effort notifications for snappy UI updates.

Business deadlines must follow the authoritative source and chosen consistency policy.

## 27. Scheduler with Sorted Sets: ZSET by deadline

To find **jobs whose deadline has arrived**, use a Sorted Set:

~~~text
Key: schedule:reservation:deadlines
Member: reservationId
Score: expiresAt in Unix milliseconds
~~~

Adding an example job:

~~~redis
ZADD lab:schedule:deadlines 1795947300000 r-102
~~~

Strength: the score represents the deadline, so workers can query entries with scores **at or below current time**. The timestamp in the example is illustrative; real applications must compute Unix milliseconds from each job's actual deadline rather than copying this literal number.

Pseudocode:

~~~text
nowMs = clock.nowMillis()
due = ZRANGEBYSCORE scheduleKey -inf nowMs LIMIT 0 100
for job in due:
    claim/process/ack with controlled state
~~~

### Why isn't a ZSET a durable queue on its own?

If two workers run `ZRANGEBYSCORE` concurrently, both see the same member. If a worker calls `ZREM` before processing and crashes, the job vanishes from the schedule. If it processes first and crashes before `ZREM`, the job can run twice.

Therefore you need:

- **Atomic claim** or transitioning the job to processing state via an appropriate script/transaction.
- Expiring leases, reclaiming dead workers' jobs, and backoff retries.
- Idempotency on side effects.
- Storing payloads and deadlines in a durable source; ZSET acts merely as a fast index.
- Persistence/replication policies, observability, and recovery paths.

**ZSET lets you query deadlines; it does not solve completion, ACKs, or exactly-once on its own.**

## 28. Combining ZSET and Redis Streams

An advanced design:

~~~mermaid
flowchart LR
    A["DB: job + expiresAt"] --> B["ZSET: deadline index"]
    B --> C["Scheduler: find due jobs"]
    C --> D["Controlled claim"]
    D --> E["XADD job event to Stream"]
    E --> F["Consumer group"]
    F --> G["Idempotent processing"]
    G --> H["Commit state + ACK"]
    A --> I["Job reconciliation on restart"]
    I --> B
~~~

Benefits:

- ZSET finds due jobs quickly.
- Streams store messages with IDs, consumer groups, and ACK/pending tracking.
- The database preserves business state and deadlines.
- Workers can retry and reconcile across disconnects.

Be sure to design the **atomic boundary** when moving from ZSET to Stream. In Redis Cluster, multi-key operations/scripts require keys in the same hash slot. Across a database and Redis, a Redis script alone cannot form a cross-system atomic transaction; use an outbox or recovery protocol.

## 29. Comparing strategies by reliability and precision

| Strategy | When does work run? | Replay? | Best suited for |
|---|---|---|---|
| `expired` Pub/Sub | When Redis deletes the key and the listener receives it | **No** | Hints, best-effort cache cleanup |
| Polling deadlines from ZSET | When worker polls and finds score <= now | Depends on claim/retry design | Lightweight schedulers engineered carefully |
| Database job table + worker/outbox | Managed deadlines and polling cycles | Yes, if state/audit stored | Critical workflows requiring recovery |
| Dedicated scheduled job framework | Framework's scheduling/lease engine | Depends on framework | Jobs needing retries, quotas, monitoring |

**No distributed mechanism guarantees a callback runs at an exact physical instant** regardless of downtime, network partitions, GC pauses, and clock skew. When maximum delay bounds are strict, design around operational SLAs, lag monitoring, and breach-handling strategies.

### Two distinct roles of Redis TTL

**TTL as a validity rule:** after the deadline, `GET` no longer serves the value as a valid session. Redis is built to guarantee this.

**TTL as a job-trigger clock:** assuming Redis fires an event right at the deadline so a worker reliably runs. Redis **does not promise this**.

## 30. Java Lettuce: subscriber listening for expired on standalone Redis

Java 17+ example using Lettuce. Requires a lab Redis with `notify-keyspace-events Ex` enabled and another producer creating `lab:expire:*` keys with TTLs. To keep the Netty listener callback light, messages are placed into a **bounded queue** and processed on the demo thread.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public class RedisExpiredListenerDemo {
    private static final String CHANNEL = "__keyevent@0__:expired";
    private static final String KEY_PREFIX = "lab:expire:";

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(1024);
        AtomicLong dropped = new AtomicLong();

        try (StatefulRedisPubSubConnection<String, String> connection =
                 client.connectPubSub()) {

            connection.addListener(new RedisPubSubAdapter<String, String>() {
                @Override
                public void message(String channel, String key) {
                    if (!CHANNEL.equals(channel) ||
                        !key.startsWith(KEY_PREFIX)) {
                        return;
                    }

                    // Callback must be fast; never run SQL/HTTP here.
                    if (!queue.offer(key)) {
                        dropped.incrementAndGet(); // Best-effort delivery
                    }
                }
            });

            // Dedicated Pub/Sub connection.
            connection.sync().subscribe(CHANNEL);
            System.out.println("Listening for 30 seconds...");

            long until = System.nanoTime() +
                TimeUnit.SECONDS.toNanos(30);

            while (System.nanoTime() < until) {
                String key = queue.poll(500, TimeUnit.MILLISECONDS);
                if (key != null) {
                    // Log only keys matching the lab prefix.
                    System.out.println("Expired notification: " + key);
                    // Do not treat as a trigger for payments or mandatory jobs.
                }
            }

            System.out.println("Local queue drops: " + dropped.get());
        } finally {
            client.shutdown();
        }
    }
}
~~~

### How to run it

1. Enable `CONFIG SET notify-keyspace-events Ex` on lab Redis.
2. Start `RedisExpiredListenerDemo` to subscribe.
3. In another terminal, send:

~~~redis
SET lab:expire:java-a first EX 2
SET lab:expire:java-b second PX 2500
~~~

4. Observe callbacks arriving, possibly **not** at exact 2,000 or 2,500 ms marks.
5. Stop the subscriber before a key expires, then restart a few seconds later: **no backfill arrives**.

### Limitations of this example

- Connects to **standalone** Redis; Cluster requires per-node/topology subscription management.
- `queue.offer` returns false when full; `dropped` here tracks only **JVM-side drops**, not events lost before reaching the listener.
- Does not guarantee draining the queue when 30 seconds end; illustrates listener lifecycle only.
- Lacks production TLS, ACLs, and timeouts.
- Verify Lettuce APIs against your exact dependency version.
- Production requires reconnect handling, metrics, bounded worker pools, and **reconciliation** whenever effects matter.

### Why must callbacks avoid heavy operations?

Running HTTP calls, SQL queries, or sleeps inside `message(...)` blocks the client's event loop, stalling reads/decoding of subsequent messages and endangering the connection. A bounded queue + worker is safer, yet **an in-RAM queue still does not make Pub/Sub durable**.

## 31. Java: validating deadlines from business sources, not callbacks

Example session/lease model with a deadline:

~~~java
import java.time.Clock;
import java.time.Instant;

public record Reservation(String id, Instant expiresAt, String status) {
    public boolean isStillValid(Clock clock) {
        return "PENDING".equals(status) &&
               Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

The application checks `expiresAt` where appropriate when deciding whether to accept a request. If Redis still caches the key, caching cuts round trips; if an `expired` event never arrives, **the deadline still holds business authority**.

### Which clock is authoritative?

Java and Redis might not share perfectly synchronized clocks. Decide:

- Who generates `expiresAt`?
- Will you use UTC/Unix milliseconds or ISO-8601 to prevent timezone drift?
- How is clock skew between services and datastores monitored?
- When clocks are untrusted, what is the fallback rule?

Never call `System.currentTimeMillis()` across unsynchronized nodes to stamp high-precision business deadlines without a clock-consistency policy.

## 32. Measuring event lag with an independent deadline record

To measure timing drift, you must know the expected deadline **before the value disappears**. Store a separate table/record holding:

~~~text
keyId:        lab:expire:trial-1
createdAt:    10:00:00.000 UTC
deadline:     10:00:02.000 UTC
receivedAt:   10:00:02.135 UTC
~~~

Observed difference:

\[
\Delta t=t_{\mathrm{receivedAt}}-t_{\mathrm{deadline}}=135\text{ ms}.
\]

`135 ms` is purely an example, not a Redis SLA.

### Breaking down the lag

\[
\Delta t\approx
\text{expiration detection delay}
+\text{notification transport delay}
+\text{Java receive/processing delay}
+\text{clock skew}.
\]

A listener cannot tell on its own which component dominates latency. Disentangling them requires instrumentation across Redis, the network, and clients.

### Metrics to track

- `expired_notifications_received_total`: messages actually received by listeners.
- `expired_notification_lag_ms`: lag relative to recorded deadlines (when available).
- `subscriber_reconnect_total`: reconnect counts.
- `subscriber_disconnected_seconds`: offline duration.
- `local_notification_queue_depth`: JVM-side backlog.
- `local_notification_dropped_total`: messages dropped due to full queues.
- `keys_with_deadline_overdue_total`: jobs/keys past deadline per authoritative source.
- `reconciliation_repairs_total`: cases repaired via reconciliation.

Never treat `expired_notifications_received_total` as the true count of expired keys. To measure event-loss rates, compare against an independent record rather than inferring from Pub/Sub listeners alone.

## 33. Diagnostic tools on lab Redis

Useful commands:

~~~redis
CONFIG GET notify-keyspace-events
TTL lab:expire:demo
PTTL lab:expire:demo
TYPE lab:expire:demo
EXISTS lab:expire:demo
INFO stats
INFO clients
PUBSUB NUMSUB __keyevent@0__:expired
CLIENT LIST
~~~

Meanings:

| Command | What does it ask? |
|---|---|
| `CONFIG GET notify-keyspace-events` | Are the right event and channel flags enabled? |
| `TTL` / `PTTL` | How much life remains, is there no expiry, or is the key gone? |
| `TYPE` / `EXISTS` | Does Redis still consider the key present? |
| `PUBSUB NUMSUB` | How many direct subscribers listen to this channel on the queried node? |
| `CLIENT LIST` | Is the subscriber connection still attached to that node? |
| `INFO clients` | What do overall client connections and buffers look like? |
| `INFO stats` | Counters related to expirations, evictions, and traffic |

`PUBSUB NUMSUB` does not prove all apps are receiving messages properly, does not substitute for end-to-end ACKs, and does not cover all Cluster nodes from a single endpoint.

**Warning:** only use `CONFIG`, `CLIENT LIST`, and inspection commands when authorized. Never enable `MONITOR` on busy instances to capture all traffic, as it degrades performance and leaks sensitive data.

## 34. Categorizing causes of missing expired events

| Symptom | Possibility | How to check |
|---|---|---|
| Key past deadline, no event yet | Redis hasn't swept key via active/passive expiration | Check TTL and expiration mechanics; don't equate deadline with instant callback |
| No event though key disappeared | Notifications disabled or subscriber offline | Check prior config, connection/reconnect logs |
| Listening to `__keyspace@0__:*` with `Ex` config | Only keyevent enabled, not keyspace | Set `Kx` or `KEx` as needed |
| `SUBSCRIBE __keyevent@0__:expired` with `Kx` config | Keyevent family disabled | Add `E` when permitted |
| Wrong DB number in message/channel | Listener on `@0`, key in another DB | Check `SELECT`, schema, and connections |
| Running Cluster, listening to one node | Another node owns the key | Subscribe to right nodes/topology |
| `DEL` before deadline | Key explicitly deleted | Check `del` events if enabled, inspect app logs |
| `SET` overwrote and cleared TTL | Key no longer has an expiry | Check `TTL = -1` and write paths |
| `PERSIST` stripped TTL | Key will never expire on old schedule | Audit commands touching expiry |
| `evicted` mistaken for `expired` | Maxmemory pressure | Check eviction policy and stats |
| Slow Java callback | Heavy work inside Pub/Sub callback | Move to bounded queue/worker |
| Listener reconnected after outage | Event emitted while offline | Reconcile from deadline source; don't wait for replay |

Once a key is gone, calling `GET`/`EXISTS` repeatedly will not regenerate an old notification. **Never try to recover missed events by polling a deleted key hoping Redis re-emits `expired`.**

## 35. Hands-on lab A — verifying keyevent channels

On lab Redis:

~~~redis
CONFIG SET notify-keyspace-events Ex
~~~

Open a listener terminal:

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Producer terminal:

~~~redis
SET lab:expire:exercise-a hello EX 2
~~~

**Question:** what are the channel and payload of the received event?

**Answer:** channel `__keyevent@0__:expired`, payload is the key name `lab:expire:exercise-a`, not the value `hello`.

**Observation:** note the timestamps of `SET` and callback arrival. Do not expect an exact 2,000 ms delta.

## 36. Hands-on lab B — testing keyspace and keyevent in parallel

On lab Redis, enable:

~~~redis
CONFIG SET notify-keyspace-events KEx
~~~

Terminal A:

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Terminal B:

~~~redis
PSUBSCRIBE __keyspace@0__:lab:expire:*
~~~

Terminal C:

~~~redis
SET lab:expire:exercise-b value EX 2
~~~

**Expectation:** when Redis deletes the key due to expiration, both subscribers receive **two representations of the exact same expiration**. Do not record them as two separate "expiration records" in a database.

## 37. Hands-on lab C — EXPIRE vs. expired

On lab Redis:

~~~redis
CONFIG SET notify-keyspace-events Egx
~~~

Open two listeners:

~~~redis
SUBSCRIBE __keyevent@0__:expire
~~~

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

In the producer terminal:

~~~redis
SET lab:expire:exercise-c value
EXPIRE lab:expire:exercise-c 5
~~~

**Questions:**

1. When `EXPIRE` sets the TTL, which event can emit immediately?
2. When the key is actually deleted upon TTL expiry, which event emits?

**Answer:** `expire` is the deadline-setting event (generic group), whereas `expired` is the deletion-by-expiration event. Time elapses between them, and a listener subscribed to only one will not receive the other.

## 38. Hands-on lab D — DEL and PERSIST prevent expired

~~~redis
CONFIG SET notify-keyspace-events Egx
SET lab:expire:exercise-d value EX 10
PERSIST lab:expire:exercise-d
TTL lab:expire:exercise-d
~~~

**Expectation:** `TTL = -1`; the key remains without a deadline and has no reason to emit `expired` for the removed TTL.

Try another key:

~~~redis
SET lab:expire:exercise-d2 value EX 10
DEL lab:expire:exercise-d2
~~~

**Expectation:** `DEL` explicitly deletes the key and emits `del` if enabled, not `expired`.

## 39. Hands-on lab E — accessing a key past its deadline

Ensure the keyevent listener is running:

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

In another terminal:

~~~redis
SET lab:expire:exercise-e value PX 1500
~~~

After waiting more than 1.5 seconds, run:

~~~redis
GET lab:expire:exercise-e
~~~

**Question:** if Redis already swept the key actively earlier, does `GET` trigger **another `expired` event**?

**Answer:** no. A deleted key never re-emits expiration just because a client queries its name. If active expiration hasn't swept it yet, access triggers passive expiration, though **you cannot assume Redis will wait for `GET` to emit it**.

## 40. Hands-on lab F — offline subscriber

Steps:

1. Enable `Ex` on lab Redis.
2. Start a subscriber and verify one event arrives to confirm config.
3. Disconnect the subscriber.
4. Create `lab:expire:offline` with `EX 2` and wait long enough for Redis to delete it.
5. Reconnect and re-subscribe after a few seconds.

**Question:** does Redis replay the notification emitted while the listener was offline?

**Answer:** no; Pub/Sub keeps no history. If business logic must handle missed events, store **deadline/job records** and reconcile rather than expecting `SUBSCRIBE` backfill.

## 41. Hands-on lab G — designing a session expiration flow

A system stores:

~~~text
Redis key:
  session:{user}:token -> TTL 30 minutes

Frontend:
  wants to display "session expired"

Backend:
  must reject requests after deadline
~~~

**Question:** should the backend revoke access only after its listener receives `expired`?

**Answer:** no. The backend validates sessions on every request using authoritative state/expiry; `expired` notifications can serve as a **hint to update the UI sooner**. Even if the listener is offline or delayed, the backend must still reject expired sessions.

**Bonus:** propose how to avoid exposing user IDs or sensitive tokens directly in channel payloads.

## 42. Hands-on lab H — designing retryable reservation cancellation

Requirements:

~~~text
Orders stay PENDING until expiresAt
After deadline, transition to CANCELLED
If a worker crashes, work must still retry
Need audit trail of reason and cancellation timestamp
~~~

**Question:** is `SET reservation-key ... EX 300` plus listening to `expired` sufficient?

**Answer:** no. Store `reservationId`, `status`, and `expiresAt` in a durable source; run workers scanning overdue deadlines, claim safely, update state transactionally / via compare-and-set, and enforce idempotency/retries. Redis TTL can assist caching or hints, not replace business state.

## 43. Hands-on lab I — multiple nodes in Redis Cluster

Suppose session keys span three primary nodes A, B, C. A Java listener subscribes only to:

~~~text
__keyevent@0__:expired on A
~~~

**Question:** can you guarantee the listener receives all events from B and C?

**Answer:** no. Keyspace notifications are node-local; you must subscribe to relevant nodes, handle topology/failover, and accept Pub/Sub gaps. If every expiration is a mandatory task, switch to a recoverable scheduler/event log instead of treating notifications as a durable global feed.

## 44. Hands-on lab J — analyzing post-deadline latency

A collector measures:

~~~text
Case 1:
  expiresAt = 10:00:00.000
  callback  = 10:00:00.150

Case 2:
  expiresAt = 10:00:00.000
  callback  = 10:00:08.000

Case 3:
  expiresAt = 10:00:00.000
  callback  = none
~~~

**Questions:**

1. Does Case 1 prove Redis guarantees notifications within 150 ms?
2. Does Case 2 prove Redis deleted the key exactly 8 seconds late?
3. Does Case 3 prove the key still exists?

**Answer:** **no** for all three. Case 1 is a single sample; Case 2 mixes multiple latency components and clock skew; Case 3 could reflect an offline subscriber, misconfig/wrong node, or deletion via another path. Deadline records and extra telemetry are required to distinguish them.

## 45. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "EX 5 means the callback definitely runs 5 seconds later." | Redis sets the TTL, but `expired` emits when Redis **deletes the key** on expiry, which can lag. |
| "Every key gets an independent precision timer." | Redis combines passive and active expiration. |
| "TTL = 0 guarantees an immediate notification." | TTL is not a callback schedule; deletion timing has no exact SLA. |
| "Logical expiry and event emission happen at the same instant." | Deadline and detection/deletion timestamps must be separated. |
| "Enabling x alone suffices for expired." | You also need `K` and/or `E`. |
| "Kx and Ex are identical." | Keyspace puts the event in payload; keyevent puts the key name in payload. |
| "expire and expired are the same event." | `expire` tracks setting TTL; `expired` tracks deletion by expiry. |
| "DEL or eviction also emits expired." | They emit distinct event types. |
| "PERSIST leaves the old expired schedule intact." | PERSIST strips the TTL, removing the deadline. |
| "Subscribing after the deadline still retrieves the event." | Pub/Sub has no replay. |
| "Each message has ACKs and a pending list." | Not in Redis Pub/Sub; Streams have a separate model. |
| "One Cluster subscriber gets expired events from all shards." | Keyspace notifications are node-local. |
| "Replicas guarantee emitting the exact same expired events as primary." | Replication/expiration/failover follow distinct rules; never rely on that assumption. |
| "Expired messages carry the deleted value." | Keyevent payloads normally carry only **the key name**. |
| "No event received means the key wasn't lost." | Message may have been dropped, deleted differently, or on another node. |
| "EXPIRE 0 forces expired emission." | Immediate expiry may emit `del`, not `expired`. |
| "Redis restarts replay expired once listeners return." | Pub/Sub keeps no history for replay. |
| "Enabling KEA is free and safe in all production setups." | High notification/subscriber counts incur CPU/memory/network cost. |
| "Swapping notifications for Redis Streams makes a full scheduler." | Streams store events, yet still need a trigger when jobs become due. |
| "ZSET scores are deadlines so retries aren't needed." | ZSETs still need claims, ACKs, idempotency, and recovery. |

## 46. Implementation and operations checklist

- [ ] Distinguished **business deadline** from **Redis key deletion time**?
- [ ] Does the use case tolerate **best-effort delivery and lost notifications**?
- [ ] Enabled proper `notify-keyspace-events` without breaking other services' flags?
- [ ] Included the right `K`/`E` and `x` flags for subscribed channels?
- [ ] Distinguished `expire`, `expired`, `del`, and `evicted`?
- [ ] Does the subscriber use a dedicated connection subscribed before events fire?
- [ ] Handled reconnects, timeouts, Pub/Sub output buffers, and bounded queues?
- [ ] Defined policy when local listeners drop events due to full queues?
- [ ] Accepted that keyevent payloads lack deleted values?
- [ ] Avoided embedding tokens/PII in key names or logs?
- [ ] Verified behavior when keys are overwritten, `PERSIST`ed, or `DEL`eted?
- [ ] Checked `TTL`/`PTTL` and `-1`/`-2` codes in diagnostics?
- [ ] Accounted for **active/passive expiration** and simultaneous expiration bursts?
- [ ] On Redis Cluster, tracked proper primary nodes and topology changes?
- [ ] Across failovers, included reconciliation for missed work?
- [ ] Measured lag against recorded deadlines rather than just callback timestamps?
- [ ] Backed critical actions with **durable** `expiresAt`/job records?
- [ ] Used claim/ACK/idempotency instead of raw Pub/Sub when retries are required?
- [ ] If using ZSET/Streams, handled atomic moves/claims and replay?
- [ ] Configured rate limits, ACLs/TLS, monitoring, and recovery plans?
- [ ] Tested offline subscribers, server restarts, and Redis Cluster failovers in lab?

## 47. Summary

Redis keyspace notifications let applications observe `expired` events via Pub/Sub, yet **event emission time is not a guaranteed TTL deadline**. Redis detects and removes expired keys via **passive expiration** on access or **active expiration** during background sweeps; notifications fire when keys are actually deleted due to expiry. Consequently, `EX 3` carries no promise that a Java callback receives `expired` exactly three seconds later.

To use them safely, enable targeted flags like `Ex` or `Kx`, know how `__keyevent@N__:expired` differs from `__keyspace@N__:<key>`, separate `expire` from `expired`, and avoid confusing deletion/eviction with expiration. Redis Pub/Sub **lacks replay, ACKs, and consumer groups**; offline listeners, slow reconnects, multi-node Clusters, and failovers all introduce notification gaps.

**Architectural recommendation:** use expired notifications for cache cleanup, UI hints, and *best-effort* telemetry. For deadlines that must execute reliably, store `expiresAt` in an authoritative source and use a scheduler with **claims, retries, idempotency, auditing, and reconciliation** (built on a database, ZSET, Redis Streams, or dedicated job system). That lets you leverage Redis TTLs for key lifecycle management without mistaking them for a durable job timer.

## References

- [Redis — Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — channels, config, expiration mechanics, Pub/Sub limits, and Redis Cluster.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/) — modifying TTLs, expire/del semantics, and conditional options.
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/) and [PTTL](https://redis.io/docs/latest/commands/pttl/) — remaining lifetime and `-1`/`-2` codes.
- [Redis — Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) — at-most-once, subscribing, and replay limits.
- [Redis — Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — event logs, cursors, and consumer groups.
- [Redis — ZRANGEBYSCORE](https://redis.io/docs/latest/commands/zrangebyscore/) — querying members by score/deadline in supported deployments.
