# Mapping from Program Artifacts to Execution Environment Layers

## 1. Lab Objectives

A program does not go straight from source code to the CPU. Before running, it may go through building, linking, packaging, and installation. At launch, a loader creates a process or execution context, loads dependencies, initializes the runtime, and the program then interacts with the OS, hardware, and external services.

This lab helps learners map that entire path. Rather than merely memorizing component names, learners will identify:

- Which artifact is produced at each stage.
- Which component reads, produces, or transforms that artifact.
- What conditions the target environment needs in order to load and execute.
- Which services the runtime provides to the program.
- Which resources belong to the runtime, process, OS, or external systems.
- Which layer an observed failure likely resides in and what evidence is needed to verify it.

This lesson belongs to the **Foundational Exercises** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independently of any programming language. In this module, "runtime" refers to the runtime of **programs and software in general**, not specific to any single programming language. Examples may include native executables, scripts, bytecode, virtual machines, containers, or services.

## 2. Learning Outcomes

After completing this lab, learners can:

1. Distinguish source, object, executable, library, bytecode, package, and container image.
2. Identify build host, target architecture, OS, ABI, and dependencies.
3. Describe what the loader does before the program's entry point runs.
4. Distinguish process, runtime, kernel, hardware, and external service.
5. Diagram the relationship between runtime tasks/workers and OS threads, handles, and resources.
6. Identify resources managed by the application/runtime versus resources managed by the OS.
7. Trace a startup path from artifact to the first request.
8. Isolate faults by identifying the first layer whose evidence violates its contract.

## 3. Scope and Approach

This is an exercise about **programs and execution environments in general**. Do not assume the program is written in a specific language, nor assume every program has a compiler, garbage collector, JIT, or container.

Some artifacts can be run directly by the OS loader. Others require an interpreter, virtual machine, browser engine, application host, or a specialized runtime. Include in your map only the components that actually exist in the system under analysis; do not add a layer just because another example has it.

For each exercise, record three categories of information:

- **Facts:** information provided in the scenario.
- **Inferences:** conclusions drawn from the facts and known contracts.
- **Needs verification:** things that cannot be concluded without logs, metadata, symbols, configuration, or measurements.

## 4. General Map from Source to Execution

The diagram below is a conceptual map. Some systems skip certain steps; some steps are combined or repeated.

~~~text
SOURCE AND INPUTS
    |
    v
BUILD TOOLCHAIN
    |  compiler / assembler / linker / packager
    v
BUILD ARTIFACTS
    |  executable / libraries / bytecode / scripts / metadata
    v
PACKAGE OR DEPLOYMENT UNIT
    |  dependencies / config / runtime / image / signature
    v
INSTALL OR DEPLOY
    |  files / permissions / environment / secrets
    v
OS OR HOST LOADER
    |  validate format / map / resolve dependencies / initialize
    v
PROCESS OR EXECUTION CONTEXT
    |  address space / threads / handles / security identity
    v
PROGRAM RUNTIME
    |  scheduler / memory services / libraries / I/O / timers
    v
OPERATING SYSTEM KERNEL
    |  CPU scheduling / virtual memory / files / sockets / devices
    v
HARDWARE AND EXTERNAL SYSTEMS
       CPU / memory / storage / network / GPU / database / broker
~~~

Do not read this diagram as a strictly linear sequence. For example, an interpreter may read a script after the process has already started; a JIT may generate machine code while the runtime is executing; a plugin may be loaded hours after startup; and external services may be called repeatedly throughout the lifecycle.

## 5. Distinguishing Artifact, Environment, and Runtime

| Concept | Question to answer | Examples |
| --- | --- | --- |
| Source/input | Where are the program and configuration described? | Source files, script, schema, build settings |
| Build artifact | What is the build output? | Object file, executable, shared library, bytecode |
| Package | What is distributed together? | Executable, dependency, metadata, config template |
| Deployment unit | What unit is deployed onto the execution environment? | Package, application bundle, container image |
| Execution environment | What conditions allow the program to run? | OS, CPU, ABI, libraries, permissions, quotas |
| Runtime | What services support the program while running? | Loader/runtime host, scheduler, memory, I/O, timers |
| OS kernel | How are system resources managed? | Process, thread, memory mapping, socket, device |
| External system | What state resides outside the process/host? | Database, broker, remote API, object storage |

