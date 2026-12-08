# XPENDING, XCLAIM, and XAUTOCLAIM in Redis Streams

In asynchronous processing systems, a consumer may read an event from **Redis Streams**, start sending an email, writing to a database, or calling an API, and then stop before confirming completion. If the system only reads new events, work already delivered yet unacknowledged can be forgotten. Redis Streams partially solve this via **consumer groups** and the **Pending Entries List (PEL)**: recording messages delivered to consumers that **have not yet been XACKed**.

The three central commands of this lesson are:

- **`XPENDING`**: inspect messages still pending, owning consumer, idle duration, and delivery count.
- **`XCLAIM`**: transfer ownership of **known message IDs** from an old consumer to a new one if the idle requirement is met.
- **`XAUTOCLAIM`**: incrementally scan the PEL and transfer ownership of eligible messages **without needing to list every ID upfront**.

They support **work recovery after failures**, yet **do not guarantee exactly-once**. Reclaiming can cause the same event to be processed multiple times; consumers, databases, and external services must enforce idempotency, retries, and ownership controls.

This lesson belongs to the **Streams** chapter of the Redis module, linking String/Hash/Set/Sorted Set/Streams concepts with key design, TTL, persistence, transactions, replication, clustering, Java clients, and performance diagnostics. CLI examples run on a dedicated practice Redis instance; before production use, define error handling and delivery contracts for your application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **`XADD` → `XREADGROUP` → PEL → `XACK`** flow of Redis Streams consumer groups.
2. Read both **forms of `XPENDING`**: summary statistics and detailed message lists.
3. Distinguish **message ID**, **consumer name**, **idle time**, **delivery count**, and data state inside the Stream.
4. Use `XCLAIM` when the message IDs requiring ownership transfer are already known.
5. Use `XAUTOCLAIM` with cursor, `COUNT`, and `JUSTID`; understand when a scan pass completes and how replies differ by Redis version.
6. Recover un-ACKed messages without confusing **claiming** with **completing work**.
7. Design timeouts, retries, dead-lettering, idempotency, and safeguards against stale workers executing duplicates.
8. Monitor the PEL, diagnose stuck messages, avoid trimming/deleting pending data, and recognize Cluster limits.

## 2. Before Claiming: Consumer Groups and the Pending Entries List

### 2.1. Components in a Processing Pipeline

Example order-processing system:

```text
Stream key: orders:events
Consumer group: shipping
Consumer A: worker-a
Consumer B: worker-b

XADD orders:events ...        -> append an entry to the Stream
XREADGROUP GROUP shipping
    worker-a ... >            -> deliver new entry to worker-a
                                 and record in shipping's PEL
XACK orders:events shipping id
                              -> remove entry from shipping's PEL
```

A **Stream entry** and an **entry in the PEL** are not two separate copies of the message.

- The Stream stores **entry contents** under a **Stream ID**, e.g. `1700000000000-0`.
- The PEL is a per-**consumer-group** metadata structure tracking IDs delivered but not yet ACKed.
- Each pending entry tracks its owning consumer, last delivery/claim timestamp, and recorded delivery count.
- One Stream can have **multiple groups**; each group has its own PEL. ACKing in group `shipping` does not automatically ACK in group `billing`.
- **`XACK` only acknowledges within the group**; it does not delete the message payload from the Stream by default.

```mermaid
flowchart LR
    Producer["Producer"] -->|"XADD"| Stream["Redis Stream<br/>orders:events"]
    Stream -->|"XREADGROUP GROUP shipping worker-a ... >"| Pending["PEL of group shipping<br/>owner = worker-a"]
    Pending -->|"XACK"| Ack["Acknowledged<br/>leaves PEL"]
    Pending -->|"XCLAIM / XAUTOCLAIM"| Reassign["PEL still pending<br/>owner = worker-b"]
    Reassign -->|"XACK after processing"| Ack
```

### 2.2. Why Do We Need a PEL?

Suppose `worker-a` received `1000-0` and called a payment API. Before sending `XACK`, the process crashed.

- The message **does not automatically return to the "new" queue** for another `XREADGROUP ... >` call.
- The PEL still records that the group delivered `1000-0` and has not acknowledged it.
- A worker must **explicitly re-read its own pending items** or **claim another consumer's pending items**.
- Redis cannot know whether the API call succeeded or failed; recovery can therefore re-run business logic.

That is why Redis Streams consumer groups are typically used to achieve **at-least-once at the application processing tier**, when the application actively recovers and only ACKs after processing succeeds. The PEL alone does not provide end-to-end guarantees when persistence, failover, or external services fail.

## 3. Distinguishing Stream Data, Pending State, and ACK

| State | What Does Redis Store? | Common Operations |
| --- | --- | --- |
| **New entry, undelivered to group** | Present in Stream; group has not delivered to a consumer | `XREADGROUP ... >` |
| **Delivered, un-ACKed** | Content in Stream; ID sits in group's PEL | `XPENDING`, `XCLAIM`, `XAUTOCLAIM` |
| **Claimed by another worker** | Still pending; owner metadata switches to new consumer | New worker processes and calls `XACK` |
| **ACKed** | ID removed from group's PEL; content may remain in Stream | `XACK` |
| **Content deleted/trimmed while pending** | PEL may still reference an ID without payload | Requires retention policies and orphan reference handling |
| **Old consumer no longer running** | PEL does not automatically infer consumer death | Monitor health/heartbeats and apply claim policies |

**Pending** does not mean "actively being processed right now". Redis only knows the message is unacknowledged; the consumer may be running slowly, waiting on a database, disconnected, or dead. Never treat an arbitrary idle value as absolute proof the old owner is no longer processing.

## 4. Setting Up a Lab Environment for the Three Commands

The commands below assume Redis 7.x+ if you want to see the three-part `XAUTOCLAIM` response. `XAUTOCLAIM` was introduced in Redis **6.2**; Redis 6.2 response format differs slightly from Redis 7+.

