# Event Log Model and Stream ID Structure in Redis

## 1. Why Are Redis Streams Suitable for Event Logs?

In a multi-component system, an action such as "order created", "payment succeeded", or "device triggered an alert" often needs to be received by multiple services. We want to **record events in order**, read new events, and be able to **re-read** them when a client is interrupted.

**Redis Streams** provide an ordered data structure for storing event records (*entries*). A Stream can be viewed as an **append-oriented event log**: producers add entries with `XADD`, clients read with `XRANGE` or `XREAD`, and multiple consumers can coordinate using a consumer group. Entries are identified by monotonically increasing **Stream IDs**.

This is the foundation of the **Streams** chapter in the Redis learning module: after learning String, Hash, Set, Sorted Set, and TTL, we can choose Streams when a problem requires an ordered sequence of records that can be retained in Redis and resumed from a specific position. This lesson focuses on the **log model** and **Stream ID structure** before diving into consumer coordination mechanisms or operational optimization.

After completing this lesson, you will be able to:

1. Describe the relationship between a Stream key, entry IDs, and field–value pairs.
2. Explain why a Stream differs from a List and Pub/Sub.
3. Read and parse IDs in the `milliseconds-sequence` format, and understand the monotonic ordering rules within a Stream.
4. Distinguish auto-generated IDs (`*`), manually specified IDs, and the meanings of `0-0`, `$`, and `>` in **the proper command context**.
5. Read history by ID with `XRANGE` and continue reading by offset with `XREAD`.
6. Recognize the limitations of timestamps in Stream IDs, retention policies, and the risks of using Streams as an event queue.

> **Foundational principle:** A Redis Stream is a data structure that **retains history until deleted/trimmed or the key expires**; it does not automatically guarantee absolute durability, "exactly once" processing, or global ordering across different Streams.

## 2. Event Log Model: Producer, Stream, Consumer

Diagram illustrating an e-commerce service:

```text
  Checkout service                     Redis
  (producer)                       Stream key
       |                   prod:shop:orders:events
       |                                  |
       | XADD event=order_created        v
       +---------------------->  +---------------------------+
                                 | 1700000000000-0          |
  Payment service                | type=order_created       |
  Notification service           | orderId=o101             |
  Analytics service              +---------------------------+
       ^                         | 1700000000001-0          |
       | XRANGE / XREAD          | type=order_paid          |
       +------------------------ | orderId=o101             |
                                 +---------------------------+
                                 | ... subsequent entries   |
                                 +---------------------------+

                   In ascending Stream ID order
```

**Producers** write records into the Stream. **Consumers** can read history or wait for new records. Normal reads **do not automatically delete entries**, so another consumer can still read those same entries as long as they remain retained in Redis.

### 2.1. A Stream Is a Log with a Manageable Lifecycle, Not Strictly Immutable Data

When using `XADD` normally, each new record is **appended at the end**, with an ID greater than any previously issued record in the same Stream. However, Redis also provides `XDEL` to delete entries by ID and `XTRIM` to trim history.

Therefore, calling Streams an "append-only log" is a mental model **for the normal event write path**; it does not mean Redis never deletes or loses records. After trimming, a very slow consumer may no longer be able to read older entries.

### 2.2. A Stream Key Differs from an Entry

| Component | Example | Meaning |
| --- | --- | --- |
| Stream key | `prod:shop:orders:events` | Redis key name, with data type `stream` |
| Entry ID | `1700000000000-0` | Ordered identifier of an entry within a Stream |
| Field | `type`, `orderId` | Attribute name inside an entry |
| Value | `order_created`, `o101` | Attribute content |
| Entry | ID + list of field–value pairs | A complete event record at a position in the log |
| Read offset | ID of the most recently processed/read entry | Resumption point for reading history |

Do not confuse the Stream key name with an ID: **one key holds many entries**, each with its own ID. An ID is unique **within the scope of a single Stream**, not a system-wide business identifier.

## 3. Creating and Inspecting Your First Stream

On a Redis instance for practice, run:

```redis
DEL demo:stream:orders
XADD demo:stream:orders * type order_created orderId o101
XADD demo:stream:orders * type order_paid orderId o101 amountVnd 250000
XADD demo:stream:orders * type order_created orderId o102

TYPE demo:stream:orders
XLEN demo:stream:orders
XRANGE demo:stream:orders - +
```

Each `XADD` returns an ID, for example of the form `1795900000000-0`. **Do not hardcode expectations for a specific ID** when using `*`, because Redis decides the ID when processing the command. `TYPE` returns `stream`, and `XLEN` returns `3` if no other client modifies or trims the key. `XRANGE` returns the three records in ascending ID order.

### 3.1. Basic Syntax of XADD

```redis
XADD key id field value [field value ...]
```

Where:

- `key` is the Stream name; if it does not exist yet, Redis creates the Stream when adding a valid entry.
- `id` can be `*` so Redis auto-assigns an ID, or a manual ID that obeys the ordering rules.
- Each entry has one or more **field–value pairs**.
- Field values are stored as byte-string data; Redis **does not automatically validate JSON schemas or business numeric types**.
- An entry can carry multiple fields; for example `type`, `orderId`, `tenantId`, `occurredAt`, `schemaVersion`.

