# Tracing Actual Dependencies to Explain Differences Across Environments

An application may work cleanly on a developer workstation yet fail when deployed to another machine, container, VM, or production server. Two environments can run the exact same source code and application version yet load different libraries, pick different plugins, or resolve dependency files from different locations.

To explain those discrepancies, trace the **actual dependencies** of the running process. The package list declared in source files or manifests is merely a starting point. It does not necessarily capture every module compiled into the binary, dynamic libraries loaded by the loader, lazily loaded plugins, system libraries, drivers, runtime components, or resources found via search paths.

Distinguish at least four layers:

- **Declared dependencies:** dependencies declared in manifests, build files, or configuration.
- **Resolved dependencies:** versions and artifacts selected by the package manager/build system to construct the environment or build.
- **Packaged dependencies:** components bundled with the application or deployment artifact.
- **Loaded/active dependencies:** modules, libraries, plugins, or components actually loaded and used by a process during a concrete run.

These layers can diverge. A resolved dependency might never load along the current execution path; a plugin absent from the main manifest may load dynamically via configuration; a system library may be supplied by the OS outside the application's package lock.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independently of Programming Languages**. Runtime here refers to the runtime of programs and software in general, not tied to a specific language. Tracing methods apply to native executables, managed runtimes, services, plugin hosts, desktop applications, containers, and server systems; specific tools depend on the OS, loader, package manager, and deployment setup.

## 1. Why trace actual dependencies?

When a program behaves differently between two environments, comparing source code or package manifests is often insufficient. The same dependency name may resolve to different versions; the same library name may point to different files; the loader may prioritize a private directory over a system library; a plugin may load only when a feature flag is enabled.

Examples:

- A developer workstation has a newer native library in a system path.
- The production container ships an older version in its base image.
- Host A has an optional plugin installed; Host B does not.
- A process launches from a different working directory and resolves the wrong config file or module.
- A transitive dependency gets bumped even though direct dependencies stayed constant.
- A binary was built for a different ABI or architecture.
- A library is picked up from a stale cache or leftover installation directory.

Actual tracing answers: which file did the process load, from which path, with which version/hash, requested by which component, at what time, and via which resolution mechanism?

## 2. Four states: declared, resolved, packaged, and loaded

Do not use the word "dependency" across all states without clarifying which one.

| State | Question | Common evidence |
| --- | --- | --- |
| Declared | Which dependencies does the project request? | Manifests, build files, package declarations |
| Resolved | Which artifacts/versions did the system select? | Lockfiles, dependency resolution reports, build graphs |
| Packaged | What is inside the deployment artifact? | Package inventories, image layers, archive contents, SBOMs |
| Loaded/active | What did the process actually load or activate? | Module maps, loader traces, process inspection, runtime diagnostics |

A library may be declared yet never resolved for a particular target due to conditional dependencies. A resolved dependency may be tree-shaken or statically linked into a binary. A packaged file may never be loaded. A dynamically loaded plugin may never appear in a static dependency tree.

~~~mermaid
flowchart TD
    D["Declared dependencies"]
    R["Resolved artifacts"]
    P["Packaged components"]
    L["Loaded / active components"]
    D --> R
    R --> P
    P --> L
    X["Dynamic loading / OS components"]
    X --> L
    N["Static linking / bundling"]
    R --> N
    N --> P
~~~

The diagram illustrates common evidence sources; actual flows vary by build system and loader.

## 3. Dependency graph: modeling dependency relationships

A dependency graph represents components and requirement edges between them.

- **Node:** application, package, library, plugin, runtime component, or system component.
- **Edge:** dependency, linking, loading, import, plugin registration, or service call relationships.
- **Root:** starting executable, service, or module.
- **Transitive dependency:** component required indirectly through another dependency.

Example:

~~~text
Application
  -> Image module
      -> Compression library
          -> System C runtime
  -> Database adapter
      -> Network library
          -> TLS library
  -> Optional plugin
      -> Vendor SDK
~~~

When failures arise, trace paths from the root to the affected dependency. A direct package may simply be pulling in a conflicting transitive dependency.

Dependency graphs must also label edge types. "Build-time dependency," "runtime load dependency," and "network service dependency" mean different things; lumping all of them into an untyped graph causes confusion.

## 4. Direct, transitive, optional, and runtime dependencies

