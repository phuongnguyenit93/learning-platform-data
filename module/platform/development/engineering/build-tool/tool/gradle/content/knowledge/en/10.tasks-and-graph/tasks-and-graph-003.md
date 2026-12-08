# `TaskProvider` and the Difference Between Task Registration, Configuration, and Realization in Gradle

When a Gradle project has several hundred tasks (for example Java, Kotlin, Android, or multi-module builds), not every task needs to be instantiated and configured every time you run `./gradlew help` or `./gradlew :app:test`. **Task Configuration Avoidance** allows Gradle to defer most of that work. The central API is **`TaskProvider<T>`**, typically obtained from `tasks.register(...)` or `tasks.named(...)`.

Four concepts must be distinguished right from the start:

1. **Registration:** informs Gradle of a task's name, type, and intended configuration actions; *does not necessarily instantiate the `Task` object*.
2. **Configuration:** sets properties, inputs/outputs, dependency relationships, and actions on the task. With lazy APIs, configuration actions are **declared upfront** and can **run later**.
3. **Realization (instantiation):** Gradle actually **creates the registered `Task` object** and applies its associated configuration actions. In Gradle documentation, the exact term is *realization*. This is not the *initialization* phase of the overall build.
4. **Execution:** Gradle includes the task in the execution plan and, when appropriate, runs the task's actions (e.g., `doLast`, `@TaskAction`). A realized task **does not mean** that task will execute.

If you remember only one point: **`tasks.register` is not the same as `tasks.create`, and `TaskProvider.get()` is not the same as `TaskProvider.configure(...)`.** That difference affects configuration speed, build logic execution order, and task graph correctness.

This lesson focuses on Gradle 8.5+ with Java 17, Groovy DSL (`build.gradle`), and Kotlin DSL (`build.gradle.kts`). Examples are presented standalone; you do not need to read other lessons to understand or try them out.

## 1. What States Can a Task Be In?

Imagine you register a `packageDocs` task, but this time only run `./gradlew help`:

```text
Build script is evaluated
    │
    ├─ tasks.register("packageDocs") ──► Gradle knows name/task type
    │                                  and stores declared configuration
    │
    ├─ Nobody needs Task instance ───► Not realized yet
    │                                  Configuration action has not run
    │                                  Task action has not run
    │
    └─ help completes ────────────────► packageDocs never needed to be created
```

On another run, you invoke `./gradlew packageDocs`:

```text
tasks.register("packageDocs")
       │  Returns TaskProvider
       ▼
Gradle receives request :packageDocs
       │  Needs task object to build execution plan
       ▼
Realization: creates Task instance
       │
       ▼
Runs task's configuration actions
       │  Sets group, description, dependsOn,
       │  doLast, inputs, outputs, ...
       ▼
Determines task graph and checks conditions
       │
       ▼
Execution: runs actions if needed
```

This is a **conceptual diagram**, not a log of every internal operation. Gradle has numerous optimizations/caching steps, and plugins can trigger realization before a task is explicitly requested. Core point: **registration != task creation != task execution**.

### Quick Comparison Table

| Operation | Task Known? | `Task` Instance Needed Immediately? | Configuration Action Runs Immediately? | Task Action Runs? |
| --- | --- | --- | --- | --- |
| `tasks.register('x')` | Yes | **No**, unless something else needs the task | Not yet needed | No |
| `tasks.register('x') { ... }` | Yes | Not required | Usually deferred until realization | No |
| `tasks.named('x')` | Yes, for an already registered/existing task | Not required | Not merely from obtaining the provider | No |
| `tasks.named('x') { ... }` or `provider.configure { ... }` | Yes | Not required | Registers action; runs on realization, or immediately if already realized | No |
| `provider.get()` | Yes | **Yes** | Runs required configuration actions | Not merely from calling `get()` |
| `tasks.getByName('x')` | Yes | **Yes** | Configures immediately in an eager fashion | Not merely from fetching the task |
| `tasks.create('x')` | Yes | **Yes** | Creates/configures via eager API | Not merely from creating |
| `./gradlew x` | Yes | Yes during planning/execution | Yes | May run; also subject to `UP-TO-DATE`, `NO-SOURCE`, `SKIPPED`, cache... |

**Note on the word "configure":** The statement `tasks.register('x') { group = 'demo' }` *declares* a configuration closure when the script is read. The `group = 'demo'` body **does not necessarily run at declaration time**. It runs when Gradle actually configures the task instance—at realization time, or right away if the object already exists.

## 2. What Is `TaskProvider<T>` Actually?

`TaskProvider<T extends Task>` is a **lazy reference handle** to a named task, not a ready-made `Task` object for direct manipulation. It extends Gradle's provider/named-object APIs, providing:

- **`getName()`**: gets the referenced task's name without needing the `Task` instance.
- **`configure(Action)`**: adds configuration logic to the task; supports deferring until the task needs to be created.
- **`get()`** (inherited from Provider API): retrieves the `Task` instance; **forces realization** if the task is still in the registered-only state.

In Groovy DSL:

```groovy
def reportProvider = tasks.register('report') {
    group = 'documentation'
    description = 'Print a report message'
    doLast {
        println 'Report generated'
    }
}

// This is the name, not a Task instance.
println reportProvider.name

// Only schedules additional configuration when needed.
reportProvider.configure {
    description = 'Print a sample report'
}

// Do not call reportProvider.get() unless you truly need the Task object.
```

`reportProvider` holds a **provider**, so `println reportProvider.name` can inspect the name without forcing task creation. `reportProvider.get().description` can also read the description, yet requires Gradle to realize the task; that is a cost worth weighing.

The most important value of `TaskProvider` is that you can **pass it directly to other APIs** like `dependsOn`, `finalizedBy`, and `builtBy` without calling `get()`. Gradle understands the task relationship and realizes only the required tasks when constructing the task graph.

### `TaskProvider` Is Not "a Newly Created Task That Hasn't Run Yet"

A common misconception is thinking `register` already called `new Task()`, and `get()` merely returns a pointer. With configuration avoidance, the **`Task` instance may not exist yet** until realization. Therefore, you cannot read properties that only exist on the `Task` instance and still expect to stay completely lazy.

Do not conflate `TaskProvider<Copy>` with `Provider<RegularFile>` or `Property<String>`. They share Gradle's provider/lazy model, yet:

- `TaskProvider<Copy>` represents a **task object**.
- `Provider<RegularFile>` represents a **lazily computed file value**.
- `Property<String>` holds a **configuration value that can be wired to another provider**.

When designing new tasks, use both in their proper roles: `TaskProvider` for registering/wiring tasks; `Property`/`Provider` for modeling **inputs, outputs**, and lazy data flow.

## 3. Three Core APIs: `register`, `named`, `configure`

### 3.1. `register`: Lazily Registering a New Task

Groovy DSL:

```groovy
def verifyDocs = tasks.register('verifyDocs') {
    group = 'verification'
    description = 'Check documentation'
    doLast {
        println 'Docs OK'
    }
}
```

Kotlin DSL:

```kotlin
val verifyDocs = tasks.register("verifyDocs") {
    group = "verification"
    description = "Check documentation"
    doLast {
        println("Docs OK")
    }
}
```

Both versions create a **`TaskProvider`** for a new task. The `doLast` logic is a task action, so `Docs OK` only prints when the task actually executes. If you run another task that does not need `verifyDocs`, Gradle can avoid instantiating and configuring `verifyDocs` altogether.

### 3.2. `named`: Getting a Provider for an Already Registered Task

The following example is **only a configuration snippet**, assuming `verifyDocs` has already been registered in the same project:

```groovy
tasks.named('verifyDocs') {
    description = 'Check docs before packaging'
}
```

```kotlin
tasks.named("verifyDocs") {
    description = "Check docs before packaging"
}
```

`named` does not create a new task. If there is no task with that name in the corresponding `TaskContainer`, Gradle can throw `UnknownTaskException` or a corresponding error. For plugin-provided tasks, ensure the plugin has been applied before `named` accesses it.

Be sure to distinguish:

- `tasks.register('x')`: declares **a new task**; registering twice with the same name is not how you append configuration.
- `tasks.named('x')`: retrieves the provider of an **already registered task** to add configuration.
- `tasks.getByName('x')`: retrieves the **`Task` instance** and can trigger immediate realization.

### 3.3. `provider.configure`: Adding Configuration Actions Without Calling `get`

```groovy
def verifyDocs = tasks.register('verifyDocs')

verifyDocs.configure {
    group = 'verification'
    description = 'Check documentation'
    doLast {
        println 'Docs OK'
    }
}
```

`register` and `configure` can be written in a single block, or split so another plugin/build logic can contribute configuration. It is **not necessary for a task to run in between** for the `configure` action to be registered; it is a configuration promise for when the task gets realized.

If the task has **already** been realized before `configure` is called, the new configuration action can run **immediately**. Hence `configure` aims to be lazy, rather than being an absolute command meaning "never run during the configuration phase".

## 4. Realization Differs from the Initialization Phase and from Execution

Gradle typically describes the build lifecycle as:

1. **Initialization:** locates settings, determines the root and subprojects of the build.
2. **Configuration:** evaluates build scripts/plugins, registers tasks, executes necessary configuration actions, and builds the task graph.
3. **Execution:** processes selected tasks and runs eligible actions.

**Task realization** is the creation/configuration of **a `Task` object** while managing the task model. It is **not** another name for the **Initialization** phase of the entire build.

