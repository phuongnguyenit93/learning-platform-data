# XACK and the Pending Entries List in Redis Streams

Redis Streams let applications record events ordered by **entry ID**, distribute work across multiple consumers, and track processing via **consumer groups**. When a consumer reads messages with **XREADGROUP**, Redis marks those messages as **delivered but unacknowledged**. Only when the application calls **XACK** is a message's pending state cleared in that group.

This mechanism is critical for payment systems, order processing, email delivery, image processing, index updates, and multi-worker Java applications. A worker can crash after receiving a message; a database transaction can commit while the response is lost; or a message can be trimmed before a consumer ACKs. This lesson belongs to the **Streams** chapter of the Redis module and focuses on **XACK**, the **Pending Entries List (PEL)**, **XPENDING**, **XCLAIM/XAUTOCLAIM**, and building resilient processing pipelines.

## 1. Distinguishing Stream, Consumer Group, and PEL

| Component | Purpose | What Not to Confuse |
| --- | --- | --- |
| **Stream entry** | Stores a record with ID and field–value pairs | Being in the Stream does not mean processed |
| **Consumer group** | Coordinates reading across consumers in the same group | Each group tracks delivery and ACKs independently |
| **Pending Entries List (PEL)** | Tracks entries delivered to a group but not yet `XACK`ed | The PEL is not an independent copy of the payload |
| **XREADGROUP** | Reads and delivers entries to a consumer | A successful read is not completed business work |
| **XACK** | Removes an ID from the group's PEL | Does not automatically delete the entry from the Stream |
| **XPENDING** | Inspects summary or detailed PEL entries | Does not reclaim or reprocess messages |
| **XCLAIM/XAUTOCLAIM** | Transfers pending ownership to another consumer | Does not automatically ACK or guarantee exactly-once |
| **XDEL/XTRIM** | Deletes entries or trims the Stream | Does not replace business acknowledgement rules |

~~~mermaid
flowchart TD
    A["Producer XADD"] --> B["Entry in Stream"]
    B --> C["XREADGROUP: deliver to consumer"]
    C --> D["Group PEL"]
    D --> E{"Business processing succeeded?"}
    E -->|Yes| F["XACK: remove PEL reference"]
    F --> G["Payload may remain in Stream"]
    E -->|Error or worker crash| H["Entry stays pending"]
    H --> I["Observe with XPENDING"]
    I --> J["XCLAIM / XAUTOCLAIM"]
    J --> K["Consumer reprocesses"]
    K --> E
~~~

Core message: **at-least-once** requires a full reclaim and retry workflow; Redis does not automatically guarantee an external side effect happens only once.

## 2. Creating a Stream and Consumer Group

All examples use a local or staging Redis instance with the prefix **lab:streams:**. Never run on production data.

### 2.1. Producer Writes Events

~~~bash
redis-cli DEL lab:streams:orders

redis-cli XADD lab:streams:orders '*' \
  orderId O-1001 event OrderCreated amount 120000

redis-cli XADD lab:streams:orders '*' \
  orderId O-1002 event OrderCreated amount 85000

redis-cli XRANGE lab:streams:orders - +
~~~

Redis returns IDs similar to **1760000000000-0**. Actual IDs depend on the server; placeholders like **ID_A** in explanations must be replaced with actual IDs when running commands.

**XADD** appends records without issuing processing acknowledgements. A Stream can hold thousands of entries before any group reads them.

### 2.2. Creating a Group Reading from the Beginning

~~~bash
redis-cli XGROUP CREATE lab:streams:orders billing 0
# "OK"
~~~

A group starting at **0** can read entries that already existed before group creation. Conversely:

~~~redis
XGROUP CREATE lab:streams:orders notifications $
~~~

the **`$`** marker starts the group at the current newest ID; when reading new items with **`>`**, it normally receives only events added via `XADD` after group creation. Never use **`$`** if you intend to consume existing historical backlog.

For a Stream that does not exist yet, you can initialize both the group and an empty Stream with:

~~~redis
XGROUP CREATE lab:streams:new-group workers 0 MKSTREAM
~~~

Recreating an existing group returns **BUSYGROUP**; never destroy a group just to retry creation, as that wipes the group's read progress and PEL state.

