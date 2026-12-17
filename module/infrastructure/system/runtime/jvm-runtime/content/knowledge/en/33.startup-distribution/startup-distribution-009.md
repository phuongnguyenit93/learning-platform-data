# Evaluating Short-Lived Applications, Long-Lived Services, and Elastic Environments

A Java program running for a few seconds, an API service operating for days, and a workload automatically scaling replica counts up and down may all use the same JVM, yet they do not share the same operational objectives. Short-lived applications must count startup and shutdown costs in total processing time. Long-lived services can invest warm-up time to reach steady throughput and latency. Elastic environments must balance load responsiveness, new-instance provisioning time, resource cost, and drain time during scale-in.

Therefore, do not choose JVM settings based solely on a single metric such as startup time, heap size, or CPU utilization. You need to understand which category the workload belongs to, process lifetime, load variability, ratio of startup time to processing time, in-process state, and how the platform creates or terminates instances.

Three common categories:

- **Short-lived applications:** processes running a single job, command, migration, small batch, or single event invocation before exiting. Startup overhead can account for a large fraction of total duration.
- **Long-lived services:** processes serving requests or consuming continuously for hours or days. JIT, caches, connection pools, and GC behavior have time to reach steady state.
- **Elastic environments:** instance counts vary by load, schedule, queue, or scaling policies. New instances may spin up continuously and terminate when load drops; every scale event incurs startup, warm-up, and drain costs.

This lesson helps evaluate trade-offs across the three models, understand impacts on JVM startup, JIT, GC, memory, threads, and resource pools, and design autoscaling, rollouts, and benchmarks tailored to each workload.

## 1. Classifying Workloads by Lifecycle

Do not classify solely by product name. One service might mix short requests and long tasks; a long-running container might process independent jobs one by one; a batch job might split into many short processes.

| Category | Process lifetime | Load pattern | Typical primary goals |
|---|---|---|---|
| Short-lived command/job | Seconds to minutes | One-off or scheduled | Total completion time, reliability, cost per job |
| Batch/periodic worker | Minutes to hours | Batch or queue driven | Throughput, checkpoints, per-batch resources |
| Long-lived API/service | Hours to days | Continuous or periodic | p95/p99 latency, throughput, availability |
| Elastic service | Instances may be short or long-lived | Scales with load | Scale response, capacity, cost, and stability |
| Serverless/event function | Short processing time; runtime may be reused | Per invocation | Cold-start latency, concurrency, and invocation cost |

### 1.1. Lifetime Is Not Processing Time

A request may take only 30 ms inside a service running for 30 days. A batch job may process for 20 minutes while the container lives strictly 20 minutes. When evaluating the JVM, distinguish:
- Process lifetime.
- Time from process start to readiness.
- Warm-up time.
- Useful processing time.
- Idle time.
- Shutdown/drain time.

For short-lived workloads, startup and shutdown can dominate the overall lifecycle. For long-lived services, these costs are usually amortized across vast numbers of requests.

### 1.2. Measuring Overhead Ratio

A simple model:

~~~text
T_total = T_startup + T_warmup + T_work + T_shutdown
Overhead_ratio = (T_startup + T_warmup + T_shutdown) / T_total
~~~

Examples:
- Job A runs 4 seconds total, with 1.5 seconds startup and 0.1 seconds shutdown. Overhead is a substantial fraction.
- Service B runs 24 hours, with 4 seconds startup and 30 seconds warm-up. That cost is tiny amortized over millions of requests, yet still affects rollouts and scale-out.

This is a conceptual model. In real measurements, separate cold start, warm start, time to first useful result, and scheduler/container platform wait times.

## 2. JVM Economics by Workload

The JVM has fixed and variable costs:
- Process and VM initialization.
- Class loading, linking, and initialization.
- Framework and dependency initialization.
- JIT profiling/compilation.
- GC and heap management.
- Threads, connection pools, and caches.
- Shutdown, flushing, and cleanup.

Benefits also evolve over time:
- JIT optimizes hot methods.
- Caches cut redundant work.
- Connection pools avoid repeatedly opening connections.
- Class metadata and resources are already initialized.
- Runtime profiles reflect actual workloads.

### 2.1. Does JIT Have Time to Pay Off?

For a 2-second job, methods may not get hot enough to reach top optimization tiers before the process exits. Profiling and compilation costs may not be recouped by execution time saved.

For a multi-hour service, a continuously called method can be JIT-optimized and cut CPU per request. In that case, warm-up is an investment that pays back.

There is no fixed lifetime threshold across all apps. JIT behavior depends on:
- Invocation counts and loop back-edges.
- Tiered compilation.
- Executed code paths.
- CPU quotas.
- Compilation queue.
- Profile stability.
- JDK build and flags.

