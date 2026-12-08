# Managing Subscription Connections, Disconnects, and Re-subscribing in Redis Pub/Sub

## 1. The problem: subscribers cannot stay online forever

In an online learning platform backed by Redis, the course service may emit **"new lesson available"** notifications so WebSocket services, API gateways, or cache invalidators receive them and update views. Redis **Pub/Sub** is a straightforward mechanism for delivering messages to connections **actively subscribed** to a channel.

However, in production, a subscriber can:

- Lose connectivity due to network issues, proxies, firewalls, idle timeouts, or server restarts.
- Drop its connection after a Redis primary failover or Cluster topology change.
- Be disconnected by Redis because of slow consumption, growing output buffers, or server load.
- Experience pod/container termination, GC pauses, CPU starvation, or rolling deployments.
- Reconnect successfully yet **forget to re-subscribe** to channels.
- Re-subscribe successfully yet miss notifications published during the offline window.

If you merely write `SUBSCRIBE updates` once at startup and treat it as done, the application can **silently stop receiving events** after a connection drops and recovers. This lesson explains how to design a subscriber lifecycle, detect disconnects, reconnect, resubscribe, measure health, and choose recovery strategies when messages matter.

This lesson belongs to the **Pub/Sub and Notifications** chapter of the Redis module `DATABASE_ENGINE_KEY_VALUE_REDIS`, linking with connection management, Redis Cluster, Java clients, persistence, Streams, TTLs, and operational diagnostics.

**After this lesson, you will be able to:**

1. Explain the semantics of `PUBLISH`, `SUBSCRIBE`, `PSUBSCRIBE`, `UNSUBSCRIBE`, and **connection-bound** subscription state.
2. Distinguish a live connection, confirmed subscriptions, and normal application callback processing.
3. Understand Redis Pub/Sub as **at-most-once at the Pub/Sub delivery level**, with no history storage or offline replay.
4. Design the `CONNECT → SUBSCRIBE → ACTIVE → DISCONNECTED → RECONNECT → RESUBSCRIBE` lifecycle.
5. Apply reconnects with exponential backoff, jitter, load capping, and clean shutdown.
6. Write a Java/Jedis subscriber with a dedicated connection, error handling, re-subscription, and health checks.
7. Handle event gaps via **reconciliation/snapshots/versions** or replace Pub/Sub with Redis Streams when durability is needed.
8. Monitor Redis Cluster, sharded Pub/Sub, connection counts, backlogs/output buffers, and common failures.

## 2. How does Pub/Sub work?

Redis Pub/Sub involves three roles:

- **Publisher:** sends a message to a channel name via `PUBLISH channel message`.
- **Channel:** a logical name for routing messages; **not a Redis data key**.
- **Subscriber:** a Redis client that issued `SUBSCRIBE` or `PSUBSCRIBE` on a live connection.

~~~mermaid
flowchart LR
    P["Publisher: PUBLISH lessons:updates"] --> R[("Redis Pub/Sub broker")]
    R --> S1["Subscriber A: WebSocket gateway"]
    R --> S2["Subscriber B: Cache invalidation"]
    R --> S3["Subscriber C: Metrics UI"]
    D["Subscriber D: offline"] -. "Does not receive old messages" .-> R
~~~

When `PUBLISH` runs, Redis delivers the message to matching subscriptions **existing at that instant**. It **does not place the message into a queue awaiting future subscribers**.

### 2.1. Experiment with two redis-cli terminals

**Terminal A – subscriber:**

~~~redis
SUBSCRIBE app:lab:lessons:updates
~~~

`SUBSCRIBE` switches the connection into message-receiving mode and returns a subscription reply. The terminal continues waiting for incoming data; this is expected behavior, **not a hung command**.

**Terminal B – publisher:**

~~~redis
PUBLISH app:lab:lessons:updates "lesson-101:published"
PUBLISH app:lab:lessons:updates "lesson-102:published"
~~~

Terminal A sees both messages. If Terminal A closes its connection **before** Terminal B publishes, and then A reopens and subscribes again, already-published messages **are not automatically resent**.

### 2.2. What does PUBLISH return?

`PUBLISH` normally returns **the count of subscriber clients to which the message was delivered within command and topology scope**, not:

- The count of consumers that finished business processing.
- Proof that callbacks executed successfully.
- An application-level acknowledgment.
- The count of durably persisted messages.
- A count of safely retried requests.

The `PUBLISH` return count must be interpreted per Pub/Sub variant and environment, especially Redis Cluster. Even when positive, the publisher **cannot know for sure** whether subscribers parsed, processed, or persisted downstream state.

## 3. Delivery model: at-most-once and no replay

Classic Redis Pub/Sub provides **at-most-once delivery** at the protocol layer: messages are delivered to active subscriptions, with no persistence, processing acknowledgments, pending lists, or replay across lost connections.

This leads to the following scenarios:

| Situation | Possible outcome |
|---|---|
| Publisher emits before subscriber sends `SUBSCRIBE` | Subscriber **misses** old messages |
| Subscriber sends SUBSCRIBE but drops before ACK | Uncertain how far subscription setup progressed |
| Subscriber is active then network breaks | Messages emitted while offline can be **permanently lost** for that subscriber |
| Subscriber reconnects and SUBSCRIBEs successfully | Only receives matching messages **after re-subscribing** |
| Callback receives message then crashes before business logic | Pub/Sub does not retry the event |
| Publisher times out after `PUBLISH` | Publisher may not know whether Redis distributed it |
| Subscriber needs to reprocess days later | Pub/Sub **has no history to re-read** |
| A service runs 5 replicas all SUBSCRIBEd to one channel | Every subscribed replica can get a copy; **not** a load-balanced work queue |

**Pub/Sub's at-most-once does not mean an application will never observe duplicate events.** For example, a client subscribed to both `SUBSCRIBE` on an exact channel and a matching `PSUBSCRIBE` pattern can receive two notifications across those two subscriptions. Publishers can also send duplicates due to retries or multiple emitters. Whenever duplicate execution causes harm, the application still needs event IDs and idempotency.

### 3.1. Differences from Redis Streams

| Requirement | Redis Pub/Sub | Redis Streams |
|---|---|---|
| Push messages immediately to online clients | Suitable | Usable |
| Store message history for re-reading | **No** | Yes (within Stream retention) |
| Offline consumer resumes from prior position | No | Yes via IDs/cursors |
| Consumer group sharing work across workers | No | Yes via `XREADGROUP` |
| Processing acknowledgment | No | `XACK` in consumer groups |
| Pending tracking / reclaim | No | Pending/claim mechanisms |
| Broadcast to every active subscriber | Yes | Requires separate consumer groups/cursors for fan-out |
| Fits rebuildable UI updates | Often yes | May be unnecessarily complex |
| Fits zero-loss workflows | Do not use Pub/Sub alone | Streams or durable broker/DB |

Redis Streams also **do not guarantee end-to-end exactly-once automatically**: if a consumer crashes, retries can reprocess entries; idempotency, retention, and persistence configs are still required. Still, Streams provide replay and acknowledgment mechanisms that Pub/Sub lacks.

**Rule of thumb:** if losing a notification is acceptable because state can be pulled from the source of truth, Pub/Sub can make sense. If every event is work that must run—such as payments or certificate issuance—prefer a message store/broker with replay and acknowledgments.

## 4. Subscriptions are state tied to a connection

### 4.1. What is stored where?

