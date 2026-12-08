# Dependency Graph Changes Even When Source Code Does Not

A commit can keep the entire source code unchanged while two builds still resolve different dependency graphs. An application may receive a new library version, a different transitive dependency, a different variant, or a different plugin simply because a repository updated its metadata, a dynamic selector re-resolved, environment configuration changed, or a cache expired.

This directly affects build reproducibility. If you only store the source code commit without controlling external inputs, the same commit is not guaranteed to produce the same classpath or artifact. To investigate and prevent this phenomenon, you need to understand how the dependency graph is constructed, what factors can alter it, and which mechanisms pin versions and verify artifact contents.

## 1. What Is a Dependency Graph?

A dependency graph describes the modules a project requires, the requested versions, the transitive relationships between them, and how the build tool selects components for each configuration or classpath.

Example:

    application
       |----> reporting-client:2.1
       |          +----> shared-core:1.8
       |
       +----> http-adapter:1.4
                  +----> shared-core:2.0

The initial graph has two paths to `shared-core`. The build tool applies resolution rules to choose the appropriate version. That outcome affects the compile classpath, runtime classpath, test classpath, or other configurations.

A dependency graph differs from a task graph:

- **Dependency graph** shows which libraries/modules are used and which versions/variants are selected.
- **Task graph** shows which build steps are selected and their execution order.

Changing the dependency graph can alter the inputs of compilation, testing, or packaging tasks. The task graph can also change due to build scripts, plugins, or environmental conditions, which is a different kind of change.

## 2. Why Does the Dependency Graph Change When Source Does Not?

Application source code is only part of the resolution inputs. The dependency graph also depends on:

- Directly declared versions and transitive dependencies in library metadata.
- Version selectors, version ranges, constraints, and conflict resolution rules.
- Current contents and metadata of remote repositories.
- Update policies and local caches.
- POMs, Gradle Module Metadata, or other metadata served by repositories.
- Repository order, mirrors, profiles, and content repositories are allowed to serve.
- Plugin configurations, settings, version catalogs, and convention plugins.
- Variant attributes such as target JVM, operating system, architecture, and usage.
- Custom rules in build scripts or init scripts.

Therefore, two builds can use the same commit yet receive different dependencies. Sometimes the difference comes from an intentional change by a team; other times it appears silently due to a flexible selector or a repository whose contents changed.

## 3. Dynamic Selectors and Version Ranges

### Dynamic Versions in Gradle

Gradle allows declaring flexible selectors, for example:

    dependencies {
        implementation 'com.example:shared-core:1.+'
        implementation 'com.example:http-client:latest.release'
    }

The **1.+** selector lets Gradle pick the latest matching version in the 1.x line based on repository metadata. The **latest.release** selector requests the latest release according to Gradle's rules and metadata.

Suppose today the repository has:

    shared-core:1.8
    shared-core:1.9

The build may pick 1.9. Later, the team releases 1.10. When the cache expires or Gradle refreshes dependencies, the same `1.+` selector may select 1.10 even though build scripts and application source have not changed.

This is an obvious source of drift: the chosen version depends on resolution time and repository contents.

### Version Ranges in Maven

Maven supports version ranges, for example:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>shared-core</artifactId>
        <version>[1.8,2.0)</version>
    </dependency>

This range allows versions from 1.8 inclusive up to, but excluding, 2.0. If a repository adds a new version within that range, resolution results can change depending on metadata, local cache state, and Maven's version selection rules.

Version ranges can be useful when a library is compatible with multiple versions, but they reduce predictability unless selected results are recorded.

### Do Not Confuse Dynamic Selectors with Transitive Dependencies

A dependency with a fixed version can still cause the graph to change if that artifact's own metadata is modified or replaced. For example, a release library's POM might be overwritten to declare a new dependency. In that case, direct coordinates and versions do not change, yet the transitive dependency tree changes.

This violates the usual expectation that release artifacts are immutable. Release repositories should prevent overwriting already-published coordinates.

## 4. SNAPSHOTs and Changing Modules

