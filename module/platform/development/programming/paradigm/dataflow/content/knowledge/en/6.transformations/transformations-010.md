# Deduplication and Managing Retention Scope

In a dataflow pipeline, the same data can appear multiple times because a producer retries after a timeout, a broker redelivers when a consumer restarts, or two converging branches carry the same event. If a task writing data, sending notifications, or summing metrics applies its effect on every receipt, repeated processing can cause **duplicate transactions, double emails, or wrong totals**.

**Deduplication** is the step of identifying and handling occurrences considered to be the same event or the same operation. Yet any deduplication decision requires clear answers to: *duplicate by what criterion, within what scope, and for how long?*

- **Deduplication key:** the identifier used to recognize occurrences belonging to the same event.
- **Deduplication state:** the set of keys or records stored to know which keys have already been processed.
- **Scope:** the data domain over which that state applies, such as per tenant, account, partition, time window, or system-wide.
- **Retention / TTL:** how long state remains active to recognize repeated deliveries.
- **Duplicate policy:** ignore, return the prior result, update state, or route to an inspection stream depending on business rules.

This lesson belongs to the **Transformations** chapter of the `DATAFLOW_PROGRAMMING` module. Deduplication is not merely a record filter; it is a **stateful transformation** that must be designed alongside keys, retention scope, state lifecycle, ordering, partitioning, backpressure, and recovery.

## 1. Why Can One Event Appear Multiple Times?

Suppose a producer sends payment event `EV-42` to a consumer:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Database
    P->>B: EV-42
    B->>C: EV-42
    C->>DB: Write payment
    DB-->>C: Commit succeeded
    Note over C,B: Consumer loses connection before ack
    B->>C: Redeliver EV-42
    C->>DB: Writes again if no dedup
