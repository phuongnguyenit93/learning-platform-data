# Keyspace Notifications, Keyevent Notifications, and Event Configuration in Redis

Redis supports **keyspace notifications** so applications receive signals when data changes: a key is SET or DELeted, a Hash receives HSET, a Stream receives XADD, a key expires via TTL, or a key is evicted due to memory policies. These notifications travel over **Redis Pub/Sub**, allowing subscribers to monitor changes without repeatedly scanning the entire keyspace with KEYS or SCAN.

The two common forms are **keyspace** (watch a specific key and receive action names) and **keyevent** (watch a specific action type and receive key names). Redis only emits events enabled via the **notify-keyspace-events** configuration. Misreading the configuration syntax or confusing TTL expiration time with actual key deletion time can cause Java programs to miss events or behave erroneously.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the Redis module. It connects with TTL, eviction, key design, Redis Cluster, Java/Spring Data Redis/Lettuce, and operations; the goal is to use keyspace notifications properly while knowing when to move to **Redis Streams or a durable job-storage mechanism**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the difference between **keyspace notifications** and **keyevent notifications**.
2. Correctly interpret **__keyspace@0__:mykey** and **__keyevent@0__:expired** channels.
3. Configure **notify-keyspace-events** with **K**, **E**, data-type groups, and **g/x/e** event flags.
4. Run labs using **CONFIG GET/SET**, **SUBSCRIBE/PSUBSCRIBE**, and data-modifying commands.
5. Distinguish **expire** (setting a deadline), **expired** (key actually deleted due to expiry), **del** (key deleted), and **evicted** (reclaimed due to memory).
6. Explain why Redis does not guarantee emitting **expired** at the exact instant TTL hits 0.
7. Explain the risk of **losing notifications while subscribers are offline**, with no ACKs or replay.
8. Apply notifications as reconcilable **invalidation hints**, not business records.
9. Set up dedicated subscribers in Java applications without running slow work inside callbacks.
10. Deploy proper monitoring across Redis Cluster, Sentinel, and multi-tenant environments.

## 2. How do keyspace notifications use Pub/Sub?

Redis emits notifications via its internal Pub/Sub mechanism, effectively publishing messages onto special channels when data changes.

~~~mermaid
flowchart LR
    A["App writes SET/DEL/EXPIRE"] --> B["Redis mutates data"]
    B --> C{"notify-keyspace-events"}
    C -->|"K enabled"| D["__keyspace@db__:key"]
    C -->|"E enabled"| E["__keyevent@db__:event"]
    D --> F["Subscriber by key"]
    E --> G["Subscriber by event type"]
~~~

For example, in **Redis logical database 0**, an operation:

~~~redis
DEL lab:notify:profile:42
~~~

if it actually deletes the key, can generate two corresponding notifications when the right flags are enabled:

~~~text
Channel: __keyspace@0__:lab:notify:profile:42
Payload: del

Channel: __keyevent@0__:del
Payload: lab:notify:profile:42
~~~

**Only channels corresponding to enabled K/E types are emitted.** For instance, enabling E without K omits the keyspace message.

A mutating command is not guaranteed to emit a notification in every case: it depends on whether the command actually modified the key, configured event flags, and Redis version behavior.

## 3. Comparing keyspace and keyevent

| Criterion | **Keyspace** | **Keyevent** |
| --- | --- | --- |
| Channel format | **__keyspace@<db>__:<key>** | **__keyevent@<db>__:<event>** |
| Payload | Event name, e.g., **set** | Key name, e.g., **lab:notify:user:1** |
| Required config | **K** plus corresponding event flags | **E** plus corresponding event flags |
| Suitable question | Which operations are happening on this key? | Which keys just experienced this event? |
| Subscribe example | Watch one key or key prefix | Watch all keys expiring in a DB |
| Subscriber parsing | Event comes from payload | Event usually comes from channel |

### 3.1. Watching a specific key

~~~bash
redis-cli SUBSCRIBE '__keyspace@0__:lab:notify:user:1'
~~~

When this key receives an enabled change, the subscriber receives the event name such as **set**, **del**, or **expire**.

### 3.2. Watching an event type

~~~bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

The subscriber receives names of keys deleted by Redis due to expiration in **DB 0** when **E** and **x** are enabled.

### 3.3. Watching multiple keys via pattern

~~~bash
redis-cli PSUBSCRIBE '__keyspace@0__:lab:notify:user:*'
~~~

Patterns use Redis Pub/Sub's **PSUBSCRIBE** mechanism. It can match many keyspace channels, though it is not a command to scan keys already existing in Redis.

**SUBSCRIBE** listens to an exact channel; **PSUBSCRIBE** listens to channels matching a pattern. Both receive only notifications emitted **while the subscriber is subscribed and connected**.

## 4. Configuring notify-keyspace-events

Redis controls notification groups via the parameter:

~~~redis
notify-keyspace-events
~~~

Read current setting:

~~~bash
redis-cli CONFIG GET notify-keyspace-events
~~~

By default, the feature is typically **disabled** because generating notifications incurs CPU/network overhead. An empty string means no notifications of this mechanism are emitted.

Example enabling both keyspace and keyevent for common groups:

~~~bash
redis-cli CONFIG SET notify-keyspace-events KEA
~~~

**KEA is mainly for observation/labs**, not a minimal configuration to deploy everywhere in production by default.

