# How Timestamps, File Order, and Machine Paths Affect Artifacts

A Java project can build successfully multiple times yet produce a JAR file with a different checksum each time. The source code has not changed, dependencies have not changed, the build command is identical, yet the archive still differs because entry timestamps, file ordering, environment info, or machine paths leaked into the output.

This is a **reproducibility** issue. A reproducible build must produce the same result when the same controlled inputs are provided. For byte-for-byte reproducible builds, two builds must produce artifacts with identical byte contents, typically confirmed via checksums.

Timestamps, file order, and machine paths are three easily overlooked sources of divergence:

- Archives can store the modification time of each entry. Packaging at two different times produces different bytes even when file contents have not changed.
- Files can be added to an archive in directory traversal order or unstable collection order.
- Absolute paths, usernames, hostnames, or workspace directories can be written into manifests, auto-generated resources, debug metadata, or configuration files.

These differences complicate artifact comparison, caching, signature verification, incident investigation, and proving an artifact was built from reviewed source. This lesson focuses on identifying and controlling them in a Java build workflow.

## 1. What Is a Reproducible Build?

A reproducible build is a process of producing artifacts that can be recreated from the same defined set of inputs. The input set usually includes:

- Source code and resources at a specific revision.
- Build scripts, plugins, and build tool version.
- JDK/compiler/toolchain version.
- Resolved dependencies and metadata.
- Build configuration passed in.
- External tools, generators, and execution environment affecting output.

If all inputs are controllable and build steps do not depend on arbitrary machine state, the artifact can be created repeatedly.

### 1.1. Reproducible vs. Succeeding Twice

Two builds both returning exit code `0` only show that both completed. They do not prove they produced the same artifact.

Example:

```text
Build 1: application.jar  SHA-256 = a1b2...
Build 2: application.jar  SHA-256 = c3d4...
```

If checksums differ, identify which part of the archive changed. It might only be timestamps or ZIP entry ordering, or it might be genuinely different class/resource contents.

### 1.2. Two Levels of Verification

| Level | What to Confirm | Example |
|---|---|---|
| Functional repeatability | Artifacts from different builds behave equivalently per tests | Same endpoint returns same result given same config/test data |
| Byte-for-byte reproducibility | Artifacts have identical bytes | SHA-256 of two JARs are equal |

A project may need both. Functional tests do not catch every binary difference; identical checksums do not prove the application behaves correctly. The two forms of evidence complement each other.

## 2. Timestamps Inside Archives

JARs and WARs are based on the ZIP format. Each entry in an archive carries metadata, which may include modification time. If the packaging tool writes the actual timestamp of source files into the archive, packaging the same file at two different times can yield two different archives.

Example:

```text
Build A:
  com/example/Application.class  2026-11-13 08:00:00

Build B:
  com/example/Application.class  2026-11-13 08:15:00
```

Bytecode can be identical, yet entry timestamps differ. Because that metadata resides inside the ZIP file, the entire JAR gets a different checksum.

### 2.1. File Timestamps vs. Archive Timestamps

Distinguish between:

- **Entry timestamp:** time stored for each individual file inside the JAR/ZIP.
- **Filesystem timestamp:** modification time of a file on disk before packaging.
- **Build timestamp:** time the build process started or finished.
- **Timestamp embedded in content:** time strings written into properties, manifests, generated sources, or resources.

Normalizing only archive entry timestamps is not enough if the build still writes the current time into file contents.

### 2.2. Resolution and Timezone

The traditional ZIP format has time representation limits, typically using DOS timestamps with two-second granularity and not storing timezone as a full UTC instant. Packaging tools may normalize, convert, or store extra metadata depending on format/implementation.

Consequently, the same instant can be represented differently if tools handle timezones differently. Use the same toolchain and stable archive configuration; do not rely on the machine's default timezone.

### 2.3. Normalizing Timestamps

A common approach is to set entry timestamps to a fixed value or a value derived from the source revision. When inputs do not change, archive metadata does not change either.

Do not use the current build time as the timestamp for entries if the goal is byte-for-byte reproducibility across builds. If knowing when a pipeline ran is needed, record it in CI metadata/logs or provenance outside the artifact instead of embedding an ever-changing value inside the JAR.

