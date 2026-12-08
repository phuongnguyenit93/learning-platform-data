# XRANGE, XREVRANGE, and History Retrieval in Redis Streams

## 1. The Problem: Re-Reading Past Events

Redis is a key–value data system supporting String, Hash, Set, Sorted Set, Streams, TTL, replication, clustering, and Java clients. With **Streams**, Redis stores a sequence of records ordered by **Stream ID**. Each record (entry) consists of an ID and `field–value` pairs, such as order ID, status, and recorded timestamp.

In real systems, many queries are not meant to wait for new events, but to **re-read history**:

- Display the most recent statuses of an order, from newest to oldest.
- Inspect events within a time range to diagnose an error.
- Paginate audit history for an admin UI.
- Re-read a segment of a Stream to compare source data after an incident.
- Gather evidence for analysis, noting that a Stream subject to trimming or deletion cannot replace an immutable audit store.

The two foundational commands are **`XRANGE`** (reading in ascending ID order) and **`XREVRANGE`** (reading in descending ID order). Both return entries **still present in the Stream**, without marking them processed, acknowledging work, or waiting for new events.

**Learning objectives**

1. Understand Stream IDs of the form `milliseconds-sequence` and how Redis orders entries.
2. Use `XRANGE`, `XREVRANGE`, `COUNT`, `-`/`+` bounds, and exclusive `(ID` bounds.
3. Design forward and backward pagination by ID, avoiding duplicate items at page boundaries.
4. Distinguish history reads from `XREAD`, `XREADGROUP`, and the consumer group mechanism.
5. Understand the impact of `XDEL`, `XTRIM`, retention limits, and concurrent entry additions.
6. Apply in Java, recognizing memory cost, latency, and Redis Cluster constraints.

## 2. A Stream Consists of Entries Ordered by ID

A Redis Stream is stored under a single **key**. Inside the key are multiple entries:

```text
Stream key: events:order:42

ID                 Data fields
----------------------------------------------------------
1700000000000-0    type=CREATED   orderId=42
1700000000120-0    type=PAID      orderId=42
1700000000120-1    type=PACKED    orderId=42
1700000000300-0    type=SHIPPED   orderId=42

          Ascending order by ID -->
```

Standard IDs have two components:

```text
<milliseconds>-<sequence>
```

- **Milliseconds:** a non-negative 64-bit integer part usually tied to time in milliseconds since the Unix epoch.
- **Sequence:** the second component used to distinguish and order entries sharing the same milliseconds part.
- Redis compares the two components **numerically**, first by milliseconds and then by sequence. For example, `1700000000120-1` is greater than `1700000000120-0` but smaller than `1700000000300-0`.
- Newly added entry IDs within a Stream must increase per Redis rules; you cannot arbitrarily add an ID older than the highest ID already created.

When calling `XADD key * ...`, Redis auto-assigns the ID. The milliseconds part usually correlates with the server clock, but **is not synonymous with the exact moment a business event occurred**. Late data, upstream queues before Redis, or system clock differences can cause actual event time to differ from the time component in the ID.

If you need to filter by an independent business timestamp, store an explicit field such as `occurredAt` and choose an appropriate indexing strategy. `XRANGE` reads by **Stream ID**, and does not automatically filter by field contents.

## 3. Preparing a Test Stream

The commands below are for a test Redis instance; to make examples reproducible, **explicit IDs** are used instead of auto-generated IDs. Do not use these past IDs on a key that already holds newer entries.

```redis
XADD lab:stream:history 1700000000000-0 type CREATED orderId 42
XADD lab:stream:history 1700000000120-0 type PAID orderId 42
XADD lab:stream:history 1700000000120-1 type PACKED orderId 42
XADD lab:stream:history 1700000000300-0 type SHIPPED orderId 42
XLEN lab:stream:history
TYPE lab:stream:history
```

