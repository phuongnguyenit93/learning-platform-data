# Excluding Transitive Dependencies and Avoiding Accidental Removal of Required Libraries in Gradle

## 1. Why Understanding Dependency Exclusion Matters

In Gradle, declaring an external library typically brings in the **transitive dependencies** declared in that library's metadata. This is helpful: users do not have to manually list every underlying JAR for each dependency. Occasionally, however, a library pulls in an outdated module, one unused in your active code paths, one duplicating functionality from another module, or one conflicting with the current system.

Gradle provides `exclude(...)` to **omit a specified module from a branch or configuration being resolved**. Keep in mind: accidentally excluding a library still used by third-party code can break the application at runtime, even when `compileJava` succeeds.

Conceptual illustration:

~~~text
Application
  └── library-A
        ├── library-B   (actually needed by A at runtime)
        └── library-C   (unused by A in the current use case)
~~~

You may want to drop C, yet you must **verify** that A does not rely on C in important code paths. Never exclude B merely because your application's Java sources do not import B directly: A may call B internally.

This lesson helps you:

- Read the graph and distinguish **direct dependencies** from **transitive dependencies**.
- Use `exclude(group = "...", module = "...")` in **Kotlin DSL** and **Groovy DSL**.
- Distinguish **per-dependency excludes**, **per-configuration excludes**, and `isTransitive = false`.
- Understand why a module can still appear when only one path to it is excluded.
- Verify results using `dependencies`, `dependencyInsight`, and classpaths.
- Avoid dropping needed libraries from production runtime, tests, annotation processors, or distributions.
- Choose alternatives—constraints, BOMs/platforms, metadata rules, capabilities—when the issue is not an "unwanted module".
- Run a Gradle + Java 17 experiment from scratch and compare stdout before and after exclusion.

**Scope:** Exclude in this article refers to **dependency resolution**, not `Copy.exclude("**/*.java")` for filtering files, `-x test` for skipping tasks, or `.gitignore` for hiding files from Git.

## 2. Direct Dependencies vs. Transitive Dependencies

A Java project has:

~~~kotlin
plugins {
    id("application")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4")
}
~~~

Meaning:

1. `commons-beanutils:commons-beanutils:1.9.4` is the project's directly declared dependency.
2. According to the dependency metadata in Gradle's official guide example, this module also requires `commons-logging:commons-logging:1.2` and `commons-collections:commons-collections:3.2.2`.
3. Gradle resolves the graph for an appropriate configuration such as `runtimeClasspath`, fetching valid artifacts from the repository.
4. Modules present on the **resolved classpath** do not all have to be declared directly inside `dependencies { }`.

Illustrative tree:

~~~text
app
└── commons-beanutils:commons-beanutils:1.9.4 [direct]
    ├── commons-logging:commons-logging:1.2 [transitive]
    └── commons-collections:commons-collections:3.2.2 [transitive]
~~~

`group:name:version` identifies the requested module and version. In real resolution, Gradle also evaluates multi-branch graphs, constraints, variants, conflicts, and rules. You cannot deduce the exact runtime classpath merely by counting direct dependency lines.

### 2.1. Four Distinct Layers

| Layer | Role |
| --- | --- |
| **Dependency declaration** | The `implementation("group:name:version")` call in the build script |
| **Configuration scope** | `implementation`, `runtimeOnly`, `testImplementation`... grouping declarations by purpose |
| **Resolvable configuration** | `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`... resolved by Gradle into a graph |
| **Tasks and runtime** | `compileJava`, `test`, `run`, distributions, or applications actually consuming resolved files |

A module may be direct in `:library` yet transitive in `:app` if the app depends on the library. "Transitive" describes a **relationship in the graph**, not an artifact type.

### 2.2. Why Can a Transitive Library Be Crucial?

A parent dependency may rely on a child library for logging, JSON parsing, HTTP clients, database drivers, serialization, reflection, ServiceLoader, annotation processing, or optional features. The child dependency may **never appear in your application's Java sources** yet still be invoked by the parent library at runtime.

Errors that can occur:

~~~text
java.lang.NoClassDefFoundError: some/package/RequiredType
java.lang.ClassNotFoundException: some.package.RequiredType
java.lang.NoSuchMethodError: some.package.Library.method(...)
~~~

These are **illustrative error types**, not guaranteed stdout of the experiment below. `NoClassDefFoundError`/`ClassNotFoundException` may indicate a missing classpath entry; `NoSuchMethodError` often also points to API/ABI version incompatibility. Read `Caused by`, the graph, and the stacktrace before guessing.

## 3. Per-Dependency Exclude: Removing a Module Along One Branch

