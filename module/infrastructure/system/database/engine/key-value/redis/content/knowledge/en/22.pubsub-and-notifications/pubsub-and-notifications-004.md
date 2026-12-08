# Sharded Pub/Sub and Usage Conditions in Redis Cluster

Redis Pub/Sub allows a publisher to emit messages to clients actively subscribed to a channel. This mechanism fits real-time notifications, configuration-change signals, or UI refreshes, but **it is not a durable queue**: an offline subscriber can miss messages. In Redis Cluster, traditional Pub/Sub also has an important characteristic: messages propagate **cluster-wide**, creating additional inter-node traffic even when most nodes have no relevant subscribers.

Starting in **Redis 7.0**, **Sharded Pub/Sub** introduces a different model: channels are mapped to **hash slots**, which determines the **shard** responsible for delivering messages. Subscribers register on nodes belonging to that shard; publishers send via `SPUBLISH` and subscribers listen via `SSUBSCRIBE`. Instead of propagating to every node in the cluster like global Pub/Sub, messages are distributed strictly within the shard owning the channel.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Alongside syntax, we will cover choosing channels/hash tags, Redis Cluster routing, handling resharding/failover, Java programming, ACLs, performance measurement, and deciding when Sharded Pub/Sub must be replaced by Redis Streams.

**Learning objectives:**

1. Explain how Sharded Pub/Sub differs from global Pub/Sub and Redis Streams.
2. Correctly use `SSUBSCRIBE`, `SPUBLISH`, `SUNSUBSCRIBE`, and the `PUBSUB SHARD*` inspection commands.
3. Determine a channel's hash slot, the slot–shard relationship, and how Redis clients select nodes.
4. Design channels by tenant/order/partition without creating hot shards.
5. Identify **at-most-once** behavior—no persistence, no ACKs, and no replay.
6. Build a Java subscriber with reconnect/resubscribe, monitoring, and recovery for missed notifications.

## 1. Reviewing the traditional Pub/Sub model

Redis has three role groups:

- **Publisher** sends messages to a channel.
- **Subscriber** subscribes to one or more channels to receive messages **while connected**.
- **Redis server** distributes messages to active subscribers without saving each message as a Redis key or keeping a backlog for disconnected subscribers.

Global Pub/Sub commands:

```text
SUBSCRIBE channel [channel ...]
UNSUBSCRIBE [channel ...]
PSUBSCRIBE pattern [pattern ...]
PUNSUBSCRIBE [pattern ...]
PUBLISH channel message
```

Example:

```bash
# Terminal A: keep the connection open and wait for messages.
redis-cli SUBSCRIBE lab:pubsub:004:global
```

```bash
# Terminal B: publish a message.
redis-cli PUBLISH lab:pubsub:004:global "config-changed"
```

If Terminal A remains connected and its subscription is valid, it can receive the message. `PUBLISH` returns the number of subscribers Redis determined received the fan-out at processing time, **not the number of consumers that successfully completed business logic**.

### 1.1. Global Pub/Sub in Cluster

With the traditional mechanism, Redis Cluster propagates Pub/Sub messages **cluster-wide** so subscribers receive them regardless of which node they are connected to.

```mermaid
flowchart LR
    P["Publisher: PUBLISH updates"] --> A["Shard A"]
    A --> B["Shard B"]
    A --> C["Shard C"]
    A --> D["Shard D"]
    B --> S1["Subscriber at B"]
    D --> S2["Subscriber at D"]
    C --> X["Node with no subscribers"]
```

This illustrates cluster-wide propagation, not every detail of the cluster bus protocol. The scalability issue is that **nodes with no need for the message may still participate in forwarding**, raising overhead when node counts and notification rates grow.

## 2. What is Sharded Pub/Sub?

Sharded Pub/Sub preserves the real-time publish/subscribe interface while **partitioning channels** by Redis Cluster hash slot.

```text
Sharded channel
    -> hash slot (0..16383)
        -> shard owning the slot
            -> primary node and replicas of that shard
                -> subscribers connected to this shard
```

Publishers use `SPUBLISH`; subscribers use `SSUBSCRIBE`. Redis propagates sharded messages only within **the shard owning the channel**, rather than broadcasting to all other shards.

```mermaid
flowchart LR
    P["SPUBLISH orders:{tenant42:order7}:updates"] --> A["Shard A — owner of channel slot"]
    A --> SA["Subscriber on primary A"]
    A --> RA["Subscriber on replica of A"]
    B["Shard B"] --- NB["Does not receive this broadcast"]
    C["Shard C"] --- NC["Does not receive this broadcast"]
```

When an application has thousands of notification channels, spreading them evenly across multiple shards reduces inter-node traffic and aligns publish/subscribe better with Redis Cluster architecture. **It does not mean every message is automatically replicated to every node or stored for replay.**

### 2.1. Redis 7.0+ and deployment prerequisites

Sharded Pub/Sub was introduced in **Redis 7.0**. Before using it in practice, verify:

1. The Redis server/distribution supports `SSUBSCRIBE`, `SPUBLISH`, and `SUNSUBSCRIBE`.
2. Application account ACLs permit the required **commands** and **channels**.
3. The Redis client, Java connector, and proxy/managed service know how to route **shard channels**; global Pub/Sub support **does not automatically guarantee** sharded Pub/Sub support.
4. For Cluster, the application can locate the slot-owning shard, handle topology changes, and restore subscriptions after disconnects.
5. A mechanism exists to recover missed messages if business logic needs the latest state or cannot lose events.

**The strongest evidence is an end-to-end test in the exact target environment/identity**, not just seeing `redis_version` in `INFO server`.

## 3. The three main commands: SSUBSCRIBE, SPUBLISH, SUNSUBSCRIBE

Basic syntax:

```text
SSUBSCRIBE shardchannel [shardchannel ...]
SPUBLISH shardchannel message
SUNSUBSCRIBE [shardchannel ...]
```

| Command | Role | Characteristics |
| --- | --- | --- |
| `SSUBSCRIBE` | Subscribe to messages from shard channels | Puts connection into message-receiving mode |
| `SPUBLISH` | Emit a message to a shard channel | Returns subscriber count in fan-out within corresponding scope |
| `SUNSUBSCRIBE` | Unsubscribe from shard channels | Deletes no channel or durable data |

