# Partitioning Work by Record, Batch, or Key

A revenue pipeline is receiving 100,000 payment events per second. We can **distribute processing per record across multiple workers**, group **records into batches** and process them in parallel, or **partition by business key** so that all events for the same customer/group are routed to a single responsible worker. All three approaches can increase throughput, yet they are not equivalent in terms of **ordering, state, scalability, latency, and correctness under retries**.

Suppose there are two changes to the same order: `revision=1` records 100 VND and `revision=2` updates it to 150 VND. If two workers pick up those two records and concurrently update a shared `HashMap`, the final value can depend on execution scheduling, be overwritten incorrectly, or suffer a lost update. By contrast, normalizing 10,000 independent CSV lines can usually be split arbitrarily per line because each result does not depend on any other line.

This lesson belongs to the **Concurrency and Parallelism** chapter in the **DATA_PROCESSING** module. We will design work partitioning for pipelines that **normalize, filter, transform, group, join, and aggregate** using **Java 17, Collections, and the Stream API**; while distinguishing **batch, streaming, and distributed processing**, and controlling state, time windows, backpressure, errors, checkpoints, and result reconciliation.

## 1. Concurrency, Parallelism, and the Unit of Work

- **Concurrency** means multiple tasks have overlapping or interleaved execution timeframes; they do not necessarily run simultaneously on multiple CPU cores.
- **Parallelism** means multiple computations actually run at the exact same time on different execution resources, such as multiple CPU cores.
- **Granularity** (unit of work) is the amount of data and operations assigned to one task: a single record, a batch, or a key-based partition.
- **State boundary** is the scope of data a task is allowed to read/write, which determines whether locks, coordination, state transfers, or partial merges are required.

Three primary partitioning approaches:

| Partitioning approach | Unit assigned | Best suited for | Risk if misused |
| --- | --- | --- | --- |
| **Per-record** | One independent event | Parsing, validation, normalization, stateless map/filter | Races on shared state updates; excessive task/scheduling overhead |
| **Per-batch / chunk** | A finite set of records | Bulk parsing, partial aggregation, batched I/O | A slow batch delays progress; groups can span multiple batches |
| **Per-key** (*key partitioning*) | All or a sequence of events sharing the same key | Dedup, order state, keyed joins, stateful windows and aggregations | Hot keys, ordering loss during owner handoff, state skew |

**"More parallel" does not mean "more correct."** Choose the unit that matches the independence of the operation and the business contract first, and only then determine thread/worker counts.

### 1.1. Example of a pipeline combining multiple partitioning strategies

```mermaid
flowchart LR
    A["Source / broker"] --> B["Independent per-record normalization"]
    B --> C["Validate + identify + select valid records"]
    C --> D["Small batches / partial batches"]
    D --> E["Repartition by business key"]
    E --> F["Keyed state: dedup, revision, join"]
    F --> G["Repartition/partial by GroupKey"]
    G --> H["Merge count/sum by window"]
    H --> I["Idempotent sink + checkpoint"]
```

The diagram shows **one design option**, not a mandatory order for every application. If batches contain multiple revisions of the same business key, do not sum money before determining which revision takes effect. If a dimension join has multiple records per key, cardinality must be resolved before assuming each fact contributes exactly once.

## 2. Partitioning by Record: When Each Record Is Processed Independently

Examples of transformations that can be performed individually:

1. Parse an ISO-8601 timestamp with offset into an `Instant`.
2. Check whether `amountVnd` is a non-negative integer.
3. Normalize `status` into a canonical enum.
4. Compute derived fields from the record alone, such as `businessDay` in `Asia/Ho_Chi_Minh`.
5. Filter `PAID` after recording the valid/invalid decision.

Functionally, we aim for:

```text
transform(record) -> normalizedRecord or ValidationError

transform(E1) does not depend on transform(E2)
```

**Advantages:** easy to distribute across workers, high parallelism when records are plentiful, failing a single invalid record does not necessarily halt the entire batch, and easy to pinpoint reason codes by `sourceRef`.

**Limitations:** creating a `Future` per event at hundreds of thousands of events per second creates heavy scheduler, allocation, completion queue, GC, and overhead pressure. At large scale, use **chunks**, bounded-buffer pipeline stages, or workers pulling continuously from a stream rather than spawning unbounded tasks.

### 2.1. Stateless and stateful are not the same

```java
// Example over a finite in-RAM set; transformation mutates no shared state.
List<Event> normalized = rawEvents.parallelStream()
    .map(raw -> normalize(raw, segments))
    .toList();
```

The snippet above is only independent-safe when `normalize` writes no unsynchronized shared state and does not depend on processing order. `parallelStream()` **does not automatically guarantee faster execution**; it uses parallel stream machinery and incurs overhead. Depending on the source and collector, preserving encounter order in the output also carries a cost.

Conversely:

```java
// Unsafe: HashMap does not guarantee safe concurrent updates across threads.
Map<String, BigDecimal> totals = new HashMap<>();
events.parallelStream().forEach(event -> {
    BigDecimal old = totals.getOrDefault(
        event.group().tenantId(), BigDecimal.ZERO);
    totals.put(event.group().tenantId(), old.add(event.amountVnd()));
});
```

Two workers can both read `old=100`, add 20 and 30 respectively, and write `120` and `130`; the correct total is `150`, yet one update was lost. **Replacing `HashMap` with `ConcurrentHashMap` does not automatically make a `get` followed by `put` atomic.**

For aggregations over finite sets, prefer collectors that build **separate partials** and merge them, or use `ConcurrentHashMap.merge` / `compute` with proper update-function requirements. Never place real money-writing side effects inside a merge function that may be retried or invoked out of order during parallel execution.

### 2.2. Per-record results and ordering

The order in which **tasks start or finish** does not guarantee arrival order. If the source has E1, E2, E3 and E2 takes longer, E3 may finish before E2. An independent transformation that needs no ordering can tolerate this.

However, if two messages are **revisions of the same order**, applying state in task-completion order is wrong. You need a revision-selection rule, or to route all changes for a business key to a properly ordered processing stream.

## 3. Partitioning by Batch: Processing Multiple Records in One Task

Instead of creating one task per event, we can group `B` records into a batch:

```text
Input: [E1 E2 E3 E4 E5 E6 E7 E8 E9 E10 E11]
batchSize = 4

Batch 1: [E1 E2 E3 E4]
Batch 2: [E5 E6 E7 E8]
Batch 3: [E9 E10 E11]
```

Each worker can:

1. Parse/validate the rows in the batch;
2. Compute **partial `count/sum`** for `GroupKey`s within the batch;
3. Return the intermediate result to the merge step;
4. Confirm the input range only once partials and write/commit satisfy the contract.

If the aggregation is `count` or exact monetary `sum`, partials from multiple batches can be merged regardless of how they were split:

```text
batchA(group) = (count=2, sum=250)
batchB(group) = (count=3, sum=300)

merged(group) = (count=5, sum=550)
```

**Average** must retain `(sum,count)` and divide after merging. Do not take a simple average of per-batch averages if batches differ in record count. **Exact distinct** requires unioning ID sets or an equivalent mechanism; summing per-batch `distinctCount` values can count the same customer multiple times.

