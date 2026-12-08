# PSUBSCRIBE and Pattern-Based Channel Routing

In a system with many services, notifications may appear across hundreds of channels: `orders:created`, `orders:paid`, `orders:cancelled`, `inventory:changed`, `notifications:user:42`, or region/tenant-scoped channels. If an application had to call `SUBSCRIBE` individually for every channel name and constantly update that list, management would quickly become complex. Redis provides **`PSUBSCRIBE`**, allowing clients to subscribe to **channel patterns** and receive messages published to any channel matching the pattern.

`PSUBSCRIBE` is useful for notification routers, change-monitoring services, real-time UI updaters, or consumers sharing the same responsibility across many channels. However, you must understand its limits: Redis Pub/Sub is a mechanism for **pushing messages to connected subscribers**, not a durable queue. It does not automatically store messages, support replay, provide consumer groups, acknowledge processing, or guarantee exactly-once delivery.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the Redis module. It focuses on `PSUBSCRIBE`/`PUNSUBSCRIBE` syntax, glob matching rules, namespace-based routing, the `pmessage` format, overlapping subscriptions, state inspection, Java subscriber design, and choosing between Pub/Sub and Redis Streams.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish exact-channel `SUBSCRIBE` from pattern-based `PSUBSCRIBE`.
- Use `*`, `?`, `[abc]`, character ranges, and escaping in Redis globs.
- Design channel names with stable namespaces, avoiding overly broad patterns and delimiter misconceptions.
- Predict which messages are delivered to a pattern subscriber and decode `pmessage`.
- Distinguish `message`, `pmessage`, `psubscribe`, and `punsubscribe` in the protocol.
- Explain why **a single `PUBLISH` can produce multiple notifications to the same client** when multiple subscriptions match.
- Remove specific patterns with `PUNSUBSCRIBE`, understanding subscription counts and connection state.
- Inspect the system with `PUBSUB CHANNELS`, `PUBSUB NUMSUB`, and `PUBSUB NUMPAT` without misinterpreting metrics.
- Write a Java subscriber using Jedis handling routing, connection closing, reconnects, and idempotency when needed.
- Choose **Redis Streams** instead of Pub/Sub when persistence, replay, or reprocessing is required.

## 2. Reviewing the Redis Pub/Sub model

Redis Publish/Subscribe has three roles:

1. **Publisher:** sends a payload to **one specific channel name** using `PUBLISH channel message`.
2. **Channel:** a logical name used for delivery; not a Redis key storing values.
3. **Subscriber:** a Redis connection directly subscribed to a channel or a pattern to receive pushed messages.

```mermaid
flowchart LR
    P["Publisher"] -->|"PUBLISH app:orders:created payload"| R["Redis Pub/Sub"]
    R -->|"Channel matches app:orders:*"| A["Subscriber A: PSUBSCRIBE"]
    R -->|"Exact channel"| B["Subscriber B: SUBSCRIBE app:orders:created"]
    R -.->|"No match"| C["Subscriber C: PSUBSCRIBE app:users:*"]
```

Example:

```redis
PUBLISH demo:notify:orders:created "{\"orderId\":\"O-101\"}"
```

Redis delivers the message to connections **currently** subscribed to `demo:notify:orders:created` or a pattern matching that channel name. The publisher does not need to know which clients are listening.

### 2.1. A channel is not a Redis key

`PUBLISH demo:notify:orders:created "..."` does not create a Redis String/Hash/Stream key with the same name. Thus:

```redis
EXISTS demo:notify:orders:created
GET demo:notify:orders:created
```

is not a way to read Pub/Sub history. Unless the application separately created a data key with that name, `EXISTS` returns `0` and `GET` returns null. A channel can have active subscribers without any Redis key of that name existing.

### 2.2. Received if subscribed, dropped otherwise

Pub/Sub has **at-most-once delivery** semantics: Redis pushes messages to clients subscribed at dispatch time; if a client disconnects, errors during handling, or fails to receive the message, Redis does not keep it for later redelivery. Consequently:

- `PUBLISH` returning success **does not prove subscriber business logic completed**.
- A subscriber started **after** publish time will not receive earlier messages.
- There is no `ACK` or `XPENDING` specific to Pub/Sub.
- When retry/replay is required, use Streams or a persistent message broker.

### 2.3. Pattern subscriptions differ from "multiple consumers sharing work"

If two subscribers listen to the same pattern:

```redis
PSUBSCRIBE demo:notify:orders:*
```

then **both** receive matching messages while connected. Redis does not distribute messages such that "one of the two workers processes it". Pub/Sub is **fan-out**, not a load-balanced queue or consumer group.

## 3. PSUBSCRIBE: syntax and behavior

Syntax:

```redis
PSUBSCRIBE pattern [pattern ...]
```

Available since Redis **2.0.0**. Each argument is a glob pattern matched against **channel names**:

```redis
PSUBSCRIBE demo:notify:orders:*
```

The subscriber receives messages published to:

```text
demo:notify:orders:created
demo:notify:orders:paid
demo:notify:orders:cancelled
demo:notify:orders:shipping:dispatched
```

It does not receive channels like:

```text
demo:notify:users:created
demo:cache:orders:changed
orders:created
```

**Important:** Redis **does not** open a separate channel upon subscribing. It registers a matching rule; when `PUBLISH` runs, Redis matches the channel name against currently registered patterns.

### 3.1. One command can specify multiple patterns

```redis
PSUBSCRIBE demo:notify:orders:* demo:notify:inventory:*
```

This client receives two groups of notifications. The connection's pattern count is `2` if no other subscriptions exist.

### 3.2. PUBLISH does not use patterns

A publisher only publishes to a specific channel:

```redis
PUBLISH demo:notify:orders:paid "{\"orderId\":\"O-101\"}"
```

Do not call `PUBLISH demo:notify:orders:* ...` expecting to "send to all orders channels". In `PUBLISH`, `*` is simply a **literal part of the channel name**. Redis does not expand wildcards on publish.

### 3.3. Difference from SUBSCRIBE

| Goal | Appropriate command | Scope |
| --- | --- | --- |
| Listen strictly to `orders:created` | `SUBSCRIBE orders:created` | Exact channel name |
| Listen to all channels prefixed with `orders:` | `PSUBSCRIBE orders:*` | Glob match |
| Listen to channels `orders:a1`, `orders:b1` | `PSUBSCRIBE orders:?1` | Single arbitrary character |
| Listen to exact `orders:created` and `inventory:changed` | `SUBSCRIBE orders:created inventory:changed` | Two specific channels |
| Remove one pattern while keeping others | `PUNSUBSCRIBE pattern` | Remove specific pattern |

`SUBSCRIBE orders:*` is **not** equivalent to `PSUBSCRIBE orders:*`: with `SUBSCRIBE`, Redis treats the string `orders:*` as an exact channel name.

## 4. Redis glob rules

`PSUBSCRIBE` supports glob rules on channel names, similar to many pattern-matching operations in Redis. These are **not regex** and do not use SQL `LIKE` syntax.

