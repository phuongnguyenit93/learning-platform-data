# Pinning processor versions and verifying clean builds

An annotation processor is part of the compilation toolchain. It runs at build time, reads the source code model, and can generate additional Java sources, classes, or resources. Therefore, changes to the processor version, transitive dependencies, JDK, compiler plugin, or how the build handles incremental compilation can all alter generated code and the final artifact.

A trustworthy build must be able to answer: which processors ran, which version was loaded, whether processor dependencies were swapped out, whether generated code is deterministic across builds, and whether incremental builds or build caches return the right output. This article focuses on pinning processors, verifying dependencies, creating reproducible builds, and validating generated outputs in CI.

**JDK context:** starting in Java 23, `javac` does not run annotation processors unless the project explicitly configures or requests annotation processing. JDK 27 continues this policy. Because processors are executable code at build time, pinning versions and restricting which processors are allowed to run are part of software supply chain control.

## 1. Why must a processor be pinned like an executable dependency?

A processor does not merely supply annotations for source code to reference. The processor is loaded and run inside the compiler process, can read sources, classes, and resources, and produces content included in the artifact. If a processor changes versions, output can change even when application source code does not change.

For example, two versions of a mapper processor might:

- Generate different method names or implementations.
- Change null-check strategies, collection mapping, or nested object handling.
- Change annotations or APIs required by generated code.
- Fix bugs, add warnings, or change how source elements are resolved.
- Pull in a different version of a support library in the processor's runtime.

If a processor is declared with a version range, dynamic version, or `SNAPSHOT`, two build machines may resolve different artifacts even when checking out the exact same commit. Therefore, pin the direct processor, transitive dependencies, and plugins performing compilation.

| Component | What should be pinned? | Reason |
| --- | --- | --- |
| Annotation processor | Exact coordinates and version | Controls executed code and generated sources |
| Processor transitive dependencies | Resolved versions | Prevents behavioral shifts from processor runtime libraries |
| Compiler plugin | Maven plugin or Gradle plugin version | Keeps compiler invocation and processor configuration consistent |
| JDK running compiler | Explicitly selected toolchain/JDK | The JDK affects javac, compiler APIs, and output class files |
| Build tool wrapper | Maven/Gradle version and distribution checksum if supported | Keeps the build orchestration environment consistent |
| Annotation API | Appropriate compile-time version | Ensures sources see the exact annotations the processor handles |

`--release` only selects target language rules, Java APIs, and class file format. It does not replace pinning the JDK actually running the compiler. If CI uses JDK 27 to compile `--release 17`, the compiler is still JDK 27 `javac`.

## 2. Pinning processor dependencies in Maven

With Maven 3 and Maven Compiler Plugin 3.x, you can declare the processor path alongside specific processor names. Place processor and compiler plugin versions in `properties` or `dependencyManagement` so upgrades are deliberate changes:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <maven.compiler.plugin.version>3.15.0</maven.compiler.plugin.version>
    <processor.version>1.2.3</processor.version>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven.compiler.plugin.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>

    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <annotationProcessors>
                    <annotationProcessor>com.example.GenerateProcessor</annotationProcessor>
                </annotationProcessors>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>generate-processor</artifactId>
                        <version>${processor.version}</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The `1.2.3` and `3.15.0` versions in the example are pinned illustrative values; replace them with versions tested for your project. `annotationProcessors` restricts which class names are invoked. `annotationProcessorPaths` restricts where processors and their runtime dependencies are loaded from. Annotation dependencies referenced by source code must still exist on the compile classpath.

With Maven 4 and Maven Compiler Plugin 4.x, current plugin documentation recommends declaring processors as dependencies with explicit types:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>generate-processor</artifactId>
    <version>${processor.version}</version>
    <type>classpath-processor</type>
</dependency>
```

If the processor is a module, use `modular-processor`. The generic `processor` type requires the plugin to infer classpath vs. module path; when packaging is known, choose the specific type. `annotationProcessorPaths` and `annotationProcessorPathsUseDepMgmt` are marked deprecated in Maven Compiler Plugin 4.x documentation. Plugin 4.x is currently published as beta; pin the exact beta version if intentionally adopting it and do not auto-upgrade the plugin in CI.

### Inspecting Maven's dependency graph

Pinning direct versions is insufficient if transitive dependencies of the processor still shift. Inspect the resolved dependency tree and effective POM:

```shell
mvn -B -ntp dependency:tree -Dverbose
mvn -B -ntp help:effective-pom
```

Check the following in the output:

- The processor matches the expected group, artifact, and version.
- Transitive dependencies of the processor are not pulled to unintended versions.
- The compiler plugin has an explicit version rather than relying on an environment default.
- CI profiles do not silently override the processor path or JDK toolchain.

Maven has no built-in dependency lockfile equivalent to Gradle dependency locking. Use exact versions, `dependencyManagement` or a pinned BOM, Maven Wrapper with a fixed distribution, and repository checksum/signature policies or supply-chain tools in use.

## 3. Pinning processor dependencies in Gradle

Gradle separates processors from the compile classpath using the `annotationProcessor` and `testAnnotationProcessor` configurations. Declaring exact versions in a version catalog centralizes version management:

```toml
# gradle/libs.versions.toml
[versions]
generateProcessor = "1.2.3"

