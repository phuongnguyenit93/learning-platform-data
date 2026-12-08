# Comparing Pub/Sub, Streams, and Task Queues in Redis

## 1. One message, three different system designs

Redis is a key–value database offering Strings, Hashes, Sets, Sorted Sets, Streams, TTLs, replication, clustering, and various Java clients. Beyond storing and reading data, Redis can transmit **live notifications**, maintain **event logs**, or supply primitives to build **task queues**. These three needs look similar because all have producers and consumers, yet **their delivery contracts are fundamentally different**.

Consider an online course platform:

1. An instructor clicks "Start live stream"; open browsers need the alert immediately. Offline users do not need old alerts later.
2. When a payment succeeds, the learning service, email service, and analytics service **all** need to observe the event; a temporarily paused service must be able to catch up.
3. A user uploads a video; transcoding must be picked up by **one of several workers**, retried if that worker crashes, and never processed erratically.

Three initial patterns to weigh:

| Goal | Suitable approach |
| --- | --- |
| Broadcast immediately to those **currently listening** | **Redis Pub/Sub** |
| Append ID-ordered events for replay by multiple independent consumer groups | **Redis Streams** |
| Dispatch each job to one worker with completion tracking and retries | **Task queue**, buildable with **Redis Lists**, **Streams consumer groups**, or a dedicated queue system |

**Never equate "task queue" with a single Redis data type.** It is a *work-processing pattern*; both Redis Lists and Streams can implement queues, differing in ACK, observability, replay, and recovery capabilities.

**Learning objectives**

- Distinguish fan-out from competing consumers, and ephemeral signals from replayable data.
- Understand `PUBLISH`, `SUBSCRIBE`, `PSUBSCRIBE`; `XADD`, `XREAD`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM`; `LPUSH`, `BRPOP`, `BLMOVE`, `LREM`.
- Identify when messages can be lost, delivered twice, or left pending.
- Make informed design choices for fan-out, queuing, retries, dead-lettering, and retention.
- Integrate Java clients properly with blocking calls, ACKs, and idempotency.
- Understand the impact of TTLs, memory, Redis Cluster, replication, and failover.

## 2. Core mindset: notifications, logs, and tasks

```text
                 PRODUCER
                    |
         +----------+-----------+
         |          |           |
         v          v           v
      PUB/SUB     STREAM      TASK QUEUE
         |          |           |
      SUB A       Group A     Worker 1
      SUB B       Group B     Worker 2
      SUB C                    Worker 3

   Every online   Each group    Each job is
   SUB receives   reads with    normally handed
   the message    own cursor    to one worker
