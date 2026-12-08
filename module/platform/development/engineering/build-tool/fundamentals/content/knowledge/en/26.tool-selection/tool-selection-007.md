# Evaluating Equivalence When Migrating Build Tools

Migrating a Java project from Gradle to Maven, Ant, or Bazel involves more than rewriting dependency and task syntax. Two tools can produce an identical JAR in trivial cases yet still differ in dependency resolution, execution ordering, annotation processor handling, test discovery, resource filtering, publication metadata, caching, and isolation. These differences can cause artifacts to behave differently at runtime, pipelines to skip checks, or releases to lose compatibility with prior builds.

**Equivalence during build tool migration** is the degree to which the new tool preserves the critical behaviors and guarantees of the old build under defined inputs. Evaluation must examine outputs, dependency graphs, task behavior, tests, publications, and operational workflows—not merely whether the new build finishes with success.

This lesson explains how to define the build contract, compare tools, spot commonly overlooked differences, and organize a verifiable migration.

## 1. "Equivalence" must be defined up front

There is no single universal definition of an equivalent build. What must be preserved depends on the project's goals.

For example, a Java library may require:

- Source code compiles with the same Java language level and API target.
- Same public API and binary compatibility.
- Runtime and published consumer dependencies remain unchanged except for approved edits.
- Tests are discovered and executed with the same scope.
- The JAR contains the same classes, resources, manifest, and service descriptors.
- Publications retain the same Maven coordinates, variants/metadata, and checksums.
- CI still enforces formatting, static analysis, tests, signing, and release gates.
- Builds are reproducible from a pinned source revision and toolchain.

An internal application might not need external publication metadata, yet still must preserve packaging layout, runtime classpaths, integration tests, container images, and deployment behavior.

Therefore, before migrating, document explicitly what must stay identical and what is permitted to change.

### Levels of equivalence

| Level | What must be preserved | Verification examples |
|---|---|---|
| Source compatibility | Existing sources continue to compile | Compile identical sources and Java target |
| Binary compatibility | Bytecode/ABI remains compatible with existing consumers | Compare public API, run consumer compatibility tests |
| Runtime compatibility | Application runs with required dependencies and resources | Inspect runtime classpath, smoke/integration tests |
| Artifact equivalence | Generated packages contain required contents and metadata | Compare entries, manifest, service files, archives |
| Dependency equivalence | Dependencies resolve and publish as intended | Compare graphs, scopes/configurations, metadata |
| Workflow equivalence | Build, test, verify, package, and publish steps run properly | Compare pipelines and release gates |
| Operational equivalence | Caching, incremental builds, local/CI behavior, and reproducibility meet goals | Clean, incremental, offline, and CI runs |

Not every project requires byte-for-byte identical archives. If the new tool generates different timestamps or archive metadata while runtime behavior and release contracts remain intact, that difference may be acceptable. What matters is clearly classifying harmless differences versus contract-breaking ones.

## 2. Start from the current build contract

Before choosing or configuring the new tool, inventory the existing build. Build scripts form part of the engineering contract: they describe how source becomes an artifact and which checks must pass before release.

An inventory should capture:

1. Modules/projects and inter-module dependency relationships.
2. Source sets, source roots, and resource directories.
3. Java version, compiler options, and toolchains.
4. Direct dependencies, transitive dependencies, repositories, and version policies.
5. Annotation processors, code generators, and generated sources.
6. Compile, test, integration test, static analysis, and verification tasks.
7. Resource filtering, file copying, packaging, and archive customization.
8. JAR/WAR/distribution/container outputs.
9. Publication coordinates, metadata, signing, and repository targets.
10. CI workflows, environment variables, credentials, and release conditions.
11. Build caches, incremental behavior, offline requirements, and reproducibility.
12. Custom tasks, shell scripts, and external tools.

Do not read only the primary build file. Gradle may have convention plugins or build logic in `buildSrc` or included builds; Maven may rely on parent POMs, profiles, and plugin executions; Ant may import other build files and invoke external scripts; Bazel may pull macros, rules, and toolchains from other modules/repositories.

### Identify entry and exit points

Record the standard invocations of the old build:

~~~bash
./gradlew clean build
~~~

