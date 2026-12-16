# Distinguishing Incremental Computation from General Streaming Processing

In **dataflow programming**, data can be processed in bounded batches or arrive continuously as streams. Results can be recomputed from all input data, or updated from existing results by applying changes. These choices relate to each other yet describe two distinct dimensions of a system.

**Streaming processing** describes how data enters and is processed over time: events arrive continuously, potentially without a known end, and the pipeline reacts as new data appears. **Incremental computation** describes how results are maintained: when inputs change, the system reuses prior state/results and computes only affected parts instead of recomputing everything.

A streaming pipeline might merely apply stateless map/filter operations per event without maintaining aggregated results. Conversely, an hourly batch report might read a change log and update results from deltas without rescanning the entire table. Thus, streaming and incremental computation frequently pair together, yet are not synonymous.

The term incremental is occasionally used broadly to describe any element-by-element processing upon arrival. In this lesson, **incremental computation** is used in a narrower sense: maintaining an existing derived result or state and updating it from source deltas. This distinction cleanly separates it from stateless streaming that merely transforms and forwards individual events.

## 1. Two Distinct Questions

When designing a pipeline, separate two questions:

1. **How is data supplied?** Is a bounded dataset read in batches, or do events arrive continuously as a stream?
2. **How are results computed?** Does each run recompute from scratch, or retain prior results and update from changes?

These two questions form two independent axes:

| | Full recomputation | Incremental computation |
| --- | --- | --- |
| Batch | Read all data and recompute the report | Read change sets, update materialized results from deltas |
| Streaming | Process each event via map/filter or computations holding no derived results | Maintain state and update aggregates/views as events or deltas arrive |

This is the most important distinction in the lesson. A system can fall into any quadrant depending on its goals and implementation.

## 2. What Is Streaming Processing?

Streaming processes data as it arrives, typically over an unbounded sequence of events. Sources can be message brokers, CDC logs, telemetry, clickstreams, file tails, or event buses.

```mermaid
flowchart LR
    S["Event source"] --> B["Broker / stream"]
    B --> O["Operator"]
    O --> D["Downstream / sink"]
    O -. "request / backpressure" .-> B
```

Common characteristics:

- Data is ingested continuously or in small chunks.
- Pipelines process events upon arrival rather than waiting for a complete dataset.
- Enables low latency and frequent result updates.
- Sources may never terminate; pipelines must manage lifecycle, checkpoints, and cancellation.
- Events can arrive late, duplicated, or out of order.
- Queues, concurrency, and backpressure directly affect operations.

### 2.1. Streaming Does Not Require Retaining State

Example stateless pipeline:

```text
Event -> validate -> map fields -> filter invalid -> emit
```

Each event is processed independently. The operator does not need prior event counts, total revenue, or per-customer counts. This is still streaming because data is processed continuously.

Examples:

- Standardizing field names in each message.
- Filtering out invalid events.
- Converting JSON format to Avro.
- Attaching ingestion metadata to each event.
- Forwarding events to another topic.

These transformations are highly useful without maintaining cumulative derived results.

### 2.2. Streaming Can Retain State

A stream processor can also maintain state:

```text
Incoming order event
    -> identify customer
    -> update customer order count
    -> emit current count
```

Here each event modifies an existing aggregate. The operator avoids rescanning all of a customer's orders on every event; it updates state using the new change. This is both streaming processing and incremental computation.

## 3. What Is Incremental Computation?

Incremental computation maintains a previously computed result. When source data changes, the system determines the change and updates affected results.

Let:

- \(D\): current data.
- \(F\): computation producing the result.
- \(V=F(D)\): maintained result.
- \(\Delta D\): change in data.
- \(\Delta V\): change to apply to the result.

Instead of recomputing:

\[
V'=F(D+\Delta D)
\]

the system updates via:

\[
V'=V+\Delta V
\]

Where \(\Delta V\) is derived from \(\Delta D\), current results, and potentially auxiliary state. Plus here represents an update operation suited to the data structure; for deletions or corrections, deltas can carry negative values or removal operations.

### 3.1. Total Revenue Example

