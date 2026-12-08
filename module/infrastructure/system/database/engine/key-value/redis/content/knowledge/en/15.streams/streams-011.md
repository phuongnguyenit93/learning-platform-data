# Ordering, Duplicate Messages, and Delivery Semantics in Redis Streams

> **Chapter:** Streams  
> **Scope:** Redis Open Source Streams, entry IDs, ordered reads, consumer groups, Pending Entries List (PEL), acknowledgements, redelivery, duplicates, and Java business processing design. Belongs to module `DATABASE_ENGINE_KEY_VALUE_REDIS`, connecting to TTL, persistence, Redis Cluster, and performance diagnostics.

Redis Streams is a data structure storing ordered records in an event stream. Each record has a **Stream ID** and field–value pairs. Applications write events using `XADD`, read with `XREAD`, distribute work across consumers using `XREADGROUP`, and confirm completion with `XACK`.

The hard part is not command syntax—it is **end-to-end process guarantees**. A record appearing once in a Stream **does not mean** external business logic executes once. A Stream with ascending IDs **does not mean** workers finish in that order. A message delivered by Redis to a consumer **does not mean** the consumer succeeded. Ignoring these failure gaps leads to lost transactions, double charges, events lost to premature trimming, or endlessly growing Pending Entries Lists.

After this lesson, you will be able to:

- Explain ID ordering within **one Stream** and why it is not a global order across multiple Streams or business timestamps.
- Distinguish `XREAD` from `XREADGROUP`, and IDs `0`, `$`, and `>` in their proper contexts.
- Describe a message's lifecycle from `XADD` → delivery → PEL → processing → `XACK`.
- Analyze at-most-once, at-least-once, and the limits of exactly-once claims.
- Identify duplicate sources across producers, consumer retries, claims, failovers, and timeouts.
- Design idempotency keys, business transactions, pending recovery, and retention policies.
- Understand how parallel consumers affect completion order and how to preserve per-aggregate ordering.
- Structure keys, consumer groups, Redis Cluster layouts, Java Jedis code, monitoring, and hands-on verification.

## 1. Fundamental Model of Redis Streams

A Stream contains entries, each with an ID and a list of field–value pairs:

```text
orders:events (Redis Stream)

1720000000000-0  → {event_id: "evt-1", order_id: "101", type: "created"}
1720000000005-0  → {event_id: "evt-2", order_id: "102", type: "created"}
1720000000010-0  → {event_id: "evt-3", order_id: "101", type: "paid"}

          IDs increase in append order within the same Stream
```

Example on a test Redis instance:

```redis
XADD lab:streams:011:orders * event_id evt-1 order_id 101 type created
XADD lab:streams:011:orders * event_id evt-2 order_id 102 type created
XADD lab:streams:011:orders * event_id evt-3 order_id 101 type paid
XRANGE lab:streams:011:orders - +
XLEN lab:streams:011:orders
```

`*` tells Redis to auto-generate an ID for the new entry. `XRANGE key - +` returns entries from start to end in ascending ID order; `XLEN` returns the number of entries currently retained in the Stream at read time.

**Distinguishing three identifiers:**

| Identifier | Example | Purpose |
| --- | --- | --- |
| Stream Redis key | `orders:events` | Selects the data stream |
| Stream entry ID | `1720000000010-0` | Locates and orders an entry within one Stream |
| Business event ID | `evt-3` | Logical event identifier to prevent duplicate processing across retries/replays |

Do not swap them interchangeably. One `event_id` can be written twice by a producer and receive **two different Stream IDs**. Conversely, a Stream ID identifies a Stream entry without carrying "business logic processed" semantics.

### 1.1. How Do Streams Differ from Lists and Pub/Sub?

| Aspect | Redis Streams | Redis List | Redis Pub/Sub |
| --- | --- | --- | --- |
| Retains records under key | Yes, until trimmed/deleted/expired | Yes, per List elements | Normally stores no message history |
| Entry identifier | Built-in Stream ID | No built-in entry ID | No Stream ID |
| History replay | `XRANGE`/`XREAD` | Application-designed | Offline subscribers miss old messages |
| Work distribution to consumers | Consumer groups, PEL | Workers coordinate List/`BLMOVE`/ACK themselves | Broadcasts to connected subscribers |
| Completion acknowledgement | `XACK` per consumer group | Application-designed | No Streams-style historical ACK |
| Recovering un-ACKed messages | `XPENDING`, `XCLAIM`, `XAUTOCLAIM` | Requires custom processing lists/leases | No equivalent pending backlog |

Streams suit event processing and jobs **requiring replay, pending tracking, and recovery**. Still, consumer groups do not remove the need for idempotency and an authoritative data store.

## 2. Stream IDs and Ordering: Where Do Guarantees Hold?

Standard IDs take the form:

```text
<milliseconds>-<sequence>
example: 1720000000000-0
```

The first part usually ties to a millisecond timestamp, and the second is a sequence distinguishing entries with the same timestamp. Redis guarantees newly added entry IDs **increase within the same Stream**. With `XADD ... *`, the server generates IDs adhering to that monotonic progression.

An entry with a larger ID was **appended after** one with a smaller ID in that Stream. This **does not prove** the business event happened later: an earlier event on another system may simply have experienced higher network latency.

### 2.1. Append Order Differs from Event Time

```text
Payment source:
  event A happened at 10:00:01
  event B happened at 10:00:02

Network arrival:
  B reaches Redis at 10:00:03  → lower Stream ID
  A reaches Redis at 10:00:05  → higher Stream ID
```

Redis reflects only **arrival/append order into the stream**. If business state demands "B is newer than A", rely on `event_time`, source sequence/version numbers, and rules for handling out-of-order events.

Example field layout:

```redis
XADD lab:streams:011:orders * event_id evt-4 order_id 101 version 4 event_time 2026-11-29T08:00:00Z type shipped
```

`version` and `event_time` are **application-managed metadata**; Redis does not validate their correctness.

### 2.2. Increasing IDs Are Not an Absolute Trusted Timestamp

Redis allows producers to pass explicit IDs in some workflows provided they satisfy increasing-order rules; if a new ID is not greater than the last ID written, `XADD` rejects it. With auto-generated IDs, avoid using the ID's millisecond value as the sole authority for business event audits, device clocks, or cross-datacenter global ordering.

**There is no total order across two separate Streams**:

```text
orders:tenant42
orders:tenant43
```

