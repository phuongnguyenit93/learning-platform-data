# Organizing a Multi-Module System with Convention Plugins in Gradle

## 1. Context and Practice Objectives

When a Java system grows from one module to multiple modules, each module typically has its own `build.gradle.kts`. If you keep copying Java toolchain, encoding, JUnit, compiler flags, repositories, test reports, and quality checks into every file, **configuration drift** occurs: one module uses Java 17 while another quietly uses Java 21; one runs JUnit Platform while another does not; compiler warnings or dependency versions diverge.

Gradle solves this problem with **Convention Plugins**: packaging **shared conventions** into a clearly named plugin, and letting each module **explicitly apply** it. This is an important part of build architecture in multi-module systems, distinct from merely declaring `include(":a", ":b")` or moving snippets into a shared script.

After this lesson, you can:

1. Distinguish **root project**, **subproject**, **included build**, **buildSrc**, **convention plugin**, **binary plugin**, and **project dependency**.
2. Design separate convention plugins for Java common, Java library, and Java application.
3. Create an included build `build-logic` containing **precompiled Kotlin DSL script plugins** whose plugin IDs are derived from filenames.
4. Organize a Java 17 project with three modules `:catalog`, `:checkout`, and `:app`; each module having clear responsibilities and dependency boundaries.
5. Configure JVM/toolchain/test settings once without copying them into every module.
6. Run the Gradle Wrapper, compile, and run Java directly with deterministic stdout.
7. Distinguish `api` from `implementation`, the build dependency graph, and the task graph.
8. Understand why Gradle recommends convention plugins over cross-configuring via `subprojects { }`/`allprojects { }`.
9. Handle cases where the version catalog and plugin resolution live in **two independent builds**.
10. Evaluate test coverage, dependency resolution, caching, CI, and security risks of build logic.

**Scope:** Gradle 9.x/Kotlin DSL and Java 17+ (the example does not use Android/Kotlin application plugins). The code snippets below clearly distinguish between the **complete runnable project** and **extension samples solely for explaining APIs**. If using a different Gradle version, check the Compatibility Matrix and API docs matching the project's Wrapper.

## 2. Visualizing the Structure Before Writing Code

We want an application that processes transactions for a hypothetical bookstore:

~~~text
:catalog  ---provides---> Catalog.title(sku)
    |
    v
:checkout ---uses-------> Catalog.title(sku)
    |
    v
:app ------uses---------> CheckoutService.receipt(...)
~~~

The **build-time dependency** direction is:

~~~text
:app  --implementation--> :checkout
:checkout --implementation--> :catalog
:catalog --no project dependencies-->
~~~

Additionally, all three modules need shared conventions:

~~~text
                          Included build: build-logic
                  ┌───────────────────────────────────────┐
                  │ org.example.java-common               │
                  │   JDK 17, UTF-8, --release 17, JUnit  │
                  │                                       │
                  │ org.example.java-library              │
                  │   java-library + java-common          │
                  │                                       │
                  │ org.example.java-application          │
                  │   application + java-common           │
                  └───────────────────────────────────────┘
                     |                  |              |
                     v                  v              v
                 :catalog           :checkout         :app
                  library            library       application
~~~

**Note on arrows:** a **module dependency** relationship is `project(":...")` and determines the compile/runtime classpath. A **plugin application** relationship is `id("org.example....")` and determines how Gradle tasks are configured. These two mechanisms are independent; applying the same convention plugin **does not automatically make modules depend on one another**.

## 3. Terms You Must Understand Correctly

| Term | Meaning | Role in the example |
| --- | --- | --- |
| Root build/project | Main build, containing `settings.gradle.kts` at root | `bookstore-multi` |
| Subproject/module | Project declared by root via `include(...)` | `:catalog`, `:checkout`, `:app` |
| Included build | **Another Gradle build** composed/included | `build-logic` |
| `buildSrc` | Special build automatically discovered by Gradle to hold build logic | Small-scale alternative |
| Convention plugin | Plugin encapsulating defaults and policies for module types | `org.example.java-common` |
| Precompiled script plugin | A `*.gradle.kts` script compiled into a plugin | Three scripts in `build-logic/src/main/kotlin` |
| Binary plugin | Plugin implemented via `Plugin<Project>` in Java/Kotlin | Option when logic becomes complex |
| Core plugin | Built-in plugin from the Gradle distribution | `java`, `java-library`, `application` |
| Plugin ID | Name used to apply a plugin in `plugins { }` | `org.example.java-library` |
| Project dependency | Relationship relying on another module's artifact | `implementation(project(":catalog"))` |
| Task dependency | Task requiring another task's output/result | `compileJava` depends on producer compile/runtime classpath |
| Version catalog | Centralized dependency/plugin names and versions for a build | `gradle/libs.versions.toml` if used |
| Toolchain | JDK used for compilation/testing/tools | Java 17 |
| Gradle Daemon JVM | JVM executing the Gradle build engine | Java 17+ per Gradle 9.x matrix |

**Do not call `build-logic` a subproject of root just because its folder sits under root.** `includeBuild("build-logic")` creates a composite relationship with **an independent build** that has its own settings, repositories, and plugin classpath. In contrast, `include(":catalog")` creates a subproject within the same build.

## 4. What a Convention Plugin Is, and Is Not

A Convention Plugin is a plugin whose primary responsibility is to **apply existing plugins and establish build conventions**. It can:

- Apply `java`/`java-library`/`application` or approved quality plugins.
- Select Java toolchain, compiler encoding, and target Java release.
- Configure `Test` to use JUnit Platform and set heap limits.
- Declare genuinely shared dependencies or constraints.
- Register tasks/reports via lazy APIs when needed.
- Configure test suites, lint/checkstyle/formatting, and packaging/publishing appropriate to the module role.
- Enforce rules from a shared place instead of requiring each module to copy them.

It **does not automatically**:

- Create project dependencies between modules.
- Make every module a Java application.
- Make all subprojects share one output directory.
- Turn a project into an independent microservice/deployment.
- Guarantee faster CI across every workload.
- Eliminate the risk that plugin code executes with the Gradle process's permissions.
- Forcefully override every module choice if you design the plugin as a customizable convention.

**Important difference:** When `:catalog` applies `org.example.java-library`, the module receives JDK 17/JUnit defaults and Java library tasks. Yet `:checkout` still has to declare `implementation(project(":catalog"))`; a convention plugin cannot guess that business dependency.

## 5. Three Ways to Share Build Logic and When to Use Each

| Approach | Description | Trade-offs |
| --- | --- | --- |
| Copy configuration in each module | Easy to start, no plugin needed | Quick drift, duplication, mass edits |
| `subprojects { }`/`allprojects { }` | Root cross-configures every module | Hidden coupling, config order issues, hinders isolated/parallel configuration |
| `buildSrc` | Auto-discovered special folder containing plugins/classes | Simple when learning, but changes can cause broad invalidation and special classloader behavior |
| **Included `build-logic`** | Independent composite build, convention plugins | More initial setup, clear isolation/scalability |
| Published binary plugin | Plugin in artifact repo, versioned | Great across multiple repositories, requires publishing/version compatibility management |

Gradle 9.9 Best Practices recommend **included build `build-logic`** for shared build logic in multi-project builds because it isolates configuration, reduces coupling, and can reduce invalidations compared to `buildSrc`. `buildSrc` remains reasonable for quick experiments or small repositories; it is not a “forbidden” approach.

**Choose by scale:** two modules with a single setting line may not need many plugin classes; whereas 20–100 modules sharing JDK/tests/publishing policies benefit clearly. Do not create a convention plugin just to hold one value that is not truly a convention.

## 6. Why `subprojects { }`/`allprojects { }` Is Often the Wrong Step

A common anti-pattern:

