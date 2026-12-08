# XTRIM, XDEL, and Retention Limits

Redis **Streams** is a data structure storing a sequence of records (*entries*) in ascending ID order. Each entry has an ID and field–value pairs; multiple producers can append data with `XADD`, while clients or **consumer groups** read and process with `XREAD` and `XREADGROUP`. Streams are useful for application events, task queues, change logs, and integration pipelines, yet if data is continuously written without a cleanup policy, the entry count and memory usage keep growing.

The two key lifecycle-management commands are **`XTRIM`**, which evicts old entries past a threshold, and **`XDEL`**, which deletes one or more entries by specific ID. Deletion decisions go beyond capacity: **an entry delivered to a consumer but not yet acknowledged may still sit in the Pending Entries List (PEL)**. If entry contents are removed before processing finishes, re-reading cannot recover the lost payload.

This lesson belongs to the **Streams** chapter of the Redis module. The focus is on distinguishing keeping at most N entries, keeping data past an ID/time marker, selective deletion, consumer group handling, and building observable, testable, and recoverable retention limits.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain why Streams need a **retention** policy and why a Redis key's TTL cannot replace per-entry retention.
- Use `XTRIM ... MAXLEN` and `XTRIM ... MINID`, distinguishing exact `=` from approximate `~` trimming.
- Understand return values, complexity, and the limits of `LIMIT` in trimming operations.
- Use `XDEL key id [id ...]` for selective entry deletion; understand the difference between lowering entry count and immediately reclaiming memory.
- Recognize the impact of trimming/deletion on consumer groups and PELs, including **references remaining while payloads are deleted**.
- Distinguish pre-existing `XDEL`/`XTRIM` behavior from `KEEPREF`, `DELREF`, `ACKED`, `XDELEX`, and `XACKDEL` introduced in Redis 8.2.
- Design policies by capacity, time, and acknowledgement status; test before applying to production data.

## 2. Streams Model and Three Easily Confused Concepts

A Stream can be pictured as follows:

```text
Redis key: events:orders         Type: stream

Entry ID           Payload
1000-0             type=created   orderId=O-1
2000-0             type=paid      orderId=O-1
3000-0             type=created   orderId=O-2
4000-0             type=shipped   orderId=O-1
5000-0             type=paid      orderId=O-2

     Lower / older IDs   ───────────────→   Higher / newer IDs
       XTRIM removes from the head of the Stream (lowest IDs) first
```

Concepts:

| Concept | Meaning |
| --- | --- |
| **Stream key** | Redis key holding the entire stream, e.g. `events:orders` |
| **Entry ID** | Ordered identifier such as `1700000000000-0`, not an independent Redis key |
| **Entry payload** | Field–value pairs inside an entry |
| **Stream length** | Number of entries currently retained in the Stream, read via `XLEN` |
| **Consumer group** | Group of consumers coordinating Stream reads, maintaining independent state |
| **PEL** | List of references to entries delivered to a group but not yet `XACK`ed |

Core takeaway: **the Stream, entries, and PEL are not the same object**. `XDEL` or `XTRIM` can delete payloads from the Stream while entry references remain in the PEL. Conversely, `XACK` removes pending references for **one group** without automatically deleting entry payloads from the Stream.

### 2.1. What Does a Stream ID Signify?

IDs normally have the form:

```text
<millisecondsTime>-<sequence>

1700000000000-0
1700000000000-1
1700000000001-0
```

When using `XADD key * ...`, Redis generates increasing IDs usually tied to server millisecond time and a sequence counter. Applications can also supply valid IDs obeying monotonic increase rules. **An ID is not guaranteed proof of when an event actually occurred**, especially when producers pass custom IDs or events arrive late.

Because `XTRIM MINID` compares **IDs**, rather than querying a `createdAt` field inside the payload, a policy like "keep 7 days by event time" must carefully define how IDs are generated and which clock source is used.

### 2.2. Practice Creating a Small Stream

The following example uses fixed IDs for predictability and should only run on a test key:

```redis
DEL demo:stream:trim
XADD demo:stream:trim 1000-0 type created orderId O-1
XADD demo:stream:trim 2000-0 type paid orderId O-1
XADD demo:stream:trim 3000-0 type created orderId O-2
XADD demo:stream:trim 4000-0 type shipped orderId O-1
XADD demo:stream:trim 5000-0 type paid orderId O-2
XLEN demo:stream:trim
XRANGE demo:stream:trim - +
```

With no other operations mutating data, `XLEN` returns `5` and `XRANGE` returns all five entries in ascending ID order. In production, producers normally let Redis generate IDs:

```redis
XADD events:orders * type created orderId O-123
```

Fixed sample IDs like `1000-0` just make practice output deterministic; do not use them as production event IDs in 2026.

## 3. Why Are Retention Limits Needed?

Unlike queues that store only unconsumed items, **reading a Stream does not delete entries**:

- `XREAD` reads data without deleting entries.
- `XREADGROUP` delivers data and can place IDs in the PEL.
- `XACK` confirms processing within a group, normally clearing only pending state.
- Without trimming or deletion, already read/acknowledged entries continue occupying space.

```mermaid
flowchart LR
    P["Producer"] -->|"XADD"| S["Redis Stream"]
    S -->|"XREADGROUP"| C["Consumer"]
    C -->|"XACK"| G["Group PEL updated"]
    S -->|"XTRIM / XDEL"| D["Entry removed from Stream"]
    G -.->|"Does not auto-delete payload"| S
```

Retention policies usually target one or more goals:

1. **Bound capacity:** retain only roughly the latest 100,000 events.
2. **Bound data age:** retain only events from the last 7 days.
3. **Clean up only when processed:** avoid evicting entries consumer groups still need.
4. **Legal/privacy compliance:** delete a specific entry containing data that must be purged.
5. **Control operational costs:** prevent unbounded memory growth and avoid sudden huge cleanup pauses.

