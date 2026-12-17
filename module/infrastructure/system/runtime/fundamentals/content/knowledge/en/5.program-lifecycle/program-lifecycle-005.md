# Warm-Up Phase and Transitioning to Steady-State Operation

A newly launched program can process work differently from the exact same program after running for a while. Calling a feature for the first time may require loading libraries, opening connections, reading data, decoding resources, or populating caches. Subsequent calls can be faster because part of the work is already done and resources can be reused. Some runtimes also observe running behavior to optimize executed code.

The period during which a system accumulates state and performs such preparations is commonly called the **warm-up phase**. When startup costs no longer clearly dominate, components have reached routine operating levels, and metrics fluctuate within a predictable band under defined observation conditions, the system can be said to have entered **steady state**.

This lesson belongs to **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. Here, runtime refers to the runtime of **programs and software in general**, not tied to a specific language. Warm-up can appear in native apps, bytecode-executing virtual machines, browsers, network services, CLI tools, desktop apps, games, and many other environments. A program without a JIT may still require warm-up; a program with a JIT does not necessarily exhibit a visible warm-up phase.

## 1. Placing Warm-Up in the Program Lifecycle

A generalized model for a program with a sufficiently long lifetime:

~~~mermaid
flowchart LR
    A["Not running<br/>artifact and configuration"] --> B["Initialization<br/>create process, load code, runtime"]
    B --> C["Ready to accept work<br/>readiness per system conditions"]
    C --> D["Warm-up<br/>lazy loading, caches, connections, optimization"]
    D --> E["Relatively steady operation<br/>under defined load and environment"]
    E --> F["Load/config/resource changes"]
    F --> D
    E --> G["Stop / replace<br/>drain and release"]
    D --> G
~~~

This is a **mental model**, not a mandatory state sequence for every system. Some programs perform warm-up before accepting requests; some warm up while serving; very short programs terminate before reaching steady state; some systems experience continuously shifting loads and never form a sufficiently long steady segment.

Four milestones must be separated:

| Milestone | Meaning | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **Process started** | A process or execution environment has appeared. | That the application finished initializing or can serve. |
| **Initialized** | Mandatory initialization components completed per design. | That all caches, connections, and optimized code are already "warm." |
| **Ready** | Readiness checks show the instance can accept work per the service contract. | That latency reached optimal steady levels or all paths have been exercised. |
| **Warm / steady under a workload** | Initial effects have subsided and measurements under a defined workload show no significant transient drift. | That the system will remain steady under all loads, have no errors, or always hit performance targets. |

**Readiness is a functional or operational condition; steady state is an observational judgment over time.** They can occur close together, yet they are not synonymous. An instance can be ready while initial requests remain slow; an instance can produce steady metrics that are steadily *too slow* or have a high error rate.

## 2. What Is the Warm-Up Process?

The warm-up phase comprises activities **occurring for the first time, recurring after state loss, or changing with execution history**, making initial behavior differ from later behavior.

Common sources of warm-up:

1. **On-demand loading and linking (lazy loading):** libraries, classes, modules, plugins, UI assets, or codecs loaded only when first needed.
2. **One-time initialization:** building lookup tables, parsing configuration, creating decoders, initializing memory pools, or creating shared objects.
3. **Caches:** data, memory pages, computed results, metadata, or file contents placed into caches; later calls avoid repeated work.
4. **Reusable connections and resources:** DNS resolution, connection establishment, TLS handshakes, session creation, building connection pools.
5. **Dynamic execution optimization if supported by runtime:** frequency counting, path profiling, JIT code generation, or promoting to higher optimization tiers.
6. **Operating system and hardware:** paging memory into RAM, filling CPU caches, adapting branch predictors, or changing power/frequency states.
7. **External environment:** dependent services also have their own caches, resource limits, autoscaling, and initialization processes.

Not every change over time is warm-up. Resource leaks, queue buildup, network incidents, thermal throttling, memory exhaustion, or performance degradation can occur after startup; those are phenomena requiring separate diagnosis.

