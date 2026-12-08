# Resource Filtering, Variable Substitution, and Limits on Binary Files in Gradle

In a Java project, not every file under `src/main/resources` is packaged the same way. Some files must be copied verbatim (PNG, PDF, fonts, ZIP, public certificates), some text files need variable substitution by version or environment, and some files must never enter the final artifact. Gradle handles those three needs via **`CopySpec`**, **`ProcessResources`**, `include`/`exclude`, `filesMatching`, `expand`, and `filter`.

The most important principle: **apply content filtering only to clearly identified text files**. Filters like `expand` or `filter` read and rewrite content as characters; if applied to images, fonts, compressed files, or binary data, they can corrupt the file even if the original contains no placeholders.

This lesson focuses on Gradle Kotlin DSL (`build.gradle.kts`), with runnable examples using the Java plugin, input tracking so Gradle rebuilds when variables change, post-processing resource verification, and common packaging pitfalls.

## 1. Distinguishing Three Operations Often All Called “Filtering”

| Need | Primary Gradle API | Example | Effect on bytes |
| --- | --- | --- | --- |
| **Filter files by name/path** | `include`, `exclude`, `filesMatching`, `filesNotMatching` | Copy only `**/*.properties`, skip `**/*.bak` | Selecting files alone does **not** alter contents |
| **Transform text file contents** | `expand`, `filter` | Replace `${appVersion}` with `2.1.0` | May change content, encoding, and newline style |
| **Select files into Java/JAR output** | `processResources`, source sets, copy/archive specs | Put `config/app.properties` on classpath, omit `.secret` | Only selected files appear in the output |

A file can be **selected for copying** without being **transformed**. For example, `images/logo.png` belongs inside the Java application's JAR, yet must never pass through a template engine.

Additionally, `filesMatching("**/*.properties") { ... }` **does not exclude other files from being copied**; it merely applies an action to matching files. To omit files from output, use `include`/`exclude` (or `exclude()` inside an appropriate action).

## 2. Default Resource Flow of the Java Plugin

With the Java plugin:

```kotlin
plugins {
    java
}
```

Standard convention:

```text
src/
└── main/
    ├── java/                 # Java source code
    └── resources/            # raw resources
        ├── config/app.properties
        ├── templates/email.txt
        └── images/logo.png

./gradlew processResources
              |
              v
build/resources/main/
    ├── config/app.properties
    ├── templates/email.txt
    └── images/logo.png

./gradlew jar
              |
              v
JAR containing main source set resource outputs
```

- `processResources` is of type `org.gradle.language.jvm.tasks.ProcessResources`, a specialized `Copy` task configured by the Java plugin.
- It reads resources from the `main` source set and copies them to the corresponding output directory (by default `build/resources/main`).
- The Java plugin's `jar` task packages the `main` source set outputs, including processed resources.
- Test resources live in `src/test/resources` and are typically handled by `processTestResources`. Modifying `processResources` does **not automatically** apply variable substitution to test resources.

These paths follow **default conventions** and may differ if a build customizes source sets or output layouts. Resources enter the JAR through task outputs, so there is no need to edit `src/main/resources` directly for each release.

**Never overwrite source files** in `src/main/resources` with expanded/substituted files. Keep raw templates in Git and generate outputs into `build/` so builds stay reproducible and diffs remain clean.

## 3. Selecting Files with `include` and `exclude`

Standalone example in `build.gradle.kts`, copying only HTML/CSS/JS from `src/site` into a separate folder:

```kotlin
tasks.register<Copy>("copyWebText") {
    from("src/site") {
        include("**/*.html", "**/*.css", "**/*.js")
        exclude("**/*.draft.html")
        exclude("**/temp/**")
    }
    into(layout.buildDirectory.dir("web-text"))
}
```

- `from("src/site")`: source file/directory; relative paths are resolved by Gradle from the current project.
- `include(...)`: accepts only files matching the pattern (if no include is declared, no extension restriction applies by default).
- `exclude(...)`: drops paths matching the pattern even if they also match an include.
- `into(layout.buildDirectory.dir(...))`: output destination; uses Gradle layout to avoid hardcoding absolute paths.
- `**/*.html`: Ant-style pattern matching HTML at the root or in subdirectories.
- `**/temp/**`: excludes subtrees named `temp` per the chosen pattern.

