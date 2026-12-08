# Repeatable Builds and Byte-for-Byte Reproducible Artifacts

A reliable build can be re-run with the same managed set of inputs and produce the same result. For released software, the stronger goal is **byte-for-byte reproducible artifacts**: two independent builds from the same source, dependencies, configuration, and toolchain produce output files that are identical at the byte level.

This matters because the artifact is what gets tested, stored in a repository, and deployed to production. If two builds of the same commit produce two JARs with different checksums without an explained reason, the team has difficulty confirming which binary was tested, investigating incidents, and proving product provenance.

Build reproducibility is not just re-running the build command. It requires controlling factors that can affect the output: source, dependencies, plugins, JDK, operating system, environment variables, time, file order, encoding, paths, file permissions, and archive packaging. Every unmanaged factor can cause the artifact to change.

## 1. Concepts to Distinguish

### 1.1. Repeatable Build

A repeatable build is a build that can be re-run with the same defined inputs and produce an equivalent result according to the project's contract. In practice, this phrase is sometimes used broadly to mean that the process can be executed multiple times reliably.

For example, running the build twice produces an application with the same behavior, the same classes, and the same required resources. However, the JAR files may still differ in checksum because timestamps inside the archive or metadata are generated at runtime.

### 1.2. Reproducible Build

A reproducible build in the strict sense can be independently recreated: the same source and defined inputs produce a byte-for-byte identical artifact. Someone else can rebuild in the described environment and compare checksums to verify.

For example:

~~~text
Build A: inventory-service-1.4.0.jar
SHA-256: 4f...a9

Build B: inventory-service-1.4.0.jar
SHA-256: 4f...a9

Result: the two files have identical byte-for-byte content.
~~~

Matching checksums are strong evidence that two files have the same content, assuming the hash algorithm has not been broken. It does not by itself prove that the source or release process is trustworthy; provenance and signatures must be managed separately.

### 1.3. Deterministic Build

A deterministic build is a build where the same set of inputs produces the same output. Determinism is a core condition for achieving byte-for-byte reproducibility.

A task can be non-deterministic if it:

- inserts the current time into a generated file;
- uses random numbers without a fixed seed;
- traverses a file list in an unstable order;
- depends on machine environment variables or paths without declaring them;
- downloads changing data from the Internet during the build;
- reads external state that is not pinned.

### 1.4. Reproducible Build vs. Build Cache

The build cache stores work outputs so they can be reused later when inputs match. Reproducible builds require independent executions to produce the same output from the same inputs.

| Concept | Question Answered |
|---|---|
| Incremental build | Can work that does not need to be re-run be skipped? |
| Build cache | Can previously produced results be reused? |
| Deterministic task | Do the same inputs always produce the same output? |
| Reproducible build | Do independent builds produce a byte-for-byte identical artifact? |
| Provenance | Who or which system built the artifact, from which source and process? |

A fast cached build is not necessarily reproducible. If a task depends on time but under-declares its inputs, the cache may return an old result in one run and re-execute in another, creating unpredictable behavior. Conversely, a build without caching enabled can still be reproducible if all inputs are controlled and all tasks are deterministic.

## 2. Why Can Two Builds of the Same Source Produce Different Files?

Source code is only part of the inputs. The final artifact is also affected by the compiler, plugins, dependencies, resources, metadata, and execution environment.

Common sources of variation:

| Source of Variation | Example | Consequence |
|---|---|---|
| Timestamp | ZIP entry records file creation time | JAR/ZIP has a different checksum |
| File order | Traversing directories in filesystem order | Entries in the archive have different order |
| Dynamic dependency version | 1.+ or latest.release | Two builds pick different versions |
| Mutable snapshot | Same snapshot coordinates republished | Dependency content changes |
| JDK/compiler | Different javac or toolchain version | Different bytecode or metadata |
| Plugin/build tool | Different Maven/Gradle/plugin version | Different compilation and packaging behavior |
| Environment variable | BUILD_NUMBER, USER, HOME, locale | Generated files or manifest differ |
| Time/timezone | Local date/time in resources | Content differs by machine and execution time |
| Encoding/line endings | UTF-8 vs. another encoding, LF vs. CRLF | Bytes in resources differ |
| Absolute path | Writing workspace path into generated file | Different machine produces different output |
| File permissions and attributes | Unix mode or symlink | Archive has different metadata |
| Network | Downloading latest schema or data | Unpinned input |
| Randomness | UUID or random seed during generation | Content differs each run |
| Race condition | Two tasks write to the same output | Result depends on execution order |

