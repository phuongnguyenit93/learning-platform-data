# Code Loading, Service Initialization, and Handoff to Application Code

> **Chapter:** Program Lifecycle  
> **Scope:** Runtime of programs and software in general, independent of programming language. This lesson traces the process from when the environment receives a launch request, loads code and dependencies, sets up runtime mechanisms, and initializes required services until **application code begins receiving control**.

## 1. Why Does a Program Need a Stage Before Doing Main Work?

A program cannot immediately handle business requests just because an executable file exists. Before application logic operates, the environment must prepare code and data, establish an execution context, provide resources, connect dependent components, and initialize services the application requires.

For example, when a network-request processing service launches, the system may need to:

- Create a process or execution session.
- Load the program image, libraries, and required modules.
- Set up memory, threads, allocators, and runtime mechanisms.
- Read configuration, prepare logging, and connect to storage or external services.
- Register request handlers, open listening ports, and determine when it is ready.

These steps may be carried out by the operating system, code loader, runtime system, framework, orchestrator, or the application code itself. **No single component is required to do everything.**

After this lesson, you should be able to:

1. Distinguish **code loading**, **runtime initialization**, **application service initialization**, and **control handoff**.
2. Explain the roles of loaders, modules, libraries, configuration, memory, and execution contexts.
3. Trace dependency order across initialization steps and identify failures occurring before the application is ready.
4. Distinguish the OS entry point, runtime entry point, and application logic start point.
5. Evaluate startup state, readiness, recoverability, and controlled termination across multiple software types.

## 2. Aligning Terminology and Responsibility Boundaries

| Term | Meaning | Questions to Answer |
|---|---|---|
| **Launch/start** | Requesting the environment to create or activate an execution session | Who requests running, with what parameters and permissions? |
| **Loading** | Bringing code, modules, or program representations into an executable environment | Where is the code located, and what dependencies are required? |
| **Linking/binding** | Connecting references across components, such as functions or data provided by other modules | What component is a reference bound to, and when? |
| **Runtime initialization** | Setting up foundational mechanisms needed for execution | Are memory, threads, error handling, and runtime services ready? |
| **Application initialization** | Preparing configuration, resources, and services belonging to application functionality | Does the application have all conditions needed to accept work? |
| **Entry point** | The point where one execution layer begins calling or transferring control to the next layer | Is this the loader's, runtime's, or application's entry point? |
| **Handoff** | One component finishes preparation responsibilities and lets the next component coordinate | Who decides the next unit of work? |
| **Readiness** | State in which the application can accept a defined category of work | Which conditions must hold before receiving traffic/requests? |

These concepts are related but not synonymous. A successfully loaded module does not prove all application services are initialized. An invoked entry point function does not prove the application can serve requests. An existing process is not necessarily ready.

In this lesson, **service** is used broadly: a component providing functionality to another part—such as a logger, configuration provider, data connection, task scheduler, network server, or background service. Not all applications are assumed to be long-running network services.

## 3. Big Picture of the Startup Process

~~~mermaid
flowchart TD
    A["Launch request"] --> B["Create execution context"]
    B --> C["Load program image / code / modules"]
    C --> D["Resolve dependencies and link"]
    D --> E["Set up runtime system"]
    E --> F["Run foundational startup code"]
    F --> G["Initialize application services"]
    G --> H{"Readiness criteria met?"}
    H -->|Not yet| I["Report error, retry, or continue preparing"]
    I --> H
    H -->|Met| J["Hand off control to application logic"]
    J --> K["Accept and process work"]
~~~

This is a **conceptual model**, not an absolute ordering. Some environments merge steps, perform them lazily (*lazy*), initialize in parallel, or load modules only on first need. An embedded app may start from hardware boot code; an interpreter may parse source during launch; a server environment may keep a runtime alive and create multiple application sessions.

To read any specific process, identify **which component owns the step**, **input conditions**, **step outputs**, and **who is allowed to proceed** afterward.

## 4. Receiving the Launch Request and Creating the Execution Context

