# Initialization Order, Circular Dependencies, and Errors Before Application Entry

> **Chapter:** Startup  
> **Scope:** Runtime of programs and software in general, independent of any programming language. This lesson focuses on determining component preparation order, detecting and resolving circular dependencies, and isolating errors that prevent a program from transferring control to the application code entry point.

## 1. Why Does Initialization Order Matter?

An application is usually composed of many components: configuration, loggers, memory allocators, libraries, modules, data connections, request handlers, schedulers, or background services. Each component may require several other components to exist and be ready before it can operate.

For example, a report-processing service needs configuration to know where data is stored; the data connection needs endpoint and credential configuration; the request listener should accept work only once the report processor is ready. If initialized in the wrong order, the program may:

- Read a service before that service has been set up.
- Observe an object or module that is only partially initialized.
- Wait indefinitely because two components are waiting on each other.
- Create resources and then fail at the next step without proper reclamation.
- Report an error before the application entry point is invoked, causing operators to mistake a startup failure for a business-logic bug.

Initialization is a problem of **dependencies and orchestration**. We need to know which component needs which, which preconditions must be met, who owns lifecycles, and how to handle step failures.

After this lesson, you should be able to:

1. Model initialization dependencies as a graph and determine a valid ordering.
2. Distinguish initialization-time dependencies, runtime dependencies, and optional dependencies.
3. Identify direct cycles, indirect cycles, and wait-for cycles during initialization.
4. Choose appropriate resolutions: architectural refactoring, phase splitting, deferral, or coordinating through an intermediary.
5. Analyze pre-entry errors using state milestones, logs, error codes, and dependency graphs.

## 2. Foundational Concepts

| Concept | Meaning | Practical question |
|---|---|---|
| **Component** | A unit with defined responsibilities and lifecycle | What capability does this component provide? |
| **Initialization** | Preparing state and resources so a component can operate | What must hold true before the component is used? |
| **Dependency** | Relationship where one component needs capability or state from another | Who needs whom, and at which phase? |
| **Dependency graph** | Model of components and dependency relationships | Does a valid initialization order exist? |
| **Cycle** | A chain of dependency relationships returning to the starting component | Does any component wait for itself through another component? |
| **Partial initialization** | A component has begun building state yet has not met readiness conditions | Who can observe the incomplete state? |
| **Startup orchestration** | Mechanism deciding which step runs when and how outcomes are handled | Who manages order, timeouts, and errors? |
| **Application entry point** | Point called by runtime/framework to begin application logic per contract | Which conditions must finish before calling it? |
| **Readiness** | State meeting conditions to accept work | Is the component actually able to serve? |

A dependency can be a **data**, **service**, **module**, **resource**, **permission**, **event-order**, or **environment-capability** dependency. Not every dependency is a direct function call.

### Initialization Dependencies vs. Runtime Dependencies

- **Initialization dependency:** B cannot finish preparation if A has not completed a certain condition. Example: a request listener needs port config before opening a socket.
- **Runtime dependency:** B needs A only when a specific operation executes. Example: a handler branch calls a currency conversion service only when a foreign-currency transaction occurs.
- **Optional dependency:** B can operate in reduced-capability mode if A is absent. Example: without a recommendation service, recommendations are disabled while core functionality continues serving.

A component may need no dependency to initialize yet need it at runtime; or it may need configuration at initialization time without accessing that configuration on every subsequent operation.

## 3. Modeling Order with a Dependency Graph

Treat each component as a node. If B requires A to be ready before B initializes, represent the relationship as **A → B**: A must be prepared before B.

~~~mermaid
flowchart TD
    CFG["Configuration"] --> LOG["Logging"]
    CFG --> DB["Data connection"]
    LOG --> REPORT["Report processor"]
    DB --> REPORT
    REPORT --> API["Request listener"]
    CFG --> API
~~~

In this graph:

- Configuration is an input condition for logging and the data connection.
- The report processor needs both logging and the data connection.
- The request listener needs configuration and the report processor.

A valid ordering could be:

~~~text
1. Configuration
2. Logging
3. Data connection
4. Report processor
5. Request listener
~~~

