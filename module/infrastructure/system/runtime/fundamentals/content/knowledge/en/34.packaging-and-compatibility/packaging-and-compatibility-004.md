# Script, System Library, and Runtime Service Version Requirements

A software package is more than just program files. To run on a target machine, it may also need startup scripts, an interpreter, a shell, system libraries, a dynamic loader, a runtime engine, background services, and a compatible set of API or protocol versions. A package can install cleanly yet still fail to start if an interpreter is missing; find a library yet fail to load it due to an ABI mismatch; or connect to a service yet fail to understand the protocol version that service speaks.

**Deployment compatibility** is the ability of an artifact to operate correctly in the target environment with its defined dependencies, versions, permissions, and runtime contract. To achieve this, engineering teams must explicitly document script, system library, and runtime service requirements; verify them prior to execution; and maintain an upgrade strategy as the environment evolves.

This lesson belongs to the **Packaging and Compatibility** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. Examples include shell scripts, command-line tools, native applications, managed processes, daemons, containers, databases, and message brokers; the focus is the contract between the artifact and its execution environment.

## 1. An Artifact Needs an Environmental Contract

An artifact is what gets delivered to the deployment environment: an executable, library, script, image, package, bundle, or set of configuration files. An artifact only runs when the environment supplies all components it requires.

An environmental contract may specify:

- Supported CPU architecture and operating system.
- Interpreter or shell required to run scripts.
- Execute, read/write permissions, and working directory.
- Environment variables and startup arguments.
- System libraries and minimum ABI.
- Runtime engine or daemon that must be installed.
- External services such as databases, brokers, identity providers, or storage.
- API/protocol versions and capabilities that dependencies must support.
- Resource limits, access permissions, and security policies.

Do not treat a successful package manager installation as sufficient proof of runnability. A package manager may check certain declared dependencies, yet it does not necessarily verify every script, symbol, permission, endpoint, or protocol in operation.

### 1.1. Three Requirement Groups in This Lesson

| Group | Components to specify | Question to answer |
| --- | --- | --- |
| Scripts | Interpreter, shell, encoding, permissions, PATH, environment | How is the script invoked and under what conditions? |
| System libraries | Shared libraries, loader, ABI, symbols, and architecture | Which libraries does the binary need and are they compatible? |
| Runtime services | Runtime engine, daemon, API, protocol, and service version | Which dependencies must be running and which versions are supported? |

These three groups can depend on one another. A startup script may invoke a system tool; that tool requires a shared library; the application then connects to a runtime service at a compatible version.

## 2. Startup Script Requirements

Scripts often perform preparatory tasks before launching the main program:

- Setting environment variables.
- Determining the working directory.
- Checking configuration files and secrets.
- Creating required directories or permissions.
- Running migrations or preflight checks.
- Launching the main process and forwarding signals.
- Capturing exit codes and handling shutdown.

A script is also part of the artifact and has its own dependencies. A script written for one shell may fail on another; a script with the right interpreter can still fail if it lacks execute permissions.

### 2.1. Shebang and Interpreter

On systems supporting shebangs, the first line of a file can specify the interpreter used to execute the script:

~~~
#!/bin/sh
~~~

or:

~~~
#!/usr/bin/env bash
~~~

The two forms have different semantics:

- An absolute path like `/bin/sh` requires the interpreter at that exact location.
- Using `env` searches for the interpreter in the process's `PATH`.
- The interpreter may not be installed or may reside elsewhere in minimal images.
- A script may use syntax supported only by a specific shell version.

A shebang does not install the interpreter. The package or image must declare and supply this dependency.

### 2.2. Execute Permissions and Filesystems

On some filesystems, a script needs the executable bit to be invoked directly. Even when the file has execute permission, execution can still fail if:

- The user lacks traverse permission on parent directories.
- The filesystem is mounted with execution disabled.
- The interpreter does not exist or cannot be read.
- The file is encoded or has line endings that are incompatible.
- Host security policy denies execution.