### 2.1. A Request May Traverse Multiple Warm-Up Layers

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant R as Runtime / libraries
    participant O as OS / infrastructure
    participant D as Data service
    C->>A: First request
    A->>R: Use feature for first time
    R->>R: Load module / populate cache if needed
    R->>O: Establish connection if needed
    O->>D: Connect and request data
    D-->>A: Result
    A-->>C: First response
    C->>A: Similar subsequent request
    A->>R: Reuse initialized components
    R->>O: Reuse connection while valid
    O->>D: Request data
    D-->>A: Result
    A-->>C: Subsequent response
~~~

This diagram illustrates a possible scenario; it **does not guarantee the second request is faster**. Data may have left the cache, connections may have expired, the dependency may be slow, or the new request may hit an un-warmed feature path.

## 3. Three Types of "Warm" to Distinguish

### 3.1. Warmed Runtime/Engine

A runtime can load code on demand, build metadata, prepare allocators, or use JIT to optimize hot code paths. As the same workload continues, these initial overheads can decrease.

For example, a VM with an interpreter and JIT might do:

~~~mermaid
flowchart TD
    A["Function called for first time"] --> B["Run via interpreter / tier-0 code"]
    B --> C{"Enough info to optimize?"}
    C -- "Not yet" --> B
    C -- "Yes" --> D["JIT-compile optimized version"]
    D --> E["Run generated machine code"]
    E --> F{"Optimization assumptions still hold?"}
    F -- "Yes" --> E
    F -- "No" --> G["Fallback / deopt if engine supports"]
    G --> B
~~~

The diagram describes **one possible engine design**, not a rule for all runtimes. Some runtimes only interpret; some use AOT; some JIT immediately without counting; some have multiple optimization tiers. Engine-driven warm-up must be verified with actual logs/profiles, not inferred from programming language names.

### 3.2. Warmed Data and Resources

An application may need to read frequently used data, open files, load assets, open connections, or prepare internal structures. These do not depend on whether the program is compiled or interpreted.

For example, an application compiled to machine code ahead of time can still be slow on its first report generation because it must read report templates, initialize the PDF generator, and connect to the data store. The machine code did not change, yet **resource state** changed.

### 3.3. Warmed Distributed System

In a multi-instance service, warm-up levels can differ across components:

- Instance A has handled many requests and has a warm cache; instance B was newly autoscaled and lacks a cache.
- Connections from service to database are ready, but the database just restarted and is rebuilding its buffer pool.
- Edge caches are warm for one dataset while in-app caches remain empty.
- One request traverses multiple services, and only one downstream service is warming up.

Therefore, saying "the system is warm" must specify **which instance, which code path, which dataset, and which timeframe**.

## 4. How Does Warm-Up Differ from Initialization and Readiness?

**Initialization** is the foundational preparation an application needs to begin operating: reading mandatory config, registering handlers, preparing state, or establishing minimum connections.

**Readiness** usually answers: "Is this instance allowed to receive real work right now?" Criteria may include valid configuration, essential resources present, and capability to perform a minimal action.

**Warm-up** asks: "To what extent have initial-phase effects subsided on the path of interest?" It can be optional, happen implicitly while serving, and does not always have a sharp end marker.

| Situation | Initialized? | Ready? | Warm? |
| --- | --- | --- | --- |
| Process exists but is reading mandatory config. | Incomplete. | Usually no. | Not yet evaluated. |
| Initialized and can answer basic requests; business cache empty. | Yes. | Possibly yes. | Some paths not yet warm. |
| Instance has warm cache but lost connection to essential resource. | Possibly yes. | Possibly no. | Cache is warm yet ineligible to serve. |
| Instance ran representative workload; latency and resources stabilized. | Yes. | Possibly yes if dependencies healthy. | Evidence of steady state under measured conditions. |

Do not mechanically tie readiness to "everything warmed up." Doing so can delay bringing new instances into service, reduce scalability, or leave the system under-provisioned during load spikes. Conversely, for a path with strict initial-latency targets, a **bounded mandatory warm-up** may be an appropriate readiness condition.

## 5. "Steady State" Is a Measured Assessment, Not a Countdown Timer

