# Bundled Runtimes vs. Separately Installed Runtimes

When distributing software, the publisher must decide whether the required runtime ships with the application or is provided by the deployment environment. Two common models are a **bundled/self-contained runtime** and a **shared/system-installed runtime**.

With the bundled model, the deployment artifact contains its own runtime needed by the application, typically located inside the application's installation directory or image. With the separately installed model, the application relies on a runtime provided by the operating system, platform, administrator, or a standalone installer. The application must locate a suitable runtime and check compatibility before launching.

Neither model is universally better. Bundling provides version control and reduces dependence on target machine configuration, but makes the artifact larger and shifts runtime update responsibility onto the application publisher. A shared runtime saves disk space and lets administrators patch one runtime installation for multiple applications, but creates dependence on the state and policies of the deployment machine.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independently of Programming Languages**. Runtime here refers to the runtime of programs and software in general, not belonging to a specific language. The concept includes the execution components, foundational libraries, loaders, supporting services, and configuration that a program requires; it is not limited to the runtime of a single programming language.

## 1. What Does a Distributed Runtime Consist Of?

A runtime is the set of components that enables a program to be loaded, executed, and interact with its environment. Depending on the system, a runtime may include:

- An executable or host process that supports execution.
- Shared libraries or foundational modules.
- A garbage collector, scheduler, or memory manager if used by the platform.
- JIT/AOT support and a code loader.
- Runtime services such as threading, exceptions, I/O, networking, or diagnostics.
- Native system libraries required by the runtime.
- Accompanied configuration, certificates, or metadata.
- Launch tools, a launcher, and a bootstrapper.

Not every dependency should or can be packaged. The kernel, drivers, firmware, system call interface, and certain OS frameworks are typically provided by the environment. Therefore, a "bundled runtime" does not mean the application brings along the entire operating system.

## 2. Two Primary Deployment Models

A **bundled runtime** places a private copy of the runtime inside the application artifact or directory. The application's launcher is configured to use that copy.

A **shared/system-installed runtime** requires the runtime to be installed in a shared location on the machine or managed by the platform. The application discovers and selects a copy that satisfies its contract.

~~~mermaid
flowchart TD
    A["Application launch"]
    A --> B{"Runtime packaging model"}
    B --> C["Bundled / app-local runtime"]
    B --> D["Shared / system-installed runtime"]
    C --> E["Resolve runtime inside app package"]
    D --> F["Discover installed runtime"]
    E --> G["Check compatibility"]
    F --> G
    G --> H["Start application"]
~~~

In both models, the application still needs to verify the OS, architecture, ABI, version, and external dependencies. The main difference is who supplies the runtime and where it is located.

## 3. Bundled Runtime

A bundled package typically contains the application alongside its own runtime in a single directory or image. Conceptual structure example:

~~~text
Product/
  launcher
  app/
    application files
    configuration/
  runtime/
    runtime host
    libraries/
    modules/
  dependencies/
    native libraries/
~~~

The launcher locates the runtime inside the package and launches using a specific path. The runtime may be packaged with an installer, archive, application bundle, or container image.

Advantages:

- The publisher controls the tested runtime version.
- Does not depend on whether the target machine already has the right runtime installed.
- Can use application-specific configuration and modules.
- Easier to reproduce the environment if related dependencies are also pinned.
- Multiple applications with different runtimes can be deployed on the same machine.

Trade-offs:

- Larger artifacts and potentially duplicated runtime copies.
- The publisher must track and release runtime patches.
- Multiple applications may use different runtime copies, increasing operational cost.
- Runtime updates, rollbacks, and cleanup must be managed alongside the application.

## 4. Separately Installed Runtime (Shared/System-Installed Runtime)

In this model, the runtime is installed independently of the application. It may be provided by an OS package manager, a platform installer, a separate runtime installer, or an operations team.

Conceptual structure example:

~~~text
Machine/
  shared-runtimes/
    runtime-version-A/
    runtime-version-B/
  applications/
    product-one/
    product-two/
~~~

The application launches through the installed runtime or locates it via a registry, well-known path, service manager, loader configuration, or platform discovery API.

