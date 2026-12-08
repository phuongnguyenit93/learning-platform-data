# Reading the Compatibility Matrix, Release Notes, and Upgrading Guide When Upgrading Gradle

## 1. Why Read All Three Document Types?

Changing Gradle from 8.x to 9.x is not just editing a number in `gradle/wrapper/gradle-wrapper.properties`. Gradle is a build engine running on the JVM; it also integrates Kotlin/Groovy DSLs, plugins, Java toolchains, dependency resolution, `Test` tasks, caches, a task execution model, and IDE/CI tooling. A single new release can shift multiple compatibility boundaries:

- Which Java version can run the **Gradle Daemon**?
- Which JDK can serve as a **Java toolchain to compile or run tests**?
- What Java bytecode version does the application emit?
- Which plugins call deprecated or removed APIs?
- Does the Kotlin Gradle Plugin / Android Gradle Plugin version actually support the new Gradle release?
- Does the behavior of `Test`, `JavaCompile`, Wrapper, or the Tooling API change?
- What breaking changes lie along the upgrade path from the source version to the target version?
- How will those impacts be proven via tests, reports, and CI?

The three document types have three distinct roles:

| Document | Answers | Cannot Replace |
| --- | --- | --- |
| **Compatibility Matrix** | Which JVM/Gradle/toolchain/Kotlin/Groovy/Android/OS combinations are tested and supported | List of code changes needed or known issues |
| **Release Notes** | What the new release adds, fixes, behavior changes, and known issues | Complete upgrade instructions from an arbitrary older version |
| **Upgrading Guide** | Breaking changes, deprecations, and migration requirements from older versions | Checking vendor plugin versions and real environments |

**This lesson teaches how to read and cross-reference these documents, turning them into a verifiable upgrade plan**, not merely providing a table of version numbers. Java 17+ and Gradle Kotlin DSL examples include `javac` and `java` commands, expected stdout, tests, and a CI workflow.

**Documentation benchmark:** as of November 9, 2026, the latest verified official Gradle release is **9.9.0**, released on **November 7, 2026**. Remarks about Gradle 9.9 are anchored to this point in time. When executing a real upgrade, use **your organization's approved target version** and version-specific docs rather than assuming the target is always 9.9.

## 2. General Workflow from Question to Decision

~~~text
1. Inventory current state
   Gradle Wrapper, JVM Daemon, toolchains, plugins, IDE, OS, CI
                      |
                      v
2. Read Compatibility Matrix for TARGET
   Identify constraints and invalid axes
                      |
                      v
3. Read Release Notes for relevant releases
   Features, behavior changes, known issues
                      |
                      v
4. Read all applicable Upgrading Guides
   8.x -> major 9.0 -> each change within 9.x
                      |
                      v
5. Read vendor matrices for AGP/KGP/plugins
   Identify plugin upgrades/compatibility gaps
                      |
                      v
6. Build migration checklist with owners + evidence
                      |
                      v
7. Controlled upgrade of JDK/Wrapper/plugins
                      |
                      v
8. Check build, test discovery, artifact, CI, IDE
                      |
                      v
9. Merge/rollout/rollback based on evidence
~~~

**Do not** jump straight to upgrading the Wrapper just because a new release exists. First verify that runtime/CI can launch Gradle and that critical plugins have a supported upgrade path.

## 3. Use Versioned Links Instead of Only `/current`

`https://docs.gradle.org/current/...` points to the latest release **at the time of access**. A 2026 PR may be audited years later when `current` has moved on. Therefore store target-pinned links:

- Gradle 9.9 Matrix: <https://docs.gradle.org/9.9.0/userguide/compatibility.html>
- 9.9 Release Notes: <https://docs.gradle.org/9.9.0/release-notes.html>
- Guide to major 9.0: <https://docs.gradle.org/9.9.0/userguide/upgrading_major_version_9.html>
- Guide within 9.x: <https://docs.gradle.org/9.9.0/userguide/upgrading_version_9.html>
- Guide within 8.x: <https://docs.gradle.org/9.9.0/userguide/upgrading_version_8.html>
- Wrapper: <https://docs.gradle.org/9.9.0/userguide/gradle_wrapper.html>

A **9.9** documentation site may host an **8.x** guide to assist readers tracing an upgrade path. This does not mean Gradle 8.x has 9.9 features: always identify the version **discussed in the section**, not just the host URL version.

### 3.1. Gradle Docs Do Not Replace Vendor Docs

Gradle maintains an Android Compatibility Matrix, but Google's Android Gradle Plugin (AGP) and Kotlin Gradle Plugin (KGP) have their own compatibility docs and release notes. The same holds for Spring Boot, Shadow, Spotless, protobuf, Develocity, or internal convention plugins. **Gradle supporting a JVM does not guarantee every plugin supports that JVM.**

## 4. Inventory the Real Baseline Before Reading the Matrix

At a minimum, collect:

| Component | Where to Find It? | What to Record |
| --- | --- | --- |
| Gradle Wrapper | `gradle/wrapper/gradle-wrapper.properties` | Version/distribution URL/SHA |
| Running Gradle version | `./gradlew --version` | Exact executed release |
| JVM running Gradle | `--version`, Daemon JVM criteria, `org.gradle.java.home`, `JAVA_HOME` | JVM vendor/version/path |
| Java compiler/toolchain | `java { toolchain {...} }`, `javaToolchains` | JDK `languageVersion`/vendor |
| Target Java bytecode | `JavaCompile.options.release`, `targetCompatibility` | Classfile/API level |
| Plugins | `plugins` block, version catalog, `buildSrc`, included builds | ID/version/source |
| Dependency repositories | settings, enterprise init scripts | Plugin vs library repositories |
| CI/IDE | Workflow/runner configs/IDE settings | JDK/OS/architecture/tooling |
| Test frameworks | JUnit/TestNG/Spock/plugin | Engine/filtering/report baseline |
| Build state | Baseline logs, deprecation warnings, test counts | Post-upgrade comparison |

On Linux/macOS:

~~~bash
./gradlew --version
java -version
javac -version
./gradlew help --warning-mode=all --stacktrace
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
java -version
javac -version
.\gradlew.bat help --warning-mode=all --stacktrace
~~~

**Note:** `java -version` in a terminal is **not necessarily** the JVM running the Gradle Daemon if `org.gradle.java.home`, Daemon JVM criteria, or the IDE JVM is configured differently. Likewise, `javac` on `PATH` is not necessarily the Java toolchain selected by `compileJava`.

**Safety:** Wrapper/settings/plugins are executable code. Run these commands on a trusted checkout or low-privilege CI sandbox, not on an unreviewed PR on a host holding deployment secrets.

## 5. How to Read the Compatibility Matrix: Start with the Right Column

Gradle's Matrix groups compatibility into:

1. **Java Runtime**
2. **Kotlin**
3. **Groovy**
4. **Android**
5. **Target Platforms**

The Java section is especially easy to misread. The question “Is Java 21 compatible with Gradle 8.4?” has at least three meanings:

- Can JVM 21 **run the Gradle Daemon**?
- Can JDK 21 be used as a **toolchain to compile/test**?
- Should the application target Java 21 so bytecode target 21 is emitted?

The Java Matrix separates **Support for toolchains** from **Support for running Gradle**. Never take a value from the first column to draw conclusions about the second.

### 5.1. Verified Java Milestones from the Gradle 9.9 Matrix

| Java Version | First Gradle Supporting **Toolchain** | First Gradle Supporting **Running Gradle** |
| --- | --- | --- |
| Java 17 | 7.3 | 7.3 |
| Java 20 | 8.1 | 8.3 |
| Java 21 | 8.4 | 8.5 |
| Java 22 | 8.7 | 8.8 |
| Java 23 | 8.10 | 8.10 |
| Java 24 | 8.14 | 8.14 |
| Java 25 | 9.1.0 | 9.1.0 |
| Java 26 | 9.4.0 | 9.4.0 |
| Java 27 | 9.8.0 | 9.8.0 |

**Interpretation:** Gradle 8.4 can use JDK 21 as a toolchain, but only from Gradle 8.5 onward is running Gradle itself on JVM 21 officially supported. To choose Java 27 as the Daemon JVM on the 9.x line, you need Gradle 9.8 or newer per the reference matrix.

### 5.2. What Range Must the Gradle 9.9 Daemon JVM Be In?

At Gradle 9.9, the Matrix lists **JVM 17 through JVM 27** as supported for running Gradle, while JVM 28 and above are not yet supported. Specifically, **Gradle 9.0 onward requires JVM 17+ to run the Gradle Daemon**.

This does **not** mean every Java program must compile to Java 17 bytecode; Gradle can still use other JDKs via toolchains within supported ranges. The Wrapper/launcher/Tooling API **client** has some separate Java 8 compatibility, but do not assume the Gradle 9.x **Daemon** can run on Java 8.

### 5.3. Which Table Does Not Prove Third-Party Plugin Compatibility?

The Java Matrix does not prove that the Kotlin Gradle Plugin, Android Gradle Plugin, Error Prone, Spotless, or internal plugins support the target Java/Gradle release. For plugins, you need the **vendor's version support range** and at least one functional test on the target Gradle version.

### 5.4. “Unlisted” Does Not Automatically Mean “Guaranteed Crash”

The Matrix lists configurations tested and officially supported by Gradle. An unlisted combination might still happen to run; however, production CI must rely on **support policy and test evidence**, not a lucky run.

## 6. Separating Three Java Versions: Daemon, Toolchain, Bytecode

~~~text
JVM running Gradle Daemon
          |
          v
Gradle configuration + task graph
          |
          v
JavaCompile Toolchain JDK
          |
          v
javac --release N
          |
          v
Bytecode + Java API target N
          |
          v
User's JVM / test runtime
~~~

Example in a Java-plugin project's `build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}
~~~

- `java.toolchain` requests JDK 17 for toolchain-aware tasks.
- `options.release.set(17)` constrains compilation to the Java 17 API/bytecode target.
- The JVM running Gradle can be 17 or 21 with a supporting Gradle version; it does not change automatically when setting a toolchain.
- The JVM running the final artifact can differ; test on the exact runtime supported by the product.

**Anti-pattern:** seeing “Gradle 9 requires JVM 17” and merely changing `options.release` from 11 to 17. That does not upgrade the Gradle Daemon's Java runtime, so it does not fix the root cause.

### 6.1. Sequencing When Source Gradle Is Very Old

If source Gradle only runs on JVM 8/11 and the target requires JVM 17, you may need to:
1. Keep a source-compatible JDK to execute intermediate steps.
2. Upgrade Gradle to a release that supports the new JDK runtime.
3. Switch the Daemon JVM to 17 or another valid version.
4. Proceed to the target Gradle/plugin versions.
5. Preserve the bytecode target per the application contract rather than bumping it merely because the build tool changed.

Do not assume changing `JAVA_HOME` once solves all legacy Gradle/plugin issues.

## 7. Reading Kotlin, Groovy, Android, and OS Entries

### Kotlin and Kotlin DSL

Gradle bundles an **embedded Kotlin version** for Kotlin DSL scripts and precompiled build logic. Applications may use a different **Kotlin Gradle Plugin** version. These are two related version tracks, **not required to be equal**. When upgrading Gradle:
- Read the Matrix's embedded Kotlin section.
- Read the KGP/Gradle support range in Kotlin docs.
- Recompile `buildSrc`, included `build-logic`, and precompiled plugins.
- Verify Kotlin DSL compilation and IDE sync separately.

### Groovy and Groovy DSL

`build.gradle` executes using Gradle's Groovy DSL, and plugins written in Groovy may depend on the Groovy runtime. Gradle 9 moves embedded Groovy to 4.x. Do not assume a Groovy binary plugin built for Gradle 7/8 will work on 9.x if it uses non-public Groovy/Gradle internals; test or update the vendor version.

### Android / AGP

The Gradle Android Matrix describes AGP versions tested with Gradle. AGP also has its own **minimum Gradle/JDK/Android Studio/SDK requirements**. Evaluate the **intersection of both matrices**, not just one side.

An important example noted in the Gradle 9.x Upgrading Guide: in Gradle 9.6, certain **internal Problems API** classes were removed, causing **AGP 8.x** or other plugins using those internals to fail. The recommendation is to use a compatible AGP 9.x or stay on a vendor-supported Gradle version while preparing. Do not add a JAR containing `org.gradle.api.problems.internal.*` to the classpath to “patch” missing classes.

### Target Platforms

Check OS/CPU (Windows x86/ARM, Ubuntu, macOS, Alpine, etc.) alongside the JDK/runtime. CI containers can differ from local machines in architecture or filesystem. Untested combinations may run, but are not automatically officially supported.

## 8. Building an Intersection Table Across Gradle and Plugin Vendors

| Component | Source | Target | Required Check |
| --- | --- | --- | --- |
| Gradle Wrapper | 8.x/9.x | 9.9.0 (example) | Gradle Matrix + Upgrade Guides |
| Daemon JVM | Java 11/17/21 | Valid Java 17+ | Java Runtime “running Gradle” column |
| Compile toolchain | Java 17 | Java 17 | Java toolchain + CI JDK provisioning |
| Bytecode target | 8/11/17 | Per product | `options.release` / consumer runtime tests |
| Kotlin Gradle Plugin | Per catalog | Vendor supported | Kotlin compatibility docs |
| Android Gradle Plugin | AGP 8.x/9.x | Vendor supported | AGP + Gradle matrices |
| Spring Boot/Shadow/... | Current version | Vendor supported | Plugin release notes / TestKit |
| Internal convention plugin | Binary plugin source | Rebuild/test | Public Gradle API compatibility |
| IDE/Tooling API | Current IDE/plugin | Supported version | IDE/vendor notes |
| CI runner | Linux/Windows/ARM/... | Target env | OS/JDK/arch tests |