On a fresh empty key, successful `XADD` commands return the assigned IDs; `XLEN` returns `4`; `TYPE` returns `stream`. If the key already exists from a previous exercise, use a fresh `lab:` name to preserve expected results. Do not run `DEL` on a key holding someone else's data just to reset an exercise.

Entries can be added using auto-generated IDs as follows:

```redis
XADD lab:stream:auto * type CREATED orderId 99
```

The command returns the actual ID assigned by Redis, such as `<milliseconds>-0`. Do not treat an illustrative ID in this lesson as an exact prediction of the server-assigned time component.

## 4. XRANGE: Reading History from Oldest to Newest

### Syntax

```redis
XRANGE key start end [COUNT count]
```

`start` is the **lowest ID**, and `end` is the **highest ID** to read. Redis returns entries in **ascending** ID order; by default both bounds are **inclusive**. If the key does not exist or no entries match the range, the result is an **empty array**, not the `nil` of a single-String read.

Examples:

```redis
XRANGE lab:stream:history - +
XRANGE lab:stream:history 1700000000120-0 1700000000300-0
XRANGE lab:stream:history 1700000000120-0 1700000000120-0
```

- `-` represents the lowest possible bound; `+` is the highest possible bound. `XRANGE key - +` reads **all existing entries** in the Stream.
- The second command returns the `PAID`, `PACKED`, and `SHIPPED` entries.
- The third command retrieves only the entry with exact ID `1700000000120-0` if it still exists.

An entry can have multiple fields; the `XRANGE` reply consists of **the ID and field–value pairs** per the Redis protocol. Java clients can map them into a `StreamMessage` object containing the ID and a body map.

### COUNT: Limiting Returned Entries

```redis
XRANGE lab:stream:history - + COUNT 2
```

The result starts with the two entries having the lowest IDs, namely `CREATED` and `PAID`. **`COUNT 2` limits the number of entries in this single call's response**; it does not delete the two entries, create a server-side cursor, or alter the Stream's retention limit.

Avoid using `XRANGE key - +` without `COUNT` on large Streams in a request path: Redis must read and transmit all existing entries, which can produce huge responses, increase latency, and consume Java heap. Paginate by ID instead.

## 5. XREVRANGE: Reading History from Newest to Oldest

### Syntax and Common Pitfall

```redis
XREVRANGE key end start [COUNT count]
```

`XREVRANGE` returns entries in **descending** ID order. Unlike `XRANGE`, the **upper bound comes first and the lower bound comes second**. `+` still denotes the highest bound, and `-` denotes the lowest bound.

```redis
XREVRANGE lab:stream:history + -
XREVRANGE lab:stream:history + - COUNT 2
XREVRANGE lab:stream:history 1700000000120-1 1700000000000-0
```

With the sample data:

| Command | Returned ID Order |
| --- | --- |
| `XRANGE key - +` | `1700000000000-0`, `1700000000120-0`, `1700000000120-1`, `1700000000300-0` |
| `XREVRANGE key + -` | `1700000000300-0`, `1700000000120-1`, `1700000000120-0`, `1700000000000-0` |
| `XREVRANGE key + - COUNT 2` | `1700000000300-0`, `1700000000120-1` |

This is the natural way to show the **20 most recent events** in a UI. Note that "most recent" here means **highest ID**, not necessarily the event with the newest business timestamp if data was written late.

### Result When the Range Is Invalid

If the upper bound is smaller than the lower bound, no entries match the condition. For example:

```redis
XREVRANGE lab:stream:history 1700000000000-0 1700000000300-0
```

Do not intuitively swap the two arguments of `XREVRANGE` into "start then end": always verify **upper bound first, lower bound second**.

## 6. Inclusive and Exclusive Bounds: Foundation for Pagination

By default, the ID bounds of `XRANGE` and `XREVRANGE` **include** an entry whose ID exactly matches the bound. You can add the **`(`** prefix before an ID to **exclude** that exact ID from the range.