Subscriptions in Redis Pub/Sub live on the **client connection/session**. There is no Redis key representing "worker-1's subscription" to restore after reconnect.

Example:

~~~text
Connection A:
  SUBSCRIBE lessons:updates users:presence

Connection B:
  No SUBSCRIBEs

When connection A drops:
  A no longer has subscriptions on Redis
  B does not automatically inherit A's subscriptions
~~~

Thus a new socket does not "resume" old subscriptions. After reconnecting, you must **re-send the desired channel/pattern list** and wait for the corresponding subscription confirmations.

### 4.2. What the application must track

The application should maintain separately:

- **Desired subscriptions:** the set of channels, patterns, or shard channels the service *wants* to listen to, from config or business state.
- **Active connection:** the socket/client currently subscribed.
- **Acknowledged subscriptions:** channels that have received confirmation from Redis on the current connection.
- **Generation/epoch:** connection attempt counter, used to ignore callbacks/statuses arriving from an old connection.
- **Last message time:** timestamp of the last callback, for metrics only; low-traffic channels can validly sit silent.
- **Last successful heartbeat:** separate evidence of connection health if using `PING`/health protocols appropriately.
- **Reconciliation state:** snapshot version or cursor in the authoritative data store when detecting message gaps is needed.

If desired subscriptions change at runtime while reconnecting, the manager must read a fresh snapshot after re-establishing the connection so it does not re-subscribe to a stale list.

### 4.3. Should a subscribed connection execute GET/SET?

In traditional Redis Pub/Sub, `SUBSCRIBE` puts a connection into continuous message-stream mode. Under RESP2, commands permitted in the subscribed state are restricted; RESP3 may allow other commands while subscribed, yet that **does not mean one connection should serve all business operations**.

Java designs should generally dedicate:

- One **dedicated connection** for subscriptions and callbacks.
- A separate connection / connection pool for `GET`, `SET`, `PUBLISH`, and business queries.
- A message-processing thread or bounded internal queue so the network reader is never blocked.
- A reconnect and readiness manager decoupled from producers.

Never borrow a subscriber connection from a pool and return it while still subscribed. Never run heavy `GET`s or blocking operations inside callbacks on the same connection unless the library explicitly supports it safely.

## 5. Subscriber connection lifecycle

### 5.1. Basic state machine

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: Start / retry timer
    CONNECTING --> SUBSCRIBING: TCP/TLS/Auth OK
    CONNECTING --> BACKOFF: Failure
    SUBSCRIBING --> ACTIVE: All required subscribe ACKs
    SUBSCRIBING --> BACKOFF: Timeout / connection lost
    ACTIVE --> BACKOFF: EOF / IO error / disconnect
    BACKOFF --> CONNECTING: Delay + jitter
    ACTIVE --> STOPPING: Graceful shutdown
    BACKOFF --> STOPPING: Shutdown
    CONNECTING --> STOPPING: Shutdown
    SUBSCRIBING --> STOPPING: Shutdown
    STOPPING --> [*]
~~~

A real-world subscriber may also track a `DEGRADED` state if only a subset of subscriptions is ACKed or message handlers fall behind.

| State | Condition and required actions |
|---|---|
| `DISCONNECTED` | No active connection |
| `CONNECTING` | Open socket, TLS, authentication, connect timeout |
| `SUBSCRIBING` | Send configured SUBSCRIBE/PSUBSCRIBE/SSUBSCRIBE commands |
| `ACTIVE` | Received ACKs for all mandatory subscriptions |
| `BACKOFF` | Close broken connection, wait before retrying |
| `DEGRADED` (optional) | Connection up but missing subscriptions or falling behind |
| `STOPPING` | Stop scheduling reconnects, release connections/workers |

The **ACTIVE** state should depend on **Redis ACKs for required subscriptions**, not just the TCP connected event. An open socket that has not finished `SUBSCRIBE` does not guarantee current notifications will arrive.

### 5.2. CONNECTING is more than opening TCP

For Redis protected by TLS/ACLs, complete:

1. DNS/endpoint resolution.
2. TCP connect within timeout.
3. TLS handshake and certificate/hostname verification per policy.
4. Redis `AUTH` or ACL credential authentication.
5. Client metadata setup if needed and allowed.
6. Issuing subscription commands and awaiting ACKs.

A TCP connection that fails authentication or lacks channel permissions is not a healthy subscriber. Conversely, never "fix" a bad certificate by disabling TLS verification.

### 5.3. SUBSCRIBING must wait for ACKs

Redis emits replies of type `subscribe`/`psubscribe`/`ssubscribe` to confirm registration and the connection's subscription count (exact format depends on RESP/client). Many Java libraries surface these via callbacks like `onSubscribe`.

If a service requires three channels, the state manager must verify all three are ACKed before reporting **fully ready**. When adding channels dynamically, update the desired set and wait for ACKs on the newly added channels.

If the network breaks mid-`SUBSCRIBING`, never assume subscriptions took effect. Close the old connection, open a new one, and **re-send the full desired subscription set**.

### 5.4. ACTIVE does not prove zero missed messages

When a connection is ACTIVE, it is ready to receive matching messages; however:

- Callbacks may be backlogged and processing slowly.
- Redis may have just severed the connection due to output buffers.
- A network drop might not yet be detected by the OS/client.
- A brief offline window during a recent failover may already have caused missed messages.

Therefore, health state must combine **connectivity + subscription ACKs + heartbeats/monitoring + handler throughput**. More importantly, include state self-healing after interruptions for consistency-sensitive use cases.

## 6. When do disconnects happen and how are they detected?

### 6.1. Common causes

| Cause | Observable signs | Action needed |
|---|---|---|
| Redis restart | EOF, connection reset, transient reconnect errors | Open new connection and resubscribe |
| Primary failover | Socket drop, redirects/topology changes | Use cluster/sentinel-capable client, discover new node, resubscribe |
| NAT/LB idle timeout | Connection silent long, then times out or resets | Configure appropriate keepalive/heartbeat and idle timeouts |
| Network partition | No reads arriving, socket hangs until timeout | Read/heartbeat timeouts, bounded retries |
| Server output buffer full | Slow subscriber; Redis actively closes connection | Trim callback work, bound queues, monitor output buffers |
| Pod shutdown/deploy | Subscriber thread stopped | Graceful shutdown; don't expect messages while offline |
| ACL change | Subscribe command rejected | Fix least-privilege channel permissions |
| Excessive connections/retries | Connection failures or overload | Backoff, jitter, pool/connection budgets |
| Redis Cluster resharding | Shard channel moves to another owner | Refresh topology, re-subscribe per client support |
| Message handler exception | Callback dies or stops draining | Catch handler errors, emit metrics, restart handler if needed |

### 6.2. "No messages for 5 minutes" does not mean disconnected

A channel that only emits when a course adds a lecture can legitimately stay silent for hours. **Silence is not a connection error**.

To detect half-open connections, use mechanisms supported by your Redis client:

- Properly tuned TCP keepalive.
- Heartbeat `PING` on the subscribed connection per RESP/client semantics.
- Tracking heartbeat replies/callbacks with a dedicated timeout.
- Monitoring socket read/write, TLS, and protocol errors.
- Checking readiness via the state machine, never via message arrival counts.

`PING` behaves differently in Pub/Sub subscribed mode than for normal Redis commands; let the client library coordinate it if supported rather than writing a naive RESP2/RESP3 reader assuming every reply has the same shape.