### Maven SNAPSHOT

The dependency:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>catalog-api</artifactId>
        <version>2.4.0-SNAPSHOT</version>
    </dependency>

does not point to a single immutable payload throughout its development lifecycle. Each snapshot deployment can create a new timestamped build and update metadata. Thus, the same logical version `2.4.0-SNAPSHOT` can resolve to different bytecode or POMs over time.

If a new snapshot changes transitive dependencies in its POM, the application's dependency graph can also change even when the application's POM is unchanged.

Maven uses update policies and local metadata to decide when to check for new snapshots. The option:

    mvn -U clean verify

instructs Maven to check for updated snapshots and missing artifacts per its mechanism. This option can expose differences between two builds.

### Changing Modules in Gradle

Gradle has the concept of a changing module for dependencies whose content can change even though coordinates do not. `SNAPSHOT` dependencies from Maven repositories are typically treated as changing by default.

You can declare this explicitly:

    dependencies {
        implementation('com.example:catalog-api:2.4.0-SNAPSHOT') {
            changing = true
        }
    }

Gradle caches metadata and artifacts of changing modules for a configured duration. You can configure the cache duration:

    configurations.configureEach {
        resolutionStrategy.cacheChangingModulesFor 0, 'seconds'
    }

This setting tells Gradle to check changing modules more frequently, though it can increase repository requests and build time. In development, frequent updates can be useful; in release CI, prefer immutable dependencies and pinned inputs.

## 5. Repository Metadata Can Change the Graph

When resolving dependencies, the build tool does not just download JARs. It needs metadata to know what a module depends on and which variants it can provide.

Common metadata sources:

- Maven POMs.
- Gradle Module Metadata.
- Repository version and snapshot metadata.
- Metadata generated or transformed by a repository manager.

For example, version 1.5 of a library originally has a POM declaring:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>logging-api</artifactId>
            <version>3.0</version>
        </dependency>
    </dependencies>

If the same release coordinate 1.5 is redeployed with a POM requiring `logging-api:4.0`, the transitive graph can change without the application changing its direct dependencies.

This is why release repositories should be immutable. A release coordinate should only be published once; when metadata or content must change, publish a new version.

Repository managers can also cache metadata from upstream. When upstream updates, the repository manager's cache and local caches may update at different times. Thus, two machines using the same repository manager URL can still observe different metadata states for a period of time.

## 6. Repository Order and Artifact Sources

A module with the same coordinates can appear in multiple repositories. Changing repository order, mirrors, or content filters can cause the tool to find the module in a different source.

In Gradle, repositories are declared in order, and the source where a module is found affects where the artifact is downloaded from. If an internal repository contains a module with the same coordinates as a public repository, changing order or content scoping can alter the metadata and artifact source.

Example:

    repositories {
        maven {
            url = uri('https://repo.example.com/releases/')
        }
        mavenCentral()
    }

If the module is found in the first repository, Gradle associates the module with that source. Changing repository order or repository contents can alter resolution results.

In Maven, repositories are combined from POMs, parent POMs, profiles, and settings; mirrors in `settings.xml` can rewrite accessed URLs. If two environments have different `settings.xml` or mirrors, they can download metadata from different sources.

To avoid unintended sources:

- Reserve internal groups for internal repositories.
- Restrict repository content by group or module when supported by the tool.
- Use `exclusiveContent` in Gradle when a module must come from only one source.
- Use centralized mirrors and repository managers in Maven.
- Disallow overwriting releases.
- Record artifact sources and checksums when traceability is needed.

## 7. Dependency Conflict Resolution Can Choose Different Results

Even when requested dependencies are identical, conflict resolution rules can change the result when build configuration changes.

### Maven Nearest Definition

Maven typically uses the nearest-definition rule: the version along the path closest to the root project wins. If two requests have the same depth, declaration order can affect the result.

Example:

    application
       +----> client-a
       |          +----> shared-core:1.8
       |
       +----> client-b
                  +----> transport
                             +----> shared-core:2.0

