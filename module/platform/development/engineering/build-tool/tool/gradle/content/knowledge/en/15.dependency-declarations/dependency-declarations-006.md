# Inter-Project Dependencies and Choosing Exposed APIs in Gradle

## 1. The Problem: Which Module Is Allowed to See Another Module's Libraries?

A Java application is commonly split into multiple modules to separate responsibilities: UI, business logic, data contracts, database access, or shared utilities. In Gradle, each module can be a **subproject** inside the same **multi-project build**. One project can declare a dependency on another project, and Gradle automatically coordinates compilation, testing, and supplying the appropriate classpaths.

However, **depending on a project** does not automatically mean **all of that project's dependencies are exposed to code in the consuming project**.

Example:

```text
:app  ──────>  :core  ──────>  :contracts
                  |
                  +---- uses the Greeting class from contracts
```

Suppose `:core` has a public method returning `Greeting` from `:contracts`. When writing `:app` code, does the compiler need to see the `Greeting` class? **Yes**, if that type appears in code or a public signature that the app needs to compile. Therefore `:core` should declare `api(project(":contracts"))` if `Greeting` is genuinely part of the API exposed by `:core`.

Conversely, if `:core` uses a library only to implement **internal** logic and prevents types from that library from appearing in the consumer's compile contract, `implementation(project(":contracts"))` is usually the better choice.

After this lesson, you will:

1. Understand `project(":module")` and the requirements for projects to belong to the same build.
2. Distinguish **project dependencies**, **external module dependencies**, and **file dependencies**.
3. Understand `api` vs. `implementation` accurately, especially regarding the **compile classpath** and **runtime classpath**.
4. Know when a data type is part of a library's **public API**.
5. Run a three-project Java 17 build yourself, change dependency declarations, and observe compiler errors.
6. Read the dependency tree and `apiElements`/`runtimeElements` variants using Gradle commands.
7. Avoid overexposing dependencies, creating circular dependencies, or making builds non-reproducible.

## 2. From a Single Project to a Multi-Project Build

A Gradle project typically has a `build.gradle` or `build.gradle.kts` script describing its own plugins, dependencies, and tasks. A multi-project build has a **root project** and subprojects declared in the settings file.

Groovy DSL example in `settings.gradle`:

```groovy
rootProject.name = 'project-api-demo'

include 'contracts', 'core', 'app'
```

Gradle interprets project paths as follows:

| Project Path | Default Directory | Example Responsibility |
| --- | --- | --- |
| `:` | Root build | Coordination and shared configuration if any |
| `:contracts` | `contracts/` | Defines shared types/contracts |
| `:core` | `core/` | Implements business logic using contracts |
| `:app` | `app/` | Application consuming core's API |

The leading `:` is a **project path from the root**, not an OS directory separator. `project(':core')` references a **subproject** included in the same build; it does not mean Gradle automatically downloads a module named `core` from Maven Central.

In a Java multi-project build, projects typically have their own source sets:

```text
project-api-demo/
├── settings.gradle
├── contracts/
│   ├── build.gradle
│   └── src/main/java/...
├── core/
│   ├── build.gradle
│   └── src/main/java/...
└── app/
    ├── build.gradle
    └── src/main/java/...
```

Each project has tasks such as `:core:compileJava` or `:app:build`, and inter-project dependencies allow Gradle to determine automatically which work must finish first so consuming projects have valid classpaths.

### 2.1. Project Dependencies vs. External Dependencies

In Groovy DSL:

