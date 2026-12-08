# Reproducible Builds and Sources of Non-Source Variation in Gradle

## 1. The problem: same source, different artifact

A Java development team runs `./gradlew build` on the same commit. A developer's machine produces a JAR with SHA-256 A, while CI produces a JAR with SHA-256 B. The tests all pass, yet the artifacts are not byte-identical. There may have been **variable inputs outside the source code**: Gradle/JDK version, plugins, dependency graph, environment variables, current date/time, file listing order, repository metadata, checkout path, network-generated resources, or ZIP entry metadata.

A **reproducible build** is a build where, given **the same determined set of inputs**, it produces the same corresponding output—ideally **byte-for-byte identical**—even when run at different times or on different machines. This property is stronger than "the build runs again successfully." In particular, two JARs containing equivalent Java classes but with different timestamps or ZIP file order can still carry two different SHA-256 hashes.

This lesson belongs to the **Locking and Verification** section of Gradle. After studying it, you will be able to:

- Distinguish reproducibility, repeatability, correctness, up-to-date checks, and the build cache.
- Catalog the **non-source inputs** that Gradle or plugins may read.
- Control the Gradle Wrapper, Java toolchain, and exact compiler environment.
- Understand the difference between **dependency locking** and **dependency verification**.
- Normalize JAR/ZIP archives: entry order, timestamps, permissions, and the content of generated files.
- Declare `@Input`/`@OutputFile` for custom tasks, and use `ProviderFactory` with Gradle properties and environment variables.
- Write a Java 17 + Gradle Kotlin DSL project, generate a deterministic resource, create an executable JAR, and compare the SHA-256 hashes of two clean builds.
- Diagnose mismatches using reports, diffs, and testing across two independent checkouts/CI runners.
- Avoid "fake solutions" such as forcing a cache to return old outputs or disabling verification altogether.

## 2. How do repeatable, reproducible, and correct differ?

| Concept | Main criterion | Example |
| --- | --- | --- |
| **Repeatable** | Re-running in a nearly unchanged environment yields the same result | Two clean builds in the same directory produce JARs with the same hash |
| **Reproducible** | Given truly identical inputs, independent times/machines also produce artifacts with identical bytes | Two CI runners building the same commit with a pinned toolchain and identical inputs produce JARs with matching SHA-256 |
| **Correct** | The artifact meets business requirements, passes tests, and exhibits proper behavior | The Java application runs properly and passes tests |
| **Secure/trusted** | Inputs/artifacts have not been tampered with, and sources are assessed as trustworthy | Verification metadata, signatures, and supply-chain review |

An artifact can be reproducible **yet contain the same bug** on every machine. Two artifacts can also behave identically functionally yet differ in bytes due to a `Build-Time` field in the manifest: in that case they are *functionally equivalent* but not *byte-for-byte reproducible*. Verifying dependency SHA-256 checksums does not by itself prove that the source code has no bugs or vulnerabilities.

### 2.1. Model of a build

~~~text
artifact =
    Build(
        source + settings + build scripts,
        Gradle distribution + plugins,
        Java toolchain + compiler flags,
        dependency versions + artifact bytes,
        Gradle properties + OS environment + system properties,
        timezone + locale + encoding + wall-clock,
        file order + permissions + absolute paths,
        generated data + external API + network,
        task implementation + output serialization
    )
~~~

**The same Git commit only fixes part** of those inputs. The goal is not to "lock every environment variable on the machine," but to identify **which variables affect the output**, choose a control policy, and avoid reading implicit sources.

### 2.2. Four signals insufficient to conclude reproducibility

- `BUILD SUCCESSFUL`: the current build encountered no errors; it does not compare the artifact against another build.
- `UP-TO-DATE`: Gradle skipped the task because declared fingerprints did not change; it does not prove the task will regenerate identical bytes.
- `FROM-CACHE`: Gradle returned a cached task output; the task did not re-execute.
- Two matching SHA-256 hashes **on the same machine**: evidence of repeatability in that environment, not yet sufficient proof across machines/checkouts.

A real check should include at least two **clean rebuilds**, using `--no-build-cache` to avoid reusing old results, comparing artifact hashes, and—even stronger—testing **two independent workspaces**.

## 3. Map of non-source variation sources

| Source | Symptom or cause | How to control |
| --- | --- | --- |
| Gradle version | Gradle 8 and Gradle 9 have different defaults for archives | Use the Wrapper and pin the distribution |
| Gradle Wrapper integrity | Distribution or wrapper JAR was replaced | Verify ZIP SHA-256 and the Wrapper JAR |
| JDK vendor/version | Different compiler, bytecode, debug info, tools | Java toolchain; pin exact vendor/update when needed |
| JVM/compiler args | Different `-parameters`, `--release`, annotation processors | Define flags in build logic; review changes |
| Plugin versions | Dynamic plugins or changed logic | Pin versions; control plugin repositories |
| Direct/transitive dependencies | `1.+`/`latest.release`/version conflicts | Pin versions and use dependency locking |
| Changing artifact | `-SNAPSHOT` has the same version but changed bytes | Avoid changing deps for releases; integrity verification |
| Repositories | Different mirror order or metadata | Repository policy, filters, trusted sources |
| OS env/project properties | `APP_CHANNEL`, `releaseChannel`, `LANG`, `TZ` | Explicit Providers and task inputs |
| Wall-clock/randomness | `Instant.now()`/`UUID.randomUUID()` | Do not embed, or pass a fixed seed/timestamp |
| Directory traversal | `File.listFiles()` has an unstable order | Sort normalized paths |
| Filesystem metadata | File timestamps, Unix modes, symlinks | Reproducible archive settings |
| Paths | `/home/dev/...` differs from `C:\agent\...` | Avoid embedding absolute paths |
| Encoding/newlines | UTF-8 vs default charset, LF vs CRLF | Explicit UTF-8/LF and Git attributes |
| Network | API returns "latest" data each day | Snapshot/version/checksum the data |
| Generated code | Unpinned generator/schema/template version | Pin the generator and declare inputs |
| Untracked files | `.gitignore` does not stop Gradle from copying files | Clean checkout, source filters, input audit |
| Cache/hidden state | Cached output masks nondeterminism | Clean uncached verification build |

