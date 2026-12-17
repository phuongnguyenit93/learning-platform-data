# Measuring Cold Start, Warm-up Phase, and Steady State

A program may take several seconds to become ready after launch, the first request may be slower than subsequent ones, and performance after running for a while may differ substantially from right after startup. Measuring only a single request or taking a single average easily leads to wrong performance conclusions. Accurate evaluation requires separating **cold start**, **warm-up**, and **steady state**, while explicitly defining the start time, end condition, and environment state.

This lesson belongs to the **Performance** chapter of the **RUNTIME_FUNDAMENTALS — Understanding runtimes independent of programming languages** module. In this module, runtime means program and software runtime in general, not belonging to a single programming language. The lesson explains types of cold start, why first runs differ from later ones, how to design warm-up workloads, how to recognize steady state, and how to design repeatable measurements. The goal is separating process startup time from serving readiness, distinguishing valid warm-up from overly warmed caches, and avoiding unstable measurements as proxies for long-term performance.

After this lesson, you can:

- Distinguish cold start, warm start, warm-up, and steady state.
- Identify cold starts at the process, container, host, runtime, or dependency level.
- Separate process initialization time, readiness time, and first-request latency.
- Recognize warm-up sources such as filesystem/page cache, DNS, connection pools, application caches, JIT, and runtime metadata.
- Design safe, repeatable warm-up workloads close to real traffic.
- Identify steady state using multiple signals rather than merely waiting a fixed duration.
- Measure p50/p95/p99, throughput, CPU, memory, GC, queues, and error rates per phase.
- Control cache state, test data, concurrency, and environment across runs.
- Separate cold-start performance from steady-state performance when comparing versions.
- Avoid biases where warm-up alters data or masks operational issues.

## 1. Three phases to distinguish

A software run can be observed across three phases:

- **Cold start:** the program starts from a state with little or no pre-prepared runtime state. Caches, connections, metadata, or system data may not yet be loaded.
- **Warm-up:** the program has started and is accumulating the state needed to process the workload efficiently. Caches populate, connections open, code paths execute, and the runtime may complete optimizations.
- **Steady state:** the workload and key metrics reach a relatively stable operating region under defined load conditions.

~~~mermaid
flowchart LR
    A["Cold start<br/>Initial state"] --> B["Warm-up<br/>Caches / connections / runtime"]
    B --> C["Steady state<br/>Stable workload behavior"]
    C --> D["Sustained operation<br/>Monitor drift and long-term load"]
~~~

This is an observational model; not every application has sharp boundaries between phases. Some programs reach steady state very quickly; others undergo multiple warm-up waves or periodic state shifts.

### 1.1. Cold start has no single definition

"Cold" must specify which state is fresh. Examples:

- A new process on a host that has been running for a long time.
- A new container on a node with a warm filesystem/page cache.
- A freshly booted host or VM.
- A new runtime while the database and dependencies already hold warm connections/caches.
- A newly created serverless instance while image/runtime artifacts are already cached in infrastructure.

These scenarios do not carry the same startup cost. When reporting results, specify at which layer the start was cold.

### 1.2. Warm-up is not necessarily a separate step

Warm-up can happen:

- Naturally via live traffic.
- Proactively via synthetic requests or background tasks.
- During startup before readiness is announced.
- After the instance begins receiving traffic, while some code paths or caches remain unused.

A system may be ready to serve before warm-up completes. In that case, early requests may still be slower.

### 1.3. Steady state does not mean every metric stands still

In steady state, CPU, memory, request rate, and latency still fluctuate. It means metrics exhibit a stable distribution or trend within the chosen workload and observation window, not identical values.

## 2. Define timing milestones before measuring

A benchmark is meaningful only when you know what the start and end clocks measure.

Common milestones:

1. Process creation requested.
2. Process begins executing.
3. Runtime initialization starts/ends.
4. Application initialization starts/ends.
5. Listener/socket begins accepting connections.
6. Readiness check succeeds.
7. First request accepted.
8. First request completed.
9. Warm-up workload completes.
10. Metrics meet steady-state criteria.

### 2.1. Startup time

Startup time can be measured from process creation to a chosen milestone, such as application initialization complete or readiness success.

