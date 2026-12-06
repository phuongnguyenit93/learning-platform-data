# Hot Keys, Skewed Distributions, and Load Imbalance

> **Chapter:** Distributed Processing  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **hot keys**, **data skew**, **load imbalance**, and **stragglers** in a multi-partition pipeline.
2. Explain why repartitioning with `hash(key) mod P` guarantees key co-location yet **does not** guarantee balanced work when key frequencies are skewed.
3. Analyze the costs of network shuffles, oversized partitions, hash aggregations, join fan-out, spill, checkpoints, and tail tasks delaying a stage.
4. Implement Java 17 simulations of naive partitioning and **salting + two-stage partial aggregation**, reconciling `SUM/COUNT` against direct execution.
5. Choose among local combiners, partition splitting, salting, broadcast joins, adaptive skew joins, disk spill, and key-strategy changes.
6. Identify operations that **must never** be split arbitrarily across shards: version/order-dependent CDC updates, `COUNT(DISTINCT)`, `first/last`, session windows, and order-sensitive ops.
7. Propose measurements, tests, idempotency, retry handling, and safe optimization plans across batch, streaming, and distributed systems.

## 2. The Problem: One Customer Dominates the Dataset

Suppose a pipeline ingests `PAID` transactions, normalizes fields, and computes `SUM(amountUsd)` and `COUNT(*)` by `customerId` on a four-worker cluster. The partitioner picks workers by hashing customer IDs:

```text
partitionId = floorMod(hash(customerId), 4)
```

This rule guarantees every payment for the same customer hits the same partition, convenient for `groupBy(customerId)`. Yet if `c-00` accounts for 75% of transactions, most data funnels onto **one** worker. The other three finish early and sit waiting.

```mermaid
flowchart LR
    S[(Payments)] --> N["Normalize / filter PAID"]
    N --> H["Hash(customerId) mod P"]
    H --> P0["Partition 0: few"]
    H --> P1["Partition 1: few"]
    H --> P2["Partition 2: heavy c-00"]
    H --> P3["Partition 3: few"]
    P0 --> M["Shuffle / aggregate barrier"]
    P1 --> M
    P2 --> M
    P3 --> M
    M --> O[(Final report)]
```

**Adding workers does not split a hot key.** Raising partition count from 4 to 32 still routes all `c-00` rows to **one** partition when hashing solely by `customerId`. That single partition can still hold millions of records or huge state.

Balance requires looking beyond **row counts** to bytes, per-op CPU cost, join weight, state access frequency, network traffic, and wall time. Hot keys are one cause of load imbalance, though far from the only one.

## 3. Distinguishing Forms of Skew and Slowness

| Concept | Meaning | Signal |
|---|---|---|
| **Key frequency skew** | A few keys appear far more often | `customerId=c-00` holds 75% of rows |
| **Partition-size skew** | Some partitions hold many more rows/bytes | Shuffle partition is 20x median size |
| **Cost skew** | Rows carry unequal processing costs | Heavy regex, deep JSON, slow remote lookups |
| **Join/output skew** | One key generates huge join pairs | One key matches thousands of rows on each side |
| **State skew** | Some tasks hold much more state or mutate far more often | One task shows heavy checkpoints/spill/GC |
| **Load imbalance** | Uneven busy/idle workers, staggered finish times | Workers wait on one trailing task |
| **Straggler** | One task runs noticeably slower than peers | Sharp spike in p99 task duration |
| **Infrastructure straggler** | Slow due to node, disk, network, or GC rather than data | Same partition runs fast on another node |

**Never equate a hot key with an oversized partition.** A partition can grow large when many ordinary keys collide in the same hash bucket; conversely, a single key can saturate CPU/state even with modest bytes. A high-fan-out join can also explode output size from just a handful of input rows.

### Examples Where Work Is Not Proportional to Row Count

- One payment needs a cheap `map`; another triggers a 2-second customer-profile lookup.
- A deeply nested record burns more parsing CPU than a flat record.
- One `customerId` matches 50 historical profile rows, inflating join output 50x if no valid-version filter was applied.
- An event-time window holds millions of events for one key; managing timers, versions, and the state store behaves very differently from simple row counting.

Measure **records**, **bytes**, **output cardinality**, and **processing time** rather than optimizing purely from ID frequency distributions.

## 4. Why Hash Partitioning Does Not Fix Skew

With `P` partitions, standard routing is:

\[
\operatorname{partition}(k)
=\operatorname{floorMod}(h(k),P).
\]

A good hash scatters **many distinct keys** evenly when keys themselves are well behaved. Yet every record carrying **the same key `k`** always gets the same `h(k)` and hits one partition.

Out of `N` records, if one key takes fraction `q`, the partition owning that key must handle **at least** `qN` records before any local combiner or salting. If `q=0.75`, that worker gets at least 75% of rows whether the cluster has 4 or 40 workers.

### Define "Partition" Precisely

- **Source partition:** initial data slice in files, broker topics, or database shards.
- **Shuffle partition:** data slice after key-based repartitioning.
- **Task partition:** work slice processed by a worker, potentially covering multiple shuffle partitions.
- **Keyed state ownership:** worker authorized to mutate state for a key at a given time.