Before loading code, the environment must identify which program will run and under what conditions the session operates.

### 4.1. Launch Request Sources

Requests can originate from:

- A user opening an application or running a tool.
- Another process spawning a child process.
- A service manager starting a service per policy.
- A scheduler triggering a timed job.
- An orchestration platform creating a container, task, or on-demand function session.
- A device booting and invoking firmware startup code.

The requester determines factors like arguments, working directory, permissions, resource limits, configuration environment, and how launch results are reported.

### 4.2. Launch Context

A context may include:

| Component | Examples | Impact |
|---|---|---|
| **Program identifier** | Executable file, module, deployment image, or code to run | Determines artifact and loading method |
| **Parameters** | Command-line arguments, init payload, task arguments | Selects operating mode and initial data |
| **Configuration/environment** | Environment variables, runtime config, platform flags | Affects behavior and dependencies |
| **Directory or namespace** | Working directory, mounts, resource namespaces | Determines path and resource resolution |
| **Identity and permissions** | Service user, access rights, capabilities | Determines which operations are permitted |
| **Limits** | CPU, memory, thread count, time, task count | Bounds resource consumption |
| **Communication channels** | Standard input/output, sockets, handles, notification ports | Enables interaction with caller and environment |

Two runs of the same artifact can behave differently if their contexts differ. Therefore, when investigating startup failures, recording just the program name and version is insufficient; related arguments and environmental conditions must be understood.

### 4.3. Creating a Process or Activating a Session?

On OSes with a process model, a request may create a process with its own address space and resources. Yet not every environment creates a new process:

- A server runtime can accept many requests inside one process.
- A VM can create a new execution session or logical task.
- A browser can load a module into an existing context.
- An embedded system can transition from boot code to the main program in the same execution space.

Hence, one must distinguish **process lifecycle**, **runtime lifecycle**, and **application session/task lifecycle**.

## 5. Loading the Program Image, Modules, and Dependencies

### 5.1. What Is Code Loading?

Code loading is the process of making a program representation available in an executable environment. Depending on the software type, code to load may be:

- An executable image containing machine code and data.
- Libraries or modules linkable with the program.
- Bytecode for a virtual machine.
- Files or code packages parsed by an interpreter.
- Modules dynamically loaded after the application is already running.
- Firmware or code regions loaded into device memory.

Do not equate **code loading** with **reading the entire file into RAM**. Some environments map file regions into the address space and only page them into memory on access; some runtimes parse/load modules only on demand.

### 5.2. Loading Executable Images in an OS Environment

Conceptually, a loader may:

1. Validate format and architecture supported by the environment.
2. Create or prepare the address space for the execution session.
3. Map code, data, and other required sections.
4. Initialize data segments and uninitialized memory per format rules.
5. Prepare initial stack, arguments, and environment.
6. Jump to the entry point per the executable image's convention.

Details depend on OS, artifact format, and architecture. The loader might not do every step itself; some work belongs to the kernel, dynamic loader, or startup runtime.

### 5.3. Dependent Modules and Libraries

Programs often use components supplied elsewhere. During linking, the system must determine how references to functions or data are resolved.

~~~mermaid
flowchart TD
    APP["Main program"] --> DEP1["Module A"]
    APP --> DEP2["Module B"]
    DEP1 --> DEP3["Shared Module C"]
    DEP2 --> DEP3
    DEP3 --> DEP4["Platform service / base library"]
~~~

Dependencies form a graph, not necessarily a linear list. Several points must be determined:

- Are dependencies packaged with the program or looked up in the environment?
- Which version is selected if multiple versions share the same name?
- Is a reference bound before execution or on first use?
- Do modules have circular dependencies or mutual initialization?
- Are components compatible in binary conventions, data layouts, and versions?

**Eager binding** can detect missing dependencies before the application starts. **Lazy binding** can defer work until the first call; errors then surface later, right in the middle of a request.

### 5.4. Linking Is More Than Finding Files

A module found on disk is not automatically usable. The environment may also need to:

- Locate symbols or component names to bind.
- Adjust references for load addresses (*relocation*).
- Verify architecture, calling conventions, data structures, and versions.
- Set access permissions and loading policies.
- Register code regions, metadata, or required handlers.

Linking errors typically manifest as missing symbols, version mismatches, format incompatibilities, or inability to load a component. This error class differs from logic errors occurring after application code runs.

## 6. Setting Up the Runtime System

Once the program representation and base components exist, the environment may need to initialize the runtime system—the collection of mechanisms enabling the program to operate under its execution model.

### 6.1. Mechanisms That May Be Prepared

| Mechanism | Preparation May Include | Not Every Program Needs |
|---|---|---|
| **Memory** | Allocator, heap, per-session regions, object metadata | A large dynamic heap or fixed management style |
| **Stack and calls** | Initial stack, call-frame conventions, state-save areas | A separate stack per task in every model |
| **Threads/tasks** | Background threads, scheduler, executor, or work queues | Multiple OS threads |
| **Automatic memory management** | Object tracking structures, collector, or reference counters | A garbage collector |
| **Error handling** | Exception handlers, error reporting mechanisms, cancellation policies | Exceptions with a specific syntax |
| **I/O and events** | I/O dispatcher, event loop, handles, or callbacks | An event loop or async model |
| **Module loading** | Module table, caches, symbol resolver | Dynamic loading after startup |
| **Observability** | Logs, traces, profiler hooks, counters, and session IDs | Detailed tracing in every environment |

Do not turn this list into a mandatory checklist. A single-run tool may need only a stack and a little memory; a long-lived server may need a scheduler, connection pool, and monitoring; an embedded controller may use static memory without a full operating system.

### 6.2. Runtime Bootstrap

**Bootstrap** is initialization early enough for other runtime services to function. A conceptual sequence:

~~~mermaid
flowchart TD
    A["Environment/loader entry point"] --> B["Establish baseline state"]
    B --> C["Initialize memory and runtime data"]
    C --> D["Set up required threads/tasks"]
    D --> E["Register error handling and system mechanisms"]
    E --> F["Load or initialize remaining runtime components"]
    F --> G["Allow invoking application initialization code"]
~~~

Actual order depends on dependencies. For instance, if logging needs an allocator, the allocator must be ready before logging initializes. If the runtime supports multiple threads, shared state must be safely initialized before background threads access it.

### 6.3. Startup Code Is Not Business Logic

Bootstrap code may come from the loader, base libraries, runtime, or platform. It prepares conditions for the application to run, rather than necessarily performing user-requested work.

Hence, when a stack trace stops inside a startup function or base module, do not jump to concluding business logic has begun. Identify which component owns the call frame and which startup step is underway.

## 7. Initializing Application Services and Resources

After bootstrap, the application must prepare components belonging to its functionality: reading configuration, creating caches, opening storage connections, registering handlers, loading data models, and verifying external system reachability.

### 7.1. Dependency-Graph Initialization

Suppose a reporting service has components:

~~~mermaid
flowchart TD
    CFG["Configuration"] --> LOG["Logging"]
    CFG --> DB["Data connection"]
    LOG --> JOB["Job processor"]
    DB --> JOB
    CFG --> HTTP["Request listener"]
    JOB --> HTTP
    HTTP --> READY["Ready to accept requests"]
~~~

This model shows several ordering relationships:

- Components needing configuration must wait for configuration to be read and validated.
- The job processor must wait for the data services it uses.
- The request listener should only open serving state once mandatory dependencies are ready.

Everything does not have to initialize sequentially. Independent branches can initialize in parallel if safe and properly aggregated.

### 7.2. Classifying Dependencies

| Dependency Type | Question | Common Handling |
|---|---|---|
| **Mandatory** | Without this component, does core functionality work properly? | Block readiness or fail startup |
| **Optional** | Can related features be turned off when absent? | Conditional init, record degraded feature |
| **Deferrable** | Can it be created only on first use? | Lazy init, manage errors at use time |
| **Retryable** | Can failures be transient due to network or resources? | Bounded retry, backoff, and deadline |
| **Internal** | Which component is responsible and who owns its lifecycle? | Initialize/close per dependency relationship |