A package does not necessarily contain a runtime. A container image does not contain the host kernel. A runtime library is not necessarily the entire runtime environment. Use names corresponding to the actual components present.

## 6. Inventory of Program Artifact Types

Before drawing the execution path, list the artifacts present:

| Artifact | Produced by | Read by | Notable compatibility requirements |
| --- | --- | --- | --- |
| Source | Developer or generator | Build tool/interpreter | Encoding, syntax, source version |
| Object file | Compiler/assembler | Linker | Object format, architecture, ABI |
| Executable | Linker or toolchain | OS loader/runtime host | Binary format, ISA, ABI, OS |
| Shared library | Linker/build pipeline | Dynamic loader/runtime | Architecture, ABI, symbol/version |
| Script | Developer/build/package | Interpreter or host | Interpreter/host version, API |
| Bytecode | Compiler/translator | Virtual machine | Bytecode format and VM capability |
| Runtime component | Runtime vendor/build pipeline | Loader or application host | Runtime version, architecture, ABI |
| Package manifest | Packager | Package manager/deployer | Platform identifiers, dependencies |
| Container image | Image builder | Container runtime | Image architecture, host kernel compatibility |
| Debug symbols | Build toolchain | Debugger/symbol service | Must match binary/build identifier |
| Configuration | Operator/deployer | Application/runtime | Schema, type, value, secret source |

Not every artifact appears in every system. Write "not applicable" if a type does not exist.

## 7. Build Host and Target Environment

The build host is the machine running the build tools. The target environment is where the artifact is intended to be loaded and executed. These two places may differ.

When describing the target, record:

- CPU architecture and ISA baseline.
- Word size/data model if it affects the binary interface.
- OS/platform and minimum version.
- Binary format.
- ABI and calling convention.
- Runtime/system library requirements.
- Device/driver or external capabilities if applicable.

A target should not be described merely as "Linux" or "64-bit." Such descriptions can omit architecture, libc, ABI, or minimum kernel requirements.

## 8. Loader and Startup Path

The loader or application host is responsible for preparing the executable for execution. Depending on the program type, these tasks may include:

1. Validating the executable format and architecture.
2. Creating a process or execution context.
3. Mapping executable segments, scripts, or bytecode.
4. Loading dynamic dependencies or the runtime host.
5. Resolving symbols and performing relocations when needed.
6. Setting up arguments, environment, working directory, and security context.
7. Running initialization routines according to contract.
8. Transferring control to the entry point or interpreter.

A failure before the entry point may prevent the application from having a chance to write its own logs. In that case, inspect OS loader messages, process exit status, package metadata, and dependency resolution.

## 9. Execution Environment Layers

Distinguish the following layers when building your map:

| Layer | Primary responsibility | Example questions |
| --- | --- | --- |
| Hardware | Execute instructions and provide devices | Does the CPU have the required ISA features? |
| Kernel | Manage processes, memory, scheduling, and I/O | Does the kernel support the syscall/driver? |
| OS userland | Provide loader, system libraries, and services | Are shared libraries/APIs the right version? |
| Process | Execution space and permissions of the program | Under which identity does the process run? |
| Program runtime | Support scheduling, memory, I/O, and lifecycle | Which tasks are waiting, which workers are running? |
| Application | Business logic and resource ownership | Who must commit, ack, or close? |
| External system | State and services outside the process | Has the remote transaction committed? |

Some runtimes are in-process libraries; some are separate host processes; some functions are provided by the OS. The map must record the actual deployment boundaries.

## 10. Map Template to Complete

Use this template for each system:

~~~text
SYSTEM:
PURPOSE:
BUILD HOST:
TARGET:

SOURCE / INPUTS:
BUILD TOOLS:
ARTIFACTS:
PACKAGE / DEPLOYMENT UNIT:
CONFIGURATION / SECRETS:

LOADER / HOST:
PROCESS / EXECUTION CONTEXT:
PROGRAM RUNTIME:
OS USERLAND:
KERNEL:
HARDWARE:
EXTERNAL SYSTEMS:

STARTUP ORDER:
RESOURCE OWNERS:
DEPENDENCY EDGES:
OBSERVABILITY:
KNOWN LIMITS:
UNVERIFIED ASSUMPTIONS:
~~~

## 11. Exercise 1 — Building an Inventory for a Native Tool

### Scenario

A team releases a command-line tool. The pipeline produces:

- An executable for Linux x86-64.
- An internal shared library.
- A sample configuration file.
- A package archive.
- A separate set of debug symbols.

The build host is Linux x86-64. The target host is also Linux x86-64, but runs an older distribution.

### Tasks

1. List each artifact and its role.
2. Identify which artifact is read directly by the OS loader.
3. Identify which dependencies must exist on the target machine.
4. List what metadata must still be known before concluding the package is compatible.
5. Explain why debug symbols must be kept matched to the executable version.

### Thinking Hints

Do not conclude compatibility based solely on the architecture name. Check binary format, ABI, libc/shared library versions, minimum kernel/OS requirements, and symbol requirements.

## 12. Exercise 1 — Reference Solution

1. The executable is the program being launched; the shared library is a dependency loaded by the loader; the sample config provides initial values; the package archive is the distribution unit; debug symbols serve symbolication and debugging.
2. The OS loader reads the executable. The dynamic loader may read the shared library based on dependency metadata. The package manager or installer reads the package archive and manifest, if present. The debugger/symbol service reads the debug symbols.
3. The target machine needs a compatible OS loader, the internal shared library matching the architecture/ABI, system libraries/runtime dependencies, and valid configuration. If the executable requires a newer libc symbol version than what is present on the target machine, startup may fail.
4. Needed metadata includes binary format, ABI, target triple, libc and symbol version requirements, minimum kernel/OS version, dependency list, package metadata, and ISA baseline.
5. Debug symbols contain mappings from instruction addresses to source/functions/types. If symbols come from a different build, addresses and line mappings may be wrong, leading to misleading stack traces or variable views.

## 13. Exercise 2 — Mapping Target Compatibility

### Scenario

An artifact is built for x86-64 and uses a new vector instruction extension. Users attempt to run it on three machines:

- Machine A: x86-64, new OS, CPU supports the extension.
- Machine B: x86-64, new OS, CPU does not support the extension.
- Machine C: ARM64, new OS, has a compatibility subsystem, though it is unknown whether it is configured.

### Tasks

1. Which machine can likely run natively based on the given facts?
2. Why might Machine B fail despite having the same architecture?
3. Why can we not conclude whether Machine C can run it?
4. Name two release strategies to support multiple CPUs.
5. What evidence confirms the right code path was chosen?

## 14. Exercise 2 — Reference Solution

1. Machine A can likely run natively if OS, ABI, and dependencies are also satisfied. Current facts do not yet verify those layers, so this is not an absolute conclusion.
2. The binary requires an instruction extension that CPU B does not support. When that code path is executed, an illegal instruction fault may occur.
3. ARM64 has a different ISA from x86-64. A compatibility subsystem or emulation must support the exact binary format, APIs, and behavior; the mere existence of the subsystem does not prove the entire program is compatible.
4. Build separate artifacts per architecture/ISA baseline; or package a baseline path together with an optimized path and perform runtime dispatch after checking CPU/OS capabilities.
5. Record CPU feature detection, dispatch decisions, and code paths executed; test on CPUs both with and without the extension. Do not infer solely from the CPU name.

## 15. Exercise 3 — Tracing Startup of a Program Requiring a Runtime Host

### Scenario

A package contains:

- An application entry script or bytecode.
- A runtime host.
- Two native libraries.
- A configuration file.

At startup, the operator sees the error "native module could not be loaded." No application logs exist yet.

### Tasks

1. Diagram the order in which components may be loaded before application logic runs.
2. Distinguish the runtime host from a native library.
3. List the layers that could cause a load failure.
4. Choose the evidence to collect before changing configuration.
5. Explain why having no application logs does not mean the application has no error.

## 16. Exercise 3 — Reference Solution

A possible startup path is: the OS loader launches the runtime host; the host reads the entry script/bytecode; the host loads the native libraries; the runtime initializes subsystems; only then does the application entry logic start. The exact order depends on the host.

The runtime host orchestrates or provides the execution environment for the script/bytecode. A native library is an auxiliary binary loaded via the loader or across an FFI boundary.