The `XADD` command is processed atomically as a single Redis command. However, calling `XADD` after saving an order in another database **does not automatically create a distributed transaction** between Redis and that database.

### 3.2. Field–Value Pairs Are the Event Payload

The following two entries are treated by Redis as two distinct records even though they share the same `orderId`:

```redis
XADD demo:stream:orders * type order_created orderId o103
XADD demo:stream:orders * type order_created orderId o103
```

Redis Streams **do not automatically deduplicate by payload**. Every successful `XADD` can create a new entry with a new ID. If the same network request is retried after a timeout when the application does not know whether the previous command succeeded, the business event may be recorded **twice**.

To handle retries safely, design a separate **business event ID** or idempotency key, combined with appropriate checks or transactions. A Stream ID does not replace an application-managed event ID.

## 4. Stream ID Structure: milliseconds-sequence

A standard ID is typically displayed in the format:

```text
1700000000000-0
|-----------| |
milliseconds sequence
```

Each ID consists of **two unsigned integer components**:

1. **Milliseconds time**: the numeric part to the left of `-`, usually representing a Unix timestamp in milliseconds.
2. **Sequence number**: the numeric part to the right, used to distinguish and order entries that share the same milliseconds part.

Redis stores and compares both ID components as integers, rather than simply comparing raw character strings. Both the time component and the sequence component are represented as 64-bit unsigned integers in Redis's ID structure. Therefore, a Java program should keep the ID as an intact string or a client-specific ID type; if parsing is required, avoid assuming every value fits inside a 32-bit `int`.

### 4.1. Examples with the Same Timestamp

```text
1700000000000-0
1700000000000-1
1700000000000-2
1700000000001-0
```

The ascending order is as shown above:

- For the same `1700000000000` milliseconds, the sequence part `0`, `1`, `2` determines the order.
- When the milliseconds part increases to `1700000000001`, the sequence can reset to `0`.
- Each ID must be greater than the previously issued ID in the **same Stream** for normal append operations.

Treat the ID as a **coordinate in the log**: starting from which ID a client can continue reading entries that appear after it. Do not treat an auto-generated ID as an order identifier, business code, or absolute proof of when an event actually occurred.

### 4.2. Demonstration Using Manual IDs on a Test Key

To observe a fixed order, create a brand-new key:

```redis
DEL demo:stream:manual-id
XADD demo:stream:manual-id 1000-0 type alpha
XADD demo:stream:manual-id 1000-1 type beta
XADD demo:stream:manual-id 1001-0 type gamma
XRANGE demo:stream:manual-id - +
```

The IDs in this example are simple numbers for ease of learning and **do not represent the current time**. The commands succeed because the IDs increase. Redis returns the exact IDs that were requested:

```text
1000-0   -> type=alpha
1000-1   -> type=beta
1001-0   -> type=gamma
```

Try adding an already used ID again:

```redis
XADD demo:stream:manual-id 1000-1 type duplicate
```

The command must **return an error** because the ID is not greater than the highest ID currently issued (`1001-0`). Redis does not reuse the same ID to replace an old entry.

### 4.3. An ID Is Not a Reliable Timestamp for All Purposes

With `XADD key * ...`, Redis typically derives the milliseconds part from the server clock while preserving the increasing-ID rule. However:

- The server clock can drift or be adjusted.
- Multiple events occurring in the same millisecond can receive different sequence numbers.
- A producer can manually specify a valid ID, making the milliseconds part **differ from when the event actually happened**.
- An event may be created at a source system before Redis receives and writes it.
- Ordering across **two different Streams** does not automatically form a global transaction order.

If the business needs to distinguish **event time** from **ingest time**, store an additional field such as `occurredAt` or `sourceTimestamp` supplied by the application, along with validation rules and timezone handling. Do not rely solely on the first 13 digits of the ID for financial reports, SLAs, or audits.

## 5. Auto-Generated IDs and the Monotonic Increase Rule

### 5.1. Using `*` When Adding Entries

The most common approach is to let Redis assign the ID:

```redis
XADD demo:stream:auto * type order_created orderId o201
XADD demo:stream:auto * type order_paid orderId o201
```

Upon receiving `*`, Redis determines a new ID that obeys the increasing-ID rule within the Stream. The application **should store the ID returned by the XADD command** if lookup or reconciliation is needed. Do not compute an ID yourself with `System.currentTimeMillis()` and assume it will match the ID assigned by Redis.

### 5.2. A Manual ID Must Be Greater Than the Last ID

For a Stream that already has entries up to `1001-0`, for example:

```redis
XADD demo:stream:manual-id 1001-1 type delta
XADD demo:stream:manual-id 1002-0 type epsilon
```

These two commands are valid as long as no other client inserts a larger ID beforehand. Conversely, `XADD key 1000-9 ...` is invalid on a Stream whose last ID is already greater, even though the sequence number 9 looks "large".

**The comparison rule is pairwise:** compare the milliseconds part first; only if they are equal do you compare the sequence part. Thus `1002-0` is greater than `1001-999999`.