### 3.1. Why is batching often effective?

- Reduces task count and context switches compared to per-record processing.
- Leverages paged reads/writes, reducing round-trips to the sink.
- Enables partial aggregation to cut shuffle volume.
- Bounds RAM usage via **in-flight batches × batch size**.
- Fits log/poll sources, file chunks, micro-batches, and vectorized normalization.

### 3.2. Problems with batching

- Overly large batches increase **tail latency** and require lots of RAM; overly small batches raise overhead.
- One invalid record does not necessarily require discarding the whole batch: establish clear **partial success, quarantine, or atomic batch reject** policies.
- Business groups do not end at batch boundaries: the same `GroupKey` can reappear across multiple batches.
- With skewed payload sizes, a "1,000-record" batch might hold 1,000 payloads of a few KB or some payloads of many MB; enforce **byte** limits alongside record counts.
- If a partial is written to the sink and the job crashes before checkpointing, a retry can add the same partial twice. You need `batchId`/`runId`, source offsets, and idempotent commits.

### 3.3. Parallel batches and the merge invariant

An aggregator suitable for split/merge requires a combining operation that satisfies the condition relied upon by execution:

```text
merge(merge(A,B),C) = merge(A,merge(B,C))
```

This is **associativity**. Exact `BigDecimal` addition without arbitrary precision truncation satisfies this property. Conversely, rounding each partial before merging can produce a sum **different** from rounding at the group end; `double` suffers from summation-order rounding error; string concatenation is not commutative.

When associativity is not guaranteed or order matters, do not arbitrarily reorder reductions to "parallelize." Another example is `min/max`, which merges cleanly in append-only streams, yet when corrections retract the extremum, state must support deletion or recomputation.

## 4. Partitioning by Key: One Logical Owner for State

For **stateful** operations, the right key matters more than batch size:

| Processing operation | Suitable routing key | Why? |
| --- | --- | --- |
| Event dedup per tenant | `(tenantId,eventId)` | Deliveries of the same logical event must meet the same dedup state |
| Latest revision of an order | `(tenantId,orderId)` | Decide winning revision and retract/add old contributions |
| Customer enrichment | `(tenantId,customerId)` or synchronous lookup | Related fact/dimension data share the key |
| Daily/segment revenue total | `(businessDay,tenantId,segment)` | All partials of a group must merge properly |
| Sliding window | `(windowStart,tenantId,segment)` | One event can belong to multiple windows |
| Session processing | `(tenantId,userId)` | Events for the same user can extend/merge sessions |

**A pipeline may need to repartition more than once.** The dedup key `(tenant,eventId)` is not necessarily the grouping key `(date,tenant,segment)`. Keeping one partitioner across every step just to avoid a shuffle can corrupt state or create bottlenecks.

### 4.1. The key ownership concept

Let `worker = hash(key) mod P`, where `P` is the number of logical partitions/workers. All events with the same key (under the same hash algorithm, schema, and `P` configuration) are routed to the same owner:

```text
Event E1 key=(2026-11-29,T1,VIP) --> lane 2
Event E3 key=(2026-11-29,T1,VIP) --> lane 2
Event E6 key=(2026-11-29,T1,VIP) --> lane 2

Event E2 key=(2026-11-29,T1,NEW) --> lane 0 (illustrative example)
```

The lane numbers in the diagram are illustrative only; the Java code below computes using actual hashes. **Never promise that lane 2/0 matches the exact output of another hash implementation.** In distributed systems, standardize a stable hash function and partition mapping; do not rely on a single program's `Object.hashCode()` as a durable cross-language routing protocol.

If each lane is owned by one task that iterates sequentially through its `List<Event>`, the **lane-local** state map does not suffer concurrent multi-thread writes. During a rescale/rebalance, **transfer state and ownership** consistently before two new workers update the same key simultaneously.

### 4.2. Keyed processing does not conjure order out of thin air

Routing two events to the same worker is **not enough** if the producer can emit revision 2 before revision 1, or multiple upstream workers forward data in different orders. You also need:

- Source partition ordering, if the broker provides it and key partitioning is compatible;
- `revision`/`sequenceNumber` and out-of-order handling rules;
- A bounded reorder buffer or state picking the highest revision;
- Policies for gaps, retries, and same-revision conflicts.

For simply summing independent `PAID` events, order may matter less once deduplicated and combined properly. For **order status updates**, order and identity are mandatory parts of the contract.

### 4.3. Hot keys and load skew

A key receiving **70% of all events** can overload one lane while others sit idle. Increasing workers from 4 to 8 will not make that single key run twice as fast if the contract requires one sequential owner for that key.

For associative `count/sum`, a hot key can be split into **technical subkeys** for partial aggregation and merging:

```text
T1/VIP --+--> (T1/VIP, shard0) --> partial count/sum --+
         +--> (T1/VIP, shard1) --> partial count/sum --+--> merge T1/VIP
         +--> (T1/VIP, shard2) --> partial count/sum --+
```

This is only safe if each logical event contributes exactly once, partials are merged properly, and any correction/retraction can locate old contributions. **Do not arbitrarily salt** an order's revision stream when per-order sequencing is required. If the metric is distinct, never sum shard distinct counts; union sets or use a structure with valid merge rules.

## 5. Choosing Partitioning Units by Operation Characteristics

| Pipeline stage | Per-record | Per-batch | Per-key |
| --- | --- | --- | --- |
| Parse, schema validation | Very suitable | Suitable to reduce overhead | Usually unnecessary yet |
| Normalize timezone/currency with fixed rules | Suitable if records are independent | Suitable | Only needed if keyed state is involved |
| Filter `PAID` after validation | Suitable | Suitable | Not required |
| Dedup by `eventId` | Only with safe synchronized state | Local batch cannot dedup cross-batch | **Suitable** or external dedup store |
| Track revision/order state | Never assign arbitrarily to multiple writers | Needs cross-batch synchronization | **Preferred** keyed by business entity |
| Join fact/dimension | Stateless lookup if snapshot is immutable | Hash/sort join per partition/batch | By join key when stateful/distributed |
| Exact `count/sum` | Can map each event into a partial | **Very suitable** for partial merge | Suitable for group state |
| Average, variance | Needs proper accumulator | Merge sufficient statistics | State by group/window |
| Event-time windows | Per-event membership is independent | Partial per batch, then merge | **WindowKey state** to finalize/update |
| Session join or sequence pattern | Usually requires state | Batch only when closure bounds exist | **Requires per-key state/ordering** |
| Idempotent sink | Output record has stable key | Batch transaction/output version | Partition/order may matter |

### 5.1. Combining multiple levels at once

A sound design typically combines **record-level normalization → bounded batches to amortize overhead → keyed state for ordering/state correctness → partial aggregation → global merge**. You do not pick just one of the three for the whole pipeline.

What must remain invariant while optimizing:

1. **Logical identity** of events and business entities;
2. **Ordering to preserve** wherever revisions, sessions, or temporal joins exist;
3. **Mergeable operations** and required state;
4. **RAM/in-flight bounds** and durability boundaries;
5. **Output content and invariants** regardless of worker count or batch size.

## 6. Sample Dataset and Reconciliation Invariants

Consider a small snapshot of **15 payment deliveries** from two tenants. Customers are looked up via an immutable dimension uniquely keyed by `(tenantId,customerId)`. `PAID` status contributes to revenue; `CANCELLED` is valid but excluded from totals. Amounts are **non-negative integer VND**. Business days follow `Asia/Ho_Chi_Minh` derived from offset timestamps.

| Delivery | Event | VN Date | Tenant / segment | Amount VND | Handling |
| ---: | --- | --- | --- | ---: | --- |
| 1 | E1 | 29/11 | T1 / VIP | 100 | PAID |
| 2 | E2 | 29/11 | T1 / NEW | 200 | PAID |
| 3 | E3 | 29/11 | T1 / VIP | 50 | PAID |
| 4 | E4 | 29/11 | T2 / TRIAL | 300 | PAID |
| 5 | E5 | 29/11 | T1 / NEW | 500 | CANCELLED, valid but excluded |
| 6 | E6 | 29/11 | T1 / VIP | 150 | PAID |
| 7 | E7 | **28/11** | T1 / NEW | 75 | PAID |
| 8 | E8 | 29/11 | T2 / TRIAL | 40 | PAID |
| 9 | E9 | 29/11 | T1 / NEW | 80 | PAID |
| 10 | E10 | 29/11 | T1 / VIP | 120 | PAID |
| 11 | E2 (re-sent) | 29/11 | T1 / NEW | 200 | Duplicate with same `Instant`, not added |
| 12 | E11 | 29/11 | T1 / VIP | -20 | Rejected: negative amount |
| 13 | E1 (conflict) | 29/11 | T1 / VIP | 101 | Rejected: same event key, different amount |
| 14 | E14 | 29/11 | T2 / NEW | 25 | PAID |
| 15 | E15 | **28/11** | T1 / NEW | 25 | PAID |

Finalized input breakdown:

```text
receivedDeliveries = 15
acceptedUnique = 12
duplicateDeliveries = 1
rejected = 2
includedPaid = 11
excludedCancelled = 1

15 = 12 + 1 + 2
12 = 11 + 1
```

Correct business result table regardless of partitioning strategy:

| GroupKey `(businessDay,tenant,segment)` | Count | Sum (VND) |
| --- | ---: | ---: |
| 2026-11-28 / T1 / NEW | 2 | 100 |
| 2026-11-29 / T1 / NEW | 2 | 280 |
| 2026-11-29 / T1 / VIP | 4 | 420 |
| 2026-11-29 / T2 / NEW | 1 | 25 |
| 2026-11-29 / T2 / TRIAL | 2 | 340 |
| **Total** | **11** | **1,165** |

Every partitioning strategy—**per-record, per-batch, or per-key**—must produce **5 groups**, **11 contributions**, and **1,165 VND**, without creating extra money from multiple threads/batches/partitions. Varying partitioning is an **execution strategy** and must never alter metric definitions.

## 7. Java 17: Three Partitioning Strategies, One Identical Result

This standalone example implements three strategies on **the same normalized and deduplicated event list**:

1. **Per-record:** each `Event` is submitted to a `CompletableFuture` task returning an immutable **Contribution**. The calling thread combines results; no worker writes to a shared `HashMap`.
2. **Per-batch:** splits the list into slices of at most **3 events**; each task computes a separate `Map<GroupKey,Stats>`, then partials are merged.
3. **Per-key:** routes every `Event` with the same `GroupKey` to the same one of **3 lanes**; each lane is iterated **sequentially** by one task using its own map. Finally, lane results are merged.

The program also includes a reference branch using `Collectors.groupingBy` over the finite set for reconciliation. Approaches may run in parallel on an `ExecutorService` without relying on future completion order for correctness.

**Important assumption:** all `PAID` records aggregated here are **append-only logical events**, where each `eventId` contributes once. This is **not** an example of handling per-order revision updates. With revisions, place a **keyed state step by `(tenantId,orderId)`** before turning the latest version into a revenue contribution; never add each revision independently into the sum.

### 7.1. Source code

