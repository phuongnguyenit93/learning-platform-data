# Recording the Assumptions That Make an Optimization Beneficial

A change that makes a program run faster in one test does not automatically improve the system in operation. Building an index for search can pay off when data is large and queried repeatedly, yet waste effort for a single lookup. Adding a cache can cut read latency on repeated reads, yet serve stale data or waste memory if the hit rate is low. Running tasks in parallel can boost throughput, yet choke the database if downstream resources are already saturated.

This lesson belongs to the **Performance and Resources** chapter of **CODE_QUALITY_FUNDAMENTALS**. The module's goal is understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. This lesson focuses on **explicitly recording the assumptions under which an optimization actually pays off**, verifying them with metrics, and knowing when to revisit the decision.

## 1. An Optimization Only Pays Off Under Specific Conditions

An optimization decision typically relies on one or more conditions:

- Data size is large enough for algorithmic differences to matter.
- The operation repeats often enough to amortize preparation costs.
- Data changes infrequently enough that cached results or built structures remain reusable.
- The optimized component truly sits on the workflow's bottleneck.
- Additional memory usage stays within resource budgets.
- Faster responses do not violate correctness, freshness, security, or business contracts.
- Gains measured in a representative environment exceed measurement noise and new operational costs.

When a key condition stops holding, the optimization's benefit can vanish or reverse.

**Example:** switching from `List.contains` to `HashSet.contains` can cut search work when datasets are large and lookups are frequent. Yet building a fresh `HashSet` per lookup on a list of just a few items can increase both total time and allocations.

Thus, the right question is not "is `HashSet` faster than `List`?" but **"given this system's data sizes, query frequencies, element characteristics, and memory budget, does building a `HashSet` yield a net overall benefit?"**

## 2. Distinguish Facts, Assumptions, and Performance Conclusions

When documenting an optimization, clearly separate three kinds of statements.

| Category | Example | Meaning |
| --- | --- | --- |
| **Measured fact** | "During the test run there were 10,000 SKUs and 200 lookups per batch" | Observation tied to a recorded dataset, time, and environment |
| **Assumption** | "Over the next three months, each run typically looks up at least 100 SKUs against one catalog" | Expected condition that may change over time |
| **Technical rationale** | "Building a set incurs upfront cost, yet lookups run faster on large inputs" | Why the approach should help under those conditions |
| **Verification result** | "In matching benchmarks, approach B lowered lookup-step p95 within target" | Evidence obtained within a specific test scope |
| **Decision** | "Use the set for multi-lookup batches; keep linear scan for single lookups" | Choice derived from requirements, metrics, and trade-offs |

**Today's measurements do not automatically guarantee tomorrow's behavior.** Record metric scope: code version, dataset, JVM settings, load level, infrastructure, measurement method, and timestamp. Never mix laptop measurements with production guarantees.

A statement like "this algorithm has better Big-O" is valid reasoning, yet **does not prove** lower real latency at current input sizes. Big-O omits constant factors, allocations, CPU caches, I/O, GC, and competing workload traffic.

## 3. Assumptions That Commonly Determine Optimization Value

| Assumption Group | Questions to Answer | Conditions That Negate Gains |
| --- | --- | --- |
| **Input volume** | What are typical, p95, and peak sizes? | Data stays tiny; setup outweighs savings |
| **Access frequency & pattern** | Read-heavy or write-heavy; repeated or one-off? | Building an index for a single lookup |
| **Data characteristics** | Distribution, duplicates, hash quality, pre-sorted? | Poor hashing or continuous mutations |
| **Actual bottleneck** | Is CPU, database, network, disk, locks, or memory limiting? | Optimizing CPU while most time waits on network |
| **Concurrency** | How many requests/tasks run simultaneously? | Adding threads triggers connection or lock contention |
| **Memory limits** | Do heap, container memory, off-heap, and GC have headroom? | Large caches cause GC thrashing and OOM |
| **Freshness & correctness** | Are stale values or approximations allowed? | Caching prices or quotas requiring instant accuracy |
| **Refresh cost** | When data changes, how expensive is rebuilding the index? | Rapid mutations force overly frequent rebuilds |
| **Deployment conditions** | Are CPU, I/O, connection pools, and quotas available in production? | Optimization only works on an unconstrained single host |
| **Requirement stability** | How often do rules, schemas, or flows change? | Optimized structure forces invasive edits whenever rules change |