Retry is not a universal fix for all failures. Misconfiguration, missing permissions, or version mismatches usually do not disappear when repeated endlessly. Transient errors must be distinguished from errors unrecoverable under current conditions.

### 7.3. Order, Safety, and Repeatability

Initialization can produce side effects: opening files, binding ports, registering handlers, creating database tables, or sending messages. Thus a good design must determine:

- Which component owns each resource and is responsible for closing it?
- If the third step fails after the first two succeed, are the first two rolled back or retained?
- Can initialization be called again? If so, does it create duplicate connections or duplicate handler registrations?
- Do parallel branches share initialization-in-progress state?
- Are timeouts/deadlines present to avoid hanging forever?

**Idempotent initialization** is the ability to repeat an initialization operation without creating unintended duplicate side effects. Not every initialization step can be idempotent; when it cannot, state and ownership must be managed explicitly.

### 7.4. Configuration and Environmental Validation

Being able to read a configuration file does not mean the configuration is valid. The application may need to verify:

- Do required values exist and have valid types?
- Do values conflict or fall outside allowed bounds?
- Are referenced resources accessible under current permissions?
- Are external services protocol/version compatible?
- Are sensitive values sourced appropriately and kept out of logs?

Detect configuration errors early, clearly report the key name and violated condition, and avoid printing secret values in error messages.

## 8. Entry Points and Handoff to Application Code

This is the core of the lesson: **loaders, runtimes, and applications can have distinct entry points**.

### 8.1. Three Entry-Point Layers

| Layer | Who Calls It? | Goal |
|---|---|---|
| **Loader/platform entry point** | Operating system, firmware, host, or orchestrator | Begin loading and set up execution session |
| **Runtime entry point** | Loader or host hands control to runtime | Bootstrap and prepare execution model |
| **Application entry point** | Runtime/framework hands control to application | Start application logic or register work-processing loops |

In a machine-code program, the executable image's entry point may be a foundational startup procedure before calling the main logic function. In an interpreted environment, the host may create the interpreter and ask it to run a module. In a framework-hosted application, the framework may invoke an initializer or callback rather than jumping to a function named `main`.

Therefore, **the entry point is not necessarily a `main` function**. Entry-point names and forms are platform conventions; what matters is who calls it and what conditions are guaranteed at that moment.

### 8.2. Handoff Does Not Mean the Runtime Disappears

Once the runtime hands control to application code, the runtime can still:

- Manage memory and object state.
- Provide I/O, scheduling, error handling, or synchronization services.
- Participate whenever the application calls libraries or performs system operations.
- Reclaim control when the application returns, raises an error, or requests termination.

Handoff is **transferring responsibility for coordinating the next step**, not removing the runtime from execution.

~~~mermaid
sequenceDiagram
    participant H as Host / OS
    participant L as Loader
    participant R as Runtime
    participant A as Application code
    participant S as Backing services
    H->>L: Request program load
    L->>L: Load code and resolve dependencies
    L->>R: Jump to runtime entry point
    R->>R: Bootstrap
    R->>S: Initialize required services
    S-->>R: Services ready
    R->>A: Invoke application entry point
    A->>R: Request runtime service
    R-->>A: Result
    A-->>R: Return result / register processing loop
    R-->>H: Return status or keep session running
~~~

Paths vary by environment. For example, in a long-lived service, application code may register handlers and return coordination to an event loop; the runtime keeps running to invoke handlers whenever events arrive.

### 8.3. Handoff and Initialization Contracts

Before calling application code, the runtime or framework usually defines a contract:

- Which arguments are passed in?
- Which configuration and resources are already ready?
- How are initialization errors returned?
- When is application code allowed to spawn background tasks or register callbacks?
- Which component handles cleanup if the entry point fails?