**Steady state** in operations is typically the period where metrics of interest no longer exhibit startup-driven drift under **relatively steady workload and environment**. Natural variance still exists due to CPU scheduling, I/O, networking, memory reclamation, cache eviction, and background tasks.

No fixed number of seconds applies to every program. A small tool may finish in milliseconds without warm-up; a service may have a multi-minute warm-up phase; a data-analytics app might never revisit the same code path to "warm up."

To declare "steady," clearly state the conditions:

1. **Relatively constant workload:** request rate, concurrency, data size/type, and operation mix are controlled.
2. **Measurable metrics:** throughput, latency distribution, error rate, CPU, RAM, queue length, connection pool, cache hit/miss, JIT/GC time if present.
3. **Sufficiently long observation window:** multiple consecutive measurement intervals to observe trends, not just a few samples.
4. **No unexplained major perturbations:** new deployments, replica count changes, downstream errors, CPU frequency shifts, data shifts, or resource throttling.
5. **Accepting natural variance:** steady state does not require flat charts or identical timing for every request.

**A system can be steady yet unhealthy.** For example, a queue sits high due to rate limiting, requests keep getting rejected, and p95 latency still misses targets: metrics may remain flat, yet this state still fails operational requirements.

### 5.1. Illustrative Timeline Diagram

~~~mermaid
flowchart LR
    A["Cold start"] --> B["Initialization"]
    B --> C["Warm-up: first-time costs"]
    C --> D["Steady: metrics fluctuate around routine band"]
    D --> E["Load shift / cache miss / scaling"]
    E --> F["New transitional state"]
    F --> D
~~~

Imagine request latency starts high and gradually drops into a lower band. That can be a warm-up sign. However, to conclude this, **request mix** must be controlled: if initial requests were heavy and later requests were lighter, the chart drops too without runtime warm-up being involved.

## 6. Numerical Example: From High Latency to Routine Band

Suppose a service measures requests of the same business type and comparable payload. Each row aggregates a one-minute window at a nearly constant load rate:

| Interval After Opening Traffic | p50 Latency | p95 Latency | Cache Hit | Notable Background Activity |
| --- | ---: | ---: | ---: | --- |
| Minute 0–1 | 180 ms | 640 ms | 20% | Loading resources, establishing connections. |
| Minute 1–2 | 120 ms | 390 ms | 53% | Cache filling, several branches called first time. |
| Minute 2–3 | 88 ms | 210 ms | 78% | Fewer startup tasks. |
| Minute 3–4 | 82 ms | 165 ms | 86% | Metrics change very little. |
| Minute 4–5 | 81 ms | 160 ms | 87% | Holding near previous minute. |
| Minute 5–6 | 83 ms | 166 ms | 86% | Small fluctuations, no clear trend. |

<small>These are **hypothetical** figures to illustrate reading results, not measurements from any specific runtime or product.</small>

With this data, one can hypothesize that **under the test conditions**, the system began exhibiting a relatively steady latency band around minutes 3–4. Yet this is **not yet a general conclusion**: one must verify sample counts, error rate, CPU, RAM, request composition, measurement window length, and whether subsequent minutes continue holding steady.

If the instance count doubled in minute 3, later rows may also reflect **capacity changes** rather than just warm-up. If dependent services warmed caches simultaneously, application-side causes must be separated from external causes.

## 7. Metrics to Monitor

Looking solely at average latency is insufficient to identify state transitions. Measure multiple dimensions matching actual functionality.

