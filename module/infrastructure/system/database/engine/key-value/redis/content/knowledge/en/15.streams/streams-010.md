# XINFO and Inspecting Streams, Groups, and Consumers in Redis

## 1. Lesson Objectives

A Redis Stream can receive thousands of events per second while multiple Java applications or workers consume the data. In production operations, the question is not just "how do we add and read events?", but also:

- How many entries are currently in the Stream, and what are its first and last IDs?
- How many **consumer groups** are tracking the Stream?
- Which group is falling behind incoming writes?
- How many messages were delivered yet **not yet acknowledged**?
- Which consumer appears inactive, and what must be checked before reassigning processing?

Redis provides the **`XINFO`** command family to inspect metadata for Streams, consumer groups, and consumers. Core commands:

```redis
XINFO STREAM key
XINFO STREAM key FULL [COUNT count]
XINFO GROUPS key
XINFO CONSUMERS key group
XINFO HELP
```

This lesson belongs to the **Streams** chapter of the Redis module, focusing on event pipeline operations and Java integration. The core emphasis is **interpreting metrics accurately**, cross-referencing with `XLEN`, `XPENDING`, `XREADGROUP`, and `XACK`, and avoiding equating "delivered", "finished processing", "deleted from log", and "connected over the network".

**After this lesson**, readers will be able to:

1. Distinguish Stream key, entry, group, consumer, and Pending Entries List (PEL).
2. Use the right `XINFO` subcommands and interpret key metadata fields.
3. Explain `lag`, `pending`, `last-delivered-id`, `idle`, `inactive`, and each metric's limitations.
4. Build an inspection workflow to spot backlogs and check suspected stalled consumers.
5. Read metadata from Java, handling version/client differences without relying on brittle field ordering.
6. Choose safe remediation steps when pending entries accumulate, Streams get trimmed, or workers stop responding.

> **Scope:** `XINFO` is an **observation** command—not an acknowledgement, pending-reclaim, or auto-recovery command. Corrective actions such as `XACK`, `XCLAIM`, `XAUTOCLAIM`, and `XTRIM` must be decided separately.

## 2. Operational Model: Stream, Group, and Consumer

A Stream is a Redis key holding entries identified by **Stream IDs**. Consumers can read independently via `XREAD`, or belong to a **consumer group** and read via `XREADGROUP`.

```text
                           Redis Stream
                    key: demo:stream:orders

       +----------------+----------------+----------------+
       |  ID: ...-0     |  ID: ...-1     |  ID: ...-2     |
       | order_created  | order_paid     | order_shipped  |
       +----------------+----------------+----------------+
                          |                  |
             +------------+------------------+------------+
             |                                            |
       Group: billing                               Group: analytics
       last-delivered-id                            last-delivered-id
       PEL (delivered/un-ACKed)                     Independent PEL
             |                                            |
       +-----+------+                               +-----+-----+
       |            |                               |           |
    worker-a     worker-b                        worker-c    worker-d
    consumer     consumer                        consumer    consumer

   XINFO STREAM       -> metadata for the entire Stream
   XINFO GROUPS       -> metadata for each group on the Stream
   XINFO CONSUMERS    -> consumer metadata within one group
```

Three distinct observation scopes:

| Scope | Subject | Typical Questions |
| --- | --- | --- |
| **Stream** | Key and log entries | How many entries remain retained, and what are the first and last IDs? |
| **Group** | Delivery progress and pending state per group | Up to what ID has the group delivered; how many entries are undelivered or un-ACKed? |
| **Consumer** | Members registered in a group | How many pending entries does that consumer hold; when did it last interact? |

A **consumer** here is a **logical name inside a consumer group** such as `worker-a`. It is **not synonymous** with a Redis TCP connection, a live Kubernetes container, or a ready process. Redis retains consumer metadata based on group activity; seeing a name listed does not prove the worker is still running.

### 2.1. Entry States That Must Be Kept Separate

```text
XADD succeeds
     |
     v
Entry sits in the Stream log
     |
     v
XREADGROUP delivers entry to a consumer
     |
     v
Entry sits in PEL (pending, un-ACKed)
     |
     +---- processing fails / worker dies ---> stays pending
     |
     +---- XACK succeeds --------------------> leaves pending
                                                   |
                                                   v
                                       Entry can still remain in log
                                       until XDEL/XTRIM/DEL/expiration
```

**`XACK` does not delete entries from the Stream** in normal workflows; it acknowledges the entry for a single group. Thus `XLEN` and `XINFO GROUPS` `pending` measure **two different things**.

## 3. Preparing a Sample Stream for Practice

Run on a learning Redis instance. Examples use only the prefix `demo:stream:xinfo:`; the `DEL` below cleans only that exact demo key.

```redis
DEL demo:stream:xinfo:orders

XADD demo:stream:xinfo:orders * type order_created orderId o101
XADD demo:stream:xinfo:orders * type order_paid orderId o101
XADD demo:stream:xinfo:orders * type order_created orderId o102
XADD demo:stream:xinfo:orders * type order_cancelled orderId o102

TYPE demo:stream:xinfo:orders
XLEN demo:stream:xinfo:orders
XRANGE demo:stream:xinfo:orders - + COUNT 4
```

Each `XADD` returns a `milliseconds-sequence` ID, such as `1795900000000-0`. **That is strictly a format example**, not the exact ID your server will generate; Redis assigns IDs based on Stream state and execution time.

