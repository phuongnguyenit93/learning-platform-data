# Eager Initialization, Lazy Initialization, and Impact on First Use

## Learning Objectives

In the **Startup** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages**, this lesson helps you:

1. Distinguish **eager/early initialization** from **lazy initialization** by when a component is prepared for use.
2. Trace each strategy's impact on startup time, first-use latency, memory, resources, and error detection.
3. Recognize the relationship between initialization, data loading, allocation, expression evaluation, and connecting to services.
4. Analyze scenarios where multiple tasks concurrently request an uninitialized resource, including synchronization, failures, and retries.
5. Choose initialization timing based on operational requirements, rather than assuming one strategy is always superior to the other.

> **Scope:** Runtime in this lesson refers to the execution environment **of programs and software in general**, not tied to a single programming language. Eager and lazy initialization apply to configuration, memory, libraries, connections, caches, devices, or services; they do not require a VM, JIT, GC, or any specific framework.

## 1. What Is Initialization?

**Initialization** is the process of moving a component from an unready state to a state where it can be used under a defined contract. Depending on the component, that process may include:

- Reading and validating configuration.
- Allocating memory, creating data structures, and setting initial values.
- Loading or decoding required data.
- Building lookup tables, caches, indices, or metadata.
- Opening files, establishing connections, authenticating with external services.
- Starting workers, schedulers, devices, or supporting runtime components.
- Checking operational conditions and publishing readiness status.

A variable having a default value does not necessarily mean the entire component is initialized. For example, a connection object may be allocated yet unconnected; a cache may be created yet unpopulated; a service may have opened a port yet not be ready to process requests.

Thus, when saying "component X is initialized," ask **which condition proves X is genuinely usable?** That state must be defined by the component's requirements.

### Possible Points in Time for Initialization

| Timing | Examples | Operational question |
| --- | --- | --- |
| **At artifact build time** | Generating constant tables, precomputing data, bundling assets | Has cost been shifted to the build or deployment phase? |
| **At program load time** | Loader mapping memory, resolving links, preparing static data | Which components are prepared before the entry point runs? |
| **At process or runtime start** | Reading config, starting scheduler, creating shared pools | What are startup time and readiness conditions? |
| **At object/component creation** | Preparing a parser, creating data structures | Is this created repeatedly for the same resource type? |
| **At first needed use** | Loading a large model, opening connections, building a cache | How long must the first use wait? |
| **When a feature is requested** | Loading a plugin, initializing an optional module | If the feature is unused, is the cost avoided? |
| **Periodically or on condition change** | Refreshing tokens, recreating connections, updating caches | Is this initial initialization or a refresh cycle? |

A system can combine multiple points simultaneously. For instance, pool structures are created at startup while physical connections open only on demand; configuration is read early while a certificate for a rarely used feature is lazy-loaded.

## 2. Eager Initialization

**Eager initialization** prepares a component before a specific usage request arrives, typically during startup or when creating a parent component.

Example: when a service starts, it reads configuration, validates format, builds data structures, verifies mandatory connections, and reports ready only after essential steps complete.

```text
Process startup
    -> read configuration
    -> validate configuration
    -> create shared resources
    -> check mandatory dependencies
    -> publish ready state
    -> accept requests
```

### Advantages

- **Early error detection:** misconfiguration, missing files, or unreachable mandatory dependencies can be caught before receiving traffic.
- **More predictable first use:** most preparation cost is already paid during startup.
- **Centralized dependency checking:** startup can be rejected if an essential precondition is unmet.
- **Reduced contention on first concurrent requests:** shared resources are already prepared before multiple tasks simultaneously attempt creation.
- **Simpler handling paths:** handlers can assume verified components are already ready.

### Costs and Risks

