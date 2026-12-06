# Trade-Offs Between Memory and Duplicate-Detection Scope

> **Chapter:** Deduplication  
> **Module:** DATA_PROCESSING  
> **Focus:** Choosing how much state to retain to detect duplicate events, defining the time range and scope over which deduplication remains valid, and specifying how to handle replays that exceed retention capacity.

## Learning Objectives

After this lesson, you can:

1. Explain why **deduplication** requires remembering seen keys and why state can grow with data volume.
2. Distinguish **exact full-dataset deduplication**, **time/TTL-bounded**, **window-based**, **version/checkpoint-based**, and **probabilistic structures** such as Bloom filters.
3. Estimate memory footprint from **unique-key arrival rate**, **retention duration**, key size, and data-structure overhead.
4. Identify trade-offs involving **late duplicates**, false positives, false negatives relative to promised scope, conflict traceability, and failure recovery.
5. Write a **Java 17 example using Collections and the Stream API** comparing unbounded batch memory against bounded TTL state.
6. Propose contracts and tests for batch, streaming, and distributed processing considering durable state, windows, backpressure, retries, sinks, and correctness.

## 1. Deduplication Is More Than Calling `distinct()`

In **DATA_PROCESSING**, events can be read from files, APIs, or brokers and pass through **normalization, filtering, transformation, joins, grouping, and aggregation**. In practice, an event can appear multiple times because:

- Producers retry when they fail to receive an acknowledgment.
- Consumers restart and reread the same offset or data segment.
- Historical batches are re-imported during backfills.
- Sources have multiple delivery paths causing the same record to appear across branches.
- Systems use **at-least-once** delivery, accepting replays to reduce data-loss risk.

For example, a sales source emits event `E-01` worth **10,000 VND** twice. If a pipeline computes revenue by summing every record:

\[
\text{doanhThu}=10000+10000=20000\ \text{VND}
\]

Whereas there was only **one sale event**, so the right total is **10,000 VND**.

To tell whether the second delivery is a replay, the pipeline must remember at least the **identifying keys of already-processed events**. The longer the horizon over which you want to catch replays, the **more state** you must retain—unless you leverage another data source or target capable of durable duplicate checking.

**Core message:** You cannot ask only *“How do we filter duplicates fastest?”*. You must also ask: *“Within what scope do we want to detect duplicates, for how long, at what error probability, and what must be proved on restart?”*

## 2. You Must Define What “Duplicate” Means

Two records identical in bytes are not necessarily the same event; conversely, a replayed event can carry a different `receivedAt` while its business meaning remains unchanged.

| Case | Example | Should It Be Treated as a Duplicate? |
| --- | --- | --- |
| Verbatim replay | Same `eventId`, same business payload | **Yes**, if the contract guarantees stable IDs |
| Same ID, different receive time | `E-01` received at 10:00 and 10:03 | **Potentially yes**, if `receivedAt` is merely delivery metadata |
| Same ID, different amount | `E-01` is 10,000 then 15,000 VND | **Conflict or amendment**, do not treat automatically as a normal replay |
| Two events with equal amounts | `E-01` and `E-02` both 10,000 VND | **No**, if they are two independent transactions |
| Matching ID across two sources | WEB `E-01` and STORE `E-01` | Depends on the ID's namespace |
| Same order, different line items | `orderId=O-01`, two distinct `eventId`s | Never drop merely because `orderId` matches |

A deduplication contract must specify:

1. **Unit:** delivery attempt, event, order, or versioned update?
2. **Dedup key:** `eventId`, `(source,eventId)`, or `(entityId,version)`.
3. **Normalization:** whitespace trimming, case sensitivity?
4. **Uniqueness scope:** within a file, batch, partition, day, window, or system-wide?
5. **Replay equivalence:** which fields determine matching business payload?
6. **Conflicts:** how are matching keys with differing payloads handled?
7. **Key retention duration:** how long are keys kept, and what is guaranteed after expiration?

In this lesson, the primary example uses composite key **`(source,eventId)`**. If an event arrives again with the same key and business value, it is a replay. If the key matches yet the amount differs, record **`CONFLICT`** rather than picking first or last as a generic business rule.

## 3. Why Detection Scope Dictates Memory Footprint

Suppose a source emits events over time:

~~~text
10:00:00  E-01 (new)
10:00:01  E-02 (new)
10:00:02  E-01 (early replay)
10:00:04  E-03 (new)
10:00:06  E-01 (late replay)
~~~

To recognize `E-01` at second 6 as a duplicate, the system must still retain enough info about `E-01` or be able to check a durable store that knows the event was already applied.

| Scope | State Retained | When Can a Replay Be Mistaken for New? |
| --- | --- | --- |
| **Entire finite batch** | Keys of all unique events in the batch | Across batches unless shared state is stored |
| **Entire history** | Keys or durable proof of every processed event | When state data is lost or no longer queryable |
| **TTL from first sighting** | Keys still inside retention window | After TTL expires |
| **Event-time window** | Keys tied to window, state, and lateness policy | When the window closes or state is purged |
| **Entity/version** | Latest version, version set, or history per contract | When an older version falls outside remembered scope |
| **Probabilistic (Bloom filter)** | Bit array and hash parameters | Can report “seen” even when key never existed |

No single option is best in every scenario. Keeping keys forever can consume huge RAM or disk. Expiring early reduces cost at the expense of narrowing **replay-detection guarantees**.

