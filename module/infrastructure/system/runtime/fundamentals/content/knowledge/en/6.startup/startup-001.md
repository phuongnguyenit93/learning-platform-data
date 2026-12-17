# Startup Input Preconditions

## 1. Why Does a Program Need to Check Conditions Before Running?

A program may have already been built successfully and copied to the target machine, yet still fail to start. The target machine might be missing libraries, use an incompatible CPU architecture, lack permissions to read configuration, run out of memory, be unable to reach a required service, or hold an incompatible data state. These issues often surface only when the program is launched.

The **startup** process is the sequence of activities that brings a program from an inactive state to a state where it can perform work. For this sequence to succeed, the system needs a set of **input preconditions**: the right artifact, a compatible environment, sufficient resources, valid configuration, appropriate identity and permissions, and any external services or state that the program genuinely requires.

This lesson belongs to the **Startup** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtimes independently of any programming language. Here, runtime refers to the runtime of **programs and software in general**, not tied to any single programming language. The concepts apply to desktop applications, server services, background jobs, command-line tools, processes inside containers, or embedded software.

**Key takeaway:** a program can only start successfully when mandatory conditions at the deployment boundary are met. Not every dependency must be ready immediately at startup; one must distinguish between conditions essential for starting and conditions needed only when a specific feature is used.

## 2. Where Does Startup Begin and End?

In practice, the term "startup" can refer to different time spans depending on the perspective. For precise analysis, this lesson uses the following high-level milestones:

1. **Launch request**: a user, scheduler, service manager, or another system requests to start the program.
2. **Process/execution context creation and loading**: the operating system or host prepares the process, memory, code, and required components.
3. **Internal initialization**: the program reads configuration, sets up data structures, opens resources, and initializes the runtime or business components.
4. **Readiness check**: the program confirms that the capabilities needed for work are available for use.
5. **Begin accepting work**: the program accepts requests, executes tasks, or is considered ready by the orchestrator.

These milestones do not necessarily separate into five sequential phases in every system. Some programs have no separate readiness step; some services initialize while partially serving; some components are lazy-loaded upon the first request.

```mermaid
flowchart TD
    A["Receive launch request"] --> B["Check environment and mandatory preconditions"]
    B --> C{"Foundation conditions met?"}
    C -->|"No"| F["Halt startup and report error"]
    C -->|"Yes"| D["Create process / load code / set up runtime"]
    D --> E["Initialize configuration, resources, and components"]
    E --> G{"Essential capabilities ready?"}
    G -->|"Cannot continue"| F
    G -->|"Yes"| H["Mark as ready"]
    H --> I["Accept and process work"]
```

The diagram illustrates a service with a readiness check. For a command-line program, the final milestone may simply be starting to process arguments and executing the task; for a GUI application, it may be displaying the window and being ready to receive input.

**A successful startup does not mean every feature works perfectly.** A service might be ready to accept local data read requests while unable to send notifications because the notification service is temporarily unavailable. "Ready" must be defined according to the work the program commits to perform.

## 3. Map of Input Precondition Groups

There is no single checklist of conditions that applies to every program. They can be categorized into the following groups for systematic verification:

| Precondition group | What needs to be verified? | Examples |
| --- | --- | --- |
| **Artifacts and code** | Are files, packages, formats, and versions complete and intact? | Binaries, bytecode, modules, bundled assets |
| **Execution platform** | Are CPU, OS, ABI, host, and runtime compatible? | 64-bit architecture, OS version, matching engine |
| **Dependencies** | Are essential libraries, plugins, APIs, or services available? | Shared libraries, module loaders, databases |
| **Configuration** | Are parameters, paths, endpoints, and operating modes valid? | Config files, environment variables, listen ports |
| **Identity and permissions** | Under which identity does the program run, and does it have required permissions? | Service account, read/write permissions, capabilities |
| **Resources** | Are there sufficient resources to create and sustain execution? | RAM, process limits, file descriptors, disk space |
| **Data and state** | Are initial data, schemas, working directory, and storage state suitable? | Database schema, caches, temporary directories |
| **External services and connectivity** | Can mandatory services be reached? | DNS, databases, queues, authentication services |
| **Time and operational environment** | Do clocks, certificates, locale, or host policies meet requirements? | Time synchronization, unexpired certificates, time zone |

A condition should only be marked **mandatory at startup** if its absence prevents the program from fulfilling its initial commitment. Optional dependencies or those used only for a single feature can be checked later.

