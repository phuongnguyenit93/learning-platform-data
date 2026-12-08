# Essential Groovy Syntax for Reading and Writing Gradle Build Scripts

## 1. What Is Groovy DSL and How Much Do You Need to Learn?

Gradle supports writing scripts in **Groovy DSL** (`build.gradle`, `settings.gradle` files) or **Kotlin DSL** (`build.gradle.kts`, `settings.gradle.kts` files). With Groovy DSL, expressions such as `plugins { id 'java' }`, `repositories { mavenCentral() }`, and `tasks.register('hello') { ... }` are all based on **the Groovy language combined with the Gradle API**.

To read and write build scripts, you need to understand the parts of Groovy that actually appear in build configurations: expressions, variables, strings, lists/maps, method calls, closures, property lookup rules, and execution scope. You do not need to learn all of Groovy object-oriented programming or metaprogramming before using Gradle.

**After this lesson, you will be able to:**

- Read the structure of a `build.gradle` file and understand the Groovy syntax behind each configuration block.
- Distinguish what belongs to **the Groovy language** (`def`, lists/maps, closures, string interpolation) from what belongs to **the Gradle API/Plugins** (`plugins`, `dependencies`, `tasks.register`, `doLast`).
- Write a simple task, configure plugins and dependencies, and use variables/collections without causing scope errors.
- Understand why the same `{ ... }` braces are sometimes used to **configure** and other times used to **run a task action**.
- Know how to read Gradle documentation to identify the object responsible for a property or method.

## 2. Script Context: `settings.gradle` vs. `build.gradle`

Both use Groovy syntax, but they configure **different objects**:

| File | Primary object | Typical responsibilities |
| --- | --- | --- |
| `settings.gradle` | `Settings` | Name the root build, declare subprojects, and manage settings-level plugin/dependency repositories when needed. |
| `build.gradle` in the root project | `Project` corresponding to `:` | Apply plugins, declare dependencies, set group/version, and register tasks for the root project. |
| `app/build.gradle` | `Project` corresponding to `:app` | Configure plugins, dependencies, and tasks specific to the `:app` project. |

For example, in `settings.gradle`:

```groovy
rootProject.name = 'groovy-dsl-lab'
include 'app'
```

Here `rootProject` and `include` are **Settings** APIs. In `app/build.gradle`:

```groovy
plugins {
    id 'java'
}

group = 'org.example'
version = '1.0.0'
```

`plugins`, `group`, and `version` belong to the configuration context of **Project**. These lines are not keywords of the Groovy language itself. The command `./gradlew :app:tasks` queries tasks of the `:app` project, while `./gradlew tasks` starts from the current project by default (usually the root project when run from the root directory).

## 3. Basic Syntax: Statements, Comments, Variables, and Types

Groovy is close to Java in expressions, with less punctuation. Semicolons at the end of statements are usually **optional**, strings can use single quotes, and Groovy allows declaring variables with `def`.

```groovy
// This is a single-line comment.
/*
   This is a multi-line
   comment.
*/
def count = 3             // Local variable, type inferred dynamically.
String title = 'Gradle'   // Variable with an explicit type declaration.
boolean enabled = true
def rate = 1.5

count += 2
println "count=${count}"   // count=5
```

- `def` declares a local variable within the script/block/method scope. `def` is **not equivalent** to declaring a `Project` property.
- Common types: `String`, `int`/`Integer`, `boolean`/`Boolean`, `List`, `Map`, `File`. Groovy also supports static typing when needed.
- Operators `+`, `-`, `*`, `/`, `%`; comparison operators `==`, `!=`, `<`, `>`; logical operators `&&`, `||`, `!` work according to Groovy rules.
- Property assignment uses `=`: `version = '1.0.0'`. Property access uses dot notation: `project.version`, `tasks.named('build')`.
- You can use `if`, `for`, and Groovy iteration methods, but avoid complex logic running early during the build configuration phase.