| Pattern | Meaning | Matching examples |
| --- | --- | --- |
| `*` | Zero or more characters | `h*llo` → `hllo`, `hello`, `heeeello` |
| `?` | Any single character | `h?llo` → `hello`, `hallo` |
| `[ae]` | Any character in the set | `h[ae]llo` → `hello`, `hallo` |
| `[a-c]` | Any character in the range | `event:[a-c]` → `event:a`, `event:b`, `event:c` |
| `[^ae]` | Any character not in the set | `h[^ae]llo` does not match `hello` or `hallo` |
| `\` | Escapes metacharacters to match literally | Must ensure shell/client preserves the escape byte |

### 4.1. `*` can match the empty string

```redis
PSUBSCRIBE demo:event:*
```

This pattern can match both `demo:event:` (with no suffix) and `demo:event:created`. Do not assume `*` requires at least one character.

### 4.2. `*` is not bounded by colons

Consider the pattern:

```redis
PSUBSCRIBE demo:notify:orders:*
```

It matches:

```text
demo:notify:orders:created
demo:notify:orders:created:priority:high
demo:notify:orders:
```

Redis **does not treat `:` as a hierarchical delimiter with special semantics**. Therefore, `*` can span multiple application-defined "levels".

If the business logic only wants a single suffix segment, you can:

- Name channels so the event-type segment never contains extra `:`.
- Upon receipt, **validate the channel name structure** in router code.
- Use exact channels if the event set can be enumerated explicitly.

Do not use glob patterns as a JSON parser or a channel-name schema validator.

### 4.3. `?` and Unicode data

`?` represents one character position in Redis glob matching. For channels with multi-byte Unicode, do not build business logic assuming "one `?` = one complete Vietnamese letter" without testing the library and encoding. It is best to use stable ASCII channel names for critical routing and put natural display names inside the payload.

### 4.4. Escaping special characters

A system with channels containing a literal `*`, such as `demo:literal:*`, must escape it when registering a pattern matching that name instead of treating `*` as a wildcard. Backslashes may be processed an extra layer by shells, JSON, Java string literals, or Redis CLI; test the actual bytes transmitted.

Pattern-level example (not a full shell command):

```text
demo:literal:\*
```

In a Java string, to send a backslash you usually must write `"demo:literal:\\*"` so the runtime value contains one backslash before the asterisk. To avoid ambiguity, when only a few channels have special names, consider exact `SUBSCRIBE` instead of pattern escaping.

### 4.5. Patterns should be treated as case-sensitive

Redis glob matching is normally **case-sensitive**. `demo:Orders:*` and `demo:orders:*` should not be treated as the same namespace. Standardize channel naming on lowercase ASCII and test publish/subscribe paths to avoid missed messages due to casing mismatches.

## 5. Designing channel namespaces for large systems

Suppose an e-commerce platform has three groups:

```text
demo:notify:orders:created
demo:notify:orders:paid
demo:notify:orders:cancelled

demo:notify:inventory:changed
demo:notify:inventory:low-stock

demo:notify:users:registered
demo:notify:users:blocked
```

Subscribers:

| Consumer | Pattern | Purpose |
| --- | --- | --- |
| Order notification service | `demo:notify:orders:*` | Receive order changes |
| Inventory dashboard | `demo:notify:inventory:*` | Update stock status |
| Global monitor | `demo:notify:*` | Observe all notification types |
| Exact order-created listener | `SUBSCRIBE demo:notify:orders:created` | Only created events |

```mermaid
flowchart TD
    P["PUBLISH demo:notify:orders:paid"] --> R["Redis"]
    R --> A["PSUBSCRIBE demo:notify:orders:*"]
    R --> B["PSUBSCRIBE demo:notify:*"]
    R -.->|"No match"| C["PSUBSCRIBE demo:notify:inventory:*"]
    R -.->|"No match"| D["SUBSCRIBE demo:notify:orders:created"]
```

### 5.1. Naming conventions

A useful structure:

```text
<environment>:<service>:<entity>:<event-type>[:<scope>]
```

Examples:

```text
prod:orders:order:paid
prod:orders:order:cancelled
prod:inventory:stock:changed
```

Details to specify clearly in the contract:

- Precedence and meaning of each segment.
- Lowercase vs. mixed case.
- Whether event names use `-` or `_`.
- Whether segment count is fixed.
- Whether tenants and environments need separate instances/brokers.
- Who has permission to publish/subscribe to which channel groups.
- Whether event schemas or channel names need versioning.

**Namespaces make routing clearer; they do not automatically create a security boundary.** A broad pattern can listen to more channels than intended if ACL permissions allow it.

### 5.2. Tenants must be controlled beyond channel names

Example:

```text
tenant:42:orders:paid
tenant:99:orders:paid
```

`PSUBSCRIBE tenant:42:*` is merely subscription logic. If a client has broad subscribe permissions and sends `PSUBSCRIBE tenant:*`, separating channel names does not stop it from seeing other tenants' notifications. Configure **Redis ACLs for channels** and validate tenants in the application; never rely on user-supplied channel names as the sole boundary.

### 5.3. A channel name has no automatic schema

`PUBLISH` accepts string/byte payloads. Redis does not validate whether the payload is valid JSON, matches an event type, or follows a schema version. A reliable design defines an envelope:

```json
{
  "eventId": "evt-2048",
  "eventType": "order.paid",
  "version": 1,
  "occurredAt": "2026-11-29T00:00:00Z",
  "data": {
    "orderId": "O-101"
  }
}
```

Benefits: the router knows the event type, has an ID to guard against duplicate effects if needed, and consumers can reject invalid payloads. **`eventId` does not make Pub/Sub store messages or guarantee replay**; it is strictly application metadata.

## 6. Three-terminal redis-cli lab

To understand message flow, use three **separate connections** to the same test Redis. Never practice on production channels carrying sensitive data.

### 6.1. Terminal A: subscribe to a pattern

Run `redis-cli` interactively:

```redis
PSUBSCRIBE demo:notify:orders:*
```

Typical confirmation output:

```text
1) "psubscribe"
2) "demo:notify:orders:*"
3) (integer) 1
```

Key point: `1` is the **total number of active channel + pattern subscriptions on connection A**, not the number of listeners and not the number of events Redis has sent.

### 6.2. Terminal B: publish messages

On another `redis-cli`:

```redis
PUBLISH demo:notify:orders:created "O-101"
PUBLISH demo:notify:orders:paid "O-101"
PUBLISH demo:notify:inventory:changed "SKU-1"
PUBLISH demo:notify:orders:created:high "O-102"
```

Terminal A receives messages on `orders:created`, `orders:paid`, and `orders:created:high`, but does not receive `inventory:changed`.

Example message response in A:

```text
1) "pmessage"
2) "demo:notify:orders:*"
3) "demo:notify:orders:paid"
4) "O-101"
```

### 6.3. Terminal C: exact subscription

In a third `redis-cli` connection:

```redis
SUBSCRIBE demo:notify:orders:paid
```

Then Terminal B publishes again:

```redis
PUBLISH demo:notify:orders:paid "O-103"
```

Terminal A receives a `pmessage` containing both the pattern and channel, whereas Terminal C receives a `message` for the exact channel.

### 6.4. Why separate terminals are needed

Once a **RESP2** connection enters the subscribed state, it cannot arbitrarily run `SET`, `GET`, or `PUBLISH` like a regular command connection. Allowed commands in that state include `SUBSCRIBE`, `PSUBSCRIBE`, `UNSUBSCRIBE`, `PUNSUBSCRIBE`, `PING`, `QUIT`, `RESET` (and corresponding sharded commands on supported Redis versions).

With **RESP3**, Redis permits clients to send other commands while subscribed; nevertheless, in a Java application, you should still use a **dedicated Pub/Sub connection** to avoid mixing the push-message read loop with regular request/response traffic and to manage open/close lifecycles cleanly.

## 7. Response formats: message, pmessage, and acknowledgments

Redis Pub/Sub uses distinct notification types:

| Type | Key elements/values | When it appears |
| --- | --- | --- |
| `subscribe` | `subscribe, channel, count` | Exact channel subscription ACK |
| `psubscribe` | `psubscribe, pattern, count` | Pattern subscription ACK |
| `message` | `message, channel, payload` | Message via exact subscription |
| `pmessage` | `pmessage, pattern, channel, payload` | Message via pattern |
| `unsubscribe` | `unsubscribe, channel, count` | Channel removal ACK |
| `punsubscribe` | `punsubscribe, pattern, count` | Pattern removal ACK |

Data flow diagram:

```text
Publisher:
  PUBLISH demo:notify:orders:paid "O-101"

