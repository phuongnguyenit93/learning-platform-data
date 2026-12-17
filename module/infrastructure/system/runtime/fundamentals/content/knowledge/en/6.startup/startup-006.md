# Initializing Global Data, Libraries, and Dependent Components

## 1. Why Does a Program Need an Initialization Phase?

When a program starts running, loading the executable file and placing the first thread onto the CPU **does not mean every component is ready to work**. Global data may need initial values; libraries need to prepare internal state; memory allocators, loggers, configuration, connections, and background services must be set up. A component may only function properly after the components it uses have been initialized.

This lesson belongs to the **Startup** chapter of the **RUNTIME_FUNDAMENTALS** module, focusing on the **runtime of programs and software in general, independent of any programming language**. Therefore, we examine initialization as a general software mechanism: preparing data and services, organizing dependency relationships, determining readiness order, handling failures, and managing lifecycles. Languages and operating systems may provide different syntax or hooks, yet the foundational issues remain.

A program may pass through these milestones:

1. The operating system creates the process or corresponding execution environment.
2. The loader maps the image and loads required libraries.
3. The runtime establishes foundational services.
4. Global data and dependent components are initialized.
5. The application completes startup and transitions to a ready state to serve work.

This is a **conceptual model**. Several steps may interleave and be performed by the loader, runtime, libraries, or application code; there is no single fixed order applying across all platforms.

| Term | Meaning in this lesson |
|---|---|
| **Initialization** | Transitioning data or a component from an initial state into a valid usable state |
| **Global data** | Data with broad access scope or lifetime tied to the process/module, beyond a single function call |
| **Library** | A collection of code and data reused by the application or other components |
| **Dependency** | A component that must exist or be ready before another component functions properly |
| **Eager initialization** | Initializing early, typically during startup or component loading |
| **Lazy initialization** | Initializing only when the component is first used or when a specific condition occurs |
| **Shutdown/finalization** | Releasing or closing resources and performing end-of-lifecycle work |

## 2. How Is Global Data Prepared?

### 2.1. Long-Lived Data

In a program, not all data is created fresh on every function call. Some data must persist across most or all of the process/module lifetime, for example:

- Default configuration or loaded configuration.
- Lookup tables, constants, metadata, and routing lists.
- Counters, application caches, or shared state.
- Library managers, plugin registries, or loggers.
- Runtime structures such as type management tables, allocators, or garbage collector state if used by the system.

**Global** typically describes access scope or declaration style; **static storage duration** describes the lifetime of a data region in some programming models. The two terms are related but not identical across all systems. Data can be managed by a module or singleton without truly being a global variable accessible everywhere.

### 2.2. Forms of Initial Values

A conceptual classification:

| Data form | Common preparation method | Examples |
|---|---|---|
| **Constants/build-time known values** | Values may be pre-written in the image or read-only data region | Constant tables, default message strings |
| **Data needing zero/default initialization** | Loader or runtime ensures memory has initial values per conventions | Zeroed counters, initial status flags |
| **Data needing runtime computation** | Initialization code reads config, computes values, or builds structures | Index tables built from data, manager objects |
| **Environment-dependent data** | Reads environment variables, config files, system info, or launch parameters | Data paths, deployment modes, endpoints |
| **Per-thread data (thread-local)** | Creates a separate state copy per thread via runtime/OS mechanisms | Error buffers, thread-specific processing state |

In native executables, the image format may distinguish code regions, initialized data, and data to be zeroed. The loader or startup mechanism is responsible for setting up those regions per format. However, **not all global data consists merely of pre-existing bytes in the file**: many values require executing initialization code or waiting for environment input.

### 2.3. Example of a Shared Configuration Object

Suppose a request-processing application needs a shared configuration object:

~~~text
GlobalConfig:
    service_name = "report-service"
    max_connections = 100
    output_directory = undetermined
    endpoints = not loaded
~~~

Some values are known at build time; others are determined only when the application reads configuration files or the environment. After loading, the program must validate the data, apply defaults, and construct lookup structures before components relying on configuration are allowed to operate.

