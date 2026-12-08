# Benchmarking: Choosing Load, Data, Warm-Up Time, and Cache State

A benchmark result is meaningful only when it reflects the actual conditions the system must serve. The very same program may achieve massive throughput with small data sitting entirely in RAM, yet run far slower when the working set exceeds cache, data is skewed, or many clients send concurrent requests. Too short a run may measure only startup time; too long a run without controlled cache state may blend disparate conditions into a single number.

**Benchmarking** is the process of executing a controlled workload, collecting metrics, and comparing results to answer a specific performance question. Before running, you must choose a representative load, suitable data, warm-up duration, and cache state. Those choices determine what state the system is measured in and how far results generalize to reality.

This lesson belongs to the **Performance** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects CPUs, memory, caches, operating systems, storage, and networking to build a repeatable benchmarking process. You will learn how to separate warm-up from measurement, model load appropriately, prepare realistic data, and interpret results alongside latency, throughput, and resource metrics.

After this lesson, you will be able to:

- Define the question and metrics to measure before running a benchmark.
- Select a representative workload by request type, arrival rate, concurrency, and operation mix.
- Distinguish open-loop and closed-loop load generation.
- Prepare datasets with appropriate size, distribution, and working set.
- Explain warm-up, steady state, and cold-start measurement.
- Distinguish cold cache, warm cache, and mixed cache states.
- Select run duration, repetition count, and result aggregation methods.
- Recognize coordinated omission, overly short benchmarks, and sources of noise.
- Record environment, configuration, and tools so results are reproducible.
- Design a controlled benchmark and evaluate its results cautiously.

## 1. What Does a Benchmark Measure?

A benchmark is a targeted experiment. It can measure a function, a service, a storage subsystem, a network link, or a complete application. The clearer the scope, the easier results are to interpret.

### 1.1. Microbenchmarks vs. End-to-End Benchmarks

- **Microbenchmarks** measure a small operation, such as a hash calculation, a memory allocation, or a system call. They help compare implementations within narrow constraints.
- **Component benchmarks** measure a subsystem such as a database, cache server, filesystem, or network stack.
- **End-to-end benchmarks** measure a workflow from client across components to final output, including network, queues, application, storage, and dependencies.

Microbenchmarks are useful for isolating local costs, but do not automatically predict full-application performance. Speeding up an operation by 20% may yield no noticeable change if it accounts for only 1% of request time.

### 1.2. Benchmarking vs. Monitoring

Monitoring observes a live system running in production. Benchmarking replays or generates a controlled load to measure behavior under defined conditions.

Both complement one another:

- Monitoring reveals real workloads, peak hours, request distributions, and real limits.
- Benchmarking tests hypotheses and compares configurations under repeatable conditions.
- Production telemetry confirms whether benchmark results mirror the real system.

### 1.3. Start with a Specific Measurement Question

A good question specifies the system, load, metrics, and conditions:

- "With 70% reads, 25% writes, and 5% search queries, what throughput does the service achieve while keeping p99 below 100 ms?"
- "When the working set grows from 2 GB to 20 GB, how do cache hit rate and query time change?"
- "Does a new release cut CPU time per request while keeping p95 and error rates within limits?"

Asking "how much faster is the machine?" is too vague without defining the workload and yardstick.

## 2. Choose Metrics Before Choosing Load

No single metric captures every performance dimension. Select metrics aligned with system goals.

### 2.1. Latency

**Latency** is the time a unit of work takes from a defined start point to completion. For request/response flows, latency is commonly measured from when the client sends the request to when it receives the complete response.

Report the latency distribution rather than just a single average:

- p50: 50% of requests finish in this time or faster.
- p90/p95: reflects most requests while still revealing the slow tail.
- p99/p99.9: captures tail latency, sensitive to queueing, pauses, and contention.
- Maximum: helpful for spotting extreme events, though highly sensitive to outliers and sample size.

An average can hide a small group of very slow requests. For example, p50 is 8 ms while p99 is 800 ms; user experience may still suffer despite a low mean.

### 2.2. Throughput

**Throughput** is the number of work units completed per unit of time, such as requests/s, transactions/s, records/s, or MB/s. Distinguish offered load (submission rate) from achieved throughput (completion rate).

When a system overloads, offered load may continue climbing while achieved throughput fails to keep up; queues and latency grow, and error rates may climb.