These commands **differ** from `SUBSCRIBE`, `PUBLISH`, and `UNSUBSCRIBE`. Redis separates the two subscription spaces; sharing the same channel string does not merge them into one stream:

```text
SUBSCRIBE updates        <- receives from PUBLISH updates
SSUBSCRIBE updates       <- receives from SPUBLISH updates
```

**Do not assume** `SPUBLISH updates` reaches a client that only called `SUBSCRIBE updates`. Likewise, `PUBLISH updates` does not substitute for `SPUBLISH updates` for sharded subscribers.

### 3.1. There is no pattern-based SPSUBSCRIBE

Global Pub/Sub has `PSUBSCRIBE pattern` to subscribe by channel-name patterns. Sharded Pub/Sub provides no `SPSUBSCRIBE` equivalent to subscribe to all shard channels matching a pattern.

To receive notifications from multiple channels, the application must **explicitly subscribe to the required shard channels** and organize connections/routing per shard. Do not call `PSUBSCRIBE orders:*` expecting to receive messages from `SPUBLISH`.

### 3.2. There is no "create channel" command like CREATE

Pub/Sub channels are not Redis keys. There is no need to run `SET` or `CREATE` to create a channel before publishing:

- `SPUBLISH` can publish to a channel with no current subscribers; no backlog is saved automatically.
- `SSUBSCRIBE` registers the channel name without creating a String/Hash/Stream entry.
- `DEL`, `EXPIRE`, and `TTL` are **key** management commands, not tools to manage the lifecycle of individual Pub/Sub messages.

## 4. Quick hands-on on Redis 7+ without Cluster enabled

Sharded Pub/Sub commands can be tested on any Redis 7+ instance supporting them, even a single server; the benefit of reduced inter-shard propagation shows up most clearly in Redis Cluster.

### 4.1. Terminal A: subscribe to a shard channel

Open a terminal and run:

```bash
redis-cli SSUBSCRIBE lab:spub:004:updates
```

Keep this terminal open. Upon successful subscription, `redis-cli` displays the subscription confirmation and waits for messages. Output formatting depends on RESP and client version.

### 4.2. Terminal B: publish a message

```bash
redis-cli SPUBLISH lab:spub:004:updates "version-2"
```

Terminal A will receive the message if the subscription is still active and the message reaches the right node. In a single-server lab with one subscriber, `SPUBLISH` typically returns `1`.

Reading an example reply:

```text
smessage
lab:spub:004:updates
version-2
```

This text merely illustrates how a client might display an `smessage`. Do not treat formatted CLI text as a RESP protocol parser in Java.

### 4.3. Unsubscribing

In an interactive `redis-cli` session retaining the same connection:

```redis
SUNSUBSCRIBE lab:spub:004:updates
```

If the subscriber ran as a standalone `redis-cli SSUBSCRIBE ...` command without a way to type further commands in that session, terminate it with Ctrl+C; closing the connection also ends the subscription.

With no subscribers remaining, publish another message:

```bash
redis-cli SPUBLISH lab:spub:004:updates "version-3"
```

`SPUBLISH` can return `0` when no subscribers are counted within the shard scope. That **does not cause Redis to save the message for when the subscriber returns**.

## 5. How are shard channels mapped to hash slots?

Redis Cluster has **16,384 hash slots**, numbered `0` through `16383`. A Redis key maps to a slot using the Cluster hashing rule. **Sharded Pub/Sub applies the exact same slot calculation rule to shard channel names.**

```text
channel name -> hash slot -> owner shard
```

Example:

```text
events:{tenant42:order7}:status
events:{tenant42:order7}:payment
events:{tenant42:order8}:status
```

The first two channels share the **hash tag** `{tenant42:order7}` and therefore map to the same slot. The third channel has a different tag; do not assume it shares a slot with the first two.

### 5.1. Hash tags and partitioning semantics

Redis Cluster hashes the content inside the first valid `{...}` pair as the hash tag per key-slot rules. Given channel names:

```text
orders:{tenant42:order7}:created
orders:{tenant42:order7}:updated
```

Both names hash by the same substring `tenant42:order7`. This can be useful if a subscriber group processes notifications for one aggregate/order and you want those channels co-located on a single shard.

**Do not conclude from this that two messages on two channels are processed atomically or share a business order.** Hash tags determine locality/routing only; they create neither transactions nor global ordering.

### 5.2. Inspecting hash slots

In a Redis Cluster where admin commands are permitted:

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'orders:{tenant42:order7}:created'
redis-cli -p 7000 CLUSTER KEYSLOT 'orders:{tenant42:order7}:updated'
redis-cli -p 7000 CLUSTER KEYSLOT 'orders:{tenant42:order8}:created'
```

The first two lines must yield the same slot. The third line may differ; there is no need to compute slot numbers manually.

`CLUSTER KEYSLOT` computes the slot of a string using the key-slot algorithm; use it to **verify hash tags**, not to prove the server has subscribers or delivered messages.

**Note:** port `7000` is merely a cluster lab example. In managed Redis, ports and `CLUSTER` command permissions may differ. On standalone Redis without Cluster enabled, the command may not be appropriate.

## 6. Which node receives SSUBSCRIBE and SPUBLISH?

Sharded Pub/Sub does not rely on a single topology-independent channel server. For each channel:

1. The client computes the hash slot of the channel name.
2. Cluster identifies the **shard owning the slot**.
3. The client opens or reuses a connection to **a node belonging to that shard** per rules supported by Redis/the client.
4. The subscription stays on that shard connection, and messages propagate only within that shard.

Redis allows subscribers to receive shard channels by connecting to nodes within the slot-owning shard, including primary and replicas per cluster rules. Publishers must route `SPUBLISH` to the proper shard/slot; cluster-aware clients generally handle routing/redirects, though not every Redis Pub/Sub adapter supports this.

### 6.1. Wrong shard is not a payload error

If a client sends a subscription or publish to an inappropriate node, it may receive a redirect reply or routing error depending on the command, topology, node, and client. Never work around this by **publishing the same message to every primary**:

- Can cause duplicate deliveries.
- Does not guarantee subscriptions receive properly.
- Defeats the purpose of Sharded Pub/Sub.

Instead, use a cluster-aware client supporting **sharded channel routing**, or manage per-slot connections with a tested adapter.

### 6.2. Subscribing to multiple channels across different hash slots

Do not issue `SSUBSCRIBE a b c` with three channels on three different shards and expect one connection to automatically receive all of them. A Redis subscriber connects to one node/shard; many client libraries must **split subscriptions across shards/connections**.

Safe approach:

```text
Channels -> compute slots -> group by owner shard
  shard A: connection A -> SSUBSCRIBE channelA1 channelA2
  shard B: connection B -> SSUBSCRIBE channelB1
  shard C: connection C -> SSUBSCRIBE channelC1 channelC2