Note that **having memory allocated for a variable does not mean the variable is in a business-valid state**. A pointer may be initialized to null, yet the target object has not been created; a string may be empty, yet the application does not yet know whether that is valid configuration or a missing-data error.

## 3. Loading a Library and Initializing It Are Two Different Things

### 3.1. Library Loading

A program may use code residing in libraries. With **static linking**, library code is combined into the artifact during the build phase. With **dynamic linking**, the executable references shared libraries, and the loader/dynamic linker must locate, map, or prepare libraries according to platform rules.

Loading a library may include:

- Finding the right library file and identifying the matching version or variant.
- Checking format, architecture, and ABI.
- Mapping code and data regions into the address space.
- Handling relocations and symbol references per the linking mechanism.
- Setting up necessary metadata so library code can be called.

**Loading does not automatically mean the entire logical state of the library is ready.** A library may already be mapped into memory yet still need to run initializers, read configuration, create caches, or connect to other services.

### 3.2. Library Initialization

Once the library's code and data are accessible, the library may require one or more initialization steps:

- Setting up internal data structures.
- Registering types, handlers, plugins, or callbacks.
- Creating allocators, pools, caches, or thread-local state.
- Loading configuration and validating versions.
- Initializing dependent libraries.
- Preparing external resources such as files, sockets, or worker threads.

A small library may need no separate initializer; a large library may have multiple phases or initialize only when its first API is called. **Do not assume every library has a single init function or auto-initializes in the same way.**

### 3.3. Static Linking, Dynamic Linking, and Runtime Dynamic Loading

| Mechanism | When is library code combined/loaded? | Things to note |
|---|---|---|
| **Static linking** | Code is combined into the artifact during build/link | Library data state still needs runtime setup if it has initializers |
| **Dynamic linking at startup** | Loader/dynamic linker resolves dependent libraries before or as the app starts | Can fail if library is missing or ABI is incompatible |
| **Dynamic loading at runtime** | Application requests loading a library/plugin while already running | Must manage init order, errors, symbols, and lifecycle on unload |

Static linking **does not eliminate initialization**; it only changes how code is packaged into the product. Conversely, a dynamically loaded library does not necessarily have to create state immediately if the design uses lazy initialization.

## 4. Dependent Components and Initialization Graphs

### 4.1. Why Must There Be an Order?

Suppose a `ReportService` component needs `Config`, `Logger`, and `DatabaseClient`. If `ReportService` runs its initializer before `Config` is ready, it might read empty config. If `DatabaseClient` needs `Logger` to log connection errors, the logger must be ready before the database initializes.

A directed dependency relation:

~~~text
ReportService needs Config
ReportService needs Logger
ReportService needs DatabaseClient
DatabaseClient needs Config
DatabaseClient needs Logger
~~~

This can be represented as a graph:

~~~mermaid
flowchart TD
    C["Config"] --> D["DatabaseClient"]
    L["Logger"] --> D
    C --> R["ReportService"]
    L --> R
    D --> R
~~~

An arrow in the diagram means **the component at the tail of the arrow must be ready before the component at the head of the arrow**. For an acyclic graph, the system can choose a valid topological order: initialize `Config` and `Logger` first, then `DatabaseClient`, then `ReportService`.

### 4.2. Dependency Graph and Topological Order

A **dependency graph** describes which component needs which other component. If the graph is a DAG (directed acyclic graph), a topological order can be found to ensure every dependency is prepared before initializing its consumer.

A valid order for the example above:

1. Initialize `Config`.
2. Initialize `Logger`.
3. Initialize `DatabaseClient` after both dependencies are ready.
4. Initialize `ReportService` after all three dependencies are ready.

The order between `Config` and `Logger` can be swapped since they do not depend on each other. **A dependency graph may have multiple valid orders**; do not rely on accidental ordering of files, modules, or linker order unless guaranteed by the system.

### 4.3. Dependency Cycles

If `A` needs `B`, `B` needs `C`, yet `C` needs `A`, the graph has a cycle:

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

No linear initialization order satisfies all three relationships simultaneously. This is usually a sign that the design needs review. Some remediation approaches:

- Extract the shared part into a smaller component with no reverse dependency.
- Use interfaces or callbacks to defer concrete binding.
- Split initialization into multiple phases: construct structures first, wire/connect afterward.
- Use dependency injection to pass dependencies in from outside.
- Use controlled lazy initialization if the cycle occurs only at usage time and can be handled safely.

**Lazy initialization does not automatically cure every cycle.** If A accesses B while B is initializing and B circles back to A, the system can hit partial initialization state, deadlocks, or infinite call loops.

## 5. Initialization Order: Eager, Lazy, and On-Demand

### 5.1. Eager Initialization

**Eager initialization** prepares components early during startup, typically before the application accepts main work. The advantages are that dependency errors can be caught early and required state is ready when consumers start using it.

Conversely, startup may be slower, memory is consumed earlier, and some components may be initialized even if never used. If an initializer performs network I/O or accesses external systems, startup also depends on those services' response times.

### 5.2. Lazy Initialization

**Lazy initialization** creates a component only upon first use or when a condition occurs:

~~~text
get_shared_catalog():
    if catalog is not yet created:
        create catalog
        load data
        validate data
    return catalog
~~~

This is **pseudocode**, illustrating the idea. Lazy initialization can reduce startup time and avoid unnecessary work. However, it shifts part of the cost and error possibility to the first use; if multiple threads call it simultaneously for the first time, creation must be guarded so two concurrent initializations do not race or expose incomplete state.

### 5.3. Comparison

| Aspect | Eager | Lazy |
|---|---|---|
| Timing | Early, usually during startup | When needed or at first use |
| Startup | May take longer | May be faster |
| Error detection | Can be caught early at startup | May surface only when feature is invoked |
| Memory/resources | May allocate unused components | Allocates only if needed |
| Concurrency | Still needs sync if initialized in parallel | Especially needs protection on first initialization |
| Complexity | Managing startup ordering | Managing uncreated/creating/created/failed states |

There is no single best strategy for every component. Essential configuration, security checks, or components mandatory for serving generally require eager preparation; large caches, optional plugins, or rarely used features may suit on-demand initialization.

## 6. Initializing Global Data in Multiple Layers

A conceptual model can divide data preparation into three layers:

1. **Establishing storage regions:** ensuring memory exists, is mapped, and has initial values per conventions.
2. **Initializing internal structures:** creating objects, tables, caches, registries, or management structures.
3. **Loading business state:** reading configuration, external data, validating, and converting into usable application state.

Example:

~~~text
GlobalState:
    # Layer 1: default values
    initialized = false
    config = null
    logger = null
    routes = empty_table

    # Layer 2: create baseline components
    logger = create_logger()
    config = load_and_validate_config()

    # Layer 3: build application state
    routes = build_routes(config)
    initialized = true
~~~

The pseudocode describes a **desired order**, not declaration style or syntax of a specific language. In real designs, place each step inside an initializer with clear outcomes and never mark success before all necessary steps complete.

### 6.1. Global Data Is Not Necessarily a Single Copy for All Threads

Some state needs to be shared process-wide; other state needs to be private per thread. **Thread-local storage (TLS)** provides a state region bound to each thread. When a new thread is created, the runtime/OS can set up the TLS region and run related initializers per platform rules.

Examples:

| State | Appropriate scope |
|---|---|
| Validated immutable configuration | Can be shared within the process |
| Aggregated counter updated concurrently | Shared, but needs atomic/lock or synchronization mechanism |
| Private processing buffer per thread | Thread-local |
| Result cache with sharing policy | Depends on needs; requires managing sync and lifetime |

Do not put all data into globals merely because multiple components access it. Choose appropriate lifetimes and ownership to avoid overly broad and hard-to-control shared state.

## 7. Multithreaded Safety During Initialization

### 7.1. Incomplete Initialization State

An initializer may involve multiple operations: allocating memory, assigning fields, loading data, validating, and registering callbacks. If another thread observes the object midway, it might read **partially initialized** state.

A clear state model:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: Start init
    Initializing --> Ready: Completed successfully
    Initializing --> Failed: Error occurred
    Failed --> Initializing: Retry if policy permits
    Ready --> [*]: Used during lifecycle
