# Preserving Dependency, Testing, and Packaging Behavior During Gradle Migration

## 1. Goal: Change the Tool or Version Without Changing the Product Contract

This lesson belongs to the **Upgrades and Migration** group under **Build Tool Gradle**. A migration can involve:

- Upgrading the **Gradle Wrapper** from an older version to a newer one, especially Gradle 8.x to 9.x.
- Converting **Groovy DSL to Kotlin DSL** within the same Gradle build.
- Migrating **Maven/Ant to Gradle**, from multi-module Maven to multi-project Gradle.
- Upgrading plugins such as Java, Kotlin, Spring Boot, Shadow, JaCoCo, publishing, or testing integrations.
- Splitting a monolith into subprojects, changing repositories, or changing CI runners/JDKs while keeping the product equivalent.

A **successful** migration does not merely mean `./gradlew build` exits with code 0. It must preserve the **observable contracts** accepted by the team:

1. **Dependency contract:** right modules/versions/variants, compile/runtime/test classpaths, API exposure, exclusions, BOM alignment, repository trust, and artifact integrity.
2. **Test contract:** the same tests or intended test scope, same engine, assertions, test inputs/JVM flags, outcomes, and coverage thresholds without silently dropping tests.
3. **Packaging contract:** right artifact coordinates, JAR/ZIP/TAR/WAR names and types, classes/resources, manifest, launchers, runtime libraries, metadata, permissions, and publish outputs.
4. **Runtime contract:** identical application behavior, exit codes/stdout/stderr or public APIs/protocols, Java target, startup flags, and real-environment execution.
5. **Reproducibility/security contract:** lockfiles, verification metadata, signatures, secrets, and controlled binary sources; where byte-identical outputs are required, a dedicated verification process exists.

This lesson uses a runnable **Gradle Kotlin DSL + Java 17 multi-project sample**, tested and archive-checked by a second Java 17 program. It then walks through capturing a baseline, comparing two versions, detecting drift, and locking down quality gates in CI.

**Principle:** migration must separate **tooling changes** from **business/dependency changes**. If you simultaneously upgrade 25 libraries, swap the Java runtime, and alter packaging formats, pinpointing root causes when outputs diverge becomes very difficult.

## 2. Distinguishing “Behavioral Parity” from “Byte Parity”

| Equivalence Level | Question | Verification Example |
| --- | --- | --- |
| Behavioral parity | Do users/other apps observe the same results? | Java output, API contract, integration tests |
| Dependency parity | Do resolved modules/versions/variants match the baseline? | `dependencies`, `dependencyInsight`, lockfiles |
| Test execution parity | Did the exact expected tests and engine execute? | XML reports, test counts, failures/skips |
| Packaging semantic parity | Do JAR/ZIP/metadata contents satisfy the contract? | `jar tf`, manifest, distribution `lib`/`bin` |
| Binary reproducibility | Do two builds produce identical bytes/hashes? | SHA-256, controlled environment, reproducible archive settings |
| Publication parity | Do consumers receive the right group/artifact/version/POM/Gradle metadata? | Local publish and consumer smoke tests |

Two JARs can have **different hashes** due to entry timestamps, file ordering, manifest metadata, build-info, launcher scripts, or Java compiler patch versions while producing identical Java runtime behavior. Conversely, two nearly identical JARs **missing one transitive runtime dependency** in the distribution can throw `NoClassDefFoundError` on deployment.

Therefore, define the **required parity level per artifact**:

- **Public library:** semantic API + dependency metadata + binary/ABI compatibility + JAR contents.
- **CLI app:** startup/exit/stdout/stderr + runtime classpath + launcher/distribution layout.
- **Web service:** endpoints/configuration/integration tests + container/package contents.
- **Release artifacts requiring reproducibility:** add byte-for-byte SHA-256 checks once inputs/toolchains are sufficiently pinned.
- **Internal build task:** input/output/task graph contract and CI automation.

Never treat matching SHA-256 hashes as the sole criterion, nor ignore hash differences when policy mandates reproducible releases.

## 3. Locking Down the Baseline Before Editing Any Build Script

### 3.1. Explicitly Recording “Before” and “After”

Every migration needs a minimum baseline table:

| Attribute | Before | After | Assessment |
| --- | --- | --- | --- |
| Gradle/Maven version | Recorded from CLI | Recorded from CLI | Intentional |
| JDK running build | Vendor + version | Vendor + version | Compatible |
| Java target/toolchain | Java 17 | Java 17 | No drift |
| Modules | `:api`, `:app` | `:api`, `:app` | Correct graph |
| Runtime dependencies | Coordinates/selected versions | Coordinates/selected versions | Unchanged unless approved |
| Test cases | Counts and test names | Counts and test names | No lost tests |
| Test engine/JVM args | JUnit Jupiter + config | Equivalent | No reduced coverage |
| JAR contents | Inventory + manifest | Inventory + manifest | Matches contract |
| Distribution | `bin`s/`lib`s/config | `bin`s/`lib`s/config | Runnable |
| Artifact identity | group/name/version | group/name/version | Consumers unbroken |
| Publish metadata | POM/Gradle metadata | POM/Gradle metadata | Scopes/variants correct |

Reporting “Before: BUILD SUCCESSFUL, After: BUILD SUCCESSFUL” is insufficient. Preserve evidence of the graph, actually executed tests, archive inventory, and binary behavior.

### 3.2. Storing Evidence Outside Build Outputs

For example, store baseline artifacts in an **external directory** or CI artifacts so `clean` never wipes them:

~~~text
migration-evidence/
├── before/
│   ├── versions.txt
│   ├── projects.txt
│   ├── compile-classpath.txt
│   ├── runtime-classpath.txt
│   ├── test-runtime-classpath.txt
│   ├── test-results/
│   ├── artifact-inventory.txt
│   ├── manifest.mf
│   ├── sha256.txt
│   └── expected-behavior.txt
└── after/
    └── ...
~~~

This structure is an **evidence storage plan**; Gradle does not generate these files just by running `build`. In practice, save them as CI job artifacts with proper access controls instead of committing generated outputs or secrets to the repo.

### 3.3. Controlling Execution Conditions for Baselines

Pin or record:

- Gradle Wrapper distribution, plugins, and build script commit SHA.
- JDK major/vendor/patch versions running Gradle and JDK toolchains.
- OS/architecture, locale, timezone, and file encoding.
- Gradle repositories/mirror URLs, credential scopes, and network policies.
- Test environment variables/system properties, fixtures, and external services.
- Build Cache / Configuration Cache / daemon state; separate warm and cold runs when measuring performance.
- Dependency lock state, verification metadata, and plugin versions.
- Build-time values like commit/version/build timestamps and signing inputs.

A byte-for-byte comparison across Windows JDK 17.0.x and Linux JDK 21 with different plugins and timestamps will fail even when the migration is functionally sound. Never alter benchmark conditions without documenting why.

## 4. Migration Workflow with Checkpoints and Rollback

~~~text
Freeze baseline (old build)
            |
            v
Capture dependencies + tests + archives + runtime
            |
            v
Change one layer:
  Wrapper OR DSL OR plugins OR build system
            |
            v
Resolve model & task graph
            |
            v
Dependency parity gate
            |
            v
Test execution parity gate
            |
            v
Packaging/publishing/runtime gate
            |
            v
Reproducibility/security review
            |
       +----+----+
       |         |
     PASS       FAIL
       |         |
       v         v
  Candidate   Revert/repair one change
       |
       v
CI matrix, staged release, monitor, promote
~~~

**Rollback needs a concrete path:** keep baseline Wrapper/build files in Git, retain verified baseline artifacts, never overwrite released binaries in repositories, and do not delete old lockfiles prematurely. Use a dedicated branch/PR for migration; if it fails, revert the build config commit via standard workflow rather than running `--refresh-dependencies` as a “rollback.”

## 5. Dependency Parity: What to Compare?

Key questions:

1. **Declared dependencies:** do `implementation`/`api`/`runtimeOnly`/`compileOnly`/`testImplementation` match original intent?
2. **Resolved dependencies:** which **versions** did Gradle ultimately select after conflict resolution, BOMs, constraints, capabilities, attributes, and substitutions?
3. **Variant parity:** does a consumer receive the API variant or runtime variant? Java libraries expose distinct `apiElements` and `runtimeElements`.
4. **Transitive scope:** is a library exported in the consumer API or kept internal?
5. **Module identity:** group/name/version, classifier, extension, repository origin.
6. **Artifact bytes:** the same version coordinate on a different private mirror could serve different binaries.
7. **Exclusions:** did the old build exclude logging/XML/test-engine libraries? Does the new build preserve them?
8. **Plugin/tooling dependencies:** Gradle's plugin classpath sits outside the app runtime classpath; keep them separate.
9. **Lock/verification policy:** are dependency versions, SHA-256s, and signatures controlled and reviewed?
10. **Dynamic/changing versions:** if the baseline uses `1.+` or `SNAPSHOT`, resolution can drift independently of migration.

### 5.1. Declared Differs from Resolved

A line like:

~~~kotlin
implementation("com.example:library:1.0")
~~~

is an **illustrative fragment**, not a claim that the artifact exists. Gradle can select a newer version due to a transitive dependency, constraint, platform, or conflict rule. Comparing strings inside `build.gradle.kts` alone is **insufficient**.

Use:

~~~bash
./gradlew :app:dependencies --configuration compileClasspath --console=plain
./gradlew :app:dependencies --configuration runtimeClasspath --console=plain
./gradlew :app:dependencies --configuration testRuntimeClasspath --console=plain
~~~

and inspect selection reasons:

~~~bash
./gradlew :app:dependencyInsight \
  --configuration runtimeClasspath \
  --dependency junit-jupiter \
  --console=plain
~~~

In the lab, JUnit sits only in `test` configurations; to inspect JUnit, query `testRuntimeClasspath` instead of `runtimeClasspath`. A `runtimeClasspath` report omitting JUnit is **expected behavior**, not a bug.

### 5.2. Do Not Compare Raw Dependency Reports Byte-for-Byte

Different Gradle versions can alter formatting, arrows, task headers, selection-reason wording, and display order. Normalize into sets of `group:name:resolvedVersion + variant/capability` for automation. Keep raw reports for investigation, treating raw log diffs as a **signal**, not the final parity verdict.

### 5.3. Direct/Transitive Dependencies and Dependency Trees

A dependency absent from the build script can still appear on `runtimeClasspath` transitively. When comparing a Maven baseline's `dependency:tree` against a Gradle candidate using variant-aware resolution, compare edges and scopes semantically, not just artifact names.

## 6. Maven Scopes to Gradle Configurations

When migrating from Maven:

| Maven | Common Gradle Equivalent | Notes |
| --- | --- | --- |
| `compile` for public API | `api` (Java Library) | Public consumer `compileClasspath` needs the type |
| `compile` for internal use | `implementation` | Prevents leaking unneeded APIs |
| `provided` | `compileOnly` or plugin-specific provided | Runtime container must genuinely supply the dependency |
| `runtime` | `runtimeOnly` | Runtime only |
| `test` | `testImplementation`/`testRuntimeOnly` | Match JUnit engine/launcher setup |
| `annotationProcessorPaths` | `annotationProcessor` | Does not put processor onto runtime |
| `dependencyManagement` BOM | `platform(...)` or `java-platform` | BOM constraints differ from forced versions |
| Maven modules | Gradle `include(":...")` | Reconcile module paths, groups, and artifact names |

**No absolute 1:1 mapping** exists for every Maven plugin scope or optional dependency. Evaluate Maven `optional`, `dependencyManagement`, classifiers, profiles, and shade configurations case by case.

### 6.1. When to Choose `api`?

If a library's public class or method uses `com.vendor.Type` in its method signature, consumers generally need that dependency on their compile classpath; declare `api` via `java-library`. If the type appears only inside method bodies, `implementation` is usually right. Getting this wrong can leave the internal module compiling (via its wider classpath) while breaking downstream consumers.

### 6.2. Version Constraints and BOMs

~~~kotlin
dependencies {
    implementation(platform("org.example:vendor-bom:1.2.3"))
    implementation("org.example:vendor-api")
}
~~~

This **illustrative snippet uses fictional coordinates** and does not run standalone. `platform` imports constraints without **automatically adding every BOM module**. `enforcedPlatform` imposes stricter forced versions that can leak to downstream consumers; never swap `platform` for `enforcedPlatform` just to “silence conflicts” during migration.

When moving a Maven BOM into a Gradle catalog, remember **version catalogs primarily declare requested versions** rather than applying constraints across transitive graphs like a platform. Migrations must still inspect resolved classpaths.

## 7. Dependency Locking and Verification: Keeping Resolution Stable

Gradle dependency locking pins selected versions of direct and transitive dependencies for enabled configurations. It preserves the version graph across migrations and prevents dynamic versions from silently upgrading.

A **Gradle Kotlin DSL snippet used when a project enables locking**:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

To generate/update lock state, run tasks that actually resolve the target configurations with `--write-locks`:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --write-locks \
  --console=plain
~~~

To lock test runtime as well, resolve `testRuntimeClasspath` too. **Do not** assume resolving only `runtimeClasspath` locks test, compile, `annotationProcessor`, or plugin classpaths. Commit lockfiles to source control after reviewing diffs.

### 7.1. Caution with Changing/`SNAPSHOT` Modules

A lockfile pins version coordinates but does not freeze the bytes of a re-published `SNAPSHOT`. Gradle docs discourage relying on locking for changing modules. Releases require immutable artifact repositories, checksums/signatures, or verification metadata.

### 7.2. Dependency Verification

`gradle/verification-metadata.xml` uses SHA-256/signatures to verify downloaded modules, metadata, and plugins. During migration, when dependency versions or repository origins shift, verification catches differing binaries. Never work around it by setting verification mode to `off` or copying an unverified checksum.

When intentionally adding artifacts, Gradle offers:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

**Use only as a reviewed bootstrap/update step.** Never blindly commit generated hashes without cross-checking trusted sources. Dependencies resolved only during specialized task execution may also be absent from an initial bootstrap.

### 7.3. Version Catalogs Are Not Lockfiles

`libs.versions.toml` centralizes declared coordinates and version aliases; it does **not** guarantee immutable transitive resolution. When migrating build scripts to catalogs, keep verifying `dependencyInsight` and locking/verification per policy.

## 8. Test Parity: Tests Must Actually Run

A dangerous migration failure mode: a green build that **loses part of its test coverage** because the Gradle `Test` task runs zero tests.

Inspect:

1. Discovered test class and method names/lists.
2. Test engine: JUnit Platform / JUnit Jupiter, JUnit 4 / Vintage, TestNG, Spock.
3. Gradle `Test` task `classpath` / `testClassesDirs` / source sets.
4. Include/exclude filters, tags, suites, categories, and test selection.
5. Passed/failed/skipped test counts—not just `BUILD SUCCESSFUL`.
6. JVM toolchain, `systemProperty`, `jvmArgs`, environment, and locale/timezone.
7. Forking, parallel execution, `maxParallelForks`/`forkEvery`, and ordering dependencies.
8. Test resources/fixtures and working directory.
9. Test task dependencies: unit, integration, contract, smoke.
10. XML/HTML reports, coverage thresholds, and CI publication.

### 8.1. JUnit Platform and Engines

For standard JUnit Jupiter:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is a Gradle Kotlin DSL fragment for a project with the Java plugin and repository, not a complete build file. **`useJUnitPlatform()` selects the test runner** without automatically adding JUnit libraries. For legacy JUnit 4 tests running on JUnit Platform, you may need the Vintage engine or assertion migration; never silently drop old tests.

### 8.2. Gradle 9: Notable Changes to `Test` Tasks

Per the Gradle 8-to-9 upgrade guide:

- **Custom `Test` tasks** that previously relied on default conventions from the `test` source set may **no longer automatically receive `testClassesDirs` and `classpath`**; custom tasks might execute zero tests without immediately failing.
- For the standard `test` task when test sources exist, Gradle 9 enforces stricter checks when **no tests are found** without filters, helping catch misconfigured engines.
- Default framework versions in the JVM Test Suite plugin can also change on upgrades; pin framework versions if parity demands it.

Never look at a task named `integrationTest` and assume it actually discovers tests.

### 8.3. Fixing a Custom `Test` Task Missing Classes/Classpath

**Broken/incomplete example:**

~~~kotlin
tasks.register<Test>("integrationTest") {
    useJUnitPlatform()
}
~~~

This declares a `Test` task **without `testClassesDirs` or runtime `classpath`**. Older builds may have leaned on defaults; in Gradle 9, configure them explicitly or use the JVM Test Suite plugin.

**Illustrative fix for a task intentionally re-running the default test suite:**

~~~kotlin
tasks.register<Test>("verifySameTests") {
    description = "Re-run the test source set with explicit configuration."
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath
    useJUnitPlatform()
}
~~~

This snippet requires the Java plugin and `sourceSets` accessors in an appropriate project script. If the goal is **dedicated integration tests**, do not reuse `sourceSets.test` as above: create a separate `integrationTest` source set / JVM test suite and wire dependencies, fixtures, and outputs properly.

The modern option for suites is the JVM Test Suite plugin (`JvmTestSuite`) with dedicated targets and tasks. Never convert Maven Failsafe into a single Gradle `test` task and drop integration tests.

### 8.4. Do Not Disable the No-Tests Check Just to Make Builds Green

You may see advice to set `failOnNoDiscoveredTests = false`; while valid in specific scenarios like optional test sources, **never use it as a default workaround** during migration. First diagnose why tests weren't discovered or which engine is missing; disabling the check masks regressions.

## 9. Test Parity with Maven Surefire/Failsafe

When moving from Maven to Gradle, map:

| Maven Behavior | Gradle Equivalent to Configure |
| --- | --- |
| Surefire unit tests | `test` / `useJUnitPlatform()` |
| Failsafe integration tests | `integrationTest` suite/source set and `check` wiring |
| JUnit includes/excludes | Gradle `Test` filters/tags |
| Maven `argLine` | Gradle `jvmArgs` and toolchain |
| `systemPropertyVariables` | `systemProperty` |
| Parallel forks/test strategy | `maxParallelForks` / JUnit settings |
| Test XML reports | Gradle `Test` XML/HTML reports |
| JaCoCo coverage | Gradle JaCoCo plugin/report/verification |
| Test fixtures/resources | Gradle test source sets / fixtures dependencies |

If Maven's lifecycle previously ran both Surefire and Failsafe on `verify`, Gradle `./gradlew test` may run only unit tests. For parity, bind integration tests into `check` or an acknowledged CI task graph, and record executed test counts.

### 9.1. Compare Test Reports Semantically

JUnit XML typically contains timestamps, execution durations, hostnames, and runtime paths. Comparing raw XML byte-for-byte is too strict. Parse `tests`, `failures`, `errors`, `skipped`, test case names, and CI-tracked coverage. Some Gradle/framework versions tweak XML formatting; normalizing is valid as long as missing tests are never masked.

### 9.2. `UP-TO-DATE`/`FROM-CACHE` Does Not Prove Tests Re-Ran

~~~bash
./gradlew :app:test --rerun-tasks --console=plain
~~~

`--rerun-tasks` forces task execution instead of up-to-date/build-cache skipping for that run; use it once during regression testing to verify tests actually run. Still, it cannot create tests if discovery or classpath configuration is wrong. `--dry-run` prints only the task graph without executing test actions.

## 10. Packaging Parity: Inventory Before Hashing

A release may consist of:

- Java Library JAR: classes + resources + `META-INF/MANIFEST.MF`.
- Application distribution: app JAR + dependency JARs + Unix/Windows launch scripts in `bin/`.
- Executable/fat JAR (via dedicated plugin): shaded/bundled dependencies or Spring Boot layout.
- WAR/EAR: web content, `WEB-INF`, app libraries/metadata.
- ZIP/TAR: config files, docs, executable permissions.
- Published module: POM, Gradle Module Metadata, source/javadoc JARs, signatures/checksums.

**Do not assume the `application` plugin produces a fat JAR.** Gradle's Application plugin builds launch scripts and a distribution containing the app JAR **plus runtime dependencies**. The standalone app JAR lacks external dependencies on its classpath; `java -jar app.jar` will fail even if `Main-Class` is declared.

### 10.1. Details to Compare

| Detail | Why It Matters |
| --- | --- |
| Artifact filename/version/classifier | Scripts and consumers may depend on exact names |
| Manifest: `Main-Class`/`Implementation-Version`/etc. | Launching, diagnostics, scanners |
| Class/resource list | Missing files cause runtime failures |
| Duplicates/exclusions | `META-INF/services`, licensing, loader behavior |
| File order/timestamps/permissions | Reproducibility, executable scripts |
| Dependency JARs in dist `lib/` | Runtime `ClassNotFoundException` if missing |
| Start scripts `bin/` | OS compatibility, `JAVA_OPTS`, main class |
| Resource filtering/env config | No leaked secrets, accurate defaults |
| Compression/ZIP64/TAR handling | Consumer/extractor compatibility |
| Signing/SBOM/provenance | Release trust and reproducibility |
| POM scopes/Gradle metadata | Downstream dependency resolution |

### 10.2. Byte-Level Drift vs Semantic Drift

Different Gradle versions can produce different JAR bytes for identical entry trees due to archive defaults, timestamps, or manifests. Gradle 9.0+ sets **reproducible file order = true** and **preserveFileTimestamps = false** by default for archives. Migrating from older Gradle can alter outputs: document this as a **known default change** and decide whether you need byte-for-byte parity or semantic parity.

To express intent explicitly across Gradle versions, configure:

~~~kotlin
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

This fragment requires importing `AbstractArchiveTask` in Kotlin DSL. **It does not alone guarantee identical artifact SHAs** if compiler/JDK/plugin/script templates/build-info/signing differ. Control all sources of nondeterminism.

## 11. Runnable Lab: Java 17 `api` + `app` with Tests and Distribution

Project layout:

~~~text
migration-parity-lab/
├── settings.gradle.kts
├── api/
│   ├── build.gradle.kts
│   └── src/main/java/demo/api/Greeter.java
├── app/
│   ├── build.gradle.kts
│   ├── src/main/java/demo/app/Main.java
│   └── src/test/java/demo/app/GreetingTest.java
├── tools/
│   └── MigrationAudit.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Prerequisites: **JDK 17**, a Gradle Wrapper generated from a trusted installation, and Maven Central or an approved mirror to download JUnit. With Gradle 9.x, the Gradle Daemon must also run on JVM 17+; on older Gradle versions, check that version's compatibility matrix.

### 11.1. `settings.gradle.kts`

~~~kotlin
rootProject.name = "migration-parity-lab"

include(":api", ":app")
~~~

No root `build.gradle.kts` is needed for the lab. The two subprojects declare their own plugins, toolchains, and versions.

### 11.2. `api/build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    `java-library`
}

group = "demo.migration"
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

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

`java-library` provides `api` and `implementation`, producing `api-1.0.0.jar` in `api/build/libs/`.

### 11.3. `app/build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.bundling.Jar
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    application
}

group = "demo.migration"
version = "1.0.0"

