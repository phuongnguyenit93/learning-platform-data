# Warmup and JIT During Startup or Recovery

## Lesson Scope

This lesson belongs to the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** — reliability testing module. The content focuses on the impact of warmup and Just-In-Time compilation (JIT) on Java applications during startup, instance scaling, or post-incident recovery.

A Java application may already report ready yet still fail to reach steady-state performance. When a JVM first starts, many classes are not yet loaded, code often runs via the interpreter or early compilation tiers, execution profiles are incomplete, application caches are cold, and connection pools may not be established. HotSpot may compile hot methods into more optimized machine code while the application is already serving load. That process requires CPU and can cause latency fluctuations.

Therefore, reliability testing must distinguish process start time, readiness time, warmup time, and time to stable performance. During failover or restarts, new instances can repeat the cold-start phase right when the system needs to absorb recovery load. Failing to measure this phase yields overly optimistic RTO reports compared to real user experience.

After this lesson, learners will be able to:

- Explain the roles of the interpreter, tiered compilation, JIT profiles, and deoptimization.
- Distinguish startup, readiness, warmup, and steady state.
- Design warmup workloads representative of real traffic without producing business side effects.
- Measure compile activity, compilation queues, code cache, CPU, GC, and latency.
- Test cold starts, scale-out, restarts, and failover under load.
- Evaluate warmup's impact on SLI/SLOs, RTO, and recoverability.
- Select readiness and rollout policies grounded in measured evidence.

## 1. Why JVM Startup Can Be Slow or Variable

When a Java process starts, the JVM and application perform substantial work both before and while receiving load:

1. Initialize the runtime, heap, garbage collector, and internal threads.
2. Load, verify, link, and initialize required classes.
3. Initialize frameworks, dependency injection, configuration, serializers, and clients.
4. Establish connection pools, caches, and dependency connections.
5. Execute bytecode through the interpreter or initial compilation tiers.
6. Collect profiles of executed methods and branches.
7. Compile hot code paths into more optimized machine code.
8. Adjust profiles or deoptimize when optimization assumptions no longer hold.

These steps are not strictly sequential. Much work happens in parallel, and some initializes only when the first request touches a given code path. Consequently, a simple health check can succeed while critical endpoints remain un-warmed.

Fast process startup does not mean immediate peak serving capability. Conversely, an application with a long warmup does not necessarily have poor startup if operational policy keeps the instance out of traffic until defined readiness criteria are met.

## 2. Interpreter and JIT Compilation

Java bytecode can execute via an interpreter or be compiled into machine code. With HotSpot and common tiered compilation setups, the JVM uses multiple execution and compilation levels to balance startup time against long-term performance.

### 2.1. Interpreter

The interpreter executes bytecode without compiling entire methods into optimized machine code upfront. This lets the application start running early and collect telemetry on actual execution behavior.

Early on, some code paths may exhibit higher latency compared to steady state. Even so, the interpreter still plays a role in gathering profiles and running cold methods.

### 2.2. Tiered Compilation

Tiered compilation combines different compilation levels. At a high level:

- Initial execution tiers prioritize fast startup and profile collection.
- C1 can compile faster with optimizations suited for early execution.
- Higher tiers leverage collected profiles for stronger optimization; C2 is typically HotSpot's optimizing compiler in standard tiered configurations.

Do not assume every method passes through the exact same sequence of tiers or eventually reaches maximum optimization. The JVM decides based on invocation frequency, profiles, thresholds, and resources. Infrequently called methods may stay interpreted or remain at lower compilation tiers.

### 2.3. Profiles and Optimization

The JIT can leverage runtime data such as:

- Method invocation frequency.
- Actual object types observed at call sites.
- Frequently taken conditional branches.
- Loop behavior.
- Data type distributions and characteristics.

Profiles help the compiler optimize common code paths. If a warmup workload hits only one endpoint or uses overly simplistic data, generated profiles may misrepresent real traffic.

For example, an endpoint might handle most warmup requests with a single interface implementation, whereas production exercises multiple implementations. Type assumptions may fail, forcing the JVM to deoptimize or recompile.

### 2.4. On-Stack Replacement and Deoptimization

A long-running loop can be compiled mid-execution via on-stack replacement (OSR). Thus, a method need not return and be called anew to benefit from JIT.

Deoptimization occurs when an optimization assumption becomes invalid. The JVM may transition affected frames back to a safer execution mode, update profiles, and recompile. Deoptimization is not inherently a bug, yet if it recurs frequently under shifting workloads, it can contribute to CPU and latency jitter.