### 3.1. State Grows With Unique Keys, Not Merely Total Records

For an exact deduplicator built on `HashSet<Key>` or `HashMap<Key,Payload>`, in-memory state depends on the number of **distinct keys currently retained**:

\[
M \approx N_{\text{keys-retained}}\times B_{\text{per-key}}
     + M_{\text{index/overhead}}
\]

Where:

- \(N_{\text{keys-retained}}\): number of distinct keys currently held;
- \(B_{\text{per-key}}\): bytes needed for the key, value/fingerprint, and associated objects;
- \(M_{\text{index/overhead}}\): overhead from hash tables, arrays, allocator, GC, and metadata.

If new unique keys arrive at a steady rate of \(r\) keys/second and each key is retained for \(T\) seconds, the **steady-state estimate** is:

\[
N_{\text{keys-retained}}\approx rT
\]

This estimate assumes keys stay for roughly TTL \(T\), arrival rates are relatively steady without burst pileups, and cleanup keeps pace. When traffic fluctuates sharply, use load percentiles or simulation rather than averages alone.

### 3.2. Memory Budget Example

Suppose:

- Average **50,000 new keys/second**.
- Retention duration **10 minutes = 600 seconds**.
- Rough estimate **80 bytes/key**, covering key and metadata under an **assumed implementation**, not a fixed Java size.

Then:

\[
N\approx 50000\times600=30000000\ \text{keys}
\]

\[
M\approx 30000000\times80=2400000000\ \text{bytes}
 \approx 2.4\ \text{GB}
\]

This is only a **first estimate**, before adding buffers, temporary objects, GC headroom, watermarks, checkpoints, replicas, and other stages. If the heap ceiling is 2 GB, holding state like this **is infeasible** without changing TTL, storage layout, partitioning, or offloading part of the state elsewhere.

**Do not treat 80 bytes as a universal law.** Actual sizes of `HashSet`, `HashMap`, `String`, key objects, and buckets depend on JDK/JVM, compressed oops, string lengths, load factor, and object allocation patterns. Benchmark against real workloads and data structures.

## 4. Exact Deduplication With `Set` and `Map`

### 4.1. When Is `HashSet` Enough?

When you only need to know whether a key has appeared:

~~~java
Set<String> seen = new HashSet<>();
for (String eventId : ids) {
    if (seen.add(eventId)) {
        // First time seeing key within the seen set scope.
    } else {
        // Key already exists within the seen set scope.
    }
}
~~~

`Set.add` returns `true` when adding a new element. On finite batch data, this performs exact deduplication **according to the key's `equals/hashCode` implementation**.

However:

- `Set` remembers only **keys**, not distinguishing **verbatim replays** from **same ID with conflicting payload**.
- Storing only `eventId` can mistakenly merge colliding IDs across sources.
- Creating a fresh `Set` per batch misses replays in **other batches**.
- If in-memory state vanishes on restart, dedup cannot be considered crash-durable.
- On unbounded streams, a `Set` retaining every key grows continuously unless evicted or persisted externally.

### 4.2. `Map<Key,Payload>` Enables Conflict Checking

When distinguishing **duplicates** from **conflicts**, store enough information to compare:

~~~java
record EventKey(String source, String eventId) {}
record BusinessPayload(long amountVnd) {}

Map<EventKey, BusinessPayload> seen = new HashMap<>();

EventKey key = new EventKey("POS", "E-01");
BusinessPayload value = new BusinessPayload(10_000);
BusinessPayload first = seen.putIfAbsent(key, value);

if (first == null) {
    // NEW.
} else if (first.equals(value)) {
    // DUPLICATE.
} else {
    // CONFLICT: same key yet differing business content.
}
~~~

Here **identifying key** and **business content** are separate concepts. If you store only a short payload fingerprint to save memory, factor in **hash collision probability** and acceptable error tolerance. For financial data requiring exact conflict detection, relying solely on collision-prone fingerprints is not an absolute guarantee.

### 4.3. `Stream.distinct()` Does Not Solve Every Problem

~~~java
List<Event> deduped = events.stream()
    .distinct()
    .toList();
~~~

`distinct()` relies on `equals()`/`hashCode()` of **the entire object**; for a Java `record`, every component participates via the auto-generated definition. If the record includes `receivedAt`, a replayed event arriving at two different timestamps can evaluate as **not equal**.

Additionally, `distinct()` on a stateful stream must remember encountered elements; it provides no built-in TTL, checkpoints, per-ID conflict handling, or cross-job dedup. In any data pipeline, define **keys and scope** before choosing an API.

## 5. Bounding Memory With TTL: What You Gain and What You Lose

**TTL (Time To Live)** sets an expiration horizon for seen keys. For example, retain keys for **5 seconds from first sighting**:

~~~mermaid
flowchart TD
    A["New event arrives"] --> B["Evict TTL-expired state"]
    B --> C{"Key still in state?"}
    C -->|No| D["NEW: record key + firstSeen"]
    C -->|Yes| E{"Equivalent payload?"}
    E -->|Yes| F["DUPLICATE: do not reapply"]
    E -->|No| G["CONFLICT: quarantine"]
    D --> H["Allow into business processing"]
~~~

### 5.1. Two Common TTL Semantics

