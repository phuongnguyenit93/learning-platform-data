# Distinguishing Flow Configuration from Runtime Data and Runtime State

When designing a data processing pipeline, three categories of information routinely appear inside the same program: **flow configuration** specifies *what the pipeline must do*, **runtime data** is *what the pipeline is currently processing*, and **runtime state** remembers *what has already happened so subsequent processing remains accurate*. Confusing these categories easily leads to non-reproducible results, double-counted records, inability to recover from failures, or configuration changes corrupting in-flight calculations.

This lesson sits in the **Flow Design** chapter of the **DATA_PROCESSING** module. We use normalization, filtering, transformation, joining, grouping, and aggregation examples with Java Collections and the Stream API, then examine implications for batch, streaming, and distributed execution. Concepts like **window, state, checkpoint, watermark, backpressure, and replay** can only be applied properly once you distinguish what belongs to configuration, data, or state.

## 1. Three Concepts, Three Roles

| Category | Question Answered | Examples | Who Creates/Updates? | Typical Lifecycle |
| --- | --- | --- | --- | --- |
| **Flow configuration** (*flow configuration/definition*) | **Under which rules and structure do we process?** | Steps `normalize → filter → enrich → group → sum`; reporting timezone; window size; rule version; concurrency limits | Designer, deployment config, or orchestrator; changed via version control | Loaded and fixed for a given run or pipeline version |
| **Runtime data** | **Which concrete event/record is flowing through the pipeline?** | Event `E-101`, amount `100000 VND`, `customerId=C1`, `eventTime=10:03`; normalized records; join results | Emitted by sources and produced by transformations | Changes per record/batch; can be stored or emitted |
| **Runtime state** | **What must the pipeline remember from prior processing?** | Running window totals, seen `eventId` set, records awaiting join, processed offsets, watermarks, checkpoint progress | Maintained by engine/workers during processing; snapshotted and restored | Evolves with events, bounded in lifetime, and must recover on failure |

A **configuration** may hold `windowSize=5 minutes`; a **record** holds `eventTime=10:03`; and **state** may hold `total[(10:00, VIP)] = 350000`. These three values are causally linked, yet differ in role and management.

```mermaid
flowchart TB
    C["Flow configuration v3: steps, rules, windows"] -. "governs" .-> P["Pipeline: ingest → normalize → filter → join → aggregate"]
    D["Data: continuous order events"] --> P
    R[("State: seen IDs, window totals, offsets")] <--> P
    P --> O["Output: revenue by group"]
    R -. "snapshot / restore" .-> K[("Checkpoint")]
```

**Core point:** the same configuration can process millions of records; each record passes through steps to produce new data; aggregate state remembers accumulated values across records. One piece of infrastructure might store all three, yet how we **store, modify, and verify** them must stay separate.

## 2. Flow Configuration: The Processing Blueprint

Configuration describes the **processing structure** and the designer's deliberate choices. A flow can be declared using YAML, JSON, Java code, a builder API, a drag-and-drop UI, or a combination of these. Storage format does not dictate nature; an immutable Java object can also represent configuration.

Illustrative configuration example:

```yaml
flowId: paid-revenue-by-segment
flowVersion: 3
input:
  source: order-events
  schemaVersion: 2
steps:
  - normalize
  - deduplicate-by-event-id
  - filter-paid
  - join-customer-segment
  - group-by-window-and-segment
  - sum-amount-vnd
rules:
  includedStatus: PAID
  reportTimezone: Asia/Ho_Chi_Minh
  windowType: tumbling
  windowSize: PT5M
  allowedLateness: PT10M
  customerSegmentSnapshot: customers-2026-11-28
operationalLimits:
  maxInFlight: 1000
output:
  destination: revenue-window-summary
  key: [windowStart, segment, flowVersion]
  writeMode: upsert
```

This is a **design specification**, not a complete streaming program. An actual engine must interpret and implement the steps, state management, watermarks, checkpoints, and load limits. `allowedLateness` is a **configured lateness rule**; the current watermark is **observed state**. `maxInFlight` is a **configured limit**; the current number of waiting items is an **operational runtime metric**.

### 2.1. What Belongs in Configuration

- **Routing and topology:** sources, sinks, step order, error routing branches, transformation names, and dependency graph.
- **Business rules:** which statuses count, revenue definition, currency unit, join/grouping keys, metric version.
- **Time rules:** reporting timezone, window type, window size, watermark policy, and allowed lateness interval.
- **Operational bounds:** worker or task counts, concurrency/buffer limits, retry policies, state retention duration, checkpoint intervals, and alert thresholds.
- **Versions and references:** schema version, rule ID, lookup table snapshot version, and output destination.