Never use the term "startup time" without stating the milestone. Time from process creation to readiness differs from time to first completed request.

### 2.2. Time to ready and time to first useful response

- **Time to ready:** time from the defined start milestone until the instance is permitted to receive traffic under readiness policy.
- **Time to first response:** time until the first request completes.
- **Time to first useful response:** time until a real business request completes with acceptable quality.

Readiness can pass while caches or connection pools remain cold. If users feel the impact of the first request, measure first-response latency too.

### 2.3. Warm-up duration

Warm-up duration spans from warm-up start until exit criteria are met. Criteria can rely on request count, duration, cache hit rate, latency, or a combination of metrics.

### 2.4. Steady-state observation window

Once steady state is confirmed, observe over a window long enough to capture load variance and background cycles. Measuring only a few seconds can miss GC cycles, batches, cache refreshes, or periodic tasks.

## 3. Types of cold start

Cold start can arise at multiple layers, and multiple layers can happen at once.

| Scope | Cold state | Possible costs |
|---|---|---|
| Process | Fresh process, no internal state | Config parsing, thread creation, module init |
| Runtime | Fresh or unoptimized runtime | Metadata loading, JIT, class/type initialization |
| Container | Fresh container | Namespace mounts, image layer loading, network setup |
| Host/VM | Freshly booted machine | Kernel, services, filesystem, and page cache |
| Application cache | Empty or expired cache | Reading source data, computing, populating cache |
| Connection | Pool lacks open connections | DNS, TCP, TLS, authentication, handshakes |
| Dependency | Recently started DB/service or cold cache | Recovery, query plans, buffer/cache population |

### 3.1. Process cold start

A fresh process may have to read configuration, load modules, spawn threads, open files, configure logging, initialize clients, and connect to dependencies. How many components initialize and whether they run sequentially or in parallel drive startup time.

### 3.2. Runtime cold start

A runtime may need to load metadata, prepare allocators, initialize a garbage collector, create code caches, or optimize code as it executes. Specifics depend on the runtime; not all runtimes have JIT or GC.

### 3.3. Container and host cold start

A fresh container does not equate to a cold host. Image layers, filesystem page caches, DNS caches, or node connections may already be warm. To measure full-machine cold start, control host/VM and supporting infrastructure state as well.

### 3.4. Dependency cold start

An application may boot fast yet serve a slow first request because the database just woke up, DNS is uncached, connection pools are closed, or a remote service needs initialization. Measure dependency latency separately to avoid blaming application startup for all costs.

## 4. Why are first runs usually slower?

Common causes include:

- First-time reading of configuration, schemas, files, or modules.
- Page cache missing required file data.
- DNS lookups and connection handshakes.
- TLS negotiation and authentication.
- Connection pools lacking pre-opened connections.
- Unpopulated application caches.
- Unbuilt query plans or prepared statements.
- Runtime/JIT not having observed enough paths to optimize.
- Unloaded metadata, types, plugins, or resources.
- Allocators, thread pools, or worker pools not yet scaled to operating size.
- Dependencies undergoing recovery or internal warm-up.

### 4.1. Not every slow first run is caused by JIT

JIT is a warm-up source in some runtimes, not the default explanation for all programs. A native application without JIT can still have a slow first request due to filesystem cache, connection pools, DNS, or application caches.

### 4.2. Caches exist at many layers

A single request can touch:

- CPU caches and memory hierarchy.
- OS page cache.
- Runtime metadata/code cache.
- Application cache.
- Database buffer/query cache.
- DNS cache.
- Connection pools.
- CDN or remote service caches.

"Warm cache" must specify which cache. One warm cache does not mean others are warm.

### 4.3. Warm-up can improve one metric while hurting another

Populating caches cuts request latency while raising memory usage. Pre-opening many connections cuts handshake latency while consuming file descriptors and loading dependencies. JIT boosts steady throughput while burning CPU during warm-up.

## 5. Measuring startup by milestone

Instead of recording only one total duration, measure key startup segments.

Example:

| Milestone | Relative timestamp | Meaning |
|---|---:|---|
| Process created | 0 ms | Start point |
| Runtime ready | 180 ms | Runtime completes initial setup |
| Configuration loaded | 260 ms | Config read and validated |
| Dependencies initialized | 900 ms | Clients/dependencies ready |
| Listener accepting | 980 ms | Can accept connections |
| Readiness passed | 1,050 ms | Permitted to receive traffic |
| First useful response | 1,420 ms | First business request completes |

Numbers are illustrative. When instrumenting, use a monotonic clock for durations and attach wall-clock timestamps separately if correlating with external logs.

### 5.1. Separate sequential and parallel initialization

If startup runs parallel tasks, total duration does not equal the sum of all task durations. The slowest task may sit on the critical path while others run concurrently.

Startup tracing reveals:

- Which tasks run in parallel.
- Which tasks block readiness.
- Which tasks run in the background after readiness.
- Which dependencies dominate the critical path.

### 5.2. Readiness and liveness serve different goals

- **Readiness:** whether the instance is capable of serving traffic per policy.
- **Liveness:** whether the process is alive and should keep running.

Never substitute liveness for readiness. A process can be alive yet unconfigured or disconnected from required dependencies and thus not ready.

### 5.3. Do not delay readiness just to hide latency

Waiting for full warm-up before accepting traffic increases time-to-ready and slows rollouts. Decide which warm-up steps are mandatory before traffic and which can proceed gradually after taking traffic.

## 6. Designing warm-up workloads

Warm-up workloads should exercise critical paths and prepare required resources without unintended side effects.

### 6.1. Pick representative code paths

Select operations based on:

- Usage frequency.
- Latency sensitivity.
- First-time initialization cost.
- Required dependencies.
- Data types and request sizes.

You do not need to warm every endpoint. Rare or non-critical paths can initialize lazily when invoked.

### 6.2. Use safe test data

Warm-up should use synthetic data or dedicated fixtures. Avoid:

- Creating real transactions.
- Sending emails/SMS to users.
- Placing orders or payments.
- Mutating business state.
- Consuming dependency quotas.
- Writing test data into production datasets without cleanup.

If business endpoints must be called, enforce idempotency, dedicated test tenants, or appropriate dry-run modes.

### 6.3. Warm-up must not cause traffic spikes

If all replicas simultaneously open connections or send warm-up requests, dependencies can be overwhelmed. Use:

- Per-instance jitter or staggering.
- Concurrency caps.
- Dedicated rate limits for warm-up.
- Backoff when dependencies are busy.
- Prioritized warm-up.

### 6.4. Staged warm-up

A sequence might include:

1. Initialize runtime and mandatory configuration.
2. Open a minimum number of connections.
3. Load necessary metadata/schemas.
4. Run lightweight operations to verify dependencies.
5. Warm critical code paths.
6. Ramp concurrency gradually toward expected levels.
7. Monitor latency, errors, CPU, memory, and queues.
8. Finish when warm-up criteria pass or timeout triggers.

The exact sequence must follow the application's dependency graph.

## 7. Warming caches and connection pools

Caches and connection pools are two distinct sources of first-request latency.

### 7.1. Application caches

Caches can be populated by:

- Loading essential catalogs or configuration.
- Reading high-frequency keys.
- Precomputing aggregated data.
- Loading metadata and lookup tables.

Identify which caches are safe to warm and which are too large or scoped to individual user/tenant data.

### 7.2. Cache stampede

When a cache is empty or expires, many concurrent requests can recompute or reload the same data—a cache stampede. Proactive warm-up helps reduce the risk, paired with single-flight, request coalescing, or controlled refresh.

### 7.3. Connection pools

Connection pools may initialize lazily on the first request. Pre-opening a baseline number of connections cuts initial latency, though opening the maximum upfront is rarely wise.

Check:

- Minimum/maximum pool size.
- Connection lifetime and idle timeout.
- TLS/authentication cost.
- Database/server connection limits.
- Concurrent starting replicas.
- Retry/backoff if dependencies are not yet ready.

### 7.4. A warm connection does not guarantee a fast query

An open connection does not mean query plans, buffer caches, data pages, or transaction states are warm. Measure connect time and operation time separately.

## 8. Runtime warm-up and JIT

Some runtimes optimize code based on observed execution paths. With JIT, code may start unoptimized and get compiled or optimized once the runtime gathers enough profile feedback.

