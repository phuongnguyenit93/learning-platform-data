# Bounding Memory When Key Cardinality or Pending Data Grows

An event-processing pipeline may run fine in tests with 1,000 records and then run out of memory after a few days in production, even when each individual event is tiny. The cause is not necessarily a "leak" in the sense of forgotten object references: the system may be **intentionally retaining more and more group keys, deduplication IDs, records awaiting joins, or unprocessed queues**. Without bounds and lifecycle policies, functionally valid state structures can still grow until the JVM hits `OutOfMemoryError`.

For instance, a `Map<GroupKey, Statistics>` aggregating revenue needs one entry per active group. If reporting dates and segments are fixed, group count stays small; yet if the group key includes an almost unique `eventId`, entry counts scale with event counts. Similarly, when a source sends 20,000 events/second and the next stage handles only 15,000 events/second, queues grow by roughly **5,000 events every second** without load throttling.

This lesson belongs to the **Processing State** chapter of **DATA_PROCESSING**. We will design **memory budgets**, bound key counts and pending data, apply backpressure, TTL, watermarks, spilling, checkpoints, recovery, and verification in pipelines performing normalization, filtering, transformation, grouping, joining, and aggregation with **Java Collections and the Stream API** across batch, streaming, and distributed processing.

## 1. Distinguishing Sources of Memory Consumption

Not every live object on the heap belongs to the same category of state.

| Retained Data Type | Example | Why Does It Grow? | Proper Lifecycle |
| --- | --- | --- | --- |
| **Keyed state** | `Map<(tenant, window, segment), SumCount>` | Many distinct keys, many open windows | Window closure, checkpoint, spill/partition, conditional eviction |
| **Deduplication state** | `Set<eventId>` or key store | New IDs arrive continuously | Retain for published replay/retention horizon, then evict per policy |
| **Pending join data** | Payments waiting on customer rows; R waiting on L | Skewed streams, slow reference source | Match success, timeout, watermark, raw backfill or quarantine |
| **Pending work queues** | `ArrayDeque<Event>`, `BlockingQueue<Event>` | Source faster than consumer or slow sink | Finite capacity and backpressure |
| **Read/write buffers** | Input batches, serialization, network buffers | Excessive prefetching, slow sink writes | Bounded size, release upon write/ack |
| **Intermediate collections** | `groupingBy`, `sorted`, `distinct`, `collect(toList())` | Operations requiring buffered elements/keys | Use only for bounded RAM-sized inputs or move to external/distributed processing |
| **Retry and dead-letter pending** | Queue of events awaiting retry | Prolonged infra outages, continuous timeouts | Bounded, persisted durably, tracked by attempts/age |
| **Metadata/checkpoints** | Offsets, snapshot versions, file manifests | Many partitions/tasks/windows | Maintained by version and recovery horizon |

Illustrative data flow diagram:

```mermaid
flowchart LR
    A["Continuous source"] --> B["Bounded queue"]
    B --> C["Normalize, filter, dedup"]
    C --> D["Join / await reference"]
    D --> E["Per-key and window state"]
    E --> F["Idempotent output write"]
    E -. "Spill or state store" .-> S["Disk / durable state"]
    B -. "Backpressure" .-> A
    D -. "Bounded wait" .-> T["Pending store / timeout"]
    F -. "Checkpoint / commit" .-> K["Source progress"]
```

A huge `HashMap` can be simultaneously algorithmically correct and operationally dangerous. **Bounding memory** cannot be solved by calling `System.gc()`: you must bound **how many items remain retained** or move them to storage with an explicit lifecycle.

### 1.1. Three Questions Before Retaining State

1. **Why retain it?** Deduplication, summation, awaiting joins, recovery, or merely performance optimization?
2. **When can it be dropped or compacted safely?** Upon snapshot end, watermark progress, business TTL, output commit, or durable handoff?
3. **What if it cannot all fit in RAM?** Pause ingestion with backpressure, spill to disk, partition, store off-heap, or adjust computation contracts explicitly?

Never call `Map.clear()` on a timer just because memory rises; unruled deletion turns an accurate sum into data loss or double-counting.

## 2. Estimating a Memory Budget Before Implementation

A bound is meaningful only when tied to **key counts**, **entry sizes**, and **pending queues**. Initial estimate:

```text
M_state   ≈ activeKeys × avgBytesPerKeyAndState
M_queue   ≈ queuedRecords × avgBytesPerQueuedRecord
M_pending ≈ pendingJoins × avgBytesPerPendingJoin

M_heap ≈ M_state + M_queue + M_pending
         + buffers + serialization + runtime + headroom
```

This is a **directional model**, not an exact JVM measurement. Every `HashMap.Entry`, object, `String`, `BigDecimal`, `HashSet`, and buffer adds overhead; `avgBytes` depends on JDK, object layout, compressed oops, allocator, GC, string length distribution, serialization, and field counts.

Hypothetically, **2 million active keys** averaging **300 bytes/key** consume roughly **600 MB** (decimal) for state alone before queues, buffers, temporary objects, and GC headroom. If each queue holds **100,000 records** averaging 1 KB/record, that adds another ~**100 MB**. Treat numbers as budgeting guides only; validate with profilers, heap histograms, real metrics, and load tests using production-like data distributions.

### 2.1. Queue Growth Rate