```mermaid
flowchart TD
    A["Initialization: settings.gradle(.kts)"] --> B["Configuration: build.gradle(.kts) and plugins"]
    B --> C["Task registration: tasks.register"]
    C --> D{"Does Gradle need the task instance?"}
    D -- "No" --> E["Keep TaskProvider; avoid creating/configuring task"]
    D -- "Yes" --> F["Realization: create Task instance"]
    F --> G["Run configuration actions"]
    G --> H{"Is task in the execution plan?"}
    H -- "No" --> I["Created but not executed"]
    H -- "Yes" --> J["Execution: check status, run actions if needed"]
```

Realization can happen because:

- The user requests the task, or another task has a **strong dependency** on it.
- Calls to `TaskProvider.get()`, `tasks.getByName(...)`, `tasks.create(...)`, or eager APIs.
- A plugin or script enumerates/configures all tasks eagerly.
- Another API needs access to the `Task` instance to set up the model.

**Realization does not guarantee actions will run.** A task may be realized to determine dependency relationships without ending up in the final executed set; or it may be in the plan yet marked `UP-TO-DATE`, `NO-SOURCE`, or `SKIPPED`.

Conversely, a registered but unrealized task cannot run its actions, because there is no object yet for Gradle to orchestrate its work.

## 5. Runnable Example: Seeing Registration, Configuration, and Execution Clearly

Create a single-module project:

```text
task-provider-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

Wrapper files can be generated once using an installed compatible Gradle version, e.g., `gradle wrapper --gradle-version 8.5`. Afterwards, use `./gradlew` on Linux/macOS or `gradlew.bat` on Windows. This example uses only built-in tasks, so it needs no external plugins/libraries or JDK compiler, though it still needs a JVM supported by the Gradle version in use.

**`settings.gradle`:**

```groovy
rootProject.name = 'task-provider-lab'
```

**`build.gradle` (complete, Groovy DSL):**

```groovy
def prepareProvider = tasks.register('prepare') {
    group = 'learning'
    description = 'Prepare input for review'

    doLast {
        println 'ACTION prepare'
    }
}

def reviewProvider = tasks.register('review') {
    group = 'learning'
    description = 'Review the prepared input'

    dependsOn(prepareProvider)

    doLast {
        println 'ACTION review'
    }
}

// Add configuration to an already registered task without calling get().
reviewProvider.configure {
    doFirst {
        println 'ACTION review preflight'
    }
}

tasks.register('unrelated') {
    group = 'learning'
    description = 'Task unrelated to review'

    doLast {
        println 'ACTION unrelated'
    }
}
```

The build has all three tasks `prepare`, `review`, and `unrelated` at the **registration level**, yet when invoking `review`, `unrelated` does not need to be instantiated or run. `review` uses `dependsOn(prepareProvider)` directly; **there is no `prepareProvider.get()`**.

### 5.1. Running `review`

```bash
./gradlew -q review
```

Stdout printed by the example actions, in exact order:

```text
ACTION prepare
ACTION review preflight
ACTION review
```

Explanation:

1. Gradle registers the three tasks during build configuration.
2. Requesting `review` makes Gradle need `review` and its strong dependency `prepare`.
3. Gradle realizes/configures the needed tasks. The configuration action added via `reviewProvider.configure` attaches a `doFirst` to `review`.
4. `prepare` runs before `review` due to `dependsOn`.
5. `review`'s `doFirst` runs before its own `doLast`.

There is no `ACTION unrelated` because no task in the plan requires it.

### 5.2. Running `unrelated`

```bash
./gradlew -q unrelated
```

Stdout from the action:

```text
ACTION unrelated
```

The other two tasks were *registered in the script* yet did not execute. In this standalone build with no other eager APIs/plugins, Gradle can also avoid **realizing** those two tasks.

### 5.3. Viewing the Task Graph Without Running Actions

```bash
./gradlew review --dry-run
```

Illustrative task lines:

```text
> Task :prepare SKIPPED
> Task :review SKIPPED
```

`--dry-run` still needs to resolve the execution plan and can therefore cause relevant tasks to be realized/configured; it only **skips running actions**. Hence you do not see the `ACTION ...` lines from `doFirst`/`doLast`. **Do not use `--dry-run` as an exact measurement of "which tasks were instantiated".**

### 5.4. Observing Configuration Actions Under Controlled Conditions

If you want to observe when the **configuration action** runs in the example, you can add this at the top of the `reviewProvider.configure` block:

```groovy
reviewProvider.configure {
    println 'CONFIG review'
    doFirst {
        println 'ACTION review preflight'
    }
}
```

This is a **replacement snippet** for the `reviewProvider.configure` block in the original script, not a second block to append on top. `CONFIG review` will appear when Gradle **configures the `review` `Task` instance**, before the `review preflight`/`review` actions if the task actually executes. With `./gradlew -q unrelated` in an isolated project with no other eager lookups, `CONFIG review` typically **does not appear**.

Note: the `CONFIG review` line is a side effect used for learning and should not be kept in real builds. Configuration can be reused via the configuration cache, so **do not infer general behavior solely from how many times `println` appears** when caching is active.

## 6. The Same Example in Kotlin DSL

You can reuse the build name, but **replace** the Groovy files in section 5 with their `.kts` counterparts. Do not keep both `build.gradle` and `build.gradle.kts` in the same role expecting Gradle to merge them.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "task-provider-lab"
```