Advantages:

- Multiple applications can share the same runtime.
- Reduces the size of each application package.
- Administrators can patch the runtime centrally.
- The runtime can be managed under machine or organizational policies.
- Can leverage a runtime that is already installed and verified.

Trade-offs:

- The application depends on a compatible runtime being present on the machine.
- A shared upgrade can affect multiple applications.
- A machine may hold multiple runtime versions and discovery may pick the wrong one.
- Must define who installs, who updates, and who is responsible for supporting the runtime.
- The same application may behave differently across machines due to differing runtime inventories.

## 5. Hybrid Models and App-Local Runtimes

Not every deployment is purely bundled or purely shared.

Common hybrid models:

- The application packages the runtime host while using OS system libraries.
- The application carries a private runtime, while using OS-provided drivers or frameworks.
- The application uses a shared runtime by default, while allowing an app-local runtime when needed.
- A container image contains a private user-space runtime while sharing the host kernel.
- An installer installs the runtime into a private versioned directory without registering it system-wide.
- The application carries certain foundational modules while using a shared runtime service.

Clearly document which components are packaged and which are environmental prerequisites. The term "self-contained" usually means self-contained within a declared scope, not independent of the OS, kernel, CPU, or device drivers.

## 6. Who Is Responsible for Providing and Updating the Runtime?

Operational responsibilities differ between the two models.

| Task | Bundled runtime | Shared runtime |
| --- | --- | --- |
| Version selection | Application publisher | Publisher and/or administrator |
| Installation | Application installer/deployment | Separate installer or package manager |
| Security patching | Usually updated by the application publisher via new packages | Can be handled by the OS/platform administrator |
| Compatibility testing | Publisher tests the included runtime | Application must remain compatible with supported runtimes |
| Rollback | Roll back the application package/image | May require retaining and re-selecting the old runtime version |
| Inventory | Tracked by application artifact/release | Tracked via machine-wide runtime inventory |
| Multiple applications | Each application can carry its own copy | Multiple applications can share one installation |

Even when the runtime is separately installed, the application must still declare minimum/maximum versions and compatibility conditions. Even when the runtime is bundled, the publisher must still monitor runtime security patches and release updated artifacts.

## 7. Runtime Discovery and Version Selection

At launch, the application or launcher must determine which runtime will be used.

For a bundled runtime, discovery usually prioritizes a known path inside the package. For a shared runtime, discovery may rely on:

- A runtime registry or installer metadata.
- Well-known installation directories.
- OS discovery services/APIs.
- Documented environment variables.
- Launcher configuration.
- Version inventory and compatibility metadata.
- Architecture/ABI of the process and runtime.

The search order must be deterministic and observable. Do not select a runtime merely because it appears first in `PATH` or a broad search path if doing so could load an unintended version.

The launcher should log the runtime path, version, architecture, and selection rationale at an appropriate diagnostics level.

## 8. Version Requirements and Compatibility Contracts

An application must describe the runtime it requires. The contract may include:

- Runtime family or implementation.
- Minimum version.
- Maximum version if constrained.
- Minimum patch/security level.
- Supported OS and architecture.
- ABI/API level.
- Required features or capabilities.
- Required runtime configuration.
- Tested versions.

An overly broad range may allow a newer runtime with behavioral changes. An overly narrow range may cause the application to reject compatible patches. Policies should distinguish vendor compatibility guarantees from versions actually verified by the application.

Do not compare version strings purely lexicographically. Use the version scheme and compatibility metadata appropriate to that runtime.

## 9. Pinning, Roll-Forward, and Roll-Back

Three common policies:

- **Pinning:** select a specific runtime version or a defined set of versions.
- **Roll-forward:** allow using a newer runtime within a compatible range.
- **Roll-back:** revert to a previous runtime or artifact when a new version causes a regression.

Pinning improves reproducibility but can cause an application to miss security patches without an upgrade process. Roll-forward delivers patches or new features faster but requires compatibility testing. Roll-back requires retaining old artifacts/runtimes and ensuring that data, configuration, or state formats remain compatible when reverting.

