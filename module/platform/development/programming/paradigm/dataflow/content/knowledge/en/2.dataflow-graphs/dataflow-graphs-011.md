# Distinguishing Record-Level Graphs from Task-Level Graphs

In **dataflow programming**, a data-processing system is often modeled as a directed graph: **nodes** represent processing entities or data; **edges** represent data flow or dependencies. Yet the question "Which outputs did order `O-101` produce?" is entirely different from "Which tasks must the revenue-aggregation task wait on?". Both may call for a *dataflow graph*, but at **different levels of granularity**.

- A **record-level graph** tracks **specific records/events** and the relationships that produce them: which record generated which record, which record was filtered out, and which input records an aggregated result depends on.
- A **task-level graph** tracks **executable units of work** and the dependencies between them: which task receives data from where, which tasks can run concurrently, and when a task is scheduled or finishes.

Both graphs typically relate to the same pipeline yet answer different questions. The record-level graph helps explain **data lineage/provenance** and result correctness; the task-level graph helps analyze **scheduling, partitioning, synchronization, and performance**.

> **Terminology scope:** Not every dataflow library formally names these two views "record-level graph" and "task-level graph". In this lesson, "record-level" is the graph of *data instances*; "task-level" is the graph of *work instances*. An **operator graph** such as `source → filter → map → aggregate` is the intermediate logical view; never assume every operator corresponds to a single runtime task.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data nodes** from **work nodes**, as well as edge meanings at each level.
2. Sketch both a record-level graph and a task-level graph from a pipeline without conflating the two levels.
3. Explain fan-out, fan-in, `filter`, `join`, `groupBy`/`aggregate`, and partitioning at each level.
4. Determine when record lineage is needed to debug wrong data and when a task graph is needed to locate bottlenecks or analyze schedules.
5. Relate both graph levels to `CompletableFuture`, stream processing, and backpressure.

## 2. Three Layers Often Confused with Each Other

Consider an order-processing pipeline:

```text
Order source → Validate → Compute line total → Aggregate by day → Save result
```

There are at least three ways to represent this pipeline:

| Level | A Node Represents | An Edge Represents | Typical Question |
| --- | --- | --- | --- |
| **Record graph** | A specific record, or an intermediate/output version of a record | Data relationship: which inputs produced which output | Which orders make up the revenue for 06/12? |
| **Logical operator graph** | `source`, `validate`, `map`, `aggregate`, `sink` | Data types flowing between processing steps | Which transformations does the pipeline perform? |
| **Execution task graph** | A concrete task/subtask, often tied to a partition, batch, or run | Execution dependency and data exchange between tasks | Which task is running, which is waiting, and across which partitions does data move? |

These three layers are related, yet **have no one-to-one mapping**. One `map` operator can deploy as multiple subtasks across partitions; one subtask processes thousands of records; one record traverses many operators or tasks; one aggregated record may depend on millions of source records.

Note also: some systems call nodes of an *operator DAG* "tasks", whereas others reserve "task" strictly for a **physical scheduling unit**. When reading a runtime's documentation, verify its specific definitions before inferring thread counts, worker counts, or parallelism.

## 3. Running Example: Revenue Aggregation

Suppose input data consists of three orders on `2026-12-06`; orders with `quantity <= 0` are dropped. Each valid order produces a record with `amount = quantity × unitPrice`, and records are summed per day.

| Input Record | Day | `quantity` | `unitPrice` (USD) | Outcome |
| --- | --- | ---: | ---: | --- |
| `O-101` | 2026-12-06 | 2 | 30 | Valid, `amount = 60` |
| `O-102` | 2026-12-06 | 0 | 20 | Invalid, dropped |
| `O-103` | 2026-12-06 | 1 | 50 | Valid, `amount = 50` |

Thus, total output revenue for this day is **110 USD**, contributed by `O-101` and `O-103`.

### 3.1. Same pipeline at the operator level

```mermaid
flowchart LR
    S[Source] --> V[Validate / Filter]
    V --> M[Map: compute amount]
    M --> A[Aggregate: group by day]
    A --> K[Sink]
```

This is a **logical diagram**: it expresses transformations and input/output relationships between them. It does not yet reveal how many concrete orders, tasks, or threads exist.

