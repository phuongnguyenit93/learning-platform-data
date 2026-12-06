# Learning roadmap from simple operations to resilient data pipelines

> **Chapter:** Orientation  
> **Module:** DATA_PROCESSING  
> **Learning goal:** From operations on Java Collections and the Stream API, progress to designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation; then understand batch, streaming, distributed processing, state management, time windows, backpressure, error handling, and result verification.

A data processing pipeline often starts very simply: take a list of records, fix formatting, discard invalid records, and compute a total. When data grows larger, arrives continuously, or fails mid-run, that same problem demands additional decisions about time, state, load capacity, and recovery. This lesson provides a **learning sequence, hands-on exercises, and self-assessment criteria** to go from initial steps to a reliable system.

## 1. See the Destination Before Writing Code

Suppose a system receives order events from multiple sources. A raw record contains order ID, customer, product code, amount, and occurrence timestamp. The desired output is **valid revenue by product in each 5-minute interval**.

To produce that output, the pipeline must answer several questions:

- **Normalization:** Do customer IDs have extra whitespace? What type should string-formatted amounts be converted into?
- **Filtering:** Should refund orders, unpaid orders, or missing/invalid data be excluded?
- **Transformation:** Which reference table provides product names? At what point in time is currency conversion applied?
- **Grouping and aggregation:** Group by product code, time window, or both? Which numeric type sums revenue?
- **Joining:** If product details change during the day, use current details or details effective at order time?
- **Reliability:** If events arrive late, are resent, or the application stops mid-run, do results remain accurate?

~~~mermaid
flowchart LR
    A["Input events"] --> B["Normalize and validate"]
    B --> C["Filter and transform"]
    C --> D["Join reference data"]
    D --> E["Group by key and time"]
    E --> F["Aggregate and write results"]
    B --> X["Record error items"]
    F --> G["Verify and monitor"]
~~~

The diagram describes **business logic**. In real deployments, each step also needs dedicated recovery and observability mechanisms; drawing a pipeline in the right order does not yet guarantee it is safe to rerun.

## 2. Staged Learning Map

Follow the sequence below. Advance to the next stage only when you can explain the results and verify the hands-on exercise of the previous stage.

| Stage | Core skill | Minimum hands-on exercise | Readiness signal to advance |
| --- | --- | --- | --- |
| 0. Data contract | Define schema, keys, units, time, error data | Describe a valid order record | Can state accept/reject rules and expected output |
| 1. Basic operations | Iterate, normalize, filter, transform with Collections | Turn raw order list into valid orders | Neither silently drops nor mutates data |
| 2. Stream API | map, filter, flatMap, distinct, collect | Rewrite the above with Stream API | Reads transformation flow and avoids side effects |
| 3. Join and aggregation | Map lookup, groupingBy, reducing | Compute revenue by product | Explains grouping keys and duplicate policies |
| 4. Complete batch | Bounded pipeline, reruns, result verification | Process a file in batch | Same inputs and config yield identical outputs |
| 5. Continuous data | Events, offsets, event time, processing time | Design processing for arriving event batches | Distinguishes Java Stream API from data streaming |
| 6. State and windows | State, watermarks, late events, TTL | Compute revenue every 5 minutes | Knows when results are provisional vs. finalized |
| 7. Backpressure and recovery | Backpressure, retries, idempotency, checkpoints | Simulate overload and restart | No lost valid events or unintended double-counting |
| 8. Distribution and verification | Partitions, shuffle, replay, metrics | Simulate multiple input partitions | Explains correctness, scalability, and limits |

**Guiding principle:** At every stage, keep a fixed sample dataset and expected outputs. When switching execution from loops to the Stream API, from batch to streaming, or from one machine to many, use that dataset as your baseline reference.

## 3. Stages 0–1: Data Contract and Simple Operations

Before writing additions, decide what an order is:

| Component | Example | Recommended rule |
| --- | --- | --- |
| Order ID | D01 | Non-empty; used to detect duplicate deliveries |
| Customer ID | KH01 | Trim leading/trailing whitespace; non-empty |
| Product ID | SP1 | Must exist in reference data |
| Amount | 120.00 | Use **BigDecimal**; in this example accept positive numbers only |
| Occurrence time | 2026-11-29T03:04:50Z | Store as Instant/UTC; preserve event-time semantics |
| Status | PAID | Explicitly specify which statuses count toward revenue |

The positive-amount rule fits **simple revenue exercises**. Systems with refunds or adjustments need a dedicated model, such as negative events with explicit types and reasons; they must not be arbitrarily discarded.

In the initial stage, use a loop with a List and a Map to:

1. Normalize each field and check data types.
2. Put valid records into a result list; log invalid records with reasons.
3. Deduplicate under an explainable policy (e.g., keep the first valid record per order ID).
4. Reconcile input record count against the sum of valid, invalid, and duplicate counts, with non-overlapping categories.

Do not start with optimization or parallelism. An easily observable loop clarifies business semantics and serves as a **comparison baseline** for subsequent implementations.

## 4. Stages 2–3: Composing a Pipeline with Java Stream API

The Java Stream API expresses chains of operations on bounded in-memory data. The following example uses **Java 17+** and demonstrates normalization, filtering, deduplication, joining against a reference table, and summing revenue by product name.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class PipelineDemo {
    record RawOrder(String id, String customerId,
                    String productId, String amountText) {}

    record Order(String id, String customerId,
                 String productId, BigDecimal amount) {}

    static Optional<Order> normalize(RawOrder raw) {
        if (raw == null || raw.id() == null || raw.customerId() == null
                || raw.productId() == null || raw.amountText() == null) {
            return Optional.empty();
        }

        String id = raw.id().trim();
        String customer = raw.customerId().trim();
        String product = raw.productId().trim();
        if (id.isEmpty() || customer.isEmpty() || product.isEmpty()) {
            return Optional.empty();
        }

        try {
            BigDecimal amount = new BigDecimal(raw.amountText().trim());
            if (amount.signum() <= 0) return Optional.empty();
            return Optional.of(new Order(id, customer, product, amount));
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
            new RawOrder("D01", " KH01 ", "SP1", "120.00"),
            new RawOrder("D02", "KH02", "SP2", "80.00"),
            new RawOrder("D03", "KH01", "SP1", "30.00"),
            new RawOrder("D04", "KH03", "SP2", "-10.00"),
            new RawOrder("D01", "KH01", "SP1", "120.00")
        );
        Map<String, String> productNames = Map.of(
            "SP1", "Sách", "SP2", "Bút"
        );

        // Keep the first valid order per id in sequential stream order.
        Map<String, Order> unique = input.stream()
            .map(PipelineDemo::normalize)
            .flatMap(Optional::stream)
            .filter(o -> productNames.containsKey(o.productId()))
            .collect(Collectors.toMap(
                Order::id,
                Function.identity(),
                (first, ignored) -> first,
                LinkedHashMap::new
            ));

        // Look up product name, group, and sum amounts.
        Map<String, BigDecimal> totals = unique.values().stream()
            .collect(Collectors.groupingBy(
                o -> productNames.get(o.productId()),
                LinkedHashMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, Order::amount, BigDecimal::add
                )
            ));

        totals.forEach((product, amount) ->
            System.out.println(product + ": " + amount)
        );
    }
}
~~~

Output:

~~~text
Sách: 150.00
Bút: 80.00
~~~

Reading the example by business steps:

- **map + flatMap:** Normalizes and keeps only records producing a valid Order; Optional.empty represents records failing validation.
- **filter:** Keeps only products present in the reference Map; this is an **inner join via key lookup** for a small table already in memory.
- **toMap:** Deduplicates by order ID; the merge function picks the first value in an ordered sequential stream.
- **groupingBy + reducing:** Groups by product name, summing amounts with BigDecimal instead of double to avoid binary rounding errors in currency math.

**Intentional limitations of the example:** Rejected records are not returned with error codes; the product Map has no effective-date history; keeping the first record only handles duplicates within a single run and does not automatically deduplicate across restarts. This is an exercise in **data transformation**, not a streaming program with delivery guarantees.

Several operations to distinguish as you advance:

| Operation | Questions to answer |
| --- | --- |
| filter | By what condition are records excluded? Must rejection reasons be saved? |
| map / flatMap | Does one input yield one output, zero outputs, or multiple outputs? |
| distinct / toMap | What defines the same record: full value equality or a business key? |
| groupingBy | Is the grouping key product, customer, or a multi-dimensional tuple? |
| reducing | Sum, count, min/max, weighted average, or another associative combiner? |
| join | Can lookup keys be missing, duplicated, or change over time? |

**Incremental exercises:** Also compute order count per product; change the grouping key to `(customer, product)`; produce results for products with zero orders; decide whether missing products are dropped, flagged as errors, or kept under an "unknown" label. Compare outputs with the loop from stage 1.

## 5. Stage 4: Locking Down Batch Correctness

**Batch** means processing a bounded dataset, such as an order file from the previous day. It has clear start and end points and can be rerun over the same input.

To make a batch job reliable, add these conditions:

- **Pinned inputs:** Attach versions or checksums to files and reference data. If the joined product catalog changes, results can change even when the order file stays identical.
- **Deterministic rules:** Deduplication, sorting, and rounding policies must be consistent. Avoid using current system clock time as an implicit input.
- **Safely publishable outputs:** Write to a temporary file and atomically swap the finished output, or upsert by batch key, so rerunning does not add values a second time.
- **Reconciliation checks:** Record received, valid, error, and duplicate counts; verify per-product revenue and total revenue from the same input set.

An important criterion: **running a batch twice with the same inputs, reference data, and configuration must produce identical results**, even when previous outputs already exist. This directly prepares you for retry handling in continuous data processing.

## 6. Stage 5: Shifting Mindset from Batch to Streaming

In **data streaming**, events keep arriving and typically have no natural endpoint. The system must update results as data arrives without keeping all history in RAM.

The **Java Stream API** above is an API for iterating and transforming elements; the name "Stream" does not mean the program automatically supports unbounded event streams, watermarks, checkpoints, or backpressure. Those mechanisms come from system design, queues, or streaming platforms.

| Property | Batch | Streaming |
| --- | --- | --- |
| Input | Finalizable bounded dataset | Continuous or very long-lived stream |
| Output | Usually finalized after the run | May update incrementally and revise provisional results |
| Time | File/batch scope is usually clear | Must define event time, processing time, and lateness |
| State | Can be recomputed on each run | Must persist across events, bounded and recoverable |
| Failures | Can rerun the whole batch | Usually must retry, replay, or recover from read positions |

Distinguish two timestamps:

- **Event time:** when the transaction actually occurred, taken from the event.
- **Processing time:** when the program processes the event; varies with network delay, queues, and system load.

For example, an order occurs at 10:04:50 yet is received at 10:06:00. An **event-time** report must place it in 10:00–10:05; a **processing-time** report may place it in 10:05–10:10. Without clearly specifying this choice, two systems can both "run bug-free code" yet yield different answers.

## 7. Stage 6: Managing State, Windows, and Late-Arriving Data

Computing revenue per 5-minute window requires retaining **state** for open groups. For instance, a state key can be `(productId, windowStart)`, with value holding total amount and valid order count.

With fixed 5-minute windows (*tumbling windows*), intervals have an inclusive left boundary and exclusive right boundary: `[10:00, 10:05)`, `[10:05, 10:10)`. An event at exactly `10:05:00` enters the second window. Sliding windows (*sliding window*) allow one event to enter multiple windows; session windows (*session window*) typically rely on inactivity gaps between events.

~~~java
// Illustrates finding the start of a fixed 5-minute UTC window.
long windowSizeSeconds = 5 * 60;
long start = Math.floorDiv(eventTime.getEpochSecond(),
                           windowSizeSeconds) * windowSizeSeconds;
Instant windowStart = Instant.ofEpochSecond(start);
~~~

This only **labels the window**; it does not handle late data or free state automatically.

- **Watermark** represents an estimate of event-time progress in the stream: the engine treats events older than the watermark as late under the chosen policy. For illustration, a watermark might be computed as the maximum event time seen minus 2 minutes; real implementations must also consider partitions, idle sources, and engine configuration.
- **Allowed lateness** determines how long a window can still receive updates after the watermark passes the window's end. Clarify whether previously emitted results are updated/retracted or ignored.
- **State TTL** limits how long keys/windows are retained to prevent unbounded memory growth. Too short a TTL loses the ability to accept late data or deduplicate; too long increases cost.
- **Temporal joins** must select the reference data version effective at the event's timestamp when business rules require it; looking up a current Map can alter the interpretation of historical orders.

Hands-on exercise: Send three events for the same product with event times 10:01, 10:04:50, and 10:06 arriving in order 10:06, 10:01, 10:04:50. Predict the 5-minute event-time window outputs, then test different allowed-lateness policies and document how outputs are updated.

## 8. Stage 7: Backpressure, Error Handling, and Recovery

In practice, input rates can exceed database write or compute speeds. Simply buffering events into an unbounded queue can exhaust system memory.

**Backpressure** is a way to signal or regulate rates so upstream sources/stages slow down or pause briefly when downstream cannot keep up. You can combine bounded queues, concurrency limits, batched requests/acks, and read-rate adjustments. Pick a policy when queues fill: wait, shed load in a controlled way, or reject with reporting; never silently drop records that must be preserved.

Separate error types because recovery mechanisms differ:

| Scenario | Typical handling | What to verify |
| --- | --- | --- |
| Malformed format, missing keys | Write to quarantine / dead-letter with reason | Do not infinitely retry records that cannot self-heal |
| Storage temporarily unavailable | Bounded retries, increasing backoff with jitter | Do not cause retry storms or duplicate writes |
| Worker crashes abruptly | Recover from checkpoint and recorded source position | State and offsets match durably persisted outputs |
| Source sends duplicate events | Business keys, TTL-bounded dedup, or idempotent sink | Never count revenue twice |
| Events arrive too late | Accept update, route to separate branch, or drop per policy | Viewers know whether reports are provisional/final |

