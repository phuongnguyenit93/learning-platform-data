# XREAD and Blocking Reads from One or Multiple Streams

## 1. What Problem Does XREAD Solve?

Redis Streams is a data structure storing **a sequence of entries ordered by ID**. Each record consists of an ID and field–value pairs; producers write with `XADD`, while clients can read using `XRANGE`, `XREVRANGE`, `XREAD`, or consumer group commands. In Java systems, Streams are commonly used for business events, state synchronization, change notifications, and certain types of queues.

Suppose a sales service emits events when an order is created:

~~~redis
XADD orders:events * type created orderId 1001
XADD orders:events * type paid orderId 1001
~~~

A monitoring service wants to:

- Read events **after a processed ID** without reloading the entire Stream.
- When no new events exist, **wait** for Redis to notify it instead of polling continuously.
- Monitor **multiple Streams** over a single read connection.
- Resume from the exact read position after a temporary disconnect.

`XREAD` handles cursor-based reading and can wait for new data using the `BLOCK` option. However, **XREAD does not provide acknowledgements (ack), a pending list, or work distribution across consumers**. If you need worker groups sharing work and recovering un-acked messages, evaluate `XREADGROUP`, `XACK`, `XPENDING`, and `XAUTOCLAIM`.

In the Redis module, this lesson belongs to the **Streams** chapter. The goal is to deeply understand the `XREAD` command—especially blocking reads from one or more Streams—and connect it with topics like TTL, persistence, replication, Redis Cluster, Java clients, and performance diagnostics.

### Learning Outcomes

After this lesson, learners will be able to:

1. Write valid `XREAD` syntax with `COUNT`, `BLOCK`, `STREAMS`, and ID lists.
2. Distinguish `0-0`, the last received ID, and the `$` symbol.
3. Design a blocking read loop and maintain **separate cursors for each Stream**.
4. Handle timeouts, network drops, restarts, and records trimmed before being read.
5. Explain the differences between non-grouped `XREAD` and `XREADGROUP`.
6. Implement examples using `redis-cli` and Java Lettuce with appropriate operational safeguards.

## 2. Understanding Stream Structure and Record IDs

Producers append data with:

~~~text
XADD key * field value [field value ...]
~~~

Example in Redis CLI:

~~~redis
XADD lab:orders * type created orderId 1001 source web
XADD lab:orders * type paid orderId 1001 source payment
XLEN lab:orders
# (integer) 2
~~~

Redis returns an ID for each record. When letting Redis auto-generate IDs with `*`, IDs typically have the form:

~~~text
<millisecondsTime>-<sequence>

Illustrative examples:
1795900000123-0
1795900000123-1
1795900000140-0
~~~

The first part represents the millisecond timestamp value used by Redis when issuing the ID; the second distinguishes multiple records within the same timestamp or maintains monotonic ordering. Do not treat IDs as absolute clock proof across **Streams on different servers**. Applications must also never assume IDs are contiguous integers incrementing by 1.

Inspecting contents:

~~~redis
XRANGE lab:orders - +
~~~

The command returns stored records in ID order, each with its ID and field–value pairs. Throughout this lesson, whenever `id-1` or `id-2` is written, it is an **illustrative placeholder** for an actual ID returned by Redis—not a literal string to type into commands.

### Distinguishing Stream, Entry, and Cursor

| Concept | Meaning |
|---|---|
| Stream key | Key name, e.g., `lab:orders` |
| Entry | Record carrying an ID and a list of field–value pairs |
| Entry ID | Position marker and ordering key within **one** Stream |
| Reader cursor | Last ID the reader decides to use as its starting point for the next read |
| `XADD` | Appends a record |
| `XREAD` | Returns records with IDs **greater than** the supplied cursor |
| `BLOCK` | Lets the reader wait when no matching entries exist yet |

**Key point:** the ID passed to `XREAD` is an **exclusive** marker; Redis returns entries with IDs **greater than** it, never repeating the entry matching that exact ID.

## 3. Full Syntax of XREAD

~~~text
XREAD [COUNT count] [BLOCK milliseconds]
      STREAMS key [key ...] id [id ...]
~~~

Single-Stream example:

~~~redis
XREAD COUNT 10 STREAMS lab:orders 0-0
~~~

Two-Stream example:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:orders lab:payments 0-0 0-0
~~~

Components:

- `COUNT count`: limits the number of entries returned **per Stream** in a single read. It does not guarantee `count` entries if fewer are available.
- `BLOCK milliseconds`: waits until new entries arrive; `0` means wait indefinitely on the Redis side.
- `STREAMS`: separates options from the **list of Stream names and list of IDs**.
- `key [key ...]`: one or more Streams to watch.
- `id [id ...]`: **each key corresponds to exactly one ID** in the exact same listed order.

When passing two keys, the argument order is:

~~~text
STREAMS       key-A      key-B      id-for-A   id-for-B
              \___________/        \_________________/
                 KEY LIST                ID LIST
~~~

**Never write** `STREAMS key-A id-A key-B id-B`. That syntax causes Redis to misinterpret which arguments are Stream names and which are IDs.

### Version Requirements

`XREAD` and Redis Streams were introduced in **Redis 5.0**. Java libraries or managed services may restrict syntax or features by version. Your actual Redis server's documentation remains the final source of truth during deployment.

## 4. Non-Blocking XREAD: Reading Existing Entries

First, create some small test data:

~~~redis
XADD lab:read:basic * event created orderId 1
XADD lab:read:basic * event paid orderId 1
~~~

Read all entries from the beginning:

~~~redis
XREAD STREAMS lab:read:basic 0-0
~~~

The output has a structured form:

~~~text
1) "lab:read:basic"
   1) First ID
      event -> created
      orderId -> 1
   2) Second ID
      event -> paid
      orderId -> 1
~~~

This is a logical description; how `redis-cli` renders it depends on RESP mode and tool version.