### 5.3. ID `0-0` Has a Special Role

`0-0` is the **minimum** ID and is commonly used as the starting point of history. Redis does not allow adding an entry with ID `0-0` via `XADD`. It typically appears in read commands:

```redis
XREAD STREAMS demo:stream:manual-id 0-0
```

This command requests entries with IDs **greater than `0-0`**, meaning all retained entries in the example. Here `0-0` is a **cursor**, not a recorded entry.

### 5.4. Specifying the Milliseconds Part and Generating the Sequence

Starting in Redis **7.0**, `XADD` also supports the `milliseconds-*` form so Redis automatically chooses a valid sequence when the application provides the milliseconds part:

```redis
DEL demo:stream:partial-auto
XADD demo:stream:partial-auto 1000-* type first
XADD demo:stream:partial-auto 1000-* type second
XRANGE demo:stream:partial-auto - +
```

In a new Stream, with a non-zero milliseconds value, the illustrative output is typically `1000-0` and then `1000-1`. Do not use this feature to bypass the increasing-ID rule: if the proposed milliseconds part is smaller than the last ID's order, Redis cannot automatically generate a valid ID merely by changing the sequence.

If the system runs a Redis version older than 7.0, the `milliseconds-*` syntax is unavailable; use `*` or a full ID compatible with the deployed version.

### 5.5. Deleting Entries Does Not Allow Arbitrary ID Reuse

Even when an entry is removed by `XDEL` or `XTRIM`, the Stream still keeps metadata about ID generation progress. Deleting an entry does not mean you can subsequently call `XADD` with an old ID to "fill the gap" in history. Completely resetting a Stream key is a separate operational decision and can affect all cursors and consumer groups referencing that key.

## 6. Ordering: ID, Entry, and Business Time

A system has three timestamps that can differ:

```text
12:00:00.010  Order created in the application
12:00:00.070  Application sends XADD over the network
12:00:00.075  Redis processes XADD and assigns the Stream ID
```

Therefore:

- **Business time** may live in an `occurredAt` field.
- **Redis write time** may correlate with the milliseconds part of an auto-generated ID.
- **Stream order** is based on the **ID**, reflecting the order of entries in that key's log.

Within a single Stream, Redis maintains increasing IDs; however, when producers come from multiple machines, an event occurring earlier **does not guarantee** it is appended earlier. Network latency, retries, backpressure, and asynchronous pipelines can cause events to arrive at Redis out of business order.

### 6.1. Reading Multiple Streams Does Not Produce a Global Log

For example:

```text
Stream A: 1000-0, 1002-0
Stream B: 1001-0, 1003-0
```

Each Stream maintains its own order. You cannot simply merge two lists by ID and claim that is the **true order of all events across the entire system**, especially when Streams or producers use different clocks. If a single total order is required, the architecture must define an authoritative sequencer or synchronization mechanism.

### 6.2. Comparing IDs as Strings or Numbers?

Do not sort ID strings using raw string comparison:

```text
"9-0" and "10-0"
```

Numerically, `9-0 < 10-0`; lexicographical string comparison can give the opposite result because the character `'9'` comes after `'1'`. Redis processes IDs according to their numeric structure. If an application needs to compare IDs on the client side, use the library's Stream ID type or split the two components and perform a controlled numeric comparison.

## 7. Reading History with XRANGE and XREVRANGE

### 7.1. XRANGE in Ascending Order

```redis
XRANGE key start end [COUNT count]
```

Example with the manually created ID Stream:

```redis
XRANGE demo:stream:manual-id - +
XRANGE demo:stream:manual-id 1000-0 1001-0
XRANGE demo:stream:manual-id - + COUNT 2
```

In the `XRANGE` command:

- `-` means the lowest possible ID bound.
- `+` means the highest possible ID bound.
- `start` and `end` are **inclusive by default**.
- `COUNT` limits the number of entries returned in a single call.

The first command reads all **retained** entries; the second reads the range from `1000-0` to `1001-0`; the third fetches at most the first two entries in ascending order.

Because this operation returns each entry's payload, avoid calling `XRANGE key - +` frequently on large Streams just to count records. Use `XLEN` or queries with `COUNT` when you only need a count or a small window.

### 7.2. Exclusive Bounds for Non-Overlapping Pagination

On Redis versions supporting exclusive ID bounds, prepend `(` before an ID to **exclude** that ID:

```redis
XRANGE demo:stream:manual-id (1000-0 + COUNT 2
```

This command fetches at most two entries with IDs **greater than `1000-0`**. This is useful for pagination:

1. Fetch the first page with `XRANGE key - + COUNT n`.
2. Record the ID of the last entry on the page.
3. Fetch the next page with `XRANGE key (lastId + COUNT n`.

Without excluding `lastId`, the last entry of the previous page would reappear on the next page because `XRANGE` includes the lower bound by default.

### 7.3. XREVRANGE for Reading in Descending Order

```redis
XREVRANGE key end start [COUNT count]
```

Example:

```redis
XREVRANGE demo:stream:manual-id + - COUNT 2
```