```

### Fan-out vs. competing consumers

**Fan-out** broadcasts one piece of information to multiple recipients: dashboards, email notifiers, and analytics may all observe the same order event.

**Competing consumers** share a single pool of work across multiple workers: one transcoding job runs on one worker at a time, not duplicated across every worker.

A **Pub/Sub channel** naturally performs fan-out to connected subscribers. **Multiple consumers in one Stream consumer group** naturally share work within that group. If you need **both fan-out and independent processing**, create **multiple consumer groups** on the same Stream: each group tracks its own progress, while workers inside a group split the work.

### Durability and ACK are two separate axes

**Retaining messages** (message retention) does not mean **messages were processed**. Redis Streams can keep entries already `XACK`ed; conversely, an un-`XACK`ed entry can lose its payload if trimmed/deleted by policy. A List can hold jobs in a Redis key without having a Pending Entries List like Streams.

Real applications must separate five states:

- *Accepted*: producer received Redis confirmation of the write command.
- *Delivered*: Redis sent the message to a consumer.
- *Processed*: business logic succeeded.
- *Acknowledged*: consumer reported completion per the queue/group protocol.
- *Durable*: data is persisted safely enough to meet the system's RPO/RTO.

Never collapse all five states into one `success` boolean.

## 3. Pub/Sub: live notifications for connected subscribers

Pub/Sub in Redis uses **channels**. Producers call:

```redis
PUBLISH lab:events:live '{"type":"lesson.started","lessonId":"42"}'
```

A subscriber listening to a channel:

```redis
SUBSCRIBE lab:events:live
```

A subscriber can register multiple channels or patterns:

```redis
SUBSCRIBE lab:events:live lab:events:alerts
PSUBSCRIBE lab:events:*
```

`PSUBSCRIBE` uses glob patterns, not SQL regexes. A client subscribed to both an exact channel and a matching pattern can receive multiple notifications for one publish because those are independent subscriptions.

### Testing with two redis-cli windows

**Terminal A — subscriber:**

```bash
redis-cli
```

Once connected:

```redis
SUBSCRIBE lab:events:live
```

**Terminal B — publisher:**

```bash
redis-cli
```

Once connected:

```redis
PUBLISH lab:events:live '{"type":"lesson.started","lessonId":"42"}'
```

If Terminal A subscribed first, it receives a message with channel and payload. Try closing the subscriber, publishing a second time, and re-subscribing: **the message sent while absent is not replayed**.

In RESP2, a connection in subscribed mode is restricted in allowed commands; typically applications use **one dedicated connection for receiving** and another for publishing/reading data. RESP3 expands command capabilities while subscribed, yet does not turn Pub/Sub into a durable queue.

### What does PUBLISH return?

`PUBLISH` returns the subscriber count tallied by Redis per command semantics and cluster config. **It does not confirm Java callbacks succeeded**, is not the number of end users who saw an alert, and creates no retryable receipt.

Example:

```redis
PUBLISH lab:events:live "ping"
```

Returning `0` simply means no matching active subscribers exist right now. **This is not a Redis error**, and Redis does not save `ping` to send when a new subscriber connects later.

## 4. Pub/Sub delivery limits: fast, with no replay

Redis Pub/Sub provides **at-most-once** delivery semantics:

- Redis sends messages only to active subscribers.
- No per-subscriber consumer cursor or pending list exists.
- No `XACK`, retries, or built-in queue retention for offline subscribers.
- If a subscriber disconnects, lags, or errors after receiving, the message can be **lost for that subscriber**.
- There is no way to ask "what messages did I miss 5 minutes ago?" using the channel alone.

Notifications arrive in Redis's processing/publish order for a given stream of commands, yet never infer absolute ordering across multiple producers, channels, or nodes, nor rely on Java callbacks finishing in order if dispatched asynchronously.

### When should you use Pub/Sub?

- Real-time UI status updates while users are online.
- Cache-refresh signals where clients have a fallback path to reload from an authoritative source.
- Droppable alerts recoverable by reading current state.
- Suggestive events or telemetry not requiring full historical retention.

### When should Pub/Sub NOT be the sole channel?

- Paid orders, invoicing, or monetary operations.
- Tasks that must run after workers restart.
- Audit logs, history replay, tracking un-ACKed messages.
- Systems required to prove an event was received and processed by a service.

A common pattern is **persisting durable state first**, then `PUBLISH`ing a "please refresh" signal. Subscribers that miss the signal can fetch current state later. If **the event itself** must be preserved, use a retention-backed log/queue instead of Pub/Sub alone.

## 5. Sharded Pub/Sub in Redis Cluster

Redis Cluster offers **global Pub/Sub** and **sharded Pub/Sub** (from Redis 7.0+ with appropriate commands). Sharded Pub/Sub uses:

```redis
SSUBSCRIBE lab:live:shard:42
SPUBLISH lab:live:shard:42 "lesson-started"
```

These differ from ordinary `SUBSCRIBE`/`PUBLISH`. A sharded channel maps to a **hash slot**; message delivery stays scoped within the shard per Cluster rules, avoiding cluster-wide broadcast overhead at massive scale.

**Notes:**

- `SSUBSCRIBE`/`SPUBLISH` require compatible server and client versions.
- A sharded channel still does not persist messages or provide ACKs/replay.
- Never assume `PUBLISH` and `SPUBLISH` share the same channel delivery domain.
- Channel names, slot routing, ACL channel patterns, and cluster-aware clients must be tested directly.
- Managed Redis services may impose specific feature and routing constraints.

Subscriber counts from Cluster Pub/Sub introspection commands can be node-local; never treat `PUBSUB NUMSUB` or `PUBLISH` return values as an exact global user delivery metric.

## 6. Streams: storing ID-indexed entries for replay

**Redis Streams** store an ordered sequence of entries by ID. Each entry holds field/value pairs and remains in the Stream key until deleted, trimmed, expired, or lost under operational failure.

```redis
XADD lab:stream:orders * type order.created orderId 42 eventId evt-001
XADD lab:stream:orders * type order.paid orderId 42 eventId evt-002
XLEN lab:stream:orders
XRANGE lab:stream:orders - +
```

`XADD ... *` lets Redis auto-generate monotonically increasing Stream IDs, typically `milliseconds-sequence`. `XRANGE` reads ascending; `XREVRANGE` reads descending. `XLEN` returns the count of **currently stored** entries, not all events ever produced.

Unlike Pub/Sub, a consumer can re-read surviving entries after **disconnecting** by persisting its cursor ID or using a consumer group.

### Reading without a consumer group via XREAD

```redis
XREAD COUNT 10 STREAMS lab:stream:orders 0-0
```

Reads entries with IDs **strictly greater than** `0-0`, creating no pending state and requiring no `XACK`. To watch for new messages after the last processed ID:

```redis
XREAD BLOCK 2000 COUNT 10 STREAMS lab:stream:orders 1700000000000-0
```

Replace the placeholder ID with your application's **actual** last ID. `BLOCK 2000` instructs Redis to wait up to 2,000 milliseconds if no matching entry exists yet. `XREAD` stores no server-side client cursor; safe resuming requires the app to persist and restore its last-processed ID.

**Warning:** `XREAD ... STREAMS key $` sets `$` to the latest point at wait-start time, not "read all history". Using `$` upon reconnect skips entries added while offline.

## 7. Streams consumer groups: sharing work and tracking pending entries

Consumer groups allow multiple workers to split processing of **one Stream**; Redis tracks delivery state and pending IDs.

### Creating a group

```redis
XGROUP CREATE lab:stream:orders group:email 0 MKSTREAM
```

`0` lets the new group receive surviving entries from the beginning when consuming. Using `$` starts the group only on entries **added after group creation**, skipping older history for new deliveries.

`MKSTREAM` creates an empty Stream key if missing. `XGROUP CREATE` errors if the group name already exists; initialize during provisioning or handle the already-exists error cleanly.

### Reading via a group

```redis
XREADGROUP GROUP group:email worker-a COUNT 2 BLOCK 2000 STREAMS lab:stream:orders >
```

Here:

- `group:email`: consumer group name.
- `worker-a`: specific consumer name, kept stable across worker lifecycles.
- `>`: requests entries **not yet delivered to any consumer in this group**.
- `COUNT 2`: maximum entries returned in one command reply.
- `BLOCK 2000`: wait up to 2 seconds if no new entries exist.

When an entry is delivered via `XREADGROUP`, Redis tracks it in the group's **Pending Entries List (PEL)** until acknowledged. After business processing finishes:

```redis
XACK lab:stream:orders group:email <entry-id>
```

`<entry-id>` is a placeholder for the ID **returned by `XREADGROUP`**. `XACK` removes the group's pending reference for that ID; it **does not delete the entry from the Stream**.

### Two workers in the same group

```text
Stream orders:  E1   E2   E3   E4   E5
                  \  |    |   /     /
                   \ |    |  /     /
               Group:email
                  /       \
              worker-a  worker-b

If E1 is delivered to worker-a, E1 will not be delivered again
to worker-b via XREADGROUP ... > in the same group.
```

This is **work sharing within a group**, not broadcasting every entry to **every worker**. If `worker-a` crashes or stalls, the group needs a **pending-claim mechanism** rather than expecting `worker-b` reading `>` to magically receive E1.

## 8. Pending entries, retries, and recovery with XAUTOCLAIM

If a worker reads an entry and crashes before `XACK`, that entry stays in the group's PEL. Redis **does not know on its own whether external systems finished the job**.

Inspecting groups:

```redis
XPENDING lab:stream:orders group:email
XINFO GROUPS lab:stream:orders
XINFO CONSUMERS lab:stream:orders group:email
```

These commands expose total pending counts, consumers, delivery counts, and stats per Redis version/capability. When a worker dies, transfer ownership of entries idle long enough:

```redis
XAUTOCLAIM lab:stream:orders group:email worker-b 60000 0-0 COUNT 10
```

- `60000` is the **minimum idle time of 60,000 ms**, not a blocking duration.
- `0-0` is the starting cursor to scan pending IDs; the reply returns the next scan cursor.
- `worker-b` is the consumer taking new ownership of claimed entries.
- `COUNT 10` bounds work per scan round per command semantics; inspect the returned cursor and continue when needed.

`XAUTOCLAIM` arrived in Redis 6.2. `XCLAIM` claims explicit IDs; choose whichever fits your recovery worker. Redis 8.8 also adds extended nack/release primitives on supported deployments, though never assume newer commands exist across every Redis version.

### When should you call XACK?

```text
XREADGROUP
    |
    v