Measure the real workload instead of assuming every service needs the same warm-up duration.

### 2.2. Startup Cost Becomes Recurring in Elastic Environments

If an autoscaler constantly creates and destroys instances, startup cost stops being a one-time expense. It becomes a recurring cost:
- Every new replica initializes a JVM and loads classes.
- Every replica may open connection pools.
- Local caches must be repopulated.
- JIT profiles start fresh.
- New instances may receive traffic before warming up sufficiently.

Consequently, a service with fast startup yet slow warm-up can still react poorly during scale-out.

### 2.3. Evaluating by Business Unit

Do not compare only average CPU or memory. Measure:
- Cost per job.
- Cost per 1,000 requests.
- Throughput per vCPU.
- Cold-start p99 latency.
- Time to first useful result.
- Fraction of requests served by fresh instances.
- Idle capacity cost.
- Scale frequency and over/under-provisioning amount.

Pick metrics aligned with product goals. A batch job may prioritize cost per record; interactive APIs care about tail latency and availability.

## 3. Short-Lived Java Applications

Short-lived applications typically start up, execute bounded work, and exit. Examples:
- CLI tools.
- Database migrations.
- Scheduled reports.
- Batch partition workers.
- Build/test tasks.
- Per-invocation event handlers.
- Kubernetes Jobs or CronJobs.

### 3.1. Startup Costs to Measure

A single run can spend time on:
1. Container/process creation.
2. JVM initialization.
3. Class loading and class initialization.
4. Framework bootstrap.
5. Dependency discovery/configuration.
6. Connecting to databases, object storage, or message brokers.
7. Reading inputs and deserializing.
8. Warm-up or JIT.
9. Executing the work.
10. Flushing output and shutting down.

If useful work is tiny, trimming framework bootstrap or adopting a lighter execution model can yield bigger gains than tuning GC.

### 3.2. Keeping the Startup Path Small

Ways to reduce overhead:
- Use only truly needed frameworks/modules.
- Avoid broad classpath scanning when metadata/generated indexes are available.
- Defer initializing optional dependencies.
- Avoid static initializers with I/O or remote calls.
- Load configuration cleanly once.
- Bound connection or client lifecycles.
- Reduce spawning child processes.
- Skip warm-up that brings no benefit to short jobs.

Lazy initialization can cut startup while shifting cost to first use. For one-off jobs, measure total runtime rather than only time to `main`.

### 3.3. JIT and Compilation in Short Processes

A short process may exit before most code compiles at optimal tiers. Depending on the workload, you can:
- Keep default tiered compilation and measure.
- Avoid forcing early compilation for run-once code.
- Trim framework work prior to useful processing.
- Use CDS to cut class loading/bootstrap where suitable.
- Evaluate native executables for startup-critical workloads.
- Optimize algorithms and I/O before tweaking compiler flags.

Do not disable JIT by default for all jobs. A job processing large datasets over several minutes can still gain from compilation. Compare end-to-end runtime on identical inputs.

### 3.4. GC in Short Processes

A short job might:
- Execute very few GC cycles.
- Allocate temporary objects in a burst and exit.
- Have a live set scaling with batch size.
- Create large buffers and hit memory peaks.
- Hit container memory limits before GC reclaims memory.

For these workloads, measuring peak memory and allocation rate is crucial. Do not tune collectors based solely on pause counts of one short run. If a job exits right after processing, throughput and peak memory can matter more than pause distributions.

### 3.5. Fast Exit and Correctness

Jobs must ensure:
- Outputs are committed or durably written.
- Messages are acknowledged only after successful processing.
- Temporary files are managed.
- Transactions support rollback/recovery.
- Retries do not create duplicate side effects.
- Exit codes accurately reflect success/failure.
- Logs and metrics flush within deadlines.

Do not rely on shutdown hooks to commit critical work when explicit transactions/checkpoints can be designed. Shutdown hooks may not run on `SIGKILL` or node failures.

## 4. Long-Lived Java Services

Long-lived services have ample time for JIT, caches, and the runtime to stabilize. The usual goal is maintaining steady throughput and latency under fluctuating load.

### 4.1. Warm-Up and Steady State

After startup, a service may progress through:
- Framework initialization.
- Dependency connections.
- Cache warm-up.
- Class loading.
- JIT profiling and compilation.
- GC adaptation.
- Connection pool ramp-up.
- Steady state.

Do not evaluate performance from a single initial request or a long-running benchmark without documenting warm-up. Reports must separate cold-start performance from steady-state performance.

### 4.2. JIT Profiles and Code Cache

In long-lived services:
- Hot methods get compiled.
- Runtime profiles optimize branches and call sites.
- Compilation can raise CPU early on or when workloads shift.
- Deoptimization can happen when optimization assumptions break.
- Code cache is bounded and may need monitoring.

