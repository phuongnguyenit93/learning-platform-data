# Closures, Delegates, and Understanding Gradle Configuration Blocks (Groovy DSL)

## 1. Lesson Objectives

When reading a `build.gradle` file written in Groovy DSL, you repeatedly encounter structures like:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.google.guava:guava:33.4.0-jre'
}

tasks.register('hello') {
    doLast {
        println 'Hello Gradle'
    }
}
~~~

All three blocks use curly braces, yet **they do not configure the same object**. `repositories` typically configures the repository handler object; `dependencies` configures the dependency handler object; `tasks.register` configures a task. What makes this syntax concise is **Groovy closures** and Gradle's ability to supply **the target object** for each closure.

After this lesson, you will be able to:
1. Explain what a closure is, and distinguish closures from methods and ordinary syntactic blocks.
2. Distinguish `thisObject`, `owner`, `delegate`, `resolveStrategy`, and local variables captured by a closure.
3. Identify the configured object in `repositories {}`, `dependencies {}`, `java {}`, `tasks.register {}`, and nested blocks.
4. Understand when a closure performs configuration versus when it acts as a task execution action.
5. Avoid errors from calling wrong properties/methods due to over-relying on implicit delegates, and know how to look up the Gradle DSL reference.

**Scope:** Gradle Groovy DSL in `settings.gradle` and `build.gradle`, not Kotlin DSL (`*.gradle.kts`). Examples use the Gradle Wrapper and JDK 17+. Commands are shown in Linux/macOS `./gradlew` form; on Windows PowerShell, use `.\gradlew.bat`.

## 2. Closures Are Objects Holding Behavior

In Groovy, `{ ... }` can create a closure: a `groovy.lang.Closure` object containing callable code that accepts arguments, returns a value, and **remembers variables from the lexical scope** where it was created.

~~~groovy
def doubleNumber = { int value -> value * 2 }
assert doubleNumber(3) == 6
assert doubleNumber.call(4) == 8

def prefix = 'Hello'
def greet = { String name -> prefix + ', ' + name }
assert greet('Gradle') == 'Hello, Gradle'
~~~

Meaning:
- `{ int value -> ... }` defines an explicit parameter; `->` separates parameters from the body.
- You can invoke it via `doubleNumber(3)` or `doubleNumber.call(3)`.
- The value of the last expression is returned if no explicit `return` is used.
- `greet` accesses the `prefix` variable declared outside the closure; that is **capture**, not a `delegate` lookup.
- If there is only a single implicit parameter, Groovy allows using `it`: `{ it * 2 }`. For closures with no parameters, use `{ -> ... }` to make the intent explicit.

### 2.1. Closures as Method Arguments

Groovy allows moving a trailing closure parameter outside the parentheses:

~~~groovy
def applyThreeTimes = { int n, Closure operation ->
    operation(operation(operation(n)))
}

assert applyThreeTimes(1, { it + 1 }) == 4
assert applyThreeTimes(1) { it + 1 } == 4
~~~

Therefore, the following DSL snippet can be read syntactically as **calling the `repositories` method and passing a closure as an argument**:

~~~groovy
repositories({
    mavenCentral()
})

// Cleaner and more idiomatic DSL notation:
repositories {
    mavenCentral()
}
~~~

These are not two different command types. The actual object/method invoked still depends on where the code is placed: a `Project` differs from `Settings`, and an extension or task also has different methods.

**Distinction:** Not *every* `{ }` pair creates a new closure. Curly braces in Groovy can also enclose class/method bodies, conditionals, or loops; specifically, Gradle's `plugins {}` is a special DSL with restricted syntax (see Section 8).

## 3. Four Foundational Concepts: `thisObject`, `owner`, `delegate`, `resolveStrategy`

A closure has relationships that need to be distinguished:

| Property | Meaning | Common misconception |
| --- | --- | --- |
| `thisObject` (`this` keyword inside closure) | The `this` object of the lexical scope where the closure was **defined** | Does not automatically change to the Gradle object being configured |
| `owner` | The enclosing object or closure where the closure is defined; for nested closures, `owner` can be the **outer closure** | Not necessarily identical to `thisObject` |
| `delegate` | A substitute object used to support dynamic property/method lookup; can be reassigned by code invoking the closure | Not synonymous with Java `this` nor always a `Project` object |
| `resolveStrategy` | Lookup rule for unqualified names between `owner` and `delegate` | Does not alter how the closure captures local variables |