### 3.1. Kotlin DSL (`build.gradle.kts`)

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(
            group = "commons-collections",
            module = "commons-collections"
        )
    }
}
~~~

This snippet assumes the Java/Application plugin is applied and `repositories { mavenCentral() }` is configured. Effect:

- Keeps the direct `commons-beanutils` dependency.
- Excludes `commons-collections:commons-collections` from transitive dependencies arriving through this declaration.
- Does not exclude `commons-logging`, as it is a separate dependency of BeanUtils.
- Does not delete `commons-collections` from the Gradle cache or Maven Central.
- Does not alter dependency declarations of other projects automatically.

In Kotlin DSL, `exclude(group = "...", module = "...")` is an API call adding a rule; do not write conditional logic meant to execute at task execution time.

### 3.2. Groovy DSL (`build.gradle`)

~~~groovy
dependencies {
    implementation('commons-beanutils:commons-beanutils:1.9.4') {
        exclude group: 'commons-collections', module: 'commons-collections'
    }
}
~~~

Both examples carry **identical semantics**. Kotlin uses parentheses, double quotes, and named arguments; Groovy allows single quotes and map-style notation. Do not paste `exclude group: ...` directly into `.gradle.kts`, as that is invalid Kotlin syntax.

### 3.3. Group, Module, and Version Differ

Module coordinates:

~~~text
group : module : version
commons-collections : commons-collections : 3.2.2
~~~

Exclusion rules typically match by `group` and/or `module`. When you know both accurately, specify both. **Exclude is not a version-selection tool**: if you only want to avoid a buggy version, control the version via constraints, platforms/BOMs, or resolution rules rather than removing the entire module.

Overly broad example:

~~~kotlin
// May exclude far more modules than intended.
exclude(group = "org.apache.commons")
~~~

A single group can contain many critical libraries. For `commons-collections4`, specify both `group = "org.apache.commons"` and `module = "commons-collections4"` if removal is truly needed. Do not confuse it with `commons-collections:commons-collections` (the 3.x line), as **that is a different module**.

### 3.4. "Excluding One Branch" Does Not Delete a Direct Declaration

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("commons-collections:commons-collections:3.2.2")
}
~~~

`commons-collections` stays on the classpath because the project **directly declared** it on the second line. The rule attached to BeanUtils does not erase this direct declaration.

## 4. Why Does a Module Still Appear After Being Excluded?

Gradle evaluates the **entire dependency graph** and all relevant paths. A rule attached only to dependency A does not force dependency B to exclude the same module.

### 4.1. Single Path

~~~text
app
  └── A ──> X
~~~

With `implementation(A) { exclude(X) }` and no other path or direct dependency to X, X is no longer pulled into the graph via A.

### 4.2. Two Paths

~~~text
app
  ├── A ──exclude(X)──> X  [this path is excluded]
  └── B ──────────────> X  [this path still requires X]
~~~

Module X **can still appear** because branch B carries no matching exclusion. As Gradle's documentation explains, a per-dependency exclusion removes a module from the entire graph only when no remaining paths require that module.

Example from Gradle's documentation:

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("com.opencsv:opencsv:4.6")
}
~~~

In this illustrative graph, `opencsv` pulls in `commons-beanutils` along another path without an exclude rule, causing `commons-collections` to appear. Do not conclude Gradle "ignored the exclude"; the graph still contains a valid dependency path.

### 4.3. Excluding on All Relevant Paths — Only After Verifying Safety

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("com.opencsv:opencsv:4.6") {
        exclude(group = "commons-collections", module = "commons-collections")
    }
}
~~~

This is a **configuration pattern**, not a blanket recommendation to exclude collections from both libraries. Do so only after proving your active code paths do not require that module and testing the relevant BeanUtils and OpenCSV behavior.

**Watch out for similar names:** `org.apache.commons:commons-collections4` has a different group and module from `commons-collections:commons-collections`. It may still appear even when collections3 is excluded, and you should not automatically exclude collections4.

## 5. Configuration-Level Exclude: Broader Scope

Gradle also offers `Configuration.exclude(...)`. Instead of attaching the rule to one dependency declaration, the rule applies across a **specific configuration** and its resolution.

### 5.1. Kotlin DSL

~~~kotlin
configurations.named("runtimeClasspath") {
    exclude(
        group = "commons-collections",
        module = "commons-collections"
    )
}
~~~

This assumes the Java/Application plugin created `runtimeClasspath`. It is a **resolvable** configuration for main runtime code, not a task name.

Differences from per-dependency rules:

- Targets the configuration rather than only BeanUtils's branch.
- Can exclude a module even when brought in along multiple dependency paths within that configuration.
- Does not automatically remove the module from **all** other configurations such as `compileClasspath`, `testCompileClasspath`, custom tooling, or annotation processing.
- Can break runtime if another branch actually requires the module.

### 5.2. Groovy DSL

~~~groovy
configurations.named('runtimeClasspath') {
    exclude group: 'commons-collections', module: 'commons-collections'
}
~~~

Same semantics. This is not a command that deletes files in the build directory.

### 5.3. Placing Rules on implementation Spreads Wider

~~~kotlin
configurations.named("implementation") {
    exclude(group = "commons-collections", module = "commons-collections")
}
~~~

The Java plugin creates classpaths that inherit dependency declarations and exclude rules from `implementation`. Therefore, excluding at this scope affects both compile and runtime (as well as inheriting test scopes). Do not attach a rule to `implementation` when you only want to omit a module **in a single runtime branch**.

### 5.4. Excluding Across All Configurations Is Risky

~~~kotlin
// Anti-pattern unless backed by a verified project policy.
configurations.configureEach {
    exclude(group = "commons-collections", module = "commons-collections")
}
~~~

While syntactically valid, it affects many classpaths, tools, and variants. Gradle's best-practices documentation recommends **keeping exclusions as narrow as possible**, ideally per dependency declaration, and avoiding global rules unless truly necessary.

### 5.5. Scope Comparison Table

| Approach | Where Impact Starts | Main Risk |
| --- | --- | --- |
| `implementation("A") { exclude(X) }` | Transitive path of A | X may still enter via B |
| `configurations.named("runtimeClasspath") { exclude(X) }` | Runtime graph of that configuration | May deprive B of X at runtime |
| `configurations.named("implementation") { exclude(X) }` | `implementation` scope and inheriting configurations | May unexpectedly affect compile/test/runtime |
| `configurations.configureEach { exclude(X) }` | Many configurations across the project | High risk of broad accidental exclusion |

## 6. `isTransitive = false` Is Not Excluding One Module

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        isTransitive = false
    }
}
~~~

`isTransitive = false` suppresses all transitive dependencies through **that declaration**, not just `commons-collections`. `commons-logging` and other dependencies can vanish as well unless pulled in via another path.

| Configuration | Effect |
| --- | --- |
| `exclude(group, module)` on A | Excludes a specific module from paths through A |
| `isTransitive = false` on A | Fetches **no transitive dependencies** through A |
| `isTransitive = false` on a configuration | Disables transitivity across that configuration, potentially with very wide impact |

**Do not assume disabling transitivity on A permanently removes all child modules:** another dependency can still pull the module into the graph. If A's code paths require a child library, disabling all transitivity causes missing classes at runtime, forcing you to declare required libraries manually.

Do not confuse `isTransitive` with `extendsFrom`: `extendsFrom` inherits declarations/rules between configurations; transitivity resolves transitive dependencies from module metadata.

## 7. Runnable Gradle Kotlin DSL + Java 17 Hands-On Lab

This experiment uses **JDK 17**, a compatible Gradle version, Maven Central (network or cached artifacts), and the built-in Application plugin. The goal is to check **whether `.class` files exist on the runtime classpath**, not to invoke methods that might require the excluded module. Presence or absence of a class file **does not prove** excluding it is safe across all BeanUtils APIs.

### 7.1. Directory Tree

~~~text
exclusion-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

### 7.2. settings.gradle.kts

~~~kotlin
rootProject.name = "exclusion-lab"
~~~

### 7.3. First Version of build.gradle.kts

~~~kotlin
plugins {
    id("application")
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4")
}
~~~

Explanation:

- `application` provides Java compilation tasks and `run`.
- `mavenCentral()` resolves external artifacts.
- `java.toolchain` requires JDK 17 to compile and run Java; the machine must provide a compatible toolchain.
- `mainClass` is the fully qualified class name matching the package in `Main.java`.
- With no exclusions yet, `runtimeClasspath` includes BeanUtils's transitive libraries in the example.

### 7.4. Complete Java 17 File

`src/main/java/demo/Main.java`:

~~~java
package demo;

public final class Main {
    private Main() {
    }

    private static boolean present(String classFile) {
        return Main.class.getClassLoader().getResource(classFile) != null;
    }

    public static void main(String[] args) {
        System.out.println("beanutils=" +
                present("org/apache/commons/beanutils/BeanUtils.class"));
        System.out.println("logging=" +
                present("org/apache/commons/logging/LogFactory.class"));
        System.out.println("collections3=" +
                present("org/apache/commons/collections/FastHashMap.class"));
    }
}
~~~

