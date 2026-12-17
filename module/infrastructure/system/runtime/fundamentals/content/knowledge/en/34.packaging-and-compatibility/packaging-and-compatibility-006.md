# Differences Between the Build Environment and the Runtime Environment

## 1. Where Is an Artifact Built and Where Will It Run?

Software is typically produced in an environment equipped with compilers, build tools, SDKs, development libraries, source code, and testing tools. After building, the artifact is delivered to a different environment to run: a server, container, embedded device, user workstation, or cloud platform. These two environments can differ in operating system, CPU architecture, libraries, permissions, paths, environment variables, networking, and resource limits.

The **build environment** is the collection of tools, dependencies, configurations, and resources used to produce an artifact. The **runtime environment** is the actual system providing the conditions for the artifact to be loaded, launched, and operated.

A successful build proves only that artifact creation completed in the build environment. It does not by itself prove the artifact can run in the target environment. The artifact may lack a shared library, require a newer ISA than the target CPU, use an incompatible ABI, rely on paths existing only on the build machine, or need permissions the runtime service is not granted.

This lesson belongs to the **Packaging and Compatibility** chapter of the **RUNTIME_FUNDAMENTALS** module, examining the runtime of programs and software in general, independently of any specific programming language. The focus is identifying differences between where an artifact is produced and where it executes, packaging dependencies within the right scope, and verifying runnability in the target environment.

| Term | Meaning |
|---|---|
| **Build environment** | Environment used to compile, package, and create artifacts |
| **Runtime environment** | Environment providing OS, runtime services, dependencies, and resources to run the artifact |
| **Build artifact** | Output produced, such as an executable, library, package, image, or bundle |
| **Build toolchain** | Compiler, linker, assembler, packager, and tools creating the artifact |
| **SDK** | Kit of tools/APIs/headers/libraries supporting development or building for a platform |
| **Sysroot** | Set of headers and libraries representing the target system during cross-compilation |
| **Target platform** | Platform for which the artifact is built to run |
| **Runtime dependency** | Component required when the artifact is loaded or executed |
| **Reproducible build** | Build capable of recreating an equivalent artifact from identical inputs and controlled conditions |
| **Environment parity** | Intentional degree of similarity across environments |

## 2. Three Environments to Distinguish: Build, Host, and Target

In a typical build, the machine running the compiler is also the machine the artifact targets. In cross-compilation, however, three roles can differ:

- **Build machine:** the machine executing the compiler and build tools.
- **Host machine:** the machine where the built tool itself will run; this term commonly appears when building compilers/toolchains.
- **Target machine:** the machine or platform where the final product will run.

For example, a developer uses an x86-64 machine to run a cross-compiler generating a binary for an ARM64 device. The build machine is x86-64; the target is ARM64. The compiler itself may be a host-native tool running on x86-64 while emitting artifacts for the ARM64 target.

~~~mermaid
flowchart LR
    A["Build machine"] --> B["Compiler / SDK / build tools"]
    B --> C["Build artifact"]
    C --> D["Package / deploy"]
    D --> E["Target runtime environment"]
    E --> F["Program executes"]
~~~

### 2.1. The Build Machine Is Not the Target

Do not use build machine characteristics to infer the target automatically. CPU features, OS versions, filesystem layouts, and libraries present on the build machine may not exist on the target.

### 2.2. Build Tools Run on the Host but Emit Code for the Target

A cross-platform compiler needs at least two sets of information:

- How to run the tool on the build machine.
- The ISA, ABI, system interface, and dependencies the target artifact must follow.

Confusing these two sets can produce a binary valid on the build machine yet wrong in architecture or ABI for the target.

## 3. Components of the Build Environment

The build environment may include:

- Source code, generated sources, and resource files.
- Compilers, linkers, assemblers, and build systems.
- SDKs, headers, import libraries, and sysroots.
- Dependencies used in build/test.
- Build scripts, plugins, and code generators.
- Environment variables and build flags.
- Credentials to access repositories/artifact registries.
- Caches, temporary directories, and filesystems.
- OS, architecture, and CPU features of the build worker.
- Networks, package registries, and dependency sources.