In **plain Groovy**, when a closure is first created, `delegate` defaults to `owner` and `resolveStrategy` defaults to `Closure.OWNER_FIRST`. A framework like Gradle can change the delegate and closure configuration according to the API it uses. Therefore, do not take plain Groovy's `OWNER_FIRST` and conclude that **all** Gradle configurations prioritize `owner` over the target object being configured.

### 3.1. Name Resolution Strategies

| Value | Unqualified property/method lookup behavior |
| --- | --- |
| `Closure.OWNER_FIRST` | Check `owner` first; if not found, check `delegate` (Groovy default) |
| `Closure.DELEGATE_FIRST` | Check `delegate` first, then `owner` |
| `Closure.OWNER_ONLY` | Check `owner` only |
| `Closure.DELEGATE_ONLY` | Check `delegate` only |
| `Closure.TO_SELF` | Special mechanism: look up on the closure object itself, mainly for metaprogramming |

**Crucial rule:** Local variables and variables captured via lexical scope are resolved before choosing between `owner` and `delegate`. Changing `resolveStrategy` will **not** cause a `def label` variable in an outer scope to turn into `delegate`'s `label` property.

### 3.2. Plain Groovy Example: Same Name, Two Outcomes

This example runs inside Gradle so it does not require installing a separate Groovy interpreter. Create a `closure-resolution-lab` directory with `settings.gradle` and `build.gradle` (generate the Wrapper with `gradle wrapper` if not already present).

**`settings.gradle`:**

~~~groovy
rootProject.name = 'closure-resolution-lab'
~~~

**`build.gradle` — full code:**

~~~groovy
plugins {
    id 'base'
}

class LabelOwner {
    String label = 'OWNER'

    Closure readLabel() {
        return { -> label }
    }
}

tasks.register('compareResolution') {
    group = 'help'
    description = 'Compare two name resolution strategies of a Groovy closure'

    doLast {
        def read = new LabelOwner().readLabel()
        read.delegate = [label: 'DELEGATE']

        println 'Default: ' + read()
        read.resolveStrategy = Closure.DELEGATE_FIRST
        println 'Delegate-first: ' + read()
    }
}
~~~

Run in the root directory:

~~~bash
./gradlew compareResolution
~~~

**Two stdout lines printed by the task (excluding Gradle logs):**

~~~text
Default: OWNER
Delegate-first: DELEGATE
~~~

Step-by-step explanation:

1. `LabelOwner.readLabel()` creates a closure inside a `LabelOwner` instance. The closure uses the unqualified name `label`.
2. `read.owner` is the `LabelOwner` instance with property `label = 'OWNER'`.
3. `read.delegate` is set to a Map with key `label = 'DELEGATE'`.
4. Before changing `resolveStrategy`, `OWNER_FIRST` finds the owner's `label` and returns `OWNER`.
5. After switching to `DELEGATE_FIRST`, lookup selects the Map's `label` key and returns `DELEGATE`.

This is an example of **Groovy rules**, not a claim that every Gradle configuration block uses `DELEGATE_FIRST`. To understand Gradle, you must know which target a specific API assigns to the closure.

### 3.3. Capture Example: Changing Delegate Still Does Not Override a Local Variable

~~~groovy
def label = 'LOCAL'
def readLabel = { -> label }

readLabel.delegate = [label: 'DELEGATE']
readLabel.resolveStrategy = Closure.DELEGATE_FIRST

assert readLabel() == 'LOCAL'
~~~

The snippet above is valid Groovy inside a Groovy script or an appropriate build script, and produces no stdout because it uses `assert`. When a name collides with a lexical variable, trying to modify `delegate` to "force" that name to pick another object is the wrong approach.

### 3.4. Nested Closures Make `owner` Harder to Predict

~~~groovy
def outer = {
    def inner = { ->
        assert owner.is(outer)
    }
    inner()
}
outer()
~~~

Inside `inner`, `owner` refers to **the `outer` closure**, whereas `this` still points to the lexical object enclosing the declaration site. When Gradle blocks are deeply nested, do not assume "`owner` is always the project." To reference targets unambiguously, prefer `project.name`, `task.name`, `java.toolchain`, `configurations.named(...)`, or a variable whose name describes the object.