**`build.gradle.kts`:**

```kotlin
val prepareProvider = tasks.register("prepare") {
    group = "learning"
    description = "Prepare input for review"

    doLast {
        println("ACTION prepare")
    }
}

val reviewProvider = tasks.register("review") {
    group = "learning"
    description = "Review the prepared input"

    dependsOn(prepareProvider)

    doLast {
        println("ACTION review")
    }
}

reviewProvider.configure {
    doFirst {
        println("ACTION review preflight")
    }
}

tasks.register("unrelated") {
    group = "learning"
    description = "Task unrelated to review"

    doLast {
        println("ACTION unrelated")
    }
}
```

The command `./gradlew -q review` prints the three lines `ACTION prepare`, `ACTION review preflight`, and `ACTION review` just like the Groovy version. The **syntactic differences** are `val`, double-quoted strings, and Kotlin lambdas; the **semantics of `TaskProvider`, registration, and realization remain unchanged**.

In Kotlin DSL you can use typed registration, such as `tasks.register<Copy>("copyFiles") { ... }`. In Groovy DSL, the closest equivalent is `tasks.register('copyFiles', Copy) { ... }`. Typed providers allow configuring the task type's exact API without forcing the task to be created immediately.

## 7. Typed `TaskProvider` and Plugin-Provided Tasks

Most Java plugins pre-register tasks such as `compileJava`, `classes`, `test`, and `jar`. You **do not** register a duplicate name to adjust them; instead, retrieve the `TaskProvider` of the existing task and **configure** it.

### 7.1. Groovy DSL Example with Java 17

Structure:

```text
java-provider-demo/
├── settings.gradle
├── build.gradle
└── src/main/java/demo/Hello.java
```

Assume the Wrapper has been added as in section 5 and JDK 17 is installed or a matching Java toolchain is available.

**`settings.gradle`:**

```groovy
rootProject.name = 'java-provider-demo'
```

**`build.gradle`:**

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

// compileJava is already registered by the java plugin.
// named returns TaskProvider<JavaCompile>, without forcing Task instance creation.
def compileProvider = tasks.named('compileJava', JavaCompile)

compileProvider.configure {
    options.encoding = 'UTF-8'
}

def classesProvider = tasks.named('classes')

tasks.register('verifyClasses') {
    group = 'verification'
    description = 'Make sure Java classes have been prepared'
    dependsOn(classesProvider)

    doLast {
        println 'Java classes are available'
    }
}
```

**`src/main/java/demo/Hello.java`:**

```java
package demo;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello, Gradle!");
    }
}
```

With the Java plugin, `compileJava` has type `JavaCompile`; `tasks.named('compileJava', JavaCompile)` retrieves the already known provider, and `compileProvider.configure` schedules setting the encoding on the compilation task. `classes` is a lifecycle task that depends on the required class-producing steps. `verifyClasses` uses `dependsOn(classesProvider)` so Gradle ensures classes are prepared before `verifyClasses`'s action runs.

Commands:

```bash
./gradlew -q verifyClasses
java -cp build/classes/java/main demo.Hello
```

If the build environment and toolchain satisfy requirements, the line printed by `verifyClasses` is:

```text
Java classes are available
```

The line printed by the Java program is:

```text
Hello, Gradle!
```

You can also verify independently with JDK 17 without Gradle:

```bash
mkdir -p manual-classes
javac -d manual-classes src/main/java/demo/Hello.java
java -cp manual-classes demo.Hello
```

The program's output is still `Hello, Gradle!`. On Windows, adapt the directory-creation command and Wrapper invocation to your shell syntax. `verifyClasses` only prints a message; it **does not prove the bytecode runs properly in every environment**, which is why the example also runs `java` to execute the actual Java class.

### 7.2. Kotlin DSL Equivalent

This is the **replacement file** `build.gradle.kts`, along with the Java source and matching Kotlin settings script:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

val compileProvider = tasks.named<JavaCompile>("compileJava")

compileProvider.configure {
    options.encoding = "UTF-8"
}

val classesProvider = tasks.named("classes")

tasks.register("verifyClasses") {
    group = "verification"
    description = "Make sure Java classes have been prepared"
    dependsOn(classesProvider)

    doLast {
        println("Java classes are available")
    }
}
```

