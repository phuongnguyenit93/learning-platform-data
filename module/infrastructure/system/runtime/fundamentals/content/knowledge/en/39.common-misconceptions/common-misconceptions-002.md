# Native Programs May Still Require Libraries and Supporting Services at Run Time

A program compiled to native machine code can execute directly on the target platform's CPU, yet that does not mean the executable contains everything needed to operate. At startup, the process may still require a dynamic linker, shared libraries, runtime support, system calls, kernel services, drivers, configuration files, certificate data, a timezone database, plugins, or network services. If any component is missing, incompatible, or inaccessible, the program may fail to start, start with missing features, or fail only upon reaching a specific code path.

This lesson belongs to the **Common Misconceptions** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages** module. In this module, runtime refers to the runtime of programs and software in general, not belonging to any single programming language. This lesson clarifies that "native" describes how program code is executed on the target platform, whereas the ability to run standalone depends on the entire environment and required dependencies. We will distinguish static/dynamic libraries, loaders and ABI, OS services, runtime support, plugins, bundled data, and external services; then examine how to package, deploy, and diagnose dependency failures.

After this lesson, you will be able to:

- Explain why a native executable does not mean a dependency-free program.
- Distinguish native code, ahead-of-time compilation, and managed execution.
- Distinguish static linking, dynamic linking, and dynamic loading.
- Understand the role of the dynamic linker/loader, symbol resolution, and library search paths.
- Explain ABI and why a library with the right name can still be incompatible.
- Identify dependencies from the OS, kernel, drivers, runtime support, and configuration data.
- Distinguish linked libraries from external services accessed over the network.
- Understand the limits of static linking and container packaging.
- Inventory runtime dependencies and package them properly.
- Diagnose errors involving missing libraries, wrong architecture, ABI mismatch, missing data files, or unavailable dependencies.

## 1. Native Describes Execution Method, Not Degree of Independence

A **native** executable typically contains machine code generated for a specific CPU architecture and executable format of a platform. When run, the operating system loads the executable into a process and sets up the environment required for the CPU to execute that code.

Native is often contrasted with execution models requiring a managed runtime or dedicated virtual machine. However, this distinction does not mean native programs use no runtime support. A native program can still call standard libraries, runtime libraries, system APIs, dynamic loaders, or operating system services.

### 1.1. Three Different Questions

| Question | Meaning | Example |
|---|---|---|
| How is the program executed? | Native machine code, interpreted, bytecode/VM, or hybrid model | An ELF executable running on Linux |
| What does the program need to run? | Runtime dependencies and environment | Shared libraries, kernel APIs, certificate bundle |
| How independently can the program be deployed? | Degree to which dependencies are bundled or provided by the platform | A binary bundled with private libraries that still needs the OS |

A native executable can depend on many shared libraries. Conversely, a program using a managed runtime can also be packaged with its runtime to reduce installation requirements on the target machine. Execution mechanism and degree of self-containment are two separate axes.

### 1.2. Native Is Usually Tied to a Target Platform

A native executable is built for a specific target, such as:

- CPU architecture: x86-64, ARM64, or another architecture.
- Operating system: Linux, Windows, macOS, or embedded systems.
- Platform binary format and calling convention.
- ABI and version of the system interfaces used.

A native binary for one target does not automatically run on another target merely because both share the same CPU family. The OS, binary format, ABI, system call interface, and dependencies must also be compatible.

## 2. What Is a Runtime Dependency?

A **runtime dependency** is any component a program needs at startup or when executing a feature. Dependencies may reside inside the executable, be loaded from the filesystem, be provided by the OS, or live on another system.

Common categories:

1. **Shared libraries:** shared libraries loaded by the loader at startup or during execution.
2. **Runtime support libraries:** components supporting memory allocation, exception handling, threading, startup/shutdown, or standard library functionality.
3. **OS interfaces:** system calls, system libraries, service managers, IPC, and core OS services.
4. **Drivers and devices:** graphics, audio, network, storage, USB, or specialized hardware drivers.
5. **Runtime data:** certificate bundles, timezone data, locale data, models, schemas, plugins, configuration, and resource files.
6. **External services:** DNS, databases, message brokers, authentication providers, APIs, or object storage.
7. **Platform facilities:** GPU runtimes, cryptographic providers, container runtimes, or hypervisor interfaces.

