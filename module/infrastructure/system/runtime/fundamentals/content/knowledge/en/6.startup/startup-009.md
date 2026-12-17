# Handing Control Over to the Application and Determining Readiness

A program may already be loaded into memory by the system and begin executing, yet that does not mean the application is ready to serve work. Between the moment the system **hands control over to application code** and the moment the application **can fulfill valid requests**, there remain initialization steps, configuration checks, resource preparation, and dependency connections.

This lesson belongs to the **Startup** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. Thus, "entry point," "runtime initialization," and "readiness" are presented in general architectural terms; exact details may vary across operating systems, loaders, host programs, firmware, and application types.

## 1. Startup Has Many Different Milestones

When a user opens an application or a service manager requests running a program, we often say simply "the application starts." In reality, there are multiple milestones:

1. **Launch requested:** a user, supervisor, scheduler, or another program issues a request.
2. **Created and loaded:** the system prepares the execution context, loads code, and loads required components.
3. **Execution begins:** the loader or host program transfers control to the appropriate starting point.
4. **Application initialization:** initialization code sets up configuration, memory, resources, and business components.
5. **Ready:** the application meets the minimum conditions to accept the types of work it claims to support.
6. **Steady operation:** the application continues processing, monitoring dependencies, and maintaining operational state.

These milestones are not synonymous. A process can exist without yet reaching application logic; an application can enter its main handler without yet opening its service; a server can open a port yet be unable to process transactions because the database is unready.

**Key question of this lesson:** how does the system transfer control into the application, and based on which conditions does the application declare "I am ready"?

## 2. From Launch Request to Execution Start Point

On an operating system with processes, a common launch path consists of the following steps:

### 2.1. The System Accepts the Request and Prepares the Context

A component such as a shell, desktop UI, service manager, or supervisor requests running an artifact. The operating system identifies the program to run and creates or configures the corresponding execution context.

The context may include:

- Address space and required memory regions.
- Process identity/permission information.
- Command-line arguments, environment variables, and working directory.
- Inherited handles or resources if policy permits.
- Scheduling information and resource-limit attributes.

Not every system passes all data the same way. For instance, an application opened via a host program may receive configuration through APIs or initialization messages instead of command-line arguments.

### 2.2. The Loader Loads the Image and Prepares the Initial Environment

The **loader** is the component that brings an executable artifact into a running context and prepares needed references. Depending on the platform, tasks may include:

- Reading executable or image format metadata.
- Mapping code and data regions into the address space.
- Setting appropriate memory access permissions.
- Handling relocations and linking required dynamic libraries.
- Preparing the initial stack, arguments, and environment info.
- Setting up initial state so the CPU or executor can begin.

A loader may be part of the OS, a user-space component, firmware, a bootloader, or a host program. Do not assume every platform has a standalone loader file.

### 2.3. Transferring Control to the Entry Point

After completing necessary preparations, the system transfers control to the **entry point** — the execution starting point per the contract of the artifact or host environment.

Entry point is a broader concept than the function name `main`. On some platforms, the loader begins at a low-level startup stub; that code sets up additional state before calling application logic. In a host-driven program, the entry point can be a callback or initialization interface invoked by the host. In firmware, the starting point may tie to the reset vector or device boot procedure.

Therefore, **"transferring control to the application" does not necessarily mean jumping straight into the first business function**. A layer of startup code or runtime initialization may sit in between.

## 3. Runtime Initialization and the Application Entry Point

Once control reaches the appropriate starting point, runtime support components may need to prepare additional state before main logic runs.

Typical tasks:

- Setting up global data structures or internal state.
- Initializing memory allocators, error handling, or logging systems.
- Preparing shared libraries and dynamically loaded components.
- Setting up execution threads, task schedulers, or event loops if used by the architecture.
- Running startup hooks, constructors, or callbacks per platform rules.
- Passing prepared arguments, environment, and resources to the application.