### 2.3. Each Group Keeps Independent State

~~~text
Stream: lab:streams:orders
  billing       -> worker-B1, worker-B2
  notifications -> worker-N1
  analytics     -> worker-A1
~~~

The same entry can be processed inside each group. **An XACK in `billing` does not ACK for `analytics` or `notifications`**.

## 3. When Does XREADGROUP Make an Entry Pending?

Common syntax:

~~~redis
XREADGROUP GROUP group consumer
  [COUNT count] [BLOCK milliseconds]
  STREAMS key >
~~~

Example:

~~~bash
redis-cli XREADGROUP GROUP billing worker-1 \
  COUNT 2 STREAMS lab:streams:orders '>'
~~~

In a consumer group, **`>`** requests entries **not yet delivered to the group** in the new-delivery stream. Redis delivers eligible entries and records their references in the PEL.

A pending item carries information such as:

- Assigned **Entry ID**.
- Current owning **Consumer name**.
- **Idle time** based on delivery, re-read, or claim state.
- **Delivery count** tracking deliveries per Redis semantics.

Reading new entries **does not wait for older ACKs to finish**. Consequently, a consumer can build up many pending items if processing stalls or skips `XACK`.

### 3.1. No New Entries Does Not Mean No Work Remains

~~~bash
redis-cli XREADGROUP GROUP billing worker-1 \
  COUNT 10 STREAMS lab:streams:orders '>'
~~~

If all entries were already delivered but not ACKed, this call returns nil even when the **PEL is huge**. Combine **XPENDING** with new-entry reads; never treat an empty reply as proof workers have finished everything.

### 3.2. Re-Reading a Consumer's Own Pending Items

~~~bash
redis-cli XREADGROUP GROUP billing worker-1 \
  COUNT 10 STREAMS lab:streams:orders 0
~~~

Within a consumer group, passing an ID such as **`0`** instead of **`>`** re-reads pending history belonging to the **specified consumer**. It **does not automatically claim pending entries from other consumers**.

If `worker-1` died with entries assigned to `worker-1`, `worker-2` must **claim** them rather than simply calling `XREADGROUP` with its own new consumer name and ID `0`.

### 3.3. NOACK Changes Guarantees

`XREADGROUP` offers a **NOACK** option to read without tracking acknowledgements normally. If your goal is recovering work when a worker crashes, **do not enable NOACK**, as there will be no PEL entries for normal `XACK`/recovery flows.

## 4. The Pending Entries List Is Not a Second Data Queue

Suppose:

~~~text
Stream:
  E1 = order O-1001
  E2 = order O-1002
  E3 = order O-1003

Group billing PEL:
  E1 -> worker-1
  E2 -> worker-1
  E3 -> worker-2
~~~

If `worker-1` ACKs `E1`:

~~~text
Group billing PEL after ACK:
  E2 -> worker-1
  E3 -> worker-2
~~~

**E1 can still remain in the Stream**, because ACK only removes the pending reference.

| Entry State | In Stream? | In PEL? |
| --- | --- | --- |
| Written, not yet delivered to group | Yes | No |
| Delivered, not yet ACKed | Yes | Yes |
| Delivered and ACKed | Possibly still present | No |
| Removed by `XDEL`/`XTRIM` before ACK | No payload left | PEL reference may still exist depending on version/policy |
| Entire Stream key deleted | No | Group state is also gone |

**XLEN** measures entries remaining in the Stream, not in-flight work. **XPENDING** measures un-ACKed deliveries, not undelivered backlog. **The PEL does not hold an independent copy of payloads for recovery.**

## 5. XACK: Syntax, Reply, and Acknowledgement Scope

~~~redis
XACK key group id [id ...]
~~~

Actual IDs are obtained from `XREADGROUP` results. Syntax example (IDs below are illustrative only):

~~~bash
redis-cli XACK lab:streams:orders billing 1760000000000-0
# (integer) 1 if the ID was pending in billing

redis-cli XACK lab:streams:orders billing 1760000000000-0
# (integer) 0 if that ID is no longer in billing's PEL
~~~

Multiple IDs can be acknowledged at once:

~~~redis
XACK lab:streams:orders billing 1760000000000-0 1760000000001-0
~~~

**The return value is the number of references actually removed from the PEL**, not the total number of IDs passed in the command.

### 5.1. XACK Is Not XDEL

~~~bash
redis-cli XPENDING lab:streams:orders billing
redis-cli XRANGE lab:streams:orders - +
~~~

After `XACK`, the ID disappears from `XPENDING` yet the entry still appears in `XRANGE`. **Retention** and **ACK** are separate decisions: business acknowledgement may happen immediately, while Stream data stays around for auditing or other groups.

### 5.2. XACK Does Not Verify Whether the Worker Really Finished

`XACK` syntax **takes no consumer name**, and Redis does not verify whether a database or external API committed. Any component with access to the group can call `XACK` for an ID currently pending under another consumer.

Therefore the application must control who is allowed to ACK and call `XACK` **only after business processing succeeds**. If a worker calls `XACK` early and crashes mid-flight, the system cannot automatically recover that job via the PEL.

### 5.3. Retrying XACK and Idempotency

If `XACK` succeeded but the client timed out, a retry typically returns `0` because the ID is no longer pending. That does not trigger a second business ACK, though it also does not prove why the earlier reply was lost.

**XACK is idempotent with respect to clearing pending state**, which does not mean side effects in a database or payment service ran exactly once.

## 6. XPENDING: Viewing a PEL Summary

~~~redis
XPENDING key group
~~~

Example:

~~~bash
redis-cli XPENDING lab:streams:orders billing
~~~

The summary includes:

1. **Pending entry count** for the group.
2. **Smallest pending ID**.
3. **Largest pending ID**.
4. Pending counts broken down per consumer.

Illustrative output:

~~~text
pending total: 3
min ID: 1760000000000-0
max ID: 1760000000002-0
worker-1: 2
worker-2: 1
~~~

When the PEL is empty, min/max ID fields may be null or formatted differently depending on RESP protocol and client. Do not hardcode parsing every reply into a rigid numeric structure.

### 6.1. Detailed XPENDING

~~~redis
XPENDING key group start end count [consumer]
~~~

Examples:

~~~bash
redis-cli XPENDING lab:streams:orders billing - + 10
redis-cli XPENDING lab:streams:orders billing - + 10 worker-1
~~~

Each detailed entry typically includes:

| Field | Interpretation |
| --- | --- |
| **ID** | Delivered entry |
| **Consumer** | Owner in the group |
| **Idle time** | Milliseconds since the last delivery/re-read/claim tracked by Redis |
| **Delivery count** | Delivery count per Redis semantics |

Symbols **`-`** and **`+`** denote the two ends of the ID range. **`COUNT 10`** limits only how many rows are returned, not the total pending count.

For very large PELs, iterate incrementally by ID rather than loading everything into a massive Java collection.

### 6.2. Filtering Long-Idle Entries

~~~bash
redis-cli XPENDING lab:streams:orders billing \
  IDLE 60000 - + 10
~~~

On Redis versions supporting the `IDLE` clause, this finds pending items idle for at least **60,000 ms**.

**A long idle time does not prove a worker is dead.** A report-generation job may legitimately run for several minutes; if claimed prematurely, two workers may execute duplicate side effects.

## 7. XINFO: Group and Consumer State

~~~bash
redis-cli XINFO GROUPS lab:streams:orders
redis-cli XINFO CONSUMERS lab:streams:orders billing
redis-cli XINFO STREAM lab:streams:orders
~~~

Useful fields:

| Command | Information |
| --- | --- |
| **XINFO GROUPS** | Group name, consumer count, pending count, `last-delivered-id` |
| **XINFO GROUPS** | `lag`/`entries-read` if supported by version and state |
| **XINFO CONSUMERS** | Consumer name, pending count, `idle`/`inactive` status depending on version |
| **XINFO STREAM** | Length, first/last entry, group count |

**Group lag** generally reflects undelivered entries on the new-read path, **not un-ACKed entries**. A group can have lag 0 while still holding thousands of pending entries.

Semantics of `idle`/`inactive` in `XINFO CONSUMERS` can vary across Redis versions; never decide to delete a consumer based solely on an unverified metric value.