```

Redelivery can occur even though the first processing attempt already committed successfully. The consumer cannot be certain of prior outcomes merely from missing an acknowledgement. This is common under **at-least-once** delivery models.

Common sources of duplicate records include:

1. **Producer retries:** resending on timeout or lost response.
2. **Broker redeliveries:** consumer has not acked, stopped, or disconnected.
3. **Checkpoint recovery:** system replays part of the data after a failure.
4. **Fan-out and fan-in:** two branches forward the same event to a converging node.
5. **Duplicate data sources:** files re-imported, clients resending requests, or upstream emitting the same event multiple times.
6. **Business-level duplication:** the same action created twice with different IDs.

Not every record with identical contents is a duplicate. A customer may legitimately place two identical orders; two sensors may report the same temperature at two different times. Therefore, comparing full payloads or mechanically dropping identical rows can erase valid data.

## 2. Distinguishing Transport, Event, and Business Duplicates

Before picking an algorithm, identify which kind of duplicate the node is handling.

| Duplicate Type | Signal | Example | Typical Identification |
|---|---|---|---|
| **Delivery duplicate** | Same message sent/redelivered | Broker redelivers `EV-42` | Stable message ID or event ID |
| **Event duplicate** | Two messages represent the same logical event | Producer emits same event via two paths | Source-generated `eventId` |
| **Operation duplicate** | Same business request executed again | Client retries a payment command | Request idempotency key |
| **Content duplicate** | Payloads identical under normalization rules | Two files contain the same row | Hash/fingerprint of canonicalized content |
| **Semantic duplicate** | Different IDs yet treated as same action per business rules | Two invoice requests for one order in a period | Business key and explicit window/rule |

Consider two events with the same account and amount but different IDs:

```json
{"eventId":"EV-100","accountId":"AC-7","amountMinor":50000}
{"eventId":"EV-101","accountId":"AC-7","amountMinor":50000}
```

They may be two legitimate transactions. If the requirement is preventing **retries of the same request**, use `eventId` or an idempotency key. If the requirement is "each account may receive fee X at most once per period", that is a different business rule needing a different key and window.

**Principle:** define "the same event" before writing deduplication code. A sound algorithm with the wrong key still yields wrong results.

## 3. Designing Deduplication Keys

A good deduplication key must remain stable across retries, unique within the chosen scope, and reproducible across every consumer sharing state.

Event ID example:

```text
dedupKey = tenantId + ":" + producerId + ":" + eventId
```

Include `tenantId` or `producerId` when `eventId` is unique only within a tenant or source. If `eventId` is already a globally unique UUID by contract, extra prefixes may be unnecessary.

### 3.1. Identifier-Based Keys

This is usually the best option for retries:

- The producer generates the ID once before the first send.
- Every retry preserves the exact same ID.
- The consumer stores the ID alongside processing state.
- Any two consumers handling an event must derive keys with the same rule.

Never generate a new ID on each retry; doing so prevents deduplication from recognizing two sends belong to the same operation.

### 3.2. Content-Based Keys

When the source provides no ID, compute a fingerprint over a canonicalized representation of selected fields:

```text
fingerprint = SHA-256(canonical(event fields))
```

Define `canonical(...)`: field order, encoding, numeric formatting, timestamps, nulls, Unicode, and which fields enter the hash. Hashing raw JSON directly can give different hashes for two semantically identical payloads with different key order.

A hash does not replace a business contract either. Store the fingerprint alongside key fields for verification when needed; never treat a hash as absolute proof of identical content, since collision probability remains nonzero.

### 3.3. Business Keys

For instance, only one invoice may be issued per `orderId` and `invoiceType`:

```text
dedupKey = tenantId + orderId + invoiceType
```

This key prevents two requests with different IDs from creating the same business invoice. However, it is valid only when business rules truly restrict invoices to one per scope; if an order can have multiple adjustment invoices, the key needs a version or issuance type.

| Criterion | Event ID | Content Fingerprint | Business Key |
|---|---|---|---|
| Purpose | Identify the same event | Identify equivalent payloads | Prevent repeats per business rule |
| Requires source-supplied ID | Usually yes | Not required | Requires business fields |
| Sensitive to payload changes | No, if ID stays unchanged | Yes | Depends on key fields |
| Risk of false drops | If ID is reused | If canonicalization is too broad | If business rule is misstated |
| Example | `eventId` | Hash of normalized record | `orderId + invoiceType` |

## 4. Retention Scope Determines What Counts as Duplicate

Deduplication state does not exist "everywhere" by default. It applies strictly within the scope where state is stored and shared.

```mermaid
flowchart TD
    E["Event arrives"] --> K["Build dedup key"]
    K --> S["Lookup state"]
    S --> D{"Key seen<br/>in scope?"}
    D -->|Yes| X["Skip / return prior result"]
    D -->|No| I["Atomically record key"]
    I --> P["Business processing"]
    P --> O["Emit result"]