## 3. Types of Warmup to Distinguish

Warmup is a broad term encompassing more than JIT.

| Warmup Type | Work Being Warmed | Example |
|---|---|---|
| JVM/JIT warmup | Profiles and machine code for execution paths | Repeatedly calling representative endpoints |
| Class warmup | Loading and initializing classes | Initializing serializers or validators |
| Framework warmup | Metadata, dependency injection, reflection | Initializing routes and mappers |
| Connection warmup | Connections to dependencies | Opening a set of valid connections |
| Cache warmup | Frequently accessed data | Preloading catalogs or configurations |
| Data-path warmup | Processing paths with realistic payloads | Serializing, deserializing, and sample queries |
| Runtime warmup | Threads, buffers, and shared resources | Initializing executors and buffer pools |

Specify the warmup type in the test plan. If you merely observe an endpoint getting faster after a few minutes, you cannot conclude JIT was the cause; caches, connection pools, or preloaded data might equally explain the speedup.

Design controlled experiments to isolate factors:

- Run with cold cache vs. warm cache while keeping load equivalent.
- Compare paths with business warmup vs. without warmup.
- Collect JIT compilation logs or JFR to observe compile activity.
- Keep connection pools prepared identically across test groups.
- Use cache-independent endpoints or workloads to isolate runtime effects.

## 4. Startup, Readiness, Warmup, and Steady State

These four milestones must be defined separately.

- **Process start:** the JVM process begins executing.
- **Readiness:** the application meets conditions allowing it to receive traffic per deployment policy.
- **Warmup complete:** warmup activities have satisfied defined criteria.
- **Steady state:** operational metrics stabilize within a validation window.

An application may become ready before JIT warmup finishes if the system accepts higher initial latency. Another system may hold instances out of traffic until warmup completes. This is an operational trade-off based on SLOs and the spare capacity of remaining instances.

Do not use a single health endpoint to represent all states. Liveness only needs to indicate the process is alive by appropriate criteria; readiness must verify dependencies and serving capability; warmup status can be a separate controller condition or deployment policy gate.

Example milestones to record:

| Milestone | Meaning | Measurement Source |
|---|---|---|
| T0 | JVM process starts | Runtime/orchestrator |
| T1 | HTTP server binds port | Application log |
| T2 | Liveness passes | Probe |
| T3 | Readiness passes | Readiness probe |
| T4 | Warmup workload completes | Warmup controller |
| T5 | Performance reaches steady-state window | Metrics |
| T6 | Instance receives full target traffic | Load balancer/orchestrator |

Milestones may overlap depending on design. What matters is not collapsing them into one startup number when the goal is understanding recovery under load.

## 5. Designing a Representative Warmup Workload

Warmup must exercise the code paths the application actually uses. A warmup that only hits the root or health endpoint usually fails to warm serializers, queries, business rules, and dependency clients on real business paths.

A warmup profile should specify:

- Allowed endpoints or operations.
- Operation mix close to the target workload.
- Representative payload sizes and distributions.
- Common data types and implementations.
- Request count, concurrency, and arrival rate.
- Maximum duration and completion criteria.
- Metrics used to evaluate warmup effectiveness.
- Safeguards to avoid side effects and junk data.

Example profile:

| Operation | Warmup Share | Purpose |
|---|---:|---|
| Read order | 50% | Warm mapping and read path |
| Calculate price | 20% | Warm business logic |
| Check inventory | 20% | Warm clients and serializers |
| Validate request | 10% | Warm validation path |

Shares are illustrative. Profiles should derive from reviewed telemetry or workload models. If production spans diverse payload types or tenants, warmup must represent key cohorts without introducing sensitive data into tests.

### 5.1. Avoiding Business Side Effects

Warmup must never inadvertently create real orders, charge accounts, send emails, trigger notifications, or mutate irreversible data. Options include:

- Dedicated datasets in test environments.
- Read-only operations if sufficient to warm critical code paths.
- Synthetic requests using warmup-dedicated tenants and resources.
- Stable idempotency keys for retryable operations.
- Verified transaction rollbacks or cleanups where appropriate.

Never send synthetic requests sharing IDs with production data if duplicates or overwrites could occur. If warmup requires write operations, establish an explicit contract covering data, side effects, and cleanup.

### 5.2. Warmup Intensity

Ramping concurrency too fast can overload a fresh instance before it even serves normal traffic. Warmup should ramp up gradually and enforce resource limits.

