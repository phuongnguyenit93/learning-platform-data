# Load Testing and the Impact of Cold Starts

A service may respond well once running steadily yet respond slowly or fail during the first few minutes after startup. This phenomenon frequently occurs when deploying a new version, scaling out, restarting nodes, recovering from incidents, or waking a serverless function from sleep. Load tests measured solely on an already-warmed system can miss the period when users experience the greatest impact.

Load testing evaluates how a system handles a defined demand profile, including traffic volume, concurrent users, request arrival rate, and sustained load duration. A cold start describes the first launch or first execution when part of the required resources have not yet been initialized or warmed. Depending on architecture, initialization may involve compute provisioning, process startup, image pulling, runtime loading, connection establishment, cache loading, or code compilation.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, these two factors must be tested together to determine whether a release meets its SLOs under realistic conditions. Teams should measure steady-state performance and startup latency separately, and then test rollout, scale-out, and recovery scenarios where multiple instances begin serving simultaneously.

## 1. What Questions Does Load Testing Answer?

Load testing determines a system's performance and processing capacity under an intentional load model. It helps answer:

- How many requests or transactions per second can the system handle?
- How does latency change as concurrent requests increase?
- When do CPU, memory, network, database, or queues become bottlenecks?
- At what load level does the error rate begin to rise?
- Does the system maintain SLOs during peak hours?
- When adding replicas, does throughput scale proportionally?
- After a rollout or scale-out, how long does the system take to return to steady state?

Load testing is more than generating huge numbers of requests. A useful test must simulate request types, operation ratios, data, think time, and load distribution close to how users or other systems actually use the service.

## 2. Distinguishing Load, Stress, Spike, and Soak Tests

Performance tests serve distinct goals:

| Test type | Objective | Execution pattern |
|---|---|---|
| Load test | Verify the system handles expected load | Ramp up to defined normal or peak load |
| Stress test | Find limits and degradation behavior | Increase load past design capacity until errors or saturation appear |
| Spike test | Check reaction to sudden load bursts | Jump rapidly from low to high load and back down |
| Soak test | Detect cumulative issues over time | Sustain steady load over an extended duration |
| Cold-start test | Measure startup time and serving quality on fresh resources | Create conditions where caches/runtimes/instances are un-warmed |
| Scalability test | Evaluate capacity growth when adding resources | Vary replicas or nodes and measure throughput/latency |

A test campaign can combine multiple types. For example, a load test on a warm fleet checks steady capacity; a spike test checks reaction to traffic peaks; a cold-start test measures the impact when the autoscaler spins up new instances.

Do not use stress test results to describe normal operating capacity. Stress tests primarily identify limits and degradation modes, whereas capacity targets should be set with headroom while still meeting SLOs.

## 3. What Is a Cold Start?

A cold start is the period during which a component must perform initialization work before it can serve requests at normal performance. The concept depends on architecture:

- **New container or pod:** the scheduler must find a node, the image may need pulling, volumes are mounted, and the process starts.
- **New VM:** the system provisions the machine, boots the OS, configures agents, and starts the application.
- **Serverless function:** the platform may allocate an execution environment, download the package, initialize the runtime, and run initialization code.
- **JVM or JIT-based runtimes:** class loading, dependency initialization, and hot compilation can make initial requests slower.
- **Cold cache:** data is not yet in memory cache, CDN, or local cache, forcing early requests to read from the origin.
- **New connection pool:** the application must establish TLS/database connections and complete handshakes before processing efficiently.

Cold starts have no single universal time definition across platforms. A team must state the exact start and end points of the measurement—for example, from pod creation request to Pod Ready, or from the first request to its completed response. Those two measurements answer different questions.

## 4. Stages Contributing to Cold-Start Latency

Startup latency can accumulate across sequential or overlapping stages:

1. **Provisioning:** allocating a VM, node, or execution environment.
2. **Scheduling:** finding suitable resources and assigning the workload to a node.
3. **Image/package loading:** pulling a container image, function package, or dependencies.
4. **Storage setup:** mounting volumes, reading secrets/configurations, or loading files.
5. **Process bootstrap:** initializing the process, runtime, and libraries.
6. **Application initialization:** loading configs, instantiating objects, loading models, or initializing modules.
7. **Dependency connection:** DNS resolution, TLS handshakes, database connections, and connecting to other services.
8. **Cache population:** loading required data into memory caches or local caches.
9. **Readiness transition:** the application meets conditions to accept traffic.
10. **First-request work:** handling the first request, potentially including lazy initialization or JIT compilation.

Not every application experiences all of these stages. Use timestamps, traces, and logs to measure each segment instead of lumping everything under a generic "startup" label.

## 5. How Warm Starts and Cold Starts Differ

A warm start occurs when the environment already exists and part of the resources are pre-initialized—for instance, the process is running, libraries are loaded, connection pools hold open connections, and caches contain frequently accessed data.

A cold start typically begins with one or more uninitialized states. However, cold does not necessarily mean every cache is empty or the entire infrastructure reboots. A new pod on a node that already holds the image skips image pulls; a function with a new execution environment might use a shared cache; a fresh process may benefit from a warm OS page cache.

Therefore, define specific test states:

| State | Example conditions |
|---|---|
| Cold instance | New instance, process not yet running |
| Cold application | Fresh process, internal caches empty |
| Warm process, cold cache | Process exists, application cache cleared |
| Warm dependency, cold client pool | Database active, connection pool newly created |
| Warm fleet | Instances Ready, caches and connection pools stabilized |
| Scale-out cold capacity | Fleet serving load while autoscaler creates new instances |

Without documenting the state, two tests labeled "cold-start" may measure completely different conditions.

## 6. Why Cold Starts Affect Users

When new instances are not ready yet, requests may wait, queue up, route to other instances, or fail. Once instances are Ready but caches or connection pools remain cold, initial requests can still be slow.

Common impacts:

- Increased time to first response.
- Worsened p95 or p99 latency for a period of time.
- Higher timeout and error rates when many instances start simultaneously.
- Traffic piling onto old instances, overloading them while waiting for new ones.
- Growing queue backlogs because new workers cannot keep up immediately.
- Sudden spikes in database connections and cache-miss queries.
- Higher costs because autoscalers must hold extra capacity or over-scale to offset startup time.
- A rollout violating SLOs even though warmed performance remains strong.

The impact extends beyond the very first request. If simultaneous startups cause thousands of instances to fetch data or open connections together, shared dependencies can overload and trigger cascading impacts.

## 7. Designing Realistic Workload Models

A workload model should reflect how real traffic reaches the system. Determine:

- Average, peak-hour, and short-burst request rates.
- Mix of endpoints or transaction types.
- Concurrent users and think time between actions.
- Request/response sizes and payload distributions.
- Read/write ratios and hot/cold data access patterns.
- Tenant, user, key, or partition distributions.
- Cache hit/miss ratios and new-data arrival rates.
- Retries, timeouts, and client behavior.
- Dependencies invoked within a single transaction.

Hitting a single lightweight endpoint with a tiny payload does not represent real business flows involving multiple database queries, helper service calls, and event writes.

Test data should be diverse enough to avoid 100% cache hits or hitting a single key. For sensitive data, use synthetic data or copies processed per policy.

## 8. Choosing Load Models: Closed vs. Open Workloads

Two common load-generation models behave differently:

- **Closed workload:** maintains a fixed number of virtual users; each user sends a request, waits for the response, and only then sends the next request. When the system slows down, request generation rate automatically drops.
- **Open workload:** sends requests at a fixed arrival rate, independent of previous response times. When the system slows down, requests pile up or the generator must report falling behind.

Closed workloads fit sequential interactive users. Open workloads fit systems receiving events or requests at an external arrival rate.

Relying solely on a closed workload lets an overloaded, slow system throttle the generator and mask the severity of overload. For fixed arrival-rate workloads, monitor both intended and actual request rates to catch generators failing to keep pace.

Avoid coordinated omission: when a generator only measures latency of requests actually sent, periods where requests should have been sent but were delayed due to system slowness drop out of the statistics. Choose tools and load models that record expected request dispatch times accurately.

## 9. Metrics to Measure

A load test should monitor both user experience and system state simultaneously.

