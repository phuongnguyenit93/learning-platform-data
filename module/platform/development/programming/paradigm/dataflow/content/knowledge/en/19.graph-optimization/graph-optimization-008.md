# Memoizing Intermediate Results and Choosing Storage Points

## Learning Objectives

After this lesson, learners can:

- Explain why a graph runtime stores or memoizes intermediate results to avoid recomputation.
- Distinguish memoization, caching, materialization, and durable checkpoints.
- Identify suitable nodes to store based on compute cost, consumer count, output size, and change frequency.
- Choose storage points on a DAG to reuse shared computation across multiple branches.
- Estimate trade-offs among recomputation cost, write/read I/O, memory, and recovery time.
- Design cache keys, dependency versions, and invalidation to prevent stale results.
- Manage intermediate data lifecycles via liveness, eviction, TTL, spill, and storage tiers.
- Choose checkpoint boundaries for stateful graphs and distributed pipelines.
- Implement a Java 17 example that memoizes nodes by dependency version.

In **Dataflow Programming**, a node often produces intermediate data reusable by multiple downstream nodes. If the runtime discards the result as soon as one consumer finishes reading, other consumers may have to rerun the entire upstream computation. Conversely, retaining every result indefinitely causes memory and storage to grow uncontrollably.

Graph optimization must therefore answer two questions: **which results should be retained for reuse, and where should storage points be placed to balance recomputation cost against storage cost?** The answer depends on graph structure, reuse counts, data size, dependency stability, and failure recovery requirements.

This lesson distinguishes three related mechanisms:

- **Memoization/cache:** storing computation results so subsequent calls can reuse them.
- **Materialization:** actively computing and persisting intermediate data at a graph node or boundary for downstream reads.
- **Checkpoint:** saving a consistent, recoverable state after failure; typically includes state, source positions, and potentially in-flight data.

All three may share storage backends or serialization techniques, yet their goals and correctness guarantees differ. A cache can be evicted and recomputed; a completed checkpoint must uphold the system's recovery contract.

## 1. Why Store Intermediate Results?

Consider an order analytics pipeline:

```mermaid
flowchart TD
    RAW["Raw orders"] --> PARSE["Parse and validate"]
    PARSE --> NORMAL["Normalize records"]
    NORMAL --> ENRICH["Enrich with customer data"]
    ENRICH --> SALES["Sales by region"]
    ENRICH --> RISK["Risk score"]
    ENRICH --> EXPORT["Export detail"]
```

`Normalize records` and `Enrich with customer data` feed three downstream branches. If each branch reruns the upstream steps independently, the same record can be parsed, normalized, and enriched three times.

Suppose:

- Parse and validate takes 8 ms per batch.
- Normalize takes 20 ms.
- Enrich takes 70 ms due to customer data lookups.
- Each downstream branch takes 10 ms.

If all three branches recompute the shared prefix, approximate cost is:

\[
3\times(8+20+70+10)=324\text{ ms}
\]

If the shared prefix runs once and `Enrich` results are stored for the three consumers, approximate cost is:

\[
(8+20+70)+3\times10+C_{store/read}
\]

When write and read overhead is lower than saved computation, materialization pays off. When intermediate data is huge or there is only a single consumer, persisting results can cost more than recomputing.

### 1.1. Shared Subgraphs

A dependency graph has a shared subgraph when multiple downstream nodes depend on the same upstream node or subgraph. This is a natural candidate for memoization/materialization.

Indicators:

- A node has multiple consumers.
- Multiple paths lead from that node to outputs.
- Upstream computation is heavy on CPU, I/O, or external service calls.
- Results change less frequently than they are read.
- Multiple queries or runs share the same input/version.

However, high fan-out alone does not automatically justify storing. If output is massive, each consumer reads only a small slice, or cache hit rates are low, materialization cost can exceed the benefit.

### 1.2. Recompute or Reuse?

For each node, the runtime can:

1. Recompute on consumer demand.
2. Compute once and hold the result in memory.
3. Write the result to local disk or shared storage.
4. Persist durable state/checkpoints for failure recovery.

This choice does not have to be uniform across the graph. Cheap nodes can recompute; expensive shared nodes can cache; stateful nodes at recovery boundaries may require checkpoints.

## 2. Comparing Memoization, Cache, Materialization, and Checkpoint

