# Common Errors Caused by Property Names, Data Types, and Configuration Timing in Gradle Groovy DSL

## 1. Lesson Objectives

Gradle Groovy DSL uses concise syntax, such as **version = '1.0'**, **dependencies { implementation 'group:module:version' }**, or **tasks.register('hello') { ... }**. Groovy's flexibility leads to three very common classes of errors:

- **Property names**: is the name spelled accurately, and does it belong to `Project`, a plugin extension, a task, an object inside a block, or a Groovy variable?
- **Data types**: is the value a `String`, `Integer`, `Boolean`, `File`, `Provider`, `Property`, or another typed object?
- **Configuration timing**: when the value is accessed, has the plugin/task been created yet; is the logic running during configuration or execution; has the value been provided or finalized?

This lesson helps you pinpoint the real causes behind **unknown property**, **could not find method**, **cannot set value**, **no value available**, and "build succeeds with wrong behavior." You will learn how to consult the API, fix the right object, and apply modern lazy APIs without relying on **afterEvaluate** for everything.

## 2. How Property Names Work in Groovy DSL

### 2.1. Not Every Name Belongs to `Project`

At the top level of **build.gradle**, **version** and **group** are normally properties of the **Project** object:

~~~groovy
group = 'com.example'
version = '1.0.0'

println project.group
println project.version
~~~

However, inside a task configuration block:

~~~groovy
tasks.register('inspect') {
    group = 'verification'
    description = 'Check configuration'
    doLast {
        println 'Inspection complete'
    }
}
~~~

**group** here is **Task.group**, not **Project.group**. If you need both, write them explicitly:

~~~groovy
project.group = 'com.example'

tasks.register('inspect') {
    group = 'verification'
}
~~~

Name collisions create subtle bugs: both values are valid, the build may still succeed, yet the module gets published under the wrong group or the task appears in the wrong group if placed in the wrong block.

Inside **application { ... }**, a name like **mainClass** belongs to the Application plugin extension; inside **dependencies { ... }**, **implementation** is resolved on the dependency handler for the matching configuration; inside **tasks.named('jar') { ... }**, **archiveBaseName** belongs to the archive task. A name that is meaningful in one block is not guaranteed to have meaning in another.

### 2.2. Property Syntax, Getters/Setters, and Method Calls

Groovy lets you write **project.version** instead of **project.getVersion()**, and **project.version = '1.0'** instead of **project.setVersion('1.0')** when the API exposes matching getters/setters. Still, these two calls have different meanings:

~~~groovy
repositories {
    mavenCentral()           // method call
}

version = '1.0'              // property assignment
~~~

Mistakenly writing **mavenCentral = true** or **version('1.0')** can fail because you are calling the wrong kind of API. When Javadoc only shows **getX()** and **setX(...)** methods, cross-check the Groovy DSL Reference to confirm the property name. Groovy names are case-sensitive: **mainClass** differs from **mainclass** and **archiveBaseName** differs from **archiveBasename**.

### 2.3. Local Variables, Extra Properties, and Build Properties

These three are not synonymous:

~~~groovy
def localTag = 'preview'           // script local variable
ext.releaseChannel = 'preview'    // extra property attached to Project
def releaseTag = providers.gradleProperty('release.tag').orElse('dev')
~~~

- **localTag** is a Groovy lexical variable; it does not automatically become a project property.
- **releaseChannel** is an extra property attached to the `Project` object; reading it elsewhere requires accessing the proper object and scope.
- **releaseTag** in this example is a **Provider<String>** created from a build-level Gradle property, defaulting to **dev**.

**providers.gradleProperty('key')** can read from **-P**, Gradle property sources following precedence rules, and the appropriate **gradle.properties**. It does not automatically read arbitrary extra properties or per-subproject **gradle.properties** files. In Gradle 9.x, dynamic parent property lookup in multi-project builds was deprecated; use explicit build-level inputs or pass configuration explicitly rather than implicitly searching parent projects.

## 3. Property Name Errors and Fixes