If no other client modifies the key, `TYPE` returns `stream`, `XLEN` returns **4**, and `XRANGE` lists four entries in ascending ID order.

Create consumer groups starting from the beginning of the log:

```redis
XGROUP CREATE demo:stream:xinfo:orders billing 0
XGROUP CREATE demo:stream:xinfo:orders analytics 0
```

Using `0` lets the groups ingest existing backlog when reading with `XREADGROUP ... >`. Creating a group at `$` starts at the current end, normally delivering only entries arriving afterward. The same group name cannot be created twice on one Stream; re-creating it returns `BUSYGROUP`.

### 3.1. Delivering Some Data to a Consumer

```redis
XREADGROUP GROUP billing worker-a COUNT 2 STREAMS demo:stream:xinfo:orders >
```

With the group created at `0` and the four-entry sample Stream, this delivers at most the **first two entries** to `worker-a`. They become **pending in group `billing`** until ACKed.

```redis
XINFO STREAM demo:stream:xinfo:orders
XINFO GROUPS demo:stream:xinfo:orders
XINFO CONSUMERS demo:stream:xinfo:orders billing
```

These three calls provide three **metadata views** over the same data. Specific timestamps, IDs, and some fields vary by Redis version.

## 4. XINFO STREAM: Inspecting Stream-Wide Metadata

### 4.1. Syntax

```redis
XINFO STREAM key
```

Example:

```redis
XINFO STREAM demo:stream:xinfo:orders
```

The output is a set of metadata field–value pairs. Under RESP2 / Redis CLI, it usually displays as alternating property names and values; under RESP3 or client libraries, it can be mapped to a dictionary or typed struct.

### 4.2. Common Fields

| Field | Meaning | How to Read It Correctly |
| --- | --- | --- |
| `length` | Entries **currently retained** in the Stream | Matches `XLEN` at the same instant |
| `radix-tree-keys` | Key/leaf nodes in the internal radix tree representation | Internal structure metric, **not event count** |
| `radix-tree-nodes` | Nodes in the internal radix tree | Diagnostic only; do not translate into RAM bytes |
| `last-generated-id` | Last ID recorded by Redis during entry creation | Can differ from the current last entry's ID after deletes/trims |
| `groups` | Number of consumer groups attached to the Stream | Not the number of consumers/workers |
| `first-entry` | Earliest **currently retained** entry (ID and payload) | May be null if no entry exists |
| `last-entry` | Latest **currently retained** entry (ID and payload) | Not necessarily equal to `last-generated-id` after deletes |
| `entries-added` | Total entries ever added tracked in metadata | Not current cardinality; available on supported versions |
| `recorded-first-entry-id` | Metadata of the first ID recorded by Redis | Does not always match the earliest retained payload |
| `max-deleted-entry-id` | Highest deleted ID recorded by the Stream | Helpful for analyzing gaps/retention; version-dependent |

Extended fields such as `entries-added`, `recorded-first-entry-id`, and `max-deleted-entry-id` appear in newer Redis releases (especially Redis 7.0+). Never write parsers assuming a **fixed positional list of attributes** without checking server version.

### 4.3. Length, entries-added, and last-generated-id Are Not the Same

Suppose a Stream received 100 entries, and 70 were later deleted or trimmed.

```text
entries-added      ≈ 100   (total ever added recorded)
length             = 30    (entries remaining in log)
last-generated-id  = highest ID ever issued
last-entry         = latest entry still retained, if any
```

This is a conceptual illustration, not an exact snapshot of a specific Redis version. **Never compute unprocessed events** as `entries-added - length`; that difference reflects deleted/trimmed history, completely unrelated to the PEL or consumer lag.

On a Stream with no deletions and no external tampering, the last generated ID is normally also the last entry's ID. Once `XDEL` or `XTRIM` runs, those two values can diverge.

### 4.4. `first-entry` and `last-entry` Contain Payloads

`first-entry` and `last-entry` can return the full field–value payload of those records. If payloads hold tokens, user data, or sensitive business fields, dumping raw `XINFO STREAM` output into monitoring logs can leak sensitive data.

On dashboards, keep only needed metrics like `length`, group count, and IDs/timestamps after verifying data sensitivity policies.

### 4.5. XINFO STREAM Is Not a Pending-Count Command

`XINFO STREAM` reports **how many groups the Stream has**; it does not replace `XINFO GROUPS` and `XPENDING` for delivered/un-ACKed state. A Stream with `length = 4` can have groups with `pending = 0`, `2`, or `4` depending on each group's progress.

## 5. XINFO STREAM FULL: Deep Inspection of Entries and Consumer Groups

### 5.1. Syntax and COUNT

```redis
XINFO STREAM key FULL [COUNT count]
```

Example:

```redis
XINFO STREAM demo:stream:xinfo:orders FULL COUNT 3
```

`FULL` mode expands inspection to include:

- Stream metadata.
- Entries (IDs and payloads) within the count limit.
- Groups and their progress metadata.
- Group-level and consumer-level pending entries, including IDs and metadata per Redis's output structure.

`COUNT` limits both the **detailed entries** and **detailed pending items** returned in those lists. By default in `FULL` mode, Redis uses a limit of **10** if `COUNT` is omitted. `COUNT 0` requests **unlimited** detailed entries: use intentionally only on very small Streams.

### 5.2. When Should You Use FULL?

`FULL` is useful when debugging a small broken Stream, for example:

- Which entries are currently pending?
- Which consumer in a group holds an entry?
- Does a specific ID still have a payload or was it trimmed?
- Does PEL state match expectations after an ACK or claim?