Change `settings.gradle` to `settings.gradle.kts` with `rootProject.name = "java-provider-demo"`. Commands and functional results remain the same. Typed providers differ in syntax, not in lazy principles.

**Note:** if you omit `plugins { id 'java' }` (or `plugins { java }` in Kotlin), `compileJava` and `classes` may not exist; `tasks.named('compileJava')` will fail because it does not create a new task.

## 8. Why Does `get()` Easily Break Configuration Avoidance?

Compare two ways of connecting tasks:

**Avoid doing this just to declare a dependency:**

```groovy
def prepareProvider = tasks.register('prepare') {
    doLast {
        println 'prepare'
    }
}

tasks.register('review') {
    dependsOn(prepareProvider.get())
}
```

`prepareProvider.get()` requests the `Task` instance **as soon as that expression is evaluated**. Here it sits inside `review`'s configuration action; when `review` is configured, `prepare` can be realized earlier than necessary. In other contexts, if `get()` appears directly at the top level of a script, it can force `prepare` to realize during configuration even when the user does not request any related task.

**Recommended approach:**

```groovy
def prepareProvider = tasks.register('prepare') {
    doLast {
        println 'prepare'
    }
}

tasks.register('review') {
    dependsOn(prepareProvider)
}
```

In this version, `dependsOn` accepts the **provider** and Gradle realizes the dependency automatically when building the task graph. You do not need to touch the `Task` object just to say "review needs prepare".

### When Is `get()` Allowed?

It is not strictly forbidden. If you genuinely need the **`Task` instance** to interact with an API that does not accept a `Provider`, `get()` is valid. Before using it, however:

1. Check whether the API supports `TaskProvider`, `Provider`, or task dependency notation.
2. Check whether the task can be configured via `provider.configure { ... }`.
3. Check whether `get()` appears at the top level of the build script, inside another task's configuration, or inside a large loop.
4. If you only need the name, use `provider.name` / `getName()` instead of `provider.get().name`.

**Tip for telling them apart:** `TaskProvider.get()` is designed to retrieve a **`Task` instance**; `Property<T>.get()` retrieves an **input value**. Both can turn lazy work into eager work, yet the retrieved object differs. Do not call `get()` on input providers during the configuration phase just to concatenate strings and assign them to a task when the API allows `map`, `flatMap`, or `set(provider)`.

## 9. Eager APIs vs. Lazy APIs: Choosing the Right Replacement Pair

| Purpose | Eager API to Minimize | Lazy API to Prefer |
| --- | --- | --- |
| Create a new task | `tasks.create('x')`, Groovy syntax `task x { ... }` | `tasks.register('x') { ... }` |
| Look up an existing task | `tasks.getByName('x')`, `tasks.findByName('x')` when receiving instance | `tasks.named('x')` |
| Configure all tasks | `tasks.all { ... }` | `tasks.configureEach { ... }` |
| Configure tasks of a type | `tasks.withType(Test) { ... }` (eager Groovy closure) | `tasks.withType(Test).configureEach { ... }` |
| Configure one task by name | Groovy syntax `someTask { ... }` can force realization | `tasks.named('someTask') { ... }` or `provider.configure { ... }` |
| Use a task as a dependency | `dependsOn(provider.get())` | `dependsOn(provider)` |
| Iterate tasks to find by name | `tasks.each { ... }`, `tasks.matching { ... }` can realize many tasks | `tasks.named('exactName')` when name is known; use lazy filtering APIs appropriately |

**Important:** `withType(Test)` alone can create a view without immediately realizing every task; **attaching a closure directly** like `tasks.withType(Test) { ... }` is the eager case in the guide. `withType(Test).configureEach { ... }` keeps configuration actions lazy.

A practical example with the Java plugin:

```groovy
plugins {
    id 'java'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

This is a **configuration snippet**. It does not automatically add JUnit dependencies or create test classes; you must declare appropriate test engine/dependencies when running real tests. However, it sets configuration policy for **`Test`-typed tasks when they get realized**, including `Test` tasks registered later.

In Kotlin DSL:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

It only touches `Test`-type tasks that are or will be brought into the model, instead of configuring all tasks as soon as the script is read.

## 10. Avoid Configuring Another Task Inside the Current Task's Configuration Action

A very common anti-pattern:

```groovy
def checkProvider = tasks.register('checkDocs')
def verifyProvider = tasks.register('verifyDocs') {
    // Do not mutate checkDocs here:
    checkProvider.get().dependsOn(this)
}
```

This is a **wrong-code illustration**, not code to run. At the time Gradle configures `checkDocs`, `verifyDocs` may **not have been realized yet**, so the `dependsOn` configuration placed inside `verifyDocs` has not run. As a result, `checkDocs` might not depend on `verifyDocs` as the author intended. Calling `get()` also breaks `checkDocs`'s laziness.

Configure **each task inside its own configuration action**:

```groovy
def checkProvider = tasks.register('checkDocs')
def verifyProvider = tasks.register('verifyDocs') {
    doLast {
        println 'Verified docs'
    }
}