Validate payload and idempotency key
    |
    v
Execute business task (e.g., write SQL / call service)
    |
    +--- Transient error ---> Keep pending or handle controlled retry
    |
    +--- Permanent error ---> Write DLQ + reconcile, then ACK per policy
    |
    v
XACK after side effect is safely persisted
```

Never `XACK` before finishing the work just to shrink pending counts: if the worker dies after ACK but before finishing, the group loses track of that entry. Conversely, if the side effect succeeded and the worker dies **before ACK**, another consumer can reprocess the entry. Hence **idempotency remains mandatory** for work with external side effects.

### Poison messages and dead-letter queues

Malformed messages or persistent failures loop forever if blindly claimed and retried. Define:

1. Maximum attempts, distinguishing transient vs. permanent errors.
2. Backoff/delays and processing deadlines.
3. Storage for error details, sanitized payloads, event IDs, and relevant stack traces.
4. A dedicated dead-letter Stream/key or separate DLQ system.
5. ACKing the original message once safely recorded in the DLQ per contract.

`XPENDING` tracks delivery/idle metadata; a successful `XAUTOCLAIM` never guarantees the retry will succeed. Recovery loops need metrics, rate limits, and duplicate handling.

## 9. Stream retention: keeps history, yet neither infinite nor immutable

Streams can hold entries long-term **as long as the key exists, memory/durability suffice, and entries aren't trimmed/deleted**. Producers routinely bound Stream length:

```redis
XADD lab:stream:bounded MAXLEN ~ 10000 * type lesson.viewed lessonId 42
XLEN lab:stream:bounded
```

The `~` denotes **approximate trimming**, letting Redis trim along efficient structural boundaries; `XLEN` is not guaranteed to stay fixed at 10,000. Redis also supports `XTRIM` with `MAXLEN` or `MINID` in matching versions.

```redis
XTRIM lab:stream:bounded MAXLEN ~ 5000
EXPIRE lab:stream:bounded 86400
```

`EXPIRE` sets a TTL on the **entire Stream key**; it does not give each entry an individual 24-hour TTL. Once the key expires, consumer groups, pending entries, and data for that key vanish.

**Major risk:** trimming/deleting entries too early can erase payloads while a consumer group still holds pending IDs (depending on mechanism, version, and deletion policy). Workers then see pending references whose business payload is gone.

Redis 8.2 adds deletion controls integrated with consumer-group state such as `XACKDEL`/`XDELEX` and reference policies, yet these **do not replace** retention planning, lag monitoring, and version compatibility checks. For legal/compliance audits, use an immutable/durable store meeting retention mandates rather than relying solely on a trimmed Stream.

## 10. Basic task queues with Redis Lists

A Redis List can serve as a simple queue:

```redis
LPUSH lab:queue:ready job-001
LPUSH lab:queue:ready job-002
LLEN lab:queue:ready
BRPOP lab:queue:ready 5
```

In this setup:

- Producers push jobs onto the left via `LPUSH`.
- Workers pop jobs from the right via `BRPOP`, yielding FIFO order here.
- `5` waits up to **5 seconds** if the List is empty, returning nil on timeout.
- Multiple workers calling `BRPOP` compete for work; each element is **popped by only one successful caller**.

This is a minimal **competing-consumer queue**, not fan-out: two workers will not both receive `job-001`.

### Why direct List popping easily loses jobs

```text
T1 Redis List: [job-001, job-002]
T2 worker-a BRPOP -> gets job-001; job-001 removed from List
T3 worker-a crashes before transcoding video
T4 Redis List: only job-002 remains
```

Redis keeps no automatic pending record for `BRPOP`, so `job-001` disappears from the ready queue. Systems that **must not lose jobs** need to extend this with a processing list/lease/ack or move to Streams consumer groups.

List commands also create no stable-ID event log and do not let new consumers replay already-popped and ACKed jobs. If the product needs job history and progress auditing, a plain List is insufficient.

## 11. Reliable queues with BLMOVE: from ready to processing

Redis 6.2+ provides `LMOVE` and blocking `BLMOVE`. The **reliable queue with Lists** pattern moves jobs **atomically inside Redis** from a ready list to a processing list:

```redis
LPUSH lab:queue:ready job-101
LPUSH lab:queue:ready job-102