| Mechanism | Primary goal | Storage scope | Can it be dropped and recomputed? | Consistency requirement |
| --- | --- | --- | --- | --- |
| Memoization | Avoid repeating identical calls for identical inputs | Results keyed by cache key | Yes, if inputs remain accessible | Key must fully represent inputs |
| Cache | Speed up repeated reads of data/results | Memory, local disk, or distributed cache | Usually yes | Invalidation/TTL/versioning must be accurate |
| Materialization | Create an intermediate data point for multiple consumers | Dataset/view/node output | Possibly, if source and computation remain available | Consumers must read consistent snapshots/versions |
| Checkpoint | Recover a graph after failure | Operator state, source offsets, channel state, and metadata | Never drop completed checkpoints arbitrarily | Must be a consistent snapshot per runtime contract |

### 2.1. Memoization

Memoization stores a computation's result based on its inputs. When the same computation is invoked again with the same inputs, the runtime returns the stored result.

Example:

\[
f(x)=expensiveTransform(x)
\]

If the same `x` recurs frequently and `f` is pure, the runtime stores the input/output pair and reuses it next time `x` appears.

Memoization works well when:

- The function is deterministic: identical inputs yield identical outputs.
- Inputs repeat often enough.
- The cache key omits no factor affecting the result.
- Results can be stored at reasonable cost.

If a function reads the current time, random values, environment variables, or external services without including them in the key, memoization can return stale, wrong results.

### 2.2. Cache

A cache is a temporary layer to reduce latency or load on data sources. Caches may hold node results, lookup tables, metadata, or deserialized objects.

Caches typically use policies:

- TTL: time-based expiration.
- LRU: evict least recently used entries.
- LFU: evict least frequently used entries.
- Size-aware: prioritize entries with high benefit per byte.
- Explicit invalidation: remove when dependencies change.

TTL and eviction are capacity-management policies, not proof that data remains valid for business logic. If correctness requires exact versions, verify version/dependencies even before TTL expires.

### 2.3. Materialization

Materialization proactively computes a node and persists its output at a boundary. Downstream consumers read from the materialized result instead of pulling upstream recomputation again.

Examples:

- Persisting a normalized table after parsing and validation.
- Persisting daily aggregates read by multiple dashboards.
- Storing expensive embeddings or feature vectors used by multiple models.
- Writing an intermediate dataset to object storage between two batch stages.

Materialization can live in memory, local disk, distributed cache, databases, or object storage. Choose placement based on size, lifetime, consumer count, durability needs, and accessibility.

### 2.4. Checkpoint

Checkpoints capture a recovery point of computation. For streaming/stateful graphs, a checkpoint may contain:

- State of each operator/subtask.
- Source offsets/splits/cursors.
- Channel state if the checkpoint mode persists in-flight data.
- Sink transaction metadata.
- Metadata linking state handles to the same checkpoint ID.

A checkpoint is not merely a cached output. It must ensure saved components form a consistent state so the graph resumes cleanly upon restore.

## 3. Placing Materialization Points on a DAG

A materialization point is a node where the runtime decides to persist output so consumers can reread it. Placement optimizes between avoided computation and write/read overhead.

### 3.1. Storing at a Shared Expensive Prefix

In the earlier graph, `Enrich` is costly and feeds multiple consumers. Storing `Enrich` output avoids three customer lookup passes.

```mermaid
flowchart TD
    RAW["Raw orders"] --> PARSE["Parse"]
    PARSE --> NORMAL["Normalize"]
    NORMAL --> ENRICH["Enrich"]
    ENRICH --> MAT[("Materialized result")]
    MAT --> SALES["Sales report"]
    MAT --> RISK["Risk score"]
    MAT --> EXPORT["Export"]
```

A strong storage point usually sits after shared computation and right before the graph fans out into multiple branches reusing the same output.

### 3.2. Storing After Branches Converge

If multiple branches combine to produce an expensive aggregated result, materializing after the convergence point lets multiple final consumers share one combined dataset.

For instance, customer enrichment and product enrichment join to form a unified dataset. If several reports query that post-join dataset, storing after the join makes sense.

However, if a consumer needs data from only one branch, storing after the join forces unused branches to run too. In that case, storing individual branches or a shared prefix fits better.

### 3.3. Avoid Storing Too Early or Too Often

Persisting output after every operator creates excessive intermediate copies:

- Wastes storage and serialization.
- Increases write amplification.
- Creates many cache entries needing invalidation.
- Complicates pipeline coordination and recovery.
- Retains data never reread by consumers.

Materialize only when there is measurable gain or an explicit operational boundary such as stage isolation, auditing, replay, or recovery.

