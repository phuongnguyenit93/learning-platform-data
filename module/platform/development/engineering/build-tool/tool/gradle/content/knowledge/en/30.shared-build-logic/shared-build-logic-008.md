# Designing Extensions So Modules Declare Needs Instead of Modifying Mechanisms in Gradle

## 1. Objectives and real-world problem

In a system with multiple Java modules (`:api`, `:service`, `:cli`, `:sdk`), the team wants to enforce shared rules such as checking public API documentation, choosing the JDK, managing the `check` task, and generating reports. An obvious initial approach is copying into each `build.gradle.kts`:

```kotlin
// Hard-to-maintain approach when duplicated across multiple modules.
tasks.register("checkApiDocs") {
    doLast {
        if (!file("README.md").exists()) {
            error("Missing API documentation")
        }
    }
}
tasks.named("check") {
    dependsOn("checkApiDocs")
}
```

Whenever policy changes, every module edits task logic. Modules without public APIs delete the task, and modules with special needs add `if (project.name == "...")`. Gradually, build scripts fill with implementation details, policy ownership blurs, task outputs go undeclared, and Gradle caching stops working reliably.

**The solution** is designing **shared build logic** as a Gradle plugin and exposing a **typed extension**. Modules only declare their attributes or needs:

```kotlin
plugins {
    id("com.example.module-needs")
}

moduleNeeds {
    owner.set("api-team")
    publicApi.set(true)
    apiDocumentation.set(layout.projectDirectory.file("README.md"))
}
```

The module states: "I belong to the API team; I have a public API; here is my documentation file." It **does not** decide which task type to create, when the task runs, what format the report uses, or how `check` is wired. The entire mechanism is handled by a **shared plugin**.

After this lesson, you will:

1. Distinguish `ExtensionContainer`, typed extensions, Gradle `Property`/`Provider`, convention plugins, and custom tasks.
2. Design extensions using **the language of needs**, without exposing implementation mechanics.
3. Write a complete demo with Java 17, Gradle Kotlin DSL, and included build `build-logic`.
4. Wire extension properties to task `@Input`/`@InputFile`/`@OutputFile` **without calling `get()` prematurely**.
5. Apply the same plugin to two modules with different requirements.
6. Attach verification to `check` via `TaskProvider`, avoiding copied task definitions.
7. Distinguish `convention()` from `set()` and different property types.
8. Verify PASS/FAIL cases, caching, configuration cache, TestKit, and CI.
9. Know when to use enums, nested extensions, containers, or split plugins.
10. Avoid `afterEvaluate`, direct task mutation from modules, and bypassing quality gates.

**Core message:** **modules declare *what they need***; **the shared plugin is responsible for *how to fulfill it***. An extension is a **configuration contract**, not a place to rebuild the entire build engine.

## 2. Architecture and responsibilities

```text
Module api / service
        |
        | moduleNeeds { owner; publicApi; apiDocumentation }
        v
Gradle ExtensionContainer
        |
        | Property<T>, RegularFileProperty, convention(...)
        v
ModuleNeedsExtension  (public DSL contract)
        |
        | Property / Provider wiring
        v
ModuleNeedsPlugin     (shared implementation)
        |
        +--- apply java-library + Java toolchain convention
        +--- register VerifyModuleNeedsTask lazily
        +--- check.dependsOn(verifier)
        |
        v
VerifyModuleNeedsTask
        |
        +--- @Input owner/publicApi
        +--- @Optional @InputFile apiDocumentation
        +--- @OutputFile report
        |
        v
module/build/reports/module-needs/status.txt
```

| Layer | Who owns it? | What can it modify? |
| --- | --- | --- |
| Module `build.gradle.kts` | Module dev team | Owner, whether there is a public API, where docs file lives |
| `ModuleNeedsExtension` | Build/platform team | Property names, types, defaults, public DSL |
| `ModuleNeedsPlugin` | Build/platform team | Applying plugins, creating tasks, wiring lifecycle |
| `VerifyModuleNeedsTask` | Build/platform team | Inputs/outputs, validation, reports, caching |
| CI | DevOps/release engineering | Task invocation, artifact collection, merge/release gates |

A good need stays **stable** as the implementation evolves. For example, the team can swap out the docs analyzer, add XML/JSON reports, or upgrade Gradle APIs without forcing every module to edit `moduleNeeds { ... }`.

Meaningful properties to put in an extension:

- `publicApi: Property<Boolean>`: whether the module exposes an external API.
- `owner: Property<String>`: accountable team.
- `apiDocumentation: RegularFileProperty`: input file chosen by the module.
- `qualityProfile: Property<Enum>`: predefined policy when multiple levels exist.
- `requiredCapabilities: SetProperty<String>`: capability requirements (when genuinely needed).

Details modules **should not** have to manage:

- Name and class of the verification task.
- Task output paths collected by CI.
- `@Input`/`@OutputFile` annotations.
- How Gradle calculates the task graph or `check.dependsOn`.
- Shell command contents running the analyzer.
- Global rules on caching or the Gradle Workers API.

If an extension asks modules to set `internalTaskName`, `taskDependsOn`, `scriptToExecute`, and `disableEverything`, it has defeated the purpose of declaring needs.

## 3. How does an extension differ from a task, plugin, or dependency configuration?

A **Plugin** is code applied to a `Project`, able to add tasks, extensions, configurations, dependencies, and conventions.

An **Extension** is a configuration object registered in `project.extensions` under a name such as `moduleNeeds`. Gradle Kotlin DSL can generate type-safe accessors for extensions added by plugins applied in `plugins { }`:

```kotlin
moduleNeeds {
    publicApi.set(true)
}
```

A **Task** performs work when Gradle builds the execution graph; custom tasks have `@TaskAction` and task inputs/outputs.

A **Configuration** (`implementation`, `runtimeClasspath`) manages dependency resolution and variants, not arbitrary plugin configuration values.

A **Convention** is the default value of a managed property, such as `owner.convention(project.name)`. Consumers can override it via `set(...)`.

| Component | Example | Role |
| --- | --- | --- |
| Extension name | `moduleNeeds` | Plugin's DSL API |
| Extension property | `publicApi: Property<Boolean>` | Module need |
| Default convention | `publicApi.convention(false)` | Fallback |
| Override | `publicApi.set(true)` | Module declares its specific need |
| Task registration | `tasks.register("verifyModuleNeeds", ...)` | Defines mechanism/lifecycle |
| Provider mapping | `task.publicApi.set(extension.publicApi)` | Connects configuration to task |
| Task action | `@TaskAction` | Validates and writes output at execution time |