Example reading entries after `1700000000120-0`:

```redis
XRANGE lab:stream:history (1700000000120-0 +
```

The result contains `1700000000120-1` and `1700000000300-0`, but **not** `1700000000120-0`.

Similarly, reading backward for entries **less than** `1700000000120-1`:

```redis
XREVRANGE lab:stream:history (1700000000120-1 -
```

The result is `1700000000120-0` followed by `1700000000000-0`. Here `(` applies to the **upper bound** of the descending query.

**Why are exclusive bounds needed?** If page 1 ends at ID `X`, and page 2 starts at `X` with an inclusive bound, the same entry will appear on both pages. Using `(X` enables continuous pagination without repeating the boundary ID.

### Milliseconds-Only ID Shorthand

Redis supports specifying ID bounds using only the milliseconds part without writing the full sequence in some range syntaxes. In range queries, a lower bound given as milliseconds is interpreted starting from the minimum sequence, while an upper bound extends to the maximum sequence. For example, to fetch entries within millisecond `1700000000120`:

```redis
XRANGE lab:stream:history 1700000000120 1700000000120
```

The result includes both `1700000000120-0` and `1700000000120-1`. However, when building a **pagination cursor**, always store the **full two-part ID returned by Redis**, not just the milliseconds part; otherwise, you can miss entries in the same millisecond or mishandle bounds.

## 7. Forward Pagination: Reading Oldest to Newest Without Duplicate IDs

Suppose a UI wants to load two entries per page in ascending order.

**First page:**

```redis
XRANGE lab:stream:history - + COUNT 2
```

Expected result:

```text
1700000000000-0  CREATED
1700000000120-0  PAID
```

Save the **last ID of the page**: `1700000000120-0`.

**Next page:**

```redis
XRANGE lab:stream:history (1700000000120-0 + COUNT 2
```

Result:

```text
1700000000120-1  PACKED
1700000000300-0  SHIPPED
```

If more data existed, page 3 would continue with lower bound `(1700000000300-0`. The query returns an empty array when no more entries remain in range.

Algorithm:

```text
cursor = "-"                   # No page read yet
repeat:
    entries = XRANGE(key, cursor, "+", COUNT=pageSize)
    if entries is empty: stop
    process entries in ascending ID order
    lastId = entries[-1].id
    cursor = "(" + lastId    # Exclude the last ID of the page just read
```

**Important note:** `+` means an unfixed upper bound. If producers continue calling `XADD` while you paginate, later page queries may see newly added entries. That is the behavior of reading a live Stream, **not** a point-in-time historical snapshot.

## 8. Reverse Pagination: Showing Newest First

This is the most common case for event history UIs.

**First page:**

```redis
XREVRANGE lab:stream:history + - COUNT 2
```

Expected result:

```text
1700000000300-0  SHIPPED
1700000000120-1  PACKED
```

Take the **smallest ID on the page**, which is the ID at the **end of the result list**: `1700000000120-1`.

**Next page:**

```redis
XREVRANGE lab:stream:history (1700000000120-1 - COUNT 2
```

Result:

```text
1700000000120-0  PAID
1700000000000-0  CREATED
```

Algorithm:

```text
upperBound = "+"              # Start at the newest entry
repeat:
    entries = XREVRANGE(key, upperBound, "-", COUNT=pageSize)
    if entries is empty: stop
    display entries in descending ID order
    oldestId = entries[-1].id
    upperBound = "(" + oldestId  # Exclude the oldest ID of the page just read
```

**Do not** take the first ID of the page as the next-page cursor when reading backward: that is the **newest** ID, risking duplicate items on the next page. For reverse pagination, the next cursor must be based on the **last (smallest) ID** of the page.

### Should You Use Page Offsets Like SQL?