### 3.1. Build-Time Dependencies

Build-time dependencies are needed only to produce the artifact. Examples include compilers, code generators, header packages, schema compilers, or minifiers. They do not necessarily need to be installed on the machine running the product.

### 3.2. Build Tools Are Not Automatically Runtime Dependencies

A compiler may be needed in CI yet unnecessary on a production host once the artifact is fully built. Packaging a compiler into a production image unnecessarily increases size and attack surface.

### 3.3. Build Scripts Are Also Part of the Supply Chain

Build scripts can fetch dependencies, invoke generators, or execute code. If a script is altered or a dependency substituted, the final artifact can differ even when the primary source is unchanged. Control sources, versions, and execution privileges of build steps.

## 4. Components of the Runtime Environment

The runtime environment typically includes:

- CPU/ISA and supported features.
- Operating system, kernel, and system call interface.
- Dynamic loader and shared libraries.
- Runtime engine or execution services if required by the artifact.
- Filesystem, mounts, paths, and access permissions.
- Environment variables, configuration, and secrets.
- Network, DNS, proxies, certificates, and endpoints.
- Clock, locale, timezone, and encoding.
- Memory, CPU, thread, process, handle, and I/O limits.
- Device drivers, GPUs, or accelerators when needed.
- Containers, VMs, sandboxes, and administrative policies.

The runtime environment need not be a physical machine. It can be a container, VM, process sandbox, embedded device, or serverless environment. What they share is providing the concrete conditions for the program to operate.

## 5. Build Dependencies vs. Runtime Dependencies

The two dependency groups may overlap but are not identical:

| Dependency | When needed | Examples |
|---|---|---|
| Compiler/toolchain | Build | Compiler, linker, assembler |
| SDK/headers | Build or development | Headers, import libraries, platform APIs |
| Code generator | Build | Schema generator, resource compiler |
| Test tools | Build/CI | Test runner, mock server, coverage tool |
| Shared libraries | Runtime if binary is dynamically linked | System libraries or application libraries |
| Runtime engine | Runtime if artifact requires it | VM engine, execution service |
| Native driver | Runtime if workload needs device | GPU/device driver |
| Configuration | Runtime | Ports, endpoints, timeouts |
| Secrets/credentials | Runtime or deploy bootstrap | Certificates, tokens, passwords |

### 5.1. Static and Dynamic Linking

With static linking, part of the library code is embedded into the artifact at link time. This can reduce the need to install the corresponding shared library, but does not eliminate OS, kernel, loader, CPU feature dependencies, or libraries that remain dynamically linked.

With dynamic linking, the executable references shared libraries located and loaded by the loader at runtime. If a library is missing, the wrong version, or the wrong ABI, the program may fail to start.

### 5.2. Transitive Runtime Dependencies

A library can depend on another library. The artifact may declare only direct dependencies, yet the loader/runtime must also locate all compatible transitive dependencies.

### 5.3. Dependencies Are Not Just Library Files

A program can depend on DNS, certificate authorities, locale databases, timezone data, device drivers, service endpoints, or host policies. These components must also be accounted for in the deployment contract.

## 6. Differences in OS, Kernel, and System Interfaces

Binaries typically depend on the object format, loader, system call interface, and ABI of the operating system. An artifact built for one OS does not automatically run on another OS even on the same CPU architecture.

### 6.1. Object Format and Loader

Executables/shared libraries can use different formats such as ELF, PE/COFF, or Mach-O. The target's loader must understand the corresponding format, relocations, symbols, and metadata.

### 6.2. Kernel Interface

A program may need syscalls or kernel features present only in certain OS versions. If the target kernel is too old or restricted by policy, the operation may fail even though the binary loads.

### 6.3. Minimum Supported OS

