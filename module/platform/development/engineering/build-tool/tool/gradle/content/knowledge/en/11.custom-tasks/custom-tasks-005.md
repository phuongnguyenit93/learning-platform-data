# Distinguishing `@Internal`, `@Optional`, and Tracked Data in Gradle Custom Tasks

## 1. The problem: declaring accurately so Gradle knows when to run a task

When writing a **custom task** in Gradle, the hard part is not just the code inside `@TaskAction`. More importantly, you must express accurately **which inputs determine the result**, **which outputs are produced**, and **which values only assist execution without altering the result**. These declarations govern up-to-date checking, the Build Cache, and correctness when a task is consumed by other tasks.

Two annotations are frequently confused:

- **`@Internal`**: the property is **excluded from Gradle's input/output tracking**. Changing this property alone does not make the task out-of-date; nor is its presence validated. Only use it when the property genuinely does not determine outputs or tracked outcomes.
- **`@Optional`**: a modifier for a property that **remains an input or output**, yet allows the property to **have no value**. When a value is present, Gradle still validates/fingerprints it. It must accompany `@Input`, `@InputFile`, `@OutputFile`, or another valid annotation.

**You must not combine `@Internal` and `@Optional` on the same getter.** Gradle treats this as a validation error: internal is already considered non-required, while optional must accompany a genuine input/output annotation.

Examples: `diagnosticLabel` printed only to logs → can be `@Internal`; `header` appended to the report file if present → `@Optional` + `@Input`; `templateFile` read if present to generate content → `@Optional` + `@InputFile` with path normalization; the generated report file → `@OutputFile`.

This lesson focuses on **custom tasks**, applying to `build.gradle.kts` and Kotlin/Java task types, with complete Kotlin DSL examples. You need a Gradle Wrapper compatible with your Gradle version. When a build script runs in Kotlin DSL, annotations on Gradle managed properties are normally placed on the **getter** with the `@get:` prefix.

## 2. Task lifecycle and tracked data mechanism

Gradle typically proceeds through initialization → configuration → execution. During configuration, plugins and build scripts construct the task model, wiring `Property<T>`, `Provider<T>`, input/output files, and dependencies; during execution, Gradle decides which tasks need their actions run and executes them as needed.

~~~text
Custom Task
├── Tracked inputs
│   ├── @Input / @InputFile / @InputFiles / @InputDirectory
│   ├── @Classpath / @CompileClasspath / @Nested ...
│   └── @Optional + a valid input annotation
├── Outputs
│   ├── @OutputFile / @OutputDirectory ...
│   └── @Optional + output annotation (when genuinely optional)
├── Not tracked
│   └── @Internal: metadata not considered in fingerprint
└── @TaskAction: executes if task is not skipped
~~~

If the task previously ran with identical inputs and required outputs remain valid, Gradle can use **`UP-TO-DATE`** to skip running the action. If an appropriate Build Cache exists and the task is cache-eligible, Gradle can restore cached outputs with **`FROM-CACHE`** status. Conversely, if a critical input is left undeclared, Gradle may **skip incorrectly** and leave stale outputs behind.

Two distinct concepts:

- **Up-to-date checking**: Gradle compares fingerprints of the current task's inputs/outputs against known state to avoid rerunning unnecessarily.
- **Build Cache**: Gradle can store/restore outputs based on inputs and implementation of eligible tasks. `@CacheableTask` opts a custom task in, yet **does not automatically make a poorly modeled task correct**.

Annotations like `@Internal` and `@Optional` are part of the **data contract**; they do not directly create files, execute task code, or replace dependencies between tasks.

## 3. `@Internal`: untracked, no required presence check

The Gradle API specifies `@Internal` on a task property getter to indicate the property **is ignored for up-to-date checking**. Changing only an internal property gives Gradle no reason from that property to rerun the task. The fact that `@Internal` is implicitly optional **does not make it equivalent** to `@Optional` on a tracked input.

Cases that are typically suitable:

- Log labels, progress display hints, diagnostic notes **not written into outputs** and not altering managed side effects.
- A getter **derived** completely from other `@Input` properties that are already fully tracked; marking it as an input too could double-count the same data.
- Metadata used to organize internal configuration without determining how artifacts are generated.
- Supporting data that is neither an input nor an output and needs no Gradle presence validation; consider specialized annotations like `@Console` or `@LocalState` if more appropriate.