Conditional and loop example:

```groovy
def profiles = ['dev', 'test', 'prod']

if (profiles.contains('prod')) {
    println 'Prod profile present'
}

profiles.each { profile ->
    println "profile=${profile}"
}
```

At the top level of `build.gradle`, these `println` statements run **when Gradle evaluates the script to configure the build**, without waiting for a custom task to execute.

### Groovy truth: which values are treated as true?

In an `if` condition, Groovy converts values to boolean (commonly called *Groovy truth*): `null`, `false`, the number `0`, empty strings, and empty collections are typically treated as false; other appropriate values are true.

```groovy
def options = [enabled: false, retries: 0]

if (!options.enabled) {
    println 'Feature is disabled'
}

def retries = options.retries ?: 3
// retries is 3 because 0 is treated as false.
```

**Common pitfall:** using `value ?: defaultValue` when `0`, `false`, or an empty string is actually a valid value. If you only want a fallback for `null`, write an explicit condition: `value != null ? value : defaultValue`.

## 4. Strings: Single Quotes, Double Quotes, GString, and Escaping

This is an important distinction in Groovy:

| Syntax | Meaning |
| --- | --- |
| `'hello'` | Plain string, **no variable interpolation**. |
| `"hello"` | String supporting `${expression}` or `$variable` interpolation, producing a `GString` when interpolated. |
| `'''...'''` | Multi-line string, no interpolation. |
| `"""..."""` | Multi-line string, supports interpolation. |
| `'\n'` | Notation containing a newline character according to Groovy escape rules. |
| `'\$'` inside double-quoted strings | Use a backslash before `$` when you want to print a literal `$` instead of interpolating. |

Example:

```groovy
def moduleName = 'core'

println 'Module: ${moduleName}'
println "Module: ${moduleName}"
println "Uppercase: ${moduleName.toUpperCase()}"
```

Output produced by the three `println` lines:

```text
Module: ${moduleName}
Module: core
Uppercase: CORE
```

**Evaluation timing note:** if you create the string `"version=${version}"` at the script level, the interpolated expression is evaluated when the string is created. It does not automatically update whenever a configuration value changes later. For deferred Gradle data, prefer `Provider` (Section 9) instead of interpolating values too early.

**Paths:** use `/` in relative paths for cross-platform compatibility, for example `file('src/main/java')`. If you must write a Windows path containing `\` in a literal, escape it properly, such as `'C:\\work\\demo'`; do not concatenate paths by guessing separators when Gradle APIs already provide `file(...)` or `layout`.

## 5. List and Map: Data Structures Used Throughout Build Scripts

`List` represents an ordered sequence, and `Map` represents key–value pairs. `[]` represents an empty list; `[:]` represents an empty map.

```groovy
def stages = ['dev', 'test', 'prod']
def retriesByStage = [dev: 1, test: 2, prod: 3]
def emptyList = []
def emptyMap = [:]

println stages[0]                      // dev
println stages.size()                   // 3
println retriesByStage.prod             // 3
println retriesByStage['test']          // 2
println stages.join(', ')               // dev, test, prod
```

In `[dev: 1]`, the key `dev` is interpreted as the string `'dev'`. If the key is computed from an expression or variable, use Groovy dynamic key syntax or create the map via explicit assignment; do not assume `[variable: value]` will read the value of the variable `variable`.

Useful operations include `each` (iterate), `collect` (transform), and `findAll` (filter):

```groovy
def numbers = [1, 2, 3, 4]

def doubled = numbers.collect { n -> n * 2 }
def even = numbers.findAll { it % 2 == 0 }

println doubled                        // [2, 4, 6, 8]
println even                           // [2, 4]
```

`it` is the implicit parameter when a closure takes a single argument and you do not name that argument. When clarity matters, write `{ n -> n * 2 }`. Maps can also hold configuration options, but **not every Gradle block accepts a map**; check the corresponding API signature.

## 6. Method Calls: Why Does Gradle Look Like Its Own Language?

Groovy allows omitting parentheses in many method calls that take arguments:

```groovy
println('Hello')
println 'Hello'

