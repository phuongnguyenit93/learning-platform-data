# Preserving Output Contracts and Post-Migration Verification

When migrating a Java project from Maven to Gradle, from Gradle to Maven, or to another build system, the work does not end when the new build command succeeds. A build tool is part of the software creation and distribution pipeline. It determines which artifacts are built, their names and coordinates, JAR contents, dependency metadata, how tests run, how artifacts are published, and numerous details that consumers or operational systems rely on.

A project can compile cleanly after migration yet still break its output contract: the JAR filename changes, a classifier disappears, resources are filtered away, the manifest lacks `Main-Class`, the POM drops a required dependency, the sources JAR is no longer published, or the release task skips integration tests. Such changes can stop downstream applications from resolving dependencies, break runtime startup, or cause release pipelines to emit incompatible artifacts.

Therefore, the goal of migration is to **preserve the output behaviors consumers and release workflows depend on**, while verifying them with repeatable evidence. This lesson explains how to define the output contract, capture a pre-migration baseline, map configuration across build tools, compare artifacts, and validate post-migration behavior.

## 1. What is a build's output contract?

The output contract is the set of artifact and build-process characteristics that consumers, developers, CI, deployment systems, or release workflows depend upon.

This contract covers far more than "producing a JAR file." It can include:

- Artifact coordinates: group, artifact/module name, version, packaging, or extension.
- Filenames, classifiers, and the set of attached artifacts released.
- Archive contents: classes, resources, manifests, service descriptors, and metadata.
- Public API/ABI consumed by callers.
- Dependency metadata in POMs or Gradle Module Metadata.
- Runtime configuration, entry points, and launch mechanisms.
- Mandatory tests, verification, code analysis, and quality gates.
- Target repositories, publications, checksums, signatures, and provenance.
- Versioning rules, snapshot/release behavior, and artifact immutability.
- Build reproducibility and traceability back to source commits/CI.

For example, suppose a Java library is declared by consumers as:

```groovy
dependencies {
    implementation 'com.example.orders:order-api:2.3.0'
}
```

Consumers rely on the coordinates `com.example.orders:order-api:2.3.0` and that module's metadata. If the new build tool publishes the artifact with `artifactId` changed to `orders-api-core`, even if the JAR holds identical classes, existing consumers fail to resolve the original coordinates.

Similarly, an application launched with:

```bash
java -jar order-service-2.3.0.jar
```

may rely on the filename, `Main-Class` manifest attribute, and packaged dependencies. Changing any piece of this contract can break deployment.

## 2. Distinguish internal outputs from public contracts

Not every file inside a build directory is part of a public contract. Some outputs are merely intermediate data consumed by subsequent tasks; others are published or handed off to external systems.

| Output group | Examples | Typical level of dependency |
|---|---|---|
| Public artifacts | JAR, WAR, POM, Gradle Module Metadata | Consumers, repositories, and deployment. |
| Supplemental artifacts | Sources JAR, Javadoc JAR, test fixture JAR | Developers, IDEs, consumers, or verification workflows. |
| Archive contents | Classes, resources, manifest, `META-INF/services` | Runtime, frameworks, and classloaders. |
| Dependency metadata | Transitive dependencies, scopes, variants, capabilities | Consumer builds. |
| Verification results | Test reports, coverage, static analysis reports | CI gates and release approvals. |
| Release metadata | Checksums, signatures, SBOM, provenance | Security, compliance, and operations. |
| Intermediate outputs | Generated sources, compiled classes, task state | Tasks within the same build. |

When migrating, identify which outputs represent external contracts. Internal output directories may change if consumers and integration tasks are unaffected, whereas changes to public artifacts must be avoided or intentionally versioned.

### 2.1. Who are the consumers?

A single output can have multiple consumers:

- Other modules in the same multi-module build.
- Other projects downloading dependencies from an artifact repository.
- Runtime applications or container images.
- IDEs consuming sources/Javadoc and metadata.
- Downstream CI jobs fetching artifacts from upstream jobs.
- Deployment, signing, or vulnerability scanning systems.
- Operations teams needing version, commit, and startup details.