### 4.1. Meaning of common flags

| Flag | Role |
| --- | --- |
| **K** | Emit keyspace notifications: **__keyspace@db__:key** |
| **E** | Emit keyevent notifications: **__keyevent@db__:event** |
| **g** | Generic commands such as DEL, EXPIRE, RENAME |
| **$** | String commands |
| **l** | List commands |
| **s** | Set commands |
| **h** | Hash commands |
| **z** | Sorted Set commands |
| **t** | Stream commands |
| **d** | Module key-type events where supported |
| **x** | Keys deleted due to **expiration** |
| **e** | Keys **evicted** by maxmemory policy |
| **m** | Key-miss events on nonexistent key access |
| **n** | New key creation events |
| **o** | Key overwrite events |
| **c** | Key type change events |
| **A** | Alias for broad event groups, **excluding m/n/o/c** |

Newer Redis versions also include data-type groups such as **a** (Array); exact expansion of **A** depends on version. In current Redis documentation, A aliases common groups including data types, generic, expired, and evicted, without covering every specialized event category.

**At least K or E must be included.** Setting only **x** or **g** without K/E prevents corresponding channels from emitting.

### 4.2. Purposeful configurations

| Value | Notifications received | Use case |
| --- | --- | --- |
| **Ex** | Keyevent **expired** | Track keys removed due to expiration |
| **Egx** | Keyevent **generic + expired** | Distinguish TTL set / deletion / expiration |
| **K$** | Keyspace for String operations | Observe specific String keys |
| **Kh** | Keyspace for Hash operations | Observe HSET/HDEL |
| **KEgx** | Both formats for generic and expired | Debug TTL/deletion operations |
| **KEA** | Both formats for most common events | Broad observation in labs |
| **Ege** | Keyevent generic and evicted | Distinguish DEL from eviction |
| **Em** | Keyevent key miss where supported | Controlled cache-miss analysis |

Avoid enabling **KEA** and subscribing with **__key*__:** on a heavily write-loaded Redis if you only need `expired`, as subscribers would be flooded with unneeded notifications.

### 4.3. Runtime config vs. persistent configuration

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
redis-cli CONFIG GET notify-keyspace-events
~~~

**CONFIG SET** alters the runtime config of the targeted Redis instance if ACLs and distribution allow. Upon restart, the value may revert to settings managed by **redis.conf, startup args, ConfigMap, or a managed Redis service**.

Some deployments permit `CONFIG REWRITE` to persist config, while many managed environments restrict or forbid it. In production, set the value through system-managed configuration rather than relying on manual `CONFIG SET` after each restart.

### 4.4. Note when testing on shared Redis

Changing `notify-keyspace-events` affects the **entire server/instance**, not just one Java service under test. Before changing it, check who else consumes notifications, verify operational permissions, and know how to restore the original setting.

## 5. Lab: receiving keyspace and keyevent notifications

On **local or staging Redis**, practice using two terminals. Never delete production keys.

### Terminal A — enable events

~~~bash
redis-cli CONFIG SET notify-keyspace-events KEA
redis-cli CONFIG GET notify-keyspace-events
~~~

### Terminal B — subscribe to channels

~~~bash
redis-cli --csv PSUBSCRIBE '__key*__:*'
~~~

The command begins waiting continuously. **--csv** only changes how `redis-cli` formats output; it does not turn Pub/Sub into a durable log file.

### Terminal A — trigger changes

~~~bash
redis-cli SET lab:notify:user:1 Alice
redis-cli HSET lab:notify:profile:1 name Alice
redis-cli SADD lab:notify:active-users user-1
redis-cli ZADD lab:notify:scores 10 user-1
redis-cli DEL lab:notify:user:1
~~~

Illustrative messages that may appear:

~~~text
"pmessage","__key*__:*","__keyspace@0__:lab:notify:user:1","set"
"pmessage","__key*__:*","__keyevent@0__:set","lab:notify:user:1"

"pmessage","__key*__:*","__keyspace@0__:lab:notify:profile:1","hset"
"pmessage","__key*__:*","__keyevent@0__:hset","lab:notify:profile:1"

"pmessage","__key*__:*","__keyspace@0__:lab:notify:user:1","del"
"pmessage","__key*__:*","__keyevent@0__:del","lab:notify:user:1"
~~~

Exact order and line counts depend on actual operations, key existence, enabled events, and Redis version. Do not treat illustrative snippets as byte-for-byte mandatory snapshots.

**PSUBSCRIBE observes only new events.** Operations executed before the subscriber registered are not replayed.

## 6. Reading PSUBSCRIBE reply structure correctly

A pattern notification reply typically carries:

~~~text
message type: pmessage
pattern:      __keyevent@0__:*
channel:      __keyevent@0__:set
payload:      lab:notify:user:1
~~~

Explanation:

- **pmessage** indicates a message delivered via pattern subscription.
- **pattern** is the expression passed to PSUBSCRIBE.
- **channel** identifies the actual channel that emitted the notification.
- **payload** is the content Redis sent on that channel.

For keyspace:

~~~text
channel = __keyspace@0__:lab:notify:user:1
payload = set
~~~

For keyevent:

~~~text
channel = __keyevent@0__:set
payload = lab:notify:user:1
~~~

**Never swap payload and channel** when writing Java handlers.

If code subscribes to both **K** and **E**, a single mutation can be observed as **two notifications with the same meaning**. A service must not treat both as two independent business events.