Run only on a **practice** Redis instance—never delete production keys. Examples use Stream `demo:streams:claim`, group `shipping`, and consumers `worker-a`, `worker-b`.

### 4.1. Create the Consumer Group

```bash
redis-cli XGROUP CREATE demo:streams:claim shipping 0 MKSTREAM
```

- `0` tells the group to start reading from the beginning of the Stream, including existing entries. Distinguish this from `$`, which sets the start at the current end and reads only future entries.
- `MKSTREAM` creates an empty Stream if the key does not exist.
- If the group already exists, the command returns `BUSYGROUP`. Do not delete an active group just to rerun an example; choose a new lab key.

### 4.2. Create Two Entries with Explicit IDs

To make tracking easy, the example intentionally uses two small IDs on a **fresh** Stream:

```bash
redis-cli XADD demo:streams:claim 1000-0 orderId 1001 status created
redis-cli XADD demo:streams:claim 1001-0 orderId 1002 status created
redis-cli XRANGE demo:streams:claim - +
```

On an empty Stream, these two increasing IDs are valid. In real applications, normally use `XADD key * ...` so Redis assigns IDs:

```text
XADD orders:events * orderId 1001 status created
```

Never hardcode `1000-0` in production code. If the key already holds a higher ID, an `XADD` with a smaller ID fails because Stream IDs must increase.

### 4.3. Worker A Receives Messages Without ACKing

```bash
redis-cli XREADGROUP GROUP shipping worker-a COUNT 2 STREAMS demo:streams:claim '>'
redis-cli XPENDING demo:streams:claim shipping
```

The `>` symbol in `XREADGROUP` means **only entries never yet delivered to the group in the new-entry read stream**. Quotes protect `>` from being parsed by the shell as output redirection.

If no other client processed them, `worker-a` gets both entries and `XPENDING` shows **2 pending**. Do not run `XACK` yet so we can continue with recovery.

## 5. `XPENDING` — Inspecting Unacknowledged Messages

`XPENDING` does not take ownership, does not ACK, and does not re-execute work. It is a **PEL observation command** for a group.

### 5.1. Summary Form: `XPENDING key group`

```bash
redis-cli XPENDING demo:streams:claim shipping
```

Sample output meaning:

```text
1) (integer) 2
2) "1000-0"
3) "1001-0"
4) 1) 1) "worker-a"
      2) "2"
```

Logical structure:

1. **Total pending count** in the group.
2. **Smallest pending ID**, if any.
3. **Largest pending ID**, if any.
4. List of **consumers with pending entries** and per-consumer pending counts.

Exact formatting differs by RESP version and CLI. When the PEL is empty, pending count is `0` and ID bounds/consumer list are empty or nil depending on protocol formatting.

**Total pending** is not the count of new messages not yet read by the group. It is the count **already delivered yet not ACKed**.

### 5.2. Detailed Form: ID, Owner, Idle, Delivery Count

Basic syntax:

```text
XPENDING key group [IDLE min-idle-time] start end count [consumer]
```

Example:

```bash
redis-cli XPENDING demo:streams:claim shipping - + 10
```

`-` and `+` specify lowest and highest IDs to inspect the whole PEL range. Each detailed row typically contains:

| Field | Meaning | Used For |
| --- | --- | --- |
| **Stream ID** | Pending entry, e.g. `1000-0` | Identifying the message to look up or claim |
| **Consumer name** | Owner currently recorded in the PEL | Knowing which worker is responsible |
| **Idle time (ms)** | Elapsed time since the most recent relevant delivery/claim | Selecting candidates stuck in processing |
| **Delivery count** | Number of deliveries/re-reads recorded by Redis | Signal for retry analysis, not exact business failure count |

Illustrative output:

```text
1) 1) "1000-0"
   2) "worker-a"
   3) (integer) 25000
   4) (integer) 1
2) 1) "1001-0"
   2) "worker-a"
   3) (integer) 24000
   4) (integer) 1
```

Both idle values are **illustrative only** and vary with execution timing. **Idle is measured in milliseconds**, not seconds.

### 5.3. Filtering Only Pending Entries Past an Idle Threshold

```bash
redis-cli XPENDING demo:streams:claim shipping IDLE 60000 - + 10
```

Filters entries idle for **at least 60,000 ms** (60 seconds) within the queried range. It still only **observes**, never claims.

To filter by consumer:

```bash
redis-cli XPENDING demo:streams:claim shipping - + 10 worker-a
```

You can paginate by ID range to audit large PELs; never assume one command should return millions of group pending entries at once.

### 5.4. Interpreting XPENDING Output Semantically

A pending entry with high idle time can be caused by:

- Consumer crashed.
- Consumer is alive and processing a **very slow** request.
- Worker is blocked on I/O/DB or backed up in an internal queue.
- Business processing finished, yet `XACK` failed to send.
- Worker failed to re-read pending entries on restart.

**Do not conclude:** "Idle ≥ 60 seconds means the job is definitely dead." Consider expected execution duration, actual timeouts, heartbeats, and application lease/ownership policies.

## 6. `XCLAIM` — Explicitly Transferring Ownership of Known IDs

Use `XCLAIM` when the application **already knows the message IDs** from `XPENDING`, logs, or an external tracker and wants to reassign entries idle long enough to another consumer.

Condensed syntax:

```text
XCLAIM key group consumer min-idle-time id [id ...]
       [IDLE milliseconds | TIME unix-time-milliseconds]
       [RETRYCOUNT count] [FORCE] [JUSTID] [LASTID id]
```

Key parts:

- `key` and `group` identify the target PEL.
- `consumer` is the **new owner**.
- `min-idle-time` is the **minimum idle threshold** in milliseconds.
- `id [id ...]` are the specific message IDs.
- By default, Redis transfers ownership only for entries that are **currently pending** and **idle enough**; ineligible messages are omitted from the result.

### 6.1. Demonstrating Transfer from worker-a to worker-b

