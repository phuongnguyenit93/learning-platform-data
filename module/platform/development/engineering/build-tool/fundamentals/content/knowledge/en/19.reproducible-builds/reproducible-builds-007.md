# Hermetic Builds and Controlling External Inputs

A Java project can build successfully on a developer's machine yet fail on CI, or produce a different artifact even when the source code is unchanged. Causes can include a different JDK version, silently updated dependencies, plugins from different sources, differing environment variables, leftover local files, system time, native tools, or changing network services.

A **hermetic build** (isolated build) is a way of structuring a build so that its output depends solely on an identified and controlled set of inputs. The build does not accidentally rely on machine state, external services, or undeclared data. When the same set of inputs and tools are used, the build yields more consistent and reproducible results.

With Gradle, moving toward a hermetic build requires controlling dependencies, plugins, the Gradle Wrapper, JDK/toolchain, configuration, environment variables, external tools, filesystem access, and network access. At the same time, tasks must declare complete inputs/outputs so Gradle knows which data affects results.

## 1. What Is a Hermetic Build?

A build is considered hermetic when artifact creation reads only specified inputs and does not implicitly depend on uncontrolled state outside the build scope.

```text
Controlled inputs
  ├── Source code and resources
  ├── Build scripts and plugin versions
  ├── Dependency versions and metadata
  ├── Gradle distribution and JDK/toolchain
  ├── Compiler options and task configuration
  ├── Declared environment values
  └── Version-pinned external tools
             |
             v
       Hermetic build
             |
             v
    Deterministic artifact
```

A non-hermetic build can accidentally read:

- Configuration files inside a developer's home directory.
- Dependencies with dynamic versions recently updated in a repository.
- Environment variables on a CI machine that are not declared in the build.
- Current machine time or timezone.
- Globally installed executables with different versions across machines.
- Content downloaded from a `latest` URL during task execution.
- Stale output files left in the workspace.

These factors can make results differ without the runner realizing the cause.

## 2. Distinguishing Hermetic, Deterministic, and Reproducible Builds

The three terms are related but describe distinct properties.

| Concept | Core Question | Meaning |
|---|---|---|
| Hermetic build | Does the build use inputs outside the controlled list? | Isolates the build from undeclared state and services |
| Deterministic build | Given the same inputs, does a run always yield the same result? | Eliminates randomness or time-dependence in build behavior |
| Reproducible build | Can someone else rebuild from the same inputs and get the same output? | Output can be recreated, typically aiming for byte-for-byte identical artifacts |

A hermetic build creates favorable conditions for reproducibility, though it does not automatically guarantee byte-for-byte identical artifacts. For instance, a task might still write the current timestamp into a JAR even though dependencies and toolchain are pinned. In that case, inputs are controlled while output still varies with time.

Conversely, two builds on the same machine might happen to produce the same output even though the build still relies on an undeclared local file. Identical results across a few runs do not prove a build is hermetic.

In practice, aim for all three properties: identify and isolate inputs; make tasks behave deterministically with those inputs; verify another environment can recreate the corresponding artifact.

## 3. Why Isolate Builds?

Hermetic builds help in many situations:

- **Reliable CI:** builds do not depend on custom software or files on a specific runner.
- **Bug reproduction:** failure conditions can be recreated with the same dependency and toolchain versions.
- **Supply-chain security:** reduces the risk of builds being altered by dependencies or scripts silently fetched from uncontrolled sources.
- **Accurate build cache:** caching is only safe when all inputs affecting output are fully described.
- **Traceable releases:** know which commit, dependencies, plugins, JDK, and configuration produced the artifact.
- **Team development:** developer machines and CI share close environments, reducing "works on my machine" errors.
- **Auditing:** ability to explain an artifact's origin and how it was produced.

Hermetic builds are especially important for libraries, frequently released applications, and systems with compliance requirements. Basic principles also benefit small projects: pin versions, use a Wrapper, declare task inputs, and avoid reading arbitrary machine state.

## 4. Inventorying External Inputs

Before isolating a build, list data that can affect results. For Java/Gradle projects, these can be grouped into:

