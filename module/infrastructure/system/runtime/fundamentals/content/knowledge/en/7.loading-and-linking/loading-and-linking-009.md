# Symbol Conflicts, Missing Libraries, and Version Incompatibility

## 1. Why Can a Program Build Successfully yet Fail to Load or Run?

A program is typically assembled from multiple code units and libraries. During the build, compilers and linkers check part of the references, select libraries, and produce an executable or deployment package. At launch time, the loader must locate the actual libraries, map them into the process, and connect required symbols. A component might exist on the build machine yet be missing on the target machine; two libraries with the same name might export incompatible definitions; or a newer library version might no longer provide an interface needed by an older application.

These situations create three common problem classes:

- **Symbol conflict or unresolved symbol:** a reference is not properly resolved, no definition is found, or multiple competing definitions exist.
- **Missing library/dependency:** the loader cannot find a required library, or a transitive dependency of that library is missing.
- **Version incompatibility:** a library exists yet fails to satisfy the API/ABI contract or behavioral expectations required by the program.

This lesson belongs to the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS** — studying runtime independent of any programming language. Runtime here refers to the runtime of **programs and software in general**, not restricted to a specific language. These concepts apply to native executables, shared libraries, modules, plugins, virtual machines, and other execution environments.

**Key takeaway:** "finding a library with the same name" does not prove it is the right library. The program needs the right component, right symbols, right architecture, right ABI, and compatible behavior.

## 2. Where Errors Occur in the Build, Link, Load, and Execute Lifecycle

| Stage | Activity | Common Failures |
| --- | --- | --- |
| **Compilation** | Parse code units and emit objects/bytecode | Missing declarations, invalid types, cannot produce object |
| **Build-time linking** | Combine objects, resolve static symbols, record dependency metadata | Undefined reference, duplicate definition, unsuitable library |
| **Startup loading** | Locate executable, map libraries, resolve required references | Missing shared library, wrong architecture, symbol absent in actual library |
| **On-demand module loading** | Locate and connect plugin/library when a feature is invoked | Missing plugin, wrong version, or missing symbol revealed only when used |
| **Execution** | Invoke linked code and interact across interfaces | Wrong behavior due to ABI/semantic incompatibility, memory corruption, or mismatched calling rules |

```mermaid
flowchart TD
    SRC["Source code / objects / modules"] --> BUILD["Compilation and linking"]
    BUILD --> B{"Build/link succeeded?"}
    B -->|"No"| E1["Compile or link error"]
    B -->|"Yes"| ART["Released artifact"]
    ART --> LOAD["Loader locates and loads dependencies"]
    LOAD --> L{"Libraries and symbols sufficient?"}
    L -->|"No"| E2["Load / dynamic link error"]
    L -->|"Yes"| ABI["Compatibility check"]
    ABI --> A{"ABI/API/behavior match?"}
    A -->|"No"| E3["Compatibility error"]
    A -->|"Yes"| RUN["Execute program"]
    RUN --> DYN["May load additional modules when needed"]
```

The diagram shows where errors can surface, without implying every system validates full compatibility prior to running. Some issues emerge only when a function is called, data is exchanged, or a plugin is loaded.

## 3. What Is a Symbol and Why Can It Conflict?

A **symbol** is a name or identifier used by linking tools to represent a function, variable, data item, or entry point that can be referenced from another code unit. For instance, a module calls `calculate_total`; the linker must locate the matching definition and bind that call to the proper address/identifier.

### 3.1. Unresolved References

An **undefined symbol / unresolved reference** occurs when a code unit references a symbol, yet linking finds no matching definition among provided objects or libraries.

Possible causes include:

- Forgetting to include the object or library holding the definition in the link command.
- Provided library does not export the needed symbol.
- Symbol was renamed, moved across namespaces, or hidden by visibility policies.
- Wrong library version or wrong architecture selected.
- Definition resides in an optional module that has not been loaded yet.
- Compiler name-transformation rules (name mangling) mismatch across components.

Conceptual example:

```text
module-report:
    call build_report(data)

linked library:
    export build_summary(data)
```

The referenced function name and exported function name differ. Without a corresponding mapping, the linker cannot guess that `build_summary` is `build_report`.

### 3.2. Multiple Competing Definitions