Even if two entries share the same millisecond component, Redis provides no automatic global business ordering across independent streams.

### 2.3. XRANGE, XREVRANGE, and XREAD

```redis
XRANGE lab:streams:011:orders - + COUNT 3
XREVRANGE lab:streams:011:orders + - COUNT 3
XREAD COUNT 3 STREAMS lab:streams:011:orders 0-0
```

- `XRANGE` scans in **ascending** ID order.
- `XREVRANGE` scans in **descending** ID order.
- `XREAD ... 0-0` reads entries with IDs **greater than** `0-0`, starting from retained history.
- `XREAD` creates no PEL and takes no `XACK`; clients must save their own checkpoints to resume read progress.

If an `XREAD` consumer processes items and stores its offset only in RAM, after a restart it cannot know how far it read. Checkpointing before or after side effects creates the same loss/duplication trade-offs as consumer groups.

## 3. XREAD and XREADGROUP Have Different Semantics

`XREAD` fits when the application manages read offsets itself or multiple independent readers want to observe one Stream. `XREADGROUP` is for consumer groups: consumers in the same group split incoming entries while Redis tracks delivered, unacknowledged entries in the **Pending Entries List (PEL)**.

| Question | `XREAD` | `XREADGROUP` |
| --- | --- | --- |
| Needs a consumer group? | No | Yes |
| Does Redis track per-group pending? | No | Yes, unless using `NOACK` |
| Supports `XACK`? | No group PEL from this read mode | Yes |
| Who saves the read offset? | Application chooses ID/checkpoint | Redis keeps group `last-delivered` and PEL state |
| Adding another reader | Can independently read the same data | Consumers in the same group split newly delivered entries |
| Recovering a failed consumer's messages | Application builds custom logic | `XPENDING`, `XCLAIM`, `XAUTOCLAIM` |

A consumer group is **not** a separate copy of the Stream. Multiple groups share **the exact same entry data** while keeping **independent delivery progress and PELs**. One entry can be delivered to a consumer in group A and another consumer in group B because they are two logical subscriptions.

### 3.1. Creating a Group: `0` or `$`?

On test Redis:

```redis
XGROUP CREATE lab:streams:011:queue workers 0 MKSTREAM
```

- `0` (or `0-0`) starts the group before existing entries so it can consume retained backlog.
- `$` selects **only entries added after group creation**; pre-existing entries are treated as already passed.
- `MKSTREAM` creates an empty Stream if the key does not exist.

Running create for the same group twice returns `BUSYGROUP`; that signals the group already exists, not a reason to destroy and recreate it in production.

**Choosing the initial marker affects which data gets processed.** For financial events requiring processing from the start, creating a group at `$` skips existing backlog that the service expected to handle.

## 4. Receiving New Entries with XREADGROUP

Typical syntax:

```redis
XREADGROUP GROUP group consumer
  [COUNT count] [BLOCK milliseconds] [NOACK]
  STREAMS key >
```

In Redis CLI, on a single line:

```redis
XREADGROUP GROUP workers worker-a COUNT 2 BLOCK 5000 STREAMS lab:streams:011:queue >
```

Component meanings:

- `workers`: existing consumer group name.
- `worker-a`: consumer identity in the group; keep stable across an instance's lifecycle if tracking ownership.
- `COUNT 2`: requests at most two entries per read, not a guaranteed count.
- `BLOCK 5000`: waits up to roughly 5000 ms if no matching new entries exist.
- `STREAMS key >`: requests entries **never yet delivered to any consumer in this group**.

`>` carries **special semantics in `XREADGROUP`**. Never treat it as an ordinary Stream ID or use it expecting to "re-read every entry".

### 4.1. Multiple Consumers in a Group Split New Entries

Suppose four new entries sit in the queue:

```text
e1, e2, e3, e4
```

Two consumers call `XREADGROUP GROUP workers worker-a ... >` and `worker-b ... >`. Redis may hand e1/e3 to A and e2/e4 to B depending on request order, `COUNT`, and timing. Never **assume** one worker always gets even IDs and the other odd IDs.

Within one reply, entries arrive in Stream ID order. Because workers run concurrently, **side-effect completion order need not match ID order**. If e1 takes 10 seconds and e2 takes 100 ms, e2 can be ACKed before e1.

### 4.2. `NOACK` Changes Delivery Guarantees

`XREADGROUP ... NOACK ... >` skips adding delivered entries to the PEL for `XACK`. This lowers tracking overhead at the cost of sacrificing group pending recovery for those entries.

Never add `NOACK` just to chase throughput on workloads needing reliable retries. Use it only when the application accepts dropping entries on certain failures and does not need Redis pending tracking.

### 4.3. BLOCK Is Message Wait Time, Not Business Timeout

`BLOCK 5000` is in **milliseconds**, unlike List blocking commands that take seconds. `BLOCK 0` waits indefinitely, holding synchronous connections while waiting.

With Java Jedis, command/socket timeouts must **accommodate the `BLOCK` window**. If Redis waits 5 seconds while the client times out at 1 second, workers raise errors even though Redis is simply waiting normally.

## 5. Pending Entries List: Delivered Yet Un-ACKed Messages

When a consumer receives a new entry via `XREADGROUP` (without `NOACK`), Redis tracks its pending state in the group's **PEL**. A pending entry holds metadata including ID, owning consumer, idle duration, and delivery count.

```text
Stream:         e1  e2  e3  e4
Group workers:
  worker-a     pending: e1, e3
  worker-b     pending: e2
  undelivered  e4
```

The PEL answers "which messages were delivered yet remain unacknowledged?", not "which messages are definitely still running" or "which messages definitely failed".

### 5.1. XPENDING Inspects Unacknowledged Backlog

```redis
XPENDING lab:streams:011:queue workers
XPENDING lab:streams:011:queue workers - + 10
```

Summary form reports total pending, min/max IDs, and counts per consumer. Detailed form lists pending entries in the ID range along with consumer, idle time, and delivery count.

A large pending count has multiple possible causes:

- Workers pulled many entries and are executing slow tasks.
- Workers crashed after reading but before `XACK`.
- Downstream dependencies are failing, preventing workers from finishing.
- Worker logic forgot to ACK after finishing.
- Retention/trimming left pending references without payloads.
- Too few workers or handlers are slower than producer rate.

Inspecting `XPENDING` count alone is not enough; check **pending age**, retry counts, throughput, and business errors.

