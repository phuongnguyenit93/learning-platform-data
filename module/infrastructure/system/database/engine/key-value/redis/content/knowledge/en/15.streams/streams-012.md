# Consumer Recovery, Error Handling, and Poison Messages in Redis Streams

An event-consuming service (consumer) can stop abruptly due to network drops, out-of-memory errors, rolling deployments, external system timeouts, or invalid input payloads. When using Redis Streams as a queue, the critical questions go beyond **how to read new messages** to include: **who holds unacknowledged messages, how to reclaim them, when to retry, and what to do with unprocessable messages?**

This lesson belongs to the **Streams** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. It focuses on consumer recovery workflows, handling transient errors, *poison messages*, dead-letter queues/streams (*DLQ*), and consistency between Redis and Java applications. TTL, retention, replication, clustering, and Redis operational practices all directly affect this system's reliability.

**After this lesson, you will be able to:**

1. Explain `XREADGROUP`, `XACK`, the **Pending Entries List (PEL)**, `XPENDING`, and the difference between new messages and delivered, un-ACKed messages.
2. Recover messages belonging to **the same old consumer** and reclaim messages abandoned by **other consumers** using `XAUTOCLAIM`/`XCLAIM`.
3. Build retry policies with idle thresholds, backoff, retry budgets, and duplicate handling.
4. Classify transient errors, permanent errors, unparseable messages, and trimmed data.
5. Design a DLQ without ACKing too early, understanding Redis transaction and Redis Cluster limitations.
6. Implement Java processing loops with shutdown, logging, metrics, and practical verification via `redis-cli`.

## 1. From XADD to XACK: Lifecycle of a Message

A Redis Stream is a sequence of entries with **increasing IDs**, each holding field–value pairs. Producers append entries with `XADD`, and consumers read via `XREAD` or `XREADGROUP`. With **consumer groups**, Redis tracks delivery state per group.

```mermaid
flowchart LR
    Producer["Producer"] -->|"XADD"| Stream["Stream: entry data"]
    Stream -->|"XREADGROUP ... >"| Worker["Processing consumer"]
    Worker -->|"Delivered, un-ACKed"| Pending["Consumer group PEL"]
    Worker -->|"Success: XACK"| Ack["Remove pending state"]
    Pending -->|"Timeout/crash: XAUTOCLAIM"| Rescue["Recovery consumer"]
    Rescue -->|"Success: XACK"| Ack
    Rescue -->|"Unprocessable"| DLQ["Dead-letter Stream"]
```

A standard processing flow:

1. Producer calls `XADD events:orders * eventId ...`.
2. Consumer calls `XREADGROUP GROUP orders-group worker-a STREAMS events:orders >`.
3. Redis delivers the entry to the worker and records it in the **group's PEL** with owner `worker-a`.
4. Worker validates data and executes business logic (e.g., database writes).
5. **Only after business effects are durably saved**, the worker calls `XACK events:orders orders-group <entry-id>`.
6. `XACK` removes the entry from the **PEL** without deleting the entry from the **Stream** by default.

**Distinguish three layers of state:**

| Layer | What Does It Track? | Related Commands |
| --- | --- | --- |
| **Stream data** | Whether the entry is retained or deleted/trimmed | `XADD`, `XRANGE`, `XLEN`, `XDEL`, `XTRIM` |
| **Consumer group state** | Delivered entries, delivery cursor, pending items, and owners | `XGROUP`, `XREADGROUP`, `XPENDING`, `XINFO` |
| **Business outcome** | Whether the order/event was genuinely processed | DB transactions, idempotency keys, audit/outbox |

None of these layers automatically substitutes for the other two. High `XLEN` does not necessarily indicate unprocessed backlog; a successful `XACK` does not prove a database write committed if the application ACKed at the wrong moment.

## 2. Creating a Consumer Group and Reading New Messages

Common syntax:

```text
XGROUP CREATE stream group 0 MKSTREAM
XREADGROUP GROUP group consumer COUNT n BLOCK milliseconds STREAMS stream >
XACK stream group id [id ...]
```

Explanation:

- `0` in `XGROUP CREATE ... 0` lets the group read existing entries from the start of the Stream; `$` starts at the current last ID, suited when caring **only** about future entries.
- `MKSTREAM` creates an empty Stream if the key does not exist yet.
- `consumer` is the worker's identity within the **group**; pick meaningful names and manage their lifecycle.
- `>` in `XREADGROUP` requests **entries not yet delivered to any consumer in the group**.
- `COUNT n` caps entries requested per read, without guaranteeing `n` entries.
- `BLOCK milliseconds` waits for new entries when none exist; `BLOCK 0` waits with no Redis-side timeout.

Example run on a lab Redis instance:

```bash
redis-cli DEL lab:stream:recover:main
redis-cli XGROUP CREATE lab:stream:recover:main jobs 0 MKSTREAM
redis-cli XADD lab:stream:recover:main 1000-0 eventId evt-a type PAYMENT_RECEIVED orderId 42
redis-cli XADD lab:stream:recover:main 1001-0 eventId evt-b type ORDER_PACKED orderId 42
redis-cli XREADGROUP GROUP jobs worker-a COUNT 2 STREAMS lab:stream:recover:main '>'
redis-cli XPENDING lab:stream:recover:main jobs
redis-cli XLEN lab:stream:recover:main
```

