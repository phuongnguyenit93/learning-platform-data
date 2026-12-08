# Reproducibility

## 1. What Is Reproducibility?

Reproducibility is the ability to recreate the same result from the same defined set of inputs, configuration, and processes. In building and deploying a Domain-Specific Language (DSL), reproducibility enables developers, CI, and release environments to produce verifiable, explainable, and recoverable artifacts.

For example, a DSL project includes source, schemas, compiler, runtime, build plugins, and dependencies. If all inputs are identical yet two builds yield different bytecode or generated sources, the output is not yet byte-level reproducible. If two artifacts differ in bytes yet share identical semantics and behavior per contract, they may be functionally reproducible without being bit-for-bit reproducible.

A reproducible workflow must clearly define:

- Which inputs determine the outcome.
- Which compiler, runtime, and toolchain versions are used.
- Which dependencies are resolved and from which sources.
- What properties the build environment has.
- How timestamps, random values, file ordering, and locales are handled.
- Which artifacts are produced and how they are verified.
- Which deployment configuration is used when running artifacts.

Reproducibility is not only for compilers. It also applies to code generation, documentation generation, packaging, container images, workflow deployments, schema migrations, and other release steps.

## 2. Why Does Reproducibility Matter for DSLs?

A DSL can generate many kinds of artifacts:

- Bytecode or executable packages.
- Generated source code.
- Serialized ASTs or IR.
- Schemas and migration scripts.
- Workflow definitions or rule bundles.
- Documentation and API references.
- Container images or deployment packages.
- Metadata and manifests used at runtime.

Without the ability to recreate these artifacts, development teams struggle to investigate incidents, compare releases, verify provenance, or restore older environments.

Reproducibility provides:

1. **Consistent builds:** identical sources and toolchains yield identical results per the chosen commitment level.
2. **Reliable debugging:** faulty artifacts can be reproduced from recorded revisions and configurations.
3. **Clear reviews:** changes in generated outputs reflect intentional input changes.
4. **Safe deployments:** staging and production deploy the exact same tested artifact.
5. **Accurate caching:** build caches safely reuse outputs when all relevant inputs match.
6. **Auditing and provenance:** knowing which source, dependencies, and tools produced an artifact.
7. **Recovery:** ability to rebuild or redeploy previously released versions.
8. **Supply-chain security:** a basis for verifying components and download sources.

For business DSLs, reproducibility also ensures the same rule bundle or workflow definition is interpreted consistently across environments within committed semantics and runtimes.

## 3. Levels of Reproducibility

Not every system needs the same level of reproducibility. Goals must be clearly defined:

| Level | Commitment | Example |
|---|---|---|
| Source reproducibility | Exact source and config can be retrieved | Checking out the same revision and manifest |
| Build reproducibility | Build process can be re-run with locked inputs | Same compiler and dependencies |
| Bit-for-bit reproducibility | Artifacts are byte-identical | SHA-256 hashes of two packages match |
| Functional reproducibility | Artifacts have identical semantics or behavior per contract | Bytecode differs, but program results are equivalent |
| Environment reproducibility | Execution environment can be recreated | Same container image, runtime, and config schema |
| Deployment reproducibility | Same artifact and defined config can be redeployed | Same image digest and deployment manifest |

Bit-for-bit reproducibility is a strong goal and easy to verify with hashes, though it can be hard to achieve if toolchains embed timestamps, random identifiers, or local machine paths into outputs.

Functional reproducibility fits when artifacts contain volatile metadata while semantics remain identical. However, reliable comparison methods are needed, such as normalized outputs, semantic tests, or conformance tests.

Never claim "reproducible" without stating which level and scope are guaranteed.

## 4. Inputs That Determine Build Output

Build output depends on more than source files. A build model should account for:

- DSL source and input generated source.
- Schemas, grammars, and module manifests.
- Compilers, parser generators, and code generators.
- Runtime SDKs and build plugins.
- Direct and transitive dependencies.
- Compiler options and target platforms.
- Environment variables permitted to influence builds.
- JDK, native compilers, and OS where relevant.
- Locale, timezone, encoding, and line endings.
- Packaged templates and resources.

