# Library Versioning and Compatibility Limits During Replacement

> **Chapter:** Libraries and Dependencies
> **Scope:** Runtime of programs and software in general, independent of any programming language. This lesson explains library versioning, compatibility contracts, dependency graphs, and the runtime, operating system, and architectural constraints to evaluate when upgrading or replacing a library.

## 1. Why does library versioning matter?

A program rarely implements every capability itself. It uses libraries to handle formats, cryptography, storage, networking, device interfaces, or foundational platform services. Libraries follow their own development lifecycles and evolve over time.

When a library is updated, several things can change:

- Functions, data types, or interfaces called by the program.
- Binary conventions used between the program and the library.
- Default behavior, algorithms, processing order, or error reporting.
- Stored data formats or wire protocols.
- Required runtime versions, operating systems, CPU architectures, or underlying system libraries.
- Transitive dependencies needed at runtime.

Therefore, a newer version does not automatically mean a safe replacement. An update might patch a security vulnerability while also altering the ABI, behavior, or data format. An alternative library might provide similar functionality without honoring the same contract.

After this lesson, you should be able to:

1. Distinguish library names, release versions, API versions, and ABI versions.
2. Read versioning conventions and understand their limits.
3. Analyze direct dependencies, transitive dependencies, and version conflicts.
4. Distinguish source, binary, behavioral, and data compatibility.
5. Identify runtime, OS, architecture, and loader constraints.
6. Plan a library replacement with testing, rollout, and rollback.
7. Maintain build reproducibility and manage supply-chain risk.

## 2. What are libraries and dependencies?

A **library** is a software component providing a set of functions or services for use by other programs. It may be packaged as source code, object code, a binary, a module, a package, or a separately loaded service.

A **dependency** is any component that a program or another component needs to build, load, or execute functionality. Dependencies can be:

- **Direct:** the program declares or calls that library.
- **Transitive:** the direct library requires another library in turn.
- **Build-time:** needed to compile, link, or package.
- **Load-time:** needed for the loader to load the program or module.
- **Run-time:** needed when executing a specific feature.
- **Optional:** needed only for a particular feature or environment.

A single component can belong to multiple groups at once. For example, a compression library can be a direct build-time dependency, dynamically loaded at startup, and invoked only when the application opens a specific file format.

## 3. A version is more than a single number

A library may carry several version identifiers:

| Identifier | Description |
|---|---|
| Product/release version | Release version published by the vendor |
| Package version | Package version within a distribution system |
| API version | Interface contract version used by callers |
| ABI version | Binary contract version between callers and the library |
| Protocol version | Data-exchange protocol version between components |
| Data/schema version | Structure version of stored or transmitted data |
| Build/revision identifier | Specific identifier of an artifact or build run |

These identifiers can evolve independently. For instance, a vendor may ship a patch release while keeping the API version unchanged; a package may bump its package version while preserving ABI compatibility; a service may keep its binary version while raising its protocol version.

### 3.1. A version number does not fully describe an artifact

Two artifacts with the exact same version string can still differ due to build flags, compilers, target architectures, feature configurations, distributor patches, or build provenance. When exact reproducibility is required, record checksums, build identifiers, download sources, and artifact metadata.

### 3.2. A version range is a constraint, not a resolution result

A declaration stating that a library requires a version at or above a given threshold describes the acceptable version set. A resolver must still select a concrete version based on the entire dependency graph, package sources, platform markers, and version-locking policies.

## 4. Common versioning conventions

Many projects use Semantic Versioning in the form MAJOR.MINOR.PATCH:

- **MAJOR:** incompatible changes under the project's versioning contract.
- **MINOR:** added functionality declared backward-compatible.
- **PATCH:** backward-compatible bug fixes within the same version line.

For example, version 3.4.2 can be interpreted as major 3, minor 4, patch 2 if the project genuinely follows this convention.

### 4.1. SemVer is a publisher commitment

SemVer is useful only when a project clearly defines its public API and applies the rules consistently. It does not automatically prove ABI, behavioral, schema, or all-dependency compatibility. A project can accidentally break compatibility in a patch release; a behavioral change can also cause failures even when function signatures remain unchanged.

### 4.2. Pre-release and build metadata

A version may carry labels like alpha, beta, preview, or release candidate. These usually indicate an artifact not yet considered a stable release. Build metadata can distinguish artifacts without altering precedence order under SemVer rules.

Do not automatically promote pre-release versions to production merely because they satisfy a string version comparison. Check resolver policies and the publisher's support status.