### 5.2. XACK Acknowledges Only Within One Consumer Group

Once processing succeeds:

```redis
XACK lab:streams:011:queue workers 1720000000000-0
```

The ID above is **illustrative only**. In actual practice, use the Stream ID returned by `XADD` or `XREADGROUP` on your instance.

`XACK` deletes the pending reference for that ID in **that group**, returning how many entries were ACKed. It **does not delete the record from the Stream**, does not ACK for other groups, and does not substitute for external database commits.

An `XACK` returning `0` means the ID was not pending in that group at call time (already ACKed, never delivered, wrong group/key, or state changed). Never assume `0` always means a network failure; evaluate against application state and policies.

### 5.3. ACK Order Need Not Match Stream Order

```text
Stream:              e1 < e2 < e3
worker-a gets e1, slow processing
worker-b gets e2, fast processing → XACK e2
worker-a finishes e1 later → XACK e1
```

Redis keeps entries ordered by ID, yet **ACKs and side effects happened out of e1, e2 order**. When an order must transition through states strictly sequentially, enforce ordering by `order_id` and version, or route each aggregate to a single sequential worker lane.

## 6. Re-Reading a Consumer's Own Pending Entries

A consumer uses `XREADGROUP ... >` to fetch entries never previously delivered in the group. It **does not automatically re-receive its own old pending entries** after restarting.

To read a consumer's pending history, pass an ID such as `0`:

```redis
XREADGROUP GROUP workers worker-a COUNT 10 STREAMS lab:streams:011:queue 0
```

In `XREADGROUP`, ID `0` reads **pending entries owned by that consumer** with IDs greater than the supplied marker, unlike `>`, which reads undelivered group entries.

Simple recovery pattern:

1. When restarting with the **same consumer name**, drain own pending entries from ID `0` in bounded batches.
2. Process/reconcile those entries and `XACK` once side effects are confirmed.
3. Then switch to reading `>` for new entries.
4. If the old worker is permanently gone or ownership must move, use `XCLAIM`/`XAUTOCLAIM` instead of expecting a new consumer name to see the old worker's pending items.

**Do not pass `BLOCK` expecting Redis to wait while reading pending history via old IDs.** When the ID is anything other than `>`, pending-history mode does not block for new entries like `>` does.

## 7. When Are Messages Delivered Multiple Times?

Common sources of duplication:

| Source | Sequence | Duplication Type |
| --- | --- | --- |
| Producer timeout after `XADD` | Redis appended entry, producer missed ID, producer retries | Two Stream IDs for one logical event |
| Consumer crash before `XACK` | Side effect may have finished, PEL retains entry | Same Stream ID redelivered |
| Claimed by another consumer | New worker claims old worker's pending entry | Same Stream ID changes owner |
| ACK timeout | Redis may or may not have ACKed; client uncertain | Uncertain confirmation from client view |
| Upstream retries | HTTP/Kafka invokes producer multiple times for one request | Multiple duplicate logical entries |
| Intentional replay | Re-reading history or creating another group | Same business event reprocessed |

Therefore distinguish:

- **Duplicate entry:** multiple Stream records with distinct IDs sharing the same `event_id`.
- **Duplicate delivery:** the same Stream ID delivered again within a group because it remained un-ACKed.
- **Duplicate side effect:** external business logic executing twice—what must be prevented in billing, transfers, inventory deductions, and emails.

A system can experience duplicate deliveries while preventing duplicate side effects via idempotency. That is the practical design goal for most workloads.

### 7.1. Producer `XADD *` Does Not Prevent Duplicate Writes

Suppose:

```redis
XADD lab:streams:011:ingest * event_id evt-100 type paid order_id 77
XADD lab:streams:011:ingest * event_id evt-100 type paid order_id 77
```

Two successful calls generate **two different Stream IDs** despite identical `event_id`. Redis does not treat `event_id` as a unique key or reject duplicate payloads.

Never use an auto-generated Stream ID as your sole business idempotency key if producers can emit two Stream entries for the same event. Use a stable source identifier such as `payment_event_id`, `order_version`, or a scoped request ID with an appropriate lifetime.

### 7.2. Explicit IDs Are Not a General Deduplication Mechanism

`XADD key some-id ...` lets you supply explicit Stream IDs, subject to strictly increasing order. If a producer retries an already written ID, Redis rejects it because it is not greater than the last ID; if multiple independent producers send non-increasing IDs, valid events get rejected too.

So do not encode an arbitrary `event_id` into the Stream ID and claim that prevents duplicates across multiple producers. Most systems require **explicit business IDs and idempotency checks in the target business store**.

## 8. At-Most-Once, At-Least-Once, and Exactly-Once

These three terms describe **guarantees of an entire workflow**, not automatic properties of individual commands.

| Semantics | Goal | Trade-off and Example |
| --- | --- | --- |
| **At-most-once** | A message is never processed more than once in the chosen model | Processing can be lost on failure before completion |
| **At-least-once** | With retries and retained data, keep trying until processed | Redeliveries can repeat side effects unless idempotent |
| **Exactly-once effect** | Each business event applies its effect exactly once | Requires scoped transactions/idempotency; does not come automatically from Streams |

### 8.1. ACKing Before Processing: At-Most-Once Risk

```text
Receive entry e1
XACK e1 succeeds
Application crashes
Business logic never ran for e1
```

Redis removed `e1` from the group's PEL; normal pending recovery will not see `e1`. Without another recovery mechanism, **the business effect is lost**.

Some non-critical telemetry or notification pipelines tolerate this. Never use it for high-reliability jobs without proof of completion.

### 8.2. ACKing After Processing: Foundation of At-Least-Once

```text
Receive entry e1
Commit business write to DB successfully
Application crashes before XACK
Recovery claims e1 and runs again
```

ACKing afterward avoids skipping items at the risk of **running twice**. For monetary transactions, crediting an account a second time breaks correctness even though Redis worked properly.

Achieving reliable at-least-once requires:
- Retaining entries long enough; never trim while retries are needed.
- Detecting overdue pending items and claiming/retrying carefully.
- Marking completion via `XACK` **after** side effects are safe.
- Capping retries/backoff and routing unprocessable items to a dead-letter store.
- Surviving worker disconnects/failovers with proper persistence/backups.
- Implementing **idempotency** so retries do not multiply business mutations.

Simply calling `XREADGROUP` does not automatically give at-least-once. If an application never runs recovery, pending entries on dead consumers sit stranded forever.