Patterns match **relative paths inside the source/copy spec**, not arbitrary regexes. `*.png` differs from `**/*.png`; in nested trees, use `**/` to match multiple directory levels.

If this task runs when `src/site` does not exist, no files will be copied; to observe it clearly, create sample files in the source directory. This example illustrates filtering **file paths**, not modifying file contents.

### `include` vs. `filesMatching`

```kotlin
tasks.register<Copy>("copyResourcesDemo") {
    from("src/main/resources")
    into(layout.buildDirectory.dir("demo-resources"))

    // Transform text content of only a matching file; other files are still copied.
    filesMatching("config/banner.txt") {
        filter { line: String ->
            line.replace("@APP_NAME@", "Catalog")
        }
    }

    // Actually remove backup files from the output.
    exclude("**/*.bak")
    filteringCharset = "UTF-8"
}
```

If `config/banner.txt` exists in the source, it can be transformed; `images/logo.png` is still copied **verbatim** because it does not match `config/banner.txt`. `.bak` files are excluded from the output. When replacement values come from configuration, declare them as task inputs on the `Copy` task (see section 7).

`filesMatching` actions may run for each matching file during copying, so their logic must be deterministic and free of unpredictable side effects.

## 4. Substituting Variables with `expand`: Template Syntax Differs from Kotlin Syntax

`CopySpec.expand` uses **Groovy's `SimpleTemplateEngine`** to process source files. Templates contain placeholders like `$name` or `${name}`; expressions inside `${...}` are **Groovy expressions within the template file**.

Example **`src/main/resources/config/build-info.properties`** (this is plain text, not Kotlin code):

```properties
app.name=${appName}
app.version=${appVersion}
app.environment=${targetEnv}
```

A `build.gradle.kts` file can supply those three values via:

```kotlin
filesMatching("config/build-info.properties") {
    expand(
        mapOf(
            "appName" to "catalog-demo",
            "appVersion" to "2.1.0",
            "targetEnv" to "qa"
        )
    )
}
```

This is a **snippet** placed inside the configuration of a `Copy` or `ProcessResources` task, not a standalone runnable file. Expected output text:

```properties
app.name=catalog-demo
app.version=2.1.0
app.environment=qa
```

Here:

- `mapOf(...)` is a Kotlin expression **inside the build script**.
- `${appVersion}` is a placeholder **inside the resource file content**, evaluated by the Groovy template engine during copying.
- Map values are substituted only in files where `expand` is invoked.
- `expand` is not simple literal string replacement: the engine evaluates Groovy expressions, so **never use it on templates uploaded by untrusted users**.
- If a template contains an unknown placeholder such as `${undefinedKey}`, the engine can fail with a missing binding/template evaluation error. Do not try dumping every property from `project.properties` into the template "just to avoid errors".

**Placeholder collision risk:** Many frameworks (such as Spring) also use `${ENV_NAME}` syntax for runtime interpolation. Applying `expand` to the entire `application.yml`/`application.properties` can cause Gradle to evaluate those placeholders **at build time**, losing or corrupting runtime behavior. **Expand only purposefully chosen template files**, or use distinct placeholders like `@BUILD_VERSION@` with literal replacement.

## 5. Complete Example: Java `processResources` Expanding Only One Text File

This example uses Gradle Kotlin DSL and the Java plugin. No Java code is needed to test resource processing.

### 5.1. Directory Structure

```text
resource-filtering-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/resources/
    ├── config/build-info.properties
    └── config/runtime.properties
```

If the project already has a Wrapper, use it. Otherwise, generate the Wrapper per official docs or use a Gradle installation compatible with your JVM.

### 5.2. Settings File

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "resource-filtering-demo"
```

### 5.3. Complete `build.gradle.kts`

```kotlin
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    java
}

version = "2.1.0"

val appName = "catalog-demo"
val appVersion = version.toString()
val targetEnv = providers.gradleProperty("targetEnv")
    .getOrElse("dev")
    .trim()

require(targetEnv in setOf("dev", "qa", "prod")) {
    "Unsupported targetEnv: $targetEnv"
}