**Never run `FULL COUNT 0` as a periodic health-check query on large Streams.** The reply can be massive, burning CPU, memory, and bandwidth while exposing sensitive payloads. In large systems, prefer bounded `XINFO STREAM`, `XINFO GROUPS`, `XINFO CONSUMERS`, and `XPENDING` queries.

### 5.3. FULL Is Not a Cross-Service Snapshot

An `XINFO STREAM ... FULL` command inspects **one Stream key** at the instant Redis executes it. It does not freeze databases, networks, external application state, or other Stream keys.

When comparing `XINFO` results across two keys at two moments, remember producers and consumers may have kept executing between measurements.

## 6. XINFO GROUPS: Health of Each Consumer Group

### 6.1. Syntax

```redis
XINFO GROUPS key
```

Example:

```redis
XINFO GROUPS demo:stream:xinfo:orders
```

This returns info entries for **each consumer group attached to the key**. In our lab, expect `billing` and `analytics`.

### 6.2. Understanding Each Group Field

| Field | Meaning | Watch Out For |
| --- | --- | --- |
| `name` | Consumer group name | Unique within one Stream |
| `consumers` | Number of consumers recorded in the group | **Not the count of live processes or connections** |
| `pending` | Entries in the group's PEL | Delivered yet un-ACKed; does not mean never attempted |
| `last-delivered-id` | Last ID recorded as delivered by group progress | **Does not mean ACKed** or succeeded |
| `entries-read` | Logical counter of entries read/delivered in group progress | Available on supported Redis versions; can be undetermined |
| `lag` | Undelivered entries remaining for the group, when Redis can determine it | Excludes already-delivered pending items; can be null |

`entries-read` and `lag` were added in **Redis 7.0**; if an older server omits them, never try to compute exact lag via naive numeric subtraction of two IDs.

### 6.3. Distinguishing Lag and Pending by Example

Suppose a Stream holds **4 entries**, group `billing` was created at the beginning, and a consumer read two entries without ACKing yet.

```text
Stream entries:       E1      E2      E3      E4
                       |       |       |       |
billing delivered:    YES     YES      NO      NO
billing ACK:           NO      NO       -       -

pending = 2
lag     = 2   (if Redis can determine lag)
```

Next, the client ACKs `E1`:

```text
pending = 1
lag     = 2
```

ACKing reduces unacknowledged items, **without moving the group's delivered boundary forward or backward**. Conversely, if a consumer receives `E3` and `E4` without ACKing, `lag` drops to `0` while `pending` climbs to `3`.

This is a very common monitoring trap:

- **`lag > 0`**: entries exist that have not yet been delivered to the group.
- **`pending > 0`**: entries were delivered yet not ACKed.
- **`lag = 0` does not mean all work is finished**; inspect the PEL and business state too.

### 6.4. Why Can `lag` Be Null?

Redis computes `lag` from the group's logical read progress and entry history. In several situations Redis **cannot reliably determine** the logical counter, such as:

- The group was created or reset to an arbitrary ID lacking enough history to infer its logical offset.
- Entries around the progress frontier were deleted via `XDEL` or `XTRIM`, leaving gaps that break reliable estimation.
- The server version does not expose this field.

Whenever Redis returns **null**, dashboards must not coerce it to `0` or label it "caught up". Display **unknown / undetermined**, and combine with `XPENDING`, read/write rates, and trim history.

### 6.5. Groups Created at `0` vs. `$` Differ

```redis
XGROUP CREATE demo:stream:xinfo:orders new-group 0
```

The new group aims to read old backlog. Conversely:

```redis
XGROUP CREATE demo:stream:xinfo:orders live-group $
```

starts at the current end and ignores older entries in normal `XREADGROUP ... >` reads.

Both groups can show `pending = 0` right after creation, yet their "unread" meaning differs completely. In operations, know **each group's starting boundary**, not just instantaneous counters.

### 6.6. Missing Groups vs. Streams with Zero Groups

If a Stream exists with no consumer groups, `XINFO GROUPS key` returns an empty list. That is not an error. If the key does not exist at all or has the wrong type, Redis returns an error; distinguish that from an existing Stream with no groups yet.

## 7. XINFO CONSUMERS: Inspecting Individual Consumers in a Group

### 7.1. Syntax

```redis
XINFO CONSUMERS key group
```

Example:

```redis
XINFO CONSUMERS demo:stream:xinfo:orders billing
```

Inspects **registered consumers** inside group `billing`. A consumer appears in metadata when explicitly created or when it interacts via consumer-group commands.

### 7.2. Meaning of Consumer Fields

| Field | Meaning | Interpretation |
| --- | --- | --- |
| `name` | Consumer name in the group | Logical name, not necessarily a process ID or connection ID |
| `pending` | PEL entries owned by that consumer | Un-ACKed messages assigned to this consumer |
| `idle` | Milliseconds since last Redis-tracked interaction for this consumer | Not job runtime and not a machine health check |
| `inactive` | Milliseconds since last **successful** interaction, per newer Redis semantics | Present only on supporting versions; distinguish from `idle` |

**Redis 7.2 version change:** `idle` reflects the time since the last **attempted interaction**, whereas `inactive` reflects the time since the last **successful interaction** (reading entries). Prior to Redis 7.2, `idle` acted more like time since the last successful interaction. Consequently, an alert like `idle > 60000` can behave differently after a server upgrade.