[libraries]
generate-processor = { module = "com.example:generate-processor", version.ref = "generateProcessor" }
```

```kotlin
// build.gradle.kts
plugins {
    java
}

dependencies {
    annotationProcessor(libs.generate.processor)
    testAnnotationProcessor("com.example:test-processor:2.4.1")
}
```

Do not use `1.+`, version ranges, `latest.release`, or `SNAPSHOT` for processors in release builds. If a single artifact contains both the annotation API and the processor, declare them separately on the compile classpath and `annotationProcessor` as needed; the two configurations serve different purposes.

### Dependency locking

Dependency locking records resolved versions, including transitive dependencies, in lockfiles committed to version control. Locking can be enabled for all project configurations:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Then resolve the needed configurations to generate lock state:

```shell
./gradlew :app:dependencies --configuration annotationProcessor --write-locks
./gradlew :app:dependencies --configuration testAnnotationProcessor --write-locks
```

In multi-project builds, do this for each project/source set that has processors. `lockAllConfigurations()` applies to project configurations but does not automatically include the `buildscript` classpath; if build script or legacy plugin dependencies need pinning, configure locking on the corresponding classpath. Lockfiles should be committed. When upgrading a processor, update locks deliberately and review the entire diff, including transitive dependency changes.

Gradle recommends against using dependency locking to freeze mutable dependencies like `SNAPSHOT`: the same coordinates and version can still be republished with different contents. Use immutable releases for release builds.

## 4. Verifying artifact integrity and provenance

Pinning versions answers "which coordinates were requested?" It does not guarantee that downloaded bytes match an artifact previously audited. Distinguish:

- **Checksum** checks integrity: whether the downloaded file matches a recorded fingerprint.
- **Signature** checks provenance: whether the artifact was signed by a key trusted by the organization.
- **Version lock** fixes the resolved version, without automatically verifying artifact contents.

### Gradle dependency verification

Gradle supports dependency verification via `gradle/verification-metadata.xml`. When this file exists, Gradle verifies resolved artifacts and metadata during the build. Metadata can be bootstrapped with SHA-256 and PGP signatures if the repository provides them:

```shell
./gradlew --write-verification-metadata sha256,pgp
```

Bootstrapping fetches checksums/signatures from the currently configured repositories. This is a starting point, not independent proof that a dependency is trustworthy. Review the generated metadata, verify checksums or signing key fingerprints against official release sources where possible, and commit the verification file alongside the project.

Checksums detect altered bytes but do not prove who published an artifact. Signatures bind artifacts to signing keys; keys are trustworthy only once verified and approved. Gradle supports both and can verify artifacts, metadata, plugins, and transitive dependencies. When verification fails, do not blindly append a new checksum; first determine whether the artifact legitimately changed, the repository served different contents, or tampering occurred.

### Maven and repositories

With Maven, pinning versions in the POM does not replace artifact verification. Use managed repositories, repository manager checksum/signature policies, and artifact verification processes per organizational policy. Do not assume Maven's dependency tree validates JAR bytes. For processors, verify both the main artifact and the processor's runtime dependencies.

## 5. Fixing the environment for reproducible builds

A *reproducible build* produces byte-for-byte identical artifacts when inputs and build environments are equivalent. Processors require special care because generated code can depend on element iteration order, time, locale, filesystem, or environment variables.

Inputs that should be pinned or explicitly declared:

- Committed source code and all processor configuration files.
- JDK version, vendor/toolchain, and target `--release`.
- Maven/Gradle Wrapper and compiler plugin versions.
- Processors and all transitive dependencies.
- Encoding, locale, timezone, and processor options.
- Resources read by processors, such as schemas, config files, or templates.
- Dependency repositories, checksums, and signature metadata.

Processors should produce deterministic outputs:

- Sort lists of types, methods, or entries before generating code; do not rely on unguaranteed collection ordering.
- Do not write the current timestamp, personal machine paths, usernames, or random values into sources.
- Do not read networks or files outside build inputs without declaration and control.
- Use consistent encoding and line endings.
- Use `Filer` to create sources/resources per the annotation processing contract.
- Keep filenames, packages, and generated contents stable when inputs are unchanged.

### Maven reproducible archives

Maven recommends using plugin versions that support reproducible builds and setting a fixed `project.build.outputTimestamp`:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

The timestamp value must be managed according to the project's release process; do not use build execution time if the goal is identical archives. Maven 3.10.0+ and Maven 4.0.0-beta-5 enable reproducible build mode by default for supporting plugins, though each plugin producing archives or resources should still be checked.

Two builds can be compared:

```shell
mvn -B -ntp clean install
mvn -B -ntp clean verify artifact:compare
```

Local comparison helps catch discrepancies such as timestamps. It does not prove reproducibility from an independent machine because usernames, working directories, JDKs, or machine settings could still leak. For stronger verification, rerun on a clean runner or container with the same toolchain and compare artifacts.

## 6. Incremental annotation processing in Gradle

Gradle supports incremental annotation processing, but processors must explicitly declare their processing kind. Processors that do not opt in force the compile task into full recompilation.

Processors register their kind in a file inside the JAR:

```text
META-INF/gradle/incremental.annotation.processors
```

Example:

```text
com.example.EntityProcessor,isolating
com.example.ServiceRegistryProcessor,aggregating
```

The two main kinds have distinct meanings:

| Kind | Characteristics | Example |
| --- | --- | --- |
| `isolating` | Each output is generated from one annotated element and information reachable from that element | Generating `CustomerMapper` solely from class `Customer` |
| `aggregating` | One output aggregates multiple unrelated annotated elements | Generating a registry containing all classes annotated with `@Service` |

### Rules for isolating processors

- Every output generation or validation message decision for a type must rely only on that type and information reachable from its AST.
- Do not depend on unrelated elements in `RoundEnvironment`.
- Every file created via `Filer` must declare exactly one originating element.
- When the originating source is modified, files generated from it are recompiled; when the source is deleted, files generated from it are also deleted.

If a processor combines multiple unrelated elements to generate a file, it must declare `aggregating`. Mislabeling a processor as `isolating` can cause Gradle to skip sources needing reprocessing and emit stale output.

With `aggregating` processors, Gradle must reprocess annotated sources within the processor's scope whenever inputs change, then compile the files produced by the processor. This costs more than `isolating`, yet is necessary because outputs depend on an aggregate of multiple sources.

### General rules

- Create files via `Filer`; do not write directly to output directories.
- Do not depend on compiler-specific APIs like `com.sun.source.util.Trees` if using Gradle's incremental processing.
- Read only annotations with `CLASS` or `RUNTIME` retention per Gradle's incremental processor limitations.
- If reading parameter names, compilation must enable `-parameters`.
- If using `Filer.createResource()`, location must be `CLASS_OUTPUT`, `SOURCE_OUTPUT`, or `NATIVE_HEADER_OUTPUT`.
- If a processor reads external resources such as schemas or configs, declare those resources as inputs to the compile task. If inputs are undeclared, resource changes may fail to trigger proper reprocessing.

Gradle supports the `dynamic` kind when a processor only knows at runtime whether it is isolating or aggregating; the processor must publish its actual kind via a supported option per Gradle's contract. Only use dynamic if the processor genuinely needs this runtime decision.

Use `--info` to see which processor forces Gradle into full recompilation. If a compile task uses a custom `executable` or `javaHome`, some incremental annotation processing optimizations are disabled; prefer Gradle Java toolchains where appropriate.

## 7. Incremental compilation and build cache are not the same thing

These two mechanisms serve different purposes:

| Mechanism | How it works | Typical signs in Gradle |
| --- | --- | --- |
| Incremental build | Checks task inputs/outputs in the current build; reruns only what is needed | `UP-TO-DATE` or task reruns |
| Build cache | Restores task outputs for identical inputs built earlier or on another runner | `FROM-CACHE` |
| Dependency cache | Stores downloaded dependency artifacts and metadata to avoid re-downloading | Not a compile task outcome |

Gradle incremental builds rely on declared inputs/outputs. If a task or processor depends on resources, environment variables, external tools, or other files that the build does not declare, Gradle may consider outputs valid even though actual inputs changed.

The build cache can restore entire compile task outputs. Consequently, after `clean`, a compile task can still display `FROM-CACHE` rather than re-executing the processor. That is valid when the cache key reflects all inputs and the processor yields deterministic outputs. When verifying whether a processor runs cleanly from scratch, run a clean build with build cache disabled for that check.

Gradle example:

```shell
# Verify build from scratch without pulling compile outputs from the build cache.
./gradlew clean check --no-build-cache --info

