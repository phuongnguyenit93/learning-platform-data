# Required Components for an Artifact to Run on a Target Machine

## 1. Why Does an Artifact That Runs on a Build Machine Not Necessarily Run on a Target Machine?

A program may compile successfully on a development machine yet fail when moved to another machine. The build machine already has libraries, runtimes, tools, environment variables, certificates, access permissions, and configurations that the target machine lacks. The executable file itself may be completely present, yet the loader cannot find a dynamic library; the runtime engine is the wrong version; the CPU does not support a generated instruction; a data file or certificate store is missing; or the account running the program lacks required permissions.

Therefore, a **deployable artifact** is not merely an executable file. It is the collection of components required for the target machine to load, initialize, and execute the workload according to the defined contract.

That collection is referred to generally as the **runtime closure**: all direct and indirect components needed at runtime, together with the environmental conditions on which the program depends. Part of the closure can be packaged inside the artifact; other parts can be provided by the operating system, a pre-installed runtime, external services, or deployment environment configuration.

For example, a native program may need an executable, dynamic libraries, a loader, timezone data, and read access to a directory. A bytecode application may need a bytecode package along with a compatible runtime engine. A container image may contain the application, user-space libraries, and an entrypoint while still using the host kernel. A VM image typically includes both a guest operating system and virtual device configuration.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the runtime of **programs and software in general**, not tied to any single programming language. This lesson focuses on the components needed for an artifact to run on a target machine, from binaries, loaders, and runtime engines to resources, configuration, permissions, the operating system, and external services.

### Learning Objectives

After this lesson, learners can:

1. Distinguish source code, build artifacts, packages, and deployment units.
2. Identify the runtime closure of an artifact.
3. Distinguish build-time dependencies from runtime dependencies.
4. Compare native, static, dynamic, script/bytecode, application bundle, container, and VM image packages.
5. Verify compatibility of OS, CPU architecture, ABI, loader, kernel, and runtime engine.
6. Identify files, resources, configurations, permissions, and services required on the target machine.
7. Design manifests, integrity checks, signatures, and installation/update procedures.
8. Verify a package in a clean environment similar to the target machine.

## 2. Source, Artifact, Package, and Deployment Unit

These terms describe different stages or scopes:

| Concept | Meaning |
| --- | --- |
| **Source** | Source code, definitions, input resources, and configurations used to build the program |
| **Build artifact** | Output produced by the build process, such as an executable, library, bytecode, or generated data file |
| **Package** | One or more artifacts arranged, described, and distributed in a specific format |
| **Deployment unit** | The unit installed, deployed, started, or rolled back in the target environment |
| **Runtime closure** | All components and conditions required for the workload to execute properly |

### 2.1. An Artifact May Require Multiple Files

An executable may need dynamic libraries, resource bundles, schemas, default configuration files, and certificates. Copying only the executable may leave the package missing required components.

### 2.2. A Package May Contain Multiple Artifacts

A package may include the main executable, helper processes, plugins, service units, migration scripts, documentation, license files, and metadata.

### 2.3. A Deployment Unit May Be Larger Than a Package

To deploy a service, in addition to the application package, you may also need secrets, environment configuration, network policies, volumes, identities, and dependent services. These belong to the deployment contract even if they do not necessarily reside inside the package.

### 2.4. Do Not Confuse a Package with a Runtime Closure

A package may contain only the application portion and declare the components that the target machine must supply. The runtime closure is a broader scope that also includes external dependencies and execution conditions.

## 3. Runtime Closure: Identifying Everything Needed at Runtime

The runtime closure is the set of components a workload needs to start up and deliver its committed capabilities. It can be grouped into:

1. **Executable/code:** binary, bytecode, script, module, or instruction image.
2. **Loader/runtime engine:** dynamic loader, interpreter, VM engine, or runtime host.
3. **Libraries/components:** native libraries, modules, plugins, and transitive dependencies.
4. **Platform capabilities:** OS APIs, kernel features, CPU instruction set, ABI, and drivers.
5. **Data/resources:** schemas, templates, models, locales, timezones, certificates, and static files.
6. **Configuration:** non-secret parameters, endpoints, feature flags, and policies.
7. **Secrets/identity:** credentials, certificate private keys, tokens, and access permissions provisioned over a secure channel.
8. **External services:** databases, message brokers, identity providers, DNS, or other APIs.
9. **Execution conditions:** user/group, working directory, environment variables, filesystem layout, ports, and resource limits.