```

Channels within the same shard do not necessarily share the **same slot**, yet must still satisfy syntax/routing constraints of the Redis version and client API. If a client cannot subscribe to multiple slots in one command, subscribe channel-by-channel using the appropriate workflow. Verify with a smoke test rather than guessing from command names.

## 7. Comparing Sharded Pub/Sub and global Pub/Sub

| Criterion | Global Pub/Sub | Sharded Pub/Sub |
| --- | --- | --- |
| Redis version | Long present in Redis | Redis **7.0+** |
| Publish | `PUBLISH` | `SPUBLISH` |
| Subscribe | `SUBSCRIBE` | `SSUBSCRIBE` |
| Unsubscribe | `UNSUBSCRIBE` | `SUNSUBSCRIBE` |
| Pattern subscription | `PSUBSCRIBE` | **No pattern subscribe equivalent** |
| Distribution in Cluster | Cluster-wide scope | Within the channel's **owner shard** |
| Slot-based routing | Does not use channel slot to pick subscriber | Yes, hashes channel name to slot |
| Message persistence | No | No |
| ACK and replay | No | No |
| Offline subscriber | Can lose messages | Can lose messages |
| Suitable use cases | Simple broadcasts, small systems, or low notification volume | Partitioned/sharded notifications at high throughput |

The difference **is not just adding an S to the command names**. It is **message propagation scope and client routing requirements**.

### 7.1. Migration is not automatic

If a system currently uses:

```text
PUBLISH updates message
SUBSCRIBE updates
```

you cannot swap only the producer to `SPUBLISH` while leaving `SUBSCRIBE` unchanged. **Both publisher and subscriber** must move to `SPUBLISH`/`SSUBSCRIBE`, with ACL permissions checked and a rollout plan when multiple app versions run concurrently.

During a migration window, you can intentionally **dual-publish** to both mechanisms, though this risks duplicates on migrated subscribers or doubles traffic. Define clear versioning and a cutover schedule.

## 8. Delivery characteristics: at-most-once and no backlog

Both global Pub/Sub and Sharded Pub/Sub are **fire-and-forget** mechanisms delivering to active subscription sessions. From an application standpoint, they provide **at-most-once** semantics: Redis has no mechanism to retain messages for returning offline subscribers, no business delivery acknowledgments, and no automatic redelivery on client errors.

Example:

```text
T0: subscriber A SSUBSCRIBE alerts:{tenant42}
T1: publisher SPUBLISH alerts:{tenant42} "message-1"
T2: subscriber A disconnects
T3: publisher SPUBLISH alerts:{tenant42} "message-2"
T4: subscriber A reconnects + re-SSUBSCRIBEs
```

Subscriber A can receive `message-1`, but **has no way via SSUBSCRIBE to replay `message-2`** emitted while offline.

### 8.1. Is the recipient count returned by SPUBLISH a delivery receipt?

**No.** The integer returned by `SPUBLISH` reflects the subscriber count tallied during the publish/fan-out operation, not:

- How many microservices finished processing the message.
- How many database transactions committed.
- How many messages were durably persisted to disk.
- Confirmation that every client received and successfully decoded the payload.

A subscriber can disconnect right after Redis counts it, or the app can crash before processing. If processing confirmation is required, **design a dedicated acknowledgment protocol** or use Redis Streams / stateful queues.

### 8.2. Messages are not Redis keys

`SPUBLISH` does not create an `events:*` key holding the message for a later `GET`. Nor does a Stream's `XLEN` change simply because a sharded message was published. Both techniques can coexist in one system, but they are **independent**.

## 9. When should you choose Sharded Pub/Sub?

It is a good fit if **all** of the following conditions basically hold:

1. **Recipients only need real-time notifications**, not history/replay.
2. **Losing a notification is acceptable** or compensated by state reconciliation (e.g., periodically reading current state from DB/Redis).
3. The system runs Redis Cluster with substantial Pub/Sub traffic where cluster-wide broadcasts add overhead.
4. Channels can be **partitioned** cleanly by tenant/aggregate/unit to spread load evenly across shards.
5. The Java client supports **Redis 7+ Sharded Pub/Sub**, routing, and failover re-subscription.
6. The system has monitoring and recovery plans for **subscription gaps**.

**Good example:** a config-watcher service emitting "config version changed". If a subscriber misses the signal, it **periodically checks the current version** and catches up without replaying individual messages.

**Bad example:** payment events requiring **at-least-once** processing and audit confirmation. If an offline subscriber drops the event, Sharded Pub/Sub cannot recover it. Consider Redis Streams with consumer groups, a durable message broker, or a transactional outbox.

## 10. Distinguishing Pub/Sub from Redis Streams and cache invalidation

| Requirement | Sharded Pub/Sub | Redis Streams | Client-side caching / tracking |
| --- | --- | --- | --- |
| Send real-time signals | Suitable | Possible, but different cost/semantics | Used for cache invalidation |
| Store message history | No | Yes, per retention | No |
| Offline subscriber can re-read | No | Yes while entries remain | No guaranteed replay |
| Consumer groups and PEL | No | Yes | No |
| XACK / retry handling | No | Yes, designed by application | No |
| Hash slot / shard locality | Yes | Stream is a key belonging to a slot | Tracking tied to connection/key |
| Primary purpose | Broadcast signals to online subscribers | Event log / ID-indexed queue | Keep JVM caches more consistent |

**Client tracking does not automatically translate to SPUBLISH.** `CLIENT TRACKING` is a distinct invalidation mechanism built into Redis; `SSUBSCRIBE` does not replace configuring tracking, RESP3 push, or redirects.

If using Sharded Pub/Sub to **manually emit application-level cache invalidations**, define explicitly how lost notifications are handled:

- Do caches have TTLs / periodic refreshes?
- Does source data carry a version to detect staleness?
- When subscriptions are interrupted, are affected caches flushed before serving read traffic again?

## 11. Designing channel names and hash tags

Channel names should reflect **distribution scope**, not just business intent:

```text
cache:{tenant42}:invalidate
orders:{tenant42:order7}:updated
device:{tenant42:device19}:telemetry-notice
config:{region-south}:version-changed
```

Principles:

1. Use stable **namespaces**, such as `cache:`, `orders:`, or `config:`.
2. Choose hash tags aligned with the **partition unit**. Same tag → same slot, helpful when channels genuinely belong together.
3. **Never dump all tenants** into one shared tag like `{all-tenants}`; all such channels would pile onto one slot/shard.
4. Avoid spawning unbounded dynamic channels without managing subscription/lifecycles; channels and subscribers carry overhead.
5. Do not put tokens, passwords, or PII directly in channel names/payloads without strong justification.
6. Version payload schemas, e.g., `notificationVersion=1` or JSON containing `type`/`version` fields.

### 11.1. Narrow or broad hash tags?

| Naming scheme | Possible consequence | When to consider |
| --- | --- | --- |
| `orders:{tenant42}:updated` | All orders for tenant42 share one slot | Low-traffic tenant needing locality |
| `orders:{tenant42:order7}:updated` | Each order can spread across different slots | Many orders, wanting load distribution |
| `orders:{tenant42:partition3}:updated` | Bounded partitions, easier subscriber management | Consumers processing partition sets |
| `orders:all:updated` without tag | Redis hashes full name; one channel maps to one slot | Small global feed or single channel needed |

Hash tags determine the hash slot; they **do not** guarantee perfect load balancing: channel distribution also depends on publish rate, subscriber count per channel, message size, and key placement across the cluster.

### 11.2. One popular channel can still become a hot channel

If hundreds of thousands of clients all subscribe to one channel `notifications:all-users`, it still belongs to **one shard**, regardless of how many primaries the cluster has. Sharded Pub/Sub does not automatically split **a single channel** across multiple shards.

To distribute load, split channels across sensible partitions/tenants/groups and have subscribers listen to the needed partitions. Note that this makes subscription management and overall ordering more complex.

## 12. Message ordering and multiple publishers

Pub/Sub has no **monotonically persisted message ID** like Redis Streams. Subscribers receive messages on a single connection in the order delivered by Redis/client transport, yet the application must not treat that as a **global total order across all channels, shards, and connections**.

Example:

```text
Publisher A: event-1 -> channel orders:{tenant42:order7}
Publisher B: event-2 -> channel orders:{tenant42:order8}
```

Two channels may sit on two shards; the subscriber receives them over two connections. Java callback execution order **does not** reflect the business origination order across services.

When per-aggregate ordering is needed, messages should carry:

```json
{
  "type": "ORDER_STATUS_CHANGED",
  "aggregateId": "order7",
  "version": 14,
  "occurredAt": "2026-11-29T01:00:00Z"
}
```

Here `version` must be controlled by the business source (e.g., DB transaction), not merely incremented in publisher memory. Subscribers compare versions to prevent an older notification from overwriting newer state.

**Even with versions, Pub/Sub does not become a replay mechanism.** If version 13 is missed and 14 arrives, the subscriber can fetch the **latest state** from the source instead of waiting for Redis to resend 13.

## 13. Resharding: when a slot changes owner

Redis Cluster allows moving slots between primaries during scaling or rebalancing. Because Sharded Pub/Sub binds channels to **slots**, changing a slot's owner affects where clients must connect.

```mermaid
flowchart TD
    A["Channel events:{tenant42:order7}"] --> S["Fixed hash slot from name"]
    S --> O["Before reshard: shard A owns slot"]
    S --> N["After reshard: shard B owns slot"]
    O --> C["Old subscription/route must be revisited"]
    N --> R["Cluster-aware client refreshes topology"]
    R --> U["Re-subscribe to the right shard if needed"]
    U --> G["Resync missed state"]
