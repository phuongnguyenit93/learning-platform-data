# `extendsFrom` Relationships and Dependency Inheritance Scope in Gradle

## 1. Problem Statement and Goals

In a Gradle project, dependencies do not sit in "one shared list" used for every task. Gradle divides dependencies by **configuration**: dependency sets for compilation, running the application, testing, annotation processing, publishing a library, or a custom job.

When multiple configurations need to share a common set of dependency declarations, Gradle provides the **`extendsFrom`** relationship. A simple example:

~~~text
implementation  (dependencies declared for the application)
      |
      | inherited by
      v
testImplementation (dependencies used when compiling/running tests)
~~~

In the Java plugin, `testImplementation` typically extends `implementation`: test code can use libraries that main code uses, plus test-only libraries. However, this relationship **does not mean** that every test-only dependency flows backward into the main code's classpath.

After this lesson, you will be able to:

- Distinguish a configuration from a dependency, task, classpath, and project.
- Read the direction `child.extendsFrom(parent)` accurately, even with multiple parents and multiple levels.
- Understand exactly what is inherited: **dependencies, dependency constraints, exclude rules, artifacts, and capabilities**.
- Understand what is **not** inherited: **attributes and declarable/resolvable/consumable roles**.
- Relate `implementation`, `api`, `compileOnly`, `runtimeOnly`, `testImplementation`, and the resolvable classpaths of the Java / Java Library plugins.
- Create custom configurations with proper roles in Kotlin DSL and Groovy DSL, avoiding cycles or mixing inappropriate scopes.
- Run a Java 17 project using an internal JAR to observe a dependency actually flowing through an `extendsFrom` chain into the compile/runtime classpaths.
- Diagnose cases where a dependency "does not appear", "appears in the wrong scope", or resolves to an unexpected version.

## 2. A Configuration Is Neither a Task Nor a JAR

Example:

~~~kotlin
plugins {
    id("java")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

`implementation` and `testImplementation` are **names of dependency configurations** created by the Java plugin. A dependency declaration such as `org.apache.commons:commons-lang3:3.14.0` describes a module to use.

Separate three layers:

1. **Dependency declaration:** which module/project/file is wanted, and for what purpose.
2. **Dependency resolution:** Gradle determines versions, variants, transitive dependencies, and actual files, producing the classpath to use.
3. **Task execution:** `compileJava`, `test`, `run`, or other tasks consume the resolved classpath.

A configuration **does not compile anything by itself** and is not a task. A task can use one or more configurations as inputs. A declarable configuration such as `implementation` **should not be resolved directly** just to get JARs; plugins normally provide resolvable configurations such as `compileClasspath` or `runtimeClasspath` for that.

### 2.1. Three Key Configuration Roles

Modern Gradle distinguishes:

| Role | What is it for? | Common Examples |
| --- | --- | --- |
| **Declarable** / dependency scope | Holds dependency declarations grouped by purpose | `implementation`, `runtimeOnly`, `testImplementation` |
| **Resolvable** | Resolves the graph to obtain files/artifacts for execution | `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath` |
| **Consumable** | Exposes variants/artifacts for other projects to consume | `apiElements`, `runtimeElements` |

Relevant API flags:

- `canBeDeclared` — whether the configuration can receive dependency declarations.
- `canBeResolved` — whether the configuration can be resolved.
- `canBeConsumed` — whether the configuration can be consumed as a variant.

Each new configuration should have **one clear role**. Newer APIs such as `configurations.dependencyScope(...)`, `configurations.resolvable(...)`, and `configurations.consumable(...)` express roles directly (some of these APIs remain incubating in certain Gradle versions). If using `create(...)` or `register(...)`, configure the flags appropriately.

**Key takeaway:** `extendsFrom` **does not change the role** of a configuration. `runtimeClasspath` remains resolvable even though it inherits from declarable `implementation`. Conversely, `implementation` does not become resolvable just because a resolvable configuration inherits from it.

## 3. How to Read `extendsFrom`: Always Read from the Child Configuration

### 3.1. Syntax

Kotlin DSL (`build.gradle.kts`):

~~~kotlin
configurations.named("child") {
    extendsFrom(configurations.getByName("parent"))
}
~~~

This is an **illustrative snippet**, requiring configurations named `child` and `parent` to already exist in the **same Project**. It means:

> Configuration **`child` inherits the dependency-related declarations of `parent`**.

Not the other way around. Adding a dependency to `child` does not give `parent` that dependency.

In Groovy DSL (`build.gradle`):

~~~groovy
configurations {
    child.extendsFrom(parent)
}
~~~

The Groovy snippet also assumes `child` and `parent` have already been created. The name `extendsFrom` belongs to the **Configuration** API, not Java/Kotlin class inheritance.

### 3.2. Two-Level Model

~~~text
baseDeps
  ├── library A
  └── library B
       |
       v  child.extendsFrom(baseDeps)
childDeps
  └── library C (declared directly)
~~~

Looking at all dependency declarations inherited by `childDeps`:

~~~text
childDeps = baseDeps + declarations of childDeps
          = A + B + C
~~~

Yet `baseDeps` still contains only A and B. That mathematical notation illustrates the **usable declaration scope**, not that Gradle concatenates three JAR files in that exact order: during resolution, Gradle also handles conflicts, constraints, variants, and transitive dependencies.

### 3.3. Multiple Parents

A configuration can inherit from multiple configurations:

~~~kotlin
configurations.named("combined") {
    extendsFrom(
        configurations.getByName("common"),
        configurations.getByName("feature")
    )
}
~~~

If `common` declares A, `feature` declares B, and `combined` declares C, then when used, `combined` includes declarations from all three scopes A/B/C. It **does not** create a relationship between `common` and `feature`, nor does it imply A must "load before" B.

Multiple parents can introduce different version requests for the same module. Gradle resolves them via version/conflict resolution rather than simply picking the "parent listed first."

### 3.4. Transitive Inheritance Between Configurations

If:

~~~text
base
  |
  v
middle
  |
  v
leaf
~~~

and `middle.extendsFrom(base)`, `leaf.extendsFrom(middle)`, then `leaf` also sees dependency-related declarations from `base` through `middle`.

This is **transitive configuration inheritance**—do not confuse it with **transitive module dependencies** (module A depending on module B). The two mechanisms are carefully contrasted in section 11.

### 3.5. Disallowed Relationships

- `extendsFrom` is only allowed between configurations of the **same project**; do not directly inherit a configuration from `:library` by grabbing its Configuration object.
- A **detached configuration** cannot extend another configuration.
- Do not create cycles such as `a.extendsFrom(b)` and `b.extendsFrom(a)`. When the inheritance graph is no longer a valid DAG, Gradle rejects it.
- Avoid letting a dependency scope extend a resolvable configuration, or letting a consumable variant extend an inappropriate scope without control. Design according to proper roles and plugin conventions.

## 4. What Exactly Does `extendsFrom` Inherit?

According to official Gradle configuration inheritance documentation, a child configuration inherits the following dependency-related elements from its parent:

| Element | Inherited? | Explanation |
| --- | --- | --- |
| **Dependency declarations** | **Yes** | Module dependencies, project dependencies, and file dependencies declared on the parent |
| **Dependency constraints** | **Yes** | Version constraints/rules declared in the parent can affect resolution in the child |
| **Exclude rules** | **Yes** | Exclude rules configured on the parent apply within the inherited scope |
| **Artifacts** | **Yes** | Artifact declarations associated with the configuration can be inherited |
| **Capabilities** | **Yes** | Capability declarations associated with the configuration are inherited |
| **Attributes** | **No** | Variant-selection attributes of the child must be configured separately when needed |
| **Role/Flags** (`canBeResolved`, `canBeConsumed`, `canBeDeclared`) | **No** | Each configuration's own flags do not change because of `extendsFrom` |

The most easily overlooked point is that **attributes are not inherited**. Gradle uses attributes such as `org.gradle.usage`, `org.gradle.category`, `org.gradle.libraryelements`, and custom attributes for variant-aware dependency resolution. If you create a custom resolvable/consumable configuration, you are responsible for setting appropriate attributes; you cannot expect `extendsFrom` to copy attributes from a parent automatically.

Similarly, a configuration may contain the needed dependency declarations and still not be able to `resolve()` if its role is only declarable.

### 4.1. Dependency Declarations Are Visible, but May Not Be Downloaded Yet

~~~kotlin
dependencies {
    implementation("com.example:shared-api:1.0")
}
~~~

Once scopes are configured to inherit from `implementation`, the presence of the declaration **does not mean Gradle has downloaded the JAR**. Resolution still requires a repository, valid module metadata, network/cache availability, and a valid resolvable configuration.

The example module `com.example:shared-api:1.0` above is purely for syntax illustration and **does not claim that this artifact exists**. Real projects must use accurate library coordinates and appropriate repositories.

### 4.2. Constraints Are Not Additional Dependencies

A **dependency constraint** influences how a module's version is selected **if that module participates in the matching graph**; declaring a constraint does not add the module to the graph by itself.

Suppose a parent has a constraint on `com.example:core`, and the child has an actual dependency that pulls `com.example:core` into resolution. When resolving the child, the inherited constraint can affect the selected version. If no dependency references that module, the constraint alone will not cause the JAR to appear.

Do not interpret `extendsFrom` as "forcing/installing all dependencies in the parent"; Gradle is a declarative build tool, and resolution occurs on demand.

### 4.3. Exclude Rules and Scope of Application

Illustrative Groovy DSL example:

~~~groovy
configurations {
    commonDeps {
        exclude group: 'org.unwanted', module: 'old-logger'
    }
    childDeps.extendsFrom commonDeps
}
~~~

This is an **illustrative snippet** valid only when `commonDeps` and `childDeps` already exist. Configuration `childDeps` inherits the rule excluding `org.unwanted:old-logger` from `commonDeps`.

Note there are **two common kinds of excludes**:

1. **Configuration-level exclude** (on a configuration) — applies during resolution using that configuration and can be inherited via `extendsFrom`.
2. **Dependency-level exclude** (inside a dependency declaration) — scoped to one specific dependency edge.

Do not conflate the two. When a module still appears after an exclude, check whether it is pulled in from multiple dependency paths and inspect the actual resolved graph; avoid concluding that Gradle "ignored the exclude" based solely on one configuration line.

### 4.4. Inherited Artifacts/Capabilities Do Not Mean Automatic Publishing

Gradle documentation notes that artifacts and capabilities are among the elements that can be inherited. However, **variant exposure** still depends on a consumable configuration, attributes, publishing plugins, and component setup. Extending a dependency scope does not automatically turn a child into a properly published variant.

With the Java Library plugin, prefer configuring `api`/`implementation`/`runtimeOnly` according to usage intent so the plugin manages standard variants rather than unnecessarily wiring `extendsFrom` into `apiElements` or `runtimeElements`.

## 5. The Java Plugin: How Compile/Runtime/Test Scopes Are Connected

The Java plugin creates multiple configurations with clear roles. Simplified model (names and relationships accurate for the standard Java plugin):

~~~text
implementation ----------> compileClasspath
      |                          ^
      |                          |
      +------------> runtimeClasspath <------- runtimeOnly
      |
      +----> testImplementation -----> testCompileClasspath
                     |                          ^
                     |                          |
                     +-----> testRuntimeClasspath <--- testRuntimeOnly
                                 ^
                                 |
                            testRuntimeOnly
~~~

**Note:** The diagram above highlights the main ideas so branches are easy to scan; read the table below for exact parents. Each arrow should be read as "the target configuration is built from the listed dependency scopes", not as one task depending on another task. In particular, `testRuntimeOnly` in the Java plugin typically extends `runtimeOnly`, so runtime dependencies of main code can also appear in test runtime.

Comparison table:

| Configuration | Role | Main Inheritance / Meaning |
| --- | --- | --- |
| `implementation` | Declarable | Dependencies needed for both compile and runtime of main code |
| `compileOnly` | Declarable | Dependencies needed only to compile main code |
| `runtimeOnly` | Declarable | Dependencies needed only at runtime of main code |
| `compileClasspath` | Resolvable | Extends `compileOnly` and `implementation` |
| `runtimeClasspath` | Resolvable | Extends `runtimeOnly` and `implementation` |
| `testImplementation` | Declarable | Extends `implementation`; adds test-specific dependencies |
| `testCompileOnly` | Declarable | Only for compiling tests |
| `testRuntimeOnly` | Declarable | Extends `runtimeOnly`; adds dependencies used only when running tests |
| `testCompileClasspath` | Resolvable | Extends `testCompileOnly` and `testImplementation` |
| `testRuntimeClasspath` | Resolvable | Extends `testRuntimeOnly` and `testImplementation` |

### 5.1. Reading the Table Through an Example

~~~kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    compileOnly("org.jetbrains:annotations:24.1.0")
    runtimeOnly("ch.qos.logback:logback-classic:1.5.6")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

These coordinates illustrate **declaration scopes**; running JUnit 5 tests also requires configuring `useJUnitPlatform()` and required runtime components. From the inheritance and roles:

- `compileJava` resolves `compileClasspath`, containing `implementation` + `compileOnly`; it does not pull in `runtimeOnly` automatically.
- When running the application, `runtimeClasspath` gathers `implementation` + `runtimeOnly`; `compileOnly` is not present by default.
- Test code sees `implementation` via `testImplementation`'s inheritance, plus direct test libraries.
- Libraries declared only in `testImplementation` do not "flow backward" into the main compile classpath.
- Main's `runtimeOnly` does not turn into test's `compileOnly`; it is used at test runtime through the corresponding inheritance path.

**Correct mental model:** "tests see main's dependencies" is not because a JAR file was copied into `src/test`, nor because Gradle wired `testImplementation` to `compileJava`. It comes from the relationships between scopes and resolvable classpaths.

### 5.2. Do Not Re-Wire Relationships Already Created by the Plugin

With the Java plugin, there is no need to write:

~~~kotlin
configurations.named("testImplementation") {
    extendsFrom(configurations.getByName("implementation"))
}
~~~

to make tests "inherit" `implementation` — the Java plugin already sets up this relationship. The snippet above is valid syntax but normally **redundant**. Avoid manually re-declaring the configuration tree when the plugin already manages it properly.

Adding arbitrary relations to built-in configurations can alter classpaths for multiple tasks or published variants. Verify actual requirements before intervening.

## 6. Java Library Plugin: `extendsFrom` Does Not Equal API Exposure

When building a Java library with the `java-library` plugin, readers commonly encounter two declarations:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api("com.example:public-contract:1.0")
    implementation("com.example:internal-engine:1.0")
}
~~~