An artifact or package should publish the minimum OS version and required features. Building on a newer OS can accidentally use symbols/APIs absent on an older OS if not targeting the proper baseline.

### 6.4. User Space and Kernel Space

A container can carry its own user-space libraries yet typically uses the host kernel. Therefore, a container image does not package an independent kernel. Kernel features and compatibility still depend on the host.

## 7. Differences in CPU Architecture and Features

### 7.1. ISA

A binary contains instructions for a specific ISA. An x86-64 artifact does not run directly on ARM64 without an appropriate emulator or binary translation.

### 7.2. CPU Feature Baseline

Two CPUs of the same architecture can support different extensions. If a build enables newer instructions that the target lacks, the program may fail with an illegal instruction fault as soon as that code path is reached.

### 7.3. Feature Detection and Dispatch

Applications distributed across diverse CPUs can:

- Build against a lowest common baseline.
- Detect CPU features at runtime.
- Select the appropriate implementation.
- Bundle multiple code paths or binary slices.

Feature detection must check both the actual feature and OS support conditions, rather than comparing CPU names alone.

### 7.4. Word Size and ABI

Pointer width, data model, calling conventions, alignment, and data layout can differ across targets. The binary must be built for the exact target ABI and data model. Do not infer compatibility simply because both machines are "64-bit".

## 8. Cross-Compilation and Sysroot

Cross-compilation is using a build machine to produce artifacts for a different target. The toolchain must know the target triple or equivalent configuration, sysroot, target headers, and target libraries.

### 8.1. Sysroot

A sysroot provides a directory tree representing the target's user space, typically containing headers, libraries, and metadata needed during compiling/linking. It prevents the compiler from accidentally pulling the build host's headers/libraries.

### 8.2. Errors Mixing Host and Target Dependencies

If the linker pulls a host library by mistake, the artifact may receive the wrong ABI or object format. The build may fail immediately, or partially link and fail at runtime or on the target.

### 8.3. Inspecting Artifacts After Build

Do not trust the output filename alone. Inspect architecture, object format, ABI tags, dynamic dependencies, and CPU feature requirements using tools suited to the target.

### 8.4. Build Tools Run on Host, Generated Tools May Run on Target

A cross-compiled project may need a code generator running on the build machine and another generated binary built to run on the target. Clearly classify which tools are build-time executables and which are target products.

## 9. Build Configuration vs. Runtime Configuration

### 9.1. Build-Time Configuration

Build-time configuration can determine:

- Which features are compiled into the artifact.
- Target architecture/OS/ABI.
- Optimization level.
- Debug symbols and instrumentation.
- Paths to packaged resources.
- Version or build metadata.

### 9.2. Runtime Configuration

Runtime configuration typically determines:

- Ports and network endpoints.
- Data/log/cache paths.
- Timeout and retry policies.
- Worker/concurrency limits.
- Feature flags changeable at deployment time.
- Credentials and secret references.

### 9.3. Do Not Hardcode Build Machine Configuration

Production database addresses, credentials, or CI machine paths should not be hardcoded into the artifact. The artifact should be deployable across multiple environments via controlled external configuration.

### 9.4. Build Features and Runtime Feature Flags Differ

The build may strip a feature completely from the artifact. Runtime flags only toggle code already present inside the artifact. You cannot enable a feature that was never built or packaged merely via an environment variable.

## 10. Secrets and Credentials

The build environment may need credentials to read repositories or fetch dependencies. The runtime environment may need credentials to call services, access databases, or decrypt data. Keep the two sets separate.

Principles:

- Do not bake production secrets into source, build arguments, or image layers.
- Do not write credentials into artifact metadata or build logs.
- Use separate identities/credentials for build pipelines and runtime workloads.
- Grant least privilege and bounded lifetimes.
- Fetch secrets from a secret manager or protected deployment mechanism.
- Support rotation without rebuilding the artifact when the contract allows.
- Redact secrets in diagnostics and crash reports.