```

**Invariant:** the slot computed from the channel name. **Mutable:** the node/shard currently owning that slot.

### 13.1. Responsibilities of the Java client

- Detect topology change/redirect events from the cluster-aware driver.
- Never permanently cache `channel → node` mappings from startup.
- Restore connections and subscriptions on the new shard per the client contract.
- Never silently assume pre-reshard subscriptions stay valid indefinitely.
- When the latest state is needed, **resync** after interruptions.

A client may automate several of these steps, so test your **exact deployed version**. "Supports Redis Cluster" does not automatically guarantee "handles Sharded Pub/Sub across slot migrations".

### 13.2. Do not use resharding to load-balance individual messages

Resharding transfers **slot ownership**, not half of a single channel's messages to shard A and half to shard B. To split load on a hot channel, change the **channel/partition design**, not just the number of primaries.

## 14. Failover, reconnect, and lost subscriptions

A subscriber can lose connectivity when:

- A primary/replica restarts or fails over.
- Cluster topology changes.
- Network timeouts occur or load balancers drop idle connections.
- The Java process undergoes deploy, long GC pauses, or network outages.
- ACLs/credentials change.

**A reconnecting subscriber must not be assumed fully recovered merely because TCP reconnected.** Ensure:

1. The client identifies the channel's current owning shard.
2. Opens/restores a connection to an appropriate node.
3. Re-issues `SSUBSCRIBE` when old subscriptions are no longer valid.
4. Marks "subscription healthy" only after receiving **subscribe confirmations** for the required channels.
5. Resyncs state that may have changed during downtime.
6. Tracks metrics for reconnects, subscription gaps, and handler errors.

### 14.1. Subscriber recovery flowchart

```mermaid
flowchart TD
    A["Detect disconnect / topology change"] --> B["Mark subscription not-ready"]
    B --> C["Reconnect with backoff + jitter"]
    C --> D["Refresh cluster topology / slot mapping"]
    D --> E["Re-SSUBSCRIBE to required channels"]
    E --> F{"Confirmed?"}
    F -->|No| C
    F -->|Yes| G["Resync state from source"]
    G --> H["Subscription ready; process new messages"]