The two `com.example:...` coordinates are illustrative only; do not assume they exist for download. Meaning:

- `api`: dependency appearing in the **compile API** that consumers need; for example, a public class/method in the library uses a type from this dependency.
- `implementation`: dependency used internally by the library, not advertised as a compile API dependency to consumers; however, dependencies needed at runtime can still be exposed via the runtime variant.

In the Java Library plugin, `implementation` **extends `api`** so the library itself compiles and runs with both API and implementation dependencies. This **does not mean** that dependencies placed only in `implementation` are automatically exposed on the consumer's compile classpath.

Typical relations of the Java Library plugin:

| Configuration | Inheritance / Purpose |
| --- | --- |
| `implementation` | Extends `api` |
| `compileOnly` | Extends `compileOnlyApi` |
| `apiElements` (consumable) | Extends `api` and `compileOnlyApi`; serves the compile variant |
| `runtimeElements` (consumable) | Extends `runtimeOnly` and `implementation`; serves the runtime variant |
| `compileClasspath` (resolvable) | Extends `compileOnly` and `implementation` |
| `runtimeClasspath` (resolvable) | Extends `runtimeOnly` and `implementation` |

**Very important:** `extendsFrom` is a local relationship among configurations within a single Project. Whether a library is **exposed and the consuming project selects the right variant** also depends on the Java Library plugin, attributes/capabilities, and metadata. Do not infer that `apiElements`/`runtimeElements` appear automatically just because you create custom configurations with similar names.

### 6.1. Verifiable Example of the API Boundary

Library `:library` has:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
~~~

Project `:app` declares:

~~~kotlin
dependencies {
    implementation(project(":library"))
}
~~~

**This is an illustrative snippet**, assuming `settings.gradle.kts` has `include(":library", ":app")` and repositories are configured to resolve modules. Code in `:app` can use types from the library's API and dependencies exposed through the compile variant; dependencies placed only in `:library`'s `implementation` are not exposed to `:app`'s compiler by default. Yet the runtime variant can still carry implementation dependencies required to run the library.

This is the difference between **configuration inheritance within one project** and **variant-aware project dependencies across projects**.

## 7. Kotlin DSL: Creating Three Custom Scopes with `extendsFrom`

When you genuinely need a separate dependency set for a task such as internal checks, documentation analysis, or smoke tests, you can create custom configurations. The pattern below uses `create(...)` with explicit role flags (stable for understanding semantics):

~~~kotlin
// build.gradle.kts — configuration example; requires Gradle supporting canBeDeclared.
val commonTools = configurations.create("commonTools") {
    isCanBeDeclared = true
    isCanBeResolved = false
    isCanBeConsumed = false
}

val smokeTools = configurations.create("smokeTools") {
    isCanBeDeclared = true
    isCanBeResolved = false
    isCanBeConsumed = false

    extendsFrom(commonTools)
}

val smokeClasspath = configurations.create("smokeClasspath") {
    isCanBeDeclared = false
    isCanBeResolved = true
    isCanBeConsumed = false

    extendsFrom(smokeTools)
}
~~~

Model:

~~~text
commonTools (declarable)
    |
    v
smokeTools (declarable)
    |
    v
smokeClasspath (resolvable)
~~~

Meaning:

- Declare shared dependencies in `commonTools`.
- Declare additional smoke-test dependencies in `smokeTools`.
- Resolve **`smokeClasspath`**, not the declaration buckets directly.
- `smokeClasspath` sees declarations from both `smokeTools` and `commonTools` through multi-level inheritance.

Example adding dependency declarations:

~~~kotlin
dependencies {
    add("commonTools", "org.apache.commons:commons-lang3:3.14.0")
    add("smokeTools", "org.junit.jupiter:junit-jupiter-api:5.11.4")
}
~~~

This is a **configuration** example; it needs an appropriate repository to resolve and an actual task using `smokeClasspath` to run work. Having `smokeClasspath` **does not automatically create a `smokeTest` task, compile Java, or run tests**.

### 7.1. New Role-Declaring APIs

In modern Gradle, convenient role-specific APIs can be used (some are still marked incubating in the docs):

~~~kotlin
val commonTools = configurations.dependencyScope("commonTools")

val smokeTools = configurations.dependencyScope("smokeTools") {
    extendsFrom(commonTools.get())
}

val smokeClasspath = configurations.resolvable("smokeClasspath") {
    extendsFrom(smokeTools.get())
}
~~~