### 3.2. Record-level graph: tracing specific data items

```mermaid
flowchart LR
    R1["Order O-101: 2 × 30"] -->|validate| V1["O-101 valid"]
    V1 -->|map| A1["Day 06/12, amount = 60"]
    R2["Order O-102: 0 × 20"] -->|validate| X["Dropped record: quantity = 0"]
    R3["Order O-103: 1 × 50"] -->|validate| V3["O-103 valid"]
    V3 -->|map| A3["Day 06/12, amount = 50"]
    A1 -->|contributes to| T["Total day 06/12 = 110"]
    A3 -->|contributes to| T
```

**How to read:** each box is *a data instance*—an original record, a transformed version, a dropped record, or an aggregated result; edge labels indicate the transformation/relationship. The diagram shows that `110` comes from two records with `amount` `60` and `50`. Branch `O-102` terminates at the rejection outcome, so it **does not** contribute to the total. In real systems, a `filter` may simply drop the record without emitting a "dropped" item; here that box illustrates the decision, or corresponds to an error stream if the app records rejections.

At this level, key questions include:

- Which source records contributed to the final result?
- Which records vanished due to filter conditions, or multiplied due to a `flatMap`?
- When a metric is wrong, which inputs and intermediate versions must be traced?
- If an input must be reprocessed, which outputs could be affected?

**Limitation:** the record-level graph does not indicate how many workers ran. A single worker can easily process `O-101` and then `O-103` sequentially, even though they are data-independent branches.

### 3.3. Task-level graph: dependencies between units of work

Suppose the source is split into two partitions: `P0` contains `O-101`, `O-102`; `P1` contains `O-103`. The runtime creates two `validate + map` tasks and one aggregation task:

```mermaid
flowchart LR
    S0["Source Task P0"] --> T0["Validate + Map Task P0"]
    S1["Source Task P1"] --> T1["Validate + Map Task P1"]
    T0 -->|Data for 06/12| G["Aggregate Task 06/12"]
    T1 -->|Data for 06/12| G
    G --> W["Writer Task"]
```

**How to read:** each box is a concrete task/subtask; edges denote **data exchange and execution dependencies**. The two `validate + map` tasks can be scheduled independently if resources allow. The aggregation task must receive contributions from both partitions before considering the **final batch** total complete.

In a streaming pipeline, the aggregation task can **start running and updating state** as soon as the first record arrives, rather than waiting for all source tasks to finish. Incoming edges to the aggregation task then represent **continuous data streams**, not necessarily a barrier waiting for upstream termination. Knowing when to emit a window's final total requires knowing windowing rules, watermarks/triggers, and late-data handling.

The task counts in this diagram are an **assumed configuration**. A runtime may fuse `validate` and `map` into one task, scale `aggregate` into multiple keyed subtasks, or repartition data over the network. You cannot infer actual task counts solely from the logical operator diagram.

## 4. Comparison Table: Record-Level vs. Task-Level Graphs

| Aspect | Record-Level | Task-Level |
| --- | --- | --- |
| **Node unit** | A record/event or an output record | A task, subtask, partition-task, or job execution |
| **Edge meaning** | Data derivation, consumption, contribution, or lineage | Input dependency, data transfer, readiness condition for execution |
| **Node count** | Scales with actual data volume and transformations | Scales with stages, partitions, parallelism, and runs |
| **Timing** | When a specific record/event appears and transforms | When a task is scheduled, starts, waits, runs, and finishes |
| **Fan-out** | One record spawns multiple records or feeds multiple operations | One task sends output to multiple downstream tasks |
| **Fan-in** | Multiple records form one aggregated/joined record | Multiple tasks supply data to a task or task group |
| **Best suited to find** | Wrong output values, data provenance, missing/duplicate records | Bottlenecks, dependencies, load skew, partitioning, schedules, task retries |
| **Risk when misread** | Confusing lineage with execution order or host placement | Confusing task edges with one-to-one record relationships |

**Quick self-check:** If `O-101` is replaced with `O-999` while keeping pipeline structure and parallelism unchanged, the **record graph** changes its record node identities, while the **task graph** can keep the exact same shape. If parallelism increases from 2 to 4 with unchanged data, the **task graph** gains more subtasks, whereas output record provenance **can remain identical** if outputs and transform logic stay the same.

