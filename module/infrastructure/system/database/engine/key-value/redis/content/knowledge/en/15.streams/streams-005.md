# XGROUP and Consumer Group Lifecycle in Redis Streams

Redis Streams is a data structure storing records ordered by **Stream ID**, suitable for learning events, background jobs, state updates, and pipelines requiring data replay. With a single consumer reading directly via `XREAD`, the application must store its own read position. When multiple Java processes handle a stream together, **consumer groups** let Redis track delivery progress and records delivered but **not yet acknowledged**.

The **`XGROUP`** command family controls this lifecycle: creating groups, changing the starting position, creating consumers, deleting consumers, and destroying groups. However, knowing `XGROUP CREATE` alone is not enough. To operate safely, you must understand `XREADGROUP`, `XACK`, the **Pending Entries List (PEL)**, reclaiming work from failed consumers, retention, lag monitoring, and processing guarantee limits.

This lesson belongs to the **Streams** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Examples use simulated learning-platform events to connect with key design, Java clients, persistence, replication, clustering, and performance diagnostics. The goal is to build a consumer group that can be initialized, processed, recovered, and cleaned up **within the proper scope**.

## 1. Stream, Group, and Consumer Are Three Distinct Concepts

Suppose an application emits events when a student completes a lesson:

```text
Stream key: edu:events:lesson-completed

Entry ID     Fields
1000-0       event=completed student_id=7  lesson_id=101
1001-0       event=completed student_id=8  lesson_id=101
1002-0       event=completed student_id=7  lesson_id=102
```

One **Stream** can have multiple independent **consumer groups**. Within each group, multiple **consumers** share work:

```mermaid
flowchart LR
    P["Producer / XADD"] --> S["Stream: lesson-completed"]
    S --> G1["Group: progress-workers"]
    S --> G2["Group: analytics-workers"]
    G1 --> C1["Consumer: worker-a"]
    G1 --> C2["Consumer: worker-b"]
    G2 --> C3["Consumer: analytics-1"]
```

| Component | Responsibility | Do Not Confuse With |
| --- | --- | --- |
| **Stream** | Stores records and IDs in order; producers append with `XADD` | A queue that deletes immediately upon delivery |
| **Consumer group** | Tracks delivery position and pending state for **that group alone** | A new Stream or a Java process |
| **Consumer** | Identifier for a processing member within a group | A required TCP connection or a thread auto-launched by Redis |
| **PEL** | Tracks entries delivered to the group but not yet `XACK`ed, with owner and redelivery info | Payload storage independent of the Stream |

An entry can be received and processed by **each group** for that group's purpose. However, **within a single group**, when reading new entries with `XREADGROUP ... >`, Redis distributes them across consumers rather than sending every new entry to all consumers.

A consumer name is **an application-chosen identifier string**. Redis does not launch workers, schedule business retries, know PostgreSQL commit status, or invoke HTTP callbacks. The Java program must still read, process, acknowledge, retry, and monitor.

## 2. XGROUP Subcommands and Related Operations

General syntax of the primary administrative commands:

```text
XGROUP CREATE key group <id | $> [MKSTREAM] [ENTRIESREAD entries-read]
XGROUP SETID key group <id | $> [ENTRIESREAD entries-read]
XGROUP CREATECONSUMER key group consumer
XGROUP DELCONSUMER key group consumer
XGROUP DESTROY key group
```

| Command | Meaning | Operational Notes |
| --- | --- | --- |
| `XGROUP CREATE` | Creates a group and starting position | Distinguish `0-0` from `$` |
| `XGROUP SETID` | Changes the last ID marked delivered by the group | Can skip or replay history; **does not clear the PEL** |
| `XGROUP CREATECONSUMER` | Pre-creates a consumer identifier in a group | Does not start a process; consumers are also created on read |
| `XGROUP DELCONSUMER` | Removes a consumer and its pending items from the PEL | **Risk of losing tracking of un-ACKed work** |
| `XGROUP DESTROY` | Destroys the group and its pending state | Stream and original entries remain |
| `XREADGROUP` | Consumer fetches new records or re-reads its own pending items | Using `>` differs from ID `0` |
| `XACK` | Acknowledges processing, removing the ID from the group's PEL | **Does not delete the entry from the Stream** |
| `XPENDING`, `XAUTOCLAIM` | Inspect and reclaim unprocessed pending items | Requires retry, idle time, and idempotency policies |

`XGROUP` is an administrative command family, not a worker message-reading command. A group can be created and exist even with no consumers; a consumer name can exist in a group with no running process.