When traffic patterns shift, new profiles can alter performance relative to baseline. JFR and compiler logs help reveal compilation/deoptimization activity, though enable verbose details only when investigating.

### 4.3. Caches and Connection Pools

Local caches and connection pools cut latency, yet also consume memory:
- Unbounded caches without eviction grow over time.
- Per-replica caches multiply total memory by replica count.
- Per-instance pools raise system-wide connection counts during scale-out.
- Idle pools retain native buffers and socket resources.
- Simultaneous warm-up can spike backend load.

Capacity planning must sum pool sizes across all replicas, not just look at one process's max pool size.

### 4.4. GC and Live Set in Long-Running Services

Monitor:
- Post-GC live set.
- Allocation rate.
- Old generation occupancy.
- GC pause distribution.
- Concurrent cycle duration.
- Promotion/retention.
- Metaspace/class unloading.
- Native/direct memory.

A healthy service usually exhibits a repeatable baseline. If post-GC live set climbs continuously over hours/days, investigate object retention, caches, class loaders, or workload growth.

### 4.5. Thread and Resource Lifecycles

Long-running services are prone to:
- Thread leaks.
- Growing executor queues.
- Connection pool leaks.
- File descriptor leaks.
- `ThreadLocal` retaining objects too long.
- Uncancelled scheduled tasks.
- Unreleased native resources.

Use JFR, thread dumps, metrics, and soak tests to catch trends. Short tests may miss slow-growing leaks.

## 5. Elastic Environments and Autoscaling

Elastic environments vary instance counts based on load or policies. Every scale-out adds capacity while incurring startup, warm-up, and resource initialization costs. Every scale-in removes capacity and can disrupt work if drained improperly.

### 5.1. Scale-Out

Scale-out can trigger when:
- CPU utilization rises.
- Request queues or lag grow.
- In-flight requests exceed thresholds.
- Custom latency/throughput metrics rise.
- Schedules anticipate upcoming traffic.
- Message broker backlogs build up.

New instances need time to:
- Schedule onto a node.
- Pull images.
- Mount volumes.
- Start container/JVM.
- Initialize frameworks.
- Connect dependencies.
- Warm up.
- Transition to Ready.

The interval from metric trigger to usable capacity is scale response time. Autoscalers must react before backlogs breach SLOs, or maintain buffer capacity.

### 5.2. Scale-In

Scale-in reduces instance counts during low load. Ensure:
- Selecting an instance safe to remove from service.
- Stopping incoming new requests.
- Draining in-flight work.
- Stopping consumers cleanly per semantics.
- Closing resources.
- Exiting before the grace period expires.
- Ensuring unfinished tasks/messages can retry or recover.

Aggressive scale-in causes churn: instances are destroyed right after warming up, then recreated when traffic ticks up.

### 5.3. Scale-to-Zero

Scale-to-zero saves idle capacity while introducing cold-start latency when traffic returns. It fits better for:
- Event-driven jobs.
- Workloads tolerating queueing.
- Scheduled tasks not needing instant responses.
- APIs tolerating cold starts or backed by buffering.

For interactive APIs with tight latency SLOs, scale-to-zero may fail if startup/warm-up is lengthy. Keep minimum replicas or use provisioned/warm capacity.

### 5.4. Hysteresis and Stabilization

If scale-up and scale-down thresholds sit too close, systems oscillate:
- Scale-out on rising CPU.
- New instances lower CPU.
- Immediate scale-in.
- CPU spikes again.
- Repeated scale-out.

Apply:
- Faster scale-up than scale-down when protecting latency.
- Stabilization windows for scale-in.
- Appropriate cooldowns.
- Minimum/maximum replicas.
- Rate limits on replica changes per step.
- Queue depth and latency signals alongside CPU for I/O-bound workloads.

Never pick thresholds by intuition alone. Test against traffic ramps, spikes, and idle periods.

## 6. JVM Startup in Elastic Environments

In elastic environments, startup costs are paid repeatedly. Optimize both the JVM and platform.

### 6.1. Container Images and Image Pulls

Startup can be dominated by:
- Image size.
- Image layer caching on nodes.
- Registry latency.
- Multi-architecture manifest resolution.
- Volume mounts.
- Init containers.
- Security scanning or admission policies.

Optimizing images can cut scale response time, though it does not eliminate class loading, JIT, and application warm-up.

### 6.2. JVM/Container Awareness

The JVM must accurately see CPU and memory limits to pick proper ergonomics. Inside containers, low CPU quotas can cause:
- Slow JIT compilation.
- Slow concurrent GC work.
- Prolonged startup.
- Delayed health endpoints under CPU throttling.