Exact subscriber:
  ["message", "demo:notify:orders:paid", "O-101"]

Pattern subscriber:
  ["pmessage",
   "demo:notify:orders:*",
   "demo:notify:orders:paid",
   "O-101"]
```

### 7.1. Pattern differs from channel

In `pmessage`:

- `pattern` is the **original registered pattern**, such as `demo:notify:orders:*`.
- `channel` is the **actual channel name used by the publisher**, such as `demo:notify:orders:paid`.
- `payload` is the message sent by the publisher, not the value of a Redis key.

If you use `pattern` as the event name, the router will only see `demo:notify:orders:*` for every message and won't be able to distinguish `created` from `paid`. **Business routing must normally be based on the actual `channel`**; `pattern` is useful to know which subscription triggered the delivery.

### 7.2. Count is the connection's total subscriptions

Suppose the same connection executes:

```redis
SUBSCRIBE demo:notify:orders:paid
PSUBSCRIBE demo:notify:orders:*
PSUBSCRIBE demo:notify:inventory:*
```

The `count` value in the respective confirmation replies typically increases to 1, 2, 3 when these are three new subscriptions. It does **not** reflect total subscribers across Redis or pending message count.

Only when all channel and pattern subscriptions are removed does `count` drop to `0`. Removing a single pattern does not exit the subscribed state if other subscriptions remain.

## 8. Overlapping subscriptions: one publish can be received multiple times

This is an important trap with `PSUBSCRIBE`.

### 8.1. Two patterns with overlapping scope

On **the same connection**:

```redis
PSUBSCRIBE demo:notify:orders:* demo:notify:*
```

The publisher publishes once:

```redis
PUBLISH demo:notify:orders:paid "O-501"
```

Because the channel matches **both patterns**, the connection can receive two `pmessage` notifications:

```text
["pmessage", "demo:notify:orders:*",
 "demo:notify:orders:paid", "O-501"]

["pmessage", "demo:notify:*",
 "demo:notify:orders:paid", "O-501"]
```

Do not conclude there were two `PUBLISH` calls. Redis dispatches per **matching subscription**, so even a single publish can trigger multiple Java callbacks.

### 8.2. Both SUBSCRIBE and PSUBSCRIBE

```redis
SUBSCRIBE demo:notify:orders:paid
PSUBSCRIBE demo:notify:orders:*
```

When a publisher sends to `demo:notify:orders:paid`, the connection can receive:

```text
["message",  "demo:notify:orders:paid", "O-502"]
["pmessage", "demo:notify:orders:*",
 "demo:notify:orders:paid", "O-502"]
