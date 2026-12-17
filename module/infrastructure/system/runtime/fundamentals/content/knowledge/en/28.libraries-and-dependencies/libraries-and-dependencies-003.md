# Required, Optional, and On-Demand Dependencies

## 1. Why classify dependencies?

A program rarely operates using only its own code and resources. During startup or when performing a function, it may require libraries, external services, the operating system, devices, plugins, configuration, or data provided by other components. Those components and conditions form the program's **dependencies**.

Not every dependency plays the same role. A cryptographic library may be required for the service to start; a charting library may be needed only when the user opens a reporting feature; a specialized format-export plugin may not be installed on every machine. If the runtime treats them all identically, the program might fail to start over a secondary feature, load too many unnecessary components, or discover a missing critical dependency only after already accepting requests.

Three common classifications:

- **Required dependency:** the committed feature or operational scope cannot execute properly without the dependency.
- **Optional dependency:** the program can still deliver its core functionality when the dependency is absent, provided the limitations are disclosed and handled properly.
- **On-demand dependency:** loaded, initialized, or connected only when the feature requiring it is used.

These three categories describe related aspects that are not mutually exclusive. A dependency may be both required for a feature and loaded only when that feature is invoked. An optional dependency may likewise be preloaded or loaded on demand.

In **RUNTIME_FUNDAMENTALS**, runtime refers to the mechanisms and services supporting the execution of **programs and software in general**, not tied to any single programming language. This lesson examines dependencies at the level of program architecture, execution environment, and software lifecycle; the concepts apply to services, desktop applications, background tools, embedded systems, and plugin-based software.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish libraries, dependencies, services, plugins, and managed resources.
2. Identify which dependencies are required, optional, or needed only when a feature is invoked.
3. Distinguish necessity requirements from loading and initialization timing.
4. Read a dependency graph and recognize direct, transitive, conflicting, or cyclic dependencies.
5. Design capability, version, and compatibility checks prior to use.
6. Choose how to handle missing, incompatible, or mid-execution failing dependencies.
7. Manage security, packaging, environment reproducibility, and dependency lifecycles.

## 2. Library and dependency are not synonymous

A **library** is a component that provides code, data, or functionality usable by a program. A library can be linked into the program, loaded at runtime, or invoked through a service interface.

A **dependency** is any component, condition, or resource that a feature relies on to operate properly. Thus, a library is only one type of dependency.

Examples of dependencies:

- Libraries providing encryption or compression capabilities.
- Database services or authentication services.
- Operating system services providing sockets, timers, or file permissions.
- Plugins adding import/export formats.
- Drivers and hardware devices.
- Configuration files, schemas, certificates, or datasets.
- DNS services, message brokers, or APIs from external systems.

A program can depend on an operating system capability without installing a separate library. Conversely, a library may be packaged with a program yet not every execution path needs to load or initialize it.

### 2.1. Dependencies across multiple layers

They can be grouped by provider:

| Layer | Examples | What to verify |
| --- | --- | --- |
| **Runtime/platform** | System services, platform APIs, execution environment | Version, permissions, availability |
| **Library** | Cryptography, image processing, data parsing components | API/ABI, version, architecture, license |
| **Service** | Database, API, broker, identity provider | Endpoint, authentication, availability, protocol |
| **Plugin/extension** | Report exporter, adapter, extension module | Compatibility, trusted source, enabled status |
| **Resource/data** | Config files, schemas, models, certificates | Existence, format, permissions, integrity |
| **Device/driver** | Camera, GPU, peripherals | Driver, permissions, device state |

### 2.2. Dependencies can be capabilities or conditions

A feature can depend on having a camera device, not merely on a library. An operation may require directory access permissions or a configuration variable. These conditions must also be checked and expressed in the operational contract.

## 3. Three classifications: necessity and activation timing

Required, optional, and on-demand are often misunderstood as three peer choices. In reality, there are two separate questions:

1. **Necessity:** without the dependency, can the feature or program still satisfy its contract?
2. **Activation timing:** is the dependency loaded/initialized at startup or only when needed?

| Necessity | Eager activation | On-demand activation |
| --- | --- | --- |
| **Required for core application** | Check/load at startup; if missing, cannot serve properly | May be deferred if the program has a valid startup state before accepting features needing the dependency |
| **Optional or required only for one feature** | Can be detected early and toggle the feature on/off | Loaded only when a user or request invokes the feature |

### 3.1. Required does not necessarily mean loading immediately at process start