File permissions and directory permissions are two distinct conditions. Having read permission on a file does not mean having permission to traverse every directory along the path.

### 2.3. Encoding and Line Endings

Scripts should use an encoding supported by the interpreter and line endings appropriate to the platform. Files with CRLF can cause errors with certain Unix interpreters or tools if not handled properly. Conversely, scripts created on Unix may need conversion when used with tools that accept only another platform's line format.

Normalize encoding and line endings during the build/package process, then verify the actual artifact after packaging.

## 3. Shell Dialects and Script Portability

The word "shell" does not define a single syntax. POSIX shell, Bash, Zsh, PowerShell, and other shells differ in:

- Variable syntax and expansion.
- Arrays and data structures.
- Pipelines and exit status handling.
- Redirection and quoting.
- Signal handling.
- Process substitution and command substitution.
- Built-in commands and options.

If a script declares `/bin/sh`, avoid accidentally using Bash-only syntax. If a script requires PowerShell, the package must state the minimum PowerShell version and supported platforms.

### 3.1. Declare the Shell Explicitly

Scripts should:

- Choose a dialect matching the features in use.
- Declare the interpreter in the shebang or deployment documentation.
- Avoid relying on a user's interactive shell.
- Not assume every shell shares the same built-ins or options.
- Test the script with the target interpreter in build/CI.

### 3.2. Avoid Depending on Interactive Shell State

An interactive shell may load profiles, aliases, functions, a customized `PATH`, or personal environment variables. Service managers, cron, containers, and orchestrators typically launch processes in a different environment.

Scripts must not rely on a user's alias, a working directory that happens to match, or a variable existing only in an interactive terminal.

### 3.3. Exit Status and Pipeline Errors

Scripts must define how to handle child command failures. Pipeline exit status can vary across shells. A failing command whose subsequent pipeline stage succeeds can cause the script to report false success if not checked properly.

Check the results of critical steps, log messages with sufficient context, and return an appropriate exit code to the supervisor or deployment system.

## 4. PATH, Working Directory, and Environment Variables

Scripts often invoke other executables by name. Locating executables depends on `PATH`, while locating config or data files may depend on the current working directory.

### 4.1. PATH Is Not a Stable Contract Unless Declared

A service process's `PATH` may be shorter than a terminal's `PATH`. Tools present on a developer machine may be absent in a production image.

Ways to reduce fragility:

- Declare packages providing the required executables.
- Use explicit paths where portability permits.
- Verify commands exist before using them.
- Never prepend untrusted directories to `PATH`.
- Log tool versions during preflight.

### 4.2. Working Directory

Relative paths are resolved from the current working directory, not necessarily from the directory containing the script. A service manager or container may choose a different working directory than a manual invocation.

If a file must sit next to the script, determine the script's location via a platform-appropriate mechanism. If a file belongs in a data directory, use an explicitly configured path.

### 4.3. Environment Variables

Environment variables are typically inherited by a process at launch. They can provide:

- Mode or profile.
- Config paths.
- Dependency endpoints.
- Locale and timezone.
- `PATH` and temporary directories.
- Resource limit parameters.

Do not assume variables present in an operator's shell are also present in a service. Declare variables in the service manager, container spec, or deployment manifest per the contract.

### 4.4. Environment Variables Can Contain Secrets

Environment variables may appear in dumps, logs, crash reports, or process inspection tools depending on the platform. For high-sensitivity secrets, consider a secret manager or appropriately permissioned files/descriptors. Regardless of source, never print secret values in diagnostic logs.

## 5. Locale, Timezone, Umask, and Signals

Scripts and programs can depend on environmental attributes beyond `PATH`:

- Locale affects number formatting, dates, sorting, and encoding.
- Timezone affects how calendar times are displayed or interpreted.
- Umask affects default permissions of newly created files/directories.
- Signal policy affects how a process receives stop requests.
- Resource limits and process limits affect resource allocation.

If a script parses system tool output, a different locale can alter that output. If creating files containing secrets, an overly permissive umask can expose data.