**Never use an extension as a mutable global variable** that modules write to at arbitrary times. Each project has its own extension instance, not a singleton shared across all modules.

## 4. Why does the Gradle Provider API fit extensions?

A plain Java class with a field:

```java
public boolean publicApi = false;
```

cannot easily express lazy links between source/consumer properties, Gradle tasks, and file input fingerprints. With a Gradle managed type:

```java
public abstract Property<Boolean> getPublicApi();
```

the module configures `publicApi.set(true)`, while the plugin passes **the Provider itself**, without fetching the value immediately:

```java
task.getPublicApi().set(extension.getPublicApi());
```

When `TaskAction` runs, the task reads `getPublicApi().get()`. Thus, applying the plugin before the module's DSL block does not lose overrides.

### 4.1. `convention()` vs `set()`

```java
// Plugin sets defaults.
extension.getPublicApi().convention(false);
extension.getOwner().convention(project.getName());
```

```kotlin
// Module declares non-default values.
moduleNeeds {
    publicApi.set(true)
    owner.set("api-team")
}
```

- `convention(value)`: fallback if no explicit value is set.
- `set(value)`: sets an explicit value.
- `set(provider)`: lazily links another `Provider`.
- `get()`: resolves the value at the time of the call.
- `map(transformer)`: creates a `Provider` computing a derived value.
- `flatMap(transformer)`: used when the transformation result is also a `Provider`.
- `orElse(...)`: fallback for a `Provider`.
- `isPresent()`: checks whether a `Provider`/property has a value.

**Avoid calling `extension.getPublicApi().get()` inside `Plugin.apply()`** to decide whether to create a task: at that moment, the module usually has not evaluated `moduleNeeds { ... }` yet, so the plugin would likely only see the default `false`.

### 4.2. Using `Provider.map` when derived values are needed

```java
// Optional example; not in the baseline demo.
task.getOwner().set(
    extension.getOwner().map(String::trim)
);
```

This is a data transformation. **Do not** let `Provider.map` write files, send HTTP requests, or publish artifacts; work with side effects belongs in a task action with declared inputs/outputs.

## 5. Standalone demo: Java 17, two modules, one shared plugin

We build:

- `build-logic`: Gradle **included build** providing a Java-authored binary plugin `com.example.module-needs`.
- `:api`: Java library with a public API, requiring a README.
- `:service`: internal Java library depending on `:api`, not requiring a README.
- The plugin creates `verifyModuleNeeds` and wires it to `check` for each module.
- Each module gets its own output report path without overwriting others.

The demo needs no third-party Java library downloads or plugins outside core Gradle. It requires **JDK 17** and a Gradle Wrapper supporting Java 17/toolchains. In a fresh project, generate a real Gradle Wrapper once (for instance, `gradle wrapper` from an installed Gradle), then commit the Wrapper files. Never fabricate a dummy `gradle-wrapper.jar`.

### 5.1. Directory layout

```text
module-needs-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/com/example/build/
│       ├── ModuleNeedsExtension.java
│       ├── VerifyModuleNeedsTask.java
│       └── ModuleNeedsPlugin.java
├── api/
│   ├── build.gradle.kts
│   ├── README.md
│   └── src/main/java/example/api/Greeting.java
└── service/
    ├── build.gradle.kts
    └── src/main/java/example/service/Main.java
```

### 5.2. Root `settings.gradle.kts`

```kotlin
pluginManagement {
    // Separate plugin build, not Gradle subproject :build-logic.
    includeBuild("build-logic")
}

rootProject.name = "module-needs-lab"
include(":api", ":service")
```

**Explanation:** `pluginManagement.includeBuild` lets plugins declared by `build-logic` resolve via `plugins { id("...") }`. It **differs** from adding a Java library via `implementation(project(":..."))`. An included build has its own settings, tasks, and repositories.

Root `build.gradle.kts`:

```kotlin
plugins {
    base
}
```

The `module-needs` plugin is applied only to Java modules, not to the root aggregator.

### 5.3. `build-logic/settings.gradle.kts`

```kotlin
rootProject.name = "module-needs-build-logic"
```

`build-logic` has a distinct name to avoid confusing the included build's namespace with `:api`/`:service` of the main build.

### 5.4. `build-logic/build.gradle.kts`

```kotlin
plugins {
    `java-gradle-plugin`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

gradlePlugin {
    plugins {
        create("moduleNeeds") {
            id = "com.example.module-needs"
            implementationClass = "com.example.build.ModuleNeedsPlugin"
            displayName = "Shared module requirements"
            description = "Modules declare needs, plugin implements checks"
        }
    }
}
```

`java-gradle-plugin` is a **core Gradle** plugin for plugin development, supplying the Gradle API to compile `Plugin<Project>` and generate plugin descriptors. `implementationClass` must match the real package/class. The demo needs no `maven-publish` or publishing to the Gradle Plugin Portal because the main build consumes the plugin directly from the included build.

### 5.5. `ModuleNeedsExtension.java` — typed public DSL

File `build-logic/src/main/java/com/example/build/ModuleNeedsExtension.java`:

```java
package com.example.build;

import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;

/** Public contract for modules using the plugin. */
public abstract class ModuleNeedsExtension {

    /** Team responsible for the module. */
    public abstract Property<String> getOwner();

    /** Does the module have a public Java API? */
    public abstract Property<Boolean> getPublicApi();

    /** Docs file that must exist if publicApi=true. */
    public abstract RegularFileProperty getApiDocumentation();
}
```

**Gradle managed type:** Gradle generates the implementation for these abstract getters when the extension is created via `ExtensionContainer.create`. Do not call `new ModuleNeedsExtension()`. Do not add `@Input` to the extension: that annotation declares a **task input**, not a DSL model property.

Kotlin DSL modules use `owner.set("...")` and `publicApi.set(true)`; properties are strongly typed and IDEs can offer completion.

### 5.6. `VerifyModuleNeedsTask.java` — task implementing the mechanism

File `build-logic/src/main/java/com/example/build/VerifyModuleNeedsTask.java`:

```java
package com.example.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.GradleException;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.Optional;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class VerifyModuleNeedsTask extends DefaultTask {

    @Input
    public abstract Property<String> getOwner();

    @Input
    public abstract Property<Boolean> getPublicApi();

    @Optional
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    public abstract RegularFileProperty getApiDocumentation();

    @OutputFile
    public abstract RegularFileProperty getReportFile();

    @TaskAction
    public void verify() throws IOException {
        String owner = getOwner().get().trim();
        boolean publicApi = getPublicApi().get();

        if (owner.isEmpty()) {
            throw new GradleException(
                "moduleNeeds.owner must not be blank"
            );
        }
        if (publicApi && !getApiDocumentation().isPresent()) {
            throw new GradleException(
                "Public API needs moduleNeeds.apiDocumentation"
            );
        }
        if (publicApi &&
            !getApiDocumentation().get().getAsFile().isFile()) {
            throw new GradleException(
                "API documentation file is missing"
            );
        }

        Path path = getReportFile().get().getAsFile().toPath();
        Files.createDirectories(path.getParent());

        String report =
            "owner=" + owner + "\n" +
            "publicApi=" + publicApi + "\n" +
            "documentation=" +
                (publicApi ? "PRESENT" : "NOT_REQUIRED") + "\n";

        Files.writeString(path, report, StandardCharsets.UTF_8);

        getLogger().lifecycle(
            "MODULE_NEEDS_OK owner={} publicApi={}", owner, publicApi
        );
    }
}
```

**Each annotation has a specific reason:**

| Annotation | Property | Meaning |
| --- | --- | --- |
| `@CacheableTask` | Task class | Allows task outputs to be cached when conditions match |
| `@Input` | `owner`, `publicApi` | Values to fingerprint to determine when to rerun |
| `@Optional @InputFile` | `apiDocumentation` | File may be omitted when the module needs no docs |
| `@PathSensitive(RELATIVE)` | `apiDocumentation` | Avoids hashing unnecessary absolute file paths |
| `@OutputFile` | `reportFile` | Tells Gradle where the task produces output |
| `@TaskAction` | `verify()` | Runs when Gradle executes the task, not during configuration |

**Important:** `@Optional` only says the task input may be **absent**; it does not cancel the business rule. Code still requires docs when `publicApi=true`.

If a module **sets a path** for `apiDocumentation` yet the file does not exist, Gradle can throw an **input file validation error before the task action**. If the module **leaves the property unset** while `publicApi=true`, the task action throws `Public API needs ...`. Both guarantee missing docs cannot pass.

The report is written in UTF-8 using only deterministic data; `owner`/`publicApi`/file are task inputs, and the report file is a declared output. `@CacheableTask` does not automatically make every case cacheable if inputs are unstable or actions have undeclared side effects.

### 5.7. `ModuleNeedsPlugin.java` — applying policy, wiring extension to task

File `build-logic/src/main/java/com/example/build/ModuleNeedsPlugin.java`:

```java
package com.example.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.Task;
import org.gradle.api.plugins.JavaPluginExtension;
import org.gradle.api.tasks.TaskProvider;
import org.gradle.jvm.toolchain.JavaLanguageVersion;

public final class ModuleNeedsPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        // Plugin intended for Java library modules.
        project.getPluginManager().apply("java-library");

        JavaPluginExtension java =
            project.getExtensions().getByType(
                JavaPluginExtension.class
            );
        java.getToolchain().getLanguageVersion()
            .convention(JavaLanguageVersion.of(17));

        // 1) Public DSL object.
        ModuleNeedsExtension extension =
            project.getExtensions().create(
                "moduleNeeds", ModuleNeedsExtension.class
            );

        // 2) Defaults; modules can override via set().
        extension.getOwner().convention(project.getName());
        extension.getPublicApi().convention(false);

        // 3) Register task lazily; do not read get() prematurely.
        TaskProvider<VerifyModuleNeedsTask> verifier =
            project.getTasks().register(
                "verifyModuleNeeds",
                VerifyModuleNeedsTask.class,
                task -> {
                    task.setGroup("verification");
                    task.setDescription(
                        "Verify declared module requirements"
                    );

                    task.getOwner().set(extension.getOwner());
                    task.getPublicApi().set(extension.getPublicApi());
                    task.getApiDocumentation().set(
                        extension.getApiDocumentation()
                    );

                    task.getReportFile().set(
                        project.getLayout().getBuildDirectory()
                            .file("reports/module-needs/status.txt")
                    );
                }
            );

        // 4) check is the lifecycle task created by java-library.
        project.getTasks().named("check").configure(
            (Task check) -> check.dependsOn(verifier)
        );
    }
}
```

**Core mechanics:**

1. `apply("java-library")` defines conventions for Java library modules. It provides `implementation`, `compileJava`, `classes`, and `check`.
2. Java toolchain 17 is set with `convention()`, **not locking out overrides**. If Java 17 must be strictly enforced, add dedicated policy validation.
3. `extensions.create(...)` registers the typed extension. Each project gets its own instance.
4. `owner.convention(project.getName())` is a fallback; modules can specify the real owning team.
5. `publicApi.convention(false)` is the default for internal modules.
6. `tasks.register` returns a `TaskProvider`; it does not execute the task action when applying the plugin.
7. `task.getOwner().set(extension.getOwner())` and `task.getPublicApi().set(extension.getPublicApi())` **preserve the Provider relationship** instead of resolving eagerly.
8. `getApiDocumentation().set(extension.getApiDocumentation())` keeps the optional file property so Gradle handles input files.
9. The report path is managed by the plugin inside **each module's build directory**, not written to a shared root location.
10. `tasks.named("check").configure(...dependsOn(verifier))` wires verification into the lifecycle without forcing modules to remember `dependsOn`.

**Why avoid `afterEvaluate`?** With Provider wiring, the plugin does not need to wait until configuration ends and mutate the task; consumers can set extension properties after applying the plugin, and the task still reads the final values at execution time. This carries far lower risk for task realization and configuration cache.

### 5.8. `api/build.gradle.kts` and Java API

```kotlin
plugins {
    id("com.example.module-needs")
}

moduleNeeds {
    owner.set("api-team")
    publicApi.set(true)
    apiDocumentation.set(layout.projectDirectory.file("README.md"))
}
```

File `api/README.md`:

```markdown
# Greeting API

This module provides a small Java API.
```

File `api/src/main/java/example/api/Greeting.java`:

```java
package example.api;

public final class Greeting {
    private Greeting() {
    }

    public static String text() {
        return "Hello from shared build logic";
    }
}
```

**The module simply declares:** its API is public, the owning team is `api-team`, and there is a README. The module **does not** create verification tasks, edit `check`, or configure report paths.

### 5.9. `service/build.gradle.kts` and Java consumer

```kotlin
plugins {
    id("com.example.module-needs")
}

dependencies {
    implementation(project(":api"))
}

moduleNeeds {
    owner.set("service-team")
    // publicApi omitted -> uses convention false.
}
```

File `service/src/main/java/example/service/Main.java`:

```java
package example.service;

import example.api.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.text());
    }
}
```