### 3.4. Fan-Out and Reuse Count

Consumer count matters. With high fan-out, one compute and one write can serve many branches. Still, count consumers actually reading the node, not just graph edges.

Example:

| Node | Expected consumers | Compute cost | Output size | Assessment |
| --- | ---: | ---: | ---: | --- |
| Parse small header | 2 | Low | Very small | Can recompute |
| Normalize full dataset | 4 | Medium | Large | Benchmark memory/disk |
| Enrich customer profile | 3 | High | Medium | Materialization candidate |
| Format final CSV | 1 | Low | Large | Usually write straight to sink |

### 3.5. Partitioned Materialization

You do not always need to materialize a node's entire output. Store by partition, key range, time window, or shard so consumers read only what they need.

Benefits:

- Reduces reread volume.
- Enables recomputing only changed partitions.
- Avoids oversized cache entries.
- Enables parallel per-partition processing.

In return, the runtime needs metadata tracking which partitions are materialized, per-partition versions, and how they assemble into a logical snapshot.

## 4. Cost Model: Store or Recompute?

Let:

- `C_compute`: cost to compute the node from scratch.
- `C_write`: cost to serialize and write output.
- `C_read`: cost for one consumer to read/deserialize output.
- `N`: number of consumers or reuses within the timeframe.
- `C_invalidate`: cost of version checks, invalidation, and cache maintenance.
- `C_storage`: cost of retaining data for the required duration.

Without storage, approximate cost is:

\[
C_{recompute}=N\times C_{compute}
\]

With one materialization and repeated reads:

\[
C_{materialize}=C_{compute}+C_{write}+N\times C_{read}+C_{invalidate}+C_{storage}
\]

Materialization pays off when:

\[
C_{materialize}<C_{recompute}
\]

Equivalently, saved computation must exceed total write, read, invalidation, and storage overhead.

### 4.1. Quantitative Example

Suppose an enrichment node takes 80 seconds, writing output takes 5 seconds, each read takes 2 seconds, metadata/invalidation costs 1 second, and there are 4 consumers:

\[
C_{recompute}=4\times80=320\text{ s}
\]

\[
C_{materialize}=80+5+4\times2+1=94\text{ s}
\]

Under these assumptions, materialization saves roughly 226 seconds of computation.

With only one consumer:

\[
C_{materialize}=80+5+2+1=88\text{ s}
\]

Direct execution costs only 80 seconds, so writing output offers no benefit unless durability or future reuse is needed.

### 4.2. Expected Reuse

Consumers might not read results on every run. Let `p` be the probability a computation is reused and `N` the expected consumer count. Use expected cost instead of assuming every consumer always reads.

If cache hit rate is low, a node may not be worth storing despite high compute cost. Track hit rates, bytes read, compute time avoided, and evictions to validate real benefit.

### 4.3. Output Size and I/O Speed

An expensive node producing massive output may not fit in local memory caches. Account for:

- Bytes produced vs. bytes actually read by consumers.
- Compression ratios and compression/decompression CPU.
- Serialization formats and schema evolution.
- Storage throughput and latency.
- Replica count required.
- Network cost if consumers run on other workers.

If consumers need only a small aggregate, store the aggregate instead of the entire intermediate dataset.

## 5. Selecting Nodes from Graph Structure

A practical heuristic prioritizes nodes with high compute cost, multiple consumers, and moderate output size.

Rank candidates by:

1. **Recompute cost:** time/CPU/I/O to recompute.
2. **Reuse count:** expected consumers and read frequency.
3. **Fan-out/reconvergence:** node sits before multiple branches or after convergence.
4. **Output size:** bytes to retain and transfer.
5. **Dependency volatility:** how often inputs change.
6. **Invalidation radius:** how many nodes or partitions must refresh when an input changes.
7. **Recovery value:** whether storing sharply cuts recovery time.
8. **Durability need:** needed only within a run or across restarts?

### 5.1. Storage Point Before Fan-Out

If an expensive node feeds multiple independent branches, storing right after that node eliminates duplicated computation.

### 5.2. Storage Point Before an Expensive Step

If a downstream step is very expensive and may fail/retry independently, storing its prepared input lets retries resume without rerunning all upstream steps.

### 5.3. Storage Point After an Expensive Step

Once an expensive step completes and multiple consumers use its output, persisting output avoids rerunning that step. In batch pipelines, this is often a natural stage boundary.

### 5.4. Storage Points by Failure Domain