## 7. TTL: expire is not expired

This is the single easiest point to confuse.

When calling:

~~~bash
redis-cli SET lab:notify:ttl demo
redis-cli EXPIRE lab:notify:ttl 3
~~~

if the generic **g** flag is set, Redis can emit an **expire** event because **EXPIRE set a positive TTL**.

When Redis **actually deletes** the key upon expiry, if **x** is set, Redis emits an **expired** event.

| Event | Timing / meaning | Key flag |
| --- | --- | --- |
| **expire** | A valid expiration time was set on the key | g |
| **expired** | Redis detected the key is past deadline and removed it from keyspace | x |
| **persist** | TTL successfully removed via PERSIST | g |
| **del** | Key deleted, e.g., DEL or TTL set to immediate deletion per command semantics | g |
| **evicted** | Key reclaimed to free memory per maxmemory policy | e |

### 7.1. Example listening only for expired

Subscriber terminal:

~~~bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

Config and key-creation terminal:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
redis-cli SET lab:notify:expire-demo value
redis-cli EXPIRE lab:notify:expire-demo 2
~~~

After Redis deletes the key upon expiration, the subscriber can receive:

~~~text
channel = __keyevent@0__:expired
message = lab:notify:expire-demo
~~~

**This does not mean the event arrives at exactly 2,000 ms after EXPIRE.** Timing still depends on how Redis detects and sweeps expired keys.

### 7.2. Why can expired events arrive late?

Redis handles expired TTL keys mainly through two paths:

1. **Lazy expiration**: when a command accesses an already-expired key, Redis detects it and deletes it.
2. **Active expiration**: Redis runs background sweep cycles to gradually remove expired keys, even if unaccessed.

Therefore:

~~~text
T0: EXPIRE key 2
T0+2s: theoretical TTL deadline passes
T0+2s+delta: Redis actually deletes the key
                 -> expired event emitted
~~~

Delta has no zero-latency SLA; with many expiring keys, busy servers, or sweep intervals, the event can arrive noticeably late.

**Expired is a signal that the key was removed**, not a precision timer triggering business logic right at a deadline.

### 7.3. Negative TTL or past timestamp

When an expiration command receives a non-positive duration or a timestamp already in the past per Redis semantics, the key can be **deleted immediately** and emit **del** instead of waiting to emit **expired**. Never build logic assuming every TTL-setting path emits `expired`.

### 7.4. By the time expired arrives, the value is usually gone

A keyevent `expired` notification carries the **key name**, not the pre-deletion value. When a handler calls `GET`:

~~~redis
GET lab:notify:expire-demo
~~~

it typically receives `nil` because the key has already been removed from the keyspace. Never write workflows like "wait for `expired`, then `GET` the value to see what to do" unless metadata is stored elsewhere.

## 8. Distinguishing DEL, expired, and evicted

Three ways a key vanishes with distinct causes:

~~~mermaid
flowchart TD
    A["Existing key"] --> B{"Cause of disappearance"}
    B -->|"DEL / active removal"| C["del (generic)"]
    B -->|"TTL elapsed, Redis cleans up"| D["expired"]
    B -->|"Memory pressure, eviction policy"| E["evicted"]
~~~

Example:

~~~bash
redis-cli SET lab:notify:delete-me value
redis-cli DEL lab:notify:delete-me
~~~

With **Eg**, a keyevent **del** can be emitted when `DEL` actually removes the key.

Eviction happens when Redis must free memory according to its **maxmemory** policy, such as `allkeys-lru`. It differs from TTL expiration and from `DEL`.

**Never force Redis into OOM/eviction just to learn** on an instance holding real data. To test `evicted`, use an isolated, resettable Redis instance with controlled memory limits.

### 8.1. Evicted events do not return lost data

The **evicted** event also omits the old value. When received, the key is already gone from memory; handlers cannot call `GET` to recover data without another source.

If Redis acts as a cache, eviction is normal behavior requiring cache-miss monitoring and rebuild paths. If Redis is a source of truth, design `maxmemory`, persistence, and recovery far more strictly.

### 8.2. Do not treat event names as business intent

A key receiving `DEL` does not tell you whether the business reason was user logout, account deletion, or cache invalidation. Keyspace notifications describe **Redis structural mutations**, lacking full HTTP request or domain semantics.

## 9. Which operations generate events?

Common examples when corresponding flags are enabled:

| Redis command | Commonly observed event | Related flag group |
| --- | --- | --- |
| SET | **set** | $ |
| HSET | **hset** | h |
| HDEL | **hdel** | h |
| SADD | **sadd** | s |
| ZADD | **zadd** | z |
| LPUSH | **lpush** | l |
| XADD | **xadd** | t |
| DEL | **del** | g |
| EXPIRE with future time | **expire** | g |
| PERSIST removing TTL | **persist** | g |
| Key deleted due to TTL | **expired** | x |
| Key reclaimed due to maxmemory | **evicted** | e |

Event names are emitted by Redis, modules, or data types depending on version; they are not unconditionally just the lowercase command name in every case.

### 9.1. One command can emit multiple events

For example, a command that mutates a data structure and leaves the key empty so it gets deleted may emit the **operation event** plus **del**. `RENAME` often involves two key names; commands setting TTLs alongside writes may emit both a data-mutation event and an expiration-setting event.

Never assume a 1:1 mapping of one command to one event.