BLMOVE lab:queue:ready lab:queue:processing RIGHT LEFT 5
```

`BLMOVE source destination RIGHT LEFT timeout` pops the **rightmost** element from source and pushes it to the **left** of destination in one command. When `ready` is empty, it waits up to 5 seconds, or `0` to wait indefinitely (mind client timeouts and shutdowns).

After finishing work, the worker removes the job from the processing list:

```redis
LREM lab:queue:processing 1 job-101
```

**This is an application-convention ACK**, not `XACK`. `LREM` returns the count of removed elements; `1` removes at most one matching element in the command's search direction.

### What improved

If a worker crashes between popping and ACKing, the job remains in the **processing list** instead of vanishing from Redis. A recovery process can inspect the processing list and decide whether to requeue or fail it.

### What you still must build yourself

- **Unique job IDs:** if two jobs share the exact string payload, `LREM` could remove the wrong one; use immutable IDs and store job details in separate keys or wrap them in the payload.
- **Ownership:** Redis Lists do not know which worker owns which job or whether that worker is alive.
- **Leases/deadlines:** store `startedAt`, `leaseUntil`, heartbeats, or per-worker processing lists.
- **Retries:** when leases expire, a watchdog must safely requeue jobs without concurrent double-claims.
- **DLQ:** repeatedly failing jobs must move to a dead-letter list per policy.
- **Observability:** `LLEN` counts items, offering no Pending Entries List / idle time / delivery count like Streams.
- **Cluster:** `BLMOVE` is a multi-key command; source and destination must satisfy **same hash slot** constraints in standard Redis Cluster.

Redis Cluster example:

```text
jobs:{video}:ready
jobs:{video}:processing:worker-a
```

Both keys share `{video}` and live in one slot. However, forcing all system jobs into one hash tag creates a hot shard. Partition by workload unit and account for cross-key move constraints.

**Do not default to `BRPOPLPUSH` in new code:** since Redis 6.2, `BLMOVE RIGHT LEFT` supersedes it; `BRPOPLPUSH` is deprecated in newer versions.

## 12. How do List queues and Stream consumer groups differ?

| Capability | List `BRPOP` | List `BLMOVE` + processing | Stream consumer group |
| --- | --- | --- | --- |
| Deliver one job to one worker | Yes | Yes | Yes within **one** group |
| Block when empty | `BRPOP timeout` | `BLMOVE timeout` | `XREADGROUP BLOCK ms` |
| Keep job while processing | No | Yes, moved to processing list | Yes, entry remains in Stream |
| Built-in Redis pending/ACK | No | No; manual `LREM` & tracking | Yes, `XPENDING` and `XACK` |
| Dead-worker recovery | None built-in | Custom watchdog/lease/requeue | `XCLAIM`/`XAUTOCLAIM`, still needs recovery worker |
| Replay retained history | No | No natural event log | Yes, `XRANGE`/`XREAD` until trimmed |
| Multiple independent consumer groups | Must duplicate queues/messages | Must duplicate queues/logic | One Stream supports multiple groups |
| Track retries & message idle time | Custom-built | Custom-built | PEL and delivery metadata |
| Memory / operational complexity | Usually simplest | Requires extra lists/metadata | Feature-rich, more state to operate |

Lists are neither wrong nor obsolete. They fit **simple, bounded-scale** queues with clear custom recovery. Streams fit better when pending inspection, multiple groups, audit/replay, and claiming are needed.

Conversely, if requirements demand scheduled delayed jobs, multi-tier retry policies, priorities, geo-routing, concurrency caps, and multi-step workflows, **Streams alone are still not a complete job framework**. Consider a job library (platform-dependent) or a dedicated message broker; every choice still requires idempotency and failover testing.

## 13. Comprehensive decision matrix: Pub/Sub, Streams, and task queues

| Question | Pub/Sub | Streams | List-based task queue |
| --- | --- | --- | --- |
| Stored after publish? | **No** | **Yes**, until trimmed/deleted/expired/lost | Yes while unpopped or in processing |
| Offline consumer gets old messages? | **No** | Possible while entries exist with proper cursor/group | Ready jobs remain; processing jobs need recovery |
| Broadcast to multiple recipients? | Native for active subscribers | Multiple groups or independent cursors | Must duplicate jobs into separate queues |
| Multiple workers sharing one job pool? | Not queue semantics; all subscribers receive | Shared within a consumer group | Multiple workers calling pop/BLMOVE |
| Built-in ACK? | No | Yes: `XACK` per group | No; app-convention `LREM` |
| Historical IDs and range queries? | No | Yes, `XRANGE`/`XREVRANGE` | No at List level |
| Pending retry/claim support? | No | PEL/`XAUTOCLAIM` primitives | Custom processing/lease design |
| Can messages be lost on consumer crash? | Yes, with no replay | Recoverable per group while entry survives | Direct pop loses them; BLMOVE retains them |
| Can duplicate processing occur? | Callbacks/client logic can duplicate; Pub/Sub doesn't replay | Yes on redelivery/recovery/timeouts | Yes on requeue/retry |
| Good for droppable real-time signals? | **Ideal** | Usable if retention also needed | Usually unnecessary |
| Good for events needing catch-up? | No | **Suitable** | Must build a custom log |
| Good for tasks requiring ACK/retry? | No | **Suitable** | Only with reliable queue + recovery |

**Quick rule:** need it *right now* → Pub/Sub; need it *preserved for re-reading* → Streams; need *one worker to finish a job* → Queue, preferring Streams consumer groups for built-in pending/ack/reclaim primitives, or Lists when simple and custom recovery is acceptable.

## 14. At-most-once, at-least-once, and exactly-once

Three common delivery terms must be understood by **what scope** is guaranteed:

| Model | Meaning | Trade-off |
| --- | --- | --- |
| **At-most-once** | Message delivered at most once per contract; may never arrive. | Avoids automatic redelivery; risks losing messages. |
| **At-least-once** | Message can be redelivered so processing gets a chance to succeed; thus **duplicates possible**. | Requires deduplication / idempotency. |
| **Exactly-once effect** | A business action produces its effect once despite retries. | Requires transactions/idempotency where side effects happen; never comes free just from Redis. |

### Pub/Sub

Redis Pub/Sub has **at-most-once** message delivery semantics. Offline subscribers have no pending backlog to catch up on. If a publisher sees subscribers were targeted, **never infer subscribers committed SQL, sent emails, or updated UIs**.

### Streams

Streams persist entries and consumer groups track pending items, enabling you to **build an at-least-once pipeline** using `XREADGROUP`, `XPENDING`/`XAUTOCLAIM`, and `XACK`. However:

- Calling `XACK` before finishing the side effect can logically lose work.
- Finishing the side effect and crashing before `XACK` can re-run the work.
- Early trimming, TTL expiration, or non-durable Redis data loss can defeat recovery.
- Without running a recovery worker, pending entries sit stuck forever despite claim primitives existing.

### List queues

Direct `BRPOP` is **remove-on-delivery**, dropping jobs on worker crashes. `BLMOVE` into a processing list preserves jobs for retries, yet practical at-least-once still depends on watchdogs, leases, timeouts, and safe requeuing.

**Exactly-once cannot be inferred from "one atomic Redis command".** If a task sends an email or writes a database and the client times out before ACK, the external side effect may already have occurred. Implementers must decide whether repeating that effect is safe.

## 15. Idempotency: surviving duplicate deliveries

Suppose two workers sequentially receive the same `eventId = evt-002` due to a retry/reclaim:

```text
Worker A: reads evt-002
Worker A: writes SQL creating invoice 42
Worker A: crashes before XACK
Worker B: XAUTOCLAIM evt-002
Worker B: tries creating invoice 42 again   <-- danger
```

One approach uses a **stable `operationId`/`eventId`** and a **unique constraint** in the database owning the side effect:

```sql
-- Illustrative example; exact syntax varies by database:
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Within **one transaction of the target database**, the consumer:

1. Attempts to insert marker `(consumer_name, event_id)` guarded by the unique constraint.
2. If the committed marker already exists, treats the event as a duplicate and skips the side effect.
3. If absent, executes the side effect and inserts the marker **in the same transaction**.
4. Only after the database commit succeeds does it call `XACK` in Redis.

