# Gradle Lifecycle Hooks and Limits When Intervening in Configuration

## 1. Lesson objectives

Gradle lets you register **hooks/callbacks** to react as a build passes milestones in its lifecycle: before and after reading settings, before and after configuring a project, after all projects are configured, or when tasks execute. Hooks are useful for plugins, init scripts, observability tools, and certain configuration checks; used at the wrong time, they easily cause **incorrect configuration order, premature task creation, cross-project coupling, broken configuration caching**, or builds that only work on the author's machine.

After this lesson, you will be able to:

- Distinguish **initialization, configuration, and execution** and place hooks in the right phase.
- Understand the meaning of `beforeSettings`, `settingsEvaluated`, `projectsLoaded`, `lifecycle.beforeProject`, `lifecycle.afterProject`, `afterEvaluate`, `projectsEvaluated`, task graph callbacks, and task actions.
- Recognize the limits when a hook attempts to modify plugins, tasks, dependencies, repositories, or project state.
- Choose modern, lazy-friendly alternatives such as `pluginManager.withPlugin`, `tasks.register`, `tasks.named`, `configureEach`, `Provider`, and convention plugins.
- Verify results using a standalone example and two `--configuration-cache` runs.

**Guiding principle:** use hooks to observe or handle lifecycle milestones **when there is a specific reason**, while placing regular configuration in plugins/DSL and the lazy configuration model. "Running later" does not guarantee data will be more stable.

## 2. The three phases and what each hook actually sees

| Phase | Gradle performs | Available data | Key limits |
| --- | --- | --- | --- |
| **Initialization** | Reads init scripts, `settings.gradle(.kts)`, identifies root, subprojects, and included builds | `Settings`, project descriptors, project list once loaded | Do not assume tasks or extensions created by project plugins exist yet |
| **Configuration** | Reads build scripts, applies plugins, creates/registers tasks, computes task relationships | `Project`, extensions, task providers, dependency declarations | Plugin/project order affects availability; reading dependencies/tasks too early triggers eager configuration |
| **Execution** | Runs selected tasks and dependencies per the task graph | Declared task inputs/outputs and runtime info | Do not mutate project/task graph structure here; avoid accessing `Project` from task actions under configuration cache |

Typical flow **when configuration cache is not reused**:

```text
Initialization
  init script
      |
      +-- beforeSettings
      v
  settings.gradle(.kts) completes
      |
      +-- settingsEvaluated
      v
  Initialize Project objects
      |
      +-- projectsLoaded
      v
Configuration
  [beforeProject -> build.gradle(.kts) -> afterProject] per project
      |
      +-- projectsEvaluated
      v
  Determine task graph / selected tasks
      |
Execution
  Task actions (@TaskAction / doFirst / doLast) when tasks actually run
```

This is a **logical diagram**. Projects may be configured in parallel, on demand, or skipped when appropriate optimization features are enabled; cross-project order should not be a business contract. Configuration milestones may **not re-run** on a configuration cache hit. A callback registered **after its corresponding milestone has passed** generally cannot travel back in time to receive that event.

## 3. Reference table of common hooks/callbacks

| Hook / API | Where registered | When triggered | Purpose and caveats |
| --- | --- | --- | --- |
| `gradle.beforeSettings { ... }` | **Init script**, before settings | Before evaluating `settings.gradle(.kts)` | Early intervention in `Settings`. Placing it inside the settings script is already too late for that build. |
| `gradle.settingsEvaluated { ... }` | Init script or settings script, before settings finishes | After evaluating settings | Reads/verifies settings configuration results; should not be used to retroactively alter already-resolved plugin configuration |
| `gradle.projectsLoaded { ... }` | Init script or settings script | `Project` instances created, before build scripts | Knows the project structure, but cannot assume plugins/tasks are configured |
| `gradle.lifecycle.beforeProject { ... }` | Registered early enough, typically from init script/settings/plugin | Right before a project is evaluated | Observes or sets early defaults; newer API requiring a supporting Gradle Wrapper version |
| `gradle.lifecycle.afterProject { ... }` | Registered early enough | After a project finishes evaluation | Checks project configuration; avoid operations forcing other projects to configure synchronously |
| `project.beforeEvaluate { ... }` | Elsewhere with permission to register before the project is evaluated | Before that specific project is evaluated | Registering directly **inside the project's own build script** is usually too late; rarely needed |
| `project.afterEvaluate { ... }` | Build script or plugin, before the project finishes evaluation | After evaluating **one** project | Legacy API, prone to ordering dependencies; **not recommended for wiring tasks/properties/plugins** |
| `gradle.projectsEvaluated { ... }` | Registered in an early phase | After projects finish evaluation | Historically used for aggregation/validation; legacy callback hinders configuration cache |
| `gradle.taskGraph.whenReady { ... }` | Legacy build logic | Once the task graph has been computed | Graph-only inspection is a special need; do not mutate task dependencies/model too late; incompatible with configuration cache |
| `doFirst { ... }`, `doLast { ... }`, `@TaskAction` | Task configuration/declaration | When **the task is executed** | These are task actions, **not build-wide configuration hooks**; must declare inputs/outputs and avoid capturing `Project` |
| `gradle.buildFinished { ... }` | Legacy build logic | End of build | Deprecated/unsuitable for configuration cache; consider Flow API or build service/CI results |