## 4. How to Read Gradle Blocks: Ask "Who Receives the Closure, and What Is Being Configured?"

An accurate way to read it:

~~~text
Object receiving the call
     |
     v
methodName( closure )  ---- Gradle/API selects target object
                                |
                                v
                        properties/methods
                        inside configuration block
~~~

With Groovy DSL, several words that look like language keywords are actually methods, extensions, containers, or configurations registered by plugins.

### 4.1. Table for Identifying Common Blocks

| Block in `build.gradle` | Target object/meaning | Names inside usually belong to |
| --- | --- | --- |
| `repositories { mavenCentral() }` | Project's `RepositoryHandler` | Repository registration methods like `mavenCentral()`, `maven { url = ... }` |
| `dependencies { implementation 'g:a:v' }` | `DependencyHandler` | `implementation` configuration created by the Java plugin; Groovy method call syntax |
| `java { toolchain { ... } }` | Java plugin extension, then `JavaToolchainSpec` | `toolchain`, `languageVersion` |
| `application { mainClass = '...' }` | Application plugin extension | Application's `mainClass` |
| `tasks.register('hello') { ... }` | Task named `hello` when created/configured | `group`, `description`, `doLast`, and `Task` API |
| `tasks.named('test') { ... }` | `Test` task already registered by plugin | `Test` API such as `useJUnitPlatform()`, `testLogging` |
| `configurations { create('integrationTest') }` | `ConfigurationContainer` | Dependency/runtime configurations |
| `sourceSets { main { java { ... } } }` | `SourceSetContainer` → `SourceSet` → `SourceDirectorySet` | `main`, `java`, `srcDir`/`srcDirs` |
| `tasks.withType(Test).configureEach { ... }` | Each matching `Test` task when configured | `Test` API; lazy configuration |

**Distinguish "method receiving the closure" from "target object":** In `repositories { mavenCentral() }`, the `repositories` call starts from the script/project, but `mavenCentral()` is a method of `RepositoryHandler`. `mavenCentral()` is not inherently a method on `Project`.

### 4.2. Reading Shorthand Syntax as a Sentence with a Subject

~~~groovy
repositories {
    mavenCentral()
}
~~~

Read as: "Configure the dependency repository handler of **the current project** by adding Maven Central."

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

Read as: "Add the `commons-lang3` module to the `implementation` configuration of **the current project**." This example requires a plugin that creates that configuration, such as `java`, `java-library`, or `application`. The version value is for lesson purposes only and should not be assumed to be the latest version.

~~~groovy
tasks.register('printVersion') {
    group = 'help'
    doLast { task ->
        println task.project.version
    }
}
~~~

Read as: "Register task `printVersion`; when the task is configured, set `group`; when the task **executes**, print the version of its owning project." `task` in the `doLast` closure is an explicit parameter provided by the task action API. Nested closure syntax across multiple levels **does not mean** all levels run in the same phase.

### 4.3. Nested Blocks: Each Level Can Change the Target

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Interpretation:

1. `plugins` requests applying the Java plugin. This is a special plugin declaration block with syntactic restrictions (see Section 8).
2. The plugin adds the Java extension to the project.
3. `java { ... }` configures this extension.
4. `toolchain { ... }` configures the Java toolchain spec within the extension.
5. `languageVersion = JavaLanguageVersion.of(17)` sets the property belonging to **the toolchain spec**; it does not set the Gradle project version.

If a project uses the Java plugin and declares `languageVersion` at top level instead, it will not have the same meaning. In Groovy DSL, an expression's placement inside configuration blocks determines which object receives it.

## 5. Runnable Gradle + Java 17 Example: Identifying Each Object

Create `gradle-closure-app` as follows:

~~~text
gradle-closure-app/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/main/java/demo/App.java
~~~

**`settings.gradle`:**

~~~groovy
rootProject.name = 'gradle-closure-app'
~~~

**`build.gradle` — full script:**

~~~groovy
plugins {
    id 'application'
}

group = 'demo'
version = '1.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}

tasks.register('showConfiguration') {
    group = 'help'
    description = 'Print information from Task and Project'

    doLast { task ->
        println 'Project: ' + task.project.name
        println 'Version: ' + task.project.version
        println 'Task: ' + task.name
        println 'Path: ' + task.path
    }
}
~~~

