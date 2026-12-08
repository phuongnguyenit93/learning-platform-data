# Artifact Transforms and Their Role in Dependency Consumption

## 1. The Problem That Artifact Transforms Solve

A Gradle build does not simply resolve `group:module:version` coordinates and download a JAR file. A consumer may need a **different artifact format** than what the producer publishes: for instance, an analysis plugin needs a classes directory instead of a JAR, an audit tool needs a checksum report, or an optimization tool needs a transformed JAR before passing it to the next step.

An **Artifact Transform** is a mechanism that converts dependency artifacts from one set of attributes to another when the consumer requests an output format the producer does not provide directly. Gradle selects and executes transforms as part of **artifact resolution**; users do not have to write manual tasks to convert each artifact individually.

~~~text
Consumer requests: artifactType=sha256-report
          |
          v
Gradle resolves component + selected variant
          |
          v
Source artifact: jar
          |
          +-- No direct artifact set matches?
                   |
                   v
        Registered transform jar -> sha256-report
                   |
                   v
       Output: report file, created by Gradle work
                   |
                   v
             Consumer receives it
~~~

Key point: an artifact transform **changes the consumed artifact files**; it does not alter the module/version, capabilities, transitive dependencies, or API contract of the producer.

### Learning outcomes

1. Distinguish component, variant, attribute, capability, artifact, and artifact transform.
2. Understand how Gradle selects a source variant, finds a transform or transform chain, and supplies artifacts to tasks.
3. Write a `TransformAction` using `@InputArtifact` and `TransformOutputs`.
4. Register transforms with `dependencies.registerTransform`, declaring `from`/`to` attributes.
5. Request transformed outputs via `ArtifactView` without breaking the original classpath.
6. Apply `@CacheableTransform`, file normalization, and parameters according to contract.
7. Diagnose transforms not running, incompatible artifacts, ambiguous chains, output errors, and cache errors.

## 2. Component, Variant, Capability, and Artifact Differ

| Concept | Interpretation | Example |
| --- | --- | --- |
| Component | Selected module or project | `org.apache.commons:commons-lang3:3.17.0` |
| Variant | An option published by the producer for a specific purpose | Java API, Java runtime |
| Attribute | Key–value pair describing what consumer needs / producer offers | `org.gradle.usage=java-runtime` |
| Capability | Ability provided by a component/variant; participates in conflict resolution | Capability declared by producer |
| Artifact | Actual file or directory of a variant | JAR, classes directory, ZIP |
| Transitive dependencies | Additional dependencies required by the variant | Runtime module dependencies |
| Artifact Transform | Conversion of one or more artifact outputs into another form | JAR → directory or JAR → report |
| ArtifactView | A specialized view over resolved artifacts | `configuration.incoming.artifactView` |

A producer can publish two different variants that **point to the exact same JAR** while carrying different dependency metadata. Conversely, one variant can have multiple artifacts. When a transform runs, it produces a **virtual artifact set**, usually retaining the source variant's transitive dependencies. Thus it does not replace version resolution rules or capability conflict resolution.

### 2.1. Capability is not artifactType

`Capability` expresses which functionality a producer offers. `artifactType` describes the file format, such as `jar`, `directory`, or a custom value like `sha256-report`. If two modules provide the same capability and conflict, registering a transform will not resolve that conflict. You must analyze component metadata and capability selection at the right layer.

### 2.2. Common attributes

| Attribute | Example | Meaning |
| --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Distinguishes API vs. Runtime |
| `org.gradle.category` | `library`, `platform` | Categorizes variants |
| `org.gradle.libraryelements` | `jar`, `classes` | Form of library elements |
| `org.gradle.jvm.version` | 17, 21 | Java/JVM compatibility |
| `artifactType` | `jar`, `sha256-report` | Type of artifact files requested |
| Custom attribute | `minified=true` | Plugin-defined policy |

Gradle supports attribute matching, compatibility, and disambiguation rules—not merely exact string equality. When debugging, inspect both **requested attributes** on the consumer and **offered attributes** on the producer.

## 3. Dependency Consumption Flow and Where Transforms Fit

Step-by-step view:

1. A project declares `implementation("g:m:v")` or another dependency configuration.
2. Gradle resolves versions/components using metadata, constraints, and conflict rules.
3. Gradle selects a producer variant compatible with requested attributes and capabilities.
4. Gradle determines the variant's source artifact set.
5. If the consumer's requested artifact format is not directly available, Gradle searches for a transform path from source attributes to target attributes.
6. Transform actions execute as needed to supply files to the consumer.
7. Tasks/plugins/IDEs consume the transformed files as inputs.