```

Common scopes:

| Scope | Memory Scope | When Suitable | Limitations |
|---|---|---|---|
| **Single execution** | One invocation or batch | Drop duplicates within a batch | Does not detect retries in another batch |
| **Single process** | Memory of one instance | Local pipelines, short-lived data | Lost on restart; invisible to other instances |
| **Per key/partition** | One worker or state shard owning a key group | Streaming by account/order | Must ensure same key routes to right partition |
| **Per window** | Events within a time window | Drop duplicate events within a window | Outside the window, key may be accepted again |
| **Per session** | A defined activity session | Clicks, interactions, or session sequences | Requires session start/end rules |
| **System-wide** | Shared state store or constraint | Prevent duplicate operations across instances | Requires atomicity, scalability, and durability |

For example: consumer A and consumer B run on two machines, each with its own `HashSet`. If the same event reaches both, both can conclude "not seen" and process it. Per-process in-memory deduplication is **not** system-wide deduplication.

For a distributed scope to work properly, route events with the same key to the same partition/owner, or use a shared state store with atomic check-and-insert operations.

## 5. TTL, Windows, and State Lifecycle

Keeping every key since system launch makes state grow indefinitely. A policy is therefore needed to determine when keys expire.

### 5.1. TTL (Time To Live)

TTL specifies how long a key is remembered. For example, a system retains idempotency keys for 24 hours; retries of the same request within that window are recognized as already processed. After the TTL, the same key may be accepted again unless another durable constraint exists.

Choose the TTL reference clock:

- **Processing-time TTL:** measured from when the consumer receives/records the event.
- **Event-time retention:** based on when the event occurred.
- **Business horizon:** e.g., idempotency keys kept through the retry period or an order's lifecycle.

Never pick a TTL shorter than the window during which producers/brokers can redeliver data if the goal is preventing all valid retries.

### 5.2. Windowed Deduplication

In event streams, deduplication may apply only within a window:

```text
dedupKey = (accountId, eventId, eventTimeWindow)
```

Or use `eventId` as key and retain it until the window qualifies to close. Distinguish **tumbling**, **sliding**, and **session** windows; they define different data scopes.

### 5.3. Watermarks and Late Events

In event-time processing, a watermark is a progress signal the engine uses to judge when a time region is relatively complete. It does not prove no later-arriving event will ever appear.

For example, state for window `10:00–10:05` may be purged once the watermark passes `10:05` plus allowed lateness. If an event belonging to that window arrives after state cleanup, the engine may no longer recognize it as duplicate. Policy must specify: drop late events, update results, route to side output, or accept duplicate risk.

```mermaid
flowchart LR
    A["Event in 10:00–10:05"] --> W["Window state"]
    W --> M["Hold dedup keys"]
    M --> T["Watermark passes end + lateness"]
    T --> C["Close window and purge state"]
```

### 5.4. TTL Is Not Always a Window

TTL can slide per key (each key has its own expiration time), whereas a window groups multiple events under shared time boundaries. Purging state by processing-time TTL also differs from purging by event-time watermarks. Pick the mechanism based on data semantics, not merely library convenience.

## 6. Memory, State Bounds, and Eviction

State must be bounded by one or more criteria:

- **TTL:** delete expired keys.
- **Maximum entry count:** cap stored key count.
- **Maximum bytes:** cap estimated or measured total size.
- **Window/partition lifecycle:** clean up per data lifecycle.
- **Backpressure:** slow down when state or queues approach capacity.
- **Durable store:** store state in durable storage when survival across restarts is needed.

For example, with 500 new events per second and a 10-minute retention per key:

```text
Approximate retained keys:
500 events/s × 600 s = 300,000 keys
```

If each entry averages 100 bytes of overhead (an illustrative assumption), state needs roughly 30 MB—excluding key strings, object headers, hash table capacity, allocator overhead, and auxiliary fields. In the JVM, actual footprint can be considerably larger.

**LRU eviction** bounds entry count by removing the least recently accessed entry. However, LRU can evict an idempotency key still within the retry window; a later retry would then be reprocessed. If correctness demands keeping keys for at least 24 hours, memory-pressure eviction must never silently shorten that retention. When capacity runs low, apply explicit policies: backpressure, spilling to durable storage, rejecting load, or alerting operations.

### How Can a Bloom Filter Help?

A Bloom filter is a probabilistic structure for membership checks:

- **Definitely not present** can bypass main state lookups in some designs.
- **Possibly present** may be a false positive; check the exact store if valid events must not be falsely dropped.

Bloom filters can save lookup cost, yet should never serve as the sole decision maker for exact deduplication when false positives would drop valid transactions. Nor do Bloom filters provide TTL, distributed state, or atomicity on their own.

## 7. Checking and Recording Keys Must Be Atomic

A common race bug:

```text
Consumer A: check key EV-42 → absent
Consumer B: check key EV-42 → absent
Consumer A: process and write
Consumer B: process and write
```

If "check then insert" is non-atomic, two workers can process the same key simultaneously. Use a primitive ensuring **only one side wins**:

- `putIfAbsent` or compare-and-set in the state store.
- Unique constraint on the idempotency key column in a database.
- Transaction combining key insertion and result write.
- Partition ownership ensuring one worker handles a key at a time, with recovery mechanisms when ownership changes.

Even with atomic key claiming, decide **when to mark an item processed**. If you record the key first and crash before business work finishes, retries may be dropped without committing results. If you mark after processing yet crash after commit before writing the key, retries can duplicate effects.

A strong design often persists **the idempotency key and business result in the same transaction** or uses an idempotent sink. Do not split them into two uncoordinated operations without recovery and expect deduplication to close the failure gap.

## 8. Deduplication Differs from Idempotency and Exactly-Once

These three concepts are related yet not synonymous:

| Concept | Question | Role |
|---|---|---|
| **Deduplication** | Have we seen this event/key in this scope? | Identify or drop repeated occurrences |
| **Idempotency** | Does calling the same operation multiple times yield the same final state as calling it once? | Makes retries safe |
| **Exactly-once effect** | Is the business effect applied once within the defined scope? | End outcome coordinating delivery, state, and sink |

An idempotent operation can safely re-run without dropping messages: for example, setting order status to `PAID` rather than adding an amount on each receipt. Conversely, deduplication drops duplicate messages by key, yet if the key is wrong or TTL expired, effects can still repeat.

You cannot claim **end-to-end exactly-once** merely because a broker supports exactly-once in one segment or a stream processor uses checkpoints. Inspect the entire path: source, offsets/checkpoints, state stores, sink transactions, external APIs, and recovery. Sending an email via an external service, for instance, typically cannot join the same transaction as a stream processor's checkpoint.

## 9. Java 17 Example: Local Deduplication with TTL and Entry Cap

The following example illustrates a deduplicator inside **one JVM**. It tracks keys in insertion order, evicts TTL-expired keys, and caps entry count. `accept` is synchronized so checking and inserting are atomic within this instance.

```java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

