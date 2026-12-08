# Groovy DSL and Kotlin DSL: How to Choose and Read Documentation

## 1. Two DSLs Solving the Same Problem

Gradle is a build automation tool: applying plugins, declaring library repositories, managing dependencies, configuring tasks, running tests, and packaging applications. **Groovy DSL** and **Kotlin DSL** are two ways of writing *build scripts* to drive the same Gradle model and the same plugin/API system; they do not dictate whether the application itself is written in Java, Groovy, or Kotlin.

- **Groovy DSL:** scripts using Groovy syntax, typically in `build.gradle` and `settings.gradle`.
- **Kotlin DSL:** scripts using Kotlin syntax, typically in `build.gradle.kts` and `settings.gradle.kts`. The `.gradle.kts` extension indicates a Gradle Kotlin script; it does not mean the application must use Kotlin.
- **Gradle Wrapper:** `gradlew` / `gradlew.bat` ensures the whole team uses the Gradle version declared in `gradle/wrapper/gradle-wrapper.properties`. This version affects the actual syntax and APIs available.

In a multi-module project, some modules may use Groovy DSL while others use Kotlin DSL. Even so, each project directory should maintain **one clear primary build script** (`build.gradle` or `build.gradle.kts`), avoiding two files with overlapping roles that cause confusion.

## 2. Syntax Differences to Remember When Reading

| Aspect | Groovy DSL | Kotlin DSL | What to Understand |
| --- | --- | --- | --- |
| Applying the Java plugin | `id 'java'` | `id("java")` or `java` | Same plugin ID; Kotlin provides concise accessors for several core plugins. |
| Strings | `'abc'` or `"abc"` | `"abc"` | Kotlin does not use single quotes for string literals. |
| Function calls | `mavenCentral()`, `implementation 'g:a:v'` | `mavenCentral()`, `implementation("g:a:v")` | Groovy allows omitting parentheses in many calls. |
| Property assignment | `group = 'org.demo'` | `group = "org.demo"` | Match the exact property type; for Gradle's `Property<T>`, `.set(...)` is often the explicit and compatible way. |
| Named arguments | `exclude group: 'g', module: 'm'` | `exclude(group = "g", module = "m")` | Kotlin syntax uses `=`; do not copy Groovy's `:`. |
| Variable declarations | `def message = 'hi'` | `val message = "hi"` | Kotlin distinguishes `val` (read-only reference) from `var`. |
| Block configuration | `tasks.register('hello') { ... }` | `tasks.register("hello") { ... }` | Groovy uses closures; Kotlin uses lambdas with receivers / DSL APIs. |
| Name/type checking | Flexible, with dynamic lookup at script runtime | Type checking and API autocomplete when compiling the script | Kotlin can catch name/type errors earlier, though it still depends on plugins and declaration style. |

In both DSLs, **plugin names, configurations, tasks, and Maven coordinates** normally remain unchanged. For example, `implementation` still refers to the configuration used to declare dependencies; only the call syntax differs.

## 3. A Runnable Example in Both Syntaxes

Create a Gradle project directory with the Wrapper, and choose **one** of the two scripts below to place in the root directory. The example uses the `java` plugin and a simple task, requiring no Java source files.

**Option A — `build.gradle` (Groovy DSL)**

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

tasks.register('chao') {
    group = 'learning'
    description = 'Example of a Gradle task'
    doLast {
        println 'Xin chào Gradle!'
    }
}
```

**Option B — `build.gradle.kts` (Kotlin DSL)**

```kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