Logging and the data connection are independent of each other in this graph, so they can initialize in parallel if their initializations are concurrency-safe and shared resources are ready.

### 3.1. Directed Acyclic Graph (DAG)

If a dependency graph has no cycles, it is a **DAG** (directed acyclic graph). A DAG has at least one linear order satisfying all dependency relationships. That order is called a **topological order**.

This does not mean there is only one correct order. If two components do not depend on one another, they can swap positions or initialize concurrently.

### 3.2. How to Find a Valid Order

A common algorithm is **Kahn's algorithm**:

1. Count each node's unresolved incoming dependencies (in-degree along direction A → B).
2. Enqueue all nodes with count 0.
3. Dequeue a node and append it to the initialization order.
4. Inspect nodes depending on the just-processed node; decrement their counts.
5. Whenever a node's count reaches 0, enqueue it.
6. Repeat until the queue is empty.
7. If unprocessed nodes remain, the remainder contains at least one cycle or an improperly modeled dependency.

Pseudocode:

~~~text
INITIALIZATION_ORDER(graph):
    for each node v:
        remaining[v] = number of dependencies to complete for v

    queue = all nodes with remaining[v] = 0
    result = []

    while queue is not empty:
        a = dequeue(queue)
        append a to result

        for each node b depending on a:
            remaining[b] = remaining[b] - 1
            if remaining[b] == 0:
                append b to queue

    if length(result) < total nodes:
        report "cycle or unresolved dependencies exist"

    return result
~~~

With a suitable graph representation, the algorithm runs in linear time in nodes and edges, commonly written **O(V + E)**. This is the cost of finding the ordering, not the actual duration of initializing services.

### 3.3. Static Ordering vs. Dynamic Conditions

Not all dependencies are known ahead of running. For example:

- Configuration may dictate which optional modules get loaded.
- A plugin may be discovered from a deployment directory.
- An external service may only be resolved via service discovery.
- A component may become ready after several connection attempts.

For dynamic dependencies, the runtime can build or update the graph at runtime. In doing so, clearly define **when the graph is finalized**, how new dependencies are handled, and constraints prohibiting changes after readiness is reached.

## 4. Classifying Dependencies to Choose Initialization Strategy

Not every edge in the graph carries the same meaning. Lumping every relationship into "required beforehand" without classification easily creates overly rigid ordering or unnecessary dependency cycles.

| Dependency type | Description | Example | Handling |
|---|---|---|---|
| **Mandatory and early** | Needed before the component initializes | Allocator needed before object-creating services | Include in initialization graph |
| **Mandatory on use** | Needed only for a specific operation | Report export module needed when user requests export | Load/check on use, or pre-prepare if SLA requires |
| **Optional** | Can be absent while core features keep running | Recommendation or secondary stats service | Conditional init; publish degraded capability |
| **Deferrable (lazy)** | Not needed for initial readiness phase | Rarely used module | Initialize on first access; handle errors at call site |
| **Event-ordered** | Needs an event or state before continuing | Receiving configuration-loaded signal | Coordinate via state/events with timeout |
| **External** | Depends on systems outside the process | Databases, network services, devices | Check reachability, timeout, bounded retries |

### Eager vs. Lazy Initialization

**Eager initialization** prepares components early, usually during startup. The benefit is catching errors early and keeping the first handling path more stable; the cost is increased startup time and initial resource usage.

**Lazy initialization** prepares components only when demand arrives. The benefit is spending no resources on unused features; in exchange, first use can be slow and initialization errors surface later during serving.

~~~mermaid
flowchart TD
    A["Application starts"] --> B{"Strategy"}
    B -->|Eager| C["Initialize component immediately"]
    C --> D["Verify success before readiness"]
    B -->|Lazy| E["Register creation mechanism"]
    E --> F["App reaches readiness if component is optional"]
    F --> G["First request needs component"]
    G --> H["Create and verify component"]
    D --> I["Process work"]
    H --> I
~~~

Lazy does not mean ignoring dependencies. It **shifts when the dependency is satisfied** from startup time to usage time. If the component is mandatory for every request, lazy initialization may simply turn a startup error into a first-request error.

