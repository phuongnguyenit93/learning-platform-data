# PUBLISH, SUBSCRIBE, and Channel Subscription Lifecycle in Redis

## 1. What problem does Pub/Sub solve?

A Java learning application has multiple instances. When an instructor publishes a new lecture or a service updates the lesson cache, running instances need to be **notified immediately** to update the UI, refresh caches, or emit signals to connected WebSockets.

If every instance continuously polls the database asking "is there a new event yet?", the system wastes queries and incurs latency dependent on the polling interval. The **Publish/Subscribe (Pub/Sub)** model enables:

- **Publisher** publishes a message to a **channel**.
- **Subscriber** subscribes to the channels it needs to monitor.
- Redis forwards the message to matching connections that are actively subscribed at the time of publishing.
- The publisher does not need to know the address of each subscriber, and the subscriber does not need to know which publisher sent the message.

This is a lesson in the **Pub/Sub and Notifications** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The module also covers Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence, key design, caching, transactions, replication, clustering, Java clients, and performance diagnostics. Pub/Sub relates to those topics but **is not a durable queue**.

Example:

```text
Admin Service
      |
      | PUBLISH course:published {"courseId":"redis-101", ...}
      v
  +------------------+
  |      Redis       |
  | channel routing  |
  +------------------+
     |       |       |
     v       v       v
 Browser   Cache    Analytics
 gateway  invalid.  live UI
 (sub-     (sub-     (sub-
 scribed)  scribed)  scribed)

Subscriber offline at publish time:
  no backlog, does not receive past messages upon reconnecting.
```

**Key takeaway:** Pub/Sub is a mechanism for **broadcasting real-time notifications to listening connections**, not a store for event history and not a mechanism for confirming successful processing.

### After this lesson you should be able to

1. Write and run `PUBLISH channel message` and `SUBSCRIBE channel...` correctly.
2. Understand what state a subscriber is in before, during, and after subscribing; read confirmation messages.
3. Use `UNSUBSCRIBE`/`PSUBSCRIBE`/`PUNSUBSCRIBE` with the correct semantics.
4. Explain the meaning of the return count from `PUBLISH` and why it is **not an application-level delivery ACK**.
5. Describe disconnect/reconnect, channel switching, and safe shutdown in Java.
6. Choose Pub/Sub when appropriate; use Redis Streams or a database when storage, replay, consumer groups, and reliability are required.
7. Inspect channels/subscribers using the `PUBSUB` command and design ACLs, channel naming, and resource limits.

## 2. Basic components and terminology

| Term | Role | Example |
|---|---|---|
| Publisher | Message sender | Service handling lecture publication |
| Subscriber | Redis connection receiving messages | WebSocket gateway or cache worker |
| Channel | Logical route name that subscribers register for | `course:published` |
| Message payload | Data forwarded; Redis does not automatically decode JSON | `{"courseId":"redis-101"}` |
| Subscription | Relationship between a **connection** and a channel/pattern | Connection A listens to `course:published` |
| Fan-out | One message sent to multiple matching subscribers | One PUBLISH, many listeners |
| Pattern subscription | Subscribing to a channel name pattern | `course:*` |
| Subscribe ACK | Confirmation that Redis has registered the channel on the connection | `["subscribe","course:published",1]` |
| Message push | Message pushed by Redis to the subscriber | `["message","course:published","hello"]` |

**A channel is not a Redis key.** The name `course:published` can collide with the name of a real key, but:

- `PUBLISH course:published hello` does not create a key named `course:published`.
- `GET course:published` cannot read message history.
- `EXPIRE course:published 60` does not make the channel active for only 60 seconds.
- Redis does not maintain a "message backlog" by channel name.

A subscription is bound to a **live Redis connection**, not a Set record in the database. When the connection closes, that connection's subscriptions cease to exist; a new connection must re-establish subscriptions.

### 2.1. Fan-out differs from work distribution in a queue

Suppose three subscribers are listening to a channel:

```text
PUBLISH alerts:system "maintenance"
     |
     +----> Subscriber A receives
     +----> Subscriber B receives
     +----> Subscriber C receives
```

Redis attempts to deliver a message to **every matching subscriber connection**. This is broadcast. If two workers both listen to `jobs:email`, **both can receive the same event** and both send emails unless the application adds extra guards.

In a queue/consumer group, the goal might be **one job processed by one worker in the group** with retry capability. Pub/Sub does not provide that contract out of the box.

## 3. PUBLISH: publishing a message to a channel

Syntax:

```text
PUBLISH channel message
```

Example:

```bash
redis-cli PUBLISH lab:pubsub:news "Redis da san sang"
```

Redis returns an **integer** representing the number of subscriber clients to which the message was delivered within the server's scope. If there are no subscribers yet, the result is typically `0`. If two connections are directly subscribed, the publisher may receive `2`.

### 3.1. The return value of PUBLISH does not prove the user saw the message

Clearly distinguish the levels of success:

| Level | Can Redis PUBLISH prove it? |
|---|---|
| Command was received and executed by Redis | Yes, if a valid reply is returned |
| How many Pub/Sub connections Redis sent the message to | Yes, counted at the command/server scope |
| Message reached the Java listener before disconnection | **Not guaranteed** |
| Java handler completed without error | **No** |
| Event was persisted to the database | **No** |
| User opened the notification in the browser | **No** |
| Message was stored for offline users to receive later | **No** |

Even if `PUBLISH` returns `1`, the listener could disconnect right after Redis puts the message into the output buffer, before the application processes it. If `PUBLISH` returns `0`, the command still succeeded; there simply were no matching subscribers counted in the command's reply scope.

**In Redis Cluster**, the return count of `PUBLISH` only counts clients connected to **the same node as the publisher**, not the total number of subscribers across the entire cluster. Therefore, do not use this number as a business metric for "how many devices received the delivery" when deploying on Cluster.

### 3.2. Structured payloads must be standardized by the application

Redis forwards messages as byte strings and **does not automatically validate JSON schemas**. Example of publishing an event:

```bash
redis-cli PUBLISH lab:pubsub:course '{"eventId":"ev-101","type":"COURSE_PUBLISHED","courseId":"redis-101","version":7}'
```

Wrap the JSON in shell quotes so the entire object is passed as a single argument. The Java application must parse the JSON and validate:

- `eventId` is non-empty.
- `type` is in the allowlist.
- `courseId` matches the namespace and read permissions.
- `version` is a valid number and does not regress relative to the current version if required.
- Message size is within limits.

Do not send secrets, access tokens, or sensitive user data unconditionally on a channel that multiple subscribers have permission to read.

### 3.3. Complexity when publishing to many listeners

In principle, publishing cost grows with the number of direct subscriber connections and the number of pattern subscriptions that must be checked. Pub/Sub is not inherently as cheap as `SET` in every scenario when a channel has tens of thousands of listeners or thousands of patterns.

Avoid using a single overly broad channel for all events if each subscriber has to inspect and discard most messages. Under high load, design appropriate channel granularity, connection counts, pattern subscriptions, and sharded Pub/Sub strategies.

## 4. SUBSCRIBE: subscribing to one or more channels

Syntax:

```text
SUBSCRIBE channel [channel ...]
```

In terminal A:

```bash
redis-cli SUBSCRIBE lab:pubsub:news
```

Redis puts terminal A's connection into the **subscribed state** and sends a confirmation message:

```text
1) "subscribe"
2) "lab:pubsub:news"
3) (integer) 1
```

This response is not an event published by a publisher. It is a **subscription state notification**:

1. First element: `subscribe`.
2. Second element: channel name.
3. Third element: total number of active subscriptions on the connection, including pattern subscriptions per Pub/Sub semantics.

Subscribing to two channels:

```bash
redis-cli SUBSCRIBE lab:pubsub:news lab:pubsub:alerts
```

Redis sends **one subscribe confirmation message per channel**, with counts 1 and then 2 (when the connection previously had no subscriptions).

### 4.1. When does SUBSCRIBE start listening?

A subscriber should only consider a subscription established after:

1. The Redis socket connects and authenticates successfully.
2. `SUBSCRIBE` is sent.
3. Redis confirms `subscribe` for the channel.
4. The application transitions the subscriber's readiness to **active**.

**No retroactive delivery:** if a publisher publishes before the server completes registration, the message may already be missed by the new subscriber. Nor is there a "subscribe starting from message ID 123" mechanism in Pub/Sub.

### 4.2. One connection can listen to multiple channels

A single subscriber connection can subscribe to:

```text
lab:pubsub:news
lab:pubsub:alerts
lab:pubsub:cache-invalidate
```

Each message is pushed along with its original channel; the handler must route to the appropriate topic. You do not need to open one TCP connection **per channel** if one subscriber can multiplex multiple subscriptions, but you should isolate groups with vastly different speeds or reliability requirements so that one overly slow listener does not drag everything down.

### 4.3. SUBSCRIBE does not return a list of previously published messages

Suppose:

```text
T1: PUBLISH lab:pubsub:news "first"  -> nobody listening
T2: SUBSCRIBE lab:pubsub:news       -> subscriber just became active
T3: PUBLISH lab:pubsub:news "second"
```

The new subscriber receives `second`, and **does not automatically receive `first`**. This is the at-most-once / no-history property, not a listener bug.

## 5. Two-terminal lab: observing subscribe and publish

Use a **dedicated lab** Redis instance and open two terminals connected to the same Redis instance.

### Step 1 — Terminal A subscribes