Do not set heartbeats so aggressively that every service instance sends thousands of commands per second. Choose timeouts larger than normal network jitter and Redis latency spikes.

### 6.3. Pub/Sub output buffer limits

A slow subscriber can still cause Redis to queue messages faster than the client reads them. Redis holds pending outbound data in the **client output buffer**. If soft/hard limits for Pub/Sub clients are exceeded, Redis disconnects the client to protect server memory.

This is treacherous because naive code keeps reconnecting only to be **cut off repeatedly**, losing even more messages.

Solutions:

1. Callbacks only do minimal parse/validation and push into a **bounded** queue/worker.
2. Never run HTTP calls, slow SQL queries, or long-running tasks directly on the network reader callback.
3. Measure callback latency, queue depth, and overflow drops.
4. Scale downstream consumers or switch to Streams/queues if every event must be processed.
5. Never simply raise output buffer limits infinitely to mask a slow consumer design.

Administrative settings like `client-output-buffer-limit pubsub` require admin privileges and vary by Redis version/distribution. Never alter production settings without measuring and approval.

## 7. SUBSCRIBE, PSUBSCRIBE, and overlapping subscriptions

### 7.1. Exact channels

~~~redis
SUBSCRIBE app:lab:lessons:updates app:lab:users:presence
~~~

The connection registers two channels. Use `UNSUBSCRIBE channel` to drop one, or `UNSUBSCRIBE` with no arguments to drop direct channel subscriptions per command semantics.

### 7.2. Pattern subscriptions

~~~redis
PSUBSCRIBE app:lab:lessons:*
~~~

`PSUBSCRIBE` uses glob-style patterns to match channels such as `app:lab:lessons:updates` and `app:lab:lessons:comments`.

`PUNSUBSCRIBE` removes pattern subscriptions. For services with thousands of tenant-specific channels, patterns simplify registration but widen listening scope. Enforce ACLs, parse the actual channel name, and avoid subscribing to all tenants when a service should only handle one.

### 7.3. A message can arrive multiple times due to overlapping subscriptions

Suppose one client runs:

~~~redis
SUBSCRIBE app:lab:lessons:updates
PSUBSCRIBE app:lab:lessons:*
~~~

When a publisher publishes to `app:lab:lessons:updates`, the client can receive both a `message` frame and a `pmessage` frame. That is not Redis storing and replaying the message—it is **two distinct subscriptions matching**.

If business logic requires processing each event at most once, avoid overlapping subscriptions or deduplicate by event ID in the handler.

### 7.4. A channel is not a Redis key

A channel name like `app:lab:lessons:updates` does not appear as a key because `PUBLISH` and `SUBSCRIBE` create no Redis data key. `TTL channel` or `GET channel` will not reveal message retention. You cannot set a TTL on a subscription to trigger auto-replay or list past messages.

Standard Redis Pub/Sub is also not isolated by **database index** like keys under `SELECT 0` and `SELECT 1`. Never use database indices as tenant boundaries for channels; use channel naming, ACLs, and explicit authorization.

## 8. Designing safe reconnect and resubscribe

### 8.1. Reconnecting is not just calling SUBSCRIBE again

When a connection is broken, calling `SUBSCRIBE` on the stale connection object just produces repeated errors. The recovery flow should:

1. Mark the **current connection generation inactive**.
2. Ignore callbacks/ACKs arriving from old generations if the client distinguishes them.
3. Safely close or discard the broken connection.
4. Wait using **backoff with jitter**, avoiding simultaneous reconnects across all instances.
5. Open a **brand-new connection**, authenticate, and negotiate TLS if configured.
6. Read a fresh snapshot of current **desired subscriptions**.
7. Send appropriate `SUBSCRIBE`/`PSUBSCRIBE`/`SSUBSCRIBE` commands.
8. Wait for ACKs for the required list before marking `ACTIVE`.
9. Trigger or finish **business resync** if state might have changed while offline.
10. Resume heartbeat, callback, and network monitoring.

Re-sending `SUBSCRIBE` after reconnect never restores old messages. Resubscribing restores only the **future message path**.

### 8.2. Why exponential backoff + jitter?

Suppose a Redis primary restarts. If 2,000 pods immediately retry every 10 ms, the freshly restarted Redis faces a **retry storm**: hundreds of thousands of connect/auth/subscribe bursts in seconds, prolonging the outage.

A typical backoff formula:

\[
D_{\mathrm{cap}}(n)=\min(D_{\max}, D_0\times 2^n)
\]

Choosing full jitter:

\[
D_{\mathrm{retry}} \sim \mathrm{Uniform}(0,D_{\mathrm{cap}}(n)).
\]

Example assuming `D0=250 ms`, `Dmax=30 s`:

| Failure count n | Pre-jitter cap | Jitter range |
|---:|---:|---:|
| 0 | 250 ms | 0–250 ms |
| 1 | 500 ms | 0–500 ms |
| 2 | 1,000 ms | 0–1,000 ms |
| 3 | 2,000 ms | 0–2,000 ms |
| 4 | 4,000 ms | 0–4,000 ms |
| 7 | 30,000 ms (capped) | 0–30,000 ms |

These are **reference parameters**, not mandatory defaults. Tune against actual timeouts, load balancers, replica counts, Kubernetes liveness/readiness probes, and Redis capacity.

Notes:

- Cap backoff so services recover promptly once Redis stabilizes.
- **Reset the counter** only after a sustained healthy connected period, not after a few milliseconds of connection.
- Avoid spamming identical stack traces on every retry; use metrics and rate-limited logs.
- Separate **recoverable errors** (network, failover) from **configuration errors** (wrong password, bad TLS cert, channel ACL denial). Config errors need alerts and fixes, not endless retry loops.
- When shutting down, cancel pending reconnect timers and open no new connections.

### 8.3. Retry boundaries in a multi-worker application

If multiple threads detect a socket failure at once, each thread must not spawn a new subscriber connection. Have **one state machine/owner** per subscription group per instance, or explicit coordination across connections.

Use a `reconnecting` state flag or a dedicated single-threaded supervisor executor. Other threads mark degraded state rather than blindly re-subscribing the same group.

### 8.4. Dynamic subscriptions

A WebSocket gateway might update its channel list as learners join or leave classes:

~~~text
Desired at 10:00:
  app:tenant:t42:class:redis101
  app:tenant:t42:class:java202

Desired at 10:05:
  app:tenant:t42:class:redis101
  app:tenant:t42:class:redis301
~~~

If disconnected at 10:03 and reconnected at 10:06, it must subscribe to the **10:06 desired state**, not the stale initial list.

To prevent races:

- Store desired subscriptions in a concurrency-safe structure.
- On reconnect, snapshot the config and record the desired set's version.
- After ACKs arrive, check whether the desired set changed in the meantime.
- Apply any missing `SUBSCRIBE`/`UNSUBSCRIBE` delta once the new connection is ACTIVE.
- If a subscription is no longer authorized, remove it and stop forwarding messages to users even if trailing callbacks arrive.

### 8.5. Avoiding duplicate subscribe loops

Repeating `SUBSCRIBE` for the same channel on **the same connection** does not multiply independent subscriptions for that channel the way some expect. However, opening **multiple connections** subscribed to the same channel delivers a copy to every connection.

In an instance with multiple worker threads, decide explicitly between **one connection receiving and fanning out internally** vs. **each worker subscribing separately**. Both work, with different semantics and resource costs.

## 9. Java/Jedis: thread-blocking subscribers and dedicated connections