If a source produces `λ` events/second and the consumer handles `μ` events/second, during a steady period with `λ > μ`:

```text
backlogGrowthPerSecond ≈ λ - μ
backlogAfterT ≈ initialBacklog + (λ - μ) × T
```

For example, with `λ=20,000` and `μ=15,000`, after 60 seconds the queue grows by roughly **300,000 records** if the source keeps feeding without backpressure. At 500 bytes/record, payloads and wrapper objects alone roughly consume **150 MB**.

**Backpressure** caps the data *currently residing inside that pipeline stage's memory*, yet records may shift into **broker or storage backlog**. It **does not eliminate the processing demand**, nor does it solve sustained `μ < λ` under-capacity. Systems must still monitor lag, scale capacity, or throttle sources per contracted mechanisms.

### 2.2. Key Cardinality Matters More Than Record Count for Certain Operations

| Group Key | Hypothetical 1M Events | Potential Groups | Risk |
| --- | ---: | ---: | --- |
| `segment` with 5 values | 1,000,000 | At most 5 | Small if accumulators are fixed-size |
| `(businessDay, segment)` | 1,000,000 | Depends on open days | Scales with retention/windows |
| `customerId` | 1,000,000 | Up to 1 million | Per-customer map can grow very large |
| Almost unique `eventId` | 1,000,000 | Nearly 1 million | Grouping achieves no data reduction |
| `(customerId, windowStart)` | 1,000,000 | Customers × windows | State explosion when windows overlap |

Do not include nearly unbounded attributes in `GroupKey` unless metrics genuinely require breaking down by them. Conversely, **never strip necessary key components** (such as `tenantId`) just to save RAM, as that merges distinct tenants' data together.

## 3. Bounding Queues: Backpressure Is Not Dropping Records

An `ArrayDeque` does not automatically limit its count when you keep calling `add`. `ArrayBlockingQueue` enforces fixed capacity and distinguishes full-queue outcomes:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

// Returns false if queue is full: caller must handle it.
boolean accepted = queue.offer("event-001");

// Waits up to a timeout when full; does not silently lose data.
boolean acceptedWithTimeout =
    queue.offer("event-002", 500, TimeUnit.MILLISECONDS);
```

**`offer` returning `false` does not mean the source record was safely persisted.** When a queue fills, ingestion must take one of the contracted actions:

- **Pause or slow reading** from a backlog-capable source, e.g., committing offsets only after durable processing/writes succeed.
- **Bounded wait**, with timeouts and latency monitoring; upon timeout, report overload or spill to durable storage.
- **Persist durably to a queue or log** before acknowledging receipt to the source.
- **Explicitly reject so the source can retry**, if protocols and SLAs allow.
- **Intentional drop** only for data *explicitly permitted to be lost*, accompanied by metrics and reasons—never silently drop important financial events.

A classic bug:

```java
// Wrong: when queue is full, records vanish without caller knowing.
queue.offer(event);
```

Ignoring `offer`'s return value lets a system report "100% events ingested" while the queue dropped many records. Remember also that `put` blocks indefinitely when full without timeout/cancellation mechanisms, risking deadlocks or hung shutdowns under poor thread design.

## 4. Per-Key State: Why You Cannot Just "Evict Old Keys"

An aggregation job might use:

```java
Map<GroupKey, Stats> states = new HashMap<>();
for (Event event : events) {
    states.computeIfAbsent(event.groupKey(), ignored -> new Stats())
          .add(event);
}
```

If input is a finite `List` and key counts fit in RAM, this is simple. With continuous streams, millions of customers, or unbounded windows, the map grows forever. Calling `states.clear()` every 10,000 events is **wrong** if the same keys recur later: their totals get reset.

Correctness-preserving strategies differ:

| Mechanism | How It Saves RAM | Condition to Stay Accurate |
| --- | --- | --- |
| **Partial aggregation + merge** | Flush per-chunk totals to files/state store and clear chunk map | Every partial merges once per key |
| **External sort/group** | Sort by key outside RAM, scan one group at a time | Bounded input or finalized partition/window |
| **Partitioned state** | Split keys across multiple workers/partitions | Same keys route consistently, with skew bounds |
| **Spill to disk** | Move excess RAM state to files or a state backend | Reload/merge spilled state when the key recurs |
| **Intentional TTL / eviction** | Reclaim keys no longer needed past horizon | Late/retry policies, finalized outputs, aligned checkpoints |
| **Off-heap / disk state store** | Keep most keys/values on disk with bounded RAM cache | Backend handles I/O; snapshots/recovery verified |
| **Approximate data structures** | Shrink RAM for distinct/quantiles | Business accepts bounded error and discloses estimates |

**LRU or max-entry eviction is a memory policy, not proof a group is complete.** Evicting a `GroupKey` from RAM requires a durable partial or auxiliary state to continue computing accurately, unless the contract permits dropping that contribution.

### 4.1. Partial Aggregation: Merging Local Summaries Without Losing Data

Suppose two chunks share key `(2026-11-29, VIP)`:

```text
Chunk 1: count=2, sum=300,000 VND
Chunk 2: count=3, sum=175,000 VND

Final total: count=2+3=5
             sum=300,000+175,000=475,000 VND