# Rerun on the same workspace to observe incremental/up-to-date state.
./gradlew check --info

# Verify outputs can be restored from the build cache.
./gradlew clean check --build-cache --info
```

When reading logs:

- `UP-TO-DATE`: task inputs/outputs are unchanged so the task is skipped.
- `FROM-CACHE`: outputs were restored from cache.
- No optimization label or normal execution: task executed and produced outputs.

Do not treat `clean` as clearing the dependency cache or remote build cache. It deletes project outputs, while dependency caches and build caches have their own lifecycles.

## 8. Incremental compilation in Maven

Maven Compiler Plugin 3.x has `useIncrementalCompilation`, defaulting to `true`. With javac, when dependency JARs change or sources are added, deleted, or modified, the plugin may recompile all sources. Setting `false` compiles only sources newer than their corresponding classes; an API change in one class can leave dependent classes un-recompiled, leading to runtime errors. Therefore, do not disable this mechanism just to speed up builds.

Maven Compiler Plugin 4.x replaces the deprecated `useIncrementalCompilation` property with `incrementalCompilation`. Options include `options`, `dependencies`, `sources`, `classes`, `rebuild-on-change`, `rebuild-on-add`, `modules`, and `none`. Plugin documentation describes that the default depends on whether processors are present: when processors are present, the plugin adds `rebuild-on-add` and `rebuild-on-change`, causing changes to trigger a full rebuild to avoid stale outputs.

Example explicit configuration for plugin 4.x:

```xml
<configuration>
    <incrementalCompilation>options,dependencies,sources,rebuild-on-add,rebuild-on-change</incrementalCompilation>