~~~

Consumers should only use components in the **Ready** state. If the initializer fails, the system must decide whether to retry, fail permanently, or enter a degraded mode; never return a half-valid object without a clear contract.

### 7.2. Protecting One-Time Initialization

If multiple threads can invoke an initializer simultaneously, a mechanism is needed to guarantee **one-time initialization** or equivalent locking:

~~~text
get_component():
    lock(initialization_lock)
    if state == UNINITIALIZED:
        state = INITIALIZING
        result = initialize_component()
        if result succeeded:
            state = READY
        else:
            state = FAILED
    unlock(initialization_lock)

    if state != READY:
        report error per policy
    return component
~~~

This pseudocode explains the concept and is **not sufficient as a complete thread-safe implementation**: waiting threads, publishing state and data with proper memory ordering, avoiding holding locks during long I/O operations, and defining failure behavior must all be handled. Many runtimes provide dedicated primitives for one-time initialization; use platform-supported mechanisms instead of crafting an unsynchronized custom protocol.

### 7.3. Race Conditions and Deadlocks

- **Race condition:** two threads both check "uninitialized," then both create resources and write inconsistent state.
- **Double initialization:** a resource like a worker pool or connection is created multiple times when the design calls for a single instance.
- **Partially published state:** another thread sees the "initialized" flag before data fields are safely published.
- **Deadlock:** an initializer holds lock A and waits for lock B, while another initializer holds B and waits for A; or an initializer recursively calls itself.

Setting a boolean `initialized` variable does not automatically make a program thread-safe. You must synchronize **creation rights**, **intermediate state**, **result publication**, and **failure behavior**.

## 8. Library Initialization Order and Dependency Traps

### 8.1. Dependency Injection and Lifecycle Management

Instead of letting a component look up globals or instantiate its own dependencies, a system can use **dependency injection (DI)**: an initializer or container is responsible for creating components per the dependency graph and passing required references into consumers.

~~~text
ApplicationBootstrap:
    config = create(Config)
    logger = create(Logger, config)
    database = create(DatabaseClient, config, logger)
    report_service = create(ReportService, database, logger)
    start(report_service)
~~~

The benefit is that dependency relationships become explicit, testable, and lifecycle-managed. However, a DI container does not automatically solve everything: misconfiguration, dependency cycles, initializers with side effects, or unclosed resources still require careful design.

### 8.2. Hidden Global Initialization

A library may execute work immediately upon being loaded, such as registering data types or creating singletons. This mechanism is convenient but can introduce **hard-to-see side effects**:

- Initialization order depends on the linker, loader, modules, or runtime rules.
- Loading a library seemingly just to call one function may trigger I/O or resource allocation.
- Cycles across initializers can be hard to detect.
- Tests may depend on leftover global state from previous tests.
- Unload or shutdown may occur while another component still holds references.

Therefore, initializers should have **minimal side effects, explicit ordering, and clear error reporting**. Heavy work or external-environment dependencies generally belong in an explicit bootstrap step.

### 8.3. Do Not Rely on Accidental Ordering

In some systems, initializer order across modules or shared libraries can depend on the platform, linking method, or load order. **Do not rely on accidental ordering of filenames, link order, or declaration order** unless formally guaranteed.

If B needs A, express that dependency in the initialization manager or call A before B in an explicit bootstrap. If initializers do not depend on one another, the system can run them in parallel when design and runtime mechanisms allow.

## 9. Failed Initialization: How to Report Errors and Recover?

An initialization step can fail due to:

- Missing or invalid configuration.
- Missing library, symbol, or compatible version.
- Insufficient memory, file descriptors, handles, or quota.
- Inability to open files, sockets, devices, or service connections.
- Insufficient permissions or rejection by security policy.
- Dependent component returning an error or timing out.
- Detecting corrupted data or inconsistent state.

### 9.1. Initialization Should Have Explicit Outcomes

Rather than assuming an initializer always succeeds, treat it as an operation returning **success or failure**:

~~~text
result = initialize_database(config)

if result.success:
    database = result.value