Save as `WorkPartitioningDemo.java` when practicing on Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class WorkPartitioningDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record CustomerKey(String tenantId, String customerId) {}
    record EventKey(String tenantId, String eventId) {}
    record Raw(String sourceRef, String tenantId, String eventId,
               String customerId, String status, String amountVnd,
               String eventTime) {}

    record GroupKey(LocalDate day, String tenantId, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int dayOrder = day.compareTo(other.day);
            if (dayOrder != 0) return dayOrder;
            int tenantOrder = tenantId.compareTo(other.tenantId);
            return tenantOrder != 0
                ? tenantOrder : segment.compareTo(other.segment);
        }
    }

    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, GroupKey group) {}

    record Contribution(GroupKey group, BigDecimal amountVnd) {}

    // Immutable value; merging does not mutate shared objects.
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    record Audit(String sourceRef, String decision, String reason) {}
    record Prepared(List<Event> included, List<Audit> audit,
                    long accepted, long duplicate, long rejected,
                    long excluded) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static String required(String text, String code) {
        if (text == null || text.isBlank()) {
            throw new DataProblem(code);
        }
        return text.trim();
    }

    static Event normalize(
            Raw raw, Map<CustomerKey, String> segments) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant when;
        try {
            when = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        String segment = segments.get(
            new CustomerKey(tenant, customer));
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }

        GroupKey group = new GroupKey(
            when.atZone(BUSINESS_ZONE).toLocalDate(),
            tenant, segment
        );
        return new Event(new EventKey(tenant, id),
                         status, amount, when, group);
    }

    static Prepared prepare(
            List<Raw> received,
            Map<CustomerKey, String> segments) {
        Map<EventKey, Event> uniqueById = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();

        for (Raw raw : received) {
            Event event;
            try {
                event = normalize(raw, segments);
            } catch (DataProblem ex) {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED", ex.getMessage()));
                continue;
            }

            Event previous =
                uniqueById.putIfAbsent(event.key(), event);
            if (previous == null) {
                audit.add(new Audit(
                    raw.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Audit(
                    raw.sourceRef(), "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED",
                    "CONFLICTING_EVENT_ID"));
            }
        }

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicate = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();

        List<Event> included = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();
        long excluded = uniqueById.size() - included.size();
        return new Prepared(included, audit, accepted,
                            duplicate, rejected, excluded);
    }

    // 1. Per-record: task only returns an immutable contribution.
    // No worker is allowed to mutate a shared result map.
    static Map<GroupKey, Stats> byRecord(
            List<Event> events, Executor pool) {
        List<CompletableFuture<Contribution>> futures =
            events.stream()
                .map(e -> CompletableFuture.supplyAsync(
                    () -> new Contribution(
                        e.group(), e.amountVnd()), pool))
                .toList();

        return futures.stream()
            .map(CompletableFuture::join)
            .collect(Collectors.groupingBy(
                Contribution::group,
                TreeMap::new,
                Collectors.reducing(
                    Stats.zero(),
                    c -> new Stats(1, c.amountVnd()),
                    Stats::plus
                )
            ));
    }

    // Local map is owned exclusively by the task processing that batch/lane.
    static Map<GroupKey, Stats> aggregateLocal(
            List<Event> events) {
        Map<GroupKey, Stats> result = new HashMap<>();
        for (Event e : events) {
            result.merge(
                e.group(),
                new Stats(1, e.amountVnd()),
                Stats::plus
            );
        }
        return result;
    }

    // Only the thread aggregating future results mutates the merged map.
    static Map<GroupKey, Stats> mergePartials(
            List<CompletableFuture<Map<GroupKey, Stats>>> futures) {
        Map<GroupKey, Stats> merged = new TreeMap<>();
        for (CompletableFuture<Map<GroupKey, Stats>> future : futures) {
            Map<GroupKey, Stats> partial = future.join();
            partial.forEach((key, stat) ->
                merged.merge(key, stat, Stats::plus));
        }
        return merged;
    }

    // 2. Per-batch: contiguous slices, each slice gets its own map.
    static Map<GroupKey, Stats> byBatch(
            List<Event> events, int batchSize, Executor pool) {
        if (batchSize < 1) {
            throw new IllegalArgumentException("INVALID_BATCH_SIZE");
        }
        List<CompletableFuture<Map<GroupKey, Stats>>> tasks =
            new ArrayList<>();
        for (int from = 0; from < events.size(); from += batchSize) {
            int to = Math.min(events.size(), from + batchSize);
            List<Event> batch = events.subList(from, to);
            tasks.add(CompletableFuture.supplyAsync(
                () -> aggregateLocal(batch), pool));
        }
        return mergePartials(tasks);
    }

    // 3. Per-key: all events with the same GroupKey go to the same lane.
    // Iterates each lane in list order; state is not mutated by multiple writers.
    static Map<GroupKey, Stats> byKey(
            List<Event> events, int laneCount, Executor pool) {
        if (laneCount < 1) {
            throw new IllegalArgumentException("INVALID_LANE_COUNT");
        }
        List<List<Event>> lanes = new ArrayList<>();
        for (int i = 0; i < laneCount; i++) {
            lanes.add(new ArrayList<>());
        }
        for (Event e : events) {
            int owner = Math.floorMod(
                e.group().hashCode(), laneCount);
            lanes.get(owner).add(e);
        }

        List<CompletableFuture<Map<GroupKey, Stats>>> tasks =
            new ArrayList<>();
        for (List<Event> lane : lanes) {
            tasks.add(CompletableFuture.supplyAsync(
                () -> aggregateLocal(lane), pool));
        }
        return mergePartials(tasks);
    }

    // Reference on small demo set: sequential grouping without reading worker state.
    static Map<GroupKey, Stats> recompute(List<Event> events) {
        return events.stream()
            .collect(Collectors.groupingBy(
                Event::group,
                TreeMap::new,
                Collectors.reducing(
                    Stats.zero(),
                    e -> new Stats(1, e.amountVnd()),
                    Stats::plus
                )
            ));
    }

    static void assertSame(
            Map<GroupKey, Stats> actual,
            Map<GroupKey, Stats> expected) {
        Set<GroupKey> keys = new TreeSet<>();
        keys.addAll(actual.keySet());
        keys.addAll(expected.keySet());
        for (GroupKey key : keys) {
            Stats a = actual.get(key);
            Stats b = expected.get(key);
            if (a == null || b == null || a.count() != b.count()
                    || a.sum().compareTo(b.sum()) != 0) {
                throw new IllegalStateException(
                    "GROUP_MISMATCH: " + key);
            }
        }
    }

    static long count(Map<GroupKey, Stats> data) {
        return data.values().stream()
            .mapToLong(Stats::count).sum();
    }
    static BigDecimal sum(Map<GroupKey, Stats> data) {
        return data.values().stream()
            .map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void report(String mode, Map<GroupKey, Stats> groups) {
        System.out.printf(
            "%s groups=%d count=%d sum=%s%n",
            mode, groups.size(), count(groups),
            sum(groups).toPlainString());
    }

    static Raw raw(String source, String tenant, String id,
                   String customer, String status, String amount,
                   String eventTime) {
        return new Raw(source, tenant, id, customer,
                       status, amount, eventTime);
    }

    public static void main(String[] args) throws InterruptedException {
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C3"), "NEW",
            new CustomerKey("T2", "C1"), "TRIAL",
            new CustomerKey("T2", "C2"), "NEW"
        );

        List<Raw> received = List.of(
            raw("orders#1", "T1", "E1", "C1", "PAID", "100",
                "2026-11-28T17:05:00Z"),
            raw("orders#2", "T1", "E2", "C2", "PAID", "200",
                "2026-11-29T00:10:00+07:00"),
            raw("orders#3", "T1", "E3", "C1", "PAID", "50",
                "2026-11-29T00:15:00+07:00"),
            raw("orders#4", "T2", "E4", "C1", "PAID", "300",
                "2026-11-29T00:20:00+07:00"),
            raw("orders#5", "T1", "E5", "C2", "CANCELLED", "500",
                "2026-11-29T00:25:00+07:00"),
            raw("orders#6", "T1", "E6", "C1", "PAID", "150",
                "2026-11-29T00:30:00+07:00"),
            raw("orders#7", "T1", "E7", "C3", "PAID", "75",
                "2026-11-28T16:30:00Z"),
            raw("orders#8", "T2", "E8", "C1", "PAID", "40",
                "2026-11-29T00:40:00+07:00"),
            raw("orders#9", "T1", "E9", "C2", "PAID", "80",
                "2026-11-29T00:45:00+07:00"),
            raw("orders#10", "T1", "E10", "C1", "PAID", "120",
                "2026-11-29T00:50:00+07:00"),
            // Same eventId/tenant, same Instant but different representation.
            raw("orders#11", "T1", "E2", "C2", " paid ", "200",
                "2026-11-28T17:10:00Z"),
            raw("orders#12", "T1", "E11", "C1", "PAID", "-20",
                "2026-11-29T00:55:00+07:00"),
            raw("orders#13", "T1", "E1", "C1", "PAID", "101",
                "2026-11-28T17:05:00Z"),
            raw("orders#14", "T2", "E14", "C2", "PAID", "25",
                "2026-11-29T01:00:00+07:00"),
            raw("orders#15", "T1", "E15", "C3", "PAID", "25",
                "2026-11-28T23:40:00+07:00")
        );

        Prepared prepared = prepare(received, segments);
        List<Event> events = prepared.included();
        if (received.size() != prepared.audit().size()
                || received.size() != prepared.accepted()
                    + prepared.duplicate() + prepared.rejected()
                || prepared.accepted() !=
                    events.size() + prepared.excluded()
                || received.size() != 15
                || prepared.accepted() != 12
                || prepared.duplicate() != 1
                || prepared.rejected() != 2
                || events.size() != 11
                || prepared.excluded() != 1) {
            throw new IllegalStateException("INPUT_RECONCILIATION_FAILED");
        }

        Map<GroupKey, Stats> reference = recompute(events);

        ExecutorService pool = Executors.newFixedThreadPool(3);
        Map<GroupKey, Stats> perRecord;
        Map<GroupKey, Stats> perBatch;
        Map<GroupKey, Stats> perKey;
        try {
            perRecord = byRecord(events, pool);
            perBatch = byBatch(events, 3, pool);
            perKey = byKey(events, 3, pool);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                throw new IllegalStateException("POOL_TERMINATION_TIMEOUT");
            }
        }

        assertSame(perRecord, reference);
        assertSame(perBatch, reference);
        assertSame(perKey, reference);
        if (reference.size() != 5 || count(reference) != 11
                || sum(reference).compareTo(
                       new BigDecimal("1165")) != 0) {
            throw new IllegalStateException("TOTALS_NOT_PRESERVED");
        }

        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d%n",
            received.size(), prepared.accepted(),
            prepared.duplicate(), prepared.rejected(),
            events.size(), prepared.excluded());
        report("RECORD", perRecord);
        report("BATCH", perBatch);
        report("KEY", perKey);
        reference.forEach((key, value) ->
            System.out.printf("%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(), key.segment(),
                value.count(), value.sum().toPlainString()));
        System.out.println("RECONCILIATION=PASS");
    }
}
```

### 7.2. Expected output

Compile/run when practicing with Java 17:

```text
javac WorkPartitioningDemo.java
java WorkPartitioningDemo
```

```text
received=15 accepted=12 duplicate=1 rejected=2 included=11 excluded=1
RECORD groups=5 count=11 sum=1165
BATCH groups=5 count=11 sum=1165
KEY groups=5 count=11 sum=1165
2026-11-28 | T1 | NEW | count=2 sum=100 VND
2026-11-29 | T1 | NEW | count=2 sum=280 VND
2026-11-29 | T1 | VIP | count=4 sum=420 VND
2026-11-29 | T2 | NEW | count=1 sum=25 VND
2026-11-29 | T2 | TRIAL | count=2 sum=340 VND
RECONCILIATION=PASS
```

**Interpretation:** Out of 15 deliveries, there are 12 unique valid events, one re-sent E2 record, and two rejected records (negative amount, conflicting E1). Among the 12 valid events, one `CANCELLED` is excluded from revenue. All three strategies preserve **11 logical PAID events** and produce the exact **5 groups / 1,165 VND**. E7 and E15 have event times on **28/11 in Vietnam** despite arriving in the 29/11 snapshot; grouping must use `eventTime`, not worker processing time.

### 7.3. What the program proves and what it does not prove

**Demonstrated logically:**

- Per-record tasks return **immutable** outputs and do not mutate a shared map.
- Per-batch, each task owns a **local** map and results merge by key.
- Per-key routes **the same GroupKey** to the same lane and processes each lane **sequentially**.
- `CompletableFuture::join` only reads completed results; it does not depend on task completion order because `Stats` addition is associative and commutative for the sample data.
- All three maps are reconciled against `recompute` over the **union of keys**, not merely the global total.

**Missing production guarantees:**

- The source `List`, `List<Future>`, batch sublists, lane lists, reference map, and results all reside in RAM. Spawning one task per event unboundedly will grow futures uncontrollably. Production requires **bounded in-flight**, streaming/chunked reads, and a state backend.
- `ExecutorService` only manages CPU/threads; there is no real broker, database, webhook, or checkpoint/offset protocol. `RECONCILIATION=PASS` verifies **one demo run** and does not guarantee exactly-once effects across crashes.
- Deduplication is performed **sequentially in RAM before partitioning work**. Production can parallelize validation first, but dedup/revision tracking must use synchronized state or partition by **business identity**—never treat `GroupKey` as a substitute for `EventKey`.
- The example uses `GroupKey.hashCode()` for local lane routing. A real system must pick a stable partitioner and mapping with versioning, state migration, and an ownership protocol when changing partition/worker counts.
- No runtime faults are injected mid-task; when a `CompletableFuture` completes exceptionally, `join()` throws a completion exception, requiring an appropriate retry/quarantine/rollback strategy.
- Comparing against `recompute` in the same program detects discrepancies across execution strategies but **does not replace a golden dataset or independent verification**: a shared bug in `normalize` or the revenue definition would make all four branches wrong together.

## 8. Race Conditions, Shared State, and Accumulator Design

When multiple tasks touch the same state, correctness depends on **ownership rules and update atomicity**, not just the collection's class name.

### 8.1. Three levels of state isolation

| State type | Example | Strategy |
| --- | --- | --- |
| **No shared state** | Parse/normalize records into immutable objects | Independent tasks; controlled result collection |
| **Task/batch-local state** | `HashMap<GroupKey,Stats>` inside a task | Partial aggregation then merge on another thread/step |
| **Keyed state with owner** | `latestOrder`, `windowStats` | Repartition by key, one logical writer, checkpointing |
| **Synchronized concurrent state** | `ConcurrentHashMap.merge`, atomic accumulator | Only when updates, ordering, and failure semantics are compatible |
| **Transactional state** | Ledger, sink, checkpoint | Coordinate commit/version to protect durable effects |

A `ConcurrentHashMap` allows concurrent access, yet:

- A `get→check→put` sequence is **not automatically atomic**.
- Merging by one key may be internally synchronized, but the merge function must be **pure, short, side-effect-free**, and cannot assume single execution across retries.
- For state spanning **two group keys** (retracting an old contribution from group A and adding to group B), single-key atomic updates do not guarantee the two groups transition together.
- `LongAdder` is useful for some concurrent metrics, but does not automatically yield a consistent snapshot alongside fields such as `sumAmount`, `revision`, and `checkpoint`.

Therefore, when order-version updates or joins span multiple related mutations, choose **keyed owner + state transaction/checkpoint** or a storage engine with explicit transactions, rather than scattering `synchronized` blocks without defining atomic boundaries.

### 8.2. Do not rely on parallel `forEach` with side effects

```java
// Problem: ArrayList is not thread-safe for concurrent add calls.
List<String> errors = new ArrayList<>();
records.parallelStream().forEach(record -> {
    if (!valid(record)) {
        errors.add(record.id());  // Can race, lose elements, or corrupt state.
    }
});
```

A safer option is to **turn validation results into data** and collect them:

```java
// Conceptual example: ValidationResult is an immutable record.
List<ValidationResult> decisions = records.parallelStream()
    .map(this::validate)
    .toList();