After step 4, `1000-0` belongs to `worker-a`:

```bash
redis-cli XCLAIM demo:streams:claim shipping worker-b 0 1000-0
redis-cli XPENDING demo:streams:claim shipping - + 10
```

In the lab, `min-idle-time = 0` makes the message eligible almost immediately. After `XCLAIM` succeeds, the owner of `1000-0` becomes `worker-b`.

**In production, do not default to threshold 0.** That can steal messages from workers running normally. Choose a threshold longer than expected processing time or pair it with a designed lease/heartbeat mechanism.

### 6.2. `XCLAIM` Neither Executes Business Logic Nor ACKs

`XCLAIM` updates PEL metadata and returns claimed entries (per reply options). It **does not send emails, write databases, call APIs**, or automatically call `XACK`.

`worker-b`'s workflow after claiming:

1. Receive entries from `XCLAIM`.
2. Decode and validate payload, idempotency key, or business version.
3. Execute the work or detect that it has already been executed.
4. Call `XACK` only after meeting completion conditions.
5. If processing fails, keep pending or route to controlled retry/dead-letter handling.

### 6.3. Options Requiring Extra Caution

| Option | Meaning | Risk to Know |
| --- | --- | --- |
| `JUSTID` | Returns claimed **IDs** instead of full payloads | Must fetch payload separately if needed; does not increment delivery counter like normal claims |
| `IDLE ms` | Sets entry idle time after claim to supplied value | Can mislead subsequent reclaim logic if misused |
| `TIME unix-ms` | Sets corresponding delivery timestamp | Not meant for arbitrarily editing payload business timestamps |
| `RETRYCOUNT n` | Sets delivery counter to chosen value | Does not equal true business failure count |
| `FORCE` | Can create a pending record for an existing entry not in the PEL | Easily breaks "currently in-flight in group" semantics; rarely needed |
| `LASTID id` | Adjusts the group's last-delivered ID during claim | Alters group progress; use only when fully understanding recovery flow |

For ordinary recovery, start with **`XCLAIM key group consumer min-idle-time id`**. Never enable `FORCE` or alter `LASTID` just to "make errors go away" without proving the goal.

### 6.4. Idle Resets Upon Claim

When ownership transfers, Redis updates delivery/claim metadata, so the entry's idle time resets to near zero. Repeatedly claiming with too low a threshold causes **thrashing between multiple workers** and duplicate processing.

## 7. `XAUTOCLAIM` — Finding and Claiming Pending Entries by Cursor

`XAUTOCLAIM` is convenient when workers **do not know pending IDs ahead of time**. Redis scans the PEL by cursor, checks idle time, and claims qualifying entries.

Syntax:

```text
XAUTOCLAIM key group consumer min-idle-time start
           [COUNT count] [JUSTID]
```

- `start` is the **Stream ID cursor** to begin scanning the PEL, usually `0-0`.
- `COUNT count` caps entries claimed/returned per call (bounding internal scan work).
- `JUSTID` returns only IDs without entry contents.
- `min-idle-time` is in **milliseconds**, as in `XCLAIM`.

Example:

```bash
redis-cli XAUTOCLAIM demo:streams:claim shipping worker-c 60000 0-0 COUNT 10
```

This claims only pending entries idle for at least 60 seconds. If none qualify, it can return **no claimed entries** even when the PEL is non-empty.

### 7.1. Result Structure and Redis Versions

On Redis **7.0 and higher**, the logical response has three elements:

```text
1) next-cursor
2) entries-claimed (IDs and field/value pairs)
3) ids-of-deleted-stream-entries-cleaned-from-PEL
```

In Redis **6.2**, the first release with `XAUTOCLAIM`, the reply omits the third list of IDs deleted from the Stream.

Meaning:

- **next-cursor**: position to resume scanning the PEL.
- **entries-claimed**: messages transferred to the new owner, normally with payloads.
- **deleted IDs** (Redis 7+): IDs that still had pending metadata while **the source entry vanished** from the Stream; Redis detects and cleans those references during the scan.

Do not treat the deleted IDs in element three as "failed messages" to retry. Once source payloads are deleted or trimmed, Redis no longer has contents for normal reprocessing.

### 7.2. Proper Cursor Loop

```text
cursor = "0-0"

repeat:
    (nextCursor, claimed, deletedIds) =
        XAUTOCLAIM(stream, group, me, minIdleMs, cursor, COUNT 100)

    for message in claimed:
        process_idempotently(message)
        XACK(stream, group, message.id)  # only after completion

    record_or_alert_deleted_ids(deletedIds)
    cursor = nextCursor

until cursor == "0-0"
```

The `deletedIds` element exists only in Redis 7+ replies, so clients must parse per server version or library API.

**Cursor returning `0-0` means the current scan pass reached the end**, not that the PEL will stay empty forever. Entries **not yet idle enough** remain and may qualify on a later pass once enough time passes.

Never increment the cursor arithmetically or use a loop index as an ID. Always pass back the exact cursor Redis returned.

### 7.3. `COUNT` Does Not Mean Redis Inspects Only `COUNT` Pending Entries

`XAUTOCLAIM` scans the PEL in ascending order with an internal per-call inspection limit; implementations typically examine around **10 × COUNT** entries per call to keep single commands bounded. Therefore you may receive **fewer than `COUNT`** messages even when many pending entries exist.

Reasons:

- Most pending entries have not reached the idle threshold.
- Entries reside in an unscanned section of the PEL.
- Some pending entries point to payloads already deleted from the Stream.
- Concurrent workers are claiming or ACKing, mutating the PEL.

**An empty claimed list is not a signal to stop** if `next-cursor` is not `0-0`. Stop the pass only when the returned cursor is `0-0`.

### 7.4. `JUSTID` and Delivery Count

`XAUTOCLAIM ... JUSTID` returns IDs instead of field/value contents. Like `XCLAIM ... JUSTID`, this mode does not increment delivery counts the same way normal claims do.