A clear contract prevents application code from assuming a service is ready while the runtime has only created a proxy object or is still connecting in the background.

## 9. Ready to Serve Differs from Finished Initializing

For long-running software, startup typically involves more states than "running / not running."

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Loading
    Loading --> Initializing
    Initializing --> Ready
    Initializing --> Failed
    Loading --> Failed
    Ready --> Degraded
    Degraded --> Ready
    Ready --> Stopping
    Degraded --> Stopping
    Failed --> Stopping
    Stopping --> Stopped
    Stopped --> [*]
~~~

| State | Meaning | Potentially Appropriate Behavior |
|---|---|---|
| **Created** | Session/process created | Not accepting work yet |
| **Loading** | Loading code or dependencies | Report progress, do not advertise readiness |
| **Initializing** | Preparing runtime and application services | Run only defined initialization steps |
| **Ready** | Conditions met to accept published work types | Allow orchestrator to route requests |
| **Degraded** | An optional feature or secondary capability degraded | May continue partial serving per policy |
| **Failed** | Cannot safely continue initializing or serving | Report error and execute recovery policy |
| **Stopping** | Stopping new work acceptance and cleaning up | Complete/cancel in-flight work |
| **Stopped** | Session terminated | No longer accepts work |

**Readiness** answers "can it accept work yet?", while **liveness** typically answers "is the component still operating?". A service may be alive yet unready because it is loading data; it may also be ready while an optional capability is degraded.

Readiness criteria should tie to work type. For instance, a server may be ready for read requests yet not ready for write requests if the data store has not finished initializing.

## 10. Variants of Loading and Control Handoff

Do not force the flow of a desktop native program onto every runtime.

| Environment Model | Code Loaded | Typical Handoff Path | Notable Characteristics |
|---|---|---|---|
| **Standalone native app** | Executable image and library dependencies | Loader → startup routine → app entry point | May configure address space, relocations, and initial args |
| **Interpreter** | Interpreter first, then source/module to run | Host → interpreter → app module/snippet | Parsing may occur before or during execution |
| **Bytecode VM** | VM and bytecode/modules | Host → VM bootstrap → module entry | May verify bytecode, build virtual frames, and lazy-load modules |
| **Framework app** | Host/runtime/framework and config | Framework → app init function or callbacks | Framework may retain dispatch loop after init returns |
| **Orchestrated service** | Container image or deployment package | Orchestrator → container/task runtime → entry process | Also depends on mounts, secrets/config, health checks, and network |
| **Serverless function** | Base runtime and handler bundle | Platform → runtime → handler | One runtime may be reused across multiple invocations |
| **Firmware/embedded** | Code region in memory or loaded from storage | Boot code → hardware init → main program | May lack processes, dynamic loader, or full OS |

### 10.1. Reused Runtimes

Some platforms do not create a new runtime per request. A runtime may initialize once, then load many modules, invoke many handlers, or serve many sessions. One must distinguish:

- **Cold start:** creating and preparing a new runtime.
- **Warm start/warm invocation:** reusing an already prepared runtime or resources.
- **Per-request initialization:** initialization repeated for every request.
- **One-time initialization:** initialization done once per runtime lifecycle.

Do not assume global state or caches reset between requests when a runtime is reused. Likewise, do not assume a runtime lives long enough to rely solely on in-memory data.

### 10.2. Lazy Initialization and Dynamic Loading

A module may be loaded only when its feature is invoked. This reduces startup work while shifting some failure modes and latency to use time. On this path, record which modules were loaded, who requested loading, and which version was chosen.

## 11. Startup Errors and How to Isolate Them

Failures before the application becomes ready can come from many layers. Find **the last boundary that completed successfully**.