### 5.1. Shutdown and Signal Forwarding

A wrapper script can become the parent process of the application. When the supervisor sends a termination signal, the script must forward the signal or replace itself with the target process so the application receives the shutdown request properly.

If a wrapper fails to forward signals, the application may fail to clean up, fail to flush data, or be forcibly killed after the grace period.

### 5.2. Do Not Rely on Shell Cleanup on Forced Kill

Cleanup in traps or handlers helps for catchable signals, but is not guaranteed to run when a process is forcibly killed, the host loses power, or the kernel crashes. Critical data and resources need independent recovery mechanisms.

## 6. System Libraries as Binary Dependencies

An executable may depend on shared libraries rather than embedding every implementation internally. At runtime, the loader finds and loads the required shared libraries.

System libraries can provide:

- Operating system functions and C runtime.
- TLS/cryptography.
- DNS resolver and network support.
- Compression.
- Database clients.
- Image/audio codecs.
- GUI or graphics.
- Device interfaces.

Libraries may be supplied by an OS package, application bundle, vendor package, or image. Identify the source and supported versions.

### 6.1. Static Linking and Dynamic Linking

| Linking approach | Characteristics | Trade-offs |
| --- | --- | --- |
| Static linking | Part of the implementation is embedded into the executable/artifact | Fewer shared library runtime dependencies, but larger artifact and requires rebuilding to receive dependency fixes |
| Dynamic linking | Binary references shared libraries loaded at runtime | Enables shared libraries and independent updates, but depends on loader, paths, and ABI |

An artifact can use both approaches for different dependencies. Static linking does not eliminate all system dependencies: the executable may still need kernel interfaces, devices, data files, or external services.

## 7. Dynamic Loader and Shared Library Resolution

When launching an executable, the dynamic loader reads linkage metadata and searches for the required libraries. Search mechanisms depend on the operating system and binary format.

Search sources may include:

- Paths recorded in the executable.
- Runtime search paths such as RPATH/RUNPATH on some platforms.
- Environment variables supported by the loader.
- System cache or configuration.
- Default library directories.
- Application bundle or accompanying directory.

Do not assume loaders on every OS share the same search order or precedence rules.

### 7.1. Transitive Dependencies

An application may link library A; A in turn depends on B and C. Finding A does not guarantee B and C are present or compatible.

Package metadata and deployment checks must cover transitive dependencies as well. A dependent library may be upgraded independently and render the application unable to load.

### 7.2. Search Paths and Security Risks

If the loader searches for libraries in a directory writable by untrusted users, an attacker can plant a spoofed library to be loaded into the process. Control directory permissions, search paths, and environment variables affecting the loader.

Never use library paths modifiable by untrusted users for privileged services.

## 8. ABI and Binary Compatibility

A library existing on a machine may still be incompatible with the binary. **ABI (Application Binary Interface)** specifies how compiled components interact at the binary level, including:

- Calling conventions and argument passing.
- Sizes, alignment, and layout of data types.
- Symbol representation and linkage.
- Exception or error boundary rules.
- Symbol and binary interface versions.
- Resource allocation/deallocation rules across boundaries.

If the caller is built for one ABI while the library provides another, the program may fail to load or fail at runtime.

### 8.1. API Compatibility Does Not Imply ABI Compatibility

API is the contract seen by source code or clients. ABI is the contract at the binary level. A change can preserve function names and API semantics while altering struct layout or calling conventions, breaking older binaries.

Conversely, internal implementation can change while keeping the ABI intact if public binary rules are preserved.

### 8.2. SONAME, Symbol Versions, and Equivalent Mechanisms

Some platforms use shared library identifiers, SONAMEs, or symbol versions to manage compatibility. Other OSes have their own DLL naming, install names, or framework versioning mechanisms.

Do not check only the filename. Verify which symbols/ABI the binary actually requires and whether the library on the machine provides that exact contract.

## 9. CPU Architecture, Word Size, and OS Interface