## 8. XCLAIM: Reassigning Pending Entries

When an old worker crashes, another consumer can claim entries idle long enough:

~~~redis
XCLAIM key group new-consumer min-idle-time id [id ...]
~~~

Example using an actual system ID:

~~~bash
redis-cli XCLAIM lab:streams:orders billing recovery-1 \
  60000 1760000000000-0
~~~

If the ID is pending and meets the idle threshold, Redis transfers ownership to **recovery-1** and returns the entry data for processing.

- **min-idle-time** is in **milliseconds**.
- A successful claim **does not auto-ACK**; the entry stays in the PEL until `XACK`ed.
- **Delivery count/idle** can update per claim behavior and options.
- If the payload was deleted or trimmed, do not expect `XCLAIM` to restore its content.

### 8.1. Risk of Claiming While a Worker Is Alive

~~~text
Worker A is processing E1 for 90 seconds
Recovery sets min-idle-time = 30 seconds
After 30 seconds, Worker B claims E1
A and B both call external API for E1
~~~

Redis tracks delivery state only; **it does not lock external databases or APIs** when ownership changes. Choose idle thresholds based on valid execution durations, use heartbeats/leases when needed, and always build idempotent handlers.

## 9. XAUTOCLAIM: Scanning Pending Items and Reclaiming in Batches

Starting in **Redis 6.2**, `XAUTOCLAIM` automatically scans the PEL and claims entries meeting the idle threshold:

~~~redis
XAUTOCLAIM key group consumer min-idle-time start
  [COUNT count] [JUSTID]
~~~

Example:

~~~bash
redis-cli XAUTOCLAIM lab:streams:orders billing recovery-1 \
  60000 0-0 COUNT 10
~~~

The reply provides a **cursor to continue scanning** and the claimed entries. On Redis 7.0+, it can also include **IDs whose payloads were deleted and whose PEL references were cleaned**.

Do not hardcode parsing for exactly two or three elements across every version/client; check the format of your target server.

### 9.1. Recovery Worker Workflow

~~~text
cursor = "0-0"

loop:
    response = XAUTOCLAIM stream group recovery minIdle cursor COUNT 20
    cursor = response.nextCursor

    for each claimed entry:
        if idempotent business processing succeeds:
            XACK stream group entryId
        if failed:
            do not XACK, log error and apply retry policy

    if cursor == "0-0":
        end this scan pass
~~~

Returning cursor **`0-0`** means **one scan pass** finished, not that the PEL is empty or all pending items were ACKed. Entries not yet idle enough remain and may qualify on a later pass.

### 9.2. COUNT and JUSTID

**COUNT** guides scan/return batch size rather than guaranteeing exactly `COUNT` entries will be claimed. **JUSTID** returns IDs instead of full payloads and affects delivery-count updates per Redis semantics.

When recovery needs to process an entry's field–value pairs right away, fetch full payloads; a bare ID is rarely enough business context.

### 9.3. Never Loop Infinitely with `min-idle-time = 0`

Repeatedly claiming entries that were just claimed creates a hot loop wasting CPU/traffic and causing duplicate processing. Use a safe idle threshold, retry backoff, bounded concurrency, and observability metrics.

## 10. ACK Order and Business Side Effects

Two opposite mistakes:

**ACKing too early:**

~~~text
T0: XREADGROUP delivers E1
T1: XACK E1
T2: Worker crashes before writing database
T3: E1 is gone from PEL; recovery will not pick it up automatically
~~~

**ACKing late without idempotency:**

~~~text
T0: XREADGROUP delivers E2
T1: Worker writes database and commits
T2: Worker times out before XACK
T3: Recovery claims E2
T4: New worker writes database a second time
~~~

The generally safer sequence is:

1. Read `E2`.
2. Identify the **event ID** and business ID.
3. Execute idempotent processing in the database or external service.
4. Commit or verify the side effect is durable.
5. Call `XACK`.
6. If the reply is lost, reconcile by event ID and re-ACK when safe.

This accepts the possibility of **entry redelivery** while preventing or mitigating duplicate side effects at the idempotency layer.

## 11. Database Idempotency

One way to track processed items:

~~~sql
CREATE TABLE processed_event (
    stream_name    VARCHAR(120) NOT NULL,
    group_name     VARCHAR(80) NOT NULL,
    entry_id       VARCHAR(120) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (stream_name, group_name, entry_id)
);
~~~

An appropriate database transaction:

~~~text
BEGIN
  INSERT processed_event(stream, group, id)
  If key conflict:
      determine event was already processed previously
  If new:
      update business data
COMMIT

XACK stream group id
~~~

The unique constraint and business mutation should share the **same database transaction**. If commit succeeds and `XACK` fails, reprocessing skips applying the side effect again. **An entry ID is unique only within its Stream**, so include the stream name or use a business event ID guaranteeing appropriate uniqueness.

For payment APIs, emails, or external services, this database transaction **does not automatically span external systems**. You may need provider-supported idempotency keys, a transactional outbox, sagas, or state reconciliation.

**End-to-end exactly-once** cannot be achieved using `XACK` and consumer groups alone.

## 12. XDEL, XTRIM, and Retention While Pending Items Exist

**XACK** only modifies the PEL; **XDEL** and **XTRIM** mutate Stream data:

~~~redis
XDEL key id [id ...]
XTRIM key MAXLEN [~|=] threshold
XTRIM key MINID [~|=] minid
~~~

Example:

~~~bash
redis-cli XLEN lab:streams:orders
redis-cli XTRIM lab:streams:orders MAXLEN '~' 1000
~~~

The **`~`** modifier permits approximate trimming to reduce cost. Keeping the **1,000 newest entries** does not guarantee older entries were ACKed by all groups.

### 12.1. Deleting the Payload of an Un-ACKed Entry

~~~text
E3 delivered to worker-1
E3 is pending
XTRIM or XDEL removes E3's payload from Stream
PEL may still reference E3
Recovery worker has no valid payload left to process
~~~

Some Redis versions clean orphan references during reads or claims; newer versions provide options governing consumer-group references on delete/trim. However, **the PEL must never be treated as a backup of Stream data**, and you should never trim solely based on one group's lag.

### 12.2. Multiple Groups Require Coordinated Retention

~~~text
billing:       processed up to E100
notifications: still pending E70
analytics:     has not read up to E85
~~~

Trimming all IDs below `E100` based on `billing` causes `notifications` and `analytics` to lose events.

Set **retention long enough in time/count**, monitor pending/lag across every group, establish DLQ/rebuild procedures, and define policies for retired or inactive groups.

**TTL on a Stream key deletes the entire Stream**, rather than expiring individual entries.

## 13. Consumer Management and Ownership

Consumer names distinguish workers:

~~~text
billing / pod-A
billing / pod-B
billing / pod-C
~~~

When a pod disconnects, Redis **does not automatically drop that consumer's pending entries**. Recovery must claim or process them per policy.

### 13.1. DELCONSUMER Can Lose Pending Tracking

~~~redis
XGROUP DELCONSUMER key group consumer
~~~

This removes the consumer's metadata from the group; if that consumer still holds pending items, you risk losing normal tracking and recovery paths for its owned references.

The safer order is: stop the worker, inspect **`XPENDING`**, **claim/retry/`XACK`** remaining work, and only then delete the old consumer.

**XGROUP DESTROY** removes the entire group state; it is not a fix for a backed-up pending queue.

### 13.2. Per-Instance Consumer Naming

Recognizable consumer names aid logs, metrics, and ownership recovery. Avoid generating brand-new names on every read loop without cleanup, as stale consumer metadata accumulates. Also avoid sharing one consumer name across independent processes when you need to track per-instance ownership and health.

## 14. Retries, DLQs, and Permanently Failing Messages

An entry with an invalid payload could be claimed and re-read forever. You need:

- Bounded retry attempts per business policy.
- Backoff for transient failures such as downstream unavailability.
- Separation of transient errors from unprocessable errors.
- Routing permanent failures to a **Dead Letter Queue (DLQ)**.
- Recording failure cause, event ID, attempt count, and reconciliation data.