A build can be modeled as:

~~~text
artifact = build(
    sourceRevision,
    toolchain,
    dependencies,
    buildConfiguration,
    targetPlatform,
    controlledEnvironment
)
~~~

If a factor can change the output, it must be pinned, recorded, or eliminated from the build. Uncontrolled inputs are the primary source of non-reproducible builds.

## 5. Managing Source Revisions

Source revisions identify build input contents. Version control commit IDs are typically used, though the source tree may contain uncommitted changes or unmanaged generated files.

A release build process should record:

- Repository identity.
- Commit or revision ID.
- Branch or tag used for the release.
- Whether the working tree is clean.
- Submodule revisions if applicable.
- Whether Git LFS objects or large files were properly fetched.
- Source archive checksum.

Example:

~~~yaml
source:
  repository: example/pricing-rules
  revision: 7f31c2a
  dirty: false
~~~

If building from a working tree with uncommitted changes, a revision ID alone cannot recreate the source. Release CI should build from clean checkouts or save patches and checksums for all extra inputs.

### 5.1. Generated Source

Generated source can be committed or regenerated during the build. Either approach works, provided the source of truth is defined:

- If generated source is committed, verify it stays in sync with source and generator.
- If generated source is produced during the build, lock generator versions and inputs.
- If generated source depends on environment factors, incorporate them into the build model or remove the dependency.

Do not edit generated files manually while expecting the generator to reproduce the same result. Changes belong in authoritative sources or templates.

## 6. Pinning Toolchains and Dependencies

Changing a compiler or runtime can alter output even if DSL source stays unchanged. Projects should therefore declare exact versions for critical tools.

Example:

~~~yaml
toolchain:
  dslCompiler: 4.2.1
  dslRuntime: 5.0.2
  parserGenerator: 4.13.1
  formatter: 1.8.3
  buildPlugin: 5.1.0
  documentationGenerator: 2.6.0
~~~

Manifests must be read and enforced by the build tool. Writing versions only in a README does not ensure the build actually uses those tools.

### 6.1. Dependency Lockfiles

Manifests can declare version ranges, while lockfiles record exact resolved versions including transitive dependencies.

Lockfiles typically need to store:

- Package names and exact versions.
- Repositories or registries.
- Artifact checksums.
- Dependency graph.
- Platform variants if packages ship multiple builds.

Example:

~~~text
dsl-compiler 4.2.1
  parser-core 2.6.0
  diagnostics-api 1.9.2
dsl-runtime 5.0.2
  expression-vm 3.4.1
  money-types 2.2.0
~~~

Committing lockfiles ensures builds resolve identical dependencies. When updating dependencies, review lockfile diffs to spot new packages, version bumps, or unexpected download sources.

### 6.2. Avoid `latest` in Release Builds

Dependencies marked `latest` can change between runs. A new package might be published without any change to project source. Release builds should use exact versions or verified lockfiles.

### 6.3. Checksums and Signatures

Version pinning fixes package names and versions, while checksums confirm actual package contents. If a registry serves different bytes for the same package coordinates, checksums catch the discrepancy.

Package signatures or provenance attestations add evidence of publisher origin. Use verification mechanisms supported by the package ecosystem rather than inventing custom checks.

## 7. Hermetic Builds

A hermetic build uses only declared and controlled inputs. It never silently pulls data from the external environment, such as unpinned packages, files outside the workspace, mutable network resources, or unmanaged environment variables.

A hermetic build typically:

- Runs inside a sandbox or isolated environment.
- Reads only declared sources and dependencies.
- Never downloads arbitrary dependencies during compilation.
- Controls environment variables.
- Locks toolchains and platforms.
- Writes outputs to designated directories.
- Does not depend on developer machine state.

Pipeline illustration:

~~~text
declared inputs
    |
    v
isolated build environment
    |
    v
DSL compiler and generators
    |
    v
declared outputs
~~~

Hermetic does not necessarily mean zero network usage. Dependencies can be pre-fetched into checksum-verified caches or served from controlled artifact stores. The key is that builds do not pull undeclared inputs during execution.

### 7.1. Network Access

Network access during builds can yield time-varying results:

- Downloading schemas from URLs pointing to updated content.
- Fetching unpinned packages.
- Calling APIs for sample data.
- Accessing remote services generating code or metadata.

Fetch and pin required data before the build, store checksums, and use versioned snapshots. If a build requires network calls, endpoints and responses must be treated as inputs capable of affecting outputs.

### 7.2. Build Sandboxes

Sandboxes restrict filesystems, processes, networks, and permissions. They catch build scripts reading undeclared files or depending on local state.

Sandboxes also limit blast radius from malicious dependencies or plugins. Build process privileges should be minimal, especially in CI handling pull requests from untrusted sources.

## 8. Controlled Build Environments

Even with identical sources and dependencies, environments can cause outputs to differ:

- Operating system and filesystem.
- CPU architecture.
- JDK or native toolchain.
- Locale and timezone.
- Character encoding.
- Line endings.
- Umask and file permissions.
- Environment variables.
- Path separators and file ordering.

A build environment manifest might record:

~~~yaml
environment:
  osImage: linux-builder-2026.11
  architecture: amd64
  jdk: 21.0.5
  locale: en_US.UTF-8
  timezone: UTC
  fileEncoding: UTF-8
~~~

Not every attribute needs pinning for every project. Identify those attributes that actually affect output or behavior.

### 8.1. Locale and Timezone

If compilers or generators sort names by locale, format dates, or embed local timestamps, outputs can vary across machines. Use fixed locales and timezones or environment-independent formats.

### 8.2. Encoding and Line Endings

Source files might be UTF-8 while another machine reads with a different code page. LF vs. CRLF line endings also create byte diffs. Standardize encoding, line endings, and Unicode handling in the repository.

### 8.3. Absolute Paths

Compilers may embed absolute source paths into debug metadata or generated files. Builds on two machines will differ because paths differ. Use relative paths or prefix mapping if supported by the toolchain.

## 9. Deterministic Compilation

Deterministic compilation is a compiler's ability to produce stable outputs from the same source, configuration, and toolchain.

Common sources of non-determinism:

- Iterating unordered collections.
- Parallel tasks writing outputs in completion order.
- Timestamps added to artifacts.
- Random IDs or UUIDs.
- Machine absolute paths.
- Unspecified hash map iteration orders.
- Locale-dependent sorting.
- Generated source containing environment metadata.

### 9.1. Stable Input Ordering

If a compiler walks files in filesystem order, two operating systems may yield different outputs. Sort source paths canonically before processing whenever order carries no semantic meaning.

Where module or rule order is semantically significant, follow the order declared in the DSL or manifest rather than sorting arbitrarily.

### 9.2. Parallel Builds

Parallel builds need not be non-deterministic. They can be deterministic when each task writes isolated outputs and aggregation steps use deterministic ordering. If multiple tasks write one file or results depend on completion order, redesign dependencies and output ownership.

### 9.3. Timestamps

Some archives or packages embed creation timestamps. Use normalized timestamps such as source epoch or omit timestamps if the format permits. If a timestamp is required business data, pass it as an explicit input rather than implicitly reading wall-clock time.

### 9.4. Randomness

If code generation uses random identifiers, inject a fixed seed or derive IDs deterministically from content where appropriate. Never use fixed seeds for security-sensitive randomness; build determinism and cryptographic randomness are separate requirements.

## 10. Reproducing DSL Processing Stages

A DSL toolchain may span several stages:

~~~mermaid
flowchart TD
    A["DSL source and schema"] --> B["Parse"]
    B --> C["Semantic analysis"]
    C --> D["IR generation"]
    D --> E["Optimization"]
    E --> F["Code generation"]
    F --> G["Packaging"]
    G --> H["Artifact verification"]
~~~

Each stage needs well-defined inputs and outputs:

- Parser takes source and grammar version.
- Semantic analysis takes AST, symbol index, and dependency metadata.
- IR generation takes typed AST and target version.
- Optimizer takes IR and optimization options.
- Code generator takes IR and target runtime ABI.
- Packaging takes generated files and package metadata.

If any step reads extra files or calls undeclared services, the entire pipeline becomes non-reproducible.

### 10.1. AST and IR