These risks **do not have the same severity** for every build. A Java-only project may not be affected by a native compiler, whereas a project packaging cross-OS executables can hardly require an identical binary file across Linux and Windows. Define the **target platform** before comparing hashes.

## 4. Pinning Gradle with the Wrapper

### 4.1. What does the Wrapper do?

The Gradle Wrapper consists of:

~~~text
project/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

It executes the Gradle version declared in `gradle-wrapper.properties`, instead of using an arbitrary version on `PATH`. For a repository that already has a Wrapper:

~~~bash
./gradlew --version
./gradlew clean build
~~~

Windows:

~~~bat
gradlew.bat --version
gradlew.bat clean build
~~~

If the repository **does not yet have a Wrapper**, you must use a pre-installed Gradle version to run `gradle wrapper` and commit the required files. Do not run `./gradlew` in a new project where the Wrapper has not been generated and treat "file not found" as a Java error.

### 4.2. distributionSha256Sum

`gradle/wrapper/gradle-wrapper.properties` contains `distributionUrl`. The Gradle Wrapper supports the `distributionSha256Sum` key to verify the Gradle distribution ZIP when it is downloaded.

Policy:

1. Specify a fixed Gradle version (e.g., a **specific** 9.x release, not a vague "latest").
2. Obtain the official checksum of that **exact** distribution ZIP.
3. Configure `distributionSha256Sum` with the **actual 64 hex characters**.
4. Commit the Wrapper files and review them on upgrades.
5. Verify the checksum of **`gradle-wrapper.jar` separately**; it is not automatically proven authentic merely by the distribution ZIP checksum.

Do not enter a fake SHA-256 just to "fill in the config"; the Wrapper will fail when the checksum does not match. See [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) and the official checksum list. If the distribution is already cached, understand that wrapper verification is primarily performed when downloading a new distribution.

### 4.3. The Wrapper does not pin everything

Using the Wrapper **does not automatically** choose the exact JDK, lock dependencies, check the SHA-256 of every library, fix environment variables, or prevent a custom task from reading the clock. It is only **one layer** of reproducibility.

## 5. Java toolchain and the actual JDK used

Kotlin DSL in `build.gradle.kts`:

~~~kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This pattern instructs Gradle to use a **Java 17 toolchain** for the appropriate Java tasks. If no suitable JDK is present and provisioning is not configured, the task may report an error.

### 5.1. Gradle JVM differs from the Java toolchain

- **Gradle JVM** is the JVM running the Gradle daemon/client.
- **Toolchain JVM** is the JDK used for `javac`/tests/`JavaExec` according to the task/plugin.

The two versions can differ if Gradle supports that arrangement. `java -version` in the terminal is not necessarily the compiler actually used by `compileJava`. Check `./gradlew --version`, the toolchain configuration, and the build logs.

### 5.2. Is pinning Java 17 major enough?

Not necessarily to produce **identical bytes** across all machines. You need to consider the exact vendor/update, compiler args, annotation processors, and tools outside the JDK. Java 17 from vendor A and Java 17 from vendor B are not a guarantee of producing identical classfile bytes in all situations.

If a release requires strict verification, record the exact toolchain distribution/CI image and compiler arguments, and test across environments. The Java 17 toolchain in this lab is a necessary level of control for learning, not a reproducibility certificate across all JDKs.

## 6. Locking dependency versions to prevent resolution drift

### 6.1. Dynamic and changing versions

Illustrative example:

~~~kotlin
dependencies {
    implementation("org.example:core:1.+")
}
~~~

`org.example:core` is only a hypothetical module used to explain the syntax; it does not exist in repositories by default. `1.+` is a **dynamic version**. Today `1.4` exists, tomorrow `1.5` exists, so the same source can resolve a new dependency.

A `-SNAPSHOT` or changing dependency can have the **same version** while its artifact bytes are republished. Locking a version does not prevent the contents of a changing artifact from changing.

Transitive dependencies, constraints, platforms, and repository metadata can also affect selected versions. Do not look only at the direct dependency line and conclude the entire graph is fixed.

### 6.2. Dependency locking in Gradle

Kotlin DSL:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Groovy DSL:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

This configuration enables locking for the project configurations that Gradle can resolve. Not every declarable bucket like `implementation` has its own lock state, and not every buildscript/plugin classpath is automatically locked.

Create/update lock state following a reviewed workflow:

~~~bash
./gradlew dependencies --write-locks
~~~

This command creates/writes lockfiles such as `gradle.lockfile` for the **configurations that were actually resolved**. In a multi-project build, running `dependencies` at the root **does not guarantee** that all subprojects have been resolved; you need to cover the important projects/configurations.

Data format inside a lockfile (illustrative excerpt, not real modules from the lab):

~~~text
org.example:core:1.2.3=compileClasspath,runtimeClasspath
org.example:helper:4.5.6=runtimeClasspath
empty=annotationProcessor
~~~

**Commit lockfiles** to VCS and review changes. Normal CI runs builds **without `--write-locks`** to detect resolution drift; only actively update locks when upgrading dependencies and after review.

### 6.3. Limitations of locking

Dependency locking primarily pins the selected **module versions**; it does not by itself:

- Verify the bytes of a JAR with the same version.
- Prevent `-SNAPSHOT` contents from changing.
- Pin plugins/buildscript classpaths without a separate policy.
- Pin Gradle/JDK/time/locale/environment.
- Prove that library source code is safe.
- Guarantee that a custom task's output is not nondeterministic.

**The question locking answers:** "Does the project resolve the same **versions** of the locked modules?"

## 7. Dependency verification: checking artifact bytes

Gradle supports configuration at:

~~~text
gradle/verification-metadata.xml
~~~

Reviewed verification metadata can check the SHA-256 of artifacts and metadata resolved by the Gradle dependency management engine; PGP signatures can verify the signer's identity when trusted public keys are configured properly.

### 7.1. Bootstrapping metadata

After identifying trusted dependency sources:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

Checksums with PGP can be requested when appropriate:

~~~bash
./gradlew --write-verification-metadata sha256,pgp help
~~~

Gradle may resolve/download many dependencies to gather metadata and create/update the file. **This is bootstrapping, not proof that the source is clean.** If the repository/cache was already compromised before bootstrapping, the recorded hash can still belong to a malicious artifact.

Safe workflow:

1. Review `gradle/verification-metadata.xml` and high-risk artifacts.
2. Cross-check checksums against official/trusted sources.
3. For PGP, select the right trusted keys; "has a signature" is not enough.
4. Commit the file and review diffs when updating dependencies.
5. Investigate `verification failed` instead of always updating the hash to make the build pass.
6. Do not ignore verification failures by disabling verification in release CI.

### 7.2. How do locking and verification differ?

| Mechanism | Purpose | Does not guarantee |
| --- | --- | --- |
| `gradle.lockfile` | Selected versions do not change unexpectedly | Artifacts with the same version have unchanged bytes |
| `verification-metadata.xml` | Verify checksums/PGP against trust metadata | Version resolution does not drift |
| Wrapper checksum | Gradle distribution ZIP was not altered during download | All plugins/JDK/artifacts are valid |
| Jar reproducibility settings | Order and timestamps of archive entries | Generated resources do not embed the clock |

A strong build typically uses **both locking and verification**, not one instead of the other. Dependency verification also does not automatically protect data that a custom task downloads using an arbitrary HTTP client. Gradle also has limitations with changing dependencies and artifacts built by the project itself.

## 8. Reproducible JAR/ZIP in Gradle

A JAR is a ZIP archive. Causes of hash changes despite identical Java code:

- Different ZIP entry timestamps.
- File entries added in a different order.
- Different permission metadata.
- `META-INF/MANIFEST.MF` embeds build time/hostname.
- Embedded resources/generated sources have changed bytes.
- Different compiler/JDK class output.

### 8.1. Default changes starting in Gradle 9

**Starting in Gradle 9.0.0**, `AbstractArchiveTask` tasks such as `Jar`, `Zip`, `War`, and `Ear` produce reproducible archives by default: deterministic entry order, normalized timestamps, and fixed file/directory permissions. On older Gradle versions, check the defaults and usually set the configuration explicitly.

Explicit Kotlin DSL:

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Groovy DSL:

~~~groovy
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

These options manage **packaging metadata/order**; they do not replace permission controls on older Gradle or fix a file with random content.

### 8.2. Even a JAR with fixed entry order can still differ

For example, a custom task generates:

~~~kotlin
// Anti-pattern: file contents change on every task invocation.
val buildTime = java.time.Instant.now().toString()
val generatedText = "build.time=" + buildTime
~~~

If this text is placed into the JAR, the JAR's bytes differ even with `isPreserveFileTimestamps=false`. The same happens when the manifest contains `Build-Time`, generated properties contain absolute paths or UUIDs, or classes generated by a processor are unstable.

**A reproducible artifact must have reproducible content for every entry**, not just a reproducible ZIP wrapper.

## 9. Controlling time and randomness

### 9.1. The clock is not a stable input

Sources of variation include `Instant.now()`, `System.currentTimeMillis()`, `LocalDateTime.now()`, `UUID.randomUUID()`, unfixed random seeds, and file creation/modification timestamps.

If a business requirement **must** include a build timestamp, treat it as a determined input:

- The release pipeline can pass `-PbuildEpochSeconds=...` fixed per release.
- A commit timestamp can be used if the rule is defined precisely and the commit is pinned.
- The `SOURCE_DATE_EPOCH` convention is useful if tools/plugins support it; otherwise, build logic must **explicitly read and use** it. Do not assume Gradle automatically applies this variable to every task.

When the timestamp input actually differs, a different output is **correct by definition** — reproducibility does not require that "two different inputs must produce the same output."

### 9.2. Randomness when truly needed

Generators should accept an explicit seed and declare it with `@Input`. Avoid using the default `new Random()` or random UUIDs as data inside an artifact. If an ID must be generated once per release, store that ID as a reviewed input rather than regenerating it on every build.

## 10. Environment, locale, timezone, encoding, and newlines

### 10.1. Reading sources with the right API

~~~kotlin
val channel = providers.gradleProperty("releaseChannel")
    .orElse("stable")

val label = providers.environmentVariable("BUILD_LABEL")
    .orElse("local")

val systemMode = providers.systemProperty("demo.mode")
    .orElse("default")
~~~

- `gradleProperty("releaseChannel")` looks up a Gradle project property, e.g., `-PreleaseChannel=preview` or `gradle.properties`.
- `environmentVariable("BUILD_LABEL")` looks up an OS environment variable of the Gradle process; it does not automatically parse `.env`.
- `systemProperty("demo.mode")` reads a JVM system property, distinct from the other two namespaces.

They return `Provider<String>`. If a task uses them to generate output, wire the `Provider` into a typed `Property<String>` annotated with `@Input` instead of calling `get()` early and implicitly capturing the value in `doLast`.