```groovy
dependencies {
    implementation project(':core')
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

- `project(':core')`: uses components built/exposed by project `:core` in the **same build**.
- `'org.apache.commons:commons-lang3:3.14.0'`: uses an external module by `group:artifact:version` coordinates; Gradle needs an appropriate repository to resolve it.

In Kotlin DSL:

```kotlin
dependencies {
    implementation(project(":core"))
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

For internal project dependencies, Gradle can select the appropriate output/classes directory or artifact based on variant and dependency type; do not claim every build must always produce a physical JAR before compiling the consumer. Selection mechanics are explained in section 7.

### 2.2. When Not to Use `project(...)`

If a module has already been published as a standalone Maven library outside this build, normally use:

```groovy
dependencies {
    implementation 'com.example.training:math-utils:1.2.0'
}
```

If you need to coordinate **multiple independent builds** developed together, Gradle provides composite builds via `includeBuild(...)`. That is not the same concept as `include 'core'`; `project(':core')` does not automatically access projects in an external build included via composite builds. Do not swap the two mechanisms mechanically.

## 3. The `java-library` Plugin and Two Key Configurations

Gradle provides the `java` plugin for projects with Java code. The `java-library` plugin adds a model for **Java libraries with a public API** along with the appropriate dependency configurations.

In `core/build.gradle`:

```groovy
plugins {
    id 'java-library'
}
```

With `java-library` applied, you can declare:

```groovy
dependencies {
    api project(':contracts')
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

With Kotlin DSL, the valid syntax is:

```kotlin
plugins {
    id("java-library")
}

dependencies {
    api(project(":contracts"))
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Using `api` is meaningful when the project **is a library**: it tells consumers that a dependency must be present when **compiling code that uses the library**. By contrast, `implementation` states that the dependency is needed for internal implementation; it is not automatically placed onto the consumer's **transitive compile classpath**.

**Important:** `api` is provided by `java-library`, not as a default configuration in every project applying only `java` or `application`. For applications, using `implementation` for direct dependencies is usually right; an application is not a library exposing APIs to downstream consumers.

To avoid confusion, match it to the project's purpose:

| Project Kind | Common Plugin | Dependency Configuration |
| --- | --- | --- |
| Library providing a public Java API | `java-library` | `api` when exposure is needed; `implementation` for internal details |
| Java application with `main` | `application` | `implementation`, `runtimeOnly`, `testImplementation`... |
| Java module without library consumers | `java` | `implementation`, `compileOnly`, `runtimeOnly`... |

## 4. How Does `api` Differ from `implementation` on the Compile Classpath?

Suppose:

```text
:app --implementation--> :core
:core --api------------> :contracts
```

When `:app` compiles, Gradle builds a classpath containing `:core` and the dependencies that `:core` exposes on its **API variant**. Because `:contracts` is declared with `api`, the appropriate public classes in `:contracts` can be used in `:app` code.

If changed to:

```text
:app --implementation--> :core
:core --implementation--> :contracts
```

then `:contracts` is still needed to compile **`:core` itself**, and usually remains a runtime dependency of `:core`. However, it is **not transitively propagated onto `:app`'s compile classpath solely through the dependency on `:core`**.

Summary table:

| Declaration in `:core` | Does `:core` itself compile with the dependency? | Does `:app` receive it via `:core`'s compile API? | Typically included in `:core`'s runtime dependencies? |
| --- | --- | --- | --- |
| `api project(':contracts')` | Yes | Yes | Yes |
| `implementation project(':contracts')` | Yes | No | Yes |
| `compileOnly project(':contracts')` | Yes | No | Not automatically added to runtime |
| `runtimeOnly project(':contracts')` | Not used for core's compile | No | Yes |
| `compileOnlyApi project(':contracts')` | Yes | Yes on compile API | Not automatically added to runtime |

`compileOnlyApi` is a specialized option in the Java Library plugin when a type exposed in the API is **needed only at compile time**, without expecting runtime to pull that dependency automatically. Use it judiciously; for most typical Java APIs, `api` or `implementation` suffices.

**Remember:** from a **library consumer's** perspective, the pivotal difference between `api` and `implementation` is **whether the dependency flows into the transitive compile classpath**. Do not interpret `implementation` as "top secret": internal libraries can still appear at runtime, in distributions, or when inspecting the dependency graph.

## 5. What Does "Exposed API" Mean in Java?

The word `api` in Gradle does not simply mean every class inside the module is public. In Java, a library's public API consists of **the elements external code must know about to write and compile programs using the library**.

Example:

```java
package demo.core;

import demo.contracts.Greeting;

public final class Greeter {
    public Greeting greet(String who) {
        return new Greeting("Xin chào, " + who + "!");
    }
}
```

The `Greeter` class in `:core` has a public method returning `Greeting`, while `Greeting` resides in `:contracts`. A consumer needs to **know the definition of `Greeting`** if it writes:

```java
Greeting value = new Greeter().greet("Gradle");
System.out.println(value.text());
```

Because that type appears in the public signature, `:core` **exposes the contract type** of `:contracts`. Under the Java Library model, `api project(':contracts')` is the natural declaration if `:core` wants consumers to use this API without having to declare `:contracts` themselves.

Other signs that a dependency may belong to the API:

- Types of **parameters** in public methods or constructors.
- Types of **return values** of public methods.
- Public **superclasses** or **interfaces** that a library class extends or implements.
- Types in public fields, generic type arguments, generic bounds, or public annotations that consumers must use.
- Checked exception types declared in public APIs, if consumers need to reference or catch them.
- Classes/contracts on the public surface that compiler tools or library users must read.

Example:

```java
public interface GreetingService {
    demo.contracts.Greeting greet(String name);
}
```

This is also a public signature depending on `Greeting`, even though the interface contains no implementation code.

Conversely:

```java
package demo.core;

import demo.contracts.Greeting;

public final class GreetingFacade {
    public String greetMessage(String name) {
        Greeting greeting = new Greeting("Xin chào, " + name + "!");
        return greeting.text();
    }
}
```

In this example, the public signature uses only `String`, while `Greeting` is an **internal implementation detail**. If consumers only call `new GreetingFacade().greetMessage("Gradle")`, consumers do not need to reference the `Greeting` type directly at compile time. In that case, `implementation project(':contracts')` is usually more appropriate, provided the application's runtime includes the required dependency.

**Do not decide solely by checking for an `import` line in the library's source.** A dependency may be imported in internal code without leaking into the API; conversely, a type may be referenced by fully qualified name in a public signature with no import statement.

## 6. Three-Module Java 17 Hands-On Project — Working Version with `api`

This section builds a complete project comprising:

```text
:contracts -- exposes record Greeting
:core      -- exposes class Greeter, with a public method returning Greeting
:app       -- uses Greeter and Greeting to print a greeting
```

The application will run **when `:core` declares `api project(':contracts')`**.

### 6.1. Requirements and File Tree

Requires JDK 17 and a Gradle version compatible with JDK 17; you can use the project's Gradle Wrapper. Use the directory layout:

```text
project-api-demo/
├── settings.gradle
├── contracts/
│   ├── build.gradle
│   └── src/main/java/demo/contracts/Greeting.java
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/Greeter.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
```

No Maven Central repository is needed because the example uses only internal projects and the Java standard library. The `java-library` and `application` plugins are built into Gradle.

**Root `settings.gradle`:**

```groovy
rootProject.name = 'project-api-demo'

include 'contracts', 'core', 'app'
```

**`contracts/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

**`contracts/src/main/java/demo/contracts/Greeting.java`:**

```java
package demo.contracts;

public record Greeting(String text) {
}
```

`record` is a modern Java feature available in Java 17. It automatically provides the `text()` accessor for the `text` component and the `new Greeting(String)` constructor.

**`core/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    api project(':contracts')
}
```

**`core/src/main/java/demo/core/Greeter.java`:**

```java
package demo.core;

import demo.contracts.Greeting;

public final class Greeter {
    public Greeting greet(String who) {
        return new Greeting("Xin chào, " + who + "!");
    }
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'demo.app.Main'
}
```

**`app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.contracts.Greeting;
import demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        Greeting greeting = new Greeter().greet("Gradle");
        System.out.println(greeting.text());
    }
}
```

### 6.2. Running the Build

If the project already has a Wrapper, use it. If you just created the directory from the files above and **do not yet have a Wrapper**, install a compatible Gradle version and run once at the root:

```bash
gradle wrapper
```

On Linux/macOS:

```bash
./gradlew :app:run --quiet
```

On Windows PowerShell:

```powershell
.\gradlew.bat :app:run --quiet
```

With a matching JDK and Gradle, the stdout produced by `Main.main` is:

```text
Xin chào, Gradle!
```

`--quiet` reduces Gradle logging, though environment-specific notices may still appear. The line above is the application's output, not the full tool log.

### 6.3. Which Projects Did Gradle Place on the Compile Classpath?

Dependency relationships of the example:

```text
:app
  implementation -> :core
                       api -> :contracts