List<ValidationResult> rejected = decisions.stream()
    .filter(result -> !result.valid())
    .toList();
```

In large workloads, `toList()` also holds all results in RAM; use bounded chunking/buffering and durable audit storage. **Thread-safe does not mean memory-bounded.**

### 8.3. Collector ordering and arithmetic

Exact integer/`BigDecimal` addition and `(count,sum)` merging are relatively friendly to parallel reduction. However:

- With `double`, different summation orders yield different floating-point rounding errors.
- For fees, **round per group**, not per partial before adding; retain exact sums and round at finalization.
- For string concatenation, "pick the latest," first/last, or sequence-based state updates, **order usually affects meaning**.
- With `Collectors.toMap(...)` when duplicate keys exist, choose a merge function matching the contract rather than letting it throw by default or picking "whichever arrived last" when revisions matter.

`Collectors.groupingByConcurrent` can help certain parallel grouping problems, but it does not preserve encounter order needed by sequence-based algorithms, and contention/hot keys can make it slower. Use it only when collector constraints and data semantics allow.

## 9. Bounded In-Flight, Backpressure, and Choosing Batch Size

**Tasks created**, **tasks currently running**, **records/batches waiting**, **state volume**, and **unacknowledged sink requests** are distinct quantities. `Executors.newFixedThreadPool(4)` only bounds **the number of simultaneously executing threads**; the default internal queue of a fixed thread pool can continue accepting unbounded tasks, inflating RAM if producers submit faster than consumers process.

### 9.1. Quantifying backlog

If the source emits `λ=12,000 events/second` and the system processes steadily at `μ=9,000 events/second`, backlog grows roughly at:

```text
growthRate ≈ max(0, λ - μ) = 3,000 events/s
after 60 seconds ≈ 180,000 unprocessed events
```

Even when limiting the executor to 8 threads, if each task holds one event, 180,000 queued tasks consume significant heap and GC effort. If each event averages 500 bytes (a simple assumption including object storage), queued payload data alone equates to roughly **90 MB**, excluding futures, queue nodes, serialization, state, and headroom.

### 9.2. Required limits

| Limit | Purpose |
| --- | --- |
| `maxConcurrentTasks` | Bounds actively executing workers/tasks |
| `maxQueuedTasks` | Prevents the executor from holding unbounded work units |
| `maxInFlightRecords` | Bounds total admitted events not yet processed/acknowledged |
| `maxInFlightBytes` | Guards against large payloads even when record count is small |
| `batchMaxRecords / batchMaxBytes` | Bounds each chunk's size |
| `batchMaxWait` | Avoids waiting indefinitely to fill a batch during low traffic |
| `stateKeys / stateBytes` | Bounds keyed, join, and window state |
| `maxRetryAttempts / retryAge` | Prevents infinite retries from consuming all workers |

A proper architecture typically uses **bounded queues + backpressure signals to a source capable of retaining backlog**, or a durable inbox/log from which consumers pull at a controlled pace. When a queue is full, choose **bounded waiting, throttling, contract-based retries, or durable persistence**—never silently drop transactions.

In particular, `ThreadPoolExecutor.CallerRunsPolicy` makes the submitting thread execute the task directly, slowing down the producer in some cases, yet it **is not a complete solution**: inspect behavior during executor shutdown, timeouts, task failures, and ACK boundaries. Never treat swapping the rejected-execution policy alone as proof of "zero event loss."

### 9.3. There is no fixed optimal batch size

Choose `batchSize` based on:

- Task creation overhead and source/sink communication overhead;
- Record size distribution, error rate, and per-event processing cost;
- Target latency, including p95/p99 rather than throughput alone;
- RAM and concurrent batch count;
- Rollback/retry granularity for a batch;
- Hot-key characteristics and whether batching enables partial aggregation before shuffle.

A guiding model:

```text
batchMemory ≈ sum(payloadAndObjectBytes)
              + partialStateBytes + temporaryBuffers

