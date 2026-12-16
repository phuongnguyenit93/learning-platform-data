# Managing Dependencies, Lockfiles, and Image Tags for Reproducibility

A test run is reproducible only when the team can rebuild the exact set of dependencies, build tools, and environments that produced the original result. Using the same commit yet resolving a different library version, running a different build plugin, or pulling a newer container image under the same tag can produce different behavior. When that happens, a test failing or passing differently on another machine is no longer a comparison under identical conditions.

Managing dependencies, lockfiles, and image tags turns external components into identifiable, verifiable, and recoverable inputs. Dependency manifests declare what a project needs; lockfiles record resolved versions; image digests pinpoint exact container contents. This information must accompany build metadata and test evidence so others can recreate the environment, investigate discrepancies, and run regression tests reliably.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, dependency version management is part of operating test suites and CI/CD. This lesson covers controlling direct and transitive dependencies, generating and reviewing lockfiles, pinning container images, standardizing toolchains, updating dependencies safely, and preserving sufficient evidence to reproduce test runs.

## 1. Why Do Dependency Versions Affect Test Results?

Tests do not verify only application source code. Outcomes also depend on runtime libraries, test frameworks, build plugins, drivers, databases, brokers, browsers, container images, and system tools.

A dependency update can alter:

- How data is parsed or serialized.
- Retry, timeout, or connection pooling rules.
- How frameworks discover and execute tests.
- Ordering or timing of asynchronous processing.
- How libraries handle timezones, locales, and encodings.
- TLS defaults, certificate validation, or cryptographic algorithms.
- Query planners, transaction isolation, or driver behavior.
- How build plugins compile and package artifacts.

For example, an integration test passes on a developer machine yet fails in CI because the two environments resolved different JDBC driver versions. Recording only the commit SHA without storing the resolved dependency graph leaves a crucial piece of context missing during investigation.

## 2. Distinguishing Manifests, Version Constraints, and Lockfiles

Three artifact types are frequently confused:

| Component | Role | Examples |
|---|---|---|
| Dependency manifest | Declares dependencies directly used by the project | `pom.xml`, `build.gradle`, `package.json` |
| Version constraint | Restricts versions eligible for resolution | exact version, range, version catalog constraint |
| Lockfile | Records concrete resolved versions, usually including transitive dependencies | `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, Gradle lock state, `uv.lock` |

Manifests answer which libraries the project requires. Constraints answer which versions are acceptable. Lockfiles record concrete resolution outcomes so subsequent installations reproduce the same dependency graph within the corresponding tool and package sources.

Not every ecosystem has lockfiles with the same format or semantics. Maven typically relies on declared versions, `dependencyManagement`/BOMs, and plugin control; Gradle has dependency locking and verification; npm, Yarn, and pnpm have their own lockfiles. Use the package manager's official mechanism rather than inventing a custom generic lock file.

## 3. Direct Dependencies vs. Transitive Dependencies

Direct dependencies are declared by the project. Transitive dependencies are pulled in by other dependencies.

Example:

~~~text
application
  └── http-client 5.2
       ├── codec-core 2.4
       └── logging-api 1.8
            └── logging-spi 1.3
~~~

The application may not declare `logging-spi` directly, yet `logging-api` requires it. If that transitive version changes, runtime behavior or compatibility can still change.

Therefore, pinning only direct dependency versions is insufficient for full reproducibility. Retain resolved graphs or lockfiles covering transitive dependencies, and understand which conflict resolution rules the package manager applied.

When upgrading a library, review changes across the entire dependency graph. Upgrading one direct dependency can introduce new transitive versions or remove an existing dependency.

## 4. Choosing a Version Constraint Strategy

How versions are declared impacts reproducibility and security update velocity.

| Strategy | Meaning | Remarks |
|---|---|---|
| Exact pin | Selects one specific version | Predictable, requires an active update process |
| Bounded range | Allows versions within a defined range | More flexible, yet resolution can drift without a lock |
| Floating/latest | Always fetches the latest matching version | Hard to reproduce; avoid in controlled builds |
| Snapshot/dynamic | Allows artifacts to change under the same version or selector | Risk of identical declarations yielding different contents |
| Version catalog/BOM | Centralized version management | Aids alignment, though resolved results still need locking where supported |

An exact pin alone does not guarantee artifact immutability if a repository allows overwriting coordinates/versions. Pair it with appropriate repository policies, checksums, or signature verification.

For builds and tests in release gates, avoid `latest`, dynamic versions, or snapshots that can change without source edits. If a project intentionally uses version ranges, lockfiles and resolved graphs must be updated, reviewed, and saved with runs.

## 5. Defining What Needs Locking

Application libraries are not the only factor affecting results. Consider these groups:

- Application runtime dependencies.
- Test frameworks and assertion libraries.
- Mocking, fixture, test data, and property-based testing libraries.
- Build plugins and compiler plugins.
- Code generators and annotation processors.
- Database drivers, broker clients, and external service SDKs.
- Browser drivers, browser images, and mobile emulator images.
- Docker base images and service containers.
- CLI tools, migration tools, and schema generators.
- Toolchains such as JDK, Node.js, Python, and package managers.

A test suite can use the exact application dependencies yet behave differently because a JUnit plugin, pytest plugin, or browser image changed. Locking must cover all tools genuinely participating in build and execution.

## 6. What Does a Lockfile Protect?

Lockfiles record dependency resolution results so future installs do not pick different versions within allowed constraints.

Lockfiles help to:

- Pin transitive dependencies.
- Keep identical dependency graphs between developer machines and CI.
- Clarify changes introduced by dependency updates.
- Support rolling back to a known graph.
- Recreate environments during regression investigations.
- Feed license, vulnerability, and SBOM checks.

Lockfiles do not automatically pin every environmental factor. They may not lock JDKs, OS packages, environment variables, container images, external service states, or test data. Manage those inputs separately.

Lockfiles are also tied to the package manager and its version. Using the wrong manager version can rewrite lockfiles, resolve differently, or ignore certain semantics.

## 7. Rules for Managing Lockfiles

A stable process typically follows these rules:

1. Commit lockfiles to source control when recommended by the ecosystem and project type.
2. Generate or update lockfiles using the project's standardized package manager.
3. Avoid hand-editing entries if the tool can regenerate them.
4. Review lockfiles alongside manifests in the same change.
5. Verify lockfiles match manifests with no unintended modifications.
6. Record the package manager version used to generate the lockfile.
7. Run installs in frozen/immutable/locked mode in CI.
8. Save resolved dependency graphs for runs requiring auditability.

Do not delete lockfiles just to fix a package install error. First determine whether the lockfile is stale, conflicted, or incompatible with the package manager. Deleting and re-resolving everything can shift numerous transitive dependencies simultaneously.

## 8. Generating and Reviewing Lockfiles in Pull Requests

A dependency update should produce an explainable diff. When reviewing:

- Which direct dependencies were upgraded, downgraded, or added?
- Which transitive dependencies changed as a result?
- Were any packages removed or replaced?
- Are there major version bumps or API compatibility changes?
- Do new packages introduce licenses or security advisories to review?
- Was the lockfile generated by the right package manager version?
- Did integrity hashes/checksums change?
- Which tests verify flows relying on those packages?

If a PR changes only one version in a manifest yet alters hundreds of lockfile entries, inspect the dependency graph to understand why. Conversely, if a manifest changes while the lockfile remains untouched when resolution should differ, check the package manager and install mode.

Do not resolve lockfile merge conflicts by accepting one side wholesale without re-resolving via the tool. After merging manifests, run the project's standard lock/update command and review the result.

## 9. npm Example: Using package-lock and npm ci

In npm projects, `package.json` declares direct dependencies and `package-lock.json` stores the concrete dependency tree. In CI, `npm ci` installs from the lockfile and requires the lockfile to match the manifest.

Example:

~~~json
{
  "name": "validation-service",
  "private": true,
  "scripts": {
    "test": "jest --ci"
  },
  "devDependencies": {
    "jest": "29.7.0",
    "supertest": "6.3.4"
  }
}
~~~

In the pipeline:

~~~bash
npm ci
npm test
~~~

Do not use `npm install` instead of `npm ci` in reproducibility verification jobs when the goal is installing exact locked dependencies. `npm ci` fails if `package.json` and `package-lock.json` are out of sync; that signals the lockfile must be updated in a reviewed change.

Certain install flags affect dependency tree structure, such as `legacy-peer-deps`. If the lockfile was generated with such flags, standardize and store them in project configuration so CI and developer machines use identical semantics.

Never delete `package-lock.json` on install errors. Check Node/npm versions, registries, optional dependencies, and platforms before deciding to regenerate the lockfile.

## 10. Gradle Example: Dependency Locking and Version Catalogs

Gradle can manage versions centrally with version catalogs and lock resolution results with dependency locking.

Version catalog example:

~~~toml
[versions]
junit = "5.10.2"
mockito = "5.11.0"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
mockito-core = { module = "org.mockito:mockito-core", version.ref = "mockito" }
~~~

Build script example:

~~~kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.mockito.core)
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

After enabling locking, resolve configurations to lock and write lock state using Gradle's supported workflow, such as running the appropriate task with the project's lock-writing options. In CI, enforce strict/locked mode compatible with the Gradle version and configuration to detect unlocked or mismatched dependency graphs.

Version catalogs manage centralized constraints and aliases; they do not replace lock state. Inspect both the catalog file and lockfile in pull requests.

## 11. Maven Example: dependencyManagement, BOMs, and Plugin Versions

Maven typically manages versions centrally using `dependencyManagement` or BOMs. Example:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.junit</groupId>
      <artifactId>junit-bom</artifactId>
      <version>5.10.2</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

BOMs help modules align on library versions designed to work together. However, BOMs do not replace recording the full resolved graph, Maven version, JDK, and plugin versions.

Declare explicit versions for critical build plugins rather than letting plugin resolution depend on defaults that shift across Maven versions or parent configurations. Maven Enforcer can enforce JDK/Maven requirements and dependency policy rules.

During investigations, `dependency:tree` exposes the dependency graph and which dependencies pull in transitive libraries. Save this output with runs when comparing environments.

## 12. Controlling Package Manager and Build Tool Versions

With the same lockfile, different package manager versions can interpret or update metadata differently. Standardize:

- Maven Wrapper or Gradle Wrapper for Java builds.
- Node version and package manager version for JavaScript.
- Python version and corresponding lock/install tools.
- Plugin versions and build extensions.
- Containerized build images or toolchain manifests.
- Distribution checksums when wrappers support verification.

Do not rely on pre-installed tool versions on runners because runner images can be updated independently. Pin toolchains in CI and record actual versions in build logs or metadata.

Wrappers also need protection: distribution URLs must be trusted and checksum verification enabled where supported. A pinned wrapper script downloading an unverified distribution can still receive altered contents from a compromised source.

## 13. Dependency Verification via Checksums and Signatures

Pinned versions identify artifact coordinates, yet repositories can be misconfigured or artifacts replaced. Integrity verification detects mismatched contents.

Common mechanisms:

- Checksums/hashes stored by package managers in lockfiles.
- Gradle dependency verification metadata.
- Checksum verification for build tool distributions.
- Repository signatures or artifact signing per policy.
- Registries with immutability and audit logs.
- Provenance/attestations for internally published artifacts.

Hashes are meaningful only when reference values come from trusted sources. Never blindly update checksums just to make builds pass on a checksum mismatch; verify the artifact, repository, and publisher first.

For internal packages, enforce rules prohibiting overwriting the same version. Every build artifact should have a unique version or immutable coordinate.

## 14. Managing Repositories and Registries

Package download sources are also part of the environment. Two CI runners can resolve the same version string from two different registries and receive different metadata or artifacts if sources are uncontrolled.

Define:

- Allowed registries/repositories.
- Internal mirrors/proxies and fallback behavior.
- TLS and certificate trust.
- Authentication via secret managers.
- Caching and retention policies.
- Rules against overwriting release artifacts.
- Audit logs and package traceability.
- Behavior when upstream registries are unavailable.

Never put registry tokens in manifests or lockfiles. CI should pull credentials from secret stores and avoid printing them to logs. When packages are mirrored internally, record repository identity and sync behavior to investigate artifact discrepancies.

## 15. Avoiding Dynamic Versions and Mutable Artifacts in Test Gates

Declarations such as `latest`, unlocked version ranges, `SNAPSHOT`, or dynamic selectors can cause the same commit to resolve different dependencies at two points in time.

Consequences:

- Tests pass today and fail tomorrow without source changes.
- Failures cannot be reproduced from saved artifacts.
- CI caches hold older packages while new runners fetch newer ones.
- Security scans yield different findings across builds.
- Hard to isolate which dependency update caused a regression.

If snapshots are needed during internal development, enforce clear repository policies and metadata. For release candidates and regression gates, favor immutable artifacts and reviewed lockfiles/graphs. Never use mutable tags or floating version selectors in jobs certifying release quality.

## 16. Container Image Tags Do Not Equal Immutable Content

Container images are commonly referenced by tags, for example:

~~~text
postgres:16
node:22
company/test-runner:stable
~~~

A tag is a label that a registry can move to a different image. The same pull command can receive a different digest at a later time.

A digest identifies image contents by content hash. Illustrative example:

~~~text
postgres:16.4@sha256:<manifest-digest>
~~~

In environments requiring reproducibility, record image references with digests. Tags remain helpful for readability and update workflows, while digests identify the exact content that ran.

Never use `latest` or `stable` as the sole identifier for test environments requiring traceability. If tags are used for convenience, pipelines must resolve and record actual digests.

## 17. Pinning Image Digests in Dockerfiles and Compose

Dockerfile example:

~~~dockerfile
FROM eclipse-temurin:21-jre@sha256:<approved-digest>

WORKDIR /app
COPY build/libs/service.jar /app/service.jar
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Docker Compose example:

~~~yaml
services:
  database:
    image: postgres:16.4@sha256:<approved-digest>
    environment:
      POSTGRES_DB: testdb
      POSTGRES_USER: test
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    external: true
~~~

Digests in examples are placeholders; replace them with verified digests from approved registries. Secret `db_password` must be provisioned in the runtime environment before Compose starts. Never commit real passwords into Compose files or logs.

If an image is a multi-platform manifest, the digest may identify a manifest index; the runtime then selects a child image by architecture. For platform-level reproducibility, record both digest/index and actual platform such as `linux/amd64` or `linux/arm64`. When byte-for-byte reproducibility on one architecture is required, specify the platform-specific manifest explicitly.

## 18. Recording Base Images and Service Dependency Images

An integration test may run an application image alongside database, broker, cache, mock server, and browser containers. Every image affects outcomes.

Run metadata should record:

- Human-readable image repository and tag.
- Resolved digest.
- Platform/architecture.
- Source registry.
- Non-sensitive build arguments.
- Image build revision or source commit for internal images.
- Runtime/container engine version when relevant.
- Service health/readiness state.

Do not pin only the application image while leaving `database:latest` or `browser:stable`. A database image update can alter query plans, collation, default configuration, or transaction behavior and change test outcomes.

## 19. Controlling Docker Build Contexts and Base Image Updates

Pinning digests identifies base images, yet built images can still vary if build contexts or build commands are non-deterministic.

Control:

- Dockerfile revision.
- Build context and copied files.
- `.dockerignore`.
- Build arguments.
- Target platform.
- Package install commands and package repositories.
- Timestamps or metadata embedded into images.
- Multi-stage build dependencies.
- BuildKit/build engine versions if relevant.
- Digests of base images and output images.

Avoid unpinned package installation commands inside Dockerfiles when reproducibility matters. With OS package managers, use snapshot repositories or version pinning mechanisms; rolling repositories can return newer packages even when the Dockerfile is unchanged.

## 20. Standardizing Runtimes and Operating Systems

Lockfiles do not lock runtimes. A project can resolve identical packages yet behave differently under another JDK, Node, Python, libc, or OS image.

Record and control:

- JDK vendor/version/distribution.
- Node/Python runtime and package manager.
- OS/container base image digest.
- Architecture and platform.
- Locale, timezone, and encoding.
- CA certificate bundles.
- System libraries and native dependencies.
- Browser and driver versions.
- Environment variables affecting behavior.
- Kernel/cgroup/resource limits if tests depend on them.

Never put secrets into metadata. Record configuration profiles, secret reference names, or version identifiers rather than secret values.

## 21. Treating Test Environment Configuration as an Artifact

Test environments are typically built from multiple files: Compose, Helm values, Kubernetes manifests, Terraform modules, or pipeline configs. These files must be versioned and have revisions linked to test runs.

An environment manifest can record:

~~~yaml
environment:
  manifest_revision: qa-env-2026.12.3
  platform: linux/amd64
  runtime:
    jdk: "21.0.5"
    node: "22.11.0"
  images:
    app:
      reference: registry.example.internal/app:test-18420
      digest: sha256:<approved-digest>
    database:
      reference: postgres:16.4
      digest: sha256:<approved-digest>
  configuration:
    profile: integration
    timezone: UTC
    locale: en_US.UTF-8
~~~

Digests are illustrative placeholders. Manifests must not contain passwords, tokens, or private keys. Instead, record secret references/versions per policy so you know which credential set was used without exposing values.

## 22. Reproducing Dependency Graphs and Images in CI

Pipelines should install dependencies and resolve images consistently across runs:

1. Check out the exact commit.
2. Use pinned toolchain versions.
3. Verify manifests and lockfiles are in sync.
4. Install dependencies in frozen/locked mode.
5. Verify checksums/signatures per policy.
6. Resolve container images and record digests.
7. Start service dependencies per manifest.
8. Wait for readiness before running tests.
9. Collect resolved dependency graphs and environment manifests.
10. Attach that metadata to the run ID and test report.

If a lockfile mismatches, gates should fail to require a reviewed update. Never let CI silently modify lockfiles in the workspace and test a dependency graph absent from the commit.

## 23. Caching Accelerates Builds Without Replacing Lockfiles

Dependency caches reduce package download and install times. Caches are not the source of truth for dependency versions.

Keep in mind:

- Cache keys should include lockfile hashes and toolchain versions.
- Avoid overly broad cache keys shared across branches or differing runtimes.
- Cache corruption must be detectable and safely purgeable.
- Do not let caches serve modified artifacts under identical coordinates without integrity verification.
- On a cache miss, builds must still resolve accurately from lockfiles and registry policies.
- Cache hits do not replace lockfile consistency checks.

A cache populated from an older dependency graph must not cause CI to ignore lockfile updates. Caches serve only as performance optimizations; installed contents must remain determined by manifests, lockfiles, and package managers.

## 24. Controlled Dependency Updates

Do not freeze dependencies indefinitely merely to keep builds stable. Dependency updates must happen regularly with impact assessment and evidence.

Workflow:

1. Select a dependency or related group.
2. Review release notes, deprecations, and breaking changes.
3. Check vulnerabilities, licenses, and compatibility.
4. Create a branch/PR updating manifests and lockfiles.
5. Review the dependency graph diff.
6. Run appropriate unit, integration, contract, and regression tests.
7. Check runtime/resource/performance impacts if affected.
8. Update container digests if images change.
9. Save evidence and approvals.
10. Merge and monitor post-deployment.

Split large updates into investigable batches. Upgrading frameworks, plugins, and runtimes simultaneously makes pinpointing the root cause of a test failure difficult.

## 25. Automating Updates While Retaining Review Control

Dependabot, Renovate, or internal bots can open pull requests when dependencies release new versions. Automation reduces tracking toil, yet updates must not auto-merge solely because existing tests pass.

Set policies by dependency type:

- Low-risk patch updates may auto-merge after strict gates.
- Minor updates require compatibility and changelog review commensurate with impact.
- Major updates require migration plans and broader test scope.
- Build plugins, test frameworks, database drivers, and runtimes require dedicated checks.
- Urgent security updates can follow fast-track flows while still requiring verification and rollback plans.

Bots must update lockfiles using the exact package manager version. Reviews must inspect manifest diffs, lockfile diffs, changelogs, and pipeline outcomes.

## 26. Managing Dependency Vulnerabilities and Licenses

Reproducibility does not mean keeping exploitable dependencies frozen. Locked dependencies can still contain vulnerabilities or incompatible licenses.

Processes should cover:

- Scanning direct and transitive dependencies.
- Generating SBOMs for artifacts or builds when policy requires.
- Tracking advisories and severities.
- Identifying which packages actually resolve into runtime/test images.
- Assessing exploitability and exposure.
- Planning upgrades or mitigations.
- Saving scan results tied to commits, lockfiles, and image digests.

Never use an old scan result to declare current dependencies safe if the graph changed. Never ignore a dependency simply because it is test-only; test tools run in CI and can affect build environments.

## 27. Preserving Version Evidence to Recreate a Test Run

Every run needs enough metadata to look up exact inputs:

- Commit SHA and build artifact digest.
- Dependency manifest revision.
- Lockfile hash and package manager version.
- Resolved dependency graph or dependency report.
- Build tool and runtime versions.
- Dockerfile/environment manifest revision.
- Image references, digests, and platforms.
- Test suite revision and selection manifest.
- Registry/repository identity.
- Config profile and secret references/versions.
- Run ID, timestamp, and CI runner identity.

You do not need to duplicate entire dependency graphs inside short summaries. Store artifact manifests and link them from test reports. What matters is that the data exists, has proper retention, and ties to the exact run.

## 28. Investigating When the Same Commit Produces Different Results

When the same commit yields different results across runs, compare in order:

1. Lockfile hashes and resolved dependency graphs.
2. Package manager, build plugin, and runtime versions.
3. Image digests and platforms.
4. Environment manifests and configuration profiles.
5. Registries/mirrors and artifact integrity.
6. Test data, seeds, fixtures, and namespaces.
7. Runner resources, concurrency, and scheduling.
8. External dependency state and service health.
9. Test reports, attempt histories, and failure signatures.

If inputs differ, first identify which discrepancy explains the outcome. If all inputs are controlled yet results still diverge, investigate nondeterminism in tests or product code.

Do not conclude a test is flaky merely because the same commit produced different results. Dependency drift or a moved image tag may be the concrete cause.

## 29. Rolling Back Dependencies and Images Safely

When an update introduces a regression, rollback must restore the environment to a known input set rather than downgrading a single package in isolation.

Check:

- Manifest and lockfile revisions prior to the update.
- Whether old image digests were saved and still exist in the registry.
- Previous runtime/toolchain versions.
- Compatibility of already-migrated data.
- Whether other packages force the dependency graph back upward.
- Whether security advisories prohibit rolling back.
- Regression tests confirming behavior is restored.
- Whether rollback introduces drift in other environments.

Never roll back database schemas or data solely by switching image tags. If the update included migrations, dedicated migration/restore procedures and compatibility evidence are required.

## 30. Versioning Test Environments and Service Fixtures

Service dependencies in test environments must be managed as part of the test suite:

- Database images and initialization scripts.
- Broker images, protocols, and configurations.
- Mock server images and contract fixtures.
- Browser/driver images.
- Test data generators and seeds.
- Schema migration tools.
- Sidecar proxies or fault injection services.

When a fixture or service image changes, assess which suites are affected and update manifests. Never reuse the same tag for two images with different contents over time. For internal images, generate meaningful tags such as build number/commit while still recording digests for exact identification.

## 31. Common Mistakes

**Pinning only direct dependencies:** transitive graphs still drift. Lock or store resolved graphs.

**Not committing lockfiles:** machines resolve differently. Use lockfiles per ecosystem policy.

**Hand-editing lockfiles:** prone to invalid states. Use standard package managers and review diffs.

**Using `npm install` in CI instead of `npm ci`:** lockfiles may be altered or resolved differently depending on job goals. Use appropriate frozen modes.

**Using `latest` or `SNAPSHOT` in release gates:** identical commits may receive new artifacts. Use immutable versions/artifacts.

**Pinning only image tags:** tags can move. Store digests and platforms.

**Pinning app images while forgetting service dependencies:** database or broker changes alter tests. Manage all images in environment manifests.

**Not pinning build plugins/toolchains:** identical source builds differently. Use wrappers and record versions.

**Treating cache as source of truth:** stale caches hide lockfile drift. Key caches by lockfile/toolchain and still verify integrity.

**Auto-merging all dependency bot PRs:** overlooks breaking changes and risks. Classify updates and gate by impact.

**Storing secrets in metadata:** exposes credentials. Store only approved secret references/versions.

**Failing to store resolved graphs:** cannot explain the executed environment. Save dependency reports and image digests per run.

## 32. Checklist for Managing Dependency and Image Versions

**Declaring and Locking Dependencies**

- [ ] Direct dependencies have reviewed version constraints.
- [ ] Transitive dependencies are locked or resolved graphs are saved.
- [ ] Lockfiles are committed and synchronized with manifests.
- [ ] Package manager versions are standardized.
- [ ] CI uses frozen/locked modes.
- [ ] Checksum/signature verification is enforced per policy.
- [ ] Repositories and registries are controlled.

**Containers and Toolchains**

- [ ] Base images and service images have digests.
- [ ] Platforms/architectures are recorded.
- [ ] Mutable tags are never used as sole identifiers.
- [ ] Build tools, plugins, and runtimes have explicit versions.
- [ ] OS packages and build contexts are traceable.
- [ ] Environment manifests contain no secrets.

**Updates and Security**

- [ ] Dependency updates include PRs and lockfile diffs.
- [ ] Breaking changes and release notes are reviewed.
- [ ] Appropriate unit/integration/regression tests run.
- [ ] Vulnerability/license scans are kept current.
- [ ] SBOMs or provenance are saved when required by policy.
- [ ] Rollback revisions and image digests are retrievable.

**Run Evidence**

- [ ] Record commit SHA, lockfile hash, and resolved graph.
- [ ] Record build toolchain and runtime versions.
- [ ] Record image digests and platforms.
- [ ] Record environment manifests, test suites, and selection revisions.
- [ ] Link metadata to run IDs and artifact manifests.

## 33. Operational Principles

Managing dependencies, lockfiles, and image tags for reproducibility should adhere to these principles:

1. **Lock the entire necessary graph:** cover direct, transitive, plugin, and test tool dependencies.
2. **Use ecosystem-native lockfiles:** generate via standard package managers and review alongside manifests.
3. **Standardize toolchains:** control package managers, build tools, runtimes, and plugins.
4. **Verify artifacts:** apply checksums, signatures, or trusted registry policies.
5. **Pin images by digest:** tags are human-readable labels; digests identify contents.
6. **Record platforms:** specify architecture and actual image manifests.
7. **Manage updates systematically:** read changelogs, run security scans, and execute regressions.
8. **Use caches strictly as optimizations:** lockfiles and integrity verification remain authoritative.
9. **Save per-run evidence:** record lockfile hashes, resolved graphs, image digests, and environment manifests.
10. **Roll back with evidence:** restore the full compatible input set and re-verify with tests.

A test run is reproducible when the team knows the exact source revision, dependency graph, toolchain, container images, and configuration used. When those inputs are locked, reviewed, and stored alongside artifacts, the team can compare runs under equal conditions, investigate regressions caused by dependency drift, and restore known test environments.