Do not fill the “Target” column by guessing. If a vendor does not yet support the target Gradle version, file a plugin upgrade issue, temporarily hold back the Gradle version, or test in an isolated branch **without publishing**.

## 9. Reading Release Notes for Impact, Not Just New Features

Release Notes cover several areas:
- New features and usability improvements.
- Performance changes.
- CLI, logging, Problems API / Tooling API.
- Core plugin/task/test changes.
- Docs/feature lifecycle.
- Fixed issues and Known issues.
- Upgrade instructions and links to the Matrix/Guide.

How to read each bullet:

1. **Condition:** does the project use that feature/plugin/task?
2. **Behavior change:** configuration, output, test count, API, or only performance?
3. **Risks:** could it break CI, plugins, IDE, or artifacts?
4. **Tests:** which command/assertion/report verifies it?
5. **Owner:** who handles a regression?
6. **Rollout:** is gradual adoption or version pinning required?

| Release Note Type | Question to Ask | Evidence |
| --- | --- | --- |
| Faster builds | Does our workload match the benchmark? | Median/p95 profile |
| Embedded Kotlin/Groovy update | Do scripts/plugins still compile? | `build-logic` tests |
| Test filtering | Do test counts/selectors change? | XML/HTML reports |
| Wrapper behavior | Do mirror URLs/checksums change? | Wrapper diff |
| Problems API change | Do CI parsers/tooling clients break? | Tooling integration tests |
| Known issue | Does the project hit the trigger condition? | Repro/workaround doc |
| Incubating feature | Safe to enable in production? | Vendor policy + guardrails |

Release Notes alone are usually insufficient to identify **all** changes required from an older version; pair them with the Upgrading Guide.

## 10. Concrete Examples from Gradle 9.9.0 Release Notes

Released on November 7, 2026, the 9.9 Release Notes highlight notable items:

1. **Kotlin DSL scripts support incremental compilation.** When recompilation is triggered by changes to `buildSrc`/included builds, Gradle can recompile only affected scripts; one Gradle benchmark showed **up to 65% faster** execution in the measured scenario. Do not assume your entire build gets 65% faster.
2. **JUnit Platform test filtering** is more accurate for tests not declared as methods, such as certain ArchUnit rules or Spek scopes. `--tests` may select a different test set than before; inspect reports/test counts.
3. **Wrapper preserves more customized properties** when regenerating: distribution type, timeout/retry, paths/bases, URL validation. However, `distributionUrl` is still regenerated for the new version, so **custom mirror hosts are not guaranteed to be preserved**. Review the diff.
4. **Problems API** organizes diagnostic problem IDs into a clearer hierarchy. Tooling clients, Build Scans, or CI parsers relying on legacy IDs may need updates.
5. **Isolated Projects / Eclipse Buildship** improvements apply only if you use those features.
6. **`ProviderFactory` APIs and Sync enhancements** help plugin authors; not every build script needs to adopt them immediately.

**Key interpretation:** “up to 65% improvement” is a benchmark figure for **Kotlin DSL script recompilation** in a specific scenario, not a guarantee for your Gradle CI. If scripts rarely recompile, the change may be barely noticeable.

### 10.1. For Test Filtering, Verify the Exact Set, Not Just `BUILD SUCCESSFUL`

If CI runs:

~~~bash
./gradlew test --tests "demo.ExampleTest.someCase"
~~~

inspect the test XML/report to confirm the intended test case ran. Especially with test engines using non-method tests, compare source vs target behavior; a pipeline staying green while running **fewer tests than expected** is a regression.

## 11. Upgrading Guides Are the Actual Migration Rulebook

Gradle separates:

- **Upgrading to Gradle 9.0.0:** the major boundary from Gradle 8 to 9.
- **Upgrading within Gradle 9.x:** breaking changes and deprecations from 9.0 through 9.1…9.9.
- **Upgrading within Gradle 8.x:** changes while traversing 8.x releases.
- Earlier major guides if starting from 7.x or older.

If your project is on Gradle 8.7 and targeting 9.9:
1. Read the 8.x changes after 8.7 that you cross.
2. Read all required changes for major 9.0.
3. Read the 9.x changes from 9.0 to 9.9.
4. Read Release Notes/known issues for the target and key intermediate releases.
5. Check plugin vendor compatibility.

**Common mistake:** opening only the “Upgrading from 9.8.0 and earlier” section because the target is 9.9, skipping the 9.0 major requirements.

### 11.1. Understanding “Upgrading from X and earlier” Headings

The 9.x guide contains sections like:

~~~text
Upgrading from 9.8.0 and earlier
Upgrading from 9.7.0 and earlier
Upgrading from 9.6.0 and earlier
...
Upgrading from 9.0.0 and earlier
~~~

Each section lists changes introduced in releases after X. If your source is 9.3, evaluate **all changes after 9.3 up to your target**, not just the section containing “9.3.” The safe approach is to read every applicable section across the guide, mark “Applies?/No/Needs investigation,” and test.

### 11.2. Potential Breaking Changes vs Deprecations

**Potential Breaking Changes:** behaviors, APIs, or constraints that can fail immediately upon moving to the new version.

**Deprecations:** APIs that still work for a time, but emit warnings and are scheduled for removal or behavior change; this is upgrade debt to pay down before the removal target.

**Known Issues:** identified bugs not necessarily fixed in the release. **Fixed Issues:** resolved bugs, though you should still watch for regressions.

If the guide says “will become an error in Gradle 10,” schedule the fix **before 10**, even if 9.9 still runs today.

## 12. Major Boundaries When Moving to Gradle 9.0

Selected categories highlighted by the major 9 guide:

| Category | What Changes | Project Impact |
| --- | --- | --- |
| JVM runtime | Gradle Daemon requires Java 17+ | CI/IDE/JDK setup must be upgraded |
| Groovy DSL | Embedded Groovy 4.x | Older scripts/plugins may be incompatible |
| Kotlin/Groovy DSL plugin binaries | Minimum Gradle/plugin compatibility changes | Rebuild/update binary plugins |
| AGP/KGP/enterprise plugins | Minimum supported versions change | Consult vendor matrices |
| Settings/project directories | Project dirs must exist and be writable | Dynamic module creation scripts may need fixes |
| Test task behavior | Certain test execution changes | Assert tests actually run |
| Plugin task validation | Toolchain/API/validation constraints | Fix custom plugin/task code |
| Internal Gradle APIs | Certain internals removed | Upgrade plugins, use public APIs |

These are **representative examples**, not a copy of the entire guide. If a project does not use Groovy plugins or Android, mark “No” with evidence; do not cross them off before checking transitive plugins.

### 12.1. Raising `JavaCompile` Target Alone Does Not Satisfy the Gradle Daemon

Scenario:
- Source Daemon Java 11.
- Target Gradle 9.9 requires JVM 17+.
- Project uses `options.release.set(11)` for Java 11 users.

