# Choosing Algorithms Based on Real Data Distribution

Two pipelines both receive one million events and both ask to "aggregate revenue by key," yet they may require completely different strategies:

- Pipeline A has only **10 group keys**, each occurring frequently. A tiny `HashMap<GroupKey, SumCount>` solves it in one pass.
- Pipeline B has **900,000 distinct group keys**. The exact same `groupingBy` inserts nearly a million entries into memory, exhausting JVM heap even though average time complexity remains near `O(N)`.
- Pipeline C has 100 keys, yet **70% of all events hit a single key**. Map RAM stays tiny, while the single worker handling that hot key becomes a distributed bottleneck.

Therefore, "picking the optimal algorithm" requires more than memorizing Big-O formulas. You must understand **key distribution, record sizes, skew, join match ratios, source ordering, late data, and resource limits** for your exact workload.

This lesson belongs to the **Algorithms and Resources** chapter of **DATA_PROCESSING**. Learners will choose strategies for normalization, filtering, transformation, grouping, joining, sorting, and aggregation using **Java Collections and the Stream API**, distinguishing decisions across **batch, streaming, and distributed processing** while accounting for state, time windows, backpressure, failures, and reconciliation.

## 1. Data Distribution Matters More Than a Single Average

Let `N` be input event count, `U` be distinct key count, and `f(k)` be the frequency of key `k`. Measurements to inspect:

| Metric | Example | Why It Affects Algorithm Choice |
|---|---|---|
| **Total records `N`** | 10M events/day | Determines scan, sort, I/O, and network cost |
| **Distinct keys `U`** (*cardinality*) | 10 groups vs 9M groups | Determines hash aggregation state size |
| **Hot-key share** | `max f(k) / N = 70%` | Exposes skew where one worker/partition overloads |
| **Record size distribution** | Median 500 B; p99 50 KB | Guides byte-based vs count-based chunks/buffers |
| **Filter selectivity** | Only 2% are eligible `PAID` events | Early filtering slashes downstream join/sort work |
| **Join multiplicity** | One fact matches 1 vs 100 dimension rows | Estimates output explosion and duplication risk |
| **Pre-existing order** | Data already sorted by `customerId` | Enables lower-RAM sort-merge or streaming grouping |
| **Arrival rate & burstiness** | Mean 2,000/s; peak 40,000/s | Governs queues, backpressure, and peak provisioning |
| **Event-time lateness** | 95% within 1 min, 1% after 1 day | Governs state retention, windows, and lateness policies |
| **Per-tenant/partition share** | One tenant drives 60% of load | Causes hot keys or oversized partitions |

**Averages hide distribution tails.** A 600 B mean record size does not keep you safe if occasional records carry 20 MB payloads. Likewise, "average 10 records per key" can hide one key with a million events while most keys have one event.

### 1.1. Three Distribution Shapes to Recognize

```text
Few keys, many records per key:
VIP    ####################
NEW    ############
TRIAL  #####

Many keys, nearly one record per key:
K1  #  K2  #  K3  #  K4  #  K5  #  ... K900000 #

Hot key plus long tail:
HOT   ########################################
K2    ##
K3    ##
K4    #
... thousands of low-frequency keys
```

All three shapes can share the **exact same `N`** yet hit totally different bottlenecks: few keys suit hash aggregation, high cardinality requires spill/sort/state stores, and skew forces load-distribution changes.

### 1.2. Distributions Shift Over Time

An algorithm running smoothly on weekdays can fail during a promotional campaign; a dimension table fitting in RAM yesterday can grow 20× after a new integration. Base choices on **realistic workload profiles and adaptability**, never hardcoding "there are always ~100 keys/day."

Tie measurements to **sourceVersion, schemaVersion, time range, tenant, and filter rules**. Never compare a raw-event histogram against post-filter revenue keys without remembering they represent different subsets.

## 2. Turning Observations into CPU, RAM, I/O, and Network Estimates

A rough yet practical planning model:

```text
M_hash ≈ U × (bytesPerKey + bytesPerAccumulator + overhead)
         + buffer + allocationHeadroom

M_queue ≈ queuedRecords × bytesPerQueuedRecord

backlogGrowthPerSecond ≈ max(0, inputRate - serviceRate)

joinOutputPairs = sum_k (leftFrequency(k) × rightFrequency(k))
```

Byte sizes must be **measured or conservatively estimated**; `HashMap`, `String`, `BigDecimal`, and Java object overhead are substantial. Never take compressed file sizes on disk as actual heap usage of parsed objects.

Suppose 1,000,000 keys each consume 240 B on average for key, accumulator, and overhead: state alone takes ~**240 MB**, before buffers, GC headroom, dedup state, join tables, and runtime heap. On a 512 MB heap, assuming "records are only a few hundred bytes so it will fit" is hazardous.

### 2.1. Big-O Still Matters, Yet Is Insufficient

| Algorithm / Operation | Typical Cost | Memory to Watch | Distribution Sensitivity |
|---|---|---|---|
| Sequential filter/map | `O(N)` | `O(1)` or bounded buffers | Selectivity and per-record function cost |
| Hash aggregation | Expected `O(N)` with good hashing | `O(U)` state | **Cardinality** and state footprint |
| In-RAM sort | `O(N log N)` | Typically `O(N)` data/buffers | Record sizes, key distribution, existing order |
| External merge sort + group | Multi-pass sort/merge | Bounded by chunk & fan-in; output streams | I/O, run count, key count, record sizes |
| Hash join | Expected near `O(L + R + outputPairs)` | Build-side index and outputs | Build size, duplicate keys, skew |
| Sort-merge join | Sort cost + key-group scans | Bounded by runs/buffers; may hold duplicate groups | Input ordering and join multiplicity |
| Top-K via heap | `O(N log K)` | `O(K)` | K, tie-breakers, element sizes |
| Exact distinct via set | Expected `O(N)` | `O(U)` | Huge distinct counts |
| Window aggregation | Scales with event rate & open windows | Key/window state | Lateness, key counts, overlapping windows |