## 4. Artifact and Execution Platform Preconditions

### 4.1. Artifacts Must Exist and Be Loadable

Before a program actually executes code, the system must locate the artifact and the initial components required. Depending on the model, these may include:

- Native executables and referenced dynamic libraries.
- Bytecode together with a compatible virtual machine or engine.
- Source code/scripts together with an interpreter or a host providing the engine.
- Modules/plugins loaded by the program right during initialization.
- Mandatory resources such as schemas, seed data files, or certificates.

Artifacts must also be in the **correct format and intact**. A truncated, wrong-version, or tampered file may cause the loader to reject it or fail during processing.

### 4.2. The Platform Must Be Compatible

| Factor | Verification question | Consequence of mismatch |
| --- | --- | --- |
| **CPU architecture** | Does the artifact use an instruction set supported by the CPU? | Cannot load or executes unsupported instructions |
| **Operating system** | Is it the right platform and does it provide required system interfaces? | Missing APIs, wrong file formats, or different behavior |
| **ABI** | Are calling conventions, data layouts, and symbols compatible? | Linking/loading errors or undefined behavior |
| **Runtime/engine** | Is there an engine matching the required code format and version? | Cannot parse, verify, or execute code |
| **Host API** | Are the APIs the program calls provided? | Errors during initialization or when using features |
| **Protection policies** | Does the host permit loading or executing that component? | Rejected due to signatures, sandbox, or security policies |

These are preconditions for **executability**, not preconditions for business logic. A program can be algorithmically sound yet unable to start on an unsupported platform.

### 4.3. Startup Can Trigger Multiple Loading Layers

A binary may be loaded by the operating system first, after which the program loads libraries/plugins, engines, or modules according to configuration. Therefore, dependencies must be checked along the **actual startup chain**, not just the main file.

```text
Main artifact
    |
    v
Loader / host locates and loads code
    |
    v
Libraries and initialization components
    |
    v
Runtime / framework initializes
    |
    v
Application startup logic
```

This diagram shows a conceptual sequence; the exact order depends on the operating system, loader, runtime, and application architecture. A component may already be loaded at an earlier stage or loaded only on demand.

## 5. Configuration and Startup Parameter Preconditions

Configuration determines which environment and under which policies the program will operate. Configuration sources may include:

- Command-line arguments.
- Environment variables.
- Configuration files or deployment metadata.
- Configuration databases or configuration management services.
- Default values packaged inside the artifact.

A program must define a **precedence order** among configuration sources. If the same value appears in multiple sources, clear rules are needed to avoid one machine starting with one configuration and another machine starting with another.

### Common Configuration Checks

| Value type | Recommended check | Error example |
| --- | --- | --- |
| **Required/missing value** | Present and non-empty when required | Missing mandatory service address |
| **Data type** | Convertible and of the right type | Network port contains a non-numeric string |
| **Value domain** | Within supported bounds | Thread count is 0 while the system requires a positive number |
| **Path** | Exists, correct file/directory type, and accessible | Certificate config file not found |
| **Consistency** | Values do not contradict one another | TLS mode enabled but required certificate configuration missing |
| **Version compatibility** | Configuration matches application/runtime version | Configuration key removed in newer version |
| **Secrets** | Retrievable securely and not leaked in logs | Authentication token missing or invalid |

### Conceptual Configuration Example

```yaml
service:
  listen_address: "127.0.0.1"
  listen_port: 8080
  worker_count: 4

storage:
  endpoint: "storage.internal"
  connect_timeout_seconds: 5

features:
  report_export: true
```

This is only an example configuration, not a standard format for any specific product. Before starting, the program can validate that the port is valid, worker count is positive, endpoint is present, and timeout is within allowed bounds. If `report_export` is enabled but the feature's dependencies are only needed when a user exports a report, the development team must decide whether that is a **mandatory startup condition** or a **feature-level condition**.

### Secrets Are Not Ordinary Configuration

Passwords, tokens, private keys, and credentials should be obtained from an appropriate secrets management source. They should not be hardcoded in source code, error messages, startup logs, or observable command lines. During validation, logs should state the **secret name/config group and missing or invalid status**, without printing sensitive values.

## 6. Identity, Permissions, and Security Preconditions

A program typically runs under an **execution identity**: a user account, service account, container identity, platform principal, or an equivalent security context. This identity determines which resources the program can access.