~~~text
Dependency request
      |
      v
Component and version resolution
      |
      v
Variant-aware selection
      |
      v
Source artifact set
      |
      +-- Directly matches request? --> Consume directly
      |
      +-- Needs different artifact format?
                      |
                      v
               Find transform chain
                |             |
                |             +-- No path/ambiguous --> ERROR
                v
           Transform outputs
                |
                v
          Consumer task or tool
~~~

**There is no rule saying "registering means it always runs."** If an artifact set already matching the request exists directly, Gradle skips transforms. If no valid transform path exists, resolution fails instead of converting files automatically by extension.

### 3.1. Classifying errors by layer

- `Could not resolve module`: possibly wrong repository, version, policy, or component resolution.
- `No matching variant`: possibly mismatched attributes/capabilities where the producer offers no compatible variant.
- Cannot find artifact in the requested format: may need a transform registration with matching `from`/`to` attributes.
- Transform executes yet produces no output: `TransformAction` failed to create/register the output file properly.
- Task receives files yet fails to use them: wrong output format or compatibility contract.

Do not treat `registerTransform` as a cure-all for dependency resolution errors.

## 4. When Should You Use an Artifact Transform?

| Need | Suitable solution |
| --- | --- |
| Consumer needs a classes directory from a JAR | Safe unzipping artifact transform, if no suitable form exists directly |
| Analysis tool needs a per-JAR dependency report | Artifact transform or dedicated API/plugin |
| Need to minify/relocate JARs before a tool consumes them | Trusted plugin transform with thorough bytecode testing |
| Need to unpack a ZIP into a directory at a dependency boundary | Artifact transform if truly consuming a dependency |
| Copying project source files to `build/output` | Use a `Copy` task; no transform needed |
| Generating Java sources from a schema inside the project | Use a custom task type or code-generation plugin |
| Selecting a different dependency version | Constraints, substitution, or resolution policy |
| Consumer needs Java runtime variant instead of Java API variant | Variant-aware resolution; no custom transform needed |
| Publishing a ZIP/JAR built by the project | Archive task and publishing plugin |
| Verifying checksums or signatures from trusted sources | Gradle Dependency Verification, not merely self-computed hashes |

A good transform follows the principle **one input artifact → deterministic result from inputs and parameters**, with no network side effects, no writes outside Gradle-managed outputs, and no exposure of sensitive data.

## 5. Three Required Parts of a Transform

### 5.1. Action type

Kotlin DSL pattern:

~~~kotlin
import org.gradle.api.artifacts.transform.InputArtifact
import org.gradle.api.artifacts.transform.TransformAction
import org.gradle.api.artifacts.transform.TransformOutputs
import org.gradle.api.artifacts.transform.TransformParameters
import org.gradle.api.file.FileSystemLocation
import org.gradle.api.provider.Provider

abstract class NameReportTransform :
    TransformAction<TransformParameters.None> {

    @get:InputArtifact
    abstract val inputArtifact: Provider<FileSystemLocation>

    override fun transform(outputs: TransformOutputs) {
        val file = inputArtifact.get().asFile
        outputs.file("file-name.txt").writeText(
            file.name + "\n",
            Charsets.UTF_8
        )
    }
}
~~~

- `TransformAction<TransformParameters.None>` is for parameterless transforms.
- `@get:InputArtifact` instructs Gradle to inject the input artifact into the getter.
- The standard getter type is `Provider<FileSystemLocation>`.
- `transform(outputs)` performs the work; it is not a standalone named Gradle task.
- `outputs.file(relativeName)` provides a path where the action writes a file; the file must exist before the action finishes.

### 5.2. Registration

Example illustrating only the attribute pair:

~~~kotlin
dependencies {
    registerTransform(NameReportTransform::class) {
        from.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
            "jar"
        )
        to.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
            "name-report"
        )
    }
}
~~~

To work, the script must import `org.gradle.api.artifacts.type.ArtifactTypeDefinition`, and a consumer must request artifact type `name-report`. Registration alone does not immediately convert every JAR.

### 5.3. Consumer request

Example snippet requiring the `runtimeClasspath` configuration:

~~~kotlin
val reports = configurations.named("runtimeClasspath").get()
    .incoming.artifactView {
        attributes {
            attribute(
                ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
                "name-report"
            )
        }
    }.files
~~~

`ArtifactView` provides a `FileCollection` matching the requested artifact attributes. It is not a new dependency declaration configuration, nor does it add modules to the graph. When a task actually needs the files, Gradle resolves the request accordingly.

## 6. Runnable Example: JAR → SHA-256 Report

This example processes a dependency JAR into a text file containing its SHA-256 hash. It demonstrates practical artifact conversion and consumption through `ArtifactView`, while **not replacing** Dependency Verification because computing a hash locally does not prove source authenticity.

### 6.1. Structure and prerequisites

~~~text
artifact-transform-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...
~~~

Requires a valid Gradle Wrapper, compatible JDK (JDK 17+ in this example), and access to Maven Central or a valid mirror. No Java source files are needed because the goal is purely transforming an external dependency.

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "artifact-transform-demo"
~~~

### 6.2. Complete contents of `build.gradle.kts`

~~~kotlin
import org.gradle.api.artifacts.transform.CacheableTransform
import org.gradle.api.artifacts.transform.InputArtifact
import org.gradle.api.artifacts.transform.TransformAction
import org.gradle.api.artifacts.transform.TransformOutputs
import org.gradle.api.artifacts.transform.TransformParameters
import org.gradle.api.artifacts.type.ArtifactTypeDefinition
import org.gradle.api.file.FileSystemLocation
import org.gradle.api.provider.Provider
import org.gradle.api.tasks.Copy
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import java.security.MessageDigest

plugins {
    java
}

repositories {
    mavenCentral()
}

@CacheableTransform
abstract class JarSha256Transform :
    TransformAction<TransformParameters.None> {

    @get:InputArtifact
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val inputArtifact: Provider<FileSystemLocation>

    override fun transform(outputs: TransformOutputs) {
        val source = inputArtifact.get().asFile
        val digest = MessageDigest.getInstance("SHA-256")

        source.inputStream().buffered().use { stream ->
            val buffer = ByteArray(8192)
            while (true) {
                val count = stream.read(buffer)
                if (count == -1) break
                digest.update(buffer, 0, count)
            }
        }

        val hex = digest.digest().joinToString("") { b ->
            "%02x".format(b.toInt() and 0xff)
        }

        val report = outputs.file(source.name + ".sha256")
        report.writeText(
            hex + "  " + source.name + "\n",
            Charsets.UTF_8
        )
    }
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")

    registerTransform(JarSha256Transform::class) {
        from.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
            ArtifactTypeDefinition.JAR_TYPE
        )
        to.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
            "sha256-report"
        )
    }
}

val reportFiles = configurations.named("runtimeClasspath").get()
    .incoming.artifactView {
        attributes {
            attribute(
                ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
                "sha256-report"
            )
        }
    }.files

tasks.register<Copy>("stageSha256Reports") {
    group = "verification"
    description = "Stage SHA-256 reports of dependency JARs"
    from(reportFiles)
    into(layout.buildDirectory.dir("dependency-sha256"))
}
~~~

**Contracts guaranteed by the code:**

- Gradle obtains the JAR dependency declared via `implementation(...)`.
- `@InputArtifact` injects the input JAR into the transform.
- `@CacheableTransform` allows saving/reusing outputs when eligible for the Build Cache.
- `@PathSensitive(PathSensitivity.NAME_ONLY)` declares sensitivity to the filename; because the source filename appears in the output, filename sensitivity cannot be ignored.
- `MessageDigest` reads all JAR bytes and produces a hexadecimal SHA-256 string.
- `outputs.file(...)` registers the text file, and `writeText` writes the actual contents.
- Registration connects `artifactType=jar` to `artifactType=sha256-report`.
- `ArtifactView` requests the target type, and `Copy` stages results into the build directory.

Do not modify the source JAR; outputs are written separately inside Gradle-managed directories. Never put network calls or credentials inside a transform action.

### 6.3. Run

Linux/macOS:

~~~bash
./gradlew stageSha256Reports --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat stageSha256Reports --console=plain
~~~

When the dependency resolves successfully and the build directory is at its default location, the expected output file is:

~~~text
build/dependency-sha256/commons-lang3-3.17.0.jar.sha256
~~~

The file contents follow the format:

~~~text
<64 hexadecimal characters>  commons-lang3-3.17.0.jar
~~~

