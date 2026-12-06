# Deployment Packages

## Packaging Dependencies and Verifying Runtime Compatibility

A reliable deployment package must carry all components the application needs to start and run in the target environment, while remaining compatible with the operating system, CPU architecture, and runtime there. If a library is missing, the wrong runtime version is used, or the application relies on something present only on the build machine, the build may succeed yet fail at deployment time.

Packaging dependencies is the process of identifying, managing, and including required libraries in an artifact in a reproducible manner. Verifying runtime compatibility is the process of confirming the artifact can be installed, started, and executed in the target environment under declared versions and constraints. These two activities are directly coupled: package contents determine what the environment must supply, while the environment determines whether the package can run.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, artifacts are treated as deterministic inputs to deployment. Therefore, teams need to know what an artifact contains, which tools and versions built it, what its runtime requirements are, and whether it has been verified on a compatible environment.

### 1. Distinguishing Application Code, Dependencies, and the Runtime Environment

An application typically consists of code owned by the development team alongside many externally provided components. These can be grouped into the following categories:

- **Application code:** source code, static assets, templates, default configuration files, and components directly developed by the project.
- **Direct dependencies:** libraries or packages called directly by application code, such as an HTTP library, JSON parser, or database driver.
- **Transitive dependencies:** packages required by another dependency. The application may not call these packages directly, yet still needs them to function.
- **Runtime dependencies:** components required when the application starts or processes requests, such as runtime libraries, drivers, frameworks, or native libraries.
- **Build and test dependencies:** compilers, build tools, test frameworks, linters, code generators, and tools needed only inside the pipeline.
- **Execution platform:** operating system, CPU architecture, language runtime, ABI, system libraries, environment variables, and external services the application must access.

Not every dependency must be bundled inside the artifact. A library may be packaged with the application, installed in the base image, or provided by the platform. What matters is defining clearly which components live inside the artifact and which are environmental requirements. If that boundary is blurry, the application may inadvertently rely on packages preinstalled on a developer's machine.

For example, a Java application can bundle Java libraries into an uber/standalone JAR while still needing a compatible JVM. A Node.js application can package code and modules in a deployment directory while still needing the right Node.js version. A Python application can be packaged as a wheel or run in a container, yet compiled extensions still depend on the Python ABI, architecture, and corresponding system libraries.

### 2. Identifying the Exact Set of Required Dependencies

An initial dependency list usually shows only direct packages. Package managers resolve additional transitive dependencies based on metadata and version rules. This complete set is called the dependency closure: every package needed to install or run the application for a given configuration.

An illustrative dependency tree:

~~~text
orders-api
├── web-framework
│   ├── http-core
│   └── json-parser
├── database-client
│   └── connection-pool
└── telemetry-sdk
    ├── metrics-api
    └── tracing-api
~~~

When the `web-framework` package changes versions, its transitive dependencies can change as well. Inspecting only direct dependencies risks missing newly added libraries, removed packages, or a transitive version with a security flaw.

Categorize dependencies by purpose:

| Dependency type | Examples | Needed in production? |
|---|---|---|
| Runtime | Frameworks, request-handling libraries, database drivers | Yes, if required by the application at runtime |
| Build | Compilers, bundlers, code generators | Usually not needed after the artifact is produced |
| Test | Unit test frameworks, mock servers, test fixtures | Should not be included in runtime packages without clear justification |
| Development | Linters, formatters, local dev tools | No |
| Optional/feature-specific | SDKs used only when a feature is enabled | Only when that feature is deployed |
| Platform-specific | Native extensions for Linux x86-64 or OS-specific libraries | Depends on target platform |

Categorizing reduces artifact size, shrinks attack surface, and avoids installing unnecessary tools in production. However, never strip a package merely because it is not directly imported: transitive dependencies or dynamically loaded modules may still be required at runtime.

For optional dependencies, inspect actual feature configuration. If production enables a feature using a dedicated SDK, that SDK must be installed and tested. A test run covering only default features may fail to catch a missing optional package.