| Input Group | Example | How to Control |
|---|---|---|
| Build tool | Gradle distribution, plugin versions | Gradle Wrapper, explicit versions, checksums |
| Java toolchain | JDK vendor, version, implementation | Java toolchain and managed toolchain environment |
| Dependencies | JARs, POMs, Gradle Module Metadata | Explicit versions, platforms, locking, verification |
| Repositories | Maven Central, internal repos, Maven local | Repository allowlist, mirrors, content filters |
| Environment | Environment variables, system/project properties | Supply explicitly, declare task inputs when affecting output |
| Filesystem | Files in home, working directory, temp files | Read only declared files, use project/build directories |
| Network | HTTP APIs, `latest` URLs, Git remotes | Pre-fetch, pin data, restrict network |
| External tools | Docker, `protoc`, Node, native compilers | Pin versions, checksums/image digests, and tool paths |
| Time | Timestamps, timezone, current date | Fix time source or omit timestamps from output |
| Operating system | Locale, encoding, line endings, permissions | Standardize environment and file handling |
| Local state | Caches, stale outputs, Maven local | Control caches, clean workspaces, avoid undeclared sources |

Data only needs to be listed if it actually affects configuration, tasks, or artifacts. When a task reads external data, identify where the data comes from and whether it can change between runs.

## 5. Locking the Gradle Version with the Wrapper

If every developer installs a different Gradle version, build behavior can vary due to changes in Gradle, plugin APIs, or dependency resolution. The Gradle Wrapper lets the project specify the exact distribution to use.

Files typically committed:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

In `gradle-wrapper.properties`:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
# Add distributionSha256Sum with the official checksum for this distribution.
```

Version `8.10.2` is only an example. The project must pick a version compatible with supported plugins and JDK. When the distribution's official checksum is available, declaring `distributionSha256Sum` lets the Wrapper verify the downloaded file.

Run builds via the Wrapper:

```bash
./gradlew build
```

On Windows:

```powershell
.\gradlew.bat build
```

The Wrapper does not automatically pin the JDK, plugins, or dependencies; those are separate inputs that must be controlled.

## 6. Locking Plugins and Build Logic

Gradle plugins can add tasks, alter dependency resolution, or impact packaging. If a plugin lacks an explicit version or comes from an unstable repository, the build can change over time.

With the plugins DSL, declare explicit versions:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.3.5"
}
```

Versions can be managed in settings:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
    plugins {
        id("org.springframework.boot") version "3.3.5"
    }
}
```

When using convention plugins in `build-logic` or `buildSrc`, manage dependency versions of the build logic itself. Do not let build logic depend on dynamic plugin versions or a JAR existing only on a developer's machine.

Included builds are also build inputs. If a plugin is built from source in the same workspace, control the commit of that source build and the dependencies it consumes.

## 7. Pinning the Java Toolchain and Compiler

Gradle Java toolchains let you declare the Java version required for Java tasks:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
        // Specify vendor if required by policy.
        // vendor.set(JvmVendorSpec.ADOPTIUM)
    }
}
```

The toolchain lets Gradle select the right JDK for compiler/test tasks. For consistent builds, also consider:

- Vendor and implementation if they affect output or runtime policy.
- Source providing JDKs on CI and developer machines.
- How toolchains are installed or downloaded.
- The Java version running Gradle itself, which may differ from the compilation toolchain.
- Compiler options such as `--release`, encoding, and lint flags.

Example:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}
```

`languageVersion` selects the toolchain, whereas `options.release` defines the API/language target used by the compiler. These two properties have related but distinct roles.

If CI downloads JDKs automatically, control the toolchain resolver/repository and downloaded version. If the JDK is pre-installed in a container image, pin the image by digest or use an immutable versioned image.

## 8. Controlling Dependencies and Metadata

Dependencies are a common source of volatility. Avoid dynamic versions in builds needing reproducibility:

```groovy
// Unstable for release builds
implementation 'com.example:client:1.+'
implementation 'com.example:client:latest.release'