## 3. File Order in Archives

A JAR is an archive containing many entries. Two archives with the same set of files and identical content per file can still differ at the byte level if entry ordering differs.

Example:

```text
Archive A:
  META-INF/MANIFEST.MF
  com/example/Application.class
  com/example/OrderService.class
  application.properties

Archive B:
  META-INF/MANIFEST.MF
  application.properties
  com/example/OrderService.class
  com/example/Application.class
```

If the packaging tool traverses files in filesystem order or an unsorted collection order, the order can change between machines or builds. The ZIP central directory and entry data are written in that order, so archive checksums differ.

### 3.1. Why Can Directory Traversal Order Be Unstable?

Order returned by the filesystem, directory traversal APIs, or collections can depend on OS, filesystem, how files were created, and tool implementation. Do not assume `listFiles()` or a file tree always returns results alphabetically.

A custom task can accidentally create an archive or index by iterating an unsorted file list:

```groovy
def files = fileTree('src/main/resources').files

tasks.register('writeResourceIndex') {
    doLast {
        // If file order is unstable, index content can differ.
        file('build/resource-index.txt').text = files.collect { it.name }.join('\n')
    }
}
```

If order matters for the output, sort explicitly:

```groovy
def orderedFiles = fileTree('src/main/resources').files.sort {
    it.relativePath
}
```

Gradle's archive tasks have dedicated properties to request reproducible entry ordering. Custom tasks must define ordering and content normalization themselves.

### 3.2. File Order Can Affect Generated Content

It is not only archives that differ. If a generator iterates a list of files and writes that list into a resource, unstable order will change the resource content itself.

Example generator creating a registry from multiple config files:

```groovy
def configFiles = fileTree('config/modules').matching {
    include '*.yml'
}.files.sort { it.name }

tasks.register('generateModuleRegistry') {
    inputs.files(configFiles)
    outputs.file(layout.buildDirectory.file('generated/module-registry.txt'))

    doLast {
        def output = layout.buildDirectory
            .file('generated/module-registry.txt').get().asFile
        output.parentFile.mkdirs()
        output.text = configFiles.collect { it.name }.join('\n') + '\n'
    }
}
```

Sorting ensures the generator produces the same content when the set of files does not change. Use stable relative paths instead of machine absolute paths.

## 4. Absolute Paths and Machine Information Can Leak into Artifacts

Workspace paths usually differ on each machine:

```text
Machine A: C:\work\orders\project
Machine B: D:\agents\job-42\project
Linux CI: /home/runner/work/project
```

If a build writes one of these paths into an artifact, two builds from the same source can produce different contents. The artifact may also expose usernames, internal directory structures, or hostnames.

Commonly affected places:

- Generated `build-info.properties` or similar resources.
- Manifest entries added automatically by plugins.
- JSON/YAML files containing build metadata.
- Generated sources recording input directory names.
- Launch scripts or packaging configurations.
- Native libraries/debug symbols created by external tools.
- Reports or index files accidentally included in the archive.

### 4.1. Do Not Embed `user.dir` or `user.home` in Artifacts

Bad practice example:

```groovy
tasks.register('generateBuildInfo') {
    outputs.file(layout.buildDirectory.file('generated/build-info.properties'))

    doLast {
        def output = layout.buildDirectory
            .file('generated/build-info.properties').get().asFile
        output.parentFile.mkdirs()
        output.text = "workspace=${project.projectDir.absolutePath}\n"
    }
}
```

`project.projectDir.absolutePath` depends on checkout location. Two different build machines will write two different strings into the resource.

If you only need a module identifier, write a stable logical value:

```groovy
tasks.register('generateBuildInfo') {
    outputs.file(layout.buildDirectory.file('generated/build-info.properties'))

    doLast {
        def output = layout.buildDirectory
            .file('generated/build-info.properties').get().asFile
        output.parentFile.mkdirs()
        output.text = "module=${project.name}\nversion=${project.version}\n"
    }
}
```

Module name and version can be stable if they are managed project inputs. Do not record checkout paths, home directories, or usernames unless the product explicitly requires it and accepts that the artifact is no longer byte-for-byte reproducible.

### 4.2. Source Paths in Debug Metadata