These complexities are **typical models**, not universal runtime guarantees. For instance, a hash join can emit massive outputs when one left key matches many right rows; fast hash probes **do not eliminate output generation cost**.

### 2.2. Disk I/O and Network Exchange Costs

On one machine, external sort trades multiple sequential disk passes to keep heap bounded. On a cluster, shuffling raw data by `GroupKey` costs network transfer, serialization, and receiver state.

For example, with 100 keys where workers compute local `(count,sum)`, **partial aggregation before shuffle** ships a few hundred rows instead of millions of events. Conversely, if every record has a unique key, partial aggregation barely shrinks row counts and extra map/object overhead can slow execution down.

## 3. Profile Data Before Choosing an Algorithm

Separate **measurement** from **planning**:

```mermaid
flowchart TD
    A["Lock workload scope & metric contracts"] --> B["Profile: size, cardinality, skew, selectivity, lateness"]
    B --> C["Set RAM, CPU, I/O, network, latency budgets"]
    C --> D{"Data fits state/buffers?"}
    D -->|"Yes"| E["Hash / in-memory / partial aggregation"]
    D -->|"No"| F["External sort, spill, state backend, partitioning"]
    E --> G{"Hot keys or join fan-out?"}
    F --> G
    G -->|"Yes"| H["Hot-key mitigation / cardinality checks"]
    G -->|"No"| I["Standard execution plan"]
    H --> J["Benchmark on representative distributions"]
    I --> J
    J --> K["Monitor thresholds, fallbacks, verify & observe"]
```

### 3.1. Sampling Must Be Representative and Bounded

If a source is sorted by tenant or timestamp, sampling the **first 1,000 rows** might see only one tenant and badly misestimate cardinality, segments, and skew. Instead:

1. Use random or reservoir sampling on finite sets; in streams, sample across time windows with defined sampling rates.
2. **Stratify** samples by tenant, partition, hour/day, event type, or payload size when workloads are multimodal.
3. Measure **quantiles** of payload size and processing cost—not just means; track p95/p99 and observed maxima.
4. Build histograms / top hot keys on the actual grouping keys; never mix raw input metrics with post-filter subset metrics.
5. Record estimated `U` (using approximate distinct sketches if permitted) alongside error/confidence bounds.

**A small sample cannot prove real-world `U` stays small.** A million-row dataset can start with 10,000 events for one key followed by 900,000 distinct keys. Therefore, beyond profile-driven planning, enforce **runtime hard limits** and **safe fallback paths** when assumptions break.

### 3.2. Distinguish Exact Profiling from Approximate Profiling

- `HashMap<GroupKey,Long>` counts frequencies exactly up to `U` keys; unsuitable for **full profiling** if `U` itself exceeds RAM.
- Reservoir sampling uses bounded memory with statistical uncertainty; if the source evolves over time, refresh profiles.
- Count-Min Sketch estimates frequencies in fixed space, yet suffers hash collisions and one-sided error; never report it as exact counts.
- HyperLogLog estimates distinct keys within error tolerances; useful for budgeting or alerting, **not** for exact contractual distinct counts.
- Heavy-hitter algorithms spot dominant keys, though you must understand denominators and missed-tail bounds.

Sampling and sketches inform **execution planning**; final financial outputs must always be computed from valid data using contractually accurate algorithms.

## 4. Choosing Grouping and Aggregation Algorithms

### 4.1. Few Keys, Compact Accumulator: Hash Aggregation

When `U` is small and `Stats` has near-constant size, a map is natural:

```java
record Stats(long count, java.math.BigDecimal sum) {
    Stats plus(Stats rhs) {
        return new Stats(count + rhs.count, sum.add(rhs.sum));
    }
}

Map<GroupKey, Stats> totals = new java.util.HashMap<>();
for (Event e : events) {
    totals.merge(
        e.group(),
        new Stats(1, e.amount()),
        Stats::plus
    );
}
```

Benefits: single scan, fast expected lookup/update, clean partial merging. Conditions: `U × bytesPerState` fits **real memory budgets**, and inputs are validated/deduplicated before summing. If `countDistinct` embeds a `HashSet<customerId>` inside every accumulator, memory scales not with group count alone, but with **total distinct customers across all groups**.

### 4.2. Many Keys, Insufficient RAM: Sort/Group or Spillable State

When `U` approaches `N`, a global `groupingBy` retains nearly as many entries as input rows. Alternatives:

- **External sort by key:** read RAM-sized chunks, sort each, spill runs to storage, k-way merge; emit each finished group when the key changes. Merge memory never needs to retain all final groups.
- **Partitioned hash aggregation:** hash-partition by key and aggregate each partition independently, spilling or using state backends if any partition is still too big.
- **Disk-backed state store:** keep hot entries in a bounded cache while cold keys reside in durable storage.
- **Partial aggregation:** process segments and write partials tagged with `runId`/checksums; merge partials per key exactly once.

**Switching from `HashMap` to `TreeMap` does not solve memory limits.** Both hold one entry per key. `TreeMap` orders keys with `O(log U)` updates while `HashMap` averages near `O(1)`, yet both scale state linearly with cardinality.

### 4.3. Top-K vs Full Sort

If you only need the **100 largest transactions**, maintain a size-100 min-heap in roughly `O(N log 100)` time and `O(100)` memory instead of sorting everything. If you must output **all transactions in order**, a Top-K heap cannot solve it.