### 9.1. Why is subscribe typically a blocking call?

In Jedis, `jedis.subscribe(listener, channel)` normally **blocks the calling thread** to read messages and invoke callbacks until unsubscribed or disconnected. Never invoke it directly on an API server's main startup/request thread.

Architecture pattern:

~~~mermaid
flowchart LR
    A["Redis Pub/Sub connection"] --> B["Subscriber thread: fast read + callback"]
    B --> C["Bounded in-process queue"]
    C --> D["Application worker"]
    D --> E["Update UI / cache"]
    X["Redis command pool"] --> F["Business GET/SET/PUBLISH"]
~~~

A slow callback stalls reading subsequent messages, causing Redis output buffers to grow. Keep network reader handlers **short and non-blocking**—for example, parsing essential metadata and pushing into a bounded queue.

### 9.2. Jedis example receiving messages and subscription ACKs

Example assumes a lab Redis at `127.0.0.1:6379` and a Jedis version supporting `JedisPubSub`:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public class SubscribeOnceDemo {
    private static final String CHANNEL = "app:lab:lessons:updates";

    public static void main(String[] args) {
        try (Jedis subscriber = new Jedis("127.0.0.1", 6379)) {
            JedisPubSub listener = new JedisPubSub() {
                @Override
                public void onSubscribe(String channel, int subscribedCount) {
                    System.out.println("SUBSCRIBED " + channel);
                }

                @Override
                public void onMessage(String channel, String message) {
                    System.out.println("EVENT " + channel + " " + message);
                }
            };

            subscriber.subscribe(listener, CHANNEL); // blocking
        }
    }
}
~~~

In another terminal, publish:

~~~redis
PUBLISH app:lab:lessons:updates "lesson-101:published"
~~~

This example demonstrates callback flow but **is not a production subscriber**, lacking reconnect/backoff, bounded queues, readiness tracking, and clean shutdown.

### 9.3. Bounded reconnect loop example

This example **illustrates the core mechanics** of a Jedis reconnect loop on a subscriber thread. Different Jedis versions may vary exception types, callbacks, and overloads, so verify against your project's dependency version.

~~~java
import java.util.concurrent.ThreadLocalRandom;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;
import redis.clients.jedis.exceptions.JedisException;

public final class ReconnectingSubscriber implements Runnable {
    private static final String CHANNEL = "app:lab:lessons:updates";
    private static final long BASE_MS = 250;
    private static final long MAX_MS = 30_000;

    private volatile boolean running = true;
    private volatile boolean subscribed = false;

    @Override
    public void run() {
        int failures = 0;

        while (running && !Thread.currentThread().isInterrupted()) {
            subscribed = false;

            try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
                JedisPubSub listener = new JedisPubSub() {
                    @Override
                    public void onSubscribe(String channel, int count) {
                        if (CHANNEL.equals(channel)) {
                            subscribed = true; // ACK for this generation
                        }
                    }

                    @Override
                    public void onMessage(String channel, String message) {
                        try {
                            handleFast(channel, message);
                        } catch (RuntimeException ex) {
                            // Emit metrics/logs per policy; never kill the reader.
                            System.err.println("Handler error: "
                                + ex.getClass().getSimpleName());
                        }
                    }
                };

                jedis.subscribe(listener, CHANNEL); // blocks until exit
                failures = 0;
            } catch (JedisException ex) {
                // Lost connection / Redis error; classify ACL/config failures separately.
                System.err.println("Subscriber failure: "
                    + ex.getClass().getSimpleName());
                failures = Math.min(failures + 1, 16);
            } finally {
                subscribed = false;
            }

            if (!running) {
                break;
            }

            long cap = Math.min(MAX_MS, BASE_MS
                * (1L << Math.min(failures, 7)));
            long delay = ThreadLocalRandom.current().nextLong(cap + 1);

            try {
                Thread.sleep(delay);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                break;
            }
        }
    }

    private void handleFast(String channel, String message) {
        // Production: validate, offer to bounded queue; never call slow APIs.
        System.out.println(channel + ": " + message);
    }

    public boolean isSubscribed() {
        return subscribed;
    }

    public void requestStop() {
        running = false;
        // Must close/unsubscribe active connection per Jedis API in use.
    }
}
~~~

**Limitations of this example**:

1. `requestStop()` only flips a flag; **it is insufficient to wake a thread blocked inside `subscribe()`**. Production code must keep references to the listener/connection, invoke `unsubscribe` or close the connection per your Jedis API, join the thread with a timeout, and shut down cleanly.
2. This sample subscribes to **a single static channel**. Multiple channels/patterns require ACK sets, desired-state versioning, and dynamic updates.
3. It catches only runtime exceptions from callbacks and Jedis; other error classes need explicit policies.
4. It omits heartbeats/half-open detection, readiness timeouts, bounded queues, and state resync.
5. Resetting `failures=0` as soon as `subscribe` returns **does not prove long-term connection stability**. Production should reset backoff only after an extended healthy ACTIVE window or consecutive heartbeats.
6. Printing every message to stdout can bottleneck I/O. Replace with structured telemetry and non-blocking handlers.
7. Never share one `Jedis` instance concurrently across threads; isolate the subscriber connection.

In a real service, encapsulate this in a **`SubscriptionManager`** owning state, start/stop lifecycles, metrics, desired sets, retry policies, and callback contracts. Separating the core steps keeps the lesson clear without claiming production completeness.

### 9.4. Clean disconnection in Java

When a service receives a shutdown signal:

1. Set `running=false` and mark readiness false.
2. Stop accepting new requests depending on subscriber state, or route away to healthy instances.
3. Invoke `UNSUBSCRIBE`/`PUNSUBSCRIBE` appropriately, or close the subscriber connection per client API.
4. Wait for the subscriber thread to exit with a timeout; never block shutdown forever.
5. Drain or checkpoint already-queued work per strategy; Pub/Sub offers no ACK.
6. Close worker executors, metrics, and related resources.
7. Never trigger reconnects once shutdown is underway.

If the requirement is "never drop a task when a pod dies", graceful Pub/Sub shutdown **is not enough**. Use a durable queue/Stream.

### 9.5. Publishers require a separate connection

In Java/Jedis, a producer calls `jedis.publish(channel, message)` on a regular connection separate from the `subscribe` connection:

~~~java
import redis.clients.jedis.Jedis;

public class PublishDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            long recipients = jedis.publish(
                "app:lab:lessons:updates",
                "lesson-101:published"
            );
            System.out.println("Subscribers targeted: " + recipients);
        }
    }
}
~~~

`recipients` is not the count of consumers that completed processing. Without subscribers at publish time, Pub/Sub buffers nothing for latecomers.

## 10. Successful reconnect still requires business state recovery

### 10.1. Current state and events are different

Suppose a WebSocket gateway caches `course:redis101:published=false`. While the gateway is offline, the publishing service releases a new lesson, updates the database, and calls `PUBLISH`.

When the gateway reconnects and re-subscribes, **that notification is not replayed**, so the cache can remain stuck at `published=false` indefinitely even though the network link is now healthy.

Every use case must answer: **what must be true after missing a message?**

- If the notification only nudges users ("new lesson available") and opening the page fetches from the API, missing it may be acceptable.
- If the notification invalidates a cache where stale data cannot linger, configure reasonable TTLs and resync after disconnects.
- If the event triggers mandatory work (issuing certificates, billing), never rely on Pub/Sub alone.