| Policy | Expiration Calculation | Consequence |
| --- | --- | --- |
| **Fixed TTL from first sighting** | `expiresAt = firstSeenAt + TTL` | Replays do not extend lifetime; arrivals after TTL may be treated as new |
| **Sliding TTL from last sighting** | Renewed each time key is seen again | Useful to keep active keys remembered, yet continuous replays can keep state alive indefinitely |

Do not let a library or store implicitly pick TTL renewal semantics. On the exact same input, both policies can yield **different outcomes**. If TTL refreshes on replays, the \(rT\) memory formula can underestimate usage because some keys live much longer.

### 5.2. What Happens to a Replay Beyond TTL?

Suppose key `E-01` is recorded at `10:00:00` with a fixed 5-second TTL:

| Receive Time | State of E-01 | Classification |
| --- | --- | --- |
| `10:00:00` | Absent | `NEW` |
| `10:00:02` | Still in state | `DUPLICATE` |
| `10:00:05` | **Expires right at the 5-second mark** | Potentially `NEW` without another protection layer |
| `10:00:06` | Expired | Potentially `NEW` |

With a 5-second TTL, the pipeline **cannot guarantee 24-hour deduplication** using that state table alone.

To preserve long-term correctness when crediting funds or deducting inventory, pair a short processing-layer TTL with a **unique key / idempotency constraint at the sink**, a durable history store, or versioned state updates. In-memory TTL cuts frequent lookups yet is not the sole defense.

### 5.3. Which Clock Drives TTL?

| Basis | Meaning | Caveats |
| --- | --- | --- |
| **Processing/observed time** | Key age measured from when the system saw and recorded it | Depends on run timing/recovery; requires rules for clock shifts |
| **Event time** | State tied to event timestamp and business windows | Needs watermarks, lateness, and out-of-order rules |
| **Source offset/version** | Retained up to a source progress marker or version | Does not directly map to a minute-based TTL |

Event-time windowed deduplication needs to know **which window an event belongs to**, how far watermarks have progressed, and whether late data is still accepted. **Watermarks do not prove all old events have arrived.** Dropping state at window closure while replays are still accepted requires supplemental correction/reconciliation.

### 5.4. Which Assumptions Guide TTL Selection?

Do not choose TTL merely because “RAM is getting full.” Determine:

1. What is the maximum duration producer retries can span?
2. From how old a checkpoint can consumers replay after an outage?
3. Can batch backfills reintroduce historical data?
4. Can late events or multi-hour backlogs occur?
5. Is there durable sink/idempotency protection downstream?
6. If a post-TTL replay is treated as `NEW`, what is the business consequence?

A TTL shorter than the **actual replay horizon** can still be useful if the contract states its scope clearly and **another safe reconciliation layer** exists. Otherwise outputs risk double counting.

## 6. Using Probabilistic Structures to Save Memory

Another approach uses **probabilistic filters**, classically a **Bloom filter**. A Bloom filter represents a set of keys using a bit array and multiple hash functions.

### 6.1. What Question Does a Bloom Filter Answer?

A standard Bloom filter returns two kinds of answers:

- **Definitely not present**, provided the filter is built and maintained properly.
- **Possibly present**: the key may genuinely exist **or it may be a false positive**.

In a standard Bloom filter **without element deletion**, when keys are inserted properly:

- There are no false negatives for inserted keys, under the structure's technical assumptions.
- There can be **false positives**: an uninserted key is reported as “possibly present.”
- It stores no business payload, so it cannot separate **exact duplicates** from **same-key conflicts**.
- You cannot delete an individual key by arbitrarily clearing bits, because other keys may share those bits.

If you use “possibly present” to **drop a transaction outright**, a false positive loses a legitimate transaction. Thus **a Bloom filter cannot directly replace exact deduplication** when business rules forbid dropping new events.

### 6.2. How Much Memory Does a Bloom Filter Save?

For \(n\) expected keys and target false-positive probability \(p\), the approximate optimal bit count is:

\[
m \approx -\frac{n\ln p}{(\ln 2)^2}
\]

Approximate optimal number of hash functions:

\[
k \approx \frac{m}{n}\ln 2
\]

For example, **1,000,000 keys**, **1%** false-positive target:

- \(m \approx 9.59\) million bits, about **1.20 MB** for the bit array (decimal MB).
- \(k \approx 6.64\), typically rounded to **7 hash positions**.

This is the theoretical **bit array size**, excluding metadata, hashing work, synchronization, partitioning, and implementation overhead. If actual keys far exceed the designed \(n\), false positives climb steeply.

**Common safe pattern:** use a Bloom filter as a **preliminary check**:

~~~text
If Bloom says "definitely not seen":
    can take an appropriate fast path,
    yet still must record the key in the exact store/sink per contract
If Bloom says "possibly seen":
    recheck against the exact key store or unique-constraint sink
    before deciding DUPLICATE, CONFLICT, or NEW
~~~

When strict idempotency is required, **the exact verification step** remains the final authority. Even skipping exact checks on a Bloom-negative branch must account for race conditions and transactions: two workers could concurrently see “not present” and both write unless the sink enforces atomic checks.

### 6.3. Comparing State-Reduction Strategies

