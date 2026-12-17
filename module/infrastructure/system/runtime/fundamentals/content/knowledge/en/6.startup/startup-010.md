# Distinguishing Cold Start, Warm Start, and Warm-Up Time

A newly launched service may take several seconds to serve its first request, while subsequent requests respond much faster. Another application may restart very quickly because it reuses saved data, yet still need time for caches, connections, and internal structures to reach a steady state. Those phenomena are commonly described using three concepts: **cold start**, **warm start**, and **warm-up time**.

This lesson belongs to the **Startup** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages** module. Within this scope, *runtime* refers to the mechanisms supporting **programs and software in general during execution**, not tied to any single language. Therefore, this lesson examines startup across multiple layers: machine/operating system, VM/container, application process, and service. The terms *cold start* and *warm start* may be used slightly differently across domains; what matters is identifying **which state is retained and which initialization work must be re-executed**.

After this lesson, you will be able to:

- Distinguish cold start, warm start, and the warm-up phase after a process has started.
- Identify whether startup is being discussed at the machine, operating system, VM/container, application, or single-request layer.
- Analyze sources of slowness such as library loading, structure initialization, service connections, cold caches, and runtime compilation/optimization.
- Design measurements for startup duration, readiness time, and time to reach steady performance.
- Choose suitable warm-up strategies while preserving data safety and service quality.

## 1. Three Concepts and Boundaries to Distinguish

### 1.1. Cold Start

A **cold start** is a startup where the environment must perform most of the required initialization work because previously prepared state does not exist or cannot be reused under the contract in question. Examples:

- A newly powered-on machine must initialize hardware, firmware, and then load the operating system.
- A newly created application process must load code, libraries, and initialize runtime structures.
- A newly created VM/container instance needs environment setup and running the application process.
- A short-lived execution function is initialized on an environment without an already-ready serving instance.

"Cold" **does not mean everything is completely empty**. Data may remain on disk, container images may already be pulled, the OS may retain page caches, or an external service may still be running. This term describes the degree of reinitialization required **relative to reusable state**, not a claim that the entire machine starts from zero.

### 1.2. Warm Start

A **warm start** is a startup that can leverage part of previously prepared state, data, or resources. Depending on the system, what is retained may be:

- Caches on disk or in the operating system.
- Images, filesystem layers, or libraries already present on the host.
- Configuration data, indices, or durably stored checkpoints.
- A live execution environment or process able to continue processing new requests.
- Part of VM state preserved or restored per infrastructure features.

Warm start typically reduces the amount of work needed before readiness. However, **warm is not synonymous with needing zero initialization**. A new process must still create its own memory and structures; connections may have expired; old caches may need validation or refreshing.

### 1.3. Warm-Up Time

**Warm-up time** is the duration after an environment or process starts operating during which it performs work to reach target serving status or target performance. Examples:

- Loading frequently used data into caches.
- Creating connections to databases or dependent services.
- Initializing connection pools, thread pools, or internal structures.
- Compiling or optimizing hot code paths at runtime, if the runtime has that mechanism.
- Loading plugins, models, or large assets on demand.
- Running checks and priming requests to catch errors before receiving real traffic.

Warm-up is not necessarily a separate phase with a single switch. It can occur **before publishing readiness**, occur **in parallel with serving load**, or be triggered gradually by initial requests.

### 1.4. Quick Comparison

| Concept | Core question | Typical state | Expected outcome |
|---|---|---|---|
| **Cold start** | What must be created fresh because old state is unusable? | Little reusable state at the layer in question | Initialize environment and reach starting condition |
| **Warm start** | What already-prepared state can be leveraged? | Usable caches, images, checkpoints, instances, or resources exist | Reduce initialization work compared to cold case |
| **Warm-up time** | After starting, how long to reach target service level? | Environment is running yet some structures/caches/tasks are not steady | Reach ready state or target performance |

**Cold start/warm start describe starting conditions; warm-up time describes a duration and activity after starting.** A cold start may require a long warm-up. A warm start can still require a short or substantial warm-up.

## 2. Do Not Confuse Machine Startup with Application Startup

The terms *cold boot* and *warm boot* are sometimes used in computing contexts. In this lesson, separate layers to avoid misapplying meanings.