```bash
redis-cli SUBSCRIBE lab:pubsub:lesson
```

Terminal A is now in subscribed mode, displaying:

```text
1) "subscribe"
2) "lab:pubsub:lesson"
3) (integer) 1
```

### Step 2 — Terminal B publishes three messages

```bash
redis-cli PUBLISH lab:pubsub:lesson "lesson-001 created"
redis-cli PUBLISH lab:pubsub:lesson "lesson-001 updated"
redis-cli PUBLISH lab:pubsub:another "this is another channel"
```

If only A is listening to `lab:pubsub:lesson`, the first two commands can return `1`; the third command typically returns `0`. Terminal A receives two messages:

```text
1) "message"
2) "lab:pubsub:lesson"
3) "lesson-001 created"

1) "message"
2) "lab:pubsub:lesson"
3) "lesson-001 updated"
```

Terminal A **does not** receive the message sent to `lab:pubsub:another` since it has not subscribed to that channel.

### Step 3 — Open an additional terminal C

```bash
redis-cli SUBSCRIBE lab:pubsub:lesson
```

Back in terminal B:

```bash
redis-cli PUBLISH lab:pubsub:lesson "hello A and C"
```

In a standalone setup on the same server, you can see `PUBLISH` return `2` and both A and C receive the message. Do not use the result `2` to infer the number of unique users: each service may open multiple connections, or one connection may represent many users.

### Step 4 — Exit and check missed messages

In terminal C, press **Ctrl+C** to stop the subscribed `redis-cli`. Then terminal B publishes:

```bash
redis-cli PUBLISH lab:pubsub:lesson "C missed this"
```

Terminal A, still online, can receive it; C, having exited, does not. When reopening terminal C and running `SUBSCRIBE`, C **does not receive backfill** for messages sent while offline.

**Note on redis-cli:** in interactive subscribed mode, `redis-cli` generally does not accept other commands, including typing `UNSUBSCRIBE` from the interactive prompt. Therefore, this lab uses **Ctrl+C** to exit. Conversely, in a program using the Redis protocol/client library, the application can send `UNSUBSCRIBE` over the protocol to modify subscriptions without closing the connection.

## 6. Format of messages pushed by Redis to subscribers

A subscriber does not receive only a single payload shape. Redis pushes both **subscribe/unsubscribe notifications** and **messages**.

| Response type | Conceptual form | Meaning |
|---|---|---|
| `subscribe` | `["subscribe",channel,count]` | Directly subscribed |
| `unsubscribe` | `["unsubscribe",channel,count]` | Directly unsubscribed |
| `message` | `["message",channel,payload]` | Message sent via PUBLISH |
| `psubscribe` | `["psubscribe",pattern,count]` | Pattern subscribed |
| `punsubscribe` | `["punsubscribe",pattern,count]` | Pattern unsubscribed |
| `pmessage` | `["pmessage",pattern,channel,payload]` | Message matching pattern |
| `ssubscribe` | `["ssubscribe",shardchannel,count]` | Sharded channel subscribed |
| `sunsubscribe` | `["sunsubscribe",shardchannel,count]` | Sharded channel unsubscribed |
| `smessage` | `["smessage",shardchannel,payload]` | Message from SPUBLISH |

Most of the array examples above illustrate RESP2 concepts. RESP3 uses a push frame mechanism; **do not assume every frame is a business message**. Popular Java clients map them into separate callbacks, such as subscribe acknowledgments and message callbacks.

### 6.1. Subscription count reflects the state of a single connection

When subscribing to another channel, count increases. When unsubscribing from one subscription, count decreases. With both direct and pattern subscriptions, the count may include both types; therefore, after `UNSUBSCRIBE` removes all direct channels, the count might not drop to 0 if a `PSUBSCRIBE` still remains.

Do not interpret the ACK count as the total number of subscribers across the entire Redis server: it is **the number of active subscriptions on the current connection**.

### 6.2. Distinguishing ACKs from real messages

A newly connected service might receive:

```text
["subscribe","lab:pubsub:news",1]
["message","lab:pubsub:news","hello"]
```

The handler should only pass the last element of a `message` frame to the business processor. Mistaking a `subscribe` ACK for an application event can cause the system to emit bogus notifications or fail JSON parsing.

## 7. Subscription lifecycle: connect, subscribe, receive, unsubscribe, close

A subscription is not an independent contract that survives an application restart. It has a **lifecycle tied to the Redis connection**.

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connecting: open TCP/TLS, AUTH
    Connecting --> Connected: handshake OK
    Connecting --> Backoff: connect/auth error
    Connected --> Subscribing: SUBSCRIBE channels
    Subscribing --> Active: receive subscribe ACK
    Subscribing --> Backoff: disconnect/timeout
    Active --> Active: receive message, process
    Active --> Changing: add/remove channels
    Changing --> Active: ACK confirms nonzero subscriptions
    Active --> Unsubscribing: stop requested
    Unsubscribing --> Connected: last subscription removed
    Active --> Backoff: connection lost
    Changing --> Backoff: connection lost
    Backoff --> Connecting: reconnect with jitter
    Connected --> Disconnected: graceful close
    Unsubscribing --> Disconnected: close after ACK
```

### 7.1. States to track

| State | What is happening | What readiness should report |
|---|---|---|
| DISCONNECTED | No socket serving Pub/Sub | Not ready |
| CONNECTING | Performing DNS/TCP/TLS/AUTH | Not ready |
| CONNECTED | Socket open but subscription ACK not yet received | Not ready for channels |
| SUBSCRIBING | SUBSCRIBE requested, awaiting confirmation | Not ready for channels |
| ACTIVE | Redis confirmed subscription for the right channels | Ready at the current moment |
| CHANGING | Adding/removing channels | Track per channel; do not assume all channels are active |
| RECONNECTING | Old connection failed, backing off then recreating | Not ready; messages in the gap are lost |
| UNSUBSCRIBING | Requesting to drop subscriptions | Shutting down / updating config |
| CLOSED | Connection closed/stopped | Not ready |

**Subscriber readiness differs from Redis connection readiness**: a successful `PING` on a publisher connection does not prove the subscriber has registered all required channels. You must wait for the ACK or subscribe callback, and monitor the subscriber's own connection state if needed.

### 7.2. When does a subscriber begin receiving messages?

From Redis's perspective, registration takes effect when Redis processes `SUBSCRIBE`; the ACK notifies the client. The client can receive messages very close to the ACK in the push stream; design the listener to read frames continuously without dropping events while setup callbacks are still running.

From the application's perspective, if a critical feature must not miss events at startup, **waiting for the ACK is still not enough**: earlier events are already lost, so state must be reconciled from a durable source.

### 7.3. When the connection drops

If the TCP connection drops, the subscriber can no longer receive messages. Redis removes the subscription state associated with the old connection once it detects the socket is closed, though there may be a detection delay.

On reconnect, the client typically:

1. Creates/activates a new connection.
2. Authenticates / performs TLS as configured.
3. Re-subscribes to all desired channels and patterns.
4. Waits for subscription confirmations.
5. Updates ready state; if needed, **reconciles against the durable source**.

Some client versions perform automatic re-subscription, but you must verify your exact dependency and failover behavior; do not assume every client always self-recovers.

### 7.4. When switching channels

If a user is viewing course A and switches to B:

```text
SUBSCRIBE course:A
... receive messages for A ...
SUBSCRIBE course:B
UNSUBSCRIBE course:A
... receive messages for B ...
```

Subscribing to B first and then unsubscribing from A reduces the gap for receiving B, though there may be a period of **listening to both channels**. If semantics require "receive only one exact course", the business layer must filter by desired state / session version.

### 7.5. On shutdown

A Java service should:

1. Stop accepting new subscription requests from HTTP/WebSocket.
2. Mark the subscriber as no longer ready.
3. Request unsubscribe / cancel the listener via the client API.
4. Allow handlers to finish short in-flight tasks within a budget.
5. Close the Pub/Sub connection, then close related resources.

Do not indiscriminately issue `CLIENT KILL` from a service just to unsubscribe; it is a broad administrative command that risks affecting other connections.

## 8. UNSUBSCRIBE: unsubscribing without losing Redis data

Syntax:

```text
UNSUBSCRIBE [channel ...]
```

In an application using a Redis client library, a subscriber connection can send:

```text
SUBSCRIBE lab:pubsub:a lab:pubsub:b
UNSUBSCRIBE lab:pubsub:a
```

After Redis confirms `unsubscribe` for `a`, the connection continues listening to `b`. To remove all direct channels:

```text
UNSUBSCRIBE
```

Passing no arguments unsubscribes from **all direct subscriptions** on the connection; it **does not automatically cancel patterns** subscribed via `PSUBSCRIBE`. If only patterns remain, the connection stays in the subscribed state.

### 8.1. Understanding unsubscribe confirmation messages

If a connection previously had two channels and one pattern:

```text
SUBSCRIBE channel:A channel:B      -> count = 1, then 2
PSUBSCRIBE channel:*               -> count = 3
UNSUBSCRIBE channel:A              -> count = 2
UNSUBSCRIBE channel:B              -> count = 1
PUNSUBSCRIBE channel:*             -> count = 0
```

After the final confirmation with count equal to 0, the connection has no remaining subscriptions. With RESP2, the client can return to issuing normal Redis commands per the protocol. Some client libraries maintain a dedicated Pub/Sub connection lifecycle even when no subscriptions remain, so **being able to issue commands** does not mean you should mix normal traffic onto the same object.

### 8.2. Unsubscribing and closing the connection are two different operations

| Action | Consequence |
|---|---|
| `UNSUBSCRIBE channel:A` | Drops A, continues receiving other channels/patterns |
| `UNSUBSCRIBE` with no arguments | Drops directly subscribed channels |
| `PUNSUBSCRIBE` with no arguments | Drops patterns |
| `SUNSUBSCRIBE` | Drops corresponding shard channels |
| `RESET` when supported by protocol | Returns connection to normal protocol state, clearing applicable subscriptions |
| Closing TCP connection | Redis removes all subscriptions belonging to the connection |
| Java process crash | Connection lost; no replay when the application restarts |

There is no need to run `DEL channel` to "delete a subscription": a channel name is not a key. Similarly, `PUBLISH`ing a special `"unsubscribe"` message does not automatically unsubscribe; it is just a payload unless the application explicitly implements an internal command convention.

### 8.3. redis-cli and client libraries behave differently

In a Java application, a Pub/Sub listener object has an API to unsubscribe without stopping the process. However, a terminal running `redis-cli SUBSCRIBE ...` is an interactive session dedicated to receiving push messages; Redis documentation notes that `redis-cli` does not accept `UNSUBSCRIBE` while in that mode. **Use Ctrl+C** to exit the CLI lab rather than typing commands into terminal A and assuming Redis is broken.

To demonstrate `UNSUBSCRIBE` with ACKs, write a small client program or use a client library with the appropriate API rather than relying on the interactive CLI prompt.

## 9. PSUBSCRIBE and PUNSUBSCRIBE: listening by channel pattern

When channel names vary dynamically by organization, topic, or region, you can use glob-style patterns:

```text
PSUBSCRIBE pattern [pattern ...]
PUNSUBSCRIBE [pattern ...]
```

Example in terminal A:

```bash
redis-cli PSUBSCRIBE 'lab:pubsub:course:*'
```

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:course:redis "course redis updated"
redis-cli PUBLISH lab:pubsub:course:java "course java updated"
redis-cli PUBLISH lab:pubsub:user:42 "not a course event"
```