Dependencies can be categorized by role:

- **Direct dependency:** explicitly declared or invoked by the application.
- **Transitive dependency:** required by another dependency.
- **Optional dependency:** needed only for specific features, platforms, or configurations.
- **Development dependency:** used for building, testing, linting, or developer tooling; not necessarily present at runtime.
- **Build dependency:** compiler, linker, generator, or toolchain producing artifacts.
- **Runtime dependency:** required for the program to execute.
- **Peer/shared dependency:** host and plugin both expect one shared copy or contract.
- **System dependency:** provided by the OS or underlying environment.

A package can belong to multiple categories depending on context. For instance, a compiler is a build dependency of a product, yet a runtime dependency of a long-running build service.

Never assume a package listed in dev dependencies cannot appear in production if the build process packages or invokes part of that tool at runtime.

## 5. Package managers and dependency resolution

Package managers read constraints, repository metadata, platform markers, and policies, then pick matching artifact versions.

Results depend on:

- Version ranges and constraints.
- Package manager/resolver version.
- Configured repositories or registries.
- Platform, architecture, and target ABI.
- Feature flags, extras, or optional dependencies.
- Resolution timestamp and available metadata.
- Source priority rules, mirrors, and caches.
- Lockfiles and frozen/locked modes.

The same manifest does not guarantee every install picks identical artifacts. Without a lockfile—or when lockfiles are ignored—resolvers may select newer versions matching the constraints.

## 6. Manifests and lockfiles serve different roles

A **manifest** expresses project intent or constraints. A **lockfile** records one concrete resolution outcome, typically including versions, sources, and checksums depending on the ecosystem.

| Aspect | Manifest | Lockfile |
| --- | --- | --- |
| Purpose | Declare desired dependencies | Lock resolution outcome |
| Versions | May be ranges | Usually exact versions |
| Transitive dependencies | Often omitted directly | Usually records the full resolved tree |
| Artifact sources | May specify repositories | May record exact source and checksum |
| Platform variations | May use conditions/markers | May contain branches per target |
| Reproducibility | Not sufficient on its own | Helps reproduce resolution under compatible conditions |

Lockfiles do not guarantee identical runtime environments overall. They may not lock system libraries, drivers, OS patches, environment variables, externally installed plugins, secrets/configs, kernels, or remote services.

Verify that the lockfile is committed, used by CI, and matches the target platform.

## 7. Build graphs and runtime graphs are not identical

Build systems may resolve many tools and libraries needed solely for compilation. Conversely, the runtime may load plugins or system components unknown to the build graph.

Key differences:

- Static libraries may be linked into the executable and disappear as separate runtime modules.
- Shared libraries may be loaded by the dynamic loader at process start.
- Plugins may be lazily loaded when a user activates a feature.
- Modules may be loaded via reflection, script engines, or runtime imports.
- An executable may spawn child processes with independent dependency graphs.
- Dependencies called over the network are runtime service dependencies, not libraries loaded in the address space.

When investigating, ask whether you need to trace build inputs, packaged artifacts, loaded modules of one process, or the full service dependency chain.

## 8. Static linking, dynamic linking, and bundling

**Static linking** embeds dependency code or object code inside the binary. The runtime does not necessarily need a corresponding standalone library file, though the binary may still rely on system ABIs or another runtime.

**Dynamic linking** retains references to shared libraries located and loaded by the loader at startup or runtime.

**Bundling** packages dependencies inside archives, application directories, images, or artifacts following platform rules. Bundling is not synonymous with static linking; files may still be loaded individually from the bundle.

~~~mermaid
flowchart TD
    A["Application source"]
    A --> S["Static library"]
    A --> D["Dynamic library"]
    A --> B["Bundled package"]
    S --> X["Part of code resides inside executable"]
    D --> L["Loader searches for shared library"]
    B --> P["Runtime/package loader reads from bundle"]
~~~

A single binary can combine all three. To verify code provenance, inspect build metadata alongside both the artifact and the running process.

## 9. Dynamic loaders and library search order

When an executable requires a shared library, the dynamic loader must locate the matching file. Search mechanics may consider:

- Absolute or relative paths embedded in the binary.
- RPATH/RUNPATH or equivalent mechanisms.
- Application directory.
- Loader-controlling environment variables.
- System library directories.
- Loader caches or registries.
- Architecture and ABI of candidate files.