**Version note:** lifecycle APIs and deprecation statuses change across Gradle versions. Check your actual version with `./gradlew --version` and consult documentation **for the exact Wrapper version**; do not assume every modern Gradle hook exists in an older Gradle build. In particular, do not copy the `gradle.lifecycle` API into an older repository without checking the version first.

## 4. Practice A — observing lifecycle order with an init script

This exercise intentionally uses hooks to **print illustrative logs**, not to alter build logic. It requires a Gradle version supporting `gradle.lifecycle.beforeProject/afterProject` and runs **without configuration cache** to observe all callbacks.

### 4.1. Demo structure

Create a Gradle build directory with Wrapper or use a temporary Gradle installation to initialize the Wrapper first:

```text
lifecycle-hooks-demo/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
├── trace.init.gradle
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

`settings.gradle`:

```groovy
rootProject.name = 'lifecycle-hooks-demo'
include 'app'
```

Root `build.gradle`:

```groovy
println "[configure] ${project.path}"
```

`app/build.gradle`:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.tasks.TaskAction

abstract class HelloTask extends DefaultTask {
    @TaskAction
    void sayHello() {
        println '[execute] Hello from :app:hello'
    }
}

println "[configure] ${project.path}"

tasks.register('hello', HelloTask) {
    group = 'learning'
    description = 'Minh họa execution sau configuration'
}
```

The `HelloTask` prints one line when running; it **does not need to reference `Project` inside `@TaskAction`**. The task declares no outputs because it only illustrates stdout and will re-run; it is not an artifact-producing task for output caching.

`trace.init.gradle`:

```groovy
gradle.beforeSettings { settings ->
    println '[beforeSettings]'
}

gradle.settingsEvaluated { settings ->
    println "[settingsEvaluated] ${settings.rootProject.name}"
}

gradle.projectsLoaded { controller ->
    println "[projectsLoaded] ${controller.rootProject.path}"
}

gradle.lifecycle.beforeProject {
    println "[beforeProject] ${path}"
}

gradle.lifecycle.afterProject {
    println "[afterProject] ${path}"
}

gradle.projectsEvaluated {
    println '[projectsEvaluated]'
}
```

Because an init script loads **before settings**, it can register `beforeSettings` in time. `lifecycle.beforeProject` and `lifecycle.afterProject` receive the project being configured as the receiver, so `path` can be read directly as shown in Gradle docs. The callbacks only log and do not mutate projects/tasks.

### 4.2. Run and compare

```bash
# Linux/macOS
./gradlew --no-configuration-cache --init-script trace.init.gradle -q :app:hello
```

```powershell
# Windows PowerShell
.\gradlew.bat --no-configuration-cache --init-script trace.init.gradle -q :app:hello
```

For **this demo build in normal, non-parallel configuration mode**, the relevant stdout looks like:

```text
[beforeSettings]
[settingsEvaluated] lifecycle-hooks-demo
[projectsLoaded] :
[beforeProject] :
[configure] :
[afterProject] :
[beforeProject] :app
[configure] :app
[afterProject] :app
[projectsEvaluated]
[execute] Hello from :app:hello
```

This is the **expected output pattern** when both root and app are configured sequentially. Additional Gradle messages outside the example (such as deprecation warnings, downloads, or daemon notices) depend on the environment. With parallel configuration or configuration-on-demand enabled, inter-project order or the set of configured projects may change. The invariants worth learning are: `beforeSettings` before settings; `projectsLoaded` before project evaluation; for each project, `beforeProject` before the build script body and `afterProject` after; `projectsEvaluated` before task actions.

