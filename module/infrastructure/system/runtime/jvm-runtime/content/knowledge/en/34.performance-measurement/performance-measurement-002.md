# Defining Representative Load, Input Data, and Steady State

A performance measurement is only valuable when the workload is close enough to how the service is actually used. An API tested with a few small requests, a dataset of only a few hundred rows, and an always-warm cache may produce great numbers, yet fail to predict behavior when production brings large payloads, skewed keys, cache misses, burst traffic, and slow dependencies.

To produce actionable results, three things must be specified together: **what load is generated**, **what data is processed**, and **what state the system is in during measurement**. Representative load describes request mix, arrival rate, concurrency, and burst cycles. Representative data describes size, distribution, cardinality, locality, and data state. Steady state describes the period after the JVM, caches, connection pools, queues, and dependencies have passed startup and are operating in a stable enough regime for comparison.

This lesson belongs to the **Performance Measurement** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also covers practical reading of GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and optimize the runtime.

After this lesson, you will be able to:

- Describe workloads using request mix, arrival rate, concurrency, payloads, and dependency behavior.
- Choose test data with size, distribution, cardinality, and locality close to production.
- Distinguish synthetic data, anonymized data, and data generated from production patterns.
- Design constant, ramp, step, burst, spike, and soak load profiles.
- Distinguish cold start, warm-up, and steady state.
- Recognize how JIT compilation, class loading, cache warming, and connection pool initialization affect measurements.
- Identify steady state using metric time series rather than a fixed warm-up duration.
- Detect queue buildup, coordinated omission, and load generator bottlenecks.
- Create reproducible benchmarks/load tests using seeds, dataset versions, and test manifests.
- Interpret results when the workload or data is not representative.

## 1. Why representative workload determines measurement quality

A benchmark result always answers a conditional question: how does the application behave when processing this specific workload, with this specific data, in this specific environment, in this specific state?

If test conditions differ significantly from production, the measurement may still be technically accurate yet fail to answer the operational question.

Examples:

- Production API receives 70% reads, 20% writes, and 10% aggregate queries; the benchmark calls only a single read endpoint.
- Production has strong key skew where a few tenants dominate traffic; the test uses a uniform key distribution.
- Production dataset is many times larger than heap; the test uses a dataset that fits in cache.
- Production has an 85% cache hit ratio; the test is always cold or always warm.
- Production receives bursts after each sync batch; the test only sends a constant rate.
- Production JVM is long-lived with JIT-compiled hot paths; the benchmark measures immediately after startup.
- Production database has variable latency; the test uses a mock returning instantly.

In each case, the measurement can produce very different latency, throughput, allocation, and GC behavior.

### Representative does not mean copying everything

You do not need to copy all production traffic or real data. You must preserve the characteristics that affect execution paths, processing cost, and resource state. A smaller workload can still be representative if it preserves the right distributions and working set; conversely, a large dataset with the wrong distribution can still be unrepresentative.

### State the scope of conclusions clearly

A benchmark might only represent one endpoint, one tenant class, or one payload type. Explicitly state the scope so results are not extrapolated beyond the tested conditions.

## 2. Describing a workload across multiple dimensions

A workload is not just requests per second. Describe at least the following dimensions:

| Dimension | Question to answer |
|---|---|
| Operation mix | What is the ratio of read/write/search/update/batch operations? |
| Arrival pattern | Do requests arrive steadily, in bursts, or periodically? |
| Concurrency | How many requests/users/tasks are active concurrently? |
| Payload | How are input sizes and structures distributed? |
| Data distribution | How are keys, tenants, records, and query results distributed? |
| Locality | Do requests repeat recent keys or access randomly? |
| Cache state | Is the cache cold, warm, or at a target hit ratio? |
| Dependency | What are the latency and capacity of databases, brokers, and downstream services? |
| Failure behavior | Do retries, timeouts, and partial failures occur? |
| Duration | How long does the load run, and does it include warm-up/soak phases? |

### Request mix

A service with multiple endpoints needs a production-like mix. If endpoint A is cheap and endpoint B is expensive, changing their ratio alters overall throughput and latency distribution.

Record ratios by request count and, if needed, by cost contribution. An endpoint representing only 5% of requests yet consuming 50% of CPU may need explicit representation.

### User mix and tenant mix