Identify real consumers before judging whether a change is compatible. A file that looks like "just metadata" to the build team may be a mandatory input to another tool.

## 3. What to keep stable when switching build tools

### 3.1. Artifact coordinates and filenames

In Maven, preserve GAV fields and packaging if consumers rely on them:

```xml
<groupId>com.example.orders</groupId>
<artifactId>order-api</artifactId>
<version>2.3.0</version>
<packaging>jar</packaging>
```

In Gradle, the corresponding values are configured via `group`, publication `name`/`artifactId`, and `version`:

```groovy
group = 'com.example.orders'
version = '2.3.0'

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifactId = 'order-api'
        }
    }
}
```

Do not rely implicitly on project or directory names to derive artifact IDs. Configure them explicitly whenever the public module name differs from the internal project name.

### 3.2. Classifiers and extensions

One module can publish multiple artifacts under the same version coordinates with different classifiers or extensions:

```text
order-api-2.3.0.jar
order-api-2.3.0-sources.jar
order-api-2.3.0-javadoc.jar
order-api-2.3.0-tests.jar
```

If the new build tool publishes only the main JAR and drops sources/Javadoc/test fixture artifacts, consumers or downstream workflows can break. Explicitly inventory classifiers, extensions, and how each artifact is produced.

### 3.3. JAR/WAR contents

Preserve required contents:

- Compiled classes and package paths.
- Main/test resources in their proper scopes.
- `META-INF/services` and framework metadata.
- Manifest attributes and main class.
- License/NOTICE and module metadata where required.
- Multi-release entries if the artifact supports multiple Java runtimes.

Never compare only file sizes. A JAR with nearly the same byte size can still miss critical classes or resources.

### 3.4. Dependency metadata

POMs or Gradle Module Metadata describe transitive dependencies, scopes/configurations, variants, optional dependencies, exclusions, and capabilities. If the new build tool publishes altered metadata, consumers can resolve a different classpath even when the main JAR is unchanged.

Pay special attention to:

- `api` vs. `implementation` dependencies in Gradle.
- `compile`, `runtime`, `provided`, and `test` scopes in Maven.
- Optional dependencies and exclusions.
- Version constraints, BOMs/platforms, and dependency management.
- Gradle variants, attributes, and capabilities.
- Artifact classifiers and publication components.

## 4. Establishing a baseline before migration

A baseline records the build's current behavior before any changes. Never rely on memory or merely reading build scripts; capture actual outputs from a fixed revision.

A useful baseline includes:

| Category | Evidence to retain |
|---|---|
| Source revision | Commit SHA, tag/ref, and working tree status. |
| Toolchain | JDK, Maven/Gradle versions, plugin versions, and OS. |
| Build commands | Exact compile, test, package, verify, and publish commands in use. |
| Artifact inventory | Filenames, coordinates, classifiers, extensions, and digests. |
| Archive inventory | Lists of classes/resources, manifests, and service descriptors. |
| Dependency graph | Direct/transitive dependencies and published metadata. |
| Test behavior | Test suites, reports, pass/fail/skip counts, and profiles. |
| Release behavior | Repositories, snapshot/release policies, signing, and checksums. |
| CI behavior | Workflows, required checks, artifact handoffs, and retention. |

Generate the baseline from a clean build at a known revision. If artifacts are already published, download them from the repository to compare against local files; do not assume local files match what consumers actually receive.

### 4.1. Record actual build commands

Maven examples:

```bash
./mvnw clean verify
./mvnw package
./mvnw deploy
```

Gradle examples:

```bash
./gradlew clean build
./gradlew check
./gradlew publish
```

Not every project uses all of these commands. Record the exact commands run by CI and developers, along with profiles, properties, environment variables, and extra tasks/goals.

### 4.2. Save an artifact inventory

A simple inventory might record:

```text
groupId:       com.example.orders
artifactId:    order-api
version:       2.3.0
packaging:     jar
files:
  - order-api-2.3.0.jar
  - order-api-2.3.0-sources.jar
  - order-api-2.3.0-javadoc.jar
  - order-api-2.3.0.pom
```

If the project publishes Gradle Module Metadata, include the `.module` file as well. If SBOMs, signatures, or provenance exist, record their names and locations.

## 5. Migration does not mean copying syntax

Maven and Gradle use different models. Migration requires mapping **intent and behavior**, not translating XML snippets into Groovy/Kotlin line by line or vice versa.

Examples:

| Goal | Maven | Gradle |
|---|---|---|
| Declaring dependencies | `<dependencies>` | `dependencies {}` |
| Centralized version management | `dependencyManagement`/BOM | Platforms/constraints/version catalogs |
| Java source roots | `<sourceDirectory>` and plugins | `sourceSets` |
| Resource filtering | Maven Resources Plugin | `processResources` and `expand`/filter |
| Unit tests | Surefire | `Test` task |
| Integration tests | Failsafe/profiles/plugins | Separate source set and `Test` task or plugin |
| Publishing Maven artifacts | `distributionManagement`/Deploy Plugin | `maven-publish` |
| Java version | Compiler Plugin/toolchain | Java toolchain |
| Multi-module | Aggregator/reactor | Multi-project/composite build |

Rows with similar names do not automatically share identical semantics. For example, Maven's `verify` lifecycle phase and Gradle's `check` task cannot be swapped mechanically. Compare which tasks/goals actually execute and what outputs they emit.

## 6. Preserving the dependency contract during migration

Dependency metadata is part of the API for downstream build consumers. A library may compile inside its own project while breaking consumers because published metadata omits a required dependency.

### 6.1. Maven scopes and Gradle configurations