### 10.2. Snapshot + revision for reconciliation

A manageable pattern:

~~~text
Source of truth (database / Redis state):
  course:redis101:revision = 42
  course:redis101:published = true

Pub/Sub notification:
  {"eventId":"e-1042","courseId":"redis101","revision":42}
~~~

The notification is strictly a **change signal**; the application uses `revision` to verify data and reload state when needed.

For instance, the gateway holds revision 40 and receives an event with revision 42 without seeing 41:

- Event 41 may have been missed during disconnection.
- Never guess state by applying an unknown delta.
- **Refresh state from the authoritative source**, advancing to the latest revision.
- Track gap counts and record resyncs.

Revision fields must be updated atomically/transactionally with the source state—never incremented solely in producer memory hoping events arrive in order.

### 10.3. Subscribe-then-snapshot sequence

A recovery sequence for subscribers:

1. Connect to Redis and **SUBSCRIBE**, waiting for the ACK.
2. Begin **buffering incoming events** in a short bounded queue.
3. Read **snapshot + revision** from the source of truth.
4. Apply buffered notifications with revision **strictly greater than the snapshot revision**; if a gap or queue overflow occurs, re-read the snapshot.
5. Transition the subscriber to LIVE mode once state is reconciled.
6. Run periodic reconciliation in case an isolated notification was lost with no subsequent event.

Why not "snapshot first, then subscribe"? Because of a **race window**: an update occurring between reading the snapshot and `SUBSCRIBE` taking effect would be missed completely.

"Subscribe first, then snapshot" with event buffering narrows that window, yet **does not turn Pub/Sub into a durable broker**. If the connection drops mid-buffering or the snapshot source doesn't expose consistent revisions, resyncs and bounded-staleness SLAs are still necessary.

### 10.4. Not every event is needed when only final state matters

For cache invalidation or an "online users count" widget, you do not need every intermediate event if you can fetch exact current state. A message simply signals:

~~~json
{
  "type": "COURSE_UPDATED",
  "courseId": "redis101",
  "revision": 42
}
~~~

Subscribers use the ID/revision to load current state; coalescing multiple bursts into a single refresh suffices. Under thousands of updates/sec, per-key coalescing slashes load. Never apply this pattern to workflows where **every single event must execute**.

## 11. Event ordering and duplicate handling

### 11.1. Do not assume global ordering

On a single live connection, messages generally arrive in the order Redis delivered them in the protocol stream. However, **never treat that as durable total ordering across multiple channels, publishers, reconnects, or failovers**.

For state processing, include:

- `aggregateId`: source entity ID, e.g., `courseId`.
- `revision`: monotonically increasing version **per entity**.
- `eventId`: event identifier for deduplicating producer retries.
- `occurredAt`: metadata for display/observability; never use instead of `revision` to establish causal order.
- `schemaVersion`: lets clients handle v1/v2 data contracts.

### 11.2. Error-handling callbacks

If a callback receives corrupt JSON or a handler throws an exception, Pub/Sub **has no retry queue**. Design handlers to:

1. Parse/validate payloads inside `try/catch`.
2. Classify errors: malformed, unknown schema, unauthorized channel, downstream failure.
3. Emit metrics and PII-safe logs.
4. Mark affected aggregates for resync when appropriate.
5. Never let one bad message kill the subscriber reader thread.
6. For tasks needing durable retries, persist into a Stream/queue before ACKing in the respective durable system.

### 11.3. Bounded queues and backpressure

Handing messages from callbacks to workers via a bounded queue keeps callbacks fast and makes growing backlogs observable.

When full, `offer()` fails. Handle this by:

- Coalescing per aggregate or flagging a full resync when notifications only invalidate state.
- **Never treating dropped mandatory events as acceptable**; switch to a durable mechanism.
- Never creating unbounded queues that trigger OutOfMemory errors in Java and stall the whole system.
- Tracking queue utilization and dropped/coalesced counts.

**Never use an in-memory Java queue to claim delivery guarantees.** If the JVM crashes, that queue vanishes too.

## 12. Redis Cluster and sharded Pub/Sub

### 12.1. Global Pub/Sub in Redis Cluster

Redis Cluster supports standard Pub/Sub, though cross-node message propagation and statistics scope differ from standalone deployments. An application client must not assume that subscribing on node A automatically keeps subscriptions intact across topology changes or failovers if node A fails.

Ensure you:

- Use a Redis client library that supports Redis Cluster topology where needed.
- Track active subscriber connections and their target nodes/endpoints.
- Verify subscription ACKs return after reconnect/failover.
- Test publishers running on different nodes from subscribers.
- Never treat `PUBSUB NUMSUB` on one node as the cluster-wide subscriber count.

### 12.2. Sharded Pub/Sub (Redis 7+ where supported)

Sharded Pub/Sub uses dedicated commands:

~~~redis
SSUBSCRIBE app:lab:shard:events
SPUBLISH app:lab:shard:events "lesson-updated"
SUNSUBSCRIBE app:lab:shard:events
~~~

In a Redis Cluster supporting sharded Pub/Sub, a **shard channel** maps to a hash slot and exchanges messages strictly within that shard, avoiding cluster-wide Pub/Sub broadcast.

Comparison:

| Property | Standard Pub/Sub | Sharded Pub/Sub |
|---|---|---|
| Subscribe | `SUBSCRIBE` | `SSUBSCRIBE` |
| Publish | `PUBLISH` | `SPUBLISH` |
| Unsubscribe | `UNSUBSCRIBE` | `SUNSUBSCRIBE` |
| Cluster scope | Cluster-wide Pub/Sub propagation | Scoped to shard/slot |
| Recovery on disconnect | Must resubscribe | **Must also resubscribe** |
| Offline replay | No | No |
| Business durability/ACK | No | No |
| Client requirement | Supports global Pub/Sub | Supports topology-based shard-channel routing |

Sharded Pub/Sub can lower inter-node Pub/Sub traffic in Cluster for suitable workloads. However, **it does not make messages durable**, adds no consumer groups, and provides no automatic protocol-level subscription restoration.

### 12.3. Hash tags and shard channel slots

Sharded channel naming example:

~~~text
app:tenant:{t42}:notifications
app:tenant:{t42}:presence
app:tenant:{t77}:notifications
~~~

Using hash tag `{t42}`, channels for tenant `t42` map to the same hash slot. This helps route shard channels together, yet **never put all tenants under one hash tag** if it creates a hotspot.

Across resharding/failovers, clients supporting sharded Pub/Sub must refresh topology and register on the new node/shard. Testing must cover `SSUBSCRIBE`, `SPUBLISH`, topology changes, and ACK verification after reconnect.

### 12.4. Do not mix subscription modes on matching names

`SUBSCRIBE`/`PUBLISH` and `SSUBSCRIBE`/`SPUBLISH` are **two separate mechanisms**. Never assume a publisher using `PUBLISH` reaches a subscriber registered via `SSUBSCRIBE` on the same channel name, or vice versa.

In Java libraries, select the proper API and verify your Redis/Jedis versions; never switch from global to sharded Pub/Sub merely by altering a channel string.

## 13. Monitoring subscriptions and resilience

### 13.1. Do not rely on PING alone

A successful Redis `PING` on a **normal connection** only proves that endpoint responds on that connection; it does not prove the dedicated `SUBSCRIBE` connection is alive or has all channels registered.

Monitor three layers:

| Layer | Question | Metrics / verification |
|---|---|---|
| Connection | Is the subscriber TCP/TLS/auth link alive? | Connection state, reconnect count, last heartbeat |
| Subscription | Are all required channels ACKed? | Desired count, acknowledged count, generation |
| Business processing | Are events reaching handlers and state staying fresh? | Handler errors, queue depth, reconcile status, revision lag |

**Do not base readiness solely on time since the last received message**, as channels can legitimately be quiet.

### 13.2. Redis diagnostic commands

Where ACL permissions allow:

~~~redis
PUBSUB CHANNELS app:lab:*
PUBSUB NUMSUB app:lab:lessons:updates
PUBSUB NUMPAT
INFO clients
INFO stats
INFO commandstats
CLIENT LIST
~~~

Meanings and limitations:

- `PUBSUB CHANNELS pattern` lists channels with direct subscribers within Redis/server scope. It **does not necessarily reveal pattern-only subscriptions**.
- `PUBSUB NUMSUB channel` returns direct subscription counts per channel; it is not a business ACK and **does not naively add pattern subscriptions**.
- `PUBSUB NUMPAT` reports pattern subscription counts in server scope, **not processed message counts**.
- `INFO clients` exposes client counts and Pub/Sub stats; exact fields depend on Redis version.
- `CLIENT LIST` can show clients in subscribed mode and buffer info, depending on version.
- On Redis Cluster, statistics from a single node/endpoint **may not represent the entire system**.
- For sharded Pub/Sub, check dedicated commands like `PUBSUB SHARDCHANNELS` and `PUBSUB SHARDNUMSUB` where supported.

To identify connections in a lab, name the client **before** subscribing via `CLIENT SETNAME lab-subscriber-1` if ACLs permit. Never put passwords, emails, or sensitive data in client names.

### 13.3. Metrics to collect in Java

| Suggested metric | Meaning | Example alert |
|---|---|---|
| `subscriber_connected` | Live connection status of instance | Disconnected past threshold |
| `subscriber_subscription_ready` | All desired subscriptions ACKed | Not ready after reconnect |
| `subscriber_reconnect_total` | Number of reconnects | Sudden spike |
| `subscriber_backoff_seconds` | Current retry wait duration | Repeatedly hitting cap |
| `subscriber_disconnect_duration` | Total offline time | Exceeds stale-state SLA |
| `subscriber_last_heartbeat_age` | Time since last successful heartbeat | Exceeds timeout |
| `subscriber_message_received_total` | Messages reaching callbacks | Measures traffic, not delivery guarantee |
| `subscriber_handler_error_total` | Parse/handler failures | Abnormal rise |
| `subscriber_queue_depth` | Internal backlog | Approaching capacity |
| `subscriber_queue_overflow_total` | Messages rejected by worker queue | Non-zero without recovery policy |
| `subscriber_reconcile_total` | State resync runs | Increases after disconnects |
| `subscriber_revision_gap_total` | Events showing skipped revisions | Signals lost updates or reordering |
| `subscriber_unknown_schema_total` | Incompatible payloads | Publisher/subscriber rollout mismatch |

Java metrics do not replace Redis metrics. A callback might enqueue instantly while downstream stalls. Measure p95/p99 of **callback enqueue**, **message processing**, and **resync**, separate from Redis server latency.

### 13.4. Kubernetes readiness and liveness

- **Liveness:** is the process/event loop still functional? Do not restart pods in a loop merely because Redis is undergoing a brief failover.
- **Readiness:** does the service hold required subscriptions and state to serve Pub/Sub-dependent features? If not yet resynced, report not ready or degraded.
- **Startup:** grant reasonable startup budgets for DNS/TLS/auth and subscribe ACKs so liveness doesn't kill pods during initial connect.
- **Shutdown:** stop reconnects, unsubscribe/close, and drain workers within termination grace periods.

If the entire Redis system has an outage, marking all subscriber pods not ready can take down unrelated features that don't rely on Pub/Sub. Design **dependency-specific readiness** and fallbacks per product needs rather than one rigid rule.

### 13.5. Alerts should not rely only on message volume

A low-traffic channel cannot alert on "no messages in 1 minute". Alert on:

- Frequent reconnects or missing ACKs within timeout.
- Failed heartbeats even during low expected traffic.
- Rising queue overflows or handler errors.
- Source-of-truth revisions advancing while local snapshots stay stale past SLA.
- Redis reporting abnormal output buffers or connection spikes.
- Subsets of pods failing to resubscribe after failover.

Always distinguish **a live transport link** from **caught-up business state**.

## 14. Event formats, security, and channel management

### 14.1. Minimal event envelope

State-change notification example:

~~~json
{
  "eventId": "e-1042",
  "schemaVersion": 1,
  "type": "COURSE_UPDATED",
  "tenantId": "t42",
  "aggregateId": "redis101",
  "revision": 42,
  "occurredAt": "2026-11-29T08:00:00Z"
}
~~~

This is an **illustrative payload**, not a real message emitted by a live system.

`eventId` and `revision` help detect/mitigate duplicates and gaps, yet **do not make Pub/Sub a durable broker**. Timestamps aid logging/observability; never use them instead of monotonic revisions to determine fresher state.

If payloads carry user data, tokens, or PII, every service on that channel can see them. Transmit **minimal IDs and metadata**, letting authorized services fetch details from an authenticated source.

### 14.2. Channel naming conventions

Example:

~~~text
app:<env>:<tenant>:<domain>:<event-family>

app:prod:t42:lessons:updates
app:prod:t42:users:presence
app:staging:t42:lessons:updates
~~~

Standardize:

- Environment/tenant to prevent cross-publishing between production and staging.
- Domain and event family, e.g., `lessons:updates`.
- Version when semantics break, if needed.
- Payload schema and consumer compatibility rules.
- Pattern subscription boundaries: an overly broad `PSUBSCRIBE app:prod:*` can expose data outside a service's scope.

Channel names **are not a self-sufficient security boundary**. Enforce Redis ACLs (including channel permissions where supported), network segmentation, and end-user authorization on reads. Never let public APIs subscribe directly to arbitrary user-supplied channel names.

### 14.3. ACLs and permitted channels

Redis supports ACLs for commands and, on supported versions, channel pattern restrictions for Pub/Sub. Directives like `&pattern` govern channel permissions in ACL syntax.

Instead of granting `*` subscribe access to all services, scope permissions to required namespaces. Because ACL expressions and behavior differ across Redis versions, **verify directly** using your target user, `SUBSCRIBE`/`PSUBSCRIBE`/`PUBLISH`/`SSUBSCRIBE` commands, and channel sets.

`NOPERM` errors on subscribe normally require fixing permission config; **retrying every 100 ms** will never fix invalid credentials or ACLs.

### 14.4. Security during reconnects

Never log passwords, credentialed Redis URLs, or sensitive raw messages in reconnect logs. Verify TLS certificates and hostnames; when certificates expire, alert and rotate them instead of disabling TLS for faster reconnects.

Do not use Redis Pub/Sub to broadcast sensitive data indiscriminately; fan-out increases exposure risk if subscriptions/ACLs are misconfigured.

## 15. When must you switch to Streams or a durable broker?

### 15.1. Selection checklist