### 2.3. Resources and Efficiency

Resource metrics help explain root causes:

| Category | Example Metrics | Question Answered |
| --- | --- | --- |
| CPU | CPU utilization, cycles, instructions, IPC | Is CPU the bottleneck? |
| Memory | RSS, heap, allocation rate, page faults | Does the working set exceed RAM? |
| Cache | Hit rate, miss rate, eviction | Is data reused effectively? |
| Storage | IOPS, bandwidth, queue depth, I/O latency | Is the device or I/O queue saturated? |
| Network | Throughput, RTT, retransmissions, packet loss | Is the link limited or dropping packets? |
| Runtime | GC pauses, thread counts, context switches | Is the runtime or scheduler causing pauses? |
| Service | Error rate, timeouts, queue age | Is the system rejecting or delaying work? |

A metric needs units, scope, and a measurement interval. For instance, 80% CPU on one core differs completely from 80% CPU across a 32-core host.

### 2.4. Set SLOs and Success Criteria

Before running, define required thresholds:

- Minimum throughput.
- Maximum p95/p99 latency.
- Maximum error rate.
- CPU and memory within budget.
- Batch or job completion within deadline.

Without clear success criteria, it is tempting to pick the configuration with peak throughput even when latency or errors are unacceptable.

## 3. Selecting a Representative Workload

A workload describes the work the system must perform. A sound workload reproduces not just total request count, but operation types, data sizes, ordering, arrival rates, and concurrency.

### 3.1. Operation Mix Distribution

Example API workload:

| Request Type | Assumed Share | Characteristics |
| --- | ---: | --- |
| Read by ID | 70% | Small payload, often hits existing data |
| Update record | 20% | Writes storage and updates indexes |
| Search | 8% | May scan or query indexes |
| Create new | 2% | Assigns ID, validates, and writes metadata |

If a benchmark runs reads only, it may miss locks, write amplification, WAL, replication, and cache invalidation. Operation ratios should come from telemetry or business requirements; assumed numbers must be explicitly stated.

### 3.2. Request and Response Sizes

Avoid uniform payload sizes if production follows a different distribution. Specify:

- Small, medium, and large payloads.
- Size percentiles such as p50/p95/p99.
- Share of requests with empty bodies, small bodies, or file/blob attachments.
- Compressibility of data.
- Response sizes and returned item counts.

Large payloads impact copying, allocations, serialization, network segmentation, and memory bandwidth. Easily compressible payloads can make compression benchmarks diverge sharply from incompressible random payloads.

### 3.3. Read/Write Mix and Locality

Read/write ratios affect caching, storage, and locks. You must also specify whether access exhibits locality:

- **Uniform:** keys have roughly equal access probabilities.
- **Zipfian/skewed:** a set of hot keys receives far more accesses.
- **Sequential:** accesses follow a nearly contiguous order.
- **Random:** access locations are scattered.
- **Temporal locality:** recently accessed data is likely to be accessed again soon.

Two workloads both running 80% reads and 20% writes can generate vastly different loads if one concentrates on hot keys while the other accesses random keys across the entire dataset.

### 3.4. Concurrency and Arrival Rate

Document client counts, thread counts, connection counts, and request arrival rate. "100 clients" does not automatically equal 1,000 requests/s: each client may send sequentially, await responses, or issue requests in parallel.

Specify:

- Target concurrency.
- Offered arrival rate (requests/s).
- Think time between operations.
- Connection count and connection reuse policy.
- Burst intensity and intervals between bursts.

### 3.5. Trace-Based Workloads

Trace replay reproduces real operation sequences and inter-arrival times from a live system. When using traces, strip sensitive data, anonymize identifiers, manage trace size, and verify authorization to use the data.

Traces also have limits: they capture one specific period and environment; verbatim replay may fail to reflect real client behavior when latencies or error rates change.

## 4. Load Generation Models: Closed-Loop vs. Open-Loop

How a load generator issues requests heavily affects results. Two common models are closed-loop and open-loop.

### 4.1. Closed-Loop Load

In a **closed-loop** model, each client sends a request and waits for the response before sending the next. With N clients, in-flight requests are generally capped at N.

```text
Client 1: send A -> wait response -> send B -> wait
Client 2: send C -> wait response -> send D -> wait
Client 3: send E -> wait response -> send F -> wait
```