~~~kotlin
// Root build.gradle.kts: NOT RECOMMENDED EXAMPLE
subprojects {
    apply(plugin = "java")

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

Problems:

1. Every module receives **hidden** logic from root, even if the module's `build.gradle.kts` does not state it.
2. It may force non-Java modules to receive the Java plugin.
3. Cross-configuring `Project` objects risks coupling the configuration phase.
4. Centralized logic in root turns into a “god build script”.
5. Testing plugins independently, reusable policies, and plugin ownership become harder.
6. When you need Java library modules distinct from applications, many `if (name == "...")`/`afterEvaluate` branches and ordering dependencies appear.
7. Gradle Isolated Projects/Configuration Cache impose stricter rules against accessing cross-project state.

Alternative inside a subproject:

~~~kotlin
plugins {
    id("org.example.java-library")
}
~~~

Just looking at the file tells you the module is a Java library and which conventions it receives. Root only declares topology and truly needed aggregate workflows. **A Convention Plugin is explicit opt-in**, making misclassified modules easy to spot in code review.

## 7. Designing Responsibilities Before Writing Conventions

In the demo, split into three plugins:

**`org.example.java-common`**: used for all Java modules; applies `java`, Java 17 toolchain, UTF-8/`--release 17` compilation, JUnit Jupiter, test launcher, and Test configuration. It **does not** choose library or application and contains no module-specific dependencies.

**`org.example.java-library`**: applies `java-library` and common; intended for `:catalog` and `:checkout`. Each module still declares `api`/`implementation` matching its public API.

**`org.example.java-application`**: applies `application` and common; intended for `:app`. The module specifies its own `mainClass` and module dependencies.

Why not have a single `org.example.everything` plugin? Because if a plugin always applies `application` to every module, it creates unnecessary tasks/distributions and mixes library and executable concerns. Splitting by **module type and responsibility** is more useful than splitting by team name.

### 7.1. Composition over inheritance

The library and application plugins **apply** the common plugin. This is *plugin composition*, not Kotlin class inheritance. There is no requirement for one Gradle plugin to extend another; simply use `plugins { id("...") }` and public Gradle plugin APIs.

### 7.2. Default convention vs enforced policy

- **Convention/default:** “Java modules normally use toolchain 17; controlled overrides are allowed when a module has different requirements.”
- **Policy/enforcement:** “All artifacts must target Java 17, no other target allowed.”

These two models have different levels of strictness. The demo sets `options.release.set(17)` explicitly for consistent results. An organization with multiple product compatibility levels can expose `JavaLanguageVersion` via a typed extension so each module may select a valid value. Do not use reflection or late state mutation via `afterEvaluate` when Providers/Property APIs exist.

## 8. Complete Project: Java 17, Kotlin DSL, Three Modules

Folder layout:

~~~text
bookstore-multi/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       ├── org.example.java-common.gradle.kts
│       ├── org.example.java-library.gradle.kts
│       └── org.example.java-application.gradle.kts
├── catalog/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/catalog/Catalog.java
│       └── test/java/demo/catalog/CatalogTest.java
├── checkout/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/checkout/CheckoutService.java
│       └── test/java/demo/checkout/CheckoutServiceTest.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
~~~

**Environment requirements:** JDK 17 discoverable as a toolchain; an official Gradle Wrapper compatible with the JDK in use (e.g., Gradle 9.x with JVM 17+); repository/mirror access to download JUnit when running tests. The Java application has **no** runtime dependencies beyond the JDK and internal modules.

**Wrapper:** the file list above illustrates the standard layout; you must use a real Wrapper generated and verified according to Gradle docs. Do not treat placeholder text as `gradle-wrapper.jar`. If the repo lacks a Wrapper, use a trusted Gradle installation to run `gradle wrapper`, commit the scripts/JAR/properties, and use `./gradlew` consistently.

## 9. Root `settings.gradle.kts`: Declaring Topology and Plugin Resolution

Complete content:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    // Make plugin IDs from the included build available
    // to plugins {} in subproject build scripts.
    includeBuild("build-logic")

    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "bookstore-multi"

include(":catalog", ":checkout", ":app")
~~~

Explanation:

- `include(":catalog", ...)` creates three subprojects belonging to the root build, with project paths `:catalog`, `:checkout`, `:app`.
- `pluginManagement.includeBuild("build-logic")` lets Gradle find **plugin implementations** provided by the included build when encountering `plugins { id("org.example.java-library") }`.
- The Plugin Management repository serves external plugin IDs that need resolution per policy; core plugins like `java-library` are built into Gradle.
- `dependencyResolutionManagement.repositories` applies to Java library/test dependencies of the **main build**; project files do not declare separate repositories.
- `FAIL_ON_PROJECT_REPOS` prevents project-level dependency repositories from being added against policy.
- `build-logic` has its own settings and **does not automatically inherit the main build's repositories**.

**Note on distinguishing two common configurations:** To make plugins usable in subprojects' `plugins { }`, placing `includeBuild("build-logic")` inside `pluginManagement` is direct and explicit. For composite builds used to **normally substitute project dependencies**, `includeBuild` placed in root settings outside `pluginManagement` serves a different role. Do not swap them arbitrarily and conclude Gradle “cannot find the plugin”.

### 9.1. Why is `settings` different from `build.gradle.kts`?

`settings.gradle.kts` defines project topology and early resolution steps. `build.gradle.kts` configures projects/plugins/tasks/dependencies. If you put module `include(":catalog")` inside a module's build file, Gradle does not recognize it as a settings-level declaration. Clear separation of responsibilities keeps root thin and easy to audit.

### 9.2. Repository policy is not a build code sandbox

`FAIL_ON_PROJECT_REPOS` keeps builds consistent, but if an untrusted PR can modify `settings` itself, it can alter the rule. CI needs independent permissions/network/secrets isolation; the build script is not the sole place protecting the supply chain.

## 10. Root `build.gradle.kts`: Aggregate Workflows Only

Example content:

~~~kotlin
plugins {
    base
}

tasks.register("allChecks") {
    group = "verification"
    description = "Run checks in all Java modules"
    dependsOn(
        ":catalog:check",
        ":checkout:check",
        ":app:check"
    )
}
~~~

Root does not apply `java`/`application` because it contains no Java source. It only defines an aggregate task helping developers run:

~~~bash
./gradlew allChecks
~~~

`dependsOn` on task paths is an easy-to-understand way to aggregate lifecycle checks in the demo. It does not require subprojects to be configured via `subprojects { }` and creates no module dependency. For large projects, test suites/report aggregation plugins can provide centralized reports; do not force the root project to compile Java when root has no code.

**Do not confuse “an aggregate task depending on three check tasks” with “the app module depending on two library modules”.** The two relationships serve different purposes.

## 11. `build-logic/settings.gradle.kts`: Included Build Has Its Own Settings

Complete content:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "build-logic"
~~~

Do not add `include(":catalog")` here. This is the settings file for the build **containing plugin implementations**, not the application modules.

In an organization with internal mirrors, use approved mirrors rather than public URLs in each build. The key point is that the main build and the included build **do not automatically share settings/repositories/version catalogs**, even though the directories live in the same repository.

### 11.1. No need for a subproject per convention in the demo

At small scale, an included build with one plugin project as in the example is enough. When `build-logic` grows, you can split into `build-logic:java-conventions`, `build-logic:quality-conventions`, or `build-logic:publishing-conventions` to reduce invalidation/classpath footprint. That is an architectural refinement once needed, not a prerequisite for creating your first precompiled script plugin.

## 12. `build-logic/build.gradle.kts`: Enabling Precompiled Script Compilation

Complete content:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
~~~

Explanation:

- The `kotlin-dsl` plugin sets up the Kotlin DSL build logic environment, compiling `*.gradle.kts` in `src/main/kotlin` into Gradle plugin classes.
- Precompiled scripts in the source set become plugin implementations whose IDs derive from their filenames (and package declaration if present).
- `gradlePluginPortal()` resolves the required Gradle Kotlin DSL/plugin dependencies. It can be replaced by an enterprise mirror per policy.
- No need to manually write a `Plugin<Project>` class and `gradlePlugin { plugins { ... } }` for ordinary precompiled scripts.

**Do not put `kotlin-dsl` into every Java subproject**. It is for **building plugin implementations in `build-logic`**, not for compiling `Catalog.java` or `Main.java`.

### 12.1. Role of the file name

Three files:

~~~text
org.example.java-common.gradle.kts
org.example.java-library.gradle.kts
org.example.java-application.gradle.kts
~~~

produce three corresponding plugin IDs (without a package declaration):

~~~text
org.example.java-common
org.example.java-library
org.example.java-application
~~~

Do not name the plugin file `org.example.java-common.gradle.kts.txt` or place it outside `src/main/kotlin`. If you add a package declaration or change the path under a different convention, the plugin ID can change: verify against official rules. **A Plugin ID is not a Kotlin class name** in this implementation approach.

## 13. Convention 1: `org.example.java-common.gradle.kts`

Create **`build-logic/src/main/kotlin/org.example.java-common.gradle.kts`**:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxHeapSize = "512m"
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}
~~~

This is a **project-scoped precompiled script plugin**, not a file for `settings.gradle.kts`. Whichever project applies it receives the Java plugin/toolchain/Test conventions.

### 13.1. Explaining each block

**`plugins { java }`:** adds Java lifecycle tasks/configurations/source sets. Library/application modules can apply specialized plugins on top; applying core plugins multiple times to the same project does not create duplicate `JavaCompile` tasks.

**`java.toolchain.languageVersion.set(17)`:** requests JDK 17 for compatible compilation/test tooling. This is **not** a flag setting the JVM running the Gradle Daemon. With Gradle 9.x, the JVM running Gradle has its own runtime requirements.

**`JavaCompile.options.release.set(17)`:** instructs `javac` to target Java 17 language/APIs/bytecode. Prevents accidentally emitting Java 21 bytecode on a developer's machine just because they have a newer JDK installed.

**`options.encoding = "UTF-8"`:** standardizes Java source decoding. When source contains Vietnamese or emoji, encoding becomes even more important; application output also depends on console encoding when printing Unicode characters.

