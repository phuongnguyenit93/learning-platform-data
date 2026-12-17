# On-Demand Code Loading, Plugins, and Code Unloading

An application may have dozens of features, yet each launch uses only a subset of them. Loading every component upfront can add startup time, consume more memory, and prepare dependencies that may never be used. Conversely, loading a component only when its feature is invoked allows lighter startup and plugin extensibility; in return, first use may be slower and module lifecycle management becomes more complex.

**On-demand loading**, **plugins**, and **unloading** are techniques for organizing software components while a program is running. They involve bringing a module's code and data into the execution environment, resolving dependencies and linking components together, and later managing when a module is no longer used.

This lesson belongs to the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS**. Runtime in this scope is the runtime of **programs and software in general**, not tied to a single programming language. Modules discussed here may be native libraries, binary plugins, intermediate code, scripts, extensions, or components managed by a host environment.

## 1. Loading and Linking Are Related but Distinct Tasks

For a module to work alongside a program, the environment must do at least two things:

- **Loading:** bringing the module's code and data into the execution scope and establishing the state needed for them to be used.
- **Linking:** connecting references between components, such as finding definitions of functions or data the module needs and setting up appropriate call or access mechanisms.

These two tasks can occur at different times. Some links are resolved before the program runs; some are resolved by the loader at load time; some are deferred until first symbol use; some environments perform resolution at the plugin/API level instead of traditional binary linking.

| Concept | Primary Question | Example |
| --- | --- | --- |
| **Loading** | Are the module's code and data present in the execution environment? | Loading a library or plugin when a user enables a feature. |
| **Linking** | Are references between components connected properly? | Finding a function imported by a module from another library. |
| **Initialization** | Has the component set up its initial state? | Plugin reads config and registers services with the host. |
| **Activation** | Is the component allowed to receive work? | Host marks the plugin ready after validation succeeds. |
| **Unloading** | Can the component stop being used and be removed from the environment? | Unloading a plugin after a user disables the feature. |

Do not equate **file read**, **code mapped into memory**, **symbols resolved**, and **plugin ready**. Those may be distinct milestones.

## 2. Common Code-Loading Patterns

### 2.1. Eager Loading

With eager loading, components are prepared during startup or before the feature needing them is invoked. The loader or host environment may load libraries, resolve dependencies, and run initialization steps before reporting the application ready.

Advantages:

- Missing-library or missing-symbol errors can be caught early.
- First invocation of a feature pays less loading overhead.
- Critical dependencies are verified before the application serves work.

Trade-offs:

- Startup time may increase.
- Unused code, data, and libraries can still occupy resources.
- A broken component can prevent the whole application from starting, even when that feature is unnecessary for every session.

Eager loading suits core components required for correct operation or needing verification before serving.

### 2.2. Lazy / On-Demand Loading

With on-demand loading, a component is prepared only when requested. For example, an image editor loads a rare format-export plugin only when a user picks that format.

```mermaid
flowchart TD
    A["Application startup"] --> B["Load core components"]
    B --> C["Application ready"]
    C --> D{"User invokes extension feature?"}
    D -- "Not yet" --> C
    D -- "Yes" --> E["Validate and load module"]
    E --> F{"Load and init succeeded?"}
    F -- "Yes" --> G["Link and activate feature"]
    F -- "No" --> H["Report error / fallback"]
    G --> I["Execute feature"]
    I --> C
```

Advantages:

- Can reduce startup time and initial memory footprint.
- Pays cost only for features actually used.
- Supports extending application capabilities while running.

Trade-offs:

- First call pays loading, linking, and initialization overhead.
- Errors may appear only when a rarely used feature is triggered.
- Concurrent requests may simultaneously trigger loading the same module, requiring load-state synchronization.
- Dependency management and unloading become harder when modules hold rich state or active resources.

On-demand loading is useful when applications have many optional features, plugins, data formats, or extensions unneeded in every run.