The pattern subscriber receives the first two messages and does not receive the last one. A `pmessage` response has **four elements**:

```text
["pmessage","lab:pubsub:course:*","lab:pubsub:course:redis","course redis updated"]
```

Here, the middle two strings are the **matched pattern** and the **actual published channel**, respectively.

### 9.1. Glob patterns are not regular expressions

Redis Pub/Sub patterns use glob syntax:

| Pattern | Matching examples | Non-matching examples |
|---|---|---|
| `orders:*` | `orders:new`, `orders:updated:42` | `user:orders` |
| `alert:?` | `alert:a` | `alert:ab` |
| `status:[ab]` | `status:a`, `status:b` | `status:c` |
| `course:202?` | `course:2025` | `course:2030` |

`*` matches any sequence of characters (including empty); `?` matches a single character; square brackets describe character classes. Channel names may contain special glob characters; escape them when you want a literal match.

### 9.2. A single message can be delivered to multiple callbacks on the same connection

Suppose the same connection subscribes to both:

```text
SUBSCRIBE lab:pubsub:course:redis
PSUBSCRIBE lab:pubsub:course:*
```

A single command:

```redis
PUBLISH lab:pubsub:course:redis "new"
```

can produce:

- One `message` frame because the channel is directly subscribed.
- One `pmessage` frame because the pattern also matches.

If multiple overlapping patterns are registered, a single message can even match multiple patterns. Therefore, the application **cannot treat every callback invocation as a unique business event**. Use `eventId` or deduplication logic if duplicate callbacks have significant side effects.

The return value of `PUBLISH` is not a reliable measure of **business callback invocations or processed events**, especially when subscribers listen to both exact channels and patterns.

### 9.3. Avoid overly broad wildcards

```text
PSUBSCRIBE '*'
```

on a high-traffic Redis instance can receive **every message** across many channels, consuming bandwidth, parsing CPU, and subscriber memory. In addition to security risks, every `PUBLISH` must check relevant patterns. Use domain-appropriate prefixes, limit pattern counts, and consider appropriate sharding/namespacing.

## 10. Subscriber state in RESP2 and RESP3

A RESP2 connection that has issued `SUBSCRIBE` is normally restricted to Pub/Sub and state-management commands:

```text
PING
PSUBSCRIBE / PUNSUBSCRIBE
SUBSCRIBE / UNSUBSCRIBE
SSUBSCRIBE / SUNSUBSCRIBE
QUIT
RESET
```

Do not reuse the same RESP2 connection to call `GET`, `SET`, or `PUBLISH` and expect it to behave like a normal Redis client.

With **RESP3** (selected via `HELLO 3` when supported by client and server), Redis allows other commands while in the subscribed state. However:

1. Client libraries may still restrict the API of a Pub/Sub connection.
2. A RESP3 stream interleaves push frames with command replies; the client needs a proper parser.
3. Using a dedicated connection for subscribing still keeps code clear, easier to monitor, and free from contention with regular requests.

### 10.1. Why is a dedicated connection needed for subscribers?

```text
Java service
    |
    +--> normal connection -----> GET, SET, PUBLISH, PUBSUB NUMSUB
    |
    +--> pub/sub connection ----> SUBSCRIBE, push message, UNSUBSCRIBE
```

Benefits:

- No protocol conflicts under RESP2.
- Easier to configure separate reconnect and subscriber lifecycles.
- Push handlers do not contend concurrently with regular Redis operations on the same socket.
- Separate metrics, pooling, and budgets can be set for long-lived subscriptions.

Pub/Sub connections are typically **long-lived**, not borrowed/released like a short `GET`. If every WebSocket user opens a dedicated Redis subscription connection per instance, TCP connection counts can grow rapidly.

### 10.2. Multiplexing many application clients over one Redis subscriber

A gateway with 10,000 WebSocket users may only need **one or a few Redis Pub/Sub connections** grouped by channel. The gateway receives messages and fans them out internally to the appropriate WebSocket sessions:

```text
Redis SUBSCRIBE notifications:tenant-a
             |
             v
      Gateway instance X
       |       |       |
       v       v       v
    WS-001   WS-002   WS-003
```

In return, the gateway must manage its own subscriber/session map, access permissions, and buffers. A message arriving on a tenant channel does not mean every user in that tenant is authorized to view every event.

## 11. At-most-once: where can messages be lost in the lifecycle?

Redis Pub/Sub has **at-most-once** semantics: the server forwards messages to listening connections and **does not store them for redelivery**. When a message fails to reach a subscriber or the listener fails to process it, Redis Pub/Sub has no built-in retry, ACK, or durable backlog mechanism.

### 11.1. Four windows where messages can be lost

| Moment | Incident | What does Redis Pub/Sub do? |
|---|---|---|
| Before SUBSCRIBE | Publisher sends early | New subscriber receives no history |
| Between SUBSCRIBE and app callback ready | Application has not yet read/received the push | Depends on client/buffer; no durable replay |
| While connection is disconnected | Publisher keeps publishing | Offline subscriber loses those messages |
| After Redis pushes, before handler finishes | Java exception / shutdown / queue drop | Redis does not resend automatically |

This is why Pub/Sub is suitable for signals that **can be missed** or **can be derived again from durable state**, such as "new cache available, please check version".

### 11.2. Redis Pub/Sub has no message IDs, ACKs, or pending list

| Feature | Pub/Sub | Redis Streams |
|---|---|---|
| Channel / live fan-out | Yes | Can broadcast via separate consumer/group per consumer |
| Events stored in Redis for later reading | **No** | **Yes** |
| Offline subscriber receives old messages after reconnect | **No** | Can re-read from appropriate offset/ID |
| Consumer group work sharing | **No** | `XGROUP`, `XREADGROUP` |
| Consumer ACK on completion | **No** | `XACK` |
| Pending/unacked tracking | **No** | `XPENDING` |
| Redis manages business message retries | **No** | Application can reclaim/retry pending entries |
| Subscriber receives messages immediately when online | Yes | Yes, when consumer is reading/blocking |

Streams also do not automatically make external side effects outside Redis "exactly-once"; you must combine them with idempotency and transaction management.

### 11.3. PUBLISH returning success does not mean the email was sent

**Unsafe design:**

```text
HTTP checkout
   -> PUBLISH email:send orderId
   -> return "order success"

Email worker disconnected -> event disappears.
```

**Safer design:**

```text
HTTP checkout
   -> database commit order + outbox event
   -> return transaction result

Outbox worker
   -> XADD mail:jobs event
   -> consumer group reads, sends email, XACK
   -> idempotency handles duplicates/retries

PUBLISH notifications:order orderId (optional)
   -> online gateways update UI immediately
```

Here, Pub/Sub is merely a **fast notification path**; critical data and events are durably persisted in the database/Stream.

### 11.4. Message ordering and what must not be assumed

Redis forwards messages to subscribers in the order they were processed/published by Redis within a relevant stream of commands. However, the application must not infer that:

- Two publishers on different machines agree on business order by timestamp.
- All messages have a global total order across shards/cluster nodes.
- Java handlers finish in callback order if work is handed off to a multi-threaded executor.
- A reconnecting subscriber will observe a continuous stream with no gaps.

If strict version ordering matters, include a `version`/`sequence` and re-check the **authoritative source state** instead of relying solely on Pub/Sub callback order.

## 12. Keyspace notifications differ from app-published channels