**`tasks.withType<JavaCompile>().configureEach`:** lazily configures all `JavaCompile` tasks belonging to the project, including tasks registered later by other plugins. Do not use `afterEvaluate` just to wait for the Java plugin.

**`tasks.withType<Test>().configureEach`:** selects JUnit Platform and limits heap for `Test` tasks. `512m` is a **sample value**, not a guarantee that every runner has enough RAM. In CI with multiple Test JVMs/Gradle workers, balance accordingly.

**`testImplementation`:** JUnit Jupiter is placed on the test compile/runtime classpath, not leaked into the library's public API.

**`testRuntimeOnly`:** JUnit Platform Launcher may be needed on the runtime classpath depending on the Gradle/JUnit version. Pinned to 1.11.4 for the demo, matching the JUnit 5.11.4 sample.

### 13.2. Should a convention contain a fixed JUnit version?

In the demo, yes, so modules run without an additional version catalog. In a production monorepo, dependency versions should be managed by policy: version catalog, platform/BOM, or constraints. **Convention plugins and version catalogs are not opposites**: one manages **build behavior**, while the other manages **coordinates/versions**. Later sections explain the boundary between the root build and an included build when using a catalog.

### 13.3. Why not enable `maxParallelForks` equal to core count by default?

The demo does not need parallel test forks. If you apply `maxParallelForks = availableProcessors()` across all modules, RAM can be exhausted when multiple `Test` tasks run concurrently. Test concurrency tuning must be based on runner budget and test isolation, not a processor-count formula hardcoded into a shared convention.

## 14. Convention 2: `org.example.java-library.gradle.kts`

Create **`build-logic/src/main/kotlin/org.example.java-library.gradle.kts`**:

~~~kotlin
plugins {
    `java-library`
    id("org.example.java-common")
}
~~~

Why is even such a small plugin useful?

- It creates a **clear module type**: Java library, not application.
- `java-library` provides two dependency buckets with distinct semantics: `api` and `implementation`.
- `org.example.java-common` brings toolchain, compiler, and JUnit conventions.
- Someday when you need library-specific Checkstyle, Javadoc, sources JAR, or publishing, you add it in **one place** instead of editing many modules.
- Each module still owns its own dependency coordinates; not every library is forced to depend on the same business module.

**It is not strictly necessary to add `java` separately** in this file because `java-library` already applies the Java plugin, though having the common plugin apply `java` is safe. Gradle plugin application is idempotent within a project context.

### 14.1. `api` vs `implementation`

When Java library B uses library A:

~~~kotlin
dependencies {
    implementation(project(":catalog"))
}
~~~

If `B` uses classes from `catalog` only in its **implementation**, without exposing `Catalog` types in B's public signatures, then `implementation` is appropriate. If B's public API has a parameter or return type of `demo.catalog.Catalog` or another type from A, consumers may need A on their compile classpath, so `api(project(":catalog"))` is appropriate.

Choose the scope based on **public API exposure**, not on “which module is more important”. The right scope enables compile avoidance and prevents leaking transitive dependencies.

## 15. Convention 3: `org.example.java-application.gradle.kts`

Create **`build-logic/src/main/kotlin/org.example.java-application.gradle.kts`**:

~~~kotlin
plugins {
    application
    id("org.example.java-common")
}
~~~

`application` adds `run`, distribution/start scripts, and `application.mainClass` configuration. Only modules with an entry point need it. Do not apply this convention to `:catalog` or `:checkout` just because they contain Java code.

**Separation of concerns:** the convention decides “this is a Java app with shared build standards”; each app module decides “what my main class is” and “which library modules I depend on”.

### 15.1. Can a default main class be placed in the convention?

Yes, if a repository truly shares a convention (e.g., every app uses the same bootstrap class). However, if each module has a different entry point, hardcoding `mainClass` in a shared convention is wrong. Let the app configure it directly or design a typed extension if a customizable convention is needed.

## 16. `catalog/build.gradle.kts`: Apply the Library Convention

Complete content:

~~~kotlin
plugins {
    id("org.example.java-library")
}
~~~

No need to write `java { toolchain ... }`, `tasks.test { useJUnitPlatform() }`, or repositories here because they are already in the right place. Module `:catalog` has no internal module dependencies.

**An architectural benefit:** looking at the small file immediately tells you the module uses the library convention and has no extra dependencies; you do not have to hunt through root `subprojects` to see where JUnit/version/encoding came from.

## 17. `:catalog` Java Sources and Unit Test

### 17.1. `catalog/src/main/java/demo/catalog/Catalog.java`

~~~java
package demo.catalog;

public final class Catalog {
    private Catalog() {
    }

    public static String title(String sku) {
        return switch (sku) {
            case "BK-101" -> "Java Handbook";
            case "BK-202" -> "Gradle Notes";
            default -> "Unknown";
        };
    }
}
~~~

`switch` expressions work on Java 17. Java source does not import Gradle/JUnit, since application code and build logic are separate concerns.

### 17.2. `catalog/src/test/java/demo/catalog/CatalogTest.java`

~~~java
package demo.catalog;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CatalogTest {
    @Test
    void resolvesKnownBook() {
        assertEquals("Java Handbook", Catalog.title("BK-101"));
    }

    @Test
    void returnsUnknownForOtherSku() {
        assertEquals("Unknown", Catalog.title("OTHER"));
    }
}
~~~

You do not have to declare JUnit in `catalog/build.gradle.kts`: the `org.example.java-common` plugin already added `testImplementation`, `testRuntimeOnly`, and `useJUnitPlatform()`. If you forget to apply the convention, JUnit source will fail to compile — a clear signal that the module has not received the conventions.

### 17.3. How many unit test cases?

Two tests verify mapped and unmapped inputs. Production code may need case sensitivity, null/empty validation, database metadata lookup, and localization. This demo is enough to prove the test framework is shared via the convention, not a complete domain model.

## 18. `checkout/build.gradle.kts`: Declaring Business Dependencies

Complete content:

~~~kotlin
plugins {
    id("org.example.java-library")
}

dependencies {
    implementation(project(":catalog"))
}
~~~

`:checkout` is a Java library and calls `Catalog.title(sku)` inside a method taking a SKU. Because public `CheckoutService.receipt` returns `String` and only accepts `String, int`, its public API does not expose the `Catalog` type, so `implementation(project(":catalog"))` is chosen.

When consumer `:app` compiles, it needs public classes in `:checkout`, and Gradle handles putting sufficient internal implementation dependencies onto the runtime classpath to run. Do not hardcode relative JAR paths like `../catalog/build/libs/catalog.jar`; doing so loses accurate task dependencies and provenance.

### 18.1. A dependency is not ad-hoc task ordering

Declaring a project dependency tells Gradle resolution to select the right artifact producers (compile/runtime variants) and establish proper implicit task relationships. You do not need to write `tasks.compileJava.dependsOn(":catalog:jar")` just to fix the classpath in a standard Java application.

## 19. `:checkout` Java Sources and Unit Tests

### 19.1. `checkout/src/main/java/demo/checkout/CheckoutService.java`

~~~java
package demo.checkout;

import demo.catalog.Catalog;

public final class CheckoutService {
    private CheckoutService() {
    }

    public static String receipt(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        return "Receipt: "
            + Catalog.title(sku)
            + " x"
            + quantity;
    }
}
~~~

**Key point about module boundaries:** `CheckoutService` calls `Catalog` in its implementation, but the public signature does not use the `Catalog` type. Module `:app` will call `CheckoutService.receipt` without importing `demo.catalog.Catalog`.

### 19.2. `checkout/src/test/java/demo/checkout/CheckoutServiceTest.java`

~~~java
package demo.checkout;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceTest {
    @Test
    void createsReceiptForKnownBook() {
        assertEquals(
            "Receipt: Gradle Notes x3",
            CheckoutService.receipt("BK-202", 3)
        );
    }

    @Test
    void createsReceiptForUnknownSku() {
        assertEquals(
            "Receipt: Unknown x1",
            CheckoutService.receipt("UNKNOWN", 1)
        );
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> CheckoutService.receipt("BK-101", 0)
        );
    }
}
~~~

Both modules `:catalog` and `:checkout` share the same Java/JUnit convention even though their build files have different responsibilities. This is a verifiable benefit of shared build logic. If you want to change JUnit policy, update the common convention and re-run tests across both modules.

## 20. `app/build.gradle.kts`: Only `mainClass` and Dependency

Complete content:

~~~kotlin
plugins {
    id("org.example.java-application")
}

dependencies {
    implementation(project(":checkout"))
}

application {
    mainClass.set("demo.app.Main")
    applicationName = "bookstore"
}
~~~

**Intentionally separating two types of configuration:**

- `id("org.example.java-application")`: module type and shared Java/test standards.
- `implementation(project(":checkout"))`: specific business dependency.
- `mainClass.set(...)`: app-specific entry point.
- `applicationName`: application distribution/start script name; module-specific, no need to put in the common convention.