Some systems perform part of this work before the application's entry point is called; others defer initialization until a specific component is first used. Some systems let the application manage nearly the entire flow itself.

### Conceptual Startup Structure Example

```text
System / host program
    |
    | requests running artifact
    v
Loader / launch mechanism
    |
    | loads code, maps regions, resolves refs,
    | prepares context and arguments
    v
Low-level starting point (if any)
    |
    | sets up foundational state
    v
Runtime initialization (if any)
    |
    | initializes execution-support components
    v
Application entry point
    |
    | configuration, resources, dependencies,
    | verify serving conditions
    v
READY -> accept and process work
```

This is a conceptual diagram. Several steps may be merged, reordered, or handled by the same component. For instance, a very small program may be loaded and started directly with minimal runtime initialization.

## 4. How Do Entry Point, Main Loop, and Readiness Differ?

| Concept | Question answered | Examples |
| --- | --- | --- |
| **Entry point** | Where does control begin per platform contract? | Executable entry point, host init callback, reset vector |
| **Runtime initialization** | Which execution-support components must be ready before app logic? | Memory setup, libraries, logging, orchestrator |
| **Application initialization** | What must the app prepare to perform its functions? | Reading config, loading rules, creating connection pools |
| **Main loop / event loop** | After initialization, how does the app dispatch work? | Waiting for events, pulling tasks, processing, continuing |
| **Readiness** | Has the app met conditions to accept work? | Valid config, mandatory resources, and serving capability |

The entry point is a **starting milestone**, whereas readiness is **a state reached after preparation**. A main loop may already be running while the application is not yet ready to accept external requests. For example, an event loop might be waiting for configuration to finish loading or a dependent service to connect.

## 5. Determining the Ready State

**Readiness** is the state in which an application satisfies the defined set of conditions to accept and process a class of work. Those conditions must derive from real functionality, not merely from a process being created or a network port being open.

A set of readiness conditions typically covers:

### 5.1. Valid Configuration and Identity

- Mandatory configuration has been read.
- Values lie within allowed ranges; no contradictory parameters exist.
- Application identity and access permissions are properly established.
- Required keys or credentials have been supplied securely.

If a mandatory configuration is missing, the application should report initialization failure or unready status with a clear reason. Substituting unsafe defaults can cause the application to run in the wrong environment.

### 5.2. Local Resources Ready

- Critical data structures have been created.
- Memory, workers, queues, and resource pools are initialized within bounds.
- Mandatory files, sockets, or devices are accessible.
- Required ports or communication endpoints are established successfully.

"Port opened" proves only that a bind/listen operation succeeded under system conditions. It does not prove the application can complete business requests.

### 5.3. Essential Dependencies Usable

If the application needs a database to process every request, the ability to connect and perform a minimal operation can be a readiness condition. If a dependency serves only an optional feature, it need not be part of overall readiness; instead, the application can report that feature's capability separately.

Do not mechanically check every external service. An overly broad readiness check can mark an application unready over a non-essential feature while core functionality still works. Conversely, an overly shallow check can allow accepting requests the application cannot yet fulfill.

### 5.4. Truly Capable of Accepting Work

- Required processors or workers are active.
- Queues have capacity or appropriate overload policies.
- Event loops or scheduling mechanisms have begun accepting events.
- The application can authenticate, process, and answer declared request types.

A service might be ready for read queries yet not ready for write operations. When the system supports it, express readiness by **capability or work type** rather than an ambiguous global flag.

## 6. Startup States and Transitions

A simple state model:

| State | Meaning | Behavior toward external requests |
| --- | --- | --- |
| **STARTING** | Loading or initializing components | Does not accept work needing unready features |
| **INITIALIZING** | Reading config, preparing resources/dependencies | May accept only startup status checks |
| **READY** | Meets published serving conditions | Can accept matching work |
| **DEGRADED** | Partial capability is restricted | Accepts only still-satisfiable work types, if policy allows |
| **DRAINING** | Stopping acceptance of new work | Completes or cancels in-flight work per policy |
| **FAILED** | Cannot complete init or hit unrecoverable error | Does not accept work; must report reason |
| **TERMINATED** | Exited | No longer serving |

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> INITIALIZING: Loader transfers control
    INITIALIZING --> READY: Mandatory conditions met
    INITIALIZING --> FAILED: Initialization failed
    READY --> DEGRADED: Partial capability lost
    DEGRADED --> READY: Capability restored
    READY --> DRAINING: Stop requested
    DEGRADED --> DRAINING: Stop in restricted state
    DRAINING --> TERMINATED: Cleanup complete
    FAILED --> TERMINATED: Post-error cleanup
    TERMINATED --> [*]
```

Actual states can be more complex, yet **entry conditions, exit conditions, and permitted behaviors** for each state must be clearly defined. For example, if readiness shifts from READY to DEGRADED upon losing an optional dependency, the application must define which requests remain processable and communicate that limitation to callers.

## 7. Readiness Differs from Liveness and Startup Checks

Three types of checks are commonly used in operations:

| Check | Purpose | Question |
| --- | --- | --- |
| **Startup check** | Determine whether the app completed its initial setup phase | Is startup still ongoing or finished? |
| **Readiness check** | Determine whether the app should receive more work | Can it currently serve this kind of request? |
| **Liveness check** | Determine whether the app can still make progress or needs recovery | Is the app stuck or in an unrecoverable state? |

For example, an application takes 45 seconds to load a data index. During this time:

- The process is alive.
- Startup is not finished.
- Readiness is not reached because queries cannot yet be processed properly.
- Liveness can still pass if index loading is making normal progress.

Once the index is ready, readiness becomes passing. If the application later deadlocks and ceases making progress, liveness can fail even though the process still exists.

**Do not use a single check for all three purposes.** If liveness fails solely because an external dependency is temporarily down, the supervisor might mass-restart applications when restarting does not fix the cause. If readiness checks only the PID, traffic may be routed to an unready application.

## 8. Synchronizing Startup with Other Components

An application often depends on components launched alongside the system: databases, message brokers, authentication services, filesystems, or remote config. There are multiple coordination approaches:

### 8.1. Startup Ordering and Dependency Declarations

A supervisor or service manager may know service A needs B started first. However, **B being started does not mean B is ready**. A database may have a running process while still recovering data or building indices.

Therefore, good orchestration combines startup ordering with readiness signals or minimal functional checks.

### 8.2. Bounded Retries and Backoff

If a dependency is not yet ready, the application can wait and retry. A policy should include:

- Per-attempt timeout.
- Increasing wait intervals or an appropriate retry schedule.
- Overall startup time limit or a documented long-wait policy.
- Distinguishing fixed configuration errors from transient errors.
- Logs and metrics showing which dependency is being awaited.

Infinite retries are not always appropriate. If configuration or credentials are invalid, waiting longer will not self-heal the application. If a dependency is temporarily still coming up, exiting immediately can trigger a continuous restart loop.

### 8.3. Parallel Initialization

Independent components can be initialized concurrently to shorten startup time. Yet a synchronization point is required before publishing readiness if all are essential. If one branch fails, the program must cancel or clean up branches that succeeded.

### 8.4. Lazy Initialization

Some components can be initialized when their corresponding feature is first used. This reduces startup work and avoids preparing resources never used. In return, the first request for that feature may be slow or fail during initialization.

If the application claims full readiness while a critical feature initializes only on the first request, evaluate whether readiness accurately reflects published capabilities.

## 9. End-to-End Example: Starting an Order Management Service

Suppose the software `order-service` needs to accept requests, read configuration, connect to a database, load a pricing rule set, and begin serving.

### 9.1. Startup Steps

1. **Supervisor requests launch:** passes artifact path, environment configuration, identity, and resource limits.
2. **System loads program:** creates process, maps code/data, prepares libraries, and transfers control to entry point.
3. **Runtime initialization:** prepares memory, logging, error handling, and work orchestration mechanisms.
4. **Application initialization:** reads configuration, validates credentials, loads rule set, and creates connection pool.
5. **Dependency check:** performs a minimal operation against the database; if unready, waits per policy.
6. **Set up serving endpoint:** opens socket, registers routes, or begins accepting messages.
7. **Publish READY:** only once mandatory conditions to process orders are met.
8. **Enter main processing loop:** accepts, validates, persists orders, returns results, and continues monitoring state.

### 9.2. Readiness Conditions Table

| Condition | Mandatory? | Why? | When unmet |
| --- | --- | --- | --- |
| Port and identity config valid | Yes | Cannot accept requests on right endpoint or permissions | Startup fails if config unrecoverable |
| Pricing ruleset loaded and valid | Yes | Every order requires accurate pricing | Not READY; report data/config error |
| Database connection can perform required operations | Yes | Recording orders is the primary function | Bounded retry or wait per policy |
| Minimum worker pool operational | Yes | Capable of processing requests | Not READY |
| Email service operational | No, if email is secondary | Orders can be recorded even if email notice is delayed | READY while reporting degraded email capability |
| Network port bound/listening | Yes for network-facing service | Provides connection intake point | Not READY |

Whether a condition is "mandatory" depends on the product contract. If the service cannot record orders when email fails, email becomes an essential dependency under that design. Do not treat this table as a rigid rule for every system.

### 9.3. Sequence Diagram

```mermaid
sequenceDiagram
    participant S as Supervisor / system
    participant L as Loader
    participant R as Runtime
    participant A as Application
    participant D as Database
    S->>L: Launch request
    L->>L: Load image and prepare context
    L->>R: Transfer control to entry point
    R->>R: Initialize execution-support components
    R->>A: Invoke application entry point
    A->>A: Read config and load rules
    A->>D: Check minimal operation
    alt Dependency not ready
        D-->>A: Cannot serve yet
        A->>D: Retry per timeout/backoff
    else Dependency ready
        D-->>A: Success
    end
    A->>A: Initialize workers and intake endpoints
    A-->>S: Publish READY
    S-->>A: Allow receiving traffic