:app:compileClasspath
  |
  +--> :core
  +--> :contracts       (transitively via :core's API variant)
```

Key point: `app/build.gradle` does **not** directly declare `implementation project(':contracts')`. Yet `Main.java` can still import `demo.contracts.Greeting` because `:core` **exposed** that dependency via `api`.

Task impact:

- `:contracts:compileJava` compiles the `Greeting` record.
- `:core:compileJava` compiles `Greeter`, requiring the `Greeting` type.
- `:app:compileJava` compiles `Main`, also seeing `Greeting` via the transitive dependency.
- `:app:run` runs the application with the appropriate runtime classpath.

Gradle uses its dependency model and task/provider wiring to prepare related outputs. Do not assume a specific ordering of log lines during parallel builds; the invariant is that consuming projects receive required artifacts/classes before compiling or running.

## 7. Core Experiment: Changing `api` to `implementation`

In `core/build.gradle`, **change just one line**:

**Before:**

```groovy
dependencies {
    api project(':contracts')
}
```

**After:**

```groovy
dependencies {
    implementation project(':contracts')
}
```

Keep `Greeter.java` and `Main.java` from section 6 unchanged. Then at the root, try recompiling the application:

```bash
./gradlew :app:clean :app:compileJava --console=plain
```

**Expected outcome: `:app:compileJava` fails**, because `Main.java` imports `demo.contracts.Greeting`, yet `:contracts` is no longer supplied on `:app`'s compile classpath solely through `implementation project(':core')`. Exact messages vary by JDK/Gradle version and typically report that package `demo.contracts` does not exist or `Greeting` cannot be resolved.

Meanwhile, `:core` compiles cleanly on its own because `implementation project(':contracts')` remains on **`:core`'s own compile classpath**. It is simply not **exposed transitively** onto the consumer's compile classpath.

**Understand the result accurately:** changing `api` to `implementation` does not necessarily remove `:contracts` from `:app`'s **runtime dependencies**. The Java Library plugin normally exposes both API and implementation dependencies through the runtime variant. The issue here is consumer compile visibility, not proving the artifact disappears everywhere.

### 7.1. First Fix: Restore `api` to Match the Contract

If `Greeter.greet()` must **continue returning `Greeting`**, restore:

```groovy
dependencies {
    api project(':contracts')
}
```

Then run:

```bash
./gradlew :app:clean :app:run --quiet
```

The application output returns to:

```text
Xin chào, Gradle!
```

This is the right choice when `Greeting` genuinely belongs to `:core`'s public contract.

### 7.2. Second Fix: Redesign the API to Hide Internal Types

If `Greeting` is meant to be strictly an implementation detail, you can **change `Greeter`'s public signature** to return only `String`.

Replace `core/src/main/java/demo/core/Greeter.java` with:

```java
package demo.core;

import demo.contracts.Greeting;

public final class Greeter {
    public String greetMessage(String who) {
        Greeting greeting = new Greeting("Xin chào, " + who + "!");
        return greeting.text();
    }
}
```

Change `app/src/main/java/demo/app/Main.java` to:

```java
package demo.app;

import demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(new Greeter().greetMessage("Gradle"));
    }
}
```

Here `core/build.gradle` **keeps `implementation project(':contracts')`**. Run:

```bash
./gradlew :app:clean :app:run --quiet
```

Stdout remains:

```text
Xin chào, Gradle!
```

The difference lies in the **API contract**: the consumer no longer needs to know or import `Greeting`; `:core` encapsulates how the greeting is constructed and formatted. This is often the better design if `Greeting` does not need to be part of the API.

### 7.3. Third Fix: Consumer Declares Direct Dependency (Consider Design Carefully)

A technical way for the original `Main` code to compile while `:core` uses `implementation` is for **app to declare it itself**:

```groovy
dependencies {
    implementation project(':core')
    implementation project(':contracts')
}
```

This is valid when `:app` **genuinely uses the contract directly** and intentionally declares that dependency. However, if `:core` exposes `Greeting` in a public method without exposing the dependency via `api`, the library's configuration remains inconvenient for other consumers. Do not use this third approach to mask a flawed API design when publishing a library for multiple consumers.

**Experiment conclusion:** choosing `api` vs. `implementation` must follow the **library's public contract**, not merely a desire for "fewer dependencies" or a quick reaction to one failed build.

## 8. `apiElements` and `runtimeElements`: A Closer Look at Gradle Variant-Aware Resolution

Gradle does not treat a dependency merely as a "set of JARs". With the Java Library plugin, Gradle exposes **variants** tailored to consumer needs:

- **API variant** (typically outgoing configuration `apiElements`): describes components and dependencies required for consumers to **compile**.
- **Runtime variant** (typically `runtimeElements`): describes components and dependencies required for consumers to **run**.

When `:app:compileJava` needs dependencies from `:core`, Gradle selects the variant matching the consumer's compile usage. When `:app:run` needs the runtime classpath, Gradle selects the variant matching runtime usage.

Simplified model:

```text
:core
   |
   +--> apiElements
   |      |
   |      +--> api dependencies
   |      +--> appropriate API output/classes/artifact
   |
   +--> runtimeElements
          |
          +--> api dependencies
          +--> implementation dependencies
          +--> runtimeOnly dependencies
          +--> appropriate runtime output/artifact