Redis can automatically generate notifications when keys change if **keyspace notifications** are enabled and configured (for example, `notify-keyspace-events`). This also uses internal Pub/Sub channels such as `__keyspace@0__:somekey` or `__keyevent@0__:expired`.

However, this `PUBLISH`/`SUBSCRIBE` lesson focuses on **application-defined and application-published channels**. Do not confuse:

```text
PUBLISH lab:pubsub:cache-invalidate "course:42"
```

with:

```text
SET course:42 "..."  -> Redis may emit a keyspace event if configured
```

Keyspace notifications also typically have **fire-and-forget** semantics, can be lost when subscribers are offline, and are not a durable CDC log. Key expiration events may fire when Redis actually detects/removes the key, not necessarily at the exact millisecond of the TTL.

**Do not use keyspace notifications as an audit log or a workflow system that must never lose events.** When correctness is required, use an appropriate durable data stream.

## 13. Java with Lettuce: separate connections for publisher and subscriber

In Java, a common approach is using Lettuce. The examples below focus on lifecycle and connection boundaries without requiring extra project files in the lesson.

### 13.1. Creating RedisClient and a publisher connection

Assuming the project declares a `io.lettuce:lettuce-core` dependency compatible with the Redis server:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class PubSubPublisher implements AutoCloseable {
    private final StatefulRedisConnection<String, String> connection;

    public PubSubPublisher(RedisClient client) {
        // client is managed at the application level, not shut down here.
        this.connection = client.connect();
    }

    public long publishCourseEvent(String jsonMessage) {
        if (jsonMessage == null || jsonMessage.length() > 16_384) {
            throw new IllegalArgumentException("invalid message size");
        }
        // Returns the number of clients Redis reports sending to; not a processing ACK.
        return connection.sync().publish(
                "lab:pubsub:course:published", jsonMessage);
    }

    @Override
    public void close() {
        connection.close();
    }
}
```

Key points to note:

- This is a **normal publisher connection**, used for regular Redis commands and `PUBLISH`.
- The payload is serialized to JSON from a schema-validated domain layer; user-supplied input is not concatenated into the channel name.
- The `long` return value is only the number of connections Redis reports delivering to, not the number of users who saw it or persisted it successfully.
- On publish timeout, it is uncertain whether the command ran; retrying can produce duplicate messages at the application layer.

### 13.2. Creating a subscriber connection with a listener

Example using Lettuce's `StatefulRedisPubSubConnection` and `RedisPubSubAdapter`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

public final class CourseNotificationSubscriber implements AutoCloseable {
    private final StatefulRedisPubSubConnection<String, String> connection;
    private final RedisPubSubAdapter<String, String> listener;

    public CourseNotificationSubscriber(RedisClient client) {
        connection = client.connectPubSub(); // dedicated connection
        listener = new RedisPubSubAdapter<String, String>() {
            @Override
            public void subscribed(String channel, long count) {
                System.out.println("SUBSCRIBED " + channel + " count=" + count);
            }

            @Override
            public void unsubscribed(String channel, long count) {
                System.out.println("UNSUBSCRIBED " + channel + " count=" + count);
            }

            @Override
            public void message(String channel, String payload) {
                // Demo only: in production DO NOT perform heavy I/O in callback.
                System.out.println(channel + " -> " + payload);
            }

            @Override
            public void message(String pattern, String channel,
                                String payload) {
                System.out.println("PATTERN " + pattern + " " + channel);
            }
        };
        connection.addListener(listener);
    }

    public void start() {
        // synchronous subscribe: waits for subscription confirmation per client contract.
        connection.sync().subscribe("lab:pubsub:course:published");
    }

    public void alsoListenToReviews() {
        connection.sync().subscribe("lab:pubsub:course:reviewed");
    }

    public void stopListeningToReviews() {
        connection.sync().unsubscribe("lab:pubsub:course:reviewed");
    }

    @Override
    public void close() {
        try {
            connection.sync().unsubscribe(
                    "lab:pubsub:course:published",
                    "lab:pubsub:course:reviewed");
        } finally {
            connection.removeListener(listener);
            connection.close();
        }
    }
}
```

**This is a learning example**, not a production component handling all connection failures, shutdown timeouts, and reconnects:

1. `connectPubSub()` creates a separate connection from the publisher.
2. The listener must be attached **before** subscribing so the first callback is not missed.
3. The `subscribed` callback is the appropriate place to update confirmed subscription state.
4. `sync()` APIs may block the calling thread until ACK or timeout. Do not initialize a subscriber directly on a request thread without a budget.
5. `close()` demonstrates unsubscribing and closing resources; if the socket is already lost, `unsubscribe` may fail, yet `finally` still removes the listener and closes the connection. Production needs a shutdown coordinator and controlled error logging.
6. Newer Redis client versions may change specific method signatures; check your actual dependency.

### 13.3. Lettuce callbacks run on the I/O event loop

In typical Lettuce setups, Pub/Sub callbacks are invoked on a Netty event loop thread. **Do not** perform any of the following directly inside `message()`:

```java
// Should not be done inside a Redis I/O callback:
database.callSlowQuery();
remoteHttpClient.blockingCall();
Thread.sleep(1000);
sendEmailWithRetry();
```

Instead, offload events to a **bounded executor/buffer**, never letting the queue grow unboundedly. Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        1, 1, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());

// Called inside the listener when a message arrives:
try {
    executor.execute(() -> handleNotification(channel, payload));
} catch (RejectedExecutionException dropped) {
    metrics.increment("redis_pubsub_handler_queue_dropped");
    // If the event is critical, DO NOT rely solely on this callback;
    // read from a durable source / reconcile or use Streams.
}
```

This is a **snippet meant to fit into an existing service**, so `channel`, `payload`, `handleNotification`, and `metrics` are application-defined variables/objects rather than a standalone compilable class.

A single-threaded worker can preserve processing order within one queue, but may be too slow at high QPS. A multi-threaded worker pool increases throughput but can reorder completion; in that case you need ordering by entity, partitioning, sequence numbers, or an order-independent design.

### 13.4. Java main illustrating the lifecycle

```java
import io.lettuce.core.RedisClient;

public class PubSubDemo {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (CourseNotificationSubscriber subscriber =
                     new CourseNotificationSubscriber(client);
             PubSubPublisher publisher = new PubSubPublisher(client)) {
            subscriber.start();
            long connected = publisher.publishCourseEvent(
                    "{\"eventId\":\"demo-1\",\"courseId\":\"redis-101\"}");
            System.out.println("Redis reported subscribers=" + connected);
            Thread.sleep(200); // For demo purposes only.
        } finally {
            client.shutdown();
        }
    }
}
```

When run in order, `start()` sends subscribe and waits for the ACK before publishing, reducing startup races. `Thread.sleep` is strictly for demo purposes and **does not** guarantee the handler finished; production requires proper lifecycle/readiness/flush handling.

### 13.5. Jedis also uses a separate connection

With Jedis, a `JedisPubSub` listener is typically run on a dedicated thread to listen to the blocking subscription:

```java
// Structural pseudocode, not a standalone Java file:
JedisPubSub listener = new JedisPubSub() {
    @Override
    public void onMessage(String channel, String message) {
        enqueueNotification(channel, message);
    }
};
// Run subscribe() on a dedicated thread and separate connection.
// Close/UNSUBSCRIBE via client API; do not share the socket for GET/SET.
```

Jedis and Lettuce differ in APIs and pooling by version. The general principle remains the same: **the subscriber socket is long-lived, the listener must not block, and reconnecting does not recreate lost message history.**

## 14. Reconnect and recovery after disconnection

In a multi-instance application, disconnections can stem from Redis restarts, failovers, idle connections closed by firewalls, network errors, new deployments, or the application itself. A subscriber that received an ACK yesterday does not mean the current connection is still listening.

### 14.1. Managing the desired channel list

Separate **desired subscriptions** (channels the service wants to listen to) from **active subscriptions** (channels Redis has ACKed on the current connection):

```text
desiredChannels = {
  "notifications:course",
  "notifications:system"
}

activeChannels = {}

New connection:
  for each channel in desiredChannels:
      SUBSCRIBE channel
  on "subscribe" ACK:
      activeChannels.add(channel)

Connection lost:
  activeChannels.clear()
  readiness = false

Reconnect:
  resend desiredChannels
  wait for ACK, then update readiness