### 2.1. Dependencies Are Not Necessarily Library Files

An application can start successfully yet fail to function if the database is not ready, the certificate bundle is missing, DNS cannot resolve, or a driver does not support the device. These components are operational dependencies even though the linker does not record them in the shared library list.

### 2.2. Dependencies Can Be Mandatory or Optional

- **Required at startup:** if missing, the process cannot start or reach readiness.
- **Required per feature:** the process starts, but the corresponding feature fails if the dependency is absent.
- **Optional:** the program can run with degraded mode or reduced features.
- **Environment-specific:** needed only on a certain OS, device, plugin, or deployment profile.

This classification is useful when designing startup checks, readiness probes, and error messages.

## 3. Static Linking, Dynamic Linking, and Dynamic Loading

These terms describe how an executable locates and uses library code.

| Mechanism | How is library code provided? | Timing of linking/loading |
|---|---|---|
| Static linking | Object code from a static library is included into the executable | Primarily at build/link time |
| Dynamic linking | The executable references external shared libraries | Typically handled by the loader when the process starts |
| Dynamic loading | The program actively requests loading a module/library | Can occur during execution |

### 3.1. Static Linking

With static linking, the linker embeds the needed code from a static library into the executable. The target machine does not need the original static library file to run that executable.

However, static linking resolves only the components embedded into the binary. It does not automatically package:

- The kernel and system call interface.
- Drivers or devices.
- Configuration files and runtime data.
- Plugins loaded later.
- External services.
- Shared libraries still referenced by the binary or other modules.

### 3.2. Dynamic Linking

With dynamic linking, the executable contains metadata about required shared libraries. The loader locates compatible libraries, maps them into the process, and performs symbol resolution/relocation according to the platform.

Benefits can include smaller binary size, code sharing across multiple processes, and independent library updates. In return, deployment must provide compatible libraries and the loader must be able to find them.

### 3.3. Dynamic Loading

An application can load plugins or modules after startup. For example:

- File-format handling modules.
- Integration plugins.
- Database backends.
- Drivers or providers selected by configuration.
- Third-party extensions.

This kind of dependency may not appear in the list of libraries loaded immediately when the process starts. Failures appear only when a user enables the feature or the application requests that module.

### 3.4. Static Linking Does Not Mean an Absolutely Static Executable

A binary can statically link some libraries while still dynamically linking others. An executable may also still require a dynamic loader or system libraries depending on how it was built. Inspect the actual binary artifact rather than inferring from a "static" label.

## 4. What Does the Dynamic Linker/Loader Do?

The dynamic linker/loader is a platform component responsible for bringing the executable and required shared libraries into the process's address space, then preparing symbol references so code can run.

General flow:

1. The OS identifies the executable format.
2. The loader reads metadata about the interpreter or dynamic linker if the binary requires one.
3. The dynamic linker locates dependent shared libraries.
4. Libraries are mapped into the process.
5. Symbols are resolved and relocations are performed.
6. Platform-specific initialization routines are invoked.
7. Control is transferred to the program's entry point.

~~~mermaid
flowchart TD
    A["OS receives request to run executable"] --> B["Read binary format and metadata"]
    B --> C{"Has dynamic dependencies?"}
    C -- "Yes" --> D["Dynamic linker searches shared libraries"]
    D --> E["Load libraries and resolve symbols"]
    C -- "No" --> F["Prepare executable per format"]
    E --> G["Relocation / initialization"]
    F --> G
    G --> H["Transfer to entry point"]
    H --> I["Process executes"]
~~~

The diagram is a generalized model. Exact ordering and components differ across ELF/Linux, PE/Windows, Mach-O/macOS, and other platforms.

### 4.1. Missing Libraries Can Prevent Process Startup