Permissions commonly needing verification:

- Reading configuration files and startup resources.
- Writing to data, log, cache, or temporary directories.
- Opening network ports or using appropriate sockets.
- Accessing certificates, keys, or secret stores.
- Loading signed modules, plugins, or components.
- Calling APIs or services that require authentication.

**Least privilege** means granting only the permissions needed for the task, rather than running every program under an administrator account by default. An application that only needs to read configuration and write to its own data directory should not be granted arbitrary read/write permissions across the entire system.

### Distinguishing Permission Errors from Missing Resource Errors

A directory may exist while the process lacks read permission; a port may be valid while already in use by another process; a certificate may be present while the current identity is not permitted to read the private key. These cases differ in root cause and remediation.

| Symptom | Priority check |
| --- | --- |
| "Access denied" when reading configuration | Process identity, file permissions, ACL, sandbox |
| Cannot bind port | Port usage privileges, bind address, port conflict |
| Cannot read key/certificate | Path, permissions, format, and trust chain |
| Cannot load plugin | Code-loading permissions, signatures, host policy, compatibility |

## 7. Resource Preconditions

Even when code, runtime, and configuration are all valid, a program can still fail to start due to insufficient resources.

| Resource | Why startup needs it? | Signs of shortage |
| --- | --- | --- |
| **Memory** | Loading code, creating heap/stack, caches, and initial data structures | Allocation failure, process terminated by the system |
| **CPU** | Initialization, compilation/JIT, reading data, and running checks | Prolonged startup or timeouts |
| **Disk space** | Writing logs, creating temp files, caches, journals, or initial data | File creation failure, I/O errors |
| **File descriptors/handles** | Opening files, sockets, devices, or system resources | Handle limit exhausted, cannot open more resources |
| **Network ports** | Listening for requests or establishing connections | Port already in use, bind failure |
| **Threads/processes** | Creating workers and parallel components | Cannot create thread/process |
| **Platform limits** | Resources may be capped by containers, quotas, or orchestrators | Exceeded memory limit, CPU quota, process limit |

An application may need **sufficient initial resources** to start and a different amount to serve actual load. Meeting startup conditions does not guarantee the system has enough capacity for peak workload. Therefore, distinguish between *minimum startup resources* and *capacity under expected workload*.

### Resource Checks Can Cause Race Conditions

Checking that a "port is currently free" before opening it does not guarantee the port remains free when the program actually binds; another process could claim the port in between those two steps. Similarly, checking disk space before writing later does not guarantee disk space will not change.

Whenever possible, perform the **actual allocation/acquisition operation** and handle the result atomically rather than merely checking beforehand. A "preflight check" helps report errors early but does not replace handling errors at the moment the resource is used.

## 8. Data and Initial State Preconditions

Many programs require external state before operating:

- Data directories, index files, caches, or queues.
- Database schemas and data versions.
- Lock files, journals, or recovery metadata from a previous run.
- Configuration tables, tenant lists, certificates, or routing information.
- Synchronization state among components in a cluster.

Startup must determine which state is **mandatory**, which state can be **created fresh**, and which state needs to be **migrated** from an older version.

### Schema Checks and Data Migration

An application might require database schema version 5 while the target environment currently has version 3. The program needs a clear policy:

1. Refuse to start with a clear compatibility message.
2. Automatically run migration if permissions and a safe procedure exist.
3. Require a separate deployment step to run migration before the new application starts.

Do not arbitrarily modify critical data just because startup detects an old schema. Migrations can be long-running, require locks, carry rollback risks, and affect application versions running in parallel.

### Initialization Idempotency

Some startup operations may be re-executed after a process crash or orchestrator restart. **Idempotency** is the property that repeating the same operation under corresponding conditions does not cause unintended cumulative effects.

For example, creating a data directory if it does not exist can usually be designed to repeat safely. Conversely, inserting an initialization record without a deduplication key can create duplicate entries after every restart.

If startup needs to write data, create remote resources, or run migrations, consider the case where it **partially executes and then fails**.

## 9. External Service Preconditions and Dependency Ordering

An application may need authentication services, databases, DNS, queues, secret stores, or configuration services. However, not every external service needs to be ready before the application begins.

### Classifying Dependencies