`commonTools`/`smokeTools` are dependency scopes; `smokeClasspath` has the resolvable role. This is concise and states intent directly. Because these APIs can evolve across Gradle versions, use the **Gradle Wrapper** and consult the documentation for the exact version you run. Do not mix this new example with `configurations.create("commonTools")` above in the same build script, as that would create duplicate configuration names.

### 7.2. Groovy DSL Equivalent

~~~groovy
// build.gradle — standalone example replacing the Kotlin one above.
def commonTools = configurations.create('commonTools') {
    canBeDeclared = true
    canBeResolved = false
    canBeConsumed = false
}

def smokeTools = configurations.create('smokeTools') {
    canBeDeclared = true
    canBeResolved = false
    canBeConsumed = false

    extendsFrom commonTools
}

def smokeClasspath = configurations.create('smokeClasspath') {
    canBeDeclared = false
    canBeResolved = true
    canBeConsumed = false

    extendsFrom smokeTools
}

dependencies {
    add('commonTools', 'org.apache.commons:commons-lang3:3.14.0')
}
~~~

Groovy allows `extendsFrom commonTools` without parentheses; Kotlin uses `extendsFrom(commonTools)`. Both express configuration inheritance, not `class SmokeTools extends CommonTools` in object-oriented programming.

### 7.3. Why Not Just Create One `canBeResolved = true` Configuration for Everything?

A configuration combining multiple roles causes ambiguity: it is simultaneously where dependencies are declared, what gets resolved, and potentially an exposed variant. Gradle's modern model recommends each configuration have **one primary responsibility**.

Therefore:

- Buckets like `commonTools`/`smokeTools` tell readers where dependencies are added.
- `smokeClasspath` defines **when resolution happens** and can set consumer-specific attributes.
- Consumable variants, if any, should be configured separately for exposure/publishing.
- `extendsFrom` lets declarations be reused without conflating the three roles.

## 8. Runnable Java 17 Project: Local JAR Inherited Through `extendsFrom`

This is the most important example: **no external library downloads are required**, because we compile a local JAR with JDK 17 and let Gradle inherit that file dependency into `implementation`. When compiling and running the application, Gradle picks up the JAR via the inheritance chain managed by the Java plugin.

### 8.1. Directory Tree

~~~text
configuration-inheritance-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── libs/
│   └── shared.jar                 (created in step 8.4)
├── shared-src/
│   └── demo/
│       └── shared/
│           └── Message.java
└── src/
    └── main/
        └── java/
            └── demo/
                └── app/
                    └── Main.java
~~~

JDK 17 and a Gradle version compatible with that JDK are required. The `libs` directory can be empty initially. This project does not need `repositories { mavenCentral() }` because it only uses a locally built file dependency.

### 8.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "configuration-inheritance-lab"
~~~

### 8.3. Complete `build.gradle.kts`

~~~kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

// Custom scope: holds shared dependencies only.
// Do not resolve or consume this scope directly.
val sharedLibs = configurations.create("sharedLibs") {
    isCanBeDeclared = true
    isCanBeResolved = false
    isCanBeConsumed = false
    description = "Local libraries shared by production code"
}

// Direction: implementation (child) inherits from sharedLibs (parent).
configurations.named("implementation") {
    extendsFrom(sharedLibs)
}

dependencies {
    // Real file dependency, created in step 8.4.
    add(sharedLibs.name, files("libs/shared.jar"))
}
~~~

**What this proves:**

1. `sharedLibs` is a declarable configuration containing the `shared.jar` file declaration.
2. `implementation.extendsFrom(sharedLibs)` causes `implementation` to inherit that declaration.
3. The Java/Application plugin already created `compileClasspath` and `runtimeClasspath` pulling dependency declarations from `implementation`.
4. Hence Java code in `src/main/java` can import classes from the local JAR during **compilation** and use them at **runtime**.
5. There is no direct `implementation(files("libs/shared.jar"))` line. The JAR's presence on the compile/runtime classpaths comes from the **inheritance relationship**.
6. `sharedLibs`'s role remains declarable; it does not automatically become resolvable just because `implementation` inherits from it.

**Do not flip the direction:** If changed to `sharedLibs.extendsFrom(implementation)`, dependencies placed in `sharedLibs` **do not flow back into `implementation`**; Java compile/run will fail to find the required class.

### 8.4. Java Source for the Local JAR

Create `shared-src/demo/shared/Message.java`:

~~~java
package demo.shared;

public final class Message {
    private Message() {
    }

    public static String greeting() {
        return "Hello from inherited JAR";
    }
}
~~~

This is valid Java 17. Before running Gradle, compile and package the JAR with the JDK.

**macOS/Linux (shell):**

~~~bash
mkdir -p build-shared/classes libs
javac -d build-shared/classes shared-src/demo/shared/Message.java
jar --create --file libs/shared.jar -C build-shared/classes .
~~~

**Windows PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force -Path build-shared\classes, libs | Out-Null
javac -d build-shared\classes shared-src\demo\shared\Message.java
jar --create --file libs\shared.jar -C build-shared\classes .
~~~

`javac -d` creates `build-shared/classes/demo/shared/Message.class`; `jar --create` puts that class into `libs/shared.jar`. No external Maven libraries are used. The JAR name and internal package must match `Message.java` above.

You can inspect the JAR contents with:

~~~bash
jar --list --file libs/shared.jar
~~~

The output may include directory entries and metadata, but it must contain the class entry:

~~~text
demo/shared/Message.class
~~~

Do not assert a fixed stdout for the entire `jar --list` command because ordering and directory entries may vary. Only verify the class path above.

### 8.5. Java 17 Application Using the Class Inside the JAR

Create `src/main/java/demo/app/Main.java`:

~~~java
package demo.app;

import demo.shared.Message;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Message.greeting());
    }
}
~~~

Inside the properly structured project, run:

~~~bash
gradle --quiet run
~~~

Exact stdout of the **Java application**:

~~~text
Hello from inherited JAR
~~~

Why can `Main.java` import `demo.shared.Message` even though this class is not in `src/main/java`? The Java compiler sees the class via `shared.jar` on `compileClasspath`. The Java application runs because `shared.jar` is also on `runtimeClasspath`. Both classpaths indirectly inherit the declaration from `sharedLibs` through `implementation`.

### 8.6. Experiment: Breaking Inheritance

**Experiment intentionally causing an error, not the final state of the working example:** temporarily remove/comment out the block:

~~~kotlin
configurations.named("implementation") {
    extendsFrom(sharedLibs)
}
~~~

Then run a clean build:

~~~bash
gradle clean compileJava
~~~

Now `implementation` no longer receives the `libs/shared.jar` declaration, so the compiler can report an error equivalent to:

~~~text
package demo.shared does not exist
cannot find symbol: Message
~~~

Line numbers and exact formatting may vary by `javac` version; this is the **expected error pattern**, not fixed verbatim output.

Restore the exact `implementation.extendsFrom(sharedLibs)` block, then run:

~~~bash
gradle clean run
~~~

The Java output again prints:

~~~text
Hello from inherited JAR
~~~

This isolates the effect of `extendsFrom`: you did not need to change any Java code or add another direct dependency.

### 8.7. Independent Check Using `javac`/`java` Without Gradle

Once `libs/shared.jar` is built, to verify the class/package and Java 17 runnability:

**macOS/Linux:**

~~~bash
mkdir -p out
javac -cp libs/shared.jar -d out src/main/java/demo/app/Main.java
java -cp "out:libs/shared.jar" demo.app.Main
~~~

**Windows PowerShell/cmd:**

~~~powershell
javac -cp libs\shared.jar -d out src\main\java\demo\app\Main.java
java -cp "out;libs\shared.jar" demo.app.Main
~~~

Application stdout:

~~~text
Hello from inherited JAR
~~~

The classpath separator between entries is `:` on Linux/macOS and `;` on Windows. Running `javac` directly **does not prove** the `extendsFrom` configuration is correct; it only proves the code and JAR are valid. The Gradle `run` command in section 8.5 is what tests the dependency path via configuration inheritance.

### 8.8. Using the Wrapper and Test Results

If the repository already has a Gradle Wrapper, replace `gradle` with `./gradlew` on macOS/Linux or `gradlew.bat` on Windows. When no Wrapper exists yet, use a compatible installed Gradle to run `gradle wrapper` and place the wrapper files under project version control.

You can also run in the example:

~~~bash
gradle compileJava
gradle classes
gradle build
~~~

Gradle commands may print task logs, `UP-TO-DATE` statuses, or JDK checks depending on the environment. Do not assume fixed stdout for those commands. The `build` task mainly aggregates verification/packaging tasks managed by the plugin; it does not replace empirically checking the runtime classpath of `run`.

## 9. Inheritance Differs from Exposing Dependencies to Another Project

Suppose a multi-project build has:

~~~text
workspace/
├── settings.gradle.kts
├── app/
│   └── build.gradle.kts
└── library/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "workspace"
include(":app", ":library")
~~~

If `:app` wants to use classes from `:library`, declare a **project dependency**:

~~~kotlin
// app/build.gradle.kts, with java/application plugin applied
dependencies {
    implementation(project(":library"))
}
~~~

**Do not** attempt an equivalent like:

~~~kotlin
// INVALID for this purpose: do not use extendsFrom across Projects.
configurations.named("implementation") {
    extendsFrom(project(":library").configurations.getByName("implementation"))
}
~~~

`extendsFrom` does not allow linking configurations belonging to two different projects. Gradle uses `project(":library")`, variant attributes, and artifact consumption to handle cross-project dependencies. Even though `implementation` has the same name in both projects, they are **two separate configurations**.

Do not equate "inheriting dependency declarations" with "inheriting source code", "referencing a project", or "copying files." A project dependency can pull the producer's build tasks into the graph when the consumer needs artifacts, whereas `extendsFrom` itself is not a task dependency.

## 10. Why Doesn't `extendsFrom` Copy Attributes Automatically?

Gradle selects module variants based on attributes such as `Usage` (compile/runtime), `Category`, `LibraryElements`, JVM target version, and plugin-specific attributes. Two configurations can **inherit the same dependency declarations** yet use different attributes to select **different artifacts** from the same module.

Example:

~~~text
implementation (declarable)
       |
       +----> compileClasspath (resolvable, requests Java API)
       |
       +----> runtimeClasspath (resolvable, requests Java runtime)
~~~

`compileClasspath` and `runtimeClasspath` both see `implementation`, yet they do not necessarily resolve to **the exact same set of files**. They have different consumption roles; resolution relies on attributes and metadata to pick the matching variant.

Therefore:

- `extendsFrom` inherits dependencies/constraints/excludes/... but **does not inherit attributes**.
- Do not dump all dependency scopes into one configuration and hope Gradle picks the right JAR/API/runtime without setting appropriate attributes.
- For custom consumers of a Java library or project dependency, configure attributes per compatibility needs; a configuration without clear attributes easily leads to variant selection errors.
- In most straightforward Java applications/libraries, use `compileClasspath`/`runtimeClasspath` created by the plugin rather than creating a new resolvable configuration without understanding its attributes.

### 10.1. Roles Are Not Inherited Either

~~~text
implementation: canBeDeclared=true
                canBeResolved=false
                canBeConsumed=false
         |
         v
runtimeClasspath: canBeDeclared=false
                  canBeResolved=true
                  canBeConsumed=false
~~~

This diagram illustrates the intent of configurations managed by the Java plugin in modern Gradle versions. The relation `runtimeClasspath.extendsFrom(implementation)` **does not turn `implementation` into a resolvable configuration**, nor does it give `runtimeClasspath` `canBeDeclared=true`.

A common mistake is calling:

~~~kotlin
// DO NOT DO THIS: implementation has the declarable role.
val jars = configurations.getByName("implementation").files
~~~

This attempts to **resolve** a configuration not meant for resolution. Instead, if you genuinely need runtime artifacts (and understand the impact of resolving), use a resolvable configuration such as:

~~~kotlin
val runtimeFiles = configurations.getByName("runtimeClasspath")
~~~

This only references a configuration during the configuration phase; **do not** call `.files` at the top level to eagerly resolve all dependencies. For custom tasks, wire the provider/configuration to a task file input and let Gradle resolve at the proper time.

## 11. Two Different "Transitive" Concepts

### 11.1. Transitive Configuration Inheritance

~~~text
commonDeps -> testDeps -> testClasspath
~~~

If `testDeps.extendsFrom(commonDeps)` and `testClasspath.extendsFrom(testDeps)`, then `testClasspath` sees dependency declarations declared in `commonDeps` (plus declarations from intermediate scopes).

### 11.2. Transitive Module Dependencies

~~~text
Your project -> module A -> module B -> module C
~~~