A Gradle project that is a Java Application **does not need** to also declare `java-library`. `application` already applies the Java plugin; library/app conventions should simply match the module type.

## 21. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.checkout.CheckoutService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String sku = args.length > 0 ? args[0] : "BK-101";
        int quantity = args.length > 1
            ? Integer.parseInt(args[1])
            : 2;

        System.out.println(
            CheckoutService.receipt(sku, quantity)
        );
    }
}
~~~

Java Main uses **only** `CheckoutService`. Module `:app` does not import `Catalog`. This illustrates the compile boundary when `:checkout` uses `implementation(project(":catalog"))`.

`System.exit(0)` is not used because the demo application has no server lifecycle. `Integer.parseInt` throws `NumberFormatException` if the quantity argument is non-numeric; that is standard Java behavior. Production code can add validation/a CLI library, though it is not needed to demonstrate convention plugins.

## 22. Running from the Gradle Wrapper and Exact Results

On Linux/macOS from root `bookstore-multi`:

~~~bash
./gradlew :app:run --quiet
~~~

Exact stdout produced by Java Main:

~~~text
Receipt: Java Handbook x2
~~~

Passing SKU and quantity:

~~~bash
./gradlew :app:run --args="BK-202 3" --quiet
~~~

Java Main stdout:

~~~text
Receipt: Gradle Notes x3
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:run --args="BK-202 3" --quiet
~~~

The corresponding stdout from Java code remains the same. There may be Gradle/Java warnings on stderr depending on machine, toolchain resolution, and repository network; **do not treat those two lines as the entire Gradle console log**.

**Test suite:**

~~~bash
./gradlew :catalog:test :checkout:test
./gradlew allChecks
./gradlew build
~~~

The Test tasks have 2 tests in `:catalog` and 3 tests in `:checkout`; `:app` may show `NO-SOURCE` for tests if no tests have been created there yet. Gradle does not necessarily print “5 tests passed” to the console in every version; check the XML/HTML reports to verify test counts.

### 22.1. The first run does more work

On the first run, Gradle may compile `build-logic` Kotlin scripts, resolve JUnit dependencies, compile Java sources, and run tests. On subsequent runs, many tasks may be `UP-TO-DATE` or `FROM-CACHE` if configuration/caches allow. Do not mistake `build-logic` appearing in the task log for a new application module.

## 23. Running Java 17 with `javac`/`java` to Check the App Independently

To verify the Java source **without relying on Gradle**, compile the modules in dependency order. From the project root:

Linux/macOS:

~~~bash
mkdir -p out/catalog out/checkout out/app

javac --release 17 -encoding UTF-8 \
    -d out/catalog \
    catalog/src/main/java/demo/catalog/Catalog.java

javac --release 17 -encoding UTF-8 \
    -cp out/catalog \
    -d out/checkout \
    checkout/src/main/java/demo/checkout/CheckoutService.java

javac --release 17 -encoding UTF-8 \
    -cp "out/catalog:out/checkout" \
    -d out/app \
    app/src/main/java/demo/app/Main.java

java -cp "out/catalog:out/checkout:out/app" \
    demo.app.Main BK-202 3
~~~

**Exact stdout:**

~~~text
Receipt: Gradle Notes x3
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\catalog,out\checkout,out\app | Out-Null

javac --release 17 -encoding UTF-8 -d out\catalog catalog\src\main\java\demo\catalog\Catalog.java

javac --release 17 -encoding UTF-8 -cp out\catalog -d out\checkout checkout\src\main\java\demo\checkout\CheckoutService.java

javac --release 17 -encoding UTF-8 -cp "out\catalog;out\checkout" -d out\app app\src\main\java\demo\app\Main.java

java -cp "out\catalog;out\checkout;out\app" demo.app.Main BK-202 3
~~~

**Java Main stdout is still:**

~~~text
Receipt: Gradle Notes x3
~~~

Platform difference: `:` is the classpath separator on Linux/macOS, `;` is the separator on Windows. Each `javac` command receives the proper producer modules on its classpath. JUnit is not needed when compiling main sources only, but JUnit/Gradle dependencies are needed when compiling/running test sources.

**Verification limit:** `javac/java` does not compile `build-logic`, does not prove the Kotlin DSL convention scripts are valid, and does not run the Gradle task graph. It is only a baseline separating Java logic errors from build system errors.

## 24. Why Can the Main Build Find an Unpublished Plugin?

`build-logic` is an **included plugin build** registered in `pluginManagement.includeBuild`. Gradle uses the plugin markers/implementations produced by the included build to resolve plugin IDs in root/subprojects. Therefore, there is no need to publish `org.example.java-library` to the Plugin Portal or Maven Local for the demo.

Overview of the process:

~~~text
Root settings.gradle.kts
      |
      +--> pluginManagement.includeBuild("build-logic")
      |           |
      |           +--> build-logic builds plugin classes/markers
      |           |
      |           +--> exposes org.example.java-common
      |           +--> exposes org.example.java-library
      |           +--> exposes org.example.java-application
      |
      +--> include(":catalog", ":checkout", ":app")
                      |
                      v
              Each module plugins { id(...) }
                      |
                      v
                Gradle applies conventions
~~~

The key point is not “Gradle scans every `*.gradle.kts` file under root”. Only when `build-logic` has a proper plugin build setup and is included in the right plugin resolution scope do those scripts become applicable plugin implementations.

### 24.1. No `version` needed for a local convention plugin

A subproject uses:

~~~kotlin
plugins {
    id("org.example.java-library")
}
~~~

without needing `version "1.0.0"` in the example because the plugin implementation comes from an included build pinned to the same repo/commit. When an organization **publishes** a binary convention plugin to Maven/Plugin Portal for reuse across repositories, separate plugin artifact versioning and dependency compatibility governance are required.

## 25. Plugin API, Plugin Marker, and Plugin Implementation

A precompiled plugin must have two clear things:

- **Plugin ID**: the name modules use in `plugins { id(...) }`.
- **Plugin implementation**: the Gradle class/JAR built from the script and dependencies in `build-logic`.

When adding an external plugin such as Spotless or Kotlin JVM **inside** a convention plugin, an extra classpath boundary applies:

1. The plugin implementation dependency must be on the **build-logic plugin build classpath**.
2. The precompiled script plugin applies the external plugin via `id("plugin.id")` without a version in the precompiled script's `plugins` block.
3. The version is determined by the dependency in `build-logic/build.gradle.kts`.
4. The repository resolving that dependency belongs to the included build, not automatically inherited from the main build.

**Do not use**:

~~~kotlin
// Inside a precompiled script plugin: NOT RECOMMENDED
plugins {
    id("com.example.external") version "1.2.3"
}
~~~

Because per Gradle precompiled script plugin docs, `version "..."` and `apply false` are not supported inside a precompiled script's `plugins` block. You must add the plugin artifact to `implementation` of the plugin build, then apply without a version. The example above uses a hypothetical plugin ID to illustrate structure, not a runnable dependency of the demo.

### 25.1. Do not accidentally turn the common plugin into an “everything plugin classpath”

If you add 20 third-party plugins into one shared convention plugin, every module using it may pay unnecessary footprint/resolution/compatibility costs. Split `java-common`, `quality`, and `publishing` by responsibility. Only modules needing static analysis opt in; release/publishing secrets must never exist in every local build.

## 26. Version Catalog in the Main Build Is Not Automatically Available in `build-logic`

A very common pitfall: the main build automatically loads a catalog from `gradle/libs.versions.toml`, but `build-logic` is an **included build with its own settings**. It does not automatically inherit generated catalog accessors from root.

For example, when the main build has:

~~~text
gradle/libs.versions.toml
~~~

And content **illustrating dependency management only, not a file to add to the demo in sections 8–23**:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

In a main subproject, `libs.junit.jupiter` can be used via Gradle catalog accessors if the build is configured properly. However, in `build-logic`, calling `libs` from the included build without importing the catalog may fail with an unresolved reference or missing named catalog.

### 26.1. Explicitly importing the catalog in `build-logic` settings (optional)

Add to **`build-logic/settings.gradle.kts`** when a shared catalog is genuinely needed:

~~~kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
~~~

This is a **conditional addition**, not needed for the main runnable demo. If `dependencyResolutionManagement` already exists in the included build, merge into that block rather than creating multiple conflicting blocks. The relative path here is from `build-logic` to the root catalog.

**Note:** `from()` can only be called once per catalog; you cannot merge two TOMLs into the same catalog with two `from` calls. An included build may want its own catalog if build-logic dependencies differ significantly from application dependencies.

### 26.2. Version catalogs have limitations in precompiled scripts

Do not assume you can use:

~~~kotlin
// This is an ANTI-PATTERN in precompiled plugins { }:
plugins {
    alias(libs.plugins.someExternalPlugin)
}
~~~