Binaries also depend on hardware and operating system environments:

- Instruction set architecture (ISA).
- 32-bit vs. 64-bit execution mode.
- Endianness if binary data depends on byte order.
- Platform calling conventions.
- Kernel/system call interface.
- OS version or minimum API level.
- CPU features such as optional instruction extensions.

A binary built for one architecture cannot run on another without appropriate translation/emulation.

### 9.1. CPU Features and Runtime Detection

If a binary requires an instruction extension absent on the target CPU, the process can fault immediately upon executing that instruction. You can supply multiple code paths selected by feature detection, or publish a minimum CPU baseline.

Do not infer from the build machine's CPU model that every deployment machine has the same capabilities.

### 9.2. Kernel and System Calls

An executable or library may require a syscall or OS API available only from a certain kernel version onward. Define the minimum supported OS/kernel and fallback behavior if a feature is missing.

## 10. System Libraries and Minimum Versions

A dependency declaration should specify at least:

- Package name or library identity.
- Minimum version and maximum version if applicable.
- Required ABI or symbol version.
- Supported architectures.
- Provisioning source and update method.
- Critical transitive dependencies.
- Startup verification method.

Conceptual example:

~~~
required_system_components:
  - library: tls-provider
    minimum_version: 3.x
    required_capabilities:
      - modern-protocol
      - certificate-validation
  - library: compression-provider
    minimum_version: 1.y
    required_capabilities:
      - streaming-decompression
~~~

This is an illustrative schema, not a specific package manager format. In practice, use the platform's actual package names, version syntax, and capabilities.

### 10.1. Minimum Version and Tested Version

Minimum version is the lowest level the developers commit to supporting. Tested version is the version verified in CI or staging. The two values may differ.

Specifying only "latest" makes deployments hard to reproduce and may silently pick up an untested release. Specifying only a minimum without testing newer releases can expose incompatibilities during upgrades.

### 10.2. Version Ranges Need Semantics

A range such as `>=2` and `<4` can span multiple API/ABI changes. Understand the dependency's versioning policy, whether breaking changes occur between minor releases, and how the package manager interprets ranges.

## 11. Runtime Services and Out-of-Process Dependencies

A program may require a service running outside the process:

- Database server.
- Message broker.
- Cache service.
- Identity/authentication provider.
- Service discovery.
- Storage service.
- Runtime daemon or container engine.
- Device management or telemetry agent.

These services have lifecycles and versions independent of the artifact. Installing a client library does not mean the server service is installed, running, or reachable.

### 11.1. Distinguish the Client Library from the Server Service

Consider an application using a database:

- The client library provides APIs to open connections and send queries.
- The database server executes queries and stores data.
- The wire protocol defines how client and server exchange messages.
- Authentication and TLS determine how the connection is secured.

Client library version and database server version are two separate dependencies. Both must stay within the tested compatibility range.

### 11.2. Runtime Services May Have Their Own APIs/Protocols

A service can change:

- Endpoints and discovery mechanisms.
- Wire protocols.
- Authentication methods.
- Schemas or message formats.
- API endpoints and semantics.
- TLS version/cipher policies.
- Supported features/capabilities.

Checking only that the service process is running is insufficient; verify that it exposes the exact API/protocol required by the client.

## 12. Service Versions and Capability Negotiation

A version string is one way to describe capability, but is not always sufficient. Two servers at the same version can be configured with different features; a vendor may backport features or fixes without changing the version predictably.

If the protocol supports it, the client can inspect or negotiate capabilities:

- Protocol version.
- Feature flags.
- Authentication mechanisms.
- Compression algorithms.
- Maximum message/frame size.
- Transaction or consistency features.
- Supported extensions.

### 12.1. Version Negotiation

A protocol may let client and server exchange version ranges and select a common version. If there is no negotiation protocol, the client must check the server version/capabilities via a documented endpoint or administrative command.

Do not guess capabilities solely from a product name or an ambiguous version string.