file('src/main/java')
tasks.named('build')
```

In Groovy DSL, the following notations express the same idea of calling a method with arguments (where the API permits):

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}
```

`id 'java'` is a shorthand form of calling `id('java')`. `mavenCentral()` takes no arguments, so it keeps `()`. The `repositories { ... }` form is a method call with a **closure** `{ ... }` passed as the last argument.

Example of declaring dependencies when **the Java plugin has been applied**:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
```

In this example, `implementation '...'` corresponds to `implementation('...')`. The names `implementation` and `testImplementation` come from Gradle configurations/APIs provided by the Java plugin; **they are not built-in Groovy functions**. The `repositories` block declares where Gradle can fetch external modules; actual resolution/downloading happens when the build needs the artifacts. This snippet illustrates syntax and requires repository access or cached artifacts if executed.

**How to read a DSL line:** find the called name, its arguments, the trailing closure (if any), and then identify the Gradle object being configured. Do not guess that a word is a "Groovy keyword" just because it has no parentheses.

## 7. Closures — The Key to Understanding `{ ... }`

A closure in Groovy is a block of code that can be passed around as a value. It can have explicit parameters, access variables from an enclosing scope, and return the value of its last expression.

```groovy
def multiply = { int a, int b -> a * b }
def square = { int x -> x * x }
def upper = { it.toUpperCase() }

println multiply(3, 4)    // 12
println square(5)         // 25
println upper('gradle')   // GRADLE
```

Syntax:

- `{ ... }`: closure without explicit parameters; if called with one argument, that argument can be accessed via `it`.
- `{ x -> ... }`: named parameter.
- `{ a, b -> ... }`: multiple parameters.
- `{ -> ... }`: declares a closure that takes no parameters.
- `->`: separates the parameter list from the body.

A closure **differs from ordinary block braces** in that a closure is an object that can be passed to a method and configured/deferred by Gradle depending on the API.

### Which object is a closure in a build script "delegated" to?

Consider:

```groovy
repositories {
    mavenCentral()
}

tasks.register('hello') {
    group = 'learning'
    description = 'Print greeting'
    doLast {
        println 'Hello from Gradle'
    }
}
```

- `repositories { ... }` configures `RepositoryHandler`; `mavenCentral()` is looked up in that object's context.
- `tasks.register('hello') { ... }` configures the `hello` task; `group` and `description` are properties of the task.
- `doLast { ... }` **registers an action** that runs when the task executes; `println` inside it is called when the action runs, not immediately when reading `build.gradle`.

In Groovy terms, a closure has concepts such as `owner`, `thisObject`, and `delegate`. Gradle uses configuration/delegation mechanisms so that unqualified methods/properties are still resolved to the right target. For ambiguous or shadowed names, explicitly write `project.version`, `tasks.named('hello')`, `project.file('...')`, or use clearly named local variables. Avoid relying on implicit effects across multiple levels of nested closures.

**Key rule:** to know which properties/methods are available inside a block, check **the API of the object that the closure is configuring**. `repositories` → `RepositoryHandler`; `dependencies` → `DependencyHandler`; `tasks.register` → `Task` (or a specific task type); `application` → the Application plugin extension.

## 8. Recognizing Common Structures in `build.gradle`

Here is a syntax illustration of a Java project using Groovy DSL:

```groovy
plugins {
    id 'java'
}