### 9.2. No-op commands may emit no events

For example, `SREM` on a member absent from a Set does not change the Set; per Redis semantics, no `srem` event is necessarily emitted.

When debugging, check the **command's return value** and whether the key actually changed before assuming `notify-keyspace-events` is misconfigured.

### 9.3. Newer Redis versions add extra notification types

Newer Redis versions may introduce **m/n/o/c** flags, Stream/Hash/Set-specific events, or new data types. In particular, **A does not include every specialized flag**.

Some newer versions also add **subkey notifications** describing specific fields/members/paths, which use separate mechanisms/channels and **must not be confused with standard keyspace/keyevent** covered here. Verify your exact version before relying on them.

## 10. Database index and channel names

Two channel names:

~~~text
__keyevent@0__:expired
__keyevent@1__:expired
~~~

**differ** because one belongs to logical database 0 and the other to database 1.

In standalone Redis, select a database with:

~~~bash
redis-cli -n 0 SET lab:notify:db0 value
redis-cli -n 1 SET lab:notify:db1 value
~~~

This applies only where multiple logical databases are supported. **Redis Cluster typically supports only database 0**; do not rely on `SELECT 1` in Cluster deployments.

### 10.1. Key prefixes vs. channel prefixes

A Redis key:

~~~text
lab:notify:user:123
~~~

has keyspace channel:

~~~text
__keyspace@0__:lab:notify:user:123
~~~

A subscriber interested only in keys prefixed with `lab:notify:user:` can `PSUBSCRIBE` the pattern from Section 3. Do not insert application prefixes into the DB or event slots of the channel name, as Redis fixes that channel structure.

### 10.2. Pub/Sub has no per-database replay

A subscriber connected to Redis DB 0 **does not automatically receive past events** from DB 0. Only notifications emitted while the subscription is active have a chance of being received, regardless of logical DB.

## 11. Pub/Sub at-most-once and notification loss

Redis keyspace notifications use standard Pub/Sub:

- No durable message history stored.
- No ACKs or Pending Entries List (PEL).
- No consumer groups to redeliver if a subscriber dies.
- No replay of events emitted while subscribers were offline.
- Slow or disconnected subscribers can lose events.
- Every connected subscriber sees the same event; no consumer-group work distribution.

~~~mermaid
flowchart TD
    A["Redis emits expired event"] --> B{"Subscriber connected?"}
    B -->|Yes| C["Attempt to receive Pub/Sub message"]
    B -->|No| D["Message not saved for replay"]
    C --> E{"Handler succeeds?"}
    E -->|Yes| F["Callback completes"]
    E -->|No / crash| G["No ACK for Redis to redeliver"]
~~~

**Property to remember:** Pub/Sub follows **at-most-once delivery** semantics. It is not a durable event log or an eventual-delivery queue.

### 11.1. Never use notifications as processing records

If the business requirement involves invoicing, payments, granting permissions, regulatory data deletion, or mandatory execution after a deadline, do not rely solely on `expired`/keyevent notifications.

A single Redis restart, failover, network partition, or Java listener crash can silently skip work **with no replay via Pub/Sub**.

### 11.2. An online listener does not guarantee business effect success

A handler receiving a keyevent and calling an external API can fail. Redis knows nothing about that outcome and will not resend the notification. If retries are required, persist the job into a durable mechanism explicitly.

### 11.3. Notifications are not audit logs

Keyspace notifications lack complete before/after values, actor identities, request IDs, or transaction contexts. Thus they are insufficient for auditing and compliance investigations.

## 12. Good usage pattern: invalidation as a hint

An application can use keyevents as a **signal that data changed**, then re-read from the source of truth:

~~~mermaid
flowchart LR
    A["Service A updates data"] --> B["Redis SET / HSET"]
    B --> C["Keyevent notification"]
    C --> D["Java subscriber"]
    D --> E["Evict local cache entry"]
    F["Next read"] --> G["Cache miss"]
    G --> H["Read true source / Redis"]
~~~

Understand the limit: **missed notifications can leave local caches holding stale values**. Therefore, when using keyspace notifications for invalidation, include safeguards such as:

- Sensible local TTLs.
- Periodic reconciliation or versioning.
- Bypassing cache on strongly consistent read paths.
- Never relying solely on a Pub/Sub listener for access permissions or account balances.
- Checking ordering between Redis writes and cache updates.

### 12.1. CLIENT TRACKING is a different mechanism

Redis provides **server-assisted client-side caching** via `CLIENT TRACKING` and invalidation messages. It is purpose-built for client caching, distinct from subscribing to general keyspace events manually.

If optimizing a client cache is the core goal, evaluate `CLIENT TRACKING`, its consistency contract, and client library support before repurposing keyspace notifications.

### 12.2. Notifications can act as lightweight triggers

A keyevent notification can be used to:

- Trigger dashboard updates that don't require 100% of events.
- Hint that a client cache should refresh.
- Increment metrics observing key churn.
- Trigger a data-check pass, backed by a **periodic reconciliation mechanism**.

These cases tolerate missing an isolated signal or have recovery paths.

## 13. The deadline problem: why expired is not an accurate scheduler

Suppose you want to send a reminder email at **12:00:00**. A seemingly simple idea:

~~~redis
SET reminder:order-1001 payload EX 3600
~~~

then listen to:

~~~text
__keyevent@0__:expired
~~~