### 8.1. Typical stages encountered

- Loading code/modules/types.
- First execution and metadata initialization.
- Collecting profiles or execution feedback.
- Compiling/optimizing code if supported by the runtime.
- Switching to optimized code versions.

These steps depend on the runtime and may not exist in every system.

### 8.2. JIT warm-up needs a representative workload

If warm-up calls only a trivial endpoint, the runtime may fail to optimize critical endpoint paths. If input shapes during warm-up differ from production, collected profiles may misrepresent real workloads.

### 8.3. Warm-up can consume CPU

JIT compilation or initialization can create CPU spikes. Aggressive warm-up can throttle the instance or impact co-located nodes and dependencies. Monitor resources during warm-up, not just post-warm-up latency.

### 8.4. Do not assume JIT applies to every runtime

Some runtimes lack JIT; some use ahead-of-time compilation; some use interpreters, bytecode, or other optimization mechanisms. The general principle is that runtimes may need time to prepare execution state, while exact mechanics must be verified per platform.

## 9. Defining steady state

Steady state is the region where system behavior is stable enough to measure and compare under a chosen workload.

Never define steady state solely as "ran for 30 seconds" or "sent 1,000 requests" without evidence that metrics have stabilized.

### 9.1. Use multiple signals

Consider checking:

- Throughput stable across consecutive windows.
- p50/p95/p99 latencies showing no clear upward/downward drift.
- CPU per operation relatively steady.
- Allocation rate and GC behavior stable.
- Cache hit rate reaching the target range.
- Connection pool at expected occupancy.
- Queue depth/age not growing continuously.
- Error rate free of warm-up spikes.

### 9.2. Steady state per workload class

A service may stabilize for read requests before write requests or rarely used endpoints. Define steady state for the exact workload class the benchmark evaluates.

### 9.3. Steady state may not exist

Under continuously shifting workloads, autoscaling, cache evictions, batches, or diurnal traffic, a system may never exhibit a clean plateau. In those cases, measure by workload phase or time-varying distribution instead of forcing a steady-state claim.

## 10. Determining when warm-up is complete

A warm-up policy needs testable completion criteria.

Example combined criteria:

- At least a representative set of requests has executed.
- Cache hit rate exceeds a target threshold.
- Connection pool holds a minimum count of open connections.
- Warm-up request p95 latency stays within bounds across consecutive windows.
- CPU throttling shows no abnormal spikes.
- Queues are not accumulating backlog.
- No initialization or dependency errors occur.

### 10.1. Use consecutive windows

A single window may be lucky or noisy. Require multiple consecutive windows meeting criteria before marking warm-up complete.

### 10.2. Include timeouts and fallbacks

Warm-up can stall due to failing dependencies or oversized caches. Define:

- Maximum timeout.
- Whether the instance can take partial traffic.
- Whether to retry or enter degraded mode.
- Whether to mark unhealthy or roll back.
- Who gets alerted when warm-up fails.

### 10.3. Do not warm up indefinitely

Overly strict criteria can prevent an instance from ever passing readiness. Separate mandatory preconditions from optimization targets; non-essential warm-up can proceed in the background after taking traffic.

## 11. Metrics to collect per phase

Do not measure latency alone. Collect metrics that explain causes.

| Group | Suggested metrics | Meaning |
|---|---|---|
| Startup | Process start, runtime init, ready time | Startup cost |
| Request | First request latency, p50/p95/p99 | Request experience |
| Throughput | Requests/second, operations/second | Processing capacity |
| CPU | CPU time, utilization, throttling | Execution cost and limits |
| Memory | RSS, heap used/committed, allocation rate | Memory cost and growth |
| GC | Count, pauses, promotion, collection duration | Collection impact |
| Cache | Hit/miss, fill rate, eviction | Cache warmness |
| Connection | Pool size, creation time, wait time | Dependency readiness |
| Queue | Depth, age, enqueue/dequeue rate | Backlog and waiting |
| Errors | Error rate, timeouts, retries | Stability |

### 11.1. Tag metrics by phase

Metrics should distinguish phases such as cold-start, warm-up, steady-state, or post-deploy. Otherwise dashboards blend phases and obscure percentile interpretation.

