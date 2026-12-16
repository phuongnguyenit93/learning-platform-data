# Trading Memory for Storing Results Against Recomputation Cost

In a dataflow graph, many nodes produce intermediate results consumed by downstream nodes. The runtime can retain those results in memory or storage for reuse, or discard them and recompute them when needed. Both choices carry costs:

- **Storing results (materialization/caching):** consumes RAM, disk, or remote storage, yet avoids re-running computations.
- **Recomputing (recomputation):** reduces the volume of stored results, yet consumes CPU, I/O, network, and time whenever values are needed.

This is not simply a choice between fast and slow. Retaining too many results increases garbage collection, checkpoint sizes, cache evictions, and memory pressure across the entire pipeline. Recomputing too often increases load on sources, repeats expensive queries, and makes multiple consumers wait on the same computation.

The **memory-vs-computation trade-off** is deciding which results to keep, at which storage tier, for how long, and when to recompute. Good decisions rest on the cost to generate results, reuse frequency, state size, input volatility, and resource budgets.

This lesson belongs to the **Incremental Computation** chapter of the DATAFLOW_PROGRAMMING module. The focus is on modeling storage vs. recomputation costs in dependency graphs, managing caches by version and memory budget, selecting eviction/retention policies, using multi-tier storage, and preventing stale results when inputs change.

## 1. Why Choose Between Storing and Recomputing?

Consider a transaction analytics pipeline:

~~~mermaid
flowchart LR
    S["Raw events"] --> N["Normalize"]
    N --> A["Aggregate by account"]
    A --> R["Revenue report"]
    A --> F["Fraud features"]
    A --> D["Dashboard"]
~~~

Nodes `Normalize` and `Aggregate` may be CPU-intensive or read large datasets. Meanwhile, `Aggregate`'s result is read by three downstream branches.

The runtime has two options:

1. Compute `Aggregate` once and retain the result for Revenue report, Fraud features, and Dashboard to read together.
2. Do not retain the result; each branch re-runs the upstream steps when needed.

The first option uses more memory but cuts duplicate work. The second saves long-lived memory yet increases CPU/I/O and can cause branches to re-read sources concurrently.

If a result is large and used only once, materialization can be wasteful. If a result is small, expensive to compute, and reused by multiple consumers, caching is usually beneficial.

## 2. Distinguishing Cache, Materialized Results, and Business State

These three data categories do not share the same eviction rules.

| Category | Purpose | Can delete and recompute? | Example |
|---|---|---|---|
| **Cache** | Speed up access to reproducible results | Usually yes, if sources remain available and computation is deterministic | Query results, normalized lookups |
| **Materialized result** | Store intermediate or final outputs for multiple consumers | Possible, though recomputation cost and time must be weighed | Daily aggregates, feature tables |
| **Business state** | Hold information required for computation correctness | Cannot be arbitrarily evicted | Dedup keys within retry horizon, committed balances |

Caches can be evicted and recomputed on miss. Materialized results typically have clearer lifecycles and freshness contracts and may reside on disk or in databases. Business state is part of processing semantics. Deleting it can corrupt results even if code can re-run.

For example, a dashboard's total revenue cache can be rebuilt from the event log. However, payment event deduplication state must be retained long enough to prevent retries from creating duplicate transactions. Never apply LRU uniformly to both.

## 3. Basic Cost Model

Let:
- C_compute: cost of computing a result.
- C_write: cost of writing the result to cache/storage.
- C_read: cost of reading it back once.
- C_memory: opportunity cost of capacity occupied while retained.
- C_invalidate: cost of updating or evicting the result when inputs change.
- K: number of times the result is used within a time period.

If always recomputing:

~~~text
Cost_recompute = K * C_compute
~~~

If computing once and storing for reuse:

~~~text
Cost_materialize =
    C_compute
  + C_write
  + K * C_read
  + C_memory
  + C_invalidate
~~~

Storing results pays off when total materialization cost is lower than recomputation cost over the same period. Rewritten as an intuitive condition:

~~~text
(K - 1) * C_compute
    > C_write + K * C_read + C_memory + C_invalidate
~~~

This is an estimation model, not an exact monetary formula. `C_memory` can include indirect impacts such as evicting other caches, GC pauses, larger checkpoints, or reducing concurrent worker capacity.