However:

1. Redis does not promise to emit `expired` on the exact second of the deadline.
2. When `expired` fires, the key is already deleted and its value is gone.
3. A Java subscriber offline when the event fires loses the notification.
4. A listener crashing after receiving the message and before sending the email has no ACK.
5. Retrying emails without idempotency can send duplicates.

**Never use this as the sole mechanism for deadline-critical or zero-loss jobs.**

### 13.1. Better approach for recoverable jobs

A common design:

~~~text
ZADD jobs:due <dueTimestampMillis> <jobId>
HSET job:metadata:<jobId> ...

Periodic worker:
    find jobs with score <= now
    claim job safely, preventing two workers taking the same job
    execute idempotently by jobId
    persist result / retry / DLQ
~~~

Use transactions/scripts or proper claim primitives so two workers never grab the same job. Alternatively, use a database scheduler, a message broker with delayed messages, or pair a scheduler with **Redis Streams** as the work queue once jobs come due.

### 13.2. Redis Streams differ from keyspace notifications

| Characteristic | Keyspace notifications | Redis Streams + consumer group |
| --- | --- | --- |
| Content | Key name or event name | Application-written event payload |
| History stored | No | Yes in Stream per retention |
| Consumer ACK | No | Yes via XACK |
| Pending/recovery | No | PEL, XPENDING, XAUTOCLAIM |
| Offline subscriber | No replay | Can process backlog while data remains |
| Exact deadline timing | Not guaranteed | Streams are not timers either; needs scheduler |
| Suitable for | Hints / observability | Work needing retries and tracking |

## 14. Minimal production configuration

When only **actually expired** keys in DB 0 are needed:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
~~~

When generic events and expired are needed as keyevents:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Egx
~~~

More flags are not better. Each extra event type forces Redis to generate more notifications, and broad pattern subscribers can get swamped.

### 14.1. Prefer narrow configuration

Before enabling in production, verify:

- Does the subscriber need **K** or **E**, and do you genuinely need both?
- Do you need set/hset/xadd, or strictly expired/evicted?
- Do affected keys mutate at very high frequencies?
- How many subscribers exist, and how many messages/sec will each receive?
- Are listener disconnects, reconnects, and lag monitored?
- Is there a fallback when events are dropped?

### 14.2. Config changes require governance

`CONFIG SET` may be restricted on managed Redis services. Where infrastructure uses Helm, Terraform, or managed parameter groups, declare and roll out the setting through that workflow.

Also verify configuration across **restarts/failovers**, because runtime `CONFIG SET` is not persisted automatically in all deployments.

## 15. Security: ACLs, channels, and key names

Notifications can leak:

- Key names containing user IDs or resource identifiers.
- Update, login, or cache-invalidation frequencies.
- Data types and operations via event names.
- Relationships between namespaces and system activity.

Avoid putting emails, tokens, or private details directly into key names whenever possible.

### 15.1. Pub/Sub channel authorization

Redis ACLs support command permissions and Pub/Sub channel permissions depending on version. A subscriber that only listens to `expired` should get least-privilege permission to `SUBSCRIBE`/`PSUBSCRIBE` allowed channels, never admin `CONFIG` rights or read access to all keys.

If multiple tenants share Redis, never trust a listener merely because it subscribes to a pattern. Control channel access and inspect key names safely upon receipt.

### 15.2. Never authenticate business logic from notifications alone

An application with `PUBLISH` permission on those channels can manually publish messages into them. Therefore, **a keyevent-shaped payload does not prove** a real `DEL`/`EXPIRE` was executed by the server.

Notifications suit refresh hints, not sole proof of ownership, payment, or mandated data deletion.

### 15.3. Never grant CONFIG SET to regular app workers

`notify-keyspace-events` belongs to operational infrastructure configuration. Java subscribers should not modify Redis server config on startup unless backed by an explicit architectural and security decision.

## 16. Spring Data Redis: registering a keyevent listener

In Java/Spring, use **`RedisMessageListenerContainer`** to subscribe to patterns and dispatch messages to a `MessageListener`.

Example monitoring only **expired** in DB 0. The Redis server must be configured with **Ex** or a flag set including **E** and **x**.

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.data.redis.connection.Message;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.stereotype.Component;

@Component
public final class ExpiredKeyListener implements MessageListener {

    @Override
    public void onMessage(Message message, byte[] pattern) {
        String channel = new String(
            message.getChannel(), StandardCharsets.UTF_8
        );

        String key = new String(
            message.getBody(), StandardCharsets.UTF_8
        );

        if (!"__keyevent@0__:expired".equals(channel)) {
            return;
        }

        if (!key.startsWith("lab:notify:")) {
            return;
        }

        // Light work only; never invoke critical workflows
        // or slow I/O on the listener thread.
        System.out.println("Expired key observed: " + key);
    }
}
~~~

Registering the listener via the container:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.listener.PatternTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

@Configuration
public class RedisNotificationConfiguration {

    @Bean
    public RedisMessageListenerContainer notificationContainer(
            RedisConnectionFactory factory,
            ExpiredKeyListener listener) {

        RedisMessageListenerContainer container =
            new RedisMessageListenerContainer();

        container.setConnectionFactory(factory);
        container.addMessageListener(
            listener,
            new PatternTopic("__keyevent@0__:expired")
        );
        return container;
    }
}
~~~

### 16.1. Why not read the key after expired?