If you read with the cursor set to the **ID of the first entry**, Redis returns only entries with greater IDs:

~~~redis
XREAD STREAMS lab:read:basic <ID-of-first-entry>
~~~

In the command above, the placeholder must be replaced with the real ID obtained from `XADD` or `XRANGE`.

When no matching new entry exists, `XREAD` **without `BLOCK`** returns an empty/nil result immediately:

~~~redis
XREAD STREAMS lab:read:basic <ID-of-last-entry>
# (nil) if no entry has a greater ID
~~~

Non-blocking reads suit quick checks, scheduled jobs, or application loops managing their own polling. Sending commands nonstop in a tight loop with no pause when no events exist creates unnecessary traffic.

## 5. `0-0`, Last ID, and `$` Are Not the Same

Three common ways to choose a starting point:

| Starting Point | Meaning When Reading with XREAD | Use Case |
|---|---|---|
| `0-0` | Read entries with IDs greater than `0-0`, usually all retained history | Re-reading / backfilling from the start of the Stream |
| Last received ID | Continue reading **after that ID** | Continuous tailing, resuming after the previous batch |
| `$` | Use the latest ID **currently present when Redis handles the request** so it waits only for entries arriving afterward | Start listening for **new events**, intentionally skipping history |

### 5.1. Reading History from the Beginning with `0-0`

~~~redis
XREAD COUNT 100 STREAMS lab:read:basic 0-0
~~~

Suitable when you want to scan retained history. If there are more results than `COUNT`, take the last ID from the result and loop to read further.

### 5.2. Resuming with the Last Processed ID

~~~text
Call 1: XREAD COUNT 2 STREAMS stream 0-0
        returns IDs A, B

Call 2: XREAD COUNT 2 STREAMS stream B
        returns entries with ID > B
~~~

**Never manually increment** an ID like an ordinary integer. Redis IDs have two parts and can jump in time; pass the **exact ID received**.

### 5.3. Using `$` When Only Listening for Future Events

~~~redis
XREAD BLOCK 5000 STREAMS lab:read:basic $
~~~

If the Stream already has many entries, `$` **skips them** and waits for entries arriving after the current point.

**Very common mistake:** putting `$` on **every loop iteration**:

~~~text
while running:
    XREAD BLOCK 5000 STREAMS stream $
~~~

If a producer adds entries between two calls, the next call with `$` grabs a new cutoff and **skips** those entries. The right approach is to use `$` **once at startup if intentionally skipping history**, then save the ID of the newest entry received and use that ID for subsequent reads.

### The `$` Symbol and Consumer Groups

In `XREAD`, `$` means "after the newest entry currently present". The `>` symbol often seen in `XREADGROUP` has a specific consumer-group meaning; **do not replace `$` with `>` in ordinary `XREAD`**.

## 6. BLOCK: Waiting for Data Instead of Continuous Polling

Without `BLOCK`, `XREAD` does not wait when no data is available. Adding:

~~~redis
XREAD BLOCK 5000 STREAMS lab:notify $
~~~

allows Redis to hold the command waiting **up to 5,000 milliseconds** if no new entries exist yet; as soon as matching data arrives, it returns the result. If the timeout expires without new entries, the result is nil/empty.

### Two-Terminal Experiment

**Terminal A — reader:**

~~~redis
XREAD BLOCK 5000 STREAMS lab:notify $
~~~

**Terminal B — producer, run while A is waiting:**

~~~redis
XADD lab:notify * event ping source terminal-b
~~~

Terminal A wakes up and receives the new entry along with the Redis-assigned ID. For a consistent test, ensure Terminal A starts waiting before the producer sends.

If no producer writes within 5 seconds, Terminal A returns nil. The application can then check its shutdown flag and call `XREAD` again.

### BLOCK 0

~~~redis
XREAD BLOCK 0 STREAMS lab:notify $
~~~

`BLOCK 0` means **wait indefinitely on the server side**, until data arrives or the connection/command is interrupted by another factor. It does not guarantee the connection stays alive forever; networks, proxies, load balancers, Redis failovers, or shutdowns can still close the connection.

In Java applications, a **finite `BLOCK`** (e.g., a few seconds) usually makes thread lifecycle and shutdown easier to manage. If using `BLOCK 0`, you must have a way to cancel/close the connection and configure appropriate client timeouts, avoiding mistaking an idle timeout or command timeout for an empty read.

### BLOCK Does Not Always Make the Command Wait

If entries already exist with IDs greater than the supplied cursor, Redis **returns immediately** with the available data, even when `BLOCK 5000` is specified.

~~~text
XREAD BLOCK 5000 STREAMS stream 0-0
~~~

If the Stream already holds data, this command can return almost instantaneously **without waiting 5 seconds**. `BLOCK` only takes effect when no matching entries currently exist.

## 7. COUNT and Batch Size per Return

~~~redis
XREAD COUNT 2 STREAMS lab:read:basic 0-0
~~~

`COUNT 2` caps how many entries are returned for the Stream in that read. If a Stream has 10,000 entries, the application can scan them in batches:

~~~text
cursor = "0-0"
repeat:
    batch = XREAD COUNT 100 STREAMS key cursor
    if batch is empty:
        stop
    process each entry in order
    cursor = last ID of batch
~~~

This is the model for scanning **currently retained history**. If data is continuously appended, there may not be a natural "final" end point; the application needs to define its backfill target and when to switch to live tailing.

### COUNT Does Not Guarantee Exactly That Many Entries

- If only one new entry exists, Redis may return just one.
- If a reader is blocking and a producer writes one entry, Redis can wake up with that one entry rather than waiting for `COUNT` entries.
- With multiple Streams, each Stream can return a different number of entries.
- `COUNT` does not cap absolute **byte** size; a single entry with huge fields/values can still produce a large response.

To prevent overload, besides `COUNT`, limit **payload size** at the producer, timeouts, concurrency, internal queues, and Java client memory.