Closed-loop fits scenarios where real client behavior genuinely depends on prior responses, such as users waiting for an action to finish before clicking again. However, when the server slows down, clients automatically send fewer requests. Offered load drops with response speed, which can mask overload.

### 4.2. Open-Loop Load

In an **open-loop** model, the generator schedules requests according to an arrival rate largely independent of response time—for example, firing 1,000 requests per second even as the server slows down.

```text
Clock / arrival schedule
  t=0 ms     send request A
  t=1 ms     send request B
  t=2 ms     send request C
  ...
  responses arrive on their own timeline
```

Open-loop is valuable for testing a system under a fixed arrival rate, especially when finding saturation points. The generator itself must have sufficient capacity; if the generator becomes congested, results no longer reflect the target arrival rate.

### 4.3. Coordinated Omission

**Coordinated omission** occurs when a load generator sends the next request only after the previous one completes, preventing periods of system slowdown from being fully captured in latency numbers.

For instance, suppose the planned schedule is one request every 10 ms. The server stalls for 1 second. A closed-loop generator holds only one request waiting and resumes only after receiving that response; the stream of requests that ought to have arrived during that second is never generated. Histograms miss the wait times real clients would have suffered.

To mitigate this:

- Use open-loop when the goal is maintaining a fixed arrival rate.
- Record both scheduled send time and actual send time.
- Measure queueing delays and schedule-delayed requests.
- Use load generators with coordinated-omission correction and understand how the tool computes latency.

Open-loop also needs backlog bounds and a policy when the generator falls behind; otherwise the load generator itself can accumulate an unbounded queue.

### 4.4. Choosing the Model for the Question

| Question | Typically Suitable Model |
| --- | --- |
| Fixed number of concurrent users cycling request/response | Closed-loop |
| Service receiving independent incoming traffic rates | Open-loop |
| Finding the saturation point by arrival rate | Controlled open-loop |
| Measuring a single user session experience | Closed-loop or behavior-driven trace |
| Testing queues under bursts | Open-loop with a defined burst profile |

You can run both models to examine the system from two perspectives, but never compare their outputs as if the load conditions were identical.

## 5. Preparing Benchmark Data

Data is part of the workload. An overly small or overly simplistic dataset can make a system look far faster than it is in reality.

### 5.1. Dataset Size and Working Set

**Dataset size** is the total volume of data used by the benchmark. **Working set** is the portion actually accessed frequently during the measurement window.

Size data according to the question:

- Dataset fits in L1/L2/L3 cache: suited for measuring hot paths or microbenchmarks.
- Dataset exceeds LLC yet fits in RAM: highlights DRAM access and memory locality.
- Dataset exceeds RAM or accesses large files: triggers page faults and storage I/O.
- Dataset with large indexes: tests index caching, page tables, and metadata.

These boundaries are not absolute; shared caches, NUMA, compression, memory mapping, and storage subsystems can alter effective working set sizes relative to file size.

### 5.2. Data Distribution

Datasets should preserve characteristics affecting algorithms:

- String lengths, record sizes, and null field ratios.
- Key cardinality and duplication levels.
- Value distributions and skew.
- Data compressibility.
- Ratio of new inserts to updates.
- Fragmentation and physical ordering when benchmarking storage.

For instance, an index over a column with 10 distinct values behaves very differently from one with millions of unique values. Random data can also skew compression ratios and cache hit rates.

### 5.3. Synthetic Data vs. Production-Derived Data

**Synthetic data** is easy to generate, repeatable, and exact in size. Yet synthetic datasets may lack real-world correlations, skew, and distribution nuances.

**Production-derived data** is more representative when properly sanitized and anonymized. Remove personal/sensitive information, secrets, tokens, real identifiers, and unauthorized content before bringing it into benchmark environments.

A practical approach generates synthetic data matching production statistics—sizes, distributions, cardinality, skew, and access frequencies—instead of copying raw live data.

### 5.4. Avoid Mixing Data Generation Costs into Measurements

If your goal is measuring queries, keep dataset generation, data loading, and connection setup out of query measurement windows. Separate phases:

1. Generate and load data.
2. Build indexes or prepare required structures.
3. Verify data integrity.
4. Warm up if benchmarking a warm state.
5. Open the measurement window.

