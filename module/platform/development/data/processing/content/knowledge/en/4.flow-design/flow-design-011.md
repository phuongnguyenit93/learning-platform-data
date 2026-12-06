# Mapping Dependencies to Rerun Only Affected Parts

> **Chapter:** Flow Design  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; apply them to batch, streaming, and distributed processing.

A pipeline typically comprises multiple stages: reading data, normalization, validation, filtering, joining, grouping, aggregation, and publishing results. When a reference table, input file, or transformation rule changes, rerunning the **entire** pipeline wastes resources and increases wait times. Conversely, rerunning only one stage without updating downstream results that depend on it leaves stale data behind, making reports inconsistent.

The solution is **dependency mapping**: recording which stage reads which stage's output, which inputs created each output, and which versions were used. When something changes, the system traverses dependencies to determine the **invalidation scope**, then reruns affected parts in an order that preserves correctness.

## 1. Learning Objectives

After this lesson, you can:

1. Model a pipeline as a Directed Acyclic Graph (DAG), explaining direct dependencies, indirect dependencies, and independent branches.
2. Identify outputs affected when data, code, configuration, schemas, or time windows change.
3. Compute the set of stages to rerun via graph traversal, then order them topologically; distinguish *updated sources* from *executable tasks*.
4. Narrow granularity from stages down to datasets, partitions, join keys, or time windows when sufficiently detailed lineage exists.
5. Design metadata, caching, and checkpoints to decide which prior results remain reusable; handle retries, backfills, and late events properly.
6. Verify that rerun plans neither omit stale outputs nor trigger unrelated branches.

## 2. What Is a Dependency and Why Track It?

Stage **B depends on A** when B's output can change if A's output changes while everything else remains constant. We draw edge `A → B`, meaning **A is upstream and B is downstream**.

Example order-processing pipeline:

```mermaid
flowchart LR
    O["orders (source)"] --> N["normalize"]
    N --> V["validate & filter"]
    V --> E["enrich with prices"]
    P["prices (source)"] --> E
    E --> S["daily_sales"]
    S --> D["dashboard"]
    V --> Q["quality_alert"]
```

If `prices` changes, `enrich` can compute new amounts, propagating to `daily_sales` and `dashboard`. The `quality_alert` branch depends only on post-validation data, so it is **unaffected by price changes**, assuming validation does not read prices.

If rules in `validate & filter` change, both the revenue branch and quality alerts can change. This is an **indirect dependency**: `dashboard` does not read `validate` directly, yet receives data affected through intermediate steps.

This graph is a **DAG** as long as there is no cycle `A → B → … → A`. Typical batch plans require a DAG to establish a valid execution order. If business logic involves feedback loops, model them as separate runs, versioned state progressions, or controlled cyclic event streams instead of attempting to topologically sort a cycle.

### Distinguishing Relationships and Tasks

| Concept | Example | Role |
| --- | --- | --- |
| Data source node | `orders`, `prices` | Dataset from external systems or completed ingestion |
| Transform node | `normalize`, `enrich` | Re-executable processing task |
| Output node | `daily_sales`, `dashboard` | Dataset, artifact, or export process |
| Dependency edge | `prices → enrich` | Input change can alter output |
| Data version | `prices#v12` | Pinpoints exact dataset used |
| Execution scope | `daily_sales@2026-11-28/HCM` | Output for a specific partition or window |

A stage name tells **which logic** may be affected; an artifact identifier paired with version, partition, or window tells **which specific output** needs updating. Both levels matter equally.

## 3. Dependencies That Must Be on the Map

Recording edges between ETL steps alone is insufficient. An output can depend on many types of inputs:

| Dependency Type | Example Change | Possible Consequence |
| --- | --- | --- |
| Data | Editing, adding, deleting orders; replacing source file | Outputs reading affected records must be evaluated for rerun |
| Reference tables | Prices, exchange rates, region mappings | Joins and aggregations using the reference table can change |
| Processing code | Changing normalization or filtering logic | Modified stage output and affected downstream outputs become invalid |
| Configuration | Filter thresholds, timezone, rounding rules | Results can change even when input data does not |
| Schema / contract | Changing field type or meaning | Parsers, transforms, joins, and sinks may need recomputation or compatibility checks |
| Time / state | Late-arriving data, watermark shifts, recovered state | Windows and downstream outputs may require updates |
| External dependencies | Classification API, ML model snapshot, rule table | Outputs are reproducible only if called service/model/rule versions are recorded |