| Layer | What cold start can mean | What warm start can mean |
|---|---|---|
| **Physical machine** | Starting from power-off; firmware and system are reinitialized | Restarting via reset/reboot without cutting power completely; details depend on hardware and OS |
| **Operating system** | Booting kernel and services from scratch per boot procedure | Rebooting or resuming per supported mechanism; not all prior session state is kept |
| **VM** | Creating/booting a new VM or starting from unpreserved state | Resuming a suspended VM or restoring saved state per infrastructure feature |
| **Container** | Creating a new instance, setting up isolation boundaries, and running process | Restarting with existing image/data layers/caches, or continuing a live instance if supported |
| **Application/process** | Spawning a new process, initializing structures and dependencies | Reusing a live instance, durable state, or suitable cached data |
| **Single request** | First request triggering resource loading/initialization | Subsequent requests leveraging initialized structures or existing caches |

Example: a server remains powered on while a service is stopped and restarted. This may be a **cold start at the application process layer**, while the physical machine and OS keep running and even the OS page cache stays warm. Do not call the entire system a cold boot just because the application restarted.

Similarly, rebooting the OS does not guarantee an application gets a warm start. If the old process ended and needed data lived only in its RAM, that state is not automatically preserved across a reboot.

## 3. What Typically Happens During a Cold Start

Not every system includes all steps below. The list helps identify work sources contributing to startup time.

### 3.1. Machine and Environment Layer Initialization

When a machine or VM starts from an unrunning state, infrastructure may have to:

1. Initialize hardware or virtual devices.
2. Select and load firmware/bootloader or corresponding startup components.
3. Load the OS kernel and set up basic management structures.
4. Start background services, networking, filesystems, and required components.
5. Bring the environment to a state able to run workloads.

If an application runs on an already-on physical machine or active OS, machine/OS boot steps are excluded from that application's cold-start time.

### 3.2. Process Creation and Program Loading

For a native application, the OS may have to:

- Create the process and address space.
- Load/map the executable file and required code and data regions.
- Locate and load dependent shared libraries.
- Set up the stack, initial arguments, environment, and startup info.
- Transfer control to startup/runtime code and then to application logic.

Mapping a file does not necessarily read every byte into RAM immediately. Some pages are brought into memory only when the program actually accesses them.

### 3.3. Runtime and Application Initialization

After the process is created, runtime/application components may:

- Create allocators, type tables, metadata, task schedulers, or event loops.
- Read configuration and verify environment variables, permissions, certificates, paths.
- Load modules or plugins.
- Initialize data structures, caches, indices, buffers, and routers.
- Set up logging, tracing, metrics, and error-handling mechanisms.
- Register services, open network ports, or connect to dependent services.

Some components are **lazily initialized** when the corresponding feature is first called. Therefore, a process may report ready while a rarely used feature still incurs initialization overhead on its first request.

### 3.4. Ready Does Not Mean Fully Warmed Up

A service may already have:

- Finished loading mandatory configuration.
- Opened its port and answered health checks.
- Connected to the database.

Yet frequently used data caches may still be empty, connection pools may not have reached target size, and critical code paths may not yet be optimized. The service is **ready to serve** under one definition, while performance has not yet reached steady state.

## 4. What Can Be Reused in a Warm Start

Warm start depends on **which state still exists**, **who owns that state**, and **whether it remains valid**.

| State/resource | Reusable? | Conditions or limits |
|---|---|---|
| Container image and filesystem layers on host | Often yes | Must still reside on host and be compatible; still need to create instance/process config |
| File pages already in OS cache | Possibly | May be evicted, modified, or absent on another host |
| Cache data stored on disk | Possibly | Must verify version, permissions, integrity, and expiration |
| Heap of a live process | Yes | Only if still the same process and state is uncorrupted |
| Heap of a terminated process | Not automatically kept | Needs dedicated checkpoint/restore mechanism to recreate state |
| Network/database connections | May remain or need recreating | Peer, timeouts, firewalls, and pool policies may have changed |
| Suspended VM | Can resume | Depends on hypervisor, storage, devices, and external consistency |
| Application checkpoint | Can be used to restore | Must be compatible in version, data, and state contract |
| External service cache | Possibly remains | App does not own directly; must verify validity and freshness |

The crucial point is that **a surviving cache does not guarantee a correct cache**. For example, a cache holding stale config lets startup go faster yet makes the application behave wrongly. Warm start needs mechanisms to **validate and refresh** reused state.