Type-safe catalog accessors inside the `plugins` block of precompiled script plugins **are not usable the same way as in regular project build scripts**. For an external plugin, add the plugin implementation coordinates to `build-logic` dependencies and use `id("...")` without a version, or use appropriate typed/binary plugin patterns.

### 26.3. A catalog does not solve project dependency architecture

A catalog manages dependency coordinates/versions; it does not replace `implementation(project(":catalog"))`. Do not publish internal modules of the same root multi-project build to Maven just so the version catalog can “see” them; project dependencies let Gradle detect task producers/variants and recompile accurately. Only consider published dependency coordinates for independently released modules.

## 27. Repository Sources for the Two Builds Must Be Distinguished

Main root settings declared `mavenCentral()`. Yet `build-logic/build.gradle.kts` has its own `repositories { gradlePluginPortal() }`.

This is **proper design** because the two builds have independent classpaths:

| Build | What does it use the repository to resolve? | Configuration in demo |
| --- | --- | --- |
| Main build | JUnit Jupiter/Launcher for Java tests | `dependencyResolutionManagement.repositories { mavenCentral() }` |
| Included `build-logic` | Gradle Kotlin DSL plugin/build logic compilation | `build-logic/build.gradle.kts { repositories { gradlePluginPortal() } }` |
| Main plugin resolution | Plugin IDs in subprojects | `pluginManagement.includeBuild("build-logic")` |
| `build-logic` plugin resolution | `kotlin-dsl` and plugin build prerequisites | `build-logic/settings.gradle.kts` |
| Internal artifact repo | Only needed for private dependencies | Not used in demo |

If an organization has repository mirror/credential policies, configure settings/repos properly for **both builds**. Losing network access in `build-logic` can fail the build before root tests are even selected; do not blame JUnit if the plugin build has not compiled yet.

### 27.1. Does `FAIL_ON_PROJECT_REPOS` cover `build-logic`?

That is a repository policy of the **main build settings**. Since `build-logic` is an included build, it has its own settings/repository policy. Do not assume `FAIL_ON_PROJECT_REPOS` at root automatically blocks every repository inside the included build. To enforce organization-wide consistency, configure policies in all relevant builds or through trusted enterprise infrastructure.

## 28. `api` vs `implementation` and Compile Avoidance

In `:checkout`:

~~~kotlin
dependencies {
    implementation(project(":catalog"))
}
~~~

Why not use `api(project(":catalog"))`? Because public `CheckoutService.receipt(String, int): String` exposes no types from `catalog`. Because the Java Library plugin separates API from implementation, Gradle can avoid downstream recompilation when implementation changes do not alter the public ABI.

If a public method later becomes:

~~~java
// Illustrating API exposure, NOT a runnable modification
public static demo.catalog.BookDetails receiptDetails(String sku);
~~~

then `BookDetails` is part of the public method signature. If you truly use that type, declare the appropriate dependency scope (usually `api(project(":catalog"))`). Do not switch `implementation` to `api` merely because another module “needs to see every class” — that increases coupling and bloats compile classpaths.

### 28.1. Gradle does not automatically split source code into module boundaries

A Java file in `checkout/src/main/java` cannot compile directly against `Catalog` without a project dependency. The convention plugin sets JDK/test defaults, but does not scan Java imports to infer dependencies. This is a feature: module dependencies must be declared intentionally.

## 29. Sharing Test and Report Conventions Without Increasing Flaky Tests

The common plugin currently configures:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxHeapSize = "512m"
}
~~~

This standardizes the test engine and heap. However, it **does not** guarantee that tests are isolated when run in parallel. If multiple modules share a database, fixed ports, or shared temp files, enabling `--parallel` can cause race conditions.

Recommendations:
- Unit tests should avoid shared external state unless necessary.
- Use unique temp directories/ports/fixtures for integration tests.
- Separate an `integrationTest` suite and limit concurrency matching available resources.
- Do not increase `maxParallelForks` in the convention without measuring CI RAM/CPU.
- Configure reliable test reports and compare test counts across modules.
- On CI, base memory/worker limits on the runner, not solely on host processor count.

### 29.1. If one module needs a different Test policy

You can configure a module-specific `tasks.test { ... }` when it is an approved exception; however, ensure policy overrides stay legitimate and avoid adding complexity. When exceptions multiply, split out a new convention plugin (such as an integration-test convention) rather than adding conditionals by module name in the common plugin.

## 30. Task Graph Outcomes and Parallelism

Run:

~~~bash
./gradlew :app:run --dry-run
~~~

`--dry-run` shows the tasks needed to build/run the app, without executing Java Main. Exact task logs, order, and prerequisite names depend on Gradle/plugin versions; **do not fabricate a fixed stdout transcript**. During real execution, Java project dependencies make Gradle compile `catalog`, then `checkout`, then `app` according to the graph.

Running in parallel when resources allow:

~~~bash
./gradlew allChecks --parallel --max-workers=2
~~~

Modules with eligible tests can execute concurrently per the graph, while the `app→checkout→catalog` chain still constrains compilation order. Gradle 9.x with Configuration Cache introduces changes regarding intra-project task parallelism; do not rely on task ordering to write to a shared file.

### 30.1. A convention plugin is not a task aggregator

The common convention only configures one project at the moment it is applied. Root task `allChecks` aggregates module checks. If test report aggregation is needed, use dedicated plugins or outgoing variants; do not reach into each subproject from root just to pull reports.

### 30.2. Running `allChecks` twice

The first run compiles plugin build logic and Java/test classes; the second run may show `UP-TO-DATE`/`FROM-CACHE`. Do not treat Gradle skips as “tests are not declared”; inspect task outcomes and HTML/XML reports. When testing changed verification logic, run `--rerun-tasks` deliberately or clean state as needed.

## 31. Configuration Cache and Lazy APIs

Gradle's Configuration Cache stores and reuses configuration state. A good convention plugin should:

1. Apply plugins explicitly in `plugins { }`.
2. Use `tasks.register` for custom tasks instead of eager `tasks.create`.
3. Use `tasks.withType<...>().configureEach` instead of eagerly iterating all tasks.
4. Use `Property<T>`/`Provider<T>` when configuring deferred inputs/outputs.
5. Never read `Project` or `Configuration` arbitrarily inside a task action.
6. Avoid rampant `afterEvaluate` to mask ordering dependencies.
7. Never access state of other subprojects during configuration phase.
8. Declare inputs/outputs for custom tasks using Gradle APIs.
9. Avoid running arbitrary external processes during configuration phase.
10. Test config cache after changing plugins/build logic.

Run twice:

~~~bash
./gradlew allChecks --configuration-cache
./gradlew allChecks --configuration-cache
~~~

If errors occur, inspect the Configuration Cache report and fix the offending plugin lifecycle API usage. Do not assume a plugin from `build-logic` is automatically compatible just because it is a precompiled script.

### 31.1. `afterEvaluate` is a smell worth reviewing

In many cases, plugin authors use `afterEvaluate` only because they are unfamiliar with the lifecycle of extensions/properties/plugin application. Use `pluginManager.withPlugin("java") { ... }`, typed extensions, and lazy task providers when needed. `afterEvaluate` is not always forbidden, but it often makes coupling and ordering unpredictable.

## 32. Build Cache and Invalidation Scope of `build-logic`

An included build for build logic can improve isolation and performance compared to `buildSrc`, especially when splitting `build-logic` into subprojects. However:

- Changing the common convention affects all modules applying it.
- Changing a convention used only by `app` does not necessarily invalidate all library modules in a well-separated classpath architecture.
- A single `build-logic` included build containing **all plugins in one project** still has broad classpath coupling; never promise unconditionally that “editing one plugin file never affects other modules”.
- Build Cache caches task outputs; it does not guarantee new logic does not alter plugin behavior.
- Configuration Cache can be invalidated when build logic classpath/configuration inputs change.
- Gradle Kotlin DSL script compilation may have newer incremental behavior depending on version, though real timings depend on the workload.

**Measure rather than guess:** use `--profile` or policy-approved tools; track configuration time, Kotlin DSL compilation, cache misses, elapsed wall time, and affected module count. Do not compare a single warm build against a clean build and conclude that conventionalization made builds X times faster.

### 32.1. When to split `build-logic` into multiple projects?

When the plugin set grows large, has distinct lifecycles, different owners, or heavy plugin dependency classpaths. You can split into:
- `build-logic:java`
- `build-logic:quality`
- `build-logic:publishing`

Each module only applies the plugins it needs, potentially reducing invalidation and unnecessary permissions/dependencies. However, splitting too early adds structural complexity and module overhead. Starting with three simple conventions in one `build-logic` project is reasonable for learning.

## 33. `buildSrc` vs Included `build-logic`: Conditional Comparison