If a stage runs on a worker risking local disk or ephemeral memory loss, local caching cannot recover from losing that worker. To survive that failure domain, persist output to storage with appropriate durability or ensure recomputability from durable sources.

Do not turn every cache into a checkpoint. Match durability to failure impact:

- Memory cache: if lost, recompute.
- Local disk cache: may vanish when workers/containers are replaced.
- Shared durable materialization: other workers/consumers can reread.
- Checkpoint: restores computation state to a consistent recovery point.

## 6. Cache Keys, Dependency Versions, and Invalidation

A cache is correct only if its key captures every factor influencing the output.

### 6.1. Cache Keys

A cache key may include:

- Node/operator identity and logic version.
- Input identity or content hash.
- Dependency versions.
- Schema version.
- Tenant/partition/window if output depends on scope.
- Configuration parameters affecting computation.
- Runtime options that can alter output.

Example:

```text
cacheKey = hash(
  operatorVersion,
  inputPartitionId,
  inputContentHash,
  schemaVersion,
  normalizationConfigVersion
)
```

Omitting `normalizationConfigVersion` allows rule changes to serve old cached results for new logic.

### 6.2. Dependency Versions

In a DAG, a derived node can record direct dependency versions at compute time:

```text
Subtotal = f(UnitPrice@v8, Quantity@v4)
Tax      = g(Taxable@v12, TaxRate@v2)
```

When a dependency changes version, dependent cache entries become stale. The runtime can:

- Eagerly invalidate all descendants.
- Check dependency versions on consumer reads (lazy validation).
- Combine both to minimize metadata traversal while preventing stale reads.

### 6.3. Graph-Based Invalidation

When a source changes, the runtime follows reverse dependencies to mark affected nodes. Only entries reachable from the changed source are invalidated or recomputed.

If multiple sources change in the same transaction, union the affected sets so each node updates once on the final snapshot.

### 6.4. Hidden Dependencies

Derived functions can read environment variables, current time, random values, files, or external services without declaring them as dependencies. Cache keys lacking these factors fail to reflect true inputs.

To avoid stale caches:

- Turn all output-affecting configuration into versioned dependencies.
- Record external dataset snapshots/versions.
- For nondeterministic computations, either skip memoization or pass explicit seeds/versions.
- Never rely on TTL alone for correctness.

### 6.5. Schema and Code Versions

Caches created by an older operator version may be incompatible with newer schemas or semantics. Include operator/schema versions in cache keys or provide explicit migration. If compatibility cannot be proven, invalidate old caches and recompute.

## 7. Memory Management and Intermediate Data Lifecycles

Retaining intermediate results reduces computation yet increases memory pressure. The runtime must know which data still has consumers and when it can be freed.

### 7.1. Liveness and Last Use

An intermediate value is live from creation until its last planned consumer reads it. After last use, memory can be released unless cached for future reuse.

```mermaid
flowchart TD
    CREATE["Create intermediate value"] --> USE1["Consumer A reads"]
    USE1 --> USE2["Consumer B reads"]
    USE2 --> LAST["Last planned consumer"]
    LAST --> RELEASE["Release memory"]
```

Liveness analysis helps compilers/runtimes lower peak memory by releasing values once known consumers finish. To cache for future queries, treat the cache as a long-lived consumer with dedicated budgets and eviction.

### 7.2. Peak Memory

Peak memory is not just total cache size. Parallel branches can keep multiple intermediates live simultaneously:

\[
M_{peak}\approx\max_t\sum_{v\in Live(t)}size(v)
\]

where `Live(t)` is the set of intermediates still needed at time `t`. Scheduling influences peak memory: running many branches concurrently keeps more outputs live at once; serializing some branches lowers memory at the cost of latency.

### 7.3. Eviction

When exceeding the memory budget, caches must evict entries:

- LRU fits when recent temporal locality predicts reuse.
- LFU fits when certain entries are read repeatedly.
- Size-aware policies weigh benefit per byte.
- Cost-aware policies prioritize keeping entries expensive to recompute.
- TTL fits data with freshness windows, alongside versioning for correctness.

Do not default blindly to LRU for every workload. A large, rarely read entry that is costly to recompute may be worth keeping over small, cheap entries.

### 7.4. Spill and Storage Tiers

When memory is insufficient, the runtime can spill intermediates to local disk or remote storage:

| Tier | Characteristics | When to use |
| --- | --- | --- |
| Memory | Fast reads, bounded capacity, lost on process crash | Short-term reuse, hot intermediates |
| Local SSD | Larger capacity than RAM, tied to worker lifecycle | Spills, recomputable local caches |
| Shared cache/storage | Readable across workers, incurs network overhead | Cross-worker reuse |
| Durable object/database storage | Higher durability, higher read/write cost and latency | Long-term materialization, recovery artifacts |

If a worker is replaced, local disk can disappear. Never treat local spill/cache as a durable checkpoint if storage lacks durability guarantees.

## 8. Choosing Checkpoint Points in Stateful Graphs

Memoization/materialization mainly optimizes output reuse. Checkpoints add the goal of recovering computation after failure.

### 8.1. Where to Checkpoint?

Strong candidate locations:

- After sources or ingestion boundaries where source positions must be restored.
- After expensive stages whose outputs serve as recovery inputs.
- After stateful operators holding large or costly-to-rebuild state.
- Before very expensive downstream stages so retries need not rerun the whole upstream.
- At stage/batch boundaries where outputs commit and an independent phase begins.

Checkpointing too often raises snapshot and storage overhead. Checkpointing too rarely increases replay work after failures.

### 8.2. Expected Cost Under Failure

Let:

- `C_cp`: cost to create and store a checkpoint.
- `R`: interval between checkpoints.
- `lambda`: average failure rate (expected failures per unit time).
- `C_replay(R)`: work replayed when a failure occurs.

Checkpointing pays off when checkpoint cost plus expected replay cost is lower than running without an equivalent recovery point.

In a simple model with random failures at constant rate `lambda`, fixed checkpoint cost `C`, and uniform work arrival, the near-optimal checkpoint interval is often approximated as:

\[
R_{opt}\approx\sqrt{\frac{2C}{\lambda}}
\]

This is an approximation under simplified model assumptions, not a universal default for every stream processor. Recovery time, restart cost, checkpoint overlap, storage throughput, and failure distributions can shift the optimum.

### 8.3. Checkpointing at Stage Boundaries

In batch graphs, a stage boundary is where a phase's output is durably materialized. If a later stage fails, execution restarts from the nearest boundary instead of rerunning the entire pipeline.

Example:

```mermaid
flowchart LR
    INPUT["Raw input"] --> S1["Parse + normalize"]
    S1 --> CP[("Checkpoint / materialized stage")]
    CP --> S2["Join + aggregate"]
    S2 --> OUT["Final output"]
```

Persisting after Parse + Normalize helps if that stage is expensive and outputs are stable. If outputs regenerate in milliseconds, durable write cost may not be justified.

### 8.4. Checkpointing Stateful Operators

For streaming operators, a checkpoint does not just store final outputs. It persists accumulated state, source offsets, and channel state per mode. For example, a windowed aggregate stores accumulators, timer/window metadata, and matching input positions.

Materializing only window outputs without consistent state and source positions can prevent the runtime from handling late events or resuming mid-window cleanly.

## 9. How Can Checkpoints and Caches Work Together?

Caches can be rebuilt after restore; checkpoints provide a durable recovery point. Several integration patterns exist:

### 9.1. Non-Durable Cache

Checkpoints store authoritative state. After restore, memory caches start empty and warm up as nodes are read. This is simple when caching is purely a performance optimization.

### 9.2. Durable Materialized Intermediates

A stage's output writes to shared storage tagged with a version/snapshot ID. Multiple jobs or branches can reread it. Manage retention and invalidation when upstream snapshots change.

### 9.3. Checkpoint Metadata Referencing Materializations

Checkpoints can store references to materialized artifacts instead of copying all data if artifacts are durable, immutable, and lifecycle-managed. Metadata must bind the exact version and ensure the artifact still exists at restore time.

### 9.4. Never Mix Cache Entries and Recovery State

A cache entry can be evicted anytime under budget pressure. A state handle referenced by a completed checkpoint must never be evicted like an ordinary cache entry. Keep ownership, retention, and cleanup policies strictly separate.

## 10. Java 17: Memoizing Nodes by Dependency Version

The example below models a small DAG computing total price. `SUBTOTAL` depends on `UNIT_PRICE` and `QUANTITY`; `TOTAL` depends on `SUBTOTAL` and `SHIPPING`. Each cache entry stores the versions of its direct dependencies. When a source updates, downstream nodes recompute only when requested by a consumer and a dependency version mismatch is detected.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

public class IntermediateMemoizationDemo {
    record Node(List<String> dependencies, Function<List<Long>, Long> compute) {}
    record CacheEntry(long value, List<Long> dependencyVersions) {}