Java class files can contain debug info such as source file names, line numbers, and local variable tables. These attributes are useful for debuggers and stack traces.

Typically, the `SourceFile` attribute in a class file stores the source filename, not necessarily the full absolute path. However, different compilers, other JVM languages, annotation processors, or generators may write extra path information into their own metadata. Native code and external tool debug symbols may store full build paths.

Therefore, do not assume every Java class file contains an absolute source path, nor assume an artifact cannot leak paths. When security or strict reproducibility is required, inspect actual class/resource/debug metadata.

Inspect class attributes with:

```bash
javap -v -classpath build/classes/java/main com.example.Application
```

Look for `SourceFile`, `LineNumberTable`, `LocalVariableTable`, and extended attributes. For artifacts containing native binaries, use the platform's corresponding tools to inspect debug paths.

## 5. Other Sources of Nondeterminism That Often Accompany Timestamps and Paths

Timestamps, file order, and machine paths are often only part of the problem. The following sources can also cause artifacts to change:

| Source | Example | How to Control |
|---|---|---|
| Build timestamp | Writing `2026-11-13T08:00:00Z` into resources | Omit from artifact or use fixed/revision-derived value |
| Hostname/username | Writing `builder-17`, `alice` into manifest | Do not embed machine info in artifact |
| Random value | Fresh UUID generated per build | Use a deterministic seed if mock data is truly needed |
| Locale/timezone | Formatting dates or numbers per machine | Set locale/timezone explicitly |
| Encoding/line ending | Resources generated differently on Windows vs. Linux | Use UTF-8 and LF per repository convention |
| Dynamic dependencies | `1.+`, SNAPSHOT, or changing modules | Use explicit versions, locking, and verification |
| Different toolchain | Different JDK/plugin versions | Pin wrapper, plugins, and JDK toolchain |
| Different compression | Different compressor/version/level | Use stable tool configuration |
| Permissions/mode | ZIP entries carrying different modes | Normalize file modes and packaging process |
| Unstable generator | Generating files in non-deterministic map order | Sort inputs and normalize outputs |
| Git state | Recording branch, dirty flag, or changing commits | Control revision and how metadata is retrieved |

A build is only reproducible if all factors affecting output are deterministic or eliminated.

## 6. Normalizing Archives in Gradle

Gradle archive tasks such as `Jar`, `War`, `Zip`, and `Tar` inherit properties from `AbstractArchiveTask`.

Two key properties for reproducibility:

- `preserveFileTimestamps`: whether to preserve filesystem timestamps for each file in the archive.
- `reproducibleFileOrder`: whether to sort files in the archive in a reproducible manner.

Configure globally:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Or configure a specific task:

```groovy
tasks.named('jar') {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Meaning:

- `preserveFileTimestamps = false` instructs Gradle not to preserve original file timestamps as archive metadata.
- `reproducibleFileOrder = true` requests a stable entry order rather than depending on source traversal order.

These are key settings for reproducible JARs/ZIPs. Depending on the Gradle version, some defaults may already lean toward reproducibility; declaring them explicitly in shared build logic communicates intent and avoids relying on differing defaults across toolchains.

### 6.1. Kotlin DSL

In `build.gradle.kts`:

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Kotlin DSL uses Kotlin-style property setter syntax for Gradle's boolean properties.

### 6.2. Stable Archive Names

Beyond timestamps and entry ordering, ensure artifact names are stable:

```groovy
tasks.named('jar') {
    archiveBaseName.set('order-service')
    archiveVersion.set(project.version.toString())
    archiveClassifier.set('')
    archiveExtension.set('jar')
}
```

Do not use the current time or workspace path to construct `archiveFileName`. If a build number is needed for traceability, treat it as an intentional input and recognize that artifacts from two different build numbers will differ.

### 6.3. Custom Tasks Must Stabilize Their Own Output

Archive properties only control Gradle's archive tasks. They do not automatically normalize content produced by custom tasks.

For example, a custom task writing a file list must:

- Sort inputs before writing.
- Use normalized relative paths.
- Choose a fixed encoding.
- Use a fixed line ending.
- Omit timestamps or hostnames if unnecessary.
- Declare inputs/outputs so Gradle tracks them accurately.

If a custom task creates a ZIP itself using a Java library or external tool, that task itself must set entry timestamps, entry order, and metadata using stable rules.

## 7. Normalizing Archives in Maven

Maven Archiver and packaging plugins support the `project.build.outputTimestamp` property to produce archives with a fixed output timestamp. This property is used by many modern Maven plugins.

Example in `pom.xml`:

```xml
<properties>
  <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