Exact ordering varies by OS and loader. Never apply one platform's rules blindly to another.

Identical library filenames do not guarantee identical contents. Two files with the same name can differ in version, build flags, vendor patches, architecture, or checksum. Record canonical paths and hashes when comparing.

## 10. Search paths, working directory, and environment variables

Module loaders, runtimes, and applications may use separate search paths to find dependencies or resources.

Influencing sources:

- Process working directory.
- Executable directory.
- Module/package directories.
- Loader or runtime environment variables.
- Configuration files specifying plugin/module paths.
- User profiles or home directories.
- System-wide installation paths.
- Registries or service configurations on certain OSes.
- Mount points and container filesystems.

Two processes running the exact same binary with different working directories or environments can pick different configuration files or plugins.

Avoid relying on the current working directory as a stable anchor when service managers, schedulers, or containers launch processes from varied directories. For critical resources, use explicit paths and log resolution outcomes.

## 11. Displayed versions are insufficient to identify artifacts

A library may report identical version strings while carrying differing binaries due to:

- Vendor or downstream patches.
- Differing build flags.
- Debug/release builds or differing features.
- Differing ABI compatibility levels.
- Differing architectures.
- Differing compilers/runtimes.
- Backported security fixes.
- Builds from different source revisions keeping the same version label.

For exact comparison, collect multi-layer identity:

1. Package name and version.
2. Source repository/registry and revision.
3. Artifact URL or package source.
4. Checksum/hash.
5. Build ID or debug identifier if present.
6. Architecture, ABI, and build configuration.
7. Signer/provenance if required by release policy.

Version strings aid communication, while hashes/build identities pinpoint concrete files.

## 12. Native libraries, system runtimes, and ABI compatibility

A native dependency may further rely on:

- OS and API level.
- CPU architecture and instruction set.
- ABI/calling conventions.
- C runtime or language runtime.
- libc/CRT version.
- System frameworks or drivers.
- Symbol versions and exported symbols.
- Kernel features or device interfaces.

A package manager can install the exact requested package version yet the binary still fails if the target ABI is incompatible. Conversely, two package versions can remain ABI-compatible.

Distinguish **package compatibility**, **source/API compatibility**, and **binary/ABI compatibility**. They are distinct contracts.

## 13. Plugins and lazily loaded modules

Plugins frequently avoid loading at startup. The host may scan directories, read configs, accept user actions, or invoke module-loading APIs when a feature activates.

This causes the dependency graph to shift by:

- Feature flags.
- User profiles.
- Plugin discovery paths.
- Permissions or policies.
- Runtime events.
- Plugin versions installed after application release.
- Platform or device conditions.

Taking one module-list snapshot right after startup misses later-loaded plugins. Observe over time or exercise the exact failing execution path.

Plugins can also bring private dependencies or share dependencies with the host. If both load two same-named libraries with differing ABIs/state, hard-to-diagnose errors arise.

## 14. Duplicate dependencies and version conflicts

A process may inadvertently load multiple copies of the same library:

- Two plugins bundle separate dependency copies.
- One library loads from a system path and another from the application directory.
- The runtime assigns distinct module identities despite matching package names.
- One part of code uses a shared singleton while another uses a private copy.
- Transitive dependencies pull in incompatible versions.

Not every duplicate is a bug. Module isolation can be intentional. Risk emerges when two copies exchange objects, memory, global state, or mismatched ABI contracts.

Verify module identities by path/hash/version and determine whether dependencies are isolated or shared. Pay close attention to allocators, type identities, global registries, TLS state, and object ownership across two copies of a library.

## 15. Conditional dependencies and platform differences

Manifests may specify dependencies per OS, architecture, feature, or runtime version. Resolvers can pick different trees for Linux, Windows, macOS, ARM64, or x86-64.

Common causes:

- Platform markers or conditional dependencies.
- Optional features/extras.
- Per-ABI native packages.
- OS-specific drivers or system packages.
- Fallback implementations when native extensions are absent.
- Runtime feature detection.
- Environment variables toggling backends.

When comparing two environments, do not diff only flat package lists. Determine which target markers and feature sets were actually active in each environment.

## 16. Environment drift: differences accumulating over time