To find the cause, check where the artifacts differ: bytecode, resources, manifest, archive metadata, or dependencies. Looking at the checksum alone tells you the files differ, not why.

## 3. Controlling Build Inputs

To reproduce output, all inputs must first be fully identified.

### 3.1. Source and Generated Source

Source must be identified by a specific commit or source archive. Generated source must also have clear rules:

- the generator and generator version are locked;
- input schemas/templates are managed in the repository or versioned artifacts;
- input order is stable;
- timestamps or machine paths are not embedded in generated source if unnecessary;
- stale output is not used in place of new source.

If generated source is produced by a tool outside the build without recording the command and version, others may not be able to produce the same output.

### 3.2. Locking Dependency Versions

Avoid dynamic versions in release builds, for example:

~~~kotlin
dependencies {
    // Not suitable for release builds that need reproducibility.
    implementation("com.example:catalog-core:1.+")
}
~~~

Prefer explicit versions:

~~~kotlin
dependencies {
    implementation("com.example:catalog-core:1.4.0")
}
~~~

With Maven, declare explicit versions or manage them via a BOM/dependencyManagement. With Gradle, use a version catalog, constraints, or dependency locking to control selected versions.

Release version coordinates should be immutable. If a repository allows overwriting a JAR under the same version, the same POM can resolve to different binaries over time. Snapshots and changing modules should be restricted to development environments with clear policies.

### 3.3. Locking Plugins and Build Tools

Plugins are also dependencies of the build process. If versions are not locked, two machines may run the same source using different plugins.

Maven should declare plugin versions in the POM or parent POM, typically via `pluginManagement`. Gradle should specify explicit plugin versions in the `plugins` block or manage them centrally via convention plugins or a version catalog as appropriate.

Use the Maven Wrapper or Gradle Wrapper to pin the build tool version required by the project. The wrapper does not automatically pin the JDK; the toolchain must be managed separately.

### 3.4. Locking the JDK and Compiler Toolchain

The compiler can produce different bytecode and metadata across JDK versions. Declare a Java toolchain or compiler release so the project explicitly states the required environment.

Gradle:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Maven Compiler Plugin:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
~~~

The `release` property defines the Java API level and target bytecode. It does not automatically guarantee that every machine uses the same JDK distribution or the same compiler patch. If strict reproducibility is required, also pin the JDK distribution/version in CI or the build image.

### 3.5. Managing Repositories and Dependency Metadata

A build can differ if a repository changes metadata, snapshots, or artifacts under the same coordinates. You should:

- use managed repositories with an immutable version policy;
- prefer HTTPS and approved dependency sources;
- avoid downloading arbitrary files from URLs without checksums/versions;
- use dependency verification when appropriate;
- store lockfiles or dependency resolution results when supported by the tool;
- avoid depending on artifacts that only exist in one developer's local repository.

### 3.6. Putting All Significant Inputs into the Task Contract

For custom tasks, declare inputs and outputs completely. If a task reads a config file, environment variable, generator version, or schema, the values affecting the result must be represented in the input model or pinned in the build environment.

A task with missing input declarations can be marked up-to-date or produce a cache hit even though the underlying data has changed. That makes the result unreliable.

## 4. Removing Time from Artifacts

Timestamps are a common source of differences because archive formats can store the timestamp of each entry. Packaging the same file at two different times can produce JARs with different checksums.

### 4.1. Normalizing Timestamps in Maven

