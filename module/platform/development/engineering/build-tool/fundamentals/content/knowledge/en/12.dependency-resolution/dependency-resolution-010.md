# Evaluating the Impact of Upgrading or Downgrading Library Versions

A Java project typically depends on many external libraries. When upgrading a library version, a team can gain bug fixes, new features, or security patches. However, a new version can also change APIs, behavior, transitive dependencies, JDK requirements, or configuration. Downgrading sometimes helps work around a compatibility issue, yet it can remove security patches or reintroduce outdated behavior.

Therefore, changing a library version should be treated as an engineering change affecting the entire application. You must identify which parts use the library, what the new or old version changes, how the dependency graph resolves, and which tests suffice to verify the outcome.

This lesson explains how to evaluate the impact of upgrading and downgrading libraries, how to inspect the dependency graph in Maven and Gradle, which types of compatibility to consider, and a controlled workflow for applying version changes.

## 1. Why can changing a library version affect the application?

A library is more than a single JAR file. It provides classes, interfaces, methods, data types, and resources, and may pull in many other dependencies. Application code may call the library's API directly, while other components may rely on its behavior or version.

For example, the application declares:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

The application uses Jackson to read and write JSON. Switching to a newer version can introduce changes such as:

- An older API is deprecated or removed.
- JSON processing behavior changes.
- Transitive dependencies are upgraded to different versions.
- Minimum Java version requirement increases.
- Library configuration or defaults change.
- A security vulnerability is fixed.
- A new bug or performance issue appears.

The impact is not confined to source files importing the library. Another dependency may also use that library. Consequently, changing one version can affect multiple modules in the dependency graph.

```mermaid
flowchart TD
    A["Application"] --> B["Library A"]
    A --> C["Library B"]
    B --> D["Shared library"]
    C --> D
    D --> E["Transitive dependency"]
```

If the shared library's version changes, both branches A and B can be affected even though their own source code did not change.

## 2. Upgrades and downgrades have different goals

### 2.1. Upgrade

Upgrading moves from the currently used version to a newer version.

Common reasons include:

- Fixing known bugs.
- Patching security vulnerabilities.
- Supporting newer JDKs or frameworks.
- Gaining new features.
- Improving performance or scalability.
- Updating APIs to fit new architecture.
- Staying on a vendor-supported release.

An upgrade may be small, such as `2.4.1` to `2.4.2`, or large, such as `2.x` to `3.x`. Risk levels depend on the publisher's versioning practices and actual change contents.

### 2.2. Downgrade

Downgrading moves from the currently used version to an older version.

Reasons that may arise include:

- A new version causes runtime failures.
- A plugin or framework is not yet compatible.
- A regression affects critical functionality.
- A new version requires a higher JDK than the deployment environment provides.
- Restoring stable behavior temporarily while investigating a bug.

Downgrading can restore service in the short term, yet you must assess what is lost:

- Security patches may be lost.
- A bug fixed in the newer version may reappear.
- APIs or features the source code already uses may no longer exist.
- Transitive dependencies may revert to older versions.
- The older version may no longer be supported.

A downgrade should have an explicit rationale, a bounded impact scope, and a plan to return to a supported version.

## 3. Understanding version numbers before changing them

Many Java libraries follow conventions close to Semantic Versioning (SemVer), commonly formatted as:

```text
MAJOR.MINOR.PATCH
```

Under SemVer:

- MAJOR: incompatible changes to the prior public API.
- MINOR: new functionality added in a backward-compatible manner.
- PATCH: backward-compatible bug fixes.

For example, for a library adhering to SemVer:

| Change | Example | SemVer expectation |
|---|---|---|
| Patch | 2.4.1 → 2.4.2 | Bug fixes, preserves compatibility |
| Minor | 2.4.1 → 2.5.0 | Adds backward-compatible features |
| Major | 2.4.1 → 3.0.0 | May contain incompatible changes |

However, **not every Java library strictly follows SemVer**. Some projects use custom versioning schemes; versions can carry suffixes such as `alpha`, `beta`, `rc`, `SNAPSHOT`, or build metadata. Some libraries also change behavior in minor or patch releases.

Therefore, do not judge safety based solely on version numbers. Always read release notes, changelogs, migration guides, and publisher compatibility policies.

### 3.1. A newer version is not automatically better in every situation

A new version can fix many bugs while simultaneously:

- Dropping support for older JDKs.
- Changing APIs.
- Altering defaults.
- Upgrading transitive dependency versions.
- Requiring configuration updates.
- Introducing a regression in a specific usage scenario.

Likewise, an older version may be stable in the current environment yet lack security patches. Weigh benefits, risks, and operational requirements rather than blindly picking the highest version number.

## 4. Types of compatibility to evaluate

A library can be compatible in one dimension while incompatible in another. Evaluate at least the following categories.

### 4.1. Source compatibility

Source compatibility answers the question: does existing source code still compile against the new library version?

Changes that can break source compilation include:

- Deleting or renaming a class, method, or field.
- Changing parameter types or return types.
- Changing generic types.
- Narrowing visibility from `public` to `protected` or `private`.
- Adding an abstract method to an interface that existing implementations do not implement.
- Changing packages or module exports.

For example, the old version has:

```java
public class ReportClient {
    public String fetchReport(String id) {
        return "";
    }
}
```

The new version renames the method to `getReport`:

```java
public class ReportClient {
    public String getReport(String id) {
        return "";
    }
}
```

Source code calling `fetchReport` will not compile against the new version until updated.

### 4.2. Binary compatibility

Binary compatibility answers the question: does previously compiled bytecode continue to link cleanly against the new library version?

Sometimes application source code compiles after an update, yet another precompiled module or plugin fails at runtime.

Common runtime errors include:

| Error | Typical meaning |
|---|---|
| `NoSuchMethodError` | Bytecode invokes a method that does not exist in the loaded version |
| `NoSuchFieldError` | A field referenced by bytecode is missing or incompatible |
| `AbstractMethodError` | An implementation lacks an abstract method required at runtime |
| `IncompatibleClassChangeError` | Class/interface structure changed in an incompatible way |
| `NoClassDefFoundError` | The JVM cannot load a required class at runtime |

For example, a module was compiled against an old method. Swapping in the new library JAR without recompiling that module can trigger `NoSuchMethodError` at runtime.

Therefore, when upgrading a library, rebuild all dependent modules and verify the final artifacts.

### 4.3. Behavioral compatibility

A library can preserve method names and signatures while changing outputs or behavior.

Examples:

- Default timeouts change.
- Handling of `null` values changes.
- Element ordering in results is no longer guaranteed.
- Parsers become stricter.
- Retries become enabled by default.
- Default encoding or timezone changes.
- An exception is thrown where an empty value used to be returned.

Code may compile and the application may start, yet business results differ. This is why tests must cover the behavior the application actually relies on, not just verify compilation succeeds.

### 4.4. Runtime and JDK compatibility

A newer library version may require a higher Java release.

For instance, an application runs on Java 11, yet a new library version supports only Java 17. Even if application source code does not change, a Java 11 runtime may be unable to load class files or may lack required APIs.

Check:

- Minimum Java version of the library.
- Class file major version.
- Java SE APIs used.
- JDK/toolchain used for building.
- Actual runtime in deployment environments.

### 4.5. Configuration and integration compatibility

A library can rename properties, configuration file formats, default values, protocols, or initialization patterns.

Examples:

- Property renames in application properties.
- Changes in TLS configuration.
- Changes in default endpoints.
- Package renames in the module system.
- Schema or data format changes.
- Changes in framework integration.

Read the migration guide and identify which config files, deployment scripts, or initialization code must be updated.

### 4.6. Performance and resource compatibility

A new version can improve performance yet also increase memory usage, thread counts, connection counts, or startup time.

For libraries on critical execution paths, evaluate:

- CPU and memory.
- Allocations and garbage collection.
- p95/p99 latency.
- Connection pools.
- Thread usage.
- Throughput.
- Startup time.

Do not treat publisher benchmarks as sufficient proof for your application's workload. Measure under scenarios resembling production.

### 4.7. Security and licensing

Upgrades can fix CVEs or add protections. Downgrades can reintroduce patched vulnerabilities.

Beyond security, a new version can change its license or add dependencies with different licenses. When releasing a product, review both direct and transitive dependencies.

## 5. Impact on the dependency graph

A version change can alter more than a single JAR.

Suppose the application has two dependencies:

```mermaid
flowchart TD
    A["Application"] --> B["client-library 1.8"]
    A --> C["report-library 3.2"]
    B --> D["http-core 4.9"]
    C --> E["http-core 5.1"]
```

