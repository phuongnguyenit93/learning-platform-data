# XREADGROUP and Message Distribution Within a Group

## 1. The Problem: Multiple Workers Processing One Event Stream

Redis Streams store a sequence of **entries with IDs** and field–value pairs, suited for event logs, job queues, and asynchronous integration between Java services. When multiple workers need to **share** the workload from a single stream, having each worker call **XREAD** from the same position is insufficient: every worker can read the exact same entries and process them redundantly.

Redis solves coordination using **consumer groups** and the **XREADGROUP** command. Each consumer group tracks delivery progress and entries that were delivered but not yet acknowledged. Consumers within the **same group** split new entries; **different** groups maintain independent progress and can process the same entry for distinct purposes.

Example order-receiving service:

~~~text
Stream: orders:events

Entry 1710000000000-0  {orderId: 901, type: created}
Entry 1710000001000-0  {orderId: 902, type: created}
Entry 1710000002000-0  {orderId: 903, type: created}

Group: fulfillment
  Consumer: worker-a
  Consumer: worker-b
  Consumer: worker-c
~~~

The **fulfillment** group needs to distribute those events across three workers. Redis does not run Java handlers, complete business work, or acknowledge messages automatically: workers must read, execute the task, and call **XACK** once processing succeeds.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish streams, entry IDs, consumer groups, consumers, and the **Pending Entries List (PEL)**.
2. Create a group with **XGROUP CREATE**, choose between starting at **0** or **$**, and invoke **XREADGROUP** with proper syntax.
3. Explain how **>** fetches new entries and how an ID like **0** re-reads a consumer's own pending entries.
4. Distribute work across multiple consumers, understanding **COUNT**, **BLOCK**, **NOACK**, and differences across groups.
5. Use **XACK**, **XPENDING**, and **XAUTOCLAIM/XCLAIM** to acknowledge and recover work when a worker fails.
6. Design **idempotent** handlers, handle duplicates/errors/timeouts, monitor backlog, and use Java Lettuce.

## 2. Consumer Group Model in Redis Streams

### 2.1. Entities to Distinguish

| Entity | Role | Example |
| --- | --- | --- |
| **Stream** | Redis key storing entries ordered by ID | **orders:events** |
| **Entry** | Record containing an ID and field/value pairs | **1710000001000-0**, **orderId=902** |
| **Consumer group** | Independent delivery/progress state on a stream | **fulfillment** |
| **Consumer** | Logical worker name in a group; created/recorded when active | **worker-a** |
| **Last-delivered ID** | How far the group has delivered | Tracked by Redis in group metadata |
| **Group PEL** | Entries delivered but not yet ACKed | Aggregates pending entries across consumers in the group |
| **Per-consumer PEL** | Pending entries currently assigned to that consumer | e.g., 2 entries waiting on `worker-a` |

One stream can have **multiple groups**, and each group can have multiple consumers. Each group has its own progress and PEL. An entry can already be ACKed in group A while still pending in group B.

~~~mermaid
flowchart TD
    P["Producer: XADD orders:events"] --> S["Redis Stream: orders:events"]
    S --> G1["Group: fulfillment"]
    S --> G2["Group: analytics"]
    G1 --> A["Consumer worker-a"]
    G1 --> B["Consumer worker-b"]
    G2 --> C["Consumer metrics-1"]
    A --> PA["XACK after processing"]
    B --> PB["XACK after processing"]
    C --> PC["Independent XACK"]
~~~

**Diagram note:** Redis does not actively push entries like a server-side job scheduler. Consumers **send XREADGROUP**; Redis returns matching entries when data is available. Groups A and B are logical views over the same stream, not two stream copies.

### 2.2. What Does the PEL Mean?

When a consumer calls **XREADGROUP** to receive **new** entries under default tracking mode, Redis:

1. Selects eligible entries according to the group's progress.
2. Assigns them to the calling consumer.
3. Records the entries in the group's and consumer's **Pending Entries List**.
4. Returns IDs and field/value pairs to the application.

After the Java handler finishes successfully, the client calls **XACK** to clear the entry's pending status in that group. **XACK does not delete the source record from the stream**. ACKed entries can remain available for other groups or history reads until trimmed or deleted under a separate policy.

If a consumer crashes before ACKing, the entry stays pending; Redis does not automatically know whether business logic succeeded. Another consumer can **claim** that entry after an appropriate wait time and reprocess it.

### 2.3. Consumer Groups Do Not Guarantee Exactly-Once

Within a group, each new entry is typically delivered to **one consumer at a time** as consumers read forward. This shares work, but **it does not guarantee application side effects execute only once across every failure**.

Example:

~~~text
Worker A XREADGROUP receives entry E
Worker A writes to database successfully
Worker A crashes before sending XACK
Redis still sees E pending
Worker B claims E and reprocesses it
=> Side effect can run twice without idempotency
~~~

The proper target model is **at-least-once when the application implements recovery/retries properly**: entries can be reprocessed after failures. Redis does not automatically ensure every entry finishes if workers go down without monitoring/claim loops, and it offers no atomic transaction spanning Redis ACK and external databases or APIs.

## 3. Preparing the Stream and Creating a Consumer Group

### 3.1. Adding Entries with XADD

Basic syntax:

~~~text
XADD key * field value [field value ...]
~~~

Example on lab Redis at port 6379 (the asterisk is quoted so the shell does not expand it):

~~~bash
redis-cli -p 6379 XADD lab:stream:orders "*" orderId 901 type created
redis-cli -p 6379 XADD lab:stream:orders "*" orderId 902 type created
redis-cli -p 6379 XRANGE lab:stream:orders - +
~~~

Redis generates an **entry ID** formatted as **milliseconds-sequence**, e.g., `1790000000000-0`. The actual ID depends on when the server executes the command, so do not hardcode sample IDs during lab runs. Entries hold field/value pairs as data; Redis does not validate an order schema or enforce that `orderId` is always present.

### 3.2. Creating a Group with XGROUP CREATE

Syntax:

~~~text
XGROUP CREATE key groupname id [MKSTREAM] [ENTRIESREAD entries-read]
~~~

Two key starting positions:

| ID at CREATE | Meaning |
| --- | --- |
| **0** or **0-0** | Allows the group to start reading from entries already in the stream |
| **$** | Sets the marker at the newest existing entry; the group mainly reads entries added **after** creation |

Try creating a group to handle backlog as well:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:orders fulfillment 0
~~~

To create the group and an empty stream if the key does not exist yet:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:new-orders fulfillment 0 MKSTREAM
~~~

**MKSTREAM** creates an empty stream if the key does not exist. Creating a group on a missing key without `MKSTREAM` returns a missing-key error.

Running `CREATE` for a group that already exists returns **BUSYGROUP**. Never destroy and recreate the group in production just to suppress that error: deleting a group destroys progress/PEL state and alters backlog processing. In idempotent initialization scripts, applications or deployment tooling must distinguish **a properly configured existing group** from real errors.