`XRANGE` and `XREVRANGE` have no `OFFSET` parameter to jump to "page 10,000". `COUNT` limits the number of entries returned **from the ID bound**. ID-based cursor design fits the Streams model and avoids scanning all previous pages just to skip by offset. If a product needs to jump directly to a specific date, you can compute a timestamp bound (subject to the caveats below) or maintain a separate index.

## 9. Retrieving History by Time Range

Because the first part of an ID usually represents time in milliseconds, you can use ID bounds to query a range of **Stream write time**:

```redis
XRANGE lab:stream:history 1700000000000 1700000000120
```

In this example, the query retrieves entries from milliseconds `1700000000000` through `1700000000120`, including both entries sharing millisecond `1700000000120`.

When an API takes `fromInclusive` and `toExclusive` inputs in milliseconds, there are two approaches:

- Normalize them to corresponding ID bounds and use an **exclusive bound** properly when the upper bound is not inclusive.
- Or use millisecond bounds and filter/trim boundaries according to tested time rules.

Never convert Unix **seconds** to millisecond Stream IDs while forgetting to multiply by 1,000. For example, `1700000000` (seconds) and `1700000000000` (milliseconds) differ by three trailing zeros, so mixing them up queries the wrong time range.

**Very important limitation:** if the application supplies manual IDs or events arrive late, the ID's milliseconds part does not necessarily equal `occurredAt` in the payload. `XRANGE` filters only by Stream ID. If exact filtering by business timestamp is mandatory, build a separate index such as a timestamp-scored Sorted Set or use an appropriate storage/search system.

### Avoiding Confusion Between Redis ID Order and Text String Order

Applications should not use lexicographical comparison of **ID strings** for pagination rules. For example, comparing strings `"9-0"` and `"10-0"` can yield a different result than numeric comparison. Use a structure splitting both numeric components or let Redis handle ID bounds directly.

## 10. Can History Remain Stable While Producers Keep Writing?

**Do not assume multiple `XRANGE` calls form a consistent snapshot.** Between pages:

- Producers can append new entries with higher IDs.
- `XDEL` can delete an entry that previously appeared.
- `XTRIM` or `MAXLEN`/`MINID` limits can evict older entries.
- Clients can time out or retry; without tracking the cursor properly, pages can repeat.

### Fixing the Upper Bound for a Forward Scan

One way to prevent entries **added after the scan begins** from entering a forward scan is to fetch the highest ID initially:

```redis
XREVRANGE lab:stream:history + - COUNT 1
```

Suppose the result is `1700000000300-0`. Then:

```redis
XRANGE lab:stream:history - 1700000000300-0 COUNT 2
XRANGE lab:stream:history (1700000000120-0 1700000000300-0 COUNT 2
```

A fixed upper bound ignores IDs added beyond the pinned ID. However, **it does not turn the data into a snapshot**: old entries can still be deleted/trimmed during the scan, and data restoration or topology changes must also be handled per system contracts.

### Handling Retries and the Final Boundary

- Store the client-side cursor together with the stream key, time filter, sort direction, and pinned bound.
- Update the cursor only after **successfully processing** the current page; for processing with external side effects, use idempotency.
- Getting fewer results than `COUNT` usually means reaching the end of the range **at call time**, though new data can arrive later (in an unpinned forward scan).
- Empty results caused by data deletion between calls do not mean Redis lost Stream capability; inspect retention policies and Stream state.

## 11. Distinguishing XRANGE/XREVRANGE from XREAD and Consumer Groups

The commands serve different purposes:

| Command | Purpose | Does It Change Consumer Group Processing State? |
| --- | --- | --- |
| `XRANGE` | Read existing entries in ascending ID order within a range. | **No**. |
| `XREVRANGE` | Read existing entries in descending ID order within a range. | **No**. |
| `XREAD` | Read entries with IDs higher than a specified ID; can wait with `BLOCK`. | Does not manage a group's PEL. |
| `XREADGROUP` | Read by consumer group and delivery state. | **Yes**, can create/update group pending state. |
| `XACK` | Acknowledge an ID as processed in a group. | Yes, affects the Pending Entries List (PEL). |