### 3.1. Typos or Renamed APIs

**Broken snippet for recognizing the error—do not use in real builds:**

~~~groovy
plugins {
    id 'application'
}

application {
    mainClas = 'demo.Main' // wrong: missing s
}
~~~

**Correct:**

~~~groovy
application {
    mainClass = 'demo.Main'
}
~~~

If Gradle reports **Could not set unknown property 'mainClas' for extension ...**, verify the exact name in the documentation for your plugin and Gradle version. Do not blindly copy API names from old online snippets.

For the **Jar** task, the modern property is **archiveBaseName**:

~~~groovy
plugins {
    id 'java'
}

tasks.named('jar', Jar) {
    archiveBaseName.set('sample-library')
}
~~~

Names like **archiveBaseNames** or **archiveBasename** are not equivalent. Each **Property<T>** has its own data type and API; writing **set(...)** makes it clear you are configuring a property rather than calling an arbitrary function.

### 3.2. Plugin Has Not Created the Block or Configuration

The following snippet fails because the corresponding plugin is not applied:

~~~groovy
application {
    mainClass = 'demo.Main'
}
~~~

**application** is not a Groovy language keyword; it is a DSL block provided by a plugin. Proper configuration:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}
~~~

Similarly, the **implementation** configuration inside **dependencies { implementation '...' }** is provided by Java-supporting plugins (such as **java**, **java-library**, **application**). When encountering **Could not find method implementation() on dependency handler**, check plugins and blocks before changing dependency coordinates.

### 3.3. Property Exists, but Wrong Object Is Configured

Example:

~~~groovy
version = '2.0'

tasks.register('packageReport') {
    version = '4.0'
}
~~~

This is not an example to run: a regular **Task** does not have `Project`'s **version** property. Rather than setting `version` inside a task, use **project.version = '2.0'** outside the task block; if the task needs to read `version`, pass it as an explicit input value.

Checklist when a property error occurs:

1. Check **which object** is mentioned in the error message: root project, task, extension, dependencies, or settings.
2. Verify the **plugin** is applied and its version supports that property.
3. Consult the **Groovy DSL Reference** or Javadoc for that exact object.
4. Check casing, suffixes like **Name**, **File**, **Directory**, and singular/plural names.
5. Determine whether it is a **read property**, **assigned property**, or **method with parameters**.

### 3.4. Task Names and Project Names Do Not Share the Same Namespace

**project(':utils')** refers to a subproject included in **settings.gradle**; **tasks.named('utils')** searches for a task named **utils**. If there is no **test** task in the current project, **tasks.named('test')** fails even if another subproject has **:service:test**. Run:

~~~bash
./gradlew projects
./gradlew tasks --all
./gradlew :service:tasks --all
~~~

The last command is only valid when **:service** actually exists. In multi-module builds, invoke tasks with their full path **:module:task** and avoid guessing names from directory names.

## 4. Data Type Errors: `String`, `Boolean`, `Integer`, `File`, and `Provider`

### 4.1. The String `'false'` Is Still Truthy in Groovy

This is a dangerous pitfall because the code may **produce no error**:

~~~groovy
def enabled = 'false'
if (enabled) {
    println 'ENABLED'
}
~~~

**Stdout:**

~~~text
ENABLED
~~~

Groovy treats any **non-empty String** as true in truthiness checks. Meanwhile, **-Pfeature.enabled=false** supplies the string **'false'**, not Boolean `false`. Hence writing **if (project.findProperty('feature.enabled'))** can enter the wrong branch.

Parse strictly:

~~~groovy
def featureEnabled = providers.gradleProperty('feature.enabled').map { raw ->
    if (raw != 'true' && raw != 'false') {
        throw new GradleException('feature.enabled must be true or false')
    }
    raw == 'true'
}.orElse(false)
~~~

This yields a **Provider<Boolean>** defaulting to `false`. Read the value where actually needed. Using **Boolean.parseBoolean('typo')** returns `false` for any string other than **true** and can mask configuration typos; when users must enter one of two choices, validate as shown above.