```

Some clients (including Lettuce in many configurations) support auto-reconnect and subscription restoration; **do not simultaneously re-subscribe manually without coordination** if the client already handles it. Check the documentation for **the client version you use** and how the library emits connection lifecycle events. If your code manages it manually, avoid double subscribing or registering duplicate callbacks/listeners after reconnect.

### 14.2. Backoff and jitter

When hundreds of instances lose Redis simultaneously, unbounded immediate reconnects can trigger a *thundering herd*. Use exponential backoff and jitter:

```text
Attempt 1: ~200 ms + jitter
Attempt 2: ~400 ms + jitter
Attempt 3: ~800 ms + jitter
...
Maximum: e.g., 30 s
```

These values are examples; choose them based on your SLO and client library. Never reconnect in a tight loop without delay. Track reconnect counts and the duration subscribers remain not ready.

### 14.3. Re-subscribing is not replaying

Suppose:

```text
12:00:00 SUBSCRIBE ACK version=10
12:00:05 Redis connection broken
12:00:07 Publisher sends version=11
12:00:08 Publisher sends version=12
12:00:10 Subscriber reconnects + SUBSCRIBE ACK
12:00:11 Publisher sends version=13
```

The subscriber may receive 10 before disconnecting and 13 after reconnecting; **11 and 12 are not automatically replayed**. Therefore, for critical data:

1. After reconnecting and receiving the ACK, read the current state/version from a durable source.
2. If the version has changed, refresh the cache/state even if the corresponding event was missed.
3. Keep update logic idempotent so older events do not overwrite newer state.
4. If **every single** event must be processed, reading only the final state is insufficient; use Streams/outbox/event log.

### 14.4. Race between reconciliation and new messages

If a subscriber does:

```text
1) GET current state
2) SUBSCRIBE
```

then an event occurring between `GET` and `SUBSCRIBE` can be missed. A stronger pattern for **state notifications**:

```text
1) SUBSCRIBE, wait for ACK
2) GET current version/state from the authoritative source
3) Apply state if version is newer
4) When a message arrives, re-read version/state or apply only if version is higher
```

An event published near the `GET` can still arrive before or after the `GET`; version checks and monotonic updates prevent reverting to an older state. For workflows that must track *every event*, this pattern does not replace an event log.

## 15. Designing channel naming and message envelopes

Channel names should be readable, stable, and free of ambiguous namespaces. You can adopt:

```text
app:env:domain:event[:scope]

learning:prod:course:published
learning:prod:course:updated
learning:prod:cache:invalidate
learning:prod:tenant:42:notifications
learning:stage:course:published
```

This is an application convention, not mandatory Redis syntax.

### 15.1. Avoid one channel per user unless necessary

```text
notifications:user:000001
notifications:user:000002
...
notifications:user:900000
```

One subscription per user can generate huge amounts of subscription metadata, especially if each gateway instance must listen to many users. Depending on the workload, it is often better to:

- Use channels scoped by tenant, group, or region.
- Have the gateway receive the event, check recipients, and fan out to internal WebSocket users.
- Use key/value state or Streams if an offline inbox is needed.
- Consider sharded Pub/Sub on Cluster under high QPS.

**There is no one-size-fits-all naming formula**: an overly broad channel increases fan-out and wasted traffic, while overly granular channels increase subscription counts and management overhead. Choose based on real measurements.

### 15.2. What should a message envelope contain?

```json
{
  "eventId": "a6f3c2d0",
  "type": "COURSE_UPDATED",
  "schemaVersion": 1,
  "courseId": "redis-101",
  "courseVersion": 27,
  "occurredAt": "2026-11-29T08:00:00Z",
  "tenantId": "tenant-42"
}
```

Field purposes:

| Field | Purpose |
|---|---|
| `eventId` | Helps application deduplication logic if callbacks repeat or the publisher retries |
| `type` | Selects the appropriate handler |
| `schemaVersion` | Controls compatibility during upgrades |
| `courseId` | Identifies the entity to refresh |
| `courseVersion` | Filters out stale updates, preventing backward state regression |
| `occurredAt` | Tracing; does not replace ordering imposed by Redis |
| `tenantId` | Assists routing/authorization, though not sufficient as an ACL |

*The payload is just an example; the timestamp is not meant to assert the current time.* Avoid sending large full objects; sending an ID + version and fetching data from a stable source is usually safer when events can be lost.

### 15.3. Do not treat eventId as proof of exactly-once delivery

A UUID in the payload **does not cause Redis Pub/Sub to deduplicate automatically**. If a listener callback repeats or a client republishes the same event, only the application can deduplicate based on state/idempotency. If processing has side effects such as transferring funds or changing permissions, use a database unique constraint or an equivalent transactional mechanism.

## 16. Pub/Sub in Redis Cluster and sharded Pub/Sub

Redis Cluster supports two models:

1. **Global Pub/Sub**: `PUBLISH`/`SUBSCRIBE` (and pattern subscriptions).
2. **Sharded Pub/Sub** (Redis 7.0+): `SPUBLISH`/`SSUBSCRIBE`/`SUNSUBSCRIBE`.

### 16.1. Global Pub/Sub is broadcast across nodes

In Cluster, a subscriber can register on one node while a publisher publishes on another; the cluster forwards messages to relevant nodes so subscribers receive them.

```text
Publisher --PUBLISH--> Node A
                           |
                           | Cluster bus global fan-out
                           v
                         Node B --> Subscriber 1
                           |
                           v
                         Node C --> Subscriber 2
```

This is simple for the application, but can increase cluster bus network traffic and CPU when publish rates are very high.

**Count note:** `PUBLISH` in Redis Cluster only returns the number of receiving clients **connected to the same node as the publisher**; do not infer total cluster-wide clients from this number.

### 16.2. Sharded Pub/Sub from Redis 7.0

```text
SPUBLISH shardchannel message
SSUBSCRIBE shardchannel [shardchannel ...]
SUNSUBSCRIBE [shardchannel ...]
```

A sharded channel is hashed to a Redis hash slot just like a Redis key. Messages are routed to **the shard owning that slot** and nodes in that shard, rather than broadcast across the entire cluster.

Illustrative example:

```bash
redis-cli SSUBSCRIBE lab:pubsub:{tenant-42}:updates
```

In another terminal with a cluster-aware client and valid routing:

```bash
redis-cli SPUBLISH lab:pubsub:{tenant-42}:updates "refresh"
```

In Cluster, commands must be sent to a node serving the shard channel's slot; a cluster-aware client handles routing. Subscriber connections must go to the primary or replica serving that shard. If issuing `SSUBSCRIBE` for multiple channels in **a single command**, those channels must map to the same slot; to listen to different slots, use appropriate separate commands and connections/routing.

### 16.3. Global and sharded channels are separate message spaces

| Publish command | Corresponding subscribe command |
|---|---|
| `PUBLISH channel message` | `SUBSCRIBE channel` or `PSUBSCRIBE pattern` |
| `SPUBLISH shardchannel message` | `SSUBSCRIBE shardchannel` |

Do not expect `SUBSCRIBE foo` to receive messages sent via `SPUBLISH foo ...` simply because the channel text matches. They are two different routing mechanisms; both publisher and subscriber must migrate together.

### 16.4. Channels and hash tags

```text
lab:pubsub:{tenant-42}:alerts
lab:pubsub:{tenant-42}:updates
lab:pubsub:{tenant-43}:alerts
```

Two channels sharing the tag `{tenant-42}` hash to the same slot under sharded Pub/Sub; this can simplify per-tenant management, but if one tenant has very high traffic it will create a **hot shard**. Do not group all channels under a `{global}` tag if your goal is load distribution.

### 16.5. Warning on failover and routing

Sharded Pub/Sub reduces cluster-wide fan-out, but **does not make messages durable**. During failover or resharding, connections may have to reconnect/reroute/resubscribe; messages published during the disconnection window can still be lost. You must test against a real cluster with your exact Java client version, not only standalone Redis.

## 17. Database numbers, keyspaces, and channel scope

Redis Pub/Sub **is not isolated by logical database index**:

```text
Client A: SELECT 0; SUBSCRIBE events
Client B: SELECT 1; PUBLISH events "hello"
```

Subscriber A can receive B's message on the same server and channel because channel names are not implicitly scoped by DB index. This is a pitfall in standalone Redis when applications use `SELECT 0/1` to separate test and production environments.

**Do not place test and production on the same Redis and rely solely on DB index to isolate Pub/Sub.** Use environment prefixes and channel ACLs, or better yet, separate Redis deployments when strict isolation is required.

Conversely, keyspace notifications like `__keyspace@0__` include the database number in the channel name by design of that feature; do not confuse that with ordinary application channels.

## 18. Inspecting active subscriptions with PUBSUB

Because channels are not Redis keys, you cannot use `KEYS *` or `SCAN` to list "channels that have messages". Redis provides commands to read **currently active Pub/Sub** state.

### 18.1. PUBSUB CHANNELS

```bash
redis-cli PUBSUB CHANNELS
redis-cli PUBSUB CHANNELS 'lab:pubsub:*'
```

This command returns names of channels that have **at least one direct subscriber**, optionally filtered by a pattern. If a subscriber is only registered with `PSUBSCRIBE 'lab:pubsub:*'`, matching channels **do not automatically appear** in `CHANNELS` when there is no direct subscriber.

Do not use `CHANNELS` output to tally all channels ever published to: it is a dynamic set that can be empty even if the system just issued millions of `PUBLISH` calls with nobody listening.

### 18.2. PUBSUB NUMSUB

```bash
redis-cli PUBSUB NUMSUB lab:pubsub:news lab:pubsub:alerts
```

Returns channel–count pairs:

```text
lab:pubsub:news    2
lab:pubsub:alerts  0
```

This number counts **direct subscribers**, **excluding pattern-only subscribers**. Thus `PUBSUB NUMSUB some-channel = 0` is not enough to conclude `PUBLISH some-channel` will reach nobody, because there might be a `PSUBSCRIBE some:*`.

### 18.3. PUBSUB NUMPAT

```bash
redis-cli PUBSUB NUMPAT
```

Returns the number of **pattern subscriptions** on the server. One client subscribing to three patterns contributes three subscriptions; this is neither the number of unique subscribers nor the number of channels matching those patterns.

### 18.4. Redis Cluster: introspection is not a cluster-wide sum

`PUBSUB CHANNELS`, `NUMSUB`, and `NUMPAT` in Cluster report Pub/Sub state from the **perspective of the node** receiving the command, not a cluster-wide dashboard. To aggregate connections/subscriptions across the whole system, a collector must query the relevant nodes/shards and interpret the definitions properly.

For sharded Pub/Sub, Redis provides:

```text
PUBSUB SHARDCHANNELS [pattern]
PUBSUB SHARDNUMSUB [shardchannel ...]
```

Sharded commands return shard-relevant info and should not be conflated with global Pub/Sub's `PUBSUB CHANNELS/NUMSUB` during analysis.

### 18.5. CLIENT LIST, INFO, and SLOWLOG

```bash
redis-cli CLIENT LIST
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`CLIENT LIST` can identify Pub/Sub connections via fields/flags depending on the Redis version. `INFO clients` gives visibility into total clients and issues like client buffers, while `INFO commandstats`/`stats` helps track `PUBLISH` volume.