Inspect runtime flags and container info detected by the JVM:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
java -XshowSettings:system -version
~~~

Syntax and output depend on JDK/vendor. Do not assume container awareness behaves identically on older JDKs or custom runtimes.

### 6.3. CPU Quotas and JVM Parallelism

Default thread counts may derive from the processor count visible to the JVM. CPU quotas/cpusets influence these values and startup performance.

If quotas are too low:
- JIT compilers contend with application threads.
- GC workers starve for CPU.
- Warm-up drags out.
- Probes can time out.

If quotas are increased:
- Startup and throughput can improve.
- Yet node capacity usage and cost rise.
- Many scaled-out replicas can push total CPU demand past node capacity.

Measure startup time alongside CPU throttling, not just CPU requests/limits in manifests.

## 7. Choosing Strategies to Reduce Startup Cost

No single technique fits every workload. Common options:

| Technique | Primary benefit | Trade-offs/limits |
|---|---|---|
| Trimming frameworks and classpath | Fewer classes and less initialization | May reduce features or require architectural changes |
| Lazy initialization | Cuts startup work | Increases first-use latency |
| CDS/AppCDS | Cuts part of class loading/bootstrap | Archives must match JDK/classpath/module layout |
| Framework AOT/profile caches | Can cut runtime discovery or compilation | Framework/JDK and build-pipeline dependent |
| GraalVM Native Image | Fast startup, potentially lower runtime footprint | Complex builds, reflection/resource/compatibility limits, throughput trade-offs |
| CRaC/checkpoint-restore | Fast start from pre-initialized state | JDK/platform dependent; resources must reinitialize and checkpoints must be safe |
| Keeping warm instances | Eliminates cold starts for requests | Consumes idle capacity |
| Image/layer caching | Cuts container pull/start time | Depends on node placement and registry/cache policy |

### 7.1. Class Data Sharing

CDS stores prepared class metadata in an archive so the JVM can share and load it more efficiently. AppCDS extends this to application classes in supported setups.

CDS can help startup, yet does not automatically make:
- Database connections ready.
- Caches populated.
- JIT profiles complete.
- Native libraries ABI-compatible.
- Remote dependencies healthy.

Measure JVM bootstrap and application readiness separately to see which phase improves.

### 7.2. Native Image

Native Image compiles Java apps into native executables ahead of runtime. It can lower startup time and memory footprint for certain workloads, especially short processes or scale-to-zero.

Trade-offs:
- Build-time analysis requires knowing class/resource/reflection patterns.
- Some frameworks require extra configuration or metadata.
- Runtime behavior and GC differ from JVM mode.
- Peak throughput may differ.
- Binaries must be built per target OS/architecture.
- Debugging and profiling require appropriate tools.
- Build pipelines and artifact matrices become more complex.

Do not pick Native Image purely from a favorable startup benchmark. Compare total cost, throughput, peak memory, compatibility, and operations in real environments.

### 7.3. CRaC and Checkpoint/Restore

CRaC (Coordinated Restore at Checkpoint) lets a JVM checkpoint in an initialized state and restore later to cut startup work on supported platforms. Usability depends on JDK distribution, OS/kernel, and platform integration.

Before checkpointing, handle resources that cannot survive restore:
- Sockets and connection pools.
- File descriptors.
- Timers and background threads.
- Random state or policy-governed secrets.
- Native handles.
- External leases and locks.

After restore, resources must be reinitialized or validated. Never restore a snapshot holding stale connections assuming they remain valid. Test checkpoint, restore, readiness, and shutdown in the exact target deployment environment.

## 8. JIT Warm-Up by Workload

### 8.1. Long-Lived Services

Controlled warm-up can be used:
- Exercise critical code paths with safe data.
- Load common serializers/queries/templates.
- Populate necessary cache entries.
- Measure compilation and latency.
- Transition to Ready once serving criteria are met.

Warm-up must avoid business side effects. Never call APIs that charge payments, send emails, or emit real messages.

### 8.2. Short Jobs

Short jobs should focus on useful processing. If dedicated warm-up takes nearly as long as the job itself, it can worsen total runtime.

Use realistic workloads to compare:
- No separate warm-up.
- Light warm-up for critical paths.
- CDS/AppCDS.
- Native Image or other startup techniques if appropriate.

### 8.3. Elastic Services

Warm-up can run before marking Ready, yet requires balance:
- Too-long warm-up delays new capacity.
- Too-light warm-up leaves initial requests with high latency.
- Simultaneous warm-up overloads backends.
- Warm-up building per-replica caches raises memory per instance.

You can pre-warm instances ahead of peaks, use bounded startup tasks, or keep min replicas. Choose based on load forecasts and cost.

## 9. GC and Memory Sizing by Lifecycle

