# Preventing Unintended SNAPSHOT Dependencies in Stable Releases

A stable release must be built from dependencies with released versions and reproducible contents. If a library depends directly or transitively on a `-SNAPSHOT` module, builds may fetch different contents at two different times even when dependency coordinates remain unchanged. When that happens, the same source revision can produce different artifacts, making build reproduction, debugging, and user support difficult.

The reliable control is to inspect **the entire resolved dependency graph** before releasing. Maven has the `requireReleaseDeps` rule in Maven Enforcer; Gradle can use a task inspecting components in `ResolutionResult`. Policies should also cover dynamic versions such as `1.+` and version ranges, because they can select a SNAPSHOT even when the declaration line omits that suffix.

This lesson belongs to the **SNAPSHOT and release** chapter in the workflow for distributing JVM libraries to Maven Central. The goal is to establish guardrails for stable releases, still allow teams to use SNAPSHOTs intentionally during integration, and detect unstable dependencies before packaging or publishing.

After this lesson, you can:

- Explain why SNAPSHOT dependencies are unsuitable for stable releases.
- Distinguish SNAPSHOT versions, dynamic versions, and transitive dependencies.
- Configure Maven Enforcer to block direct SNAPSHOTs, transitive SNAPSHOTs, and SNAPSHOT parent POMs.
- Inspect Gradle's dependency graph using `ResolutionResult` and `ModuleComponentIdentifier`.
- Understand the limitations of dependency locking and dependency verification when handling SNAPSHOTs.
- Place release gates in CI/CD and handle detected SNAPSHOT dependencies.

## 1. Why Do Stable Releases Need Stable Dependencies?

Maven defines SNAPSHOT as a development version representing the latest state of a working branch. The same coordinates such as `com.acme:codec-core:2.1.0-SNAPSHOT` can be republished with new contents. A release version such as `2.1.0` is expected to retain identical contents after publication.

For example, the `billing-service` application uses:

~~~text
com.acme:billing-api:4.2.0
└── com.acme:codec-core:2.1.0-SNAPSHOT
~~~

Today's build might resolve a `codec-core` build containing commit A. Tomorrow, the `codec-core` team republishes the same SNAPSHOT version with commit B. A later build may pull different contents even though `billing-service` did not change its POM or build script.

This creates risks:

- **Non-reproducibility:** the same source revision yields different dependency bytes depending on resolution time.
- **Harder incident investigation:** GAV alone cannot identify the exact SNAPSHOT contents used.
- **Uncertain compatibility:** dependency APIs or runtime behavior may change between two builds.
- **Difficult provenance verification:** released artifacts are no longer tied to an immutable set of release dependencies.
- **Harder rollback:** rebuilding the same application version may fail to reproduce the exact old dependencies.

Therefore, stable releases must lock the dependency graph to known release versions. This guardrail must also check transitive dependencies, because a direct dependency's POM may pull in a SNAPSHOT that the project did not declare directly.

## 2. Distinguishing SNAPSHOT, Release, and Dynamic Versions

| Version Type | Example | Property | Stable Release Policy |
| --- | --- | --- | --- |
| Fixed release | `2.1.0` | Version contents expected not to change | Allowed after review |
| SNAPSHOT | `2.2.0-SNAPSHOT` | Can be republished with new contents | Block |
| Prefix dynamic version | `2.+`, `2.1.+` | Result can change when repository gets a newer version | Block or replace with specific version |
| Version range | `[2.0,3.0)` | Can pick different matching versions across resolutions | Block or restrict explicitly via release policy |
| Maven placeholder | `LATEST`, `RELEASE` | Asks repository to pick version at build time | Block |
| Dependency marked changing | `2.1.0` with `changing=true` | Same version can change contents per repository policy | Review and block per policy |

SNAPSHOT is a common type of changing version. Gradle recognizes Maven versions ending in `-SNAPSHOT` as changing by default. Gradle also allows marking a normal dependency version as changing via dedicated configuration.

Dynamic versions are a separate concern. A declaration `1.+` may resolve to a release version today, yet tomorrow pick another version. It is not necessarily a SNAPSHOT, yet still undermines build reproducibility. Conversely, a version range could select `1.2-SNAPSHOT` if that version is the highest matching candidate.

Therefore, establish two rules:

1. Do not allow SNAPSHOT components in a release's dependency graph.
2. Do not use dynamic selectors in release dependency declarations; prefer explicit versions and controlled updates.