### 12.2. Backward and Forward Compatibility

- **Backward compatibility:** newer versions still support clients or data from older versions per the contract.
- **Forward compatibility:** older components can process a subset of data or behavior from newer components under defined rules.

Forward compatibility typically requires extensible schema fields, an unknown-field policy, or capability negotiation. It does not appear automatically merely because a protocol uses JSON or tagged messages.

## 13. Dependency Manifests and Package Metadata

An artifact should declare dependencies in its package manifest or metadata:

- Required runtime/interpreter.
- System packages or shared libraries.
- Supported external service versions.
- Target architecture and OS.
- Executable and script entry points.
- Default configuration files.
- Required permissions or capabilities.
- Install, upgrade, and uninstall hooks.

The manifest helps the package manager, deployment system, and operators understand requirements before running.

### 13.1. Declared Dependencies vs. Actual Dependencies

A package may declare direct dependency A without declaring B even though A needs B. If metadata is incomplete, a clean environment may install A yet the application still fails to run.

CI should test the artifact in a minimal image/machine close to production to catch dependencies missing because they happened to exist on the build machine.

### 13.2. Optional Dependencies

A dependency needed only for a secondary feature can be declared optional if the application has explicit fallback behavior. If that feature is mandatory in production, preflight must verify it is present.

Do not mark a dependency optional merely so the package installs, leaving runtime to fail late when users enable the feature.

## 14. Version Pinning, Lockfiles, and Reproducibility

To reproduce an environment, control dependency versions:

- Pin exact versions when reproducible results are needed.
- Use lockfiles or dependency snapshots.
- Record artifact checksums/digests.
- Store build metadata and runtime versions.
- Specify package sources and repositories.
- Audit transitive dependencies.

### 14.1. Pinning and Update Policy

Pinning reduces the risk of dependencies changing silently between deployments, but can retain unpatched vulnerabilities. Combine pinning with periodic updates, CVE scanning, compatibility testing, and controlled rollouts.

### 14.2. Reproducible Builds and Reproducible Deployments

Reproducible builds strive to create identical artifacts from the same source and build inputs. Reproducible deployments strive to recreate the runtime environment with defined dependencies, config, and service versions.

The two are related but not identical. Identical artifacts can still behave differently if system libraries, kernels, environments, or external services differ.

## 15. Containers and Packaging Dependencies

Container images can package executables, scripts, and part of the system libraries to reduce host coupling. However, containers still use the host kernel and can depend on CPU features, devices, mounted secrets, filesystems, and external services.

### 15.1. The Base Image Is Part of the Compatibility Contract

The base image determines:

- Userland and package manager.
- System library versions.
- Dynamic loader.
- CA certificates and timezone data.
- Available shells/interpreters.
- Default user and filesystem layout.

Changing the base image can alter ABIs, library search paths, certificate trust, or shell behavior. Re-test the artifact on the new image.

### 15.2. Minimal Images

Minimal images reduce attack surface and size, but may lack a shell, package manager, diagnostic tools, or libraries that scripts expect.

If a startup script requires a shell, the image must provide the corresponding shell or switch the entry point to an appropriate executable. Do not rely on utilities present only in development images.

### 15.3. Containers Do Not Package the Kernel

Container images typically do not carry their own kernel. System calls and certain behaviors depend on the host kernel. Therefore, specify minimum kernel/OS capabilities, especially when using newer syscalls, devices, or filesystem features.

## 16. Pre-Launch Dependency Checks

A good preflight check verifies checks that can be validated before the process accepts traffic:

1. Architecture and OS match.
2. Interpreter and shell match required versions.
3. Scripts have valid encoding, line endings, and permissions.
4. Required executables and commands are present.
5. Required shared libraries and symbols can be loaded.
6. ABI and runtime engine fall within the supported range.
7. Config and secret references are accessible.
8. External services are reachable and protocol/capabilities are compatible.
9. Permissions, resource limits, and required directories are valid.
10. Mandatory dependencies are ready.