### 4.3. Not every system uses SemVer

Some vendors use calendar years, build numbers, long-term support branches, ABI codes, or custom schemes. Never compare version strings lexicographically; for instance, version 2.10 is not smaller than 2.9 simply because the string characters differ. Always use the release system's comparison rules.

## 5. API compatibility and ABI compatibility

An **API (Application Programming Interface)** is the source-level or logical interface contract: function names, parameters, types, return types, semantics, and error conditions.

An **ABI (Application Binary Interface)** is the binary-level contract: parameter passing, struct layout, symbol names, calling conventions, return conventions, alignment, exception/unwind metadata, and linking/loading details.

A program may recompile cleanly against a new API while an existing binary fails to load the new library if the ABI changed. Conversely, the ABI may remain intact while function semantics shift, causing the program to misbehave.

### 5.1. Example of an API change

Suppose an older version exposes:

~~~text
result = parse(input, options)
~~~

The new version renames parameters, changes the type of options, or changes how errors are returned. Callers may need code edits and recompilation. This is an API change, even though the library still parses data.

### 5.2. Example of an ABI change

A library alters the layout of a struct passed directly between caller and library, changes calling conventions, or removes a symbol expected by an older binary. Existing binaries may fail to link or run properly against the new library.

### 5.3. API/ABI do not cover all compatibility aspects

Even when both API and ABI are compatible, a library can change timeouts, callback ordering, retry policies, default values, Unicode handling, synchronization rules, or error contents. These are behavioral changes and can break application assumptions.

## 6. Dimensions of compatibility

When replacing a library, evaluate multiple dimensions separately:

| Compatibility dimension | Question to answer |
|---|---|
| Source compatibility | Does existing source code build against the new interface? |
| Binary compatibility | Can existing binaries link/load and call the ABI properly? |
| Behavioral compatibility | Do results, ordering, errors, timeouts, and side effects stay valid? |
| Data compatibility | Can old data be read, and can old consumers understand new data? |
| Protocol compatibility | Can components running different versions communicate? |
| Runtime compatibility | Do the runtime, loader, and base libraries support the artifact? |
| Platform compatibility | Do OS, architecture, CPU features, and system ABI match? |
| Operational compatibility | Do configuration, logging, metrics, resource limits, and deployment fit? |

### 6.1. Backward and forward compatibility

Backward compatibility generally describes a newer version continuing to support callers or data from an older version. Forward compatibility generally describes an older version being able to work with callers or data from a newer version within a defined scope.

Both concepts always require specifying what is being compared. A library may be backward-compatible at the API level yet not forward-compatible for data schemas; a protocol may let a new client talk to an old server only if the client avoids new features.

### 6.2. Compatible does not mean identical in every behavior

A newer version may fix bugs or change previously unspecified behavior. Yet an application might inadvertently rely on that behavior. When evaluating a replacement, distinguish documented contracts from incidental behavior observed in the current system.

## 7. Dependency graphs and version conflicts

An application may directly depend on libraries A and B. A requires C version 2, while B requires C version 3. This is a transitive dependency conflict.

~~~mermaid
flowchart TD
    App[Application] --> A[Library A]
    App --> B[Library B]
    A --> C2[C version 2]
    B --> C3[C version 3]
~~~

Not every runtime permits two versions of the same library to coexist in a single process. Some systems allow side-by-side loading when names, namespaces, symbols, or isolation differ; others pick one version or suffer symbol collisions.

### 7.1. Dependency graph

A dependency graph describes components and requirement edges between them. A resolver must find a version set satisfying simultaneous constraints, including:

- Version ranges of every dependency.
- Minimum runtime or platform versions.
- CPU architecture and binary type.
- Package sources, repositories, and trust policies.
- Mutual exclusions or compatibility rules across packages.
- Feature constraints and optional components.

### 7.2. Dependency hell

Dependency hell is the condition where finding a set of versions that can build, load, and run together becomes difficult. Causes include conflicting ranges, under-declared dependencies, altered package artifacts, duplicate symbols, ABI incompatibilities, or components requiring different runtime versions.

### 7.3. A dependency may be loaded at different times

The build system may use one version to compile, the linker select one ABI, the loader locate a binary at startup, and a plugin loader load another library when running a feature. Hence, inspecting a build-time dependency graph does not guarantee an accurate picture of every module loaded at runtime.

## 8. Version constraints and dependency resolution

Dependency declarations may specify exact versions, version ranges, wildcards, branches, features, or platform markers. Exact syntax varies by package manager.

