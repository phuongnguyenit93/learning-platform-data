# Groovy DSL in Gradle: Extra Properties, Script Plugins, and Limits of Dynamic Configuration

## 1. Objectives and High-Level Overview

In `build.gradle` files written with **Groovy DSL**, you may encounter snippets like:

~~~groovy
ext {
    libraryVersion = '1.4.0'
}
apply from: "$rootDir/gradle/common.gradle"
~~~

Both mechanisms appear frequently in long-lived Gradle projects:

- **Extra properties** (`ext`) attach user-defined values to a Gradle object such as `Project` or `Task`. Thanks to Groovy's dynamism, a property declared via `ext` can also be read directly on the owning object.
- **Script plugins** are separate Gradle scripts (`.gradle` with Groovy DSL) loaded via `apply from:` to reuse a chunk of configuration or register tasks.
- **Dynamic configuration** enables looking up properties by name at runtime, mutating objects after plugins are applied, and driving configuration with closures. It is flexible, yet can introduce hard-to-detect bugs, evaluation-order dependencies, weak type checking, and issues with the Configuration Cache or Isolated Projects.

This lesson focuses on how to **read, write correctly, and maintain** Groovy DSL. Examples use Gradle tasks and Groovy; no separate Java program is required. For practice, use your project's Gradle Wrapper with a JDK compatible with your Gradle version.

## 2. Why Is Groovy DSL Called Dynamic?

Groovy supports dot property access (`object.name`), forwarding calls to a closure's delegate object, and resolving methods/properties at configuration time. Gradle leverages those features to create a readable DSL:

~~~groovy
plugins {
    id 'base'
}

tasks.register('sayHello') {
    doLast {
        println('Hello from Gradle')
    }
}
~~~

The `plugins { ... }`, `tasks.register(...)`, and `doLast { ... }` blocks are not native Java syntax built into Gradle. They are Gradle APIs combined with Groovy syntax. When reading a script, distinguish:

| Component | Nature | Example |
| --- | --- | --- |
| Local Groovy variable | Scoped to script/closure; does not automatically become a `Project` property | `def message = 'hello'` |
| Built-in Gradle property | Name provided by a Gradle object | `project.name`, `project.version` |
| Extra property | Key/value added to an `ExtensionAware` object via `ext` | `project.ext.apiLevel = 2` |
| Build-environment project property | Configuration from `-P`, `gradle.properties`, etc. | `-PdeployEnv=staging` |
| Plugin-registered extension | Configuration object with its own API | `java { ... }` after applying the Java plugin |
| Plugin- or script-registered task | Named task object in the project | `tasks.named('help')` |

A short name like `version` or `release` can collide with built-in properties, extensions, or tasks. Therefore, when reading an important value, qualifying the owner explicitly—such as `project.ext.apiLevel`—is far more maintainable than a bare `apiLevel`.

## 3. Extra Properties: Declaring, Reading, and Updating

`ExtraPropertiesExtension` is an object attached to Gradle objects implementing `ExtensionAware`. It acts as a flexible key/value store; in Groovy, Gradle exposes the shorthand accessor `ext`.

**Standalone** example in `build.gradle`:

~~~groovy
plugins {
    id 'base'
}

ext {
    applicationCode = 'inventory'
    retryLimit = 3
    releaseEnabled = false
}

assert project.ext.applicationCode == 'inventory'
assert project.ext.get('applicationCode') == 'inventory'
assert project.ext['applicationCode'] == 'inventory'
assert project.applicationCode == 'inventory'

project.ext.retryLimit = 4
assert project.ext.retryLimit == 4
assert project.retryLimit == 4
~~~

All assertions must pass; they are evaluated during the **configuration** phase when Gradle reads the script. This is an example for learning syntax, not a reason to put confusing assertions into production build scripts.

There are three equivalent ways to declare an extra property:

~~~groovy
project.ext.color = 'blue'
project.ext['color'] = 'blue'
project.extensions.extraProperties.set('color', 'blue')
~~~

These assignments **create or update** an extra property named `color` on `project`. Once declared via `ext`, Groovy also allows assigning `project.color = 'green'`. However, arbitrarily assigning `project.unknownName = 'value'` before any such property exists can fail; the explicit way to create it is `project.ext.unknownName = 'value'`.