**Do not use `@Internal` to hide real inputs:** package names, template files, language levels, feature toggles, schema versions, paths affecting artifacts, serialization settings, or metadata embedded into files must all be modeled using proper inputs/outputs.

Anti-pattern example:

~~~kotlin
abstract class WrongGenerate : DefaultTask() {
    // Wrong: mode alters file contents yet is hidden from tracking.
    @get:Internal
    abstract val mode: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("mode=" + mode.get(), Charsets.UTF_8)
    }
}
~~~

This is an **illustrative mis-modeled snippet** (requires importing types/annotations to compile), not recommended practice. If `mode` changes while the old output remains intact, Gradle may treat the task as `UP-TO-DATE`. Fix by using `@get:Input` for `mode`. Do not turn on `--rerun-tasks` to mask the bug: forcing execution only fixes one run without fixing how Gradle tracks inputs.

### Secrets and external services

A secret may be sensitive, yet that **does not automatically make it `@Internal`**. If a secret actually affects outputs, omitting it corrupts the cache key. If a task sends HTTP requests, publishes artifacts, updates a database, or sends emails, these may be side effects unsuitable for the Build Cache; task/credential design and cacheability require separate evaluation. Do not slap `@Internal` on every token just to declare a build deterministic. For tasks with external side effects, review `@DisableCachingByDefault`, Gradle credentials APIs, and project security policies.

## 4. `@Optional`: allowed to be absent, yet values remain meaningful

`@Optional` is a modifier annotation: using `@Optional` alone without a corresponding input/output annotation is a **validation error**. It can pair with `@Input`, `@InputFile`, `@InputDirectory`, `@InputFiles`, `@Nested`, or supported output annotations, depending on the Gradle API.

~~~kotlin
@get:Input
@get:Optional
abstract val header: Property<String>

@get:InputFile
@get:Optional
@get:PathSensitive(PathSensitivity.NONE)
abstract val templateFile: RegularFileProperty
~~~

These two declarations are **class fragments** meant to sit inside a custom task with appropriate imports; not a complete file. In the first case:

- Leaving `header` **unset/absent** is valid.
- When `header` is present, its value is a tracked input. Changing absent → present, present → absent, or changing its content can require regenerating the output.
- `header.get()` **does not become safe** when the property is absent. If unset, `get()` throws an exception; use `orNull`/`getOrElse(...)` or check `isPresent` in the action.

In the file input case:

- Leaving `templateFile` absent is valid.
- If a provider points to an **existing file**, Gradle tracks its contents/path per normalization.
- If the user supplied a path yet the file **does not exist**, `@Optional` does not mean Gradle skips validation. Do not equate "property absent" with "file path set yet file missing".

`@Optional` does not mean the task will automatically be **SKIPPED** when the input is missing. It only controls whether the property must be supplied. To skip a task when a source file collection is empty, see `@SkipWhenEmpty` with the corresponding file input annotation. If the task should still run and produce default output, `@TaskAction` itself must handle the absent state.

### Quick comparison table

| Annotation | Tracked when present? | Allows absent? | Primary effect |
| --- | --- | --- | --- |
| `@Input` | Yes | No by default | Tracks values like String/Boolean/Number. |
| `@Input` + `@Optional` | Yes | Yes | An input value that may remain unset. |
| `@InputFile` + `@PathSensitive` | Yes | No by default | Tracks a required file. |
| `@InputFile` + `@Optional` + `@PathSensitive` | Yes | Yes, if property is unset | Optional input file still tracked when present. |
| `@OutputFile` | Manages output | No by default | Task produces one output file. |
| `@OutputFile` + `@Optional` | Manages output when declared | Yes | Output only created in certain valid cases. |
| `@Internal` | **No** | Implicitly not required to be present | Not a Gradle-tracked input/output. |
| `@Internal` + `@Optional` | **Invalid** | Not applicable | Validation error, do not use. |

## 5. Complete example: a task combining all three property kinds

Create a Gradle project with a Wrapper. `settings.gradle.kts`:

~~~kotlin
rootProject.name = "tracking-lab"
~~~