Illustrative strategy:

1. Send a few sequential requests to validate code paths.
2. Increase concurrency in small steps.
3. Hold moderate load while observing compile activity and latency.
4. Stop increasing when warmup targets are met or resources hit thresholds.
5. Wait through a validation window before admitting full traffic.

Do not rely solely on a fixed request count as the completion condition. Two runs can experience different compilation activity due to CPU, JDK, code version, or profile differences; combine latency, throughput, and runtime metrics.

## 6. Measuring JIT and Compilation Activity

Observe both external outcomes and internal JVM behavior.

Useful signals:

- Number of methods compiled over time.
- Queued compile tasks and compilation time if collectible.
- Compiler thread count and CPU consumed by compilers.
- Compilation tiers and hot methods.
- Deoptimizations and uncommon traps if tooling supports them.
- Code cache used, free space, and full conditions.
- JIT compilation time and compile bursts.
- Fraction of requests passing through warmup vs. steady-state phases.

JFR (Java Flight Recorder) can collect runtime, compilation, CPU, thread, and GC events depending on JDK version and configuration. JIT compilation logs also aid deep diagnostics. Tools and event names vary by JDK version and vendor, so verify on your target runtime.

Example diagnostic command in a test environment:

    jcmd <pid> JFR.start name=warmup settings=profile duration=5m filename=warmup.jfr

Use `jcmd` to inspect supported JVM info, but do not assume all commands or events match across versions. JFR `profile` carries overhead; measure that overhead and enable only the detail required for the experiment.

Certain JVM flags aid compilation diagnostics in test environments. Verify diagnostic or logging flags against the exact JDK in use; never push heavy diagnostic flags into production merely because they helped in a benchmark.

## 7. Code Cache, Compiler Threads, and CPU Contention

JIT requires CPU resources to compile. When many instances start simultaneously or load spikes after failover, compiler threads can contend with request threads for CPU.

Phenomena to observe:

- CPU spikes during warmup without a proportional rise in throughput.
- Compilation queue backlogs under CPU limits.
- Request threads slowing down due to CPU contention.
- Code cache nearing limits or emitting related warnings.
- Deoptimizations or recompilations when profiles shift.
- GC and allocation rate shifting due to warmup workloads.

Do not blindly raise compiler thread counts to drain compile queues without measuring the effect on application threads. Higher compiler parallelism can shorten compilation time at the expense of extra CPU, degrading latency for live requests.

During testing, record container CPU quotas and throttling. A JVM may behave smoothly on a developer workstation yet warm up sluggishly inside a CPU-throttled container. Always run with the deployment environment's exact resource limits.

The code cache stores compiled machine code. If it nears capacity or fragments under runtime conditions, compilation can be impacted. Monitor code cache usage and JVM warnings; never resize it simply to make results look better without understanding the cause.

## 8. Warmup and Garbage Collection

Warmup generates allocations across requests, frameworks, serializers, and caches. This can shift heap occupancy and GC frequency.

Measure:

- Allocation rate.
- Heap occupancy before and after warmup.
- GC count and pause durations.
- Concurrent GC activity if supported by the collector.
- Promotion or old-generation growth.
- Warmup's impact on normal request latency.

If warmup loads large caches or retains long-lived objects, post-warmup heap may differ substantially from startup heap. An instance might show better latency yet have tighter memory headroom. Therefore, warmup is healthy only if all SLIs and resource bounds remain satisfied.

Do not compare two runs with different collectors, heap sizes, CPU quotas, or datasets without explicit notation. GC behavior depends on runtime, load, and object lifetimes.

## 9. Warmup After Restart, Scale-Out, and Failover

Warmup becomes a reliability concern when the system must launch fresh instances precisely while load is rising or part of the cluster is down.

### 9.1. Restarting an Instance

When an instance restarts:

- JIT profiles from the old process are gone.
- Class initialization and framework startup repeat.
- Connection pools and local caches must be rebuilt.
- The fresh instance may show elevated latency on its initial requests.

If the load balancer routes traffic too early, early requests suffer heavy tail latency. If it keeps the instance out of traffic too long, surviving instances carry extra load longer. Measure both sides to select a readiness policy.

### 9.2. Scale-Out

When an autoscaler adds multiple instances:

- Multiple JVMs boot and warm up simultaneously.
- Compiler threads and class loading can create CPU bursts.
- New instances open connections to databases or dependencies concurrently.
- Cache warmups can trigger concurrent read spikes.
- Load balancers may distribute traffic unevenly.

