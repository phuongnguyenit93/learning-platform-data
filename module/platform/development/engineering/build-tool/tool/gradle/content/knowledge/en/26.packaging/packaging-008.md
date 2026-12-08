# Verifying Built Artifacts Before Release in Gradle

## 1. The Problem: A Successful Build Does Not Mean the Artifact Is Ready to Release

You run `gradle build` and see `BUILD SUCCESSFUL`, yet when you upload the JAR to a repository or copy it into a container, the application refuses to start. Common causes include:

- The uploaded file is a stale `build/libs/app-old.jar` rather than the newly built JAR.
- The manifest lacks `Main-Class` or points to the wrong class.
- The main class is present, yet a critical `release.properties`, template, or resource was excluded from the JAR.
- Bytecode was compiled for Java 21 while customers run only Java 17.
- A **thin JAR** runs fine with `gradle run` yet fails standalone via `java -jar` due to missing runtime dependencies.
- The ZIP/JAR contains duplicate entries, secret files, wrong version metadata, unsafe entry paths, or was altered after verification.
- Maven POM, Gradle Module Metadata, sources/Javadoc artifacts, license/`NOTICE` files, or release signatures are missing.
- The JAR embeds timestamps or volatile environment data, making SHA-256 hashes differ across builds.

**Pre-release artifact verification** means inspecting **the exact file that end users download or deployment pipelines consume**, after packaging and before publishing/deploying. It is a **release quality gate**, not just a suite of unit tests.

This lesson belongs to the **Packaging** topic of the **Build Tool Gradle** module. It focuses on Java JARs, ZIPs/distributions, Gradle task wiring, inspecting structure/contents/metadata, smoke tests, checksums, and automating release quality.

After this lesson, you will be able to:

1. Locate the exact artifact via `Jar.archiveFile`/task outputs instead of guessing filenames.
2. List archive entries and inspect manifests and resources using JDK/ZIP tools.
3. Verify class names, Java bytecode versions, and Java 17 runtime compatibility.
4. Distinguish thin JARs, fat JARs, Spring Boot executable JARs, WARs, and application distributions.
5. Verify runtime dependencies, metadata, licenses, secrets, and execution in the target environment.
6. Write a custom Gradle `verifyReleaseJar` task with `@InputFile`/`@Input` and wire it into `check`.
7. Create a runnable Java 17 project and run a smoke test against the JAR itself.
8. Compute SHA-256 hashes, compare two clean builds, and verify checksums before and after upload.
9. Inspect Maven publication POM/Gradle Module Metadata and sign artifacts when policy requires.
10. Design CI gates to block uploads whenever an artifact fails requirements.

## 2. What Makes an Artifact Valid?

Independent verification dimensions:

| Dimension | Question to answer |
| --- | --- |
| **Right identity** | Right project, version, classifier, extension, commit, target platform, and repository? |
| **Valid format** | Is the JAR/ZIP/WAR/TAR readable, uncorrupted, and free of dangerous entry paths? |
| **Complete contents** | Are required classes, resources, manifest, scripts, and dependencies included? |
| **Compatibility** | Do bytecode, public APIs, and dependencies match the target JVM/container/consumers? |
| **Actual behavior** | Does the artifact run / get consumed cleanly in the target environment? |
| **Integrity** | Do bytes match the verified hash and remain unchanged through upload? |
| **Reproducibility** | Do identical inputs yield a byte-for-byte equivalent artifact? |
| **Release policy** | Do licenses, `NOTICE`, SBOM, signatures, provenance, and security scans pass? |

**No single check replaces all dimensions above.** `jar --list` proves the archive is somewhat readable without proving the app runs. A matching SHA-256 proves bytes match a reference value without proving the software has no vulnerabilities.

### 2.1. Output Types by Plugin

| Artifact | Plugin / task | What to verify |
| --- | --- | --- |
| Java library JAR | `java-library`/`java` → `jar` | API classes, resources, Java target, dependency metadata |
| Executable JAR | `application` + manifest on `jar` | `Main-Class`, classes, resources, `java -jar` smoke test |
| Application distribution | `application` → `installDist`, `distZip` | Startup scripts, `lib/`, and runtime deps |
| WAR | `war` → `war` | `WEB-INF/classes`, `WEB-INF/lib`, servlet container |
| Fat/uber JAR | Shadow or other plugin → `shadowJar` | Merged classes/resources, service files, conflicts/relocations |
| Spring Boot JAR | Spring Boot plugin → `bootJar` | `BOOT-INF/classes`, `BOOT-INF/lib`, launcher, smoke test |
| Sources/Javadoc JAR | `withSourcesJar()`, `withJavadocJar()` | Sources/docs, classifier, and publication policy |
| Maven publication | `maven-publish` | POM, Gradle Module Metadata, coordinates, and published artifacts |
| Signed artifacts | Signing/CI | Signatures over exact bytes, trusted identity/key |

A library lacking `Main-Class` is completely valid when meant for consumers importing its API. Conversely, a JAR intended to run via `java -jar` without an entry point must be blocked.

## 3. Selecting the Exact Artifact from Gradle Task Outputs

### 3.1. JAR Names Typically Include Versions

Normally the Java plugin places `jar` output under `build/libs`. The filename derives from `archiveBaseName`, `archiveVersion`, `archiveClassifier`, and `archiveExtension`:

~~~text
build/libs/release-artifact-lab-1.0.0.jar
~~~

This is an example, not a fixed path for every build. When teams change versions/classifiers or use `shadowJar`/`bootJar`, hardcoding `build/libs/app.jar` easily inspects the wrong file.

In Kotlin DSL:

~~~kotlin
val jarProducer = tasks.named<Jar>("jar")
val actualJar = jarProducer.flatMap { it.archiveFile }
~~~

`archiveFile` is a `Provider<RegularFile>` pointing to the producer task's output. When wired to an `@InputFile` property on a verification task, Gradle also infers the task dependency. This is how you **verify the exact output** instead of guessing filenames.

### 3.2. Selecting the Right Project in a Multi-Project Build

~~~bash
./gradlew :library:jar
./gradlew :app:distZip
./gradlew :library:tasks --all
~~~

`:library:jar` and `:app:jar` are two distinct outputs. If a publication uses `shadowJar`, verifying the default `jar` may be **unrelated** to the uploaded file. Always inspect the actual plugin and publication artifacts.

### 3.3. Reading the Task Model, Not Guessing

Example snippet declaring a dependency on the JAR producer:

~~~kotlin
val jarTask = tasks.named<Jar>("jar")

tasks.register("explainArtifact") {
    val output = jarTask.flatMap { it.archiveFile }
    inputs.file(output)
    doLast {
        println("Archive: " + output.get().asFile.absolutePath)
    }
}
~~~

This is a fragment requiring a project with the Java plugin creating `jar`. It only prints the path without validating the entire artifact. For a quality gate, use the typed `VerifyReleaseJar` task in section 10 so invalid archives actually fail the build.

**Note:** a `Provider` knows the output path during configuration; **it does not prove the file already exists**. You must run the producer task or wire the input task dependency before inspecting.