### 11.2. Avoid excessive cardinality

Do not attach request IDs, user IDs, or dynamic keys as metric labels. Use traces/logs for per-request debugging; aggregate metrics by endpoint class, instance, or workload class.

### 11.3. Track both per-instance and aggregate views

Service-wide aggregates can mask a freshly started replica alongside an already-warm replica. Observe instance age, phase, and load distribution.

## 12. Measuring latency properly

### 12.1. Isolate the first request

Do not merge the first request's latency into steady-state latency when evaluating cold paths. Report separately:

- First request latency.
- Requests during warm-up.
- Steady-state latency.

### 12.2. Use histograms and percentiles

Averages conceal tail latency. A few very slow initial requests get buried in an average across thousands of fast ones. Report p50, p95, p99, and sample count.

### 12.3. Percentiles need adequate samples

p99 from a tiny sample set is unstable. Collect sufficient requests and run multiple trials to estimate the tail. When sample counts are small, document the limitation rather than over-interpreting.

### 12.4. Separate client and server latency

Client-observed latency can include DNS, connection setup, TLS, network transit, and server processing. Server-side spans may measure only after the request reaches the process. Pick metrics matching the benchmark question.

## 13. Designing cold-start benchmarks

Cold-start benchmarks must control initial state and repeat across multiple runs.

### 13.1. Define coldness

Specify:

- Fresh process or fresh host?
- Are images/layers pre-pulled?
- Is filesystem/page cache retained?
- Is DNS cache cleared?
- Is the connection pool fresh or shared?
- Is the application cache empty or restored?
- Are dependencies restarted/reset?

Never label a benchmark "cold start" if you only restarted the process while keeping host and dependency caches warm without stating so.

### 13.2. Selective resets

Resetting hosts or dependencies can be disruptive and hard to reproduce. Reset only components relevant to the hypothesis under test, log the steps, and keep test environments safe.

### 13.3. Repeat multiple times

Cold-start latency varies with scheduling, disk, network, and shared infrastructure. Run multiple trials in equivalent environments, report median and spread, and avoid picking only the fastest run.

### 13.4. Record environmental state

Record binary/runtime versions, config, image, OS/kernel, CPU/memory limits, node class, dependency versions, cache state, and workload. Otherwise, run-to-run variance may stem from environment drift.

## 14. Designing warm-up and steady-state benchmarks

### 14.1. Warm-up workload

Choose workloads representative of:

- Endpoint/operation mix.
- Payload sizes and data shapes.
- Read/write ratio.
- Concurrency.
- Cache key distribution.
- Dependency access patterns.

An overly simplistic warm-up warms the wrong caches or code paths.

### 14.2. Steady-state load

After warm-up, hold the workload steady over the measurement window. Control arrival rate or concurrency so runs remain comparable.

### 14.3. Avoid coordinated omission

If a load generator sends a new request only after the prior one completes, slowing down the target slows the generator and understates latency. Choose open-loop or closed-loop deliberately with clear semantics; if closed-loop, document it and check for coordinated omission.

### 14.4. Prevent unintended overlap between warm-up and measurement

Clearly mark when warm-up ends. If warm-up requests are still running during steady-state measurement, latencies/throughputs mix and compete for resources.

## 15. Comparing versions and configurations

When comparing two builds, separate cold-start performance from steady-state performance.

Example:

| Metric | Version A | Version B |
|---|---:|---:|
| Time to ready | 1.2 s | 0.9 s |
| First request p95 | 480 ms | 520 ms |
| Warm-up duration | 35 s | 50 s |
| Steady-state p95 | 90 ms | 72 ms |
| CPU per request | 4.2 ms | 4.6 ms |

This example shows B becomes ready faster and achieves better steady-state latency, yet first request and warm-up are slower and CPU per request increased. Neither can simply be declared better across all criteria.

### 15.1. Choose metrics aligned with product goals

- Serverless or rapid autoscaling: cold start and time-to-ready may dominate.
- Long-running services: steady-state throughput, latency, and resource cost may matter more.
- Interactive desktop/CLI: time-to-first-useful-action may dominate.
- Workers/batch: warm-up overhead and total job completion time may matter most.