Version milestones to know: Streams/consumer groups arrived in Redis 5.0; `XGROUP CREATECONSUMER` and `XAUTOCLAIM` arrived in Redis 6.2; the `ENTRIESREAD` option for lag tracking was added in Redis 7.0. Verify both the **Redis server version** and Java client API before use.

```redis
INFO server
COMMAND INFO XGROUP
COMMAND INFO XAUTOCLAIM
```

A command may exist on a server while a **newer option** on it is not yet supported on older versions. Checking only the `redis-cli` or Jedis library version is not enough to confirm the target server's capabilities.

## 3. XGROUP CREATE: Choosing History or Only New Data

### 3.1. Creating a Stream First, Then Creating a Group

Run on a dedicated lab Redis instance:

```redis
DEL lab:stream:course-events
XADD lab:stream:course-events 1000-0 event completed student_id 7 lesson_id 101
XADD lab:stream:course-events 1001-0 event completed student_id 8 lesson_id 101
XADD lab:stream:course-events 1002-0 event completed student_id 7 lesson_id 102
XLEN lab:stream:course-events
XRANGE lab:stream:course-events - +
XGROUP CREATE lab:stream:course-events progress-workers 0-0
```

The three IDs `1000-0`, `1001-0`, and `1002-0` are **fixed for easy verification**; only use them after clearing the lab key beforehand. With real producers, normally use `XADD key * ...` so Redis generates increasing IDs. Here `XLEN` equals **3**.

`XGROUP CREATE ... 0-0` sets the group's **last delivered position** to the beginning so consumers can receive existing entries from the start of the Stream using `XREADGROUP ... >`. It **does not immediately deliver entries**, nor make them pending until a consumer reads them.

### 3.2. Meaning of `0-0` and `$`

| ID at Group Creation | Basic Behavior on First `>` Read |
| --- | --- |
| `0-0` (`0` can also be used) | Receives existing older entries in Stream order |
| `$` | Skips entries existing at creation time; receives **entries added afterward** |
| Specific ID, e.g. `1001-0` | Starts receiving entries with IDs **greater than** that marker |

Separate example to avoid altering the main group:

```redis
DEL lab:stream:only-new
XADD lab:stream:only-new 1000-0 event old
XGROUP CREATE lab:stream:only-new live-workers $
XREADGROUP GROUP live-workers consumer-a STREAMS lab:stream:only-new >
XADD lab:stream:only-new 1001-0 event new
XREADGROUP GROUP live-workers consumer-a STREAMS lab:stream:only-new >
```

The first `>` read has **no new entries**, so it returns nil/null; after `XADD`, the consumer receives entry `1001-0`. Record `1000-0` still stays in the Stream, but is not delivered to `live-workers` under "read from now onward" mode.

**Be careful using `$` for a group that must process backlog:** a new group will not automatically read pre-existing entries. When history backfill is required, use `0-0` or a clearly defined starting ID.

### 3.3. Creating a Group When the Stream Does Not Exist Yet

By default, creating a group on a nonexistent Stream key returns an error. Use `MKSTREAM` if you want Redis to create an **empty** Stream and then create the group:

```redis
XGROUP CREATE lab:stream:empty-stream first-workers 0-0 MKSTREAM
TYPE lab:stream:empty-stream
XLEN lab:stream:empty-stream
XINFO GROUPS lab:stream:empty-stream
```

Result: `TYPE` is `stream`, `XLEN` is 0, and the group exists. `MKSTREAM` **does not add a dummy entry** and does not guarantee producers will start sending data.

If you attempt `XGROUP CREATE` with a group name that **already exists** on the same Stream, Redis returns `BUSYGROUP`; initialization across multiple Java instances must handle the "group already exists" case intentionally rather than deleting and recreating the group on startup.

## 4. From Group to Consumer: XREADGROUP and the Pending Entries List

Once `progress-workers` is created at `0-0`, a worker process can read:

```redis
XREADGROUP GROUP progress-workers worker-a COUNT 2 STREAMS lab:stream:course-events >
```

This command receives two entries, `1000-0` and `1001-0`; they become **pending under consumer `worker-a`** until `XACK`ed. Then another worker:

```redis
XREADGROUP GROUP progress-workers worker-b COUNT 2 STREAMS lab:stream:course-events >
```

receives the remaining entry `1002-0`. Now run:

```redis
XPENDING lab:stream:course-events progress-workers
XINFO GROUPS lab:stream:course-events
XINFO CONSUMERS lab:stream:course-events progress-workers
```

The summary `XPENDING` shows total pending count, min/max ID range, and pending counts per consumer. While nothing has been ACKed yet, total pending equals **3**: `worker-a` owns 2 and `worker-b` owns 1. `XINFO` provides group/consumer details, pending counts, and useful diagnostic stats.

### Special Meaning of `>`

When calling:

```redis
XREADGROUP GROUP progress-workers worker-a STREAMS lab:stream:course-events >
```

`>` means **request new entries not yet delivered to the group**. It **does not** automatically replay entries already in the PEL. If all three entries have been delivered and the producer has added no new entries, reading with `>` returns nil/null even though `XPENDING` still reports pending items.

If you want to **re-read pending entries owned by `worker-a` itself**, pass a history ID, typically `0`:

```redis
XREADGROUP GROUP progress-workers worker-a COUNT 10 STREAMS lab:stream:course-events 0
```

This command returns `1000-0` and `1001-0`, the entries already delivered to **worker-a** but not yet ACKed. It **does not transfer** `worker-b`'s pending items to `worker-a`; taking over work from another consumer requires `XCLAIM` or `XAUTOCLAIM`. Re-reading pending entries can change redelivery statistics; do not confuse a retry with creating a new Stream entry.

### Blocking Read

```redis
XREADGROUP GROUP progress-workers worker-a COUNT 10 BLOCK 2000 STREAMS lab:stream:course-events >
```

`BLOCK 2000` allows waiting up to roughly **2 seconds** for new entries (unit is milliseconds); upon timeout it can return nil. `BLOCK 0` means wait indefinitely until data arrives or the connection closes. Never use indefinite blocking reads without proper shutdown, timeout, health check, and reconnect logic in the application.

## 5. XACK: Confirming Processing, Not Deleting Events

Normal processing flow of a worker:

```mermaid
flowchart TD
    A["XREADGROUP receives entry"] --> B["Entry placed in PEL"]
    B --> C{"Business processing succeeded?"}
    C -->|"Yes"| D["XACK stream group id"]
    D --> E["Remove pending item from PEL"]
    C -->|"Not yet"| F["Keep pending for retry/reclaim"]
    E --> G["Entry remains in Stream unless trimmed/deleted"]
```

In the lab:

```redis
XACK lab:stream:course-events progress-workers 1000-0
XPENDING lab:stream:course-events progress-workers
XLEN lab:stream:course-events
XRANGE lab:stream:course-events 1000-0 1000-0
```

`XACK` returns **1** if ID `1000-0` was pending in the group and was successfully acknowledged. Pending count drops to **2**; `XLEN` stays **3**, because acknowledgement does not delete the source record. Calling `XACK` again with an already-ACKed ID typically returns **0** (no matching pending entry left to acknowledge).

**Order of operations should be deliberate:**

1. Read the entry and decode the payload.
2. Perform the business work (e.g., update student progress in the database).
3. Call `XACK` **only after** the business outcome meets success criteria.

If you ACK first and processing fails, Redis no longer tracks that entry in the PEL, and the group can lose work. If processing succeeds but the worker disconnects before ACK, the entry can be redelivered: the application must tolerate **multiple executions**.

Redis Streams consumer groups support **at-least-once processing when the application implements retries and ACKs properly**; they do not automatically guarantee **end-to-end exactly-once** across Redis and a database. Design idempotency using the Stream ID or business event ID, such as a database unique constraint for each applied event.

## 6. XGROUP SETID: Changing a Group's Delivery Position

`XGROUP SETID` alters the group's last delivered ID. It is useful for **recovery, backfilling, or intentionally skipping a range of history**, but it is a risky administrative operation:

```text
XGROUP SETID key group 0-0
XGROUP SETID key group $
XGROUP SETID key group 1001-0
```

Interpretation:

- `0-0`: resets the position so entries with IDs greater than 0 can be delivered via `>`, risking **re-delivery of past records**.
- `$`: moves the position to the current end of the Stream, making the group skip undelivered entries prior to that point.
- Specific ID: picks the resumption point in history, provided the operator knows the exact meaning of that marker.

Example **on a separate lab group**:

```redis
XGROUP CREATE lab:stream:course-events replay-test $
XINFO GROUPS lab:stream:course-events
XGROUP SETID lab:stream:course-events replay-test 0-0
XREADGROUP GROUP replay-test replay-a COUNT 10 STREAMS lab:stream:course-events >
```

Group `replay-test` started at the end, so without `SETID` it would skip the three historical entries; after `SETID 0-0` it can receive all three. This is an **independent new group** that does not affect `progress-workers`, though each entry just delivered to `replay-test` becomes pending in this group until ACKed or the group is destroyed.

**Changing `SETID` does not clear the PEL and does not undo business side effects.** If a production group already has pending entries, resetting the cursor can make it hard to tell new records, already-processed records, and old pending items apart. Before doing so, plan checkpoints, database state, idempotency, and monitoring.