A build token with read access to a source repository must not automatically appear in the runtime process. Conversely, runtime service credentials should not be used to build artifacts.

## 11. Filesystem, Paths, and Access Permissions

Paths that exist on the build machine may not exist on the target. For example, a build script uses a developer's temporary directory, or a binary references an absolute path inside the workspace.

### 11.1. Relative and Absolute Paths

Relative paths depend on the working directory. Absolute paths depend on the target's filesystem layout. Both require explicit contracts:

- Where is the working directory set?
- Are resources next to the executable or in a data directory?
- Are files mounted into a container?
- Does the service account have read/write access?
- Can paths vary by OS?

### 11.2. Case Sensitivity and Path Separators

Filesystems may be case-sensitive or case-insensitive; path separators and reserved names also differ across OSes. A filename valid on the build machine may be invalid or collide on the target.

### 11.3. File Permissions

An artifact may run on the build machine because the developer has broad privileges, yet the production service account lacks permission to read files, write logs, or create directories. Test under an identity matching actual deployment.

## 12. Network, DNS, Proxies, and Certificates

Build pipelines and runtimes can use networks differently. CI may reach package registries via a proxy; production may be restricted to internal services. An endpoint reachable in build tests may not be reachable from the runtime subnet.

Verify:

- DNS resolution and search domains.
- Egress/ingress policies.
- Proxy and no-proxy configuration.
- TLS trust stores and certificate chains.
- Endpoint/service discovery.
- Firewalls, routing, and network namespaces.
- Timeouts, retries, and connection limits.

Do not hardcode build-environment IPs or hostnames into the artifact when targets require different endpoints. Use runtime configuration and appropriate service discovery.

## 13. Locale, Timezone, Encoding, and Clock

The runtime environment can affect how a program processes data:

- Locale determines number formats, date formats, and character rules.
- Timezone affects converting timestamps for display.
- Encoding affects reading/writing text.
- Clocks and clock synchronization affect timeouts, certificate validity, and timestamps.

Building/testing on a machine with a different locale than production can hide number- or date-parsing bugs. Stored data and protocols should use deterministic formats rather than relying on the machine's default locale.

For durations and deadlines, use an appropriate monotonic clock; for calendar timestamps, understand wall clocks and timezones. Avoid using local time without explicit timezone context as an interchange format.

## 14. Runtime Resource Limits and Scheduler

Build machines often have generous CPU/RAM, high privileges, and few limits compared to production. The runtime may execute inside a container, VM, or service manager with quotas:

- CPU quota/weight.
- Memory limit and swap policy.
- PID/thread limit.
- File descriptor/handle limit.
- Disk quota and I/O throttling.
- Network bandwidth and connection limit.
- Ephemeral storage.
- Execution deadline or request budget.

A program passing tests on a workstation can be OOM-killed, fail to spawn threads, or exhaust handles on the target. Test under realistic resource budgets.

## 15. Container Images Do Not Contain the Entire Host Environment

A container image typically packages the application and user-space dependencies, yet containers share the host kernel in the standard model. An image does not carry on its own:

- Its own kernel.
- All host device drivers.
- Compatible GPU runtime/driver.
- Host network routes and DNS policies.
- Unprovided secrets or mounted volumes.
- CPU features unsupported by hardware.

### 15.1. Same Image, Different Runtime Behavior

The same image can behave differently when:

- Host kernel version/features differ.
- CPU architecture or features differ.
- Volume mounts/paths/permissions differ.
- Container memory/PID limits differ.
- DNS/proxy/network policies differ.
- Secret/config versions differ.

### 15.2. Containers Do Not Replace Compatibility Testing

Containers help package user space and reduce certain discrepancies, yet still require verifying the host kernel, devices, runtime policies, and resource constraints.

## 16. VMs, Containers, and Embedded Devices

