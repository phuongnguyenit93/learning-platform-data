# Trade-Offs Among Startup Time, Portability, and Steady-State Performance

A command-line tool that completes its task in a few tens of milliseconds has vastly different requirements from a service handling millions of requests continuously for days. For the CLI tool, **startup** time may dominate total completion time. For the long-running service, **steady-state processing performance after startup** may drive operational cost. And when deploying across diverse devices, **moving the program cleanly across platforms** becomes a major concern.

These three goals often create choices and trade-offs when selecting a program's execution model. Yet they are **not three strictly opposing properties**: implementation approach, build tooling, operating system, hardware, memory, workload characteristics, and optimization level can alter the balance.

This lesson belongs to the **Execution Models** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime here means the runtime of **programs and software in general**, not the execution system of a single programming language. Models such as native machine code, interpretation, intermediate code, virtual machines, JIT, AOT, or hybrid combinations are examined as general architectural options.

## 1. Three Criteria That Must Be Defined Before Comparing

### 1.1. Startup Time

**Startup time** is the interval from a clearly defined starting milestone until the program reaches a clearly defined ready state. Several distinct metrics exist:

| Metric | Start and End Milestones | Useful When |
| --- | --- | --- |
| **Process startup time** | From process-creation request until application code reaches a chosen initialization milestone. | Analyzing loader, runtime, and initialization steps. |
| **Time to ready** | From launch request until the application can accept work. | Evaluating services, containers, or on-demand workers. |
| **Time to first result** | From invocation until the first job yields a usable output. | Evaluating CLIs, interactive apps, or short tasks. |
| **Environment cold start** | Launching when the process/host and required states are not yet prepared. | Evaluating on-demand functions, server environments, or frequently recreated services. |
| **Warm start** | Launching or accepting work when part of resources/code/data is already ready. | Evaluating repeated runs, reused processes, or active caches. |

There is no single definition of "cold" across all systems. A run with a **fresh process yet warm OS file caches** differs from one where **the host machine or execution environment is completely unprepared**. Measurements must state the state of caches, processes, host environment, and related resources.

Furthermore, a program reporting "ready" has not necessarily finished all initialization or optimization. Some environments **defer work until the first request**, lowering time to ready while raising time to first result. Avoid optimizing one milestone by silently shifting cost to another.

### 1.2. Portability

**Portability** is the ability to move a program or its logic to another environment with acceptable changes and effort. Ask **what is being moved**:

- **Source portability:** can build runnable versions for another platform given matching toolchains, libraries, APIs, and conditions.
- **Intermediate-code portability:** the same bytecode/module can be executed by compatible host environments across multiple platforms.
- **Binary portability:** the exact same artifact runs across multiple concrete environments without rebuilding.
- **Behavioral portability:** equivalent inputs and conditions yield expected results, errors, and guarantees.
- **Operational portability:** the program can be deployed, configured, granted permissions, monitored, and recovered across those environments.

For example, utility source code may easily recompile for two ISAs, yet **a native executable** usually fits only one specific combination of ISA, OS, and ABI. Conversely, a standardized module can share one artifact across two machines, but only if **a compatible host environment and required APIs** exist on both.

### 1.3. Steady-State Performance

**Steady-state performance** usually denotes performance once a program has passed relevant initialization, loading, and *warm-up* phases; for some runtimes, hot code has already been compiled or optimized. Metrics may include:

- **Throughput:** requests, transactions, or work units processed per unit of time.
- **Latency:** time to handle one job, distinguishing the average from percentiles like p50, p95, and p99.
- **CPU time / cycles per operation:** computational cost per unit of work.
- **Memory, energy, and resources:** active RAM, cache pressure, allocation rate, power draw.
- **Variance:** performance fluctuations over time or across requests.

Distinguish two easily confused concepts:

1. **Steady state:** the program has reached a relatively stable operating phase regarding initialization/optimization state.
2. **Predictability / latency consistency:** low latency variance and ability to meet deadlines.