Even a stage taking only `List<Order>` might implicitly read a global config variable or system clock. If those factors are unrecorded, the system can falsely assume an old artifact is still valid. Prefer passing data and parameters through explicit contracts, recording versions of every input influencing the result.

### Lineage Differs from Function Call Order

*Execution order* states which step ran first. *Data lineage* records which inputs and versions actually produced each output. Execution order alone cannot determine accurate reruns.

For example, two reporting tables may both run after filtering yet read different datasets. Conversely, a task running earlier today might read data written yesterday. Systems must record **actual data-usage relationships**, never inferring dependencies solely from execution timestamps.

## 4. Algorithm to Determine What Must Rerun

At the stage level, the workflow is:

1. **Detect changes:** identify which nodes received new data or had logic/config updated.
2. **Propagate impact:** starting from changed nodes, traverse downstream edges and mark every reachable node.
3. **Build a valid order:** topologically sort the DAG so every stage runs after its required upstream nodes.
4. **Separate sources from tasks:** updated source nodes are change origins; if they hold no computation logic, do not schedule them as executable tasks.
5. **Reuse unchanged parts:** read verified artifacts from unaffected upstream nodes.
6. **Publish results:** mark success only once output artifacts finish and lineage metadata commits cleanly.

When `prices` changes in the diagram above:

| Stage | Affected? | Reason |
| --- | --- | --- |
| `normalize` | No | Does not read `prices` |
| `validate & filter` | No | Reads only normalized data |
| `enrich` | Yes | Joins directly with `prices` |
| `daily_sales` | Yes | Depends on `enrich` output |
| `dashboard` | Yes | Depends on sales aggregation |
| `quality_alert` | No | Branch independent of pricing data |

Execution plan: **`enrich → daily_sales → dashboard`**. `validate & filter` output is reused provided its version and integrity remain valid.

**Condition for safe skipping:** the graph must be complete. If `quality_alert` also checks price-based rules yet the edge `prices → quality_alert` was omitted, skipping alerts is wrong. When exact dependencies are uncertain, err on the side of wider invalidation rather than leaving stale results behind.

## 5. Java 17 Example: Graph-Based Rerun Planning

The code below uses Java Collections to store a DAG, `ArrayDeque` for impact propagation, and Kahn's algorithm with `PriorityQueue` for deterministic topological sorting by node name. Nodes with `runnable=false` are updated sources; `runnable=true` nodes are tasks to execute when affected.

Save directly into `DependencyRerunDemo.java` and run on Java 17+:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;

public class DependencyRerunDemo {

    record Node(String id, List<String> upstream, boolean runnable) {
        Node {
            upstream = List.copyOf(upstream);
        }
    }

    static List<String> plan(List<Node> definitions, Set<String> changed) {
        // 1. Build node index and reject duplicate IDs.
        Map<String, Node> nodes = new LinkedHashMap<>();
        for (Node node : definitions) {
            if (nodes.putIfAbsent(node.id(), node) != null) {
                throw new IllegalArgumentException("Duplicate node: " + node.id());
            }
        }

        // 2. Build producer -> consumer edges and indegrees for topological sort.
        Map<String, List<String>> downstream = new LinkedHashMap<>();
        Map<String, Integer> indegree = new HashMap<>();
        for (String id : nodes.keySet()) {
            downstream.put(id, new ArrayList<>());
            indegree.put(id, 0);
        }
        for (Node node : definitions) {
            for (String parent : node.upstream()) {
                if (!nodes.containsKey(parent)) {
                    throw new IllegalArgumentException("Missing node: " + parent);
                }
                downstream.get(parent).add(node.id());
                indegree.merge(node.id(), 1, Integer::sum);
            }
        }

        // 3. Find all affected nodes, including initially changed nodes.
        Set<String> affected = new HashSet<>();
        Deque<String> pending = new ArrayDeque<>();
        for (String id : changed) {
            if (!nodes.containsKey(id)) {
                throw new IllegalArgumentException("Unknown changed node: " + id);
            }
            pending.addLast(id);
        }
        while (!pending.isEmpty()) {
            String id = pending.removeFirst();
            if (affected.add(id)) {
                pending.addAll(downstream.get(id));
            }
        }

        // 4. Topological sort across the DAG; tie-break by node name for stability.
        PriorityQueue<String> ready = new PriorityQueue<>();
        for (var entry : indegree.entrySet()) {
            if (entry.getValue() == 0) {
                ready.add(entry.getKey());
            }
        }

        List<String> ordered = new ArrayList<>();
        while (!ready.isEmpty()) {
            String id = ready.remove();
            ordered.add(id);
            for (String child : downstream.get(id)) {
                int remaining = indegree.merge(child, -1, Integer::sum);
                if (remaining == 0) {
                    ready.add(child);
                }
            }
        }
        if (ordered.size() != nodes.size()) {
            throw new IllegalStateException("Pipeline contains a cycle");
        }

        // 5. Execute only affected runnable tasks.
        return ordered.stream()
            .filter(id -> affected.contains(id) && nodes.get(id).runnable())
            .toList();
    }