Also record common invocations used in development and releases:

~~~bash
./gradlew :app:compileJava
./gradlew test
./gradlew check
./gradlew assemble
./gradlew publish
~~~

These commands illustrate a Gradle project. Real projects may have custom tasks. Identify who invokes each task, under what conditions, and which outputs are consumed downstream.

## 3. Build a behavior matrix before comparing syntax

A behavior matrix helps uncover gaps that have not been migrated yet.

| Build behavior | Old tool | New tool | How to verify |
|---|---|---|---|
| Compile main sources | Current task/configuration | Corresponding plugin/goal/rule | Compare compiler, source roots, and class outputs |
| Process resources | Filtering/copy rules | New resource processing | Compare processed resource contents |
| Compile test sources | Test compile configuration | Test compiler setup | Compare test class outputs and test dependencies |
| Run unit tests | Test task/provider | Test goal/rule | Compare test discovery, filters, and reports |
| Annotation processing | Processor path and options | Corresponding processor setup | Compare generated sources and compiler diagnostics |
| Package JAR | Archive task | Package goal/rule | Compare archive entries, manifest, and service files |
| Dependency resolution | Configuration/variant rules | Scope/profile/dependency management | Compare resolved coordinates and transitive graphs |
| Publish | Publication component/metadata | Deploy/publish plugin or rule | Inspect POM, metadata, signatures, and coordinates |
| Static analysis | Verification tasks | Plugin goals/rules | Confirm matching rule sets and source coverage |
| Release | CI task graph | New CI stages | Compare approvals, signing, and artifact promotion |

Fill the matrix with actual observed behavior. Any row without a mapping represents a gap to resolve or an intentional change requiring approval.

### Do not treat matching task names as proof of equivalence

A Gradle task named `test` and a Maven goal named `test` both run unit tests, yet test providers, discovery engines, include/exclude filters, fork settings, system properties, and report behaviors can differ.

Likewise, Gradle's `jar` task and Maven's `package` phase both produce JARs, yet manifests, archive timestamps, resource filtering, generated sources, and plugin executions can differ.

Similar names are only pointers for investigation, never proof of identical semantics.

## 4. Understand each tool's execution model

Build tools use distinct execution models. Understand the models before translating configuration.

| Tool | Core model | Key areas to evaluate |
|---|---|---|
| Gradle | Task graph, configurations, providers, plugins, incremental inputs/outputs | Task dependencies, variants, lazy configuration, cacheability |
| Maven | Lifecycle phases, goals, plugin executions, dependency scopes | Phase bindings, effective POM, plugin versions, profiles |
| Ant | Targets, tasks, properties, explicit dependencies | Target graph, immutable/mutable property rules, file operations, custom scripts |
| Bazel | Targets, declared inputs/outputs, rules, toolchains, action graph | Hermeticity, sandboxing, remote cache, visibility, reproducibility |

No tool automatically guarantees every build is fast, secure, or reproducible. Outcomes depend on configuration, plugins/rules, toolchains, and CI environments.

### Gradle: task graph and configurations

Gradle models work using tasks and relationships between them. Tasks can declare inputs, outputs, and dependencies, and use providers to wire producers to consumers.

Example:

~~~kotlin
tasks.register<Jar>("bundleApi") {
    from(sourceSets.main.get().output)
    archiveClassifier.set("api")
}
~~~

Gradle runs needed producer tasks, skips up-to-date tasks, and uses the build cache when tasks are declared properly. Configuration avoidance and the Provider API defer task creation and configuration.

### Maven: lifecycles and plugin goals

Maven organizes work into lifecycles such as `validate`, `compile`, `test`, `package`, `verify`, `install`, and `deploy`. Plugin goals bind to phases.

Example:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>21</release>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Running the `package` phase causes Maven to execute preceding phases in the corresponding lifecycle. Migration requires mapping Gradle's task graph onto Maven lifecycle phases and plugin executions, not merely renaming tasks to goals.

### Ant: explicit target graph

Ant describes targets and inter-target dependencies:

~~~xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="jar" depends="compile">
    <jar destfile="build/app.jar"
         basedir="build/classes"/>
</target>
~~~