Version 1.8 is closer, so it can be selected. If direct dependencies or tree structure change, the outcome can differ.

### Gradle Conflict Resolution

By default, Gradle usually picks the highest version among requested versions for the same module, taking constraints and resolution rules into account. If a plugin or build script adds a new constraint, force, or rule, the result can change even without changing direct dependency declarations.

Example:

    dependencies {
        implementation 'com.example:shared-core:1.8'
        implementation 'com.example:http-adapter:2.0'
    }

If `http-adapter` requires `shared-core:2.1`, Gradle can select 2.1. Later, adding a strict constraint or platform can restrict which versions are allowed.

### Platforms and BOMs

Maven `dependencyManagement` or BOMs, Gradle platforms/BOMs, and dependency constraints can align or constrain versions across multiple modules. When a BOM version changes, many nodes in the graph can change simultaneously even though individual dependency declarations stay unchanged.

Therefore, when investigating graph drift, inspect BOMs, parent POMs, version catalogs, constraints, and resolution rules—not only `implementation` or `dependency` lines inside a module.

## 8. Variant Selection and Environment Attributes

Gradle can select a module's variant based on consumer and producer attributes. Attributes can include:

- Usage: compile vs. runtime.
- Category: library, platform, or documentation.
- Target JVM version.
- Operating system or architecture in supported ecosystems.
- Custom attributes declared by plugins.

For example, a library has variants for JVM 17 and JVM 21. A consumer requesting target JVM 17 may receive the corresponding variant; a consumer targeting JVM 21 may receive another variant. Thus, two machines using the same dependency coordinates but different toolchain or attribute configurations can pick different variants.

This is not necessarily a bug. It can be the intended behavior of variant-aware dependency management. However, if the goal is build repeatability, pin the attributes affecting variant selection—especially target JVM, usage, and platform.

Traditional Maven does not share the same variant selection model as Gradle Module Metadata, though profiles, classifiers, packaging, and dependency metadata can still alter the selected artifact.

## 9. Plugins and Build Logic Are Also Dependencies

Application source code may stay unchanged while build plugins change. Plugins can:

- Add or update dependencies in configurations.
- Change repositories or metadata sources.
- Change conflict resolution rules.
- Add variant attributes or tasks.
- Change how compilers, test runners, or packaging operate.

In Gradle, plugins are resolved via `pluginManagement` and can bring their own dependencies. Pin plugin versions in the `plugins` DSL or version catalog; avoid dynamic selectors for plugins in release builds.

In Maven, Maven plugins also have their own dependencies and should declare explicit versions. Unpinned plugin versions can cause build behavior to change when repository metadata updates.

Build scripts, convention plugins, init scripts, and plugin portals/repositories are build inputs. Pinning only application dependencies while ignoring build plugins is insufficient to reproduce the entire process.

## 10. Profiles, Settings, and Environment Can Alter the Graph

Two builds of the same commit can end up with different effective configurations due to:

- Different Maven `settings.xml` between developer machines and CI.
- Maven profiles activated by OS, JDK, property, or file existence.
- Different Maven mirrors or repository credentials.
- Gradle init scripts altering repositories or dependency resolution.
- `settings.gradle` changing projects, plugin repositories, or dependency resolution management.
- Environment variables or Gradle properties toggling dependencies.
- Version catalogs or convention plugins fetched from different sources.
- Different JDK/toolchain and environment attributes changing selected variants.

Maven profile example:

    <profiles>
        <profile>
            <id>use-company-client</id>
            <activation>
                <property>
                    <name>companyClient</name>
                </property>
            </activation>
            <dependencies>
                <dependency>
                    <groupId>com.company</groupId>
                    <artifactId>client</artifactId>
                    <version>3.1.0</version>
                </dependency>
            </dependencies>
        </profile>
    </profiles>

Running with the property:

    mvn verify -DcompanyClient=true

can yield a different dependency graph than a run without activating the profile.

With Gradle, dependencies can be added conditionally based on properties or build configuration. This can be valid for different environments, but you must explicitly record which configuration was used in each pipeline.