Define tie-breakers (e.g., amount then eventId) for equal scores. If computing Top-K **per tenant** across millions of tenants, "tiny size-K heap" multiplies into millions of heaps: watch the cardinality of the **Top-K grouping key**, not just `K`.

## 5. Choosing Join Algorithms by Two-Sided Distribution

Joins often drive the biggest shifts in both memory and **output row counts**.

| Distribution / Condition | Viable Option | Mandatory Check |
|---|---|---|
| Dimension fits in every worker's RAM | Broadcast hash join | Multiply memory by worker count; consistent reference snapshot |
| One build side fits RAM, both unsorted | Hash join | Estimate build footprint, duplicate keys, output fan-out |
| Both huge, shared join key | Partitioned hash join | Repartition by exact key, spill and skew |
| Both huge, sortable or pre-sorted | Sort-merge join | Identical comparators, duplicate-key groups, I/O and temp files |
| Right table tiny or indexed lookup | Bounded indexed lookup / nested loop | Request counts, latency, retries, rate limits |
| Large hot keys on both sides | Dedicated skew strategy | Measure `L(k)×R(k)`, cap output, avoid pair explosion |

A `PAID` fact matching two dimension rows for the same `customerId` emits **two pairs** and doubles revenue. No join algorithm fixes a contract that **intended many-to-one yet had non-unique dimensions**. Verify uniqueness or pick the effective dimension version at event time.

### 5.1. Join Skew Differs from Grouping Skew

In grouping, a hot key pounds one accumulator. You can split it across **partial subkeys** and merge afterward when operations are associative (like count/sum).

In joins, a hot key with `L(k)=100,000` and `R(k)=100` emits **10 million pairs**. Salting keys arbitrarily drops valid pairs. Hot-key join techniques must **split one side while replicating the matching side in a controlled way** so every valid pair emits once. If the true output is simply huge, revisit business requirements or materialization—never "optimize" by silently dropping pairs.

### 5.2. Operation Order Affects Cost

If a `PAID` filter keeps only 5% of events, filtering **after contract validation** yet **before joining** slashes join volume. Yet if a data-quality report must validate references for **all order statuses**, filtering early hides missing references on `CANCELLED` orders. Separate **data quality** goals from **query optimization** goals.

## 6. Java 17 Example: Profile-Driven Aggregation with State Limits

This self-contained example demonstrates three distributions:

1. **`SKEW_WITHIN_BUDGET`:** 16 `PAID` transactions across just 6 groups, with one group driving 50% of transactions. Hash aggregation fits the 6-key cap, while profiling flags skew if distributed.
2. **`HIGH_CARDINALITY`:** 12 transactions across 12 distinct keys. Even the small sample hits the state threshold, so the planner picks sorted scanning upfront.
3. **`LATE_NEW_KEYS`:** the first 8 transactions share one key, followed by new keys. The initial sample **fools** the planner; bounded hashing detects the budget breach and falls back safely instead of growing an unbounded Map.

The code uses small `List` instances and `stream().sorted()` to illustrate **semantic equivalence** between the two aggregation paths. **This is not a production external sort**: `sorted()` and `List` use RAM proportional to rows, and output `TreeMap` retains final groups. On real out-of-RAM datasets, replace `SORT_SCAN` with **disk run generation + k-way merge + sequential group output**, never loading the source into a `List`.

### 6.1. Data Contract

Input contains 19 deliveries: **16 unique valid `PAID` events**, one valid `CANCELLED` event excluded from revenue, one duplicate `PAID` delivery, and one contract-violating negative amount. Dedup key is `(tenantId,eventId)`. Customer segments come from a **complete, unique dimension snapshot keyed by `(tenantId,customerId)`**. Offset timestamps normalize to `Instant` and business date in `Asia/Ho_Chi_Minh`.

| Group Key on 2026-11-29 | `PAID` Events | Total VND | Share of `PAID` Events |
| --- | ---: | ---: | ---: |
| T1 / VIP | 8 | 850 | 50% |
| T1 / NEW | 3 | 150 | 18.75% |
| T1 / TRIAL | 1 | 10 | 6.25% |
| T2 / VIP | 2 | 500 | 12.5% |
| T2 / NEW | 1 | 40 | 6.25% |
| T3 / TRIAL | 1 | 5 | 6.25% |
| **Total** | **16** | **1,555** | **100%** |

Exact outputs must preserve **16 contributions**, **6 group keys**, and **1,555 VND**, regardless of which execution branch the planner picks.

### 6.2. Complete Source Code