checkProvider.configure {
    dependsOn(verifyProvider)
}
```

Now `checkDocs` always has its `dependsOn` relationship to the `verifyDocs` provider when configured. The fact that `verifyDocs` has no `Task` instance yet when the script runs **does not lose** the dependency.

Gradle's guide emphasizes: **only mutate the current task inside that task's configuration action**. Relying on side effects on other tasks is a latent bug as Gradle optimizes realization order, and may be restricted further in newer Gradle releases.

## 11. Task Graph: Strong Dependencies vs. Ordering Constraints

When using `TaskProvider` to connect tasks, you need to know whether an API **forces the other task to run** or only **orders them if both are already selected**.

| Relationship | Meaning | Can Cause the Referenced Task to Be Selected/Realized with the Current Task? |
| --- | --- | --- |
| `dependsOn(provider)` | Current task **depends on** referenced task | **Yes**, strong relationship |
| `finalizedBy(provider)` | Specifies a finalizer task for the current task | **Yes** when task executes appropriately, strong relationship |
| `mustRunAfter(provider)` | If both are selected, current task must run after the other | **No** merely from ordering relationship |
| `shouldRunAfter(provider)` | Prefers order if both are selected; may be ignored in certain situations | **No** merely from ordering relationship |

Example that **does not create an automatic dependency**:

```groovy
def lint = tasks.register('lintDocs') {
    doLast { println 'LINT' }
}

tasks.register('packageDocs') {
    mustRunAfter(lint)
    doLast { println 'PACKAGE' }
}
```

Running only `./gradlew -q packageDocs` produces action output `PACKAGE` and **does not automatically run `lintDocs`**. Running `./gradlew -q lintDocs packageDocs` ensures `lintDocs` executes before `packageDocs` due to `mustRunAfter`.

If the business requirement is "never package before linting", use:

```groovy
tasks.register('packageDocs') {
    dependsOn(lint)
    doLast { println 'PACKAGE' }
}
```

With the second version, running just `packageDocs` brings `lintDocs` into the plan. **Do not use `mustRunAfter` as a substitute for `dependsOn`.**

`finalizedBy` can be used for post-task cleanup or summaries, though its semantics when tasks are skipped/fail must be considered separately; do not assume it equals a reversed `dependsOn`.

## 12. Task Realization Does Not Necessarily Happen in a Fixed Order

A practical consequence of configuration avoidance is that realization order **is not a contract for placing business logic**.

For example:

```groovy
def alpha = tasks.register('alpha') {
    println 'CONFIG alpha'
    doLast { println 'ACTION alpha' }
}

