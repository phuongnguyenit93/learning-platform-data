# Incremental Upgrades and Verifying the Wrapper, Plugins, and Build Logic in Gradle

## 1. Goal: Controlled Gradle Upgrades, Not Just Changing Version Numbers

A Java project can build stably for years on a specific Gradle version, but staying pinned forever misses bug fixes, security updates, newer Java support, performance improvements, and modern build APIs. Conversely, editing `gradle-wrapper.properties` from an old version to a new one and running `build` can trigger a cascade of failures:

- The JVM currently running Gradle no longer meets the new Gradle requirements.
- Kotlin/Groovy DSL calls APIs that were deprecated and removed.
- External plugins use Gradle internal APIs or require different Gradle/JDK versions.
- `buildSrc`, included build `build-logic`, or in-house convention plugins fail to compile.
- Custom tasks depend on old configuration/lazy API behavior.
- Test discovery changes, the `test` task reports `NO-SOURCE`, or the number of executed tests drops.
- Build Cache / Configuration Cache masks stale inputs or incompatibilities.
- IDEs use a different Gradle JVM than CLI/CI.
- CI actions or runner images are no longer compatible.
- `jar`/publishing tasks produce artifacts differing from the original contract.

This lesson walks through **incremental upgrading**: capturing a baseline, auditing compatibility, fixing deprecations and plugins, bumping the Wrapper in small hops, verifying both build logic and the application, validating artifacts/CI, and finalizing or rolling back. Each step has **explicit acceptance criteria** rather than assuming “a green build means migration is done.”

### 1.1. Scope to Verify

| Component | What to Verify | Example |
| --- | --- | --- |
| **Gradle Wrapper** | Distribution version, scripts, JAR, checksum | `gradle/wrapper/gradle-wrapper.properties` |
| **JVM running Gradle** | Java runtime supported by the Gradle release | `./gradlew --version` |
| **Java toolchain** | Application compile/test Java version | `java { toolchain { ... } }` |
| **Core plugins** | Updated plugin APIs/behaviors | `java`, `application`, `maven-publish` |
| **Third-party plugins** | Compatibility/version and transitive classpath | Kotlin, Android, Shadow, analysis plugins |
| **Build scripts** | Kotlin/Groovy DSL, removed APIs, warnings | `build.gradle.kts`/`settings.gradle.kts` |
| **Internal build logic** | `buildSrc`, included builds, convention/binary plugins | `build-logic`, `Plugin<Project>` |
| **Task model** | Lazy registration, Provider inputs, test behavior | `tasks.register`, `@Input`, `@OutputFile` |
| **Dependency resolution** | Repositories, locks, metadata, plugin markers | `pluginManagement`, `libs.versions.toml` |
| **CI/IDE** | Actually runs the right Wrapper/JDK/toolchain | Gradle sync, release workflows |
| **Artifacts** | Contents, entrypoints, publication, hash/behavior | JAR, ZIP, container image |

**Avoid** simultaneously upgrading Gradle, Java language level, Kotlin Gradle Plugin, Android Gradle Plugin, switching DSLs, and rewriting build logic in one massive commit unless strictly forced. Those changes have compatibility dependencies, yet should be split into inspectable, rollback-friendly steps/PRs.

## 2. Understanding the Different Versions in One Gradle Build

A project can have multiple “Java” and “Gradle” versions active at the same time.

```text
Developer / CI
    |
    +-- Gradle Wrapper (8.x or 9.x distribution)
    |       |
    |       +-- Gradle Daemon JVM (e.g., JDK 17)
    |       |
    |       +-- build.gradle.kts / embedded Kotlin DSL runtime
    |       |
    |       +-- third-party Gradle plugins
    |       |
    |       +-- build-logic / buildSrc code (runs on Gradle JVM)
    |
    +-- Java Toolchains
            |
            +-- Application javac target
            +-- Test JVM when supported by plugin config
            +-- Javadoc and certain tool tasks
```

### 2.1. Gradle Runtime JVM Differs from Toolchain

`./gradlew --version` reports the Gradle version and associated runtime JVM. `java.toolchain.languageVersion.set(JavaLanguageVersion.of(17))` selects the Java compiler/tool for Java tasks; it **does not automatically change the JVM running the Gradle Daemon**.

For example:

- Gradle 9.x requires JVM **17 or newer** to run Gradle.
- A Java application can still target an older Java release via Java Toolchains if supported by Gradle and the compiler/toolchain.
- A binary Gradle plugin compiled to Java 21 bytecode may fail to load on a Java 17 Gradle Daemon even if the application uses a Java 21 toolchain.

Verify **three things separately**: Gradle runtime, plugin/build-logic bytecode target, and application Java toolchain.

### 2.2. The Gradle 8 → 9 Milestone Deserves Special Attention

Per official Gradle 9.0 migration guides:

- Gradle 9.0.0 requires **JVM 17+** for the Gradle Daemon.
- Kotlin DSL/embedded Kotlin moves to Kotlin 2.2 and Kotlin language level 2.2, which can affect Kotlin build logic.
- Groovy runtime upgrades to Groovy 4.
- Minimum Kotlin Gradle Plugin supported by Gradle 9.0 is **2.0.0**.
- Minimum Android Gradle Plugin supported by Gradle 9.0 is **8.4.0**.
- Certain legacy APIs such as `Project.exec` / `Project.javaexec` are removed in Gradle 9; migrate to `ExecOperations` or appropriate task types.
- Certain behaviors around test tasks, plugin validation, and Kotlin DSL changed; cross-check the migration guide.
- Kotlin DSL plugins built with Gradle 9.x have backward-compatibility limits due to Kotlin metadata; if publishing for users on older Gradle versions, check the matrix separately.

**Do not infer** that a plugin running on Gradle 8.14.6 will automatically run on 9.0.0. The thresholds above are for Gradle 9.0; for later 9.x releases, read the release notes and compatibility matrix for your exact target.

### 2.3. Evidence-Based Version Example

At the time of writing (November 9, 2026), official Gradle documentation lists **9.9.0**. An illustrative roadmap for a project starting on the 8.x branch is:

```text
Baseline: 8.14.6 (pre-Gradle 9 8.x milestone)
    |
    v
Fix warnings/plugins on the 8.x line
    |
    v
Gradle 9.0.0 + JVM >= 17
    |
    v
Fix migration breakages + verify full CI
    |
    v
Gradle 9.9.0 (step through required 9.x milestones)
    |
    v
Full CI + IDE + artifact/runtime validation
```

This is an **example of one 8.x → 9.x path**, not a rule that “every repository must step through exact 8.14.6 and 9.0.0.” If starting from 6.x or 7.x, read the 6→7 and 7→8 guides first and audit legacy plugins/toolchains. Target versions evolve over time; select a concrete release after reading release notes and support policies.

## 3. Capturing the Baseline Before Touching the Wrapper

### 3.1. Record Commit and Git State

On a real repository, start a migration branch and preserve a clear rollback point.

Linux/macOS:

```bash
git status --short
git rev-parse HEAD
./gradlew --version
java -version
./gradlew javaToolchains --console=plain
```

Windows PowerShell:

```powershell
git status --short
git rev-parse HEAD
.\gradlew.bat --version
java -version
.\gradlew.bat javaToolchains --console=plain
```

`javaToolchains` shows JDKs Gradle detects for toolchain resolution; output varies by Gradle version and environment. Inspect `git status` before editing so uncommitted developer changes do not sneak into the upgrade PR.

### 3.2. Collect Warnings from the Old Version

```bash
./gradlew help --warning-mode all --stacktrace --console=plain
./gradlew tasks --all --warning-mode all --console=plain
./gradlew clean check --warning-mode all --console=plain
```

`help` is a low-cost **configuration phase** check; `tasks` shows task registration; `clean check` should cover appropriate project tests/quality gates. Never automatically assume root `check` includes all integration tests or included-build `build-logic` tests.

Record:

- Warning text, source file/line/plugin.
- Pre-existing failures present before migration.
- Timing/CI runs and Gradle/JDK versions.
- Tests discovered/passed/failed/skipped.
- Artifact outputs, version, entrypoints, and smoke checks.
- Plugin IDs/versions and repositories.
- Current Build Cache / Configuration Cache status.

**Do not mash every deprecation into one indiscriminate commit.** Classify warnings into “code we can fix,” “third-party plugin to upgrade,” and “Gradle behavior changes.”

