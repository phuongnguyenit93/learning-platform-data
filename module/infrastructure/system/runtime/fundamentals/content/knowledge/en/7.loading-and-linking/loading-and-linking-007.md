# Library Search Paths and Dependency Resolution Order

## Learning Objectives

Within the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**, this lesson helps you:

1. Explain why a program must locate and load libraries/dependencies at startup or during execution.
2. Distinguish **static linking**, **dynamic linking**, **library file lookup**, and **symbol resolution**.
3. Read dependency search order and understand the influence of embedded paths, environment variables, caches, system directories, and loader configuration.
4. Identify differences across common platforms without applying a single search rule to every operating system.
5. Analyze missing-library errors, loading the wrong version, architecture/ABI mismatches, and transitive dependency conflicts.
6. Recommend packaging, configuration, and diagnostic practices so dependency selection is predictable and reproducible.

> **Scope:** Runtime here refers to the runtime of **programs and software in general**, not tied to a single programming language. Examples on ELF/Linux, Windows, and macOS merely illustrate common mechanisms. Exact rules depend on artifact format, loader, OS version, architecture, security policies, and deployment setup.

## 1. Why Must the Runtime Search for Libraries?

A program rarely contains all the code it needs. It may invoke functionality supplied by system libraries, shared libraries, plugins, or components distributed separately by deployers. When the program starts or when a feature is invoked, the execution environment must identify **which library satisfies the requirement**, locate the right file, and set up access to the code/data inside it.

For example, an application may depend on:

- System libraries for file I/O, networking, or OS interfaces.
- Shared libraries packaged alongside the product.
- Plugins loaded when a user enables a feature.
- Runtime components supporting codecs, data processors, or engines.
- Another library that the initial library itself depends on (transitive dependency).

If the loader fails to find a library, finds an incompatible file, or finds a library yet fails to resolve required symbols, the program may fail to start or the corresponding feature may fail.

**"Finding a file with a name matching the library" does not prove it is the right dependency.** You must check library identity, version/ABI, architecture, downstream dependencies, required symbols, and platform loading policies.

## 2. Stages to Distinguish

When saying "find a library," several distinct steps are often lumped together:

| Stage | Question | Example Result |
| --- | --- | --- |
| **Dependency declaration** | Which library or capability does the program request? | Library name, module identifier, version, or import metadata |
| **File / module lookup** | Where does the loader or module manager look? | File path, package, module already in memory |
| **Compatibility check** | Is the found file usable? | Matching architecture, format, ABI, version, and policy |
| **Mapping / loading** | How is the content brought into the execution context? | Memory mapping, code loading, unpacking, or creating a module instance |
| **Linking / symbol resolution** | Which definition are function or data references bound to? | Function address, import table, relocation, or symbol binding |
| **Module initialization** | What initial state must the loaded component set up? | Constructors, initializers, plugin registration, resource allocation |
| **Usage** | How does the program invoke the component? | Function calls, data access, interface or dispatch table calls |

A library can be found and loaded successfully yet **fail to provide a symbol** the program needs. Conversely, a library name may resolve cleanly while its initializer fails due to missing configuration or another dependency.

## 3. Static Linking and Dynamic Linking

Two common distribution approaches directly affect when library lookup occurs:

| Characteristic | Static Linking | Dynamic Linking |
| --- | --- | --- |
| Library code | Needed parts are typically placed into the final artifact at build/link | Artifact retains dependency metadata for the loader to find and load libraries at run time |
| Finding libraries at run time | Usually no need to look up the statically linked library again | Must locate and verify dynamic libraries, directly or transitively |
| Distribution size | May be larger since code is embedded into the artifact | May be smaller per app if shared; full deployment package still must supply/ensure dependencies |
| Updates | Usually requires rebuilding/redistributing the artifact to pick up new library versions | Can update libraries independently if compatible and permitted by policy |
| Version isolation | Each artifact can carry its own code copy; code duplication possible across apps | Risk of conflict when multiple apps need different versions |
| Common errors | Missing code at build time, linker config, licensing/deployment, or dependencies still loaded dynamically | Missing library, wrong version selected, incompatible ABI, transitive dependency errors |