This is a **format description**, not an actual SHA-256 string. The hash must be computed from the downloaded JAR; never invent hex values. Because the task contains no `println`, Gradle prints task names/statuses without printing the hash to stdout.

Inspect using OS tools:

~~~bash
cat build/dependency-sha256/commons-lang3-3.17.0.jar.sha256
~~~

~~~powershell
Get-Content build/dependency-sha256/commons-lang3-3.17.0.jar.sha256
~~~

### 6.4. Why Apache Commons Lang?

It is a standard Maven Central JAR used solely to demonstrate resolution. If the repository or version becomes unavailable, substitute any real dependency suitable for your environment; do not mistake network errors for transform failures. The learning goal does not depend on the library's Java API.

### 6.5. Why not change all of runtimeClasspath?

`runtimeClasspath` is designed by the Java plugin to supply JARs/classes needed to run the application. If you directly changed the requested `artifactType` of the entire configuration to `sha256-report`, tasks expecting JARs would receive text files of the wrong format. `ArtifactView` creates a **separate view** for `stageSha256Reports` without breaking normal `runtimeClasspath` consumers.

### 6.6. Lazy resolution

`configurations.named("runtimeClasspath").get()` only retrieves the registered configuration object. `ArtifactView.files` returns a lazy `FileCollection` passed directly into `Copy.from(...)`; avoid calling `.files.files` during the configuration phase, which forces downloading all dependencies before tasks execute.

## 7. A Transform Is Not a Normal Task

| Criterion | Artifact Transform | Gradle task |
| --- | --- | --- |
| API | `TransformAction.transform` | `@TaskAction`, `doLast` |
| Trigger | Artifact resolution requiring an output format | Task graph execution requested |
| Inputs | `@InputArtifact`, parameters/dependency artifacts | Task inputs via annotations/properties |
| Outputs | `TransformOutputs.file/dir` | `@OutputFile`, `@OutputDirectory`, or task type |
| Registration | `dependencies.registerTransform` | `tasks.register` |
| Selection metadata | `from`/`to` attributes | Task dependencies/selection |
| Cacheability | `@CacheableTransform` | `@CacheableTask` where appropriate |
| Purpose | Convert format of dependency artifacts | Standalone build work |

A transform **does not have its own task name** to invoke like `./gradlew JarSha256Transform`. Instead, a Gradle command requests a task needing artifacts; Gradle resolves dependencies and decides which transforms must run.

Running `./gradlew help` normally does not prove a transform ran. If no consumer requests the target type, zero transform work occurs.

### 7.1. Project dependencies vs. external dependencies

Gradle can discover transform work for project dependencies upfront and schedule it before consuming tasks. For external module dependencies, artifact/transform discovery may happen during task execution when files are needed. Therefore it is incorrect to say transforms "always run during configuration" or "always run once before all tasks."

## 8. `from`/`to` Attributes: Read the Direction Correctly

Registration:

~~~kotlin
registerTransform(JarSha256Transform::class) {
    from.attribute(
        ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE, "jar"
    )
    to.attribute(
        ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE, "sha256-report"
    )
}
~~~

- **from**: conditions required of the input artifact.
- **to**: attributes produced by the transform output.
- Target attributes must correspond to counterparts on the source per Gradle's contract.
- You can constrain `from` using additional attributes.
- Transforms are registered in **the project containing the resolved configuration**; they do not automatically propagate to every project in a multi-project build.

Another example might require multiple attributes together:

~~~text
from:
  org.gradle.libraryelements=jar
  artifactType=jar
to:
  org.gradle.libraryelements=classes
  artifactType=directory
~~~

This is an **attribute description**, not Gradle code. When a custom transform genuinely unzips a JAR, declare accurate attribute pairs, action logic, outputs, and safe validation matching the result.

### 8.1. Custom attributes

A dedicated plugin can define an attribute:

~~~kotlin
import org.gradle.api.attributes.Attribute

val minified = Attribute.of(
    "com.example.minified",
    Boolean::class.javaObjectType
)
~~~

Registration can then express `from minified=false` → `to minified=true`. This is an **attribute declaration snippet**; it does not create the transform or attach the attribute to source variants automatically. In multi-project builds, agree on keys, types, and compatibility rules—mismatched types or names cause matching failures.

## 9. Transform Chains: Connecting Multiple Steps