### 10.2. Timezone/locale

A plugin/generator formatting `LocalDateTime.now()` or numbers/dates using the default `Locale` can produce different output. Deliberate choices:

- UTC if a timezone-independent formatted timestamp is needed.
- `Locale.ROOT`/`Locale.US` when serializing data in a fixed format.
- Fixed timestamp from input, **not** the current wall-clock.
- Do not let user-locale messages/currency formatting leak into release artifacts unless it is an intended feature.

### 10.3. Encoding and newlines

~~~kotlin
target.writeText("release.channel=" + channel.get() + "\n", Charsets.UTF_8)
~~~

`Charsets.UTF_8` and `\n` make text bytes explicit. With Java `Properties.load(InputStream)`, properties follow Java format rules; use ASCII for keys/values in examples or proper escaping/encoding if complex Unicode is present.

Line endings can be managed in Git, for example with `.gitattributes`:

~~~gitattributes
*.java text eol=lf
*.kts text eol=lf
*.properties text eol=lf
*.md text eol=lf
~~~

This is an example policy for the corresponding file types, not mandatory if a project has special requirements. Do not accidentally subject binary files to text rules. If CI and a developer's machine check out different bytes, hashes can differ because the file contents themselves actually differ.

## 11. Inputs Gradle cannot guess on its own

Gradle determines up-to-date/cache status based on **declared inputs/outputs**. If a task directly reads `BUILD_LABEL`, an undeclared local file, or a REST API and then generates output, the cache key may not reflect that data.

### 11.1. Wrong: declaring output while omitting input

~~~kotlin
tasks.register("badInfo") {
    val output = layout.buildDirectory.file("generated/bad.txt")
    outputs.file(output)

    doLast {
        val file = output.get().asFile
        file.parentFile.mkdirs()
        file.writeText(System.getenv("BUILD_LABEL") ?: "local")
    }
}
~~~

This is an **illustrative anti-pattern**, not to be copied into production. The task output depends on an OS env var without declaring the env value as an input. Gradle may skip the task because it judges no input has changed, or direct access in the task action can cause Configuration Cache issues.

### 11.2. Right: custom typed task with @Input and @OutputFile

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class LabelTask : DefaultTask() {
    @get:Input
    abstract val label: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun writeLabel() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("label=" + label.get() + "\n", Charsets.UTF_8)
    }
}

tasks.register<LabelTask>("generateLabel") {
    label.set(
        providers.environmentVariable("BUILD_LABEL").orElse("local")
    )
    outputFile.set(layout.buildDirectory.file("generated/label.txt"))
}
~~~

**Good points:**

1. `ProviderFactory` identifies the env source.
2. `label` is an explicitly declared task input.
3. The output path is declared, and Gradle tracks it.
4. `@TaskAction` only reads values from task properties, without relying directly on the `Project` API.
5. The text file has stable encoding/newlines.

This snippet is a **build script configuration fragment**, not a standalone Java program. When designing a cacheable task, you must also ensure the task implementation is deterministic and all inputs are complete; merely adding `@Input` does not automatically make every task cache-safe.

## 12. Complete Java 17 project: creating a JAR with deterministic output

The following lab runs in a new Gradle Kotlin DSL project with JDK 17 and a compatible Gradle version. It **has no external module dependencies**, so verification mainly focuses on the Java toolchain, task inputs, generated resources, and archive settings. Later, locking/verification can be extended for projects using external libraries.

### 12.1. Directory tree

~~~text
reproducible-jar-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

### 12.2. settings.gradle.kts

~~~kotlin
rootProject.name = "reproducible-jar-lab"
~~~

### 12.3. Complete build.gradle.kts

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.bundling.Jar
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    id("java")
}

group = "demo"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

// Stabilize archive metadata and entry order.
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

// Task generating a resource from a determined input, without reading the current time.
abstract class GenerateBuildInfo : DefaultTask() {
    @get:Input
    abstract val releaseChannel: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(
            "release.channel=" + releaseChannel.get() + "\n",
            Charsets.UTF_8
        )
    }
}

val buildInfo = tasks.register<GenerateBuildInfo>("generateBuildInfo") {
    releaseChannel.set(
        providers.gradleProperty("releaseChannel").orElse("stable")
    )
    outputFile.set(
        layout.buildDirectory.file("generated/build-info/build-info.properties")
    )
}

// Wire the generator task output into processResources.
tasks.named<ProcessResources>("processResources") {
    from(buildInfo)
}

tasks.named<Jar>("jar") {
    manifest {
        attributes["Main-Class"] = "demo.Main"
    }
}
~~~

**Flow explanation:**

~~~text
Gradle property releaseChannel (default stable)
                 |
                 v
GenerateBuildInfo: @Input -> @OutputFile
                 |
                 v
build/generated/build-info/build-info.properties
                 |
                 v
processResources -> classes -> jar
                 |
                 v
build/libs/reproducible-jar-lab-1.0.0.jar
~~~

- `id("java")` creates the Java/`processResources`/`jar` tasks.
- The Java toolchain requires JDK 17.
- `AbstractArchiveTask` sets deterministic entry ordering and timestamps.
- `GenerateBuildInfo` declares the `releaseChannel` input and output file.
- `providers.gradleProperty("releaseChannel").orElse("stable")` provides a stable default value.
- `from(buildInfo)` uses the task provider as a source; Gradle recognizes the output file and the dependency between the generator and `processResources`.
- `manifest["Main-Class"]` fixes the JAR entry point; it does not embed timestamp/user/host.
- `processResources` places the resource on the runtime classpath, so the Java class can read it when running the JAR.

