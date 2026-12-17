# Setting Up the Environment and Checking Preconditions Before Execution

## 1. Where the Preparation Step Fits in the Program Lifecycle

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood broadly: the mechanisms and services that allow a **program or software** to be started, executed, use resources, and terminate. The principles in this lesson are **independent of programming language**, applying to native programs, VM-executed code, interpreted programs, server software, desktop applications, and embedded firmware.

Before processing main work, a program usually needs to prepare and check many conditions: whether the artifact matches the environment, whether configuration is valid, which resources are available, and whether dependent libraries and services meet requirements. This step is collectively called **environment setup and execution precondition checking** (*startup preparation / preflight checks*).

For example, a report-exporting program receives a data path and a destination host address. Its calculations may be completely correct, yet the job will still fail if the input file is unreadable, the destination directory is out of space, or the destination host address is invalid. Proper preparation helps detect errors that can be known early, brings the program into a clear state, and avoids starting work when mandatory conditions are unmet.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **conditions for loading/running a program** from **conditions for the program to be ready to serve work**.
2. Identify the responsibilities of the operating system, loader, runtime, application, and operational system during startup.
3. Design an initialization sequence for configuration, resources, and dependencies with error handling.
4. Choose appropriate checks for stable conditions versus conditions that can change during execution.
5. Explain the starting, ready, degraded, and failed states, along with the information that should be recorded on startup failure.

## 2. "Before Running" Has at Least Two Boundaries

The phrase **before running** can refer to two distinct milestones:

- **Before application code begins executing:** the environment may need to recognize the artifact format, create a process or execution context, lay out memory, load required libraries, and transfer control to startup code. An error at this stage can prevent the application from even printing its own error message.
- **After initialization code starts, but before performing main work:** the application may read configuration, validate inputs, establish connections, create queues, open devices, or determine that it is ready to accept requests. The program is already **running**, yet **not business-ready**.

A conceptual sequence:

~~~text
Artifact selected for execution
             |
             v
Environment recognizes and loads artifact
             |
             v
Prepare process context / execution engine
             |
             v
Initialize runtime per system architecture
             |
             v
Application loads and validates configuration
             |
             v
Initialize resources, check dependencies
             |
             v
Application ready to accept work
             |
             v
Process work and maintain state
             |
             v
Stop accepting, release, terminate
~~~

This diagram shows **responsibilities**, not a mandatory identical order on every platform. For example: some dynamic libraries are loaded at startup, while others are loaded on use; an execution engine may initialize before loading application modules; firmware may execute startup code directly on hardware without creating a process in the traditional OS sense.

The core point is not to equate **successful loading**, **process still alive**, and **application ready to perform its task**.

## 3. Who Is Responsible for Setting Up Which Conditions?

| Layer or Component | Common Responsibilities | Limits of Responsibility |
| --- | --- | --- |
| **Build/packaging tools** | Create artifacts, declare dependencies, target platforms, bundle assets | Cannot guarantee every real resource or service exists on the deployment machine. |
| **Operating system, firmware, or host platform** | Prepare execution space, platform resources, permissions, devices, or I/O interfaces | Does not inherently understand all application business requirements. |
| **Loader / execution engine** | Understand code format, check loadability, map code/data, locate entry point, resolve certain dependencies | Does not necessarily validate database connections or business input files. |
| **Runtime/support libraries** | Prepare structures for managing memory, tasks, exceptions, modules, or resources as designed | Cannot recover from every error, especially when the process died or external resources are lost. |
| **Application initialization code** | Load configuration, validate inputs, set up required dependencies, and determine ready state | Can only check what it has APIs and permissions to access; a passing check may become invalid later. |
| **Service manager/orchestrator** | Supply configuration and resources, enforce limits, monitor, restart, or replace running instances | Does not replace logic determining whether the program processed data correctly. |