These may overlap inside one engine yet are not always equivalent. A source can have 40 balanced partitions while `groupBy(customerId)` shuffles 75% of records onto a single shuffle partition.

**Repartitioning after an expensive operation cannot erase cost already incurred.** If a pre-shuffle join already exploded cardinality, downstream splitting only spreads the inflated output rather than fixing the cause.

## 5. How Imbalance Delays an Entire Stage

In a stage of independent tasks where `T_i` is task `i`'s runtime and the stage waits for all tasks before emitting:

\[
T_{\mathrm{stage}}\ge\max_i(T_i).
\]

When one task takes 120 seconds while peers take 15 seconds, stage duration is dictated by the 120-second task. Idle CPUs elsewhere cannot help if the remaining work is unsplittable.

### A Useful Scheduling Lower Bound

Given total task work `W`, `P` equivalent workers, and largest unsplittable task cost `W_{\max}`:

\[
T_{\mathrm{makespan}}\ge
\max\left(\frac{W}{P},\,W_{\max}\right).
\]

Adding workers lowers `W/P`, yet cannot reduce `W_{\max}`. When a hot key executes inside **one unsplittable task**, adding workers rarely clears that bottleneck.

### Measure Queue Wait Separately from Execution

`taskTotalTime = queueWaitTime + executionTime` is a practical decomposition when no extra sub-stages exist. A task can look slow simply from **waiting for scheduler slots** rather than hard data. In distributed shuffles, also isolate `shuffleFetchWait`, `spillTime`, `GCpause`, and `sinkCommitWait`.

## 6. Path of a Key Through Shuffle

A distributed pipeline typically runs:

```mermaid
flowchart TD
    A[(Input partitions)] --> B["Map / filter at source"]
    B --> C["Optional local combiner"]
    C --> D["Serialize + shuffle by key"]
    D --> E["Reduce partitions"]
    E --> F["Finalize SUM/COUNT"]
    F --> G[(Materialized output)]
```

Shipping raw payments over the network by `customerId` lets a hot key trigger:

1. **Network shuffle skew:** one receiver absorbs far more bytes than peers.
2. **Disk spill skew:** the receiver's hash table/buffers exceed RAM and spill to scratch disk.
3. **Reduce skew:** one receiver parses, aggregates, and finalizes far more rows.
4. **Checkpoint skew:** one task's state/checkpoint balloons in bytes and duration.
5. **Backpressure propagation:** the slow receiver stalls upstream stages, backing up queues/buffers.

If `SUM/COUNT` supports **local combine** before shuffle, a million payments for the same `customerId` in one source partition collapse into one `(sum,count)` partial before hitting the network. Yet local combine does not eliminate upstream CPU needed to read and pre-process all input rows.

## 7. Worked Example: Naive Hashing vs. Salting

Sample dataset of 17 valid payments:

- 12 `PAID` payments for `c-00`, each `10.00 USD`.
- One `PAID` payment each for `c-01`, `c-02`, `c-03`, `c-04`, with amounts `5.00`, `7.00`, `9.00`, `11.00`.
- One `PENDING` payment for `c-00` of `900.00`, **excluded**.

Total is **16 PAID payments** summing to `152.00 USD`. Business truth:

| customerId | SUM USD | COUNT |
|---|---:|---:|
| `c-00` | 120.00 | 12 |
| `c-01` | 5.00 | 1 |
| `c-02` | 7.00 | 1 |
| `c-03` | 9.00 | 1 |
| `c-04` | 11.00 | 1 |

### Partitioning by Raw Key

With four partitions and Java `String` hashing of `customerId`, filtered row counts land as:

```text
Partition 0:  1
Partition 1:  1
Partition 2: 13  ← 12 c-00 payments + 1 c-04 payment
Partition 3:  1
```

While other workers sit nearly idle, Worker 2 processes most of the input.

### Spreading the Hot Key Across Subkeys

Pick four shards for `c-00`; for each payment, build a temporary key:

```text
(customerId, salt)   with salt ∈ {0,1,2,3}
```

In the demo, `salt` is derived from `eventId mod 4`, and shards 0–3 map across the four workers. Each worker gets three `c-00` payments plus one other customer's payment: loads become `[4,4,4,4]`.

```text
Worker 0: (c-00,0) → (30.00,3), (c-04,0) → (11.00,1)
Worker 1: (c-00,1) → (30.00,3), (c-01,1) → ( 5.00,1)
Worker 2: (c-00,2) → (30.00,3), (c-02,2) → ( 7.00,1)
Worker 3: (c-00,3) → (30.00,3), (c-03,3) → ( 9.00,1)
```

After partial aggregation, strip `salt` and **merge by original `customerId`**:

\[
(30,3)+(30,3)+(30,3)+(30,3)=(120,12).
\]

**This is two-stage aggregation.** Emitting the four `(c-00,salt)` rows without merging breaks customer schema/key contracts. Routing the same payment into two salts also breaks correctness.

## 8. Complete Java 17: Simulating Shuffle Skew and Two-Stage Aggregation

This standalone Java SE 17 program needs no distributed libraries. It simulates:

1. Validating payments and filtering `PAID`.
2. Splitting into **4 partitions by `customerId`** like a naive hash shuffle.
3. Splitting into **4 partitions by event salt** to spread the hot customer.
4. Computing `(sum,count)` partials per partition via `ExecutorService`, then merging.
5. Stripping salt in stage two to produce the `customerId` report.
6. Comparing both strategies against direct computation, checking partition loads and hand-calculated answers.

**Contract bounds:** `eventId` is a unique positive integer per payment, the dataset is an immutable snapshot, USD amounts have scale 2 and are non-negative, and only `PAID` contributes. `String.hashCode` is used in the demo to observe partition counts and **must never** be treated as a stable hash protocol across runtimes/distributed systems.

Save as `DistributedSkewExample.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.Function;

public class DistributedSkewExample {
    private static final int WORKERS = 4;
    private static final int SALT_SHARDS = 4;

    enum Status { PAID, PENDING }

    record Event(
        int eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record SaltKey(String customerId, int shard) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    static Event e(
            int id, String customer, Status status, String amount) {
        return new Event(
            id, customer, status, new BigDecimal(amount)
        );
    }

    static List<Event> buildSource() {
        List<Event> input = new ArrayList<>();
        for (int id = 1; id <= 12; id++) {
            input.add(e(id, "c-00", Status.PAID, "10.00"));
        }
        input.add(e(13, "c-01", Status.PAID, "5.00"));
        input.add(e(14, "c-02", Status.PAID, "7.00"));
        input.add(e(15, "c-03", Status.PAID, "9.00"));
        input.add(e(16, "c-04", Status.PAID, "11.00"));
        input.add(e(17, "c-00", Status.PENDING, "900.00"));
        return List.copyOf(input);
    }

    static void validateSource(List<Event> source) {
        Set<Integer> seen = new HashSet<>();
        for (Event event : source) {
            if (event == null || event.eventId() <= 0
                    || !seen.add(event.eventId())
                    || event.customerId() == null
                    || !event.customerId().matches("c-[0-9]{2}")
                    || event.status() == null
                    || event.amountUsd() == null
                    || event.amountUsd().scale() != 2
                    || event.amountUsd().signum() < 0) {
                throw new IllegalArgumentException("INVALID_SOURCE");
            }
        }
    }

    static List<List<Event>> emptyPartitions(int workers) {
        List<List<Event>> partitions = new ArrayList<>();
        for (int i = 0; i < workers; i++) {
            partitions.add(new ArrayList<>());
        }
        return partitions;
    }

    // All events with the same customerId land in one partition.
    static List<List<Event>> byCustomer(
            List<Event> input, int workers) {
        List<List<Event>> partitions = emptyPartitions(workers);
        for (Event event : input) {
            int p = Math.floorMod(
                event.customerId().hashCode(), workers);
            partitions.get(p).add(event);
        }
        return partitions;
    }

    // In demo: eventId mod 4 is a stable salt.
    // Events sharing (customerId,salt) go to the same worker.
    static List<List<Event>> bySalt(
            List<Event> input, int workers) {
        List<List<Event>> partitions = emptyPartitions(workers);
        for (Event event : input) {
            int salt = Math.floorMod(event.eventId(), SALT_SHARDS);
            int p = Math.floorMod(salt, workers);
            partitions.get(p).add(event);
        }
        return partitions;
    }

    static List<Integer> loads(List<List<Event>> partitions) {
        return partitions.stream().map(List::size).toList();
    }

    // Each worker keeps its OWN map; coordinator merges results.
    static <K> Map<K, Stats> aggregateParallel(
            List<List<Event>> partitions,
            Function<Event, K> keySelector) throws Exception {
        ExecutorService pool =
            Executors.newFixedThreadPool(partitions.size());
        try {
            List<Future<Map<K, Stats>>> futures = new ArrayList<>();
            for (List<Event> partition : partitions) {
                futures.add(pool.submit(() -> {
                    Map<K, Stats> local = new HashMap<>();
                    for (Event event : partition) {
                        K key = keySelector.apply(event);
                        local.merge(
                            key,
                            new Stats(event.amountUsd(), 1L),
                            Stats::plus
                        );
                    }
                    return Map.copyOf(local);
                }));
            }
            Map<K, Stats> merged = new HashMap<>();
            for (Future<Map<K, Stats>> future : futures) {
                future.get().forEach((key, value) ->
                    merged.merge(key, value, Stats::plus)
                );
            }
            return Map.copyOf(merged);
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Stats> direct(List<Event> input) {
        Map<String, Stats> result = new HashMap<>();
        for (Event event : input) {
            result.merge(
                event.customerId(),
                new Stats(event.amountUsd(), 1L),
                Stats::plus
            );
        }
        return Map.copyOf(result);
    }

    static Map<String, Stats> removeSalt(
            Map<SaltKey, Stats> partial) {
        Map<String, Stats> result = new HashMap<>();
        partial.forEach((key, value) ->
            result.merge(key.customerId(), value, Stats::plus)
        );
        return Map.copyOf(result);
    }

    public static void main(String[] args) throws Exception {
        List<Event> source = buildSource();
        validateSource(source);
        List<Event> paid = source.stream()
            .filter(event -> event.status() == Status.PAID)
            .toList();

        List<List<Event>> naiveParts = byCustomer(paid, WORKERS);
        List<List<Event>> saltedParts = bySalt(paid, WORKERS);

        Map<String, Stats> baseline = direct(paid);
        Map<String, Stats> naive = aggregateParallel(
            naiveParts, Event::customerId);

        Map<SaltKey, Stats> saltedPartial = aggregateParallel(
            saltedParts,
            event -> new SaltKey(
                event.customerId(),
                Math.floorMod(event.eventId(), SALT_SHARDS)
            )
        );
        Map<String, Stats> salted = removeSalt(saltedPartial);

        if (!baseline.equals(naive)
                || !baseline.equals(salted)
                || !loads(naiveParts).equals(List.of(1, 1, 13, 1))
                || !loads(saltedParts).equals(List.of(4, 4, 4, 4))
                || source.size() != 17 || paid.size() != 16
                || !baseline.get("c-00").equals(
                    new Stats(new BigDecimal("120.00"), 12L))) {
            throw new AssertionError("SKEW_RECONCILIATION_FAILED");
        }

        System.out.println(
            "Input=" + source.size() + " Paid=" + paid.size()
            + " Pending=" + (source.size() - paid.size()));
        System.out.println(
            "Hash-key partition loads: " + loads(naiveParts));
        System.out.println(
            "Salted partition loads: " + loads(saltedParts));
        new TreeMap<>(salted).forEach((customer, stats) ->
            System.out.println(
                customer + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Reconciled=true");
    }
}
```