An environment delivering high post-warm-up throughput **can still experience large latency spikes** caused by garbage collection, JIT, locks, I/O, OS events, or external load. Hence "steady-state performance" should never be judged by a single average number.

## 2. Costs Formed Before and During Execution

A program can spend time across many stages:

```mermaid
flowchart TD
    A["Request to run program"] --> B["Set up process / host or context"]
    B --> C["Loader: load or map code and data"]
    C --> D["Initialize libraries, config, resources"]
    D --> E["Execution environment prepares code if needed"]
    E --> F["Ready to accept work"]
    F --> G["Execute initial jobs"]
    G --> H["Warm-up / further optimization if model supports it"]
    H --> I["Steady-state processing phase"]
```

This is a **conceptual diagram**: not every runtime has an interpreter, JIT, or distinct warm-up step. Some work can happen in parallel, occur after "ready," or repeat throughout the lifecycle.

Total time to first result can be decomposed into cost components:

\[
T_{\text{first result}}
\approx T_{\text{environment}}+T_{\text{load}}
+T_{\text{initialize}}+T_{\text{prepare code}}+T_{\text{first task}}
\]

Where:

| Cost Component | Examples |
| --- | --- |
| Environment setup | Initializing process, host, sandbox, or allocating resources. |
| Loading | Reading/mapping executable, libraries, required data. |
| Initialization | Setting up config, data structures, connections, caches, plugins. |
| Code preparation | Verifying intermediate code, interpreting initial constructs, JIT compilation, or preparing compiled code. |
| First task | Reading data, computing, I/O, or waiting on external systems. |

The formula only helps **categorize costs**, not serve as an exact timing model: steps can overlap, many costs are deferred until first use, and resources may be shared with other processes.

In networked systems, DNS waits, connection handshakes, data transfers, or external service responses can dwarf differences among execution techniques. Separate **program/runtime costs** from **I/O and infrastructure costs** before choosing an optimization model.

## 3. Execution Models and Trade-Off Tendencies

| Execution Model | Startup Time Typically Influenced By | Portability | Post-Warm-Up Performance and Consistency |
| --- | --- | --- | --- |
| **Native AOT** (*ahead-of-time compiled*) | Loader, libraries, and app initialization; machine code already generated before run. | Usually requires builds matching ISA, OS, and ABI. | Usually avoids runtime interpretation/JIT cost; optimization quality depends on compiler and build-time info. |
| **Interpretation** | Starting interpreter/host, loading and parsing code, initializing libraries. | Source code can be portable where compatible interpreters/APIs exist. | Can incur recurring interpretation cost; depends heavily on host and native-executed parts. |
| **Bytecode + non-JIT VM** | Loading/verifying bytecode and initializing VM. | Bytecode can be portable within VM version/spec/API bounds. | VM overhead depends on implementation; latency may be fairly predictable with fewer dynamic optimizations. |
| **Bytecode + JIT** | Starting VM; some compilation happens at runtime, potentially starting in an interpreter. | Bytecode reusable wherever a compatible host exists on target machines. | Can optimize hot code via runtime info; warm-up and compilation/deoptimization can introduce variance. |
| **AOT combined with runtime/VM** | Code is precompiled yet still requires certain runtime services. | Native AOT artifacts usually bind to target platform; may need multiple builds. | Can trim startup/JIT cost while keeping managed runtime services; outcomes vary by implementation. |
| **Host executing intermediate modules** | Host startup if not already running, loading and verifying/compiling module, initializing APIs. | Modules can move across environments supporting the same spec and APIs. | Depends on engine, sandbox, permissions, and host bridging; cannot be inferred from intermediate format alone. |
| **Emulation / binary translation** | Starting emulator/translator, loading source machine code, establishing compatible environment. | Can run non-native code on target ISA if translator covers all requirements. | Can add translation and execution overhead; performance varies by translator, program, and hardware. |