</configuration>
```

This is an example choosing a conservative rebuild policy when processors are used. `classes` relies only on timestamp relationships between sources and classes, failing to fully detect deleted sources; `none` always passes all sources to the compiler. Choose the algorithm according to build requirements and test adding, modifying, and deleting sources. Do not copy plugin 4.x incremental configuration into plugin 3.x because the properties and algorithms differ.

## 9. Verifying generated outputs in CI

A successful build alone does not prove a processor produced the right output. CI should verify existence, contents, and usability of generated code.

### Checking from a clean checkout

With Maven, `mvn clean verify` deletes the `target` directory before compiling. By default, generated sources from annotation processing are placed in `target/generated-sources/annotations`, unless the plugin is configured with another directory. CI can confirm expected files exist and generated classes reside in output or the JAR.

```shell
mvn -B -ntp clean verify
test -f target/generated-sources/annotations/com/example/OrderMapperImpl.java
jar tf target/app.jar | grep 'com/example/OrderMapperImpl.class'
```

The `test -f` and `jar tf` conditions must be adjusted for the project's actual class names, packages, and artifacts. More importantly, include compile tests or runtime tests that actually invoke the generated class; that way CI verifies APIs and behavior, not merely file existence.

With Gradle, run `clean check --no-build-cache` to verify the path from source to output without pulling stale compile outputs from the build cache. Use test sources that directly reference generated types, or add a task checking files in the generated source/output directory configured by the build.

### Testing source modifications and deletions

Have fixtures or integration tests for processors simulating at least these cases:

1. Add an annotated class and confirm the corresponding generated source appears.
2. Modify an annotation or input property and confirm the generated source updates.
3. Delete an annotated source and confirm stale generated output is removed.
4. Change a resource/schema read by the processor and confirm the compile task reruns.
5. Rebuild from clean and confirm the output list matches the incremental build.

Source deletion is especially critical. Processors that write files directly using `Files.write()` into output directories can leave stale files behind after the original source is deleted. Use `Filer` and declare originating elements so the build tool manages the output lifecycle.

### Comparing outputs across two builds

For processors with reproducibility requirements, CI can create a manifest containing relative paths and SHA-256 hashes of each generated source/resource, then compare:

- Clean build A vs. clean build B on the same toolchain.
- Incremental build after changes vs. clean build from the same source state.
- Cached build vs. uncached build.

If file lists or hashes differ, check collection ordering, timestamps, absolute paths, locale, encoding, undeclared resources, and resolved dependency versions. Do not compare only build duration or `UP-TO-DATE` status; compare artifacts or output contents.

## 10. A verifiable CI pipeline

A compact pipeline can be divided into three passes:

```text
Clean checkout
    |
    v