## 11. Caching Causes Results to Vary Over Time

Caching reduces network access and speeds up builds, but it also lets two machines observe different repository states over a window of time.

### Maven Local Repository

Maven stores artifacts and metadata in the local repository. For immutable releases, the cache can usually be reused. For `SNAPSHOT`s and version ranges, the update policy determines when Maven checks the remote again.

The option:

    mvn -U dependency:resolve

tells Maven to check for snapshot updates and missing artifacts. It is helpful when diagnosing stale local metadata, though it can also cause the dependency graph to change if the remote has updated.

### Gradle Dependency Cache

Gradle caches resolved metadata and artifacts. Dynamic versions and changing modules have their own cache policies. When the cache duration expires, Gradle can re-check the repository and select a new version or content.

You can request a refresh:

    ./gradlew build --refresh-dependencies

This command refreshes dependency state per Gradle's mechanism. It does not guarantee re-downloading every byte if Gradle determines cached content is still valid.

### Cache Is Not a Long-Term Source of Truth

A build succeeding on a machine with a populated cache does not prove a clean machine will resolve the same graph. To verify repeatability, test on a clean workspace or fresh CI runner with the same repository config, lockfile, and toolchain.

## 12. Locking the Dependency Graph in Gradle

Gradle supports dependency locking to record selected versions for locked configurations. When a later build resolves again, the lock state prevents flexible selectors or new dependencies from automatically altering recorded versions.

Enable locking for all configurations:

    dependencyLocking {
        lockAllConfigurations()
    }

Then run a task that resolves the configurations and request writing the lock state:

    ./gradlew build --write-locks

Gradle can create or update the **gradle.lockfile** for dependency configurations that are locked and were resolved during that run.

Lockfiles typically record module coordinates and selected versions. They help pin versions, though they do not replace checking artifact content. If a repository allows overwriting the same release coordinates, the same version can still point to different bytes.

### Intentional Lockfile Updates

When upgrading dependencies:

1. Change the appropriate version selector, constraint, or BOM.
2. Run the required task with **--write-locks**.
3. Inspect the `gradle.lockfile` diff.
4. Check `dependencyInsight` and run tests.
5. Commit the lockfile along with the intentional build change.

Do not update lockfiles automatically without reviewing which versions changed. Lockfile diffs are valuable evidence for reviewing the impact of dependency upgrades.

### Locking and Plugins

Dependency locking applies primarily to locked dependency configurations in the project. Plugin resolution in `settings`/`pluginManagement` and build logic may use separate mechanisms; do not assume `gradle.lockfile` locks every plugin and every part of the build. Pin plugin versions and control build logic separately.

## 13. Version Management in Maven

Maven does not have a built-in dependency lockfile matching Gradle dependency locking under the same model. Stability can be improved by:

- Using explicit versions rather than version ranges or `SNAPSHOT`s for builds requiring repeatability.
- Managing versions centrally with `dependencyManagement` or BOMs.
- Pinning Maven plugin versions in `build/plugins` and `pluginManagement`.
- Using immutable release repositories that disallow overwriting published coordinates.
- Checking dependency trees in CI.
- Using Maven Enforcer to detect dependency convergence issues or disallowed versions.
- Saving the effective POM, dependency tree, and build environment metadata when traceability is needed.

For example, Enforcer can detect non-convergent dependency versions:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-enforcer-plugin</artifactId>
        <version>3.5.0</version>
        <executions>
            <execution>
                <id>enforce-dependency-convergence</id>
                <goals>
                    <goal>enforce</goal>
                </goals>
                <configuration>
                    <rules>
                        <dependencyConvergence/>
                    </rules>
                </configuration>
            </execution>
        </executions>
    </plugin>

This rule catches certain forms of non-convergent versions, though it is not a lockfile and does not prove artifact bytes are immutable. It is a structural dependency check gate.

## 14. Locking Artifact Content with Dependency Verification

Pinning versions identifies dependency coordinates, but does not guarantee artifact contents have not been replaced. To check content, checksums or signatures are required.