### 4.1. Same Machine, Different Runs

Suppose a service runs on a Linux machine:

- On the first run, the OS reads many libraries from storage; several file pages are not yet cached.
- The service stops while the machine and OS keep running.
- On the second run, the service spawns a new process. Although the old heap is gone, file pages may remain in the OS cache, reducing part of the read cost.

The second run can be considered **warmer at the OS cache layer**, yet still a **cold start at the process layer** because a new process must be created and reinitialized. This description is more accurate than slapping on a blanket "warm start" label.

## 5. What Does Warm-Up Time Consist Of?

Warm-up typically involves multiple activities occurring sequentially or in parallel:

| Activity | Purpose | Completion indicator |
|---|---|---|
| **Data/cache loading** | Prepare data likely needed soon | Cache hit ratio or available data reaches target level |
| **Pool creation** | Prepare reusable connections, threads, or resources | Pool reaches configured count/readiness state |
| **Module/plugin loading** | Avoid loading and verification cost on first call | Needed modules loaded and validated |
| **Runtime compilation/optimization** | Speed up frequently executed paths in runtimes supporting it | Critical paths reach optimized state per runtime policy |
| **Large model/asset init** | Prepare data or models needed for processing | Assets loaded and verified |
| **Dependency checks** | Confirm service can communicate with related systems | Mandatory checks succeed |
| **Warm-up requests** | Exercise common code paths or caches | Response time and errors meet defined criteria |

### 5.1. Cache Warm-Up

A cold cache can cause latency because the first request must read data from a slower source, recompute it, or fetch it over the network. Once cached, subsequent requests respond faster.

Example:

```text
First request:
    query cache → miss
    read from primary source → process → store in cache → return result

Subsequent request:
    query cache → valid hit → return result
```

Caches should not be warmed by arbitrarily loading everything. Oversized data can consume RAM, evict other useful data, cause I/O contention, or delay readiness. Prioritize data by access frequency, recomputation cost, size, and validity.

### 5.2. Connection and Pool Warm-Up

A service may connect to databases, auth services, storage, or external APIs. The first connection may need name resolution, network establishment, protocol negotiation, authentication, and session setup.

Connection pools allow connection reuse, yet initializing the entire pool immediately can create a large load burst on dependent systems. Consider:

- Creating the minimum connections needed for readiness.
- Scaling up gradually with load while capping the total count.
- Validating stale connections before returning them to the pool.
- Setting timeouts and bounded retry policies.
- Closing or shrinking the pool when the instance stops.

### 5.3. Runtime Compilation and Optimization

Some execution environments interpret code first, then compile frequently executed code paths into more efficient forms, or perform optimizations after collecting runtime profiles. Those activities can make initial requests slower and later requests faster.

Not every runtime has **JIT** (*Just-in-Time compilation*) or dynamic optimization. An ahead-of-time compiled native program may have no JIT phase, yet still need to warm caches, load data, establish connections, or initialize libraries.

### 5.4. Demand-Driven Warm-Up

Every feature does not have to be warmed before serving. If an application has hundreds of features yet only a few critical paths see heavy traffic, prioritize:

1. Mandatory processing paths to serve primary requests.
2. Data/caches with high usage probability and high load cost.
3. Resources needed to sustain minimum load capacity.
4. Rarely used features initialized only when actually requested.

This strategy balances time-to-readiness against first-request latency.

## 6. Startup and Serving Readiness States

A process may already exist yet should not receive real load yet. Hence many systems use dedicated states to describe the startup lifecycle.

| State | Meaning |
|---|---|
| **CREATED** | Environment/process has been created |
| **INITIALIZING** | Loading configuration, runtime, libraries, and mandatory structures |
| **WARMING_UP** | Preparing caches, pools, data, or processing paths |
| **READY** | Meets conditions to accept committed load types |
| **DEGRADED** | Can partially serve yet some dependencies/features miss targets |
| **STOPPING** | Stopping new load intake and cleaning up |
| **STOPPED/FAILED** | Stopped or unable to complete startup |