If a mandatory shared library cannot be found, the loader may abort startup and report an error. Application code may never reach its entry point, so application logs might not even exist.

### 4.2. Finding a Library Does Not Guarantee Usability

A library may exist yet fail because of:

- Wrong CPU architecture.
- Wrong binary format.
- Missing symbol required by the executable.
- Incompatible symbol version.
- Mismatched ABI or calling convention.
- Missing transitive dependencies of the library itself.

Therefore, checking only whether a filename exists is insufficient.

### 4.3. Transitive Dependencies

An executable can depend on library A; library A in turn depends on B and C. If B is missing, the application still fails even though A is present. You must inspect the entire dependency graph that the loader actually requires.

## 5. Library Search Paths and Lookup Environment

The loader needs rules to find shared libraries. Search sources can include:

- Metadata/paths embedded in the executable.
- Default system directories.
- Linker cache or loader configuration.
- Search paths specific to the executable's mechanism.
- Platform-supported environment variables.
- Installation directory or application bundle.

### 5.1. Each OS Has Its Own Rules

For example:

- ELF on Linux may use **DT_NEEDED**, **RPATH/RUNPATH**, the loader cache, and related environment variables.
- Windows uses DLL search rules across the loader, application directory, system locations, and specific search configurations.
- macOS uses install names and mechanisms such as **@rpath**, **@loader_path**, or **@executable_path**.

These are platform-specific examples; do not apply one OS's search rules to another OS.

### 5.2. Search Paths Are Part of the Deployment Contract

If a binary is built assuming libraries reside in one directory while the deployment package places them elsewhere, the loader may fail to find dependencies. Explicitly define installation directories, relative paths, application bundles, or image layouts.

### 5.3. Search Paths Can Introduce Security Risks

If the loader searches for libraries in a directory writable by untrusted users, the executable could load unintended code. Protect directory write permissions, avoid ambiguous search paths, and follow OS security mechanisms.

## 6. ABI: Why a Library with the Right Name Can Still Be Incompatible

**ABI (Application Binary Interface)** specifies how compiled components interact at the binary level. An ABI can cover:

- Calling conventions and parameter passing.
- Return value passing.
- Register usage and stack layout.
- Data type sizes, alignment, and structure layout.
- Symbol naming/mangling and symbol versioning.
- Exception/unwinding rules.
- Memory allocation/deallocation rules across boundaries.
- Conventions for interacting with the OS and base libraries.

Two components can use the same language or the same API names yet be ABI-incompatible if built for different platforms, compiler/runtime ABIs, or versions.

### 6.1. API and ABI Are Different

- **API** describes the source-level interface or contract used by programmers.
- **ABI** describes how compiled binaries call and exchange data.

An unchanged API does not guarantee an unchanged ABI. Changing structure layout, calling convention, or symbol exports can break binary compatibility even when function names remain identical.

### 6.2. ABI Depends on Target

ABIs can differ by:

- OS and CPU architecture.
- Toolchain and compiler options.
- Runtime/library implementation.
- Platform version.
- Data types and alignment rules.

An x86-64 Linux binary is not automatically compatible with ARM64 Linux or x86-64 Windows.

### 6.3. Memory Ownership Across ABI Boundaries

If one module allocates memory and another frees it, both sides must use compatible allocators and ownership rules. Mixing different allocators/runtimes can cause corruption or hard-to-reproduce bugs. Contracts should specify who allocates, who frees, and which API performs cleanup.

## 7. Runtime Support Libraries Can Still Be Needed in Native Programs

A native executable may require supporting components for basic operations:

- Process and library initialization.
- Memory allocation/deallocation.
- Exception handling or stack unwinding.
- Threading and synchronization.
- I/O, formatting, and locale.
- Cryptography or compression.
- Startup/termination routines.
- Runtime metadata or instrumentation.

These capabilities may live in static libraries, shared libraries, OS APIs, or be integrated into the binary by the compiler/runtime.

### 7.1. Not Every Program Needs the Same Runtime Library