**Correctness depends on the marker and side effect sharing one transactional unit.** Writing a Redis marker and then calling HTTP separately risks crashing in between; calling HTTP first and writing a Redis marker second risks duplicate HTTP calls on retry. When no shared transaction exists, use an idempotency key supported by the downstream service, outbox/saga patterns, or business reconciliation.

### When one message has multiple processors

If one Stream serves both `group:email` and `group:analytics`, both groups must process `evt-002`. Never share a single `eventId` marker **across all groups** such that email completion tricks analytics into thinking it ran. Idempotency keys must encode the **effect/consumer scope**.

### Producers can write duplicates before consumers read

A producer calling `XADD` that times out might have added the entry without seeing the ID. Retrying `XADD ... *` inserts **two entries with different IDs** for one `eventId`. Put a business ID inside the payload and deduplicate across retries; **Stream IDs** are not idempotency keys across retries when `*` is used.

## 16. When you need both fan-out and independent task processing

One `order.paid` event must serve three goals:

1. UI updates order status immediately.
2. Email service sends confirmation even after recovering from an outage.
3. Analytics service updates metrics independently of email.

### Option A — Pub/Sub only

```text
PUBLISH orders:paid
    |--------> Websocket gateway
    |--------> Email service
    +--------> Analytics service
```

Works for the **Websocket gateway** if it can recover state by querying the database. **Insufficient** for email/analytics where dropping events is unacceptable.

### Option B — One Stream, multiple consumer groups

```text
XADD orders:events * type order.paid eventId evt-002 ...
    |
    +---- group:email --------> worker-email-1 / worker-email-2
    |
    +---- group:analytics ----> worker-stats-1 / worker-stats-2
    |
    +---- group:notifications -> worker-gateway-1
```

Each group has an independent cursor/PEL, so slow email processing never stalls analytics. Inside `group:email`, two email workers **split** entries rather than both emailing every customer like fan-out.

For the notification gateway, read durable events from the Stream and **explicitly Pub/Sub** real-time signals:

```text
Database commit -> Outbox/Event relay -> Stream orders:events
                                             |
                                  notification consumer
                                             |
                                         PUBLISH
                                             |
                                   online WebSocket nodes
```

Here Pub/Sub is the **fast alert layer** and Streams is the **event store**. A UI missing a push calls the API for fresh state; the email service catches up via the Stream.

### Hard problem: atomicity between SQL and XADD

If payment commits in SQL and the process crashes **before `XADD`**, sequential calls across two systems can lose the event. A standard approach is the **transactional outbox**: write the order state and outbox record in the same SQL transaction, then have a retryable relay push events to Redis Streams. Both relay and consumers must still handle duplicates.

Never assume Redis Streams solve distributed database transactions with a single `XADD`.

## 17. Processing order, partitioning, and dependent jobs

**Storage order in a Stream does not mean completion order across workers.** If `E1` goes to worker A and `E2` goes to worker B, B may finish `E2` before A finishes `E1`.

```text
Stream IDs:        E1 --------> E2 --------> E3
Delivery:          worker-A    worker-B    worker-C
Processing time:   800 ms      20 ms       100 ms
Completion:        E2, E3, E1
```

Similarly, a FIFO List queue governs **pop order**, not completion order when multiple workers run in parallel.

### When per-entity ordering is needed

For instance, each order must follow `CREATED → PAID → SHIPPED`:

- Partition by `orderId` so events for the same order reach the same ordered stream/shard/worker.
- Or maintain a per-order `version`/sequence and use conditional updates in the primary store.
- Limit parallelism within an entity while keeping parallelism high across different entities.
- On retries, prevent older messages from regressing newer state.

Never compare IDs from **different Stream keys** to infer a global business order. IDs define order within their own Stream, not a cross-shard total order.

### Pub/Sub and ordering

One publisher sending `PUBLISH E1` then `PUBLISH E2` sequentially over one connection may be observed in order by online subscribers; however, multiple publishers, multiple channels/shards, failovers, and async Java callbacks change business ordering. Whenever order is an invariant, carry an independent **sequence/version** and enforce it at processing time.

## 18. Backpressure, blocking, and load limits

A producer persistently faster than consumers creates a **backlog** when messages are stored.

| Mechanism | When consumer is slow | How to detect / regulate |
| --- | --- | --- |
| Pub/Sub | Output buffer grows, connections may drop or lose messages; no durable backlog to recover. | Monitor buffers, disconnects, dropped alerts, throughput; don't use as a mandatory queue. |
| Streams | Entries and pending counts grow without proper retention/backpressure. | `XLEN`, `XINFO GROUPS`, `XPENDING`, lag where supported, memory. |
| Direct List | Ready length grows; popped jobs leave ready queue. | `LLEN ready`, producer/consumer rates. |
| Reliable List | Both ready and processing must be watched. | `LLEN ready`, `LLEN processing`, job age, lease timeouts. |

### Blocking does not mean wait forever safely

```redis
BRPOP lab:queue:ready 5
BLMOVE lab:queue:ready lab:queue:processing RIGHT LEFT 5
XREADGROUP GROUP group:email worker-a COUNT 10 BLOCK 5000 STREAMS lab:stream:orders >
```

- `BRPOP`/`BLMOVE`: timeout is in **seconds** (Redis versions support fractional values per command rules).
- `XREADGROUP BLOCK`: timeout is in **milliseconds**.
- `0` in blocking commands may mean wait **indefinitely**; require explicit shutdown/connection-closing strategies.
- Java command timeouts **must not be shorter** than the server blocking timeout on normal paths, or clients throw spurious timeout errors.

Never busy-loop `XREADGROUP` without `BLOCK` when empty; add backoff or use blocking commands. Size `COUNT`/batches carefully, cap concurrency, and implement clean shutdowns so workers never die mid-processing without logging.

### Handling rapidly growing backlogs

1. Inspect producer rates, consumer throughput, and downstream side-effect latency.
2. Scale workers within downstream limits rather than blindly multiplying Redis connections.
3. Shrink payloads, batch work, or store large blobs in object storage by reference.
4. For Streams, adjust retention after measuring the slowest consumer; never blindly trim just to "fix" `XLEN`.
5. For task queues, apply admission control, rate limits, priorities/delays, and DLQs per requirements.

## 19. Durability, TTL, eviction, and Redis Cluster

### How durable is Redis data?