A **duplicate symbol / multiple definition** occurs when multiple code units supply the same symbol where linking rules disallow multiple definitions.

```text
module-a.o: defines parse_config
module-b.o: defines parse_config
application.o: calls parse_config

Linker: multiple competing definitions for parse_config
```

This error can occur when the same object is included multiple times, two static libraries share overlapping code, or a global function/variable is accidentally defined across multiple modules.

Some systems have special rules for *weak symbols*, *strong symbols*, symbol interposition, or library-order precedence. Do not assume every duplicate definition causes the exact same error: outcomes depend on format, linker, and platform policies. Relying on accidental ordering to pick a definition makes builds unpredictable and brittle across environment changes.

### 3.3. Same Name Does Not Always Mean Same Symbol

Two functions with the same display name may differ in namespace, module, symbol version, or calling convention. Conversely, two libraries with different file names may export the same global symbol. Inspect the **identifier actually used by the linker**, rather than only looking at source function names or library file names.

## 4. Missing Libraries: More Than Just a Missing File

A dynamically linked executable typically records metadata about required libraries. At startup, the loader/dynamic linker must find those libraries per platform rules.

### 4.1. Forms of Missing Dependencies

| Missing Kind | Example | Impact |
| --- | --- | --- |
| **Missing direct library** | Executable requires `lib-format`, target host lacks it | Loader cannot load executable |
| **Missing transitive dependency** | App finds `lib-format`, yet that library requires missing `lib-codec` | Library loading fails even though direct dependency exists |
| **Wrong location** | Library exists on disk yet outside search paths | Loader reports not found |
| **Wrong architecture/format** | File with same name exists, built for another CPU or format | Loader refuses to load |
| **Missing symbol version** | Library with right name exists, yet lacks exported symbol version | Load/dynamic linking fails |
| **Missing optional module** | Plugin searched only when opening a feature | Program runs, specific feature fails |

### 4.2. Transitive Dependencies

Suppose an application uses library A; A uses B; B needs C. Even if the application finds A and B, missing C can break the loading chain.

```mermaid
flowchart TD
    APP["Application"] --> A["Library A"]
    A --> B["Library B"]
    B --> C["Library C"]
    C --> MISS["C not found"]
    MISS --> FAIL["Cannot finish loading dependency chain"]
```

Hence inventorying only libraries the application calls directly is insufficient. You need **the entire dependency graph required for the execution path**, including dependencies of shared libraries and plugins.

### 4.3. Library Exists on the Machine yet Loader Cannot Find It

Loaders search using specific locations and rules: executable metadata, relative/configured paths, application directory, system directories, library caches, or environment variables. Rules differ by OS, binary format, and security settings.

A library "existing somewhere on disk" does not mean the loader will find it. On the other hand, adding an untrusted directory to the search path can cause the loader to pick up a malicious library by mistake.

## 5. Version Incompatibility: Library Exists yet Is Still Wrong

An application may find a library with the right name, yet that library fails to supply the interface the application needs. "Version" here is more than a version number in a file name; it spans multiple contract layers.

### 5.1. API Compatibility

**API (Application Programming Interface)** is the interface used by source code or software components. It encompasses published functions, types, parameters, calling rules, and behavior.

If a newer library removes a function, alters required parameters, or changes API data types, application source code may fail to compile upon rebuild. However, a previously built executable may still exist and encounter errors only when the loader or runtime looks up the corresponding symbol.

### 5.2. ABI Compatibility

**ABI (Application Binary Interface)** is the binary-level contract between compiled components. It may include:

- Exported symbol names and versions.
- Argument-passing, result-returning, and register/stack conventions.
- Size, alignment, and layout of data structures.
- Object management, exception handling, and call-boundary rules.
- Binary format and platform-dependent conventions.

An API change can prevent old source code from building. An ABI change can prevent old executables from linking/loading or cause silent corruption when calling into the new library.

### 5.3. Behavioral Compatibility (Semantic Compatibility)

Even when symbols and ABI stay identical, a new library may alter **the meaning or behavior** of a function. For example:

- Previously the function returned a default value when data was absent; the new version throws an error.
- Previously the function retained ownership of a buffer; the new version transfers ownership to the caller.
- Previously an operation was guaranteed thread-safe; the new version requires caller-side synchronization.
- Previously a config field had no special meaning; the new version interprets it differently.