An `ext` value can be a String, Integer, Boolean, List, Map, or any object. That convenience is also its weakness: **Gradle does not enforce a type contract per key** and cannot guarantee types everywhere a key is consumed.

### 3.1. Checking Existence Before Reading

~~~groovy
ext.optionalLabel = null

assert ext.has('optionalLabel')          // property exists
assert ext.get('optionalLabel') == null   // its value is null
assert !ext.has('notDefined')             // property does not exist
~~~

With `ext`, `has('name')` is the explicit way to verify *whether a key has been declared*. Do not use `get('name') == null` or `if (ext.name)` to distinguish a missing key, a `null` value, and a `false` value: they are distinct cases.

When accessing a nonexistent key:

- `ext.get('missing')` throws `ExtraPropertiesExtension.UnknownPropertyException`.
- `ext.missing` uses Groovy syntax and can throw `groovy.lang.MissingPropertyException`.
- `project.findProperty('missing')` returns `null` if not found after checking Project property scopes; it does not search `ext` alone.

If you only want to check an **extra property on the current object**, use `project.extensions.extraProperties.has('name')`. `project.hasProperty('name')` searches a broader scope and can return `true` for built-in properties, extensions, or tasks.

### 3.2. `ext.properties` Is Not a Writable Map

~~~groovy
project.ext.featureFlag = true

def snapshot = project.ext.properties
snapshot.featureFlag = false

assert project.ext.featureFlag == true
~~~

`ext.properties` returns a **detached Map copy**. Mutating that Map does not update `ExtraPropertiesExtension`. To change the real value, assign via `project.ext.featureFlag = false` or call `set('featureFlag', false)`.

## 4. Scope: Local Variables, `Project`, `Task`, and `rootProject`

`def localFlag = true` defines a Groovy variable in its enclosing code region. It does not automatically appear in `project.ext`, is not guaranteed visible to other scripts, and is not propagated down to subprojects.

By contrast, `project.ext.flag = true` stores the entry on the `Project` object. Inside a task or extension configuration block, `ext` is not necessarily `project.ext`: the closure's delegate may be the object currently being configured.

Example distinguishing the owner:

~~~groovy
// root build.gradle
project.ext.teamName = 'backend'

tasks.register('checkScope') {
    ext.taskNote = 'Attached only to task checkScope'

    // At configuration: explicitly read Project and Task
    assert project.ext.teamName == 'backend'
    assert ext.taskNote == 'Attached only to task checkScope'
}
~~~

Inside the task configuration closure, `ext.taskNote` attaches to the **Task**, while `project.ext.teamName` belongs to **Project**. Avoid writing bare `teamName` when multiple scopes can cause confusion. Also do not read `task.ext` inside `doLast` merely to pass a parameter into a task: accessing extra properties at execution time carries compatibility risks with newer Gradle versions.

### 4.1. Reading Root Properties from a Subproject

In multi-module projects, legacy code may rely on looking up properties on parent projects:

~~~groovy
// Root build.gradle
rootProject.ext.sharedLabel = 'common'

// app/build.gradle — explicit lookup of owner
def label = rootProject.extensions.extraProperties.get('sharedLabel')
~~~

Historically, Groovy DSL allowed certain parent/root properties to be looked up implicitly from child projects. **Gradle 9.6 deprecated implicit property/method lookups on parent projects**, targeting removal in Gradle 10 and unsupported under Isolated Projects. When maintaining legacy code, do not rely on an unqualified `sharedLabel`; identify the source explicitly.

`rootProject.ext.sharedLabel` makes intent clearer, yet **reading/mutating another `Project` object can still be incompatible with Isolated Projects**. For configuration shared across modules long-term, migrate to convention plugins, extensions, or properties/providers declared per project via Gradle-supported mechanisms, avoiding arbitrary cross-project access in `allprojects`/`subprojects`.

## 5. How Do Extra Properties Differ from `-P`/`gradle.properties`?

This is one of the subtlest sources of bugs.

| Mechanism | Where the value comes from | Appropriate access |
| --- | --- | --- |
| Extra property on Project | `project.ext.key = value` in build logic | `project.extensions.extraProperties.get('key')`, `ext.key` |
| Gradle project property from environment | `-Pkey=value`, `gradle.properties`, or `ORG_GRADLE_PROJECT_*` / corresponding system properties | `providers.gradleProperty('key')` |
| `Project.findProperty('key')` | Searches **dynamic Project model**: built-in properties, extra properties, extensions, tasks, and possibly parents depending on version | `project.findProperty('key')` returns Object or null |
| Plain Groovy variable | `def key = ...` inside a script/closure | Used directly per lexical scope |