### Gradle Dependency Verification

Gradle supports dependency verification via metadata in **gradle/verification-metadata.xml**. Initial checksum metadata can be generated with:

    ./gradlew --write-verification-metadata sha256 help

This command can record checksums for dependencies resolved during the run. Review the generated file, verify sources, and commit trusted metadata.

In subsequent builds, Gradle can check artifact contents against the recorded checksums. If an artifact at the same coordinates changes, verification can fail.

Automatically generating checksums from an unverified source should not be treated as a security guarantee. If an artifact was replaced before initial metadata generation, the new checksum will record the wrong content. Reviewing sources and protecting repositories remains essential.

### Maven Checksums and Signatures

Maven repositories typically provide checksums for artifacts. Maven can check checksums per configuration and transport. For stronger authentication requirements, GPG signatures or verification mechanisms provided by repository managers and CI can be used.

A checksum confirms downloaded data matches a published checksum value; it does not by itself prove the publisher is trustworthy if the checksum source is controlled by the same untrusted party.

## 15. Pinning Plugins, Wrappers, and Toolchains

The application's dependency graph is only part of the build environment. For more repeatable builds, control tools and plugins too.

### Gradle Wrapper

Commit the wrapper files:

    gradlew
    gradlew.bat
    gradle/wrapper/gradle-wrapper.properties
    gradle/wrapper/gradle-wrapper.jar

In `gradle-wrapper.properties`, pin the distribution URL to a specific Gradle version. Do not use a URL pointing to a dynamic or `latest` version if repeatability is the goal.

### Maven Wrapper

Commit the Maven Wrapper scripts and configuration used by the project, including wrapper properties and components required to launch the wrapper.

### Plugin Versions

Declare plugin versions explicitly. Avoid dynamic or unspecified versions if the build needs to be repeatable. Plugins can pull in extra dependencies and alter resolution behavior.

### Java Toolchain

Gradle can select the JDK via a toolchain:

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(21)
        }
    }

Pinning the toolchain controls the compiler and target JVM attributes. It does not automatically lock external dependencies, though it can affect variant selection if modules publish variants by JVM version.

## 16. Recording the Graph to Compare Two Builds

When suspecting graph drift, first capture resolution results from both builds for comparison.

### Maven

Export the dependency tree:

    mvn dependency:tree -DoutputFile=dependency-tree.txt

Export the effective POM:

    mvn help:effective-pom -Doutput=effective-pom.xml

View active profiles:

    mvn help:active-profiles

Compare files between the two builds to find:

- Changed direct or transitive versions.
- Added or removed dependencies.
- Changed scopes.
- Different profiles.
- Different repositories or plugins.

### Gradle

View a configuration's graph:

    ./gradlew dependencies --configuration runtimeClasspath

Explain a specific module:

    ./gradlew dependencyInsight --dependency shared-core --configuration runtimeClasspath

You can export dependency reports via an appropriate task or plugin if you need to store them as CI artifacts. Compare the same configuration; `runtimeClasspath` and `compileClasspath` can legitimately differ.

### Meaningful Comparisons

For a comparison to be useful, run under equivalent conditions:

- Same commit.
- Same Gradle/Maven wrapper version.
- Same JDK/toolchain.
- Same profiles and build properties.
- Same repository/mirror policy.
- Same configuration or task selector.
- Recorded cache state and refresh flags.

If any of these conditions differ, differing graphs may be the valid result of differing configurations rather than a random glitch.

## 17. Example: Graph Changes Due to Dynamic Version

Suppose `build.gradle` declares:

    dependencies {
        implementation 'com.example:json-core:3.+'
    }

On day one, the repository has versions `3.4.0` and `3.5.0`. Gradle picks `3.5.0`. A week later, version `3.6.0` is published. When the cache expires or a build uses `--refresh-dependencies`, Gradle may pick `3.6.0`.

Source code has not changed, yet:

    Run A: json-core:3.5.0
    Run B: json-core:3.6.0