This command returns at most two entries with the highest IDs first. `XREVRANGE` is suitable for viewing the "latest events" in a diagnostic tool, while `XRANGE` is convenient for replaying history from oldest to newest.

## 8. XREAD: Reading Forward by Offset in the Log Model

### 8.1. XREAD Returns Entries with IDs Greater Than the Cursor

```redis
XREAD [COUNT count] [BLOCK milliseconds] STREAMS key id
```

Suppose the Stream contains these entries:

```text
1000-0  alpha
1000-1  beta
1001-0  gamma
1001-1  delta
```

When calling:

```redis
XREAD COUNT 2 STREAMS demo:stream:manual-id 1000-0
```

Redis returns entries **with IDs greater than `1000-0`**, up to two entries. With the example data, the next two entries are `1000-1` and `1001-0`.

**Key difference:** `XRANGE key 1000-0 +` can include entry `1000-0`, whereas `XREAD STREAMS key 1000-0` returns **entries after that ID**. This cursor behavior makes `XREAD` convenient for consumers that continuously read in batches.

### 8.2. Saving lastId to Resume After a Restart

A simple consumer can operate as follows:

```text
lastId = "0-0"

loop:
    entries = XREAD COUNT 100 STREAMS eventStream lastId
    for entry in entries in ID order:
        process entry
        if processing succeeds:
            lastId = entry.id
            save checkpoint according to application policy
```

If the Stream still retains history, `0-0` starts from the oldest retained entry. After processing `1000-1`, save `lastId = "1000-1"`, and the next read fetches only greater IDs.

**Failure boundary:** if the consumer successfully processes an entry and crashes before saving the checkpoint, on restart it may process that entry again. If it saves the checkpoint too early (before processing succeeds), it may **skip** an unprocessed entry. Therefore, checkpointing and idempotency must be designed according to business requirements; `XREAD` itself does not provide acknowledgement or exactly-once guarantees.

### 8.3. BLOCK to Wait for New Events

`XREAD` is a non-blocking read when `BLOCK` is omitted. To wait up to 5 seconds for new entries:

```redis
XREAD BLOCK 5000 STREAMS demo:stream:orders $
```

When `$` is used with `XREAD`, Redis interprets it as the **current latest ID** so it waits only for entries added after the command starts. This is the choice for a consumer that only wants **future events** and does not need existing history.

`BLOCK 0` means **wait indefinitely** until data arrives or the connection is closed; when no entry arrives within `BLOCK 5000`, Redis can return nil.

**Critical pitfall:** do not reuse `$` on every polling iteration after receiving data. If a consumer fetches a batch of entries, spends time processing them, and sends `XREAD ... $` again, it can miss entries written during processing. After the first read, update the cursor with the **last received/processed ID** according to the appropriate policy.

### 8.4. `$` Does Not Mean the Same Thing as `0-0`

| Cursor value in `XREAD` | Meaning |
| --- | --- |
| `0-0` | Read from retained history, since valid entries have IDs greater than 0-0 |
| Specific ID, e.g. `1000-1` | Read entries with IDs **greater than** the known ID |
| `$` | Fetch only entries **newly appearing after** that read is issued |

When a service must not miss events, use durable checkpoints and forward-reading cursors rather than always reading from `$`.

## 9. Special ID Symbols and Command Context

The same symbol can mean different things across commands. Never apply a special value mechanically across every API.

| Symbol | Context | Meaning |
| --- | --- | --- |
| `*` | `XADD key * ...` | Redis auto-generates the entire ID |
| `milliseconds-*` | `XADD` on Redis 7.0+ | Redis auto-generates the sequence for the chosen milliseconds part |
| `0-0` | `XREAD STREAMS key 0-0` | Cursor at the start of history |
| `-` and `+` | `XRANGE`/`XREVRANGE` | Minimum/maximum ID bounds |
| `(some-id` | `XRANGE`/`XREVRANGE` supporting exclusive bounds | Excludes that bound ID |
| `$` | `XREAD` | Read only entries newly added after the command begins |
| `$` | `XGROUP CREATE` | Create the group starting at the current end of the Stream |
| `>` | `XREADGROUP ... STREAMS key >` | Receive entries never yet delivered to that consumer group |

The `>` symbol is **not** a normal `XREAD` cursor. It has a specific meaning in the consumer group model; do not replace `lastId` with `>` when using standalone `XREAD`.

## 10. Consumer Groups and Stream IDs: Foundational Connection

A major strength of Streams is that multiple workers can coordinate processing a Stream using a **consumer group**. The group manages the delivered position, the **Pending Entries List** (*PEL*), and consumer state.

Create a group on a new Stream in a test environment:

```redis
XGROUP CREATE demo:stream:group-example demo-group 0 MKSTREAM
XADD demo:stream:group-example * type order_created orderId o301
XADD demo:stream:group-example * type order_paid orderId o301
XREADGROUP GROUP demo-group worker-1 COUNT 10 STREAMS demo:stream:group-example >
```

Explanation:

- `XGROUP CREATE key group 0 MKSTREAM` creates the group and allows starting from existing history; `MKSTREAM` creates an empty Stream key if it does not exist yet.
- `XREADGROUP ... >` requests entries **not previously delivered to the group**.
- Entries delivered to a consumer remain in the **PEL** until acknowledged.
- `XACK key group id` marks an ID as finished within the group and **does not delete the entry from the Stream log**.

If you create a group with `$` on a Stream that already has data, the group starts at the current end and normally receives only **new** entries on `>` reads. Choosing `0` vs `$` when creating a group is an important decision about whether to process old backlog.

### 10.1. Log History and Consumer Progress Are Two Separate Things

```text
Stream log:
  id-A -- id-B -- id-C -- id-D -- id-E

Group "billing":
  id-A: ACK
  id-B: PENDING
  id-C: ACK

Group "analytics":
  id-A: ACK
  id-B: ACK
  id-C: PENDING

Entries can still exist in the Stream after ACK.
```

A single Stream can have multiple consumer groups with independent progress and PELs. One group acknowledging `id-B` does not cause another group to automatically treat `id-B` as processed.

When a consumer fails after receiving an entry but before `XACK`, the entry can be recovered/reclaimed via pending mechanisms and supporting commands such as `XPENDING`, `XCLAIM`, and `XAUTOCLAIM`. Because duplicate processing can occur during retries, designs should aim for **at-least-once with idempotency** rather than assuming exactly-once.

### 10.2. Retention Can Affect Pending Entries

If an entry is still in the PEL but has been deleted from the Stream by `XDEL` or `XTRIM`, group state and the payload stored in the log may no longer align. A consumer may encounter a pending entry whose payload is no longer available for reprocessing.

Therefore, choosing a deletion/trimming policy must account for the **slowest consumer**, retry windows, and reconciliation requirements—not just Stream memory usage. A consumer group does not turn a log whose payloads were deleted into fully recoverable data.

## 11. Retention: XTRIM, XDEL, and Bounding the Log

### 11.1. A Stream Can Grow Unbounded If Unmanaged

`XADD` does not automatically clean up history unless instructed. A producer writing thousands of events per second can cause a Stream to consume large amounts of RAM, increase persistence size, and create operational pressure.

You can cap the approximate length while writing:

```redis
XADD demo:stream:bounded MAXLEN ~ 1000 * type inventory_changed productId p104
```

Or actively trim the log:

```redis
XTRIM demo:stream:bounded MAXLEN ~ 1000
```

`MAXLEN ~ 1000` requests **approximate trimming** so Redis can optimize removing internal nodes/chunks, which means it does not guarantee the entry count is exactly 1000 after every command. When the business requires an exact limit, understand the corresponding exact option and accept the potentially higher execution cost.

Redis also supports trimming by **MINID** in supported versions, retaining entries whose IDs meet a threshold. However, if manual IDs differ from real time or clocks drift, `MINID` is not automatically equivalent to a "keep N days by event time" policy.

### 11.2. XDEL Deletes an Entry by ID

```redis
XDEL demo:stream:manual-id 1000-1
XRANGE demo:stream:manual-id - +
```

If `1000-1` exists, `XDEL` returns the number of deleted entries. The ID sequence may now have a **gap**:

```text
1000-0
1001-0
1001-1
1002-0
```

When entries are deleted, Redis does not renumber remaining IDs. A Stream can still exist as a Stream key even when it has zero entries left (unlike many collection structures such as List/Set that typically delete the key when empty). When you need to delete the **entire key along with its metadata**, that is the scope of `DEL key`, not an `XDEL` call.

### 11.3. Trimming Breaks History

If a client stores cursor `1000-0`, and the Stream is later trimmed of all entries from `1000-0` through `1200-0`, the client cannot use `XREAD` to recover those deleted payloads using just the old cursor. It will only read **existing** entries with IDs greater than the cursor.

Therefore:

- Define retention duration based on reprocessing, audit, and operational needs.
- Monitor consumer/group lag, PEL size, and write rate.
- Store data requiring long-term retention in an appropriate durable system rather than relying solely on Redis RAM.
- Control delete/trim operations in production using appropriate command permissions.

## 12. Comparing Streams with List and Pub/Sub

| Criterion | Redis Streams | Redis List | Redis Pub/Sub |
| --- | --- | --- | --- |
| Primary model | Log of entries with increasing IDs | Position-ordered list of elements | Live message broadcast channel |
| Does reading auto-delete data? | Normally **no** | `LPOP`/`RPOP` **does** remove elements | No history retained for re-reading |
| History replay | `XRANGE`/`XREAD` while entries remain | No equivalent log cursor | No replay for missed subscribers |
| Record identifier | **Stream ID** | No per-element ID | No default log ID |
| Work sharing among consumers | Consumer groups | Must self-design if ack/retry is needed | Connected subscribers receive via pub/sub |
| Retention | `XTRIM`, `XDEL`, key policies | `LTRIM`, pop operations, key TTL | No default log retention |
| Business processing guarantees | Requires ack, retry, idempotency, and persistence design | Requires additional mechanisms | Not a durable message storage mechanism |

Streams are suitable when you need **a log and cursors**, especially if consumers must resume after an interruption. List can be simpler for lightweight deque/FIFO queues. Pub/Sub is suitable for real-time notifications where subscribers can tolerate missing messages while offline.