tasks.named<ProcessResources>("processResources") {
    filteringCharset = "UTF-8"

    // Track parameters that affect the generated resource content.
    inputs.property("template.appName", appName)
    inputs.property("template.appVersion", appVersion)
    inputs.property("template.targetEnv", targetEnv)

    // Only this file passes through the Groovy template engine.
    filesMatching("config/build-info.properties") {
        expand(
            mapOf(
                "appName" to appName,
                "appVersion" to appVersion,
                "targetEnv" to targetEnv
            )
        ) {
            escapeBackslash.set(true)
        }
    }
}
```

**`src/main/resources/config/build-info.properties`:**

```properties
app.name=${appName}
app.version=${appVersion}
app.environment=${targetEnv}
```

**`src/main/resources/config/runtime.properties`:**

```properties
runtime.endpoint=${REMOTE_SERVICE_URL}
runtime.label=unchanged
```

In `runtime.properties`, `${REMOTE_SERVICE_URL}` is **preserved verbatim** so an appropriate runtime system can resolve it later, because that file does not match the expanded pattern. The example demonstrates **text preservation** only; actual runtime placeholder interpolation depends on the framework/application, not Java `Properties` itself.

### 5.4. Running and Inspecting Outputs

Linux/macOS:

```bash
./gradlew processResources -PtargetEnv=qa --console=plain
cat build/resources/main/config/build-info.properties
cat build/resources/main/config/runtime.properties
```

Windows PowerShell:

```powershell
.\gradlew.bat processResources -PtargetEnv=qa --console=plain
Get-Content build/resources/main/config/build-info.properties
Get-Content build/resources/main/config/runtime.properties
```

`build/resources/main/config/build-info.properties` contains:

```properties
app.name=catalog-demo
app.version=2.1.0
app.environment=qa
```

`build/resources/main/config/runtime.properties` still contains:

```properties
runtime.endpoint=${REMOTE_SERVICE_URL}
runtime.label=unchanged
```

`gradlew processResources` may print varying `Task`, `BUILD SUCCESSFUL`, cache, or `UP-TO-DATE` messages depending on Gradle version and environment, so **do not assume fixed Gradle stdout**. The `properties` blocks above are **output file contents**, not Gradle's own stdout.

Switch to:

```bash
./gradlew processResources -PtargetEnv=prod --console=plain
```

`app.environment` will become `prod`. Omitting `-PtargetEnv` falls back cleanly to `dev`. Passing `-PtargetEnv=unknown` is rejected during Configuration by `require` with a message about the unsupported configuration.

### 5.5. Why Must `inputs.property` Be Declared?

In this example, `appName`, `appVersion`, and `targetEnv` are captured by the filtering closure. `inputs.property(...)` exposes those parameters **affecting the output** so Gradle can evaluate changes during up-to-date checks and build caching where applicable.

If a task declares only source files without **tracking the values used for substitution**, the task may be skipped as up-to-date even though a new value requires different output. With `ProcessResources`, explicitly declare these dynamic inputs via Gradle's task input API.

Never feed non-deterministic values such as `System.currentTimeMillis()` directly into a template while expecting reproducible outputs. If a build identifier is required, define an explicit input source and accept that changing its value triggers task re-execution.

### 5.6. Inspecting Resources in the JAR

When the Java plugin builds the JAR, resources from `processResources` are normally included in the `main` source set output and packaged into the JAR:

```bash
./gradlew jar -PtargetEnv=qa
```

To inspect JAR entries, you can run `jar tf <path-to-jar-file>` from the JDK. Do not assume the JAR path/filename is identical across all projects: archive name, version, and destination can be customized by the build.

**Security note:** any string expanded into `build/resources/main` can end up inside the JAR and be read by recipients. Embed only **public configuration**, such as app name, version, or environment label. Never embed passwords, API tokens, or private keys into packaged resources, even if sourced from environment variables or CI secrets.

## 6. Core Limitation: Why Never Filter Binary Files?

PNG/JPEG images, PDFs, JARs, ZIPs, `ttf`/`woff` fonts, audio files, and many proprietary formats are **byte sequences** that do not necessarily form valid UTF-8 text.

When you write:

```kotlin
// ANTI-PATTERN: filters every file, including binaries
tasks.named<ProcessResources>("processResources") {
    expand(mapOf("appVersion" to "2.1.0"))
}
```

Gradle runs template processing on every file in the copy spec. For binary data, decoding as characters and re-encoding can:

- Replace invalid byte sequences with replacement characters or alter original bytes.
- Change newlines/escapes or misinterpret `$` byte sequences as template markers.
- Crash the template parser if binary data contains invalid template sequences.
- Corrupt headers/checksums of PNG, ZIP, or PDF files, making them unreadable by applications.

**Right solution: target text files narrowly.** For example, only `config/build-info.properties`, `templates/build-info.txt`, or a purposefully chosen JSON template. Everything else is copied byte-for-byte.

An `.svg` contains XML text, yet that does not mean every SVG should go through `expand`; SVG content can contain special characters or references that must remain untouched. Being readable in a text editor is only a **necessary condition**, not sufficient justification to apply an arbitrary template engine.

### Copy Pattern Mixing Processed Text and Unmodified Binaries

```kotlin
tasks.register<Copy>("prepareWebAssets") {
    into(layout.buildDirectory.dir("web-assets"))
    filteringCharset = "UTF-8"

    // Branch 1: transform only HTML templates as required.
    from("src/web") {
        include("**/*.html")
        filesMatching("**/*.html") {
            filter { line: String ->
                line.replace("@APP_NAME@", "Catalog")
            }
        }
    }

    // Branch 2: preserve bytes of images and fonts.
    from("src/web") {
        include("**/*.png", "**/*.jpg", "**/*.woff2")
    }
}
```

This is a **valid `Copy` task**, assuming `src/web` contains the corresponding files. HTML files are transformed line by line; image/font files do not pass through `filter`. The `from` blocks are separate child copy specs. If `APP_NAME` needs to be updated dynamically, declare it as a task input as shown in the main example.

Do not rely on a rule like "every `.properties` file is guaranteed to be UTF-8 text". Some projects store data files with non-standard extensions; before filtering, verify the **actual format and charset** of each file group.

## 7. Line-Based `filter` vs. Template-Based `expand`

### `expand`: Placeholder Substitution via Groovy Templates

```kotlin
filesMatching("config/build-info.properties") {
    expand(mapOf("appVersion" to "2.1.0"))
}
```

Pros: `${appVersion}` syntax is clean and convenient for multiple variables and expressions. Cons: `SimpleTemplateEngine` evaluates text as Groovy templates, which can clash with application `${...}` syntax and is unsafe for untrusted templates.

### `filter`: Line-by-Line Transformation

Example placed **inside a `CopySpec` or `filesMatching`**, when the text source uses `@APP_VERSION@` tokens:

```kotlin
filter { line: String ->
    line.replace("@APP_VERSION@", "2.1.0")
}
```

If the source file is:

```properties
build.version=@APP_VERSION@
runtime.value=${DO_NOT_REPLACE_AT_BUILD_TIME}
```

After filtering, you get:

```properties
build.version=2.1.0
runtime.value=${DO_NOT_REPLACE_AT_BUILD_TIME}
```

Pros: replaces only a literal token, avoiding collisions with runtime `${...}` syntax. Cons: line-based transformers operate **line by line**, which does not fit tokens spanning multiple lines or cases requiring byte-for-byte preservation of original formatting. Both `filter` and `expand` require scoping file types and charset.

With `filter { line -> ... }`, returning `null` omits the entire line. Be careful: omitting lines is different from excluding **the file**; if every line is omitted, the output file becomes empty rather than disappearing. To omit the whole file, use `exclude`/path-filtering rules.

### Ant's `ReplaceTokens`: Version-Dependent Limitations

Some older Gradle examples use:

```kotlin
import org.apache.tools.ant.filters.ReplaceTokens