The read returns both entries (`1000-0` and `1001-0`). Both were delivered to `worker-a` and **remain pending** until `XACK`ed. `XLEN` still returns **2**, since reading does not remove Stream data.

**Lab note:** `XGROUP CREATE` reports `BUSYGROUP` if the group already exists. In real applications, bootstrap logic must handle existing groups idempotently; never auto-`DEL` production Streams on startup.

## 3. What Is the Pending Entries List (PEL)?

The **PEL** records entry IDs **delivered to consumers in a group yet not ACKed**. Each pending entry tracks its owner, idle time, and delivery/re-read count per Redis semantics.

When a Stream has multiple consumer groups, **each group maintains its own pending state**. Entry `1000-0` may be ACKed in `analytics` while still pending in `billing`.

| Conceptual State | Meaning | How to Inspect |
| --- | --- | --- |
| Never delivered in group | Entry can be read via `>` | `XREADGROUP ... >`, group info |
| Delivered, un-ACKed | Record exists in PEL | `XPENDING` |
| ACKed | ID removed from group's PEL | `XPENDING` no longer lists that ID |
| Deleted/trimmed from Stream | Payload may be gone, though pending metadata may remain depending on case/version | `XRANGE`, `XPENDING`, `XAUTOCLAIM` |

**The PEL is not a second queue holding full payload copies.** It tracks delivery metadata referencing Stream entries. If a source entry is deleted or trimmed, you cannot always recover its payload from the PEL alone.

### 3.1. Summary XPENDING

```bash
redis-cli XPENDING lab:stream:recover:main jobs
```

Summary output normally gives pending count, min/max IDs in the PEL, and counts per consumer. Display layout varies by RESP/client. With no pending items, total count is 0.

### 3.2. Detailed XPENDING

```bash
redis-cli XPENDING lab:stream:recover:main jobs - + 10
```

Each item in detailed output typically contains:

1. **Entry ID**.
2. **Consumer owner**.
3. **Idle time** in milliseconds.
4. **Delivery count** (deliveries/re-reads recorded per Redis command rules).

`idle` measures elapsed time without delivery/claim activity on that entry, **not CPU execution time spent on the job**. `delivery count` is also not the true number of business failures: a consumer re-reading its pending entries for inspection can increment the count.

### 3.3. Filtering Pending Entries by Idle Time

```bash
redis-cli XPENDING lab:stream:recover:main jobs IDLE 30000 - + 10
```

This finds entries idle for at least 30,000 ms (30 seconds) per command semantics. In large systems, cap returned counts and paginate by ID rather than loading the entire PEL into the JVM.

## 4. Restarting the Same Old Consumer: Re-Reading Own Pending Entries

Suppose `worker-a` received `1000-0` and `1001-0` and stopped before ACKing. If the application restarts with the **same consumer name `worker-a`**, it can re-read its own pending history:

```text
XREADGROUP GROUP jobs worker-a STREAMS lab:stream:recover:main 0
```

Distinguish:

| Stream ID Passed to XREADGROUP | Semantics |
| --- | --- |
| `>` | Receive **new undelivered entries** in the group |
| `0` or `0-0` | Iterate **pending entries belonging to that consumer**, with IDs greater than the supplied marker |
| Specific pending ID | Continue reading pending entries **owned by that consumer** after that ID |

Crucial point: **calling only `XREADGROUP ... >` on restart leaves old pending entries stranded**. `>` never prioritizes previously delivered entries.

### 4.1. Restart Flow When Preserving Consumer Name

```mermaid
flowchart TD
    S["Consumer restarts: worker-a"] --> P["Read worker-a's pending via XREADGROUP ... 0"]
    P --> E{"Own pending items remain?"}
    E -->|Yes| H["Process idempotently and ACK after commit"]
    H --> P
    E -->|No| N["Start XREADGROUP ... > for new entries"]
    N --> F{"Received entries?"}
    F -->|Yes| H
    F -->|No| W["Wait or check stop signal"]
    W --> N
```

Implementation notes:

- Keep consumer names stable across a **worker's lifecycle** if your recovery strategy relies on reading own pending items.
- When reading pending in batches, advance the start ID if paginating so you do not loop forever over the same un-ACKed entries without progress.
- Never ACK just because an entry was read on restart; still verify work completed or business state was already saved.
- If an old and new worker accidentally share a name and run concurrently, the PEL does not enforce exclusive processing at the app layer; enforce lifecycle control and idempotency.

**Practice on section 2's data:**

```bash
redis-cli XREADGROUP GROUP jobs worker-a COUNT 10 STREAMS lab:stream:recover:main 0
redis-cli XPENDING lab:stream:recover:main jobs - + 10
```

Both entries remain in the PEL until ACKed or otherwise handled. Redis can increment delivery counts when pending entries are re-read.

## 5. New Consumers Taking Abandoned Jobs: XAUTOCLAIM