Note: **do not** add code that reads `Instant.now()` or `System.getenv(...)` directly into the generator without declaring its input. Also, `mavenCentral()` is not needed for this example because there are no external library dependencies.

### 12.4. Main.java runnable with Java 17

Create `src/main/java/demo/Main.java`:

~~~java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                 Main.class.getResourceAsStream("/build-info.properties")) {
            if (input == null) {
                throw new IOException("Missing build-info.properties");
            }
            properties.load(input);
        }

        System.out.println("Hello reproducible build");
        System.out.println("channel=" +
                properties.getProperty("release.channel"));
    }
}
~~~

The Java code is valid with JDK 17. `getResourceAsStream` reads the resource from the root of the runtime classpath, rather than reading any temporary file on the developer's machine. If the resource is missing, the program reports a clear error instead of printing `channel=null` and giving the impression the build succeeded.

### 12.5. Running on an installed Gradle

From the `reproducible-jar-lab` directory:

~~~bash
gradle clean jar
java -jar build/libs/reproducible-jar-lab-1.0.0.jar
~~~

**Exact stdout of the Java program**, when no `releaseChannel` project property overrides it:

~~~text
Hello reproducible build
channel=stable
~~~

Do not predict the entire `gradle clean jar` log: task statuses and warnings depend on the Gradle version and environment. The expected JAR path is based on the declared `rootProject.name` and `version`.

If the repository already has a Wrapper, use `./gradlew clean jar` on Linux/macOS or `gradlew.bat clean jar` on Windows. In a new project **without a Wrapper yet**, use a compatible installed Gradle and generate a dedicated Wrapper when needed.

### 12.6. Checking the SHA-256 of two clean builds

Linux:

~~~bash
gradle --no-build-cache clean jar
sha256sum build/libs/reproducible-jar-lab-1.0.0.jar

gradle --no-build-cache clean jar
sha256sum build/libs/reproducible-jar-lab-1.0.0.jar
~~~

macOS:

~~~bash
gradle --no-build-cache clean jar
shasum -a 256 build/libs/reproducible-jar-lab-1.0.0.jar

gradle --no-build-cache clean jar
shasum -a 256 build/libs/reproducible-jar-lab-1.0.0.jar
~~~

Windows PowerShell:

~~~powershell
gradle --no-build-cache clean jar
(Get-FileHash .\build\libs\reproducible-jar-lab-1.0.0.jar -Algorithm SHA256).Hash

gradle --no-build-cache clean jar
(Get-FileHash .\build\libs\reproducible-jar-lab-1.0.0.jar -Algorithm SHA256).Hash
~~~

**Result to verify:** The two SHA-256 values **should match** if the input contents, JDK compiler, Gradle, and archive behavior do not change. Do not provide a fake hash as "expected stdout": byte-level hashes must be computed on the actual artifact.

Why `--no-build-cache` and `clean`?

- `clean` forces the build to recreate outputs in the build directory.
- `--no-build-cache` avoids pulling an old task output from the build cache and declaring "reproducible" when the task never re-ran.
- Testing in the same folder only verifies **repeatability**; afterwards, compare two checkouts at different paths or independent CI runners to uncover hidden inputs.

### 12.7. Intentionally changing an input

Run:

~~~bash
gradle --no-build-cache clean jar -PreleaseChannel=preview
java -jar build/libs/reproducible-jar-lab-1.0.0.jar
~~~

Java stdout:

~~~text
Hello reproducible build
channel=preview
~~~

The resource value changed from `stable` to `preview`. Because the input **differs**, a different JAR hash is expected and **is not** a reproducibility failure. Repeating with the same `-PreleaseChannel=preview` under equivalent conditions should reproduce the artifact.

### 12.8. Inspecting archive contents

~~~bash
jar --list --file build/libs/reproducible-jar-lab-1.0.0.jar
~~~

Entries to look for:

~~~text
META-INF/MANIFEST.MF
demo/Main.class
build-info.properties
~~~

The archive may also contain directory entries such as `META-INF/`, `demo/`; **the excerpt above is not the complete output** of `jar --list`. To compare two JARs with different hashes, inspect each entry and its metadata rather than just counting files.

Inspect the generated resource:

~~~bash
cat build/generated/build-info/build-info.properties
~~~

With the default input, stdout:

~~~text
release.channel=stable
~~~

On Windows PowerShell, you can substitute `Get-Content .\build\generated\build-info\build-info.properties`.

### 12.9. Checking Java directly with javac/java

The Java source uses a resource, so when running **without Gradle**, you need to create that resource on the classpath yourself.

Linux/macOS:

~~~bash
mkdir -p out
javac -d out src/main/java/demo/Main.java
printf 'release.channel=stable\n' > out/build-info.properties
java -cp out demo.Main
~~~

Exact stdout:

~~~text
Hello reproducible build
channel=stable
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -d out src\main\java\demo\Main.java
Set-Content -Path out\build-info.properties -Value "release.channel=stable" -Encoding Ascii
java -cp out demo.Main
~~~

The stdout is the same as above. These `javac`/`java` commands only check the Java code/resource; **they do not check Gradle Kotlin DSL, the dependency graph, or JAR reproducibility**. Use Gradle `jar` and hashes to verify those.

### 12.10. Two independent checkouts

To test reproducibility more strictly:

1. Commit build scripts, Java source, settings, and Wrapper files.
2. Check out the same commit into two different directories or two CI agents.
3. Use the same Gradle distribution, Java compiler/toolchain, `releaseChannel` project property, and required environment.
4. Run a clean build **without build cache** in each workspace.
5. Take the SHA-256 of the two resulting JARs.
6. If they differ, compare the contents/metadata of each entry.
7. Record exact Gradle/JDK/OS/tool versions, not just the Git SHA.
8. Once fixed, add a CI regression step to detect recurring nondeterminism.