### 3.3. Choosing 0 vs. $ Based on Deployment Goals

Suppose a stream already has 1,000 entries before creating a group:

- **CREATE group 0**: the group can receive existing entries (for backlog/catch-up processing).
- **CREATE group $**: pre-existing entries do not appear in the group's **new**-entry stream; only entries added afterward are delivered from this point.

If an app creates a group with `$` while expecting to process full history, it silently "skips" the backlog without raising an error. Conversely, `CREATE 0` on a massive historical stream can trigger a huge initial workload.

**Pick the starting marker once at group creation**, not on every worker restart. Group progress is state stored by Redis; reconnecting consumers should resume reading new items and recovering pending items rather than reinitializing or resetting the group.

## 4. XREADGROUP Syntax and Meaning of Each Parameter

### 4.1. Standard Syntax

~~~text
XREADGROUP GROUP group consumer
           [COUNT count]
           [BLOCK milliseconds]
           [NOACK]
           STREAMS key [key ...] id [id ...]
~~~

Single-stream example:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 STREAMS lab:stream:orders ">"
~~~

| Component | Meaning | Caveats |
| --- | --- | --- |
| **GROUP fulfillment worker-a** | Read as group `fulfillment` and consumer identity `worker-a` | Group must exist on the stream |
| **COUNT 10** | Caps entries requested in this read | Does not guarantee 10 entries; may return fewer |
| **BLOCK 2000** | Wait up to 2,000 milliseconds for new entries | Reduces polling; `0` means wait indefinitely |
| **NOACK** | Skip adding new messages to the PEL for XACK | Risks losing crash recovery |
| **STREAMS** | Separates options from stream and ID lists | For multiple streams: list **all keys first**, then corresponding IDs |
| **>** | Fetch only entries **never previously delivered to any consumer in the group** | Used in the main loop for new work |
| **0**, **0-0**, or specific ID | Read entries **currently pending for this calling consumer**, with ID greater than specified | Used to inspect own pending history, not new entries |

For multiple streams:

~~~text
XREADGROUP GROUP fulfillment worker-a COUNT 20
           STREAMS orders:domestic orders:international > >
~~~

There are two stream names and two corresponding **`>`** IDs. In Redis Cluster, keys in a multi-stream command must obey the **same hash slot** constraint.

### 4.2. What Does an XREADGROUP Response Look Like?

A successful read returns structured data: stream name, entry IDs, and field/value pairs. CLI formatting can vary across RESP2/RESP3 or raw mode:

~~~text
stream: lab:stream:orders
  entry ID: 1790000000000-0
    orderId = 901
    type    = created
  entry ID: 1790000000500-0
    orderId = 902
    type    = created
~~~

When no matching entries exist and `BLOCK` is omitted, the command returns null/nil per client semantics. When using **BLOCK 2000** and the wait expires, the reply is also null; that is a normal result, **not a Redis failure**. Errors like `NOAUTH`, `NOGROUP`, `WRONGTYPE`, or driver/network timeouts must be categorized separately.

### 4.3. How `>` Differs from `0`

Two very different modes:

~~~text
XREADGROUP GROUP fulfillment worker-a STREAMS lab:stream:orders >
    -> Receive NEW entries not yet delivered to the group.

XREADGROUP GROUP fulfillment worker-a STREAMS lab:stream:orders 0
    -> Re-read entries currently PENDING owned by worker-a.
~~~

**ID `0` does not mean "read the entire stream from the start" in `XREADGROUP`**. In pending-read mode, it accesses only the **current consumer's pending history**; entries owned by `worker-b` do not transfer to `worker-a`. To take over another consumer's pending entries, use claiming.

With a specific ID instead of `0`, a client can iterate through pending entries with IDs greater than the supplied marker. Reading pending items can affect metadata such as delivery counts, so avoid using it as a harmless inspection tool when **XPENDING** is meant for observation.

When reading **pending history** (an ID other than `>`), the **BLOCK** option does not wait for new entries and options may be ignored per Redis rules. Keep the pending recovery loop separate from the new-entry read loop.

### 4.4. COUNT and BLOCK Are Not a Complete Load Balancer

**COUNT** limits the maximum entries returned in a single call; it does not enforce "every worker gets exactly 10 entries". A consumer may receive fewer when the source is quiet, and a faster consumer calling `XREADGROUP` more frequently will pull more work.

**BLOCK milliseconds** lets consumers wait when no new entries exist, avoiding busy polling that wastes CPU. Example:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 5 BLOCK 2000 STREAMS lab:stream:orders ">"
~~~

If entries arrive, Redis returns early; otherwise it waits up to about two seconds. **BLOCK 0** waits indefinitely at the protocol level and should only be used when the driver and application handle connection lifecycle, shutdown, cancellation, and timeouts cleanly.

**NOACK** tells Redis not to create pending entries awaiting ACK for newly read messages. This trades recovery for performance/metadata savings: if a worker receives a message and crashes, the group has no pending entry for another consumer to claim normally. Do not enable `NOACK` by default for jobs requiring guaranteed processing.

## 5. How Does Redis Distribute Entries Across Consumers?

### 5.1. Same Group: Work Sharing, Not Broadcast

Suppose the **fulfillment** group was created at the start of the stream and four new events exist:

~~~text
orders:events
  E1: order-901
  E2: order-902
  E3: order-903
  E4: order-904

Group fulfillment:
  worker-a calls COUNT 2, ID >
  worker-b calls COUNT 2, ID >
~~~

If `worker-a` receives E1 and E2 first, `worker-b`'s call receives E3 and E4. **There is no strict round-robin rule** guaranteeing E1 always goes to `a` and E2 to `b`; distribution depends on when consumers call, group state, available entries, and `BLOCK`/`COUNT` parameters.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis Stream + group
    participant A as worker-a
    participant B as worker-b
    P->>R: XADD E1, E2, E3, E4
    A->>R: XREADGROUP ... COUNT 2 ... >
    R-->>A: E1, E2 (pending for a)
    B->>R: XREADGROUP ... COUNT 2 ... >
    R-->>B: E3, E4 (pending for b)
    A->>R: XACK E1, E2
    B->>R: XACK E3, E4
~~~

Each entry is delivered newly once in **group progress**, and may later be redelivered via pending reads or claims during recovery. The same **consumer name** can be reused after a restart to access that consumer's own pending items; avoid letting multiple independent processes share the same consumer name if you need clear ownership tracking.

### 5.2. Different Groups: Independent Progress

Suppose two groups are created on the same stream:

~~~text
Stream orders:events
  Group fulfillment -> handles packing and shipping
  Group analytics   -> aggregates order counts
~~~