### 3.1. Direct and Transitive Runtime Requirements

A program may directly call library A; A in turn requires library B. If B is absent on the target machine, the program can still fail even though the direct dependency A is installed.

Similarly, a library may require data files or external services at runtime. You must trace transitive relationships all the way to the leaf dependencies, rather than looking only at the list of packages directly declared by the application.

### 3.2. Closure by Capability

Not every capability requires all dependencies. A program may start up and serve a health endpoint without needing the report-export module. You should describe the closure per capability:

- Closure mandatory for the process to start.
- Closure required to reach readiness.
- Closure needed for each feature or request type.
- Closure needed only during maintenance or update tasks.

### 3.3. Closure May Change with Configuration

If additional plugins, backends, or formats are enabled, the set of required dependencies can change. The package manifest or deployment descriptor should specify the enabled capabilities and their corresponding components.

### 3.4. Not Everything Needs to Be Bundled

A dependency can be provided by the OS or by a separately managed service. What matters is specifying the provider, version/contract, and verification method instead of assuming it will be present by default.

## 4. Build-Time Dependencies and Runtime Dependencies

Build-time dependencies are used to create the artifact. Runtime dependencies are needed when the artifact executes. A component can belong to both groups, though not always.

| Component | Build time | Runtime |
| --- | --- | --- |
| Compiler/linker | Usually needed | Usually not needed if code is already generated |
| Build system/generator | Needed to create the artifact | Needed only if the application actually invokes it at runtime |
| Dynamic library | May be needed for linking | Needed if the binary still dynamically references it |
| Interpreter/VM engine | May not be needed at build time | Needed if the artifact requires the engine to execute |
| Schema compiler | Needed to generate code or data | Runtime may need only the generated schema or still need the original schema |
| Test framework | Needed for testing | Usually not included in the production closure |
| Migration tool | May be needed in the pipeline | Needed at deployment time if migrations run on the target |

### 4.1. A Successful Build Does Not Prove a Complete Runtime Closure

The build machine may have libraries in the system path, a newer runtime, or local configuration data. The linker and tests on that machine can succeed even if the package does not carry or declare these components.

### 4.2. Build Artifacts Can Contain Pre-Generated Code

Compilers, code generators, and asset pipelines can produce final files so the runtime does not need build tools. Include tools in the package only when there is a genuine runtime need.

### 4.3. Do Not Put Build Secrets into Artifacts

Credentials used to download dependencies or sign artifacts must not be copied into the final package. Build-time secrets must be separated from runtime configuration and must not appear in image layers, logs, or distribution metadata.

## 5. Common Packaging Forms

No single package form fits every workload. The choice depends on the level of environmental control, portability, size, security, and update requirements.

| Form | Typical contents | What the target machine still needs |
| --- | --- | --- |
| Native executable | Machine code and required metadata | OS, architecture, ABI, loader, and unbundled libraries |
| Dynamically linked package | Executable and part of the libraries | Loader and system/external-to-package libraries |
| Statically linked executable | Application code and some statically linked libraries | Kernel, CPU, data resources, and required services |
| Script/bytecode package | Scripts, bytecode, or modules | Compatible interpreter/VM engine and runtime libraries |
| Application bundle | Executable, private libraries, and resources | Missing OS/platform APIs, drivers, or system components |
| Container image | Application, user space, libraries, and filesystem image | Compatible host kernel, container runtime, and permissions/capabilities |
| VM image | Guest OS, kernel, application, and virtual disk | Hypervisor/virtualization platform and host resources |

## 6. Native Executables and Platform Compatibility

A native executable contains instructions for a specific CPU architecture and executable format. To run, the target machine must understand the file format and provide the ABI/platform the binary expects.

### 6.1. OS and Executable Format

Operating systems have different executable formats and loading rules. A binary created for one format may not be recognized by the loader of another operating system.

### 6.2. CPU Architecture

A binary for x86-64 cannot run directly on ARM64 by default. A separate build, a translation layer, or an emulator may be required.

### 6.3. Instruction Set Features

Even within the same architecture family, a binary may use extensions that the target CPU does not support. For example, a binary requiring a newer instruction set may fail with an illegal instruction error on an older CPU.

### 6.4. Word Size and Data Model

32-bit and 64-bit differ in pointer size, data layout, and ABI. A 32-bit library cannot necessarily be loaded into a 64-bit process.

### 6.5. Binary Format Is Not All of Compatibility