Expected output:

```text
Input=17 Paid=16 Pending=1
Hash-key partition loads: [1, 1, 13, 1]
Salted partition loads: [4, 4, 4, 4]
c-00 sum=120.00 count=12
c-01 sum=5.00 count=1
c-02 sum=7.00 count=1
c-03 sum=9.00 count=1
c-04 sum=11.00 count=1
Reconciled=true
```

### What the Example Proves and Does Not Prove

1. `byCustomer` groups each customer into one partition; given `c-00`..`c-04` and Java's `String.hashCode`, loads become `[1,1,13,1]`. This is **illustrative data**, not a universal hash property.
2. `bySalt` uses `eventId mod 4` to split `c-00`'s 12 payments into four groups of three, plus one other customer per worker: `[4,4,4,4]`.
3. `SaltKey(customerId,shard)` retains customer identity. Grouping by `shard` alone would mix customers; omitting `removeSalt` would split one customer across multiple report rows.
4. Each task uses a local `Map`. Merging uses `Stats.plus` with `BigDecimal` and `Math.addExact`, appropriate for exact currency and count totals here.
5. `validateSource` requires unique event IDs. If retries redeliver a payment, deduplicate at the right scope before summing or ensure idempotency.
6. `Future` tasks may finish in any order; final `SUM/COUNT` stays unchanged because addition is associative and commutative within domain bounds.
7. `ExecutorService` runs inside **one JVM**, not a multi-node cluster. The code models **partitioning and merge rules**; production adds network shuffles, serialization, executor failures, checkpoints, and sink commits.
8. Equal row counts per partition **do not** guarantee equal runtime if per-record costs vary or joins fan out; benchmark on realistic workloads.

**Scope warning:** event-ID salting fits **append-only, order-independent** partial aggregates per customer. Never apply it verbatim to versioned CDC payments, session windows, or `first-wins`, where cross-event ordering/state per key matters.

## 9. Local Combiners: Cut Shuffle Before Reaching for Salting

An append-only `groupBy(customerId) → SUM/COUNT` can **aggregate locally** before crossing the network.

For example, if each source partition holds 100,000 `c-00` payments:

```text
No combine:
  100,000 payments → 100,000 records across shuffle

With local combiner:
  100,000 payments → (customerId=c-00, sum=..., count=100,000)
  → 1 partial across shuffle
```

Across 10 source partitions, the receiver merges 10 partials instead of one million raw rows—**provided the aggregation allows it and required metadata is not lost**.

Benefits: shrinks network bytes, deserialization, and reducer heap pressure. Limits: every source worker still reads all inputs; combiners hold local key state; if upstream already bottlenecks on remote lookups or CPU parsing, combiners will not cut those costs.

### Which Operations Fit Combiners?

| Operation | Partial to Retain | Directly Mergeable? |
|---|---|---|
| `SUM` | Sum per key | Yes, under defined numeric type and overflow rules |
| `COUNT` | Count per key | Yes |
| `AVG` | `(sum,count)` | Yes, sum/count then finalize |
| Append-only `MIN/MAX` | Min/max per key | Yes |
| Exact `COUNT(DISTINCT id)` | ID set or global-distinct structure | Never sum local distinct counts |
| Top K per key | Local top-K candidates + total comparator | Conditionally, preserving tie-breakers |
| Exact median | Ordered state or specialized algorithm | Never merge two medians directly |
| `last-write-wins` | Version/timestamp and conflict policy | Depends on order/version, not summing counts |

**Currency:** use `BigDecimal` at consistent unit/scale or integer minor units per contract. Changing partitioning with `double` changes summation order and introduces floating-point drift.