Resolve pinned dependencies and verify checksums/signatures
    |
    v
Clean build, disable build cache for compile
    |
    v
Verify generated sources, classes, resources, and tests using outputs
    |
    v
Modify fixture/source to test incremental add/change/delete
    |
    v
Clean rebuild from the same source state
    |
    v
Compare manifest/hashes of generated outputs and artifacts
    |
    v
Run pass with build cache and confirm outputs restore properly
```

Reference commands:

```shell
# Maven: clean build, run tests, and verify artifact.
mvn -B -ntp clean verify

# Gradle: compile/process annotations from scratch without using the build cache.
./gradlew clean check --no-build-cache --info

# Gradle: rerun to observe incremental state.
./gradlew check --info

# Gradle: verify build cache restores outputs.
./gradlew clean check --build-cache --info
```

CI should archive compiler logs and generated output manifests as diagnostic artifacts. When upgrading a processor, pull requests should include the version change, lockfile/verification metadata if applicable, clean build results, and generated output diffs. Reviewers can inspect how generated code changes due to a processor upgrade before releasing.

## 11. Pre-release checklist

- Processors are declared explicitly on the processor path/configuration, not relying on accidental discovery.
- Processors, transitive dependencies, compiler plugins, and build tools have pinned versions.
- JDK toolchain and `--release` are configured separately and explicitly.
- Gradle lockfiles and dependency verification metadata are committed and reviewed on updates.
- Maven dependency tree/effective POM is inspected; repositories enforce artifact verification policies.
- Processors emit deterministic outputs without depending on timestamps, unstable ordering, or machine environment.
- Gradle processors declare `isolating`/`aggregating` properly and use `Filer`.
- Resources read by processors are declared as build task inputs.
- Uncached clean builds and cached builds both produce/restore accurate generated outputs.
- CI checks generated files, classes inside artifacts, and tests that actually exercise those classes.
- Source add/change/delete scenarios are tested to detect leftover stale generated outputs.
- Generated output manifests/hashes can be reproduced from identical sources and toolchain.

## 12. Tool status and version notes

| Tool | Current usage | Notes |
| --- | --- | --- |
| JDK 27 `javac` | Runs processors only when explicitly requested/configured; uses `-processor`, `--processor-path`, or `--processor-module-path` | Do not rely on implicit discovery from the classpath |
| Maven Compiler Plugin 3.x | Pin plugin version, use `annotationProcessorPaths` and `annotationProcessors` | `useIncrementalCompilation=true` default; `false` is not recommended |
| Maven Compiler Plugin 4.x | Use dependency types `classpath-processor`/`modular-processor`; use `incrementalCompilation` | `annotationProcessorPaths` and `useIncrementalCompilation` are deprecated in plugin 4.x; check the beta status of the version in use |
| Gradle 9.x | Use `annotationProcessor`, dependency locking, dependency verification, and incremental processor metadata | Processors not opting into incremental processing trigger full recompilation |
| Maven reproducible builds | Use plugins supporting reproducibility, `project.build.outputTimestamp`, and `artifact:compare` | Local comparison builds do not replace verification from an independent environment |

JDK 23 changed the default of `javac`; JDK 27 retains that policy. Pinning processors and verifying clean builds lets projects know exactly which build code ran, which artifacts were loaded, and which outputs were produced. Incremental builds and caching can reduce build time, but are trustworthy only when processors accurately declare inputs, outputs, and originating relationships of generated files.

## References

- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — configuring annotation processing, processor path, `-processor`, processing rounds, and compiler execution environment.
- [JDK 23 Release Notes: Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — default change starting in JDK 23.
- [Apache Maven Compiler Plugin 3.x: `compiler:compile`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — processor path and incremental compilation configuration in the 3.x branch.
- [Apache Maven Compiler Plugin 4.x: `compiler:compile`](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html) — dependency types for processors, `incrementalCompilation`, and deprecated configurations.
- [Maven: Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — `project.build.outputTimestamp`, `artifact:compare`, and independent build verification.
- [Gradle: The Java Plugin — Incremental annotation processing](https://docs.gradle.org/current/userguide/java_plugin.html) — isolating, aggregating, incremental processor metadata, and processor limitations.
- [Gradle: Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html) — pinning direct and transitive dependency versions.
- [Gradle: Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html) — checksums, signatures, and verification metadata.
- [Gradle: Incremental Builds and Build Caching](https://docs.gradle.org/current/userguide/gradle_optimizations.html) — distinguishing `UP-TO-DATE` and `FROM-CACHE`.
- [Gradle: Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — dependency caching, changing modules, and offline mode.