Do not assume Streams are always optimal: they carry metadata, group management, retention, and operational overhead. Choose based on your goal: broadcasting notifications, job processing, history replay, throughput, and failure policies.

## 13. Java: Writing Events and Handling Stream IDs

In Java, treat a Stream ID as **a structured opaque value**, preserving the exact ID returned by Redis for subsequent reads or logging/metadata. With Jedis, some versions provide `StreamEntryID` and `xadd`/`xrange`/`xread` methods, though overload signatures may vary across versions.

Example demonstrating how to add an entry with **Jedis** in a practice environment:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.StreamEntryID;

public class RedisStreamProducerDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String streamKey = "demo:stream:java:orders";

            Map<String, String> event = new LinkedHashMap<>();
            event.put("type", "order_created");
            event.put("orderId", "o401");
            event.put("schemaVersion", "1");

            // Jedis: StreamEntryID.NEW_ENTRY corresponds to XADD key *
            StreamEntryID redisId =
                jedis.xadd(streamKey, StreamEntryID.NEW_ENTRY, event);

            System.out.println("Stream ID = " + redisId);
            System.out.println("Current stream length = " + jedis.xlen(streamKey));
        }
    }
}
```

This example assumes a Jedis version that has the `xadd(String, StreamEntryID, Map)` overload and the corresponding `StreamEntryID.NEW_ENTRY` constant; verify the exact API of your dependency before compiling. When connecting to production Redis, configure authentication, TLS, pooling, timeouts, and controlled retries; do not record a client-guessed ID instead of the returned ID.

### 13.1. Parsing and Comparing IDs by Numeric Structure

To illustrate the milliseconds and sequence components without depending on a specific Jedis version, you can write a standalone Java helper. Use `BigInteger` so you do not accidentally overflow `long` when parsing large unsigned integers:

```java
import java.math.BigInteger;
import java.time.Instant;

public final class StreamId {
    public final BigInteger milliseconds;
    public final BigInteger sequence;

    private StreamId(BigInteger milliseconds, BigInteger sequence) {
        this.milliseconds = milliseconds;
        this.sequence = sequence;
    }

    public static StreamId parse(String id) {
        if (id == null || !id.matches("[0-9]+-[0-9]+")) {
            throw new IllegalArgumentException("Expected milliseconds-sequence ID");
        }
        String[] parts = id.split("-", 2);
        BigInteger ms = new BigInteger(parts[0]);
        BigInteger seq = new BigInteger(parts[1]);
        BigInteger max = BigInteger.ONE.shiftLeft(64).subtract(BigInteger.ONE);
        if (ms.compareTo(max) > 0 || seq.compareTo(max) > 0) {
            throw new IllegalArgumentException("Stream ID component out of range");
        }
        return new StreamId(ms, seq);
    }

    public int compareTo(StreamId other) {
        int timeOrder = milliseconds.compareTo(other.milliseconds);
        if (timeOrder != 0) {
            return timeOrder;
        }
        return sequence.compareTo(other.sequence);
    }

    public String toString() {
        return milliseconds + "-" + sequence;
    }