## 5. Fan-Out, Fan-In, Filter, and Join at Both Levels

### 5.1. Fan-out does not necessarily mean more tasks

One record can be used for both amount calculation and fraud detection:

```text
Record O-101 ──> [amount record]
             └──> [fraud-score record]
```

This is **record-level fan-out**: one source record leads to two outputs. Both operations might execute inside one task or be distributed across different tasks. In a task-level graph, fan-out means **one task sending data to multiple tasks**; depending on the runtime, this may be broadcast (same record to every downstream), key-based routing, round-robin, or another exchange rule.

### 5.2. Fan-in is not just two arrows converging

In the revenue example, `amount=60` and `amount=50` contribute to **one total record = 110**: record-level fan-in. At the task level, `Task P0` and `Task P1` both feeding `Task aggregate` is fan-in in terms of **input channels / dependency relationships**. The two upstreams need not finish at the same time.

For `join`, you must also answer **which key to match on** and **when inputs are sufficient**. For example, order `O-101` joins with the exchange rate for that same day to create a converted record. If a day has multiple exchange-rate records, the join can emit multiple rows; if the rate is missing, an inner join may emit zero rows. A record-lineage graph must record the exact inputs behind each output row. A task graph shows where the join is partitioned, exchanged, and executed.

### 5.3. Filter drops a data branch, not necessarily the task

`O-102` being filtered because `quantity = 0` means it **produces no record on the main stream**. The `filter` task continues processing other records. Thus, "a record stops" does not mean "a task finished". With side outputs or dead-letter queues, a dropped record can generate an **error record** on a separate branch.

## 6. From Logical Graph to Physical Tasks

An operator graph only describes **transformation contracts**; turning it into a task graph depends on the execution engine. Typical steps:

1. **Data splitting:** the source is divided by file, partition, offset, range, key, or window. Each unit is assigned to one or more tasks by the scheduler.
2. **Task creation/fusion:** the runtime may fuse consecutive operators (operator fusion/chaining) inside the same subtask to reduce transfer and scheduling costs.
3. **Output distribution:** an edge `map → groupBy` may require a *shuffle* so records sharing a key converge on stateful/aggregate tasks.
4. **Scheduling and execution:** tasks are placed on appropriate threads, processes, machines, or workers; they run concurrently, in waves, or sequentially based on dependencies and resources.
5. **Completion or emission:** batch pipelines detect end-of-input; streams may emit partial results, window/trigger results, or continuous updates.

Example for the same `source → filter → map → groupBy → sink` pipeline:

- **Logical:** 5 operators in one graph.
- **Hypothetical physical:** 4 subtasks reading and filtering data, 2 subtasks aggregating by key, 1 subtask writing output. Exact task counts depend on configuration and the optimizer.
- **Record:** one million input orders can yield many intermediate record instances and thousands of aggregated results. There is no reason to spawn one million *tasks* for one million records.

**Watch out:** Some APIs actually create one `CompletableFuture` per record. In that case *each record also has an asynchronous task* at the API level; however, one future is not one OS thread, and futures can still be bounded by a worker executor. The boundary between levels lies in **the semantics of the nodes being drawn**, not a rigid rule that "every record always runs inside one shared task".

## 7. Java Example: Same Data, Two Dependency Layers

The following Java 17 example simulates converting three orders into two valid records and then aggregating them into a revenue record. `CompletableFuture` expresses dependencies among **asynchronous jobs**; `Line` and `DailyTotal` are the **data** produced by those jobs.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

public class TwoGraphLevels {
    record Order(String id, String day, int quantity, int unitPrice) {}
    record Line(String sourceOrderId, String day, int amount) {}
    record DailyTotal(String day, int amount, List<String> sourceIds) {}