**Limitation:** `SLOWLOG` primarily records command execution time inside Redis; it does not measure whether Java business handlers received and processed messages successfully, nor does it measure full network latency. To know how many notifications users actually see, measure at the gateway/consumer and browser using dedicated metrics rather than relying solely on Redis.

## 19. Backpressure: when subscribers are slower than publishers

Pub/Sub has no durable per-subscriber queue. However, TCP and Redis still maintain an **output buffer** for clients receiving messages. If publishers send faster than subscribers consume, memory/buffers can grow and the server may terminate slow connections according to configuration.

```text
Publisher: 50,000 msg/s
      |
      v
 Redis Pub/Sub fan-out
      |
      v
Subscriber processes only 1,000 msg/s
      |
      +--> buffer at Redis / socket / client queue grows
      +--> latency increases, memory increases
      +--> disconnect or application-level drop
      +--> messages are lost, no replay
```

### 19.1. Client output buffer limits

Redis provides settings like `client-output-buffer-limit pubsub` to bound the output buffer of Pub/Sub clients. When a client exceeds the hard limit or remains above the soft limit long enough, the server may close the connection to protect memory.

**Do not** set an unlimited output buffer in hopes of "never losing messages": that merely shifts the risk to OOM, network congestion, and latency. If messages must not be lost, the right choice is **durable messaging** (Streams/queues/event logs), not raising Pub/Sub buffers indefinitely.

### 19.2. Application-side buffers must also be bounded

Lettuce callbacks receive messages quickly and hand them off to a worker pool. If workers are slow:

| Strategy | Appropriate when | Trade-off |
|---|---|---|
| Drop newest when buffer full | Non-critical notifications that can be refreshed | Drops signals |
| Drop oldest / coalesce by entity | Cache invalidation where only the latest version matters | Does not keep every event |
| Bounded queue + overload alert | Clear visibility into overload | Can still drop messages; requires reconciliation |
| Backpressure from publisher | Only when a separate rate-control protocol exists | Redis Pub/Sub has no built-in ACK/credit |
| Redis Streams | Every event must be stored and retried | Adds storage, consumer state, operational complexity |

If an event says "course is at version 27", dropping a version 26 notification may be harmless **provided the subscriber always checks the latest version when refreshing state**. If an event says "deduct 1 point from account", dropping an event is wrong; use a durable source.

### 19.3. Fan-out cost

Suppose:

- Publisher sends `R=2,000 messages/s`.
- Each message has an average payload of `S=1 KiB`.
- `N=100 subscriber connections` are listening.

Theoretical outbound payload bandwidth is roughly:

\[
R\times S\times N
=2000\times1024\times100
=204800000\ \text{byte/s}
\]

which equals **about 205 MB/s** (decimal), excluding TCP/RESP overhead, cluster forwarding, and TLS. Even a 1 KiB message can generate substantial traffic when N is large. Actual traffic depends on topology and which subscribers actually match.

That is why you should avoid broadcasting large full events to every gateway when only a small group needs them.

### 19.4. Signs of subscriber lag or overload

- `connected_clients` or Pub/Sub connection count spikes abnormally.
- Output buffer memory / dropped connections increase.
- Processed handler count falls behind callback received count.
- Java callback queue approaches capacity.
- End-to-end notification latency rises.
- Reconnect count increases, with prolonged not-ready periods.
- In Cluster, cluster bus traffic surges due to global Pub/Sub.

No built-in Redis metric confirms that "business notifications were read by users". Instrument the pipeline from publisher to callback/gateway/UI according to product requirements.

## 20. ACLs, tenant isolation, and message security

Redis supports Pub/Sub authorization via ACLs, including permissions by **channel pattern** (using `&pattern` syntax in supported ACL versions). You can restrict a user to subscribing/publishing only on channels matching its role.

### 20.1. Separating publisher and subscriber permissions

A sensible design:

```text
User: course-publisher
  allowed to PUBLISH: learning:prod:course:*
  not allowed to SUBSCRIBE: other tenants' content

User: course-gateway
  allowed to SUBSCRIBE: learning:prod:course:published
  not allowed to PUBLISH: admin/system/security channels
```

Redis ACLs must be defined by **commands** and **channel patterns**, not only Redis key patterns. Since channels are not keys, restricting keys with `~key:*` does not restrict Pub/Sub as intended.

### 20.2. ACL direction example

On a Redis version supporting channel ACLs:

```text
ACL SETUSER example-reader on >a-strong-password resetkeys resetchannels &learning:prod:course:* +subscribe +psubscribe +ping
```

This is an **illustrative syntax** for a test user, not a complete production policy. ACL syntax, Pub/Sub permissions, authentication, and introspection commands vary by version; only administrators should create/modify ACLs and test them in a lab environment. **Never use literal example passwords** in real systems; provision secrets via a proper secret management mechanism.

Additional controls to enforce:

1. Publisher accounts only have permission to publish to authorized channels.
2. Subscriber accounts only listen to appropriate channels; never use `PSUBSCRIBE '*'`.
3. Do not let tenants supply raw channel strings passed directly to Redis without validation.
4. Do not send JWTs, refresh tokens, passwords, or PII in global payloads.
5. Redis TLS and ACLs do not replace end-user authorization checks in the WebSocket gateway.
6. Set limits on pattern/subscription counts and message sizes per account/service.

### 20.3. No history read permissions does not mean safe from leaks

Just because Pub/Sub stores no history does not make it immune to data leaks: an online subscriber with broad permissions can capture messages containing sensitive data the moment a publisher sends them. Treat channel payloads as readable by any connection authorized to subscribe to that channel.

### 20.4. Pub/Sub and security across multiple environments

Because channels are not scoped by logical Redis database index, environment/tenant prefixes are the bare minimum:

```text
learning:dev:course:published
learning:staging:course:published
learning:prod:course:published
```

If the product requires strict isolation, use separate Redis deployments, credentials, and ACLs. Do not expect `SELECT 1` alone to isolate messages.

## 21. Architecture example: cache invalidation via fast notifications

An application has multiple instances keeping lecture caches in memory, while a database or Redis Hash serves as the committed data source.

### 21.1. Flawed design

```text
Instance A updates DB
  -> PUBLISH "invalidate-course-42"
  -> assumes every instance's cache is now cleared

Instance B offline for a few seconds, then reconnects
  -> misses the event
  -> keeps serving stale cached version forever
```

### 21.2. Design backed by durable state

```mermaid
flowchart TD
    A["Admin updates course"] --> B["Commit DB course version 42"]
    B --> C["Publish course:updated ID + version"]
    C --> D["Online gateway/cache instance A"]
    C --> E["Online gateway/cache instance B"]
    D --> F["Invalidate / fetch new version"]
    E --> G["Invalidate / fetch new version"]
    B --> H["Durable state: DB course + version"]
    I["Instance C reconnects"] --> J["Reconcile version from DB/Redis"]
    H --> J
    J --> K["Self-refresh if cache is stale"]
```

Principles:

1. Write to the DB and update version **before** emitting the notification, or use an outbox to avoid "message published before DB commit".
2. Messages carry entity ID and version, not necessarily the full object.
3. Instances receiving the notification still check versions if needed to prevent backward regressions.
4. Instances missing the notification still detect staleness via TTL, version checks, reconnect reconciliation, or periodic invalidation.
5. Never make Pub/Sub the **sole mechanism** guaranteeing cache correctness.

### 21.3. Preventing races and duplicate events

Suppose an instance receives:

```text
version=42, then version=41 due to out-of-order callback execution
```

Applying version 41 after version 42 regresses the cache. Guard with:

```text
if message.version > cached.version:
    invalidateAndLoadLatest(entityId)
else:
    ignore
```

This is pseudocode; updating cached versions also requires atomic operations or locks appropriate to your architecture when multiple threads run concurrently. A simpler approach is for the notification to merely mark the entry "stale" and let the next read load the **latest state** from the source.

## 22. Common design pitfalls