| Strategy | Memory Cost | Detection Guarantee | Limitations |
| --- | --- | --- | --- |
| Unexpired `HashSet/HashMap` | Grows with all keys ever seen | Exact while state survives | Unbounded on infinite streams |
| `HashMap` + TTL | Roughly keys inside TTL horizon | Exact **within TTL horizon** if state intact | Replays after TTL can slip through |
| Durable disk/DB state | Relieves heap pressure, adds I/O and storage cost | Depends on durability, transactions, retention, keys | Latency, disk, compaction, operations |
| Bloom filter | Very low bits/key | Can emit false positives | Never treat “possibly present” as certain duplicate |
| Counting Bloom / deletable filters | Adds counter/metadata overhead | Depends on structure, design, load limits | Counter overflow, erroneous deletions, or false positives if misused |
| Unique-key / idempotent sink | Shifts cost to sink layer | Blocks duplicate writes per sink key/scope | Must handle concurrency, versions, conflicts, and post-commit errors |

No data structure turns infinite exact deduplication into **needing zero state storage or verification anywhere**.

## 7. Java 17: Comparing Full-Batch Dedup vs. 5-Second TTL Dedup

The example below intentionally runs the same event sequence through both to show the **correctness trade-off** when bounding retention:

- **ExactDeduper:** retains every key seen throughout the batch.
- **TtlDeduper:** uses a `LinkedHashMap` retaining keys for at most **5 seconds from first sighting**, evicting expired entries before evaluating new records.
- Both distinguish `NEW`, `DUPLICATE`, and `CONFLICT`.
- Monetary totals sum only events classified as `NEW` to illustrate the impact of post-TTL replays.

**Assumptions:** inputs are already decoded/parsed/validated; `source` and `eventId` are non-blank, `amountVnd` is positive; `receivedAt` in the example is a **monotonic observation clock supplied for testing**, not event time; records are traversed in non-decreasing observation order.

### 7.1. Event Sequence

| Delivery | Offset From Start | `eventId` | Amount | Meaning |
| ---: | ---: | --- | ---: | --- |
| 1 | 0 seconds | E-01 | 10,000 VND | New event |
| 2 | 1 second | E-02 | 20,000 VND | New event |
| 3 | 2 seconds | E-01 | 10,000 VND | Early replay, inside TTL |
| 4 | 3 seconds | E-02 | 25,000 VND | **Conflict**: same ID, different amount |
| 5 | 4 seconds | E-03 | 30,000 VND | New event |
| 6 | 6 seconds | E-01 | 10,000 VND | Late replay, past TTL from first sighting |

Expected results:

| Metric | Retain Keys for Full Batch | 5-Second TTL |
| --- | ---: | ---: |
| Deliveries | 6 | 6 |
| `NEW` | 3 | **4** |
| `DUPLICATE` | **2** | 1 |
| `CONFLICT` | 1 | 1 |
| Total if summing only `NEW` | **60,000 VND** | **70,000 VND** |
| Keys still remembered at end | 3 | 2 |

**A 5-second TTL is not “algorithmically broken” when it classifies E-01 at second 6 as a new key:** it enforces the **defined retention scope**. Yet if business rules demand accurate full-batch revenue, relying on that TTL **alone** fails the contract.

### 7.2. Complete Program