In autoscaling/Kubernetes setups, consumer names often change when pods are replaced. A new consumer `worker-b` **cannot use `XREADGROUP ... 0` to take over `worker-a`'s pending entries**. To transfer ownership of sufficiently idle entries, use **`XAUTOCLAIM`** (Redis 6.2+), or `XCLAIM` for specific known IDs.

Syntax:

```text
XAUTOCLAIM key group consumer min-idle-time start [COUNT count] [JUSTID]
```

Meaning:

- `key` and `group`: Stream and consumer group.
- `consumer`: **new** worker taking ownership of the entries.
- `min-idle-time`: minimum idle threshold in **milliseconds** to qualify for claiming.
- `start`: cursor ID where PEL scanning starts, usually `0-0`.
- `COUNT`: hint capping entries claimed/returned in one call.
- `JUSTID`: return only IDs without payloads; has different rules for updating delivery counters.

### 5.1. Example Claiming Un-ACKed Entries

Continuing the lab data already delivered to `worker-a`:

```bash
# ACK one entry assumed finished.
redis-cli XACK lab:stream:recover:main jobs 1000-0

# Inspect pending IDs before claiming.
redis-cli XPENDING lab:stream:recover:main jobs - + 10

# Threshold 0 is for lab use only: allows immediate claim.
redis-cli XAUTOCLAIM lab:stream:recover:main jobs worker-b 0 0-0 COUNT 10
redis-cli XPENDING lab:stream:recover:main jobs - + 10
```

`worker-b` receives entry `1001-0`; the owner in the PEL changes from `worker-a` to `worker-b`. **Never use `min-idle-time=0` as a default in production**: the old worker may still be running and both workers would apply duplicate business mutations.

After `worker-b` succeeds:

```bash
redis-cli XACK lab:stream:recover:main jobs 1001-0
redis-cli XPENDING lab:stream:recover:main jobs
redis-cli XLEN lab:stream:recover:main
```

`XPENDING` no longer shows either ID; `XLEN` stays **2**, because ACKing does not delete Stream payloads.

### 5.2. Reading XAUTOCLAIM Replies and Cursors

`XAUTOCLAIM` does not return only an entry list: it returns the **next cursor** and claimed entries. In Redis 7.0+, the reply can also include a list of IDs purged from the PEL because their source entries no longer exist.

Pseudocode:

```text
cursor = "0-0"
do:
    nextCursor, claimedEntries, missingEntryIds = XAUTOCLAIM(
        stream, group, myConsumer, minIdleMs, cursor, COUNT 100
    )
    for each entry in claimedEntries:
        processIdempotently(entry)
        XACK stream group entry.id  # only when processing succeeds
    if missingEntryIds is not empty:
        alertAndReconcile(missingEntryIds)
    cursor = nextCursor
while cursor != "0-0"
```

This is an illustrative model; `missingEntryIds` depends on Redis version. When the cursor returns to `0-0`, the current scan pass ends. **Do not assume `COUNT 100` always returns 100 entries**; the scanner can return fewer, or return empty while the cursor has not yet wrapped.

To run periodically, start a **fresh scan pass** after an appropriate sleep/interval: entries not yet idle enough on the prior pass may qualify on the next pass.

### 5.3. XAUTOCLAIM Does Not Prove the Old Consumer Is Dead

An entry can sit idle for a long time because:

- The worker crashed, disconnected, or was killed.
- The worker is alive yet waiting on a very slow external API call.
- The worker suffered a long GC pause or overload.
- The worker finished external work yet failed to send `XACK` in time.

Therefore, `min-idle-time` must reflect **real processing times and heartbeat/lease mechanisms**. Too short a threshold triggers parallel duplicate processing of the same job; too long a threshold slows recovery.

For tasks running tens of minutes, build ownership lease renewal or progress checkpointing rather than simply setting a short claim threshold.

## 6. XCLAIM: Reclaiming Specific IDs

When you already know which IDs need ownership transferred, use:

```text
XCLAIM key group consumer min-idle-time id [id ...]
```

Example:

```bash
# On a Stream/PEL holding matching pending items, use a sensible idle threshold.
redis-cli XCLAIM lab:stream:recover:main jobs worker-c 30000 1001-0
```

If an entry is no longer pending or hasn't reached the idle threshold, the reply is empty; running this right after the lab already ACKed `1001-0` only demonstrates **syntax** rather than succeeding in claiming.

`XCLAIM` fits when a monitoring task already listed IDs via `XPENDING` and wants to reassign a specific set. `XAUTOCLAIM` is handier for recovery workers **automatically scanning and claiming** eligible entries by cursor.

| Criterion | `XCLAIM` | `XAUTOCLAIM` |
| --- | --- | --- |
| Input | List of **specific IDs** | Cursor scanning the PEL |
| Must find pending items first? | Usually yes | Not necessarily |
| Transfers owner | Yes | Yes |
| Uses min idle | Yes | Yes |
| Best suited for | Tools handling known IDs | Periodic background recovery |
| Caveat | ID list must be accurate | Advance cursor to `0-0` across batches |