Example one-off history read:

```redis
XRANGE lab:stream:history - + COUNT 10
```

Example reading the next entries after an ID in a stream:

```redis
XREAD COUNT 10 STREAMS lab:stream:history 1700000000120-0
```

`XREAD` reads entries with IDs **greater than** the specified ID; `XRANGE` by default **includes** the exact bound entry. If you want to wait for new entries after a point in time, `XREAD BLOCK` is usually better than a continuous `XRANGE` polling loop.

**Reading history with `XRANGE` does not mark entries as processed by a consumer group.** Do not use entry counts returned by `XRANGE` to infer group backlog or pending items. Inspect `XPENDING`, `XINFO GROUPS`, and proper acknowledgement mechanisms.

## 12. History Is Not Guaranteed Intact: XDEL, XTRIM, and Retention

Redis Streams are not a permanent history archive by default. Applications can delete entries or trim them to bound memory.

### XDEL: Deleting an Entry by ID

```redis
XDEL lab:stream:history 1700000000120-0
XRANGE lab:stream:history - +
```

After `XDEL`, the `PAID` entry no longer appears in `XRANGE`. Other entries retain their IDs; Redis **does not renumber** subsequent IDs after deletion.

`XDEL` may not immediately reduce allocated memory by the exact bytes of the entry because Streams pack multiple entries into internal nodes. Pending references in consumer groups may still point to deleted IDs, so delete/retention policies must coordinate with event consumption.

### XTRIM: Trimming by Length or ID Threshold

```redis
XTRIM lab:stream:history MAXLEN ~ 1000
```

This example caps capacity by **entry count** in approximate mode (`~`). On a small test Stream with few entries, the command may delete nothing. On large Streams, `~` lets Redis trim at efficient structural boundaries and **does not guarantee** the exact length is 1,000 at all times.

Example trimming by minimum ID on Redis versions supporting `MINID`:

```redis
XTRIM lab:stream:history MINID 1700000000120-0
```

This command removes entries with IDs **smaller than** the threshold per `MINID` semantics. `MINID` compares IDs and does not check an `occurredAt` field in the payload. Verify syntax, options, and version support on your target server.

Producers can also set limits at write time, for example:

```redis
XADD lab:stream:bounded MAXLEN ~ 1000 * type TEST value 1
```

This is a **retention** mechanism, not an individual per-entry TTL. `EXPIRE key 86400` expires **the entire Stream key**, rather than making each entry vanish 24 hours after insertion.

### Why Might a History Query Return Fewer Entries Than Expected?

- Entries were never written or were deleted by `XDEL`.
- The Stream was bounded by `XTRIM` or `XADD ... MAXLEN/MINID`.
- The Stream key expired via TTL, was deleted, or the client points to a different Redis deployment.
- ID bounds or `XRANGE`/`XREVRANGE` argument order were reversed.
- The application used the wrong timestamp unit or confused business time with Stream ID.

Do not use a trimmed Stream as the sole storage for evidence that must be kept long-term; if integrity/immutability is required, design an appropriate archive store.

## 13. Inspecting a Stream Before Querying History

Useful administrative/diagnostic commands:

```redis
XLEN lab:stream:history
XINFO STREAM lab:stream:history
XRANGE lab:stream:history - + COUNT 1
XREVRANGE lab:stream:history + - COUNT 1
TYPE lab:stream:history
MEMORY USAGE lab:stream:history
```

| Command / Metric | Question Answered | Notes |
| --- | --- | --- |
| `XLEN key` | How many entries remain in the Stream? | Not total entries ever written in history. |
| `XINFO STREAM key` | Metadata such as length, first/last entry, recently generated ID, and structure info. | Specific fields vary by version; first/last entry can shift due to trimming. |
| `XRANGE key - + COUNT 1` | Entry with the lowest existing ID? | Not necessarily the very first entry ever created. |
| `XREVRANGE key + - COUNT 1` | Entry with the highest existing ID? | Not necessarily the highest business timestamp. |
| `MEMORY USAGE key` | Roughly how much memory has Redis allocated for the key? | Not raw payload bytes or total RSS. |
| `INFO memory` | Server-level memory load. | Does not directly show how many bytes a single entry occupies. |