    private final Map<String, Long> sourceValues = new HashMap<>();
    private final Map<String, Long> sourceVersions = new HashMap<>();
    private final Map<String, Node> nodes = new HashMap<>();
    private final Map<String, CacheEntry> cache = new HashMap<>();
    private final Map<String, Long> nodeVersions = new HashMap<>();
    private final Map<String, Integer> computeCounts = new HashMap<>();
    private long nextVersion = 1;

    public void setSource(String id, long value) {
        Long previous = sourceValues.put(id, value);
        if (previous == null || previous.longValue() != value) {
            sourceVersions.put(id, nextVersion++);
        }
    }

    public void addNode(
        String id,
        List<String> dependencies,
        Function<List<Long>, Long> compute
    ) {
        nodes.put(id, new Node(List.copyOf(dependencies), compute));
    }

    public long evaluate(String id) {
        if (sourceValues.containsKey(id)) {
            return sourceValues.get(id);
        }

        Node node = nodes.get(id);
        if (node == null) {
            throw new IllegalArgumentException("Unknown node: " + id);
        }

        List<Long> inputValues = new ArrayList<>();
        List<Long> inputVersions = new ArrayList<>();
        for (String dependency : node.dependencies()) {
            inputValues.add(evaluate(dependency));
            inputVersions.add(versionOf(dependency));
        }

        CacheEntry cached = cache.get(id);
        if (cached != null && cached.dependencyVersions().equals(inputVersions)) {
            return cached.value();
        }

        long result = node.compute().apply(List.copyOf(inputValues));
        cache.put(id, new CacheEntry(result, List.copyOf(inputVersions)));
        nodeVersions.put(id, nextVersion++);
        computeCounts.merge(id, 1, Integer::sum);
        return result;
    }

    private long versionOf(String id) {
        Long sourceVersion = sourceVersions.get(id);
        if (sourceVersion != null) {
            return sourceVersion;
        }
        Long derivedVersion = nodeVersions.get(id);
        if (derivedVersion == null) {
            throw new IllegalStateException("Dependency has no computed version: " + id);
        }
        return derivedVersion;
    }

    public Map<String, Integer> computeCounts() {
        return Map.copyOf(computeCounts);
    }