// SNIPPET ONLY; works only when Ant's FilterReader is on the build classpath.
filter(ReplaceTokens::class, "tokens" to mapOf("APP_VERSION" to "2.1.0"))
```

`ReplaceTokens` handles `@APP_VERSION@`-style tokens, but starting in **Gradle 10**, Gradle documentation notes that Ant classes are no longer provided on the build script classpath by default. To continue using Ant `FilterReader` classes, you must add the appropriate Ant dependency to your build logic. **Do not copy Ant snippets from old tutorials assuming they work on every Gradle version.**

To replace a few literal tokens, `filter { line: String -> line.replace(...) }` is usually simpler because it requires no Ant import. When many files require complex content generation/transformation, consider a dedicated task/plugin with clearly specified inputs and outputs.

## 8. `filteringCharset`: Protecting Vietnamese and Non-ASCII Characters

Content filters must decode bytes into characters and encode them back. Therefore, you must know the source files' encoding.

```kotlin
tasks.named<ProcessResources>("processResources") {
    filteringCharset = "UTF-8"
}
```

- `filteringCharset` applies when Gradle **reads/writes files for filtering**; it does not re-encode files copied without filtering.
- If omitted, filtering APIs may fall back to the **JVM default charset**, which can differ between laptops and CI.
- `filteringCharset = "UTF-8"` **does not automatically fix** a source file saved as Windows-1258, ISO-8859-1, or another encoding.
- Text data containing Vietnamese characters must be saved with a consistent encoding—typically UTF-8—and verified in actual outputs.
- Certain formats have their own escaping rules. For instance, Java `.properties`, JSON, YAML, and XML have parser-specific syntax. Text replacement filters **do not automatically escape values validly** for each format.

For example, if you want to insert the display name `Bản dựng QA` into a JSON file, do not blindly interpolate strings inside quotes if the value could contain `"`, `\`, or newlines. Use a proper serializer or format-aware escaping. The same applies to XML/YAML. Configuring the charset solves **character encoding**, not **format-specific escaping**.