Complete standalone `build.gradle.kts`:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.Optional
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GenerateGreeting : DefaultTask() {

    // Required input, always affects content.
    @get:Input
    abstract val recipientName: Property<String>

    // Optional input: absent is valid, present is tracked.
    @get:Input
    @get:Optional
    abstract val salutation: Property<String>

    // Only changes action log, does not alter output file.
    @get:Internal
    abstract val diagnosticTag: Property<String>

    // Artifact owned by the task.
    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val name = recipientName.get()
        val prefix = salutation.orNull
        val message = if (prefix == null) {
            "Xin chào, " + name + "!"
        } else {
            "Xin chào, " + prefix + " " + name + "!"
        }

        val file = reportFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText(message + "\n", Charsets.UTF_8)

        logger.lifecycle(
            "Generated " + file.name +
                " [diagnostic=" + diagnosticTag.get() + "]"
        )
    }
}

tasks.register<GenerateGreeting>("generateGreeting") {
    recipientName.set(
        providers.gradleProperty("recipient").orElse("An")
    )

    // Without -Psalutation, the provider remains absent.
    salutation.set(providers.gradleProperty("salutation"))

    diagnosticTag.convention(
        providers.gradleProperty("diagnosticTag").orElse("local")
    )

    reportFile.set(layout.buildDirectory.file("generated/greeting.txt"))
}
~~~

**Design explanation:**

1. `recipientName` is required to build the output; `@Input` ensures name changes are tracked. `orElse("An")` supplies a default so it is never absent.
2. `salutation` has no default: absence is a meaningful state. When a user passes `-Psalutation=Anh`, output changes; `@Optional + @Input` accurately tracks both absent and present states.
3. `diagnosticTag` is only used for `logger.lifecycle` and is not written into the file. It can be `@Internal`. If the task is `UP-TO-DATE`, the action does not run and the "Generated ..." log does not appear either; that is proper behavior.
4. `reportFile` is `@OutputFile`, so Gradle knows the produced file. The action writes the file at execution time, not configuration time.
5. `@CacheableTask` allows caching assuming deterministic inputs/outputs and logic. It does not automatically verify that an `@Internal` annotation is valid; that responsibility rests with the task author.
6. `Provider` from `providers.gradleProperty(...)` is wired into Gradle managed properties; no need to read with `get()` during configuration. The action only reads task values at execution time.

### Experimenting with changing each property

~~~bash
# First run: output from default inputs
./gradlew generateGreeting --no-build-cache --console=plain

# Unchanged inputs and outputs
./gradlew generateGreeting --no-build-cache --console=plain

# Change only diagnosticTag
./gradlew generateGreeting -PdiagnosticTag=ci --no-build-cache --console=plain

# Change required input
./gradlew generateGreeting -Precipient=Binh --no-build-cache --console=plain

# Provide optional input
./gradlew generateGreeting -Precipient=Binh -Psalutation=Anh --no-build-cache --console=plain

# Omit optional input again
./gradlew generateGreeting -Precipient=Binh --no-build-cache --console=plain
~~~

Contents of `build/generated/greeting.txt` (each case includes a trailing newline):

| Case | File content |
| --- | --- |
| Default | `Xin chào, An!` |
| Only `-PdiagnosticTag=ci` changed | Still `Xin chào, An!`; action can be skipped. |
| `-Precipient=Binh` | `Xin chào, Binh!` |
| `-Precipient=Binh -Psalutation=Anh` | `Xin chào, Anh Binh!` |
| `-Precipient=Binh` (`salutation` omitted again) | `Xin chào, Binh!` |

Runs with unchanged inputs typically show `UP-TO-DATE` while the output remains intact. Changing `diagnosticTag` does not alter the fingerprint, so it can also remain `UP-TO-DATE`. Changing `recipient` or `salutation` alters inputs, requiring the task to produce new output or retrieve a matching Build Cache entry when caching is enabled. Do not expect identical stdout beyond the action's output since Gradle versions, logs, and cache statuses vary.

**Important experiment:** if you modify the action to write `diagnosticTag.get()` into **the file content** while keeping `@Internal`, up-to-date behavior will become wrong. Either switch the tag's annotation to `@Input` or fix the action so the tag is log-only. Proper verification means inspecting **artifact contents**, not just seeing `BUILD SUCCESSFUL`.

## 6. Complete example: `@Optional @InputFile` and confusing absent with missing file