These descriptions are **tendencies, not a ranking**. A bloated native binary with heavy libraries and startup steps can boot slower than a lightweight interpreting environment. A well-tuned JIT runtime can achieve higher throughput than a particular native build on a workload, and the exact opposite can also occur.

**Containers and system virtual machines** are primarily packaging, isolation, or environment-virtualization layers. They affect readiness time, resource usage, and operational portability, yet are **not themselves a choice between interpretation, JIT, and native AOT**. A container holding a native binary still inherits that binary's ISA compatibility requirements.

## 4. Why Can Reducing Startup Affect Later Work?

### 4.1. Ahead-of-Time vs. Just-in-Time Compilation

With **AOT**, translating source or intermediate code into machine code happens before the application launches. This usually cuts runtime code-preparation work, yet can increase:

- Build time and effort producing per-platform artifacts.
- Distribution package size in certain build modes.
- Need to verify compatibility with specific ISAs/ABIs.
- Difficulty optimizing for data and behaviors visible only at runtime.

With **JIT**, a system can start by running unoptimized code, observe frequently executed segments, and gradually switch to optimized machine code. In return, one may see:

- Compiler CPU and RAM overhead inside the running process.
- Warm-up duration before throughput peaks.
- Latency spikes caused by compilation, tier transitions, or *deoptimization*.
- Opportunities to optimize for actual data shapes, call frequencies, or observed behavior.

**Not every JIT waits until after processing starts**: some environments can JIT early, compile in parallel, or cache compiled code. Similarly, AOT can leverage profiles from previous runs (*profile-guided optimization*) and achieve strong optimization.

### 4.2. Lazy Initialization: Immediate Savings or Shifted Cost?

Suppose an application has 20 modules, yet the first task needs only 3. Loading all upfront raises preparation time; loading on demand (*lazy loading*) lowers time to ready and avoids cost in runs never touching the remaining modules.

However, the first request touching an unloaded module pays the loading cost. In services needing low p99, **shifting part of startup into the request path** can make latency less predictable.

Mitigations such as pre-initializing critical paths, bounded preloading, or keeping a pool of pre-warmed processes improve user experience at the cost of CPU, RAM, and resource maintenance.

### 4.3. Fast Startup by Keeping a Host Alive

A system can keep an interpreter/VM/host running continuously and load new tasks on demand. Invoking a new task can then be very fast by skipping host startup. In return, the host consumes resources while idle and needs lifecycle management, state isolation, and fault handling.

When comparing startup, state clearly whether you are **measuring starting the entire host** or **measuring only loading a task into an already-running host**; the two measurements answer different questions.

## 5. Portability Often Trades Responsibility to Another Layer

Code called "portable" is not free of platform dependencies. Compatibility responsibility may simply shift from **each application** to the **toolchain**, **host environment**, or **compatibility layer**.

```mermaid
flowchart LR
    S["Same program logic"] --> A["Native build for Platform A"]
    S --> B["Native build for Platform B"]
    S --> M["Shared intermediate code"]
    M --> HA["Compatible host on A"]
    M --> HB["Compatible host on B"]
    A --> PA["Run on A"]
    B --> PB["Run on B"]
    HA --> PA
    HB --> PB
```

In the native approach, developers own producing, testing, and distributing builds for selected platforms. In the intermediate-code approach, part of cross-platform porting shifts to the host environment provider. Yet the host must still be installed, version-compatible, and provide the APIs the program requires.

Portability spans multiple independent layers:

| Layer | Must Check |
| --- | --- |
| **ISA / hardware** | Does the CPU execute the machine code or have a valid translator? |
| **OS / ABI / loader** | Are file format, calling convention, libraries, and permissions supported? |
| **Runtime / host** | Are expected versions, features, modules, and APIs present? |
| **Data and protocols** | Are byte order, text encoding, numeric precision, time handling, and protocols aligned? |
| **Operational environment** | Are configuration, resources, paths, devices, and security policies compatible? |