### Backslash Pitfall in `expand`

Groovy's `SimpleTemplateEngine` interprets escapes such as `\n`, `\t`, and `\\`. A template containing Windows paths or regexes can be altered unexpectedly even when placeholders substitute cleanly.

To preserve literal backslashes in templates on Gradle versions supporting `ExpandDetails` (since Gradle 7.2), configure:

```kotlin
filesMatching("config/build-info.properties") {
    expand(mapOf("appVersion" to "2.1.0")) {
        escapeBackslash.set(true)
    }
}
```

Setting `true` tells `SimpleTemplateEngine` **not to convert** escape sequences in the source file into control characters by default. That is why section 5's example sets `escapeBackslash.set(true)`.

**However:** this option **does not make binary files safe as text**, does not protect arbitrary `${...}` syntax, and does not guarantee byte-for-byte identical output. It controls only the template engine's backslash handling.

## 9. Managing Placeholders That Collide with Runtime Variables

This scenario comes up frequently in Spring applications or container configuration files.

Suppose `application.yml` contains:

```yaml
service:
  endpoint: ${SERVICE_ENDPOINT:http://localhost:8080}
  name: ${spring.application.name}
```

These placeholders belong to the **framework/runtime**. If Gradle applies `expand(mapOf("buildVersion" to "..."))` to the entire `application.yml`, the template engine may try evaluating `${SERVICE_ENDPOINT:http://localhost:8080}` or `${spring.application.name}` as Groovy expressions, causing build errors or unintended substitutions.

Three intentional ways to handle this:

1. **Separate build-time files** like `config/build-info.properties` and apply `filesMatching` only to that file, as in the hands-on lab.
2. Use a distinct placeholder style like `@BUILD_VERSION@` and replace only literal `@BUILD_VERSION@` via `filter`, leaving all runtime `${...}` untouched.
3. If generating complex framework config files, use a format-aware configuration/serialization tool and keep build-time concerns separate from runtime concerns.

Do not choose to "escape every dollar sign" across an entire file without checking template and application semantics. Fixing one placeholder can mask bugs in others.

## 10. Inputs/Outputs, Lazy Configuration, and Build Reproducibility

`ProcessResources` and `Copy` are Gradle tasks: sources and targets must be declared via task APIs so Gradle can track state, order dependencies, and detect changes.

Simple example of a substitution parameter:

```kotlin
val label = providers.gradleProperty("buildLabel").getOrElse("local")

tasks.named<ProcessResources>("processResources") {
    inputs.property("filtered.buildLabel", label)
    filesMatching("config/label.txt") {
        expand(mapOf("buildLabel" to label))
    }
}
```

This is a **snippet added** to a `build.gradle.kts` with the Java plugin applied. It ensures `buildLabel` is both the substituted value and a declared task input. If you substitute a variable in a callback without telling Gradle the input changed, stale output may be treated as valid even when new data demands re-processing.

Sensible choices:

- If a variable is a **build-time configuration**, use `providers.gradleProperty` or a typed `Property<String>`; declare the input explicitly and apply business defaults/validation.
- If a variable is a **secret**, never expand it into packaged files; use deployment environment variables or runtime secret management.
- If another task's output is a copy source, prefer `from(producerTask.flatMap { it.outputFile })` or task provider artifact wiring so Gradle preserves implicit dependencies rather than guessing paths.
- For Gradle-managed source files, prefer paths from `layout.projectDirectory`/`layout.buildDirectory` and avoid hardcoded absolute paths.
- When generating a new config file from multiple inputs, a custom task with `@Input`, `@OutputFile`, and `@TaskAction` can be clearer than layered `filter` chains.

**Caching note:** up-to-date checks, the build cache, and the configuration cache are distinct mechanisms. Properly configured filters do not guarantee a task will be served from the build cache; cacheability and reproducibility also depend on task type and metadata. Do not assume `Copy`/`ProcessResources` are cacheable solely because `inputs.property` was added.

### Avoid Doing Work at Configuration Time

Do not copy resources via top-level `project.copy { ... }` just to prepare files before tasks run. Doing so creates side effects during Gradle configuration (meaning even `help` alters the filesystem), breaks configuration cache compatibility, and bypasses Gradle task tracking.

For straightforward copy/filter tasks, use `tasks.register<Copy> { ... }` or `tasks.named<ProcessResources> { ... }`. If a custom task action must copy files, inject and use `FileSystemOperations` as required by Gradle rather than calling `Project.copy` at execution time in configuration-cache-compatible logic.

## 11. Duplicate Resources and Write Order: Be Careful When Multiple Sources Share Paths

A build may supply files targeting the same destination path from multiple directories:

```text
src/main/resources/config/app.properties
src/generated/resources/config/app.properties

→ both want to become config/app.properties
```

When multiple sources contain the same relative path, Gradle applies the copy spec's **duplicates strategy**. Depending on configuration and Gradle version, duplicates can cause errors or unexpected results. Never silently assume "the second source always overwrites the first".

To catch duplicates early:

```kotlin
import org.gradle.api.file.DuplicatesStrategy
import org.gradle.language.jvm.tasks.ProcessResources

tasks.named<ProcessResources>("processResources") {
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
```

This is a **snippet added** to a build with the Java plugin applied. If two sources map to the same relative path, `FAIL` explicitly errors so the team fixes the sources or layout. Choose `EXCLUDE`/`INCLUDE` only with deliberate intent for duplicates; never set `EXCLUDE` casually, as it may hide a file that actually needed processing.

If one source should take precedence, structure sources and destinations with explicit ordering, or generate the final file in a single producer task so there is **one single owner** for the final artifact.

## 12. How to Verify Binary Files Stay Intact

Suppose a project has `src/main/resources/images/logo.png`, and after `processResources` it has `build/resources/main/images/logo.png`.

On Linux/macOS, compare hashes:

```bash
sha256sum src/main/resources/images/logo.png
sha256sum build/resources/main/images/logo.png
```

On Windows PowerShell:

```powershell
Get-FileHash src/main/resources/images/logo.png -Algorithm SHA256
Get-FileHash build/resources/main/images/logo.png -Algorithm SHA256
```

If the binary resource was copied unmodified, **both SHA-256 digests must match**. These two commands simply show how to verify an existing file; the section 5 lab does not include `logo.png`, so run them only on a project that has that file.

Some OSes/formats have metadata outside file contents; SHA-256 here checks **file bytes**, not external filesystem attributes. If the binary file is inside a JAR, extract that entry before comparing bytes, since the JAR's own hash obviously differs from the PNG's hash.

For variable-substituted text files, inspect **output content** rather than comparing hashes with the template, since differing hashes are expected. You can add automated tests against processed resources to assert build-time placeholders were substituted and runtime placeholders were preserved.

### Meaningful Test Scheme

```text
Text input (build-info.properties)
    -> processResources
    -> assert app.version equals the concrete version
    -> assert ${appVersion} is no longer present

Runtime input (runtime.properties)
    -> processResources
    -> assert ${REMOTE_SERVICE_URL} remains intact

Binary input (logo.png)
    -> processResources
    -> assert source SHA-256 == output SHA-256
```

This is a verification checklist, **not terminal output**. CI verification should use real binary fixture files with fixed bytes and expected version-dependent text changes.

## 13. When to Use `Copy`, `Sync`, `ProcessResources`, `Jar`, and Custom Tasks?