This is a reference application model, not a standard state set across every OS or runtime.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> INITIALIZING
    INITIALIZING --> WARMING_UP
    INITIALIZING --> FAILED
    WARMING_UP --> READY
    WARMING_UP --> DEGRADED
    WARMING_UP --> FAILED
    READY --> DEGRADED: Dependency degraded
    DEGRADED --> READY: Recovered
    READY --> STOPPING
    DEGRADED --> STOPPING
    STOPPING --> STOPPED
    FAILED --> STOPPED
```

### 6.1. Readiness Differs from Liveness

The two check types usually have distinct purposes:

- **Liveness:** is the component still alive/meeting conditions to keep running? If it fails, the platform may need to restart it per policy.
- **Readiness:** is the component ready to receive assigned request types? If not, the orchestrator can temporarily withhold new load from it.

An application in WARMING_UP may have **passing liveness yet failing readiness**. This is normal if warm-up duration is expected and bounded. Confusing readiness with liveness or vice versa can send load too early or continuously restart an application legitimately warming up.

### 6.2. "Ready" Must Be Defined by Service Contract

Readiness does not necessarily mean all caches are full, all plugins are loaded, or all pools are at max size. It must answer: **which request types can the service handle at the committed quality level?**

For instance, a reporting service may be ready to accept basic report requests even if a rarely used export format loads only on demand. If a mandatory dependency like the primary data store is unready, the service likely should not publish READY yet.

Avoid checking readiness via operations with side effects such as creating real orders, sending real emails, or writing irreversible business data. Health checks and warm-up should be safe, repeatable, and clearly scoped.

## 7. Measuring Startup Time and Warm-Up Time

A single number like "startup = 4 seconds" is insufficient without knowing where the clock starts and stops. Separate milestones:

| Milestone | Meaning |
|---|---|
| **T0 – environment creation requested** | Platform begins provisioning VM/container/process or receives launch command |
| **T1 – process created** | Process/instance exists |
| **T2 – runtime and mandatory config done** | Code has passed essential initialization |
| **T3 – readiness passes** | Can accept defined load types |
| **T4 – target performance state reached** | Latency, throughput, errors, and resources steady per criteria |

```mermaid
flowchart LR
    T0["T0: create environment"] --> T1["T1: process exists"]
    T1 --> T2["T2: mandatory init done"]
    T2 --> T3["T3: READY"]
    T3 --> T4["T4: target performance"]
    T0 -. "Startup latency" .-> T3
    T3 -. "Post-readiness warm-up time" .-> T4