Example `gradle.properties` at root:

~~~properties
buildMode=local
~~~

In `build.gradle`, values from **Gradle property sources** should be read lazily:

~~~groovy
def buildModeProvider = providers.gradleProperty('buildMode').orElse('dev')

tasks.register('printMode') {
    def mode = buildModeProvider
    doLast {
        println('mode=' + mode.get())
    }
}
~~~

At the root project, running:

~~~bash
./gradlew -q printMode
./gradlew -q printMode -PbuildMode=ci
~~~

prints `mode=local` and `mode=ci` respectively from the task. Output may include additional environment/Gradle warnings if the runner emits any; these two lines are the task's output. The `-P` flag supplies a **project property**, which is not the same as creating an `ext` entry in script code.

**Important:** `providers.gradleProperty('key')` searches **build-environment Gradle property sources**; it **does not search dynamic extra properties** created via `project.ext.key`, nor does it search Project extensions or tasks. Therefore, with `ext.buildMode = 'custom'`, do not assume `providers.gradleProperty('buildMode')` will return `custom`. Conversely, `findProperty('buildMode')` can read that extra property.

If you intentionally set an extra property **with the same name** as `-PbuildMode=ci`, dynamic lookup and the provider can yield different results because an explicitly assigned extra property takes precedence in the Project model, whereas the Provider API reads build-level sources. Avoid reusing the same name for two mechanisms with different meanings. Use clear names, keep a consistent data source, and decide intentionally whether `-P` should be able to override it.

## 6. What Is a Script Plugin and When Does It Run?

A Groovy DSL **script plugin** is a `.gradle` file containing build logic; a build script can apply it with:

~~~groovy
apply from: "$rootDir/gradle/reports.gradle"
~~~

When `apply from:` executes during the **configuration phase**, Gradle evaluates the referenced script **in the context of the target object it is applied to**, typically the calling build script's `Project`. Hence the script can access `project`, `tasks`, `repositories`, or configure existing extensions of that project.

Script plugins differ from these concepts:

- **Binary plugin** (`Plugin<Project>`): a typed component with a class and clear API; can be packaged, tested, and distributed.
- **Precompiled script plugin**: a DSL script compiled into a plugin, typically located in `buildSrc` or an included build `build-logic`; applied by plugin ID.
- **`plugins { id 'java' }`** in a build script is the declarative plugin DSL; it is **not equivalent** to `apply from:` and is not a place to load arbitrary Gradle scripts.

In modern Gradle, `plugins { ... }` is restricted to project build scripts, settings scripts, and supported precompiled script plugin contexts; **do not put a `plugins { }` block inside a regular script plugin loaded with `apply from:`**. If a script plugin needs a plugin to be present, declare that plugin in the main build script or migrate the logic to a convention plugin. The imperative `apply plugin: 'java'` call still exists for legacy code, though `plugins { id 'java' }` in the main build script is generally clearer.

Gradle **does not recommend scaling long-term build logic organization with `apply from:`**. It remains useful for understanding existing projects or small experiments; once logic becomes shared conventions, prefer precompiled script plugins or binary plugins.

## 7. Complete Example: Passing Extra Properties to a Script Plugin

This example only needs a Gradle project **with the Wrapper**—no external libraries or Java sources. Create these exact files:

~~~text
groovy-dsl-demo/
├── gradlew
├── gradlew.bat
├── settings.gradle
├── build.gradle
└── gradle/
    ├── wrapper/
    │   ├── gradle-wrapper.jar
    │   └── gradle-wrapper.properties
    └── report.gradle
~~~

### Step 1 — `settings.gradle`

~~~groovy
rootProject.name = 'groovy-dsl-demo'
~~~

### Step 2 — `build.gradle`

~~~groovy
plugins {
    id 'base'
}

ext {
    appCode = 'inventory'
    retryLimit = 3
}

apply from: "$rootDir/gradle/report.gradle"
~~~

`ext { ... }` declares two extra properties on the root Project **before** loading `report.gradle`. Using `$rootDir` keeps the script path explicit even when referenced from another directory; in multi-module projects, still ensure the right project receives the script.