### 16.1. Distinguish Installed, Loadable, and Usable

A library can be:

- Installed on disk.
- Found by the loader.
- Loadable because ABI/symbols match.
- Yet still unusable due to missing capabilities or configuration.

Similarly, a service may have a running process yet not be ready, not accept connections, or not serve the required protocol version.

### 16.2. Do Not Verify Dependencies by Filename Alone

A filename does not prove ABI, symbols, or capabilities. Use metadata, loader diagnostics, package queries, or official verification APIs of the component.

## 17. Startup Failures and Helpful Error Messages

When a dependency is incompatible, error messages should state clearly:

- Which component failed to satisfy requirements.
- Required version or capability.
- Detected version/capability.
- Verification source.
- Appropriate remediation steps.

Example message:

~~~
Startup check failed:
  component: system TLS library
  required capability: certificate verification API
  detected capability: unavailable
  action: install a supported system package or use a compatible application image
~~~

Never log secrets, tokens, private keys, or full connection strings in error logs.

### 17.1. Fail Fast for Mandatory Dependencies

If a database is a mandatory dependency to serve requests, the service needs readiness checks and an appropriate startup policy. The process may start while not yet ready; do not accept traffic only to return mass errors because a dependency is unready.

### 17.2. Optional Dependencies and Degraded Mode

If a dependency serves only a secondary feature, the service can run in degraded mode when it is missing, provided fallback behavior is explicitly designed and documented. Do not turn a mandatory dependency into an optional one merely so startup does not fail.

## 18. Upgrading Libraries and Runtime Services

Upgrading a dependency can change APIs, ABIs, protocols, performance, default configurations, or security policies.

A safe workflow:

1. Identify current dependencies and versions.
2. Read compatibility/deprecation notes.
3. Check compatibility ranges of callers and services.
4. Run integration tests against the target version.
5. Verify system libraries/ABI on the base image.
6. Test in canary or staging.
7. Monitor error rates, latency, and resource usage.
8. Roll out in phases.
9. Keep a rollback path compatible with current data and protocols.

### 18.1. Expand-and-Contract for Protocols/Schemas

When upgrading a shared service or schema, one way to minimize downtime is:

1. Expand the server to support both old and new formats.
2. Upgrade clients to use the new format.
3. Confirm no old clients remain.
4. Only then remove the old format.

Do not deploy a new client requiring fields or protocols unsupported by old servers if the rollout does not guarantee ordering.

### 18.2. Client/Server Version Matrix

Maintain a version matrix:

| Client | Old server | Current server | Next server |
| --- | --- | --- | --- |
| Old client | Tested | Tested | Needs verification |
| Current client | Tested if supported | Tested | Under test |
| Next client | Unsupported or unverified | Needs verification | Test target |

Matrix statuses must be grounded in actual tests or vendor compatibility commitments, not guessed from version numbers alone.

## 19. Supply Chain and Dependency Integrity

Dependencies must be not only compatible but also trustworthy:

- Fetch packages from approved sources.
- Verify checksums or signatures when available.
- Pin container image digests.
- Inventory transitive dependencies.
- Scan vulnerabilities and licenses per policy.
- Restrict install scripts running with elevated privileges.
- Separate build, publish, and deploy permissions.
- Retain an SBOM or equivalent inventory if required by process.

A dependency at the right version fetched from a compromised source can still introduce malicious code into runtime.

### 19.1. Privileged Install Scripts

Install scripts may run with administrator/root privileges and alter system libraries, users, permissions, or services. Run scripts only from trusted sources, review required privileges, and record changes.

### 19.2. Dependency Confusion and Search Paths

If a system resolves packages or libraries from multiple sources without pinning namespaces/sources, a same-named package from an untrusted source may be selected. Pin sources, package identities, and search paths.

## 20. Example: Deploying a Service with Scripts, TLS Library, and Database

A service is packaged as an image containing a startup script, a native executable, a system TLS library, and a connection to a database service.