This is a form of thundering herd. Rate-limit scale-out, ramp warmup, cap new connections, and stagger prewarming where appropriate.

### 9.3. Failover

After failover, surviving instances absorb extra traffic while replacement instances remain cold. The system can experience two waves of degradation:

1. Surviving instances take higher load immediately upon losing capacity.
2. Replacement instances join un-warmed, dragging out performance recovery longer than expected.

Measure failover, instance ready, warmup complete, and steady state separately. If RTO is defined as the time until the system serves within SLO again, warmup must be included in RTO whenever it is a prerequisite for meeting SLO.

## 10. Readiness and Traffic Admission Policies

Readiness policies dictate when an instance may receive traffic. Options include:

- Admit traffic immediately once the app and core dependencies are ready.
- Admit partial traffic and ramp up via canary/gradual admission.
- Admit full traffic only after warmup satisfies criteria.
- Use prewarming before placing the instance into the serving pool.

No single policy fits every system. Holding instances out until JIT finishes all compilations may delay new capacity too long. Admitting them too early can expose users to high latency. Choices must balance latency SLOs, spare capacity, startup speed, and resource cost.

Readiness probes must not execute heavy workloads every few seconds. Isolate a bounded warmup controller or startup task that reports clear status. Probes need timeouts, failure thresholds, and defined behavior when warmup fails.

If warmup cannot complete because a dependency is failing, the instance should not endlessly loop requests and add load. Enforce deadlines, retry policies, and observable error states.

## 11. Designing a Test Matrix

| Scenario | Conditions | What to Measure |
|---|---|---|
| Cold start | Fresh JVM, cold caches | Process start, readiness, initial latency |
| Sequential warmup | Representative profile, low concurrency | Latency curve and compile activity |
| Ramped warmup | Phased load ramp-up | CPU, compile queue, p95/p99 |
| Steady state | Stable load post-warmup | Performance baseline |
| Restart under load | Replace one instance while cluster serves | Capacity, latency, and readiness |
| Concurrent scale-out | Add multiple JVMs in a short window | CPU burst, connection surge, warmup duration |
| Failover | Lose partial capacity then add new instance | RTO, SLO, and recovery trajectory |
| Cold cache vs. warm cache | Hold JIT state comparable if possible | Separate cache vs. JIT effects |
| Shifting JIT profile | Change request mix or data types | Deoptimization, recompilation, latency |
| CPU throttling | Container CPU limits | Compile throughput and request latency |
| Long-running | Repeat restart/warmup across cycles | Drift, code cache, memory, and stability |
| Warmup disabled | No prewarm before traffic | Control group against warmup policy |

Each scenario must hold build, JDK, heap, GC, CPU quota, topology, and workload constant except for the variable under study. Repeat enough times to separate random variance from systematic shifts.

## 12. Measuring Latency Properly

Startup latency follows a different distribution from steady state. A single average can mask severely slow initial requests.

Collect:

- p50, p90, p95, p99, and max across time windows.
- Latency of the very first request and initial requests after each phase.
- Latency by endpoint and payload class.
- Concurrent throughput and error rate.
- Sample counts per window.
- Latency plotted by instance age since start.

Plot latency over time from process start. Annotate `T_ready`, `T_warmup_complete`, compile bursts, and steady state. This reveals whether latency drops alongside JIT compilation completion, cache loading, or connection pool stabilization.

Never strip slow initial requests from reports if real users could receive them. You may report startup windows and steady-state windows separately, but keep both results.

For valid comparisons, use identical request definitions, sampling policies, and measurement windows. Histogram aggregation needs buckets fine enough for the SLO; overly coarse buckets make percentiles inaccurate.

## 13. SLI/SLOs and RTO for Startup or Recovery

A possible SLI set includes:

- Startup duration: from process start to readiness.
- Warmup duration: from readiness or warmup start to defined warmup completion.
- Time to stable performance: time to reach the steady-state window.
- Request latency during the startup window.
- Error rate and timeout rate during the startup window.
- Available capacity during rollout/failover.
- CPU and memory headroom during warmup.

Illustrative example targets:

| SLI | Example Target |
|---|---|
| Readiness | Within 30 seconds after process start |
| Warmup complete | Within 90 seconds after readiness |
| p95 post-warmup | Within endpoint SLO |
| Startup error rate | Below published threshold |
| Recovery capacity | Sufficient capacity for target load within RTO |
| CPU headroom | No sustained throttling past limits |