If your goal is measuring import or ingest speed, then data generation/loading is part of the workload and should be included.

### 5.5. Data Reuse and Repeatability

Record the generator seed, generator version, record count, byte size, and checksums if needed. If every run uses different data, performance differences may stem from the data rather than software changes.

For write workloads, decide whether to reset the dataset between runs or continue on the same state. Overwriting the same keys creates hot caches and index patterns distinct from continuously inserting new keys.

## 6. Warm-Up Time and Steady State

A program does not necessarily achieve steady-state performance right after startup. Components need time to load code, open connections, allocate memory, populate caches, and reach stable load behavior.

### 6.1. What Happens During Warm-Up

Warm-up can involve:

- Runtime/JIT compiling hot code paths.
- Loader paging shared libraries and pages into memory.
- CPU instruction and data caches populating with the working set.
- Database buffer pools loading data/index pages.
- Connection pools creating and reusing connections.
- DNS, TLS sessions, TCP congestion windows, and route/neighbor caches warming up.
- Storage controllers, filesystems, and devices reaching steady operating state.
- Garbage collectors, allocators, and thread pools settling into normal cadence.

Not every workload involves all of these. Understand the stack being measured to know what warm-up covers.

### 6.2. Warm-Up Is Not a Fixed Number

Running a 30-second warm-up does not guarantee stability. A large database might need several minutes for its buffer pool to reach a representative state; a microbenchmark might need only a few thousand loop iterations for JIT optimization.

Define warm-up completion by criteria:

- Throughput and latency show no major upward/downward drift across consecutive windows.
- CPU utilization, allocation rate, and GC pauses stabilize into steady patterns.
- Cache hit rates or page fault rates stabilize for the workload.
- Queue depth and active connection counts stop climbing monotonically.

Stability thresholds must be defined upfront or clearly documented in reports. Never discard bad intervals merely because they make results look worse.

### 6.3. Separating Warm-Up from Measurement

A typical workflow:

1. Start the application and dependencies.
2. Run the warm-up workload using the selected profile.
3. Wait until steady-state criteria are satisfied.
4. Reset measurement counters or open a fresh recording window.
5. Run measurement for the planned duration.
6. Stop load and save results.

Warm-up should match the operation and data distribution of the measurement phase when targeting warm steady state. Warming up with completely different data can populate caches unrepresentatively for measurement.

### 6.4. Cold-Start Is a Separate Benchmark

If the question is "how long does the first request after startup take?", measure cold start directly. Do not strip startup time or warm up before that first request.

Report metrics separately:

- Startup time: process start until service readiness.
- First-request latency: latency of the very first request.
- Warm steady-state latency: latency after stabilization.

Averaging these three together produces ambiguous numbers.

## 7. Cache States: Cold, Warm, and Mixed

Caches exist across many layers. "Cold cache" must specify which layer is cold; clearing the OS page cache does not clear CPU caches, database caches, device caches, or proxy caches.

### 7.1. Common Cache Layers

| Layer | Cached Content | Impact When Cold |
| --- | --- | --- |
| CPU L1/L2/L3 | Instruction and data cache lines | Cache misses, slower accesses to outer cache/RAM |
| TLB | Virtual-to-physical translations | TLB misses and page-table walks |
| OS page cache | File contents and filesystem pages | Triggers storage reads |
| Database buffer pool | Data and index pages | Queries read more frequently from storage |
| Application cache | Results, objects, or metadata | Cache misses and downstream queries |
| Proxy/CDN cache | Responses or static content | Requests reach origin servers |
| Device/controller cache | Recent blocks and I/O commands | Latency rises without cache hits |

### 7.2. Cold-Cache Benchmarks

Cold-cache benchmarks measure behavior when data is absent from the target cache. They illuminate first-access costs or workloads with large working sets and low locality.

To describe a cold run, specify:

- Which cache layers were chilled or reset.
- Whether the dataset or working set changed.
- Whether device and application caches were retained.
- Whether hosts rebooted or services restarted between runs.
- Whether the first read includes device spin-up or initialization time.

Never flush system-wide caches on a production machine just to run a cold benchmark. Doing so disrupts other workloads and can cause outages. Use isolated test hosts or controlled test-environment mechanisms.

### 7.3. Warm-Cache Benchmarks

Warm-cache benchmarks measure performance when frequently accessed data resides in the target cache. They mirror high-locality workloads or steady-state services.