| Environment | What is typically packaged | What still depends on the external environment |
|---|---|---|
| Direct OS process | Executable and packaged dependencies | OS, loader, ABI, libraries, permissions, resources |
| Container | Application and most user-space dependencies | Host kernel, CPU, drivers, mounts, network, quotas |
| System VM | Guest OS, virtual disk, and application | Hypervisor, CPU features, virtual devices, host resources |
| Embedded device | Firmware/application image | Board revision, bootloader, peripherals, firmware, and hardware |
| Serverless runtime | Artifact and deployment metadata | Runtime platform, timeouts, memory/CPU limits, IAM, networking |

No packaging style eliminates every environmental dependency. Define which boundary is packaged and which boundary is provided by the platform.

## 17. Hermetic Builds and Reproducible Builds

### 17.1. Hermetic Builds

A hermetic build strives to constrain the build to use only declared, versioned, and controlled inputs. The build does not silently depend on files, tools, or packages that happen to sit on a developer's machine.

Common practices:

- Pin compiler and dependency versions.
- Use identified toolchains/container build images.
- Declare inputs/outputs of build steps.
- Control network access or mirror dependencies.
- Never read files outside the declared workspace.
- Cache by content/hash and complete inputs.

### 17.2. Reproducible Builds

Reproducible builds aim to produce identical or equivalent artifacts per defined criteria when rebuilt from the same source, toolchain, and inputs. This may require controlling timestamps, file ordering, locale, random seeds, absolute paths, and build metadata.

Hermetic builds aid reproducibility, yet the two concepts are not identical. A build with controlled inputs can still produce differing output if the toolchain is non-deterministic.

### 17.3. Why Reproducibility Helps

- Compare artifacts between CI and release.
- Investigate unintended build changes.
- Strengthen supply chain auditability.
- Recreate older releases to patch bugs.
- Determine whether a difference stems from source or from the build environment.

## 18. Artifact Metadata, Provenance, and SBOM

An artifact should carry enough metadata to identify which target it was built for and from which inputs:

- Product/version/build ID.
- Target OS, architecture, and ABI.
- Minimum OS/runtime version.
- Compiler/toolchain version.
- Dependency versions.
- Build configuration/feature set.
- Source revision and build provenance.
- Signature/checksum.
- SBOM or list of software components.

### 18.1. Provenance

Build provenance describes the source inputs and artifact creation process: source revision, builder identity, workflow, toolchain, and dependencies. It helps verify that the artifact came from a trusted pipeline.

### 18.2. SBOM

A Software Bill of Materials (SBOM) enumerates software components and dependencies inside an artifact or package within a declared scope. An SBOM aids inventory and vulnerability response; it does not by itself prove all dependencies are secure or that the runtime already has external dependencies installed.

### 18.3. Signatures and Integrity

Checksums detect whether an artifact changed relative to a reference digest. Digital signatures can verify that an artifact was signed by a trusted identity. Protect signing keys and verify signatures prior to install/execution per deployment policy.

## 19. Version Compatibility and Deployment Contracts

An artifact may require:

- Minimum OS/ABI.
- CPU architecture/feature baseline.
- Runtime engine version.
- Shared library versions.
- Database schema/protocol version.
- Device driver or firmware version.
- Configuration schema version.
- External service API version.

These requirements form the deployment contract. If a condition is unmet, deployment can be rejected before the process starts.

### 19.1. Compatibility Matrix

You can build a matrix:

| Artifact | OS/runtime | Architecture | Dependency | Outcome |
|---|---|---|---|---|
| Build A | New OS version | x86-64 baseline | Library v3 | Supported |
| Build A | Old OS version | x86-64 baseline | Library v2 | Unsupported if missing symbol |
| Build B | New OS version | ARM64 | Library v3 ARM64 | Supported if ABI matches |
| Build B | New OS version | x86-64 | Library v3 ARM64 | Incompatible architecture |

A real matrix must use the product's concrete versions and targets.

### 19.2. Backward and Forward Compatibility