```

Both an `onMessage` callback and an `onPMessage` callback can fire for a single business message.

### 8.3. Consequences for side effects

If the subscriber performs actions with side effects:

```text
onMessage:  send confirmation email
onPMessage: send confirmation email
```

the user could receive **two emails** from a single `PUBLISH`. Solutions:

- Design **non-overlapping** pattern subscriptions whenever possible.
- Designate a single handler responsible for side effects.
- Use `eventId` and an accurate deduplication store if the business logic cannot tolerate duplicates.
- Do not treat "only one Pub/Sub client" as a guarantee of once-only processing.

Beyond overlap, publishers can republish and subscribers can reconnect, altering delivery timing. If an effect must happen strictly once, an independent transaction/idempotency mechanism is required.

### 8.4. Do not use PUBLISH count as a processing ACK

`PUBLISH` returns an integer reflecting message distribution to subscribers per Redis rules. It **does not** indicate how many emails were successfully sent, how many database transactions committed, or how many consumers finished processing.

Especially with overlapping subscriptions and Redis Cluster, never infer the number of **business events executed once** from a single return count.

## 9. PUNSUBSCRIBE: removing exact patterns

Syntax:

```redis
PUNSUBSCRIBE [pattern ...]
```

On a connection holding these patterns:

```redis
PSUBSCRIBE demo:notify:orders:* demo:notify:inventory:*
```

To stop receiving the orders group:

```redis
PUNSUBSCRIBE demo:notify:orders:*
```

The connection still receives inventory events if `demo:notify:inventory:*` remains registered. With no arguments:

```redis
PUNSUBSCRIBE
```

Redis removes **all pattern subscriptions** on the connection, without automatically removing exact channel subscriptions registered via `SUBSCRIBE`.

### 9.1. PUNSUBSCRIBE differs from UNSUBSCRIBE

| Command | What does it remove? |
| --- | --- |
| `PUNSUBSCRIBE demo:notify:orders:*` | Only this exact pattern string |
| `PUNSUBSCRIBE` | All patterns on the connection |
| `UNSUBSCRIBE demo:notify:orders:paid` | Only this specific channel |
| `UNSUBSCRIBE` | All direct channel subscriptions |

If a client holds both exact-channel and pattern subscriptions, ending all of them requires removing both types. On Redis 6.2+, `RESET` is a way to take a connection out of the subscribed state, though in Java clients you should use the proper API and manage resources cleanly.

### 9.2. Removing a pattern does not act as a "negative filter"

`PUNSUBSCRIBE demo:notify:orders:*` removes **the subscription matching that pattern string**; it does not mean "remove every subscription matching any orders channel". If the client also subscribed to `demo:notify:*`, that broader pattern **continues receiving** orders messages until it is also removed.

Do not mistake `PUNSUBSCRIBE` for deleting a Redis key or altering published payloads. It only updates the connection's subscription list.

### 9.3. Limitation when testing PUNSUBSCRIBE from redis-cli

In interactive subscribed mode, some `redis-cli` versions only display the incoming message stream and use **Ctrl+C to exit**, disallowing typing `PUNSUBSCRIBE` like a normal prompt even though the Redis server supports that command while subscribed. That is a **CLI interface limitation**, not a Redis protocol restriction.

To practice removing one pattern while keeping the connection open:

- Use a Redis client that provides a `punsubscribe` API on the listening connection.
- In Java code, instruct the listener to remove the exact pattern when needed.
- Use `redis-cli` safely for observation; exit with Ctrl+C when finished experimenting.

Do not open a second `redis-cli` and call `PUNSUBSCRIBE` expecting to remove the first connection's subscriptions: subscription lists belong to **individual connections**.

## 10. PUBSUB CHANNELS, NUMSUB, and NUMPAT: checking the right metrics

Redis provides introspection commands to observe Pub/Sub:

```redis
PUBSUB CHANNELS
PUBSUB CHANNELS "demo:notify:*"
PUBSUB NUMSUB demo:notify:orders:paid
PUBSUB NUMPAT
```

Run these from a **separate control connection** (not the connection actively receiving push messages).

| Command | Information returned | Common confusion |
| --- | --- | --- |
| `PUBSUB CHANNELS [pattern]` | **Direct channels** currently having at least one exact subscriber, filterable by glob | **Does not list** channels with only pattern subscribers |
| `PUBSUB NUMSUB channel...` | Number of clients **directly SUBSCRIBEd** per channel | **Does not add** clients using only PSUBSCRIBE |
| `PUBSUB NUMPAT` | Number of **distinct patterns** subscribed to by clients | Not client count and not message count |

### 10.1. Why can NUMSUB return 0 while PSUBSCRIBE still works?

Suppose the system only has:

```redis
PSUBSCRIBE demo:notify:orders:*
```

and nobody called `SUBSCRIBE demo:notify:orders:paid`. Now:

```redis
PUBSUB NUMSUB demo:notify:orders:paid
```

can return `0` for that channel, even though the pattern subscriber **still receives** messages published to `demo:notify:orders:paid`. This is **expected behavior by NUMSUB's definition**, not evidence that Redis dropped the subscription.

Similarly, `PUBSUB CHANNELS "demo:notify:*"` can return an empty list when only pattern subscribers exist.

### 10.2. NUMPAT counts unique patterns, not clients

If three connections all subscribe to the exact same pattern:

```text
demo:notify:orders:*
```

then `PUBSUB NUMPAT` can be **1** because there is only **one distinct pattern** among active subscriptions, even though three clients subscribed. If one client additionally subscribes to `demo:notify:inventory:*`, the unique pattern count can become `2`.

Therefore, do not use `PUBSUB NUMPAT` as the count of running instances. To monitor subscriber health, each application should expose its own health signal, callback counts, reconnect counts, and last-received message age.

### 10.3. Info in Redis Cluster is node-local

In Redis Cluster, `PUBSUB CHANNELS`, `PUBSUB NUMSUB`, and `PUBSUB NUMPAT` report the **Pub/Sub state of the queried node**, not an automatically aggregated cluster-wide table. Understand the topology and query relevant nodes when building operational dashboards.

## 11. Connection types and subscribed state

A Redis connection serves two distinct workloads:

- **Request/response:** `GET`, `SET`, `PUBLISH`, inspecting `PUBSUB`.
- **Streaming/push:** `SUBSCRIBE` or `PSUBSCRIBE` to continuously receive messages.

Best practices in Java:

1. One dedicated connection for the potentially long-blocking `psubscribe` loop.
2. A separate connection / connection pool for publishers and data commands.
3. Keep callbacks free of long-running heavy work and wrap them with exception handling.
4. Maintain a clear lifecycle for startup, shutdown, unsubscribing, and reconnecting.
5. Implement dedicated health checks; **TCP connected** does not mean subscriptions have been confirmed.

### 11.1. Subscribe acknowledgment is a critical milestone

Suppose a publisher sends a message before the subscriber receives the `psubscribe` reply. There is no reason to assume that message will be replayed after registration finishes.

If a test requires exact timing, **wait for the `onPSubscribe` confirmation event** before publishing. This makes tests deterministic, though it **does not turn Pub/Sub into durable storage** across disconnections.

### 11.2. Re-subscribing is required on reconnect

If a connection drops, subscriptions bound to that connection terminate. The client or library may auto-reconnect depending on design, but application logic must ensure:

- When the new connection opens, **re-send** all patterns to listen to.
- Wait for subscription confirmation and update readiness state.
- During offline intervals, there is **no replay** of published messages.
- Avoid creating **two subscriber connections** listening to the same pattern when replacing an old connection if side-effect handlers must not duplicate.
- Cap retries/backoff to prevent connection storms when Redis has an outage.

### 11.3. Message ordering

Redis delivers messages to subscribers in publish order during normal operation. However, do not extend that into a guarantee of **global business-event timestamp order** when multiple publishers, connections, and networks are involved.

If you need strict ordering of changes for an entity:

- Include **sequence/version** in the payload.
- Check for late-arriving or duplicate events.
- Use a durable stream with offset/IDs if replay is needed.
- Do not infer order solely from callback arrival times across multiple threads.

## 12. Java with Jedis: PSUBSCRIBE and onPMessage

Example using **Jedis** with `JedisPubSub`. The `psubscribe(listener, patterns...)` API blocks the calling thread until subscriptions are canceled or the connection ends; therefore, run it on a dedicated worker/thread in real applications.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class PatternNotificationSubscriber {

    static final class RoutingListener extends JedisPubSub {
        @Override
        public void onPSubscribe(String pattern, int subscribedChannels) {
            System.out.println("Subscribed: " + pattern
                    + " (total=" + subscribedChannels + ")");
        }

        @Override
        public void onPMessage(
                String pattern, String channel, String message) {
            // Do not use pattern as a substitute for the actual channel name.
            if ("demo:notify:orders:created".equals(channel)) {
                onOrderCreated(message);
            } else if ("demo:notify:orders:paid".equals(channel)) {
                onOrderPaid(message);
            } else {
                onUnknownOrderEvent(channel, message);
            }
        }

        @Override
        public void onPUnsubscribe(String pattern, int subscribedChannels) {
            System.out.println("Unsubscribed: " + pattern
                    + " (total=" + subscribedChannels + ")");
        }

        private void onOrderCreated(String jsonPayload) {
            System.out.println("created event received");
            // Parse/validate payload and dispatch work to an appropriate worker.
        }

        private void onOrderPaid(String jsonPayload) {
            System.out.println("paid event received");
        }

        private void onUnknownOrderEvent(String channel, String payload) {
            System.out.println("unhandled channel: " + channel);
        }
    }

    public static void main(String[] args) {
        RoutingListener listener = new RoutingListener();

        // Use a separate Redis connection for long-lived subscriptions.
        try (Jedis subscriber = new Jedis("localhost", 6379)) {
            subscriber.psubscribe(listener, "demo:notify:orders:*");
            // This call blocks until unsubscribe/disconnect.
        }
    }
}
```

With this API:

- `onPSubscribe` confirms registration of a pattern.
- `onPMessage` receives **pattern, channel, payload**.
- `onPUnsubscribe` reflects pattern removal.
- `Jedis.psubscribe(...)` runs blocking; never invoke it on a web server's request-handling thread.
- `listener.punsubscribe(...)` can be called during shutdown to cleanly remove patterns (check how your client version handles concurrency).