Do not compare a Linux-target binary with a Windows-target binary and conclude the build is broken solely because the hashes differ. Define the target when comparing.

## 13. Sources of nondeterminism in generators and the filesystem

### 13.1. File listing order

Java `File.listFiles()` does not guarantee a stable return order across all filesystems. A generator using that traversal order to write JSON/indexes can produce different bytes.

Non-standalone illustrative snippet:

~~~java
File[] children = directory.listFiles();
if (children != null) {
    Arrays.sort(children, Comparator.comparing(File::getName));
    for (File child : children) {
        // Serialize in the sorted order.
    }
}
~~~

This snippet assumes a `directory` variable and imports `java.io.File`, `java.util.Arrays`, `java.util.Comparator`. With multiple subdirectories or Unicode/case differences, sorting by **normalized relative path** is needed for greater stability.

### 13.2. Absolute paths and checkout location

For example, a developer builds at:

~~~text
/home/dev/work/app
~~~

while CI builds at:

~~~text
/workspace/runner/job-123/app
~~~

If a generated file contains an absolute path, the two artifacts differ in bytes despite having the same Git commit. Do not embed workspace paths into manifests, source maps, or generated text **unless it is an intentional business input**. For task fingerprints and a relocatable build cache, Gradle has its own path sensitivity/normalization; you should not manually grab an absolute path value just to inject it into output.

### 13.3. Case-sensitive filesystems and executable permissions

`Config.json` and `config.json` can coexist on a case-sensitive filesystem but conflict in another environment. Native packaging, executable scripts, symlinks, and Unix file permissions can also alter an artifact. Gradle 9 normalizes permissions of archive tasks by default, but that **does not** mean every plugin/native archive is byte-for-byte identical across all OSes.

### 13.4. Data from the network

A codegen task calling `https://api.example.test/schema/latest` may receive a different schema between two builds. This is a **hypothetical URL for illustration**, not an endpoint to access. Improvements:

- Pin the schema version or snapshot the schema into the repository.
- Store checksums and verify input artifacts.
- Pin the code generator version.
- Declare schema/template/generator options as inputs.
- Do not silently fetch "latest" during releases.
- Avoid pulling secrets or sensitive data into published artifacts.

### 13.5. Git-ignored files can still have an effect

`.gitignore` does not stop Gradle from scanning files during `Copy`/`processResources`. An uncommitted `local.properties` lying in `src/main/resources` can still be packaged into the JAR on a developer's machine, while clean CI lacks it. Check source filters and build in a clean checkout; do not put secrets in resource JARs.

## 14. Build cache and Configuration Cache do not replace reproducibility

| Mechanism | Effect | Does not guarantee |
| --- | --- | --- |
| Up-to-date checks | Task is skipped when relevant input/output fingerprints are unchanged | A real rebuild produces identical bytes |
| Build Cache | Retrieves task outputs with a matching cache key | Task implementation is not nondeterministic |
| Configuration Cache | Reuses configuration/task graph results | Deterministic Java/resource output |
| Dependency Locking | Pins selected module versions | Unchanged artifact bytes/timestamps/toolchain |
| Dependency Verification | Checks expected hash/signature for eligible artifacts | Correct source/generator/time/env |
| Reproducible archives | Controls archive order/timestamps/metadata | Each entry's contents are not randomly generated |

### 14.1. Caches can mask bugs

If a task generates a file with `Instant.now()` yet Gradle reports `FROM-CACHE`, the output is retrieved from an earlier run. Two hashes can match even though the task produces two different values when actually executed. That is why reproducibility tests require `--no-build-cache` alongside a clean rebuild.

### 14.2. Configuration Cache and environment

Gradle can track environment/system properties read during configuration as configuration inputs. However, a task that only uses them at execution time without declaring `@Input` still risks incorrect results or caching behavior. Use `providers.environmentVariable(...)` and `Property<T>` to wire inputs into tasks.

### 14.3. Should caching be disabled across all of CI?

No. With properly declared tasks, caching speeds up builds without sacrificing correctness. Organize a daily pipeline using caches, plus an **independent rebuild** job for releases or periodic checks. Do not wipe every Gradle User Home every time just to "feel clean"; control inputs and verify new artifacts.

## 15. Repositories, plugins, and artifact sources

### 15.1. Repository metadata can change

The same `group:name:version` can be returned from different repositories. If they have inconsistent metadata or artifact bytes, the classpath can vary with repository order/cache/network. When designing releases:

- Only use trusted repositories/mirrors.
- Configure repository content filters or exclusive content for namespaces when needed.
- Review `pluginManagement` and `dependencyResolutionManagement` in settings.
- Pin plugin versions.
- Pin/lock module versions with the right scope.
- Use dependency verification to check bytes.
- Do not treat `mavenLocal()` as a consistent trusted source in CI/releases; artifacts there vary by machine.

### 15.2. Plugins and build logic are inputs too

Even if Java source is unchanged, a new plugin version can change tasks, compiler flags, generated files, ordering, or defaults. `buildSrc`, convention plugins, and included builds are build logic that require version control and inspection. Dependency locking on project configurations does not automatically lock all plugin management/buildscript classpaths.

### 15.3. Changing dependencies

A `-SNAPSHOT` artifact or a dependency marked changing can be republished under the **same coordinates**. Locking the selected version is not enough; integrity checks for changing artifacts also have limitations. Releases should prefer immutable versions and repository policies that allow tracing bytes.

### 15.4. Dependency verification differs from security scanning

A matching checksum proves downloaded bytes match a trusted value, not that the dependency has no CVEs or malicious code. Artifact integrity, provenance, vulnerability scanning, license review, and reproducible build checking should be separated into complementary steps.