```

The arrows here represent **which dependency kinds are exposed**, not every metadata/attribute detail Gradle actually evaluates. Gradle may have multiple variants based on JVM target, classes/JAR library elements, capabilities, or other plugins.

Therefore:

- **`api`** affects the consumer's **public compile dependency graph**.
- **`implementation`** serves the library internally while still being included in the **runtime graph** when needed.
- **`runtimeOnly`** is not needed for compile, yet may be needed at runtime.
- **`compileOnly`** may be needed for compilation, yet is not automatically included in the consumer's runtime.

Do not assume Gradle must always execute `:core:jar` before `:app` can compile: variant and artifact selection can use classes directories or outputs directly if exposed and compatible. What matters is that **dependency metadata and input artifacts are provided accurately**, not intermediate filenames.

### 8.1. Inspecting Variants from the CLI

At the root of the section 6 project, run:

```bash
./gradlew :core:outgoingVariants
```

This command lets you observe the variants exposed by the project, including `apiElements` and `runtimeElements` when created by the corresponding plugins. Depending on your Gradle version, output may display attributes, capabilities, artifacts, and secondary variants; do not memorize a verbatim log format.

To focus on a single variant (if your Gradle version supports the option):

```bash
./gradlew :core:outgoingVariants --variant apiElements
./gradlew :core:outgoingVariants --variant runtimeElements
```

Read the output alongside `core/build.gradle` to see why a dependency appears only in the runtime variant or in both API and runtime.

## 9. Reading the Dependency Graph Before and After Changes

Two commands worth remembering at the root:

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
```