### Example

An aggregation takes 4 seconds. Its result is used by three consumers; each cache read takes 0.05 seconds. Suppose writing cache takes 0.1 seconds and the measured holding cost over the period is 0.3 seconds:

~~~text
Recompute:
  3 * 4.0 = 12.0 seconds

Materialize:
  4.0 + 0.1 + (3 * 0.05) + 0.3
  = 4.55 seconds
~~~

Under these assumptions, materialization substantially reduces processing time. If the result is used only once or inputs change so rapidly that cache is invalidated after every use, the benefit can vanish.

## 4. Recomputation Cost Is Not Just CPU

A computation can consume several types of resources:

- CPU to parse, join, sort, aggregate, or transform.
- I/O to read files, databases, or object storage.
- Network to fetch data from other services or partitions.
- Temporary memory during computation.
- Threads/workers and execution slots.
- Wait time on dependencies, locks, or connection pools.
- Startup overhead for models, query plans, or runtime contexts.

If a node reads 100 GB of data and produces a 20 MB result table, keeping 20 MB is usually cheaper than re-reading and recomputing 100 GB repeatedly. Conversely, if the result is 5 GB and the formula is a trivial addition over data already in RAM, retaining the whole result may not be worthwhile.

Measure actual durations and resource consumption. Never infer costs solely from line counts or visible operations.

## 5. Result Size and Memory Footprint

Payload size rarely equals the RAM occupied by objects. On the JVM, object headers, references, alignment, collection indexes, and allocator overhead expand memory footprint.

An initial estimate:

~~~text
retainedMemory ≈
    payloadBytes
  + objectOverhead
  + collectionIndex
  + references
  + cacheMetadata
~~~

With N entries averaging B payload bytes and H overhead bytes each:

~~~text
memory ≈ N * (B + H) + indexBytes + metadataBytes
~~~

For example, a cache with 1 million entries averaging 100 payload bytes and 80 overhead bytes:

~~~text
1.000.000 * (100 + 80) = 180.000.000 bytes
                         ≈ 171.7 MiB
~~~

This remains an estimate. Measure with heap profilers or runtime tools using representative data, especially when key/value sizes are skewed. Use P95/P99 to budget for large entries rather than relying solely on averages.

Peak memory also matters: during recomputation, the old result may still remain in cache while the new result is being constructed. Snapshots or serialization can allocate additional temporary copies.

## 6. Reuse via Fan-Out and Common Subexpressions

A node with many downstream consumers is often a strong candidate for materialization if:
- Computation is expensive.
- Results are not overly large.
- Multiple consumers need the same version.
- Inputs do not change too frequently.
- Results can be read concurrently safely.

~~~mermaid
flowchart TD
    I["Shared inputs"] --> X["Expensive transform"]
    X --> C["Materialized result"]
    C --> A["Consumer A"]
    C --> B["Consumer B"]
    C --> D["Consumer C"]
~~~

If three branches perform the same normalization step, the runtime can apply common subexpression elimination: identifying shared computations and sharing their results.

However, sharing results requires specifying:
- Which inputs and configurations the cache key represents.
- Whether consumers share schema and precision requirements.
- Whether immutable results can be shared directly or require copying.
- Which version is being read.
- Which consumers need fresh results when inputs change.

If each consumer demands a different version or different filter predicate, forcing them into one cache can bloat storage or serve wrong results.

## 7. Versioned Caches to Avoid Serving Stale Results

A result is reusable only while dependencies stay at the versions used to compute it.

For example:
1. Aggregate is computed from source version 10.
2. Consumer A reads cached version 10.
3. Source updates to version 11.
4. Consumer B requests the latest result.

If the cache stores only a value without tracking source versions, the system may return version 10 as if it were current.

A cache entry should carry metadata such as:

~~~text
cacheEntry = {
  value,
  dependencyVersions,
  computedAt,
  schemaVersion,
  sizeBytes
}
~~~

On read, the runtime checks dependency versions. On mismatch, the entry must be invalidated or served only under an explicitly declared stale-while-revalidate mode.

When updates arrive rapidly, invalidations can be coalesced to compute only the newest version. Never allow an older computation finishing late to overwrite a newer cache entry. Check versions/generations before publishing.