The loader may accept the file, yet the program can still fail due to missing symbols, an ABI mismatch, missing OS APIs, or missing resources. Checking the format is only the first step.

## 7. ABI, libc, and the Dynamic Loader

The ABI (Application Binary Interface) specifies how binary components interact: calling conventions, register usage, data layout, symbol naming/resolution, object format, and related conventions.

### 7.1. API and ABI

- **API:** interface at the source or programming contract level.
- **ABI:** interface at the binary level between executables, libraries, and the runtime.

Two versions can preserve the API while changing the ABI, rendering old binaries incompatible.

### 7.2. Dynamic Loader

When launching a dynamically linked binary, the loader locates and loads the required shared libraries, resolves symbols, and prepares the environment before transferring control to the program's entry point.

### 7.3. Missing Shared Library

If the loader cannot find a required library, the program can fail before reaching application initialization code. This is a deployment/runtime closure failure, not necessarily a logic bug in the program.

### 7.4. Symbol Versioning

A binary may require a specific symbol or symbol version. A library with the same name that lacks the corresponding symbol is still incompatible.

### 7.5. libc and System ABI

A binary may depend on a particular libc family or symbol level. Building on an overly new system can produce a binary requiring symbols that older target machines do not provide. You must choose a build baseline suited to the target platform.

### 7.6. Search Paths and Security Risks

The loader may search for libraries via search paths, system configuration, or relative locations. An unsafe search path can cause a program to accidentally load a library controlled by someone else. Restrict library sources and avoid relying on arbitrarily writable directories.

## 8. Static Linking and Dynamic Linking

Static linking embeds required library code into the binary or artifact at link time. Dynamic linking keeps references to libraries to be loaded by the loader at runtime.

| Aspect | Static linking | Dynamic linking |
| --- | --- | --- |
| Libraries in artifact | More code integrated directly | Part is supplied separately |
| Binary size | Can be larger | Can be smaller |
| Runtime dependencies | Reduces some library dependencies | Requires compatible loader and libraries |
| Library updates | Usually requires rebuilding/redeploying the artifact | Libraries can be updated independently if ABI is compatible |
| Code sharing in RAM | Potentially less sharing via library mechanisms | OS can share code pages of shared libraries |
| Compatibility risk | Still depends on OS/ABI/kernel and data | Additionally depends on library versions/symbols |

### 8.1. Static Linking Does Not Create a Completely Independent Package

A statically linked binary still needs a compatible CPU, kernel, and operating system services. It may still read the timezone database, CA certificates, locales, DNS/NSS configuration, or external resources.

### 8.2. Dynamic Linking Reduces Duplication but Increases Target Requirements

Multiple applications can share a single system library. In return, the target machine must have an ABI-compatible version and the loader must find the right library.

### 8.3. Bundling Shared Libraries

A package can carry its own shared libraries in the application directory. Search paths and versions must be controlled to avoid conflicts with system libraries or other applications.

### 8.4. Choosing a Compatibility Baseline

Building on an older platform or supported ABI baseline can help a binary run on many newer machines. However, you must define a clear support policy and test on each target platform.

## 9. Scripts, Bytecode, and the Runtime Engine

A package may contain code that is not a native executable. The target machine needs an engine that understands the format and semantics of that code.

### 9.1. Scripts

A script may require an interpreter, module search paths, a standard library, a shell, or command-line utilities. A shebang or launcher may point to an interpreter that does not exist on the target machine.

### 9.2. Bytecode

Bytecode requires a runtime engine or VM compatible with the format version, instruction set, metadata, and runtime libraries used by the package.

### 9.3. Runtime Engine Version

An engine that is too old may not understand new opcodes or metadata. An engine that is too new can also change behavior or remove old capabilities. Declare a version range and test the actual contract.

### 9.4. Runtime Libraries

In addition to the engine, a package may need runtime libraries providing memory management, I/O, threading, cryptography, serialization, or other foundational services.

### 9.5. The Engine Can Be Bundled

An application can bundle its own engine to control the version. This reduces reliance on machine-wide installations, but makes the package larger and creates responsibility for updating the engine within the application.

## 10. Runtime Bootstrap and Entrypoint

Even when all files are present, the system still needs to know where to start and how to prepare the environment.

A conceptual startup flow:

~~~text
Operating system / container runtime
              |
              v
Resolve executable or entrypoint
              |
              v
Load runtime engine and libraries
              |
              v
Prepare environment and working directory
              |
              v