The value in the example is a fixed timestamp for illustration. A project can choose a deterministic value according to its reproducible build policy, such as the source revision's timestamp if the pipeline supplies it consistently. Do not use the current time if two builds of the same revision should yield the same archive.

With the Maven JAR Plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-jar-plugin</artifactId>
      <version>3.4.2</version>
    </plugin>
  </plugins>
</build>
```

The plugin uses Maven Archiver to create the JAR and reads `project.build.outputTimestamp` when the plugin/archiver version supports it. Plugins generating WARs, source archives, or distributions must also be checked individually; do not assume one property guarantees control over every third-party plugin.

### 7.1. Choosing a Timestamp from the Source Revision

Some workflows extract the commit timestamp of the revision being built to use as `outputTimestamp`. If the same commit is rebuilt, the value stays the same.

Conditions to ensure:

- CI reads the timestamp from the specific commit, not the job run time.
- Checking out the same commit does not alter the timestamp.
- Same timezone/format when passing to Maven.
- The build does not embed a different timestamp from another plugin or generated resource.

If a repository allows amending/rebasing commits, the commit timestamp may change with the new revision. That makes sense because the source revision itself changed.

### 7.2. Pinning Plugin Versions

Packaging plugins can change how they write metadata, entry order, or compression between versions. Therefore, Maven builds should declare plugin versions explicitly rather than relying on implicit versions from the environment or super POM.

The example above pinned the `maven-jar-plugin` version. Other plugins such as WAR, Assembly, Shade, or documentation plugins also need their versions managed in `pluginManagement` or corresponding configuration.

## 8. Machine Paths in Generated Resources and Build Metadata

Some plugins generate build info files containing version, commit, time, branch, or repository state. This data is useful for diagnostics, but if it contains machine-varying values, the artifact is no longer reproducible.

Example unstable resource:

```properties
build.version=2.4.0
build.time=2026-11-13T08:45:00Z
build.user=alice
build.host=ci-agent-12
build.directory=/home/runner/work/order-service
```

Whereas more stable metadata might be:

```properties
build.version=2.4.0
build.commit=7f1a2b3c...
```

The commit hash identifies the source revision; version and commit are intentional inputs. If provenance requires build time, store the time in an attestation or CI metadata outside the artifact, or explicitly accept that the artifact is not byte-for-byte reproducible because time is part of the output.

### 8.1. Do Not Use Absolute Paths in Manifest `Class-Path`

A JAR manifest's `Class-Path` can reference dependencies relative to the JAR's location. Do not write absolute build-machine paths:

```text
Class-Path: /home/runner/work/app/lib/dependency.jar
```

This path fails on another machine and ties the artifact to the workspace. Use relative URLs/paths matching the distribution layout, for example:

```text
Class-Path: lib/dependency.jar
```

Also ensure dependencies are distributed in the corresponding location.

### 8.2. Do Not Write Build Paths into Generated Source

Code generators may put template or workspace paths into generated source for debugging. If paths change per machine, compiled bytecode changes too.

Pass a logical root or relative path to the generator. If source info is needed, record relative paths from the project root or source revision, not absolute checkout paths.

## 9. Locale, Timezone, Encoding, and Line Endings

Two machines can produce different outputs even with identical source and dependencies if the build program relies on default locale or timezone.

Date formatting example:

```java
DateTimeFormatter formatter = DateTimeFormatter.ofPattern("dd MMMM yyyy");
String text = formatter.format(LocalDate.of(2026, 11, 13));
```

Output can differ by the JVM's default locale. If output must be stable, specify the locale:

```java
DateTimeFormatter formatter = DateTimeFormatter
    .ofPattern("uuuu-MM-dd", Locale.ROOT);