**`src/main/java/demo/App.java`:**

~~~java
package demo;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Gradle closure OK");
    }
}
~~~

This exercise assumes the Wrapper already exists in the root directory. If not, install Gradle temporarily, run `gradle wrapper` once, and commit the Wrapper files. Gradle must be able to find a JDK 17 toolchain or have toolchain provisioning configured.

Run:

~~~bash
./gradlew showConfiguration
./gradlew run
./gradlew build
~~~

**Stdout from `showConfiguration`, omitting Gradle task logs:**

~~~text
Project: gradle-closure-app
Version: 1.0
Task: showConfiguration
Path: :showConfiguration
~~~

**Stdout of the Java application when running `run`:**

~~~text
Gradle closure OK
~~~

Flow explanation:
- `application` applies Java capabilities and creates the necessary extensions/tasks. `mainClass` belongs to the application extension, and `languageVersion` belongs to the toolchain spec.
- `version = '1.0'` at top level sets the `Project`'s version. Inside the task closure, `task.project.version` is used to distinguish it clearly from task properties.
- `tasks.register` returns a `TaskProvider`. It registers the task **lazily**; the configuration code for `group` and `description` is applied when the task needs to be configured, whereas `doLast` runs only when the task executes.
- `doLast { task -> ... }` receives the actual task via the action parameter, so there is no need to guess `owner`/`delegate` to get `task.name` and `task.path`.
- `build` compiles/packages the application, but **does not automatically invoke** `showConfiguration` or `run` unless you configure additional task dependencies.

## 6. Configuration Closures vs. Action Closures

Both snippets below have `{ }`, but they serve different purposes:

~~~groovy
tasks.register('hello') {
    group = 'help'              // Task configuration
    description = 'Print greeting'

    doLast { task ->            // Action run when the task executes
        println 'Hello from ' + task.path
    }
}
~~~

| Location | Interpretation | Execution timing |
| --- | --- | --- |
| Closure of `tasks.register('hello') { ... }` | Configures the task, declares properties and actions | When the task is **realized/configured** (may be deferred by lazy APIs) |
| Closure of `doLast { task -> ... }` | Execution action, performs the task's work | When task `hello` runs and is not skipped |
| Closure of `repositories { ... }` | Configures the dependency repository model | During build configuration, per the corresponding API lifecycle |
| Closure of `dependencies { ... }` | Configures the dependency declaration graph | During build configuration |
| Closure inside `provider { ... }` | Creates a deferred computation in the Provider API | When the provider's value is needed, per API semantics and Gradle constraints |

You cannot tell "when it runs" just by looking at curly braces. You must identify **which API receives the closure** and when Gradle invokes it.

### 6.1. Avoiding Side Effects During Configuration

Wrong approach if you only want to write a file when the task runs:

~~~groovy
tasks.register('writeGreeting') {
    def outFile = file('greeting.txt')
    outFile.text = 'Hello'
}
~~~

The file write is placed directly inside the task configuration closure. It can happen **when the task is configured**, even before the execution phase; with lazy configuration, there is also a risk that it happens at an unexpected time. Nor is it proper task design with explicit inputs/outputs.

Minimal version illustrating the right action timing:

~~~groovy
tasks.register('writeGreeting') {
    doLast {
        def outFile = layout.buildDirectory.file('greeting.txt').get().asFile
        outFile.parentFile.mkdirs()
        outFile.text = 'Hello'
        println outFile.name
    }
}
~~~

When running `./gradlew writeGreeting`, the task creates `build/greeting.txt` and prints `greeting.txt`. For real cacheable builds, you must **declare outputs** using `outputs.file(...)` or better yet create a task type with `@OutputFile` and explicit inputs/providers; this short example only highlights the configuration/action difference. Do not read arbitrary environment variables or make network calls inside a configuration closure.

### 6.2. Lazy APIs: `register`, `named`, `configureEach`

~~~groovy
tasks.register('alpha') {
    doLast {
        println 'alpha'
    }
}

tasks.register('beta') {
    dependsOn tasks.named('alpha')
    doLast {
        println 'beta'
    }
}

tasks.withType(Test).configureEach {
    testLogging {
        events 'passed', 'failed'
    }
}
~~~