The first three goals can **conflict**: if consumers process slower than data is written, you cannot simultaneously guarantee "never lose unprocessed entries" and "the Stream always holds at most N entries" under all conditions. You must prioritize, monitor, and plan storage or recovery paths.

## 4. XTRIM: Trimming from the Head of the Stream Past a Threshold

### 4.1. Syntax

```redis
XTRIM key MAXLEN [= | ~] count [LIMIT count]
XTRIM key MINID  [= | ~] id    [LIMIT count]
```

In Redis **8.2 and above**, the command adds consumer-group reference control options at the end:

```redis
XTRIM key <MAXLEN | MINID> [= | ~] threshold [LIMIT count] [KEEPREF | DELREF | ACKED]
```

In these syntaxes, `<...>` and `[...]` indicate placeholders/options—**do not type those literal brackets** into `redis-cli`. On versions not yet supporting `MINID`, `LIMIT`, or `ACKED`, use syntax valid for that version.

`XTRIM`:

- Evicts entries **with the lowest IDs** first to satisfy the retention target.
- Returns **the actual number of entries removed from the Stream** in that call.
- Does not return the deleted payloads.
- Does not turn into a background scheduled job: cleanup happens only when the application sends `XTRIM` or uses inline trimming with `XADD`.

If the threshold is already satisfied, the return value is `0`. Complexity depends on how many entries are removed, though Redis optimizes freeing multi-entry macro nodes; do not assume "every call has identical latency" when eviction counts differ dramatically.

## 5. XTRIM MAXLEN: Keeping at Most a Given Number of Entries

`MAXLEN` is a **count-based** policy: retain entries with newer **IDs**, evicting from the start of the Stream until the threshold is met.

### 5.1. Exact Trimming with the Equals Sign

Continuing the five-entry example from `1000-0` to `5000-0`:

```redis
XTRIM demo:stream:trim MAXLEN = 3
XLEN demo:stream:trim
XRANGE demo:stream:trim - +
```

Assuming unmodified data:

```text
XTRIM -> (integer) 2
XLEN  -> (integer) 3

XRANGE remaining:
3000-0
4000-0
5000-0
```

Entries `1000-0` and `2000-0` were evicted. The `=` sign specifies **exact trimming**, which is also the default:

```redis
XTRIM demo:stream:trim MAXLEN 3
```

Without Redis 8.2's ACK-protection options, exact trimming reduces the Stream to at most N entries even if consumers have not finished processing older ones.

### 5.2. MAXLEN Is Not an Entry TTL

`MAXLEN 1000` limits **entry count**, not 1,000 seconds and not 1,000 MB. If 10,000 events arrive in one minute, keeping 1,000 entries retains only a tiny slice of history. If only 1 entry arrives per minute, 1,000 entries span many days.

Therefore, size `MAXLEN` based on write rate and consumption headroom:

\[
\text{entries to retain} \approx
\text{average write rate (entries/s)}
\times \text{desired retention duration (s)}
\]

This is only a **rough estimate**. Traffic bursts, slow consumers, retries, varying payload sizes, and un-ACKed items all alter real outcomes significantly.

### 5.3. Approximate Trimming with `~`

```redis
XTRIM events:orders MAXLEN ~ 1000
```

The `~` modifier lets Redis optimize cleanup along internal storage structures. Because Streams pack entries into macro nodes, freeing whole nodes is cheaper than deleting individual entries.

Consequences:

- The Stream can **retain more than 1,000 entries** after approximate trimming.
- A trim call on a small Stream may evict **0 entries** even when length slightly exceeds the target.
- Do not write assertions expecting `XLEN == 1000` right after an approximate trim.
- Usually more efficient under continuous high write throughput.

`~` is an **approximation contract**, not an immediate hard cap. If a strict cap is a safety or compliance mandate, evaluate exact trimming or an alternative mechanism.

### 5.4. Bounded Outcomes Under ACK Protection

In Redis 8.2+, `XTRIM ... ACKED` can **retain more entries than `MAXLEN`** if some entries have not yet been acknowledged by all consumer groups. That is not a trimming bug: retention here prioritizes preserving data groups still need.

Do not conclude Redis is broken from `XLEN > MAXLEN` when using `~`, `LIMIT`, or `ACKED`.

## 6. XTRIM MINID: Evicting Entries with IDs Below a Threshold

`MINID` is supported since **Redis 6.2**. Instead of keeping N entries, it trims by a **Stream ID boundary**:

```redis
XTRIM key MINID = minimum-id
```

Redis removes entries with IDs **strictly less than** `minimum-id` and retains entries with IDs **equal to or greater than** the threshold.

### 6.1. Deterministic Example

```redis
DEL demo:stream:minid
XADD demo:stream:minid 1000-0 e a
XADD demo:stream:minid 2000-0 e b
XADD demo:stream:minid 3000-0 e c
XADD demo:stream:minid 4000-0 e d
XTRIM demo:stream:minid MINID = 3000-0
XRANGE demo:stream:minid - +
```

`XTRIM` returns `2` when only those four entries exist. The Stream keeps `3000-0` and `4000-0`.

**The threshold is exclusive on the evicted side**: `ID < 3000-0` is removed; `3000-0` is kept. This distinction matters when computing time cutoffs or aligning with checkpoints.

### 6.2. `MINID` and "Keep N Days" Are Not Automatically Equivalent

Suppose you want to drop auto-generated IDs older than some **Unix milliseconds threshold**:

```redis
XTRIM events:orders MINID ~ 1760000000000-0
```

This is a syntax example; the epoch value merely illustrates a cutoff, not "7 days before now". In production, compute the cutoff dynamically from a chosen clock source.