A program can be **code-portable** yet **behaviorally non-portable** if it relies on platform-specific paths, permissions, binary layouts, or unguaranteed execution ordering.

### 5.1. Portability Is Not Free

Suppose one module must run on two CPU types. Native AOT produces two separate binaries. Shared bytecode reduces the number of application artifact variants, yet requires compatible hosts on both CPUs. Emulation lets a single binary run across limitations, yet can introduce runtime overhead and system compatibility issues.

Hence, portability evaluations should weigh **total development, build, test, distribution, operational, and support effort**, not just ask "can this file run?".

## 6. Steady-State Performance Encompasses More Than Average Speed

### 6.1. Throughput After Warm-Up

Once an application is initialized and has processed sufficient representative work, throughput can be measured. For JIT environments, verify whether optimization transitions have settled; for non-JIT environments, CPU caches, memory, file systems, and connections still exhibit warm-up effects.

Performance may be bounded by **CPU**, **memory**, **I/O**, **thread synchronization**, or **external services**. When work spends most of its time waiting on network calls, instruction-count differences across execution models may barely affect total time.

### 6.2. p99 Latency and Predictability

If a service has a p50 of 5 ms and a p99 of 200 ms, most requests are fast yet a small slice waits much longer. To understand user experience or SLAs, measure multiple percentiles and dissect sources of tail latency.

Mechanisms that can raise variance include:

- Garbage collection, resource cleanup, or memory management.
- JIT compilation, deoptimization, lazy loading, and deferred initialization.
- Lock contention, thread scheduling, context switching, and background tasks.
- I/O bursts, cache misses, *page faults*, and external service jitter.

**Native AOT does not automatically guarantee stable latency**, since it remains subject to allocators, kernel scheduling, I/O, and resource contention. **A GC-managed runtime does not automatically mean poor latency**, as outcomes depend on collection strategy, configuration, and workload.

### 6.3. Performance and Resource Footprint

An application may achieve high throughput by keeping large caches or compiling multiple optimized code versions while using more RAM. This may fit a memory-rich server yet hurt RAM-constrained devices or dense deployments running hundreds of instances concurrently.

When choosing an execution model, inspect **CPU per unit of work, idle RAM, peak RAM, artifact size, power draw, and warm-up duration**; these metrics drive total operational cost and deployability.

## 7. Break-Even Point: When Does Fast Startup Still Matter?

A simple model illustrates the trade-off. Let:

- \(S\): initial startup cost.
- \(C\): average steady-state time to process **one** job.
- \(N\): number of consecutive jobs executed within a single process lifecycle.

Assuming no job overlap and constant \(C\):

\[
T(N) \approx S + N \times C
\]

Consider two **hypothetical illustrative options**, not benchmark data or a fixed rule about AOT/JIT:

| Metric | Option A: Fast Startup, Slower Per-Job | Option B: Slow Startup, Faster Per-Job |
| --- | ---: | ---: |
| Startup cost \(S\) | 80 ms | 600 ms |
| Per-job time \(C\) | 7 ms | 3 ms |
| 100 jobs | \(80+100\times7=780\) ms | \(600+100\times3=900\) ms |
| 300 jobs | \(80+300\times7=2180\) ms | \(600+300\times3=1500\) ms |

Break-even occurs when:

\[
80+7N = 600+3N
\Rightarrow 4N = 520
\Rightarrow N = 130
\]

Under these assumptions, below 130 jobs A yields lower total time; above 130 jobs B yields lower total time; at 130 jobs both tie.

This is **not a universal runtime selection formula**. In real systems, per-job cost is not constant: warm-up happens in stages; requests run concurrently; caches, JIT, GC, queues, and I/O shift with load; single-request latency may outweigh total completion time. The formula simply clarifies **fixed upfront cost** versus **recurring per-unit cost**.