In practice, one component may take on multiple roles. A virtual machine environment may both load code and provide the runtime. An embedded program may configure hardware itself before running application logic. Therefore, when saying "the runtime checked the condition," specify **which condition** and **which component checked it**.

## 4. Common Categories of Preconditions

Preconditions should be described as **observable requirements**. Avoid vague statements like "the environment works properly," because one cannot deduce from it what to check or how to handle failures.

| Category | Example Requirements | Possible Failures |
| --- | --- | --- |
| **Format and executability** | Compatible artifact, instruction set, runtime version, ABI, or VM | Unreadable format, missing loader, wrong architecture. |
| **Libraries and modules** | Required components provided and matching contract | Missing library, unresolved symbol name, incompatible version. |
| **Configuration** | Required fields present; types, value ranges, and inter-field relations valid | Missing address, out-of-range port, invalid timeout. |
| **Permissions and identity** | Process permitted to read/write resources, bind ports, or use devices | Access denied, unprivileged identity, rejected certificate. |
| **Filesystem and data** | Inputs readable; suitable storage location; valid format | Missing file, wrong permissions, insufficient disk space, corrupted data. |
| **Compute resources** | Memory, CPU, open file limit, disk space, or latency budget sufficient for demand | Allocation failure, quota exceeded, resource exhaustion. |
| **Network and services** | Target name, route, port, TLS, and required services available at required level | Name resolution failure, connection refused, timeout, authentication error. |
| **Devices and peripherals** | Supporting driver/interface, device present, usage permission, and matching parameters | Device busy, unplugged, incompatible. |
| **Time and trusted data** | Deadline measurement mechanism; wall clock and trust anchors meeting requirements if business logic needs them | Clock skew affecting certificates/timestamps; deadlines measured with an unsuitable clock. |

Not every program needs all categories above. A local tool may need no network; a headless server service may need no display device. **The list of conditions must derive from actual functionality and the deployment contract.**

## 5. Conditions of the Artifact and Execution Environment

One of the earliest checks is **whether the code to run can be understood and prepared by the environment**.

### 5.1. What Can Be Checked Before Application Code Runs

Depending on format and platform, the loader or execution engine can check:

- Whether the file or module has a valid and supported format.
- Whether the target architecture, instruction set version, or virtual machine version is compatible.
- Whether code and data sections can be mapped with appropriate access permissions.
- Whether the entry point or required initialization sequence can be determined.
- Whether libraries, modules, or symbols that must be resolved **at load time** are present and compatible.
- Whether loading policies or artifact verification, if required by the system, accept this artifact.

Here, **instruction-set compatibility** and **binary interface (ABI) compatibility** are two distinct issues. Two machines with the same CPU instruction set can still use different executable formats, calling conventions, or platform APIs. For intermediate code, runnability depends on the execution engine and the APIs/versions the module requires.

### 5.2. What Loaders Typically Cannot Infer

The loader does not necessarily know:

- Whether today's business data file is valid.
- What contract the payment service, database, or storage system is currently satisfying.
- What latency limit report-sending operations must meet.
- Whether execution is allowed to continue if an optional feature is missing.

Those decisions belong to **configuration, initialization logic, and the business contract**. A loadable artifact only proves a set of technical conditions was met; it does not prove the main work will succeed.

## 6. Setting Up Configuration Before Accepting Work

**Configuration** is the set of values adjusting how a program behaves in a specific environment—for example paths, service addresses, concurrency limits, timeouts, feature toggles, or identity settings.

Configuration can come from startup arguments, environment variables, configuration files, configuration services, defaults, or another platform mechanism. There is no rule requiring every program to use the same configuration source.

### 6.1. Necessary Principles