If a producer only has A and the consumer needs C, Gradle can chain A→B→C when both registrations exist:

~~~text
input JAR
   |
   | transform A: jar -> extracted-directory
   v
directory
   |
   | transform B: directory -> analysis-report
   v
report
   |
   v
consumer
~~~

Key principles:

- Gradle searches for transforms capable of producing a set of attributes compatible with the request.
- When multiple valid chains exist, shorter chains are usually preferred.
- Multiple tied chains producing different results that both satisfy the request can fail with ambiguity.
- If multiple chains yield the same result attributes, Gradle does not guarantee picking by registration order.
- If no valid chain exists, resolution fails.

**Do not overuse long chains just because they are possible.** Each step adds I/O, caching, and validation overhead, making output provenance harder to analyze. If one unified transform is clearer, consider reducing the number of steps.

## 10. Parameters for Transforms

When a transform needs an option affecting its output, declare managed parameters with appropriate `@Input` annotations. Never capture hidden environment values or read undeclared files.

**Kotlin DSL snippet of a parameterized transform:**

~~~kotlin
import org.gradle.api.artifacts.transform.InputArtifact
import org.gradle.api.artifacts.transform.TransformAction
import org.gradle.api.artifacts.transform.TransformOutputs
import org.gradle.api.artifacts.transform.TransformParameters
import org.gradle.api.file.FileSystemLocation
import org.gradle.api.provider.Property
import org.gradle.api.provider.Provider
import org.gradle.api.tasks.Input

abstract class TaggedReportTransform :
    TransformAction<TaggedReportTransform.Parameters> {

    interface Parameters : TransformParameters {
        @get:Input
        val tag: Property<String>
    }

    @get:InputArtifact
    abstract val inputArtifact: Provider<FileSystemLocation>

    override fun transform(outputs: TransformOutputs) {
        val name = inputArtifact.get().asFile.name
        outputs.file("tagged-report.txt").writeText(
            parameters.tag.get() + ": " + name + "\n"
        )
    }
}
~~~

Registration snippet when required imports are present:

~~~kotlin
dependencies {
    registerTransform(TaggedReportTransform::class) {
        from.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE, "jar"
        )
        to.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE, "tagged-report"
        )
        parameters {
            tag.set("dependency")
        }
    }
}
~~~

This is an **alternative/different option** from the SHA-256 demo, not runnable standalone by pasting without imports. `tag` must be marked as an input because changing `tag` changes the report file. For cacheable transforms, besides `@Input`, ensure proper normalization on file inputs and determinism.

If a transform reads a rules file, use `ConfigurableFileCollection`/`@InputFiles` with normalization. Never read raw files from hardcoded machine paths outside the contract; cached outputs become stale when those files change.

## 11. `@InputArtifactDependencies`: Use Only When Truly Needed

By default, each transform invocation receives **one input artifact**. Certain JAR-processing algorithms (such as class relocation) also need to inspect packages from other dependencies. Gradle provides an API to inject the input's dependencies:

~~~kotlin
@get:InputArtifactDependencies
@get:Classpath
abstract val artifactDependencies: FileCollection
~~~

This is a **snippet inside a transform class**, not a complete class; import the annotations and `FileCollection`. `@Classpath` provides classpath-appropriate normalization in this example.

Most transforms—checksums, renaming, or unzipping a single JAR—**do not need** all artifact dependencies injected. Doing so can trigger extra resolution and downloads, slowing builds and increasing coupling. Request dependency graph inputs only when the algorithm truly depends on them.

## 12. `@CacheableTransform` and Normalization

`@CacheableTransform` tells Gradle the transform can use the Build Cache if outputs are reproducible and relocatable. It does not mean running once guarantees cache hits on every machine.

Important conditions:

1. Every input that genuinely affects the output is declared: source artifact, parameters, input files, dependency artifacts.
2. File inputs have normalization: `@PathSensitive`, `@Classpath`, or another appropriate annotation.
3. No reliance on current timestamps, uncontrolled randomness, undeclared network responses, or CI runner absolute paths.
4. Outputs are written only to Gradle-provided paths, with no side effects outside the contract.
5. No secrets or private data leak into shared Build Cache entries.

### 12.1. Choosing the right `PathSensitivity`

In the SHA-256 demo:

~~~kotlin
@get:InputArtifact
@get:PathSensitive(PathSensitivity.NAME_ONLY)
abstract val inputArtifact: Provider<FileSystemLocation>
~~~