group = 'org.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('compileJava') {
    options.encoding = 'UTF-8'
}
```

Reading layer by layer:

| Expression | Meaning in Groovy | Meaning in Gradle |
| --- | --- | --- |
| `plugins { ... }` | Method call with closure. | Applies plugins to the Project; the `plugins` block has its own restricted syntax/value rules. |
| `id 'java'` | Method call omitting parentheses. | Selects Gradle's Java plugin. |
| `group = 'org.example'` | Property assignment. | Sets the `group` property on the Project. |
| `repositories { mavenCentral() }` | Closure wrapping a zero-argument call. | Configures where to find module dependencies. |
| `dependencies { implementation '...' }` | Method call with a string. | Declares a module in the `implementation` configuration. |
| `java { toolchain { ... } }` | Nested closures, property assignment. | Configures the extension created by the Java plugin. |
| `JavaLanguageVersion.of(17)` | Static method call on a class. | Creates the Java 17 toolchain version value. |
| `tasks.named('compileJava') { ... }` | Method call with a string and closure. | Lazily configures an existing task (created by the Java plugin). |

**Limitations to remember:**

1. The `plugins { }` block has special Gradle rules; do not dynamically compute plugin IDs or insert arbitrary Groovy statements inside it. To apply external plugins, follow the appropriate version and plugin repository syntax.
2. The `java { ... }` block and `compileJava` task only exist when a plugin that provides them is applied.
3. `implementation` does not exist as a dependency configuration on a plain project unless a plugin creates it.
4. Depending on the API, a property may be a plain value or a Gradle `Property<T>`/`Provider<T>`; follow the configuration type documented for that API. For example, `languageVersion = JavaLanguageVersion.of(17)` assigns to a property backed by Java toolchain.
5. These examples do not mean every plugin shares the same blocks/properties; Groovy only provides the syntax, while the plugin defines the specific DSL.

## 9. `def` Variables, Extra Properties, and Gradle `Provider`

These three look similar, but they have different lifecycles and scopes.

### Local variables with `def`

```groovy
def stageNames = ['dev', 'prod']
def releaseLabel = 'internal'
```

`stageNames` and `releaseLabel` are local variables of the script; they can be captured by closures in the appropriate scope, but **they do not automatically become `Project` properties** and should not be used as a shared API across projects.

### Extra properties provided by Gradle

```groovy
ext.releaseLabel = 'internal'
println project.ext.releaseLabel
```

`ext` is a Gradle extension that allows adding dynamic properties. It differs from Groovy's `def` keyword. Use it when compatibility with existing configurations is needed; for complex build configurations, typed extensions and `Provider`s are usually easier to validate than many dynamic properties.

### `Provider` for values that may only be known at runtime

Example reading a property from the command line `-Pstage=prod`:

```groovy
def stageProvider = providers.gradleProperty('stage').orElse('dev')

tasks.register('showStage') {
    doLast {
        println "stage=${stageProvider.get()}"
    }
}
```

`./gradlew -q showStage` prints `stage=dev` by default; `./gradlew -q showStage -Pstage=prod` prints `stage=prod`. `stageProvider` is a `Provider<String>` (a Gradle concept), not a regular Groovy string. Calling `get()` inside the task action avoids forcing Gradle to resolve the value prematurely when not yet needed; for APIs that support `Provider`, prefer **chaining Providers** together instead of calling `get()` just to convert them into strings.

### Safe navigation and Elvis when reading optional data

```groovy
def config = null
def timeout = config?.timeout       // null; does not throw null dereference error
def safeTimeout = timeout ?: 30      // 30
```

`?.` provides safe access when an object might be `null`. `?:` picks a fallback value using Groovy truth; as noted earlier, it also replaces `0`/`false`/empty values. Do not use `?:` when you need to distinguish `null` from `false` accurately.

## 10. Registering Tasks: Syntax and Execution Timing

For Gradle tasks, you must distinguish **task configuration** from **action execution**.

```groovy
tasks.register('greet') {
    group = 'learning'
    description = 'Print greeting when requested'

    doLast {
        println 'Hello from task greet'
    }
}
```

`tasks.register('greet')` returns a `TaskProvider`, helping Gradle defer unnecessary task realization/configuration. The `group` and `description` assignments belong to task configuration; `doLast` attaches an action that runs when the user requests `greet`. If the task is not in the execution graph, the action does not run.

Defining task dependencies:

```groovy
def prepare = tasks.register('prepare') {
    doLast {
        println 'prepare'
    }
}