1. **Define sources and precedence:** if multiple sources exist, clearly specify which value wins; avoid outcomes depending on accidental ordering.
2. **Distinguish required from optional:** a missing required field is an error; optional fields may use clearly documented defaults.
3. **Validate types and value domains:** for instance, ports within valid range, positive timeouts, concurrency not exceeding allowed limits.
4. **Validate inter-field relationships:** for example, enabling security mode requires sufficient related parameters; mutually exclusive modes cannot both be active.
5. **Resolve paths against a defined context:** do not assume the working directory is always the program's directory.
6. **Do not expose secrets:** do not print passwords, private keys, or full tokens into logs when reporting configuration errors.
7. **Know which settings can change at runtime:** if reloading is supported, a validation and safe-application policy is needed; otherwise, configuration changes may require a restart.

Example configuration contract table for a report-processing service:

| Parameter | Required? | Validity Conditions | Meaning |
| --- | --- | --- | --- |
| Data source path | Yes | Specified; valid syntax, readable when needed | Identifies input data. |
| Output service address | Yes when remote sending is enabled | Formatted properly for supported protocol | Identifies report destination. |
| Concurrent task limit | Has default value | Positive integer within design bounds | Controls execution resources. |
| Processing deadline | Has default value | Positive duration with clear unit | Prevents tasks from running indefinitely. |
| Credentials | Depends on feature | Provisioned via matching identity and permission mechanism | Authorizes calling protected services. |

**Syntactic validity differs from practical usability.** A path that looks valid does not guarantee the file still exists when opened. A properly formatted service address does not guarantee connectivity at processing time.

### 6.2. Distinguishing Configuration from Runtime State

For example, "limit of 20 concurrent tasks" is a configuration parameter; "currently 12 tasks running" is **runtime state**. Similarly, a database address is configuration, while actual connections and transaction session states are runtime resources.

Separating these two kinds of information makes programs easier to restart, monitor, and adapt across deployment environments. Data that changes during execution should not be treated as immutable configuration.

## 7. Checking Conditions: What to Check Early, What to Check at Use Time?

A crucial question is **when to check**. One cannot put every check at startup and conclude conditions remain guaranteed throughout execution.

| Condition Type | Usually Appropriate Timing | Examples |
| --- | --- | --- |
| **Relatively stable compatibility** | At creation/load or before deployment | Supported runtime version, artifact format, ABI, mandatory modules. |
| **Purely evaluable configuration** | Very early in startup | Missing parameter, out-of-range port, conflicting configuration expressions. |
| **Resources needed for readiness** | During initialization and before accepting work | Opening required devices, creating storage area, establishing minimum connections. |
| **Mutable resources** | On every use operation; optionally probed at startup | File read permissions, disk space, network, devices, external connections. |
| **Optional dependencies** | When the feature is needed; can initialize on demand | Optional report exporter, auxiliary analytics system. |
| **Expensive or side-effecting resources** | Only when needed and under clear policy | Creating data tables, migrating storage schemas, calling metered services. |

### 7.1. The "Checked Once, Safe Forever" Trap

Suppose startup checks whether an input file exists:

~~~text
if fileExists(path):
    # The file may be deleted or have permissions changed here.
    openFile(path)
~~~

That is the window **between check and use** (*time-of-check to time-of-use*, TOCTOU). A passing check does not guarantee the use operation will succeed. In many situations, the right approach is to **open directly and handle errors**; if contention or file modification must be prevented, use appropriate locking, handles, or atomic operations genuinely supported by the platform.

Likewise, a successful database connection at 08:00 does not prove the connection is still healthy at 08:30. Startup checks help diagnose early, but **runtime error handling is mandatory** for dependencies that can change.

### 7.2. Do Not Turn Startup Checks into Destructive Operations

A connectivity check should only perform authorized, well-understood actions. It should not by default write/delete real data, alter database schemas, or execute business transactions just to test whether "the service works."

If startup must update data or system schemas, treat it as **a deployment/operational step with its own contract**: versioning, permissions, repeatability, and failure recovery. Do not casually lump it into a health check.

## 8. Initialization Order and Dependency Management

Initialization order must reflect **dependency relationships**, avoiding creating a component before the conditions it needs are ready.

Example of a service with components:

~~~text
Read config ──> Validate config
                     |
                     v
             Prepare resources
               /          \
              v            v
        Data store     Task processor
              \            /
               v          v
             Request listener
                     |
                     v
                Report ready
~~~

If the request listener begins accepting work while the data store is not yet usable, the application can produce input failures, half-done work, or hard-to-recover state. In some designs, the listener may open its port early yet **not declare itself ready**; in that case, clear rules are needed for rejecting or queuing requests.

### 8.1. Partial Initialization Failure

Suppose the program has opened files, created queues, and bound a network port, but then fails to connect to a mandatory dependency. Initialization must have a way to **close the allocated resources**, avoiding leaving a port occupied, temporary files abandoned, or connections hanging.

Common principles:

1. Track resources that initialized successfully.
2. If a subsequent step fails, close already created resources in an appropriate order (usually reverse initialization order).
3. Do not report ready while mandatory dependencies are missing.
4. Return a startup error specific enough for operators to identify the cause.

Distinguish **in-process resource cleanup** from **undoing external side effects**. Closing a connection is usually easier than undoing a sent email or a business transaction already accepted by another service. Effects that cannot be automatically reversed require dedicated handling rules.

### 8.2. Restarts and Safe Repeatability

Operational environments may start a process multiple times due to deployments, failures, or instance replacements. Initialization steps should avoid unintended effects if executed again, such as creating duplicate data or issuing payment commands twice.

If storage areas must be prepared or a shared resource registered, the design should check existing state, use stable identifiers, atomic operations, or **idempotency** rules suited to the system. Safe restarts cannot be guaranteed simply by "retrying all of main."

## 9. Pseudocode Example: Starting a Small Service

The example below focuses on **application initialization code after the environment has loaded the program**. This is language-neutral pseudocode; function names express design intent only.

~~~text
function startApplication(rawInputs):
    resources = []
    ready = false

    try:
        # Pure checks, no external resources opened.
        config = parseConfiguration(rawInputs)
        validateRequiredFields(config)
        validateRangesAndRelationships(config)

        # Open mandatory resources. The actual step can fail
        # even if prior checks succeeded.
        dataStore = openDataStore(config.dataLocation)
        resources.add(dataStore)
        verifyRequiredDataContract(dataStore)

        if config.requiresRemoteService:
            client = createRemoteClient(
                config.serviceAddress,
                config.connectionTimeout
            )
            resources.add(client)
            checkEssentialRemoteCapability(client, boundedDeadline)

        workerPool = createWorkerPool(config.maxConcurrentJobs)
        resources.add(workerPool)

        listener = createRequestListener(config.listenAddress)
        resources.add(listener)

        # Only transition to ready once mandatory conditions
        # to accept and process work are satisfied.
        beginAcceptingRequests(listener, workerPool)
        ready = true
        reportReady()

        runUntilShutdownRequested()
        return SUCCESS

    catch startupError:
        reportNotReady()
        logStartupFailureWithoutSecrets(startupError)
        return STARTUP_FAILURE

    finally:
        ready = false
        stopAcceptingNewWorkIfStarted()
        closeResourcesInReverseOrder(resources)
~~~

Points to read accurately:

- **parseConfiguration** and configuration validation steps can run as soon as the application starts; they create no external connections if they only parse data.
- **openDataStore** and **checkEssentialRemoteCapability** verify actual capability at a point in time; they do not promise the dependency will stay available forever.
- Checking a remote service needs a time bound so startup does not hang indefinitely.
- The **ready** flag describes business readiness. This state can change while the program runs, depending on health contracts and dependencies.
- When an error occurs, the application reports the error and releases opened resources. Whatever decides whether to restart the process (if needed) usually sits outside the process.

There is no requirement that every system open every connection upfront before reporting ready. Some systems create connections or load modules on demand; in that case, **readiness criteria** must align with the actual service level the application commits to.

## 10. Alive, Started, and Ready Are Different States

In long-running systems, state must be described clearly.