Load configuration and required resources
              |
              v
Initialize application components
              |
              v
Validate required capabilities
              |
              v
Start serving work
~~~

### 10.1. Entrypoint

The entrypoint defines the command or program run when a package/service/container starts. An incorrect entrypoint path, wrong shell, or missing execute permission can cause the entire deployment to fail.

### 10.2. Arguments and Environment

Command-line arguments and environment variables can change endpoints, modes, feature flags, or resource paths. Required variables, defaults, and validation rules must be documented.

### 10.3. Working Directory

An application using relative paths may work on the build machine yet fail when the working directory differs on the target machine. Explicitly define the application root directory and distinguish relative paths from absolute paths.

### 10.4. User and Permissions

A process may run under a different user/group than the installer. Specify permissions for reading executables, libraries, and resources, writing data directories, creating sockets, and binding ports.

### 10.5. Signals and Shutdown

The launcher or service manager must forward termination signals properly so the application can stop accepting requests, complete/flush work, and release resources. Wrapper scripts must not swallow signals or leave orphaned child processes.

## 11. Accompanied Files, Resources, and Data

A runtime closure often includes non-executable files:

- Templates, static assets, and UI resources.
- Schemas, mappings, models, or rule sets.
- Locale, timezone, and formatting data.
- CA certificates and trust stores.
- Migration files or seed data.
- License notices and metadata.
- Default files for the application to generate initial configuration.

### 11.1. Resource Paths

An application should locate resources based on the installation location or a stable resource resolver mechanism. It should not assume the process always runs from the source directory or the build machine's working directory.

### 11.2. File Permissions and Ownership

Executables need read/execute permissions; configuration may need read-only permissions; runtime data needs appropriate write permissions. Do not grant broad write permissions to the entire installation directory just so the application can store logs or state.

### 11.3. Case Sensitivity and Filesystem Semantics

Filenames may be case-sensitive on one platform but case-insensitive on another. Symlinks, file locking, atomic renames, path lengths, and permission semantics can also differ.

### 11.4. Line Endings and Encoding

Scripts or configuration files may depend on line endings and encoding. The package must ensure file formats supported by the runtime/parser on the target machine.

### 11.5. Mutable Data Should Not Be Mixed with an Immutable Package

Logs, local databases, uploads, and caches usually need writable storage locations. Placing them inside an immutable package directory or a read-only container layer can cause runtime errors or data loss when replacing the image.

## 12. Configuration, Secrets, and Identity

Configuration determines how an artifact behaves in a specific environment. Secrets and identity determine what the program is allowed to access.

### 12.1. Default Configuration

A package can provide safe default configuration and document configurable values. Do not bundle production endpoints, passwords, or real tokens into binaries/images.

### 12.2. Environment-Specific Configuration

Endpoints, ports, feature flags, and resource paths can differ across development, staging, and production. Place environment-specific configuration in the deployment system or an external configuration store.

### 12.3. Secret Delivery

Credentials should be provided via a secret manager, restricted-permission file mounts, an OS credential store, or the corresponding identity mechanism. Avoid writing secrets into command lines, logs, image layers, or public manifests.

### 12.4. Identity and Permissions

A package may run yet lack permission to connect to a database, read certificates, or access devices. Check both existence and usage permissions.

### 12.5. Configuration Validation

Validate required configuration at startup or before activating a capability. Clearly report which key is missing or invalid without printing secret values.

## 13. OS APIs, Kernel Features, and Drivers

A binary may require services provided by the operating system or kernel. Those services are not necessarily packaged with the application.

Examples:

- System calls or OS APIs available starting from a specific operating system version.
- Kernel features such as namespaces, cgroups, filesystems, or network capabilities.
- Drivers for devices or accelerators.
- TLS providers, DNS resolvers, NSS modules, or certificate stores.
- Service managers, logging facilities, or IPC mechanisms.

### 13.1. Kernel Compatibility

Container images typically carry user space while using the host kernel. If an application requires a system call or kernel feature absent on the host, the container can still fail to run even if the image is complete.

### 13.2. Driver Compatibility

Applications using GPUs, cameras, storage controllers, or specialized devices need drivers compatible with the kernel, device, and user-space runtime. An application package cannot guarantee on its own that the host driver is ready.

### 13.3. Permission Differs from Capability

A kernel feature may exist, yet the container/process is not granted permission to use it. Distinguish unsupported, disabled, and permission denied.

### 13.4. Minimum Supported Platform