## 4. Inspecting Archives with JDK/ZIP Tools

### 4.1. `jar --list` or `jar tf`

~~~bash
jar --list --file build/libs/release-artifact-lab-1.0.0.jar
~~~

Short form:

~~~bash
jar tf build/libs/release-artifact-lab-1.0.0.jar
~~~

For the Java 17 example later in this lesson, the key entries are:

~~~text
META-INF/MANIFEST.MF
demo/release/Main.class
release.properties
~~~

Directory entries like `META-INF/` and `demo/` may also appear. Output order/formatting varies by JDK/Gradle; those three entries are **what to look for**, not a fixed full stdout listing.

### 4.2. Verifying the Exact Package Path

Source:

~~~java
package demo.release;

public final class Main {
    public static void main(String[] args) {
        System.out.println("running");
    }
}
~~~

The compiled class must have the entry path:

~~~text
demo/release/Main.class
~~~

If the manifest declares `Main-Class: demo.release.Main` while the archive holds only `Main.class` at the root, the JVM will fail to find the class. Java package names differ from Gradle project names: never infer entry paths from the JAR filename.

### 4.3. Reading the Manifest

With `unzip` on Linux/macOS:

~~~bash
unzip -p build/libs/release-artifact-lab-1.0.0.jar META-INF/MANIFEST.MF
~~~

Lines to verify in the lab:

~~~text
Manifest-Version: 1.0
Main-Class: demo.release.Main
Implementation-Title: release-artifact-lab
Implementation-Version: 1.0.0
~~~

Do not confuse `Manifest-Version: 1.0` (the format version) with release version `1.0.0`. Manifests can use CRLF and line folding for long lines, so validators should parse with `java.util.jar.Manifest` instead of raw text searches across newlines.

On Windows, extract **only one entry** into a separate inspection directory:

~~~powershell
New-Item -ItemType Directory -Force inspect | Out-Null
Set-Location inspect
jar --extract --file ..\build\libs\release-artifact-lab-1.0.0.jar META-INF/MANIFEST.MF
Get-Content .\META-INF\MANIFEST.MF
Set-Location ..
~~~

Never extract unfamiliar archives directly into the source workspace: entry names like `../path` risk overwriting files when using unsafe extractors.

### 4.4. Reading Resources Inside the JAR

~~~bash
unzip -p build/libs/release-artifact-lab-1.0.0.jar release.properties
~~~

In the lab project, its contents must be:

~~~text
release.channel=stable
release.version=1.0.0
~~~

If the file is missing, inspect `src/main/resources`, `processResources`, `Jar.from`, `CopySpec.include`/`exclude`, and `into`. A class can compile cleanly even if a resource is only accessed at runtime.

### 4.5. Checking ZIP Integrity

~~~bash
unzip -t build/libs/release-artifact-lab-1.0.0.jar
~~~

On systems with `unzip`, exit code 0 indicates the archive integrity check passed. Unlike `jar --list`, this reads entry data to verify CRCs. Do not conclude that passing ZIP integrity means classes, APIs, or runtime dependencies are valid.

Windows does not always have `unzip`; the Gradle validator below uses Java `ZipFile` to read required entries. If full CRC verification across every entry is required, add a step reading/verifying all entries with an appropriate tool.

## 5. Checking Bytecode and Target JVM

### 5.1. Java 17 Class Major Version 61

JVM class files start with the `CAFEBABE` header, followed by minor and major version numbers. Common table:

| Java | Major |
| --- | ---: |
| 8 | 52 |
| 11 | 55 |
| **17** | **61** |
| 21 | 65 |
| 25 | 69 |

To inspect a class inside a JAR:

~~~bash
javap -verbose -classpath build/libs/release-artifact-lab-1.0.0.jar demo.release.Main
~~~

The output is verbose; look for:

~~~text
minor version: 0
major version: 61
~~~

On a Java 17 runtime, major version 65 is incompatible. Never "patch" a class header from 65 down to 61 with a hex editor: the bytecode, constant pool, or APIs may rely on features an older runtime cannot understand.

### 5.2. Java Toolchain and `--release`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

The toolchain selects the appropriate JDK compiler; `--release 17` enforces the Java language/API target and emits Java 17-compatible bytecode. This is distinct from the JVM running the Gradle daemon. If the project depends on a third-party library containing major 65 classes, setting `options.release=17` on your own sources **does not** make that dependency compatible.

### 5.3. Do Not Check Only One Class in a Large Artifact

Checking `Main.class` for major 61 suffices to demonstrate the concept in this lab; for real releases:

- Check every `*.class` inside the JAR.
- Check all runtime dependency JARs in a distribution.
- For multi-release JARs, inspect manifest `Multi-Release: true` and `META-INF/versions/` entries against runtime policy.
- Account for Kotlin/Scala/Groovy bytecode in polyglot builds.
- Run an actual smoke test on the **lowest JDK** the product promises to support.
- Never advertise `org.gradle.jvm.version=17` when the archive actually contains classes only Java 21 can load.

### 5.4. Checking a Library's Public ABI

~~~bash
javap -public -classpath build/libs/my-library-1.0.0.jar my.package.PublicApi
~~~

This is an illustrative command; substitute your real class and JAR. It helps catch unintended public methods or field types, though it does not replace a binary compatibility analyzer or consumer compile test when bumping library versions.

## 6. Duplicate Entries, Resource Conflicts, and Dangerous Paths

### 6.1. Why Check for Duplicate Entries?

Suppose two sources produce the same entry:

~~~text
META-INF/services/com.example.Service
META-INF/services/com.example.Service
~~~

A ZIP archive can contain two entries with the exact same name. Different tools may read either the first or last entry or react unpredictably. In application JARs, duplicate classes or descriptors cause hard-to-debug runtime bugs.

For a JAR packaged solely by the project **without merging**, you can set:

~~~kotlin
import org.gradle.api.file.DuplicatesStrategy