A sound policy may pin major/minor versions, allow patch updates within the supported range, and require testing before rolling forward across major changes. This is only an example; semantics must follow the runtime and vendor commitments.

## 10. Side-by-Side Runtimes and Version Conflicts

Side-by-side installation allows multiple runtime versions to coexist on one machine. Each application selects a suitable version rather than forcing the entire machine onto one copy.

Benefits:

- Older applications continue using a tested runtime.
- Newer applications can use a newer runtime.
- Upgrades can be tested per application.
- Reduces conflicts when applications have different release schedules.

Risks:

- Disk usage and patching overhead increase.
- Old runtimes may linger for a long time and become security risks.
- Discovery may select the wrong version.
- Shared native libraries may still conflict even with different runtime hosts.
- Operations become harder without inventory and lifecycle policies.

You must know which runtime each application uses, not merely which versions are installed on the machine.

## 11. Shared Runtimes and Cascading Impact

A shared runtime provides the benefit of centralized updates, but also creates a larger blast radius.

If a runtime is upgraded and changes behavior, multiple applications using it can be affected. If a runtime copy breaks or is accidentally removed, multiple applications may fail to start.

Risk mitigation measures:

- Use side-by-side versions when supported by the platform.
- Do not replace an active runtime without a compatibility policy.
- Inventory consumers before removing old copies.
- Test representative applications before fleet-wide rollout.
- Use staged rollouts and rollbacks.
- Monitor startup failures, crashes, and runtime diagnostics after updates.

Do not treat a shared runtime as a component that can be changed without coordinating with consuming applications.

## 12. Security Patching and Servicing

A runtime may contain parsers, loaders, network stacks, cryptographic support, memory managers, or components with security vulnerabilities. Patching the runtime is part of security maintenance.

For a bundled runtime, the application publisher needs to:

- Track advisories and patches from the runtime vendor.
- Identify which application releases carry a vulnerable runtime.
- Produce and test new packages.
- Distribute updates across all supported channels.
- Enforce deadlines and policies for end-of-support runtimes.

For a shared runtime, administrators can patch one shared copy, but must know which applications depend on it and their compatibility range. Do not delay patches indefinitely because one application remains untested; require a policy exception with an owner and expiration date.

## 13. Size, Memory Footprint, and Startup Cost

A bundled runtime usually increases artifact size and installation footprint. A shared runtime can reduce total disk usage if multiple applications share one installation.

However, disk space is not the only cost:

- A private runtime can increase per-process memory footprint.
- A runtime shared on disk does not necessarily share heaps or process memory.
- Runtime initialization can affect cold-start time.
- Caching and module loading can incur different costs.
- Multiple coexisting versions increase disk usage and patching workload.
- A bundled runtime may permit trimming the module set and removing unused components.

Do not assume a shared runtime means multiple processes share memory. That depends on process architecture, OS page sharing, file mapping, and the runtime implementation.

## 14. Compatibility with OS, Architecture, and ABI

A runtime package must match the target machine:

- OS family and version.
- CPU architecture, bitness, and instruction set.
- ABI and calling conventions.
- Native system libraries.
- Kernel features or system APIs.
- Filesystem and loader behavior.
- Security policies and permissions.
- Device/driver support if required by the runtime.

A runtime version may support the same API yet be binary-incompatible with another architecture or ABI. The package manager must select the correct artifact for the target. Even if an application bundles the runtime, startup can still fail if external native dependencies are incompatible.

Verify the entire compatibility chain: application → runtime → native library → OS/kernel → hardware.

## 15. Runtime and Native System Dependencies

Bundling a runtime does not automatically bundle every shared library the runtime requires. Some native dependencies may be provided by the OS or require separate installation.

Identify:

- Which shared libraries are bundled.
- Which libraries are resolved from system paths.
- Minimum ABI/version of system libraries.
- Whether fallbacks or compatibility layers exist.
- Whether private copies of system libraries are permitted.
- How symbol conflicts and duplicate libraries are handled.
- Who is responsible for patching native dependencies.