If `3.6.0` changes API or behavior, test results and artifacts can differ. Control this by choosing an explicit version or using dependency locking to record the selected version. When wanting to upgrade, update the lockfile and review the diff intentionally.

## 18. Example: Graph Changes Due to SNAPSHOT Metadata

Suppose an application depends on `catalog-api:2.4.0-SNAPSHOT`. On the first deploy, the snapshot's POM depends on `shared-core:1.8`. On a later deploy, the `catalog-api` team updates its POM to use `shared-core:2.0` and redeploys the same logical version.

Two resolutions might be:

    Run A:
      catalog-api:2.4.0-SNAPSHOT (timestamp A)
        +----> shared-core:1.8

    Run B:
      catalog-api:2.4.0-SNAPSHOT (timestamp B)
        +----> shared-core:2.0

The application's POM did not change, but the transitive dependency graph changed. For release builds needing repeatability, use an immutable release version of `catalog-api` instead of `SNAPSHOT`. If a development build requires `SNAPSHOT`, record the exact timestamped build or artifact checksum used.

## 19. Example: Graph Changes Due to Profile or Environment

A POM has a profile adding an implementation based on environment:

    <profiles>
        <profile>
            <id>cloud</id>
            <activation>
                <property>
                    <name>deploymentTarget</name>
                    <value>cloud</value>
                </property>
            </activation>
            <dependencies>
                <dependency>
                    <groupId>com.example</groupId>
                    <artifactId>cloud-storage-client</artifactId>
                    <version>4.2.0</version>
                </dependency>
            </dependencies>
        </profile>
    </profiles>

The command:

    mvn verify -DdeploymentTarget=cloud

produces a different dependency graph than running without passing the property. Source and POM are unchanged, yet the build environment requested a different configuration.

This may be valid design. To reproduce, record properties and profiles used in each build rather than saving only the commit.

## 20. Workflow for Diagnosing Graph Drift

When two builds of the same commit produce different dependency graphs, proceed in order:

1. **Confirm same source:** compare commit and working tree.
2. **Confirm same tools:** wrapper, Maven/Gradle version, JDK, and toolchain.
3. **Confirm same configuration:** profiles, properties, environment variables, init scripts, settings, and version catalog.
4. **Export the graph:** use `dependency:tree` or `dependencies`/`dependencyInsight`.
5. **Find changed nodes:** which modules were added, removed, or changed version/variant?
6. **Trace paths:** which dependency pulled that node in and which metadata requested that version?
7. **Check repositories:** did URLs, mirrors, content filters, metadata, or artifacts change?
8. **Check selectors:** are dynamic versions, ranges, `SNAPSHOT`s, or changing modules in use?
9. **Check caches:** do the two machines have different cache states or refresh policies?
10. **Choose controls:** pin versions, lock dependencies, pin plugins, use immutable repositories, or verify checksums.

Do not immediately wipe all caches when seeing a differing graph. Doing so can change the result again and destroy evidence. Save dependency reports, effective configuration, and logs before refreshing caches.

## 21. Designing a Pipeline for Repeatable Dependency Graphs

A pipeline can increase reliability by:

- Using explicit versions for dependencies and plugins in release builds.
- Avoiding dynamic versions, version ranges, and `SNAPSHOT`s in release builds.
- Using Gradle dependency locking for important configurations.
- Using dependency verification to check checksums/signatures.
- Managing versions via Maven BOM/`dependencyManagement` or Gradle platform/version catalog.
- Pinning repositories and mirrors, and scoping module sources.
- Disallowing overwriting release artifacts.
- Committing wrappers and toolchain configurations.
- Recording profiles, properties, and environment variables affecting dependencies.
- Saving the dependency graph or dependency report as a CI artifact.
- Running builds from clean workspaces to catch reliance on personal caches.

For Maven, which lacks a built-in lockfile under the same model as Gradle, combine version pinning, `dependencyManagement`, immutable repositories, Enforcer, and saving resolution reports. For Gradle, lockfiles pin versions, though plugin versions, verification metadata, and repository policies are still needed for fuller control.