Pub/Sub messages **do not become stored data** just because AOF/RDB are enabled; when no subscriber exists, no messages remain to replay.

Streams and Lists are **Redis key data structures** persistable via RDB/AOF if configured. However:

- Primary write acknowledgment **does not prove** durability on all replicas/disks.
- Replication is typically asynchronous; failovers can drop un-replicated writes.
- AOF fsync policies and snapshot intervals govern RPO; verify recovery experimentally.
- `MAXLEN`, `XTRIM`, `XDEL`, `EXPIRE`, `DEL`, or eviction can still remove data.
- Under `maxmemory` eviction policies, queue/Stream keys may be evicted depending on policy; configure and monitor so critical business data is not unexpectedly evicted.

If zero data loss across any failure is required, specify concrete RPO/RTO, backup/restore, replay, and source-of-truth plans. **Never call Redis Streams "absolutely durable"** without verifying persistence configuration.

### Key TTL differs from per-entry/job retention

```redis
EXPIRE lab:stream:orders 86400
EXPIRE lab:queue:ready 86400
```

Both commands expire **the entire key**, not individual oldest events or jobs. If keeping a log for 30 days while deleting individual processed entries once all groups finish, implement targeted retention/deletion policies. List queues must also clean processing/DLQ keys without wiping unfinished jobs.

### Redis Cluster

- **Standard Pub/Sub:** follows Cluster Pub/Sub propagation, distinct from Redis key hash slots. **Sharded Pub/Sub** uses shard channels and slots on Redis 7+.
- **Streams:** each Stream **key** belongs to one hash slot. Adding nodes does not automatically split one hot Stream key across nodes; shard keys by tenant/order/topic when needed.
- **Reliable Lists:** `BLMOVE source destination` requires keys compatible with the same hash slot in Redis Cluster.
- **Multi-Stream commands:** `XREAD`/`XREADGROUP` across multiple Stream keys are subject to Cluster multi-key slot constraints; keeping each call scoped to one Stream/shard is usually simplest.
- **ACLs:** restrict channel publish/subscribe permissions, `XADD`/`XREADGROUP`/`XACK` commands, and key patterns per role; avoid broad wildcards for sensitive tenants.

Every Java instance must use a **cluster-aware** Redis client that routes slots, handles `MOVED`/`ASK`, and reconnects cleanly. When nodes running consumer groups or processing lists fail over, ensure resume, retry, and duplicate-control paths are tested.

## 20. Java Jedis: real-time subscriber and publisher

The following example is strictly for **droppable real-time notifications**, using Jedis and a test Redis instance.

### Subscriber.java

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public class LiveSubscriber {
    public static void main(String[] args) {
        // Dedicated connection: subscribe blocks while listening.
        try (Jedis subscriberConnection = new Jedis("localhost", 6379)) {
            JedisPubSub listener = new JedisPubSub() {
                @Override
                public void onMessage(String channel, String message) {
                    System.out.println("Received " + channel + " : " + message);
                    // Do not assume this callback is a durable job receipt.
                }
            };
            subscriberConnection.subscribe(listener, "lab:events:live");
        }
    }
}
```

### Publisher.java

```java
import redis.clients.jedis.Jedis;

public class LivePublisher {
    public static void main(String[] args) {
        try (Jedis publisherConnection = new Jedis("localhost", 6379)) {
            long subscriberCount = publisherConnection.publish(
                    "lab:events:live",
                    "{\"type\":\"lesson.started\",\"lessonId\":\"42\"}"
            );
            System.out.println("Subscribers seen by Redis: " + subscriberCount);
        }
    }
}
```

**How to test:** launch `LiveSubscriber` first, keep it connected, then run `LivePublisher` in another process. Stop the subscriber and publish a message; when the subscriber reconnects, it will not receive the missed message.

**Notes for production:**

- Subscribers need dedicated connections or library-managed listener setups; never share a blocked socket with ad-hoc GET/SET requests.
- Handle callback errors, reconnects, shutdown unsubscribes, and subscription monitoring.
- A publisher succeeding on `publish` **does not confirm** Java listeners finished business logic.
- To reload state after reconnect, subscribers must query another data source.
- Configure TLS, ACLs, timeouts, connections, and lifecycles per production infrastructure.

## 21. Java Lettuce: worker with consumer group and ACK

This example uses Lettuce to read recoverable events via a **Redis Stream consumer group**. Provision the group **once** on test Redis:

```redis
XGROUP CREATE lab:stream:orders group:email 0 MKSTREAM
XADD lab:stream:orders * type order.paid orderId 42 eventId evt-002
```

If the group already exists from an earlier exercise, pick a new group name or inspect current state; never wipe Streams holding others' data. `MKSTREAM` does not make `XREADGROUP` auto-create missing consumer groups.

### StreamEmailWorker.java

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class StreamEmailWorker {
    public static void main(String[] args) {
        final String streamKey = "lab:stream:orders";
        final String group = "group:email";
        final String consumerName = "worker-a";

        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            // This reads NEW deliveries for the group (CLI offset '>').
            List<StreamMessage<String, String>> messages = redis.xreadgroup(
                    Consumer.from(group, consumerName),
                    XReadArgs.Builder.count(10).block(2000),
                    XReadArgs.StreamOffset.lastConsumed(streamKey)
            );

            if (messages == null || messages.isEmpty()) {
                System.out.println("No new entries in this polling window");
                return;
            }

            for (StreamMessage<String, String> msg : messages) {
                System.out.println("Event " + msg.getId() + " " + msg.getBody());

                // Production: validate, deduplicate by eventId,
                // and commit the business side effect BEFORE XACK.
                boolean processedSuccessfully = processEvent(msg);
                if (processedSuccessfully) {
                    redis.xack(streamKey, group, msg.getId());
                }
                // Otherwise leave pending; a recovery worker can claim it.
            }
        } finally {
            client.shutdown();
        }
    }

    private static boolean processEvent(
            StreamMessage<String, String> message) {
        // Demonstration only; no external email is actually sent.
        return message.getBody().containsKey("eventId");
    }
}
```

This Java snippet **illustrates delivery and ACK mechanics**, not a complete email-sending service. `processEvent` only checks for `eventId`, so real systems must replace it with validation, idempotency, side-effect persistence, and logging. If it throws, do not ACK; handle retries/claims in a recovery worker with time and attempt caps.