## 16. CI workflow for release reproducibility

### 16.1. Standard build pipeline

1. Check out the exact commit and submodules.
2. Verify Wrapper/distribution checksums.
3. Use the JDK toolchain per policy.
4. Use committed lockfiles and verification metadata.
5. Run `./gradlew build` with appropriate caching for speed.
6. Run tests and save artifacts.
7. Record a separate release manifest/provenance: commit, JDK, Gradle, artifact SHA.

### 16.2. Independent verification job

1. Use the same commit + target + values of build properties/env that actually affect output.
2. Take two clean workspaces; do not copy `build/` from a previous workspace.
3. Build in each workspace with `--no-build-cache`.
4. Compute the SHA-256 of the **same artifact type**.
5. Compare hashes.
6. If they differ, diff the archives and find the entry causing the mismatch.
7. Only fix the source of variation after identifying evidence.
8. When hashes match, pair with tests/security checks; matching hashes do not substitute for quality.

### 16.3. Analyzing a mismatch

~~~bash
jar --list --file first.jar
jar --list --file second.jar
sha256sum first.jar second.jar
~~~

`jar --list` **does not compare entry bytes**; it only gives a listing to start from. You can extract both JARs into two separate folders, hash each entry, or use an archive diff tool.

| Difference location | Investigation direction |
| --- | --- |
| ZIP metadata only | Timestamps, permissions, entry order, plugin/archive defaults |
| `META-INF/MANIFEST.MF` | Build time, version, commit metadata, username/host |
| `build-info.properties` | Gradle property, env var, newline/encoding |
| `.class` | JDK/compiler/update, codegen, annotation processor, flags |
| Added/missing files | Untracked resources, include/exclude patterns, task outputs |
| Dependency JAR | Repositories, version resolution, lock/verification |
| Generated index/JSON | Filesystem ordering, map iteration, serializer, locale |

If outputs differ between two OSes, also compare file modes, paths, line endings, and platform-specific tasks.

### 16.4. Provenance should be separated from artifact bytes when possible

Runner ID, build URL, current time, and absolute workspace path are very useful for traceability, but if embedded into the JAR, two independent builds will have different bytes. Provenance information can be placed in an **external artifact/attestation** outside the JAR, while the JAR only contains determined inputs. The commit SHA can be a valid input if pinned and handled consistently.

## 17. Common mistakes and how to fix them

### Mistake 1. Using locally installed Gradle instead of the Wrapper

Machine A and CI have different Gradle versions, especially differing archive defaults in Gradle 9.

**Fix:** Pin the Wrapper and check distribution/JAR integrity.

### Mistake 2. Using "Java 17" without checking the actual compiler

`java -version` can differ from the toolchain used by `compileJava`.

**Fix:** Inspect the Gradle toolchain configuration, the JVM running Gradle, JDK vendor/update, and compiler flags.

### Mistake 3. Dynamic versions or changing modules

`1.+`, `latest.release`, `-SNAPSHOT` change according to the repository.

**Fix:** Pin versions, lock the dependency graph, and avoid changing versions for releases.

### Mistake 4. Assuming gradle.lockfile guarantees JAR bytes

A lockfile only stores selected versions.

**Fix:** Review `verification-metadata.xml`, artifact SHA-256/PGP, and repository policy.

### Mistake 5. Bootstrapping verification metadata without review

An untrusted artifact gets its hash recorded as the expected value.

**Fix:** Cross-check trusted sources and code-review all metadata changes.

### Mistake 6. Embedding a timestamp in MANIFEST.MF

Archive entries are deterministic, yet manifest contents differ.

**Fix:** Remove the time field or use a pinned timestamp input.

### Mistake 7. Generated resources containing hostname/absolute path

Two workspaces have different locations, so JAR SHAs differ.

**Fix:** Avoid embedding data that is not part of release semantics.

### Mistake 8. Using default charset/timezone

Text resources and formatted dates differ by OS/locale.

**Fix:** Explicit UTF-8/LF/UTC and a stable locale when serializing.

### Mistake 9. Unsorted File.listFiles()

Generated file order differs across machines.

**Fix:** Sort by normalized relative path rather than relying on filesystem traversal order.

### Mistake 10. Using cache as a test

`FROM-CACHE` returns old output without re-executing the task.

**Fix:** Independent clean rebuild and `--no-build-cache`.

### Mistake 11. Not declaring an env var as a task input

The task uses `BUILD_LABEL`, yet Gradle does not know it affects output.

**Fix:** `@Input Property<String>` wired from `providers.environmentVariable(...)`.

### Mistake 12. Assuming SOURCE_DATE_EPOCH applies automatically

A custom task still uses `Instant.now()`.

**Fix:** Confirm support or read `SOURCE_DATE_EPOCH` as an explicit input and use it when generating data.

### Mistake 13. Build reading untracked/ignored files

Developer machine has `local.properties`; CI does not.

**Fix:** Clean checkout, explicit resource sources, and do not package credentials into artifacts.

### Mistake 14. CI running --write-locks on every run

Dependency drift is overwritten instead of detected.

**Fix:** Only update locks via reviewed changes; CI normally uses the committed lock state.

### Mistake 15. Comparing binaries of different targets

Linux/Windows native artifacts differ even with identical source.

**Fix:** Select the corresponding target platform before comparing hashes; Java-only JARs still require checking JDK/archive/inputs.

### Mistake 16. Nondeterministic generator reading latest API

Schema/assets update outside of Git.

**Fix:** Pin generator and schema, store checksums/snapshots, and declare the input file.

### Mistake 17. Testing twice only in the same workspace

Fails to catch absolute paths/hostnames varying by checkout.

**Fix:** Compare two independent workspaces/agents with the same input spec.