### 15.2. Compare at identical workload and capacity

Hold CPU/memory quotas, instance count, dependencies, request mix, and data constant. Changing multiple factors at once prevents attributing changes to the version alone.

### 15.3. Report trade-offs

One version may start faster while consuming more memory; warm up slower while running faster in steady state; or serve a slower first request due to lazy initialization. Reports should present trade-offs rather than cherry-picking one favorable number.

## 16. Warm-up in production and rollouts

Production warm-up lowers user latency, yet must coordinate with rollouts and capacity.

### 16.1. Readiness gates

Deployment controllers typically add an instance to the load balancer only after readiness passes. If warm-up is required, readiness can wait on essential warm-up steps.

### 16.2. Warm-up traffic

Warm-up requests can:

- Run internally inside the instance.
- Be issued by the deployment controller.
- Route through the load balancer tagged and free of side effects.
- Target a dedicated endpoint.

Prevent warm-up requests from mutating real data or counting toward customer quotas/billing.

### 16.3. Rolling deployments and thundering herds

When many replicas restart simultaneously, they can concurrently:

- Fetch configs and secrets.
- Open database connections.
- Populate caches.
- Run migrations/checks.
- Issue warm-up requests.

This can create a thundering herd against dependencies. Use bounded rollouts, jitter, connection ramp-up, and warm-up concurrency caps.

### 16.4. Preserve serving capacity during rollouts

If new instances are cold while old instances drain, overall capacity may fall short. Plan surge capacity, readiness policies, and rollout pace to sustain load.

## 17. Common biases and pitfalls

### 17.1. Measuring cold start without resetting state

Restarting a process while leaving external application caches or connection proxies intact means dependency-level state is not cold.

### 17.2. Warming up too little

Calling only a health endpoint fails to warm business code paths, connection pools, or critical caches.

### 17.3. Warming up too much

Warming the entire dataset or every endpoint inflates startup time, memory pressure, and dependency load for traffic users never send.

### 17.4. Relying solely on a fixed warm-up duration

A fixed timer does not guarantee caches are warm or the runtime has stabilized. Use metrics and completion criteria.

### 17.5. Ignoring first-request latency

Passing readiness does not make the first request fast. If the first user absorbs warm-up cost, measure it and decide between pre-warming or accepting lazy initialization.

### 17.6. Reporting averages only

Cold starts have wide variance. A few fast runs cannot represent p95/p99 or reliability.

### 17.7. Warm-up hiding bugs

Warm-up can construct cache states unrepresentative of production, keep dependencies artificially hot, or mask lazy-initialization bugs. Also test fresh instances, cache misses, and post-idle behavior.

## 18. Sample measurement plan

An experimental plan can be structured as follows:

| Component | Specification |
|---|---|
| Goal | Measure time-to-ready, first-request latency, and steady-state p95 |
| Test unit | One fresh process/container |
| Cold state | Fresh process; node and dependencies unchanged |
| Warm-up workload | Representative read requests, zero side effects |
| Warm-up stop | 3 consecutive windows meeting latency/cache criteria or timeout |
| Steady-state load | Fixed arrival rate, defined request mix |
| Measurement window | 10 minutes post warm-up |
| Repetitions | Multiple independent trials on equivalent capacity |
| Metrics | Ready time, first request, p50/p95/p99, throughput, CPU, memory, GC, queue, errors |
| Report | Median, spread/percentiles, sample count, and environment |

Values in this table illustrate how to document a plan; tailor them to your actual system.

### 18.1. Result report template

A good report includes:

- Definition of cold state.
- Start/end milestones of each duration.
- Application and runtime versions.
- Resource limits and environment config.
- Workload and trial count.
- Warm-up criteria.
- Per-phase results.
- Metric distributions and sample counts.
- Any biases or excluded runs with reasons.
- Trade-offs and scope limitations.

## 19. Comprehensive example: service autoscaling

A service scales from 2 to 10 replicas under rising traffic. New replicas start quickly, yet their first database-backed requests are slow because connection pools are uninitialized and caches are empty.

### 19.1. Symptoms