### 8.3. Exactly-Once Delivery Differs from Exactly-Once Business Effect

Saying "Redis Streams supports exactly-once" is misleading. Redis keeps the PEL and `XACK`, yet does not span transactions across PostgreSQL, Kafka, third-party payment gateways, or email providers. You cannot conclude from `XACK` that an external action happened once.

A more accurate statement:

> Streams can support **at-least-once processing** when the application implements redelivery; **exactly-once business effects** must be engineered with idempotency, conditional updates, or transactions where business state is stored.

## 9. Designing Idempotency at the Business Store

A message can carry:

```text
event_id = "evt-payment-981"
order_id = "981"
type = "payment_confirmed"
version = "7"
```

Suppose the consumer updates a PostgreSQL database. A common approach creates an applied-events table with a **unique constraint**:

```sql
CREATE TABLE processed_events (
    consumer_scope TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_scope, event_id)
);
```

When processing a message:

1. Start a database transaction.
2. Attempt to insert `(consumer_scope, event_id)` into `processed_events`.
3. If it **already exists**, skip re-applying the business mutation.
4. If **newly inserted**, perform the business update in the **same transaction**.
5. Commit successfully.
6. Only then call `XACK` in Redis.

Illustrative SQL for recording the marker:

```sql
INSERT INTO processed_events (consumer_scope, event_id)
VALUES ('billing-v1', 'evt-payment-981')
ON CONFLICT DO NOTHING
RETURNING event_id;
```

In production code, apply the DB side effect only when the statement returns a row, and keep both the insert and the side effect inside the **same transaction**. On rollback, both the dedup record and business mutation roll back together.

### 9.1. Crash State Matrix

| Failure Point | Redis PEL | Database | Safe Behavior on Retry |
| --- | --- | --- | --- |
| Before transaction | Still pending | Unchanged | Process for the first time |
| Inside transaction, pre-commit | Still pending | Rolled back | Retry |
| After commit, before `XACK` | Still pending | Event ID recorded | Skip side effect, ACK |
| After `XACK` | Gone from group PEL | Event processed | No PEL retry needed for this message |
| Producer writes duplicate logical event as two Stream IDs | Two entries may deliver | Unique key protects `event_id` | First executes work; second deduplicates and ACKs |

This provides **exactly-once effects within the scope protected by the database transaction**, without magically covering unrelated external services.

### 9.2. When Side Effects Are External HTTP / Email / Payment Calls

A SQL transaction cannot automatically wrap an external HTTP call. Check:
- Does the target service support an **idempotency key**?
- Can you store an outbound job row in the DB and dispatch via an outbox worker?
- If HTTP times out while the remote server succeeded, how do you query status or reconcile?
- When permanently failing, where does the message go and who intervenes?
- How long must idempotency records live compared to message redelivery windows?

In payment systems, **never** blindly "charge again" simply because Redis missed an `XACK`.

## 10. XCLAIM and XAUTOCLAIM: Reassigning Pending Items from Failed Consumers

A consumer can receive an entry and vanish. Redis does not know if business logic finished; the entry stays in the PEL. Another consumer can **claim** entries meeting the idle requirement to resume work.

### 10.1. XCLAIM for Known IDs

```redis
XCLAIM lab:streams:011:queue workers worker-b 60000 1720000000000-0
```

Where:

- `workers` is the group.
- `worker-b` is the new consumer taking ownership.
- `60000` is the **`min-idle-time` in milliseconds**.
- The final ID is the pending entry to claim.

Only if the entry meets eligibility rules does PEL ownership transfer. The command reply is not a business confirmation. For nonexistent IDs or entries under the idle threshold, the reply omits them.

`XCLAIM` fits when the app already identified target IDs, such as from `XPENDING`. When pending backlogs are huge, enumerating IDs manually gets cumbersome.

### 10.2. XAUTOCLAIM Automatically Scans and Claims Idle Entries

Redis 6.2 added `XAUTOCLAIM`:

```redis
XAUTOCLAIM lab:streams:011:queue workers worker-b 60000 0-0 COUNT 10
```

The command starts scanning the PEL from `0-0`, attempting to transfer entries idle for **at least 60000 ms** to `worker-b`, capped by `COUNT`. The result includes a **continuation cursor**, claimed entries, and on newer Redis versions a list of pending IDs cleaned up because their payloads vanished. Output shapes vary by version, so verify documentation for your exact client and server.

Key points:

- `XAUTOCLAIM` **is not a blocking wait command**; schedule calls with appropriate backoff.
- Scanning the PEL does not guarantee all eligible entries are claimed in **one** call, especially on large PELs.
- Pass back the returned cursor to keep scanning; once it returns to `0-0`, start the next pass after an interval.
- Claiming updates ownership and resets idle time; if the old worker is still running, **both workers can execute duplicate side effects**.
- Set idle thresholds from real processing times, never ridiculously low just to shrink pending numbers fast.

### 10.3. Idle Time Does Not Prove a Worker Died

`XPENDING` tracks time since the last delivery, not an automatic per-job business heartbeat. A legitimate 5-minute job can be claimed after 1 minute if recovery uses too short a threshold. Both the original worker and the new worker finish → **duplicate execution**.

Design safeguards:
- Idle threshold larger than normal processing duration, or lease renewal with heartbeats.
- Bounded attempts and exponential backoff.
- Versioned ownership/leases or fencing tokens when downstream supports them.
- Idempotency where side effects are persisted.
- Separation of legitimately slow tasks from genuinely dead jobs.

`XAUTOCLAIM` assists recovery operations; **it does not replace** concurrency control and idempotency.

## 11. Ordering with Multiple Consumers, Claims, and Retries

Inside one Stream, Redis orders entries by increasing ID. However:

```text
Stream:    e1 ---- e2 ---- e3 ---- e4
               (ascending IDs)

worker-a: gets e1 → runs 10 s → XACK e1
worker-b: gets e2 → runs 0.1 s → XACK e2
worker-c: gets e3 → crashes → e3 pending
worker-b: gets e4 → runs 0.2 s → XACK e4
recovery:  claims e3 after 60 s → XACK e3
```

**Completion order** is e2, e4, e1, e3—not e1, e2, e3, e4. For independent messages (e.g., emails to separate users), this is fine. For `order_created → payment_authorized → order_shipped` on one order, out-of-order execution corrupts state.

### 11.1. Preserving Order per Aggregate