You do not need a giant table for every line of code. Focus on **decision-changing assumptions**: if an assumption turns false, would we still want to keep this optimization?

## 4. Java Example: Indexing Only Helps When Lookups Are Frequent Enough

Suppose a task checks whether `sku` codes belong to an allowed catalog. The catalog is captured as an immutable **snapshot** per batch; all lookups in that batch use the same snapshot.

Two options:

- **A — List scan:** call `contains` on the list for each requested code.
- **B — Build an index:** build a `HashSet` once, then call `contains` on the set.

Correctness assumptions in this example: SKU matching is case-sensitive; `null` is disallowed; each query returns a boolean in input order. These assumptions must hold regardless of algorithm choice.

### 4.1. Input Model Keeping Data Stable Within a Batch

Example in Java 17:

~~~java
import java.util.List;
import java.util.Objects;

record SkuBatch(List<String> allowedSkus,
                List<String> requestedSkus) {
    SkuBatch {
        Objects.requireNonNull(allowedSkus, "allowedSkus");
        Objects.requireNonNull(requestedSkus, "requestedSkus");

        // Lock snapshot structurally; also rejects null elements.
        allowedSkus = List.copyOf(allowedSkus);
        requestedSkus = List.copyOf(requestedSkus);
    }
}
~~~

`List.copyOf` ensures the stored lists cannot be modified through the list API and disallows `null` elements. Because elements here are immutable `String`s, the snapshot suffices for the example. For mutable elements, stronger ownership and copying contracts are needed.

### 4.2. Option A: Scanning the List

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class SkuLookup {
    static List<Boolean> byScanning(SkuBatch batch) {
        Objects.requireNonNull(batch, "batch");

        List<Boolean> result =
                new ArrayList<>(batch.requestedSkus().size());

        for (String sku : batch.requestedSkus()) {
            result.add(batch.allowedSkus().contains(sku));
        }
        return List.copyOf(result);
    }
}
~~~

On a list without a dedicated search index, each `contains` call inspects elements sequentially until finding a match or reaching the end. When the catalog has `n` items and there are `m` queries, comparison count can reach **O(n × m)** in the worst case.

Actual cost also depends on data order: if queried items sit near the front of the list, scanning stops early. For very small lists or single lookups, this is easy to understand and often fast enough.

### 4.3. Option B: Building a `HashSet` Then Querying

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

final class IndexedSkuLookup {
    static List<Boolean> byIndex(SkuBatch batch) {
        Objects.requireNonNull(batch, "batch");

        Set<String> index = new HashSet<>(batch.allowedSkus());
        List<Boolean> result =
                new ArrayList<>(batch.requestedSkus().size());

        for (String sku : batch.requestedSkus()) {
            result.add(index.contains(sku));
        }
        return List.copyOf(result);
    }
}
~~~

Building the set takes roughly **O(n)** expected time, and each subsequent `contains` takes roughly **O(1)** expected time when hashes and data behave well. Total expected cost approximates **O(n + m)**, trading off **O(n)** extra memory.

**Never conclude `HashSet` is always faster in practice.** It incurs memory allocation and hashing, potentially adding GC pressure; collisions, JVM internals, and key distribution also affect runtime. Particularly when `m` is tiny, set-building overhead may not pay off.

If the catalog changes between batches, any retained index requires versioning or refresh rules. Never silently reuse an old snapshot where strict consistency is required.