Multi-tenant services can have small tenants, large tenants, tenants with key skew, and tenants with different access patterns. Testing only an "average" tenant can miss hotspots or memory retention caused by large tenants.

### Read/write mix

Writes typically have different costs than reads: validation, transactions, index maintenance, serialization, replication, and event publication. A read-only workload cannot predict a service with a significant write ratio.

## 3. Selecting the request mix from observability data

The request mix should come from authorized production telemetry or statistics.

### Data sources

- Request counts by route/operation.
- Payload size histograms.
- Tenant/customer classes.
- Read/write ratios.
- Status codes and retry rates.
- Query types and rows returned.
- Cache hits/misses.
- Request durations and dependency spans.
- Time-of-day, day-of-week, and seasonal patterns.

### Use a sufficiently long window

One hour may not represent daily or weekly cycles. Promotional traffic or batch imports can differ from normal weekdays. Pick a window covering peaks, troughs, and key periodic workflows.

### Avoid a single average mix

If traffic has two distinct modes—for example normal business hours vs. data synchronization hours—create two profiles. An averaged mix may not resemble any real point in time.

### Example request mix

| Operation | Request share | Notes |
|---|---:|---|
| Get by ID | 45% | Key skew toward popular items |
| Search | 25% | Small/large result distribution |
| Update | 15% | Includes validation and transaction |
| Create | 10% | Includes event publication |
| Aggregate report | 5% | Heavy query, large response payload |

These percentages are illustrative. Replace them with the distribution of the service under test.

## 4. Payload size and structure

Payloads affect parsing, allocation, serialization, network, buffers, and object graphs.

### Do not rely on a single average size

A payload distribution should capture:

- Valid minimum and maximum.
- Median and percentiles such as p50/p90/p99.
- Distribution per endpoint.
- Number of fields, nesting depth, and collection sizes.
- ASCII strings, Unicode strings, and binary data.
- Optional, missing, null, and default fields.
- Response size and number of returned records.

### Why large payloads change JVM behavior

Large payloads can:

- Create many temporary objects in parsers.
- Increase allocation rate and young GC.
- Create long-lived object graphs if requests are queued.
- Increase direct buffer or network buffer usage.
- Increase serialization time and CPU.
- Increase retained heap if responses/caches hold objects.
- Create tail latency as some requests occupy workers longer.

### Small payloads also need representation

Small payloads at high request rates can create allocation churn and contention. Do not test only large payloads, as small payloads often dominate traffic volume.

### Bucketed payload distribution

Create size buckets such as small/medium/large based on observed percentiles, then preserve production-like proportions. Do not pick an arbitrary threshold and call it representative without supporting data.

## 5. Dataset size, cardinality, and working set

Dataset size is not just total record count. You need to know which part of the dataset the application accesses and whether it fits in cache/heap.

### Dataset size

Record total records/rows/documents, total byte size, index size, object/cache size, partition/shard count, and data growth rate over time.

### Cardinality

Cardinality is the number of distinct values of an attribute or key. Low cardinality can inflate cache hit rates and alter index behavior. High cardinality can increase memory for hash maps, indexes, dictionaries, and cache metadata.

For example, testing with only 100 user IDs when production has millions of users produces unrealistic locality and cache hit rates.

### Working set

The working set is the subset of data accessed frequently within an interval. It can be many times smaller than the total dataset.

You need to know whether the working set fits in heap/cache, whether it shifts over time, how much traffic hot keys account for, whether queries scan the whole dataset or access by key, and whether cache eviction occurs within the measurement window.

### Dataset must be large enough for the question under test

If you want to measure GC and heap pressure, the dataset must produce a production-like live set. If you want to measure cache behavior, the dataset and key distribution must bring hit ratios near the target. If you want to evaluate database query plans, data scale and distribution must be close enough for the optimizer to pick similar plans.

## 6. Data distribution, skew, and hot keys

Real data is rarely uniformly distributed. Certain keys can be accessed far more frequently than others. This is skew. Hot keys can create contention in caches, locks, partitions, or database rows.

### Distributions to consider

- Uniform: keys have roughly equal probability.
- Zipf-like: a small number of keys are very hot; most keys are rarely accessed.
- Long-tail: many rare values alongside some common values.
- Clustered: requests concentrate by tenant, region, or time.
- Sequential: keys increase monotonically or are accessed in order.
- Random: keys are accessed randomly.