Layers that can cause errors include architecture mismatch, binary format, ABI/calling convention, missing transitive dependencies, unavailable symbol versions, file read permissions, loader search paths, and incompatible runtime extension APIs.

Collect the package manifest, host/runtime version, OS/architecture, native library metadata, dependency inspection, loader diagnostics, build IDs, and permissions. Only modify configuration after identifying which layer failed its contract.

Application logs may not exist yet because the error occurred in the OS loader, runtime host, or native module initialization before the application logger was initialized.

## 17. Exercise 4 — Mapping Tasks, Threads, and Resources

### Scenario

A service has:

- 2,000 logical tasks.
- 16 runtime workers.
- 18 OS threads in the process.
- 240 file descriptors/handles.
- 24 connection pool entries, of which 18 are active and 6 are idle.

### Tasks

1. Explain why 2,000 tasks do not equate to 2,000 OS threads.
2. Why can worker count differ from OS thread count?
3. Why do 24 pool entries not necessarily equal 24 active sockets?
4. Which metrics indicate whether the pool is saturated?
5. If handle count rises steadily while request rate is stable, what needs to be checked?

## 18. Exercise 4 — Reference Solution

1. The runtime can store tasks as logical work items and multiplex them onto workers. Tasks waiting on I/O do not need to hold a dedicated kernel thread.
2. The process may have threads for GC, I/O completion, runtime housekeeping, native libraries, or a main thread outside the worker pool.
3. A pool entry is an abstraction; an entry might lazy-connect, a wrapper may represent a session, a socket may be shared/proxied, or socket state in the kernel may still exist after the application closes it.
4. You need total/maximum, active, idle, pending acquires, acquire wait duration, lease duration, and timeout/failure rates. Knowing only active=18/24 is insufficient to conclude saturation.
5. Classify handles, check create/close rates, resource age, owners/call sites, exception/cancellation cleanup paths, socket/file/pipe breakdown, and process quotas.

## 19. Exercise 5 — Distinguishing Runtime Services from OS Services

### Scenario

An application uses a timer, worker pool, file stream, socket, and memory buffer. During shutdown:

- The runtime stops the scheduler.
- The application flushes the file stream.
- The application closes the connection pool.
- The process exits.
- The OS reclaims the address space and remaining handles.

### Tasks

1. Classify each action by its primary owner.
2. What can happen if the process is force-killed before flushing?
3. Why does OS reclamation of a socket handle not guarantee the remote session ended cleanly according to protocol?
4. Why should a finalizer not be used as the sole mechanism to close a database transaction?
5. Name one resource that can survive after process exit.

## 20. Exercise 5 — Reference Solution

The scheduler and worker pool belong to the runtime/application lifecycle. Flushing the file stream and closing the connection pool are application cleanup actions calling runtime/OS APIs. Process exit triggers OS reclamation of the address space and process-owned handles.

If force-killed before flushing, data remaining in application buffers may be lost. Data already sent to the kernel is also not guaranteed to be durable on storage unless the required durability APIs were used.

The OS manages the transport socket; a remote application session requires a protocol close, timeout, or server-side cleanup. A finalizer does not guarantee when it runs and may not run at all before forced termination; transactions require explicit commit/rollback.

Examples of resources that can remain: named temporary files, named shared memory, child processes, remote leases, database sessions until the server detects disconnect, or cloud resources.

## 21. Exercise 6 — Container Image and Host

### Scenario

An image is built for Linux/amd64, containing the application, native libraries, and userland dependencies. The deployment team tries running the image on a Linux/arm64 host.

### Tasks

1. Which components reside inside the image?
2. Which components still belong to the host?
3. Why does the image not carry its own kernel?
4. What are the options to run this workload?
5. If emulation is used, which layers need testing?

## 22. Exercise 6 — Reference Solution

An image typically contains the userland filesystem, application artifacts, runtime components, and package metadata. The host provides the kernel, CPU, devices, network, and container runtime.

Standard containers share the host kernel; an image does not package a guest kernel like a system VM does.

Options include building a native image for ARM64, publishing a multi-platform manifest, or using emulation/translation if the platform supports it and the workload can tolerate it.