| Group | Metrics | Meaning |
|---|---|---|
| Latency | p50, p90, p95, p99, max | Response time distribution |
| Throughput | requests/s, transactions/s | Completed work volume |
| Reliability | error rate, timeouts, retries | Level of failed requests |
| Concurrency | active requests, in-flight work | Volume of work currently executing |
| Saturation | CPU, memory, disk I/O, network | Resource utilization |
| Queue | depth, lag, wait time | Work waiting to be processed |
| Database | connection count, query latency, lock wait | Data dependency health |
| Startup | provisioning, startup, Ready time | Time until instance is ready |
| Cold request | first-request latency, init duration | Initialization cost on initial requests |
| Cache | hit ratio, miss rate, load time | Cache warmth |
| Autoscaling | scale decisions, pending pods, node ready time | Capacity addition capability |

Do not look only at average latency. Averages hide very slow tail requests; p95/p99 reveal tail latency but require sufficient sample sizes. With only a few dozen requests, p99 is unstable and should not drive conclusions.

Align how latency is measured across clients, load balancers, and servers. Client-side latency typically includes DNS, connection, TLS, queuing, and network time; server-side latency may measure only internal application processing.

## 10. Measuring Cold Starts Repeatably

To measure cold starts reliably, control conditions and repeat enough times:

1. Define the cold state to measure: new instance, new process, cold cache, or new connection pool.
2. Clear or isolate caches strictly within the test scope; never flush shared production caches.
3. Spin up new instances or return the workload to scale-to-zero per scenario.
4. Record timestamps at provisioning, process start, readiness, and first request.
5. Send the first request with a representative payload.
6. Record latency and outcome of the first request.
7. Send subsequent requests to measure the warm-up curve.
8. Repeat across multiple startups and multiple nodes/zones if necessary.
9. Compare cold-start distributions against warm starts.
10. Document runtime configuration, image, resources, and dependencies.

Report the distribution of cold-start durations rather than a single average. Occasional very slow startups can arise from new nodes, image pulls, DNS, or dependencies. These tail events often matter most for SLOs.

Distinguish time from resource creation to Ready versus time from first request to response. A system with fast readiness but high first-request latency can still expose users to slowness.

## 11. Load Testing During Scale-Out

A critical scenario occurs when the system is under load and the autoscaler must add instances. Meanwhile, new instances cannot serve immediately while old instances keep absorbing traffic.

Test scenario:

1. Start the fleet at minimum replicas.
2. Ramp load up close to the autoscaling threshold.
3. Increase arrival rate to trigger scale-out.
4. Track when the autoscaler decides, pods/VMs are created, Ready, and receive traffic.
5. Measure latency, error rate, queue depth, and saturation throughout the transition.
6. Sustain load until new capacity stabilizes.
7. Reduce load and watch scale-in, draining, and impact on in-flight requests.

Verify whether the autoscaler reacts fast enough relative to traffic growth speed. If provisioning takes 90 seconds while load doubles in 10 seconds, the system needs headroom or queues to absorb the lag.

Autoscaling cannot create capacity instantaneously. Increasing min replicas, keeping a warm pool, using scheduled scaling, or tuning thresholds can reduce cold-start impact at the expense of higher cost.

## 12. Testing During Rolling Deployments and Canaries

Rollouts create a mixed state: new instances start up while old instances keep serving. Tests must observe both groups.

Check that:

- New instances do not receive traffic before readiness passes.
- Readiness does not turn Ready prematurely before essential caches or dependencies are ready.
- Startup probes grant the application reasonable initialization time.
- Traffic does not pile excessively onto old instances while waiting for new ones.
- Image pulls and startups do not exhaust node resources.
- The new version does not trigger a database connection storm.
- Canaries run long enough to observe first-request and warm-up behavior.
- Upon rollback, old instances can resume traffic and data remains compatible.

Do not make readiness wait for every possible cache to fill if those caches are non-essential. Doing so prolongs rollouts. Decide which components must be ready before serving traffic and which can warm gradually in the background.

## 13. Cache Warming and Prewarming

Cache warming preloads frequently used data or state to reduce cache misses when instances start serving. Prewarming typically happens before shifting traffic or ahead of anticipated load peaks.