Uncontrolled mixing of private system libraries with shared system libraries can cause symbol/version conflicts. Do not arbitrarily copy core OS libraries into the application directory if the platform does not support that pattern.

## 16. Installers, Archives, and Package Layout

A runtime can be distributed via:

- An installer with prerequisite checks.
- A self-extracting archive.
- An application bundle.
- An OS package.
- A container image.
- A VM image/template.
- A managed deployment package.

The installer must determine whether the runtime is already present, whether the version is valid, whether side-by-side installation is needed, and whether system-wide installation privileges exist.

For bundled packages, the layout must be stable and the launcher must resolve the runtime relative to the package location. For shared runtimes, the installer must detect prerequisites and give clear messages if missing or incompatible.

Do not let an installer silently download another runtime from an unverified source.

## 17. Container Images and User-Space Runtimes

Container images typically contain the application and required user-space runtime. This aligns closely with the bundled model within the scope of the image filesystem.

However, containers still share the host kernel and depend on:

- Host OS/kernel compatibility.
- CPU architecture.
- Container runtime.
- Device mappings and drivers.
- Mounts, secrets, and environment.
- Networking and external services.

An image can contain its own runtime, yet cannot bring its own kernel in the conventional container sense. If a separate guest kernel is needed, a VM or another isolation technology may be more suitable.

Pin images by digest, record base image and runtime versions, and update/rebuild images when the runtime or user-space OS receives patches.

## 18. Runtimes Installed by the OS Package Manager

When a runtime is managed by the OS package manager, an organization can apply unified policies to install, patch, inventory, and remove it.

Advantages:

- Leverages OS repositories and package signing workflows.
- Can automatically receive security updates.
- Centralized dependency and file ownership management.
- Easy machine-level inventory inspection.

Watch out for:

- Repository versions may differ across distributions/releases.
- The package manager may update according to system policy.
- An application may require a newer or older version.
- Packages may be removed when the dependency graph changes.
- A system-wide runtime may be shared by multiple applications.

Applications should declare prerequisites and compatibility ranges, while administrators manage packages under organizational policy.

## 19. App-Private Runtimes and Access Permissions

Placing a runtime inside the application directory avoids altering the machine-wide runtime and allows per-app versions. However, the runtime directory must be protected from unauthorized modification.

Consider:

- Owner and permissions of the installation directory.
- Who has permission to replace runtime binaries/modules.
- Whether updates verify signatures/hashes.
- Whether the runtime path can be overridden via environment variables.
- Whether symlinks or search paths can redirect to other files.
- Whether regular users can install plugins into the runtime directory.
- Whether runtime updates are atomic.

If the runtime directory is writable by untrusted users while the application runs with elevated privileges, an attacker can replace loaded modules and execute code with the process's privileges.

## 20. Safe Runtime Updates

Updating a runtime can change binaries, modules, configuration, or data formats. Do not overwrite files one by one while a process is actively using them if doing so creates a half-old, half-new state.

A safe workflow may be:

1. Download the artifact from a verified source.
2. Check signature, checksum, and metadata.
3. Extract into a new versioned directory.
4. Check compatibility and package structure.
5. Run validation/smoke tests.
6. Switch the launcher or active-version pointer atomically.
7. Start a new instance and check health.
8. Retain the old version for the allowed rollback window.
9. Clean up the old version once no consumers remain.

~~~mermaid
flowchart TD
    A["Download runtime package"]
    A --> V["Verify signature / hash"]
    V --> I["Install side-by-side"]
    I --> T["Compatibility and smoke test"]
    T --> S["Switch active runtime"]
    S --> H["Health check"]
    H -->|"Pass"| R["Retain previous for rollback"]
    H -->|"Fail"| B["Switch back to previous"]
~~~

For a shared runtime, updates may require coordination with all consuming applications. For a bundled runtime, updates typically accompany application releases or use a dedicated patching mechanism.

## 21. Rollbacks and Runtime Data

Rolling back a runtime is not always straightforward. A new runtime may have:

- Converted caches or metadata.
- Written state in a new format.
- Updated database schemas.
- Changed serialization.
- Created incompatible files or registry entries.
- Changed module/plugin behavior.