When `:core` declares `api project(':contracts')`, the app's compile graph typically shows `:contracts` under `:core`, represented schematically as:

```text
compileClasspath
\--- project :core
     \--- project :contracts
```

When `:core` switches to `implementation project(':contracts')`, the app's compile graph no longer displays `:contracts` as a transitive compile dependency through `:core`:

```text
compileClasspath
\--- project :core
```

Yet the app's runtime graph can still include:

```text
runtimeClasspath
\--- project :core
     \--- project :contracts
```

These are **diagrams illustrating expected dependency structure**, not character-for-character CLI output guarantees; Gradle may print additional variant metadata, constraint markers, or different tree formatting.

Use `dependencyInsight` when you need to know why a module was selected:

```bash
./gradlew :app:dependencyInsight --configuration compileClasspath --dependency contracts
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency contracts
```

What matters is inspecting the **right configuration**. A module appearing in `runtimeClasspath` does not prove it is also in `compileClasspath`. Conversely, `compileOnly` may appear at compile time without appearing in `runtimeClasspath`.

To see which project paths exist, run:

```bash
./gradlew projects
```

The `projects` task confirms `:contracts`, `:core`, and `:app` are included by settings. If Gradle reports it cannot find `project ':core'`, check the settings file and project names before suspecting a Maven repository.

## 10. API-Related Dependency Configurations

Besides `api` and `implementation`, learners will encounter:

| Configuration | Primary Purpose | Exposed to Consumer Compile under Java Library API? |
| --- | --- | --- |
| `api` | Dependency belonging to the library's public contract | Yes |
| `implementation` | Dependency needed for internal compilation/implementation | No, though usually present at runtime |
| `compileOnly` | Present only to compile the current project | No |
| `compileOnlyApi` | Compile-only dependency exposed for consumer compilation | Yes, without automatically adding to runtime |
| `runtimeOnly` | Needed only at runtime | No |
| `testImplementation` | Dependencies for the project's own test code | No |
| `testRuntimeOnly` | Dependencies needed only when running the project's tests | No |

Do not use `api` for JUnit libraries just so every module can write tests. Each project should manage its own appropriate test dependencies, or the team can apply a **convention plugin** to standardize test setup. `:core`'s test dependencies do not automatically become `:core`'s public API.

### 10.1. `api` Does Not Make Every Dependency "Appear in Every Project"

`api` affects only **consumers of that project/library** via the corresponding variants. For example, `:reports` does not depend on `:core` and will not receive `:contracts` merely because `:core` uses `api`.

Similarly, if `:app` is an end-of-the-chain application, it does not need `java-library` to expose transitive APIs to another project. Using `implementation project(':core')` in the application is appropriate; whether `:core` uses `api` or `implementation` is decided in the **library**.

### 10.2. `api` Does Not Control Java Access Modifiers

A `package-private` class in `:contracts` still obeys Java access rules. `api project(':contracts')` does not make that class public. Gradle mechanisms control **classpath availability**; the Java compiler controls **type access**, package visibility, module systems, and language semantics.

### 10.3. `implementation` Is Not a Security Measure

If a class resides in the runtime artifact, runtime code or analysis tools can still inspect it in many contexts. `implementation` does not encrypt JARs, hide bytecode, or prevent reverse engineering. It solely describes the **dependency contract**, specifically on the consumer's compile classpath.

## 11. Why Not Put Every Dependency in `api`?

A "play it safe" shortcut is using `api` for all library dependencies. That may make consumer code compile more easily in the short term, yet carries long-term consequences:

1. **Leaking implementation details:** consumers may start importing types intended solely for the library's internal code.
2. **Bloated compile classpaths:** consumers see many unnecessary dependencies.
3. **Wider blast radius for changes:** modifying an API dependency can force many consuming projects to re-evaluate related compilations.
4. **Tighter upgrade constraints:** consumers may accidentally depend directly on a version or type the library never intended to maintain as a public contract.
5. **Dependency conflicts:** transitively exposing many modules/variants via APIs can make graphs harder to manage.
6. **Reduced encapsulation:** the library becomes a conduit propagating all of its dependencies across the entire system.