You must upgrade the **Daemon JVM** to 17+ per the matrix, yet **can still compile Java 11 bytecode** using a toolchain/`--release 11` if supported by Gradle/toolchain and required by the product. These are two independent requirements.

## 13. Examples of Breaking/Deprecation Items in the Gradle 9.x Line

The 9.x guide up to 9.9 provides concrete examples:

- **Gradle 9.9:** changes grouping/IDs of Problems API diagnostics; tooling clients matching legacy deprecation/compilation IDs need updates. `GradleException` adds resolution suggestions API; custom subclasses defining a method with the same name and incompatible return type may fail to compile.
- **Gradle 9.8:** updates embedded Kotlin/Groovy/ASM/JaCoCo; plugins/build logic may need testing.
- **Gradle 9.8 deprecation:** calling `ProcessBuilder.start`, `Runtime.exec`, or `ExecOperations.exec` directly during the **configuration phase** is deprecated; move work into a task action or use `providers.exec` / `ValueSource` when appropriate.
- **Gradle 9.8 deprecation:** Tooling API model parallelism implicitly relying on `org.gradle.parallel` is no longer a sustainable policy. `org.gradle.tooling.parallel` is separate; specify it explicitly when using IDE/model APIs.
- **Gradle 9.6:** some Gradle internal Problems API classes were removed. AGP 8.x or other plugins relying on those internals can fail; upgrade the plugin or remain on a supported Gradle version.
- **Other 9.x releases:** changes to Configuration Cache, plugin validation, implicit dependencies across composite builds, task outputs, and deprecated Gradle APIs.

**Note:** the list above illustrates **how to extract impact** from upgrading guides and cannot replace the full guide. To reach target 9.9, read every applicable item between source and target, including those omitted here.

### 13.1. Example: Process Launch During the Configuration Phase

Anti-pattern — **do not use in production**:

~~~kotlin
// Avoid: process executes immediately when Gradle configures the build.
val revision = ProcessBuilder(
    "git", "rev-parse", "--short", "HEAD"
).start().inputStream.bufferedReader().readText().trim()
~~~

In modern Gradle releases, running processes directly in the configuration phase breaks Configuration Cache compatibility and is deprecated. One way to restructure when data from a process is genuinely needed:

~~~kotlin
// Provider-backed process output, only use in trusted projects.
val revision = providers.exec {
    commandLine("git", "rev-parse", "--short", "HEAD")
}.standardOutput.asText.map { it.trim() }
~~~

This is a **provider pattern**, not a standalone runnable program. Wire `revision` into an `@Input` or task property that actually needs it; do not force `get()` early. If CI lacks `git` or the workspace has no `.git`, the command will fail when the provider resolves: design an intentional fallback/policy.

## 14. Running Deprecation Checks on the Current Version

Before upgrading the Wrapper, on a trusted repo:

~~~bash
./gradlew help --warning-mode=all --stacktrace
./gradlew test --warning-mode=all --stacktrace
./gradlew build --warning-mode=all --stacktrace
~~~

Why multiple tasks?
- `help` catches many settings/plugin/configuration warnings.
- `test` exercises test engines, compilation, and test plugins.
- `build` covers packaging/verification lifecycles.
- Custom integration/release tasks may only emit warnings when configured/executed; list them separately.

PowerShell:

~~~powershell
.\gradlew.bat help --warning-mode=all --stacktrace
.\gradlew.bat test --warning-mode=all --stacktrace
.\gradlew.bat build --warning-mode=all --stacktrace
~~~

Once the baseline warnings are addressed, you can enforce a gate:

~~~bash
./gradlew help --warning-mode=fail
~~~

`--warning-mode=fail` can fail on deprecation warnings, so do not enable it unannounced with legacy plugins you cannot yet fix. `--warning-mode=all` gives the detail needed to attribute warning sources.

### 14.1. Warnings from Third-Party Plugins

If no deprecated API appears in your build script yet warnings occur, inspect the plugin stacktrace. The plugin implementation may be calling Gradle internals/old APIs; update the vendor plugin or internal convention plugin rather than editing unrelated Java app source.

### 14.2. Build Scan Is Optional, Not Mandatory

Gradle upgrading guides suggest `gradle help --scan` to inspect deprecations. However, Build Scan/Develocity can upload build metadata depending on configuration. If security policy prohibits it, use console `--warning-mode=all`/local diagnostics instead.

## 15. Building a Migration Table from the Three Sources

An 8.x → 9.9 upgrade PR can maintain a table like:

| Evidence | Constraint/Change | Applies? | Owner | Validation |
| --- | --- | --- | --- | --- |
| Matrix 9.9 | Daemon JVM ≥17 | Yes if CI is Java 11 | CI owner | `./gradlew --version` |
| Matrix toolchain | Java 17 compile toolchain | Yes | Java owner | `compileJava --info` |
| Major 9 guide | Plugin/Groovy DSL compatibility | Check | Build platform | `build-logic`/TestKit |
| 9.x guide | Config-time process execution deprecated | Check | Plugin owner | warning scan |
| 9.x guide | AGP 8.x/Problems API internals | If Android | Android owner | vendor matrix + build |
| Release 9.9 | Non-method test filters | If custom `--tests` | QA | Assert count/report |
| Release 9.9 | Wrapper properties regeneration | If custom mirror host | DevEx | diff Wrapper |
| Plugin docs | KGP, Spotless, internal plugins | Per plugin | Module owner | Functional tests |
| CI policy | Artifact/dependency integrity | Yes | Release owner | Wrapper checksum + scan |

The `Applies?` column should be **Yes/No/Investigate with evidence** (file/path/plugin/reference), not guesswork. Every entry needs an executable action/test verifying it, not just a URL.

## 16. Sample Roadmap: 8.7 → 9.9.0

~~~text
Gradle 8.7
   |
   +--> existing warnings + plugin inventory
   |
   +--> read changes in Gradle 8.x after 8.7
   |       |
   |       +--> optional intermediate 8.14.x validation
   |
   +--> read major Upgrade to Gradle 9.0
   |       |
   |       +--> Daemon JVM 17+, plugin upgrades
   |
   +--> read applicable changes within Gradle 9.x
   |       |
   |       +--> remove deprecated/incompatible patterns
   |
   v
Target 9.9.0 on migration branch
   |
   +--> CLI/build/test/IDE/CI verification
   |
   v
Reviewed protected-branch rollout
~~~

**There is no requirement that every project commit a separate PR for every intermediate release.** Stepping through intermediate releases helps when the repo is large with many plugins or when source Gradle is very old; what is mandatory is **reading all changes** across the span and gathering test evidence.

### 16.1. Keep Upgrade Scope Small for Easier Debugging

If one PR changes Gradle, KGP, AGP, 20 libraries, the CI image, the Java source level, and the publishing pipeline, failures become hard to isolate. Split changes: runtime readiness → plugin compatibility → Wrapper → build-logic repairs → CI rollout, testing each part.

## 17. Upgrading the Gradle Wrapper Properly

The Wrapper lives in:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