### 3.3. Build Scan When Permitted

```bash
./gradlew help --scan
```

Per Gradle upgrade guides, Develocity Build Scan's deprecations view can show richer details than the console. However, a Build Scan can upload build/environment data to external services or an organizational Develocity server: adhere to policies on source, logs, metadata, and credentials security. If disallowed, use `--warning-mode all` and save local logs.

### 3.4. Pre-Upgrade Inventory Table

| Item | Real Project Values to Record |
| --- | --- |
| Source commit | Locked Git SHA |
| Gradle version/distribution | From Wrapper, not guessed |
| Wrapper JAR checksum | Hash and verification against official checksums |
| Gradle Daemon JVM | Vendor/version/path |
| Java toolchains | Compiler/test targets |
| Kotlin DSL/embedded Kotlin | Per running Gradle version |
| Kotlin/Android/third-party plugins | Plugin IDs + versions |
| Build logic | `buildSrc`, `build-logic`, precompiled scripts |
| Key tasks | `clean check`, integration, publish, assemble |
| Java tests | Count, reports, JUnit version |
| Dependency locking/verification | Committed files, strict status |
| CI/IDE settings | Runner OS/JDK, Wrapper/Gradle JVM |
| Artifact contract | Files, manifests, runtime behavior |
| Known deprecations | Each warning and owner |

Never save just a screenshot of “BUILD SUCCESSFUL”; that is insufficient to prove migration preserved behavior.

## 4. A Controllable Step-by-Step Upgrade Plan

### 4.1. Phase 0 — Establish Quality Gates

Before changing versions, establish **a green baseline measurement**. If the build already fails today, record the failure and decide whether to fix it separately first; do not blame everything on the new Gradle version.

Minimum gate set for a Java project:

```text
Gradle help / configuration succeeds
Java main + test compilation succeeds
Required unit tests actually run and pass
Required integration tests run and pass
Build logic plugins compile and validate
Packaged JAR/distribution is usable
Dependency resolution/verification succeeds
CI clean checkout passes
IDE sync still works on supported IDE/JDK
No accidental publishing/deployment side effect
```

### 4.2. Phase 1 — Fix Deprecations While Still on Old Gradle

Many deprecations warn on 8.x yet become **errors** on 9.x. Fixing them while the old tool still runs isolates causes and simplifies code review.

Examples:

- Use `tasks.register`/`tasks.named` instead of eager task creation or removed Kotlin DSL syntax.
- Move task actions launching processes to `Exec`, `JavaExec`, or injected `ExecOperations`.
- Replace removed DSL properties per the migration guide.
- Use `Provider`/`Property` properly instead of reading environment or project state arbitrarily inside task actions.
- Upgrade plugins that have announced support for the target Gradle version.
- Minimize accessing Gradle internal packages.

### 4.3. Phase 2 — Upgrade Plugins per Compatibility Matrix

Before changing Gradle major:

1. Identify third-party plugin IDs and versions.
2. Read release notes/changelogs for each plugin.
3. Verify Gradle/JDK/Kotlin/AGP support ranges.
4. Update plugin versions in settings/version catalog/root plugins per project conventions.
5. Run `help`/`check` on the old Gradle version to catch breaking changes caused by the **plugin update**.
6. Record plugin versions that passed tests.

**Do not guess compatibility** solely from plugin version numbers. Gradle plugins run on the build-logic classpath and may depend on Gradle APIs, Kotlin/Groovy runtimes, and binary libraries.

### 4.4. Phase 3 — Bump the Wrapper One Milestone

Upgrade from 8.x to 9.0.0 and verify. If major blockers arise, roll back at the checkpoint. Once stable, proceed to 9.1/9.x toward your chosen target; you do not have to commit **every patch release**, yet every hop requires reading the corresponding breaking changes.

### 4.5. Phase 4 — Verify Build Logic

`buildSrc` and included build `build-logic` are **full Gradle builds** with their own sources and plugins, not “mere config files” that remain compatible automatically. Run validation/functional tests and verify the consumer build from root.

### 4.6. Phase 5 — Clean CI and Artifact Verification

After tests pass locally:

- Check out from a clean commit.
- Run the new Wrapper and a supported JVM.
- Execute required verification tasks.
- Inspect application output and JAR/distribution contents.
- Compare dependency locks and verification metadata.
- Run integration/CI/IDE smoke tests.
- Never publish production artifacts prior to release approval.

### 4.7. Phase 6 — Finalize or Roll Back

Merge only when all required gates pass. If a critical plugin does not yet support the target, hold the branch at a lower checkpoint while upgrading the plugin or replacing it with an approved alternative. Never force `--warning-mode none` and call the migration done.

## 5. Wrapper: The First Component to Verify

The Gradle Wrapper consists of:

```text
gradlew
gradlew.bat
gradle/
  wrapper/
    gradle-wrapper.jar
    gradle-wrapper.properties
```

- `gradlew` / `gradlew.bat`: launcher scripts.
- `gradle-wrapper.jar`: Java bootstrap code that downloads and invokes the distribution.
- `gradle-wrapper.properties`: URL, distribution version, checksum, and network options.

These files are typically **committed to Git**, including `gradle-wrapper.jar`. They form part of your supply chain: the Wrapper JAR executes **before any build script can inspect anything**.

### 5.1. Upgrade via the `:wrapper` Task

Example on Linux/macOS from a project root whose Wrapper is **already verified** and whose old Gradle still runs:

```bash
./gradlew :wrapper --gradle-version 9.0.0 --distribution-type bin
./gradlew --version
```

PowerShell:

```powershell
.\gradlew.bat :wrapper --gradle-version 9.0.0 --distribution-type bin
.\gradlew.bat --version
```

The first command updates `gradle-wrapper.properties` (`distributionUrl`) while preserving certain existing properties. Running `--version` executes through the newly configured distribution to verify it. When upgrading 8→9, the machine needs JVM 17+ to run the 9.0.0 distribution.

### 5.2. Run the Wrapper Task **Twice** to Sync Scripts and JAR

Gradle documentation explains that the first `:wrapper` run typically updates **properties**, while `gradle-wrapper.jar` and launcher scripts may not yet be updated by the new version. Once the new distribution runs, run it a second time:

```bash
./gradlew :wrapper --gradle-version 9.0.0 --distribution-type bin
./gradlew --version
git diff -- gradlew gradlew.bat gradle/wrapper/gradle-wrapper.properties
git status --short
```

Use `git diff --stat` to see whether the JAR changed in bytes (Git renders binary diffs differently). **Do not delete the Wrapper JAR** just because it is binary. If the JAR did not change, verify whether the upgrade needs a new wrapper JAR and validate its hash.

### 5.3. Next Milestone: 9.9.0 as a Current Example

Once migration to 9.0.0 passes gates and release docs allow proceeding:

```bash
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin
./gradlew --version
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin
```

For **Gradle 9.x**, `distributionUrl` in properties should specify the **full X.Y.Z version**, rather than writing `9` or `9.9` directly in the file. With `--gradle-version`, Gradle 9's CLI can accept shorthand forms and resolve the release, yet **pinning the full patch version** remains best for reproducibility and review.

**If your environment fetches Wrapper distributions from an internal mirror**, use the real mirror URL and hash per policy; never switch the URL to public endpoints just to bypass network ACLs.

### 5.4. Common Pitfall: Existing `distributionSha256Sum`

If the old `gradle-wrapper.properties` already contains `distributionSha256Sum` and you switch versions, Gradle may require **the checksum matching the new version** when running `wrapper`. Do not keep an 8.x ZIP checksum for a 9.x distribution.

Fetch the official checksum from Gradle distributions or the release-checksums page and pass `--gradle-distribution-sha256-sum`. Example POSIX shell (in a trusted environment, after verifying the URL source and existing Wrapper):

```bash
SUM="$(curl -fsSL https://services.gradle.org/distributions/gradle-9.0.0-bin.zip.sha256 | tr -d '\r\n')"
./gradlew :wrapper --gradle-version 9.0.0 \
  --distribution-type bin \
  --gradle-distribution-sha256-sum "$SUM"
./gradlew --version
./gradlew :wrapper --gradle-version 9.0.0 \
  --distribution-type bin \
  --gradle-distribution-sha256-sum "$SUM"
```