Conversely, using `implementation` for a dependency required by a **public signature** causes consumer compile errors or forces consumers to "patch" dependencies directly. Therefore there is no universal rule to "always use implementation" or "always use api"; the choice must reflect the actual public API.

A simple rule of thumb:

> **Expose only the dependencies that library users genuinely need to compile and use the designed public contract.** Everything serving only internal implementation belongs in `implementation`.

## 12. Impact on Incremental Compilation and Build Speed

In large multi-project builds, Gradle tries to avoid repeating unnecessary work. Separating `api`/`implementation` supports this model:

- Changes in **implementation details** do not necessarily require recompiling every consumer if the consumer-visible API remains compatible and Gradle's tracking conditions allow it.
- A change in the **public API** can impact consumers and trigger related work.
- A dependency exposed via `api` can widen a consumer's compile classpath more than necessary.

Do not promise that changing one keyword to `implementation` will always reduce build time by a fixed percentage. Many other factors matter: plugin types, compilation modes, Gradle version, annotation processors, caching, source edits, parallel execution, and build configuration.

To observe in practice:

```bash
./gradlew :app:compileJava --console=plain
./gradlew :app:compileJava --console=plain
```

On the second run, tasks may report `UP-TO-DATE`. After editing a public signature or an implementation body, observe which tasks re-run using `--info`. This teaches the effect of dependency metadata through evidence rather than guesswork.

## 13. Project Dependencies, Build Order, and the Task Graph

When `:app` depends on `:core` and `:core` depends on `:contracts`, Gradle understands it must prepare the outputs of related modules.

```text
:contracts:compileJava
          |
          v
:core:compileJava
          |
          v
:app:compileJava
          |
          v
:app:run
```

This diagram shows a simplified view when tasks actually have to produce outputs for the first time. In a cached or up-to-date build, some tasks may be `UP-TO-DATE` or handled differently. Gradle can consume class directories/variants and specialized tasks, so the real task list is not limited to just those four lines.

**Do not manually wire chains of `dependsOn` just to compile project dependencies**:

```groovy
dependencies {
    implementation project(':core')
}
```

Configuring a project dependency already feeds data dependencies and appropriate artifacts/providers into Gradle's model. When a task consumes its compile classpath, Gradle knows it needs outputs from the other project. Arbitrarily injecting `dependsOn(':core:build')` onto `:app:compileJava` can execute redundant tests/packaging and create unintended cycles or task relationships.

### 13.1. Avoid Circular Dependencies

Invalid example:

```text
:app -> :core -> :contracts -> :app
```

A dependency cycle prevents Gradle from computing a valid execution order for tasks and can report a circular dependency error. This usually indicates module responsibilities have not been cleanly separated.

Common remedies:

- Extract shared contracts/types into an independent `:contracts` project.
- Have higher-level modules depend on lower-level modules, avoiding reverse dependencies from low to high.
- Move interfaces to a neutral module, implement them in another module, and inject implementations at runtime.
- Review test-only dependencies, or extract a test fixtures module if genuinely needed.

Do not try to fix a cycle by switching `api` to `implementation` hoping Gradle will break the cycle automatically. Both remain **dependencies from one project to another**, differing only in exposed classpath scope.

## 14. Kotlin DSL: Equivalent Syntax and Proper Imports

Equivalent `core/build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    api(project(":contracts"))
}
```

Example `app/build.gradle.kts`:

```kotlin
plugins {
    application
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    implementation(project(":core"))
}

application {
    mainClass.set("demo.app.Main")
}
```

Example `settings.gradle.kts`:

```kotlin
rootProject.name = "project-api-demo"
include("contracts", "core", "app")
```

The Java files from section 6 stay identical; only the Gradle DSL changes. Do not keep both `build.gradle` and `build.gradle.kts` with conflicting configurations in the same directory assuming Gradle merges them. Pick one DSL consistently per script.

**Note on accessors:** `api(...)` is a dependency configuration provided by the Java Library plugin and is accessible in Kotlin DSL once the plugin is properly declared. If a project has not applied `java-library`, Kotlin may report `Unresolved reference: api`. That is not a bug in the `:contracts` project dependency, but rather because **the `api` configuration does not exist** in the current model.

### 14.1. When Writing Custom Build Logic

Inside plugins or shared configuration code, you can use Gradle's explicit API:

```kotlin
dependencies.add("api", project(":contracts"))
```