### Impact on the runtime

Skew can make a single cache segment or lock hot, overload one broker partition/consumer, turn one database shard into a bottleneck, keep certain objects/tenants alive longer, cause uneven CPU utilization across workers, and drive up tail latency even when average throughput looks good.

### Do not blindly assume Zipf

Use histograms/key frequencies or anonymized statistics to select the distribution. If unknown, build multiple sensitivity profiles: uniform, moderate skew, and heavy skew; document these as assumptions.

## 7. Temporal locality and cache state

Temporal locality describes the likelihood that recently accessed data will be accessed again soon. Spatial locality describes accessing data near or related to recently accessed items in the data space.

### Cache hit ratio

Cache hit ratio is the proportion of accesses served from the cache according to the cache's definition. Hit ratio depends on key distribution, working set, TTL, eviction, cache capacity, and warm-up.

### Three cache states to distinguish

- **Cold cache:** the cache is empty or does not yet hold the working set.
- **Warm cache:** the cache has been partially populated by the workload.
- **Steady cache:** hit ratio, eviction, and occupancy have stabilized over an observation period.

Do not call a cache warm merely because a fixed number of requests were sent. Observe hit/miss rates and occupancy.

### Local cache and remote cache

Local caches consume process heap or native memory and can generate GC pressure. Remote caches add network latency, serialization, and connection pools. The two types have different profiles.

### Cache invalidation

If production has updates/invalidations, a read-only test workload can keep cache hit ratios unrealistically high. Include write and invalidation paths when they affect the cache.

## 8. Synthetic, anonymized, and production data

There are multiple ways to prepare test data. Each has trade-offs and risks.

| Data generation method | Advantages | Limitations |
|---|---|---|
| Synthetic data | Controls size, seed, and edge cases | May not match real distributions |
| Anonymized production-derived data | Preserves part of the distribution and structure | Requires privacy controls and re-identification checks |
| Sampled data | Fast to prepare, close to source structure | May miss tail and rare cases |
| Generated workload model | Easy to repeat, creates varied profiles | Quality depends on assumptions |
| Full production clone | Preserves many data characteristics | High cost, privacy, access, and operational overhead |

### Data safety principles

Never put secrets, credentials, tokens, personal data, or sensitive content into benchmark artifacts without proper approval and controls. Masked data can still be re-identified if rare attribute combinations are preserved.

### Keep structure, replace values

You can preserve string lengths, numeric distributions, foreign-key relationships, cardinality, and skew while replacing sensitive content. For date/time data, preserve temporal patterns if queries depend on time ranges.

### Document origin and transformations

The dataset manifest should record source, snapshot timestamp, sampling method, masking method, generator version, and seed. Never record sensitive values in the manifest.

## 9. Generating reproducible synthetic data

Synthetic data is useful when you need to control scale and generate edge cases.

### Fixed seed

Use a seed to reproduce the exact same dataset or request sequence. If the seed changes, results may differ due to key distribution, payloads, or cache locality.

### Separate data generation from the timed section

Do not include dataset generation time in the benchmark if the goal is to measure dataset processing operations. Use a setup phase or fixture preparation. However, if production actually generates the data per request, measure that cost separately.

### Generate by distribution

Generators can produce keys with uniform or skewed distributions, payloads by size buckets, tenants by size tiers, timestamps across recent/historical windows, reads/writes by operation mix, and null/missing/optional fields by percentage.

### Validate the generator

Before benchmarking, compute histograms, cardinality, size distributions, and operation ratios from the generated dataset. Do not assume the generator is correct just because the code ran.

### Prevent the data generator from becoming a bottleneck

If the generator is CPU-bound and runs on the same host, it competes for CPU with the JVM being measured. Pre-generate datasets, run the generator on a separate machine, or record load generator resource usage.

## 10. Choosing data states for each goal

The same dataset can exist in different states:

| State | Used to measure |
|---|---|
| Empty | Initialization, first insert, schema setup |
| Cold | First access, cache miss, disk/index loading |
| Warm | After a preload phase or representative requests |
| Steady | Stabilized working set and hit ratio |
| Near capacity | Eviction, memory pressure, index growth |
| Churn | Continuous updates/deletes/invalidations |
| Recovery | Restart, cache rebuild, replay, or catch-up |