~~~mermaid
flowchart TD
    A["Worker receives entry"] --> B{"Processing succeeded?"}
    B -->|Yes| C["XACK"]
    B -->|No| D{"Retries remaining?"}
    D -->|Yes| E["Keep pending with backoff"]
    E --> F["Recovery claims"]
    F --> A
    D -->|No| G["Persist to DLQ durably"]
    G --> H["XACK original after DLQ saved"]
~~~

**Write to the DLQ before XACK**; doing the reverse and crashing in between loses both the original message and the error record.

**Delivery count in the PEL does not equal the number of times a handler actually ran.** Redis only tracks delivery/claim commands; a worker can crash right after reading before starting any side effect. For exact retry caps, maintain a dedicated business attempt counter.

## 15. Java / Spring Data Redis: Reading and ACKing After Commit

Example using **StringRedisTemplate** with a previously created consumer group:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;

import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.core.StreamOperations;
import org.springframework.data.redis.core.StreamReadOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class BillingStreamWorker {
    private static final String STREAM = "lab:streams:orders";
    private static final String GROUP = "billing";

    private final StringRedisTemplate redis;
    private final BillingHandler handler;

    public BillingStreamWorker(StringRedisTemplate redis,
                               BillingHandler handler) {
        this.redis = redis;
        this.handler = handler;
    }

    public void pollOnce(String consumerName) {
        StreamOperations<String, Object, Object> ops =
            redis.opsForStream();

        List<MapRecord<String, Object, Object>> records = ops.read(
            Consumer.from(GROUP, consumerName),
            StreamReadOptions.empty()
                .count(10)
                .block(Duration.ofSeconds(2)),
            StreamOffset.create(STREAM, ReadOffset.lastConsumed())
        );

        if (records == null || records.isEmpty()) {
            return;
        }

        for (MapRecord<String, Object, Object> record : records) {
            try {
                // Handler must commit idempotently by event ID.
                handler.processOnce(
                    record.getId().getValue(),
                    record.getValue()
                );

                Long acked = ops.acknowledge(
                    STREAM, GROUP, record.getId()
                );
                if (acked == null || acked != 1L) {
                    System.err.println(
                        "Unexpected XACK for " + record.getId()
                    );
                }
            } catch (RuntimeException ex) {
                // Keep pending for recovery worker to reprocess.
                System.err.println(
                    "Processing failed: " + record.getId()
                );
            }
        }
    }

    public interface BillingHandler {
        void processOnce(String eventId, Map<Object, Object> fields);
    }
}
~~~

**Assumptions and limitations of the example:**

- Group **billing** must already exist. Initialize it beforehand with `XGROUP CREATE` or via a startup bootstrap process.
- **ReadOffset.lastConsumed()** in group context reads new entries corresponding to **`>`**; it does not automatically claim pending entries from other workers.
- **BillingHandler** is an interface; real transaction and idempotency logic must be implemented. The sample only shows where `XACK` belongs.
- If the handler throws, **do not ACK**; ensure a real recovery mechanism exists to pick up pending work.
- If `acknowledge` times out, the outcome is uncertain; a retry may return `0`. Reconcile state rather than concluding the handler must re-run.
- API signatures and serializers can vary by Spring Data Redis version; verify your actual Lettuce/Jedis configuration.

### 15.1. Reading a Consumer's Own Pending Entries

One way to build an offset for reading pending history:

~~~java
StreamOffset<String> pendingOffset =
    StreamOffset.create(STREAM, ReadOffset.from("0-0"));
~~~

This offset fits re-reading the consumer's own pending items inside a group and **does not replace XAUTOCLAIM** when an old worker has crashed.

### 15.2. BLOCK and Dedicated Connections

When using **BLOCK** in `XREADGROUP`, the Redis connection can be held waiting until entries arrive. Never share that connection with HTTP requests needing immediate `GET`/`SET` replies. Use dedicated connections/pools for consumers and configure Java **command timeouts** to accommodate **BLOCK 2s** plus headroom.

For instance, 20 pods each running 5 `BLOCK` consumers already hold around **100 connections** to the respective Redis nodes, aside from producers, caches, and monitoring. In Redis Cluster, calculate connection distribution per shard.

### 15.3. Controlled Shutdown

Finite `BLOCK` lets the loop periodically check a stop flag. On shutdown:

1. Stop accepting new work.
2. Wait within a bounded grace period for active handlers to finish.
3. ACK entries whose business work committed.
4. Close connections/pools.
5. Leave unfinished items pending for recovery—never wipe the PEL arbitrarily.

## 16. Redis Cluster, Replication, and Persistence

One Stream key belongs to **one hash slot** in Redis Cluster; PELs and consumer groups attach to that Stream. Single-key **`XACK`, `XPENDING`, and `XREADGROUP`** commands route to the node owning that slot.

If a single `XREADGROUP` reads multiple Stream keys on Cluster, respect the **same hash slot** constraint. For example:

~~~text
stream:{tenant42}:orders
stream:{tenant42}:payments
~~~

are placed in the same slot via the hash tag. However, putting all heavy tenants into one slot creates a hot shard; co-locate only keys that truly require multi-key operations.

### 16.1. Failover and Uncertain State

Redis replication is typically asynchronous. A primary can reply to `XADD`, `XREADGROUP`, or `XACK` before changes are durably persisted or replicated everywhere. After a failover, Stream and PEL state can differ from what the Java client last observed.

Actual durability depends on RDB/AOF, fsync, replication, backups, and recovery design. **Single-command atomicity on a primary does not equal exactly-once across failovers.**

### 16.2. TTL and Eviction

A TTL on a Stream key can delete **the entire Stream**. Eviction policies like `allkeys-lru` can evict keys under memory pressure. Any system using Streams for critical work must evaluate **`noeviction`**, memory headroom, persistence, and durable backup sources. `noeviction` avoids dropping keys via eviction, though writes return `OOM` once memory is full.

## 17. Observability and Diagnostics

~~~bash
redis-cli XLEN lab:streams:orders
redis-cli XINFO STREAM lab:streams:orders
redis-cli XINFO GROUPS lab:streams:orders
redis-cli XINFO CONSUMERS lab:streams:orders billing
redis-cli XPENDING lab:streams:orders billing
redis-cli XPENDING lab:streams:orders billing - + 10
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO clients
~~~

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `XREADGROUP >` returns empty, `XPENDING` is large | Entries delivered but not ACKed | Scan pending and recover |
| Pending grows steadily | Slow handlers, ACK errors, or skipped ACKs | Measure processing time, check `XACK` |
| Group `lag = 0` yet lots of work remains | Delivery lag differs from pending | Monitor `XPENDING` |
| `XACK` returns `0` | ID already ACKed or not in group's PEL | Verify ID, key, and group |
| Recovery claims repeatedly | `min-idle-time` too small or failing worker | Increase threshold reasonably, add backoff and idempotency |
| Pending missing payload | `XDEL`/`XTRIM` removed entry | Review retention and reconciliation |
| Dead consumer still holds pending | Redis does not drop state on TCP disconnect | `XAUTOCLAIM` / `XCLAIM` |
| Database duplicates | Committed then `XACK` failed | Unique event IDs and transactions |
| Entry missing from pending yet unprocessed | Early `XACK` or deleted consumer/group | Audit ACK flow and admin actions |
| Client timeout during `BLOCK` | Mismatched command timeout/pool | Dedicated connections and timeout budget |
| `CROSSSLOT` reading multiple Streams | Stream keys in different slots | Hash tags or separate reads |
| Missing recent entries/ACKs after failover | Replication/persistence lag | Reconcile source of truth and AOF/replica lag |

Minimum metrics: **XLEN**, `XADD` throughput, pending per group, idle and delivery-count distributions, processing success/`ACK` rates, retries/claims/DLQ, p95/p99 latency, reconnects, Redis memory, and lag. Never infer a specific entry's state from a single metric alone.

## 18. Comprehensive Lab Exercises

Use local or staging Redis only, prefix **lab:streams:**. All illustrative IDs must be replaced with real observed results.

### Exercise 1 — Create Stream and Pending Entries

~~~bash
redis-cli DEL lab:streams:practice
redis-cli XADD lab:streams:practice '*' jobId A status new
redis-cli XADD lab:streams:practice '*' jobId B status new
redis-cli XGROUP CREATE lab:streams:practice workers 0

redis-cli XREADGROUP GROUP workers consumer-A \
  COUNT 1 STREAMS lab:streams:practice '>'