If IDs are Redis-generated from the server clock and the app supplies an appropriate epoch cutoff, `MINID` helps keep history **roughly aligned with Redis write time**. However:

- Producer-supplied manual IDs may not reflect wall-clock time.
- Late events may carry an old `occurredAt` field alongside a fresh ID.
- Application and Redis clocks can skew.
- `~` can retain entries older than the cutoff for structural efficiency.
- No `XTRIM` runs automatically every minute if the Stream gets no writes and no cleanup job runs.

Never equate `MINID` with querying a timestamp field inside the payload. If retention must strictly follow **actual event time**, design ID generation, clock sources, and cleanup accordingly.

### 6.3. MAXLEN or MINID?

| Requirement | Option to Consider | Reason |
| --- | --- | --- |
| Keep roughly the newest 50,000 events | `MAXLEN ~ 50000` | Simple entry-count bound |
| Keep records from a Stream ID boundary onward | `MINID = id` | Clear ID boundary |
| Keep ~24 hours of auto-ID data | `MINID ~ cutoff-ms-0` | Approximates a time window |
| Do not delete entries awaited by groups | `ACKED` in Redis 8.2 or coordinated retention | Entry count may exceed threshold |
| Remove a specific bad/sensitive entry | `XDEL` / `XDELEX` | Avoids trimming the whole head |

## 7. LIMIT: Bounding Work in a Single Trim Pass

`LIMIT count` (Redis 6.2+) caps the **number of entries Redis inspects during a trim pass**, usually paired with `~` so no single command scans too many entries.

```redis
XTRIM events:orders MAXLEN ~ 100000 LIMIT 1000
```

Do not confuse:

- `MAXLEN 100000`: target retained entry count.
- `LIMIT 1000`: cap on **inspection work** in one trim pass.
- Return value of `XTRIM`: entries **actually evicted**.

`LIMIT` is neither the number of entries that must be deleted nor the Stream's max length. When clearing huge backlogs during maintenance, batch cleanup appropriately, measure latency, and avoid impacting foreground workloads.

In Redis semantics, omitting `LIMIT` uses a default bound derived from macro-node entry counts. Setting `LIMIT 0` disables that cap—so `LIMIT 0` **does not mean "evict nothing"**.

Do not assume `LIMIT` works with exact trimming: verify syntax constraints and your server's exact version, favoring `LIMIT` alongside `~` in operational setups.

## 8. Trimming on Write with XADD

A straightforward way to cap a Stream continuously is trimming inline when adding entries:

```redis
XADD events:orders MAXLEN ~ 100000 * type created orderId O-123
```

This both appends the new entry and applies an approximate cap around 100,000 entries. It is popular because it needs no separate cleanup job to prevent unbounded growth **while the Stream receives writes**.

ID-based inline trimming is also available on supported versions:

```redis
XADD events:orders MINID ~ 1760000000000-0 * type created orderId O-124
```

Notes:

1. `XADD` returns the **new entry's ID**, not the count of trimmed entries.
2. Inline trimming can still evict entries not yet processed by consumers under default behavior.
3. `~` remains an approximate bound, not a promise that `XLEN` equals the limit.
4. Time-based policies require **recomputing the `MINID` cutoff**; never hardcode a static epoch in code.
5. Without new `XADD` calls, a Stream will not self-trim merely because wall-clock time advanced past retention. A scheduled `XTRIM MINID` job may still be necessary.

### 8.1. Should You Combine MAXLEN and MINID?

Each `XTRIM` invocation selects **one** strategy. If a problem needs both an entry cap and an age cap, the application can combine two operational policies—such as writing with `MAXLEN ~ N` and running a scheduled `MINID ~ cutoff` job.

However, **neither cap automatically protects unprocessed entries**. When consumers fall behind, count/time cleanup can erase data before consumers read it. When zero data loss is required, gate deletion on consumption state or keep an external durable store.

## 9. XDEL: Deleting Specific Entries by ID

Unlike `XTRIM`, `XDEL` does not trim from the head by a general rule. It deletes **the exact listed IDs**:

```redis
XDEL key id [id ...]
```

`XDEL` has existed since Redis 5.0. Its return value is the **number of entries actually deleted from the Stream**, not the number of IDs passed and not bytes freed.

### 9.1. Selective Deletion Example

```redis
DEL demo:stream:xdel
XADD demo:stream:xdel 1000-0 type keep
XADD demo:stream:xdel 2000-0 type remove
XADD demo:stream:xdel 3000-0 type keep
XDEL demo:stream:xdel 2000-0
XRANGE demo:stream:xdel - +
XLEN demo:stream:xdel
```

Expected result:

```text
XDEL -> (integer) 1
XRANGE -> 1000-0 and 3000-0 remain
XLEN -> (integer) 2
```

Deleting `2000-0` **does not renumber** `3000-0` to `2000-0`. Stream IDs are not contiguous array indices; gaps after deletion are normal.

### 9.2. Deleting Multiple IDs and Re-Calling

```redis
XDEL demo:stream:xdel 1000-0 2000-0 9999-0
```

Assuming only `1000-0` still exists, the result is `1`. `2000-0` was already deleted and `9999-0` never existed, so neither increments the count.

Re-sending the same `XDEL` command deletes nothing further unless those IDs were somehow recreated. Still, **`XDEL` being idempotent on Stream contents does not make every downstream business step idempotent**: PEL references or external side effects may still exist.

### 9.3. XDEL Does Not Guarantee Immediate Memory Reclamation

Redis packs Streams into internal multi-entry nodes. `XDEL` removes one entry, yet other entries can remain inside the same node, so memory does not necessarily drop immediately. For bulk age- or count-based cleanup, `XTRIM` is generally much better suited for freeing memory than deleting IDs one by one with `XDEL`.