Entry **order-901** can be read once by a consumer in `fulfillment` and once by a consumer in `analytics`. `XACK` in `fulfillment` **does not ACK on behalf of** `analytics`. Each group has its own PEL and `last-delivered-id`.

This pattern suits cases where two subsystems need the same event stream while each subsystem runs multiple workers to share its own internal load. Do not confuse **two groups** with **two consumers in one group**:

| Goal | Setup |
| --- | --- |
| Multiple workers splitting one kind of task | **One group**, multiple consumers |
| Two business subsystems both needing all events | **Two independent groups** |
| New consumer resuming a restarted worker's jobs | Reuse **consumer name** and process pending |
| Another worker taking over a failed consumer's messages | **XCLAIM / XAUTOCLAIM** by policy |

### 5.3. Completion Order Need Not Match Entry ID Order

Entries in a stream have ordered IDs, but workers running concurrently can finish out of order:

~~~text
E1: order-901 -> worker-a, takes 5 seconds
E2: order-902 -> worker-b, takes 1 second

XACK E2 happens before XACK E1.
~~~

This is not a Redis bug. If the business requires **events for the same order to execute strictly in order**, one consumer group with multiple consumers is insufficient. You must design partitioning/routing by business key (e.g., order ID), single-threaded processing per partition, or version/expected-state checks in the database.

The number of entries a consumer receives does not equal the number completed. A fast consumer can pull more entries while a slow consumer holds a growing pending list; effective load monitoring must inspect **pending count, processing time, and errors**, not just `XREADGROUP` call counts.

## 6. XACK, PEL, and Progress Inspection Commands

### 6.1. ACKing After Processing Succeeds

Syntax:

~~~text
XACK key group ID [ID ...]
~~~

Example after a worker finishes processing entries:

~~~bash
# Replace with the actual ID returned by XREADGROUP.
redis-cli -p 6379 XACK lab:stream:orders fulfillment 1790000000000-0
~~~

**XACK** returns **the number of IDs actually acknowledged and removed from the group's PEL**. If an ID was already ACKed, is not pending in the group, or does not exist in the PEL, the result can be 0.

XACK has three important traits:

- **Affects only the specified group's PEL.** Other groups retain their own progress and state.
- **Does not delete the original entry from the stream.** `XACK` and `XDEL`/`XTRIM` address different concerns.
- **Does not know whether external side effects actually finished.** The application decides when to ACK based on business rules.

Normally a worker ACKs **only after** writing to the database or completing the required task. If it ACKs beforehand and crashes, the system loses automatic pending recovery for that unfinished job. If it finishes processing and crashes before ACKing, a retry may re-run the same entry; prepare idempotency.

### 6.2. XPENDING: Which Entries Remain in the Group?

Inspection commands:

~~~bash
redis-cli -p 6379 XPENDING lab:stream:orders fulfillment
redis-cli -p 6379 XPENDING lab:stream:orders fulfillment - + 10
~~~

Summary **XPENDING key group** generally reports total pending count, smallest/largest ID, and per-consumer counts. The detailed form takes an ID range and count:

~~~text
XPENDING key group start end count [consumer]
~~~

Example:

~~~bash
redis-cli -p 6379 XPENDING lab:stream:orders fulfillment - + 10 worker-a
~~~

In detailed form, each pending entry reports information such as **entry ID, owning consumer, idle time in milliseconds, and delivery count**. These details help investigate and decide claims, but **do not confirm whether the handler committed data to an external system**.

### 6.3. XINFO: Inspecting Group and Consumer State

~~~bash
redis-cli -p 6379 XINFO STREAM lab:stream:orders
redis-cli -p 6379 XINFO GROUPS lab:stream:orders
redis-cli -p 6379 XINFO CONSUMERS lab:stream:orders fulfillment
~~~

Metrics worth watching:

| Metric | Question Answered |
| --- | --- |
| Stream **length** | How many entries are currently retained in the stream? |
| **last-generated-id** | Up to what ID has the producer recently created entries? |
| Group **last-delivered-id** | How far has the group delivered new entries? |
| Group **pending** | How many entries have been delivered but not yet XACKed? |
| Per-consumer **pending** | Which consumer holds the most un-ACKed work? |
| Consumer **idle/inactive** (version-dependent) | How long since the consumer was active or had useful interaction? |
| Group **lag** (if available/determinable) | Estimated number of new entries not yet delivered to the group? |

**Lag differs from pending.** A group can have lag 0 (all new entries delivered) while holding huge pending because workers have not ACKed. Conversely, pending 0 with high lag means many entries have not yet been delivered. Some Redis versions or states report **undetermined lag**; never assume every `XINFO` call yields an exact lag number.

### 6.4. The PEL Is Not a Separate Queue Storing Full Payloads

The PEL stores **delivery and ownership metadata**, referencing entry IDs in the stream. Payloads stay in the **source stream**. If an entry is deleted/trimmed while still pending, the group may keep pending metadata while **the payload is gone**; reading pending history can return an entry with missing data.

Therefore, do not rely on `XACK` to free stream memory automatically, nor trim a stream aggressively just because one consumer ACKed. Retention must account for **every group still needing the data**, slowest processing time, and recovery policies.

## 7. Failed Workers: Reading Pending and Reassigning Work

### 7.1. Why Can an Entry Get Stuck Pending?

Several scenarios:

1. Worker crashes right after `XREADGROUP` receives the entry.
2. Worker completes business work but loses connection before `XACK`.
3. Handler hangs because an external API/database is unresponsive.
4. Worker is killed during deployment before finishing a `COUNT` batch.
5. New consumers only read **`>`**, leaving the previous run's entries stranded in the PEL.

Redis **does not immediately pick another consumer and transfer all pending entries**. You need an explicit recovery flow, typically including:

- A restarted consumer **re-reads its own pending items** before fetching new entries.
- A maintenance worker or healthy worker **claims** entries belonging to other consumers that have been idle long enough.
- Handlers reprocess with **idempotency** and `XACK` upon completion.

### 7.2. Re-Reading a Consumer's Own Pending Entries

Consumer **worker-a** can call:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 STREAMS lab:stream:orders 0
~~~

This attempts to read pending entries belonging to **worker-a** with IDs greater than `0`. It does not transfer ownership from `worker-b`. In pending-history mode, Redis can increment redelivery counts, so keep this recovery activity distinct from reading new work with **`>`**.

Once old pending items are processed and ACKed, the worker can switch to the loop fetching new entries:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 BLOCK 2000 STREAMS lab:stream:orders ">"
~~~

**Do not only call `>` after a restart** if you want to reprocess leftover pending items for the same consumer. They never reappear as new entries—a common reason backlogs "disappear" from a new-entry loop's perspective.

### 7.3. XCLAIM: Taking Over Known IDs

Condensed syntax:

~~~text
XCLAIM key group consumer min-idle-time ID [ID ...]
       [IDLE milliseconds] [TIME unix-time-ms]
       [RETRYCOUNT count] [FORCE] [JUSTID]
~~~

Example where `worker-b` takes over an entry from a failed consumer:

~~~bash
# Substitute an actual entry ID, and claim only after it has been idle past the threshold.
redis-cli -p 6379 XCLAIM lab:stream:orders fulfillment worker-b 60000 1790000000000-0
~~~

**min-idle-time** is in milliseconds; for example, `60000` is 60 seconds. Redis transfers only pending entries meeting the idle condition at execution time. Entries below the threshold are not returned/claimed.

To avoid stealing work from healthy workers still processing, choose the threshold based on handler duration and system heartbeat/timeout policies—never arbitrarily set `0` in production.

### 7.4. XAUTOCLAIM: Finding and Claiming Idle Entries

Redis **6.2 and above** supports **XAUTOCLAIM** to scan the PEL and take over entries meeting an idle threshold:

~~~text
XAUTOCLAIM key group consumer min-idle-time start
           [COUNT count] [JUSTID]
~~~

Example:

~~~bash
redis-cli -p 6379 XAUTOCLAIM lab:stream:orders fulfillment worker-b 60000 0-0 COUNT 10
~~~

Redis returns a **cursor to continue scanning** along with claimed entries; on Redis 7.0+, the reply may include a third list of IDs deleted/trimmed from the stream whose stale PEL references were cleaned during the scan. When the cursor returns to **0-0**, the current scan pass is complete; **this does not mean the group cannot have eligible pending items in the future**.

`XAUTOCLAIM` does not simply "guarantee 10 pending entries": `COUNT` caps/guides returned entries, Redis bounds how many PEL entries it inspects per call, and it can return fewer. To find more eligible pending entries, follow the returned cursor in controlled batches.

### 7.5. Claiming Does Not Guarantee the Old Worker Has Stopped Running

`min-idle-time` is a signal from Redis metadata, **not proof the old process is dead**. A handler may be waiting on a slow external API call long enough for the entry to become eligible for another worker to claim:

~~~text
Worker A receives E, calls slow API
After 60s, Worker B runs XAUTOCLAIM on E
Worker B executes E again
Worker A finishes API call, attempts XACK on E
~~~

Both workers can produce side effects without safeguards. `XACK` removes a pending item as long as the ID is pending in the group; it does not reject handlers that lost business ownership. When external resources must be protected, use **idempotency keys** or versioning/fencing at the target system.

### 7.6. Be Careful with XGROUP DELCONSUMER

**XGROUP DELCONSUMER** removes a consumer's metadata from a group. Never use it unconditionally to "clean up a dead worker" while that consumer still has pending items: deleting the consumer can leave its pending entries without a normal ownership-recovery path. Before removing an old consumer, check **XPENDING** and claim/ACK needed entries first, then clean up metadata systematically.

Likewise, **XGROUP DESTROY** removes the entire group and its pending state; it is unsuitable for fixing lag in production. **XGROUP SETID** changes the group's progress marker and can skip or replay entries—use only in planned operational procedures.

## 8. At-Least-Once and Avoiding Duplicate Business Processing

### 8.1. Both ACK Placements Have a Failure Window

If ACKing **before** processing:

~~~text
XREADGROUP -> XACK -> write database
                   ^
             crash here:
             entry is no longer pending, yet database was not written
~~~

If ACKing **after** processing:

~~~text
XREADGROUP -> write database -> XACK
                             ^
                      crash before ACK:
                      database was written, yet entry stays pending
~~~

The second pattern forms the basis for **at-least-once processing** with recovery, at the cost of accepting **possible reprocessing**. Sequential calls do not create an atomic transaction across Redis `XACK` and an external database or API.

### 8.2. Idempotency by Entry ID or Event ID

A common design:

1. Use a stable **business event ID**, or **(stream key, group, entry ID)** if deduplication scope matches that exact boundary.
2. Within the **same target database transaction**, check/insert an **inbox/deduplication record** guarded by a unique constraint and perform the required side effect.
3. If the event was already committed previously, treat this as a redelivery and **do not repeat the side effect**.
4. Once the database commits successfully (or is verified as already applied), call **XACK**.
5. If `XACK` times out, subsequent retries/claims hit the dedupe table and ACK without re-executing work.

~~~mermaid
flowchart TD
    A["XREADGROUP receives entry"] --> B["Validate schema + event ID"]
    B --> C{"Already processed in database?"}
    C -- "Yes" --> E["XACK"]
    C -- "No" --> D["DB transaction: write dedupe + side effect"]
    D --> F{"Commit succeeded?"}
    F -- "Yes" --> E
    F -- "No" --> G["Keep pending, retry per policy"]
~~~

This is a **design pattern**; if side effects call an external service outside the database transaction, you need an idempotency contract on that API or an outbox/saga/coordination pattern. Saving a dedupe row before calling a non-idempotent API risks a state of "marked done while the API never ran" if the process crashes.

### 8.3. XACK Returning 0 Is Not Always an Error

Suppose `worker-a` already ACKed ID `E`; a duplicate `XACK` call returns **0** because `E` is no longer pending in the group. That differs from Redis denying permissions or losing a reply. Track mismatched ACK counts in metrics, and interpret them alongside your application's retry and ownership flow.

### 8.4. Permanently Failing Messages: Dead-Letter Queue

An entry with bad fields, unsupported schema, or permanent business violations could be retried forever without succeeding. Distinguish:

- **Transient errors:** database timeout, overloaded API; retry with backoff and limits.
- **Permanent errors:** missing required fields, malformed format; route to an exception store (*dead-letter queue*, DLQ) with root cause and tracing.
- **Uncertain errors:** side effect may have run while ACK failed; check idempotency before re-running.

One DLQ approach is to **XADD** error details and the original ID to a separate stream, then **XACK** the source entry after reliably persisting the exception record. If the two operations touch keys in different slots or systems, do not assume atomicity; guard against lost or duplicate DLQ events.

**Delivery count in `XPENDING`** aids diagnostics but is not an exact count of business handler executions: pending reads and claims affect that stat, and handlers can crash before or after side effects. Base retry/DLQ policies on explicit contracts and real monitoring.

## 9. Backlog, Retention, and Stream Size Limits

### 9.1. XACK Does Not Shrink the Stream

A common misconception is that "every XACKed entry is automatically deleted". In reality:

~~~text
XADD         -> appends entry to stream
XREADGROUP   -> delivers and creates pending
XACK         -> clears group's pending state
XTRIM / XDEL -> removes original entries from stream per policy
~~~

If producers keep calling `XADD` without a retention policy, **XLEN** and stream memory continue growing even when every consumer ACKs immediately.