tasks.register('runDemo') {
    dependsOn prepare
    doLast {
        println 'runDemo'
    }
}
```

When running `./gradlew -q runDemo`, the output of the two actions is:

```text
prepare
runDemo
```

`dependsOn prepare` is written using Groovy method call syntax and uses Gradle's `TaskProvider`. You can write `dependsOn tasks.named('prepare')` if you need to look up a task by name. Calling `tasks.named('...') { ... }` to configure an existing task is generally better than task-by-name access forms that may instantiate the task too early. `mustRunAfter` and `shouldRunAfter` only specify ordering if both tasks are in the graph; they do not imply `dependsOn`.

**Two easily confused situations:**

```groovy
println 'Configuring build'              // Runs when the script is evaluated.

tasks.register('example') {
    println 'Configuring task'           // Runs when the task is realized/configured.
    doLast {
        println 'Executing task'         // Runs when the task action executes.
    }
}
```

Do not assume that `println 'Configuring task'` runs immediately when Gradle sees `tasks.register`: registration can defer task configuration. To perform work with runtime side effects, place it in a task action or appropriate task API, not at script top level or in a configuration closure.

## 11. Complete Example: A Runnable Groovy DSL Build

This example intentionally uses only Gradle's built-in `base` plugin, requiring no external Java libraries to be downloaded. Use JDK 17+ and a Gradle version compatible with your JDK. From the `groovy-dsl-lab` directory, create these exact two files.

**File `settings.gradle`:**

```groovy
rootProject.name = 'groovy-dsl-lab'
```

**File `build.gradle`:**

```groovy
plugins {
    id 'base'
}

group = 'org.example'
version = '1.0.0'

def environments = ['dev', 'staging', 'prod']
def retriesByEnv = [dev: 1, staging: 2, prod: 3]
def makeLabel = { String env ->
    "${env.toUpperCase()}-${project.version}"
}

tasks.register('inspectDsl') {
    group = 'learning'
    description = 'Demonstrate Groovy syntax in Gradle'

    doLast {
        def evenNumbers = [1, 2, 3, 4].findAll { it % 2 == 0 }

        println "project=${project.name}"
        println "envs=${environments.join(', ')}"
        println "retry.prod=${retriesByEnv.prod}"
        println "label=${makeLabel('prod')}"
        println "even=${evenNumbers.join(', ')}"
    }
}

def prepare = tasks.register('prepareDemo') {
    group = 'learning'
    doLast {
        println 'prepareDemo'
    }
}

tasks.register('runDemo') {
    group = 'learning'
    dependsOn prepare
    doLast {
        println 'runDemo'
    }
}