A service may start in administrative or health-check mode while a specialized feature is not yet activated. That feature's dependency remains required for the feature, yet is not necessarily a precondition for the entire process to start.

It is important to distinguish:

- **Startup requirement:** without the dependency, the application cannot enter a ready state under its contract.
- **Feature requirement:** without the dependency, a specific feature cannot operate.
- **Request-time requirement:** only a specific request type requires the dependency.

### 3.2. Optional does not mean unimportant

A dependency may be optional for core functionality yet critical for a specific user group. If it is absent, the application must disclose which feature is disabled and must not pretend the output is still complete.

### 3.3. On-demand describes timing, not importance

A library may be loaded only when decoding a particular format, yet once that format is chosen, the library is required. On-demand avoids overhead when a feature is unused; it does not turn a missing-dependency failure into an ignorable error.

## 4. Required dependencies

A dependency is required when its absence prevents the program or a committed feature from functioning properly.

Examples:

- Authentication service required for endpoints that verify identity.
- Decoder library required to read a data format the product commits to supporting.
- Schema required to interpret stored data.
- Storage service required to commit a transaction.
- Driver required for a specific device-control feature.

### 4.1. Defining the required scope

Do not label a component as required simply because it is referenced somewhere in the code. Ask:

- Is it required for the entire process or only one feature?
- Is it required for startup or only before serving specific request types?
- Can an equivalent component substitute for it?
- If the dependency is lost after startup, what scope is impacted?
- Can the system continue in degraded mode while preserving its contract?

### 4.2. Checking early

For startup requirements, verify presence, version, permissions, configuration, and required connectivity before marking the application ready.

~~~text
startup():
    verifyRequiredRuntime()
    verifyRequiredLibraries()
    verifyRequiredConfiguration()
    verifyRequiredServices()

    if anyRequiredCheckFailed:
        reportStartupFailure()
        stopStartup()

    markReady()
~~~

This is pseudocode. Checking dependency connectivity may require timeouts and dedicated policies; never allow startup to block indefinitely.

### 4.3. Do not check merely "existence"

A library may be present yet lack a required API; a service may respond yet speak the wrong protocol; a schema may exist yet be an incompatible version. Required dependencies must be checked by capability and contract, not merely by name or path.

### 4.4. When a required dependency is lost after startup

A required dependency may become unavailable after the service is already running. The application must transition appropriately:

- Pause accepting requests that need the dependency.
- Mark readiness as failing if the service cannot serve its contract.
- Perform bounded retries or reconnects for transient errors.
- Preserve data and transaction state.
- Report errors to the caller without returning fabricated results.

Not every lost dependency requires terminating the entire process; dependency scope and recoverability determine the response.

## 5. Optional dependencies

An optional dependency supports additional functionality but is not needed for the application to deliver its committed core.

Examples:

- A plugin exporting a rarely used report format.
- A thumbnail-generation library when viewing the original content still works.
- A recommendation service that enhances user experience without affecting primary operations.
- Integration with hardware not present on every machine.
- An optional telemetry-reporting component.

### 5.1. Defining fallbacks

When an optional dependency is absent, the program must know what it can do:

- Hide or disable the affected feature.
- Display a notice that the feature is unavailable.
- Use a tested alternative implementation.
- Return a degraded result with disclosed limitations.
- Skip secondary work that does not affect core business logic.

### 5.2. Fallbacks must preserve semantics

For example, if a thumbnail library is missing, the application may display the original image. However, if an authorization service is unavailable, it must never automatically allow access just to preserve UX. Optionality must be evaluated against safety and business contracts.

### 5.3. Do not turn required-dependency errors into optional ones

A component may be packaged optionally yet become required once a feature is enabled. If a user activates that feature while the dependency is missing, report a clear error; do not silently ignore it and return incomplete results.

### 5.4. Degradation must be observable

Expose feature status, unavailability reasons, and dependency versions where appropriate. This helps operations distinguish "feature not installed" from "feature installed but currently failing."

## 6. On-demand dependencies

An on-demand dependency is loaded, initialized, connected, or allocated only when an execution path requires it.

Examples:

- Loading an importer plugin for a rare format only when the user selects that format.
- Opening a connection to cold storage when a retrieval request arrives.
- Initializing a video processor when the user opens video content.
- Loading a PDF export component when export is invoked.
- Creating a database connection to a shard only when a request targets that shard.

### 6.1. Benefits