**This is a compilable and runnable Java 17 program**. It uses `ClassLoader.getResource(...)` to check whether a class file is on the runtime classpath without forcing the JVM to load and run the inspected library's methods.

### 7.5. Running the Unexcluded Version

From the `exclusion-lab` root:

~~~bash
gradle --quiet run
~~~

With the standard graph and no extra configuration, **stdout printed by Java** is:

~~~text
beanutils=true
logging=true
collections3=true
~~~

These three lines confirm the class files are present; they **do not** prove all libraries are compatible with your application. Gradle `run` can execute only after dependencies resolve and the required toolchain is found.

### 7.6. Inspecting the Tree Before Exclusion

~~~bash
gradle dependencies --configuration runtimeClasspath
~~~

In the report, the relevant module branch looks roughly like (abbreviated, not full stdout):

~~~text
commons-beanutils:commons-beanutils:1.9.4
+--- commons-logging:commons-logging:1.2
\--- commons-collections:commons-collections:3.2.2
~~~

Record this graph for comparison. Actual dependency output may include conflict resolution notices, attributes, and report markers depending on your Gradle version.

### 7.7. Changing One Block to Exclude collections3

Keep `build.gradle.kts` unchanged except for replacing `dependencies { ... }` with:

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }
}
~~~

Run:

~~~bash
gradle --quiet run
~~~

Because no other path pulls collections3 back in this test project, Java stdout is:

~~~text
beanutils=true
logging=true
collections3=false
~~~

Explanation: `commons-beanutils` remains directly declared; `commons-logging` is still pulled transitively; the `FastHashMap.class` resource from collections3 is gone. This is a **module presence** check, not proof that every BeanUtils feature operates safely without collections3.

### 7.8. Inspecting the Tree After Exclusion

~~~bash
gradle dependencies --configuration runtimeClasspath
~~~

The abbreviated branch now shows:

~~~text
commons-beanutils:commons-beanutils:1.9.4
\--- commons-logging:commons-logging:1.2
~~~

This is the expected graph for this specific example, not a guarantee for every variant in a real-world project.

### 7.9. Adding a Direct Dependency to Test Another Path

Next, replace the dependencies block with:

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("commons-collections:commons-collections:3.2.2")
}
~~~

Run `gradle --quiet run` in the updated project; stdout becomes:

~~~text
beanutils=true
logging=true
collections3=true
~~~

Because collections3 is now **directly declared**. The exclude rule inside BeanUtils cannot remove a second direct declaration.

### 7.10. Verifying the Java Code Alone with javac/java

If you only have JDK 17 and are not running Gradle yet, you can still confirm the Java file is valid:

~~~bash
javac -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Because the `java` command's classpath contains only `out` with no external JARs, stdout is **exactly**:

~~~text
beanutils=false
logging=false
collections3=false
~~~

This javac/java test **does not verify Gradle exclusions**; it merely shows the Java code compiles on its own and the resource check reflects the provided classpath. To verify Gradle's behavior, use `gradle run` and `gradle dependencies`.

### 7.11. Gradle Wrapper and Windows

If a project has a Wrapper, use the project's pinned Gradle version:

~~~bash
# macOS/Linux
./gradlew --quiet run
./gradlew dependencies --configuration runtimeClasspath
~~~

~~~bat
rem Windows Command Prompt
gradlew.bat --quiet run
gradlew.bat dependencies --configuration runtimeClasspath
~~~

If there is no Wrapper yet, `gradlew`/`gradlew.bat` will not exist; use a compatible installed Gradle to generate the Wrapper when needed. You must have JDK 17 or toolchain provisioning configured. If Maven Central is unreachable offline and artifacts are not cached, a resolution failure does not mean your `exclude` syntax is wrong.

## 8. Multi-Branch Example: opencsv and commons-collections

To observe another path bringing a module back, replace the dependencies block in the experiment project with:

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("com.opencsv:opencsv:4.6")
}
~~~

Run:

~~~bash
gradle dependencies --configuration runtimeClasspath
gradle dependencyInsight --dependency commons-collections --configuration runtimeClasspath
~~~

In the graph from Gradle's guide, `opencsv` has a path to `commons-beanutils` without the exclusion, so `commons-collections` remains present. If results for a newer library version differ, trust the report of the **running graph** rather than forcing an old diagram.

To exclude on both branches (only after confirming active code paths genuinely do not need it):

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("com.opencsv:opencsv:4.6") {
        exclude(group = "commons-collections", module = "commons-collections")
    }
}
~~~

Do not automatically add an exclusion for `org.apache.commons:commons-collections4` just because its name resembles collections3; it is a separate module that may serve a different API.