### 4.2. Numeric Project Properties Are Still Usually Strings

File **gradle.properties**:

~~~properties
demo.repeat=3
~~~

Do not assume this is an `int`. You can map and validate its range:

~~~groovy
def repeatCount = providers.gradleProperty('demo.repeat').map { raw ->
    int parsed = Integer.parseInt(raw)
    if (parsed < 1 || parsed > 5) {
        throw new GradleException('demo.repeat must be in [1, 5]')
    }
    parsed
}.orElse(2)
~~~

**repeatCount** is a `Provider` representing an `Integer`. If **-Pdemo.repeat=abc** is passed, **Integer.parseInt** fails when the provider is evaluated; the error comes from build input, not Java class compilation. If the property is omitted, the default is `2`.

### 4.3. `Provider<T>` Differs from `Property<T>`

| Type | Nature | Usage |
| --- | --- | --- |
| **String**, **int**, **boolean** | Direct value | Initialize and use per type |
| **Provider<T>** | Value that may be computed later; typically read-only | **map**, **flatMap**, **orElse**, **get** |
| **Property<T>** | Typed property configurable with a value or `Provider` | **set**, **convention**, **get** |
| **DirectoryProperty**, **RegularFileProperty** | Properties representing directories/files in the Gradle model | **set**, **dir**, **file** per API |
| **ListProperty<T>**, **SetProperty<T>**, **MapProperty<K,V>** | Typed collection properties | **add**, **addAll**, **put**, **set** |

**Property.set(value)** writes a value; **Property.set(provider)** links it to a value source. **Property.convention(default)** sets an overridable default. **Provider.orElse(default)** provides a fallback; **Provider.get()** reads the actual value and can fail if missing.

Example for a Java task:

~~~groovy
tasks.named('jar', Jar) {
    archiveBaseName.set('dsl-library')
}
~~~

This property accepts a **String**, not an arbitrary `Integer`, `File`, or `boolean`. Some Groovy APIs may perform implicit type conversions; do not rely on automatic coercion when passing values through strongly typed `Property`/`Provider` APIs.

### 4.4. A File Path Is Not the Same as a `String` or `DirectoryProperty`

~~~groovy
def pathText = 'reports'                         // String
def pathFile = file('reports')                   // java.io.File
def outputDir = layout.buildDirectory.dir('reports') // Provider<Directory>
~~~

When configuring a **Copy** task, use the task's own methods:

~~~groovy
tasks.register('copyReports', Copy) {
    from('src/report-templates')
    into(layout.buildDirectory.dir('reports'))
}
~~~

This example only produces useful output if the source directory exists; it is an **API illustration**, not a standalone application. Do not confuse **into** with a property named **outputDirectory** on a different task type. If an API expects a **RegularFileProperty**, pass a suitable file provider; if it expects a **DirectoryProperty**, pass a directory provider.

### 4.5. Single vs. Double Quotes Change String Values

~~~groovy
def moduleName = 'billing'
println 'module=$moduleName'
println "module=$moduleName"
~~~

**Stdout:**

~~~text
module=$moduleName
module=billing
~~~

Single-quoted strings keep literal **$** characters; double-quoted strings (GString) allow interpolation. When constructing artifact names or paths containing versions, using the wrong quote style can leave literal **$** signs in filenames instead of values. For values from a `Provider`, prefer **map** for lazy transformation rather than forcing them into a `GString` and reading them eagerly during configuration.

### 4.6. Java Toolchain Requires the Proper Type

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

**JavaLanguageVersion.of(17)** constructs the expected object type. This does not mean every property named **languageVersion** accepts the string **'17'**. Check the plugin's own API. In the same script, **version = '1.0'** on the project makes sense because it is an artifact version, not a `JavaLanguageVersion`.

## 5. Timing Errors: Configuration, Execution, and Lazy APIs

### 5.1. Gradle's Three Phases