    public static void main(String[] args) {
        List<Node> graph = List.of(
            new Node("orders", List.of(), false),
            new Node("prices", List.of(), false),
            new Node("normalize", List.of("orders"), true),
            new Node("validate", List.of("normalize"), true),
            new Node("enrich", List.of("validate", "prices"), true),
            new Node("daily_sales", List.of("enrich"), true),
            new Node("dashboard", List.of("daily_sales"), true),
            new Node("quality_alert", List.of("validate"), true)
        );

        System.out.println(plan(graph, Set.of("prices")));
        // [enrich, daily_sales, dashboard]

        System.out.println(plan(graph, Set.of("validate")));
        // [validate, enrich, daily_sales, dashboard, quality_alert]
    }
}
```

**Complexity:** building edges and traversing impact take `O(V + E)` for `V` nodes and `E` edges; using `PriorityQueue` for topological sorting adds `O(V log V)`. Total complexity is `O(V + E + V log V)`, excluding actual stage execution cost. If alphabetical tie-breaking is unnecessary, a standard queue runs topological sort in `O(V + E)`.

**Scope of the example:** this planner operates at **stage-node granularity**. It assumes all edges are declared accurately, `prices` already holds a valid updated version, and reruns rebuild a stage's full output. Real systems also need partition-level metadata, cache validation, failure handling, and safe artifact commits.

## 6. When Is a Cached Output Still Valid?

Never decide solely by asking "does the output file exist?" An artifact can exist on disk while computed from stale inputs or older code.

An output **build fingerprint** should bind at minimum:

- Stage ID and processing code/algorithm version;
- Version of **every** upstream artifact consumed;
- Influencing configuration values (filter thresholds, timezone, schema, rounding precision);
- Computation scope: partition, join key, time window, watermark, or backfill range;
- Reference rule or external model versions if the stage invokes them.

We can define:

```text
fingerprint(output)
    = HASH(
        stageId,
        codeVersion,
        canonicalConfig,
        sorted(upstreamArtifactId + upstreamVersion),
        scope
      )

reuse(output) if:
    output committed successfully
    AND current fingerprint == stored fingerprint
    AND artifact still exists and passes integrity checks
