# Delivery Semantics and Storage Limits of Pub/Sub in Redis

## 1. The problem: live notifications vs. persisting events for reprocessing?

In a multi-service Java system, after an order is updated, the application might want to notify dashboards, refresh caches, or alert other instances that state has changed. If all recipients **are online** and notifications only need to appear instantaneously, the **Publish/Subscribe (Pub/Sub)** model is very convenient.

However, if a consumer loses connectivity for a few seconds or a worker stops mid-processing, is the message saved for redelivery? With **standard Redis Pub/Sub**, the answer is **no**. Redis delivers messages to matching subscriptions **active at publish time**; it provides no log, ACK, waiting queue, or replay for subscribers that missed them.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Along the learning path from String, Hash, List, Sorted Set, and Streams to Java clients, understanding these delivery semantics is crucial for picking the right tool.

**Learning objectives:**

1. Describe the roles of publisher, channel, subscriber, pattern subscription, and message flow.
2. Correctly explain **at-most-once**, distinguishing "Redis sent it" from "the application received/processed it successfully".
3. Prove using Redis CLI that **messages are not stored** when no subscriber is present and cannot be re-read after reconnect.
4. Understand the limits of `PUBLISH`, `SUBSCRIBE`, `PSUBSCRIBE`, `PUBSUB`, output buffers, and Redis Cluster.
5. Distinguish Pub/Sub from Redis Streams, Lists, consumer groups, and durable queues.
6. Write Java publishers/subscribers with Jedis, designing reconnects, message IDs, and reconciliation.
7. Choose Pub/Sub for **ephemeral signals**, avoiding using it as the source of truth for mandatory tasks.

> **Core principle:** Redis Pub/Sub is a **live broadcast channel with no history storage**. "PUBLISH succeeded" does not prove business logic completed on the subscriber side.

## 2. Simple architecture: publisher, channel, subscriber

The Pub/Sub model has three components:

- **Publisher:** a client emitting a message to a **channel** via `PUBLISH`.
- **Channel:** a logical channel name, e.g., `demo:pubsub:orders`; this name is not a Redis key holding data.
- **Subscriber:** a client registered to receive messages on a channel via `SUBSCRIBE` or via a pattern using `PSUBSCRIBE`.

```text
         Order service
           Publisher
               |
               | PUBLISH demo:pubsub:orders "order-42:PAID"
               v
       +-----------------------+
       |         Redis         |
       | Channel: orders       |
       | (no event log)        |
       +-----------------------+
          |          |         |
          v          v         v
       Dashboard   Cache A    Audit UI
       subscribed  subscribed subscribed
          |          |         |
       receives    receives   receives

      Service D has not SUBSCRIBEd
               |
               v
     no queued messages waiting
```

A single `PUBLISH` can deliver a message to **multiple subscribers**. Redis Pub/Sub does not pick one subscriber to handle it like work distribution (*competing consumers*). It is a **broadcast to matching subscriptions**.

### 2.1. A channel is not a Redis key

Comparison:

| Property | Redis key | Pub/Sub channel |
| --- | --- | --- |
| Example name | `cache:user:42` | `events:user:42` |
| Has String/Hash/Stream type? | Yes, depending on data | No |
| `GET`/`HGET`? | Reads the key's typed value | Cannot read channel history |
| `EXPIRE`/`TTL`? | Applies to the key | No TTL for "messages in a channel" |
| `PUBLISH`? | Does not update a key's value | Broadcasts directly to the channel |
| Saved in AOF/RDB? | Per persistence policy | Pub/Sub messages **are not stored as a replayable log** |

A Redis key and a channel can share the **exact same string name**, yet they belong to two separate conceptual spaces. In production, use distinct namespaces to prevent confusion.

### 2.2. Pub/Sub is not tied to Redis database index

Pub/Sub messages **are not isolated by `SELECT 0`, `SELECT 1`, etc.** like Redis keys in standalone mode. Clients in different logical databases can exchange messages over the same channel name.

Therefore, if applications share a Redis instance, include environment/service/tenant in the channel name, for example:

```text
dev:shop:orders:changed
staging:shop:orders:changed
prod:shop:orders:changed
```

This is a **naming convention**, not a security mechanism. True permissions must be enforced via ACLs and connection architecture.

## 3. First hands-on lab with two redis-cli windows

Assuming Redis is running in a test environment and the client has Pub/Sub permissions, open two separate terminals.

**Terminal A — subscriber:**

```redis
SUBSCRIBE demo:pubsub:orders
```

Redis returns a subscription confirmation, for example in RESP structure:

```text
["subscribe", "demo:pubsub:orders", 1]
```

The final number is **the number of active subscriptions on the connection**, not the number of queued messages.

**Terminal B — publisher:**

```redis
PUBLISH demo:pubsub:orders "order-42:PAID"
```

**Terminal A** receives the event:

```text
["message", "demo:pubsub:orders", "order-42:PAID"]
```

Terminal B receives an integer representing **the recipient count calculated by Redis at publish time**, typically `1` in a lab with one direct subscriber and no patterns or other clients.

**Important observation:** if terminal A had not subscribed before B published, A **does not receive backfill** for old messages when subscribing later.

### 3.1. Distinguishing subscription confirmation from messages

A `SUBSCRIBE` reply contains:

- Event type `subscribe`.
- Channel name.
- Current subscription count on the connection.

A data delivery reply contains:

- Type `message`.
- Channel name.
- Payload sent by the publisher.

Do not write a client that treats every frame in the subscribed state as a business payload. Java clients should use callbacks corresponding to each event type.

### 3.2. Channels do not need to be pre-created

There is no `CREATE CHANNEL` step. A publisher can call:

```redis
PUBLISH demo:pubsub:new-channel "hello"
```

even if nobody is subscribed yet. Redis does not create a key/queue for the channel and leaves no backlog for later subscribers to retrieve.

## 4. Delivery semantics: what does "at-most-once" actually mean?

Redis describes standard Pub/Sub with **at-most-once delivery semantics**: a message is emitted to matching subscriptions, with **no redelivery mechanism** if a subscriber fails to receive it due to network loss or processing failure.

For a given subscription path:

- Redis does not wait for the application to acknowledge processing.
- Redis does not store messages in a retry queue for offline subscribers.
- Redis provides no consumer offsets or pending entries.
- Redis provides no command to re-fetch a missed message.

### 4.1. Do not confuse at-most-once with "every subscriber guarantees receiving once"

