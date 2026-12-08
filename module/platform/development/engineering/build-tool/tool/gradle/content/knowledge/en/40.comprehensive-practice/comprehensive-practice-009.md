# Verifying Reproducible Builds, Standalone Artifacts, and Secrets Management in Gradle

A Java project may report **BUILD SUCCESSFUL** on a laptop and CI yet still be unfit for release: two builds of the same source commit produce byte-different JARs; the ZIP only runs while the `build/` directory and Gradle cache remain on the author's machine; or a publishing token accidentally gets embedded into the manifest, logs, generated resources, and publicly stored artifacts.

This **Comprehensive Practice** lesson in the **Build Tool Gradle** topic focuses on three goals:

1. **Reproducible build:** from identical source, dependencies/toolchain, and declared inputs, two clean builds must produce **byte-for-byte identical** artifacts.
2. **Standalone artifact:** the application distribution must contain its launcher and required runtime dependencies so it runs **outside the source tree, without invoking Gradle**. In this example, the target machine still needs a **Java 17 runtime**.
3. **Proper secrets boundary management:** building, testing, and packaging need zero secrets; only trusted publishing/deployment receives credentials via a secret store/Gradle typed APIs. Never put tokens into JARs, ZIPs, test reports, or caches.

We will build a **Gradle 9.9.0 + Kotlin DSL + Java 17 + JUnit Jupiter** repository, with a `:core` module exposing a library and `:cli` producing a runnable distribution. Then we write two Bash scripts verifying byte equality and ZIP isolation, add dependency locking/verification workflows, GitHub Actions CI, and publishing security. Listed files are **complete files** usable to construct the project. Snippets labeled **extension fragment** or **counterexample** must not be pasted verbatim into existing files.

**Verification scope:** a PASS across two builds on the same machine is strong evidence for the tested scenario, yet **does not automatically prove** every JDK vendor/OS, plugin, remote artifact, or security scenario holds. Those limits are stated explicitly at each step.

## 1. Acceptance Criteria and Common Misconceptions

| Criterion | Test | Meaning when PASSING |
| --- | --- | --- |
| Java functionality | `:cli:test` with JUnit assertions | Business logic and generated resource work on Gradle Test runtime |
| Standalone artifact | Extract `cli-1.0.0.zip`, run `bin/cli` in temp directory | Distribution does not depend on source tree or Gradle |
| Reproducible bytes | Two clean Git worktrees + `--no-build-cache` + `cmp` | Selected JARs/ZIPs have identical bytes |
| Output ownership | `TaskProvider`/`@OutputFile`/distinct directories | Gradle knows which task owns each output; no overlapping writes |
| Locked versions | `gradle.lockfile` | Selected dependency versions are pinned |
| Verified dependency bytes | `verification-metadata.xml` | Artifacts downloaded from repositories match trusted hashes/signatures |
| Secret boundary | Read-only PR CI; protected publish job | Secrets are never granted to untrusted PR code |
| Published artifact integrity | Hash of file re-downloaded from registry vs approved file | Registry did not alter bytes of the verified object |

Several terms are **not synonymous**:

- `UP-TO-DATE`: Gradle skips an action because local task inputs/outputs have not changed.
- `FROM-CACHE`: Gradle restores task outputs from the Build Cache.
- Configuration Cache: reuses the configured task graph/configuration state, not artifact bytes.
- Reproducible: can be **rebuilt from source** and yield identical artifact bytes.
- Self-contained artifact per contract: bundles required runtime JARs/scripts, though it may still require a compatible JRE/OS.
- Supply-chain assurance: hashes, provenance, signatures, trusted toolchains, and source review; requires multiple layers, not just one `sha256sum`.

Two JARs with **the same hash and the same bug** are still not a quality artifact — both tests and real execution are needed. Two `UP-TO-DATE` runs also do not prove a task can regenerate the same bytes because Gradle may not have executed the action a second time.

## 2. What Makes a Build Non-Reproducible?

Desired model:

```text
OutputBytes = F(
  committed source,
  reviewed Gradle scripts and plugin versions,
  pinned and verified dependency artifacts,
  compiler JDK/toolchain and options,
  explicitly declared task inputs,
  deterministic task implementations,
  stable archive metadata
)
```

Common hidden inputs:

- `System.currentTimeMillis()`, `Instant.now()`, `UUID.randomUUID()`, unfixed random seeds.
- Source file modified times, filesystem iteration order, ZIP/JAR entry timestamps.
- Absolute checkout paths, usernames, hostnames, or temp directories written into output.
- Builds using different JDK vendors/patches while only setting `sourceCompatibility = 17`.
- Dynamic versions like `1.+`, version ranges, mutable `-SNAPSHOT`s.
- Nondeterministic compiler plugins/annotation processors.
- Manifests containing CI run IDs, wall clock times, or tokens; generated code reading undeclared environment variables.
- Two tasks writing to the same file/directory or using raw paths without producer dependencies.
- Cached task outputs masking an action that would emit different bytes if run from scratch.

The target is **identical declared inputs and toolchain within the verified scope ⇒ identical bytes**. Two different Git commits may legitimately yield different SHA-256 hashes, especially if version/provenance intentionally changes.

## 3. Gradle 9.x Has Reproducible Archives Enabled by Default

Per Gradle documentation, starting in **Gradle 9.0**, `AbstractArchiveTask` subtypes such as `Jar`, `Zip`, `Tar`, `War`, and `Ear` default to:

- `isReproducibleFileOrder = true`: deterministic file ordering inside archives.
- `isPreserveFileTimestamps = false`: does not embed varying filesystem mtimes across builds.
- Fixed default permissions inside archives (directories `0755`, files `0644`).
- `reproducibleFileTimestamp` can be set to a predetermined timestamp if business rules require it, respecting ZIP/TAR timestamp limits.

Gradle Kotlin DSL example:

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

This remains useful when auditing older Gradle versions or documenting intent in code. **It is not enough by itself to guarantee all artifacts are reproducible:** if `.class` contents, manifests, resources, or dependency JARs differ, output archives will still differ byte-for-byte.

Counterexample — **do not include in the demo**:

```kotlin
tasks.jar {
    manifest {
        attributes["Built-At"] =
            System.currentTimeMillis().toString()
    }
}
```

If build provenance is needed, use a **deterministic, declared, and reviewed** commit SHA or release version, never embedding volatile CI job times or credentials into binaries. A different commit SHA producing a different artifact is proper; for the same commit, metadata must stay stable.

Sources: [Gradle Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html) and [Gradle Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html).

## 4. A Standalone Artifact Is an Explicit Contract, Not a Buzzword

There are several levels:

| Artifact | Independence | Condition |
| --- | --- | --- |
| Library JAR | Consumers can place it on a JVM classpath | Requires the library's runtime dependencies |
| Plain Application JAR | Contains app `.class`/resources | Not necessarily `java -jar` runnable if missing `Main-Class`/dependencies |
| Application `distZip` | ZIP containing `bin/` launcher and all runtime JARs in `lib/` | Requires a compatible Java runtime on the target machine |
| Fat/uber JAR | Bundles app and dependencies into a single JAR | Must handle duplicate entries/services/signatures/metadata |
| Runtime image/installer | Bundles JVM modules/runtime or native packaging | Must be built per OS/CPU, e.g., `jlink`/`jpackage` |

The demo selects **Gradle Application plugin `distZip`**. Users unzip and run the launcher, **without needing Gradle, source code, or a dependency cache**. However, the ZIP **does not bundle a JDK**. When delivering the product, clearly state the Java 17 requirement and supported OSes.

## 5. Sample Directory Tree

```text
repro-gradle-lab/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/demo/core/Greeting.java
├── cli/
│   ├── build.gradle.kts
│   ├── src/main/java/demo/cli/Main.java
│   └── src/test/java/demo/cli/CliTest.java
├── scripts/
│   ├── verify-distribution.sh
│   └── verify-reproducible.sh
└── .github/workflows/reproducibility.yml
```

Requirements: **Gradle Wrapper 9.9.0** from a trusted source, JDK 17 discovered via toolchain, Maven Central reachable for JUnit dependencies. Bash/Git/`unzip`/`cmp`/`sha256sum`/`mktemp` are needed for scripts on Linux/macOS/GitHub Ubuntu. Windows can build using PowerShell/`gradlew.bat` and run Bash scripts under WSL/Git Bash or Ubuntu CI.

### 5.1. `settings.gradle.kts` — complete file

```kotlin
rootProject.name = "repro-gradle-lab"
include(":core", ":cli")
```

The root project does not apply `base`/`java` plugins; it does not have a default root `clean` task. Practice commands invoke `:core:clean` and `:cli:clean` explicitly.

### 5.2. `core/build.gradle.kts` — complete file

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

plugins {
    `java-library`
}

group = "demo.repro"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

`java-library` is a Gradle core plugin creating JVM library variants and a JAR. `group`/`version` are fixed. `java.toolchain` pins Java **major 17** for compilation, though it **does not yet pin the exact vendor and patch**. When strict cross-host byte-identical builds are required, pin compiler images/toolchain distributions more tightly and measure across the target runners.

### 5.3. `core/src/main/java/demo/core/Greeting.java` — complete file

```java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "name must not be blank"
            );
        }
        return "Hello, " + name + "!";
    }
}
```

Pure Java 17 business logic, reading no clock, randomness, external files, or secrets. Compiled into `core-1.0.0.jar` for consumption by `:cli` via a Gradle project dependency.

### 5.4. `cli/build.gradle.kts` — complete file

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    application
}

group = "demo.repro"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.cli.Main")
}

dependencies {
    implementation(project(":core"))

    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

// Task producing a file independent of build clock/hostname/secrets.
@CacheableTask
abstract class GenerateBuildMetadata : DefaultTask() {

    @get:Input
    abstract val releaseVersion: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText(
            "releaseVersion=" + releaseVersion.get() + "\n",
            Charsets.UTF_8
        )
    }
}

// Version is read during configuration phase as a stable input.
val fixedReleaseVersion = version.toString()

val generateBuildMetadata =
    tasks.register<GenerateBuildMetadata>("generateBuildMetadata") {
        releaseVersion.set(fixedReleaseVersion)
        outputFile.set(
            layout.buildDirectory.file(
                "generated/build-metadata/build-info.properties"
            )
        )
    }