When module A declares B and B declares C in metadata, Gradle can fetch B and C when resolving a dependency on A. This behavior is governed by metadata, constraints, exclusions, and transitivity properties on the configuration/dependency.

**They are not identical:** `extendsFrom` means this configuration inherits declarations from another configuration; `transitive = false` (or `isTransitive = false` on a supporting configuration API) governs whether transitive dependencies are fetched from a module. Disabling module transitivity **is not equivalent to removing `extendsFrom` relationships** or keeping only dependencies declared directly on the child configuration.

### 11.3. Model Example Showing the Difference

Suppose:

~~~text
sharedDeps:
  A (module A -> B)

smokeDeps.extendsFrom(sharedDeps):
  C

smokeClasspath.extendsFrom(smokeDeps):
  (resolvable)
~~~

At the **declarations** level seen by `smokeClasspath`: A and C. At the **resolved graph** level, it can contain A, B, C (and their other dependencies). If module B has a version conflict with another dependency, Gradle still has to select a final version; you cannot predict it solely from declaration order in the build script.

To inspect, run `gradle dependencies --configuration smokeClasspath` or `dependencyInsight`, rather than only reading the direct declaration list.

## 12. Dependency Constraints, Excludes, and Versions: Impact on the Child

### 12.1. Inherited Constraints Can Change Version Selection

Illustrative example using Gradle Kotlin DSL and built-in scopes from the Java plugin:

~~~kotlin
plugins {
    id("java")
}

dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3:3.14.0") {
            because("Select the version tested for the application")
        }
    }

    testImplementation("org.apache.commons:commons-lang3:3.12.0")
}
~~~

This is a **configuration snippet**, assuming appropriate repositories. Because `testImplementation` inherits from `implementation`, the constraint declared for `implementation` also participates in test-related resolution. Gradle selects the final version across the whole dependency/constraint graph; **do not** infer that "the `testImplementation` line written later will win." With `strictly` constraints, metadata, and other version requirements, the result could even be a conflict rather than automatic version selection.

Crucially: constraints **do not** pull modules into the graph on their own. In the example, the module is present because of the actual `testImplementation(...)` dependency.

### 12.2. Inherited Exclude Rules Can Cause Surprises

If you add a **configuration-level exclude** to `implementation`, child configurations inheriting from it can receive that exclude rule. This can affect main/test classpaths and the runtime variant. Therefore, **do not** place a broad exclude just to fix one specific test task if it also affects other scopes.

A dependency-level exclude usually has a narrower scope:

~~~kotlin
dependencies {
    implementation("org.example:client:1.0") {
        exclude(group = "org.example", module = "old-logger")
    }
}
~~~

This is illustrative syntax; it does not assert that `org.example:client` exists. Note that an exclude on a single dependency declaration differs from an exclude on a configuration. When multiple branches of the graph pull in a dependency, other valid requirements may keep the module present.

### 12.3. Inheritance Does Not Solve Every Version Conflict

Different mechanisms serve different goals:

- `extendsFrom`: reuses dependency declarations/constraints/excludes across configurations.
- Dependency constraint: expresses version expectations/bounds.
- Platforms/BOMs: centralize compatible version management across a group of modules.
- Component metadata rules and resolution strategy: adjust resolution in special cases.
- Exclude: prevents an unwanted module/branch using Gradle's exclusion rules.
- Variant attributes: select the artifact/API/runtime form matching the consumer.

Do not misuse `extendsFrom` to resolve version conflicts or turn a runtime-only dependency into a compile-time one just to "put everything in one place."

## 13. Inheritance Scope Across Source Sets and Test Suites

The Java plugin provides default scopes for `main` and `test`. When adding a new source set, the plugin can create configurations named after the source set—for example `integrationTestImplementation`, `integrationTestRuntimeOnly`, `integrationTestRuntimeClasspath`—depending on how you declare it.

If integration test code should share the same dependencies as unit tests, you can **intentionally configure inheritance**. The example below shows only the **configuration** part after an `integrationTest` source set has already been created:

~~~kotlin
configurations.named("integrationTestImplementation") {
    extendsFrom(configurations.getByName("testImplementation"))
}

configurations.named("integrationTestRuntimeOnly") {
    extendsFrom(configurations.getByName("testRuntimeOnly"))
}
~~~

This is not a standalone runnable project because the `integrationTest` source set, corresponding test task, Java files, and test runner have not been created. In real implementations, set up all those pieces or use the JVM Test Suite plugin as appropriate. `extendsFrom` only reuses declarations; it **does not create or run** a test suite.

**Mind the scope:** If you add a library only to `integrationTestImplementation`, `testImplementation` is **not affected backward**. However, if you make `testImplementation` inherit backward from `integrationTestImplementation`, unit tests would pull in integration-test-only libraries.

### 13.1. Why Not Just Use `testImplementation` for Everything?

For small projects, reusing `testImplementation` may be reasonable. For larger projects, integration tests may need HTTP clients, Testcontainers, database drivers, or heavyweight tools that unit tests do not need. Keep scopes separate:

~~~text
implementation --------------------+
      |                            |
      v                            v
testImplementation          integrationTestImplementation
      |                            |
      v                            v
testRuntimeClasspath       integrationTestRuntimeClasspath
~~~

Depending on your goals, let the integration scope inherit from `testImplementation` or only from `implementation`. There is no "single mandatory inheritance tree" for every organization; the right principle is that **each scope receives exactly the dependencies it needs**.

## 14. Commands to Inspect Configurations and the Dependency Graph

Gradle provides reporting tasks to distinguish **which configurations exist** from **which modules/artifacts each classpath resolves to**.

### 14.1. Listing Configurations

~~~bash
gradle resolvableConfigurations
gradle consumableConfigurations
~~~

These reporting tasks are provided by Gradle in many modern versions. Names, contents, and detail levels may depend on plugins and Gradle version. If a task is missing in the version you use, check `gradle tasks --all` or use supported dependency reports.

### 14.2. Viewing Dependencies of a Resolvable Configuration

~~~bash
gradle dependencies --configuration runtimeClasspath
gradle dependencies --configuration testRuntimeClasspath
~~~

The report describes the resolved dependency graph for the corresponding classpath. For a file-only JAR dependency as in section 8, reports organized by **module coordinates** may not fully represent file dependencies; verify via compilation/execution and actual classpath files rather than concluding "no JAR" from a module report alone.

### 14.3. Tracing a Module and Version