This example uses unauthenticated local Redis strictly for learning. In production, enforce TLS, username/password or auth mechanisms, timeouts, backoff, and access controls. Do not log real customer payloads.

### 12.1. Java publisher uses a different connection

```java
import redis.clients.jedis.Jedis;

public final class NotificationPublisher {
    public static void main(String[] args) {
        String channel = "demo:notify:orders:paid";
        String payload =
            "{\"eventId\":\"evt-101\",\"eventType\":\"order.paid\","
                + "\"version\":1,\"data\":{\"orderId\":\"O-101\"}}";

        try (Jedis publisher = new Jedis("localhost", 6379)) {
            long recipients = publisher.publish(channel, payload);
            System.out.println("Redis delivery count = " + recipients);
        }
    }
}
```

`recipients` is a Redis delivery count signal, **not** the number of users who saw the notification or business handlers that finished.

### 12.2. Do not execute slow side effects in callbacks

If `onPMessage` makes a multi-second HTTP request or slow database write, the Pub/Sub receive loop can stall. Consider:

- Decoding quickly and **handing off to a bounded worker queue**.
- Having a clear policy when the queue is full: drop, alert, or fall back to a durable source.
- Monitoring backlog and processing throughput so one subscriber doesn't accumulate hundreds of MB of unprocessed messages.
- Never pretending an in-memory queue is durable storage across crashes.

For events that **must never be lost**, design from the start with Streams/consumer groups or a persistent message broker rather than merely adding an in-memory queue behind `PSUBSCRIBE`.

### 12.3. Route by channel or by eventType?

Both options have a place:

1. **Route by channel:** `demo:notify:orders:paid` → paid handler.
2. **Route by envelope:** read `eventType="order.paid"` from JSON.

A robust design checks **consistency between both**: e.g., payload `eventType="order.cancelled"` arriving on `orders:paid` signals a bug or untrusted data. Never trigger side effects based on a single unvalidated field.

### 12.4. Idempotency is not solved by Jedis callbacks

Two callbacks with identical payloads cannot tell you on their own whether it was:

- One publish matched by two patterns.
- Two publishes from the publisher.
- Two distinct events carrying identical business data.

For side effects that must avoid duplication, you need an **event ID and an exact processing-marker mechanism** per contract (database unique constraint, idempotency ledger, or equivalent). Do not store markers using separate check-then-write operations while assuming concurrency safety.

## 13. Redis Cluster: global Pub/Sub and sharded Pub/Sub

In Redis Cluster, **global Pub/Sub** using `PUBLISH`/`SUBSCRIBE`/`PSUBSCRIBE` can deliver messages across nodes. Redis forwards messages via cluster mechanisms so subscribers on other nodes still receive them when appropriately subscribed.

Trade-off: under high Pub/Sub load—especially many channels, subscribers, and patterns—cluster-wide message forwarding can increase inter-node traffic.

### 13.1. Sharded Pub/Sub from Redis 7.0

Redis 7.0 added:

```redis
SSUBSCRIBE shard-channel [shard-channel ...]
SPUBLISH shard-channel message
SUNSUBSCRIBE [shard-channel ...]
```

*Sharded Pub/Sub* routes by the hash slot of the **shard channel**, limiting propagation scope within Cluster. It is not an alternative syntax for `PSUBSCRIBE`.

| Requirement | Global Pub/Sub | Sharded Pub/Sub |
| --- | --- | --- |
| Subscribe by exact channel name | `SUBSCRIBE` | `SSUBSCRIBE` |
| Publish | `PUBLISH` | `SPUBLISH` |
| Subscribe by wildcard/glob | **`PSUBSCRIBE`** | No `SPSUBSCRIBE` equivalent |
| Propagation in Cluster | Can spread across nodes | Scoped to relevant shard/slot |
| Durability, replay | No | No |

**Do not expect `PSUBSCRIBE demo:*` to receive messages from `SPUBLISH demo:x ...`**: these commands belong to different Pub/Sub mechanisms. If a workload needs both wildcard routing and sharded messaging, you must design a bridge or explicit list of shard channels, then verify performance and correctness.

### 13.2. Counts in Cluster

Redis documentation notes:

- `PUBLISH` in Cluster can deliver messages to subscribers on other nodes, but **the returned client count only counts clients on the node that received the publish command**, not total cluster subscribers.
- `PUBSUB CHANNELS`, `NUMSUB`, and `NUMPAT` report within the scope of the **queried node**.
- Do not use these numbers to count how many workers processed an event system-wide.

In multi-node systems, application telemetry (messages received/processed, connection state, internal lag) must be collected from each subscriber instance, not solely by querying one Redis node.

## 14. Processing cost with many patterns

Redis handles `PUBLISH` with complexity typically described as **O(N + M)**, where:

- `N` is the number of clients directly subscribed to the published channel.
- `M` is the total number of pattern subscriptions Redis must evaluate for matches.

`PSUBSCRIBE` carries a cost proportional to the number of added patterns. With tens of thousands of patterns or many subscribers using numerous patterns, every publish can incur substantial matching overhead.

### 14.1. Example of an over-patterned anti-pattern

Anti-pattern:

```text
PSUBSCRIBE user:000001:*
PSUBSCRIBE user:000002:*
...
PSUBSCRIBE user:999999:*
```

A subscriber tracking millions of user IDs this way creates heavy Redis overhead per publish and operational complexity. Consider:

- Grouping by service/tenant/type when access rules permit.
- Using a relatively narrow pattern and routing by **channel** in code.
- Using direct subscriptions when the channel set is small, known, and rarely changes.
- Moving to Streams or another message broker if consumer count, guarantees, and traffic exceed Pub/Sub's sweet spot.

### 14.2. Channel names and payloads affect cost

Excessively long channel and pattern names increase matching work, while large payloads increase bandwidth and subscriber buffers. Guidelines:

- Keep channel names short, stable, and properly namespaced.
- Avoid sending entire large documents when only an event ID is needed.
- Enforce payload size limits and proper JSON/codec validation.
- Restrict the `*` pattern on shared Redis: it can receive every event allowed by ACLs, raising CPU/network usage and data exposure risk.

### 14.3. When a subscriber is too slow

Pub/Sub has no durable ACK or backpressure. If a client cannot read fast enough, its Redis output buffer grows and eventually hits the **client output buffer limit**, causing Redis to close the connection. Messages published while disconnected are lost for that client.

Monitor:

- Messages/s per channel and per subscriber.
- P95/P99 time from publish to callback.
- Internal queue size and utilization.
- Disconnect/reconnect counts.
- Output buffer status and network saturation.
- Parse/processing error rates and dropped event frequency.

Never resolve this by endlessly raising all buffers without memory limits and load controls.

## 15. Pub/Sub security: ACLs and namespace partitioning

A channel is a logical name; it does not create a security barrier on its own. Redis provides **ACLs for Pub/Sub channels** to restrict which channels an application may publish or subscribe to.

Example per-service policy:

```text
Order service:
  allowed to publish demo:notify:orders:*
  denied publishing demo:notify:users:*

Order dashboard:
  allowed to subscribe demo:notify:orders:*
  denied subscribing to other tenants' channels
```

In Redis ACLs on supported versions, **`&channel-pattern`** denotes channel permissions; it differs from **`~key-pattern`** used for Redis keys. Define ACLs by least privilege, test with dedicated accounts, and enforce appropriate TLS/auth.

**Special note for `PSUBSCRIBE` and ACLs:** under Redis ACL rules, `PUBLISH` and `SUBSCRIBE` validate channel names against allowed channel patterns; `PSUBSCRIBE`, however, requires the **subscribed pattern string to literally match an authorized channel pattern**. Thus, ACL `&tenant:42:*` may allow `PSUBSCRIBE tenant:42:*`, yet may not automatically allow `PSUBSCRIBE tenant:42:orders:*` merely because its scope is narrower. Explicitly declare the patterns clients actually need, test with least-privilege accounts, and verify against your deployed Redis version.

### 15.1. Do not use user-supplied patterns as access control

If a WebSocket client sends:

```json
{"subscribePattern":"tenant:*"}
```

and the backend blindly passes it to `PSUBSCRIBE` on a broadly privileged Redis connection, the client can receive other tenants' events.

Better design:

1. Authenticate user and tenant at the API layer.
2. Backend determines the **allowed channel/pattern list** from role/tenant.
3. Configure corresponding Redis ACLs for service accounts.
4. For sensitive payloads, send minimal info or use encryption/dedicated channels as required.
5. Do not expose sensitive channel names or eventIds in public logs.

### 15.2. Overlapping patterns can leak data across roles

For example, a client mistakenly granted permission to read both `tenant:42:orders:*` and `tenant:*`. The broad pattern feeds all tenants to the client even if the Java handler intends to only handle tenant 42. **Once data reaches the process, post-callback filtering is no longer complete isolation.**

Enforce access boundaries at **server ACLs, connections, and distribution architecture**, not solely in a switch/case after receiving the payload.

## 16. Keyspace notifications also use Pub/Sub, but differ from business events

Redis offers **keyspace/keyevent notifications**, emitting events when commands modify keys or keys expire. These also use Pub/Sub, so subscribers can use `SUBSCRIBE` and `PSUBSCRIBE` on conventional channel names.

Example after enabling the appropriate notification settings:

```redis
PSUBSCRIBE "__keyevent@0__:*"
```

This pattern can receive many Redis key event types from database 0, **not business notifications like "order.paid"**. It can generate heavy traffic in write-intensive environments.

### 16.1. Requires enabling notify-keyspace-events

Redis does not emit all notification types by default. Operators must configure `notify-keyspace-events` with the appropriate flags. For example, `E` enables keyevent and `x` enables expired events; in a test environment you can run:

```redis
CONFIG SET notify-keyspace-events Ex
SUBSCRIBE "__keyevent@0__:expired"
```

This only succeeds if the account has configuration admin permissions and environment policies allow it. **Do not enable broad settings in production just to experiment**, and do not assume expiration notifications arrive at the exact millisecond TTL hits 0: Redis uses both active and passive expiration.

### 16.2. Keyspace notifications are not an audit log

Keyspace events also travel over Pub/Sub, so:

- Offline subscribers miss events.
- There is no replay or ACK.
- Events reflect only configured Redis key changes.
- There is no guarantee of complete business auditing for external actions.

If accurate state auditing or change history is needed, emit dedicated durable events and define an authoritative source of truth.

## 17. Comparison with Redis Streams and other notification mechanisms

| Criterion | Redis Pub/Sub + PSUBSCRIBE | Redis Streams |
| --- | --- | --- |
| Wildcard channel name routing | **Yes** via `PSUBSCRIBE` | No equivalent wildcard subscription |
| Consumer offline during publish | **Messages dropped** for that consumer | Entries remain readable while retention allows |
| Message storage in Redis | No | Yes, per Stream key |
| Message IDs and replay | Not built-in | Stream IDs and `XRANGE`/`XREAD` |
| ACK and pending | No | Yes via `XREADGROUP`/`XACK` |
| Fan-out to all current subscribers | Yes | Requires designing consumers/groups/streams for target |
| Work sharing across group workers | No | Yes via consumer groups |
| Latency model | Real-time push, no durability | Streaming/reading with state and retention |

### 17.1. When to choose Pub/Sub?

Suitable for **ephemeral signals**:

- Real-time dashboard updates where clients can reload full state if a message is missed.
- "Cache invalidated" signals where the cache has a safe fallback/reconciliation path.
- Live presence/typing indicators, online counts, metrics that don't require capturing 100% of events.
- Triggers to refresh data when it can be re-fetched from the primary database.

Unsuitable as the **sole source of truth** for zero-loss requirements:

- Paid orders requiring fulfillment processing.
- Payments, refunds, quota deductions.
- Mandatory emails/notifications that must send even if workers were offline.
- Audit/compliance data requiring replay or reconciliation.

### 17.2. Combining Streams and Pub/Sub

A practical architecture:

```mermaid
flowchart TD
    A["Service writes event"] -->|"XADD"| B["Redis Stream / durable source"]
    B -->|"XREADGROUP + ACK"| C["Worker processes reliably per business logic"]
    C -->|"PUBLISH signal"| D["Redis Pub/Sub"]
    D -->|"PSUBSCRIBE demo:ui:*"| E["Realtime gateway"]
    E -->|"WebSocket/SSE"| F["Browser"]
    F -->|"Reload if message missed"| G["API reads state from DB"]
```

The Stream retains history and reprocessing capability; Pub/Sub merely **signals a change** so the UI updates quickly. If the gateway disconnects, the UI reloads state via API instead of expecting Pub/Sub replay.

However, separate `XADD` and `PUBLISH` calls do not form an atomic cross-system transaction, and publishers can still lose responses. Strict requirements need outbox/idempotency/recovery workflows on the write path.

## 18. Pattern-routing test suite

To test, use a test Redis instance, three separate connections (subscriber, publisher, state inspector), and **wait for subscribe ACK** before publishing. Do not rely on fixed timings like `sleep(100)`.

### 18.1. Testing `*`

Subscriber:

```redis
PSUBSCRIBE test:psub:orders:*
```

Publisher:

```redis
PUBLISH test:psub:orders:created "evt-1"
PUBLISH test:psub:orders:paid "evt-2"
PUBLISH test:psub:inventory:changed "evt-3"
PUBLISH test:psub:orders:created:high "evt-4"
```

Expect `pmessage` callbacks with IDs `evt-1`, `evt-2`, `evt-4`; no `evt-3`.

### 18.2. Testing `?`

Subscriber:

```redis
PSUBSCRIBE test:psub:zone:?
```

Publisher:

```redis
PUBLISH test:psub:zone:a "one"
PUBLISH test:psub:zone:ab "two"
```

Expect only `one` from the channel ending in exactly one ASCII character.

### 18.3. Testing character sets

```redis
PSUBSCRIBE test:psub:region:[ab]
```

Publish to `test:psub:region:a`, `test:psub:region:b`, and `test:psub:region:c`. Expect the first two channels.

### 18.4. Testing exact + pattern