**Static linking does not mean the program has no runtime dependencies.** A program may still need the OS, drivers, data, plugins, or other dynamic libraries. An artifact can also combine statically linked code with dynamic dependencies.

## 4. What Is a Search Path?

A **search path** is one or more locations that a loading mechanism checks when looking for files or modules by dependency name/identifier. Locations can come from:

- Metadata embedded in the artifact at build/link time.
- Process or user environment variables.
- System configuration or OS-managed caches.
- Application directory, installation directory, or standard library directories.
- Paths passed directly when the application requests loading a module.
- Custom search rules of a framework, plugin manager, or runtime engine.

A search path is typically an **ordered list**. The loader tries sources according to its rules; earlier positions can dictate which library gets picked. However, exact ordering and precedence **differ across platforms** and may change under special security modes.

### Conceptual Search Model

~~~mermaid
flowchart TD
    A["Request library X"] --> B{"Suitable module already<br/>in current context?"}
    B -->|Yes| C["Reuse loaded module<br/>if mechanism permits"]
    B -->|No| D["Determine loader / runtime<br/>search rules"]
    D --> E["Try sources in order<br/>defined by platform"]
    E --> F{"Candidate found?"}
    F -->|No| G["Not found error"]
    F -->|Yes| H["Check format,<br/>architecture, ABI, version"]
    H --> I{"Compatible?"}
    I -->|No| J["Report error / try next candidate<br/>if loader supports"]
    I -->|Yes| K["Load / map and resolve symbols"]
    K --> L{"Dependencies and initializer<br/>all succeeded?"}
    L -->|Yes| M["Expose module for use"]
    L -->|No| N["Load / initialization failure"]

~~~

This is a **mental model**, not a universal algorithm describing every loader. Some loaders stop at the first candidate and fail compatibility; some try alternatives; some runtimes check already-loaded modules before searching disk. Always check the exact platform contract when details matter.

## 5. Library Names and Dependency Identifiers

A program can request a library by file name, logical name, soname, install name, module identity, package identity, or another identifier.

| Identifier Form | Meaning | Illustrative Example |
| --- | --- | --- |
| **File name** | Physical file name searched in directories | **libsample.so**, **sample.dll**, **libsample.dylib** |
| **SONAME** | Logical ABI name an ELF library publishes for programs to reference | **libsample.so.2** |
| **Install name / dylib identity** | Path or name identifier Mach-O uses to reference a library | **@rpath/libsample.dylib** |
| **Module / package name** | Identifier at the framework or runtime module-manager level | Module name of an engine or package |
| **Import identity** | Library name recorded in an executable's import table | DLL name in PE import table |

Never infer version or ABI solely from a file name. For instance, **libsample.so** may simply be a symlink pointing to a specific version; a file named **sample.dll** could be replaced by another copy sharing the name with a different ABI. Verify metadata and compatibility contracts, not just string matching.

## 6. Search Order Across Platforms: Reading the Rules Correctly

The examples below show **common configuration sources** and how they participate in lookup. This is not a universal priority table applicable to every release or execution mode.

### ELF on Linux and Similar Systems

For an ELF executable using a dynamic linker, common mechanisms include:

- **DT_RPATH / DT_RUNPATH:** path metadata recorded by the linker in the artifact. They differ in precedence rules and scope affecting transitive dependencies; do not treat them as equivalent.
- **LD_LIBRARY_PATH:** environment variable that can add search directories for the dynamic loader in normal modes. It may be ignored or restricted in secure-execution mode.
- **Cache and system directories:** the loader can use system-generated caches and configured default library directories.
- **Absolute paths or paths containing separators:** certain requests may be treated directly as pathnames rather than library names to search across directories.

With the **glibc dynamic linker**, the general order for a dependency requested by a name **not containing /** in normal mode is:

1. **DT_RPATH** of the executable if **DT_RUNPATH** is absent.
2. **LD_LIBRARY_PATH**, except in cases where the loader ignores this variable due to secure-execution mode.
3. **DT_RUNPATH** of the object requesting the dependency; RUNPATH applies to direct dependencies of that object and does not automatically propagate down the entire dependency tree.
4. Cache **/etc/ld.so.cache** if used.
5. Default system directories, such as **/lib** and **/usr/lib** or architecture/distribution variants.