**Environment drift** is divergence between a live environment and the originally defined or tested environment.

Drift can stem from:

- Out-of-band OS image or system package updates.
- Manually installed packages post-deployment.
- Unused or bypassed lockfiles.
- Caches holding stale artifacts.
- Modified PATH/search paths.
- Added or removed plugins.
- Upgraded runtimes or drivers.
- Altered configs/feature flags.
- Secrets or credentials causing different backend selection.
- Mutable container image tags pointing to newer images under the same tag name.

An environment can drift even when the source repository never changes. Maintain inventories and provenance of deployed artifacts, not merely commit hashes.

## 17. Containers do not automatically guarantee identical dependencies

Container images package user-space filesystems and dependencies, yet processes still interact with the host kernel, devices, mounts, networks, and container runtimes.

Elements that can differ:

- Host kernel and kernel features.
- CPU architecture and instruction support.
- Device drivers or GPU runtimes.
- Bind mounts overriding directories inside the image.
- Secret/config mounts.
- Environment variables and startup commands.
- Rebuilt container base images.
- Runtime security profiles and capabilities.
- DNS, proxies, and network policies.

Two containers sharing an identical image digest can still behave differently if mounts, environment variables, host kernels, or external services differ. Image tags are not proof of immutable contents; record deployed image digests and runtime configuration.

## 18. Child processes have separate dependency graphs

An application can spawn other executables to perform work. Child processes have their own address spaces, loader contexts, and environments.

They may resolve:

- Different executables via PATH.
- Different runtimes via shebangs or launchers.
- Different working directories.
- Inherited or overridden environment variables.
- Separate plugin/config paths.
- System libraries resolved by that executable's loader.

Thus, the parent process's module inventory does not describe child dependencies. When tracing errors, record the process tree, executable paths, command lines, relevant environment variables, and module maps of the exact failing process.

Avoid capturing or logging entire environments when secrets may be present; record only filtered relevant variables.

## 19. Network dependencies differ from loaded libraries

Applications often depend on databases, APIs, message brokers, identity providers, or service discovery. These are **service dependencies**, not shared libraries mapped into the process.

Distinguish:

- Local module dependencies: imported/linked/loaded in-process.
- OS/system dependencies: provided by the operating system.
- External service dependencies: invoked over network/IPC.
- Data/config dependencies: files, schemas, certificates, secrets, or policies required to run.
- Device dependencies: drivers, firmware, or devices accessed by the runtime.

A failing service call does not mean the loader is missing a library. Likewise, successful library loading does not prove remote services are compatible or available.

Production dependency graphs should include both module edges and service edges using distinct edge types.

## 20. Tracing dependencies inside a running process

To know what a process actually loaded, inspect the process itself rather than only reading manifests.

Evidence sources include:

- Loaded modules/shared libraries lists.
- Actual file paths mapped into the process.
- Loader diagnostics/logs.
- Runtime module registries.
- Plugin manager inventories.
- Open file/handle inspections.
- Stack traces or symbol information.
- Event traces recording module loads/unloads over time.

On Linux, some inspection commands:

~~~bash
# Shared objects currently mapped into the process
cat /proc/1234/maps

# Files and sockets currently open by the process
lsof -p 1234

# Dependencies declared in the ELF dynamic section
readelf -d ./app
~~~

`readelf -d` shows ELF metadata dependencies, without proving every module loaded along a given execution path. `/proc/<pid>/maps` reflects mappings at read time; modules may load or unload afterward.

For untrusted binaries, avoid running tools that could execute the target to analyze dependencies. Prefer static metadata inspection tools and sandboxed environments.

## 21. Inspection tools on Windows and macOS

On Windows, you can combine:

~~~text
# List process modules via PowerShell (may require appropriate permissions)
Get-Process -Id 1234 -Module

# Inspect dependencies declared in a binary via Developer Command Prompt
dumpbin /DEPENDENTS app.exe
~~~

Process Explorer or equivalent tools show loaded DLLs, paths, and owning processes. `dumpbin /DEPENDENTS` lists static dependencies declared in the binary; it does not enumerate every DLL dynamically loaded after startup.

On macOS:

~~~bash
# Dependencies declared in a Mach-O binary
otool -L ./app

# Inspect process memory mappings (subject to permissions and OS version)
vmmap 1234
~~~