Common strategies:

- **Exact pin:** requires one specific version.
- **Range:** accepts a version interval.
- **Floating/latest:** resolver picks the newest matching version at resolution time.
- **Feature selection:** pulls only the required feature subsets.
- **Platform condition:** applies the dependency only on a given OS, architecture, or environment.

### 8.1. Exact pin

Pinning a specific version makes builds easier to reproduce, yet requires scheduled update workflows to receive security patches and bug fixes. Pinning an old version indefinitely turns into maintenance risk.

### 8.2. Version range

Ranges are more flexible and can pick up compatible patches or features. However, the same declaration can resolve to different versions at two different times unless the resolution result is locked.

### 8.3. Resolvers cannot infer semantics

A resolver can verify that declared ranges do not conflict and packages are installable. It does not inherently know whether two libraries share global state, match ABIs, read the same schema, or behave identically. Those require reliable metadata and application-level testing.

## 9. Lockfiles, artifact identity, and reproducible builds

A lockfile or dependency lock record stores the dependency resolution output: specific versions, package sources, and sometimes checksums or artifact metadata. The goal is for separate builds to use the exact same verified dependency set.

A reproducible build additionally requires controlling:

- Compiler, linker, runtime, and build tool versions.
- Target OS, architecture, ABI, and feature flags.
- Package sources and verification rules.
- Artifact checksums or signatures.
- Environment variables and build-affecting configuration.
- Code-generation scripts or time-dependent generation steps.

### 9.1. A lockfile does not guarantee the runtime loads the right binary

A lockfile locks dependencies at the build/package level. At deploy time, the loader can still pick a different shared library via search paths, system directories, environment settings, or plugin directories. Always verify which artifact is actually loaded in the execution environment.

### 9.2. Do not edit lockfiles manually without understanding the resolver

Changing a version line in a lockfile can break metadata, checksums, or dependency relationships computed by the resolver. Use the package manager to update dependencies and review the diff across the entire graph.

### 9.3. Reproducibility and freshness must be balanced

Reproducible builds yield identical outputs from identical inputs; updating dependencies brings bug fixes and security patches. A healthy workflow keeps lockfiles stable per release while scheduling periodic reviews, upgrades, and re-releases.

## 10. Runtime, operating system, and architectural constraints

A library depends on more than its own version number. An artifact may be built for a specific set of conditions:

- Operating system and minimum platform API level.
- CPU architecture, instruction set, and word size.
- System ABI and calling conventions.
- Required runtime or system libraries.
- Binary type, object format, and library format.
- Supported feature flags, drivers, or devices.

A library built for another architecture or ABI may be rejected by the loader even if its name and version match. A library requiring a newer runtime may fail to load or miss symbols in an older environment.

### 10.1. Architecture and CPU features

A binary may require instruction sets or extensions unsupported by the target CPU. Some packages publish multiple binary variants for different architectures or CPU tiers. Select the target-appropriate artifact and verify CPU features before running corresponding code paths.

### 10.2. Runtime baseline

A library may require a minimum runtime version, API set, or specific memory-management model. Upgrading a library can force upgrading the application's entire runtime. Treat such baseline shifts as separate migrations.

### 10.3. System libraries and drivers

A dependency may rely on system libraries, drivers, firmware, or background services. Package managers may not manage those components. Inspect the actual target environment to catch missing external dependencies.

## 11. Static libraries and dynamic/shared libraries

There are two common ways to supply library code to a program:

| Linking method | Combination time | Key characteristics |
|---|---|---|
| Static linking | Library code is incorporated into the binary during linking | Artifact is more self-contained regarding runtime library lookup, yet requires rebuilding to receive updates |
| Dynamic/shared linking | Binary references a library loaded by the loader at runtime | Can share one copy across multiple programs and update independently, yet depends on runtime lookup and ABI compatibility at load time |

### 11.1. Static linking does not eliminate all dependencies

A statically linked binary can still depend on system runtimes, loaders, kernel interfaces, drivers, or dynamically loaded components elsewhere. Moreover, patching a statically linked library generally requires rebuilding and re-releasing the binary.

### 11.2. Dynamic linking creates load-time constraints

The loader must locate the right library and symbols. If the library is missing, wrong architecture, wrong ABI, or missing secondary dependencies, the program may fail to start. If the loader resolves the wrong same-named copy that is incompatible, failures may surface later when invoking symbols.

### 11.3. Side-by-side versioning

Some environments allow installing multiple library versions side by side using distinct filenames, directories, namespaces, or manifests. This lets older and newer applications coexist, yet requires clear search-path and identity management to prevent misloading.