- Reduces startup time and overhead.
- Reduces memory usage when features go unused.
- Avoids connecting to every service in every session.
- Reduces the code and component surface loaded on the common path.
- Enables deploying capabilities on demand.

### 6.2. Costs

- First use can be slower.
- Missing or incompatible errors surface only upon activation.
- Multiple initial requests may contend over initialization.
- Teardown or shutdown must account for dynamically loaded components.
- States such as "uninitialized," "initializing," "ready," and "initialization failed" must be managed.

### 6.3. Lazy loading and lazy initialization

Two concepts are often conflated:

- **Lazy loading:** deferring loading code or resources until needed.
- **Lazy initialization:** deferring creating objects, connections, or runtime state until first use.

A component can be preloaded yet lazily initialized; or code can be loaded only when a feature is invoked. Clarify which step is being deferred.

### 6.4. On-demand still requires pre-use validation

When a feature is invoked, the runtime must verify that the dependency can be loaded and satisfies its contract. Otherwise, fail at the feature boundary and clean up any partially created resources.

## 7. Classification matrix by feature

An application can classify dependencies per feature instead of applying one blanket label to the entire process:

| Feature | Dependency | Necessity | Activation timing |
| --- | --- | --- | --- |
| Login | Authentication service | Required for login | Connect when request arrives |
| Read core data | Primary database | Required for data queries | Pool may be created at startup |
| View content | Common format decoder | Required for that format | May be preloaded |
| Export PDF | PDF generator component | Required for PDF export | On-demand |
| Generate thumbnail | Advanced image processor | Optional if original-image fallback exists | On-demand |
| Content recommendations | Recommendation service | Optional for user experience | On-demand |
| Basic health check | Does not need recommendation service | No dependency | Runs independently |

### 7.1. A single dependency can play multiple roles

A database may be required for data-reading endpoints yet unnecessary for a static health-check endpoint. A library may be required for one file format yet optional for the application overall.

### 7.2. Tie classification to capabilities

Instead of writing merely "dependency X is optional," write "X is required for capability Y, loaded on demand, and has fallback Z if capability Y is disabled." This keeps startup checks and feature checks consistent.

## 8. Dependency graph

A program may directly depend on A and B; A depends on C; B depends on D. These relationships form a dependency graph.

~~~text
              Application
               /       \
              v         v
        Library A    Service B
           |             |
           v             v
        Library C     Library D
~~~

### 8.1. Direct dependency

A direct dependency is a component that another component explicitly declares or calls. For example, the application calls Library A's API, so A is a direct dependency.

### 8.2. Transitive dependency

A transitive dependency is an indirect dependency appearing through another dependency. If A needs C, the application may have to supply C even though application code never calls C directly.

### 8.3. Why know the full graph?

- A transitive dependency can cause version conflicts.
- A minor update to A can pull in changes to C.
- A security vulnerability may live inside a component never called directly by the application.
- Deployment size and startup time depend on the total graph.
- Chains of service dependencies can increase latency and create cascading failures.

### 8.4. Dependency cycles

If A needs B to initialize and B needs A, the graph contains a cycle. Cycles can make initialization order indeterminate or lead to partially initialized states. Split interfaces, defer one step, or redesign boundaries to eliminate cycles.

## 9. Initialization order and dependency graph

When initializing multiple components, order must respect dependency relationships. If B needs A ready, A must be initialized before B uses it.

~~~text
1. Load configuration
2. Initialize platform services
3. Initialize required libraries
4. Establish required service connections
5. Initialize dependent components
6. Validate readiness
7. Accept work
~~~

### 9.1. Topological initialization order

For an acyclic graph, an ordering exists in which every node is initialized only after its dependencies. This is a general way to avoid calling a component before its underlying foundation is ready.

### 9.2. Parallel initialization

Independent dependencies can be initialized in parallel. However, bound concurrency, collect errors, and mark ready only when all required dependencies for the served capability have reached the appropriate state.

### 9.3. Partial initialization

If an optional dependency fails, the program can continue with that capability disabled. If a required startup dependency fails, startup must fail or transition to a not-ready state per contract.

### 9.4. Cleanup in reverse order

If B was initialized on top of A, typically B must stop before A closes. Shutting down in reverse order prevents dependent components from accessing already-released underlying resources.

## 10. Versioning and compatibility

A dependency may exist yet be incompatible with the program. Distinguish:

- **Presence:** is the component present?
- **Version:** which version is provided?
- **API compatibility:** does the interface called by the program exist and preserve semantics?
- **ABI compatibility:** are binary calling conventions, data layouts, and symbol bindings compatible?
- **Behavioral compatibility:** does actual behavior satisfy the contract?
- **Platform compatibility:** are the CPU architecture, OS, and environment supported?

### 10.1. Version ranges

An application may require a minimum version or a version range. An overly wide range may admit untested versions; an overly narrow range can hinder deployment and updates.

### 10.2. API and ABI differ

An API is a programming-level interface; an ABI is a binary contract between compiled components. A change can preserve the API while breaking the ABI, or preserve the ABI while changing behavior. Hence, checking only the library name or version string is insufficient in many cases.

### 10.3. Capability detection

Rather than asking only "is the version new enough?", check the specific capability the program needs. This helps when vendors backport features via patches, configuration, or platform variants.

### 10.4. Do not assume newer versions are always compatible

Newer versions can drop APIs, change default behavior, or alter protocols. Check contracts, migration notes, and run compatibility tests before deployment.

## 11. Dynamic loading and plugins

Dynamic loading loads a code component while the program is running, rather than bundling all code into one fixed binary. A plugin is a form of extension discovered and loaded via a defined interface.

### 11.1. Loading steps

~~~text
Discover candidate
       |
       v
Verify source and compatibility
       |
       v
Load module
       |
       v
Resolve required interfaces
       |
       v
Initialize module
       |
       v
Register capability
       |
       v
Use / eventually unload
~~~

### 11.2. Successful load does not mean successful initialization

The system may locate and load a module yet still fail interface resolution or initialization. Distinguish not-found errors, format errors, version errors, symbol/API errors, and initialization errors.

### 11.3. Unloading and object lifecycles

Never unload a module while its callbacks, objects, threads, or function pointers are still in use. Stop accepting new work, wait for active calls to finish, release module-owned objects, and only then unload per contract.

### 11.4. Plugins are a trust boundary

Plugins may run code in the same process and hold privileges equivalent to the host process. Load plugins only from trusted sources, verify integrity, and restrict privileges via sandboxes or separate processes when isolation is needed.

## 12. Lazy loading and first use

On-demand loading reduces initial cost yet shifts part of the latency and risk onto the first request.

### 12.1. First-use latency

The first request may have to:

- Locate the module.
- Read code or data from storage.
- Resolve symbols or interfaces.
- Allocate memory.
- Initialize internal structures.
- Connect to a service.
- Perform a handshake or load a model.

Consequently, first-use latency may exceed subsequent calls. Measure cold paths and warm paths separately.

### 12.2. Concurrent first use

Multiple requests may concurrently invoke an uninitialized feature. If each loads and initializes its own copy, duplicate resources or races can occur.

A shared initialization mechanism may use these states:

~~~text
UNINITIALIZED -> INITIALIZING -> READY
                       |
                       v
                     FAILED
~~~

Concurrent requests must wait for the same initialization outcome or receive errors per policy. Avoid deadlocks if initialization calls back into the component currently in INITIALIZING.

### 12.3. Retrying initialization

If initialization fails due to transient errors such as a service being temporarily unavailable, bounded retries may be allowed. If failure stems from incompatible versions or misconfiguration, continuous retries will not help.

### 12.4. Prewarming

If a feature needs consistent latency, the program can prewarm dependencies before accepting requests or before a high-load period. This trades off startup time/resources against first-use latency.

## 13. Optional capabilities and feature detection

A program can detect capabilities instead of assuming all environments are identical.

Examples:

- Does the device support hardware acceleration?
- Does the OS expose the required API?
- Is the format-export plugin installed?
- Does the dependent service support the required protocol version?
- Does the library provide a specific feature?

### 13.1. Capability-based selection

An application can select among implementation paths:

~~~text
if hardwareAccelerationAvailable:
    useHardwarePath()
else if optimizedLibraryAvailable:
    useOptimizedSoftwarePath()
else:
    useBasicSoftwarePath()
~~~

Alternative paths must yield contract-equivalent results or explicitly disclose quality/performance limits.

### 13.2. Feature detection differs from version checks

Version checks infer capabilities from version numbers; feature detection probes capabilities directly. Feature detection is typically more resilient when vendors backport features or package builds differently.

### 13.3. Never fall back when doing so weakens security

If the missing capability involves signature verification, encryption, or authorization checks, falling back may degrade security. Fail closed if safety requirements are no longer met.