tasks.register("chao") {
    group = "learning"
    description = "Example of a Gradle task"
    doLast {
        println("Xin chào Gradle!")
    }
}
```

Run from the directory containing the Wrapper:

```bash
# Linux/macOS
./gradlew chao --console=plain
```

```powershell
# Windows PowerShell
.\gradlew.bat chao --console=plain
```

In both options, the task prints the exact line `Xin chào Gradle!` (in addition to this line, Gradle may display task names and build information). `tasks.register(...)` registers the task lazily; `doLast { ... }` is the action executed when the task runs. Writing in Groovy or Kotlin does not change the task's goal.

When Java dependencies and JUnit 5 tests are needed, you can **append** the equivalent snippets below to the corresponding script (assuming the Java plugin and `mavenCentral()` are present as above):

**Groovy DSL**

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Kotlin DSL**

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

The two snippets add the same dependency and configure the `test` task to use JUnit Platform. They do not yet include test classes; you need to create tests under `src/test/java` to have actual tests to run. The dependency version is illustrative only: in real projects, prefer versions that have been vetted and managed centrally.

## 4. How to Choose a DSL

| Context | Practical Choice | Why |
| --- | --- | --- |
| Existing stable project with `build.gradle` and scripts/plugins relying on dynamic Groovy behavior | Keep Groovy DSL when there is no clear reason to migrate | Minimizes migration cost, risks with plugins interacting with closures, and team retraining. |
| New project, team familiar with Kotlin/good IDE support, wanting API autocomplete and type checking | Consider Kotlin DSL | Strong autocomplete, API navigation, and refactoring in IDEs with Gradle integration. |
| New project, but team only knows Groovy or plugin docs are mostly written in Groovy | Groovy DSL remains reasonable | Learning curve and maintainability matter more than script language choice. |
| Multi-module project wanting a gradual migration | Migrate one script/module at a time after testing | Gradle allows mixing both DSLs in the same build; no need to convert everything at once. |
| Legacy plugin providing APIs mainly via Groovy closures or dynamic configuration | Test the plugin with Kotlin DSL before deciding | Kotlin DSL may require explicit API calls or handling Groovy–Kotlin interoperability. |

**Prioritization criteria:** fit with the existing codebase, plugin and Gradle Wrapper capabilities, team experience, IDE experience, volume of scripts to maintain, and migration testing time. There is no universal rule that "Kotlin DSL is always faster" or "Groovy DSL is always easier." Configuration/build speed also depends on plugins, caches, tasks, and script authoring; compiling Kotlin scripts can add overhead on some initial builds or when caches are invalidated.

An easy rule of thumb: **read and edit in the DSL the project already uses**, and only propose switching DSLs when long-term benefits outweigh migration costs and plugin compatibility has been verified.

## 5. Reading Gradle Documentation Properly

**Step 1 — Identify the context before copying code.** Open `build.gradle` or `build.gradle.kts` and `settings.gradle` or `settings.gradle.kts`; check `gradle/wrapper/gradle-wrapper.properties` for the Gradle version. Distinguish build-wide configuration (`settings`), project/module configuration (`build`), and `gradle.properties` (properties), because the same block cannot always be placed in every file.

**Step 2 — Pick the right language tab in examples.** The Gradle User Manual usually provides "Groovy" and "Kotlin" tabs. Copy the snippet matching your script extension. If a page only shows Groovy, convert *both syntax and API types*, rather than replacing quotes mechanically.

**Step 3 — Read the structure of the snippet.** Pay attention to:

- `plugins { ... }`: which tasks, extensions, and configurations does the plugin provide?
- `repositories { ... }`: where are artifacts fetched from?
- `dependencies { ... }`: which configuration are `implementation` and `testImplementation`, and which plugin created them?
- `java { ... }`, `application { ... }`: configuring extensions provided by plugins.
- `tasks.register(...)` and `tasks.named(...)`: creating a new task or configuring an existing task?
- `settings.gradle(.kts)`: controlling the project list with `include`, plugin management, and build-level settings.

**Step 4 — Trace back from concepts to APIs.** If the documentation mentions "task", "extension", "configuration", or "Provider", look up the same terms in the Gradle User Manual and API reference, then verify accepted types. For example, `tasks.named<Test>("test")` in Kotlin uses generics to access `Test`-specific methods; Groovy expresses the near equivalent as `tasks.named('test', Test)`.

**Step 5 — Understand conditions for type-safe accessor generation.** Kotlin DSL generates accessors for many model elements declared early by plugins in `plugins { }`. If a plugin is only applied via `apply(plugin = "...")` in the script body, or a configuration is created after accessor generation, names like `implementation(...)` or `myCustomConfiguration(...)` may not exist as Kotlin functions. In that case, use explicit APIs—such as `dependencies.add("implementation", "g:a:v")` **if** that configuration actually exists—or look up extensions/tasks through their containers and types. Never "fix" this by guessing function names.

**Step 6 — Cross-check versions and run verification commands.** Select the documentation version matching the Gradle Wrapper when syntax or APIs differ; check third-party plugins for their own versioned docs. Use:

```bash
./gradlew --version
./gradlew tasks --all
./gradlew help --task test
./gradlew help
```

On Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`. The `help --task test` command shows details for the task named `test` when that task exists in the project. If a newly added snippet causes script compilation or configuration errors, read the error message and re-check Gradle version, plugins, imports, and block placement before concluding Gradle lacks the feature.