### 3. Managing Versions and Locking Dependencies

Declaring dependency versions typically serves two distinct purposes:

- **Version constraints** specify which versions are permitted, such as a compatible version range.
- **Lockfiles** record the exact resolved set of versions, including transitive dependencies and information needed to reproduce installation.

Overly broad constraints can cause two builds at different times to receive different dependencies. Overly tight constraints can make applying patches difficult. Lockfiles govern dependency resolution outcomes and should be committed to source control for ecosystems that support them.

Examples of common dependency management files:

| Ecosystem | Dependency declaration | Common lockfiles or locking mechanisms |
|---|---|---|
| Node.js | `package.json` | `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml` |
| Python | `pyproject.toml`, requirements files | Lockfiles generated by environment tools; hashes can lock artifacts |
| Java | `pom.xml`, `build.gradle`, or `build.gradle.kts` | Dependency locking or version catalogs per build tool |
| .NET | `.csproj` project files | `packages.lock.json` when package locking is enabled |

Filenames and locking capabilities vary by tool, version, and project configuration. Never assume simply having a dependency manifest makes installations immutable.

A controlled build workflow should:

1. Declare constraints deliberately and update dependencies via reviewed changes.
2. Generate or update lockfiles using official ecosystem tools.
3. Use lockfile-enforcing install modes in CI, such as frozen or locked modes.
4. Verify package hashes or checksums where supported by the ecosystem.
5. Inspect changes in the dependency tree, licenses, and security advisories before accepting updates.

Lockfiles help reproduce dependency sets, yet do not by themselves make the entire build reproducible. Compilers, build images, environment variables, package registries, and externally fetched files must also be controlled.

### 4. Packaging Dependencies into Artifacts

There are several ways to deliver dependencies to the runtime environment. Choice depends on language, platform, and how the team operates the application.

| Packaging method | Mechanism | Advantages | Considerations |
|---|---|---|---|
| Standalone bundle or archive | Combines application code and part or all libraries into one package | Easy delivery, reduces package installation steps on target hosts | System runtimes and native libraries may still be external requirements |
| Package with dependencies | Distributes application alongside metadata and dependency list | Leverages package managers, supports independent component updates | Requires registries, access permissions, and consistent install workflows |
| Container image | Bundles application, user-space libraries, and required runtime into an image | Consistent user-space environment across runtimes | Still depends on host kernel, architecture, and container runtime |
| Thin package | Packages only application code, pulling dependencies from runtime or platform | Small package and leverages managed components | Must explicitly declare runtime, version, and external dependencies |

**Standalone bundles** can be fat JARs containing dependencies, bundled JavaScript apps, or Python packages installed into a deployment folder. This approach reduces dependence on package manager state on target hosts. However, a standalone JAR still needs a JVM; a JavaScript bundle still needs a runtime unless compiled into another executable form.

**Packages with dependencies** suit cases where installation environments have registry access and use the same package manager. Use trusted repositories, restrict package sources, and pin exact versions. Installing dependencies during production startup risks startup failure if a registry is temporarily unreachable; finish installations during build or image creation.

**Container images** encapsulate most user-space dependencies inside the image. They do not carry their own kernel, as containers share the host kernel. Consequently, Linux images still require a host capable of running compatible Linux containers, and native binaries must match the environment's architecture and ABI.

**Thin packages** rely on components supplied by the environment. This makes sense when the platform guarantees runtimes and dependencies under explicit contracts. If runtime versions shift unexpectedly, thin packages may behave differently or fail to start.

Whichever approach is chosen, the artifact requires a clear identifier, controlled content, and a deployment workflow that never silently downloads unrecorded dependencies.

### 5. Runtime and Operating System Compatibility

An artifact runs only when every external component it needs is compatible. Compatibility verification must examine multiple layers, not just language version.