This form of incompatibility is harder to spot because the program loads and runs while business outcomes change.

### Distinguishing the Three Contract Layers

| Compatibility Layer | What Must Match? | Typical Failure |
| --- | --- | --- |
| **API** | Interface used by source code | Fails to build or requires source changes |
| **ABI** | Binary interface between components | Undefined/versioned symbol, call crashes, corrupted data |
| **Semantic** | Behavior and meaning of the interface | Runs yet produces wrong results or side effects |

## 6. Versioning Conventions and Symbol Versioning

Some platforms use versioned library names, compatibility metadata, or **symbol versioning** to identify which interface version a program requires. This helps distinguish:

- Which library file name/identifier exists.
- Which ABI version the library provides.
- Which specific symbols and symbol versions are exported.
- Which versions the executable was linked to require.

Conceptual example:

```text
Application requires:
    library: lib-data
    symbol: parse_record
    symbol-version: DATA_2

Machine provides:
    library: lib-data
    symbol: parse_record
    symbol-version: DATA_1
```

File name and function name may match while symbol version does not. The loader can refuse linking instead of letting the application run against an incompatible definition.

**Semantic versioning** (MAJOR.MINOR.PATCH) is a common release convention where MAJOR usually signals breaking changes per project policy. Still, not every library follows this convention, and a version number alone does not prove ABI stability. Rely on vendor compatibility policies, metadata, and testing.

## 7. Why Can Errors Surface Only When Running a Feature?

Not all libraries or symbols are loaded and resolved at once. Some systems use:

- **Lazy binding:** resolving certain dynamic calls only on first invocation.
- **Dynamic loading:** program explicitly loading plugins/modules on demand.
- **Optional dependencies:** dependencies needed only by one feature.
- **Reflection or plugin discovery:** modules discovered via metadata or config after runtime startup.

Example: an application starts with its core data-processing library; the "Export PDF Report" feature loads the PDF module only when selected. If the PDF module lacks a symbol or has an incompatible ABI, the application still opens its UI cleanly and fails only when the user invokes the feature.

### Illustrating Error Timing

```text
t0  Loader maps executable and core libraries
t1  Application initializes and becomes ready
t2  User requests report export
t3  Runtime locates and loads PDF plugin
t4  Plugin lacks required symbol
t5  Report export feature fails
```

Do not conclude "because the application started cleanly, all dependencies are fine." Test late-loaded features and infrequently used branches.

## 8. Common Causes of Symbol Conflicts

| Cause | Symptom | Inspection Direction |
| --- | --- | --- |
| Same object included multiple times | Multiple definition | Check object list and link command |
| Two libraries define duplicate global symbols | Linker reports duplicate or picks unintended one per platform rules | Check symbol tables and link order |
| Mismatched naming conventions | Undefined symbol despite function existing in source | Check name mangling, namespaces, exports |
| Symbol hidden or unexported | Library contains code yet loader cannot find symbol | Check visibility/export lists |
| Linked wrong library version | Required symbol missing | Check version, ABI, and actual library path |
| Mixed architectures or ABIs | Invalid symbol/relocation or loader rejection | Check binary metadata and toolchain target |
| Plugin picks wrong copy of another library | Works in one environment yet fails in another | Check dependency graph and search precedence |

### Strong and Weak Symbols

Some formats and linkers allow symbols to be marked **weak**. If a corresponding strong definition exists, the linker may prefer the strong definition; otherwise, platform-specific rules govern how the weak symbol is handled.

Weak symbols help build overrides or defaults in certain designs, yet can hide errors if developers rely on a weak definition without verifying which symbol actually gets chosen. Never use weak symbols to mask missing critical dependencies.

## 9. Common Causes of Missing Libraries

### 9.1. Build Machine and Target Machine Differ

The build machine may have a full set of development libraries installed; the minimal deployment host has only the base OS. If the executable inadvertently dynamically links against a library present on the build host, the release package may lack that dependency.

**Prevention:** build or test in an environment closely matching the target host; generate dependency manifests; verify artifacts inside clean images/machines.

### 9.2. Missing Transitive Dependencies

Developers list direct libraries yet overlook libraries those libraries depend on. When loading on the target machine, the loader reports a missing component that was never explicitly declared.