## 9. Two Essential Commands: dependencies and dependencyInsight

### 9.1. Inspecting Each Resolved Classpath

~~~bash
gradle dependencies --configuration compileClasspath
gradle dependencies --configuration runtimeClasspath
gradle dependencies --configuration testRuntimeClasspath
~~~

Table:

| Configuration | What to Verify |
| --- | --- |
| `compileClasspath` | Modules required to compile main code |
| `runtimeClasspath` | Modules required when running the application |
| `testCompileClasspath` | Modules required to compile tests |
| `testRuntimeClasspath` | Modules present when executing tests |

**Do not confuse scopes:** an exclusion only on `runtimeClasspath` may leave `compileClasspath` untouched. Likewise, `testRuntimeClasspath` can pull in a module via `testImplementation` that is absent from main `runtimeClasspath`.

Helpful Gradle report markers:

- `(*)`: repeated subtree omitted when printing the report, **not** an exclusion notice.
- `(c)`: dependency constraint.
- `(n)`: dependency or configuration that cannot be resolved in the report.

### 9.2. Finding Every Path to a Module

~~~bash
gradle dependencyInsight --dependency commons-collections --configuration runtimeClasspath
~~~

`dependencyInsight` focuses on a single module, displaying relevant paths and version-selection reasons. Run it on the **exact resolved configuration of the failing task**.

Avoid `--single-path` during initial investigation when searching for all paths, because that flag shows only one path and easily hides other branches pulling the module into the graph.

### 9.3. Recognizing Version Conflicts

If a report prints:

~~~text
org.example:utility:1.2 -> 1.7
~~~

that usually means another version was chosen during resolution. It does not automatically mean the module should be excluded. When the goal is selecting a compatible version, use constraints, BOMs/platforms, or appropriate resolution mechanisms, then verify with `dependencyInsight` and tests.

### 9.4. Repeatable Investigation Workflow

1. Record the symptom: compile failure, runtime failure, test failure, duplicate class, security alert, or unusual size.
2. Identify the **configuration being resolved**: compile, runtime, test, annotation processor, custom tool, etc.
3. Run `dependencies --configuration ...` to capture a snapshot of the current graph.
4. Run `dependencyInsight --dependency group:name --configuration ...` to see every path reaching the module.
5. Read the parent dependency's documentation/metadata and verify whether the module is genuinely unused in your code paths.
6. Apply the **narrowest** possible exclusion; specify both group and module.
7. Re-run **the same two commands** and compare actual modules and versions.
8. Run compile, test, integration, and smoke checks on a production-like classpath.
9. Inspect distributions, fat JARs, or containers if packaging is complex.
10. Document the rationale and conditions for removing the rule when upgrading the parent library.

## 10. Avoiding Accidental Removal of Runtime-Required Libraries

### 10.1. "The App Does Not Import B" Is Not Enough

If BeanUtils or any library A invokes B's API to implement a feature, the fact that your app does not import B only proves your app's Java sources do not reference B **directly**. When invoking that feature of A, the JVM still needs B.

Therefore, a test checking only that `BeanUtils.class` is on the classpath or calling a single trivial method **does not** prove BeanUtils is completely safe without Commons Collections.

### 10.2. Why Can Tests Pass While Production Crashes?

- Unit tests mock the parent dependency and never invoke the real implementation.
- Tests exercise only a subset of the API.
- `testRuntimeClasspath` gets B from a test-only dependency, masking the absence of B on `runtimeClasspath`.
- B is required only for rare data inputs, specific drivers, or reflective loaders.
- Running via the IDE uses a different classpath than the distribution or container.
- A module excluded in one project is pulled back in by the test environment.

Run **smoke tests / integration tests** covering real functionality after excluding, and verify the production artifact.

### 10.3. Common Errors When a Module Is Missing

~~~text
java.lang.NoClassDefFoundError: some/package/RequiredType
~~~

May indicate the class is missing from the runtime classpath or a class linking/initialization error. Check the stacktrace, `Caused by`, and missing class path. Do not assume the exact module solely from the exception name if multiple JARs could contain that class.

~~~text
java.lang.ClassNotFoundException: some.package.RequiredType
~~~

Typically involves a classloader failing to locate the requested class name, especially with reflection.

~~~text
java.lang.NoSuchMethodError: some.package.Client.perform()
~~~

Usually requires checking ABI/version mismatches; excluding a module may not solve the underlying problem.

### 10.4. Accidental Exclusions May Only Surface in Production

Excluding a module will not necessarily fail `compileJava` if the Java compiler does not need classes from that module to compile your project's sources. Yet third-party libraries may still reference those classes at runtime. Therefore, **a passing build is not proof of safety**.