`XINFO STREAM` can report `last-generated-id` as well as the currently stored first and last entries. **`last-generated-id` is not guaranteed to be an entry that still exists**; that entry may have been deleted. If you want to pin a bound to an **entry that is actually still readable**, `XREVRANGE key + - COUNT 1` is usually clearer.

### Observing Empty Streams and Nonexistent Keys

`XRANGE` and `XREVRANGE` return an empty array when no matching entries exist. `XINFO STREAM` on a nonexistent key may return an error. Distinguish three cases: the Stream has not been created yet, the Stream is currently empty, and the Stream has entries but the query range misses them. Do not assume an empty array proves the Redis connection failed.

## 14. Complexity, Large Responses, and Redis Cluster

In Redis's cost model, `XRANGE` and `XREVRANGE` have complexity around **`O(log N + M)`**, where `N` is the number of entries in the Stream and `M` is the number of entries returned. Redis uses an ID-indexed structure to locate the start position and then iterates over subsequent entries.

However, `COUNT 20` does not mean every reply has the same byte size: a single entry may contain large fields/values. As data grows, network transfer and JSON/map decoding in Java can outweigh seek cost.

Key guidelines:

1. Always enforce a **reasonable page size** in history-reading APIs; avoid unbounded `XRANGE - +` on large Streams.
2. Enforce entry byte/payload limits at the producer layer; do not allow an event to carry huge blobs when only metadata is needed.
3. Use IDs as cursors; do not load an entire Stream into Java and call `subList` to paginate.
4. Monitor Stream length, memory footprint, p95/p99 latency, response bytes, and timeout errors.
5. When a Stream serves multiple consumers, check both retention and pending backlog before trimming data.

### Cluster Shards by Key, Not Per Entry

In Redis Cluster, **all entries of a Stream key** belong to one hash slot managed by one primary. Adding nodes does not automatically split a hot Stream across shards.

If a system has thousands of tenants or orders, you can use separate keys like `events:order:42`, `events:order:43` to distribute load by key. For a single extremely hot shared Stream, you can split it into Stream shards such as `events:shard:0`, `events:shard:1` with distribution and aggregation rules.

**Trade-off:** separate Stream shards do not automatically provide a single global order. If a unified history UI across shards is needed, you must define how to merge by timestamp, source ID, and tie-breaker, while handling late events and cross-node clock skew. Never compare IDs from two different Streams directly to infer an absolute business order.

## 15. Java Example with Lettuce: Paginating History

Synchronous Java example using Lettuce against a test Redis instance. The application queries at most 20 of the newest entries instead of loading the entire Stream:

```java
import io.lettuce.core.Limit;
import io.lettuce.core.Range;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class StreamHistoryExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:stream:java-history";

            // Producer writes a few events using auto-generated IDs.
            redis.xadd(key, java.util.Map.of("type", "CREATED", "orderId", "42"));
            redis.xadd(key, java.util.Map.of("type", "PAID", "orderId", "42"));
            redis.xadd(key, java.util.Map.of("type", "SHIPPED", "orderId", "42"));

            // First page: newest to older, without loading the whole Stream.
            List<StreamMessage<String, String>> page = redis.xrevrange(
                    key,
                    Range.<String>unbounded(),
                    Limit.from(0).count(20)
            );

            for (StreamMessage<String, String> message : page) {
                System.out.println(message.getId() + " " + message.getBody());
            }

            if (!page.isEmpty()) {
                String oldestId = page.get(page.size() - 1).getId();

                // Next page: upper bound excludes the oldest ID of the previous page.
                Range<String> older = Range.from(
                        Range.Boundary.<String>unbounded()
                ).to(Range.Boundary.excluding(oldestId));

                List<StreamMessage<String, String>> nextPage = redis.xrevrange(
                        key, older, Limit.from(0).count(20)
                );
                System.out.println("older page size=" + nextPage.size());
            }
        } finally {
            client.shutdown();
        }
    }
}
```