### 2.3. Feature-Triggered Loading

This is a concrete organization of on-demand loading: a component loads when the application prepares a feature group. For example, when a user opens the report management screen, the application loads the report generator and related templates.

Triggers may include:

- User opening a screen or selecting a tool.
- Detecting a new data type.
- Detecting a protocol or device.
- A scheduled background task.
- An administrator enabling a plugin.

Trigger timing impacts user experience: loading too late causes visible delay on the first action; loading too early reduces resource savings.

### 2.4. Phased and Partial Loading

A module does not have to load all at once. A system may load metadata first and code later when needed; resolve some symbols at startup and others on call; or page in data chunks incrementally.

For instance, an application might read plugin lists and descriptors to render UI, yet load executable plugin code only when activated by the user. In such designs, distinguish **plugin discovery**, **metadata reading**, **code loading**, **initialization**, and **activation**.

## 3. Static Linking and Dynamic Linking

Beyond load timing, distinguish how components are linked.

### 3.1. Static Linking

With static linking, required library code is combined into the artifact at build time per toolchain rules. At run time, the program does not need to locate a separate dynamic library for that statically linked code.

Typical tendencies:

- Can reduce runtime reliance on external dynamic libraries.
- Artifacts may be larger because they embed library code.
- Updating a library may require rebuilding and redistributing the application.
- Does not guarantee the artifact runs on every machine; ISA, OS, ABI, and remaining dependencies still must match.

Static linking does not mean the entire program is loaded into RAM all at once. Loaders, operating systems, and page mapping can still bring required pieces into memory on demand.

### 3.2. Dynamic Linking

With dynamic linking, a program relies on one or more separately supplied libraries. The loader or environment linking mechanism locates libraries, checks compatibility, resolves symbols, and sets up references at load time or run time.

Advantages:

- Multiple applications can share one installed library.
- Libraries can be updated independently of individual apps if compatibility holds.
- Modules can be loaded separately or swapped via configuration.

Trade-offs:

- Must locate the right library and matching version.
- Missing or mismatched ABI/symbols can fail loading.
- Library changes can impact multiple dependent applications.
- Library search paths and provenance can introduce security risks.

### 3.3. Explicit Dynamic Loading and Linking at Run Time

A program can explicitly instruct the environment to load a module after the application is already running. It then queries required interfaces or symbols and uses the provided capabilities.

This model is common for plugins, extensions, codecs, user-space drivers, connectors, or optional components. Specific APIs vary across OSes and runtimes; the common trait is that the application controls when loading is requested and handles outcomes.

| Linking/Loading Kind | Primary Timing | Initiating Party |
| --- | --- | --- |
| Static linking | Build | Toolchain |
| Startup dynamic linking | When loader prepares program | Loader / operating system |
| Deferred symbol resolution | First reference or configured time | Loader / linking mechanism |
| Explicit dynamic loading | When requested by app during run time | Application / host |
| Plugin loading via host API | When host discovers or activates plugin | Host / plugin manager |

These styles can be combined within the same program.

## 4. Loader, Symbols, and Linking Process

### 4.1. What Does the Loader Do?

For native libraries or binary modules, the loader typically handles part of:

1. Identifying file format and target architecture.
2. Creating or using appropriate memory regions and mapping code and data.
3. Finding dependent libraries per environment rules.
4. Resolving symbols imported from other components.
5. Applying relocations to adjust addresses/references for load placement.
6. Setting appropriate memory access permissions.
7. Running initialization routines per platform conventions when needed.

This is a general description; details differ across executable formats, operating systems, and module kinds. A script plugin may be loaded and linked entirely through host APIs without invoking the OS binary loader.

### 4.2. What Is a Symbol?

A **symbol** is an identifier used by binary components or linking environments to reference a function, data item, or other target. A module can:

- **Export:** publish symbols for other components to use.
- **Import:** declare symbols needed from other components.