## 11. When Not to Exclude: Managing Versions and Variants

If the problem is that module X is needed yet the **selected version is wrong**, excluding X entirely can break functionality. Consider these mechanisms instead:

| Tool | Purpose |
| --- | --- |
| **Dependency constraints** | Express version requirements or bounds |
| **BOM/platform** | Align versions across related libraries |
| **Rich versions** (`strictly`, `reject`) | Avoid or forbid unacceptable versions |
| **Component metadata rules** | Fix inaccurate published dependency metadata |
| **Capabilities** | Model competing implementations |
| **Dependency substitution** | Replace a module with another module or project |
| **Dependency locking** | Pin resolution results for reproducibility |
| **Exclude** | Remove a genuinely unneeded module within a defined scope |

Kotlin DSL example of a dependency constraint:

~~~kotlin
dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3:3.14.0") {
            because("Use tested version")
        }
    }
}
~~~

A constraint is **a version-selection requirement if the module enters the graph**; it does not add the module to the graph on its own. This snippet illustrates usage inside a project with the Java plugin applied; it does not configure repositories.

When dealing with multiple logging implementations or mutually exclusive modules, proper capability and conflict modeling is often clearer than excluding a group of modules across all configurations. Gradle selects runtime variants based on attributes, so "sharing a group name" is insufficient grounds for excluding.

## 12. Which Configuration Should Hold the Exclude?

With Java/JVM plugins, each scope serves a distinct role:

| Scope/Configuration | Role |
| --- | --- |
| `implementation` | Dependencies used to compile and run main code |
| `compileOnly` | Used only when compiling main code |
| `runtimeOnly` | Needed only when running main code |
| `annotationProcessor` | Used for annotation processing |
| `testImplementation` | Libraries used to compile and run tests |
| `testRuntimeOnly` | Needed only during test runtime |
| `compileClasspath` | Resolvable classpath for `compileJava` |
| `runtimeClasspath` | Resolvable classpath for `run` or application runtime |
| `testCompileClasspath` | Resolvable classpath for compiling tests |
| `testRuntimeClasspath` | Resolvable classpath for executing tests |

If an annotation processor genuinely needs helper B, excluding B from `annotationProcessor` can break compilation; the effect differs from excluding on `runtimeClasspath`. Likewise, excluding a transitive test engine or launcher can prevent tests from starting.

**Attach rules only to the genuinely relevant dependency or configuration.** Before deciding a global exclusion is necessary, inspect the graphs of all important consumers.

## 13. Excludes in Multi-Project Builds

Example with `:app` and `:library`:

~~~kotlin
// app/build.gradle.kts, with Java/Application plugin applied.
dependencies {
    implementation(project(":library")) {
        exclude(group = "org.example", module = "legacy-helper")
    }
}
~~~

This is an **illustrative snippet**, not a standalone runnable project. It assumes `settings.gradle.kts` includes `":app"` and `":library"` and that `:library` exposes a variant consumable by `:app`.

When app depends on library:

- A module can enter via the project dependency or via other external dependencies of app.
- Excluding in app **does not delete** the dependency declaration from library's build script.
- `java-library` distinguishes `api` and `implementation`, affecting the compile and runtime variants visible to consumers.
- Do not use `extendsFrom` across projects to "push" exclusions: `extendsFrom` is a configuration relationship within **one** project.
- If a module enters through multiple project paths, inspect `:app:dependencies`/`:app:dependencyInsight` on the appropriate configuration.

Adding an exclusion in the root project can affect many subprojects if applied via `allprojects`/`subprojects` or shared conventions, so avoid unnecessary propagation.

## 14. Are Dependency Excludes the Same as File or Package Excludes?

**No.** Distinguish:

| Syntax | Effect |
| --- | --- |
| `implementation("A") { exclude(group, module) }` | Excludes a module dependency on that resolution branch |
| `configurations.named("runtimeClasspath") { exclude(...) }` | Excludes a module on that configuration |
| `tasks.register<Copy>("copy") { exclude("**/*.tmp") }` | Skips matching file paths while copying |
| `gradle build -x test` | Skips the `test` task from execution |
| `.gitignore` | Controls Git file tracking |
| `jar { exclude("...") }` | Filters file entries when packaging a JAR |
| `packaging/resources { ... }` | Packaging plugin rules, which may differ from dependency resolution |

If files end up in a fat JAR built by another plugin, excluding on a configuration only helps **if that plugin actually consumes that configuration**. Inspect the real output archive, not just Gradle's dependency report.