On a trusted branch where source Gradle/JDK still runs:

Linux/macOS:

~~~bash
./gradlew wrapper --gradle-version 9.9.0
./gradlew wrapper
~~~

PowerShell:

~~~powershell
.\gradlew.bat wrapper --gradle-version 9.9.0
.\gradlew.bat wrapper
~~~

The first run points to the target distribution; the second uses the new distribution and updates the scripts/JAR via its `Wrapper` task. If you want the `all` distribution instead of `bin`, choose per IDE/policy:

~~~bash
./gradlew wrapper --gradle-version 9.9.0 --distribution-type all
./gradlew wrapper
~~~

**Never run on an untrusted PR checkout with release secrets:** Wrapper scripts/JAR execute before the project build. If source Gradle cannot start on the new JDK, use a compatible older JDK for an intermediate step or upgrade incrementally as in Section 16.

### 17.1. What Does 9.9 Preserve and Not Preserve?

Gradle 9.9 Release Notes note that the `Wrapper` task preserves more customized settings, yet **`distributionUrl` is regenerated** for the target version. If your company uses an internal distribution mirror, verify the host was not overwritten.

After upgrading, review all four files and:
- `distributionUrl` version/host/HTTPS/`bin` vs `all`.
- `distributionSha256Sum` uses the SHA-256 of **the exact target distribution ZIP** from a trusted source.
- Timeout/retry/retry backoff/custom paths/base/URL validation.
- Executable permissions on `gradlew`.
- Whether Wrapper JAR and scripts match the approved official release.
- Unexpected changes in `git diff`.

**Do not reuse an old Gradle 8 checksum for a Gradle 9.9 ZIP.** Never treat a SHA added by a PR itself as an independent trust anchor; verify at <https://gradle.org/release-checksums/>.

### 17.2. Wrapper vs System Gradle

`gradle --version` may run a machine-wide installation rather than the repository's pinned version. In guides and CI, always prefer `./gradlew` or `.\gradlew.bat` to use the pinned distribution.

## 18. Java 17+ Demo to Compare Before and After Upgrade

The `gradle-upgrade-lab` project uses Gradle's built-in Application plugin, one Java 17 class, and two JUnit Jupiter tests. It can be run with Gradle or compiled directly with `javac`/`java` to separate Gradle errors from Java source errors.

### 18.1. Project Structure

~~~text
gradle-upgrade-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/UpgradeHello.java
    └── test/java/demo/UpgradeHelloTest.java
~~~

The Wrapper must be generated genuinely by Gradle—do not create empty scripts/JARs manually. JDK 17 is needed to run Gradle 9.9 and compile Java 17 in the sample environment, along with an approved repository to download JUnit when running tests.

### 18.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "gradle-upgrade-lab"

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

This repository serves dependencies such as JUnit; `application` is a Gradle core plugin. Organizations with private mirrors should configure appropriate repository policies rather than adding unvetted repositories just to make a build pass.

### 18.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

group = "org.example.training"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("demo.UpgradeHello")
}
~~~

JUnit versions are pinned for illustration; **no claim is made that these are the latest versions today**. `useJUnitPlatform()` is required for the `Test` task to pick up JUnit Jupiter tests. Toolchain 17 does not mean the Daemon JVM is set to 17. If external plugins/libraries require a newer JVM, that is an independent constraint to evaluate.

### 18.4. `src/main/java/demo/UpgradeHello.java`

~~~java
package demo;

public final class UpgradeHello {
    private UpgradeHello() {
    }

    public static String greeting(String name) {
        return "Gradle upgrade: Hello, " + name + "!";
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(greeting(name));
    }
}
~~~

### 18.5. `src/test/java/demo/UpgradeHelloTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class UpgradeHelloTest {
    @Test
    void greetsAda() {
        assertEquals(
            "Gradle upgrade: Hello, Ada!",
            UpgradeHello.greeting("Ada")
        );
    }

    @Test
    void greetsDefault() {
        assertEquals(
            "Gradle upgrade: Hello, Gradle!",
            UpgradeHello.greeting("Gradle")
        );
    }
}
~~~

This is complete JUnit test code within a Gradle build with declared dependencies. It tests program logic and does not by itself prove all plugin migrations are complete.

## 19. Running the Gradle Demo and Comparing Stdout

Linux/macOS:

~~~bash
./gradlew --version
./gradlew clean test --warning-mode=all
./gradlew run --args="Ada" --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean test --warning-mode=all
.\gradlew.bat run --args="Ada" --quiet
~~~

**Exact stdout from Java Main with argument `Ada`:**

~~~text
Gradle upgrade: Hello, Ada!
~~~

Without arguments:

~~~bash
./gradlew run --quiet
~~~

Java Main prints:

~~~text
Gradle upgrade: Hello, Gradle!
~~~

Gradle logs/test outcomes may differ by JDK, Gradle version, and cache state. Do not fabricate a full transcript with task durations and downloads.

### 19.1. Checking Test Selectors

~~~bash
./gradlew test \
    --tests "demo.UpgradeHelloTest.greetsAda" \
    --warning-mode=all
~~~

Windows:

~~~powershell
.\gradlew.bat test --tests "demo.UpgradeHelloTest.greetsAda" --warning-mode=all
~~~

In the demo, the filter selects `greetsAda`. With JUnit Platform non-method tests (ArchUnit/Spek/custom engines), read the Gradle 9.9 Release Notes and compare **test reports/counts** before and after. Do not look only at `BUILD SUCCESSFUL`.

### 19.2. Running Java Directly with `javac`/`java` 17

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out src/main/java/demo/UpgradeHello.java
java -cp out demo.UpgradeHello Ada
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\UpgradeHello.java
java -cp out demo.UpgradeHello Ada
~~~

**Exact stdout:**

~~~text
Gradle upgrade: Hello, Ada!
~~~

Plain `javac/java` does not exercise JUnit, the Gradle Wrapper, or plugins; it isolates Java source compilation/execution. If `javac` PASSES while Gradle FAILS, investigate runtime/toolchain/plugin/build configuration rather than declaring the migration successful.

## 20. Environment Matrix to Verify All Three Java Axes

Assuming Gradle 9.9 and app compile target Java 17:

| CI Job | Daemon JVM | Compiler Toolchain | Target `--release` | Notes |
| --- | --- | --- | --- | --- |
| A | 17 | 17 | 17 | Valid |
| B | 21 | 17 | 17 | Valid if JDK 17 toolchain is available |
| C | 27 | 17 | 17 | 9.9 Matrix supports Daemon JVM 27; still test plugins |
| D | 11 | 17 | 17 | Invalid for Gradle 9.x Daemon |
| E | 17 | 21 | 21 | Valid when toolchain 21 and consumer runtime support it |
| F | 17 | 17 | 21 | `javac` 17 cannot emit Java 21 bytecode |

These are **Gradle/JDK conditions** and do not prove AGP/KGP or all plugins work. When using Java toolchains, verify the JDK is installed or resolver/provisioning is configured; otherwise you may get `No matching toolchains found`.