One connection subscribes to:

```redis
SUBSCRIBE test:psub:orders:paid
PSUBSCRIBE test:psub:orders:*
```

Then publish once to `test:psub:orders:paid`. Expect **two notifications**: one `message` and one `pmessage`. This matters before designing side effects.

### 18.5. Testing two overlapping patterns

```redis
PSUBSCRIBE test:psub:orders:* test:psub:*
```

Publish one message to `test:psub:orders:paid`. Expect two `pmessage` callbacks with **different `pattern` values but identical `channel` and `payload`**.

### 18.6. Testing disconnection

Procedure:

1. Subscriber A subscribes and receives `psubscribe` ACK.
2. Publisher sends `evt-before`; verify A receives it.
3. Disconnect A.
4. Publisher sends `evt-offline`.
5. A opens a new connection and re-subscribes.
6. Publisher sends `evt-after`.

Expect A to receive `evt-after` but **no Pub/Sub replay of `evt-offline`**. Never assume Redis keeps a secret queue while A is disconnected.

### 18.7. Testing NUMSUB and NUMPAT

With only a pattern subscriber active, query:

```redis
PUBSUB NUMSUB test:psub:orders:paid
PUBSUB NUMPAT
```

Expect `NUMSUB` for the channel to possibly be `0` even though A receives messages; `NUMPAT` reflects active unique patterns on the queried node. Exact values depend on any other subscribers sharing the test Redis instance.

### 18.8. Testing PUNSUBSCRIBE

Using a Redis client capable of removing a pattern on **the same connection**:

1. Subscribe to `test:psub:orders:*` and `test:psub:inventory:*`.
2. Unsubscribe only `test:psub:orders:*`.
3. Wait for the `punsubscribe` ACK callback.
4. Publish `orders:paid` and `inventory:changed`.

Expect only inventory events **if no broader pattern still matches orders**.

### 18.9. Do not assume order across multiple matches in tests

When a channel matches two patterns, assert the **set of received events** and their `pattern/channel/payload` fields rather than hardcoding the order of the two callbacks unless your test strictly requires it. Tests should verify the exact expected count without relying on internal pattern-matching order outside the Redis contract.

## 19. Diagnostics: PSUBSCRIBE not receiving messages

When a subscriber receives no notifications, investigate in order:

1. **Same Redis instance / Cluster node?** Are publisher and subscriber pointed to the right environment and topology?
2. **Was `psubscribe` ACK received?** If published before the ACK, messages are not queued.
3. **Do pattern and channel match character-for-character?** Check uppercase, `:`, environment prefixes, tenants.
4. **Was `SUBSCRIBE` mistakenly used instead of `PSUBSCRIBE`?** With SUBSCRIBE, `*` is literal.
5. **Was `SPUBLISH` mistakenly used?** Sharded Pub/Sub differs from global `PUBLISH`.
6. **Is the connection still alive?** Did the subscriber time out, hit output-buffer-limit disconnect, or reconnect without re-subscribing?
7. **Does ACL permit the channel?** Check subscribe/publish permissions by channel pattern.
8. **Does the callback handle `pmessage`?** A handler implementing only `onMessage` will miss pattern callbacks.
9. **Did the payload/parser throw an exception?** The message may have arrived at transport and been dropped during handling.
10. **Misreading introspection?** `PUBSUB NUMSUB = 0` does not mean no pattern subscriber exists.
11. **Another broad pattern causing duplicates?** Inspect all subscriptions on the connection.
12. **Expecting replay?** Pub/Sub does not replay messages sent while offline.

### 19.1. Typical symptoms

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `PUBLISH` returns `0`, A sees nothing | No subscriber at send time, or count is node-local | Wait for subscribe ACK, check topology |
| `PSUBSCRIBE test:*` receives, `SUBSCRIBE test:*` does not | SUBSCRIBE matches literally | Use PSUBSCRIBE for globs |
| `onMessage` not invoked | Pattern subscription emits `pmessage` | Implement `onPMessage` |
| Callback runs twice with same payload | Pattern overlap or exact + pattern | Fix subscription scopes, deduplicate side effects |
| NUMSUB = 0 while callbacks work | NUMSUB counts exact subscribers only | Inspect patterns with NUMPAT and app metrics |
| Subscriber reconnects and misses events in between | At-most-once, no replay | Streams or API reload |
| Connection closes under heavy load | Output buffer / callback CPU / network | Optimize handlers, measure throughput, apply backpressure |
| Global PSUBSCRIBE misses SPUBLISH | Two distinct Pub/Sub mechanisms | Use matching SSUBSCRIBE |
| One tenant sees another tenant's events | Overly broad ACL/pattern | Lock down channel permissions, repartition |

## 20. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Subscribing with `SUBSCRIBE orders:*` expecting wildcards | Misses `orders:paid` channels | Use `PSUBSCRIBE orders:*` |
| Calling `PUBLISH orders:*` to broadcast to all channels | Redis publishes to a single channel literally named with `*` | Publish to concrete channels or controlled batches |
| Assuming `*` matches only one segment after `:` | Matches multi-level channels too | Validate channel names in router |
| Using `pattern` instead of `channel` to identify event type | Every event shares the pattern string | Route by actual channel and envelope |
| Using broad `*` pattern on shared Redis | Heavy load and potential data leaks | Narrow scope, configure ACLs |
| Forgetting overlapping patterns | Single publish triggers multiple callbacks | Avoid overlap / deduplicate side effects |
| Using `PUBSUB NUMSUB` to count PSUBSCRIBE listeners | Reports zero false-negatives | Use NUMPAT and app health checks |
| Treating `PUBLISH` result as completed processing count | Incorrect business metrics | Implement ACKs/idempotency at the right layer |
| Expecting messages to be saved while offline | Critical events lost | Use Streams / durable message broker |
| Using subscriber connection for GET/SET in RESP2 | Command errors or client hangs | Dedicated Pub/Sub connection |
| Not waiting for subscribe ACK in tests | Flaky tests dropping first message | Synchronize tests on ACK events |
| Writing slow callbacks | Disconnects and lost messages | Bounded worker queue or choose Streams |
| Removing one pattern and thinking all stopped | Broader patterns still receive | Manage full subscription set |
| Using PSUBSCRIBE to listen to SPUBLISH | Shard messages missed | Use SSUBSCRIBE for shard channels |
| Treating namespaces as security boundaries | Cross-tenant data leaks | Redis ACLs and backend auth |

## 21. Practice exercises

### Exercise 1 — Choosing the right command

Requirement: receive all `demo:shop:orders:...` events. Choose `SUBSCRIBE` or `PSUBSCRIBE`?

**Answer:**

```redis
PSUBSCRIBE demo:shop:orders:*
```

### Exercise 2 — Asterisk wildcard

Does pattern `news.*` match `news.tech.redis`?

**Answer:** Yes. `*` matches multiple characters, including dots, because Redis enforces no hierarchy boundaries on delimiters.

### Exercise 3 — Question mark wildcard

Does pattern `user:?` match `user:a`, `user:ab`, and `user:`?

**Answer:** Only `user:a` among those three examples.

### Exercise 4 — Literal publish