| Dependency type | Definition | Startup handling |
| --- | --- | --- |
| **Mandatory immediately at startup** | Absence prevents the application from fulfilling its initial readiness commitment | Check connectivity/usability and stop if unmet |
| **Mandatory before a feature** | Only a specific business flow needs the dependency | Check when the feature is invoked or mark the feature unavailable |
| **Optional** | Absence does not disable core capabilities | Continue startup, record degraded status, and provide fallback if available |
| **Created or initialized alongside the system** | Dependency is created during the deployment workflow | Coordinate creation order and wait for genuine readiness |

### "Reachable" Differs from "Ready"

A database service may accept TCP connections before finishing schema initialization. An HTTP endpoint may return a success status code for a health check before having required data or dependencies. A queue may exist while the application account lacks publish permissions.

Therefore, dependency checks must match the **actual capability the application needs**, for example:

- Connects and authenticates successfully.
- Can read/write to the required data area.
- Schema is at a supported version.
- Can reach the endpoint and verify the certificate.
- Has permission to send/receive messages on the queue.

### Startup Order Is a Dependency Graph

```mermaid
flowchart TD
    OS["Operating system and host resources"] --> SEC["Configuration and secret sources"]
    OS --> DB["Data service"]
    SEC --> APP["Application"]
    DB --> APP
    APP --> READY["Readiness check"]
    MQ["Optional queue / notification service"] -.-> APP
    READY --> TRAFFIC["Accept work"]
```

Solid arrows depict mandatory dependencies in the example; the dashed arrow depicts an optional service or one used only by certain features. A large system may have multiple tiers, dependency cycles, or multiple replicas; avoid designing startup cycles without cycle-breaking mechanisms.

## 10. Readiness, Liveness, and Startup Checks

In orchestrated systems, three health-check concepts are typically separated:

| Check type | Question | Examples |
| --- | --- | --- |
| **Startup check** | Has the program completed its initial initialization phase? | Have configuration been read, baseline data loaded, and required migrations finished? |
| **Readiness check** | Can the program currently accept new work? | Are essential connections/capabilities available to process requests? |
| **Liveness check** | Is the process still alive and able to continue operating? | Is the event loop responsive, or is the process hung? |

Platforms may name or implement these differently. Avoid an overly strict readiness check that removes the application from service due to an optional service that does not affect core work. Conversely, an overly loose readiness check can cause the orchestrator to route load to a process not yet capable of handling it.

**Readiness is not synonymous with liveness.** A process may still be alive but not yet ready; a process may answer health checks quickly while a specific feature still fails due to an on-demand dependency.

## 11. Handling Unmet Input Preconditions

Not every missing condition should be handled the same way. Decisions must be based on criticality, retryability, and risk of side effects.

| Situation | Typically appropriate response | Reason |
| --- | --- | --- |
| Wrong artifact format or architecture | Stop immediately, report clear error | Retrying will not make the binary compatible |
| Missing mandatory configuration | Stop and name the missing config key | Running with guessed values can cause wrong effects |
| Temporary service unavailability | Retry with limits, backoff, or wait per orchestration | Service may not be ready immediately |
| Optional service unavailable | Start in degraded mode if contract allows | Core functionality can still operate |
| Permanent lack of permissions | Stop and require fixing policy/identity | Repeated retries will not resolve permissions |
| Temporary resource shortage | Report resource clearly, may retry per policy | Situation may change after load decreases |
| Incompatible schema | Stop safely or run approved migration procedure | Avoid data corruption |

### Fail Fast and Retry

**Fail fast** is appropriate when a condition cannot self-heal within a reasonable wait: wrong format, wrong required version, missing configuration with no safe default, or missing permissions.

**Retry** is appropriate for potentially transient errors: a dependent service just starting up, flaky network connections, or resource limits being freed. Retries should include:

- A deadline or maximum number of attempts.
- Increasing wait intervals (*backoff*), optionally with jitter so multiple processes do not retry simultaneously.
- Distinguishing transient errors from configuration/permission errors that cannot resolve themselves.
- Sufficient logs and metrics to observe waiting progress.
- A cancellation mechanism when the startup request is aborted.

Do not retry indefinitely at very short intervals. Many instances retrying simultaneously can create a **thundering herd**, overloading a recovering service even further.

### Degraded Mode

If a non-essential component is missing, the program can operate with a reduced set of features. For example, an application still serves cached data while the analytics service is temporarily down, while marking the analytics feature unavailable.

Do this only when:

1. Degraded behavior is clearly defined and safe.
2. Users or the orchestration system know which features are restricted.
3. It does not silently return wrong data or acknowledge unperformed work.
4. There is a way to recover when the dependency returns.

## 12. Distinguishing Pre-Startup, During-Startup, and Post-Readiness Errors

When an error is observed helps narrow the scope, though it is not enough to conclude the root cause. The following table can be used:

| Timing | Examples | Precondition group to check |
| --- | --- | --- |
| **Before process creation** | Executable or launch command not found | Paths, execute permissions, orchestrator configuration |
| **During loading** | Loader cannot find library, engine rejects bytecode | Artifacts, format, ABI, runtime, and dependencies |
| **During internal initialization** | Cannot read config, cannot create data directory | Configuration, permissions, resources, data state |
| **During readiness check** | Database not ready or authentication failed | Mandatory dependencies and retry policy |
| **After readiness** | Report export feature cannot load plugin | Late-loaded dependencies, permissions, feature configuration |
| **After running for a long time** | Handles exhausted, disk full, certificate expired | Dynamic resources, credential lifecycle, environment state |

An application can complete startup and fail later because resources gradually deplete. Conversely, a service connection error appearing during startup may only be a transient condition, not an artifact error.

## 13. End-to-End Example: Starting an Order Processing Service

Suppose a service needs to read configuration, authenticate with a database, load business rules, and accept HTTP requests. A notification service is used only when an order needs to send a notification.

### Mandatory Conditions for Readiness

- Compatible artifact and runtime/host.
- Valid endpoint, listen port, and identity configuration.
- Secret source readable and database authentication succeeds.
- Order schema at a supported version.
- Sufficient memory and resources to create workers.
- Listen port can be bound.

### Conditions That Can Be Deferred

- Notification service, if the application can accept processing orders without sending notifications immediately and has a mechanism to persist resend requests.
- Report export component loaded only when an export request arrives.
- Cache can be warmed up after readiness, if the processing path does not yet require the cache or has a safe fallback.

### Illustrative Sequence

```mermaid
sequenceDiagram
    participant Host as Host / orchestrator
    participant App as Order service
    participant Secret as Secret source
    participant DB as Database
    participant Notify as Notification service
    Host->>App: Launch process
    App->>App: Load code, read and validate config
    App->>Secret: Fetch credentials
    Secret-->>App: Secret / error status
    App->>DB: Connect, authenticate, check schema
    DB-->>App: Check result
    App->>App: Create workers and bind port
    App-->>Host: Readiness achieved
    Host->>App: Send order request
    Note over App,Notify: Check this dependency only when sending a notification
    App->>Notify: Send notification
    Notify-->>App: Result
```

If the database is not ready yet, the service can wait with bounded retries and stop if the deadline expires. If the notification service is temporarily unavailable while the system has a safe retry queue, the order service can still achieve readiness. If there is no way to store or reprocess notifications and the business requires synchronous sending, it may need to be a readiness condition.

This example shows that **mandatory status depends on the business contract and resilience capabilities**, not merely on whether a service exists.

## 14. Pre-Startup Checklist

A general checklist useful when designing startup or investigating failures:

- [ ] **Artifacts:** files/packages are the right version, intact, and readable.
- [ ] **Platform:** CPU, OS, ABI, host, and runtime are compatible.
- [ ] **Code dependencies:** mandatory libraries, modules, and plugins are present and loadable.
- [ ] **Configuration:** mandatory values exist, have the right type, are in domain, and are consistent.
- [ ] **Secrets:** credential source is accessible; sensitive values are not logged.
- [ ] **Identity:** the process runs under the expected principal.
- [ ] **Permissions:** file read/write, port opening, and required API access are permitted.
- [ ] **Resources:** RAM, CPU, disk space, handles, and process limits are sufficient for startup.
- [ ] **Data:** schema and initial state are compatible; migrations have a safe procedure.
- [ ] **Services:** mandatory dependencies satisfy required capabilities, not just network reachability.
- [ ] **Readiness:** readiness criteria accurately reflect the work that can be accepted.
- [ ] **Observability:** logs, metrics, and error messages help identify unmet conditions without exposing secrets.

The checklist is a design tool, not a requirement for every program to verify every item. Skip irrelevant items and add software-specific conditions.

## 15. Designing Useful Startup Error Messages

A message like "Application failed to start" is insufficient to help operations find the root cause. A good message should indicate:

- **Failed stage**: code loading, configuration validation, resource creation, or readiness check.
- **Unmet condition**: missing configuration key, unreachable endpoint, incompatible schema.
- **Severity**: mandatory, optional, or retryable.
- **Next action**: check permissions, add configuration, upgrade runtime, or wait for dependent service.
- **Correlation ID** or safe diagnostic info to link logs across components.

Example:

```text
Startup blocked
Stage: dependency-readiness
Dependency: order-database
Reason: authentication rejected
Retryable: false
Action: verify service identity and credential configuration
```

This is an example message format, not a log from a real system. Do not log passwords, tokens, private keys, or full connection strings containing secrets.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "If the build succeeded, the program will definitely start." | A build does not verify all target machine conditions, permissions, data, and services. |
| "Every external service must be running before the application starts." | Only dependencies essential for the initial committed capability are needed at startup; feature dependencies can be deferred. |
| "Being able to ping the host means the service is ready." | Network connectivity does not prove authentication, permissions, schema, or business capability are ready. |
| "If the process exists, the application is ready." | The process may still be loading code or initializing, not yet able to accept work. |
| "Readiness and liveness are the same check." | A process can be alive yet not ready to accept load. |
| "Checking resources once is enough." | Resources can change between check time and use time; handle actual allocation results. |
| "Missing any optional service must halt startup." | It can start in degraded mode if the contract allows and status is clearly published. |
| "Retrying always fixes startup errors." | Version mismatches, wrong permissions, or missing config usually do not self-resolve; retries need limits. |
| "Startup is only loading the executable into memory." | Startup can also include configuration, resources, data, connectivity, and readiness checks. |
| "Once ready, the application can no longer hit dependency errors." | Late-loaded dependencies, credential expiration, or service disconnects can still cause errors later. |

## 17. Self-Check

**Question 1.** An application builds successfully, but the target machine lacks the runtime needed to execute bytecode. Which precondition is unmet?

**Question 2.** A service can handle local data lookup requests, but the email-sending service is down. Must the entire application necessarily be marked not ready?

**Question 3.** A dependent endpoint succeeds on TCP connection, but the application account lacks permission to read data. Which check is missing?

**Question 4.** The process already exists but is still loading plugins and creating workers. Can we conclude it is ready?

**Question 5.** A program checks that a port is unused, yet binding fails because another process just claimed the port. Why does a preflight check not guarantee the outcome?

**Question 6.** A startup script writes an initialization record to the database. The process crashes right after writing but before reporting readiness; when restarted, what issue must be considered?

**Question 7.** A service depends on a database that has just started. What retry strategy is more reasonable than trying to connect continuously without limits?

### Answer Hints

1. **Platform/runtime precondition** is unmet: the target machine needs a compatible engine, or the artifact must be packaged without relying on an external engine.
2. **Not necessarily.** If sending email is not part of the immediately committed core capability and a safe handling mechanism exists, the application can be ready with the email feature in a degraded state.
3. Check **authentication and business/resource access permissions**, not just network connectivity.
4. **Insufficient evidence.** Process existence does not mean initialization is complete; readiness criteria must be checked.
5. Because resource state can change between two points in time; this is a **race condition**. The actual bind result must be handled.
6. Ensure the initialization operation is **idempotent** or has a mechanism to detect/recover partially executed state to avoid creating duplicate data.
7. Use **bounded retries**, backoff (and jitter if there are multiple instances), distinguish transient errors from configuration/permission errors, and stop when the deadline expires.

## 18. Takeaways for Subsequent Runtime Topics

When evaluating startup input preconditions, ask in order:

1. **Are the code and artifacts right?** Are format, version, integrity, and code-loading dependencies met?
2. **Can the platform execute it?** Are CPU, OS, ABI, host, and runtime compatible?
3. **Can the program establish its context?** Are configuration, secrets, identity, permissions, and resources sufficient?
4. **Is the initial state usable?** Are required data, schema, caches, and resources ready?
5. **Which dependencies are truly mandatory?** Which must be ready immediately, and which can be deferred or run degraded?
6. **When is the program considered ready?** Are readiness criteria clear and observable?

For **programs and software runtimes in general**, startup is the intersection of artifacts, execution platform, configuration, security, resources, data, and external services. Properly classifying mandatory conditions, retryable conditions, and feature-only dependencies enables programs to start safely, operate smoothly, and be easily diagnosed when deployed across different environments.