- **Longer startup:** the process must wait for all required eager initialization work.
- **Resource usage even when unused:** data, memory, connections, or workers for rarely used features may still be created.
- **Larger startup failure blast radius:** a failing optional component can prevent the entire service from starting if dependencies are coupled too tightly.
- **Longer rollout or recovery times:** every new instance must repeat the preparation process.
- **Simultaneous eager initialization can cause load spikes:** many instances starting together can simultaneously read large data, open connections, or call external services.

Eager initialization does not mean doing **everything** before accepting requests. Include in the mandatory phase only components without which the service cannot operate properly, or components that must be prepared to meet latency bounds.

## 3. Lazy Initialization

**Lazy initialization** defers preparing a component until actual demand arises. Before first use, the system holds an uninitialized state or a proxy/placeholder; when requested, it creates the resource and transitions to a ready state.

```text
Process startup
    -> set up minimal handling path
    -> publish ready per chosen contract
    -> accept requests
    -> first need for component X
    -> initialize X
    -> use X
    -> subsequent calls use ready X
```

Example: a service has a rarely used report export feature. The report generator must load rule sets and build a large index. If initialized immediately at process start, every instance spends memory and time, even instances that never export reports. Lazy initialization performs that work only on the first report request.

### Advantages

- **Less work at startup:** brings the service online faster if deferred components are outside readiness criteria.
- **Saves resources for unused features:** avoids building large structures or opening connections unnecessarily.
- **Well-suited for optional modules:** loads plugins, drivers, data, or processors only when the corresponding feature is called.
- **Demand-driven cost allocation:** instances handling fewer work types need not pay the cost for every capability.

### Costs and Risks

- **First use can be slow:** the first caller pays creation, loading, validation, or connection overhead.
- **Late error discovery:** missing files, misconfiguration, or lacking permissions may surface only when the feature is invoked.
- **Multiple tasks may initialize concurrently:** without synchronization, the system can create duplicate resources or expose incomplete state.
- **Less predictable latency:** the first request after an idle period may need to reinitialize or refresh resources.
- **More complex code paths:** requires managing uninitialized, initializing, succeeded, failed, and retry states.

Lazy initialization **does not automatically mean** initialize-exactly-once. If multiple tasks access concurrently, a coordination mechanism is needed to ensure only one valid result is published or multiple creations are handled safely.

## 4. Comparing the Two Strategies

| Criterion | Eager initialization | Lazy initialization |
| --- | --- | --- |
| Preparation timing | Before a specific usage request | At first demand or when needed again |
| Startup duration | Typically longer | Can be shorter |
| First-use latency | Typically lower if fully prepared | Can be high due to initialization overhead |
| Unused resources | May still be consumed | Can be avoided |
| Error detection | Tends to be earlier | Can be later |
| Synchronization | Usually centralized in startup; still needs coordination if parallelized | Must handle contention when multiple tasks request concurrently |
| Operations | Ready can mean many dependencies verified | Must define whether ready covers deferred components |
| Best suited when | Essential component, predictable latency needed, or fail-fast desired | Optional, expensive, rarely used, or demand hard to predict |

Neither strategy is best in every situation. The choice depends on **component criticality, usage frequency, initialization cost, resource budget, latency requirements, and error-handling strategy**.

## 5. Impact on Startup and First Use

Breaking time down into components prevents misinterpretation:

```text
Total time from process start to processing a request
  = mandatory preparation time
  + readiness wait time
  + request processing time


If lazy initialization sits on the request path:
  first-response time
  = wait/scheduling time
  + component initialization cost
  + business processing time
```

Hypothetical example:

| Duration | Eager initialization | Lazy initialization |
| --- | ---: | ---: |
| Process startup | 900 ms | 300 ms |
| Initialize analyzer on demand | 0 ms in request | 500 ms in first request |
| Business processing | 100 ms | 100 ms |
| Total from process start to ready | 900 ms | 300 ms |
| First request response after ready | 100 ms | 600 ms |