repositories {
    mavenCentral()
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

dependencies {
    implementation(project(":api"))

    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("demo.app.Main")
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

tasks.named<Jar>("jar") {
    manifest {
        attributes(
            mapOf(
                "Implementation-Title" to "migration-app",
                "Implementation-Version" to project.version.toString()
            )
        )
    }
}
~~~

This is the complete build script for the lab. The Java plugin is applied automatically by `application`. `distZip`/`distTar`/`installDist` are created by the Application/Distribution plugins. JAR manifest attributes `Implementation-Title` and `Implementation-Version` provide a concrete **packaging contract** verifiable via the JDK.

**Note:** Only `Implementation-Title` and `Implementation-Version` are set—not a runnable fat JAR or `Main-Class`. To run the application with its `:api` dependency, use Gradle `:app:run` or the distribution launch scripts.

### 11.4. `api/src/main/java/demo/api/Greeter.java`

~~~java
package demo.api;

public final class Greeter {
    private Greeter() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên trống");
        }
        return "Xin chào, " + name.trim() + "!";
    }
}
~~~

Public method `message` is an API contract. After migration, its output for `Gradle` and exception on blank input must match the baseline.

### 11.5. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.api.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.message("Gradle"));
    }
}
~~~

### 11.6. `app/src/test/java/demo/app/GreetingTest.java`

~~~java
package demo.app;

import demo.api.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {

    @Test
    void validName() {
        assertEquals(
            "Xin chào, Gradle!",
            Greeter.message("Gradle")
        );
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Greeter.message("   ")
        );
    }
}
~~~

There are **two JUnit Jupiter tests**. When passing, the Gradle XML report for this test class normally resides at `app/build/test-results/test/TEST-demo.app.GreetingTest.xml`. These tests belong to `app`, not `api`.

### 11.7. Running the CLI

Linux/macOS:

~~~bash
./gradlew --version
./gradlew projects --console=plain
./gradlew :api:build :app:test :app:jar :app:distZip :app:installDist --console=plain
./gradlew :app:run --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects --console=plain
.\gradlew.bat :api:build :app:test :app:jar :app:distZip :app:installDist --console=plain
.\gradlew.bat :app:run --console=plain
~~~

**Exact stdout printed by Java Main:**

~~~text
Xin chào, Gradle!
~~~

Gradle console also prints task headers and build status; do not treat that line as the full transcript.

Expected packaging outputs of the lab project:

~~~text
api/build/libs/api-1.0.0.jar
app/build/libs/app-1.0.0.jar
app/build/distributions/app-1.0.0.zip
app/build/install/app/bin/app
app/build/install/app/bin/app.bat
app/build/install/app/lib/app-1.0.0.jar
app/build/install/app/lib/api-1.0.0.jar
~~~

On Windows use batch launcher `app.bat`; on Linux/macOS use shell launcher `app`. Distribution paths and root archive naming follow Application plugin conventions for project `app` version `1.0.0`.

### 11.8. Running the Distribution Instead of a Standalone JAR

Linux/macOS:

~~~bash
./app/build/install/app/bin/app
~~~

PowerShell:

~~~powershell
.\app\build\install\app\bin\app.bat
~~~

Expected application stdout remains:

~~~text
Xin chào, Gradle!
~~~

**Do not run** `java -jar app/build/libs/app-1.0.0.jar` in this lab, because that JAR is not an executable/fat JAR containing its dependency classpath. If migrating from Maven Shade or Spring Boot executable JARs where `java -jar` is required, apply the right packaging plugin/strategy rather than expecting the Application plugin to do it automatically.

## 12. Java 17 Tool: Semantically Checking JAR, Tests, and ZIP

To turn verification into a standalone runnable contract, create `tools/MigrationAudit.java` under the project root.

~~~java
import java.nio.file.Path;
import java.util.jar.JarFile;
import java.util.zip.ZipFile;
import java.util.jar.Manifest;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.XMLConstants;
import org.w3c.dom.Element;

public final class MigrationAudit {
    private MigrationAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: MigrationAudit app.jar TEST-report.xml dist.zip"
            );
        }

        Path jarPath = Path.of(args[0]);
        Path xmlPath = Path.of(args[1]);
        Path zipPath = Path.of(args[2]);

        try (JarFile jar = new JarFile(jarPath.toFile())) {
            Manifest manifest = jar.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("Missing manifest");
            }

            String title = manifest.getMainAttributes()
                    .getValue("Implementation-Title");
            String version = manifest.getMainAttributes()
                    .getValue("Implementation-Version");

            require("migration-app".equals(title), "Wrong title");
            require("1.0.0".equals(version), "Wrong version");
            require(jar.getJarEntry("demo/app/Main.class") != null,
                    "Missing Main.class");
        }
        System.out.println("JAR_OK");

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
        );
        factory.setExpandEntityReferences(false);
        factory.setXIncludeAware(false);

        Element suite = factory.newDocumentBuilder()
                .parse(xmlPath.toFile()).getDocumentElement();

        require("testsuite".equals(suite.getTagName()),
                "Wrong report root");
        require("2".equals(suite.getAttribute("tests")),
                "Expected two tests");
        require("0".equals(suite.getAttribute("failures")),
                "Test failures detected");
        require("0".equals(suite.getAttribute("errors")),
                "Test errors detected");
        require("0".equals(suite.getAttribute("skipped")),
                "Skipped tests detected");
        System.out.println("TESTS_OK");

        try (ZipFile zip = new ZipFile(zipPath.toFile())) {
            require(zip.getEntry("app-1.0.0/bin/app") != null,
                    "Missing Unix launcher");
            require(zip.getEntry("app-1.0.0/bin/app.bat") != null,
                    "Missing Windows launcher");
            require(zip.getEntry("app-1.0.0/lib/app-1.0.0.jar") != null,
                    "Missing application JAR");
            require(zip.getEntry("app-1.0.0/lib/api-1.0.0.jar") != null,
                    "Missing API dependency JAR");
        }
        System.out.println("DIST_OK");
    }

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new IllegalStateException(message);
        }
    }
}
~~~

This code uses only **standard JDK 17 APIs**: `JarFile`, `ZipFile`, and the XML parser. Parser configuration disables `DOCTYPE` to prevent external entity loading if untrusted data replaces the report. If any artifact or report violates the contract, the program throws an exception and exits nonzero.

### 12.1. Running the Audit Tool

Linux/macOS:

~~~bash
mkdir -p audit-out
javac -encoding UTF-8 --release 17 \
  -d audit-out tools/MigrationAudit.java

java -cp audit-out MigrationAudit \
  app/build/libs/app-1.0.0.jar \
  app/build/test-results/test/TEST-demo.app.GreetingTest.xml \
  app/build/distributions/app-1.0.0.zip
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force audit-out | Out-Null
javac -encoding UTF-8 --release 17 -d audit-out tools\MigrationAudit.java

java -cp audit-out MigrationAudit app\build\libs\app-1.0.0.jar app\build\test-results\test\TEST-demo.app.GreetingTest.xml app\build\distributions\app-1.0.0.zip
~~~

**Exact stdout when all three contracts pass:**

~~~text
JAR_OK
TESTS_OK
DIST_OK
~~~

This is `MigrationAudit` output, not full Gradle output. Prerequisite before running: `:app:test`, `:app:jar`, and `:app:distZip` completed successfully; ZIP entry names match Application plugin defaults and version `1.0.0` in the lab.

### 12.2. Limitations of This Audit

The audit verifies:
- The JAR contains expected manifest attributes plus `Main.class`.
- The XML report records two test cases with zero failures/errors/skips.
- The ZIP contains both launcher scripts and both required runtime JARs.

It is **not enough** for production: it does not inspect all bytecode public APIs, execute launchers, compare all transitive dependencies, check CVEs/signatures/permissions, or guarantee reproducibility. It is a **sample contract test**, not a full CI replacement. For real migrations, expand rules into manifest/inventory/ABI/API tests tailored to your organization's artifacts.

## 13. Collecting Before-and-After Migration Evidence

Run the **same command set** on each revision/branch, saving outputs outside the project. Linux/macOS example:

~~~bash
mkdir -p ../migration-evidence/before

./gradlew --version \
  > ../migration-evidence/before/versions.txt

./gradlew projects --console=plain \
  > ../migration-evidence/before/projects.txt

./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --console=plain \
  > ../migration-evidence/before/runtime-deps.txt