    static Optional<Line> validateAndMap(Order o) {
        if (o.quantity() <= 0 || o.unitPrice() < 0) {
            return Optional.empty();
        }
        return Optional.of(new Line(
            o.id(), o.day(), o.quantity() * o.unitPrice()
        ));
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-101", "2026-12-06", 2, 30),
            new Order("O-102", "2026-12-06", 0, 20),
            new Order("O-103", "2026-12-06", 1, 50)
        );

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            // Each future represents one unit of work processing a specific order.
            List<CompletableFuture<Optional<Line>>> futures = orders.stream()
                .map(o -> CompletableFuture.supplyAsync(
                    () -> validateAndMap(o), executor
                ))
                .toList();

            // Relationship between jobs: aggregation waits on input jobs.
            CompletableFuture<Void> ready = CompletableFuture.allOf(
                futures.toArray(new CompletableFuture[0])
            );

            CompletableFuture<List<DailyTotal>> totals = ready.thenApply(
                ignored -> {
                    List<Line> validLines = futures.stream()
                        .map(CompletableFuture::join)
                        .flatMap(Optional::stream)
                        .toList();

                    Map<String, List<Line>> byDay = validLines.stream()
                        .collect(Collectors.groupingBy(
                            Line::day, TreeMap::new, Collectors.toList()
                        ));

                    List<DailyTotal> result = new ArrayList<>();
                    byDay.forEach((day, lines) -> result.add(new DailyTotal(
                        day,
                        lines.stream().mapToInt(Line::amount).sum(),
                        lines.stream().map(Line::sourceOrderId).toList()
                    )));
                    return result;
                }
            );

            System.out.println(totals.join());
            // [DailyTotal[day=2026-12-06, amount=110,
            //             sourceIds=[O-101, O-103]]]
        } finally {
            executor.shutdown();
        }
    }
}
```

Inspecting the program at both layers:

- **Tasks:** there are three input-processing futures, `allOf` represents the synchronization barrier, and `thenApply` computes totals once all futures finish successfully. The two-thread executor caps how many tasks run concurrently; it does not determine how many output records exist.
- **Records:** `O-101 → Line(amount=60)`, `O-102 → (no Line)`, `O-103 → Line(amount=50)`, and then two `Line` records contribute to `DailyTotal(amount=110)`. The `sourceIds` field preserves provenance in this small example.

This example is pedagogical: it creates one future per order, keeps all data in memory, and uses `int` for money. At scale, bound pending tasks, add error/timeout policies, use proper monetary types, and adopt streaming or partitioned batching. `CompletableFuture.allOf` **does not provide request/demand backpressure** to producers.

## 8. Streaming: One Task Graph, Many Records Flowing Through

In Reactive Streams, a `Publisher` may emit vast numbers of items; filtering, transforming, routing, joining, and aggregating operators generate numerous **record relationships** across a relatively stable **processing topology**. A subscriber calls `request(n)` to declare how many items it wants; effective backpressure across each operator and channel depends on the library, configuration, and integration boundaries.

```text
Order Stream → filter(valid) → map(amount) → groupBy(day) → aggregate → Sink
               (many records/s)               (stateful)
```

Keep these distinct:

1. The **task/operator graph** shows which stage connects to which, paths through buffers, queues, or partitions, subtask counts, and operational health.
2. **Record lineage** shows which branch each event traversed, whether it was filtered, or which window result it joined.
3. **Backpressure** arises from mismatched upstream rates and downstream consumption capacity. It is typically diagnosed via the task/operator graph alongside queue, throughput, and wait-time metrics. Explaining *why a specific record lagged* additionally requires record tracking or distributed traces.

For daily aggregation on an unbounded stream, you cannot simply wait for "all records of every day" without defining period-closing policies. You must consider event time, windows, watermarks, late events, state, and output update mechanisms. A daily-total record may be emitted in multiple versions (partial/update/final), so **lineage** must tie to **result versions and window rules** if exact auditability is required.

## 9. Relationship Between Record Graphs, Task Graphs, and Distributed Systems

In distributed execution, records traverse tasks running on multiple nodes:

```mermaid
flowchart LR
    subgraph W1[Worker 1]
        P0["Map Task P0"]
    end
    subgraph W2[Worker 2]
        P1["Map Task P1"]
    end
    subgraph W3[Worker 3]
        A["Aggregate Task: key = 06/12"]
    end
    P0 -->|shuffle by day| A
    P1 -->|shuffle by day| A