// Explicit version
implementation 'com.example:client:1.4.2'
```

Explicit versions reduce silent dependency upgrades over time. For multiple libraries sharing version relationships, use a BOM or Gradle platform for aligned management:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.5"))
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

A platform introduces constraints into the dependency graph. It does not by itself guarantee every artifact stays identical without locking or an equivalent policy.

### Dependency Locking

Dependency locking records the actual versions selected for configurations with locking enabled:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

After resolving the required configurations, write the lock state:

```bash
./gradlew build --write-locks
```

Lockfiles managed in version control ensure future resolutions reuse the approved versions per policy. When upgrading a BOM or dependency, review the lockfile diff as part of the source code change.

### Dependency Verification

Gradle can check artifact checksums or signatures against verification metadata. For example, to generate initial checksum metadata:

```bash
./gradlew --write-verification-metadata sha256 help
```

The created/updated `gradle/verification-metadata.xml` file must be reviewed and committed. Do not treat checksums collected automatically from an unverified source as proof that the source is trustworthy; verify artifacts and checksums according to organizational procedures.

Locking answers "which version was selected?", while verification answers "does the downloaded artifact match trusted metadata?". Both mechanisms complement each other.

## 9. Controlling Repositories and Avoiding Hidden Dependency Sources

A build can resolve dependencies from Maven Central, internal repositories, Maven local, or repositories added by plugins. If each machine uses different repositories, the same dependency coordinates can yield different results.

In multi-project builds, centralize repositories in settings:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        maven {
            name = "companyMirror"
            url = uri("https://repo.example.com/repository/maven-public/")
        }
    }
}
```

Choose repositories intentionally and use content filters or `exclusiveContent` to restrict internal namespaces. Avoid declaring `mavenLocal()` in release builds unless clearly justified, because the Maven local repository is machine-specific state and may hold artifacts that were never officially published.

For dependencies from local files, place files inside the repository or a controlled location and declare them explicitly:

```kotlin
dependencies {
    implementation(files("libs/vendor-client-1.4.2.jar"))
}
```

Local files should be tracked in version control or supplied via an artifact store with clear versions and checksums. Do not reference arbitrary paths such as `C:/Users/name/Desktop/client.jar`.

## 10. Offline Mode: Useful, Not Sufficient for a Hermetic Build

Gradle supports offline mode:

```bash
./gradlew build --offline
```

In this mode, Gradle uses only dependencies already present in the local cache; if a required artifact is missing, dependency resolution fails instead of downloading from repositories.

Offline mode is useful for testing whether a build can resolve dependencies from cached data. However, it does not automatically block all network access during the build:

- Custom tasks can invoke an HTTP client directly.
- Plugins can make network requests in their own code.
- Scripts can run `curl`, `git fetch`, or external tools.
- Child processes can access the network outside Gradle's control.

Therefore, offline mode is one layer of dependency resolution control, not a complete network sandbox. For stronger hermeticity verification, run the build inside a container/VM or sandbox with a network policy blocking outbound access once required dependencies have been provisioned.

## 11. Controlling Network Access and Externally Downloaded Data

A task downloading schemas, OpenAPI documents, packages, or config data from a URL during the build makes results depend on remote service state.

Unstable design example:

```groovy
tasks.register('downloadSchema') {
    doLast {
        new URL('https://example.com/schema/latest.json').withInputStream { input ->
            file("$buildDir/schema.json").withOutputStream { output ->
                output << input
            }
        }
    }
}
```

A `latest` URL can return different content on the next build. The task also fails to declare remote content as an input; Gradle cannot easily tell when output needs updating or whether the cache remains valid.

Ways to improve:

- Fetch data prior to the build and store it as source-controlled input or in a versioned artifact repository.
- Pin the version or commit/hash of remote data.
- Verify checksums/signatures before using.
- Separate controlled fetching steps from compile/package steps.
- Pass the downloaded file into tasks via `@InputFile` or `@InputFiles`.
- Block network access during the main build phase to detect undeclared external fetches.

If downloading data is unavoidable, treat fetching as a separate step with an explicit source, version, checksum, timeout, and policy. Do not let compiler or packaging tasks reach out to the Internet on their own.

## 12. Declaring Environment Variables and Project Properties as Task Inputs

An environment variable is an external input if a task reads its value to produce output. If a task reads `BUILD_LABEL` without declaring the value as an input, Gradle may consider the output valid even after the environment variable changed.

Example custom task with an explicit input:

```kotlin
abstract class GenerateBuildInfo : DefaultTask() {
    @get:Input
    abstract val buildLabel: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText("buildLabel=" + buildLabel.get() + "\n")
    }
}

tasks.register<GenerateBuildInfo>("generateBuildInfo") {
    buildLabel.convention(
        providers.environmentVariable("BUILD_LABEL").orElse("local")
    )
    outputFile.set(layout.buildDirectory.file("generated/build-info.properties"))
}
```