./gradlew :app:dependencies \
  --configuration testRuntimeClasspath \
  --console=plain \
  > ../migration-evidence/before/test-runtime-deps.txt

./gradlew :app:test :app:distZip --rerun-tasks --console=plain

jar tf app/build/libs/app-1.0.0.jar \
  > ../migration-evidence/before/jar-entries.txt

cp app/build/test-results/test/TEST-demo.app.GreetingTest.xml \
  ../migration-evidence/before/

sha256sum app/build/libs/app-1.0.0.jar \
  > ../migration-evidence/before/sha256.txt
~~~

**This example workflow targets Linux/macOS with `sha256sum` and `cp`.** On macOS use `shasum -a 256` instead of `sha256sum`; in PowerShell use `Get-FileHash -Algorithm SHA256`, `Copy-Item`, and appropriate redirection. `jar tf` is a JDK CLI needing no unzip. To save the real manifest, extract via JDK `jar xf` into a temporary directory or read via Java `JarFile`—avoid extracting into the project root.

After changing build tool, Wrapper, or DSL, re-run and write to `../migration-evidence/after`. Never store both before and after inside `build/` where `clean` destroys the baseline.

### 13.1. Comparison Order

1. Gradle compatibility / JDK / toolchains.
2. `projects` module graph (do not diff task status logs).
3. Resolved dependencies for **compile/runtime/test** and plugin classpaths.
4. JUnit XML `tests/failures/errors/skipped`, test names, and coverage.
5. `jar tf` entry inventory, JAR manifest, ZIP distribution entries.
6. Launcher execution, stdout/exit code/working directory/environment.
7. ABI/API compatibility or consumer integration tests.
8. SHA-256 only when byte reproducibility is part of the contract.
9. Publishing metadata, release artifact names, and signatures.

### 13.2. Differing Hashes Do Not Mean “Ignore”

When JAR hashes differ:
- Compare archive entries, ordering, timestamps, and compression.
- Compare `MANIFEST.MF`.
- Compare class bytecode, target Java version, and API signatures.
- Check for injected build timestamps, Git SHAs, annotation processors, or codegen.
- Compare `Implementation-Version`, dependency versions, and services/resources.
- If bit-for-bit identity is required, investigate compiler patches, OS, and Gradle archive defaults.

Never update expected hashes “to turn CI green” before explaining why the bytes changed.

## 14. Preserving Source/Test Resource Behavior

Default directories:

~~~text
src/main/java
src/main/resources
src/test/java
src/test/resources
~~~

If a Maven baseline relies on custom test resources, filtering, or generated sources outside defaults, Gradle migration must model them explicitly.

Risks:

- `src/main/resources/config.yml` omitted from the JAR.
- Resource filtering alters tokens, line endings, encodings, or leaks secrets.
- Generated sources lack a producer task dependency, failing on clean builds.
- JUnit fixture file paths depend on Maven's working directory.
- Unicode filenames / UTF-8 inside archives differ due to platform defaults.
- `META-INF/services` lost or duplicated when assembling a fat JAR.
- Licenses/`NOTICE`/third-party attributions dropped from distributions.
- Different classifiers, output directories, or custom source sets.

Gradle's Java plugin detects `main`/`test` automatically. For non-standard layouts, configure `sourceSets` and inspect JAR contents rather than creating IDE-only source folders and expecting Gradle CI to know about them.

## 15. Packaging: JAR, Application Distribution, and Fat JAR Are Different

| Need | Gradle Plugin/Task | Expectation |
| --- | --- | --- |
| Java library | `java-library`, `jar` | JAR with classes/resources; dependencies declared in metadata |
| CLI application | `application`, `run`/`installDist`/`distZip` | JAR + runtime libs + launch scripts |
| Fat/uber JAR | Shadow plugin or framework packaging plugin | Dependencies merged per strategy |
| Spring Boot executable JAR | Spring Boot plugin `bootJar` | Spring Boot launcher/layout |
| Web application WAR | `war` | `WEB-INF`/classes/libs, web resources |
| Maven publication | `maven-publish` | POM + artifacts, Gradle Module Metadata |
| Custom distribution | `distribution`/`distributions` | ZIP/TAR or installed image |

**Never swap these interchangeably** just because outputs share `.jar`/`.zip` extensions. Maven Shade includes resource transformers, relocation, and service-file merging; Gradle `application` builds a classpath-based distribution. Migration needs explicit contracts for main class, relocation, service files, and duplicate conflict handling.

### 15.1. Manifest Contract

Manifests commonly carry:
- `Main-Class` (if the JAR is launched directly by Java).
- `Implementation-Title` / `Implementation-Version`.
- `Class-Path` (if a JAR launcher relies on external libs).
- `Multi-Release` for multi-release JARs.
- Custom OSGi/JPMS/framework attributes per plugin.

Ensure parity on attributes consumed by downstream tools or scripts. Never add `Main-Class` to a sample app JAR and claim `java -jar` will run while its `api` runtime dependency sits outside the JAR.

### 15.2. Application Plugin Distribution Contract

For the lab:

~~~text
app-1.0.0/
├── bin/
│   ├── app
│   └── app.bat
└── lib/
    ├── app-1.0.0.jar
    └── api-1.0.0.jar
~~~

This is the **minimum expected layout**. If the application uses external runtime libraries, `lib` contains additional JARs. If CI/CD uploads only `app-1.0.0.jar` whereas previous releases shipped the distribution ZIP, deployment will fail missing `api`.

### 15.3. File Permissions and Line Endings

Unix launch scripts in distributions require executable permissions when extracted on target hosts. Windows scripts have CRLF/encoding semantics. When comparing ZIP/TAR across OS and Gradle versions, verify:
- Script executable bits/permissions.
- Newlines/charset, shebang, executable paths.
- Runtime libs and relative classpath.
- Shipped license files.
- SHA hashes if mandated—though prefer actually testing the launcher on the target environment.

## 16. Publishing Parity and Downstream Consumers

If the old build published Maven artifacts, migration must ensure:

- Accurate `groupId`, `artifactId`, `version`, and classifiers.
- No drift in POM dependencies, scopes, optional flags, or exclusions.
- Gradle Module Metadata describes accurate variants and capabilities.
- Sources/Javadoc artifacts are published if consumers expect them.
- Signing/checksums/metadata follow trusted policies.
- Equivalent release repository URLs and permissions.
- Never test-publish to a production repository while checking parity.

### 16.1. Java Library `maven-publish` Example

**Separate `build.gradle.kts` fragment for a library with `java-library` and `maven-publish` plugins:**

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = "demo.migration"
            artifactId = "api"
            version = "1.0.0"
        }
    }
}
~~~

Requires the `maven-publish` plugin and appropriate Kotlin DSL imports/accessors. This is an explanatory fragment, **not part of the two lab build scripts** in Section 11 unless you apply the plugin. `from(components["java"])` publishes the Java software component including variant and dependency metadata; never publish just `artifact(tasks.jar)` and lose dependency mappings.

### 16.2. Maven POM and Gradle Metadata Differ

Gradle Module Metadata captures richer variants, capabilities, and constraints; Maven POM represents only a subset of those semantics. When migrating publishing from Maven to Gradle, test **both Gradle and Maven consumers** if your organization uses both. A Maven consumer will not interpret Gradle-only constraints or variants the way a Gradle consumer does.

When dynamic versions or lockfiles require publishing resolved dependency versions, configure `versionMapping` per documentation rather than assuming the POM automatically reflects conflict resolution decisions.

### 16.3. Consumer Smoke Test

Create an independent consumer project in Maven or Gradle, resolve the artifact from a **staging/local test repository**, and run a Java compilation and integration test. This catches libraries that compile themselves yet publish missing transitive API dependencies.

## 17. Migrating from Groovy DSL to Kotlin DSL

Converting `build.gradle` to `build.gradle.kts` can alter:
- Evaluation timing and type-safe accessors.
- Lazy vs eager configuration APIs.
- String interpolation, assignment, and provider syntax.
- Plugin application ordering and extension names.
- Dependency declarations, configurations, and task types.
- Custom task closures and inputs/outputs.
- Task realization and implicit dependencies.