### Cold data and cold process are distinct concepts

A cold process may not have JIT-compiled code or initialized dependencies yet. Cold data can occur inside a warm process. Conversely, a new process may use a dataset/cache already preloaded in an external store.

Explicitly state whether you are testing a cold process, cold cache, cold database buffer pool, or a combination.

## 11. Arrival patterns and load shapes

The arrival pattern determines queueing and resource pressure.

| Pattern | Description | Questions to answer |
|---|---|---|
| Constant | Nearly fixed arrival rate | What are steady throughput and latency? |
| Ramp | Gradually increasing load | Where does saturation appear? |
| Step | Jumps to a level and holds | Does the system adapt and do queues stabilize? |
| Spike | Short, high burst | Can it absorb bursts and recover? |
| Soak | Sustained load over time | Are there leaks, drift, or degradation over time? |
| Periodic | Cyclically rising/falling load | How do caches, GC, and autoscaling react? |
| Mixed | Multiple concurrent operations and patterns | Do workload interactions cause contention? |

### Constant load

Useful for measuring steady throughput, but insufficient for predicting burst behavior.

### Ramp load

Increases offered load in steps or slopes. Observe latency, throughput, CPU, queues, GC, and memory to locate saturation.

### Spike load

Generates a short-term burst above normal levels. Measure peak memory, queue growth, rejections, recovery time, and backlog drain.

### Soak test

Sustains load for an extended period to uncover memory leaks, classloader leaks, thread leaks, queue drift, cache growth, and resource exhaustion.

### Mixed workload

Runs operations concurrently in production-like proportions. This is usually the right test for evaluating service-level behavior after individual operations are understood.

## 12. Concurrency, arrival rate, and queue depth

Concurrency and arrival rate are distinct dimensions.

- Arrival rate: number of operations arriving per unit of time.
- Concurrency: number of operations currently in flight or being processed simultaneously.
- Queue depth: number of operations waiting.
- Service rate: rate at which the system completes work under current conditions.

If arrival rate exceeds service rate, queues tend to grow. As queues grow, requests hold objects, payloads, contexts, and buffers longer, potentially raising heap and memory footprint.

### Do not substitute concurrency for arrival rate

A test with 100 concurrent clients does not guarantee the same requests/second across two versions. If latency changes, closed-loop clients automatically alter offered load.

### Measure queue wait as well

Latency should be decomposed into queue wait and service time. If service time is unchanged while queue wait increases, the issue may be saturation or concurrency control.

### Bounded queues

Unbounded queues can turn overload into memory exhaustion. Tests must verify queue capacity, rejection, timeouts, and backpressure.

## 13. Open-loop, closed-loop, and coordinated omission

### Closed-loop workload

Clients send the next request after the previous completes. Suitable for modeling a fixed number of users/tasks, but can reduce offered load when the service slows down.

### Open-loop workload

The generator dispatches requests on an arrival schedule independent of responses. Suitable for simulating continuous traffic and observing overload/queue buildup.

### Coordinated omission

When a generator pauses sending requests while waiting for a slow response, it fails to record requests that should have arrived during that interval. Tail latency can be underestimated.

### Controlling the measurement

- Record scheduled arrival times and actual send times.
- Use tools capable of correcting for coordinated omission when appropriate.
- Monitor generator CPU/network and queues.
- Prevent the generator from becoming a bottleneck.
- Record offered, accepted, completed, and successful rates separately.

## 14. Warm-up, cold start, and JIT compilation

The JVM performs activities that alter behavior after startup:

- Class loading and verification.
- Static initialization and framework bootstrap.
- Connection pool and client initialization.
- Cache population.
- Interpreter execution and profile collection.
- Tiered compilation and JIT optimization.
- GC adaptation and heap resizing.
- Lazy initialization in application/dependencies.

### Cold start

Cold start measures time from process launch to readiness or first useful response. Start/end markers and dependency readiness must be defined.

### Warm-up

Warm-up exercises representative execution paths so the runtime and caches reach a state close to steady state. Warm-up is not merely sending arbitrary requests.

### JIT warm-up

If warm-up exercises only one endpoint or payload, the JIT profile may not represent other execution paths. Use a production-like request mix and payload distribution.

### Do not blindly discard warm-up