A minimal executable might use only a small set of system interfaces. A large application might require many support libraries. Actual dependencies depend on code paths, build flags, compiler/toolchain, and packaging.

### 7.2. Runtime Support Is Not Necessarily a Managed VM

A library supporting memory allocation, exceptions, threading, or startup routines is still runtime support even though the program executes native machine code and has no separate virtual machine.

### 7.3. Static Runtime Support Still Has Provenance and Versions

If runtime support is statically linked into a binary, that code lives inside the executable. Updating it typically requires rebuilding/relinking the application or releasing a new binary. This differs from updating a shared library independently on the target machine.

## 8. OS APIs, System Calls, and Kernel Services

Native code does not run in a vacuum. A process typically interacts with the operating system through APIs and system calls to use resources.

Example services:

- Process/thread creation and scheduling.
- Virtual memory and memory mapping.
- Files, directories, and filesystems.
- Sockets, networking, and IPC.
- Timers, clocks, and signals/events.
- Permissions, identity, and security policies.
- Device access and I/O.

### 8.1. System Libraries and System Calls Are Not the Same Concept

Applications typically call APIs from system libraries. A library may handle logic in user space and then invoke a system call when kernel privilege is required.

For instance, a file I/O function may involve user-space buffering alongside system calls to read/write the file. Thus, "using a system library" and "making a system call" are related but distinct layers.

### 8.2. Kernel Version and System Interface

A binary may require a system call or kernel feature missing on an older kernel. In that case, the program may fail to start or a feature may fail only when invoked.

### 8.3. Permissions and Policies Are Also Dependencies

A file exists, yet the process lacks read permission; a socket exists, yet policy blocks the connection; a device is present, yet the container is not allowed to access it. Physical presence of a dependency does not mean the process can use it.

## 9. Drivers and Hardware Devices

A native program may need drivers or device runtime support to use GPUs, audio, cameras, storage, network adapters, or specialized hardware.

### 9.1. Drivers Typically Belong to the Platform Layer

Applications may call vendor or OS user-space APIs; kernel drivers or background services handle the actual device communication. Some platforms also require separate user-space drivers/runtimes.

### 9.2. GPUs as a Multi-Layer Example

An application using a GPU may need:

- Compatible GPU hardware.
- Kernel driver.
- User-space driver.
- Compute/graphics runtime.
- Math libraries or kernel compiler/runtime.
- Device firmware and device access permissions.

Missing one layer can prevent the application from detecting the GPU or force a CPU fallback.

### 9.3. Device Presence Does Not Guarantee Compatibility

You must check model, capabilities, driver version, firmware, runtime version, and access permissions. An API available on a developer workstation is not guaranteed to be supported on every deployment machine.

## 10. Plugins and Dynamically Loaded Modules at Run Time

Plugins are dependencies selected or loaded by configuration while the process is running. They extend functionality but increase the number of states to manage.

### 10.1. Plugins May Not Appear in Initial Executable Inspection

The executable may contain only plugin names or lookup rules. The actual library is loaded only when:

- A user enables a feature.
- A file of a specific format is opened.
- Configuration selects a backend.
- A device is detected.
- An event triggers an extension.

### 10.2. Plugins Require ABI Compatibility

Plugins typically must match the host's ABI, interface version, architecture, calling convention, and ownership rules. Clear version negotiation or plugin contracts are needed.

### 10.3. Buggy Plugins Can Crash the Host

If a plugin runs in the same process, a memory error or crash can take down the entire application. When higher isolation is required, extensions can run in separate processes communicating via controlled IPC/protocols.

### 10.4. Do Not Load Plugins from Untrusted Locations

Control plugin sources, signatures/integrity where available, directory write permissions, and update policies. Dynamic loading is a code-execution boundary, not merely a file-read operation.

## 11. Runtime Data: Config Files, Certificates, and Background Data

An executable might need no additional libraries yet still fail to operate if it lacks data required at run time.

Examples:

- Configuration files and policies.
- Certificate authority bundles.
- Timezone databases.
- Locale/Unicode data.
- Schemas, templates, and static assets.
- Models or lookup tables.
- Plugin manifests.
- Database migrations or query metadata.
- Dictionaries, rule sets, or updated data files.