```

This is **application/client-layer logic**, not an automatic Redis replay feature.

### 14.2. Never promise "resubscribe guarantees zero lost messages"

Even a brief interruption can cause missed notifications. If an event must be processed at least once, do not rely on aggressive reconnect loops for that guarantee. Move to **Redis Streams**, a durable broker, or authoritative data reconciliation.

### 14.3. Backoff to prevent reconnect storms

Right after a primary failover, tens of thousands of subscribers reconnecting simultaneously can overwhelm the cluster.

```text
delay(attempt) = min(maxDelay, baseDelay * 2^(attempt - 1)) + jitter
```

Cap attempts and in-flight connections, standardize error logging, and apply circuit breakers where needed. Never let individual handlers spawn unbounded new connections.

## 15. Security: Pub/Sub channels and ACLs

Permission to read/write Redis keys **does not automatically grant** permission to publish/subscribe on arbitrary Pub/Sub channels. Redis ACLs support command permissions and **channel name patterns** according to the deployed version's syntax.

Desired policy example:

```text
Publisher for tenant42:
  allowed to SPUBLISH on orders:{tenant42:*} or approved namespace
  denied SSUBSCRIBE on other tenants' channels unless needed

Subscriber for tenant42:
  allowed to SSUBSCRIBE on granted channel set
  denied global SUBSCRIBE/PUBLISH if unused
```

This illustrates **design intent**, not a literal `ACL SETUSER` command to copy-paste and run. When implementing, apply ACL key/channel rules and command permissions per current Redis syntax, enforcing least privilege.

### 15.1. Security checklist

- Do ACLs permit `SPUBLISH`/`SSUBSCRIBE`/`SUNSUBSCRIBE` and `PUBSUB SHARD*` (if metrics need them)?
- Do channel patterns in ACLs match the actual names and hash tag formats?
- Are channel names derived from authenticated tenant context rather than arbitrary user input?
- Are payloads free of secrets, tokens, user PII, or financial data?
- Do connections use TLS/authentication where required by deployment, without logging credentials?

**Sharded does not mean private.** Restricting a channel to one shard is a **routing/performance** characteristic, not a tenant isolation boundary.

### 15.2. Do not use Pub/Sub as audit evidence

Because messages are not durably persisted, Pub/Sub cannot replace audit logs, outboxes, database history, or retention-backed event stores. If you need proof of who sent a notification and who processed it, persist records in a system with proper auditing and confirmation semantics.

## 16. Monitoring channels and subscribers with PUBSUB SHARD*

Redis 7+ provides Sharded Pub/Sub inspection commands, commonly:

```text
PUBSUB SHARDCHANNELS [pattern]
PUBSUB SHARDNUMSUB [shardchannel ...]
```

### 16.1. SHARDCHANNELS

```bash
redis-cli PUBSUB SHARDCHANNELS
redis-cli PUBSUB SHARDCHANNELS 'orders:*'
```

Lists active shard channels known to the queried node/shard, optionally filtered by pattern. **This is an inspection command**, distinct from pattern subscribing: `PUBSUB SHARDCHANNELS 'orders:*'` **does not** subscribe the client to `orders:*`.

### 16.2. SHARDNUMSUB

```bash
redis-cli PUBSUB SHARDNUMSUB lab:spub:004:updates
```

Returns subscriber counts tallied for the shard channel within the corresponding scope. In Cluster, results are **scoped to the queried node/shard per command rules**; never sum or interpret them casually as system-wide unique online users.

One user with multiple connections/subscriptions or an app with multiple instances creates multiple subscriptions. Thus `SHARDNUMSUB` is **not the count of logged-in users**.

### 16.3. Distinguishing global and sharded inspection commands

| Query | Purpose |
| --- | --- |
| `PUBSUB CHANNELS` | Active global Pub/Sub channels per command semantics |
| `PUBSUB NUMSUB channel` | Subscriber statistics for global channels |
| `PUBSUB SHARDCHANNELS` | List shard channels |
| `PUBSUB SHARDNUMSUB channel` | Subscriber statistics for shard channels |

Never use `PUBSUB NUMSUB` to verify `SSUBSCRIBE` activity. The two subscription spaces are separate.

## 17. Performance and scaling limits

Sharded Pub/Sub eliminates overhead from propagating messages across **unrelated** shards. That does not guarantee lower CPU/memory/network usage in every scenario.

Costs to measure:

- Messages **per second** per channel and per shard.
- Payload size and subscriber count per message.
- Number of connections maintaining subscriptions on primaries/replicas.
- Cluster bus bandwidth during global Pub/Sub and post-migration.
- CPU, network throughput, output buffers, p95/p99 publish latency.
- Reconnect rates, slow subscribers, and Java timeouts.
- Hot shards/hot channels, resharding/failover behavior, and topology refreshes.

### 17.1. Slow subscribers and output buffers

If a subscriber reads too slowly, unsent data accumulates in its connection's output buffer. Redis enforces buffer limits on Pub/Sub clients; exceeding configured limits can cause Redis to close the connection.

**You cannot guarantee unbounded message buffering** merely by raising buffer limits. Uncontrolled limit increases push RAM pressure from Java onto Redis.

Applications should:

1. Keep message callbacks light without blocking the event loop.
2. Hand heavy processing off to bounded worker queues, or simply fetch the latest state.
3. Apply backpressure/drop/coalescing policies suited to the notification type.
4. Monitor CPU, memory, and network across both Redis and the JVM.

### 17.2. Do not confuse fan-out with business throughput

One `SPUBLISH` can reach many subscribers; that is **fan-out**, not each subscriber completing a distinct job. If business logic needs load balancing ("one job goes to only one of N workers"), Pub/Sub does not offer those consumer-group semantics. Every subscriber on the same channel can receive the same message.

## 18. Java: publisher and subscriber models

In Java, developers use Lettuce, Jedis, and Spring Data Redis adapters. APIs for Sharded Pub/Sub vary by **client version**; traditional `publish`/`subscribe` support does not guarantee `spublish`/`ssubscribe` APIs and proper cluster routing.

Recommended architecture:

```mermaid
flowchart LR
    B["Business service"] --> P["NotificationPublisher"]
    P --> C["Cluster-aware Redis client"]
    C --> S["Shard owning channel"]
    S --> R["ShardedSubscriber"]
    R --> Q["Bounded dispatcher"]
    Q --> H["Short handler / read latest state"]
    R --> M["Subscription monitor + resync"]