### 4.4. Testing That Both Approaches Preserve Behavior

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class SkuLookupTest {
    @Test
    void preservesOrderAndCaseSensitivity() {
        SkuBatch batch = new SkuBatch(
                List.of("A-01", "B-02", "A-01"),
                List.of("A-01", "a-01", "C-03", "B-02"));

        List<Boolean> expected =
                List.of(true, false, false, true);

        assertEquals(expected, SkuLookup.byScanning(batch));
        assertEquals(expected, IndexedSkuLookup.byIndex(batch));
    }

    @Test
    void handlesEmptyCatalogAndQueries() {
        SkuBatch batch = new SkuBatch(
                List.of(), List.of());

        assertEquals(List.of(), SkuLookup.byScanning(batch));
        assertEquals(List.of(), IndexedSkuLookup.byIndex(batch));
    }

    @Test
    void rejectsNullElementWhenSnapshotCreated() {
        assertThrows(NullPointerException.class,
                () -> new SkuBatch(
                        java.util.Arrays.asList("A-01", null),
                        List.of("A-01")));
    }
}
~~~

These unit tests verify **output correctness**, not that B beats A in speed. An optimization is proven beneficial only via proper performance measurement and resource accounting. Both classes can also live in the same Java compilation unit depending on project layout.

## 5. Estimating the Break-Even Point with Measurable Assumptions

Let:

- `n`: number of SKUs in the catalog.
- `m`: number of SKU checks against the same snapshot.
- `T_scan`: average time for one list scan check.
- `T_build`: time to build the `HashSet` from the snapshot.
- `T_lookup`: average time for one set lookup check.

A simplified cost model:

~~~text
T_A ≈ m × T_scan

T_B ≈ T_build + m × T_lookup

B pays off in time when:
m × T_scan > T_build + m × T_lookup
~~~

Assuming `T_scan > T_lookup`, the approximate break-even query count is:

`m > T_build / (T_scan - T_lookup)`

**Purely hypothetical example:** suppose on a given dataset and machine, building the index takes 1 ms; scanning averages 0.08 ms/check; set lookup averages 0.005 ms/check. The model break-even point is roughly **13.33 lookups**, meaning B starts paying off in expected time at **14 or more lookups**.

This **is not a benchmark result** and not a universal threshold for any project. Real timings depend on hit/miss ratios, payload sizes, allocations, GC, load variance, and runtime constants. The model also omits snapshot construction cost, which both variants share here.

The key value of this reasoning is framing the **right measurement questions**: what is actual `m`, how many lookups amortize build cost, how often does data change, and does memory allow it?

### 5.1. Changes That Flip the Decision

| If This Assumption Changes | Impact on Choice |
| --- | --- |
| `m` drops to 1–2 queries/batch | Building `HashSet` may not pay off |
| `n` surges while `m` stays large | Algorithmic advantage of indexing grows |
| Catalog mutates constantly | Rebuild or synchronization costs rise |
| Many batches share one immutable catalog | Index reuse becomes attractive, requiring clear versioning and lifecycle |
| Heap tightens and GC climbs | Memory cost may outweigh CPU savings |
| Most queried SKUs sit near the start of a tiny list | Linear scan may suffice despite worse Big-O |
| `equals` or `hashCode` behaves poorly | Correctness and lookup cost can suffer |

**Re-evaluation triggers** should tie to concrete shifts like these rather than vague notes like "optimize later if slow".

## 6. Verifying Optimizations: Before and After on Matching Assumptions

A useful measurement reports **what load ran, under which conditions, what was measured, and how much results varied**. Comparing A and B on a list full of identical codes fails to represent diverse production catalogs.

### 6.1. Choosing Representative Workloads

For the SKU lookup problem, include:

1. **Catalog sizes:** small, typical, p95, and justifiable maximum.
2. **Lookups per batch:** 1, a few, dozens, or hundreds reflecting real data.
3. **Match rates:** zero hits, high hits, hits early vs. late in scans.
4. **Duplication:** whether catalog SKUs repeat, and whether business rules call for set or list semantics.
5. **Input distribution:** string lengths, character sets, hash distributions, and repetition.
6. **Update frequency:** built once vs. rebuilt frequently?
7. **Load & concurrency:** single-threaded vs. concurrent batches competing for resources?

Never tune solely for an artificially clean dataset and extrapolate widely.

### 6.2. Measure What Actually Needs Improvement

| Yardstick | When Needed | Common Misreadings |
| --- | --- | --- |
| **Per-request/batch latency** | User-facing response times | Good averages can mask poor p95/p99 |
| **Throughput** | High-volume jobs, concurrent services | Raising throughput can increase queues and latency |
| **CPU time / utilization** | Compute optimization | Lower CPU does not speed up flows dominated by I/O |
| **Allocation rate, peak heap** | Evaluating indexes, caches, copies | Optimizing runtime can increase GC pressure |
| **GC pause & frequency** | Memory-constrained Java services | Short runs may hide GC issues under sustained load |
| **I/O, query count, DB load** | Batching, caching, query changes | Fewer queries returning bigger payloads can still be slow |
| **p50/p95/p99** | Observing latency distributions | Requires adequate samples, defined windows, and matching load |
| **Error & timeout rates** | Ensuring optimization preserves reliability | Failing fast never compensates for errors or dropped data |

If the goal is improving API p95, timing `contains` alone is insufficient. Confirm that step **contributes meaningfully** to total request time and that the optimization measurably improves end-to-end results.

### 6.3. Measuring Properly in Java

Manual `System.nanoTime()` timings over tiny calls are easily skewed by JIT, class loading, GC, JVM optimizations, scheduling, and competing processes. Microbenchmarks often need **JMH** to manage warm-up, measurement iterations, concurrency, state scoping, and dead-code prevention.

When benchmarking:

- Use **the same machine, JVM, code build, flags, and data** across options, or note any differences explicitly.
- Include proper **warm-up**; never compare cold execution against JIT-optimized execution.
- **Consume outputs** properly so the JVM cannot eliminate unused work.
- Repeat measurements and check **variance**, rather than picking the fastest run.
- Measure **allocation and GC** when adding new structures.
- Separate **microbenchmark** numbers from real end-to-end request or batch loads.
- Avoid benchmarking alongside heavy uncontrolled background processes.
- State limitations: one test machine does not represent every deployment target.

This lesson describes methodology; it does not claim to have run benchmarks or produced results on any specific system.

### 6.4. Every Optimization Must Pass Correctness Checks

Before reporting gains, run tests proving identical inputs yield identical contract outputs, especially edge cases, missing values, duplicates, and errors. Implementations can run faster by **skipping a mandatory check**, which makes them invalid optimizations.

## 7. Caching Optimizations: Gains Depend on Hit Rate and Freshness

Caching is often proposed to cut database or API read latency. Yet it pays off only with enough repeated reads, significant origin fetch costs, and sound update policies.

Let:

- `h`: cache hit ratio within the evaluated workload.
- `L_hit`: cost of a cache hit.
- `L_miss`: cost of a miss, including origin fetch and cache population when needed.
- `L_overhead`: extra coordination, lookup, or synchronization overhead not included above.

Approximate average latency model:

`E[L_cache] ≈ h × L_hit + (1 - h) × L_miss + L_overhead`

To beat uncached reads on average under matching conditions, this expected latency must stay **below the uncached path**. Also inspect tail latency, since concurrent misses can cause load surges—especially during simultaneous expirations.

### 7.1. Assumptions to Record When Enabling Caching