### Step 3 — `gradle/report.gradle`

~~~groovy
import org.gradle.api.GradleException

def values = project.extensions.extraProperties

if (!values.has('appCode') || !values.has('retryLimit')) {
    throw new GradleException(
        'Missing required extra properties: appCode or retryLimit'
    )
}

def code = values.get('appCode').toString()
def retries = values.get('retryLimit') as Integer

tasks.register('showBuildConfig') {
    // Capture values at task configuration time.
    def codeForTask = code
    def retriesForTask = retries

    // buildMode is an environment Gradle property, not ext.
    def modeForTask = project.providers
        .gradleProperty('buildMode')
        .orElse('local')

    doLast {
        println('appCode=' + codeForTask)
        println('retryLimit=' + retriesForTask)
        println('buildMode=' + modeForTask.get())
    }
}
~~~

This code runs on a Gradle version compatible with your machine's JDK. It intentionally reads `ext` and creates the `Provider` **during the task's configuration phase**, so `doLast` only uses the captured scalars and `Provider`. This avoids a common anti-pattern: accessing `project.ext` directly inside a task action. The example is for learning; caching, input/output configuration, and long-term reusability of any script plugin must still be checked against your project's Gradle version.

### Step 4 — Run and Verify

On Linux/macOS, in the root directory:

~~~bash
./gradlew -q showBuildConfig
./gradlew -q showBuildConfig -PbuildMode=ci
~~~

Output **printed by this task** on the first command:

~~~text
appCode=inventory
retryLimit=3
buildMode=local
~~~

The second command prints:

~~~text
appCode=inventory
retryLimit=3
buildMode=ci
~~~

`appCode` and `retryLimit` are extra properties from the main script; `buildMode` comes from the Gradle Provider API and can be overridden with `-P`. There is no `gradle.properties` in the example, so `orElse('local')` supplies the default. On Windows, run `gradlew.bat -q showBuildConfig` (Command Prompt) or `.\gradlew.bat -q showBuildConfig` (PowerShell).

Try moving the `apply from:` line **above** the `ext { ... }` block: the script plugin checks `has` when applied and will fail reporting both keys missing. This is simple proof that **evaluation order** affects script plugins and dynamic configuration.

You do not need to reorder lines in a real production project to test this; reproduce it in a separate demo project.

## 8. How Do Script Plugins Receive Values? Understanding Configuration Order

In the example above, Gradle steps through these logical stages:

~~~text
Read settings.gradle
         │
         ▼
Evaluate build.gradle
         │
         ├── apply base plugin
         ├── declare project.ext.appCode / retryLimit
         └── apply from: gradle/report.gradle
                     │
                     ├── read project.ext
                     ├── validate required keys
                     └── register task showBuildConfig
                               │
                               ▼
                      select tasks to run
                               │
                               ▼
                   configure requested task
                               │
                               ▼
                    execute task's doLast
~~~

`tasks.register` registers the task under configuration avoidance; the task configuration closure may only execute when the task is requested or needs configuration. Do not confuse **applying the script plugin** with **running `doLast`**.

Whenever changing ordering or adding logic that mutates `ext` values, ask yourself:

1. **Who owns the key?** Root's `project.ext`, module's `project.ext`, or `task.ext`?
2. **Who declares it first?** Has the main script already set `ext.foo` when the plugin begins reading?
3. **Who modifies it later?** Does another plugin or script overwrite the key?
4. **When does the task capture the value?** During configuration or by reading `Project` at execution?
5. **Which source does the key come from?** `-P`/`gradle.properties` or a dynamic extra property?

For maintainability, put declarations in obvious places and avoid mechanisms where one script "secretly" mutates dozens of properties that readers cannot trace.

## 9. Multiple Modules: Avoiding Implicit Dependencies and Name Collisions

Suppose there are `:app` and `:library`:

~~~groovy
// settings.gradle
rootProject.name = 'example'
include 'app', 'library'
~~~

Each project has its own extensions, tasks, and extra properties. To apply the same script to both modules:

~~~groovy
// app/build.gradle (example for app module only)
plugins {
    id 'base'
}

ext.appCode = 'app'
ext.retryLimit = 2
apply from: "$rootDir/gradle/report.gradle"
~~~

~~~groovy
// library/build.gradle (example for library module only)
plugins {
    id 'base'
}