The deployment contract must define:

- Shell/interpreter of the startup script.
- Execute permissions and service user.
- Working directory and `PATH`.
- CPU architecture and minimum OS/kernel.
- Dynamic loader and system TLS library ABI/capabilities.
- Runtime config and secret references.
- Database server version/protocol range.
- TLS policy and authentication method.
- Readiness behavior when the database is not yet ready.

Preflight flow:

```mermaid
flowchart TD
    A["Container starts"] --> B["verify interpreter and script permissions"]
    B --> C["verify executable architecture and OS requirements"]
    C --> D["load required system libraries"]
    D --> E["validate config and secret access"]
    E --> F["connect to database"]
    F --> G["negotiate/check protocol capabilities"]
    G --> H["run readiness checks"]
    H --> I["accept traffic"]
```

This flow shows sequential checks; implementations may run some checks in parallel if the dependency graph allows.

If the TLS library lacks a mandatory capability, the process should clearly report the incompatible dependency. If the database is not yet ready, the service can wait up to a deadline or keep readiness false per policy. If the database server speaks an overly old protocol, do not continue serving with unsupported behavior.

## 21. Instrumentation and Diagnostics

Useful information to capture:

| Group | Information to record |
| --- | --- |
| Artifact | Build ID, package version, image digest |
| Platform | OS, kernel, CPU architecture, and features |
| Script | Interpreter path/version, shell dialect, exit status |
| Environment | Working directory, config revision, and non-sensitive variables |
| System libraries | Library identity, loaded path, version, and ABI/symbol requirements |
| Runtime engine | Engine/daemon version and capabilities |
| External services | Endpoint identity, server version, protocol, and readiness |
| Dependency graph | Direct/transitive dependencies and sources |
| Startup | Preflight duration, failure stage, and error category |
| Compatibility | Client/server matrix and integration test results |

### 21.1. Symptoms and Possible Causes

| Symptom | Possible cause | Investigation direction |
| --- | --- | --- |
| Script runs in terminal but service fails to start | Different PATH, working directory, or environment | Compare process environment and service definition |
| Permission denied running script | Missing executable bit, directory permissions, or mount policy | Check file mode, parent directories, and mount options |
| Interpreter not found | Wrong shebang path or image lacks shell | Check interpreter path/version |
| Binary reports missing shared library | Loader cannot locate dependency | Check dependency graph and search paths |
| Library found but symbol missing | Incompatible ABI or symbol version | Check binary requirements and library version |
| Fails only on one architecture | Binary/CPU feature unsupported | Check ISA, word size, and build target |
| Service running but clients cannot connect | Not ready, wrong endpoint, or protocol mismatch | Check health, discovery, and negotiation |
| Upgrade breaks old clients | Breaking API/protocol change | Check version matrix and deprecations |
| New image behaves differently from old image | Base image/system libraries changed | Compare digests, package inventories, and ABIs |
| Startup logs leak credentials | Full environment/config dumped | Redact secrets and use allowlists |

### 21.2. Investigation Workflow

1. Identify the actual artifact/build ID and deployment environment.
2. Check interpreter, shell, permissions, `PATH`, and working directory.
3. Check OS, kernel, CPU architecture, and feature baseline.
4. Check loader, shared libraries, symbols, and ABI.
5. Check runtime engine/daemon version.
6. Verify external services are reachable, ready, and support required protocols/capabilities.
7. Compare effective config and dependency inventory between healthy and failing environments.
8. Inspect direct and transitive dependencies, package sources, and digests.
9. Run preflight/integration tests in a clean image matching production.
10. Test rollback or a verified compatibility path if needed.

## 22. Safe Design Principles