| Use case | Is Pub/Sub enough? | Why |
|---|---|---|
| "Online status" refreshed by heartbeats/TTLs | Usually yes | State can refresh |
| Optional live UI notifications | Usually yes | Missing one event is tolerable |
| Cache invalidation hints with TTL + periodic reconciliation | Can suffice | Staleness is bounded by TTL/resync |
| Mandatory step-by-step status updates | Usually **no** | Offline gaps lose events |
| Issuing a certificate once per completion | **No** | Needs durable work queue/idempotency |
| Sending emails requiring retries on worker crash | **No** | No ACK/pending |
| Payments, audit trails, or ledgers | **No** | Needs authoritative data store and transactions |
| Multiple workers sharing tasks one-by-one | **No** | Pub/Sub broadcasts to all subscribers instead of balancing |
| Multiple consumers needing independent history replay | **No** | Keeps no message history |

### 15.2. Using Redis Streams with consumer groups

In a recoverable pipeline:

~~~text
Producer:
  XADD app:events:lessons * type COURSE_COMPLETED lessonId redis101 userId u42

Workers:
  XREADGROUP GROUP lesson-workers worker-1 COUNT 10 BLOCK 5000
    STREAMS app:events:lessons >

After business processing succeeds:
  XACK app:events:lessons lesson-workers <entry-id>
~~~

These lines illustrate a **workflow pattern**, not complete copy-pasteable commands. Consumer groups must be created via `XGROUP CREATE` (if absent), and `XREADGROUP` must use appropriate IDs/cursors. Pending entries, retries/reclaiming (e.g., `XAUTOCLAIM`), stream trimming, and retention require dedicated design.

Streams preserve history within retention bounds, yet **do not automatically give exactly-once across databases/email**. You must still manage idempotency, acknowledgments, and transactional sources.

### 15.3. Combining a durable log with Pub/Sub for fast notifications

A pattern suited to many systems:

~~~mermaid
flowchart LR
    P["Producer"] --> D[("Durable store / Redis Stream")]
    D --> C["Consumer worker with retry + checkpoint"]
    P --> R[("Redis Pub/Sub: fast signal")]
    R --> U["UI/WebSocket subscribers"]
    U -->|"Reconnect: refresh snapshot"| D
~~~

Here Pub/Sub only **wakes up / accelerates updates**, while the data store/Stream persists events or state that clients can re-read. Coordinate writes and notifications so the application never confuses "PUBLISHed" with "transaction committed".

A variation emits only `resourceId,revision` after the database transaction commits; subscribers always fetch state from the database. If notification emission itself cannot be lost, consider a transactional outbox or durable synchronization mechanism.

## 16. Connection-lifecycle failure test scenarios

Never intentionally take down production Redis. Run every scenario below in an **isolated lab/staging** environment with clear metrics.

### 16.1. Normal online subscriber

1. Open Terminal A and run `SUBSCRIBE app:lab:lessons:updates`.
2. Verify the ACK.
3. Open Terminal B and run `PUBLISH` twice.
4. Confirm A receives two messages.
5. Check `PUBSUB NUMSUB` on the relevant server.

**PASS:** healthy connection and subscription ACKs observed; never infer business handler execution from `PUBLISH` recipient counts.

### 16.2. Subscriber offline at publish time

1. Close Terminal A or unsubscribe.
2. Terminal B emits `offline-event`.
3. Reopen Terminal A and subscribe.
4. B emits `online-event`.

**Expectation:** A **does not receive** `offline-event` automatically; A receives `online-event`. This is Pub/Sub semantics, not a Redis bug.

### 16.3. Redis restart or failover in lab

1. Run a Java subscriber with a reconnect loop and metrics.
2. Verify ACTIVE state and ACKs.
3. Restart lab Redis or trigger a lab failover per procedure.
4. Observe DISCONNECTED/BACKOFF/CONNECTING/SUBSCRIBING transitions.
5. Wait for ACKs after the server returns.
6. Compare state with the data source and run reconciliation.
7. Check retry counts, jitter, recovery latency, and missed messages.

**PASS:** service automatically re-subscribes and final state matches policy after resync. Never set PASS criteria as "every offline notification was replayed", as Pub/Sub cannot satisfy that.

### 16.4. Publisher faster than consumer

1. In lab only, run a producer emitting a bounded burst of messages.
2. Intentionally add slow processing in the subscriber callback.
3. Observe Java queue depth, Redis output buffers, and callback durations.
4. Verify whether the server disconnects the slow subscriber per configuration.
5. Switch to a bounded queue and verify overflow/resync policies.

**PASS:** no OOM crashes; the system detects degradation and recovers cleanly. For zero-loss events, move to a durable queue/Stream.

### 16.5. Dynamic subscriptions and cleanup

1. Subscribe to channels A/B and verify ACKs.
2. Change desired subscriptions to A/C.
3. Unsubscribe B, subscribe C, and verify ACKs.
4. Simulate a reconnect; verify only A/C are re-subscribed.
5. Stop the service, cancel retries, and close connections cleanly.

**PASS:** desired state matches acknowledged state; no dangling connections or workers remain after shutdown.

### 16.6. Cluster and sharded Pub/Sub

1. Set up a lab Redis Cluster supporting `SSUBSCRIBE`/`SPUBLISH`.
2. Pick shard channels with clear hash tags.
3. Subscribe and publish using a topology-aware client.
4. Test failover/resharding per lab procedure.
5. Observe the client refreshing slot routing and re-ACKing.
6. Confirm missed offline messages are not auto-replayed.

**PASS:** client restores subscriptions on the valid shard without mixing global and sharded Pub/Sub.

## 17. Common symptoms and diagnostics

| Symptom | Possible cause | Check / resolution |
|---|---|---|
| Subscriber gets nothing while Redis PING is OK | Not SUBSCRIBEd, missing ACK, wrong channel, ACL | Verify subscription ACK / desired set and channel name |
| Works at startup, stops after deploy | Old connection lost, no reconnect loop | Track state and resubscribe on new connection |
| Reconnects repeatedly every few seconds | Idle timeout, network, output buffer, or ACL error | Inspect connection errors, buffers, TLS, retry metrics |
| Messages sent during downtime never arrive | Pub/Sub has no replay | Reconcile snapshot or use Streams |
| PUBLISH returns 1 yet UI doesn't update | Recipient counted, processing unconfirmed | Check callbacks, queues, handler errors, state |
| Same message received twice | Channel & pattern overlap, multiple connections, producer retry | Audit subscriptions and event ID deduplication |
| Callback exception kills subscriber | Uncaught handler exception | Wrap in try/catch, emit metrics, resync, restart connection |
| Queue grows continuously | Worker slower than message rate | Bounded queue, scale, coalesce, or durable queue |
| Pod restart storm after Redis failover | Missing exponential backoff/jitter | Add retry policy and proper startup/readiness |
| Cannot subscribe after ACL change | `NOPERM` on channel permissions | Fix ACL policy; do not retry aggressively |
| Subscriber silent with no socket error | Half-open connection / low-traffic channel | Heartbeats; distinguish normal idle from network drop |
| Redis memory spikes during Pub/Sub burst | Output buffer buildup on slow subscribers | Client metrics, buffer limits, faster handling |
| Cache stale after reconnect | Missed invalidation event | Snapshot/revision + periodic resync |
| Cluster node changed, some channels silent | Stale topology/slot routing | Use Cluster-aware client and re-subscribe |
| SPUBLISH doesn't reach SUBSCRIBE | Mixing global and shard Pub/Sub | Pair `SPUBLISH/SSUBSCRIBE` or `PUBLISH/SUBSCRIBE` |
| PUBSUB NUMSUB says 0 despite PSUBSCRIBE | NUMSUB excludes pattern subscriptions | Inspect pattern subscriptions |
| Services on different SELECT DBs share messages | Channels aren't scoped by logical Redis DB | Namespace channels + ACLs/tenants |
| Shutdown hangs on subscribe() | Blocking call wasn't unsubscribed/closed | Explicitly close connection, join thread with timeout |