ext.appCode = 'library'
ext.retryLimit = 4
apply from: "$rootDir/gradle/report.gradle"
~~~

In each module, the script is applied with **the current project** as its target and registers `showBuildConfig` in that project. You can run `./gradlew -q :app:showBuildConfig` and `./gradlew -q :library:showBuildConfig` to target the exact task paths.

This example illustrates **repeating script plugin logic**, not a recommended architecture for a large number of modules. When modules share a set of conventions, creating a convention plugin so each module applies a plugin ID is clearer and supports moving toward Isolated Projects.

Avoid overly generic `ext` key names like `version`, `name`, `java`, `test`, or `build`, as they can collide with Project properties, extensions, or tasks. Use specific names (`releaseChannel`, `serviceCode`) and define required keys transparently.

## 10. Major Limitations of Dynamic Configuration

### 10.1. Weak Type Checking and Late Error Detection

Groovy allows arbitrary values:

~~~groovy
ext.timeoutSeconds = '30'
~~~

Another snippet assumes it is an Integer:

~~~groovy
def timeout = project.ext.timeoutSeconds as Integer
~~~

Type casting depends on actual runtime data when the script is evaluated; a typo in a key name or a non-numeric value only fails during configuration. Across many modules, the error site can be far from where the key was declared. A **typed extension** with `Property<Integer>` or `Property<String>` gives Gradle clear types, conventions, and validation.

### 10.2. Closures Have `delegate`, `owner`, and Dynamic Name Lookup Rules

In `build.gradle`:

~~~groovy
ext.descriptionText = 'Project description'

tasks.register('example') {
    ext.descriptionText = 'Task description'
}
~~~

These two values are not the same: one belongs to Project, the other to Task. Without an explicit `project` or `ext` qualifier, Groovy may resolve names against a different `delegate`/`owner` than the reader expects. Use `project.extensions.extraProperties`, `tasks.named(...)`, and explicit configuration APIs to reduce ambiguity.

### 10.3. Order Dependencies and `afterEvaluate`

Working around "missing property" errors with `afterEvaluate { ... }` usually just **shifts execution timing** without clarifying configuration relationships. It can create unpredictable callback chains, plugin order sensitivity, and poor compatibility with modern configuration mechanisms.

If you need to wait for a specific plugin to appear, use a plugin-targeted callback:

~~~groovy
plugins.withId('java') {
    tasks.named('jar') {
        archiveBaseName.set('demo-artifact')
    }
}
~~~

This block runs once the `java` plugin has been applied; the `jar` task is configured lazily. It is an appropriate **snippet** inside a build script or Project-configuring plugin; the `jar` task exists when the Java plugin is applied, and logic targeting `jar` belongs inside this callback. You do not need `afterEvaluate` just to wait for a plugin ID.

### 10.4. Configuration Cost and Configuration Avoidance

Running expensive computations, accessing the filesystem/network, eagerly creating tasks, or eagerly resolving dependencies inside script plugins forces every Gradle invocation to pay configuration costs when the cache is cold. Review patterns like these:

- `tasks.create('x')` creates/configures a task immediately when not yet needed; `tasks.register('x')` is usually better.
- `tasks.getByName('x')` triggers task configuration; `tasks.named('x')` returns a `TaskProvider` for continued lazy configuration.
- `allprojects { ... }` and `subprojects { ... }` with cross-project access hinder the project isolation model.
- `afterEvaluate` and callbacks relying on late-mutated state obscure when values are computed.

Lazy configuration helps Gradle configure only what is needed; however, merely wrapping code in `tasks.register` does not by itself eliminate script plugin side effects or mistimed `Project` access.

### 10.5. Configuration Cache Cannot Arbitrarily Store/Restore Dynamic Objects

The Configuration Cache stores the configured task graph state to skip re-evaluating build scripts when inputs have not changed. To work reliably, task actions must not directly reference `Project`/`Gradle`/`Settings` or interact with extensions, conventions, and extra properties at execution time.

**Problematic legacy style** in `build.gradle`:

~~~groovy
ext.serviceCode = 'billing'

tasks.register('badReport') {
    doLast {
        // Avoid: accessing Project + extra property at task execution
        println(project.ext.serviceCode)
    }
}
~~~

**Improved version for a small example**:

~~~groovy
ext.serviceCode = 'billing'