Options include:

1. **Single sequential consumer per stream**: simple, though limits parallelism; must handle crashes/restarts.
2. **Partition by aggregate ID**: events sharing an `order_id` map consistently to one partition/Stream processed sequentially.
3. **Database version/sequence checks**: apply an event only if its version is the expected next value; early events wait or retry cleanly.
4. **Per-entity actor/mailbox**: ensures at most one worker mutates a given aggregate at a time within managed scope.
5. **Idempotent state machine**: reject invalid state transitions instead of trusting delivery order blindly.

When partitioning, account for **hot aggregates**, Stream key count, memory/consumer-group overhead, and resharding strategies. Avoid unbounded per-entity Streams without lifecycle/retention cleanup.

### 11.2. Where Do Guarantees Apply?

| Layer | Ordering Available | Not Guaranteed Automatically |
| --- | --- | --- |
| Redis Stream key | Monotonic IDs in append order | Business event-time order across systems |
| Single `XRANGE` call | Ordered results within range | Consistent snapshot with external DBs |
| Consumer group | New-entry delivery and group PEL | Parallel completion in exact ID order |
| Multiple Streams in Cluster | Per-Stream independent order | Global order across nodes |
| Entity-versioned DB transaction | Protects state transition sequence | External non-idempotent API side effects |

**State business contracts precisely:** "events for a given `order_id` must apply sequentially by version" is accurate; "the system uses Streams so everything is ordered" is not.

## 12. Choosing Replay Points, Multiple Groups, and Fan-Out

### 12.1. Replaying to Rebuild a Read Model

A service can re-read a Stream from older IDs to rebuild a read model:

```redis
XRANGE lab:streams:011:orders - + COUNT 100
```

Or create a new consumer group at `0` to process history from the beginning:

```redis
XGROUP CREATE lab:streams:011:orders rebuild-v1 0
```

Only rely on this within retention limits: entries trimmed or deleted **no longer have payloads** to replay, even for a new group starting at `0`.

### 12.2. Independent Delivery Positions per Consumer Group

```text
Stream orders:events
 ├── group billing  → consumers billing-1, billing-2
 ├── group audit    → consumer audit-1
 └── group search   → consumers indexer-1, indexer-2
```

Each group can receive and ACK entries independently. This supports functional fan-out (billing, audit, search indexing), requiring retention sized for the **slowest group still needing payloads**.

Trimming entries too early can prevent a lagging group from ever reading them.

### 12.3. Do Not Treat Consumer Groups as Access Control

Consumer groups track consumption progress; they are not authorization boundaries. Services still need Redis ACLs, network/TLS encryption, tenant isolation, and key governance. Any client permitted to read the Stream can still inspect sensitive fields unless access is restricted.

## 13. Retention and Trimming Can Break Redelivery

Redis Streams can cap entry counts:

```redis
XADD lab:streams:011:rolling MAXLEN ~ 10000 * event_id evt-1001 type ping
XTRIM lab:streams:011:rolling MAXLEN ~ 10000
```

`MAXLEN ~` performs **approximate** trimming to lower trimming overhead without promising exact length 10,000 at every moment. `XLEN` reflects currently retained entries.

Separate these mechanisms:

- **ACK:** confirms processing in a consumer group, shrinking that group's PEL.
- **Trim:** removes payloads/entries from the Stream for retention management.
- **Delete:** removes specific entries by ID.
- **Expire key:** expires **the entire Stream key**, losing all entries and key-attached state.

**ACK does not auto-delete Stream entries.** Conversely, **trim/delete does not imply all groups ACKed**. Depending on Redis version and PEL-reference modes, deleting payloads while pending entries remain can leave dangling pending state without data for recovery. Redis 8.2+ adds advanced reference-control options; verify exact per-command semantics for your target version before using them.

### 13.1. Retention Must Exceed Retry and Replay Windows

For instance:
- Workers occasionally run 30 minutes.
- Outages can last 4 hours.
- Audit groups may need 2 days of replay.
- Producers emit 50,000 events/hour.

A `MAXLEN 1000` cap clearly breaks a 2-day retention requirement. Size retention from **duration, write rate, group count, worst-case lag, and replay targets** rather than arbitrary round numbers.

### 13.2. MINID and Time-Based Retention

`XTRIM ... MINID ...` trims entries by ID cutoff, useful when auto-generated IDs track append time closely. Still, **IDs are not business time**; late-arriving source events get fresh IDs. True event-time retention requires extra metadata and storage policies beyond basic ID trimming.

### 13.3. Never Delete the Whole Stream Just to Reset a Broken Consumer

`DEL stream-key` or `UNLINK stream-key` wipes **the entire stream**, not just one consumer's state. In production, never "clear the PEL" by deleting the key when other groups or backlogs exist. Use scoped group admin commands and verify consequences first.

## 14. Durability: Successful ACK Does Not Guarantee Safe Persistence Everywhere

Redis supports RDB/AOF persistence and replication depending on configuration. Failure scenario:

```text
Producer XADD → Redis returns ID
Primary has not yet synced/replicated per requirements
Primary fails
Entry may be missing after failover or restart
```

Similarly, an `XACK` is a group state change subject to persistence constraints. Never treat "received a Redis Stream ID" as proof data sits durably across multiple replicas.

Decide upfront:
- Is `appendonly` enabled, and with what fsync policy?
- Are replicas deployed, and what are replication lag and failover mechanics?
- How much un-replicated/un-synced data can be tolerated on crash?
- Should events persist in a durable database/outbox before publishing?
- How will backups, disaster recovery, and replay verification work?

Commands like `WAIT` or other Redis durability controls improve guarantees under specific conditions and versions, yet must not be treated as absolute distributed transactions or zero-loss promises across all failure modes.

## 15. Redis Cluster: Multiple Streams and Hash-Slot Constraints

One Stream is one Redis key. In Redis Cluster, each key belongs to one **hash slot** at a time. Entries within a single Stream do not spread automatically across Redis nodes.

```text
events:orders:{tenant42}   → one slot
events:orders:{tenant43}   → another slot, possibly on another node
events:payments:{tenant42} → same slot as tenant42 via shared hash tag
```

Routing all system traffic through one hot Stream caps throughput to a single node regardless of cluster size.

### 15.1. Single-Stream vs. Multi-Stream Reads