tasks.named<Jar>("jar") {
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

This is a **policy selection snippet**, not always appropriate for every plugin. For fat JARs, service descriptor files must usually be **merged intentionally**; blind `EXCLUDE` can drop providers.

### 6.2. Zip Slip / Path Traversal

Archives from untrusted sources can contain:

~~~text
../secret.txt
/absolute/path
folder\..\outside.txt
~~~

Extract only after validating entry paths, into a scratch directory, with restricted permissions. A release validator should **fail when an illegal entry path appears** instead of silently renaming it. For truly untrusted archives, also check Windows drive prefixes, symlinks, Unicode normalization, and size/entry limits.

### 6.3. ZIP Bombs and Excessive Entry Counts

A heavily compressed archive can exhaust resources during extraction. Listing names or reading a few entries does not rule out a ZIP bomb. For external files, enforce entry counts, uncompressed size caps, and resource limits, avoiding full extraction unless needed.

### 6.4. Classes and Resources That Do Not Belong in a Release

Scan entry listings for:

- `.env`, credential files, keystores, private keys.
- `application-dev.properties` containing secrets.
- Sensitive test fixtures or samples.
- Internal notes, absolute workspace paths, usernames.
- Missing or mismerged `LICENSE`/`NOTICE` files.
- Dependency JARs outside layouts supported by that artifact type.

Do not upload proprietary internal artifacts to public scanners if contents are sensitive; use CI/security tooling approved by your organization.

## 7. Thin JAR vs. Executable Distribution

### 7.1. The Java Plugin Normally Builds a Thin JAR

The Java plugin's `jar` task packages the project's compiled classes and resources; **it does not automatically insert** dependency JARs from `runtimeClasspath`.

An application with an external dependency:

~~~kotlin
plugins {
    id("application")
}

dependencies {
    implementation("org.example:codec:1.0")
}
~~~

`org.example:codec:1.0` here is a **fictional dependency to illustrate syntax**, absent from the runnable project. If code uses `codec` at runtime, `gradle run` succeeds because the Application plugin builds a classpath with that dependency, whereas `java -jar` on the thin JAR throws `NoClassDefFoundError`.

### 7.2. Application Plugin Distributions

~~~bash
./gradlew installDist
./gradlew distZip
~~~

Typical layout:

~~~text
build/install/app-name/
├── bin/
│   ├── app-name
│   └── app-name.bat
└── lib/
    ├── app-name-version.jar
    └── runtime-library.jar
~~~

Startup scripts build a runtime classpath pointing to `lib/`. To QA a distribution:

1. Build `distZip` and locate the exact ZIP output.
2. List entries and verify executable scripts.
3. Confirm all runtime JARs are present and test-only deps are absent.
4. Extract into a clean directory, preserving permissions where needed.
5. Execute the startup script **inside the distribution**, not just `gradle run`.
6. Test on the target OS/JDK/container.

### 7.3. Fat JAR, Shadow, and Spring Boot

- Shadow JARs can merge classes/resources, apply relocations, and run service-file transformers.
- Spring Boot executable JARs normally contain `BOOT-INF/classes`, `BOOT-INF/lib`, and a custom launcher.
- WARs contain `WEB-INF/classes` and `WEB-INF/lib` and require a servlet container.
- Android APKs/AABs follow mobile build tooling, not plain JAR layouts.

**Do not apply the thin-JAR validator from section 10 verbatim to a Boot JAR**. For instance, nested JARs are expected under `BOOT-INF/lib`, whereas the lab validator enforces a thin-JAR policy forbidding nested dependencies.

### 7.4. Dependency Reports Do Not Prove Packaging

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency some-module --configuration runtimeClasspath
~~~

These two commands display the resolved dependency graph. To know which JARs are **actually inside the ZIP, Boot JAR, or distribution**, inspect the artifact itself and run it. If a release relies on classpath publishing, test a real consumer.

## 8. Runnable Java 17 Project: Artifact with Manifest, Resource, and Smoke Test

This example has no external dependencies and requires JDK 17 and a compatible Gradle installation. It uses the `application` plugin and Gradle Kotlin DSL.

### 8.1. Complete Structure

~~~text
release-artifact-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       └── release/
        │           └── Main.java
        └── resources/
            └── release.properties
~~~

### 8.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "release-artifact-lab"
~~~

### 8.3. `src/main/java/demo/release/Main.java`

~~~java
package demo.release;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                     Main.class.getResourceAsStream("/release.properties")) {
            if (input == null) {
                throw new IOException("Missing release.properties");
            }
            properties.load(input);
        }

        String channel = properties.getProperty("release.channel");
        String version = properties.getProperty("release.version");
        if (channel == null || version == null) {
            throw new IOException("Incomplete release.properties");
        }

        System.out.println("Artifact smoke test OK");
        System.out.println("channel=" + channel);
        System.out.println("version=" + version);
    }
}
~~~

Valid Java 17. The program intentionally fails if the resource was omitted during packaging, making the smoke test effective at catching packaging defects.

### 8.4. `src/main/resources/release.properties`

~~~properties
release.channel=stable
release.version=1.0.0
~~~

Uses ASCII so `Properties.load(InputStream)` reads it reliably. If real properties contain Unicode, define explicit encoding or escaping.

### 8.5. Minimal `build.gradle.kts` to Build the JAR

~~~kotlin
import org.gradle.api.tasks.bundling.Jar
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

group = "demo.release"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

application {
    mainClass.set("demo.release.Main")
}

tasks.named<Jar>("jar") {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
    manifest {
        attributes["Main-Class"] = "demo.release.Main"
        attributes["Implementation-Title"] = "release-artifact-lab"
        attributes["Implementation-Version"] = project.version.toString()
    }
}
~~~

This is the **minimal version to build and run**. Section 10 shows **a complete replacement `build.gradle.kts`** with a typed validator; **do not append both together** into one file to avoid duplicate `plugins` blocks.

### 8.6. Building and Running the JAR

In a fresh project without a Wrapper yet, use an installed Gradle:

~~~bash
gradle clean jar
java -jar build/libs/release-artifact-lab-1.0.0.jar
~~~

**Exact stdout of the Java program**:

~~~text
Artifact smoke test OK
channel=stable
version=1.0.0
~~~

If a Wrapper has already been generated/committed, use `./gradlew clean jar` or `gradlew.bat clean jar`.

### 8.7. `jar --list` Output

~~~bash
jar --list --file build/libs/release-artifact-lab-1.0.0.jar
~~~

Look for entries:

~~~text
META-INF/MANIFEST.MF
demo/release/Main.class
release.properties
~~~

Directory entries or other lines may also appear; this is not an exact full stdout dump.

### 8.8. Verifying Java Source Standalone with `javac`/`java`

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -d out src/main/java/demo/release/Main.java
cp src/main/resources/release.properties out/release.properties
java -cp out demo.release.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out src\main\java\demo\release\Main.java
Copy-Item src\main\resources\release.properties out\release.properties
java -cp out demo.release.Main
~~~

Stdout matches section 8.6. This checks only Java code and resource classpath handling; **it does not prove Gradle's manifest or ZIP is right**.

## 9. Why Write a Gradle Verification Task?

Manual `jar tf`/`javap`/`java -jar` checks are great while debugging, yet a release gate needs **automated blocking** when:

- `Main-Class` or version is wrong.
- Classes or resources are missing.
- Bytecode target exceeds policy.
- The artifact is corrupted or missing.
- Duplicate ZIP entries exist.
- Unsafe entry names appear.
- Nested dependency JARs violate the lab's thin-JAR policy.

A well-designed verification task should:

1. Declare explicit inputs, especially **`@InputFile` from the artifact producer**.
2. Never guess file paths.
3. Never mutate the artifact under inspection.
4. Fail via exception or non-zero exit when policy checks fail.
5. Never silently ignore mismatches.
6. Wire intentionally into `check` and publish/CI gates.
7. Use APIs decoupled from Gradle `Project` inside `@TaskAction` for Configuration Cache compatibility.
8. Never claim a narrow structural check acts as a full security scanner.