A package should declare the minimum supported operating system and version, kernel requirements, CPU architecture, and special features. Writing only "Linux" or "Windows" is usually insufficient.

## 14. External Services and Network Requirements

A package can be completely self-contained in code yet still require external services to operate.

Examples:

- Databases or storage services.
- DNS and network routes.
- Identity providers or secret managers.
- Message brokers.
- APIs of other systems.
- License servers or time services.

### 14.1. Service Dependencies Are Part of the Deployment Contract

The deployment manifest must describe logical endpoints, protocols, authentication, timeouts, and readiness conditions. It is not necessary to bundle external services into the application artifact.

### 14.2. Startup Does Not Mean Dependencies Are Ready

A process may start before the database. Determine whether the application can be in a starting/degraded state or must wait for required dependencies before accepting traffic.

### 14.3. DNS, Proxies, and TLS

The target machine may need DNS, proxies, a CA trust store, compatible TLS protocols/ciphers, and routes to endpoints. These conditions often do not appear in the package file list.

### 14.4. Offline and Air-Gapped Deployment

If the environment lacks internet access, all artifacts and dependencies must be downloaded, verified, and transferred beforehand. The runtime must not silently download packages from external sources at startup if the deployment contract requires offline operation.

## 15. Container Images: Packaging User Space, Using the Host Kernel

A container image typically consists of filesystem layers containing the application, runtime libraries, user-space tools, and launch metadata. The container runtime creates namespaces/cgroups and configures the process on the host.

### 15.1. Images Do Not Contain Their Own Kernel

Conventional containers use the host kernel. Therefore, the image must be compatible with the host kernel and architecture; it cannot bring its own kernel and replace the host kernel like a full VM.

### 15.2. Base Image

The base image provides user space, a package manager, or runtime libraries. Choosing a base image affects libc, CA certificates, timezone data, the shell, user accounts, and size.

### 15.3. Multi-Stage Builds

A full build image can be used to produce the binary, followed by copying only the runtime artifacts into the final image. This reduces size and avoids bringing compilers/test tools into the production image.

### 15.4. Image Layers and Immutable Deployment

Images are typically layered and identified by digest. A container instance may have a temporary writable layer; data that must survive restarts should be placed in volumes or external storage.

### 15.5. Containers Still Need Host Configuration

Port mappings, volumes, secrets, user namespaces, capabilities, resource limits, DNS, and network policies are typically configured when creating the container rather than residing entirely in the image.

## 16. VM Images: Packaging the Entire Guest Operating System

A VM image can contain a virtual disk with the guest OS, kernel, application, libraries, and system configuration.

### 16.1. Separate Guest Kernel

Unlike conventional containers, a VM boots a guest operating system with its own kernel. The hypervisor provides virtual CPUs, RAM, firmware, disks, and devices.

### 16.2. Hypervisor Compatibility

A VM image needs a disk/configuration format and virtual device types supported by the target hypervisor. Firmware mode, virtual hardware version, CPU features, and boot configuration can affect bootability.

### 16.3. Images Do Not Include All External Dependencies

A VM may still require networking, DNS, external storage, identity services, secrets, licenses, or driver passthrough from the host.

### 16.4. Image Size and Lifecycle

VM images can be large and contain state. Versioning, snapshots, guest OS patching, disk expansion, backup, and rollback must be managed.

## 17. Relocatability and Installation Paths

A relocatable package can be placed in a different location without needing to rebuild or modify extensive internal configuration.

### 17.1. Absolute Paths

If a binary or config hardcodes a build machine path, the package may fail when installed in another directory. Use an install prefix, a resource resolver, or relative paths resolved from the application location.

### 17.2. Loader Paths

Bundled dynamic libraries must be found via controlled search paths. Avoid depending on the current working directory or the installer's private shell environment.

### 17.3. Symlinks and Filesystems

A package may use symlinks for the current version or shared resources. Check permissions, semantics, and atomic switching capability on the target filesystem.

### 17.4. Writable Directories

Distinguish the install directory, configuration directory, state/data directory, cache directory, and log directory. Each has a different lifecycle and permission model.

## 18. Manifests and Package Descriptions

A manifest describes a package's contents and requirements for verification by the installer, deployment system, or runtime.

Information may include:

- Package name, version, and build identifier.
- Artifact type and entrypoint.
- OS, architecture, ABI, and minimum platform.
- Runtime engine/version requirements.
- Bundled or externally required libraries/components.
- Files, resource paths, permissions, and ownership.
- Configuration keys and secret references.
- Required external services/capabilities.
- Resource requests/limits and ports.
- File digests, signatures, and license metadata.
- Update/rollback compatibility.

### 18.1. Manifests Do Not Replace Testing

A manifest is a declaration by the package producer. The target machine or pipeline still needs to verify that the actual artifact matches the declaration and can run in the target environment.

### 18.2. Version Pinning

Declaring specific versions or digests makes deployments reproducible. If only `latest` is declared, two deployments may receive different dependencies.

### 18.3. Optional Features

A manifest can distinguish required components from optional capabilities. The installer should not skip required components; optional features need explicit enable/disable states.

### 18.4. Platform Matrix

If releasing for multiple OSes/architectures, the manifest or release metadata must map artifacts to the right targets. Do not assume one binary fits every machine.

## 19. Integrity, Signatures, and Provenance

Packages downloaded or copied over a network must be verified before installation or execution.

### 19.1. Hash/Digest

A digest helps detect content changes relative to a reference value. A digest does not by itself verify who created the package if the reference value does not come from a trusted source.

### 19.2. Digital Signatures

A digital signature binds an artifact to a signing key. The target machine must trust the appropriate key or certificate and validate signature status according to policy.

### 19.3. Provenance

Provenance describes the source origin, build process, toolchain, and identity of the pipeline that produced the artifact. It helps verify that the artifact came from a trusted process.

### 19.4. SBOM

A Software Bill of Materials lists the software components and dependencies included in an artifact or deployment. An SBOM supports inventory, vulnerability response, and license management; it must accurately reflect the released contents.

### 19.5. Verify Before Execute

The installation process should check digests/signatures, distribution sources, and metadata before running an installer or entrypoint. Do not download executable code from an untrusted source and run it merely because the package name matches.

## 20. Installers and the Installation Process

An installer transforms a package into a runnable state on the target machine.

Common steps:

1. Verify the package and platform compatibility.
2. Check installation permissions and disk space.
3. Extract or copy files.
4. Install libraries/resources into the proper locations.
5. Create a user/group or service identity if permitted.
6. Create default configuration and data directories.
7. Register the service, shortcut, or entrypoint.
8. Run required migrations or setup steps.
9. Verify capabilities and startup.
10. Record the installed version.

### 20.1. Idempotent Installation

Re-running an installer should not leave a broken state or duplicate services. Steps must inspect the current state and handle existing items predictably.

### 20.2. Least Privilege

An installer should request administrative privileges only when genuinely necessary, such as installing a system service or driver. Most runtime operations should execute under a low-privilege identity.

### 20.3. Atomic Install/Switch

You can install a new version into a separate directory, verify it, and then switch the current pointer or service target. This minimizes time spent in a half-old, half-new package state.

### 20.4. Post-Install Validation

Check the executable, loader, resources, permissions, and capabilities after installation. A successful installer exit code does not prove every functional path works.

## 21. Updates, Migrations, and Rollbacks

A new package may require changes to schemas, data formats, configuration, or external contracts. Updating is therefore not merely replacing binary files.

### 21.1. Backward/Forward Compatibility

- **Backward compatibility:** the new version can read or interact with old data/interfaces according to the contract.
- **Forward compatibility:** the old version can handle new data/interfaces to a defined extent.

Not every system supports both. You must determine compatibility direction per data type and API.

### 21.2. Database/Schema Migrations

Migrations can alter schemas or data. You must know which application versions can run against the pre- and post-migration schemas, as well as how to handle a migration failure mid-way.

### 21.3. Rollback Is Not Just Swapping Binaries

If the new version has made backward-incompatible data changes, running the old binary again may not work. Design expand/contract-capable migrations or maintain backups/restores and recovery procedures.

### 21.4. Staged Updates

Rolling updates or canaries help detect errors on part of the workload before replacing everything. Monitor compatibility between old and new versions during coexistence.

### 21.5. Runtime Closure Must Be Updated in Sync

A new binary may require new libraries, a new runtime engine, or new OS features. Updating only the executable without updating the corresponding dependencies can create an inconsistent deployment.

## 22. Reproducible Builds and Reproducible Deployments

A trustworthy artifact must be traceable to the inputs and process that produced it.

### 22.1. Build Inputs

Record source revisions, dependency versions, compiler/linker versions, build flags, base images, generated resources, and non-secret build configuration.