## 8. Invalidation Can Negate Materialization Benefits

Materialized results must update when inputs change. Invalidation costs include:
- Finding dependents.
- Marking caches dirty.
- Deleting or writing new revisions.
- Recomputing downstream nodes.
- Notifying consumers.
- Cleaning up old versions and metadata.

If inputs change every 10 ms while computation takes 500 ms, caches get invalidated continuously before consumers can reuse them. In such cases, retaining results long-term can be ineffective.

Alternatives include:
- Batching multiple changes into a single recomputation.
- Using debouncing or microbatches.
- Computing lazily when consumers request values.
- Retaining versioned snapshots so consumers read consistent snapshots.
- Using delta updates if the computation supports them.
- Caching stable branches while recomputing volatile branches.

## 9. Retention Strategies: Eager, Lazy, and Hybrid

| Strategy | Behavior | Advantages | Trade-offs |
|---|---|---|---|
| **Eager materialization** | Computes and retains immediately on input change | Fast consumer reads | May store results nobody reads |
| **Lazy materialization** | Computes only when requested by a consumer | Avoids computing unneeded results | First consumer waits |
| **Hybrid** | Retains hot/expensive nodes, recomputes rarely used ones | Balances memory and CPU | Requires metrics and policies |
| **Periodic snapshot** | Computes/stores on schedule | Useful for reports and recovery | Results lag behind newest inputs |

Eager fits continuous output needs where consumers nearly always read. Lazy fits sparsely accessed branches or rapidly changing inputs. Hybrid is usually most practical in large pipelines because nodes vary widely in fan-out, cost, and size.

## 10. Selecting Which Results to Retain

Candidates can be ranked by signals:

- Access frequency.
- Recomputation cost.
- Retained size.
- Lifetime before invalidation.
- Fan-out or consumer count.
- Backend read latency.
- Reproducibility and determinism.
- SLA criticality.

A simple heuristic prioritizes results with high recomputation cost per retained byte and frequent reuse:

~~~text
reuseValue ≈
    (expectedReuseCount * recomputeCost)
    / retainedBytes
~~~

This metric is not a universal caching algorithm. It ignores invalidation, read latency, bursts, concurrency, and eviction costs. Yet it helps avoid decisions based purely on size or purely on hit count.

For example:
- A 1 MB result taking 2 seconds to compute and reused 100 times is likely worth keeping.
- A 500 MB result taking 5 ms to compute from RAM and used once is usually not worth keeping long-term.
- A small result whose inputs change nonstop may yield low hit rates.
- A large result read simultaneously by many consumers may be worth materializing on disk or remote storage.

## 11. Eviction: Reclaiming Cache When Memory Budget Runs Out

Caches need capacity limits. When exceeding the budget, the runtime can evict entries to make room.

| Policy | Rule | Suitable when | Risk |
|---|---|---|---|
| **LRU** | Evicts least recently accessed entry | Temporal locality | A large scan can push hot cache entries out |
| **LFU** | Evicts least frequently used entry | Stable hot key groups | Historically frequent stale entries linger too long |
| **FIFO** | Evicts earliest inserted entry | Simple policy | Ignores access frequency |
| **TTL** | Evicts expired entries | Caches with freshness windows | TTL does not guarantee memory stays under budget |
| **Size-aware** | Weighs entry size and reuse value | Variable entry sizes | Requires estimating costs and sizes |
| **Segmented/adaptive** | Combines multiple groups or signals | Complex workloads | Higher operational complexity |

Eviction is safe only if entries are reproducible data or durably backed elsewhere. Never use cache eviction policies to discard business state required for correctness.

TTL and capacity also differ:
- TTL specifies how long an entry may be used.
- Capacity specifies total retained size.
- Expired TTL entries might not be physically deleted immediately.
- A cache can fill up before any entry expires.

Both expiry checks and capacity eviction/cleanup are therefore needed. When all entries are valid and the cache is full, the system can refuse caching new entries and recompute on demand rather than forcing every result into memory.

## 12. Multi-Tier Storage: RAM, Disk, and Remote Stores

The choice is not strictly "keep in RAM" or "recompute." Multiple tiers can be used:

~~~mermaid
flowchart TD
    R["Request result"] --> M{"RAM cache hit?"}
    M -->|Yes| O["Return"]
    M -->|No| D{"Local disk hit?"}
    D -->|Yes| O
    D -->|No| S{"Remote materialization exists?"}
    S -->|Yes| O
    S -->|No| C["Recompute from dependencies"]
    C --> W["Optionally materialize"]
    W --> O
~~~

| Tier | Relative latency | Capacity | Main costs |
|---|---|---|---|
| CPU/registers/local working set | Very low | Very small | CPU and locality |
| RAM | Low | Limited | Memory pressure, GC |
| Local SSD/disk | Higher than RAM | Larger | Serialization, I/O, compaction |
| Remote cache/object store | Network-dependent | Potentially large | Network, consistency, request cost |
| Durable database/log | Backend-dependent | Per storage budget | Transactions, retention, operations |
| Recompute | DAG-dependent | No long-term output storage | CPU, I/O, network, and latency |

Storage tiering works well when results are large yet expensive to regenerate. However, serialization/deserialization and network latency can exceed recomputation cost. Benchmark end-to-end rather than measuring raw disk read speed alone.

## 13. Spill-to-Disk and Controlled Materialization

When intermediate results exceed memory budgets, an engine can spill portions to disk:
- Keep hot metadata/indexes in RAM.
- Write infrequently used partitions or blocks to disk.
- Read them back when consumers need them.
- Delete temporary files once all dependents finish or retention expires.

Spilling relieves RAM pressure at the cost of extra I/O and potential latency spikes. Limit disk usage, monitor free space, handle crashes to clean orphaned files, and tag spilled data with matching job/version identifiers.

A result should be materialized only when:
- Consumers are expected to reuse it.
- Write/read cost is lower than recomputing under real workloads.
- Storage has sufficient capacity.
- Versioning and invalidation policies exist.
- Cleanup runs once demand ends.

## 14. Checkpoints Differ from Caches

Checkpoints persist state and progress needed to recover computation after failures. Caches store results for acceleration.

| Criterion | Cache | Checkpoint |
|---|---|---|
| Goal | Reduce recomputation time | Recover exact progress/state |
| Can evict? | Yes, if reproducible | Per recovery contract, not arbitrarily |
| Contents | Derived results, reusable outputs | State, offsets, timers, versions, progress |
| Consistency | Must validate freshness/versions | Must align with input progress and sinks |
| When lost | Recompute if possible | May lose recoverability or require broad replay |

A cache entry can be regenerated from checkpoints and inputs. Conversely, checkpoints must never be treated like disposable caches. When state grows large, checkpoints can use incremental snapshots or optimized backends to reduce write amplification.

## 15. Recomputation Can Be Costly or Unsafe with Side Effects

Recomputation is simple only when operations can be safely re-executed.

Cases requiring caution:
- Calling billing APIs or initiating transactions.
- Sending emails, SMS, or notifications.
- Reading mutable external data without snapshots/versions.
- Using randomness, current clocks, or nondeterministic sources.
- Calling models/services whose results vary over time.
- Writing to databases or emitting events during computation.

If a node that sends emails is recomputed, a cache miss can send duplicate emails. If a query reading a mutating table is recomputed, results can differ even for logically identical requests.

Make computations safer by:
- Separating pure computation from side effects.
- Persisting input snapshots or source versions.
- Using idempotency keys for external operations.
- Writing outputs to transactional outboxes.
- Publishing side effects only after commit.
- Capturing nondeterministic values as versioned inputs.

Never sacrifice correctness to save memory. A cheaper computation that triggers duplicate side effects is a broken design.

## 16. Java 17 Example: Caching Aggregates by Version and Memory Budget

The example below computes total payments by account. The aggregate node retains the result in cache if its estimated size fits within the memory budget. If the budget is 0 or the result is too large, the node returns the result without retaining it; the next call recomputes it.