## 14. When a dependency is absent or unavailable

The response must depend on necessity, activation timing, and operation state.

| Scenario | Typically appropriate response |
| --- | --- |
| Required startup dependency missing | Do not mark ready; report startup failure |
| Required feature dependency missing when feature is invoked | Reject feature with a clear error code |
| Optional dependency missing | Disable capability or use defined fallback |
| On-demand dependency load fails | End activation attempt, clean up partial resources, allow retry if cause permits |
| Service dependency temporarily lost | Timeout, bounded retry, circuit breaker, or degraded mode |
| Incompatible dependency | Refuse to load/use; require upgrade or proper configuration |
| Dependency returns invalid data | Isolate output, preserve safe state, and report contract error |

### 14.1. Do not treat every load error as optional

If a component required for the active feature fails to load, the program must report feature failure. Ignoring the error and continuing can yield incomplete or wrong results.

### 14.2. Do not retry configuration or compatibility errors indefinitely

Missing files, wrong versions, wrong ABIs, or permission denials usually require environment changes. Immediate retries will not alter those conditions.

### 14.3. Dependency health differs from process health

A process may remain alive while a dependency is unavailable. Distinguish liveness (the process is running) from readiness/capability health (which features can be served).

## 15. Fallbacks and graceful degradation

A fallback is an alternative path when the primary dependency is unusable. Graceful degradation is the ability to continue serving partial functionality while disclosing limitations.

### 15.1. Fallbacks share the same contract

If replacing a compression library with another implementation, verify output format and read compatibility. If replacing a data service with a cache, disclose freshness and consistency limits.

### 15.2. Fallbacks can consume more resources

A software fallback path may consume far more CPU than a hardware-accelerated path. Bound concurrency or lower quality to prevent fallback execution from overloading the system.

### 15.3. Fallbacks must not hide the root cause

Record which primary dependency failed, which fallback was used, and whether results were degraded. Logging only final success may blind operations to the system running in degraded fallback mode indefinitely.

### 15.4. Circuit breakers for service dependencies

For external services, a circuit breaker can temporarily halt new requests after repeated failures, then allow a few probe requests in a half-open state. This protects the application from long waits and prevents retry storms.

## 16. Dependency failures and cascading outages

A single dependency can be a shared point across many features. When it slows down or stalls, waiting requests can hold workers, connections, and buffers, exhausting resources for unrelated components.

~~~text
Slow dependency
      |
      v
Requests wait longer
      |
      v
Workers / connections held
      |
      v
Queues grow and resources exhaust
      |
      v
Unrelated requests also fail
~~~

### 16.1. Timeouts

Every dependency call needs an appropriate timeout fitting within the overall request deadline. A client timeout does not automatically stop server-side work; cancellation or operation tracking is needed if the contract supports it.

### 16.2. Bulkheads

Separating pools or capping concurrency per dependency prevents one failing service from monopolizing all workers. A slow dependency impacts only the resource slice allocated to it.

### 16.3. Circuit breakers

A circuit breaker stops requests from hitting a failing dependency. It requires observable thresholds, open durations, probes, and recovery policies.

### 16.4. Admission control

When capacity is exhausted, rejecting early or returning busy status is often better than admitting more requests that hold resources indefinitely.

## 17. Version conflicts and dependency resolution

When multiple components request different versions of the same library, the system requires a resolution policy.

Example:

~~~text
Application A requires Library X >= 2 and < 4
Plugin B requires Library X >= 3 and < 5
Shared range: Library X >= 3 and < 4
~~~

If no overlapping version range exists, choose one of these paths:

- Upgrade or replace one component.
- Use isolated versions if the platform supports it.
- Run the plugin in a separate process.
- Replace the integration interface with a stable protocol.
- Reject the incompatible combination.

### 17.1. Do not look only at version strings

Version strings do not guarantee ABI, behavior, or protocol compatibility. Verify required capabilities and contracts.

### 17.2. Isolation

Some systems allow multiple library versions to coexist across distinct load scopes or separate processes. This improves compatibility yet increases memory footprint, complexity, and communication management overhead.

### 17.3. Pinning and updates

Pinning versions makes deployments reproducible yet can delay security patches. Maintain controlled workflows for updating, testing, and revising lockfiles/manifests.

## 18. Packaging and deploying dependencies

Dependencies may be delivered alongside the application, installed system-wide, fetched from package repositories, loaded from plugin directories, or accessed as network services.