| Tool | Best fit | Things to watch |
| --- | --- | --- |
| `tasks.register<Copy>` | Independent resource copying, staging web or distribution assets | Declare `from`, `into`, inputs, and output area clearly |
| `tasks.register<Sync>` | Keeping a destination directory identical to sources | Can **delete** destination files absent from copy sources; use only on task-owned directories |
| `tasks.named<ProcessResources>` | Processing Java plugin `main` resources | Already wired for default source/dest; keep `filesMatching` narrow |
| `tasks.named<ProcessResources>("processTestResources")` | When test resources need processing | Verify you target the test source set's task/output; do not mix with production settings |
| `tasks.named<Jar>` | Controlling entries when packaging a JAR | Avoid applying `expand`/`filter` across the whole JAR; JARs hold classes and binary entries |
| Custom task with `@Input`, `@OutputFile` | Complex config generation or custom validation | Declare all inputs/outputs and execute logic in the proper phase |

**Never point `Sync` at a directory written to by multiple tasks**, because removing files outside `Sync`'s sources can delete another task's outputs. Likewise, avoid having a `Copy` task re-filter files already processed by `processResources` without clear source boundaries, preventing double substitution.

## 14. Common Errors and Remedies

| Symptom | Common cause | Remedy |
| --- | --- | --- |
| PNG/JPG fails to open after build | Applied `expand` or `filter` to all resources | Filter only text via `filesMatching`; compare binary SHA-256 |
| `MissingPropertyException` or template evaluation error | File contains `${...}` missing from map or non-Groovy syntax | Narrow pattern; check key names and template expressions |
| Spring placeholders disappear or build fails | `expand` hits `${spring...}`/`${ENV...}` meant for runtime | Split a build-info file or use `@...@` literal tokens |
| Vietnamese text in output becomes garbled | `filteringCharset` differs from source encoding or JVM default | Save files in UTF-8, set `filteringCharset = "UTF-8"`, check bytes and parser |
| `\n` unexpectedly turns into a newline | `SimpleTemplateEngine` evaluates backslash escapes | Set `escapeBackslash.set(true)` when appropriate |
| Changing `-PtargetEnv` leaves output unchanged | Substitution value not tracked as task input or stale output reused | Declare `inputs.property`; inspect Gradle task state/outputs |
| File missing from JAR | Excluded by filter, wrong source set, or packaging skips processed resources | Inspect `processResources`, output folder, and JAR entries |
| Substituted file missing in `build/resources/main` | `filesMatching` does not **add** files; wrong pattern or source | Ensure file is in source set or `from(...)`; fix relative pattern |
| Duplicate entries or duplicate error | Two sources copy to the same destination path | Check `CopySpec` and `duplicatesStrategy`; prefer `FAIL` to diagnose |
| `ReplaceTokens` unresolved after Gradle upgrade | Ant removed from default build classpath in newer Gradle | Use line-based `filter` or add Ant dependency to build logic |
| JSON/YAML syntax breaks after substitution | Values substituted without format escaping | Use a format serializer/escaper and validate outputs |
| Build modifies source files | Copy/expand configured to write into source directory | Direct outputs into `build/`; treat template sources as read-only |
| Files modified during `gradlew help` | Copy logic runs eagerly during Configuration | Register a `Copy` or `ProcessResources` task and act at execution time |
| Secret leaked in JAR | Expanded `-Ppassword` or env token into a resource | Stop embedding secrets; manage at runtime, revoke leaked tokens |
| Behavior differs between Windows and Linux | Different default charset, absolute paths, line endings, or env vars | Set explicit charset, use Gradle layout, verify outputs on CI |

## 15. Systematic Troubleshooting Workflow

1. Identify the **source file and output file**, the right source set/module, and which task actually copies it (`processResources`, `processTestResources`, or custom `Copy`).
2. Classify the failing file as **templated text**, **unmodified text**, or **binary**. Do not guess from extension alone.
3. Inspect `include`, `exclude`, `filesMatching`, `filesNotMatching`, child copy specs, and duplicate source paths.
4. For mis-substituted text, check which placeholders belong to **Gradle build time** versus **runtime/framework**; choose `expand` or literal replacement accordingly.
5. Verify charset and backslash handling, especially with Vietnamese text, Windows paths, regexes, or JSON/YAML.
6. Check values supplied via `gradle.properties`, `-P`, or task inputs; verify `inputs.property` is declared for non-file inputs.
7. Re-run the task with appropriate logging and inspect text output contents or binary hashes. Use `--rerun-tasks` **only for diagnosis**, never as a substitute for declaring inputs.
8. Inspect the final JAR/ZIP rather than stopping at source files. For outputs carrying sensitive configuration, audit the packaged artifact before publishing.