If processes are long-lived, steady-state may be the main target. If the workload is short jobs or scale-to-zero, cold-start/first-request behavior may be a key target. Choose the measurement window according to actual lifecycle.

## 15. What is steady state?

Steady state is the period during which the system behaves relatively stably under a steady workload. It does not mean every metric stands completely still.

A system in steady state still has GC, fluctuating request latency, thread scheduling, and cache eviction. What you look for is key metrics oscillating within a stable band, with no continuous upward/downward trend or mode shifts.

### Signs of steady state

- Throughput stays close to offered load or stabilizes at capacity.
- Latency distribution no longer drifts significantly.
- Queue depth does not grow continuously.
- CPU utilization and throttling are stable.
- Heap occupancy and live set repeat across GC cycles.
- Allocation rate is relatively stable.
- Cache hit ratio/occupancy is stable.
- Connection pools and thread pools do not continue growing.
- Dependency latency and error rates show no abnormal trends.

### No single metric is enough

Stable CPU utilization does not prove steady state if queues are still growing. Stable heap used is not enough if the cache miss ratio is still falling. Inspect the group of metrics tied to the workload.

## 16. Determining steady state via observation windows

Do not pick a "30-second warm-up" just because another benchmark used that number. Stabilization time depends on JDK, application startup, dataset, cache, traffic, and dependencies.

### Practical approach

1. Divide the timeline into equal windows.
2. Record throughput, latency percentiles, queue depth, CPU, memory, GC, and cache metrics.
3. Compare consecutive windows.
4. Check slope/trend and variability.
5. Verify no systematic shifts remain from warm-up or cache fill.
6. Only start the measurement window once criteria are met.

### Rolling windows

Use windowed rolling averages/percentiles or histograms to observe trends. Windows that are too short react to noise; windows that are too long can hide shifts. Choose based on how fast the workload fluctuates.

### Example criteria

A steady-state gate can be defined as:

- Offered load stays within target bounds.
- Queue depth shows no sustained positive slope.
- Throughput across windows stays within the set tolerance.
- p95/p99 shows no systematic drift.
- Post-GC heap live set is stable across multiple cycles.
- Cache hit ratio variation is below threshold.
- No major startup, class-loading, or connection-pool initialization remains in progress.

Tolerances must be set by the testing team based on noise and SLOs, rather than applying one universal threshold across all services.

## 17. Cases where no steady state exists

Some workloads inherently do not reach steady state within the measurement interval.

Examples:

- A batch job with a finite dataset progressing toward completion.
- A cache continuously loading new data with non-repeating keys.
- A continuously growing dataset.
- Arrival rate exceeding service capacity, causing queues to grow indefinitely.
- Autoscaler continuously adding/removing replicas.
- A degrading dependency.
- A soak test uncovering a memory leak or resource drift.

In these cases, do not discard the "unstable" portion and call the rest steady state. Define other targets such as time-to-capacity, time-to-drain, phased throughput, recovery time, or resource growth rate.

## 18. Separating the phases of a test run

A protocol can be split into stages:

~~~text
Prepare data and environment
          |
          v
Start process / reset state
          |
          v
Readiness and dependency checks
          |
          v
Warm-up with representative traffic
          |
          v
Check steady-state criteria
          |
          v
Measurement window
          |
          v
Optional spike / recovery / soak phase
          |
          v
Drain, cleanup and archive evidence
~~~

### Prepare

Generate datasets, check seeds, reset databases/caches per target, verify JDK/flags/resource limits, and verify the load generator.

### Start

Launch the process the same way production does. Record startup time, readiness, and restart behavior.

### Warm-up

Generate enough representative workload for JIT, caches, and connection pools to reach the required state.

### Measurement

Measure during the defined window without changing request mix or environment mid-run. If changes occur, mark them as separate segments.

### Recovery/cleanup

Measure queue draining, resource release, and recovery after spikes if those are targets. Do not let leftover state affect subsequent runs.

## 19. Controlling state across runs

One run can warm caches, grow committed heap, build JIT profiles, or alter database buffer pools. If the next run starts from a different state, comparisons become unfair.

### Strategies

- Fresh process per run.
- Reuse processes only while resetting application/cache state per protocol.
- Snapshot/restore datasets and database state.
- Identical warm-up before every measurement.
- Randomize candidate/baseline order to reduce time-based bias.
- Include cooldown intervals when needed to reduce carryover from prior runs.