"At-most-once" is **not** a guarantee of "guaranteed delivery exactly once" (*exactly-once*). The following situations still occur:

| Situation | Standard Redis Pub/Sub |
| --- | --- |
| Subscriber subscribed and connection healthy | Redis attempts to send message per subscription |
| Subscriber not yet subscribed | No waiting messages; missed |
| Subscriber disconnected during publish | No automatic replay |
| Subscriber receives but callback fails | Redis receives no ACK to resend |
| Subscriber reconnects 30 seconds later | Receives only new messages after re-subscribing |
| Publisher retries because unsure if PUBLISH ran | Can produce **two identical publishes** |
| One subscriber listens to matching channel and pattern | Can receive **multiple deliveries** for the same publish |

The last point is crucial: a single client can subscribe to **multiple matching routes**. Hence, do not interpret at-most-once as "a payload can never appear twice in the application".

### 4.2. Three distinct levels of "success"

```text
1. Publisher sends PUBLISH, Redis executes the command.
                |
                v
2. Redis writes data into the subscriber's outbound path.
                |
                v
3. Subscriber app receives, parses, processes, commits DB.
```

`PUBLISH` **does not confirm step 3**.

Even when the server reports sending to one subscriber, that subscriber may:

- Lose TCP immediately afterward.
- Crash mid-processing.
- Fail parsing due to schema changes.
- Fail an external service call.
- Fail a database write.
- Drop the message due to buggy filtering logic.

If you need to know "an order was successfully processed by the billing worker", use a **protocol with ACKs/processing state at the proper layer**, not `PUBLISH` replies.

### 4.3. Defining "message lost" from the application perspective

A message can be counted as sent by Redis yet **fail to produce the intended side effect**. In business terms, it is still a **missed or failed notification**. Redis Pub/Sub has no information to fix that outcome on its own.

Do not promise an SLA stating "once published, subscribers are guaranteed to update cache/DB" without a reconciliation mechanism.

## 5. Key lab: Pub/Sub stores no history

This experiment helps solidify storage limits through direct observation.

### 5.1. Publish when no subscriber exists

Ensure **no client** is running `SUBSCRIBE` or `PSUBSCRIBE` matching this channel in the lab.

**Terminal B:**

```redis
PUBLISH demo:pubsub:no-replay "event-before-subscribe"
```

With no matching subscribers, the output is typically:

```text
(integer) 0
```

Then in **Terminal A**:

```redis
SUBSCRIBE demo:pubsub:no-replay
```

**Expectation:** A receives only the subscribe confirmation and **does not receive** the `event-before-subscribe` payload.

### 5.2. Publish after subscriber is ready

In Terminal B:

```redis
PUBLISH demo:pubsub:no-replay "event-after-subscribe"
```

Now A receives `event-after-subscribe`. Both messages used the same channel, yet only the message published **while the subscriber was subscribed** had a chance to reach A.

### 5.3. Disconnect then re-subscribe

1. Close Terminal A or send `UNSUBSCRIBE`/disconnect cleanly.
2. In B, publish a message `during-disconnect`.
3. Reopen A and re-subscribe to the channel.
4. In B, publish `after-reconnect`.

**Expectation:** A has no way via `SUBSCRIBE` to ask Redis to replay `during-disconnect`; A only receives messages published after re-subscribing.

### 5.4. No replay commands exist

Redis Pub/Sub has no equivalents to:

- Streams `XRANGE` to read history by ID.
- `XREAD` to resume from an offset.
- `XREADGROUP` and `XACK` to distribute and acknowledge work.
- Pending Entries List (*PEL*) to reclaim jobs from dead workers.

Therefore, **never attempt to "replay" by re-sending `SUBSCRIBE`**. It only re-registers the subscription and retrieves no prior messages.

## 6. What does PUBLISH return and not return?

Syntax:

```redis
PUBLISH channel message
```

Example:

```redis
PUBLISH demo:pubsub:orders "{\"orderId\":\"o42\",\"status\":\"PAID\"}"
```

The return value is **the number of subscribers Redis reports sending the message to**, calculated according to Redis's rules for the running node/deployment topology.

That value is **not**:

- The number of orders updated.
- The number of services that finished processing.
- The number of successful database writes.
- The number of messages stored for later.
- A business ACK from the application.
- A guarantee that the publisher sees every subscriber across all of Redis Cluster.

### 6.1. Why not treat PUBLISH count as an ACK?

Suppose `PUBLISH` returns `3` because three subscriptions match. Subscriber 1 parses fine, subscriber 2 hits a database error, and subscriber 3 crashes right after receiving. Redis still has no mechanism to tell the publisher "only 1/3 succeeded in business processing".

If a service needs an ACK, design an **application-level reply message** or, better suited for retryable work distribution, switch to Redis Streams or a message broker with delivery state.

### 6.2. In Redis Cluster, the return value is not a global sum

With **standard Pub/Sub on Redis Cluster**, messages can be forwarded across the cluster to clients subscribed on other nodes. However, the `PUBLISH` return count in cluster **counts only subscriber clients connected to the same node as the publishing client** per Redis's cluster semantics.

Thus, even the question "how many clients across the cluster actually received it?" **cannot be answered from a single `PUBLISH` return value**.

### 6.3. When subscribers have overlapping subscriptions

A client subscribed directly to a channel **and** to a matching pattern can receive two logical callbacks for the same publish. Do not treat the publisher's count as unique clients or business processing executions.

## 7. SUBSCRIBE, UNSUBSCRIBE, and connection state

Basic commands:

```redis
SUBSCRIBE channel1 [channel2 ...]
UNSUBSCRIBE [channel1 [channel2 ...]]
```

Example:

```redis
SUBSCRIBE demo:pubsub:orders demo:pubsub:payments
```

Redis confirms each channel individually. On a single connection, a subscriber can hold multiple subscriptions.

### 7.1. SUBSCRIBE is a message-receiving state, not a GET

`SUBSCRIBE` does not return one payload and exit. The client enters a state of **waiting and receiving continuously** until unsubscribing or disconnecting.

Under **RESP2**, a connection in the subscribed state is restricted in which commands it may send (such as subscription management, `PING`, and certain control commands). Under **RESP3**, the server supports sending additional commands while subscribed, though exact capabilities depend on the client.

In real Java applications, use a **dedicated connection for subscribers**, rather than reusing the same connection for other business requests/transactions.

### 7.2. UNSUBSCRIBE does not delete stored messages