Two libraries request different versions of `http-core`. The build tool must resolve the conflict using its rules.

When upgrading `client-library` to `2.0`, the dependency graph may become:

```mermaid
flowchart TD
    A["Application"] --> B["client-library 2.0"]
    A --> C["report-library 3.2"]
    B --> D["http-core 5.1"]
    C --> D
```

The selected version of `http-core` can change even though the application did not alter its direct declarations for `http-core`.

Impacts can include:

- API changes in transitive dependencies.
- Changes in selected versions due to conflict resolution.
- Added or removed dependencies.
- Changes to the runtime classpath.
- Conflicts between libraries bundling the same API.
- Changes in licenses or security advisories.

Therefore, after changing a dependency, re-inspect the dependency graph rather than looking solely at the edited version line.

## 6. How to inspect the dependency graph in Maven

Maven uses dependency mediation to choose a version when an artifact is requested along multiple branches. The nearest definition rule generally applies; at equal distance, declaration order can affect the result. `dependencyManagement` or BOMs can also govern versions.

### 6.1. Viewing the entire dependency tree

Run:

```bash
./mvnw dependency:tree
```

This command reveals direct and transitive dependencies. After upgrading or downgrading a version, compare before-and-after outputs to spot which libraries changed.

### 6.2. Filtering for a specific dependency

```bash
./mvnw dependency:tree -Dincludes=org.example:client-library
```

You can use `groupId` and `artifactId` to focus on a specific module or library.

### 6.3. Viewing the effective POM

```bash
./mvnw help:effective-pom
```

The effective POM displays the final configuration after inheriting parent POMs, profiles, and `dependencyManagement`. This helps when versions are centrally managed or overridden in a parent module.

### 6.4. Detecting non-convergent dependencies

The Maven Enforcer Plugin can use the `dependencyConvergence` rule to detect when a dependency appears at multiple versions in the graph.

Example configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>dependency-convergence</id>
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
```

This rule detects inconsistencies. It does not by itself prove the selected version is behaviorally compatible; the team still needs to test.

## 7. How to inspect the dependency graph in Gradle

Gradle provides the `dependencies` and `dependencyInsight` tasks to explain selected versions.

### 7.1. Viewing dependencies of a configuration

Runtime classpath example:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Compile classpath:

```bash
./gradlew dependencies --configuration compileClasspath
```

Test runtime:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
```

Different configurations can have different graphs. A test-only library may not appear in `runtimeClasspath`.

### 7.2. Seeing why a version was selected

```bash
./gradlew dependencyInsight --dependency client-library --configuration runtimeClasspath
```

Output helps determine:

- Which branch requested the dependency.
- Which version was selected.
- Whether conflict resolution or constraints applied.
- Which rule selected the dependency.
- Which module pulls the dependency into the graph.

This tool is helpful when upgrading a library yet the actual version does not match the declared version.

### 7.3. Checking after an update