The last snippet (`Test`) requires the `java` or `application` plugin that provides the `Test` task; add it to a script that already has the Java plugin, **do not** copy it in isolation. `configureEach` applies configuration as matching tasks are realized without forcing eager configuration of all tasks immediately. `named('alpha')` returns a provider for the registered task, allowing dependency declaration without obtaining the task instance early.

Replacing `tasks.register` with `tasks.create` or `task alpha` just to make a closure "run immediately" usually increases unnecessary configuration cost. Pretty DSL syntax does not guarantee an efficient task graph.

## 7. Why Implicit Delegates Cause Confusion and How to Write Clearly

### 7.1. Confusing Project Properties with Task Properties

~~~groovy
version = '1.0'

tasks.register('inspect') {
    doLast { task ->
        println task.project.version  // Project version
        println task.name             // Task name
    }
}
~~~

`Project.version` and `Task.name` are two different model properties. When names collide or the target object is uncertain, use an **explicit subject**, such as `project.version`, `task.name`, `task.project.name`. Do not treat being "inside `tasks.register`" as sufficient to explain every unqualified property across nested closures.

### 7.2. Confusing Project Dependencies with Task Dependencies

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

tasks.register('verifyDocs') {
    doLast {
        println 'docs ok'
    }
}

tasks.named('check') {
    dependsOn tasks.named('verifyDocs')
}
~~~

- `dependencies { implementation '...' }`: adds a **library** to a project configuration; `implementation` is not a method on `Task`.
- `dependsOn tasks.named('verifyDocs')`: adds an **execution dependency relationship between tasks** in the execution graph; it does not add Java libraries to the classpath.

Both use the word "dependency", but they belong to different models. This is a common mental trap when reading DSL by keyword instead of by the configured object.

### 7.3. A Name Can Be Shadowed by a Lexical Variable

~~~groovy
def name = 'LOCAL'
def closure = { -> name }
closure.delegate = [name: 'DELEGATE']
closure.resolveStrategy = Closure.DELEGATE_FIRST

assert closure() == 'LOCAL'
~~~

In a complex build script, naming a local variable the same as an extension property can make the outcome very hard to read. Prefer descriptive variable names, and when configuring a specific object, use explicit APIs or objects passed as parameters rather than relying on dynamic lookup.

### 7.4. Do Not Mutate `delegate` of Gradle-Managed Closures as a "Workaround"

Patterns like `myClosure.delegate = project` or `myClosure.resolveStrategy = Closure.DELEGATE_ONLY` are useful in **plain Groovy exercises**, but should not be arbitrarily applied to configuration closures managed by Gradle. Gradle and plugins may set up their own configuration/delegation mechanisms, dynamic extensions, or adapters. Modifying a closure outside its API contract easily alters semantics or causes silent errors.

When configuring builds, prefer:
- Blocks published by official APIs (`java {}`, `publishing {}`, `tasks.register {}`).
- Explicit object access (`project`, `tasks.named(...)`, `extensions.getByType(...)` when truly needed).
- Container APIs, Provider APIs, and convention plugins instead of dynamic delegate tricks.
- Reading error messages together with the **exact script location and object** they mention.

## 8. Special Blocks: `plugins {}`, `settings.gradle`, and `pluginManagement {}`

**`plugins {}` is not a free-form Groovy sandbox.** It is a plugin DSL with intentionally restricted syntax so Gradle can resolve plugins early and reliably; it is normally used at the top level of `build.gradle`:

~~~groovy
plugins {
    id 'java'
    id 'application'
}
~~~

Do not put loops, `println` calls, arbitrary conditionals, or dynamic variables inside this block expecting it to behave like a regular Groovy closure. `id`/`version` in the plugin block follow Gradle's specific rules. If plugin versions need centralized management, use `pluginManagement` in settings or version catalogs according to the official guide.

**`settings.gradle` configures `Settings`, not `Project`.** Example:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'multi-sample'
include 'app', 'core'
~~~

- `pluginManagement { repositories {} }` configures where to **find plugins**.
- `repositories { mavenCentral() }` in `build.gradle` configures where to **find project dependencies** (unless a centralized repository policy is in place).
- `include 'app', 'core'` is a call belonging to the `Settings` model.
- `rootProject.name` in settings specifies the root build name; it is not how you name a task.

This explains why the same word `repositories` can have different targets and purposes depending on whether it is in the Settings or Project file and which block it sits inside.