If ASTs or IR are cached, their formats must be versioned. Caches created by newer compilers must not be loaded by older compilers if schemas or semantics are incompatible.

A cache key might include:

- Source content hash.
- Grammar version.
- Compiler version.
- Language version.
- Dependency symbol hash.
- Compiler options.

### 10.2. Optimization Flags

Optimization levels can alter bytecode or generated code. Manifests should record optimization flags and target platforms. When two builds use different optimization levels, identical outputs cannot be assumed from identical source alone.

### 10.3. Generated Source and Formatters

Formatter versions can alter whitespace, line wrapping, or import ordering. If generated source is committed or packaged, the formatter version is a build input that must be pinned.

## 11. Build Caches and Cache Correctness

Build caches store step outputs for reuse when inputs have not changed. Caches significantly speed up builds, yet remain correct only when cache keys encompass every output-affecting factor.

Example cache key:

~~~text
key = hash(
    sourceContent,
    compilerVersion,
    grammarVersion,
    dependencyLock,
    compilerOptions,
    targetPlatform
)
~~~

Omitting `compilerOptions` from the key allows returning outputs built with different flags. Omitting the dependency lock hash means library API changes might fail to trigger recompilation.

### 11.1. Local vs. Remote Caches

- Local caches speed up builds on the same machine.
- Remote caches share results between developers and CI.
- Shared caches must verify input keys and output integrity.
- Caches from untrusted builds must be isolated or verified before consumption.

### 11.2. Cache Invalidation

When compilers, schemas, dependencies, or build configurations change, affected caches must be invalidated. Versioned cache keys are essential to prevent stale artifacts.

### 11.3. Caches Do Not Replace Provenance

A cache hit proves only that an output exists for a key. Releases still need records showing which inputs built the artifact, whether cached results were verified, and the output hash.

## 12. Artifact Identity and Checksums

After building, each artifact can be identified by cryptographic hash:

~~~text
artifact: pricing-rules.bundle
algorithm: SHA-256
digest: 8f...c2
~~~

Hashes help:

- Detect altered artifacts.
- Compare results across two builds.
- Verify downloaded artifacts are intact.
- Link artifacts to release manifests.
- Check images or packages prior to deployment.

Hashes alone do not prove sources or compilers are trustworthy. They confirm only that contents match known digests. Proving origin requires provenance or signatures from trusted pipelines.

## 13. Build Provenance and Attestations

Build provenance describes how an artifact was built. It may include:

- Source repository and revision.
- Build system and workflow identity.
- Compiler, runtime, and plugin versions.
- Dependency lockfile hash.
- Builder image digest.
- Build parameters.
- Artifact name and digest.
- Build timestamp and pipeline identity.

Example:

~~~yaml
provenance:
  sourceRevision: 7f31c2a
  compilerVersion: 4.2.1
  runtimeAbi: 2
  languageVersion: 3
  dependencyLockHash: sha256:...
  builderImage: sha256:...
  artifact:
    path: dist/pricing-rules.bundle
    sha256: ...
~~~

An attestation is signed or authenticated evidence of provenance or an artifact property. Consumers can check attestations before deployment.

### 13.1. Who Generates Provenance?

Provenance should be generated by a build service or pipeline with a trusted identity. If source files declare a compiler version and self-attest without independent verification, that claim cannot prove the build actually used that compiler.

### 13.2. Artifacts and Source Mapping

If a compiler emits bytecode or code, source maps link artifacts back to DSL sources. Store source revisions and mapping versions so debuggers or incident responders trace exact sources.

## 14. Container Image Reproducibility

Container images package runtimes, system dependencies, and application artifacts. To reproduce images:

- Pin base images by digest.
- Pin package versions.
- Control package repositories.
- Avoid downloading unpinned dependencies during build stages.
- Normalize file metadata if bit-for-bit output is required.
- Record influential build arguments.
- Generate SBOMs and image digests.

Example:

~~~dockerfile
FROM eclipse-temurin:21-jre@sha256:<approved-digest>
WORKDIR /app
COPY dist/pricing-rules.bundle /app/
ENTRYPOINT ["java", "-jar", "/app/pricing-runtime.jar"]
~~~