**Runtime and language version.** An application may require a minimum version or specific range of Node.js, Python, Java, .NET, or another runtime. A version change can remove old APIs, alter default behavior, or change memory management.

**Operating system and system libraries.** Binaries may need libraries like OpenSSL, ICU, libstdc++, or a certain libc version. Building on a newer Linux distribution and running on an older one can fail due to missing symbols or ABIs. Likewise, Windows packages cannot run by default on Linux.

**CPU architecture.** Native artifacts are typically built separately for `x86_64`, `aarch64`, or other architectures. A multi-architecture image must contain manifests and images for each platform. Do not assume an image runs on every machine simply because it sits in a registry.

**ABI and binary interface.** The ABI dictates how binaries interact with runtimes and libraries at a low level, including calling conventions, symbols, and data layouts. Native extensions may build fine yet fail to load if the runtime or system library ABI in the target environment differs from the build environment.

**Resources and execution limits.** An application can be binary-compatible yet still fail to run stably if it needs more memory, CPU, file descriptors, or startup time than platform limits provide.

A compatibility matrix should document at least:

| Component | What to record | Example |
|---|---|---|
| Operating system | OS family and base version | Linux distribution and tested version |
| Architecture | CPU architecture of the artifact | `x86_64`, `arm64` |
| Runtime | Name, version, and supported range | Node.js 22.x or Java 21 |
| ABI/native library | Required ABI and system library versions | Minimum glibc, OpenSSL ABI |
| Package manager | Tool and version used to install dependencies | npm, pip, Maven, NuGet |
| Deployment platform | Environment type and service limits | Linux container, managed app runtime |

### 6. Ecosystem-Specific Compatibility Considerations

Ecosystems carry their own compatibility rules. Deployment teams should understand these nuances when creating artifacts.

**Java and JVM.** A JAR can bundle bytecode and Java libraries, yet requires a compatible JVM. The JDK version used to compile may differ from the JRE/JVM running in production; set bytecode target compatibility to match the destination runtime and check APIs used by the application. If using JNI or native libraries, also verify the OS, architecture, and ABI of those libraries. A self-contained dependency JAR does not guarantee execution on every JVM version.

**Node.js.** Packages can contain pure JavaScript or native addons. Native addons generally depend on the Node.js ABI or Node-API, OS, and architecture. Installing packages on Windows and copying `node_modules` to Linux can leave incompatible Windows native binaries. Install/build dependencies in an environment matching the runtime target, or use a controlled cross-platform build workflow.

**Python.** Wheels can be pure Python or binary wheels tagged by Python version, ABI, and platform. Without a matching wheel, pip may have to compile from source, requiring a compiler and header libraries. A wheel built for one ABI or architecture does not work elsewhere by default. Verify wheel tags, Python versions, and native libraries.

**.NET.** Applications can run framework-dependent, needing a matching .NET runtime on the destination host, or self-contained, bundling the required runtime for a specific runtime identifier (RID). Self-contained builds still depend on the matching OS and architecture; there is no single universal package for every platform.

These examples show that "packaged" and "environment-independent" are distinct concepts. An artifact may contain every language package yet still require a specific runtime, ABI, or system library.

### 7. Workflow for Creating Reproducible Artifacts

A reproducible build requires controlling inputs and tools so the same revision produces predictable output. In practice, byte-for-byte reproducibility can be challenging if tools embed timestamps or variable metadata, yet sources of non-determinism should still be minimized.

Recommended workflow:

1. **Pin source revision:** record the exact commit or revision used to create the artifact.
2. **Select build environment:** use a versioned build image or runner; record OS, architecture, and toolchain.
3. **Lock dependencies:** install strictly from lockfiles and verify package origins.
4. **Build in a clean environment:** never rely on manually installed packages or uncontrolled caches on personal machines.
5. **Run verification:** unit tests, appropriate integration tests, runtime compatibility checks, and post-packaging artifact inspection.
6. **Generate metadata:** record application version, commit, build time, toolchain, runtime target, and dependency identifiers.
7. **Store immutable artifact:** publish to a registry/repository with version and digest; never overwrite released artifacts.
8. **Promote the same artifact:** move the exact tested artifact to staging and production, swapping only environment configuration.