This is a **standalone alternative `build.gradle.kts` example** for section 5 (do not paste both examples into one file with misplaced imports). The task reads a template file if supplied by the user; otherwise it writes default text.

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.Optional
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GenerateBanner : DefaultTask() {

    @get:InputFile
    @get:Optional
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val templateFile: RegularFileProperty

    @get:OutputFile
    abstract val bannerFile: RegularFileProperty

    @TaskAction
    fun write() {
        val input = templateFile.orNull?.asFile
        val banner = if (input == null) {
            "DEFAULT BANNER"
        } else {
            input.readText(Charsets.UTF_8).trimEnd()
        }

        val target = bannerFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(banner + "\n", Charsets.UTF_8)
    }
}

tasks.register<GenerateBanner>("generateBanner") {
    templateFile.set(
        providers.gradleProperty("templatePath").map {
            layout.projectDirectory.file(it)
        }
    )
    bannerFile.set(layout.buildDirectory.file("generated/banner.txt"))
}
~~~

Run:

~~~bash
# Without templatePath: property absent, task valid
./gradlew generateBanner --no-build-cache

# Create input file on Linux/macOS
printf 'HELLO TEAM\n' > banner-source.txt

# With input file, contents are tracked
./gradlew generateBanner -PtemplatePath=banner-source.txt --no-build-cache

# If banner-source.txt content changes, rerunning evaluates the new input
./gradlew generateBanner -PtemplatePath=banner-source.txt --no-build-cache
~~~

On Windows PowerShell, use:

~~~powershell
Set-Content -LiteralPath banner-source.txt -Value "HELLO TEAM"
.\gradlew.bat generateBanner -PtemplatePath=banner-source.txt --no-build-cache
~~~

Without `templatePath`, `build/generated/banner.txt` contains `DEFAULT BANNER` and a newline. With `banner-source.txt` containing `HELLO TEAM`, output contains `HELLO TEAM` and a newline. Modifying input file contents changes the fingerprint and requires updating the artifact.

If you pass:

~~~bash
./gradlew generateBanner -PtemplatePath=khong-co.txt
~~~

then `templateFile` **has a path value assigned**, yet the file does not exist. Gradle can raise an input file validation error. `@Optional` only allows **an unset property**, not a set-but-invalid path becoming a valid input. Do not silently treat every invalid path as "no template", because that masks real configuration bugs.

### Role of `@PathSensitive`

In the example, the task only uses the template's **contents**; it does not write filename/path into the output. Therefore `@PathSensitive(PathSensitivity.NONE)` fits: moving the file while keeping contents identical avoids altering this input's fingerprint. If a task writes filenames/paths into a report, pick normalization reflecting whichever path component actually affects outputs. For input directories, `PathSensitivity.RELATIVE` is usually right to preserve relative path structure while avoiding machine-specific root paths.

## 7. Which data needs tracking, and which does not?

Apply the practical question:

> Changing **only this one property**, holding everything else constant, **can the artifact or result change?**

If yes, you must track it using the appropriate data type (or via another input already fully representing it). If no, and it only serves logging/internal metadata, `@Internal` may fit.

| Data used by task | Needs tracking? | How to model |
| --- | --- | --- |
| Generated class/package name | Yes | `@Input Property<String>`. |
| Debug mode adding extra info to file | Yes | `@Input Property<Boolean>`. |
| Flag changing only console log lines during action | Not necessarily | `@Internal`, if it does not change output. |
| Optional text appended to report | Yes when present | `@Input @Optional Property<String>`. |
| JSON config file parsed to generate code | Yes | `@InputFile` + normalization; `@Optional` only if absence is allowed by contract. |
| Source resources directory | Yes | `@InputDirectory` + `@PathSensitive`. |
| List of source/template files | Yes | `@InputFiles` + normalization. |
| Java compile classpath | Yes | `@Classpath` or `@CompileClasspath` depending on meaning. |
| File/dir produced by task | Declare output | `@OutputFile` / `@OutputDirectory`. |
| Getter solely derived from two other tracked inputs | May not need extra tracking | `@Internal` if all influencing sources are already tracked. |
| Producer task output used by consumer | Yes, plus dependency | Wire producer's output `Provider` into consumer's `@InputFile`. |
| Environment variable affecting generated file | Yes | Wire `providers.environmentVariable(...)` into `@Input`. |
| Token calling external service, task mutates server state | Needs dedicated design | Review cacheability and credential handling; do not ignore side effects via `@Internal`. |