public class DedupStateDemo {
    static final class Deduplicator {
        private final long ttlNanos;
        private final int maxEntries;
        private final Map<String, Long> seenAtNanos =
                new LinkedHashMap<>();

        Deduplicator(long ttlNanos, int maxEntries) {
            if (ttlNanos <= 0 || maxEntries <= 0) {
                throw new IllegalArgumentException("TTL and capacity must be positive");
            }
            this.ttlNanos = ttlNanos;
            this.maxEntries = maxEntries;
        }

        // true: new key accepted; false: key already seen within scope.
        synchronized boolean accept(String key, long nowNanos) {
            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException("Empty dedup key");
            }

            // Purge TTL-expired keys.
            Iterator<Map.Entry<String, Long>> iterator =
                    seenAtNanos.entrySet().iterator();
            while (iterator.hasNext()) {
                Map.Entry<String, Long> entry = iterator.next();
                if (nowNanos - entry.getValue() >= ttlNanos) {
                    iterator.remove();
                }
            }

            if (seenAtNanos.containsKey(key)) {
                return false;
            }

            seenAtNanos.put(key, nowNanos);

            // Bound state: remove earliest-inserted key.
            while (seenAtNanos.size() > maxEntries) {
                Iterator<String> keys = seenAtNanos.keySet().iterator();
                keys.next();
                keys.remove();
            }
            return true;
        }