**Prevention:** inventory the full dependency graph and test loading all required modules.

### 9.3. Unstable Search Paths

An application works in the build directory because the loader finds libraries via local environment paths. Upon deployment, working directories or environment variables change, causing libraries not to be found.

**Prevention:** configure intentional load paths, prefer trusted locations, avoid relying on personal shell environments.

### 9.4. File Name Exists but Wrong Binary

A file with the same name may target another architecture, format, or ABI. The loader locates the file yet still refuses to load it.

**Prevention:** verify architecture/format metadata and library provenance, not merely file name presence.

## 10. Common Causes of Version Incompatibility

### 10.1. Outdated Runtime Version

The executable was built against APIs/symbols available only in a newer library; the deployment environment still provides an older version. The loader fails to find symbols or the runtime rejects the format.

### 10.2. ABI-Breaking Library Update

A new library alters binary contracts while being placed where older executables search. Programs may fail to load or crash when called.

### 10.3. Behavioral Change Without Symbol Change

A function retains the same name and signature yet changes processing semantics. This is why checking symbols alone cannot confirm full compatibility.

### 10.4. Mixing Component Versions

A plugin is built against library A's new version, while the host application loads an older version. Both components may demand identically named symbols while holding different assumptions about ABI or global state.

### 10.5. Multiple Runtime Versions Coexisting

The target host may carry several library versions. If search paths are ambiguous, the application might load a different copy than tested. This is a frequent cause of "machine A works, machine B fails" even when both have a library with the same name.

## 11. Systematic Diagnostic Workflow

When facing a linking or loading failure, gather evidence in sequence:

1. **Identify stage:** did failure happen at build/link, startup, module loading, or after calling a function?
2. **Identify actual artifact:** which executable/module is running? What are its hash, version, architecture, and release source?
3. **Identify actual libraries:** where did the loader look and which file did it load? Does the path match expectations?
4. **Inspect symbols:** which symbols are requested, which are exported, and are there conflicts or version mismatches?
5. **Check compatibility:** do ABI, architecture, OS, runtime, and version policies align?
6. **Check transitive dependencies:** do libraries that the module depends on exist and match?
7. **Reproduce in a clean environment:** use exact deployment packages and configurations to eliminate hidden dev-machine dependencies.
8. **Exercise affected execution paths:** trigger plugin loading or suspected symbols, rather than only opening the application.

### Evidence to Record

| Evidence | Purpose |
| --- | --- |
| Full error message and stage of appearance | Identify what the loader/linker is reporting |
| Actual loaded library paths | Catch wrong-file loads or missing paths |
| Binary metadata and architecture | Catch wrong format/CPU |
| Required vs. provided symbol lists | Catch unresolved, duplicate, or version mismatches |
| Dependency manifest/graph | Locate missing transitive dependencies |
| Runtime/library versions | Check version compatibility |
| Plugin load logs and call timestamps | Catch late-loading failures |
| Hashes and release provenance | Confirm exact artifact, avoiding comparing wrong builds |

## 12. Inspection Tools: Right Kind, Right Platform

Depending on OS and executable format, tool categories reveal details:

| Tool Category | Question Answered | Example Tool Kind |
| --- | --- | --- |
| **Inspect binary format and architecture** | Which OS/CPU does the file target? | Binary header inspector |
| **Inspect symbols** | Which symbols are imported/exported? | Symbol table viewer |
| **Inspect library dependencies** | Which shared libraries does the executable require? | Dependency inspector |
| **Trace loader** | Where does the loader search/load files? | Loader diagnostics or system tracing |
| **Trace system calls/file access** | Which files did the program try to open and with what result? | System call/file tracing |
| **Inspect packages/runtime** | Which package provides the library and at what version? | Package manager, manifest scanner |

Exact command names vary across Linux, Windows, macOS, and other platforms. Never apply an ELF tool to a PE or Mach-O executable without checking format. When sharing logs, scrub personal paths and sensitive information unneeded for diagnosis.

## 13. Fixing Symbol Conflicts