If an application only needs statistics or IDs before loading payloads separately, `JUSTID` shrinks the reply. When **executing business work**, an ID alone is not enough if payload lives in the Stream; use `XRANGE stream id id` to check existing entries or use the normal payload-returning mode.

## 8. Comparison Table: `XPENDING`, `XCLAIM`, and `XAUTOCLAIM`

| Criterion | `XPENDING` | `XCLAIM` | `XAUTOCLAIM` |
| --- | --- | --- | --- |
| Purpose | Observe PEL | Claim a known list of IDs | Find and claim many sufficiently idle entries |
| Requires explicit Stream IDs? | Range form uses start/end bounds | **Yes** | Needs only a **starting cursor** |
| Changes owner? | **No** | **Yes**, when eligible | **Yes**, when eligible |
| Auto-ACKs? | No | No | No |
| Returns payload? | No, returns metadata | Yes by default | Yes by default |
| Idle filter | Filterable via `IDLE` in detailed form | `min-idle-time` parameter | `min-idle-time` parameter |
| Iteration | Paginate by ID range | Application supplies target IDs | Uses `start`/`nextCursor` cursor |
| Best use | Monitoring, diagnostics, selecting IDs | Targeted recovery | Periodic recovery workers |
| Risks | Misinterpreting counts | Claiming too early or wrong IDs | Scanning/claiming too aggressively, fighting over owners |

Quick selection guide:

- Want to know **how many messages await ACK**: `XPENDING key group`.
- Want to find pending entries **past an idle threshold** and view owners/delivery counts: `XPENDING ... IDLE ...`.
- Already know specific IDs to move to another worker: `XCLAIM`.
- Want a recovery worker to scan the PEL automatically: `XAUTOCLAIM`.
- Finished processing successfully and want to leave the PEL: `XACK`, **not** `XCLAIM`.

## 9. Lab A — Recovering a Message with `XCLAIM`

Use Stream `demo:streams:claim` and group `shipping` created in section 4. If you already ran similar commands and ACKed everything earlier, create a new lab Stream instead of deleting an active group.

### 9.1. Inspect Before Claiming

```bash
redis-cli XPENDING demo:streams:claim shipping
redis-cli XPENDING demo:streams:claim shipping - + 10
```

After `worker-a` read both entries without ACKing, you should see:

```text
1000-0: owner = worker-a
1001-0: owner = worker-a
pending count = 2
```

### 9.2. Claim ID `1000-0` for `worker-b`

```bash
# min-idle-time 0 is only for immediate observation in the lab.
redis-cli XCLAIM demo:streams:claim shipping worker-b 0 1000-0
redis-cli XPENDING demo:streams:claim shipping - + 10
```

Expect `1000-0` to move to `worker-b`; `1001-0` stays under `worker-a`. Group pending count stays `2` because **claiming is not ACKing**.

### 9.3. ACK Only After Completing Processing

```bash
redis-cli XACK demo:streams:claim shipping 1000-0
redis-cli XPENDING demo:streams:claim shipping
redis-cli XRANGE demo:streams:claim 1000-0 1000-0
```

Expected:

- `XACK` returns `1` if the entry just ACKed was pending.
- Total pending drops from 2 to 1.
- `XRANGE` can still read `1000-0`'s payload, because **XACK does not delete Stream contents**.

If `XACK` returns `0`, the entry may have already been ACKed or had no pending record in the group when called. Never conclude that the message was deleted from the Stream.

### 9.4. Caution with the Old Worker

Suppose `worker-a` was still waiting on a slow API call while `worker-b` claimed and processed `1000-0`. When `worker-a` resumes, **it can still emit duplicate business effects**, or even call `XACK` unless the application guards against it.

Do not rely on consumer names alone as a **distributed lock with fencing**. Correctness must be enforced at the business layer via idempotency keys, version/attempt tokens, atomic conditional updates, or equivalent mechanisms.

## 10. Lab B — Scanning and Reclaiming Pending Entries with `XAUTOCLAIM`

The second lab uses a **new key** so results are unaffected by Lab A's `XCLAIM` steps.

### 10.1. Create Group and Un-ACKed Entries

```bash
redis-cli XGROUP CREATE demo:streams:auto billing 0 MKSTREAM
redis-cli XADD demo:streams:auto 2000-0 invoiceId 501 event created
redis-cli XADD demo:streams:auto 2001-0 invoiceId 502 event created
redis-cli XADD demo:streams:auto 2002-0 invoiceId 503 event created

redis-cli XREADGROUP GROUP billing worker-old COUNT 3 STREAMS demo:streams:auto '>'
redis-cli XPENDING demo:streams:auto billing
```

You now have **3 pending** entries owned by `worker-old`, assuming no other client read or ACKed them.

### 10.2. Incremental Claim with `COUNT 2`

```bash
# min-idle-time 0 is for lab use only; production needs an appropriate threshold.
redis-cli XAUTOCLAIM demo:streams:auto billing worker-new 0 0-0 COUNT 2
```

The command returns up to two claimed entries and a `next-cursor`. **Do not hardcode a specific cursor**, as it depends on PEL state, Redis version, and scan behavior. Take `next-cursor` from the output and pass it to the next command:

```text
XAUTOCLAIM demo:streams:auto billing worker-new 0 <next-cursor> COUNT 2
```

The line above is a **template requiring `<next-cursor>` to be replaced with the actual cursor ID**, not a literal copy-paste command. Continue until `0-0`, processing claimed entries from **each pass**, including the final pass.

### 10.3. Verify Owner and ACK

```bash
redis-cli XPENDING demo:streams:auto billing - + 10
```

Claimed entries now show owner `worker-new`. After successfully processing each entry, ACK using the exact IDs:

```bash
redis-cli XACK demo:streams:auto billing 2000-0 2001-0 2002-0
redis-cli XPENDING demo:streams:auto billing
```