Maven supports the standard property `project.build.outputTimestamp` to provide a stable timestamp for archive plugins that support it. You can declare a fixed value or a value managed in the release process:

~~~xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

With the Maven JAR Plugin, you can configure:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <outputTimestamp>${project.build.outputTimestamp}</outputTimestamp>
    </configuration>
</plugin>
~~~

The archive plugin must support the `outputTimestamp` property for this configuration to take effect. If the project creates a WAR, ZIP, or assembly using another plugin, check the corresponding timestamp parameter of that specific plugin. Do not assume this property automatically normalizes every file the build produces.

Some workflows use `SOURCE_DATE_EPOCH` as a standard timestamp source. If using this environment variable, pass it to a property supported by the plugin and ensure the value is identical across independent builds.

### 4.2. Normalizing Timestamps in Gradle

Gradle archive tasks provide properties to avoid preserving original file timestamps and to sort entries in a reproducible order:

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

This setting applies to archive tasks extending `AbstractArchiveTask` in the build. Check other archive plugins or custom tasks if they do not use this task type.

`isPreserveFileTimestamps = false` instructs the archive not to keep the original timestamp of each file by default. `isReproducibleFileOrder = true` ensures the entry order in the archive is stable.

### 4.3. Timestamps in File Content

Normalizing archive timestamps is not enough if resource files or generated sources themselves contain the current time.

Non-deterministic example:

~~~java
String buildInfo = "Built at: " + java.time.Instant.now();
~~~

Each run produces different content. If recording build time is needed for traceability, distinguish between:

- provenance metadata external to the artifact or attached to the build run;
- a canonical timestamp fixed for reproducible builds;
- the actual timestamp of the build run, which makes artifacts differ.

Do not put the current time into an artifact if it is not required by the application.

## 5. Stabilizing File Order and Generated Data

A directory can return files in different orders depending on the operating system, filesystem, or run. If a task passes directory traversal results directly into an archive or index file, the output can change.

### 5.1. Sorting Files Before Processing

Kotlin example:

~~~kotlin
val orderedFiles = sourceFiles.sortedBy {
    it.relativeTo(sourceRoot).invariantSeparatorsPath
}
~~~

Use normalized relative paths instead of machine absolute paths. This keeps the order stable and avoids workspace paths appearing in the output.

### 5.2. Not Relying on Un-guaranteed Collection Order

If output is generated from a `Map`/`Set` or query results, sort by an explicit key before serializing. Do not rely on the incidental order of a data structure.

Java example:

~~~java
entries.stream()
    .sorted(Comparator.comparing(Entry::getName))
    .forEach(this::writeEntry);
~~~

If order carries business meaning, define that order in the contract instead of sorting arbitrarily.

### 5.3. Normalizing JSON/YAML/XML

Two files can represent the same data while differing at the byte level due to key order, whitespace, newlines, or how numbers/dates are serialized. If reproducible artifacts are required, the serializer needs canonical configuration or stable formatting rules.

Points to control:

- key/property order;
- UTF-8 encoding;
- LF line endings or a consistent convention;
- number format and decimal separator;
- timezone and date format;
- whitespace, indentation, and trailing newline.

### 5.4. Randomness in Code Generators

A generator may create identifier names, file ordering, or random values. If randomness is needed, use a seed declared as an input. If randomness is not needed, remove it.

Do not use random UUIDs or timestamps to name output files when the name can be determined from stable inputs.

## 6. Controlling the Build Environment

A build can read many environment properties without the author noticing.

### 6.1. Locale and Timezone

Locale can affect number formatting, dates, month names, or string sorting order. Timezone can change generated timestamps or dates.

CI should specify a consistent locale/timezone, such as UTC and a tool-appropriate locale. Better yet, build code should use invariant formats and pass timezones explicitly rather than relying on machine configuration.

### 6.2. Encoding and Line Endings

Standardize on UTF-8 for resources and generated files. You can use `.editorconfig` and `.gitattributes` to enforce encoding/line endings in the repository.