Target `jar` depends on `compile`. Build scripts may contain imperative file operations, property expansions, and target conditions. When migrating from Ant, migrate operation order and side effects too, not just target names.

### Bazel: targets and actions with declared inputs/outputs

Bazel defines targets and rules; rules generate actions with explicit inputs and outputs. This model emphasizes declared dependencies, sandboxing, and caching.

Simple `BUILD` file example:

~~~python
java_library(
    name = "domain",
    srcs = glob(["src/main/java/**/*.java"]),
    deps = [
        "//third_party:annotations",
    ],
)
~~~

Actual setup also depends on rulesets, toolchains, module/repository configuration, and workspace conventions. Migrating to Bazel requires identifying every file/tool an action reads and every output it produces. Undeclared inputs can cause sandbox failures or unexpected cache behavior.

## 5. Dependency scopes cannot be translated by similar names

Dependency scopes/configurations are among the easiest areas to get wrong when switching tools.

The Gradle Java Plugin includes configurations such as:

- `implementation`
- `api` (with the Java Library Plugin)
- `compileOnly`
- `runtimeOnly`
- `testImplementation`
- `testRuntimeOnly`
- `annotationProcessor`
- `testAnnotationProcessor`

Maven has dependency scopes such as:

- `compile`
- `provided`
- `runtime`
- `test`
- `system`
- `import` (inside `dependencyManagement` for BOMs)

The two models overlap in purpose but do not map one-to-one.

| Need | Typical Gradle | Typical Maven | Notes |
|---|---|---|---|
| Internal compile and runtime dependency | `implementation` | `compile` | Propagation to consumers differs depending on component type and metadata |
| Public library API dependency | `api` | Published `compile` dependency | Inspect POM/metadata and consumer compile classpaths |
| API supplied by runtime environment | `compileOnly` | `provided` | Confirm the runtime container actually supplies it |
| Needed only at runtime | `runtimeOnly` | `runtime` | Verify test/runtime packaging |
| Used only in tests | `testImplementation` | `test` | Check test runtime and transitive behavior |
| Annotation processor | `annotationProcessor` | `maven-compiler-plugin` `annotationProcessorPaths` or equivalent | Keep processor paths separate from application runtime |

Never assume scopes with similar names share identical transitivity or publication semantics.

### Example: compileOnly vs. provided

A Servlet API library might be declared `compileOnly` in Gradle because the application server supplies it at runtime. In Maven, `provided` serves a similar goal. Still, inspect packaging, test runtime, and the real container.

If an application runs standalone without a container supplying that API, `compileOnly`/`provided` configuration can cause missing classes at runtime.

### Example: api vs. Maven compile

Gradle's `api` in Java Library exposes a dependency as part of the library's public API for consumer compilation. Maven's `compile` scope has different transitive semantics than Gradle's `implementation`. When migrating a Java library, check the consumer compile classpath and published POM—not just whether internal compilation succeeds.

## 6. Dependency resolution and version selection

Identical direct dependency declarations do not guarantee two tools resolve the same graph.

Gradle uses conflict resolution, constraints, platforms, rich versions, component metadata rules, dependency substitution, capabilities, and variant-aware selection.

Maven uses dependency mediation, nearest-definition behavior, `dependencyManagement`, exclusions, optional dependencies, and profiles.

Bazel typically requires dependencies/rules to be declared via repository/module mechanisms and rulesets, with version pinning depending on module management.

Questions to answer:

- Which version actually wins when multiple dependencies request the same module?
- Are BOMs/platforms or `dependencyManagement` present?
- Do exclusions apply with the same scope?
- How are optional dependencies handled by consumers?
- Do dependencies carry special classifiers, variants, or capabilities?
- Do repository order and metadata affect resolution?
- Are snapshot/dynamic versions used?
- Do local repositories/caches alter results across machines?

### Compare resolved graphs, not just declarations

In Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

In Maven:

~~~bash
mvn dependency:tree
mvn help:effective-pom
~~~

In Bazel, use `query`/`cquery` for the relevant target and configuration:

~~~bash
bazel query 'deps(//app:app)'
~~~

These commands do not produce identical output formats or semantics. Normalize results into comparable lists of coordinates/versions/roles, then account for any intentional differences.