    public static void main(String[] args) {
        StreamId a = StreamId.parse("1000-9");
        StreamId b = StreamId.parse("1001-0");
        System.out.println(a.compareTo(b) < 0); // true

        StreamId example = StreamId.parse("1700000000000-2");
        System.out.println(Instant.ofEpochMilli(
            example.milliseconds.longValueExact()
        )); // only illustrates the milliseconds timestamp within Instant/long range
    }
}
```

The helper above is for **demonstrating pairwise numeric comparison**, not replacing a Redis client's official parser. `Instant.ofEpochMilli` is only appropriate when the milliseconds component falls within Java's supported time range; for arbitrary application-specified IDs, converting to `Instant` is unnecessary. If you only need to store an offset, keeping the raw ID string from Redis is simple and safe.

### 13.2. Payload Design and Business Event ID

In a Java service, separate at least three concepts:

```text
streamKey = "prod:shop:orders:events"
streamId  = "1700000000000-2"      // ID assigned by Redis inside the Stream
eventId   = "evt-9f3a..."          // Business ID to prevent duplicate processing
orderId   = "o401"                 // Business entity identifier
```

`streamId` serves as the cursor in the log; `eventId` supports idempotency/reconciliation; `orderId` is the business entity. Do not merge these three concepts into one if you need distinct retry, replay, and audit mechanisms.

## 14. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Treating an ID as a single millisecond number | Drops the sequence, cannot represent multiple entries in the same ms | Store both `milliseconds-sequence` components |
| Comparing IDs as raw strings | Wrong order, e.g. `"9-0"` vs `"10-0"` | Use the client's ID type or compare both numeric parts |
| Treating the ID timestamp as absolute business time | Wrong reports due to retries, clock skew, and manual IDs | Store an independent `occurredAt` field |
| Trying to add an ID less than or equal to the latest ID | `XADD` returns an error | Let Redis auto-assign `*` or ensure IDs increase |
| Assuming `0-0` is a valid ID for adding an entry | `XADD` with this ID is rejected | Use `0-0` as a history cursor |
| Always using `$` on every `XREAD` call | Can miss entries produced between reads | Use `lastId` after the first read |
| Confusing `XRANGE` and `XREAD` bound inclusivity | Duplicate or skipped entries during pagination | `XRANGE` is usually inclusive; `XREAD` reads IDs greater than the cursor |
| Confusing consumer group `>` with an `XREAD` cursor | Incorrect syntax or semantics | `>` only has special semantics in `XREADGROUP` |
| Thinking `XACK` deletes the log entry | Misunderstanding retention | `XACK` removes from the PEL; `XDEL`/`XTRIM` delete history |
| Treating each `XADD` as a unique business event | Retries can create duplicate events | Use `eventId`/idempotency and deduplicate |
| Assuming `XREAD` guarantees exactly-once | Consumers can reprocess or skip due to faulty checkpoints | Design checkpoints, acks, and business transactions |
| Trimming the log too early | Slow consumers cannot re-read payloads | Set retention based on backlog, retries, and audit needs |
| Assuming Streams are always durable across restarts/failovers | Entries can be lost depending on persistence/replication config | Check AOF/RDB, fsync, replication, and failover |
| Using one Stream as a global order across all systems | No total order across multiple Streams | Design a sequencer or business coordinates when needed |

## 15. Redis CLI Practice Exercises

Use Redis in a learning environment. All examples operate only on keys with the prefix `demo:stream:lab:`—do not touch production logs.

### Exercise 1. Create a Stream with Auto-Generated IDs

```redis
DEL demo:stream:lab:auto
XADD demo:stream:lab:auto * type order_created orderId o101
XADD demo:stream:lab:auto * type order_paid orderId o101
XLEN demo:stream:lab:auto
XRANGE demo:stream:lab:auto - +
```

**Expected:** 2 entries; both have different IDs, with the second ID greater than the first. Do not check for exact hardcoded millisecond values.

### Exercise 2. Manual IDs with the Same Milliseconds

```redis
DEL demo:stream:lab:manual
XADD demo:stream:lab:manual 1000-0 type A
XADD demo:stream:lab:manual 1000-1 type B
XADD demo:stream:lab:manual 1001-0 type C
XRANGE demo:stream:lab:manual - +
```

**Expected:** the three IDs `1000-0`, `1000-1`, `1001-0` are preserved in ascending order. Why must the sequence increase when the milliseconds part stays the same?

### Exercise 3. Rejecting Non-Increasing IDs

On the key from Exercise 2:

```redis
XADD demo:stream:lab:manual 1000-9 type invalid
```

**Expected:** error because `1000-9` is less than the latest ID `1001-0` even though the sequence is 9. Describe how Redis compares IDs.

### Exercise 4. Inclusive Bounds and Pagination with XRANGE

```redis
XRANGE demo:stream:lab:manual 1000-0 1001-0
XRANGE demo:stream:lab:manual - + COUNT 2
XRANGE demo:stream:lab:manual (1000-1 + COUNT 2
```

**Expected:** the first command includes all three IDs from `1000-0` to `1001-0`; the second returns the first two IDs; the last returns only `1001-0` if no new entries have been added. Why does `(` prevent duplicate entries when paginating?

### Exercise 5. XREAD Using a Cursor

```redis
XREAD COUNT 2 STREAMS demo:stream:lab:manual 0-0
XREAD COUNT 2 STREAMS demo:stream:lab:manual 1000-0
XREAD COUNT 2 STREAMS demo:stream:lab:manual 1000-1
```

**Expected:** sequentially receive entries with IDs **greater than** the supplied cursor; never re-receive the exact cursor entry.

### Exercise 6. XREAD from Present Time

Open two Redis CLI terminals in the learning environment. In terminal A:

```redis
XREAD BLOCK 5000 STREAMS demo:stream:lab:auto $
```

During the wait window, in terminal B:

```redis
XADD demo:stream:lab:auto * type new_event orderId o102
```

**Expected:** if the event is added before the BLOCK timeout expires, terminal A receives the new entry. If the wait expires first, A receives nil; rerun with an **appropriate cursor** rather than defaulting to `$` in a consumer that must guarantee no missed events.

### Exercise 7. Deleting an Entry and Observing the ID Gap

```redis
XDEL demo:stream:lab:manual 1000-1
XRANGE demo:stream:lab:manual - +
XLEN demo:stream:lab:manual
```

**Expected:** ID `1000-1` is deleted, remaining IDs are not renumbered; `XLEN` decreases by 1 if that ID existed at deletion time.

### Exercise 8. Consumer Group and ACK

```redis
DEL demo:stream:lab:group
XGROUP CREATE demo:stream:lab:group lab-group 0 MKSTREAM
XADD demo:stream:lab:group * type task_created taskId t100
XREADGROUP GROUP lab-group worker-a COUNT 1 STREAMS demo:stream:lab:group >
XPENDING demo:stream:lab:group lab-group
```

Record the **actual ID** returned by the read step, then substitute it into the command:

```text
XACK demo:stream:lab:group lab-group <actual-entry-id>
```

**Expected:** before ACK, the delivered entry appears in the PEL; after ACK, pending decreases, while the log entry remains available for history reads as long as it has not been trimmed/deleted. Replace the placeholder `<actual-entry-id>` with the real ID—do not send the literal angle brackets to the CLI.

## 16. Design Scenario: Order Event Log

An e-commerce platform needs to emit events:

- `order_created`: a new order is created.
- `payment_authorized`: payment is authorized.
- `order_cancelled`: the order is cancelled.

Propose a domain-scoped Stream key:

```text
prod:shop:orders:events
```

For each entry, define a minimal schema:

| Field | Role | Example |
| --- | --- | --- |
| `eventId` | Unique business ID to support idempotency | `evt-4f91` |
| `type` | Event type | `order_created` |
| `orderId` | Related entity | `o401` |
| `occurredAt` | Event timestamp at the source | `2026-11-29T08:00:00+07:00` |
| `schemaVersion` | Payload version | `1` |
| `tenantId` | Tenant identifier if data partitioning is needed | `tenant-7` |

Example event write:

```redis
XADD prod:shop:orders:events * eventId evt-4f91 type order_created orderId o401 schemaVersion 1
```

To read history from the beginning (if history is still retained):

```redis
XREAD COUNT 100 STREAMS prod:shop:orders:events 0-0
```

To have a worker group distribute processing:

```redis
XGROUP CREATE prod:shop:orders:events order-workers 0
XREADGROUP GROUP order-workers worker-1 COUNT 10 STREAMS prod:shop:orders:events >
```

If the Stream already exists, `XGROUP CREATE` needs to be run **once** per group; running it again with the same group name can report `BUSYGROUP`. The group is created at offset `0` if backlog needs to be processed, or `$` if only events after group creation time are wanted.

### 16.1. Four Mandatory Architecture Questions

1. **Where is the source of truth?** Is Redis a short-term log or part of the primary storage system? If the orders database is updated separately, how do you prevent a state where the DB has an order but the Stream lacks the event, or vice versa? Consider a transactional outbox if events must stay synchronized with database transactions.
2. **Can consumers reprocess events?** When a worker fails or is reassigned pending entries, the same `eventId` may be processed multiple times. Design idempotent operations.
3. **How long is history kept?** Retention must exceed the retry window, slow-consumer lag, and incident investigation needs; if long-term auditing is needed, persist appropriately outside Redis.
4. **What ordering do events have?** Stream IDs provide append order on one key, but events for the same `orderId` may arrive from different services or threads. When valid state transitions are required, check version, business sequence, and update preconditions.

### 16.2. Do Not Confuse Log Order with Business Validity

Suppose the application receives `order_cancelled` before `payment_authorized` due to differing latencies in source systems. Redis still appends entries in the order received. Consumers must not assume a later-arriving event **always** means business state should advance to a valid state. A *state machine* and rules for handling late or duplicate events are required.

## 17. Checklist Before Using Redis Streams

1. **Distinguish key and entry:** one Stream key holds many entries, each with an ID and field–value payload.
2. **Preserve the Stream ID:** store the `milliseconds-sequence` ID returned by Redis; do not guess it.
3. **Read order properly:** IDs are compared by their two numeric parts within **one Stream**, not by character string or simple timestamp.
4. **Pick the right cursor for the goal:** `0-0` for history, last-read ID to resume, `$` only when waiting for new events from now on.
5. **Distinguish XRANGE/XREAD:** `XRANGE` includes bounds by default; `XREAD` returns IDs greater than the cursor.
6. **Do not mix up symbols:** `*` auto-assigns an ID in `XADD`; `>` is a `XREADGROUP` symbol, not `XREAD`.
7. **Separate event time and log time:** record a business timestamp field when needed; do not use the ID as absolute proof of source clock time.
8. **Do not assume events are unique:** retries can append duplicate payloads; use `eventId`/idempotency.
9. **Manage retention:** use `XTRIM`/`XDEL` by policy while checking consumer lag, pending entries, and replay needs.
10. **Choose processing guarantees:** `XREAD` has no ACK; consumer groups provide PEL/`XACK` but still require retries and idempotency.
11. **Review persistence/failover:** RDB/AOF, replication, and eviction determine log retention across failures; do not assume absolute durability.
12. **Bound data and permissions:** use clear namespaces, control payload size, protect `XADD`/`XDEL`/`XTRIM` permissions, and avoid putting sensitive data into unguarded logs.
13. **Monitor operations:** track `XLEN`, age of oldest entry, producer/consumer rates, PEL, and query latency.
14. **Verify ID units in Java integration:** do not treat milliseconds in the ID as seconds; if comparing, use a numeric structure or the client's ID type.

**Conclusion:** Redis Streams provide an **ID-ordered event log** supporting append writes, history reads, and cursor-based resumption. A Stream ID consists of **milliseconds** and **sequence**, increasing within each Stream, without replacing business timestamps or deduplication IDs. Understanding IDs, read semantics, and the limits of retention and ACK is the foundation for building Redis event pipelines and recoverable Java consumers.