Three common delivery levels: *at-most-once* may drop events on failure, *at-least-once* may replay and create duplicates, and *exactly-once* requires coordinated mechanisms across compatible sources, state, and sinks. You cannot claim "exactly-once" merely because checkpoints are enabled; the external sink must also support transactions or appropriate idempotent writes.

Picture this scenario: revenue was added to the database, yet the program crashed before acknowledging the event as processed. On restart, the event may reappear. If the statement is an unconditional "add 120", the result becomes wrong; if writing/upserting by key (`eventId` or `productId + windowStart`, depending on design) with proper deduplication, the system recovers without doubling revenue.

**Required exercise:** Run processing with 100 deterministic events, intentionally inject a crash after partial processing, restart, resend duplicate records, and throttle the output sink. Compare final totals against the baseline batch output and measure pending event counts. Be able to explain the mechanisms that allow these tests to pass.

## 9. Stage 8: Scaling Distributed Execution While Preserving Semantics

When one process cannot keep up with load, data can be **partitioned** by key so multiple workers process in parallel. For example, to aggregate revenue by product, events with the same `productId` must be routed to wherever that product's state lives, usually via a redistribution step (*shuffle*). Deduplicating by `orderId` may require a different partition key, so multi-step distributed designs may transfer data between stages.

Questions to answer before adding workers:

- Is order preserved **within a partition**? Never assume global order across partitions.
- If one key is overwhelmingly frequent (*hot key*), will one worker become a bottleneck?
- On rebalance or worker failure, how are state and consumer offsets transferred/recovered?
- Are calculations associative for partial combining? `BigDecimal` addition generally combines partials cleanly, whereas "keep the first record" depends on ordering rules.
- Do all workers run the same schema version, formulas, and reference data?

Optimize for parallelism only after reconciling outputs against a single-process baseline. Increasing throughput while silently altering join, ordering, or deduplication semantics is a data quality bug.

## 10. Verifying Results at Every Level

Reliability must be proven through checks, reconciliation, and observability, not simply by a program throwing no exceptions.

| Verification level | Example | Passing criterion |
| --- | --- | --- |
| Single operation | Amount "120.00" to BigDecimal, code " KH01 " to "KH01" | Accurate normalization, bad records have reasons |
| Pipeline | 5 orders in example, including negative and duplicate | Sách = 150.00, Bút = 80.00 |
| Invariants | Sum across groups equals sum of valid deduplicated orders | No data loss or double addition |
| Time | Event at 10:04:50 received at 10:06 | Lands in the right window per event-time policy |
| Recovery | Stop worker after partial write, reprocess | Final result remains accurate, no half-baked output published |
| Load pressure | Source faster than sink for a short burst | Queues and latency stay controlled, no silent drops |
| Distributed | Compare 1 worker vs. multiple workers on same input/config | Results equivalent under business rules |

Useful metrics include received/rejected/duplicate counts, processing latency, event-time lag vs. watermark, pending record count, retry count, state size, late event count, and checkpoint duration. Set alert thresholds suited to business requirements; no single threshold fits every system.

## 11. Capstone Project to Complete the Roadmap

**Problem:** Build a product-revenue pipeline designed to evolve step by step from an in-RAM list to batch files, then to a continuous event stream and multiple workers.

Execute in four iterative upgrades:

1. **Baseline version:** Define `RawOrder`/`Order`, product table, and a dataset with valid, invalid, and duplicate records. Use Collections and the Java Stream API to normalize, filter, join, group, and aggregate. Save expected output.
2. **Batch version:** Read files in batches, emit results with error-record statistics, apply a deterministic deduplication policy, and test rerunning on the same inputs.
3. **Streaming version:** Add event time, 5-minute windows, watermarks, late-data policy, TTL-bounded state, and updatable outputs. Simulate out-of-order arrivals.
4. **Resilient and distributed version:** Add idempotent outputs, checkpoints/replay, bounded retries, bounded queues, and key partitioning. Run failure/load-pressure scenarios and compare against expected outputs.

**Final deliverables** should include: pipeline diagram, data contract, error/duplicate/late-event rules table, code samples for each stage, fixed input–output test set, failure-testing guide, and a batch vs. streaming reconciliation table.

You are ready to move forward in the DATA_PROCESSING module when you can answer: **What does the result mean? What happens when data is bad or late? On failures and reruns, will data be lost or double-counted? When splitting load across workers, why do results remain accurate?** Answering those four questions with rules, examples, and tests is the practical goal of this roadmap.