| Concept | Core Question | Examples |
| --- | --- | --- |
| **Loadable** | Can the environment understand and prepare the artifact? | Loader understands format, finds mandatory load-time dependencies. |
| **Starting** | Process/engine is running, but what is it preparing? | Loading config, opening data store, initializing queues. |
| **Liveness** | Is the process still operating per the chosen health signal? | Main control loop responds, not stuck unrecoverably. |
| **Readiness** | Can this instance accept and process the committed type of work? | Essential dependencies available to accept requests. |
| **Degraded** | Which features remain usable when a partial dependency is missing? | Can still read data, but remote report export is temporarily disabled. |
| **Stopping** | Has it stopped accepting new work and started handling remaining work? | Closing listener, waiting on tasks within limit, releasing resources. |
| **Terminated** | Has the execution session stopped? | Process returned exit code or was stopped by the system. |

An instance can be **alive yet not ready**. Conversely, a shallow health check may succeed while business functionality is broken. Hence each signal must define **what it proves**.

### 10.1. Startup Check, Readiness Check, and Liveness Check

- **Startup check**: tracks or confirms initialization completed to the expected point. Useful when startup can take time.
- **Readiness check**: decides whether new requests should be routed to this instance; may revert to unready when a mandatory dependency drops.
- **Liveness check**: indicates whether the instance is healthy enough by chosen criteria to keep existing or needs external recovery action.

These mechanisms are **operational concepts**; not every runtime provides all three check types or uses identical names. In an orchestrated environment, a monitor can use them to route traffic or trigger restarts. In a single-run application, exit code and error details may suffice.

### 10.2. Avoid Health Checks That Cause Overload

If every health check scans all data or makes deep calls across many services, the check itself can cause bottlenecks. Set timeouts, keep cost low, and pick conditions closely tied to what needs proving.

Do not let a failing optional service cause the whole program to be treated as down if core business work can still be served. Conversely, do not report ready if an essential dependency is broken.

## 11. When Preconditions Are Not Met: Stop, Wait, or Degrade?

How to handle this depends on **mandatory level**, **recoverability**, **time limits**, and **impact of continuing**.

| Situation | Common Appropriate Policy | Notes |
| --- | --- | --- |
| Invalid config or missing required field | **Fail fast** with clear diagnostics | Retrying the same bad config rarely helps. |
| Incompatible artifact or missing load-time dependency | Cannot start; report cause from loader layer | Application may not yet run to handle the error itself. |
| Unable to allocate essential resource | Fail startup or wait boundedly per contract | Clean up opened resources; avoid infinite retry loops. |
| Required backing service temporarily unavailable | Bounded/time-limited retry or let supervisor restart | Classify errors; avoid concurrent retries overloading the service. |
| Missing optional service | Allow degraded mode if specified | Must explicitly surface which features are unavailable. |
| Device disconnected while running | Transition state and handle at use time | Startup checks are insufficient. |
| Config containing secret is invalid | Report error type and non-sensitive config source | Never write secret values to logs. |

### 11.1. Retries Need Boundaries

When a dependency is temporarily unavailable, retrying can help, provided you specify:

1. **Which errors are worth retrying:** e.g., temporary connection exhaustion differs from invalid credentials.
2. **Total deadline and retry count:** avoid hanging startup forever.
3. **Delay between attempts:** backoff and jitter can reduce contention.
4. **Side effects:** retries must not accidentally create duplicate data or repeat transactions.
5. **Who owns retrying:** the application, support runtime, service manager, or orchestrator; avoid uncontrolled retries across multiple layers at once.

Success of one attempt does not prove the service will stay available forever. Retry policy during **operation** may differ from policy at **startup**.

### 11.2. Fail Fast Does Not Mean "Check the Entire World"

It is unnecessary to test every external service before letting a program run. If a dependency serves only a rare feature or can run in degraded mode, forcing a check at startup can lengthen time-to-ready and create unnecessary coupling.