Suppose a store's current revenue is 1,000,000 VND. A new order arrives worth 200,000 VND:

**Full recomputation**

1. Read all relevant orders.
2. Sum values across all orders.
3. Write the new total of 1,200,000 VND.

**Incremental computation**

1. Read the new order event.
2. Fetch current total 1,000,000 VND.
3. Add delta 200,000 VND.
4. Write the new total of 1,200,000 VND.

If millions of orders exist per day yet only a few change per cycle, the incremental approach dramatically cuts data read volume.

### 3.2. Not Every Computation Has a Simple Delta

| Computation | Typical incremental state | When changes occur |
| --- | --- | --- |
| Count | Counter | Increment/decrement by 1 |
| Sum | Running sum | Add/subtract changed value |
| Average | Sum and count | Update both sum and element count |
| Min/Max | Extremum and possibly auxiliary structure | Adding values is easy; deleting current extremum requires finding next value |
| Distinct count | Set or sketch | Adding is easier than deleting; must know if value still appears elsewhere |
| Top-K | Heap/index or ranking structure | Must update ranks and replacement candidates |
| Join | Indexes/state for both sides | Changes on one side can add/remove many joined pairs |

Incremental computation is not merely adding incoming events. When updates, deletes, corrections, or retractions occur, the system must remove old contributions and add new ones. When a computation lacks efficient deltas, partial or full recomputation may be the better choice.

## 4. Four Combinations of Batch/Stream and Recompute/Incremental

### 4.1. Batch + Full Recomputation

A revenue report running at midnight:

```mermaid
flowchart LR
    D["All order rows"] --> Q["Aggregate from scratch"]
    Q --> V["Daily sales report"]
    V --> DB["Replace report table"]
```

The system re-reads all required data and builds fresh results. This is easy to understand, easy to verify, and fits when data is modest or reports do not require continuous updates.

### 4.2. Batch + Incremental Computation

A job running every 5 minutes reads a change log from a checkpointed position:

```mermaid
flowchart LR
    C["CDC / changed rows"] --> I["Compute deltas"]
    V["Existing materialized view"] --> I
    I --> U["Apply updates"]
    U --> N["New materialized view"]
```

The job still runs in batches, yet processes only new changes each time. This is incremental batch processing; no continuously running unbounded stream is required.

### 4.3. Streaming + Stateless Processing

A consumer receives messages continuously and converts schemas:

```text
Message -> parse -> validate -> map -> publish
```

The consumer processes continuously without retaining prior aggregated results. This is streaming, yet not a typical example of incrementally maintaining a view.

### 4.4. Streaming + Incremental Computation

A consumer receives order events and updates totals per store:

```mermaid
flowchart LR
    E["Order event"] --> K["Extract storeId"]
    K --> S["Read aggregate state"]
    S --> U["Apply delta"]
    U --> V["Updated store total"]
    V --> O["Emit / persist"]
```

This is a common combination in dataflow systems: events arrive continuously and each event updates maintained state.

## 5. Distinguishing Through Concrete Examples

Suppose we need order counts and total order values per store.

| Scenario | Streaming? | Incremental? | Reason |
| --- | --- | --- | --- |
| Nightly job reads entire Orders table and recomputes | Not necessarily | No | Batch full recomputation |
| Job every 5 minutes reads CDC from last offset and updates summary table | Not necessarily | Yes | Batch incremental |
| Consumer reads events, renames fields, and forwards | Yes | Not in the sense of maintaining aggregates | Stateless stream |
| Consumer reads events and updates count/sum per store | Yes | Yes | Stateful incremental stream |
| API receives requests and updates cached totals via deltas | Not necessarily | Yes | Request-driven incremental update |
| Streaming job rescans the whole table on every event to compute sum | Yes | Not efficiently | Streaming input but full recomputation |

Real systems often combine several patterns: streaming for fast view updates, periodic batch reconciliation for corrections, and state checkpointing for recovery.

## 6. Deltas: Changes Propagating Through the Graph

In a dataflow graph, a node receives data from upstream and produces results for downstream. With full recomputation, a node may receive full current inputs. With incremental computation, a node receives deltas and updates its current output.