inFlightMemory ≈ concurrentBatches × batchMemory
                 + queueBytes + stateCache + headroom
```

Do not slice batches via `subList` over a gigantic `List` and assume RAM is saved; `subList` is a view over the underlying list. The Java example in Section 7 **intentionally uses a small List**; production should stream chunks from durable storage and release/commit each chunk in order.

## 10. When Data Has Corrections and Per-Key Ordering

Suppose order `T1/O9` produces three changes:

| Revision | Status | Amount VND | Current contribution |
| ---: | --- | ---: | --- |
| 1 | PAID | 100 | 100 |
| 2 | PAID | 150 | Retract 100, add 150 |
| 3 | CANCELLED | 150 | Retract 150, final contribution 0 |

If you arbitrarily distribute the three revisions to three workers and add amounts from all three deliveries, the total becomes **400 VND** even though the order was ultimately cancelled. Nor can all revisions be deduplicated by `orderId` as duplicates: revisions are **valid updates**, not duplicate deliveries.

### 10.1. Two layers of keys

A design typically requires:

```text
Changelog (tenantId, orderId, revision)
    -> route by (tenantId, orderId)
    -> check revision, select latest state
    -> retract old contribution, add new contribution
    -> route delta by (businessDay, tenantId, segment)
    -> aggregate group/window