If using an older Gradle missing `gradle.lifecycle`, the example will not compile/run verbatim: check the API docs for your exact version and upgrade the Wrapper via your project's workflow if needed. Do not silently replace callbacks with legacy listeners and claim equivalent configuration cache support.

### 4.3. Do not confuse hooks with task actions

`println` in `build.gradle` runs during **configuration**; `@TaskAction` in `HelloTask` runs during **execution** when the task is selected and not skipped. Invoking another task will not automatically run `:app:hello`, even though configuration callbacks may still appear. On a configuration cache hit, `[configure]` lines may disappear as well, yet the task action must still run normally according to the execution plan.

## 5. Where a hook is registered determines whether it runs

### 5.1. Init script: the earliest entry point

Init scripts run via `--init-script` or from the init script location in Gradle User Home, before settings evaluation. They fit cross-build observation or policies (such as controlled logging), though their scope is very broad and can easily make a CI build behave differently from a developer's machine.

- Want to listen to `beforeSettings`: register in an init script.
- Want to listen to `settingsEvaluated` or `projectsLoaded`: init script or somewhere before the event.
- Want to listen to `lifecycle.beforeProject` across all projects: register before the corresponding projects begin evaluation.

### 5.2. Settings script: time-bounded

`settings.gradle(.kts)` is already loaded when its script body runs. Therefore, writing `gradle.beforeSettings { ... }` **inside settings** cannot catch the `beforeSettings` milestone that already occurred for that build. Special blocks like `pluginManagement { ... }` must follow Gradle's syntax/rules to control plugin resolution **before** plugins are loaded. Do not wait until `settingsEvaluated` and then try to retroactively alter the repositories already used to resolve settings plugins.

If you need long-term standardization of settings configuration, consider a **Settings plugin**; if you need project conventions, use a **convention plugin** rather than ad-hoc init callbacks.

### 5.3. Inside a project build script: some milestones have passed

By the time a project's `build.gradle(.kts)` is running, `beforeEvaluate` for **that project itself** is no longer a future milestone. Registering `project.beforeEvaluate` there is usually useless. `afterEvaluate` can still run, though that does not make it a good default choice. For subprojects, when a root project or parent plugin registers callbacks on another project, results also depend on configuration order.

**There is no guarantee that `afterEvaluate` sees "all projects completely finished"**: it only means **one project** just finished evaluating; actions registered later or other plugins can still further mutate the configuration model.

## 6. Why is `afterEvaluate` often an anti-pattern?

Scenario example: a plugin wants to configure the `test` task provided by the `java` plugin. The legacy way is typically:

```groovy
// Anti-pattern example; not recommended to copy.
afterEvaluate {
    tasks.getByName('test').maxParallelForks = 2
}
```

Drawbacks:

1. If the `java` plugin is not applied, `test` does not exist.
2. `getByName` forces early retrieval/realization of the task; in large builds this increases configuration work.
3. The order of `afterEvaluate` callbacks depends on registration order; another plugin may read/mutate the value afterward.
4. Lazy task configuration registered late by another plugin may not be processed as expected.
5. Behavior relying on configuration callbacks can differ when configuration cache reuses the task graph.

Recommended approach for a project **that may apply the Java plugin**:

```groovy
import org.gradle.api.tasks.testing.Test

pluginManager.withPlugin('java') {
    tasks.withType(Test).configureEach {
        maxParallelForks = 2
    }
}
```

- `pluginManager.withPlugin('java')` runs the action when the plugin is applied; if the plugin was **already** applied, the action also executes to configure accordingly.
- `withType(Test).configureEach` configures tasks of type `Test` **only when each task is realized**, avoiding iterating over/realizing all tasks when registering the action.
- No need to wait for `afterEvaluate` to guess whether a task or plugin has appeared yet.
- This is a **configuration snippet that can be placed in a Groovy build script**; without the `java` plugin, the callback does not run and does not fail trying to fetch a non-existent `test` task.

If you are certain the Java plugin is applied directly in the same build script, you can use `tasks.named('test', Test) { ... }` to configure the exact task named `test`. With multiple test tasks, `withType(Test).configureEach` affects all tasks of that type; choose the right API for the scope you wish to configure.

## 7. When intervening in configuration, respect the boundaries

### 7.1. Do not "patch the task graph" at the last minute