| Layer | Example Error | Signs to Look For |
|---|---|---|
| Launch request | Invalid arguments, lack permission to create session | Error from caller or orchestrator |
| Image/code loading | Wrong format, wrong arch, missing code file | Loader cannot recognize or map artifact |
| Dependencies/linking | Missing module, version mismatch, missing symbol | Resolve/link/bind error |
| Runtime bootstrap | Out of memory, thread or allocator init failure | Runtime never reached application init |
| Configuration | Missing required value, wrong type, or conflict | Config validation error |
| Application services | Cannot connect to data store or mandatory resource | Logs from initializing component |
| Handoff/entry | Contract mismatch, error in callback/entry | Stack trace starting at app entry point |
| Readiness | Health check failing or conditions unmet | Session exists but not advertised ready |

### Investigation Procedure

1. Record **start timestamp**, session ID, artifact/version, arguments, and environment.
2. Determine the last state reached: loading, linking, runtime bootstrap, application initialization, or readiness.
3. Find the **first** log/trace reporting an error; the final error is sometimes merely a consequence of an earlier one.
4. Inspect mandatory dependencies and versions actually loaded.
5. Separate transient errors from configuration/permission/incompatibility errors.
6. If retrying, record attempt count, wait durations, and changed conditions.
7. After fixing, verify the application truly reaches readiness and handles a test task.

Do not rely solely on the final exit code. A supervisor may record termination caused by the loader, runtime, or application; exit code meanings and logs must be correlated with the originating layer.

## 12. Termination and Resource Reclamation

The lifecycle does not end at handoff. When an application finishes or receives a stop request, the runtime and application may need to coordinate:

1. Stop accepting new work.
2. Allow in-flight work to finish within an allowed deadline.
3. Cancel or mark remaining work per policy.
4. Close connections, flush data, persist required state.
5. Release resources and stop background threads/tasks.
6. Return termination status to the host or orchestrator.

~~~mermaid
flowchart TD
    A["Serving"] --> B["Receive stop request"]
    B --> C["Stop accepting new work"]
    C --> D["Drain / complete in-flight work"]
    D --> E{"Work left or deadline hit?"}
    E -->|Time remaining| D
    E -->|Done / expired| F["Close services and resources"]
    F --> G["Return termination status"]
~~~

On forced termination, cleanup steps may not run. Critical resources and data therefore require protection appropriate to sudden process loss, rather than relying completely on a final cleanup function.

## 13. Analysis Scenario: Service Starts Yet Receives No Requests

Suppose a service reports its process exists, logs show "runtime started," yet the load balancer has not sent requests to it.

Do not immediately conclude a network failure. Form layer-by-layer hypotheses:

| Hypothesis | Data to Check | Possible Conclusion |
|---|---|---|
| Code and runtime loaded, but app config invalid | Config validation logs, init status | Process alive but failed application initialization |
| Mandatory data service not ready | Connection state, retries, deadlines | A mandatory dependency is blocking readiness |
| App initialized, but handler/port not registered | Entry logs, listener/route status | Handoff or service-registration step incomplete |
| Health check uses wrong condition | Readiness/liveness definitions and probe responses | Orchestration may be misjudging state |
| Only an optional feature failed | Dependency classification and serving capacity | May be degraded rather than wholly unready |

Illustrative log sequence:

~~~text
10:00:00 launch requested
10:00:01 executable and modules loaded
10:00:02 runtime bootstrap complete
10:00:03 configuration validated
10:00:04 data service connection pending
10:00:09 data service connection failed: timeout
10:00:09 readiness = false
~~~

From this trace, one can state that runtime bootstrap completed, but the mandatory data service was not ready and readiness remained false. There is no evidence that request-handling code was ever called. Next steps are checking service address, connectivity, permissions, and deadlines, then confirming bounded retry rules.

