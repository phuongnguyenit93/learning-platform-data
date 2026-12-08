# Choosing List, Pub/Sub, or Streams Based on Requirements

## Objectives and Scope

In the **Message Processing** chapter, this lesson helps you choose a mechanism for passing jobs and events in Redis based on what must happen when a producer, consumer, or Redis fails. After this lesson, you will be able to:

- Distinguish between a work-sharing queue, live notification broadcasting, and a replayable event log.
- Identify the message-loss or duplicate-processing windows of each option.
- Use basic commands to demonstrate List, Pub/Sub, and Streams.
- Connect the decision to persistence, memory management, key design, and Java application operations.

Redis is a key–value data system with multiple data structures. List and Stream are data stored at keys; Pub/Sub is a mechanism for broadcasting notifications over channels. You cannot infer from the name "Redis" that all three provide the same storage capabilities or delivery guarantees.

The examples use commands available in Redis 6.2 and later, as they rely on `BLMOVE` and `XAUTOCLAIM`. When practicing, enter the commands in an interactive `redis-cli` session in a test environment. Use two sessions when you need a producer and consumer running concurrently. The returned IDs are illustrative; replace them with the actual IDs in your session.

## 1. Start with the Processing Contract

Suppose an e-commerce system needs three flows:

1. One of several workers generates preview images for products. Images can be regenerated via a periodic scan.
2. Open dashboards receive notifications of new order counts. Upon reconnecting, a dashboard loads the current state from an API.
3. Both the shipping service and the analytics service receive order-confirmed events. Each service needs to process missed events after an outage.

All three involve "messages", yet their requirements differ. Before picking commands, answer:

| Question | Impact on Choice |
|---|---|
| Does one message need to be processed by one worker or multiple services? | Work sharing differs from broadcasting the same event to multiple groups. |
| Can an absent consumer afford to miss messages? | If not, you need a place to hold the backlog and track read positions. |
| After reading, if a worker dies, who recovers it? | You need in-flight job tracking and a reclaim mechanism. |
| Do you need to replay history? | Payloads must be retained long enough; live notifications alone are not enough. |
| Can the business side effect tolerate duplicate processing? | Idempotency is required when retries or ambiguous delivery outcomes occur. |
| Is strict completion ordering required? | Multiple workers and retries can break completion order. |
| How long and how many bytes of backlog can be retained? | Capacity limits and full-buffer policies are required. |

This is the application's contract. A data structure only provides part of the mechanism to fulfill that contract.

### Terms to Distinguish

A **producer** creates messages; a **consumer** receives and processes messages. **Delivery** is handing a message to a consumer, whereas **processing** is the actual side effect such as sending an email or updating an order. **Acknowledgement**, abbreviated as ack, signals that the consumer has finished processing according to the application's convention.

- **At-most-once:** a message may fail to arrive or fail to be processed; the mechanism does not automatically redeliver to recover.
- **At-least-once:** the recovery mechanism may redeliver until processing succeeds; duplicates must be tolerated. This guarantee also depends on whether data is retained and whether the system continues retrying.
- **Exactly-once effect:** the business side effect is recorded only once. This is a broader requirement than Redis delivering one entry to one consumer.

## 2. Quick Selection Table

| Criterion | List with Direct Pop | Pub/Sub | Streams with Consumer Groups |
|---|---|---|---|
| Primary model | Work-sharing queue | Broadcast to connected subscribers | Log and work sharing within each group |
| Message when no consumer is present | Remains in List if the key still exists | Not retained for later delivery | Remains in Stream if not deleted or trimmed |
| After consumer receives | Element is removed from List | No server-side ack or pending tracking | Can be tracked in the Pending Entries List |
| Dead worker recovery | Self-built; can use a processing List | No replay of missed messages | Uses pending, claim, and ack |
| Replay history | None after pop, unless saved separately | None | Yes, by ID within retained data |
| Multiple services receiving the same event | Manually replicate into multiple queues | Yes, for online subscribers | Each service uses an independent group |
| Retry, DLQ, scheduled rerun | Application-built | Application must have another source | Pending foundation provided; policy still built by application |
| Best suited for | Simple jobs with explicit recovery requirements | Instant signals that may be missed | Jobs requiring recovery or events requiring replay |