Ideally, every processing run has an **explicit configuration ID and version**. When recomputing an older batch, you must know which rules, timezone, and reference data version were applied. Knowing only "ran the latest code" is insufficient if calculation rules have changed.

### 2.2. Configuration Is Not Where Changing Data Belongs

The following values generally **do not belong in flow configuration**:

| Value | Proper Classification | Reason |
| --- | --- | --- |
| `eventId = E-101` in incoming message | Input data | Varies per event |
| `amountVnd = 100000` of an order | Input data | Business payload being processed |
| Accumulated revenue for the 10:00 window | Runtime state | Changes after each event |
| Processed broker offset up to 8217 | Progress state | Depends on run and partition |
| `currentQueueDepth = 850` | Current runtime observation | Fluctuates with load; can be exported as a metric |
| Customer table with 500,000 rows | **Reference data** | Data used for joining; configuration can point to its **version** |

For instance, `customerSegmentSnapshot=customers-2026-11-28` in YAML is a **configuration reference**; the row `{customerId: C1, segment: VIP}` inside that snapshot is **reference data**. Do not treat every dataset loaded at startup as configuration. A large lookup table remains data even when cached in memory for fast joins.

## 3. Runtime Data: Each Record Carries Business Content

Runtime data is what enters, moves between steps, and leaves the flow. Example payment event source:

```json
{
  "eventId": "E-101",
  "customerId": "C1",
  "amountVnd": "100000",
  "status": "paid",
  "eventTime": "2026-11-28T10:03:00+07:00"
}
```

The **normalize** stage can produce a new object with `status=PAID`, `amountVnd=BigDecimal(100000)`, and `eventTime` parsed into an `Instant`. After **join**, the object gains `segment=VIP`. After **group/aggregate**, one or more input records contribute to a summary row keyed by `(windowStart, segment)`.

Across these steps, data changes **shape** and **meaning**:

```text
RawOrderEvent --normalize--> ParsedOrderEvent
ParsedOrderEvent --filter-->  EligibleEvent
EligibleEvent --join-->     EnrichedEvent
EnrichedEvent --group-->   WindowContribution
WindowContribution --sum--> WindowRevenue
```

Both `RawOrderEvent` and `EnrichedEvent` are data; they do not become configuration just because they are Java objects. The **final emitted total revenue** is output data; the **running sum kept while waiting for the next event** is internal state. Sometimes both hold the same numeric value at an instant, yet their roles and lifecycles differ.

### 3.1. Record Immutability Aids Traceability

In Java, you can use `record`s to represent data values, creating a new object at each step rather than repeatedly mutating fields of one object. For example:

```java
record RawOrder(String eventId, String amountText, String statusText) {}
record ParsedOrder(String eventId, java.math.BigDecimal amount,
                   String status) {}

RawOrder raw = new RawOrder("E-101", "100000", " paid ");
ParsedOrder parsed = new ParsedOrder(
    raw.eventId(), new java.math.BigDecimal(raw.amountText().trim()),
    raw.statusText().trim().toUpperCase(java.util.Locale.ROOT));
```

A `record` defines a concise data carrier with `final` field references; however, it **does not guarantee deep immutability** if a field holds a mutable `List` or `Map`. When deep immutability is needed, control copying and collection exposure. Data held in a batch `List` may be bounded; data received from a broker may arrive continuously. Both remain **runtime data** despite different ingestion mechanisms.

### 3.2. Metadata Accompanying Data Is Not Necessarily State

A message may be wrapped with `source`, `partition`, `offset`, `ingestedAt`, and `schemaVersion`. These are **metadata of that specific delivery**. By contrast, `lastCommittedOffset` saved by the consumer to know where to resume is **progress state**. Separating these two roles prevents confusing *an offset inside an envelope* with *an offset safely processed*.

## 4. Runtime State: The Pipeline's Logical Memory

Per-record operations like `map` or `filter` can run without remembering past records. However, **deduplication, incremental grouping/aggregation, two-stream joins, and windowed emissions** usually require remembering what has passed through. That is runtime state.