There is no message backlog to clear. `UNSUBSCRIBE` merely **cancels the subscription**. Upon re-subscribing, the subscriber has no offset to resume from the missed stretch.

### 7.3. Reconnects require re-subscribing

When a TCP connection drops, subscriptions on the old connection cease to be valid. The Java client layer must:

1. Detect disconnect/error.
2. Recreate the connection with bounded backoff.
3. Re-issue `SUBSCRIBE` or `PSUBSCRIBE`.
4. Restart health checks and processing sessions.
5. If business rules require, **reconcile state** from the primary data source.

Reconnecting restores receipt of **future messages**; it does not recover notifications sent while offline.

## 8. PSUBSCRIBE: pattern subscriptions and duplicate messages

Redis supports pattern subscriptions:

```redis
PSUBSCRIBE demo:pubsub:order:*
```

Syntax:

```text
PSUBSCRIBE pattern [pattern ...]
PUNSUBSCRIBE [pattern [pattern ...]]
```

Patterns use glob wildcard syntax such as `*`, `?`, and character sets in `[]`. For instance, `demo:pubsub:order:*` can match:

```text
demo:pubsub:order:created
demo:pubsub:order:paid
demo:pubsub:order:cancelled
```

### 8.1. Pattern replies differ from channel replies

When receiving via `PSUBSCRIBE`, Redis reports a logical structure:

```text
["pmessage", "demo:pubsub:order:*",
             "demo:pubsub:order:paid",
             "order-42"]
```

Where:

- `pmessage` is the pattern-delivery type.
- The second field is the matched **pattern**.
- The third field is the **actual channel** published to.
- The last field is the payload.

When received via direct `SUBSCRIBE`, the type is `message` and there is no pattern field.

### 8.2. One publisher, multiple callbacks on the same subscriber

If a single connection simultaneously holds:

```redis
SUBSCRIBE demo:pubsub:order:paid
PSUBSCRIBE demo:pubsub:order:*
```

then publishing to `demo:pubsub:order:paid` can deliver to that same connection:

```text
message:  channel=demo:pubsub:order:paid
pmessage: pattern=demo:pubsub:order:*,
          channel=demo:pubsub:order:paid
```

A subscriber holding **multiple overlapping patterns** can also receive multiple `pmessage` frames. This is **duplicate delivery across subscription routes**, not Redis storing and retrying a message.

If the application requires at most one side effect per event, either:

- Avoid overlapping subscriptions; and/or
- Include `eventId` in the payload and handle idempotently on the consumer.

### 8.3. Patterns do not alter storage semantics

`PSUBSCRIBE` selects multiple channels; it **does not** create a log, backlog, or replay. Offline subscribers still miss pattern-matching messages published during their absence.

## 9. PUBSUB: inspecting subscription state, not history

Redis provides administration/observability commands:

```redis
PUBSUB CHANNELS [pattern]
PUBSUB NUMSUB [channel ...]
PUBSUB NUMPAT
```

Meaning:

| Command | Provides | Does not provide |
| --- | --- | --- |
| `PUBSUB CHANNELS` | List of channels with matching **direct subscriptions** | List of all channels ever published to |
| `PUBSUB NUMSUB ch1 ch2` | Direct subscription count for queried channels | Pattern subscribers; ACKs |
| `PUBSUB NUMPAT` | Pattern subscription count on the queried server/node | App count or processed event count |
| `PUBLISH` | Sends message and returns Redis-calculated count | History, offset, completion status |

### 9.1. CHANNELS is not a key catalog

Without subscribers, a channel will not appear in `PUBSUB CHANNELS` even after thousands of `PUBLISH` calls to that name. Redis does not create a permanent catalog entry for every channel ever used.

### 9.2. NUMSUB does not count pattern subscriptions

A client subscribed only to:

```redis
PSUBSCRIBE demo:pubsub:order:*
```

does not increase `PUBSUB NUMSUB demo:pubsub:order:paid`, because `NUMSUB` **excludes pattern subscribers** from a channel's direct subscriber count.

Do not use `NUMSUB=0` to conclude "nobody can receive this message" when pattern matching may be active.

### 9.3. Metrics in Cluster are node-scoped

In Redis Cluster, standard `PUBSUB` introspection commands primarily reflect **clients connected to that specific node**. Do not treat a single-node observation as the system-wide subscriber count.

Subscriber connections may land on different nodes, and when topology changes, clients may reconnect elsewhere. Dashboards must state the **collection scope** clearly rather than reporting cluster-wide numbers from one node.

## 10. Slow subscribers, output buffers, and message-loss risk

A Pub/Sub subscriber can receive messages slower than publishers emit them. Redis may have to hold **unsent data in the connection's output buffer**. However, this is a **temporary transport buffer**, not a durable message queue with offsets.

```text
             Publisher 10000 msg/s
                       |
                       v
                    Redis
                       |
           Client output buffer grows
                       |
       Subscriber reads only 100 msg/s
                       |
              Buffer hits limit
                       |
             Redis drops connection
                       |
      Messages missed; reconnect does not replay
```

Redis has client buffer limit settings, including policies for Pub/Sub clients, typically via `client-output-buffer-limit`. When applicable limits are exceeded, Redis can **disconnect the subscriber** to protect server resources.

### 10.1. Why not raise the buffer infinitely?

Increasing the buffer may reduce disconnects during brief traffic bursts, but:

- Consumes Redis RAM.
- Does not solve a persistently slow subscriber long-term.
- Provides no ACK or persistence.
- On process/network failure, undelivered data still does not replay.
- Lets a single connection jeopardize server stability.

Primary fixes include optimizing consumers, shortening callbacks, rate-limiting publishers, sharding workloads, or switching to a persistent broker if needed.

### 10.2. "In the socket" does not mean "completed"

Even after Redis places a message into the buffer or the OS receives bytes, the application may not have processed it yet. There is no Pub/Sub ACK to confirm end-to-end completion.

### 10.3. Pub/Sub provides no durable backpressure

A durable queue can store a backlog while a consumer is slow, allowing the consumer to catch up within retention and resource limits. Redis Pub/Sub does not automatically turn unprocessed messages into a safe queue. If publish rates continuously outpace receive capacity, the design must accept **losing notifications** or switch technologies.

## 11. Message ordering: what scope can you rely on?

For a live subscription on a single connection, Redis processes publish commands in server execution order and sends matching messages in that order along the active connection.

However, do not stretch this property into broader guarantees:

- **No built-in sequence number** in Pub/Sub payloads.
- **No offset** to prove a consumer received everything continuously without gaps.
- **No total order across all channels, nodes, services, and external flows** guaranteed at the business layer.
- When multiple publishers run on different connections, Redis execution order may **differ from event origination order at the sources**.
- When a subscriber reconnects, there is no way to ask "start from message N+1".
- When a subscriber has overlapping pattern/direct subscriptions, callback ordering and counts must be understood according to the actual subscriptions.

### 11.1. Carry your own eventId, version, and business timestamp

Suggested JSON payload:

```json
{
  "eventId": "evt-01j9abc",
  "type": "order_status_changed",
  "orderId": "o42",
  "version": 8,
  "occurredAt": "2026-11-29T10:00:00+07:00",
  "status": "PAID"
}
```

`eventId` identifies duplicates caused by retries/patterns; `version` checks whether incoming data is fresher than current state; `occurredAt` is source-supplied metadata and not an absolute synchronized clock across services.

These fields **do not turn Pub/Sub into a log**. They merely help the application reconcile when authoritative data remains stored elsewhere.

## 12. Redis Cluster: ordinary Pub/Sub and Sharded Pub/Sub

Redis Cluster has two models to distinguish:

1. **Ordinary Pub/Sub** with `PUBLISH`/`SUBSCRIBE`/`PSUBSCRIBE`.
2. **Sharded Pub/Sub** (Redis 7.0+) with `SPUBLISH`/`SSUBSCRIBE`/`SUNSUBSCRIBE`.

### 12.1. Ordinary Pub/Sub in Cluster

In ordinary Pub/Sub, messages are distributed across the cluster so matching subscribers receive them even when connected to different nodes.

Ordinary channel names **are not constrained like multi-slot Redis keys** in `MGET` or Lua. This is a broadcast communication model and does not necessarily co-locate messages with a data key of the same name.

However, Pub/Sub traffic can create **inter-node communication overhead** when message volume is high.

### 12.2. Sharded Pub/Sub maps channels to hash slots

Sharded Pub/Sub was introduced in Redis 7.0 to **narrow message propagation scope** in Cluster. A **shard channel** name maps to a hash slot; messages propagate within the corresponding shard rather than broadcasting cluster-wide as in the ordinary mechanism.

Example:

```redis
SSUBSCRIBE demo:shard:{tenant42}:updates
```

On the publisher terminal, use:

```redis
SPUBLISH demo:shard:{tenant42}:updates "changed"
```

These commands are **not drop-in replacements** for `PUBLISH`/`SUBSCRIBE`. An ordinary subscriber on the same channel name is not automatically equivalent to a shard subscriber.

Sharded Pub/Sub is still **Pub/Sub with no backlog**, no ACKs, and no replay after disconnect.

### 12.3. Slot rules and routing of shard channels

Sharded Pub/Sub uses slots to determine which shard serves the channel. Cluster-aware clients must connect/route to a node in the appropriate shard. In Cluster, nodes belonging to the relevant shard can serve subscriptions per Redis rules; do not send `SPUBLISH` to an arbitrary node expecting ordinary `PUBLISH` behavior if the client does not handle routing.

Additional introspection tools exist:

```redis
PUBSUB SHARDCHANNELS [pattern]
PUBSUB SHARDNUMSUB [shardchannel ...]
```

When deploying, check the semantics of these metrics for your Redis version and queried node/shard scope; likewise, never interpret them as business ACKs.

### 12.4. Hash tags for shard channels serve a different purpose than key transaction hash tags

```text
Redis key:
  prod:shop:{order42}:status

Shard channel:
  prod:shop:notice:{order42}:changed
```

Both names share tag `order42` and hash to the same slot, convenient when placing notifications near related data. However, this **does not create an atomic transaction between SET and SPUBLISH** the way a durable outbox works.

Choose shard channels based on subscriber/traffic distribution rather than blindly copying key structures without evaluating routing and hot slots.

## 13. Keyspace notifications are also non-durable notifications

Redis has **keyspace notifications**: emitting notifications when certain operations occur on Redis keys, such as deletion, expiration, or modification. They typically use channels like:

```text
__keyspace@0__:demo:key
__keyevent@0__:expired
```

Configure `notify-keyspace-events` to enable desired event groups. Example in a **standalone lab environment**:

```redis
CONFIG SET notify-keyspace-events Ex
PSUBSCRIBE "__keyevent@0__:expired"
```

Explanation:

- `E` enables **keyevent** notifications.
- `x` enables **expired** events.
- Other event groups have their own flags; do not turn everything on without evaluating load and requirements.
- On managed systems, `CONFIG SET` may be restricted; never alter production configuration just for learning.

In another terminal:

```redis
SET demo:pubsub:ttl-key "value" EX 2
```

If the subscriber is active and the key actually expires, it may receive an `expired` event. The timing of `expired` **is not guaranteed to hit the exact millisecond TTL reaches 0**; Redis uses specific expiration detection/cleanup mechanisms.

### 13.1. Keyspace notifications are not durable change data capture

- No history stored when subscribers are offline.
- No ACKs.
- No guarantee events arrive at exact millisecond deadlines.
- Can increase load when many event groups are enabled.
- In Redis Cluster, you must understand node-level emission scope and subscribe/observe accordingly.
- Does not replace a database change log or transactional outbox.

If using keyspace events to invalidate caches in another application, pair them with TTLs, versions, or state re-checks to limit the impact of missed notifications.

## 14. Comparing Redis Pub/Sub, Redis Streams, and Lists

| Criterion | Redis Pub/Sub | Redis Streams | Redis List |
| --- | --- | --- | --- |
| Purpose | Broadcast **live notifications** to subscribers | ID-ordered entry log, replayable and group-processable | Simple queue / deque |
| When no consumer exists | Messages are not saved for later | Entries remain until trimmed/deleted/TTL/eviction | Items remain in List until popped/deleted |
| Re-reading | **No** | Possible via `XRANGE`/`XREAD` while entries exist | No log offset; popped items leave List |
| Message ID | No built-in log ID | Stream ID like `milliseconds-sequence` | No built-in ID by default |
| Processing ACK | None | `XACK` in consumer groups | Must design manually if needed |
| Pending / reclaim | None | PEL, `XPENDING`, `XAUTOCLAIM`/`XCLAIM` | Must design separately |
| Work distribution across workers | Broadcast; every matching subscriber can receive | Consumer groups distribute entries within the group | Pop can share work; reliable patterns are more complex |
| Replay after offline | No | Yes if entries remain and proper cursor is used | Can pop remaining items in List |
| Durability | No Pub/Sub history retained | Depends on persistence, replication, retention, failover | Depends on key persistence and retention |
| Exactly-once | Not by default | Not by default; requires business idempotency/transactions | Not by default |