```

For absolute instants, use an explicit timezone such as UTC instead of the machine's default timezone.

### 9.1. Encoding

When writing text output, specify UTF-8 rather than relying on the OS/JVM default charset:

```java
Files.writeString(
    outputPath,
    content,
    StandardCharsets.UTF_8
);
```

If a generator uses `File.text` or APIs depending on default charset, check configuration and runtime version. For reproducible builds, encoding must be part of the input contract.

### 9.2. Line Endings

Windows typically uses CRLF; Linux/macOS typically uses LF. If resources are created using `System.lineSeparator()` or tools using host line endings, the same logical content can have different bytes.

If output needs normalization, use LF explicitly and configure `.gitattributes` for text files in the repository. Do not apply line-ending conversion to binary files or custom-formatted files.

## 10. Order of Collections, Maps, and Generator Data

Build logic may iterate over a `Map`, `Set`, filesystem listing, or API result. If iteration order is not guaranteed, generated output can vary.

Example that should not depend on map order:

```groovy
def settings = [
    database: 'enabled',
    cache: 'enabled',
    metrics: 'disabled'
]

def generated = settings.collect { key, value ->
    "${key}=${value}"
}.join('\n')
```

If order is part of the output contract, sort keys:

```groovy
def generated = settings.keySet().sort().collect { key ->
    "${key}=${settings[key]}"
}.join('\n') + '\n'
```

Similarly, when retrieving results from an API or database, sort by a stable key before writing into an artifact. Do not rely on incidental response ordering.

## 11. Nondeterminism from Generated Metadata and Annotation Processors

Annotation processors, code generators, and plugins can write build information into sources or resources. Sources to inspect:

- Build time or file generation time.
- Hostname and username.
- Absolute source paths.
- Element order from filesystems or collections.
- Random IDs or UUIDs.
- Default locale/timezone.
- Dynamically resolved dependency versions.
- Processor/plugin registration order.

A well-behaved generator takes explicit inputs, creates deterministic outputs, and declares inputs/outputs to the build tool. If a generator needs time, a seed, or an environment variable, declare it as an intentional input and decide whether that value should affect the artifact.

If output only needs revision info, pass the commit hash or defined version from CI. Avoid letting a generator run `date`, read `hostname`, or capture `user.dir` without an explicit requirement.

## 12. Controlling the Build Environment

Even when archive tasks normalize timestamps and file order, different toolchains can still produce different bytes.

Control:

- Gradle Wrapper/Maven Wrapper version.
- JDK vendor and version when strict reproducibility is required.
- Compiler options and encoding.
- Plugin versions.
- Dependency versions and repository sources.
- Locale, timezone, and environment variables affecting output.
- External tools such as `protoc`, Node, native compilers, or asset bundlers.
- Container image/build environment when identical environments are needed across builds.

With Gradle Java toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

The toolchain pins the language version, though if byte-for-byte identity is required across environments, also control vendor/implementation and how the JDK is distributed per project policy.

With Maven Compiler Plugin, declare an appropriate `release` and pin the plugin version. Setting only `source`/`target` does not necessarily lock all compiler behavior or the running JDK.

## 13. Comparing Artifacts by Checksum

After producing two artifacts, use SHA-256 to compare them.

Linux:

```bash
sha256sum build-a/libs/application.jar build-b/libs/application.jar
```

macOS:

```bash
shasum -a 256 build-a/libs/application.jar build-b/libs/application.jar
```

Windows PowerShell:

```powershell
Get-FileHash .\build-a\libs\application.jar -Algorithm SHA256
Get-FileHash .\build-b\libs\application.jar -Algorithm SHA256
```

If both hashes match, the two files have identical byte contents given SHA-256's negligible collision probability. If they differ, analyze further rather than immediately concluding the source changed.

### 13.1. Comparing Entry Lists

List archive entries:

```bash
jar tf build-a/libs/application.jar > entries-a.txt
jar tf build-b/libs/application.jar > entries-b.txt
diff -u entries-a.txt entries-b.txt
```

If entry lists differ in order, the issue may lie in archive ordering. If entries are missing/extra, find the task or input causing the difference.

### 13.2. Comparing ZIP Metadata

Use `zipinfo -v` or an equivalent ZIP utility to inspect timestamps, compression methods, and entry metadata. When suspecting timestamps, check the times of the same entry across both archives.

Example:

```bash
zipinfo -v build-a/libs/application.jar
zipinfo -v build-b/libs/application.jar
```

### 13.3. Comparing Extracted Contents

Extract both archives into separate directories, then compare files by relative path:

```bash
mkdir extracted-a extracted-b
unzip -q build-a/libs/application.jar -d extracted-a
unzip -q build-b/libs/application.jar -d extracted-b
diff -ru extracted-a extracted-b
```

If extracted contents match while JAR checksums differ, the cause may be archive metadata, entry order, compression, or other ZIP metadata. If contents differ, continue pinpointing which file changed.

## 14. Process for Checking Reproducibility Across Two Clean Workspaces

To test whether machine paths have an effect, build the same commit in two different checkout directories.

Example:

```text
Workspace A: /tmp/build-a/project
Workspace B: /tmp/build-b/project
```

Workflow:

1. Check out the same commit into both workspaces.
2. Use the same Gradle/Maven Wrapper and same JDK/toolchain.
3. Use the same dependency lock/verification metadata.
4. Delete stale outputs or use fresh workspaces.
5. Disable caching if the goal is verifying independent output generation.
6. Run the same task and parameters.
7. Compare artifact checksums.
8. If they differ, compare entry lists, metadata, and extracted contents.
9. Inspect generated resources, manifest, and debug metadata for paths/times.

Do not use two workspaces with differing source or dependency states and conclude the build is non-reproducible. First confirm inputs are equivalent.

### 14.1. Re-Running Tasks Instead of Reusing Outputs

With Gradle, you can use:

```bash
./gradlew clean build --no-build-cache --rerun-tasks
```

`clean` removes stale project outputs, `--no-build-cache` avoids restoring outputs from the build cache, and `--rerun-tasks` forces tasks to re-execute. These options are useful when checking the ability to recreate artifacts, though they make builds slower.

With Maven:

```bash
mvn clean verify
```

Maven does not have an equivalent default task build cache under the same model as Gradle. You still need to control the dependency cache, plugin versions, and external inputs.

### 14.2. Checking on Another Machine or Container

Building in a container pinned by image digest helps control the JDK, OS packages, and external tools. However, containers do not automatically guarantee reproducibility if the build still embeds timestamps, mount paths, random values, or dynamic dependencies.

To test the impact of host paths, mount the same source at different locations or build in two different checkout paths. If the artifact changes, find the components writing absolute paths or environment info.

## 15. Reading and Eliminating Sources of Divergence in JARs

When checksums differ, analyze in order:

1. **Entry list:** do both have the same filenames and count?
2. **Entry order:** same files, different order?
3. **Timestamp:** do entry timestamps differ?
4. **Compression:** same content, different compression method/level?
5. **Manifest:** are build time, `Created-By`, or metadata changing?
6. **Resources:** do generated properties/JSON/YAML contain host/path/time?
7. **Class files:** do bytecode, debug metadata, or compiler outputs differ?
8. **Dependencies:** were different versions or artifacts resolved?
9. **Toolchain:** are JDK, plugins, generators, or OS tools different?
10. **Archive metadata:** do file permissions, extra fields, or central directory differ?

Do not merely compare JAR files by renaming or patching timestamps externally. Fix the root cause in the build so every artifact creation yields a stable result.

## 16. Timestamps in Artifacts and Provenance

Some organizations want artifacts to record the build time for incident investigation. This can conflict with byte-for-byte reproducibility if the timestamp changes per run.

You can separate the two needs:

- **Reproducible artifact:** content built from source revision and controlled inputs; no fluctuating job run time embedded.
- **Build provenance:** information on who/which build system built the artifact, when, source revision, workflow, and environment stored in verifiable attestations or CI metadata.

If the project requires embedding a timestamp inside the artifact, designate a stable timestamp source—such as the source revision's timestamp—and document that reproducibility is scoped to the same revision. Do not simultaneously require the artifact to hold the current time while expecting two builds at different times to be byte-for-byte identical.

## 17. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Same source, different JAR checksums | Entry timestamps or archive metadata changed | Normalize timestamps and inspect ZIP metadata |
| Same file list, different JAR | Entry order or compression differs | Enable reproducible file order, control compression tool |
| Windows and Linux builds give different resources | Line endings, encoding, locale, or filesystem order | Normalize UTF-8/LF, locale, and sort inputs |
| Artifact contains `/home/runner/...` paths | Generated metadata or debug/tool output records workspace path | Use relative paths or remove machine info from artifact |
| Artifact contains username/hostname | Task/plugin writes runner or build machine info | Remove from output or move to external provenance |
| `build-info.properties` differs across two builds | Timestamp, branch, dirty flag, or commit metadata changed | Choose stable metadata and declare inputs explicitly |
| JAR has same content, different hash | ZIP timestamps, entry order, extra fields, or compression differ | Compare archive metadata and normalize archive tasks |
| Builds differ despite normalized archives | Bytecode/resources/dependencies genuinely differ | Compare extracted files, toolchain, and dependency graph |
| Gradle task uses cache for stale result | Task inputs under-declared or build cache reused | Declare full inputs; test `--no-build-cache --rerun-tasks` when investigating |
| Maven output differs across machines | Different plugin/JDK versions, `outputTimestamp`, or environment | Pin toolchain/plugins and set `project.build.outputTimestamp` |

## 18. Implementation Workflow for a Java Project

When making artifacts more reproducible, proceed in order:

1. **Identify artifacts to make reproducible:** main JAR, sources/Javadoc, WAR, ZIP distribution, or all.
2. **Pin toolchain:** Wrapper, JDK, compiler, plugins, and external tools.
3. **Control dependencies:** explicit versions, lock state, and verification metadata where appropriate.
4. **Normalize archives:** entry timestamps and file ordering.
5. **Stabilize generators:** sort inputs, normalize paths, encoding, line endings, locale, and timezone.
6. **Eliminate machine info:** omit workspace, username, hostname, or job time unless required.
7. **Declare task inputs/outputs:** ensure Gradle/Maven plugins see every input affecting output.
8. **Build from a clean workspace:** avoid stale outputs or personal state.
9. **Compare checksums:** build the same commit in two independent locations or environments.
10. **Analyze differences:** compare entries, timestamps, manifest, and extracted contents.
11. **Store provenance separately:** record source revision, toolchain, pipeline, and time using a verifiable mechanism.
12. **Add check to CI:** verify artifacts are reproducible before publishing if required by the project.

## 19. Combined Configuration Examples

### 19.1. Gradle Groovy DSL

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '2.4.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}

tasks.named('jar') {
    archiveBaseName.set('order-service')
    archiveVersion.set(project.version.toString())
}
```