### 11.4. Symbol collisions and global state

Two libraries can export colliding symbol names or maintain singletons/global state expected by callers to be unique. Loading two versions into one process can trigger unexpected symbol resolution, two runtime instances managing separate resources, or objects allocated by one allocator and freed by another.

## 12. Replacing a library: same purpose does not mean same contract

Replacing library A with library B can cut costs, change licenses, improve performance, or retire a legacy dependency. However, two libraries serving the same purpose do not necessarily share APIs, ABIs, semantics, or resource models.

Before replacing, determine:

- Which capabilities are actually used?
- Which contracts are public and which are merely implementation details?
- Which data or formats are persisted long-term?
- Who owns buffers, objects, handles, and callbacks?
- How are errors, timeouts, retries, and cancellations represented?
- Are there dependencies on call ordering, thread affinity, or global state?
- Does the new library meet license, security, and platform requirements?

### 12.1. Compatibility adapters

An adapter can preserve the interface the application currently calls while translating calls to the new library. Adapters help when API differences are small or cleanly mappable.

Adapters do not automatically resolve semantic differences. If the new library drops an old behavior, the adapter must define how to adapt behavior, raise an error, or retire that feature.

### 12.2. Data migration

If the library alters schemas, cache formats, indexes, or file formats, swapping the binary alone is insufficient. Prepare a data migration plan, verify backward readability of legacy data, handle data created during transition, and prepare a rollback plan.

### 12.3. Ownership and allocator boundaries

If an object or buffer is allocated by one library, it must be freed under the exact ownership contract. Never allocate an object with the old library's allocator and free it with the new library's allocator unless the ABI explicitly guarantees safety. The same rule applies to handles, callbacks, and resource cleanup.

## 13. Version migration strategy

A dependency change can be rolled out in stages:

~~~mermaid
flowchart TD
    A[Inventory current dependencies] --> B[Read release notes and compatibility contract]
    B --> C[Resolve graph and check platform]
    C --> D[Build and test with new version]
    D --> E[Run parallel / shadow / canary]
    E --> F{Do metrics and behavior meet targets?}
    F -->|Yes| G[Gradual rollout]
    G --> H[Monitor production]
    F -->|No| I[Rollback or disable feature]
    I --> J[Investigate and fix migration]
~~~

### 13.1. Inventory before upgrading

List direct and transitive dependencies, actually loaded versions, artifact sources, licenses, owners, and consumed capabilities. Prioritize end-of-life or vulnerable dependencies.

### 13.2. Read release notes and compatibility policy

Look for API/ABI changes, behavioral changes, schema changes, default shifts, deprecations, minimum runtime requirements, platform support, and migration notes. If the publisher does not state a compatibility contract, test more thoroughly and avoid inferring safety from version numbers.

### 13.3. Upgrade in small increments

If multiple dependencies change simultaneously, diagnosing failures becomes difficult. Upgrade in small batches, lock each step, and record dependency graph diffs to simplify analysis.

### 13.4. Canary and gradual rollout

A canary routes a fraction of traffic or a subset of workers onto the new version. Compare error rates, latency, resource consumption, crashes, output correctness, and business metrics against the baseline before expanding.

## 14. Compatibility testing before release

A library-replacement test suite should span multiple layers:

- **Build test:** do compilation and linking succeed with the new dependency?
- **Load test:** does the loader find and load the right artifact, symbols, and secondary dependencies?
- **API/ABI test:** do the interface and binary contract satisfy requirements?
- **Behavior test:** do representative inputs produce expected outputs, errors, and side effects?
- **Data compatibility test:** do legacy data, new data, and migration paths work?
- **Integration test:** do dependencies coordinate properly within the real application?
- **Performance test:** do latency, throughput, CPU, memory, and I/O shift unexpectedly?
- **Failure test:** are timeouts, cancellations, resource exhaustion, and dependency errors handled properly?

### 14.1. Compatibility matrix

Testing in a single environment can overlook platform differences. Build a matrix across:

| Axis | Variants to consider |
|---|---|
| OS | Supported operating system versions |
| Architecture | CPU architectures and feature levels |
| Runtime | Runtime and system library versions |
| Deployment | Container, VM, bare metal, or embedded device |
| Dependency set | Direct and transitive library combinations |
| Data state | New data, legacy data, and post-migration data |

You do not necessarily need to test every combination if the space is huge. Pick representative combinations, support boundaries, and highest-risk environments.