In this simple lab, if all three entries were still pending and no other consumer ACKed them, `XACK` returns `3` and the PEL becomes empty.

**Never batch-XACK just to "clear the PEL" in production without confirming the work genuinely completed.** Doing so eliminates consumer-group recovery even while payloads remain in the Stream.

## 11. Standard Recovery Worker: Reading New, Re-Reading Own Pending, Reclaiming

A real-world architecture typically has **three work paths**:

1. **Reading new entries** to process the normal flow.
2. **Recovering the consumer's own pending entries** after a process restarts with the same consumer name.
3. **Claiming another consumer's pending entries** once they exceed the allowed idle duration.

### 11.1. New-Entry Path: `XREADGROUP ... >`

```bash
redis-cli XREADGROUP GROUP shipping worker-a COUNT 10 BLOCK 2000 STREAMS demo:streams:claim '>'
```

`BLOCK 2000` waits up to 2000 ms if no new messages exist; it does not automatically re-read pre-existing pending items.

### 11.2. Re-Reading **This Consumer's Own** Pending Entries

```bash
redis-cli XREADGROUP GROUP shipping worker-a COUNT 10 STREAMS demo:streams:claim 0
```

Passing an ID other than `>` (such as `0`) accesses **that consumer's** pending history, without transferring other consumers' pending items. This is useful when a process restarts while **keeping the same consumer name**.

Note that re-reads can affect delivery counters and idle times; do not treat delivery counts as an absolute error counter. When consumer names change or old workers will not return, use `XCLAIM`/`XAUTOCLAIM` to transfer ownership.

### 11.3. Reclaiming Another Owner's Items: `XAUTOCLAIM`

An independent recovery loop can run periodically:

```text
every recovery_interval:
    cursor = "0-0"

    do:
        result = XAUTOCLAIM(stream, group, myConsumer,
                            minIdleMs, cursor, COUNT batchSize)

        for message in result.claimed:
            process_idempotently(message)
            if success:
                XACK(stream, group, message.id)
            else:
                handle_retry_or_dead_letter(message)

        alert_if_deleted_pending_references(result.deletedIds)
        cursor = result.nextCursor
    while cursor != "0-0"
```

Choose `recovery_interval` and `minIdleMs` based on real measurements—**do not run unbounded tight scans or endlessly re-claim the same IDs**.

### 11.4. Do You Need a Dedicated Recovery Consumer?

You can use one or multiple recovery workers, but every claim must be treated as **taking responsibility**. Merely claiming into `recovery-worker` without consuming and ACKing leaves the PEL pending and drives latency higher.

One pattern is having the recovery worker claim only as many items as fit its processing capacity, push them through a backpressure-aware pipeline, finish them, and ACK. Because the recovery processor itself can crash, ensure its pending items can in turn be reclaimed after an appropriate interval.

## 12. Choosing `min-idle-time`, Retries, and Guarding Against Duplicate Processing

### 12.1. Idle Threshold Is Not a Default Processing Deadline

Let:

- `T_p`: normal processing duration of a message.
- `T_n`: latency from network, DB, or upstream services.
- `T_i`: `min-idle-time` used to evaluate candidates for claiming.
- `T_r`: recovery loop interval.

A starting configuration can set `T_i` **larger than high-percentile normal processing time (e.g., p99) plus a safety margin**. This is only a rule of thumb; for tasks running minutes or hours, implement leases/heartbeats and long-running task tracking rather than simply raising the threshold hugely.

For instance, if a job normally takes 5–20 seconds and occasionally 45 seconds, claiming at 10 seconds easily steals ownership while the job is still running. Claiming at 60–120 seconds reduces false takeovers at the cost of slower recovery after a worker crash. **There is always a trade-off between recovery speed and duplicate-processing risk.**

### 12.2. Delivery Count Is Not Business Failure Count

An entry can accumulate a high delivery count due to:

- Workers re-reading pending items after restarts.
- Repeated claims from too low a threshold.
- Redis counting extra deliveries even before business logic failed.
- Repeated client timeouts.

Never assume `delivery count = number of API failures`. To enforce grounded retry limits, store business **attempt state** or define a clear mapping from delivery count to retries.

### 12.3. Idempotency Is Non-Negotiable

Suppose message `1000-0` means "create payment record X". Worker A succeeds on the DB and crashes before `XACK`. Worker B claims and reprocesses it.

If the DB simply runs `INSERT` for a new row without a business key, **two payments** are created. Typical solutions include:

- An **idempotency key** tied to the event or business transaction, e.g. `paymentId`.
- Unique constraints or upsert / compare-and-set operations at the **target data store**.
- Recording processed status and outcome so retries return the prior result.
- When calling external APIs, leveraging provider-supported idempotency keys.
- Calling `XACK` only after completion conditions are met or confirming the event already succeeded.

**You cannot achieve exactly-once external side effects solely with `XCLAIM`, `XAUTOCLAIM`, and `XACK`.**

### 12.4. Ownership Tokens and "Zombie" Workers

A consumer name does not stop an old worker from finishing work after a message was claimed by a new consumer. Nor does `XACK` enforce "only the current lease holder may ACK".

For sensitive operations, pass monotonically increasing tokens, epochs, or attempt IDs with **fencing at the target system** or conditional updates. Where fencing external side effects is impossible, idempotency is the minimum safeguard so retries do not multiply effects.

## 13. Routing Failed Messages to a Dead-Letter Stream and Capping Retries

Some messages can never succeed because of malformed schemas, missing referenced data, or permanent business rule violations. Reclaiming them indefinitely turns them into **poison messages**, inflating PEL size, CPU, logs, and upstream load.

Recommended workflow:

1. Determine whether the failure is retryable or permanent.
2. Apply **backoff** and a bounded retry budget for transient errors.
3. For unrecoverable errors, write payload, original ID, consumer group, cause, and attempt count to a **dead-letter stream (DLQ)**.
4. ACK the original message only after ensuring the investigation/replay record was durably saved per requirements.
5. Maintain procedures to inspect the DLQ, fix root causes, replay, or close incidents.