Gradle describes version ranges and dynamic selectors in [Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html). Apache Maven Enforcer provides dedicated rules to block dynamic dependency versions, including SNAPSHOT, ranges, `LATEST`, and `RELEASE`.

## 3. SNAPSHOTs on Central Portal and Stable Releases

Central Publisher Portal currently supports publishing `-SNAPSHOT` separately. Publishers must enable SNAPSHOT permissions for the corresponding namespace. SNAPSHOT builds are stored in a dedicated snapshot repository without the same immutability guarantees and validation workflow as public releases; SNAPSHOT data is cleaned up after a current window of 90 days.

This means projects can use the Portal for both SNAPSHOTs and releases, yet must keep the two flows clearly separated:

| Flow | Purpose | Rule |
| --- | --- | --- |
| Development/SNAPSHOT | Let teams or consumers test in-development versions | Can republish same coordinates; not treated as a stable release |
| Stable release | Distribute official versions to consumers | Block SNAPSHOT dependencies, use explicit versions, and run release gates |

Do not put a `-SNAPSHOT` component into the regular release publishing flow. Sonatype describes how to publish SNAPSHOTs via Central Portal in separate documentation; the snapshot workflow behaves differently and does not replace dependency checks for stable releases.

Sources: [Sonatype Central — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) and [Does the Portal support SNAPSHOT releases?](https://central.sonatype.org/faq/snapshot-releases/).

## 4. Blocking SNAPSHOT Dependencies in Maven with Enforcer

Apache Maven Enforcer Plugin provides the `requireReleaseDeps` rule. This rule inspects dependencies and fails the build if any SNAPSHOT is found. By default, the rule checks both transitive dependencies (`searchTransitive=true`) and SNAPSHOT parent POMs (`failWhenParentIsSnapshot=true`).

Example configuration in `pom.xml`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>3.7.0</version>
            <executions>
                <execution>
                    <id>enforce-release-dependencies</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <requireReleaseDeps>
                                <message>
                                    Stable release must not depend on SNAPSHOT artifacts.
                                </message>
                                <searchTransitive>true</searchTransitive>
                                <onlyWhenRelease>true</onlyWhenRelease>
                                <failWhenParentIsSnapshot>true</failWhenParentIsSnapshot>
                            </requireReleaseDeps>
                        </rules>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Key settings:

- `searchTransitive=true`: checks transitive dependencies; this is the default, yet declaring it explicitly makes the policy clear to reviewers.
- `onlyWhenRelease=true`: applies the rule only when the project version is not a SNAPSHOT. This lets development branches keep using SNAPSHOTs intentionally.
- `failWhenParentIsSnapshot=true`: rejects SNAPSHOT parent POMs; this is also the default.
- `message`: clearly explains why the build was blocked.

Bind the execution to the `validate` phase to check early in the lifecycle. Both `mvn verify` and `mvn deploy` run through this phase.

### How Does the Check Rule Work?

Suppose the project's POM only declares a release dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>billing-api</artifactId>
        <version>4.2.0</version>
    </dependency>
</dependencies>
~~~

Yet `billing-api:4.2.0`'s POM declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>codec-core</artifactId>
        <version>2.2.0-SNAPSHOT</version>
    </dependency>
</dependencies>
~~~

`requireReleaseDeps` detects the SNAPSHOT in the dependency graph and fails the build. Having a direct dependency with a release version is not enough to guarantee a stable dependency graph.

### When to Use includes and excludes?

The rule supports `includes` and `excludes` to narrow which components are checked. Patterns have the form:

~~~text
groupId:artifactId:version:type:scope
~~~

Wildcards can be used. However, do not exclude a SNAPSHOT merely to make the pipeline turn green. If an exception is genuinely necessary, document the reason, owner, expiration, and replacement plan. Public releases should avoid relying on uncontrolled exceptions.

Documentation: [Apache Maven Enforcer — Require Release Dependencies](https://maven.apache.org/components/enforcer/enforcer-rules/requireReleaseDeps.html).

## 5. Blocking Dynamic Version Selectors in Maven

`requireReleaseDeps` checks for SNAPSHOTs already appearing in the dependency graph. To block dynamic selectors such as ranges or `LATEST`, Enforcer additionally provides the `banDynamicVersions` rule.

This rule rejects dependency versions requiring repository metadata queries to select a version, including:

- Version ranges starting with `[` or `(`.
- Placeholders `LATEST` and `RELEASE`.
- Versions ending in `-SNAPSHOT`.

You can add this rule to a release profile or a release-specific execution:

~~~xml
<rules>
    <banDynamicVersions>
        <allowSnapshots>false</allowSnapshots>
        <allowRanges>false</allowRanges>
        <allowLatest>false</allowLatest>
        <allowRelease>false</allowRelease>
    </banDynamicVersions>
</rules>
~~~

If development builds still need dynamic versions or SNAPSHOTs, activate this rule only in the release profile. Do not confuse `banDynamicVersions` with `requireReleaseDeps`: the first controls dynamic selectors, while the second inspects the resolved dependency graph including transitive dependencies.

`includes` and `excludes` lists must be reviewed carefully. Avoid broad exceptions that disable the entire guardrail.

Documentation: [Apache Maven Enforcer — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html).

## 6. Checking SNAPSHOT Dependencies in Gradle

Gradle exposes the dependency resolution graph via `ResolutionResult`. The `allComponents` property returns all resolved components in the graph, including repository modules and project components. You can filter for `ModuleComponentIdentifier` and inspect each module's version.

The example below is placed in the root `build.gradle.kts`. The task also inspects sub-modules in a multi-project build:

~~~kotlin
import org.gradle.api.GradleException
import org.gradle.api.artifacts.component.ModuleComponentIdentifier

val releaseConfigurationNames = listOf(
    "compileClasspath",
    "runtimeClasspath",
    "testCompileClasspath",
    "testRuntimeClasspath",
    "annotationProcessor",
    "testAnnotationProcessor"
)

val snapshotGuardTasks = allprojects.map { target ->
    val guard = target.tasks.register("verifyNoSnapshotDependencies") {
        group = "verification"
        description = "Fails when release configurations resolve SNAPSHOT modules."

        doLast {
            val snapshots = sortedSetOf<String>()

            releaseConfigurationNames.forEach { configurationName ->
                val configuration = target.configurations.findByName(configurationName)

                if (configuration != null && configuration.isCanBeResolved) {
                    configuration.incoming.resolutionResult.allComponents.forEach { component ->
                        val moduleId = component.id as? ModuleComponentIdentifier

                        if (moduleId != null &&
                            moduleId.version.endsWith("-SNAPSHOT", ignoreCase = true)
                        ) {
                            snapshots.add(
                                moduleId.displayName + " [configuration: " +
                                    configurationName + "]"
                            )
                        }
                    }
                }
            }

            if (snapshots.isNotEmpty()) {
                throw GradleException(
                    "Stable release must not resolve SNAPSHOT dependencies: " +
                        snapshots.joinToString(separator = System.lineSeparator())
                )
            }
        }
    }

    target.tasks.matching {
        it.name == "check" || it.name.startsWith("publish")
    }.configureEach {
        dependsOn(guard)
    }

    guard
}

tasks.register("verifyNoSnapshotDependenciesAll") {
    group = "verification"
    description = "Checks SNAPSHOT dependencies in every project."
    dependsOn(snapshotGuardTasks)
}
~~~

Run the guardrail in the release pipeline:

~~~bash
./gradlew verifyNoSnapshotDependenciesAll check
~~~

The task operates in these steps:

1. Iterates through each project in the build.
2. Finds resolvable configurations from the selected list.
3. Reads all components in `resolutionResult.allComponents`.
4. Retains components with `ModuleComponentIdentifier`.
5. Checks whether the version ends in `-SNAPSHOT`.
6. If found, reports the module coordinates and configuration for developers to address.

### Choosing Configurations to Check

The default example inspects main and test compile/runtime classpaths, plus annotation processors. If the project has integration tests, custom source sets, code generation, or custom configurations, add the corresponding configuration names.

`ResolutionResult` inspects resolved components, so the task catches transitive dependencies as well. Internal project dependencies are also traversed across the graph; when that project pulls an external SNAPSHOT, the SNAPSHOT module appears among the graph nodes.

The illustrative task focuses on project dependency configurations. It does not automatically check plugin classpaths, `buildscript` dependencies, or custom configurations not yet added to the list. For strict release policies, pin plugin versions and add checks for build-specific configurations.

The task also detects SNAPSHOTs by the `-SNAPSHOT` suffix. If a project marks a normal version as changing via `changing = true`, no suffix will appear for this task to detect. Prohibit out-of-policy changing declarations or add a dedicated check for metadata/components marked changing by the project.

API docs: [Gradle — ResolutionResult](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/result/ResolutionResult.html) and [Gradle — ModuleComponentIdentifier](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/component/ModuleComponentIdentifier.html).

## 7. Dynamic Versions in Gradle Can Select a SNAPSHOT

A dependency declared with a dynamic selector is not guaranteed to resolve only releases. For example, if a repository has versions `1.0`, `1.1`, and `1.2-SNAPSHOT`, selector `1.+` or range `[1,2)` could pick `1.2-SNAPSHOT` if it is the highest matching version.

Prefer declaring explicit versions:

~~~kotlin
dependencies {
    implementation("com.acme:codec-core:2.1.4")
}
~~~

Instead of:

~~~kotlin
dependencies {
    implementation("com.acme:codec-core:2.+")
    implementation("com.acme:codec-adapter:[2.0,3.0)")
}
~~~

If a project intentionally uses a version range, Gradle supports requesting `release` status via the `org.gradle.status` attribute on dependencies. However, that controls variant/status selection within metadata provided by the repository; it does not replace graph inspection tasks and explicit release version policies.

Example:

~~~kotlin
import org.gradle.api.attributes.Attribute

dependencies {
    implementation("com.acme:codec-core:[2.0,3.0)") {
        attributes {
            attribute(
                Attribute.of("org.gradle.status", String::class.java),
                "release"
            )
        }
    }
}
~~~

For stable releases, the easier-to-review and more reproducible choice remains a tested explicit version. Do not rely on the current cache happening to resolve a release to justify keeping a dynamic selector in a release.

## 8. Dependency Locking Is Not a Guardrail Banning SNAPSHOTs

Gradle dependency locking records resolved versions so subsequent builds use the same graph. It is useful when dynamic versions exist, yet Gradle documentation warns **against using locking with changing dependencies**, such as SNAPSHOTs, because coordinates can stay identical while artifact contents change.

Therefore:

- A lockfile does not prove the graph lacks SNAPSHOTs.
- Do not put a SNAPSHOT into lock state and treat it as a stable release.
- Use exact versions and lockfiles to improve reproducibility.
- Use graph guard tasks to detect SNAPSHOTs.
- Update lockfiles after reviewing new release dependencies.

Example enabling locking for configurations:

~~~kotlin
configurations {
    compileClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
    runtimeClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
}
~~~

After intentional dependency changes, generate/update lock state and commit lockfiles per project policy. You can run:

~~~bash
./gradlew dependencies --write-locks
~~~

Do not run lockfile updates as a way to clear SNAPSHOT errors. First replace the SNAPSHOT dependency with a tested release version.

Documentation: [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 9. Dependency Verification Also Does Not Replace a SNAPSHOT Guard

Gradle dependency verification checks checksums or signatures of downloaded artifacts. It detects contents differing from stored verification metadata, yet does not inherently enforce that SNAPSHOTs are banned.

With SNAPSHOTs, contents can change between publishes. If checksums change, verification may fail until verification metadata is updated. Updating to the new checksum does not turn a SNAPSHOT dependency into a stable release dependency.

Distinguish three control layers:

| Mechanism | Question It Answers | Does It Block SNAPSHOTs? |
| --- | --- | --- |
| Dependency graph guard | Does the resolved graph contain any SNAPSHOT module version? | Yes, if checking the right configurations |
| Dependency locking | Does the graph preserve the locked versions? | No; Gradle advises against locking changing SNAPSHOTs |
| Dependency verification | Do artifacts match trusted checksums/signatures? | No; it checks integrity, not version policy |

For releases, graph guards, dependency locking, and verification can be used together. Each mechanism addresses a distinct risk.

## 10. Placing Guardrails in CI/CD

Release gates must run before building bundles, signing artifacts, or uploading to Central Publisher Portal. If a SNAPSHOT is detected, the pipeline should halt and clearly report dependency coordinates, owning module, and affected configuration.

A pipeline can be organized as follows:

~~~mermaid
flowchart TD
    A["Checkout source revision"] --> B["Resolve dependency graph"]
    B --> C["Verify no SNAPSHOT dependencies"]
    C --> D{"Graph clean?"}
    D -->|No| E["Fail release job and report coordinates"]
    D -->|Yes| F["Run tests and quality checks"]
    F --> G["Build JAR, sources, Javadoc, and POM"]
    G --> H["Sign artifacts and generate checksums"]
    H --> I["Assemble deployment bundle"]
    I --> J["Review GAV and bundle"]
    J --> K["Upload to Central Publisher Portal"]
~~~

### Maven Pipeline

Because `requireReleaseDeps` is bound to the `validate` phase, standard commands can be used:

~~~bash
mvn -B clean verify
~~~

When releasing:

~~~bash
mvn -B clean deploy
~~~

If the project version is a release, the rule inspects the dependency graph and stops the build if a SNAPSHOT is detected. If the project version is a SNAPSHOT, `onlyWhenRelease=true` allows development branches to continue per selected policy.

### Gradle Pipeline

Make the guard task a mandatory step:

~~~bash
./gradlew verifyNoSnapshotDependenciesAll check
~~~

Only after the guard and tests succeed does the pipeline execute approved packaging or publishing tasks. If the pipeline uses custom source sets or subprojects with custom configurations, update the configuration list before treating the guard as a complete barrier.

### Release Evidence

Record the following details in the release record:

- Commit/tag that produced the artifact.
- List of resolved dependency GAVs.
- SNAPSHOT guard result.
- Maven Enforcer report or Gradle task output.
- Dependency lock state and verification metadata if used.
- Build number, toolchain, and build timestamp.

Do not store secrets, tokens, or private keys in reports. This evidence helps investigate if a release is built from an unexpected dependency graph.

## 11. Handling When the Release Gate Detects a SNAPSHOT

When Maven Enforcer or the Gradle guard reports a SNAPSHOT, do not immediately delete the rule or add an exclusion just to get the pipeline past. Identify which dependency brought the SNAPSHOT into the graph.

Process:

1. Record the SNAPSHOT GAV and the offending module/configuration.
2. Determine whether it is a direct or transitive dependency.
3. If direct, switch to a tested release version.
4. If transitive, inspect the parent dependency's POM/metadata and pick a release that does not pull a SNAPSHOT.
5. If upstream has no suitable release yet, ask upstream to publish a stable version or re-evaluate the release plan.
6. If a dynamic version picked the SNAPSHOT, replace it with an explicit version or adjust selector policies.
7. Re-resolve the graph and run the guard again.
8. Run tests, rebuild, and generate a new bundle from the same source revision once the dependency graph is clean.

Maven dependency tree example:

~~~bash
mvn dependency:tree -Dverbose
~~~

Find the SNAPSHOT module in the output and trace backward along the dependency branch leading to it. You can use the dependency plugin to filter by group/artifact when graphs are large.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency codec-core --configuration runtimeClasspath
~~~

`dependencies` shows the configuration's graph; `dependencyInsight` explains why a module version was chosen and the dependency path leading to it.

If the SNAPSHOT module comes from dependency management or constraints, also check version catalogs, platforms/BOMs, dependency constraints, and resolution rules. Changing the direct dependency declaration alone may not suffice if another constraint still selects the SNAPSHOT.

## 12. Multi-module and BOM: Checking the Right Scope

In a Maven reactor, each module can have its own dependency graph. Place the Enforcer rule in the inherited parent POM so modules apply it together; if a module does not inherit that parent, configure it in that module or its actual parent.

In a Gradle multi-project build, the sample task iterates `allprojects` and creates a guard for each project. This inspects each module rather than checking only the root aggregator. Confirm that publishable modules and custom source sets all have their configurations included in the list.

BOMs/platforms must be treated as part of the graph:

- A Maven BOM can import dependency management and indirectly introduce a SNAPSHOT into selected versions.
- A Gradle platform can supply constraints selecting a SNAPSHOT version if declared that way.
- Inspect the resolved dependency graph of consuming modules; do not read only the BOM file.
- Do not treat a BOM having a release version as proof that every dependency managed by the BOM is a release.

For multi-module releases, save guard results per component/module and halt the entire release train if any module detects an out-of-policy SNAPSHOT dependency.

## 13. Common Misconceptions

| Misconception | Reality | How to Address |
| --- | --- | --- |
| No direct SNAPSHOT declared means graph is clean | Transitive dependencies can pull SNAPSHOTs | Enable transitive checking and resolve the full graph |
| Dependency version ranges always select releases | Ranges can pick a SNAPSHOT if it matches and is highest | Use explicit versions or block dynamic selectors |
| Gradle lockfiles guarantee no SNAPSHOTs | Locking is not a ban rule; Gradle warns against locking changing versions | Combine exact versions and graph guards |
| Checksum verification makes SNAPSHOTs immutable | SNAPSHOTs can be republished with different contents | Use verification for integrity and guards for version policy |
| SNAPSHOTs only appear at runtime | They can appear in compile, annotation processor, test, or custom configurations | Check all release-relevant configurations |
| Project having a release version guarantees dependencies are also releases | Project version and dependency versions are separate concerns | Enforce project version and dependency graph separately |
| Just exclude the SNAPSHOT module to pass the build | Exclusions can alter runtime/API behavior and mask upstream errors | Only use exceptions with documented reason, owner, and expiration |
| Central Portal does not support SNAPSHOTs | Portal has a dedicated snapshot repository with separate rules and lifecycle | Separate the snapshot flow from stable releases |

## 14. Practical Exercise: Detecting a Transitive SNAPSHOT

Construct a hypothetical dependency graph:

~~~text
com.acme:billing-service:4.2.0
├── com.acme:billing-api:4.2.0
│   └── com.acme:codec-core:2.2.0-SNAPSHOT
└── org.slf4j:slf4j-api:2.0.16
~~~

Practice:

1. Declare `billing-api:4.2.0` in a Maven or Gradle project.
2. Create test dependency metadata so `billing-api` pulls `codec-core:2.2.0-SNAPSHOT`.
3. Run Maven Enforcer `requireReleaseDeps` or Gradle `verifyNoSnapshotDependenciesAll`.
4. Confirm the release gate fails even though the POM/build script does not declare a SNAPSHOT directly.
5. Use `mvn dependency:tree -Dverbose` or `gradle dependencyInsight` to locate the dependency path.
6. Replace the upstream dependency with an appropriate release version.
7. Re-resolve the graph and run the guard.
8. Run tests and record the clean dependency graph result.

### Self-Check Questions

1. Why can a SNAPSHOT dependency cause the same source revision to produce different artifacts?
2. What does Maven Enforcer's `searchTransitive=true` check?
3. How does `onlyWhenRelease=true` help maintain development workflows?
4. Why can a version range select a SNAPSHOT?
5. What does Gradle `ResolutionResult.allComponents` allow inspecting?
6. Why is dependency locking not a solution for banning SNAPSHOTs?
7. What two different risks do dependency verification and SNAPSHOT guards address?
8. When a transitive dependency pulls a SNAPSHOT, where should the fix be made?
9. How does the Central Portal snapshot repository differ from the stable release flow?
10. Why must the release gate run before assembling and uploading the bundle?

## 15. Checklist Before a Stable Release

- [ ] Project version is a release version per versioning policy.
- [ ] Maven Enforcer `requireReleaseDeps` is enabled for release projects.
- [ ] Maven Enforcer checks transitive dependencies and SNAPSHOT parent POMs.
- [ ] Dynamic version selectors like `1.+`, ranges, `LATEST`, and `RELEASE` are handled per policy.
- [ ] Gradle graph guard checks compile/runtime and all required configurations.
- [ ] Custom source sets, integration test, and annotation processor configurations reviewed.
- [ ] Dependency graph contains no SNAPSHOTs outside approved exceptions.
- [ ] BOMs, platforms, and dependency constraints do not select SNAPSHOT versions.
- [ ] Lockfiles contain only versions compliant with release policy.
- [ ] Dependency verification used for integrity checks where needed.
- [ ] CI/CD runs the release gate before building/publishing.
- [ ] Dependency guard results saved in the release record.
- [ ] Bundle rebuilt after changing dependencies.
- [ ] SNAPSHOT publishing flow separated from stable release publishing.

## Official References

- [Apache Maven — What is a SNAPSHOT version?](https://maven.apache.org/guides/getting-started/): meaning of SNAPSHOT versions and differences from releases.
- [Apache Maven Enforcer — Require Release Dependencies](https://maven.apache.org/components/enforcer/enforcer-rules/requireReleaseDeps.html): checking SNAPSHOT dependencies, transitive dependencies, parents, and includes/excludes.
- [Apache Maven Enforcer — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html): blocking version ranges, `LATEST`, `RELEASE`, and SNAPSHOT selectors.
- [Gradle — Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html): fixed versions, dynamic selectors, ranges, and changing modules.
- [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): dependency locking and warning against locking changing dependencies.
- [Gradle API — ResolutionResult](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/result/ResolutionResult.html): accessing all components in the dependency graph.
- [Gradle API — ModuleComponentIdentifier](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/component/ModuleComponentIdentifier.html): reading group, module, and version of resolved modules.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying artifact checksums and signatures.
- [Sonatype Central — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): enabling namespace SNAPSHOTs, publishing/consuming snapshots, and retention lifecycle.
- [Sonatype Central — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/): distinguishing snapshot publishing from release validation.