| Metric | Diagnostic Value | Common Pitfalls |
| --- | --- | --- |
| **Startup / readiness time** | Cost from launch to meeting readiness criteria. | Ready does not equal warm. |
| **Throughput** | Units of work completed per unit time. | Being steady at a throttled or error-heavy level still signals trouble. |
| **Latency p50, p95, p99** | Response-time distribution, especially slow requests. | Percentiles from few samples are unreliable. |
| **Error rate** | Rate of failed, timed-out, or rejected requests. | Measuring only successful requests hides failures under high load. |
| **CPU utilization / CPU time** | Processing usage and compute time. | High CPU can stem from JIT, GC, real load, or bug loops. |
| **Live memory, allocations, page faults** | Heap, cache, memory region changes, and page-in operations. | Initial RAM growth can be normal caching or a leak. |
| **GC / JIT / compilation if present** | Code optimization, allocation, and reclamation costs. | Not all runtimes expose these metrics. |
| **Cache hit/miss and cache size** | What data is stored and reuse levels. | High cache hit does not prove data correctness or good performance. |
| **Connection pool / DNS / TLS** | Connection setup cost and reuse behavior. | Full pool can reflect high load rather than "well warmed." |
| **Queue length, in-flight work** | Whether service rate keeps up with arrival rate. | Steadily growing queue means work equilibrium has not been reached. |
| **Downstream health** | Impact from DB, network, storage, or other services. | Easy to misattribute external warm-up effects to app runtime. |

For CLI tools, appropriate measurements can be **time from invocation to completion**, file-open counts, and memory footprint. For interactive apps, measure **time to first render**, **time to interactive**, and latency of initial actions. For network services, measure both **instance time-to-ready** and **initial request latency**.

### 7.1. Basic Formulas

For a measurement window of duration `T`, completed requests `N_done`, failed requests `N_failed`, and received requests `N_total`:

~~~text
throughput = N_done / T
error_rate = N_failed / N_total
~~~

For latency, preserve **sample distributions or appropriate histograms** to compute p50/p95/p99. **Never compute overall percentiles by averaging per-machine or per-minute percentiles**; aggregate raw samples or mergeable histograms according to tooling capabilities.

For systems with queues, also track changes in queued work count. If queued count grows continuously across multiple windows, the service is not keeping up with intake rate, even if latency on completed requests looks steady.

## 8. How to Identify the Warm-Up Window in a Measurement

No single algorithm fits every workload. A pragmatic procedure includes:

1. **Choose a representative path:** requests or tasks under evaluation, with relatively stable mix, payload sizes, and dependency conditions.
2. **Record timestamps:** process start, initialization complete, readiness, first request, lazy loads, JIT if applicable, replica changes.
3. **Measure in time windows:** e.g., every 30 seconds or every minute, with enough samples to compare without masking significant swings.
4. **Track both levels and trends:** p95, throughput, error rate, CPU, memory, cache hit, and queue length; never just a single metric.
5. **Define criteria before concluding:** e.g., consecutive windows with small deviation under comparable load and no abnormal queue buildup.
6. **Observe past the putative steady point:** confirm the state holds long enough relative to background work cycles and dependencies.
7. **Report scope and uncertainty:** "Steady under workload W with config C from window K," rather than "runtime warms up in exactly K minutes in all cases."

### 8.1. Pseudocode for Detecting a Steady Point

The example below uses **illustrative thresholds**, not universal rules:

~~~text
input:
  windows = consecutive time windows, each with enough samples
  required_consecutive_windows = 4
  latency_relative_tolerance = 0.05    # 5% illustrative
  throughput_relative_tolerance = 0.05 # 5% illustrative

for each group of 4 consecutive windows:
    if workload_mix is not equivalent:
        skip group
    if error_rate or queue_length shows degradation:
        skip group
    if p95 and throughput show no significant drift
       and variance across windows is within defined tolerance:
        mark group as "steady state candidate"
        continue observing subsequent windows to confirm

if none found:
    report "steady state not proven in this measurement run"
~~~

The 5% threshold, four windows, and drift checks are **methodological examples only**. If natural workload variance exceeds 5%, that threshold produces false negatives. If latency varies widely or windows have few samples, longer windows, repeated trials, and proper statistical tools are required. **Do not force data into a steady conclusion** when test conditions are uncontrolled.

## 9. Proactive Warm-Up vs. Passive Warm-Up Design

### 9.1. Passive Warm-Up

In **passive warm-up**, the application serves normal traffic and gradually builds caches, connections, memory, or optimized code as related paths are used.

Advantages: avoids unnecessary speculative work, reflects real data. Trade-offs: initial requests absorb initialization cost, rarely visited paths stay cold, user experience varies by request order.