The corresponding mechanisms are described in the [List](https://redis.io/docs/latest/data-types/lists/), [Pub/Sub](https://redis.io/docs/latest/develop/pubsub/), and [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/) documentation. "Data exists in Redis" does not automatically mean the data is safe on disk or has reached a replica.

```mermaid
flowchart TD
    A[Message to deliver] --> B{Can offline consumers miss it?}
    B -->|Yes, only live signal needed| C[Pub/Sub]
    B -->|No| D{Need history or multiple independent groups?}
    D -->|Yes| E[Streams]
    D -->|No| F{Simple queue and willing to self-build recovery?}
    F -->|Yes| G[List]
    F -->|No| E
    E --> H[Design ack, reclaim, idempotency, and retention]
    G --> I[Choose direct pop or processing List based on loss tolerance]
```

The diagram is a design guide for this lesson, not a rule that every queue must migrate to Streams. A system that already has a broker meeting its contract does not need to switch just because Redis is already present in the infrastructure.

## 3. List: Compact Queue, but Understand When Elements Disappear

### 3.1. FIFO with RPUSH and BLPOP

The producer pushes to the right; the consumer pops from the left:

```text
RPUSH demo:thumbnail:ready job-101
RPUSH demo:thumbnail:ready job-102
BLPOP demo:thumbnail:ready 5
```

The first pop returns the key name and `job-101`. With a single List, the `RPUSH`/`BLPOP` pair provides FIFO extraction order. `BLPOP` waits up to 5 seconds if the queue is empty; a timeout does not mean a job failed. Multiple workers can wait on the same queue to share work. However, extraction order does not guarantee completion order when jobs have varying processing times. See [BLPOP](https://redis.io/docs/latest/commands/blpop/).

Failure window to notice:

```text
Redis removes job-101 from the List
          |
          v
Worker receives job-101
          |
          X worker dies before generating image
```

The List no longer has `job-101`; there is no pending state or automatic ack for that pop. This approach fits when the application deliberately accepts job loss or has a reliable regeneration mechanism from another source. Do not use the simplicity of the example as an excuse to ignore lost orders, lost payments, or mandatory notifications.

### 3.2. Processing List Narrows the Job-Loss Window

Instead of popping and then manually adding to an in-progress list with two commands, `BLMOVE` moves an element between two Lists in one atomic operation:

```text
RPUSH demo:{mail}:ready job-201
BLMOVE demo:{mail}:ready demo:{mail}:processing LEFT RIGHT 5
```

Upon successful processing, the application removes the job from the processing List:

```text
LREM demo:{mail}:processing 1 job-201
```

`BLMOVE` supports blocking and has been available since Redis 6.2. The processing List queue pattern is described in [LMOVE](https://redis.io/docs/latest/commands/lmove/) and [BLMOVE](https://redis.io/docs/latest/commands/BLMOVE/). `LREM ... 1` searches for and deletes one matching element, so it is not an operation that searches by a field inside JSON; see [LREM](https://redis.io/docs/latest/commands/lrem/).

Use unique job IDs in the List; payloads can be stored in a Hash or the source system. If multiple jobs share the same payload string, confirming by content can delete the wrong occurrence. If the payload in another key has a TTL, the expiration must cover both waiting and retry times; still having an ID after losing its payload remains a processing failure.

The pattern above is only the foundation. The application must still build:

- Owner worker metadata, start timestamp, and attempt count.
- A reaper to detect abandoned jobs and return them to the queue.
- Coordination between the reaper and slow workers to avoid moving still-running jobs.
- Retry limits, backoff, and a place to store persistently failing jobs.

A List does not automatically record a timestamp or lease for an element. If job movement and metadata are written via separate operations, you must handle crashes in between. If updates across multiple keys need to be grouped, only the Redis portion can be protected by an appropriate transaction or script; that does not automatically cover sending an external email.

After the email is sent but before `LREM`, the worker can still crash. The reaper returns the job to the queue and the email may be sent again. Therefore, a processing List supports building at-least-once recovery, not an exactly-once effect.

### 3.3. When to Keep List

Decision example: a thumbnail generation queue needs only one worker pool, the source data allows scanning for missing images, traffic is small, and the development team accepts operating a compensating mechanism. A List can satisfy this with few moving parts.

If you end up having to build ownership, pending tracking, claiming, history, and multiple independent groups yourself, evaluate Streams. The cost to compare is the entire recovery and operational codebase, not just the length of an `RPUSH` command.

## 4. Pub/Sub: Live Signals for Active Listeners

Open session A:

```text
SUBSCRIBE demo:orders:changed
```

In session B:

```text
PUBLISH demo:orders:changed '{"eventId":"evt-301","orderId":"ord-42","version":7}'
```

The subscriber receives the payload over its active subscription connection. If session A disconnects before publish, that message does not wait to be delivered when A returns. Pub/Sub has at-most-once semantics and provides neither a history store nor server-side processing ack. See [Pub/Sub delivery semantics](https://redis.io/docs/latest/develop/pubsub/).

The return value of `PUBLISH` describes the number of clients sent to according to the command rules; it does not confirm that a business side effect has completed. In Redis Cluster, the counting method also has specific scoping described in the [PUBLISH](https://redis.io/docs/latest/commands/publish/) documentation. Do not use this number to conclude "email sent successfully".

### Suitable Pattern: Notify of State Change, Then Read the Source of Truth

A dashboard can handle updates as follows:

```text
Connect or reconnect
    -> load current state from API
Receive orders:changed
    -> reload required data or check version
Disconnect
    -> upon return, resynchronize state
```

The notification is a signal to speed up updates. Correctness comes from reloading state. For an in-JVM cache, sending only invalidation over Pub/Sub without TTL, version checks, or a reconnect sync step can leave stale cache entries behind.

A channel is not a data key that can be `GET` or given `EXPIRE` to retain messages. Choosing names with environment and business domain, such as `prod:orders:changed`, helps avoid mixing streams. Pub/Sub is also not isolated by Redis logical database: selecting a different database does not create a separate channel namespace. Namespace details are in the [Pub/Sub documentation](https://redis.io/docs/latest/develop/pubsub/).

### Slow Subscribers Remain a Problem to Handle

Payloads can accumulate in the connection buffer if a subscriber reads slowly. Upon hitting the corresponding output buffer limit, Redis may disconnect the client. This buffer is not a durable backlog for replaying after reconnect; see [Redis client handling](https://redis.io/docs/latest/develop/reference/clients/).

In a Java application, the subscription callback should hand off work to an executor with a bounded queue, keep callbacks short, and track reconnect counts. Creating your own queue in JVM RAM does not replace recovery capability after the JVM stops. If messages cannot be missed, switch the contract to a mechanism with storage and read positions.

## 5. Streams: Retaining Data and Tracking Progress by Group

### 5.1. Distinguishing Stream, Group, and Consumer

A Stream contains entries with an ID and field/value pairs. There are two reading modes to distinguish:

- `XREAD` reads entries after an ID; the application manages its own read position. Multiple independent readers can read the same data. See [XREAD](https://redis.io/docs/latest/commands/xread/).
- `XREADGROUP` reads in the context of a consumer group. Consumers in the same group share work; the group tracks entries that have been delivered but not yet acked. See [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

```text
                          Orders Stream
                          /            \
                   group billing      group analytics
                   /          \             |
              bill-1          bill-2      report-1
```

`bill-1` and `bill-2` split new entries within group `billing`. Group `analytics` has independent progress so it can also process that event. This combines fan-out across services with work sharing inside each service.

The consumer name should identify an active worker. Avoid having multiple concurrent workers share the same name and assuming Redis will distinguish each process's history.

### 5.2. Creating Groups and Adding Events

Using a new test namespace, create two groups first:

```text
XGROUP CREATE demo:{orders}:events billing 0 MKSTREAM
XGROUP CREATE demo:{orders}:events analytics 0
```

`MKSTREAM` creates an empty Stream if it does not exist yet. Position `0` lets the group start from entries currently retained at the beginning of the Stream. If you choose `$` when creating the group, the group starts at the current end and only receives entries added afterward. Choosing this position is a business decision when deploying a new service. Re-running the command for an existing group raises `BUSYGROUP`; do not handle this by deleting an active group. See [XGROUP CREATE](https://redis.io/docs/latest/commands/xgroup-create/).

Producer adds an event:

```text
XADD demo:{orders}:events * eventId evt-401 type OrderConfirmed orderId ord-42 schemaVersion 1
```

Redis returns an ID, such as `1730000000000-0`. This is the entry ID in the Stream; `eventId` is the application-assigned business identifier. Keeping `eventId` stable across publish retries helps consumers recognize an event that was added to the Stream multiple times with different entry IDs.

### 5.3. Receive, Process, Then Ack

A worker reads entries never delivered to the group:

```text
XREADGROUP GROUP billing bill-1 COUNT 10 BLOCK 5000 STREAMS demo:{orders}:events >
```

`>` requests new entries for the group. `BLOCK 5000` is in milliseconds, unlike the second-based timeout unit in the `BLPOP` and `BLMOVE` examples. When the command delivers entries normally, Redis records them in the **Pending Entries List**, abbreviated **PEL**. Do not use `NOACK` if the contract requires tracking and recovering unfinished entries. See [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

After the business side effect has been successfully recorded, ack the actual ID received:

```text
XACK demo:{orders}:events billing 1730000000000-0
```

`XACK` removes the entry from the PEL of group `billing`. It does not delete the payload from the Stream and does not acknowledge on behalf of group `analytics`. See [XACK](https://redis.io/docs/latest/commands/xack/).

### 5.4. A Dead Worker Does Not Mean Entries Immediately Move to Another Worker

Inspect pending entries:

```text
XPENDING demo:{orders}:events billing
XPENDING demo:{orders}:events billing - + 10
```

The detailed form lets you inspect the ID, owning consumer, idle time, and delivery count. This is the tool for identifying unacked work; see [XPENDING](https://redis.io/docs/latest/commands/xpending/).

Worker `bill-1` can re-read pending entries belonging to that same consumer name:

```text
XREADGROUP GROUP billing bill-1 COUNT 10 STREAMS demo:{orders}:events 0
```

Calling the command with `0` does not mean "read all pending entries of every consumer". To take over work left behind by another stopped worker, you can use:

```text
XAUTOCLAIM demo:{orders}:events billing bill-2 60000 0-0 COUNT 10
```

The command inspects pending entries idle for at least 60,000 milliseconds and transfers eligible ownership to `bill-2`. The application must process the returned entries, then ack after success. You must continue scanning using the returned cursor rather than always starting at `0-0`; when the cursor returns `0-0`, one scan pass ends. Periodically scan again to detect entries that become overdue later. See [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

Idle time only measures since the relevant delivery or claim, and does not prove the old process is dead. Choosing too low a threshold can steal work from a worker that is still running. Using 60 seconds in the example is not a recommended setting for every task; it must be based on processing time, dependency timeouts, and recovery policy.

Claiming also cannot stop an external side effect still running on the old worker. This is another reason for idempotent processing.

## 6. Ack Does Not Solve Duplicate Business Side Effects

Consider the following sequence:

```text
1. Worker receives evt-401.
2. Updates delivery status in database successfully.
3. Worker dies before XACK.
4. Another worker claims the entry and reprocesses evt-401.
```

If you ack before step 2, a crash can lose the job. If you ack after step 2, a crash can cause reprocessing. No reordering of those two operations creates an atomic transaction between Redis and another database.

An application design can use a transaction in the business database:

```text
BEGIN
    insert eventId into processed_event table with UNIQUE constraint
    if eventId already exists: treat this side effect as already recorded
    if not yet present: update business state in the same transaction
COMMIT
then XACK the entry in Redis
```

This is a suggested design pattern, to be implemented according to the transaction and unique-conflict handling capabilities of the database in use. The processed marker and the business change must commit together. If the side effect calls an external provider, you need an idempotency key or reconciliation mechanism from that system; a local table does not make a remote call atomic.

Using `SET ... NX EX` to mark "processed" before the side effect has a job-loss window: the marker is written but the side effect has not completed. Writing the marker after the side effect has a duplicate window. A Redis key can aid coordination, but does not by itself replace idempotency design for the business side effect.

On the producer side there is also a failure window: the database committed the order, and the application died before `XADD`. If the contract requires not missing events after commit, you can design a transactional outbox in the source database and forward to Redis with retries. Consumers still need duplicate detection. This is a complementary architectural decision for both List and Streams.

## 7. Retries, Poison Messages, and Ordering

Streams provides recovery metadata, but the application must still define the policy:

| Failure Type | Recommended Handling |
|---|---|
| Temporary dependency timeout | Bounded retry with backoff delay and jitter. |
| Malformed schema payload | Record the reason and move to an error store for inspection. |
| Message always crashes worker | Stop infinite retry loop, alert, and isolate. |
| Worker dies mid-flight | Reclaim overdue pending entries, process idempotently. |
| Consumer persistently slower than producer | Shed load, scale capacity, or apply intake limits. |

A **Dead-letter queue**, abbreviated **DLQ**, is where messages that cannot complete per policy are quarantined. A separate Stream can be used, though Redis does not automatically create a DLQ just because an entry fails multiple times. You can inspect delivery count via pending entries to inform the decision; see [Streams and poison message handling](https://redis.io/docs/latest/develop/data-types/streams/).

When moving to a DLQ, you must record the message and reason before relinquishing responsibility in the original group. If adding to the DLQ succeeds but a crash occurs before ack, a retry may write a duplicate DLQ entry. If you ack first and writing to the DLQ fails, the failure record may be lost. You can use a Redis script/transaction for updates on the same server/slot or design the DLQ to deduplicate by `eventId`. Do not perform external I/O inside a Redis script.

**Entry order differs from side-effect order.** Two workers can receive A then B, yet finish B before A. Reclaiming A widens the gap further. If ordering by `orderId` is needed, you can partition by order ID, limit concurrency within a partition, check business version, and reject invalid transitions. A single Stream does not guarantee completion order under parallel processing.

## 8. Persistence, Retention, Memory, and Clustering

### 8.1. Storing in a Data Structure Is Not Enough Against All Data Loss

List and Stream can participate in RDB/AOF depending on Redis configuration. RDB is a snapshot; AOF logs mutating operations with a sync policy that affects the data-loss window and latency. Choose based on acceptable data loss and test recovery; see [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

Replication is asynchronous by default. An enqueue acknowledged as successful by the primary may still not have reached a replica when failover occurs. Therefore, evaluate worker crashes, Redis restarts, and sudden primary loss separately. Consumer groups solve processing progress; they do not replace a data-safety policy; see [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Pub/Sub does not turn into a replayable log when AOF is enabled. Key persistence does not create history for channels.

### 8.2. Retention Must Protect Slow Consumers

You can cap Stream length using:

```text
XTRIM demo:{orders}:events MAXLEN ~ 100000
```

`~` specifies an approximate cap; `MAXLEN` measures entry count, not seconds or bytes. Trimming deletes data from the start of the Stream. Never assume this command only removes entries already processed by all groups. Capabilities and options depend on the Redis version; the example uses basic syntax for illustration. See [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

A preliminary budget calculated by the designer:

```text
entries to retain >= peak ingress rate × required offline duration
```

For example, assuming 500 entries/sec and a 2-hour outage requires at least 3,600,000 entries, before adding headroom and catch-up time. This is not yet a RAM estimate: payloads, data structures, groups, pending entries, fragmentation, and buffers also count. Measure with real payloads and actual retention policies.

`EXPIRE` on a Stream or List key expires the entire key, not each individual message. Do not put a short TTL on a critical queue just to free memory; a clear retention and recovery policy is required.

### 8.3. Queues Should Not Be Treated Like Regenerable Cache

Eviction can remove keys when Redis runs low on memory, depending on policy. Losing a cache key can usually be reloaded; losing a queue key can lose all unfinished work. Consider isolating workloads and configuring appropriately. With `noeviction`, write errors when memory is exhausted must be handled and never treated as a successful enqueue. See [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Monitor both Redis capacity and in-JVM queues. Removing limits on one side only shifts backlog accumulation to the other side.

### 8.4. Hash Tags and Scaling Limits

The two keys `demo:{mail}:ready` and `demo:{mail}:processing` share the hash tag `{mail}`, placing them in the same hash slot in Redis Cluster for multi-key operations like `BLMOVE`. Similarly, if atomic updates across a source Stream and DLQ are needed, design keys around cluster constraints. See [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Sharing a slot also has a cost: a large queue or Stream does not automatically spread storage work across shards. Adding consumers does not resolve a single hot key. When partitioning, you must redefine per-partition ordering and how producers select a partition.

## 9. Implementation Notes with a Java Client

Whether using Lettuce, Jedis, or another abstraction, map the following business states clearly. The snippet below is Java pseudocode, not a specific library's API:

```java
for (Message message : readNewOrRecoveredBatch()) {
    try {
        applyBusinessChangeIdempotently(message.eventId(), message.payload());
        acknowledge(message.streamEntryId());
    } catch (TemporaryFailure ex) {
        recordFailure(message, ex);
        // Keep pending; a bounded retry/reclaim mechanism will handle it next.
    } catch (PermanentFailure ex) {
        moveToDeadLetterSafely(message, ex);
        // This method must fulfill the designed failure-transfer and ack contract.
    }
}
```

A read loop using only `>` is insufficient: add a path for pending entries and reclaiming. Also:

- Dedicate appropriate connections for blocking reads and subscriptions; avoid letting waiting commands tie up resources needed by application requests.
- Set client timeouts longer than the blocking duration with a reasonable margin; maintain a way to stop workers and reconnect.
- Bound batch sizes, concurrency, and executor queues; ack only after actual success.
- Distinguish business errors from ack errors. An ack timeout can occur after Redis has already accepted the ack; subsequent attempts must be safe.
- When a producer times out during enqueue, treat the outcome as unknown. Retrying may create two entries; keep `eventId` stable.
- Include `schemaVersion`, business IDs, and necessary tracing metadata; avoid putting unnecessary sensitive data into payloads.

These are client design requirements; verify the API and connection-usage rules of the exact Java library version chosen when writing production code.

## 10. Observability to Validate the Choice

| Mechanism | What to Observe | Signals Requiring Investigation |
|---|---|---|
| List | Ready/processing length, job age, enqueue/completion rate | Ready grows continuously; processing does not drop; many jobs requeued |
| Pub/Sub | Reconnects, slow subscribers, update latency, resync count | Dashboards miss updates or JVM accumulates callbacks |
| Streams | Lag per group, pending count, pending age, retries, DLQ, ack rate | Group falls behind; very old pending entries; repeated errors on same eventId |
| Entire Redis | Memory, write errors, latency, persistence, and replication | Enqueue fails or latency rises even with unchanged consumer count |

With Streams, you can start with:

```text
XINFO GROUPS demo:{orders}:events
XPENDING demo:{orders}:events billing - + 10
XLEN demo:{orders}:events
```

`XINFO GROUPS` provides group information; fields such as lag may have unusable values depending on version and state. Do not subtract pending from `XLEN` to infer backlog: acked entries can still remain in the Stream, and each group has different progress. See [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/).

Measuring message age and completion time from application data assesses SLAs more accurately than entry counts alone.

## 11. Practice Exercises on Selection

Perform these in a dedicated test namespace; never run worker-stopping or trimming operations on a production system.

### Scenario A: Dashboard Update Notifications

Requirement: users need current state; missing a signal while offline is acceptable if reconnecting reloads full state.

**Recommended choice:** Pub/Sub combined with a state-read API. Stop the subscriber, publish, then restart it to observe there is no replay. Then run the state-reload step to verify the system still obeys the contract.

### Scenario B: Regenerable Image-Generation Queue

Requirement: one worker receives each job; missing images are scanned and regenerated; history for other services is not needed.

**Recommended choice:** List can suffice. Stop a worker after `BLPOP` to observe the job has disappeared. If the requirement changes to "immediately recover abandoned worker jobs", evaluate a processing List and reaper cost or switch to Streams.

### Scenario C: Shipping and Analytics Both Process Orders

Requirement: each service tracks its own progress; a one-hour outage must still allow processing missed events; shipping side effects must not be duplicated.

**Recommended choice:** Streams with two groups, sufficiently long retention, and idempotency on business side effects. Read an entry in `billing` without acking, inspect pending, wait past the test threshold, then claim with another consumer. Verify group `analytics` can still process the entry independently.

Finally, document a decision covering: who receives messages, loss tolerance, recovery approach, deduplication method, retention duration, memory limits, and error metrics. If those items are not yet described, the choice has only reached the data-structure level, not yet a message-processing design.