def stageProvider = providers.gradleProperty('stage').orElse('dev')
tasks.register('showStage') {
    group = 'learning'
    doLast {
        println "stage=${stageProvider.get()}"
    }
}
```

**How to run on macOS/Linux** (in the `groovy-dsl-lab` directory):

```bash
./gradlew -q inspectDsl
./gradlew -q runDemo
./gradlew -q showStage -Pstage=prod
```

If you do not have the Gradle Wrapper yet, use an installed Gradle binary to run `gradle wrapper` once to generate `gradlew`, `gradlew.bat`, and the wrapper files. The first time you use the wrapper, it may need to download the configured Gradle distribution. On Windows, run `gradlew.bat -q inspectDsl` and the corresponding commands.

**Output of `./gradlew -q inspectDsl`:**

```text
project=groovy-dsl-lab
envs=dev, staging, prod
retry.prod=3
label=PROD-1.0.0
even=2, 4
```

**Output of `./gradlew -q runDemo`:**

```text
prepareDemo
runDemo
```

**Output of `./gradlew -q showStage -Pstage=prod`:**

```text
stage=prod
```

What just happened?

1. `plugins { id 'base' }` applies a built-in plugin; `id` itself is a method call in the Gradle DSL.
2. `group` and `version` assign properties of the root Project.
3. `environments` is a `List`, `retriesByEnv` is a `Map`, and `makeLabel` is a closure that captures the Project's `version` value when invoked.
4. `inspectDsl` demonstrates property access, string interpolation, `findAll`, the implicit parameter `it`, and closure invocation.
5. `runDemo` depends on `prepareDemo`: action order is determined by the task graph, not by declaration order in the script.
6. `showStage` accepts a command-line project property through a `Provider` and reads it when the action runs.
7. `-q` trims Gradle logs; the lines above are the output produced by `println`. Other system configurations or plugins may still print their own information if added.

This example contains no Java code because the goal is **reading and writing Groovy syntax in build scripts**. For real-world Java/Spring Boot projects, plugins will add `sourceSets`, Java toolchains, dependency configurations, and their corresponding tasks.

## 12. How to Read and Modify a Real-World Build Script

When encountering an unfamiliar DSL snippet, follow this order:

1. **Identify the file and project:** `settings.gradle` or `build.gradle`? Root project or submodule? Is `Settings` or `Project` being configured?
2. **Look at punctuation:** `foo = x` is property assignment; `foo(...)` or `foo x` is usually a method call; `foo { ... }` is a method call with a closure.
3. **Find the plugins:** `java`, `application`, `java-library`, and community plugins can create different DSL blocks, configurations, or tasks.
4. **Find the closure's delegate object:** inside `repositories` is the repository handler, inside `tasks.register` is a task, and inside `dependencies` is the dependency handler.
5. **Check variable scope:** local `def`, Gradle `ext`, project properties, and `Provider` have different meanings; avoid reusing the same names and causing wrong lookups.
6. **Check execution timing:** script top-level code, configuration closures, task actions, and `Provider` values do not run or resolve at the same time.
7. **Cross-check the Gradle API:** if unsure about a method/property, check the documentation for the object type being configured before editing.

Useful inspection commands:

```bash
./gradlew help
./gradlew tasks --all
./gradlew properties
./gradlew -q inspectDsl
./gradlew runDemo --dry-run
./gradlew inspectDsl --stacktrace
```

`--dry-run` shows which tasks Gradle plans to run without executing actions; therefore, seeing no `println` output from actions is expected. `--stacktrace` displays the stack trace when a command fails (it does not intentionally cause an error just to print a stack trace). `tasks --all` helps determine which tasks are actually created by plugins or scripts.

## 13. Common Groovy/Gradle Errors

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Could not find method implementation()` | Plugin providing `implementation` configuration not applied, typo, or wrong context. | Check `plugins { id 'java' }` or equivalent plugin and the `dependencies` block location. |
| `Could not get unknown property 'foo'` | Typo, `def` variable out of scope, or wrong delegate context. | Identify the current object; use `project.foo` or properly scoped variable where appropriate. |
| Confusing `'${name}'` with `"${name}"` | Single quotes do not interpolate variables. | Use double quotes when interpolation is needed, or concatenate strings explicitly. |
| `plugins` rejects a dynamic Groovy expression | This block has special Gradle syntax restrictions. | Use valid literals/expressions per plugins DSL docs; do not put loops or arbitrary methods inside it. |
| Task prints output immediately on `gradle help` | `println` is at script/configuration level instead of inside an action. | Move runtime side effects into `doLast` or an appropriate task type. |
| Task not found when running | Registered on a different project or wrong task name/path used. | Run `./gradlew tasks --all` or `./gradlew :module:tasks --all` to check. |
| `val`, `fun`, or `tasks.register<T>` syntax causes errors | Kotlin DSL pasted into a Groovy `build.gradle`. | Match syntax to file extension; `.gradle.kts` is for Kotlin DSL. |
| `0`/`false` replaced by fallback value | Using Elvis `?:` with Groovy truth. | Use an explicit `null` check if `0`/`false` are valid values. |
| Calling `tasks.getByName(...)` slows down configuration | Forces eager task realization. | Prefer `tasks.register(...)`, `tasks.named(...)`, and `configureEach` per the API. |
| Build runs but produces wrong behavior when configuration order changes | Early value access or assuming a closure always runs immediately. | Rely on `Provider`, task graph, and lazy configuration APIs; limit script-level logic. |
| External dependency fails to resolve | Missing repository, wrong coordinates/version, offline mode, or network unavailable. | Declare the proper repository and verify dependency resolution. |