```

`canonicalConfig` means configuration is serialized in a canonical form before hashing; map key ordering, insignificant whitespace, or date formatting variations must not yield different hashes for equivalent configs. Upstream lists must be sorted by stable identifiers whenever input order carries no business meaning.

For large datasets, hashing every byte on each run is unnecessary. Use object content hashes, partition manifests, table snapshot versions, transaction IDs, or trusted ingestion checksums. **Relying solely on `lastModifiedTime` or row counts is insufficient**, as contents can change without altering those attributes.

### Minimum Metadata for Auditing and Reruns

```json
{
  "artifactId": "daily_sales@2026-11-28/HCM",
  "producer": "daily_sales",
  "codeVersion": "build-42",
  "configVersion": "rules-7",
  "upstreamVersions": {
    "enrich@2026-11-28/HCM": "snapshot-103"
  },
  "fingerprint": "example-digest",
  "outputVersion": "snapshot-104",
  "state": "COMMITTED"
}
```

This illustrates metadata structure, not a real hash digest. Operational systems should also record `runId`, run timestamps, record counts, artifact paths, schema versions, checksums, error messages, and triggering actors/jobs.

**Marking dirty does not imply unconditional recomputation.** Detecting an upstream change prompts inspecting downstream nodes, yet if a step's output content proves unchanged, propagation can short-circuit via content-version or output comparisons. Doing so requires reliable comparison mechanisms and ensuring no hidden dependencies were overlooked.

## 7. Narrowing Scope from Stages to Partitions, Keys, and Windows

Stage-only graphs are **safe yet coarse**. If one day of a year changes, recomputing the entire year is expensive. You can construct finer DAGs with nodes such as:

```text
orders@2026-11-28
  -> normalize@2026-11-28
  -> validate@2026-11-28
  -> enrich@2026-11-28/HCM
  -> daily_sales@2026-11-28/HCM
  -> dashboard@2026-11-28/HCM
```

When only `orders@2026-11-28` changes, other date partitions can stay untouched **if** transformations read no data outside that day. Verify this from each stage's contract:

| Operation | Scope Dependency | Rerun Consideration |
| --- | --- | --- |
| Per-record normalize, filter | Usually partition containing record | Changing normalization rules can invalidate all partitions built under old rules |
| GroupBy `(day, region)` | Records within same group | Moving a record from group A to B changes **both groups** |
| Join with price table by `sku` | All partitions holding transactions with changed `sku` | Cannot assume daily price updates affect only today's transactions if effective rules span dates |
| 5-minute sliding window, 1-minute slide | One event belongs to multiple windows | Update every window covering that event time |
| 7-day rolling average | Depends on adjacent or prior days | Fixing one day can affect multiple subsequent days |
| All-time cumulative sum | Each result depends on all prior history | May require backfilling a wide time span |
| Global Top-N | One new record can shift rankings of many outputs | Cannot isolate per partition when ranking is global |

### Dependency Mapping by Join Key

Suppose one row in `prices` for SKU `P42` updates. If the system knows which transaction partitions consumed `P42`, only those partitions and their downstream aggregates need invalidation.

```text
prices@sku=P42#v5
    -> enrich@2026-11-27/HCM
    -> enrich@2026-11-28/HN
    -> ...

Each enrich@day/region
    -> daily_sales@day/region
    -> related reports
```

Achieving this precision requires persisting *read sets* or key-level reference lineage. Without it, safely invalidate **all** partitions that could have read the price table during relevant times. Guessing that a change to `P42` affects only "today" can leave earlier days' reports wrong.

### Changes That Move a Group Key

Suppose normalization corrects an order's region from `HN` to `HCM`. A valid update must:

1. remove the old contribution from `daily_sales@HN`;
2. add the new contribution to `daily_sales@HCM`;
3. update every dashboard depending on either group.

With incremental processing, you need both **before** and **after** values of the record, or the ability to recompute affected groups from source. Routing solely by the new key forgets to subtract from the old group.

## 8. Batch: Executing a Versioned DAG with Checkpoints

In batch, execution can follow this sequence:

```mermaid
flowchart LR
    A["Detect changes"] --> B["Compute affected closure"]
    B --> C["Topological execution plan"]
    C --> D["Read valid upstream artifacts"]
    D --> E["Run affected stages"]
    E --> F["Write staging output + validate"]
    F --> G["Commit artifact + lineage"]