- **Backward compatibility:** newer versions still accept old artifacts/data/clients per the contract.
- **Forward compatibility:** older components can handle part of newer inputs or protocols under designed rules.

Do not assume the two directions are equivalent. Deployment must define upgrade, migration, and rollback ordering.

### 19.3. Database and External Schemas

An artifact may run yet fail because the database schema or message contract is incompatible. Migrations should follow an expand/contract plan when rolling updates are needed so old and new versions can coexist during the transition.

## 20. Dev, Test, Staging, and Production

Environments often differ intentionally:

| Environment | Purpose | Differences to manage |
|---|---|---|
| Development | Rapid iteration | Tooling, debugging, local dependencies |
| CI/build | Produce artifacts and automated tests | Toolchain, cache, network, credentials |
| Test | Verify behavior | Mocks/test services, data, and quotas |
| Staging | Production-like rehearsal | Topology, policies, dependency versions |
| Production | Serve real workloads | Security, availability, scale, and observability |

### 20.1. Environment Parity

Staging should mirror production on factors affecting behavior: OS/runtime versions, architecture, dependencies, network policies, identities, resource limits, and deployment topology. Copying production data or production secrets is not necessary.

### 20.2. Parity Does Not Mean Everything Is Identical

Staging may use separate services/data, separate certificates, and smaller capacity. What matters is that differences are known, intentional, and do not hide compatibility failures.

### 20.3. Production-Only Assumptions

Assumptions about hostnames, paths, root privileges, internet access, or high CPU counts may hold only on a developer machine. Run tests under identities, container limits, and network policies close to production.

## 21. Pre-Deployment Verification

A pipeline can verify layer by layer:

1. Verify artifact format, architecture, and ABI.
2. Verify dynamic dependencies and runtime engine version.
3. Verify minimum OS/kernel and CPU features.
4. Verify config schema and required keys.
5. Verify secrets/identity provisioned through the deployment mechanism.
6. Verify file paths, permissions, mounts, and working directory.
7. Verify DNS, endpoints, TLS, and egress policies.
8. Verify resource limits and quotas.
9. Run smoke tests in the corresponding image/VM or target.
10. Run integration tests with real dependencies or an equivalent environment.
11. Verify health, logs, metrics, and rollback path.

### 21.1. Fail Fast

If a mandatory dependency or config is missing, fail clearly at startup instead of running partially and failing on the first request. Errors should name the missing key/dependency/version without leaking secrets.

### 21.2. Smoke Tests Do Not Replace Soak/Load Tests

Smoke tests confirm the application can start and execute a basic path. They do not prove the system handles load, avoids resource leaks, or runs stably for hours. Add tests matched to risk.

## 22. Diagnostics: Works in Build/Test, Fails at Runtime

| Symptom | Difference that may cause failure | Investigation direction |
|---|---|---|
| Loader reports missing library | Runtime dependency not packaged/installed | Inspect dependency tree and loader search path |
| Illegal instruction | Target CPU lacks feature | Inspect ISA baseline and code paths |
| Symbol not found | ABI/library version mismatch | Inspect symbols/versions and dependencies |
| Permission denied | Runtime identity/permissions differ from build machine | Inspect service account, file/dir, and device access |
| File not found | Path/working directory/mount differs | Inspect runtime filesystem and resource packaging |
| DNS/connect timeout | Network policy, proxy, or endpoint differs | Inspect DNS, routing, egress, and TLS |
| Certificate verify failed | Trust store/certificate differs | Inspect CA bundle, hostname, and clock |
| Date/number parsing wrong | Locale/timezone/encoding differs | Use deterministic formats and test under runtime locale |
| OOM or cannot spawn threads | Runtime quota lower than build machine | Inspect cgroup, memory/PID/thread limits |
| Fails only inside container | Host kernel, mounts, capabilities, or devices differ | Compare container and host contracts |
| Fails only after rolling upgrade | Schema/protocol or mixed versions | Inspect compatibility and migration ordering |