### A fresh process is not always enough

Database buffer pools, remote caches, DNS, OS page cache, and downstream state can persist outside the JVM. Document which resets were performed and which could not be performed.

### Paired runs

Run baseline and candidate close together in the same environment, alternating order when possible. This reduces time-drift effects, though it does not replace workload control.

## 20. Controlling data and workload for GC/memory measurement

When measuring the JVM, input data directly drives allocation and object lifetime.

### Allocation behavior

- Small payloads can create many small objects.
- Large payloads can create large object graphs and buffers.
- Varying collection sizes can trigger resizing and copying.
- String lengths/encodings affect allocation.
- Serialization/deserialization creates temporary objects.
- Cache key cardinality affects retained memory.

### Object lifetime

A workload with many short-lived objects creates allocation churn. A workload where caches/queues hold objects longer increases the live set. Two profiles with identical allocation rates can still exhibit different GC behavior due to differing lifetimes.

### Dataset-to-heap ratio

Record the working-set-to-heap and cache capacity ratios. If the test dataset fits in heap while the production working set is much larger, GC/latency results will not be representative.

### Observing with tools

- GC logs: allocation/collection patterns, pauses, heap before/after.
- JFR: allocation sampling, object allocations, GC, and thread events.
- Heap dump: retained objects, dominators, and GC roots.
- NMT/`BufferPoolMXBean`: native/direct memory.
- OS metrics: RSS/PSS, mappings, and cgroup usage.

Do not collect every dump on every run. Choose tools based on hypotheses and account for overhead.

## 21. Load generator and test environment

The load generator is part of the experiment. If it lacks CPU, network, or connection capacity, service numbers will be wrong.

### Signs of a generator bottleneck

- Generator CPU nears saturation.
- Offered rate fails to reach target.
- Generator network/interface saturates.
- Client-side queues grow.
- Generator-side connection pools exhaust.
- Generator-measured latency rises without corresponding server-side trace increases.
- Generator experiences GC pauses or thread contention.

### Isolate the generator and system under test

If possible, run the generator on a separate host or isolated resources. Record generator CPU/memory/network and verify it can generate offered load higher than the measurement target.

### Clocks and timestamps

For end-to-end measurements across multiple hosts, clocks must be adequately synchronized. For intra-process latency, use a suitable monotonic clock. Never use wall-clocks that can jump to measure durations.

### Environment noise

Record CPU steal/noisy neighbors, thermal throttling, disk contention, network congestion, background jobs, and autoscaling events. If baseline and candidate ran under different conditions, note the limitation on conclusions.

## 22. Creating a reproducible test manifest

Every test run should have a manifest specifying the exact conditions that produced the results.

~~~yaml
test:
  name: api-mixed-workload
  version: 3
  seed: 481516
  duration:
    warmup: criteria-based
    measurement: 15m
  load:
    model: open-loop
    profile: ramp-then-steady
    target_rate: 800
    units: requests_per_second
  request_mix:
    get: 0.60
    search: 0.25
    update: 0.10
    create: 0.05
  data:
    dataset_id: catalog-v7
    records: 2000000
    key_distribution: skewed
    cache_state: warm
  runtime:
    jdk: recorded-at-run-time
    flags: recorded-at-run-time
    cpu_limit: recorded-at-run-time
    memory_limit: recorded-at-run-time
~~~

This is an illustrative structure, not a mandatory standard schema. Do not record secrets or sensitive data in the manifest.

### What to archive alongside the manifest

- Artifact commit and image digest.
- JDK vendor/version/build.
- JVM flags and collector.
- Dataset ID, generator version, and seed.
- Load tool version/configuration.
- CPU/memory limits and host class.
- Reset/warm-up/steady-state criteria.
- Raw metrics, logs, and recording references.
- Run start/end timestamps and operator/automation identity.

## 23. Example: API workload with cache and key skew

Suppose a catalog API has 60% get, 25% search, 10% update, and 5% create. Production has 2 million products and skewed key distribution: popular products receive most requests.

### Unrepresentative test

- Dataset has only 10,000 products.
- Keys are uniformly distributed.
- Cache is always fully preloaded.
- Only the get endpoint is called.
- Search payloads are always small.
- Load is constant at a low rate.