| Assumption | Why It Matters | Re-Evaluation Trigger |
| --- | --- | --- |
| High enough repeat-read rate | With few hits, caching is pure overhead | Hit ratio falls below measured break-even |
| Data tolerates update lag | Stale reads can break business rules | Near-real-time prices or stock become required |
| Keys capture full data identity | Keys missing tenant/version return wrong entries | New user roles, tenants, versions, or identifiers appear |
| Cache size is bounded | Unchecked entries bloat heap/GC | Peak memory or evictions exceed operational thresholds |
| Refresh/invalidation policy exists | Entries can outlive validity | Origin data changes more frequently than expected |
| Miss load is controlled | Concurrent misses can overwhelm backends | Timeouts, connection pressure, or origin calls spike |
| Cached entries respect access scopes | Shared caches can leak cross-user data | Authorization model or sharing scope changes |

**High hit ratio does not prove correctness.** A cache serving stale prices 99% of the time may look fast while breaking billing. Freshness and consistency tolerances must be explicit constraints, never sacrificed for latency.

### 7.2. Recording Re-Evaluation Triggers Instead of "Cache for Speed"

> "Enable versioned immutable catalog caching, size-bounded within memory budget, for workloads with heavy repeat reads. Keep if request p95 improves meaningfully without pushing errors or GC past thresholds. Re-evaluate if key dimensions change, data ceases to be immutable, hit ratio drops, or tail latency spikes during mass misses."

This is a **documentation template**, not ready-made thresholds. What counts as "meaningful", hit-ratio minimums, capacities, and latency thresholds must come from your own system's requirements and metrics.

## 8. Batching and N+1: Fewer Round Trips, Not Unlimited Batches

Reading 100 orders and querying the buyer for each creates **1 list query + 100 buyer queries**. Batching queries or fetches cuts network overhead and round-trip counts.

Gains usually rest on these assumptions:

- Per-round-trip latency to the database is substantial.
- Queries can merge under the contract without altering data semantics.
- Batch size respects parameter counts, payload sizes, memory, and timeouts.
- Returned rows map cleanly to keys without crossing tenants or access scopes.
- Query plans, indexes, and DB load remain healthy.

**Optimizing never means "make batches as huge as possible".** Oversized queries return unnecessary data, spike memory, hold connections/locks longer, cause timeouts, and stall smaller requests.

A sound batch policy records current batch size distributions, execution durations, query-count savings, DB load, origin limits, and triggers to revisit as data grows. For writes, evaluate transactions and partial-failure handling too.

## 9. Parallelism: Gains Depend on Bottlenecks and Resource Limits

Converting sequential loops into parallel tasks cuts completion time when work is independent and resources sit idle. Yet adding workers also increases concurrent load on databases, partner APIs, disks, or shared locks.

Assumptions to verify:

- Tasks are **independent** or follow a well-defined synchronization model.
- Work is CPU-bound vs. I/O-bound, and actual usable resources exist.
- Connection pools and downstream quotas tolerate higher concurrency.
- Results do not require sequential side-effect ordering or strict determinism.
- Retries, timeouts, and cancellations will not duplicate side effects.
- Task queues are bounded, providing **backpressure** under rising load.

**Example:** a service has a DB pool capped at 10 connections. Increasing executor workers from 10 to 100 does not create 90 extra DB connections. It may simply queue more tasks, increase queue memory, and worsen tail latency.

When recording a parallelization decision, state **tested concurrency**, **resource budgets**, **dependency load**, and **stop/scaling thresholds**. Never report only "higher throughput" while ignoring p99, timeouts, and downstream health.

## 10. Speed Optimizations Can Increase Memory and Operational Cost

A faster lookup structure consumes more RAM; a cache cuts I/O while holding long-lived objects; a parallel pipeline speeds up a batch while adding threads, buffers, and queues.