### 9.1. Short-Lived Processes

Prioritize:
- Low, predictable peak memory.
- Avoiding building oversized batches/object graphs.
- Streaming/chunking inputs when appropriate.
- Closing file/socket/native resources.
- Avoiding large caches if the process runs once.
- Sizing heap adequately for the workload without exhausting the container budget.

A short process can still suffer GC pauses or OOME under large allocation bursts. Do not ignore GC merely because lifetime is short.

### 9.2. Long-Lived Services

Prioritize:
- Stable live set.
- Allocation rate aligned with CPU and collector.
- Pauses/latency within SLO.
- Bounded Metaspace and native memory.
- Detecting leaks via soak tests.
- Heap headroom for bursts and promotion.

Choose collectors based on latency/throughput targets, JDK, and workload. G1, ZGC, Shenandoah, or Parallel have distinct trade-offs; no collector is optimal for every service.

### 9.3. Elastic Replicas

Each replica carries its own memory footprint. Total cluster memory scales with replica count:

~~~text
Cluster memory demand
  ≈ replica_count × per_replica_memory
    + node/system overhead
    + sidecars
    + rollout overlap
~~~

This is an approximate capacity-planning model. During rollouts or scale-outs, old and new replicas coexist; peak memory/CPU can exceed steady state.

Do not size `Xmx` strictly against one pod's memory limit. Account for cluster capacity, node packing, sidecar memory, and surge replicas.

### 9.4. Heap Ergonomics and Container Headroom

Container memory limit is not `Xmx`. Processes also consume Metaspace, code cache, direct buffers, thread stacks, GC/JIT structures, JNI/native libraries, and OS-accounted memory.

In elastic workloads, changing replica counts changes total native resource demand. Track:
- Heap used/committed/max.
- Post-GC live set.
- Direct/mapped buffer pools.
- Metaspace and code cache.
- Thread counts and stacks.
- RSS/PSS and cgroup current/peak.
- `memory.high`/`max`/OOM events.
- Per-replica memory vs. traffic.

### 9.5. Do Not Mechanically Size Heap to Peak

Too small a heap causes frequent GC; too large a heap can:
- Raise memory footprint per replica.
- Reduce pods packable per node.
- Raise scale-out cost.
- Push containers over limits due to insufficient native headroom.
- Cause rollout surges to exceed node capacity.

Size heap based on live set, allocation, pause targets, container limits, and replica density.

## 10. Thread Pools, Connection Pools, and Concurrency

### 10.1. Long-Lived Services

Thread pools and connection pools reuse resources, yet must be bounded:
- Pool size.
- Queue capacity.
- Idle timeout.
- Connection lifetime.
- Request timeout.
- Backpressure.
- Shutdown behavior.

An unbounded pool can grow steadily under load and exhaust memory or hit PID/file descriptor limits.

### 10.2. Short-Lived Jobs

Short jobs should not spin up large pools when processing just a few tasks. Pool startup and connection setup can cost more than the work itself. Scope resources to the job and close on completion.

If a job splits into partitions, bound concurrency to database, object store, or API capacity. Never spawn a thread per record without backpressure.

### 10.3. Elastic Scaling and Total Connection Count

If each replica opens a connection pool of max 40 and the autoscaler scales from 3 to 20 replicas, theoretical maximum connections reach 800, excluding admin/consumer connections.

Simple capacity formula:

~~~text
maximum_backend_connections
  ≈ replicas_max × pool_max_per_replica
    + non_application_connections
~~~

This is an upper bound rather than expected usage. Yet it catches scale-out scenarios that could swamp backends. Consider smaller pools, global concurrency limits, proxies/poolers, or per-service quotas.

### 10.4. Virtual Threads Do Not Remove Dependency Limits

Virtual threads allow many tasks to wait on I/O with lower platform-thread overhead. They do not give databases more connections or APIs more capacity.

You still need:
- Semaphores/bulkheads.
- Connection pools.
- Rate limiting.
- Timeouts.
- Queue bounds.
- Cancellation.
- Backpressure.

When scale-out and virtual threads both boost concurrency, downstream overload can happen faster without business-layer bounds.

## 11. State, Caches, and Durable Data

Elasticity makes process-local state more fragile. Any replica can be scaled in per policy, or a node can vanish abruptly.

### 11.1. Externalize State When Needed

Data that must survive restarts should live in:
- Databases.
- Durable message brokers.
- Object storage.
- Distributed caches with appropriate persistence/replication.
- Durable checkpoints or journals.

Process-local caches can hold transient or reconstructible data. Never treat the local heap as the sole source of truth for business state that must outlive instance replacement.

### 11.2. Per-Replica Caches