| Symptom | Common cause | Fix |
|---|---|---|
| PUBLISH always returns 0 | No matching direct/pattern subscriber on node, wrong channel, lost connection | Verify ACK, channel name, CLIENT LIST, cluster scope |
| Pub/Sub misses first message | Published before SUBSCRIBE ACK | Wait for ACK or sync subscribe; use Streams if backlog needed |
| Offline subscriber loses messages | At-most-once semantics | Durable source/reconcile/Streams |
| Java listener receives nothing despite PING OK | PING ran on a different connection; subscriber hasn't subscribed | Track subscriber ACK and readiness separately |
| SUBSCRIBE causes GET commands to "hang" | Using RESP2 subscriber connection for normal commands | Dedicated Pub/Sub connection |
| redis-cli does not run UNSUBSCRIBE | Interactive CLI is in subscribe mode | Ctrl+C; use a client library to unsubscribe |
| One event processed twice | Exact channel and pattern both match; publisher retry | Deduplicate by event ID and avoid overlapping subscriptions |
| PUBSUB CHANNELS omits patterns | Command only lists exact-match active channels | Use PUBSUB NUMPAT and app metrics |
| NUMSUB returns 0 yet messages arrive | Pattern-only subscriber or another Cluster node | Interpret command definition and scope properly |
| Cluster publish returns small count | PUBLISH count is local node only | Do not treat as cluster-wide total |
| Java queue grows unboundedly | Slow handler, no backpressure limits | Bounded queue/coalesce or Streams |
| Redis disconnects slow subscriber | Output buffer exceeded limit | Reduce fan-out, process quickly, monitor; don't raise buffer infinitely |
| Cache stale after reconnect | Messages lost during gap | Reconcile version from source |
| Tenant sees another tenant's messages | Overly broad channel ACL or gateway lacks recipient check | Tighten ACLs, prefixes, domain authorization |
| Pub/Sub not isolated across SELECT DBs | Channels are global within an instance | Namespace by environment / separate Redis |
| API mixes PUBLISH with job queues | Confusing broadcast with worker assignment | Redis Streams / queue with ACK |
| Messages too large | Sending full documents instead of ID/version | Small payloads; fetch details separately |
| Sharded messages not received | Using SUBSCRIBE with SPUBLISH or wrong slot routing | SSUBSCRIBE on right shard with cluster-aware client |

### 22.1. Practical troubleshooting checklist

When notifications are not arriving:

1. Verify publisher and subscriber point to the **same Redis deployment**, TLS/ACL settings, and exact channel string.
2. Check whether the subscriber **received the ACK** after connecting/reconnecting.
3. Inspect Redis `PUBSUB CHANNELS`, `NUMSUB`/`NUMPAT` in the appropriate node scope.
4. Check whether callbacks are throwing exceptions or the executor buffer is full.
5. Check output-buffer disconnects and reconnect counts in telemetry.
6. If using Cluster, confirm whether commands are global or sharded Pub/Sub.
7. If messages were sent while the subscriber was offline, **do not look in the Redis channel to replay them**; query the durable source.

Do not use `MONITOR` in production as a routine diagnostic tool: it can increase load, expose payloads, and requires administrative privileges. Use metrics, tracing, and bounded logging first.

## 23. Guided practice exercises with solutions

The following exercises use the `lab:pubsub:` namespace to avoid application collisions, require a **lab** Redis instance, and at least two terminals. Do not run `FLUSHALL` or destructive admin commands on shared Redis. Sharded Pub/Sub examples require Redis 7.0+ and appropriate deployment/routing.

### Exercise 1 — PUBLISH with no subscribers

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:ex1 "first event"
```

**Task:** explain why the result is typically 0 and whether the message `first event` is stored by Redis for terminal A to receive if it subscribes 10 seconds later.

**Answer:** 0 means no clients were counted as delivered to within the command/node scope; Pub/Sub stores no history, so new subscribers receive no replay.

### Exercise 2 — PUBLISH after one subscriber has ACKed

Terminal A:

```bash
redis-cli SUBSCRIBE lab:pubsub:ex2
```

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:ex2 "hello"
```

**Task:** identify the three elements of the `subscribe` and `message` frames, and determine the return value of PUBLISH on standalone Redis with one direct subscriber.

**Answer:** ACK `["subscribe","lab:pubsub:ex2",1]`; message `["message","lab:pubsub:ex2","hello"]`. PUBLISH typically returns 1; it does not guarantee callback processing or user visibility. Use Ctrl+C to exit terminal A.

### Exercise 3 — Fan-out to two subscribers

Open A and C both running:

```bash
redis-cli SUBSCRIBE lab:pubsub:ex3
```

B publishes:

```bash
redis-cli PUBLISH lab:pubsub:ex3 "broadcast"
```

**Task:** observe whether both A and C receive the same message. Can this channel be used as a queue so that **only one** worker sends an email?

**Answer:** Both A and C receive it; this is broadcast, not per-worker task distribution. Sending emails requires a job queue/Streams and idempotency.

### Exercise 4 — Difference between publishing before and after SUBSCRIBE

```text
T1 publisher sends "A"
T2 subscriber runs SUBSCRIBE and receives ACK
T3 publisher sends "B"
```

**Task:** does the subscriber receive A, B, or both? What happens if the subscriber reconnects between T2 and T3?

**Answer:** in a fault-free run, only B is received. If disconnected right when B is published, B can also be missed. Reconnect does not replay A or B.

### Exercise 5 — PSUBSCRIBE and patterns

Terminal A:

```bash
redis-cli PSUBSCRIBE 'lab:pubsub:ex5:*'
```

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:ex5:a one
redis-cli PUBLISH lab:pubsub:ex5:b two
redis-cli PUBLISH lab:pubsub:ex4:a other
```

**Task:** determine which messages A receives and the components of `pmessage`.

**Answer:** A receives `one` and `two`, not `other`. A `pmessage` frame contains type, pattern, original channel, and payload.

### Exercise 6 — One connection subscribing to exact and pattern simultaneously

Suppose Java code runs:

```text
SUBSCRIBE lab:pubsub:ex6:a
PSUBSCRIBE lab:pubsub:ex6:*
PUBLISH lab:pubsub:ex6:a "x"
```

**Task:** why can the listener receive two callbacks for one PUBLISH? What must be done if the callback triggers important side effects?

**Answer:** one callback is `message` for the exact channel, and one is `pmessage` for the pattern. Avoid overlapping subscriptions or use an event ID and an idempotency store to prevent duplicate processing.

### Exercise 7 — Unsubscribing one channel while keeping another

A Java application's subscriber has registered:

```text
SUBSCRIBE channel:A channel:B
PSUBSCRIBE channel:*
```

**Task:** after calling `UNSUBSCRIBE channel:A`, which messages can continue arriving at the listener? If calling `UNSUBSCRIBE` with no arguments, does the subscription count reach 0? Which additional command must be called?

**Answer:** B and the pattern remain; A can still arrive via the `channel:*` pattern. Unsubscribing all direct channels still leaves the pattern, requiring `PUNSUBSCRIBE`. Do not mistake the ACK count for the server's subscriber count.

### Exercise 8 — Using PUBSUB introspection

Terminal A directly subscribes to `lab:pubsub:ex8:a`; C only runs `PSUBSCRIBE lab:pubsub:ex8:*`. B runs:

```bash
redis-cli PUBSUB CHANNELS 'lab:pubsub:ex8:*'
redis-cli PUBSUB NUMSUB lab:pubsub:ex8:a lab:pubsub:ex8:b
redis-cli PUBSUB NUMPAT
```

**Task:** explain why NUMSUB for `ex8:b` is 0 even though C can receive a PUBLISH to channel b. On Cluster, what is the scope of these results?

**Answer:** NUMSUB counts only direct subscribers, excluding pattern-only listeners; Cluster introspection only covers the node's Pub/Sub context, not a cluster-wide total.

### Exercise 9 — Reconnect and missed state

A service updates a course version from 4 to 5 and then 6 while the subscriber is disconnected; after reconnecting it receives a version 7 message.

**Task:** how do you ensure the cache reflects the latest version 7 without receiving messages 5 and 6?

**Answer:** the subscriber re-subscribes, and after ACK reads state/version from the DB or authoritative Redis store; it applies updates only if the version is newer. Pub/Sub is just a trigger; the authoritative data source supplies the final state.

### Exercise 10 — Subscription lifecycle with Java

Design a Java service:

```text
start -> connectPubSub -> addListener -> SUBSCRIBE
     -> ACK -> ACTIVE