## 10. Complete `build.gradle.kts` with `verifyReleaseJar`

Replace **the entire** `build.gradle.kts` from section 8.5 with the following. Keep both the Java/resource files and `settings.gradle.kts` unchanged.

~~~kotlin
import java.io.DataInputStream
import java.util.Properties
import java.util.jar.Manifest
import java.util.zip.ZipFile
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.bundling.Jar
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

group = "demo.release"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

application {
    mainClass.set("demo.release.Main")
}

tasks.named<Jar>("jar") {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
    manifest {
        attributes["Main-Class"] = "demo.release.Main"
        attributes["Implementation-Title"] = "release-artifact-lab"
        attributes["Implementation-Version"] = project.version.toString()
    }
}

abstract class VerifyReleaseJar : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val artifactFile: RegularFileProperty

    @get:Input
    abstract val expectedMainClass: Property<String>

    @get:Input
    abstract val expectedVersion: Property<String>

    @get:Input
    abstract val expectedChannel: Property<String>

    @TaskAction
    fun verify() {
        val file = artifactFile.get().asFile
        if (!file.isFile || file.length() == 0L) {
            throw GradleException("Release JAR missing or empty: " + file)
        }

        ZipFile(file).use { zip ->
            val names = zip.entries().asSequence()
                .map { it.name }.toList()

            if (names.size != names.toSet().size) {
                throw GradleException("Duplicate entry names")
            }

            val unsafe = names.firstOrNull { name ->
                name.startsWith("/") ||
                    '\\' in name ||
                    name.split('/').any { it == ".." }
            }
            if (unsafe != null) {
                throw GradleException("Unsafe entry: " + unsafe)
            }

            val manifestEntry = zip.getEntry("META-INF/MANIFEST.MF")
                ?: throw GradleException("Missing manifest")
            val manifest = zip.getInputStream(manifestEntry).use {
                Manifest(it)
            }
            val main = manifest.mainAttributes.getValue("Main-Class")
            val version = manifest.mainAttributes.getValue(
                "Implementation-Version"
            )
            if (main != expectedMainClass.get()) {
                throw GradleException("Main-Class mismatch: " + main)
            }
            if (version != expectedVersion.get()) {
                throw GradleException(
                    "Implementation-Version mismatch: " + version
                )
            }

            val classPath = expectedMainClass.get()
                .replace('.', '/') + ".class"
            val classEntry = zip.getEntry(classPath)
                ?: throw GradleException("Missing class: " + classPath)

            zip.getInputStream(classEntry).use { stream ->
                DataInputStream(stream).use { data ->
                    if (data.readInt() != 0xCAFEBABE.toInt()) {
                        throw GradleException("Invalid class header")
                    }
                    val minor = data.readUnsignedShort()
                    val major = data.readUnsignedShort()
                    if (major != 61 || minor != 0) {
                        throw GradleException(
                            "Wrong class version: " + major + "." + minor
                        )
                    }
                }
            }

            val resource = zip.getEntry("release.properties")
                ?: throw GradleException("Missing release.properties")
            val props = Properties()
            zip.getInputStream(resource).use { props.load(it) }

            if (props.getProperty("release.channel") !=
                expectedChannel.get()
            ) {
                throw GradleException("Wrong release.channel")
            }
            if (props.getProperty("release.version") !=
                expectedVersion.get()
            ) {
                throw GradleException("Wrong release.version")
            }

            val nestedJar = names.firstOrNull {
                it.lowercase().endsWith(".jar")
            }
            if (nestedJar != null) {
                throw GradleException(
                    "Unexpected nested JAR: " + nestedJar
                )
            }
        }

        logger.lifecycle("RELEASE JAR VERIFIED: " + file.name)
    }
}

val verifyReleaseJar = tasks.register<VerifyReleaseJar>(
    "verifyReleaseJar"
) {
    group = "verification"
    description = "Validates release JAR content and metadata"

    artifactFile.set(
        tasks.named<Jar>("jar").flatMap { it.archiveFile }
    )
    expectedMainClass.set("demo.release.Main")
    expectedVersion.set(project.version.toString())
    expectedChannel.set("stable")
}

tasks.named("check") {
    dependsOn(verifyReleaseJar)
}
~~~

### 10.1. Why Does This Properly Wire the `jar` Task?

~~~kotlin
artifactFile.set(
    tasks.named<Jar>("jar").flatMap { it.archiveFile }
)
~~~

`jar` is the producer; `artifactFile` is the tracked Gradle input. The `Provider` carries task dependency metadata, so Gradle schedules building the JAR before the validator. Manual `dependsOn("jar")` is unnecessary when Gradle infers the dependency from the task output provider.

### 10.2. Why `@InputFile` and `@Input`?

- `@get:InputFile`: the JAR file to inspect.
- `@get:PathSensitive(PathSensitivity.NONE)`: content-based validation independent of absolute file path.
- `@get:Input expectedMainClass`: changing the `Main-Class` contract triggers re-evaluation.
- `@get:Input expectedVersion`: changing the release version is not skipped.
- `@get:Input expectedChannel`: makes the `stable` policy an explicit input.
- `@TaskAction`: reads data strictly from task properties without accessing the `Project` API at execution time.

The task declares no `@OutputFile` because it performs **read-only verification** without emitting another artifact. It is wired to run during `check`, fitting a release quality gate.

### 10.3. Checking Duplicates and Zip Slip

~~~kotlin
val names = zip.entries().asSequence().map { it.name }.toList()
if (names.size != names.toSet().size) {
    throw GradleException("Duplicate entry names")
}
~~~

Do not rely solely on `zip.getEntry("release.properties")`; if an archive holds two entries with the same name, `getEntry` reflects whichever one the reader picks. Scan the full entry list to detect duplicates.

Checking `/`, backslashes, and `..` segments is a **basic lab policy**; untrusted artifacts in real environments need additional defenses (Windows drive paths, symlinks, Unicode path normalization, uncompressed size caps). This validator is not a complete archive security scanner.

### 10.4. Checking Manifest and Bytecode

`java.util.jar.Manifest` parses metadata per specification, comparing `Main-Class` and `Implementation-Version` against expected values. `DataInputStream` reads the first 8 bytes of the class file:

~~~text
CA FE BA BE | minor version (2 bytes) | major version (2 bytes)
~~~

`0xCAFEBABE.toInt()` matches the exact 32-bit magic number. `major=61, minor=0` is the standard Java 17 bytecode header expected in this lab.

**Clear limitation:** the validator inspects only `Main.class`. For production JARs with many classes and dependency JARs, extend it to scan **every class** and handle multi-release rules—never claim checking `Main.class` proves the entire dependency graph is Java 17-compatible.

### 10.5. Checking Resource Values and Version

`release.properties` sits at the JAR root; the validator parses it with `Properties` and asserts:

~~~text
release.channel=stable
release.version=1.0.0
~~~

If `project.version` changes without updating the resource, the validator fails. A cleaner production practice uses a **single authoritative version source** and generates metadata from declared inputs rather than manually duplicating the same version in multiple files.