Example:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:public-api:1.2'
    implementation 'org.example:internal:3.4'
}
~~~

and Kotlin DSL:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    api("org.example:public-api:1.2")
    implementation("org.example:internal:3.4")
}
~~~

This **illustrative snippet uses fictional artifacts**, not a runnable project; what matters is preserving the **same dependency scope**, not matching DSL punctuation. Accidentally turning `api` into `implementation` due to IDE auto-completion during migration alters consumer classpaths.

### 17.1. Verify Semantics Over Syntax

Do not stop once Gradle scripts parse without errors. Compare `dependencies`/`dependencyInsight`, tests, and packaging gates before and after. If legacy logic relied on `afterEvaluate`/`allprojects`/`project.afterEvaluate`, refactoring to lazy providers is cleaner, yet you must prove task outputs and variants did not change.

## 18. Migrating from Maven to Gradle: Lifecycle Mapping

A Maven pipeline might run:

~~~bash
mvn -B clean verify
mvn -B dependency:tree
mvn -B package
~~~

Closest **rough equivalents** in Gradle:

~~~bash
./gradlew clean check assemble
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:distZip
~~~

**Not a strict 1:1 mapping:** Maven `verify` can execute Surefire, Failsafe, plugin reports, shading, and custom executions; Gradle `check assemble` executes only tasks wired into the graph. Preserving behavior means **listing every Maven plugin execution** and replacing each with equivalent Gradle tasks/plugins.

### 18.1. Maven BOMs, Profiles, and Property Filtering

- Map Maven BOM imports to Gradle `platform`/constraints with verification.
- Analyze Maven profiles keyed on JDK/OS/properties; Gradle supports property-based configuration, not automatic Maven profile activation.
- Maven resource filtering token syntax/encodings differ from Gradle `processResources`; assert output file contents, not mere existence.
- Maven `maven-surefire-plugin` includes/excludes/forking differ from Gradle `Test` defaults.
- Maven Shade relocation/service transformers differ from Gradle Application distributions.

Never delete `pom.xml` immediately if downstream consumers or tools still read it; define migration scope and retirement timelines explicitly.

## 19. Upgrading Gradle 8.x to 9.x: Three Regression Hotspots

**(A) Runtime/JDK and plugin compatibility.**

Gradle 9 requires Gradle Daemon JVM 17+, though Java toolchains still allow targeting other Java versions. Plugins calling Gradle internal APIs or removed APIs may fail. Read the upgrade guide and pin compatible plugin versions before updating the Wrapper.

**(B) Test discovery and conventions.**

As noted in Section 8, custom `Test` tasks missing explicit classpath/`testClassesDirs` may silently execute zero tests. Built-in `test` checks more strictly when no tests are discovered. **That is why you must compare test counts**, not just exit codes.

**(C) Archive and publishing defaults.**

Gradle 9 sets reproducible archive defaults and adjusts some task/artifact wiring. Legacy `assemble`/`archives` conventions from older plugins may behave differently; audit JAR/WAR/EAR and signing metadata. Compare task graphs, archive entries, published artifacts, and consumer tests.

### 19.1. Wrapper Upgrade Steps

Per docs, inspect deprecation warnings first:

~~~bash
./gradlew help --warning-mode=all --console=plain
~~~

Then read release/upgrade notes across every major hop. For a **team-approved target version**, run:

~~~bash
./gradlew wrapper --gradle-version 9.9.0
./gradlew wrapper --gradle-version 9.9.0
./gradlew --version
~~~

`9.9.0` here is a **concrete example version from current docs**, not an automatic directive to upgrade every repo to that release. The Wrapper version must be compatible with project plugins, JDKs, and tooling. Per docs, running the `wrapper` task **twice** can be necessary to update both properties and Wrapper JAR/scripts; review and commit changes. Never point `distributionUrl` at unvetted servers or drop `distributionSha256Sum` checks.

### 19.2. Upgrading Gradle Does Not Mean Changing the Java Target at the Same Time

When upgrading the Gradle Daemon from JDK 11 to JDK 17 for Gradle 9, keep the agreed source/test Java toolchain target unchanged. If still targeting Java 11, you can compile with a Java 11 toolchain in supported setups while Gradle's runtime uses 17; never let `sourceCompatibility` drift accidentally to the new Daemon JVM.

## 20. Test/Report Contract: CI Failures `BUILD SUCCESSFUL` Misses

Changes can silently cause:
- Integration tests no longer wired into `check`.
- JUnit 4 tests dropped after moving to JUnit Platform without Vintage.
- TestNG / JUnit Jupiter versions shifting via unpinned JVM Test Suite defaults.
- Custom Gradle `Test` tasks reporting `NO-SOURCE` or zero tests.
- Skipped tests jumping from 0 to 40 while the pipeline stays green.
- Coverage gates disabled or XML reports moving paths.
- Test re-runs hitting stale caches instead of executing actions during the migration check.
- Tests passing on one JVM while failing on CI's Java toolchain.

**Sample gate:** Reject any migration PR whose test count is lower than baseline without detailed approval; do not rely solely on counts—compare test case names, skip reasons, and coverage metrics.

### 20.1. Gradle XML Report

With the Java plugin and `test` task:

~~~text
app/build/test-results/test/TEST-demo.app.GreetingTest.xml
app/build/reports/tests/test/index.html
~~~

are used for inspection. In the lab, `MigrationAudit` requires exactly 2 tests and 0 failures/errors/skips. Real projects with thousands of cases need CI tooling normalizing XML; never hard-code `2` for every project.

### 20.2. `--continue` and Aggregating Failures

`--continue` tells Gradle to run tasks independent of failed ones; it does not turn failures into passes. During migration, it helps gather multiple failures in one run, yet the final quality gate must still require all necessary tasks to PASS.

## 21. Java Library ABI/API Compatibility

When an `api` module exports public types/methods, runtime output tests alone do not catch all breaking API changes. Audit:

- Class/package/module names.
- Public/protected methods, parameter/return types, checked exceptions.
- Binary-incompatible signature changes.
- Java bytecode target/release and JPMS `module-info`.
- Dependencies exposed in public APIs.
- Reflection, annotations, `ServiceLoader` providers.
- Serialization formats or network contracts consumers depend on.

`javap -public` helps inspect public APIs:

~~~bash
javap -classpath api/build/libs/api-1.0.0.jar \
  -public demo.api.Greeter
~~~

Output formatting can vary by JDK; compare semantics, not raw text bytes. Where strict binary compatibility matters, consider `japicmp`/`Revapi` or an API baseline plugin with pinned versions and policy; do not assume Gradle provides built-in ABI gates for every library.

### 21.1. Consumer Smoke Test

A standalone Java 17 consumer compiles:

~~~java
import demo.api.Greeter;

public final class Consumer {
    public static void main(String[] args) {
        System.out.println(Greeter.message("Consumer"));
    }
}
~~~

If `Consumer.java` sits in a separate test directory, compile:

~~~bash
javac --release 17 -cp api/build/libs/api-1.0.0.jar Consumer.java
java -cp ".:api/build/libs/api-1.0.0.jar" Consumer
~~~

Linux/macOS output:

~~~text
Xin chào, Consumer!
~~~

On Windows the classpath separator is a semicolon `;` instead of a colon `:`:

~~~powershell
javac --release 17 -cp api\build\libs\api-1.0.0.jar Consumer.java
java -cp ".;api\build\libs\api-1.0.0.jar" Consumer
~~~

**This is an optional runnable consumer smoke test** once `Consumer.java` is created and the `api` JAR is built; it does not replace binary ABI analysis across the entire public API.

## 22. Classpath Ordering, Resources, and Duplicate Classes

Maven, Gradle, and IDE classpaths can order modules/JARs differently. Most apps should not depend on ordering, yet real builds can expose:
- Duplicate `META-INF/services` files.
- Two JARs containing the same class name.
- Competing logging implementations.
- XML parsers / service providers.
- Config resources sharing identical names across JARs.
- Signed JARs that cannot be casually unpacked and re-signed.