~~~bash
redis-cli -p 6379 XLEN lab:stream:orders
redis-cli -p 6379 XINFO STREAM lab:stream:orders
redis-cli -p 6379 MEMORY USAGE lab:stream:orders
~~~

In real designs, decide **how long source payloads must be retained** for every group, replay, audit, and incident recovery. Trimming arbitrarily just to save RAM risks losing data before slow workers catch up.

### 9.2. Bounding with MAXLEN or MINID

Syntax examples:

~~~text
XTRIM key MAXLEN ~ 100000
XTRIM key MINID ~ 1790000000000-0
~~~

- **MAXLEN** bounds by entry count, not days.
- **MINID** removes entries older than a chosen ID threshold, useful for time/ID-based policies; understand ID timestamps and producer data.
- The **~** flag requests approximate trimming, reducing overhead by operating on stream storage blocks, without guaranteeing exact equality to the threshold.

The example command below **deletes payloads**—use only on authorized lab streams:

~~~bash
redis-cli -p 6379 XTRIM lab:stream:orders MAXLEN "~" 100000
~~~

Never assume trimming preserves readability of all pending entries. If a source entry is deleted, an old PEL may still list its ID with no payload left to process. Newer Redis versions add options controlling how consumer-group references are handled on delete/trim; consult documentation for your exact server version rather than assuming uniform behavior across all Redis releases.

### 9.3. Sizing Retention for the Slowest Consumer

Suppose:

~~~text
Group fulfillment processes near real-time (a few seconds).
Group analytics can pause for 2 hours during deployments.
Stream retention keeps only 30 minutes.
~~~

Analytics can lose unread or un-ACKed payloads during an outage longer than retention. Therefore, with multiple groups, retention must cover the **maximum recovery latency across every group needing data**, or another durable event source must support replay.

Quick checklist:

| Requirement | Strategy |
| --- | --- |
| Near real-time only, rebuildable from another source | Trim with `MAXLEN`/time given a defined data-loss budget |
| A group can stay offline for hours | Retention long enough for downtime plus catch-up time |
| Payloads required for long-term auditing | Persist externally; never assume in-RAM Streams are long-term storage |
| Slow workers holding pending items | Monitor PEL/idle before trimming; plan recovery reserves |

Redis RDB/AOF persistence and replication help preserve state across restarts/failovers depending on configuration, yet replication is usually asynchronous and does not guarantee newly ACKed or `XADD`ed entries survived on replicas. If events cannot be lost, analyze RPO/RTO, producer retries, outboxes, and authoritative stores.

## 10. Java Lettuce: One Consumer Processing and ACKing at the Right Time

Lettuce provides Redis Streams APIs for Java. The example below assumes:

- A lab Redis instance runs at **127.0.0.1:6379**.
- Stream **lab:stream:java-orders** and group **fulfillment** were created with `XGROUP CREATE`.
- Producers already `XADD`ed at least one entry with **orderId** and **type** fields.
- No real order-processing logic is included; the demo logs details to show where handlers go.

Prepare lab data with `redis-cli`:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:java-orders fulfillment 0 MKSTREAM
redis-cli -p 6379 XADD lab:stream:java-orders "*" orderId 901 type created
redis-cli -p 6379 XADD lab:stream:java-orders "*" orderId 902 type created
~~~

If the group already exists, `XGROUP CREATE` returns `BUSYGROUP`; do not delete the group just to run the demo if it holds pending work you want to keep.

### 10.1. Single Read and ACK Example

~~~java
import io.lettuce.core.Consumer;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;
import java.util.Map;

public final class StreamGroupWorkerDemo {
    private StreamGroupWorkerDemo() {}