The `Range`, `Limit`, and `xrevrange` APIs depend on the Lettuce version; when integrating, verify method signatures against **the exact library version in use**. This example focuses on the pagination mechanism: the upper bound of the next page is the **exclusive oldest ID** from the previous page, not a numeric offset.

In real systems:

- Do not create a new `RedisClient` per HTTP request; manage connections and client lifecycle at the application level.
- Configure timeouts, TLS, ACLs, Redis Cluster routing, and appropriate retry policies.
- If processing entries causes external side effects, save checkpoints/cursors **after processing succeeds** and design idempotent operations. `XRANGE` does not automatically record checkpoints.
- Validate pagination inputs from clients (key, ID, `COUNT`, time range); do not allow a request to arbitrarily read another tenant's history or request excessively large pages.
- When you need to read multiple Streams concurrently or wait for events, evaluate `XREAD`/`XREADGROUP` and a dedicated consumer architecture rather than turning `XRANGE` APIs into continuous polling loops.

## 16. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `XREVRANGE` returns empty even though Stream has data. | Lower bound placed before upper bound, swapping arguments. | Run `XREVRANGE key + -`, then narrow by ID. |
| Last item of previous page repeats at start of next page. | Used inclusive bound for boundary cursor. | Prepend `(` before the ID to exclude it. |
| Reverse pages repeat multiple entries. | Used the **first** ID of the page as cursor instead of the last (smallest) ID. | Use `page[page.length - 1].id` as the exclusive upper bound. |
| Entries sharing the same milliseconds are skipped. | Kept only milliseconds and dropped sequence in cursor. | Store the full `ms-seq` ID. |
| Date-based history query returns wrong range. | Confused Unix seconds vs milliseconds or `occurredAt` vs ID. | Normalize timezone, units, time definition, and bounds. |
| `XRANGE - +` causes timeout or Java heap exhaustion. | Reading an entire huge Stream. | Use `COUNT` with cursors and cap entry payload sizes. |
| `XLEN` is smaller than total events ever emitted. | `XDEL`, `XTRIM`, `MAXLEN`, or key deletion occurred. | Inspect retention and producer write paths. |
| Deleted event still appears in a consumer group's pending list. | PEL state can persist independently of deleted entry payloads. | Check `XPENDING`, `XINFO GROUPS`, and pending cleanup policies. |
| `XRANGE` does not reduce pending count. | History commands do not acknowledge consumer groups. | Use `XACK` and group processing workflows as appropriate. |
| Cannot read newly created key. | Wrong endpoint/DB, wrong stream key, expired TTL, or trimmed data. | Check `TYPE`, `XLEN`, `XINFO STREAM`, TTL, and client config. |
| Multi-page query sees changing data. | Concurrent `XADD`/`XDEL`/`XTRIM` on Stream. | Pin upper bound and use ID cursors, but do not treat as an absolute snapshot. |
| Redis Cluster has one very hot primary. | One large Stream resides in a single hash slot. | Split keys/shards intentionally and design merged ordering. |

## 17. Practice Exercises with Expected Answers

### Exercise A — Ranges and Order

With a **brand-new Stream that has never held entries**:

```redis
XADD lab:practice:stream 1700000010000-0 event A
XADD lab:practice:stream 1700000010000-1 event B
XADD lab:practice:stream 1700000010200-0 event C
XADD lab:practice:stream 1700000010300-0 event D

XRANGE lab:practice:stream - + COUNT 3
XREVRANGE lab:practice:stream + - COUNT 3
XRANGE lab:practice:stream 1700000010000 1700000010000
```