Approaches:

- Call representative endpoints or queries on new instances before admitting traffic.
- Preload popular datasets from databases or object storage.
- Warm CDN caches with controlled requests.
- Pre-establish dependency connection pools.
- Load large models or configurations during startup.
- Use a warm pool to keep pre-initialized instances on standby.

Consider the limits:

- Aggressive warming can overload databases or cache servers.
- Large cache keyspaces can make prewarming take too long.
- Data may change between warming and serving.
- Preloading too much data increases memory pressure.
- Old cache entries may be incompatible with new schemas or versions.
- Warming does not replace cold-start testing since users can always request unseen keys.

Prewarm only data with clear payoff. Use rate limits, batching, and concurrency caps to avoid creating new load spikes on dependencies.

## 14. Optimizing Container and Image Startup

For containers, part of startup delay stems from images and runtime configuration:

- Overly large images increase pull time.
- Unnecessary layers or dependencies inflate image size.
- Startup scripts execute long synchronous tasks.
- Migrations or data seeding run inside every replica.
- Applications load large models or files before opening the serving port.
- Overly low CPU requests throttle startup.
- Nodes lack cached images and must pull from the registry.

Improvements:

- Use multi-stage builds and minimal images.
- Strip unused packages, files, and layers from runtime images.
- Host images in registries close to target environments or use distributed caching.
- Avoid running migrations concurrently in every replica.
- Move non-essential warm-up work to background tasks.
- Set CPU/memory requests suited to startup needs.
- Measure image pull, container creation, and application initialization separately.
- Tune startup probes and readiness probes with realistic timings.

Smaller images usually pull faster, though never strip essential runtime tools or libraries solely to shrink size. Base optimizations on profiling and testing.

## 15. Serverless and Runtime Initialization

Serverless platforms may spin up fresh execution environments when no warm instance is available or load exceeds existing environments. Cold starts can include runtime provisioning, package download, initialization code, and connection setup.

Contributing factors:

- Package or container image size.
- Runtime and runtime version.
- Number of dependencies loaded.
- Code executed during module initialization.
- VPC/network attachment and DNS.
- Secret retrieval and database connections.
- Concurrency bursts and environment creation limits.
- Platform provisioned concurrency or minimum instance settings.

Measure initialization duration separately from function execution duration if the platform exposes them. Measuring only total request duration obscures whether slowness comes from initialization or business logic.

Provisioned concurrency or warm instances reduce cold starts at higher cost and still require checking scale limits. Design functions so spinning up many concurrent execution environments does not duplicate side effects or exceed dependency limits.

## 16. JVM, JIT, and Runtimes with Warm-Up Phases

Some runtimes optimize progressively after starting:

- JVMs may need class loading, JIT compilation, and hot-path optimization.
- .NET may incur JIT, assembly loading, and initialization costs.
- JavaScript runtimes may need module parsing/compilation and execution-path optimization.
- Python or other runtimes can incur module import, client initialization, and model-loading costs.

A process may report Ready very early while initial requests or rare code paths remain slow. Tests should therefore exercise critical flows during warm-up rather than simply checking an open HTTP port.

Startup warm-up requests, profile-guided optimization, ahead-of-time compilation, or module caching can help depending on the runtime. Balance startup speed against steady-state performance and memory footprint.

Do not discard all initial requests from reports simply because they are slow. If real users can be the first to hit an endpoint after deployment, first-request latency is part of user experience and must be evaluated.

## 17. Impact on Dependencies and Connection Pools

Application cold starts can trigger cold-start storms against dependencies. For example, if 50 new pods start simultaneously and each opens 20 database connections, the database suddenly receives 1,000 new connections in a short span.

Monitor:

- Connections opened per second.
- TLS and database handshake durations.
- Connection pool size and connection wait times.
- DNS lookups and service discovery.
- Retry storms when dependencies are not yet ready.
- Cache misses and query rates.
- Queue consumer rebalances and backlogs.
- External service API rate limits.

Mitigations:

- Size pool limits based on maximum total replicas that can run.
- Create connections on demand rather than opening the maximum eagerly at startup.
- Use exponential backoff and jitter for retries.
- Cap warm-up concurrency.
- Use connection proxies or pooling services where appropriate.
- Tie readiness conditions only to truly essential dependencies.
- Avoid having every instance run the same heavy job at startup.

Calculate total connection budgets at the cluster level, not just per pod. A reasonable pool size for one pod can overwhelm the database when the autoscaler scales up to dozens of pods.

## 18. Defining Pass Criteria and Load Limits

Before running tests, define pass/fail criteria. For example:

- Main flow p95 latency stays below the SLO.
- Error rate stays below the allowed threshold.
- Throughput sustains the target arrival rate without continuously growing backlogs.
- CPU and memory do not remain excessively saturated.
- Database connections stay within quota.
- Cold-start duration p95 fits within the startup budget.
- First-request failure rate does not exceed thresholds.
- After scale-out or rollout, the system returns within SLO in target time.

Thresholds must reflect SLOs, business impact, and real baselines. Never pick a single generic number for every service.

Determine the capacity envelope: the load region where the system serves stably with headroom for fluctuations and partial component failures. Capacity targets should generally sit below saturation onset so there is margin to absorb spikes or the loss of a replica.

## 19. Executing a Load and Cold-Start Test Campaign

A practical workflow:

1. Define the objective: peak load, post-deploy startup, scale-out, or recovery.
2. Define scope: services, dependencies, regions, nodes, versions, and request types.
3. Build a workload model from approved data or anonymized production telemetry.
4. Define cold/warm states and timestamp milestones to measure.
5. Select adequately sized load generators placed near the target topology.
6. Check data, quotas, networking, and safety limits before running.
7. Run a low-load baseline on a warm fleet.
8. Run load tests at expected and peak load.
9. Run cold-start tests across multiple instance creations.
10. Run spike or scale-out tests to measure capacity addition speed.
11. Collect metrics, traces, logs, and autoscaler states.
12. Analyze bottlenecks, tail latencies, startup phases, and dependency saturation.
13. Adjust configurations or code, then re-run the exact same scenarios.
14. Record artifact digests, configurations, and results to compare across releases.

Keep the test environment consistent between runs. Changing images, CPU requests, node types, and data simultaneously makes it impossible to isolate what drove an improvement.

## 20. Load Generators Can Become Bottlenecks Too

If a load generator runs out of CPU, network, or connections, it fails to generate full load and test results will understate system capacity. Monitor the generator as well:

- Generator CPU and memory.
- Network bandwidth and packet rate.
- Socket and connection counts.
- Active virtual users or workers.
- Intended vs. actual arrival rate.
- Generator wait times and errors.
- Geographic location and network path to the target system.

Use distributed generators to produce heavy load. Synchronize clocks, distribute workloads, and aggregate metrics consistently. Avoid having a single centralized generator funnel traffic through a network path unrepresentative of real users.

Never target production with load tests without a plan, rate limits, execution window, and accountable owner. Load tests can disrupt users, data, quotas, and auxiliary services.

## 21. Reading Results and Finding Bottlenecks

When throughput stops climbing despite increasing load, locate the constrained component. Symptoms:

- CPU near saturation or throttled.
- Steadily rising memory, GC pauses, or OOMs.
- High disk I/O latency.
- Network throughput or connection limits reached.
- Increasing database query latency, lock waits, or connection waits.
- Queue depth growing faster than processing rate.
- Rising cache miss rate overloading the data source.
- Autoscaler failing to add instances or nodes fast enough.
- Pods stuck Pending due to resource exhaustion.
- Retries multiplying total requests sent to dependencies.

For cold starts, compare timelines across instances. If the longest slice is image pull, optimize images/registry caching; if application initialization, profile startup code; if connection setup, inspect DNS/TLS/database; if readiness, check which probe condition blocks.

Do not optimize a single metric in isolation if it shifts the bottleneck to another dependency. For example, increasing concurrency might shrink application queues while overloading the database.

## 22. Example: Testing a Rollout with Cold Starts and Scale-Out

Suppose an API runs 4 replicas, each safely handling 100 requests/sec. Normal load is 250 requests/sec and can surge to 500 requests/sec during a peak. New instances take roughly 45 seconds from creation to Ready.