### 22.2. Lockfiles and Dependency Pinning

Pinning dependencies helps rebuild the same combination. However, locks must be updated in a controlled manner to receive security patches and avoid retaining outdated code.

### 22.3. Deterministic Output

Reproducible builds strive to produce identical output from identical inputs. Timestamps, file ordering, random seeds, build machine paths, and uncontrolled environments can cause outputs to differ.

### 22.4. Build Environment Isolation

Building in a defined environment avoids accidentally using libraries or tools pre-installed on a developer's machine. Explicitly versioned build containers or builder images can support this.

### 22.5. Reproducible Does Not Mean Compatible

You can reproduce a binary bit-for-bit, yet that binary still will not run on the target machine if the target OS/ABI/architecture does not match. Reproducibility and compatibility are two distinct goals.

## 23. Offline Deployment and Multi-Environment Distribution

Some environments cannot access package repositories or the internet during installation or runtime.

### 23.1. Pre-Package Dependencies

Collect required packages, images, runtime engines, modules, and metadata in a controlled pipeline; verify signatures/digests before transferring them into the offline environment.

### 23.2. Local Repositories

Internal repositories or registries can be used to distribute approved artifacts. Retention, versioning, access control, and provenance must be managed.

### 23.3. No Silent Downloads at Startup

If an application downloads plugins or runtime dependencies on its own at startup, it can fail in offline environments or fetch an unexpected version. Declare this behavior explicitly and allow it to be controlled.

### 23.4. Certificates and Trust Stores

Offline machines still need appropriate trust material if packages or services use TLS. Packaging certificates requires considering lifecycle, updates, and trust policies.

## 24. Verifying a Package on the Target Machine

Testing on the build machine often masks missing dependencies because the environment already contains many components. Verify in a clean environment or one as close as possible to the target machine.

### 24.1. Clean Environment

Create a fresh VM/container/test machine containing only the components required by the deployment contract. Do not install ad-hoc tools or libraries just to "make it work."

### 24.2. Compatibility Checks

- OS/version and kernel features.
- CPU architecture, instruction set, and word size.
- ABI, loader, shared libraries, and runtime engine.
- Drivers, devices, and permissions.
- File/resource/configuration paths.
- User/group, executable bit, and writable directories.
- Network, DNS, TLS, identity, and external services.
- CPU/memory quotas and other limits.

### 24.3. Startup and Capability Tests

Verify that the process starts, readiness is reached, and each critical capability works. A successful health endpoint does not prove file export or device access functions work.

### 24.4. Test Under the Real Identity

Run using a user/service account similar to production. Testing as administrator/root can hide missing permissions.

### 24.5. Test Updates and Rollbacks

Verify fresh installs, upgrades from older versions, restarts, rollbacks, and data recovery. Also test cases where the package or migration fails mid-way.

## 25. Compatibility Matrix and Release Targets

A product may need to release multiple artifacts for different targets.

| Dimension | Target examples | Question |
| --- | --- | --- |
| OS | Linux, Windows, macOS | Are the executable format and OS APIs suitable? |
| Architecture | x86-64, ARM64 | Are the instruction set and word size suitable? |
| ABI | libc family/version, calling convention | Are the loader and symbols compatible? |
| Kernel | Minimum kernel feature/version | Are required system calls or capabilities available? |
| Runtime engine | Version range | Does the engine understand the format and APIs used? |
| Device/driver | GPU generation, driver family | Are the device and user-space libraries compatible? |
| Filesystem | Case sensitivity, path/permission semantics | Do resources and state behave properly? |
| Service contract | API/protocol version | Do external dependencies satisfy the contract? |

### 25.1. Release Matrix

Each supported target should have its own artifact, build identifier, checksum/signature, and test results. If using a universal/fat binary or multi-platform image index, metadata must still map to the right platform variant.

### 25.2. Minimum Supported Version

Explicitly state the lowest supported OS, kernel, or runtime version. If not all versions can be tested, distinguish verified targets from targets only expected to be compatible.

### 25.3. Unsupported Targets

When a target does not meet requirements, the installer or launcher should refuse with a specific message. Trying to continue anyway can cause hard-to-diagnose errors or data corruption.

## 26. Common Deployment Failures