These figures merely illustrate **shifting cost from startup to first use**, not proving lower total CPU cost or average latency. If every request needs the analyzer, lazy initialization may simply add latency to the first request. If only 1% of requests use the feature, deferring it can save significant resources across most instances.

### Timeline View

```mermaid
flowchart LR
    subgraph E["Eager initialization"]
        E0["Process start"] --> E1["Prepare X"]
        E1 --> E2["Ready"]
        E2 --> E3["First request: use X"]
    end
    subgraph L["Lazy initialization"]
        L0["Process start"] --> L1["Minimal ready"]
        L1 --> L2["First request: create X"]
        L2 --> L3["Use X"]
    end
```

For multi-instance systems, measure **time to ready**, **first-use response time**, **latency percentiles (p50/p95/p99)**, and **percentage of requests actually needing the component**. An average value can hide a very high latency tail on first requests.

## 6. Eager/Lazy Initialization Differs from Similarly Named Concepts

The following terms are related yet refer to different activities:

| Concept | Question it answers | Relationship to initialization |
| --- | --- | --- |
| **Lazy initialization** | When is a component created and prepared? | Directly the subject of this lesson |
| **Lazy loading** | When are code, files, modules, or data loaded into memory? | Can be a step of lazy init, though loading alone may not finish init |
| **Lazy evaluation** | When is an expression's value computed? | Can defer computation; does not necessarily create a shared resource or component |
| **On-demand allocation** | When is memory allocated? | Allocation can occur before or during init; memory can be allocated yet data unprepared |
| **Caching / memoization** | Are results saved for reuse? | Can be used after lazy init; not initialization itself |
| **Prewarming / preloading** | Is preparation proactively done ahead of demand? | A way to reduce first-use cost, often complementing a lazy strategy |
| **Refresh / reinitialization** | When is an existing component refreshed or recreated? | A post-initial-init lifecycle; needs its own policy |

Example: a library is lazy-loaded when a feature is invoked. After loading, the library still has to read configuration, build caches, and open connections. **Completing module loading does not prove all services of that module are ready.**

Conversely, a memory region may be allocated at startup while large data is read only upon first access. That is eager allocation paired with lazy data loading/initialization.

## 7. Initialization Along a Dependency Graph

One component often requires another before it can be used:

```mermaid
flowchart TB
    C["Read config"] --> P["Create connection pool"]
    S["Load schema / rules"] --> V["Data validator"]
    P --> A["Request-handling API"]
    V --> A
    L["Logger"] --> A
    A --> R["Serve requests"]
```

If everything initializes eagerly, startup must finish all mandatory branches before the API is ready. If an optional branch initializes lazily, the API can be ready earlier, yet must define rules for handling requests when that branch is not ready.

### Classifying Dependencies

- **Mandatory to serve every request:** without it, the service cannot operate properly. Usually checked/initialized before reporting ready.
- **Mandatory for a feature group:** can be deferred until that feature is enabled or called, yet must report clear errors if preparation fails.
- **Optional:** can remain uninitialized; if the feature goes unused, no cost is paid.
- **Substitutable or fallback-capable:** needs policies for selecting primary/secondary sources and failing over when one errors.

Do not treat every dependency in the graph as equally critical. If a service reports ready while an essential dependency is unready, the readiness promise is broken. Conversely, forcing all optional dependencies to work can unnecessarily reduce availability.

### Dependency Cycles

If A needs B to initialize yet B needs A, the system can fall into a **circular dependency**. Depending on the mechanism, this can cause initialization failures, access to incomplete state, or deadlocks. Remedies usually involve separating configuration/definition from resource initialization, changing dependency direction, or introducing an intermediate interface. Lazy initialization can defer when the cycle is hit, yet **does not eliminate the cycle itself**.

## 8. Lazy Initialization Under Concurrent Tasks

An important scenario: multiple tasks simultaneously invoke a feature requiring component X while X is still uninitialized.