### 20.1. Inspecting Toolchain Info

Projects with the Java plugin usually have `javaToolchains` to list JDKs Gradle detects. Run when diagnosing:

~~~bash
./gradlew javaToolchains
./gradlew compileJava --info
~~~

Do not rely solely on `java -version` to infer the compile toolchain.

## 21. Upgrading Plugins and Build Logic Properly

A codebase may use:

- Kotlin DSL scripts, version catalogs.
- Groovy DSL, custom Gradle plugins.
- `buildSrc` / included `build-logic`.
- Android Gradle Plugin or Kotlin Gradle Plugin.
- Spring Boot / Shadow / Spotless / protobuf / Develocity.
- Custom tasks with `org.gradle.internal.*` references.
- TestKit functional tests targeting a different Gradle distribution.

When target Gradle APIs change, the first failure may occur during **plugin configuration** or class loading, before `JavaCompile`. Process:

1. Identify plugin ID/version, owner, and dependencies.
2. Find the vendor-supported Gradle range.
3. Update the plugin version in `plugins`/version catalog as needed.
4. Rebuild internal plugins using public Gradle APIs.
5. Run plugin functional TestKit tests on the target Gradle distribution.
6. Verify caching, task inputs/outputs, and Configuration Cache compatibility.
7. Test application consumers on a clean checkout.

If you encounter `NoClassDefFoundError: org/gradle/api/problems/internal/...`, a plugin is likely using removed internal Gradle APIs; the Gradle 9.x guide notes AGP 8.x on Gradle 9.6+ as an example. Do not patch it by adding an old Gradle internal JAR to the build classpath.

### 21.1. TestKit Across Multiple Gradle Versions

Gradle TestKit supports `GradleRunner.withGradleVersion("9.9.0")` in plugin functional tests. You can run a matrix of distribution versions if each target is supported and the JDK/runtime fits. This verifies plugin API compatibility much better than running `help` in a consumer project.

This is a reference API, not a direct CLI command. The plugin-under-test classpath and TestKit test project must be configured properly.

## 22. Configuration Cache, Build Cache, and Incremental Tasks

Upgrading Gradle can change cache behavior:

- **Configuration Cache** stores/reuses the task graph/configuration result; custom task actions reading `Project`/extension state may fail.
- **Build Cache** stores/restores task outputs based on inputs/implementation fingerprints; changing Gradle or task implementations can cause valid cache misses.
- **UP-TO-DATE** skips tasks when inputs/outputs are unchanged.
- **Incremental compilation** reduces classes/sources recompiled on source edits.

**Do not assume a build is broken just because more tasks re-run after an upgrade.** Cache keys/history can legitimately change; what matters is correct outputs, full test counts, and no hidden inputs or implicit dependencies.

Example Configuration Cache check after upgrading the build:

~~~bash
./gradlew test --configuration-cache
./gradlew test --configuration-cache
~~~

If a plugin is incompatible, read the Configuration Cache report to trace the offending task/plugin rather than immediately enabling flags to ignore issues and making releases unreliable.

## 23. Multi-Project, Composite Builds, and IDEs Can Fail Independently

A monorepo with `:api`, `:core`, `:cli`, `:integration-tests`, `buildSrc`, and included `build-logic` must verify:

- Each subproject has distinct plugins/tasks.
- Modules may have different toolchains/bytecode targets.
- Generated sources/resources have proper producer tasks.
- Included builds have their own settings/repositories/version catalogs.
- Plugin compilation in `buildSrc`/included builds can fail before the app.
- IDE Tooling API sync differs from CLI `build`.
- CI tasks like `publish`/`integrationTest` are not automatically part of root `build`.
- Test filters and test report aggregation may change behavior.

Do not treat `./gradlew help` PASS or `:cli:test` PASS as proof the whole monorepo is migrated. List the **release-critical task graph** and an owner for each part.

### 23.1. Version Catalogs Do Not Hold the Wrapper Version

`gradle/libs.versions.toml` provides dependency/plugin aliases and requested versions; the Gradle distribution version is pinned in Wrapper properties. The resolved dependency graph can differ from requested versions due to conflict resolution; use `dependencyInsight`/locking when inspection is needed.

## 24. A CI Workflow for Migration PRs

Example `.github/workflows/gradle-check.yml`:

~~~yaml
name: Gradle migration check

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Install Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Prepare Gradle
        uses: gradle/actions/setup-gradle@v4
        with:
          cache-read-only: true

      - name: Show Gradle version and JVM
        run: ./gradlew --version

      - name: Find deprecations
        run: ./gradlew help --warning-mode=all --stacktrace

      - name: Test from clean output
        run: ./gradlew clean check --warning-mode=all --stacktrace

      - name: Smoke run the demo
        run: ./gradlew run --args=Ada --quiet
~~~

This template is for the **Java Application demo**; do not apply it blindly to a repo without a `run` task. Production CI should pin actions to reviewed immutable commit SHAs rather than version tags like `@v4`; do not fabricate SHAs in examples. PR runners should not hold publish/deploy/signing secrets.

### 24.1. Do Not Confuse an Environment Matrix with a Gradle Version Matrix

A job setting environment variable `GRADLE_VERSION=9.9.0` **does not cause** `./gradlew` to use that version; the Wrapper distribution is chosen by Wrapper files. To test a plugin against multiple Gradle distributions, use TestKit `withGradleVersion` or jobs/workspaces configured with genuinely different Wrapper versions.

## 25. Artifact Verification After a Green Build

When target Gradle/build plugins change, behavior may still differ despite `BUILD SUCCESSFUL`:

1. Do test XML/HTML reports contain the expected test count and filters?
2. Are generated sources/resource outputs complete and free of stale files?
3. Did JAR metadata, manifest, archive entry ordering/permissions change?
4. Did the dependency graph/resolved versions drift from requirements?
5. Does the compiler target Java API/bytecode still fit consumers?
6. Are publication POM/Gradle Module Metadata/variants accurate?
7. Do IDE sync and different CI OS/JDK combinations pass?
8. Do Configuration Cache / Build Cache exhibit hidden input/out-of-date bugs?
9. Are integration tests invoked in the intended task graph?
10. Are changes in artifact size/digests explained and reviewed?

**Do not assume a differing JAR SHA is automatically a bug**: archive metadata, Gradle versions, or tool implementations can legitimately change. However, for products requiring byte-for-byte reproducibility, investigate and standardize archive output prior to release.

## 26. Known Issues, Rollout, and Rollback

When choosing a target:
- Read Known Issues and relevant bug reports.
- Verify vendor compatibility for AGP/KGP/IDE.
- Follow security/maintenance policy; use an approved stable release.
- Prepare an upgrade branch and test on CI/staging before merging.
- Record baseline commit, versions, changed files, and test evidence.
- Maintain a coherent rollback path covering Wrapper, plugin versions, and build-logic changes.
- Never disable dependency verification/tests just to turn a target green.
- If blocked by a third-party plugin, create a minimal reproduction and file a vendor issue, or remain on a compatible Gradle version per policy.