Both input file **bytes** and **filename** affect the report; the absolute path does not. Thus `NAME_ONLY` makes more sense than forcing Gradle to compare full absolute paths. If a transform generates outputs solely from file contents with a fixed output filename, `NONE` could be considered—only after verifying the algorithm truly ignores names and relative paths. For directory trees, `RELATIVE` may fit better.

**Never pick a looser normalization just to chase cache hits.** Ignoring a real input produces incorrect cached outputs.

### 12.2. When do cache misses occur?

Cache misses can happen when the source artifact changes, parameters change, transform implementation changes, normalization changes, Gradle/plugin versions differ, the cache lacks the entry, or cache policy disallows reuse. If an action prints no logs on a second run, it does not mean it was skipped wrongly: Gradle may be reusing a cached result.

### 12.3. Build Cache differs from Configuration Cache

- **Build Cache** reuses outputs of eligible work.
- **Configuration Cache** reuses the configured build model.

An artifact transform can be cacheable while a build script still violates the Configuration Cache through eager resolution or unsupported Gradle API calls. Never conflate the two caches.

## 13. Output Contract and File Safety

`TransformOutputs.file("x.txt")` registers/allocates an output path. The action must create the actual, well-formed file before finishing. `TransformOutputs.dir("dir")` works similarly for directories. Gradle manages output storage, so never write to the source JAR, arbitrarily inside `~/.gradle`, or to absolute paths outside permitted locations.

A transform can return one or more output artifacts, or reuse the unmodified input where permitted by the API. Every output must be registered; writing files outside registered outputs prevents Gradle from tracking them and breaks cache correctness.

### 13.1. When unpacking JARs: prevent Zip Slip

A JAR is a ZIP archive. Malicious entries can contain `../`, absolute paths, or symlinks; joining paths naively during extraction lets files escape the destination directory. Any serious unzipping transform must:

- normalize entry paths and verify the resolved destination stays inside the output directory;
- block overwriting files outside the output directory;
- guard against archive bombs, excessive entry counts, and total extracted size;
- handle permissions and symlinks safely per policy;
- avoid network access or writing sensitive files outside the sandbox.

The SHA-256 demo does not unpack inputs—it only reads bytes—so it avoids these risks. If your real requirement is verifying artifact integrity, use Gradle Dependency Verification and trusted metadata rather than writing a custom transform to "prove" authenticity.

### 13.2. A transform altering a JAR does not rewrite dependency metadata

After relocating or minifying classes, binary APIs, resources, services, and signatures may change. Yet the component's transitive dependency metadata is not automatically rewritten. A transform that runs cleanly can still yield a JAR that fails at runtime. Maintain integration tests and never use artifact transformations to paper over component or capability conflicts.

## 14. `ArtifactView`: `files` and `artifacts`

`ArtifactView` is typically used in two ways:

- `.files`: returns a `FileCollection` for tasks taking input files.
- `.artifacts`: lets you inspect metadata of resolved artifacts and variants when analysis is required.

Actually accessing files or metadata can trigger resolution. To avoid eager resolution, do not write:

~~~kotlin
// AVOID during configuration phase:
val filesNow = configurations.getByName("runtimeClasspath")
    .incoming.artifactView {
        attributes.attribute(
            ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE,
            "sha256-report"
        )
    }.files.files
~~~

This accesses `.files.files` and forces Gradle to resolve during configuration, even if the user only runs `help`. Instead, keep the `FileCollection` lazy, wire it to task inputs (e.g., `Copy.from(reportFiles)`), and let Gradle schedule it.

`ArtifactView` can also request attributes differing from the original configuration, yet it **never replaces** adding dependencies to the configuration. If the source graph is empty, a view cannot conjure artifacts out of thin air.

## 15. How to Debug a Transform That Does Not Run

Check step by step:

1. **Which project** registers the transform? In multi-project builds, register it in the project resolving the configuration.
2. **Which consumer** requests the target output type? Without a request, nothing runs.
3. **What are the source attributes?** Does the JAR have `artifactType=jar`, or does the producer supply a directory/classes?
4. **What are the target attributes?** Does `ArtifactView` request the exact right type?
5. Does a **direct variant** already satisfy requested attributes? If yes, no transform is needed.
6. If chaining is needed, do the `from`/`to` edges actually connect?
7. Are two equal-length chains causing ambiguity?
8. Did the action actually create the registered output file/directory?
9. Do the output files have the expected naming, extension, contents, and semantics?
10. Is Build Cache or normalization reusing stale results or causing misses?
11. Is `ArtifactView` reading the right resolvable configuration?
12. If the task fails, are Gradle logs failing inside the transform or earlier while resolving dependency repositories/versions?