| Symptom | Possible cause |
| --- | --- |
| Cannot launch executable | Wrong format, missing execute permission, wrong architecture |
| Loader reports missing library | Runtime closure lacks shared library or wrong search path |
| Undefined symbol | Incompatible ABI/symbol version |
| Illegal instruction | Target CPU lacks instruction feature |
| Script does not run | Interpreter/shebang or module path does not exist |
| Bytecode version unsupported | Runtime engine too old or incompatible |
| File not found | Wrong resource path or working directory |
| Permission denied | Unsuitable user/group, ownership, mount, or policy |
| TLS connection failure | Unsuitable CA trust, certificate, protocol, or clock |
| Container starts but app fails | Missing config/secret/volume, kernel feature, or service |
| VM does not boot | Incompatible firmware, virtual hardware, disk format, or hypervisor |
| Cannot roll back after update | Schema/data/config changed in backward-incompatible ways |

### 26.1. Pinpoint the Error at the Right Layer

Distinguish errors in package extraction, the loader, runtime bootstrap, application initialization, permissions, resources, and external services. Reporting the exact error layer reduces investigation time.

### 26.2. Do Not Fix by Ad-Hoc Installations in Production

Installing extra libraries or modifying system paths directly can get one machine working but renders deployments non-reproducible. Put changes into the package/manifest or managed environment and re-test.

## 27. Comprehensive Example: Releasing a Native Service

A service is built as a native executable and uses several shared libraries.

### 27.1. Runtime Closure

The package may require:

- Executable for the right OS/architecture.
- Bundled private shared libraries.
- Compatible dynamic loader and system libraries.
- Default configuration file.
- CA certificates or trust store per policy.
- Schema/migration resources.
- Service definition and entrypoint.
- User/group along with data directory access permissions.
- Database endpoint and secrets supplied outside the package.

### 27.2. Installation

The installer verifies signatures, checks the platform, places files into a versioned directory, creates configuration and a service identity, and then checks startup under the real user.

### 27.3. If a Shared Library Is Missing

The loader may refuse to start before the application writes its own logs. The pipeline should include dependency closure checks and clean-machine testing against the same ABI baseline.

### 27.4. If the Database Is Not Ready Yet

The process may start up without reaching readiness. The deployment system must recognize this as an external dependency condition, not a loader/package error.

## 28. Comprehensive Example: Releasing a Multi-Architecture Container Application

An application is distributed as a container image for x86-64 and ARM64.

### 28.1. Image Composition

- Base user-space image.
- Application binary for the target architecture.
- Required runtime libraries and resources.
- Entrypoint and user identity.
- Platform metadata and image digest.

### 28.2. Host Requirements

The host needs a compatible architecture or translation support, a compatible kernel, a container runtime, and appropriate permissions/capabilities and resources. The image does not provide its own kernel.

### 28.3. Multi-Platform Manifest

A registry can provide an image index mapping to the image variant for each OS/architecture. Clients pick the matching variant; the pipeline must test every variant rather than only building one architecture successfully.

### 28.4. External Configuration

Secrets, endpoints, persistent volumes, network policies, and resource limits are provided at deployment time. Do not embed production environment data into a shared image.

## 29. Key Takeaways

**An artifact runs when the entire runtime closure and the execution conditions of the target machine satisfy its contract.** The executable is only part of those conditions.

- Distinguish source, build artifact, package, deployment unit, and runtime closure.
- Runtime closure comprises code, loader/engine, libraries, platform capabilities, resources, configuration, identity, and external services.
- Build-time dependencies are not automatically runtime dependencies; do not put build tools or build secrets into a package if the runtime does not need them.
- Native, static, dynamic, script/bytecode, application bundle, container, and VM images have different packaging scopes.
- OS, CPU architecture, instruction set, word size, ABI, loader, kernel, and runtime engine can all determine compatibility.
- Static linking reduces some dependencies but does not eliminate the kernel, OS services, data, and resources.
- Containers package user space while using the host kernel; VM images typically have their own guest OS/kernel and need a compatible hypervisor.
- Entrypoint, arguments, working directory, user/group, permissions, and writable paths are part of the deployment contract.
- Resources, certificates, configuration, secrets, and external services must be supplied from appropriate sources rather than arbitrarily embedded into artifacts.
- Manifests, digests, signatures, provenance, and SBOMs help verify package contents, origin, and components.
- Installers, updates, and rollbacks must account for binaries, dependencies, schemas, and data.
- Clean-environment testing per target helps catch dependencies masked by the build machine.

Good packaging turns a program's execution requirements into an explicit contract that can be verified and reproduced on the target machine. This is foundational knowledge of **program and software runtime in general**, independent of any programming language.