```

Depending on the system, warm-up time may start at T1 or T2 rather than T3. Therefore, always state **milestone definitions** when reporting measurements.

### 7.1. Metrics to Track

- **Environment provisioning time:** time to create machine/VM/container and prepare infrastructure.
- **Process startup time:** from process launch request to process creation or execution start per definition.
- **Initialization time:** time to finish mandatory initialization steps.
- **Time to readiness:** from chosen start milestone until readiness passes.
- **Warm-up duration:** from chosen warm-up milestone until performance criteria are met.
- **Time to first successful request:** time until the first request completes successfully.
- **First-request latency:** latency of the first request; compare against later requests.
- **Steady-state latency/throughput:** latency and throughput once the system stabilizes.

Do not measure averages alone. Observe percentiles such as **p50, p95, p99** because certain cold starts can stretch significantly longer than most runs.

### 7.2. Defining "Steady Performance"

There is no universal threshold for every service. A set of criteria might include:

- p95/p99 latency within target.
- Throughput reaching required level.
- Error and timeout rates below threshold.
- Cache hit ratio matching the workload.
- Resource pools having sufficient capacity without creating excess pressure.
- CPU/RAM/I/O no longer fluctuating abnormally due to startup activity.

Use a **continuous observation window** instead of concluding from a single sample. If load shifts significantly, "steady" state must be evaluated under representative load conditions.

## 8. Example Timing Calculations and Reading Metrics

Suppose a service records these milestone timings:

| Phase | Duration |
|---|---:|
| Instance creation and process launch | 1.2 s |
| Load config, libraries, and mandatory init | 0.8 s |
| Check dependencies and reach readiness | 0.5 s |
| Warm caches and pools after readiness | 2.5 s |

Under the definitions in the example:

- **Time to readiness** = 1.2 + 0.8 + 0.5 = **2.5 seconds**.
- **Post-readiness warm-up** = **2.5 seconds**.
- **Time to target performance** = 2.5 + 2.5 = **5.0 seconds** from T0.

These are hypothetical numbers illustrating milestone addition. If caches/pools warm in parallel with readiness checks, actual wall time does not necessarily equal the sum of individual durations; measure by actual timestamps.

### 8.1. Comparing Cold Run and Warm Run

Suppose the same workload shows these numbers:

| Metric | Cold start | Warm start |
|---|---:|---:|
| Time to readiness | 3.8 s | 1.4 s |
| First-request latency | 620 ms | 180 ms |
| Warm-up to target performance | 4.0 s | 1.2 s |
| Steady-state p95 latency | 90 ms | 92 ms |

Warm start improves time to readiness and first-request latency, while steady-state p95 is nearly identical. This shows the benefit lies primarily **before and during the early phase**, not necessarily in long-term processing capacity.

This is only an example. In another workload, warm start might show no improvement if external dependencies must still reconnect or old caches were evicted.

## 9. Strategies to Reduce Cold-Start and Warm-Up Time

The goal is not simply minimizing the startup metric. You must balance **time to readiness**, **first-request latency**, **resource consumption**, **reliability**, and **cost of keeping warm state**.

### 9.1. Pre-Preparing the Environment

- Pre-pull images, libraries, or required packages onto appropriate hosts.
- Use lean images, removing unnecessary files and components from the runtime environment.
- Pre-create a number of instances or maintain minimum capacity if low startup latency is required.
- Prepare configuration, certificates, and required data via secure management channels.

Pre-preparation can shift cost from request-arrival time to deployment time, though resource versions and validity must still be checked.

### 9.2. Optimizing Initialization Order

- Eagerly initialize dependencies **mandatory** for serving.
- Defer rarely used features until demand arrives.
- Run independent steps safely in parallel.
- Avoid unnecessary data scans or opening mass connections indiscriminately.
- Use sensible timeouts so one slow dependency does not hang the entire startup indefinitely.

Running in parallel shortens duration yet spikes demand on CPU, I/O, or dependent services. Limit concurrency and handle per-step errors.

### 9.3. Controlled Warm-Up

A warm-up plan can:

1. Identify the most critical processing paths.
2. Send safe priming requests using representative data.
3. Measure caches, pools, latency, and error rates.
4. Confirm readiness or performance state against criteria.
5. Stop warm-up once targets are met or time/resource budgets expire.

Warm-up must avoid business side effects. For example, do not send a real "create order" request just to warm processing code. Use test data, simulation modes, or explicitly designed priming endpoints.

### 9.4. Keeping Instances Alive

Some systems keep processes/instances alive so subsequent requests reuse in-memory state. This reduces cold starts yet carries costs:

- Consumes RAM and CPU even during low load.
- Caches and data can become stale.
- Instances can be reclaimed or replaced unexpectedly.
- Must ensure no reliance on in-RAM state as the sole durable data source.
- Across multiple instances, one instance's warm state is not automatically shared with others.

Do not treat keeping instances warm as an absolute guarantee. The system must still handle new instances spinning up at any moment.

## 10. Warming Up in Horizontally Scaled and Serverless Systems

### 10.1. Multiple Instances Created by Load

A service may scale out instances as load grows. New instances usually need initialization and warm-up while older instances have already been serving. If the load balancer sends requests immediately upon creation, users may encounter high latency or transient errors.

A rollout workflow might be:

1. Provision new instance.
2. Wait for process startup and readiness.
3. Run warm-up or pass a controlled fraction of traffic.
4. Admit the instance to the full serving pool only when conditions are met.
5. Monitor errors/latency after accepting real traffic.

During rolling deployments, coordinate readiness with draining old instances so you neither lack capacity nor route traffic to unready instances.

### 10.2. Serverless Functions or Services

On some serverless platforms, a **cold start** can include provisioning a fresh execution environment, initializing the runtime, loading code/dependencies, and running application initialization before handling a request. Subsequent invocations may reuse a live environment, commonly called a **warm invocation**.

However:

- The platform may reuse or reclaim environments under its own policies.
- Do not rely on in-memory variables as durable state.
- A warm invocation can still be slow if caches expired, connections need recreating, or code performs lazy initialization.
- With multiple concurrent instances, each instance maintains its own warm state.

Exact cold/warm invocation names and behaviors depend on the platform. Rely on documentation and measurements from the actual environment rather than inferring universal rules from terminology alone.

## 11. Risks When Warming Up or Reusing State

### 11.1. Stale Data

Caches can speed up startup yet contain outdated configuration or data. Include versioning, TTLs, invalidation mechanisms, or validation steps before use. If validity cannot be determined, reloading from the primary source may be safer.

### 11.2. Burst Load on Dependent Systems

If 100 instances start simultaneously and each immediately opens 50 connections, the dependent system receives 5,000 connection requests in a brief window. The numbers are illustrative, yet the issue is real: **simultaneous warm-up** can generate spikes exceeding normal serving traffic.

Use concurrency limits, jitter, backoff, progressive pool creation, and warm-up budgets.

### 11.3. False Readiness

If health checks only verify the process is alive, an instance may accept traffic before mandatory caches, connections, or modules are ready. Conversely, if readiness requires every cache to be full, instances may take too long before accepting traffic despite already being able to serve core functions.

Define readiness criteria against the **service commitment** and separate overall readiness from optional feature readiness where possible.

### 11.4. Unsafe State Reuse

A connection may have been closed server-side; an auth token may have expired; a temporary file may have been deleted; cached data may belong to an old version. Verify appropriate conditions on every reuse.

In particular, never store secrets in caches or snapshots without proper protection, lifecycle, and revocation policies.

### 11.5. Warm-Up Contending for Resources with Real Load

Overly heavy warm-up can consume CPU, RAM, I/O, and connections, slowing down real requests. Cap priority, concurrent tasks, and loaded data volume. The goal is **preparing serving capacity**, not overloading the system before serving begins.

## 12. Real-World Scenario Analysis

### Scenario A: First Call Slow, Subsequent Calls Fast

A service handles its first request in 900 ms and subsequent requests in about 100 ms.

Hypotheses to test:

- A cold start occurred and the first call had to load the runtime/libraries.
- A cold data cache forced the first request to read from a slow source.
- Connections or pools were created lazily.
- The runtime performed dynamic compilation/optimization on first execution of the code path.

Do not jump to a conclusion from just two samples. Record phase timestamps, library load logs, cache/pool metrics, and latency percentiles.

### Scenario B: Process Reports READY Yet p95 Remains High

Readiness passes after 1 second, yet p95 stays high for the first 20 seconds before dropping.

This may indicate **readiness and target performance state are defined differently**. Inspect caches, pools, lazy initialization, and warm-up load; consider minimum-capacity readiness and gradual traffic ramping.

### Scenario C: Service Restarts Yet the Second Run Remains Slow

A new process is spawned yet startup time does not drop. Possible reasons:

- OS cache was evicted or the host changed.
- Dependent services still require re-authentication/reconnection.
- The application must rebuild its own heap, structures, and pools.
- Every run must execute the same initialization computation.
- Different load or configuration makes comparison unfair.

Warm start is not an automatic consequence of running a second time. Identify **which specific state is actually preserved**.

### Scenario D: New Instance Created Under High Load

Existing instances are serving smoothly; a newly created instance has empty caches and undersized pools. If the load balancer distributes evenly right away, some requests will be slow.

Solutions can include readiness, controlled warm-up, load-balancer slow start, or maintaining spare capacity. Avoid spinning up all instances simultaneously if dependent systems cannot absorb the burst.

### Scenario E: Warm Cache Yields Wrong Results After Deployment

The new application reuses a cache created by an older version. Data structures or field semantics changed, making the old cache incompatible.

Solution: attach version/schema tags to caches, validate on startup, provide migration or invalidation strategies, and have a fallback plan when data cannot be read cleanly.

## 13. Startup Design and Testing Process

A practical workflow can follow these steps:

1. **Choose the measurement layer:** machine, VM, container, process, application, or request. State layers out of scope.
2. **Define cold/warm:** specify which state is kept, which caches remain, whether instances are reused, and environment conditions.
3. **Define time milestones:** when does timing start, what defines readiness, what defines target performance.
4. **Decompose initialization steps:** code loading, libraries, config, caches, pools, plugins, and dependencies.
5. **Measure repeatedly:** test true cold runs, defined warm runs, and cases losing certain caches/resources.
6. **Run representative load:** measure first-request latency, p95/p99, throughput, errors, CPU/RAM, and load on dependent services.
7. **Test failure cases:** stale caches, connection failures, timeouts, missing libraries, incomplete init, evicted instances.
8. **Select strategies:** optimize init, bounded warm-up, reserve capacity, durable caches, or accept a warm-up window per SLA.
9. **Monitor post-deployment:** alert when startup or warm-up exceeds budgets and when readiness misreports.

### 13.1. Suggested Test Matrix

| Case | Conditions to simulate | What to learn |
|---|---|---|
| Full cold start | New instance, relevant caches absent | Initialization time under cold conditions |
| Warm start on same host | Host image/file pages/caches may remain | Which parts are actually reused |
| Process restart | Old process ended, OS still running | Process state lost while OS caches may remain |
| New instance on different host | Do not assume local caches exist | Degree of reliance on host-local caches |
| Expired cache | Cache data exists yet is no longer valid | Validation and refresh capability |
| Slow/unready dependency | Database or external service responds slowly | Timeouts, retries, and readiness |
| Concurrent load post-deploy | Multiple instances warming simultaneously | Risk of load spikes |
| Rarely used feature first call | Lazily initialized module or data | Latency incurred after readiness |

Do not test only warm runs on a developer machine and extrapolate cold performance in deployment. Infrastructure, caches, permissions, networking, and load levels may all differ.

## 14. Choosing a Strategy by Operational Requirements

| Priority | Design directions to consider | Trade-offs |
|---|---|---|
| Fast first-request response | Pre-warm critical paths, keep minimum instances, pre-build needed pools | Increases idle resource usage and cost |
| Fast startup, low resource usage | Lazy initialization, on-demand caches, lean images | First request of each feature may be slow |
| Reliable failure recovery | Versioned checkpoint/restore with consistency checks | Increases storage and recovery complexity |
| Tolerate instance reclamation | Do not rely on instance RAM as sole state source | Must externalize state and recreate resources |
| Avoid overloading dependencies | Staggered warm-up, concurrency limits, backoff retries | May lengthen time to reach capacity |
| Safe multi-version rollout | Readiness, slow rollout, warm-up monitoring, and rollback capability | More complex release pipeline |

There is no single optimal warm-up time for every system. An interactive service requiring snappy response may prioritize time to first request; a long-running batch job may accept slower startup to achieve steady throughput. Decisions must rest on **SLA, workload, cost, and user behavior**.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Cold start means the machine has no caches at all." | Only means reusable state at the layer in question is absent or unusable; other layers may still have caches. |
| "Warm start means zero initialization is needed." | Unpreserved structures must still be recreated and reused state must be validated. |
| "Warm-up time is the same as startup time." | Startup may end at readiness; warm-up may continue until reaching target performance. |
| "When a process restarts, the old heap remains." | A terminated process's heap does not persist automatically; a dedicated restore mechanism is needed. |
| "The second call is always faster than the first." | Caches may be evicted/expired, hosts may differ, dependencies may be slow, or execution paths may differ. |
| "Passing readiness proves performance is steady." | Readiness proves only defined conditions; target performance needs separate criteria and measurement. |
| "JIT causes every cold start." | Loading libraries, config, caches, connections, VM/containers, and other steps can also dominate. |
| "Keeping instances warm guarantees no cold starts." | Instances can be reclaimed, replaced, or scaled out with new instances. |
| "The more warm-up, the better." | Excessive warm-up consumes resources and can overload dependent services. |
| "Old caches always make startup faster and correct." | Caches require version, TTL, schema, permission, and consistency validation before use. |

## 16. Takeaways and Application

When evaluating startup duration, ask three questions:

- **Cold or warm at which layer?** Machine, OS, VM/container, process, application runtime, or single request?
- **Which state is reused?** Images, file pages, caches, checkpoints, connections, live instances, or nothing beyond configuration?
- **When is it considered complete?** Process exists, application READY, first request succeeded, or performance reached target?

**Cold start** typically must perform more initialization work due to lacking reusable state. **Warm start** can leverage partial pre-prepared state yet must still validate and initialize missing parts. **Warm-up time** is the duration needed for caches, pools, data, and execution paths to reach target state after starting.

In **RUNTIME_FUNDAMENTALS**, startup must be viewed as a sequence of activities across programs and execution environments in general. Identifying the right layer, measuring the right milestones, and understanding retained state explain why two launches of the same software take different durations, while helping design services that become ready quickly yet remain stable and reliable.