### 15.1. Diagnostic commands

With the section 6 demo:

~~~bash
./gradlew artifactTransforms --console=plain
./gradlew stageSha256Reports --info --console=plain
./gradlew dependencies --configuration runtimeClasspath --console=plain
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3 --console=plain
./gradlew stageSha256Reports --build-cache --info --console=plain
~~~

In supported Gradle versions, `artifactTransforms` prints transforms registered **in the current project**, including `from`/`to` attributes and cacheability. If registered in `:app`, run `./gradlew :app:artifactTransforms`; running at root does not automatically list subproject registrations.

`dependencies` and `dependencyInsight` verify the resolved graph and versions; they do not replace checking the actual report files. `--info` and `--debug` can expose internal metadata or plugin-logged secrets, so redact outputs before sharing.

### 15.2. Quick troubleshooting matrix

| Symptom | Possible cause | Safe fix |
| --- | --- | --- |
| Transform does not run | No consumer requests target type, or a direct match exists | Inspect `ArtifactView` / requested attributes |
| No transform path found | `from`/`to` attributes fail to connect or registration missing | Verify source/target attributes |
| Ambiguous transform selection | Multiple equal-cost paths | Reduce competing registrations; use clear attributes |
| `@InputArtifact` error | Wrong abstract getter type or annotation | Use `Provider<FileSystemLocation>` |
| Output file missing | Failed to write to exact path provided by `outputs.file` | Create all outputs before action finishes |
| Compilation loses JARs | Globally changed `artifactType` on runtime/compileClasspath | Use a dedicated `ArtifactView` |
| Incorrect report despite cache hit | Missing input/parameter or wrong normalization | Complete input contract; fix cacheability |
| Duplicate filenames during staging | Multiple transforms produce identical basenames | Adjust naming or Copy duplicates strategy |
| Re-runs too often | Inputs changing, cache disabled, implementation changing | Inspect cache key and execution timing |
| ZIP unpack touches files outside output | Path traversal in archive | Validate normalized entry paths; confine to output |
| Dependency resolution fails before transform | Repository, version, TLS, or credentials | Fix dependency resolution first |
| Plugin cannot find transform | Registered in a different project | Register in the consumer project |

## 16. Real-World Scenarios

**Scenario A — Static analysis across many JARs.** A plugin needs normalized indexes while the Maven repository serves only JARs. If indexing each JAR is deterministic, an artifact transform reuses cached indexes cleanly and keeps logic outside producers.

**Scenario B — Bytecode instrumentation.** A test framework needs instrumented JARs before running tests. A transform can fit, provided it preserves classloading, service files, metadata/signatures, and has thorough tests and normalization.

**Scenario C — Generating Java sources from an in-project schema.** This is normally a job for a custom task type because the schema belongs to the project and outputs wire into `compileJava`. Do not force it into an artifact transform merely because both produce files.

**Scenario D — Conflicting Java API/runtime variants.** Consumer wants `java-runtime`, while producer offers a variant with incompatible attributes. Inspect producer metadata and variant matching first; do not write a transform just to mask a misconfigured dependency.

**Scenario E — Detecting tampered libraries.** A self-computed SHA-256 report only describes the input bytes. To block tampering, compare against trusted checksums/signatures via Dependency Verification or equivalent mechanisms.

## 17. Practice Exercises with Answers

**Q1.** Producer only offers `artifactType=jar`, and consumer wants `artifactType=directory`. Can a transform help?  
**Answer:** Yes, if a `jar`→`directory` transform registration exists and the output is genuinely an appropriate directory.

**Q2.** Does calling `registerTransform` without a consumer run it automatically?  
**Answer:** No, registration only advertises conversion capability.

**Q3.** Producer already has an artifact set matching requested attributes. Does Gradle run the transform anyway?  
**Answer:** No; direct matches take precedence.

**Q4.** Does a transform modify group/module/version or transitive dependencies?  
**Answer:** No. It derives a new artifact set from the source artifact.

**Q5.** Which annotation and type must the standard input getter have?  
**Answer:** `@InputArtifact` on an abstract `Provider<FileSystemLocation>` getter.