## 10. Two-Stage Salting: Correctness Matters More Than Speed

Salting appends a shard component to hot keys so multiple workers handle **independent contributions** before merging by the original key:

```mermaid
flowchart LR
    S[(Hot key c-00 events)] --> K["Build (customerId, salt)"]
    K --> A["Reducer 0: partial c-00/0"]
    K --> B["Reducer 1: partial c-00/1"]
    K --> C["Reducer 2: partial c-00/2"]
    K --> D["Reducer 3: partial c-00/3"]
    A --> M["Second-stage merge by customerId"]
    B --> M
    C --> M
    D --> M
    M --> O[(c-00, SUM, COUNT)]
```

### Mandatory Invariants

1. **One event → one logical shard** per append-only aggregate, with no duplication.
2. Shards must be derived **deterministically from a stable ID** or tracked state so replays never route the same event to a second shard and double-count it.
3. All workers enforce **identical filters, amount normalization, timezones, currencies, and schemas**.
4. Partials carry `(sum,count)` or sufficient mergeable state.
5. Stage two **strips salt** and restores exact original group keys.
6. Task/partial retries commit **only one contribution**; addition is not idempotent.
7. Monitor post-salting skew: four shards do not ensure four equal workers if physical hashes collide or per-event costs vary.

### Choosing Shard Count

Higher shard count `S` cuts per-worker peak load while raising partials, merge traffic, and state. If `S > P`, multiple shards share workers. Too small `S` leaves the hot key bottlenecked; too large `S` wastes overhead.

A practical approach measures top hot keys and assigns shards **only to keys exceeding a threshold**, avoiding salting every normal key. Changing shard counts in a stateful live job requires migration/checkpoints so an event is never counted under both old and new routing versions.

## 11. When Must a Hot Key Not Be Split?

Not every operation can split a key into independent chunks and sum them:

| Case | Why Arbitrary Salting Breaks | Approach |
|---|---|---|
| CDC `UPSERT/DELETE` by ID | New revisions need before-image and prior version | Keep single keyed owner or consistent state/version protocol |
| `first/last` by encounter order | Task completion order differs from source order | Track ordinals, comparator/tie-breakers, or serialize per key |
| Session windows | One event can bridge two prior sessions on another shard | Coordinate/merge session state semantically |
| `COUNT(DISTINCT)` | Same ID appears on multiple shards | Deduplicate by ID/set union or global state |
| `MIN/MAX` with updates/deletes | Deleting the extremum needs the next runner-up | Ordered multiset / recomputation |
| Percentiles/medians | Overall distribution is not captured by local percentiles | Keep full distribution or error-bounded sketches |
| Side-effecting transactions | Two shards might mutate external state or call APIs twice | Ownership/idempotency/transactions |

### Distinguish Event ID from State Key

In our example, `customerId` is the **group key** while `eventId` is the **event identity**. Salting by event ID works only when every event contributes independently to the aggregate.

If the source emits revisions of the **same `paymentId`**, resolve which revision is **currently effective** first. When a payment changes date or customer, retract the old contribution and apply the new one. Never scatter revisions across shards and sum all of them as separate transactions.

**Architectural option:** maintain a single-owner state tier keyed by `paymentId` to resolve versions, then emit normalized deltas to a distributed aggregation tier keyed by `(groupKey,salt)`, with an explicit replay/transaction protocol between tiers.

## 12. Join Skew and Fan-Out: Another Bottleneck Type

In `orders JOIN customer_profiles ON customerId`, one hot key can explode output rows.

Suppose:

- Left side has 10,000 orders for `c-00`.
- Right side has 20 historical profile rows also for `c-00`.
- The inner join **omits** a version/time condition.

Join pairs for that key reach:

\[
10,000\times20=200,000.
\]

This is more than **load balancing**: if business rules expect **one** active profile per order, a semantic bug is multiplying revenue 20x. Verify cardinality and temporal/as-of join rules before optimizing.

### Mitigating Skew When Join Output Is Legitimately Large

1. **Broadcast join:** replicate a small, RAM-fitting, version-pinned table to workers holding large data without shuffling large rows by key.
2. **Salt large side + controlled-replicate small side:** assign each large row one salt; copy needed reference rows to all those salts to preserve pairs.
3. **Adaptive skew join:** engine detects oversized shuffle partitions and splits processing ranges conditionally; verify engine version and join semantics.
4. **Sort-merge or spilling hash join:** handles build sides larger than RAM, though does not eliminate fan-out.
5. **Pre-aggregate before join:** cuts rows ahead of the heavy step when operations and join keys permit.

### Join Salting Differs from SUM Salting

In `SUM/COUNT`, each event enters **one** salted partial and merges by key. In joins, salting both sides independently causes valid matching pairs to **miss each other**. You must replicate the small side across the hot key's salts or use dedicated cell/block algorithms.

Under `LEFT JOIN`, `NULL`s and unmatched rows must remain accurate; uncontrolled salting/replication can emit bogus `NULL` rows or drop left rows.

## 13. Bounded Batch: Splitting Chunks Is Not Splitting Keys

In batch, sources split into file/range chunks fed through a dynamic task queue. Idle workers pick the next chunk, balancing variable chunk costs.