A test scenario:

1. Warm 4 replicas and run a 250 requests/sec baseline.
2. Raise load to 350 requests/sec to trigger autoscaling.
3. Record when the autoscaler decides to scale out.
4. Measure time until new nodes/pods are created and Ready.
5. Track p95/p99, error rate, and queues during the 45-second wait.
6. When new replicas receive traffic, measure first-request latency and cache warm-up duration.
7. Increase to 500 requests/sec and verify steady capacity.
8. Perform a rolling deployment under the same load to observe cold starts of the new revision.
9. Reduce load and observe scale-in, draining, and recovery time.

If the system breaches SLOs during the 45-second wait, it may need higher baseline replicas, warm capacity, tuned scaling thresholds, or queues to absorb bursts. If pods reach Ready quickly yet first-request latency stays high, inspect initialization, JIT, caches, and connection pools.

These numbers are purely illustrative. Conclusions must rely on actual application benchmarks, real load, and dependency capacity.

## 23. Common Testing Mistakes

**Testing only a warm fleet:** fails to measure startup delays and first-request latency.

**Reporting only averages:** hides tail latency and very slow cold starts.

**Not defining the cold state:** each test run has differing cache, image, and dependency states, making results incomparable.

**Generating unrealistic load:** hitting a single endpoint or key distorts cache hits and contention.

**Underpowered generators:** the target looks fast because the load generator hit its own limits.

**Not measuring the autoscaler:** looking solely at app CPU misses why new capacity arrives late.

**Readiness too early:** pods take traffic before essential dependencies or initialization finish.

**Readiness too late:** pods are held out of traffic despite already being able to serve basic requests.

**Overloading via warm-up:** all replicas load caches or open connections in a brief burst.

**Not repeating runs:** a single cold start fails to reflect the real distribution.

**Uncontrolled environments:** changing multiple variables at once prevents attributing root causes.

## 24. Pre-Release Checklist

Objectives and workload:

- [ ] SLOs and pass/fail criteria exist for latency, throughput, and error rate.
- [ ] Workload model reflects request rates, concurrency, and business mix.
- [ ] Appropriate load, spike, or soak scenarios exist.
- [ ] Cold instance, cold application, and warm fleet states are clearly defined.
- [ ] Test data is representative and causes no out-of-scope impact.

Measurements:

- [ ] Measure p50, p95, p99, and error rate.
- [ ] Measure throughput, queue depth, and in-flight requests.
- [ ] Measure provisioning, startup, readiness, and first-request latency separately.
- [ ] Monitor CPU, memory, network, disk, and dependencies.
- [ ] Verify load generators are not bottlenecks.
- [ ] Repeat cold starts enough times and report distributions.

Deployment:

- [ ] Readiness and startup probes match startup behavior.
- [ ] Images/packages and initialization are tuned based on measurements.
- [ ] Cache warming is rate-limited and avoids dependency load spikes.
- [ ] Connection pools match the maximum total replicas that can run.
- [ ] Autoscaling has enough headroom during provisioning delays.
- [ ] Rollouts are tested under representative load with cold-start tracking.

Post-test:

- [ ] Bottlenecks and cold-start causes are identified.
- [ ] Results are bound to specific artifact digests and configurations.
- [ ] SLOs pass both while warm and during defined startup phases.
- [ ] Capacity, min replicas, or warm pool decisions are data-driven.
- [ ] Remaining limits and risks are documented before release.

## Conclusion

Load testing reveals how the system handles load; cold-start testing reveals how users and dependencies are impacted when instances, processes, runtimes, or caches are freshly initialized. Define cold/warm states, simulate realistic workloads, measure percentile latencies, throughput, errors, saturation, and individual startup phases. Testing during scale-out and rolling deployments exposes capacity gaps, retry storms, cache misses, and connection bursts.

A service is release-ready only when it handles load on a warm fleet and keeps startup and capacity-expansion behavior within the SLO budget. Results should be repeatable, tied to specific artifacts and configurations, and used to tune resource requests, readiness, autoscaling, cache warming, and rollout strategies.