### 9.2. Proactive Warm-Up

In **proactive warm-up**, the system pre-executes selected steps: loading assets, creating connection pools, pre-populating caches, pre-compiling report templates, or sending synthetic requests down safe paths.

Advantages: reduces chances real users hit first-time costs. Trade-offs: consumes CPU, RAM, I/O, and time before serving; can create sudden load spikes on downstream dependencies.

**It is impossible to warm up every capability of a program.** Prioritize critical, high-frequency, or strict-latency paths; remaining paths can still initialize on demand.

| Approach | Appropriate When | Risks to Control |
| --- | --- | --- |
| **Preload essential assets** | Small, frequently used, stable data/files. | Increases startup time; caches consume memory. |
| **Pre-establish connections** | High handshake cost and reusable connections. | Oversized pools load downstream; connections can expire. |
| **Warm selected queries/paths** | Representative task set and safe operations exist. | Writing real data, triggering unwanted payments/notifications or business counts. |
| **Populate cache from backing data** | Clear data-loading flow and refresh policy exist. | Stale data, cache stampedes, RAM limits. |
| **Warm-up during rollout** | Must lower new-instance latency before shifting traffic. | Slower deployments, wasted resources during rapid scaling. |

A good warm-up operation should be **safely repeatable without unintended business side effects (idempotent where appropriate)**, have timeouts, bounded retries, error tracking, and rate limits. If exercising a write path, use dedicated test mechanisms, isolated data, or no-op modes; **never send real transactions just to "warm up."**

## 10. Tying Warm-Up to Readiness and Bringing Instances into Service

A traffic-serving design may follow these milestones:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator / launcher
    participant I as New instance
    participant D as Dependent service
    participant T as Real traffic stream
    O->>I: Launch
    I->>I: Minimal initialization
    I->>D: Verify essential connectivity
    D-->>I: Response
    I->>I: Bounded warm-up of priority tasks (if needed)
    I-->>O: Report ready
    O->>T: Allow routing traffic to instance
    T->>I: Real requests
    I->>I: Continue lazy warm-up on unused paths
~~~

This is **one implementation choice**. Another instance may report ready as soon as functional conditions pass and warm up entirely under traffic. A system may ramp initial traffic low and gradually increase it to limit latency impact. Choice depends on SLO requirements, architecture, and operational cost.

Distinguish three check types:

- **Liveness:** the process is still running at the level defined by monitoring; failure may trigger restart.
- **Readiness:** currently able to accept the work the system intends to send.
- **Warmness / performance stability:** supplemental information on caches, JIT, connections, or latency; need not be a separate probe and should not be blindly merged into liveness.

If liveness is configured too strictly, an instance may be restarted mid-warm-up, causing it to **repeatedly restart from a cold state**. If readiness demands every cache be perfect, an instance may never enter service if a non-essential warm-up task fails.

## 11. Warm-Up in Benchmarks and Performance Measurements

When benchmarking, **cold behavior** and **warm behavior** are two valid yet distinct measurement targets:

| Measurement Goal | Appropriate Setup | What Must Be Reported |
| --- | --- | --- |
| **Cold start** | Launch from a defined state, capturing initialization and first request/job cost. | Starting point, how state was chilled, time to ready and first result. |
| **Warm steady state** | Run representative workload first; measure after steady evidence exists. | Warm-up method, discarded time/windows, steady criteria, and subsequent metrics. |
| **Realistic mixed behavior** | Measure operating cycles including new instances, cache misses, and shifting loads. | Overall latency distribution and rollout/autoscale impacts. |
| **Warm-up cost** | Track time, CPU, RAM, and I/O specifically spent moving from cold to routine levels. | Warm-up cost and impact on other systems. |

**Do not always discard warm-up from measurements.** If the product is a run-once tool, startup and initialization may dominate user experience; excluding them makes benchmarks unrealistic. If the goal is long-lived service throughput, steady-state numbers are useful.

### 11.1. Avoiding Measurement Mistakes