The digest in this example is a placeholder; projects must use actual verified digests. Image tags can drift to new contents over time, whereas digests pinpoint exact contents.

Containers package environments but do not automatically make builds reproducible. If an image build fetches the latest packages or embeds timestamps, results can still diverge.

## 15. Deployment Reproducibility

Deployment reproducibility is the ability to redeploy the exact same artifact and intended configuration into an equivalent environment.

A deployment comprises:

- Artifact or container image.
- Runtime platform.
- Deployment manifest.
- Configuration.
- Secret references.
- Network and identity policies.
- Schema version.
- Resource limits.
- Rollout strategy.

Manifests can specify:

~~~yaml
application: pricing-service
artifact:
  image: registry.example.com/pricing@sha256:...
runtime:
  dslAbi: 2
configuration:
  schemaVersion: 3
secrets:
  - reference: secret://pricing/database
resources:
  cpu: "1"
  memory: 1Gi
~~~

Deployments should reference immutable artifacts by digest or locked version, not mutable tags like `latest`.

### 15.1. Configuration and Secrets

Identical artifacts behave differently under different configurations. Record versions or hashes of non-sensitive configs while managing secrets via a secret manager.

Never record secret values in provenance or logs. Record secret references, versions, or metadata sufficient to identify secret versions without exposing contents.

### 15.2. Infrastructure as Code

Infrastructure can be described via configuration or a dedicated DSL. Reproducibility requires controlling versions of providers, modules, plugins, and state schemas.

Infrastructure plans must be reviewed before apply. A reproducible deploy command does not imply every environmental effect is reversible; database, network, or external resource changes can have lasting side effects.

## 16. Environment Configuration and Artifact Separation

A helpful principle is building an artifact once and promoting that same artifact across environments:

~~~text
Build once
   |
   v
Verify artifact
   |
   v
Deploy to staging
   |
   v
Approve release
   |
   v
Deploy same artifact to production
~~~

Rebuilding separately for production can yield outputs differing from staging despite identical source revisions. Using the same digest ensures the tested artifact is the released artifact.

Environment configurations can still vary, yet schemas, config sources, versions, and policies must be managed. Separate valid runtime environment variables from variables that alter build artifacts.

## 17. Runtime Semantic Reproducibility

Identical artifacts do not guarantee identical behavior if runtime environments differ:

- Different runtime libraries or ABIs.
- Different timezones or locales.
- Different clocks or random sources.
- Different database states.
- External APIs returning different data.
- Different feature flags.
- Different policy or schema registries.

Distinguish build reproducibility from execution reproducibility. Build reproducibility creates identical artifacts; execution reproducibility additionally controls runtime state and dependencies.

### 17.1. Time and Randomness

Workflows or queries may call `now()`, `currentDate()`, or `random()`. For reproducible testing and replay, runtimes can inject clock and random providers.

In production, clocks must be trustworthy and security-critical randomness must never be replaced with fixed seeds merely to make outputs repeatable. Separate business clocks, test clocks, and cryptographic randomness.

### 17.2. External Services

A workflow calling external APIs can receive different responses across runs. For reproducible replay, record responses or events permitted for storage, use stubs/fixtures in tests, or define explicit contracts for external state.

Never claim execution is fully reproducible when results depend on external services or mutable data without snapshots.

### 17.3. Database State

Queries running on identical source code against different database states yield different results. Use versioned fixtures or snapshots for reproducible testing. For production workflows, recording correlation IDs and event histories aids investigation without assuming data stays static.

## 18. Workflow Replay and Event History

Workflow engines can store event histories to replay decisions and states. Deterministic workflows need identical event histories and semantics to reconstruct state.

Example event log:

~~~text
OrderReceived(order-100)
InventoryReserved(reservation-8)
PaymentAuthorized(payment-55)
OrderConfirmed(order-100)
~~~

Replay reconstructs workflow state from the event sequence. However, updated workflow code may make different decisions when replaying older histories. Engines must therefore version workflow definitions or provide replay compatibility mechanisms.

### 18.1. Workflow Versioning

When workflow logic changes, in-flight instances can continue under the old version or migrate to the new version per policy. Never silently replay old histories under new semantics if that alters recorded decisions.