~~~text
INITIALIZATION
  settings.gradle(.kts) -> determine participating projects
         |
         v
CONFIGURATION
  build.gradle(.kts) -> plugins, extensions, tasks, dependencies, provider wiring
         |
         v
EXECUTION
  run needed task actions, process inputs and produce outputs
~~~

Top-level build script code runs when the project is configured. Code inside **doLast { ... }** only runs if the task executes. With **tasks.register**, the task configuration closure may not run until the task needs to be realized.

~~~groovy
println 'CONFIG: evaluating build script'

tasks.register('phaseDemo') {
    println 'CONFIG: configuring phaseDemo'
    doLast {
        println 'EXEC: running phaseDemo'
    }
}
~~~

When running **./gradlew -q help**, the top-level line may print; **phaseDemo** does not need to run. When running **./gradlew -q phaseDemo** in a clean build without the configuration cache, the three lines typically appear in order: CONFIG build, CONFIG task, EXEC task. When the configuration cache is reused, configuration steps may not re-run, so never put business logic into configuration-time **println** or side effects.

### 5.2. `tasks.register`, `tasks.named`, and `TaskProvider`

**tasks.register('taskName')** returns a **TaskProvider**, allowing Gradle to avoid realizing/configuring the task when it does not participate in the build. **tasks.create('taskName')** realizes the task eagerly. **tasks.named('existingTask')** retrieves the provider of an already registered task; if no such task exists, the call fails.

Runnable example in a basic Gradle build:

~~~groovy
def reportTask = tasks.register('report') {
    doLast {
        println 'Report'
    }
}

tasks.register('verifyReport') {
    dependsOn(reportTask)
    doLast {
        println 'Verified'
    }
}
~~~

**./gradlew -q verifyReport** prints from the two task actions:

~~~text
Report
Verified
~~~

**dependsOn(reportTask)** accepts a `TaskProvider`. You do not need **reportTask.get()** to force task creation during configuration. **get()** can trigger eager realization, slowing down configuration and impacting other tasks.

### 5.3. `tasks.named` and `configureEach` Instead of Eager Configuration

If the Java plugin is already applied:

~~~groovy
tasks.named('jar', Jar) {
    archiveBaseName.set('my-library')
}

tasks.withType(Test).configureEach {
    maxHeapSize = '512m'
}
~~~

**tasks.named** fits when targeting a single task. **tasks.withType(Test).configureEach** fits when multiple tasks of that type may be registered later and should be configured lazily as needed. The older **tasks.withType(Test) { ... }** form can force eager task realization.

If the **java** plugin is applied conditionally:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('jar', Jar) {
        archiveBaseName.set('my-library')
    }
}
~~~

The callback runs only when the corresponding plugin is present. If the build always has **plugins { id 'java' }**, direct configuration is simpler.

### 5.4. Do Not Use `afterEvaluate` as a "Cure-All"

Unfounded workaround example:

~~~groovy
afterEvaluate {
    tasks.named('jar', Jar) {
        archiveBaseName.set('library')
    }
}
~~~

**afterEvaluate** defers the callback until after the project is evaluated, but it does not fix wrong property names, does not create tasks missing a plugin, and can introduce hard-to-control ordering dependencies. Gradle recommends **Provider/Property**, **register/named/configureEach**, or **pluginManager.withPlugin** callbacks. Only consider **afterEvaluate** when genuinely required by an API and design, after identifying the underlying issue.

### 5.5. Premature `Provider.get()`

**Error-prone:**

~~~groovy
def tag = providers.gradleProperty('release.tag').get()
~~~

If **release.tag** is unset, the call fails with **Cannot query the value ... because it has no value available**. Reading immediately during configuration also defeats laziness.

**Good when a default exists:**

~~~groovy
def tag = providers.gradleProperty('release.tag').orElse('dev')

tasks.register('showTag') {
    doLast {
        println('tag=' + tag.get())
    }
}
~~~