Example Maven library:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>logging-api</artifactId>
        <version>1.2.0</version>
        <scope>compile</scope>
    </dependency>

    <dependency>
        <groupId>org.example</groupId>
        <artifactId>metrics-runtime</artifactId>
        <version>3.1.0</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Gradle Java Library can express API and implementation dependencies:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:logging-api:1.2.0'
    implementation 'org.example:metrics-runtime:3.1.0'
}
```

This is a high-level semantic mapping. Actual scopes/variants must be checked against which APIs the library exposes, how consumers use them, and what metadata is published.

### 6.2. Verify with a real consumer

Create a small consumer project that depends solely on the artifact published by the new build. Do not let the consumer use a direct project dependency or producer source folder, as that masks broken publication metadata.

Consumer tests should verify:

- Does the dependency resolve from the repository?
- Does compilation see all required public types?
- Does runtime have all required implementations/resources?
- Do exclusions and version constraints behave as before?
- Do both Maven and Gradle consumers receive the expected classpaths?

## 7. Preserving sources, resources, and archive contents

When switching build tools, compare source roots, resource roots, includes/excludes, and filtering.

Common pitfalls:

- Test resources leak into production artifacts.
- Main resources get dropped by overly narrow include patterns.
- File filtering substitutes placeholders differently between tools.
- Generated sources are not produced before compilation.
- `META-INF/services` gets overwritten when building fat JARs.
- Manifests lose `Main-Class` or custom attributes.
- Multi-release JAR entries or module descriptors are stripped.

For instance, Maven may filter resources in a specified directory, while Gradle's `processResources` filters a different file set. Translating syntax without preserving the exact file set and placeholder handling produces altered artifacts.

Verify the final classpath paths seen by the application. `src/main/resources/config/app.yml` typically becomes `config/app.yml` inside the JAR; verify both path and content.

## 8. Preserving test and verification contracts

The new build must enforce gates equivalent to the old build. Compare by behavior, not merely task names.

| Check | Question to answer |
|---|---|
| Compile | Are the same source roots, Java release, and annotation processors compiled? |
| Unit tests | Are the same test classes and test resources executed? |
| Integration tests | Do tests requiring databases/containers/services run in the right phase/task? |
| Static analysis | Are Checkstyle, SpotBugs, PMD, linters, or internal tools still invoked? |
| Coverage | Are reports generated, and does CI pick them up from the expected paths? |
| Packaging | Are archives built after mandatory verification steps? |
| Security/license scans | Do gates run against the right artifact/dependency graph? |
| Release validation | Are versions, metadata, signatures, and provenance verified? |

For example, Maven `verify` walks through earlier default lifecycle phases, yet specific plugin executions and profiles decide actual work. Gradle `build` typically depends on `check` and `assemble`, yet build scripts can customize them. Never assume two commands are equivalent simply because both exit with success.

### 8.1. Check for skipped tests

Record counts of passed, failed, skipped, and excluded tests. A build can appear green because tests were never scheduled or were bypassed via properties. If the baseline ran integration tests while the new build runs only unit tests, outputs are no longer verified to the same level.

### 8.2. Check test and coverage reports

CI often depends on report file paths and formats. If paths change, pipelines may fail to upload reports or coverage services may miss data even though tests ran.

Record:

- XML/HTML test report paths.
- Coverage report paths.
- Suite/task/goal names.
- How CI collects reports and evaluates status.

## 9. Preserving publication and repository contracts

Switching build tools can alter how artifacts are published.

For Maven, examine:

- `distributionManagement` and server IDs.
- Release and snapshot repositories.
- Deployed POMs and dependency metadata.
- Sources/Javadoc artifacts.
- Checksums, signatures, and staging/release behavior.

For Gradle, examine:

- `maven-publish` publications and components.
- `artifactId`, `group`, and `version`.
- POM customizations and Gradle Module Metadata.
- Repository URLs, credentials, and publish tasks.
- Sources/Javadoc variants and artifact classifiers.
- Signing plugins/tasks if present.

Some repositories enforce policies requiring POMs, checksums, signatures, or staging promotion. Check contracts with your repository manager and current pipeline before migrating.

### 9.1. Never publish directly to production during comparison

During migration, publish to a test repository or isolated local staging directory. Never use real release coordinates in a production repository for testing, because release versions must remain immutable.

### 9.2. Keep releases immutable

If the new build produces a different artifact under the same GAV/version, consumers can receive inconsistent contents depending on caches and fetch timing. Use test versions or temporary repositories; publish official versions only once comparisons pass and are approved.

## 10. Multi-layered post-migration verification

No single check proves the output contract is intact. Verify across multiple layers:

1. **Metadata:** coordinates, filenames, classifiers, extensions, manifests, and publication metadata.
2. **Archive structure:** class/resource lists, service descriptors, module entries, and license files.
3. **Dependency contract:** POM/Gradle metadata and real consumer classpaths.
4. **API/ABI:** public API and binary compatibility.
5. **Runtime behavior:** application startup, resource loading, service loading, and core flows.
6. **Verification behavior:** tests, coverage, static analysis, and security checks.
7. **Release behavior:** publishing, checksums, signatures, provenance, and repository retrieval.
8. **Reproducibility:** repeated builds comparing digests or normalized contents.

## 11. Comparing artifacts using JDK tools

### 11.1. Listing JAR contents

```bash
jar tf build/libs/order-api-2.3.0.jar > new-jar-entries.txt
jar tf baseline/order-api-2.3.0.jar > old-jar-entries.txt
diff -u old-jar-entries.txt new-jar-entries.txt
```

On Windows PowerShell, `Compare-Object` can compare the two lists. Mind entry ordering: if the goal is comparing only the set of paths, sort entries before diffing.

### 11.2. Inspecting the manifest

```bash
unzip -p build/libs/order-api-2.3.0.jar META-INF/MANIFEST.MF
```

Compare critical attributes such as `Main-Class`, `Implementation-Version`, `Automatic-Module-Name`, `Multi-Release`, and custom build metadata.

### 11.3. Comparing checksums

```bash
sha256sum baseline/order-api-2.3.0.jar
sha256sum build/libs/order-api-2.3.0.jar
```

Different digests indicate different bytes, but do not automatically prove the new artifact is broken. Archives can differ in timestamps, ZIP entry ordering, or build metadata while containing equivalent classes and resources. Combine digests with structural/semantic comparison.

## 12. Comparing normalized archive contents

For deep comparison, extract both JARs into temporary directories and diff each entry:

```bash
mkdir old-unpacked new-unpacked
(cd old-unpacked && jar xf ../baseline/order-api-2.3.0.jar)
(cd new-unpacked && jar xf ../build/libs/order-api-2.3.0.jar)
diff -ru old-unpacked new-unpacked
```

On Windows, extract with `jar xf` into two separate directories and use `Compare-Object` or a directory diff tool.

When comparing, classify differences:

- Expected differences from timestamps or manifest build metadata.
- Differences caused by compiler/JDK or bytecode target.
- Unexpected differences in classes or resources.
- Missing or extra metadata.
- Added or removed auxiliary files.

Do not exclude differences from reports just because they break digest matching. Identify root causes and decide which differences are acceptable.

## 13. Checking API and binary compatibility

A library can keep identical coordinates while altering its public API. Consumers compiled against the old release can hit `NoSuchMethodError`, `NoClassDefFoundError`, or linkage errors against the new artifact.

Use API comparison or binary compatibility validation tools to compare public APIs between baseline and migrated artifacts. Check:

- Public/protected classes, methods, fields, and constructors.
- Generic signatures and consumer-visible annotations.
- Superclass/interface hierarchies.
- Checked exceptions and visibility modifiers.
- Module exports and service declarations.
- Java bytecode target and runtime compatibility.

If the migration's scope is strictly changing build tools, the API should not change unexpectedly. If API changes occur, treat them as a product/versioning change separately—never bundle them silently into the migration.

## 14. Verifying consumers with published artifacts

A passing producer build is not enough. Create a small consumer project consuming only the artifact published from the new build into a test repository.

Maven consumer example:

```xml
<dependency>
    <groupId>com.example.orders</groupId>
    <artifactId>order-api</artifactId>
    <version>2.3.0-migration-test</version>