else:
    report_startup_error(result.error)
    stop_startup()
~~~

This is pseudocode. Errors can be represented by return codes, exceptions, error objects, runtime status, or other mechanisms. What matters is that **the caller knows whether the component is ready and why it is not ready**.

### 9.2. Cleaning Up Partially Created Resources

Suppose startup created a logger, opened files, and allocated pools, yet the database connection step fails. Stopping immediately without releasing opened resources can leave unnecessary handles, threads, or memory regions behind.

A way to organize this:

1. Each initializer records resources successfully created.
2. If the next step fails, run cleanup for already-completed steps.
3. Release according to ownership and dependency relationships: stop consumers before destroying providers they rely on.
4. Return the error to bootstrap to decide whether to exit, retry, or run in restricted mode.

**Not every side effect can always be rolled back.** For example, a request sent to an external service may have already been processed even if client-side startup fails. Hence initializers should avoid unnecessary side effects, or design idempotent operations and compensating actions where needed.

## 10. From Initialization to Serving Readiness

In small applications, initialization may finish before the main processing function begins. In large services, startup often spans multiple phases:

~~~mermaid
flowchart TD
    A["Process / runtime starts"] --> B["Load baseline config and logger"]
    B --> C["Initialize libraries and internal components"]
    C --> D["Connect dependent services"]
    D --> E["Load required caches / data / plugins"]
    E --> F["Register handlers and open endpoints"]
    F --> G["Readiness check passes"]
    G --> H["READY: accept work"]
    D --> X["Dependency error"]
    E --> X
    F --> X
    X --> Y["Retry / degraded mode / shutdown"]
~~~

This is an example for a service; not every program needs a database, cache, or endpoints. A desktop application may be considered ready once its main UI is built; a command-line job may be ready right after reading arguments and opening inputs.

### 10.1. Liveness and Readiness Differ

For long-running services, two observational concepts are helpful:

- **Liveness:** the process or component is still alive and not hung per check criteria.
- **Readiness:** the application has prepared sufficient dependencies and can accept declared work types.

A service can be **live but not ready**: the process is running, yet still loading config or waiting for the database. If the orchestrator sends requests too early, users see errors even though the process has not crashed.

Do not use a single check to claim every feature is ready. An optional component might not be lazy-initialized yet; readiness should be defined against the **actual serving contract**.

## 11. Shutdown and Reverse Component Lifecycle

Successful initialization is half the lifecycle. When an application exits, reloads, or unloads plugins, created components may need to:

- Stop accepting new work.
- Wait for or cancel in-flight work per policy.
- Close connections, flush logs, and persist necessary data.
- Stop worker threads and free resources.
- Tear down consumers before tearing down providers they depend on.
- Free memory and module state once no valid references remain.

If B needs A, shutdown typically must **stop B before tearing down A**. This can be understood as traversing dependencies in reverse: components initialized later may need to terminate earlier. However, actual shutdown ordering must account for running threads, callbacks, handles, and side effects; do not assume merely reversing the initializer list suffices.

Some runtimes invoke finalizers/destructors automatically; some systems require applications to call explicit close APIs. When a process terminates abruptly, gets killed, or loses power, there is no guarantee cleanup steps will run. Critical data must therefore have durable storage and recovery mechanisms rather than relying solely on shutdown hooks.

## 12. Integrated Example: Bootstrapping a Report-Processing Application

Suppose an application has the components:

- `Config`: reads and validates configuration.
- `Logger`: writes logs.
- `Storage`: accesses data storage.
- `Catalog`: loads shared catalog data.
- `ReportService`: generates reports from data.

Dependency graph:

~~~mermaid
flowchart TD
    C["Config"] --> L["Logger"]
    C --> S["Storage"]
    C --> K["Catalog"]
    L --> S
    S --> K
    L --> R["ReportService"]
    K --> R
    S --> R
~~~

A bootstrap might execute:

| Order | Component | Action | Condition to proceed |
|---|---|---|---|
| 1 | `Config` | Read, merge, and validate config | Config is valid |
| 2 | `Logger` | Set up output, log level, format | Able to log startup messages |
| 3 | `Storage` | Initialize client and verify access | Storage meets required contract |
| 4 | `Catalog` | Load and validate catalog | Data valid and queryable |
| 5 | `ReportService` | Wire dependencies and register handlers | Providers are ready |
| 6 | `Application` | Open UI/endpoints or start accepting tasks | Readiness check passes |

If `Storage` fails at step 3, the application can log the error via `Logger`, close already-created resources, and halt startup. If `Catalog` is used only by a rare feature, the design team may choose to lazy-init `Catalog`; readiness must then clarify whether that feature is a mandatory serving condition.

The example shows **initialization is not merely running constructors sequentially**. It is a process of managing dependencies, state, errors, resources, and the exact moment the application is allowed to accept work.

## 13. Observing and Diagnosing Initialization Issues

| Symptom | Possible cause | Investigation path |
|---|---|---|
| Unusually slow startup | Eager-init of many components, slow I/O, dependency timeouts | Time each initializer and separate CPU time from wait time |
| Empty or wrong global values | Initializer not run, ordering unguaranteed, missing config | Identify owner, init state, and config source |
| Library loads yet API calls fail | Library not initialized, missing internal dependency, version mismatch | Check load/init logs, ABI, and library state |
| Fails only when multiple threads start together | Race condition, double init, unsafe publication | Check one-time init, locks/atomics, and memory ordering |
| Deadlock during startup | Dependency cycle or re-entrant initializer call | Draw dependency graph, check lock ordering and callbacks |
| Process live yet not accepting requests | Init incomplete or readiness published prematurely | Check readiness contract and dependency status |
| Errors on shutdown/unload | Consumers still running, resources closed out of order | Check ownership, workers, callbacks, and teardown order |
| Resource usage grows across reloads | Incomplete cleanup or lingering old references | Monitor handles, threads, memory, and module lifecycles |

A useful measurement approach is logging **timestamps and states** for each bootstrap step: start, completion, wait duration, dependencies, outcome, and errors. Avoid writing sensitive configuration data to logs; record only info needed for diagnostics.

## 14. Common Confusions

| Confusion | Accurate understanding |
|---|---|
| "Once the loader loads a library, the library is ready." | Loading code/data and initializing logical state are two distinct steps. |
| "Once a global variable has memory, its value is valid." | It may need initializers, config, or environment data to reach a usable state. |
| "Static linking eliminates library initialization." | Code linked into the executable may still need runtime initializers. |
| "Initializer order always follows declaration order." | Order depends on platform and runtime mechanisms; dependencies must be explicit. |
| "Lazy init is automatically thread-safe." | First-time initialization requires synchronization and safe state publication. |
| "A single `initialized` variable is enough." | Must handle in-progress init, errors, waiting threads, and publication. |
| "Dependency cycles can be solved by reordering." | Cycles have no topological order; design adjustments or phase-splitting are needed. |
| "When initialization fails, the process always vanishes immediately." | The process may remain alive while logging errors or cleaning up before exiting. |
| "Shutdown hooks always run." | Crashes, kills, or power loss can bypass cleanup; critical data needs durable mechanisms. |
| "All globals are shared across all threads." | Thread-local and runtime-private state can be isolated per thread. |

## 15. How to Reason About Initialization in a Runtime

~~~text
             IMAGE LOADED
                  |
     Runtime and baseline data regions
                  |
      Global data / TLS / libraries
                  |
     Determine dependency graph
                  |
    Initialize in valid ordering
                  |
    Validate and publish state
                  |
      Application reaches READY
                  |
        Accept and process work
                  |
    Stop consumers, release providers
~~~

Each component needs an **owner**, **readiness criteria**, **dependencies**, **error reporting**, and **end-of-lifecycle rules**. Global data needs valid initial values; libraries must be loaded and initialized properly; dependent components must become ready in a controllable order. For lazy or multithreaded initialization, intermediate states and synchronization must both be managed.

Understanding these principles explains why a running process may not yet be ready, why a library can load successfully yet fail initialization, and why startup/shutdown must manage dependencies as a vital part of **software runtimes in general**, independent of any specific programming language.