        synchronized int size() {
            return seenAtNanos.size();
        }
    }

    public static void main(String[] args) {
        long second = 1_000_000_000L;
        Deduplicator dedup = new Deduplicator(
                10 * second, // 10-second TTL for demo
                3            // Max 3 keys
        );

        System.out.println(dedup.accept("tenant-1:EV-42", 0));
        System.out.println(dedup.accept("tenant-1:EV-42", second));
        System.out.println(dedup.accept("tenant-1:EV-43", 2 * second));
        System.out.println(dedup.accept("tenant-1:EV-44", 3 * second));
        System.out.println("Key count: " + dedup.size());
        System.out.println(dedup.accept("tenant-1:EV-45", 4 * second));
        System.out.println("Key count after eviction: " + dedup.size());
        System.out.println(dedup.accept("tenant-1:EV-42", 11 * second));
    }
}
```

Save as `DedupStateDemo.java`, run `javac DedupStateDemo.java` and `java DedupStateDemo` (Java 17 or later). Sample output:

```text
true
false
true
true
Key count: 3
true
Key count after eviction: 3
true
```

**Explanation of output:**

- First `EV-42` is accepted; the second within TTL is detected as duplicate.
- `EV-43` and `EV-44` are new keys.
- Adding `EV-45` hits capacity 3, forcing removal of the oldest key; here `EV-42` is evicted prior to TTL expiration.
- At second 11, `EV-42` is accepted again because its state was evicted/expired.

**Important limitations:** this illustrates local state, not distributed deduplication. On JVM restart, the map is lost; other instances cannot see keys; eviction can let an old retry be reprocessed. The example uses `nowNanos` to demonstrate monotonic-time TTL; real applications can pass `System.nanoTime()` for elapsed intervals rather than wall-clock time which can jump. Scanning the whole map on every call is O(n), fine for a small demo yet needing specialized expiry structures for large state.

If idempotency must survive restarts and multiple workers, use a durable state store or database with unique keys/transactions, and set retention longer than the retry window you must guard.

## 10. Deduplication in Distributed Pipelines

A typical pipeline:

```mermaid
flowchart LR
    S["Event source"] --> P["Partition by key"]
    P --> D["Dedup state"]
    D -->|New| W["Business processing"]
    D -->|Seen| X["Skip / return prior result"]
    W --> T["Transactional / idempotent sink"]