Illustrative DLQ command:

```bash
redis-cli XADD demo:streams:dlq '*' \
  sourceStream demo:streams:claim \
  sourceId 1000-0 \
  error invalid_payload
```

In real systems, writing to the DLQ (`XADD`) and ACKing the source entry (`XACK`) are **two steps** with a crash window in between. When both keys reside on the same node/slot, you can group them with a transaction or Lua script. Across different shards or systems, use an outbox/idempotency flow to guarantee at-least-once forwarding and deduplication.

**Never blindly ACK failing messages just to "reduce pending".** Doing so turns transient errors into unrecoverable job loss from the PEL.

## 14. Orphaned Pending Entries When a Stream Is Trimmed or Deleted

Redis Streams bound size using `XTRIM` or inline retention options in `XADD`. If a payload is deleted/trimmed **before a consumer ACKs**, pending metadata can stay in the PEL while the source entry vanishes.

Conceptual example:

```text
1. XREADGROUP delivers ID 1000-0 -> PEL holds 1000-0
2. XTRIM/XDEL deletes payload for ID 1000-0
3. XPENDING may still report 1000-0
4. Recovery can no longer load the lost payload
```

### 14.1. `XAUTOCLAIM` and the Third Reply Element

Starting in Redis 7.0, when `XAUTOCLAIM` encounters a pending ID whose entry no longer exists in the Stream, it can **delete the orphaned pending reference from the PEL** and return that ID in the third element of the reply.

This cleans stale metadata, **without restoring the lost payload**. Operators must investigate why data was evicted while still pending.

### 14.2. Sizing Retention to Processing Capacity

Never set a tiny `XTRIM MAXLEN` just to save RAM while ignoring:

- p95/p99 processing time.
- Undelivered Stream backlog duration.
- How long a worker can stay dead before recovery kicks in.
- Maximum duration for retries/backoff and DLQ triage.
- Producer rate and memory budget.

One Stream may serve multiple groups running at different speeds; size retention for the **slowest group whose data you still need to preserve**, or rely on a separate durable event archive.

Newer Redis versions introduce additional options governing trimming/deletion and pending references; verify your exact server version rather than assuming uniform behavior across all releases.

### 14.3. `XGROUP DELCONSUMER` Is Not Pending "Rescue"

`XGROUP DELCONSUMER` removes a consumer from a group and affects that consumer's pending records. **Do not delete a consumer holding pending entries just to tidy the list**, as you lose ownership context and make reclaiming harder.

Investigate and legitimately claim/ACK first, then clean up retired consumers per administrative procedures.

## 15. Java Lettuce: Reading New, Processing, and ACKing at the Right Time

The Java snippet below demonstrates the **normal processing path** using Lettuce on standalone Redis. For `XAUTOCLAIM`/`XCLAIM`, exact APIs and argument types vary across `lettuce-core` versions, so recovery is presented as a **command algorithm** in section 15.2 instead of version-fragile method signatures.

Assume Stream `demo:streams:java` and consumer group `orders` exist before starting the worker. If not yet created, run via CLI:

```bash
redis-cli XGROUP CREATE demo:streams:java orders 0 MKSTREAM
redis-cli XADD demo:streams:java '*' orderId 1001 action created
```

### 15.1. Java Lettuce Consumer Example

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.XReadArgs.StreamOffset;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;
import java.util.List;

public class StreamWorkerExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String stream = "demo:streams:java";
            String group = "orders";
            String consumerName = "worker-a";

            List<StreamMessage<String, String>> messages =
                    redis.xreadgroup(
                            Consumer.from(group, consumerName),
                            XReadArgs.Builder.count(10)
                                    .block(Duration.ofSeconds(2)),
                            StreamOffset.lastConsumed(stream)
                    );

            if (messages != null) {
                for (StreamMessage<String, String> msg : messages) {
                    try {
                        // Read payload; real business logic must be idempotent.
                        String orderId = msg.getBody().get("orderId");
                        processOrderIdempotently(orderId);

                        // ACK only once side effects have reached completion.
                        redis.xack(stream, group, msg.getId());
                    } catch (Exception error) {
                        // Keep pending so retry/recovery can reprocess.
                        System.err.println(
                                "Message pending: " + msg.getId()
                                + "; reason=" + error.getClass().getSimpleName()
                        );
                    }
                }
            }
        } finally {
            client.shutdown();
        }
    }

    private static void processOrderIdempotently(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        // Replace with real business logic and idempotency enforcement.
        System.out.println("Process order " + orderId);
    }
}
```

**Notes:**

- `StreamOffset.lastConsumed(stream)` reads new messages using `>` in a consumer group.
- When a blocking command times out, libraries may return `null` or an empty list depending on API/version; this example checks `null`.
- `processOrderIdempotently` is a **placeholder for business logic**, not a real idempotency implementation.
- Production code must handle cancellation, shutdown, timeouts, and connection errors; the snippet processes **a single batch**.
- `xack` does not delete the entry from the Stream; it confirms the group finished that ID.
- Retrying after a network error does not mean Redis missed the earlier call.

### 15.2. Library-Agnostic Java Recovery Algorithm

```text
recoveryLoop(stream, group, consumer, minIdleMs):
    cursor = "0-0"

    repeat:
        reply = redisCommand(
            "XAUTOCLAIM", stream, group, consumer,
            minIdleMs, cursor, "COUNT", 50
        )

        cursor = parseNextCursor(reply)
        entries = parseClaimedEntries(reply)
        deletedIds = parseDeletedIdsIfRedis7Plus(reply)

        for entry in entries:
            try:
                executeIdempotentBusinessOperation(entry)
                redisCommand("XACK", stream, group, entry.id)
            catch transientError:
                recordRetryAndLeavePending(entry)
            catch permanentError:
                writeDlqSafelyThenAck(entry)

        publishAlertForDeletedPendingReferences(deletedIds)
    until cursor == "0-0"