When migrating from Maven Shade to Gradle Shadow or an Application distribution, audit `ServiceLoader` plugins, logging bindings, and resource transformers. Never check only JAR filenames while ignoring `META-INF/services` contents.

### 22.1. Dependency Exclusion

Example fragment:

~~~kotlin
implementation("org.example:lib:1.0") {
    exclude(group = "org.example", module = "legacy-logger")
}
~~~

Fictional artifact coordinates illustrating exclusions. Removing a module may need to happen on the exact dependency edge; excluding on one edge does not stop another dependency path from pulling it in. Verify the real `runtimeClasspath` after migration.

## 23. Enabling Parallelism/Caching After Parity Stabilizes

`--parallel`, Build Cache, and Configuration Cache are valuable, yet during migration avoid confusing build engine/cache variability with dependency or packaging bugs.

Sequence:

1. Verify parity on a reliable baseline invocation.
2. Enable Gradle Build Cache / Configuration Cache once build logic is compatible.
3. Run regression tests in a CI-like environment.
4. Observe `UP-TO-DATE`, `FROM-CACHE`, and Configuration Cache reuse **independently**.
5. If suspecting stale artifacts, run `--rerun-tasks` for a controlled QA pass.
6. Avoid wiping caches or adding unconditional `clean` that hides performance comparisons.

A task marked `UP-TO-DATE` **does not prove** JVM/plugin changes were tested by that task action in that invocation; run a genuine execution pass for regression verification when needed.

## 24. CI Matrix for Migration

A CI gate should cover a matrix matching project scope:

| Check Group | Environment | Gate |
| --- | --- | --- |
| Dependency graph | Linux JDK 17, pinned Wrapper | Lockfiles/selected variants match |
| Unit tests | Linux JDK 17 | Test cases/counts/results/coverage match |
| Integration tests | Service deps/staging fixtures | External contracts still pass |
| Package JAR/ZIP | Linux JDK 17 | Audit JAR/manifest/distribution |
| Windows launcher | Windows JDK 17 | Batch script executes properly |
| Other supported JDK | Java 21 Daemon + Java 17 toolchain if supported | No bytecode target drift |
| Consumer Maven/Gradle | Clean resolver/staging publication | API/artifact metadata valid |
| Reproducibility | Two clean controlled builds | SHAs match if policy requires |
| Supply chain | Verified dependencies/Wrapper | Verification never disabled |
| Release smoke | Non-production environment | Package boots and passes health checks |

**You do not need every matrix cell for a small lab**, yet production migrations should cover representative supported platforms and deployment contracts.

### 24.1. Protecting Metadata and Secrets

- Never cache an entire `~/.gradle` containing credentials as a public artifact.
- Never grant privileged publishing tokens to fork PRs.
- Never overwrite immutable release versions with candidate artifacts.
- Never auto-accept verification SHA changes.
- Sign artifacts per policy and verify key/algorithm in release outputs.
- Preserve provenance for both baseline and candidate artifacts.
- Retain only necessary logs, redacting private tokens.

## 25. Rollback and Phased Adoption

Safe monorepo migration process:

1. **Freeze baseline:** preserve dependency locks/verification, test reports, and packages.
2. **Create migration branch:** edit build files without unrelated business-logic changes.
3. **Pick one module group:** Java libraries first, applications/distributions after.
4. **Enable parity gates:** dependencies, tests, packaging.
5. **Account for every diff:** approved drift vs regression.
6. **Align CI/IDE:** update Wrapper/plugins/JDK for dev runners.
7. **Staging publish:** run consumer smoke tests.
8. **Canary release:** run the candidate artifact in nonprod.
9. **Promote or roll back:** keep release coordinates/versions immutable; roll back via approved artifact/commit.
10. **Post-migration:** track deprecation cleanup and performance tuning as separate work.

If the dependency graph drifts, **stop at the dependency gate** instead of slapping on forced exclusions; if tests are missing, restore test discovery/suite wiring before tweaking packaging.

## 26. Troubleshooting Table

| Symptom | Possible Cause | Investigate/Fix |
| --- | --- | --- |
| Build passes with fewer tests | Custom `Test` task lacks classpath, excludes, or engine | Count XML testcases; set `classpath`/`testClassesDirs` |
| Unexpected `test NO-SOURCE` | Wrong source sets/paths or no tests present | Check test sources, `sourceSets`, `useJUnitPlatform` |
| JUnit 4 tests lost after upgrade | Missing Vintage engine or test mapping | Select compatible engine/runner or migrate tests |
| Maven `verify` ran integration tests, Gradle `check` didn't | `integrationTest` suite not wired to `check` | Create suite/task and wire task dependencies |
| Identical declared deps, different runtime JARs | BOM/constraint/conflict/variant differences | `dependencies`, `dependencyInsight`, locks |
| Runtime `NoClassDefFoundError` | Distribution missing runtime library | Inspect `runtimeClasspath` and `distZip` `lib/` |
| Consumer compile fails | `api` changed to `implementation` | Check Java Library API variant / POM |
| JAR filename differs from baseline | Project name/version/`archiveBaseName` | Match artifact filename contract |
| `java -jar` fails | App JAR is not a fat/executable JAR | Use Distribution launcher or right plugin |
| Manifest missing `Main-Class`/`Implementation-Version` | Packaging config changed | Inspect `MANIFEST.MF` |
| JAR hash differs, runtime identical | Timestamps/order/toolchain/compiler/manifest | Archive metadata + content diff |
| ZIP lacks Unix executable bit | Packaging permissions/tool/version | Test extraction on Linux |
| Maven consumer gets wrong scope | POM mapping differs from Gradle variants | `maven-publish` components/`versionMapping` |
| Gradle 9 daemon fails | JDK below 17 | Use a compatible Gradle JVM |
| Plugin apply fails | Plugin version uses removed API | Upgrade plugin / read release notes |
| Locked version conflict | Declared requirement changed, lock is stale | Review lock update; do not disable locking |
| Verification mismatch | Binary/hash changed | Check provenance; never auto-approve |
| Build Cache hits, migration tests didn't run | `UP-TO-DATE`/`FROM-CACHE` | Use `--rerun-tasks` and inspect reports |
| Staging package works, prod fails | Env/config/permissions/launcher differs | Run deployment smoke test on target platform |
| DSL conversion passes, task missing | Task registration/wiring altered | `tasks --all`, `--dry-run` + real execution |
| New distribution adds extra license/config | Intentional artifact change | Approval & consumer impact assessment |

## 27. Hands-On Practice Exercises

**Exercise 1 — Snapshot dependency graph:** Run `:app:dependencies` for compile/runtime/`testRuntime`. Confirm `:api` appears at runtime and JUnit appears only in test configurations. Explain why inspecting `implementation(...)` text alone is insufficient.

**Exercise 2 — Verify no tests are dropped:** Run `:app:test --rerun-tasks`, verify two JUnit test cases and 0 failures. Use `MigrationAudit` to validate the XML and catch if someone disables a test.

**Exercise 3 — Verify manifest:** Change `Implementation-Version` in the app build script to `2.0.0` while keeping the audit expecting `1.0.0`. Build the package and run the audit to observe `Wrong version`. This is a **sandbox failure experiment**, never for real releases.

**Exercise 4 — Verify missing runtime lib:** Create a copy of the dist ZIP with `lib/api-1.0.0.jar` removed using an archive tool and run the audit on it. Expect failure with `Missing API dependency JAR`.

**Exercise 5 — Compare CLI vs distribution:** Run `:app:run` and `installDist/bin/app`; both should print `Xin chào, Gradle!`. If they differ, compare JVM args, classpaths, and working directories.

**Exercise 6 — Test a Gradle upgrade:** On a test branch, upgrade the Wrapper where plugin/JDK compatibility permits, run the same baseline suite and audit tool. Compare resolved dependencies, tests, JAR inventories, and distribution entries. Document approved differences.