These values are normally in **milliseconds**, not seconds. Never display `60000` as "60,000 seconds".

### 7.3. Low Idle Does Not Prove a Worker Is Making Progress

A worker can poll in a loop without receiving any messages:

```text
worker-a:
  calls XREADGROUP steadily
  -> idle stays low
  -> yet receives no new work
```

Meanwhile, `worker-b` may be running a long job without sending new Redis commands:

```text
worker-b:
  processing a multi-minute job
  -> idle grows
  -> yet the process is not necessarily hung
```

Therefore **never conclude a worker died solely from high `idle`**. Cross-check application heartbeats, process telemetry, pending jobs, expected processing durations, and `XPENDING` before reassigning messages.

### 7.4. Positive Consumer Pending Is Not Always an Error

A worker that just fetched two entries with `XREADGROUP` has `pending = 2` until it ACKs. If normal processing takes 3 seconds, briefly seeing positive pending counts is **completely normal**.

Conversely, if pending stays unchanged for hours while `idle`/`inactive` climb and app telemetry shows no activity, investigate. Never automatically run `XACK` just to "make dashboards green", as that strips retry tracking from unprocessed entries.

### 7.5. Consumer Names Are Not TCP Clients

Two distinct concepts:

| Redis Consumer-Group Consumer | Redis Network Client |
| --- | --- |
| Inspected via `XINFO CONSUMERS key group` | Inspected via `CLIENT LIST` or connection monitoring |
| Named by the application, e.g., `worker-a` | A TCP/RESP connection with client ID, IP address, etc. |
| Holds PEL, `idle`, `inactive` metadata | Holds socket, active command, buffer metadata |
| Can persist in the group after the worker stops | Connection closes when the process exits |
| One process can use multiple connections/consumers | One consumer name could be misused by multiple processes |

Never use `XINFO CONSUMERS` to count "how many Kubernetes pods are Ready". Liveness and readiness belong to orchestration and application monitoring.

## 8. Distinguishing Key Operational Metrics

| Metric | Unit | Scope | Must Not Be Mistaken For |
| --- | --- | --- | --- |
| `length` | Entries | Stream | Unprocessed job count |
| `groups` | Groups | Stream | Live consumer count |
| `consumers` | Consumer names | Group | TCP connection count |
| `pending` | Un-ACKed entries | Group / consumer | Entries never delivered |
| `lag` | Undelivered entries (when known) | Group | Pending count; unfinished business events |
| `last-delivered-id` | Stream ID | Group | Last ACKed ID |
| `entries-read` | Logical counter | Group | Guarantee of successful business processing |
| `idle` | Milliseconds | Consumer | CPU idle time, or proof worker died |
| `inactive` | Milliseconds | Consumer | Absolute health check |

### 8.1. Example of Three Group States

Suppose a Stream retains 100 entries with no trimming/deletion making lag undetermined:

| State | `lag` | `pending` | Interpretation |
| --- | ---: | ---: | --- |
| Consumers haven't pulled many events yet | 80 | 0 | Many undelivered entries |
| All delivered yet un-ACKed | 0 | 20 | Check processing/ACKs, not undelivered backlog |
| All delivered and ACKed | 0 | 0 | Group is caught up at observation time, though external consistency isn't proven |

These numbers are **theoretical illustrations**. In reality, `lag` can be null and metrics change continuously.

### 8.2. Lag Is Not the Numeric Difference of Two Stream IDs

Never compute:

```text
lag = numeric(last-generated-id) - numeric(last-delivered-id)
```

`milliseconds-sequence` IDs are not contiguous entry counters; time and sequences vary, and deletions/trims leave gaps. Between `1000-0` and `2000-0` there could be **one** entry or thousands.

If Redis returns `lag = null`, simple ID subtraction cannot yield an accurate count.

## 9. XPENDING: Complementary Tool When XINFO Reveals Backlog

`XINFO GROUPS` reports **total pending**, and `XINFO CONSUMERS` gives per-consumer pending counts. To see **specific entry IDs** and how long they have waited, use `XPENDING`.

### 9.1. Summary PEL Inspection

```redis
XPENDING demo:stream:xinfo:orders billing
```

Summary output reports pending count, min/max IDs in the PEL, and pending counts per consumer depending on Redis formatting.

### 9.2. Bounded Detailed Inspection

```redis
XPENDING demo:stream:xinfo:orders billing - + 10
```

Returns up to 10 pending entries, typically showing:

- Entry ID.
- Consumer currently owning the pending entry.
- Idle duration since last delivery (in milliseconds).
- Delivery count.

**Distinguish the two idle types:**

- `XINFO CONSUMERS` `idle` describes a **consumer**.
- `XPENDING ...` `idle` describes **a single pending entry**.

A consumer can have low `idle` while still holding one very old pending message if it keeps reading new entries while failing to ACK that one message.

### 9.3. XCLAIM, XAUTOCLAIM, and XACK Mutate State, Not Just Measure

Once a worker is confirmed dead or stuck, applications can transfer pending ownership:

- `XCLAIM`: claim specific pending IDs past an idle threshold.
- `XAUTOCLAIM` (Redis 6.2+): cursor-scan and claim pending entries with a limit.
- `XACK`: acknowledge completion for a group, removing IDs from the PEL.

These commands **mutate state**. Never invoke them merely to "inspect" without idempotent processing, retry limits, and protection against concurrent duplicate execution.

## 10. Diagnostic Scenario: A Group Is Falling Behind