Example `.gitattributes`:

~~~text
*.java text eol=lf
*.kt text eol=lf
*.properties text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
*.sh text eol=lf
*.bat text eol=crlf
~~~

Exact rules depend on the project and script execution platform. The goal is to prevent Git from checking out the same file with different bytes merely because of a machine's line ending configuration.

### 6.3. Paths and Usernames

Do not write absolute paths such as `C:\Users\Alice\workspace\project` or `/home/bob/project` into the artifact. These paths vary by machine and can leak unnecessary information.

If a compiler or generator writes source paths into metadata, check the path mapping/debug info options supported by the tool. Use relative paths or prefix mapping when possible.

### 6.4. Environment Variables

Variables like `USER`, `HOME`, `BUILD_NUMBER`, `CI`, `JAVA_HOME`, or variables set by the pipeline can affect output. List which variables are genuinely required and pass them explicitly.

Do not read all environment variables and dump them into a generated file. If a variable changes the output, it must be treated as an intentional input and recorded in build provenance.

### 6.5. Operating System and Filesystem

Differences between Windows, Linux, and macOS can affect:

- path separators;
- case sensitivity;
- permissions and executable bits;
- symlinks;
- line endings;
- native tools invoked from the build;
- file ordering and compression rules.

If an artifact must be reproducible across OSes, the build must avoid depending on these differences or normalize them. If the artifact contains OS/architecture-specific native components, the reproducibility target must explicitly define the corresponding platform.

## 7. Controlling Compiler, Toolchain, and Plugins

### 7.1. Maven Wrapper and Gradle Wrapper

~~~bash
./mvnw -version
./gradlew --version
~~~

Wrappers allow a project to require a specific build tool version. Commit wrapper scripts and wrapper configuration according to repository conventions. Individual developers should not choose global Maven/Gradle versions independently.

### 7.2. Java Toolchain

Gradle can select the JDK via a toolchain:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Maven can configure the toolchains plugin or manage the JDK in the CI image. Setting `maven.compiler.release` alone does not mean Maven will automatically download and use the same JDK distribution on every machine.

### 7.3. Pinning Plugin Versions

Maven:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Gradle:

~~~kotlin
plugins {
    java
    id("com.example.some-plugin") version "1.2.3"
}
~~~

Illustrative versions should be replaced with versions compatible with the project. What matters is that plugin versions do not silently change between two builds.

### 7.4. Annotation Processors and Generators

Annotation processors can generate code based on metadata, symbol ordering, or compiler version. Pin processor versions and configure a separate processor path. Do not let processors download schemas or read out-of-contract files during compilation.

If a processor generates timestamps or absolute paths, check whether it has a deterministic output option. If not, replace or wrap the generator with a controlled normalization step.

## 8. Maven: Configuring Reproducible Archives

A minimal POM example:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.4.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <outputTimestamp>${project.build.outputTimestamp}</outputTimestamp>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This example locks the compiler plugin, JAR plugin, encoding, release target, and archive timestamp. It is one part of a reproducible build configuration, not a guarantee that the entire build is deterministic.

Other plugins producing ZIPs, WARs, assemblies, generated sources, or metadata must be configured accordingly. Dependency versions, Maven Wrapper, JDK distribution, environment properties, and custom tasks must also be controlled.

## 9. Gradle: Configuring Reproducible Archives

With Gradle, you can normalize order and timestamps for archive tasks:

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Combine this with fixed plugin versions, an explicit toolchain, and dependency locking/verification:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

To create the lock state, run the task appropriate for your project's dependency configuration:

~~~bash
./gradlew dependencies --write-locks
~~~

Gradle dependency verification can use verification metadata files generated and checked according to the project's workflow. Do not assume that having a lockfile alone is sufficient; confirm that dependencies are locked properly and that checksum/signature metadata is reliably managed.

Gradle can produce reproducible archives with the configuration above, but custom tasks must still be deterministic. If a task writes a timestamp into a file, a normalized archive timestamp will not make the file contents identical.