// TaskProvider carries output file and producer dependency.
tasks.named<ProcessResources>("processResources") {
    from(generateBuildMetadata)
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Key takeaways:

- `implementation(project(":core"))` lets Gradle choose the JVM library variant and producer task dependency automatically. Never hardcode `core/build/libs/*.jar`.
- JUnit is `testImplementation`/`testRuntimeOnly` only; the test framework is not packaged into the runtime ZIP.
- Custom `GenerateBuildMetadata` declares explicit `@Input` and `@OutputFile`. The generated file uses deterministic `releaseVersion`, UTF-8, and fixed LF; no hidden time/env/file inputs.
- `@CacheableTask` is a **correctness commitment**, not something that turns nondeterministic code into deterministic output.
- The generator **owns** `cli/build/generated/build-metadata/build-info.properties`.
- `processResources` **owns** `cli/build/resources/main`; `from(generateBuildMetadata)` copies the producer's output along the task dependency graph.
- Never have the generator write directly into `build/resources/main`, as that overlaps ownership with `processResources` and can break caching.

### 5.5. `cli/src/main/java/demo/cli/Main.java` — complete file

```java
package demo.cli;

import demo.core.Greeting;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties props = new Properties();

        try (InputStream input =
                Main.class.getResourceAsStream(
                    "/build-info.properties"
                )) {
            if (input == null) {
                throw new IOException(
                    "Missing build-info.properties"
                );
            }
            props.load(input);
        }

        String release = props.getProperty("releaseVersion");
        if (release == null) {
            throw new IllegalStateException(
                "Missing releaseVersion"
            );
        }

        System.out.println(
            Greeting.hello("Gradle")
                + " [version=" + release + "]"
        );
    }
}
```

The application reads generated metadata solely from the **runtime classpath**, never from project source files or Gradle caches. If the ZIP lacks `core.jar` or `build-info.properties`, the standalone smoke test below will fail.

### 5.6. `cli/src/test/java/demo/cli/CliTest.java` — complete file

```java
package demo.cli;

import demo.core.Greeting;
import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

public final class CliTest {

    @Test
    void greetingIsStable() {
        assertEquals(
            "Hello, Gradle!",
            Greeting.hello("Gradle")
        );
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Greeting.hello(" ")
        );
    }

    @Test
    void generatedResourceIsPresent() throws Exception {
        Properties props = new Properties();

        try (InputStream input =
                Main.class.getResourceAsStream(
                    "/build-info.properties"
                )) {
            assertNotNull(input);
            props.load(input);
        }

        assertEquals(
            "1.0.0",
            props.getProperty("releaseVersion")
        );
    }
}
```

Three JUnit tests verify function output, validation, and resource presence on the Gradle test classpath. **Passing tests does not mean the ZIP runs outside the source tree**; we must also verify the distribution path.

## 6. Generating the Gradle Wrapper and Checking Version

If the project lacks a Wrapper, use a trusted compatible Gradle installation to bootstrap:

```bash
gradle wrapper --gradle-version 9.9.0 --distribution-type bin
./gradlew --version
```

PowerShell:

```powershell
.\gradlew.bat --version
```

Gradle version must be `9.9.0`; Java runtime/Gradle Daemon JVM must satisfy the compatibility matrix. Commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties`.

Never fabricate a wrapper JAR or guess checksums. If configuring `distributionSha256Sum`, obtain the **official SHA-256** for the exact Gradle distribution URL, verify, and review. The Wrapper/JAR/buildscripts are executable code; never run an untrusted repository on a runner holding production secrets.

## 7. Clean Build, Tests, and Inspecting Outputs

Bash:

```bash
./gradlew :core:clean :cli:clean \
    :core:jar :cli:distZip :cli:test \
    --no-build-cache --no-configuration-cache \
    --console=plain

./gradlew :cli:run --quiet
```

PowerShell:

```powershell
.\gradlew.bat :core:clean :cli:clean :core:jar :cli:distZip :cli:test --no-build-cache --no-configuration-cache --console=plain
.\gradlew.bat :cli:run --quiet
```

**Exact stdout of `Main.main`:**

```text
Hello, Gradle! [version=1.0.0]
```

Gradle also prints task statuses, download progress, and test/build summaries depending on the environment. Do not assume the whole terminal prints only that single line.

Expected files:

```text
core/build/libs/core-1.0.0.jar
cli/build/libs/cli-1.0.0.jar
cli/build/distributions/cli-1.0.0.zip
cli/build/generated/build-metadata/build-info.properties
cli/build/resources/main/build-info.properties
cli/build/reports/tests/test/index.html
cli/build/test-results/test/TEST-demo.cli.CliTest.xml
```

### Checking key entries

```bash
jar tf core/build/libs/core-1.0.0.jar
jar tf cli/build/libs/cli-1.0.0.jar
unzip -l cli/build/distributions/cli-1.0.0.zip
```

Required entries, **not the full `jar tf` output**:

```text
core jar:
    demo/core/Greeting.class

cli jar:
    demo/cli/Main.class
    build-info.properties

distribution ZIP:
    cli-1.0.0/bin/cli
    cli-1.0.0/bin/cli.bat
    cli-1.0.0/lib/cli-1.0.0.jar
    cli-1.0.0/lib/core-1.0.0.jar
```

To inspect the metadata file:

```bash
unzip -p cli/build/libs/cli-1.0.0.jar \
    build-info.properties
```

Deterministic content, with a single trailing LF:

```properties
releaseVersion=1.0.0
```

## 8. Verifying the ZIP Runs Without Source or Gradle

Create `scripts/verify-distribution.sh` — **complete file**:

```bash
#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
archive="$repo/cli/build/distributions/cli-1.0.0.zip"

if [ ! -f "$archive" ]; then
  echo "ERROR: distribution ZIP not found" >&2
  exit 1
fi

tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT

unzip -q "$archive" -d "$tmp"
cd "$tmp/cli-1.0.0"

# Do not invoke Gradle; do not read the source tree.
actual="$(./bin/cli)"
expected='Hello, Gradle! [version=1.0.0]'

if [ "$actual" != "$expected" ]; then
  printf 'ERROR: unexpected output: %s\n' "$actual" >&2
  exit 1
fi

printf '%s\n' 'PASS: distribution runs outside source tree'
```

Run:

```bash
chmod +x scripts/verify-distribution.sh
./gradlew :cli:distZip
./scripts/verify-distribution.sh
```

**Deterministic script stdout when PASSING:**

```text
PASS: distribution runs outside source tree
```

The test extracts the ZIP into a fresh directory and executes the generated launcher. Neither Gradle, `build.gradle.kts`, `src`, nor Maven caches are used at runtime. **JDK/JRE 17 remains a prerequisite**; if Java cannot be preinstalled on target hosts, build a separate runtime image/installer.

Windows PowerShell exercise (single-line commands, no Bash syntax required):

```powershell
.\gradlew.bat :cli:distZip
$folder = Join-Path $env:TEMP "repro-cli-lab"
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Expand-Archive -Path "cli\build\distributions\cli-1.0.0.zip" -DestinationPath $folder -Force
& (Join-Path $folder "cli-1.0.0\bin\cli.bat")
```

Java stdout remains `Hello, Gradle! [version=1.0.0]`. Real automation should allocate an isolated temp directory per run to prevent leftover files in a fixed folder from causing a false PASS.

## 9. Why `UP-TO-DATE` or `FROM-CACHE` Does Not Prove Reproducibility

Counterexample:

```bash
./gradlew :cli:distZip
./gradlew :cli:distZip
```

On the second run, Gradle may report `:cli:distZip UP-TO-DATE` and **not execute** the task action. Keeping the same ZIP is too weak a condition. With Build Cache enabled, `FROM-CACHE` can likewise simply copy an old result.

A stricter verification:
- Same committed Git SHA.
- Two **fresh Git worktrees** at two different paths.
- Two independent Gradle User Homes.
- `--no-build-cache` to prevent restoring outputs from the task output cache.
- `--no-configuration-cache` to avoid reusing configuration state in the measurement.
- Compare **exact bytes** of the selected JARs/ZIPs to be released.
- Also run the functional ZIP smoke test outside the source tree.

Configuration Cache does not store JAR outputs directly; disabling it here simply eliminates an extra variable during verification.

## 10. Script Comparing Two Fresh Worktrees and SHA-256

Create `scripts/verify-reproducible.sh` — **complete file**, for Bash/Ubuntu:

```bash
#!/usr/bin/env bash
set -euo pipefail

repo="$(git rev-parse --show-toplevel)"
tmp="$(mktemp -d)"

cleanup() {
  # Only clean up worktrees created by this script itself.
  git -C "$repo" worktree remove --force "$tmp/a" \
    >/dev/null 2>&1 || true
  git -C "$repo" worktree remove --force "$tmp/b" \
    >/dev/null 2>&1 || true
  rm -rf -- "$tmp"
}
trap cleanup EXIT

# Worktrees from committed HEAD, not a dirty working tree.
git -C "$repo" worktree add --detach "$tmp/a" HEAD >/dev/null
git -C "$repo" worktree add --detach "$tmp/b" HEAD >/dev/null

if ! (
  cd "$tmp/a"
  GRADLE_USER_HOME="$tmp/gradle-home-a" ./gradlew \
    :core:jar :cli:jar :cli:distZip \
    --no-build-cache --no-configuration-cache \
    --console=plain > "$tmp/a.log" 2>&1
); then
  cat "$tmp/a.log" >&2
  exit 1
fi

if ! (
  cd "$tmp/b"
  GRADLE_USER_HOME="$tmp/gradle-home-b" ./gradlew \
    :core:jar :cli:jar :cli:distZip \
    --no-build-cache --no-configuration-cache \
    --console=plain > "$tmp/b.log" 2>&1
); then
  cat "$tmp/b.log" >&2
  exit 1
fi

for rel in \
  core/build/libs/core-1.0.0.jar \
  cli/build/libs/cli-1.0.0.jar \
  cli/build/distributions/cli-1.0.0.zip
do
  a="$tmp/a/$rel"
  b="$tmp/b/$rel"

  if ! cmp -s "$a" "$b"; then
    printf 'MISMATCH: %s\n' "$rel" >&2
    sha256sum "$a" "$b" >&2
    exit 1
  fi

  printf 'MATCH: %s\n' "$rel"
done

printf '%s\n' 'PASS: all selected artifacts are byte-identical'
```

Usage:

```bash
chmod +x scripts/verify-reproducible.sh
git status --short
# Only run after source, Wrapper, and scripts are committed/reviewed.
./scripts/verify-reproducible.sh
```

**Script stdout when PASSING:**

```text
MATCH: core/build/libs/core-1.0.0.jar
MATCH: cli/build/libs/cli-1.0.0.jar
MATCH: cli/build/distributions/cli-1.0.0.zip
PASS: all selected artifacts are byte-identical
```

The script uses `cmp` to verify bytes; on mismatch, it prints the **actual** SHA-256 digests of both files. No hex SHA-256 value is guessed prior to running the build with the exact source/toolchain.

If hashes are needed for release metadata:

```bash
sha256sum core/build/libs/core-1.0.0.jar
sha256sum cli/build/libs/cli-1.0.0.jar
sha256sum cli/build/distributions/cli-1.0.0.zip
```

**Important limitation:** the script runs under the same OS/JDK environment, albeit with distinct checkout paths and Gradle user homes. Passing here does not prove a different JDK vendor, Windows/macOS, or an independent build server produces the exact same bytes. For higher assurance, build the same source on two trusted independent runners with pinned toolchains and compare hashes of the downloaded artifacts.

`git worktree ... HEAD` tests the **committed snapshot**, excluding uncommitted local edits. The script deletes only the temporary directories/worktrees created by `mktemp` and itself; it never runs `git clean -fdx` or wipes the developer's global `~/.gradle`.

## 11. Proper Task Ownership and Build Graph

| Producer | Primary output | Consumer |
| --- | --- | --- |
| `:core:jar` | `core/build/libs/core-1.0.0.jar` | `:cli` runtime project dependency |
| `:cli:generateBuildMetadata` | `cli/build/generated/build-metadata/build-info.properties` | `:cli:processResources` |
| `:cli:processResources` | `cli/build/resources/main` | `:cli:jar`, tests |
| `:cli:jar` | `cli/build/libs/cli-1.0.0.jar` | `:cli:distZip` |
| `:cli:distZip` | `cli/build/distributions/cli-1.0.0.zip` | CI consumer/release |

Counterexample:

```kotlin
// DO NOT add to the demo project.
tasks.register("writeA") {
    doLast { file("build/shared/result.txt").writeText("A") }
}
tasks.register("writeB") {
    doLast { file("build/shared/result.txt").writeText("B") }
}
```

Two tasks write to the same file without declaring inputs/outputs; under parallel execution races can occur, and Gradle does not know which producer owns the file. **Do not “fix” this by disabling parallel builds** while keeping the flawed design. Give each producer its own output and wire consumers/Copy/Sync tasks explicitly via `TaskProvider.flatMap { it.outputFile }` or `from(producerTaskProvider)`.

A Provider only lets Gradle infer task dependencies when it carries **producer provenance**. A plain provider wrapping a raw string path creates no dependency edge.

## 12. Task Build Cache and Non-Deterministic Actions

A task's Gradle Build Cache key derives from its implementation, task action classpath, declared input property values/names, and output property definitions. A cacheable task must yield deterministic output for identical declared inputs.

Counterexample, never put in production:

```kotlin
@TaskAction
fun generate() {
    outputFile.get().asFile.writeText(
        "builtAt=" + System.currentTimeMillis()
    )
}
```

If annotated `@CacheableTask` without declaring time as an input, task output would differ on a fresh rebuild while the cache key stayed identical; `FROM-CACHE` would return stale bytes and mask the bug. **Caching cannot fix missing input declarations or nondeterministic behavior.**

Only after verifying reproducibility should you measure caching speed:

```bash
./gradlew :cli:build --build-cache
./gradlew :cli:build --build-cache
```

Tasks may report `UP-TO-DATE`, `FROM-CACHE`, or execute; no single outcome is guaranteed across all states. When a custom task reads files, use `@InputFile`/`@PathSensitive(PathSensitivity.RELATIVE)` when semantics allow relocatable caching. **Never declare `RELATIVE` if the output still embeds the absolute file path into its contents.**

## 13. Dependency Version Locking and Checksum Verification

Gradle pinning has multiple layers:

| Mechanism | What does it pin/verify? |
| --- | --- |
| Gradle Wrapper | Gradle distribution/version |
| Java toolchain | JDK major/compiler selection (pin vendor/patch further if strict) |
| Fixed dependency versions/BOM | Direct dependency selection and version constraints |
| `gradle.lockfile` | Resolved module versions of locked configurations |
| `verification-metadata.xml` | Trusted checksums/signatures of external artifacts/metadata |
| `sha256sum` of produced JAR/ZIP | Bytes **produced by the project itself** |

**Step 1 — Dependency locking**, extension snippet to add to `cli/build.gradle.kts`:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Generate/update lock state:

```bash
./gradlew :cli:test --write-locks
```

Gradle writes `cli/gradle.lockfile` for configurations that were actually resolved. `:cli:test` **does not guarantee resolving every configuration**. Commit the reviewed lockfile and never let CI pass `--write-locks` on normal verification runs. Locking pins module **versions**, not bytes of mutable `SNAPSHOT`s or an artifact republished at the same GAV.

**Step 2 — Dependency Verification**, generate a baseline for review:

```bash
./gradlew --write-verification-metadata sha256 :cli:test
```

Gradle creates/updates `gradle/verification-metadata.xml`. Review repositories, versions, hashes/signatures, and trusted origins carefully. If bootstrapped against a compromised mirror, the tool would record the malicious artifact's hash; never blindly accept generated hashes. Commit metadata only after review.

**Step 3 — Verify your own artifact bytes:** Gradle dependency verification does not automatically verify `core.jar`/`cli.zip` built by the project. The reproducibility/distribution scripts and release hash verification handle that.

Docs: [Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html), [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).

## 14. Secrets Do Not Belong in Source/JAR/ZIP

Secrets such as registry passwords, GitHub PATs, signing private keys, cloud credentials, API tokens, and production database passwords can leak through many paths:

- Hardcoded literals in committed `build.gradle.kts`/`gradle.properties`.
- Gradle task `println`/`logger.lifecycle`/debug/stacktraces.
- JAR manifests, `.properties` resources, or class files embedding tokens.
- Test XML/HTML reports/logs capturing environment details.
- Build Cache outputs if a task writes a file containing a secret.
- Configuration Cache/task state if a plugin captures credentials in managed fields.
- Build Scan/Develocity publishing without redaction/privacy controls.
- Overly broad CI `upload-artifact` globs covering `.gradle`/`~/.gradle`/temp directories.

**Counterexample never to use:**

```kotlin
val password = "production-password"
val token = System.getenv("REPOSITORY_TOKEN")
println("Token: " + token)

tasks.jar {
    manifest {
        attributes("Repository-Token" to token)
    }
}
```

Turning a hardcoded token into an env var while **still embedding it in the manifest or printing it to logs** does not fix the exposure.

Protect by design: **unprivileged build/test** produces deterministic artifacts first; **privileged publish/deploy** receives credentials inside a separate trusted job to call external APIs/registries, without rewriting artifacts with passwords.

## 15. Typed Gradle Credentials API

This is an **extension fragment**, not part of the runnable demo. To publish `:core` to a private Maven repository, update `core/build.gradle.kts`'s plugins block to:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}
```

Add imports at the top of the file:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication
```

And add publishing configuration:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.invalid/releases")
            credentials(PasswordCredentials::class)
        }
    }
}
```

`example.invalid` is a **non-functional illustrative URL**; replace it with your organization's trusted registry before publishing. Typed credentials are looked up by Gradle from properties keyed by the repository name:
- `internalReleasesUsername`
- `internalReleasesPassword`

On CI, pass both values via environment variables:
- `ORG_GRADLE_PROJECT_internalReleasesUsername`
- `ORG_GRADLE_PROJECT_internalReleasesPassword`

Never commit credential values into repository `gradle.properties`. Gradle supports conditional credential lookup: repository credentials are required only when a task actually accesses that repository. The typed API handles credentials far better than custom code reading/printing tokens, though it **never authorizes arbitrary logging or treating every cache as secret storage**.

`./gradlew :core:publish` **is valid only after** adding the Maven Publishing plugin, publication, URL, and real valid credentials. It will not succeed on the base demo or a fake URL.

## 16. A Provider Does Not Mean a Secret Is Encrypted

Gradle Provider example:

```kotlin
val tokenProvider =
    providers.environmentVariable("PUBLISH_TOKEN")
```

A Provider provides lazy evaluation; it **does not** automatically:
- Forbid `println(tokenProvider.get())`.
- Prevent writing the token into a JAR/manifest/resource.
- Replace a CI secrets store or identity/access control.
- Guarantee Configuration Cache/task state never captures the token.
- Guarantee every plugin automatically redacts values.

For repository auth, prefer `credentials(PasswordCredentials::class)`. For cloud registries supporting OIDC, prefer short-lived credentials. For publish/deploy tasks, avoid marking side-effecting tasks as cacheable outputs just to save time.

### Configuration Cache

Gradle Configuration Cache provides an encryption key mechanism and guidelines for protecting `.gradle/configuration-cache` and `GRADLE_USER_HOME`. Task configuration touching secrets can serialize sensitive state into cache files. Never upload cache directories or keys into downloadable workflow artifacts; never share a privileged release cache with untrusted PRs. When an explicit key is needed for CI, pass `GRADLE_ENCRYPTION_KEY` from a secret store, **never commit the key**.

## 17. Sentinel Test with a Dummy Value

To verify artifacts do not depend on an **unused** environment variable, test:

```bash
DEMO_FAKE_TOKEN='FAKE_ONLY_NOT_A_SECRET' \
  ./gradlew :cli:distZip \
    --no-build-cache --rerun-tasks

sha256sum cli/build/distributions/cli-1.0.0.zip
```

Because the demo does not read `DEMO_FAKE_TOKEN`, artifact bytes **must not** change due to this variable. Compare against a clean build without the variable using the same compiler/dependencies; preferably use fresh worktrees.

**Never use a real secret as a sentinel string.** Shell history, process arguments, and scanner logs themselves could leak it. Running `grep` directly on a compressed ZIP **does not prove** secrets are absent from nested JARs: extract the ZIP and nested JARs to inspect resources/manifests, and also audit logs, caches, and data flows.

## 18. GitHub Actions CI Workflow Without Publishing Secrets

File `.github/workflows/reproducibility.yml` — **complete YAML**, after committing the Wrapper and both scripts:

```yaml
name: Gradle reproducibility and artifact isolation

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-24.04
    timeout-minutes: 40

    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - uses: gradle/actions/setup-gradle@v6
        with:
          cache-provider: basic
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Prepare Wrapper and scripts
        run: |
          chmod +x ./gradlew
          chmod +x ./scripts/verify-distribution.sh
          chmod +x ./scripts/verify-reproducible.sh

      - name: Fresh build and JUnit tests
        run: |
          ./gradlew :core:clean :cli:clean \
            :core:jar :cli:distZip :cli:test \
            --no-build-cache --no-configuration-cache \
            --console=plain --stacktrace

      - name: Run distribution outside source tree
        run: ./scripts/verify-distribution.sh

      - name: Compare independent artifact rebuilds
        run: ./scripts/verify-reproducible.sh

      - name: Upload JUnit reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: junit-reports-${{ github.run_id }}
          path: |
            cli/build/reports/tests/test/
            cli/build/test-results/test/
          if-no-files-found: ignore
          retention-days: 7

      - name: Upload verified distribution
        if: ${{ success() }}
        uses: actions/upload-artifact@v7
        with:
          name: cli-distribution-${{ github.run_id }}
          path: cli/build/distributions/cli-1.0.0.zip
          if-no-files-found: error
          retention-days: 14
```

Security controls: the PR build has only `contents: read`, with no production secrets or `packages: write`. `setup-gradle` handles Wrapper validation and CI Gradle User Home caching, whereas the two-worktree script **creates isolated user homes** and passes `--no-build-cache`. A GitHub cache hit must never be treated as proof of reproducibility.

GitHub Actions artifact storage can wrap downloads in an outer ZIP; when verifying a release, hash the **Gradle-generated `cli-1.0.0.zip` file inside the artifact**, never confusing the outer container with the inner distribution.

Action major tags match current docs as of November 2026; production workflows should pin verified full commit SHAs or an Actions dependency lockfile per policy.

## 19. Trusted Publish Job Separated from PR Builds

**Illustrative YAML snippet**, not yet runnable on the base demo because `maven-publish`/real registry are not added:

```yaml
jobs:
  publish:
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: production
    permissions:
      contents: read
      packages: write

    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v6
        with:
          cache-provider: basic
          cache-read-only: true
      - run: chmod +x ./gradlew
      - name: Build and verify release
        run: |
          ./gradlew :core:jar :cli:distZip :cli:test \
            --no-build-cache --no-configuration-cache
      - name: Publish with scoped credentials
        env:
          ORG_GRADLE_PROJECT_internalReleasesUsername: ${{ secrets.RELEASE_USER }}
          ORG_GRADLE_PROJECT_internalReleasesPassword: ${{ secrets.RELEASE_PASSWORD }}
        run: ./gradlew :core:publish --no-build-cache
```

A real workflow needs `on.push.tags` or release events, protected tag/approval rules, a valid registry URL/permissions, and a valid `MavenPublication`. `packages: write` is needed only when the publishing target requires it (e.g., GitHub Packages); external registries may not need it. Where clouds/registries support it, prefer OIDC/short-lived credentials over static secrets.

**Never use `pull_request_target` to check out fork PR code and run Gradle with elevated credentials.** Build scripts and the Wrapper are executable code. Per Gradle Security Best Practices, released artifacts should be built in a **trusted pristine ephemeral CI environment**, never relying on stale incremental/cached outputs; Build Cache remains useful in developer/non-publishing CI.

## 20. Artifact Provenance, Signing, and Post-Publish Hashing

A trustworthy release chain:

```text
Reviewed source commit / protected tag
    -> pinned and verified inputs / Gradle toolchain
    -> isolated clean build
    -> JUnit + reproducibility + standalone ZIP smoke test
    -> SHA-256 of the actual JAR/ZIP
    -> signing / attestation (if policy requires)
    -> authenticated registry publish
    -> download and compare published bytes
```

Distinguish three hashes:
1. **Dependency hash**: verifies input artifacts downloaded by Maven/Gradle.
2. **Build artifact hash**: measures `core.jar`, `cli.jar`, and `cli.zip` produced by the build.
3. **Published artifact hash**: re-downloaded from the registry and compared against the file created by trusted CI.

Signatures/provenance add identity/trust to distribution, yet do not replace reproducibility. Signatures can contain nonces/timestamps causing signed envelope hashes to differ even when the **unsigned artifact** is reproducible. Never confuse a Maven POM or GitHub upload container with the actual JAR/ZIP being released.

## 21. Debugging If Hashes Differ

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `core.jar` differs | JDK compiler patch/vendor, mtime, manifest | `javaToolchains`, `jar tf`, compare `.class`/manifest bytes |
| `core.jar` matches, `cli.jar` differs | Generated resource, `JavaCompile`, manifest | `unzip -p cli.jar build-info.properties` |
| Both JARs match, ZIP differs | Launcher scripts, ZIP metadata, permissions | Extract ZIP and compare entries/modes |
| Differs only when checkout path differs | Absolute path leakage | Search for paths in generated resources/classes |
| Differs on every build | Clock/random/hostname in outputs | Audit custom tasks, stabilize inputs |
| Build Cache hits yet rebuild differs | Cache masked a nondeterministic task | Fresh worktrees, `--no-build-cache` |
| `java -jar cli.jar` fails | Not built as an executable/fat JAR | Use Application `distZip` |
| Extracted ZIP fails | Missing lib/resource/JDK | `unzip -l`, `bin/cli`, JRE 17 |
| JUnit fails | Compiler/test/runtime source | `:cli:test --stacktrace`, reports |
| `gradle.lockfile` missing | Never ran `--write-locks` | Resolve configurations and commit lock |
| Verification metadata mismatch | Downloaded artifact mismatches hash | Investigate origin; do not disable verification |
| Token appears in manifest | Secret embedded by buildscript | Remove, rotate secret, purge leaked artifact |
| Token appears in logs | Logging/debug/plugin code | Stop logging, revoke/rotate, restrict access |
| PR job asks for token | Build/test mixed with publishing | Separate trust-level jobs |
| Publish 403 | Wrong credentials/permissions/URL | Typed API, privileged release job |
| Worktree script PASSES old code | Uncommitted changes | `git status --short`, review `HEAD` |
| Missing root `clean` task | Root lacks `base` plugin | Run `:core:clean :cli:clean` |

Investigation commands:

```bash
./gradlew --version
./gradlew javaToolchains
./gradlew :cli:dependencies --configuration runtimeClasspath
jar tf core/build/libs/core-1.0.0.jar
unzip -p core/build/libs/core-1.0.0.jar META-INF/MANIFEST.MF
unzip -p cli/build/libs/cli-1.0.0.jar build-info.properties
unzip -l cli/build/distributions/cli-1.0.0.zip
```

When two archive hashes differ, extract every file inside each archive and compare names/bytes. If file entries match yet archive bytes differ, inspect ZIP metadata/order/timestamps/permissions/compression. **Fix the producer build logic**, never hand-patch a ZIP and call it a reproducible build.

## 22. Practice Exercises

**A — Run standalone ZIP.** Run `./scripts/verify-distribution.sh`, explaining why no source tree is needed yet Java 17 is still required.

**B — Independent rebuild.** Commit source/Wrapper/scripts, run `./scripts/verify-reproducible.sh`, and explain what the three `MATCH` lines mean.

**C — Intentionally cause non-reproducibility.** Temporarily edit `GenerateBuildMetadata.generate()` on a practice branch:

```kotlin
// COUNTEREXAMPLE, never keep in production:
file.writeText(
    "releaseVersion=" + releaseVersion.get()
        + "\nbuiltAt=" + System.currentTimeMillis() + "\n",
    Charsets.UTF_8
)
```

Commit to the test branch and re-run the two-worktree script. Normally JAR/ZIP mismatch; if two timestamps happen to collide, add a random UUID to make the example clearer. Restore deterministic code.

**D — Overlapping outputs.** Try having the generator write directly to `build/resources/main`, observe the output-ownership issue; revert to `build/generated/...` and `processResources.from(taskProvider)`.

**E — Dependency locking and verification.** Add `dependencyLocking { lockAllConfigurations() }`, run `--write-locks`, generate SHA-256 verification metadata, and review. Distinguish pinning module versions from verifying artifact bytes.

**F — Fake sentinel.** Test `DEMO_FAKE_TOKEN=FAKE_ONLY_NOT_A_SECRET`, comparing artifacts against a build without the sentinel; never use a real production token.

**G — CI failure propagation.** Introduce an intentional failing JUnit assertion on a test branch, verify the job fails red, reports still upload, and the ZIP is not promoted as passed; restore the assertion.

## 23. Self-Check Questions

**1. What is byte-for-byte reproducibility?** Artifacts having exact identical bytes for identical reviewed inputs/toolchains within the tested scope.

**2. Why isn't `UP-TO-DATE` enough?** The task action may not have executed again.

**3. Why does `--no-build-cache` matter in this test?** Prevents restoring old outputs instead of generating fresh ones.

**4. What does Gradle 9.x stabilize by default for archives?** File ordering, timestamps, and permissions.

**5. Does `java.toolchain=17` pin the JDK vendor/patch?** Not yet; tighter pinning is needed when strict.

**6. Why isn't `cli.jar` automatically a fat JAR?** The Application plugin places dependencies in the distribution's `lib/`.

**7. Does `distZip` bundle a JRE?** No.

**8. Why does the generator have its own output?** So it does not overlap ownership with `processResources`.

**9. Does `@CacheableTask` force code to be deterministic?** No; that responsibility belongs to developers and verification.

**10. What does a lockfile contain?** Exact resolved versions of locked configurations.

**11. What does dependency verification contain?** Trusted checksums/signatures of external artifacts and metadata.

**12. Do those two mechanisms verify the project's own JAR?** No; independent rebuilds/hashes are needed.

**13. Does a Provider redact a secret if you call `println`?** No.

**14. How do typed credentials look up values?** By repository identity, e.g., `internalReleasesUsername`/`internalReleasesPassword`.

**15. Why never give publish secrets to PRs?** Untrusted Gradle code can read and exfiltrate secrets.

**16. Can Configuration Cache contain secret state?** Yes; protect the cache/key and avoid capturing secrets.

**17. Does a matching hash guarantee the ZIP runs?** No; a standalone functional test is needed.

**18. Does a signature replace reproducibility?** No; two different layers of assurance.

**19. Why compare the inner ZIP after downloading a GitHub artifact?** The storage service may wrap it in an outer archive with different bytes.

**20. In what environment should releases be built?** A trusted, pristine, isolated runner from reviewed source.

## 24. Pre-Delivery Artifact Checklist

- [ ] Wrapper scripts/JAR/properties are trusted, with checksums/versions reviewed.
- [ ] JDK 17 compiler/toolchain is controlled; vendor/patch pinned if strict.
- [ ] Committed source and build scripts match the exact revision under verification.
- [ ] Fixed dependency versions and lock/verification metadata reviewed.
- [ ] Archive order/timestamps/permissions stabilized.
- [ ] Generated resources contain no clock/random/absolute machine paths/secrets.
- [ ] Task inputs/outputs clearly declared with zero overlapping outputs.
- [ ] Project dependencies and `TaskProvider` preserve producer provenance.
- [ ] JUnit tests have real assertions and actually executed.
- [ ] Core JAR, CLI JAR, and distribution ZIP match expected paths/contents.
- [ ] ZIP runs outside the source tree via launcher.
- [ ] Two fresh worktrees without output cache yield byte-identical artifacts.
- [ ] Hashes measured from real files, never copied from predictions.
- [ ] If cross-platform assurance is required, verified on independent runners/JDKs.
- [ ] PR CI is read-only with zero production secrets.
- [ ] Typed credentials used only during real publishing.
- [ ] No secrets logged, hardcoded, or embedded in classes/resources/manifests.
- [ ] Gradle User Home/Configuration Cache never uploaded as public artifacts.
- [ ] Sentinel scanning avoids real secrets and inspects nested archives.
- [ ] Released files downloaded and verified against hash/provenance.
- [ ] Signing/approval/rollback policies clear prior to release.

## 25. Official Documentation

- [Gradle — Working with Files / Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html).
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html).
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html).
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html).
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html).
- [Gradle — Debugging Build Cache Misses](https://docs.gradle.org/current/userguide/build_cache_debugging.html).
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html).
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).
- [Gradle — Supported Repository Protocols: Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html).
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html).
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html).
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html).
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html).
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html).
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html).
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html).
- [GitHub Docs — Secrets](https://docs.github.com/en/actions/concepts/security/secrets).
- [GitHub Docs — Using Secrets in Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).
- [GitHub Docs — Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).
- [Gradle Actions — setup-gradle](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md).
- [GitHub — checkout](https://github.com/actions/checkout), [setup-java](https://github.com/actions/setup-java), [upload-artifact](https://github.com/actions/upload-artifact).