Thresholds must come from real SLOs. Do not treat 90 seconds as a universal standard.

RTO requires an unambiguous endpoint. If the system is considered recovered only once new instances are warmed up and the service meets SLO, `T_stable` is the endpoint. If the business permits degraded-capacity serving before warmup finishes, define tiered milestones: minimum service restored and full capacity restored.

RPO primarily concerns preserved data after incidents, yet warmup must also check side effects. If warmup triggers write operations or emits events, prove prewarming creates no duplicates, emits no live events, and causes no unintended business state mutations.

## 14. JDK, CDS, and Startup Cost Reduction Approaches

Several techniques reduce startup costs, though they target different bottlenecks:

- **Class Data Sharing (CDS):** shares archived class metadata to trim part of class-loading overhead and memory footprint. Capabilities and setup depend on the JDK.
- **AppCDS:** extends archives to application classes in supported environments/JDKs.
- **AOT-related features:** can lower certain runtime or startup costs depending on JDK and technology; verify concrete behavior.
- **Native image:** changes the deployment model and startup/runtime characteristics; not equivalent to standard HotSpot JIT warmup.
- **Trimming classpath and initialization:** avoid initializing unneeded classes or frameworks on the startup path.
- **Controlled lazy initialization:** defer seldom-used components, while measuring first-call latency and readiness impact.

Never adopt a technique based solely on startup benchmarks. Measure long-term throughput, latency, memory, CPU, compatibility, and post-restart behavior. A startup optimization can alter steady-state performance or profile generation.

## 15. Example Safe Warmup Workflow

A workflow may include:

1. Start the JVM and initialize the application.
2. Verify core dependencies and readiness.
3. Load permitted configuration or cache data.
4. Execute warmup requests against test endpoints or safe datasets.
5. Collect latency, throughput, and compile activity.
6. Check CPU, heap, and error-rate thresholds.
7. Wait for a stability window.
8. Mark the instance warmup complete.
9. Admit traffic following a ramp policy.
10. Keep monitoring latency and roll back admission if SLOs breach.

Pseudo configuration:

    warmup:
      enabled: true
      deadline: 90s
      profile: order-api-representative-v3
      concurrency:
        initial: 1
        maximum: 8
        rampStep: 2
      completion:
        minimumRequests: 500
        stableWindow: 30s
        p95Maximum: 250ms
        errorRateMaximum: 0.5%
      safety:
        cpuMaximum: 85%
        heapMaximum: 75%
      admission:
        mode: gradual

Fields and units here illustrate a hypothetical runner. Real implementations must define the schema, percentile calculation, minimum sample size, timeout handling, and failure handling if completion criteria are not met. Never rely solely on request count if the workload has not covered required code paths.

## 16. Long-Running and Multi-Cycle Testing

One successful restart is not enough to prove warmup stability. Cumulative issues can emerge:

- Code cache or memory failing to return to baseline.
- Connection pools opening more connections on each cycle.
- Warmup populating unbounded caches.
- Compiler threads contending for CPU when multiple instances start together.
- Shifting JIT profiles causing repeated compile/deoptimize cycles.
- New instances admitting traffic too early in some rollouts.
- Warmup controllers hanging or retrying unboundedly.

Design soak tests incorporating restart, warmup, traffic ramp, and recovery cycles. After each cycle, record startup duration, warmup duration, time-to-steady-state, code cache, compile activity, CPU, GC, memory, and latency. Compare trends across cycles rather than only individual runs.

If a cycle fails criteria, halt or flag the run per policy. Do not keep looping faults automatically and mask the first point of violation.

## 17. Test Execution Procedure

1. **Lock the hypothesis:** clarify whether warmup aims to improve initial latency, recovery time, or post-failover capacity.
2. **Freeze the environment:** record JDK vendor/version, JVM flags, heap, GC, CPU quota, image digest, and topology.
3. **Select workload:** represent real endpoints, payloads, data, and request distributions.
4. **Define milestones:** process start, readiness, warmup start/end, traffic admission, and steady state.
5. **Configure telemetry:** metrics, JFR, compilation logs, traces, and application logs.
6. **Run baseline:** cold start without warmup or current policy, under controlled load.
7. **Run warmup:** apply the defined profile and admission policy.
8. **Run restart/failover:** repeat under background load and controlled capacity loss.
9. **Reconcile:** inspect latency, errors, CPU, compilation, GC, memory, connections, and side effects.
10. **Evaluate SLO/RTO:** compute time to stable performance per locked definition.
11. **Compare:** hold build and conditions identical, changing one primary factor at a time.
12. **Report:** archive config, run ID, JFR, metrics, traces, timelines, and limitations.