In Lettuce, `XReadArgs.StreamOffset.lastConsumed(streamKey)` corresponds to `>` in `XREADGROUP`. Reading **a consumer's own pending entries** uses a different offset mode and is not achieved by calling `>` again. Recovery workers can use `XPENDING`/`XAUTOCLAIM` per your Redis/Lettuce version.

**Blocking timeout:** `block(2000)` waits up to 2,000 ms on the server; configure Java command timeouts longer than the block duration so normal waits don't trigger client timeouts. Keep blocking connections out of pools serving low-latency requests unless workloads are isolated.

## 22. Payload modeling, versioning, and key design

Never emit an event consisting merely of `"OK"` and expect consumers to guess which order it belongs to. Real messages typically carry:

```json
{
  "eventId": "evt-002",
  "type": "order.paid",
  "schemaVersion": 1,
  "tenantId": "tenant-42",
  "aggregateId": "order-42",
  "occurredAt": "2026-11-29T01:00:00Z",
  "correlationId": "req-a1",
  "payload": {
    "orderId": "42",
    "currency": "VND",
    "total": 125000
  }
}
```

### Field roles

| Field | Purpose |
| --- | --- |
| `eventId` | Deduplication/reconciliation, preserved across producer retries. |
| `type` | Handler routing, distinguishing `order.created` from `order.paid`. |
| `schemaVersion` | Lets readers parse and migrate payload versions. |
| `tenantId` | Data partitioning and authorization checks. |
| `aggregateId` | Per-entity ordering, partitioning, tracing. |
| `occurredAt` | Business timestamp; differs from when Redis received the event. |
| `correlationId` | Traces a workflow across multiple services. |
| `payload` | Minimal data needed by consumers, or references to object storage. |

In Pub/Sub, encode events as JSON strings; in Streams, use flat field/value pairs or a `payload` field holding JSON per agreed schema; in List task queues, commonly store **job IDs** and fetch metadata from a separate key/database for safe ACKs and retries.

**Never store secrets, tokens, full payment credentials, or excessive personal data in events** merely because Redis has ACLs. Recipients, logs, DLQs, retention, backups, and operations teams must all comply with data-protection policies.

### Key naming suggestions

```text
course:live:events                  # Real-time Pub/Sub channel
orders:{tenant42}:events            # Stream per tenant/shard
jobs:{video}:ready                  # List ready queue
jobs:{video}:processing:worker-a    # Processing list
jobs:{video}:dead-letter            # Error queue/list
```

These patterns are examples, not mandatory schemas. Hash tags in keys are helpful only when multi-key commands must share a slot; never put the entire system under one shared tag causing a hot slot.

## 23. Monitoring and diagnosing messaging systems

### Useful inspection commands

```redis
PUBSUB CHANNELS
PUBSUB NUMSUB lab:events:live
XLEN lab:stream:orders
XINFO STREAM lab:stream:orders
XINFO GROUPS lab:stream:orders
XPENDING lab:stream:orders group:email
LLEN lab:queue:ready
LLEN lab:queue:processing
INFO memory
INFO commandstats
```

| Metric | What you want to know | Interpretation trap |
| --- | --- | --- |
| Subscriber count | How many connections are subscribed? | Not users who processed messages; node-local in Cluster. |
| Pub/Sub disconnects | Was the real-time link lost? | Reconnecting subscribers receive no missed backfill. |
| Stream `XLEN` | How many entries remain stored? | Not total events ever emitted or un-ACKed count. |
| Group lag / last-delivered | How far behind is the group? | Differs from pending; depends on Redis version / group creation. |
| `XPENDING` and oldest pending age | Did workers read without ACKing? | Does not prove workers are making progress. |
| Ready queue length | How many unpopped jobs remain? | Excludes jobs sitting in processing lists. |
| Processing length & lease age | How many jobs are running / awaiting recovery? | Needs app metadata to spot dead workers. |
| Retry / DLQ count | How many jobs fail repeatedly or are quarantined? | Never retry endlessly automatically. |
| p95/p99 processing time | How long do workers take? | Distinct from message delivery latency. |
| Redis memory / evictions | Risk of OOM or lost data? | Inspect maxmemory and persistence configs. |

### Warning signs to alert on

**Pub/Sub:** subscribers reconnecting constantly, growing output buffers, stale UIs from missed messages; fix by supporting source refreshes and rate-limiting publishes.

**Streams:** rising pending counts, aging idle entries, groups not ACKing, Stream length exceeding budget; inspect handlers, reclaiming, retention, and poison messages.

**List queues:** ready not draining or processing growing endlessly; inspect workers, watchdogs, timeouts, and jobIds. Never equate `LLEN ready = 0` with "no work left" while processing holds thousands of jobs.

**System-wide:** timeouts, failovers, `CROSSSLOT`, ACLs, memory fragmentation, AOF/durability health, and downstream latency. `MONITOR` can assist lab debugging, yet avoid running it long-term in production due to overhead and data exposure risks.

## 24. Scenario-based practice labs

### Lab A — Comparing Pub/Sub and Stream when consumers go offline

1. Start a subscriber `SUBSCRIBE lab:practice:news`, then publish `"event-1"`.
2. Close the subscriber, publish `"event-2"`, then re-subscribe.
3. Note whether the subscriber receives `event-2`.
4. Create a Stream with `XADD lab:practice:news:stream * type event id 1` and add a second entry.
5. Run `XRANGE lab:practice:news:stream - +` to read both entries back.

**Answer:** Pub/Sub does not replay `event-2` for offline subscribers; Stream retains entries so clients can re-read them.

### Lab B — Two groups and two workers

On test Redis, create a Stream and two independent groups:

```redis
XGROUP CREATE lab:practice:orders group:email 0 MKSTREAM
XGROUP CREATE lab:practice:orders group:analytics 0
XADD lab:practice:orders * type order.paid orderId 42 eventId evt-101
```

1. `XREADGROUP GROUP group:email worker-a COUNT 10 STREAMS lab:practice:orders >`.
2. `XREADGROUP GROUP group:analytics worker-x COUNT 10 STREAMS lab:practice:orders >`.
3. Verify both groups can receive the same `evt-101`.
4. Within `group:email`, try reading `>` with `worker-b` and explain why the entry already handed to `worker-a` is not newly delivered to `worker-b`.
5. ACK only in `group:email`, inspect `XPENDING` on both groups, and explain the difference.

**Answer:** email and analytics groups maintain independent cursors/PELs; ACKing in one group **does not** ACK the other.