After changing a version:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency client-library --configuration runtimeClasspath
./gradlew test
```

If the project enables dependency locking, intentionally update lock state and review the lockfile:

```bash
./gradlew build --write-locks
git diff -- gradle.lockfile
```

Do not update a lockfile without inspecting which transitive dependencies changed.

## 8. Reading release notes and migration guides

Before changing versions, gather information from the library's official sources.

Documents to review include:

- Release notes for every relevant release.
- Changelogs.
- Migration guides.
- Breaking changes.
- List of fixed or remaining CVEs.
- Java version requirements.
- Compatibility matrices with frameworks or plugins.
- Known issues and the publisher's issue tracker.

Do not read only the target version's notes. When jumping across multiple major versions, you may need to read migration guides for each intermediate major version.

For example, moving from `1.x` to `4.x` can span changes in `2.x`, `3.x`, and `4.x`. Mandatory migration steps may have been introduced in intermediate releases.

A change assessment checklist table can be helpful:

| Question | What to determine |
|---|---|
| Are there breaking changes? | APIs, packages, methods, interfaces, behavior |
| Did the Java baseline change? | Minimum JDK and class file version |
| Did transitive dependencies change? | Added, removed, or re-versioned modules |
| Did configuration change? | Property names, defaults, formats, protocols |
| Are there security patches? | CVEs, advisories, mitigations |
| Are migrations required? | Schemas, data formats, initialization |
| Are there known issues? | Regressions, memory leaks, deadlocks, compatibility |

If documentation is unclear, experiment on a separate branch or small module before making broad changes.

## 9. Evaluation workflow before upgrading

A version change should begin by defining scope.

### Step 1: Identify the reason for changing

Document the goal clearly:

- Which bug is being fixed?
- Which vulnerability is being patched?
- Which feature is needed?
- Is new JDK support required?
- Has a dependency reached end of support?

Without a concrete goal, it is hard to weigh the change's benefits against its risks.

### Step 2: Locate where the dependency is declared

The dependency may reside in:

- A module's build file.
- A parent POM or `dependencyManagement`.
- A Maven BOM.
- A Gradle version catalog.
- A Gradle platform or constraint.
- A plugin or build logic.
- A transitive dependency from another library.

Find where the version is managed before editing. If the version comes from a BOM, editing a dependency line in a module may not change the version as expected.

### Step 3: Determine scope of usage

Locate where source code calls the API, where tests use the library, and which modules depend on it.

Distinguish:

- Direct dependency.
- Transitive dependency.
- Compile-time dependency.
- Runtime dependency.
- Test-only dependency.
- Dependency exposed through a library's public API.

This identifies which modules and classpaths need testing.

### Step 4: Read changes between current and target versions

Assess breaking changes, migration steps, JDK baseline, security fixes, and the dependency graph.

### Step 5: Keep changes narrow in scope

When possible, upgrade one library or one cohesive group of related libraries in a separate change. Avoid mixing unrelated upgrades in a single commit, as that makes isolating test failure causes harder.

### Step 6: Inspect the dependency graph

Use Maven `dependency:tree` or Gradle `dependencies`/`dependencyInsight`. Verify actual versions, transitive dependencies, and conflict resolution.

### Step 7: Build and test

Run compilation, unit tests, integration tests, packaging, and tests covering changed APIs or behaviors.

### Step 8: Review artifacts and environment

Verify whether JARs, runtime classpaths, Java baseline, configuration, or deployment steps are impacted.

## 10. Testing strategy after upgrading or downgrading versions

Not every library requires the same level of testing. Focus on how the application uses it and the impact if behavior changes.

### 10.1. Compile tests

Verify that source code still compiles against the new or old API. This step detects source incompatibilities.

### 10.2. Unit tests

Test functions or classes that directly call the library. Add tests for edge cases such as nulls, empty inputs, timeouts, exceptions, or invalid values.

### 10.3. Integration tests

Verify interactions with real systems or production-like environments:

- Databases.
- HTTP services.
- Message brokers.
- File systems.
- Authentication providers.
- Serialization/deserialization.

This is where many behavioral or protocol shifts are caught.

### 10.4. Contract tests

If the library communicates with external services or APIs, verify request/response contracts, schemas, status codes, headers, and error handling.

### 10.5. Regression tests

Re-run existing critical tests to confirm legacy functionality still works. Do not test only the new features introduced by the library release.

### 10.6. Performance tests

For libraries affecting critical execution paths, compare throughput, latency, memory, and CPU before and after.

### 10.7. Testing on the minimum supported runtime

If the new version requires a different JDK or alters class files, run the application on the lowest Java release supported by the product.

A build succeeding on a newer JDK does not guarantee the artifact runs on an older runtime.

## 11. Evaluating the impact of downgrading

Downgrading is often used as a temporary mitigation when a new version causes a regression. However, it requires more careful inspection than simply reverting a version number.

### 11.1. Check APIs used by source code

If source code was updated to use new APIs, the older version may no longer provide them. You will need to:

- Revert related source code changes.
- Use APIs compatible with the older version.
- Or choose an intermediate version supporting current needs.

### 11.2. Check transitive dependencies

An older version may pull in older transitive dependencies. Some of those dependencies might:

- Have publicly disclosed vulnerabilities.
- Be incompatible with the current JDK.
- Be incompatible with other library versions.
- Have been removed from internal repositories.

Re-inspect the entire graph after downgrading.

### 11.3. Check data already written by the newer version

Some libraries change serialization formats, schemas, or data structures. If the newer version already wrote data in the new format, the older version may fail to read it.

Examples to review:

- Database migrations.
- JSON/XML schemas.
- Cache formats.
- Serialized Java objects.
- Index or metadata files.
- Queue message formats.

Downgrading code does not automatically reverse data changes. Confirm whether existing data remains compatible with the older version.

### 11.4. Check security and support

If downgrading to avoid a bug, document clearly:

- Reason for downgrading.
- Which vulnerabilities or patches are affected.
- Mitigations in place.
- Owner responsible for follow-up.
- Criteria for upgrading back.
- Review deadline.

Never keep a version with known vulnerabilities solely because it builds without an explicit risk decision.

## 12. SemVer does not replace testing

Suppose a publisher follows SemVer and releases `2.4.2` as a bug fix. That sets an expectation of compatibility, yet does not prove a specific application will be unaffected.

A patch release can still change outcomes in cases previously handled incorrectly. For instance, a parser bug fix might reject malformed data that the application previously accepted by accident.

Similarly, a minor release can add APIs while altering defaults or edge-case handling.

Treat SemVer as a signal guiding evaluation, not a guarantee that replaces testing.

## 13. Centralizing versions with BOMs and version catalogs

When multiple modules share libraries, avoid scattering version declarations.

### 13.1. Maven BOM

Maven can import a BOM inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.3</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Modules declare Jackson dependencies without repeating versions. When upgrading the BOM, test all modules using components from the BOM because multiple dependencies can change versions together.

### 13.2. Gradle Version Catalog

In `libs.versions.toml`:

```toml
[versions]
jackson = "2.18.3"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
```

In `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.jackson.databind)
}
```

A version catalog centralizes versions and aliases. When editing a version in the catalog, every module referencing the corresponding alias can be affected. Inspect all consumers, not just the module you are editing.

## 14. Dependency locking and controlling resolved versions

A Gradle project can use dependency locking to keep selected versions fixed for locked configurations.

Enable locking:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Write lock state after an intentional update:

```bash
./gradlew build --write-locks
```

When upgrading a dependency, review both build files and `gradle.lockfile`. The lockfile can reveal transitive dependency shifts even when direct declaration lines remain unchanged.

Dependency locking preserves resolved versions; it does not prove those versions are safe or compatible. You still need to read release notes, check security advisories, and run tests.

In Maven, use `dependencyManagement`/BOMs, Enforcer rules, and `dependency:tree` to manage and detect conflicts. Those tools are not wholly equivalent to a Gradle lockfile.

## 15. Handling conflicts when upgrading dependencies

When two dependencies request different versions of the same module, the build tool must select a version or fail according to its rules.

For example:

```mermaid
flowchart TD
    A["Application"] --> B["library-A"]
    A --> C["library-B"]
    B --> D["common-core 1.8"]
    C --> E["common-core 2.1"]