redis-cli XPENDING lab:streams:practice workers
~~~

Record A's ID and verify the PEL count rose to 1.

### Exercise 2 — ACK Then Inspect the Stream

Replace the ID below with the real ID for A you just received:

~~~bash
redis-cli XACK lab:streams:practice workers 1760000000000-0
redis-cli XPENDING lab:streams:practice workers
redis-cli XRANGE lab:streams:practice - +
~~~

Explain why entry A still appears in `XRANGE` even after `XACK` succeeded. Call `XACK` again with the same ID and observe result `0`.

### Exercise 3 — Multiple Consumers and Ownership

~~~bash
redis-cli XREADGROUP GROUP workers consumer-B \
  COUNT 1 STREAMS lab:streams:practice '>'

redis-cli XPENDING lab:streams:practice workers - + 10
redis-cli XINFO CONSUMERS lab:streams:practice workers
~~~

Try reading as **consumer-A** with offset `0`. Why does it not receive pending entries belonging to `consumer-B`?

### Exercise 4 — XAUTOCLAIM

Once entry B has been idle long enough, e.g., over 1000 ms in a test environment:

~~~bash
redis-cli XAUTOCLAIM lab:streams:practice workers recovery \
  1000 0-0 COUNT 10
~~~

Inspect the returned cursor and claimed payload. Simulate processing, then `XACK` with the actual ID.

### Exercise 5 — Trimming a Pending Entry

Create a separate test Stream, deliver an entry into the PEL, then run `XDEL` or `XTRIM` on that entry. Compare **XRANGE**, **XPENDING**, and recovery output. Why can the PEL not serve as a payload backup?

### Exercise 6 — 20 Java Pods and Crash After Commit

Suppose:

- There are 20 pods in group `billing`.
- Workers write to the database inside a transaction.
- One pod crashes after committing but before calling `XACK`.
- Recovery claims entries idle over 2 minutes.
- One kind of payload cannot be parsed.

Design the **idempotency key**, ACK timing, claim threshold, retry/backoff, DLQ, trace logging, and retention window. Explain why you should not delete a consumer that still holds pending items.

### Exercise 7 — Comparing Groups Created at 0 vs. $

With a Stream already holding 100 entries, create group A at **0** and group B at **$**. Call `XREADGROUP ... >`, then add entry 101. Predict which group reads the old backlog and which reads only the new entry.

### Self-Assessment Questions

1. Does `XACK` modify the PEL or delete entry payloads from the Stream?
2. What puts an entry into the PEL?
3. Which fields distinguish summary `XPENDING` from detailed mode?
4. Why can `XREADGROUP` with `>` return empty even when the PEL holds many IDs?
5. Can reading offset `0` as a consumer fetch another consumer's pending entries?
6. When are `XCLAIM` or `XAUTOCLAIM` needed?
7. Why can claiming too early cause two workers to execute the same side effect?
8. Does `XAUTOCLAIM` cursor `0-0` mean the PEL is empty?
9. Why can a second `XACK` return `0`?
10. Why is ACKing before a database commit dangerous?
11. Why does committing before ACKing require idempotency?
12. What problem can `XTRIM` cause if another group has not ACKed yet?
13. Is the PEL an independent payload backup?
14. Does an `XACK` in group `billing` ACK on behalf of `analytics`?
15. What risk does `XGROUP DELCONSUMER` create when pending entries remain?
16. Does delivery count equal actual handler execution count?
17. What constraint does Redis Cluster impose when operating on multiple Stream keys?
18. Does a TTL on a Stream key expire individual entries independently?
19. Why do Streams not automatically guarantee exactly-once across databases and external APIs?
20. How should `BLOCK` workers in Java structure connections and timeouts?

**Key takeaways:** **XREADGROUP** delivers messages and creates **pending** state in the PEL; **XACK** acknowledges and removes the pending reference **without deleting payloads from the Stream**. Use **XPENDING/XINFO** to observe and **XCLAIM/XAUTOCLAIM** to recover neglected work. Place **XACK after business commits**, design idempotent processing, and manage retention, failovers, Java connections, and DLQ workflows to build a dependable Streams system.