```

For `count/sum/min/max`, partial states combine directly. For `average`, keep **`(sum,count)`** and divide only at the end; never sum or unweighted-average rounded `average` values. For exact `countDistinct`, merge **customer ID sets**, never summing distinct counts if the same customer spans chunks. For `median/percentile`, use compatible algorithms/state.

If a partial is written again after a retry, **summing both copies** corrupts the output. Every partial needs an identifying key/version/attempt and commit or idempotency semantics by design.

### 4.2. TTL and Inactivity Windows

TTL is commonly understood as how long state lives. Yet "long enough" depends on the state type:

- For **dedup keys**, TTL must cover how long sources can replay the same `eventId`. Evicting before replays stop lets events get double-counted.
- For **event-time windows**, state cleanup depends on watermarks, allowed lateness, late-data paths, and finalization rules.
- For **pending join buffers**, TTL depends on the other stream's lag and conditions for emitting `LEFT_ONLY`/quarantine.
- For **unbounded per-customer lifetime stats**, a one-hour TTL **loses history**; persist state durably or redefine the metric as windowed.

**TTL alone does not ensure correctness.** Some engines evaluate TTL on **processing time**, while window closing relies on **event time / watermarks**. Never confuse the two clocks when reasoning about evicted records.

## 5. Java 17 Example: Bounding Queues and Active Keys via Spilling

The following example illustrates a **finite batch** pipeline to make the data flow clear; the same bounding ideas apply to finalized stream segments. The program:

1. Reads a sample TSV file **line by line**, never loading the whole file into a `List`.
2. Holds at most **3 pending records** in an `ArrayDeque`.
3. Normalizes `status`, `amountVnd`, `eventTime`, and constructs group key `(businessDay, tenantId, segment)`.
4. Accumulates `count/sum` for at most **2 active keys**. When a third key appears, flushes a partial of the oldest key to a **spill file** before removing it from RAM.
5. Writes invalid records to a separate quarantine file, counting `CANCELLED` records as **valid yet excluded from revenue**.
6. Once finished, reads partials back and **merges by key**, reconciling counts and total amounts.

This illustrates **bounded hot state and durable spilling**, not a complete checkpoint/exactly-once engine. The final merge uses an in-RAM `TreeMap` because the demo has only three groups; if final group counts are huge, replace it with **external sort-merge/grouping by key or a spill-capable backend**—otherwise memory pressure simply moves from the early stage to the merge stage.

### Sample Data

All records belong to tenant `T1`. In total there are **12 arrivals**: **10 valid `PAID` transactions**, **1 valid `CANCELLED` transaction**, and **1 malformed amount**. The example assumes `eventId` uniqueness was already verified upstream; **this program holds no deduplication state**. Feeding duplicate arrivals into this demo would double-count them; production pipelines must add durable dedup per contract.

Expected three revenue groups:

| `businessDay` | `tenantId` | `segment` | Included Transactions | Count | Sum (VND) |
| --- | --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | NEW | A2, A7, A11 | 3 | 225 |
| 2026-11-29 | T1 | NEW | A5, A10 | 2 | 225 |
| 2026-11-29 | T1 | VIP | A1, A3, A6, A8, A12 | 5 | 400 |

**Total: 10 transactions, 850 VND.** Records for the same group arrive interspersed, forcing the program to **spill and merge** instead of treating a group as finished whenever another key appears.

### Illustrative Java 17 Source Code

Save as `BoundedProcessingStateDemo.java` when practicing:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayDeque;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

public class BoundedProcessingStateDemo {
    static final int MAX_PENDING = 3;
    static final int MAX_ACTIVE_GROUPS = 2;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record Raw(long lineNumber, String text) {
        String sourceRef() { return "input.tsv#" + lineNumber; }
    }

    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int c = day.compareTo(other.day);
            if (c != 0) return c;
            c = tenant.compareTo(other.tenant);
            return c != 0 ? c : segment.compareTo(other.segment);
        }
    }

    record Event(String eventId, String status,
                 GroupKey group, BigDecimal amountVnd) {}

    static final class Partial {
        long count;
        BigDecimal sum = BigDecimal.ZERO;

        void add(BigDecimal amount) {
            count++;
            sum = sum.add(amount);
        }
        void merge(Partial other) {
            count += other.count;
            sum = sum.add(other.sum);
        }
    }

    static final class Metrics {
        long received;
        long accepted;
        long included;
        long excluded;
        long rejected;
        long partialRows;
        long evictions;
        int peakPending;
        int peakActiveGroups;
        BigDecimal inputIncludedAmount = BigDecimal.ZERO;
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static String required(String value, String reasonCode) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(reasonCode);
        }
        return value.trim();
    }

    // Input TSV: eventId, tenant, segment, status, amountVnd, eventTime.
    static Event normalize(Raw raw) {
        String[] f = raw.text().split("\t", -1);
        if (f.length != 6) {
            throw new DataProblem("INVALID_COLUMN_COUNT");
        }
        String id = required(f[0], "MISSING_EVENT_ID");
        String tenant = required(f[1], "MISSING_TENANT");
        String segment = required(f[2], "MISSING_SEGMENT")
            .toUpperCase(Locale.ROOT);
        if (!segment.equals("NEW") && !segment.equals("VIP")) {
            throw new DataProblem("INVALID_SEGMENT");
        }
        String status = required(f[3], "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }
        String amountText = required(f[4], "MISSING_AMOUNT");
        if (!amountText.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(f[5], "MISSING_EVENT_TIME")).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        GroupKey key = new GroupKey(
            eventTime.atZone(BUSINESS_ZONE).toLocalDate(),
            tenant, segment);
        return new Event(id, status, key, amount);
    }

    static void writePartial(
            GroupKey key, Partial state,
            BufferedWriter spill, Metrics m) throws IOException {
        spill.write(key.day() + "\t" + key.tenant() + "\t"
            + key.segment() + "\t" + state.count + "\t"
            + state.sum.toPlainString());
        spill.newLine();
        m.partialRows++;
    }

    static void processOne(
            Raw raw,
            LinkedHashMap<GroupKey, Partial> active,
            BufferedWriter spill,
            BufferedWriter quarantine,
            Metrics m) throws IOException {
        m.received++;
        Event event;
        try {
            event = normalize(raw);
        } catch (DataProblem ex) {
            m.rejected++;
            // Raw stays in input snapshot; error log tracks position & code.
            quarantine.write(raw.sourceRef() + "\t" + ex.getMessage());
            quarantine.newLine();
            return;
        }
        m.accepted++;
        if (!event.status().equals("PAID")) {
            m.excluded++;
            return;
        }
        m.included++;
        m.inputIncludedAmount =
            m.inputIncludedAmount.add(event.amountVnd());

        Partial accumulator = active.get(event.group());
        if (accumulator == null) {
            if (active.size() == MAX_ACTIVE_GROUPS) {
                Iterator<Map.Entry<GroupKey, Partial>> iterator =
                    active.entrySet().iterator();
                Map.Entry<GroupKey, Partial> oldest = iterator.next();
                // Write partial before evicting state from memory.
                writePartial(oldest.getKey(), oldest.getValue(), spill, m);
                iterator.remove();
                m.evictions++;
            }
            accumulator = new Partial();
            active.put(event.group(), accumulator);
        }
        accumulator.add(event.amountVnd());
        m.peakActiveGroups = Math.max(m.peakActiveGroups, active.size());
    }

    static void drainOne(
            ArrayDeque<Raw> pending,
            LinkedHashMap<GroupKey, Partial> active,
            BufferedWriter spill,
            BufferedWriter quarantine,
            Metrics m) throws IOException {
        processOne(pending.removeFirst(), active, spill, quarantine, m);
    }

    static Map<GroupKey, Partial> mergePartials(Path partialFile)
            throws IOException {
        // Demo has few final groups. Production needs external merge/state
        // store when final group counts also exceed memory.
        Map<GroupKey, Partial> result = new TreeMap<>();
        try (BufferedReader in =
                Files.newBufferedReader(partialFile, StandardCharsets.UTF_8)) {
            String line;
            while ((line = in.readLine()) != null) {
                String[] f = line.split("\t", -1);
                if (f.length != 5) {
                    throw new IOException("CORRUPT_PARTIAL_ROW");
                }
                GroupKey key = new GroupKey(
                    LocalDate.parse(f[0]), f[1], f[2]);
                Partial p = new Partial();
                p.count = Long.parseLong(f[3]);
                p.sum = new BigDecimal(f[4]);
                result.computeIfAbsent(key, ignored -> new Partial())
                      .merge(p);
            }
        }
        return result;
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("bounded-state-demo-");
        try {
            Path input = dir.resolve("input.tsv");
            Path partialFile = dir.resolve("partials.tsv");
            Path quarantineFile = dir.resolve("rejected.tsv");

            // Small sample dataset; processing loop reads line-by-line.
            Files.write(input, List.of(
                "A1\tT1\tVIP\tPAID\t100\t2026-11-28T17:05:00Z",
                "A2\tT1\tNEW\tPAID\t50\t2026-11-28T16:40:00Z",
                "A3\tT1\tVIP\tPAID\t200\t2026-11-29T00:07:00+07:00",
                "A4\tT1\tVIP\tCANCELLED\t100\t2026-11-29T00:08:00+07:00",
                "A5\tT1\tNEW\tPAID\t75\t2026-11-29T00:09:00+07:00",
                "A6\tT1\tVIP\tPAID\t25\t2026-11-29T00:15:00+07:00",
                "A7\tT1\tNEW\tPAID\t125\t2026-11-28T23:55:00+07:00",
                "A8\tT1\tVIP\tPAID\t25\t2026-11-28T17:16:00Z",
                "A9\tT1\tVIP\tPAID\tbad\t2026-11-29T00:18:00+07:00",
                "A10\tT1\tNEW\tPAID\t150\t2026-11-29T00:20:00+07:00",
                "A11\tT1\tNEW\tPAID\t50\t2026-11-28T22:00:00+07:00",
                "A12\tT1\tVIP\tPAID\t50\t2026-11-29T00:30:00+07:00"
            ), StandardCharsets.UTF_8);

            ArrayDeque<Raw> pending = new ArrayDeque<>(MAX_PENDING);
            LinkedHashMap<GroupKey, Partial> active =
                new LinkedHashMap<>();
            Metrics m = new Metrics();

            try (BufferedReader in = Files.newBufferedReader(
                         input, StandardCharsets.UTF_8);
                 BufferedWriter spill = Files.newBufferedWriter(
                         partialFile, StandardCharsets.UTF_8);
                 BufferedWriter quarantine = Files.newBufferedWriter(
                         quarantineFile, StandardCharsets.UTF_8)) {

                String line;
                long lineNumber = 0;
                while ((line = in.readLine()) != null) {
                    lineNumber++;
                    // Simulates a progressing consumer;
                    // prevents pending from exceeding MAX_PENDING.
                    if (pending.size() == MAX_PENDING) {
                        drainOne(pending, active, spill, quarantine, m);
                    }
                    pending.addLast(new Raw(lineNumber, line));
                    m.peakPending = Math.max(m.peakPending, pending.size());
                }
                while (!pending.isEmpty()) {
                    drainOne(pending, active, spill, quarantine, m);
                }

                // Do not forget keys still active at batch end.
                for (Map.Entry<GroupKey, Partial> entry
                        : active.entrySet()) {
                    writePartial(entry.getKey(), entry.getValue(), spill, m);
                }
                active.clear();
            }

            Map<GroupKey, Partial> merged =
                mergePartials(partialFile);
            long groupedCount = merged.values().stream()
                .mapToLong(p -> p.count).sum();
            BigDecimal groupedAmount = merged.values().stream()
                .map(p -> p.sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            if (m.received != m.accepted + m.rejected
                    || m.accepted != m.included + m.excluded
                    || m.included != groupedCount
                    || groupedAmount.compareTo(m.inputIncludedAmount) != 0
                    || m.peakPending > MAX_PENDING
                    || m.peakActiveGroups > MAX_ACTIVE_GROUPS) {
                throw new IllegalStateException("RECONCILIATION_FAILED");
            }

            merged.forEach((key, p) -> System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(), key.segment(),
                p.count, p.sum.toPlainString()));
            System.out.printf(
                "received=%d accepted=%d included=%d excluded=%d "
                  + "rejected=%d total=%s VND%n",
                m.received, m.accepted, m.included, m.excluded,
                m.rejected, groupedAmount.toPlainString());
            System.out.printf(
                "peakPending=%d peakActiveGroups=%d "
                  + "evictions=%d partialRows=%d%n",
                m.peakPending, m.peakActiveGroups,
                m.evictions, m.partialRows);
        } finally {
            // Delete only temp files inside this demo's temp directory.
            try (Stream<Path> files = Files.list(dir)) {
                for (Path file : files.toList()) {
                    Files.deleteIfExists(file);
                }
            }
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile and run on Java 17 when practicing:

```text
javac BoundedProcessingStateDemo.java
java BoundedProcessingStateDemo
```

**Expected output:**

```text
2026-11-28 | T1 | NEW | count=3 sum=225 VND
2026-11-29 | T1 | NEW | count=2 sum=225 VND
2026-11-29 | T1 | VIP | count=5 sum=400 VND
received=12 accepted=11 included=10 excluded=1 rejected=1 total=850 VND
peakPending=3 peakActiveGroups=2 evictions=5 partialRows=7
```

**Manual verification:**

- `A4` is `CANCELLED`: valid, counted in `accepted` yet excluded from revenue, so `excluded=1`.
- `A9` has `amountVnd=bad`: violates the integer VND contract, routed to quarantine, and `rejected=1`.
- **10 valid `PAID`** transactions remain: `A2+A7+A11=225` in 28/11 NEW; `A5+A10=225` in 29/11 NEW; `A1+A3+A6+A8+A12=400` in 29/11 VIP. Total **850 VND**.
- Because only **2 active keys** fit in memory, groups repeatedly spill to partials and reappear. There are **5** map evictions, plus **2 partials** flushed at batch end, yielding **7 partial rows**. Merging partials by key reconstructs the exact totals.
- The queue holds at most 3 records; when full, the demo **processes an older record before accepting a new one**, dropping zero data.

### 5.1. Example Limitations and Real-World Scaling

This program is intentionally simple to highlight **bounded state**. Key limitations to understand:

- **Sample file:** `Files.write(List.of(...))` creates 12 sample lines; the actual processing loop reads via `BufferedReader`. For multi-hundred-GB sources, never substitute `Files.readAllLines` or `stream.collect(toList())`.
- **Final-stage memory:** `mergePartials` stores every final group in a `TreeMap`. With millions of groups, that still exhausts RAM. Production needs **external sort + stream merge**, hash/range file partitioning, or a cache-bounded state store with skew and disk management.
- **Count-only bounds:** `MAX_PENDING=3` and `MAX_ACTIVE_GROUPS=2` do not bound byte size. A TSV line or `String` key can be unusually long. Add line/record/key size limits, buffer caps, and JVM heap monitoring.
- **Spilling is not a transaction:** `BufferedWriter` buffers writes, and finishing `writePartial` does not prove crash durability. Production requires staging, manifests/commits, checksums, checkpoints, and recovery to avoid lost or doubled partials.
- **No deduplication:** the code assumes upstream verified `eventId` uniqueness; otherwise redeliveries inflate totals. Real pipelines require durable key stores, replay-aligned TTLs, and idempotency.
- **No real parallel workers:** the queue simulates a sequential read-and-process pipeline. With thread pools, Kafka, gRPC, or reactive streams, manage timeouts, cancellations, backpressure signals, commit order, and recovery.
- **Error records:** the demo logs `sourceRef + reason` while leaving raw payloads in the source file. Production requires identifiable input snapshots/offsets, access controls, quarantined payload storage, retention policies, and replay workflows.

**No safe strategy simultaneously keeps unbounded groups inside a finite in-RAM `HashMap`, guarantees instant global accuracy, and avoids extra storage, time/key bounds, or additional business assumptions.**

## 6. Waiting for Join Data: Bounding Waits Without Guessing "Unmatched"

A payment event L arrives at 10:03, while its matching customer record R arrives at 10:08. In a continuous stream, L being unmatched at 10:04 **does not prove** L is invalid data; it may simply be **awaiting late reference data**.

An outer or temporal join may need state such as:

```text
PendingJoin = (sourceRef, eventId, joinKey,
               eventTime, deadline, leftPayloadRef, status)