| State Type | Example | Why Needed? | When Cleared? |
| --- | --- | --- | --- |
| **Deduplication state** | Set of processed `(sourceId, eventId)` | Replayed events do not add duplicate money | Based on dedup window and source replay horizon |
| **Aggregation state** | `sum[(10:00, VIP)] = 350000` | Update totals as new events arrive | After window closes and allowed lateness expires |
| **Join state** | Payment events waiting for customer or matching record | Pair events arriving asynchronously | Based on wait timeout, TTL, and missing-match rules |
| **Progress state** | Safely processed offsets/partitions | Resume from the right position after failure | Updated and checkpointed with progress |
| **Time state** | Watermark, timers, pending emission windows | Know when to close or update windows | Based on event progress and lateness policy |
| **Operational state/metrics** | Queue depth, in-flight requests, pending retry count | Load throttling, system health monitoring | Varies with load; not necessarily checkpointed business state |

**State does not have to live in RAM.** An engine can keep state in memory, a key-value store, disk, or distributed storage; state snapshots are persisted durably for recovery. Conversely, raw data stored in a database remains **source data**—it does not become runtime state simply because it resides on disk.

### 4.1. How Changes on the Same Group Key Evolve State

Suppose configuration uses a 5-minute tumbling window, includes only `PAID`, and joins segment `VIP`:

| Delivery | New Data | Operation on State | `total[(10:00, VIP)]` |
| --- | --- | --- | ---: |
| 1 | `E-1`, 100,000, at 10:01 | Mark `E-1` seen, add 100,000 | 100,000 |
| 2 | `E-2`, 200,000, at 10:03 | Mark `E-2` seen, add 200,000 | 300,000 |
| 3 | Replay of `E-2` | Detect duplicate, **do not add** | 300,000 |
| 4 | `E-3`, 50,000, at 10:04 | Mark `E-3` seen, add 50,000 | 350,000 |

**The 5-minute window configuration never changed** across all four deliveries. **Data** differed on each delivery. **State** transitioned through 100,000 → 300,000 → 300,000 → 350,000. If you save only the flow definition and lose `seenIds` plus running totals, a restart can double-count or lose unpersisted sums.

### 4.2. Where Do Watermark, Checkpoint, and Backpressure Belong?

Distinguish **configured rules** from **current runtime values**:

| Concept Pair | Flow Configuration | Runtime State / Observation |
| --- | --- | --- |
| Window | `windowSize = PT5M`, `windowType = tumbling` | Current totals, record counts, and active timers per window |
| Late event | `allowedLateness = PT10M` | Current watermark; whether a window can still be updated |
| Checkpoint | `checkpointInterval = PT30S` | Latest completed checkpoint, state/offset contents inside snapshot |
| Backpressure | `maxInFlight = 1000`, buffer limits | Currently 870 pending items, rising lag, actual throughput |
| Retry | `maxRetries = 3`, backoff intervals | Which records are retrying and attempt counts |
| Partitioning | Partition state by `customerId` or `(windowStart, segment)` | Which worker owns which partition; actual per-key state |

For continuous streaming systems, a **watermark is an estimate of event-time progress**, not a fixed configured timestamp. How watermarks are generated is a rule; **where the watermark currently stands** is state derived from observed data and engine mechanics. A watermark passing a window's end does not strictly prove no older events remain, so a late-event policy is still necessary.

## 5. Lifecycle of Configuration, Data, and State

A deployment lifecycle typically follows these stages:

```mermaid
flowchart LR
    A["Define flow + version"] --> B["Validate configuration and schema"]
    B --> C["Start worker, load reference data"]
    C --> D["Receive and process records"]
    D --> E["Update state / write results"]
    E --> F["Checkpoint state and progress"]
    F --> D
    F -. "recover after failure" .-> C
```

1. **Design:** define steps, source/sink contracts, schemas, join/group/window rules, and error handling. Configuration must be validated before running.
2. **Startup:** load configuration of a specific version along with matching reference data; initialize empty state or restore a compatible snapshot.
3. **Processing:** incoming data creates intermediate data and reads/updates state; output records emit when rules trigger.
4. **Progress tracking:** coordinate state checkpoints with read positions and sink write effects so replays neither duplicate nor drop results.
5. **Stopping or upgrading versions:** ensure a clean recovery point; never apply old state to a changed key/window definition without a compatibility or migration plan.

**Failure example:** a worker adds `E-5` to an in-memory total then crashes before checkpointing. If the source supports replay, the worker re-reads `E-5` and rebuilds state from the prior snapshot. Whether replay succeeds depends on **how snapshots, offsets, and sink writes are coordinated**. Keeping a deduplication `Set` in RAM alone does not guarantee *exactly-once effects*.