```mermaid
flowchart TD
    A["Source data"] --> B["Transform A"]
    B --> C["Aggregate B"]
    C --> D["Materialized result"]
    A -. "delta input" .-> A2["Incremental path"]
    A2 --> B2["Update affected state"]
    B2 --> C2["Compute output delta"]
    C2 --> D2["Apply delta to result"]
```

For example, input data changes from:

```text
Orders before:
O1 = 100
O2 = 200
Total = 300
```

Then O2 is updated from 200 to 250:

```text
Delta:
remove old contribution: -200
add new contribution:    +250
net delta:                +50

Updated total = 300 + 50 = 350
```

If the system receives only "O2 changed to 250" without knowing the prior contribution was 200, it must read O2's current state or require the event to carry both old and new values. Otherwise, the old contribution cannot be subtracted accurately.

### 6.1. Insert, Update, and Delete

A change stream typically needs to represent:

| Change | Logical delta |
| --- | --- |
| Insert new row | Add new contribution |
| Update row | Remove old contribution, add new contribution |
| Delete row | Remove old contribution |
| Correction/retraction | Withdraw prior result and apply corrected result |

For sum aggregates, updating from 200 to 250 can be represented as \(-200,+250\). For counts, updating a row may yield a count delta of 0 if the row stays in the same group; however, if the row moves from `store A` to `store B`, A's count drops by 1 and B's count rises by 1.

### 6.2. Multiset/Bag Semantics

In many data systems, two identical rows can still represent two distinct occurrences. Data then follows multiset (bag) semantics rather than pure set semantics. A retraction must withdraw exactly one occurrence or the exact multiplicity rather than deleting all rows sharing that value.

This is why deltas in data systems may require positive/negative weights or record IDs/versions instead of transmitting only new values.

## 7. Incremental Computation Can Run in Batch Mode

You do not need an unbounded stream to use incremental computation. Many batch systems persist change-log checkpoints/offsets:

1. The first run reads all data and builds the materialized view.
2. Save the processed change-log position.
3. Subsequent runs read only changes after that position.
4. Compute deltas and update the view.
5. Commit results together with the processed position consistently.

For example:

```text
01:00  Full snapshot -> sales_by_store
01:05  CDC batch 1    -> apply deltas
01:10  CDC batch 2    -> apply deltas
01:15  CDC batch 3    -> apply deltas
```

Incremental batch processing works well when:

- Millisecond latency is unnecessary.
- Changes can be grouped into micro-batches.
- Sources expose CDC, change tables, sequences, or resumable offsets from prior runs.
- Avoiding full table scans is desired.
- Maintenance windows or periodic schedules exist.

Crucially, never drop changes between runs. Offsets, checkpoints, and output commits must coordinate so data is never marked processed before results are durably saved.

## 8. Streaming Does Not Automatically Include Incremental State

A stream consumer can process individual events without reusing prior results:

```java
event -> validate(event)
      -> mapToOutput(event)
      -> publish(output)
```

Each event transforms independently. No aggregate state is maintained.

Another example: a consumer receives a "refresh report" event and queries an entire database table to recompute the report. The input is a streaming command, yet the underlying computation remains full recomputation.

Therefore, never assume that because an application uses Kafka, Reactive Streams, Flow, or a message broker, its computations are incremental. Transport/orchestration frameworks do not dictate the result-updating algorithm.

## 9. When Is Incremental Computation Worth Using?

Incremental computation pays off when update overhead is substantially smaller than full recomputation:

- Datasets are large while each update modifies little data.
- Results are read frequently and must stay near real-time.
- Computations can be updated via deltas.
- Affected dependencies can be identified accurately.
- Reliable state storage and recovery mechanisms exist.

Full recomputation remains suitable when:

- Datasets are small or computations are cheap.
- Most data changes in each run.
- Delta logic is overly complex or hard to verify.
- Periodic reconciliation against authoritative sources is needed.
- Incrementally maintained state fell out of sync and needs a rebuild.

### 9.1. Cost Comparison

Let:

- \(N\): total input records.
- \(k\): changed records per cycle.
- \(C_f(N)\): cost of full recomputation.
- \(C_\Delta(k,S)\): cost of applying deltas for k changes against current state S.

Full recomputation costs approximately:

\[
C_{\text{full}}=C_f(N)
\]

Incremental maintenance costs approximately:

\[
C_{\text{inc}}=C_\Delta(k,S)+C_{\text{state}}+C_{\text{coordination}}
\]

When \(k\ll N\) and deltas are cheap, incremental computation saves significantly. However, if each change affects most outputs or state is huge, delta and coordination costs may not beat recomputing.

For example, renaming a product might touch a few cache entries; changing a tax rule might affect every historical order. In that case, a controlled rebuild can be simpler and safer than emitting billions of tiny deltas.

## 10. Correctness Requirements for Incremental Processing

When reusing state, the system must keep state synchronized with source data. Key concerns:

### 10.1. Idempotency and Duplicate Events

An event can be redelivered after retries or recovery. Adding to a sum twice corrupts aggregates. Event IDs, versions, deduplication, or appropriate exactly-once protocols are needed.

Exactly-once delivery at a broker does not guarantee external side effects happen once. Outputs and offsets/checkpoints must commit consistently; sinks need idempotency or proper transactions.

### 10.2. Ordering and Out-of-Order Updates

If update version 3 arrives before version 2, the older version must not overwrite newer state. Monotonic sequences/versions per entity or business key prevent regressions.

### 10.3. Deletes and Retractions

Incremental aggregates must know prior contributions to subtract them. For min/max, distinct counts, or joins, deletions may require auxiliary state larger than simple sum/count.

### 10.4. State Checkpoints and Recovery

State must be checkpointed together with the processed source position. Restoring state without matching offsets can drop or double-apply deltas.

### 10.5. Schema and Logic Changes

When aggregate formulas or input schemas change, old state may become incompatible. Versioned state, migrations, or rebuilds from authoritative sources are needed.

## 11. Java Example: Updating Aggregates from Order Changes

The Java 17 example below maintains order count and total value per customer. Each event carries an order ID and version:

- Insert: add the order's contribution.
- Update: subtract the old contribution then add the new contribution.
- Delete: subtract the old contribution.
- Events with versions no newer than the already-applied version are ignored, preventing stale replays and same-version duplicates.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

public class IncrementalSalesViewDemo {
    record OrderChange(
            String orderId,
            long version,
            String customerId,
            long amountCents,
            boolean deleted
    ) {}

    record OrderSnapshot(String customerId, long amountCents) {}

    record CustomerSummary(
            long orderCount,
            long totalCents,
            double averageCents
    ) {}

    static final class Totals {
        long count;
        long sumCents;
    }

    static final class SalesView {
        private final Map<String, OrderSnapshot> activeOrders =
                new HashMap<>();
        private final Map<String, Long> latestVersion =
                new HashMap<>();
        private final Map<String, Totals> totals =
                new HashMap<>();

        boolean apply(OrderChange change) {
            if (change.orderId() == null
                    || change.orderId().isBlank()) {
                throw new IllegalArgumentException("orderId is required");
            }
            if (change.version() <= 0) {
                throw new IllegalArgumentException("version must be positive");
            }
            if (!change.deleted()
                    && (change.customerId() == null
                    || change.customerId().isBlank()
                    || change.amountCents() < 0)) {
                throw new IllegalArgumentException("invalid order data");
            }

            long previousVersion =
                    latestVersion.getOrDefault(change.orderId(), 0L);
            if (change.version() <= previousVersion) {
                return false; // Duplicate or stale event.
            }

            OrderSnapshot oldOrder = activeOrders.remove(change.orderId());
            if (oldOrder != null) {
                adjust(oldOrder.customerId(), -1, -oldOrder.amountCents());
            }

            if (!change.deleted()) {
                OrderSnapshot newOrder = new OrderSnapshot(
                        change.customerId(), change.amountCents());
                activeOrders.put(change.orderId(), newOrder);
                adjust(newOrder.customerId(), 1, newOrder.amountCents());
            }

            // Retain version even on delete to block stale events from resurrecting orders.
            latestVersion.put(change.orderId(), change.version());
            return true;
        }