## 23. Example: Built on a Workstation, Running in a Production Container

Suppose an application is built on a workstation with:

- A new x86-64 CPU supporting instruction extensions.
- Latest shared libraries.
- Working directory inside the developer's workspace.
- User having write access to the current directory.
- DNS able to reach any endpoint.
- No significant memory/PID quotas.

Production, however, runs in a container with:

- A lower CPU baseline.
- A minimal user-space image.
- A non-root service account.
- A read-only root filesystem.
- Only one mounted data directory.
- An egress allowlist.
- Memory and PID limits.

The artifact can fail despite passing builds/tests on the workstation. You must:

1. Build to the production CPU baseline.
2. Package required shared libraries or declare dependencies properly.
3. Use the mounted and explicitly configured data directory.
4. Run under the real service identity.
5. Grant proper write permissions for logs/caches/temp.
6. Declare endpoints via runtime configuration.
7. Test under memory/PID limits and egress policies matching production.

## 24. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "A successful build means it runs on every machine." | Artifacts depend on target OS, ISA, ABI, libraries, and runtime conditions. |
| "Build machine and target machine are always the same." | Cross-compilation separates build machine and target. |
| "Compilers/SDKs needed at build time are also needed in production." | Build tools are usually not runtime dependencies. |
| "Static linking makes an artifact completely environment-independent." | OS, kernel, CPU, loader, drivers, and certain dependencies remain. |
| "Containers contain the host kernel." | Conventional containers share the host kernel. |
| "Same architecture means every CPU can run it." | CPU feature baselines can differ. |
| "Packaging dependencies is enough." | ABI, OS APIs, permissions, config, networking, and resource limits still apply. |
| "Environment variables can toggle any feature." | A feature not built/packaged cannot be turned on by a runtime flag. |
| "Production config can be baked into the artifact." | Environment-specific endpoints and secrets should be provided at deploy/runtime. |
| "Staging differing from production doesn't matter." | Differences in OS, policies, quotas, and topology can hide bugs. |
| "An SBOM proves the artifact is secure." | An SBOM is an inventory; you still need vulnerability analysis, provenance, and policies. |
| "Checksum and signature are the same thing." | Checksums verify digests; signatures verify the signing origin per trust policy. |
| "Smoke tests prove production readiness." | Test compatibility, integration, load, failures, and rollbacks according to risk. |
| "Just elevate permissions to fix permission errors." | Identify the least privilege the runtime actually needs. |

## 25. How to Reason About the Build Environment and the Runtime Environment

~~~text
               BUILD ENVIRONMENT
       SOURCE / TOOLCHAIN / SDK / INPUTS
                    |
                 BUILD
                    |
              BUILD ARTIFACT
       FORMAT / ISA / ABI / DEPENDENCIES
                    |
             PACKAGE + PROVENANCE
                    |
                 DEPLOY
                    |
              RUNTIME ENVIRONMENT
      OS / LIBRARIES / CONFIG / IDENTITY
      NETWORK / DEVICE / LIMITS / POLICY
                    |
             COMPATIBILITY CHECK
                    |
             START + OPERATE
~~~

The build environment determines how an artifact is produced; the runtime environment determines whether the artifact can be loaded and work properly. An artifact can build cleanly yet be incompatible with the target's OS, ABI, CPU, libraries, permissions, configuration, or quotas. Packaging must make explicit what resides in the artifact and what is supplied by the platform.

When preparing a release, identify **what the build machine and target are, which toolchain/sysroot is used, which ISA/ABI/OS the artifact requires, which dependencies are needed at runtime, where config/secrets are provided, how filesystem/network/identity/resource limits differ from test environments, and how the pipeline checks compatibility**. Hermetic builds, provenance, compatibility matrices, and testing in target-like environments reduce "works on the build machine, fails in deployment" bugs across software runtimes in general, independently of any single programming language.