## 10. Dependency Locking and Verification

### 10.1. Dependency Locking

Dependency locking records the resolved dependency versions so subsequent builds select the same versions within the locked configurations.

Gradle can enable locking:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then generate or update the lock state with the appropriate task, for example:

~~~bash
./gradlew dependencies --write-locks
~~~

When the dependency graph changes intentionally, update the lockfile and review the diff as part of the source change.

### 10.2. Maven Dependency Management

Maven can manage versions via `dependencyManagement`, a parent POM, or a BOM. Maven does not use a standard lockfile mechanism like Gradle in all projects. If strict reproducibility is needed, ensure all dependency versions and repository metadata are managed, including transitive dependencies.

Do not use version ranges or dynamic versions in release builds unless there is a policy to lock and verify resolution results.

### 10.3. Gradle Dependency Verification

Gradle dependency verification stores expected checksums or signatures for dependencies in verification metadata. When resolving, Gradle verifies downloaded artifacts against this metadata.

This helps detect modified artifacts or supply sources that do not match trusted values. It complements dependency locking:

- locking controls which versions are selected;
- verification checks the content of downloaded artifacts.

The two mechanisms solve different problems and should be updated in a controlled manner.

## 11. Determinism of Custom Tasks

A custom task can break reproducibility even when standard plugins are well configured.

### 11.1. Declaring Complete Inputs and Outputs

Gradle tasks should declare input files, input properties, and output files/directories. The task action should rely only on the described inputs.

Bad example:

~~~kotlin
tasks.register("generateBuildInfo") {
    doLast {
        val now = java.time.Instant.now()
        file("build/generated/build-info.txt").writeText("Built at $now")
    }
}
~~~

This task reads the current time without declaring it as an input. The output changes on every run and cannot be reproduced.

If a timestamp is genuinely required, derive a canonical timestamp from a fixed input, such as `SOURCE_DATE_EPOCH` or a managed build parameter. If no timestamp is needed, omit it from the content.

### 11.2. Avoiding Implicit State Reads

A task should not silently read:

- undeclared files outside the project;
- arbitrary environment variables;
- changing network data;
- the system clock;
- a developer's home directory;
- external service state.

If those values are needed, bring them into explicit configuration and record them as inputs. If a value cannot be pinned, the task may not be suitable for caching/reproducibility.

### 11.3. Not Writing to a Shared Output from Multiple Tasks

Two tasks writing to the same file can create a race condition. The final result depends on which task writes last or how the filesystem handles it.

Each output should be owned by a single task. If multiple steps are required, create separate intermediate outputs and chain task dependencies in order.

### 11.4. Sorting and Normalizing Output

Generators need to sort inputs, normalize newlines/encoding, and avoid local machine information. If serializing a `Map`/`Set`, define an order. If creating an archive, enable reproducible file order.

### 11.5. Separating Side Effects from Artifact Generation

A task that produces a JAR can be deterministic and cacheable. Tasks that publish to a repository or send notifications are external side effects and should not be treated as work that can be skipped via caching.

Separate:

- generating the artifact from deterministic inputs;
- verifying the artifact;
- publishing/promoting the artifact under separate permissions and workflows.

## 12. Reproducible Artifacts Do Not Mean Environment-Independent Builds

Some products legitimately depend on the platform. For example, a native executable or image for ARM64 differs from one for x86_64. In that case, the goal is not to produce the exact same binary across all architectures, but to reproduce within each defined target platform.

Explicitly document the build target:

- OS and architecture;
- JDK/toolchain;
- native compiler and linker;
- container base image;
- dependent libc or runtime;
- allowed build configuration variables.

A Linux x86_64 native artifact can be reproducible within a locked Linux x86_64 environment, but cannot be expected to be byte-for-byte identical to a macOS ARM64 artifact.

## 13. Container Images and Reproducibility

If the application is distributed as a container image, reproducibility requires controlling more layers than a JAR:

- the base image must be locked by digest instead of only a mutable tag;
- package managers and OS packages need explicit versions;
- the build context must be deterministic;
- file copies and timestamps should be normalized where possible;
- build arguments and environment must be recorded;
- image layers and metadata must be controlled.

Example Dockerfile with a base image pinned by digest:

~~~dockerfile
FROM eclipse-temurin:21-jre@sha256:<approved-digest>
WORKDIR /app
COPY build/libs/inventory-service.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The digest here is an illustrative placeholder; use the actual digest approved by the organization. Locking only the base image is not enough if the build also installs unpinned packages or downloads mutable files over the network.

Container images have metadata and layer digests. Two images can differ due to timestamps or config metadata even if the application JAR inside is identical. If reproducibility at the image level is required, the image build process must also be controlled.

## 14. How to Verify Byte-for-Byte Reproducible Artifacts

A practical verification requires two independent builds, ideally in two clean workspaces with the same described environment.

### 14.1. Building from Two Clean Workspaces

Conceptual workflow:

1. Check out the same commit into workspace A.
2. Check out the same commit into workspace B.
3. Use the same wrapper, JDK/toolchain, dependency locks, and configuration.
4. Build the artifact in both workspaces.
5. Compute SHA-256 for each artifact.
6. Compare checksums.
7. If they differ, compare archive structure and internal contents.

Example:

~~~bash
./mvnw clean verify
sha256sum target/inventory-service-1.4.0.jar
~~~

Or Gradle:

~~~bash
./gradlew clean build
sha256sum build/libs/inventory-service-1.4.0.jar
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash target/inventory-service-1.4.0.jar -Algorithm SHA256
~~~

Run the command appropriate for the artifact and workspace being verified.

### 14.2. Comparing Checksums

Linux/macOS:

~~~bash
sha256sum build-a/app.jar
sha256sum build-b/app.jar
~~~

Windows:

~~~powershell
Get-FileHash build-a/app.jar -Algorithm SHA256
Get-FileHash build-b/app.jar -Algorithm SHA256
~~~

If the hashes match, the two files have identical content according to SHA-256. If the hashes differ, investigate rather than immediately concluding the bytecode differs.

### 14.3. Comparing Archive Contents

A JAR is a ZIP archive. You can list its entries:

~~~bash
jar --list --file app.jar
~~~

Extract both files into separate directories and compare:

~~~bash
mkdir extracted-a extracted-b
unzip -q build-a/app.jar -d extracted-a
unzip -q build-b/app.jar -d extracted-b
diff -ru extracted-a extracted-b
~~~

If the extracted files are identical but the JAR checksums differ, the difference may lie in archive metadata, timestamps, compression, or entry order. If internal files differ, continue identifying which class, resource, or manifest differs.

### 14.4. Diff Analysis Tools

Tools like `diffoscope` can inspect two archives and pinpoint differences in metadata, internal files, or binary content. This tool is useful when archives are complex and manual comparison is time-consuming.

Comparison results should be saved alongside the build record if reproducibility is a release requirement. Deep analysis does not need to run on every daily build; it can run in periodic verification or release pipelines.

## 15. Classifying Differences When Hashes Do Not Match

When two artifacts have different checksums, classify the difference:

| Observed Difference | Cause to Investigate |
|---|---|
| Only ZIP/JAR timestamps differ | Archive timestamps are not normalized |
| Entry order differs | File collection or archive task lacks stable ordering |
| Manifest differs | Version, build number, timestamp, or environment property |
| Resources differ | Filtering, encoding, line endings, or environment variables |
| Class files differ | JDK/compiler, annotation processor, debug info, or input source |
| Dependency JARs differ | Dynamic version, mutable snapshot, or repository change |
| Generated files differ | Generator version, time, random seed, or input order |
| Permissions differ | OS/filesystem or how file modes are packaged |
| Only container image differs | Base image, layer metadata, timestamp, or image config |

If a difference is intentional, record the reason and the input that changed the artifact. If unintentional, eliminate the source of variation and re-run verification.