| Case | Potentially Suitable Fix |
| --- | --- |
| Object included twice | Fix build/link configuration so each definition is included only as intended |
| Two libraries share conflicting global symbols | Adjust scope/visibility, namespaces, or export design; avoid depending on accidental link order |
| Missing definition | Add the proper module/library or fix the reference to match actual API |
| Name mangling mismatch | Align compilation conventions/binary interfaces and export rules |
| Symbol unexported | Adjust export list/visibility if it is a supported interface |
| Symbol version mismatch | Supply a library version meeting the contract or rebuild against the supported interface |

Never "fix" by adding a stub/fake definition with the same name just to silence linker errors. If the definition does not fulfill the real contract, the program may build cleanly yet corrupt data or fail obscurely at run time.

## 14. Fixing Missing Libraries and Version Incompatibility

### 14.1. Supplying the Right Library

If a library is genuinely required, deploy the right version, architecture, and trusted source. Install it via the platform package manager or bundle it with the application per release policies.

Do not download a random file with the same name from an unverified source and drop it into a system directory. Verify signatures/hashes, origin, transitive dependencies, and licenses if applicable.

### 14.2. Version Pinning

Locking library or runtime versions in manifests/lockfiles/images keeps build and deployment environments using the same tested components. However, pinning does not mean freezing code forever: keep an active workflow for upgrading versions, applying security patches, and retesting.

### 14.3. Side-by-Side Deployment

If multiple applications need different library versions, deploy multiple copies in isolated locations and configure each app to load its own copy. This prevents cross-app collisions at the cost of extra disk usage, more versions to patch, and operational complexity.

### 14.4. Rebuilding or Upgrading the Application

If a new library drops old ABI/API compatibility, developers may need to update source code, adjust interfaces, and rebuild. Never force an old executable onto a new library by renaming files or creating symlinks when binary contracts are incompatible.

### 14.5. Controlled Rollback

When an update causes errors, roll back to a known-compatible set of artifacts and libraries. Rollback must account for modified data, schemas, and running process state; swapping library files alone may fail if running processes still hold mappings of the old version or data has already been migrated forward.

## 15. Prevention Through Dependency Management

### Manifests and Lockfiles

A dependency manifest describes libraries/modules an artifact needs; a lockfile or deployment metadata pins versions and origins. Depending on the system, this may be embedded inside binaries, placed in packages, or managed by the platform.

### Clean-Environment Testing

Run artifacts in a minimal environment containing only declared components. This uncovers libraries accidentally present on developer machines. Test:

- Basic startup.
- Primary processing paths.
- On-demand plugins/modules.
- Missing or wrong-version dependency cases.
- Library updates and rollbacks.

### Component Inventory and Patching

Record which libraries are statically linked, dynamically linked, and loaded as runtime modules. Scanning only shared libraries on deployment machines misses statically embedded libraries. Combine build metadata, component lists (SBOM if supported), and artifact scanning.

### Controlling Load Sources

Ensure library directories are not writable by untrusted users; avoid ambiguous search paths; verify plugin signatures and provenance. Loading a library brings code into the process and must be treated as a security boundary.

## 16. End-to-End Example: Host Application and Plugin

A data-management application has core features and a report-export plugin. Host application and plugin were built at different times.

### Initial State

- Host application requests symbol `create_exporter` from plugin interface version 2.
- Installed plugin is version 1, exporting only the old interface.
- Loader locates the plugin file yet linking fails to resolve the required symbol version.

The host application may still start if the plugin loads only when the user selects "Export Report." The error surfaces only when the feature is invoked.

### Resolution Options

1. Deploy plugin version 2 compatible with the host application.
2. If older plugins must be supported, maintain a compatibility adapter layer and test behavior.
3. If the interface broke compatibility, declare the minimum version clearly and reject old plugins with a specific message.
4. Verify plugin signature/origin and transitive dependencies before loading.

### Desired Handling Flow

```mermaid
sequenceDiagram
    participant User as User
    participant Host as Host application
    participant Loader as Module loader
    participant Plugin as Report-export plugin
    User->>Host: Launch application
    Host->>Host: Load core components
    Host-->>User: Ready for core features
    User->>Host: Select Export Report
    Host->>Loader: Load plugin on demand
    Loader->>Plugin: Check format, version, symbols
    alt Compatible plugin
        Plugin-->>Loader: Load succeeded
        Loader-->>Host: Provide plugin interface
        Host-->>User: Export report
    else Incompatible plugin
        Loader-->>Host: Specific version/symbol error
        Host-->>User: Feature currently unavailable
    end
```