Conversely, when you need to remove **a specific entry in the middle of a Stream**, `XDEL` is the right tool.

### 9.4. XDEL Does Not "Rewind" Stream IDs

Even if the entry with the highest ID is deleted, Redis preserves Stream metadata such as the highest ID ever generated. Never assume a subsequent `XADD` can reuse an old ID simply because `XDEL` removed that entry.

A Stream can have `XLEN = 0` while still retaining metadata and consumer groups. Therefore do not infer from "zero entries" that the key vanished and all historical state was reset.

## 10. Danger Zone: The PEL Can Still Reference Deleted Entries

For consumer groups, Redis tracks delivered yet un-`XACK`ed entries in the **Pending Entries List**. This is why retention must be designed alongside consumption.

### 10.1. Example with a Pending Entry

Prepare a test Stream:

```redis
DEL demo:stream:pel
XADD demo:stream:pel 1000-0 type start
XADD demo:stream:pel 2000-0 type next
XGROUP CREATE demo:stream:pel workers 0
XREADGROUP GROUP workers consumer-1 COUNT 1 STREAMS demo:stream:pel >
XPENDING demo:stream:pel workers
```

After `XREADGROUP`, entry `1000-0` was delivered to `consumer-1` and is pending until `XACK`ed. Suppose it has **not finished processing**:

```redis
XDEL demo:stream:pel 1000-0
XRANGE demo:stream:pel - +
XPENDING demo:stream:pel workers
```

Entry `1000-0` is gone from the Stream, yet under standard `XDEL` behavior **its reference can remain in the PEL**. Re-reading pending items cannot recover the deleted payload; depending on command and version, applications may observe a null entry or see stale references cleaned up during recovery operations.

Consequences:

- Consumers cannot reprocess the message from its original payload.
- Monitoring may show a pending ID for which `XRANGE` no longer returns a payload.
- Code that counts PEL entries assuming "every job can still be retried" is wrong.

### 10.2. XTRIM Has the Same Issue

```redis
XTRIM demo:stream:pel MAXLEN = 1
```

If a Stream has `1000-0` and `2000-0`, trimming to one entry evicts `1000-0` **even though the consumer never ACKed it**. Prior to Redis 8.2's new modes, trimming by default never asks consumer groups if they finished.

```mermaid
flowchart TD
    A["XREADGROUP delivers entry 1000-0"] --> B["PEL: 1000-0 still un-ACKed"]
    B --> C["XDEL or XTRIM evicts payload 1000-0"]
    C --> D["Stream no longer holds entry 1000-0"]
    C --> E["PEL may still retain ID 1000-0"]
    D --> F["Cannot recover payload from PEL alone"]
    E --> F
```

**The PEL is delivery state, not a copy of the payload.** This is the single most critical principle when designing retention for Streams with consumer groups.

### 10.3. XACK Does Not Delete Entries Either

```redis
XACK demo:stream:pel workers 1000-0
```

`XACK` clears pending status for that ID in group `workers` if present. It **does not remove the entry from the Stream** and cannot restore an entry deleted by `XDEL`/`XTRIM`. Once Redis removed the payload, ACKing only cleans up leftover reference state rather than recovering data.

A Stream can have **multiple consumer groups**: ACKing in group A does not mean group B read or ACKed that same entry.

## 11. Redis 8.2+: KEEPREF, DELREF, and ACKED

Starting in **Redis 8.2**, `XTRIM` and inline trimming in `XADD` offer options controlling consumer-group references. Redis 8.2 also introduced `XDELEX` and `XACKDEL` for granular deletion control.

### 11.1. Three Reference Modes

| Mode | When Is the Entry Removed from the Stream? | PEL Reference Handling | Risk / Characteristics |
| --- | --- | --- | --- |
| `KEEPREF` | Per trim threshold or delete ID | **Keeps** existing references | PEL IDs may remain without payloads |
| `DELREF` | Per trim threshold or delete ID | **Deletes** references from consumer groups | Can erase pending traces of unfinished work |
| `ACKED` | Only when read and ACKed by **all** attached groups | Preserves entries still awaiting processing | Stream may grow past count limits |

**`KEEPREF` is the default** for `XTRIM` to preserve compatibility with pre-8.2 behavior. If a Stream has no consumer groups, reference modes have no practical effect.

### 11.2. XTRIM Syntax with Reference Modes

```redis
XTRIM events:orders MAXLEN ~ 100000 KEEPREF
XTRIM events:orders MAXLEN = 100000 ACKED
XTRIM events:orders MINID = 1760000000000-0 DELREF
```

These represent **three distinct policy choices**, not three commands to run back-to-back blindly:

- `KEEPREF`: prioritizes enforcing the trim threshold while keeping old pending state.
- `ACKED`: prioritizes not deleting entries un-ACKed by all groups, allowing growth past threshold.
- `DELREF`: aggressively purges both entries and PEL references, accepting loss of pending tracking.

Note: never run `DELREF` just to lower `XPENDING` numbers; doing so hides unfinished work.

### 11.3. Inline Trimming with XADD Since Redis 8.2

Example:

```redis
XADD events:orders ACKED MAXLEN ~ 100000 * type updated orderId O-125
```

Adding `ACKED` when trimming prevents removing entries not yet acknowledged by every group. This can let the Stream exceed 100,000 entries if a group slows down or stalls. Applications must monitor and handle stalled consumers.

### 11.4. XDELEX: Extended Version of XDEL

**Do not append `ACKED` or `DELREF` directly to legacy `XDEL` syntax.** Redis 8.2 provides a dedicated command:

```redis
XDELEX key [KEEPREF | DELREF | ACKED] IDS numids id [id ...]
```

Example:

```redis
XDELEX events:orders ACKED IDS 2 1700000000000-0 1700000000001-0
```

Here `IDS 2` specifies **two IDs** follow. The `ACKED` option allows deleting only entries acknowledged by all attached groups; any entry not meeting that condition is preserved.

With `DELREF`, `XDELEX` can remove PEL references too—including dangling references whose Stream entries were already deleted. Use cautiously since you can no longer rely on the PEL for job recovery afterward.

### 11.5. XACKDEL: Conditional Acknowledge and Delete

Redis 8.2 adds `XACKDEL` to combine group acknowledgement with conditional deletion:

```redis
XACKDEL key group [KEEPREF | DELREF | ACKED] IDS numids id [id ...]
```

Example:

```redis
XACKDEL events:orders workers ACKED IDS 1 1700000000000-0
```

This acknowledges the entry for group `workers` and deletes the payload only if `ACKED` is satisfied across other groups. It is useful for multi-group workflows, **without replacing completing business effects and ACKing in the right order**.

`XDELEX` and `XACKDEL` do not exist on Redis 7.x or 8.0. Verify both server and client versions before using them; never write code assuming all Redis deployments support them.

## 12. Designing Retention for Three Goals

### 12.1. Count-Based: Bounding Relative Memory

**Use case:** telemetry data only needs roughly the newest 50,000 entries, and older data can be dropped by policy.

```redis
XADD telemetry:{device42}:events MAXLEN ~ 50000 * temp 27.5
```

Benefit: simple, embeds trimming directly on the write path. Limitation: 50,000 entries **do not equal a fixed byte budget**; large payloads and metadata structures also consume RAM.

If telemetry feeds consumer groups, assess whether entries can be trimmed before consumers keep up. Never pick `MAXLEN` from average QPS alone; account for peak bursts and worst-case consumer downtime.

### 12.2. Time-Based: Sliding Window

**Use case:** retain roughly seven days of data based on Redis-clock-generated Stream IDs.

In the application or an operational job:

```text
cutoffMs = nowEpochMs - 7 * 24 * 60 * 60 * 1000
minId = cutoffMs + "-0"
XTRIM events:orders MINID ~ minId
```

If an exact ID cutoff is wanted:

```redis
XTRIM events:orders MINID = 1760000000000-0
```

The epoch example above is static, not dynamic. Time is computed in **Unix milliseconds** from a reliable clock source. You can compare Redis's `TIME` command with client clocks—never confuse `TIME`'s seconds with Stream ID milliseconds.

Caveats:

- `MINID` ignores any `timestamp` field inside the payload.
- Data with IDs older than the cutoff is removed in ID order even if unprocessed.
- Late-arriving data given a fresh ID can remain longer than its true event age.
- Scheduled cleanup must handle job failures, and ensures retention still runs even when the Stream receives few new writes.

### 12.3. Processing-Status-Based: Prioritizing Data Safety

**Use case:** entries are deleted only after both `billing` and `analytics` groups acknowledge processing.

On Redis 8.2+, consider:

```redis
XTRIM events:orders MAXLEN ~ 100000 ACKED
```

Or when finishing an ID in a group, use `XACKDEL ... ACKED` to combine acknowledgement and conditional deletion. However:

- If one group stops reading or ACKing, the Stream keeps growing.
- Newly created groups, destroyed groups, and recovery rules affect operational semantics.
- `ACKED` does not replace backups, replay archives, duplicate handling, or data consistency outside Redis.

On Redis versions prior to 8.2, applications must coordinate group progress and retention externally, or store durable history in a system with matching contracts. Checking `XPENDING == 0` for one group is insufficient because an entry may **never have been read by another group yet**.

### 12.4. When Requirements Conflict

Suppose a system must simultaneously guarantee:

1. Stream never exceeds 100,000 entries.
2. Never delete entries not yet processed by all groups.
3. Producers always write without throttling or blocking.

If consumers stay offline for a long stretch, all three cannot hold indefinitely with a single Stream alone. A business decision is required: allow more memory, apply backpressure/throttle producers, offload data to durable storage, scale consumer capacity, or accept bounded data loss per SLA.

## 13. Interaction with Redis TTL, Eviction, and Persistence

### 13.1. TTL Applies to the Entire Stream Key

```redis
EXPIRE events:orders 3600
TTL events:orders
```

`EXPIRE` attaches an expiration to the **entire Redis key**, not individual entries. When the key expires, every entry and all consumer-group state under that Stream vanish.

Never put a 1-hour TTL on a Stream holding jobs that must last 7 days. To keep entries by age, use `MINID` or an appropriate mechanism; if you want an entire session stream wiped after a window, key-level TTL fits—provided losing the whole Stream is intended.

Appending via `XADD` on an existing key does not automatically reset the key's TTL. Thus an actively written Stream can still expire abruptly when its previously set deadline arrives.

### 13.2. Eviction Is Not Trimming

When Redis hits its memory limit and runs an eviction policy, a **Redis key** can be evicted prematurely. That is not `XTRIM` carefully removing oldest entries by ID. When a Stream carries critical data that cannot be dropped, evaluate `maxmemory` policy, memory capacity, persistence, and backup/recovery strategies.

### 13.3. Persistence and Replication

Streams and consumer group state can be persisted via AOF/RDB and replicated per Redis configuration. However, replication usually lags asynchronously; a write or trim acknowledged on the primary may not reach a new replica before failover.

Never assume "`XTRIM` returned success" means deletion immediately took effect across every backup and replica with zero chance of recovery from snapshots. If deleting data for privacy or compliance reasons, policies must account for **AOF, RDB, backups, replicas, logs, downstream systems, and retention windows**.

### 13.4. Deleting Payloads Does Not Undo External Effects