        private void adjust(
                String customerId, long countDelta, long amountDelta) {
            Totals value = totals.computeIfAbsent(
                    customerId, ignored -> new Totals());
            value.count += countDelta;
            value.sumCents += amountDelta;

            if (value.count == 0) {
                totals.remove(customerId);
            }
        }

        Map<String, CustomerSummary> snapshot() {
            Map<String, CustomerSummary> result = new TreeMap<>();
            totals.forEach((customerId, value) -> {
                double average = value.count == 0
                        ? 0.0
                        : (double) value.sumCents / value.count;
                result.put(customerId, new CustomerSummary(
                        value.count, value.sumCents, average));
            });
            return result;
        }
    }

    public static void main(String[] args) {
        SalesView view = new SalesView();

        view.apply(new OrderChange("O-1", 1, "alice", 10_000, false));
        view.apply(new OrderChange("O-2", 1, "alice", 5_000, false));
        view.apply(new OrderChange("O-3", 1, "bob", 7_000, false));

        // Update O-1: remove old 10,000 contribution, add new 12,000.
        view.apply(new OrderChange("O-1", 2, "alice", 12_000, false));

        // Delete O-2: subtract alice's old 5,000 contribution.
        view.apply(new OrderChange("O-2", 2, null, 0, true));

        // Duplicate version 2: must not add O-1 a second time.
        boolean duplicateApplied =
                view.apply(new OrderChange("O-1", 2, "alice", 12_000, false));

        System.out.println("duplicateApplied=" + duplicateApplied);
        view.snapshot().forEach((customer, summary) ->
                System.out.printf(
                        "%s count=%d totalCents=%d averageCents=%.1f%n",
                        customer,
                        summary.orderCount(),
                        summary.totalCents(),
                        summary.averageCents()));
    }
}
```

Save as `IncrementalSalesViewDemo.java`, compile, and run on JDK 17+:

```text
javac IncrementalSalesViewDemo.java
java IncrementalSalesViewDemo
```

Output:

```text
duplicateApplied=false
alice count=1 totalCents=12000 averageCents=12000.0
bob count=1 totalCents=7000 averageCents=7000.0
```

### Example Analysis

- Aggregate state keeps only count and sum per customer; it does not rescan all orders after every event.
- `activeOrders` stores each order's current contribution so updates/deletes subtract accurately.
- `latestVersion` blocks duplicates and stale events; deleted versions remain as tombstones so stale events cannot resurrect orders.
- Every update replaces the old contribution with the new one; deletes remove only the old contribution.
- Monetary values are stored in integer cents to avoid floating-point drift during summation.

This is a single-JVM sequential example. Production requires durable storage of state and source offsets/checkpoints, concurrency handling per order ID, bounded tombstone lifecycles, and coordinating output commits with offsets. If updates and deletes arrive across multiple partitions, enforce versioning/ordering per order ID.

## 12. Same Data Change, Two Ways to Update Results

Suppose a materialized view currently holds total revenue by store:

```text
store-A = 1.000.000
store-B =   500.000
```

An order worth 100,000 moves from `store-A` to `store-B`.

**Full recomputation**

- Re-read all current orders.
- Group by store.
- Recompute totals for all stores.

**Incremental computation**

- Subtract 100,000 from `store-A`.
- Add 100,000 to `store-B`.
- Leave other stores untouched.

Result:

```text
store-A = 900.000
store-B = 600.000
```

Adding 100,000 to `store-B` without subtracting from `store-A` corrupts the view. When a row changes its key/group, deltas must update both old and new groups.

## 13. Incremental Computation Across Common Operations

### 13.1. Filter

For fixed conditions, inserting a matching row adds it to output; deleting a matching row removes it from output. If a predicate field flips from non-matching to matching, emit an insert; in the reverse direction, emit a retraction.

### 13.2. Map/Projection

If a source field changes, only the corresponding output needs updating. If the map is pure and rows have stable identity, only that row's projection needs recomputing.

### 13.3. Group-By Aggregate

Sum/count/average generally support deltas well. For average, retain sum and count; keeping only current average is insufficient for accurate updates on inserts/deletes.

### 13.4. Join

When a row on side A changes, matching rows on side B must be found to insert or retract joined pairs. Therefore, systems usually maintain indexes/state for both sides. A single change can emit many output deltas if many matches exist.

### 13.5. Sort, Top-K, and Distinct

Operations depending on rank or uniqueness usually require auxiliary structures. Removing the top-K leader may require finding the next candidate; removing a distinct value lowers the distinct count only if no other record holds that value.

Not every operator has cheap deltas. When state and maintenance overhead grow too high, full or per-partition recomputation may be reasonable.

## 14. Streaming, Windows, and Incremental Aggregates

Streaming window aggregation is commonly an example of incremental computation:

1. Each arriving event maps to windows.
2. The operator locates window/key state.
3. The aggregate updates with the new event.
4. Triggers/watermarks decide when to emit results.
5. State is retained if late events are allowed, then cleaned up per lifecycle.

However, not every window operator updates via simple addition. Late events, corrections, deletes, session merges, or joins can alter state and previously emitted results.

When a framework emits early results repeatedly, sinks must understand these are updates to the same window rather than independent results to sum. Upsert keys combining group key and window bounds, or changelogs typed INSERT/UPDATE/DELETE, may be needed.

## 15. When to Use Streaming vs. Incremental?

Both approaches serve different goals:

| Need | Approach |
| --- | --- |
| React immediately as events arrive | Streaming |
| Cut recomputation time of large views when few rows change | Incremental computation |
| Process continuous events and update aggregates | Streaming + incremental |
| Run periodic reports from change logs | Batch + incremental |
| Transform each message independently | Stateless streaming |
| Frequently changing logic, hard-to-verify deltas | Consider recomputation |
| Full rebuild or reconciliation needed | Batch full recomputation |

Do not choose streaming merely for speed if downstream cannot keep up or business logic does not require continuous results. Do not choose incremental merely to avoid full scans if maintaining state, handling deletes, and recovering cost more than the gains.

## 16. Trade-Offs of Incremental Computation

### Benefits

- Reuses existing results.
- Reduces data read volume and redundant calculations.
- Updates results fast when deltas are small.
- Can lower I/O, CPU, and view latency.
- Enables maintaining materialized views or derived state near real-time.

### Costs and Risks

- Must maintain state and dependency metadata.
- Must handle duplicates, out-of-order arrivals, updates, deletes, and retractions.
- State can grow with key cardinality or retention duration.
- Checkpointing, migrations, and recovery are more complex.
- Bugs in delta logic can accumulate long-lasting drift.
- Some changes have massive fan-out, negating incremental advantages.

### Full Recomputation Still Has a Role

Full or per-partition recomputation remains valuable for:

- Creating initial baselines.
- Reconciling incremental results.
- Recovering from logic bugs or state loss.
- Applying major schema/formula changes.
- Simplifying computations without easily verifiable deltas.

Many mature systems combine both: incremental updates for daily operations and periodic rebuilds/reconciliation to detect drift.

## 17. Measuring and Verifying Correctness

Metrics comparing incremental vs. recomputation:

| Metric | Meaning |
| --- | --- |
| input_change_rate | Rate of data changes |
| delta_size | Rows/events changing per cycle |
| recompute_rows_scanned | Rows read during recomputation |
| incremental_updates_applied | Number of deltas applied |
| state_size | Footprint of retained state |
| dependency_fanout | Results affected by one change |
| checkpoint_duration | Time to save state/offsets |
| replay_count | Events replayed |
| duplicate_or_stale_events | Duplicate or stale events ignored |
| reconciliation_diff | Discrepancy between incremental result and full recompute |
| end_to_end_lag | Latency from source to result |

An important verification check is periodically recomputing a sample or the entire view from the authoritative source and comparing against incremental results. On mismatches, investigate dropped deltas, duplicates, ordering, deletes, versions, or aggregate logic bugs.

### Testing Should Cover

- Inserts, updates, and deletes.
- Duplicate events and post-restart replays.
- Stale events arriving after newer ones.
- A row changing keys/groups.
- One change affecting multiple derived nodes.
- State checkpointed while outputs remain uncommitted and vice versa.
- Schema or aggregate formula changes.
- Full rebuild matching incremental results.

## 18. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Streaming means incremental | Streaming describes how data arrives; incremental describes how results update |
| Having a message broker means incremental computation | Brokers transport data; consumer algorithms determine whether deltas/state are maintained |
| Processing every event immediately is incremental | Stateless map/filter also processes per event without maintaining derived results |
| Incremental must run continuously | Batch jobs can read deltas and update views |
| Just add new events | Updates/deletes must retract old contributions; duplicates must be blocked |
| Incremental is always faster | State, coordination, and delta fan-out can exceed recomputation cost |
| Exactly-once broker guarantees accurate views | State, offsets, outputs, and side effects must all coordinate |
| Having state means recoverable | Checkpoints must align with source positions and compatible schemas/versions |

## 19. Applied Exercises

### Exercise 1 — Classifying a Pipeline

An hourly job reads CDC from the prior offset and updates a total revenue table. Is this streaming or incremental computation?

**Hint:** This is batch incremental if the job reads a scheduled batch of change records and updates views from deltas. No continuously running stream is required.

### Exercise 2 — Stateless Stream

A consumer continuously receives JSON, validates schema, and converts to Avro. It retains no aggregates or prior results. Is this incremental computation?

**Hint:** This is stateless streaming. It processes event by event without maintaining a derived result via deltas.

### Exercise 3 — Updating an Order

Current total revenue is 1,000,000 VND. An order contributing 100,000 VND is edited to 80,000 VND. What delta must be applied?

**Hint:** Subtract 100,000 then add 80,000; net delta is -20,000. New total is 980,000 VND.

### Exercise 4 — Moving Groups

A 200,000 VND order moves from `store-A` to `store-B`. Which aggregates must update?

**Hint:** Subtract count 1 and sum 200,000 from `store-A`; add count 1 and sum 200,000 to `store-B`.

### Exercise 5 — Choosing Recomputation

A tax rule change affects every historical transaction. Should you attempt to apply deltas transaction by transaction?

**Hint:** Probably not. Full rebuild or per-partition recomputation is easier to verify when changes affect nearly all data.

### Exercise 6 — Crash Recovery

A consumer updated state in RAM yet crashed before committing source offsets. On restart, events replay. What is the risk?

**Hint:** If state recovers from a checkpoint already containing the update while offsets lag behind, events may apply twice. State, outputs, and offsets must commit/checkpoint consistently, or updates must be idempotent.

## 20. Model Selection Checklist

Before designing a pipeline, determine:

1. Are sources bounded batches, micro-batches, or continuous streams?
2. Should results be recomputed from scratch or maintained from deltas?
3. What fraction of data changes compared to total dataset size?
4. Can affected rows/keys/derived nodes be pinpointed accurately?
5. How does the computation support inserts, updates, deletes, and retractions?
6. What state must be stored and what is its lifecycle?
7. How are duplicates, ordering, replays, and idempotency handled?
8. Are source offsets, checkpoints, and sink commits consistent?
9. Are event-time windows, watermarks, or late-event handling required?
10. When should full rebuilds or reconciliation occur?
11. Which metrics compare delta costs against recomputation?
12. What latency, throughput, and consistency are actually required?

## 21. Summary

**Streaming processing** describes how data arrives and is processed continuously. **Incremental computation** describes how results are maintained by applying changes onto existing state/results. Streaming can be stateless or stateful; incremental computation can run in streams, micro-batches, or periodic batches.

Choose a model by answering two separate questions: how data arrives and how results should be computed/updated. Incremental pays off when deltas are small and can update accurately; recomputation can win when changes are large or delta logic is overly complex. In both cases, state, versions, ordering, checkpoints, and recovery must be designed so results are never lost, duplicated, or corrupted.

A strong dataflow pipeline can combine streaming for timely data ingestion, incremental computation for efficient result updates, and periodic recomputation for reconciliation and reliability recovery.