Results may show higher cache hits, less contention, and lower latency than production.

### More representative test

- Use a dataset with production-like cardinality and index size.
- Preserve key skew based on observed histograms.
- Distribute search payloads by percentiles.
- Mix get/search/update/create at target proportions.
- Include cold cache, warm cache, and invalidation phases.
- Run a ramp to peak and soak after passing the steady-state gate.
- Monitor hit ratio, eviction, queues, p99, allocation, GC, and RSS.

### Decision question

If p99 increases when key skew is enabled without much increase in average CPU, inspect lock/cache segment contention and shard hotspots before switching collectors.

## 24. Example: batch worker processing large files

A worker reads files, parses records, validates, and writes to a database. A test using only small files may finish before heap, GC, or the database reaches a representative state.

### Data design

- Small, medium, and large files matching production percentiles.
- Ratio of valid/invalid records.
- Optional fields and records with missing data.
- Cardinality and duplicate keys.
- Batch sizes.
- Read/write ratios and index behavior.
- Records per partition.

### Load design

- Single worker and multiple workers.
- Controlled batch size steps.
- Dataset larger than working memory if production requires streaming.
- Soak across multiple batches.
- Spikes or mid-batch restarts to measure checkpoint/recovery.

### Metrics

- Records/second and completion time.
- CPU-seconds/record.
- Allocation bytes/record.
- Heap live set and GC overhead.
- Direct/native memory.
- Database throughput, locks, and commit latency.
- Backlog, retries, and checkpoint recovery time.

## 25. Example: determining steady state for a JVM service

Suppose a service starts with an empty cache and JIT has not yet compiled hot paths.

| Phase | Signs | Action |
|---|---|---|
| Startup | Class loading, framework init, dependency connect | Record time-to-ready |
| Early traffic | JIT compilation, cache fill, pool warm-up | Do not use as steady-state samples yet |
| Stabilizing | Rising throughput, rising hit ratio, fluctuating queues | Keep observing |
| Candidate steady state | Throughput/latency/cache/heap repeat within tolerance | Start measurement window |
| Drift | Queues, heap live set, or RSS grow continuously | Do not treat as steady state; investigate |
| Recovery | After spike, queues drain and caches restabilize | Measure recovery time |

### Rule

Do not discard all bad metrics during warm-up. If startup/warm-up is a service goal, that phase itself is what needs measurement. Only exclude it from steady-state measurements when the question being asked is steady-state performance.

## 26. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a single fixed payload | Ignores size distribution and tail | Use histograms/buckets |
| Dataset too small | Cache and working set unlike production | Keep appropriate scale/cardinality |
| Uniform keys when production is skewed | Misses hot key/partition contention | Generate distributions from telemetry |
| Testing only warm cache | Misses cold start/invalidation | Separate cold, warm, and steady cache |
| Testing only one endpoint | Wrong request mix | Use mixed workloads |
| Using only constant load | Ignores bursts and recovery | Add ramp, spike, soak |
| Fixed-second warm-up | May measure before/after steady state | Use steady-state criteria |
| Calling startup "warm-up" | Confuses class loading/JIT/cache behavior | Separate startup, warm-up, and measurement |
| Underpowered generator | Underestimates capacity | Monitor generator and isolate resources |
| Closed-loop masks overload | Offered load drops when service slows | Use open-loop when appropriate |
| Not resetting state between runs | Candidate inherits different cache/JIT state | Use consistent reset/warm-up protocols |
| Using uncontrolled sensitive data | Privacy/security risk | Synthetic/masked data and access controls |
| Taking only the average | Hides tail and drift | Percentiles, histograms, and time series |
| Calling every state "steady state" | Hides leaks, queue buildup, or autoscaling | Check trends and stationary behavior |

## 27. Checklist for designing workload and steady-state tests

### Before running

- [ ] Benchmark question and conclusion scope are defined.
- [ ] Request/operation mix is documented.
- [ ] Payload size distribution is selected.
- [ ] Dataset scale, cardinality, and key skew are selected.
- [ ] Working set and cache state are defined.
- [ ] Read/write ratio and dependency behavior are documented.
- [ ] Arrival pattern, concurrency, and bursts are selected.
- [ ] Open-loop/closed-loop and coordinated omission handling are chosen.
- [ ] Seed, dataset version, and test manifest are prepared.
- [ ] Privacy and data access permissions are verified.