tasks.register('beta') {
    dependsOn(alpha)
    println 'CONFIG beta'
    doLast { println 'ACTION beta' }
}
```

If you run `./gradlew -q beta`, what is **guaranteed by the dependency relationship** is that `ACTION alpha` happens before `ACTION beta`. Both `CONFIG alpha` and `CONFIG beta` happen when the tasks are configured; **do not design logic around their relative order** or rely on them running on every build when the configuration cache is enabled.

If you need to produce data for `beta` to use, put that data in the task's input properties or in `alpha`'s **output**, wired via an appropriate `Provider`/dependency. Do not place a script-global mutable variable modified in `alpha`'s configuration action and expect `beta`'s configuration action to read the updated value.

A very useful rule of thumb: **configuration actions set up the plan; task actions do the work.** Do not upload artifacts, delete files, or execute commands inside configuration blocks just to "do it ahead of time"; put that work in the appropriate task action, declaring inputs/outputs if needed.

## 13. `TaskProvider` Does Not Replace Input/Output Tracking

Configuration avoidance is **different** from:

- **Incremental build / up-to-date checks:** checking whether inputs/outputs changed to decide whether task actions need to re-run.
- **Build cache:** potentially reusing previously produced task outputs when the task and cache policy permit.
- **Configuration cache:** potentially reusing configuration state across eligible invocations.
- **Parallel execution:** running independent tasks concurrently when conditions and configuration allow.

`tasks.register` helps Gradle **avoid instantiating/configuring unused tasks**; it does not by itself make an output-producing task cacheable or incremental. For tasks you write to work properly, you still need `@Input`, `@OutputFile`, `@InputFiles`, etc., or equivalent APIs if the task creates/reads data.

For example, a `Copy` task already has the task type's input/output mechanisms; you just configure the appropriate source and destination:

```groovy
def copyDocs = tasks.register('copyDocs', Copy) {
    from(layout.projectDirectory.dir('docs'))
    into(layout.buildDirectory.dir('copied-docs'))
}
```

This is a **build script snippet**: if the `docs/` directory has no files, the task may report `NO-SOURCE` or create no files. The focus here is that `register` returns a `TaskProvider<Copy>` and paths are supplied to the task; you should not call `copyDocs.get()` just to set `from`/`into`.

When a task needs to consume a file generated by another task, it is best to wire the **output `Provider`** (e.g., `Provider<RegularFile>`) rather than assembling string paths manually and adding unnecessary manual `dependsOn`. Gradle can infer task dependencies from a `Provider` carrying task provenance, depending on the API/task property involved.

## 14. Common Errors and How to Fix Them

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| `./gradlew help` is slow due to configuring many tasks | Using `tasks.create`, `tasks.all`, iterating all tasks, or `getByName` | Gradually migrate to `register`, `named`, `configureEach`; re-measure. |
| `UnknownTaskException` when calling `tasks.named('x')` | Task not registered yet or plugin not applied | Apply the right plugin first or use `register` when you own the new task. |
| Duplicate task name | Calling `register('x')` multiple times | Register once; subsequent places use `named('x')`/provider `configure`. |
| Thinking `tasks.register` runs logic inside `doLast` | Confusing registration and execution | Invoke the task via the Wrapper or wire dependencies; do not expect side effects at registration time. |
| Task realized unexpectedly early | `provider.get()`, `getByName`, or eager APIs present | Pass `TaskProvider` directly and configure via `configure`. |
| Setting `dependsOn` for another task inside a configuration action | Side effect only happens if the current task is realized | Set `dependsOn` inside the configuration action of the **consuming task**. |
| `mustRunAfter` does not make the preceding task appear | Ordering constraint is not a dependency | Use `dependsOn` if the other task must run. |
| Task realized yet no `ACTION ...` appears | Not selected/executed, or action skipped due to outcome | Check task graph, `--dry-run`, `UP-TO-DATE`/`SKIPPED` output, `onlyIf` conditions. |
| `--dry-run` does not compile Java or run tests | Dry-run disables task actions | Run for real to verify code/tests; dry-run only inspects the plan. |
| Kotlin `Unresolved reference` configuring Java tasks | Missing plugin/typed accessor or wrong DSL usage | Apply the right plugin; use `tasks.named<JavaCompile>("compileJava")` and matching Kotlin APIs. |
| Unstable `CONFIG` log ordering | Configuration actions run lazily; cache/plugins affect realization | Do not build logic on configuration count/order; model inputs/outputs explicitly. |

### Some Anti-Patterns to Avoid

**Anti-pattern A — forcing task creation when only configuration is needed:**

```groovy
tasks.getByName('test').maxHeapSize = '1g'
```

If `test` exists, this can cause early realization. Better approach:

```groovy
tasks.named('test', Test) {
    maxHeapSize = '1g'
}
```

**Anti-pattern B — configuring all `Test` tasks eagerly:**

```groovy
tasks.withType(Test) {
    maxHeapSize = '1g'
}
```

Use:

```groovy
tasks.withType(Test).configureEach {
    maxHeapSize = '1g'
}
```

**Anti-pattern C — confusing `TaskProvider` with the `Task` object:**

```groovy
def p = tasks.register('report')
p.get().description = 'A report'
```

Use:

```groovy
def p = tasks.register('report')
p.configure {
    description = 'A report'
}
```

Both approaches can achieve the same configuration result, yet the second **does not force realization just to assign `description`**.

## 15. Roadmap for Migrating Projects That Use Eager APIs

In legacy projects with many `task foo { ... }`, `tasks.create`, and `tasks.all`, you do not have to fix everything in one huge pass. A safe plan:

1. **Measure the baseline:** run a lightweight command such as `./gradlew help` and record configuration time / appropriate profiling reports. Do not optimize by intuition.
2. **Fix eager loops:** replace `tasks.all { ... }` with `tasks.configureEach { ... }`; replace `tasks.withType(Test) { ... }` with `tasks.withType(Test).configureEach { ... }`.
3. **Fix eager lookups:** replace `getByName` or Groovy-style task blocks with `tasks.named` to configure existing tasks.
4. **Fix eager task creation:** replace `tasks.create`/`task x` with `tasks.register`.
5. **Fix task wiring:** pass providers directly to `dependsOn`/`builtBy` or use output provider APIs; remove unnecessary `get()` calls.
6. **Eliminate side effects in configuration actions:** only modify the current task object; move file creation/deletion/downloading into proper task actions.
7. **Test behavior:** compare `--dry-run` of key commands, run real builds/tests, and ensure the dependency graph has not lost tasks.
8. **Re-measure:** especially for commands that do not need most tasks (`help`, `properties`, or a single simple task). Improvement varies by plugins, build size, and caching.

Whenever possible, write tests for build logic/plugins using **Gradle TestKit**. This catches task-wiring bugs much better than merely checking that scripts have no syntax errors.

### How to Observe Realized Tasks

Gradle documentation describes analyzing with **Build Scan** and its configuration performance section to see which tasks:

- Were created immediately due to eager APIs.
- Were realized during configuration due to `get()` or eager lookups.
- Were created while computing the task graph because they were actually needed.
- Did not have to be created during that build.

You can start with `./gradlew help --scan` in environments where Build Scan is permitted, though check build-information sharing policies before publishing reports to an external service. Do not put `println` in hundreds of configuration actions as a production measurement mechanism; that both creates noise and hurts performance.

## 16. Review Questions and Answers

**1.** Has `def p = tasks.register('foo')` created a `Task` object yet?

**Answer:** Not necessarily. Gradle knows about the task and holds a `TaskProvider`; the `Task` object may only be created upon realization.

**2.** Does `p.configure { description = 'X' }` immediately execute `description = 'X'`?

**Answer:** Usually it registers the action to run when the task is realized; **if the task is already realized**, the action can run immediately. Therefore, do not treat configuration actions as task action invocations.

**3.** Does `p.get()` run `doLast`?

**Answer:** No. It forces realization and configuration of the `Task` instance; it does not execute task actions itself.

**4.** What is the difference between `tasks.register('foo')` and `tasks.named('foo')`?

**Answer:** `register` creates a new registration, while `named` returns a provider for an already registered/existing task. Do not use `register` a second time to add configuration under the same name.

**5.** If task `B` must run after task `A` **and requires `A`**, use `mustRunAfter` or `dependsOn`?

**Answer:** `dependsOn`. `mustRunAfter` only enforces order when both tasks are already selected.

**6.** Why is `dependsOn(p)` better than `dependsOn(p.get())`?

**Answer:** Gradle accepts a `TaskProvider` to describe dependencies, so there is no need to force realization just to obtain a `Task` instance.

**7.** If Gradle configures `alpha`, will it definitely run `alpha` during execution?

**Answer:** No. A task can be realized by eager APIs or graph construction without being executed; and a task in the graph may skip actions depending on its outcome.

**8.** Is `tasks.withType(Test) { ... }` the same as `tasks.withType(Test).configureEach { ... }`?

**Answer:** Not from a configuration avoidance standpoint. Directly passing a closure can be eager; `configureEach` defers configuration for matching tasks until needed.

**9.** `./gradlew review --dry-run` did not print `ACTION review`. Does that mean `review` was not realized?

**Answer:** You cannot conclude that. Dry-run may realize tasks to compute the schedule while disabling actions, hence no `ACTION` line appears.

**10.** Is placing `checkProvider.get().dependsOn(verify)` inside `verify`'s configuration action safe?

**Answer:** No. `verify`'s configuration action might not run when `check` gets realized, losing the dependency. Place `dependsOn(verifyProvider)` inside `check`'s own configuration action.

**11.** A task is registered lazily yet takes a long time to re-run even when inputs haven't changed. Will simply replacing `get()` with `configure` solve it?

**Answer:** Not necessarily. Configuration avoidance reduces **task creation/configuration** overhead; checking inputs/outputs, incremental builds, caching, and task actions are separate concerns.

**12.** How do you configure `compileJava` from the Java plugin without instantiating the task eagerly?

**Answer:** After applying the plugin, use `tasks.named('compileJava', JavaCompile) { ... }` in Groovy or `tasks.named<JavaCompile>("compileJava") { ... }` in Kotlin. Do not re-`register` `compileJava`.

## 17. Official Reference Documentation

- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): main guide on configuration avoidance, lazy/eager API comparisons, `TaskProvider`, task relationships, and anti-patterns for modifying other tasks.
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): how to register/configure tasks and the boundary between configuration and execution.
- [Gradle — TaskProvider API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/TaskProvider.html): signatures for `configure(Action)`, `getName()`, and inherited methods.
- [Gradle — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task types, task configuration, and execution.
- [Gradle — Lazy vs. Eager Evaluation](https://docs.gradle.org/current/userguide/lazy_eager_evaluation.html): when `configureEach` is needed and impacts on large builds.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): avoiding early `get()`, managing inputs/outputs, and provider relationships.

**Core summary:** **`register`** creates a registration and returns a **`TaskProvider`**; **`configure`** declares how to configure the task when needed; **realization** instantiates the `Task` and applies configuration; **execution** performs the work if the task is selected and not skipped. Using `named`, `configureEach`, and provider-based task relationships lets Gradle avoid instantiating unneeded tasks while keeping the task graph clear, accurate, and extensible.