For example, a library provides a summation function; an application imports that function. During linking, the environment must locate a matching definition and set up calling per compatible conventions.

Finding a symbol name does not prove two components are compatible. They must also agree on ABI, data types, calling conventions, memory ownership, and parameter/result semantics.

### 4.3. Relocation and Reference Addresses

A module may be loaded at an address different from the one assumed at build time. **Relocation** is the process of adjusting necessary references so code and data work at the actual load location.

In some formats, relocation tables and symbol metadata tell the loader which locations to patch. Specific mechanics depend on architecture and format; not every instruction needs relocation, and some code can be generated to support position-independent loading.

### 4.4. Eager vs. Deferred Symbol Resolution

The environment may resolve references right at load time or defer part until use:

- **Eager binding:** resolves required references early; errors can surface at launch/load time.
- **Lazy binding:** some references are resolved only when first called; startup may be lighter, though errors appear later.

Lazy binding is not synonymous with lazy loading of an entire library. A library may already be loaded while some of its symbols remain unresolved until first use.

## 5. Loading Plugins: Host and Module Cooperation

### 5.1. What Is a Plugin?

A **plugin** is an extension component loaded into or managed by a host application to add functionality. The host defines an interaction contract; the plugin implements part of a feature according to that contract.

Examples:

- An image editor loading plugins for file formats.
- An analytics tool loading plugins for each data source type.
- A server loading adapters to connect to external systems.
- A desktop app loading extensions adding menu items or tools.
- A content-processing host loading modules that inspect or transform content.

A plugin may be a native library, intermediate-code module, script, or separate service process. Thus **plugin is not synonymous with dynamic library**; it is an architectural concept for host-managed extensibility.

### 5.2. Host–Plugin Contract

To cooperate, host and plugin must agree on:

| Contract Aspect | Questions to Answer |
| --- | --- |
| **Identity and metadata** | What is the plugin's name, version, and provided capabilities? |
| **Entry point / init interface** | Which entry point does the host call to instantiate or initialize the plugin? |
| **Host API** | Which services is the plugin permitted to call from the host? |
| **Plugin interface** | Which operations and data does the plugin expose? |
| **ABI / data format** | Are calling conventions, data layout, types, and memory ownership compatible? |
| **Lifecycle** | When to initialize, activate, pause, destroy, and unload? |
| **Errors and cancellation** | How does the host handle failures, timeouts, cancellation, and crashes? |
| **Permissions and security** | Which files, network endpoints, or APIs may the plugin access? |

Contracts should be versioned. If the host changes data structures or call conventions that older plugins do not support, there must be clear rejection, backward compatibility, or translation mechanisms.

### 5.3. Typical Plugin Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Validating: Check metadata and policy
    Validating --> Loading: Valid
    Validating --> Rejected: Invalid
    Loading --> Linking: Code loaded successfully
    Loading --> Failed: Load error
    Linking --> Initializing: Dependencies and API connected
    Linking --> Failed: Missing symbol / incompatible
    Initializing --> Active: Init succeeded
    Initializing --> Failed: Init error
    Active --> Quiescing: Stop accepting new work
    Quiescing --> Unloading: Work and references safe
    Quiescing --> Active: Cancel stop request
    Unloading --> Unloaded
    Rejected --> [*]
    Failed --> [*]
    Unloaded --> [*]
```

State names represent a conceptual model, not a standard API. A host may merge steps, or might not support true unloading. The key point is that **plugin discovered**, **loaded**, **initialized**, and **active** are distinct states.

### 5.4. Conceptual Plugin API Example

```text
host:
    plugin = load_module(plugin_path)
    api = resolve_plugin_interface(plugin)
    validate_compatibility(api.version, host.supported_versions)
    instance = api.initialize(host_services, configuration)
    register_capabilities(instance)
    activate(instance)

    result = instance.execute(request)

    request_shutdown(instance)
    wait_until_no_active_calls(instance)
    unregister_capabilities(instance)
    api.destroy(instance)
    unload_module(plugin)