Local caches cut network latency, yet:
- Every replica repopulates caches on scale-out.
- Total memory scales with replica count.
- Cross-replica invalidation gets complex.
- Scale-in drops warm caches.
- Rollouts can trigger cache stampedes.

Design with:
- TTL/eviction.
- Refresh jitter.
- Request coalescing.
- Bounded pre-warming.
- Shared caches when consistency is required.
- Per-replica capacity limits.

### 11.3. Jobs and Message Processing

For jobs or consumers:
- Use durable checkpoints.
- Acknowledge messages after processing per exact semantics.
- Use idempotency keys for retries.
- Set appropriate lease/visibility timeouts.
- Handle duplicate deliveries.
- Drain before stopping consumers.
- Support resuming from partitions/checkpoints.

Never assume shutdown hooks will always have time to persist state. Processes can be force-killed.

## 12. Autoscaling Signals and Configuration

Autoscalers need signals reflecting true demand and capacity provisioning time.

### 12.1. CPU Utilization

CPU is helpful for CPU-bound workloads. For I/O-bound services, however:
- CPU can stay low while queues and latency climb.
- Connection pools can exhaust despite low CPU.
- Downstreams may be the bottleneck.
- Scaling out may worsen overload on dependencies.

In Kubernetes HPA, CPU utilization is typically computed relative to CPU requests. Misconfigured requests skew scaling behavior.

### 12.2. Queue Depth and Consumer Lag

For workers:
- Queue depth.
- Oldest message age.
- Consumer lag.
- Processing rate.
- In-flight tasks.
- Time to drain backlog.

These metrics often fit I/O-bound workloads better than CPU. Still, cap worker counts to avoid overwhelming downstreams.

### 12.3. Latency and Concurrency

For APIs:
- p95/p99 latency.
- Request rate.
- In-flight requests.
- Queue wait.
- Rejection/timeout rate.
- Connection pool saturation.

Latency is a lagging outcome metric, trailing demand signals. Combine request rate and concurrency to scale before SLO breaches occur.

### 12.4. Min/Max Replicas and Stabilization

Autoscaling design requires:
- Min replicas to maintain warm capacity.
- Max replicas aligned with node/backend capacity.
- Scale-up policies responsive to spikes.
- Scale-down stabilization to avoid churn.
- Cooldowns and rate limits.
- Pod startup budget.
- Readiness/warm-up.
- Rollout overlap.

High min replicas reduce cold starts while raising idle cost. High max replicas help little if databases or nodes lack capacity.

### 12.5. HPA Example

Illustrative CPU-based autoscaling example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: jvm-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: jvm-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

This is only an example. Configure container CPU requests and check backend capacity. Stabilization windows, policies, and targets must be chosen from actual load and startup times.

## 13. Choosing Runtime and Deployment Models

| Workload | Strategies worth considering | Risks to measure |
|---|---|---|
| Multi-second CLI/job | Simple JVM, slim startup path, CDS if helpful | Startup dominating total runtime |
| Multi-minute/hour batch | JVM mode with JIT, batch-sized heap, checkpoints | Peak memory, allocation, and retries |
| Long-lived API | Controlled warm-up, steady-state JIT, SLO-matched GC | Tail latency, leaks, and resource pools |
| Elastic API | Min warm replicas, post-warm-up readiness, autoscale hysteresis | Cold starts, connection surges, churn |
| Scale-to-zero event function | Optimized startup, concurrency limits, idempotency | Cold-start latency and bursts |
| CPU-bound worker | Proper CPU quota, JIT, bounded parallelism | CPU saturation and node capacity |
| I/O-bound worker | Virtual threads/async per workload, backpressure | Downstream capacity and queue growth |

No single choice fits all cases. A product can use JVM mode for long-lived APIs and Native Image for a startup-critical command when complexity and build pipelines allow.

## 14. Lifecycle-Aligned Benchmarking

Steady-state-only benchmarks miss cold starts. Cold-start-only benchmarks miss JIT and caching in long-lived services.

### 14.1. Scenarios to Measure

1. **Cold start:** absent node/image cache or fresh process.
2. **Warm start:** image/layers and host caches already present.
3. **First request:** latency of the initial request.
4. **Warm-up curve:** latency/throughput over time.
5. **Steady state:** once JIT/caches/runtime stabilize.
6. **Scale-out:** metric trigger to Ready capacity.
7. **Scale-in:** drain duration and resource release.
8. **Burst:** traffic rising faster than startup speed.
9. **Soak:** extended run to uncover leaks and drift.
10. **Restart/recovery:** process terminated mid-work.

### 14.2. Keeping Comparison Conditions Equivalent