General flow:

~~~mermaid
flowchart TD
    A["Source revision"] --> B["Versioned build environment"]
    B --> C["Install dependencies from lockfile"]
    C --> D["Build and package"]
    D --> E["Verify dependencies and runtime target"]
    E --> F{"All checks pass?"}
    F -->|No| G["Fix source, dependencies, or build config"]
    G --> B
    F -->|Yes| H["Generate metadata, SBOM, and digest"]
    H --> I["Store immutable artifact"]
    I --> J["Promote across environments"]
~~~

Caching can accelerate builds, yet should never become an opaque input source. Caches must be partitioned by toolchain, platform, and lockfile or appropriate checksum. On cache misses, pipelines must be able to rebuild cleanly from declared sources.

### 8. Verifying Compatibility Before Deployment

Compatibility verification should occur across multiple stages. Early checks catch issues cheaply; checks on production-like environments prove the artifact genuinely runs under target conditions.

| Stage | Checks | Errors detectable |
|---|---|---|
| Dependency resolution | Dependency closure, conflicts, version constraints, and lockfile | Version conflicts, missing packages, or unresolvable constraints |
| Build | Compiler, toolchain, ABI, and target platform | Missing APIs, binaries built for wrong architecture |
| Artifact inspection | Archive contents, entry point, executable permissions, package metadata | Missing files, wrong paths, missing runtime dependencies |
| Security checks | Package vulnerabilities, licenses, download origins, and leaked secrets | Dependencies with CVEs, non-compliant licenses, exposed credentials |
| Testing in target environment | Installation, startup, health checks, and integration tests | Incompatible runtime, missing system libraries, or misconfiguration |
| Post-deployment smoke tests | Critical business flows and operational metrics | Artifact starts successfully yet fails to handle live requests properly |

Test on actively supported combinations rather than attempting every theoretical permutation. If production runs Linux x86-64 with Java 21, the pipeline needs at least one matching job. If a product ships for both Linux ARM64 and x86-64, test each architecture or validate the multi-architecture manifest and its per-platform images.

Compatibility testing does not end with a successful install command. A package can install cleanly yet still fail when loading optional modules, opening TLS connections, invoking native extensions, or handling a real request.

### 9. Controlling Artifact Content and Origin

Because an artifact is a direct deployment input, its content and provenance must be traceable and verifiable. An artifact should carry minimum metadata:

- Application name and release version.
- Source revision or commit that built the artifact.
- Build run or pipeline identifier.
- Compiler, build tool, runtime, and build image versions.
- List of direct and transitive dependencies or an SBOM.
- Target OS/architecture and runtime requirements.
- Artifact digest/checksum.
- Test results, scan outcomes, and relevant approvals.

**SBOM (Software Bill of Materials)** describes the software components contained in an artifact. SBOMs help teams determine whether an application uses an affected package when a new vulnerability is disclosed. SBOMs should be generated from the final artifact itself or from a build process capable of proving its relationship to the artifact.

**Provenance** records which source, toolchain, and workflow built the artifact. Combined with digital signatures or equivalent verification mechanisms, provenance lets deployers verify that an artifact came from a trusted pipeline and remained unaltered after publishing.

**Checksums and digests** verify file or image integrity. Tags like `latest` or `stable` can point to different content over time; digests identify exact content. For production deployments, save the verified digest and reuse that digest during promotion.

Do not treat filenames or tags as sufficient proof of origin. Two files with the same name can hold different bytes; artifacts pulled from untrusted registries can be swapped. Publish permissions, read permissions, and signing/verification workflows must be governed.

### 10. Practical Example: Packaging a Node.js Application