If `tag` is mandatory, design validation with a clear message naming the missing input; do not silently default to **dev** for a production release requirement. Also do not assume **every `get()` locks the property**: **value is final and cannot be changed** errors depend on finalize/disallowChanges state or property usage cycles—trace where finalization happens.

### 5.6. Configuring After a Value Has Been Finalized

Some properties may be finalized by Gradle, a plugin, or consuming logic. Attempting to modify them afterward typically reports **final and cannot be changed**. How to handle it:

- Configure early using **set(provider)** or **convention(...)**.
- Read the value only when needed, usually inside a task action.
- Avoid assigning the same property in multiple callbacks with unclear ordering.
- Avoid mutating another task's model from inside **doLast**.
- If task A needs task B's output, connect them via a `Provider` carrying task dependencies through the proper API instead of reading the output file before task B runs.

Randomly reordering lines may make an error temporarily disappear, but it does not fix coupling or lazy behavior.

## 6. Symptom-to-Cause Matrix

| Message or behavior | Common cause | Where to check |
| --- | --- | --- |
| **Could not get unknown property 'x'** | Typo, missing declaration, wrong scope/owner | Check Project/Task/Extension mentioned; verify API/plugin |
| **Could not set unknown property 'x'** | No setter, wrong block, or legacy property name | Check property name and object type |
| **Could not find method foo()** | Confused method/property, missing plugin, wrong arguments | Check method signature and plugin setup |
| **Could not find method implementation()** | No Java plugin creating `implementation` configuration | Add proper plugin if module needs Java; do not tweak repositories arbitrarily |
| **No signature of method ...** | Wrong argument count or types | Check API overloads, String/number/File/Provider |
| **Cannot set value ... using instance of ...** | Value does not match **Property<T>** | Use matching type, **set**, and appropriate Provider |
| **'false' yet condition evaluates true** | Non-empty String is truthy | Parse boolean explicitly, validate input |
| **No value available** | **Provider.get()** on missing property | Use **orElse** if default exists or fail with contextual input error |
| **final and cannot be changed** | Late configuration after property was locked | Find where finalized, wire early and read late |
| **Task with name 'test' not found** | Plugin/task not registered, wrong project | Run **tasks --all**, **projects**, use right task path |
| **Task has not run yet code printed** | Side effect placed in top-level configuration | Move work into a task action |
| **Task registered yet prints nothing** | Task not yet realized or did not run | Invoke the right task and put action inside **doLast** |
| **Build slow due to many tasks configuring** | **create**, **getByName**, **TaskProvider.get**, **all** | Use lazy APIs **register/named/configureEach** |

Exact error wording depends on Gradle/plugin versions; this table is a guide, not a guarantee of verbatim output across every Gradle release.

## 7. Complete Java 17 and `build.gradle` Example

This is a **runnable standalone** project using the Application plugin and Groovy DSL. It demonstrates proper solutions: plugin creating an extension, typed Java toolchain, parsing **-P** parameters, task action reading Providers at the right time, and configuring the JAR name via `Property<String>`.

### 7.1. Structure

~~~text
groovy-dsl-lab/
├── settings.gradle
├── build.gradle
├── gradlew                       # Generated via Gradle Wrapper
├── gradlew.bat                   # Generated via Gradle Wrapper
├── gradle/wrapper/...            # Generated via Gradle Wrapper
└── src/main/java/demo/GroovyDslApp.java
~~~

If the machine already has the Gradle CLI, run **gradle wrapper** once in the root to generate the Wrapper; afterward use the Wrapper. You need a JDK capable of running the chosen Gradle version and a Java 17 toolchain available or configured for provisioning.

**settings.gradle:**

~~~groovy
rootProject.name = 'groovy-dsl-lab'
~~~

**build.gradle:**

~~~groovy
plugins {
    id 'application'
}

group = 'com.example.learning'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.GroovyDslApp'
}

def repeatCount = providers.gradleProperty('demo.repeat').map { raw ->
    int count = Integer.parseInt(raw)
    if (count < 1 || count > 5) {
        throw new GradleException('demo.repeat must be from 1 to 5')
    }
    count
}.orElse(2)