`XDEL` and `XTRIM` mutate only data inside the Redis Stream. They do not recall sent emails, delete rows in another database, remove files in object storage, or reverse completed payments. Event stream retention and downstream system retention are two separate problems that must align.

## 14. Entry Count Limits Are Not Byte Limits

Example:

```text
Stream A: 10000 entries, ~100 bytes per payload
Stream B: 10000 entries, ~10 KB per payload

Both have MAXLEN 10000, yet memory usage differs drastically.
```

Additional overhead comes from keys, IDs, macro-node structures, consumer group metadata, PELs, and allocator overhead. Therefore:

- `XLEN` returns retained entry count, **not bytes**.
- `MEMORY USAGE key` estimates memory consumed by the key at measurement time.
- `XINFO STREAM key` reports length, first/last IDs, and structural metadata.
- `XPENDING`, `XINFO GROUPS`, and `XINFO CONSUMERS` track consumption progress.

Deleting individual middle entries with `XDEL` may not immediately free proportional memory. When tracking memory, never equate a drop in `XLEN` with guaranteed bytes returned to the OS.

If memory climbs high, check **oversized payloads**, throughput, group/consumer counts, pending backlogs, cleanup lag, and fragmentation—rather than blindly ramping up aggressive deletion.

## 15. Monitoring Retention and Consumer Groups

Useful inspection commands:

```redis
XLEN events:orders
XINFO STREAM events:orders
XINFO GROUPS events:orders
XPENDING events:orders billing
MEMORY USAGE events:orders
XRANGE events:orders - + COUNT 3
XREVRANGE events:orders + - COUNT 3
```

Reading results accurately:

| Signal | How to Read It | Common Pitfall |
| --- | --- | --- |
| `XLEN` | Retained entry count | Not total events ever written |
| `XINFO STREAM` | Metadata, first/last entry, latest ID… | Highest generated ID may no longer have a payload |
| `XINFO GROUPS` | Group state, pending, progress | Lag is not always determinable accurately |
| `XPENDING` | Un-ACKed references in a group | Entry payloads may already be gone due to trim/delete |
| `MEMORY USAGE` | Estimated key memory | Does not scale linearly from `XLEN` alone |
| `XRANGE ... COUNT n` | Sample head entries | Does not show all entries or group state |
| `XREVRANGE ... COUNT n` | Sample tail entries | Does not mean those entries were ACKed |

Metrics and alerts to maintain:

1. **Stream length / memory** and growth rate over time.
2. **New entries/sec**, entries trimmed/deleted per run, command duration.
3. **Pending count and oldest pending age** per group.
4. **Consumer lag**, errors, retries, redeliveries, and jobs missing payloads.
5. **Effective retention horizon:** first Stream ID vs. target cutoff.
6. **Skipped trims due to `ACKED`** or Streams exceeding target when a group stalls.

Never place individual entry IDs or sensitive payloads into metric labels; that explodes cardinality and risks data leaks. Logs should record scoped stream keys, deleted counts, applied policy, and execution timestamps.

## 16. Java: Expressing Retention Policies with Clear Units

The Java snippet below uses an **abstract Redis adapter** to avoid tying to unverified Lettuce/Jedis/Spring Data Redis signatures. Each adapter method maps to an explicit Redis command documented below. In production, wire it to the API matching your client and Redis server version.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class StreamRetentionService {
    public interface RedisStreamGateway {
        // XTRIM key MAXLEN ~ maxEntries
        long trimApproxMaxLen(String key, long maxEntries);

        // XTRIM key MINID ~ minimumId
        long trimApproxMinId(String key, String minimumId);

        // XLEN key
        long length(String key);
    }

    private final RedisStreamGateway redis;
    private final Clock clock;

    public StreamRetentionService(RedisStreamGateway redis, Clock clock) {
        this.redis = Objects.requireNonNull(redis);
        this.clock = Objects.requireNonNull(clock);
    }

    public long keepApproximatelyLatest(String key, long maxEntries) {
        if (key == null || key.isBlank() || maxEntries <= 0) {
            throw new IllegalArgumentException("Invalid key or maxEntries");
        }
        return redis.trimApproxMaxLen(key, maxEntries);
    }

    public long keepApproximatelySince(String key, Duration retention) {
        if (key == null || key.isBlank() || retention == null
                || retention.isZero() || retention.isNegative()) {
            throw new IllegalArgumentException("Invalid retention policy");
        }

        Instant cutoff = Instant.now(clock).minus(retention);
        String minimumId = cutoff.toEpochMilli() + "-0";
        return redis.trimApproxMinId(key, minimumId);
    }

    public long currentLength(String key) {
        return redis.length(key);
    }
}
```

Key details:

- `Clock` allows **unit-testing cutoff logic** without sleeping for wall-clock time.
- `Duration` prevents mixing up seconds, minutes, and milliseconds at the application layer.
- `minimumId = epochMillis + "-0"` sets an ID threshold; entries with smaller IDs are evicted per policy.
- `trimApproxMaxLen` / `trimApproxMinId` return **entries removed**, not remaining length.
- Because the example uses `~`, **do not assert exact post-trim length equal to the threshold**.
- The snippet omits `ACKED`; it is suitable only when policies allow count/time trimming or consumer safety is handled at another layer.

**Important limitation:** Java's `Clock` reflects the application clock, while Redis auto-generated IDs use the server clock. If the two clocks drift, the cutoff can land earlier or later than intended. When precision matters, compare Redis `TIME` and coordinate a controlled time source.

### 16.1. Adapter Execution Mapping

| Java Call | Corresponding Redis Command |
| --- | --- |
| `trimApproxMaxLen("events:orders", 100000)` | `XTRIM events:orders MAXLEN ~ 100000` |
| `trimApproxMinId("events:orders", "1760000000000-0")` | `XTRIM events:orders MINID ~ 1760000000000-0` |
| `length("events:orders")` | `XLEN events:orders` |

Never concatenate untrusted input into Redis command strings for shell execution. Proper Java clients build protocol frames via typed APIs with separate authentication, TLS, timeout, and retry policies.

### 16.2. Unit Test for Cutoff Calculation

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RetentionCutoffTest {
    @Test
    void sevenDaysBeforeFixedClockIsDeterministic() {
        Instant now = Instant.parse("2026-11-29T01:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        Instant cutoff = Instant.now(clock).minus(Duration.ofDays(7));

        assertEquals(
            Instant.parse("2026-11-22T01:00:00Z").toEpochMilli() + "-0",
            cutoff.toEpochMilli() + "-0"
        );
    }
}
```