If using emulation, test executable format/ISA translation, syscall behavior, native dependencies, performance, device access, signal behavior, and runtime/container engine support.

## 23. Exercise 7 — Plugins and ABI Boundaries

### Scenario

A host application loads a native plugin from an extension directory. Both the host and the plugin are built for the same CPU architecture, but with different compiler/toolchain versions. When calling a function that returns a struct, the host receives incorrect values.

### Tasks

1. Why is the same architecture not enough?
2. Which parts of the ABI should be checked?
3. Why can struct layout differ?
4. How can the boundary be redesigned for greater stability?
5. Which artifacts should be preserved for debugging?

## 24. Exercise 7 — Reference Solution

The same architecture only confirms the general instruction family. Host and plugin must also agree on calling convention, register/stack usage, type sizes, alignment, struct packing, symbol naming, exception/unwind conventions, and runtime ownership.

Struct layout can differ due to ABI, compiler flags, packing, alignment, enum size, or data model. A stable interface can use opaque handles, fixed-width fields, a versioned C-style interface, or serialization instead of exposing internal structs.

Preserve the host executable, plugin binary, matching debug symbols, build identifiers, toolchain/SDK versions, ABI documentation, plugin manifest, and runtime logs.

## 25. Exercise 8 — Fault Isolation by Layer

Match each symptom with the layer to check first. Multiple layers may be involved, so pick the place with the most direct evidence.

| Symptom | First suspected layer |
| --- | --- |
| A. OS reports invalid executable format |  |
| B. Process starts then reports missing shared library |  |
| C. Native plugin loads but passes corrupted struct data |  |
| D. Application runs but the first request times out acquiring a connection |  |
| E. Container runs on amd64 but fails to run on arm64 |  |
| F. Service has exited but temporary file still remains |  |
| G. Task queue grows while OS thread count stays stable |  |
| H. Process dies, remote operation outcome is unknown |  |

### Reference Solution

| Symptom | Layer to check first | Reason |
| --- | --- | --- |
| A | Binary format/architecture/loader | The OS cannot load the artifact yet |
| B | Dynamic dependency/loader search path | Dependency failed to resolve |
| C | ABI/data layout/FFI boundary | The two binaries interpret the interface differently |
| D | Runtime/application pool and dependency | Process is already running; failure is in resource acquisition or downstream |
| E | Image platform/ISA and host compatibility | Artifact target mismatches host or lacks emulation |
| F | Application cleanup/recovery | OS does not automatically delete named files with business semantics |
| G | Runtime scheduler/queue/worker | Logical task backlog can grow without changing thread count |
| H | External service/transaction semantics | Process exit does not determine remote side effects |

## 26. Capstone Exercise — Mapping an API Service

### Scenario

An API service is built and deployed as follows:

- Source is built on an x86-64 CI host.
- The pipeline produces an executable, two shared libraries, and debug symbols.
- The package contains the executable, native libraries, a config template, and a manifest.
- Deployment puts the package into a Linux container image for amd64.
- The container runs on a Linux host with a CPU quota and memory limit.
- The service uses a runtime worker pool, an async task queue, a database connection pool, and a remote message broker.
- Upon receiving a request, the service parses input, creates a task, calls the database, publishes a message, and returns a response.

During peak hours, the system exhibits these symptoms:

- Request latency increases.
- Task queue depth increases.
- Pool pending acquires increase.
- OS thread count remains nearly constant.
- Some messages are reprocessed after an instance restarts.

### Task A — Artifact Map

List source, build outputs, package contents, container image layers, debug symbols, and runtime dependencies. Record who produces and who consumes each artifact.

### Task B — Target Map

Record build host, target architecture, ISA baseline, OS/kernel requirements, ABI, shared library dependencies, image platform, and host constraints.

### Task C — Startup Map

Diagram the sequence from the container runtime starting the process, OS loader mapping the executable, dynamic loader resolving libraries, application runtime initializing the worker pool, loading config, connecting database/broker clients, through readiness.

### Task D — Request Map

Diagram a request from listener through admission, task queue, worker, connection pool, database, broker, and response. Mark where waiting or retries can occur.

### Task E — Resource Ownership

For tasks, workers, kernel threads, sockets, pool leases, transactions, message deliveries, timers, and buffers, record the owner, creation event, release event, and metrics to observe.