The application should not treat "plugin file exists" as sufficient. Verify interface, symbols, version, architecture, and plugin dependencies.

## 17. Diagnostic and Acceptance Checklist

- [ ] Determine whether error occurs during compile, link, load, dynamic loading, or execution.
- [ ] Confirm exact running executable/module via version and hash.
- [ ] Verify CPU architecture, binary format, OS, and ABI.
- [ ] Check requested symbols vs. exported symbols.
- [ ] Detect duplicate definitions or unresolved references.
- [ ] List direct libraries and transitive dependencies.
- [ ] Confirm loader finds the right file in a trusted location.
- [ ] Check ABI/symbol versions and API/semantic contracts.
- [ ] Test features using lazy binding or late-loaded plugins.
- [ ] Test on a clean environment matching deployment configuration.
- [ ] Verify update, rollback, and security patching procedures.
- [ ] Inventory both statically linked and dynamically loaded libraries.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Libraries with the same name are interchangeable." | Architecture, symbols, ABI, and required behavior must match. |
| "Loader finding the library means linking will definitely succeed." | Symbols or transitive dependencies may still be missing; ABI may be incompatible. |
| "Undefined symbol always means forgetting to install a library." | Can stem from exports, name mangling, visibility, wrong version, or missing module. |
| "Duplicate symbols are always fixed by reordering libraries." | May mask errors without ensuring the right definition wins; understand symbol rules and export design. |
| "If the application starts, all plugins are compatible." | Plugins may load only when features are invoked. |
| "Same API means same ABI." | API and ABI are two distinct contract layers. |
| "Same ABI means identical behavior." | A library can change semantics even when symbols and layouts still match. |
| "Higher versions are always compatible with lower versions." | Compatibility direction depends on policy and specific changes; version numbers alone prove nothing. |
| "Rollback only requires swapping back the library file." | Consider which version running processes hold, data/schema changes, and related dependencies. |

## 19. Self-Check

**Question 1.** Two object files both define the same global symbol. The linker reports multiple definitions. Is this a missing symbol or a symbol conflict?

**Question 2.** The target machine has a library with the right name, yet the loader reports a missing symbol version requested by the executable. What causes should be checked?

**Question 3.** An application starts cleanly, yet a plugin fails when a user enables a feature. Why did basic startup checks miss it?

**Question 4.** Application A uses library X, and X requires library Y. The target machine has X without Y. Which form of missing dependency is this?

**Question 5.** A new library keeps the exact function names and ABI yet alters error handling. Can the application break? Why?

**Question 6.** Operations wants to update a shared library used by multiple applications. Which conditions should be verified before replacing it?

**Question 7.** A symbol is resolved only on the first function call. Which mechanism explains this error timing?

### Answer Hints

1. **Symbol conflict** caused by multiple competing definitions.
2. Check **symbol/ABI versions**, the actual library selected by the loader, and the interface version requested by the executable.
3. The plugin may be **dynamically loaded on demand**, so it was not exercised on the startup path.
4. **Missing transitive dependency**: Y is a dependency of X.
5. **Yes.** This is behavioral (semantic) incompatibility, even though symbols and ABI match.
6. Verify ABI/API/semantic contracts, list of dependent applications, transitive dependencies, test workflows, restart/rollback plans, and state of running processes.
7. **Lazy binding** can defer symbol resolution until the first call.

## 20. Takeaways

When a program cannot link or load components, separate three questions:

1. **Was the right library found?** If not, check direct dependencies, transitive dependencies, and search paths.
2. **Was the right symbol found?** If not, check definitions, exports, duplicates, name mangling, and symbol versions.
3. **Do the components understand each other properly?** If not, check architecture, ABI, API, and behavior.

A library existing on disk is only a starting prerequisite. For a program to work properly, the library must be the right version, loaded from a trusted source, supply required symbols, and uphold a compatible contract with its caller.

In **the runtime of programs and software in general**, symbol conflicts, missing libraries, and version incompatibilities can surface at multiple points: build, initial loading, plugin loading, or executing a specific code path. Identifying the timing and violated contract layer enables accurate diagnosis, safe deployment, and effective dependency lifecycle management.