### Lab C — Worker crash, pending entries, and claiming

1. Create a test Stream and group as in Lab B.
2. Read one entry with `worker-a` **without calling XACK**.
3. Verify `XPENDING` shows the entry pending.
4. Wait past a test idle threshold (e.g., 1,000 ms) and run `XAUTOCLAIM key group worker-b 1000 0-0 COUNT 10`.
5. Verify new ownership and call `XACK` after successful processing.

**Discussion:** if `worker-a` already made a successful HTTP call before crashing, what must `worker-b` do to avoid triggering the side effect twice? Why shouldn't `min-idle-time` be set far shorter than normal processing duration?

### Lab D — From simple queue to reliable List queue

```redis
LPUSH lab:practice:queue:ready job-1
LPUSH lab:practice:queue:ready job-2
BLMOVE lab:practice:queue:ready lab:practice:queue:processing RIGHT LEFT 5
LLEN lab:practice:queue:ready
LLEN lab:practice:queue:processing
```

1. Observe the job moving **atomically** from ready to processing.
2. Simulate a worker crash before `LREM`.
3. Design a watchdog locating expired leases and requeuing safely.
4. Explain why `LREM processing 1 job-1` is unsafe if duplicate payloads exist and why `jobId` must be unique.
5. Compare how much custom work you built against Streams' `XPENDING`/`XAUTOCLAIM`.

### Lab E — Choosing technology by requirement

Pick **one starting solution** and note when an upgrade would be needed:

| Scenario | Recommended decision |
| --- | --- |
| Show "instructor is live" banner on open tabs | Pub/Sub or Sharded Pub/Sub; provide API to read current state on reconnect. |
| Send post-payment email requiring retry after outage | Streams consumer group or dedicated queue, with idempotency. |
| 10 workers transcoding videos; only one runs each job | Task queue via Streams group or reliable List, with retries/leases/DLQ. |
| Three independent services all need every order event | One Stream with three consumer groups, or equivalent broker. |
| 1-year legal compliance audit | Durable/immutable event store; Streams only as part of a pipeline if retention/durability fit. |
| Push live view counts; droppable, with read-back API | Pub/Sub as signal; authoritative counts stored in Redis/DB. |

### Lab F — Designing an end-to-end system

Design "order paid → record → send email → update dashboard":

- Identify the **source of truth** for orders and have producers use an outbox when needed.
- Choose Stream keys, consumer groups, worker names, and event schema.
- Specify when `XACK` is called, plus idempotency, retry, and DLQ strategies.
- Design the Pub/Sub channel notifying UI refreshes and how UIs resync if a signal is missed.
- Set retention limits based on the **slowest consumer**, plus Redis persistence and backups.
- Plan metrics/alerts for lag, pending counts, handler errors, reconnects, and premature trimming.

## 25. Self-assessment questions

1. How does Pub/Sub differ from Streams when a consumer disconnects for 10 minutes?
2. Why doesn't `PUBLISH` returning > 0 prove an email was sent?
3. Is a message delivered to three Pub/Sub subscribers equivalent to one job consumed by three workers on a queue?
4. Do `XREAD` and `XREADGROUP` share the same pending/ACK mechanism?
5. What does `>` mean in `XREADGROUP`? Why doesn't it automatically return pending jobs from a dead worker?
6. Does `XACK` delete an entry from the Stream?
7. Why are `XPENDING` and `XAUTOCLAIM` needed in multi-worker consumer groups?
8. On a Stream with two groups, does ACKing in group A affect pending state in group B?
9. What happens if `XTRIM` deletes payloads while a group still holds pending entries?
10. Why isn't `LPUSH` + `BRPOP` safe enough for jobs that must run reliably?
11. Which step does `BLMOVE` protect, and which retry/lease steps must the app still implement?
12. Why is a unique `jobId` critical when using `LREM` as a List-queue ACK?
13. Does at-least-once permit duplicate processing? What conditions are required for an exactly-once effect where side effects happen?
14. If a producer times out after `XADD`, what is the risk of retrying with ID `*`?
15. When workers process in parallel, does `XADD` order guarantee completion order?
16. When should Sharded Pub/Sub replace global Pub/Sub in Redis Cluster?
17. Is a TTL on a Stream key equivalent to a per-entry TTL?
18. Why doesn't enabling Redis AOF turn Pub/Sub into a durable queue?
19. When backlogs grow, what should you measure before adding workers or trimming Streams?
20. When should you choose a dedicated queue framework/broker instead of relying solely on Redis Lists/Streams?

## 26. Summary

**Redis Pub/Sub** serves live notifications for connected subscribers. It is simple and offers native fan-out, yet is **at-most-once**, stores no messages, has no ACKs, and provides no replay for offline subscribers.

**Redis Streams** persist events as ID-indexed entries, allow re-reading surviving history, and offer **consumer groups** to distribute work. `XREADGROUP` tracks pending entries, `XACK` confirms completion, and `XPENDING`/`XAUTOCLAIM` support monitoring and recovery. Multiple groups can process the same event stream independently. This provides a foundation for **at-least-once**, without automatically granting exactly-once, absolute durability, or infinite retention.

**Redis List task queues** are compact and straightforward for competing consumers. Direct `BRPOP` can lose jobs when workers crash; `BLMOVE` into a processing list retains jobs for recovery, though leases, retries, ACKs, dead-lettering, and observability must be built manually. For complex queuing demands, consider Streams groups or a dedicated queue/broker system.

In Java applications, choose based on **fan-out vs. work sharing, replay needs, ACK/retry contracts, durability, ordering, scale, and operational cost**. For any critical side effects, add **idempotency**, handle ambiguous timeout outcomes, plan retention, and verify recovery paths. **A message reaching Redis does not mean business processing succeeded.**

### References

- Redis Docs — [Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): at-most-once delivery, subscriptions, subscriber limits.
- Redis Docs — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): IDs, consumer groups, pending, claiming, retention.
- Redis Docs — [BLMOVE](https://redis.io/docs/latest/commands/blmove/): reliable List queue command, arguments, and timeouts.
- Redis Docs — [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/), [XACK](https://redis.io/docs/latest/commands/xack/), [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).
- Redis Docs — [Redis streaming with Lettuce](https://redis.io/docs/latest/develop/use-cases/streaming/java-lettuce/): consumer group, ACK, recovery, and Java examples.
- Redis Docs — [Sharded Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): shard channels in Redis Cluster.