## 5. Circular Dependencies: Identifying and Understanding Causes

### 5.1. Direct Cycle

A component depends directly on itself:

~~~mermaid
flowchart LR
    A["Component A"] --> A
~~~

Example: a configuration manager's initialization function calls the same initialization operation before marking completion. Without tracking "initializing" state, it can recurse infinitely or wait on itself.

### 5.2. Indirect Cycle

A dependency chain loops back to the starting component:

~~~mermaid
flowchart LR
    A["A: configuration"] --> B["B: logger"]
    B --> C["C: notification service"]
    C --> A
~~~

Example:

- A needs B to log/record info.
- B needs C to send notifications on errors.
- C needs A to read endpoint configuration.

No component can finish if each waits for the next to finish initializing. This is a **cycle in the graph**, even though each individual call seems reasonable.

### 5.3. Service Dependency Cycles During Initialization

Cycles do not necessarily stem from module imports. They can arise among services:

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    A->>B: Wait for B ready
    B->>A: Wait for A ready
    Note over A,B: Neither can complete
~~~

Two services may have opened connections yet still never reach ready because each waits for the other to publish readiness. This is a **state wait cycle**, not necessarily a module reference cycle.

### 5.4. Lock Cycles and Deadlocks

Another pattern is two components acquiring locks in opposite orders:

- A holds lock L1 and waits for L2.
- B holds lock L2 and waits for L1.

No initialization call directly loops back, yet neither task can make progress. This is deadlock at the synchronization/resource level. When analyzing startup, distinguish:

1. **Dependency cycle:** dependency relationships among components form a cycle.
2. **Wait-for cycle:** tasks are waiting on each other's resources or state.
3. **Call recursion:** repeated calls circling back to the same execution path.

They can appear together, yet detection and remediation differ.

## 6. What Happens When Initializing Across a Cycle?

Suppose the system permits A and B to reference each other, and each component is marked complete after its initializer returns.

~~~text
Initialize A
  -> needs B
       -> initialize B
            -> needs A
                 -> A is initializing, not yet complete
~~~

Depending on the mechanism, outcomes can include:

- **Infinite recursion:** A triggers initializing A again and keeps looping.
- **Deadlock:** A waits for B to complete; B waits for A to complete.
- **Observing partial state:** B receives a reference to A, yet some of A's fields/services are not ready.
- **Cycle-detection error:** the runtime or module manager rejects circular dependencies.
- **Order-dependent behavior:** the program works under one initialization order yet fails under another.

### 6.1. "Initializing" State Must Be Distinguished

A component should have explicit lifecycle states, for example:

~~~text
UNINITIALIZED
    -> INITIALIZING
    -> READY
    -> FAILED
    -> STOPPING
    -> STOPPED
~~~

If a component is requested while in **INITIALIZING**, the system must have a concrete policy:

- Report a cycle error.
- Return a handle/proxy allowing only certain safe operations.
- Allow holding a reference while forbidding service calls until ready.
- Use a registration phase first, then complete wiring later.

Without a clear policy, partial references easily turn into hard-to-reproduce bugs.

### 6.2. Module Cycles and Service Cycles Are Not the Same

| Module dependency cycle | Service dependency cycle |
|---|---|
| Relationship among modules/packages/code-loading units | Relationship among components actively providing capabilities |
| Can occur during import resolution, symbols, or module init | Can occur while waiting for connections, readiness, or responses |
| Usually detected via load/link or import graphs | Requires inspecting service graphs, status logs, and wait-for graphs |
| Can be resolved by splitting modules or reversing dependencies | Can be resolved by decoupling protocols, removing circular waits, or using external coordination |

A module may have no import cycle yet two services inside still wait on each other. Conversely, import cycles may be permitted by a system if they merely share declarations without accessing partially initialized state. Examine **actual semantics**, not just module names.

## 7. Detecting Cycles Before Execution

### 7.1. Graph Verification

If the dependency list is known beforehand, validate the graph before starting initialization. A topological sort failing to process all nodes signals a cycle or unresolved dependency edge.

Another method is three-state DFS:

- **WHITE:** unvisited.
- **GRAY:** currently on the active traversal path.
- **BLACK:** finished traversing.