**Exercise 7 — Maven migration mapping:** Given a hypothetical Maven `pom.xml` with `compile`/`provided`/`runtime`/`test` scopes and Failsafe integration tests, map out the corresponding Gradle configurations and Test suites. Never map Maven `verify` solely to `gradle test` if Failsafe previously ran.

**Exercise 8 — Byte reproducibility:** Build the same commit in two clean environments controlling JDK, locale, Gradle, and inputs, and compare SHAs. If they differ, analyze archive metadata and embedded build-info rather than merely tweaking cache keys.

## 28. Review Questions and Answers

**1.** Does `BUILD SUCCESSFUL` on a migration prove behavior was preserved? — **No.** Inspect dependencies, executed tests, packaging, and runtime.

**2.** Does declared dependency text equal the resolved dependency graph? — No; conflicts, BOMs, constraints, and variants apply.

**3.** Are `api` and `implementation` freely interchangeable? — No; they govern the consumer compile classpath.

**4.** Does a version catalog lock transitive dependency graphs? — No, it mostly stores requested versions/aliases; use locking/verification when needed.

**5.** Does `platform` pull every BOM dependency onto runtime? — No, it supplies constraints to align requested dependencies.

**6.** Why do custom `Test` tasks deserve scrutiny in Gradle 9? — If they relied on default `test` classes/classpath conventions, they may stop running tests.

**7.** Does `useJUnitPlatform()` add engine libraries automatically? — No; declare the required test dependencies.

**8.** Does `--dry-run` execute JUnit tests? — No; it simulates only the task graph.

**9.** Is Maven Failsafe automatically equivalent to Gradle `test`? — No; configure an integration suite and task wiring.

**10.** Should JUnit XML reports be compared as raw bytes? — No; normalize semantic test names, counts, failures, skips, and timing fields.

**11.** Does the Application plugin create a fat JAR by default? — No; it creates an application distribution with launch scripts and runtime libs.

**12.** Does `java -jar app.jar` failing mean `installDist` is broken? — Not necessarily; a plain app JAR omits external dependencies.

**13.** Why must the distribution `lib` contain the `api` JAR? — `Main` depends on `demo.api.Greeter` at runtime.

**14.** What does `MigrationAudit` check in the lab? — Manifest/JAR entry, 2 JUnit tests/0 errors, ZIP launchers, and JARs.

**15.** What are Gradle 9's archive timestamp/order defaults? — Preserve timestamps false, reproducible file order true for archive tasks per docs.

**16.** Is a differing JAR hash always a functional regression? — No, yet investigate the cause; byte parity may be a contractual requirement.

**17.** What does Gradle 9's Daemon JVM require? — JVM 17+.

**18.** Does dependency locking freeze `SNAPSHOT` bytes? — No; locking pins resolved versions, and changing modules remain unsafe.

**19.** Does a POM capture all Gradle Module Metadata capabilities/variants? — No; module metadata carries richer semantics.

**20.** Should you test-publish directly to production coordinates? — No; use a staging/local repository and consumer smoke tests.

**21.** What if binary comparison fails while semantic comparison passes? — Classify accepted vs required differences and inspect compiler/archives/toolchain before approving.

**22.** How do you preserve a Maven multi-module graph? — Configure Gradle Settings `include`s/included builds accurately and verify with `projects`.

**23.** Does converting Groovy to Kotlin DSL guarantee identical semantics? — No; verify providers, task wiring, dependencies, tests, and artifacts.

**24.** Does `test` showing `UP-TO-DATE` prove tests ran during the migration job? — No; the task was skipped. Use a QA run / `--rerun-tasks` to force execution.

**25.** Does a library's own build passing prove consumer compatibility? — No; run ABI/API checks and downstream consumer tests.

## 29. Pre-Merge Migration Quality Checklist

- [ ] Baseline commit, Wrapper, JDK, and plugin versions recorded.
- [ ] Migration scope separated from unrelated business changes.
- [ ] Intended modules, source sets, and task graph preserved.
- [ ] Compile/runtime/test resolved dependency sets and versions reconciled.
- [ ] BOM/platform/constraints/exclusions/variant behaviors verified.
- [ ] Dependency locking and verification metadata preserved or diffs approved.
- [ ] JUnit/TestNG/Spock engines and suite selections accurate.
- [ ] Test case names/counts and failures/skips compared against baseline.
- [ ] Integration/performance/contract tests wired into CI.
- [ ] Custom `Test` tasks declare explicit `testClassesDirs`/`classpath` if needed.
- [ ] Toolchain, JVM args, system properties, resources, and working directory accurate.
- [ ] JAR classes/resources/manifest and bytecode target verified.
- [ ] Application distribution contains runtime libs and launcher scripts.
- [ ] Fat JAR/WAR/EAR/shading contracts checked separately where applicable.
- [ ] Artifact coordinates/version/POM/Gradle metadata and classifiers accurate.
- [ ] Consumer smoke tests from staging publication pass.
- [ ] Archive reproducibility settings, permissions, and timestamps understood.
- [ ] Hash differences explained and approved per policy.
- [ ] Dependency/Wrapper/signing integrity standards maintained.
- [ ] CI passes in a clean environment without relying on developer local caches.
- [ ] Rollback commit/artifact and owner of approved differences documented.
- [ ] Release deploy smoke tests and monitoring planned explicitly.

## 30. Official Documentation

1. Gradle — Upgrading within Gradle 9.x.y: https://docs.gradle.org/current/userguide/upgrading_version_9.html
2. Gradle — Upgrading to Gradle 9.0.0: https://docs.gradle.org/current/userguide/upgrading_major_version_9.html
3. Gradle — Compatibility Matrix: https://docs.gradle.org/current/userguide/compatibility.html
4. Gradle — Gradle Wrapper: https://docs.gradle.org/current/userguide/gradle_wrapper.html
5. Gradle — Dependency Management: https://docs.gradle.org/current/userguide/dependency_management.html
6. Gradle — Declaring Dependencies: https://docs.gradle.org/current/userguide/declaring_dependencies.html
7. Gradle — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
8. Gradle — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
9. Gradle — Dependency Constraints: https://docs.gradle.org/current/userguide/dependency_constraints.html
10. Gradle — Platform/BOMs: https://docs.gradle.org/current/userguide/platforms.html
11. Gradle — JVM Test Suite Plugin: https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html
12. Gradle — Java Testing: https://docs.gradle.org/current/userguide/java_testing.html
13. Gradle — Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
14. Gradle — Application Plugin: https://docs.gradle.org/current/userguide/application_plugin.html
15. Gradle — Distribution Plugin: https://docs.gradle.org/current/userguide/distribution_plugin.html
16. Gradle — AbstractArchiveTask API: https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.AbstractArchiveTask.html
17. Gradle — Best Security Practices/Reproducible Builds: https://docs.gradle.org/current/userguide/best_practices_security.html
18. Gradle — Maven Publish Plugin: https://docs.gradle.org/current/userguide/maven_plugin.html
19. Gradle — Gradle Module Metadata: https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html
20. Gradle — Publishing Setup: https://docs.gradle.org/current/userguide/publishing_setup.html
21. Gradle — Multi-Project Builds: https://docs.gradle.org/current/userguide/multi_project_builds.html
22. Gradle — Build Cache: https://docs.gradle.org/current/userguide/build_cache.html
23. Gradle — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html

**Version note:** `/current/` URLs reflect current Gradle and may differ from your project Wrapper. For instance, `9.9.0` is a specific version in current documentation, not a mandate to upgrade every project to that release. Before migrating, read release notes and compatibility matrices for your **exact source and target versions**, plugin ecosystem, and JDK policy.

**Conclusion:** Preserving dependency, testing, and packaging behavior during migration is **contract verification**, not merely translating DSL or getting a build to exit zero. Retain a baseline, compare resolved classpaths, confirm tests are genuinely discovered and run, validate JAR/ZIP/POM/runtime via contract tests, account for every drift, and only then cut over CI and releases.