**Kotlin DSL is a different system:** `build.gradle.kts` uses Kotlin lambdas with receivers and static type checking; Groovy closure properties `owner`, `delegate`, and `resolveStrategy` do not apply directly to Kotlin lambdas. Do not convert Groovy examples to Kotlin by merely swapping quotes or adding parentheses.

## 9. How to Determine the Delegate/Target Object When Reading an Unfamiliar DSL

Instead of guessing, follow this check order:

1. **Read the file and execution level:** `settings.gradle` or `build.gradle`? Root project or subproject? Configuration or action?
2. **Identify the method receiving the closure:** `repositories`, `dependencies`, `java`, `tasks.register`, `withType`, `doLast`, or a third-party plugin API?
3. **Look up the method's API/DSL reference:** Does it accept `Closure`, `Action<T>`, a configuration block, or a provider? What is the model type `T`?
4. **Identify the plugin that creates the extension/configuration:** Would `java {}` and `implementation` exist if the corresponding plugin were not applied?
5. **Track each nesting level:** At every `{ }`, the model can switch targets. Do not carry assumptions verbatim from an outer block into an inner block.
6. **Resolve ambiguous names with explicit access:** `project.version`, `task.path`, `repositories.mavenCentral()` in the appropriate context, `java.toolchain`, or action parameters.
7. **Run targeted observation:** use a dedicated task to print `task.path`/`project.name`; for closures **you own**, you can temporarily print `owner`/`delegate`/`resolveStrategy`, then remove the log when done.
8. **Read the error at the exact project/line:** "unknown property" or "Could not find method" messages usually indicate which object was used for the lookup.

Example of a **targeted diagnostic** script, added to a build that already applies `base` or the Java plugin:

~~~groovy
tasks.register('inspectTask') {
    doLast { task ->
        println 'Class: ' + task.getClass().getName()
        println 'Project: ' + task.project.path
        println 'Task: ' + task.path
    }
}
~~~

Running `./gradlew inspectTask` reveals the `Task` object received by the action and its owning project. The Task class name may be an internal/decorated class that varies across Gradle versions, so do not hardcode the `Class: ...` line as an assertion. The two lines `Project: :` and `Task: :inspectTask` are the output when run on **the root project**.

## 10. Common Errors and Fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Could not find method implementation()` | Calling `implementation` before a plugin creates the configuration, or calling in the wrong place | Apply the appropriate Java plugin; place declarations inside `dependencies { }`; check that the configuration exists |
| `Could not find method mavenCentral()` | Calling `mavenCentral()` on an object other than `RepositoryHandler` | Place inside the appropriate `repositories { }`; distinguish settings/plugin repositories from project repositories |
| `Could not get unknown property 'mainClass'` | Setting the property outside the application extension or missing plugin | Apply `application` and set `application { mainClass = '...' }` |
| `Could not find method toolchain()` | Missing Java plugin or wrong target/configuration block | Check `plugins { id 'java' }` and `java { toolchain { ... } }` |
| Assigning `version` updates an unintended object | Property name resolved against a different closure target than expected | Specify `project.version` or the appropriate extension/task object; check lexical scope |
| Calling `doLast` in a non-Task extension configuration block | Confusing task action API with extension configuration | Register a task via `tasks.register(...)` and add `doLast` there |
| Task runs code early when it should only run on execution | Placing side effects inside a configuration closure | Move actions into a task action; declare inputs/outputs for tasks producing artifacts |
| Every task gets realized during configuration | Using `tasks.create`, `tasks.all`, or eager APIs | Prefer `register`, `named`, `configureEach` |
| `MissingPropertyException` even though delegate has a matching property | Lexical variable captured or unexpected strategy/owner | Check variable scope; qualify the object explicitly |
| `plugins {}` fails syntax check on normal Groovy statements | Plugin DSL restricts syntax | Use valid plugin declarations; manage plugin versions via settings/catalogs |
| Groovy code works in `build.gradle` but fails when pasted into `build.gradle.kts` | Groovy closures differ from Kotlin lambdas | Rewrite using Kotlin DSL and type-safe receivers |
| `:app` accidentally processes root configuration | Confusing target project when working with root/subproject | Configure in `app/build.gradle` or explicitly target `project(':app')`; avoid relying on accidental delegates |

Do not try to "fix" every error with `clean`: property/method resolution errors occur when configuring the model and are not fixed by deleting compilation outputs.