```

This is **architectural pseudocode**, not a directly compilable Java class. In a project, use your library/version's `XAUTOCLAIM` API and test response mapping. Never invoke `XAUTOCLAIM` inside HTTP requests; recovery should run as a worker throttled to processing capacity.

## 16. Redis Cluster, Replication, and Permissions

### 16.1. Single Stream Key Scope

A Stream key maps to **one hash slot** in Redis Cluster. `XPENDING`, `XCLAIM`, `XAUTOCLAIM`, and `XACK` for a Stream operate on **groups on that key**, never aggregating PELs across all Stream keys in the Cluster automatically.

If an application shards Streams by tenant or partition:

```text
orders:{tenant42}:events
orders:{tenant99}:events
payments:{tenant42}:events
```

you must monitor and recover **each Stream/group individually**. You cannot run a single `XPENDING` to gather every pending entry across the entire Cluster.

### 16.2. When Processing Requires Multiple Keys

If a script or transaction updates a Stream alongside an idempotency key or DLQ in Redis Cluster, those keys must share the **same hash slot** for multi-key commands:

```text
orders:{tenant42}:events
orders:{tenant42}:dlq
orders:{tenant42}:dedup
```

Never force all tenants onto one global tag like `{global}` as that creates a hot slot. When idempotency state lives in a database outside Redis, use application-level coordination; Redis transactions do not span two separate systems atomically.

### 16.3. Persistence and Failover

Redis replication is normally **asynchronous**. After a primary crash or failover, recent ACKs or claims may not yet have reached the replica, depending on configuration and sync timing. AOF/RDB assist recovery without guaranteeing zero data loss or exactly-once across every failure.

For critical workloads, ensure:

- Verifiable persistence and backup configuration.
- Events carry a **business ID** to detect duplicates on replay.
- Ability to rebuild messages from an authoritative source if the Stream loses data.
- Group monitoring and worker recovery procedures post-failover.
- Topology refresh and reconnect handling in the Java Cluster client.

### 16.4. ACLs and Administrative Commands

`XCLAIM`/`XAUTOCLAIM` mutate pending ownership; grant them to **recovery workers** following least privilege. A `NOPERM` error indicates an ACL policy denial, distinct from `NOGROUP` (missing group) or `WRONGTYPE` (key is not a Stream).

Never disable ACLs just because a worker lacks permission; verify the stream, group, and user permissions configured for the client.

## 17. Operational Observability and Diagnosing Stuck Pending Entries

Diagnostic command set targeting the **right Stream and group**:

```bash
redis-cli XINFO STREAM demo:streams:claim
redis-cli XINFO GROUPS demo:streams:claim
redis-cli XINFO CONSUMERS demo:streams:claim shipping
redis-cli XPENDING demo:streams:claim shipping
redis-cli XPENDING demo:streams:claim shipping - + 20
redis-cli XLEN demo:streams:claim
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

Metrics to track:

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| **PEL size** | Delivered, un-ACKed messages in one group | Sustained growth implies consumers cannot keep up or ACKs are failing |
| **Oldest pending ID** | Lowest ID in the PEL | Not automatically the longest-idle message |
| **Pending entry idle** | Time since last relevant delivery/claim | Pair with processing SLA to find claim candidates |
| **Pending per consumer** | Un-ACKed load per owner | Detects dead/stalled consumers or imbalance |
| **Delivery count** | Deliveries tracked by Redis | Retry signal; not identical to business error count |
| **Stream length** | Retained entries in the Stream | Not equal to PEL size or one group's backlog |
| **Consumer group lag** | Difference between group progress and new entries as computed by Redis | Can differ from pending; depends on group/stream/version state |
| **Processing duration p95/p99** | Worker business latency | Basis for choosing `min-idle-time` and alerts |
| **DLQ volume** | Events failing permanently | Requires schema, upstream, and replay triage |
| **Messages missing payload** | Pending references to trimmed/deleted entries | Review retention and deletion procedures |

**Distinguish backlog from pending:**

- **Undelivered backlog**: new entries waiting for the consumer group to read; not yet in the PEL.
- **Pending**: already delivered, awaiting ACK.
- **Stream length**: total retained entries, including ACKed entries and entries for other groups.

`XINFO GROUPS` and `XPENDING` complement each other; never infer full progress from a single counter.

### 17.1. Checklist When a Group Appears Stuck

1. Verify key type is `stream`, group exists, and client points to the right node.
2. Call `XPENDING key group` for total pending.
3. Call `XPENDING key group - + count` or add `IDLE` to inspect owners and idle ages.
4. Inspect `XINFO CONSUMERS`, process health, logs, DB latency, and ACK delivery.
5. Verify whether the Stream still retains payloads for pending IDs.
6. Choose a `min-idle-time` large enough to avoid stealing active jobs; never claim with `0` in production.
7. Claim in backpressure-limited batches; process idempotently, then ACK.
8. Reconcile PEL, new backlog, DLQ, and business errors after recovery.
9. Adjust retention, timeouts, and worker count if the condition recurs.