Exclusions also do not delete cached downloads or automatically update all SBOM/vulnerability/license reports. When security or compliance is the goal, inspect the **distributed artifact** and output metadata per project policy.

## 15. Long-Term Maintenance: Document Rationale and Test

Avoid leaving "mystery" exclusions in a project:

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        // Keep this rule only while integration/smoke tests confirm
        // used features do not require Commons Collections 3.x.
        // See project dependency decision record.
        exclude(group = "commons-collections", module = "commons-collections")
    }
}
~~~

Questions reviewers should ask:

1. Is the excluded module specified with **both accurate group and module**?
2. Is there a `dependencyInsight` report confirming the path to the module?
3. Why is the module **unneeded**, rather than merely "the wrong version"?
4. Could the rule be scoped more narrowly?
5. Are there any other paths pulling the module into the graph?
6. Are compile, runtime, test, and distribution classpaths still complete?
7. Do integration/smoke tests cover the parent library's used code paths?
8. Does excluding affect the API of consumers or other projects?
9. When upgrading the parent library, is the old rule still necessary?
10. Is an issue/ADR recorded to explain it later?

A rule that makes sense today can become dangerous after upgrading the parent library, as dependency metadata and code paths evolve. Re-verify during major upgrades.

## 16. Common Errors and How to Fix Them

### Error 1. Wrong Group or Module

`commons-collections:commons-collections` is not `org.apache.commons:commons-collections4`. Read the report for exact coordinates rather than guessing from part of a name.

### Error 2. One Exclude Is Not Enough Because Another Branch Exists

Run `dependencyInsight` to locate all paths. If other branches genuinely need the module, **do not exclude it everywhere** just to make the graph look "pretty".

### Error 3. Overly Broad Group Exclusion

~~~kotlin
exclude(group = "org.apache.commons")
~~~

May remove many essential modules. Narrow it with `module = "actual-name"`.

### Error 4. Using `isTransitive = false` to Drop a Single JAR

Drops every transitive dependency along that declaration, easily losing logging, parsers, or helpers. Use a per-dependency exclude when only one module is unwanted.

### Error 5. Checking Only compileClasspath

Runtime issues must be checked against `runtimeClasspath` and the packaged application. Adding an exclusion on `runtimeClasspath` may leave `compileClasspath` unchanged.

### Error 6. Seeing `(*)` in the Report and Assuming the Module Was Excluded

`(*)` only collapses a repeated subtree; it does not mean the module was removed from the graph.

### Error 7. Module Needed Only in a Rare Code Path

Unit tests pass while production fails due to reflection, drivers, or ServiceLoader. Add smoke/integration tests exercising actual functionality.

### Error 8. Using Exclude to Resolve a Version Conflict

If the module is still required, use appropriate constraints, BOMs, or platforms; removing the module can trigger `NoClassDefFoundError`.

### Error 9. Configuration-Wide Rule Spreading to Other Classpaths

`implementation` is a declarable scope inherited by multiple classpaths; a configuration-level exclude there can have broader effects than intended.

### Error 10. Using Exclude to Fix a Fat JAR Without Checking Task Inputs

A fat-JAR plugin may read a different configuration or add custom files. Inspect both the graph and the actual output archive rather than relying solely on `runtimeClasspath`.

### Error 11. Trying to Exclude "Only Version 1.2"

Exclude rules do not perform version selection such as "skip 1.2 but allow 1.3". Use rich version constraints (`reject`) or resolution rules for version selection.

### Error 12. Test-Only Dependencies Masking Production Runtime Errors

Compare `runtimeClasspath` and `testRuntimeClasspath`. If tests obtain B from another test library while production lacks it, add tests running against a production-like runtime classpath.

## 17. Exercises with Answers

### Exercise 1. Writing a Narrow Rule

Given:

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4")
}
~~~

Remove only `commons-collections` through BeanUtils, keeping `commons-logging`.

**Answer:**

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }
}
~~~

### Exercise 2. Direct Dependency Remains Present

~~~kotlin
dependencies {
    implementation("commons-beanutils:commons-beanutils:1.9.4") {
        exclude(group = "commons-collections", module = "commons-collections")
    }

    implementation("commons-collections:commons-collections:3.2.2")
}
~~~

Does collections3 disappear?

**Answer:** No. The second direct dependency still brings it into the runtime graph.

### Exercise 3. Another Branch Pulls the Module In

Both A and B pull in X; only A has `exclude(X)`. Does X remain?

**Answer:** It may still remain via B. Run `dependencyInsight` to inspect actual paths; exclude on B only after verifying safety.

### Exercise 4. Is Disabling All Transitives Appropriate?