</dependency>
```

Gradle consumer example:

```groovy
dependencies {
    implementation 'com.example.orders:order-api:2.3.0-migration-test'
}
```

Verify in the consumer:

- Artifact resolves from the repository like a real user.
- Code compiles against the public API.
- Tests requiring runtime dependencies pass.
- Resources and service providers load properly.
- Dependency graph and version mediation behave properly.
- Sources/Javadoc metadata resolve if part of the contract.

Do not use `project(':order-api')` in consumer verification when the goal is validating publication metadata. Project dependencies bypass errors in POMs or Gradle Module Metadata.

## 15. Verifying runtime and packaging

For applications, run the migrated artifact in a production-like environment.

Example:

```bash
java -jar build/libs/order-service-2.3.0.jar
```

Verify:

- Manifest specifies the right main class.
- Required dependencies are present on the runtime classpath or packaged properly.
- Configuration resources are found.
- SPI/framework metadata is merged properly.
- Native libraries or auxiliary files are packaged/placed correctly.
- Shutdown hooks, logging, and startup behavior work properly.

For libraries, build consumer integration tests. For applications, run smoke tests or trial deployments using the actual built artifact, not just running classes from an IDE.

## 16. Comparing CI results before and after migration

CI is where you verify the new build works in a clean, automated environment. Run both pipelines on the exact same commit or source snapshot to minimize input differences.

A comparison table can cover:

| Item | Old build | New build | Expected outcome |
|---|---|---|---|
| JDK/toolchain | Baseline record | New configuration | Equivalent or intentionally changed. |
| Compile | Pass | Pass | Same sources/API and compatible target. |
| Unit tests | Pass/fail/skip counts | Pass/fail/skip counts | No missing tests; differences explained. |
| Integration tests | Executed suites | Executed suites | Same mandatory gates. |
| Static analysis | Reports/status | Reports/status | No dropped gates or reports. |
| Artifact set | File list | File list | Same contract or approved changes. |
| Coordinates | GAV/variants | GAV/variants | Consumer compatibility preserved. |
| Archive contents | Inventory | Inventory | Differences explained. |
| Dependency metadata | POM/Gradle metadata | New metadata | Consumers receive equivalent classpaths. |
| Publish | Repository/credentials | Repository/credentials | Correct targets and policies. |
| Digest/provenance | Old record | New record | Complete and traceable. |

Do not compare two builds across different commits if isolating the build tool's impact. If build files must change in the same repo, keep application code identical and document every necessary change.

## 17. Running old and new builds in parallel

During transition, both builds can run on the same revision or in separate worktrees:

```text
Source revision / application code
          |
          +--> Old build tool --> baseline artifacts/reports
          |
          +--> New build tool --> candidate artifacts/reports
                                  |
                                  +--> compare contracts