For short-lived programs, \(S\) is often significant. For programs serving huge job volumes in one lifecycle, the relative share of \(S\) shrinks while per-task cost dominates.

## 8. Same Runtime Concepts, Different Choices by Application Lifespan

| Workload Type | Typical Priority Goals | Watch Out For |
| --- | --- | --- |
| **CLI running one command then exiting** | Time to first result, package size, ease of distribution. | Host and initialization overhead may exceed actual processing time. |
| **Event-triggered function, frequently recreated** | Cold start, time to ready, memory, and process reuse efficiency. | Cold start frequency, external resource init, latency variance. |
| **Long-running service** | Throughput, p95/p99, CPU/RAM per request, long-term stability. | Warm-up, JIT/GC, leaks, contention, diurnal load shifts. |
| **Interactive UI application** | Time to interactive and smoothness of first interaction, then frame latency. | Background init, asset loading, GC/JIT or I/O pauses. |
| **Embedded / resource-constrained software** | RAM, code footprint, response deadlines, power, running on device ISA. | Not every device has OS/VM/JIT; many require predictable timing. |
| **Plugin/module running across multiple hosts** | Interface compatibility, sandbox, module portability, versioning. | Host APIs and access permissions determine practical portability. |
| **Large batch processing** | Total runtime, throughput, and cost per data unit. | Startup amortizes, yet spawning many tiny jobs still makes startup add up. |

This is **guidance on which metrics to measure**, not a rigid mandate forcing each app category into one model.

### 8.1. Example A: Command-Line Tool

A config-validation tool is invoked thousands of times, each doing tiny work. Spawning a heavy host every time leaves total time dominated by initialization. Consider a slim executable, fewer loaded libraries, or keeping a persistent daemon serving requests if architecture allows.

However, keeping a persistent process alters lifecycle and error handling: state between invocations must be isolated, the process monitored, and resources reclaimed properly. Choice depends on total operational cost, not single-call latency alone.

### 8.2. Example B: Long-Lived Web Service

A service running for days handling millions of requests can tolerate a few seconds of warm-up if post-warm-up throughput is high and resource cost fits. Yet if the service autoscales by launching fresh replicas during traffic spikes, startup still directly affects responsiveness.

Therefore, such a system must simultaneously measure **scale-out/ready time**, **steady-state load performance**, and **tail latency as new replicas join serving**.

### 8.3. Example C: Cross-Platform Application

A team must ship identical logic across multiple OSes and ISAs. They can:

1. Maintain one codebase and build multiple native binaries.
2. Use a shared intermediate code format and require an appropriate host on each platform.
3. Run code via a compatibility/binary-translation layer where allowed.

Approach (1) shifts effort to building and testing multiple targets; approach (2) shifts part of the responsibility to the host; approach (3) depends on compatibility-layer completeness and overhead. None automatically solves differences in OS APIs, files, security, or devices.

## 9. Improving Trade-Offs Without Changing the Whole Model

You do not always need to switch execution models when startup or throughput falls short. Measures applicable across models include:

| Technique | May Improve | Cost or Trade-Off Condition |
| --- | --- | --- |
| **Trim unused dependencies and initialization** | Startup, memory, distributability. | Must identify components genuinely unused. |
| **Lazy loading / lazy initialization** | Time to ready and runs avoiding rare paths. | Increases first-access latency; may push delays onto the critical path. |
| **Controlled preloading or warm-up** | Latency of initial jobs right after reporting ready. | Raises CPU/RAM and preparation time before ready. |
| **Caching prepared data or code** | Cuts repeated costs when caches are safely reused. | Needs expiration, consistency, and version checks. |
| **AOT, PGO, or profile-based optimization** | Can reduce code-prep cost or raise throughput. | Adds build complexity; gains depend on profile data and workload. |
| **Dispatching CPU-feature-tuned code paths** | Speed on capable hardware with safe fallbacks. | Effort to implement, test, and maintain multiple code paths. |
| **Reusing processes/hosts or connection pools** | Cuts repeated startup and handshakes. | Consumes idle maintenance resources; risks stale residual state. |
| **Reducing allocations and lock contention** | Throughput, p99, RAM, variance. | May complicate code; requires measurement to confirm. |