**Yet if a downstream `groupBy(customerId)` still funnels `c-00` to one reducer, skew reappears at shuffle.** Distinguish:

- **Input chunk imbalance:** rows/bytes/cost across source-reading tasks.
- **Shuffle skew:** rows/bytes across reducer partitions.
- **Aggregate state skew:** CPU/memory from updating one group constantly.
- **Output skew:** one group or join key emitting huge result rows.

Each takes a different tool: dynamic scheduling helps input chunks, local combiners shrink shuffles, two-stage salting splits hot aggregates, broadcast/adaptive joins help join skew, and spill handles insufficient RAM.

### When One Partition Still Exceeds RAM

Never call `collect(toList())` on an entire partition or raise heap unboundedly. Use external sort, multi-pass hash partitioning, partial combine, or disk-backed state.

**Spill trades memory for I/O and complexity**; it does not equalize partitions. Heavy-spilling tasks become stragglers, so measure `spillBytes` alongside `rows/bytes` and duration.

## 14. Streaming: Hot Keys Drive Lag and Stall Watermarks

Unbounded streams can have a few customers or devices emitting thousands of times more events than peers. When keyed state partitions by `customerId`:

- One task absorbs most events, building rising queues/lag.
- One key's state mutates constantly, straining checkpoints, state store, GC, or disk I/O.
- If the task slows down, partition progress and watermarks can stall depending on engine mechanics.
- Events delayed by enrichment/async lookups still belong to their **event-time window**, not lookup completion time.

### Partition by Key or by Window?

Systems often key state by `(customerId,windowStart)`. If one customer is hot **within the same window**, adding `windowStart` does not spread load inside that window. For append-only `SUM/COUNT`, shard partial aggregation and finalize by `(customerId,windowStart)`.

With corrections or late events, support **retractions** across old and new shards and distinguish TTL-evicted state from lost data. When repartitioning, migrate or consistently rebuild timers, watermarks, and checkpoints.

### Backpressure and Rate Limiting

Hot keys can push input faster than one task can process. Never hold unbounded queues "waiting for slack." Enforce bounded queues, source backpressure, dependency quotas, and per-partition/tenant/key lag monitoring.

A revenue-complete pipeline must never silently drop hot events just to save CPU; if load shedding is permitted for telemetry, publish drop rates and scopes per contract.

## 15. Rescaling and Changing Partitioning Strategies

In distributed systems, changing worker or partition counts can trigger **state migration** and rerouting. Under:

```text
partition = hash(key) mod P
```

changing `P` shifts many keys to new partitions. In stateful processing, never flip `P` mid-run and route new events to a new worker while old state sits on the previous worker.

Design requirements:

1. **Routing epoch/version:** events for a key during a phase share one rule.
2. **State migration/checkpoint:** move before-images, dedup state, counters, timers, and key versions.
3. **In-flight events:** ensure neither concurrent old+new processing (duplicates) nor gaps (losses) occur.
4. **Replay/offsets:** sources may replay after failover; consumers must recognize already-applied events/partials.
5. **Barriers or handoff protocols:** define exactly when the new owner is authorized to commit.

Engines use hash partitions, key groups, or specialized assignment schemes for rescaling. **Never assume** every engine uses `hash(key) mod workerCount`; this lesson's formula illustrates the principle only.

## 16. Retries, Speculation, and Exactly-Once With Skewed Tasks

Stragglers may trigger retries or speculative attempts on other nodes. If both attempts finish the same data and **both partials add** to `SUM`, totals double.

```mermaid
flowchart TD
    T["Task partition 7"] --> A["Attempt A: very slow"]
    T --> B["Attempt B: speculative copy"]
    A --> C{"Atomic commit / coordinator"}
    B --> C
    C -->|Only 1 valid attempt| S[(One partial accepted)]
    C -->|Losing attempt| X["Discard partial + cleanup"]
```

### Identities for Partials

Intermediate results can carry:

```text
(jobId, sourceSnapshotId, taskId, attemptId, routingEpoch)
    → partialChecksum, inputCount, outputCount, SUM, COUNT
```

The coordinator must accept **only one valid attempt** per `(jobId,taskId)` or use an equivalent commit protocol; checkpoints and sink state must stay consistent with that winner.

**Never execute `UPDATE total = total + delta` from every attempt** hoping to cancel losers: cancellation does not undo already-written side effects. Use staging, transactions, compare-and-set, or idempotent commits.

### Speculation Does Not Always Cure Hot Keys

If a task is slow because **its partition genuinely holds huge data**, a speculative copy reads the exact same data and runs just as slowly—doubling cluster cost. Speculation works best for transient node slowdowns (GC/disk/network) on safely repeatable tasks.

Never run speculative tasks with non-idempotent side effects (charging cards, sending emails, external mutating APIs) without strict gating protocols.

## 17. Distinguish Top Hot Keys, Top Partitions, and Top Expensive Operations

Never report just "partition 2 is slow." Diagnose **why**:

| Signal | How to Measure | Investigation Focus |
|---|---|---|
| Overly frequent key | Frequency sketch / sample top-K keys | Hot key; local combine / salting feasibility |
| Oversized byte partition | `shuffleBytesByPartition` and max/median | Hash skew, codecs, record sizes |
| Long task execution | `processingTimeByTask`, CPU, GC | Algorithm cost or slow node |
| Inflated join output | `joinedRows/inputRows`, matches per key | Cardinality / as-of joins |
| Heavy disk spill | `spillBytesRead/Written`, spill count | Tight RAM, large partition |
| Slow shuffle fetch | Network latency, fetch wait, retransmits | Node/network locality/bandwidth |
| Heavy state checkpoint | State bytes, checkpoint duration | Keyed state skew, TTL, compaction |
| Rising queue/lag | Per-partition consumer lag and backlog | Input rate exceeding task capacity |
| Abnormal retry spikes | Attempts per task, timeouts/errors | Bad nodes, downstream quotas, speculative overload |

A **key that is both hot and CPU-heavy** bottlenecks far worse than a frequent key with trivial aggregation. Once combiners collapse millions of events into a few partials, the bottleneck often shifts upstream to **source reading/parsing** or downstream to the sink rather than reduce.

## 18. Quantifying Imbalance With Skew Ratios

Useful metrics:

\[
\mathrm{loadSkewRatio}
=\frac{\max(\mathrm{rowsPerPartition})}
{\operatorname{median}(\mathrm{rowsPerPartition})}
\]

and:

\[
\mathrm{timeSkewRatio}
=\frac{\max(\mathrm{processingMsPerTask})}
{\operatorname{median}(\mathrm{processingMsPerTask})}.
\]

**Example:** with `[1,1,13,1]`, median is 1 and ratio is 13. After salting to `[4,4,4,4]`, median is 4 and ratio is 1. This measures **row-count load**, not observed speedup.

Never use this ratio when the median is 0; many empty partitions make it undefined or infinite. Report `nonEmptyPartitions`, p50/p95/p99, max, total rows/bytes, and stage completion alongside ratios.

### Measure Across Multiple Slices

For distributed systems, track by:

- **Stage:** read, map, shuffle, join, reduce, write.
- **Partition:** row count, bytes, hot keys, elapsed time.
- **Node/executor:** CPU, heap/GC, disk, network, active slots.
- **Key/tenant:** frequency, state size, request rate, lag.
- **Attempt/retry:** accepted results, discarded attempts, duplicate runtime.

Analyzing hot-key shares only on **pre-filter input** misleads: if 75% of `c-00` events are `PENDING`, `filter(PAID)` changes the actual shuffle distribution completely. Measure at the **exact bottleneck stage boundary**.

## 19. Choosing Mitigations by Root Cause

| Root Cause | Preferred Mitigation | Risks / Limits |
|---|---|---|
| Many same-key events needing `SUM/COUNT` | Local combiner, salting + two-stage merge | Partial idempotency, extra merge stage |
| Skewed input chunks/files | Re-split chunks, dynamic scheduling | Scheduling overhead, record/offset boundaries |
| Uneven spread across many small keys | Tune partition count/routing | State migration, hash collisions |
| Hot key requiring revision ordering | Keyed owner, conditional coalescing, state migration | Never split arbitrarily if ordering breaks |
| Join fan-out or reference multiplication | Lock cardinality/as-of, broadcast/skew join | Must verify join semantics and RAM |
| Hash table exceeds RAM | Partials/spill, external sort, partitioned join | I/O and cleanup; does not cure skew itself |
| Node/GC/disk slowdown | Rebalance nodes, reschedule, controlled retries | Retries/speculation can increase cluster load |
| Downstream quota stalls one task | Rate limits, bounded in-flight, backpressure | Never drop reconcilable transactions |
| Hot session/window state | Keyed state/window design, valid adaptive splits | Timers/late events and consistency |

**Sensible priority order:** verify mathematical correctness → measure per-stage bottlenecks → cut unneeded work → pick partitioning/state design → verify outputs → benchmark end-to-end. Never start by "adding partitions" if a hot key still routes to one node.

## 20. Test Suite for Skew and Optimizations

| Test Case | Condition | Expected Outcome |
|---|---|---|
| Empty input | Zero events | No spurious groups emitted |
| Single unique key | All N events share one key | Clear hash skew; salting + merge yields identical SUM/COUNT |
| Uniformly distributed keys | Many keys at equal rates | No unnecessary salting overhead |
| Rising hot-key share | 10%, 50%, 90% | Measure max partition load, duration, and memory |
| Duplicate `eventId` | Same event arrives twice | Dedup/idempotency before summing |
| Same-key events across shards | Deterministic salt | Partials merge cleanly to original key |
| Vary shard count | 2, 4, 8 | Final results match on fresh job runs |
| Permute input order | Shuffle events in snapshot | Exact `SUM/COUNT` matches oracle |
| Bad amount scale | `10.1` or null | Rejected/failed per contract, never silently added |
| Vary worker/partition count | 1, 4, 8 | Per-customer results unchanged |
| Cross-shard `COUNT(DISTINCT)` | Same ID spans shards | Local distinct counts not summed blindly |
| `eventTime` / `customerId` update | Revision moves group/window | Old retracted, new applied, version preserved |
| One-to-many join | Multiple references share key | Output reflects exact cardinality or fails design |
| Spill on hot partition | Insufficient RAM | No OOM or lost records; disk quotas enforced |
| Speculative attempts | Two attempts for one task | Only one partial commits |
| Worker crash during rescale | Routing epoch changes | Zero lost or duplicated state/events |
| Watermarks and late data | Old `eventTime` post-publish | Update/retraction/backfill policy honored |
| Overloaded queue | Producer outpaces reducer | Bounded backpressure, no unbounded RAM |
| High GC on one node | Same partition runs on another node | Distinguishes node straggler from data skew |