```

Both builds should use separate output directories, separate test repositories, and non-conflicting test versions. Never let two builds overwrite the same artifacts or output folders.

### 17.1. Same source, different build configuration

When migrating from Maven to Gradle, you can keep the old POM on one branch/worktree and add Gradle build files on another. Run both on the same application commit to compare artifacts.

If migrating gradually module by module, clearly track which modules migrated and which still use the old build. Never allow both systems to publish the same release coordinates during testing.

### 17.2. Prevent builds from mutating shared sources

Generated sources, version files, or resource filtering can modify workspace state. Use separate worktrees or clean checkouts so the two builds never overwrite each other's inputs. If sharing a workspace, keep output directories and generated paths strictly separate.

## 18. Checking reproducibility and determinism

If two builds from identical sources and inputs produce different artifacts, determine whether the difference is meaningful or merely unstable metadata.

Common sources of variance:

- Timestamps in ZIP entries or manifests.
- Archive entry ordering.
- Absolute paths inside debug info or generated files.
- JDK/compiler/plugin versions.
- Dynamic dependency versions or shifting snapshots.
- Locales, timezones, and encodings.
- Build numbers or CI run IDs embedded into resources.
- Environment-dependent generated code.

Reproducible builds do not always demand identical bytes if the workflow embeds per-run metadata. However, know clearly what is allowed to vary and what must stay deterministic. For release artifacts, prioritize pinning inputs and controlling output generation.

### 18.1. Separate traceability metadata from reproducible content

Embedding CI run IDs or build timestamps into a JAR causes different runs to produce different digests. This may satisfy traceability while breaking byte-for-byte reproducibility.

Decide:

- Which metadata must reside inside the artifact?
- Which metadata can live in external provenance?
- Must identical sources/inputs yield identical digests?
- If digests differ, how are valid differences verified?

Do not strip traceability metadata solely to match digests if release policies require provenance. Build run metadata can be stored in an attestation bound to the digest rather than embedded inside the archive.

## 19. Preserving signing, checksums, and provenance

The new build tool must preserve origin and integrity verification steps used by the old workflow.

Verify:

- Are artifacts signed after all transformations and repackaging complete?
- Are checksums computed on the exact files published?
- Are signatures uploaded alongside artifacts and metadata?
- Does provenance bind to the correct digest, commit, and builder identity?
- Does the SBOM accurately reflect the final artifact's dependency graph?
- Can consumers verify signatures/attestations under current trust policies?

Never leave a signing step before shading/repackaging if later steps modify bytes. The final artifact must be signed after all content transformations finish.

## 20. Phased release migration

A safe rollout can be broken into phases:

1. **Inventory:** document artifacts, metadata, tasks/goals, CI gates, and consumers.
2. **Baseline:** run a clean build on the old system and archive artifacts/reports/digests.
3. **Parallel implementation:** build the new configuration without altering public contracts.
4. **Local verification:** compile, test, package, and compare archives.
5. **Consumer verification:** test-publish to an isolated repository and verify with consumer projects.
6. **CI comparison:** run old and new builds on the same source revision and compare reports and outputs.
7. **Release rehearsal:** verify versioning, tagging, signing, checksums, provenance, and publish permissions in a staging environment.
8. **Cutover:** switch the primary pipeline to the new build after all gates pass.
9. **Observation:** monitor consumers, deployments, and runtime behavior post-cutover.
10. **Retirement:** remove the old build only after confirming no consumers or workflows depend on it.

Do not delete the old build the instant the new build passes once. Keep an observation window and a rollback plan in case a contract breaks.

## 21. Post-migration acceptance criteria

Before declaring migration complete, teams can require:

- All public artifact coordinates remain intact or follow an approved version/breaking-change plan.
- Required filenames, classifiers, and extensions are still produced.
- Archive contents contain all required classes, resources, and metadata.
- Manifests and runtime entry points work.
- Dependency metadata resolves cleanly for Maven and Gradle consumers.
- Mandatory unit, integration, and verification gates run and emit reports.
- Publishing targets the right repositories following release/snapshot policies.
- Checksums, signatures, SBOMs, and provenance are generated/verified as required.
- Published artifacts match the digests of verified builds.
- CI reproduces builds from clean checkouts with locked wrappers and toolchains.
- All differences are documented, explained, and approved.

Tailor criteria to project type. Libraries, applications, plugins, and platforms/BOMs have distinct output contracts.

## 22. Example: migrating a library from Maven to Gradle

Suppose the existing library has:

```text
GAV: com.example.orders:order-api:2.3.0
Files:
  order-api-2.3.0.jar
  order-api-2.3.0-sources.jar
  order-api-2.3.0-javadoc.jar
  order-api-2.3.0.pom