By the time `expired` is emitted, Redis has already deleted the key. A handler running:

~~~java
String payload = redis.opsForValue().get(key);
~~~

usually receives **null**, not the pre-expiration value. If context is needed, persist metadata in a separate durable store or keep relevant info in a key/entity that does not expire simultaneously.

### 16.2. Never run long work inside callbacks

Callbacks should only:

- Parse channel and payload.
- Filter namespaces.
- Emit bounded metrics/logs.
- Trigger simple cache invalidations.
- Optionally push a hint into a **bounded queue**, accepting loss risk with reconciliation.

Never block the listener for seconds making HTTP calls, sleeping, or running slow database queries. A slow callback backs up the JVM or causes missed subsequent notifications.

### 16.3. Container lifecycle and reconnects

`RedisMessageListenerContainer` manages listener registration and connection lifecycle per Spring Data Redis capabilities. However, **reconnecting/resubscribing does not resurrect lost events**. Applications still need connection metrics, last-event timestamps, and recovery checks.

## 17. Lettuce Pub/Sub: dedicated connections

Lettuce provides **`StatefulRedisPubSubConnection`** and listeners for channel or pattern events.

Skeleton example against local Redis using a dedicated connection for subscriptions:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

public final class KeyEventSubscription
        implements AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisPubSubConnection<String, String> connection;

    public KeyEventSubscription() {
        client = RedisClient.create("redis://localhost:6379");
        connection = client.connectPubSub();

        connection.addListener(new RedisPubSubAdapter<>() {
            @Override
            public void message(String channel, String message) {
                if ("__keyevent@0__:expired".equals(channel)
                        && message.startsWith("lab:notify:")) {
                    System.out.println("Expired: " + message);
                }
            }
        });

        // SUBSCRIBE is an exact channel, not PSUBSCRIBE.
        connection.sync().subscribe("__keyevent@0__:expired");
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
~~~

This illustrates a subscriber with an explicit lifecycle. In Spring Boot production, manage `RedisClient` and connections as shared/singleton resources appropriately, configuring TLS, ACLs, reconnects, and clean shutdown within the application lifecycle.

### 17.1. Use a dedicated Pub/Sub connection

A RESP2 subscriber uses a connection in a specialized subscribed state; do not mix it with synchronous business `GET`/`SET` commands. RESP3 supports more flexible multiplexing, yet keeping a dedicated connection still keeps designs clear and prevents head-of-line blocking.

### 17.2. Callbacks must handle errors safely

If a callback throws while parsing a key, it must not derail the entire subscription loop. Validate input, isolate per-event failures, rate-limit logs, and monitor connections. Never log sensitive payloads or fabricate false indications of completed business processing.

### 17.3. Multiple instances subscribing together

Pub/Sub broadcasts to every connected subscriber. If **5 pods** subscribe to `expired`, **all 5 can receive the same notification**. It is not a load-balanced single-worker queue.

If only one pod should act, implement independent claiming, leader election, or idempotency—or use a Streams consumer group instead of treating Pub/Sub as a queue.

## 18. Redis Cluster and notification emission scope

This differs significantly from how many imagine Pub/Sub in Cluster.

**Keyspace notifications are node-specific.** Each Redis node emits notifications only for the portion of the keyspace managed by that node. These notifications **are not automatically broadcast across every node in the Cluster** like certain standard Pub/Sub traffic.

~~~text
Redis Cluster
  Primary A: keys in A's slots -> keyevents on node A
  Primary B: keys in B's slots -> keyevents on node B
  Primary C: keys in C's slots -> keyevents on node C

Subscriber attached only to node A:
  may miss events for keys belonging to B or C
~~~

To observe the entire Cluster, plan subscriptions to **every relevant node**, manage slot ownership, and update node lists when topology changes.

### 18.1. Do not mistake broad PSUBSCRIBE for cluster-wide coverage

~~~bash
redis-cli PSUBSCRIBE '__keyevent@0__:*'
~~~

Broad patterns **only affect channels arriving on that connection**; they do not magically create a global event stream from all Redis primaries in the Cluster.

### 18.2. Failover and resubscription

When a primary changes or a node restarts:

- Existing connections may drop.
- Clients must reconnect to appropriate nodes and re-subscribe.
- During downtime, emitted notifications are lost.
- Observability gaps may occur around failover.
- Server config policies must be preserved on the new node.

A production subscriber design must include **topology discovery, health checks, and reconciliation**, not just a one-time subscribe command at startup.

### 18.3. Redis Cluster typically has only DB 0

In Redis Cluster, channel names use **`__keyevent@0__:...`**. Do not expect `SELECT 1` to behave like standalone mode.

## 19. Performance and subscriber limits

Enabling notifications adds cost because Redis must generate extra messages on data mutations and dispatch them to matching subscribers.

Factors increasing load:

1. Rate of key-mutating commands per second.
2. Number of event groups enabled in `notify-keyspace-events`.
3. Enabling both **K and E** for the same operations.
4. Number of subscribers and broad patterns.
5. Key name lengths.
6. Redis client output buffers and consumer read speed.
7. Number of Redis nodes observed.
8. Java callback complexity.

### 19.1. Filter events in configuration, not only in callbacks

If Java only wants `expired` while Redis enables `KEA`, ignoring `set`/`hset` events in Java callbacks **does not remove Redis's cost of generating and sending those events**. Tune `notify-keyspace-events` down to **Ex** if that is the sole need and no other apps rely on other events.

### 19.2. Never run CPU-heavy code in listeners

Avoid heavy JSON parsing, synchronous API calls, unbounded thread creation, or per-event logging at extreme volumes. Use bounded queues, sized thread pools, and drop/backpressure metrics.

If dropping a notification is unacceptable, Pub/Sub already violates the requirements; switch to a work queue with storage and ACKs.

### 19.3. Suggested metrics

| Metric | Meaning |
| --- | --- |
| **keyevent_received_total** | Notifications received by Java |
| **keyevent_parse_error_total** | Decode/parse failures |
| **keyevent_listener_disconnect_total** | Listener disconnections |
| **keyevent_resubscribe_total** | Re-subscription counts |
| **keyevent_processing_duration_seconds** | Callback processing time |
| **keyevent_queue_depth** | Hints awaiting callback workers |
| **keyevent_queue_dropped_total** | Hints dropped under overload |
| **keyevent_last_received_age_seconds** | Age of most recent notification |
| **cache_reconciliation_total** | Cache state reconciliation runs |

These metric names are **suggested application-side names**; Redis does not export them by default.

## 20. Runbook: diagnosing missing notifications

### 20.1. Check configuration

~~~bash
redis-cli CONFIG GET notify-keyspace-events
~~~

To receive `expired` via keyevent, both **E** and **x** are needed, e.g., **Ex**. If configured as `Kx`, a subscriber on `__keyevent@0__:expired` will see nothing.

If empty, enable it on an authorized Redis instance following operational procedures; never alter production settings without understanding impacts on other apps.

### 20.2. Verify subscribing before triggering

Terminal B:

~~~bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

Terminal A:

~~~bash
redis-cli SET lab:notify:diagnose value
redis-cli EXPIRE lab:notify:diagnose 2
~~~

If the listener connected **after** Redis already removed the key, it will not see the past event.

### 20.3. Distinguish missing events from unarrived events

Use:

~~~bash
redis-cli TTL lab:notify:diagnose
redis-cli EXISTS lab:notify:diagnose
~~~

If the key still exists, it may not have reached expiry yet. If TTL elapsed but the event hasn't arrived, account for active/lazy expiration and subscribe timing. If the key was `DEL`eted, don't look for an `expired` event when no expiration path ran.

### 20.4. Check DB and node

- Is the subscriber listening on **@0** while writes hit DB 1?
- Does Redis Cluster have multiple primaries while the subscriber connects to only one node?
- Did a failover/reconnect leave subscriptions inactive for a period?
- Do Spring or Lettuce re-subscribe to the right channels after reconnect?
- Do ACLs permit `SUBSCRIBE`/`PSUBSCRIBE` on that channel?
- Does managed Redis actually apply `notify-keyspace-events` to the node serving the key?

### 20.5. Check active subscribers

~~~bash
redis-cli PUBSUB NUMPAT
redis-cli PUBSUB CHANNELS
redis-cli INFO clients
~~~

`PUBSUB NUMPAT` inspects pattern subscription counts at node scope, without proving Java listeners processed events cleanly. **`PUBSUB NUMSUB`** counts direct subscribers for a given channel, not all `PSUBSCRIBE` patterns matching that channel.

In Cluster, Pub/Sub inspection commands must also be interpreted per node/topology scope.

### 20.6. Common errors

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| No events at all | Empty `notify-keyspace-events`, missing K/E | Run CONFIG GET and enable right flags |
| `set` arrives, no `expired` | `$` enabled without `x` | Pick `Ex` or add `x` |
| `expire` arrives, no immediate `expired` | `expire` is setting TTL; `expired` fires on deletion | Check timing and timeouts |
| Handler gets `null` on `GET` | Key already expired and deleted | Store metadata separately if needed |
| `DEL` produces no `expired` | `DEL` is explicit deletion | Listen to generic `del` if needed |
| `evicted` never appears | Missing `e` or no eviction occurred | Check policy, memory, `INFO stats` |
| K channel emitted, Java listens to E | Channel type mismatch | Align K/E flag and channel name |
| Only subset of keys seen in Cluster | Subscriber misses other nodes | Subscribe per topology |
| Events lost during rolling restart | Pub/Sub has no replay | Add reconciliation or durable stream |
| One task runs 5 times | 5 pods receive same Pub/Sub event | Use idempotency/work queue/leader |
| Callback too slow | Heavy I/O or unbounded queue | Bounded processing and metrics |
| Insufficient audit metadata | Notification has only key/event | Use event log with payload/request ID |

## 21. Hands-on labs on local or staging Redis

All write/delete commands use only the **lab:notify:** prefix. Learners never need to risk production configurations to complete these exercises.

### Exercise 1 — Confirm K differs from E

Enable:

~~~bash
redis-cli CONFIG SET notify-keyspace-events KEA
~~~

Open two terminals:

~~~bash
redis-cli PSUBSCRIBE '__keyspace@0__:lab:notify:*'
~~~

and:

~~~bash
redis-cli PSUBSCRIBE '__keyevent@0__:*'
~~~

Run `SET`/`DEL` on a lab key. For the same action, record **channel and payload** on both subscribers and explain the difference.

### Exercise 2 — Minimal config to receive expired

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

In another terminal:

~~~bash
redis-cli SET lab:notify:ttl-1 value
redis-cli EXPIRE lab:notify:ttl-1 2
~~~

Observe the `expired` event. Explain why a subscriber listening only to `expired` does not see the TTL-setting event.

### Exercise 3 — Difference between expire, expired, and del

Enable **Egx** and create three lab keys:

1. Key A: `SET` then `EXPIRE` with a positive duration.
2. Key B: `SET` then `DEL`.
3. Key C: `SET` then `EXPIRE` with an already-past deadline per supported command version.

Record the event name for each operation; explain why setting a deadline and deleting upon expiry are two separate events.

### Exercise 4 — Events by data type

Enable KEA and execute:

~~~bash
redis-cli HSET lab:notify:h field value
redis-cli SADD lab:notify:s member
redis-cli LPUSH lab:notify:l item
redis-cli ZADD lab:notify:z 1 member
redis-cli XADD lab:notify:stream '*' field value
~~~

Observe the event names and compare **h/s/l/z/t** in the configuration.

### Exercise 5 — SREM without mutating the key

Create a Set containing member A. Run `SREM` for nonexistent member B, then `SREM` for member A. Compare return values and emitted notifications. Never assume a non-mutating command always emits an event.

### Exercise 6 — Proving Pub/Sub has no replay

1. Subscribe to `expired`.
2. Disconnect the subscriber.
3. Create a short-lived key and let Redis delete it.
4. Reconnect the subscriber.
5. Observe that Redis does not resend the event emitted while offline.

Explain how to reconcile when a hint is missed.

### Exercise 7 — Simulating Java callbacks

Use `RedisMessageListenerContainer` from Section 16 to receive `expired` for `lab:notify` keys. Inspect channel, payload, charset, and confirm `GET` after `expired` returns nothing.

### Exercise 8 — Two Java instances

Start two identical subscribers. Create one expired key and observe that both can receive the notification. Why can't this Pub/Sub channel distribute each job to strictly one worker?

### Exercise 9 — Designing for Redis Cluster

Suppose Redis Cluster has three primaries, each owning a subset of hash slots. Sketch a subscribe/reconnect plan and explain how the app discovers which nodes to watch after failover. Explain why a single broad `PSUBSCRIBE` on one node is insufficient.

### Exercise 10 — Replacing delayed jobs with a durable scheduler

A reminder-scheduling system must never drop reminders across subscriber restarts. Design it using a Sorted Set deadline index + worker claim + Streams consumer group, or a database scheduler/outbox. Compare against relying solely on `EXPIRE` and `expired`.

### Self-assessment questions

1. How do keyspace notifications and keyevent notifications differ in channel and payload?
2. In `__keyspace@0__:key`, what does `0` mean?
3. What role do the `K` and `E` flags play?
4. If only `x` is configured without `K` or `E`, what happens?
5. Which event groups does `Egx` observe?
6. Does `KEA` include all `m/n/o/c` event types?
7. Why shouldn't all notifications be enabled in production if only `expired` is needed?
8. How does `SUBSCRIBE` differ from `PSUBSCRIBE`?
9. Why can `SET`/`EXPIRE` generate multiple distinct events?
10. When do `expire` and `expired` differ in timing?
11. Does Redis guarantee `expired` arrives at the exact moment TTL reaches 0?
12. Why does `GET` after `expired` typically return `nil`?
13. How does `del` differ from `evicted`?
14. Why might a command that does not modify a key emit no notification?
15. Does an offline subscriber receive old events after reconnecting?
16. Does Pub/Sub have `XACK`, PEL, or consumer groups?
17. Why are notifications insufficient as audit logs?
18. When multiple Java pods subscribe to one channel, does Redis load-balance one event to one pod?
19. When is `CLIENT TRACKING` a better fit than listening to keyspace events manually?
20. Which nodes must you subscribe to in Redis Cluster to receive all keyspace notifications?
21. Why must you maintain a dedicated Pub/Sub connection or manage connections appropriately?
22. What problems can an overly slow callback cause?
23. Why shouldn't normal subscribers hold production `CONFIG SET` permissions?
24. When must work move to Redis Streams or a durable scheduler?
25. What runbook steps diagnose why a subscriber misses `expired` events?

## 22. Summary and safe usage principles

Notification architecture in Redis boils down to five rules:

1. **Enable exact flags**: choose **K** or **E** and only needed event types in **notify-keyspace-events**.
2. **Read channel/payload properly**: keyspace returns **event name** in payload; keyevent returns **key name**.
3. **Understand TTL properly**: **expire** sets a deadline; **expired** fires when Redis actually removes the expired key; **evicted** and **del** have different causes.
4. **Accept Pub/Sub limits**: no ACKs, no replay, notifications can be lost on disconnect/failover; multiple subscribers can receive the same event.
5. **Use for the right purpose**: notifications suit observability and best-effort invalidation; workflows requiring guaranteed delivery/reconciliation must use **Redis Streams, database/outbox, schedulers, or durable job stores**.

**Key takeaway:** **keyspace notifications** are Redis's mechanism for signaling key mutations over Pub/Sub, not a durable event log. Configure narrowly, monitor the right DBs/nodes, avoid treating `expired` as an accurate timer, and design Java subscribers with reconnects, bounded processing, and reconciliation. Whenever zero job loss or business proof is required, choose a durable mechanism with explicit IDs, processing states, and retries.

Official references: [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) and [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).