### Two anti-patterns to avoid because they are easily misunderstood

**Example A: premature interpolation during configuration.**

```groovy
def snapshot = "version=${project.version}"
version = '2.0.0'

tasks.register('printSnapshot') {
    doLast {
        println snapshot
    }
}
```

In a regular script, `snapshot` is created before `version` is assigned `'2.0.0'`. It reflects the version at **the time the string was created**, and does not automatically become `version=2.0.0` later. If you want to read the version when the action runs, read `project.version` inside the action or use the appropriate Provider/configuration API.

**Example B: confusing software dependencies with task dependencies.**

```groovy
dependencies {
    implementation project(':core')
}

tasks.register('afterCompile') {
    dependsOn tasks.named('compileJava')
    doLast {
        println 'Passed compileJava step'
    }
}
```

`implementation project(':core')` declares a project dependency on the classpath; `dependsOn tasks.named('compileJava')` declares an execution relationship between two tasks. This snippet is only valid when `:core` is declared in `settings.gradle` and the current project's plugin provides `implementation`/`compileJava`. They solve two different problems.

## 14. Principles for Writing Maintainable Groovy DSL

- Prefer simple syntax; keep parentheses where they help readers clearly see arguments and method calls, even when Groovy allows omitting them.
- Use `def` for short-lived local variables, choosing names that do not collide with Gradle properties; do not use `ext` for every configuration setting.
- Avoid complex metaprogramming or relying on side-effect ordering to "drive" Gradle. Build scripts should primarily **describe** configuration.
- Use `tasks.register` when creating tasks and `tasks.named` when configuring existing ones; prefer lazy/Provider APIs so Gradle does not have to process every task on every invocation.
- For tasks with real outputs, use proper task types and declare inputs/outputs to benefit from incremental builds, up-to-date checks, and the build cache where applicable; `doLast` shown here is only for exercises.
- Let tasks perform real work during the execution phase; avoid reading files, making network calls, or generating artifacts at script top level just because Groovy allows executing code there.
- Use plugins and configurations in the right context: Gradle DSL consists of conditionally available APIs, not a globally available set of names.

**Mental model:** `=` usually represents property assignment; `name(x)` or `name x` represents a method call; `name { ... }` passes a closure; `def`, `[]`, `[:]`, `${...}`, `?.`, and `?:` are Groovy syntax; while `plugins`, `repositories`, `dependencies`, `tasks`, `Provider`, and `doLast` are capabilities from Gradle or plugins. Once you understand that boundary, you can read build scripts as configuration code with clear objects and lifecycles.

### Official Documentation

- [A Groovy Build Script Primer](https://docs.gradle.org/current/userguide/groovy_build_script_primer.html): how to read properties, methods, closures, and delegates in Gradle.
- [Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html): Settings/Project objects, script structure, and variables.
- [Build File Basics](https://docs.gradle.org/current/userguide/build_file_basics.html): basic components of a build script.
- [Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): tasks and actions.
- [Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, and lazy configuration APIs.
- [The Apache Groovy Language](https://groovy-lang.org/syntax.html): Groovy syntax for strings, lists/maps, closures, and operators.