`XREADGROUP GROUP group consumer STREAMS one-stream >` touches one Stream, which cluster-aware clients route to that key's node. Reading **multiple Stream keys in one command** on standard Cluster normally requires all keys to share **the same hash slot**.

```redis
XREAD COUNT 10 STREAMS events:{tenant42}:orders events:{tenant42}:payments 0-0 0-0
```

The `{tenant42}` hash tag co-locates both keys in one slot, though grouping huge tenants onto one slot creates hotspots.

When keys live in different slots, applications can issue **separate calls** and merge results, keeping in mind there is no atomic cross-node read or global order across them.

### 15.2. Partitioning by Aggregate ID

One strategy routes events by `hash(order_id) % N`, each partition using a Stream:

```text
events:orders:partition:0
events:orders:partition:1
events:orders:partition:2
...
```

Ensure every event for a given order routes consistently to the same partition during an epoch. Because **changing `N`** alters the mapping and could route successive events for one order to different partitions, plan migrations or versioned partition mappings.

Running consumer groups per partition scales parallelism while preserving sequential order within each partition and enforcing per-aggregate versioning at the authoritative store.

## 16. Java Jedis: Reading, Processing, and ACKing at the Right Time

This example uses modern Jedis Streams APIs (`StreamEntryID`, `XReadGroupParams`, `StreamEntry`). **Overload names and return types can vary across Jedis versions**, so verify against your pinned dependency; this illustrates the processing flow on standalone test Redis.

```java
import java.util.List;
import java.util.Map;
import java.util.Map.Entry;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.StreamEntryID;
import redis.clients.jedis.params.XReadGroupParams;
import redis.clients.jedis.resps.StreamEntry;

public final class OrdersConsumer {
    private static final String STREAM = "orders:{tenant42}:events";
    private static final String GROUP = "billing";
    private static final String CONSUMER = "billing-worker-1";

    private final JedisPool pool;
    private final BillingService billingService;

    public OrdersConsumer(JedisPool pool, BillingService billingService) {
        this.pool = pool;
        this.billingService = billingService;
    }

    public void pollOnce() {
        // Connection can be held up to 2000 ms during BLOCK.
        try (Jedis jedis = pool.getResource()) {
            XReadGroupParams params = XReadGroupParams.xReadGroupParams()
                    .count(10)
                    .block(2000);

            List<Entry<String, List<StreamEntry>>> batches = jedis.xreadGroup(
                    GROUP,
                    CONSUMER,
                    params,
                    Map.of(STREAM, StreamEntryID.UNRECEIVED_ENTRY)
            );

            if (batches == null || batches.isEmpty()) {
                return; // No new entries during wait window.
            }

            for (Entry<String, List<StreamEntry>> streamBatch : batches) {
                for (StreamEntry entry : streamBatch.getValue()) {
                    String eventId = entry.getFields().get("event_id");
                    if (eventId == null || eventId.isBlank()) {
                        // Poison message handling policy must be explicit.
                        // Do not silently ACK critical malformed data.
                        throw new IllegalArgumentException("Missing event_id");
                    }

                    // This method MUST enforce idempotency at the source DB.
                    billingService.applyIdempotently(eventId, entry.getFields());

                    // ACK only after the business transaction commits.
                    jedis.xack(STREAM, GROUP, entry.getID());
                }
            }
        }
    }

    public interface BillingService {
        void applyIdempotently(String eventId, Map<String, String> fields);
    }
}
```

This snippet assumes the group was already created administratively. `Map.of(STREAM, StreamEntryID.UNRECEIVED_ENTRY)` corresponds to `>` in many Jedis versions; verify your exact Jedis release. **Never catch exceptions and ACK unconditionally.**

### 16.1. Why This Example Is Not Production-Ready Yet

- Lacks a controlled loop for shutdown, health checks, and consumer-name lifecycle.
- Lacks recovery of the existing PEL or `XAUTOCLAIM` calls.
- Lacks retry caps, permanent failure classification, and dead-letter routing.
- Lacks latency, queue lag, duplicate, and event freshness metrics.
- Lacks external transaction or distributed tracing integration.
- Does not address Redis Cluster redirects, failovers, or ambiguous timeouts.
- If one entry in a batch fails before ACK, subsequent entries remain unhandled; define continuation or poison-message isolation.
- Sharing a blocking Jedis pool with HTTP endpoints causes contention unless pool capacity and connections are separated.

For critical workloads, structure workers clearly: **read new → validate → idempotent transaction → ACK**, paired with a **separate recovery loop** for aged pending items.

### 16.2. Java Producer and Timeout Risks

A producer writing event fields:

```java
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.StreamEntryID;

public final class EventPublisher {
    private final JedisPool pool;

    public EventPublisher(JedisPool pool) {
        this.pool = pool;
    }

    public StreamEntryID publish(String eventId, String orderId, String type) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.xadd(
                "orders:{tenant42}:events",
                StreamEntryID.NEW_ENTRY,
                Map.of(
                    "event_id", eventId,
                    "order_id", orderId,
                    "type", type
                )
            );
        }
    }
}
```

If the client times out after `XADD` before receiving the Stream ID, the producer **cannot tell** whether Redis appended the entry. Unconditional retries can append two entries with different IDs sharing the same `event_id`. Keep `event_id` stable and enforce deduplication/transactions at the consumer.

## 17. Monitoring Ordering, Pending, Retries, and Backlog

A Streams system needs visibility into both Stream storage and per-group processing progress.

| Question | Command / Metric | What to Understand |
| --- | --- | --- |
| How many entries remain in Stream? | `XLEN key` | Retained count only, not group backlog |
| Stream boundary IDs and general info? | `XINFO STREAM key` | Stream metadata |
| What groups exist, pending/lag counts? | `XINFO GROUPS key` | `lag` is conditional; may be unavailable/null in some states |
| Which consumers hold pending entries? | `XINFO CONSUMERS key group` | Pending count, idle time, and consumer status |
| Specific pending items and delivery counts? | `XPENDING key group - + 20` | Retry hints and pending ages |
| How fast are new messages added? | `INFO commandstats`, producer metrics | `XLEN` can stay flat due to trimming despite high write rates |
| Which commands cause latency? | `SLOWLOG GET`, Java p95/p99 | Slowlog excludes full network time |
| Were unprocessed entries trimmed? | Retention/recovery metrics, reconciliation | Alert before payloads disappear |
| Any duplicate side effects? | Unique constraint violations / idempotency hits | Business source of truth |
| Is recovery effective? | Claimed count, idle age, dead-letter rate | Shrinking pending does not always mean success |