## 18. Common Errors and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| `XPENDING` returns `NOGROUP` | Group not created or wrong Stream/group name | Inspect `XINFO GROUPS` and `XGROUP CREATE` flow |
| `XPENDING` returns 0 yet workers have no new work | Zero pending does not imply new messages exist; group may be caught up | Check `XREADGROUP ... >` and producer source |
| `XREADGROUP ... >` ignores pending items | `>` reads new entries only | Re-read own consumer pending history or claim |
| `XCLAIM` returns fewer IDs than requested | Some entries lacked enough idle time, weren't pending, or lost payload | Check `XPENDING`, `min-idle-time`, and Stream contents |
| `XAUTOCLAIM` returns empty claimed list | Entries not idle enough, cursor must advance, or PEL changed | Inspect `next-cursor`; don't stop on an empty page |
| `XAUTOCLAIM` returns `0-0` yet pending remains | Remaining entries haven't crossed the idle threshold | Schedule recovery again after threshold elapses |
| Claimed, yet `XPENDING` doesn't shrink | Claim changes owner only; it does not ACK | Complete processing, then call `XACK` |
| `XACK` returns `0` | ID no longer pending in group when called | Check group and ownership/state; avoid blind ACKs |
| Delivery count rises rapidly | Frequent re-reads/claims; `min-idle-time` too short | Check timeouts, recovery interval, and retry logic |
| Same job runs twice | Old worker resumed or crash happened after side effect before ACK | Idempotency, fencing/attempt tokens, handle prior results |
| PEL has ID with missing payload | Entry removed via `XDEL` or trimming | Review retention and `XAUTOCLAIM` deleted-IDs on Redis 7+ |
| `XGROUP DELCONSUMER` drops expected pending | Deleted consumer before handling its pending items | Claim/ACK properly before removing consumer |
| `WRONGTYPE` | Key holds something other than a Stream | Check `TYPE` and key naming conventions |
| `NOPERM` | ACL lacks required permissions | Check user/ACLs rather than disabling security |
| Over-aggressive recovery slows Redis | Large `COUNT`, many workers claiming continuously | Bound batches, interval, and measure p95/p99 |
| Redis 6.2 parser fails on third element | 6.2 lacks deleted-IDs list in reply | Parse according to tested server/client version |
| DLQ has message while group still shows pending | Wrote DLQ without ACKing, or crashed between steps | Verify state transition, transaction/idempotency |

## 19. Applied Questions with Answers

**Q1.** Worker A calls `XREADGROUP ... >`, receives `1000-0`, and crashes before `XACK`. Will Worker B calling `XREADGROUP ... >` automatically get `1000-0`?

**Answer:** Not via the new-entry read path. The message was already delivered to the group and sits in the PEL. Either the old worker re-reads its own pending items or Worker B claims it via `XCLAIM`/`XAUTOCLAIM`.

**Q2.** `XPENDING stream group` reports total `120`. Does that mean the Stream has 120 unread entries?

**Answer:** No. That is the number **delivered yet un-ACKed** in the group's PEL, not the undelivered backlog or total Stream length.

**Q3.** `XPENDING ... - + 10` returns idle `65000` for an ID. Is the old consumer definitely dead?

**Answer:** No. The consumer might be executing a long job or stalled on an upstream call. Compare against SLAs/timeouts, heartbeats, and claim policies.

**Q4.** `XCLAIM stream group worker-b 60000 1000-0` runs when `1000-0`'s idle time is 10 seconds. What happens?

**Answer:** The entry has not reached the 60,000 ms threshold, so normally it is not transferred to `worker-b` and does not appear in the claimed result.

**Q5.** After `XCLAIM`, does total pending drop from 5 to 4?

**Answer:** Not from claiming alone. Claiming changes the pending item's **owner**; total pending only drops on `XACK` or other valid PEL removals.

**Q6.** `XAUTOCLAIM` returns `nextCursor != 0-0` and `claimed=[]`. Should you stop?

**Answer:** No. The scan may have just passed entries below the idle threshold; continue using `nextCursor` until reaching `0-0`.

**Q7.** `XAUTOCLAIM` returns cursor `0-0`, yet `XPENDING` still reports 10 entries. Is Redis broken?

**Answer:** Not necessarily. Those entries may not yet meet the idle threshold and wait for a later pass. Cursor `0-0` only finishes **the current scan pass**.

**Q8.** Worker A completes a transaction then loses network before ACKing; Worker B claims and reprocesses it. How do you prevent duplicate business effects?

**Answer:** Use idempotency keys at the target system, unique constraints / conditional updates, optionally paired with fencing tokens. ACK after confirming completion; never expect Redis to guarantee exactly-once across external APIs.

**Q9.** Why does `XACK stream group id` not decrease `XLEN stream`?

**Answer:** `XACK` removes only pending metadata within **one consumer group**; Stream entries stay retained until trimmed or deleted by data-lifecycle policies.

**Q10.** Redis 7+ returns a third ID list from `XAUTOCLAIM`. Were those IDs just successfully processed by workers?

**Answer:** No. They are IDs of entries **already deleted** from the Stream whose stale PEL references Redis cleaned during the scan. Investigate retention and payload recoverability.

## 20. Takeaways

- **The PEL tracks delivered, un-ACKed messages**, independently of whether payloads remain in the Stream.
- **`XPENDING` only observes**: total pending, owners, idle times, and delivery counts. It never claims, ACKs, or runs business work.
- **`XCLAIM` fits known IDs**, while **`XAUTOCLAIM` scans the PEL by cursor** to reclaim idle entries. Both **transfer ownership without completing work**.
- **`min-idle-time` uses milliseconds** and is a heuristic threshold, not proof an old worker died.
- With `XAUTOCLAIM`, **keep following `next-cursor`** even across empty pages, stopping the pass at `0-0`. Redis 7+ adds a list of deleted Stream IDs when cleaning dangling PEL items.
- **Only `XACK` after business logic reaches completion.** ACKing does not delete Stream payloads; claiming does not shrink PEL size.
- **At-least-once can cause duplicate processing.** Limit side effects with idempotency, retries, DLQs, and application-level fencing/versioning where needed.
- **Retention must cover retry/recovery windows**; premature Stream trimming/deletion destroys payloads for pending messages.
- **Monitor per Stream/group/consumer**, separating pending, undelivered backlog, and Stream length; in Cluster, one Stream key lives in one hash slot.

Mastering `XPENDING`, `XCLAIM`, and `XAUTOCLAIM` enables you to build resilient consumer groups capable of recovering from worker crashes, flaky networks, or unusually slow messages. Good design always starts with business semantics: **whether reprocessing is safe, where ACKs happen, how long payloads stay retained, and how target systems prevent duplicates**.