**Key takeaway:** a newer patch release does not automatically carry “zero risk.” Known issues, runtime/CI compatibility, and migration cost all inform timing.

## 27. Common Failures When Docs Are Skipped

| Symptom | Possible Cause | Where to Look |
| --- | --- | --- |
| Gradle 9 fails to run on Java 11 | Legacy Daemon runtime | Java Runtime Matrix |
| Java 21 toolchain works but Daemon fails on Gradle 8.4 | Two separate support columns | Java Matrix |
| `No matching toolchains found` | Missing JDK/toolchain resolver | Toolchains docs / CI setup |
| `Unsupported class file major version` | Bytecode vs JVM/plugin mismatch | Matrix + plugin compatibility |
| Kotlin DSL compilation fails | Gradle/Kotlin/plugin API changed | Kotlin Matrix + upgrade guide |
| Groovy script fails | Embedded Groovy/DSL behavior | Groovy Matrix + guide |
| AGP 8.x fails on Gradle 9.6+ | Removed internal Problems API | 9.x guide + Android docs |
| `Plugin was not found` | Plugin repo/version/marker config | Plugin Management docs |
| `NoClassDefFoundError` on Gradle internal class | Plugin used removed internals | Upgrading Guide |
| Test reports show fewer tests | Test filter/framework semantics | Release Notes + test reports |
| Wrapper changes mirror host | `distributionUrl` regenerated | 9.9 Release Notes + Wrapper diff |
| Wrapper SHA mismatch | ZIP version differs from checksum | Wrapper docs / official checksums |
| Problems API parser fails to match ID | 9.9 IDs/groups changed | 9.x guide + Tooling API docs |
| CI JVM differs from local | `JAVA_HOME`/Daemon criteria | Matrix / `--version` |
| Build green but artifact Java target wrong | `options.release`/toolchain drift | `javac`/`JavaCompile` options |
| Persistent warnings | Plugin still uses deprecated APIs | `--warning-mode=all` + vendor |
| IDE sync fails while CLI build passes | Tooling API/IDE compatibility | IDE release notes |
| `gradle --version` differs from Wrapper | Running global installation | `./gradlew --version` |
| Cache miss after upgrade | Gradle/task fingerprints changed | `--info` / cache reports |

### 27.1. Ordered Diagnostic Workflow

1. Identify **source/target Gradle versions** and the active Wrapper.
2. Identify the actual Daemon JVM, not just shell Java.
3. Classify the failure: runtime, toolchain, plugin, DSL, test, dependency, IDE, or publish.
4. Check the **right axis** in the Compatibility Matrix and vendor matrix.
5. Check Release Notes/Upgrading Guides from source → target.
6. Run a small reproduction command with `--warning-mode=all --stacktrace`.
7. Fix one change group and run relevant regression tests.
8. Record evidence and rollback decision.

## 28. Twenty Misconceptions to Discard

**1.** Compatibility Matrix and Upgrading Guide are the same thing. **False:** the Matrix lists support constraints; the guide lists migration actions.

**2.** Reading only the target's Release Notes is enough. **False:** cumulative changes are missed.

**3.** Java 21 toolchain in Gradle 8.4 means Gradle 8.4 runs on Java 21. **False:** Daemon runtime support starts in 8.5.

**4.** Gradle 9.x requires every application to emit Java 17 bytecode. **False:** Daemon min is 17; app target is separate.

**5.** `java -version` is definitely the Daemon JVM. **False:** `org.gradle.java.home`, Daemon criteria, and IDE settings exist.

**6.** Embedded Kotlin version must equal KGP version. **False:** they are two independent dependency axes.

**7.** Gradle testing the Android plugin means all AGP/JDK/Studio versions are supported. **False:** check vendor matrices.

**8.** `/current` is an immutable link. **False:** pin versioned doc links in PRs.

**9.** Build is green, so ignore deprecation warnings. **False:** they can become hard errors.

**10.** Source 8.7 → 9.9 only needs the 9.9 guide. **False:** requires 8.x + major 9 + 9.x.

**11.** A new Wrapper URL guarantees Wrapper JAR/scripts are in sync. **False:** review all four files.

**12.** Gradle 9.9 preserves custom distribution hosts. **False:** the URL may be regenerated.

**13.** Plain `javac` PASS proves Gradle migration PASS. **False:** Gradle/plugins/tests differ.

**14.** All deprecated APIs live inside the repo. **False:** third-party plugins may call them.

**15.** `--refresh-dependencies` fixes removed plugin APIs. **False:** refreshing does not alter compatibility.

**16.** Build Scan is mandatory. **False:** console `--warning-mode=all` works; follow security policy.

**17.** Test task PASS means test coverage didn't change. **False:** inspect test counts and filters.

**18.** Upgrading Gradle and all deps at once speeds up debugging. **False:** makes isolating root cause harder.

**19.** Version catalogs manage the Wrapper distribution. **False:** Wrapper properties do.

**20.** A cache miss after upgrade is always a bug. **False:** keys, implementations, and history can legitimately change.

## 29. Self-Check Exercises with Answers

**Q1.** To check whether Java 21 can run Gradle 8.4, which column do you read?  
**Answer:** Java Runtime, Support for running Gradle.

**Q2.** Which Gradle release first supported a Java 21 toolchain?  
**Answer:** 8.4.

**Q3.** Which Gradle release first supported running Gradle on Java 21?  
**Answer:** 8.5.

**Q4.** Which JVM range must run Gradle 9.9 according to the matrix?  
**Answer:** Java 17–27 as of this article's benchmark.

**Q5.** Does a Java 17 toolchain force the Gradle Daemon to run on Java 17?  
**Answer:** No; the Daemon JVM is selected separately.

**Q6.** What does `options.release.set(17)` change?  
**Answer:** Target Java language/API/bytecode for `javac`.

**Q7.** For source 8.7 → target 9.9, which guides should be read?  
**Answer:** Applicable guides within 8.x, major 9.0, and applicable guides within 9.x.

**Q8.** Can Release Notes replace a major Upgrading Guide?  
**Answer:** No.

**Q9.** Can a deprecation warning come from an external plugin?  
**Answer:** Yes; check the stacktrace and plugin owner.

**Q10.** Which command prints detailed warnings?  
**Answer:** `./gradlew help --warning-mode=all`.

**Q11.** Which flag can fail the build on deprecated usage warnings?  
**Answer:** `--warning-mode=fail`.

**Q12.** What did Gradle 9.9 Release Notes change regarding `--tests`?  
**Answer:** More accurate filtering for certain JUnit Platform non-method tests.

**Q13.** Does “up to 65% faster” incremental Kotlin DSL compilation apply to every build?  
**Answer:** No, only to specific benchmarks when scripts recompile.

**Q14.** Does the Gradle 9.9 Wrapper guarantee preserving a custom distribution host?  
**Answer:** Not guaranteed; `distributionUrl` is regenerated.