## 6. Converting a Groovy Example to Kotlin When Only One Version Is Documented

Suppose plugin or Gradle documentation provides a Groovy example:

```groovy
plugins {
    id 'java'
}

group = 'com.example'

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

tasks.register('thongBao') {
    doLast { println 'Da cau hinh xong' }
}
```

The equivalent Kotlin DSL version, using the same plugin, group, dependency, and task name:

```kotlin
plugins {
    id("java")
}

group = "com.example"

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}

tasks.register("thongBao") {
    doLast { println("Da cau hinh xong") }
}
```

To use this example when actually resolving dependencies, you also need `repositories { mavenCentral() }` (or an appropriate repository). Conversion approach: preserve semantics and API names; change strings to `"..."`, add parentheses to function calls, use `=` for named arguments, and check types and imports if Kotlin requires them. Do not translate every Groovy construct verbatim: dynamic expressions, `ext`, `Closure`, and custom plugins may require different configuration styles.

## 7. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| Kotlin reports `Unexpected tokens` at `implementation '...'` | Copied Groovy syntax into `.gradle.kts` | Use `implementation("...")`. |
| Kotlin reports `Unresolved reference: implementation` | Missing configuration from plugin, plugin applied too late, or accessor unavailable | Check `plugins { }`, available configurations, and use the right accessor/container API. |
| Kotlin rejects `exclude group: ..., module: ...` | Groovy named-argument syntax differs from Kotlin | Use `exclude(group = "...", module = "...")`. |
| Task exists, but accessing specific properties fails with type error | Kotlin only inferred the general `Task` type | Use `tasks.named<Test>("test")` or the concrete task type found via `help --task`. |
| Plugin works in Groovy, but Kotlin reports closure/overload errors | Plugin API relies on dynamic Groovy mechanisms lacking convenient Kotlin overloads | Consult plugin/Gradle API docs, use typed configuration, or consider keeping that script in Groovy. |
| Documentation example fails to run in project | Different Gradle/plugin version, missing repository, block in wrong file, or missing plugin | Check Wrapper, plugin ID/version, `settings` vs `build` file, then test with a small task. |
| Overuse of `tasks.create` / `tasks.getByName` | Eagerly creating/configuring tasks unnecessarily | When appropriate, use `tasks.register` / `tasks.named` so Gradle can defer configuration. |

## 8. Knowledge Self-Check

1. A project has `build.gradle.kts`, yet all application code is in Java. Is anything wrong? **No:** the build DSL and the application language are independent.
2. You encounter a Groovy snippet `testImplementation 'g:a:1.0'` while your project uses Kotlin DSL. What should you check first? **The plugin that creates the `testImplementation` configuration**, then convert it to `testImplementation("g:a:1.0")`.
3. To look up how to configure an existing task whose type you do not know yet, what should you inspect? Run `./gradlew help --task <task-name>` and check the task type's documentation/API.
4. When migrating multiple modules, must all `.gradle` files be converted to `.gradle.kts` at the same time? **No:** you can migrate module by module and test incrementally.

**Desired outcome:** accurately identify the DSL from file extensions; choose based on project needs rather than trends; read examples in both DSLs; convert common configurations without altering semantics; and know how to look up the right APIs, plugins, and versions when encountering tricky documentation snippets.

## Official Resources for Further Reference

- [Gradle User Manual — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts.html): structure and role of build scripts.
- [Gradle Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html): type-safe accessors, container APIs, `Provider`, and Kotlin DSL differences.
- [Migrating build logic from Groovy to Kotlin](https://docs.gradle.org/current/userguide/migrating_from_groovy_to_kotlin_dsl.html): dual-language examples, migration path, and interop limits.
- [Gradle User Manual](https://docs.gradle.org/current/userguide/userguide.html): looking up plugins, tasks, dependencies, and selecting docs matching your Wrapper version.