`service` does not have a public API per demo policy, so **it needs no documentation**. It does not hack the plugin to skip verification; it uses the default `publicApi=false` and still gets the `verifyModuleNeeds` task to write its status report.

### 5.10. Running Gradle and predicting results

On Linux/macOS, from root:

```bash
./gradlew --version
./gradlew :api:verifyModuleNeeds :service:verifyModuleNeeds --rerun-tasks
./gradlew check
./gradlew :service:classes
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat :api:verifyModuleNeeds :service:verifyModuleNeeds --rerun-tasks
.\gradlew.bat check
.\gradlew.bat :service:classes
```

When task actions execute with valid inputs, plugin logs emit two lines (order may vary if run in parallel):

```text
MODULE_NEEDS_OK owner=api-team publicApi=true
MODULE_NEEDS_OK owner=service-team publicApi=false
```

This is **not the entire Gradle console output**: Gradle also prints task names, outcomes, and a `BUILD SUCCESSFUL` summary. When a task is `UP-TO-DATE` or `FROM-CACHE`, the action may not execute and those two lines will not print, even though the report still exists. `--rerun-tasks` ensures the action runs during the demo.

**API report** at `api/build/reports/module-needs/status.txt`:

```text
owner=api-team
publicApi=true
documentation=PRESENT
```

**Service report** at `service/build/reports/module-needs/status.txt`:

```text
owner=service-team
publicApi=false
documentation=NOT_REQUIRED
```

The two files reside at **different module paths**, never overwriting each other. `check` depends on the verifier of every module applying the plugin.

### 5.11. Running Java code separately from Gradle verification

After `:service:classes` compiles main Java sources, you can run the program via a manual Java classpath to check the Java code:

Linux/macOS:

```bash
java -cp "service/build/classes/java/main:api/build/classes/java/main" \
    example.service.Main
```

Windows PowerShell:

```powershell
java -cp "service\build\classes\java\main;api\build\classes\java\main" example.service.Main
```

Exact stdout **from `Main.main`**:

```text
Hello from shared build logic
```

Use `:` to separate classpaths on Unix, `;` on Windows. Running the app via `java -cp` **does not run the Gradle verifier**; it only proves the sources compiled and the API dependency works. To run the quality gate, invoke `./gradlew check`.

### 5.12. Trying a real failure: public API missing docs

On a test copy, update `api/build.gradle.kts`:

```kotlin
moduleNeeds {
    owner.set("api-team")
    publicApi.set(true)
    // Intentionally omit apiDocumentation.
}
```

Run:

```bash
./gradlew :api:verifyModuleNeeds --rerun-tasks
```

The task fails with the message from code:

```text
Public API needs moduleNeeds.apiDocumentation
```

**Do not modify the plugin to let this module bypass the check.** The module must declare `apiDocumentation` or fix `publicApi` if it was misdeclared. If a path is supplied yet the file does not exist, Gradle input file validation may fail before `@TaskAction`.

### 5.13. Adding a new module without touching the mechanism

When adding `:sdk`, root settings adds `include(":sdk")`. In `sdk/build.gradle.kts`:

```kotlin
plugins {
    id("com.example.module-needs")
}

moduleNeeds {
    owner.set("sdk-team")
    publicApi.set(true)
    apiDocumentation.set(layout.projectDirectory.file("README.md"))
}
```

This is a **new module template**; create the README and Java sources if it has an API. All verifier/wiring/reporting mechanics remain inside the plugin. If tomorrow the platform team switches output files to JSON, only the plugin changes unless the extension contract itself changes.

## 6. When to use `Property`, `ListProperty`, `SetProperty`, `MapProperty`?

**Do not design an extension as an arbitrary string map** when typed properties can be used.

| Need | Type to use | Example |
| --- | --- | --- |
| Single String/Boolean/Integer value | `Property<T>` | `owner`, `publicApi` |
| One file | `RegularFileProperty` | `apiDocumentation` |
| One directory | `DirectoryProperty` | `schemaDirectory` |
| Multiple files | `ConfigurableFileCollection` | `policyFiles` |
| Ordered list | `ListProperty<T>` | `targetEnvironments` |
| Unique set | `SetProperty<T>` | `capabilities` |
| Key-value metadata | `MapProperty<K,V>` | `labels` |
| Config group with sub-properties | Managed nested type | `documentation { ... }` |
| Collection of named elements | `NamedDomainObjectContainer<T>` | `apiSpecs { register(...) }` |

### 6.1. Examples of declaring additional property types

In an extended version of the extension:

```java
public abstract ListProperty<String> getTargetEnvironments();
public abstract SetProperty<String> getRequiredCapabilities();
public abstract MapProperty<String, String> getLabels();
public abstract DirectoryProperty getSchemaDirectory();
public abstract ConfigurableFileCollection getPolicyFiles();
```

These getters are **an extension snippet and do not exist in baseline `ModuleNeedsExtension.java`**. When implementing them for real, add imports, defaults, and corresponding task inputs/report behavior; do not merely add getters and hope Gradle knows what to do with them.

In a Kotlin DSL module once the APIs exist:

```kotlin
moduleNeeds {
    targetEnvironments.set(listOf("staging", "production"))
    requiredCapabilities.add("metrics")
    labels.put("tier", "internal")
    schemaDirectory.set(layout.projectDirectory.dir("schemas"))
    policyFiles.from(layout.projectDirectory.file("policy.yml"))
}
```

**Choosing the right types lets Gradle/IDEs catch mistakes early.** `Property<Boolean>` is better than `Map<String,String>` with `"publicApi"="yes"`. `SetProperty` fits unordered capabilities; `ListProperty` fits ordered sequences of steps.

### 6.2. `ObjectFactory` and Gradle-managed types

`project.getObjects()` provides `ObjectFactory`, which can instantiate new properties:

```java
Property<String> label =
    project.getObjects().property(String.class);
label.convention("default-label");
```

This is an **illustrative snippet** inside plugin code. With abstract getters on the demo extension, Gradle automatically supplies managed properties when calling `extensions.create(...)`, eliminating manual creation of each `Property`.

### 6.3. When to use enums?

A quality level should be constrained:

```java
public enum QualityLevel {
    BASIC,
    STRICT
}
```

Instead of:

```kotlin
moduleNeeds {
    // Hypothetical typo-prone string API:
    qualityLevel.set("strcit")
}
```

prefer `Property<QualityLevel>`, so modules select `QualityLevel.STRICT`. Enum values form a public API contract; adding/renaming/removing values requires migration. This is an **extension suggestion**, not part of the full demo.

## 7. Lazy task configuration: separating configuration from execution