## 14. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| "Loading the file means the program can run." | Linking, runtime setup, configuration, and service initialization may still be required. |
| "The loader is always an OS component." | Loaders exist in OSes, VMs, frameworks, hosts, or applications. |
| "The entry point is always `main`." | Entry-point names and layers depend on the environment; `main` is just one common convention. |
| "Runtime bootstrap and application initialization are the same." | One prepares execution mechanisms; the other prepares application features and resources, though implementation boundaries can intertwine. |
| "Once the runtime hands off control, it stops participating." | The runtime still provides services, scheduling, state management, and regains control when needed. |
| "Process running means service ready." | The process may still be loading, initializing, or waiting on dependencies. |
| "Just retry all startup errors." | Configuration, permission, and incompatibility errors usually need condition fixes; infinite retries can worsen things. |
| "Parallel initialization is always faster and safe." | Dependencies, shared state, ordering, and cleanup when one branch fails must be verified. |
| "Every request gets a fresh runtime." | Some platforms reuse runtimes or processes across many requests. |
| "Cleanup functions always run when a program stops." | Forced stops or crashes can bypass cleanup; critical data needs more durable mechanisms. |

## 15. Practice Exercises

### Exercise 1 — Classify the Stages

Assign the following events to **launch, loading/linking, runtime bootstrap, application initialization, handoff, readiness**:

- A. Loader finds and loads a dependent module.
- B. Runtime creates an allocator and sets up a scheduler.
- C. Application reads config and verifies data connection.
- D. Host requests creating an execution session.
- E. Framework invokes the application's init function.
- F. Orchestrator starts routing requests because readiness is reached.

**Suggested answer:** D → A → B → C → E → F. Order may vary in specific systems; the goal is recognizing each event's responsibility.

### Exercise 2 — Draw a Dependency Graph

An application has components: config, logging, data store, task processor, and HTTP listener. Do the following:

1. Draw the dependency graph.
2. Indicate which components can initialize in parallel.
3. Define minimum conditions to open the listener.
4. Describe cleanup if the data store initializes successfully but the listener fails.

### Exercise 3 — Distinguish Entry Point and Handoff

A runtime calls an application init function. The function registers three handlers and returns immediately; the runtime continues running an event loop to invoke handlers on events.

- When does handoff occur?
- Does the init function returning mean the program ended?
- Who coordinates subsequent work?
- In what situations might the runtime regain control?

**Suggested answer:** Handoff can be considered complete once the application finishes registering handlers per contract and returns coordination to the runtime. Returning from init does not mean the runtime exits; the event loop continues dispatching.

### Exercise 4 — Investigate Failed Readiness

A process was created successfully, modules loaded, and runtime bootstrap finished, yet health checks still fail. Write a minimal investigation sequence covering application init logs, mandatory dependencies, listeners/handlers, readiness conditions, and the earliest error chronologically.

Do not conclude a network fault solely from failing health checks; list evidence needed to distinguish network errors from configuration or application errors.

### Exercise 5 — Cold Start vs. Reused Runtime

A platform has two modes:

- Mode A: each request creates a new runtime.
- Mode B: the runtime initializes once and handles many requests.

Compare startup cost, caching behavior, shared state, potential resource leaks across requests, and fault isolation. List measurements needed before concluding which mode fits better.

## 16. Startup Lifecycle Investigation Checklist

When encountering a new program or software system, trace these questions:

1. **Who requests launch?** What are initial parameters, permissions, limits, and environment?
2. **Is a new process/session created?** Which lifecycle is being managed?
3. **What code is loaded?** Executable image, modules, bytecode, AST, or dynamically generated code?
4. **When are dependencies resolved?** Eager or lazy, and how are versions and symbols selected?
5. **What does runtime bootstrap set up?** Memory, threads, scheduler, error handling, I/O, and observability?
6. **How do application services depend on one another?** Which are mandatory, optional, retryable, or deferrable?
7. **Which layer owns the entry point?** Loader, runtime, or application?
8. **What is the handoff contract?** How are parameters, resources, errors, and dispatch control transferred?
9. **How is readiness determined?** Are process liveness and application readiness separated?
10. **On error or stop, who cleans up?** Are deadlines, rollbacks, retries, and forced-stop handling in place?

The sequence **load code → set up runtime → initialize services → hand off to application** is a chain of responsibilities that may be distributed across multiple layers and components. By identifying each layer's inputs, outputs, dependencies, and handoff conditions, you can explain a software system's startup lifecycle without relying on any specific programming language.