### Mistake 18. Seeing two JARs with the same hash and concluding the code is safe

Reproducibility does not equal correctness or supply-chain trust.

**Fix:** Still run tests, review dependencies, and verify integrity/security and provenance.

## 18. Practice exercises with answers

### Exercise 1. Distinguishing correct and reproducible

Two JARs run identically yet have different ZIP timestamps. Are they byte-for-byte reproducible?

**Answer:** No. They may be functionally equivalent, but their SHA-256 hashes differ; archive metadata must be normalized.

### Exercise 2. Changing an input properly

The lab runs once with `releaseChannel=stable` and a second time with `-PreleaseChannel=preview`. Does a different hash prove a bug?

**Answer:** No. An input actually changed, so the generated resource validly changed bytes. Compare hashes with the **same input values**.

### Exercise 3. Locking and verification

The module version stays the same, yet the artifact's bytes were replaced. Which mechanism matters?

**Answer:** Dependency verification SHA-256/PGP against trusted metadata; locking only helps preserve the selected version.

### Exercise 4. Identical hash due to cache

On the second run, Gradle reports `FROM-CACHE` and the SHA matches. Is that sufficient proof?

**Answer:** No. The task did not re-run. Use clean `--no-build-cache` and compare bytes.

### Exercise 5. Using the clock in a task

A task generates `build-info.properties` containing `Instant.now()`. Archive flags are normalized. Will the SHA be stable?

**Answer:** No, if file contents differ across runs. You must remove or pin the timestamp input.

### Exercise 6. Different JDK vendors

Both run Java 17 but from different vendors/updates. Can identical hashes be guaranteed?

**Answer:** No general guarantee. Pin the specific toolchain and test at the byte level; plugins/processors/compiler flags also need checking.

### Exercise 7. Env var affecting output

A task creates a file from `BUILD_LABEL`. What is the right way to declare it?

**Answer:** `providers.environmentVariable("BUILD_LABEL")` wired into an `@Input Property<String>`, with output as `@OutputFile`. Do not just call `System.getenv` inside `doLast`.

### Exercise 8. Dynamic version

`implementation("x:y:1.+")` builds with 1.4 today and 1.5 tomorrow. What should be done?

**Answer:** Pin versions/lock the selected graph; for releases, control dependency artifact integrity and repository metadata.

### Exercise 9. Wrapper integrity

Does `distributionSha256Sum` protect `gradle-wrapper.jar` itself?

**Answer:** No. Verify the Wrapper JAR separately with official checksums or a CI validation workflow; the distribution ZIP checksum protects a different target.

### Exercise 10. Output of the lab project

What will running `java -jar build/libs/reproducible-jar-lab-1.0.0.jar` after a default build print?

**Answer:**

~~~text
Hello reproducible build
channel=stable
~~~

When built with `-PreleaseChannel=preview`:

~~~text
Hello reproducible build
channel=preview
~~~

### Exercise 11. Stronger test

Two builds in the same folder yield matching hashes. What is the next verification step?

**Answer:** Two independent checkouts/agents with the same commit and controlled Gradle/JDK/dependency/property inputs, clean uncached builds, comparing the SHA of the same artifact.

### Exercise 12. Ignored file copied anyway

Locally there is `src/main/resources/secrets.properties` listed in `.gitignore`, which CI lacks. Why do the JARs differ?

**Answer:** Git ignore does not stop Gradle from copying files. Exclude secrets from resources, check source filters/clean checkouts, and do not package credentials.

## 19. Release adoption checklist

| Item | Controlled when... |
| --- | --- |
| Source | Commit, submodules, generated inputs, and untracked files are clear |
| Gradle | Wrapper pins version; distribution and Wrapper JAR are verified |
| Toolchain | JDK 17/target, vendor/update/flags have a policy |
| Plugins | Versions pinned; plugin repositories trusted |
| Dependencies | Versions locked; no unintended changing/dynamic versions |
| Integrity | Verification metadata reviewed and committed |
| Repositories | No mirror/metadata ambiguity |
| Environment | Every env/project property affecting output is declared as an input |
| Time/randomness | No free clock/UUID reads, or fixed seed/timestamp |
| Locale/encoding | Text serializer and newline/charset normalized |
| Filesystem | File traversal order, modes, and paths normalized |
| Archive | Reproducible entry order/timestamps/metadata |
| Generated files | Generator version/schema/templates pinned |
| Build test | Two clean uncached builds compared by SHA-256 |
| Functional test | Java/unit/integration tests still must pass |
| Security | Checksums, provenance, review, and no embedded secrets |

**Conclusion:** **A reproducible build must identify and control every source affecting the output**, not just the Java source. In Gradle, combine the Wrapper, Java toolchain, dependency locking, dependency verification, reproducible archives, proper `@Input`/`@OutputFile`, and CI clean-build hash comparisons. If artifact bytes change, trace the **input that varied** rather than assuming Gradle is "unstable."

## 20. Official documentation

- [Gradle — Working with Files (Reproducible archives)](https://docs.gradle.org/current/userguide/working_with_files.html) — archive order, timestamps, permissions; Gradle 9 defaults.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — `lockAllConfigurations`, `--write-locks`, and lock state.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — SHA-256, PGP, and `verification-metadata.xml`.
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — version pinning, distribution SHA-256, and Wrapper JAR verification.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html) — inputs, outputs, and up-to-date behavior.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — task cache keys and output reuse.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — reusing task configuration, not a reproducibility guarantee.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html) — environment/project/system properties.
- [Gradle — Upgrading to Gradle 9](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html) — archive tasks reproducible by default.
- [Reproducible Builds](https://reproducible-builds.org/) — principles of byte-for-byte reproducibility.