**Warning:** `JUSTID` on claims returns IDs only and obeys different delivery-count rules than full-payload claims. If you use delivery count as a retry signal, standardize read/claim modes across the system so counts are not misinterpreted.

## 7. Order of ACK and Business Side Effects: The Core of Safe Recovery

Suppose a job updates an order's status in a database. There are two orderings:

### 7.1. ACK Before DB Write — Risk of Lost Work

```mermaid
sequenceDiagram
    participant R as Redis
    participant W as Worker
    participant D as Database
    R-->>W: XREADGROUP -> job:42
    W->>R: XACK job:42
    R-->>W: 1
    W-xW: Crash before writing Database
    Note over R: Entry is no longer pending for automatic retry
```

If the system relies only on the PEL for retries, the job can **go unprocessed** even while the entry remains in the Stream.

### 7.2. DB Write First, ACK After — Risk of Duplicate Processing

```mermaid
sequenceDiagram
    participant R as Redis
    participant W as Worker
    participant D as Database
    R-->>W: XREADGROUP -> eventId=evt-42
    W->>D: Commit transaction + idempotency
    D-->>W: Success
    W-xW: Crash before XACK
    Note over R: Entry remains pending
    R-->>W: Redis redelivers on recovery
    W->>D: Check evt-42 already processed -> skip mutation
    D-->>W: Already processed
    W->>R: XACK evt-42
```

The second order fits **at-least-once processing** with idempotency: duplicates can be received without repeating business mutations.

### 7.3. Where Is Idempotency Implemented?

Example database table:

```sql
-- Illustrative SQL model; adapt table names/syntax to your DBMS.
CREATE TABLE processed_event (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

When processing an entry:

1. Open a **database transaction**.
2. Check/insert `event_id` under a unique constraint or suitable lock.
3. Within the **same DB transaction**, update business state.
4. Commit succeeds → call `XACK`. If `event_id` was already processed, skip repeating the mutation and ACK the current entry.

Never implement "check if `event_id` exists" and "update DB" outside a transaction and assume that deduplicates. Two workers can both see it missing and both apply updates. Unique constraints and transactional contention handling at the authoritative store are essential.

**Limitation:** Redis transactions do not automatically wrap SQL transactions. Atomicity across Redis and another DB requires proper architecture (transactional outbox/inbox, idempotency, sagas, etc.), not simply wrapping Redis commands in `MULTI`.

## 8. Classifying Errors Before Deciding to Retry

Not every failure should be retried indefinitely. A good policy separates conditions likely to self-heal from **unprocessable** messages.

| Error Type | Examples | Typical Appropriate Action |
| --- | --- | --- |
| **Transient** | DB timeout, HTTP 503, brief network drop | Bounded retries with exponential backoff + jitter |
| **Resource limit** | HTTP 429, saturated DB pool | Back off per `Retry-After`/load signals; throttle concurrency |
| **Invalid data** | Missing required field, malformed JSON schema | Mark permanent failure; route to DLQ or policy handler |
| **Unsupported version** | Future `schemaVersion` unknown to old consumer | Pause/route to compatible version or DLQ after evaluation |
| **Missing business entity** | Deleted order, invalid state transition | Business rule: controlled skip, DLQ, or retry if eventual data lag |
| **Duplicate event** | `eventId` already committed | Skip side effects; ACK once confirmed processed |
| **Original payload trimmed** | PEL keeps metadata while Stream entry is gone | Alert on data loss, reconcile from source/outbox; cannot "retry" missing payload |
| **Programming bug** | `NullPointerException`, serialization bug | Alert and deploy fix; cap retries to stop infinite loops |

Error classification should inspect **error codes and business rules**, not just exception class strings. An `HTTP 404` might be permanent in workflow A yet transient due to replication lag in workflow B.

## 9. Retries with Budgets, Backoff, and Spacing

A worker must not loop tightly over the same failing message. Basic policy:

```text
maxAttempts = 5
baseDelay = 1 second
maxDelay  = 60 seconds
delay(k)  = min(maxDelay, baseDelay * 2^(k-1)) + randomJitter
```

This is an **application-level model**, not an algorithm built into `XAUTOCLAIM`. Redis does not automatically "wait 1s, 2s, 4s..." for pending entries.

### 9.1. Two Retry Strategies

**Strategy A — Leave pending and claim only after sufficient idle time:**

- Worker hits an error and skips ACK.
- Recovery worker runs `XAUTOCLAIM` once idle crosses the threshold.
- Simple with few moving parts, though idle time reflects only **time since last delivery**, not complex exponential backoff schedules.
- If per-error/per-attempt delays vary widely, add external metadata or a scheduler.

**Strategy B — Explicit retry scheduling:**

- Write jobs needing retry into a structure with a due timestamp (such as a Sorted Set scored by deadline) or a scheduler service.
- When due, feed the job back into the consumption flow idempotently.
- Ensure moving from pending to retry schedule neither **drops jobs nor leaks uncontrolled duplicates**; in Redis Cluster, account for same-slot and transaction constraints.

In both strategies, **do not rely solely on `XPENDING`'s delivery count as "business attempt count"**. That counter changes on pending re-reads and claims, especially with `JUSTID`. When routing to a DLQ after N real execution attempts, persist an explicit attempt count and status keyed by **`eventId`/entry ID**.

### 9.2. Avoiding "Retry Storms"

When Redis or a dependency recovers, thousands of pending entries can become eligible for claiming simultaneously. If all workers claim and retry at once, downstream DBs/APIs collapse again. Mitigate with:

- Limiting concurrent claiming workers and in-flight jobs.
- Sensible `COUNT`, batch caps, and backpressure.
- Jitter and retry budgets; pause or shed load when dependencies are broadly failing.
- Per-job execution timeouts, circuit breakers, and retry-rate monitoring.

## 10. Poison Messages and Infinite Loops

A **poison message** is an entry a consumer **cannot process successfully in its current state**, e.g., corrupted payload, missing `orderId`, bad `schemaVersion`, or an unfixable constraint violation.

```text
Stream:
  1000-0  {eventId: evt-ok,   type: ORDER_CREATED, orderId: 42}
  1001-0  {eventId: evt-bad,  type: ORDER_CREATED, orderId: ???}
  1002-0  {eventId: evt-ok-2, type: ORDER_CREATED, orderId: 43}