```

In practice, an application might open its port before checking dependencies while remaining in an unready state so the load balancer withholds traffic. Or it may open the port only after achieving readiness. Both can be valid if behavior is clearly defined and requests never enter unprepared handling paths.

## 10. Startup Failures and Analysis Approach

| Symptom | Likely involved layer | Investigation direction |
| --- | --- | --- |
| Cannot create process | OS, permissions, artifact format | Paths, execute permissions, architecture, resources, and loader errors |
| Loader cannot load library | Linking and dependencies | Missing/wrong library version, ABI, search paths, relocations |
| Process exists yet fails to reach app logic | Entry point or runtime initialization | Early logs, init errors, environment config, startup callbacks |
| App starts then exits | Application initialization | Config, mandatory resources, unrecoverable errors |
| App runs yet stays NOT READY | Readiness conditions | Dependencies, pools, data, ports, overly strict criteria, or bad check |
| READY yet first request fails | Readiness not reflecting full capability or lazy init | Uninitialized features, unchecked dependencies, handling path bugs |
| Startup unusually prolonged | I/O, retries, parallel init, data loading | Time each step, timeouts, retry counts |
| Supervisor restarts continuously | Recovery policy or fixed error | Distinguish transient/permanent errors, backoff, restart limits, root cause |

### Diagnostic Procedure

1. **Identify the last reached milestone:** launch request, process creation, loader completion, entry point, runtime initialization, application initialization, or readiness.
2. **Read phase-by-phase logs:** record timestamps, active step, involved dependency, and root error code.
3. **Check the environment:** arguments, environment variables, working directory, permissions, libraries, resource limits, and endpoints.
4. **Check dependencies:** measure response time and run the minimal operation needed for functionality, not just ping or port checks.
5. **Check readiness criteria:** ensure conditions suffice for serving without overly depending on optional components.
6. **Inspect supervisor policy:** timeouts, restarts, backoff, and behavior when startup fails.
7. **Reproduce under control:** isolate whether failure stems from the artifact, loader/runtime, configuration, dependencies, or application logic.

## 11. Safety and Operational Notes

**Do not publish READY too early.** Receiving traffic before having sufficient resources can cause mass request failures or corrupted data writes. Readiness should reflect the ability to fulfill the service contract.

**Do not let startup wait indefinitely without observability.** If policy permits long waits, log progress, dependency status, and cancellation capability. If a deadline exists, define the outcome upon expiration.

**Keep configuration secrets confidential.** Startup logs are useful, yet must not print passwords, tokens, private keys, or the full environment. Log only config keys and necessary status.

**Initialization may repeat or fail midway.** Supervisors may attempt restarts. Initialization operations should avoid uncontrolled side effects when rerun; resources opened prior to an error must be cleaned up.

**Readiness does not replace per-request checks.** READY reflects conditions only at check time. A dependency can fail right afterward, so each operation still needs appropriate timeouts, error handling, and recovery mechanisms.

**Separate application state from process state.** The supervisor may see a running process while the application reports STARTING, DEGRADED, or DRAINING. Both views should be linked yet never collapsed into one.

## 12. Programs Not Using OS-Style Loaders

Control handoff and readiness still matter in other environments:

- **Host-driven programs:** the host loads a plugin or module, then invokes an initialization callback. The plugin is ready only when registering required services and resources succeeds.
- **Firmware/bare metal:** the CPU may start from a reset vector; startup code configures stack, clocks, memory regions, and devices before calling application logic. "READY" may be a status flag or hardware signal.
- **RTOS:** a startup task sets up resources and then signals the scheduler or manager task that the system is ready to accept work.
- **Finite jobs:** the entry point executes a pipeline, validates inputs, opens resources, and begins processing data only when input preconditions are valid. Readiness may be very brief or represented by advancing to the first processing step.

The common thread is that **execution start differs from readiness**. Every platform needs a way to determine when minimum conditions for subsequent work are met.

## 13. Self-Check

**Question 1.** The loader loaded the code and transferred control to the entry point. Is the application guaranteed to be READY?

**Answer:** No. The application may still need runtime initialization, reading config, preparing resources, and checking dependencies.

**Question 2.** A service has opened a network port yet has not connected to a mandatory database. Should it publish READY?

**Answer:** Usually no, if it cannot perform primary functionality without the database. Opening a port is only one of many readiness conditions.

**Question 3.** An application spends 30 seconds loading an index while making steady progress. Does an incomplete startup check mean liveness must fail?

**Answer:** No. Startup is incomplete, yet the application can still be alive and progressing. The three checks must serve distinct purposes.

**Question 4.** Does a library loaded while the application is running have the same startup entry point as a standalone executable?

**Answer:** Not necessarily. Libraries are usually loaded by a loader or host program as a component; the host may invoke initialization hooks/callbacks per its contract.

**Question 5.** An optional dependency such as an email-sending service fails. Must an order management application necessarily transition to NOT READY?

**Answer:** Not if the contract permits continuing to record orders without immediate email delivery. It can enter DEGRADED state and limit or defer notification functionality.

**Question 6.** Why should a supervisor not rely solely on process existence to put an application into load balancing?

**Answer:** The process can exist while the application has not finished initializing, is draining, or cannot serve. A readiness signal reflecting actual capability is required.

**Takeaway:** The **entry point** is where control begins per platform contract; **runtime/application initialization** prepares supporting components and functionality; **readiness** is achieved only when the application meets conditions to accept published work. Distinguishing these milestones enables controlled startup, avoids premature readiness reporting, and accurately diagnoses errors in the runtime of programs and software in general.