Callbacks `gradle.taskGraph.whenReady` and `TaskExecutionGraphListener` arrive once the graph is already computed. Changing `dependsOn`, creating new tasks, changing outputs, or altering dependency structure at that moment can be ignored, non-deterministic, or incompatible with configuration cache. Declare task relationships using **`dependsOn`, `mustRunAfter`, `shouldRunAfter`, and `finalizedBy`** when configuring the model.

- `dependsOn`: dependency relationship; the target task is pulled into the graph and runs before the dependent task.
- `mustRunAfter`: ordering constraint if both tasks are already present; **does not pull a task into the graph by itself**.
- `shouldRunAfter`: soft ordering preference; Gradle may disregard it when there is a valid scheduling reason.
- `finalizedBy`: declares a finalizer task per Gradle rules; not a substitute for a "build-wide callback".

Example of a task graph **declared directly during configuration**:

```groovy
tasks.register('checkData') {
    doLast {
        println 'Data checked'
    }
}

tasks.register('publishData') {
    dependsOn(tasks.named('checkData'))
    doLast {
        println 'Data published'
    }
}
```

```bash
./gradlew -q publishData
```

Stdout of the two tasks in this example in order:

```text
Data checked
Data published
```

This is an example illustrating task relationships. For production tasks creating files/uploading artifacts, you must also declare inputs/outputs, validate, and handle errors; do not turn these tasks into a real release pipeline with just two `println` statements.

### 7.2. Do not resolve dependencies and realize tasks prematurely

During configuration, operations like `configurations.runtimeClasspath.files`, `resolvedConfiguration`, `tasks.getByName`, `tasks.all`, or calling `TaskProvider.get()` can pull work forward that belongs later, slowing down builds or breaking cacheability.

Prefer:

- `tasks.register('name', Type) { ... }` instead of `tasks.create`.
- `tasks.named('name') { ... }` to configure a task whose name is already known.
- `tasks.withType(Type).configureEach { ... }` for multiple tasks of the same type.
- `configurations.configureEach { ... }` or `configurations.named(...) { ... }` to configure dependency configurations lazily.
- `Provider.map/flatMap` and `Property.set(provider)` to wire values without forcing immediate evaluation.

**The right time** to resolve artifacts is when Gradle needs valid dependencies for a task; do not solve configuration ordering issues with a `.files` call inside `afterEvaluate`. With configuration cache, Gradle may evaluate some dependency state while storing the graph, but that is the engine's job, not an invitation for build scripts to resolve eagerly.

### 7.3. Do not treat other projects like global variables

In multi-project builds, patterns like `subprojects { ... }`, `allprojects { ... }`, or accessing `project(':other')` to mutate another project create cross-project configuration coupling. That hinders **Isolated Projects**, parallel configuration, and cache reuse. For shared logic, prefer convention plugins **applied by each project itself**; exchange data through dependencies/task inputs/outputs or supported models/providers, rather than mutating another `Project` inside a callback.

If logic truly must run before/after every project, consult `gradle.lifecycle.beforeProject/afterProject` in your Gradle version and restrict the action to touch only the passed project. Even the newer lifecycle API does not make arbitrary cross-project operations safe.

### 7.4. Do not let configuration determine runtime data in untrackable ways

Calling `System.getenv('TOKEN')`, reading arbitrary files, or spawning subprocesses directly in configuration can make builds unreproducible, hard to cache, or accidentally leak data. Prefer `providers.gradleProperty(...)`, `providers.environmentVariable(...)`, and `providers.fileContents(...)` when inputs are needed; declare them as inputs on the appropriate task. Do not print secrets to logs from hooks.

Runtime inputs belong to task actions. Register hooks only to read essential configuration information, without performing side-effecting operations such as writing/modifying files, opening network connections, or updating external state on every configuration.

## 8. Practice B — shifting logic to Providers and typed tasks

If a task needs a configuration value that users can change, use `Property<T>` / `Provider<T>` to pass the value **from configuration to execution**; the task owns its inputs. The example is a **standalone** Groovy DSL `build.gradle` (use in a separate demo project or under controlled changes):

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintNotice extends DefaultTask {
    @Input
    abstract Property<String> getNotice()

    @TaskAction
    void printNotice() {
        println notice.get()
    }
}