### 10.6. `check` Task and Fail-Fast Release Gates

~~~kotlin
tasks.named("check") {
    dependsOn(verifyReleaseJar)
}
~~~

With the Java/Application plugin, `check` is the verification lifecycle task. Consequently:

~~~bash
gradle clean check
~~~

forces artifact validation into the task graph. If the archive lacks `Main`, a resource, or has the wrong version, `GradleException` fails the task and prevents `check` from passing.

Running it directly:

~~~bash
gradle clean verifyReleaseJar
~~~

One line printed by lifecycle logging:

~~~text
RELEASE JAR VERIFIED: release-artifact-lab-1.0.0.jar
~~~

This **is not full Gradle stdout**; task outcomes and logs vary by Gradle version. Passing `-q` suppresses lifecycle logs, which does not mean the task failed to run.

### 10.7. Smoke Test on the JAR Itself

~~~bash
gradle clean check
java -jar build/libs/release-artifact-lab-1.0.0.jar
~~~

**Exact** Java stdout:

~~~text
Artifact smoke test OK
channel=stable
version=1.0.0
~~~

Why run `java -jar`? `gradle run` uses the source set's runtime classpath and does not verify the JAR manifest or packaged archive. Because this lab project has no external dependencies, the JAR runs directly; for thin JARs of apps with external libraries, test the distribution or packaging contract instead.

## 11. Experiments Intentionally Failing the Release Gate

The scenarios below **deliberately trigger errors** to test the gate. Restore files and build scripts to the section 8–10 state after each experiment.

### 11.1. Wrong `Main-Class` in Manifest

Change:

~~~kotlin
attributes["Main-Class"] = "demo.release.WrongMain"
~~~

while keeping `expectedMainClass="demo.release.Main"`. Run:

~~~bash
gradle clean verifyReleaseJar
~~~

The validator must fail with `Main-Class mismatch`. Without the validator, running `java -jar` fails to find the main class.

### 11.2. Missing Resource

Rename `src/main/resources/release.properties` to `release.properties.bak` (or exclude it from the source set). `compileJava` still succeeds, yet `verifyReleaseJar` fails with `Missing release.properties`. This proves **successful compilation does not guarantee resources made it into the artifact**.

### 11.3. Mismatched Release Version

Change:

~~~kotlin
version = "1.0.1"
~~~

while the resource still holds `release.version=1.0.0`. The expected version derived from the project is `1.0.1`, so the validator fails. This catches artifacts contradicting their own identity.

### 11.4. Wrong Bytecode Target

With a JDK 21 compiler and compatible Gradle, set Java toolchain/release to 21 to emit major 65 class files. The lab validator requires major 61, so it fails. Conversely, running `javac` 17 with `--release 21` fails earlier because the compiler cannot target a future version. These are **two distinct failures** and both need accurate diagnosis.

### 11.5. Duplicate Entries

If `CopySpec`s produce two entries with the same name, Gradle may reject them early under `DuplicatesStrategy.FAIL`, or the JAR may contain duplicates if permitted by a plugin. The validator checks entry names and fails. Do not blindly apply `EXCLUDE` to fat-JAR service files: merge transformations may be required.

### 11.6. Wrong Artifact Type

Running the thin-JAR validator against a Spring Boot JAR containing nested `BOOT-INF/lib/*.jar` will reject it due to the nested-JAR rule. **That is the validator targeting the wrong artifact type**, not a bug in Spring Boot packaging. Design checks tailored to Boot JARs instead.

## 12. Equivalent Groovy DSL

The build and manifest portion of the sample project using `build.gradle` instead of `build.gradle.kts`:

~~~groovy
plugins {
    id 'application'
}

group = 'demo.release'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

application {
    mainClass = 'demo.release.Main'
}

tasks.named('jar', Jar) {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
    manifest {
        attributes(
            'Main-Class': 'demo.release.Main',
            'Implementation-Title': 'release-artifact-lab',
            'Implementation-Version': project.version.toString()
        )
    }
}
~~~

Corresponding `settings.gradle`:

~~~groovy
rootProject.name = 'release-artifact-lab'
~~~

Keep `Main.java` and `release.properties` unchanged. This Groovy example produces **the same kind of JAR**, though it **does not yet include the full typed `verifyReleaseJar`** from the Kotlin DSL version in section 10.

To check a subset of conditions in Groovy DSL:

~~~groovy
import java.util.jar.Manifest
import java.util.zip.ZipFile

tasks.register('verifyReleaseJarGroovy') {
    def producer = tasks.named('jar', Jar)
    def fileProvider = producer.flatMap { it.archiveFile }
    inputs.file(fileProvider)

    doLast {
        ZipFile(fileProvider.get().asFile).withCloseable { zip ->
            def entry = zip.getEntry('META-INF/MANIFEST.MF')
            if (entry == null) {
                throw new GradleException('Missing manifest')
            }
            def manifest = zip.getInputStream(entry)
                .withCloseable { new Manifest(it) }
            if (manifest.mainAttributes.getValue('Main-Class') !=
                'demo.release.Main'
            ) {
                throw new GradleException('Wrong Main-Class')
            }
            if (zip.getEntry('demo/release/Main.class') == null) {
                throw new GradleException('Missing Main.class')
            }
            if (zip.getEntry('release.properties') == null) {
                throw new GradleException('Missing release.properties')
            }
        }
    }
}

tasks.named('check') {
    dependsOn 'verifyReleaseJarGroovy'
}
~~~

**Limitation:** this Groovy snippet checks only the manifest, main class, and resource existence; it **does not** verify duplicates, path traversal, bytecode version, or property values like the full Kotlin task. In larger builds, extract the validator into a reusable convention plugin/task class so both DSLs share identical release logic.

## 13. Verifying Distributions and Runtime Dependencies

### 13.1. Install Distribution

In the lab project with the Application plugin:

~~~bash
gradle installDist
~~~

On Linux/macOS, with the sample project name:

~~~bash
./build/install/release-artifact-lab/bin/release-artifact-lab
~~~

On Windows:

~~~bat
build\install\release-artifact-lab\bin\release-artifact-lab.bat
~~~

Java output matches the smoke test:

~~~text
Artifact smoke test OK
channel=stable
version=1.0.0
~~~

This is the **expected layout** per Application plugin conventions. If a project renames the application, distribution, or script path, inspect actual outputs instead of hardcoding paths.

### 13.2. `distZip` Must Package Both `lib` and `scripts`

~~~bash
gradle distZip
~~~

Check the exact ZIP under `build/distributions`, for example:

~~~text
build/distributions/release-artifact-lab-1.0.0.zip
~~~

List entries, check `bin/` and `lib/`, extract to a clean directory, and execute the startup script. A ZIP distribution differs from a JAR under `build/libs`, so it needs its own gate. Never verify only `jar` and declare the whole distribution verified.

### 13.3. Multi-Project Builds

With `:library` and `:app`, you may need:

~~~bash
./gradlew :library:jar
./gradlew :library:check
./gradlew :app:distZip
~~~