Suppose service `shop` runs Stream `prod:shop:orders:events`, group `billing`, and consumers `billing-a`, `billing-b`.

### Step 1. Check Whether the Stream Still Has Data

```redis
TYPE prod:shop:orders:events
XINFO STREAM prod:shop:orders:events
```

Check `length`, `first-entry`, `last-entry`, IDs, and group count. If the key is missing, investigate producers, TTL, eviction, or delete/trim jobs rather than assuming consumers finished everything.

### Step 2. Inspect Group State

```redis
XINFO GROUPS prod:shop:orders:events
```

Examine `billing`:

- `lag` climbing steadily → producer rate exceeds group delivery rate, or consumers stopped reading.
- `pending` climbing steadily → entries delivered, yet ACKs are not keeping up.
- `lag = null` → do not conclude "zero lag"; inspect progress metadata and retention.
- `last-delivered-id` frozen → group isn't reading new items; verify if it's draining old PEL items or stopped intentionally.

### Step 3. Check Pending Distribution Across Consumers

```redis
XINFO CONSUMERS prod:shop:orders:events billing
```

If one consumer has huge `pending` and rising `inactive`, inspect application logs, pod/VM health, deadlocks, downstream timeouts, and expected job durations.

### Step 4. Inspect Specific Messages

```redis
XPENDING prod:shop:orders:events billing - + 10
```

Compare pending IDs, idle durations, and delivery counts. Then inspect payloads with **bounded** `XRANGE` if payload access is permitted and entries have not been trimmed.

### Step 5. Decide Remediation

| Symptom | Hypothesis to Test | Action |
| --- | --- | --- |
| High lag, near-zero pending | Group reading slowly/no consumers, or newly created at start of log | Check reader loops, blocking reads, consumer scaling |
| Near-zero lag, high pending | Delivered yet un-ACKed; business or ACK failures | Check workers, side effects, retries, and `XACK` errors |
| One consumer has high pending and rising `inactive` | Worker may have stopped or hung | Check heartbeats, then execute controlled claiming |
| Undetermined lag | Cursor reset/trim/delete prevented Redis tracking | Watch PEL, rates, and group admin history |
| Length dropped sharply after trim | Retention evicted many entries | Check slow consumers and replay loss risks |
| Group missing | Not created yet, wrong key, or deleted | Check deployment config; do not recreate at `$` if backlog is needed |

**Never claim or ACK blindly.** Redis cannot tell whether work outside Redis finished; the application must decide using idempotency, business transactions, and retry policies.

## 11. Combining XINFO with Other Inspection Commands

| Command | When to Use | Inspection Depth |
| --- | --- | --- |
| `TYPE key` | Confirm key is a Stream | Data type |
| `XLEN key` | Need retained entry count | Log cardinality |
| `XINFO STREAM key` | Need head/tail metadata, IDs, groups, internal structure | Stream |
| `XINFO STREAM key FULL COUNT n` | Debug bounded entries/groups/PEL together | Stream and groups |
| `XINFO GROUPS key` | Assess group lag/pending/progress | Consumer groups |
| `XINFO CONSUMERS key group` | Inspect consumer names, pending, idle/inactive | Consumers |
| `XPENDING key group` | View summary pending count/ID bounds, per consumer | PEL |
| `XPENDING key group - + n` | View specific pending entries and ages | Detailed PEL |
| `XRANGE key start end COUNT n` | Inspect payloads across an ID range | Entries |
| `XREVRANGE key + - COUNT n` | Inspect newest n retained entries | Entries |
| `CLIENT LIST` | Inspect Redis TCP clients (not logical consumers) | Network/client connections |
| `INFO replication`, `INFO memory` | Check server context for data/latency issues | Server |

Each command has a different cost. `XINFO STREAM ... FULL COUNT 0` and `XRANGE key - +` on large Streams risk massive replies; never run them as frequent metric scrapes.

## 12. XINFO and Version / Protocol Differences

### 12.1. Commands Belonging to the Stable Contract

```redis
XINFO HELP
XINFO STREAM demo:stream:xinfo:orders
XINFO GROUPS demo:stream:xinfo:orders
XINFO CONSUMERS demo:stream:xinfo:orders billing
```

Use `XINFO HELP` to see subcommands supported by a server. Never assume a newly introduced field in a recent Redis release exists across all deployments.

### 12.2. Metadata Over RESP2 and RESP3

A metadata reply can look like:

```text
RESP2 (illustrative model):
["length", 4, "groups", 2, "last-generated-id", "179...-0", ...]

RESP3 / converted client (illustrative model):
{
  "length": 4,
  "groups": 2,
  "last-generated-id": "179...-0"
}
```

These are **structural illustrations**, not fixed literal output across every client. Libraries may convert key–value arrays into maps, leave raw lists, or return typed DTOs.

When writing parsers:

- Look up fields **by name**, never assuming "the 5th element is always `lag`".
- Tolerate fields **absent** on older servers.
- Handle integers, Stream ID strings, nulls, and nested lists cleanly.
- Never coerce null `lag`/`entries-read` to `0`.
- Run integration tests against the service's **actual Redis version and driver**.

### 12.3. Error Cases

`XINFO STREAM key` normally returns an error if the key does not exist—unlike `XLEN key`, which returns `0` for nonexistent keys. For non-Stream keys, it returns `WRONGTYPE` or a matching command error.

`XINFO CONSUMERS key group` requires the group to exist; if missing, Redis returns an error. Monitoring systems must distinguish:

1. Key does not exist.
2. Key has a non-Stream type.
3. Stream exists, yet the group has not been created.
4. Group exists, yet no consumer is registered.
5. Group has consumers whose progress metrics need investigation.

Never collapse all five conditions into a generic "no events" message.

## 13. Java: Reading XINFO via Spring Data Redis

In Java projects, you can use Jedis or Lettuce via Spring Data Redis. Library versions provide specialized Stream info APIs, though class names and return types differ. The example below invokes **raw Redis commands at the connection level** to illustrate a portable pattern when the driver supports `execute`.

Assumes Spring's `StringRedisTemplate` is configured, Redis supports `XINFO`, and the Redis ACL user has read access to relevant keys.

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisStreamInspector {
    private final StringRedisTemplate redis;

    public RedisStreamInspector(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private Object xinfo(String... arguments) {
        byte[][] args = Arrays.stream(arguments)
            .map(RedisStreamInspector::utf8)
            .toArray(byte[][]::new);

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute("XINFO", args)
        );
    }

    public Object stream(String key) {
        return xinfo("STREAM", key);
    }

    public Object groups(String key) {
        return xinfo("GROUPS", key);
    }

    public Object consumers(String key, String group) {
        return xinfo("CONSUMERS", key, group);
    }

    public Object streamFull(String key, int count) {
        if (count < 1 || count > 100) {
            throw new IllegalArgumentException("Use a bounded diagnostic COUNT");
        }
        return xinfo("STREAM", key, "FULL", "COUNT", Integer.toString(count));
    }
}
```

Usage in a test environment:

```java
RedisStreamInspector inspector = new RedisStreamInspector(stringRedisTemplate);

Object streamInfo = inspector.stream("demo:stream:xinfo:orders");
Object groupInfo = inspector.groups("demo:stream:xinfo:orders");
Object consumerInfo = inspector.consumers("demo:stream:xinfo:orders", "billing");
Object details = inspector.streamFull("demo:stream:xinfo:orders", 3);
```

Here `stringRedisTemplate` is a Spring-managed bean or variable, not a standalone `main` program.

**Important:** `Object` is intentional. `XINFO` replies can be nested structures (lists, maps, byte arrays, integers) depending on Redis version, RESP mode, and driver decoding. In production code, map replies into **named-field DTOs** after testing actual driver types rather than blindly casting to `Map<String, Long>`.

### 13.1. Metric DTOs Should Represent Unknown State

Example DTO for group status:

```java
public record StreamGroupStatus(
    String streamKey,
    String groupName,
    long consumers,
    long pending,
    String lastDeliveredId,
    Long lag,           // null when Redis cannot determine lag
    Long entriesRead,   // null when absent or undetermined
    long observedAtEpochMillis
) {}
```

Both `lag` and `entriesRead` use nullable `Long` instead of primitive `long` to represent missing data explicitly. When parsers receive null, keep it **unknown**; never report it as "all processed".

API responses can attach status:

```text
group = billing
pending = 18
lag = unknown
status = needs-investigation
```

Status `needs-investigation` is a **monitoring-system conclusion**, not a value returned by Redis itself.

### 13.2. Do Not Replace Application Health Checks with XINFO

On the Java service side, also measure:

- Message processing latency and `ACK` success/failure rates.
- Downstream call errors and retry counts.
- Last worker heartbeat timestamp.
- End-to-end lag from event creation to read time.
- Duplicate message counts and idempotency hits.

These complement `XINFO CONSUMERS`, because Redis has no visibility into whether external database or API side effects succeeded.

## 14. Designing Dashboards and Alerts

### 14.1. Polling Frequency

`XINFO` can be polled periodically, sized to Stream count, group/consumer count, and Redis load. Never put large `FULL` queries on hot HTTP paths. With thousands of Streams/consumers, run a collector with bounded concurrency, timeouts, and backoff if Redis slows down.

Suggested metrics:

| Metric | Source | How to Track |
| --- | --- | --- |
| Stream length | `XINFO STREAM length` or `XLEN` | Trend of retained entries |
| Group count | `XINFO STREAM groups` | Group configuration changes |
| Group pending | `XINFO GROUPS pending` | Delivered yet un-ACKed backlog |
| Group lag | `XINFO GROUPS lag` | Undelivered backlog; preserve unknown state if null |
| Group consumer count | `XINFO GROUPS consumers` | Consumer-name churn |
| Pending per consumer | `XINFO CONSUMERS pending` | Work distribution |
| Idle / inactive | `XINFO CONSUMERS` | Activity signal, evaluated with context |
| Oldest pending age | Detailed `XPENDING` | Risk of stalled processing |
| Write/ACK rates and error rate | Application metrics | Catch-up and completion health |

### 14.2. Alerts Should Correlate Multiple Signals

Useful alerts should not fire solely on `pending > 0` or `idle > 60000`. For example:

```text
Group "billing" needs investigation when:
  pending grows steadily over a sustained window
  AND multiple entries have idle exceeding expected processing time
  AND app telemetry shows ACK or throughput dropping