The cache is tied to `sourceVersion`. When `sourceVersion` changes, the stale result is discarded before computing the new version.

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class MemoryVsRecomputeDemo {
    record Payment(String accountId, long amountMinor) {}

    static final class BudgetedAggregate {
        private final long maxCacheBytes;
        private final long estimatedBytesPerEntry;

        private Map<String, Long> cachedResult;
        private long cachedSourceVersion = Long.MIN_VALUE;
        private long cachedBytes;
        private int computationCount;
        private int cacheHits;

        BudgetedAggregate(long maxCacheBytes,
                          long estimatedBytesPerEntry) {
            if (maxCacheBytes < 0 || estimatedBytesPerEntry <= 0) {
                throw new IllegalArgumentException("Invalid budget");
            }
            this.maxCacheBytes = maxCacheBytes;
            this.estimatedBytesPerEntry = estimatedBytesPerEntry;
        }

        Map<String, Long> get(
                List<Payment> events, long sourceVersion) {
            if (cachedResult != null
                    && cachedSourceVersion == sourceVersion) {
                cacheHits++;
                return cachedResult;
            }

            releaseCachedResult();
            computationCount++;

            Map<String, Long> totals = new LinkedHashMap<>();
            for (Payment event : events) {
                totals.merge(
                        event.accountId(),
                        event.amountMinor(),
                        Math::addExact
                );
            }

            Map<String, Long> immutable =
                    Collections.unmodifiableMap(
                            new LinkedHashMap<>(totals));

            long estimatedBytes = Math.multiplyExact(
                    (long) immutable.size(),
                    estimatedBytesPerEntry
            );

            // Retain result only if within cache budget.
            if (estimatedBytes <= maxCacheBytes) {
                cachedResult = immutable;
                cachedSourceVersion = sourceVersion;
                cachedBytes = estimatedBytes;
            }

            return immutable;
        }

        void invalidate() {
            releaseCachedResult();
        }

        private void releaseCachedResult() {
            cachedResult = null;
            cachedSourceVersion = Long.MIN_VALUE;
            cachedBytes = 0;
        }

        int computationCount() {
            return computationCount;
        }

        int cacheHits() {
            return cacheHits;
        }

        long cachedBytes() {
            return cachedBytes;
        }
    }

    public static void main(String[] args) {
        List<Payment> version1 = List.of(
                new Payment("AC-7", 100_000),
                new Payment("AC-8", 50_000),
                new Payment("AC-7", 25_000)
        );

        // Each entry estimated at 128 bytes; cache budget is 1 KiB.
        BudgetedAggregate cached = new BudgetedAggregate(1_024, 128);

        System.out.println("cached v1 = " + cached.get(version1, 1));
        System.out.println("cached again = " + cached.get(version1, 1));
        System.out.println("cache computations = "
                + cached.computationCount()
                + ", hits = " + cached.cacheHits()
                + ", retained bytes ≈ " + cached.cachedBytes());

        // Zero budget: always recompute, never retain derived result.
        BudgetedAggregate uncached = new BudgetedAggregate(0, 128);
        System.out.println("uncached first = " + uncached.get(version1, 1));
        System.out.println("uncached second = " + uncached.get(version1, 1));
        System.out.println("uncached computations = "
                + uncached.computationCount());

        // Source changes: bump version so old cache is not reused.
        List<Payment> version2 = List.of(
                new Payment("AC-7", 100_000),
                new Payment("AC-8", 50_000),
                new Payment("AC-7", 25_000),
                new Payment("AC-7", 10_000)
        );

        System.out.println("cached v2 = " + cached.get(version2, 2));
        System.out.println("cache computations after update = "
                + cached.computationCount());
    }
}
~~~

Save as **MemoryVsRecomputeDemo.java**, compile with **javac MemoryVsRecomputeDemo.java**, and run **java MemoryVsRecomputeDemo** (Java 17 or higher). Expected output:

~~~text
cached v1 = {AC-7=125000, AC-8=50000}
cached again = {AC-7=125000, AC-8=50000}
cache computations = 1, hits = 1, retained bytes ≈ 256
uncached first = {AC-7=125000, AC-8=50000}
uncached second = {AC-7=125000, AC-8=50000}
uncached computations = 2
cached v2 = {AC-7=135000, AC-8=50000}
cache computations after update = 2
~~~

**How to read the example:**