### 11.1. Certificate Bundles

An HTTPS client typically needs a trust store or certificate bundle to verify server certificates. A binary can start normally yet fail TLS connections if the trust store is missing, at the wrong path, or outdated.

### 11.2. Timezone and Locale Data

Libraries can provide date/time formatting APIs, yet need data packages to know regional rules, DST, or locales. Missing data can cause incorrect formatting or failure to resolve timezones.

### 11.3. Configuration Is a Mutable Dependency

Configuration files can determine endpoints, plugins, feature flags, paths, or credential providers. Define source, schema, access permissions, validation, and behavior when missing or invalid.

### 11.4. Do Not Confuse Data Dependencies with Code Dependencies

Shared libraries supply executable code; certificate bundles or timezone databases supply data. Both are needed at run time, but their versioning, updates, and verification differ.

## 12. External Services Are Also Runtime Dependencies

A program may need other services to complete an operation:

- DNS resolvers.
- Databases.
- Message brokers.
- Authentication/identity providers.
- HTTP APIs.
- Object/file storage.
- License servers.
- Secret managers.
- Telemetry collectors.

### 12.1. A Process Can Start While Dependencies Are Not Ready

Many applications connect to dependencies only when the first request arrives. Therefore, process startup succeeding does not prove the entire system is ready.

### 12.2. Dependencies Have Multiple Failure States

A dependency can:

- Fail name resolution.
- Fail to establish a network connection.
- Fail TLS/authentication.
- Connect, yet perform operations slowly.
- Reject requests due to quota or policy.
- Drop connections transiently.

Readiness checks must accurately reflect which dependencies are truly mandatory to serve traffic.

### 12.3. Timeouts, Retries, and Circuit Breakers

Out-of-process dependencies have independent latency and failure modes. Applications need timeouts, bounded retries, backoff, idempotency, and appropriate degraded modes. Unbounded retries can turn a slow dependency into cascading overload.

### 12.4. Not Every Dependency Should Block Startup

A telemetry service might be optional; the primary database might be mandatory. Classifying dependencies helps decide whether the process should fail fast, wait for readiness, or run with reduced features.

## 13. Build-Time Dependencies Differ from Runtime Dependencies

Some components are needed only when compiling or packaging; others are needed when the executable runs.

| Type | When needed | Example |
|---|---|---|
| Build dependency | Build/compile/link | Compiler, linker, headers, static archives |
| Test dependency | Running tests/validation | Test framework, mock server, fixtures |
| Packaging dependency | Building images/packages | Package manager, bundler, signing tool |
| Runtime dependency | Starting or executing features | Shared libraries, certificate data, database |
| Optional runtime dependency | Only when enabling a feature | Plugins, GPU backend, export module |

### 13.1. A Successful Build Does Not Prove a Complete Runtime Environment

A build machine may have every library and tool installed. The binary is then moved to a clean machine lacking those shared libraries or data files. Build pipelines should validate artifacts in an environment close to the deployment target.

### 13.2. Do Not Package a Compiler Just Because Runtime Is Needed

Compilers, linkers, and build tools are usually unnecessary on production hosts once the binary is fully built. However, runtime support libraries or system libraries referenced by the binary may still be required.

### 13.3. Dependency Manifests Should Classify by Phase

A good manifest indicates which dependencies are needed at build, test, package, startup, and per runtime feature. This helps reduce image size without omitting required components.

## 14. Does Static Linking Make a Program Completely Standalone?

Static linking can reduce dependencies on user-space shared libraries, but it does not eliminate all dependencies.

### 14.1. Dependencies That Still Remain

- Kernel and system call interface.
- Permissions, filesystem, and device access.
- DNS resolver configuration and network environment.
- Certificate trust store if the program uses TLS with system configuration.
- Timezone/locale data if required by the application.
- Dynamically loaded plugins/modules.
- Databases, APIs, or external services.
- Device drivers and firmware.