### Task F — Diagnosis

Propose at least three hypotheses for the increased latency. For each hypothesis, record supporting evidence, refuting evidence, and the next measurement to take.

## 27. Capstone Exercise — Reference Map

### Artifacts and Target

The executable and shared libraries are binary artifacts; the config template and manifest are deployment/config artifacts; debug symbols must match build identifiers. The image contains application/userland dependencies for Linux/amd64 while using the host kernel. The target must match ISA, ABI, loader, library versions, and minimum kernel features.

### Startup Path

~~~text
Container runtime
    |
    v
Host kernel creates process
    |
    v
OS loader maps executable
    |
    v
Dynamic loader resolves shared libraries
    |
    v
Application entry point
    |
    v
Runtime initializes scheduler/workers
    |
    v
Configuration and secrets loaded
    |
    v
Database and broker clients connect
    |
    v
Readiness becomes true
~~~

The exact order may vary if a runtime host or entrypoint shell is involved.

### Request Path

~~~text
Client
  |
  v
Listener / admission
  |
  v
Request task
  |
  v
Task queue
  |
  v
Runtime worker
  |
  +------> Database pool acquire
  |              |
  |              v
  |          Transaction/query
  |
  +------> Broker publish/ack
  |
  v
Response
~~~

### Hypotheses to Test

1. **Database pool saturation:** rising pending acquires may force requests to wait. Check active/idle/maximum counts, lease duration, query latency, and transaction cleanup.
2. **Worker starvation or queue overload:** rising queue depth while thread count stays flat may indicate workers are busy or blocked. Check worker utilization, task wait time, blocking calls, and event loop lag.
3. **Slow database or broker:** workers may be held up in remote I/O. Check downstream latency, timeouts, retries, and connection state.
4. **CPU quota throttling:** a steady thread count does not prove CPU capacity is sufficient. Check CPU throttled time, run queue, and CPU usage against quota.
5. **Message redelivery after restart:** messages were not acked or side effects occurred before ack. Check ack timing, lease/visibility timeout, idempotency keys, and transaction boundaries.

Current facts are insufficient to pick a single root cause. Correlate metrics, traces, logs, and resource snapshots over the same time window.

## 28. Artifact Map Template

Fill out this table for the system you are studying or operating:

| Artifact | Path/name/version | Target | Producer | Consumer | Evidence |
| --- | --- | --- | --- | --- | --- |
| Source/input |  |  |  |  |  |
| Object/bytecode |  |  |  |  |  |
| Executable |  |  |  |  |  |
| Shared/native library |  |  |  |  |  |
| Runtime component |  |  |  |  |  |
| Package/image |  |  |  |  |  |
| Config/manifest |  |  |  |  |  |
| Debug symbols |  |  |  |  |  |

## 29. Execution Layer Map Template

| Layer | Actual component | Conditions/limits | Evidence |
| --- | --- | --- | --- |
| CPU/ISA |  |  |  |
| OS/kernel |  |  |  |
| OS userland/loader |  |  |  |
| ABI/system libraries |  |  |  |
| Process/security identity |  |  |  |
| Program runtime |  |  |  |
| Application components |  |  |  |
| Container/VM/sandbox |  |  |  |
| External services |  |  |  |

If a layer does not exist, write "not applicable." If unknown, write "unverified" rather than guessing.

## 30. Dependency and Ownership Template

| Resource/dependency | Created by | Owned by | Used by | Release/cleanup | Failure if unavailable |
| --- | --- | --- | --- | --- | --- |
| Runtime worker |  |  |  |  |  |
| OS thread |  |  |  |  |  |
| File handle |  |  |  |  |  |
| Socket |  |  |  |  |  |
| Pool connection/lease |  |  |  |  |  |
| Transaction |  |  |  |  |  |
| Message delivery |  |  |  |  |  |
| Timer/event registration |  |  |  |  |  |
| Native buffer/device resource |  |  |  |  |  |

Ownership does not necessarily coincide with execution location. For example, a runtime worker may use a socket managed by the OS and a connection session held by the database server.

## 31. Startup Timeline Template