This test only verifies **cutoff ID calculation**, not whether Redis evicted data as expected. Integration tests should run against a real Redis instance with controlled Stream IDs, as in the scenarios below.

## 17. Testing XTRIM, XDEL, and the PEL

### 17.1. Exact MAXLEN

```redis
DEL test:stream:maxlen
XADD test:stream:maxlen 1000-0 e a
XADD test:stream:maxlen 2000-0 e b
XADD test:stream:maxlen 3000-0 e c
XADD test:stream:maxlen 4000-0 e d
XTRIM test:stream:maxlen MAXLEN = 2
XLEN test:stream:maxlen
XRANGE test:stream:maxlen - +
```

Expected: `XTRIM` returns `2`; `XLEN` returns `2`; remaining IDs are `3000-0` and `4000-0`.

### 17.2. MINID with Exact Boundary

```redis
DEL test:stream:minid
XADD test:stream:minid 1000-0 e a
XADD test:stream:minid 2000-0 e b
XADD test:stream:minid 3000-0 e c
XTRIM test:stream:minid MINID = 2000-0
XRANGE test:stream:minid - +
```

Expected: deletes `1000-0`; keeps `2000-0` and `3000-0`. The eviction condition is `ID < minId`, not `ID <= minId`.

### 17.3. Selective XDEL

```redis
DEL test:stream:xdel
XADD test:stream:xdel 1000-0 e a
XADD test:stream:xdel 2000-0 e b
XADD test:stream:xdel 3000-0 e c
XDEL test:stream:xdel 2000-0
XDEL test:stream:xdel 2000-0
XLEN test:stream:xdel
```

Expected: first `XDEL` returns `1`, second returns `0`, `XLEN` is `2`.

### 17.4. Never Test `~` with Strict Equality

```redis
XTRIM test:stream:maxlen MAXLEN ~ 2
```

Proper tests accept that the result may not trim strictly down to `2`. At small scales, trimming may not fire at all due to macro-node layout; when testing **threshold exactness**, use `=` instead of `~`.

### 17.5. PEL and Entries with Missing Payloads

```redis
DEL test:stream:pel
XADD test:stream:pel 1000-0 e pending
XADD test:stream:pel 2000-0 e later
XGROUP CREATE test:stream:pel group-a 0
XREADGROUP GROUP group-a c1 COUNT 1 STREAMS test:stream:pel >
XPENDING test:stream:pel group-a
XDEL test:stream:pel 1000-0
XRANGE test:stream:pel - +
XPENDING test:stream:pel group-a
```

Expected:

- `1000-0` no longer has a payload in `XRANGE`.
- `group-a`'s PEL may still reference `1000-0` under default behavior.
- Never interpret "PEL contains the ID" as "the data can still be reprocessed intact".

If the server runs Redis 8.2+, add separate tests for `XTRIM ... KEEPREF` / `DELREF` / `ACKED` to observe differences. Never run `DELREF` on a production Stream until you understand its impact on pending groups.

## 18. Common Design Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Never trimming an actively written Stream | Memory grows unbounded over time | Enforce `MAXLEN`/`MINID` policies and monitor |
| Setting `MAXLEN 1000` thinking it retains 1,000 seconds | Retention diverges sharply from intent | Distinguish entry count from wall-clock time |
| Using `~` yet asserting `XLEN == N` | Flaky/false test failures | Use `=` if exact bounds are required |
| Thinking `LIMIT 0` skips trimming | A single call can perform huge work | Understand `LIMIT` caps inspection; `0` disables the cap |
| Computing `MINID` in Unix seconds instead of milliseconds | Wrong cutoff eviction | Use epoch milliseconds and proper ID format |
| Treating payload event time as Stream ID | Trims wrong records relative to business time | Align ID generation and clock sources |
| Using `XDEL` expecting instant full memory recovery | Memory may not drop proportionally | Monitor `MEMORY USAGE`, understand node layout |
| Deleting pending entries assuming PEL keeps payloads | Jobs cannot be replayed intact | Separate payload storage from PEL |
| Treating `XACK` as entry deletion | Stream keeps growing despite group ACKs | Implement retention/deletion independently |
| Treating one group's ACK as sufficient for all groups | Other groups lose unread/un-ACKed data | Use all-group protection policies when needed |
| Using `DELREF` just to "clean pending" | Loses tracking of unfinished work | Choose only after confirming data policy |
| Writing `XDEL key ACKED id` | Invalid `XDEL` syntax | Redis 8.2 uses `XDELEX ... ACKED IDS ...` |
| Using Stream TTL expecting per-entry expiration | Entire Stream and groups vanish on key expiry | Use `MINID`/entry retention |
| Capping only entry count without tracking bytes | Can still run out of memory | Track payload size, PEL, memory, and eviction |
| Demanding both a hard cap and zero loss of un-ACKed items | Impossible when consumers lag too far | Set priorities, backpressure, or external storage |

## 19. Practice Exercises