```

Using an unbounded `Map<JoinKey, List<PendingJoin>>` creates risks:

- A hot key can accumulate millions of pending events.
- A stalled reference source causes `pendingCount` and wait age to climb continuously.
- `LEFT_ONLY` might be emitted prematurely, forcing updates or retractions when R arrives later.

**Reliable policies** include:

1. Cap **pending records per key**, per partition, and across the pipeline, plus total byte limits.
2. When caps hit, **pause/throttle ingestion or spill pending records to a durable pending store**; never silently drop entries just to keep the map small.
3. Define **clock-specific deadlines**: processing time for operational bounds, or event time / watermarks for final join results.
4. For timed-out pending records, apply versioned **`LEFT_ONLY`**, quarantine, or batch backfill—always separating **not-yet-arrived reference** from **invalid data**.
5. Once R arrives, resolve all matching L records **exactly once**, avoiding duplicated outputs on worker retries.

**Local non-match does not imply global non-match.** In multi-worker topologies, ensure keys are properly repartitioned or broadcast before concluding a partner record is absent.

## 7. Time Windows, Watermarks, and Open Key Counts

Suppose a pipeline aggregates `(customerId, windowStart)` over 5-minute windows. With 100,000 customers and 12 simultaneously open windows, worst-case state entries could reach **1.2 million keys** (actual counts depend on active customers per window and event distribution). With overlapping sliding windows, one event spans multiple windows, multiplying state and contributions further.

Window types behave differently:

| Type | Example | Impact on State |
| --- | --- | --- |
| **Tumbling** | `[10:00,10:05)`, `[10:05,10:10)` | Each event belongs to one window on the chosen axis |
| **Sliding** | 10 minutes, sliding every 1 minute | One event spans multiple windows; active state grows |
| **Session** | Closes after 15 minutes of inactivity | Must maintain/merge sessions per key; late events can bridge sessions |
| **Global/unbounded** | Lifetime revenue per customer | Per-customer state grows indefinitely without storage/lifecycle policies |

### 7.1. State Cleanup Must Tie to Lateness Policies

A **watermark** signals streaming event-time progress by assumption; it does not strictly guarantee no older events will ever arrive. Once a window is complete per watermark, the engine can emit outputs, yet state cleanup still depends on **allowed lateness** and late-update rules.

Example:

```text
Event-time window:       [10:00, 10:05)
Watermark passes:        10:05
Lateness policy:         allows updates for 5 extra minutes
Late event (10:03) arrives:
    - within contract bound: update window and upsert output
    - past contract bound: quarantine or handle via batch backfill