Basic verification commands for a Java project:

```bash
./gradlew processResources --info
./gradlew jar
```

On PowerShell:

```powershell
.\gradlew.bat processResources --info
.\gradlew.bat jar
```

These commands assume the project uses the Java plugin and Gradle Wrapper. `--info` provides diagnostic details only; verify output file contents directly to confirm bytes and placeholders were handled properly.

## 16. Self-Check Questions

**Q1.** Does `filesMatching("**/*.properties") { expand(...) }` exclude PNG files from `processResources`?

**Answer:** No. It applies `expand` only to matching files; PNGs are still copied unless excluded separately by `include`/`exclude` or another mechanism.

**Q2.** Why should you avoid calling `expand(mapOf(...))` across all of `processResources` when resources include PNGs?

**Answer:** Because `expand` is a **text filter** that can corrupt binary bytes. Scope it to known template files, such as `filesMatching("config/build-info.properties")`.

**Q3.** A Spring config file contains `${SERVICE_URL}`, yet Gradle only needs to inject the version. What is the safer approach?

**Answer:** Split out a dedicated build-info template, or use a `@BUILD_VERSION@` token with literal replacement. Avoid letting Groovy's template engine interpret runtime placeholders.

**Q4.** What is the difference between `include("**/*.txt")` and `filesMatching("**/*.txt") { filter(...) }`?

**Answer:** `include` decides **which files are copied**; `filesMatching` decides **which files undergo content transformation**. Files not matching `filesMatching` are still copied unless excluded separately.

**Q5.** If `targetEnv` from `-PtargetEnv` changes yet resources are not re-processed, what should you check?

**Answer:** Check whether `targetEnv` is declared as a task input, how providers/configuration are wired, up-to-date state, and outputs. Do not just hardcode `--rerun-tasks`.

**Q6.** Does `filteringCharset = "UTF-8"` mean every PNG will be converted to UTF-8?

**Answer:** No. That property governs **content-filtering steps**. PNGs should never go through filters; when copied verbatim, PNG bytes stay untouched.

**Q7.** Does `escapeBackslash.set(true)` make binary resources safe inside `expand`?

**Answer:** No. It only controls how escape sequences are handled in Groovy's template engine—it does not change the text-only nature of `expand`.

**Q8.** Why should passwords never be injected into `build-info.properties` via `expand`, even if read from an environment variable?

**Answer:** Because the expanded file can be packaged into a JAR/ZIP and distributed to others. Secrets should be supplied by the runtime or a secret manager, never baked into public artifacts.

**Q9.** How can you verify a logo PNG was not corrupted after `processResources`?

**Answer:** Compare the SHA-256 digest of the source PNG with the PNG in processed resources; to verify inside a JAR, extract that exact entry and compare bytes.

**Q10.** Why might `ReplaceTokens` from an old tutorial fail to compile/build after upgrading to Gradle 10?

**Answer:** Because Ant classes are no longer provided on the build script classpath by default. You need to add Ant to your build logic or switch to line-based `filter` without depending on Ant.

## 17. Official Documentation

- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): `CopySpec`, `include`/`exclude`, hierarchical copy specs, `expand`, `filter`, charsets, `Copy`/`Sync`, and Ant filter caveats.
- [Gradle — ProcessResources API](https://docs.gradle.org/current/dsl/org.gradle.language.jvm.tasks.ProcessResources.html): JVM project resource-processing task, `filesMatching`, `filter`, `expand`.
- [Gradle — Copy API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Copy.html): copy specs, renaming, filtering, duplicates strategy.
- [Gradle — ContentFilterable API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/ContentFilterable.html): how `expand` evaluates Groovy templates and how `filter` operates line by line.
- [Gradle — ExpandDetails API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/ExpandDetails.html): `escapeBackslash` and escape sequence handling.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Java source sets, `processResources`, `processTestResources`, `jar`.
- [Gradle — Task Input/Output Validation](https://docs.gradle.org/current/userguide/validation_problems.html): declaring and validating task inputs/outputs.