- **Different loads:** initial and later requests differ in payload size.
- **Virtual users starting simultaneously:** load-generator or connection-setup overhead gets misattributed to the server.
- **Caches from prior runs:** a test labeled "cold" still hits warm OS page cache or warm downstream services.
- **Too few samples:** p99 computed from too few requests swings wildly.
- **Insufficient duration:** stopping right as metrics start dropping leads to premature conclusions.
- **Ignoring errors/timeouts:** throughput looks flat because requests are rejected or dropped from samples.
- **GC, autoscale, periodic jobs:** too-short observation windows miss cycles causing variance.
- **Machine and CPU frequency variance:** power profiles, throttling, virtualization hosts, and noisy neighbors skew measurements.

Good experiments record **iteration counts, reset conditions, data sources, load parameters, runtime version, and measurement intervals**. Time-series plots should accompany single final averages.

## 12. When Does Warm-Up Return?

A "warm" state is not permanent. Certain events return part or all of a system to a transitional state:

| Event | State That Can Be Lost or Changed |
| --- | --- |
| **Restart or crash** | Process memory, internal caches, connection pools, non-persisted JIT state. |
| **Deploying a new version** | New instance code, memory, caches, and config; execution instructions may change. |
| **Autoscaling adds new instances** | New instances start cold even while old instances remain warm. |
| **Cache eviction / data expiration** | Data paths thought warm become I/O- or compute-heavy again. |
| **Dataset / workload shifts** | Never-before-used paths, new access patterns, cache misses, or invalidated prior optimizations. |
| **Connection expiration / network faults** | Connection setup, authentication, and retries can return. |
| **Resource / policy changes** | Lower RAM, throttled CPU, evicted page cache, changed scheduler. |
| **Adaptive runtime** | JIT may re-optimize, deoptimize, reclaim code cache, or switch strategies if supported. |

In distributed systems, **cold, warm, and steady instances can coexist simultaneously**. Looking at system-wide metrics, replacing many instances at once can produce warm-up-like fluctuations even while older instances run normally.

Some platforms offer process reuse or snapshot mechanisms to cut cold starts, yet effectiveness depends on what is preserved versus what must be recreated. "No new process launched" should not be treated as proof that all resources remain warm.

## 13. Diagnosing Application Slowness After Startup

Suppose users report: **"After every deployment, the first few requests take 800 ms; afterward they drop to 120 ms."** A sound approach:

### Step 1. Verify Measurements

Record deploy, instance start, ready, and first-request timestamps; compare identical request types and load levels. Break out wait time across client, network, queue, application, and downstream if traces exist. Do not start by assuming "JIT is slow."

### Step 2. List First-Time Costs

Inspect module-loading milestones, lazy initialization, secret/config fetches, connection pool creation, DNS/TLS, first queries, cache misses, page faults, or JIT/GC if applicable. One request can absorb **many small cumulative costs**.

### Step 3. Isolate Causes via Correlation and Experiments

If initial requests are slow due to connection setup, handshake or pool creation times will be high. If cache misses are responsible, hit/miss metrics will correlate with latency. If JIT plays a role, engine logs/profiles must provide evidence. If the database is slow, downstream traces prevent misblaming the application runtime.

### Step 4. Choose Corresponding Remedies

- For small, essential resources: consider initializing or preloading before ready.
- For connection pools: configure minimum connections, reuse, and sensible timeouts; check downstream capacity.
- For caches: consider bounded prewarming, safe miss handling, and avoiding stampedes.
- For multi-mode engines: evaluate compile/JIT/AOT settings against real goals, measuring both warm-up and steady state.
- For acceptable initial slowness: keep lazy init to avoid raising startup cost and RAM.

No universal "warm-up flag" fixes every cause. One must trade off **startup cost, initial request latency, RAM/CPU usage, scalability, and operational complexity**.

## 14. False Steady State and Warning Signs

**Metric stability** differs from **system health stability**. Deceptive situations include:

### 14.1. Growing Queue Despite Constant Throughput

If a system receives 1,000 requests/second on average yet completes only 800 requests/second, throughput may hold flat at 800 while the remainder accumulates, times out, or gets rejected. This must not be mistaken for healthy steady state. Track **arrival rate, completion rate, backlog, and errors**.