Save as **DedupMemoryTradeoffDemo.java**, requires **Java 17 or newer**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class DedupMemoryTradeoffDemo {
    record Event(
        String source, String eventId,
        long amountVnd, Instant receivedAt
    ) {}

    record Key(String source, String eventId) {}
    record Remembered(long amountVnd, Instant firstSeenAt) {}

    enum Decision { NEW, DUPLICATE, CONFLICT }

    static Key key(Event event) {
        if (event == null || event.source() == null
            || event.source().isBlank()
            || event.eventId() == null || event.eventId().isBlank()
            || event.amountVnd() <= 0 || event.receivedAt() == null) {
            throw new IllegalArgumentException("INVALID_EVENT");
        }
        return new Key(event.source(), event.eventId());
    }

    // Exact within a single batch scope, never evicts keys.
    static final class ExactDeduper {
        private final Map<Key, Long> firstAmounts = new HashMap<>();

        Decision classify(Event event) {
            Long first = firstAmounts.putIfAbsent(
                key(event), event.amountVnd());
            if (first == null) return Decision.NEW;
            return first.longValue() == event.amountVnd()
                ? Decision.DUPLICATE
                : Decision.CONFLICT;
        }

        int stateKeys() {
            return firstAmounts.size();
        }
    }

    // Fixed TTL from firstSeen; traverses in non-decreasing observed/received time.
    static final class TtlDeduper {
        private final Duration ttl;
        private final LinkedHashMap<Key, Remembered> state =
            new LinkedHashMap<>(); // insertion order, not access-order
        private Instant lastObserved;

        TtlDeduper(Duration ttl) {
            if (ttl.isZero() || ttl.isNegative()) {
                throw new IllegalArgumentException("TTL_MUST_BE_POSITIVE");
            }
            this.ttl = ttl;
        }

        Decision classify(Event event) {
            Key k = key(event);
            if (lastObserved != null
                && event.receivedAt().isBefore(lastObserved)) {
                throw new IllegalArgumentException(
                    "RECEIVED_TIME_NOT_MONOTONIC");
            }
            lastObserved = event.receivedAt();
            evictExpired(event.receivedAt());

            Remembered first = state.get(k);
            if (first == null) {
                state.put(k, new Remembered(
                    event.amountVnd(), event.receivedAt()));
                return Decision.NEW;
            }
            return first.amountVnd() == event.amountVnd()
                ? Decision.DUPLICATE
                : Decision.CONFLICT;
        }

        private void evictExpired(Instant now) {
            Iterator<Map.Entry<Key, Remembered>> it =
                state.entrySet().iterator();
            while (it.hasNext()) {
                Remembered first = it.next().getValue();
                Duration age = Duration.between(
                    first.firstSeenAt(), now);
                if (age.compareTo(ttl) >= 0) {
                    it.remove();
                } else {
                    // State is ordered by insertion time.
                    // When observed time is non-decreasing, later keys are newer.
                    break;
                }
            }
        }

        int stateKeys() {
            return state.size();
        }
    }

    static final class Counts {
        int accepted;
        int duplicates;
        int conflicts;
        long totalVnd;

        void add(Decision decision, Event event) {
            switch (decision) {
                case NEW -> {
                    accepted++;
                    totalVnd = Math.addExact(
                        totalVnd, event.amountVnd());
                }
                case DUPLICATE -> duplicates++;
                case CONFLICT -> conflicts++;
            }
        }

        int totalDecisions() {
            return accepted + duplicates + conflicts;
        }
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-01T10:00:00Z");
        List<Event> events = List.of(
            new Event("POS", "E-01", 10_000, t0),
            new Event("POS", "E-02", 20_000, t0.plusSeconds(1)),
            new Event("POS", "E-01", 10_000, t0.plusSeconds(2)),
            new Event("POS", "E-02", 25_000, t0.plusSeconds(3)),
            new Event("POS", "E-03", 30_000, t0.plusSeconds(4)),
            new Event("POS", "E-01", 10_000, t0.plusSeconds(6))
        );

        ExactDeduper exact = new ExactDeduper();
        TtlDeduper ttl5 = new TtlDeduper(Duration.ofSeconds(5));
        Counts exactCounts = new Counts();
        Counts ttlCounts = new Counts();

        List<Event> exactAccepted = new ArrayList<>();
        for (Event event : events) {
            Decision exactDecision = exact.classify(event);
            Decision ttlDecision = ttl5.classify(event);

            exactCounts.add(exactDecision, event);
            ttlCounts.add(ttlDecision, event);
            if (exactDecision == Decision.NEW) {
                exactAccepted.add(event);
            }
        }

        // Apply Stream API strictly on unique events accepted by exact dedup.
        Map<String, Long> revenueBySource = exactAccepted.stream()
            .collect(Collectors.toMap(
                Event::source,
                Event::amountVnd,
                Math::addExact,
                TreeMap::new
            ));

        if (exactCounts.totalDecisions() != events.size()
            || ttlCounts.totalDecisions() != events.size()
            || exactCounts.accepted != 3
            || exactCounts.duplicates != 2
            || exactCounts.conflicts != 1
            || exactCounts.totalVnd != 60_000
            || ttlCounts.accepted != 4
            || ttlCounts.duplicates != 1
            || ttlCounts.conflicts != 1
            || ttlCounts.totalVnd != 70_000
            || exact.stateKeys() != 3
            || ttl5.stateKeys() != 2
            || !Long.valueOf(60_000).equals(
                revenueBySource.get("POS"))) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "exact accepted=%d duplicate=%d conflict=%d"
                + " totalVnd=%d stateKeys=%d%n",
            exactCounts.accepted, exactCounts.duplicates,
            exactCounts.conflicts, exactCounts.totalVnd,
            exact.stateKeys());
        System.out.printf(Locale.ROOT,
            "ttl5s accepted=%d duplicate=%d conflict=%d"
                + " totalVnd=%d stateKeys=%d%n",
            ttlCounts.accepted, ttlCounts.duplicates,
            ttlCounts.conflicts, ttlCounts.totalVnd,
            ttl5.stateKeys());
        System.out.println("revenueBySource=" + revenueBySource);
    }
}
~~~

Run:

~~~bash
javac DedupMemoryTradeoffDemo.java
java DedupMemoryTradeoffDemo
~~~

Expected output:

~~~text
exact accepted=3 duplicate=2 conflict=1 totalVnd=60000 stateKeys=3
ttl5s accepted=4 duplicate=1 conflict=1 totalVnd=70000 stateKeys=2
revenueBySource={POS=60000}
~~~

### 7.3. Explaining Behavior and Limitations

**With `ExactDeduper`:**

- `E-01` is first accepted as `NEW`; second and third sightings are `DUPLICATE`.
- `E-02` is first `NEW`; the differing-amount arrival is `CONFLICT`.
- `E-03` is `NEW`.
- Within the batch there are **3 accepted unique IDs**, totaling **60,000 VND**.

**With `TtlDeduper`:**

- `E-01` first has `firstSeenAt=10:00:00`, expiring once observed time **reaches `10:00:05`**.
- `E-01` received at `10:00:02` is still in state, hence `DUPLICATE`.
- When the `10:00:06` event arrives, old state for `E-01` and `E-02` has exceeded TTL and is purged.
- `E-01` at `10:00:06` is accepted again as `NEW`; illustrative sum becomes **70,000 VND**.

**Caution about `LinkedHashMap`:** the example relies on **insertion order** and non-decreasing `receivedAt`. Because TTL does not refresh on replay, entries enter in ascending time order, letting the loop break at the first unexpired entry. With out-of-order event time, access-order mode, or different TTL policies, that assumption breaks and another expiration mechanism—such as a priority queue or ordered state store—is needed.

**Technical limits:** the program illustrates the algorithm on one batch without durable state, sink transactions, real quarantine handling, rollbacks, multi-worker coordination, real clock drift controls, or memory benchmarks. The `70,000 VND` TTL sum is a **warning about losing dedup guarantees past expiration**, not an acceptable number to publish when exact accuracy is required.