```

Final cleanup deadlines must be **defined by the engine and contract**, never simply inferred as "host wall clock is 10:10 so wipe everything earlier." Backpressure can push processing time far behind event time.

### 7.2. Never Misuse TTL to Solve OOM

If `eventId` dedup state guarantees events are not double-counted across 7-day replays, lowering TTL to 10 minutes just to shrink RAM will cause replays after 1 hour to be **counted twice**. Similarly, premature window eviction strips valid late events of any group to update.

When memory budgets cannot hold business TTLs, use **off-heap/disk state stores, partitioning, compaction, or reconciliation/backfill**. If retention must shrink, explicitly document the altered guarantee and out-of-TTL replay handling rather than silently degrading data quality.

## 8. Batch, Streaming, and Distributed: Same Bounds, Different Mechanics

### 8.1. Bounded Batch

Batch jobs have a pinned input snapshot. You can:

- Read in bounded chunks with **partial aggregation**;
- Spill partials to staging files and use **external sort/group** to bound merge-phase memory;
- Compute checksums, counts, and sums before and after each spill/merge;
- Publish official outputs only after verifying completeness, versioning, and retry semantics.

If inputs are already **sorted by `GroupKey`**, you can finalize and emit each group as soon as the key changes, holding only one group's state at a time. When unsorted, never assume a key won't reappear; sort or perform partial merges.

### 8.2. Continuous Streaming

In streaming, inputs have no natural end, so calling `stream.collect(Collectors.groupingBy(...))` over an unbounded stream **cannot produce a final summary and exit like batch**. You need:

- Lifecycle-managed per-key/window state;
- Checkpoints and a state backend to survive crashes;
- Backpressure from consumers back to backlog-capable sources;
- TTL/retention aligned with lateness, replays, and correction/retraction needs;
- Upsert/delta output semantics when windows update.

For example, a transaction with `eventTime=10:03` processed at 10:12 still belongs to `[10:00,10:05)`. Never shift it into the 10:10 window just because backlog grew. If 10:00 was already emitted, revise/upsert or route via the contracted late-event path.

### 8.3. Distributed Processing

Partitioning keys across workers reduces per-worker state **when keys distribute fairly evenly**. However:

- **Hot keys:** one key receives most events; adding workers helps nothing if that key still routes to one partition.
- **Key skew:** a few large tenants/segments dominate; memory and slow checkpoints concentrate on a few workers.
- **Shuffles and joins:** buffers/keys can swell on both senders and receivers; bound in-flight records, bytes, and partitions.
- **Task retries:** never combine partial outputs from failed attempts with committed attempts.
- **Repartition/rescale:** migrate state cleanly; the same key must never split into two independent "authoritative" states.

Skew mitigation includes **source-side partial aggregation**, splitting hot keys into technical subkeys and **merging back**, range/hash partitioning, or engine-supported salting. Splitting keys without a sound merge step corrupts metric semantics.

## 9. Correctness Across Spills, Checkpoints, and Retries

When memory fills, **writing partials to disk is not enough** if jobs can crash anytime. For example:

```text
1. Worker updates state for 100 events.
2. Worker writes partial P1 to storage.
3. Worker crashes before committing offset.
4. On restart, the 100 events replay.
5. If P1 remained active and worker writes P2 for those same 100 events,
   merging P1+P2 double-counts them.