```

The POM declares `logging-api` as a `compile` dependency and `metrics-runtime` as a `runtime` dependency. The project also populates manifest implementation version attributes and publishes sources/Javadoc.

The new Gradle build can be configured as:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.orders'
version = '2.3.0'

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api 'org.example:logging-api:1.2.0'
    runtimeOnly 'org.example:metrics-runtime:3.1.0'
}

tasks.named('jar') {
    manifest {
        attributes(
            'Implementation-Title': 'order-api',
            'Implementation-Version': project.version
        )
    }
}

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifactId = 'order-api'
        }
    }
}
```

This is a starting point, not proof of a complete migration. Publish to a test repository, fetch the POM/Gradle metadata and artifacts, inspect sources/Javadoc JARs, compare dependency graphs, and run consumer tests.

If older Maven consumers read only POMs while newer Gradle consumers read Gradle Module Metadata, the two groups may observe different metadata. Test both consumer types to ensure the contract holds as required.

## 23. Example: migrating an application from Gradle to Maven

Suppose a Gradle application builds a fat JAR with:

- Filename `order-service-2.3.0-all.jar`.
- Manifest `Main-Class: com.example.orders.Main`.
- Merged service descriptors.
- Resource `application.yml` bundled in the archive.
- Unit and integration tests running in CI.

When migrating to Maven, configure the Shade Plugin with service transformers, manifest transformers, proper resource filtering, and equivalent test executions. Configuring only `maven-jar-plugin` and running `package` produces a thin JAR without dependencies, breaking the original fat JAR contract.

After migrating, inspect:

```bash
jar tf target/order-service-2.3.0.jar
unzip -p target/order-service-2.3.0.jar META-INF/MANIFEST.MF
unzip -p target/order-service-2.3.0.jar META-INF/services/com.example.spi.OrderProvider
java -jar target/order-service-2.3.0.jar
```

Actual filenames depend on Maven final-name and Shade output settings. Preserve the filename expected by deployment pipelines, or intentionally update the consumer/deployment contract.

## 24. Rollback and handling differences

During migration, a difference is not automatically a bug. Categorize it carefully:

| Difference category | How to decide |
|---|---|
| Unintended difference | Fix the new configuration to restore the contract. |
| Timestamp/build-ID metadata difference | Decide whether byte-for-byte reproducibility is required; move metadata to provenance if approved. |
| API/ABI difference | Treat separately as a breaking change, versioning, and compatibility issue. |
| Dependency graph difference | Inspect consumer classpaths and runtime; adjust scopes/configurations. |
| Report/task difference | Ensure CI gates still run and downstream tools receive expected reports. |
| Publish/signature difference | Check repository policies, signing order, and artifact digests. |

If migration breaks a contract after cutover, rollback should restore the old pipeline/build configuration and stick to already released artifacts/versions. Never overwrite a published release artifact to "patch" a migration; release a new version per policy if contents must change.

## 25. Common misconceptions

### "The new build succeeded, so migration is complete"

No. Build success only means the invoked tasks/goals completed under the new config. It does not prove consumer metadata, artifact inventories, runtime behavior, or release workflows are equivalent.

### "JARs with the same classes are equivalent artifacts"

Not necessarily. Manifests, resources, service descriptors, dependency metadata, classifiers, signatures, and startup behavior are also part of the contract.

### "Same filename means same artifact"

No. Byte contents can differ. Use digests and inspect archive contents.

### "POM and Gradle Module Metadata always describe identical dependencies"

No. Gradle uses variant-aware metadata; Maven consumers primarily read POMs. Inspect each consumer type and published metadata.

### "Two JARs can be compared using SHA-256 alone"

Digests show whether bytes match. When they differ, structural/semantic comparison is needed to see what the difference means. Even when they match, file provenance still matters.

### "Only unit tests need to run after migration"

No. All verification gates required by current releases must run, including integration tests, static analysis, packaging, and consumer/runtime checks where applicable.

### "You can test-publish using the same release version"

Do not do this. Release artifacts must be immutable. Use test versions and isolated repositories for comparisons.

## 26. Practice: preserving output contracts during a build tool switch

In a test Java project, simulate migrating Maven to Gradle or vice versa:

1. Pick a baseline commit and record JDK, build tool versions, plugins, and CI commands.
2. Run a clean build on the old system; save artifacts, test reports, dependency metadata, and digests.
3. Inventory GAV, filenames, classifiers, extensions, manifests, resources, and dependency graphs.
4. Create the new build configuration using the exact same source code and a test version.
5. Run compilation, unit tests, integration tests, and equivalent gates.
6. Build artifacts and compare archive entry lists, manifests, and resources.
7. Compare API/ABI and dependency metadata.
8. Publish to a test repository, then build Maven and Gradle consumers to resolve the artifact.
9. Run smoke/integration tests against the published artifact.
10. Verify checksums, signing, and SBOM/provenance if required by the project.
11. Run old and new CI pipelines on the same source revision and document any differences.
12. Cut over only once differences are explained and acceptance criteria are met.

After completing the exercise, answer for yourself:

- What does the output contract include beyond the JAR file?
- Why is a baseline required before changing build tools?
- By what principles should Maven scopes and Gradle `api`/`implementation` be mapped?
- Why must consumer tests use published artifacts instead of project dependencies?
- Do differing digests always mean the migration is wrong?
- How do you confirm integration tests and static analysis still execute?
- Why should test publications never reuse release coordinates?
- How are signing, checksums, and provenance preserved?
- What conditions must hold before cutover and rollback?

## 27. Summary

Build tool migration must preserve the commitments consumers and release workflows rely on: artifact coordinates, filenames/classifiers, archive contents, dependency metadata, API/ABI, test gates, publications, signatures, and provenance. A passing build command on the new tool is not enough to prove those commitments hold.

Capture a baseline from a fixed source revision, document output contracts and consumers, map semantics between the two build models, and verify across multiple layers: metadata, archive structure, dependency graphs, APIs, runtime, CI, and releases. Use test artifacts and real consumer projects, compare digests alongside normalized contents, record every difference, and cut over only when acceptance criteria are satisfied. This approach lets you change build tools without sacrificing artifact compatibility, operability, or traceability.