## 18. Practice exercises

**Environment:** local/staging Redis with `app:lab:...` channels. Use two terminals for publisher/subscriber; never disrupt production Redis or alter shared server/ACL configs.

### Exercise 1 — Subscription ACK and messages after subscribing

~~~redis
SUBSCRIBE app:lab:lessons:updates
~~~

In another terminal:

~~~redis
PUBLISH app:lab:lessons:updates "lesson-101:published"
~~~

**Task:** describe the subscribe and message replies, and explain why Terminal A must keep the connection open to continue receiving.

### Exercise 2 — Messages lost while offline

Close Terminal A, publish `offline-event`, then re-subscribe and publish `online-event`.

**Task:** identify which message is received, why there is no replay, and alternatives if `offline-event` cannot be lost.

### Exercise 3 — Overlapping channel and pattern subscriptions

~~~redis
SUBSCRIBE app:lab:lessons:updates
PSUBSCRIBE app:lab:lessons:*
~~~

Publish one message to the `updates` channel.

**Task:** explain why receiving across two subscription types can produce duplicate callbacks; propose ways to avoid overlaps or deduplicate via event ID.

### Exercise 4 — Reconnect with backoff

Take the Jedis subscriber demo, add a supervisor running on a dedicated thread with retry timing. Simulate pausing/disconnecting lab Redis.

**Task:** log the `DISCONNECTED→CONNECTING→SUBSCRIBING→ACTIVE` timeline, retry count, total offline time, and how retry storms are avoided.

### Exercise 5 — Half-open and idle channels

Create a very quiet channel. After 10 minutes without messages, verify whether the connection is actually broken.

**Task:** distinguish valid idle behavior from lost connectivity; recommend heartbeats and timeouts suited to your client/version.

### Exercise 6 — Bounded queue and callback exceptions

Feed the callback a malformed message alongside a burst of messages. Measure queue capacity, handler error count, and callback latency.

**Task:** explain why blocking work must stay out of Redis subscriber callbacks; describe overflow policies and when to move to Streams.

### Exercise 7 — Snapshot/revision after reconnect

A subscriber holds revision 40. While offline, state advances to revision 42; Pub/Sub carried events in between with no replay on reconnect.

**Task:** design the `subscribe/ACK → buffer → snapshot v42 → drop or apply events by revision` workflow; explain why periodic reconciliation is still needed.

### Exercise 8 — Redis Cluster and sharded Pub/Sub

On a Cluster lab supporting it, run `SSUBSCRIBE`/`SPUBLISH` on a shard channel and test node changes.

**Task:** explain hash-slot routing, differences between global and sharded Pub/Sub, and why sharded mode still lacks ACKs/replay.

### Exercise 9 — Architecture selection

Classify three event types: "user online", "cache invalidated", "send certificate exactly once".

**Task:** choose Pub/Sub, Pub/Sub + state reconciliation, or durable Stream/broker; state lost-message tolerance, idempotency, and authoritative data sources.

### Exercise 10 — Java implementation checklist

Design `SubscriptionManager` with channel config, generation, desired/ACK sets, retry policy, bounded queue, metrics, shutdown, and readiness.

**Task:** explain which connection handles subscriptions, which handles normal commands, how to unblock `subscribe()` on shutdown, and how to test failover.

## 19. Self-check questions

1. Is a Redis Pub/Sub subscription bound to a Redis key or to a connection?
2. Does a reconnecting subscriber automatically receive messages emitted while offline?
3. Why does a positive `PUBLISH` count not prove handlers finished?
4. Why doesn't Pub/Sub replace a durable work queue when ACKs are required?
5. Why isn't a successful TCP connection enough to declare subscriptions ready?
6. What role does `onSubscribe`/subscribe ACK play in the state machine?
7. During Redis failover, why must subscribers re-subscribe on the new connection?
8. How do exponential backoff + jitter mitigate retry storms?
9. Why shouldn't you reset retry counters right after a connection survives a few milliseconds?
10. How do desired subscriptions differ from acknowledged subscriptions?
11. Why do dynamic subscriptions need versioning or desired-set reconciliation?
12. What Redis mechanism can cause a slow callback to get its connection dropped?
13. Why should callbacks avoid blocking HTTP/database calls?
14. Does Redis Pub/Sub at-most-once eliminate all duplicates in the application?
15. What happens when `SUBSCRIBE` and `PSUBSCRIBE` are active simultaneously?
16. Do channels have TTLs or isolation across `SELECT` logical Redis databases?
17. Why isn't 5 minutes without messages proof of a broken connection?
18. What is the difference between liveness and readiness during Redis failover?
19. Why isn't `PUBSUB NUMSUB` the number of processed messages?
20. How do `SSUBSCRIBE`/`SPUBLISH` differ from standard Pub/Sub in Cluster?
21. Does Sharded Pub/Sub replay missed messages when a subscriber goes offline?
22. Why must reconciliation use the same versioned state model/source?
23. Why can reading a snapshot before subscribing create a race?
24. If an event is missed with no follow-up events, how is stale state detected?
25. Which use cases fit Redis Streams and consumer groups better?
26. Why does a consumer group with ACKs still require business idempotency?
27. Should `NOPERM` errors on subscribe be retried continuously?
28. What shutdown action stops a blocking Jedis `subscribe()` thread from hanging?
29. How do Redis Cluster topology changes affect sharded channel subscriptions?
30. When should notifications be coalesced, and when must zero events be dropped?

## 20. Summary and production application checklist

| Guarantee needed | How to implement |
|---|---|
| Single owner per subscription connection | Dedicated subscriber manager/thread |
| Broken connections don't silently hang service | Detect EOF/exceptions/heartbeats and reconnect |
| No retry storms | Exponential backoff + jitter + caps and proper resets |
| Never "connected" before full registration | Wait for subscribe ACKs on desired channels |
| Re-register after reconnect | Reapply all desired channels/patterns/shard channels |
| Never mix subscriber connection with command pool | Dedicated connection and separate pool |
| Fast callbacks | Validate, enqueue bounded, separate workers |
| No stale state from missed notifications | Snapshot + revision + periodic reconciliation |
| Never promise non-existent replay/ACK | Use Streams/durable broker when every event matters |
| Deduplicate at business layer | Event IDs, idempotency, avoid overlapping subscriptions |
| Cluster/failover resilience | Topology-aware client, resubscribe, and smoke tests |
| Tenant/channel security | Channel ACLs, namespaces, authorization, TLS |
| Operational observability | Reconnect counts, ACK readiness, queue overflows, revision lag |
| Clean shutdown | Stop retries, unsubscribe/close, join thread with timeout |

**Remember:** Redis Pub/Sub operates on **subscriptions tied to a live connection**; when the connection drops, subscriptions vanish and messages published offline **are not replayed**. Reconnecting must open a valid connection, resubscribe, and wait for ACKs, using backoff/jitter to avoid overload. For rebuildable state, use snapshots/revisions and reconciliation to close gaps; for mandatory tasks, use Redis Streams or an appropriate durable broker. Never confuse an ACTIVE subscriber with synchronized data, or a successful `PUBLISH` with confirmed business execution.