This script does not hard-code or guess a checksum from docs; it fetches the hash bytes from the official endpoint. In environments requiring release review, **cross-check the `SUM` value** via [Gradle release checksums](https://gradle.org/release-checksums/) or an independent approved source before committing. Never run this over an untrusted network/proxy without verifying TLS and distribution origin.

### 5.5. Wrapper ZIP Checksum Differs from Wrapper JAR Checksum

Two distinct checks:

| Target | How to Check | Purpose |
| --- | --- | --- |
| **Gradle distribution ZIP** | `distributionSha256Sum` in `gradle-wrapper.properties` | Verifies the downloaded ZIP archive |
| **`gradle-wrapper.jar`** | Compare JAR SHA-256 against official Gradle checksum list | Detects a tampered Wrapper JAR |
| **Launcher scripts** | Git diff review / trusted origin | Not covered by the ZIP checksum in properties |
| **Build logic and plugins** | Code review, dependency verification, tests | Executes with build permissions |

**Note:** ZIP checksums are normally verified by the Wrapper when **downloading fresh**. A previously downloaded/cached distribution may not be re-verified on every invocation. For clean-room verification, use an isolated Gradle User Home and trust policy.

### 5.6. Verify Wrapper JAR Before Running Untrusted Code

Linux:

```bash
sha256sum gradle/wrapper/gradle-wrapper.jar
```

macOS:

```bash
shasum -a 256 gradle/wrapper/gradle-wrapper.jar
```

PowerShell:

```powershell
(Get-FileHash gradle\wrapper\gradle-wrapper.jar -Algorithm SHA256).Hash.ToLower()
```

Then **compare** the actual value against the [official Gradle release-checksums table](https://gradle.org/release-checksums/). No single “sample” hash fits all Wrapper versions.

When CI uses a supported version of `gradle/actions/setup-gradle`, the action can **validate the Wrapper JAR** during setup. On untrusted repos, inspect the workflow before running; never assume a file named `gradle-wrapper.jar` is automatically official.

### 5.7. Do Not Confuse “Wrapper Updated” with “Project Migrated”

`./gradlew --version` succeeding proves only that the Wrapper launched the selected distribution. It does not prove:

- `settings.gradle.kts`/`build.gradle.kts` compile.
- Third-party plugins are compatible.
- `build-logic` compiles.
- The `test` task actually executes.
- The JAR/distribution is valid.
- IDE/CI/production runtimes are compatible.

Therefore, after updating the Wrapper, **always run at least `help`, build-logic checks, and full verification**.

## 6. Separating Plugin Versions from the Gradle Version

The Gradle version in the Wrapper and third-party plugin versions are **two independent axes**.

Example:

```kotlin
plugins {
    id("org.jetbrains.kotlin.jvm") version "2.2.20"
}
```

This is a **syntax illustration**, not advice to bump any project directly to the version shown. Choose plugin versions based on the plugin's compatibility matrix, target Gradle version, JDK, and other libraries.

### 6.1. Where Can Plugin Versions Live?

- Root `plugins` block with `apply false`.
- `settings.gradle.kts` under `pluginManagement.plugins`.
- Version catalog `gradle/libs.versions.toml` and aliases.
- Precompiled script plugins in `build-logic`.
- `buildSrc`, legacy root `buildscript` dependencies.
- Included plugin builds via `pluginManagement.includeBuild`.
- Environment `init.gradle`/`init.gradle.kts`.
- External convention plugins published to Maven/Plugin Portal.

**Do not check only root `build.gradle.kts` and conclude plugins were upgraded uniformly.** A plugin version pinned elsewhere can still pull in older code.

### 6.2. Plugin Repositories Differ from Application Repositories

In `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

configures plugin resolution, including plugin markers and implementations. Inside a project:

```kotlin
repositories {
    mavenCentral()
}
```

configures application dependencies. Both may point to servers, yet serve distinct roles. If a plugin upgrade fails with `Plugin not found`, check the plugin ID, marker/version, `pluginManagement.repositories`, and authentication rather than editing project `implementation` dependencies.

### 6.3. Signs of an Incompatible Plugin Version

| Error | What to Check |
| --- | --- |
| `Plugin was not found` | Plugin ID/version/repository/marker |
| `NoSuchMethodError` | Plugin calls an incompatible API/library version |
| `NoClassDefFoundError` | Plugin classpath/JDK/Gradle runtime |
| `UnsupportedClassVersionError` | Plugin bytecode is newer than the Gradle JVM |
| `Could not create task ...` | Old plugin task API, removed Gradle APIs |
| `A problem occurred configuring project` | Plugin `apply`, settings, extensions |
| `Could not find method ...` | Changed Kotlin/Groovy DSL/API |
| `ClassCastException` | Plugin classpath or Gradle model incompatibility |
| `Unknown Kotlin metadata version` | Kotlin DSL/build logic compiled incompatibly |
| `Failed to apply plugin` | Read plugin's `Caused by`, not just the wrapper |

Inspect the **stacktrace and first useful code frame**, check the plugin changelog and target Gradle support. Never resolve this by adding plugin JARs to the Java app's `runtimeClasspath`.

## 7. Internal Build Logic Must Also Be Migrated Like a Separate Project

Custom Gradle code can live in:

```text
root/
├── build.gradle.kts
├── settings.gradle.kts
├── buildSrc/
│   └── src/main/kotlin/...
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/...
```

### 7.1. `buildSrc`

`buildSrc` is automatically detected and built by Gradle to supply types/functions to build scripts. If it uses old APIs, the new Gradle version may fail **before any application task begins**.

Check:

- `buildSrc` plugins/dependencies.
- Kotlin/Groovy versions and source JVM target.
- Gradle API dependencies.
- `buildSrc` tests if any exist.
- Uses of `Project.exec`, legacy task APIs, eager configuration.
- Deprecated/removed extension APIs.

### 7.2. Included Build `build-logic`

An included build has its own `settings.gradle.kts` and `build.gradle.kts`. `pluginManagement.includeBuild("build-logic")` lets the root build resolve plugin IDs provided by the included build, yet **does not make the included build inherit all root repositories or dependency settings**.

Check:

- Included build's Gradle plugin development setup.
- Included build's repositories.
- Plugin implementation classes and descriptors.
- Build logic's toolchain/target.
- TestKit functional tests across multiple Gradle versions if the plugin is reused.
- Plugin version/cross-build compatibility.
- Task registration, configuration cache, and declared task inputs/outputs.
- Whether the root consumer can still apply the plugin after upgrading the Wrapper.

### 7.3. Precompiled Script Plugins

Files like:

```text
build-logic/src/main/kotlin/dev.learning.java-conventions.gradle.kts
```

are compiled into precompiled convention plugins per the plugin build model. Upgrading Kotlin DSL / embedded Kotlin can affect compiler handling, delegated properties, imports, code generation, and extension accessors.

Never treat precompiled script plugins as plain text files needing no testing. Run the plugin build and root consumer; if published to other projects, verify consumers' Gradle versions against the compatibility matrix.

## 8. Complete Hands-On Lab: Gradle Kotlin DSL + Java 17 + Included Binary Plugin

The lab is intentionally small yet covers all three layers to verify:

1. Root Gradle Wrapper.
2. Java application and JUnit tests.
3. Included build `build-logic` containing a Java binary Gradle plugin.

This is a **standalone sample project**, using no learner repository source—only official APIs and JDK 17.

### 8.1. Directory Tree

```text
gradle-upgrade-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/java/dev/learning/
│   │   ├── Totals.java
│   │   └── Main.java
│   └── test/java/dev/learning/
│       └── TotalsTest.java
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── src/main/java/dev/learning/
    │   ├── MigrationChecksPlugin.java
    │   └── MigrationCheckTask.java
    └── src/test/java/dev/learning/
        └── MigrationChecksPluginTest.java
```

Wrapper files must be **generated with a trusted Gradle `wrapper` task**, not copied as raw JARs from documentation. `build/`, `.gradle/`, and caches are generated at runtime; do not commit them.

### 8.2. Root Settings

**File `settings.gradle.kts`:**

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "gradle-upgrade-lab"
```

`includeBuild("build-logic")` inside `pluginManagement` lets the root `plugins` DSL apply plugin IDs registered by the included build. No Plugin Portal publication is needed for the lab; plugin source is built locally.

### 8.3. Root Build Script

**File `build.gradle.kts`:**

```kotlin
plugins {
    application
    id("dev.learning.migration-checks")
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("dev.learning.Main")
}

tasks.test {
    useJUnitPlatform()
}

tasks.named("check") {
    dependsOn("migrationCheck")
}
```

**Mechanism:**

- Core plugin `application` applies the Java plugin, creating `run`, `jar`, `test`, and `check`.
- Plugin `dev.learning.migration-checks` resolves from the included build and registers `migrationCheck`.
- `check` depends on `migrationCheck`, so build verification exercises the plugin implementation alongside tests.
- Java toolchain 17 applies to compile/test tasks without changing the Gradle Daemon JVM.
- JUnit dependencies live only on test classpaths.
- Neither Kotlin Gradle Plugin nor Android Gradle Plugin is used in the lab; on real projects, add the corresponding test matrices.

### 8.4. Application Java Source

**File `src/main/java/dev/learning/Totals.java`:**

```java
package dev.learning;

public final class Totals {
    private Totals() {
    }

    public static long sumUpTo(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        long result = 0;
        for (int i = 1; i <= n; i++) {
            result += i;
        }
        return result;
    }
}
```

**File `src/main/java/dev/learning/Main.java`:**

```java
package dev.learning;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        long result = Totals.sumUpTo(10);
        System.out.println("migration-lab=OK; total=" + result);
    }
}
```

**Exact stdout from the program:**

```text
migration-lab=OK; total=55
```

This is a deterministic result for input `10`. This article does not claim the program already ran on the learner's machine; stdout is the **expected output from the Java code**.

### 8.5. JUnit 5 Unit Tests

**File `src/test/java/dev/learning/TotalsTest.java`:**

```java
package dev.learning;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class TotalsTest {
    @Test
    void zeroHasZeroTotal() {
        assertEquals(0L, Totals.sumUpTo(0));
    }

    @Test
    void tenHasFiftyFiveTotal() {
        assertEquals(55L, Totals.sumUpTo(10));
    }

    @Test
    void negativeIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Totals.sumUpTo(-1)
        );
    }
}
```

Three independent test cases: zero, positive, and invalid input. During migration, if tests are not discovered and `test` prints `NO-SOURCE` or the XML report shows 0 tests, investigate before declaring QA PASS.

### 8.6. Included Build Settings

**File `build-logic/settings.gradle.kts`:**

```kotlin
rootProject.name = "build-logic"
```

### 8.7. Included Build Gradle Script

**File `build-logic/build.gradle.kts`:**

```kotlin
plugins {
    `java-gradle-plugin`
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

gradlePlugin {
    plugins {
        create("migrationChecks") {
            id = "dev.learning.migration-checks"
            implementationClass = "dev.learning.MigrationChecksPlugin"
        }
    }
}

tasks.test {
    useJUnitPlatform()
}
```

The Gradle Plugin Development Plugin `java-gradle-plugin` provides the Gradle API dependencies/integration needed for a Java binary plugin and TestKit, and generates the plugin descriptor from registration. Do not add `gradleApi()` manually without reason, as the plugin manages it.

**Critical when upgrading:** an included build is a separate Gradle build with its own dependencies and tests. Root `check` only runs `migrationCheck` registered by the plugin; it **does not automatically run `build-logic:test`** unless configured explicitly. Therefore add a dedicated gate testing the included build.

### 8.8. Java Gradle Plugin Implementation

**File `build-logic/src/main/java/dev/learning/MigrationChecksPlugin.java`:**

```java
package dev.learning;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class MigrationChecksPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getTasks().register(
                "migrationCheck",
                MigrationCheckTask.class,
                task -> {
                    task.setGroup("verification");
                    task.setDescription(
                            "Prove that included build logic can run"
                    );
                }
        );
    }
}
```

The plugin **lazily registers** the task via `TaskContainer.register`, avoiding eager `create`. It does not call deprecated `Project.exec`. Once applied, consumers see `migrationCheck`.

**File `build-logic/src/main/java/dev/learning/MigrationCheckTask.java`:**

```java
package dev.learning;

import org.gradle.api.DefaultTask;
import org.gradle.api.tasks.TaskAction;

public abstract class MigrationCheckTask extends DefaultTask {
    @TaskAction
    public void verifyBuildLogic() {
        getLogger().lifecycle("build-logic-check=PASS");
    }
}
```

The task only logs; it **has no output file and is not a cacheable task**. For production tasks creating outputs, declare `@Input`/`@OutputFile` and test up-to-date/build cache correctness. This example focuses on plugin API compatibility after upgrading Gradle.

### 8.9. Functional TestKit Test for the Plugin

**File `build-logic/src/test/java/dev/learning/MigrationChecksPluginTest.java`:**

```java
package dev.learning;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

final class MigrationChecksPluginTest {
    @TempDir
    Path fixture;

    @Test
    void appliesPluginAndRunsTask() throws IOException {
        Files.writeString(
                fixture.resolve("settings.gradle.kts"),
                "rootProject.name = \"fixture\"\n"
        );

        Files.writeString(
                fixture.resolve("build.gradle.kts"),
                "plugins { id(\"dev.learning.migration-checks\") }\n"
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(fixture.toFile())
                .withArguments("migrationCheck", "--stacktrace")
                .withPluginClasspath()
                .build();

        assertTrue(
                result.getOutput().contains("build-logic-check=PASS")
        );
    }
}
```

`java-gradle-plugin` adds TestKit dependencies and injects the plugin-under-test classpath so `withPluginClasspath()` works. This test **does not require publishing the plugin JAR** to a repository. It verifies plugin ID/descriptor, application, and real task execution.

### 8.10. Running the Lab from Root

Linux/macOS:

```bash
./gradlew --version
./gradlew help --warning-mode all --console=plain
./gradlew clean check --warning-mode all --console=plain
./gradlew -p build-logic test validatePlugins --console=plain
./gradlew run --quiet
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat help --warning-mode all --console=plain
.\gradlew.bat clean check --warning-mode all --console=plain
.\gradlew.bat -p build-logic test validatePlugins --console=plain
.\gradlew.bat run --quiet
```

**Line printed by the included plugin task during `check`:**

```text
build-logic-check=PASS
```

**Stdout from `run --quiet`:**

```text
migration-lab=OK; total=55
```

These are two **distinct** outputs: one from the Gradle task action, one from the Java application. Gradle prints task headings and `BUILD SUCCESSFUL` when `--quiet` is omitted; do not treat these two lines as the entire Gradle transcript.

### 8.11. Running Java Code Standalone with Java 17

From root:

Linux/macOS:

```bash
mkdir -p build/manual-classes
javac -d build/manual-classes \
  src/main/java/dev/learning/Totals.java \
  src/main/java/dev/learning/Main.java
java -cp build/manual-classes dev.learning.Main
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac -d build\manual-classes src\main\java\dev\learning\Totals.java src\main\java\dev\learning\Main.java
java -cp build\manual-classes dev.learning.Main
```

Exact stdout:

```text
migration-lab=OK; total=55
```

This verifies basic Java source compilation/execution but **does not replace** JUnit tests or build-logic TestKit checks. A working Java program does not prove Gradle plugin resolution on a new Wrapper works.

## 9. Running the Same Lab Across Two Gradle Versions

To verify compatibility, **hold sources and gates constant** while changing one version.

Example on a branch using Wrapper 8.14.6 (pre-upgrade):

```bash
./gradlew --version
./gradlew help --warning-mode all --console=plain
./gradlew clean check --console=plain
./gradlew -p build-logic test validatePlugins --console=plain
./gradlew run --quiet
```

Record results into the baseline. When upgrading to 9.0.0, re-run **the exact same command set** on the same source revision or a documented candidate change. Every test and behavior must pass.

### 9.1. Do Not Confuse Pre-Existing Failures with Regressions

Cases to distinguish:

- Baseline 8.14.6 fails: do not blame 9.0.0 for that failure.
- Baseline passes, 9.0.0 fails on a plugin: likely Gradle API/classpath compatibility.
- 9.0.0 passes, 9.9.0 fails: read migration notes for the intermediate 9.x releases.
- Root `check` passes, `build-logic:test` fails: migration is incomplete.
- Gradle build passes, app runtime output changes: also a regression.

### 9.2. Sample Acceptance Record

| Gate | 8.14.6 Baseline | 9.0.0 Candidate | 9.9.0 Candidate |
| --- | --- | --- | --- |
| Wrapper verified | To be measured | To be measured | To be measured |
| `help --warning-mode all` | To be measured | To be measured | To be measured |
| Root `clean check` | To be measured | To be measured | To be measured |
| `build-logic:test` | To be measured | To be measured | To be measured |
| `build-logic:validatePlugins` | To be measured | To be measured | To be measured |
| `migrationCheck` | To be measured | To be measured | To be measured |
| Java stdout | Compare to contract | Compare | Compare |
| IDE sync | To be measured | To be measured | To be measured |
| Clean CI | To be measured | To be measured | To be measured |
| Artifact contract | To be checked | To be checked | To be checked |

“To be measured” cells here are **process status placeholders** in a methodology table, not executed results or real project metadata. Never mark PASS until the gate has actually run.

## 10. Groovy DSL Equivalent for the Lab

If a project uses Groovy DSL, it can still apply the Java binary plugin above; swap only the Gradle DSL files.

**Root `settings.gradle`:**

```groovy
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'gradle-upgrade-lab'
```

**Root `build.gradle`:**

```groovy
plugins {
    id 'application'
    id 'dev.learning.migration-checks'
}

group = 'dev.learning'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

application {
    mainClass = 'dev.learning.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.named('check') {
    dependsOn 'migrationCheck'
}
```

**`build-logic/settings.gradle`:**

```groovy
rootProject.name = 'build-logic'
```

**`build-logic/build.gradle`:**

```groovy
plugins {
    id 'java-gradle-plugin'
}

group = 'dev.learning'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

gradlePlugin {
    plugins {
        migrationChecks {
            id = 'dev.learning.migration-checks'
            implementationClass = 'dev.learning.MigrationChecksPlugin'
        }
    }
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

Java sources and the TestKit test remain identical. This is an **alternative to Kotlin DSL**; do not keep both `build.gradle` and `build.gradle.kts` active in the same project.

### 10.1. Should Switching from Groovy DSL to Kotlin DSL Be Combined with a Gradle Upgrade?

Avoid combining them unless forced. Switching DSLs is its own migration affecting syntax, type-safe accessors, extension names, and API resolution; changing DSL and bumping Gradle major simultaneously makes errors hard to isolate.

Recommended order:

1. Keep the old DSL; fix deprecations and plugin versions.
2. Upgrade Gradle/Wrapper and verify.
3. If Kotlin DSL is still desired, migrate in a dedicated PR using the same correctness gates.

## 11. Gradle 9 Failures: Examples of Removed APIs

### 11.1. `Project.exec` Is Removed in Gradle 9

Some older build scripts/plugins use:

```groovy
// Legacy API example: do not use in Gradle 9.
project.exec {
    commandLine 'git', 'rev-parse', '--short', 'HEAD'
}
```

`Project.exec` and script-level `exec`/`javaexec` were removed in Gradle 9.0. To run an external process inside a task, prefer `Exec` or `JavaExec` task types:

**Gradle Kotlin DSL:**

```kotlin
tasks.register<Exec>("printCommit") {
    commandLine("git", "rev-parse", "--short", "HEAD")
}
```

**Gradle Groovy DSL:**

```groovy
tasks.register('printCommit', Exec) {
    commandLine 'git', 'rev-parse', '--short', 'HEAD'
}
```

These are **DSL-specific replacement snippets**, not tasks in the main lab. They require `git` on `PATH` and a repository with commits; output is **non-fixed** since it depends on the actual SHA.

For Java or Kotlin plugin code needing to run processes from a task, consider injected `ExecOperations`, following the service-injection/lifecycle API for your target version. Never move external commands recklessly into the configuration phase just to dodge removal errors.

### 11.2. Eager Task APIs and Removed Kotlin DSL Shorthand

Gradle favors lazy configuration:

```kotlin
tasks.register("verifyThings") {
    group = "verification"
    doLast {
        logger.lifecycle("verified")
    }
}

tasks.named("verifyThings") {
    description = "Small verification task"
}
```

This avoids `tasks.getByName(...)` or eager creation. If old build scripts used Kotlin DSL shorthand like `"taskName"()`, Gradle 9 removed that form; migrate to `tasks.named("taskName")` and appropriate APIs.

### 11.3. `WriteProperties.outputFile` Removed

The migration guide notes `WriteProperties.outputFile` was removed; replace with `destinationFile`. Kotlin DSL example:

```kotlin
import org.gradle.api.tasks.WriteProperties

tasks.register<WriteProperties>("writeBuildInfo") {
    destinationFile.set(layout.buildDirectory.file("generated/build-info.properties"))
    property("application", "gradle-upgrade-lab")
}
```

This snippet belongs in a build script with valid imports, not Java main source. Running the task produces the properties file. Verify exact APIs in your target version's migration guide; do not use legacy `outputFile`.

### 11.4. Further Kotlin DSL Delegated Property Changes in 9.x

The 9.x upgrading guide deprecates several Kotlin DSL delegates such as:

```kotlin
// Legacy style to review when preparing for Gradle 10:
val demoTask by tasks.registering
```

Replace with explicit APIs:

```kotlin
val demoTask = tasks.register("demoTask") {
    doLast {
        logger.lifecycle("demo")
    }
}
```

**Distinction:** a deprecation in 9.x signals a future migration step (some slated for removal in Gradle 10) and does not mean every syntax already fails on Gradle 9.0. Consult the exact release guide before rewriting.

### 11.5. Do Not Treat Gradle Internal APIs as a Public Contract

Plugin code importing `org.gradle.internal.*` may compile on one release yet break when internals change at runtime. Prefer `org.gradle.api.*` public APIs, `Provider`, `Property`, and Gradle task types; if a plugin relies on internal behavior, assess the risk and tighten matrix testing.

A `NoSuchMethodError` is not necessarily an app bug; it often means a plugin called an old Gradle API on a newer runtime.

## 12. Kotlin, Android, and Convention Plugins: Upgrade by Ecosystem

### 12.1. Kotlin Gradle Plugin (KGP)

Do not confuse:

- **Gradle's embedded Kotlin** used for Kotlin DSL/build logic.
- **Kotlin Gradle Plugin** applied to compile application/library Kotlin sources.
- **Kotlin compiler version** selected or driven by KGP.

Gradle 9.0 sets a minimum KGP per its migration guide, yet the Kotlin plugin also maintains its own Gradle/AGP/JDK support table. When upgrading KGP, test targets, compiler flags, source APIs, Kapt/KSP, and test behavior.

### 12.2. Android Gradle Plugin (AGP)

Android projects sit under constraints across Gradle, AGP, JDK, Kotlin, and the Android SDK. Before upgrading the Wrapper, read AGP release notes and minimum version tables so you do not move to Gradle 9 while your AGP version supports only older Gradle releases.

Gradle 9.0 started with minimum supported AGP 8.4.0 per the official Gradle migration guide; **actual suitability** still requires testing your exact AGP version and reading release notes. Do not read a minimum floor as a recommendation to run an end-of-life AGP release.

### 12.3. Precompiled Kotlin Script Plugin Compatibility

If a plugin is written in Kotlin DSL and **built with Gradle 9.x**, its Kotlin metadata may be unusable on much older Gradle versions. Gradle docs state Kotlin DSL plugins built with 9.x require consumer Gradle **8.11+**; for older consumers, build/publish from an appropriate Gradle version or update your support policy.

Thus “upgrading the producer publishing the plugin” and “upgrading consumers using the plugin” may require coordination. Do not assume changing only the root Wrapper suffices when a plugin serves multiple repositories.

### 12.4. Groovy 4 Compatibility

Gradle 9 upgrades the Groovy runtime to 4. If custom plugins or build logic use Groovy AST transforms, `MetaClass`, or third-party Groovy libraries, test against the target Gradle/Groovy environments. Do not fix `MissingMethodException` by stuffing multiple Groovy versions onto the same build classpath without understanding the conflict.

## 13. Migrating `buildSrc` and Convention Plugins in Order

### 13.1. Inventory Build Logic

Locate all build-logic sources actually in use:

```text
buildSrc/src/main/java/
buildSrc/src/main/kotlin/
buildSrc/src/main/groovy/
build-logic/src/main/java/
build-logic/src/main/kotlin/
build-logic/src/main/groovy/
gradle/libs.versions.toml
settings.gradle.kts
build.gradle.kts
*.gradle / *.gradle.kts
```

If a repository has multiple included builds, audit each independently. A project can contain both `buildSrc` and `build-logic`; do not assume they automatically share settings or version catalogs.

### 13.2. Build-Logic Smoke Tests Are a Mandatory Gate

Run:

```bash
./gradlew help --warning-mode all --console=plain
./gradlew -p build-logic test validatePlugins --console=plain
./gradlew check --console=plain
```

These commands fit the lab with `build-logic`. On real projects, substitute exact paths and Gradle tasks; if an included build does not apply `java-gradle-plugin`, it may lack `validatePlugins`.

### 13.3. Running Plugin TestKit Across Multiple Gradle Versions

When a plugin serves multiple builds, write TestKit functional tests selecting Gradle versions:

```java
GradleRunner.create()
        .withGradleVersion("9.0.0")
        .withProjectDir(fixture.toFile())
        .withArguments("migrationCheck", "--stacktrace")
        .withPluginClasspath()
        .build();
```

This is a **code fragment inside a TestKit test with imports/fixture**, not a standalone `main`. Add tests for `8.14.6` or `9.9.0` if they belong in your support matrix. TestKit may download the distribution on first run; the test runner's Gradle/JDK must support the tested version.

Crucial point: `withGradleVersion` controls the runtime for the **fixture build** inside the test, whereas the plugin-under-test was compiled by the **producer build**. If the producer compiled bytecode/APIs incompatible with the tested version, the test will fail—which is precisely the signal needed to define your support policy.

### 13.4. Do Not Claim Compatibility by Testing Only the New Wrapper

If a publicly published plugin supports both Gradle 8.x and 9.x, test across **every supported family** and evaluate Kotlin metadata/Gradle API changes. Passing once on 9.9.0 does not prove an 8.4.0 consumer works.

## 14. Configuration Cache, Build Cache, and Upgrade Regressions

When upgrading Gradle, changes to task implementations or plugins can cause cache misses or incompatibilities.

### 14.1. Build Cache

```bash
./gradlew clean check --no-build-cache --console=plain
./gradlew clean check --build-cache --console=plain
```

These two commands demonstrate two modes; **do not treat them immediately as a fair A/B benchmark** if cache population/state differs. For correctness, `--no-build-cache` verifies task actions regenerate outputs from fresh sources rather than restoring stale cached outputs.

If migration lowers cache hit rates, examine task implementation/classpath changes and inputs; never strip out an important input just to force `FROM-CACHE`.

### 14.2. Configuration Cache

```bash
./gradlew check --configuration-cache --console=plain
./gradlew check --configuration-cache --console=plain
```

The first invocation stores the entry; the second reuses it if eligible. If Gradle reports configuration-cache problems, inspect the report and fix custom plugins/tasks holding `Project` state or accessing disallowed APIs at execution time.

Avoid relying on `--configuration-cache-problems=warn` long-term to mask incompatibilities. And if the build did not use Configuration Cache at baseline, you do not have to enable it in the same PR as a Gradle major bump; roll it out as a separate optimization step.

### 14.3. Do Not Wipe All Caches as Step One

`--refresh-dependencies` re-checks metadata/artifacts via Gradle's resolution rules; it **does not fix removed Gradle APIs**. Deleting `~/.gradle` forces expensive CI/dev re-downloads, erases diagnostic clues, and introduces noise.

Read the error stacktrace, dependency reports, plugin compatibility notes, and migration guide before resetting caches. When suspecting a stale cache, use an isolated Gradle User Home or a deliberate cache-disabled invocation.

## 15. Gradle Dependencies, Plugin Repositories, and Locks

### 15.1. Version Catalogs Do Not Guarantee Compatibility

A version catalog centralizes versions:

**File `gradle/libs.versions.toml` — structure example:**

```toml
[versions]
junit = "5.10.2"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }

[plugins]
# Plugin aliases in real projects must select versions after compatibility review.
```

This is a **version catalog syntax example**; no need to add this file to the lab since the lab declares JUnit directly. Catalogs help prevent version skew but do not prove a plugin supports Gradle 9.

### 15.2. Dependency Locking

If the project uses locking, upgrading Gradle or plugins can alter the dependency graph. Inspect committed lockfiles, determine why versions changed, and never run `--write-locks` automatically inside release CI just to silence errors.

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
```

Run commands against the right project and configuration. In a multi-project root lacking `runtimeClasspath`, use `:app:dependencies` or the relevant subproject.

### 15.3. Dependency Verification

`gradle/verification-metadata.xml` records checksums/signatures of downloaded repository artifacts. When upgrading plugins/dependencies, review new metadata; never blindly regenerate all hashes and assume safety.

A release gate can enforce strict mode:

```bash
./gradlew --dependency-verification strict check
```

Never delete verification metadata or switch to `--dependency-verification off` just to pass a Gradle upgrade. For new artifacts, review publisher, checksum/signature, license, and source repository per policy.

### 15.4. Plugin Markers and Included Builds

For external plugins via `plugins { id(...) version ... }`, Gradle normally resolves a plugin marker by ID/version from `pluginManagement.repositories`. For the included-build plugin in the lab, `pluginManagement.includeBuild("build-logic")` builds local source.

During migration, check both paths:

- Does the local included plugin still apply?
- Do external/Plugin Portal plugins still resolve the right version/marker?
- In proxied CI environments, can plugin artifact dependencies be fetched?
- Do mirror/repository credentials have the right roles?

## 16. CI/CD Migration: Running the New Wrapper on Clean Runners

A Gradle upgrade verification pipeline should include:

```text
PR for Gradle upgrade
       |
       v
Review Wrapper URL/JAR/SHA + plugin diff
       |
       v
Clean checkout at exact commit
       |
       v
JDK supported for target Gradle
       |
       v
./gradlew help --warning-mode all
       |
       v
./gradlew -p build-logic test validatePlugins
       |
       v
./gradlew clean check --no-build-cache
       |
       v
Application runtime smoke + artifact check
       |
       v
IDE smoke (when applicable)
       |
       v
Required checks + reviewer approval
       |
       v
Merge; release pipeline deploys verified artifacts
```

### 16.1. Minimal Script for Linux CI

For the Section 8 lab:

```bash
set -e

./gradlew --version
./gradlew help --warning-mode all --console=plain
./gradlew -p build-logic test validatePlugins --console=plain
./gradlew clean check --no-build-cache --no-configuration-cache --console=plain
./gradlew run --quiet
```

The app line must be `migration-lab=OK; total=55`. CI must not grep stdout while ignoring `test` exit status; `set -e` ensures any nonzero command stops the job in POSIX shells.

### 16.2. PowerShell on Windows

```powershell
.\gradlew.bat --version
if ($LASTEXITCODE -ne 0) { throw "Gradle version check failed" }

.\gradlew.bat help --warning-mode all --console=plain
if ($LASTEXITCODE -ne 0) { throw "Gradle configuration failed" }

.\gradlew.bat -p build-logic test validatePlugins --console=plain
if ($LASTEXITCODE -ne 0) { throw "Build logic checks failed" }

.\gradlew.bat clean check --no-build-cache --no-configuration-cache --console=plain
if ($LASTEXITCODE -ne 0) { throw "Project verification failed" }

.\gradlew.bat run --quiet
if ($LASTEXITCODE -ne 0) { throw "Application smoke check failed" }
```

PowerShell does not always treat a native process nonzero exit code as a terminating error, so the snippet explicitly checks `$LASTEXITCODE`.

### 16.3. CI Security

- Never grant release/deploy credentials to untrusted pull requests.
- Verify the Wrapper JAR, URL, and distribution checksum before execution.
- Protect plugin repository credentials and secrets.
- Use controlled Gradle User Homes and mirrors.
- Never let shared remote caches accept `PUT` from untrusted PRs.
- Publish only after required approvals.
- Review GitHub Actions / CI runner image upgrades separately when needed.

### 16.4. IDE Sync

After CI passes, verify:

- IntelliJ / Android Studio uses the project's **Gradle Wrapper**.
- The IDE's Gradle JVM meets Gradle runtime requirements.
- Toolchain JDKs are detected by IDE/Gradle.
- Kotlin/Android plugin versions are compatible with IDE tooling.
- Imported modules, generated sources, and test configurations remain intact.
- No stale IDE caches cause inaccurate task/model displays.

If CLI passes while IDE sync fails, compare Gradle JVM, Tooling API, and plugin versions before wiping caches or downgrading Gradle.

## 17. Artifact Correctness: Do Not Trade Correctness for Speed

A migration can be falsely “green” if:

- `test` is disabled or sets `ignoreFailures=true`.
- Build scripts drop modules or source sets.
- A new plugin omits registering static analysis tasks.
- A custom task turns `NO-SOURCE` despite sources existing.
- CI runs only `assemble` instead of `check`.
- The JAR is missing classes, resources, or runtime dependencies.
- Deployment jobs rebuild artifacts on a different JDK/Gradle.
- Plugin publications lack markers or POMs.
- Configuration/Build Cache serves stale outputs.

To prevent this:

### 17.1. Inspect JAR Contents

For the lab:

```bash
./gradlew clean jar --no-build-cache --console=plain
jar tf build/libs/gradle-upgrade-lab-1.0.0.jar
```

Look for:

```text
dev/learning/Totals.class
dev/learning/Main.class
```

Do not assume a plain JAR bundles all external dependencies; this lab has no external main runtime dependencies. On real apps, inspect the actual `distZip`, Shadow JAR, Boot JAR, or container image you distribute.

### 17.2. Verify Runtime Behavior

```bash
./gradlew run --quiet
```

Stdout:

```text
migration-lab=OK; total=55
```

When moving Gradle 8→9, Java source/logic shouldn't change on its own, so this output must stay consistent. In production, add API/integration tests and ABI compatibility checks rather than relying on a single stdout line.

### 17.3. Test Reports

Inspect `build/test-results/test/` and `build/reports/tests/test/`. If a Gradle 9 migration drops tests due to discovery or source-set changes, check XML test counts. Never equate `BUILD SUCCESSFUL` with **the full test count having executed**.

### 17.4. Plugin Output

`migrationCheck` must exist and print when executed:

```text
build-logic-check=PASS
```

If the root project builds green yet lacks this task, the plugin may no longer be applied or the task graph changed; fix it even if main Java code still compiles.

## 18. Layer-by-Layer Troubleshooting After Each Upgrade Hop

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Wrapper fails to launch | Wrapper scripts/JAR/distribution URL | Review Wrapper diff, JAR SHA, download/checksum |
| JVM incompatible with Gradle 9 | Gradle Daemon runs an overly old JDK | Use a matrix-supported JDK 17+ |
| `UnsupportedClassVersionError` | Build plugin/Gradle bytecode newer than daemon JVM | Check `./gradlew --version` and plugin target |
| `Could not compile build file` | Kotlin/Groovy DSL API changed | Inspect `Where`, source line, migration guide |
| `Unknown property/method` | Removed/renamed extension/task API | Update DSL per release notes |
| `Project.exec` missing | API removed in Gradle 9 | Switch to `Exec`/`JavaExec`/`ExecOperations` |
| `NoSuchMethodError` in plugin | Binary plugin incompatible with Gradle API | Upgrade plugin or fix implementation |
| `Plugin not found` | Wrong marker/ID/version/repo | Check `pluginManagement.repositories`, credentials |
| `buildSrc` compilation fails | Kotlin/Groovy/Gradle API change | Inspect plugin dependencies/`buildSrc` code |
| Included `build-logic` fails | Incompatible plugin source or toolchain | Run `-p build-logic test validatePlugins` directly |
| `validatePlugins` fails | Task/plugin validation rules changed | Fix property annotations/toolchains |
| `test` unexpectedly `NO-SOURCE` | Test discovery/source sets changed | Inspect JUnit engine, test dirs/reports |
| Configuration Cache problem | Plugin holds unsupported state | Read problems report; fix API usage |
| Cache hit yields wrong output | Task input tracking/caching bug | Rebuild with `--no-build-cache`, fix inputs |
| Gradle Daemon disappears | JVM/OOM/crash/CI resource limits | Check daemon logs, JDK, heap/worker settings |
| IDE sync fails, CLI passes | Different IDE Gradle JVM / Tooling API | Update IDE settings and compatibility |
| Dependencies change unexpectedly | Plugin/transitive graph/version policy | Inspect lockfiles, `dependencyInsight` |
| Gradle 9 runs, Android build fails | AGP/KGP support mismatch | Consult official compatibility matrix |
| Kotlin DSL plugin builds, old consumers fail | Kotlin metadata minimum Gradle version | TestKit matrix / compatibility policy |
| Build gets faster, lint vanishes | Task graph / quality gate changed | Compare `tasks --all` and required CI checks |
| JAR contents changed | Packaging/reproducibility/compile API | Compare entries and runtime tests |
| Upgrade QA passes, publish fails | Maven marker/publication changed | Test staging publication / consumer resolution |

### 18.1. Logical Diagnostic Sequence

1. Read the full `What went wrong` output and `--stacktrace`.
2. Verify actual running Gradle/JDK/Wrapper versions.
3. Isolate whether failure is in Wrapper, settings, plugin resolution, build logic, task, or app runtime.
4. Cross-check deprecations/removed APIs for the exact migration hop.
5. Check plugin changelogs and support matrices.
6. Test small targeted tasks first: `help`, `build-logic:compileJava`, `test`.
7. Run the full gate suite on a clean checkout.
8. Record every fix; do not change five things at once.
9. If test/artifact correctness regresses, roll back to the checkpoint.
10. Advance to the next Gradle milestone only after every gate at the current hop passes.

## 19. Checklist for Upgrading from 8.x to 9.x

### 19.1. Before Upgrading

- [ ] Have a rollback Git branch/tag and baseline commit.
- [ ] Verify Wrapper version and JAR checksum.
- [ ] Confirm the Gradle Daemon JVM will meet the 17+ requirement.
- [ ] Inventory Java toolchains and test runtimes separately.
- [ ] Run `help --warning-mode all` on the old version.
- [ ] Record every deprecation with file/line/plugin.
- [ ] Inventory KGP/AGP/third-party Gradle plugins and support ranges.
- [ ] Inventory `buildSrc`, included builds, and precompiled script plugins.
- [ ] Confirm required unit/integration/quality gates currently pass.
- [ ] Document artifact/runtime/public API contracts.
- [ ] Inspect dependency locks and verification metadata.
- [ ] Review migration guides for every relevant intermediate version.

### 19.2. While Upgrading Wrapper and Plugins

- [ ] Upgrade plugins needed to support the target Gradle version.
- [ ] Fix deprecated/removed APIs in root build scripts.
- [ ] Update `buildSrc`/`build-logic` for compiler/Gradle API changes.
- [ ] Run `:wrapper` with the target version and correct checksum.
- [ ] Run `:wrapper` a second time when needed to sync scripts/JAR.
- [ ] Validate `gradle-wrapper.jar` against official hashes.
- [ ] Verify `distributionUrl` and `distributionSha256Sum`.
- [ ] Review `git diff`; do not delete the Wrapper JAR.
- [ ] Run `--version` using the newly upgraded Wrapper.
- [ ] Do not enable untested experimental features by default.

### 19.3. After Each Hop

- [ ] `help --warning-mode all` succeeds.
- [ ] Build-logic compile/TestKit tests pass.
- [ ] `validatePlugins` passes if the plugin project has that task.
- [ ] Root `clean check` passes.
- [ ] JUnit tests are actually discovered and executed.
- [ ] App runtime smoke output matches contract.
- [ ] JAR/distribution still contains required files and entrypoints.
- [ ] Dependency graph/locks reviewed.
- [ ] No critical deprecations ignored.
- [ ] Configuration/Build Cache correctness does not regress.
- [ ] Clean CI runner and IDE sync pass.
- [ ] Release jobs use no unreviewed credentials/plugins.
- [ ] Do not advance further or merge while failures remain.

## 20. Common Misconceptions

**Misconception 1: “Changing `distributionUrl` completes a Gradle migration.”** False; you must sync Wrapper files and verify runtime, plugins, build logic, tests, and artifacts.

**Misconception 2: “Setting Java toolchain to 17 means the Gradle Daemon runs Java 17.”** False; inspect the actual Gradle runtime JVM.

**Misconception 3: “`help` passing means `check` passes.”** False; `help` mainly tests configuration, not compilation, testing, or packaging.

**Misconception 4: “If a plugin compiles, every consumer Gradle version can use it.”** False; APIs, Kotlin metadata, and Gradle runtime matrices differ.

**Misconception 5: “`buildSrc`/`build-logic` are outside the scope of upgrading Gradle.”** False; Gradle builds them and plugin code executes inside Gradle.

**Misconception 6: “Having a version catalog makes plugins compatible with the Wrapper.”** False; catalogs only centralize version references.

**Misconception 7: “`--refresh-dependencies` fixes removed Gradle APIs.”** False; fix build logic or upgrade plugins.

**Misconception 8: “Disabling tests/analysis tasks is a valid shortcut under deadline pressure.”** False; it destroys verification coverage.

**Misconception 9: “The Wrapper JAR is just an auxiliary binary you can skip committing.”** False in standard Wrapper workflows; it must be committed and verified.

**Misconception 10: “`distributionSha256Sum` verifies the Wrapper JAR automatically.”** False; that checksum covers the Gradle distribution ZIP; verify the JAR separately.

**Misconception 11: “Running the Wrapper task twice always makes identical edits.”** The first run typically updates properties; the second can update scripts/JAR.

**Misconception 12: “Gradle 9 automatically switches your app's JDK bytecode target to Java 17.”** False; app Java toolchains/targets are configured separately.

**Misconception 13: “Every deprecation in 9.x is already removed immediately.”** False; consult the exact migration/version notes.

**Misconception 14: “IDE Run working proves CI Wrapper checks pass.”** False; the IDE may use a different Gradle JVM/model or stale compiled outputs.

**Misconception 15: “One clean build passing proves a public plugin supports all of Gradle 8/9.”** False; run a TestKit/consumer version matrix.

**Misconception 16: “If code compiles and the test task does not fail, tests passed.”** False; `NO-SOURCE` or 0 tests must be investigated when tests are expected.

## 21. Practice Exercises

**Exercise A — Inventory.** On one of your Gradle projects, record the exact Wrapper version, Gradle Daemon JVM, application toolchain, and plugin versions. Why separate these three axes?

**Exercise B — Deprecations.** Run `./gradlew help --warning-mode all` and categorize warnings across root scripts, third-party plugins, and `buildSrc`/`build-logic`.

**Exercise C — Wrapper files.** List the four Wrapper files and explain which handles Gradle distribution delivery and which is Java bootstrap code.

**Exercise D — Checksums.** Compare the actual hash of `gradle-wrapper.jar` against official release checksums; contrast verifying the JAR with `distributionSha256Sum` for the ZIP.

**Exercise E — Running Wrapper twice.** On a disposable lab branch, upgrade to a supported version and inspect `git diff` after pass one and pass two. Why inspect all Wrapper files?

**Exercise F — Java 17 lab.** Build the full root and `build-logic` from Section 8; run `clean check`, `build-logic:test validatePlugins`, and `run --quiet`; confirm both signature output lines.

**Exercise G — Migration matrix.** Test sequentially on 8.14.6 and 9.0.0 with the same lab/source. Record executed tests, runtime output, deprecations, and plugin validation.

**Exercise H — Plugin incompatibility.** In a copy of build logic, intentionally use a removed Gradle API. Read the compile/runtime failure on target Gradle and replace it with a public API.

**Exercise I — `Project.exec`.** Locate legacy usage and migrate the task to `Exec`/`JavaExec` or injected `ExecOperations`; verify functionality and ensure no process runs during configuration.

**Exercise J — Kotlin DSL delegates.** Convert `by tasks.registering` to the explicit `tasks.register` API. Explain why Gradle 9.x warns ahead of Gradle 10.

**Exercise K — KGP/AGP.** Build a Gradle/JDK/Kotlin/AGP support matrix for a real Android or Kotlin project from official release notes before altering the Wrapper.

**Exercise L — Precompiled conventions.** Create an experimental precompiled script plugin or binary plugin; verify compiling/applying it in root and another included build.

**Exercise M — TestKit versions.** Use `withGradleVersion(...)` in functional tests across multiple supported versions. Why aren't producer Gradle version and consumer version necessarily the same?

**Exercise N — Duplicate plugin versions.** Suppose root `plugins` specifies one version while `buildSrc`/`build-logic` uses another. Trace where versions are declared, classpath conflicts, and a migration plan.

**Exercise O — Test discovery.** Intentionally misconfigure a test source path in a copy. Why does `BUILD SUCCESSFUL` with `test NO-SOURCE` fail QA standards?

**Exercise P — CI.** Write a job featuring clean checkout, pinned JDK, Wrapper validation, `help --warning-mode all`, build-logic tests, root `check`, and app smoke test.

**Exercise Q — Configuration Cache.** Enable the cache after the Gradle upgrade passes; resolve any problems report entries and verify cache-reuse runs.

**Exercise R — Rollback.** If Gradle 9.x fails on an unsupported plugin, describe rolling back to the checkpoint version while preserving previously tested production artifacts.

**Exercise S — Dependency security.** When a plugin update alters verification metadata, outline reviewing artifacts/hashes instead of disabling strict verification.

**Exercise T — Artifact consistency.** Compare JAR entries, test XML, runtime output, and dependency graphs before and after upgrading Gradle; when should a migration be rejected despite a passing build?

### Self-Check Questions

1. How does the Gradle Wrapper differ from a system-installed Gradle?
2. Why does Gradle 9 require JVM 17+ while Java applications can target another version?
3. What does `./gradlew --version` tell you that `java.toolchain` does not?
4. What does `javaToolchains` help inspect?
5. Why is running `help --warning-mode all` before upgrading useful?
6. Can Build Scan show richer deprecation details than the console?
7. Why fix deprecations on the older Gradle version whenever possible?
8. Why upgrade third-party plugins before bumping the Wrapper major version?
9. Why do `buildSrc`/`build-logic` also need tests?
10. How does a precompiled script plugin differ from a binary plugin?
11. What role does `pluginManagement.includeBuild` serve?
12. Which metadata does the Java Gradle Plugin Development plugin help generate?
13. Why is `tasks.register` preferred over eager creation?
14. `Project.exec` was removed in Gradle 9—what APIs replace it?
15. What replaces `WriteProperties.outputFile`?
16. What risk do Kotlin DSL delegates in 9.x pose when moving to Gradle 10?
17. Which Kotlin DSL language version does Gradle 9.0 use?
18. What minimum consumer Gradle version is needed for a Kotlin DSL plugin built with Gradle 9?
19. How do the Kotlin Gradle Plugin and embedded Kotlin differ?
20. Why check AGP's own compatibility matrix when upgrading an Android build?
21. Why doesn't a version catalog guarantee plugin compatibility?
22. How does the distribution checksum differ from the Wrapper JAR checksum?
23. Why should you never run an unverified Wrapper from an untrusted checkout?
24. Why run `:wrapper` twice when syncing everything fully?
25. Should Gradle 9.x `distributionUrl` pin `X.Y.Z`?
26. Can `--refresh-dependencies` fix classloader binary incompatibilities?
27. What does `test NO-SOURCE` in a project with tests signal?
28. Why doesn't root `check` automatically run tests in every included build?
29. What do `--no-build-cache` and `--no-configuration-cache` help isolate?
30. If an error occurs only in the IDE while CLI passes, which version axes should you inspect?
31. Why preserve artifact/runtime contracts when changing Gradle?
32. Which state allows advancing to the next Gradle milestone?

## 22. Official References

- [Gradle — Upgrading within Gradle 9.x.y](https://docs.gradle.org/current/userguide/upgrading_version_9.html)
- [Gradle — Upgrading to Gradle 9.0.0](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html)
- [Gradle — Gradle Wrapper and Upgrading](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html)
- [Gradle — Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html)
- [Gradle — Testing Plugins with TestKit](https://docs.gradle.org/current/userguide/test_kit.html)
- [Gradle — Logging](https://docs.gradle.org/current/userguide/logging.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle — Troubleshooting](https://docs.gradle.org/current/userguide/troubleshooting.html)

**Remember:** Upgrading Gradle should proceed through **rollback-capable milestones**: capture a baseline, fix deprecations, verify plugin compatibility, update and verify the Wrapper (JAR/ZIP/scripts), distinguish Gradle JVM from Java toolchains, test both the application and `buildSrc`/`build-logic`, validate artifacts and clean CI, and only then finalize. `./gradlew --version` succeeding is merely the starting line; a successful migration proves **both build logic and the product remain correct** after every step.