**Q6.** Does `outputs.file("r.txt")` write file contents by itself?  
**Answer:** No; the action must write the file.

**Q7.** In a JAR→report registration, is `from` set to `jar` or `report`?  
**Answer:** `jar`; `to` is `report`.

**Q8.** Why use a dedicated `ArtifactView` instead of modifying `runtimeClasspath`?  
**Answer:** To keep JARs intact for Java tasks while giving the analysis task reports.

**Q9.** Given A→B and B→C, and a consumer requesting C, can Gradle pick the chain?  
**Answer:** Yes, if attributes align and the chain is unambiguous.

**Q10.** Is `@CacheableTransform` alone sufficient for file inputs?  
**Answer:** No; appropriate normalization and deterministic/relocatable outputs are also required.

**Q11.** Does a self-generated SHA-256 report from a JAR prove the JAR is safe?  
**Answer:** No; hashes must be verified against independent trust metadata.

**Q12.** Two modules publish conflicting capabilities. Will a `jar`→`directory` transform fix it?  
**Answer:** No; capability conflict resolution must be handled directly.

**Q13.** Is `@InputArtifactDependencies` always required?  
**Answer:** No; only when the algorithm depends on artifacts from the dependency graph.

**Q14.** What risk arises when an archive-unpacking transform encounters `../` in entry paths?  
**Answer:** Zip Slip / path traversal; normalized destination paths must be validated.

**Q15.** Which command inspects registered transforms in `:app`?  
**Answer:** `./gradlew :app:artifactTransforms` on supported Gradle versions.

**Q16.** Should you use a custom task type or a transform to generate Java sources from a project schema?  
**Answer:** Usually a custom task type with declared inputs and outputs.

## 18. Transform Design Checklist

- [ ] Is the need genuinely at **artifact consumption**, rather than a normal project task?
- [ ] Are source/target attributes clear without swapping `from` and `to`?
- [ ] Does a direct variant already satisfy the request without needing a transform?
- [ ] Is registration placed in the project resolving the configuration?
- [ ] Does the action use `@InputArtifact` and write via `TransformOutputs`?
- [ ] Are all output files/directories created before the transform completes?
- [ ] Are all parameters and input files declared properly?
- [ ] Is `@CacheableTransform` applied only when deterministic/relocatable with normalization?
- [ ] Does `ArtifactView` leave the original classpath intact for other consumers?
- [ ] Is the transform chain free from competing ambiguity?
- [ ] Were real output files and build integration verified?
- [ ] Are secrets, absolute paths, and sensitive data kept out of logs and cache?
- [ ] If unpacking archives, are path traversal and zip bombs prevented?
- [ ] For bytecode transforms, are binary/API/resource compatibilities tested?
- [ ] Were Gradle Wrapper and API versions verified for the examples?
- [ ] Are Build Cache and Configuration Cache clearly distinguished?
- [ ] Is eager resolution of file collections avoided during the configuration phase?

## 19. Official Documentation

- [Gradle — Artifact Transforms](https://docs.gradle.org/current/userguide/artifact_transforms.html): actions, registration, chains, caching, and debugging.
- [Gradle — Variant-aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): consumer attributes and producer variants.
- [Gradle — Artifact Views](https://docs.gradle.org/current/userguide/artifact_views.html): resolving artifacts by requested attributes (search for Artifact Views if documentation paths have reorganized in your version).
- [Gradle Kotlin DSL — TransformAction](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts.transform/-transform-action/index.html): action contract.
- [Gradle Kotlin DSL — InputArtifact](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts.transform/-input-artifact/index.html): injected getter.
- [Gradle Kotlin DSL — registerTransform](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.kotlin.dsl/register-transform.html): declaring `from`/`to`.
- [Gradle Kotlin DSL — CacheableTransform](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts.transform/-cacheable-transform/index.html): cacheability and normalization.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): reusing work outputs.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): protecting integrity.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): inspecting the resolution graph.

**Summary:** Artifact transforms convert **artifacts** between producer and consumer during dependency resolution, selected by **attributes** rather than task names. `TransformAction` performs the work, `TransformOutputs` registers output files, `registerTransform` defines the `from`→`to` path, and `ArtifactView` expresses the consumer request. They do not replace variant/capability selection, dependency constraints, source generation tasks, or dependency integrity verification.