### 14.2. Steadily Growing RAM While Latency Still Looks Fine

Some runtimes expand heap or caches initially as normal behavior. However, if retained memory **keeps climbing across multiple equivalent load cycles** without a cap or eviction policy, an unbounded cache or leak may exist. The "warm-up" label does not explain indefinite RAM growth.

### 14.3. Latency Drops Because Requests Are Dropped

If heavy requests time out or get rejected, latency calculated solely over completed requests can look lower. Account for **received requests, errors, timeouts, and end-to-end latency** before concluding the system got faster.

### 14.4. Metrics Stabilize Due to Throttling

CPU or I/O throttling can produce steady throughput at a low plateau. That stability reflects a **resource ceiling**, not that warm-up brought the system to target performance.

### 14.5. Shifting Measurement Conditions

A system with warm caches on dataset A may be cold on dataset B. A "steady" finding from A does not automatically transfer to B, especially if request size/type distributions differ.

## 15. Examples by Application Type

### 15.1. Long-Lived API Service

A newly launched service may initialize routers, parse config, build connection pools, load certificates, or prepare caches. Later, the first request to a rarely used endpoint may still trigger lazy initialization.

How to observe: startup time, readiness, per-route latency, cache hit rate, open connections, CPU, and first-request traces. If replica count increases after rollout and p95 jumps, inspect **traffic share hitting new instances**.

### 15.2. Run-Once Command-Line Tool

A CLI reads a few files and exits. "Process warm-up" may be meaningless because the first run is also the last. Even so, consecutive invocations can still differ due to OS page cache, filesystem cache, downloaded data, or external services keeping connections alive.

How to observe: **end-to-end wall-clock**, separating cold runs from repeated calls, measuring I/O, open file counts, and cached data. Do not exclude startup cost if users always pay it.

### 15.3. Desktop or GUI Application

An app may launch its UI shell first, then load images, fonts, plugins, search indexes, and background data. "Window appeared" does not mean "every feature is ready or responsiveness has stabilized."

How to observe: time to first paint, time to interactive, first-feature open latency, memory, frame smoothness, background tasks. On-demand loading can be prioritized to keep launch time short.

### 15.4. Browser or Intermediate-Code Engine

An engine may parse/compile code, generate internal bytecode, interpret, and JIT select segments. Meanwhile images, scripts, fonts, and network connections also impact latency. Seeing performance improve after several interactions **is insufficient proof that JIT is the cause**.

How to observe: runtime profiler, resource-load milestones, caches, main thread, network, and specific execution paths.

### 15.5. Batch Jobs and Data Pipelines

Data-processing jobs may have phases for opening files, loading metadata, starting workers, preparing partitions, and then entering steadier throughput. Yet switching partitions, changing data volume, or encountering skew can shift state abruptly.

How to observe: throughput per partition and stage, processing time per data class, queues, I/O, memory. For short jobs, report both startup cost and total completion time.

## 16. Designing a Small Experiment

Purpose: **separate startup overhead from routine performance** without relying on language or engine names.

**System assumption:** an application has two data-read operations (A and B); endpoint A is called frequently, B rarely; the application uses an internal cache and connects to a data service.

Illustrative procedure:

1. **Define conditions:** a fresh instance, fixed input data, explicit request rate, no rollouts during measurement.
2. **Launch:** record start, ready, first request, and runtime version/configuration details.
3. **Measure endpoint A alone:** send controlled load; collect latency histograms, throughput, cache hit, CPU, RAM, and errors per window.
4. **Stop load and test B:** observe whether B still incurs first-time costs even though A stabilized.
5. **Repeat experiment:** reset state deterministically, compare cold cache vs. warm cache, compare multiple runs.
6. **Analyze:** mark transitional windows, state conditions under which A reached steady state, and check whether B has a separate warm-up phase.
7. **Test safe interventions:** preload assets or open connections before ready in a test environment; re-measure startup cost and initial request latency.