Gradle has three major phases: initialization → configuration → execution. Plugin `apply()` runs during the **configuration phase**, and the module's `moduleNeeds { }` also configures data during that phase. `@TaskAction` only runs when the task is part of the execution graph.

**Wrong when the plugin calls `.get()` too early:**

```java
boolean publicApi = extension.getPublicApi().get();
if (publicApi) {
    project.getTasks().register("verifyModuleNeeds", ...);
}
```

At that point the plugin may only see the default `false`. Calling `publicApi.set(true)` later in the module will not help because the task was never registered.

**Right:** the plugin always registers the verifier and sets task inputs with `Provider`:

```java
task.getPublicApi().set(extension.getPublicApi());
```

The task action reads `get()` at execution time.

### 7.1. `TaskProvider` and task configuration avoidance

In the demo:

```java
TaskProvider<VerifyModuleNeedsTask> verifier =
    project.getTasks().register(
        "verifyModuleNeeds",
        VerifyModuleNeedsTask.class,
        task -> { /* lazy configuration */ }
    );
```

`tasks.register` registers the task without forcing immediate realization. `TaskProvider` can be passed straight into `check.dependsOn`. `tasks.named("check")` retrieves a provider for the already-registered task instead of calling `tasks.getByName(...)` to realize eagerly.

Prefer these APIs:

- `tasks.register` for new tasks.
- `tasks.named` for tasks with known names.
- `tasks.withType(...).configureEach` for a group of tasks.
- `plugins.withId` / `pluginManager.withPlugin` when waiting for another plugin to be applied.
- `Provider.map`/`flatMap` for derived values.

Avoid `tasks.create`/`tasks.getByName`/`afterEvaluate` whenever a cleaner lazy alternative exists.

### 7.2. `afterEvaluate` is not the default solution

```java
project.afterEvaluate(p -> {
    // Mutate task after the module has been configured.
});
```

This usually signals the plugin did not model configuration inputs properly. It can clash with other plugins' ordering, delay configuration, and complicate configuration cache compatibility. Provider wiring and plugin callbacks solve the same need in a way well supported by Gradle.

### 7.3. Only apply the plugin to appropriate modules

The demo plugin calls `apply("java-library")`, making it a **Java library convention**. Do not apply it blindly to Android/iOS/resource-only modules and force `compileJava`/`check` onto them. For cross-language plugins, separate language-neutral verification and use `withPlugin("java")`/callbacks to integrate with Java when present.

Do not indiscriminately write root `subprojects { apply(plugin = "...") }` assuming every module has identical needs. Prefer explicit plugin application or governed organizational conventions.

## 8. How do reports stay accurate when modules change?

The demo task declares its inputs and output:

- `owner`: `@Input`.
- `publicApi`: `@Input`.
- `apiDocumentation`: `@Optional @InputFile` with path sensitivity.
- `reportFile`: `@OutputFile`.
- `@CacheableTask`: enables build caching when conditions allow.

Therefore:

1. First run creates the report.
2. Subsequent runs with unchanged inputs/outputs can be `UP-TO-DATE`.
3. Changing `owner` changes the input fingerprint, causing a rerun or matching cached result.
4. Changing the README content used as input changes the fingerprint.
5. Deleting the report makes the output missing; Gradle reruns the task or restores from build cache if enabled.
6. `--rerun-tasks` forces actions to re-execute even when tasks are up-to-date.
7. `clean` deletes build outputs, though with build cache enabled Gradle can restore outputs without running the action.

**Do not confuse build cache with configuration cache.** Build cache reuses **task outputs**, while configuration cache reuses **the configured task graph**. Plugins need accurate inputs/outputs for build cache, and must avoid accessing the `Project` model inside task actions for configuration cache compatibility.

### 8.1. Verification example

```bash
./gradlew :api:verifyModuleNeeds
./gradlew :api:verifyModuleNeeds
./gradlew :api:verifyModuleNeeds --rerun-tasks
./gradlew :api:verifyModuleNeeds --configuration-cache
./gradlew :api:verifyModuleNeeds --configuration-cache
```

Inspect Gradle task outcomes; do not rely on seeing a log line re-printed when a task does not execute.

### 8.2. Avoid hidden inputs and side effects

Never do these in `@TaskAction` without declared inputs:

- `System.getenv("TEAM")` altering the report without modeling that environment variable as a task input.
- Making HTTP calls for remote config and writing to the report without input tracking.
- Embedding current timestamps, random IDs, or hostnames in a report marked cacheable.
- Writing files outside declared `@OutputFile`/`@OutputDirectory`.
- Accessing `project.getProjectDir()` or other `Project` model APIs during execution.
- Reading files via raw I/O during the configuration phase untracked by Gradle.

When an environment setting is needed, use `providers.environmentVariable("TEAM")` in plugin configuration and map it to a task `@Input`. When remote network actions are needed, build a dedicated task/service with its own contract and consider cacheability rather than hiding it inside `Provider.map`.

## 9. Good APIs are concise and hard to abuse

An extension should not become a "remote control" for every internal Gradle knob.

**Good:**

```kotlin
moduleNeeds {
    owner.set("api-team")
    publicApi.set(true)
    apiDocumentation.set(layout.projectDirectory.file("README.md"))
}
```

**Should not be exposed for modules to manipulate:**

```kotlin
// Illustrative anti-pattern, not present in the demo:
moduleNeeds {
    taskName.set("verifyCustom")
    gradleInternalClassName.set("...")
    shellCommand.set("...")
    disableAllChecks.set(true)
}
```

Those properties force modules to understand internals, create dependencies on implementation details, and open paths to bypass quality/security gates.

If an exception is genuine (legacy/generated code), design a **scoped exception request** — e.g., ticket ID/expiry/owner — reviewed in plugin/CI rather than exposing `ignoreAllValidation.set(true)`.

### 9.1. Defaults vs enforcement

`convention(false)` is a default, not a lock preventing modules from overriding. Likewise, `java.toolchain.languageVersion.convention(17)` lets a module set JDK 21 if policy does not lock it down.

When a value must be **mandatory** or **immutable**, add validation or finalize/disallow changes at the right time. Never call `finalizeValue()` too early inside `Plugin.apply()`, causing module `set(...)` calls to throw confusing errors.

If the organization wants to enforce real owners, remove the `owner=project.name` convention and require an explicit owner; since that change can fail many modules, plan rollout and migration carefully.

### 9.2. Do not add properties for unclear one-off use cases

Every public property carries long-term costs: documentation, defaults, migration, backward compatibility, tests, and security. Ask:

1. Does this need appear across multiple modules?
2. Is the module truly the party that knows the value?
3. Can the plugin still own the mechanism if it exposes this property?
4. Can the value be validated via types/enums?
5. Can a safe default be set?
6. Is this really an exception requiring approval rather than free choice?
7. Will changing the implementation later force module DSLs to change?

If question 7 is "yes," the extension is likely exposing *how* rather than *what is needed*.

## 10. Nested extensions and containers: use when complexity warrants it

For two values (`publicApi`/docs), a **flat extension** fits best. If a module has multiple documents or endpoints to check, you can design a nested DSL:

```kotlin
moduleNeeds {
    documentation {
        required.set(true)
        sourceFile.set(layout.projectDirectory.file("README.md"))
        format.set(DocFormat.HTML)
    }
}
```

This is a **future API design**, not runnable with the three demo Java classes. Implementing it requires a managed nested object/type, DSL configuration actions, and task property wiring.

When there are multiple named elements, Gradle supports `NamedDomainObjectContainer<T>`:

```kotlin
moduleNeeds {
    apiSpecs {
        register("rest") {
            sourceFile.set(layout.projectDirectory.file("openapi.yaml"))
        }
        register("events") {
            sourceFile.set(layout.projectDirectory.file("asyncapi.yaml"))
        }
    }
}
```

This too is an **API design example** for advanced plugins. It requires a `Named`/`ApiSpec` type, registration, and task mapping; it is not in the runnable demo.

**Do not create a container for a simple Boolean.** Only use nested DSLs when they add clarity and group multiple properties belonging to the same concept.

## 11. Choosing binary plugin, precompiled script plugin, or `buildSrc`?

| Option | When suitable | Notes |
| --- | --- | --- |
| `subprojects { ... }` at root | Small projects, minimal logic | Easily creates cross-project coupling; hard to scale |
| `buildSrc` | Logic shared within a single build | Automatically on classpath; changes can trigger many script rebuilds |
| Included build `build-logic` | Monorepos needing isolated lifecycles/plugin dependencies | Has its own settings; use `pluginManagement.includeBuild` for plugin resolution |
| Precompiled `*.gradle.kts` plugin | Bundling conventions from existing plugins | Can declare extensions and tasks depending on complexity |
| Java/Kotlin binary plugin | Typed extensions, custom task classes, long-term tests/API | More code, yet clear API boundaries |
| Published plugin artifact | Multiple repositories needing a shared policy | Needs versioning, releases, plugin repositories/credentials |

The demo chooses **included build + Java binary plugin** because it includes both a typed extension and a custom task type. For a simple convention setting only Java toolchain/JUnit defaults, a precompiled script plugin can be more concise.

Gradle documents precompiled plugins using:

```kotlin
interface GreetingExtension {
    val message: Property<String>
}

val extension =
    project.extensions.create<GreetingExtension>("greeting")

extension.message.convention("Hello from Gradle")
```

This is an **example snippet** inside a precompiled `*.gradle.kts` plugin with appropriate imports/setup, not a full runnable project. Key point: a binary Java plugin is not strictly required just to define an extension.

### 11.1. Each included build has its own configuration environment

`build-logic` has its own `settings.gradle.kts`/`build.gradle.kts`. It does not automatically use the main build's plugin catalogs or dependency repositories. If it needs external dependencies, declare repositories/versions for the included build itself. Never copy private tokens into `build-logic` source.

### 11.2. Gradle/Java compatibility

Using a Java 17 compiler in the demo does not require the JVM running the Gradle Daemon to also be exactly 17, provided the Gradle Wrapper supports that runtime JDK and the toolchain is available. If `build-logic` cannot locate JDK 17, a toolchain error occurs before the plugin compiles. Check `./gradlew -q javaToolchains` and the Gradle Java compatibility matrix.

## 12. TestKit: testing the contract instead of just checking build success

When a plugin serves multiple modules, "manually running `check` once" is not enough. You should have:

- Unit tests for validation logic.
- Gradle TestKit functional tests running real builds.
- Multi-module integration tests with proper source sets and task graphs.
- CI testing supported Gradle Wrapper/JDK versions.
- Checks for `--configuration-cache` and build cache.
- Negative tests for blank `owner` and `publicApi` missing docs.

### 12.1. Adding JUnit Jupiter to `build-logic` tests