### 14.2. Contract tests and golden tests

Contract tests verify that the new library still satisfies behaviors callers rely on. Golden tests compare outputs against verified reference datasets. Review and update golden outputs intentionally when changes are expected; never blindly accept diffs just to turn tests green.

### 14.3. Test binaries and loaders in the deploy environment

Run packaged artifacts in an image or host resembling production. Check search paths, environment variables, symbol resolution, permissions, base libraries, and lazily loaded modules/plugins. A test passing on a build machine may succeed thanks to preinstalled libraries while the deployed artifact lacks a dependency.

## 15. Security and the library supply chain

Dependencies form part of the attack surface. Each library can introduce executable code, parsers, protocol handlers, build scripts, or deployment tooling. Risks stem not only from code bugs but also from package sources and distribution pipelines.

Points to check:

- Download source and publisher identity.
- Artifact checksums or signatures.
- Vulnerability history and support window.
- Transitive dependencies and unmaintained packages.
- Install scripts, build hooks, and code executed during build time.
- Licenses and distribution obligations.
- Privileges granted to the library at runtime.

### 15.1. Newer versions may include security patches

Do not postpone all upgrades solely to preserve build stability. Evaluate severity, exploitability, usage scope, and patched versions. Critical vulnerabilities may require out-of-band updates while still running essential compatibility checks.

### 15.2. Version pinning alone is insufficient to authenticate artifacts

A version tag can point to different artifacts if a repository or release pipeline is altered. Checksums, signatures, and trusted sources verify actual contents. Lockfiles should record sources and hashes whenever the ecosystem supports it.

### 15.3. Track end-of-life

End-of-life libraries may stop receiving patches or lose compatibility with newer runtimes/OSes. Assign owners and establish upgrade, replacement, or isolation plans; avoid leaving unowned dependencies in place indefinitely.

## 16. Rollback and reverting to an older version

Rollback is safe only if the older version can still run against current data state and environment conditions.

Before deploying, determine:

- Are previous binaries/packages still stored and verified?
- Is the old dependency graph locked and reproducible?
- Can the old version read new data schemas?
- Have any one-way migrations run?
- Are configuration or protocol changes compatible with the older version?
- Can two versions run side by side during transition?

### 16.1. Expand-contract migration

For schema or protocol changes, use an expand-contract process:

1. Expand the schema to support both old and new formats.
2. Release consumers capable of reading both formats.
3. Switch producers to write the new format.
4. Verify no legacy consumers remain.
5. Remove support for the old format in a future release.

This creates a compatibility window during rollout. It does not fit every change and requires strict deployment ordering.

### 16.2. Binary rollback and data rollback are distinct

Reverting to an old binary does not automatically revert transformed data. If a migration breaks backward compatibility, maintain backups, reverse migrations, dual-read/dual-write, or a forward-fix plan. Test recovery procedures before relying on them in production.

### 16.3. Preserve the dependency set of each release

Archive artifacts, lockfiles, build metadata, and deployment configs for every release. This lets you rebuild or restore older releases without re-resolving ranges against current repository state.

## 17. Practical scenario: replacing a storage library

A service uses library A to read and write data files. The engineering team wants to switch to library B because A is end-of-life and B offers better performance. Both libraries expose read/write operations, yet differ in ABI, schema, and buffer management.

### 17.1. Checking the contract

First, the team inventories what the application truly uses: read/write functions, data types, error codes, timeouts, callbacks, buffer ownership, and handle closing. Comparing equivalent function names alone is insufficient.

### 17.2. Checking data

If B uses a new schema or file format, determine whether B can read files written by A. If not, plan a converter, dual-read, or dedicated migration phase. Also verify whether the older application version can read files written by B.

### 17.3. Checking runtime and deployment

The team verifies B's binaries match production's architecture, ABI, and runtime baseline. They check that the loader finds the right shared library, secondary dependencies are present, and the license permits the planned distribution model.

### 17.4. Testing and rollout

Build tests validate integration, contract tests validate behavior, data tests validate legacy files, and performance tests measure representative load. Next, a subset of workers runs B as a canary; metrics and outputs are compared against A prior to full rollout.

### 17.5. Rollback plan