```

Per-`(tenantId,orderId)` state may store:

```text
lastAcceptedRevision
currentStatus / currentAmount / currentGroupKey
lastAppliedSourcePosition
sourceRef / ruleVersion
```

Related state transitions require **consistent checkpoints/transactions or idempotent protocols**. If the source guarantees per-order ordering, a single-key owner simplifies this; otherwise, add a bounded wait buffer and revision-conflict policy.

### 10.2. Switching groups is not a single-place delta addition

Order `O9` changes `businessDay` from 28/11 to 29/11, with the same 150 VND:

```text
old group: (2026-11-28,T1,VIP) -> count -1, sum -150
new group: (2026-11-29,T1,VIP) -> count +1, sum +150
```

If the order owner emits two updates yet the sink only receives one, reconciliation discrepancies occur (**missing from old group or extra in new group**). Capture the combined effect using transactions, durable changelogs, and safe reprocessing mechanisms.

### 10.3. Overlapping sliding windows

A single logical event can belong to multiple event-time windows, e.g., `W=10 minutes, slide=5 minutes`. When routing by `WindowKey`:

```text
E1 at 10:07 -> window [10:00,10:10) + window [10:05,10:15)
```

These are **two intentional contributions**, unlike a duplicate delivery. When reconciling, compare `sum(window.count)` against **valid window memberships**, not simply unique event count. If a correction shifts the timestamp, retract the event from **all old windows**, then add it to the new windows. Once window state has been evicted, apply late-correction/backfill rules.

## 11. Batch, Streaming, and Distributed: Different Work Boundaries

### 11.1. Finite batch

Batch jobs have an input snapshot and an end point. You can:

- Split files into chunks by bytes/lines and parse in parallel;
- Sort or partition by `GroupKey`, compute partials, and merge;
- Run sub-pipelines per tenant when there are no cross-tenant joins;
- Finalize results after confirming **every chunk** within the source scope has been processed;
- Run a full recompute on the same snapshot to reconcile against incremental output.

If a batch fails midway, distinguish **committed partials** from temporary results. Re-running must never add outputs from both old and new attempts. When data exceeds RAM, use external sort, spilling, a state store, or a distributed engine rather than `collect(toList())` over the entire file.

### 11.2. Continuous streaming

Streams have no natural end, so they require:

- **Consumer progress:** partition/offset or cursor, plus intake throttling;
- **Keyed state:** right business key and window key at the right owner;
- **Event time and watermarks:** decide window membership/closure even with late data;
- **Bounded queues and state retention:** prevent OOM without dropping financial data under overload;
- **Checkpoint + sink commit:** recover state and source progress consistently;
- **Output semantics:** keyed/versioned upsert or deltas, never blindly adding update snapshots onto old totals;
- **Side output/quarantine:** separate contract-violating records from infrastructure retries.

A micro-batch covering offsets `[100,200)` can contribute to multiple windows, and one window can receive events from multiple micro-batches. **Batch boundaries are not automatically window boundaries or completion boundaries for a `GroupKey`.**

### 11.3. Distributed processing, shuffle, and ownership

In a cluster, hash partitioning by `customerId` at a join step is not automatically right for aggregating by `(businessDay,segment)`. **Shuffle/repartition** between steps is usually necessary.

| Stage | Appropriate partition | What to verify |
| --- | --- | --- |
| Source log | Topic partition by source key | Which ordering does the broker guarantee? |
| Dedup/revision | Business event/order key | Do duplicate/stale/conflicting deliveries share the same owner? |
| Reference join | Join key or broadcast dimension | Join multiplicity, snapshot version, slow reference arrivals |
| Aggregate | Group/window key | Partial merge, skew/hot keys, no double contributions |
| Sink | Output key/version | Idempotent writes, transactions, progress commit |

When scaling workers up or changing partition counts, `hash(key) mod P` can reassign **many keys to new owners**. Two owners must never simultaneously believe they are the authoritative writer. Enforce checkpoints, state migration, fencing/versioning, and source–state–sink consistency according to engine capabilities.

If one worker handles keys A and B while another handles C, **never conclude** "missing reference" or "no late events" from local data alone when related records may live in another partition.

## 12. Errors, Retries, and Checkpoints: Where Partitioning Can Go Wrong

A batch/lane failure scenario:

```text
1. Worker-1 processes 100 events, computes partial P1.
2. Worker-1 writes P1 to staging output.
3. Worker crashes before committing source progress.
4. Scheduler retries the same range and produces P2.
5. If both P1 and P2 are merged, revenue is doubled.
```

To prevent this:

1. Tag partials with **`sourceSnapshot` / `partition` / `[startOffset,endOffset)` / `runId` / `attemptId`**.
2. Count only **the partial from the committed attempt** per the defined protocol.
3. Persist **state checkpoints and source progress** consistently; never commit offsets ahead of durable effects.
4. Sink uses **idempotent upserts or transactions** keyed by output key/version; retries never create extra additions outside the contract.
5. When a task fails due to an invalid record, write **`sourceRef + reason code`** to a durable quarantine path, avoiding infinite retries on permanently invalid data.
6. When the sink, broker, state backend, or network fails, **retry/halt per infrastructure policy**; never misclassify technical failures as `INVALID_DATA`.

**Exactly-once effect** does not mean a message is transmitted only once. A broker may redeliver and a task may run two attempts; the goal is **an end effect with exactly one logical contribution** backed by durable state.

### 12.1. A failure between two different groups

When applying a correction from group A to B, two updates may be needed:

```text
A -= oldContribution
B += newContribution
```

If task A succeeds and task B fails, the interim report is short; if task B retries twice, B has excess. To preserve correctness, use **multi-group transactions** where supported, an **idempotent durable changelog delta with event/version IDs** applied idempotently by consumers, or **output revisions** published only after all groups for that revision are computed and reconciled. Ensure consumers **never** treat interim states as complete snapshots.

### 12.2. Ordering between checkpoint and publication

A conceptual sequence:

```text
Poll/receive data -> validate -> update state
    -> durable state/output checkpoint or transaction
    -> commit source progress
    -> expose output as committed
```

Actual ordering and mechanisms depend on the engine/sink. Simply moving a `commit()` call to the end of a Java method does not solve cross-system crash atomicity.

## 13. Measure Performance Before Increasing Concurrency

Choose per-record, batch, or keyed partitioning using **real metrics**, not theory alone.

### 13.1. Metrics to monitor

| Metric | Question to answer |
| --- | --- |
| `input_records_per_second` | How much data is the source producing? |
| `completed_tasks_per_second` | Is task completion keeping up with the source? |
| `records_per_task`, `task_queue_depth` | Are tasks too small or too numerous? |
| `inflight_records`, `inflight_bytes` | Is pending memory approaching limits? |
| `batch_size_p50/p99`, `batch_processing_latency` | Are overly large batches causing tail latency? |
| `worker_utilization`, `cpu_usage`, `gc_pause` | Will adding threads help or only increase contention? |
| `active_keys`, `state_bytes` | Is keyed state exceeding budget? |
| `top_key_share`, `partition_skew_ratio` | Is a hot key causing bottlenecks? |
| `source_lag`, `watermark_lag` | Is delay at ingestion or in event-time progress? |
| `checkpoint_duration`, `checkpoint_failures` | Can rescale/restart still recover? |
| `duplicate_delivery_count`, `retry_count` | Does raising concurrency increase duplicates? |
| `rejected_by_reason`, `quarantine_write_failures` | Are invalid records handled completely and durably? |
| `reconciliation_diff_count/sum` | Do distributed numbers match the source/reference? |

### 13.2. Benchmarking across low-cardinality, high-cardinality, and hot keys

| Workload | Partitioning to consider | What to measure |
| --- | --- | --- |
| 1M independent records, CPU-bound parsing | Per-batch or record worker pool | Task overhead, CPU saturation, allocation |
| Many small records, sink supports bulk writes | Size/time-bounded batches | Throughput, p99 latency, timeouts/retries |
| 1M events, only 10 group keys | Keyed/partial aggregation | Hot-key CPU, contention, shuffle bytes |
| 1M events, nearly 1M keys | Partitioned/external state | RAM/state bytes, skew, checkpoints |
| One tenant accounts for 80% | Hot-key partial/salting if semantically valid | Hot partition lag, merge overhead |
| Out-of-order revisions | Order-keyed state + versioning | Stale/conflict policy, correctness |
| Large W/S sliding windows | Pane/partial/window-keyed | Membership fan-out, update rate, late corrections |
| Many events with very large p99 payloads | Byte-bounded batches + bounded queue | Peak RSS, OOM, and parse time |

**Adding threads alone does not scale throughput infinitely.** For CPU-bound work, core count and coordination cost are the limits; for I/O-bound work, source/sink latency, connection pools, and quotas usually matter more. `parallelStream`, executor pools, keyed stream runtimes, and virtual-thread servers serve different needs; do not lump them into a single notion of "parallel."

### 13.3. Reconciliation is a prerequisite for shipping optimizations

When changing `batchSize`, `workerCount`, or the partitioner, run against the same frozen source dataset and check:

```text
received = acceptedUnique + duplicate + rejected
acceptedUnique = included + excluded

sum(group.count) = included
sum(group.sum) = sum(amount of included logical events)

for each groupKey in union(baseline.keys, candidate.keys):
    baseline.count == candidate.count
    baseline.sum   == candidate.sum