```

A preservation protocol is needed:

| Component | What Must Be Recorded |
| --- | --- |
| **Source** | Snapshot or processed topic/partition/offset |
| **Partial spill** | `runId`, partition, attempt/sequence, key range, count, checksum, commit status |
| **State checkpoint** | Finalized state paired with source progress |
| **Sink** | Result key `(groupKey, outputVersion)`, idempotent upsert/transaction |
| **Recovery** | Use only committed partials, or restore aligned state and source offsets |
| **Reconciliation** | Contributing event counts and sums remain identical before/after spill and merge |

**Exactly-once effect** cannot be inferred from using `HashMap`, `ArrayDeque`, spill files, or checkpoints in isolation. Correctness depends on coordinating source, state, spill writes, and sink.

**Spills can also fail:** disk full, permission errors, corrupt or truncated files, unavailable storage. On write failure, never clear RAM state and report success. In the demo, `IOException` bubbles up to fail the run; production must recover from consistent snapshots/offsets rather than blindly retrying a write that may have partially succeeded.

## 10. Observing and Verifying Memory Limits

A trustworthy bound must be **measured and alerted**, not just hardcoded as constants.

| Metric | Question Answered | Investigation Signal |
| --- | --- | --- |
| `active_state_keys` | How many keys sit in RAM / state backend? | Climbs over time even after old windows closed |
| `state_bytes` | How many bytes does state occupy? | Exceeds budget or value sizes bloated |
| `pending_records`, `pending_bytes` | How many records are queued? | Nearing capacity; rising p99 wait age |
| `pending_age_p95/p99` | How long do records wait? | Reference source or consumer slowed down |
| `input_rate`, `output_rate` | Does processing keep up with sources? | Sustained `λ > μ` |
| `source_lag`, `watermark_lag` | How large are backlogs and event-time lag? | Windows unable to finalize |
| `spill_count`, `spill_bytes` | Is state spilling heavily to disk? | Rising I/O, slowing merges |
| `spill_errors`, `free_disk_bytes` | Is temp storage reliable? | Failing partials, job failure risk |
| `checkpoint_duration`, `checkpoint_failures` | Can state recover cleanly? | Checkpoints taking longer than target interval |
| `hot_key_share`, `skew_ratio` | Is a partition/key overloaded? | One worker saturated while others idle |
| `duplicate_count`, `late_count`, `rejected_count` | Are replays/lateness/errors eroding correctness? | Spikes after TTL or partition changes |

Beyond `heapUsed`, watch **GC pauses, allocation rates, off-heap/direct buffers, state-backend caches, process RSS, and disk I/O**. Shrinking heap `HashMap`s may shift pressure to RocksDB, native memory, or disk—total system resources remain finite.

### 10.1. Functional Invariants and Resource Bounds

For the finalized sample batch with **contracted non-duplicate inputs**:

```text
received = accepted + rejected
accepted = included + excluded
sum(partial.count) = included
sum(partial.sum) = sum(amountVnd of included events)