Results may show **A is steady while B remains cold**. This is a key characteristic: warm-up is often **tied to execution paths and data**, not a process-wide on/off switch.

### 16.1. Experiment Log Template

| Field | What to Fill In |
| --- | --- |
| Version and configuration | Artifact, runtime, OS, CPU, resource limits. |
| Starting conditions | Fresh process? Old caches cleared? Dependent services reset? |
| Workload | Request types, payload size, concurrency, request rate. |
| Timestamps | Start, initialized, ready, first work, load/deploy events. |
| Measurements | Throughput, p50/p95/p99, errors, CPU, RAM, queues, cache hit. |
| Steady criteria | Number of windows, variance bounds, load and error-rate conditions. |
| Findings | When steady was reached per criteria; which paths remain cold. |
| Limitations | Uncontrolled variables, margins of error, confidence level of conclusion. |

## 17. Frequently Asked Questions

**Does every program have warm-up?** No. Some programs initialize and run nearly identically on every invocation; some are too short to identify a steady state. Warm-up should only be claimed when mechanisms or measurements support it.

**Does warm-up equal JIT?** No. JIT is only one mechanism that can introduce overhead and optimization over time. Caches, assets, lazy loading, and connections can cause warm-up even in native/AOT programs.

**If health checks pass, has steady state been reached?** Not necessarily. Health/readiness proves functionality is available; steady state requires evidence from metrics over a measurement period.

**Should dummy requests be sent before every deployment?** Only when measured benefit is proven and warm-up actions are safe. For features with external effects (payments, emails, data writes), mocking/environment isolation or side-effect-free operations are required.

**If latency does not drop over time, does that mean there is no warm-up?** No. Startup cost may be tiny compared to I/O, hidden by aggregate metrics, or masked by rising load. Inspect component traces to confirm.

**Does steady state mean RAM and CPU stay constant?** No. They can fluctuate due to load, caches, GC, OS scheduling, and background work. What matters is **no significant unexplained transitional drift** under defined conditions.

**Why did latency worsen after scale-out even though the service ran all day?** New instances may start cold; traffic shifted to them re-incurs loading, connection, cache, and optimization costs. Observe at the **instance level**, not only fleet-wide averages.

**Can warm-up be defined by a default number of seconds?** Unreliably. A timeout can bound proactive warm-up, yet steady timing must rely on workload and measurements. Different conditions yield different results.

## 18. Operational and Evaluation Checklist

- [ ] Clearly identified the program, instance, execution path, and workload under evaluation.
- [ ] Separated start, initialized, ready, first work milestones, and the steady-state observation segment.
- [ ] Identified potential warm-up factors: lazy loading, caches, connections, runtime optimizations, OS, and downstream.
- [ ] Collected time-series measurements of latency/throughput/errors alongside CPU, RAM, or relevant resources.
- [ ] Kept load, dataset, and version/config relatively consistent across comparison windows.
- [ ] Based steady-state marking criteria on multiple windows without masking errors, backlog, or long-term degradation.
- [ ] Considered cold start and warm behavior as distinct measurement goals where appropriate.
- [ ] If using proactive warm-up, ensured operations are bounded and free of unintended business side effects.
- [ ] Checked impacts of restarts, deploys, autoscale, cache eviction, and workload changes.
- [ ] Stated scope, evidence, and applicability conditions in conclusions.

## 19. Key Takeaways

**Warm-up** is the phase where a program or system accumulates the state and resources needed to operate routinely: on-demand loading/initialization, cache population, connections, data preparation, and sometimes execution-code optimization. These mechanisms appear across many software types, **independent of programming language and regardless of whether a JIT exists**.

**Steady state** is not a fixed time mark or a state where "everything is fast and error-free." It is a **conditional, measurement-based assessment**: under a defined workload, configuration, and environment, metrics of interest no longer exhibit clear transitional drift despite continuing to fluctuate.

When identifying or optimizing this phase, follow the sequence: **identify the execution path → measure from launch → locate first-time costs → check steady windows → verify actual health → pick appropriate remedies**. This is how to understand the program lifecycle at the runtime and systems level rather than inferring from a language or technology name.