## 16. Build Once and Promote the Same Artifact

One way to reduce risk between test and production is to build the artifact once, test it, publish it with an immutable version, and promote that exact file through environments.

~~~text
Commit
  |
  v
Build artifact
  |
  v
Test exact artifact
  |
  v
Publish immutable version
  |
  +----> Deploy staging
  |          |
  |          v
  |       Acceptance test
  |
  +----> Promote same artifact to production
~~~

If each environment runs a rebuild, the artifact can differ due to properties, dependencies, timestamps, or environment. In that case, passing in staging does not prove the production binary is identical to the tested binary.

Prefer externalizing environment configuration so the same artifact runs across multiple environments. If separate per-environment artifacts must be built, use distinct versions/metadata and record the build configuration.

## 17. Provenance, Checksums, Signatures, and SBOM

Reproducibility is one part of the software supply chain, but it does not replace other forms of evidence.

### 17.1. Checksums

A checksum confirms whether a file's content matches a recorded hash value. It is useful when transferring artifacts between CI, repositories, and deployment environments.

If an attacker can replace both the artifact and the checksum file on the same untrusted channel, a standalone checksum does not verify the publishing source.

### 17.2. Digital Signatures

Digital signatures help verify that an artifact was signed by the corresponding key and that its content has not been altered since signing. Consumers must know which public keys are trusted and how to verify signatures.

A signature does not by itself guarantee that source code is safe; it proves linkage to the signing key and content integrity.

### 17.3. Build Provenance

Provenance records which system created the artifact, from which source revision, using which builder/toolchain, and with which parameters. This information aids traceability and incident investigation.

A good provenance record may contain:

- repository and commit;
- build run ID;
- builder identity;
- JDK/build tool/plugin versions;
- dependency lock/verification state;
- important build parameters;
- digest of the output artifact.

Provenance does not mean the artifact is reproducible. It describes the origin of a build; reproducibility allows another party to recreate and cross-check the result.

### 17.4. SBOM

A Software Bill of Materials lists the software components included in a product, typically including dependencies, versions, and related metadata. An SBOM helps with inventory, vulnerability analysis, and governance requirements.

An SBOM must be bound to the exact artifact/version/digest. If a rebuild produces a different artifact, it must be clear which binary the SBOM belongs to.

## 18. Process for Implementing Reproducible Builds in a Team

A practical roadmap:

1. **Choose the artifact to reproduce:** e.g., release JAR, WAR, or container image.
2. **Define the target environment:** OS, architecture, JDK, and runtime.
3. **Lock source revision:** use a specific commit/tag.
4. **Lock dependencies:** explicit versions, lockfile/BOM, and dependency verification.
5. **Lock toolchain:** Maven/Gradle Wrapper, JDK, compiler, and plugin versions.
6. **Normalize environment:** locale, timezone, encoding, line endings, and environment variables.
7. **Normalize archives:** timestamps, entry order, permissions, and metadata.
8. **Make tasks deterministic:** eliminate implicit time/randomness, sort inputs, and declare inputs/outputs.
9. **Build in clean CI:** avoid local artifacts or unmanaged state.
10. **Rebuild independently:** use a different workspace or runner with the same locked inputs.
11. **Compare digests:** confirm byte-for-byte identity.
12. **Investigate differences:** use archive listing, extraction, or `diffoscope`.
13. **Store provenance:** link the digest to source, toolchain, and build record.
14. **Promote the exact artifact:** deploy the file that was tested and verified.

You do not need to achieve byte-for-byte reproducibility in a single step. Start by locking dependencies/toolchains, normalizing archives, and removing timestamps; then address custom tasks and harder-to-control components.

## 19. Common Misconceptions

### 19.1. Same Commit Means Same Artifact

Not true if dependencies, plugins, JDK, timestamps, environment, or repository metadata change. A commit only locks the source revision; it does not automatically lock all build inputs.

### 19.2. Two Successful Builds Mean Reproducible