## 8. From In-Memory Algorithms to Durable State

In-memory deduplication can work in a running process yet fail across restarts:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    participant S as Sink
    P->>C: E-01
    C->>S: Write 10,000 VND
    S-->>C: Write succeeded
    Note over C: Crash before checkpoint/ack
    P->>C: Replay E-01
    Note over C: In-memory state lost
    C->>S: May write 10,000 VND again
~~~

A reliable system must coordinate **dedup state, read progress, and the sink**. Strategies:

| Strategy | Idea | What Must Be Guaranteed |
| --- | --- | --- |
| **Checkpointed state** | Save seen keys alongside source progress | Replays after restart stay within restored state bounds |
| **Idempotent / unique-key sink** | Write by unique key without repeated increments | Conditional write/transaction is atomic against races |
| **Versioned updates** | Each entity stores latest version | Do not apply older records with lower versions |
| **DB/KV-store dedup state** | Look up keys from durable store | Retention, consistency, latency, capacity, transactions |
| **Event log + recompute** | Rebuild aggregates from authoritative source and dedup policy | Source keeps full history, clear rule version, no dropped data |

**Do not equate “state is checkpointed” with “sink is guaranteed to write exactly once.”** Check the order of checkpoints, source commits, and result commits. If an effect is written to the sink before the checkpoint saves, replay can still happen; the sink must guard against duplicates or the system must coordinate transactions.

### 8.1. Source Locks and Atomic Writes

Suppose two workers simultaneously receive `E-01`:

~~~text
Worker A: check key -> not seen
Worker B: check key -> not seen
Worker A: write revenue +10,000
Worker B: write revenue +10,000
~~~

Plain **read-then-write** provides no guarantee unless atomic. Use mechanisms like:

- Inserting idempotency keys via `insert-if-absent` backed by a unique constraint.
- Writing applied status and financial effect **inside a single transaction** when supported.
- Or keyed consumers + state/checkpoints + sinks offering corresponding guarantees.

Keeping keys in a TTL cache can still speed up the fast path, yet the **final source of truth** on whether a transaction was applied needs an explicit durability policy.

### 8.2. Which Keys Need Long-Term State?

You do not always need to retain **every event ID**. When entity updates carry a **continuously increasing per-entity version**, storing `lastAppliedVersion` suffices to reject lower versions. However:

- This works only if the source provides a **reliable version contract**, gap-handling rules, and no separate conflict checks on old versions are required.
- Pure summation of independent events cannot deduce all processed IDs from a single system-wide version if the source has multiple branches.
- If reconstructing history or amending transactions is required, retaining logs and detailed keys may still be necessary.

State-compaction choices must rest on **business invariants**, not merely saving RAM.

## 9. Batch, Streaming, and Distributed Execution: Different Choices

### 9.1. Finite Batch

For a fixed batch:

1. Validate format, schema, and dedup keys.
2. Normalize/validate before comparing business keys.
3. Choose scope: within batch, within day, or across full history.
4. Use in-memory `Set`/`Map` when size permits; otherwise consider external sort/merge, DB, or disk-backed state.
5. Separate `NEW`, `DUPLICATE`, `CONFLICT`, `INVALID`; maintain reconciliation metrics.
6. Join and aggregate only accepted events.

**Time trade-off:** sorting takes \(O(N\log N)\) time yet enables bounded-memory batch processing via external sort; hash lookup averages \(O(1)\) yet needs a large enough state table and can pressure GC.

If each batch uses an isolated `Set`, **never claim cross-batch deduplication**. Cross-batch guarantees require a shared key store or historical reconciliation workflow.

### 9.2. Unbounded Streaming

In streaming, you cannot hold every key from an infinite source on the heap forever. Design:

| Decision | Question to Answer |
| --- | --- |
| **Retention/TTL** | How long are keys kept, and on which clock? |
| **Replay horizon** | How old can data replayed by producer/consumer be? |
| **Windowing** | Is dedup scoped to event-time windows or the whole stream? |
| **Late events** | Are very late records accepted, quarantined, or recomputed? |
| **Key skew** | Can a hot key blow up state on a single worker or partition? |
| **State backend** | RAM, local disk, DB, or tiered storage? |
| **Checkpoints** | How are state and source offsets restored consistently? |
| **Backpressure** | When the state store slows or checkpoints grow, is the source throttled? |
| **Sink** | What prevents duplicate writes beyond TTL and across restarts? |

Do not confuse **TTL expiration** with **business permission to record an event again**. TTL governs memory retention at one tier; permission to apply side effects to target systems can be enforced by a more durable layer.

### 9.3. Distributed Processing

In multi-worker systems, state must also remain consistent across **partitions and keys**:

- Records sharing a business key must route to the appropriate state partition or query a shared transactional store.
- When changing partition counts, migrate state safely; losing state turns replays into `NEW`.
- Never extrapolate a worker-local `HashSet` into system-wide deduplication.
- When fanning in aggregates, separate **unique events** from **deliveries**, avoiding double addition across branches.
- Hot keys or retry storms can spike CPU/heap, checkpoint I/O, network, and latency.
- If using distributed Bloom filters, define synchronization or per-partition filtering scope; a local filter knows nothing about keys on other partitions.

### 9.4. Relationship to State, Windows, and Data Freshness