If DFS encounters a GRAY node, there is a back-edge to a node on the current path; that proves a cycle exists.

~~~text
DFS(v):
    mark v = GRAY

    for each dependency u of v:
        if u is GRAY:
            record_cycle(v, u)
        if u is WHITE:
            DFS(u)

    mark v = BLACK
~~~

From back-edges, tooling can construct an explanatory chain such as **A → B → C → A** instead of merely reporting "cannot initialize."

### 7.2. Static Checks Have Limits

Not every dependency is known in advance. A service might discover plugins at runtime, read config from external systems, or pick backends by environment. Therefore:

- Static analysis detects cycles among known dependencies.
- Runtime checks detect newly added edges and actual cycles.
- Tracking wait states detects deadlocks invisible in module graphs.

A good report should indicate **the scope of the verified graph** and dynamic dependencies not yet confirmed.

### 7.3. Recording Dependencies During Initialization

Whenever a component requests another during initialization, an event can be recorded:

~~~text
component=A
phase=INITIALIZING
requires=B
reason=configuration-provider
timestamp=...
~~~

From these events, the system can reconstruct the actual graph and identify:

- Which component is waiting for whom.
- Which component has remained in INITIALIZING for too long.
- In which run a cycle appeared.
- Which dependency appears only under a specific configuration.

Do not record config secrets, tokens, or sensitive data in diagnostic events.

## 8. How to Break or Redesign Circular Dependencies

No single technique solves every cycle. First ask: **Do the two components truly need each other at the exact same phase?** Many cycles arise merely because responsibilities are misplaced or initialization happens too early.

### 8.1. Extract Shared Capabilities into a Third Component

If A needs part of B and B needs part of A, both may depend on the same underlying capability. Extract that capability into C:

~~~mermaid
flowchart LR
    subgraph Before["Before"]
        A1["A"] --> B1["B"]
        B1 --> A1
    end
    subgraph After["After"]
        A2["A"] --> C["C: shared capability"]
        B2["B"] --> C
    end
~~~

For example, if the logger needs configuration while the configuration service uses the logger to report errors, create an independent minimal bootstrap error channel or a baseline logging interface that does not depend on full configuration. Once config is ready, the logger can switch to full configuration.

### 8.2. Invert Dependency via Interfaces or Events

Instead of A directly creating and waiting for B, A can expose an interface that B registers with later. Or A emits a "ready" event while B reacts upon receiving it.

This reduces direct coupling, yet requires specifying:

- Who owns the interface and registration lifecycle?
- What if the event fires before B registers?
- Are events buffered for replay?
- If B fails initialization, can A continue?

Event-driven design does not automatically eliminate cycles; two components can still wait for each other's events. Inspect states and wait conditions.

### 8.3. Split into Two Phases: Register First, Activate Later

Some systems need two components to know about each other without calling each other immediately upon construction:

1. **Registration phase:** create objects/handles and register references, without calling dependent functions.
2. **Activation phase:** once all required references are wired, allow invoking services.

~~~mermaid
flowchart TD
    A["Create component A"] --> B["Register A reference"]
    C["Create component B"] --> D["Register B reference"]
    B --> E["Verify references"]
    D --> E
    E --> F["Activate A and B"]
    F --> G["Allow processing work"]
~~~

This is the two-phase model. It is safe only if **no business calls occur before the activation phase** and the system knows how to handle one component failing to complete.

### 8.4. Defer Dependencies Using a Provider/Factory

A can hold an object providing the ability to retrieve B when needed, instead of creating B during A's initialization. This breaks the initialization dependency if A does not need B to become ready.

However, a provider only defers creation time. If A invokes the provider inside its initializer and B needs A, the cycle still occurs. If B is mandatory for every operation, failures may simply surface on the first request.

### 8.5. Move Orchestration Outside the Components

Instead of A and B initializing each other, a startup coordinator can construct them in order:

~~~text
coordinator:
    create A in unactivated state
    create B in unactivated state
    wire required references
    verify dependencies
    activate A
    activate B
    publish readiness
~~~