On Redis 7.0+, the `ENTRIESREAD` option for `CREATE`/`SETID` provides metadata supporting group lag tracking in applicable cases. Never set an arbitrary `ENTRIESREAD` number just to make a lag dashboard look clean; the value must align with the group's logical position.

## 7. XGROUP CREATECONSUMER: Creating an Identity, Not a Process

A consumer can appear on its first `XREADGROUP` call with a new name, or be **pre-created**:

```redis
XGROUP CREATECONSUMER lab:stream:course-events progress-workers worker-c
XINFO CONSUMERS lab:stream:course-events progress-workers
```

`XGROUP CREATECONSUMER` returns **1** if a new consumer was created and **0** if that consumer already existed. However, this operation:

- does not open a persistent Redis connection;
- does not create a thread, process, Kubernetes Pod, or JVM;
- does not guarantee a worker is online or able to process;
- does not automatically assign pending entries to the new consumer;
- does not put Stream data into the PEL simply because a consumer name exists.

Consumer naming should fit recovery goals:

| Naming Strategy | Benefit | Risks / Controls Needed |
| --- | --- | --- |
| Stable name per replica/instance | Restarted instance can read its old name's pending items | Prevent two uncoordinated processes from sharing one name |
| Ephemeral name per startup | Easy to distinguish run sessions | Accumulates stale consumers and unclaimed pending entries |
| Workload + instance ID name | Easy to monitor who is processing | Clean up retired consumers after draining pending work |

Do not rely on consumer names as authorization keys or authenticated identities: Redis does not verify that a connection genuinely belongs to "worker-c". Access control is managed at the connection/ACL layer and application policy.

## 8. XGROUP DELCONSUMER: Delete Consumer Names with Extreme Caution

Syntax:

```text
XGROUP DELCONSUMER key group consumer
```

This deletes a consumer from the group and returns **the number of pending entries belonging to that consumer at deletion time**. The dangerous catch: those pending entries are also **removed from the PEL**, rather than automatically transferred to another consumer.

Therefore, **never use `DELCONSUMER` as a way to "reassign work" from a dead worker to a new worker**. Doing so can cause loss of tracking for unprocessed events, even though the source records remain in the Stream if not trimmed/deleted. Other workers calling `XREADGROUP ... >` will not automatically re-read them because the group's delivery cursor has already advanced.

Safer worker cleanup sequence:

1. Stop the departing consumer from accepting new entries.
2. Let it ACK finished entries; for leftover pending items, use a retry strategy or `XAUTOCLAIM` to transfer ownership to a healthy consumer.
3. Inspect `XPENDING` and `XINFO CONSUMERS` for the old consumer.
4. Only after confirming the pending-handling policy, call `XGROUP DELCONSUMER`.

Example in the lab, after `worker-a` has processed and ACKed all its pending entries:

```redis
XACK lab:stream:course-events progress-workers 1001-0
XGROUP DELCONSUMER lab:stream:course-events progress-workers worker-a
```

If `1001-0` was indeed `worker-a`'s last pending entry, `DELCONSUMER` returns **0**. If you delete a consumer while it still has pending entries, the returned number is a **warning of how many entries just lost tracking**, not a count of successfully processed jobs.

## 9. Reclaiming Pending Entries from a Failed Consumer

If `worker-b` received entry `1002-0` and shut down before ACKing, the entry remains in the **PEL**. New workers will not see it via `XREADGROUP ... >`. There are two tool options:

- `XCLAIM`: claims **specific** pending IDs from another consumer once they meet a minimum idle time.
- `XAUTOCLAIM` (Redis 6.2+): scans the PEL by cursor and claims entries meeting the idle threshold without listing every ID beforehand.

Example:

```redis
XPENDING lab:stream:course-events progress-workers
XAUTOCLAIM lab:stream:course-events progress-workers worker-c 0 0-0 COUNT 10
```

Here `0` is **min-idle-time in milliseconds**, while `0-0` is the **starting cursor for scanning the PEL**; these two numbers have completely different meanings. In the isolated lab, after `worker-a` ACKed its two entries, the output typically includes `1002-0` and transfers pending ownership to `worker-c`.

In real environments, **do not arbitrarily use a min-idle-time of 0**: healthy workers still processing normally could have work "stolen", causing two processes to trigger duplicate side effects. Choose the threshold based on p95/p99 processing time, timeouts, heartbeats, and retry policies; reclaim only after verifying the previous worker is likely dead or stalled.

`XAUTOCLAIM` returns a cursor to continue scanning, a list of claimed entries, and on applicable Redis versions an additional list of IDs cleaned from the PEL because their Stream payloads no longer exist. If the cursor is not `0-0` and more scanning is needed, call again with the returned cursor. **One `COUNT` call does not mean the entire PEL was inspected.**