```

Do not add exclusions or forced versions arbitrarily just to get the build passing. Determine:

- Are both libraries compatible with the same version of `common-core`?
- Which version does the publisher recommend?
- Is there an official BOM or platform?
- Do both `library-A` and `library-B` need to be upgraded?
- Are there integration tests covering shared call paths?

In Gradle, `dependencyInsight` explains the selected version. In Maven, `dependency:tree` reveals dependency paths and mediation.

## 16. Safe rollout workflow for version changes

A practical workflow to follow:

```mermaid
flowchart TD
    A["Identify reason for version change"] --> B["Read release notes and migration guide"]
    B --> C["Identify affected modules and used APIs"]
    C --> D["Update version in management config"]
    D --> E["Inspect dependency graph"]
    E --> F["Compile and run tests"]
    F --> G["Integration, regression, and performance tests"]
    G --> H{"Results pass?"}
    H -->|No| I["Investigate, adjust, or roll back"]
    H -->|Yes| J["Review artifact and roll out in stages"]
    J --> K["Monitor post-deployment"]
```

Keep version changes in a clearly scoped commit or pull request. Record:

- Old and new versions.
- Reason for the change.
- Relevant release notes or advisories.
- Changed transitive dependencies.
- Test results.
- Remaining risks.
- Rollback plan in case of issues.

For critical systems, roll out in stages or via canary to observe behavior before broad deployment.

## 17. Rolling back when a new version causes errors

If a new version causes an incident, rollback must restore both the dependency graph and related configuration.

Steps:

1. Confirm whether the error relates to the new library via logs, stack traces, and reproduction.
2. Identify the most recent stable version and its dependency graph.
3. Restore the version in the BOM, version catalog, build file, or constraint.
4. Update the lockfile if the project uses locking.
5. Rebuild all dependent modules.
6. Run minimum test suites and smoke tests.
7. Check whether data or schemas were modified by the new version.
8. Redeploy the verified artifact.
9. Record the root cause and long-term remediation plan.

Rollback is not always as simple as changing the version number back. If the newer version ran data migrations or wrote data in a new format, verify data compatibility before restoring.

## 18. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Compile fails after major version upgrade | APIs changed or were removed | Read migration guide and update code |
| Runtime fails with `NoSuchMethodError` | Binary incompatibility or runtime loaded wrong version | Check runtime classpath and dependency graph |
| Tests pass yet production fails | Missing integration tests or config/runtime differences | Add production-like tests and check rollout |
| Upgrading one library changes several other library versions | Transitive dependencies or conflict resolution changed | Compare `dependency:tree`/`dependencyInsight` |
| Downgrading drops security patches | Older version contains fixed CVEs | Assess risk, find compatible patch or mitigation |
| Build fails on older JDK | New library version raised Java baseline | Pick compatible version or upgrade runtime per plan |
| Version edited yet build picks another version | BOM, constraint, lockfile, or dependency mediation overrides | Check effective POM or `dependencyInsight` |
| Runtime still fails after downgrade | New APIs still used in source or data format changed | Revert code/migrations accordingly and inspect data |
| Patch update changes behavior | SemVer does not guarantee all application edge cases | Run regression tests matching actual usage |
| Lockfile changes extensively | Upgrading parent dependency shifted graph broadly | Review each change and split upgrades into smaller batches |

## 19. Technical checklist for a version change

Before merging a dependency change, verify:

- [ ] There is a concrete reason for the upgrade or downgrade.
- [ ] Release notes and migration guides have been read.
- [ ] Modules directly using the library have been identified.
- [ ] JDK and class file version requirements have been checked.
- [ ] Before-and-after dependency graphs have been inspected.
- [ ] Actual selected versions have been verified.
- [ ] API, binary, behavioral, and configuration compatibility have been evaluated.
- [ ] Relevant CVEs and licenses have been checked.
- [ ] Compilation, unit tests, and appropriate integration tests have passed.
- [ ] Artifacts and runtime classpath have been verified.
- [ ] Lockfiles or BOMs/version catalogs have been updated if needed.
- [ ] A rollback and post-deployment monitoring plan is in place.

This checklist supports review and does not replace understanding the specific library and the features your application relies on.

## 20. Key takeaways

- Upgrading versions can deliver patches, features, and improvements, yet can also alter APIs, behavior, dependency graphs, or minimum JDK requirements.
- Downgrading versions can restore compatibility, yet risks losing security patches and features.
- SemVer is a useful convention when followed by publishers, not an absolute guarantee.
- Evaluate source, binary, behavioral, runtime, configuration, performance, and security compatibility.
- Changing one direct dependency can cause multiple transitive dependencies to change.
- Maven `dependency:tree` and `effective-pom` reveal the graph and final configuration.
- Gradle `dependencies` and `dependencyInsight` show the graph and why versions were chosen.
- Release notes and migration guides are essential sources before major version upgrades.
- Test compilation, unit, integration, contract, regression, and performance aspects according to impact.
- BOMs, version catalogs, constraints, and lockfiles help manage versions but do not replace testing.
- Downgrades require checking APIs, transitive dependencies, security, and data compatibility.
- Rollback must restore both the dependency graph and any related configuration or data changes.

## 21. Self-check

1. Why can upgrading one direct dependency alter multiple transitive dependencies?
2. How do source compatibility and binary compatibility differ?
3. What kind of problem does `NoSuchMethodError` typically indicate?
4. Why can behavior change even when APIs remain unchanged?
5. How does SemVer help assess upgrade risk, and what are its limitations?
6. What should be checked when a new version raises the Java baseline?
7. How do Maven `dependency:tree` and Gradle `dependencyInsight` help?
8. Why should you not downgrade merely to make a build pass without evaluating security?
9. Why run integration tests after upgrading database or HTTP libraries?
10. In what situations can rollback be more complex than reverting a version in the build file?
11. How do BOMs and version catalogs help manage version changes?
12. What information should be included in a dependency upgrade pull request?

When you can state the reason for a change, predict its impact on APIs and the dependency graph, test at the right scope, and prepare a rollback plan, you have mastered how to evaluate library upgrades and downgrades in Java projects.