```

This is pseudocode illustrating responsibility order. Function names belong to no specific platform. In real implementations, the host must handle errors at every step: if initialization fails after loading the module, it must clean up created state; if calls remain active, it must not immediately unload code.

## 6. What Does Unloading Code Mean?

**Unloading** is the process of stopping use of a module and, if permitted by the environment, releasing the code/data memory occupied by that module within the execution scope. Unloading may include:

- Unpublishing the module's capabilities so it stops receiving new requests.
- Canceling or waiting for active calls to finish.
- Canceling callbacks, timers, tasks, and event subscriptions created by the module.
- Releasing plugin-owned instances, data, and resources.
- Removing links or references to the module's symbols.
- Asking the loader/host to decrement references and free code if no longer used.

**Unloading is not simply deleting the plugin file from disk.** A file can be deleted while already-loaded code remains in memory; conversely, removing a module from a plugin list does not prove no thread is still executing its code.

## 7. Why Is Unloading Harder Than Loading?

Loading is mostly a one-way progression: locate module, load, link, initialize. Unloading requires proving **no execution path or reference can ever return to the code about to be freed**.

### 7.1. In-Flight Calls

If a thread is executing a function inside a plugin, removing its code from memory before the function returns can send the thread into unmapped memory.

### 7.2. Function Pointers and Callbacks

The host or another module may hold a pointer to a plugin function. If the callback was not unregistered, an event arriving after unload could jump into unloaded code.

### 7.3. Background Threads, Tasks, and Timers

A plugin might spawn worker threads, async tasks, timers, or event handlers. The host must know these tasks have stopped, completed, or safely transferred ownership before freeing the module.

### 7.4. Live Data and Objects

Objects created by a plugin may contain pointers to destructors, method tables, or module-owned data. If the host retains an object after the code defining it unloads, accessing or destroying that object can crash.

### 7.5. Inter-Module Dependencies

Plugin A may call library B, while plugin C also uses B. Unloading B while A or C still needs it can break remaining components.

### 7.6. Global State and Thread-Local Storage

A module may hold global variables, thread-local data, host-registered callbacks, or private runtime state. Those states must be cleaned up in the right order and context.

## 8. A Safe Unload Procedure

A general procedure:

1. **Enter quiescing state:** mark the module to reject new work.
2. **Stop generating new work:** cancel timers, drop subscriptions, stop spawning new tasks and threads.
3. **Wait for or cancel running work:** use explicit cancellation and deadlines.
4. **Wait for active call count to reach 0:** no thread can still enter plugin code.
5. **Release plugin objects and resources:** close files/sockets, free instances, unregister callbacks, and close handles.
6. **Remove references and links:** ensure host, other modules, and registries hold no pointers or symbols of the plugin.
7. **Invoke plugin destroy hook if required by contract:** perform before plugin code becomes unavailable.
8. **Ask host/loader to unload module:** only after all safety preconditions hold.
9. **Confirm state:** record whether unload succeeded, failed, or resources remain pinned.

Exact ordering depends on the API. For example, one contract may require calling destroy before unregistering certain services; another requires unregistering first. What is mandatory is that host and plugin clearly agree on **who owns resources, which callbacks must be canceled, and what defines zero active calls**.

### 8.1. Reference Counting

A common approach uses a **reference count** or pinning mechanism to track how many components hold the module. When the count hits 0, the loader can consider freeing the module.

However, a reference count hitting 0 is safe only if counting covers every form of usage. A raw function pointer saved outside reference tracking, an uncancelled callback, or an executing thread might not be reflected in the counter.

Reference counting solves **part of the ownership problem**, without proving by itself that the module is no longer executing.

### 8.2. Epochs, Quiescence, and Waiting Mechanisms

In multithreaded systems or systems with concurrent callbacks, the host may need stronger mechanisms to wait for active calls to leave the module. Designs may use active-call counters, read/write locks, epochs, or grace periods to confirm nobody is using the old code.

The core principle is not the algorithm's name, but the guarantee: **after the host decides to unload, no thread can access freed code or data**.

## 9. When Can an Environment Not Truly Unload?

Not every runtime supports arbitrary code unloading:

- Some loaders keep libraries until the process exits.
- Some virtual machines can unload only an entire load context/isolated module realm, not an arbitrary single class or object.
- Some script environments retain references to functions/objects keeping modules alive.
- Native code may have registered callbacks or allocated resources in untraceable places.
- Some embedded devices lack flexible memory management to detach modules once loaded.

In those cases, practical options are **keeping the module until process exit**, spawning a dedicated host/worker process that can be terminated cleanly, or redesigning plugins with strict ownership boundaries.

Isolating plugins in separate processes makes stopping a plugin via process termination deterministic; in exchange, IPC overhead, failure handling, latency, and resource consumption increase. That is an architectural trade-off, not an always-superior choice.

## 10. Dependencies, Load Order, and Unload Order

Suppose an application has these components:

```text
Application
  -> Plugin A
       -> Library B
       -> Library C
  -> Plugin D
       -> Library C