An event-time window **[10:00, 10:05)** may compute and emit provisional results. If an event from `10:04` arrives at `10:08`, it may still belong to the `10:00–10:05` window. The pipeline must:

1. Assign events to windows using verified event times.
2. Apply watermark and allowed-lateness policies.
3. Deduplicate by key within the proper scope, including when windows update.
4. Once state closes, explicitly publish whether subsequent replays/late events are dropped, quarantined, or pushed to backfill.

A late event **is not automatically a duplicate**. A new `eventId` with an old event time is a **valid late event**, unless it violates window policies. A previously seen ID is a separate dedup concern; both rules apply independently.

## 10. Choosing a Solution by Business Requirement

| Goal | Suitable Options to Consider | Accompanying Conditions |
| --- | --- | --- |
| Analyze a small file | In-memory `HashSet`/`HashMap` | Guaranteed only within file or batch |
| Aggregate large batch, limited RAM | External sort or disk-backed state store | I/O plan and recovery capability |
| Suppress short-term replays to cut load | TTL dedup | Explicit TTL scope; sink still prevents duplicate effects if needed |
| Streaming dashboard with late data | Windowed dedup + state TTL | Event time, watermarks, allowed lateness, revisions |
| Financial transactions never duplicated | Durable idempotency key/transaction | Coordinated with processing state and reconciliation |
| Reduce DB lookup rate | Bloom filter as prefilter | “Possibly present” must be verified accurately |
| Sequenced entity state updates | `lastAppliedVersion` + gap/version rules | Source commits to versions and proper conflict handling |
| Very large multi-worker system | Partitioned state backend + checkpoints | State migration, key routing, sink idempotency |

**Never use bytes saved as the sole criterion.** Balance simultaneously:

- **Correctness:** are leaked replays, false positives, or conflicts acceptable?
- **Latency:** do DB lookups and checkpoints increase completion time?
- **Throughput:** how many keys per second must be checked?
- **Resources:** RAM, GC, disk, I/O, network, metadata, state compaction.
- **Operations:** restarts, backfills, repartitioning, state cleanup, incident handling.

## 11. Reconciliation and Testing When Changing Dedup Scope

### 11.1. Consistent Record Classification

For a run with validated inputs and complete `NEW/DUPLICATE/CONFLICT` classification:

\[
N_{\text{validInput}} =
N_{\text{new}} +
N_{\text{duplicate}} +
N_{\text{conflict}}
\]

With schema/type errors, expand to:

\[
N_{\text{input}} =
N_{\text{invalid}} +
N_{\text{new}} +
N_{\text{duplicate}} +
N_{\text{conflict}} +
N_{\text{pending}}
\]

Categories must be **mutually exclusive**, and counts must cover the same time range/snapshot. `NEW` at the TTL tier **does not imply** the business event was never written to the sink.

### 11.2. Test Scenario Suite

| Scenario | Outcome to Verify |
| --- | --- |
| New key | Classified `NEW` within dedup scope |
| Verbatim replay before TTL | `DUPLICATE`, does not update money twice |
| Replay right at TTL expiration | Boundary behavior `>= TTL` matches contract |
| Replay after TTL | May be `NEW` in TTL tier; sink still protects if business requires |
| Same key, different payload while state active | `CONFLICT`, never silently chosen |
| Same key, different payload after state expires | Requires historical check tier if contract demands detection |
| Same ID across two independent sources | Never dropped mistakenly when keys are namespaced |
| Reordered arrival in batch | Result matches conflict rules and selection unit |
| Spike in new keys | Does not exceed heap/state store budget uncontrollably |
| Restart after checkpoint | Replays cause no duplicate effects at sink |
| Two workers receive same key concurrently | Only one business effect committed |
| Repartitioning / worker scaling | State not lost turning old keys into new violating contract |
| Late event outside window | Complies with window/backfill policy |
| Bloom filter says “possibly present” for new key | Verified accurately without dropping business data |
| Amount or count overflow | Never silently publishes wrapped/wrong values |

### 11.3. Metrics to Measure

| Metric | Meaning |
| --- | --- |
| `unique_keys_retained` | Keys currently in state, basis for memory sizing |
| `state_memory_bytes`, `state_disk_bytes` | Actual backend resource usage |
| `state_eviction_count`, `expired_key_count` | Rate of state eviction by TTL/retention |
| `duplicate_count`, `conflict_count` | Routine replays and data conflicts |
| `late_duplicate_after_ttl_count` | If exact check layer exists, how many replays exceeded TTL |
| `dedup_lookup_latency_p95/p99` | Lookup cost impacting latency |
| `input_rate`, `new_key_rate`, `consumer_lag` | Load and ability to keep up with source |
| `checkpoint_duration`, `recovery_time` | Cost of saving/restoring state |
| `bloom_positive_rate`, `bloom_false_positive_rate` | Filter effectiveness when verified against exact store |
| `sink_idempotency_conflict_count` | Repeated/conflicting writes blocked by sink |
| `reconciliation_mismatch_count` | Detects unclassified records or total mismatches |