    public static void main(String[] args) {
        var graph = new IntermediateMemoizationDemo();
        graph.setSource("UNIT_PRICE", 1_200);
        graph.setSource("QUANTITY", 3);
        graph.setSource("SHIPPING", 500);

        graph.addNode("SUBTOTAL", List.of("UNIT_PRICE", "QUANTITY"),
            values -> Math.multiplyExact(values.get(0), values.get(1)));
        graph.addNode("TOTAL", List.of("SUBTOTAL", "SHIPPING"),
            values -> Math.addExact(values.get(0), values.get(1)));

        System.out.println("Initial total = " + graph.evaluate("TOTAL"));
        System.out.println("Repeated read = " + graph.evaluate("TOTAL"));
        System.out.println("Counts = " + graph.computeCounts());

        graph.setSource("SHIPPING", 700);
        System.out.println("After shipping update = " + graph.evaluate("TOTAL"));
        System.out.println("Counts = " + graph.computeCounts());

        graph.setSource("UNIT_PRICE", 1_500);
        System.out.println("After price update = " + graph.evaluate("TOTAL"));
        System.out.println("Counts = " + graph.computeCounts());
    }
}
```

Run with JDK 17 or later:

```bash
javac IntermediateMemoizationDemo.java
java IntermediateMemoizationDemo
```

Main output:

```text
Initial total = 4100
Repeated read = 4100
Counts = {SUBTOTAL=1, TOTAL=1}
After shipping update = 4300
Counts = {SUBTOTAL=1, TOTAL=2}
After price update = 5200
Counts = {SUBTOTAL=2, TOTAL=3}
```

When `SHIPPING` changes, `SUBTOTAL` remains a cache hit and only `TOTAL` recomputes. When `UNIT_PRICE` changes, `SUBTOTAL` gets a new version; `TOTAL` detects the dependency version change and recomputes.

**Limitations:** This example runs in a single JVM with a static graph, in-memory source versions, and pure computations. It lacks concurrent evaluation, distributed caching, eviction, TTL, durable storage, transactions, and checkpoints. A production runtime must ensure source/version updates and cache entry publication are thread-safe or coordinated by snapshot.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Caching results without config version in key | Serves outputs from old configuration | Include config/schema/operator versions in keys |
| Storing every intermediate node | Increases memory, storage, and write amplification | Store only nodes with reuse or recovery value |
| Not storing shared expensive prefixes | Multiple branches recompute identical work | Consider materializing before fan-out |
| Storing oversized datasets for small consumers | I/O exceeds compute savings | Store needed partitions or aggregates |
| Using TTL instead of invalidation | Stale data served within TTL window | Check dependency versions/snapshots |
| Caching effectful or nondeterministic functions | Reused result diverges from fresh execution | Separate side effects, declare inputs/seeds, or skip caching |
| Evicting state referenced by checkpoints | Checkpoints fail to restore | Separate cache eviction from checkpoint retention |
| Treating local disk cache as durable | Data loss on worker replacement | Use shared durable storage or recompute |
| Checkpointing too frequently | Wastes I/O, CPU, and metadata | Measure checkpoint cost vs. recovery objectives |
| Checkpointing too infrequently | Heavy replay work after failures | Tune interval by cost and failure rate |
| Failing to track cache hits and bytes | No visibility into whether materialization helps | Measure hit rates, avoided compute, read/write bytes |

## 12. Observability and Operational Optimization

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Frequency of result reuse |
| `cache_hit_ratio` | Fraction of accesses served from cache |
| `cache_bytes` | Current cache size |
| `cache_evictions_total` | Number of evicted entries |
| `cache_stale_rejections_total` | Entries rejected due to dependency version |
| `materialization_write_bytes` | Data written at materialization points |
| `materialization_read_bytes` | Data reread downstream |
| `compute_time_avoided` | Estimated compute time saved |
| `intermediate_lifetime` | Duration intermediates remain retained |
| `spill_bytes` | Volume spilled to disk/storage |
| `checkpoint_bytes` | Checkpoint size |
| `checkpoint_duration` | Time to create a checkpoint |
| `recovery_replay_records` | Records/work replayed after restore |

These are suggested metric names; exact names depend on the runtime. Do not put every cache key or entity ID in metric labels if cardinality is high; use logs/traces to inspect individual entries.

### 12.1. Essential Benchmarks

- No cache vs. memory cache.
- Local cache vs. shared storage.
- One consumer vs. multiple consumers.
- Small output vs. large output.
- High hit rate vs. low hit rate.
- Frequently changing dependencies vs. stable ones.
- Warm cache vs. cold start.
- Worker restart losing local cache.
- Varying checkpoint intervals and simulated failures/replays.
- Materializing full dataset vs. per partition.

Measure computation time, serialization, writes/reads, network, peak memory, evictions, and restores. Measuring only cache-hit latency ignores cache creation and invalidation costs.

## 13. Process for Selecting Storage Points

1. **Draw the dependency graph:** locate shared subgraphs, fan-outs, convergence points, and stateful operators.
2. **Measure node costs:** CPU, I/O, external calls, latency, and output size.
3. **Estimate reuse:** actual consumers, read frequency, and expected hit rate.
4. **Assess freshness:** how often inputs, configs, or schemas change.
5. **Choose mechanism:** memoization for pure functions; cache for temporary reuse; materialization for data boundaries; checkpoints for recovery.
6. **Choose placement:** before fan-out, after expensive compute, before retry-prone stages, or at stateful boundaries.
7. **Choose granularity:** whole graph, node, partition, key range, or window.
8. **Choose storage tier:** memory, local disk, shared cache, or durable storage.
9. **Design invalidation:** dependency versions, content hashes, schema/config versions, and hidden inputs.
10. **Set budgets/retention:** liveness, eviction, spill, TTL, and checkpoint retention.
11. **Measure benefit:** cache hits, avoided compute, bytes, peak memory, and recovery time.
12. **Verify correctness:** compare cached/materialized outputs against full recomputation on the same snapshot and test failure restores.

## 14. Practice Exercises

### Exercise 1: Selecting a Node to Materialize

A graph has:

```text
Raw -> Parse -> Normalize -> Enrich
                                  |-> Sales report
                                  |-> Risk model
                                  |-> Export