You want to drop only X, yet write:

~~~kotlin
implementation("org.example:parent:1.0") {
    isTransitive = false
}
~~~

**Answer:** Not equivalent. It drops every transitive dependency through parent, potentially removing needed Y/Z libraries. Exclude only X instead.

### Exercise 5. Choosing the Right Scope

To inspect which modules a Java application uses at runtime, do you pick `compileClasspath` or `runtimeClasspath`?

**Answer:** `runtimeClasspath`. Also check distribution/task classpaths if your packaging plugin differs from it.

### Exercise 6. Tracing a Module Command

To find where `commons-collections` enters at runtime:

~~~bash
gradle dependencyInsight --dependency commons-collections --configuration runtimeClasspath
~~~

**Answer:** That command is correct. Avoid `--single-path` initially when you need to see every branch.

### Exercise 7. Is Excluding a Whole Group Dangerous?

~~~kotlin
exclude(group = "org.apache.commons")
~~~

**Answer:** Yes. A broad rule can drop multiple artifacts from the group. Specify `module` when supported by evidence.

### Exercise 8. Why Did the Java Program Still Run After Excluding?

In section 7, the experiment printed `collections3=false` after excluding, yet `gradle run` succeeded. Does that prove BeanUtils never needs Commons Collections?

**Answer:** No. The program checked only **class file presence**, without calling all BeanUtils APIs. You must test the code paths your application actually uses.

### Exercise 9. Exclude vs. Version Conflict

Module X is needed, yet version 1.2 has a bug; you want version 1.5. Should you exclude X?

**Answer:** Not by default. Use proper constraints, versions, or platforms, and verify compatibility and the resolved graph.

### Exercise 10. Per-Dependency vs. Per-Configuration

Compare:

~~~kotlin
implementation("commons-beanutils:commons-beanutils:1.9.4") {
    exclude(group = "commons-collections", module = "commons-collections")
}
~~~

with:

~~~kotlin
configurations.named("runtimeClasspath") {
    exclude(group = "commons-collections", module = "commons-collections")
}
~~~

**Answer:** The first attaches the exclusion to a single dependency declaration; the second applies a rule across the runtime configuration and can affect multiple branches. The two scopes differ and are not mechanically interchangeable.

### Exercise 11. Runtime Failure

After excluding X, production throws `NoClassDefFoundError` for a class in X. What is the reasonable action?

**Answer:** Inspect the stacktrace, graph, and runtime; remove the exclusion if X is required or switch to a compatible alternative, and add an integration test covering the failing code path.

### Exercise 12. Re-evaluating After a Library Upgrade

Library A v2 no longer depends on X as v1 did; does the exclude X rule still help?

**Answer:** It may no longer be needed. Inspect the new metadata and graph, and remove obsolete rules once verified and tested. Do not keep exclusions indefinitely by default.

## 18. Cheat Sheet

| Goal | Syntax / Principle |
| --- | --- |
| Exclude one transitive module on branch A | `implementation("A") { exclude(group = "g", module = "x") }` |
| Exclude a module within one configuration | `configurations.named("runtimeClasspath") { exclude(group = "g", module = "x") }` |
| Disable all transitives via A | `isTransitive = false` — only when genuinely intended |
| View resolved graph | `gradle dependencies --configuration runtimeClasspath` |
| Trace module/version origin | `gradle dependencyInsight --dependency x --configuration runtimeClasspath` |
| One path excluded, another path still requests it | The module **may still appear** |
| X is needed, wrong version chosen | Constraints, BOM/platform, rich versions |
| X is needed in a rare code path | **Do not exclude** before verifying functionality |
| Tests pass yet production runtime differs | Check distributions and run smoke tests |
| Exclude an entire group | Avoid when only a single module should be excluded |
| Gradle dependency exclude | **Not** file filtering or task skipping |

**Conclusion:** A successful exclusion is not about making the dependency report as short as possible, but about producing a **correct, complete, and verified** classpath. Start from a real requirement, trace every path reaching the module, exclude only the exact group and module in the narrowest scope, compare graphs before and after, and test the code paths exercising the library. If the module is still needed yet the selected version is wrong, solve the **version** problem instead of excluding the module.

## Official Documentation

- [Gradle — How to Exclude Transitive Dependencies](https://docs.gradle.org/current/userguide/how_to_exclude_transitive_dependencies.html)
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html)
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Using Resolution Rules](https://docs.gradle.org/current/userguide/resolution_rules.html)
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html)
- [Gradle — ModuleDependency.exclude API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts/-module-dependency/exclude.html)
- [Gradle — Configuration.exclude API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts/-configuration/exclude.html)