Example on test Redis:

```redis
XLEN lab:streams:011:queue
XINFO STREAM lab:streams:011:queue
XINFO GROUPS lab:streams:011:queue
XINFO CONSUMERS lab:streams:011:queue workers
XPENDING lab:streams:011:queue workers
XPENDING lab:streams:011:queue workers - + 10
INFO commandstats
SLOWLOG GET 10
```

**Never treat `XLEN` as unprocessed queue depth.** ACKed entries can stay in the Stream; trimmed pending items may keep references depending on version/policy. Assess backlog by combining group lag, pending counts, retention, and business checkpoints.

### 17.1. When to Alert?

Trigger alerts on thresholds calibrated by measurement:

- Pending count grows steadily despite stable producer rate.
- Pending age exceeds max processing SLO.
- Redelivery counts climb rapidly.
- Consumers stop ACKing while entries keep getting delivered.
- Latency from `event_time` to business commit exceeds SLO.
- Retention is about to trim IDs not yet handled by the slowest group.
- Dead-letter volume spikes or schema-version errors appear.
- Redis memory, AOF/replication lag, network errors, or connection pool exhaustion cross thresholds.

Avoid paging solely because a few entries are briefly pending during normal execution.

## 18. Practice Lab: Ordering, Pending, Claiming, and ACKing

**Prerequisites:** standalone Redis 6.2+ for learning. All lab keys live under `lab:streams:011:`. Never touch real data or run whole-database flush commands.

### 18.1. Create Stream and Inspect ID Order

```redis
XADD lab:streams:011:lab * event_id evt-1 entity user:1 type created
XADD lab:streams:011:lab * event_id evt-2 entity user:2 type created
XADD lab:streams:011:lab * event_id evt-3 entity user:1 type updated
XRANGE lab:streams:011:lab - +
XREVRANGE lab:streams:011:lab + -
XLEN lab:streams:011:lab
```

Record the three Stream IDs. Verify `XRANGE` goes in ascending ID order and `XREVRANGE` in descending ID order, without assuming identical timestamps.

### 18.2. Create a Group at Start and Read New Entries

```redis
XGROUP CREATE lab:streams:011:lab lesson-workers 0
XREADGROUP GROUP lesson-workers worker-a COUNT 2 STREAMS lab:streams:011:lab >
XPENDING lab:streams:011:lab lesson-workers
```

Consumer A receives up to the first two entries, and pending count increases. If `XGROUP CREATE` returns `BUSYGROUP`, the group persisted from a prior run; use a fresh test namespace or clean up **only your lesson key/group** when authorized.

### 18.3. Another Consumer Reads the Next Entry

```redis
XREADGROUP GROUP lesson-workers worker-b COUNT 10 STREAMS lab:streams:011:lab >
XPENDING lab:streams:011:lab lesson-workers - + 10
```

`worker-b` receives the third undelivered entry. Observe ownership: the first entries are pending on `worker-a`, the third on `worker-b`.

### 18.4. Re-Reading a Consumer's Own Pending Entries

```redis
XREADGROUP GROUP lesson-workers worker-a COUNT 10 STREAMS lab:streams:011:lab 0
```

This inspects `worker-a`'s own pending entries; it does not hand `worker-b`'s pending items to `worker-a`. Compare its behavior against `XREADGROUP ... >`.

### 18.5. XAUTOCLAIM in the Lab

In an **isolated test environment**, use threshold `0` to observe immediate claiming without waiting:

```redis
XAUTOCLAIM lab:streams:011:lab lesson-workers worker-recovery 0 0-0 COUNT 10
XPENDING lab:streams:011:lab lesson-workers - + 10
```

Observe the IDs whose ownership moved to `worker-recovery`. **Never use `min-idle-time = 0` in production**: the old worker may still be actively processing, causing duplicate side effects.

On newer Redis versions, `XAUTOCLAIM` includes an extra array of IDs deleted from the Stream; handle response shapes per your server version.

### 18.6. ACK with the Exact Returned Stream ID

After simulating successful processing, take a **real ID** returned by `XREADGROUP`/`XAUTOCLAIM` and run:

```redis
XACK lab:streams:011:lab lesson-workers <ID_THAT_WAS_RETURNED>
XPENDING lab:streams:011:lab lesson-workers
XRANGE lab:streams:011:lab - +
```

Replace `<ID_THAT_WAS_RETURNED>` with the actual received entry ID. `XACK` lowers pending count while `XRANGE` still shows the entry because ACK does not delete payloads.

### 18.7. Creating Duplicate Business Events

```redis
XADD lab:streams:011:duplicate * event_id evt-same type payment
XADD lab:streams:011:duplicate * event_id evt-same type payment
XLEN lab:streams:011:duplicate
XRANGE lab:streams:011:duplicate - +
```

Two entries share `event_id` yet have distinct Stream IDs. Explain why billing must deduplicate by business ID inside a transaction rather than relying solely on Stream IDs.

### 18.8. Testing Retention with MAXLEN

```redis
XADD lab:streams:011:retention MAXLEN ~ 5 * event_id evt-a
XADD lab:streams:011:retention MAXLEN ~ 5 * event_id evt-b
XADD lab:streams:011:retention MAXLEN ~ 5 * event_id evt-c
XLEN lab:streams:011:retention
```

Because `~` performs **approximate** trimming, `XLEN` may not cut strictly to 5 when you expect. When testing exact count limits, use the exact variant and understand its cost; never treat `~` as a strict hard `LIMIT`.

### 18.9. Clean Up Only Lesson Keys

```redis
UNLINK lab:streams:011:orders lab:streams:011:queue
UNLINK lab:streams:011:ingest lab:streams:011:rolling
UNLINK lab:streams:011:lab lab:streams:011:duplicate
UNLINK lab:streams:011:retention
```

Run only on a dedicated practice Redis instance. Never run `FLUSHDB`/`FLUSHALL` or delete live service Streams.