```

Two `map` tasks can process many records while residing on separate workers. The `shuffle` routes records sharing the same key to the aggregation task; this **redistribution mechanism** introduces network cost, buffering, and potential load imbalance (*data skew*).

If `06/12` has millions of records while other days have very few, keying by `day` concentrates most work onto one task. The task graph reveals **which task is hot** and where shuffles occur; the record graph reveals **which records belong to the hot key**. Skew can be mitigated via local partial aggregation followed by merging when operations are associative, though semantics must be checked carefully—especially for averages, distinct counts, ordering, or windows.

On retries, the runtime can re-run a task and reprocess records. Therefore, separate **processing attempts** from **logical record identity**: one record may be processed multiple times while the system aims for non-duplicated final outputs via designed delivery/checkpoint/transaction semantics. Never assume looking at a single edge in a task graph suffices to claim "exactly once".

## 10. Choosing the Right Graph Level When Debugging

| Observed Symptom | Inspect First | Information to Collect |
| --- | --- | --- |
| Total revenue is off by 30 USD | **Record graph** | `sourceId`, intermediate records, filter predicates, join/aggregate logic, output versions |
| A valid order disappeared | **Record graph** | `filter` branch, side outputs, offsets, dead-letter queue, input/output IDs |
| One task at 100% CPU, others idle | **Task graph** | Partitions/keys, distribution skew, CPU, queues, parallelism, shuffle |
| Throughput drops and queues grow | **Task graph** | Upstream/downstream rates, demand, buffers, per-stage latency |
| Duplicate outputs after restart | **Both** | Record IDs and lineage, task retries, offsets/checkpoints, sink write transactions |
| One record is very slow while overall pipeline is fast | **Both** | Per-task record timestamps, queue wait times, late-arrival events |

Keep in mind that storing full record lineage for millions or billions of records can carry high storage and observability overhead. Real systems often rely on IDs, metadata, logs, tracing, sampling, dataset-level lineage, or selective fine-grained lineage depending on audit needs. Task graphs are usually much more compact, though they cannot replace specific record history.

## 11. Practice Exercise

**Problem.** A pipeline receives four click events:

| ID | User | Event Type | Timestamp |
| --- | --- | --- | --- |
| `C1` | `U1` | `click` | 10:00 |
| `C2` | `U2` | `view` | 10:01 |
| `C3` | `U1` | `click` | 10:02 |
| `C4` | `U2` | `click` | 10:03 |

Pipeline `source → filter(type == click) → keyBy(user) → count → sink` counts clicks per user. Suppose input is split across two partitions, `P0 = {C1, C2}` and `P1 = {C3, C4}`.

1. Draw the **record graph**: `C2` is filtered out; `C1` and `C3` contribute to `U1 = 2`; `C4` contributes to `U2 = 1`. Annotate whether output updates on every click or emits only a final total.
2. Draw the **task graph**: two tasks reading and filtering per partition, then `keyBy(user)` routing records to counting tasks. Highlight shuffle edges and explain why `U1` must converge under the right key.
3. If `U1` emits 100,000 events/second while `U2` emits only 10 events/second, identify which graph helps detect **data skew** and which metrics to measure.
4. If the output shows `U1 = 3` despite only two valid clicks, describe how to audit **record IDs, duplicates, retries, and processing/write semantics**.

**Verification hint:** the correct output is `U1 = 2`, `U2 = 1`; `C2` does not contribute to click counts. Task parallelism does not change click counts, and duplicate events from retries must be handled by the pipeline's correctness guarantees.

## 12. Key Takeaways

Always clarify **"what is a node in this graph?"** before reading the edges:

- **Record-level graph:** *which specific data produced which data?* Suited for lineage, provenance, verification, and missing/duplicate-record bugs.
- **Task-level graph:** *which job depends on which job, and how are they run and connected?* Suited for scheduling, parallelism, shuffles, bottlenecks, and backpressure.
- **Logical operator graph** is the bridge: it describes transformations, which can map to many tasks and give rise to many record paths.

In dataflow design and operations, combine all levels: use the operator graph to understand the pipeline, the task graph to understand execution, and the record graph to explain concrete outputs.