### 18.1. Bundled dependencies

Bundling with the application controls versions and reduces reliance on target-machine setup. However, you must manage package size, licenses, patches, and platform architectures.

### 18.2. System dependencies

Using system libraries can shrink package size and leverage OS-level patches. However, the deployment environment must guarantee matching versions and ABIs.

### 18.3. External service dependencies

External services are not bundled inside the binary. Manage endpoints, credentials, DNS, TLS, timeouts, retries, and health state.

### 18.4. Manifests and lock information

Manifests declare desired dependencies and version ranges; lock information records the specific resolved combination. Both help reproduce environments and detect unintended drift.

### 18.5. Reproducible deployment

For two deployment environments to behave identically, control versions, download sources, checksums/signatures, configuration, and platform capabilities. Simply specifying "use latest" is rarely reproducible.

## 19. Security and the dependency supply chain

Every dependency expands the program's code surface and trust boundary.

Risks:

- Components with known vulnerabilities.
- Tampered or forged packages.
- Untracked transitive dependencies.
- Untrusted plugins executing in the same process.
- Module names or search paths abused to load malicious code.
- Unmaintained components.
- Licenses incompatible with the distribution model.

### 19.1. Load only from trusted sources

Verify artifact sources, checksums, or signatures. Avoid searching for modules in directories writable by arbitrary users or processes if the module runs with host-process privileges.

### 19.2. Least privilege

If a dependency can run in a separate process, restrict resource access and communicate over a narrow interface. If it runs in-process, recognize that it can typically access the host process's memory and privileges.

### 19.3. Track transitive dependencies

Vulnerabilities can hide deep in the graph. Maintain an inventory or Software Bill of Materials (SBOM) to know which components and versions are actually deployed.

### 19.4. Controlled updates

Security updates require compatibility testing, staged rollouts where appropriate, and rollback plans. Indefinite deferral also creates risk.

## 20. Dependency lifecycle

Dependencies have their own lifecycle, from discovery through release:

~~~text
DISCOVERED
    |
    v
VERIFIED
    |
    v
LOADED / CONNECTED
    |
    v
INITIALIZED
    |
    v
READY / IN_USE
    |
    v
STOPPING
    |
    v
RELEASED / UNLOADED
~~~

### 20.1. Discovery and verification

The runtime determines where the dependency resides, which version it is, whether the source is trusted, and whether required capabilities are available.

### 20.2. Loading and initialization

Loading code or connecting to a service is one step; initializing state is another. Both can fail and require cleaning up partial artifacts.

### 20.3. Usage

During use, monitor health, resource limits, and error states. A dependency can transition from READY to DEGRADED or UNAVAILABLE.

### 20.4. Stopping and releasing

Stop accepting new requests, wait for active calls, flush or close sessions if needed, and release resources. Never unload a module while its code or callbacks are still executing.

### 20.5. Reference counts and ownership

If multiple components share a dependency, track who holds references and when release is safe. Reference counts help determine when zero consumers remain, though reference cycles and concurrent operations still need handling.

## 21. Observing and diagnosing dependencies

To understand why a feature fails, observe each dependency individually rather than only checking overall process state.

| Metric/information | Question to answer |
| --- | --- |
| **Dependency inventory** | Which components is the application using? |
| **Version/source** | What is the version and provenance of the artifact? |
| **Load/initialize result** | Did loading and initialization succeed? |
| **Activation mode** | Is the dependency used from startup or on demand? |
| **Capability status** | Which features are available or disabled? |
| **Connection health** | Can the service dependency connect and respond? |
| **First-use latency** | How long did the initial activation take? |
| **Call latency/error rate** | How often are dependency calls slow or failing? |
| **Queue/pool usage** | Is the dependency holding workers or connections too long? |
| **Fallback count** | How many times did execution switch to a fallback path? |
| **Circuit state** | Is the circuit breaker closed, open, or half-open? |
| **Resource ownership** | Are any dependencies or handles still unreleased? |

### 21.1. Distinguish missing, disabled, and unhealthy

- **Missing:** not found or not installed.
- **Disabled:** present yet turned off by configuration/policy.
- **Incompatible:** present yet fails version/API/ABI/capability requirements.
- **Unhealthy:** previously active yet currently unresponsive.
- **Not initialized:** not yet activated or initialization incomplete.

These states demand distinct messages because their remediations differ.

### 21.2. Attach correlation IDs