### During execution

- [ ] Monitor offered/accepted/completed/successful rates.
- [ ] Monitor latency percentiles and sample count.
- [ ] Monitor queue depth and backlog.
- [ ] Monitor CPU, throttling, and generator saturation.
- [ ] Monitor heap/live set/allocation/GC.
- [ ] Monitor RSS/PSS/direct/native/cgroup memory.
- [ ] Monitor cache hit/miss/eviction and connection pools.
- [ ] Mark startup, warm-up, steady-state, and recovery phases.
- [ ] Do not start measurement before steady-state criteria are met.

### After running

- [ ] Save raw results, logs, JFR, and test manifest.
- [ ] Record all environmental differences.
- [ ] Verify dataset/generator seed and artifact identity.
- [ ] Compare multiple runs and inspect noise.
- [ ] Document representativeness limits of the workload.
- [ ] Do not conclude steady state if queues or resources are still drifting.

## 28. Self-check exercises

### Exercise 1: Dataset smaller than production

A search service is benchmarked with 50,000 records, while production has 20 million records and a much larger index.

**Question:** Which metrics may be skewed? How would you scale up the dataset and which distributions should be preserved?

**Hint:** Cardinality, index size, working set, cache hits, query plans, and memory footprint.

### Exercise 2: Key skew

In production, 10% of keys receive 80% of requests, but the test uses a uniform distribution.

**Question:** Which bottlenecks might be missed? Propose a skewed test profile.

**Hint:** Hot cache keys, lock contention, partition hotspots, and database row contention.

### Exercise 3: Warm-up too short

A benchmark starts measuring right after the service reaches readiness. p99 drops gradually over the next 5 minutes.

**Question:** Why does readiness not prove steady state? Which metrics must be observed?

**Hint:** JIT compilation, cache hit ratio, connection pools, throughput/latency trends, and heap/GC cycles.

### Exercise 4: Growing queue under steady load

Offered load is held at 1,000 requests/second, yet queue depth grows continuously and completed throughput reaches only 900.

**Question:** Is the system in steady state? What will happen to memory and latency?

**Hint:** Arrival rate exceeds service rate; the queue is unstable, requests hold objects, and memory grows.

### Exercise 5: Closed-loop fails to reproduce overload

Production suffers p99 spikes during traffic bursts, but a closed-loop benchmark produces no similar spike.

**Question:** What might the load model be hiding? Choose an alternative model.

**Hint:** Open-loop arrival rate, burst profiles, and coordinated omission.

### Exercise 6: Soak test reveals rising RSS

Heap live set is stable, yet RSS grows slowly over 4 hours.

**Question:** What data should be collected to distinguish native leaks, allocator retention, mapped files, and cache growth?

**Hint:** NMT diff, `BufferPoolMXBean`, thread count, `smaps`/PSS, cgroup `memory.stat`, and trends.

### Exercise 7: Designing a test manifest

Design a manifest for a multi-tenant API with a read/write mix, skewed payloads, caching, and time-of-day traffic.

**Question:** How will you capture seed, dataset, request mix, arrival pattern, cache state, warm-up gate, and measurement window?

**Hint:** Version all inputs and steady-state criteria; do not record only total request count.

## 29. Key takeaways for defining representative load and steady state

A measurement is actionable when you can answer five questions:

1. **What load is being generated?** Request mix, arrival rate, concurrency, bursts, retries, and dependency behavior.
2. **What data is being processed?** Payload distribution, dataset scale, cardinality, skew, locality, and working set.
3. **What phase is the process in?** Cold start, warm-up, steady state, saturation, soak, or recovery.
4. **What proves the measurement state is valid?** Throughput, latency, queues, CPU, heap, GC, caches, and dependencies no longer drift beyond defined tolerances.
5. **Is the measurement reproducible?** Artifacts, JDK, flags, dataset version, seed, load profile, environment, and test manifest are fully archived.

A representative workload does not have to duplicate every production detail; it must preserve the characteristics that alter processing cost and resource state. Nor is steady state a fixed interval after startup; it is a state confirmed by data. Only when load, data, and runtime phase are controlled can you fairly compare baseline against candidate and know whether results apply to the running service.