| Optimization | Potential Benefit | Costs to Monitor |
| --- | --- | --- |
| `HashSet` over list scan | Expected fast lookups for repeated queries | Index build cost, O(n) memory, GC |
| Result caching | Fewer origin fetches | Memory, staleness, invalidation, cache stampedes |
| Query batching | Fewer round trips and DB calls | Large payloads, query plans, lock/connection duration |
| Parallel execution | Higher throughput or shorter batch duration | Contention, queues, dependency limits, harder reproduction |
| Retaining data in memory | Avoids repeated reading/parsing | Heap, container limits, loss on restart |
| Low-allocation algorithms | Cuts GC pressure | Can raise code complexity and bug risk |
| Precomputation / lookup tables | Cuts repeated computation | Storage, refresh cost, version sync |

In the JVM, distinguish **heap**, **off-heap/native memory**, thread stacks, and overall container limits. Free heap does not stop the OS or container from killing a process exceeding total memory limits. When optimizing, measure **peak memory** and allocations under representative loads rather than checking variable sizes or `Runtime.freeMemory()` at one instant.

**Resource efficiency** encompasses operational effort and system capacity, not speed alone. An optimization needing a cache cluster, refresh pipelines, alerts, and recovery runbooks may not pay off if current latency already meets targets.

## 11. Assumptions About Data, Stability, and Correctness

A trustworthy optimization **preserves observable contract behavior**, unless requirements explicitly permit controlled approximation or update lag.

Examples:

- `HashSet` fits **membership checks**, whereas replacing a list where **order and duplicate counts** matter alters semantics.
- Caching product info works for **slow-changing descriptions**, yet can fail for **account balances or transaction limits** requiring validation at commit time.
- Batching cuts round trips yet must preserve **required ordering**, per-record permissions, and transactional semantics.
- `parallelStream` can alter **side-effect ordering**; never use it where business order matters without proper coordination.
- Approximate values can speed up product recommendations, yet must never substitute for billed payment totals.

When documenting assumptions, list **invariants that must never break** alongside expected gains. This prevents mistaking "ran faster because checks were skipped, fewer items processed, or stale data returned" for valid optimization.

## 12. Placing Optimization Decisions in an End-to-End Context

Suppose an endpoint has a 280 ms p95, where an SKU list scan takes only a tiny slice while database waits dominate.

Switching from a list to a set trims that tiny slice, yet **may barely move endpoint p95**. Optimizing code off the critical path often delivers no user-visible benefit.

A bottleneck analysis workflow:

~~~mermaid
flowchart TD
    A[Set end-to-end target] --> B[Measure baseline with context]
    B --> C[Identify bottleneck & primary costs]
    C --> D[Record assumptions making optimization beneficial]
    D --> E[Pick minimal change & guard correctness]
    E --> F[Benchmark & run representative load tests]
    F --> G{Meets target without breaking constraints?}
    G -- No --> H[Keep baseline or revise hypothesis]
    G -- Yes --> I[Roll out with observability & rollback]
    H --> C
    I --> J[Monitor re-evaluation triggers]
    J --> K{Context changed?}
    K -- Yes --> C
    K -- No --> J
~~~

**Amdahl's Law** reminds us that when one segment takes a small share of total time, optimizing it has a bounded effect on the whole flow. However, concurrent systems with queues behave non-linearly: shaving time off a near-saturated bottleneck can occasionally yield larger gains than expected. Always verify theory with end-to-end measurement.

If SLOs are already met comfortably, avoid adding complexity just to save a few microseconds. Invest instead in reliability, memory safety, or maintainability.

## 13. Documenting Optimization Decisions in a Verifiable Format

An optimization record need not be long, yet must tell readers **why this helps** and **when it stops fitting**.

~~~markdown
# OPT-007 — <optimization name>
Status: Proposed / Accepted / Needs Review / Superseded
Date, owner, and scope:

Goal:
- Flow or operation to improve:
- Metric/SLO and guardrails that must not regress:

Baseline:
- Code version, environment, JVM config:
- Data size and distribution, concurrency level:
- Pre-optimization latency / throughput / CPU / memory / errors:
- Metric source, timestamp, and confidence:

Assumptions making optimization beneficial:
- A1: <verifiable scale or frequency>
- A2: <read/write pattern or reusability>
- A3: <CPU, I/O, heap, or quota budget>
- A4: <data contracts and correctness invariants to preserve>

Approach:
- Implementation and modified touchpoints:
- New costs: memory, complexity, GC, operations:
- Baseline fallback and alternatives:

Evidence:
- Benchmarks/tests on matching workload and environment:
- Before/after metrics and variance:
- Correctness, boundary, and failure tests:
- Conclusion bounds:

Decision:
- Adopt or not? Why?
- Safe rollout, monitoring, and rollback plan:

Re-evaluation triggers:
- Metrics/thresholds/events invalidating assumptions?
- Owner, data source, and review cadence?
- Action when triggered?
~~~

Numbers and thresholds must include **units** and **time windows**. "Cache hits 90%" is incomplete: 90% of which requests, during peak or all week, on which dataset? "20% faster" is incomplete without stating baseline, p50 vs. p95, and measurement variance.

### 13.1. Example Decision Record for the SKU Problem

**Proposal:** replace list scanning with a `HashSet` index for multi-lookup batches.

**Assumptions:** batches typically look up many SKUs against a stable snapshot; added memory fits comfortably; membership checks do not rely on order or duplicate counts.

**Evidence to gather:** distributions of `n` and `m`, build time, full-batch lookup time, allocation/GC, match rate, and output equivalence across both algorithms. Until real benchmarks run, **status remains a hypothesis**, never a proven optimization.

**Re-evaluation triggers:** lookups per batch drop, snapshots mutate too frequently, heap pressure rises, or requirements expand to preserve element ordering/frequencies.

**Likely outcome:** keep linear scan for small single-lookup paths and use indexing for batches where measurements prove it pays off. Never force the whole system onto one structure just because one flow benefited.

### 13.2. Example Record for a Read-Service Cache

**Proposal:** cache catalog data by version to cut origin queries.

**Assumptions:** data versions are immutable during validity, many requests query shared keys, hit ratio is high enough, and memory budget permits.

**Evidence to gather:** hit/miss distribution, end-to-end API p95/p99, memory usage, GC, DB query counts, data freshness, and concurrent miss load.

**Re-evaluation triggers:** the API begins requiring near-real-time freshness, key dimensions expand to include tenant or permissions, cache stampedes occur, or miss-path latency breaches thresholds. Whenever these appear, re-evaluate the cache **before** expanding capacity.

## 14. Common Mistakes

**"Better Big-O guarantees it is faster."** False across all sizes and environments. Asymptotic complexity never replaces measuring setup, allocation, and real runtime.

**"Benchmarked on my laptop, so production will be just as fast."** Insufficient. CPU, memory, GC, network, datasets, concurrency, and container limits differ. Measure on representative workloads and environments.

**"High cache hit ratio means the optimization succeeded."** Insufficient. Caching can serve stale values or fail to help p95 if miss paths and backends stay slow. Check both contracts and end-to-end outcomes.

**"More threads always mean more throughput."** False. Extra workers can worsen contention, connection waits, queues, and timeouts.

**"Lower runtime is enough; no need to measure memory."** Wrong. Rising allocations can add GC pressure or hit container OOMs under heavy traffic.

**"Averages alone are enough."** Unsuitable when users feel tail latency or errors cluster during peak traffic. Pick percentiles and windows matching goals.

**"Optimizing one small function optimizes the whole system."** Not necessarily. Prove that function drives meaningful time or resources on the priority path.

**"Better benchmark scores excuse wrong outputs."** False. Any optimization violating data contracts, security, or recovery is invalid.

**"Assumptions that held when writing the code never need revisiting."** False. Scale, traffic, environments, permissions, and business rules all evolve.

**"More caches and indexes are always better."** False. Every structure carries build, refresh, memory, operational, and maintenance costs.