**Exercise 1 — MAXLEN.** A Stream has IDs `10-0, 20-0, 30-0, 40-0, 50-0`. Run `XTRIM s MAXLEN = 2` with no other protection flags. Which IDs remain?

**Answer:** `40-0` and `50-0`; `XTRIM` returns `3` deleted entries.

**Exercise 2 — MINID.** With Stream entries `1000-0, 2000-0, 3000-0`, run `XTRIM s MINID = 2000-0`. Is `2000-0` deleted?

**Answer:** No. Only IDs strictly less than `2000-0` are deleted.

**Exercise 3 — Approximate Trimming.** `XTRIM s MAXLEN ~ 1000` returns `0` while `XLEN s` is `1020`. Is Redis malfunctioning?

**Answer:** No. `~` allows approximate trimming along internal storage nodes and may retain more than the threshold.

**Exercise 4 — XDEL.** Run `XDEL s 2000-0` twice in a row with no intervening writes. What are the two replies?

**Answer:** First returns `1` if the entry existed; second returns `0` because the entry is already gone.

**Exercise 5 — PEL.** A consumer received ID `5000-0` without ACKing. The app calls `XDEL s 5000-0`. Can the payload be read back solely from the PEL?

**Answer:** No. The PEL stores references and delivery state, not a copy of the payload.

**Exercise 6 — Multiple Groups.** Group A called `XACK`, while group B has not read the entry yet. Should you delete the entry simply because A has zero pending?

**Answer:** No. B may still need the entry; in Redis 8.2, `ACKED` enforces waiting until all groups acknowledge before deletion.

**Exercise 7 — Time-Based Retention.** To trim roughly seven days of history using Redis-assigned auto IDs, should you choose `MAXLEN` or `MINID`?

**Answer:** `MINID` with an appropriate epoch-milliseconds cutoff. Compute it dynamically, verify clock alignment, and account for cases where IDs do not match true event times.

**Exercise 8 — Hard Caps vs. Safety.** A producer writes 10,000 entries/sec, consumers pause for 2 hours, yet the spec demands "Stream always ≤ 10,000 entries and zero lost unprocessed jobs." Can both hold simultaneously?

**Answer:** No, not with a fixed count cap alone without slowing producers or buffering elsewhere. Prioritize requirements, apply backpressure, offload externally, or scale processing capacity.

**Exercise 9 — XDELEX.** Which Redis 8.2 command deletes by ID only when all groups have ACKed? Does `XDEL` include an `ACKED` option?

**Answer:** Use `XDELEX ... ACKED IDS n ...`; legacy `XDEL` does not have that option.

**Exercise 10 — XADD and Idle Streams.** A job only enforces retention via `XADD ... MINID ~ cutoff` when new events arrive. If no events occur for several days, are old entries trimmed on schedule automatically?

**Answer:** No. Trimming only executes when a command runs. Schedule a periodic `XTRIM MINID` job if hour/day retention must hold even while writes are idle.

## 20. Production Readiness Checklist

- [ ] Decided whether retention tracks **entry count**, **Stream ID/time cutoff**, **group ACKs**, or a combination.
- [ ] Separated Stream IDs from business event timestamps.
- [ ] Explicitly chosen `MAXLEN =` vs. `MAXLEN ~`; avoided testing `~` with equality assertions.
- [ ] Understood `MINID` evicts IDs **less than** the threshold, keeping IDs equal to it.
- [ ] With `LIMIT`, bounded per-command work and avoided mistaking `LIMIT 0` for no-op.
- [ ] With inline `XADD` trimming, accounted for lack of scheduled cleanup during idle write windows.
- [ ] With `XDEL`, targeted specific IDs and accepted memory may not drop immediately per entry.
- [ ] Evaluated orphaned PEL references without payloads; avoided relying on the PEL to replay deleted data.
- [ ] Verified Redis version before using `KEEPREF`, `DELREF`, `ACKED`, `XDELEX`, or `XACKDEL`.
- [ ] Avoided `DELREF` merely to shrink pending counts without verifying business safety.
- [ ] Planned handling when slow consumers push safe retention beyond RAM budgets.
- [ ] Separated key-level TTL, eviction, and persistence from per-entry retention.
- [ ] Monitored `XLEN`, `MEMORY USAGE`, `XINFO GROUPS`, `XPENDING`, and per-group progress.
- [ ] Tested exact/approximate cases, boundary IDs, deleted entries, pending consumers, and failover/retries.
- [ ] Established storage/security policies across replicas, AOF/RDB, backups, and downstream consumers.

**Conclusion:** `XTRIM` trims **from the head of a Stream** by entry count (`MAXLEN`) or ID cutoff (`MINID`); `XDEL` deletes **specific entries by ID**. Neither command inherently knows whether every consumer has finished processing a message. When using Streams as a critical queue, design retention alongside the **PEL, ACKs, replay needs, and memory capacity**. Redis 8.2 adds `KEEPREF`, `DELREF`, `ACKED`, and `XDELEX`/`XACKDEL` for finer control, yet the right policy still hinges on your data-safety guarantees and storage headroom.

## References

- [Redis — XTRIM: MAXLEN, MINID, approximate, and consumer group references](https://redis.io/docs/latest/commands/xtrim/)
- [Redis — XDEL: delete entries by ID](https://redis.io/docs/latest/commands/xdel/)
- [Redis — XDELEX: delete entries with consumer group control (Redis 8.2+)](https://redis.io/docs/latest/commands/xdelex/)
- [Redis — XACKDEL: conditional acknowledge and delete (Redis 8.2+)](https://redis.io/docs/latest/commands/xackdel/)
- [Redis — XADD: add entries with trimming options](https://redis.io/docs/latest/commands/xadd/)
- [Redis — Streams: consumer groups, pending, and retention](https://redis.io/docs/latest/develop/data-types/streams/)