This configuration normalizes timestamps and entry order for archive tasks while pinning the Java language version and JAR name. The project still needs to pin Gradle Wrapper/plugins, dependencies, and other generators to control the entire build.

### 19.2. Maven

```xml
<properties>
  <maven.compiler.release>21</maven.compiler.release>
  <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>

<build>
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
</build>
```

The timestamp in the example is an illustrative fixed value. In an actual pipeline, a value derived from the source revision can be used if needed. Other plugins creating archives must also support and use `project.build.outputTimestamp` or have their own reproducibility settings.

## 20. Principles to Remember

- Entry timestamps inside a JAR/ZIP can change checksums even when file contents do not change.
- Entry ordering also affects archive bytes; do not rely on filesystem or incidental collection order.
- Absolute paths, usernames, hostnames, and build times can leak into generated resources, manifests, or metadata.
- Gradle archive tasks provide `preserveFileTimestamps` and `reproducibleFileOrder` to normalize archives.
- Maven Archiver and supporting plugins can use `project.build.outputTimestamp`.
- Custom generators must stabilize their own input order, paths, encoding, line endings, locale, timezone, and generated data.
- Pin the JDK, build tool, plugins, and dependencies; archive reproducibility cannot compensate for changing dependencies/toolchains.
- Compare checksums to detect divergence, then compare entry lists, metadata, and extracted contents to find the cause.
- Test in two clean workspaces with different paths to catch path leakage.
- Store build times and provenance outside the artifact when byte-for-byte reproducibility must be preserved.

Timestamps, file order, and machine paths are small details that can nonetheless make artifacts differ between two builds. By normalizing archives, controlling generators, and removing machine-dependent information, a project can produce outputs that are more stable, easier to verify, and well-suited for caching, digital signing, and artifact provenance investigation.