| Order | Event | Component | Input | Output/state | Failure signal |
| ---: | --- | --- | --- | --- | --- |
| 1 | Artifact selected |  |  |  |  |
| 2 | Process/container created |  |  |  |  |
| 3 | Executable loaded |  |  |  |  |
| 4 | Dependencies resolved |  |  |  |  |
| 5 | Runtime initialized |  |  |  |  |
| 6 | Configuration validated |  |  |  |  |
| 7 | External dependencies connected |  |  |  |  |
| 8 | Readiness enabled |  |  |  |  |
| 9 | First work accepted |  |  |  |  |

## 32. Fault Map by Layer

When troubleshooting an error, start from the symptom and find the first layer whose contract was violated:

| Failure stage | Example symptom | Evidence to collect |
| --- | --- | --- |
| Artifact selection | Wrong architecture selected | Package metadata, platform manifest |
| Loader | Executable fails to load | OS error, binary header, dependency list |
| Runtime initialization | Host/runtime fails to initialize | Runtime diagnostics, version, startup logs |
| Configuration | Wrong type, missing key, invalid range | Config source, schema validation result |
| Process/OS resource | Handle exhaustion, permission denied | OS counters, process identity, quotas |
| Runtime scheduler | Task backlog, worker starvation | Task/queue metrics, worker dump |
| Application | Incorrect logic or state transition | Application logs, traces, state snapshots |
| External dependency | Slow database/broker/API | Downstream telemetry, connection/session state |
| Cleanup/recovery | Orphan files, duplicate messages | Lifecycle logs, ack/transaction records, recovery audit |

Do not start by fixing a layer simply because it is familiar. Choose evidence capable of distinguishing between competing hypotheses.

## 33. Self-Check — Conceptual Questions

**Question 1.** How does an artifact differ from an execution environment?

**Question 2.** Why can a package install successfully yet the executable still fail to start?

**Question 3.** What role does the loader play before the application entry point runs?

**Question 4.** How does a runtime worker differ from a kernel thread?

**Question 5.** Why does a container image not replace the host kernel?

**Question 6.** Why might a runtime wrapper not correspond 1:1 with an OS handle?

**Question 7.** Why do database transactions and message acknowledgments belong to application/external semantics?

**Question 8.** When the task queue grows while thread count stays stable, what should be observed?

**Question 9.** Why must debug symbols match the binary?

**Question 10.** When an error occurs before application logs exist, which layers should be checked?

### Answer Hints

1. An artifact is something produced/packaged; the execution environment is the set of conditions and services needed to load, execute, and operate the artifact.
2. The installer only verifies that the package can be installed under package manager rules; the loader may still encounter architecture, binary format, ABI, or dependency mismatches.
3. The loader validates and maps the executable, resolves dependencies, sets up process state, and transfers control to the entry point/host.
4. A worker is a runtime unit used to execute tasks; a kernel thread is an execution entity managed by the OS scheduler. Multiple tasks can share workers/threads.
5. Containers typically share the host kernel; the image contains userland and application dependencies.
6. A wrapper may represent a logical resource, pool lease, or multiple states; an OS handle may also be shared or duplicated.
7. The kernel does not understand transaction or message delivery semantics; the database/broker and application contract determine commit, rollback, ack, or requeue.
8. Queue depth, runnable/waiting tasks, worker busy/blocked states, queue wait time, downstream latency, CPU quota throttling, and cancellations/retries.
9. Symbols contain mappings from addresses to source/types/functions; symbols from a different build can decode addresses and stacks incorrectly.
10. Artifact selection, OS loader, dynamic dependencies, runtime host initialization, permissions, and security policies.

## 34. Self-Check — Short Mapping Exercise

For any application of your choice, write at most one page answering:

1. What is the final deployed artifact?
2. Which inputs and build tools produced it?
3. What are the target CPU/OS/ABI/runtime dependencies?
4. Who loads the artifact and resolves dependencies?
5. What process or execution context is created?
6. What scheduler, memory, I/O, or lifecycle services does the runtime provide?
7. What threads, memory, handles, and network resources does the OS manage?
8. Which external systems hold state outside the process?
9. Which components does a request/job pass through?
10. If the process dies abruptly, what resources and side effects remain?

Mark each answer as **verified**, **reasoned inference**, or **unknown**.

## 35. Self-Assessment Rubric