tasks.register('printNotice', PrintNotice) {
    notice.set(
        providers.gradleProperty('notice').orElse('Xin chào Gradle')
    )
}
```

```bash
./gradlew -q printNotice
./gradlew -q printNotice -Pnotice="Chao tu CI"
```

Stdout on run 1:

```text
Xin chào Gradle
```

Stdout on run 2:

```text
Chao tu CI
```

For this task, `notice` is an **input annotated with `@Input`** and the action reads only the task's own property. `providers.gradleProperty` lets Gradle manage the value source; when the property changes, configuration inputs are tracked via Gradle's mechanism. There is no need for `afterEvaluate` to "wait for the user to finish configuring".

Do not confuse Gradle Provider API's `Property<T>` with `ext.someKey` or `gradle.properties`: they may relate in value, yet how they are declared, lazily evaluated, and checked as inputs differs. For file-producing tasks, you must also declare `@OutputFile`/`@OutputDirectory`, corresponding file inputs, and deterministic processing.

## 9. Configuration Cache changes the contract of lifecycle hooks

**Configuration cache** stores configuration/task graph state; subsequent runs with the same requested tasks and unchanged configuration inputs can **skip configuration**. It is independent of the **build cache** for task outputs.

| During run | Initialization / configuration | Task execution |
| --- | --- | --- |
| Configuration cache disabled | Configures build normally on every run | Selected tasks execute or are skipped per task rules |
| Enabled, **cache miss** | Recomputes configuration, checks graph storability; configuration callbacks may run | Gradle uses the computed/saved graph and runs tasks |
| Enabled, **cache hit** | Reloads saved graph; **does not re-run** corresponding configuration callbacks | Task actions of tasks needing execution are still invoked |

Consequence: **do not place actions that must happen on every build inside `afterEvaluate`, `projectsEvaluated`, `taskGraph.whenReady`, or build listeners**. Under configuration cache, legacy listeners such as `BuildListener`, `gradle.buildFinished`, `gradle.projectsEvaluated`, or `TaskExecutionListener` may fail as unsupported or not be invoked when the cache is reused. Only use a newer hook when **the Gradle version documentation confirms** suitability; do not infer from method names.

To catch real issues, on a **build containing the logic to test and without loading `trace.init.gradle` from Practice A**, run twice:

```bash
./gradlew --configuration-cache :app:hello
./gradlew --configuration-cache :app:hello
```

On the first run, you may see Gradle store a cache entry. On the second run, if inputs are unchanged and the build is compatible, Gradle reports reusing the entry; the `[configure]` lines for root/app from the example may no longer appear because build scripts are not re-evaluated, yet `[execute] Hello from :app:hello` still prints when the task executes. If Gradle does not reuse the entry, read the invalidation reason.

You can run separately:

```bash
./gradlew help --configuration-cache --warning-mode all
```

When a configuration cache error occurs, open the report linked by Gradle in the output (usually under `build/reports/configuration-cache/`), identify the root plugin/script/callback, fix it, and re-run. Avoid permanently enabling "ignore/warn problems" to bypass errors; it can cause the cache to store invalid state. Nor does `--dry-run` replace compatibility testing with real execution.

If you need logging after each task finishes, Gradle recommends considering a **Build Service** combined with `OperationCompletionListener`. If you need to react at the end of the entire build, modern Gradle provides **FlowAction/FlowScope** (some APIs are still incubating), or let the CI system read the exit code and test reports. That is advanced plugin engineering and cannot be replaced by merely renaming `buildFinished`.

## 10. Comparing hook choices against standard configuration solutions

| Problem | Error-prone approach | Better approach |
| --- | --- | --- |
| Wait for Java plugin then configure Test tasks | `afterEvaluate { tasks.getByName('test') ... }` | `pluginManager.withPlugin('java')` + `withType(Test).configureEach` |
| Create tasks only when needed | `tasks.create`, iterate `tasks.all` | `tasks.register` and `TaskProvider` |
| Read property after script runs | Read `ext`/mutable variables in `afterEvaluate` | `Property<T>` / `Provider<T>`, wire values during configuration |
| Add build/publish ordering | Mutate `dependsOn` in `taskGraph.whenReady` | Declare `dependsOn`/`finalizedBy` at configuration time |
| Share configuration across multiple projects | Root arbitrarily mutates `subprojects` | Convention plugin applied by each project |
| Read environment variables | `System.getenv` across callbacks | `providers.environmentVariable`, declared task inputs |
| Run an action at the end of build | Legacy `buildFinished` listener | Flow action/build service or CI orchestration |
| Inspect setup/config milestones | Log hooks in production build | Temporary init script for diagnostics, run without cache |
| Detect missing configuration | Multiple `afterEvaluate` blocks patching the model | Validate early, declare requirements explicitly, use providers; only use minimal validation hooks when mandatory |

## 11. Common errors and how to investigate

### Error 1 — "Registered `beforeEvaluate` yet the callback never ran"

Usually caused by registering inside the project's own build script, when the "before evaluate" event has already passed. Place the callback **where it runs earlier**, though consider whether a hook is truly needed or configuration can sit directly in a plugin/build script.

### Error 2 — `afterEvaluate` reports task does not exist

The plugin has not been applied, the task has not been registered, or the callback ran in an unexpected order. Do not solve this by stacking more `afterEvaluate` layers. Switch to `pluginManager.withPlugin`, `tasks.named`, or `configureEach`; verify task paths with `./gradlew tasks --all`.

### Error 3 — Hook logs vanish on the second run

A configuration cache hit reused the graph: no configuration callbacks needed to re-run. This may be **correct** behavior. If logic must run on every invocation, put it in the task model, an appropriate Build Service/Flow API, or CI instead of a configuration hook.

### Error 4 — Build breaks when `--configuration-cache` is enabled

Common causes include unsupported legacy listeners, task actions capturing `Project`/`Gradle`, or reading runtime/external state contrary to contract. Inspect the Gradle report and check the flagged API; move logic into task inputs/providers or supported listeners.

### Error 5 — Configuration order differs between local and CI

Builds may configure projects in parallel or use Isolated Projects; callbacks mutating another project's state cause races or isolation violations. Replace with per-project convention plugins and explicitly declared task dependencies.

### Error 6 — Hooks make builds very slow

Callbacks containing `tasks.all`, `getByName`, eager configuration resolution, or iterating over all projects force massive object/graph realization. Measure using build profiling/scans per project policy, reduce eager APIs, use `configureEach`/`Provider`, and check cache hit rates.

### Error 7 — Configuration "succeeds" yet tasks produce wrong outputs

Tasks read undeclared inputs, rely on values accidentally mutated by hooks, or actions have uncontrolled side effects. Declare `@Input`, `@InputFiles`, `@OutputFile`, define inter-task dependencies, test cache hits, and run from a clean demo directory to verify reproducibility.

## 12. Checklist before adding a lifecycle hook to a codebase

1. **Am I trying to observe or mutate?** For normal task/plugin/property changes, look for direct configuration APIs first.
2. **When does the hook fire?** Has that milestone already passed when the registration code runs?
3. **Does the callback have visibility into the right object?** `Settings`, `Project`, `TaskProvider`, and `Task` are not interchangeable.
4. **Is another project being accessed/mutated?** Can it be replaced by a convention plugin or task dependency?
5. **Is there eager task realization, dependency resolution, or network/file I/O during configuration?**
6. **If configuration cache hits, is behavior still correct?** Is any per-invocation work trapped inside a configuration callback?
7. **Across different plugins or Gradle versions, does the API still exist and work?** Verify against the Gradle Wrapper.
8. **Under parallel execution/CI, is the logic deterministic and free of secret leaks?**
9. **Can it be verified with a small test and two `--configuration-cache` runs?** Do not look solely at "BUILD SUCCESSFUL" on the first run.
10. **Does the hook deliver real value beyond the complexity it adds?** Keep intervention points minimal and document the rationale clearly.

## 13. Key takeaways

- Lifecycle hooks **differ** from task dependencies and task actions: hooks react to build milestones; the task model determines the work, relationships, and data.
- **`beforeSettings` must be registered before settings**; `beforeProject` before project evaluation; `afterProject` after project evaluation; `projectsEvaluated` after project evaluations but before execution.
- **`afterEvaluate` is an exception**, not a universal fix for every ordering bug. For plugins and tasks, use `withPlugin`, `register`, `named`, `configureEach`, and `Provider`.
- **Configuration cache can skip all of configuration** on a cache hit; legacy listeners may not be supported.
- In multi-project builds and Isolated Projects, avoid callbacks touching other projects; shared configuration belongs in convention plugins.
- For execution-time/build-end behavior, declare tasks and inputs/outputs or use supported observation mechanisms like Build Services, Flow API, and CI.

## Official documentation

- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): three phases, timeline, lifecycle API, listeners, build services, flow actions.
- [Gradle — General Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): why to avoid `afterEvaluate`, preferring lazy properties and `pluginManager.withPlugin`.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `configureEach`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): cache miss/hit and lifecycle changes.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): incompatible APIs/callbacks and task input modeling.
- [Gradle — Adopting the Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_adoption.html): replacing unsupported listeners, opening reports to fix issues.
- [Gradle — Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html): access boundaries between projects.