If the dependency name contains **/**, the loader treats it as a path rather than scanning the directory list above. This summary is specific to glibc; other loaders, system configurations, secure modes, and executable/shared object details can alter rules. Legacy **DT_RPATH** also propagates across the dependency tree differently from **DT_RUNPATH**; do not merge them into a single priority item.

Examples of inspecting ELF metadata:

~~~sh
readelf -d ./app
readelf -l ./app
ldd ./app
~~~

These commands have distinct purposes: **readelf -d** reads the dynamic section, **readelf -l** reads program headers, whereas **ldd** displays dependencies via the environment mechanism. Use **ldd** only on trusted files; for untrusted files, prefer static metadata readers like **readelf** because how **ldd** operates can depend on the loader and platform.

### Windows

For DLLs, Windows search rules depend on how the application calls **LoadLibrary / LoadLibraryEx**, the passed name, search flags, process configuration, and system policies. Involved sources may include:

- The directory containing the application executable.
- Windows system directories.
- The Windows directory.
- The current directory under certain compatibility modes.
- Directories added via mechanisms like **AddDllDirectory** or **LoadLibraryEx** search flags.
- **PATH** in applicable situations and search rules.

**Do not memorize one fixed list and apply it to every DLL loading API.** Windows has *safe DLL search mode*, package dependencies, Known DLLs, redirection, and options altering search order. When an application passes a full path, behavior also differs from requesting by DLL name alone. Check the exact API documentation and process configuration.

### macOS and Mach-O

Mach-O uses load commands to describe dependencies and install names. Common mechanisms:

- **@rpath:** placeholder resolved through runtime search paths provided by load commands such as **LC_RPATH**.
- **@loader_path:** path relative to the image containing the reference.
- **@executable_path:** path relative to the main executable.
- **Absolute or relative install name:** may directly reference a location or follow a path convention.
- **Dyld shared cache:** may provide many system libraries organized/cached by the operating system.

dyld environment variables may be restricted by System Integrity Protection and security policies. Consequently, a configuration that works when running a self-built app from a terminal might not behave identically when running a signed app or an app launched via another system mechanism.

### Quick Comparison

| Platform | Metadata in Artifact | Common Runtime Configuration | Watchouts |
| --- | --- | --- | --- |
| **ELF/Linux** | **DT_NEEDED**, **DT_RPATH**, **DT_RUNPATH** | **LD_LIBRARY_PATH**, loader cache, default directories | RUNPATH and RPATH have different rules; secure mode may restrict environment variables |
| **Windows/PE** | Import table, delay-load metadata | DLL search order, API flags, **PATH**, **AddDllDirectory** | Order depends on API, safe search mode, redirection, and process config |
| **macOS/Mach-O** | Load commands, install name, **LC_RPATH** | **@rpath**, **@loader_path**, **@executable_path**, dyld | SIP/code signing can affect environment variables and paths |
| **Custom runtime/plugin engine** | Module metadata or manifest | Engine-defined search paths and registries | Rules may differ from OS native loaders |

## 7. Relative Paths and Module Location

A relative path has meaning only when you know **what it is relative to**. A path like **./plugins** might be resolved against the current working directory, the executable's directory, the loading module's directory, or a base path supplied by the application.

Three locations should be distinguished:

1. **Current working directory (CWD):** the process's working directory. It can change and is not necessarily where the executable resides.
2. **Executable directory:** location of the main program; useful for bundling the application with libraries or plugins.
3. **Module/loader directory:** location of the library requesting another dependency; especially important when a plugin has its own dependencies.

Example of an installed application layout:

~~~text
product/
  app
  lib/
    libcore.so
  plugins/
    image/
      image-plugin.so
      libcodec.so
~~~

If **image-plugin.so** requires **libcodec.so**, search paths designed around the **app** executable might not suffice. Determine whether the loader evaluates relative paths from the plugin, the plugin's RUNPATH, or another configuration. A plugin might work on a dev machine because CWD happened to point to the build directory, yet fail when the service runs from another directory.

**Never rely on an implicit CWD** for essential libraries or resources. Use paths anchored to the executable/module, explicit deployment configuration, or platform-supported lookup mechanisms.

## 8. Dependency Selection Order and Dependency Graph

An application may depend on A; A depends on B and C; C depends on D:

~~~mermaid
flowchart TD
    APP["Application"] --> A["Library A"]
    A --> B["Library B"]
    A --> C["Library C"]
    C --> D["Library D"]
~~~

The loader must resolve not only direct dependencies, but also **transitive dependencies**. If A is found while C or D is missing, loading A or the application can fail.

### Two Different Orders

| Order | Meaning | Example |
| --- | --- | --- |
| **Search precedence** | When multiple locations hold candidates for the same dependency identity, which source is checked first? | App directory, RUNPATH directories, cache, system directories per loader rules |
| **Load/initialization order** | In what sequence are dependencies loaded, linked, and have initializers run? | A dependent module generally needs to be ready before modules using it, subject to platform rules and exceptions |

These two orders are related yet distinct. The loader may search files in one order, then process the dependency graph under another rule. Finding one library first **does not automatically mean its initializer runs first** on every platform.

### Multi-Version Conflicts

Suppose an application has two libraries:

- A requires **libcodec** ABI version 1.
- B requires **libcodec** ABI version 2.

If both dependencies are identified by the same logical name and share the same namespace, the loader might pick one version that fails to satisfy both sides. Depending on format and mechanism, the system may:

- Refuse to load due to missing compatible version/symbols.
- Load one copy, causing the other component to fail during linking or run time.
- Allow multiple copies to coexist in separate namespaces or paths.
- Use application/runtime packaging or isolation to separate dependency graphs.

**No single solution applies to all loaders.** SONAMEs, symbol versioning, side-by-side assemblies, application-local DLLs, framework bundles, package isolation, and plugin-specific paths are distinct mechanisms that must match the platform.

## 9. Finding the File Is Not Enough: ABI and Symbols

After locating a file, the system must still confirm it is compatible with the caller.

### Compatibility Checks

- **Format:** is the file an image/module type understood by the loader?
- **Architecture:** does x86-64, ARM64, or another ISA match the process?
- **ABI:** do calling conventions, data layouts, type sizes, exception/unwind, TLS, and binary rules match?
- **Version:** does the library provide the interface version needed by the application?
- **Symbols:** do required function/data names exist and are they exported with suitable visibility?
- **Downstream dependencies:** can the library's own dependencies be resolved?
- **Security policy:** do signatures, permissions, trust zones, or load policies permit it?

A library can have the right name and architecture yet **be ABI-incompatible**. For example, changes to parameter passing, struct layout, or ownership rules can break the application even when symbols are found.

### Symbol Resolution

Library lookup finds the **module/image**. Symbol resolution finds the **specific definition** for a reference to a function or data item. In dynamic linking, this may use symbol tables, import/export tables, relocations, symbol versions, or namespace/visibility rules.

Some loaders allow symbols to resolve across multiple loaded modules; symbol search order can influence which definition gets chosen. Some platforms or plugin engines use separate namespaces, scopes, or handles to minimize collisions. Thus distinguish:

1. **Library search path:** chooses which file/module.
2. **Symbol lookup scope/order:** chooses which definition among eligible modules.
3. **Version/ABI check:** verifies the selected definition satisfies the binary contract.

## 10. Plugins and Dynamic Loading at Run Time

Not all libraries are loaded when a process starts. An application may load plugins or optional modules when a user enables a feature. Search paths may be controlled by the application/plugin manager or delegated to OS loader APIs.

A typical plugin flow:

~~~mermaid
flowchart TD
    A["Feature requested"] --> B["Read manifest / plugin identity"]
    B --> C["Find file per application policy"]
    C --> D["Loader maps image and dependencies"]
    D --> E["Check ABI / interface version"]
    E --> F["Call plugin initialization entry point"]
    F --> G["Register capabilities"]
    G --> H["Use plugin"]
    E -->|Incompatible| X["Reject plugin"]
    D -->|Load error| X
    F -->|Init error| X
~~~

For plugins, finding the file is insufficient. The application needs a **plugin contract**: interface/version, data passing, access permissions, thread-safety rules, resource ownership, and shutdown/unload conventions.

If unloading is permitted, ensure no threads, callbacks, function pointers, or data still point into the module being removed. Otherwise, calls may enter unmapped memory. Some systems choose never to unload plugins until the process exits to simplify lifecycle management.

## 11. Security Risks of Search Paths

Search paths are not merely convenience settings; they determine **which code is trusted and executed**. If an attacker can place a forged file into a prioritized directory, the application may load unintended code (often called DLL preloading/search-order hijacking or library hijacking depending on platform).

Mitigations:

- Avoid including the current directory or broadly writable directories in search paths of privileged components.
- Use application or system directories with tightly controlled write permissions.
- Specify explicit module paths when APIs and deployment models allow.
- Verify signatures, package provenance, and file permissions in deployment pipelines.
- Restrict environment variables capable of altering search paths in privileged processes or production environments.
- Never load plugins from locations arbitrarily writable by untrusted users.
- Maintain dependency lists and audit versions/provenance during build and release.

Controls must match OS mechanisms. For example, **LD_LIBRARY_PATH** is restricted in secure-execution modes; Windows provides safe DLL search mode and API flags; macOS has code signing/SIP policies. **Do not assume an environment variable behaves identically in every context.**

## 12. Diagnosing Search and Dependency Selection Errors

When a program reports a missing library or loads the wrong version, follow this sequence:

1. **Identify dependency identity:** what name does the artifact request? Is there a full path, SONAME, install name, DLL import, or module identity?
2. **Identify the actual loader:** OS loader, runtime engine, plugin manager, or a custom loader?
3. **Inspect the process environment:** CWD, executable path, module path, environment variables, user, permissions, and secure mode.
4. **Inspect artifact metadata:** direct dependencies, RPATH/RUNPATH, import tables, load commands, architecture, and ABI.
5. **Trace candidate order:** which directories/files did the loader try, which file was picked, and why were candidates rejected?
6. **Check the dependency graph:** does the found library have missing or conflicting sub-dependencies?
7. **Check symbols and versions:** missing file, missing symbol, and missing symbol version are three different errors.
8. **Compare working and failing environments:** differences in paths, versions, architectures, permissions, environment variables, and launch method.

### Symptom and Inspection Table

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| library not found / DLL not found | Missing file, search path omits directory, wrong identity name | Read dependency metadata, check search order and file system |
| Library found but reports wrong format/architecture | Mixed x86/x64/ARM, invalid image, incompatible ABI/format | Check headers, machine type, ABI, and process architecture |
| Reports missing symbol/function | Outdated library, unexported symbol, different visibility, wrong version | Check export/symbol tables and API version |
| Works on dev machine but fails in production | Dev has PATH/RPATH/CWD or system-wide libraries missing in production | Compare process environment, bundles, and dependency closure |
| Loaded wrong copy with same name | Search path prioritizes another folder, env var, or CWD interference | Record the absolute path of the module actually loaded |
| App starts cleanly but plugin fails | Plugin has its own dependencies, incompatible ABI, different policy | Check transitive dependencies and plugin interface |
| Error occurs only after running for a while | Lazy binding, on-demand plugin load, unloaded module, or rare code path | Track load timing, module identity, and initialization errors |
| Two versions coexist yet wrong symbol is picked | Namespace/symbol scope or interposition | Check symbol lookup scope, versioning, and load method |

### Reference Tools

| Platform | Common Tools | Purpose |
| --- | --- | --- |
| ELF/Linux | **readelf**, **objdump**, **ldconfig -p**, **LD_DEBUG=libs** in suitable environments | Inspect dependencies, path metadata, cache, and library lookup traces |
| Windows | **dumpbin /DEPENDENTS**, **Dependencies**, Process Monitor, debugger loader events | Inspect imports, actual DLL paths, and load events |
| macOS | **otool -L**, **otool -l**, dyld diagnostics per environment | Inspect install names, load commands, and dependency paths |

These are platform-specific diagnostic tools; output depends on OS/toolchain version and security policy. Do not enable loader debug logging in production without understanding performance impact and sensitive data exposure in logs.

## 13. Designing Stable Dependency Paths

Reproducible deployments require controlling both **dependency sources** and **selection order**:

- **Bundle with the application** libraries needing dedicated versions, following platform-supported mechanisms.
- **Use system libraries** when compatibility contracts and update policies are clear; never assume every host has the exact version installed.
- **Embed appropriate path metadata** at build time (e.g., RUNPATH or rpath) and verify on the real deployment layout.
- **Do not rely on accidental PATH/CWD** from a dev shell; services, scheduled tasks, containers, and GUI launchers may have different environments.
- **Verify dependency closure:** every required transitive library must be reachable.
- **Manage ABI/versions** via versioning, manifests, lockfiles, or equivalent policies.
- **Isolate plugin dependencies** if multiple versions are needed, using namespaces or isolation mechanisms when supported.
- **Control directory permissions** and provenance to prevent loading untrusted code.
- **Test in a clean environment** (clean deployment/container/VM) rather than only on a dev machine with many preinstalled libraries.

### Packaging Layout Example

~~~text
app/
  bin/
    product
  lib/
    libcore.so.3
    libcodec.so.2
  plugins/
    report/
      report-plugin.so
      libreport-format.so.1
  config/
    product.conf
~~~

The layout works only if the loader and metadata are configured to find the right **lib** directory and plugin-specific dependencies. Putting files in the right folder **does not automatically make the loader find them**. Search paths, permissions, ABI, and loader behavior must be verified on the actual deployment platform.

## 14. Self-Check Exercises

**Question 1.** An application has direct dependency A, while A depends on B. The production machine has A but lacks B. Is the application guaranteed to start?

**Suggested answer:** No. B is a transitive dependency and the loader may need to locate/load it when processing A. The entire dependency graph must be satisfied.

**Question 2.** LD_LIBRARY_PATH contains a directory holding a library with the same name as one in a system directory. Can we conclude the loader always picks the copy from the environment variable?

**Suggested answer:** No. You must consider RPATH/RUNPATH metadata, how the loader handles dependencies, secure-execution mode, and system configuration. A single simplified order cannot be applied to every case.

**Question 3.** The program finds the DLL yet reports a missing imported function. Is this a search path error?

**Suggested answer:** The file was found; inspect exports/symbols, version, ABI, and compatibility. The path may be right while the library contents fail the contract.

**Question 4.** Why can CWD let a plugin run when tested from a terminal yet fail when run as a service?

**Suggested answer:** A service's CWD may differ. If the plugin or application uses relative paths resolved against CWD, lookup locations change. Use deterministic base paths or explicit search policies.

**Question 5.** Can an application use two versions of a library with the same name simultaneously?

**Suggested answer:** Depends on the loader, namespaces, packaging, and ABI. Some mechanisms allow side-by-side or isolated namespaces; do not assume every loader permits this.

**Question 6.** Why can finding the exact right library still fail at run time?

**Suggested answer:** Wrong ABI, missing symbol/version, incompatible sub-dependency, failed initializer, or caller violating the contract.

**Question 7.** Does embedding library paths in the executable guarantee protection against library hijacking?

**Suggested answer:** Not automatically. Directory permissions, file provenance, search precedence, security modes, and active override mechanisms must all be controlled.

## 15. Takeaways

**Library search paths** govern where the loader or runtime looks for modules; **dependency selection order** governs which candidate wins when multiple sources exist. After finding a file, the system still must verify format, architecture, ABI, version, symbols, and the entire dependency graph. Static linking, dynamic linking, plugin loading, and symbol resolution are distinct stages/mechanisms and should not be collapsed into one concept.

There is no universal search order across platforms. For stable execution, understand the exact loader in use, configure paths deliberately, manage transitive dependencies, and test from clean deployment environments. **A file with the same name is not necessarily the right library; a located library is not necessarily a compatible library.**