Each artifact type and subproject has its own contract. `tasks.withType<Jar>().configureEach` configures JARs only in **the current project**, without automatically altering subprojects. Use convention plugins to share release policies.

### 13.4. Missing Runtime Dependencies

Run:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency lib-name --configuration runtimeClasspath
~~~

Then confirm the runtime libraries **are actually inside** the distribution or fat JAR. Dependency reports show the resolved graph, not proof that the output ZIP or Boot JAR contains everything.

### 13.5. Container Images

If the artifact deploys in a container, verify:

- Container JRE version against class major version.
- Working directory and file/resource paths.
- Runtime libraries inside the image.
- Environment variables, permissions, and read-only filesystem behavior.
- Entry point, startup flags, and health checks.

`java -jar` on a laptop does not replace smoke testing inside the image when the image uses a different runtime or OS.

## 14. Maven Publish: Checking Generated Artifacts and Metadata

### 14.1. Library Publications Are Not Just a JAR

A Gradle Maven publication typically includes:

- Primary JAR.
- Maven POM with `groupId`, `artifactId`, `version`, and dependencies.
- Gradle Module Metadata for variant-aware consumers.
- Sources/Javadoc JARs if enabled.
- Checksums/signatures depending on Gradle and repository settings.

A library can work cleanly when consumed via `project(":library")` yet fail when consumers download the Maven module from a repository because `api`/`implementation` metadata differs from expectations.

### 14.2. Separate Publication Example for a Library

This is a **snippet for a separate library project**; do not merge it into the Application lab project:

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id("java-library")
    id("maven-publish")
}

group = "demo.library"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

This configuration specifies no target repository or credentials and will not publish to the Internet on its own.

### 14.3. Generating Metadata to Inspect Before Publishing

~~~bash
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
~~~

Depending on plugin/version, outputs appear under:

~~~text
build/publications/mavenJava/pom-default.xml
build/publications/mavenJava/module.json
~~~

Verify coordinates, compile/runtime dependency scopes, capabilities/attributes, version constraints, and artifacts. Never hand-edit generated files as a "fix"; fix the publication configuration instead.

### 14.4. Staging + Consumer Test

A reliable workflow:

1. Build the primary JAR and metadata.
2. Run unit, integration, ABI tests, and archive validation.
3. Publish to a **staging repository or test directory**.
4. Inspect staged files: JAR, POM, `module.json`, sources/Javadoc, checksums.
5. Create an independent consumer project depending on the staged artifact.
6. Compile and run the consumer on the target JDK.
7. Promote to the official repository only after staging passes.

Never re-upload an immutable release coordinate with different bytes if repository policy forbids overwrites; that breaks traceability and causes downstream cache inconsistencies.

## 15. Licenses, `NOTICE`, SBOM, and Secrets

### 15.1. Auditing for Unpublishable Files

Files that should be blocked if found inside an artifact:

~~~text
.env
secret.properties
credentials.json
private.key
application-local.properties
test-database-dump.sql
~~~

This is an illustrative list; real policies must distinguish public test fixtures from actual credentials. If a secret is published, deleting the JAR afterward **is insufficient**: rotate/revoke the secret per incident procedures.

### 15.2. Licenses and `NOTICE`

When bundling third-party components into a fat JAR or distribution, verify license obligations and `NOTICE` files. A colliding `META-INF/LICENSE` must not simply be dropped; you may need to merge or rename files to preserve distinct notices.

An SBOM (Software Bill of Materials) in CycloneDX or SPDX format documents components, versions, identifiers, and hashes. Gradle does not generate a complete SBOM using only the Java plugin; use appropriate tooling and verify the SBOM matches **actual release packaging**.

### 15.3. Dependency Verification Differs from Release Artifact Verification

`gradle/verification-metadata.xml` verifies external dependencies downloaded by Gradle against trusted metadata; it does not verify that `Main-Class` in the JAR you just built is right. Both layers are required:

| Layer | Purpose |
| --- | --- |
| Dependency locking | Controls selected dependency versions |
| Dependency verification | Ensures downloaded artifacts match trusted bytes/signatures |
| Artifact validator | Ensures project-built JAR/ZIP meets content/contract rules |
| Smoke/integration tests | Verifies the actual artifact works for consumers/runtime |
| Release checksums/signing | Verifies final bytes and provenance |
| SBOM/compliance | Ensures components and licenses comply with policy |

Checksums **do not prove clean source**, and a signature's presence **is insufficient** until verified against a trusted signer/key.

## 16. SHA-256, Signing, and "Exact Bytes" After Upload

### 16.1. Computing SHA-256

Linux:

~~~bash
sha256sum build/libs/release-artifact-lab-1.0.0.jar
~~~

macOS:

~~~bash
shasum -a 256 build/libs/release-artifact-lab-1.0.0.jar
~~~

Windows PowerShell:

~~~powershell
(Get-FileHash .\build\libs\release-artifact-lab-1.0.0.jar -Algorithm SHA256).Hash
~~~

The hash depends on **actual bytes**. Never place a fabricated hex string as expected output in documentation.

### 16.2. Recording Checksum Files

~~~bash
sha256sum build/libs/release-artifact-lab-1.0.0.jar \
  > release-artifact-lab-1.0.0.jar.sha256
~~~

And verify from the matching working directory:

~~~bash
sha256sum --check release-artifact-lab-1.0.0.jar.sha256
~~~

The checksum record stores the file's relative path; if the JAR is moved, update the path or compute/compare hashes directly. Record the checksum from the **final** bytes, never before another transform task runs.

### 16.3. Signatures and Provenance

A release may include:

~~~text
release-artifact-lab-1.0.0.jar
release-artifact-lab-1.0.0.jar.sha256
release-artifact-lab-1.0.0.jar.asc
sbom.json
provenance.json
~~~

This is an **illustrative layout**, not a default Gradle requirement. Verify `.asc` signatures using a trusted public key/identity, rather than merely checking the file exists.

Never commit signing private keys or passphrases to the repo or print them in build logs. Use Gradle's `Signing` plugin or your CI system's signing/attestation workflow per policy.

### 16.4. Time-of-Check / Time-of-Use

Avoid this workflow:

~~~text
Build jar A -> Verify jar A -> Rebuild jar B -> Upload jar B
~~~

If jar B differs from jar A, QA no longer applies to the uploaded bytes.

Better workflow:

~~~text
Build once -> Verify exact artifact -> SHA-256 -> Store immutable pipeline artifact
                                         |
                                         v
                                Check hash -> Upload -> Verify remote hash
~~~

The release stage should publish **the exact file** that passed QA without silently rebuilding. If a Gradle publication task builds output from another task, wire the gate directly to the **publication artifact's** producer.

## 17. Reproducible Archives: Comparing Two Clean Builds

### 17.1. Gradle 9 Has New Defaults

Per Gradle documentation, **starting in Gradle 9.0.0**, `AbstractArchiveTask` tasks such as `Jar` and `Zip` create reproducible archives by default: deterministic file ordering, fixed timestamps, and normalized permissions. For older Gradle versions or explicit policy declaration, configure:

~~~kotlin
tasks.withType<Jar>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Still, if a generated resource embeds `Instant.now()`, a UUID, or an absolute path, the JAR's SHA-256 will still differ because **entry contents** changed.

### 17.2. Testing Repeatability on One Machine

Linux/macOS with `sha256sum`:

~~~bash
gradle --no-build-cache clean jar
sha256sum build/libs/release-artifact-lab-1.0.0.jar \
  | cut -d ' ' -f 1 > first.sha

gradle --no-build-cache clean jar
sha256sum build/libs/release-artifact-lab-1.0.0.jar \
  | cut -d ' ' -f 1 > second.sha

cmp first.sha second.sha
~~~

If `cmp` exits with 0, both hashes match. `--no-build-cache` prevents comparing a cached output; `clean` forces rebuilding the JAR from inputs.

Windows PowerShell:

~~~powershell
gradle --no-build-cache clean jar
$first = (Get-FileHash .\build\libs\release-artifact-lab-1.0.0.jar -Algorithm SHA256).Hash

gradle --no-build-cache clean jar
$second = (Get-FileHash .\build\libs\release-artifact-lab-1.0.0.jar -Algorithm SHA256).Hash

if ($first -ne $second) {
    throw "Release JAR is not repeatable"
}
~~~

### 17.3. Stronger Reproducibility Checks

Two runs in the same folder prove only local repeatability in that environment. To test across machines/CI:

1. Check out the same commit into **two independent workspaces**.
2. Use the exact same Gradle Wrapper, JDK toolchain, and compiler flags.
3. Pin plugins, dependencies, lockfiles, and repository integrity.
4. Control environment variables, locale/timezone, and generated inputs.
5. Run clean builds with the build cache disabled.
6. Compare SHA-256 hashes for the same artifact type and target platform.
7. If they differ, diff ZIP entries, manifests, classes, resources, timestamps/order, and permissions.
8. Once fixed, keep a regression job in CI.

If **inputs genuinely changed** (release version, channel, platform), the hash should change. Reproducibility does not mean different inputs produce identical bytes.

## 18. CI Pipelines: Making Artifact QA a Mandatory Gate

A release pipeline can consist of:

~~~text
Checkout source / lockfiles / Wrapper
              |
              v
      Compile + unit tests
              |
              v
        Package artifact
              |
              v
    verifyReleaseJar / archive QA
              |
              v
      Smoke test exact JAR
              |
              v
  Metadata/License/SBOM review
              |
              v
   SHA-256 + signing/provenance
              |
              v
      Staging consumer test
              |
              v
       Publish / promote
~~~

### 18.1. Minimal Shell Pipeline for the Lab

~~~bash
set -e
gradle --no-build-cache clean check
java -jar build/libs/release-artifact-lab-1.0.0.jar
sha256sum build/libs/release-artifact-lab-1.0.0.jar
~~~

This is a Bash snippet for the lab, **not a complete CI config**; PowerShell uses its own error-handling syntax. Because `check` depends on `verifyReleaseJar`, a broken archive stops CI before publishing.

### 18.2. Failure Must Return a Non-Zero Exit Code

Never write a validator that merely prints:

~~~text
WARNING: Missing release.properties
~~~

and lets the task succeed. A CI quality gate needs **blocking power**; throwing `GradleException` inside `@TaskAction` fails the build. Also avoid `ignoreFailures=true` or continuing to publish after a policy failure without an explicit approved exception.

### 18.3. Multiple Artifacts

If a project publishes `jar`, `sourcesJar`, `javadocJar`, and `distZip`, each type has its own contract. Use a convention plugin to register validation tasks wired to their exact producers instead of hardcoding one class/path across all artifacts.

### 18.4. Staging Consumer Test

For Maven libraries, test an independent consumer resolving from a staging repository. It catches `api`/`implementation` metadata bugs or artifact version mismatches that internal unit tests miss.

### 18.5. Verifying Before and After Upload

Compute the artifact hash right after build/QA, store the checksum, re-verify immediately before upload, and—where possible—download the published artifact to compare hashes. This guards against uploading the wrong file or silent overwrites.

## 19. Troubleshooting: Causes and Remedies

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `jar tf` fails to read file | Corrupted file, wrong path, not built yet | Locate producer `archiveFile`, run task, verify ZIP integrity |
| `no main manifest attribute` | Executable JAR missing `Main-Class` | Add manifest attribute or test the right artifact type |
| `Could not find or load main class` | Manifest has wrong name/package or class missing | Compare `Main-Class` against JAR entries |
| `Missing release.properties` | Wrong `processResources` / `CopySpec` | Check resources root, paths, and excludes |
| `UnsupportedClassVersionError` | Bytecode higher than runtime | Adjust toolchain/`--release`; test on lowest supported JDK |
| `NoClassDefFoundError` on `java -jar` | Thin JAR lacks runtime dependencies | Use distribution/fat JAR or proper classpath |
| Duplicate classes/services | Merge/copy conflicts | Fail duplicates or merge service files properly |
| Manifest version differs from filename | Two unsynchronized version sources | Centralize version + automated validation |
| JAR contains token/secret | Overly broad resource/include rule | Block upload, exclude file, rotate leaked token |
| SHA differs across clean builds | Generated times/paths/JDK/archive metadata | Inspect reproducibility inputs and entries |
| POM looks right yet consumers fail | Module Metadata, variants, or deps differ | Run consumer test from staging |
| Upload filename matches yet hash differs | Rebuilt after QA, wrong file, overwrite | Use immutable artifacts + before/after hashing |
| Gradle `run` passes yet distribution fails | Startup scripts or `lib` contents broken | Extract and run the real distribution |
| `bootJar` fails thin-JAR policy | Validator applied to wrong artifact type | Use Boot-specific layout/runtime checks |
| `verifyReleaseJar` skipped when running `publish` | Publish task lacks dependency on QA gate | Wire CI/publish dependency to the gate |
| Missing sources/Javadoc JARs | Not enabled or wrong variants published | Enable `withSourcesJar()`/`withJavadocJar()` and inspect publication |
| Valid checksum yet unknown signer | Unverified trust model | Verify trusted PGP/Sigstore identity |

### 19.1. Do Not Try to Fix Issues by Wiping Every Cache

If a manifest lacks `Main-Class` or a resource was excluded, deleting `~/.gradle` will not change build logic. Start from the current artifact and its producer task, using clean builds and stack traces when needed.

### 19.2. Do Not "Fix" by Renaming the File

Renaming a file on disk from `app-0.9.jar` to `app-1.0.jar` does not change the JAR's contents, manifest, or metadata. Rebuild from the right inputs and publication version, verify, and then publish.

### 19.3. Do Not Ignore a Failure to Meet a Deadline

A signed JAR or an SBOM does not cure a missing runtime dependency. Every failed quality gate must be resolved per policy or granted a documented exception—never merely downgraded in warning severity.

## 20. Twenty Exercises with Answers

### Exercise 1. Which Artifact Is Published?