stop  -> UNSUBSCRIBE -> close connection -> CLOSED
```

**Task:** explain why you must listen for the ACK, why a separate publisher connection is needed, when the application is considered ready, and what happens if callbacks perform slow I/O.

**Answer:** an open Redis connection does not mean subscribing succeeded. Separating connections avoids subscribed-mode conflicts; blocking listeners slow down socket reads and fill buffers. Use a bounded queue/executor, monitor overload, and reconcile on lost messages.

### Exercise 11 — Pub/Sub vs. Redis Streams

Given three requirements:

1. An online gateway needs to know "course updated" and can fetch the new state itself.
2. A system must send 100% of invoices/emails after payment, and workers may be offline for 10 minutes.
3. A live dashboard needs presence signals without needing history.

**Suggested answers:** (1) Pub/Sub + state/version/TTL; (2) database outbox + Redis Streams/queue with ACK/idempotency; (3) Pub/Sub is suitable if "current presence" can be fetched from an appropriate state store.

### Exercise 12 — Sharded Pub/Sub on Redis Cluster

On Redis 7.0+ with Cluster, describe:

```text
SPUBLISH lab:pubsub:{tenant-1}:updates "refresh"
SSUBSCRIBE lab:pubsub:{tenant-1}:updates
```

**Task:** why must commands route to the right slot, why does ordinary `SUBSCRIBE` not receive messages from `SPUBLISH`, and why does putting every tenant under `{all}` create a hot shard?

**Answer:** sharded Pub/Sub uses hash slots; subscribers must listen to the shard channel via SSUBSCRIBE. Global and sharded are separate mechanisms. A shared tag concentrates all traffic onto a single slot/shard.

### Exercise 13 — Calculating fan-out bandwidth

A publisher sends 1,500 messages/s, 2 KiB each, to 50 matching subscribers.

\[
\text{payloadOutbound} =1500\times2048\times50
=153600000\ \mathrm{byte/s}
\]

**Task:** convert to MB/s and explain why this figure excludes network/cluster bus overhead.

**Answer:** about 153.6 MB/s (decimal); actual traffic can be higher due to RESP framing, TCP/TLS, cluster forwarding, and application buffering.

### Exercise 14 — ACLs and logical databases

Service A uses `SELECT 0`, service B uses `SELECT 1` on the same standalone Redis. Both subscribe/publish to `learning:course:published`.

**Task:** is isolation guaranteed between the two DBs? How do you prevent a dev service from hearing prod messages?

**Answer:** no; Pub/Sub channels are not scoped by SELECT. Use environment prefixes, channel ACLs, and separate Redis deployments if real isolation is needed.

### Exercise 15 — Checking message loss when output buffer fills

A subscriber handles 100 messages/s while a publisher emits 10,000 messages/s averaging 512 bytes with many broad patterns.

**Task:** predict buffer/latency behavior, describe the disconnect mechanism, and propose two approaches—one for "droppable" notifications and one for "must-not-lose" jobs.

**Answer:** output buffers/queues grow, risking disconnects; for notifications, coalesce and reconcile state; for mandatory jobs, use a durable stream/queue, backpressure/ACK, and monitoring.

## 24. Self-check questions

1. Why doesn't a publisher need to know how many subscriber instances exist?
2. Does PUBLISH act on a Redis key or on a separate channel routing mechanism?
3. Is PUBLISH returning 0 a command error?
4. Does PUBLISH returning 1 guarantee the user saw the message?
5. On Redis Cluster, does the PUBLISH return count include every subscriber across the entire cluster?
6. Will two workers both running `SUBSCRIBE email:send` both receive the same message?
7. Can you retrieve message history using `GET channelName`?
8. How many elements are in a `subscribe` reply, and what does `count` mean?
9. Why should an app wait for the subscribe ACK before marking a listener ready?
10. Does a client that was offline during PUBLISH receive a replay when coming back online?
11. Is Redis Pub/Sub at-most-once, at-least-once, or exactly-once?
12. Why might `UNSUBSCRIBE` with no arguments still leave a connection in the subscribed state?
13. Does `PUNSUBSCRIBE` remove exact-channel subscriptions?
14. How do you typically exit `redis-cli` when it is running `SUBSCRIBE`?
15. Is pattern `orders:*` a regular expression?
16. How does a `pmessage` frame differ from a `message` frame?
17. Why can one message trigger two callbacks on the same connection?
18. Which types of commands can a RESP2 subscriber connection send?
19. Does RESP3 allow other commands while subscribed, and why should connections still be separated?
20. When a subscriber socket disconnects, what happens to its subscriptions?
21. Does auto-reconnect mean messages lost in the gap will be resent?
22. Why must desired subscriptions and active subscriptions be tracked separately?
23. How does subscriber readiness differ from a Redis `PING` result?
24. Why shouldn't a Lettuce callback run a blocking database query?
25. Does `PUBSUB CHANNELS` show channels that only have pattern subscribers?
26. Does `PUBSUB NUMSUB` include pattern-only subscribers?
27. Does `PUBSUB NUMPAT` count unique clients or pattern subscriptions?
28. Why can `PUBLISH` increase bandwidth proportionally to the number of subscribers?
29. How does Redis's output-buffer limit protect memory?
30. How does Redis Cluster global Pub/Sub differ from sharded Pub/Sub?
31. Must `SPUBLISH` be paired with `SUBSCRIBE` or `SSUBSCRIBE`?
32. Can a single `SSUBSCRIBE` command subscribe to arbitrary shard channels across different slots?
33. Why don't `SELECT 0` and `SELECT 1` isolate Pub/Sub?
34. Do Redis ACL key patterns automatically replace channel ACLs?
35. When can Pub/Sub be used for cache invalidation?
36. When are Streams, consumer groups, and ACKs required?
37. Does a JSON payload containing an `eventId` automatically get deduplicated by Redis?
38. Why do notifications need a version/sequence if handlers run concurrently?
39. Is Pub/Sub suitable for audit logs and financial transactions?
40. When a client disconnects for 5 seconds, how can stale cache entries be detected and fixed without replaying all missed messages?

## 25. Implementation checklist and summary

| Item | What to verify |
|---|---|
| **Purpose** | Live notification/broadcast or must-not-lose job? |
| **Correct commands** | PUBLISH/SUBSCRIBE, PSUBSCRIBE, or SPUBLISH/SSUBSCRIBE |
| **Lifecycle** | Connect, SUBSCRIBE, wait for ACK, ACTIVE, UNSUBSCRIBE, close |
| **Connections** | Separate publisher connection and subscriber connection |
| **Protocol** | RESP2 restrictions and RESP3 push frames |
| **Channel naming** | App/environment/tenant prefix, never accept arbitrary raw channels |
| **Payload** | Schema version, eventId, entity/version, byte limit |
| **Ordering** | Do not infer handler completion order when multi-threaded |
| **Delivery** | At-most-once, no replay, no handler ACK |
| **Reconnect** | Backoff, jitter, auto re-subscribe per client version |
| **Reconcile** | Durable state/version to repair message-loss gaps |
| **Backpressure** | Bounded queues, output buffer metrics, drop/coalesce policy |
| **Security** | Channel ACLs, TLS, tenant checks, do not log sensitive payloads |
| **Cluster** | Global vs. sharded Pub/Sub, slot routing, node-local counts |
| **Monitoring** | PUBSUB CHANNELS/NUMSUB/NUMPAT, CLIENT LIST, app counters |
| **Durability** | Use Streams/outbox/database if events must not be lost |
| **Tests** | Two terminals, multiple subscribers, offline gap, reconnect/failover |

### Command cheat sheet

| Command | Effect | Key points to remember |
|---|---|---|
| `PUBLISH channel msg` | Publish a message | Returns client count Redis sent to, not a processing ACK |
| `SUBSCRIBE channel...` | Subscribe to exact channels | Receives subscribe ACK and message pushes |
| `UNSUBSCRIBE channel...` | Cancel exact subscriptions | Does not automatically cancel patterns |
| `PSUBSCRIBE pattern...` | Subscribe to glob channels | Receives `pmessage` and can trigger duplicate callbacks |
| `PUNSUBSCRIBE pattern...` | Cancel pattern subscriptions | Needed to bring count to 0 if patterns remain |
| `PUBSUB CHANNELS` | View exact channels with subscribers | Not a channel history |
| `PUBSUB NUMSUB` | Count direct subscribers per channel | Excludes pattern-only clients |
| `PUBSUB NUMPAT` | Count pattern subscriptions | Not unique users |
| `SPUBLISH` | Publish to shard channel | Redis 7.0+, slot-routed |
| `SSUBSCRIBE` | Listen to sharded channels | Cannot be substituted with SUBSCRIBE |
| `SUNSUBSCRIBE` | Cancel sharded subscription | Separate from global UNSUBSCRIBE |
| `XADD/XREADGROUP/XACK` | Store/read/ACK in Streams | Use when durability and retries are needed |

**Conclusion:** `PUBLISH` and `SUBSCRIBE` provide a straightforward way to **broadcast real-time notifications**: publishers emit to a channel and active subscribers receive messages in a stream. To use them properly, you must understand the **connection-bound subscription lifecycle**, ACKs, and channel-switching/unsubscription states; never treat the `PUBLISH` return count as proof a handler finished; and never assume reconnecting replays missed messages. Combine Pub/Sub with durable data/versions when state synchronization is needed, and move to Redis Streams/outbox whenever every single event must be processed.

### Official Redis documentation

- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) — semantics, protocol, at-most-once, patterns, and sharded Pub/Sub.
- [PUBLISH](https://redis.io/docs/latest/commands/publish/) — publishing messages and reply count meaning.
- [SUBSCRIBE](https://redis.io/docs/latest/commands/subscribe/) / [UNSUBSCRIBE](https://redis.io/docs/latest/commands/unsubscribe/) — subscribing/unsubscribing exact channels.
- [PSUBSCRIBE](https://redis.io/docs/latest/commands/psubscribe/) / [PUNSUBSCRIBE](https://redis.io/docs/latest/commands/punsubscribe/) — glob pattern subscriptions.
- [PUBSUB CHANNELS](https://redis.io/docs/latest/commands/pubsub-channels/), [PUBSUB NUMSUB](https://redis.io/docs/latest/commands/pubsub-numsub/), [PUBSUB NUMPAT](https://redis.io/docs/latest/commands/pubsub-numpat/) — introspection.
- [Sharded Pub/Sub](https://redis.io/docs/latest/develop/pubsub/#sharded-pubsub) / [SSUBSCRIBE](https://redis.io/docs/latest/commands/ssubscribe/) / [SPUBLISH](https://redis.io/docs/latest/commands/spublish/) — shard-based routing.
- [Redis Pub/Sub with Lettuce](https://redis.io/docs/latest/develop/use-cases/pub-sub/java-lettuce/) — Java publisher/subscriber lifecycle examples.
- [Redis Pub/Sub with Jedis](https://redis.io/docs/latest/develop/use-cases/pub-sub/java-jedis/) — Java listener examples.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — storing messages, consumer groups, ACKs, and replay.
- [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — automatic notifications on key changes; distinct from application `PUBLISH`.