### Data Invariants

Once payments are validated/deduplicated and only `PAID` contributes once:

\[
\sum_p\mathrm{partitionRowCount}[p]=
\mathrm{numberOfEligiblePayments}.
\]

\[
\sum_k\mathrm{groupCount}[k]=
\mathrm{numberOfEligiblePayments}.
\]

\[
\sum_k\mathrm{groupSum}[k]=
\sum_{\mathrm{eligible}\ e}\mathrm{amount}(e).
\]

In our example: `4+4+4+4=16`, `12+1+1+1+1=16`, and total `152.00 USD`. With rejections, duplicates, or retractions, state these equations against **each stage's true state** instead of comparing raw message counts to payment counts.

### Property-Based Testing

Generate synthetic Zipf-like or hot-key event streams and compare across implementations:

```text
baseline = directAggregate(allEligibleEvents)
naive    = merge(hashPartitionAggregate(...))
salted   = mergeByOriginalKey(saltedPartialAggregate(...))

assert baseline == naive == salted
```

Vary input order, chunk sizes, shard counts, and worker counts while holding business rules fixed. Beyond group equality, verify event coverage/IDs and inject intentional replays to catch double-counting.

## 21. Practice Exercises

**Exercise 1 — Computing hash distribution.** Out of 100,000 payments, 70,000 belong to `c-hot`. Partition into 16 reducers by `hash(customerId)`. Explain why one reducer receives at least 70,000 rows and why scaling to 64 reducers may not clear the bottleneck.

**Exercise 2 — Running Java 17.** In `DistributedSkewExample`, replace 12 hot payments with 120 using unique IDs and `10.00` amounts; compare hash vs. salted partition loads. Recompute hot-customer `SUM/COUNT` and verify against `direct()`. Try `SALT_SHARDS=2`, `4`, and `8` alongside matching `WORKERS`.

**Exercise 3 — Combiners.** One million `c-hot` payments span 10 source partitions (100,000 each). Under `SUM/COUNT`, compare shuffled record counts raw vs. local combine. State assumptions about valid input, idempotency, and local map bounds.

**Exercise 4 — AVG and COUNT(DISTINCT).** Split customer revenue across four shards. Design `(sum,count)` partials to compute exact AVG under rounding rules. Then explain why summing `COUNT(DISTINCT productId)` across four shards breaks when a `productId` appears in multiple shards.

**Exercise 5 — Skew join.** One customer has 5,000 orders and 10 historical profile records sharing the key. How many pairs does a naive join emit? If the report requires the profile active at order time, add the as-of condition before weighing broadcast vs. salting.

**Exercise 6 — Streaming state and corrections.** One `customerId` emits 20,000 events/s including `UPSERT/DELETE` for `paymentId`. Design a per-`paymentId` state layer and a `(customerId,windowStart,salt)` partial aggregation layer. Prove how replaying an old version never inflates totals and how changing `eventTime` moves the contribution across windows.

**Exercise 7 — Rescaling.** A job scales from 4 to 8 workers while sources emit events. Diagram keyed-state transfer, routing epochs, checkpoints, and in-flight handling. What breaks if `P` updates before state transfers?

**Exercise 8 — Speculative tasks.** One shuffle partition takes 120s; after 60s the engine spawns Attempt B. Both A and B emit `sum=100,count=3`. Design `taskId/attemptId` and the commit coordinator so only one partial is accepted; explain why speculation may not help if data volume itself is huge.

**Exercise 9 — Diagnosis.** Three partitions hold `[10,000, 10,500, 9,800]` rows, yet the second task runs 20x slower. List CPU, disk, GC, remote wait, join fan-out, and queue-wait metrics to inspect before blaming data skew.

**Exercise 10 — Reconciliation.** A batch has 10,000 source records: 200 validation errors, 300 post-validation duplicates, 1,000 remaining `PENDING`, and the rest valid `PAID`. Write the count invariants after validation/dedup/filter, and compare `sum(groupCount)` between hash and salted runs. Describe how retrying one task twice avoids adding duplicate partials.

### Key Takeaways

**Hot keys, data skew, and load imbalance cause a few partitions to dictate completion time across distributed pipelines.** Key hashing co-locates groups yet does not split popular keys. Measure key frequencies, shuffle bytes, join row counts, state/spill, and tail latencies before changing strategies. Local combiners cut network traffic; two-stage salting + merging balances decomposable aggregations without breaking CDC ordering, dedup, session windows, or join semantics. Every optimization must preserve record coverage, idempotency, checkpoints, and `SUM/COUNT` reconcilable against the source.