**Indirect sources are still inputs.** If a task reads a file directly with `File.readText()` inside an action without declaring an input, Gradle cannot infer it must compare its contents. If a task calls a network API in an action and the response alters output without declaration/stabilization, the Build Cache may return wrong artifacts. Make input data explicit or disable caching when reproducibility cannot be guaranteed.

### Derived getters

Suppose `firstName` and `lastName` are already `@Input`. A `fullName` getter simply concatenates them and is used inside the action; if it **exclusively** depends on those two tracked inputs, it can be `@Internal` because it introduces no independent data. However, if that getter also reads an undeclared external config file or environment variable, `@Internal` hides a real input. "Computed from other inputs" is valid justification only when that dependency is **complete and deterministic**.

## 8. File inputs, normalization, and Build Cache reliability

For file inputs, annotations tell Gradle not only **which files**, but must also specify **which part of the path is meaningful**.

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val template: RegularFileProperty

@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val assets: DirectoryProperty
~~~

These lines are **declaration fragments**, requiring appropriate type/annotation imports inside a task class.

- `PathSensitivity.NONE`: fits when the task cares **only about one file's contents**, ignoring its location/name.
- `PathSensitivity.RELATIVE`: fits directories where relative structure matters while preventing absolute project paths from affecting cache keys.
- `PathSensitivity.NAME_ONLY`: inspects filename (and contents), suitable in rarer cases.
- `PathSensitivity.ABSOLUTE`: includes the full absolute path; can reduce Build Cache reuse across machines/directories.

Use `@Classpath` or `@CompileClasspath` when the input is genuinely a Java classpath; they apply specialized normalization rules. For text inputs where Windows/Unix newlines do not alter results, consider `@NormalizeLineEndings` on supported file input types. **Do not over-normalize**: if the action writes exact filenames or newlines into outputs, those parts are inputs that must be accounted for.

`@CacheableTask` does not guarantee safe caching by itself. You need complete inputs/outputs, deterministic logic, no side effects outside declared outputs, and build environment suitability. Tasks that deploy/publish externally should usually not be cached the way file-generating tasks are.

## 9. `@Nested`, `@SkipWhenEmpty`, and easily confused annotations

### `@Nested`: an object containing other inputs

When task configuration is an object holding multiple properties, `@Nested` can be used. Gradle inspects the child object's getters and analyzes their annotations.

~~~kotlin
// Class sketch: requires imports and a task action in real usage.
abstract class ReportOptions {
    @get:Input
    abstract val strict: Property<Boolean>

    @get:Input
    @get:Optional
    abstract val profile: Property<String>

    @get:Internal
    abstract val displayLabel: Property<String>
}

abstract class ReportTask : DefaultTask() {
    @get:Nested
    abstract val options: ReportOptions

    @get:OutputFile
    abstract val reportFile: RegularFileProperty
}
~~~

`@Nested` does not automatically track every field inside. You must annotate each inner getter according to its input/metadata meaning. If the nested bean itself can legitimately be absent, `@Optional + @Nested` is supported by Gradle; avoid marking the entire bean `@Internal` if it holds business inputs.

### `@SkipWhenEmpty` vs `@Optional`

Suppose a task processes a set of input files. When no files exist, you may want to **skip the task** rather than running the action on an empty list. Gradle provides `@SkipWhenEmpty` for certain file input types. `@Optional` only states that a property may be absent; it **does not automatically request skipping the task**. Do not treat the two annotations as interchangeable.

### `@LocalState` vs outputs

Temporary local cache files used within a task are not artifacts for downstream consumption. `@LocalState` describes local state with its own lifecycle, not a normal cacheable `@OutputFile`. Marking a real output as local state can prevent Gradle from properly restoring the artifact via the Build Cache.

### `@Console` and `@Internal`

For configuration that only changes console printing style, Gradle includes `@Console` in its task annotations. It conveys specialized semantics in certain cases. However, for any property that actually affects output files, choose `@Input`; never claim something is "UI-only" if the action's behavior alters artifacts.

## 10. Producer–consumer: declaring dependencies is insufficient without file tracking

Suppose task A generates `schema.json`, and task B reads it to generate Java sources. Writing only `B.dependsOn(A)` specifies **execution order**; if B does not declare `schema.json` as an input, Gradle still will not know B must rerun when schema contents change.

The right model:

1. Task A declares `@OutputFile RegularFileProperty` for `schema.json`.
2. Task B declares `@InputFile RegularFileProperty` (with normalization) for the schema.
3. Wire B's input property to A's output provider. Gradle carries task dependency metadata through the provider and chooses the proper order.
4. If the provider mechanism does not transmit enough dependency metadata, add explicit `dependsOn`; yet **never replace** input annotations.
5. Task B reads the schema only when `@TaskAction` runs, after Gradle has resolved the producer, validated inputs, and determined task status.

Similarly, an output file meaningful to downstream consumers cannot be marked `@Internal` just because it is "an internal team file". **Internal in Gradle means "untracked"**, not "non-public". For safe parallel builds, avoid having multiple tasks arbitrarily write to the same path without declaring ownership/proper coordination.

## 11. Diagnosing and testing task tracking

On the `GenerateGreeting` code from section 5:

~~~bash
# First run to create artifact
./gradlew generateGreeting --no-build-cache --console=plain

# No input change: check status
./gradlew generateGreeting --no-build-cache --info --console=plain

# Change internal only: usually no need to regenerate file
./gradlew generateGreeting -PdiagnosticTag=ci --no-build-cache --console=plain

# Change tracked input: must reflect in file
./gradlew generateGreeting -Precipient=Binh --no-build-cache --console=plain

# Change optional absent -> present
./gradlew generateGreeting -Precipient=Binh -Psalutation=Anh --no-build-cache --console=plain

# Force task action to run to compare behavior
./gradlew generateGreeting -Precipient=Binh -Psalutation=Anh --rerun-tasks --console=plain
~~~

How to observe:

- Inspect `UP-TO-DATE`/`FROM-CACHE`/`SKIPPED` status in logs. When `UP-TO-DATE`, `@TaskAction` does not run, so the example's `Generated ...` line does not appear.
- Inspect the **actual contents** of `build/generated/greeting.txt` after each command rather than relying on "BUILD SUCCESSFUL" logs alone.
- Use `--info` to learn why Gradle considered the task out-of-date: input changed, output missing, or other causes.
- Use `--no-build-cache` to separate up-to-date logic from restoring outputs via Build Cache; `--build-cache` when testing cache reuse. `--rerun-tasks` serves to force reruns for comparing outputs, not as a fix when input annotations are wrong.
- For the Configuration Cache, focus on ensuring the task action does not access the Project model at execution time; typed properties enforce this. **Configuration Cache and Build Cache differ**: one stores configuration results, the other stores task outputs.
- When testing cross-machine caching, copy the project to another path, check relocatability of input paths, and compare artifacts rather than trusting a single `FROM-CACHE` line.

### How to review a property

Ask three questions:

1. If the property's value changes, can the artifact change? **Yes → tracked input**.
2. If the property is **absent**, does the task behave validly? **Yes → `@Optional` + primary annotation** (or set a convention/default when a default value exists).
3. If the property only assists logging or is an already-tracked derivation, does Gradle need it in the fingerprint? **No → `@Internal` may be reasonable**.

Then inspect whether the action reads additional files/environment variables/network sources outside what the task model declares.

## 12. Common errors and resolutions

| Symptom | Cause | Fix |
| --- | --- | --- |
| Task stays `UP-TO-DATE` despite template change | File untracked, marked `@Internal`, or action reads external file directly | Proper `@InputFile`/`@InputFiles` and normalization, test by editing file |
| Changing a log label triggers task rerun | Label marked `@Input` even though it does not affect output | Consider `@Internal` if the action does not write the label into artifacts |
| `@Optional` applied yet missing input file error persists | Property has a path set, yet the file does not exist | Distinguish absent provider from bad file path; if optional, only set when valid input truly exists |
| `@Optional` used alone raises validation error | Missing primary input/output annotation | Combine with `@Input`, `@InputFile`, `@Nested`, or supported annotations |
| `@Internal` + `@Optional` raises validation error | Semantically contradictory annotations | For untracked properties use `@Internal` alone; for tracked optional inputs use `@Input + @Optional` |
| `optionalInput.get()` throws exception | Task action did not handle absence | Use `orNull`/`getOrElse` or check `isPresent` before reading |
| `@Input` attached to `File` causes unsupported type error | File inputs need file annotations | Pick `@InputFile`/`@InputFiles`/`@InputDirectory`, do not stringify paths to bypass validation |
| Missing input path normalization | File input annotation lacks path sensitivity | Use `@PathSensitive`, `@Classpath`, or appropriate normalization API |
| Task always runs despite unchanged inputs | Output undeclared, output modified, volatile input, or task does not support up-to-date as expected | Declare output, run with `--info`, and check mtime/contents |
| Build Cache restores incorrect artifact | Important input marked `@Internal` or omitted | Trace every piece of data the action reads, declare all tracked inputs, test changing each one |
| Task B does not rerun after A produces a new file | B lacks tracked input or provider wiring | `@InputFile` on consumer, `@OutputFile` on producer, wire via provider and dependency |
| Cache cannot be reused across machines | File input needlessly includes absolute paths | Use `PathSensitivity.NONE`/`RELATIVE` fitting the task algorithm |
| Declared only `@Input` with no output, expecting `UP-TO-DATE` | Gradle lacks artifacts to check or task has side effects | Declare real outputs if any; if side-effect-only, design task without caching as appropriate |