- With a 1,024-byte budget and 128 bytes estimated per entry, the two-key aggregate occupies roughly 256 cache bytes under the simple model.
- The second read at the same source version hits the cache without re-running aggregation.
- A zero-budget cache still returns accurate results yet recomputes on every call.
- When `sourceVersion` increases from 1 to 2, the old cache version becomes invalid; the node recomputes and stores the new result if within budget.
- Results return as unmodifiable maps so consumers cannot accidentally mutate shared cached data.

**Limitations:** this is an illustrative single-JVM cache lacking LRU, TTL, persistence, concurrent single-flight, distributed invalidation, or exact object footprint measurement. The 128-byte-per-entry estimate is merely a sample parameter. Callers must bump `sourceVersion` whenever underlying data or logic changes; failing to increment versions after input changes can return stale data.

## 17. Sharing Computations Across Multiple Consumers

If multiple consumers simultaneously request the same dirty or uncached node, the runtime might inadvertently compute the same operation multiple times. This is duplicate computation or cache stampede.

A **single-flight** mechanism per node/version allows one in-progress computation to be shared:
1. The first consumer registers the computation for the key/version.
2. Subsequent consumers attach to the same running future/promise.
3. Upon completion, the result is shared or materialized.
4. On failure, consumers receive the error and retry policies apply.

Limit concurrent computations and waiter queues. For high-fan-out nodes, single-flight cuts CPU usage yet can create a bottleneck if all consumers block on one slow calculation. Timeouts, reference-counted cancellation, and consumer priorities can help.

Never share a mutable object among consumers if they could mutate it. Use immutable results, copy-on-write, or clear ownership.

## 18. When to Recompute, Cache, or Materialize?

| Workload characteristic | Typical suitable approach | Rationale |
|---|---|---|
| Small, cheap, rarely reused result | Recompute | Computation costs less than cache management |
| Expensive, small, heavily reused result | Cache in RAM | Cache hits save substantial work |
| Large, expensive, many consumers | Materialize on disk/remote store | Avoids duplicate work without exhausting RAM |
| Rapidly changing inputs | Lazy recompute or coalesce | Avoids computing versions soon invalidated |
| Needs crash recovery | Durable materialization/appropriate checkpoints | RAM cache is insufficient |
| Nondeterministic / side-effecting computation | Persist inputs/outputs or separate side effects | Recomputation may yield different results/effects |
| Single-use result | Streaming pipeline, skip extra materialization | No reuse payoff |
| Downstream needs identical snapshot | Materialize by version/snapshot ID | Preserves cross-consumer consistency |

These are starting guidelines; benchmark under realistic workloads. One pipeline can use RAM caches for small results, disk for large intermediates, and recomputation for cheap steps.

## 19. Monitoring and Tuning Policies

Useful metrics:

| Metric | Meaning | Decision supported |
|---|---|---|
| Cache hit/miss | Reuse level | Is caching actually helping? |
| Recompute count/time | Recomputation cost | Which nodes cost the most? |
| Retained bytes | Cache/materialization footprint | Is memory budget exceeded? |
| Eviction count | Rate entries are evicted | Is budget too small or workload scan-heavy? |
| Invalidation rate | Rate inputs make caches stale | Do caches live long enough to be reused? |
| Materialization write/read latency | Save and load overhead | Is RAM, disk, or recompute cheaper? |
| Spill bytes/IOPS | Secondary storage pressure | Is spilling becoming a bottleneck? |
| Checkpoint size/duration | Durable state persistence cost | Are caches/state slowing recovery? |
| Duplicate computation | Same node/version computed repeatedly | Is single-flight needed? |
| Stale result/version conflict | Cache no longer matches dependencies | Are invalidation/versioning working properly? |

Do not tune budgets by hit rate alone. High hit rates with huge entries can still starve memory. Low hit rates with extremely costly recomputations can still justify keeping selected entries.