To warm properly, replay the exact access distribution beforehand rather than sequentially scanning an arbitrary file. If the dataset exceeds cache capacity, do not assume everything fits; document the active working set and realistic hit rates.

### 7.4. Mixed-Cache Benchmarks

Production commonly runs in a mixed state: some data is hot while the rest is cold or rarely touched. Mixed-cache benchmarks can reproduce this by:

- Defining a hot key set with a target access share.
- Fitting the hot working set inside part of the cache.
- Periodically accessing cold keys or newly inserted data.
- Modeling skew and locality from traces.

For example, 80% of requests touch 20% hot keys, while 20% touch the remaining data. This is merely an assumed profile; pull real distributions from telemetry whenever possible.

### 7.5. Do Not Confuse Cache Hit Rate with Application Speed

A high hit rate does not guarantee low latency if cache lookups suffer lock contention, serialization overhead, or network hops. Conversely, a low hit rate need not make an application slow if missed data still sits in RAM or fast storage.

Always measure hit rate alongside user-facing latency and throughput.

## 8. Choosing Run Duration and Repetitions

A benchmark must run long enough to get past startup noise and capture steady behavior, though longer is not always better.

### 8.1. Why Overly Short Runs Mislead

Too short a run can:

- Measure mostly startup, JIT, or connection setup.
- Collect too few requests to estimate p95/p99.
- Get skewed by a single burst or scheduling event.
- Miss periodic events like GC, compaction, checkpoints, or flushes.
- Fail to give queues and caches time to reach representative states.

### 8.2. Why Multiple Repetitions Are Needed

A single run can be skewed by background jobs, CPU frequency scaling, thermal throttling, network jitter, or storage housekeeping. Repetition reveals variability.

Best practices:

- Run multiple independent repetitions with the same configuration.
- Preserve or reset state between runs according to your chosen protocol.
- Report the median and dispersion across runs.
- Document total runs and any discarded runs along with reasons.

No single repetition count fits every benchmark. Stable microbenchmarks may take less time; distributed or tail-latency benchmarks need larger sample sizes.

### 8.3. Enough Samples for Percentiles

p99 is the 99th percentile, requiring many observations to estimate the tail stably. With only 100 requests, p99 depends on virtually one or two extreme samples and fluctuates wildly. Reliable p99 analysis often requires tens of thousands of samples or more depending on variance and desired confidence.

Percentiles computed from a merged histogram can differ from averaging per-window percentiles. Record the aggregation method, sample count, and histogram tool.

### 8.4. Confidence Intervals and Outliers

Results should communicate dispersion rather than a single point. Use confidence intervals or bootstrapping for appropriate metrics, especially when comparing two versions.

Never strip outliers arbitrarily just because they are slow. First classify whether an outlier is:

- A real workload event (GC pause, I/O stall, queue burst).
- Unwanted environmental interference.
- A load-generator or instrumentation bug.

If you exclude any sample, document the criteria and reason; otherwise you risk hiding the exact incidents real users will face.

### 8.5. Match Duration to System Cycles

If a system checkpoints every 5 minutes, compacts every 10 minutes, or autoscales on 1-minute windows, a 20-second benchmark misses those behaviors entirely. Run long enough to cover relevant cycles or measure those phases explicitly.

## 9. Controlling the Test Environment

Benchmarks compare fairly only when variables outside the test variable are held steady or documented.

### 9.1. Hardware and Operating System

Record:

- CPU model, core/SMT counts, caches, and memory capacity.
- NUMA topology and CPU affinity if applied.
- RAM type, storage devices, network interfaces, and link speeds.
- OS, kernel, driver, and firmware versions.
- CPU governor, turbo state, power limits, and thermal state.

CPUs scale frequency dynamically with load and temperature. If one run starts in turbo and another suffers thermal throttling, execution times are not directly comparable.

### 9.2. Software and Configuration

Record compiler/runtime versions, build flags, dependencies, database versions, kernel parameters, connection pools, thread counts, cache sizes, and service configs.

Minor changes—such as enabling debug logging, swapping allocators, or altering GC policies—can dramatically shift results.

### 9.3. Load Generator Machine

The load generator is itself a system that needs control. It can bottleneck on CPU, network, file descriptors, or memory. If the generator saturates before the server, achieved server throughput will be underestimated.