Available tools and permissions vary across OS versions. Always state clearly whether a tool reports declared dependencies, resolved dependencies, or currently mapped modules.

## 22. Tracing dynamic loading and module resolution

If you suspect the loader picked the wrong file, trace resolution decisions at process startup or module load time.

Techniques:

- Enable loader diagnostic mode in test environments.
- Log module name, requested version, resolved path, and load outcome from the plugin manager.
- Trace file-open events when the process opens libraries.
- Record module load/unload events via OS tracing facilities.
- Inspect RPATH/RUNPATH, loader configuration, and environment search paths.
- Compare resolved canonical paths and hashes across environments.

For example, on some Linux systems, the loader supports the **LD_DEBUG** diagnostic variable for trusted binaries. Exact flags and output depend on the loader; avoid enabling it broadly in production if logs grow huge or expose path details.

The key is capturing **actual resolution decisions**, rather than guessing from directory order in documentation.

## 23. Controlled comparison of two environments

When environment A works and B fails, collect inventories under the same schema:

| Category | Fields to compare |
| --- | --- |
| Application | Build ID, version, artifact hash |
| OS | Distribution/edition, version, kernel/build |
| Architecture | CPU architecture, ABI, instruction features |
| Runtime | Runtime name/version, configuration |
| Packages | Resolved name/version/source/hash |
| Native modules | Loaded path, file version, hash, ABI |
| Plugins | Plugin ID/version/path/load status |
| Loader | Search paths, caches, resolution trace |
| Configuration | Feature flags, working directory, relevant env |
| Container/VM | Image digest, mounts, host/guest runtime |
| Services | Endpoints, protocol versions, TLS/certificate metadata |
| Security | User identity, permissions, sandbox/capabilities |

Compare at matching lifecycle points and matching execution scenarios. Capturing A at startup and B after running a feature can show differences solely because execution paths differed.

## 24. From symptoms to dependency hypotheses

| Symptom | Hypothesis to test | Evidence to collect |
| --- | --- | --- |
| Missing module/library | File absent or loader cannot find it | Load errors, search paths, package/image inventory |
| Symbol not found | Incompatible ABI/version or binary | Exported/imported symbols, library build ID |
| Crash after loading plugin | ABI mismatch, duplicate runtime, or ownership bug | Module path/hash, plugin version, stack trace |
| Fails only on one OS | Platform-specific dependency or system API | OS/arch, native dependency graph, feature markers |
| Fails only in container | Mount, base image, kernel, env, or runtime config | Image digest, mounts, env diff, host kernel |
| Works on dev, fails in production | Environment drift or differing artifact | Build hash, lockfile, loaded module inventory |
| Displayed module version matches yet behavior differs | Vendor patches/build flags or different file | Hash, build ID, provenance |
| Feature fails only once enabled | Lazy/dynamic plugin load | Time-series trace, plugin registry |
| Child process fails | Separate PATH, runtime, or environment | Process tree, executable path, child module map |
| TLS/network error after upgrade | System crypto/TLS library or remote policy | Loaded crypto modules, protocol/cert trace |

This table generates hypotheses, not confirmed root causes. Verify with artifact and runtime evidence before altering versions or configuration.

## 25. Practical tracing workflow

1. **Select the right process and scenario:** identify executable, PID, timestamp, and failing operation.
2. **Capture artifact identity:** application version, build ID, hash, and release provenance.
3. **Read declared dependencies:** manifests, build files, and feature/platform conditions.
4. **Read resolved dependencies:** lockfiles, package resolution reports, and build graphs.
5. **Inspect packaged contents:** archives, application directories, or container image digests.
6. **Observe loaded modules:** module maps, runtime registries, and loader traces.
7. **Record actual paths:** canonical paths, symlink targets, hashes, and file versions.
8. **Inspect the environment:** OS, architecture, ABI, runtime, search paths, working directory, config, and mounts.
9. **Expand to transitive dependencies:** follow the graph to the failing library or service.
10. **Check out-of-process dependencies:** child processes, drivers, system services, and network endpoints.
11. **Compare A/B under the same scenario:** keep inputs, feature flags, and lifecycle phase aligned.
12. **Apply one controlled change:** pin version, fix path, or bundle dependency, then verify.
13. **Save provenance:** artifact hashes, lockfiles, image digests, and inventories for future reproduction.