```

### 18.1. Java interfaces decoupling business logic from Redis commands

```java
public interface ShardedNotificationPublisher {
    /**
     * Does not return a business delivery receipt.
     * Return value is the subscriber count reported by Redis on publish.
     */
    long publish(String channel, String payload);
}

public interface ShardedNotificationSubscriber {
    void subscribe(String channel, NotificationHandler handler);
    void unsubscribe(String channel);
}

@FunctionalInterface
public interface NotificationHandler {
    void onMessage(String channel, String payload);
}
```

These interfaces are **application-defined contracts**, not built-in Spring Data Redis APIs. Underlying adapters can use Lettuce/Jedis versions supporting Redis 7+ Sharded Pub/Sub with matching routing and callbacks.

### 18.2. Publisher example with Spring Data Redis raw command

To make the command payload explicit, the following example illustrates sending `SPUBLISH` to **an appropriately routed Redis endpoint**, without assuming Spring Data Redis's core `convertAndSend` targets Sharded Pub/Sub:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ShardedPublisher {
    private final StringRedisTemplate redis;

    public ShardedPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long publish(String channel, String payload) {
        if (channel == null || channel.isBlank() ||
            payload == null || payload.length() > 8192) {
            throw new IllegalArgumentException("Invalid notification");
        }
        Long count = redis.execute((RedisCallback<Long>) connection -> {
            byte[] name = channel.getBytes(StandardCharsets.UTF_8);
            byte[] body = payload.getBytes(StandardCharsets.UTF_8);
            Object raw = connection.execute("SPUBLISH", name, body);
            if (!(raw instanceof Number)) {
                throw new IllegalStateException("Unexpected SPUBLISH reply");
            }
            return ((Number) raw).longValue();
        });
        if (count == null) {
            throw new IllegalStateException("No SPUBLISH result");
        }
        return count;
    }
}
```

**Scope of this example:** raw `connection.execute(...)` invocation and return types may vary across Spring Data Redis, Lettuce/Jedis, and RESP decoder versions. This snippet targets a **lab or endpoint already routed to the right shard**; Redis Cluster requires an adapter verified to support **shard-aware routing**. Sending raw commands over an arbitrary proxy/connection does not automatically guarantee correct routing. `count` must never be treated as proof subscribers persisted business outcomes.

### 18.3. Java subscriber pseudocode for Cluster

```text
desiredChannels = {
  "orders:{tenant42:order7}:updated",
  "orders:{tenant42:order8}:updated"
}

onStart:
    verifyRedis7AndShardedPubSubSupport()
    for each desiredChannel:
        node = clusterTopology.ownerShardFor(channelHashSlot(desiredChannel))
        connection = subscriberConnectionFor(node)
        connection.ssubscribe(desiredChannel)
        waitForSubscriptionConfirmation(desiredChannel)

onMessage(channel, payload):
    validateEnvelopeAndTenant()
    enqueueBoundedHandlerOrCoalesce(channel, payload)

onDisconnectOrTopologyChange:
    markSubscriptionNotReady()
    reconnectWithBackoff()
    updateClusterTopology()
    ssubscribeAllRequiredChannels()
    resyncCurrentStateFromSource()
    markReady()

onShutdown:
    sunsubscribeAll()
    closeSubscriberConnections()
```

This is intentionally pseudocode to avoid tying you to unverified Sharded Pub/Sub APIs in your project's specific Lettuce/Jedis version. In production, enforce queue bounds, payload validation, timeouts, and clean lifecycles to prevent connection leaks.

### 18.4. Do not block the event loop inside callbacks

Message callbacks must not run slow HTTP/SQL calls that hold the Redis client's I/O thread too long. Instead:

- Emit only a signal to refresh cache or version.
- Use a **bounded** in-JVM processing queue to prevent out-of-memory errors.
- Coalesce notifications for the same key into "changed, needs one refresh".
- If notifications are critical and require durable retries, **write to Streams or a durable message broker** rather than queuing solely in JVM RAM.

## 19. Choosing a solution by business requirement

| Scenario | Should you use Sharded Pub/Sub? | Reason |
| --- | --- | --- |
| Send "config version changed" to online services | **Yes**, with resync/poll fallback | Message is only a hint to re-read source |
| Send refresh notifications to multiple cache nodes | **Maybe**, if stale cache on disconnect is handled | At-most-once; needs TTL/version |
| Emit droppable real-time UI signals | **Maybe** | No history replay needed |
| One notification to all workers on a shard | Yes | Fan-out to all subscribers on the shard |
| One job received by only one worker with ACK | **No** | Needs a queue / consumer group |
| Payments requiring at-least-once processing | **No** with Pub/Sub alone | Non-durable, no pending/ACK |
| Multi-day event auditing | **No** | No retention/replay |
| Work requiring business ordering across shards | Insufficient alone | No global ordering |
| Non-Cluster systems with low notification volume | Usually unnecessary | Global Pub/Sub may be simpler |
| Large Cluster suffering global PUBLISH overhead | **Worth evaluating** | Shard locality can cut cluster-wide traffic |

Final choice depends on availability requirements, acceptable message loss, and client capabilities. Do not adopt Sharded Pub/Sub simply because the technology name sounds newer.

## 20. Executing migration from global Pub/Sub to Sharded Pub/Sub

If an application currently uses `PUBLISH`/`SUBSCRIBE`, a migration plan may include:

1. **Measure baseline:** channel counts, subscribers, messages/s, network/CPU, and disconnect rates.
2. **Finalize channel contract:** names, hash tags, partitions, payload versions, ACLs, and lost-notification policies.
3. **Verify Redis 7+ and client:** test `SSUBSCRIBE`/`SPUBLISH` in staging Cluster with real roles and ACLs.
4. **Deploy new subscribers:** connect to the right shards, verify resubscribe and state resync on failover.
5. **Dual-publish during transition:** if dual-publishing, tag source/schema/version and avoid unintended duplicate side effects.
6. **Cut over publishers:** switch traffic to `SPUBLISH` once all required subscribers are ready.
7. **Monitor:** delivery gaps, reconnects, node traffic, and hot shards; maintain a rollback plan if needed.
8. **Clean up legacy config:** remove redundant `SUBSCRIBE`/`PSUBSCRIBE` listeners and revoke unused ACLs.