## 7. Plugins and extensions are also build dependencies

A build depends on more than application libraries. Plugins execute code, register tasks, modify outputs, or alter dependency resolution.

When migrating, inventory:

- Compiler plugins or Java compile settings.
- Test runners/providers.
- Code coverage.
- Static analysis and linting.
- Formatters.
- Annotation processing and code generation.
- Resource filtering.
- Packaging, shading, and assembly.
- Publishing, signing, and release.
- Container/image builds.
- License, vulnerability, and policy checks.

Do not simply pick a new plugin whose name resembles the old one. Compare:
- Version and JDK compatibility.
- Default behavior.
- Input/output directories.
- Include/exclude patterns.
- Failure conditions and exit codes.
- Report formats.
- Incremental/cache behavior.
- CI integration and credentials.
- Publication side effects.

Two plugins with the same goal can have different defaults. For example, formatters may default to different line lengths; test plugins may select different engines; shading plugins may merge service descriptors differently.

## 8. Compile equivalence: compiler and source layout

To achieve compile equivalence, preserve attributes affecting bytecode and API:

- JDK compiler/toolchain version and vendor if needed.
- Java source/target or `--release`.
- Encoding.
- Compiler arguments.
- Annotation processors and processor options.
- Generated source directories.
- Compiler warnings and failure policies.
- Source roots and exclusions.
- Module path/classpath behavior.
- Multi-release JAR configuration if applicable.

Gradle example:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}
~~~

Maven example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>3.13.0</version>
  <configuration>
    <release>21</release>
    <encoding>UTF-8</encoding>
  </configuration>
</plugin>
~~~

The two configurations look similar, yet you must still verify which actual JDK runs, annotation processors, compiler implementations, and extra compiler flags.

### Annotation processing

Gradle typically isolates processors using `annotationProcessor` and `testAnnotationProcessor`. Maven Compiler Plugin supports `annotationProcessorPaths` in appropriate versions. If you migrate by adding a processor JAR to regular dependencies, the processor may leak onto the runtime classpath or be discovered differently than expected.

Compare:
- Processor artifacts and versions.
- Processor paths and transitive dependencies.
- `-A...` compiler options.
- Generated source outputs.
- Processor discovery and service registration.
- Test source processing.
- JDK compatibility.

Generated sources should be regenerated and compiled by the new tool. Never commit generated output just to mask misconfigured annotation processors.

## 9. Resource processing and packaging equivalence

Resource processing can alter an artifact without producing any compile errors.

Behaviors to verify:

- Source resource directories.
- Include/exclude patterns.
- Filtering and property expansion.
- Encoding.
- File rename/copy rules.
- Duplicate resource handling.
- Service descriptors.
- Manifest attributes.
- Archive timestamps and entry ordering.
- Shading/relocation.
- Multi-release JAR entries.
- Distribution layout.

Maven resource filtering example:

~~~xml
<resources>
  <resource>
    <directory>src/main/resources</directory>
    <filtering>true</filtering>
  </resource>
</resources>
~~~

In Gradle, filtering is typically configured on `processResources`/`CopySpec`. Syntax and escaping differ; tokens like `@APP_VERSION@` might be processed at a different stage or replaced with different values.

Do not compare JARs by file size alone. List archive entries, unpack them, and compare critical class/resource contents.

~~~bash
jar tf build/libs/app.jar
unzip -p build/libs/app.jar META-INF/MANIFEST.MF
~~~

For two artifacts:

~~~bash
sha256sum old-build/app.jar new-build/app.jar
~~~

Different checksums do not necessarily indicate functional bugs; inspect entry and metadata differences to classify them.

## 10. Test equivalence: same test name does not mean same coverage

Testing is a high-risk area in migrations because a new build can report success even while discovering fewer tests.

Compare:

- Unit test source roots.
- Integration test source sets/profiles.
- Test engine and provider versions.
- JUnit 4/JUnit 5/TestNG discovery.
- Include/exclude patterns.
- Tags/groups/categories.
- Test filters.
- Fork counts and parallel execution.
- JVM arguments and system properties.
- Environment variables.
- Working directory.
- Test fixtures and generated test sources.
- Test reports and skipped/failed counts.
- Retry/quarantine behavior.
- Testcontainers or external services.