Before rolling back, determine whether the runtime update altered persistent state. If so, bidirectional migrations or appropriate snapshot restores are required. Ideally, separate runtime updates from irreversible data migrations when architecture allows.

Rollback must also verify that native dependencies and configuration remain compatible with the old runtime.

## 22. Reproducibility and Runtime Inventory

To reproduce an environment, record not only the application version but also the actual runtime:

- Runtime family, implementation, and version.
- Runtime path or package identity.
- Artifact hash/signature/build ID.
- OS, architecture, and ABI.
- Native dependencies and versions.
- Launcher/configuration and discovery policy.
- Environment flags affecting runtime selection.
- Container image digest or VM image identity.
- Patch level and distribution source.

A bundled runtime ties the runtime to the application artifact, though native/system dependencies still require inventorying. A shared runtime requires host-level inventory and mapping which application uses which version.

Do not store merely a string like "runtime 5.x" if you need to investigate the exact binary that executed.

## 23. Diagnostics When a Runtime Is Not Found or Incompatible

When startup fails, error messages should distinguish:

- Runtime is not installed.
- Runtime not found in search paths.
- Runtime is present, but version is below the minimum required.
- Newer version falls outside the compatibility range.
- Wrong architecture or bitness.
- Missing native library or symbol.
- Incompatible ABI.
- Runtime is corrupted or signature is invalid.
- Permissions do not allow reading/executing the runtime.
- Discovery configuration points to a different runtime than expected.

Diagnostics should record candidate runtimes, paths, versions, architectures, rejection reasons, and the policy used. Do not simply return "runtime not found" if a runtime was actually found but rejected due to ABI or security policy.

Avoid logging secrets or the full environment when collecting diagnostics.

## 24. Compatibility Matrix Testing

Applications supporting multiple runtimes/OSes/architectures need a clear compatibility matrix.

| Testing axis | Cases to consider |
| --- | --- |
| Runtime version | Minimum, current supported, latest patch, next candidate |
| Packaging model | Bundled, shared/system-installed, hybrid |
| OS | Supported releases and patch levels |
| Architecture | x86-64, ARM64, or actual targets |
| ABI | Version/level and native dependencies |
| Installation state | Missing runtime, single version, multiple versions |
| Update state | Fresh install, in-place update, side-by-side, rollback |
| Security | Patched runtime, expired, invalid signature |
| Deployment | Bare host, VM, container, offline installation |

Testing every Cartesian combination is not strictly necessary if the count is too large. Pairwise coverage can be chosen while prioritizing high-risk combinations, provided untested areas are clearly documented.

## 25. Offline, Air-Gapped, and Restricted Deployments

Offline or air-gapped environments cannot always download runtimes at install time or startup. For these environments:

- A bundled runtime can reduce dependence on external repositories.
- A shared runtime can be distributed via an internal package repository.
- Artifacts require signatures/hashes and provenance.
- Patches must have an import process into restricted network zones.
- Installers must fail clearly if prerequisites are missing.
- Runtime inventory must be stored for auditing.
- Rollback artifacts must be available in the internal repository.

Do not disable signature verification merely because the environment is offline. Offline verification is possible using securely distributed trust keys and metadata.

## 26. Licensing and Distribution Terms

Bundling a runtime may carry different license obligations than requiring users to install the runtime separately.

Check:

- Does the license allow redistribution?
- Are copyright/notice files required to be preserved?
- Is there an obligation to provide source code or relinkable objects?
- Are there limits on purpose or deployment count?
- Does the runtime contain third-party components with separate licenses?
- Are there trademark or attribution requirements?
- Are there relevant export/compliance restrictions on the package?

Do not assume a runtime that is free to use is always permitted to be packaged and redistributed. Verify the license of every component in the artifact and maintain an SBOM/license inventory.

## 27. Criteria for Choosing Bundled vs. Shared Runtime