This section is **optional**. The baseline requires no Maven Central access; if you want JUnit tests, add to `build-logic/build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.14.1")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

`java-gradle-plugin` integrates Gradle TestKit and plugin-under-test metadata. JUnit Jupiter still requires dependencies/test engine and `useJUnitPlatform()` as above. With a corporate mirror, replace `mavenCentral()` with your organization's repository policy.

### 12.2. Complete functional test for the passing case

File `build-logic/src/test/java/com/example/build/ModuleNeedsFunctionalTest.java`:

```java
package com.example.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleNeedsFunctionalTest {

    @TempDir
    Path tempDir;

    @Test
    void publicApiNeedsFileAndGeneratesReport() throws IOException {
        Files.writeString(
            tempDir.resolve("settings.gradle"),
            "rootProject.name = 'sample'\n",
            StandardCharsets.UTF_8
        );

        Files.writeString(
            tempDir.resolve("build.gradle"),
            "plugins { id 'com.example.module-needs' }\n" +
            "moduleNeeds {\n" +
            "  owner.set('test-team')\n" +
            "  publicApi.set(true)\n" +
            "  apiDocumentation.set(layout.projectDirectory.file('README.md'))\n" +
            "}\n",
            StandardCharsets.UTF_8
        );

        Files.writeString(
            tempDir.resolve("README.md"),
            "# Public API\n",
            StandardCharsets.UTF_8
        );

        BuildResult result = GradleRunner.create()
            .withProjectDir(tempDir.toFile())
            .withArguments("verifyModuleNeeds", "--stacktrace")
            .withPluginClasspath()
            .build();

        assertEquals(
            TaskOutcome.SUCCESS,
            result.task(":verifyModuleNeeds").getOutcome()
        );

        String report = Files.readString(
            tempDir.resolve("build/reports/module-needs/status.txt")
        );
        assertTrue(report.contains("owner=test-team"));
        assertTrue(report.contains("publicApi=true"));
        assertTrue(report.contains("documentation=PRESENT"));
    }
}
```

- `@TempDir` creates an isolated sandbox build.
- The test fixture uses **Groovy DSL** to prove the binary plugin also works outside Kotlin DSL.
- `withPluginClasspath()` lets TestKit load the plugin-under-test configured by `java-gradle-plugin`.
- `GradleRunner.build()` executes real Gradle inside the temp project.
- The test verifies both task outcome and file output; asserting only `BUILD SUCCESSFUL` is too weak.

For negative cases, build a fixture with `publicApi.set(true)` **without** configuring `apiDocumentation`, call `buildAndFail()`, and assert the error message. Calling `buildAndFail()` on a passing fixture does not make a meaningful failure test.

### 12.3. Testing defaults, overrides, and failures

A minimal functional test suite should cover these cases:

| Case | Extension input | Expectation |
| --- | --- | --- |
| Default | `moduleNeeds` unconfigured | Default owner is project name, `publicApi=false` |
| Override | `owner="api-team"` | Report uses new owner |
| Public API | `publicApi=true` + docs file | PASS, `documentation=PRESENT` |
| Missing docs | `publicApi=true`, no file property | FAIL, helpful error message |
| Bad path | `apiDocumentation` set, file missing | Input file validation FAIL |
| Blank owner | `owner="   "` | FAIL |
| Re-run | Unchanged inputs | `UP-TO-DATE` or `FROM-CACHE` |
| Input change | README/owner edited | Task input fingerprint changes |
| Lifecycle | Run `check` | `verifyModuleNeeds` is in the task graph |
| Multi-project | Two modules | Separate reports per project |
| Config cache | `--configuration-cache` twice | No model access violation |

**The test in section 12.2 only covers one case**, not certification that all cases ran. In real use, add the remaining tests per policy.

## 13. CI, releases, and coverage checks

A pipeline may run:

```bash
./gradlew --version
./gradlew :api:check :service:check
./gradlew :service:classes
```

Once JUnit/TestKit is added to `build-logic`, run the **included build's** tests via the corresponding task path or from its own directory with a compatible Wrapper. In the demo, `build-logic` has root name `module-needs-build-logic`, so a build-tree task path is typically `:module-needs-build-logic:test`; verify against the actual Gradle task graph.

**CI must know which modules are required to use the plugin.** A module that does not apply `com.example.module-needs` lacks the verifier task, so `check` might pass by running only Java tests. When policy mandates the plugin across all public Java modules, add a gate/inspection or organizational convention to detect missing plugins. Never let missing tasks count as a false "PASS."

### 13.1. Failure reports must still be preserved

If `verifyModuleNeeds` fails due to missing docs, the task may not have written a report. CI must preserve Gradle logs/error messages, and archive any successful reports from other modules. Never use `ignoreFailures` or disable `check` to force a green pipeline.

### 13.2. Controlled rollout of shared plugins

- Choose safe defaults for legacy modules.
- Provide migration examples in Kotlin/Groovy DSL.
- Test the plugin on representative module groups.
- Review the impact of policy/default changes.
- Keep extension/task names stable when CI depends on them.
- Assign owners for plugin implementations and exception reviews.
- Run TestKit automatically on every PR modifying `build-logic`.
- Pin Gradle Wrapper and Java toolchains.
- Maintain a changelog for public plugin APIs.
- Measure task performance/cache misses when adding new checks.

## 14. Common errors

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Unresolved reference: moduleNeeds` | Plugin not applied in `plugins`/accessor not generated | Check plugin ID, `includeBuild`, IDE sync |
| `Plugin ... was not found` | Wrong `pluginManagement.includeBuild` path/metadata | Check root settings and `build-logic` |
| `Could not find implementation class` | `implementationClass` mismatches package/source | Check Java files and plugin registration |
| `Cannot create extension` | Invalid managed type/wrong constructor | Use abstract properties/`ObjectFactory` |
| `Unknown property publicApi` | Using old plugin version or missing getter | Align extension API |
| Module sets `true`, yet task reads `false` | Plugin called `get()` too early or `set(false)` overrode it | Use `convention(false)`, Provider wiring |
| `apiDocumentation` missing | Public API lacks file declaration | Set `RegularFileProperty` properly |
| Input file validation failed | Path set, yet file does not exist | Create/fix README; do not bypass |
| Blank owner | `owner.set("   ")` | Set a real owner |
| Task `UP-TO-DATE`, no action log | Gradle skipped cleanly as inputs/outputs unchanged | Check report; pass `--rerun-tasks` when testing |
| Task `FROM-CACHE` | Build cache restored the report | Normal when inputs match |
| `check` does not invoke verifier | Forgot `dependsOn` or plugin not applied | Check task graph and plugin code |
| `classes` does not invoke verifier | `classes` only compiles/processes resources | Run `check` |
| Two modules' reports overwrite each other | Plugin writes to a shared root output path | Use each module's `buildDirectory` |
| `afterEvaluate` causes late-configuration errors | Mutation after provider/task finalized | Switch to lazy configuration |
| Configuration cache error | Task action implicitly accesses `Project`/env | Pass values via `@Input` properties |
| Wrong cache reuse | Input/output missing annotations | Model all task inputs completely |
| Java toolchain not found | Missing JDK 17/resolver | Run `javaToolchains`, install right JDK |
| Non-Java module gets plugin applied | Plugin convention mismatches project type | Separate policies/callbacks appropriately |
| Root `check` passes while module lacks plugin | No plugin application coverage gate | Check eligible modules in CI |
| Multiple conflicting flags | Extension API lacks constraints | Use typed enums/validation/nested contracts |
| Plugin code changed, yet IDE still shows error | `build-logic` recompilation/sync stale | Run Wrapper CLI, reimport IDE |