Gradle example:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 2
    systemProperty("user.timezone", "UTC")
}
~~~

Maven Surefire example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <systemPropertyVariables>
      <user.timezone>UTC</user.timezone>
    </systemPropertyVariables>
  </configuration>
</plugin>
~~~

These illustrative configurations do not guarantee equivalent test discovery. Compare the actual list of executed tests and report counts.

### Unit tests and integration tests

Gradle may use a dedicated `integrationTest` source set/task. Maven may use the Failsafe Plugin with `integration-test` and `verify` phases or a separate profile. Ant/Bazel use different models.

Confirm that release invocations run the intended integration tests. If the new build runs only unit tests and skips integration tests, it may finish faster while failing to be equivalent.

## 11. Lifecycle and task ordering

Gradle's task graph is not identical to Maven's lifecycle phases or Ant's target graph.

For example:
- Gradle `check` typically aggregates verification tasks wired into the lifecycle.
- Maven `verify` runs preceding phases in the default lifecycle, including `test` and `package` per configured bindings.
- Ant runs only requested targets and their dependencies.
- Bazel runs actions needed for the requested target.

Therefore, mapping one Gradle task to one Maven phase may run extra steps or omit needed ones.

### Build a lifecycle mapping table

| Goal | Typical Gradle | Typical Maven | Must verify |
|---|---|---|---|
| Basic configuration validation | `help`/custom validate task | `validate` | Plugin/custom validation |
| Compile | `compileJava` | `compile` | Source/target/toolchain |
| Unit tests | `test` | `test` | Provider, filters, test count |
| Package | `jar`/`war`/`assemble` | `package` | Archive contents |
| Verification | `check` | `verify` | All checks and reports |
| Install to local repository | `publishToMavenLocal` | `install` | Coordinates and metadata |
| Publish to remote repository | `publish` | `deploy` | Credentials, signing, POM/metadata |

Default phases/tasks can be customized by plugins and project settings. Use this table as a starting point for mapping, not a universal rule across all builds.

## 12. Multi-module setups and project boundaries

Gradle multi-project builds, Maven reactors, and Bazel target graphs can all represent module dependencies, yet they schedule and publish modules differently.

Gradle uses settings to include projects and project dependencies/variants. Maven's reactor discovers modules from an aggregator POM and orders builds by dependency/plugin-extension relationships. Bazel uses labels and target dependencies.

When migrating, verify:

- Which modules are libraries, applications, plugins, or distributions.
- Whether dependency directions remain unchanged.
- Whether build order is inferred from dependencies or manually declared.
- Whether any modules exist purely for test/integration tooling.
- Whether artifact coordinates and module names stay intact.
- Whether any cycles or implicit dependencies existed previously.
- Whether cross-module test fixtures and generated outputs remain wired properly.

Do not collapse all modules into one new build script merely for simplicity. Changing module boundaries impacts APIs, dependency visibility, build parallelism, and ownership.

### Mapping multi-module Gradle to Maven reactor

Gradle settings:

~~~kotlin
rootProject.name = "order-system"
include(":domain", ":application")
~~~

Maven aggregator POM:

~~~xml
<packaging>pom</packaging>
<modules>
  <module>domain</module>
  <module>application</module>
</modules>
~~~

The Maven reactor builds modules according to dependency relationships and reactor ordering. Verify that parent POMs, `dependencyManagement`, and module dependencies are declared correctly; listing order inside `<modules>` should not be relied upon as the sole mechanism for expressing dependencies.

## 13. Publication equivalence: POM and metadata matter greatly

For Java libraries, a passing build and correct JAR are not enough. Consumers also rely on publication metadata.

Compare:
- Group, artifact, version, and packaging.
- POM dependencies and scopes.
- Optional dependencies and exclusions.
- Dependency management/BOM imports.
- Gradle Module Metadata if published.
- Classifiers and attached artifacts.
- Sources/Javadoc JARs.
- Signatures/checksums.
- Repository destinations and layouts.
- Snapshot/release behavior.
- Version mapping and publication variants.