Predict the first three entries when reading forward, the first three when reading backward, and how many entries share milliseconds `1700000010000`. The expected answers are **A, B, C**; **D, C, B**; and **2**, respectively. Explain why the sequence number distinguishes A and B.

### Exercise B — Computing Cursors Yourself

Keep `COUNT 2` with entries A, B, C, D above:

```redis
XRANGE lab:practice:stream - + COUNT 2
XRANGE lab:practice:stream (1700000010000-1 + COUNT 2

XREVRANGE lab:practice:stream + - COUNT 2
XREVRANGE lab:practice:stream (1700000010200-0 - COUNT 2
```

In the forward queries, the two pages are **A, B** and **C, D**. In the reverse queries, the two pages are **D, C** and **B, A**. Write out the cursor-selection rule for both directions and explain why `(` is required.

### Exercise C — Retention and Missing History

After completing Exercises A/B, test on the **same test key**:

```redis
XDEL lab:practice:stream 1700000010000-0
XLEN lab:practice:stream
XRANGE lab:practice:stream - +
XTRIM lab:practice:stream MAXLEN 2
XLEN lab:practice:stream
XRANGE lab:practice:stream - +
```

`XTRIM ... MAXLEN 2` performs exact trimming (without `~`), keeping at most the two newest remaining entries. Observe that IDs are not renumbered from scratch and that trimming affects the ability to retrieve old history. Do not apply delete/trim commands on production Streams without authorization.

### Exercise D — Designing an Order History API

Propose an API `GET /orders/{orderId}/events?cursor=...&limit=20` with these requirements:

1. Newest events first, supporting loading older pages.
2. No duplicate entries across pages even when multiple entries share the same milliseconds.
3. Prevent reading another tenant's history.
4. Retain data for 90 days and warn when queries exceed the retention window.
5. Allow producers to keep writing continuously, while clearly explaining in the UI that this is not an immutable snapshot.

Specify the key pattern, `limit` validation, how the cursor is built from the page's last ID, the appropriate `XREVRANGE` command, TTL/trim policies, and how to verify which IDs currently remain in the Stream.

### Self-Check Questions

1. How do `XRANGE` and `XREVRANGE` order entries differently? What is the argument order for the two bounds in `XREVRANGE`?
2. What do `-` and `+` mean in Stream ID ranges?
3. Why does `COUNT 20` not create a server-side cursor?
4. When reading in reverse, should you use the first or last ID of a page to fetch older entries next?
5. Why can paginating solely by the milliseconds part skip entries?
6. Does `XRANGE key - +` mark entries as acknowledged by a consumer group?
7. Does `XREAD STREAMS key id` include the entry matching `id` like `XRANGE key id +` does?
8. Does `XTRIM MAXLEN ~ 1000` guarantee there are always exactly 1,000 entries?
9. Why does pinning the upper ID bound not create an absolute snapshot when `XDEL`/`XTRIM` occur?
10. If an event's `occurredAt` is much earlier than when `XADD` ran, should you use the Stream ID's milliseconds part as the business time?

## 18. Summary

**`XRANGE`** reads currently existing entries in **ascending** ID order, while **`XREVRANGE`** reads in **descending** ID order and takes bounds **high first, low second**. `COUNT` limits the number of entries per response; the **`(`** prefix excludes the boundary ID and is the key to correct pagination, especially when multiple entries share the same milliseconds.

In Java applications, use cursors containing the **full Stream ID**, bound page sizes, clearly distinguish Stream write time from event occurrence time, and inspect `XDEL`/`XTRIM`/TTL policies. Reading history with `XRANGE` does not replace waiting for new events, consumer group acknowledgements, or durable audit stores. Redis Cluster distributes by **Stream key**, not by automatically splitting a single Stream's entries across nodes; when sharding is necessary, design merged ordering and recovery separately.