`buildLabel` is annotated with `@Input`, so the value from the environment provider participates in task state checks. When `BUILD_LABEL` changes, Gradle detects the input change and re-executes the task.

If the value comes from a project property:

```bash
./gradlew generateBuildInfo -PbuildLabel=release-2026-11
```

You can wire the corresponding provider into the task property. Avoid calling `System.getenv()` arbitrarily inside `@TaskAction` without modeling it as an input property.

### Distinguishing Build Configuration from Task Inputs

An environment variable may be read during the configuration phase to decide which tasks to register, or read during a task action to generate output. Both cases must be handled according to Gradle APIs and configuration cache rules.

Prefer the Provider API to read values, pass them through typed properties, and avoid accessing arbitrary global process state. If a value alters the task graph, it is part of build configuration; if it only changes task output, declare it as a task input.

Never put secrets into output files or logs. Authentication credentials should normally not affect artifact contents; if a task needs a secret to reach a service, supply it via a secret store and avoid caching or logging its value.

## 13. Controlling the Filesystem and Working Directory

A build can accidentally depend on files outside the repository:

```groovy
tasks.register('readLocalConfig') {
    doLast {
        def config = new File(System.getProperty('user.home'), '.app/config.yml')
        println config.text
    }
}
```

This task reads a different file on every machine. That file is not declared as an input, so the build cannot be reproduced from the repository alone.

Instead, place needed config files inside the project or supply them via an explicitly defined property/input:

```kotlin
abstract class ValidateConfig : DefaultTask() {
    @get:InputFile
    abstract val configFile: RegularFileProperty

    @TaskAction
    fun validate() {
        val config = configFile.get().asFile
        check(config.isFile) { "Configuration file is missing: " + config }
    }
}

tasks.register<ValidateConfig>("validateConfig") {
    configFile.set(layout.projectDirectory.file("config/build.yml"))
}
```

Use `layout.projectDirectory`, `layout.buildDirectory`, and the Provider API to express paths relative to the project rather than concatenating machine-dependent absolute strings. Avoid writing outputs to the home directory, working directory, or shared directories not owned by the task.

Absolute paths can appear in logs or metadata if tools write them into artifacts. For reproducible builds, avoid embedding specific workspace paths in output or use tool path-normalization mechanisms.

## 14. Controlling Time, Locale, Encoding, and File Ordering

A build can depend on the current time unintentionally:

```java
String generatedAt = java.time.Instant.now().toString();
```

If this value is written into generated source or resources, two builds of the same commit produce different outputs. Other factors can also cause divergence:

- System timezone.
- Locale affecting number/date formatting or string sorting.
- Default JVM charset.
- File line endings.
- Filesystem file traversal order.
- Timestamps and metadata in archives.
- File permissions or ownership recorded in packages.

Some control mechanisms:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

Sort file lists before generating output:

```kotlin
val sourceNames = fileTree("src/main/java")
    .files
    .map { it.relativeTo(projectDir).invariantSeparatorsPath }
    .sorted()
```

For archive tasks, Gradle provides properties supporting ordered outputs and stable timestamps:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Check your Gradle version and archive task types; these properties control archive metadata/order, though they do not eliminate all non-determinism inside internal files.

If a timestamp is required in the artifact, use a controlled value such as explicitly provided build metadata, or the `SOURCE_DATE_EPOCH` convention when supported by the tools in use. Do not assume every plugin honors this variable automatically.

## 15. Controlling External Tools and Child Processes

Tasks can invoke `docker`, `protoc`, `node`, `npm`, `git`, native compilers, or shell scripts. Relying solely on executable names in `PATH` allows different machines to run different versions.

Risky example:

```groovy
tasks.register('generateProto', Exec) {
    commandLine 'protoc', '--java_out=build/generated', 'src/main/proto/api.proto'
}
```

This command depends on whichever `protoc` executable appears first in `PATH`. Versions can differ between developer machines and CI.

To control this:

- Use dedicated plugins or toolchains with fixed versions when available.
- Pin tool versions and distribution sources.
- Verify checksums of binaries or container images.
- Bake executables into a pinned build environment, such as a container image referenced by digest.
- Declare task binaries, input files, options, and output directories.
- Avoid invoking `git describe` or reading working tree state unless that value is intentionally part of build metadata.