When a request calls multiple dependencies, attaching a request ID/trace ID identifies which dependency caused latency or errors. Never log credentials or sensitive payloads.

### 21.3. Capability-based readiness

An application may remain live while unready for specific features. Health endpoints should distinguish overall liveness from readiness and per-capability health when the architecture demands it.

## 22. Testing dependencies

Testing must verify not only the happy path, but also cases where dependencies are absent, misversioned, or unresponsive.

### 22.1. Required dependencies

- Required library not found.
- Incompatible version.
- Missing configuration or permissions.
- Service unreachable at startup.
- Service lost after application becomes ready.

### 22.2. Optional dependencies

- Optional plugin not installed.
- Capability disabled via configuration.
- Fallback operates properly.
- UI/API discloses limitations.
- Failure in secondary feature does not break core functionality.

### 22.3. On-demand dependencies

- Not loaded prior to first use.
- Loads successfully on first use and is reused thereafter.
- Multiple requests trigger activation concurrently.
- Mid-way load or initialization failure.
- Request cancellation during initialization.
- Shutdown while the module/service is in use.

### 22.4. Versions and supply chain

- Version below or above allowed range.
- ABI/API missing required capability.
- Incorrect artifact checksum/signature.
- Transitive dependency with vulnerable version.
- Deployment environment differing from lock information.

### 22.5. Fault injection

Deliberately induce service timeouts, connection refusals, malformed responses, or plugin load failures. Then verify the application preserves invariants, cleans up, and recovers within the intended scope.

## 23. End-to-end example: document-processing application

A document-management application may provide reading, searching, previewing, and PDF export features.

### 23.1. Dependency map

| Feature | Dependency | Classification |
| --- | --- | --- |
| Start UI and read configuration | Foundational runtime, core config | Required startup |
| Read supported documents | Basic format decoders | Required for corresponding formats |
| Search content | Indexing service | Required for search, can be on-demand |
| Preview images | Image processor | Optional if original can be shown |
| Export PDF | PDF generator component | Required for export, on-demand |
| Cloud sync | Sync service | Optional if offline mode is supported |

### 23.2. Activation flow

~~~text
Application startup
    |
    +--> Verify core runtime/configuration
    |
    +--> Initialize local document access
    |
    +--> Mark core application ready

User opens PDF export
    |
    +--> Discover PDF module
    +--> Verify version and signature
    +--> Load and initialize module
    +--> Export document
    +--> Release temporary resources
~~~

### 23.3. If the PDF export dependency is missing

The application can still open and read documents. When the user selects PDF export, the application reports that the feature is unavailable and guides them to install the appropriate component. It must not report export success or produce a fake empty file.

### 23.4. If the module exists yet is incompatible

The application refuses to load the module, logs the version/capability mismatch, and keeps core features working. Do not attempt to call nonexistent APIs or ignore initialization errors.

## 24. End-to-end example: service with database and recommendation service

A web service needs a database for core business reads/writes, while a recommendation service only enhances response quality.

### 24.1. Required and optional by capability

- Database is required for business endpoints needing data.
- Recommendation service is optional for core responses.
- Both may connect on demand or via prebuilt pools depending on latency targets.

### 24.2. Startup

Startup verifies database configuration, schema, and required connectivity. If the database does not respond, the service does not mark itself ready for business endpoints. The recommendation service may remain unconnected or be marked degraded.

### 24.3. Requests

~~~text
handleRequest(request):
    coreData = loadRequiredData(request)

    try:
        suggestions = loadOptionalSuggestions(request)
    catch optionalDependencyUnavailable:
        suggestions = unavailable

    return buildResponse(coreData, suggestions)
~~~

This pseudocode is valid only if suggestions are genuinely optional and the response can disclose their absence. If the request mandates suggestions as a hard requirement, return an error instead of silently omitting them.

### 24.4. When the database drops after startup

The service must stop accepting or reject requests requiring the database, keep liveness healthy if the process is still running, and report readiness failure per policy. Never return empty lists to mask an unreachable database.

## 25. Common misconceptions

**Misconception 1 — “A dependency is always a library.”**  
A dependency can also be a service, driver, device, configuration, data, or operating system capability.

**Misconception 2 — “Required means it must load immediately when the process starts.”**  
A dependency may be required for a capability yet activated only when that capability is invoked.

**Misconception 3 — “Optional means its failures can always be ignored.”**  
Optionality holds only within a defined scope. When the secondary feature is requested as a required precondition, fail clearly.