**Q15.** Why run the Wrapper task in two passes?  
**Answer:** Update distribution configuration first, then sync scripts/JAR using the new Gradle version.

**Q16.** What kind of failure can AGP 8.x hit on Gradle 9.6+?  
**Answer:** Removed internal Problems API classes.

**Q17.** Can plugin vendor compatibility be inferred solely from the Gradle Matrix?  
**Answer:** No; read vendor docs and run tests.

**Q18.** Is `org.gradle.internal.*` a stable public API?  
**Answer:** No; high risk during upgrades.

**Q19.** What does the Java demo `UpgradeHello` print for `Ada`?  
**Answer:** `Gradle upgrade: Hello, Ada!`.

**Q20.** Can plain `javac/java` test the Gradle Wrapper?  
**Answer:** No.

**Q21.** Unsure if `--tests` still runs the same number of tests after upgrade—what should you inspect?  
**Answer:** XML/HTML reports and selectors.

**Q22.** Does setting `GRADLE_VERSION=9.9.0` automatically switch the Wrapper?  
**Answer:** No.

**Q23.** Which TestKit API selects the Gradle distribution?  
**Answer:** `GradleRunner.withGradleVersion("9.9.0")`.

**Q24.** Build is green, but Java bytecode is newer than the consumer runtime—is the upgrade done?  
**Answer:** No; fix target/test runtime compatibility.

**Q25.** When an upgrade fails, should you change Gradle/JDK/plugins/deps together to test?  
**Answer:** No; isolate each group and preserve evidence.

**Q26.** Why save versioned documentation links?  
**Answer:** Preserves evidence for the exact target even after `current` moves.

**Q27.** Is an alpha AGP mentioned in the Matrix automatically approved for production?  
**Answer:** No; check stable/vendor/organization policy.

**Q28.** `JavaCompile` cannot find a JDK 17 toolchain—is fixing the Daemon runtime enough?  
**Answer:** No; install/provision the proper JDK toolchain.

**Q29.** Why compare artifact reports after an upgrade?  
**Answer:** A passing build does not prove test counts, metadata, or bytecode remained intact.

**Q30.** Does a post-upgrade cache miss prove the build is broken?  
**Answer:** No; inspect task inputs, implementation, and history.

## 30. Checklist for Executing a Gradle Upgrade

- [ ] Record source/target Gradle versions and documentation date.
- [ ] Open the Compatibility Matrix tied to the exact target version.
- [ ] Distinguish Daemon JVM, compiler toolchain, and bytecode target.
- [ ] Confirm CI/IDE/local Daemon JVM meets target requirements.
- [ ] Ensure required JDK toolchains exist on runners.
- [ ] Review embedded Kotlin/Groovy, Android, and target OS/architecture.
- [ ] Check vendor compatibility for AGP/KGP/third-party plugins.
- [ ] Read Release Notes for features, behavior changes, and known issues.
- [ ] Read cumulative Upgrading Guides across the entire source→target path.
- [ ] Classify breaking changes and deprecations by owner.
- [ ] Run `--warning-mode=all` across key task graphs.
- [ ] Eliminate Gradle internal API usage in owned plugins.
- [ ] Update JDK/plugins beforehand or alongside the Wrapper as needed.
- [ ] Run the Wrapper task properly and review URL/scripts/JAR/checksum.
- [ ] Verify `./gradlew --version` shows the target Gradle and JVM.
- [ ] Test Java compile/release target against consumer runtimes.
- [ ] Verify JUnit selectors and test counts after changes.
- [ ] Pass CI build/test/check/integration/plugin functional tests.
- [ ] Verify IDE sync / Tooling API compatibility.
- [ ] Compare dependency graphs, POM/JAR outputs, and artifact behavior.
- [ ] Verify Configuration Cache / Build Cache do not mask correctness bugs.
- [ ] Ensure release CI never runs unreviewed PR code with secrets.
- [ ] Maintain a migration table with actions, owners, evidence, and rollback.
- [ ] Benchmark performance only under equivalent workloads/cache states.
- [ ] Record versioned documentation links for future review.

## 31. Official Documentation and Lookup Links

- [Gradle 9.9 Compatibility Matrix](https://docs.gradle.org/9.9.0/userguide/compatibility.html): Java Runtime, Kotlin, Groovy, Android, Target Platforms.
- [Gradle 9.9 Release Notes](https://docs.gradle.org/9.9.0/release-notes.html): new features/behavior changes/known issues.
- [Upgrading to Gradle 9.0.0](https://docs.gradle.org/9.9.0/userguide/upgrading_major_version_9.html): changes at the 8→9 boundary.
- [Upgrading within Gradle 9.x](https://docs.gradle.org/9.9.0/userguide/upgrading_version_9.html): breaking changes/deprecations in 9.x.
- [Upgrading within Gradle 8.x](https://docs.gradle.org/9.9.0/userguide/upgrading_version_8.html): when source is still on 8.x.
- [Gradle Wrapper](https://docs.gradle.org/9.9.0/userguide/gradle_wrapper.html): upgrading Wrapper/scripts/JAR/checksums.
- [Java Toolchains](https://docs.gradle.org/9.9.0/userguide/toolchains.html): JDK compiler/test separate from Daemon.
- [Gradle Feature Lifecycle](https://docs.gradle.org/9.9.0/userguide/feature_lifecycle.html): incubating/stable/deprecated/removal.
- [Gradle CLI](https://docs.gradle.org/9.9.0/userguide/command_line_interface.html): warning modes, stacktrace, dependency reports.
- [Java & JVM Testing](https://docs.gradle.org/9.9.0/userguide/java_testing.html): `Test`, JUnit Platform, filtering.
- [Gradle TestKit](https://docs.gradle.org/9.9.0/userguide/test_kit.html): plugin compatibility tests across distributions.
- [Gradle Configuration Cache](https://docs.gradle.org/9.9.0/userguide/configuration_cache.html): config-state API constraints.
- [Gradle Build Cache](https://docs.gradle.org/9.9.0/userguide/build_cache.html): cache results/invalidation.
- [Gradle Release Checksums](https://gradle.org/release-checksums/): official SHA-256 checksums.
- [Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin): vendor AGP/Gradle/JDK matrix.
- [Kotlin Gradle Plugin docs](https://kotlinlang.org/docs/gradle-configure-project.html): KGP/Gradle compatibility.
- [Gradle Releases](https://gradle.org/releases/): confirm release milestones and targets.

**Conclusion:** The Compatibility Matrix tells you **whether** a Gradle/JVM/toolchain/Kotlin/Groovy/AGP/OS combination is supported; Release Notes tell you **what** the new release improves and changes in behavior; Upgrading Guides tell you **what must be fixed** across versions. Read the docs along the source→target path, combine them with vendor matrices, resolve deprecations, and upgrade the Wrapper with checksum verification. A complete upgrade requires **tests, report counts, artifact/CI/IDE validation, and a rollback plan**, not just a `BUILD SUCCESSFUL` line.