Two builds succeeding only proves both runs completed. To check byte-for-byte reproducibility, compare the artifacts or checksums.

### 19.3. Identical Checksums Prove the Source Is Safe

Identical checksums prove two files have the same content under the chosen hash. They do not prove the source is free of malicious code, the builder is trustworthy, or the chosen dependencies are safe.

### 19.4. Enabling Build Cache Is Enough

The cache only reuses results based on declared inputs/outputs and cache keys. Non-deterministic tasks or under-declared inputs can still cause the cache to return wrong results or produce different artifacts on real execution.

### 19.5. Only JAR Timestamps Need to Be Normalized

Archive timestamps are only one source of variation. File contents, manifests, generated code, dependencies, compression, permissions, and environment can still cause artifacts to differ.

### 19.6. Using the Same Dependency Version Is Enough

Versions can be overwritten in a repository, snapshots can change, or transitive metadata can differ. Repository policies, locking/verification, and artifact integrity are needed.

### 19.7. Reproducible Build Means Building on Any OS Produces the Same File

Not necessarily. Native artifacts depend on OS/architecture. The target platform must be defined; reproducibility is evaluated between builds with the same target and inputs.

## 20. Hands-on Exercises

### Exercise 1 — Compare Two Consecutive JAR Builds

Create a small Java project, build the JAR twice at different times, and compute SHA-256. If the hashes differ, list archive contents and find entries with differing timestamps or metadata.

### Exercise 2 — Normalize Gradle Archives

Add the configuration:

~~~kotlin
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Rebuild twice and compare checksums. If they still differ, extract the archives and compare file contents.

### Exercise 3 — Normalize Maven JAR

Declare `project.build.outputTimestamp` and configure the Maven JAR Plugin to use that value. Run `clean package` in two workspaces and compare SHA-256.

### Exercise 4 — Detect Dynamic Versions

Try declaring a dynamic dependency version in a test project. Inspect the dependency report at two different times or after a new version is published to the repository. Switch to an explicit version/locking and compare results.

### Exercise 5 — Remove Time from Generated Files

Create a task that generates build info with the current timestamp. Build twice and compare output. Then remove the timestamp or pass a fixed timestamp as an input. Verify whether the task produces the same output.

### Exercise 6 — Build Independently in Two Workspaces

Check out the same commit into two different directories. Using the locked wrapper and toolchain, build the artifact in both places, then compare checksums. If they differ, check absolute paths, environment, file order, and archive metadata.

### Exercise 7 — Verify the Exact Artifact Is Deployed

Design a conceptual pipeline for build, test, publish, and deploy. Compute the checksum after testing and before deployment. Confirm the deploy stage uses the exact tested file without rebuilding to create a new artifact.

## 21. Self-Check Questions

1. How does a repeatable build differ from a byte-for-byte reproducible build?
2. What must a deterministic task satisfy?
3. Does the build cache guarantee byte-for-byte reproducible artifacts?
4. Why can the same commit still produce two JARs with different checksums?
5. How do ZIP/JAR timestamps affect checksums?
6. What is Maven `project.build.outputTimestamp` used for?
7. What do Gradle `preserveFileTimestamps` and `reproducibleFileOrder` control?
8. Why must the JDK, build tool, plugins, and dependencies be locked?
9. How does dependency locking differ from dependency verification?
10. Which environment variables can cause output to change?
11. Why must custom tasks declare complete inputs and outputs?
12. How do you eliminate differences caused by file order or `Map`/`Set` iteration?
13. Why does building once and promoting the same artifact increase reliability?
14. What do checksums, digital signatures, provenance, and SBOMs prove?
15. How do you check whether two artifacts differ in archive metadata or internal content?

Once you understand the sources of variation and know how to lock inputs, normalize archives, design deterministic tasks, and compare checksums, you can move toward a build process that others can independently reproduce. Byte-for-byte reproducible artifacts help teams verify that the released binary is the exact binary that was tested, improve traceability, and strengthen confidence in the software supply chain.