| Topic | `buildSrc` | Included `build-logic` |
| --- | --- | --- |
| Discovered by Gradle | Automatically via special folder | Must call `includeBuild(...)` |
| Independent settings/build | Has its own build under `buildSrc` semantics | Explicit separate build |
| Classpath | `buildSrc` classes appear automatically on the build classpath | Plugin implementations resolved via included build |
| Plugin IDs | Precompiled scripts by filenames | Precompiled scripts by filenames |
| Reuse outside the repo | Naturally limited | Easier to organize publishing/consumption |
| Invalidation | Changing `buildSrc` can impact many modules | Can be more granular when splitting `build-logic` |
| Initial setup | Fewer steps | Requires settings/root resolution setup |
| Best suited for | Prototypes, small repos | Large multi-project / long-lived build logic |

You do not need **both** for the demo. If an existing `buildSrc` exists, you do not have to delete it immediately to introduce `build-logic`; migrate incrementally in PRs while checking plugin IDs and classpaths. Avoid keeping two sources with the same plugin ID but different implementations, which makes diagnosis difficult.

## 34. Kotlin DSL Precompiled Plugins and Package Declarations

A plugin filename with no package at `src/main/kotlin/org.example.java-library.gradle.kts` has ID `org.example.java-library`. If you organize plugins using package declarations or nested namespaces, you must follow Gradle's naming rules; do not naively infer plugin IDs from folder paths.

Common mistakes:
- Creating the file in `build-logic/src/main/java` with `*.gradle.kts` content, outside the expected precompiled scripts source set.
- Naming the file `java-library.gradle.kts` while the consumer uses `id("org.example.java-library")`.
- Extra `.txt` extension, casing mismatches, or mismatched underscores.
- Kotlin DSL code with missing imports/classpath in `build-logic`.
- Creating the plugin in the main project instead of the plugin build.
- Misplacing or omitting `pluginManagement.includeBuild`.
- Adding an external plugin without adding its artifact to `build-logic`'s implementation classpath.

**How to debug:** read the compile error from `build-logic` and check filesystem paths, plugin IDs, plugin build setup, version catalog scope, and repositories. Do not “fix” it by copying plugin configuration back into every module and losing the architecture.

## 35. Extending a Convention into a Typed Binary Plugin When Needed

When a convention only applies Java/JUnit/toolchain and a few tasks, a precompiled Kotlin DSL plugin is usually enough. When you need complex extension objects, multiple custom task types, Worker API, BuildService, output Provider wiring, or detailed plugin logic testing, you can use a **binary plugin**:

~~~kotlin
// Conceptual skeleton, NOT a standalone runnable file:
class MyCompanyJavaPlugin : Plugin<Project> {
    override fun apply(target: Project) {
        target.pluginManager.apply("java")
        // Configure typed extensions/tasks with Gradle APIs.
    }
}
~~~

A real binary plugin requires Gradle plugin build setup, imports, registered plugin ID/implementation class, and tests. Do not mix this snippet into the precompiled scripts demo as though it replaces the three created files; this is an architectural upgrade path when logic grows complex.

### 35.1. Avoid Java/Kotlin code touching `Project` during task execution

When writing a custom task type in a binary plugin, use `@Input`/`@OutputFile`/`Property`/`RegularFileProperty` and `TaskAction`. Do not access the project model unsafely from task actions if Configuration Cache is required. The convention plugin should configure tasks, not let tasks probe project state at execution time.

## 36. Testing Convention Plugins: What to Check?

Do not test Java business code alone. For a convention plugin, test **Gradle behavior**:

| Check | Expectation |
| --- | --- |
| Valid plugin ID | `:catalog` resolves `org.example.java-library` |
| Java toolchain | `JavaCompile` selects Java 17 |
| Compiler encoding | `UTF-8` |
| Bytecode target | `options.release` is 17 |
| Test engine | JUnit Jupiter tests are discovered/run |
| Test dependencies | Jupiter/Launcher are on the test classpath |
| Module type | Libraries have `api`/`implementation`; app has `run` |
| Project dependencies | `:checkout` sees `:catalog`; `:app` sees `:checkout` |
| Entry point | `:app:run` prints the expected receipt |
| Scope isolation | `:catalog` has no application distribution tasks |
| Plugin code reuse | No duplicated JDK/JUnit config in modules |
| Configuration Cache | Second run has no compatibility errors |
| Build Cache | Task outputs stay accurate across cache enable/disable |
| CI | Linux/JDK 17 and runner policies are valid |

### 36.1. Gradle TestKit for plugin logic

If you maintain conventions in `build-logic` long-term, **Gradle TestKit** lets you create temporary test Gradle projects, apply plugin IDs, and run tasks/assert outcomes. TestKit `GradleRunner.withGradleVersion("9.9.0")` can test the same plugin against target Gradle versions; plugin-under-test classpath must be configured via plugin test mechanisms.

This is a **strategy template**, not a Java class missing imports/fixtures to run directly. TestKit is especially important when upgrading major Gradle versions, refactoring plugin APIs, or publishing binary plugins for other repositories.

### 36.2. Manual smoke tests suited to the demo

From root:

~~~bash
./gradlew :catalog:tasks
./gradlew :checkout:dependencies --configuration runtimeClasspath
./gradlew :app:tasks
./gradlew allChecks --warning-mode=all
./gradlew :app:run --args="BK-202 3" --quiet
~~~

Observe:
- `:catalog:tasks` shows Java library tasks.
- `:app:tasks` shows `run` and application distribution tasks.
- The dependency report in `checkout` includes project `:catalog` in the runtime graph.
- `allChecks` verifies all three modules.
- `:app:run` prints `Receipt: Gradle Notes x3`.

Do not hardcode the entire Gradle console stdout because task order, names, and cache outcomes vary by version and filesystem state.

## 37. Avoid Hardcoding Project Paths in Shared Conventions

Do not write in `org.example.java-common`:

~~~kotlin
// DO NOT do this in a convention shared by all modules:
dependencies {
    implementation(project(":catalog"))
}
~~~

Because `:catalog` applying the common plugin would depend on itself, or every module would be forced to depend on `catalog`, creating unwanted coupling. A common convention should only hold **cross-cutting behavior**; business project dependencies belong where they are used (`checkout`/`app`) or in a module-specific architectural plugin with an explicit contract.

If an internal platform/BOM is genuinely used by every Java module, applying a common constraint may be reasonable, but never make every module dependency a global default.

## 38. Do Not Share One Output Directory Across Modules

Another anti-pattern:

~~~kotlin
// Anti-pattern: all subprojects write to the same output directory.
layout.buildDirectory.set(rootProject.layout.buildDirectory)
~~~

If modules write `classes/java/main` or reports into one shared directory, collisions, invalid cache invalidation, and flaky builds occur. Gradle already isolates outputs per project build directory. Do not override the build directory to “gather build outputs” without a clear path-ownership design.

If you want a folder aggregating artifacts for CI, create a `Sync`/`Copy` task at root with declared inputs from producer tasks (or use distribution/report aggregation plugins), instead of having each module write to the same path outside its build root.

## 39. Repositories, Credentials, and Plugin Code Are a Trust Boundary

Included `build-logic` contains **executable Gradle plugin code**. When a Pull Request modifies a convention plugin, it can execute right at configuration time for every module applying it.

Protections:

1. Review `build-logic` scripts and the Wrapper like production code.
2. Use HTTPS / trusted mirror repository URLs.
3. Pin plugin/dependency versions across builds; avoid arbitrary dynamic versions.
4. Use dependency verification/checksums and supply-chain scanning per policy.
5. Never expose publish/deploy secrets to untrusted PR runners.
6. Never log repository passwords or env secrets from a convention plugin.
7. Separate publishing/signing conventions from common Java conventions.
8. Ensure included build repositories also comply with corporate policy.
9. Require CODEOWNERS/review when changing toolchain/quality gates affecting many modules.
10. Do not dynamically load remote scripts/JARs just for a “configuration helper”.

**Do not assume a plugin in the repo is always trusted**: unreviewed PR code can modify it. Run PR builds in isolated runners with no release credentials.

## 40. Sample CI for a Multi-Module System

Example GitHub Actions `.github/workflows/java-checks.yml`:

~~~yaml
name: Java modules verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  checks:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Install JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Setup Gradle and validate Wrapper
        uses: gradle/actions/setup-gradle@v4
        with:
          cache-read-only: true

      - name: Inspect Gradle runtime
        run: ./gradlew --version

      - name: Run all module checks
        run: ./gradlew allChecks --warning-mode=all --stacktrace

      - name: Smoke run application
        run: ./gradlew :app:run --args="BK-202 3" --quiet
~~~

**Note:** Action version tags are samples; production workflows should pin reviewed immutable commit SHAs per security policy. GitHub Actions `GITHUB_TOKEN` is restricted to `contents: read`; the workflow does not grant signing/publishing secrets to untrusted PR code. Production CI must verify test report/artifact retention policies, license/secret/network access, and runner quotas.

### 40.1. Why not run only `:app:build`?

Gradle builds project dependencies needed by `:app`, but it does not necessarily run **every unit test** across library modules depending on the task graph. Root `allChecks` aggregates `:catalog:check`, `:checkout:check`, and `:app:check` to form a clear quality gate. Do not treat `:app:run` as sufficient proof that all modules' tests pass.