### 18.2. Deterministic Activity Boundaries

Calls to external services are typically non-deterministic. Workflow engines can record activity results in history and reuse stored results during replay rather than re-invoking external services.

Side effects require idempotency and correlation so replays do not duplicate operations.

## 19. Documentation and Generated Artifact Reproducibility

Documentation generators, formatters, schema generators, and code generators are part of the toolchain too.

For reproducible documentation:

- Pin template and renderer versions.
- Sort symbols and modules in stable order.
- Normalize anchors.
- Avoid inserting timestamps or absolute paths unless required.
- Lock locale and encoding.
- Control plugins and extensions.

If identical source produces huge documentation diffs merely because symbol ordering shifted, reviewers struggle to spot real changes. Deterministic output ensures diffs reflect meaningful content updates.

Generated schemas or migration scripts must also be versioned and checksummed when included in releases.

## 20. Schema Migrations and Data

Deployments may include schema migrations. To make upgrades reproducible, store:

- Before and after schema versions.
- Migration scripts and checksums.
- Tool versions running migrations.
- Migration order.
- Applied state.
- Preconditions and postconditions.

Migrations should be designed idempotently where possible, or accurately tracked for completion. Re-running migrations with side effects without checking state can corrupt data.

Rolling back applications does not automatically roll back schemas. Compatibility windows are needed so old and new application versions coexist during rollout, or tested reverse-migration plans are required.

## 21. Verifying Reproducibility with Hashes and Diffs

A bit-for-bit verification workflow:

1. Build from a clean checkout with a locked toolchain.
2. Compute artifact checksums.
3. Rebuild in an equivalent independent environment.
4. Compare checksums.
5. If they differ, inspect files and metadata to locate sources of variance.

Example:

~~~text
build A -> SHA256: abc...
build B -> SHA256: abc...
result: byte-identical
~~~

If hashes differ, do not immediately conclude semantics differ. Archive timestamps or metadata may differ. Analyze diffs and clarify the commitment level.

### 21.1. Normalizing Before Comparison

For non-canonical formats, normalize:

- Sort keys.
- Strip insignificant timestamps.
- Normalize line endings.
- Normalize paths.
- Parse and compare ASTs or structured outputs.

Normalization must be clearly defined and never strip semantically meaningful differences.

### 21.2. Independent Rebuilds

For higher confidence, build across two independent workers or environments. If both produce the same digest, evidence is stronger than building twice in the same workspace where caches or state might be shared.

## 22. CI/CD for Reproducible Workflows

A CI/CD pipeline can follow:

1. Check out a clean source revision.
2. Verify the toolchain manifest.
3. Resolve dependencies via lockfile.
4. Start a builder image pinned by digest.
5. Run parser, compiler, and generators.
6. Run tests and conformance checks.
7. Package artifacts and compute checksums.
8. Generate provenance and SBOM.
9. Run independent rebuilds if required by policy.
10. Push artifacts to an immutable registry.
11. Deploy the exact digest to staging.
12. Promote the same digest to production after approval.

CI should fail fast on version or checksum mismatches. Never auto-download newer compilers or mutate lockfiles during release builds.

### 22.1. Separating Build and Deploy

Building creates artifacts; deploying places artifacts into environments. Separating these steps enables:

- Testing artifacts prior to release.
- Promoting the same digest across environments.
- Auditing who built and who deployed.
- Rolling back with known artifacts.

Deployment can use per-environment configs, provided configs are versioned and schema-validated.

### 22.2. Release Manifests

A release manifest can link:

- Source revision.
- Artifact digest.
- Toolchain versions.
- Dependency lock hash.
- Schema version.
- Deployment config version.
- SBOM reference.
- Provenance attestation.

Release manifests show precisely which components a deployment is running.

## 23. Rollback and Recovery

Reproducibility enables recovering known releases, though rollbacks must be designed alongside deployment and data migrations.

A rollback workflow can:

1. Identify the prior stable release and artifact digest.
2. Verify runtime compatibility with the artifact.
3. Check which schema and data migrations occurred.
4. Verify configuration and secret versions.
5. Redeploy the older artifact.
6. Verify health and behavior.
7. Record audit events and rollback state.