When comparing JVM mode, CDS, Native Image, or CRaC:
- Same workload/inputs.
- Same OS/CPU architecture.
- Same CPU quota and memory limit.
- Same dependency versions.
- Same network/backend conditions.
- Same concurrency.
- Separate build time from runtime cost.
- Document warm/cold cache states.
- Run enough iterations to gauge variance.

Never compare one cold start on a fresh node against one warm start on a cached node and conclude runtime A beats runtime B.

### 14.3. Metrics to Collect

| Category | Metrics |
|---|---|
| Startup | Process start, JVM ready, application ready, first useful result |
| JIT | Compilation activity, warm-up CPU, code cache |
| GC | Pauses, throughput, allocation, live set |
| Memory | Heap, RSS/PSS, cgroup current/peak, direct buffers |
| CPU | CPU usage, throttling, quota, per-request CPU |
| Elasticity | Scale trigger, pod scheduled, container started, Ready time |
| Service | RPS, p95/p99, error/timeout, in-flight |
| Shutdown | Drain duration, unfinished tasks, exit time, forced termination |
| Cost | CPU/memory seconds, cost per request/job, idle capacity |

### 14.4. Phase-Based JFR and Logs

JFR can capture class loading, compilation, GC, allocation, threads, and CPU samples. Use short recordings focused on startup or warm-up during investigations. Emit custom application events for phases such as dependency initialization, cache warm-up, and readiness transitions.

Do not leave verbose events enabled permanently without assessing overhead and file size. Check event metadata for the exact JDK.

## 15. Evaluation Examples

### 15.1. CLI Processing a Small File

Scenario:
- Process runs 1–3 seconds.
- Framework bootstrap takes 1 second.
- Useful work takes 0.5 seconds.
- JIT has little time to optimize.

Evaluation:
- Trim the startup path and dependencies.
- Use CDS if measurements confirm class loading is a bottleneck.
- Avoid artificial warm-up.
- Compare JVM vs. Native Image if startup is a strict requirement.
- Measure end-to-end time, binary compatibility, and operational complexity.

### 15.2. Multi-Day API Service

Scenario:
- 5-second startup.
- 30-second warm-up.
- Steady throughput after warm-up.
- Tight p99 target.

Evaluation:
- Report readiness true only after critical warm-up finishes.
- Maintain several warm replicas.
- Monitor JIT, GC, and live set.
- Run soak tests to detect leaks.
- Drain requests prior to scale-in.
- Optimize steady-state latency and resource cost.

### 15.3. Queue Worker Under Bursty Load

Scenario:
- Queue can spike rapidly.
- New worker takes 15 seconds to become Ready.
- CPU stays modest because most time waits on the database.
- Backlog grows during bursts.

Evaluation:
- Scale on queue depth/oldest message age rather than CPU alone.
- Keep min warm workers if backlog latency matters.
- Cap total connection pool size across all replicas.
- Size per-worker concurrency to database capacity.
- Use checkpoints/idempotency for safe scale-in.
- Use stabilization windows to avoid churn.

### 15.4. Scale-to-Zero API

Scenario:
- Sparse traffic at night.
- 8-second startup/warm-up.
- 1-second SLO for the first request.

Evaluation:
- Scale-to-zero violates the cold-start SLO without buffering or pre-warming.
- Keep min replicas or provisioned capacity.
- Queueing can tolerate delayed responses for non-interactive tasks.
- Measure the cold-start distribution, not just the median.

### 15.5. Native Image for an Elastic Service

Scenario:
- JVM mode startup is long.
- Service frequently scales from zero or scales out rapidly.
- Native Image slashes startup, yet peak throughput is lower on one specific workload.

Evaluation:
- Compare cost per request/job instead of startup alone.
- Inspect peak memory, binary size, and architecture matrix.
- Verify reflection/resources/native dependencies.
- Assess build pipelines and debugging.
- Adopt only if combined latency/cost/operations beat alternatives per target goals.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Every Java service needs identical warm-up | Warm-up payoff varies with process lifetime and workload |
| JIT always pays off | Short processes can exit before code paths optimize sufficiently |
| Startup time equals time to ready | Frameworks, dependencies, caches, and warm-up also count |
| Long-lived services can ignore startup | Rollouts and scale-outs still pay startup costs |
| Scale-out just means adding replicas | New instances need image pulls, startup, warm-up, and dependency capacity |
| Scale-to-zero always saves the most | Cold-start latency can violate SLOs |
| Low CPU means spare service capacity | I/O waits, queues, and dependency pools may be saturated |
| Virtual threads remove concurrency limits | Downstream connections, rate limits, and CPU remain finite |
| Per-replica pools are independent | Total connections grow as replicas × pool size |
| Heap used equals full container memory | Native memory, direct buffers, stacks, mappings, and sidecars also consume memory |
| Raising `Xmx` always boosts throughput | It can lower replica density or trigger container OOMs |
| Native Image is always faster for all workloads | Throughput, compatibility, build, and profiling trade-offs must be measured |
| Readiness can turn true on port listen | Instances may not yet be warm or connected to dependencies |
| Scale-in can kill pods immediately on low CPU | Requests/tasks must drain and idempotency preserved |
| Steady-state benchmarks represent cold starts | Cold, warm, scale-out, scale-in, and soak must be measured separately |