## 11. Graded Practice Exercises

### Exercise 1: Read a closure and predict output

~~~groovy
class Person {
    String name = 'OWNER'
    Closure buildMessage() {
        return { -> 'Hello ' + name }
    }
}
def action = new Person().buildMessage()
action.delegate = [name: 'DELEGATE']
println action()
action.resolveStrategy = Closure.DELEGATE_FIRST
println action()
~~~

**Answer:**

~~~text
Hello OWNER
Hello DELEGATE
~~~

Because `name` is a property looked up on owner and delegate according to `resolveStrategy`. If you change the closure body to `{ -> def name = 'LOCAL'; 'Hello ' + name }`, both lines become `Hello LOCAL` since `name` is now a local variable inside the closure.

### Exercise 2: Read configuration by object

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}
~~~

Identify:
- What provides the `application` extension? **The Application plugin**.
- Whose API does `mavenCentral()` belong to? **`RepositoryHandler`**.
- What does `languageVersion` belong to? **The Java toolchain spec**.
- What does `mainClass` belong to? **The Application extension**.
- What happens if you remove `id 'application'` while keeping `application { }`? **The extension is no longer created by the plugin**, and configuration will fail unless another plugin defines an extension with the same name.

### Exercise 3: Predict when the task runs

~~~groovy
tasks.register('sample') {
    description = 'A task with an action'
    doLast {
        println 'ACTION'
    }
}
~~~

Run `./gradlew help` and then `./gradlew sample`. With `tasks.register` and no other eager code forcing early realization, `help` does not need to execute `sample`'s action. When `sample` runs, the action prints `ACTION`.

### Exercise 4: Distinguish two kinds of dependencies

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

tasks.named('check') {
    dependsOn tasks.named('test')
}
~~~

Explain what `testImplementation` adds to the classpath and what `dependsOn` adds to the task graph. **Answer:** `testImplementation` declares an external library for tests; `dependsOn` declares an ordering/execution relationship between tasks. This snippet requires the Java plugin for `testImplementation`, `check`, and `test`. The Java plugin already wires `check -> test` by default, so the `dependsOn` line in this example **is unnecessary in a standard Java configuration**; it is only shown to contrast the two concepts.

### Exercise 5: Read an unfamiliar plugin DSL

When encountering a plugin with a block `foo { bar { baz = 1 } }`, **do not** immediately assume `foo`/`bar`/`baz` are `Project` properties. Consult the plugin documentation to determine:
- The plugin ID, where it is applied, and when the `foo` extension is created.
- Which object types `foo` and `bar` configure.
- What property `baz` is, what data type it has, and whether it uses `Property<T>`/Provider API.
- Whether it is compatible with the configuration cache and task configuration avoidance.

You have mastered this lesson when you can explain the owning object of every line in a `build.gradle` file without guessing from indentation.

## 12. Summary of the Mental Model

**Bottom-up:** a closure is an object holding code; Groovy resolves unqualified names via lexical scope and the owner/delegate mechanism; Gradle provides configuration APIs taking closures to modify the Project/Settings/Task/extension model; plugins add blocks and properties; and the Gradle lifecycle determines when configuration closures or execution actions run.

One question to ask yourself before every block:

> "**Who receives this closure, which object is being configured, and in which phase do the lines inside run?**"

If you can answer all three parts, you will understand most Groovy DSL snippets that look like a "secret language," avoid confusing `Project` with `Task`, avoid misusing properties inside nested closures, and write controllable build scripts.

## Reference Documentation

- [Apache Groovy — Closures](https://groovy-lang.org/closures.html): `this`, `owner`, `delegate`, resolution strategy, and lexical capture.
- [Groovy Closure API](https://docs.groovy-lang.org/docs/groovy-latest/html/api/groovy/lang/Closure.html): exact meaning of `OWNER_FIRST`, `DELEGATE_FIRST`, `DELEGATE_ONLY`.
- [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html): closures and configured objects in DSL.
- [Gradle — Writing Settings Files](https://docs.gradle.org/current/userguide/writing_settings_files.html): Settings, projects, and corresponding blocks.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): special constraints of `plugins {}`.
- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `configureEach`.
- [Gradle — Groovy DSL Reference](https://docs.gradle.org/current/dsl/): look up methods/properties and types for each DSL object.