## 8. Reading from Two or More Streams in One XREAD Command

An application can watch multiple sources:

~~~redis
XADD lab:multi:orders * event order-created id 101
XADD lab:multi:payments * event payment-authorized id 101
~~~

Read all currently available data:

~~~redis
XREAD COUNT 10 STREAMS lab:multi:orders lab:multi:payments 0-0 0-0
~~~

Logical structure:

~~~text
lab:multi:orders:
  - <ID-order-1> event=order-created id=101

lab:multi:payments:
  - <ID-payment-1> event=payment-authorized id=101
~~~

Redis returns **result groups per Stream**, without guaranteeing a merged global chronological list. If causal ordering between order and payment events is required, store an additional correlation ID, state version, or business sequence.

### Blocking Read Across Multiple Streams

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:multi:orders lab:multi:payments $ $
~~~

In this example:

1. The first `$` belongs to `lab:multi:orders`.
2. The second `$` belongs to `lab:multi:payments`.
3. Redis can wake up when **any one of the Streams** gets new data.
4. The returned batch may contain **only the Stream that produced an event**, not necessarily both.

If one Stream is empty, do not treat its absence from the reply as an error. If the block timeout expires with no matching data from any Stream, the command returns nil.

### Key List and ID List Must Have the Same Length

Correct:

~~~redis
XREAD BLOCK 5000 STREAMS stream:A stream:B idA idB
~~~

Where `idA` and `idB` are placeholders.

Structurally wrong:

~~~text
XREAD BLOCK 5000 STREAMS stream:A idA stream:B idB
~~~

Redis does not automatically interpret this as two consecutive key–ID pairs. Structure your code to assemble the arguments from two aligned lists.

## 9. Each Stream Needs Its Own Cursor

With two Streams, do not use **one shared highest ID** as the cursor for both. For example:

~~~text
Stream orders:
  1000-0, 1001-0, 1002-0

Stream payments:
  900-0, 901-0, 902-0
~~~

If a reader uses a global cursor `1002-0` to read `payments`, it could skip entries `900-0` through `902-0` without ever processing them.

You must store:

~~~text
lastIds["orders"]   = "1002-0"
lastIds["payments"] = "901-0"
~~~

Next read:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:multi:orders lab:multi:payments 1002-0 901-0
~~~

The IDs in this section are **illustrative** numbers demonstrating the cursor rule; they do not necessarily match the IDs in the lab Streams.

### Conceptual Loop with Multiple Sources

~~~text
streams = [orders, payments]
lastId = {orders: "0-0", payments: "0-0"}

while running:
    reply = XREAD COUNT 100 BLOCK 5000
                  STREAMS orders payments
                  lastId[orders] lastId[payments]

    if reply is timeout:
        continue

    for each returned stream:
        for each entry in ascending stream ID:
            process(entry)
            lastId[stream] = entry.id
~~~

**Important:** update the cursor only for a Stream that **actually returned data and was processed per policy**. When a Stream does not appear in the result, keep its cursor unchanged.

If the application must remember its position across restarts, persist cursors in a durable store (database, managed file, or a dedicated Redis key with suitable persistence). A Java map in RAM only supports continuous reads within a living process.

## 10. Execution Flow When a Producer Wakes a Blocked Reader

~~~mermaid
sequenceDiagram
    participant C as Java reader
    participant R as Redis
    participant P as Producer
    C->>R: XREAD BLOCK 5000 STREAMS orders lastId
    Note over R,C: No entry > lastId yet, reader is waiting
    P->>R: XADD orders * type created orderId 102
    R-->>P: new-entry-id
    R-->>C: orders + new entry
    C->>C: Process and update cursor
    C->>R: XREAD BLOCK 5000 STREAMS orders new-entry-id
~~~

A producer writing to a Stream with many waiting readers may cause Redis to service **many blocked connections**. In some situations, `XADD` cost can grow with the number of clients to wake and serve. Avoid opening tens of thousands of indefinite `XREAD BLOCK` connections all listening to the same Stream without measuring the impact.

### BLOCK Is Not a Push Subscription

At the protocol level, Redis **holds the response of a single `XREAD` command** until the condition is met or it times out. It is a blocking request/response command, **not** a Pub/Sub channel where the server pushes events indefinitely over one subscription.

Once a batch is returned, that `XREAD` command has finished. The client must **issue the next `XREAD`** with the updated cursor to keep listening.

## 11. XREAD Is Fan-Out: Multiple Readers Can Read the Same Entry

If two clients call:

~~~text
Reader A: XREAD BLOCK 5000 STREAMS orders 0-0
Reader B: XREAD BLOCK 5000 STREAMS orders 0-0
~~~

both can read **the exact same entries**. `XREAD` does not assign each entry exclusively to a single reader.

This fits independent services that all need to observe the same events:

~~~text
orders stream
    |
    +--> analytics reader
    +--> notification reader
    +--> audit reader
~~~

Each service keeps its own cursor and processes according to its purpose. If two instances execute **the same business action that must not run twice**, `XREAD` fan-out can cause duplicate processing. In that case, distribute work using a consumer group or another coordination mechanism.

### No Ack or Pending in Plain XREAD

Returned entries are not removed from the Stream. Redis **does not know** whether the application processed them successfully or merely received bytes over the socket. Plain `XREAD` does not create a Pending Entries List (PEL) for the reader. Consequently:

- There is no `XACK` for entries received via plain `XREAD`.
- There is no automatic server-side record saying "reader A received this but has not processed it".
- Redis does not automatically reassign unprocessed entries to another instance if reader A crashes.

The application must proactively design cursors and duplicate-handling policies, or switch to **consumer groups** when appropriate.

## 12. XREAD vs. XREADGROUP: Choosing by Goal