Gradle's Maven Publish Plugin can publish both POMs and Gradle Module Metadata. Maven's deploy plugin generates POMs and deploys artifacts within the Maven lifecycle. The two outputs can differ in metadata even when JAR contents match.

### Consumer tests are critical evidence

Create an independent consumer project, declare a dependency on the artifact published to a staging/local repository, then:
- Resolve the dependency.
- Compile code calling the public API.
- Run tests/runtime execution.
- Inspect transitive dependencies.
- Verify selected classifiers and metadata.

This catches issues invisible when building the producer module in isolation, such as public APIs referencing unexposed types or incorrect runtime scopes.

## 14. Incremental builds and caching have no one-to-one mapping

Gradle has incremental task execution and a build cache. Maven relies on plugin/compiler incremental behavior, the local repository, and separate caches; Bazel emphasizes action caching and remote caching; Ant typically depends on task-level up-to-date checks and file timestamps.

You cannot assume migrating tools preserves the exact cache hit rate or stale-output detection rules.

Evaluate:
- Which tasks are skipped when inputs do not change?
- Which files count as inputs?
- Which outputs does each task own?
- Does editing sources trigger the right tasks?
- Does deleting sources remove stale outputs?
- Do cache keys include toolchains and required parameters?
- Are remote cache read/write permissions controlled?
- Do clean builds and incremental builds produce identical output contents?

A new tool may re-execute more work and remain functionally correct. That is a performance difference, not necessarily an equivalence bug. Conversely, if the new build skips a task that needed to run due to undeclared inputs, that is a correctness bug.

## 15. Hermeticity and reproducibility

Tools offer varying levels of support for sandboxing, declared inputs, and remote execution.

Bazel strongly encourages rules with complete declared inputs/outputs and executes actions in sandboxes per configuration. Gradle supports task input/output annotations, build caching, and toolchains, and can run in container/network-restricted environments. Maven and Ant can also be isolated using containers, dependency controls, and task/plugin configuration, though plugin and script behavior must be evaluated.

Do not compare using slogans like "tool A is more hermetic than tool B." Inspect the concrete build:

- Are dependency and plugin versions pinned?
- Are toolchains deterministic?
- Do tasks read files outside the repository?
- Is there undeclared network access?
- Are archive timestamps and ordering stable?
- Are environment variables and locales controlled?
- Do two clean workspaces produce matching artifacts?

When migrating from Gradle to Bazel, declaring explicit inputs/outputs often exposes hidden dependencies the old build relied on accidentally. That is valuable insight, though you must budget time to fix build rules and tool wrappers.

## 16. Security and supply-chain controls

An equivalent build must preserve existing security controls.

Compare:
- Repository allowlists and content filters.
- Dependency locking/version constraints.
- Checksum/signature verification.
- Secret handling and credential scoping.
- Plugin/ruleset provenance.
- Build sandbox/network access.
- SBOM generation.
- Vulnerability/license scanning.
- Artifact signing and build provenance.
- Release approvals and immutable artifact promotion.

If the new tool lacks an equivalent plugin, a scanner or verifier can run as a standalone CI step. However, preserve failure policies: if the old build failed releases on critical vulnerabilities, the new build must not downgrade the scanner to advisory without an explicit policy decision.

Do not expose publishing credentials to every task. Grant least-privilege access only to the publish/sign stage, after verification gates succeed.

## 17. Commonly overlooked differences during migration

| Area | Possible difference | Consequence |
|---|---|---|
| Version conflicts | Gradle and Maven pick different versions | Different runtime behavior or APIs |
| Transitivity | Scope/exclusion semantics differ | Missing or extra dependencies |
| Annotation processing | Processor path/discovery differs | Missing or altered generated code |
| Resource filtering | Token syntax/encoding differs | Incorrect configuration inside artifacts |
| Test discovery | Provider/filters differ | Tests skipped while build stays green |
| Integration tests | Wrong lifecycle/profile mapping | Releases lack integration verification |
| Service files | Merge behavior differs | `ServiceLoader` fails to find providers |
| Manifest | Default attributes differ | Startup or metadata behavior changes |
| Shading | Relocation/resource transformers differ | Class/resource collisions |
| JPMS | Module path inference differs | Module readability/access errors |
| Publication | POM/Gradle metadata differs | Consumers resolve wrongly |
| Archive metadata | Timestamps/order/permissions differ | Checksums differ or reproducibility drops |
| Build cache | Input/output model differs | Slow builds or stale outputs |
| CI profiles | Environment variables/profile activation differ | Local and release builds diverge |
| Toolchain | Different JDK selected | Bytecode or compiler diagnostics differ |