```

With corrections/revisions, also compare **latest entity state** and all retractions; with overlapping windows, `sum(group.count)` is **valid membership count**, not necessarily event count. Checking only one global monetary total can miss offsetting discrepancies like `+100` in one group and `-100` in another.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a `Future` per event unboundedly | Queue/future objects grow, OOM | Bounded in-flight, chunks, or streaming stages |
| Using `parallelStream().forEach` to write a shared `HashMap` | Races, lost updates | Immutable results, collectors/partials, or keyed owner |
| Thinking `ConcurrentHashMap` makes all logic atomic | `get→put` and multi-key updates remain non-atomic | Contract-compliant `merge/compute` or transactions |
| Deduplicating only inside each batch with no shared state | Duplicates in other batches still count | Durable/cross-batch dedup by event key |
| Splitting revisions of one order across multiple workers | Stale overwrites or double counting | Keyed state per order with revision checks |
| Adding partial `average` values directly | Wrong weighting | Merge `(sum,count)` |
| Adding distinct counts across shards | Counts one customer multiple times | Union IDs or merge valid sketches |
| Overly large batches with no byte threshold | High latency and potential OOM | Bound records, bytes, and wait time |
| Overly small batches for every workload | High task/scheduling overhead | Benchmark throughput and p99 latency |
| Adding workers without addressing hot keys | One partition stays bottlenecked | Partial aggregation/salting with valid merge |
| Rebalancing without safe state handoff | Two owners or lost state for a key | Checkpoints, migration, fencing/versioning |
| Emitting partials before commit and merging retry attempts | Doubles money | Read only committed partials; enforce idempotency |
| Checkpointing before durable sink commit | Crash can lose contributions | Coordinate progress–state–sink |
| Rounding per batch before summing | Fee total diverges from group-rounding contract | Keep exact partials; round at finalization |
| Using processing time when worker threads lag | Events land in wrong windows | Use event time, watermarks, and lateness policies |
| Reconciling only the global total | Hides offsetting group errors | Compare union of `GroupKey`, count, and sum |

## 15. Practice Exercises

**Exercise 1 — Choosing the unit of work.** For (a) parsing a CSV line, (b) recording an order's latest revision, (c) computing count/sum by segment, and (d) sending a batch INSERT to a database, choose per-record, per-batch, or per-key. Give one case requiring two strategies together.

**Exercise 2 — Race condition.** Two tasks both read T1's revenue as 100 VND; task A adds 20 and task B adds 30 via `get→put` on a shared map. Which wrong outcomes can appear? Why does switching to `ConcurrentHashMap` while keeping the same sequence fail to guarantee 150?

**Exercise 3 — Batch partials.** Batch A has `count=2,sum=300` and batch B has `count=3,sum=175` for the same group. Compute the merged result. If A retries after failure and both old and new partials of A are merged, what is wrong and at which boundary is it fixed?

**Exercise 4 — Keyed revisions.** Order O9 has revisions `PAID 100`, `PAID 150`, `CANCELLED 150`. Why is having three independent tasks add amounts wrong? Describe `latestState` and exact retraction/addition steps.

**Exercise 5 — Group key migration.** A PAID 200 VND order moves from day 28 to day 29 within the same tenant/segment. State the deltas for `count/sum` in both groups. Why is applying `+0` to the global total insufficient for updating a dashboard?

**Exercise 6 — Backpressure.** Source emits 12,000 events/s while processing handles 9,000 events/s. After 60 seconds, how big is the backlog? Will `newFixedThreadPool(8)` keep waiting tasks under 100? Propose two essential operational limits.

**Exercise 7 — Hot keys.** 70% of transactions go to `T1/VIP`; the system has 8 partitions by `GroupKey`. Why can one partition bottleneck while several workers stay idle? In the `sum/count`-only case, propose safe partial splitting and merging.

**Exercise 8 — Partition key selection.** Why can dedup by `(tenantId,eventId)` not replace keyed revisions by `(tenantId,orderId)`? What must a pipeline switching to aggregate by `(businessDay,tenantId,segment)` do if data is currently partitioned by order?

**Exercise 9 — Arithmetic.** Two workers have `sum=100,count=2` and `sum=800,count=8`. What is the global average? Why is rounding per-batch averages before merging prone to error?

**Exercise 10 — Streaming and windows.** With a 10-minute sliding window sliding every 5 minutes, which windows does E1 at 10:07 contribute to? If E1 is re-delivered, how many new valid contributions does it make? If E1 is corrected to 10:16, which groups must update?

**Exercise 11 — Checkpointing.** Worker A wrote partial P1 for `[offset 100,150)` and crashed before commit; worker B retried the same range and wrote P2. Design partial keys and commit status so both are not merged. If results were already published downstream, how should output versions be handled?

**Exercise 12 — Java reconciliation.** Using the 15 deliveries in the example, verify accepted, duplicate, rejected, included counts, and total revenue. If the per-batch branch misses group `2026-11-28/T1/NEW` while the global total still matches another approach, how should reconciliation catch it?

**Answer hints:** Ex. 1: parse per-record; latest order per-key; aggregate per-batch partials then group/per-key merge; database write per-batch. Ex. 2: lost update yielding 120 or 130 instead of 150. Ex. 3: correct merge `count=5,sum=475`; double-adding A gives `count=7,sum=775`. Ex. 4: keep final revision, retract 100 then add 150, then retract 150 upon cancellation; final contribution is 0. Ex. 5: day 28 `(-1,-200)`, day 29 `(+1,+200)`. Ex. 6: `(12,000−9,000)×60=180,000`; a fixed pool does not bound its queue. Ex. 7: technical subkeys merged exactly once. Ex. 8: route by order for revisions, then shuffle/repartition by group for aggregation. Ex. 9: `(100+800)/(2+8)=90`, not the simple average of 50 and 100 which is 75. Ex. 10: E1 belongs to `[10:00,10:10)` and `[10:05,10:15)`; duplicate delivery adds **0 contributions**; when corrected to 10:16, retract from the two old windows and add to `[10:10,10:20)` and `[10:15,10:25)`. Ex. 11: only one committed attempt/partial counts, keeping source progress and sink versions consistent. Ex. 12: `15=12+1+2`, `12=11+1`, valid group count is **5**, correct sum is **1,165 VND**; compare the **union of GroupKeys, counts, and sums**, not just the total.

### Summary

- **Per-record** suits independent transformations; **per-batch** reduces overhead and supports partial aggregation; **per-key** is required for state, revisions, joins/windows, and business ordering constraints.
- Pick **the right ownership key per stage**: `eventId` for dedup, `orderId` for revisions, `GroupKey` for aggregation. Repartitioning between stages may be necessary.
- **Shared mutable state is not safe merely because threads exist.** Prefer immutable objects, task-local maps, mathematically valid merges, or single-owner keyed state with a commit protocol.
- Thread counts, batch sizes, and partition counts must be paired with **queue/byte limits, backpressure, replay safety, checkpoints, and idempotent sinks**; never use parallelism to mask chronic overload.
- Across batch, streaming, and distributed pipelines, **changing how work is partitioned must never change business results**. Verify on the same snapshot via logical identity, per-key count/sum, revisions/corrections, and publication status.