### 14.2. Data or Libraries Can Be Embedded in the Binary

An application can bundle certificates, timezone data, assets, or libraries into the executable. This turns external file dependencies into data/code inside the binary, but still requires updating the binary whenever that content changes.

### 14.3. Static Linking Has Trade-offs

- Larger binaries.
- Multiple processes may hold duplicate copies of code instead of sharing one library mapping.
- Library security updates may require rebuilding and redeploying the application.
- Licensing/redistribution terms may differ.
- Some libraries or platform interfaces do not support static linking as desired.

Static linking should not be treated as inherently superior to dynamic linking by default. Choose based on deployment, patching, footprint, and compatibility goals.

## 15. Containers Do Not Automatically Carry All Runtime Dependencies

A container image packages the filesystem and metadata needed for a container, yet the process still uses the host kernel and may depend on external resources or services.

### 15.1. What Does a Container Typically Carry?

An image may contain:

- Executables.
- Shared libraries.
- Runtime support.
- Certificate/locale/timezone data.
- Default configuration.
- Plugins and resources.

What gets included depends on the Dockerfile/build process or equivalent packaging mechanism.

### 15.2. Containers Still Use the Host Kernel

Containers do not carry a separate kernel in the standard model. System calls are handled by the host kernel, and compatibility depends on kernel features, architecture, namespaces, cgroups, and security policies.

### 15.3. Some Dependencies Live Outside the Image

- Host GPU/device drivers.
- Mounted secret/config volumes.
- DNS and networking.
- Databases/APIs.
- Kernel modules.
- Runtime sockets or host services.

Therefore, an image that runs on one node may not run on another if capabilities or host dependencies differ.

### 15.4. Minimal Images Need Real Testing

Minimal images may lack a shell, certificate bundle, timezone data, shared libraries, or user/group metadata that an application assumes exist. Verify actual functionality and dependencies, not merely whether the binary can be executed.

## 16. Compatibility: Architecture, OS, ABI, and Library Versions

For a binary to work, multiple compatibility layers must align.

### 16.1. CPU Architecture

A binary must be built for the matching architecture or run through a supported translation/emulation mechanism. Compatibility cannot be inferred merely because both machines are 64-bit computers.

### 16.2. Executable Format and OS

ELF, PE, and Mach-O are different formats. The OS loader must understand the corresponding format and metadata.

### 16.3. ABI and Symbol Versions

Shared libraries can have the same filename while exporting different symbols/versions. The binary needs the symbols actually provided by the library with a compatible ABI.

### 16.4. Library Versions and Compatibility Policies

Some libraries maintain backward ABI compatibility; others break ABI across major versions or build configurations. Do not pin solely by generic package name; know the contract/version range.

### 16.5. libc and User-Space Platform

On Linux, a binary built against a specific user-space ABI/libc may not run on an environment using a different libc or an older version if required symbols are missing. For example, a binary built with glibc may not run as-is on an environment providing only musl. Build for the appropriate target or package according to a supported strategy.

## 17. Packaging and Deploying Dependencies

A good deployment package clearly documents which dependencies are bundled, which are provided by the OS, and which are provided by operational infrastructure.

### 17.1. Application Bundles

You can package the executable alongside:

- Application-private shared libraries.
- Approved plugins.
- Resource/data files.
- Configuration templates.
- Required runtime support.

Do not arbitrarily copy system libraries into the application directory if the platform requires system-managed versions or imposes ABI/security constraints.

### 17.2. OS Package Managers

Package managers can declare package dependencies and version ranges to install the right system libraries. This helps manage updates and dependency graphs, though it requires suitable repositories and version control.

### 17.3. Container Images

Images should pin base images and package versions according to an update strategy. Clean builds help catch missing dependencies that a developer machine accidentally provides.

### 17.4. Reproducible Deployment

Record:

- Binary hash/version.
- Target architecture and OS.
- Library/runtime versions.
- Image/package digest.
- Configuration schema/version.
- Runtime data package versions.
- External service contracts/versions if applicable.

This information helps reproduce bugs and identify dependency changes across deployments.