```

If workers keep reading `1001-0`, throwing exceptions, and never capping attempts, the system can suffer:

- Infinite retry loops flooding logs and burning CPU.
- "Head-of-line blocking" if app logic always prioritizes the oldest pending item first.
- Rising idle/delivery counts with zero business progress.
- Extended Stream retention pressure or groups falling permanently behind producers.

Standard mitigation: **validate schema → classify error → bounded retries → move to DLQ/triage → ACK once failure handling is recorded**.

**Never default to ACKing and discarding every failing message.** For critical data, that drops jobs from recovery with no audit trail for reconciliation.

## 11. Dead-Letter Stream: Storing Unprocessable Messages

A DLQ can be a dedicated Redis Stream, for example:

```text
events:{tenant42}:orders
events:{tenant42}:orders:dlq
```

Once a message exhausts its retry budget or hits a permanent error, store diagnostic details in the DLQ:

| Recommended Field | Meaning |
| --- | --- |
| `eventId` | Business ID for deduplication |
| `originalStream` | Source Stream |
| `originalEntryId` | Source Entry ID |
| `originalGroup` | Processing consumer group |
| `failureClass` | Normalized error code (e.g., `INVALID_SCHEMA`) |
| `failureReason` | Short summary stripped of secrets/PII |
| `attempts` | Actual **processing attempts** recorded by the app |
| `failedAt` | Timestamp routed to DLQ |
| `payload` or `payloadRef` | Sanitized content, or reference to durable source |

Avoid copying tokens, passwords, or unnecessary personal data into the DLQ, since retention and access controls may differ from the source Stream.

### 11.1. Correct Order: Save to DLQ First, ACK After

Logical sequence:

```text
1. Receive pending entry.
2. Conclude permanent error or exhausted retry budget.
3. Write DLQ record with enough context to investigate/recover.
4. Only after DLQ write succeeds, ACK entry in source group.
```

If `XACK` runs before `XADD DLQ` and the client crashes, the event disappears from the PEL with no failure record saved.

### 11.2. Grouping XADD DLQ and XACK in a Redis Transaction

When both keys reside on the same Redis instance/slot without complex conditional logic, you can batch both steps in a transaction:

```text
MULTI
XADD events:{tenant42}:orders:dlq * eventId evt-bad originalEntryId 2000-0 failureClass INVALID_SCHEMA attempts 3
XACK events:{tenant42}:orders jobs 2000-0
EXEC
```

**Run these lines on the same Redis connection** (e.g., one interactive `redis-cli` session or a client transaction)—do not spawn separate `redis-cli` processes per line, as `MULTI`/`EXEC` is scoped to one connection.

In Redis Cluster, `events:{tenant42}:orders` and `events:{tenant42}:orders:dlq` share hash tag `{tenant42}` to satisfy the **same hash slot** rule for multi-key transactions. Across different slots, build a forwarding flow supporting retries and deduplication rather than expecting `MULTI` to span two nodes.

**Limitations of `MULTI`/`EXEC`:**

- Commands inside `EXEC` run sequentially without interleaving from other clients, yet Redis **does not roll back like SQL** if a command errors at runtime.
- `XACK` can return `0` if the ID is no longer pending while `XADD DLQ` still succeeded. A simple transaction does not prevent duplicate DLQ entries or wrong-owner transfers.
- If the client loses the `EXEC` reply, commit status is uncertain; blind retries can create duplicate DLQ entries because `XADD *` assigns a new ID.
- Persistence/replication loss on crash/failover remains a separate risk.

When you require strictly one DLQ record, enforce **idempotency** by `(stream, group, originalEntryId)`, verify pending/owner state as needed, and use an atomic state transition (Lua/Redis Function or durable external store). Never treat a two-command transaction alone as proof of exactly-once.

## 12. Poison Message Lab: Moving to DLQ and ACKing

These steps use a separate lab Stream—never touch production keys:

```bash
redis-cli DEL lab:stream:recover:poison lab:stream:recover:dlq
redis-cli XGROUP CREATE lab:stream:recover:poison poison-group 0 MKSTREAM
redis-cli XADD lab:stream:recover:poison 2000-0 eventId evt-invalid type ORDER_CREATED orderId INVALID
redis-cli XREADGROUP GROUP poison-group worker-a COUNT 1 STREAMS lab:stream:recover:poison '>'
redis-cli XPENDING lab:stream:recover:poison poison-group
```

Suppose the app identifies `orderId=INVALID` as a permanent error; inside **one interactive `redis-cli` session** or client transaction:

```text
MULTI
XADD lab:stream:recover:dlq * eventId evt-invalid originalStream lab:stream:recover:poison originalEntryId 2000-0 failureClass INVALID_SCHEMA attempts 1
XACK lab:stream:recover:poison poison-group 2000-0
EXEC
```

Verify:

```bash
redis-cli XPENDING lab:stream:recover:poison poison-group
redis-cli XRANGE lab:stream:recover:dlq - +
redis-cli XLEN lab:stream:recover:poison
```

Expected:

- Pending for `poison-group` drops to **0** if the transaction succeeded as intended.
- DLQ contains **one new entry** recording the cause and source ID.
- Source Stream `XLEN` stays **1** because `XACK` does not delete payloads.

This is a simulated lab; production systems should audit payload content, encryption/PII, retry state, DLQ retention, post-fix replay, and consumer idempotency during replays.

### 12.1. Redriving from the DLQ

Moving DLQ items back into main processing (*redrive*) needs a controlled workflow:

1. Investigate and fix the root cause (schema, data, or code).
2. Select eligible entries to reprocess.
3. Preserve original `eventId` and attach a redrive/`correlationId` marker for reconciliation; do not treat the new Stream ID as a brand-new business event.
4. Write back to an authorized stream/workflow with idempotency enabled.
5. Track success/failure and update DLQ state only once business effects are durably saved per architecture.

Avoid creating an infinite **DLQ → main → DLQ** cycle; every redrive must be capped and escalated to operators once exhausted.

## 13. Entries Deleted via XDEL or XTRIM While Still Pending

This is a major operational failure mode. An entry can retain metadata in the PEL while its payload has vanished from the Stream due to `XDEL` or `XTRIM`/`XADD MAXLEN` policies.

```text
T0: XADD stream entryId=3000-0
T1: XREADGROUP -> puts 3000-0 in PEL
T2: XTRIM/retention evicts entry 3000-0 from Stream data
T3: Worker restarts, tries to retry 3000-0
    -> payload may already be gone