You cannot measure a Bloom filter's **true false-positive rate** solely from “possibly present” hits; compare against an **authoritative exact store** over the same test set.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Using `distinct()` gives exactly-once.” | `distinct()` operates only within its stream/state scope; sinks and recovery are separate. |
| “A larger `Set` is accurate in all cases.” | Accurate only for the remembered keys and scope; wrong keys still yield wrong results. |
| “A 5-minute TTL means no replays arrive after 5 minutes.” | TTL is how long **we retain keys**, not a guarantee from the source. |
| “Replays after TTL are always caught.” | Not without another state or historical layer. |
| “Bloom positive means key definitely exists.” | Can be a false positive; verify exactly when drops are unacceptable. |
| “Bloom filters allow deleting keys by clearing bits.” | Standard filters share bits; clearing bits arbitrarily causes false negatives. |
| “100,000 events/sec means 100,000 new keys/sec.” | Many may be replays; measure the **unique key** rate. |
| “Checkpointed dedup state prevents sink double-adds forever.” | Must coordinate checkpoints, offsets, and sink transactions/idempotent writes. |
| “Per-worker `HashSet` gives global dedup.” | Same key on two workers can be accepted twice. |
| “Same `eventId` is always a harmless duplicate.” | Compare payloads and check conflicts/versions per contract. |
| “Late events are duplicates.” | Late arrival and duplication are two independent dimensions. |
| “Reducing RAM always raises throughput.” | Off-heap/external state stores add I/O, network, contention, and latency. |

## 13. Self-Check

### Questions

1. Why can a `HashSet` keeping every `eventId` grow memory endlessly in unbounded streaming?
2. A source has 20,000 **new keys/sec** with a 120-second TTL. Estimate steady-state key count in state.
3. The same `eventId=E-01` arrives at `10:00:00`, replays at `10:00:02` and `10:00:06`; fixed TTL from first sighting is 5 seconds. How does the TTL deduplicator classify the last arrival?
4. To prevent double-charging even on a replay 30 days later, is an in-memory `HashMap` with a 10-minute TTL enough? What else is needed?
5. A Bloom filter reports a key **may have appeared**. Can an accounting system automatically skip the new transaction?
6. Dataset has 1 million keys, 1% target false positive. Roughly how many bits does a theoretical Bloom filter need? Why is that not the entire RAM consumption?
7. A source sends `eventId=E-02` with price 20,000 VND, then the same ID with price 25,000 VND. Is this a normal replay or something else?
8. Two workers concurrently receive the same `eventId`. Why do `containsKey()` followed by `put()` in separate worker caches fail to guarantee once-only processing?
9. If a pipeline can replay from a checkpoint one hour behind, what questions must you ask before picking a 10-minute TTL?
10. Why can `Stream.distinct()` on `record(eventId, receivedAt, amount)` fail to eliminate a replay of the same event?
11. In the Java example, why does `ExactDeduper` total 60,000 VND while `TtlDeduper` totals 70,000 VND?
12. With 6 deliveries and outcomes `NEW=3`, `DUPLICATE=2`, `CONFLICT=1`, what is the reconciliation invariant?
13. If retaining only `lastAppliedVersion` instead of all IDs, what business and source-data conditions must be verified?

### Suggested Answers

1. Because every **new key** must be remembered without an eviction policy; unique key count increases over time.
2. \(20000\times120=2400000\), or roughly **2.4 million keys**, excluding metadata and traffic spikes.
3. First is `NEW`, second at 2s is `DUPLICATE`, third at 6s may be **`NEW`** because the original key expired.
4. **No.** Needs a durable idempotency/unique-key layer at the sink, sufficiently long history retention, or equivalent business safeguards.
5. **No**, if missing events is unacceptable; verify against an exact store before deciding.
6. Roughly **9.6 million bits**, about 1.2 MB bit array; in practice add buffers, metadata, hashing, and backend overhead.
7. It is a **conflict or amendment** requiring a version/correction contract; do not auto-classify as an identical replay.
8. Because both workers can see “absent” simultaneously and both write; requires unique keys or atomic conditional writes coordinated with the sink.
9. Identify real replay horizon, state/checkpoint recovery, sink duplicate protection, post-TTL replay policy, and acceptable latency/memory.
10. Because differing `receivedAt` makes records unequal even when `eventId` and business payload match.
11. `E-01` at second 6 is still a duplicate for full-batch memory, yet **is treated as new** after the 5-second TTL, adding another 10,000 VND.
12. **6 = 3 + 2 + 1**, provided every delivery receives exactly one classification.
13. Requires reliable per-entity versioning from the source, gap/ordering rules, and conflict detection/resolution when older versions appear.

## Key Takeaways

- **Dedup is a problem of keys, retention duration, and state**; before choosing structures, define unit, namespace, scope, and conflict behavior.
- **Keeping state longer catches older replays**, at the cost of memory, disk, checkpoints, and operations. TTL trades key-retention scope for lower cost.
- **TTL state guarantees dedup only within its remembered window**; replays past TTL can slip through, so strict business flows need another durable idempotency layer.
- **Bloom filters save memory yet have false positives**; never rely on “possibly seen” to drop transactions unverified when correctness is mandatory.
- **Batch, streaming, and distributed pipelines** require designing ordering/windows, state backends, retention, checkpoints, replay sources, backpressure, and sink consistency.
- **Measurement and reconciliation** must cover new keys, replays, conflicts, state size, evictions, latency, and output accuracy.

In **DATA_PROCESSING**, deduplication is truly sound only when it protects the semantics of **normalization, filtering, transformation, joins, grouping, and aggregation**. Explicitly document **“How long can we remember an event?”**, **“What is permitted after a key is forgotten?”**, and **“Which layer guarantees business effects are never doubled?”** before optimizing memory.