Save as `DistributionAwareProcessingDemo.java` in a Java 17 environment:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class DistributionAwareProcessingDemo {
    record CustomerKey(String tenant, String customer) {}
    record EventKey(String tenant, String eventId) {}
    record Raw(String sourceRef, String eventId, String tenant,
               String customer, String status,
               String amountText, String eventTimeText) {}

    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) return byDay;
            int byTenant = tenant.compareTo(other.tenant);
            return byTenant != 0
                    ? byTenant : segment.compareTo(other.segment);
        }
    }

    record Event(EventKey id, String customer, String status,
                 BigDecimal amount, Instant time, GroupKey group) {}

    record Stats(long count, BigDecimal sum) {
        static Stats zero() { return new Stats(0, BigDecimal.ZERO); }
        Stats plus(Stats other) {
            return new Stats(count + other.count, sum.add(other.sum));
        }
    }

    record Profile(int sampledRows, int distinctKeys,
                   double largestKeyShare) {}
    enum Algorithm { HASH, SORT_SCAN }
    record Execution(Algorithm algorithm,
                     boolean switchedAfterLimit,
                     Map<GroupKey, Stats> groups) {}

    record Prepared(List<Event> included, int received, int accepted,
                    int duplicate, int rejected, int excluded) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }
    static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String code) {
        if (text == null || text.isBlank()) throw new DataProblem(code);
        return text.trim();
    }

    static Event normalize(
            Raw raw, Map<CustomerKey, String> segmentByCustomer) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(raw.customer(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountText(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant when;
        try {
            when = OffsetDateTime.parse(
                required(raw.eventTimeText(), "MISSING_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_TIME");
        }
        String segment = segmentByCustomer.get(
            new CustomerKey(tenant, customer));
        if (segment == null) throw new DataProblem("UNKNOWN_CUSTOMER");

        GroupKey group = new GroupKey(
            when.atZone(ZONE).toLocalDate(), tenant, segment);
        return new Event(new EventKey(tenant, id),
                         customer, status, amount, when, group);
    }

    static Prepared prepare(
            List<Raw> raw, Map<CustomerKey, String> segments) {
        Map<EventKey, Event> unique = new LinkedHashMap<>();
        int duplicates = 0, rejected = 0;
        for (Raw input : raw) {
            Event event;
            try {
                event = normalize(input, segments);
            } catch (DataProblem ex) {
                rejected++;
                // Production writes sourceRef + reason to quarantine.
                continue;
            }
            Event previous = unique.putIfAbsent(event.id(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicates++;
                } else {
                    rejected++; // CONFLICTING_EVENT_ID
                }
            }
        }
        List<Event> included = unique.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();
        int excluded = unique.size() - included.size();
        return new Prepared(included, raw.size(), unique.size(),
                            duplicates, rejected, excluded);
    }

    // Profiles input capped at sampleRows.
    // First-N is for demo only; production should sample representatively.
    static Profile profile(List<Event> events, int sampleRows) {
        int n = Math.min(events.size(), sampleRows);
        Map<GroupKey, Long> frequencies = events.stream()
            .limit(n)
            .collect(Collectors.groupingBy(
                Event::group, Collectors.counting()));
        long largest = frequencies.values().stream()
            .mapToLong(Long::longValue).max().orElse(0);
        return new Profile(
            n, frequencies.size(),
            n == 0 ? 0 : (double) largest / n
        );
    }

    // Key-bounded hash. Null signals planner to fall back.
    static Map<GroupKey, Stats> tryBoundedHash(
            List<Event> events, int maxKeys) {
        Map<GroupKey, Stats> result = new HashMap<>();
        for (Event event : events) {
            GroupKey key = event.group();
            if (!result.containsKey(key) && result.size() >= maxKeys) {
                return null; // Stop allocating state past budget.
            }
            result.merge(key, new Stats(1, event.amount()), Stats::plus);
        }
        return new TreeMap<>(result);
    }

    // In-RAM sort/scan for logic illustration only.
    // On large data: replace sorted().toList() with external merge.
    static Map<GroupKey, Stats> sortScan(List<Event> events) {
        List<Event> sorted = events.stream()
            .sorted(Comparator.comparing(Event::group)
                    .thenComparing(e -> e.id().eventId()))
            .toList();

        Map<GroupKey, Stats> output = new TreeMap<>();
        GroupKey currentKey = null;
        Stats current = Stats.zero();
        for (Event event : sorted) {
            if (currentKey != null
                    && !currentKey.equals(event.group())) {
                output.put(currentKey, current);
                current = Stats.zero();
            }
            currentKey = event.group();
            current = current.plus(
                new Stats(1, event.amount()));
        }
        if (currentKey != null) output.put(currentKey, current);
        return output;
    }

    static Execution aggregateAdaptive(
            List<Event> events, int sampleRows, int maxKeys) {
        if (maxKeys < 1 || sampleRows < 1) {
            throw new IllegalArgumentException("INVALID_LIMITS");
        }
        Profile sample = profile(events, sampleRows);
        if (sample.distinctKeys() >= maxKeys) {
            return new Execution(
                Algorithm.SORT_SCAN, false, sortScan(events));
        }
        Map<GroupKey, Stats> hashed =
            tryBoundedHash(events, maxKeys);
        if (hashed != null) {
            return new Execution(Algorithm.HASH, false, hashed);
        }
        // Fallback must safely re-read an immutable source.
        return new Execution(
            Algorithm.SORT_SCAN, true, sortScan(events));
    }

    // Reference using a separate strategy to verify DEMO results.
    // Not a bounded-memory reference for massive datasets.
    static Map<GroupKey, Stats> reference(List<Event> events) {
        return events.stream().collect(Collectors.groupingBy(
            Event::group,
            TreeMap::new,
            Collectors.reducing(
                Stats.zero(),
                e -> new Stats(1, e.amount()),
                Stats::plus
            )
        ));
    }

    static void assertSame(
            Map<GroupKey, Stats> actual,
            Map<GroupKey, Stats> expected) {
        Set<GroupKey> allKeys = new TreeSet<>();
        allKeys.addAll(actual.keySet());
        allKeys.addAll(expected.keySet());
        for (GroupKey key : allKeys) {
            Stats a = actual.get(key);
            Stats b = expected.get(key);
            if (a == null || b == null
                    || a.count() != b.count()
                    || a.sum().compareTo(b.sum()) != 0) {
                throw new IllegalStateException(
                    "AGGREGATE_MISMATCH: " + key);
            }
        }
    }

    static long totalCount(Map<GroupKey, Stats> data) {
        return data.values().stream().mapToLong(Stats::count).sum();
    }
    static BigDecimal totalSum(Map<GroupKey, Stats> data) {
        return data.values().stream().map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void report(String label, List<Event> events,
                       int sampleRows, int maxKeys) {
        Profile p = profile(events, sampleRows);
        Execution execution =
            aggregateAdaptive(events, sampleRows, maxKeys);
        assertSame(execution.groups(), reference(events));
        if (totalCount(execution.groups()) != events.size()) {
            throw new IllegalStateException("COUNT_NOT_PRESERVED");
        }

        System.out.printf(Locale.ROOT,
            "%s sample=%d distinct=%d hotShare=%.0f%% "
            + "algorithm=%s switched=%s groups=%d count=%d sum=%s%n",
            label, p.sampledRows(), p.distinctKeys(),
            100 * p.largestKeyShare(),
            execution.algorithm(), execution.switchedAfterLimit(),
            execution.groups().size(), totalCount(execution.groups()),
            totalSum(execution.groups()).toPlainString());
        if (label.equals("SKEW_WITHIN_BUDGET")) {
            execution.groups().forEach((key, stats) ->
                System.out.printf(
                    "%s | %s | %s | count=%d sum=%s VND%n",
                    key.day(), key.tenant(), key.segment(),
                    stats.count(), stats.sum().toPlainString()
                )
            );
        }
    }

    static Raw raw(String eventId, String tenant,
                   String customer, String status, String amount) {
        return new Raw("sample#" + eventId, eventId, tenant,
            customer, status, amount, "2026-11-28T17:05:00Z");
    }

    public static void main(String[] args) {
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C3"), "TRIAL",
            new CustomerKey("T2", "C1"), "VIP",
            new CustomerKey("T2", "C2"), "NEW",
            new CustomerKey("T3", "C1"), "TRIAL"
        );
        List<Raw> received = List.of(
            raw("E1",  "T1", "C1", "PAID", "100"),
            raw("E2",  "T1", "C2", "PAID", "50"),
            raw("E3",  "T1", "C1", "PAID", "120"),
            raw("E4",  "T2", "C1", "PAID", "200"),
            raw("E5",  "T1", "C1", "PAID", "80"),
            raw("E6",  "T1", "C3", "PAID", "10"),
            raw("E7",  "T1", "C1", "PAID", "150"),
            raw("E8",  "T1", "C2", "PAID", "75"),
            raw("E9",  "T1", "C1", "PAID", "90"),
            raw("E10", "T2", "C1", "PAID", "300"),
            raw("E11", "T1", "C1", "PAID", "110"),
            raw("E12", "T2", "C2", "PAID", "40"),
            raw("E13", "T1", "C1", "PAID", "130"),
            raw("E14", "T3", "C1", "PAID", "5"),
            raw("E15", "T1", "C2", "PAID", "25"),
            raw("E16", "T1", "C1", "PAID", "70"),
            raw("E17", "T1", "C1", "CANCELLED", "999"),
            new Raw("sample#duplicate", "E3", "T1", "C1",
                " paid ", "120", "2026-11-29T00:05:00+07:00"),
            raw("E18", "T1", "C1", "PAID", "-10")
        );

        Prepared data = prepare(received, segments);
        if (data.received() != 19 || data.accepted() != 17
                || data.duplicate() != 1 || data.rejected() != 1
                || data.included().size() != 16
                || data.excluded() != 1) {
            throw new IllegalStateException("INPUT_RECONCILIATION_FAILED");
        }
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d%n",
            data.received(), data.accepted(), data.duplicate(),
            data.rejected(), data.included().size(), data.excluded());
        report("SKEW_WITHIN_BUDGET", data.included(), 8, 6);

        LocalDate day = LocalDate.of(2026, 11, 29);
        List<Event> highCard = new ArrayList<>();
        for (int i = 0; i < 12; i++) {
            String tenant = "T" + i;
            highCard.add(new Event(
                new EventKey(tenant, "H" + i),
                "C", "PAID", BigDecimal.ONE, Instant.EPOCH,
                new GroupKey(day, tenant, "ONE")
            ));
        }
        report("HIGH_CARDINALITY", highCard, 8, 6);

        List<Event> lateKeys = new ArrayList<>();
        for (int i = 0; i < 12; i++) {
            String segment = i < 8 ? "HOT" : "K" + (i - 8);
            lateKeys.add(new Event(
                new EventKey("T1", "L" + i),
                "C", "PAID", BigDecimal.ONE, Instant.EPOCH,
                new GroupKey(day, "T1", segment)
            ));
        }
        report("LATE_NEW_KEYS", lateKeys, 8, 3);
    }
}
```

Run in Java 17:

```text
javac DistributionAwareProcessingDemo.java
java DistributionAwareProcessingDemo
```

**Expected output:**

```text
received=19 accepted=17 duplicate=1 rejected=1 included=16 excluded=1
SKEW_WITHIN_BUDGET sample=8 distinct=4 hotShare=50% algorithm=HASH switched=false groups=6 count=16 sum=1555
2026-11-29 | T1 | NEW | count=3 sum=150 VND
2026-11-29 | T1 | TRIAL | count=1 sum=10 VND
2026-11-29 | T1 | VIP | count=8 sum=850 VND
2026-11-29 | T2 | NEW | count=1 sum=40 VND
2026-11-29 | T2 | VIP | count=2 sum=500 VND
2026-11-29 | T3 | TRIAL | count=1 sum=5 VND
HIGH_CARDINALITY sample=8 distinct=8 hotShare=13% algorithm=SORT_SCAN switched=false groups=12 count=12 sum=12
LATE_NEW_KEYS sample=8 distinct=1 hotShare=100% algorithm=SORT_SCAN switched=true groups=5 count=12 sum=12
```

In `HIGH_CARDINALITY`, each of the eight sampled events falls into a distinct group, so `largestKeyShare = 1/8 = 12.5%`. Java's `%.0f%%` format specifier rounds this when printing, displaying **13%**. That is the **sample share**, not necessarily the exact dataset-wide share.

**Result interpretation:**

- The real dataset has **19 deliveries**, 17 unique valid events, one duplicate, and one rejected. One valid `CANCELLED` sits outside revenue metrics. Hash aggregation needs only **6 group states**; even though one group receives 50% of events, the Map holds no extra entries.
- `HIGH_CARDINALITY` has 12 distinct keys. The initial sample already hits the 6-key limit, so the planner selects `SORT_SCAN`; verification confirms all 12 records and sum 12 are preserved.
- `LATE_NEW_KEYS` puts 8 identical keys upfront, fooling the sample into thinking hash is tiny. Later 4 new keys appear; `tryBoundedHash` refuses to exceed 3 states and **falls back**, proving runtime limits are needed even when initial profiles look rosy.
- `reference` computes results with `Collectors.groupingBy` over **small demo inputs** while both execution paths use different operators; outputs are verified across every key, count, and amount.

### 6.3. What This Example Deliberately Leaves Out

1. **Does not handle data larger than real RAM:** input `List`, `sorted().toList()`, and output `TreeMap` all live in RAM. Large workloads require replayable sources or persisted snapshots, external sort/merge, and sequential group emission.
2. **Fallbacks need safe source replay:** when `tryBoundedHash` returns `null`, incomplete hash state **must not be published**. Production must re-read from an immutable snapshot or emit partials under an explicit commit protocol—never mix partial results with fallback outputs.
3. **Key-count caps are not byte caps:** `maxKeys=6` is illustrative; production must bound record sizes, key lengths, state bytes, buffers, and reserve JVM/GC headroom.
4. **First-N sampling is biased:** `LATE_NEW_KEYS` was crafted specifically to show head samples mislead. Production profiling and benchmarks must span time, partitions, and tenants.
5. **No durable state or checkpoints:** dedup sits in `LinkedHashMap` with no transactional sink; restarts and replays require idempotency across source, state, and output.
6. **Not a Content QA or performance benchmark:** code assertions verify logical invariants; actual speed, heap, GC, and I/O require separate benchmarking on representative datasets.

## 7. Batch: Decision Table by Size and Data Traits

| Bounded Workload Shape | Typical Sound Algorithm | Signals to Switch Plan |
| --- | --- | --- |
| Few groups, many repeated records per group | Hash aggregation / partial hash | Map memory exceeds budget, hot-key CPU overload |
| Nearly unique keys | Sort-based aggregation, spill/state backend | Excessive runs/I/O; huge output size |
| Need only K largest results | Bounded min-heap Top-K | K or number of Top-K groups grows huge |
| Need full global sort | External merge sort when exceeding RAM | Insufficient temp disk, file handles, latency |
| Large fact, small unique dimension | Hash / broadcast join | Dimension larger than expected, mismatched snapshots |
| Both tables large | Partitioned hash join or sort-merge join | Skew, many-to-many pair explosion |
| Pre-sorted by key | Streaming group / merge join | Divergent comparators or normalization across sources |
| Highly skewed payload sizes | Byte-bounded chunks, bounded parser/buffers | Single giant record breaks limits |

No algorithm is universally "fastest." Sort-merge shines if data is already key-ordered, whereas hash join with spill fits better than sorting two massive unsorted inputs from scratch. Conversely, a hash join over an unexpectedly huge dimension can blow heap before aggregation even begins.

### 7.1. When Should Filtering and Normalization Move Earlier?

If a validity rule retains just 2% of records, early filtering slashes downstream I/O, network, and state. Still:

- **Validate before misclassifying records** so invalid records never vanish silently.
- **Deduplicate before summing** when sources have at-least-once delivery.
- **Normalize join/group keys consistently** (tenant, timezone, enum, currency); mismatched key formats distort distribution profiles too.
- **Check join cardinality** so one event never creates unintended multiple contributions.
- Never push a filter past a join or aggregation if reordering **alters query semantics**.

## 8. Streaming: Distributions Shift Window by Window

You cannot run `Collectors.groupingBy(...)` over an unbounded stream expecting a finite final result. Streaming algorithm selection balances **active keys, open windows, latency, and state lifetimes**.

Suppose each 5-minute tumbling window sees 100,000 customers, and allowed lateness keeps 12 windows active at once. `(customerId,windowStart)` can generate up to **1.2 million state entries** if every customer appears in every window. A hash aggregation fine for 100 batch groups may fail here.

### 8.1. Event Time, Watermarks, and State Cleanup

- **Event time** assigns events to windows, not worker processing time.
- **Watermarks** signal engine-assumed progress, never guaranteeing zero late arrivals remain.
- **Allowed lateness** dictates whether late events update old windows, quarantine, or trigger backfills.
- **TTL/state retention** must cover replays and lateness policies; purging early drops contributions or causes duplicates to re-count.
- With sliding windows, one event updates multiple windows; memory and update work must be budgeted by **membership**, not raw input rate alone.

If a hot key drives 70% of traffic in the evening vs 2% at noon, fixed partitioning or worker sizing based on **daily averages** will fall short. Profile **per window and per partition** to catch distribution shifts.

### 8.2. Backpressure: Never Drop Data as an Optimization

```text
inputRate  = 20,000 events/s
outputRate = 15,000 events/s

backlog grows ~5,000 events/s
after 60 seconds: +300,000 queued events
```

Buffering all waiting events in an unbounded `ArrayDeque` exhausts RAM. Use explicit capacity queues, backpressure signals to the source/broker, durable spools/buffers, or worker scaling. Pausing RAM ingestion **does not clear broker backlog**; monitor end-to-end lag and durability.

Never "trade accuracy" by dropping financial transactions to hit latency targets when business forbids it. If a telemetry workload explicitly permits sampling, document source, rate, and error bounds—never apply it silently to official revenue.

## 9. Distributed Processing: Optimizing Plans for Partitions and Hot Keys

Moving from one JVM to a cluster does not cure skew. Hash partitioning routes **every event for a key** to the same logical partition, so one hot key creates backlog and slow checkpoints even while 99 peer workers sit idle.

### 9.1. Partial Aggregation and Salting

For `count/sum`, you can add a technical subkey for hot keys:

```text
Hot key T1/VIP
    -> (T1/VIP, shard=0) -> partial count/sum
    -> (T1/VIP, shard=1) -> partial count/sum
    -> (T1/VIP, shard=2) -> partial count/sum

merge all partials back into business key T1/VIP
```

Valid only when the metric has an **associative merge** and each event enters exactly one subkey before summing. For averages, merge `(sum,count)` before dividing. For exact distinct, union **identifier sets** or design compatible state; adding shard distinct counts double-counts customers appearing across shards.

If data includes revisions or cancellations, updates for the same business key must coordinate to retract old contributions once; random per-delivery salting without event-identity tracking causes double counting.

### 9.2. Repartitioning and Rescaling

| Symptom | Action |
|---|---|
| One partition has high `inputRate` | Identify hot key/tenant; evaluate partial splitting |
| One partition has high `stateBytes` | Check cardinality, retention, spilled state |
| Heavy network shuffle | Push down filter/projection and early partial aggregation when semantically valid |
| More workers fail to raise throughput | Check hot keys, downstream sink, and network bottlenecks |
| Scaling out workers | Migrate/route state consistently; never allow two "authoritative" state copies |
| Task retries or speculative execution | Accept outputs/partials only from the committed attempt |

In distributed joins, co-partition both sides by the **exact join key** or broadcast the small side. Concluding "missing reference" merely because a local worker lacks the key is a bug when the partner lives on another partition.

## 10. Benchmarking and Observing for Evidence-Based Choices

Never pick algorithms from a microbenchmark over 10,000 objects. Measure across **real or representative synthetic distributions**.

### 10.1. Benchmark Workload Suite

| Workload | Test Goal | What to Watch |
|---|---|---|
| **Uniform low-cardinality** | 100 keys, millions of rows | Does hash aggregation actually save work? |
| **High-cardinality** | Nearly one key per record | Heap, GC, spill, file descriptors |
| **Hot-key skew** | 70–90% hitting one key | Per-partition p99 latency, throughput, checkpoints |
| **Long-tail payloads** | Occasional records 100× median size | Buffer bytes, max record cap, OOM/GC |
| **Burst traffic** | 10× input rate for minutes | Queues, backpressure, lag recovery |
| **Unmatched / high-fanout join** | Missing dimensions or many rows/key | Output size, completeness, duplicate amplification |
| **Late / out-of-order stream** | Events past window or stale revisions | State TTL, retractions, post-replay accuracy |
| **Failure / restart** | Crash mid-spill/commit/checkpoint | Zero lost or duplicated records |

### 10.2. Measuring Performance Properly

In Java, account for **JIT warm-up, GC, allocation rate, heap/off-heap, serialization time, and I/O**. Compare algorithms on identical hardware, configs, datasets, and outputs—never compare a warm cache against a cold start.

```text
Throughput: events/s, bytes/s
Latency: p50/p95/p99 end-to-end and per-stage
Memory: live heap, peak RSS, state bytes, allocation/GC
Storage: read/write bytes, spill bytes, file handles, disk free
Network: shuffle bytes, per-partition load
Correctness: accepted/rejected/duplicate, groups, counts, sums
Streaming: backlog, watermark lag, checkpoint duration/failures
```

**JMH** helps test small Java operations, yet microbenchmarks never replace full pipeline tests with parsing, joins, disk, network, skew, and sinks. Good theoretical complexity does not guarantee low latency under GC pressure or real I/O limits.

### 10.3. Adaptive Plans Need Thresholds and Safe Fallback Paths

A production planner rule might look like:

```text
If estimated stateBytes < 60% memoryBudget
    and peak headroom is sufficient:
        try hard-bounded hash aggregation
Else:
        choose external/grouping backend

When hash hits 100% hardLimit:
    stop accepting / record appropriate checkpoint
    switch to spill or re-read snapshot for external sort
    NEVER publish uncommitted partial state as final output
```

60% is **illustrative**, not a universal constant across JVMs; tune for object sizes, GC, threads, and runtime. Monitor **profile error and workload drift**. A planner without fallback still OOMs whenever today's distribution diverges from yesterday's.

## 11. Verifying Correctness Across Algorithm Changes

An optimization is valid only if it preserves **business semantics**.

Suppose a pipeline has normalized, deduplicated, and filtered `PAID`:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule

sum(group.count) = includedByRule
sum(group.amount) = sum(amount of included logical events)

for each groupKey in union(hashKeys, sortKeys):
    hash.count = sort.count
    hash.sum   = sort.sum
```

These equations assume mutually exclusive branches with no `PENDING`/`RETRYING`; if present, extend reconciliation at the same checkpoint/snapshot. For sliding windows, one event contributes across multiple windows by contract, so you cannot equate `sum(group.count)` directly to unique events without accounting for window membership.

**Compare both keys and counts**, not just grand monetary totals. Two groups can err in opposite directions (`+100` and `-100`) while the global total still balances. A many-to-many join can multiply rows drastically, so verify count and cardinality invariants before summing.

### 11.1. Correctness Through Retries and Fallbacks

| Plan Transition | What Must Be Preserved |
|---|---|
| Hash → sort-based aggregation | Every event counted once; uncommitted old partials never double-counted |
| Worker count change | Per-key state migrates with versioning; never two authoritative copies |
| Salting a hot key | Merge all shards to exact key; dedup before or after consistently |
| Spilling hash state to disk | Partials carry run IDs, checksums, commit status; recovery never duplicates |
| Batch to streaming | Event-time, watermarks, allowed lateness, and publication semantics defined |
| Hash join → sort-merge join | Identical output pairs including duplicates and unmatched rows per join type |
| Exact distinct → approximate | Only when contract permits error; rename/tag metric metadata |

Never quietly shorten dedup TTL to save RAM if the source can still replay events past TTL. Never alter timezones, filter predicates, or rounding rules merely because they lower cardinality or cost.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Picking hash aggregation because "`O(N)` is best" | Ignores `U` and state bytes | Measure cardinality, budget, enforce hard limits |
| Sampling first 1,000 rows of a tenant-sorted file | Biased on skew and distinct counts | Stratified/random sampling across time |
| Swapping `HashMap` for `TreeMap` to avoid OOM | `TreeMap` still holds `O(U)` state | External sort/spill/state backend |
| Assuming 100 keys means zero skew | One key can drive 90% of load | Track top-key share and hot partitions |
| Adding workers without changing partitioner | Hot key still hits one worker | Valid partial split/salting, improved partitioning |
| Sizing broadcast dimension from compressed file size | Parsed heap footprint is far larger | Measure real build-side size across workers |
| Estimating join cost as `L+R` only | Outputs can reach `L(k)×R(k)` | Estimate fan-out and cardinality |
| Using `distinct()` after a join to "fix" multiplication | Drops legitimate duplicates, hides source bugs | Fix keys, versioning, and join rules |
| Using `stream().sorted()` for out-of-RAM input | Stateful sort can buffer the whole dataset | External merge sort / spill-capable engine |
| Replacing Top-K with full sort | Wastes RAM/CPU when K is small | Bounded heap when only K items are needed |
| Dropping events when queues fill to preserve latency | Unreconcilable data loss | Backpressure / durable buffers / retries |
| Switching algorithms without reconciling outputs | Performance tweak breaks business numbers | Golden datasets; verify keys, counts, sums |

## 13. Applied Exercises

**Exercise 1 — Cardinality and RAM.** Two sets each hold 2 million transactions. Set A has 20 `GroupKey` values; Set B has 1.5 million `GroupKey` values. Assuming each state entry (key + accumulator) averages 200 B, estimate state RAM and choose an approach for each under a 256 MB state budget. Why is knowing `N=2 million` alone insufficient?

**Exercise 2 — Hot key.** Group `T1/VIP` receives 70% of 100,000 events/sec in a 10-worker cluster while other groups distribute evenly. Why does scaling from 10 to 20 workers fail to clear the bottleneck automatically? Design partial aggregation that merges `sum/count` accurately.

**Exercise 3 — Hash join fanout.** A fact table has 100,000 transactions for key `C1`; the dimension table has three rows for `C1`. How many inner-join pairs are emitted? If metrics expect one dimension row per fact, where must the fix happen?

**Exercise 4 — Top-K.** Out of 50 million records, a dashboard needs only the 100 highest-value transactions. Compare memory and complexity of a size-100 heap vs full sort; what changes if all 50 million records must be emitted in sorted order?

**Exercise 5 — Biased sample.** A log starts with 10,000 events sharing key HOT, followed by 500,000 events each with a distinct key. Why is choosing hash aggregation from the head of the file dangerous? Propose sampling, hard limits, and safe fallback.

**Exercise 6 — Backpressure.** Source arrives at 18,000 events/s while the pipeline processes 12,000 events/s. Over two minutes without throttling, how much does the backlog grow? If the in-RAM queue holds only 100,000 events, how must overflow be handled?

**Exercise 7 — Streaming.** There are 100,000 customer keys and 12 active windows. If every customer appears in every window, what is the max state entry count? Why can arbitrarily shortening TTL falsify metrics?

**Exercise 8 — Verifying algorithm switch.** Moving from hash aggregation to external sort, both sides report 10 million VND total, yet group A differs by `+200,000` and group B by `-200,000`. Which reconciliation catches this? After switching plans mid-run, how do you prevent double-counting already-processed partials?

**Self-check hints:** Ex 1: Set A state ~`20×200=4,000 B`, Set B ~`1,500,000×200=300 MB` (before buffers/overhead), exceeding 256 MB; Ex 2: HOT still routes to one partition unless partial splitting and merging are used; Ex 3: `100,000×3=300,000` pairs, fix dimension uniqueness/as-of lookup or allocation rules; Ex 4: `O(100)` heap vs large sort buffers; Ex 5: stratified sampling plus bounded fallback; Ex 6: backlog grows `(18,000−12,000)×120=720,000` events, exceeding a 100,000 queue without backpressure/brokers; Ex 7: up to **1.2 million state keys**; Ex 8: compare **the union of keys and per-group counts/sums** and commit only one partial version.

### Key Takeaways

- **Data distribution** governs algorithmic efficiency: cardinality, hot keys, payload sizes, join multiplicity, existing order, selectivity, burstiness, and lateness matter more than average `N`.
- **Hash aggregation** suits low cardinality fitting RAM; **external sort/spill/partitioned state** suits high cardinality. **Top-K** differs from full sort; **joins** require checking build size and duplicate-key fan-out.
- **Profiles only suggest plans.** Samples can mislead or go stale; enforce runtime hard limits, fallback paths, reliable replay/snapshots, and benchmarks across varied distribution shapes.
- In distributed systems, **skew/hot keys** bottleneck one worker even with spare cluster RAM and workers; partial aggregation/salting must pair with accurate merges and reconciliation.
- Across batch, streaming, and distributed pipelines, **backpressure, state lifetimes, watermarks, checkpoints, idempotency, and per-key count/sum checks** ensure resource optimization never sacrifices pipeline correctness.