tasks.register('betterReport') {
    // Capture plain data during task configuration phase
    def codeForTask = project.ext.serviceCode.toString()

    doLast {
        println(codeForTask)
    }
}
~~~

`betterReport` prints `billing`. However, for **production tasks with controlled, cacheable outputs**, model `@Input`, `@OutputFile`, and `Property<T>` on a **typed task class**; pass values through conventions/Providers and let the task use its own properties. Because printing to stdout produces no output files, the illustration above does not turn the task into one with "cacheable outputs."

For data coming from the build environment, use directly:

~~~groovy
tasks.register('printRegion') {
    def region = providers.gradleProperty('region').orElse('local')

    doLast {
        println(region.get())
    }
}
~~~

The `Provider` is created during configuration and read at execution; it reads `-Pregion`/`gradle.properties`, **not `ext.region`**. Test with `--configuration-cache` at least twice and inspect Gradle's report whenever adjusting build logic; do not rely on a single error-free run.

### 10.6. Trust, Source Control, and Security

A script plugin executes Groovy code with the privileges of the Gradle process. Loading scripts from uncontrolled paths or editing script files without review lets changes affect the entire build's configuration, dependencies, and tasks. Keep scripts in version-controlled repositories, review changes, and avoid downloading and executing code from untrusted URLs.

Shared extra properties are also easily misused to store secrets. Never commit passwords/tokens into `ext` or project `gradle.properties`; for credentials, use user/CI setup and Gradle's credential Provider APIs per plugin practices. Never print sensitive values to the console or feed them unnecessarily into task inputs/outputs.

## 11. When to Choose `ext`, Script Plugins, Convention Plugins, or Typed Extensions?

| Need | Approach | Reason |
| --- | --- | --- |
| A temporary, local value inside a script | `def localName = ...` | Clear scope, avoids bloating the Project model |
| Configuration value from CLI or CI | `providers.gradleProperty('name')`, `providers.environmentVariable('NAME')` | Lazy, with proper input tracking |
| Reading an extra property in a legacy project | `project.extensions.extraProperties.has/get` | Explicit name, scope, and missing-key handling |
| Tiny shared config in a legacy build | `apply from:` with a controlled path | Easy entry for existing code; limit expansion |
| A set of conventions across modules | Precompiled script plugin in `build-logic`/`buildSrc` | Has a plugin ID, clearer application and testing |
| Build logic needing strong types and tests | Binary plugin + typed extension/task | Clear API, better validation, versioning, and reuse |
| Optional value consumed by tasks | `Property<T>` or `Provider<T>`, declared as task inputs | Clearer types, lifecycle, and caching |

`ext` is not a "wrong" feature; it serves flexible extensibility. Problems arise when it is used as the primary configuration mechanism for an entire system without contracts on types, lifecycle, and value sources.

### 11.1. Upgrade Path from Script Plugins

If a repository has many `apply from: "$rootDir/gradle/quality.gradle"` lines:

1. Inventory the tasks, plugins, extensions, and `ext` keys configured by the script; record which modules need each part.
2. Separate **configuration registration** logic from **task execution** logic; remove `Project`/`ext` access from task actions.
3. Move shared configuration into convention plugins (`build-logic` or `buildSrc`), keeping typed APIs for shared configuration values.
4. Apply the plugin ID in each project's `plugins { ... }` block; avoid sharing dynamic state through cross-project callbacks.
5. Replace dynamically read `-P`/`gradle.properties` with appropriate Provider APIs; keep secrets out of source code.
6. Verify task paths, outputs, build tests, and `--configuration-cache` before and after migration.

You do not need to migrate all build logic in one commit; pick one well-bounded set of conventions and preserve behavior.