This is an **illustrative snippet** valid only where `dependencies`, `project(...)` are in scope and the Java Library plugin has created the `api` configuration. Using string names does not automatically create missing configurations. In normal build scripts, `api(project(":contracts"))` is easier to read and offers better IDE checking.

## 15. Nested Modules and Project Paths

Not every project sits directly under the root:

```text
platform/
├── settings.gradle
└── services/
    ├── billing/
    └── catalog/
```

Settings can use:

```groovy
rootProject.name = 'platform'
include ':services:billing'
include ':services:catalog'
```

Another project wanting to depend on billing can declare:

```groovy
dependencies {
    implementation project(':services:billing')
}
```

The path `:services:billing` is a path in the **Gradle project model**, not necessarily a Maven coordinate. By default, Gradle maps it to the corresponding directory, though settings can customize `projectDir` for a project path.

If Gradle reports a project path cannot be found, do not immediately add a Maven repository. Run `./gradlew projects` and inspect your `include` statements. The problem may simply be a typo in the project path or a project missing from the build.

## 16. Publishing a Library Outside the Build: Meaning of API Metadata

When projects live in the same multi-project build, Gradle uses variant-aware project dependencies to understand `api`/`implementation` relationships. When publishing a library for others via a Maven repository, metadata plays an analogous role.

For example, library `:core` uses:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}
```

Publishing configuration requires adding group, version, publication, and an appropriate repository if you actually intend to publish. This is **not** required to run the three-project example in section 6.

With `java-library`, Gradle can publish API/runtime variant info via **Gradle Module Metadata** for Gradle consumers when publications are configured properly. Maven POM has its own scope model and does not represent all Gradle variant attributes equivalently.

Therefore:

- **Within the same build:** use project dependencies and Gradle variants.
- **Via a Maven repository:** use published coordinates; metadata decides which dependencies consumers receive.
- **When publishing:** inspect the API/runtime dependency graphs carefully before releasing, since changing `api` can affect consumers outside your repository.

Do not mistake `api` for a command that automatically uploads an artifact to Maven. It is a **dependency configuration**, not a publishing command.

## 17. Common Issues and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Project with path ':core' could not be found` | Project not included via `include` or wrong path | Fix `settings.gradle`, check `./gradlew projects` |
| `Could not find method api()` in Groovy DSL | Project lacks the `api` configuration | Apply `java-library` if it is a library, or use the right configuration |
| `Unresolved reference: api` in Kotlin DSL | `api` accessor unavailable due to plugin/model | Apply `id("java-library")` in the right place and sync |
| `:app` cannot import `Greeting` | `:core` uses `implementation` while app needs a type from `:contracts` | Use `api` if it is a public contract, or declare a direct dependency if intentional |
| App compiles yet misses classes at runtime | Dependency is `compileOnly` or wrong packaging/runtime dependency | Inspect `runtimeClasspath` and dependency types |
| `:core` compile fails even though app looks right | `:core` omitted a direct dependency used by core code | Add the dependency to `:core` itself |
| API compile graph is too large | Library uses `api` for too many internal details | Narrow to `implementation` when public types are not exposed |
| Consumer relies on internal library details | Consumer imports transitively available classes outside public contract | Redesign API, declare direct dependency if needed |
| Compile tasks re-run frequently | ABI/classpath/plugin/annotation processor changes or optimization not enabled | Use `--info`, check task states, inspect dependency graph |
| Circular dependency between projects | Projects form a dependency cycle | Extract contracts/interfaces, adjust dependency direction |
| `:app:build` command not found | Wrong project path or plugin does not create expected task | Check `projects`, `:app:tasks --all` |
| `:contracts` present at runtime yet absent from app's compile graph | `:core` declares `implementation` | Expected semantics; verify what the public API needs |
| Package-private class cannot be imported despite `api` | Java access modifiers forbid it | Fix Java visibility design, not the dependency configuration |
| `jar` built yet another project misses new types | Wrong project path, package, dependency variant, or stale output | Check settings, graph, source sets, compiled outputs |
| Trying to reference an external build with `project(':other')` | `project(...)` points only to projects in the current build | Look into composite build `includeBuild` or published module dependencies |
| Adding `api` to "secure" code | `api`/`implementation` do not control bytecode security | Use dedicated security mechanisms and proper API design |

### 17.1. Short Debugging Workflow

1. **Identify which project failed:** `:contracts:compileJava`, `:core:compileJava`, or `:app:compileJava`?
2. **Check settings:** did root `include` the exact project path?
3. **Check plugins:** is the module a Java library or application? Does it have an `api` configuration?
4. **Check consumer code:** which type is directly imported and which project owns it?
5. **Check public signatures:** does that dependency appear in exposed methods/fields/interfaces or only in implementation?
6. **Compare graphs:** `compileClasspath` and `runtimeClasspath` of the consumer in question.
7. **Re-verify with actual commands:** run `:app:clean :app:compileJava` then `:app:run`.
8. **Only then consider tuning:** avoid putting everything into `api` just to silence a specific error.