```

In Redis 7.0+, when `XAUTOCLAIM` encounters a PEL entry whose source record no longer exists in the Stream, it cleans up that PEL metadata and returns the ID in the deleted-IDs list. This **does not restore the payload**.

### 13.1. Preventing Loss of Unprocessed Payloads

- Size retention beyond **worst-case consumer lag**, outage duration, and retry/redrive windows.
- Monitor consumer group lag, pending counts, idle ages, trimmed counts, and backlogs before reducing `MAXLEN`/`MINID`.
- Never use `XTRIM` to "fix" pending errors without analyzing the impact on all groups.
- For zero-loss data, keep a **durable external event source** or matching recovery mechanism outside Redis.
- When orphaned entries occur, emit metrics/alerts and reconcile by `eventId`/DB; never blindly ACK missing payloads as "succeeded" without a business decision.

Deletion/trimming options affecting the PEL vary in newer Redis releases, so operators must verify explicit policy behavior; **never assume every delete command preserves recoverability**.

## 14. Redis Cluster, ACLs, and Consumer Ownership

`XREADGROUP`, `XPENDING`, `XCLAIM`, `XAUTOCLAIM`, and `XACK` in this lesson primarily target **one Stream key**, routing by that key's hash slot. When moving entries to a DLQ with a multi-key transaction or reading multiple Streams in one call, respect Redis Cluster rules.

Namespace example using hash tags:

```text
events:{tenant42}:orders
events:{tenant42}:orders:dlq
retry:{tenant42}:orders
```

Keys sharing a hash tag can participate in a multi-key Redis transaction on Cluster, though putting all heavy keys in one slot risks a **hot slot**. Never force every tenant into a single global hash tag solely for transaction convenience.

### 14.1. Security and Authorization

- Consumers should hold read/ACK/claim permissions only for required Streams and groups.
- Separate permissions for producers, consumers, recovery workers, and DLQ operators where feasible.
- Prevent tenant A's consumer from claiming tenant B's messages via untrusted client-supplied key/consumer names.
- Encrypt Redis connections with TLS, enforce ACLs, protect PII in payloads, and avoid logging sensitive raw contents.
- Audit **redrive**/discard operations on DLQs, as they alter processing state.

## 15. Java / Spring Data Redis: Safe Read Loop and ACK

Java applications can use Lettuce, Jedis, or Spring Data Redis. Example using `StringRedisTemplate` and `StreamOperations`:

```java
import java.time.Duration;
import java.util.List;