After `worker-c` finishes processing:

```redis
XACK lab:stream:course-events progress-workers 1002-0
XPENDING lab:stream:course-events progress-workers
XGROUP DELCONSUMER lab:stream:course-events progress-workers worker-b
```

Once both `1001-0` and `1002-0` are ACKed, the group's pending count is **0**. `DELCONSUMER ... worker-b` then returns **0**.

### Watch Out for Duplicate Processing and Business Errors

A worker can finish updating a database and lose its connection **before** `XACK`. `XAUTOCLAIM` transfers the entry to another worker, potentially running the database operation a second time. Therefore you need:

- a processed-event ID key or unique constraint;
- idempotent handlers or appropriate compensating logic;
- separation of transient errors from unprocessable data errors;
- retry limits and a destination for failed events (a dead-letter workflow by design);
- ACKing only after the event is processed or safely handed off to a durable error workflow.

Redis consumer groups do not provide a built-in dead-letter queue or default per-error-type retry counts.

## 10. XGROUP DESTROY: Ending a Group While Keeping the Stream

Syntax:

```redis
XGROUP DESTROY lab:stream:course-events replay-test
```

`XGROUP DESTROY` returns **1** if the group existed and was destroyed; **0** if it did not exist. It removes the group's metadata, consumers, and pending info, **without deleting the Stream key or entries stored in the Stream**.

```redis
XINFO GROUPS lab:stream:course-events
XLEN lab:stream:course-events
XRANGE lab:stream:course-events - +
```

If `replay-test` existed earlier, after destroying it, it no longer appears in `XINFO GROUPS`, yet the Stream's `XLEN` remains **3** unless another trim/delete occurred.

To reuse a destroyed group name, you must run `XGROUP CREATE` again and choose an appropriate starting ID. Never call `DESTROY` to "make lag look good" or clean up dead consumers: it wipes out **work-tracking state for the entire group**, risking missed or reprocessed events depending on how it is recreated.

The full lifecycle can be summarized as:

```mermaid
flowchart TD
    A["Stream without group"] -->|"XGROUP CREATE"| B["Group exists with checkpoint"]
    B -->|"CREATECONSUMER or XREADGROUP"| C["Consumer exists"]
    C -->|"XREADGROUP ... >"| D["Entry delivered and enters PEL"]
    D -->|"XACK after processing"| E["Pending acknowledged"]
    D -->|"Worker failure"| F["Stuck pending entry"]
    F -->|"XAUTOCLAIM/XCLAIM"| D
    E -->|"Continue reading"| C
    C -->|"DELCONSUMER once pending cleared"| B
    B -->|"XGROUP DESTROY"| G["Group destroyed, Stream remains"]
```

## 11. Multiple Groups on the Same Stream: Group Fan-Out, Intra-Group Work Sharing

Suppose the same lesson-completion event needs to update **progress** and **analytics**. Instead of one group sending results to two systems, create two groups:

```redis
XGROUP CREATE lab:stream:course-events analytics-workers 0-0
XREADGROUP GROUP analytics-workers analytics-1 COUNT 10 STREAMS lab:stream:course-events >
XINFO GROUPS lab:stream:course-events
```

`analytics-workers` reads from the start of retained history, **independently** of `progress-workers`. Both groups can maintain separate pending entries for the same ID; an ACK in one group does **not** ACK on behalf of the other.

| Scenario | Behavior |
| --- | --- |
| Two consumers in the **same** group using `>` | New entries are divided across reads rather than broadcast to all |
| Two **different** groups | Each group keeps independent progress and can receive the same entries |
| Group A ACKs ID `1000-0` | Group B's PEL is unaffected |
| Destroy group A | Group B and the Stream remain |
| Delete the Stream key itself | Both entries and all groups attached to that key are gone |

A group normally represents **one processing purpose**. Do not create a new group per HTTP request or per application restart, because groups, consumers, and pending structures consume resources, require lifecycle management, and risk accumulating backlog.

## 12. Monitoring Groups: XINFO, XPENDING, and Lag

A running consumer does not guarantee data is being processed properly. Observe multiple metrics:

```redis
XINFO STREAM lab:stream:course-events
XINFO GROUPS lab:stream:course-events
XINFO CONSUMERS lab:stream:course-events progress-workers
XPENDING lab:stream:course-events progress-workers
XPENDING lab:stream:course-events progress-workers - + 10
```