```

Library C is shared by both plugins. Unloading only Plugin A still leaves C needed by Plugin D. Unloading Library C before both plugins stop using it can cause invalid function calls or memory access faults.

A common principle is **set up dependencies providers-first, unload in reverse order**:

```mermaid
flowchart TD
    B["Library B"] --> A["Plugin A"]
    C["Library C"] --> A
    C --> D["Plugin D"]
    A --> H["Application host"]
    D --> H
    H -. "Load: dependencies first, consumers after" .-> C
    H -. "Unload: consumers first, dependencies after" .-> A
```

The diagram shows dependency relationships, not the only real load sequence. The loader may resolve the dependency graph automatically; a plugin manager may use registries and reference counts to retain shared libraries. With circular dependencies, explicit initialization rules or interface splitting is needed to break cycles.

## 11. Plugin Version and ABI Compatibility

A plugin can be found and loaded cleanly yet still be incompatible with the host. Differences may lie in:

- Version of APIs or data structures provided by the host.
- ABI, calling conventions, data sizes, and alignment.
- Memory allocation and deallocation rules across sides.
- Dependent library versions.
- Lifecycle rules, calling threads, and permissions.

For example, if a plugin allocates an object with its own allocator while the host frees it with another allocator, behavior can become unsafe. The contract must specify **which party frees created objects** or supply matching destroy functions.

A plugin manager should validate metadata before loading or activating:

| Check Field | Purpose |
| --- | --- |
| Plugin ID and version | Identify exact component. |
| Host API version | Verify host provides the interface the plugin needs. |
| ABI / architecture / format | Verify the module can be handled by the loader/host. |
| Required dependencies | Verify which other modules or services must be ready. |
| Capabilities / permissions | Identify permissions the plugin requests and whether the host permits them. |
| Signature / release provenance | Verify origin and integrity per policy. |

Do not merely compare version strings to conclude compatibility. Explicit compatibility rules such as API versioning, capability negotiation, or schema versioning are needed.

## 12. Security When Loading Plugins and Libraries

Dynamic code loading means bringing additional executable code into the program's trust space. If a plugin runs with the host's privileges in the same process, bugs or malicious behavior in the plugin can directly compromise the entire process.

Principles:

1. **Ensure trusted module sources.** Do not load from directories or locations where unauthorized parties can swap files.
2. **Verify integrity and provenance.** Use signatures, checksums tied to trusted manifests, or appropriate release policies.
3. **Restrict privileges.** Grant only the APIs and capabilities the plugin genuinely needs.
4. **Check dependencies.** Prevent library search paths from being steered by untrusted data.
5. **Manage versions and updates.** Track loaded plugins, origins, and dependencies.
6. **Handle load failures safely.** Do not activate a plugin if validation or initialization fails.
7. **Consider process isolation.** For less-trusted plugins, sandboxes or separate processes provide stronger protection boundaries.

A checksum only verifies contents match a reference value; if that reference value itself is untrusted, a checksum does not prove legitimate release provenance. Signatures and trust chains must be managed per system policy.

## 13. Example: Application Handling Multiple File Formats

A data management application supports CSV, JSON, and a rare binary format. It can be designed as:

- CSV/JSON readers loaded eagerly since almost every session uses them.
- Binary-format plugin loaded only when a user opens a file of that kind.
- Plugin initialized with a data-reading API and restricted access permissions.
- When the user closes the file, the application frees the plugin instance.
- Only when the plugin is unused and holds no callbacks, threads, or object references does the host consider unloading.

An operational cycle:

```text
Application starts
    -> Load core and common readers
    -> User opens special-format file
    -> Locate matching plugin
    -> Verify version, dependencies, and permissions
    -> Load, link, initialize plugin
    -> Read data and return results
    -> User closes file
    -> Cancel plugin tasks, callbacks, and resources
    -> If no users remain: unload plugin or retain for reuse