def label = providers.gradleProperty('demo.label').orElse('Groovy DSL')

tasks.register('explainConfig') {
    group = 'help'
    description = 'Display safe configuration'

    doLast {
        println('label=' + label.get())
        println('repeat=' + repeatCount.get())
    }
}

tasks.named('jar', Jar) {
    archiveBaseName.set('dsl-safety')
}
~~~

**src/main/java/demo/GroovyDslApp.java:**

~~~java
package demo;

public final class GroovyDslApp {
    private GroovyDslApp() {
    }

    public static void main(String[] args) {
        System.out.println("Groovy DSL: Java 17 OK");
    }
}
~~~

The Java file must match the package and class name. The **application** plugin applies Java support and creates **run** and **jar** tasks; therefore **java**, **application**, and **tasks.named('jar', Jar)** are valid. **repeatCount** and **label** are Providers; **explainConfig** reads them when executed.

### 7.2. Commands and Output

**Linux/macOS:**

~~~bash
./gradlew -q explainConfig
./gradlew -q explainConfig -Pdemo.repeat=3 -Pdemo.label=CI
./gradlew -q run
./gradlew jar
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat -q explainConfig
.\gradlew.bat -q explainConfig -Pdemo.repeat=3 -Pdemo.label=CI
.\gradlew.bat -q run
.\gradlew.bat jar
~~~

With neither **demo.repeat** nor **demo.label** set in any Gradle property source, the default **explainConfig action** stdout is:

~~~text
label=Groovy DSL
repeat=2
~~~

When passing **-Pdemo.repeat=3 -Pdemo.label=CI**, the action stdout is:

~~~text
label=CI
repeat=3
~~~

Line printed by Java `main` when calling **run**:

~~~text
Groovy DSL: Java 17 OK
~~~

Gradle may print additional task logs or warnings outside the application stdout. When **jar** succeeds, the expected file is:

~~~text
build/libs/dsl-safety-1.0.jar
~~~

This is a standard JAR, not automatically a fat JAR or one with a **Main-Class** manifest entry for running directly with **java -jar**. Run the app via **run** as shown above.

You can test the Java code independently of Gradle:

~~~bash
mkdir -p out
javac --release 17 -d out src/main/java/demo/GroovyDslApp.java
java -cp out demo.GroovyDslApp
~~~

The **java** command also prints **Groovy DSL: Java 17 OK** verbatim. On PowerShell, create the directory with **New-Item -ItemType Directory -Force out** before running the corresponding **javac** and **java** commands. Manual compilation only verifies the Java source, whereas verifying Groovy DSL requires running a Gradle task.

### 7.3. Controlled Error Experiments

Test only one error at a time and revert before trying another:

1. **Wrong name:** change **mainClass** to **mainClas**, run **./gradlew help --stacktrace**; the error points to the extension.
2. **Missing plugin:** remove **id 'application'** while keeping **application { ... }**; Gradle no longer has the extension (and may also lack Java/task configuration).
3. **Invalid number format:** run **./gradlew -q explainConfig -Pdemo.repeat=abc**; the provider fails while parsing the integer.
4. **Out-of-range value:** run **./gradlew -q explainConfig -Pdemo.repeat=10**; the **1..5** validation rejects it.
5. **Wrong task name:** change **tasks.named('jar', Jar)** to **tasks.named('missingJar', Jar)**; Gradle has no such task.
6. **Wrong timing:** add **println 'CONFIG'** at top level and run **./gradlew -q help**; observe the side effect even without invoking **explainConfig**. Remove the line afterward.

Do not introduce multiple intentional errors into a normal build at the same time, as you will not be able to separate the root cause from cascading errors.

## 8. Three-Question Diagnostic Workflow

**Step 1 — verify version and build:**

~~~bash
./gradlew --version
./gradlew help
~~~

If the build fails in a subproject, check both root and module before proceeding.