~~~bash
gradle dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

`dependencyInsight` helps inspect which branch brings in a module, which version was selected, and why. This task requires a graph with the matching dependency; in the local JAR project without `commons-lang3`, it will not find that module.

### 14.4. Do Not Resolve Declarable Configurations to Diagnose

Commands or code trying to read files directly from `implementation` can trigger configuration role errors. Instead:

- **To understand declarations:** inspect `implementation`, parents in `extendsFrom`, and dependency declarations.
- **To understand the compile classpath:** resolve/inspect `compileClasspath`.
- **To understand the runtime classpath:** resolve/inspect `runtimeClasspath`.
- **To understand test classpaths:** inspect `testCompileClasspath`/`testRuntimeClasspath`.
- **To understand exposed variants:** inspect consumable configurations and attributes/metadata of the Java Library plugin.

Do not access a configuration of **another project** and call `.files` from a task action. Resolving configurations across projects that way can trigger Gradle safety warnings; declare a proper project dependency instead.

## 15. Anti-Patterns and Common Mistakes

### Mistake 1. Reversing `extendsFrom` Direction

You want `child` to receive `parent`'s dependencies, so you write:

~~~kotlin
configurations.named("parent") {
    extendsFrom(configurations.getByName("child"))
}
~~~

Fix to `child.extendsFrom(parent)`. Read the name on the left of the dot as **the object gaining a parent**, not "pushing dependencies to child."

### Mistake 2. Assuming Bidirectional Inheritance

`A.extendsFrom(B)` lets A see B's dependencies, **not** B see A's dependencies. That is the fundamental nature of directed inheritance.

### Mistake 3. Assuming `extendsFrom` Copies Variant Attributes

Attributes are **not inherited**. Custom resolvable/consumable configurations still need appropriate attributes so Gradle can select project/module variants. Do not assume "same dependencies means same artifacts."

### Mistake 4. Assuming Child Inherits Parent's Role

`implementation` is declarable only, while `runtimeClasspath` is resolvable; even though `runtimeClasspath` extends `implementation`, `implementation` does not become resolvable. Set the proper roles when creating custom configurations.

### Mistake 5. Mixing `compileOnly` into Runtime or `runtimeOnly` into Compile Without Reason

Forcing `runtimeClasspath` to extend `compileOnly` can leak compile-only dependencies into runtime unexpectedly. Forcing `compileClasspath` to extend `runtimeOnly` can allow compilation to accidentally use an unintended API. Understand scopes before adding relations.

### Mistake 6. Manually Overriding Properly Configured Java Plugin Relations

The Java / Java Library plugins already define the core relationships. Adding extra relations "just in case" can cause duplicate declarations, version conflicts, or dependency leaks. Before modifying them, inspect reports and compare the current graph for your exact Gradle version.

### Mistake 7. Using `extendsFrom` Across Two Projects

You cannot use `project(":lib").configurations.getByName("implementation")` as a parent of `:app:implementation`. Use `implementation(project(":lib"))` so Gradle handles variants/artifacts and build task relationships in the standard way.

### Mistake 8. Creating a Parent/Child Cycle

~~~text
a extendsFrom b
b extendsFrom c
c extendsFrom a   <- cycle
~~~

Gradle requires a valid directed acyclic inheritance order. Fix by extracting a `commonDeps` configuration at the top as a shared parent for the others instead of creating a cycle.

### Mistake 9. Resolving a Declaration-Only Configuration

If code calls `configurations.getByName("implementation").files`, it attempts to resolve a dependency bucket. Use a resolvable configuration, or wire the configuration as a Gradle task input when needed.

### Mistake 10. Believing `extendsFrom` Automatically Exposes Libraries to Another Project's Compilation

With `java-library`, `implementation` and `api` have distinct goals. Dependencies in the producer's `implementation` are not automatically exposed on the consumer's compile classpath; Gradle relies on variant-aware metadata.

### Mistake 11. Using the Dependency Graph to Infer Task Action Ordering

`extendsFrom` only concerns dependency configurations. `tasks.register`, `dependsOn`, and `doLast` actions belong to the **task graph**, a different layer. Adding a module dependency does not mean Gradle runs an arbitrary task with a similar name.

### Mistake 12. Not Seeing a Module and Assuming Gradle Ignored Inheritance

You may be inspecting the wrong scope, the repository may lack the module, a constraint/conflict may select a different version, the dependency may be excluded, or a file dependency may not appear as module coordinates in the report. Check the **actual resolvable classpath** and declaration sources.

### Mistake 13. Making Everything Extend `implementation`

Not every dependency is meant for main source compilation and runtime. Annotation processors, test-only tools, compile-only APIs, and runtime drivers belong in their proper scopes. A "super configuration" for everything bloats the classpath, increases conflict risk, and breaks API contracts.

### Mistake 14. Resolving During the Configuration Phase for Debugging

Accessing `.files` or calling `resolve()` early can cause I/O, trigger downloads, lock down the model before other plugins finish configuring, and interact poorly with the Configuration Cache. Prefer reporting tasks and declarative `Provider`/`FileCollection` wiring instead of eager resolution.

### Mistake 15. Misinterpreting Inherited Constraints/Excludes

Inherited constraints can influence **version selection**, but do not add dependencies by themselves. Inherited excludes can affect the graph, but all branches pulling the module into the graph must be considered. Do not treat inherited declarations as the guaranteed final resolved list.

## 16. How to Design Configuration Inheritance Safely

Before adding `extendsFrom`, answer these questions:

1. **Which scope declares the source values?** E.g., `commonTestLibs`.
2. **Which scope should receive those values?** E.g., `integrationTestImplementation`.
3. **Is the direction right?** `integrationTestImplementation.extendsFrom(commonTestLibs)`.
4. **Is the goal reusing declarations, or do you need a project dependency?** Those are two different things.
5. **Will the child configuration be used to declare, resolve, or consume?** Set the corresponding role flags.
6. **If the child is resolved/consumed, are attributes properly set?** Do not assume inheritance.
7. **Are there constraints/excludes/artifacts/capabilities on the parent that could have unintended effects?** Look at the entire graph.
8. **Could the relation leak environment-specific test dependencies into main/runtime?** Do not over-broaden scope.
9. **Are there any cycles or cross-project inheritance?** Both must be avoided.
10. **Verify on the actual classpath:** run reports and execute the relevant compile/test/run tasks.