```

Keeping the plugin in memory after closing the file can speed up subsequent opens; unloading immediately saves memory. The choice can be based on usage frequency, module size, initialization cost, concurrent plugin count, and RAM limits.

### 13.1. If a Plugin Fails While Running

If the plugin runs in-process, a severe memory error can crash the host too. The host can catch errors at the API boundary, though not every native fault is safely recoverable.

If the plugin runs in a separate process, the host can detect the plugin process dying, mark the feature unavailable, and restart it when needed. In exchange, IPC protocols, timeouts, serialization, and recovery for in-flight requests must be defined.

## 14. Measuring Effectiveness of On-Demand Loading and Unloading

On-demand loading is not automatically faster or cheaper. Measure relevant metrics:

| Metric | Meaning |
| --- | --- |
| Startup time / time to ready | Did the application reduce launch time? |
| Time to first feature use | How long does activating the feature for the first time take? |
| Module load/link/init duration | Which step takes the most time when loading? |
| Memory before/after load | How much memory does loading the module add? |
| Module residency time | How long does the module stay in memory? |
| Unload success/failure | Does unloading succeed, or do references/tasks keep it pinned? |
| Active-call count / pending tasks | Can we prove the module is no longer in use? |
| Reload frequency | Are repeated loads/unloads causing excessive overhead? |

An application may choose to **retain a loaded module for an idle period** rather than unloading immediately after each use. This acts as a module cache: reducing reload cost while occupying memory. Policies can depend on total memory caps, idle duration, or priority.

When benchmarking, compare identical workloads and clearly separate cold loads from calls when the module is already loaded. Measuring only the second call misses the cost users hit on the first invocation.

## 15. Common Errors When Loading and Unloading Modules

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| Plugin not found | Wrong search directory, missing file, invalid manifest | Check paths, permissions, and metadata. |
| Loads yet fails to link | Missing symbol or incompatible ABI version | Check imported/exported symbols, ABI, and dependencies. |
| Plugin initialization fails | Configuration or host services not ready | Check initialization order and host APIs. |
| Plugin works on one machine but not another | Different ISA, ABI, libraries, or host version | Check artifact and target platform. |
| Crash after unload | Remaining callbacks, function pointers, threads, or object references | Check active calls and resource ownership. |
| Module memory not freed | Loader retains references, host keeps objects, or runtime lacks unload support | Check references and environment limits. |
| First use too slow | Loading, linking, initialization, or JIT concentrated on first path | Measure step by step; consider selective preloading. |
| Frequent load/unload thrashing causes slowdown | Overly aggressive unload policy | Cache modules or retain based on idle timeout. |

## 16. Designing an Unload-Safe Plugin

A manageable design should clearly answer:

1. **Who owns the plugin instance?** Does the host or plugin create and destroy it?
2. **Who owns resources?** Where are handles, buffers, callbacks, threads, and tasks created; who closes them?
3. **How do we stop accepting new work?** Is there a quiescing state or deactivate API?
4. **How do we know no calls remain active?** Are counters, locks, epochs, or wait barriers defined?
5. **How are callbacks and event subscriptions removed?** Can we guarantee no event will call back into the plugin?
6. **How are dependencies retained?** Which modules still need shared libraries?
7. **Is unloading actually supported?** Does the loader/host/runtime guarantee this capability?
8. **What happens if unloading fails?** Keep the module inactive, log an error, or terminate the host process if unrecoverable?

If questions about active calls and remaining references cannot be answered, default the design to **not unloading modules during the process lifetime** or moving plugins into separate processes.

## 17. Misconceptions to Avoid

**"Lazy loading always makes applications faster."** It can cut startup time, yet shifts cost to first use and can raise latency at that moment.

**"Loading a library means every symbol is linked."** Not necessarily. Some references may be resolved lazily.

**"A plugin is just a library file."** A plugin is an extension component following a host contract; it can be a library, intermediate module, script, or separate process.

**"Deleting a plugin file unloads it."** No. Already-loaded code may still reside in memory and remain in use.

**"Reference count hitting 0 always guarantees safety."** True only if all forms of usage are counted and no executing threads or callbacks escape tracking.

**"The host can unload a module right after hiding the plugin from UI."** No. Active calls, threads, tasks, callbacks, objects, and dependencies must be drained first.

**"Every runtime can unload any arbitrary module."** No. Some environments support unloading only per load context or lack mid-process code unloading altogether.

**"Dynamic loading is safe because the module loads after the app starts."** No. Loaded code can still run with host privileges; provenance, integrity, and permissions must be enforced.

## 18. Self-Check Questions

**Scenario 1.** An application has ten plugins, yet each session uses only one. What are the pros and cons of loading all of them at startup?

Dependency errors are caught early and first-use latency drops, yet startup time and memory increase for unused plugins. On-demand loading may fit better if first-use cost is acceptable.

**Scenario 2.** A library has been loaded, yet a missing-symbol error appears only when calling a rarely used function. How can this be explained?

The environment may use **lazy symbol binding** or the application looks up the symbol explicitly only when that feature is invoked. Loading a library and resolving all symbols do not necessarily happen together.

**Scenario 3.** A plugin was removed from the UI list, yet the process crashes later. What might still exist?

Callbacks, function pointers, threads, tasks, objects, or dependency references pointing to plugin code may still exist. Hiding a plugin from UI does not prove the module is safe to unload.

**Scenario 4.** Two plugins share library C. Should disabling the first plugin immediately unload library C?

No, if the second plugin still uses the library. Manage the dependency graph and unload a library only when nothing requires it anymore.

**Scenario 5.** A runtime does not support unloading modules within the same process. What alternative architectures exist?

Retain the module until process exit, run plugins in dedicated host or worker processes that can be terminated cleanly, or redesign module boundaries. Each option brings memory, IPC, and operational costs.

## Summary

On-demand loading lets a program prepare only the components it needs, plugins enable extensibility via host contracts, and unloading reclaims modules when no longer used. These techniques revolve around **load timing, dependency linking, state initialization, active-call management, and resource ownership**.

Loading is usually easier to orchestrate than unloading: before releasing code, the host must ensure no threads, tasks, callbacks, objects, symbols, or dependent modules can access it. Some environments do not support arbitrary unloading, so designs must account for actual loader/runtime capabilities and choose between retaining modules or isolating plugins in separate processes.

Understanding the load–link–initialize–activate–quiesce–unload lifecycle helps build extensible applications, control resources, and prevent severe failures when changing components in a running program.