For network benchmarks, verify:

- The generator has ample CPU and NIC capacity.
- The NIC is not saturated.
- RTT and packet loss between generator and server.
- TLS, DNS, and connection reuse match the target scenario.
- Whether multiple generators are needed to drive target load.

### 9.4. Interference from Other Workloads

Background backups, antivirus scans, log rotation, compaction, cron jobs, and other tenants compete for CPU, memory, storage, or network.

Use isolated hosts for controlled benchmarks, or intentionally measure realistic contention if sizing capacity for shared hosts. Either way, state it clearly.

### 9.5. Virtualization and Containers

Containers share the host kernel; CPU quotas, memory limits, cgroups, noisy neighbors, and storage drivers affect performance. VMs add hypervisor scheduling, virtual NICs, and virtual storage layers.

Record CPU/memory limits, requests, quotas, host contention, volume types, and runtime settings. Never compare bare metal directly against VMs or containers as if environments were identical.

## 10. Instrumentation and Measurement Overhead

Measuring consumes resources too. Per-request logging, full-span tracing, or continuous stack profiling can alter the very workload being measured.

### 10.1. Choosing Appropriate Instrumentation

- Lightweight counters and histograms suit continuous collection.
- Sampling profilers suit locating CPU hotspots.
- Tracing helps decompose latency across services, provided sampling rates are controlled.
- Packet captures and syscall tracing can impose heavy overhead at high loads.

Enabling heavy instrumentation in one run and disabling it in another invalidates direct comparisons.

### 10.2. Time Synchronization

When measuring across machines, clocks must be synchronized closely enough to correlate events. However, calendar wall clocks can jump due to time adjustments; measure durations within a single process using a monotonic clock to avoid clock-step errors.

State clearly whether metrics are measured client-side or server-side. Client latency includes network and queueing time; server processing time may exclude client wait before the request reaches the server.

### 10.3. Prevent the Load Generator from Becoming the Bottleneck

Monitor CPU, memory, network, and queues on the generator. If the generator cannot sustain the scheduled rate, add generator hosts or trim request-generation overhead; never conclude the server hit its limit when the generator saturated first.

### 10.4. Choosing Tools by Measurement Type

| Goal | Common Tools | Details to Document |
| --- | --- | --- |
| HTTP request/response | `wrk`, `wrk2`, trace replay tools | Load model, connection count, arrival rate, TLS, latency calculation |
| Network throughput | `iperf3` | TCP/UDP, stream count, duration, direction, RTT |
| Storage I/O | `fio` | Block size, read/write mix, queue depth, direct I/O, working set, cache |
| CPU counters | `perf stat` | Counted events, selected CPUs, permissions, duration |
| System resources | `vmstat`, `iostat`, `pidstat`, `sar` | Sampling interval and process/host scope |

Do not directly compare outputs from two tools if they measure different start/end boundaries or use different load models. For instance, a closed-loop HTTP tool and a constant-rate generator can produce different latencies and throughputs against the exact same server.

## 11. Reproducible Benchmark Procedure

A clear protocol enables others to reproduce runs and understand why results diverge.

### 11.1. Before Running

1. Write the benchmark question and success criteria.
2. Select workload, arrival model, concurrency, and request mix.
3. Prepare dataset, seed, working set, and data state.
4. Select cache state: cold, warm, or mixed.
5. Define warm-up and steady-state criteria.
6. Choose measurement duration, repetitions, and cooldown/reset steps.
7. Verify environment, configuration, and load-generator capacity.
8. Specify metrics, histograms, and aggregation rules.

### 11.2. During Execution

- Hold the load profile steady and record offered load.
- Mark the exact transition from warm-up to measurement.
- Collect latency distributions, throughput, error rates, and resource metrics.
- Watch queue depth, cache hits, GC, I/O, and network.
- Log any configuration changes, restarts, or anomalies.
- Abort or flag runs if the generator or SUT violates test conditions.

### 11.3. After Execution

- Save raw results and metadata.
- Reconcile sent, completed, failed, and timed-out request counts.
- Verify whether the dataset mutated unexpectedly.
- Aggregate percentiles and inter-run dispersion.
- Compare against baselines under matching conditions.
- Document limitations and uncontrolled factors.

### 11.4. Sample Benchmark Specification