## 26. Provenance and Software Bill of Materials

**Provenance** describes an artifact's origin and build process: source revision, builder, toolchain, dependency inputs, build parameters, and signatures/attestations per workflow.

A **Software Bill of Materials (SBOM)** is an inventory of software components inside a product or artifact, typically including package identity, version, supplier, dependency relationships, and other identifiers.

An SBOM clarifies which components were packaged with the product, yet does not necessarily list every system library loaded from the host, plugins installed afterward, or remote service dependencies. Know whether an SBOM was generated at source, build, package, or runtime stage.

A strong workflow links:

- Source revision.
- Build provenance.
- Lockfiles and dependency resolution.
- Artifact hashes/signatures.
- Image digests.
- Artifact SBOMs.
- Runtime loaded-module inventories during investigations.

## 27. Making environments reproducible

To minimize differences across environments:

- Commit and enforce lockfiles properly.
- Pin toolchain and package manager versions when needed.
- Use immutable artifacts or image digests.
- Specify target OS, architecture, and ABI explicitly.
- Control system packages and base images.
- Avoid out-of-band manual dependency installs.
- Declare plugins and feature sets.
- Use explicit paths/configs and minimize reliance on current working directory.
- Verify artifacts post-build and post-packaging.
- Retain inventories and provenance per release.
- Test in production-like environments.
- Roll out with rollback capability if new dependencies break.

Not every dependency can be bundled. Kernels, drivers, firmware, external services, and certain system components must be managed as prerequisites of the deployment environment.

## 28. Misconceptions to avoid

**“The manifest is a complete list of what the process uses.”** No. Manifests show declared dependencies; plugins, system libraries, and dynamic loads may sit outside them.

**“A lockfile guarantees two machines share identical runtimes.”** No. It primarily locks resolution within the package manager's scope; OS, kernel, drivers, configs, and system libraries can still differ.

**“An installed package is guaranteed to be loaded.”** No. A dependency may go unused on an execution path or be superseded by another implementation.

**“The startup module list is complete.”** No. Plugins and modules can be loaded lazily or unloaded by features.

**“Same library name means same binary.”** No. Paths, hashes, vendor patches, build flags, and ABIs may differ.

**“Same version string means same behavior.”** No. Artifacts can differ while keeping identical version labels.

**“Same container image guarantees everything matches.”** No. Host kernel, mounts, environment, devices, and remote services can still differ.

**“Transitive dependencies do not matter since the app never calls them directly.”** No. They can still cause symbol conflicts, ABI mismatches, or security vulnerabilities.

**“A network dependency is a shared library.”** No. Remote services are a separate dependency class traced via endpoints and protocols.

**“Bumping the version fixes missing-module errors.”** No. Determine first whether the loader searched the wrong path, an artifact is missing, an ABI mismatched, or resolution conflicted.

**“One snapshot proves a module is always loaded.”** No. Snapshots capture only the moment of inspection; trace across scenarios when dynamic loading occurs.

## 29. Key takeaways

Differences across environments usually stem from dependency resolution, concrete artifacts, loader search paths, system libraries, runtime/ABI differences, plugins, configuration, or external services. To pinpoint root causes, trace from declared dependencies through resolved, packaged, and actually loaded dependencies in the process.

Remember:

1. **Distinguish four layers:** declared, resolved, packaged, and loaded/active.
2. **Trace the full graph:** direct, transitive, optional, build-time, runtime, and system dependencies.
3. **Read the right evidence:** manifests/lockfiles do not replace module maps and loader traces.
4. **Identify concrete artifacts:** path, version, build ID, hash, and provenance.
5. **Inspect the environment:** OS, architecture, ABI, runtime, search paths, working directory, config, mounts, and feature flags.
6. **Observe over time:** plugins and modules can load dynamically after startup.
7. **Compare matching scenarios:** same process role, inputs, features, and lifecycle stage.
8. **Make outcomes reproducible:** lock dependencies appropriately, use immutable artifacts, and retain inventories/provenance.

Tracing actual dependencies turns "how does this machine differ from that one?" into verifiable evidence: which component was requested, which version was selected, which file was loaded, from where, and under what conditions. This explains runtime differences across environments independently of any single programming language.