A useful rule: **validate early what is stable and cheap to validate**, prepare essential resources for committed work, and **handle errors directly at use time** for things that can change.

## 12. Examples by Deployment Environment

The same kind of program can have different preconditions depending on where it runs.

| Environment | Notable Preparation and Checks | Common Pitfalls |
| --- | --- | --- |
| **Command-line tool** | Arguments, input files, read/write permissions, exit-code conventions | Assuming working directory or relative paths are always fixed. |
| **Server service** | Configuration, ports, resource limits, auth, mandatory service connections | Reporting ready before actually able to handle requests. |
| **Container or orchestrated environment** | Injected config, storage volumes, permissions, networking, health, and resource limits | Treating local data as persistent across instance replacements. |
| **Desktop application** | Bundled assets, user account permissions, I/O devices, user config files | Assuming all users have the same privileges and devices as the dev machine. |
| **Sandbox/browser environment** | Allowed APIs, permission grants, storage and network limits | Seeing an API in documentation without having permission to use it in context. |
| **Firmware/embedded device** | Clocks, memory, drivers, sensors, hardware state, watchdog if present | Assuming a full OS, filesystem, or background services exist. |

### 12.1. Run-Once File-Processing Tool

Suppose a program takes two arguments: input file and output file. A suitable sequence may be:

~~~text
Read arguments -> validate syntax
               -> open input file
               -> create appropriate temp output file
               -> process each record
               -> finalize and close files
               -> publish output via supported safe mechanism
               -> return success/failure code
~~~

There is no need to initialize network request listeners if the job does not require it. Still, checking file existence at startup does not replace error handling during reads/writes, as file state can change or storage can fill up.

### 12.2. Continuously Serving Request Service

A request-serving service needs configuration, a listening port, a task manager, and possibly a database. It should distinguish:

- **Can start:** process and runtime created successfully.
- **Internal components initialized:** task processor, listener, and shared resources ready.
- **Can serve work:** essential dependencies for the committed request types are usable.
- **Maintains readiness:** handles resource errors and updates state when dependencies stop meeting requirements.

If the database is mandatory for every request, do not report ready before conditions to process are met. If the app can serve static content without the database, degraded mode can be modeled and capabilities separated.

### 12.3. Embedded System Booting with the Device

In a controller device, preparation may include setting up memory, I/O pin states, clocks, communication buses, and checking sensors. If a mandatory sensor fails to respond, the program may enter a **device-designed safe state** instead of continuing to issue normal control commands.

Here, safety rules, timing bounds, and error reporting can outweigh trying to run full features. How a device enters a safe state depends on specific hardware and system requirements; no single behavior fits all devices.

## 13. Observability and Diagnostics When Startup Fails

A startup error has diagnostic value if operators know **which step failed**, **why**, and **what action can fix it**. A generic "startup error" message cannot distinguish misconfiguration from network loss or out-of-memory.

Information to record, when supported by the environment:

- **Stage:** artifact loading, runtime init, config validation, resource creation, waiting on dependency, or transitioning to ready.
- **Failure category:** invalid configuration, permission denied, incompatibility, insufficient resources, timeout, dependency failure.
- **Involved target:** config key name, resource group, or service; avoid leaking secret values and sensitive data.
- **Useful context:** app version, non-sensitive config view, platform error code, retry status, and timestamp.
- **Outcome:** program stopped, will retry boundedly, running degraded, or ready.

Example of a helpful message:

~~~text
STARTUP_FAILED
stage: initialize-storage
dependency: report-data-directory
reason: permission-denied
action: verify runtime identity and directory access
readiness: false
~~~

This is an illustrative format. Avoid putting paths containing private info, tokens, passwords, or full connection strings into messages if they might be collected and broadly shared.

**Observability limits:** if failure occurs before application code begins, application logs may not yet be active. Then inspect error output from the loader, host runtime, OS, or process manager. If failure occurs very early without logging infrastructure, only a platform exit code or signal may remain.