pendingQueueSize <= MAX_PENDING
activeGroupCount <= MAX_ACTIVE_GROUPS
```

After merging:

```text
sum(finalGroup.count) = sum(partial.count)
sum(finalGroup.sum)   = sum(partial.sum)
```

When pipelines involve **duplicate deliveries, pending references, retries, or overlapping windows**, adapt the equations. For instance, with mutually exclusive branches:

```text
received = acceptedUnique + duplicates + rejected + pending
```

For streaming, reconcile at **aligned checkpoint/offset boundaries and result versions**—never compare the latest raw arrival count against an earlier finalized window total.

Count-only reconciliation is insufficient: a job could drop one partial and duplicate another while counts still match. Verify **identities/sources, total amounts, checksums/manifests, and group keys** as needed; checksums do not replace trusted storage or cryptographic signatures.

### 10.2. Boundary Tests

| Scenario | Required Outcome |
| --- | --- |
| Empty input | Emits no bogus numbers; does not wait forever |
| Single group with 1 million events | Group state stays small; queue remains bounded |
| Every event creates a new key | Active keys never exceed ceiling; partials spill and merge or pipeline stops safely |
| Old group recurs after spill | Merged result equals direct full-dataset calculation |
| Queue hits capacity | Producer throttles, waits with bound, or routes to durable queue; no silent drops |
| Record with massive payload | Byte/line size bounds enforced, not just record counts |
| Reference source down for 1 hour | Pending grows boundedly; timeouts obey contract |
| Dedup TTL shorter than replay window | Flags double-count risk; never claims exactly-once |
| Sliding window / late events | Results respect membership/lateness; state cleans up on time |
| Crash after spill, before offset commit | Recovery does not double-count active partials |
| Temp disk exhausted | Never publishes incomplete output; errors, throttles, or rolls back safely |
| Single key owns 90% of input | No worker breaches budget unalerted |

## 11. Common Mistakes

| Mistake | Why It Is Dangerous | Better Design |
| --- | --- | --- |
| Using `collect(toList())` on huge inputs | Retains entire input in RAM | Stream line-by-line or chunk-by-chunk with bounded pipeline |
| Using `groupingBy` on unbounded streams | State has no closing boundary | Keyed/windowed state with managed lifecycles |
| Raising `-Xmx` without bounding keys | Only delays the next OOM | Bound cardinality, TTL, and spilling |
| Calling `HashMap.clear()` near OOM | Loses accumulated totals | Spill/merge partials or finalize windows per contract |
| Ignoring `queue.offer` return value | Drops records silently on full queues | Check return value and apply backpressure/retries |
| Setting dedup TTL too short | Replayed events get counted again | Align TTL with replay horizon or use durable idempotency |
| Evicting pending join immediately without R | Emits `LEFT_ONLY` prematurely | Wait per watermark/timeout with updates and audit trail |
| Bounding record counts without byte limits | Oversized records still cause OOM | Bound bytes, field lengths, and buffers |
| Merging partials in an unbounded map | Shifts OOM to the merge phase | External sort/group, partitioning, or state store |
| Retrying spills without attempt IDs | Same partial may be summed twice | Manifests, transactions/checkpoints, idempotent publishing |
| Adding workers without addressing hot keys | One partition stays bottlenecked | Partial combiners, mergeable salting, repartitioning |
| Using `processingTime` instead of event time | Backpressure shifts window assignments | Preserve event time and explicit lateness policies |

## 12. Practice Exercises

**Exercise 1 — Memory estimation.** A pipeline retains 800,000 active keys at an estimated 250 bytes each, plus a queue of 50,000 events averaging 600 bytes. Estimate total RAM for both before runtime overhead and buffers. Why is a 256 MB heap unsafe?

**Exercise 2 — Backlog rate.** Source sends 12,000 events/s while consumer handles 9,500 events/s. Without backpressure, how many events accumulate in 2 minutes? What happens with a 30,000-event queue if the source is a durable broker?

**Exercise 3 — Partial aggregation.** Two partials share key `(2026-11-29, VIP)`: A has `count=2, sum=300`, B has `count=3, sum=175`. Compute the final total. If A was written twice due to a retry, how do you prevent double-counting?

**Exercise 4 — TTL and replay.** Dedup state retains IDs for only 30 minutes, yet the broker can replay up to 2 days back. Explain the resulting bug and propose two fixes with different trade-offs.

**Exercise 5 — Pending join.** Payment L arrives at 10:03, customer R at 10:08. If memory allows only 1,000 pending records while 50,000 unmatched Ls arrive, propose how to avoid OOM without falsely flagging 49,000 records as errors.

**Exercise 6 — Windows and limits.** With 100,000 customers and 12 concurrently open event-time windows where each customer can appear in all windows, estimate worst-case state keys. Propose one way to reduce window counts or offload state from RAM without corrupting event time.

**Exercise 7 — Program verification.** Using the Java example's dataset, explain why `peakPending=3`, `peakActiveGroups=2`, `evictions=5`, and `partialRows=7`. Why does the program still hit a memory limit in the final merge if real inputs contain 10 million groups?

**Self-check hints:** Ex 1: state ~**200 MB**, queue ~**30 MB**, totaling **230 MB** before overhead and headroom; Ex 2: `(12,000−9,500)×120=300,000` events—the queue fills quickly and the consumer must throttle while letting the broker hold backlog; Ex 3: `count=5, sum=475`, each partial applied at most once; Ex 4: extend retention or use durable idempotency/replay reconciliation; Ex 5: backpressure and a durable pending store; Ex 6: up to ~**1.2 million keys**; Ex 7: partials equal 5 evictions plus 2 remaining groups, while the final `TreeMap` still grows with distinct groups so external merge or an appropriate backend is required.

### Key Takeaways

- Memory grows due to **active keys, queues, pending joins, deduplication state, and intermediate collections**—not solely object leaks.
- **Count and byte limits**, RAM budgets, throughput/lag metrics, and backpressure must be designed upfront; full queues **must never silently drop data**.
- **Spilling and partial aggregation** keep hot groups within finite RAM, yet require valid merges, durable persistence, and retry-safe uniqueness. Final merge phases must bound memory too.
- **TTL, watermarks, and state eviction** are correctness decisions: late data, replays, and pending joins demand explicit policies rather than evicting purely because memory is tight.
- Across batch, streaming, and distributed pipelines, coordinating **state backends, partitioning, checkpoints, idempotency, backpressure, error paths, and reconciliation invariants** bounds resources while keeping results accurate.