Does `PUBLISH news.* "hi"` deliver to every channel starting with `news.`?

**Answer:** No. It publishes to a single channel literally named `news.*`.

### Exercise 5 — Reading pmessage

```text
["pmessage", "orders:*", "orders:paid", "{\"id\":\"1\"}"]
```

**Question:** Which pattern matched, and which channel actually received the publish?

**Answer:** Pattern `orders:*`; channel `orders:paid`; payload is the JSON string.

### Exercise 6 — Two patterns

One connection subscribes to `orders:*` and `*`. A publisher publishes once to `orders:paid`. How many `pmessage` frames can the client receive?

**Answer:** Two, one per matching pattern.

### Exercise 7 — Exact and pattern

A client runs both `SUBSCRIBE orders:paid` and `PSUBSCRIBE orders:*`. One publish to `orders:paid` produces what message types?

**Answer:** One `message` and one `pmessage` on that connection.

### Exercise 8 — Subscription count

A connection has one exact channel and two patterns. What is `count` in the `punsubscribe` reply after removing one pattern?

**Answer:** `2`, because one channel subscription and one pattern subscription remain.

### Exercise 9 — NUMSUB

Only two clients run `PSUBSCRIBE orders:*`. Why can `PUBSUB NUMSUB orders:paid` return `0`?

**Answer:** NUMSUB does not count pattern subscribers.

### Exercise 10 — NUMPAT

Five connections all run `PSUBSCRIBE orders:*`. Is `PUBSUB NUMPAT` 5 or 1 if no other patterns exist on the node?

**Answer:** `1` because it counts **unique patterns**, not connections.

### Exercise 11 — Disconnection

A subscriber loses network for one minute while the publisher sends 50 messages. After reconnecting, does Redis automatically resend those 50 messages?

**Answer:** No. Pub/Sub has no persistence/replay; choose Streams if zero loss is required.

### Exercise 12 — Java callback

With `Jedis.psubscribe(listener, "orders:*")`, should the handler override `onMessage` or `onPMessage` to receive pattern messages?

**Answer:** `onPMessage(String pattern, String channel, String message)`.

### Exercise 13 — Cluster

Does a client running `PSUBSCRIBE demo:*` automatically receive all `SPUBLISH demo:task ...` messages in Redis Cluster?

**Answer:** No. `PSUBSCRIBE` is a global pattern subscription; `SPUBLISH` belongs to sharded Pub/Sub.

### Exercise 14 — Choosing the right system

An `order.paid` event must be processed even if workers are offline and requires retry on error. Should you use Pub/Sub or Streams?

**Answer:** Prefer Streams with appropriate retention, consumer groups, and ACKs, or an equivalent durable message broker. Pub/Sub should only serve as an optional supplementary real-time signal.

### Exercise 15 — Security

A tenant has permission to view `tenant:42:*`. Why shouldn't the client be allowed to select `PSUBSCRIBE tenant:*`?

**Answer:** A broad pattern can forward other tenants' events. Enforce real permissions in the backend and via Redis ACLs.

## 22. Pre-production checklist for PSUBSCRIBE

- [ ] Confirmed Pub/Sub is an **ephemeral signal**, not an event store with replay/ACK.
- [ ] Selected exact `SUBSCRIBE` or glob `PSUBSCRIBE` appropriately.
- [ ] Defined channel namespace, delimiters, casing, tenant rules, and event versioning.
- [ ] Verified `*` can match empty strings and span multiple `:` segments.
- [ ] Tested `?`, `[abc]`, escapes, and Unicode cases if needed.
- [ ] Publishers use concrete channels rather than expecting `PUBLISH` wildcards.
- [ ] Parsers distinguish `message` and `pmessage` and route by **actual channel**.
- [ ] Avoided overlapping subscriptions or implemented idempotency for side effects.
- [ ] Not treating `PUBLISH` return counts as proof of successful business processing.
- [ ] Understood subscription count equals total channels + patterns on a single connection.
- [ ] Recognized `PUBSUB NUMSUB`/`CHANNELS` exclude pattern subscribers; `NUMPAT` counts unique patterns.
- [ ] Subscribers hold dedicated connections and derive startup readiness from subscribe ACKs.
- [ ] Implemented reconnect/backoff, re-subscription, and gap detection.
- [ ] Callbacks are lightweight, avoid long blocking operations, and use bounded internal queues.
- [ ] Monitored QPS, latency, disconnects, memory/output buffers, and payload parse errors.
- [ ] Distinguished global Pub/Sub from Redis 7+ sharded Pub/Sub; never mix `PSUBSCRIBE` and `SPUBLISH`.
- [ ] Understood that in Redis Cluster, `PUBSUB` and `PUBLISH` counts are scoped to the relevant node.
- [ ] Configured Redis ACLs for channels, TLS/auth, and backend tenant checks.
- [ ] Not substituting keyspace notifications for a durable audit log.
- [ ] Chosen Streams or a durable broker for events that must not be lost or need reprocessing.
- [ ] Written independent tests for pattern overlap, subscription ACKs, PUNSUBSCRIBE, reconnects, and ACLs.

**Remember:** `PSUBSCRIBE` lets a Redis client listen to **multiple channels via glob patterns**. Redis sends `pmessage` frames containing **the matched pattern, actual channel name, and payload**; `PUNSUBSCRIBE` removes exact registered patterns. Pattern scopes can overlap, causing multiple callbacks from a single publish. Any design built on PSUBSCRIBE must account for **at-most-once** semantics, connection management, access control, and matching overhead; if business requirements demand persistence, retries, or replay, use Redis Streams or an appropriate message broker.

## References

- [Redis — Pub/Sub: pattern subscriptions, pmessage, and duplicate delivery](https://redis.io/docs/latest/develop/pubsub/)
- [Redis — PSUBSCRIBE: glob syntax and subscribed state](https://redis.io/docs/latest/commands/psubscribe/)
- [Redis — PUNSUBSCRIBE: removing registered patterns](https://redis.io/docs/latest/commands/punsubscribe/)
- [Redis — PUBLISH: complexity, client count, and Cluster](https://redis.io/docs/latest/commands/publish/)
- [Redis — PUBSUB CHANNELS: exact subscribers](https://redis.io/docs/latest/commands/pubsub-channels/)
- [Redis — PUBSUB NUMSUB: excluding pattern listeners](https://redis.io/docs/latest/commands/pubsub-numsub/)
- [Redis — PUBSUB NUMPAT: unique pattern count](https://redis.io/docs/latest/commands/pubsub-numpat/)
- [Redis — Sharded Pub/Sub: SSUBSCRIBE, SPUBLISH, and Redis Cluster](https://redis.io/docs/latest/commands/ssubscribe/)
- [Redis — ACL channel patterns and PSUBSCRIBE](https://redis.io/docs/latest/management/security/acl/)
- [Redis — Java Jedis Pub/Sub use cases](https://redis.io/docs/latest/develop/use-cases/pub-sub/java-jedis/)
- [Redis — Keyspace notifications and Pub/Sub limitations](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — Streams: when retention, replay, and ACK are needed](https://redis.io/docs/latest/develop/data-types/streams/)