```mermaid
sequenceDiagram
    participant T1 as Task 1
    participant T2 as Task 2
    participant G as Init synchronization mechanism
    participant X as Component X
    T1->>G: Request X
    T2->>G: Request X nearly simultaneously
    G->>X: One coordinated creation
    Note over T2,G: Task 2 waits for result or receives same status
    X-->>G: Initialization complete
    G-->>T1: Return ready X
    G-->>T2: Return same ready X
```

Without a coordination mechanism, failures can occur:

- **Duplicate creation:** multiple tasks create pools, caches, or connections simultaneously, wasting resources and potentially exceeding limits.
- **Premature publication:** a task sees a reference to X before X's configuration or data is fully set up.
- **Overwriting each other:** two initializations write to the same location or shared resource.
- **Resource leaks:** an unused duplicate creation is never closed.
- **Infinite waiting:** tasks wait for the result of a failed initialization whose state was never updated.

### A Safe State Model

A lazily initialized component can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: first task claims init right
    Initializing --> Ready: preparation and checks pass
    Initializing --> Failed: initialization fails
    Failed --> Initializing: retry per policy
    Failed --> Uninitialized: controlled reset
    Ready --> [*]: closed per ownership lifecycle
```

Tasks arriving in the **Initializing** state need a clear contract: wait for the same outcome, receive a "busy" status, or take another handling path. Never let each task guess whether X is ready.

### Illustrative Pseudocode

The pseudocode below illustrates the **synchronization concept**, not syntax of any specific language:

~~~text
get_component_X():
    lock_state_X()
    loop:
        if state_X == READY:
            result = X
            unlock
            return result

        if state_X == FAILED and policy_disallows_retry:
            err = saved_error
            unlock
            throw err

        if state_X == INITIALIZING:
            wait_condition_until_state_changes()
            // wait must atomically release and reacquire lock
            continue

        if state_X == UNINITIALIZED or policy_allows_retry:
            state_X = INITIALIZING
            unlock
            break

    try:
        temp = create_and_verify_X()
        lock_state_X()
        X = temp
        state_X = READY
        unlock
        notify_waiting_tasks()
        return X
    catch err:
        close_temp_resources_if_any()
        lock_state_X()
        state_X = FAILED
        save_init_error(err)
        unlock
        notify_waiting_tasks()
        throw err
~~~

This is a conceptual sketch; real code must properly handle lock release, cancellation of waiting tasks, timeouts, exceptions, and the possibility of a task being aborted mid-initialization. The wait operation must recheck the condition under synchronization to avoid missed signals between releasing the lock and beginning to wait. **Do not hold the state lock across long I/O operations** if doing so blocks other tasks or risks deadlock. Use platform-appropriate synchronization primitives such as once/initialization gates/futures/promises. Retry policies must distinguish transient vs. deterministic errors; when retrying, only one task should be allowed to transition state to INITIALIZING.

## 9. Errors, Retries, and Consistency

Initialization can fail due to misconfiguration, insufficient permissions, out-of-memory, exhausted connections, missing files, unready dependencies, or invalid data.

| Policy | How it works | Suitable when | Risks to control |
| --- | --- | --- | --- |
| **Fail-fast, halt startup** | Do not report ready if mandatory component cannot be created | Component essential for all features | Transient dependency may stop the entire instance from coming up |
| **Failure caching** | Save failed status so subsequent calls get the same error | Deterministic errors, e.g., bad config | Fixing config will not self-recover without reset/restart |
| **Bounded retry** | Retry after backoff, with deadline and max attempts | Transient errors capable of self-recovery | Frequent retries increase load; many instances retrying together |
| **Allow degraded features** | Report ready for core, secondary features return error or fallback | Optional components | Must clearly report status to users and monitoring |
| **Reinitialize on demand** | Reset state and recreate after failure or config change | Safely recreatable resources | Possible duplicate creation, data loss, or races with active tasks |

### Questions to Answer Before Retrying

1. Is the error **transient** or **deterministic**? Missing mandatory config is not solved by infinite retries.
2. Is resource creation **idempotent**? If the first attempt created an external resource yet the response was lost, will the retry create a duplicate?
3. Who is using the old instance? Must it be closed, drained, or swapped atomically?
4. Should waiting tasks receive the same error, retry independently, or be canceled?
5. Are there limits on total time, attempt count, and increasing delay (*backoff*)?

Do not publish X as **Ready** until conditions defined in the initialization contract are complete. For multi-step initialization, handle the case where step 1 succeeds yet step 2 fails: close step 1 resources or keep a recoverable state.

## 10. Lazy Initialization Can Change Readiness Semantics

Suppose a service has two features:

- A lookup API is the core functionality, needing configuration and the primary data store.
- A report export feature needs a large library and rule set used by only some customers.

One option is eager initialization for everything. Then **ready** means both features are ready; in exchange, startup consumes more time and resources. Another option is eagerly initializing the core and lazily initializing the report generator. Then the service becomes ready sooner, though the first report waits.

| State | Lookup API | Report generator | Should the whole service report ready? |
| --- | --- | --- | --- |
| Starting up | Not ready | Uninitialized | No |
| Startup complete | Ready | Uninitialized | Possibly, if ready commits only to core API |
| First report request | Ready | Initializing | Core API can continue; report must wait or get appropriate status |
| Report generator succeeds | Ready | Ready | Yes |
| Report generator fails | Ready | Failed | Can remain ready for core if degraded-feature policy permits |

**Readiness must reflect the actual service contract.** A generic "ready" endpoint cannot simultaneously claim all features are ready while hiding uninitialized mandatory components. Per-feature detailed statuses or role-separated health checks can be used.

## 11. Applied Examples

### Example A — Configuration and Schemas

A program needs configuration to know endpoints, access permissions, and limits. Reading/validating baseline configuration should generally happen eagerly since nearly every feature depends on it. Conversely, a schema used solely by report export can be loaded when a report is requested.

**Note:** if schema configuration is mandatory for every handling path, deferring it merely delays error discovery. Decisions must rest on the dependency graph and readiness definition.

### Example B — Connection Pools

A service may create the **pool manager object** at startup, yet open physical connections only on demand or maintain a minimum number of connections. These two milestones differ: an instantiated pool does not prove usable connections exist.

If all initial requests simultaneously try to open connections, the system can create a spike. One can prepare a portion of connections (*prewarm*) and limit concurrent opens, creating the remainder on demand.

### Example C — Large Caches or Data Models

A cache can be built completely at startup if every request needs it and the data is small. For a large index or model used by only a subset of features, lazy initialization can reduce memory usage on instances not serving that feature.

Consider whether the data source changes, load time, version validation, memory limits, and how concurrent initial requests are handled.

### Example D — Plugin Features

An application supports many plugins while each deployment uses only a subset. Loading and initializing plugins on demand reduces initial overhead. However, clearly define:

- Which plugins are mandatory for the process to be ready?
- Does a failing plugin crash the whole process or disable only that feature?
- Is loading new plugins permitted while other tasks are running?
- When unloading a plugin, how is it guaranteed no task still uses its code or resources?

### Example E — Devices and Firmware

A device has many peripherals, yet certain sensors are needed only in specialized measurement modes. Core devices can initialize at boot while optional sensors turn on only when the corresponding mode activates. Note that devices may require stabilization, calibration, or power-up time; "powered on" does not automatically mean "ready to measure."

### Example F — Short-Lived or Serverless Instances

Instances created for a short execution burst must balance cold-start duration against first-invocation latency. Eagerly initializing everything lengthens cold start; lazy initialization shifts cost to the first invocation. Prewarming or keeping instances alive can lower latency at the cost of resources and managing state across invocations.

## 12. Choosing a Strategy Using Operational Questions

Before deciding, evaluate:

| Question | Favors eager initialization | Favors lazy initialization |
| --- | --- | --- |
| Is the component needed by nearly every request? | Yes | No |
| Does first use have strict latency limits? | Yes | Maybe not, or can prewarm |
| Is initialization cost high with few users? | Less suitable | Suitable |
| Must errors be caught before receiving traffic? | Suitable | Needs separate checks or proactive warm-up |
| Are startup memory/CPU constrained? | Can create pressure | Can reduce initial pressure |
| Can multiple tasks call concurrently? | Pre-preparing reduces initial contention | Needs sync design and result sharing |
| Might external dependencies be unready? | May need startup retry or fail | Can defer, though errors hit at usage time |

A frequently effective strategy is **hybrid**:

1. Eagerly initialize configuration, validation, core components, and resources needed by every request.
2. Lazily initialize optional features, large structures, or rarely used dependencies.
3. Prewarm components with high first-use cost that are expected to be used soon, on a schedule or by load.
4. Clearly define *ready* state, per-feature states, and error reporting.
5. Measure startup and first-use latency to confirm decisions with data.

### Pre-Production Checklist

- [ ] Classified which components are mandatory, optional, and replaceable.
- [ ] Defined "initialized" state via verifiable conditions.
- [ ] Decided whether costs belong in startup, first use, or prewarm phase.
- [ ] Ensured multiple concurrent tasks do not duplicate creation or read incomplete state.
- [ ] Established error, retry, timeout, and reset policies.
- [ ] Specified who closes resources and when.
- [ ] Measured p50/p95/p99 of startup and first use under realistic load.
- [ ] Verified whether an optional feature failing affects core readiness.

## 13. Self-Check Exercises

**Question 1.** A service has a rarely used data compression feature. If the compressor is initialized right at startup, what costs might be paid?

**Answer hint:** Startup time, memory, data/lookup tables, and auxiliary resources, even if the feature is never called. If compression is optional, lazy initialization may fit better.

**Question 2.** A component has been allocated yet has not read config or connected to an external service. Can it be declared ready?

**Answer hint:** Only if the component's contract does not require those steps. If a connection is needed for use, allocating the object alone is insufficient.

**Question 3.** Two tasks concurrently access a lazy component. Why might a simple "initialized" boolean flag be insufficient?

**Answer hint:** Both tasks may see the flag as false and both initialize; another task may see the flag as true before data is fully published. Synchronization and safe state publication rules are required.

**Question 4.** A module has been loaded successfully. Does that guarantee the module's connections, caches, and data structures are ready?

**Answer hint:** No. Lazy loading refers only to load timing; initializing internal resources may be a separate step.

**Question 5.** If a deterministic configuration error occurs during the first lazy initialization, should it retry continuously?

**Answer hint:** No. Distinguish deterministic errors from transient errors, cache the root cause, and apply appropriate retry/reset policies.

**Question 6.** A service reports ready when the core is ready while an optional feature is uninitialized. Is that wrong?

**Answer hint:** Not necessarily. Readiness criteria must state the committed scope clearly. Optional features need separate state and error reporting when first requested.

**Question 7.** If first use is slow while subsequent uses are fast, what more should be measured to pinpoint the cause?

**Answer hint:** Separately measure initialization time, business processing time, wait time, load/connection counts, and compare latency percentiles before/after warm-up.

## 14. Takeaways

**Eager initialization** shifts preparation cost to before a component is requested; **lazy initialization** shifts that cost to first demand. This choice simultaneously affects startup, first-use latency, resources, readiness, error-detection timing, and coordination across tasks. Lazy initialization requires state management and coordination under concurrent access; eager initialization requires controlling costs and avoiding preparing things never used.

In the runtime of programs and software in general, a design often combines both: **prepare core components early, defer optional parts, and proactively prewarm where first-use latency is unacceptable**. The final decision must rest on the usage contract, dependency graph, and operational measurements.