### 14.1. When to choose Pub/Sub?

Suitable:

- Real-time page refreshes where missed notifications still have polling/version fallbacks.
- Signaling "data changed" so consumers **read current state** from the source of truth.
- Cache invalidation signals **backed by TTL, reconciliation, or version checks**.
- Broadcasting ephemeral/liveness state where stale events have no value.
- Fast UI update triggers, not ACK-based workflows.

Unsuitable when:

- Every payment event must be processed.
- Offline workers must receive backlogged jobs.
- Retries/ACKs and error history are required.
- Replay is needed to rebuild state.
- Legal/financial audit or reconciliation is required.
- Messages involve orders/money where missing one breaks consistency.

### 14.2. Do Streams solve everything?

Redis Streams add entry persistence, ID-based reading, and consumer groups with ACKs; yet they **do not automatically give exactly-once or absolute durability**. You must consider:

- AOF/RDB, replication/failover.
- Retention, trimming, TTL/eviction.
- Pending handling, claiming, and retries.
- Consumer idempotency.
- Atomicity between Redis and the business database.

Do not switch to Streams and assume all risks vanish. Design end-to-end delivery guarantees for your exact requirements.

## 15. "Notify + fetch" pattern: using Pub/Sub as a signal

A pragmatic architecture **does not put the entire truth into Pub/Sub messages**, instead emitting only "state changed". The real data lives in a versioned database or Redis key.

```text
    Order service
       |
       | 1. Commit new state in source of truth
       v
  DB/State Store (order42 version 8)
       |
       | 2. PUBLISH hint "order42 changed v8"
       v
    Redis Pub/Sub
       |
       v
  Dashboard subscriber
       |
       | 3. Fetch current record from API/DB/Redis
       v
  Display latest version
```

### 15.1. Why does this model tolerate missed notifications better?

If the dashboard misses the version 8 notification:

- Periodic refreshes can pick up the new version.
- Subsequent API requests can check the server version.
- Upon reconnecting, the client proactively syncs a snapshot.
- Caches with TTLs or version-check rules gradually self-heal.

If the message were the **sole source of data** containing changes saved nowhere else, losing it would prevent the application from recovering state.

### 15.2. Messages can be lost between commit and publish

A gap still remains:

```text
DB Commit succeeds
       |
       x  Service crashes before PUBLISH
       |
No notification emitted
```

If the notification is strictly a **hint**, the application can tolerate this via alternative sync paths. If the event **must be emitted** after commit, consider a **transactional outbox** storing the event in the same database transaction and handing it to a retryable publisher/broker.

Redis Pub/Sub has no automatic distributed transactions with PostgreSQL or payment services.

### 15.3. Versions prevent overwriting newer data with stale data

For instance, a client holds order version 9 but receives a delayed version 8 notification from a slow path. Never overwrite UI/cache with older state. Compare versions, discard stale notices, or fetch the latest record.

This handles **application-side processing order**; it does not provide replay for missed events.

## 16. Java with Jedis: subscriber and publisher

Jedis is a popular Redis client for Java. Different Jedis versions provide specific connection/cluster APIs, but `JedisPubSub` and `subscribe` for ordinary Pub/Sub make a suitable learning example.

### 16.1. Long-running subscriber

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class OrderNotificationSubscriber {
    public static void main(String[] args) {
        String channel = "demo:pubsub:orders";

        JedisPubSub listener = new JedisPubSub() {
            @Override
            public void onMessage(String receivedChannel, String message) {
                System.out.println(
                    "channel=" + receivedChannel + ", data=" + message
                );

                // Demo: log only, DO NOT treat this as an ACK.
                // In real apps, parse JSON, validate schema,
                // process idempotently, and offload slow work
                // from the message receive callback.
            }

            @Override
            public void onSubscribe(String receivedChannel, int count) {
                System.out.println(
                    "subscribed=" + receivedChannel + ", total=" + count
                );
            }
        };

        // subscribe() blocks until unsubscribed or connection closes.
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.subscribe(listener, channel);
        }
    }
}
```

### 16.2. Publisher in another process

```java
import redis.clients.jedis.Jedis;