The goal is not creating the **fewest configurations**, but creating **configurations with accurate names, roles, and scopes**, using inheritance to avoid repeating declarations when genuinely appropriate.

## 17. Self-Check Exercises with Answers

### Exercise 1. Predict the Inherited Declaration Set

Given:

~~~text
baseDeps: A, B
featureDeps: C, extendsFrom(baseDeps)
runtimeFiles: extendsFrom(featureDeps)
~~~

Question: Which declarations can `runtimeFiles` see? Does `baseDeps` automatically receive C?

**Answer:** `runtimeFiles` sees A, B, and C across two levels of inheritance. `baseDeps` still has only A and B; the relationship does not propagate dependencies backward.

### Exercise 2. Pick the Right Direction

You want `integrationTestImplementation` to use libraries from `testImplementation`. Which snippet is right?

~~~kotlin
// A
configurations.named("integrationTestImplementation") {
    extendsFrom(configurations.getByName("testImplementation"))
}

// B
configurations.named("testImplementation") {
    extendsFrom(configurations.getByName("integrationTestImplementation"))
}
~~~

**Answer:** A, assuming both configurations already exist. B makes unit tests inherit integration-test-specific dependencies, defeating the separation.

### Exercise 3. Do Roles Move via `extendsFrom`?

`runtimeClasspath` is resolvable and extends declarable `implementation`. Can you resolve `implementation` just because `runtimeClasspath` is resolvable?

**Answer:** No. `extendsFrom` does not propagate `canBeResolved` from child to parent; flags belong to each configuration individually.

### Exercise 4. Are Attributes Inherited?

A custom `ciRuntime` configuration extends a parent that has JVM target and Usage attributes. Does `ciRuntime` automatically receive those attributes?

**Answer:** No. Gradle does not inherit configuration attributes through `extendsFrom`; resolvable configurations must be configured with needed attributes, especially when selecting project/module variants.

### Exercise 5. Do Constraints Pull Modules into the Graph?

`commonDeps` has a constraint on module A without declaring dependency A, and the child does not pull A from anywhere either. Simply because the constraint is inherited, will A appear as a direct dependency?

**Answer:** No. A constraint bounds a module's version when the module participates in resolution; it does not create a dependency by itself.

### Exercise 6. Separating Module Transitivity and Configuration Inheritance

`child.extendsFrom(parent)`; `parent` has module dependency X, and X depends on module Y. Which mechanism lets `child` see X, and which mechanism can cause Y to be resolved?

**Answer:** `extendsFrom` lets `child` see declaration X from `parent`. Module dependency transitivity is what can cause Y to appear in the resolved graph. The two relationships are distinct.

### Exercise 7. Java Library API Exposure

A library project uses `implementation("group:internal:1.0")` and `api("group:public:1.0")`. A consumer project depends on the library. Is `internal` exposed on the **consumer's compile classpath** by default?

**Answer:** No. `api` is meant for the consumer's compile API; `implementation` is internal to the producer and can travel in the runtime variant. Exact results also depend on metadata/attributes and variant selection.

### Exercise 8. Seeing a JAR in the App Without Direct Declaration

In the section 8 example, `implementation` contains no `implementation(files("libs/shared.jar"))` line. Why does `demo.app.Main` still compile?

**Answer:** `sharedLibs` directly declares the local file dependency; `implementation.extendsFrom(sharedLibs)` makes `implementation` see it; the Java plugin's `compileClasspath` and `runtimeClasspath` inherit from `implementation`. Both the compiler and `JavaExec` receive the JAR when resolving classpaths.

### Exercise 9. Choosing the Right Configuration to Inspect Results

You want to see which modules appear on the Java application's runtime classpath. Do you run the report on `implementation` or `runtimeClasspath`?

**Answer:** `runtimeClasspath`. `implementation` is a declaration bucket, not a configuration to resolve directly.

### Exercise 10. Fixing Cross-Project Inheritance Errors

Project `:app` is trying to make its `implementation` extend `:library:implementation` by grabbing the Configuration object from the other project. How do you fix it?

**Answer:** Let each project manage its own configurations. In `:app`, declare `implementation(project(":library"))` after `settings` declares `include(":app", ":library")`, and apply an appropriate plugin to `:library` so it exposes consumable variants/artifacts.

## 18. End-of-Lesson Reference Table

| Concept | Short Explanation |
| --- | --- |
| `child.extendsFrom(parent)` | Child inherits dependency-related declarations of parent |
| Multiple parents | Child merges declarations from parents before resolution |
| Multi-level inheritance | Leaf child can see declarations of ancestors |
| Dependencies | Inherited |
| Dependency constraints | Inherited; affect version selection when the module enters the graph |
| Exclude rules | Inherited; can affect the resolved graph |
| Artifacts/capabilities | Inherited per configuration API |
| Attributes | **Not** inherited |
| `canBeDeclared`/`canBeResolved`/`canBeConsumed` | **Not** inherited |
| `implementation` | Dependency scope for main code |
| `testImplementation` | Dependency scope for tests, typically extending `implementation` |
| `compileClasspath` / `runtimeClasspath` | Resolvable classpaths created by plugins |
| `api` vs. `implementation` in Java Library | Boundary between consumer compile API and internal implementation dependency |
| `project(":lib")` | Declares a cross-project dependency; do not use `extendsFrom` |
| Transitive config inheritance | Inheriting declarations across multiple configurations |
| Transitive module dependency | Resolving transitive dependencies between modules |
| Configuration Cache | Build configuration caching optimization; distinct from dependency configurations |
| `gradle dependencies --configuration ...` | Inspects the resolved dependency graph of that configuration |
| `gradle dependencyInsight ...` | Traces reasons and versions for a module |

**Conclusion:** `extendsFrom` is a mechanism for **reusing dependency-related declarations among configurations within the same Project**. It is not Java class inheritance, not a task dependency, does not create a project dependency, and does not copy attributes or roles. Have each child extend the right parent, keep declarable/resolvable/consumable roles clear, and verify results in the **resolved classpath/variant** rather than just counting lines in `dependencies { ... }`.

## Official References

- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html) — configuration roles, inheritance, and what is/is not inherited.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html) — dependency scopes in Java/JVM.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — configuration hierarchy and Java source sets.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — `api`, `implementation`, publish/consumer variants.
- [Gradle — Configuration API](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/Configuration.html) — `extendsFrom`, `getExtendsFrom`, and role flags.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — `dependencies`, `dependencyInsight`, and selected versions.