## 6. Java 17: Separating FlowConfig, Record Data, and RuntimeState

The following example simulates a worker processing payment events by **Vietnam business day and 5-minute windows**, summing amounts by customer segment. The same configuration processes multiple records. Customer reference data is an immutable snapshot with an ID, while state tracks seen `eventId`s, group totals, counters, and the last processed position in the run.

Illustrative assumptions:

- `eventId` is unique within the source; replayed records with the same ID and normalized content are valid duplicates, while same ID with different content is quarantined.
- `amountVnd` is a non-negative integer VND amount, `eventTime` has a UTC offset, and `status` is `PAID` or `CANCELLED`. Only `PAID` contributes to totals.
- `segmentByCustomer` has at most one segment per `customerId`, frozen in the selected snapshot version. Missing customers are quarantined as errors.
- Windows are **fixed 5-minute** intervals aligned to the Unix epoch; reporting date uses `Asia/Ho_Chi_Minh`. Each eligible event belongs to exactly one window.
- Offsets increment in arrival order within **a simulated partition**. Code keeps state in RAM only; real checkpointing and recovery are not implemented.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class FlowConfigDataStateDemo {
    // 1. CONFIGURATION: fixed for a run, managed by version.
    record FlowConfig(String flowId, int version, ZoneId reportZone,
                      Duration windowSize, String includedStatus,
                      String customerSnapshotId) {
        FlowConfig {
            Objects.requireNonNull(flowId);
            Objects.requireNonNull(reportZone);
            Objects.requireNonNull(windowSize);
            Objects.requireNonNull(includedStatus);
            Objects.requireNonNull(customerSnapshotId);
            if (flowId.isBlank() || customerSnapshotId.isBlank()
                    || version <= 0 || windowSize.isNegative()
                    || windowSize.isZero() || windowSize.toMillis() == 0) {
                throw new IllegalArgumentException("INVALID_FLOW_CONFIG");
            }
            if (!includedStatus.equals("PAID")) {
                throw new IllegalArgumentException("Example only counts PAID");
            }
        }
    }

    // Reference data is join data, not runtime state of the summation.
    record CustomerSnapshot(String id, Map<String, String> segmentByCustomer) {
        CustomerSnapshot {
            Objects.requireNonNull(id);
            segmentByCustomer = Map.copyOf(segmentByCustomer);
        }
    }

    // 2. DATA: each delivery carries its own offset and event.
    record RawEvent(String eventId, String customerId, String amountVnd,
                    String status, String eventTime) {}
    record Envelope(long offset, RawEvent data) {}
    record OrderEvent(String id, String customerId, BigDecimal amountVnd,
                      String status, Instant eventTime) {}

    record GroupKey(LocalDate businessDay, Instant windowStart, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = businessDay.compareTo(other.businessDay);
            if (byDay != 0) return byDay;
            int byWindow = windowStart.compareTo(other.windowStart);
            return byWindow != 0 ? byWindow : segment.compareTo(other.segment);
        }
    }

    // 3. STATE: evolves per delivery; not yet durable state.
    static final class RuntimeState {
        final Map<String, OrderEvent> seenEvents = new HashMap<>();
        final Map<GroupKey, BigDecimal> runningTotals = new TreeMap<>();
        final List<String> rejected = new ArrayList<>();
        int received;
        int included;
        int excluded;
        int duplicates;
        long lastHandledOffset = -1;
    }

    static String required(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return text.trim();
    }

    static OrderEvent normalize(RawEvent raw) {
        String id = required(raw.eventId());
        String customerId = required(raw.customerId());
        String amount = required(raw.amountVnd());
        if (!amount.matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        String status = required(raw.status()).toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }
        Instant eventTime = OffsetDateTime.parse(
            required(raw.eventTime())).toInstant();
        return new OrderEvent(id, customerId, new BigDecimal(amount),
                              status, eventTime);
    }

    static Instant windowStart(Instant time, Duration windowSize) {
        long periodMillis = windowSize.toMillis();
        long startMillis = Math.floorDiv(time.toEpochMilli(), periodMillis)
                           * periodMillis;
        return Instant.ofEpochMilli(startMillis);
    }

    static void processOne(FlowConfig config, CustomerSnapshot customers,
                           RawEvent raw, RuntimeState state) {
        state.received++;
        OrderEvent event;
        try {
            event = normalize(raw);
        } catch (RuntimeException ex) {
            state.rejected.add(raw.eventId() + ": INVALID_INPUT");
            return;
        }

        OrderEvent prior = state.seenEvents.putIfAbsent(event.id(), event);
        if (prior != null) {
            if (prior.equals(event)) {
                state.duplicates++;
            } else {
                state.rejected.add(event.id() + ": CONFLICTING_EVENT_ID");
            }
            return;
        }
        if (!config.includedStatus().equals(event.status())) {
            state.excluded++;
            return;
        }
        String segment = customers.segmentByCustomer().get(event.customerId());
        if (segment == null) {
            state.rejected.add(event.id() + ": UNKNOWN_CUSTOMER");
            return;
        }

        GroupKey key = new GroupKey(
            event.eventTime().atZone(config.reportZone()).toLocalDate(),
            windowStart(event.eventTime(), config.windowSize()), segment);
        state.runningTotals.merge(key, event.amountVnd(), BigDecimal::add);
        state.included++;
    }

    public static void main(String[] args) {
        FlowConfig config = new FlowConfig(
            "paid-revenue", 3, ZoneId.of("Asia/Ho_Chi_Minh"),
            Duration.ofMinutes(5), "PAID", "customers-v7");
        CustomerSnapshot customers = new CustomerSnapshot("customers-v7",
            Map.of("C1", "VIP", "C2", "NEW"));
        if (!config.customerSnapshotId().equals(customers.id())) {
            throw new IllegalStateException("Mismatched reference snapshot version");
        }

        // List merely simulates continuous event deliveries.
        List<Envelope> deliveries = List.of(
            new Envelope(100, new RawEvent("E1", "C1", "100000", "PAID",
                "2026-11-28T10:01:00+07:00")),
            new Envelope(101, new RawEvent("E2", "C2", "60000", "paid",
                "2026-11-28T10:02:00+07:00")),
            new Envelope(102, new RawEvent("E3", "C1", "20000", "CANCELLED",
                "2026-11-28T10:03:00+07:00")),
            new Envelope(103, new RawEvent("E4", "C1", "40000", "PAID",
                "2026-11-28T10:07:00+07:00")),
            new Envelope(104, new RawEvent("E2", "C2", "60000", "paid",
                "2026-11-28T10:02:00+07:00")), // replay
            new Envelope(105, new RawEvent("E5", "C9", "12000", "PAID",
                "2026-11-28T10:04:00+07:00")), // missing reference
            new Envelope(106, new RawEvent("E6", "C1", "-100", "PAID",
                "2026-11-28T10:08:00+07:00")), // invalid amount
            new Envelope(107, new RawEvent("E4", "C1", "43000", "PAID",
                "2026-11-28T10:07:00+07:00"))  // duplicate ID, different payload
        );

        RuntimeState state = new RuntimeState();
        for (Envelope delivery : deliveries) {
            processOne(config, customers, delivery.data(), state);
            // In-memory processing progress, NOT yet a committed offset.
            state.lastHandledOffset = delivery.offset();
        }

        DateTimeFormatter localTime = DateTimeFormatter.ofPattern("HH:mm")
            .withZone(config.reportZone());
        state.runningTotals.forEach((key, sum) ->
            System.out.printf("%s | %s | %s | %s VND%n",
                key.businessDay(), localTime.format(key.windowStart()),
                key.segment(), sum.toPlainString()));

        BigDecimal total = state.runningTotals.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        int rejected = state.rejected.size();
        if (state.received != state.included + state.excluded
                + state.duplicates + rejected) {
            throw new IllegalStateException("Delivery reconciliation failed");
        }
        System.out.printf("flowVersion=%d snapshot=%s%n",
            config.version(), config.customerSnapshotId());
        System.out.printf("received=%d included=%d excluded=%d "
                + "duplicates=%d rejected=%d lastOffset=%d total=%s%n",
            state.received, state.included, state.excluded, state.duplicates,
            rejected, state.lastHandledOffset, total.toPlainString());
    }
}
```

Expected output:

```text
2026-11-28 | 10:00 | NEW | 60000 VND
2026-11-28 | 10:00 | VIP | 100000 VND
2026-11-28 | 10:05 | VIP | 40000 VND
flowVersion=3 snapshot=customers-v7
received=8 included=3 excluded=1 duplicates=1 rejected=3 lastOffset=107 total=200000
```

The program exhibits three clean boundaries:

- **`FlowConfig`** describes calculation rules: version, timezone, window, included status, and reference snapshot. This object **does not change per event**.
- **`Envelope`/`RawEvent`/`OrderEvent`** are input and intermediate data. Record `E4` carries amount 40,000 and occurrence time 10:07, not a configuration value.
- **`RuntimeState`** holds `seenEvents`, `runningTotals`, counters, and `lastHandledOffset`. After receiving a record, these values **are updated**, and will be lost on shutdown without a persistence mechanism.

Illustrative reconciliation: **8 deliveries = 3 included + 1 excluded by business rule + 1 replay + 3 rejected**; sum across three groups = **200,000 VND**. `lastHandledOffset=107` is merely an in-memory trace after `processOne` returns normally, **not a durable checkpoint or committed offset**. Real systems must persist progress alongside state and coordinate output writes; an uncaught exception can occur after part of state has mutated.

**Limitations of the example:** processes only a bounded list simulating a continuous stream; has no broker consumer, watermark, state backend, late events, backpressure, or real transactions. `RuntimeState` and `HashMap` are not thread-safe; distributed execution requires routing matching keys to the right owner and consistent snapshots. The code demonstrates cumulative summation of `PAID` events; if orders have revisions changing amounts or refunds, rules for retracting old contributions and recomputing are required.

## 7. Scaling to Batch, Streaming, and Distributed Processing

Configuration, data, and state exist in all three models, yet exhibit **different operational characteristics**:

| Model | Configuration | Runtime Data | Runtime State |
| --- | --- | --- | --- |
| **Bounded batch** | Source snapshot, schema, transformations, grouping rules, sink, and job version | Files/rows belonging to a fixed input scope | Counters and running totals, dedup key set, completed partitions; can be discarded after job if output commits safely |
| **Continuous streaming** | Event-time policy, window, watermark, late events, state TTL, checkpoint, retry | Events arriving over time, including replays and out-of-order | Window totals, seen event IDs, join buffers, watermarks, timers, offsets; requires size bounds and recovery |
| **Distributed processing** | Partition key, parallelism, shuffle strategy, checkpoint and sink write strategy | Data partitions arriving across multiple workers | State sharded by key/partition; progress and snapshots must coordinate during rebalance or worker loss |

### 7.1. Batch: Same Flow, Multiple Runs

A nightly revenue job can keep **the same processing configuration**, while each run reads a **different input snapshot**. Datasets for Nov 28 and Nov 29 are two inputs, not two flow definitions. For recomputation, record `flowVersion`, `inputSnapshotId`, `referenceSnapshotId`, run timestamp, and input checksum/offsets. Collections/Stream API in a single JVM suffices when data fits in RAM; larger data can be chunked or distributed without changing the output contract.

### 7.2. Streaming: Fixed Configuration, Continuously Evolving State

In streaming, the same configuration can run for months. `windowSize=5 minutes` stays constant, yet state **opens and closes thousands of windows**, each with its keys, running totals, and retention period. If an event with `eventTime=10:03` arrives after the pipeline has seen a `10:08` event, handling depends on the watermark and **late-event policy**; never assume every later-arriving event belongs to a newer window.

Deduplication and join state also require TTL/cleanup rules. If a source can replay events for 7 days while dedup state only retains 10 minutes, an old event can be double-counted. Under overload, `maxInFlight` is a **configured threshold**, whereas queue depth, latency, and lag are **fluctuating runtime observations** to monitor so backpressure behaves properly.

### 7.3. Distributed: One Definition, Multiple Partitioned State Instances

The same `FlowConfig` can be deployed across multiple workers. Workers must not independently alter filtering rules or customer snapshots. State, however, is partitioned: worker A may hold totals for `VIP` while worker B holds totals for `NEW`. When worker or partition counts change, the system must migrate/restore corresponding state and avoid duplicate writes.

`map`/`filter` operations usually run independently; `join` and `groupBy` require **routing related records to the same key** or performing local aggregation followed by global merging. Java's `parallelStream()` parallelizes within one JVM and does not provide distributed checkpoints, state migration, or cross-source-to-sink transactional guarantees.

## 8. Changing Configuration While a Pipeline Is Running

This is the easiest situation to corrupt data: **not every configuration change can be applied directly on top of old state**.

| Change | Impact on Data/State | Handling to Consider |
| --- | --- | --- |
| Increase `maxInFlight` from 1000 to 1500 | Mainly affects resources, latency, and load | Verify capacity; apply via engine config mechanism |
| Change `windowSize` from 5 to 10 minutes | **Group keys and aggregate state contents change** | Create new `flowVersion`, migrate state with verification or rerun from source data |
| Change timezone from UTC to `Asia/Ho_Chi_Minh` | Reporting dates/groups can shift | Recompute affected periods; update metric definitions |
| Change counted statuses from `PAID` to also include `REFUNDED` | Revenue semantics and add/subtract rules change | Redefine business contract, metric version, reconcile historical data |
| Change customer segment snapshot | Join results for past records may differ | Pin snapshot per run or use temporal join; decide if backfill is needed |
| Change deduplication key | Old `seenIds` state is no longer compatible | Controlled migration or launch new version with a replay plan |
| Increase worker count | Per-key state may need redistribution | Use engine rebalance/checkpoint mechanisms, protect sink write effects |

### 8.1. Rules for Safe Configuration Changes

1. **Attach versions:** persist `flowId`, `flowVersion`, schema version, metric version, and reference data version in outputs or operational metadata.
2. **Classify changes:** pure resource tuning, state-compatible changes, or output-meaning changes. Each category requires a different rollout approach.
3. **Check compatibility:** can old key/window state still be read and retain the right meaning under the new config? If not, plan migration or backfill.
4. **Have a recovery point:** cut over only after pinning sources, state, and sinks per engine mechanics; avoid two versions writing the same output key without reconciliation rules.
5. **Reconcile before and after:** for the same input set, explicitly document which rules should preserve outputs and which intentionally change them.

A configuration value read from a config service can be **modified at runtime**, yet that modification remains a **controlled configuration governance event**, not "business state". If an engine supports *hot reload*, specify its exact impact on in-flight records and state built under the prior version.

## 9. Responsibility Boundaries in Java Code Design

Code can be structured along these lines:

```text
FlowDefinition / FlowConfig (immutable, versioned)
    ├── source/sink, schema, and step ordering
    ├── rules: normalize, filter, join, group, aggregate
    └── timing/limits: zone, window, retry, backpressure