```

Alert thresholds must be calibrated per workload, SLO, and job duration. A valid 20-minute batch job cannot share the same threshold as a 50-millisecond handler.

When `lag` is null, collectors should record `lag_known = false` (or an equivalent indicator) instead of emitting `lag = 0`, preventing false "green" dashboards.

### 14.3. Avoid High-Cardinality Labels in Metrics Systems

Exporting every Stream ID or message ID as a metric label creates millions of time series. Keep labels bounded to service, group name, and managed partitions; inspect individual IDs via controlled logs/traces rather than metric labels.

## 15. Common Mistakes When Interpreting XINFO

| Misconception | Consequence | Accurate Understanding |
| --- | --- | --- |
| "`length` is unprocessed message count." | Wrong backlog dashboard | `length` is retained entries; inspect lag and pending too |
| "`pending = 0` means the group received everything." | Undelivered lag may still be huge | Inspect `lag` and `last-delivered-id` |
| "`lag = 0` means all side effects finished." | Pending work may remain | Inspect `pending` and business ACKs |
| "`lag = null` coerced to `0`." | Masks unknown state | Preserve unknown; check trims/cursors |
| "`last-delivered-id` is the last-ACKed ID." | Misreads completion progress | Delivery ID differs from ACK status |
| "`consumers` is live worker count." | Misstates capacity | Consumer is logical metadata |
| "`idle` is CPU idle time." | Falsely flags hung workers | It is time since tracked Redis interaction |
| "`idle` semantics never change across Redis versions." | Alerts break unexpectedly | Redis 7.2 changed `idle` and added `inactive` |
| "Pending entry idle = consumer idle." | Confuses job age with worker activity | Use `XPENDING` for entry age |
| "`XACK` deletes log entries." | Assumes storage frees automatically | ACK clears PEL; retention handles cleanup separately |
| "`XINFO STREAM FULL` is safe at any size." | Huge responses, latency, payload leaks | Use small `COUNT`; avoid routine `COUNT 0` |
| "Empty `XINFO CONSUMERS` means Stream is empty." | Confuses uninitialized consumers with empty Stream | Check `XLEN`, group existence, and readers |
| "Numeric difference of Stream IDs equals lag." | Wrong due to non-contiguous IDs | Use Redis's `lag` field when available |
| "Replica `XINFO` always reflects latest state." | Replication lag | Read from primary when consistency matters |
| "`XINFO` confirms DB transactions committed." | Wrong layer of responsibility | Combine idempotency and app telemetry |

## 16. Redis CLI Lab with Expected Results

Operate only on demo keys. Auto-generated `XADD` IDs **differ on every run**; verify invariant metrics rather than exact hardcoded IDs.

### Exercise 1. XINFO STREAM Before and After Writes

```redis
DEL demo:stream:xinfo:lab:basic
XADD demo:stream:xinfo:lab:basic * type A
XADD demo:stream:xinfo:lab:basic * type B
XINFO STREAM demo:stream:xinfo:lab:basic
XLEN demo:stream:xinfo:lab:basic
```

**Expected:** `length = 2`, `XLEN = 2`; `first-entry` and `last-entry` exist with ascending IDs. Do not predict exact wall-clock IDs.

### Exercise 2. Inspecting an Unread Group

```redis
DEL demo:stream:xinfo:lab:group
XADD demo:stream:xinfo:lab:group * type A
XADD demo:stream:xinfo:lab:group * type B
XADD demo:stream:xinfo:lab:group * type C
XGROUP CREATE demo:stream:xinfo:lab:group lab-group 0
XINFO GROUPS demo:stream:xinfo:lab:group
```

**Expected:** `lab-group` has `pending = 0` and three undelivered entries. On Redis versions computing lag here, `lag` is **3**; on older versions, the field is absent.

### Exercise 3. Deliver Two Entries and Inspect Pending

```redis
XREADGROUP GROUP lab-group worker-a COUNT 2 STREAMS demo:stream:xinfo:lab:group >
XINFO GROUPS demo:stream:xinfo:lab:group
XINFO CONSUMERS demo:stream:xinfo:lab:group lab-group
XPENDING demo:stream:xinfo:lab:group lab-group
```

**Expected:** two entries delivered, group has `pending = 2`, consumer `worker-a` has `pending = 2`. If Redis determines `lag`, roughly **1** entry remains undelivered. Save the actual ID of the first entry.

### Exercise 4. ACK One Entry and Reconcile Metrics

Replace `<first-entry-id>` with the real ID returned by `XREADGROUP` in Exercise 3:

```text
XACK demo:stream:xinfo:lab:group lab-group <first-entry-id>
```

After running with the substituted ID:

```redis
XINFO GROUPS demo:stream:xinfo:lab:group
XINFO CONSUMERS demo:stream:xinfo:lab:group lab-group
XLEN demo:stream:xinfo:lab:group
```

**Expected:** `pending` drops from 2 to **1**; `XLEN` stays **3** because ACK does not delete entries. Undelivered `lag` does not change from ACKing alone.

### Exercise 5. Create a Second Consumer

```redis
XREADGROUP GROUP lab-group worker-b COUNT 1 STREAMS demo:stream:xinfo:lab:group >
XINFO GROUPS demo:stream:xinfo:lab:group
XINFO CONSUMERS demo:stream:xinfo:lab:group lab-group
```

**Expected:** group records **two consumer names**, `worker-a` and `worker-b`. Without further ACKs, group pending is **2**: one left on `worker-a` and the newly delivered one on `worker-b`. `lag` drops to `0` once all three entries are delivered.

### Exercise 6. Bounded FULL

```redis
XINFO STREAM demo:stream:xinfo:lab:group FULL COUNT 2
```

**Expected:** expanded output shows Stream/group metadata and partial entries/pending capped by `COUNT`; exact layout depends on Redis version and RESP. Avoid changing to `COUNT 0` on truly large Streams.

### Exercise 7. Group Created at the End

```redis
XGROUP CREATE demo:stream:xinfo:lab:group future-only $
XINFO GROUPS demo:stream:xinfo:lab:group
```

**Expected:** `future-only` starts at the end of the existing Stream and does not pull old backlog via `XREADGROUP ... >`. Initial `pending` is 0. Analyze why having `pending = 0` on both `future-only` and a caught-up `lab-group` does not mean they are in equivalent states.

### Exercise 8. Handling Nonexistent Groups or Keys

```redis
XINFO STREAM demo:stream:xinfo:lab:not-exist
XINFO CONSUMERS demo:stream:xinfo:lab:group missing-group
```

**Expected:** Redis returns appropriate errors for missing keys or groups. Never interpret errors as `pending = 0`.

### Exercise 9. Comparing Metadata with Retained Entries

Create a separate Stream to avoid disturbing the group lab:

```redis
DEL demo:stream:xinfo:lab:trim
XADD demo:stream:xinfo:lab:trim * type A
XADD demo:stream:xinfo:lab:trim * type B
XADD demo:stream:xinfo:lab:trim * type C
XTRIM demo:stream:xinfo:lab:trim MAXLEN = 1
XINFO STREAM demo:stream:xinfo:lab:trim
XRANGE demo:stream:xinfo:lab:trim - +
```

**Expected:** only one entry remains after exact trimming. `length` is **1**; on supported versions, `entries-added` still reflects total entries ever added. `last-generated-id` is not a count of remaining entries.

## 17. Case Study: Operating a Payment Processing Group

An e-commerce platform has:

```text
Stream key: prod:shop:orders:events
Group:      payment-workers
Consumers:  pay-01, pay-02, pay-03
```

The dashboard shows an illustrative snapshot:

| Metric | Value |
| --- | ---: |
| Stream length | 50,000 |
| Group consumers | 3 |
| Group pending | 2,500 |
| Group lag | 0 |
| `pay-01 pending` | 2,300 |
| `pay-02 pending` | 100 |
| `pay-03 pending` | 100 |

**Analysis:** the group has delivered all latest entries according to Redis (`lag = 0`), yet **2,500 delivered entries remain un-ACKed**. Heavy skew on `pay-01` points to investigating that consumer's work distribution and processing health. From these numbers alone, you cannot conclude `pay-01` is dead or that all 2,300 messages failed.

Recommended diagnostic steps:

1. Call `XINFO CONSUMERS prod:shop:orders:events payment-workers` to check `pending`, `idle`, and `inactive` per consumer.
2. Call `XPENDING prod:shop:orders:events payment-workers - + 10` (optionally filtering by consumer) to inspect pending ages.
3. Cross-reference `pay-01`'s heartbeats/process health and application ACK rate.
4. If confirmed dead and jobs are safe to retry, apply your designed claim/retry workflow rather than bulk ACKing.
5. Check retention: do payloads for those pending entries still exist in the log? If trimmed too aggressively, retries can hit missing payloads.

### Follow-Up Questions

- If `lag = null` the next day, should the dashboard show `0`? Why or why not?
- If `pending = 0` yet `lag = 8,000`, how does the problem differ from the snapshot above?
- If a consumer shows low `idle` yet huge `pending`, what scenarios could explain it?
- When upgrading Redis from an older version to 7.2+, how does the interpretation of `idle` change?
- If the group ACKed everything while `length` stays 50,000, does Redis delete those entries automatically?

## 18. Checklist Before Using XINFO in Production

1. **Identify the right scope:** Stream metadata, group metadata, or consumer metadata?
2. **Never conflate metrics:** `length`, `lag`, `pending`, and `last-delivered-id` describe distinct states.
3. **Handle unknown values:** `lag` and `entries-read` can be absent/null; never turn them into `0`.
4. **Verify version behavior:** Redis 7.0 added `lag`/`entries-read`; Redis 7.2 changed `idle` semantics and added `inactive`.
5. **Separate logical consumers from network clients:** `XINFO CONSUMERS` does not replace `CLIENT LIST` or health checks.
6. **Keep reads bounded:** avoid `FULL COUNT 0` and `XRANGE - +` on large Streams.
7. **Protect payloads:** `first-entry`, `last-entry`, and `FULL` can leak sensitive contents into logs.
8. **Use `XPENDING` for details:** inspect specific IDs and ages rather than only totals.
9. **Never ACK/claim just while investigating:** mutations need idempotency and clear retry rules.
10. **Remember retention:** ACKs do not delete logs; trimming can strip payloads from pending entries.
11. **Correlate application telemetry:** Redis cannot see database/API outcomes outside Redis.
12. **Design dashboards properly:** preserve unknown state, tune alerts to SLOs, avoid per-Stream-ID metric labels.
13. **Restrict access:** use Redis ACLs, namespaces, and per-environment privileges; disallow arbitrary reads of sensitive metadata/payloads.
14. **Validate Java parsing:** ensure parsers handle RESP2/RESP3, new fields, and nulls for your exact driver.

**Conclusion:** `XINFO STREAM` inspects **the log**, `XINFO GROUPS` inspects **group delivery progress and pending counts**, and `XINFO CONSUMERS` inspects **per-consumer metadata**. Combining them with `XPENDING`, application telemetry, and retention policies enables accurate Redis Streams diagnostics while avoiding false assumptions like "lag 0 means all done" or "high idle means worker crashed". This observational foundation is essential before tuning and operating Redis event pipelines in Java systems.