The `Exec` task suits simple actions, while critical tasks should consider custom task types with complete input/output properties. Gradle needs to know both the tool version and the data the tool reads to evaluate outputs accurately.

## 16. Containers and Sandboxing for Builds

Container images can provide a consistent environment: OS, JDK, native tools, and base settings. For example, CI can run builds inside a pinned image:

```text
registry.example.com/build/java21-gradle:2026.11@sha256:<image-digest>
```

Using a digest references specific image content; tags like `latest` can point to different images over time. Images should be built, scanned, and versioned as build inputs.

A container alone does not guarantee a hermetic build. A container can still:

- Access the Internet and download new dependencies.
- Mount host directories containing uncontrolled files.
- Read differing environment variables from the runner.
- Reuse volume caches holding stale state.
- Call external services over the network.
- Write outputs dependent on time or file order.

Stricter sandboxing also controls filesystem mounts, network access, environment variables, process permissions, and toolchains. During the main build phase, you can allow reading source, toolchains, and pre-populated dependency caches while blocking outbound network and unnecessary host directories.

### Preparing Dependencies Before Running an Offline Sandbox

A common workflow:

1. Resolve and download required dependencies/plugins in a controlled preparation step.
2. Save the dependency cache or verified mirror.
3. Launch the build in an environment with restricted network access.
4. Run Gradle with `--offline` so dependency resolution does not query repositories.
5. Verify tasks/plugins/custom scripts do not make network requests outside dependency resolution.

If a dependency is missing from the cache, the offline build fails. That is a signal that inputs were not fully provisioned, not a reason to silently re-enable network access in the release build step.

## 17. Build Cache and Hermeticity

The Gradle build cache stores task outputs to reuse when tasks have identical inputs per cache key. This speeds up builds, yet caching is only reliable when tasks declare complete inputs/outputs and actions are deterministic.

Example of a buggy task reading hidden inputs:

```kotlin
abstract class GenerateVersionFile : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        // Bad: this value is not declared as an input.
        val version = System.getenv("APP_VERSION") ?: "local"
        outputFile.get().asFile.writeText("version=" + version + "\n")
    }
}
```

If `APP_VERSION` changes without Gradle knowing it is an input, the task may be marked `UP-TO-DATE` or reuse an inappropriate cached output.

Fix this by making the value an `@Input` property as shown earlier. Once task inputs are fully declared, Gradle can compute task state/cache keys from that data.

Hermeticity and build cache are not synonymous:

- Hermeticity controls which data sources a build is permitted to use.
- Build cache reuses outputs based on declared inputs.
- Non-hermetic tasks can cause the cache to return wrong outputs if hidden inputs are missing from the cache key.
- Disabling the cache does not make a task hermetic; it only forces the action to execute instead of reusing cached outputs.

For remote build caches, only use cache servers with controlled access and trustworthy provenance. Cached outputs can become inputs to other builds, so control who has write and read access.

## 18. Configuration Cache and Isolation

The Gradle Configuration Cache stores build configuration results so later runs can skip part of the configuration phase. It is neither the dependency cache nor the build cache.

Configuration cache works best when build logic uses the Provider API, avoids arbitrary global state access, and does not capture unsupported Gradle objects inside task actions. For example, pass values via task properties instead of having task actions access `Project` directly or read environment variables arbitrarily.

You can test this with:

```bash
./gradlew build --configuration-cache
```

If build logic is incompatible, Gradle reports locations to fix. Configuration cache helps enforce discipline and speed up configuration; enabling it does not prove a build is hermetic or reproducible.

Also distinguish hermetic builds from Gradle Isolated Projects. Isolated Projects deals with isolating configuration between subprojects in multi-project builds and enabling parallel configuration; it does not replace pinning dependencies, toolchains, environment, or restricting network access.

## 19. Verifying That a Build Is Actually Isolated

You cannot conclude a build is hermetic merely by reading a build script. Test the build in clean environments and observe input sources.

### Level 1: Fresh Environment

- Use a clean checkout of the commit under test.
- Use the defined Gradle Wrapper and JDK/toolchain.
- Do not use Maven local or personal files in home.
- Do not restore uncontrolled stale build outputs.

### Level 2: Offline Dependency Resolution

```bash
./gradlew clean build --offline
```

This command confirms required dependencies are present in the cache and Gradle needs no repository access during resolution. It does not prove custom tasks or child processes avoid the network.