```

`Enrich` takes 70 seconds, each downstream branch takes 10 seconds, and there are three consumers.

1. Which node is the best materialization candidate?
2. Why would storing before `Enrich` save less than storing after `Enrich`?
3. Name two cases where storing after `Enrich` stops being beneficial.

### Exercise 2: Cost Calculation

A node takes 60 seconds to compute. Writing output takes 4 seconds, each consumer read takes 1 second, and invalidation/metadata takes 2 seconds. There are 5 consumers.

1. Compute total cost if recomputed for each consumer.
2. Compute total cost if materialized once.
3. How many seconds does materialization save under these assumptions?

### Exercise 3: Cache Keys and Hidden Dependencies

A node normalizes data based on input records and a mapping config file. The cache key currently contains only the input content hash.

1. What happens if the mapping file changes?
2. What must be added to the cache key?
3. Why does a long TTL fail to solve the problem properly?

### Exercise 4: Memory Liveness

A 2 GB intermediate is used by two consumers at times 1 and 3. The first consumer finishes at time 2.

1. When can the runtime release the intermediate if both consumers are known ahead of time?
2. If the cache wants to retain the result for future queries, what policy is needed?
3. Why can running both branches concurrently raise peak memory?

### Exercise 5: Choosing Storage Tiers

Pick the appropriate tier:

1. Small result reread continuously within a few seconds.
2. Intermediate dataset shared across workers that can be recomputed.
3. Batch artifact that must survive deployments and be read by other jobs.
4. Streaming operator state that must recover alongside source offsets after failure.

### Exercise 6: Checkpoint Interval

Creating a checkpoint takes 20 seconds. Average failure rate is 1 failure every 10 hours. Using the simple model:

\[
R_{opt}\approx\sqrt{\frac{2C}{\lambda}}
\]

1. Convert units and estimate the near-optimal interval.
2. State two assumptions making the formula only an estimate.
3. If checkpoint storage becomes twice as slow, how does the model's optimal interval change?

### Exercise 7: Cache or Checkpoint?

A node computes feature vectors from normalized data. Feature vectors are used by three models within the same job. Later, a worker may restart.

1. Which mechanism prevents the three models from recomputing feature vectors?
2. Which mechanism recovers job state after a restart?
3. Under what conditions can feature vectors be stored in shared durable storage with checkpoints holding only a reference?

### Reference Answers

- **Exercise 1:** `Enrich` is the best candidate due to high cost and three consumers. Storing before `Enrich` still runs `Enrich` in every branch needing enriched output. Storing after `Enrich` avoids three runs. It is not beneficial if only one consumer reads, output is huge, dependencies change constantly, or write/read exceeds compute saved.
- **Exercise 2:** Recompute = 5 × 60 = 300 seconds. Materialize = 60 + 4 + 5 × 1 + 2 = 71 seconds. Saves roughly 229 seconds.
- **Exercise 3:** Old caches still hit even though mapping changed, yielding wrong output. Add mapping content hash/version, plus schema/operator version if relevant. TTL only bounds maximum staleness duration by configuration; it does not ensure correctness right after a change.
- **Exercise 4:** If both consumers are known, memory can be freed after the last read at time 3. To reuse beyond the current graph, use a cache budget and eviction such as LRU/LFU/cost-aware. Running both branches concurrently can keep multiple large intermediates live in memory simultaneously.
- **Exercise 5:** (1) Memory cache; (2) Recomputable shared cache/storage; (3) Durable object/database storage; (4) Checkpoint storage with consistent source positions and operator state.
- **Exercise 6:** `C` = 20 seconds; `lambda` = 1/36000 per second. `R ≈ sqrt(40 × 36000) = sqrt(1,440,000) ≈ 1,200` seconds, or about 20 minutes. The formula assumes random failures at a steady rate and fixed checkpoint cost; it ignores or simplifies recovery/restart cost and checkpoint overlap. If `C` doubles, the model's interval grows by `sqrt(2)` to roughly `20 × sqrt(2) ≈ 28.3` minutes.
- **Exercise 7:** Memoizing/materializing feature vectors lets the three models share results within the job. Checkpoints persist job state, source positions, and recovery metadata. A shared durable artifact can be referenced if immutable, durably committed, tagged with version/snapshot ID in the checkpoint, and protected by retention so it still exists on restore.

## Summary

Storing intermediate results helps graphs avoid recomputing shared subgraphs, yet each storage point consumes memory, I/O, and invalidation overhead. Memoization suits pure computations with complete cache keys; materialization suits costly outputs shared by multiple consumers; checkpoints protect consistent recovery points for stateful graphs. Prioritize nodes with high recompute cost, substantial actual reuse, and reasonable output size—typically after shared computation or at stage boundaries. Bind caches to dependency versions, schemas, and configurations; manage memory via liveness/eviction; keep checkpoint retention separate from cache eviction. Measure avoided compute, hit rates, bytes, peak memory, and recovery times to confirm storage points genuinely improve the system.