| Criterion | Favors bundled | Favors shared |
| --- | --- | --- |
| Diverse deployment environments | Consistent runtime control | Well-standardized fleet |
| Artifact reproducibility | Want runtime bound to release | Reliable inventory and provisioning |
| Patch management | Publisher controls releases | Organization has central servicing |
| Footprint | Larger packages acceptable | Multiple applications share runtime |
| Version conflicts | Need per-application versions | Applications compatible with same version |
| Offline deployment | Can carry runtime in package | Full internal repository available |
| Governance | Application team responsible | Platform team manages runtime |
| Rollback | Roll back app + runtime together | Side-by-side and version selection available |

A sound decision weighs ownership, security patching, compatibility contracts, footprint, rollout, and observability. A hybrid model can be used: bundled runtime host, OS-managed system libraries, and separately managed remote services.

## 28. Packaging and Runtime Selection Design Process

1. List runtime components and native dependencies the application needs.
2. Classify components as bundled, app-local, system-provided, or external prerequisites.
3. Define OS, architecture, ABI, and runtime version ranges.
4. Choose bundled, shared, or hybrid based on ownership and deployment model.
5. Define discovery order and how runtime candidates are verified.
6. Define pinning, roll-forward, side-by-side, and rollback policies.
7. Assign responsibility for patching, servicing, and end-of-support.
8. Design the installer, package layout, signatures, and provenance.
9. Control permissions and search paths of private runtimes.
10. Record inventory, SBOM, and runtime identity.
11. Test fresh install, upgrade, missing runtime, multiple versions, and rollback.
12. Measure footprint, startup cost, and runtime resource usage.
13. Test container/VM, offline, and restricted deployments if supported.
14. Monitor startup failures, runtime selection, and compatibility rejections in production.

## 29. Misconceptions to Avoid

**"Bundling a runtime means zero environmental dependencies."** False. The OS, kernel, architecture, drivers, and native system dependencies may still be prerequisites.

**"A shared runtime always saves memory."** False. Multiple processes may still maintain separate heaps/runtime state even when using the same runtime files on disk.

**"A newer runtime is always backward compatible."** False. A compatibility contract and version-range testing are required.

**"A bundled runtime gets patched automatically when the OS updates."** False. If the package carries a private copy, the publisher must update the artifact or corresponding servicing mechanism.

**"A shared runtime only needs to be installed once."** False. Version selection, patch policies, and consumer inventory are required.

**"Same runtime version string means same binary."** False. Vendor patches, build options, architecture, and hashes can differ.

**"Side-by-side runtimes always cause conflicts."** False. They can be a useful way to isolate versions if discovery and cleanup are managed.

**"Containers bring along the kernel."** False. Conventional containers share the host kernel, even when the image contains its own user-space runtime.

**"Rolling back a runtime is always safe."** False. State or data formats may have changed and become incompatible with the old version.

**"Offline deployments can skip signature verification."** False. Origin and integrity still need to be verified.

**"A free runtime can be redistributed arbitrarily."** False. License terms and notices still must be checked.

## 30. Summary

Bundling a runtime and using a separately installed runtime are two ways to distribute an execution environment with different trade-offs. A bundled runtime gives the application version control and reduces target machine prerequisites; a shared runtime centralizes servicing and avoids disk duplication, but relies on the environment's inventory and policies.

Remember:

1. **Clarify the bundled scope:** which runtime travels with the app, and which dependencies remain OS-provided.
2. **Control discovery:** record runtime path, version, architecture, and selection rationale.
3. **Define compatibility:** version range, ABI, OS, architecture, and capabilities.
4. **Establish version policies:** pinning, roll-forward, side-by-side, and rollback.
5. **Assign patching ownership clearly:** bundled and shared runtimes have different servicing owners.
6. **Protect private runtimes:** permissions, signatures, hashes, and loader paths must be controlled.
7. **Account for operational costs:** artifact size, startup, memory, patching, and fleet inventory.
8. **Test the lifecycle:** fresh install, upgrade, missing runtime, multi-version, failure, and rollback.
9. **Preserve provenance:** package identity, SBOM, image digest, and runtime inventory enable reproducing the environment.

The right model is one where you can control and explain the actual runtime the application uses, who is responsible for updating it, and what happens when versions are incompatible. These principles apply to program and software runtimes in general, independent of programming language.