- Time-to-ready is roughly 1 second.
- First-request p95 is much higher than on older replicas.
- After tens of seconds, latency drops.
- CPU spikes during warm-up.
- Database connection count surges during scale-out.

### 19.2. Analysis

Separate the phases:

1. Process/runtime startup.
2. Database connection creation.
3. Cache population.
4. First request.
5. Steady-state requests.

Traces show most first-request latency comes from connection establishment and cache misses. CPU spikes stem mainly from deserializing cache payloads.

### 19.3. Controlled improvements

- Pre-open a minimum number of connections with ramp-up.
- Warm caches with representative keys under capped concurrency.
- Apply jitter across replicas.
- Gate readiness on mandatory dependencies while allowing remaining warm-up in the background.
- Track first-request latency by replica age.

### 19.4. Verification

Re-run the scale-out test with the identical traffic profile. Compare time-to-ready, first-request p95, warm-up duration, database connection spikes, CPU, and steady-state latency. Accept improvements only if errors do not rise and dependencies are not overloaded.

## 20. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Cold start is just process creation time." | It can include runtime, container, host, cache, and dependency cold states. |
| "Restarting a process creates a cold environment." | Page cache, DNS, proxies, databases, and external caches may remain warm. |
| "Passing readiness means the first request is fast." | An instance can receive traffic before caches/connections/code paths are warm. |
| "Warm-up only needs a health check call." | Health checks may bypass critical workload paths. |
| "The more warm-up, the better." | Excessive warm-up increases startup time, memory, and dependency load. |
| "Steady state means every metric is flat." | Distributions/trends merely stabilize within the defined workload and window. |
| "Waiting a fixed time is enough." | Criteria should rely on metrics, workload, and timeouts. |
| "JIT causes every cold start." | Filesystem, DNS, connections, caches, and dependencies can dominate too. |
| "CPU spikes during warm-up are bugs." | They can be legitimate preparation cost; evaluate magnitude and capacity impact. |
| "App cache warm means all caches are warm." | Caches exist independently across multiple layers. |
| "Warm-up requests don't affect data." | Requests can create transactions, send notifications, consume quotas, or mutate state. |
| "Average latency suffices for comparison." | Percentiles, sample counts, and repeated runs are needed. |
| "Steady-state benchmarks represent serverless cold starts." | The two goals measure different phases and must be reported separately. |
| "Adding replicas has no impact on dependencies." | New replicas can issue concurrent connection and warm-up loads. |

## 21. Takeaways and practical application

When measuring cold start, warm-up, and steady state, ask:

1. **Cold at which layer?** Process, runtime, container, host, cache, or dependency?
2. **What are the milestones?** Process creation, runtime ready, readiness, first response, or first useful response?
3. **What does warm-up warm?** Code paths, caches, connections, metadata, or dependencies?
4. **Is the workload representative?** Do request mix, payloads, concurrency, and data shapes match production?
5. **Does warm-up have side effects?** Does it write data, send notifications, consume quotas, or create transactions?
6. **Could it cause a thundering herd?** Do multiple instances warm dependencies simultaneously?
7. **When is warm-up complete?** Are there multiple metrics, consecutive windows, and timeouts?
8. **How is steady state verified?** Have throughput, latency, CPU, memory, GC, caches, and queues stabilized?
9. **Is the measurement repeatable?** Are cold state, environment, workload, and resource limits recorded?
10. **Are results split by phase?** Are startup, first request, warm-up, and steady state reported separately?
11. **Are there enough samples?** Are percentiles and run counts statistically credible?
12. **What are the trade-offs?** Does faster startup raise memory, CPU, or dependency load?

**Cold start** describes the cost of starting from a specific uninitialized state. **Warm-up** is the phase where the runtime and application prepare caches, connections, code paths, or data. **Steady state** is the operating region with relatively stable metric distributions under a defined workload. Measuring each phase separately and stating environmental conditions ensures benchmarks accurately reflect both startup experience and long-term performance.

In **RUNTIME_FUNDAMENTALS**, runtime performance varies with program state, operating system, deployment environment, and dependencies. Defining timing milestones, controlling warm-up, and verifying steady state enables fair comparisons across versions/configurations while surfacing hidden first-run costs—independent of programming language.