## 18. Common Mistakes

- Treating readiness as proof that JIT warmup is complete.
- Calling only health endpoints during warmup.
- Using workloads unrepresentative of production code paths.
- Triggering business side effects during prewarming.
- Admitting full traffic before verifying latency.
- Holding instances out of traffic too long without accounting for cluster capacity impact.
- Looking only at total compilation count while ignoring latency and CPU.
- Increasing compiler threads without measuring CPU contention.
- Ignoring code cache, GC, and CPU throttling.
- Comparing runs across different JDKs, heaps, GCs, or CPU quotas without documenting differences.
- Enabling JFR or heavy logging without measuring overhead.
- Excluding slow initial requests from reports even though users can hit them.
- Collapsing startup, warmup, and recovery into a single unexplained milestone.
- Marking RTO complete as soon as the process or health endpoint responds.
- Failing to test repeated warmups across multiple failover cycles.

## 19. Testing Checklist

**Before running**

- [ ] Recorded JDK vendor/version and JVM flags.
- [ ] Recorded heap, GC, CPU/memory limits, and topology.
- [ ] Defined process start, readiness, warmup, and steady state.
- [ ] Selected representative workload and safe datasets.
- [ ] Verified warmup creates no unintended side effects.
- [ ] Enabled metrics, traces, JFR, or appropriate compilation diagnostics.
- [ ] Locked SLI/SLOs, RTO, and safety limits.

**During execution**

- [ ] Measured latency by instance age.
- [ ] Recorded readiness and warmup milestones.
- [ ] Tracked compile activity, code cache, and compiler CPU.
- [ ] Tracked GC, heap, threads, pools, and CPU throttling.
- [ ] Ran control endpoints if applicable.
- [ ] Checked error rates and side effects.
- [ ] Recorded cold start, warmup, traffic admission, and steady state separately.

**After running**

- [ ] Compared cold start against the warmup policy.
- [ ] Verified SLOs across startup and recovery windows.
- [ ] Calculated RTO to the defined recovery milestone.
- [ ] Checked resources and code cache across multiple cycles.
- [ ] Reconciled warmup data and side effects.
- [ ] Saved run ID, build, JDK, config, JFR, and fault timeline.
- [ ] Documented limitations and assumptions.

## 20. Sample Result Report Template

| Field | Information to Record |
|---|---|
| Test ID / Run ID | Run identifier |
| Service build | Commit SHA and image digest |
| Runtime | JDK vendor/version, JVM flags, GC |
| Environment | CPU/memory quota, topology, replicas |
| Warmup profile | Version, workload mix, seed, concurrency |
| Startup | T0 process start, T1 server ready, T2 readiness |
| Warmup | Start/end, request count, completion reason |
| Steady state | Window, p50/p95/p99, throughput, error rate |
| JIT | Compile activity, queue, deoptimization, code cache |
| Runtime resources | CPU, heap, GC, threads, connections |
| Scenario | Cold start, restart, scale-out, or failover |
| Recovery | Time to ready, time to warm, time to stable |
| SLO/RTO | Assertions, thresholds, results, and calculation method |
| Side effects | Generated data or events and reconciliation results |
| Evidence | Metrics, JFR, logs, traces, config digest |
| Conclusion | PASS/FAIL/INCONCLUSIVE per assertion |
| Limitations | Measurement windows, sampling, environment, and assumptions |

A run must be marked `INVALID` if timestamps cannot be verified, the workload failed conditions, critical telemetry is missing, or runtime configuration changed between phases without documentation. `FAIL` means the test was valid yet the system failed one or more assertions.

## Conclusion

Warmup and JIT directly affect latency during the first minutes after JVM startup and can slow recovery after restarts, scale-out, or failover. To test properly, distinguish process start, readiness, warmup complete, and steady state; use representative workloads; and observe compilation, code cache, CPU, GC, and latency by instance age.

Warmup must be evaluated alongside traffic admission policies and cluster-wide capacity. Keeping instances out of traffic too long reduces capacity, while admitting them too early causes tail latency. A complete test repeats cold starts and recoveries under load, verifies SLI/SLOs, and measures RTO until the service genuinely stabilizes. Preserved evidence must include JDK/build/config, warmup profiles, metrics, JFR, traces, timelines, and side-effect reconciliation results.