    public static void main(String[] args) {
        String stream = "lab:stream:java-orders";
        String group = "fulfillment";
        String consumerName = "java-worker-1";

        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // lastConsumed: corresponds to ">" ID when receiving new group entries.
            List<StreamMessage<String, String>> messages = redis.xreadgroup(
                    Consumer.from(group, consumerName),
                    XReadArgs.StreamOffset.lastConsumed(stream)
            );

            if (messages == null || messages.isEmpty()) {
                System.out.println("No new entries");
                return;
            }

            for (StreamMessage<String, String> message : messages) {
                try {
                    Map<String, String> data = message.getBody();
                    String orderId = data.get("orderId");
                    String type = data.get("type");

                    if (orderId == null || type == null) {
                        throw new IllegalArgumentException("Missing required fields");
                    }

                    // Demo: replace with a real idempotent business handler.
                    System.out.printf("Handled %s: order=%s type=%s%n",
                            message.getId(), orderId, type);

                    // ACK only after the handler succeeds.
                    Long acked = redis.xack(stream, group, message.getId());
                    System.out.println("ACK count = " + acked);
                } catch (RuntimeException ex) {
                    // Do not ACK on error: entry remains pending
                    // for retry/claim per policy.
                    System.err.println("Pending " + message.getId()
                            + ": " + ex.getMessage());
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Important:** the demo handler only prints to stdout; in a real application, handler completion must mean **side effects are committed or proven safe to ACK**. Never automatically ACK immediately after firing an unconfirmed asynchronous API call.

Exact APIs (especially overloads with `COUNT`/`BLOCK` and `StreamOffset` options) depend on the pinned Lettuce dependency version. Check the matching API/JavaDoc when integrating. The snippet performs **one non-blocking read** to demonstrate data types; a real service should run a managed loop using `COUNT`/`BLOCK` or async/reactive APIs rather than busy polling.

### 10.2. Reading Pending Entries on Restart

Using the same `consumerName` **java-worker-1** from before, build a phase to re-fetch pending items owned by this consumer before reading new entries. Equivalent CLI command:

~~~text
XREADGROUP GROUP fulfillment java-worker-1
           STREAMS lab:stream:java-orders 0
~~~

In Lettuce, pass an explicit stream offset for pending mode:

~~~java
// Example call reading this consumer's own pending history.
List<StreamMessage<String, String>> pending = redis.xreadgroup(
        Consumer.from("fulfillment", "java-worker-1"),
        XReadArgs.StreamOffset.from("lab:stream:java-orders", "0")
);
~~~

**This snippet is an illustrative fragment meant inside a method that already has `redis`**, not a standalone Java file. In production, paginate pending items if the list is large, avoid unbounded reads, safely read/ACK, and handle entries whose payloads were trimmed.

If a consumer restarts with a **new name** instead of the old one, it does not inherit the old consumer's PEL. A recovery worker/task must use **XAUTOCLAIM/XCLAIM**; rotating consumer names while only calling `XREADGROUP >` can strand the old process's entries in the PEL forever.

### 10.3. Blocking Connections, Concurrency, and Shutdown

In a long-running Java application:

1. Use a **stable consumer name** per worker instance across restarts if recovering its own PEL; prevent multiple active processes from sharing the same name uncontrolled.
2. Use **COUNT** to size batches to what handlers can process; do not pull thousands of entries and hold them pending too long if the worker lacks capacity.
3. Use a finite **BLOCK** and manage Lettuce connections/timeouts; normally dedicate a suitable connection to blocking reads so other Redis calls sharing a connection are not stalled.
4. On shutdown, stop pulling new batches, finish/ACK messages already committed, and leave remaining ones for PEL recovery.
5. **`ackCount=1` does not prove external data committed**; ACK is strictly Redis state. Emit separate metrics for business commits and ACKs.
6. With Redis Cluster, use `RedisClusterClient` or a cluster-aware client, and honor hash-slot rules when reading multiple streams in one request.

### 10.4. Do Not Treat Blocking Timeouts as Errors

With `XREADGROUP BLOCK 2000`, timing out with no new entries is simply an **empty result**. Distinguish it from client command timeouts, socket timeouts, or Redis errors. Set client timeouts larger than `BLOCK` plus network/decode overhead, or use APIs designed for blocking commands; an app timeout shorter than `BLOCK` triggers unnecessary reconnects and retries.

If workers skip ACKing due to processing failures, calling **`>`** more frequently will not re-fetch pending entries. You need a dedicated path for pending recovery.

## 11. Practice: Two Consumers Sharing Work, ACKing, and Recovering Pending

This lab uses Redis at **127.0.0.1:6379**, without Cluster. Operate only on **lab:stream:dispatch** and the demo group. Never run delete/reset commands in a shared environment. Open two terminals labeled A and B to observe each worker receiving different items.

### Step 1 — Create a Clean Stream and Group in the Lab

~~~bash
# Only delete lab keys you control.
redis-cli -p 6379 DEL lab:stream:dispatch
redis-cli -p 6379 XGROUP CREATE lab:stream:dispatch fulfillment 0 MKSTREAM
redis-cli -p 6379 XINFO GROUPS lab:stream:dispatch
~~~

**XGROUP CREATE** returns `OK` on success. Because **MKSTREAM** is set, an empty stream is created even with no entries yet; ID **0** lets the group read from the beginning once producers write data. If you see `BUSYGROUP`, check the lab cleanup step and make sure you are not touching someone else's data.

### Step 2 — Producer Sends Four Messages

~~~bash
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 901 type created
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 902 type created
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 903 type paid
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 904 type created
redis-cli -p 6379 XRANGE lab:stream:dispatch - +
redis-cli -p 6379 XLEN lab:stream:dispatch
~~~

Each `XADD` returns an **actual entry ID**. `XRANGE` displays four entries; `XLEN` returns `4`. Note the entry IDs for the ACK/claim steps rather than using theoretical IDs.

### Step 3 — Terminal A Receives Two Entries

In Terminal A:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 2 STREAMS lab:stream:dispatch ">"
~~~

If no other consumer has read yet, `worker-a` gets the first two entries. Redis marks both pending under `worker-a`. Normally A would process each entry now, but in this lab **do not ACK yet** so we can observe the PEL.

### Step 4 — Terminal B Receives the Remaining Entries

In Terminal B:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-b COUNT 2 STREAMS lab:stream:dispatch ">"
~~~

`worker-b` receives the next two entries, without re-receiving the two already delivered to `worker-a`. Try polling again:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-b COUNT 2 STREAMS lab:stream:dispatch ">"
~~~

With no new entries left, the command returns null/nil. **Null here does not mean the PEL is empty**: both A and B still hold pending entries.

### Step 5 — Check the PEL and Re-Read A's Own Pending Entries

~~~bash
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment - + 10
redis-cli -p 6379 XINFO CONSUMERS lab:stream:dispatch fulfillment
~~~

Without any ACKs or other consumers, total pending is **4**, split between A and B.

Terminal A:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 STREAMS lab:stream:dispatch 0
~~~

`worker-a` receives **its own two pending entries**, not B's pending items. Calling the corresponding command for `worker-b` with ID `0` shows B's pending items. This is the difference between querying **pending history** and querying new entries with **`>`**.

### Step 6 — ACK One Entry and Compare XPENDING vs. XLEN

Take **one actual ID** from Step 3's output, say `ID_A1`. Replace **`ID_A1`** with the real `milliseconds-sequence` ID string from your lab environment:

~~~text
redis-cli -p 6379 XACK lab:stream:dispatch fulfillment ID_A1
~~~

`XACK` returns **1** when the ID is removed from the PEL. Running `XACK` again on the same ID returns **0**.

Then run:

~~~bash
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment
redis-cli -p 6379 XLEN lab:stream:dispatch
~~~

Pending drops from 4 to 3; **XLEN remains 4** because ACK does not delete source entries.

### Step 7 — Simulate Worker Disconnect and Claim in the Lab

Suppose A and B stopped, leaving remaining pending entries unprocessed. A **recovery** worker takes over:

~~~bash
# Use min-idle-time=0 only to observe claiming immediately in an isolated lab.
redis-cli -p 6379 XAUTOCLAIM lab:stream:dispatch fulfillment recovery 0 0-0 COUNT 10
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment - + 10
~~~

**In the lab**, an idle threshold of `0` lets you claim immediately without waiting; **never use 0 as a default policy in production**, as it can steal entries from healthy workers still processing. The `XAUTOCLAIM` result includes a cursor and claimed entries, plus a third field in Redis 7.x. `XPENDING` shows those claimed entries are now assigned to consumer **recovery**.

After safely processing the claimed entries, ACK using the actual returned IDs:

~~~text
redis-cli -p 6379 XACK lab:stream:dispatch fulfillment ID_1 ID_2 ID_3
~~~

If the lab progressed sequentially with three pending entries remaining, ACKing all three drops pending to 0. You do not need to delete the stream to clear the PEL.

### Step 8 — A Second Group Can Still Receive the Same History

Create the **analytics** group at ID `0` while all four entries remain in the stream:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:dispatch analytics 0
redis-cli -p 6379 XREADGROUP GROUP analytics metrics-1 COUNT 10 STREAMS lab:stream:dispatch ">"
redis-cli -p 6379 XPENDING lab:stream:dispatch analytics
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment
~~~

Group `analytics` receives existing entries from the start on its own schedule, **even though they were already ACKed in `fulfillment`**. Both groups have independent PELs. Had **`analytics $`** been used instead of **`analytics 0`** at creation, older entries would not be delivered as new entries to `analytics`.

### Step 9 — Inspect Stream and Clean Up Lab

~~~bash
redis-cli -p 6379 XRANGE lab:stream:dispatch - +
redis-cli -p 6379 XLEN lab:stream:dispatch
redis-cli -p 6379 XINFO GROUPS lab:stream:dispatch
redis-cli -p 6379 DEL lab:stream:dispatch
~~~

The final `DEL` deletes **the entire lab stream and all its group metadata**. Run it only when finished with the lab and nobody else shares the stream. Never use `FLUSHALL`/`FLUSHDB` to clean up one exercise.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| **NOGROUP** on `XREADGROUP` | Group not created on stream, wrong key/group, or group deleted | Check `XINFO GROUPS`, `XGROUP CREATE` setup |
| **BUSYGROUP** on `XGROUP CREATE` | Group with same name already exists | Treat as valid initialized state if configured properly; never destroy blindly |
| `XREADGROUP >` returns null despite high `XPENDING` | No new entries; pending backlog exists | `XREADGROUP` with `0` for owner, or `XAUTOCLAIM` |
| New consumer does not receive old entries | Group created with **`$`** or group already moved past them | Check group offset; plan replay if history is required |
| **BLOCK** expires with no data | No new entries during wait window | Handle empty branch normally; do not treat as exception by default |
| Worker receives the same entry again | Pending re-read, claimed, or timeout before ACK | Idempotent handlers, inspect `XPENDING` and ACKs |
| PEL grows continuously | Slow handler/ACK, persistent errors, or poison messages | Monitor `XPENDING`, idle times, errors, and retry counts |
| **XLEN** grows even with `pending=0` | `XACK` does not delete source entries | Design `XTRIM`/retention appropriately |
| Pending ID has missing payload | Entry deleted/trimmed via `XDEL`/`XTRIM` while pending | Check retention, handle tombstones/missing payloads |
| **WRONGTYPE** | Key holds String/Hash/ZSet instead of Stream | Check key naming conventions, `TYPE`, fix wrong writer |
| **NOAUTH / NOPERM** | Unauthenticated or insufficient ACLs for stream/group | Check user, key patterns, and command permissions |
| **OOM** | Redis memory/resource limit exceeded on write | Check RAM, retention, `maxmemory`/eviction |
| **READONLY** | Writing/ACKing a read-only replica by mistake | Point client to primary/master endpoint |
| **CROSSSLOT** | Single `XREADGROUP` reading multiple streams across hash slots | Co-locate with hash tags or change partitioning |
| **MOVED / ASK** | Redis Cluster slot redirection | Use a cluster-aware client and handle topology updates |
| Java-side timeout | `BLOCK` longer than client timeout, network/pool stall, or slow Redis | Align timeouts, measure latency, do not assume command did not execute |

### 12.1. Three-Layer Diagnostics

**Data layer:** what is `XLEN`, and are producers calling `XADD` with the right key, ID, and schema? Is trimming deleting entries too early?

**Group layer:** what do `last-delivered-id`, `lag`, and `pending` show in `XINFO GROUPS`? Which consumer owns items in `XPENDING`, how long have they been idle, and was the group accidentally created with `$`?

**Application layer:** how long do handlers take, are databases/APIs overloaded, and how many timeouts, commits, retries, claims, and failed `XACK`s occurred? Redis replies do not directly indicate whether database side effects committed.

Layering prevents wrong fixes like "increase `COUNT` to clear pending" when the real cause is a permanently failing handler or another consumer holding unclaimed entries.

## 13. Performance and Operating Multiple Consumers

### 13.1. Throttling In-Flight Entries

A consumer can read a large batch very quickly and then process each entry slowly. Meanwhile its PEL grows and more entries keep getting delivered if the app keeps calling `XREADGROUP`. Control **in-flight work**:

- Pick **COUNT** based on real processing capacity and handler latency, not total backlog size.
- Bound concurrent handlers according to connection pools, CPU, and downstream service quotas.
- ACK per entry or per batch **verified to have succeeded**, never ACKing an entire batch just because the first entry succeeded.
- Pause pulling new work when in-flight items exceed a threshold, and prioritize recovering aged pending entries.
- Use **BLOCK** and aligned timeouts to reduce CPU when no new entries arrive.

If each entry takes 2 seconds on average and a consumer processes sequentially, reading 1,000 entries at once causes the last entry to sit idle far too long before its turn, triggering **unnecessary premature claims**. Smaller batches or bounded parallel workers are usually easier to operate.

### 13.2. Measuring Lag and Pending Semantically

| Metric | Why It Is Needed |
| --- | --- |
| **Producer rate / XADD per second** | Know ingestion rate |
| **Delivery rate / XREADGROUP received** | Know delivery throughput to the group |
| **ACK rate / successful XACKs** | Know completion rate per Redis |
| **Pending count + oldest pending age** | Detect slow/dead workers or poison messages |
| **Group lag (when determinable)** | Detect undelivered new backlog |
| **Handler duration p50/p95/p99** | Spot slow processing or external bottlenecks |
| **Claim count, redelivery count** | Assess stability and recovery pressure |
| **DLQ count** | Detect malformed payloads or permanent business failures |
| **XLEN and MEMORY USAGE** | Track stream retention cost |
| **Reconnects, Redis errors, client timeouts** | Separate connection faults from processing errors |

A sustained **ACK rate** below the **delivery rate** grows pending entries, though by itself it does not pinpoint the cause—it could be business handlers, network, timeouts, or missing ACK calls. Examine pending count, idle time, and processing logs together.

### 13.3. Consumer Groups Do Not Guarantee Fairness

Redis does not distribute like a strict round-robin load balancer per tenant or user. A fast consumer can grab more entries while a slow consumer holds pending items. If cross-tenant fairness or task priority is required, consider separate streams/partitions or an application-level scheduler, understanding that this adds coordination and group-management overhead.

### 13.4. Redis Cluster and Multiple Streams

In Redis Cluster, a stream key maps to one of **16,384 hash slots**. An `XREADGROUP` call against **one stream** routes to that slot. A call reading **multiple streams at once** must obey same-slot constraints.

~~~text
jobs:{tenant-42}:high
jobs:{tenant-42}:normal
~~~

Both streams share the `tenant-42` tag, live in the same slot, and can be read together cleanly—at the cost of concentrating that tenant's load on one shard. Giving other tenants distinct tags allows load distribution. Never put every stream across the entire system under one global tag like `{all}` just to avoid `CROSSSLOT`: extra slots and primaries cannot spread load that you pinned to a single slot.

When reading multiple streams in one command, the consumer group must exist on every respective stream; a group created on stream A **does not automatically exist** on stream B.

### 13.5. Security and Message Schemas

`XREADGROUP` returns whatever payload producers wrote; Redis does not validate **`orderId`, `amount`, `tenantId`, or event types**. Handlers must verify required fields, value ranges, trusted sources, and authorization before mutating external resources. Never trust an entry blindly just because it came from Redis.

Enforce TLS, ACLs, separate producer/consumer permissions, and restrict group admin commands as needed. Avoid logging raw payloads containing tokens, personal data, or payment details. In DLQs, store only enough error context for diagnosis and apply separate retention and access controls.

## 14. Choosing the Right Mechanism for the Problem

### 14.1. How XREAD, XREADGROUP, Pub/Sub, and Lists Differ

| Mechanism | Key Characteristics | Best Suited When |
| --- | --- | --- |
| **XREAD** | Client tracks IDs; no consumer group/PEL created by XREAD | Reading a stream from a custom position with client-managed checkpoints |
| **XREADGROUP** | Group distributes entries, keeps PEL, supports XACK/claiming | Multiple workers sharing jobs with pending recovery |
| **Redis Pub/Sub** | Broadcasts to connected subscribers; no history/pending like Streams | Real-time notifications where offline misses are acceptable |
| **Redis List + BLPOP** | Simple FIFO queue; elements removed on pop | Simple cases needing no PEL, groups, IDs, or built-in replay |
| **Dedicated broker systems** | Partitioning, retention, delivery semantics vary by product | Needs evaluating throughput, durability, operations, and protocols |

You do not need Streams for every event. For transient notifications, Pub/Sub can be simpler. When you need consumer groups with pending tracking, retries/claims, and multiple independent processing groups on one stream, `XREADGROUP` provides a direct foundation.

### 14.2. Quick Decision Table for XREADGROUP

| Question | Recommended Choice | What Not to Do |
| --- | --- | --- |
| Want to process existing backlog when creating group? | **XGROUP CREATE ... 0** | Create with `$` and expect full history |
| Only want entries added after group creation? | **XGROUP CREATE ... $** | Use `0` without budgeting for backlog |
| Fetch new work for the group? | **XREADGROUP ... STREAMS key >** | Call `0` expecting all new entries |
| Re-read this consumer's own pending entries? | **XREADGROUP ... STREAMS key 0** | Call only `>` after restart |
| Take over another consumer's pending entries? | **XAUTOCLAIM / XCLAIM** | Change consumer name and expect pending to show up |
| Confirm processing finished? | **XACK** | Use `XDEL` as an equivalent to `XACK` |
| Inspect pending/consumer state? | **XPENDING**, **XINFO GROUPS/CONSUMERS** | Look only at `XLEN` and conclude zero backlog |
| Avoid polling when idle? | Finite **BLOCK** | Tight-loop `XREADGROUP` with no backoff |
| Avoid duplicate side effects? | **Idempotent handlers + dedupe/transactions** | Assume `XREADGROUP` gives exactly-once |
| Bound stream memory? | **Retention/XTRIM** evaluating lag and PEL | Trim before slow consumers finish |

### 14.3. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Every consumer in a group receives every entry." | Consumers **in the same group** split new entries; **different groups** track independent progress. |
| "`XREADGROUP` always distributes round-robin." | Assignment depends on read calls and group state, not a fixed cycle. |
| "Delivered to a consumer means finished." | Entries stay pending until `XACK` or administrative removal. |
| "If a worker dies, Redis immediately moves entries to another worker." | Requires pending recovery or claiming with a suitable idle threshold. |
| "`XREADGROUP` with `0` re-reads the entire stream." | It reads that consumer's own pending entries, not full stream history. |
| "`XACK` deletes entries from the stream." | `XACK` only removes the entry from the group's PEL; payload stays until trimmed/deleted. |
| "`XPENDING` equal to 0 means the group has no work." | Unread new entries may still wait; check lag and progress. |
| "Group lag equal to 0 means all business work is done." | Many pending items may remain; delivery differs from completion. |
| "`NOACK` still supports pending recovery normally." | `NOACK` skips creating PEL entries for newly read messages. |
| "ACK after database write guarantees exactly-once." | Crashing before ACK causes redelivery; idempotency is required. |
| "`CLAIM` proves the prior worker stopped running." | Idle time only measures lack of relevant Redis activity; the old handler may still be running. |
| "Streams sharing a group name share checkpoints automatically." | Groups are created and tracked **per stream key**, never linked automatically. |

## 15. Self-Check Questions and Real-World Scenarios

1. A stream has group **billing** with consumers A and B. If A receives an entry via `XREADGROUP` with **`>`**, will B automatically receive that same entry on the next **`>`** read?
2. Why should a worker restarting with the same consumer name read pending entries with **`0`** before waiting for new entries?
3. What is the ownership difference between **`XREADGROUP >`** and **`XREADGROUP 0`**?
4. What do `XACK` return values of 1 or 0 indicate? Does `XACK` delete the source payload?
5. A group shows **lag=0** yet **pending=10000**. Where might the issue lie?
6. A producer `XADD`ed 100 entries before creating a group with **`$`**. Why does a worker reading **`>`** not receive those 100 entries?
7. Worker A finishes writing to the database and crashes before `XACK`; worker B claims and reprocesses it. What mechanism prevents crediting an account twice?
8. Should **min-idle-time=0** be used with `XAUTOCLAIM` in production for fastest recovery? Why or why not?
9. Two groups **fulfillment** and **analytics** read the same stream. Does an ACK in `fulfillment` cause `analytics` to lose entries?
10. If a stream is trimmed and loses payloads while IDs remain in the PEL, can a worker recover the data solely from the PEL?
11. Why can two events for the same order ID finish out of order even though stream entry IDs increase monotonically?
12. Why can `COUNT 10` not be treated as a promise of getting exactly 10 entries or giving every worker equal counts?
13. In Redis Cluster, can `XREADGROUP` read two stream keys in different slots in one standard request?
14. A consumer calls `XREADGROUP BLOCK 2000`, yet the driver times out after 500 ms. What needs adjusting?
15. When should Pub/Sub be chosen over Streams consumer groups?

**Hints:** (1) normally no, the entry was newly delivered to A and is pending in the group; (2) old pending items do not appear in the `>` feed; (3) `>` delivers new work while `0` only reads that consumer's own pending entries; (4) `XACK` reports IDs removed from the PEL and does not delete stream data; (5) handlers/ACKs are slow or failing; (6) `$` places the cursor after existing entries; (7) deduplication / idempotent transactions; (8) no, it risks claiming from healthy workers still processing; (9) no, groups are independent; (10) no, the PEL mainly holds metadata; (11) concurrent processing can finish out of order; (12) `COUNT` is a per-call limit; (13) keys must share the same hash slot; (14) configure client timeouts to exceed `BLOCK`; (15) when only transient notifications are needed without history or pending tracking.

**Conclusion:** **XREADGROUP** reads Redis Streams via **consumer groups**, enabling multiple workers to share new entries and retain **pending** state to recover unacknowledged work. Use **`>`** for new entries, **`0`** to recover a consumer's own pending entries, **XPENDING/XINFO** to observe, **XCLAIM/XAUTOCLAIM** to take over stale items, and **XACK** after handlers succeed. The real value of consumer groups is not automatic exactly-once from Redis, but providing the building blocks for **monitored at-least-once processing with idempotency, backpressure, and proper retention** in multi-worker Java systems.