Suppose the `orders-api` service uses Node.js and relies on a native dependency for image processing. Developers work on Windows, while production runs Linux x86-64.

If the team installs dependencies on Windows and copies the entire `node_modules` directory to production, the native addon may be a Windows binary and fail to load on Linux. The JavaScript code may be identical, yet the binary component inside the package is incompatible.

A better workflow is:

1. Commit package manifests and lockfiles to the repository.
2. Run the pipeline inside a Linux x86-64 build image with the designated Node.js version.
3. Install dependencies from the lockfile in CI mode, without resolving new versions.
4. Build the application and run unit/integration tests on the target Linux environment.
5. Package the application or build a container image from the chosen base image.
6. Scan dependencies, inspect image contents, and generate an SBOM.
7. Publish the image, record its digest, and deploy that exact digest to staging and production.
8. Post-deployment, check health endpoints and an actual image-processing workflow with test data.

This example also shows why building and installing dependencies should closely match the target environment. If production uses ARM64, the pipeline must build and test an ARM64 artifact or produce a multi-architecture image with complete matching manifests and contents.

### 11. Common Packaging and Compatibility Errors

**Missing transitive dependencies.** A direct package is declared, yet a child package is omitted from the artifact. The application may fail only when invoking a rarely used feature. Inspect the full dependency closure and run tests covering critical paths.

**Using different dependencies across builds.** Pipelines install using loose constraints without lockfiles, causing new builds to pick up different package versions. Lock dependencies, use lockfile-enforcing install commands, and review updates.

**Building on a different platform than runtime.** Native extensions or binaries link against system libraries on the build host. Build in a compatible environment or use artifacts built specifically for the target.

**Confusing build runtime with production runtime.** Build tools run under a newer JDK, yet generated bytecode or APIs fail on production JVMs; similarly, apps use APIs available only in newer Node.js or Python releases. Explicitly declare target compatibility and test on the real runtime.

**Packaging unnecessary dev tools.** Test frameworks, compilers, or credentials end up inside production images. Separate build dependencies from runtime dependencies and use multi-stage builds where container workflows support them.

**Relying on preinstalled local packages.** The app works on a developer's machine due to a manually installed library missing in production. Build in clean environments and declare all external dependencies explicitly.

**Using mutable tags.** Pipelines test an image tag, yet production pulls the tag after content was replaced. Deploy by digest or an equivalent immutable identifier.

**Neglecting data or protocol compatibility.** Binaries may start fine while newer library versions alter serialization, TLS, or connection protocols. Run integration tests against backing services and representative data.

### 12. Checklist Before Handing Off an Artifact

Before marking an artifact ready for deployment, confirm:

- [ ] Source revision, application version, and build run are recorded.
- [ ] Direct, transitive, runtime, build, and optional dependencies are categorized.
- [ ] Lockfile is up to date and the pipeline installs dependencies strictly from the lockfile.
- [ ] Package sources, hashes, or checksums are verified where supported.
- [ ] Artifact contains all required files, the right entry point, and proper execution permissions.
- [ ] Target runtime, OS, CPU architecture, and ABI are explicitly declared.
- [ ] Native libraries or extensions are built and verified on compatible targets.
- [ ] Builds and tests execute in clean environments closely matching production.
- [ ] Dependency scans, license reviews, and secret checks are complete.
- [ ] SBOM and metadata/provenance are generated when required by workflow.
- [ ] Artifact carries an immutable digest and is stored in a trusted registry/repository.
- [ ] The exact same tested artifact will be promoted across environments.

### Conclusion

Proper dependency packaging starts with understanding direct, transitive, runtime, and build/test-only dependencies. Artifacts must be built from lockfiles in controlled build environments, then verified against the target environment's runtime, OS, CPU architecture, and ABI. When stored alongside metadata, SBOM, provenance, and an immutable digest, teams can inspect package contents, verify origins, and deploy the exact tested version. This is the foundation for preventing "works on the build machine, fails in production" issues.
