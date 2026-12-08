# Handling Encoding, Paths, Duplicate Resources, and Unstable Generated Code in Gradle

## 1. Why Can the Same Java Project "Work on Machine A, Fail on Machine B"?

A Java/Gradle project may compile cleanly on a laptop yet fail on Linux CI, misread Vietnamese characters from a configuration file, package a JAR with unexpected resources, or recompile on every build even when code did not change. These seemingly unrelated symptoms often share one root cause: **the build has not fully modeled its input data, transformation rules, and output locations**.

This lesson covers four failure categories:

1. **Encoding:** bytes in sources/resources are decoded with a different charset than the one used to write them; the compiler, copy filter, Java runtime, or terminal garbles characters.
2. **Paths:** build scripts depend on working directories, absolute paths, path separators, letter casing, symlinks, or output folders outside the project.
3. **Duplicate resources:** multiple input files map to **the same destination path** in `processResources`, `Copy`, or `Jar`; arbitrarily setting `EXCLUDE`/`INCLUDE` can mask real bugs.
4. **Unstable generated code:** generators use current timestamps, random IDs, nondeterministic file ordering, default charsets, or overlapping outputs, causing unnecessary invalidation, changing artifact hashes, cache misses, or unreproducible builds.

**Learning outcomes:** you will be able to read logs to pinpoint whether an issue belongs to `compileJava`, `processResources`, `jar`, the runtime classpath, or a custom generator; configure working Gradle Groovy DSL and Java 17 builds; declare proper inputs/outputs and producer–consumer dependencies; and compare two clean builds to detect nondeterministic outputs.

Examples use **Gradle Groovy DSL** (`build.gradle`/`settings.gradle`), Java 17, Gradle Wrapper, and UTF-8 files. On Linux/macOS run `./gradlew`; on Windows PowerShell run `.\gradlew.bat`. Some snippets are **extension fragments**, not standalone builds; the complete lab appears in Section 9.

## 2. Pinpoint the Failing Phase Before Fixing

A Gradle Java Application typically executes this pipeline:

~~~text
src/main/java/*.java             src/main/resources/*
          |                               |
          v                               v
    compileJava                     processResources
          |                               |
          |        outputs                |
          +---------+---------------------+
                    v
            classes + resources
                    |
              jar / run
                    |
           Java runtime reads resource
~~~

If there is generated Java:

~~~text
generateGreeting (@Input -> @OutputDirectory)
          |
          +--> generated Java source directory
                    |
                    v
                compileJava
                    |
                classes
~~~

**Distinguishing failure locations:**

| Symptom | Check first |
| --- | --- |
| `unmappable character for encoding ...` | `compileJava`, source file bytes, `options.encoding` |
| `illegal character: '\u...'` | Encoding/source BOM or unexpected characters in Java source |
| Java compiles yet resource displays "ChÃ o" | How **Java runtime reads the resource**, `Properties.load`, console encoding |
| `Entry ... is a duplicate but no duplicate handling strategy ...` | `processResources`/`Copy`/`Jar`, relative destination paths after copy |
| `File not found` in CI | Relative paths/CWD, uppercase vs. lowercase, resource classpath |
| JAR has right filenames yet wrong contents | Resource overwrite, copy filtering, artifact order, stale generated file |
| `compileJava` runs on every invocation | Generator inputs/outputs, dynamic version/annotation processing, task implementation |
| Two `clean jar` builds produce different checksums | Timestamps, file order, generated content, environment/JDK differences |
| `processResources` passes yet runtime misses file | Wrong resource location, `getResourceAsStream` path, packaging |

**Do not start by wiping all Gradle caches.** Cache cleaning does not fix bad source encoding, wrong paths, or duplicate resources.

## 3. Encoding: Where UTF-8 Is Needed and Why One Flag Is Not Enough

"UTF-8 encoding" is not a single toggle covering the whole pipeline. At least four boundaries must be checked:

~~~text
.java file on disk
   --[javac reads source bytes]--> class file
.properties file on disk
   --[Gradle Copy/filter reads and writes]--> build/resources/main
   --[JAR packages bytes]--> classpath resource
   --[Java Properties/Reader decodes]--> String in application
   --[System.out and terminal]--> characters displayed to user
~~~

| Boundary | Proper configuration | What it does **not** solve |
| --- | --- | --- |
| Java source | `JavaCompile.options.encoding = 'UTF-8'` | Does not convert a file saved as Windows-1258 into UTF-8 |
| Resource filtering | `Copy.filteringCharset = 'UTF-8'` | Does not alter how Java reads resources after packaging |
| Java reading text resources | `InputStreamReader(..., UTF_8)` or `Files.readString(path, UTF_8)` | Does not make the compiler use a different encoding |
| Java `Properties` | `Properties.load(Reader)` with UTF-8 | `Properties.load(InputStream)` still uses Latin-1 semantics |
| Terminal/stdout | Compatible terminal/JVM output encoding and fonts | Does not repair bytes already corrupted in source/JAR |

### 3.1. `JavaCompile.options.encoding`

In `build.gradle` with the Java plugin:

~~~groovy
plugins {
    id 'java'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

This applies to `compileJava`, `compileTestJava`, and any extra `JavaCompile` tasks registered later. `configureEach` preserves lazy task configuration.

**Precondition:** Java sources must actually be saved as UTF-8. If a file already contains invalid UTF-8 bytes, fix the source file in an editor or convert its encoding deliberately; do not "fix" it by tweaking `options.encoding` differently per machine.

Example when compiling Java 17 directly with `javac`:

~~~bash
javac -encoding UTF-8 --release 17 -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

`-encoding UTF-8` chooses the **source charset**; `--release 17` targets language/bytecode and Java SE APIs; these are **two** separate settings.

### 3.2. Do Not Confuse `options.release` with Encoding

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
~~~

- **Toolchain** selects the JDK 17 `javac`/launcher.
- **Encoding** controls how `.java` files are read.
- **Release** sets the Java language/API target to 17.

Setting only `options.release=17` will not fix `unmappable character`, and setting only `options.encoding='UTF-8'` will not force the compiler to use JDK 17.

### 3.3. Binary Resources Are Not Text

`src/main/resources` can contain PNGs, JKS keystores, ZIPs, PDFs, fonts, images, or binary metadata. By default `processResources` **copies raw bytes**; once you add `expand`/`filter`, the copy task decodes and re-encodes text resources.

**Wrong:** applying `filter { ... }` or `expand(...)` across the entire resources tree, including PNGs/ZIPs. Non-text bytes can be corrupted by text transforms.

**Right:** filter only a known set of text files:

~~~groovy
tasks.named('processResources', Copy) {
    filteringCharset = 'UTF-8'
    filesMatching('config/app.properties') {
        expand(appVersion: '1.0.0')
    }
}
~~~

This snippet applies to a Java project containing `src/main/resources/config/app.properties`. `expand` evaluates Groovy template placeholders such as `app.version=${appVersion}`. Other resources remain untouched.

**Note:** `expand` evaluates template expressions; for untrusted inputs, use restricted substitution and proper escaping rather than allowing arbitrary expressions. Template input data must be tracked via task inputs.

### 3.4. `Properties.load(InputStream)`: A Classic Trap

Java's `java.util.Properties.load(InputStream)` reads streams using **ISO-8859-1/Latin-1** rules with Unicode escapes; it does not automatically assume your file is saved in UTF-8.

**Encoding bug when the file contains raw UTF-8 Unicode:**

~~~java
Properties p = new Properties();
try (InputStream in = Main.class.getResourceAsStream("/config/app.properties")) {
    p.load(in);
}
~~~

To preserve UTF-8 Vietnamese characters, pass a `Reader` with explicit charset:

~~~java
Properties p = new Properties();
try (InputStream in = Main.class.getResourceAsStream("/config/app.properties")) {
    if (in == null) {
        throw new IllegalStateException("Missing resource");
    }
    try (Reader reader = new InputStreamReader(in, StandardCharsets.UTF_8)) {
        p.load(reader);
    }
}
~~~

In Java, `Properties.load(Reader)` reads characters decoded by the `Reader`, so the Section 9 lab displays Vietnamese text properly. `ResourceBundle` in modern Java has its own charset rules; do not extrapolate them to `Properties.load(InputStream)`.

### 3.5. Terminals Can Misdisplay Even When Source, Resource, and Class Are Correct

If logs show mojibake while unit tests compare Java strings cleanly, check the **terminal's output encoding**. On Windows, console/JVM code pages may differ from UTF-8. On Linux/macOS, check your locale. Adjust terminal/font/encoding only with evidence; never revert project sources to a legacy charset just because one console displays characters wrong.

### 3.6. CRLF, LF, and BOM

- Windows editors may use CRLF while Linux uses LF; Git may convert line endings according to `.gitattributes`.
- A UTF-8 BOM at the start of a Java source file may be rejected by `javac` as an unexpected character depending on tool/version. Save Java sources as **UTF-8 without BOM** for reproducibility.
- If a generator writes files with `System.lineSeparator()`, output bytes will differ between Windows and Linux.
- Use **LF** for generated text when byte-for-byte reproducibility is required.
- For properties/text files, inspect both **raw bytes** and consumer decoding; no single Gradle flag fixes every boundary.

## 4. Paths: Project-Relative Rules and CWD Independence

File paths are a major source of drift between local machines, CI, Windows, Linux, and multi-project builds.

### 4.1. Common Mistakes

~~~groovy
def input = new File('src/main/resources/config/app.properties')
def output = new File('build/generated/example.txt')
def other = new File('C:\\Users\\somebody\\jdk\\lib')
~~~

**Problems:**
- `new File('relative/path')` resolves against the process **current working directory**, which is not guaranteed to be a subproject's `projectDir`.
- `build/generated` is hardcoded instead of using `layout.buildDirectory`'s `Provider`.
- `C:\Users\...` ties the build to one person's machine, breaking CI and Unix.
- Scripts can accidentally point to the root project when running `:module:generate` in a multi-project build.
- Hardcoding `/` or `\\` inside internal strings can break cross-OS compatibility.

### 4.2. Recommended Gradle APIs

~~~groovy
def configFile = layout.projectDirectory.file('config/app.properties')
def targetDir = layout.buildDirectory.dir('generated/config')
~~~

- `layout.projectDirectory.file(...)` returns a `RegularFile` relative to the project.
- `layout.buildDirectory.dir(...)` returns a `Provider<Directory>`, suitable for task outputs.
- `file('...')` in Gradle Project DSL also resolves relative to the project, yet `Provider`s/typed file properties offer cleaner lazy tracking.
- `project.layout.settingsDirectory` is not a standard `ProjectLayout` property like `projectDirectory`; do not guess APIs. If you need the root project layout, design an explicit input/path in a convention plugin.

### 4.3. Java Runtime CWD Is Another Issue

**Error-prone:**

~~~java
Path input = Path.of("src/main/resources/config/app.properties");
String text = Files.readString(input, StandardCharsets.UTF_8);
~~~

This depends on the **Java process working directory**. When running `gradlew run` inside the project root, it may happen to work, yet once packaged into a JAR and invoked via `java -jar` from another directory, the source path no longer exists.

**Better for packaged classpath resources:**

~~~java
try (InputStream in =
        Main.class.getResourceAsStream("/config/app.properties")) {
    if (in == null) {
        throw new IllegalStateException("Missing classpath resource");
    }
    // read via InputStreamReader(..., UTF_8)
}
~~~

A classpath resource is a **packaged asset**, not a source-tree filesystem path. The leading `/` in `Class.getResourceAsStream` searches from the **classpath root**; resource paths inside JARs always use `/` on every OS.

### 4.4. Case Sensitivity and Filenames

A file at:

~~~text
src/main/java/demo/Main.java
~~~

must match:

~~~java
package demo;
public class Main { }
~~~

On case-insensitive filesystems, `Main.java` and `main.java` may collide as the same name; on most Linux CI filesystems they are distinct. Likewise `/Config/App.properties` does not match `/config/app.properties` when building/running on a case-sensitive filesystem.

Keep file names, directory names, and resource references **exact in casing**, and verify Git-tracked filenames—especially after case-only renames on Windows/macOS.

### 4.5. Symlinks, Relative Paths, and CI Security

- Symlinks can point outside the workspace and work locally while failing in CI containers lacking the target.
- Using `../shared` to reach another module must be intentional with proper input declarations; never write into shared folders arbitrarily.
- Never concatenate untrusted user inputs directly into output paths without validating against path traversal (`..`) or absolute paths.
- In custom tasks, use `DirectoryProperty`/`RegularFileProperty` so sources/destinations are explicit and tracked by Gradle.

## 5. Duplicate Resources: Understanding Colliding Destination Paths

`processResources` is a task of type `ProcessResources` with `Copy` semantics. Resources from `src/main/resources` are copied by default to an output resource directory such as `build/resources/main`.

If two different sources emit:

~~~text
src/main/resources/config/app.properties
generated/resources/config/app.properties
                      |
                      v
             build/resources/main/config/app.properties
~~~

both claim the **relative destination path `config/app.properties`**. That is a **duplicate resource**, even though their absolute source paths differ.

Similarly, `Jar` can encounter two `META-INF/services/com.example.Service` entries from different inputs when building a fat/uber JAR.

### 5.1. `DuplicatesStrategy`: Five Values

| Value | When destination path collides |
| --- | --- |
| `DuplicatesStrategy.FAIL` | Throws `DuplicateFileCopyingException`, halting the task. Ideal for catching bugs / unclear ownership |
| `DuplicatesStrategy.EXCLUDE` | Keeps the **first** entry encountered in copy traversal order and drops subsequent ones |
| `DuplicatesStrategy.INCLUDE` | Allows duplicates; ZIP/JAR can hold multiple entries with the same name, while directory copies overwrite |
| `DuplicatesStrategy.WARN` | Emits a warning while behaving like `INCLUDE` |
| `DuplicatesStrategy.INHERIT` | Inherits strategy from the parent `CopySpec`; default at descriptor level |

**Important point:** `INHERIT` does not mean "always FAIL" or "always EXCLUDE" across every task and Gradle version. If no final policy is set, Gradle may throw an error demanding an explicit handling strategy. For predictable behavior, **set the strategy explicitly on the copy operation owner**.

### 5.2. Fail-Fast for Resources

~~~groovy
import org.gradle.api.file.DuplicatesStrategy

tasks.named('processResources', Copy) {
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

If two files map to the same relative destination path, the task fails instead of silently picking one. This is usually the **best default policy for production builds** unless merging is intentionally required.

**Do not switch straight to `EXCLUDE` just to turn the build green.** That can let an outdated or wrong-environment resource win silently, causing hard-to-trace runtime bugs.

### 5.3. Intentional Collision Demo

Create two folders:

~~~text
duplicates-lab/
├── srcA/config/feature.properties
├── srcB/config/feature.properties
└── build.gradle
~~~

Both files share relative path `config/feature.properties`. Add the task:

~~~groovy
plugins {
    id 'base'
}

tasks.register('copyDuplicateResources', Copy) {
    from 'srcA'
    from 'srcB'
    into layout.buildDirectory.dir('duplicate-demo')
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

Run:

~~~bash
./gradlew copyDuplicateResources
~~~

**Expected outcome:** the task reports a duplicate path and **FAILED**, without assuming identical error wording across all Gradle versions. To resolve it properly, decide **which source owns `config/feature.properties`** or remap destinations to avoid collision.

### 5.4. Preferred Fix: Clarify Ownership and Destination

If source A holds common configs and source B holds profile-specific configs, do not place both at the exact same destination path:

~~~groovy
tasks.register('copyProfiles', Copy) {
    from('srcA') {
        into 'common'
    }
    from('srcB') {
        into 'profiles'
    }
    into layout.buildDirectory.dir('profile-resources')
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

**Corresponding output:**

~~~text
build/profile-resources/common/config/feature.properties
build/profile-resources/profiles/config/feature.properties
~~~

These are two distinct paths. If the system genuinely requires a single `config/feature.properties`, select one source via explicit input/configuration rather than relying on incidental copy order.

### 5.5. When You Actually Need to Merge `META-INF/services/*`

In Java ServiceLoader JARs, each `META-INF/services/<interface-name>` lists implementation class names. Two libraries may carry the same service descriptor path with different entries. `EXCLUDE` drops the second library's implementation; `INCLUDE` creates duplicate JAR entries handled inconsistently by readers.

If building a **fat/uber JAR**, **merge service file contents** using a dedicated plugin/logic with clear semantics. The Shadow plugin provides `mergeServiceFiles()` when configured properly (external plugin, not built into Java core). Do not add `mergeServiceFiles` to projects not using the Shadow plugin.

**Distinction:** standard JARs hold project outputs while dependencies sit **on separate classpath entries**; the Java plugin's `jar` task does not unpack dependency JARs automatically. Resource collisions across dependencies become archive collisions only when explicitly flattening/unpacking/merging.

## 6. `processResources`: Copying Text and Binaries Safely

`src/main/resources` is the default resource root of the `main` source set. `processResources` copies them so the runtime classpath sees them.

### 6.1. Filtering a Specific UTF-8 Template

Suppose:

~~~text
src/main/resources/config/app.properties
~~~

Contents:

~~~properties
app.version=${appVersion}
app.greeting=Chào từ tài nguyên UTF-8
~~~

`build.gradle` snippet:

~~~groovy
version = '1.0.0'
def stableVersion = version.toString()

tasks.named('processResources', Copy) {
    duplicatesStrategy = DuplicatesStrategy.FAIL
    filteringCharset = 'UTF-8'

    inputs.property('appVersion', stableVersion)
    filesMatching('config/app.properties') {
        expand(appVersion: stableVersion)
    }
}
~~~

After copy/expand, the output file contains:

~~~properties
app.version=1.0.0
app.greeting=Chào từ tài nguyên UTF-8
~~~

The Section 9 lab uses this exact pattern.

**Why declare `inputs.property`?** `appVersion` affects the task's output. If `version` changes, Gradle must know an input changed instead of keeping stale output `UP-TO-DATE`. With filtering, input tracking varies by plugin/API; declaring the property explicitly aids auditing and avoids hidden reliance on untracked external variables.

### 6.2. Use `filesMatching` Instead of Filtering the Whole Tree

Avoid:

~~~groovy
tasks.named('processResources', Copy) {
    expand(appVersion: '1.0.0')
}
~~~

if `src/main/resources` contains PNG/ZIP/JKS files; this forces **every resource** through the template filter. Scope it inside `filesMatching('config/app.properties')` so only intended text files are transformed.

### 6.3. Use Line-Based `filter` When Template Expressions Are Unneeded

A straightforward token replacement:

~~~groovy
tasks.named('processResources', Copy) {
    filteringCharset = 'UTF-8'
    filesMatching('config/app.properties') {
        filter { String line ->
            line.replace('@APP_VERSION@', '1.0.0')
        }
    }
}
~~~

This snippet is an alternative to `expand` when sources use `@APP_VERSION@` tokens. From Gradle 10 onward, certain Ant `FilterReader` classes are no longer present on the build script classpath by default; **closure-based `filter`** shown above needs no Ant filter class. Avoid mixing two placeholder syntaxes in one template unless deliberate.

### 6.4. Never Modify `src/main/resources` During Processing

**Wrong:**

~~~groovy
tasks.named('processResources', Copy) {
    doFirst {
        file('src/main/resources/config/app.properties').text = 'new content'
    }
}
~~~

This side effect mutates the source tree before `Copy`, dirtying Git, breaking reproducibility, and causing races across projects/tasks.

**Right:** treat `src/main/resources` as immutable inputs; transform/copy into outputs under `layout.buildDirectory`. If resources are generated, use a dedicated generator task with declared inputs/outputs and wire its outputs into `processResources`.

## 7. Unstable Generated Code: Five Sources of Non-Determinism

Generated code is produced by annotation processors, OpenAPI/protobuf generators, resource template tasks, or custom Gradle tasks. A generated file should be a **deterministic function of its inputs**.

~~~text
Output = f(sources, config, generator version, toolchain, declared environment)
~~~

If identical inputs produce different outputs on every run, Gradle cannot reliably use incremental builds or build caching. Typical causes:

| Cause | Error-prone example | Redesign |
| --- | --- | --- |
| Current wall-clock time | `Instant.now()` written into generated Java header | Remove timestamp; if a build ID is needed, take a fixed version input |
| Random IDs | `UUID.randomUUID()` or random suffixes | Derive from coordinates/module/deterministic hash |
| Unstable ordering | `File.listFiles()` iterated directly | Sort by normalized relative path/identifier |
| Default encoding/newlines | `File.text = ...`/`System.lineSeparator()` | Write `UTF-8` with fixed `\n` |
| Absolute paths/hostnames | Writing `/home/ci/...` or `C:\...` into generated source | Use relative paths/normalized logical identifiers |
| Missing inputs | Task reads env var without `@Input` | Pass via `Property`/`Provider` declared as input |
| Overlapping outputs | Two generators write into shared `build/generated` | Give each task its own output directory |
| Unlocked generator version | Generator plugin uses dynamic version | Pin generator/plugin versions and test output |
| Machine-dependent Java toolchain | Local JDK 17, CI JDK 21 with JDK-sensitive codegen | Explicit toolchain/policy and tested targets |
| Generating into `src/main/java` | Task mutates tracked source files | Generate into `build/generated/sources/<task>/...` |

### 7.1. Never Use Timestamps to "Force Rebuilds"

**Wrong:**

~~~groovy
tasks.register('generateVersion') {
    doLast {
        def out = file('src/main/java/demo/BuildInfo.java')
        out.text = "// generated at " + new Date() + "\n"
    }
}
~~~

- Declares no inputs/outputs.
- Mutates the source tree directly.
- Output changes over time even when code/config do not.
- Task action uses `project.file(...)`, breaking configuration cache and build reproducibility.
- Can force `compileJava`/IDEs to recompile constantly.

To attach provenance to a release artifact, use a **controlled version and commit hash declared as inputs** in separate metadata—never inject timestamps or randomness into every Java source.

### 7.2. Output Directories Must Have Clear Owners

Use:

~~~text
build/generated/sources/greeting/java/
build/generated/sources/openapi/java/
build/generated/resources/build-info/
~~~

Each generator owns its output exclusively. If two tasks write to an unpartitioned `build/generated/sources`, Gradle cannot reliably infer dependencies/races and cached outputs may include another task's files.

**Rule:** Task B consumes Task A's output via a **task provider / output property** carrying task dependency metadata—never guess a path string hoping A already ran.

### 7.3. Input Annotations Govern Up-to-Date Checks

An ideal custom task type has:
- `@Input Property<String>`, `@InputFile RegularFileProperty`, `@InputFiles ConfigurableFileCollection` as needed.
- `@OutputDirectory DirectoryProperty` or `@OutputFile RegularFileProperty`.
- `@PathSensitive(PathSensitivity.RELATIVE)` on file inputs needing cache portability.
- `@TaskAction` performing real work only when the task executes.
- `TaskProvider` wiring generator and consumer.

Annotations let Gradle fingerprint inputs/outputs. If **a value affecting output is undeclared as an input**, Gradle can falsely mark the task `UP-TO-DATE` and keep stale artifacts. If **unnecessary inputs** are declared, harmless changes trigger rebuilds.

### 7.4. `UP-TO-DATE`, `FROM-CACHE`, and Reproducibility

| Status | Meaning |
| --- | --- |
| `UP-TO-DATE` | For the same task and local state, inputs/outputs are considered unchanged |
| `FROM-CACHE` | Task outputs restored from build cache when cacheable and cache key matches |
| Task actually executes | Input/output/implementation changed or task forced to rerun |
| `NO-SOURCE` | Source task has no source inputs to process |
| `SKIPPED` | Task skipped by rule/condition or another reason |

**Do not assume** an `UP-TO-DATE` task proves the artifact is byte-for-byte reproducible on another machine. Reproducibility requires **two independent builds with identical inputs/policies** yielding identical outputs; up-to-date is merely a local skip optimization when local state matches.

## 8. Annotation Processing and Plugin-Generated Sources

Java annotation processors typically run as part of `compileJava` when declared in the proper configuration:

~~~groovy
dependencies {
    annotationProcessor 'com.example:processor:1.0'
    compileOnly 'com.example:annotations:1.0'
}
~~~

This is an **illustrative snippet with placeholder coordinates**, not runnable without artifacts in a repository. `annotationProcessor` configures the processor path; `compileOnly` supplies annotation APIs at compile time without adding a default runtime dependency.

### 8.1. Do Not Arbitrarily Add Processors to Both `implementation` and `annotationProcessor`

The Gradle Java plugin separates the processor path from the compile classpath. If a processor library must run during compilation, place it in the proper configuration instead of relying on implicit classpath scanning. Misplacing it can prevent generation or produce a different graph on CI.

### 8.2. Compiler Owns Processor-Generated Files

With annotation processing integrated into `JavaCompile`, Gradle/the compiler manages the generated source location (per compiler/plugin). Do not additionally add that same generated folder to `sourceSets.main.java.srcDirs` when the compiler already compiles processor-generated sources; doing so risks double compilation and duplicate classes.

### 8.3. When Using External Generator Tasks

For OpenAPI, protobuf, or custom codegen plugins:
- Use the **task** provided by the plugin rather than launching the generator via `Exec` in top-level configuration.
- Declare generator version/schemas/templates/flags as inputs.
- Place generated sources under the build directory in a task-unique location.
- Wire the producer task into the source set/compile task via provider or task output property.
- If a generator is not incremental-safe, do not force caching just for speed.

**Warning:** generator plugins have their own task/output conventions; avoid arbitrarily overriding generated output directories when the plugin manages path conventions.

## 9. Complete Java 17 Practice Lab: UTF-8, Resource Templates, and Deterministic Codegen

This example intentionally includes:
- Java source and resource **containing UTF-8 Vietnamese text**.
- A generated Java class with **deterministic content** from an `@Input` string.
- Its own **`output directory`** under `build/generated/sources/greeting/java`.
- Wiring the Java source set to the generator's **`TaskProvider`** so Gradle infers the task dependency.
- Filtering only a single text resource with `filteringCharset='UTF-8'`.
- `processResources` configured with `DuplicatesStrategy.FAIL` so collisions are never masked.
- Java runtime using `Properties.load(Reader)` with UTF-8.
- Predictable stdout.

### 9.1. Directory Structure

~~~text
stable-build-lab/
├── settings.gradle
├── build.gradle
├── src/
│   └── main/
│       ├── java/
│       │   └── demo/
│       │       └── Main.java
│       └── resources/
│           └── config/
│               └── app.properties
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

If there is no Gradle Wrapper yet, use a Java 17-compatible installed Gradle to run `gradle wrapper` and commit the Wrapper to the repository. JDK 17 (or an appropriate Java toolchain resolver) is required. The lab uses no external Maven libraries.

### 9.2. `settings.gradle`

~~~groovy
rootProject.name = 'stable-build-lab'
~~~

### 9.3. `build.gradle` — Complete File

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.DuplicatesStrategy
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id 'application'
}

version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

// Small task type with clear inputs/outputs.
abstract class GenerateGreeting extends DefaultTask {
    @Input
    abstract Property<String> getMessage()

    @OutputDirectory
    abstract DirectoryProperty getDestinationDirectory()

    @TaskAction
    void generate() {
        File output = new File(
            destinationDirectory.get().asFile,
            'demo/generated/GeneratedGreeting.java'
        )
        output.parentFile.mkdirs()

        // Escape into a valid Java String literal.
        String escaped = message.get()
            .replace('\\', '\\\\')
            .replace('"', '\\"')
            .replace('\r', '\\r')
            .replace('\n', '\\n')

        // Deterministic content, no timestamps/randomness/absolute paths.
        String source = """package demo.generated;
public final class GeneratedGreeting {
    private GeneratedGreeting() { }
    public static String text() {
        return "${escaped}";
    }
}
"""
        output.setText(source, 'UTF-8')
    }
}

def generatedGreeting = tasks.register(
    'generateGreeting',
    GenerateGreeting
) {
    message.set('Xin chào từ mã sinh')
    destinationDirectory.set(
        layout.buildDirectory.dir('generated/sources/greeting/java')
    )
}

// Wire task provider, do not just hardcode a path string.
sourceSets {
    main {
        java.srcDir(generatedGreeting)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

def stableVersion = version.toString()

tasks.named('processResources', Copy) {
    duplicatesStrategy = DuplicatesStrategy.FAIL
    filteringCharset = 'UTF-8'

    // Expanded variable affects task output.
    inputs.property('appVersion', stableVersion)

    // Do not filter PNG, ZIP, JKS, or other resources.
    filesMatching('config/app.properties') {
        expand(appVersion: stableVersion)
    }
}

tasks.named('jar', Jar) {
    // Explicit for Gradle versions older than 9.0.
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

**Piece-by-piece explanation:**

- `GenerateGreeting` is a custom `DefaultTask` type with `@Input Property<String>` and `@OutputDirectory DirectoryProperty`. Gradle fingerprints both the message and output.
- `@TaskAction` runs only when the task executes. It writes no files during the configuration phase.
- The generated file has package `demo.generated` and matching path `demo/generated/GeneratedGreeting.java`.
- `output.setText(source, 'UTF-8')` avoids the JVM default charset.
- Generated code uses fixed newlines and never calls `Instant.now()` or `UUID.randomUUID()`.
- `sourceSets.main.java.srcDir(generatedGreeting)` adds the **task output directory** to the source set and informs Gradle of the producer–consumer dependency. No manual `compileJava.dependsOn('generateGreeting')` is needed here.
- `options.encoding` ensures `javac` reads Vietnamese characters in both handwritten and generated Java sources.
- `processResources` processes specifically `config/app.properties`; `inputs.property` tracks the template version.
- `DuplicatesStrategy.FAIL` errors when two copy sources share a destination resource path.
- `jar` configures reproducible entry ordering and timestamps. Starting in Gradle **9.0**, these settings are already default for archives under documented conditions; specifying them explicitly clarifies intent and supports earlier Gradle releases.

**Technical limitation:** The generator task uses its own output directory. If later changed to emit **multiple varying filenames**, implement cleanup for stale outputs inside the task's own directory; `@OutputDirectory` does not automatically guarantee old files vanish in every scenario. Never let another task write into the same destination directory.

### 9.4. `src/main/resources/config/app.properties`

**Save as UTF-8**, with exact contents:

~~~properties
app.version=${appVersion}
app.greeting=Chào từ tài nguyên UTF-8
~~~

After `processResources`, the placeholder becomes the version:

~~~properties
app.version=1.0.0
app.greeting=Chào từ tài nguyên UTF-8
~~~

Never place a second `config/app.properties` in another source root without an explicit merge policy.

### 9.5. `src/main/java/demo/Main.java`

~~~java
package demo;

import demo.generated.GeneratedGreeting;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Properties p = new Properties();

        try (InputStream input =
                 Main.class.getResourceAsStream("/config/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "Missing /config/app.properties"
                );
            }
            try (Reader reader =
                     new InputStreamReader(input, StandardCharsets.UTF_8)) {
                p.load(reader);
            }
        }

        System.out.println(GeneratedGreeting.text());
        System.out.println(p.getProperty("app.greeting"));
        System.out.println("Version: " + p.getProperty("app.version"));
    }
}
~~~

**Notes:**
- `GeneratedGreeting` is generated by the task, not handwritten in `src/main/java`.
- `Properties.load(Reader)` reads characters decoded by the `UTF-8` decoder.
- `getResourceAsStream("/config/app.properties")` loads a **classpath resource**, working when Gradle `run` uses classes/resources directories and also when packaged into a JAR with a proper classpath.
- Using UTF-8 does not depend on `user.dir` or `src/main/resources` paths at runtime.

### 9.6. Running the Lab

~~~bash
./gradlew clean run --quiet
~~~

**Exact stdout from the Java program (aside from any Gradle/toolchain logs):**

~~~text
Xin chào từ mã sinh
Chào từ tài nguyên UTF-8
Version: 1.0.0
~~~

Line 1 comes from the Gradle-generated Java source; line 2 comes from `.properties` in UTF-8; line 3 comes from `expand(appVersion: stableVersion)`.

If the Windows terminal displays garbled characters while app tests/debug strings hold accurate text, check terminal encoding/fonts before altering source file encodings.

### 9.7. Checking Generated File, Copied Resource, and Classes

Run:

~~~bash
./gradlew generateGreeting processResources compileJava --info
./gradlew run --info
./gradlew jar
~~~

Output locations per lab configuration:

~~~text
build/generated/sources/greeting/java/demo/generated/GeneratedGreeting.java
build/resources/main/config/app.properties
build/classes/java/main/demo/Main.class
build/classes/java/main/demo/generated/GeneratedGreeting.class
build/libs/stable-build-lab-1.0.0.jar
~~~

Gradle `compileJava` may use incremental compilation and task statuses vary per run. Wiring `generateGreeting` into the compile source set ensures Gradle generates the file before compiling rather than relying on shell command order.

### 9.8. Verifying Up-to-Date Behavior

After running once, try:

~~~bash
./gradlew run --info
./gradlew compileJava --info
~~~

When inputs and outputs are unchanged, Gradle typically marks `generateGreeting`/`compileJava`/`processResources` as `UP-TO-DATE` where applicable. `run` (`JavaExec`) still runs because it executes the program rather than producing cacheable outputs like `JavaCompile`.

To verify the generator does not depend on wall-clock time:

~~~bash
./gradlew generateGreeting --rerun-tasks
./gradlew generateGreeting --rerun-tasks
~~~

Compare the **bytes** of `GeneratedGreeting.java` between both runs: they must be identical if message and tool version are unchanged. Do not look only at `mtime`, since rewriting a file updates its filesystem timestamp even when byte contents remain identical.

## 10. Intentional Error Exercises: Before-and-After Observation

### 10.1. Compiler Encoding Error

1. Keep `Main.java` containing Vietnamese text or add a Java string `"Tiếng Việt"`.
2. Temporarily change `options.encoding = 'UTF-8'` to an incompatible charset and run `compileJava`.
3. Observe the error/mis-decoding (depending on bytes/charset, either a compile error or corrupted string at runtime).
4. Restore `UTF-8` and re-run.

**Do not convert original sources to a legacy charset** just to provoke a specific message; the goal is understanding the encoding boundary. Exact symptoms vary by compiler and charset.

### 10.2. Java Runtime Resource Encoding Error

In `Main.java`, replace:

~~~java
try (Reader reader =
         new InputStreamReader(input, StandardCharsets.UTF_8)) {
    p.load(reader);
}
~~~

with:

~~~java
p.load(input);
~~~

When `app.greeting` contains UTF-8 Vietnamese, `Properties.load(InputStream)` decodes as Latin-1 and produces a garbled string. Restore `InputStreamReader(..., UTF_8)` to fix the boundary properly.

### 10.3. Duplicate Resource Error

Create an extra file:

~~~text
extra-resources/config/app.properties
~~~

with any content, then add to `build.gradle`:

~~~groovy
sourceSets {
    main {
        resources.srcDir('extra-resources')
    }
}
~~~

Run:

~~~bash
./gradlew processResources
~~~

**Expected result:** since two files share target path `config/app.properties` and the task enforces `DuplicatesStrategy.FAIL`, `processResources` reports a duplicate and fails. Remove the extra source dir or fix naming/resource ownership to resolve.

**Never** switch the entire build to `duplicatesStrategy=EXCLUDE` to "hide" the second copy. If file traversal order changes, you may silently package unintended contents.

### 10.4. Nondeterministic Generated Code Error

Inject into the generator:

~~~groovy
String source = "// generated at " + new Date() + "\n" + source
~~~

This illustrates an **intentional anti-pattern**: each time the task runs, identical inputs yield different output bytes. Since `@Input` remains only `message`, Gradle **does not know wall-clock time is an input**, so:
- On normal runs the task stays `UP-TO-DATE` without regenerating.
- With `--rerun-tasks`, outputs change even though declared inputs stayed identical.
- Cache/reproducibility for identical inputs cannot be trusted.

Remove the timestamp from the generator to fix the root cause.

### 10.5. Runtime Path Error

Replace `getResourceAsStream(...)` with reading `Path.of("src/main/resources/config/app.properties")`. Running from the project directory may happen to locate the source file, yet running from another directory or inside a JAR fails—and **skips the expanded version** too. That is why classpath resources are the right mechanism for packaged data.

## 11. Reproducible JARs: Understanding Entry Order and Timestamps

An application can produce identical `.class` files while JAR checksums still change because of ZIP metadata.

### 11.1. Archive Controls

~~~groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

`AbstractArchiveTask` is Gradle's archive task base type; import it if your build script does not resolve it automatically. From Gradle 9.0+, reproducible timestamps/ordering are **default** per current docs; explicit configuration helps maintain compatibility with older versions or document policy clearly.

- `preserveFileTimestamps=false` prevents source `mtime` values from entering ZIP/JAR entries.
- `reproducibleFileOrder=true` enforces consistent entry ordering.
- Neither flag fixes generated files containing timestamps, UUIDs, hostnames, or absolute paths.
- Manifest attributes, compiler/vendor/version, resource template inputs, or packaged dependency versions can still alter outputs.

### 11.2. Verifying Two Clean Builds

Linux/macOS:

~~~bash
./gradlew clean jar
sha256sum build/libs/stable-build-lab-1.0.0.jar

./gradlew clean jar
sha256sum build/libs/stable-build-lab-1.0.0.jar
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean jar
Get-FileHash build/libs/stable-build-lab-1.0.0.jar -Algorithm SHA256

.\gradlew.bat clean jar
Get-FileHash build/libs/stable-build-lab-1.0.0.jar -Algorithm SHA256
~~~

Given identical sources, Gradle Wrapper, JDK/toolchain, settings, and stable generator, checksums are **expected** to match. If they differ, inspect JAR entries/timestamps/manifest/generated data/bytecode differences. Do not claim all builds across arbitrary OSes/JDK vendors become byte-for-byte identical solely from those two archive flags.

### 11.3. What Makes Generated Code "Reproducible"?

A stable generator:
- Never writes timestamps, random IDs, default locale data, or absolute paths.
- Sorts input traversal consistently.
- Normalizes newlines and encoding.
- Owns its own output root tracked by Gradle.
- Declares input properties for everything affecting output bytes.
- Never mutates the source tree.
- Produces identical bytes across repeated runs with identical inputs.

Once those hold, build caching has a sound foundation. Yet **cacheability** also requires the task to be marked cacheable without hidden external state; do not slap `@CacheableTask` onto every generator before verifying independence and determinism.

## 12. Generated Resources: Wiring Task Output into `processResources`

Beyond Java sources, you may want to generate text resources like `META-INF/build-info.txt` from a fixed version.

**Illustrative snippet** using a custom task with clear inputs/outputs inside a compatible Java project:

~~~groovy
abstract class GenerateBuildInfo extends DefaultTask {
    @Input
    abstract Property<String> getVersionLabel()

    @OutputDirectory
    abstract DirectoryProperty getResourceDirectory()

    @TaskAction
    void writeInfo() {
        File f = new File(
            resourceDirectory.get().asFile,
            'META-INF/build-info.txt'
        )
        f.parentFile.mkdirs()
        f.setText("version=" + versionLabel.get() + "\n", 'UTF-8')
    }
}

def generateBuildInfo = tasks.register(
    'generateBuildInfo', GenerateBuildInfo
) {
    versionLabel.set('1.0.0')
    resourceDirectory.set(
        layout.buildDirectory.dir('generated/resources/build-info')
    )
}

tasks.named('processResources', Copy) {
    from(generateBuildInfo)
}
~~~

**Notes:**
- This is a **separate extension**, not required in the Section 9 lab.
- `processResources.from(generateBuildInfo)` accepts outputs from the task provider, letting Gradle infer the producer–consumer relationship.
- The output root belongs solely to `generateBuildInfo`, never overwriting `src/main/resources`.
- If a regular `META-INF/build-info.txt` already exists in resources, `FAIL` catches the duplicate; resolve ownership.
- If the task also reads a commit SHA from the environment, declare that SHA as an input; for reproducible releases use a deterministic SHA supplied by the pipeline rather than running untracked Git commands casually inside a task.

## 13. Source Sets, Resource Paths, and Classpath

### 13.1. Java Plugin Conventions

| Source | Default directory | Output/consumer |
| --- | --- | --- |
| Main Java | `src/main/java` | `compileJava` → `build/classes/java/main` |
| Test Java | `src/test/java` | `compileTestJava` → `build/classes/java/test` |
| Main resources | `src/main/resources` | `processResources` → `build/resources/main` |
| Test resources | `src/test/resources` | `processTestResources` → `build/resources/test` |
| Generated Java (custom) | Dedicated task output under `build/generated/sources/...` | Wired to `sourceSets.main.java.srcDir(taskProvider)` |
| Generated resources | Dedicated task output under `build/generated/resources/...` | Wired to `processResources.from(taskProvider)` |

Output paths are Java plugin conventions and can be customized; avoid hardcoding them as inputs to new tasks when a `Provider`/property can be wired directly.

### 13.2. How Resources in a JAR Are Read

With `src/main/resources/config/app.properties`, a standard `jar` contains entry `config/app.properties`. In Java:

~~~java
Main.class.getResourceAsStream("/config/app.properties")
~~~

The leading `/` makes it an **absolute resource name relative to the classpath root**, not an OS absolute filesystem path. Never write `getResourceAsStream("src/main/resources/config/app.properties")` because `src/main/resources` is not part of the resource path inside the JAR.

### 13.3. Why Do Duplicate Class Errors Happen?

If you both keep a generated `GeneratedGreeting.java` in `src/main/java` and add a task output source directory containing a class with the same package/name, `javac` reports `duplicate class: demo.generated.GeneratedGreeting`. This is a **source/class declaration collision**, distinct from duplicate resources in `Copy`. No `DuplicatesStrategy.EXCLUDE` properly fixes declaring two Java classes with the same qualified name in one compile source set.

Inspect `sourceSets`, compile task sources, generated directories, and annotation processor outputs to verify **who owns the generated type**.

## 14. Common Failures: Quick Diagnostic Reference

| Log / symptom | Failure class | Verification step |
| --- | --- | --- |
| `unmappable character for encoding US-ASCII` | Java source encoding | Inspect source bytes, `JavaCompile.options.encoding` |
| Java console prints `ChÃ o` | Runtime decoding or terminal | Check `Properties.load(InputStream)` vs. `Reader(UTF_8)` |
| Generated Java contains garbled text | Generator output encoding | `setText(..., 'UTF-8')`, Java source encoding |
| `DuplicateFileCopyingException` | `Copy`/`Jar` resources | Find two sources sharing relative destination path |
| `Entry ... is a duplicate` | `CopySpec` duplicates policy | Choose owner; `FAIL` for fail-fast |
| Java code throws `FileNotFoundException` in CI | CWD/absolute path/case sensitivity | `layout.*` or classpath resources |
| `NoClassDefFoundError` | Runtime classpath/packaging | Dependencies, JAR manifest, classpath |
| `duplicate class` | Source generation | Search source sets, generated Java outputs |
| `processResources` passes yet resource missing | Wrong resource path/pattern | Check `build/resources/main`, JAR entries, `getResourceAsStream` |
| `compileJava` reruns continually | Input/output/generator nondeterminism | `--info` reasons, inspect generated bytes |
| `jar` checksum changes after `clean` | Reproducibility | Compare JAR entry metadata, manifest, generated content |
| `Task ... uses output of ... without dependency` | Missing implicit dependency | Wire provider/output property instead of raw path |
| Unexpected cache miss | Input fingerprint changed | Check relative paths, normalized inputs, toolchain/env |
| Build mutates source tree | Configuration/task side effect | Move outputs under `layout.buildDirectory` |
| Works on Windows, fails on Linux casing | File naming | Check exact casing in Git |
| `java -version` differs from Gradle compiler | Gradle toolchain | Check Java toolchain and Gradle JVM separately |

### 14.1. Layered Verification Commands

~~~bash
./gradlew compileJava --info
./gradlew processResources --info
./gradlew jar --info
./gradlew run --quiet
./gradlew clean build --info
./gradlew help --configuration-cache
./gradlew help --configuration-cache
~~~

- `--info` shows task execution and reasons a task was not `UP-TO-DATE` in most cases.
- `--rerun-tasks` helps **test generator output determinism**, though it is not a production fix.
- `--configuration-cache` validates configuration-side behavior; build cache and configuration cache are two separate mechanisms.
- `run` commands exist only when the Application plugin or a plugin providing `run` is applied.
- On CI, avoid publishing logs containing private repository URLs, credentials, or secret file paths.

### 14.2. Checking What Is Inside the JAR

On a machine with a JDK:

~~~bash
jar tf build/libs/stable-build-lab-1.0.0.jar
~~~

In the lab's output, look for:
- `demo/Main.class`.
- `demo/generated/GeneratedGreeting.class`.
- `config/app.properties`.

Do not look for `src/main/resources/...` inside the JAR because files are copied relative to the resource root. If a file is missing, inspect `processResources`/`jar` inputs and task dependencies rather than immediately adding absolute resource paths to Java code.

### 14.3. Duplicate Resources Coming from Dependency JARs

If the runtime classpath includes two JARs both containing `META-INF/services/...`, the Java classloader/`ServiceLoader` accesses multiple service descriptors per classpath; that is **not automatically a `processResources` duplicate** in your project. Duplicate entry errors arise when you **merge/unpack** multiple JARs into a single output archive or copy tree.

Never fix a classpath problem by deleting arbitrary resources from all dependencies. Determine whether you are building a fat JAR and configure the merge policy on the specific archive-building task.

## 15. Recommendations for CI and Multi-Project Builds

### 15.1. Every File-Generating Task Should Own Its Output

In multi-project builds:

~~~text
:api:generateSources   -> api/build/generated/sources/api/
:client:generateSources-> client/build/generated/sources/client/
:server:generateConfig -> server/build/generated/resources/config/
~~~

Never write outputs into a shared root folder like root's `build/generated/java` or another project's `src/main/java`. Under `--parallel`, overlapping tasks can race to delete or overwrite files.

### 15.2. Do Not Assume Local and CI Share the Same Paths

All source/resource paths should be configured relatively via the Gradle Layout API or file properties. A CI workspace might be `/home/runner/work/...` while a Windows developer uses `D:\work\...`, and build logic must never embed those absolute paths into generated files.

If an external tool strictly needs an absolute path in **process arguments**, obtain it from a `Provider` at configuration/execution as appropriate, while **never embedding absolute paths into artifact bytes** unless genuinely required as an explicit declared business input.

### 15.3. Pin Environmental Factors Affecting Bytecode

- Pin the Gradle Wrapper.
- Use explicit Java toolchains and `options.release`.
- Pin generator/plugin versions; avoid arbitrary dynamic plugin versions.
- Standardize on UTF-8 and LF in the repository and generators.
- Do not rely on default locale or timezone in generated data.
- Use reproducible archive options and compare hashes in CI where needed.
- Use dependency locking/verification when reproducible dependency graphs and supply-chain integrity matter.

### 15.4. Use `.gitattributes` for Text Files

General repository policy example:

~~~gitattributes
*.java text eol=lf
*.groovy text eol=lf
*.properties text eol=lf
*.xml text eol=lf
~~~

This is a **newline policy sample**, not encoding enforcement: save files as UTF-8 in your editor and check legacy data during migration. For binary files, never force `text`; Git auto-detects binaries, though explicit `binary` patterns can be added.

## 16. Exercises with Answers

### Exercise 1 — UTF-8 Source

`Main.java` contains UTF-8 Vietnamese strings; Gradle `compileJava` reports `unmappable character`. What should you check?

**Answer:** Verify source file bytes/encoding are truly UTF-8; set `tasks.withType(JavaCompile).configureEach { options.encoding='UTF-8' }`; check compiler/JDK and file BOM. Do not use `options.release` to fix encoding.

### Exercise 2 — UTF-8 Resource

`app.properties` is copied/filtered as UTF-8, yet Java prints garbled Vietnamese. Where could the bug be?

**Answer:** Java may be calling Latin-1 `Properties.load(InputStream)`; use `InputStreamReader(..., UTF_8)` with `Properties.load(Reader)`. If the Java `String` is valid yet the console still garbles it, check terminal encoding.

### Exercise 3 — Relative Paths

Why can `new File('src/main/resources/config/app.properties')` in a custom task fail in a multi-project build?

**Answer:** It depends on the process CWD, not guaranteed to be the subproject directory. Use `layout.projectDirectory.file(...)` for inputs and `layout.buildDirectory.dir(...)` for outputs.

### Exercise 4 — Classpath Resources

When packaged as a JAR, should an app read `src/main/resources/config/app.properties` via the `Path` API?

**Answer:** Not for packaged resources. The runtime path is `/config/app.properties` on the classpath; use `getResourceAsStream`.

### Exercise 5 — Duplicate Policy

Two files from different folders copy to `config/app.properties`. Does `EXCLUDE` solve the root cause?

**Answer:** Not reliably. It keeps the first and drops the second, hiding ownership bugs. Prefer `FAIL` to surface conflicts; then fix the sources, remap destinations, or merge intentionally.

### Exercise 6 — `WARN` vs. `INCLUDE`

How does `WARN` differ from `INCLUDE`?

**Answer:** `WARN` logs a warning while creating duplicates identically to `INCLUDE`; ZIP archives can end up with multiple entries of the same name, while directory targets overwrite.

### Exercise 7 — Generated Sources

Two custom tasks both write into `build/generated/sources`; one cleans stale outputs and deletes the other's files. What is the bug?

**Answer:** Overlapping outputs and unclear task ownership. Separate output directories and wire dependencies via task providers/outputs.

### Exercise 8 — Missing Input

A generator reads `System.getenv('BUILD_ID')` without declaring an input. What can happen?

**Answer:** Changing the env value may leave the task `UP-TO-DATE`, and identical declared inputs can produce differing outputs; declare inputs explicitly via `Provider`/`Property` and question whether it truly belongs in generated contents.

### Exercise 9 — Time-Dependent Generated Code

A generator writes `Instant.now()` into Java headers. Two `--rerun-tasks` runs yield different hashes. How to fix?

**Answer:** Remove timestamps/randomness; if provenance is needed, pass a fixed release-pipeline input, normalize output, and declare byte-affecting data as `@Input`.

### Exercise 10 — JAR Reproducibility

Are `reproducibleFileOrder=true` and `preserveFileTimestamps=false` enough to guarantee identical JAR hashes across every machine?

**Answer:** No. They stabilize only archive entry ordering and timestamps; class files/toolchains, manifests, generated contents, resources, and dependency graphs must also be controlled.

### Exercise 11 — Lab Practice

Complete Section 9, then:
1. Run `./gradlew clean run --quiet` and verify the three stdout lines.
2. Run `jar tf` to inspect class and resource paths in the JAR.
3. Add the duplicate resource from Section 10.3; verify `processResources` FAILS.
4. Remove the duplicate, run `clean jar` twice, and compare SHA-256 hashes.
5. Change `stableVersion`/`version`, verify `processResources` re-runs and resource output updates.
6. Inject a timestamp into the generator, run twice with `--rerun-tasks`, observe differing bytes, then revert.
7. Test on Windows/macOS/Linux if available, verifying case-sensitive filenames and UTF-8.

**Success criteria:** You can pinpoint which boundary decoded bytes with the wrong encoding; distinguish CWD paths from Gradle Layout and Java classpaths; select a duplicates strategy by policy; and prove generated Java/resource outputs are deterministic functions of declared inputs.

## 17. Pre-CI Build Checklist

- [ ] `JavaCompile.options.encoding` set to UTF-8 for Java sources.
- [ ] Resource filtering applied only to known text files with `filteringCharset='UTF-8'`.
- [ ] Java runtime decodes text explicitly, never mistaking `Properties.load(InputStream)` for UTF-8.
- [ ] No hardcoded machine absolute paths or reliance on `new File(relative)`.
- [ ] Resource paths in Java use classpath semantics for packaged resources.
- [ ] File/folder name casing verified for Linux CI.
- [ ] Using `layout.projectDirectory`/`layout.buildDirectory` and typed task file properties.
- [ ] `processResources`/`Copy`/`Jar` have explicit duplicate policies; no unexamined `EXCLUDE` workarounds.
- [ ] Template inputs declared; binary assets never filtered.
- [ ] Every generator owns its own output location under the build directory.
- [ ] Generated sources/resources wired via `TaskProvider`/output properties rather than raw paths.
- [ ] Generators write no timestamps/randomness/host paths unless backed by fixed policy/inputs.
- [ ] Output files have consistent encoding and line endings.
- [ ] Tested `UP-TO-DATE` and `--rerun-tasks` to detect non-determinism.
- [ ] Archives configure reproducible timestamps/ordering; SHA-256 verified when needed.
- [ ] No writes into the source tree during `processResources`/generator actions.
- [ ] Gradle Wrapper, toolchains, and generator plugin versions pinned as required.
- [ ] CI failures investigated at the failing phase instead of blindly wiping caches or disabling checks.

## 18. Official Gradle Documentation

- [Gradle — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html): paths, `CopySpec`, `from`/`into`, content filtering, charsets, archive behaviors.
- [Gradle — Copy Task DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Copy.html): `filteringCharset`, `filesMatching`, duplicates strategy.
- [Gradle — ProcessResources DSL](https://docs.gradle.org/current/dsl/org.gradle.language.jvm.tasks.ProcessResources.html): Java resource copy semantics.
- [Gradle — DuplicatesStrategy API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/DuplicatesStrategy.html): `FAIL`/`EXCLUDE`/`INCLUDE`/`WARN`/`INHERIT`.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): generated sources, Java source sets, and compilation errors.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `JavaCompile`, `processResources`, `jar`, Java toolchains.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, inferred dependencies, up-to-date checks, and stale outputs.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, lazy providers.
- [Gradle — Reproducible Builds](https://docs.gradle.org/current/userguide/best_practices_security.html): reproducible archives and binary integrity.
- [Gradle — Jar DSL](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html): `preserveFileTimestamps` and `reproducibleFileOrder`.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cacheable tasks and input normalization.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): avoiding configuration-time side effects.