These are areas to check proactively, not a claim that every migration hits every difference.

## 18. Designing an equivalence verification suite

Before cutting over completely, create a verification suite runnable against both the old and new builds.

A useful verification suite may include:

### Compile checks
- Identical source revision.
- Identical Java release target.
- Identical key compiler options.
- Identical annotation processors and generated source expectations.
- No new warnings/errors outside an approved list.

### Dependency checks
- Compare compile/runtime/test dependency graphs.
- Verify version selection and exclusions.
- Verify public API dependencies are published properly.
- Verify repository policies.

### Test checks
- Compare discovered test classes/test cases.
- Compare executed/skipped/failed counts.
- Verify unit, integration, and acceptance tests.
- Compare JVM arguments, system properties, and environment.

### Artifact checks
- List archive entries.
- Compare classes/resources/service descriptors.
- Inspect manifests, classifiers, and generated metadata.
- Compare digests if byte-for-byte parity is required.
- If digests differ, explain every meaningful difference.

### Publication checks
- Compare coordinates.
- Compare POMs and metadata.
- Use a consumer project to resolve/compile/run.
- Check signatures and checksums.

### Pipeline checks
- Confirm release gates still run.
- Confirm deployment uses built and tested artifacts.
- Confirm provenance, SBOM, and signing policies.
- Confirm credentials exist only in required stages.

## 19. Distinguishing acceptable differences from regressions

Do not demand byte-for-byte identical outputs when the new tool uses a different archive format or metadata by design. Conversely, do not ignore differences just because existing tests pass.

Maintain a justified difference log:

| Difference | Classification | Decision needed |
|---|---|---|
| JAR timestamp changed | Likely metadata-only | Are reproducible checksums required? |
| Runtime dependency added | Potential regression | Is it actually needed at runtime? |
| POM scope changed | Could break consumers | Was the consumer contract change approved? |
| Test count dropped | Potential regression | Which tests were skipped and why? |
| Generated source differs | Needs investigation | Due to processor version or compiler behavior? |
| Build faster because a task was skipped | Not automatically an improvement | Was that task genuinely unnecessary? |
| Cache hit rate dropped | Performance | Can the new input/cache model be tuned? |
| Module output layout changed | Possibly acceptable | Do CI/deploy/IDE depend on old paths? |

Every difference should have an owner, rationale, impact assessment, and decision. Never let unexamined differences slip into a release.

## 20. Phased migration process

A controlled process can follow these steps:

1. **Freeze baseline:** select a commit, tool versions, and environment for the current build.
2. **Inventory build contract:** document modules, dependencies, tasks, tests, outputs, publications, and CI gates.
3. **Define goals:** is the driver speed, hermeticity, ecosystem, org standards, or lower maintenance?
4. **Select tool and versions:** check plugin/rules support, JDK compatibility, and team readiness.
5. **Design mapping:** build an old/new behavior matrix and document gaps.
6. **Migrate a representative pilot module:** choose a module with compile, test, resources, and publication to exercise fully.
7. **Compare outputs:** compilation, dependency graphs, test reports, JAR entries, and publication metadata.
8. **Run consumer verification:** consume the new artifact from a staging repository in an independent project.
9. **Migrate remaining modules:** keep dependency boundaries and release workflows clear.
10. **Run both pipelines in parallel:** on the same source revision in controlled environments.
11. **Evaluate performance/security:** measure clean/incremental builds, caching, networking, credentials, and provenance.
12. **Approve intentional differences:** record and sign off on each difference.
13. **Cut over CI/releases:** only once parity checks pass and rollback paths are clear.
14. **Retire old build:** after releases and consumer migrations stabilize, update documentation and ownership.

Do not delete the old build the moment the new build compiles. Keeping the baseline during the parallel phase helps investigate regressions and compare artifacts.