```text
Goal:
  Compare API latency and throughput before/after change.

Workload:
  70% read, 20% update, 10% search
  Open-loop, 2,000 requests/s, max burst 3,000 requests/s
  Payload p50 1 KB, p95 8 KB

Dataset:
  5 million records, hot working set ~20%
  Fixed seed, synthetic data matching production distribution

Cache:
  Warm application cache and database buffer pool
  Page cache not reset between requests within a run

Warm-up:
  Run same workload until throughput and p99 stabilize

Measurement:
  10 minutes, 5 independent repetitions
  p50/p95/p99, throughput, error rate, CPU, memory, I/O

Conditions:
  Identical host, kernel, build, config, and load generator
```

Numbers in this template are illustrative, not universal recommendations. Tailor values to your system and objectives.

### 11.5. Save a Manifest Alongside Results

Each run should store a manifest alongside raw outputs:

```yaml
benchmark:
  name: api-read-mixed-cache
  build: "commit-or-build-id"
  host: "test-host-id"
  workload:
    model: open-loop
    arrival_rate_rps: 1000
    read_ratio: 0.8
    write_ratio: 0.2
  data:
    record_count: 5000000
    generator_seed: 42
    working_set: "20-percent-hot-keys"
  cache:
    state: warm
    warmup_profile: "same-as-measurement"
  measurement:
    warmup_seconds: 120
    duration_seconds: 600
    repetitions: 5
```

This schema illustrates condition tracking; adjust fields to your environment. Never embed tokens, passwords, personal data, or secrets in manifests. Save configs, tool versions, and raw histograms so aggregations can be audited later.

## 12. Example: Measuring a Data-Reading Service

Suppose an API reads records from a database and returns JSON. We need to know whether a new version improves latency under production workloads or merely runs faster when caches are hot.

### 12.1. Two Separate Questions

- Warm-cache: when popular keys sit in cache, how do p95 and throughput change?
- Mixed/cold access: when requests touch rarely accessed keys and a large working set, how do storage reads and tail latency behave?

Do not collapse both questions into one test, because cache states and bottlenecks differ.

### 12.2. Workload

Choose 80% reads following a Zipfian distribution and 20% random-key reads. Run open-loop at 500, 1,000, 1,500, and 2,000 requests/s to pinpoint where p99 begins climbing steeply.

Match payload and response sizes to observed distributions. Without telemetry, use an assumed profile and explicitly flag it so it is not mistaken for a production trace.

### 12.3. Dataset and Cache

Generate 10 million records, indexes, and a hot working set covering 20% of keys. Warm up with the exact access distribution prior to measurement. Then run a separate profile with target caches reset in the test environment to measure cold access.

Do not assume clearing the OS page cache chills the database buffer pool, CPU caches, and device caches. Describe and verify each layer separately.

### 12.4. Illustrative Results

| Profile | Offered Load | Achieved Throughput | p50 | p95 | p99 | Error Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Warm, level 1 | 1,000 req/s | 1,000 req/s | 7 ms | 15 ms | 28 ms | 0% |
| Warm, level 2 | 2,000 req/s | 1,850 req/s | 12 ms | 70 ms | 210 ms | 0.2% |
| Mixed, level 1 | 1,000 req/s | 960 req/s | 10 ms | 45 ms | 130 ms | 0.1% |
| Mixed, level 2 | 2,000 req/s | 1,300 req/s | 35 ms | 240 ms | 800 ms | 2.0% |

These hypothetical numbers illustrate reading outputs. In warm level 2, throughput falls behind offered load while tail latency jumps, hinting at emerging overload. Worse performance in the mixed profile may stem from cache misses and storage I/O, though cache hit rates, IOPS, queue depth, and I/O latency must confirm it before concluding.

## 13. Comparing Versions and Avoiding False Conclusions

### 13.1. Change Only One Primary Factor

When comparing two versions, keep workload, dataset, cache state, duration, hardware, and instrumentation identical. Changing code, CPU quotas, database indexes, and cache size together makes it impossible to attribute differences.

### 13.2. Use Baselines and Interleave Runs When Drift Exists

If the environment drifts over time, running A then B may test B under different temperatures or background load. Interleave A/B runs or re-run the baseline at the end to detect drift.

### 13.3. Compare Both Absolute and Relative Changes