## 13. Implementation checklist

- [ ] Every property whose change could alter output is modeled as an input.
- [ ] Every generated file/directory is declared as an output.
- [ ] `@Internal` is used only for properties not affecting outputs; never to hide validation errors.
- [ ] `@Optional` is used only when absence is valid and always paired with a supported annotation.
- [ ] No property carries both `@Internal` and `@Optional`.
- [ ] Task action handles absence, never unconditionally calling `get()` on optional inputs.
- [ ] A set file path pointing to a non-existent file is not treated as a valid optional property.
- [ ] File inputs specify path normalization matching semantics (NONE/RELATIVE or specialized types).
- [ ] Producer–consumer inputs/outputs are wired with proper providers/dependencies.
- [ ] No files, environment variables, or network responses affecting outputs lie outside the task model.
- [ ] Task has been tested with unchanged inputs, changed tracked inputs, internal-only changes, and optional absent/present states.
- [ ] For cacheable tasks, actual outputs and reproducibility are verified, not just status lines.

## 14. Self-check questions

1. **What does `@Internal` do?** Excludes a property from up-to-date checking without requiring presence. It is not equivalent to a tracked optional input.
2. **Does `@Optional` make Gradle ignore changes to the property?** No. When present, the value/path is still tracked per the input/output annotation.
3. **Is attaching `@Optional` alone valid?** No. It is a modifier that must accompany a supported annotation.
4. **Can `@Internal` and `@Optional` be combined?** No; that is a validation error.
5. **Is an `@Optional @InputFile` pointing to a non-existent file automatically valid?** No. A present property with an invalid file path differs from an absent property.
6. **A task uses a log label that does not change output — can it be `@Internal`?** Yes, provided the action never uses that label to create artifacts or tracked side effects.
7. **A task uses YAML contents to generate code — is marking the YAML input `@Internal` right?** Wrong. You must declare a file input and normalization.
8. **Why is `@PathSensitive` needed?** So Gradle fingerprints whichever path portion is genuinely meaningful, improving correctness and cache reuse.
9. **Does `@CacheableTask` fix a task missing an input?** No. It only permits Build Cache usage when conditions are appropriate.
10. **If a task only has `@Input` with no actual output, is it guaranteed `UP-TO-DATE` next time?** No. With no managed outputs, the task action will typically still run when requested.
11. **Is `dependsOn` enough for producer–consumer data?** Not yet. The consumer must also declare the file it reads as a tracked input, otherwise up-to-date checks may fail.
12. **Do `@SkipWhenEmpty` and `@Optional` mean the same thing?** No. One skips when a file collection is empty; the other permits a property to be absent.

## Official Documentation

- [Gradle: Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html) — task inputs/outputs, `@TaskAction`, annotations, and lazy property mechanisms.
- [Gradle: Incremental Build](https://docs.gradle.org/current/userguide/incremental_builds.html) — up-to-date checking, input tracking, validation, incremental execution.
- [Gradle: Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — cache keys, cacheable tasks, normalization, and caching limits.
- [Gradle Javadoc: `@Internal`](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/Internal.html) — untracked semantics, presence, and incompatibility with `@Optional`.
- [Gradle Kotlin DSL: `@Optional`](https://docs.gradle.org/current/kotlin-dsl/gradle/org/gradle.api.tasks/-optional/index.html) — modifier annotation, compatible annotations list, and validation.
- [Gradle: Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html) — path sensitivity and designing effectively cacheable tasks.