| Criterion | XREAD | XREADGROUP |
|---|---|---|
| Read unit | Stream + client-maintained cursor | Stream + consumer group + consumer |
| Can multiple clients receive the same entry? | Yes, if cursors overlap | Within one group, new entries are distributed across consumers per group mechanics |
| Pending state tracking | No | Yes (PEL) |
| Completion ack via XACK | Not applicable | Yes |
| Recovering pending entries | Self-managed via cursors | Uses pending reads/claiming such as `XAUTOCLAIM` |
| Fan-out to independent services | Natural with each reader keeping its own cursor | Can create **separate groups per service** |
| Sharing work among workers in one pool | Does not do this automatically | Better suited |
| Simplicity for reading a stream by ID | Very suitable | Requires managing groups and consumers |

Worker group flow example (conceptual illustration):

~~~redis
XGROUP CREATE lab:orders workers 0 MKSTREAM
XREADGROUP GROUP workers worker-1 COUNT 10 BLOCK 5000 STREAMS lab:orders >
~~~

After finishing an entry in the group, the consumer can call `XACK lab:orders workers <entry-id>`. Unlike plain `XREAD`, the `>` symbol in `XREADGROUP` means entries **never previously delivered to the group** under group semantics.

`XREADGROUP` does not automatically guarantee end-to-end exactly-once business effects. A consumer can finish processing and crash before `XACK`, causing redelivery and duplicate execution; idempotency is still required.

## 13. Blocking Reads Do Not Guarantee Data Preservation

A reader using `BLOCK` can still lose data in the following situations:

1. The reader uses `$` on every iteration, missing entries written between calls.
2. The reader stores its cursor only in RAM, restarts, and uses `$`, skipping history from its offline window.
3. Producers or retention jobs trim entries before the reader fetches them.
4. The Stream is deleted with `DEL`, expires via TTL, or is evicted under Redis memory policy.
5. Newly written data was not persisted/replicated enough for requirements and is lost after a crash/failover.
6. Application logic updates the cursor **before finishing processing** and then crashes.

`BLOCK` only lets you **wait for new events** without continuous polling. It does not provide durability, processing acknowledgements, or retention policies.

## 14. Persisting Cursors Across Restarts: At-Most-Once vs. At-Least-Once Trade-Off

Suppose a reader receives entry ID `E` and needs to call an external service.

### Saving the Cursor Before Processing

~~~text
read E
save lastId = E
call external API
~~~

If the process crashes after saving the cursor but before the API call succeeds, the next run starts after `E` and **skips `E`**. This creates a risk of **lost processing**.

### Saving the Cursor After Processing

~~~text
read E
call external API successfully
save lastId = E
~~~

If the process crashes after the API succeeds but before saving the cursor, the next run re-reads `E` and **may call the API a second time**. This creates a risk of **duplicate processing**.

Practical approach for an at-least-once goal:

- Save the checkpoint **after processing**.
- Use an **idempotency key** derived from the event ID or business ID so repeated execution causes no harm.
- When side effects touch a database, try to commit business results and checkpoint/idempotency records in **one transaction in the authoritative system**.
- Provide retry paths and dead-letter/error handling for unprocessable entries.
- Define any ordering invariants that must hold **within each Stream**.

No single `XREAD` operation commits atomically with a SQL transaction or an HTTP call to an external system.

### Should the Application Cursor Represent "Received" or "Processed"?

In this lesson, if the goal is not to drop work, the durable cursor should represent the **last ID successfully processed**. For a best-effort dashboard, you might use the last received ID and accept losing events on failure. Document the contract explicitly instead of overloading the same `lastId` variable with two meanings.

## 15. Trimming and Retention: Entries Can Vanish Before a Reader Reads Them

Redis Streams should not grow unbounded without a capacity policy. Producers can write while capping approximate entry count:

~~~redis
XADD lab:retention MAXLEN ~ 1000 * event created id 1001
~~~

Or administrators can run `XTRIM`:

~~~redis
XTRIM lab:retention MAXLEN ~ 1000
~~~

`~` specifies **approximate** trimming, typically more efficient than exact trimming; actual retained entries may exceed the requested threshold. ID/time-based retention options on supported Redis versions can also help when the data model calls for them.

### Impact on XREAD

Suppose a reader checkpointed at ID `1000-0`, but when it reconnects, remaining entries start at `1100-0` because older entries were trimmed. The command:

~~~redis
XREAD STREAMS lab:retention 1000-0
~~~

returns only **currently existing** entries with IDs greater than the cursor; Redis **does not automatically report all missing entries**, nor does it recover trimmed entries.

To detect a data gap, additional metadata is needed: contiguous business IDs/sequences, source offsets, emitted counts, retention watermarks, or database reconciliation. Redis Stream IDs are not contiguous integers, so comparing two distant IDs cannot prove exactly how many entries were lost.

### Defining a Data Retention SLA

If a reader can be offline for 24 hours, set retention long enough for peak traffic over at least that duration **plus a safety margin**. If trimming only by `MAXLEN`, traffic spikes can cause data to be evicted earlier in wall-clock time than expected.

Do not use whole-key Stream TTL to replace per-entry retention:

~~~redis
EXPIRE lab:retention 86400
~~~

This expires **the entire Stream key** after 24 hours, rather than expiring each entry 24 hours after it was written. If a producer keeps appending to a Stream with a TTL without managing the deadline, the entire Stream can vanish when the deadline hits.

## 16. XREAD from Multiple Streams Is Not a Global Order

Suppose two systems emit events:

~~~text
orders:
  order-created, order-cancelled

payments:
  payment-authorized, payment-refunded
~~~

In an `XREAD STREAMS orders payments ...` reply, Redis groups entries **by Stream**. Applications must not treat the order of Stream groups in the response as a global transaction timeline.

Why?

- Each Stream manages **its own** ID sequence.
- Two producers may have different clocks, nodes, and latencies.
- One business transaction might write to Stream A then B, while B is observed first by another consumer.
- Merging multiple sources by the ID's timestamp component does not guarantee business causal order.