For instance, p99 dropping from 100 ms to 80 ms is a 20 ms or 20% reduction. Throughput climbing from 1,000 to 1,200 req/s is a 20% increase. Reporting both absolute values and percentages clarifies real-world impact.

### 13.4. Do Not Confuse Correlation with Causation

CPU utilization dropping alongside latency does not prove a code change caused both. Offered load might have dropped or cache hit rate might have risen. Use supporting metrics and controlled experiments to establish cause.

## 14. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Dataset too small | Everything fits in cache, yielding overly optimistic results | Choose a representative working set |
| Measuring only small requests | Misses serialization, copies, and large network payloads | Use realistic payload distributions |
| Skipping warm-up | Mixes startup/JIT/cold caches into steady state | Separate warm-up from measurement |
| Concluding from a single run | Skewed by background jobs or thermal state | Repeat and report variability |
| Reporting only average latency | Hides tail latency | Report p50/p95/p99 and histograms |
| Using closed-loop for all goals | Offered load drops when server slows | Pick open-loop if fixed arrival rate is required |
| Ignoring coordinated omission | Underestimates delays during overload | Log scheduled times and use suitable load models |
| Not checking the load generator | Mistakes generator limits for server limits | Monitor and scale the generator |
| Omitting cache state | Runs occur under mismatched conditions | Define cold/warm/mixed per layer |
| Uncontrolled cache flushing | Alters multiple layers and disrupts other systems | Use isolated test environments and log actions |
| Heavy profiling on only one run | Instrumentation biases the comparison | Keep instrumentation consistent |
| Discarding outliers arbitrarily | Masks real pauses or incidents | Define exclusion criteria upfront and save raw data |
| Changing multiple variables at once | Cannot isolate root cause | Run controlled experiments |

## 15. Self-Check Questions

**Question 1.** Why define the benchmark question before picking a workload?

**Answer:** Because the objective dictates load profile, metrics, cache state, and measurement duration. If the question is vague, numerically accurate results may fail to answer the real problem.

**Question 2.** Distinguish offered load from achieved throughput.

**Answer:** Offered load is the rate of requests submitted; achieved throughput is the rate of work actually completed. Under overload, these two figures can diverge widely.

**Question 3.** How can closed-loop testing mask overload?

**Answer:** Clients wait for responses before sending the next request. When the server slows down, request submission slows down automatically, so the generator fails to sustain the initial arrival rate.

**Question 4.** What is coordinated omission?

**Answer:** A bias where a load generator skips requests that should have arrived while the system was stalled, causing latency histograms to underestimate tail latency.

**Question 5.** Why does a dataset need a representative working set?

**Answer:** Because cache hits, memory accesses, and storage I/O depend on the actively accessed portion of data. Overly small datasets turn every lookup into a cache hit and misrepresent production.

**Question 6.** What activities can warm-up include?

**Answer:** JIT compilation, loading code/pages, warming caches, filling connection pools, populating database buffer pools, and bringing queues/runtimes to steady state.

**Question 7.** How should cold cache and warm cache be documented?

**Answer:** Specify which cache layers were chilled or warmed, which dataset/working set was used, and which caches remained populated.

**Question 8.** Why does p99 need more samples than p50?

**Answer:** p99 represents the extreme tail of the distribution; with few requests, observations in that tail are too sparse for a stable estimate.

**Question 9.** Why must you monitor the load generator?

**Answer:** If the generator saturates on CPU, NIC, or memory, it cannot generate target load and will cause the benchmark to underestimate server capacity.

**Question 10.** If throughput increases while p99 breaches the SLO, can we conclude the new version is better?

**Answer:** No conclusion can rest on throughput alone. Evaluate latency, error rate, resources, and defined success criteria together.

## Key Takeaways

Reliable benchmarking starts with a clear question and a representative workload. Specify request types, payloads, locality, concurrency, arrival rates, and data; choose open-loop or closed-loop to match the behavior being modeled; control working sets and cache states; separate warm-up from measurement; run long enough and repeat to observe variance.

Report latency distributions alongside throughput, error rates, and resource metrics. Record hardware, software, configuration, load generators, instrumentation, and any reset actions. Avoid tiny datasets, overly short runs, coordinated omission, and arbitrary outlier removal. Any result applies only to the described workload and state; generalizing to production requires checking against telemetry and validating via controlled experiments.