## 18. Diagnosing Runtime Dependency Errors

When a native program fails to run in an environment, classify the error by layer.

### 18.1. Cannot Execute Binary

Possible causes:

- Wrong architecture.
- Wrong executable format.
- Missing declared interpreter/dynamic loader.
- Permissions or mount policy disallowing execution.
- Binary requires an unavailable kernel feature.

### 18.2. Loader Reports Missing Shared Library

Check:

- Direct dependency list.
- Transitive dependencies.
- Library search paths.
- Whether the library has the right architecture.
- Whether the image/package includes the required library.

### 18.3. Loader Finds Library but Symbol Is Missing

Check symbol names/versions, ABI compatibility, library version, build options, and the dependency chain. Do not work around this by renaming library files to trick the loader.

### 18.4. Process Runs but a Feature Fails

Check lazy or dynamically loaded dependencies, data files, plugins, device permissions, environment/config, and external services.

### 18.5. Inspection Tools

Depending on the platform, you can use:

- Tools to list executable dependencies.
- Loader diagnostics or traces.
- Process/module inspection.
- Package manager dependency queries.
- System call tracing.
- Service manager/container runtime logs.
- Health checks and network diagnostics.

For example, on Linux you might encounter **readelf**, **objdump**, **ldd**, or **strace**; on Windows you can use PE/DLL and process module inspection tools; on macOS there are Mach-O and dynamic library inspection tools. Choose appropriate tools and note that some dependency-analysis tools may execute or load the artifact in certain modes.

## 19. Workflow for Building a Runtime Dependency Inventory

An inventory can be constructed in these steps:

1. Identify target OS, architecture, and deployment model.
2. Inspect binary format and dynamic dependencies.
3. Inspect transitive dependencies of each shared library.
4. List modules dynamically loaded by features/configuration.
5. Identify runtime support and system libraries.
6. Record required OS/kernel features and permissions.
7. List driver/device capabilities if applicable.
8. List config, certificates, locale/timezone data, and assets.
9. List external services, endpoints, authentication, and network requirements.
10. Classify mandatory, optional, and feature-specific dependencies.
11. Identify owner, version policy, source, and update method.
12. Test on a clean environment close to the production target.

### 19.1. Example Dependency Manifest

| Dependency | Category | When needed | Provided by |
|---|---|---|---|
| C runtime/shared library | Shared/system library | Startup | OS package |
| TLS library | Shared library | Startup or on connect | Application bundle/OS |
| CA certificate bundle | Runtime data | During TLS verification | OS package or managed volume |
| Timezone database | Runtime data | When formatting/converting timezones | OS package or app bundle |
| GPU driver | Driver/platform | When using GPU | Host platform |
| Database | External service | When accessing data | Infrastructure |
| Format-processing plugin | Dynamic module | When using corresponding feature | Application package |

This is an illustrative manifest; real applications must record exact names, versions, scopes, and policies.

## 20. Composite Example: Native Service Deployed to a Minimal Container

A service is built as a native executable. On a developer workstation, the program runs normally. When placed into a minimal container image, the process starts, yet HTTPS requests to a partner API fail; a report export feature also fails to work.

### 20.1. Initial Hypotheses

- The binary is missing a shared library in the image.
- The TLS library is present, yet the CA certificate bundle is missing.
- The report export plugin was not copied into the image.
- Missing timezone data causes report timestamps to be wrong.
- The container lacks permissions or a network route to the endpoint.

### 20.2. Layer-by-Layer Investigation

1. Confirm binary architecture and executable format match the image.
2. Check dynamic dependencies and transitive dependencies.
3. Check loader paths and library versions.
4. Check the CA bundle and trust store path.
5. Check the plugin directory and ABI compatibility.
6. Check the timezone data package.
7. Check DNS, network, credentials, and external API availability.

### 20.3. Hypothetical Findings

Both the binary and shared libraries are valid. The HTTPS API fails because the image lacks a CA bundle; the reporting feature fails because its plugin was omitted from the package. These are two distinct runtime dependencies even though the native executable started successfully.