```

### Keyed Partitioning

If all events with the same `accountId` must hit the same worker, partitioning by `accountId` keeps per-account state local. However, if the dedup key is a global `eventId` and the same event can arrive from different partitions, partitioning by `accountId` works only if every copy carries the same account key. Validate missing/bad keys before partitioning.

### State Store and Checkpoints

In stream processors, dedup state can be stored by key and restored from checkpoints. On restore, the engine coordinates source offsets with state to avoid gaps or out-of-contract duplicate processing. Checkpoints alone do not protect external side effects if the sink neither joins transactions nor is idempotent.

### Multiple Copies of the Same Key

If two partitions/workers can receive the same key, you need global synchronization or ownership-based routing. A `ConcurrentHashMap` per worker does not prevent races across machines. Database unique constraints or conditional writes in a shared store are simple ways to create an atomic winner, though throughput and hot-key contention must be evaluated.

### Errors and Dead-Lettering

Not every duplicate message should be dropped silently. If the same `eventId` arrives with a **different payload**, that may signal a producer bug or ID collision. Store a fingerprint or critical fields to detect **same key, different payload**, and route to alerts/quarantine instead of treating it as a benign retry.

## 11. Selecting Policies by Pipeline Type

| Scenario | Suggested Key/Scope | Retention | Handling Duplicates |
|---|---|---|---|
| Payment creation API retry | Idempotency key per tenant + request | Across retry window and business policy | Return stored response |
| Broker event redelivery | Event ID per source/tenant | At least redelivery/replay window | Skip duplicate effect, ack per contract |
| Periodic file import | File ID + row ID or business key | Across supported import history | Skip imported rows or report conflict |
| Potentially repeated telemetry | Device ID + sequence/event ID | Across retention and lateness window | Drop duplicates in scope |
| Once per day per account | Account ID + business date + action type | Across business window | Return result / mark executed |
| Fan-in from multiple branches | Stable event ID across branches | Across convergence lifecycle | Process once after join |
| Session analytics | Session ID + event ID | Until session/window expires and allowed lateness ends | Drop duplicate events within session |

Do not copy one TTL setting across every pipeline. API retries may span hours, whereas data-lake replays can re-emit months of data. If an action must be prevented permanently, a short-lived cache TTL is insufficient; enforce durable constraints where business results are stored.

## 12. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Hashing full payload as default key | Falsely drops two valid events with same contents | Choose event ID or business key per requirements |
| Producer generates a new ID per retry | Cannot recognize the same request | Keep idempotency key across all attempts |
| State kept only in worker memory | Two workers process the same event | Partition properly or use shared state store |
| Non-atomic check-then-insert | Race condition, concurrent duplicate processing | CAS, `putIfAbsent`, unique constraint, or transaction |
| TTL shorter than retry/replay horizon | Late duplicate treated as new | Size retention for replay sources and business rules |
| Silent cache eviction when full | Loses ability to detect active keys | Backpressure, durable state, alerts, capacity planning |
| Cleaning state by processing time for event-time logic | Mishandles late-arriving events | Explicit windows/watermarks and allowed lateness |
| Marking key before business commit | Failed events get skipped forever | Transactional state or pending/recovery statuses |
| Persisting business state without key | Retries can repeat side effects | Same transaction or idempotent sink |
| Silently ignoring same key with different payload | Masks producer ID collisions | Store fingerprint, alert/quarantine |
| Using Bloom filter as final decision | False positives drop valid events | Use as prefilter backed by exact store |

## 13. Process for Designing a Deduplication Node

Before implementing, answer in order:

1. **What unit is deduplicated?** Delivery, event, request, content record, or business action?
2. **Which key represents the event?** Who generates it; is it unique per tenant/source or globally?
3. **Where is the scope?** Batch, process, key/partition, window, session, or system-wide?
4. **How long is state retained?** Processing-time TTL, event-time retention, or business horizon?
5. **How is state bounded?** Key count, bytes, TTL, partitions, spill-to-disk, and backpressure?
6. **Is check-and-set atomic?** Could two workers receiving the key both win?
7. **When is success recorded?** Before or after commit? How is the gap between them recovered?
8. **What if same key has different payload?** Ignore, update, report conflict, or quarantine?
9. **What happens on replay or restart?** Is state restored alongside offsets/checkpoints?
10. **How is it observed?** Duplicate rate, key conflicts, state size, evictions, TTL expirations, late events, and retry counts.

Treat a deduplication node as a **stateful transformation** with input/output contracts and a state lifecycle, rather than an arbitrary `filter(event -> seen.add(id))` dropped between two stages.

## 14. Applied Exercise

A money-transfer pipeline has these traits:

- Producers retry the same request for up to 48 hours when no response is received.
- Events contain `tenantId`, `requestId`, `accountId`, `amount`, and `occurredAt`.
- Consumers run across 4 instances.
- Some events may be replayed from the broker after checkpoint restore.
- Same `requestId` with a different payload is considered a critical error.

**Questions:**

1. Which deduplication key fits if `requestId` is unique only within a tenant?
2. Should dedup state reside in each instance's memory or in a shared mechanism?
3. Does a 1-hour TTL satisfy 48-hour retries?
4. If two instances receive the same key for the first time simultaneously, what ensures only one executes the transfer?
5. If the key already exists with a different payload hash, what should happen?
6. Why is a broker/stream-processor checkpoint insufficient to claim the transfer side effect happened exactly once?

**Suggested answers:**

1. `tenantId + requestId`, since request IDs are unique only per tenant.
2. Use shared state or partitioning with strict ownership; per-instance local memory fails when the same key reaches different instances or across restarts.
3. No. TTL must cover at least the 48-hour retry window plus any supported replay latency per policy.
4. Unique constraint or conditional insert/transaction on the idempotency key; checking and claiming must be atomic.
5. Report a conflict, write audit/quarantine, and investigate the producer; do not treat it as a valid retry.
6. Checkpoints manage progress/state only within the engine's scope. Transfer execution at the sink must participate in a transaction or use idempotency/reconciliation to guard against duplicate effects.

### Key Takeaways

**Deduplication depends on key, scope, and retention duration.** Pick keys reflecting the true meaning of "same event"; pick scope covering all workers that may see duplicates; size TTL for retries, replays, and business horizons. Bound state without silently breaking retention, make check-and-set atomic, and guard side effects with transactions or idempotency. Only when these pieces align with delivery, checkpoints, and sinks can a pipeline handle duplicates safely.