## 12. Diagnosing Common Errors

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `Could not get unknown property 'x'` or `MissingPropertyException` | Key missing, case mismatch, or wrong owner looked up | Use `ext.has('x')` on the right object; check declaration site and apply order |
| `project.findProperty('x') == null` even though a value seems set | Key undeclared, set to `null`, or wrong scope checked | Use `project.ext.has('x')` to distinguish existence from value |
| `-PbuildMode=ci` does not change the active value | Script reads an independent `ext` key or actively overwrites dynamic key | Use `providers.gradleProperty('buildMode')` for CLI overrides; avoid name collisions |
| `providers.gradleProperty('x')` is empty despite `ext.x` being set | Provider API does not search Project extra properties | Read `ext` explicitly or move config source to `gradle.properties`/`-P` |
| `Could not read script ...` | Wrong path in `apply from:` | Use an explicit path like `"$rootDir/gradle/report.gradle"` and verify the file exists |
| `Only Project and Settings build scripts can contain plugins {} blocks` | Put `plugins { }` inside a regular script plugin | Move plugin declarations into `build.gradle` or a convention plugin |
| `Task with name 'x' already exists` | Script applied multiple times or two plugins register task `x` | Find registration sources, consolidate conventions into one plugin, avoid duplicate application |
| Values change by module or by run | Implicit parent/project/task lookup; differing script order | Qualify owner, task path, and creation timing explicitly; remove implicit parent lookup |
| Configuration Cache reports `Project` used at execution time | `doLast` or `@TaskAction` accesses `project`, `ext`/extension | Switch to Providers/typed task inputs and task-owned state |
| Build configuration is slow even for a small task | Script plugin creates tasks/resolves eagerly or runs I/O at configuration | Use `tasks.register`, `tasks.named`/`configureEach`, remove unnecessary I/O, profile build |
| `ClassCastException` or failed type cast | `ext` value has unexpected type | Validate input data, add checks and typed extensions |
| Legacy build warns about parent project lookup | Implicitly using property/method on parent; deprecated in Gradle 9.6 | Qualify target explicitly where needed and design convention plugins avoiding cross-project access |

## 13. Practice Exercises with Evaluation Criteria

**Exercise A — distinguish local/extra/project properties.** In the demo project, add `def message = 'local'` and `ext.message = 'extra'`. Inspect `message` and `project.ext.message` during configuration. Explain why they are two differently scoped variables, and when bare-name lookup can mislead readers.

**Exercise B — optional feature level.** Replace `buildMode` with `-PfeatureLevel=2`; read via `providers.gradleProperty('featureLevel').map { it.toInteger() }.orElse(1)`, pass into task configuration, and print the value. Run with and without `-P`. If `-PfeatureLevel=abc` is passed, explicitly decide how invalid input should fail.

**Exercise C — avoid late configuration.** Take a snippet like `afterEvaluate { tasks.getByName('jar') ... }` from a legacy build, rewrite it using `plugins.withId('java') { tasks.named('jar') { ... } }`, and verify `jar` is still configured when the Java plugin is applied.

**Exercise D — verify Configuration Cache.** Run the same task twice with `--configuration-cache`. Inspect reports if Gradle flags problems, trace closures to see if any access `Project` at execution time, and fix with Providers/typed tasks. Do not judge "compatibility" solely from the task printing the expected text.

These exercises alter configuration inside **the demo project** and should be reverted afterward; do not experiment directly on production builds without review.

## 14. Key Takeaways

- `ext` attaches **dynamic key/values to an owning object**. Both declaration and reads should explicitly use `project.ext`, `task.ext`, or `extensions.extraProperties`.
- `has` checks key existence; `get` reads the value or throws if missing; `ext.properties` returns a detached Map.
- `project.findProperty/hasProperty` searches **the dynamic Project model**; `providers.gradleProperty` only searches **build-environment Gradle property sources**. They have different scopes.
- A `.gradle` script plugin is loaded via `apply from:`; **application order** and the target `Project` determine which keys/tasks are available.
- Limits of dynamic configuration include **missing type contracts, name collisions, order sensitivity, eager configuration, and risks when tasks access `Project` at execution time**.
- When logic becomes shared or long-lived, prefer **convention plugins + typed extensions/tasks + Provider API**, verify with Configuration Cache, and avoid implicit cross-project lookups.

## Official References

- [ExtraPropertiesExtension — Gradle API](https://docs.gradle.org/current/dsl/org.gradle.api.plugins.ExtraPropertiesExtension.html): `ext`, `get`, `set`, `has`, `properties` Map, and missing-key exceptions.
- [Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `-P`, `gradle.properties`, `providers.gradleProperty`, and differences from dynamic lookup.
- [Working with Plugins](https://docs.gradle.org/current/userguide/plugins.html): script plugins, `apply from:`, precompiled script plugins, plugin DSL.
- [Implementation Options for Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): choosing script, precompiled, or binary plugins.
- [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration lifecycle and caching requirements.
- [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): avoiding `Project`/extra properties at task execution.
- [Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html): deprecation of implicit parent lookup and limits on cross-project access.