### 20.1. Dual-publish risks

A subscriber listening to both global and sharded channels can receive **two identical business signals** during migration. If a notification merely means "data changed", handling repeats by reading the current version is generally safe. If payloads trigger side effects like "increment counter once", dual-publishing can cause serious inaccuracies.

**Do not use dual-publish to simulate exactly-once.** It is strictly a migration/compatibility tactic; idempotency by event/operation ID is still required for business side effects.

## 21. Redis Cluster lab: routing and fan-out

This lab requires Redis **7.0+** with Cluster having at least two shards and permissions to run `CLUSTER KEYSLOT`, `SPUBLISH`, and `SSUBSCRIBE`. Never run resharding or failover on a production cluster for practice.

### Exercise A — Computing hash slots

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:spub:{tenant42:order7}:a'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:spub:{tenant42:order7}:b'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:spub:{tenant42:order8}:a'
```

Record the three slots. The first two channels share a slot; the third has a different tag. Use `CLUSTER SLOTS` or `CLUSTER SHARDS` on supported clusters to identify the owner shard of each slot.

### Exercise B — Subscribing on the right shard

Open a subscriber connection to a node in the shard owning the slot for `lab:spub:{tenant42:order7}:a`:

```text
SSUBSCRIBE lab:spub:{tenant42:order7}:a
```

In another window, use a publisher routed to the right slot/shard:

```text
SPUBLISH lab:spub:{tenant42:order7}:a hello-from-cluster
```

Observe `smessage` on the subscriber and the count returned by `SPUBLISH`. Never conclude a command routed properly just because the TCP socket is open; verify the subscription acknowledgment and test message.

### Exercise C — Connecting to a replica in the same shard

In a Redis Cluster lab with replicas, try `SSUBSCRIBE` on a replica node belonging to the channel's shard (if client/endpoint permits) and publish from the appropriate primary/shard. Observe fan-out within the shard. Do not use this experiment as proof that every managed service permits direct replica connections.

### Exercise D — Difference between PUBLISH and SPUBLISH

Open two independent connections:

```text
Connection A: SUBSCRIBE  lab:spub:004:separate
Connection B: SSUBSCRIBE lab:spub:004:separate
```

In the lab, publish:

```text
PUBLISH  lab:spub:004:separate from-global
SPUBLISH lab:spub:004:separate from-sharded
```

Verify A receives `from-global` and B receives `from-sharded`, with no automatic crossover. If Cluster requires different routing, use a cluster-aware publisher or connect to the appropriate node.

### Exercise E — Inspecting subscribers

On the relevant node/shard:

```bash
redis-cli -p 7000 PUBSUB SHARDCHANNELS
redis-cli -p 7000 PUBSUB SHARDNUMSUB 'lab:spub:{tenant42:order7}:a'
```

If node 7000 does not belong to the channel's shard, results may not reflect subscribers on other shards. Query the right node/shard and compare with global Pub/Sub's `PUBSUB CHANNELS`/`PUBSUB NUMSUB`.

### Exercise F — Subscriber interruption

In a **test cluster where disconnect simulation is allowed**:

1. Subscriber receives message `v1`.
2. Disconnect the subscriber.
3. Publisher sends `v2`.
4. Subscriber reconnects and runs `SSUBSCRIBE` again.
5. Publisher sends `v3`.

Expect `v2` **not to be replayed** simply by resubscribing. Design a read of a source `configVersion`/Hash to restore current state instead of expecting missed notifications back.

### Exercise G — Load distribution with multiple channels

Design channels:

```text
orders:{tenant42:partition0}:updated
orders:{tenant42:partition1}:updated
orders:{tenant42:partition2}:updated
orders:{tenant42:partition3}:updated
```

Compute the slot of each channel and check its owner shard. Evaluate whether the four partitions distribute workload evenly; note that some partitions can still land on the same shard or carry uneven message volumes.

### Exercise H — Avoid destructive cleanup

Pub/Sub channels are not Redis keys, so **do not run `DEL`** to clean up. When finishing the lab, call `SUNSUBSCRIBE` on the subscriber itself or close test connections. Never run `FLUSHDB`/`FLUSHALL`/`CLUSTER RESET` or reshard production nodes to "delete channels".

## 22. Troubleshooting in production

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ERR unknown command SPUBLISH` | Older Redis / unsupported distribution | Verify version and command support |
| Global subscriber misses SPUBLISH | Two separate Pub/Sub systems | Switch to `SSUBSCRIBE` |
| Sharded subscriber misses PUBLISH | Mismatched subscription type | Use `SPUBLISH` for shard channels |
| Client connects to wrong node | Incorrect routing/slot mapping | Check slot, owner shard, client routing |
| Messages lost after reshard | Old subscription/route no longer valid | Refresh topology, resubscribe, resync state |
| No notifications after failover | Connection closed, subscription lost | Reconnect to right shard, re-subscribe |
| `SPUBLISH` returns 0 | No subscriber counted in matching scope | Check subscriptions, ACLs, node/shard |
| `SHARDNUMSUB` lower than expected | Querying wrong node/shard or connection dropped | Check metric scope and subscription health |
| One shard overloaded | Too many hot channels/subscribers/payloads | Repartition channels, reduce fan-out |
| Redis output buffer growing | Slow subscriber reading, large payloads | Bounded dispatch, smaller payloads, review buffer limits |
| Notifications missed while offline | Native Pub/Sub semantics | Redis Streams or source resync |
| `NOPERM` | ACL forbids command or channel | Grant exact least-privilege permissions |
| Java callbacks delayed | Blocked event loop, deep app queue | Offload heavy work and bound queues |
| Out-of-order across two channels | Different shards/connections/publishers | Version per aggregate; never assume global order |

### 22.1. Important metrics

- `spublish_requests_total`, `spublish_errors_total`, latency p50/p95/p99.
- Count of confirmed `ssubscribe` calls, desired channels vs. active channels.
- `shard_subscription_disconnects_total`, reconnect attempts, outage duration.
- `notification_resync_total` and version mismatch detections.
- Messages/s, bytes/s, and subscribers per channel/shard.
- Queue backlog, handler latency, and coalesced/dropped notifications in JVM.
- Redis CPU, memory, network, client output buffers, and cluster bus traffic.