Before release, the team retains A's artifacts, old lockfile, and deployment configs. If B writes data in a new format, rolling back the binary is safe only if A can read that data or a data recovery step exists. Otherwise, use expand-contract, backups, or forward-fix.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Newer versions are always compatible. | You must inspect API, ABI, behavior, data, and platform. |
| Same major version is always safe. | Meaningful only if the publisher follows the versioning contract. |
| Build success proves runtime compatibility. | Loader, ABI, secondary dependencies, and deploy environments can still fail. |
| Same library name means same artifact. | Verify provenance, checksum, build identity, and target. |
| Direct dependencies are all dependencies. | Transitive dependencies can introduce conflicts or vulnerabilities. |
| Lockfiles guarantee production loads the right binary. | Loaders can resolve another library via search paths or environment settings. |
| Static linking leaves no dependencies. | Runtimes, kernel, drivers, and other dynamic components may still be required. |
| Dynamic linking always allows independent library swaps. | ABIs, symbols, global state, and search paths can constrain callers. |
| Adapters automatically make two libraries compatible. | Adapters can only map differences with well-defined semantics. |
| Rolling back the binary is enough. | Data, schemas, protocols, and side effects must also remain backward-compatible. |
| Version pinning alone guarantees security. | Authenticate artifacts, monitor vulnerabilities, and track end-of-life. |
| Canary only needs to verify the app starts up. | Compare outputs, errors, latency, resource use, and business metrics. |

## 19. Library version and replacement checklist

Before upgrading or replacing a dependency, ask:

1. Which features does the library provide, and which does the application actually use?
2. Are release, package, API, ABI, protocol, and schema versions clearly distinguished?
3. Does the publisher use SemVer or a custom versioning scheme?
4. Do release notes list breaking changes, deprecations, or migration steps?
5. Are there changes to API, ABI, behavior, defaults, error handling, or threading model?
6. Are there changes to schemas, file formats, or protocols?
7. What makes up the direct and transitive dependency graph?
8. Do version ranges conflict or yield differing resolution results?
9. Does the lockfile lock exact versions, sources, and checksums?
10. Does the artifact match OS, architecture, ABI, CPU features, and runtime baseline?
11. Have static/dynamic linking or loader search paths changed?
12. Are there symbol collisions, global state, or allocator boundaries?
13. Have the license and artifact provenance been verified?
14. Is the library still supported and patched for known vulnerabilities?
15. Have build, load, contract, integration, data, and performance tests run?
16. Has testing covered the deploy environment and supported platforms?
17. Does the canary have clear metrics and halt thresholds?
18. Can the older version read data if a rollback occurs?
19. Are artifacts, lockfiles, and configs from the previous release preserved?
20. Who is responsible for tracking the dependency and scheduling the next upgrade?

## 20. Applied exercises

### Exercise 1 — Distinguish version identifiers

A library ships a new package version while keeping the same API version. List the checks needed before concluding that existing binaries can use the new package.

### Exercise 2 — Reading SemVer

A project claims SemVer compliance and releases a new minor version. Explain which changes are expected to remain backward-compatible and why behavioral testing is still required.

### Exercise 3 — Transitive dependency conflict

Application A needs library B, which needs C version 2; library D is also used by A and needs C version 3. Analyze the ways a resolver or runtime architecture can resolve the conflict.

### Exercise 4 — API or ABI?

A library release alters the layout of a struct passed directly across the binary boundary while keeping function names unchanged. Explain why the API may appear identical while the ABI has been broken.

### Exercise 5 — Lockfiles and loaders

A CI build uses a lockfile and passes, yet production reports missing symbols at startup. List possible causes related to the loader, search paths, artifacts, and runtime baseline.

### Exercise 6 — Static vs. dynamic

A product needs frequent security library updates yet must also run across machines with diverse environments. Compare static linking and dynamic linking in terms of deployment, updates, and ABI control.

### Exercise 7 — Replacing a storage library

The new library has a similar API yet uses a different file format. Propose an adapter or data migration approach and specify the conditions for the old version to read new data after a rollback.

### Exercise 8 — Rollout planning

Design a canary upgrade plan for a library. Specify tests, metrics, halt thresholds, artifacts to preserve, and how to handle a bug appearing on only one CPU architecture.

## 21. Conclusion

Library versioning is part of the contract between software components. When upgrading or replacing a dependency, evaluate API, ABI, behavior, data, protocols, dependency graphs, and runtime/platform constraints. Version numbers or isolated build results do not prove compatibility.

A safe workflow inventories dependencies, verifies artifacts, locks build inputs, tests in deployment-like environments, rolls out with observability, and prepares rollback paths. In particular, binary rollback is meaningful only when data and protocols remain compatible or a recovery plan exists. Sound dependency governance lets a system absorb patches and improvements while preserving reproducibility, operability, and recoverability.