```

Never publish a half-written output file and immediately mark it valid. A practical pattern:

1. Write new outputs to a temporary path tagged with `runId` or a dedicated version.
2. Verify readability, schema, checksums, record counts, and business invariants.
3. Commit/publish outputs and metadata consistently; use transactions on transactional stores, or write immutable data and publish a manifest/version pointer on object stores once ready.
4. Trigger or publish downstream steps only after required upstream artifacts reach `COMMITTED`.

If `enrich` fails, `daily_sales` cannot run with new data yet. Keep `daily_sales` waiting while retaining previously committed artifacts to serve prior reports; never silently mix new data from one branch with old data from another when snapshot consistency is required.

### Running Independent Stages in Parallel

Topological sort does not force strictly sequential execution. After `validate`, `quality_alert` and `enrich` can run concurrently once inputs are ready. The scheduler tracks each node's **remaining in-degree** and launches a node only when all required upstream dependencies have committed.

Under resource constraints, prioritize or cap concurrent tasks. This also applies to distributed pipelines, where multiple partitions of one stage run in parallel while respecting partition-level dependency edges.

## 9. Streaming and Late Events: Dynamic Dependency Maps

In streaming, outputs update continuously. Dependencies must be tracked by **event, key, window, and state**, rather than solely by files or batch runs.

Example 5-minute event-time tumbling window:

```text
eventTime=10:02:30, region=HCM
    -> window[10:00, 10:05), HCM
    -> revenue_window[10:00, 10:05), HCM
    -> realtime_dashboard[10:00, 10:05), HCM
```

If an event from 10:02 arrives after the window already emitted:

- If policy **allows late events**, update state for the still-mutable window, then emit a new versioned result or changelog/retraction per the sink contract.
- If the event exceeds allowed lateness, route to a late-event branch, dead-letter queue, or backfill per business rules; never silently alter published outputs without lineage.
- With sliding windows, one event affects multiple windows. The dependency map must calculate every affected window.

Watermarks indicate event-time progress per engine policy; they are **not** absolute proof that no late data will ever arrive. Decisions on closing windows and handling late updates must be explicit.

### State, Checkpoints, and Distribution

A streaming operator typically holds state keyed by `(key, window)` or `key`, while checkpoints persist a consistent snapshot of state and input offsets/positions. When code, reference tables, or schemas change, verify whether existing checkpoints remain compatible:

- If state can restore under the new version, specify migration rules.
- If not, replay from retained sources or backfill a defined time range.
- When partitions rebalance across distributed nodes, migrate/restore state and consumption positions consistently; never double-count contributions on reassignment.
- Sinks need idempotency, transactions, or versioned outputs so retries/replays do not duplicate writes.

**Backpressure** does not change logical DAG edges, yet increases how long tasks wait on upstream and keeps buffers occupied longer. Schedulers must not treat a stage as finished merely because messages entered a queue; align completion with ack/commit points matching delivery guarantees.

## 10. Invalidation and Optimization Strategies

| Strategy | Best Suited When | Trade-Offs |
| --- | --- | --- |
| Full recompute | Small pipelines; untrusted metadata; wide-reaching changes | Simple yet costly |
| Stage-level DAG rerun | Clear step dependencies, reusable per-stage artifacts | Can recompute unchanged partitions unnecessarily |
| Partition/window rerun | Partitioned data, locality-preserving transforms | Must track cross-partition dependencies |
| Key or read-set rerun | Joins, lookups, or aggregations with fine lineage | Larger metadata and higher complexity |
| Incremental update / changelog | Small updates with before/after records and invertible math | Must handle deletes, key moves, retries, duplicates, and non-invertible ops |
| Fingerprint + artifact caching | Deterministic stages with versioned inputs and params | Cache invalidation and storage lifecycle management |

**Prioritize correctness over minimal rerun scope.** Whenever you cannot prove an output is independent of a change, recompute a broader scope. Only after building reliable lineage and measuring actual runtime, CPU, and I/O should you narrow from stages to partitions and read sets.

### Determinism and Reproducibility

For `fingerprint`s to be meaningful, identical inputs and configurations must yield contract-equivalent outputs. Common obstacles to reproducibility include:

- `Instant.now()`, unseeded randomness, or external APIs returning unversioned changing answers;
- parallel processing mutating shared non-thread-safe accumulators;
- relying on `HashMap` iteration order for report output order without a contract;
- floating-point sums sensitive to addition order, rounding modes, or locales;
- unrecorded changes to timezones, schemas, or parsing rules.

With the Java Stream API, prefer side-effect-free `map`/`filter` steps; use `groupingBy` or `toMap` with explicit merge functions, and never mutate a shared `HashMap` inside `parallelStream().forEach(...)`. Sort outputs explicitly whenever downstream depends on order.

## 11. Verifying Soundness and Precision of Reruns

A scheduler must demonstrate two properties:

- **Soundness (no missed updates):** every output potentially affected by a change is invalidated or proven still valid.
- **Precision (no wasted work):** outputs proven independent can be safely preserved.

Soundness is mandatory; precision is an optimization goal. Counting skipped tasks alone never proves a plan is correct.

| Test Case | Expected Result |
| --- | --- |
| `prices` changes | Schedules `enrich`, `daily_sales`, `dashboard`; keeps `quality_alert` |
| `validate` code changes | Schedules both revenue and quality-alert branches |
| One change reaches a node via multiple paths | Each affected node is scheduled only once |
| DAG contains a cycle | Rejects topological planning and returns an error |
| Missing upstream node | Returns dependency declaration error instead of running incomplete |
| Stale output file exists while input version changed | Does not reuse output merely because the file exists |
| Updated SKU appears in only two partitions | Narrows scope only if lineage proves partition read sets |
| Record moves from region A to region B | Both A and B update |
| Late event within allowed window | Emits updated version or changelog without silent in-place mutation |
| Task crashes mid-write | Does not publish partial artifact; retries do not double-write sink |

An essential integration test is **comparing incremental/selective reruns against a full recompute** on the same data snapshot. Inject deliberate changes—edits, inserts, deletes, changed join keys, config tweaks, late events—and compare outputs as business sets and values. Any mismatch signals a missing dependency edge or broken update logic.

### Production Observability

Log counts of dirty nodes/partitions, executed tasks, cache hits, upstream wait times, retry errors, re-read data volume, and final artifact versions. Whenever a stage is **skipped**, you should be able to trace why: matching fingerprint, retained artifact version, and evaluated dependency edges.

## 12. Applying This to a Production Pipeline

1. List datasets, stages, and intermediate artifacts passed across normalize, filter, transform, group, join, aggregate, and sink steps.
2. Draw `producer → consumer` edges; include configs, reference tables, schemas, and time state that can affect outputs.
3. Verify acyclicity for steps requiring topological sorting; identify independent branches.
4. Assign stable identifiers to artifacts, partitions, and versions; persist lineage on every successful run.
5. On change, compute downstream closure; topologically schedule tasks; reuse valid artifacts from unchanged upstream nodes.
6. Run and validate outputs, publishing only when complete; support retries and recovery.
7. If cost is high, add partition/key/window lineage and verify equivalence against full recompute before optimizing further.

## 13. Practice Exercise

Design a dependency map for the following order-processing pipeline:

```text
orders.csv -> normalize -> valid_orders -> join_catalog
                                   |             |
                                   v             v
                            data_quality     revenue_by_day_region
                                                     |
                                                     v
                                                 dashboard