| Criterion | 0 points | 1 point | 2 points |
| --- | --- | --- | --- |
| Artifact inventory | Missing most artifacts | Has main artifacts but lacks producer/consumer | Complete artifacts, producers, consumers, and evidence |
| Target compatibility | Only names OS | Has architecture/OS | Has ISA, ABI, loader, versions, and dependencies |
| Startup map | No ordering | Has main steps | Has loader, runtime init, config, and readiness |
| Layer boundaries | Mixes runtime with OS | Partial distinction | Distinguishes runtime/process/kernel/hardware/external |
| Resource ownership | No owners | Has owners for some resources | Has create/use/release and recovery owners |
| Diagnosis | Guesses causes | Lists a few hypotheses | Each hypothesis has supporting/refuting evidence |

Maximum total score is 12. The score helps highlight gaps; more importantly, never turn assumptions into facts.

## 36. Common Mapping Mistakes

| Mistake | Correction |
| --- | --- |
| Calling every deployed file an executable | Classify scripts, bytecode, libraries, manifests, configs, and packages |
| Treating a package as a runtime | Record what the package contains and which runtime is provided externally |
| Recording only OS, omitting CPU/ABI | Describe target architecture, ISA, ABI, and binary format |
| Assuming containers have their own kernel | Separate image userland from host kernel |
| Equating tasks with threads | Count logical tasks, workers, and kernel threads separately |
| Equating pool entries with sockets | Distinguish abstractions, leases, transport sockets, and remote sessions |
| Assuming process exit completes business work | Check transactions, messages, file durability, and remote state |
| Lumping all dependencies into one list | Draw a dependency graph and indicate load-time vs. runtime-time |
| Guessing from file names or extensions | Inspect actual metadata/headers/build identifiers |
| Fixing the first layer that comes to mind | Collect evidence distinguishing hypotheses first |

## 37. Map Completion Checklist

- [ ] Listed source and all distributed artifacts.
- [ ] Identified build host and target environment.
- [ ] Recorded architecture, ISA baseline, OS, ABI, and binary format.
- [ ] Listed dynamic/native/runtime dependencies.
- [ ] Identified package/image and metadata.
- [ ] Diagrammed loader/startup sequence.
- [ ] Distinguished process, runtime, kernel, and external services.
- [ ] Recorded resource owners and lifecycles.
- [ ] Distinguished tasks, workers, and kernel threads.
- [ ] Distinguished runtime wrappers, OS handles, and remote resources.
- [ ] Recorded relevant quotas/limits.
- [ ] Identified observability sources for each layer.
- [ ] Flagged unverified assumptions.
- [ ] Described failure paths and recovery paths.

## 38. Key Takeaways

When mapping from program artifacts to the execution environment, follow these questions:

1. **Where did the program come from?** Which sources, generators, compilers, linkers, and build inputs?
2. **What are the artifacts?** Executable, library, script, bytecode, runtime component, or package?
3. **What target is the artifact built for?** CPU/ISA, OS, binary format, ABI, and dependency versions?
4. **Who loads it?** OS loader, dynamic loader, interpreter, virtual machine, or application host?
5. **What execution context is created?** Process, address space, security identity, threads, and handles?
6. **What does the runtime provide?** Scheduler, memory services, I/O, timers, libraries, and lifecycle?
7. **What do the kernel and hardware do?** CPU scheduling, memory mapping, sockets, files, drivers, and devices?
8. **What state lives outside the process?** Databases, brokers, remote sessions, leases, and cloud resources?
9. **Who owns each resource?** Who creates, uses, closes, persists, or recovers it after a crash?
10. **Where is the evidence?** Build metadata, package manifests, loader logs, runtime metrics, OS counters, traces, and external telemetry?

A good map does not merely list component names. It describes artifact paths, target requirements, startup order, management boundaries, dependencies, ownership, and where evidence can be observed. When an error occurs, locate the first layer whose contract is unmet; when a process terminates, distinguish local resources reclaimed by the OS from business state or remote state requiring application cleanup and recovery.

For **the runtime of programs and software in general**, this mapping skill builds the foundation for understanding how programs are built, loaded, executed, consume resources, and operate in real environments — regardless of which programming language or technology stack is used.