## 22. Repeatable Dependency Resolution vs. Reproducible Artifacts

The two concepts are related but not identical:

### Repeatable Dependency Resolution

The same build inputs and configuration will select the same modules, versions, and variants. Lockfiles, fixed versions, repository policies, and stable metadata support this goal.

### Reproducible Artifact Build

The same inputs will produce the same artifact content. Beyond the dependency graph, the result also depends on:

- Compiler and JDK.
- Plugin and build tool versions.
- Timestamps embedded in archives.
- File ordering inside archives.
- Locale, timezone, and environment variables.
- Generated source and resources.
- Build info written into the manifest.

An identical dependency graph is a necessary condition, not a sufficient one, to guarantee two JARs have identical checksums. All inputs and packaging must be controlled if byte-level reproducible artifacts are required.

## 23. Common Mistakes When Pinning Dependencies

### Pinning Only Direct Dependencies

Transitive dependencies can still use dynamic selectors or mutable metadata. Inspect the entire graph and use appropriate locking or version management.

### Having a Lockfile While Release Repositories Allow Overwrites

A lockfile records versions; it does not automatically guarantee artifact bytes stay unchanged. Use immutable repositories and dependency verification.

### Pinning Only the Version Catalog

A version catalog manages aliases and declared versions, but does not automatically lock all transitive dependencies. Combine it with dependency locking when needed.

### Updating Lockfiles Without Review

Lockfiles can alter many nodes at once. Inspect the diff, trace new versions, and run tests before committing.

### Comparing Only `runtimeClasspath`

Compile, test, `annotationProcessor`, plugins, and other configurations can have separate graphs. Compare the exact configuration used by the task.

### Using a Stale Cache as Proof of Repeatability

A personal machine may build green thanks to a cache while a clean machine cannot resolve the same dependencies. Verify on a fresh workspace with the recorded configuration.

## 24. Control Matrix for Graph Drift Sources

| Source of Change | Symptom | Control Measure |
|---|---|---|
| Dynamic version | Selected version increases over time | Pin versions or use dependency locking |
| Version range | Repository gets a new version in range | Pin explicit versions, review upgrades |
| SNAPSHOT/changing module | Content at same coordinates changes | Use immutable releases, record timestamp/checksum |
| POM/module metadata changes | Transitive dependencies added or altered | Disallow release overwrites, verify metadata |
| Repository order/mirror | Same coordinates come from another source | Pin repositories, filters, and mirrors |
| Conflict rule/BOM/constraint | Selected version changes | Manage centrally and review rules |
| Variant attributes | Different variant chosen by JVM/OS/usage | Pin toolchain and consumer attributes |
| Plugins/build logic | Graph or resolution rules change | Pin plugins and wrapper, review build logic |
| Profile/environment | Dependency only appears in one environment | Record profiles and properties |
| Cache policy | One machine sees new metadata, another uses old cache | Configure cache explicitly, test on clean workspace |

## 25. Practical Principles

- Treat the dependency graph as a build input, not merely a side effect of source code.
- Avoid dynamic selectors and `SNAPSHOT`s in builds needing repeatability.
- Use immutable release artifacts and repositories with no-overwrite policies.
- Pin plugins, wrappers, toolchains, and build configuration.
- Use dependency locking in Gradle when you need to preserve selected versions.
- Use dependency verification to verify artifact content.
- With Maven, combine `dependencyManagement`/BOM, Enforcer, version pinning, and graph reports.
- Record profiles, settings, repositories, and attributes affecting resolution.
- Compare the same configuration and environment when investigating graph drift.
- Do not clear caches before saving evidence of the current resolution result.

A dependency graph can change even when source code does not because resolution also depends on metadata, repositories, selectors, plugins, configuration, and environment. For repeatable builds, control these inputs intentionally: pin versions, use lockfiles, verify artifacts, keep repositories immutable, and record resolution configuration. Then a commit can be rebuilt with the same dependency graph and a much stronger basis for consistent results.