Not every change rolls back safely. A workflow that already sent emails or charged payments cannot be undone simply by redeploying an old image. Side effects require compensation or dedicated business procedures.

## 24. Supply-Chain Security and SBOMs

Reproducibility supports supply-chain security because teams can identify every dependency and artifact origin.

Practices:

- Pin package versions and checksums.
- Use approved registries.
- Verify package signatures where available.
- Generate SBOMs for releases.
- Scan vulnerabilities per policy.
- Restrict build plugin privileges.
- Isolate builds from untrusted pull requests.
- Store provenance and artifact digests.
- Keep credentials out of logs and image layers.

An SBOM lists software components inside an artifact. Lockfiles describe project dependency resolution; SBOMs describe actual packaged components. Both complement each other.

Reproducibility does not equal security. A build can be perfectly reproducible while still containing a malicious dependency. Pair provenance with source checks, signatures, and vulnerability scanning.

## 25. Observing and Diagnosing Build Divergences

When outputs differ, gather enough data to pinpoint causes:

- Source revision and working tree status.
- Compiler/runtime/build plugin versions.
- Lockfile hash.
- Builder image digest.
- Build flags and environment.
- Artifact hashes.
- Diffs of generated files.
- Build logs and provenance.

Common divergence symptoms:

| Symptom | Possible cause |
|---|---|
| Only timestamps differ | Archive or generated metadata embeds wall-clock time |
| File order differs | Filesystem traversal or collection ordering |
| Paths differ | Different absolute paths or workspace roots |
| Bytecode differs | Compiler, optimization flags, or target ABI |
| Documentation differs | Renderer, template, locale, or symbol ordering |
| Dependencies differ | Lockfile unused or registry changed |
| Runtime behavior differs | Different runtime, config, clock, data, or external service |

Do not compare only final files. Compare provenance and intermediate artifacts to isolate which stage introduced divergence.

## 26. Testing Reproducibility

Testing can be layered:

### 26.1. Clean Build Tests

Build from a clean checkout without relying on old outputs or local state. Verify the build requires no undeclared files.

### 26.2. Double Build Tests

Build twice with identical inputs and compare checksums or normalized outputs.

### 26.3. Cross-Worker Tests

Build on independent workers or separate containers sharing the same image digest to detect machine state or cache leaks.

### 26.4. Dependency Lock Tests

Verify the build never resolves newer versions outside the lockfile and checks checksums.

### 26.5. Environment Variation Tests

Vary locale, timezone, working directory, or file order to uncover unintended factors influencing outputs.

### 26.6. Cache Correctness Tests

Vary key inputs like compiler flags, schemas, or dependencies and verify caches invalidate accurately.

### 26.7. Deployment Promotion Tests

Confirm staging and production use the exact same artifact digest while config and secret references are tracked separately.

### 26.8. Replay Tests

For workflows with event histories, replay under supported workflow versions and confirm state transitions do not duplicate side effects.

### 26.9. Migration Tests

Run migrations against versioned fixtures, verifying preconditions, postconditions, and recovery paths.

## 27. Common Design Mistakes

### Locking Source Without Locking the Toolchain

Identical source compiled by different compilers produces different outputs. Record and verify compilers, runtimes, generators, and build plugins.

### Using Dependency Version Ranges Without Lockfiles

Transitive dependencies shift over time. Commit lockfiles and verify checksums.

### Uncontrolled Network Dependencies in Builds

Downloaded schemas, packages, or data can change. Turn them into versioned, checksummed inputs.

### Embedding Timestamps or Machine Paths in Artifacts

Builds in different environments yield different packages. Normalize metadata and use relative paths where suitable.

### Parallel Builds Writing Shared Outputs

Completion order alters contents. Separate outputs per task and merge in deterministic order.

### Cache Keys Missing Inputs

Caches return outputs built with different compiler flags or dependencies. Include all output-affecting inputs in keys.

### Using Mutable Container Tags

Image tags can point to updated contents. Use verified digests for critical builds and deployments.

### Rebuilding in Production

Production artifacts may differ from artifacts tested in staging. Build once, verify, and promote the same digest.