| Metric | Explanation | Signal to Investigate |
| --- | --- | --- |
| `XLEN` | Number of entries **currently retained** in Stream | Unbounded Stream growth |
| `last-delivered-id` | Group's last delivery marker | Group stalled despite producer writes |
| `pending` | Entries delivered but not yet ACKed | Accumulation, slow/failed workers, or missing ACK |
| `lag` (when available) | Estimated entries not yet delivered to the group | New backlog growing rapidly |
| Consumer `pending` | Pending entries currently held by each consumer | One worker holding too many entries |
| Consumer `idle` / `inactive` | Duration per Redis version semantics | Worker inactive or lacking useful interaction |

**`lag` differs from `pending`.** A group can have `lag = 0` yet still have many pending entries: all entries were **delivered** but have not finished **processing**. Conversely, a group can have high lag and low pending when workers are not reading fast enough.

Since Redis 7.0, the server tracks additional metadata to compute lag more accurately in supported cases. If a group starts at an arbitrary ID, the Stream is trimmed/deleted, or history prevents determining logical read count, `lag` can be **null** instead of 0. Never coerce `null` to 0 on a dashboard as if there were "no backlog".

`XPENDING ... - + 10` returns up to 10 detailed pending items, including ID, owning consumer, idle time, and delivery count. For large PELs, paginate and filter appropriately rather than requesting huge batches at once.

**Consumer idle time:** semantics of `idle` and `inactive` fields vary by Redis version, especially starting in Redis 7.2. Read the documentation for your exact server version; never infer solely from an idle field that a JVM process is definitely dead.

## 13. Retention, TTL, and Pending Entries with Missing Payloads

Retaining entries in a Stream and tracking ACKs in a group are **two separate concerns**:

- `XACK` removes pending state from the PEL; it **does not delete Stream data**.
- `XDEL` or `XTRIM` removes/trims Stream entries by policy; they can affect records that are **still pending** in a group.
- `EXPIRE stream-key seconds` or `DEL stream-key` can make **both the Stream and its groups** vanish.
- A Stream can be capped via `XADD ... MAXLEN ~ N` or `XTRIM`; never assume trimming automatically protects all pending items.

Example approximate entry cap:

```redis
XADD lab:stream:retention MAXLEN ~ 1000 * event sample student_id 7
XLEN lab:stream:retention
```

`~` lets Redis trim **approximately**, keeping slightly more than the threshold for efficiency. When a pending ID's payload has been trimmed or deleted, workers may no longer have enough data to reprocess that event. Claim tools can detect PEL entries lacking payloads and clean stale metadata, but **cannot restore lost event content**.

When designing retention, answer:

1. What is the maximum processing/retry duration?
2. How long can a consumer stay offline?
3. Is any group slower than the others?
4. After an entry is deleted, can source data regenerate the event?
5. Is external archiving/auditing needed outside Redis?

Do not pick a tiny `MAXLEN` just to save RAM if backlog or pending entries could lose payloads before consumers catch up. Use Redis persistence, replicas, and backup policies matching requirements; do not treat a Stream as permanent storage or loss-proof across every failure mode.

## 14. Redis Cluster, Java Operations, and Bottlenecks

### A Group Belongs to One Stream Key

`XGROUP`, single-Stream `XREADGROUP`, `XPENDING`, and `XACK` all operate on a single Stream key. In Redis Cluster, a key sits in a single **hash slot**; adding consumers to a group does not automatically **distribute one Stream key across multiple shards**. If workload is huge, consider splitting into multiple Streams by course, tenant, partition, or event type—while noting that doing so increases group, ordering, and aggregation complexity.

If `XREADGROUP` reads **multiple Streams in one call**, keys may be subject to same-slot constraints in Cluster. Start practice with **one Stream key** to avoid multi-key command restrictions.

### Recommended Java Worker Flow

A processing loop in Jedis/Lettuce/Spring Data Redis can be structured as follows (pseudocode, **not copy-paste compilable Java**):

```java
// Before the loop: create the group once via migration/init.
// If the group already exists, treat BUSYGROUP as expected state.

while (running) {
    // XREADGROUP GROUP progress-workers worker-a COUNT 20 BLOCK 2000
    //   STREAMS lab:stream:course-events >
    var entries = redis.readNew(group, consumer, streamKey, 20, 2000);

    for (var entry : entries) {
        try {
            // Check idempotency by eventId / streamEntryId.
            // Only commit business work if this event has not been processed.
            businessHandler.applyOnce(entry);

            // XACK after commit/persistence succeeds.
            redis.ack(streamKey, group, entry.id());
        } catch (TransientException error) {
            // Do not ACK: keep pending for controlled retry/reclaim.
            metrics.recordFailure(entry.id(), error);
        }
    }
}
```

At startup, the application needs to:

- initialize the group via a one-time migration/deployment step or handle `BUSYGROUP` if multiple instances race to create it;
- pick a stable consumer name suited to resuming its own pending items;
- recover old pending items **before or concurrently in a controlled way** with reading new entries;
- periodically identify long-stalled pending items to reclaim using an appropriate idle threshold;
- handle `nil` on blocking read timeouts and close connections cleanly on shutdown;
- monitor processing success rate, ACK latency, lag, PEL, retries, memory, and failover.

Never assume a Java client enforces exactly-once automatically just because you use a consumer group. On a student-progress event, duplicate execution could award points twice; idempotency constraints must live in handler design and the authoritative data store.

## 15. Complete Lab: Initializing, Processing, Reclaiming, and Cleaning Up a Group

These commands are for a **dedicated practice Redis instance**. Never run `XGROUP DESTROY`, `DELCONSUMER`, or `DEL` on a production Stream with live consumers. Docker example without exposing Redis to the host:

```bash
docker pull redis:7.4
docker run --name redis-stream-group-lab --rm -d redis:7.4
docker exec redis-stream-group-lab redis-cli PING
docker exec -it redis-stream-group-lab redis-cli
```

After the final command, enter the `redis` snippets below directly inside the interactive `redis-cli`. If a container with that name already exists, verify lab ownership before stopping or modifying it.

### Step A — Prepare the Stream and Group

```redis
DEL lab:stream:exercise:jobs
XADD lab:stream:exercise:jobs 2000-0 task update_progress student_id 7
XADD lab:stream:exercise:jobs 2001-0 task update_progress student_id 8
XADD lab:stream:exercise:jobs 2002-0 task send_notification student_id 7
XLEN lab:stream:exercise:jobs
XGROUP CREATE lab:stream:exercise:jobs job-workers 0-0
XINFO GROUPS lab:stream:exercise:jobs
```

`XLEN` is **3**. A group can be created even without consumers; there are no pending items prior to any read command.

### Step B — Distribute Entries to Two Consumers

```redis
XREADGROUP GROUP job-workers worker-a COUNT 2 STREAMS lab:stream:exercise:jobs >
XREADGROUP GROUP job-workers worker-b COUNT 2 STREAMS lab:stream:exercise:jobs >
XPENDING lab:stream:exercise:jobs job-workers
```

`worker-a` receives **2000-0, 2001-0**; `worker-b` receives **2002-0**. Before any ACK, the group's PEL contains **3** entries.

### Step C — ACK One Entry, Re-Read Worker's Own Pending Items

```redis
XACK lab:stream:exercise:jobs job-workers 2000-0
XREADGROUP GROUP job-workers worker-a COUNT 10 STREAMS lab:stream:exercise:jobs 0
XPENDING lab:stream:exercise:jobs job-workers
```

`worker-a` re-reads pending entry `2001-0`; `2000-0` was ACKed and is no longer pending. Total pending is now **2**, consisting of `2001-0` (owned by `worker-a`) and `2002-0` (owned by `worker-b`).

### Step D — Reclaim Work and ACK

In the lab, simulate `worker-b` stopping and `worker-c` reclaiming pending work:

```redis
XACK lab:stream:exercise:jobs job-workers 2001-0
XAUTOCLAIM lab:stream:exercise:jobs job-workers worker-c 0 0-0 COUNT 10
XPENDING lab:stream:exercise:jobs job-workers
XACK lab:stream:exercise:jobs job-workers 2002-0
XPENDING lab:stream:exercise:jobs job-workers
```

Because `2001-0` was ACKed, `XAUTOCLAIM` finds only `2002-0` eligible to claim. Idle time **0** is used only so the lab reproduces immediately; in production, use a sensible threshold so you do not claim work another worker is actively processing. After the final `XACK`, total pending equals **0**.

### Step E — Clean Up Consumers and Group, Verify Stream Remains

```redis
XGROUP DELCONSUMER lab:stream:exercise:jobs job-workers worker-a
XGROUP DELCONSUMER lab:stream:exercise:jobs job-workers worker-b
XGROUP DELCONSUMER lab:stream:exercise:jobs job-workers worker-c
XGROUP DESTROY lab:stream:exercise:jobs job-workers
XLEN lab:stream:exercise:jobs
XRANGE lab:stream:exercise:jobs - +
```

Once the PEL is 0, `DELCONSUMER` removes only consumer metadata; each call for an existing consumer returns **0 pending**. `DESTROY` deletes the group, yet `XLEN` remains **3**.

Finally, delete only the lab keys:

```redis
UNLINK lab:stream:course-events lab:stream:only-new lab:stream:empty-stream lab:stream:retention lab:stream:exercise:jobs
```

`UNLINK` returns the number of keys actually removed; this may be fewer than listed if you ran only part of the lab. Never run `FLUSHALL`/`FLUSHDB` on a shared Redis instance. Exit the CLI with `exit`; from the host terminal you can run `docker stop redis-stream-group-lab` for the lab container you created.