- **Declare dependencies completely:** including interpreter, shell, system libraries, runtime engine, and external services.
- **State platform baselines clearly:** OS, kernel, CPU architecture, and minimum features.
- **Define the script contract:** shebang, dialect, permissions, `PATH`, working directory, and environment.
- **Verify binary dependencies:** loader, shared libraries, ABI, and symbol versions.
- **Distinguish client from server:** library version does not substitute for service version.
- **Use meaningful compatibility ranges:** identify minimum, tested, and unsupported versions.
- **Check capabilities:** do not infer all features from version strings alone.
- **Lock dependencies under control:** pin versions/digests while maintaining a security update cadence.
- **Test in clean images:** do not rely on libraries or tools that happen to exist on the build machine.
- **Preflight before accepting traffic:** verify mandatory dependencies and readiness.
- **Ordered rollouts:** preserve client/server compatibility during upgrades.
- **Protect the supply chain:** verify sources, signatures/digests, and install script privileges.
- **Log safely:** capture necessary versions and errors without exposing secrets.

## 23. Common Misconceptions

**"If the package installs, it will definitely run."** False. Interpreter, ABI, permissions, service readiness, or protocols may still fail to match.

**"A shebang installs the required shell automatically."** False. A shebang only specifies the interpreter; the environment must provide it.

**"Having a library file with the right name means the binary will load it."** False. The loader also requires matching architecture, ABI, symbols, and transitive dependencies.

**"API compatibility equals ABI compatibility."** False. Source/API may remain compatible while binary layout or calling conventions changed.

**"Static linking eliminates all system dependencies."** False. Kernel, CPU, devices, configs, and external services can still be dependencies.

**"Containers contain everything the application needs."** Not necessarily. Containers still depend on host kernel, CPU features, mounts, secrets, and external services.

**"A new client library is always compatible with an old server."** False if protocols or capabilities are unsupported.

**"A newer version is always better."** False. It may drop APIs, change defaults, or raise minimum platform requirements.

**"Pinning versions is enough to be safe."** False. Pinned dependencies still require patch updates and source verification.

**"A running service process means the dependency is ready."** False. Readiness, authentication, and protocols/capabilities must be checked.

## 24. Self-Check

**Question 1.** Why can a cleanly installed package still fail to start?

**Answer:** The package may lack an interpreter, shared libraries, matching ABI/symbols, permissions, configuration, or ready external services.

**Question 2.** What is the role of a shebang?

**Answer:** It specifies the interpreter used to execute a script on platforms supporting shebangs; it does not install or guarantee the interpreter exists.

**Question 3.** Why must `PATH` and working directory be documented?

**Answer:** Services often run with a different environment and current directory than an operator's terminal; scripts may fail to locate executables or relative files.

**Question 4.** Does finding a dynamic library guarantee compatibility?

**Answer:** No. You must check architecture, ABI, symbol versions, and transitive dependencies.

**Question 5.** How does API compatibility differ from ABI compatibility?

**Answer:** API describes the usage contract at the interface level; ABI describes how binary components interact, such as calling conventions, layout, and symbols.

**Question 6.** Why must server versions be checked even when the client library is installed?

**Answer:** The client library and the server are separate dependencies. The server must support the protocol, authentication, and capabilities required by the client.

**Question 7.** Do containers eliminate host kernel dependencies?

**Answer:** No. Containers typically use the host kernel, so syscalls, devices, and certain OS features still depend on the host.

**Question 8.** What is a drawback of version pinning?

**Answer:** It helps reproduce environments, yet can leave dependencies on older vulnerable versions; an update and compatibility-testing process is required.

**Question 9.** What dependency states should preflight distinguish?

**Answer:** Installed, located by loader, loadable binary, and dependency actually usable/ready with required capabilities.

**Takeaway:** An artifact's runnability depends on the contract among scripts, system libraries, and runtime services. Scripts need the right interpreter, shell dialect, permissions, `PATH`, working directory, and environment. Binaries need the right architecture, loader, shared libraries, ABI, and symbols. External services must be reachable, ready, and support compatible APIs/protocols/capabilities. Declare dependencies, pin versions under control, verify in clean images, run preflight before accepting traffic, and roll out according to a compatibility matrix. These principles apply to program and software runtimes in general, independently of any programming language.