### 40.2. Linux and Windows

Java source JDK/canonical encoding/classpath can stay consistent, but CI scripts differ in shell, filesystem paths/case sensitivity, and process semantics. When a product supports Windows, add an actual Windows job rather than assuming Linux passing guarantees Windows passes.

## 41. Refactoring Scenario from Copy-Pasted `build.gradle.kts`

**Before refactoring**, two library modules both contained:

~~~kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.test {
    useJUnitPlatform()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

**After refactoring**, each library only has:

~~~kotlin
plugins {
    id("org.example.java-library")
}
~~~

While dependencies **specific to that module** remain in the module:

~~~kotlin
dependencies {
    implementation(project(":catalog"))
}
~~~

**Migration approach:**
1. Pick one simple library as a pilot.
2. Write common/library conventions.
3. Apply the plugin to the pilot and remove duplicated config.
4. Run tests and compare bytecode/toolchain/dependency graphs.
5. Continue migrating modules one by one.
6. Create a separate application convention; do not use the library convention for apps.
7. Clean up root `subprojects { }` after module owners finish.
8. Run `allChecks` and a fresh CI build.
9. Review results and roll back if plugin IDs or classpaths fail.

Avoid migrating 30 modules and upgrading major Gradle/dependency versions in the same commit; if something breaks, isolating the cause becomes hard.

## 42. Does Changing the Java Version for All Modules Require Editing Many Files?

In the demo, the Java convention lives in `org.example.java-common.gradle.kts`:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

To migrate a product to Java 21, you must:
- Verify the Gradle version supports Java 21 compilation and the JVM running Gradle separately.
- Verify consumer/runtime bytecode requirements and dependency/plugin compatibility.
- Update `languageVersion` and `options.release` per product target, not just one line.
- Run `allChecks`/integration/CI across supported JDKs.
- Inspect bytecode/module APIs and artifacts.

A change to the common convention affects every module applying it — that is the **benefit of centralization**, yet also a **blast radius** requiring review. If one module needs Java 17 and another needs Java 21, do not force both with a rigid rule; design variants/conventions or a typed extension with a clear contract.

## 43. Common Implementation Errors

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Plugin with id 'org.example.java-library' not found` | `build-logic` not included in `pluginManagement`, wrong plugin ID/filename | Check root settings and plugin source path |
| `Unresolved reference: kotlin-dsl` | Plugin build misconfigured or wrong repository/plugin resolution | Check `build-logic/build.gradle.kts`/settings |
| Missing `testImplementation` accessor | Java plugin not applied in the precompiled script, wrong scope | Check `plugins { java }` and script target |
| `Unresolved reference: libs` in `build-logic` | Root catalog not automatically available in included build | Import catalog in `build-logic` settings or use another policy |
| `alias(libs.plugins...)` does not compile in precompiled plugin | Catalog plugin alias accessors not supported there | `build-logic` implementation dependency + versionless `id` |
| `:checkout:compileJava` cannot find `Catalog` | Missing `implementation(project(":catalog"))` | Declare the project dependency |
| App reports `Could not find or load main class` | Wrong `mainClass` package/class or compile/runtime classpath | `demo.app.Main` and app plugin |
| JUnit tests not found | Common convention not applied or JUnit engine missing | `useJUnitPlatform()` + test deps |
| `No matching toolchains found` | JDK 17 not installed or resolver not configured | Install/provision JDK 17 |
| `Unsupported class file major version` | Gradle/plugin/JDK runtime/bytecode mismatch | Check Daemon JVM, toolchain, target |
| Duplicate class/task errors | Convention plugin overlapping classpath / registering same task name | Separate plugin ownership, use lazy registration |
| Two modules writing to the same build dir | Overlapping outputs | Separate output ownership |
| `--parallel` causes flaky tests | Shared DB/ports/temp dirs | Test isolation or resource limits |
| Changing plugin build invalidates all modules | One included build holding all conventions with shared classpath | Split `build-logic` subprojects when appropriate |
| Root tests PASS but library tests did not run | Only invoked `:app:test` or missing aggregate | `allChecks` |
| `:app:run` fails on `args` | Wrong CLI/quantity passing | `--args="BK-202 3"` |
| Internal Maven repo fails to resolve in `build-logic` | Included build has its own settings | Configure repo/credentials in the right build |
| External plugin reports class not found | Artifact not added to `build-logic` implementation classpath | Follow precompiled plugin docs |
| Plugin config reads `Project` at task execution | Configuration Cache incompatibility | Provider-based task inputs/outputs |
| IDE Gradle sync fails | Wrapper/plugin/JVM or classpath mismatch | Check `--version`, IDE support matrix |
| Gradle builds slower after refactor | Compilation/config cache invalidations or larger classpath | Profile, split plugins, or trim dependencies |

### 43.1. Ordered debugging workflow

1. Check `./gradlew --version` and actual JDK.
2. Check root `settings.gradle.kts` has `pluginManagement.includeBuild("build-logic")`.
3. Check `build-logic/settings.gradle.kts` and `build-logic/build.gradle.kts`.
4. Check filenames/IDs of the three precompiled scripts.
5. Run `./gradlew :catalog:tasks --stacktrace` to isolate plugin application.
6. Run `./gradlew :checkout:dependencies --configuration runtimeClasspath`.
7. Run Java directly with `javac/java` to separate source errors from the Gradle build.
8. Check Test reports and JUnit engine if tests show 0/`NO-SOURCE`.
9. Run `allChecks` and Configuration Cache diagnostics.
10. Review CI permissions/caches/runners before merging.

## 44. Anti-Patterns to Avoid

**A — Creating one global root `subprojects { }` for all modules.** Hides logic and creates cross-project coupling.

**B — Applying `application` to all libraries.** Blurs module roles.

**C — Copying test config into every `build.gradle.kts`.** Configuration drift after a few updates.

**D — Having a common convention automatically add business dependencies like `project(":catalog")` to all modules.** Forces coupling and can create self-dependencies.

**E — Using one shared build output directory.** Overlapping outputs break correctness/caching.

**F — Assuming an included build automatically inherits all repositories/catalogs from root.** Each build has its own settings.

**G — Putting a version inside the `plugins` block of a precompiled script to apply an external plugin.** Violates the contract; use the `build-logic` implementation classpath.

**H — Publishing a local convention plugin to Plugin Portal just for use inside the same repo.** Unnecessary; `pluginManagement.includeBuild` suffices.

**I — Adding unpolicy-managed JDK/toolchain downloads.** Version/provisioning must be governed.

**J — Using `afterEvaluate` to fix every unresolved plugin order issue.** Use public lazy Gradle APIs.

**K — Running only `:app:build` and assuming library tests all ran.** Use an aggregate quality gate/check.

**L — Setting a large `maxParallelForks` for all modules.** Can cause memory contention/flaky integration tests.

**M — Hardcoding a fake Gradle Wrapper JAR or skipping source verification.** The Wrapper is executable code requiring integrity checks.

**N — Assuming `build-logic` is automatically faster than `buildSrc` in every case.** Measure and inspect graphs/classpaths.

**O — Upgrading major Gradle versions and changing conventions/dependencies at once without tests.** Hard to isolate regressions.

**P — Using `api` for every project dependency.** Leaks implementation types and widens compile classpaths.

**Q — Having a common plugin publish artifacts using secrets in PR builds.** Separate the release stage with least privilege.

**R — Skipping Java output verification because the build reports `SUCCESSFUL`.** Check Main stdout and unit/integration tests.

## 45. Exercises with Answers

**Q1.** What does `include(":catalog")` create?  
**Answer:** a subproject belonging to the main build, path `:catalog`.

**Q2.** What does `pluginManagement.includeBuild("build-logic")` do?  
**Answer:** enables plugin resolution in the main build to find plugin implementations from the included `build-logic` build.

**Q3.** Is `build-logic` subproject `:build-logic` by default?  
**Answer:** no; it is a separate included build when using `includeBuild`.

**Q4.** How does a convention plugin differ from a project dependency?  
**Answer:** a convention configures build behavior; a project dependency connects artifacts/classpaths between modules.

**Q5.** What plugin ID does `org.example.java-library.gradle.kts` without a package produce?  
**Answer:** `org.example.java-library`.

**Q6.** Does `kotlin-dsl` go in the Java app module or the plugin build?  
**Answer:** in `build-logic/build.gradle.kts` to compile Kotlin DSL plugin sources.

**Q7.** Which plugin should `:catalog` apply?  
**Answer:** `org.example.java-library`.

**Q8.** Which plugin should `:app` apply?  
**Answer:** `org.example.java-application`.

**Q9.** `:checkout` uses `Catalog` in implementation without exposing types in its public API; use `api` or `implementation`?  
**Answer:** `implementation(project(":catalog"))`.

**Q10.** Does a library plugin applying the common plugin automatically create a dependency on the app?  
**Answer:** no.

**Q11.** Where is the JDK used to compile Java chosen?  
**Answer:** `java.toolchain.languageVersion` in the common convention.

**Q12.** Does `options.release.set(17)` mean the Gradle Daemon automatically runs on Java 17?  
**Answer:** no; it constrains the Java compiler target.

**Q13.** Where are JUnit dependencies declared in the demo?  
**Answer:** `org.example.java-common.gradle.kts`.

**Q14.** What does running `./gradlew :app:run --quiet` print?  
**Answer:** `Receipt: Java Handbook x2`.

**Q15.** What does passing `--args="BK-202 3"` print?  
**Answer:** `Receipt: Gradle Notes x3`.

**Q16.** Does running `javac/java` directly compile `build-logic`?  
**Answer:** no; only Java application modules.

**Q17.** Why does `checkout` need `catalog` on its compile classpath when using `javac`?  
**Answer:** `CheckoutService` imports `demo.catalog.Catalog`.

**Q18.** Why does the `app` runtime classpath need both `catalog` and `checkout`?  
**Answer:** `CheckoutService` invokes `Catalog` at runtime.

**Q19.** Is `buildSrc` automatically discovered?  
**Answer:** yes, unlike included `build-logic` which must be included.

**Q20.** In large repos, what is Gradle's recommended way to separate build logic?  
**Answer:** an included `build-logic` composite build with convention plugins.

**Q21.** What problems can `subprojects { }` cause?  
**Answer:** cross-configuration/hidden coupling, hindering isolated/parallel configuration.

**Q22.** Does root's version catalog automatically appear inside `build-logic`?  
**Answer:** no, it must be imported/configured separately.

**Q23.** Should a precompiled script plugin use `alias(libs.plugins.external)` directly?  
**Answer:** do not rely on generated catalog plugin accessors there; use an external plugin implementation dependency and versionless `id`.

**Q24.** If an external plugin needs a version, where is it placed?  
**Answer:** as an implementation dependency of the `build-logic` plugin project per Gradle plugin docs.

**Q25.** What does `allChecks` mean?  
**Answer:** it aggregates the `check` tasks of all three modules.

**Q26.** Does `:app:run` guarantee all library unit tests ran?  
**Answer:** no; a separate quality gate is needed.

**Q27.** Is it safe for two modules to both write `build/generated/config.json`?  
**Answer:** no, output ownership must be separated.

**Q28.** Why should compiler options be placed inside `withType<JavaCompile>().configureEach`?  
**Answer:** lazily configures matching tasks regardless of registration order.

**Q29.** One module needs JDK 21 while the common default is JDK 17 — how to handle?  
**Answer:** design a controlled exception/typed extension or dedicated convention with policy, rather than forcing the wrong target repo-wide.

**Q30.** Does a convention plugin automatically constrain the third-party dependency graph?  
**Answer:** only within the scope of dependencies/constraints it declares; project modules still own their responsibilities.

**Q31.** Does `FAIL_ON_PROJECT_REPOS` in the main build apply automatically to included `build-logic`?  
**Answer:** no; the included build has its own settings policy.

**Q32.** If Gradle reports plugin ID not found, what to check first?  
**Answer:** `pluginManagement.includeBuild`, source filename/ID, `build-logic` setup, and plugin repositories.

**Q33.** How does `java-library` differ from `java` regarding dependencies?  
**Answer:** it provides `api`/`implementation` separation for library consumers.

**Q34.** When migrating from copy-paste to conventions, where should you start?  
**Answer:** one pilot module, comparing tests/outputs, then rolling out by module type.

**Q35.** Can `build-logic` affect Configuration Cache?  
**Answer:** yes; it is executable build logic and must obey API/configuration constraints.

**Q36.** Can plugin source modified by a PR run on CI?  
**Answer:** yes, once the PR's Gradle build executes; low-privilege isolated CI is required.

**Q37.** What solution is needed for a plugin used across multiple repos?  
**Answer:** consider a published/versioned binary plugin with compatibility tests.

**Q38.** Which tool tests a plugin across multiple Gradle versions?  
**Answer:** Gradle TestKit/`GradleRunner` with supported target distributions.

**Q39.** Must a root project with no Java sources apply the Java plugin?  
**Answer:** no; root can apply `base` and aggregate tasks only.

**Q40.** Why is depending on a JAR file by path worse than a project dependency?  
**Answer:** Gradle loses implicit artifact producer relationships and explicit variant-aware resolution.

## 46. Multi-Module Project Execution Checklist

- [ ] Root `settings.gradle.kts` declares all module paths?
- [ ] Included build `build-logic` is registered in `pluginManagement`?
- [ ] `build-logic` has its own `settings.gradle.kts`?
- [ ] `build-logic/build.gradle.kts` applies `kotlin-dsl`?
- [ ] Precompiled scripts are in `src/main/kotlin` with accurate filenames/IDs?
- [ ] Common convention sets Java toolchain/encoding/release accurately?
- [ ] Test convention includes JUnit/Launcher and `useJUnitPlatform()`?
- [ ] Library convention applies `java-library` and common?
- [ ] Application convention applies `application` and common?
- [ ] Module files contain only module-specific dependencies/entry points?
- [ ] `:catalog` does not depend on `:checkout` or `:app`?
- [ ] `:checkout` uses `implementation(project(":catalog"))`?
- [ ] `:app` uses `implementation(project(":checkout"))`?
- [ ] Public API exposures are reviewed before using `api`?
- [ ] Each module has its own output directory?
- [ ] No remaining `subprojects { }` cross-configuration duplicating conventions?
- [ ] Repositories in both root and included build have policies?
- [ ] Version catalog is configured in the right build scope if used?
- [ ] No invalid plugin alias/version usage in precompiled scripts?
- [ ] External plugin classpath is declared in `build-logic` if needed?
- [ ] Module business dependencies are not hardcoded in the common convention?
- [ ] `./gradlew :app:run` prints the expected receipt?
- [ ] `./gradlew allChecks` runs unit tests across modules?
- [ ] Direct Java `javac/java` runs on JDK 17?
- [ ] IDE sync recognizes the module graph and code completion?
- [ ] Configuration Cache/incremental/caching diagnostics show no errors?
- [ ] Parallel tasks do not collide on shared DB/ports/outputs?
- [ ] CI enforces read-only PR permissions and JDK 17/Wrapper validation?
- [ ] Changes to included `build-logic` are reviewed as executable code?
- [ ] Regression tests exist for conventions/plugins when changing Gradle versions?
- [ ] Performance gains are not promised without benchmarking?
- [ ] A migration plan exists if moving from `buildSrc` or a root script?
- [ ] Ownership is defined for common conventions and module-specific exceptions?

## 47. Official Documentation

- [Gradle — Convention Plugins](https://docs.gradle.org/9.9.0/userguide/implementing_gradle_plugins_convention.html): concepts, rationale, and creation.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/9.9.0/userguide/implementing_gradle_plugins_precompiled.html): plugin IDs, source layout, plugin classpath, application.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/9.9.0/userguide/best_practices_structuring_builds.html): preferring composite `build-logic` and convention plugins over cross-project configuration.
- [Gradle — Sharing Build Logic Between Subprojects](https://docs.gradle.org/9.9.0/userguide/sharing_build_logic_between_subprojects.html): `buildSrc`, included builds, and cross-project concerns.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/9.9.0/userguide/multi_project_builds.html): module topology/paths/dependencies.
- [Gradle — Composite Builds](https://docs.gradle.org/9.9.0/userguide/composite_builds.html): included build semantics and plugin resolution.
- [Gradle — Organizing Projects](https://docs.gradle.org/9.9.0/userguide/organizing_build_logic.html): build logic structure.
- [Gradle — Java Library Plugin](https://docs.gradle.org/9.9.0/userguide/java_library_plugin.html): `api`/`implementation` and compile avoidance.
- [Gradle — Application Plugin](https://docs.gradle.org/9.9.0/userguide/application_plugin.html): `mainClass`, `run`, distributions.
- [Gradle — Java Toolchains](https://docs.gradle.org/9.9.0/userguide/toolchains.html): JDK 17 compile/test vs Daemon runtime.
- [Gradle — Testing JVM Projects](https://docs.gradle.org/9.9.0/userguide/java_testing.html): Test tasks, JUnit Platform/reports.
- [Gradle — Version Catalogs](https://docs.gradle.org/9.9.0/userguide/version_catalogs.html): catalogs in included builds and plugin accessor limits.
- [Gradle — Dependency Management](https://docs.gradle.org/9.9.0/userguide/dependency_management.html): module/project dependency resolution.
- [Gradle — Configuration Cache](https://docs.gradle.org/9.9.0/userguide/configuration_cache.html): constraints for build logic/task execution.
- [Gradle — Build Cache](https://docs.gradle.org/9.9.0/userguide/build_cache.html): caching proper inputs/outputs.