### Level 3: Sandbox/Network Restriction

Run the build in a container or runner without Internet access, mounting only required directories. If the build fails attempting to fetch data or read host files, that indicates uncontrolled external inputs.

### Level 4: Two Independent Builds

Create two clean workspaces with the same commit and identical tools/dependencies. Compare artifacts:

```bash
sha256sum build/libs/application.jar
```

If checksums differ, investigate timestamps, entry order, generated metadata, absolute paths, compiler/tool versions, or environment data. Matching checksums provide stronger evidence of reproducibility under the tested conditions, though they do not prove every environment and every input are controlled.

### Level 5: Provenance Inspection

Record the commit, Gradle version, JDK vendor/version, plugin versions, lockfiles, verification metadata, container digest, and artifact checksum. This lets others recreate and verify the build's origin.

## 20. Example Configuration of a Java Build with Explicit Inputs

The example below combines several common mechanisms. Specific versions must be chosen based on the project's compatibility matrix.

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

dependencyLocking {
    lockAllConfigurations()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Along with this configuration, the project must:

- Commit the Gradle Wrapper and declare the appropriate distribution checksum.
- Pin plugin versions if external plugins are used.
- Generate, review, and commit dependency lockfiles.
- Generate and review dependency verification metadata.
- Provide JDK 21 from a controlled toolchain source.
- Avoid tasks reading files outside the repository or fetching `latest` data.
- Declare inputs/outputs for custom tasks.
- Run builds in a pinned, network-restricted CI environment.

A clean build script is one part of a hermetic build; the environment and how the pipeline executes it must also be controlled.

## 21. Designing a CI Pipeline for Hermetic Builds

A pipeline can be divided into stages:

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Provision pinned build image and JDK]
    B --> C[Resolve approved plugins and dependencies]
    C --> D[Verify locks and checksums]
    D --> E[Run build in restricted network sandbox]
    E --> F[Inspect and checksum artifacts]
    F --> G[Publish immutable artifact]
```

Some principles:

1. **Check out an exact commit:** do not build from a branch that can move between steps.
2. **Pin the environment:** use image digests, Wrapper, JDK/toolchain, and fixed tool versions.
3. **Resolve from approved sources:** use repository mirrors and dependency verification.
4. **Prevent silent dependency updates:** avoid dynamic versions or snapshots in release builds unless governed by a controlled workflow.
5. **Restrict network:** after provisioning inputs, block network access during compile/package if the workflow allows.
6. **Avoid uncontrolled workspace reuse:** caches should only retain data with clear keys and ownership.
7. **Inspect artifacts:** generate checksums, build metadata, and inspect needed contents.
8. **Publish immutable artifacts:** do not overwrite already-published release versions.

If CI must upload results, publishing should be a separate step with minimal credentials. Credentials should not be exposed to compile/test tasks that do not need repository write access.

## 22. Diagnosing Differences Between Local and CI Builds

When the same commit produces different results in two environments, compare inputs by group:

| Symptom | Inputs to Inspect |
|---|---|
| Compile error only on CI | JDK/toolchain, compiler options, environment, dependency resolution |
| Tests pass locally, fail on CI | Timezone, locale, external services, ports, test data, and execution order |
| Artifacts have different checksums | Timestamps, archive ordering, generated metadata, compiler/tool versions, absolute paths |
| Different dependency versions | Lockfiles, dynamic versions, repository order, metadata cache, platforms/constraints |
| Task `UP-TO-DATE` though output should change | Under-declared task inputs, hidden file/environment inputs |
| Offline build fails | Uncached dependency/plugin/tool or task downloading external data |
| Build works only on developer machine | Files in home, Maven local, executables in PATH, or private credentials |
| Build cache returns wrong output | Incomplete task inputs/outputs or untrusted cache server |
| Plugin resolution differs | Plugin versions, plugin repositories, and settings configuration |

Helpful commands:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency some-library --configuration runtimeClasspath
./gradlew build --offline --info
./gradlew build --configuration-cache
```

Do not rush to wipe all caches when encountering a difference. First record the resolved versions and graph; wiping caches can erase evidence of the state that caused the error. Only then test clean builds or fresh workspaces to separate stale output from unstable inputs.

## 23. Levels of Isolation and Practical Rollout

Not every project needs a strict sandbox from day one. Controls can be raised incrementally:

| Level | Practices | Value Delivered |
|---|---|---|
| Basic | Wrapper, explicit versions, toolchain, encoding | Reduces differences across machines |
| Dependency-controlled | Platform/BOM, locking, verification, repository policy | Clear dependency graph and artifact provenance |
| Task-aware | Complete input/output declarations, remove hidden files/env | More accurate incremental builds and caching |
| Pinned environment | Container image digest, tool versions, clean workspace | Reduces environmental variance |
| Network-restricted | Pre-fetch dependencies, build offline in sandbox | Detects and blocks unexpected network calls |
| Reproducibility verification | Two independent builds, compare checksums and provenance | Evidence that artifacts can be recreated |

Start with low-effort, high-impact changes: commit the Wrapper, pin plugins/dependencies, use a Java toolchain, declare task inputs/outputs, and remove `mavenLocal()` from release builds. Then add container digests, network sandboxing, and byte-for-byte checks.

## 24. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| Using Gradle Wrapper makes the build hermetic | The Wrapper only pins the Gradle distribution; JDK, plugins, dependencies, environment, and network still need control. |
| Running `--offline` blocks all network | Offline mode affects Gradle's dependency resolution; custom tasks and child processes can still access the network. |
| Using a container is enough | Containers can still use the network, mount host files, and receive changing environment variables. |
| Pinning dependency versions guarantees unchanged artifacts | The same version can be replaced in repositories lacking immutability; verification and trusted sources are needed. |
| Dependency locking replaces dependency verification | Locking pins selected versions; verification checks artifact content. |
| Build cache makes builds hermetic | Caching relies on declared inputs; hidden inputs can cause stale outputs to be returned. |
| `clean` makes all inputs deterministic | Clean deletes build outputs; it does not pin toolchains, dependencies, or network data. |
| Two matching checksums prove the build is always reproducible | It only proves those two specific builds matched bytes; the tested environment and input scope must be defined. |
| Same source commit always yields same output | Plugins, dependencies, JDK, environment, timestamps, and external tools can differ. |
| Every environment variable must be passed to every task | Only values actually affecting configuration or output need declaring in the relevant scope. |

## 25. Steps to Build Hermetic Builds for a Java Project

Implement in this order:

1. **Inventory inputs:** source, resources, settings/build scripts, plugins, dependencies, toolchain, environment, filesystem, network, and external tools.
2. **Pin the build tool:** commit the Wrapper, pin Gradle version, and verify distribution checksum.
3. **Pin plugins and JDK:** use explicit plugin versions, Java toolchain, and controlled toolchain provisioning.
4. **Stabilize dependencies:** use explicit versions, platforms/BOMs, dependency locking, and verification metadata.
5. **Restrict repositories:** use approved sources, internal mirrors, content filters, and avoid local-machine dependencies.
6. **Declare task inputs/outputs:** every file, property, environment value, and tool affecting output must be described.
7. **Eliminate hidden network access:** pre-fetch data, pin versions/hashes, and avoid `latest` URLs in main build tasks.
8. **Standardize the environment:** encoding, locale, timezone, filesystem paths, container image, and native tools.
9. **Control outputs:** archive order/timestamps, generated files, workspace, and staging directories.
10. **Test offline and sandboxed:** build with pre-fetched dependencies and restricted network policy.
11. **Compare artifacts independently:** build from two clean workspaces and compare checksums.
12. **Record provenance:** save commit, toolchain, dependency locks, verification metadata, image digest, and artifact checksum.

You do not need to solve everything at once. Start with the input source causing the greatest practical differences, then expand control coverage.

## 26. Principles to Remember

A hermetic build ensures the build process uses only identified and controlled inputs. Achieving this requires pinning the Gradle Wrapper, plugins, JDK/toolchain, dependencies, and external tools; managing repositories and credentials; explicitly declaring files, properties, and environment values read by tasks; and eliminating uncontrolled network requests and machine state.

`--offline`, containers, dependency locking, verification, and build caching are tools supporting different parts of this goal. No single tool makes a build hermetic by itself. The build cache is only reliable when task inputs are complete; offline mode does not block child processes; containers can still pull external data; `clean` does not fix dynamic inputs. When a build runs in a restricted environment from a pinned, reproducible input set, teams have a solid basis for producing stable, traceable artifacts and verifying reproducibility.