### 14.1. Concise debugging workflow

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew :api:tasks --all
./gradlew :api:check --dry-run
./gradlew :api:verifyModuleNeeds --rerun-tasks --info
./gradlew :service:verifyModuleNeeds --rerun-tasks --info
./gradlew check --configuration-cache
```

`--dry-run` only simulates the graph without verifying task execution. Read actual task outcomes and `build/reports/module-needs/status.txt`; for plugin compilation errors, resolve `build-logic` before analyzing module DSL.

## 15. Anti-patterns to avoid

### 15.1. Branching on `project.name` inside shared logic

```kotlin
// Hard to maintain: module identity hardcoded inside shared mechanism.
if (project.name == "api") {
    // Register docs check.
}
```

When a module is renamed or `:sdk` is added, the policy is missed. Replace with `moduleNeeds { publicApi.set(true) }`. If an organization maintains official metadata in a catalog, the plugin can read a Provider from there; never depend on arbitrary hardcoded strings.

### 15.2. Letting modules mutate internal tasks directly

```kotlin
// Anti-pattern: module must understand plugin's internal tasks.
tasks.named("verifyModuleNeeds") {
    enabled = false
}
```

Using this to dodge quality gates creates risk. Modules should declare real needs; exception policies must be reviewed by plugin/CI.

### 15.3. Stuffing every property into a string map

```kotlin
// Avoid when a typed DSL is available:
extra["publicApi"] = "yes"
extra["owner"] = "api-team"
```

String keys/values have no type safety, invite typos, and lack IDE completion and Provider input contracts. Only use `extra` when no long-term plugin contract is needed.

### 15.4. Running Gradle tasks at configuration phase to write outputs

```kotlin
// Anti-pattern: doing work as soon as Gradle configures.
file("build/reports/result.txt").writeText("ready")
```

This runs even on `./gradlew help`, declares no task inputs/outputs, and breaks caching. Outputs must be produced by task actions/Work API with declared outputs.

### 15.5. One plugin with endless feature flags

```kotlin
// Poor API if modules toggle deep internal mechanisms:
moduleNeeds {
    skipCompileChecks.set(true)
    customCheckTaskName.set("x")
    replaceVerificationImplementation.set(true)
}
```

When capabilities are truly independent, split plugins into `company.java-library`, `company.api-policy`, `company.test-policy`, or `company.publish-policy`. Each plugin provides a small contract with clear ownership and semantics.

## 16. Self-check questions

1. **Which API registers the extension?** `project.extensions.create("moduleNeeds", ModuleNeedsExtension.class)`.
2. **Does the module need to know the `VerifyModuleNeedsTask` class?** No, the module only uses the typed extension.
3. **Does `convention(false)` allow a module to set `true`?** Yes.
4. **Does `set(extension.getOwner())` differ from `set(extension.getOwner().get())`?** Yes; the former preserves the Provider relationship, while the latter resolves prematurely.
5. **Why use `RegularFileProperty` instead of a String path?** Better file input metadata, lazy wiring, and Gradle normalization.
6. **Does `@Optional` waive the docs requirement when `publicApi=true`?** No; the task's policy still enforces it.
7. **What is `@Input` needed for?** Declares data affecting task outputs, up-to-date checks, and caching.
8. **Does `@CacheableTask` automatically make all side effects safe?** No; caching is only valid when the inputs/outputs contract is sound.
9. **Does the demo's `@OutputFile` live in a shared root location?** No; each module has its own `buildDirectory`.
10. **Does `tasks.register` execute the task action immediately?** No.
11. **Why avoid `afterEvaluate`?** Causes late mutation; `Provider`/`tasks.named` keep wiring lazy.
12. **Where is `check` wired?** Inside the plugin, not inside each module.
13. **Does `./gradlew :service:classes` replace `:service:check`?** No.
14. **Does a module that does not apply the plugin have the verifier task?** No; CI must verify coverage when required.
15. **When adding a deduplicated set of capabilities, which type should you use?** `SetProperty<String>`.
16. **When supporting multiple named API specs, what can you use?** `NamedDomainObjectContainer` once complexity justifies it.
17. **How does TestKit differ from testing plain functions?** It executes a real Gradle build and verifies DSL/task graphs/outcomes.
18. **What does implementing `Plugin<Project>` mean?** The plugin applies per project/module.
19. **If a module is Android instead of a Java library, what should you do?** Pick an appropriate plugin/convention rather than blindly applying Java conventions.
20. **What principle determines whether to add a new extension property?** Modules can understand and declare a need, while the plugin retains ownership of the mechanism.

## 17. Acceptance checklist

- [ ] Plugin API lets modules declare requirements without copying task logic.
- [ ] Extension name is clear and does not collide with other plugin extensions.
- [ ] Typed managed properties used instead of raw fields or arbitrary `extra` strings.
- [ ] Defaults use `convention()` with a policy for mandatory values.
- [ ] Optional inputs properly marked `@Optional`; business rules still validated.
- [ ] Plugin wires providers to task inputs without calling `get()` inside `apply()`.
- [ ] Task has complete `@Input`/`@InputFile`/`@OutputFile` declarations.
- [ ] Report outputs isolated per module; no files created during configuration phase.
- [ ] `TaskProvider`/`tasks.register`/`tasks.named` used instead of eager task creation.
- [ ] No reliance on `afterEvaluate` or hardcoded `project.name` branching.
- [ ] `check` lifecycle includes the verifier for modules applying the plugin.
- [ ] Error messages clearly identify missing/invalid properties without letting CI pass falsely.
- [ ] Covers defaults/override/failure tests, multi-project, and configuration-cache checks.
- [ ] Code/`build-logic` is version-controlled, reviewed, and tested with TestKit.
- [ ] No credentials/tokens in extension examples or reports.
- [ ] For mandatory policies, CI detects modules that forgot to apply the plugin.
- [ ] Module build files stay concise: stating needs, not implementation steps.
- [ ] Java 17/Gradle Wrapper/toolchains meet compatibility requirements.
- [ ] Migration/deprecation plan exists when changing the extension API.
- [ ] Exceptions are scoped and approved, never `disableAllChecks`.
- [ ] New modules can be added without modifying plugin code just to recognize module names.

## 18. Key takeaways

- **An extension is a public DSL contract** for modules to declare needs.
- **The plugin** owns applying conventions, registering tasks, and wiring lifecycles.
- **The task type** holds input/output annotations, validation, and execution work.
- **`convention()` sets fallbacks**, **`set()` sets explicit values**, and **`set(Provider)` preserves lazy dataflow**.
- **Never call `get()` on extensions too early in `Plugin.apply()`**; modules may not have finished configuring yet.
- **`tasks.register` + `TaskProvider` + `tasks.named("check")`** keep wiring lazy and centralized.
- **Public APIs requiring docs** is the policy; modules only declare `publicApi=true` and the file.
- **`build-logic` is an included build for plugin resolution**, not an application Java API project.
- **Build/configuration cache requires clear inputs/outputs**, not printing logs in `doLast`.
- **Designing concise, meaningful, typed, and testable extensions** is the key to sustainable shared build logic.

## Official documentation

- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/custom_plugins.html): plugins, conventions, extension containers, and project scope.
- [Gradle — Implementing Gradle Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): precompiled/binary plugins.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): typed extensions, defaults, and mapping properties.
- [Gradle — Java Gradle Plugin Development](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin`, metadata, TestKit.
- [Gradle — Add an Extension](https://docs.gradle.org/current/userguide/part2_add_extension.html): plugin extension API.
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/custom_gradle_types.html): `Property`, `Provider`, `convention`, lazy values.
- [Gradle — Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): inputs/outputs, `@TaskAction`.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `configureEach`.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): Java toolchain defaults.
- [Gradle — Testing Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html): TestKit functional testing.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner`, plugin classpath injection.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task cache behavior.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): execution model and provider limitations.
- [Gradle — Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): included build logic and sharing conventions.