**Step 2 — gather contextual logs:**

~~~bash
./gradlew help --stacktrace
./gradlew help --warning-mode all
./gradlew tasks --all
~~~

If the error occurs in a task action, replace **help** with the failing task. **--stacktrace** reveals where the failure originated, and **--warning-mode all** helps spot deprecated APIs. Never post full logs containing credentials in public spaces.

**Step 3 — classify:**

- **Name:** is it targeting `Project`, an extension, a task, `DependencyHandler`, or a local variable? Has a plugin created that property? Is casing exact?
- **Type:** is it `String` or `Boolean`? Has a number from **-P** been parsed? Does the API expect **Property<T>**, `Provider`, or `File`?
- **Timing:** which phase is the code running in? Has the task been registered? Was **get()** read before a value was available? Was the property already finalized? Is it relying on unpredictable **afterEvaluate**?

**Step 4 — fix the root cause and verify:** fix one issue, re-run **help** (to verify configuration), the specific task (to verify execution), and then the project's **test/build**. Do not use **clean** or clear caches to mask property-name errors.

~~~text
DSL error?
    |
    +--> Unknown property / method
    |       check name + scope + plugin
    |
    +--> Argument type / cannot set
    |       check String / boolean / number / Provider / Property
    |
    +--> No value / task missing / finalized
            check register/named + phase + lazy wiring
    |
    v
Fix right object, right type, right timing
    |
    v
help -> relevant task -> test/build
~~~

## 9. Core Principles to Remember

- Use **exact API names** from your running Gradle/plugin version; even a single-letter typo can fail on a nonexistent property.
- Configure the right owner: **Project.group** differs from **Task.group**; **application.mainClass** differs from an unscoped variable name.
- For values from **-P** or **gradle.properties**, **parse and validate** `Boolean`/`Integer` types before making decisions.
- Prefer **Provider/Property** for values computed later; use **set/map/flatMap/orElse/convention** per the API and avoid **get()** during configuration unless necessary.
- Create and configure tasks using **register**, **named**, **configureEach**; only use eager APIs when genuinely justified.
- Keep **side effects** inside task actions so they do not run accidentally on **help**.
- Minimize **afterEvaluate** and mutating values after finalization.
- Use the **Gradle Wrapper**, verify plugin/JDK compatibility, and watch warnings during version upgrades.

## 10. Check Questions

1. Why is **group** inside a **tasks.register** block not necessarily **Project.group**?
2. Why can **-Pfeature.enabled=false** still cause **if (value)** to evaluate true?
3. What is the difference between **def x**, **ext.x**, and **providers.gradleProperty('x')**?
4. Why can **tasks.named('test')** fail even though task **:service:test** exists?
5. What are **Provider.get()**, **Property.set()**, and **orElse()** used for?
6. Why is **tasks.register** better than **tasks.create** for most custom tasks?
7. Why is **afterEvaluate** rarely a good fix for name or type errors?
8. When seeing **final and cannot be changed**, what configuration ordering and mechanism should you investigate?

**Hints:** (1) task closure has a different owner/delegate; (2) `'false'` is a non-empty String; (3) lexical variable, extra property, build-level Gradle property Provider; (4) tasks depend on project and plugin; (5) reading, setting, and fallback default; (6) avoids unnecessary task realization; (7) does not fix names/types and easily introduces order dependencies; (8) when finalize/disallowChanges runs and how providers are wired.

## 11. Official Documentation

- [Gradle — Groovy Build Script Primer](https://docs.gradle.org/current/userguide/groovy_build_script_primer.html)
- [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html)
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html)
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html)
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html)
- [Gradle — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html)
- [Gradle — General Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html)
- [Gradle — Upgrading Within Gradle 9](https://docs.gradle.org/current/userguide/upgrading_version_9.html)

**Bottom line:** when Groovy DSL fails, verify **the right name on the right object**, **the right value type**, and **the right timing for providing/reading configuration**. Separating those three questions helps fix root causes and keep builds consistent from local machines to CI.