**Optimizing one metric can worsen another.** For instance, preloading data lowers request-handling latency at the expense of startup time and RAM. Select metrics aligned with application needs, test on representative data, and retain improvements proven beneficial.

## 10. Fair Measurement Across Execution Models

Without standardized measurement, results are easily misinterpreted. A practical procedure includes:

**Step 1 — Define the problem and success criteria.** For example, "return first result under a threshold," "sustain target load within p99 bounds," or "ship on three OSes." Avoid simply saying "fast" without defining where speed matters.

**Step 2 — Hold the workload constant.** Same inputs, same processing, same stopping conditions, same concurrency level, and same correctness checks. Never compare a program reading from warm cache against one hitting the network.

**Step 3 — Document the environment.** CPU/ISA, RAM, OS, runtime/host version, build flags, libraries, configuration, power policies, resource quotas, and dependent services.

**Step 4 — Separate measurement phases.** Capture environment/process creation time, ready time, time to first result, warm-up phase, and steady-state phase separately. Explicitly specify cold process, cold host, or warm host.

**Step 5 — Repeat runs and inspect distributions.** Record medians and latency percentiles, throughput, RAM/CPU, plus early-run vs. subsequent-run metrics. Single numbers mask noise from caches, schedulers, or JIT.

**Step 6 — Verify correctness and portability.** The same logic tests must pass across target environments; note which platforms require rebuilds, which hosts must be installed, and which APIs are missing.

**Step 7 — Evaluate the full lifecycle.** If an app launches 10,000 times daily, repeated startup matters. If one process serves continuously, load throughput and resources typically outweigh a single startup. If updates span many platforms, build/deploy effort also belongs in the engineering decision.

A benchmark summary table should look like:

| Metric to Record | Option A | Option B | Measurement Conditions |
| --- | --- | --- | --- |
| Time from launch request to ready | *Measured* | *Measured* | Cold process or cold host? |
| Time to first result | *Measured* | *Measured* | Any prior I/O, caches, or connections? |
| Warm-up duration | *Measured* | *Measured* | How is steady state determined? |
| Throughput under representative load | *Measured* | *Measured* | Identical concurrency and data? |
| p50 / p95 / p99 | *Measured* | *Measured* | Same units and measurement window? |
| Active / peak RAM | *Measured* | *Measured* | Includes required host / JIT / workers? |
| Supported platforms | *Verified* | *Verified* | Native execution or host-based? |

Never fill guessed numbers into the table as if they were empirical measurements. Numbers must come from **the exact software version, target hardware, and intended workload**.

## 11. Misconceptions That Skew Decisions

**"Native compilation always starts fastest."** Not necessarily. Loaders, dynamic libraries, data initialization, network connections, and binary size can dominate startup. A large native app can start slower than a lean, ready host.

**"Interpretation is always slow."** Specify slow at which operation and compared to what. Many apps execute heavy work inside native libraries or are I/O-bound. Code-interpretation overhead may be only a fraction of total time.

**"JIT is always faster than AOT at steady state."** No guarantee exists. JIT can exploit runtime info; AOT can also optimize heavily with toolchains/profiles. Results depend on workload, compiler quality, memory, and measurement.

**"Portable intermediate code runs everywhere."** No. A compatible host matching format, version, features, APIs, permissions, and app dependencies is required.

**"Containers let the same binary run on every CPU."** No. Containers do not automatically translate ISAs; multi-architecture images typically bundle multiple corresponding app builds.