A build produces both `jar` and `shadowJar`; the publication points to `shadowJar`. Which file should be verified?

**Answer:** The output of `shadowJar` and its publication metadata, not just `jar`.

### Exercise 2. Library Without `Main-Class`

`library.jar` has no `Main-Class`. Is that an error?

**Answer:** No, if the library does not need an executable entry point. Validate the library contract instead of the application contract.

### Exercise 3. Main Class Path

What entry path does `package demo.release; public class Main` produce?

**Answer:** `demo/release/Main.class`.

### Exercise 4. Missing Resource

`Main.class` is present, yet `release.properties` is absent from the archive.

**Answer:** Inspect `processResources`, source-set resources, includes/excludes, and packaging. The validator must fail.

### Exercise 5. Bytecode Target

`javap` reports `major version: 65`, while minimum runtime is Java 17.

**Answer:** Fails contract; Java 17 supports up to major 61. Recompile targeting 17 if valid, or intentionally update runtime requirements.

### Exercise 6. Thin JAR

`gradle run` passes, yet `java -jar` fails due to a missing external class.

**Answer:** A thin JAR does not automatically bundle runtime dependencies. Test/publish a distribution, fat JAR, or provide the classpath per design.

### Exercise 7. `Manifest-Version`

Does `Manifest-Version: 1.0` prove the app release version is `1.0.0`?

**Answer:** No. That is the manifest format version; check `Implementation-Version` and publication version.

### Exercise 8. Duplicate Services

A fat JAR contains two `META-INF/services` entries with the same name.

**Answer:** Never exclude one arbitrarily; use a proper merge transformer and test `ServiceLoader`.

### Exercise 9. Identical Source Yet Differing SHA

Two clean builds from the same commit produce different SHAs.

**Answer:** Check timestamps/ordering, generated files, JDK, plugins/dependencies, env/locale/paths, and archive entries. Do not assume a Gradle bug.

### Exercise 10. Pre-Upload Hash Differs from Post-Download Hash

**Answer:** Halt the release and investigate wrong file, overwrite, transformation, or proxy issues. Checksums must protect exact artifact bytes.

### Exercise 11. Implementing `verifyReleaseJar`

A typed task binds `artifactFile.set(jar.flatMap { it.archiveFile })`. What is the benefit?

**Answer:** Gradle resolves the exact producer file and infers task dependencies without hardcoding paths.

### Exercise 12. Wrong Version

`project.version=1.0.1`, resource=`1.0.0`.

**Answer:** The gate fails; align version from one authoritative source, rebuild, and re-verify.

### Exercise 13. Lab App Stdout

Running `java -jar build/libs/release-artifact-lab-1.0.0.jar` on the valid project.

**Answer:**

~~~text
Artifact smoke test OK
channel=stable
version=1.0.0
~~~

### Exercise 14. Running Java Code Directly

Using `javac --release 17`, copying the resource into `out`, and running `java -cp out demo.release.Main`. Does this check the JAR manifest?

**Answer:** No. It only tests Java sources and runtime classpath resources; you must still test the real Gradle JAR.

### Exercise 15. Testing with `gradle run`

Does `gradle run` automatically verify the JAR manifest?

**Answer:** Not necessarily; the Application plugin can run from `runtimeClasspath` rather than the packaged JAR itself.

### Exercise 16. Boot JAR Rejected for Nested JARs

**Answer:** The thin-JAR validator is inappropriate here. Spring Boot JARs normally require nested JARs in their layout.

### Exercise 17. Dependency Verification

Does `verification-metadata.xml` guarantee `Main-Class` is accurate?

**Answer:** No. It protects Gradle-downloaded dependencies; the release JAR requires its own validator.

### Exercise 18. POM / Gradle Module Metadata

A Maven consumer fails even though a multi-project dependency works.

**Answer:** Inspect publication POM, runtime scopes, and variants, and test a consumer from a staging repository.

### Exercise 19. Only an `.asc` File Exists

A signature file exists without verifying the key or trust.

**Answer:** Insufficient. Verify the signature against the exact artifact and a trusted identity.

### Exercise 20. Release Pipeline Rebuilds After QA

`artifact A` passed QA, and the publish stage rebuilds it into `artifact B`.

**Answer:** QA applied to A, not automatically to B. Use the immutable verified artifact and compare SHA-256 before and after upload.

## 21. Final Checklist

| Item | Release criterion |
| --- | --- |
| Artifact path | Exact task/publication output |
| Archive format | Readable, uncorrupted, no duplicates or path traversal |
| Identity | Accurate group/name/version/classifier/extension |
| Manifest | Valid `Main-Class`/`Implementation-Version` when needed |
| Contents | All required classes, resources, configs, and templates present |
| Bytecode | Compatible with target JVM and dependencies |
| Packaging | Thin/fat/Boot/WAR/distribution matches contract |
| Smoke test | Executes **the packaged file** in a real runtime |
| Dependency graph | No missing runtime libs; accurate publication metadata |
| Licenses/SBOM | Third-party component policies satisfied |
| Secrets | Free of credentials, private keys, or sensitive test data |
| Reproducibility | Timestamps/order and inputs controlled |
| Integrity | SHA-256 of final bytes recorded and verified |
| Signing | Valid signature and trusted identity when required |
| Provenance | Clear link across commit, build workflow, and artifact |
| CI gate | QA failure blocks publishing |

**Conclusion:** To release Java/Gradle artifacts reliably, verify **the actual artifact**, not just `BUILD SUCCESSFUL` logs. Combine checks on archive entries, manifests, bytecode, resources, runtime dependencies, Maven metadata, and smoke tests on the exact JAR/ZIP. Build a Gradle verification task taking its input from `archiveFile`, block releases on failure, and preserve **the exact same bytes from QA through publishing** with SHA-256/signatures/provenance per policy.

## 22. Official Documentation

- [Gradle — Working with Files: Creating and Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html) — Jar/Zip, archive metadata, and reproducibility.
- [Gradle — Jar Task DSL](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html) — `archiveFile`, manifest, and duplicates policy.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — `jar`, `processResources`, `check`, and Java source sets.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `run`, `installDist`, `distZip`, and scripts.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html) — typed task inputs and `@TaskAction`.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html) — Provider APIs and implicit task dependencies.
- [Gradle — Maven Publish](https://docs.gradle.org/current/userguide/publishing_maven.html) — publications, POM, and Gradle Module Metadata.
- [Gradle — Publishing Setup](https://docs.gradle.org/current/userguide/publishing_setup.html) — artifacts/metadata/repositories.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — checksums/signatures of downloaded dependencies.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html) — signing publications.
- [Oracle JDK 17 — `jar` Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html) — list/extract and manifest.
- [Oracle JDK 17 — `javap` Tool](https://docs.oracle.org/en/java/javase/17/docs/specs/man/javap.html) — checking bytecode major versions and public signatures.
- [JVM Specification — Class File Format](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html) — `CAFEBABE`, minor, and major.
- [Reproducible Builds](https://reproducible-builds.org/) — byte-for-byte reproducibility.