## 14. Common Misconceptions

**Misconception 1 — "Being able to load the artifact means the program is ready."**  
Successful loading only satisfies conditions at certain layers. Business config, connections, and mandatory resources may still not be ready.

**Misconception 2 — "All checks must finish before the program executes its first instruction."**  
Many checks can only run after the runtime and startup code have started executing. Distinguish **before application code executes** from **before accepting main work**.

**Misconception 3 — "Checking a resource once is enough."**  
File permissions, connections, devices, and services can change state at any time. Errors must be handled right at the use operation.

**Misconception 4 — "Every external dependency must be checked at startup."**  
Optional or on-demand dependencies can be initialized lazily. Overly broad checks can reduce availability and increase load.

**Misconception 5 — "Process alive means application healthy and able to take work."**  
Liveness and readiness prove different things; an app can still respond to health checks while unable to process requests needing a broken dependency.

**Misconception 6 — "Retrying until success will always fix the failure."**  
Misconfiguration, missing permissions, or incompatibility may not improve on retry. Infinite retries also stall startup and add load to dependencies.

**Misconception 7 — "Restarting the process automatically undoes all side effects."**  
File writes, sent messages, and external system actions may have already occurred. Explicit design for unfinished work and safe repeatability is required.

**Misconception 8 — "All pre-execution checks are the runtime's responsibility."**  
Some checks are performed by the loader or platform, some by the application, while provisioning and monitoring dependencies may belong to the operational system.

## 15. Knowledge Self-Check

### Scenario A: Missing Library

A program fails to start because the loader reports a missing mandatory library before application code executes. Should we try to handle this error inside the application's config-reading logic?

**Hint:** application code cannot be expected to handle an error occurring before it executes. It must be resolved in packaging, loading, dependency installation, or the deployment environment.

### Scenario B: Unready Service

A service process stays running and passes liveness checks, yet cannot query the database required for every request. Which state should it report?

**Hint:** if the database is a mandatory dependency to handle requests, the service is **not ready** even though the process is alive. Bounded waiting, limited retries, or stopping acceptance can be applied per design.

### Scenario C: File Vanished After Check

An application checks that an input file exists, yet gets an error when opening it. Was the earlier check wrong?

**Hint:** not necessarily. Resource state can change between check and use. Errors must be handled on open, alongside appropriate consistency/locking mechanisms if required by business logic.

### Scenario D: Secondary Feature Unavailable

An application provides two features: reading local reports and sending remote reports. The remote sending service is temporarily down. Must the entire application be prevented from starting?

**Hint:** depends on the business contract. If reading reports still provides value and is allowed to operate independently, the application can announce degraded mode or disable only the sending feature while handling errors when users select that feature.

### Scenario E: Restart After Failure

During initialization, an application creates a record in an external system and then the process terminates before saving local results. On restart, is repeating the exact same step safe?

**Hint:** not necessarily. One must know whether the external side already created the record, use a request identifier or appropriate deduplication mechanism, and design recovery for partially completed states.

## 16. Key Takeaways

**Environment setup and precondition checking** is the chain of work that brings an artifact and program into a state capable of performing its committed mission. Part occurs **before application code runs** (loading, compatibility, mandatory load-time dependencies); another part occurs **during application initialization** (configuration, resources, business dependencies, and readiness state).

To design a reliable startup phase, you need to:

1. **Clearly list mandatory and optional conditions**, who owns them, and when they are checked.
2. **Validate stable conditions early**, while handling errors at use time for mutable resources.
3. **Initialize in dependency order**, clean up resources on partial failure, and avoid side effects that cannot be safely repeated.
4. **Separate loadability, liveness, and readiness**, accepting work only when serving conditions are met.
5. **Diagnose accurately while protecting secrets**, applying stop, retry, or degrade policies suited to the error's nature.

These principles belong to **the lifecycle of programs and software in general**, independent of any specific language name or runtime product.