A coordinator clarifies responsibilities and order. Yet it should not become a massive component knowing every internal detail; each component must still publish its initialization contract, readiness criteria, and shutdown procedure.

### 8.6. Controlled Circular References

Some models allow circular references, such as two data structures with bidirectional links or mutually referencing type declarations. This differs from **simultaneously initializing two services that need each other immediately**.

Circular references can be safe if:

- Initial structure creation does not require cross-calls.
- Required fields are populated before the object is published.
- Clear rules exist for partial state.
- Operations are invoked only after the activation phase finishes.

Evaluate cycles by **timing and interaction type**, not merely by the presence of a cycle edge.

## 9. Parallel Initialization and Synchronization

Independent branches can run concurrently to reduce startup time. However, parallel execution introduces synchronization and aggregate error-handling issues.

### 9.1. Conditions for Parallel Execution

- No ordering dependency between the two branches.
- Shared state is already prepared and accessed safely.
- Underlying resources suffice for the degree of concurrency.
- Each branch has a timeout/deadline and outcome reporting.
- Rules exist when one branch fails: cancel remaining branches, continue in degraded mode, or roll back.

### 9.2. Barriers and Result Aggregation

A **barrier** can require all mandatory components to finish before moving to the next phase:

~~~mermaid
flowchart TD
    A["Configuration ready"] --> B["Initialize logging"]
    A --> C["Initialize data"]
    A --> D["Initialize cache"]
    B --> E{"Barrier: mandatory branches done?"}
    C --> E
    D --> E
    E -->|Yes| F["Activate processor"]
    E -->|No / error| G["Handle failure or degraded mode"]
~~~

If an optional branch fails, the barrier need not block the entire application. Classify mandatory vs. optional dependencies before defining completion criteria.

### 9.3. Deadlocks and Lock Ordering

During concurrent initialization, two branches might acquire locks in different orders. A common rule is **enforcing a global lock-acquisition order** so every path follows the same order. Another option is narrowing lock scope or avoiding calling external code while holding locks.

Do not hold a global initialization lock while waiting on network or external services. Doing so can cause one slow or hung call to block every other initialization branch.

## 10. Errors Before the Application Entry Point

### 10.1. Classifying Errors by Phase

| Phase | Examples | Indicators |
|---|---|---|
| **Launch/context** | Wrong arguments, missing permissions, invalid environment | Host/orchestrator refuses to create session |
| **Loading** | Bad format, unreadable code image, missing module | Loader reports error before runtime entry |
| **Linking/binding** | Missing symbol, version or convention mismatch | Resolve/link failure before app code |
| **Runtime bootstrap** | Cannot create memory regions, scheduler, or baseline mechanisms | Runtime entry started yet bootstrap incomplete |
| **Dependency initialization** | Components need or wait on each other, or remain unready | Graph still has unfinished nodes; INITIALIZING persists |
| **Application initialization** | Bad config, mandatory connection failed | App init code ran yet entry/handlers unpublished |
| **Handoff/entry contract** | Bad args, callback error, or handoff precondition failure | Runtime calls entry yet app fails to continue per contract |

An error before the application entry point is not necessarily an error before any code runs. The loader, runtime, or module initializers may have executed many instructions. The phrase **before application entry** simply indicates that the contracted starting point of application logic has not been invoked or completed handoff.

### 10.2. Fail Fast vs. Continue with Degraded Capability?

| Error type | Usually appropriate handling | Reason |
|---|---|---|
| Invalid artifact format/incompatibility | Fail fast | No safe basis to continue |
| Missing mandatory dependency | Stop initialization or bounded wait if recoverable | Core functionality cannot work properly |
| Missing optional dependency | Can continue in degraded state | Only non-essential capability affected |
| Invalid configuration error | Fail fast with clear message | Retrying will not fix bad config data |
| External service temporarily unresponsive | Bounded retry, backoff, and deadline | May recover, yet must not wait forever |
| Resource limit exceeded | Stop or scale down usage per policy | Immediate retry may deplete resources further |

### 10.3. Propagating Errors Across Layers

When component B depends on A, A's initialization error must propagate to whoever orchestrates B. A useful error report should include:

- Failed component and phase.
- Direct dependency being awaited.
- Root cause and wrapping error if any.
- Start timestamp, wait duration, attempt count.
- State of created resources and cleanup actions.
- Final decision: retry, degraded, abort, or fail.

Do not merely report "B failed to initialize" if the true cause is "A could not read config." Preserving the causal chain keeps operators from fixing the wrong layer.

## 11. Retries, Timeouts, Rollback, and Atomicity

Initialization can produce side effects. If it fails midway, the system must know what completed and which resources need reclamation.

### 11.1. Classified Retries

A retry policy should define:

1. **Which error types are retryable?** Network timeouts may be transient; bad configuration usually is not.
2. **Maximum attempts?** Prevent infinite loops.
3. **Wait intervals?** Backoff reduces pressure on a struggling service.
4. **Overall deadline?** One step must not consume unbounded startup time.
5. **Stop conditions?** When a shutdown signal arrives or the session is canceled.

Example:

~~~text
try connecting up to 4 times
  if succeeded:
      mark dependency READY
      continue
  if error is non-retryable:
      report root error and stop
  if attempts remain:
      wait per backoff, without exceeding deadline

if attempts exhausted:
    report mandatory dependency unavailable
~~~

Numbers in the example are illustrative. Real values must derive from SLAs, external service characteristics, and startup deadlines.

### 11.2. Rollback and Cleanup

If the third initialization step fails after the first two created resources, reclaim in reverse order:

~~~text
initialize A succeeded
initialize B succeeded
initialize C failed

close B
close A
report C as initial cause
~~~

Reverse order typically fits when B depends on A: B must close before A is reclaimed. However, cleanup itself can fail or cannot undo every side effect.

### 11.3. Undoing Is Not Always Absolute

An operation like creating an external resource, sending a message, or updating data may already have been observed by another system. You cannot simply erase an already-sent event. In such cases, use:

- **Compensation:** perform a semantically meaningful compensating action.
- **Idempotency key:** identify the execution attempt to prevent duplicate side effects on retry.
- **Ownership:** specify which component is responsible for closing/reverting.
- **Durable state:** record progress if recovery is needed after process termination.

### 11.4. Failure Atomicity

An initialization phase has **published-state atomicity** if the component is considered ready only after all mandatory conditions finish. During preparation, partial state must not be exposed to other callers unless allowed by contract.

Not all external side effects can be atomic. However, one can design so **incomplete objects/services are never published** and clear compensation/cleanup procedures run upon failure.

## 12. Observing and Diagnosing the Initialization Chain

### 12.1. Every Step Needs Status and Timestamps

A useful initialization record may include:

| Field | Purpose |
|---|---|
| `run/session ID` | Group events belonging to one launch |
| `component` | Identify the component |
| `phase` | `loading`, `initializing`, `activating`, `ready`, or `stopping` |
| `dependency` | Dependency being awaited, if any |
| `state` | `pending`, `initializing`, `ready`, `failed`, or `skipped` |
| `started_at/duration` | Locate slow or long-waiting steps |
| `attempt` | Track retries |
| `error_code/cause` | Preserve root cause |

Debug-level detail need not always be logged in production. Ensure key events like start, completion, failure, and readiness transitions correlate under the same run/session ID.

### 12.2. Reading a Timeline

~~~text
09:00:00.000 startup requested
09:00:00.010 configuration READY
09:00:00.015 logger INITIALIZING
09:00:00.020 logger waits for notification-service
09:00:00.021 notification-service INITIALIZING
09:00:00.022 notification-service waits for configuration
09:00:05.000 startup deadline exceeded
~~~

This timeline suggests a cycle **configuration → logger → notification-service → configuration** or an equivalent state dependency. Yet verify exact edge direction and confirm "waits for" means waiting for initialization completion rather than merely registering a reference.

### 12.3. Distinguishing Slow Initialization from Deadlock

| Indicator | Slow initialization | Deadlock/wait cycle |
|---|---|---|
| Status | Steps are making progress | Steps remain stuck in waiting state |
| Logs | Completion events or advancing retries appear | Repeated waiting statuses, no transitions |
| CPU | May be using CPU or waiting on I/O | May be low, though not a sole criterion |
| Wait graph | Has a progress path toward required condition | Has a wait or lock cycle |
| Experiment | Increasing timeout may help if dependency is genuinely slow | Increasing timeout usually only delays failure |