Measure p95/p99 latency, GC pauses, memory pressure, disk utilization, and downstream throughput together. Caching can accelerate one node while slowing the whole pipeline due to RAM or I/O contention.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Caching every intermediate result | Memory and checkpoints bloat | Select nodes by cost, size, and reuse |
| Recomputing everything | CPU/I/O and latency rise | Materialize costly, reused results |
| Unversioned caches | Serves stale results | Dependency versions and invalidation |
| Using TTL instead of capacity limits | Cache still fills up before expiration | Memory budgets + eviction |
| Evicting business state like cache | Loses correctness on retry/replay | Separate cache from durable state |
| Sizing solely by payload bytes | Heap overflows due to object overhead | Measure retained heap and peak memory |
| Multiple consumers computing same node | Duplicate computation/cache stampede | Single-flight per node/version |
| Sharing mutable cached results | Consumers corrupt cached data | Immutable results or copies |
| Materializing single-use results | Unnecessary write/read overhead | Stream directly to consumer |
| Recomputing operations with side effects | Duplicate emails/transactions | Separate side effects, idempotency, transactions |
| Not cleaning old materializations | Disk/object storage grows endlessly | Retention, version cleanup, compaction |
| Optimizing hit rate alone | May retain megabytes for cheap values | Evaluate savings per byte and invalidation rate |

## 21. Decision Process: Store Result or Recompute?

For each intermediate node, answer:

1. **Compute cost:** what CPU, I/O, network, and latency does generating the result take?
2. **Size:** what are retained bytes and peak working set?
3. **Reuse:** how many consumers exist and how often do they read?
4. **Stability:** how frequently do dependencies change?
5. **Freshness:** do consumers need the latest version or tolerate snapshots/stale results?
6. **Reproducibility:** is recomputation deterministic and side-effect-free?
7. **Memory budget:** which state, queues, workers, and checkpoints does it compete with?
8. **Storage tier:** do RAM, local disk, remote store, or recomputation yield the lowest total cost?
9. **Eviction:** can entries be safely evicted; where are misses regenerated from?
10. **Invalidation:** how are source and topology versions tracked?
11. **Concurrency:** can multiple consumers share a running computation?
12. **Recovery:** must materializations and checkpoints survive restarts?

You can start with simple recomputation, measure costs, and materialize only nodes with clear payoffs. Alternatively, start by caching expensive nodes and add budgets/eviction before scaling. Revisit policies whenever fan-out, data sizes, or input change rates shift.

## 22. Applied Exercise

A pipeline has a Join node producing a 2 GiB result after reading and joining two sources. The Join takes 12 seconds of CPU/I/O. Its result is read by three consumers within the same minute. Writing materialization takes 1 second; each subsequent read takes 0.2 seconds. The memory/storage opportunity cost over that period is measured at 2 seconds equivalent. Afterward, an input source may change and invalidate the result.

**Questions:**

1. If the Join is recomputed for each consumer, what is the total computation time?
2. If computed once and materialized, what is the estimated total cost?
3. Why might a 2 GiB result be unsuitable to keep entirely in RAM despite saving CPU?
4. If the source changes immediately after the first consumer reads, may the other two consumers use the old result?
5. Can disk or remote materialization replace RAM? What else must be measured?
6. If all three consumers request the same version simultaneously on a cache miss, how can three parallel Joins be avoided?
7. If the Join triggers a side effect sending messages, how must recomputation be protected?

**Suggested Answers:**

1. 3 × 12 = 36 seconds.
2. 12 + 1 + (3 × 0.2) + 2 = 15.6 seconds under the given model; materialization wins on estimated cost.
3. Account for object/index overhead, peak working set, competing caches/state, checkpoints, and GC. Holding 2 GiB can trigger memory pressure or cascading evictions.
4. Not if consumers require the latest data. Old results must be invalidated; if consumers may read old snapshots, explicit version/snapshot IDs are required.
5. Yes. Measure serialization/deserialization, disk/network latency, IOPS, throughput, storage capacity, and cleanup costs; compare end-to-end against recomputation.
6. Use single-flight keyed by node and source version so consumers share one running computation.
7. Separate the pure Join from side effects; use idempotency keys, transactional outboxes, or commit protocols so retries do not emit duplicate messages.

### Takeaways

**Retaining results saves recomputation cost yet consumes capacity and introduces freshness, invalidation, and cleanup overhead; recomputing saves storage yet consumes CPU, I/O, and latency.** Decide based on generation cost, retained size, reuse frequency, dependency stability, and memory budgets. Caches must be versioned, bounded, and safely evictable; business state needed for correctness must never be evicted like cache. In large pipelines, combining RAM, disk, remote materialization, and recomputation typically balances better than any single policy.