import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.connection.stream.StreamReadOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OrderStreamConsumer {
    private static final String STREAM = "events:{tenant42}:orders";
    private static final String GROUP = "order-workers";
    private final StringRedisTemplate redis;

    public OrderStreamConsumer(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void pollNew(String consumerName) {
        List<MapRecord<String, Object, Object>> records =
            redis.opsForStream().read(
                Consumer.from(GROUP, consumerName),
                StreamReadOptions.empty()
                    .count(10)
                    .block(Duration.ofSeconds(3)),
                StreamOffset.create(STREAM, ReadOffset.lastConsumed())
            );

        if (records == null || records.isEmpty()) {
            return; // timeout or no new data
        }

        for (MapRecord<String, Object, Object> record : records) {
            try {
                // handleIdempotently must commit business data
                // before returning successfully.
                handleIdempotently(record);
                redis.opsForStream().acknowledge(STREAM, GROUP, record.getId());
            } catch (Exception ex) {
                // Do not ACK until processing or DLQ write succeeds.
                logAndScheduleRecovery(record.getId().getValue(), ex);
            }
        }
    }

    private void handleIdempotently(MapRecord<String, Object, Object> record) {
        // Skeleton example: validate -> DB transaction ->
        // unique eventId -> commit, not a complete implementation.
    }

    private void logAndScheduleRecovery(String id, Exception ex) {
        // Log only safe metadata; manage retry budget/alerts
        // in the real implementation.
    }
}
```

**What to understand before copying this code:**

- `ReadOffset.lastConsumed()` paired with `Consumer.from(...)` reads **new entries** per group state. On restart, you **need a separate flow to drain own pending items or claim other workers' pending items**, rather than running `pollNew()` alone.
- `acknowledge(...)` maps to `XACK`; invoke it **after** the DB commits or after failure records are written to the DLQ per policy.
- `handleIdempotently(...)` and `logAndScheduleRecovery(...)` are **illustrative stubs**, not a full production consumer.
- APIs, serializers, and generics can vary by Spring Data Redis version; verify methods/overloads against your project's dependency. Inside pipelines/transactions, return values behave differently from synchronous calls.
- **Do not share one blocking connection across too many workers** if connection pools are small; configure read timeouts, reconnects, and graceful shutdown properly.

### 15.1. Pseudocode for a Dedicated Recovery Loop

```text
onStartup:
    ensureConsumerGroupExists()
    if restartingWithSameConsumerName:
        drainMyPendingWithXREADGROUP(start=0, boundedBatch)

everyRecoveryInterval:
    cursor = "0-0"
    repeat:
        nextCursor, entries, missing = XAUTOCLAIM(
            stream, group, workerName, minIdleMs, cursor, COUNT 100
        )
        for entry in entries:
            validateAndProcessIdempotently(entry)
            if success:
                XACK entry
            else:
                classifyRetryOrDLQ(entry)
        reportMissingPayload(missing)
        cursor = nextCursor
    until cursor == "0-0"

mainReadLoop:
    XREADGROUP ... BLOCK finiteTimeout ... STREAMS stream ">"
    processWithAckAfterCommit()
```

Coordinate pending scans with new-entry reads so consumers do not ingest more jobs than they can finish. Redis commands facilitate reclaiming, yet **defining processing success and safe ACK timing** rests with the application.

## 16. Operations: Metrics, Monitoring, and Remediation Playbooks

Inspection commands on a real Stream:

```bash
redis-cli XINFO STREAM lab:stream:recover:main
redis-cli XINFO GROUPS lab:stream:recover:main
redis-cli XINFO CONSUMERS lab:stream:recover:main jobs
redis-cli XPENDING lab:stream:recover:main jobs
redis-cli XPENDING lab:stream:recover:main jobs - + 20
redis-cli XLEN lab:stream:recover:main
redis-cli INFO memory
redis-cli SLOWLOG GET 10
```

| Metric / Signal | Meaning | Action When Abnormal |
| --- | --- | --- |
| **pending count** | Delivered, un-ACKed entries | Check slow workers, dependency errors, missing payloads |
| **oldest pending idle** | Time since pending item was last delivered/claimed | Consider reclaiming once past threshold |
| **group lag** (when available) | Estimated undelivered entries in group | Scale capacity, check producer throughput |
| **processing latency p95/p99** | Business handler duration | Tune timeouts, concurrency, and min idle |
| **retry / DLQ rate** | Rate of transient vs. permanent errors | Classify causes, deploy fixes |
| **missing payload / orphan PEL** | Entry trimmed/deleted before recovery | Audit retention, backups/outboxes, and data loss |
| **Redis memory, stream length** | Long-term storage pressure | Optimize payloads, retention, key counts |
| **duplicate business event rate** | Repeated deliveries by `eventId` | Evaluate timeouts, failovers, idempotency |

**Do not monitor only `XLEN`**: a Stream can remain long even after groups ACK everything. Conversely, trimming a Stream down to few entries does not prove no pending or lost jobs exist.

### 16.1. Playbook When Pending Spikes Suddenly

1. Isolate Redis, network, or dependency faults via client, Redis, and application metrics.
2. Inspect `XINFO GROUPS`, `XINFO CONSUMERS`, and `XPENDING` to locate which group/consumer holds jobs.
3. Check mean and p99 processing times before adjusting `min-idle-time`.
4. Pause/throttle producers or cap concurrency if the system is overloaded.
5. Recover old consumer pending items; if dead, run `XAUTOCLAIM` with a safe idle threshold.
6. Verify idempotent consumers, proper backoff, and DLQ routing before bulk reprocessing.
7. Watch pending shrink without unbounded DLQ growth or duplicate side effects.

### 16.2. Playbook When a Message Never Succeeds

1. Identify `eventId`, `originalEntryId`, `schemaVersion`, and error code.
2. Confirm whether retries can fix it; never retry broken schemas forever.
3. For permanent errors, write safe metadata to the DLQ; ACK only after saving the decision.
4. Add regression tests to prevent recurring faults on future events.
5. Once producers/consumers are patched, run controlled redrives, reconcile results, and update status.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Reading with `XREADGROUP` means the message is done." | It is only **delivered** and normally needs `XACK` |
| "`XACK` deletes the message from the Stream." | `XACK` removes **group** pending state, not the Stream entry |
| "`XLEN` is unprocessed job count." | `XLEN` counts retained entries, not group backlog |
| "Restarting only needs `XREADGROUP` with `>`." | `>` does not re-read old pending items |
| "A new consumer using `0` reads every consumer's pending." | Reading pending with ID ≠ `>` fetches **only that consumer's pending** |
| "Long `XPENDING` idle proves the worker died." | Worker may be alive yet slow or paused in GC |
| "`XAUTOCLAIM` always returns `COUNT` entries." | It scans by cursor and can return fewer or empty |
| "`XAUTOCLAIM` 0 ms is safe in production." | Can steal from live workers, causing parallel duplicates |
| "Delivery count always equals business attempt count." | Re-reads and claims affect that counter |
| "Retries after timeout never cause duplicate effects." | **Idempotency** is mandatory |
| "ACKing before DB commit to cut pending is safe." | Crashes cause silent job loss |
| "`MULTI`/`EXEC` rolls back like SQL transactions." | Does not auto-roll back runtime errors in `EXEC` |
| "Writing DLQ guarantees `XACK` succeeded." | Must check replies, errors, and retry logic |
| "`XTRIM` never impacts pending." | Payloads can be evicted while PEL metadata remains |
| "`XINFO GROUPS` always gives exact lag." | Depending on version, state, and trim history, lag may be unavailable |
| "Multiple groups on one Stream share one PEL." | Each group keeps its own PEL state |
| "Redis Streams guarantee exactly-once with DBs." | Requires target transactions, idempotency, and coordination |
| "DLQ needs only error ID, not payload/source info." | Triage/redrives require sufficient sanitized metadata |

## 18. Review Questions and Applied Exercises

1. Why does an entry after `XREADGROUP` still count in `XLEN`? Which Redis state does `XACK` modify?
2. A worker receives three entries and crashes. Upon restarting with the **same consumer name**, which command re-reads its own pending items?
3. Why does `XREADGROUP ... >` fail to rescue pending entries from another dead consumer?
4. What information does detailed `XPENDING` provide, and why does delivery count not necessarily equal business failure count?
5. When do you use `XCLAIM` vs. `XAUTOCLAIM`? What role does cursor `0-0` play?
6. An entry legitimately takes 2 minutes to process, yet recovery uses `min-idle-time=10s`. What is the risk?
7. The DB committed yet `XACK` timed out. How do you prevent duplicate side effects upon redelivery?
8. An event carries an unsupported `schemaVersion`. Should you retry forever or move to a DLQ? When should you wait for a consumer upgrade?
9. Why use backoff + jitter when a downstream API returns 503 to all workers?
10. Does a Redis transaction with `XADD DLQ` and `XACK` guarantee exactly-once across Redis and a database? Why or why not?
11. In Redis Cluster, when does moving to a DLQ inside a transaction trigger `CROSSSLOT`? Design key names with an appropriate hash tag.
12. When `XTRIM` evicts an un-ACKed entry, what happens to the PEL and payload? How should consumers react?
13. A group shows `XLEN=1000` yet everything is ACKed. Which metrics confirm backlog and pending state?
14. Write pseudocode for a recovery worker: read own pending, scan/claim dead consumers' pending, process idempotently, and ACK after commit.
15. Propose a DLQ policy for an order stream covering `eventId`, `originalEntryId`, `attemptCount`, error classification, retention, redrives, monitoring, and access controls.

**Takeaway:** Redis Streams provide **stateful delivery** via consumer groups and the PEL. `XREADGROUP ... >` pulls new entries; `XREADGROUP ... 0` lets a consumer re-read **its own** pending entries; `XPENDING` observes, while `XCLAIM`/`XAUTOCLAIM` transfer ownership of sufficiently idle entries. **Only `XACK` after business commits or once failure-handling records are safely saved.** Retries need limits, backoff, and idempotency; unprocessable messages belong in a DLQ with enough context for triage. Trimming, failovers, and persistence limits can still drop payloads or create duplicates, so Java applications must coordinate retention, monitoring, and authoritative business data sources.