The metric names above are **suggested application metric names**, not built-in metrics emitted automatically by Redis. Depending on deployment, collect them via client instrumentation and observability tools.

### 22.2. Redis inspection commands

```bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli PUBSUB SHARDCHANNELS
redis-cli PUBSUB SHARDNUMSUB lab:spub:004:updates
redis-cli SLOWLOG GET 10
```

In Cluster, run these on the **appropriate node/shard**. `SLOWLOG` does not measure Java callback completion time, network RTT, or subscriber offline gaps.

## 23. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Sharded Pub/Sub is just PUBLISH renamed." | Differs in both **distribution scope and hash-slot routing** |
| "Redis Cluster automatically saves sharded messages for replay." | Pub/Sub is **non-durable** with no backlog |
| "Redis 6 supports SPUBLISH." | Sharded Pub/Sub requires Redis **7.0+** and feature support |
| "SUBSCRIBE also receives SPUBLISH on the same name." | Global and sharded are two separate subscription spaces |
| "PSUBSCRIBE pattern receives all shard channels." | There is no sharded pattern-subscribe equivalent |
| "SPUBLISH returning 3 means 3 workers finished." | Reflects only subscribers in fan-out; no ACK |
| "SSUBSCRIBE creates a Redis key holding the channel." | Channels are not keys and have no independent TTL |
| "All channels arrive in identical order across all shards." | No global ordering across connections/shards |
| "Hash tags always improve load distribution." | Overly broad tags concentrate load onto one slot/shard |
| "One hot channel auto-splits across all primaries." | One channel binds to one slot/owner shard |
| "Cluster-capable clients automatically support sharded subscriptions." | Must test specific feature and routing behavior |
| "After reconnecting, missed messages arrive again." | Must resync from source; Redis does not replay |
| "PUBSUB NUMSUB counts sharded subscribers." | Use `PUBSUB SHARDNUMSUB` in the proper scope |
| "ACL key patterns automatically protect tenant channels." | Need ACL **channel permissions** and tenant auth |
| "Sharded Pub/Sub fits zero-loss payment processing." | Use durable mechanisms like Streams/outbox |
| "Publishing on any node needs no cluster routing." | Must route to the owning shard/slot per client |
| "Sharded Pub/Sub replaces Redis client tracking." | Tracking is a separate invalidation mechanism |
| "Resharding does not affect open subscribers." | Slot owners can change; recovery handling is needed |
| "Re-enabling a subscription syncs the entire system." | Notifications during the gap may be missing |

## 24. Review questions and design scenarios

1. Which Redis version introduced Sharded Pub/Sub? How does it differ from global Pub/Sub in message propagation scope?
2. State the roles of `SSUBSCRIBE`, `SPUBLISH`, and `SUNSUBSCRIBE`. Do they differ from `SUBSCRIBE`/`PUBLISH`?
3. A client calls `SUBSCRIBE updates`. Will it receive `SPUBLISH updates "v2"`? Why?
4. Can `PSUBSCRIBE orders:*` receive all `SPUBLISH` messages sent to shard channels? Propose an alternative organization.
5. Do channel names `orders:{tenant42:order7}:status` and `orders:{tenant42:order7}:payment` share the same slot? Why?
6. How many slots exist in Redis Cluster? How do channel hash tags affect routing?
7. Why must a sharded subscriber know the channel's owning shard? What might a Redis client need to do after resharding?
8. Why is the subscriber count returned by `SPUBLISH` not a delivery receipt or ACK?
9. If a publisher emits a message while a subscriber is offline, does re-calling `SSUBSCRIBE` replay it?
10. When should you choose Redis Streams over Sharded Pub/Sub for an order-processing system?
11. A single channel `notifications:all` has 200,000 subscribers. Does Redis sharding automatically spread that channel's messages across all primaries?
12. A cluster has many tenant channels with uneven loads. How do you choose hash tags per tenant vs. per aggregate/partition?
13. Why must `PUBSUB SHARDNUMSUB` be interpreted per node/shard rather than as cluster-wide unique users?
14. A Java subscriber reconnects after failover. What steps must finish before reporting the subscription healthy?
15. Give two reasons a subscriber can miss notifications even though the application server never crashed.
16. For cache invalidation, if a `v2` message is lost, how can versions and resync recover consistency?
17. Order-status updates arrive from two different shards. Can you infer business order from Java callback order?
18. Propose a payload contract with `type`, `aggregateId`, `version`, and `occurredAt`. Which field should be generated by an authoritative data store?
19. Why must channel ACLs and key ACLs be configured separately in multi-tenant applications?
20. A notification flow migrates from global to sharded via dual-publishing. What is the duplication risk?
21. In a Redis Cluster with slot migrations, what test confirms the Java client still routes `SPUBLISH` and `SSUBSCRIBE` properly?
22. Which metrics detect hot shards, slow subscribers, and subscription gaps?
23. Why doesn't raising output buffers turn Pub/Sub into a durable queue?
24. Design a configuration-change notification mechanism that tolerates lost messages while recovering exact state from a Redis Hash/DB after reconnect.

**Remember:** **Sharded Pub/Sub (Redis 7.0+)** hashes **channel names to hash slots**, selecting the **slot-owning shard** and scoping message propagation accordingly. Use `SSUBSCRIBE`/`SPUBLISH`/`SUNSUBSCRIBE`, inspect with `PUBSUB SHARDCHANNELS`/`PUBSUB SHARDNUMSUB`, and verify client routing across Cluster resharding and failovers. Global `PUBLISH`/`SUBSCRIBE` is a **separate mechanism**, incompatible with sharded channels. Despite more efficient distribution, Sharded Pub/Sub remains **at-most-once, non-durable, with no ACKs and no replay**: use it only for droppable notifications or alongside a **source-data resync** path; whenever reliable event processing is required, use Redis Streams, an outbox, or an appropriate message broker. In Java, manage subscriber connections per shard, reconnect with backoff, resubscribe, and track subscription health instead of treating an open TCP socket as proof of system synchronization.