public final class OrderNotificationPublisher {
    public static void main(String[] args) {
        String channel = "demo:pubsub:orders";
        String payload = """
            {"eventId":"evt-001","orderId":"o42",
             "type":"order_status_changed","version":8}
            """;

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            long sent = jedis.publish(channel, payload);
            System.out.println("Redis publish count = " + sent);
        }
    }
}
```

`"""` is a Java text block (Java 15+). On older Java projects, use escaped strings or a JSON serializer.

**Condition to reproduce:** start the subscriber first, wait for `onSubscribe` confirmation, then run the publisher. If you run the publisher first, the subscriber will **not receive backfill**.

### 16.3. Why must a subscriber have a dedicated connection?

`jedis.subscribe(...)` typically **blocks the calling thread** until unsubscribed or disconnected. Uncontrolled reuse of the same connection to run `GET` or `SET` from other threads violates the client's connection model.

Production should use:
- A subscriber component with its own dedicated connection.
- A separate client/pool for request/response commands.
- Clear thread lifecycle and shutdown handling.
- Bounded reconnect/backoff.
- Callbacks free of indefinitely slow work on the receive thread.
- Metrics for connections, messages received, decode errors, and processing latency.

### 16.4. Do not swallow exceptions and pretend data was received

`onMessage` is invoked when the client receives a payload. It is **not** invoked for messages lost during a disconnect. Thus you cannot count callbacks after reconnect to infer "how many messages the publisher emitted in total".

If a callback throws an exception, connection handling depends on the library/version. Catch decode errors, log safely, and model application error state explicitly.

## 17. Java: reconnect and subscriber lifecycle

A design can use a dedicated connection loop. The code below is merely an **illustrative skeleton** explaining the lifecycle; it does not replace a full reconnect/auth implementation.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class ReconnectingSubscriber {
    private final AtomicBoolean running = new AtomicBoolean(true);

    public void runForever() {
        long backoffMillis = 500;

        while (running.get()) {
            try (Jedis jedis = new Jedis("localhost", 6379)) {
                JedisPubSub listener = new JedisPubSub() {
                    @Override
                    public void onMessage(String channel, String message) {
                        // Do not run long blocking I/O in callback.
                        System.out.println(channel + ": " + message);
                    }
                };

                jedis.subscribe(listener, "demo:pubsub:orders");
                backoffMillis = 500;
            } catch (Exception error) {
                if (!running.get()) {
                    break;
                }
                System.err.println("subscriber disconnected: " + error);
            }

            if (!running.get()) {
                break;
            }

            try {
                Thread.sleep(backoffMillis);
            } catch (InterruptedException interruption) {
                Thread.currentThread().interrupt();
                break;
            }
            backoffMillis = Math.min(backoffMillis * 2, 30000);
        }
    }

    public void stop() {
        running.set(false);
        // Production: also close connection or unsubscribe
        // to break out of blocking subscribe(), not just flip flag.
    }
}
```

### 17.1. Parts to complete for real usage

The illustrative skeleton still leaves gaps to address in production apps:

- Shutdown must **close the active connection** or call `unsubscribe` to unblock the waiting call.
- After every re-subscription, **fetch/reconcile state** if notifications affect consistency.
- A live connection receiving no messages does not prove the publisher stopped working.
- Combine with heartbeats/health checks and state verification capabilities.
- Avoid all instances reconnecting simultaneously via exponential backoff with jitter.
- On Cluster, use appropriate topology-aware APIs; a single `localhost` connection is demo-only.

### 17.2. No resume cursor on reconnect

Redis Streams have cursor IDs; Pub/Sub **does not**. The loop above restores receiving **new messages**, but **has no idea which events were missed**. If the service must compute over every event, choose a replayable log/broker rather than piling on reconnect logic.

## 18. High-load design: avoiding slow callbacks

A slow subscriber can cause message accumulation in buffers and eventual disconnection.

A safer pattern for non-critical notifications:

```text
Redis connection reader
         |
         v
   BOUNDED internal queue
         |
         v
 Fast worker thread processing,
 clear error logs/metrics
```

However, **an in-memory internal queue is not durable either**. If the process crashes, messages sitting in the internal queue are lost. That may be acceptable for dashboard refreshes; it is unacceptable for payment events that must finish.

### 18.1. Overload strategies

Options for hint-only notifications:

- **Coalescing:** multiple "order42 changed" notices merge into a single fetch for the latest record.
- **Bounded queue:** cap queued notifications; when full, increment a metric and trigger a resync.
- **Rate limiting:** reduce emitting overly chatty updates, publishing only meaningful changes.
- **Snapshot polling:** periodically fetch source state instead of trusting every notification arrives.

If dropping a single notification is unacceptable, "drop on queue full" is invalid; use a durable queue/log with redelivery.

### 18.2. Do not create unbounded per-event channels

Channels are logical names; an application could inadvertently generate hundreds of thousands of complex subscriptions/channel patterns per user or device. Even though Redis stores no history per channel, subscriptions and pattern matching consume resources. Size namespaces, connections, and permissions to realistic scale.

## 19. Pub/Sub security and Redis ACLs

Channels can carry sensitive events even without being persisted as logs in Redis:

```json
{
  "orderId": "o42",
  "customerId": "u42",
  "status": "PAID"
}
```

A client permitted to subscribe can observe every message on matching channels. Enforce permissions via Redis ACLs, which support **channel access rules** for Pub/Sub in supported versions. Never rely on a `prod:` prefix or channel naming as an automatic security barrier.

### 19.1. Do not send secrets in payloads

Avoid putting passwords, tokens, full payment details, or unnecessary PII into Pub/Sub. Messages may be received by many clients, buffered temporarily, printed in application logs, or exposed by loose access configs.

When notifying, typically send only:

- `eventId`.
- `entityId`.
- `version`.
- `type`.
- Minimal non-sensitive metadata.

Consumers call authorized APIs to fetch detailed content if needed.

### 19.2. Pattern subscriptions can widen listening scope

`PSUBSCRIBE prod:shop:*` can capture more channels than expected. In multi-tenant deployments, never grant arbitrary clients an unchecked broad pattern covering every tenant.

### 19.3. Channel naming and untrusted input

Never build channel names by concatenating unvalidated user input. Define encoding/validation rules for tenant IDs, user IDs, and partitions. When using sharded Pub/Sub with hash tags, validate `{`/`}` braces to prevent unintended routing.

## 20. Delivery testing: mandatory test cases

An integration test requires multiple independent connections, real network connections, or a lab Redis instance—not just mocking `publish()`.

| Scenario | Setup | Outcome to verify |
| --- | --- | --- |
| Subscriber registers first | A subscribes, waits for ACK; B publishes | A receives callback for new message |
| No subscribers | Publish before subscribe | No backlog; later subscriber gets no old messages |
| Subscriber disconnects | A disconnects, B publishes, A reconnects | No replay of missed messages |
| Multiple subscribers | A and C subscribe, B publishes | Every active matching subscription can receive |
| Pattern subscription | A runs `PSUBSCRIBE order:*` | Receives `pmessage` with right pattern/channel |
| Overlapping subscriptions | A subscribes directly and via matching pattern | Multiple deliveries possible for same payload |
| Publisher retry | Publish, simulate lost reply, retry | No built-in deduplication by eventId |
| Consumer callback error | Callback intentionally throws in lab | No server-side ACK/retry |
| Slow consumer | Slow callback, controlled burst publish | Observe buffers, disconnects, loss risk |
| Redis restart/failover | Test in isolated lab without impacting users | Subscriber reconnects; old messages not restored |
| Multi-node Cluster | Subscribers on different nodes | Verify forwarding; don't infer cluster total from PUBLISH count |
| Sharded Pub/Sub | `SSUBSCRIBE`/`SPUBLISH` | Shard routing works, still no replay |

### 20.1. Proper testing rules

- Wait for **subscribe ACK** before publishing in positive-delivery tests.
- Include unique `eventId` values in payloads to distinguish test attempts.
- Use timeouts when awaiting callbacks, without treating a timeout as proof Redis always drops messages.
- Separate **Redis execution result** from **application processing completion**.
- Do not rely on arbitrary Java thread scheduling order for assertions.
- Clean up connections/subscriptions after tests so leftover subscribers don't skew `PUBLISH` counts.

### 20.2. Test suites cannot prove "zero message loss"

Even running a million messages with 100% arrival **does not alter the at-most-once semantics** of Pub/Sub. Design for the failure cases described above rather than turning a healthy-lab benchmark into a durability guarantee.

## 21. SLA-based architecture selection guide

Decide by asking **"what happens if a message is lost?"**:

| Business requirement | Appropriate approach |
| --- | --- |
| Refresh badge or dashboard; missed message can be refreshed | Pub/Sub with polling/fetch fallback |
| Signal cache entry changed, where TTL/version can self-correct | Pub/Sub as hint, keep authoritative state source |
| All payment events must reprocess after crash | Redis Streams with retention/consumer groups or suitable durable broker |
| Tasks needing load-shared workers and ACKs | Streams/groups or ACK-capable queue |
| Replay history to rebuild read models | Streams/durable event log, or dedicated broker |
| Real-time view counts where exactness isn't required | Can combine Pub/Sub signal with separate counter/aggregation |
| Orders must stay synced with DB commits | Transactional outbox, workflow/orchestration, not PUBLISH alone |
| Cross-service communication requiring exactly-once business effect | Design idempotency, transactions, source of truth, and reconciliation |

### 21.1. Difference between a "notification" and a "work item"

A **notification** usually says "state changed, check when appropriate". Missing one is acceptable if the client eventually fetches state.

A **work item** says "perform a mandatory action, e.g., charge card / send invoice". If a worker misses it, consequences can be severe. Work items need a **durable queue/log** and an explicit failure strategy.

Never design mandatory work items with `PUBLISH` merely because the syntax is simple.

## 22. Common misconceptions

| Misconception | Consequence | Correct understanding |
| --- | --- | --- |
| `PUBLISH` returning 1 means a worker finished | Tasks lost when callbacks fail | Just the Redis-counted recipient count, not an ACK |
| With no subscribers, messages are held | Data is never processed | Pub/Sub keeps no backlog |
| Reconnecting receives old missed messages | Unnoticed stale/lost state | Reconnecting receives only new messages |
| `SUBSCRIBE` is equivalent to `XREAD` | No offset or replay | Streams use cursors; Pub/Sub does not |
| One publish goes to only one worker | Every worker processes it | Pub/Sub broadcasts to all matching subscribers |
| At-most-once means payloads never repeat | Duplicate side effects on patterns/retries | Multiple deliveries can arise from overlapping subscriptions or republishes |
| `PSUBSCRIBE` makes delivery durable | Messages lost while offline | Patterns only select channels |
| `PUBSUB CHANNELS` lists all channels ever used | Wrong conclusions about historical traffic | Inspects only channels with active direct subscriptions |
| `PUBSUB NUMSUB` includes patterns | Wrong subscriber stats | NUMSUB excludes patterns |
| Cluster `PUBLISH` count is system-wide total | Incorrect reporting | Count scope is node-local |
| Pub/Sub channel is a key | Trying GET/TTL to read queue | Channels store no key/value data |
| Messages in a channel have a TTL | Broken retention design | No message history exists to attach a TTL to |
| Redis persistence saves Pub/Sub for replay | Messages still lost on restart | AOF/RDB do not turn Pub/Sub into Streams |
| Raising buffers prevents any message loss | Out-of-memory / disconnects | Buffers only assist temporary transport |
| Script/transaction with PUBLISH secures external DB | Broken cross-system atomicity | Requires outbox/Saga/proper transactions |
| Sharded Pub/Sub has ACKs and replay | Misjudging Redis 7+ feature | Sharding narrows propagation scope; adds no history |
| Keyspace notifications are a durable change log | Events missed while offline | Also built on ephemeral notifications |
| Tenant-prefixed channel names are secure | Clients without ACLs can eavesdrop | Enforce Redis ACLs and app authorization |
| Cache invalidation depends solely on Pub/Sub | Stale caches after missed messages | Use TTLs/versions and reconnect reconciliation |

## 23. Comprehensive Redis CLI exercises

Every exercise uses `demo:pubsub:lab:*` channels on a lab Redis instance. **Never change production configuration** when running them.

### Exercise 1 — Direct subscriber

Terminal A:

```redis
SUBSCRIBE demo:pubsub:lab:orders
```

Terminal B:

```redis
PUBLISH demo:pubsub:lab:orders "order-100-created"
```

**Expectation:** A receives `message` and payload. B receives a reply with the counted subscriber total, not business completion count.

### Exercise 2 — No subscribers

Close A and ensure no matching subscribers/patterns remain. B:

```redis
PUBLISH demo:pubsub:lab:no-one "before"
```

Then A subscribes:

```redis
SUBSCRIBE demo:pubsub:lab:no-one
```

**Expectation:** `before` is not replayed.

### Exercise 3 — Disconnection

A subscribes, then close A; B:

```redis
PUBLISH demo:pubsub:lab:no-one "during-disconnect"
```

Reopen A and subscribe; B:

```redis
PUBLISH demo:pubsub:lab:no-one "after-reconnect"
```

**Expectation:** A only has a chance to receive `after-reconnect`.

### Exercise 4 — Both subscribers receive

A and C both subscribe:

```redis
SUBSCRIBE demo:pubsub:lab:broadcast
```

B:

```redis
PUBLISH demo:pubsub:lab:broadcast "refresh-ui"
```

**Expectation:** both A and C receive while connected cleanly. There is no built-in mechanism to pick only one worker.

### Exercise 5 — Pattern subscription

A:

```redis
PSUBSCRIBE demo:pubsub:lab:order:*
```

B:

```redis
PUBLISH demo:pubsub:lab:order:paid "o42"
PUBLISH demo:pubsub:lab:order:cancelled "o43"
```

**Expectation:** A receives two `pmessage` frames containing both the pattern and the actual channel.

### Exercise 6 — Overlapping channel and pattern

On **the same connection** A, subscribe to channel `demo:pubsub:lab:order:paid` and pattern `demo:pubsub:lab:order:*`. B publishes a message to the paid channel.

**Expectation:** A can receive both `message` and `pmessage` for the same payload. Applications must guard against duplicate side effects.

### Exercise 7 — Inspecting subscription metadata

In terminal B (not the connection blocked in `SUBSCRIBE`):

```redis
PUBSUB CHANNELS demo:pubsub:lab:*
PUBSUB NUMSUB demo:pubsub:lab:orders demo:pubsub:lab:broadcast
PUBSUB NUMPAT
```

**Expectation:** observe current subscription state. Note `NUMSUB` excludes pattern subscribers and channels are not permanently stored.

### Exercise 8 — Publishers have no replay API

After A disconnects and B publishes three messages, try finding a Pub/Sub command equivalent to:

```text
"read all messages since event-id=5"
```

**Expectation:** no such command exists in `SUBSCRIBE`. Propose migrating to `XADD` and `XREAD`/`XREADGROUP` with Stream IDs when replay/ACK is required.

### Exercise 9 — Trying sharded Pub/Sub (Redis 7.0+)

Terminal A on a Cluster lab, using a compatible client/routing:

```redis
SSUBSCRIBE demo:pubsub:lab:shard:{tenant42}
```

Terminal B:

```redis
SPUBLISH demo:pubsub:lab:shard:{tenant42} "hello-shard"
```

**Expectation:** matching shard subscriptions can receive it; ordinary `SUBSCRIBE` cannot blindly substitute, and there is no history after reconnect.

### Exercise 10 — Designing a fallback

Suppose a dashboard receives `order42 version 8` but misses version 9. Add **a mechanism to fetch the latest version upon reconnect or periodically**, so users eventually see version 9 despite no replay from Pub/Sub.

## 24. Design scenario: syncing caches across Java instances

An API system has three instances: `api-a`, `api-b`, `api-c`. Each instance caches products locally. When an admin updates the price of product p101, all three caches should refresh.

### 24.1. PUBLISH-only design

```text
Admin updates price
      |
      v
PUBLISH products:changed p101
      |
      +-- api-a online -> evicts cache
      +-- api-b online -> evicts cache
      +-- api-c restarting -> misses message
```

When `api-c` comes back, it might still retain stale cache entries if cache state persists across mechanisms or snapshots load without version checks. Pub/Sub cannot replay lost notifications.

### 24.2. Improvement backed by source state

Pragmatic design:

1. **Source of truth** stores the new price with a monotonically increasing `version`.
2. Publisher emits a hint `product p101 changed to version 9`.
3. Online consumers evict or fetch the updated product.
4. On reconnect, each instance reconciles its cache against the current version or clears caches appropriately.
5. Caches use TTLs as a safety net when hints are missed.
6. Critical APIs can verify versions or require stronger consistency instead of trusting caches blindly.

If every change must strictly be processed, **outbox + durable event log/queue** is the right pattern.

### 24.3. Architecture questions

1. If `PUBLISH` returns 0, does the database update roll back? Why?
2. If `api-c` misses 10 messages, can `SUBSCRIBE` re-read those 10 messages?
3. When a subscriber receives both a channel and matching pattern, what prevents processing the same event twice?
4. If three instances hold three subscriptions, does Redis Pub/Sub automatically partition 1 message to just one instance?
5. If only `productId` and `version` are sent instead of the full payload, what must the consumer do?
6. During Redis Cluster resharding, how do ordinary Pub/Sub and sharded Pub/Sub differ?
7. When should you switch to Streams or another message broker?

## 25. Pre-production checklist for Pub/Sub

1. **Delivery guarantee:** confirm business logic tolerates **losing notifications**; never promise at-least-once.
2. **Source of truth:** critical data lives in an appropriate DB/Stream/log, not solely inside Pub/Sub payloads.
3. **No backlog:** accept that offline subscribers miss old messages.
4. **No ACK:** never use `PUBLISH` counts as business completion metrics.
5. **Reconcile on reconnect:** re-subscribe and fetch state/version when needed.
6. **Duplicate handling:** consider `eventId` and idempotency for overlapping patterns or publisher retries.
7. **Direct vs. pattern:** avoid overly broad subscriptions; understand `message` and `pmessage`.
8. **Redis Cluster:** distinguish ordinary vs. sharded Pub/Sub, routing, and node-local stats limits.
9. **Subscriber lifecycle:** dedicated connections, clean shutdown, backoff with jitter.
10. **Backpressure:** keep callbacks fast, bound internal queues, monitor output buffers and disconnects.
11. **Don't enable keyspace events carelessly:** evaluate load, version/config, and restrict event flags.
12. **Security:** appropriate channel/key/command ACLs, TLS, and tenant authorization.
13. **Restrict payloads:** small, schema-versioned, free of unnecessary secrets.
14. **Observability:** publisher counts, connected subscribers, callback errors, reconnects, dropped/coalesced notifications.
15. **Failure testing:** publish before subscribe, offline gaps, duplicate patterns, callback errors, restarts, resharding.
16. **Never treat benchmarks as guarantees:** zero loss in a lab does not mean "exactly-once" at runtime.
17. **Clear SLAs:** if tasks must complete, pick a Stream/queue/broker with retention and ACKs.
18. **Don't mix notifications with DB transactions:** use outbox/reconciliation across system boundaries.

## 26. References

- Redis — [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): at-most-once semantics, Pub/Sub channels, patterns, and Redis Cluster.
- Redis — [PUBLISH](https://redis.io/docs/latest/commands/publish/): sending messages and meaning of the return count.
- Redis — [SUBSCRIBE](https://redis.io/docs/latest/commands/subscribe/), [PSUBSCRIBE](https://redis.io/docs/latest/commands/psubscribe/): direct and pattern subscriptions.
- Redis — [PUBSUB](https://redis.io/docs/latest/commands/pubsub/): subscription inspection commands.
- Redis — [Sharded Pub/Sub](https://redis.io/docs/latest/commands/ssubscribe/), [SPUBLISH](https://redis.io/docs/latest/commands/spublish/): shard-scoped Pub/Sub in Redis Cluster.
- Redis — [Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/): key operation notifications built on Pub/Sub.
- Redis — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): entry storage, cursors, and consumer groups contrasted with Pub/Sub.
- Redis — [Client output buffer limits](https://redis.io/docs/latest/develop/reference/clients/): Redis connection buffering and operational limits.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): connecting and implementing Java subscribers/publishers.

**Conclusion:** Redis Pub/Sub is well-suited for **live, fast, droppable notifications**. It stores no messages and has no offsets, ACKs, pending lists, or replay. A `PUBLISH` reported as sent by Redis does not prove consumers finished processing, and reconnecting only enables receiving future messages. Sound designs require an **independent source of truth, idempotency where needed, state reconciliation, and failure-handling mechanisms**. Whenever every message matters, choose Redis Streams or a queue/log platform supporting storage and acknowledgment instead of forcing Pub/Sub into a role it does not provide.