**"Fast ready means fast first user result."** Not guaranteed. Deferred initialization, module loading, and JIT can push costs onto the first operation.

**"High throughput means low latency."** Not necessarily. A high-throughput system can still suffer high p99 from queuing, GC, external load, or contention.

**"Steady-state performance means zero variance."** No. Steady state means major setup steps have passed, not that cache misses, background tasks, congestion, or pauses vanish.

## 12. Practical Decision Framework

Instead of asking "which model is best?", follow this decision sequence:

1. **How long does the program live?** Run-once and exit, event-driven, or continuous service? Lifespan dictates how startup amortizes.
2. **Which response milestone matters to users?** Time to ready, time to first result, p99 latency, or total runtime?
3. **What are the workload traits?** CPU-bound, memory-bound, I/O-bound, batch, interactive, highly concurrent?
4. **Which platforms must it run on?** Acceptable to build multiple binaries, need one shared artifact, or able to install a compatible host?
5. **What are resource and environment constraints?** RAM, power, JIT permission, sandboxing, permissions, OS, compiler/runtime and API availability?
6. **Can initialization costs be paid upfront?** Can we prewarm or keep processes alive, or must every invocation start cold?
7. **Which metrics govern the choice?** Use real measurements of cold start, warm-up, steady-state throughput, tail latency, RAM, and distribution cost.

### Example of a Reasoned Decision

A system must run a brief task across multiple OSes. Two options are weighed: shipping multiple native binaries vs. shipping one shared intermediate module. If the task is very brief, measure **time to first result including host startup** for the module approach, alongside cross-platform build effort and API limits. If the host stays running already, results differ dramatically from starting the host per task.

A long-lived service, conversely, can absorb a warm-up phase for higher throughput, provided p99 spikes and replica scale-out readiness remain verified. Sound choices follow **application lifecycle realities**, not runtime brand names.

## 13. Self-Check Questions

**Scenario 1.** Option X starts in 50 ms and handles each task in 10 ms. Option Y starts in 450 ms and handles each task in 5 ms. Assuming sequential tasks and constant costs, when does Y yield lower total time than X?

Per \(T=S+NC\):

\[
50+10N > 450+5N \Rightarrow N>80
\]

Y yields lower total time after **more than 80 tasks**. If the app runs one task and exits, X wins on total time under these assumptions; if long-running, Y's lower per-task cost wins.

**Scenario 2.** An intermediate-code module runs on CPU A but fails on CPU B. Does this prove the intermediate format is "non-portable"?

Insufficient evidence. Check whether **a compatible host is present on B**, along with version, required APIs, permissions, native libraries, and environment traits. Module portability is conditional.

**Scenario 3.** After optimizing lazy loading, time to ready drops by 300 ms, yet first-request p99 rises by 400 ms. Should this count as an improvement?

Cannot decide from time to ready alone. If the first request sits on a critical serving path, a 400 ms p99 jump may be unacceptable. If that feature is rarely invoked, the trade-off may be worthwhile. Weigh against service objectives.

**Scenario 4.** Two models achieve identical throughput, yet one uses twice the RAM and occasionally exhibits long pauses. Are they equivalent in performance?

No. Performance also covers **tail latency, variance, and resource consumption**. Those metrics can be decisive in memory-constrained or strict-deadline environments.

## Summary

Trade-offs among **startup time**, **portability**, and **steady-state performance** stem from where work is placed: **build time**, **launch time**, **warm-up**, or **per-task during execution**. Native AOT, interpretation, virtual machines, JIT, intermediate code, and hybrid combinations distribute costs differently; no single model is universally optimal for every application.

To choose wisely, define **startup milestones**, **desired portability layers**, and **post-warm-up performance metrics**, while accounting for tail latency, memory, deployment effort, and workload traits. Evaluating based on **actual program lifecycles and controlled measurements** is far more reliable than sweeping claims like "native is always fast" or "JIT is always optimal."