### 20.4. Remediation

- Add an appropriate certificate bundle and keep it updated per policy.
- Package the plugin with the matching version/ABI.
- Add an HTTPS smoke test and reporting feature test to image validation.
- Maintain a dependency manifest so minimal images do not omit necessary data/modules.

This example shows that passing loader checks verifies only part of the dependencies; you must still test the code paths and services the application uses.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A native executable is a completely standalone program." | Native describes how it executes; the process may still need libraries, OS services, data, and external services. |
| "Once compiled to machine code, no runtime support is needed." | Native code can still use allocators, startup code, threading, exceptions, or standard libraries. |
| "Static linking eliminates all dependencies." | It only embeds certain library code into the binary; kernel, data, drivers, plugins, and services may still be needed. |
| "Dynamic linking and dynamic loading are the same." | Dynamic linking is usually handled by the loader at startup; dynamic loading loads modules on demand at run time. |
| "Having a library with the right name is enough." | Matching architecture, binary format, ABI, symbols, and version compatibility are also required. |
| "A successful build means deployment will run." | The build host may have dependencies that the target image/machine lacks. |
| "A container with an application contains the whole OS." | Standard containers use the host kernel; the image contains only the filesystem and packaged components. |
| "If the process starts, every feature is ready." | Plugins, data files, or external services may be used only when a feature runs. |
| "The certificate bundle is part of the binary." | It is usually runtime data provided separately, unless the application explicitly bundles it. |
| "Shared libraries are always loaded immediately on process start." | Modules/plugins can be dynamically loaded depending on code paths or configuration. |
| "Static libraries must be present on the production machine." | Code from static libraries is typically already linked into the executable; original archive files are usually needed only at build time. |
| "Dependencies are only libraries." | Dependencies also include kernel features, drivers, config, data, permissions, and network services. |
| "Upgrading a library version always fixes missing symbol errors." | A newer version might change the ABI or introduce different dependencies; compatibility must be verified. |
| "Any library can be copied from a dev machine to production." | It may violate ABI, licensing, security patches, architecture, or platform policies. |
| "A binary that runs on one Linux runs on every Linux." | Kernel, libc, loader, architecture, and library versions may differ. |

## 22. Remember and Apply

When evaluating how independently a native program can run, ask:

1. **Target:** Which OS, CPU architecture, and ABI is the binary built for?
2. **Linking:** Static, dynamic, or hybrid? Are any modules dynamically loaded?
3. **Loader:** Where does the dynamic linker look for libraries? Are transitive dependencies complete?
4. **Compatibility:** Do libraries have matching architecture, symbol versions, and ABI?
5. **Runtime support:** Are allocators, threading, exceptions, startup, or system runtime libraries needed?
6. **OS/kernel:** Are specific system calls, kernel features, permissions, or background services needed?
7. **Devices:** Are drivers, firmware, GPU runtimes, or device permissions required?
8. **Data:** Where are certificates, timezones, locales, config, schemas, models, and assets provided from?
9. **External services:** Are DNS, databases, APIs, brokers, and identity providers available?
10. **Packaging:** Which components are bundled, and which are provided by the OS/host/infrastructure?
11. **Lifecycle:** How are dependencies versioned, updated, security-patched, and rolled back?
12. **Verification:** Has it been tested on a clean image/machine matching the target across critical feature paths?

**Native** means the program executes via the target platform's binary/machine interface; it does not assert that the program is self-contained for all dependencies. **Static linking** can embed library code into the executable, but does not remove the need for kernel, drivers, data, and services. **Dynamic linking/loading** requires a loader, search paths, and compatible ABIs. For reliable deployment, inventory all libraries, OS services, runtime support, data, and services the program actually requires.

In **RUNTIME_FUNDAMENTALS**, runtime is the execution environment of programs and software in general, not tied to a single language. Understanding native program dependencies properly helps package completely, choose compatible platforms, update libraries safely, and diagnose deployment issues at the right layer—rather than assuming machine code equates to needing no support at run time.