## 17. Decision and Testing Workflow

1. **Characterize the workload:** process lifetime, request/job duration, traffic shape, idle windows, and state.
2. **Set targets:** startup-to-ready, first-result latency, throughput, p99, cost per job/request, and availability.
3. **Measure baseline:** JVM startup, framework initialization, warm-up, work time, and shutdown.
4. **Analyze JIT:** determine whether code paths live long enough to benefit from compilation.
5. **Analyze GC/memory:** live set, allocation, peak heap, native memory, and container headroom.
6. **Assess resource pools:** threads, connections, queues, caches, and file descriptors.
7. **Assess elasticity:** scale triggers, scale response time, min/max replicas, stabilization, and backend capacity.
8. **Pick a startup strategy:** JVM tuning, CDS/AppCDS, lazy/eager initialization, Native Image, or checkpoint/restore if supported.
9. **Design readiness:** admit traffic only once critical initialization/warm-up meets requirements.
10. **Design scale-in:** drain, cancellation, checkpoints, transactions, and shutdown deadlines.
11. **Benchmark cold/warm/steady:** identical workloads, CPU, memory, OS, and dependency conditions.
12. **Stress scale-out:** generate bursts and measure backlogs, capacity arrival, connection surges, and node saturation.
13. **Soak test:** run extended durations to detect leaks, cache growth, and resource drift.
14. **Verify recovery:** mid-job/request restarts, retries, and idempotency.
15. **Compare total cost:** CPU/memory seconds, idle capacity, cost per unit of useful work, and operational complexity.
16. **Roll out in stages:** canary, monitor metrics, and roll back if SLOs or resource budgets regress.

## 18. Key Takeaways

- Short-lived processes must optimize the total lifecycle; startup, warm-up, and shutdown can dominate runtime.
- Long-lived services amortize startup and JIT costs across many requests, yet require watching steady state, leaks, and drift.
- Elastic workloads pay startup/warm-up costs on every scale-out; scale-in requires draining and cleanup.
- JIT pays off when code paths get hot and processes live long enough; there is no universal warm-up threshold.
- Short jobs do not automatically benefit from artificial warm-up; measure end-to-end time.
- CDS/AppCDS reduces part of class loading; it does not replace dependency initialization or JIT warm-up.
- Native Image can cut cold starts while introducing build, compatibility, profiling, and throughput trade-offs.
- CRaC/checkpoint-restore depends on JDK/platform; resources and connections must be handled before checkpoint and after restore.
- GC strategy must fit workload and SLO; short processes can still hit allocation bursts/OOMs.
- Memory per replica multiplies by replica count; rollout overlap and sidecars increase peak demand.
- Thread/connection pools must be sized for cluster-wide capacity, not per process alone.
- Virtual threads do not expand database or downstream capacity.
- Autoscaling needs suitable signals like CPU, queue depth, lag, latency, and concurrency; use hysteresis to prevent churn.
- Scale-to-zero saves idle cost at a cold-start penalty; retain warm capacity if SLOs demand it.
- Readiness must reflect real serving ability; shutdown must drain requests/tasks within the grace period.
- Benchmarks must separate cold start, warm start, first request, steady state, scale-out, scale-in, and soak.
- Choose runtime/deployment models by cost per useful work, latency, throughput, memory, availability, and operational complexity.

To evaluate a Java application properly, start from its lifecycle and load shape. For short jobs, trim overhead before and after useful work; for long-lived services, optimize warm-up and steady state; for elastic environments, account for capacity provisioning time, cache/connection surges, and scale-in draining. Only when benchmarks cover cold starts, steady state, and real scaling events will decisions on JVM, GC, runtime, and autoscaling reflect true operational costs.

## References

- Java launcher and JVM options: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- HotSpot Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
- Class Data Sharing: https://docs.oracle.com/en/java/javase/24/vm/class-data-sharing.html
- JEP 295 — Ahead-of-Time Compilation: https://openjdk.org/jeps/295
- GraalVM Native Image documentation: https://www.graalvm.org/latest/reference-manual/native-image/
- CRaC project documentation: https://crac.org/
- Kubernetes Horizontal Pod Autoscaling: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- Kubernetes Pod lifecycle and termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Java Flight Recorder: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- Java ExecutorService: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/ExecutorService.html