RawEvent -> ParsedEvent -> EnrichedEvent -> Result (data)

RuntimeState (mutable, checkpointable)
    ├── dedup IDs, window totals, join buffers
    └── timers, watermark, progress/offset

ExecutionContext (wires runtime components)
    ├── selected FlowConfig version
    ├── corresponding snapshot/reference data
    ├── state backend and checkpoint coordination
    └── metrics/logs and source/sink connections
```

`ExecutionContext` is a **dependency-bundling object** for a run; it may hold references to config, state, and connections without implying every field inside belongs to the same category. You do not need a literal class named `ExecutionContext` in every project: what matters is separating responsibilities and preventing accidental mutation.

Useful implementation guidelines:

- Avoid making `windowSize`, `reportZone`, or `includedStatus` mutable global variables that can change while records are in flight; prefer immutable versioned configs.
- Avoid writing `map()` lambdas that mutate global state, call non-idempotent APIs, and produce output data without a clear contract. Pure data transformations are far easier to test.
- Do not use a `static HashMap` as run state when multiple flows or tenants can run in the same JVM; state needs explicit ownership scope and lifecycle.
- Do not copy large lookup tables into YAML as configuration. Separate the **reference address/version** from the **data contents** and define snapshot sync policies.
- Do not treat an in-memory `lastProcessedOffset` as a safe offset; distinguish **provisionally processed**, **checkpointed**, **source-committed**, and **sink-written**.

## 10. Verifying Configuration, Data, and State

Each category has distinct correctness criteria:

| Verification Scope | Verification Examples |
| --- | --- |
| **Configuration** | `windowSize > 0`, valid zone, steps properly ordered, sources and sinks exist, group keys match schema, reference snapshot ready, non-empty version |
| **Data** | Schema matches version, `amountVnd` parseable and non-negative, `eventTime` includes offset, `eventId` unique in scope, join finds reference or logs error reason |
| **State** | Duplicate events not re-added, group totals accurate, watermark advances per policy, TTL enforced, checkpoint recovery preserves final effects |
| **Cross-category links** | Outputs identify which flow version/snapshot was used, which offset range contributed, and replays reproduce results under the same contract |

### 10.1. Count and Amount Invariants

Under the Java example's contract and **the same set of deliveries**, one reconciliation check is:

```text
received = included + excludedByRule + duplicateDelivery + rejected
sum(windowTotals) = sum(amountVnd of included events)
```

The first equation holds only when groups are **mutually exclusive and cover every delivery**. If there is a `pending` branch waiting for a join, add a pending group or specify when a record is considered finalized. In streaming, counts must share the exact same offset/checkpoint boundary before comparison; comparing two snapshots taken at different times produces false discrepancies.

The Java example yields `received=8`, `included=3`, `excluded=1`, `duplicates=1`, `rejected=3`; `8 = 3 + 1 + 1 + 3`. The total `60000 + 100000 + 40000 = 200000 VND` matches the sum across the three group keys. When totals use `BigDecimal`, if valid scale differences can occur, compare numeric values via `compareTo(...) == 0` rather than relying on `equals()`.

### 10.2. Test Scenarios to Include

| Scenario | What Does It Catch? |
| --- | --- |
| Rerun with same data and **same config version** | Business results are reproducible under equivalent inputs/snapshots |
| Change `windowSize=5 minutes` to `10 minutes` | Group keys and group counts can change; legacy state must be handled compatibly |
| Event right on boundary `10:05` | With `[10:00,10:05)` and `[10:05,10:10)`, lands in the latter window |
| Event at 10:03 arriving after event at 10:08 | Uses event time, handles late events per policy |
| Same `eventId`, different payload | Quarantines conflict rather than silently treating as normal replay |
| One `customerId` has two snapshot rows | Alerts on wrong join cardinality, avoiding doubled revenue |
| Worker fails after sink write but before offset commit | Recovery neither loses data nor double-counts outside contract |
| Full buffer / rising lag | Backpressure respects limits, state does not grow unboundedly |
| Customer snapshot changes mid-batch | Detects inconsistency and pins version per commitment |
| Scale from 2 to 4 workers | Partitioned state migrates/restores to right keys without duplicating outputs |

## 11. Practice Scenarios

**Scenario A — Reading System Status.** An operations dashboard displays:

```text
flowVersion       = 8
windowSize        = PT5M
allowedLateness   = PT10M
currentWatermark  = 2026-11-28T03:17:00Z
activeWindowCount = 43
queueDepth        = 850
maxInFlight       = 1000
lastCheckpoint    = cp-317
```

Classify each line as configuration, recoverable state, or runtime observation. Explain why changing `windowSize` differs from `queueDepth` increasing, and whether `lastCheckpoint` is checkpoint configuration.

**Scenario B — Reference Data.** A flow records `segmentSnapshot=customers-v7`. Inside that snapshot, `C1 → VIP`; later, the operational table changes `C1 → NEW`. If the running pipeline uses `customers-v7` to recompute history, should it automatically switch to the new data? If business rules change to use the current segment, how must the contract and output version change?

**Scenario C — Worker Restart.** A worker processed `E1` and `E2`, holding `seenIds={E1,E2}` and total 300,000 VND in RAM. The latest state snapshot only has `E1`. After a failure, the source replays `E2`. Identify which data is replayed, which state must be restored, and what condition prevents double-counting or losing the 200,000 VND already written to the sink.

**Scenario D — Separating Code.** A single Java class has mutable fields `windowSize`, `currentTotal`, `lastOffset`, `customerMap`, `currentEvent`, and `retryCount`. Propose how to split them into configuration, data, reference data, business state, progress state, and operational metrics. Which fields need versioning? Which are checkpointed? Which require special handling when configuration changes?

**Self-check hints:** In A, `flowVersion`, `windowSize`, `allowedLateness`, and `maxInFlight` belong to configuration; `currentWatermark` and `lastCheckpoint` belong to progress/state, while `activeWindowCount`/`queueDepth` are runtime observations. B must specify snapshot version and join policy. C must coordinate checkpoints, replays, deduplication, and idempotent sinks. D must avoid letting configuration mutate per record or sharing one global state variable across all flows.

### Key Takeaways

**Flow configuration** describes *steps, rules, timing, and limits*; it should be validated and versioned. **Runtime data** consists of *records passing through steps*, including raw data, intermediate data, reference data, and emitted results. **Runtime state** is the *processing job's logical memory*, such as deduplication sets, window totals, join buffers, watermarks, and progress; it requires lifecycle management and safe recovery.

Distinguishing these three categories helps design both simple Java pipelines and batch, streaming, or distributed systems accurately. One configuration can process diverse datasets while state evolves with data; any configuration change altering group keys, metric definitions, or state meaning must be controlled and reconciled before rollout.