## 18. Extended Hands-On Exercises

### Exercise A — Measure Compile Visibility with One Change

Using the section 6 project, record the application output with `api project(':contracts')`. Switch to `implementation project(':contracts')`, run `:app:clean :app:compileJava`, and explain why app fails even though core still compiles.

**Guided answer:** the public signature of `Greeter.greet` returns `Greeting`, yet the `Greeting` type has been hidden from the app's transitive compile classpath. The error has nothing to do with the greeting string content or the `run` command.

### Exercise B — Inspect Two Different Graphs

Run:

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
```

Compare before and after changing `api` to `implementation` in core. Why can the runtime graph still contain contracts even when the app's compile graph no longer reaches contracts transitively?

### Exercise C — Change the Public API Design

Replace `Greeter.greet` returning `Greeting` with `Greeter.greetMessage` returning `String` as in section 7.2. Keep `implementation project(':contracts')` in core. Rewrite app without importing `Greeting` and run the application. Explain how the core module hides implementation details behind its API.

### Exercise D — Add an External Library

In `:core`, to use `org.apache.commons.lang3.StringUtils` strictly inside `Greeter`, add the appropriate Maven Central repository and:

```groovy
dependencies {
    api project(':contracts')
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

Explain why `commons-lang3` should be `implementation` if none of its types appear in `:core`'s public API. Inspect the app's compile classpath to confirm the library does not automatically become an API dependency.

### Exercise E — Test Dependencies Must Not Leak

In `:core`, add JUnit Jupiter via `testImplementation` and configure `test` appropriately. Why shouldn't JUnit be switched to `api` just so app can write tests? How should each module manage its own test classpath?

### Exercise F — Try a Nested Project Path

Rename `:contracts` to `:shared:contracts` by updating settings, directories/`projectDir`, and dependencies. Run `projects`, update `project(':contracts')` to `project(':shared:contracts')`, and build. Why is renaming the folder alone without updating settings and dependencies insufficient?

### Exercise G — Dependency Cycle

Sketch the cycle `:app -> :core -> :contracts -> :app`. You do not need to run a failing build. Propose how to extract a neutral interface or invert a dependency direction so the graph becomes acyclic.

### Exercise H — Inspect Outgoing Variants

Run:

```bash
./gradlew :core:outgoingVariants
./gradlew :app:dependencyInsight --configuration compileClasspath --dependency contracts
```

Note the difference between what producer `:core` exposes and what consumer `:app` requests. How does this data relate to Gradle selecting the API variant?

### Self-Check Questions

1. Where does `project(':core')` point, and how does it differ from an external module dependency?
2. If root `settings.gradle` does not `include 'core'`, will `project(':core')` automatically search Maven Central?
3. What extra capability does `java-library` provide for API/implementation separation?
4. If a public method in core returns `demo.contracts.Greeting`, why should contracts normally be an `api` dependency?
5. With `implementation project(':contracts')` in core, is contracts still used to compile core itself?
6. Why can the app's runtime classpath contain contracts even when the app's compile classpath does not?
7. When core uses Greeting internally and returns `String`, is `implementation` more appropriate?
8. How do `apiElements` and `runtimeElements` describe two kinds of consumer requirements?
9. How does `compileOnlyApi` differ from `api` regarding runtime?
10. Why does an application module normally need only `implementation project(':core')` rather than `api`?
11. What harm does switching all dependencies to `api` do to encapsulation and build performance?
12. Does `api` automatically make a `package-private` class public?
13. Must Gradle always produce a JAR for core before compiling app?
14. How do `compileClasspath` and `runtimeClasspath` help debug two different classes of errors?
15. Why should circular project dependencies be avoided?
16. How does multi-project `include 'core'` differ from composite build `includeBuild(...)`?
17. Why is `implementation` not a bytecode security tool?
18. What should you inspect when app can import a type from a transitive dependency that the owning library never intended to expose?

**Takeaway:** In multi-project Gradle builds, `project(':module')` creates dependencies between projects declared in settings. For libraries using `java-library`, **`api` exposes dependencies needed by consumers to compile against the public contract**, whereas **`implementation` keeps dependencies within the library's implementation scope and appropriate runtime without propagating them transitively via the compile API**. Choose based on the **actual public signatures of your Java code**, verify with `compileClasspath`/`runtimeClasspath`, and rely on Gradle's task dependencies and variant resolution rather than manually wiring JAR paths.