## 19. Typical Mistakes and How to Prevent Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating Stream IDs as business event timestamps | Late arrivals corrupt state updates | Use authoritative source versions/sequences and event timestamps |
| Using `XGROUP CREATE ... $` when old backlog is needed | Skips pre-existing data | Choose `0` when replaying from start |
| Calling only `XREADGROUP ... >` after restart | Fails to re-read consumer's own old pending items | Read pending ID `0` or claim |
| ACKing before business commit | Side effects can be silently lost | ACK only after transaction commits |
| Forgetting to ACK after processing | PEL grows, recovery re-runs work | Verify ACK calls and monitor pending |
| Checking only Stream ID to stop producer duplicates | Logical duplicate events still get 2 entry IDs | Use stable business event IDs |
| Retrying `XADD *` blindly on timeout | Can append duplicate entries | Use source outboxes/dedup and consumer idempotency |
| Treating claim as proof old worker died | Concurrent duplicate execution | Use leases, idempotency, and tuned idle thresholds |
| Running `XAUTOCLAIM ... 0` in production | Steals active jobs | Set safe idle thresholds with telemetry |
| Expecting parallel consumers to finish in ID order | Events for one entity apply out of order | Partitioning or versioned state machines |
| Treating `XLEN` as unprocessed job backlog | Misleads backlog tracking; ACK does not delete | Combine group lag, PEL, and retention metrics |
| Setting `MAXLEN ~` too small | Trims payloads still needed for replay | Size retention to worst-case backlog and recovery |
| Putting a hot Stream in Cluster expecting entry sharding | Bottlenecks a single node | Partition cleanly across multiple Streams |
| Reading multi-slot Streams in one Cluster `XREAD` | `CROSSSLOT` error | Co-locate slots or issue separate reads |
| Ignoring Redis persistence/failover | Recent entries/ACKs can vanish on crash | Design durability/outboxes/backups |
| Rotating random consumer names on restart without recovery | Old owners' pending items stay stranded | Use stable names or automated claim recovery |

## 20. Self-Check Questions

**Q1.** By what criterion do Redis Streams order entries? Can you prove from IDs alone that entry A's business timestamp preceded B's?

**Q2.** A producer sends the same event twice using `XADD key *`. Does Redis automatically merge two entries with the same `event_id`?

**Q3.** How does creating a group with `XGROUP CREATE key g $` differ from `... g 0` when the Stream already has backlog?

**Q4.** What does `XREADGROUP ... STREAMS key >` read? After a restart, does it automatically redeliver the old consumer's pending items?

**Q5.** Why do messages stay in the Stream after `XACK` succeeds? What additional component manages retention?

**Q6.** In a group with e1 and e2, worker A processes e1 slowly while worker B processes e2 fast. Does Redis guarantee e1's side effects finish before e2's?

**Q7.** A worker writes to the database successfully then crashes before `XACK`. What happens if the message gets claimed? How do you prevent duplicate side effects?

**Q8.** What does `XAUTOCLAIM` decide using `min-idle-time`? Why does high idle not prove the worker really died?

**Q9.** For billing transactions, should you ACK before or after committing to the database? How does an idempotency table in the same transaction help?

**Q10.** Consumer group A has ACKed while group B has not. Can you trim entries without impacting group B? What conditions apply?

**Q11.** Why does `XLEN` not equal a group's unprocessed message count? Which commands/metrics should you monitor?

**Q12.** In Redis Cluster, why can Streams in different slots not be read together in one atomic command by default? Is there a global order?

**Q13.** Is `BLOCK 5000` in `XREADGROUP` in seconds or milliseconds? What happens if the client socket timeout is shorter?

**Q14.** Does "at-least-once" mean consumer side effects happen only once? Describe the actual guarantee and application responsibilities.

**Suggested answers:** (1) Monotonic append-order IDs per Stream, not event time. (2) No, each `XADD *` creates a distinct ID. (3) `$` starts from future writes; `0` processes retained backlog. (4) `>` fetches undelivered group entries; pending requires dedicated handling. (5) ACK removes PEL references, not payloads; trimming/retention manages cleanup. (6) No, parallel execution can finish out of order. (7) It can re-run; enforce event-ID idempotency where commits happen. (8) Reassigns sufficiently idle pending items; workers may simply be slow. (9) After commit; dedup and side effect in one transaction protect correctness. (10) Trimming can lose payloads for B; retention must cover all replay groups. (11) ACKed entries stay in Stream; inspect `XPENDING`/`XINFO GROUPS` and backlog metrics. (12) Keys hash to slots and multi-key commands need same-slot; no cross-Stream total order exists. (13) Milliseconds; triggers false client timeouts. (14) No; redelivery can occur, requiring idempotency and recovery.

## References

- [Redis Streams — data model and overview](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis XADD — Stream ID creation, appending, and trimming](https://redis.io/docs/latest/commands/xadd/)
- [Redis XREAD — ID reads and blocking](https://redis.io/docs/latest/commands/xread/)
- [Redis XREADGROUP — consumer groups, ID >, pending, and NOACK](https://redis.io/docs/latest/commands/xreadgroup/)
- [Redis XGROUP CREATE — group starting position](https://redis.io/docs/latest/commands/xgroup-create/)
- [Redis XACK — acknowledging group entries](https://redis.io/docs/latest/commands/xack/)
- [Redis XPENDING — inspecting PEL delivery/idle status](https://redis.io/docs/latest/commands/xpending/)
- [Redis XCLAIM — claiming pending by ID](https://redis.io/docs/latest/commands/xclaim/)
- [Redis XAUTOCLAIM — scanning and claiming pending](https://redis.io/docs/latest/commands/xautoclaim/)
- [Redis XRANGE and XREVRANGE — scanning by Stream ID](https://redis.io/docs/latest/commands/xrange/) · [XREVRANGE](https://redis.io/docs/latest/commands/xrevrange/)
- [Redis XTRIM — managing retention](https://redis.io/docs/latest/commands/xtrim/)
- [Redis XINFO GROUPS — inspecting consumer group state](https://redis.io/docs/latest/commands/xinfo-groups/)
- [Redis XINFO CONSUMERS — inspecting consumer state](https://redis.io/docs/latest/commands/xinfo-consumers/)
- [Redis Cluster specification — hash slots and multi-key commands](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis persistence — RDB, AOF, and durability trade-offs](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)

**Remember:** Redis Streams provide **per-Stream ID ordering**, without guaranteeing all workers complete in order or providing a global business clock. Consumer groups, PEL, `XACK`, and `XAUTOCLAIM` build the foundation for recoverable delivery, yet **retries can produce duplicate deliveries**. To ensure non-duplicating business effects, you need stable event IDs, idempotency/transactions at the source of truth, post-commit ACKs, recovery loops, and retention covering failure windows; never mistake "delivered" for "completed".