catalog.csv --------------------------------> join_catalog
exchange_rates.csv -------------------------> revenue_by_day_region
```

Suppose `catalog.csv` updates the price of SKU `P42`; only two order partitions (Nov 27 and Nov 28) use this SKU, while `exchange_rates.csv` stays unchanged. Do the following:

1. Draw the DAG containing sources, stages, `data_quality`, revenue summary, and dashboard.
2. Identify which stages must rerun at stage granularity. Explain why `data_quality` can remain untouched.
3. Propose a partition/`sku` lineage map to avoid recomputing all history. State what condition would make restricting to two partitions unsafe.
4. Write `Set<String> affected` and use `Deque<String>` to compute downstream closure; topologically sort the plan.
5. Design metadata to record which catalog and exchange-rate versions produced `revenue_by_day_region@2026-11-28/HCM`.
6. Simulate a failure while writing the dashboard and a record corrected from `HN` to `HCM`; specify retry, commit, and group-update policies.
7. Pick a small dataset, run both full recompute and selective rerun, and prove final results match.

**Pass criteria:** the map includes every edge affecting outputs; the rerun plan misses no downstream branch; valid upstream artifacts are reused; execution order is sound; and every skip/rerun decision traces back to data, code, and config versions.

## Key Takeaways

**A dependency map is the foundation for rerunning only affected parts, not merely a flowchart of run order.** In DATA_PROCESSING, each output must explicitly link to the data, stages, and versions that built it. Use DAGs for downstream closure and topological ordering; use lineage, fingerprints, and snapshots/partitions to narrow scope; and pair consistent commits, checkpoints, and full-recompute comparisons to maintain correctness across failures, retries, late events, and distributed execution.