### Storing Artifacts Without Provenance

Unknown which revision or toolchain produced an artifact. Save manifests, checksums, and attestations.

### Confusing Reproducible Builds with Reproducible Execution

Identical packages behave differently with different data or external services. Control runtime context and record events/states where replay is needed.

### Rolling Back Applications While Forgetting Schemas

Older runtimes may fail to read migrated data. Design compatibility windows and separate data rollback plans.

## 28. Workflow for Building Reproducibility for a DSL

An implementation sequence:

1. **Define the commitment level.** Bit-for-bit, functional, environment, or deployment reproducibility?
2. **Inventory inputs.** Sources, schemas, grammars, compilers, dependencies, configs, and platforms.
3. **Pin the toolchain.** Use executable manifests and lockfiles.
4. **Control the environment.** Lock images, JDK, locale, timezone, encoding, and relevant environment variables.
5. **Make compilation deterministic.** Stabilize ordering, remove implicit timestamps, and control randomness.
6. **Design complete cache keys.** Cover every input capable of changing outputs.
7. **Produce immutable artifacts.** Attach checksums and version metadata.
8. **Record provenance and SBOMs.** Link artifacts to sources and toolchains.
9. **Separate build from deploy.** Promote the same digest across environments.
10. **Version configs and migrations.** Maintain compatibility between applications and schemas.
11. **Test independently.** Double builds, cross-worker builds, cache checks, and deployment promotion.
12. **Plan rollbacks.** Retain artifacts, manifests, and data recovery procedures.

Start by pinning toolchains and dependencies, then run double-build checks to expose non-determinism. Once builds stabilize, extend to provenance, container digests, deployment manifests, and workflow replay.

## 29. End-to-End Example: Building and Deploying a DSL Bundle

Suppose a project contains pricing rules and must deploy the same bundle to staging and then production.

Toolchain manifest:

~~~yaml
languageVersion: 3
compilerVersion: 4.2.1
runtimeAbi: 2
formatterVersion: 1.8.3
~~~

Workflow:

1. CI checks out commit `7f31c2a` in a clean working tree.
2. Verifies compiler `4.2.1` and runtime ABI `2`.
3. Resolves dependencies using the committed lockfile.
4. Builds inside a builder image pinned by digest.
5. Compiles the DSL into `pricing-rules.bundle`.
6. Runs semantic tests and integration tests against the bundle.
7. Generates SHA-256, provenance, and SBOM.
8. Runs an independent rebuild and compares digests per policy.
9. Pushes the bundle to an immutable artifact registry.
10. Deploys the exact digest to staging.
11. Runs smoke tests and release approval.
12. Promotes the same digest to production with a defined configuration version.

Release manifest:

~~~yaml
release:
  sourceRevision: 7f31c2a
  compilerVersion: 4.2.1
  runtimeAbi: 2
  dependencyLockHash: sha256:...
  artifact:
    name: pricing-rules.bundle
    digest: sha256:...
  deployment:
    configVersion: pricing-prod-18
~~~

If an incident occurs, the team can identify the running bundle, source revision, compiler, and configuration used. Rollback can redeploy a prior digest after verifying runtime and schema compatibility.

This example demonstrates end-to-end reproducibility from source to deployment while keeping artifact identity separate from environment configuration.

## 30. Conclusion

Reproducibility in building and deploying DSLs is the ability to recreate or verify results from controlled sources, toolchains, dependencies, environments, and configurations. It delivers consistent builds, reliable debugging, accurate caching, provenance-backed releases, and recoverable deployments.

A solid workflow pins compilers and dependencies, uses lockfiles, controls environments, makes compilation/generation deterministic, produces immutable artifacts, and stores checksums alongside provenance. For deployment, promote the same artifact digest across environments and version configurations, schemas, and migrations. For runtime workflows, control clocks, external inputs, and event histories if replay is required.

Reproducibility alone does not guarantee artifact safety or identical execution outcomes everywhere. It must pair with supply-chain checks, policies, testing, observability, and clear commitment definitions. When these elements are governed, teams can explain how artifacts were created, recreate known releases, and deploy DSLs consistently.