## 21. Choosing a suitable pilot module

The first module should be representative enough to test key aspects while keeping scope manageable.

A good pilot typically has:
- Java sources and resources.
- Unit tests.
- Some transitive dependencies.
- Annotation processors or generated code if the project uses them.
- JAR publication or runtime packaging.
- A straightforward CI build.

Avoid choosing an empty single-class module because it hides dependency, testing, and packaging differences. Nor is it necessary to pick the most complex module first if it relies on many custom plugins and external systems.

After the pilot, document what mapped cleanly, remaining gaps, and conversion effort. Use that data to estimate the remaining modules.

## 22. Measuring performance under identical conditions

If build performance motivates the migration, compare fairly.

Fix these conditions:
- Same commit/source tree.
- Same machine or runner class.
- Same JDK/toolchain if both tools support it.
- Same dependency repositories and network conditions.
- Separate clean builds and incremental builds.
- Separate cold caches and warm caches.
- Same worker/CPU/memory limits where possible.
- Same test scope and verification gates.

Measure these metrics:
- Configuration/setup time.
- Dependency resolution time.
- Compilation time.
- Test execution time.
- Packaging/publication time.
- Total wall-clock time.
- CPU/memory usage.
- Cache hit/miss rates.
- Rate of re-executed tasks/actions.
- CI duration and stability.

Do not compare a Gradle build running only compile against a Maven build running `verify`, because their scopes differ. Compare equivalent contracts first; then benchmark everyday developer workflows separately.

## 23. Rollback and coexistence during transition

During migration, two build entry points can coexist temporarily:

~~~text
./gradlew build
mvn verify
~~~

If CI runs both, ensure:
- The two builds do not overwrite each other's output directories.
- They do not share staging directories containing stale files.
- Identical commits and dependency inputs are pinned.
- Artifacts use separate naming or paths.
- Only one pipeline has authority to publish official releases.
- Neither pipeline overwrites the same coordinates/version.
- Clear criteria exist to end the parallel phase.

Rollback is more than reverting build scripts. If publication metadata, dependency versions, or artifact coordinates changed, assess the impact on consumers and repositories. Keeping published artifacts immutable and retaining provenance makes investigation and recovery safer.

## 24. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Both tools build a JAR, so they are equivalent | JARs can differ in classes/resources/manifest, dependencies, and publication metadata. |
| Tasks and goals with similar names behave the same | Plugin defaults, lifecycles, and test providers can differ. |
| Changing Gradle `implementation` to Maven `compile` is a complete mapping | Scopes and transitivity do not map one-to-one; inspect consumer metadata. |
| New build passes means tests are equivalent | Test discovery/filters can skip tests while keeping the build green. |
| Identical dependency declarations yield identical resolved graphs | Conflict resolution, BOMs, constraints, exclusions, and repository metadata can differ. |
| Comparing JAR checksums tells the whole story | Different checksums need analysis; matching checksums do not prove CI/release workflow equivalence. |
| Faster build is always better | Tasks or tests might have been skipped. |
| The new tool is hermetic by default | Hermeticity depends on declared inputs, plugins/rules, network controls, and environment. |
| All modules can be switched at once | Pilots and parallel migration limit regression blast radius and aid rollback. |
| Only CI commands need updating | Tests, verification, signing, publication, provenance, and deployment contracts must also migrate. |

## 25. Principles to remember

Evaluating equivalence when migrating build tools must start from the current build contract: sources, toolchains, dependency graphs, tasks/lifecycles, tests, resources, artifacts, publications, and CI controls. Each tool has its own execution model; Gradle's task graph, Maven's lifecycle, Ant's target graph, and Bazel's action graph cannot be mapped merely by names or syntax.

Create an old/new behavior matrix, compare resolved dependencies, actually executed tests, artifact contents, and metadata received by consumers. Measure performance across identical scopes and environments; classify every difference as an approved change or a regression to fix. Migrate a pilot module, run both pipelines on the same source revision, verify consumers, and switch releases only once critical contracts are proven.

A successful migration preserves the behaviors the project depends on, makes intentional changes explicit, and supplies evidence giving the team confidence that the new tool builds, verifies, and releases the right product.