**Misconception 4 — “On-demand is an importance level.”**  
On-demand describes load/initialization timing; required/optional describes necessity.

**Misconception 5 — “Just check whether the library file exists.”**  
You must verify version, API/ABI, capabilities, architecture, and required behavior.

**Misconception 6 — “Transitive dependencies need no management.”**  
Transitive dependencies can introduce vulnerabilities, conflicts, or deployment bloat.

**Misconception 7 — “Loading successfully means it works.”**  
Interface resolution and initialization can still fail; actual capabilities must be verified.

**Misconception 8 — “Lazy loading always makes an application faster.”**  
It lowers startup cost yet can raise first-use latency and cause initialization races across concurrent requests.

**Misconception 9 — “A module can be unloaded as soon as no new requests arrive.”**  
Existing callbacks, objects, threads, or function pointers may still be using the module.

**Misconception 10 — “Fallbacks are always safe.”**  
Fallbacks can alter data, security, or business meaning; contracts must be preserved.

**Misconception 11 — “The latest version is always compatible.”**  
Newer versions can break APIs/ABIs or change behavior. Test and verify capabilities.

**Misconception 12 — “A live process means every feature is ready.”**  
A process may be alive while specific dependencies or capabilities are unavailable.

## 26. Self-check

### Scenario A: PDF export plugin

A document reader opens files normally, yet lacks the PDF export plugin. Is this a startup error or a capability error?

**Hint:** if PDF export is optional, the core application can still be ready. When the user invokes PDF export, report the capability as unavailable.

### Scenario B: on-demand required dependency

A decoder is loaded only when opening a rare format, yet the product commits to supporting that format. Is it required or optional?

**Hint:** required for that format-decoding capability; on-demand in loading timing. The two attributes are independent.

### Scenario C: present dependency with wrong ABI

The library file exists and its version string matches, yet its binary interface is incompatible. Should loading proceed?

**Hint:** no. Presence/version does not prove ABI compatibility; reject usage and report the mismatch.

### Scenario D: two concurrent initialization requests

Two requests concurrently trigger an unloaded module. What must be avoided?

**Hint:** avoid double loading/initialization, duplicate resources, or races. Use shared initialization state and have requests await the same outcome.

### Scenario E: optional recommendation service timeout

The core response can still be constructed without recommendations. What should the application do?

**Hint:** apply the defined fallback, disclose that recommendations are unavailable, and record the dependency failure; do not fail the core request if the contract permits.

### Scenario F: database unreachable

The process is still running, yet the database required for business endpoints is unreachable. Should it return an empty list?

**Hint:** no. Report dependency unavailable, update readiness/capability state, and never pretend the query succeeded.

### Scenario G: unloading a plugin

No new requests target a plugin, yet one of the plugin's callbacks is still executing. Can it be unloaded immediately?

**Hint:** no. Wait for active calls to finish and release objects/callbacks before unloading.

### Scenario H: vulnerable transitive dependency

The application never calls library C directly, yet library A (used by the application) depends on C. Must C be tracked?

**Hint:** yes. Transitive dependencies belong to the deployment graph and can affect security, compatibility, and size.

## 27. Core takeaways

**Required, optional, and on-demand describe distinct dimensions of a dependency.** Required/optional describes necessity for a capability; on-demand describes when loading, initialization, or connection occurs.

- Dependencies are broader than libraries: they include services, drivers, devices, configuration, data, or OS capabilities.
- Required dependencies must be verified at the proper scope: startup, feature, or request.
- Optional dependencies need conditional fallbacks and explicit disclosure of degraded features.
- On-demand loading cuts startup cost yet can increase first-use latency and create concurrent initialization races.
- Dependency graphs contain direct and transitive dependencies; cycles, version conflicts, and initialization order must be controlled.
- Presence does not imply compatibility; check API, ABI, behavior, platform, and capabilities.
- Dynamic loading/plugins require verifying provenance, interfaces, privileges, and unload lifecycles.
- Fallbacks, timeouts, circuit breakers, and bulkheads isolate dependency failures without masking root causes.
- Manifests, lock information, checksums, signatures, and inventories enable reproducible deployment and supply-chain governance.
- Shutdown must stop consumers before providers and release dependencies only after active usage finishes.

Good dependency management lets a program start under valid conditions, activate components only when needed, and respond cleanly when a capability is unavailable. These are principles of **programs and software runtimes in general**, independent of any specific programming language.