## 16. Common Issues Operating Groups

| Symptom | Possible Cause | Inspection or Fix |
| --- | --- | --- |
| `XGROUP CREATE` reports `BUSYGROUP` | Group already exists | `XINFO GROUPS`; do not destroy/recreate on normal startup |
| `XGROUP CREATE` reports key does not exist | Stream not created yet | Use `MKSTREAM` or create the Stream per workflow |
| `XREADGROUP` reports `NOGROUP` | Wrong Stream key/group, or key deleted/expired | Check `TYPE`, `EXISTS`, `XINFO GROUPS` |
| `XREADGROUP ... >` returns nil while `XPENDING` is high | No **new** entries; many delivered entries remain un-ACKed | Read own consumer's pending items or reclaim properly |
| Other worker does not pick up dead worker's pending | `>` does not transfer PEL entries | `XPENDING` then `XAUTOCLAIM`/`XCLAIM` with idle threshold |
| Pending tracking lost after consumer cleanup | Called `DELCONSUMER` while pending remained | Never use `DELCONSUMER` to reclaim; recover from source if needed |
| `XACK` returns 0 | ID not pending in group, already ACKed, or wrong group | Verify ID, group, and `XPENDING` |
| `lag` is null | Undetermined tracking due to ID/history/trim | Never coerce null to 0; check `XINFO`, `XPENDING`, and checkpoints |
| Entry processed twice | Crash after commit before ACK, or premature claim | Idempotency, idle threshold, retry/backoff, and unique event IDs |
| Entry pending but payload vanished | `XTRIM`/`XDEL` while still pending | Review retention, recover from source, and adjust trimming |
| New group does not read history | Created at `$` | Pick `0-0` when backfilling is intended |
| Worker restarts spawn many consumer names | Random name per startup | Naming policy and controlled metadata cleanup |
| Stream RAM grows nonstop | Producer outpaces consumers, missing retention | `XLEN`, `INFO memory`, lag/PEL, capacity planning |
| Stream command returns `WRONGTYPE` | Key stores String/Hash instead | `TYPE key`, audit key naming conventions |

**Final note:** `XGROUP` manages **delivery progress and ownership**, not whether business logic committed or whether events live forever. A reliable pipeline requires proper grouping, accurate ACKing, policy-driven reclaiming, safe duplicate handling, appropriate retention, and continuous observability.

## 17. Exercises and Self-Check Questions

1. A Stream has 100 entries. When creating a group at `0-0` vs. `$`, which entries will a new consumer reading `>` see?
2. Why does `XGROUP CREATE ... MKSTREAM` not mean there is data for workers to process?
3. A group has two consumers A and B. A reads ID `1000-0` and B reads `1001-0`. Does A's `XACK` delete the entry from the Stream? Does it affect B's PEL?
4. After all three entries have been delivered, `XREADGROUP ... >` can return nil while `XPENDING` still equals 3. Is there any contradiction?
5. Whose pending entries does `XREADGROUP ... 0` re-read? Why does it not replace `XAUTOCLAIM` when taking over another consumer's work?
6. What can happen if a worker commits to the database and then crashes before `XACK`? How do you design idempotency using Stream IDs or event IDs?
7. What risk arises from running `XGROUP SETID ... $` on a group with existing backlog? Why should it not be used to "quickly reset" a dashboard?
8. Why is calling `XGROUP DELCONSUMER` while a consumer still has 20 pending entries dangerous? What must be done first when handing off work?
9. How does `XGROUP DESTROY` differ from `DEL stream-key`? After `DESTROY`, can `XRANGE` still read the events?
10. Why does `lag = 0` not guarantee all processing is finished? When can `lag` be null?
11. If a Stream runs `XTRIM` frequently while a consumer stays offline for days, what risks arise for pending entries and recovery?
12. In Redis Cluster, does adding more consumers on the same Stream spread that Stream across multiple shards? If not, what sharding options should be considered?

**Remember:** `XGROUP CREATE` creates a group at **`0-0` (read history)** or **`$` (read new data)**; `XGROUP SETID` changes the checkpoint and must be used with extreme care; `CREATECONSUMER` creates a consumer identity rather than a worker process; `DELCONSUMER` can **drop pending entries from the PEL**; `DESTROY` removes the group **without deleting Stream entries**. `XREADGROUP ... >` fetches new entries, `XACK` confirms by removing pending entries, and `XPENDING`/`XAUTOCLAIM` handle monitoring and recovering unfinished work. Consumer groups are only the delivery foundation: **at-least-once** processing, idempotency, retention, durability, and observability ultimately determine system reliability.