If ordered processing for **a single order** is needed, use one shared Stream carrying events for that `orderId`, a business version/counter, or state transitions guarded by CAS/transactions. If true total ordering is required, build a shared sequencer or authoritative source; never assume `XREAD` across multiple Streams gives it for free.

## 17. Redis Cluster: Multiple Streams Must Respect Hash-Slot Constraints

`XREAD` on **one key** in Redis Cluster routes to the node owning that key's hash slot. With **multiple keys in one command**, Redis Cluster requires keys to belong to the **same hash slot**; otherwise you may receive:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

Example key names not guaranteed to share a slot:

~~~text
orders:tenant-42:events
payments:tenant-42:events
~~~

If the business frequently reads them **in the same XREAD**, you can use a hash tag:

~~~text
orders:{tenant-42}:events
payments:{tenant-42}:events
~~~

The substring in braces `{tenant-42}` is the hash tag; keys sharing the same tag hash to the **same slot**, keeping multi-key `XREAD` compatible with this restriction.

### Trade-Offs of Co-Locating Multiple Streams

- Streams sharing a hash tag land on the same shard, potentially creating a **hot slot** under very high traffic.
- Data for different tenants should consider load distribution; do not put every tenant under one shared tag.
- Reading multiple Streams across multiple shards in **a single XREAD command** is not supported; you may need multiple readers/connections and coordinate results in Java.
- Even when a command does not cross slots, that does not give the application global transactions across Streams on different nodes.

With Redis Sentinel or standalone Redis, there is no hash-slot restriction like Redis Cluster, though you still must account for primary/replica roles and reconnect behavior after failover.

## 18. Blocked Connections, Timeouts, and Java Client Pools

An `XREAD BLOCK 5000` command can hold a connection waiting for up to 5 seconds. If other Redis commands share that same connection, how the client manages connections and multiplexing determines whether those commands are impacted.

**Recommended design:** use a **dedicated connection for blocking reads** or a bounded pool of reader connections, separate from the pool serving hot `GET`/`SET` operations. Especially with synchronous APIs, the thread calling `xread` blocks waiting for results and must not be used to serve an immediate-response HTTP request.

### Controlling Connection Counts

For example, 10,000 concurrent HTTP requests each opening an `XREAD BLOCK 0` can force Redis to hold massive numbers of clients and buffers, incur wake-up overhead on writers, hit connection limits, or trigger idle timeouts. Instead of one blocking Redis connection per HTTP request:

~~~text
Redis Stream
      |
  N bounded readers
      |
 application event bus / cache
      |
  many HTTP/WebSocket clients
~~~

The actual design depends on real-time requirements and broadcast scope; do not treat one blocking connection per user as a default choice.

### Coordinating Timeouts

| Parameter | Effect | Notes |
|---|---|---|
| Redis `BLOCK 5000` | Waits up to 5 seconds when no data is available | Nil is a **normal** timeout |
| Client command timeout | How long the client waits for a reply | Must exceed or accommodate `BLOCK` plus network latency |
| Proxy socket/idle timeout | Can close quiet connections | `BLOCK 0` risks idle disconnects |
| Application shutdown | Must stop the loop and close connections | Finite `BLOCK` eases clean shutdown |
| Retry backoff | Throttles error loops after disconnect | Do not tight-loop retry immediately when Redis is down |

If the client throws a socket timeout exception while Redis is waiting, that is **different** from a nil reply when `BLOCK` expires. Retry logic must distinguish "no events" from "no connection".

## 19. Java Lettuce: Blocking Read on One Stream

Lettuce is a common Java Redis client. Below is a **learning example** against a local standalone Redis; the program uses a reader connection and a separate producer connection to add an entry. The lab Redis setup requires no authentication.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.StreamOffset;
import io.lettuce.core.XAddArgs;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public class RedisBlockingXReadDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> producer = client.connect();
             StatefulRedisConnection<String, String> reader = client.connect()) {

            RedisCommands<String, String> write = producer.sync();
            RedisCommands<String, String> read = reader.sync();
            String stream = "lab:java:orders:events";

            // Lab: write first so history can be read from 0-0.
            write.xadd(stream, Map.of("type", "created", "orderId", "1001"));

            String lastId = "0-0";
            XReadArgs args = XReadArgs.Builder.count(10).block(Duration.ofSeconds(5));

            List<StreamMessage<String, String>> messages =
                read.xread(args, StreamOffset.from(stream, lastId));

            if (messages != null) {
                for (StreamMessage<String, String> message : messages) {
                    System.out.println(message.getId() + " " + message.getBody());
                    // Real applications only checkpoint after processing succeeds.
                    lastId = message.getId();
                }
            }

            System.out.println("Next cursor: " + lastId);
        } finally {
            client.shutdown();
        }
    }
}
~~~

This shows typical Lettuce API structure. Exact method names/overloads must be verified against **your dependency version**; if producer and reader need to run truly concurrently, place them in separate threads or services. The example above writes first and reads from `0-0`, so it normally returns immediately despite `BLOCK`. To observe the reader **actually waiting**, use the current last ID and run the producer in a second process or terminal.

### Do Not Update the Cursor Just Because a Batch Arrived

If `process(message)` can fail, the loop should follow this structure:

~~~text
for message in batch:
    process(message)           # may cause side effects
    saveCheckpoint(message.id) # only after processing succeeds
~~~

When an entry in a batch fails, never jump the cursor to the ID of the last entry in the batch. Doing so can skip the failed entry. Apply a retry/dead-letter policy or pause per Stream order.

## 20. Java Lettuce: Blocking Read Across Two Streams with Two Cursors