Do not conclude deadlock merely because a step takes a long time. Inspect the wait graph, lock states, deadlines, and actual progress.

### 12.4. Measuring Startup Duration

~~~text
T_startup =
    T_context
  + T_load_and_link
  + T_runtime_bootstrap
  + T_application_initialization
  + T_readiness
~~~

This is a phase-based breakdown; steps may run in parallel, so total wall time does not necessarily equal the sum of individual branches. With parallel initialization, a phase's duration is typically governed by the slowest mandatory branch and synchronization overhead.

Measure:

- Time from launch request to runtime entry.
- Bootstrap duration.
- Each component's initialization duration.
- Dependency wait duration and retry counts.
- Time from application entry to readiness.
- Number of resources created and still alive after startup.

## 13. Real-World Scenario: Dependency Cycle Between Logging and Configuration

A service needs to log during startup. The logger reads output configuration from the Configuration Service. When the Configuration Service encounters an error, it also calls the logger to record the cause.

~~~mermaid
flowchart TD
    A["Initialize Logger"] --> B["Wait for Configuration Service"]
    B --> C["Initialize Configuration Service"]
    C --> D["Config error encountered"]
    D --> E["Call Logger to write error"]
    E --> A
~~~

### Analysis Approach

1. **Identify timing:** error occurs during startup, before application entry.
2. **Record relationships:** logger needs configuration; configuration needs logger to report errors.
3. **Distinguish needs:** Configuration Service needs the ability to emit error info, yet may not need the full logger with configured outputs/formats.
4. **Separate responsibilities:** create an independent minimal bootstrap diagnostic channel, or let the logger use safe defaults during the early phase.
5. **Activate in phases:** once config is valid, switch the logger to full configuration.
6. **Test failure path:** deliberately provide invalid config to confirm the root error is recorded without triggering a call cycle.

### A Phase-Separated Design

~~~mermaid
flowchart TD
    A["Bootstrap diagnostic: minimal output"] --> B["Read and validate configuration"]
    B --> C{"Config valid?"}
    C -->|No| D["Log error via bootstrap channel and halt"]
    C -->|Yes| E["Finalize logger per configuration"]
    E --> F["Initialize remaining services"]
    F --> G["Application entry"]
~~~

The bootstrap channel might simply write minimal info to `stderr`, console, a memory buffer, or another baseline mechanism depending on the environment. It need not replace the full logger; the goal is breaking the circular dependency and ensuring early errors remain observable.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Sorting by module name is enough." | Order must rest on required relationships, not alphabetical or file ordering. |
| "If a circular dependency exists, the program definitely cannot run." | Some reference cycles can be safe if cross-calls are unneeded during init; examine semantics and timing. |
| "Lazy initialization solves every cycle." | Lazy only defers creation time; cycles still surface if called before dependencies are ready. |
| "Parallel initialization always reduces time." | Resource contention, synchronization, and locks can increase total time or cause deadlocks. |
| "Once runtime bootstrap finishes, app entry has already run." | Application services may still need initialization and handoff completion. |
| "Process exists means the app is ready." | The process may still be loading, waiting on dependencies, or failing in application init. |
| "Retry is the universal fix for startup errors." | Distinguish transient, configuration, permission, and design errors. |
| "Cleanup can undo everything." | External side effects may require compensation or dedicated recovery mechanisms. |
| "Static graphs catch every deadlock." | Dynamic dependencies and wait-for cycles require runtime observation. |
| "The last error message is the root cause." | The final error may merely be a consequence of an earlier failed dependency. |

## 15. Practice Exercises

### Exercise 1 — Find Initialization Order

An application has the components:

- A: configuration.
- B: logger, needs A.
- C: data connection, needs A.
- D: business processor, needs B and C.
- E: HTTP listener, needs D.
- F: optional cache, needs A yet not mandatory for readiness.

Tasks:

1. Draw the dependency graph where A → B means B needs A.
2. Provide a topological order for the mandatory components.
3. Identify which components can initialize in parallel.
4. Describe readiness when F fails.

**Guided answer:** One ordering is A → (B and C) → D → E. F can run in parallel with B/C or be deferred; if F is truly optional, F's failure need not block readiness, though the application should publish degraded cache capability.

### Exercise 2 — Detect a Circular Dependency

Given relationships:

~~~text
A needs B
B needs C
C needs A
D needs A
~~~

1. Write the cycle.
2. Which component sits outside the cycle yet is still affected?
3. Why might simply removing edge C → A not be a sound architectural fix?
4. Propose extracting a shared capability or converting a relationship to events.

**Guided answer:** Cycle A → B → C → A; D depends on A so it cannot finish if A is unready. Removing an edge breaks the cycle graphically, yet you must verify functionality remains intact and that the relationship is replaced with an explicit contract.

### Exercise 3 — Distinguish Cycles and Deadlocks

Two components A and B do not directly reference each other in the module graph. During parallel initialization, A holds lock L1 then waits for L2; B holds lock L2 then waits for L1.

- Is this a module dependency cycle?
- What kind of cycle is this?
- Propose two ways to reduce the risk.

**Guided answer:** Not necessarily a module dependency cycle; this is a wait-for cycle/deadlock. Standardize lock acquisition order, narrow lock scope, or avoid holding locks while waiting on external operations.

### Exercise 4 — Classify Errors Before Application Entry

A service has the log:

~~~text
loader: image loaded
runtime: bootstrap complete
startup: configuration validated
startup: data service connection pending
startup: timeout waiting for data service
startup: application entry not invoked
~~~

Determine:

1. Which phases completed?
2. Which phase failed?
3. Is there evidence that application code ran?
4. Which conditions should be checked before retrying?

**Guided answer:** Loader, runtime bootstrap, and configuration validation completed. Application initialization failed on the data dependency. The log explicitly states entry was not invoked, so there is no evidence application logic started. Check endpoint, permissions, service state, deadline, and whether the error is transient.

### Exercise 5 — Design Retry and Rollback Policy

A startup coordinator initializes A, B, C in order; A and B create external resources, while C fails due to misconfiguration. Describe:

- Should C be retried? Why?
- In what order should B and A be cleaned up?
- If B cannot undo an outgoing message already sent, what mechanism is needed?
- How should the system report readiness status?

**Guided answer:** Misconfiguration generally should not retry indefinitely; fix configuration. If B depends on A, close B before A. Already-emitted side effects may need compensation/idempotency rather than absolute rollback. Readiness must be false or startup failed until mandatory conditions are met.

## 16. Design and Investigation Checklist for Initialization

When designing or operating a runtime/software system, verify:

1. **Have components and dependencies been listed?** Distinguish init-time, runtime, and optional dependencies.
2. **Is the graph acyclic?** Does a valid topological order exist?
3. **Are there dynamic dependencies?** When is the graph finalized, and who verifies it?
4. **Do components have clear lifecycle states?** Does INITIALIZING differ from READY?
5. **Is partial state published?** Who may access when initialization is incomplete?
6. **Is parallel initialization safe?** Are locks, shared resources, barriers, and aggregate errors defined?
7. **Does eager/lazy match the SLA?** Are errors unexpectedly pushed onto the first request?
8. **Are retries bounded?** Are error types, backoff, deadline, and cancellation conditions clear?
9. **Is rollback/cleanup ordered?** How are irreversible side effects handled?
10. **When is application entry invoked?** Are the handoff contract and readiness verifiable?
11. **Are traces sufficient to investigate?** Are run ID, component, dependency, phase, timing, and root cause recorded?
12. **Have failure paths been tested?** Bad config, missing dependencies, timeouts, cycles, and mid-startup shutdown?

Valid initialization ordering starts with accurately describing **who needs whom and when**. Circular dependencies usually signal that components carry misplaced responsibilities or initialize too early. Once the graph, lifecycle states, handoff contract, and error propagation are clear, the runtime can start up under control and transfer control to application code only when necessary conditions are genuinely ready.