**"An arbitrary pretty threshold is evidence."** Arbitrary thresholds do not reflect requirements. Anchor thresholds to SLOs, resource budgets, measured data, or justified business bounds.

**"No performance alerts means no need to measure."** Static inspection misses runtime critical paths, contention, real data, and external dependencies. Profile and measure against operational goals.

## 15. Applied Exercises

### Scenario A — `HashSet` for a Single Lookup

An application checks one single SKU against a 12-item catalog. A developer builds a fresh `HashSet` right before every `contains` call.

**Question:** which assumption makes this optimization unrewarding?

**Hint:** query count `m = 1` and a small catalog make index construction hard to amortize. Keep linear scan if targets are met or measure to decide, rather than guessing from Big-O.

### Scenario B — Catalog Cache with Changing Prices

A storefront adds a cache to cut p95 from its data source. Hit ratio looks great, yet prices change mid-checkout while customers confirm purchases.

**Question:** why are performance metrics alone insufficient to keep the cache?

**Hint:** you need explicit freshness and checkout-pricing contracts. Caching may fit display views, whereas transaction confirmation must validate authoritative price versions per business rules. Speed must never corrupt payment amounts.

### Scenario C — Parallel Batch Slowing the Database

A job runs faster from 2 to 8 workers, then slows down from 8 to 32 workers; another API's p99 degrades too.

**Question:** which assumption failed or went unrecorded?

**Hint:** the database, connection pool, or downstream I/O likely saturated. Measure dependency load, queues, connection counts, and sibling service latency; optimizations are valid only within shared resource budgets and related SLOs.

### Scenario D — Fast Benchmark, Yet Rising GC

A new version keeps a large index on heap. Lookup CPU drops, yet the system suffers longer GC pauses under heavy traffic.

**Question:** what else must be measured?

**Hint:** allocation rate, peak heap, GC frequency/pauses, end-to-end p95/p99, and concurrency. CPU gains must be weighed against memory cost and real user experience.

### Scenario E — Optimization After Requirements Shift

A service once ran 100 lookups per snapshot. Following a product change, each request now runs only one lookup, yet the code still builds an index on every request.

**Question:** was the original choice wrong, or did it simply become outdated?

**Hint:** the initial decision may have been sound under old facts. Re-evaluate once `m` drops below break-even, measure current indexing against scanning, and document the updated decision. Recorded assumptions explain **why change is warranted** without blaming past work.

## 16. Pre-Decision Checklist for Any Optimization

- **Goal:** reducing p95, raising throughput, cutting CPU, saving RAM, or lowering operational cost?
- **Baseline:** are pre-optimization measurements recorded in a documented environment and workload?
- **Bottleneck:** does the modified component truly affect the end-to-end target?
- **Assumptions:** upon what sizes, frequencies, data repetition, snapshot stability, and concurrency do gains depend?
- **Break-even:** are build/refresh, allocation, or synchronization costs actually amortized?
- **Memory:** do heap, GC, off-heap, and container limits retain safe headroom?
- **Correctness:** are results, ordering, duplicates, permissions, and freshness preserved per contract?
- **Verification:** were both options measured under identical conditions across repeated runs with representative data?
- **Operational risk:** does the new approach introduce caches, queues, invalidation rules, or dependencies needing monitoring?
- **Rollback:** if p99, errors, or GC worsen after rollout, is there a clean path back to baseline?
- **Re-evaluation triggers:** do we know which metrics, thresholds, or events invalidate assumptions, and who reviews them?

**Recording the assumptions that make an optimization beneficial** turns "faster" claims into verifiable engineering decisions. A strong optimization improves not just a local metric, but also preserves correctness, fits resource budgets, and remains easy to re-evaluate as workloads evolve. Within **CODE_QUALITY_FUNDAMENTALS**, that is how you build code that is **reliable in operation, clear in design rationale, and safe to change when performance context shifts**.