The following example emphasizes **`key → cursor` mapping**, rather than assuming one ID works for every Stream:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.StreamOffset;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MultiStreamReaderDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        Map<String, String> cursors = new HashMap<>();
        String orders = "lab:java:stream:orders";
        String payments = "lab:java:stream:payments";
        cursors.put(orders, "0-0");
        cursors.put(payments, "0-0");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            XReadArgs args = XReadArgs.Builder.count(20).block(Duration.ofSeconds(5));

            // Demonstrates one read pass; in a real service place inside a loop
            // with stop condition, backoff, and durable checkpoints.
            List<StreamMessage<String, String>> messages = redis.xread(
                args,
                StreamOffset.from(orders, cursors.get(orders)),
                StreamOffset.from(payments, cursors.get(payments))
            );

            if (messages != null) {
                for (StreamMessage<String, String> msg : messages) {
                    String stream = msg.getStream();
                    System.out.println(stream + "/" + msg.getId() + ": " + msg.getBody());

                    // Must process successfully and save checkpoint before
                    // treating the new cursor as durable state.
                    cursors.put(stream, msg.getId());
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Key point:** the `cursors` map in this code lives only in JVM memory. To resume across restarts, replace it with a durable checkpoint store aligned with your work acknowledgement policy. Never let producers update the reader's cursor.

When using Redis Cluster, both Streams must reside in the same hash slot for a single `XREAD` call. Cluster-aware libraries route connections to the right node, but cannot bypass the server's multi-key slot constraint.

## 21. Resilient Reader Loop Example

The following pseudocode highlights key elements production code needs:

~~~text
streamNames = [orders, payments]
cursor = loadDurableCheckpoints(streamNames)

while serviceRunning:
    try:
        response = XREAD COUNT 100 BLOCK 5000
                    STREAMS orders payments
                    cursor[orders] cursor[payments]

        if response == nil:
            continue

        for stream in response:
            for entry in stream.entries:
                validateSchema(entry)
                processIdempotently(entry)
                saveCheckpoint(stream, entry.id)
                cursor[stream] = entry.id

    catch connectionOrCommandError:
        reconnectWithBackoff()
        cursor = loadDurableCheckpoints(streamNames)

    if shutdownRequested:
        break
~~~

Additions needed depending on production requirements:

- **Per-stream checkpoints:** `(streamName, entryId)` pairs, not a single scalar `lastId`.
- **Idempotency:** prevent duplicate database writes on retries after timeout/crash.
- **Dead-lettering:** policy for handling schema-invalid entries or unrecoverable failures.
- **Backpressure:** cap in-flight entries, processing rate, and JVM queues.
- **Shutdown:** stop accepting new batches, finish in-flight items or save safe state.
- **Tracing:** event correlation IDs, processing timestamps, latency, and errors.
- **Gap recovery:** if a checkpoint is too old and entries were trimmed, detect it and decide on backfilling from another source.

The loop above assumes **sequential processing per Stream**. If processing a batch in parallel, never checkpoint the last ID while smaller IDs have not succeeded yet; use a **contiguous-completion watermark** or a separate acknowledgement mechanism.

## 22. Inspecting Streams and Readers During Diagnostics

Useful commands to inspect a Stream:

~~~redis
TYPE lab:orders
XLEN lab:orders
XINFO STREAM lab:orders
XRANGE lab:orders - + COUNT 5
XREVRANGE lab:orders + - COUNT 5
~~~

Meaning:

- `TYPE` should return `stream` if the key is a Stream.
- `XLEN` returns the current entry count in the Stream, not total entries ever created.
- `XINFO STREAM` provides overview details like length and boundary entries; exact fields depend on the Redis version.
- `XRANGE` inspects entries from lowest to highest ID.
- `XREVRANGE` inspects from highest to lowest ID.

### Diagnosing Whether Readers Are Blocked

In authorized environments, you can inspect connected clients:

~~~redis
CLIENT LIST
INFO clients
~~~

Client details may show blocking status and recent commands depending on Redis version and observability settings. Avoid running `MONITOR` unchecked on high-load instances, as it adds overhead and exposes sensitive commands/field contents.

### Metrics to Monitor

| Metric Group | Operational Meaning |
|---|---|
| Stream length / bytes | Retained data volume, risk of overly short retention |
| Business-time read lag | How far behind the producer the reader is running |
| Batch count and entries per batch | Effectiveness of `COUNT` and `BLOCK` tuning |
| Entry processing time | Pinpoints bottlenecks in business logic or external systems |
| Reconnect / timeout count | Distinguishes quiet Redis from infrastructure errors |
| Blocked connection count | Assesses waiting reader load and producer wake-up cost |
| Dead-letter / retry rate | Detects malformed schemas or failing side effects |
| Cursor checkpoint age | Recoverability margin before data gets trimmed |

Do not conclude "there are no events" solely from a single `XREAD BLOCK` returning nil: the Stream may indeed be quiet, or the reader may have too high a cursor, the wrong endpoint, or unexpected data policies.

## 23. Common Errors When Using XREAD

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `XREAD` returns nil immediately | No entry has ID > cursor; `BLOCK` not set | Check cursor, `XRANGE`, add `BLOCK` if waiting is desired |
| `XREAD BLOCK` returns nil after a few seconds | `BLOCK` timeout expired without new entries | Treat as normal timeout and continue loop |
| `XREAD BLOCK` returns immediately when expected to wait | Existing historical entries exist after cursor | Check ID; use `$` if only future events are wanted |
| Missing entries between reads | Used `$` on every loop iteration | Use `$` only at startup; afterward use last received ID |
| Re-reading entries after restart | Checkpoint not saved after processing | Design idempotency and durable checkpoints |
| Lost entry processing after crash | Saved checkpoint before side effect | Save after processing or use transaction/idempotency |
| Reading a new Stream sees no history | Initialized cursor with `$` | Use `0-0` if retained history must be read |
| One of two Streams absent from response | That Stream has no new entries | Keep that Stream's cursor unchanged |
| Skipping data on slower Stream | Used a single shared highest ID across all keys | Maintain separate cursors per Stream |
| `CROSSSLOT` | Multi-key `XREAD` across different hash slots | Use hash tags or split readers by shard |
| `WRONGTYPE` | Key holds String/Hash/Set instead of Stream | Check `TYPE` and key naming |
| `NOAUTH` / `NOPERM` | Unauthenticated connection or missing ACL permissions | Check `AUTH`/`HELLO`, command permissions, and key patterns |
| Command timeout from Lettuce | Client timeout shorter than `BLOCK` or connection error | Configure reasonable timeouts; distinguish exceptions from nil |
| Reader offline too long, old entries missing | `XTRIM`/`MAXLEN`/`MINID`, `DEL`, TTL, eviction | Review retention and backfill from authoritative source |
| Two instances process the same entry | `XREAD` fan-out with independent cursors | Use consumer groups to share work |
| Data arrives out of business order | Assumed IDs across multiple Streams give global order | Use application-managed sequences/versions/correlation |

## 24. Lab 1 — Reading from the Start and Resuming with a Cursor

On a test Redis instance, use a dedicated lab key:

~~~redis
XADD lab:exercise:history * type created orderId 501
XADD lab:exercise:history * type confirmed orderId 501
XADD lab:exercise:history * type shipped orderId 501
~~~

Record the three IDs returned by Redis, calling them `A`, `B`, and `C`.

Read the first two entries:

~~~redis
XREAD COUNT 2 STREAMS lab:exercise:history 0-0
~~~

Continue reading from `B` by replacing the placeholder:

~~~text
XREAD COUNT 2 STREAMS lab:exercise:history <ID-B>
~~~

**Expected:** the first read returns two entries with IDs `A` and `B`; the second read returns entry `C`. `XREAD` does not return `B` again because the passed ID is an exclusive boundary.

**Self-check:** if you read from `A` instead of `B`, which entries could reappear? Answer: `B` and `C` are both still greater than `A`.

## 25. Lab 2 — Finite BLOCK and Indefinite BLOCK

Open two terminals connected to the same Redis instance.

**Terminal A:**

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:exercise:block $
~~~

**Terminal B**, run immediately while A is waiting:

~~~redis
XADD lab:exercise:block * message hello source terminal-b
~~~

**Expected:** A receives the entry just created by B. If B does not write before 5 seconds elapse, A returns nil.

Try again with:

~~~redis
XREAD BLOCK 0 STREAMS lab:exercise:block $
~~~

This command can wait until a producer writes a new entry. **Do not run on a connection shared with other tasks**, and know how to cancel the command or close the terminal.

**Question:** why does Redis return immediately if `$` is replaced by `0-0` when the Stream already has history? Because entries already exist with IDs greater than the cursor.

## 26. Lab 3 — Blocking Read on Two Streams

Initialize:

~~~redis
XADD lab:exercise:orders * event order-created id 601
XADD lab:exercise:payments * event payment-received id 601
~~~

Read history:

~~~redis
XREAD COUNT 10 STREAMS lab:exercise:orders lab:exercise:payments 0-0 0-0
~~~

Next, to watch only for new entries on both:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:exercise:orders lab:exercise:payments $ $
~~~

In another terminal:

~~~redis
XADD lab:exercise:payments * event payment-refunded id 601
~~~

**Expected:** the reader can receive the `lab:exercise:payments` group without an orders group. When updating cursors, update only the payments cursor; leave the orders cursor unchanged.

**Question:** can you use `payment-refunded`'s ID to continue reading `orders`? You should not: the two Streams have independent IDs and progress.

## 27. Lab 4 — XREAD Is Not a Work-Sharing Queue

Create an event:

~~~redis
XADD lab:exercise:fanout * event published id 701
~~~

Open **two reader terminals** and run the same command:

~~~redis
XREAD STREAMS lab:exercise:fanout 0-0
~~~

**Expected:** both terminals see the same entry. Neither command "claims ownership" or removes the entry from the Stream.

**Question:** if two workers send emails from this same entry, can duplicate emails be sent? Yes. When each job should go to one consumer in a group, design `XREADGROUP`, ack, retry, and idempotency.

## 28. Lab 5 — Testing Retention Limits

On lab Redis:

~~~redis
XADD lab:exercise:trim * event a
XADD lab:exercise:trim * event b
XADD lab:exercise:trim * event c
XRANGE lab:exercise:trim - +
~~~

Record the IDs. Next run:

~~~redis
XTRIM lab:exercise:trim MAXLEN 1
XRANGE lab:exercise:trim - +
XREAD STREAMS lab:exercise:trim 0-0
~~~

**Expected:** with **exact** trimming to 1 entry, the Stream keeps the most recent entry. `XREAD` from `0-0` reads only retained data; it does not restore the two trimmed entries.

**Question:** will an offline reader that missed the two old entries automatically be told "missed two entries" by Redis? No. Business metadata or another recovery source is needed.

## 29. Lab 6 — Designing Durable Checkpoints

Given the processing pipeline:

~~~text
XREAD -> call invoice-sending API -> save lastId
~~~

Analyze three scenarios:

1. Reader crashes after `XREAD` but before calling the API.
2. Reader calls the API successfully, then crashes before saving `lastId`.
3. Reader saves `lastId` successfully, but the Redis Stream already trimmed away an entry not yet processed by another pipeline.

**Suggested answers:**

- Scenario 1: since the checkpoint was not saved, the entry still has a chance to be re-read.
- Scenario 2: the entry may be processed **a second time**; the API needs an idempotency key.
- Scenario 3: if the checkpoint fell behind or retention was too short, data may be missed; backfill/reconcile from the authoritative source.

Design a checkpoint table keyed by `consumerName + streamName`, storing the last processed ID, update timestamp, and error state to support operations.

## 30. Lab 7 — Analyzing a Redis Cluster System

Suppose there are two Streams:

~~~text
orders:tenant-42:events
payments:tenant-42:events
~~~

The application calls:

~~~text
XREAD BLOCK 5000 STREAMS orders:tenant-42:events payments:tenant-42:events $ $
~~~

**Question:** why can this command fail with `CROSSSLOT` on Redis Cluster?

**Answer:** matching prefixes or suffixes do not guarantee the same hash slot. You can adjust the naming schema:

~~~text
orders:{tenant-42}:events
payments:{tenant-42}:events
~~~

if you want to group them in a single `XREAD` command. Then evaluate the risk of concentrating a large tenant's load onto one shard. If you prefer not to co-locate slots, split reads into separate per-shard connections/calls.

## 31. Case Study — Notifications and Order Synchronization

A sales platform has producer `order-service` and two independent services:

~~~text
order-service
     |
     | XADD orders:{tenant-42}:events *
     v
 Redis Stream
     |                           |
     +--> notification-service   +--> analytics-service
          XREAD (cursor N)            XREAD (cursor A)
~~~

The two readers have different duties:

- Notification sends user alerts when an order payment succeeds.
- Analytics increments daily sales metrics.

If both use `XREAD` with separate cursors, each service receives the same events and processes independently. However:

1. Notification must use an **idempotency key** to avoid sending duplicate alerts after a crash.
2. Analytics must avoid incrementing counters twice for the same event.
3. The producer needs to cap event size and specify a schema version.
4. Retention must exceed the longest offline window of either service, or have a backfill source.
5. If scaling out multiple `notification-service` instances that all send alerts, consider **a dedicated consumer group for notification-service** to split work, rather than having every instance read every event via `XREAD`.
6. Authoritative business data (order status, payment transactions) must live in appropriate systems; Redis Streams do not create transactions across services.

This is why choosing `XREAD` vs. `XREADGROUP` depends on **fan-out** vs. **work distribution** requirements, not merely which command supports `BLOCK`.

## 32. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| "`XREAD` returns the entry matching the passed ID." | It returns only entries **greater than** that ID. |
| "`0-0` and `$` both mean read from the start." | `0-0` reads retained history; `$` skips history to wait for new data. |
| "Always use `$` in the loop." | Can miss entries between calls; must switch to the last received ID. |
| "`BLOCK 5000` always waits 5 seconds." | If matching entries exist, it returns immediately. |
| "`BLOCK 0` guarantees the connection never breaks." | Networks, proxies, failovers, and shutdowns can still disconnect it. |
| "`COUNT 10` means wait until 10 entries exist." | `COUNT` caps the return size; it does not wait to fill up. |
| "Reading two Streams uses one shared ID." | Each Stream needs its own cursor. |
| "Multi-Stream `XREAD` merges everything in global time order." | Results are grouped by Stream; no automatic global business order exists. |
| "An entry is received by only one `XREAD` client." | `XREAD` can fan out to multiple readers. |
| "Receiving an event means it is acked." | `XREAD` has no PEL/`XACK`; the application manages checkpoints itself. |
| "`BLOCK` prevents losing entries while offline." | Retention, checkpoints, persistence, and reconnects still determine loss risk. |
| "`XADD` returning an ID means every replica persisted it." | Command execution differs from AOF/RDB durability and replication. |
| "Multi-Stream `XREAD` runs freely across all shards." | In Redis Cluster it must obey same-hash-slot constraints. |
| "Redis Stream IDs are sequential so you can add 1 for the next ID." | IDs are timestamp–sequence pairs; use the received ID, never increment manually. |
| "One indefinite `XREAD BLOCK` connection per HTTP request is fine." | Can exhaust connections and complicate shutdown; use bounded readers. |

## 33. Checklist Before Using XREAD in Production

- [ ] Determined whether the app needs **history reads**, **future tailing**, or both?
- [ ] Initial cursor is intentionally `0-0`, a saved checkpoint ID, or `$`?
- [ ] Avoided using `$` on every loop iteration after startup?
- [ ] When reading multiple Streams, each Stream has its own cursor and correct argument order?
- [ ] `COUNT` chosen according to actual throughput and payload sizes?
- [ ] Finite vs. indefinite `BLOCK`, command/socket timeouts, and shutdown strategy aligned?
- [ ] Reader has dedicated connections and bounded concurrency?
- [ ] Checkpoints saved **after processing** with idempotency, or alternative semantics explicitly accepted?
- [ ] Distinguished nil timeouts, Redis errors, network drops, and schema errors?
- [ ] Retention sufficient for the slowest reader's offline window and peak traffic?
- [ ] Detection/backfill procedure in place if entries are trimmed or the Stream is deleted?
- [ ] Evaluated whether consumer groups, PEL, `XACK`, retries, and work distribution are needed instead of `XREAD` fan-out?
- [ ] Same-slot constraints verified for multi-key `XREAD` on Redis Cluster?
- [ ] Monitoring `XLEN`, backlog, read lag, reconnects, processing latency, and errors?
- [ ] Assessed persistence, replication, failover, ACL/TLS, and authoritative data sources?
- [ ] Entry fields/values have schemas, size limits, correlation IDs, and sensitive-data controls?

## 34. Summary

`XREAD` is a **cursor-by-ID** command for reading Redis Streams that can read from one or multiple Streams and use `BLOCK` to wait for new events. With `COUNT`, applications cap the entries fetched per call; with multiple Streams, you must supply all keys before all IDs and maintain **a separate cursor per Stream**. `0-0` reads retained history, the last received ID resumes reading, and `$` is only appropriate when starting to tail **future** events while intentionally skipping history.

`XREAD` enables event-watching readers that are far more efficient than continuous polling, but it **does not automatically provide acks, retries, work sharing, or durability**. Java applications must handle checkpoints, idempotency, timeouts, blocking connections, retention, failover errors, and Redis Cluster same-slot constraints. When multiple workers need to split tasks and recover un-acked entries, use a consumer group; when multiple independent services all need to see the events, `XREAD` with independent cursors is a clear and effective model.
