# When to Split Modules and How to Define Dependency Boundaries in Gradle

## 1. The Problem: When a Java Application Grows

A small Java project usually only needs a single `build.gradle.kts` and one `src/main/java` set. As the number of features, teams, dependencies, and entry points grows, keeping all code in one source set can start causing difficulties:

- Changing a persistence class forces other parts to recompile or retest more than necessary.
- Domain code accidentally imports an HTTP framework or JDBC driver because every library sits on the same compile classpath.
- A business rule is used in both a CLI and a web server, yet each place copies its own version.
- One service directly depends on an internal DTO or repository class of another service.
- Unit tests want to run fast, but depend on the container/database setup of the entire application.
- Public API changes are not reviewed as a contract; code in many places relies on implementation details.
- A `common` module bloats, and every component depends on it.

**Module splitting** means creating components with clear responsibilities, a necessary public API, and managed dependency directions. In Gradle, a common approach is a **multi-project build**: the same `settings.gradle(.kts)` declares multiple subprojects, each with its own plugins, dependencies, and tasks.

Crucially: **more modules is not always better**. Every new subproject carries build configuration, classpath, dependency graph, API coordination, testing, and maintenance overhead. If you split merely because there are many Java files, or because you want each package to have its own build script, the system can become harder to evolve.

Goals of this lesson:

1. Understand when a module boundary is worth creating and when it is not yet needed.
2. Distinguish between a Gradle subproject, Java package, source set, JPMS module, and composite build.
3. Evaluate cohesion, coupling, ownership, change patterns, and public contracts.
4. Draw a directed acyclic graph (DAG) to control dependency direction.
5. Write `settings.include` and `dependencies { implementation(project(":...")) }`.
6. Understand `java-library` with `api`/`implementation`/`compileOnlyApi`.
7. Run a complete Java 17+ example comprising `:domain`, `:service`, and `:app`.
8. Inspect dependencies, the task graph, variants, tests, and performance.
9. Incrementally split a monolith without breaking consumer contracts.

## 2. How Many Types of “Modules” Are There?

The word module is used for many things. Distinguish them before making a decision.

| Unit | How It Is Declared | Actual Boundary |
| --- | --- | --- |
| Java package | `package demo.domain;` | Namespace and certain Java visibility rules |
| Source set | `sourceSets.main`, `sourceSets.test` | Grouped sources, compilation tasks, and classpaths |
| Gradle subproject | `include(":domain")` in settings | Separate plugins, dependencies, tasks, and outgoing variants/artifacts |
| Java JPMS module | `module-info.java` | Java language/runtime module visibility via `requires`, `exports`, `opens` |
| Included build | `includeBuild("build-logic")` | A separate Gradle build coordinated via composite builds |
| Published binary module | Maven artifact with group:name:version | API/version/compatibility with independent consumers |
| Deployable service | Independent container/process/release | Network, data, operational, and deployment contracts |

**A Gradle subproject does not automatically create a Java JPMS module.** Without `module-info.java`, an ordinary Java project still runs on the classpath. Conversely, a subproject can contain a Java module descriptor when JPMS is genuinely needed.

A new package can make code easier to find, but public classes in the same source set still see each other on the same compile classpath. A subproject creates a clearer **dependency boundary**: consumers must declare a project dependency to access classes/variants.

### 2.1. A root project may have no Java sources

~~~text
modular-greeter/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── domain/
│   ├── build.gradle.kts
│   └── src/main/java/...
├── service/
│   ├── build.gradle.kts
│   └── src/main/java/...
└── app/
    ├── build.gradle.kts
    └── src/main/java/...
~~~

It is valid for the root to only manage settings and the Wrapper; a root `build.gradle.kts` or root `src/main/java` is not mandatory. Some projects place build conventions in the root or a separate included build, but you should not accidentally turn the root into a giant business module.

### 2.2. Subproject does not mean microservice

Three Gradle projects can still be packaged into **a single JVM application** and deployed together. If you want three services with independent databases, network APIs, versions, and releases, that is a broader architectural concern than Gradle multi-project builds. Module boundaries help structure code; they do not automatically grant operational independence.

## 3. When Should You Split a New Module?

Look for **responsibility and dependency signals**, not a rigid class count threshold.

| Signal | Example | Value of the Module Boundary |
| --- | --- | --- |
| Independent business responsibility | Pricing, inventory, identity | Protects rules and public API |
| Different dependency sets | Domain needs no HTTP/JDBC, adapters do | Prevents framework leakage into domain |
| Different rates of change | UI changes frequently, core is stable | Reduces rebuild/review propagation |
| Genuine reuse | CLI and HTTP server share validation | Avoids copying logic across apps |
| Clear team ownership | Payments team, analytics team | Contract and review accountability |
| Tests need different isolation levels | Pure unit tests vs. DB integration tests | Runs targeted tests quickly |
| Needs a public binary API | Library for multiple applications | Versioning/compatibility policy |
| Multiple executables | Worker, CLI, server | Entry-point modules have distinct plugins |
| Consumer only needs an interface | Adapters can swap implementations | Clearer dependency inversion |

**Example:** tax calculation rules are pure Java business logic and should not be forced to compile alongside a JDBC driver or web controller. A `:tax-domain` module can be separated from `:tax-jdbc` and `:tax-web`. The adapters depend on the domain API; the domain does not import back from the adapters.

### 3.1. When not to split yet

- A small CLI with 5–10 classes, sharing the same lifecycle and having no other consumers.
- Every class changes within the same use case, and boundaries are still shifting constantly.
- The proposed module would only hold a tiny one-off helper.
- An “interface module” with no real consumer contract.
- Splitting creates many 2-class projects where every change requires editing three public APIs.
- The current issue is confusing package names; refactoring packages may be enough.
- There are no tests for the current API; splitting aggressively makes it hard to verify behavior has not changed.

Splitting modules should **reduce net coupling**, not merely move coupling across multiple build scripts and project paths.

## 4. Cohesion, Coupling, and Ownership

**High cohesion** means the contents of a module work together toward a unified responsibility. **Low coupling** means a module only knows the interfaces/contracts it genuinely needs from other modules.

Three good questions to test a boundary:

1. **Reason to change:** do the classes in the module tend to change together for a single business need?
2. **Ownership:** which team is responsible for the module's API/data?
3. **Dependencies:** can the internal implementation be replaced without modifying consumers?

A `:shared` module containing `StringUtils`, repository implementations, security token logic, and billing rules has **low cohesion**. Because everyone uses “shared”, a change there can impact the entire build: **high coupling**.

### 4.1. Coupling is not just Java imports

Two modules that do not import each other can still be tightly coupled through:

- Shared database tables modified directly without going through the data owner.
- Reading `../other-module/build/generated/config.json`.
- Writing to the same temp file or port in tests.
- Relying on a global singleton/state of a runtime container.
- Unversioned message format contracts.
- “Service A always starts before Service B” without a readiness protocol.
- Duplicating the same secrets/config file across two modules without management.

Splitting Gradle directories does not eliminate hidden dependencies. When reviewing architecture, examine data, runtime, build, and test boundaries as well.

### 4.2. Package/module naming

Module names should describe **responsibility**, such as `:billing-domain`, `:billing-jdbc`, or `:cli`. Avoid vague names like `:misc` or `:everything-shared`. Gradle project paths and Java packages do not have to be identical, but they should map consistently so developers can read them easily.

## 5. Draw the Dependency DAG Before Writing Code

Arrows in this lesson mean **“consumer depends on producer”**:

~~~text
:app
  |
  v
:service
  |
  v
:domain
~~~

- `:app` is allowed to know the contract of `:service`.
- `:service` is allowed to know domain types.
- `:domain` must **not** depend back on service or app.
- The graph has no cycles, so it is a **directed acyclic graph (DAG)**.

A dependency matrix:

| Consumer / Producer | :domain | :service | :app |
| --- | --- | --- | --- |
| **:domain** | — | No | No |
| **:service** | Yes | — | No |
| **:app** | Yes, via service public API | Yes | — |

If the app uses the domain public API **outside** the contract provided by the service, you can explicitly declare `implementation(project(":domain"))` to make the intentional dependency clear. Do not rely implicitly on a transitive library when it is an actual dependency of the app itself.

### 5.1. A cycle is an architectural smell, not a task-ordering issue

Wrong:

~~~text
:domain -> :service -> :domain
~~~

This typically happens when the domain tries to instantiate a concrete service while the service uses the domain model. Do not fix it with `mustRunAfter` or `dependsOn`: task ordering does not turn a circular source dependency into a valid architecture. Move the contract down to a stable abstraction or adjust class ownership.

### 5.2. Dependency inversion does not mean creating one module for all interfaces

If the domain needs a storage operation, define the port interface in the layer owned by the consumer and have the adapter implement it. Do not create a shared `:interfaces` module for every class by default. Only extract interfaces into a separate module when there is a sound API-management, reuse, or release reason.

## 6. Complete Example: Three Runnable Java 17+ Modules

This is a complete demo with **no third-party production dependencies**, keeping the focus on the Gradle module graph. Three modules:

- `:domain`: `Greeting` record.
- `:service`: `GreetingService` with a public method returning `Greeting`.
- `:app`: CLI Main using the service and printing the result.

They are built in the same Gradle multi-project build, but each module has its own plugins and dependencies.

### 6.1. File structure

~~~text
modular-greeter/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── domain/
│   ├── build.gradle.kts
│   └── src/main/java/demo/domain/Greeting.java
├── service/
│   ├── build.gradle.kts
│   └── src/main/java/demo/service/GreetingService.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
~~~

This requires a **valid Gradle Wrapper** and JDK 17 or properly provisioned Java 17 toolchain. You cannot create the Wrapper by naming an empty file `gradlew`.

### 6.2. settings.gradle.kts

~~~kotlin
rootProject.name = "modular-greeter"
include(":domain", ":service", ":app")
~~~

`include(...)` registers the projects and Gradle paths. **It does not declare dependency edges by itself.** Those edges belong in the consumer project's `dependencies`.

### 6.3. domain/build.gradle.kts

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    `java-library`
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
~~~

**domain/src/main/java/demo/domain/Greeting.java:**

~~~java
package demo.domain;

public record Greeting(String text) {
}
~~~

`record` is available in Java 17. The domain module has no `run` task or main method; `java-library` is appropriate. It does not import classes from service/app and needs no repository configuration because it uses only the JDK.

### 6.4. service/build.gradle.kts

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    `java-library`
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

dependencies {
    api(project(":domain"))
}
~~~

**service/src/main/java/demo/service/GreetingService.java:**

~~~java
package demo.service;

import demo.domain.Greeting;

public final class GreetingService {
    public Greeting greet(String name) {
        return new Greeting("Hello, " + name + "!");
    }
}
~~~

`:service` has a public method returning type `Greeting` from `:domain`. Therefore, `api(project(":domain"))` is the right contract. If `implementation` were used, service itself could compile, but a consumer compiling against the public method could miss the `Greeting` type on its classpath.

### 6.5. app/build.gradle.kts

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    implementation(project(":service"))
}

application {
    mainClass.set("demo.app.Main")
    applicationName = "greeter"
}
~~~

**app/src/main/java/demo/app/Main.java:**

~~~java
package demo.app;

import demo.domain.Greeting;
import demo.service.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];

        GreetingService service = new GreetingService();
        Greeting result = service.greet(name);

        System.out.println(result.text());
    }
}
~~~

App is only responsible for the entry point, CLI arguments, and output. The logic for creating the greeting lives in the service; the domain record serves as the value contract.

### 6.6. Running with Gradle

Linux/macOS:

~~~bash
./gradlew :app:run --args="Ada" --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --args="Ada" --console=plain
~~~

**Line printed by Java Main:**

~~~text
Hello, Ada!
~~~

If no args are passed:

~~~bash
./gradlew :app:run --console=plain
~~~

**Line printed by Java Main:**

~~~text
Hello, Gradle!
~~~

The Gradle console also includes task statuses, warnings, or BUILD SUCCESSFUL varying by environment. The lines shown above are **stdout from the program**, not a simulation of the entire build log.

### 6.7. Task graph created by project dependencies

~~~text
:domain:compileJava
         |
         v
:service:compileJava
         |
         v
:app:compileJava
         |
         v
      :app:run
~~~

This is a **logical dependency diagram of compile outputs**, not a claim that Gradle always builds a `jar` at each step or that the task graph has strictly four nodes. The Java plugin also has resources/classes tasks, and Gradle can choose classes directories or JAR variants depending on the consumer, version, and configuration.

You can inspect it:

~~~bash
./gradlew :app:compileJava --dry-run
./gradlew :app:run --dry-run
./gradlew :app:build --console=plain
~~~

`--dry-run` only constructs the task graph (typically showing SKIPPED) without running Java. To verify the actual output, you must run `:app:run` for real.

### 6.8. Building and distributing

With the Application plugin:

~~~bash
./gradlew :app:installDist
~~~

Expected launchers:

~~~text
app/build/install/greeter/bin/greeter
app/build/install/greeter/bin/greeter.bat
app/build/install/greeter/lib/...
~~~

The `lib` directory contains artifacts/dependencies needed to run the app. This does not mean `:domain` or `:service` are independently deployable services. The launcher requires a compatible Java runtime on the target machine unless a JVM is separately provisioned/bundled.

## 7. Verifying with javac/java Independently of Gradle

Because the demo has no external libraries, you can also compile the three modules manually to see what Gradle is managing automatically.

Linux/macOS, run from root:

~~~bash
mkdir -p out/domain out/service out/app

javac --release 17 -encoding UTF-8 \
    -d out/domain \
    domain/src/main/java/demo/domain/Greeting.java

javac --release 17 -encoding UTF-8 \
    -cp out/domain \
    -d out/service \
    service/src/main/java/demo/service/GreetingService.java

javac --release 17 -encoding UTF-8 \
    -cp out/domain:out/service \
    -d out/app \
    app/src/main/java/demo/app/Main.java

java -cp out/app:out/service:out/domain demo.app.Main Ada
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\domain,out\service,out\app | Out-Null

javac --release 17 -encoding UTF-8 -d out\domain domain\src\main\java\demo\domain\Greeting.java

javac --release 17 -encoding UTF-8 -cp out\domain -d out\service service\src\main\java\demo\service\GreetingService.java

javac --release 17 -encoding UTF-8 -cp "out\domain;out\service" -d out\app app\src\main\java\demo\app\Main.java

java -cp "out\app;out\service;out\domain" demo.app.Main Ada
~~~

**Exact stdout:**

~~~text
Hello, Ada!
~~~

These commands illustrate the compilation order and compile/runtime classpaths. The `out/` directory is created manually by you, distinct from `build/` managed by Gradle. When using Gradle, do not hardcode a sibling project's classes/JAR path to assemble a classpath; use `project(":...")`.

## 8. api or implementation: Decided by the Public ABI

In the Java Library plugin:

- `api`: a dependency whose types appear in the module's **public API/ABI** (public method return/parameter types, supertypes, interfaces, public fields, or annotations needed for compilation).
- `implementation`: a dependency needed only for the module's **internal code**, which should not leak onto the downstream compile classpath.

Example for service:

~~~kotlin
dependencies {
    api(project(":domain"))
}
~~~

because the public method:

~~~java
public Greeting greet(String name)
~~~

returns `demo.domain.Greeting`. App imports `Greeting` and compiles because service exposes the API dependency.

### 8.1. Wrong scope can lead to compile failures

Try **temporarily replacing** it in `service/build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(project(":domain"))
}
~~~

Service can still see domain to compile. However, app using the public `Greeting` type may encounter a compile error because domain is hidden from the **consumer compileClasspath**. This is a lesson about API exposure, not “Gradle running tasks in the wrong order”. Restore `api(project(":domain"))` after the experiment.

If you do not want app to depend on the domain type, design a service facade returning a JDK type instead:

~~~java
public String greetText(String name) {
    return new Greeting("Hello, " + name + "!").text();
}
~~~

This is an **illustrative method snippet**, not present in the section 6 demo unless added. Once the service's public API no longer exposes domain types, `:domain` can become `implementation` if no other public signatures expose it either.

### 8.2. Configuration selection matrix

| Dependency Kind | Appropriate Configuration |
| --- | --- |
| Public method return/parameter type from another library | `api` |
| Public superclass/interface type | `api` |
| Library used only inside method bodies | `implementation` |
| JDBC driver loaded only at runtime | `runtimeOnly` if compiling code does not directly need its types |
| Annotation/type needed for consumer compilation but not at runtime | `compileOnlyApi` when truly appropriate |
| Dependency needed only to compile this module, not at runtime | `compileOnly` |
| JUnit/Mockito used only in tests | `testImplementation` |
| Library needed only when running tests | `testRuntimeOnly` |

**Prefer `implementation` if exposure is unnecessary.** Using `api` for everything bloats downstream classpaths, increases coupling, and limits compile avoidance. Conversely, forcing every dependency into `implementation` can prevent consumers from compiling against your public API.

### 8.3. implementation does not disappear at runtime

An `implementation` dependency is not exported as compile API, but it can still reside in the library's **runtime variant**. Therefore, “internal” does not mean “the runtime app won't need it”. The Java Library plugin models compile and runtime metadata separately.

### 8.4. api is not a fat JAR

`api(project(":domain"))` does not merge domain classes into the service JAR file. It is dependency metadata / a variant contract. When using the Application plugin or publishing, Gradle builds the runtime graph and distributes artifacts according to the model. If you want a fat/uber JAR, you need a separate packaging strategy.

## 9. apiElements and runtimeElements: How Gradle Works

A project dependency does not simply point to `../service/build/libs/service.jar`. Gradle uses **variant-aware resolution** to pick artifacts suitable for the consumer.

| Outgoing Variant | Used by Consumer For | Dependency Set |
| --- | --- | --- |
| `apiElements` | Compiling against the library API | `api` and applicable compile-only API types |
| `runtimeElements` | Running the library | `api`, `implementation`, `runtimeOnly` per the Gradle model |

With the Java Library plugin, Gradle can supply class directories or JARs appropriate for compile/runtime consumers. You should not assume `:app:compileJava` always runs `:domain:jar`. This is why hardcoding sibling output paths is both brittle and fails to leverage variant metadata.

**Anti-pattern:**

~~~kotlin
tasks.named("compileJava") {
    dependsOn(":domain:jar", ":service:jar")
}
~~~

This task dependency only states “these tasks must run”; it does not automatically **add types to the compiler classpath**. Use:

~~~kotlin
dependencies {
    implementation(project(":service"))
}
~~~

and let Gradle decide the corresponding artifacts/tasks.

### 9.1. If a module publishes non-JAR outputs

A project might produce a schema ZIP, generated API descriptor, or codegen bundle. When a consumer needs that artifact, model it via an **outgoing configuration/variant** or a task output provider with provenance. Do not read `../producer/build/generated/schema.json` directly and use `mustRunAfter`; hardcoded paths do not guarantee correct tasks or classpath metadata.

## 10. Dependency Direction in a Layered Architecture

One way to illustrate it:

~~~text
entrypoints / adapters  ---> application services ---> domain
                 \                         |
                  \                        v
                   ---> infrastructure implementing ports
~~~

This diagram only depicts an **architectural rule**, not a Gradle code snippet to paste. Some applications using hexagonal/clean architecture allow infrastructure adapters to depend on **ports owned by the application/domain**. The application composer in the outer layer selects the adapter implementation.

Example where the domain has a port:

~~~java
package demo.domain;

public interface GreetingStore {
    void save(Greeting greeting);
}
~~~

This is an **extension snippet**, not part of the runnable demo code. A `:jdbc-adapter` module can implement `GreetingStore` and depend on `:domain`. The domain must not import `JdbcGreetingStore` or a JDBC driver to instantiate a concrete adapter.

If the app has to wire two implementations, the composition root in `:app` is responsible for choosing the runtime implementation. Do not let the domain write:

~~~java
// ANTI-PATTERN: domain should not bind to a JDBC adapter.
import demo.jdbc.JdbcGreetingStore;
~~~

That reverses the direction of coupling. However, you do not necessarily have to split `:ports` out of `:domain` if there is only one small contract; module count should follow ownership and actual need.

## 11. By Feature, by Layer, or Hybrid?

| Strategy | Example | Suitable When |
| --- | --- | --- |
| By feature | `:orders`, `:inventory`, `:payments` | Bounded contexts / team ownership are clear |
| By layer | `:domain`, `:service`, `:persistence`, `:web` | Want to enforce dependency rules between layers |
| Hybrid | `:orders-domain`, `:orders-jdbc`, `:orders-api` | Large features with distinct interfaces and adapters |
| By deployable | `:cli`, `:server`, `:worker` | Multiple executables sharing libraries |
| By reusable library | `:money`, `:time-api` | Small, stable contracts used in many places |

There is no absolute formula. Do not create technology-sliced `:all-services` and `:all-repositories` that every feature must funnel through if your goal is bounded-context ownership.

### 11.1. Do not create a giant shared module

A `:common` module often becomes a dumping ground for every utility and business model, until every module depends on `:common`. Over time, changing one class there can trigger churn across the entire build. Break it into **genuinely meaningful contracts** or move logic back to its proper owner instead of feeding a boundless shared module.

### 11.2. Do not split solely to “prevent internal imports”

Extracting a class into its own project can force developers to define unnecessary public APIs. If two classes truly share the same responsibility and always change together, keeping them in the same module with package-private visibility can be better.

## 12. Cross-Feature Dependencies Must Have a Contract

Suppose an application has `:orders` and `:inventory`. When an Order use case needs to check stock, it should not pull inventory's private DB repository directly into the order module.

Options:

- Use a small API/port with methods like `isAvailable(productId)` and clear ownership.
- If in the same process, use a stable interface module or suitable provider injection.
- If separate deployables, use HTTP/gRPC/events according to policy and consumer contract tests.
- If sharing a value object that genuinely carries shared meaning, a small contract module may make sense.

**Do not equate a deployment dependency with a Java project dependency.** An HTTP client of a remote service does not need to import the executable server class or pull the entire server runtime library into the consumer.

### 12.1. Data ownership

Two modules that do not import each other yet modify the same database table are still coupled. A good boundary defines the entity/data owner, migration policy, and how consumers interact through contracts. If you cannot yet control a shared database, splitting Gradle projects only organizes source files—it does not achieve full business isolation.

## 13. Build Performance: Conditional Benefits

Gradle supports compile avoidance, incremental compilation, task output caching, and parallel work. Modularization **can** help limit the work required when a module changes.

For example:

~~~text
             +--> :feature-a
:shared-api --|
             +--> :feature-b
~~~

If `feature-a` and `feature-b` are independent, Gradle has an opportunity to build independent tasks in parallel. If only an internal implementation changes and the API/ABI does not, downstream Java compilation may be avoided.

However, new modules also add:

- Project/plugin configuration overhead.
- Classpath variant/dependency resolution.
- Task graph nodes.
- Metadata and API compatibility coordination.
- File snapshotting costs, especially in very large builds.
- Risk of eager `subprojects { ... }` configuration anti-patterns.

**Do not conclude “splitting modules will speed up builds by N×” without measuring.** Compare with the same Gradle Wrapper/JDK, same tasks, clean/warm caches, CPU/memory, and CI runner.

### 13.1. How api vs implementation affects compile avoidance

An internal `implementation` change usually does not require downstream recompilation if the public ABI is unchanged and Gradle detects it appropriately. By contrast, a public API change can propagate recompilation to consumer modules. Thus, defining APIs properly both clarifies architecture and can improve build performance.

### 13.2. Measurement/inspection commands

~~~bash
./gradlew :app:build --dry-run
./gradlew :app:build --parallel --console=plain
./gradlew :service:compileJava --info --console=plain
~~~

`--dry-run` shows the graph; **it does not measure actual compile time**. `--parallel` allows independent tasks to run concurrently when Gradle/resource policies allow, and it does not fix race conditions caused by tasks writing to the same output directory.

### 13.3. Configuration Cache and Build Cache are two different things

- **Configuration Cache:** reuses the configured task graph when eligible.
- **Build Cache:** reuses outputs of cacheable work with matching input fingerprints.
- **Dependency cache:** stores resolved artifacts/metadata.

Adding more modules does not automatically make all three caches work. You need compatible plugin APIs, complete task inputs/outputs, and no reliance on hidden state.

## 14. Convention Plugins: Used to Share Build Logic, Not as Feature Modules

In the demo, Java toolchain and encoding are repeated across three build scripts so each file is easy to read independently. With 30 modules, such repetition should move into a **convention plugin** with a clear name like `company.java-library-conventions` or `company.java-application-conventions`.

One approach is an included build `build-logic` containing plugins registered via an appropriate `pluginManagement.includeBuild(...)` structure. `buildSrc` can also hold shared build logic, though modern Gradle best practices generally favor well-organized convention plugins and avoiding bloated root scripts.

**Do not apply the Application plugin to every module:**

~~~kotlin
// ANTI-PATTERN for a build with libraries + executables.
subprojects {
    apply(plugin = "application")
}
~~~

Library `:domain` has no entry point and does not need `run` or a distribution. With dedicated modules, plugin selection is part of the boundary.

### 14.1. Version catalogs do not create dependency boundaries

`gradle/libs.versions.toml` manages aliases/versions for external dependencies and plugins. It does **not** turn common code into a library, prevent cycles, or define public APIs. Use a version catalog for dependency version policy; use `project(":...")` and library scopes for the internal graph.

## 15. How to Inspect the Gradle Graph and Detect Dependency Leaks

Run from the demo root:

~~~bash
./gradlew projects
./gradlew :app:tasks
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :service:dependencies --configuration compileClasspath
./gradlew :service:outgoingVariants
~~~

Purpose:

- `projects` confirms `:domain`, `:service`, and `:app` are included.
- `:app:tasks` shows the `run` task provided by the Application plugin.
- `:app:dependencies --configuration compileClasspath` inspects the app's compile graph.
- `:app:dependencies --configuration runtimeClasspath` inspects the app's runtime graph, which may contain more dependencies.
- `:service:dependencies` shows that service requires domain.
- `:service:outgoingVariants` displays producer attributes/artifacts according to the plugin/Gradle version.

Do not expect a fixed “expected console log”: variant selection order and details vary by Gradle version, cache state, and project settings.

`dependencyInsight` helps find why a dependency was selected:

~~~bash
./gradlew :app:dependencyInsight \
    --configuration compileClasspath \
    --dependency domain
~~~

In the example, filtering by `domain` displays the corresponding project dependency. If another project uses different module names or has no match, the result will differ. To inspect an external library, use an appropriate group/name filter.

### 15.1. How do API leaks manifest?

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| App cannot see a type in a service public method | Service used `implementation` instead of `api` | Expose the proper API dependency or change the contract |
| Domain compilation sees JDBC/web classes | Domain layer depends on an adapter | Review ownership/interfaces |
| Client compileClasspath has too many internal libraries | Overuse of `api` | Move body-only dependencies to `implementation` |
| App runtime is missing a JAR | Misuse of `compileOnly` or broken dependency metadata | Check `runtimeClasspath` and scopes |
| Graph shows `:domain` depending on `:app` | Inverted dependency direction | Extract a port or relocate logic |
| Build fails with Project path not found | Missing include or wrong path | Check `settings.gradle.kts` and `projects` |
| Script tries to read sibling build output | Hardcoded artifact path | Use a project dependency or outgoing artifact variant |
| Changing one module recompiles all modules | ABI changed / graph too wide | Minimize API, measure task inputs |

### 15.2. Why adding dependsOn does not fix the classpath

Wrong direction:

~~~kotlin
tasks.named("compileJava") {
    dependsOn(":domain:jar")
}
~~~

This statement only asks another task to run first. It **does not grant API elements, runtime elements, or dependency transitivity** to the consumer. Properly use `api(project(":domain"))` or `implementation(project(":domain"))` in the appropriate dependency block.

## 16. Testing Strategy After Splitting Modules

Module boundaries need to be tested at the right level:

| Module | Tests You Should Have |
| --- | --- |
| :domain | Pure unit tests for invariants and value objects |
| :service | Use-case unit tests, fake ports, API contract tests |
| :app | CLI/main wiring, smoke tests, integration |
| :jdbc-adapter | DB integration tests with schema/transaction isolation |
| Cross-module | Consumer-driven contract and end-to-end tests when needed |

**The initial demo contains no test sources.** If you invoke `./gradlew :service:test`, Gradle may report `NO-SOURCE`. Do not treat `NO-SOURCE` as proof that the service has been tested.

### 16.1. Adding real tests to :service

Add this block to `service/build.gradle.kts`, **keeping the existing `api(project(":domain"))` dependency**:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is an additional snippet requiring Maven Central or a valid mirror and a compatible Gradle Wrapper. The JUnit version is pinned for the example, not a claim of being the latest.

Add `service/src/test/java/demo/service/GreetingServiceTest.java`:

~~~java
package demo.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    @Test
    void returnsGreeting() {
        GreetingService service = new GreetingService();
        assertEquals("Hello, Ada!", service.greet("Ada").text());
    }
}
~~~

Run:

~~~bash
./gradlew :service:test
./gradlew :service:test --tests "demo.service.GreetingServiceTest"
~~~

The test does not need to launch the CLI application. `testImplementation` is used for the service module's JUnit setup, not as a public API dependency of the service. Do not put JUnit in `api`.

### 16.2. Contract tests vs. implementation tests

A test verifying that `service.greet("Ada").text()` returns the expected string is a behavior contract check. Even if the service implementation changes without altering the method signature, integrating consumers can still be affected. Compile avoidance does not replace contract/end-to-end verification.

## 17. Incrementally Splitting a Monolith: Low-Risk Roadmap

Suppose the current code looks like:

~~~text
src/main/java/com/acme/
├── Main.java
├── Greeting.java
├── GreetingService.java
├── JdbcRepository.java
├── RestController.java
└── util/...
~~~

Do not move hundreds of files at the same time as changing business behavior. Split step by step.

### Step 1 — Record a baseline

- Do the current clean build and tests pass?
- Is there a smoke test for the entry point?
- Which external libraries are in the current dependency graph?
- Which Gradle Wrapper/JDK/toolchain versions are in use?
- Are there generated sources/resources or special plugins?
- What are the baseline build times and task cache behavior?

### Step 2 — Map responsibilities and imports

| Group | Responsibility | Dependencies | Target Module |
| --- | --- | --- | --- |
| Greeting | Domain value | JDK | :domain |
| GreetingService | Use case | Greeting | :service |
| Main | CLI bootstrap | Service API | :app |
| JdbcRepository | Persistence | JDBC/DB | :jdbc-adapter if justified |
| RestController | HTTP adapter | Web framework, service | :web or :app |

Identify the **needed edges**, not just folder names.

### Step 3 — Extract leaf/stable modules first

Move low-dependency domain value objects/rules into `:domain`. Do not change business behavior when the goal is modularization. Run domain compilation/tests.

### Step 4 — Extract the service

Move use cases to `:service` and define the public contract with the domain. Choose `api`/`implementation` based on actual method signatures, not guesswork.

### Step 5 — Move the entry point to app

App uses the Application plugin and a project dependency on service. Do not let domain import back from Main, HTTP controllers, or database implementations.

### Step 6 — Per-module and whole-build verification

~~~bash
./gradlew :domain:build
./gradlew :service:build
./gradlew :app:run --args="Ada"
./gradlew build
~~~

At the multi-project root, `build` is a task selector that normally runs the corresponding build tasks across the hierarchy, though when you need a specific scope you should invoke the fully qualified task path.

### Step 7 — Remove hidden coupling and re-measure

- Find sibling `build/` paths or duplicate resource names.
- Block reverse imports from adapters into core.
- Separate shared DB ownership and API contracts.
- Compare `compileClasspath`/`runtimeClasspath` before and after.
- Keep artifact APIs/versions consistent for consumers.
- Measure clean/warm build times, test duration, and the CI task graph.
- Add architecture tests/rules if your organization has suitable tooling.

## 18. When to Choose a Composite Build or Published Artifact

| Case | Appropriate Model |
| --- | --- |
| Modules live in the same repository and release train | Multi-project with `include(":x")` |
| Shared Gradle build conventions | `build-logic` included build or `buildSrc` |
| Two builds have separate settings/lifecycles but need co-development | Composite build `includeBuild("...")` |
| Library used across multiple repositories/teams | Publish binary with Gradle Module Metadata/POM |
| Deployable services with no shared Java classpath | Network/API contracts instead of pulling an executable project onto the classpath |
| Only need to add integration tests within one module | Custom source set / JVM test suite instead of a new project |

`include(":domain")` differs from `includeBuild("domain")`: one creates a subproject of the current build, while the other combines a separate Gradle build. Do not use a composite build merely to dodge refactoring a dependency cycle in the same codebase.

### 18.1. Independent releases require more than splitting projects

If modules will be published independently, you need semantic versioning, compatibility tests, a deprecation policy, dependency constraints/locking, artifact signing/verification, and CI release orchestration. A project dependency in a monorepo does not by itself guarantee binary compatibility when published separately.

## 19. Anti-Patterns When Modularizing

**Anti-pattern A — One module per Java package.** Package count does not prove cohesion. Too many subprojects increase coordination cost.

**Anti-pattern B — Root applies every plugin.** `application` belongs only on executable modules, `java-library` on libraries.

**Anti-pattern C — Using `api` for all dependencies.** Downstream compile classpaths bloat and become tightly bound to implementation details.

**Anti-pattern D — Forcing `implementation` when public signatures expose types.** Consumers fail to compile; redesign the API or use `api` properly.

**Anti-pattern E — Adding `dependsOn` instead of a project dependency.** Task ordering carries no variant/classpath metadata.

**Anti-pattern F — Building a `:common` holding every helper/DTO/repository.** Ownership and coupling go unchecked.

**Anti-pattern G — Domain importing a database adapter.** Reverses dependency direction, making testing and reuse difficult.

**Anti-pattern H — Sharing the same database schema as if there were no boundary.** Hidden data coupling remains.

**Anti-pattern I — Splitting modules to “automatically get microservices”.** Operational boundaries require separate networking/versioning/deployment contracts.

**Anti-pattern J — Splitting everything in one commit while changing business logic simultaneously.** Hard to check for regressions; extract one boundary at a time with tests.

**Anti-pattern K — Hardcoding sibling artifact outputs.** Build layout changes will break consumers; use project dependencies/variants.

**Anti-pattern L — Treating build success alone as enough.** Tests may not even exist; `NO-SOURCE`/`UP-TO-DATE` must be understood properly.

## 20. Self-Check Exercises with Answers

**Q1.** A 5-class CLI project, no reuse, every change edits all 5 classes. Should you create 5 modules?  
**Answer:** Usually no; packages/source sets suffice; there is no clear boundary value.

**Q2.** Core rules do not need JDBC, while the app uses JDBC. Is there a reason to split?  
**Answer:** Yes; core should stay independent of frameworks/DB adapters when cohesion and coupling justify it.

**Q3.** Which file does `include(":domain", ":service", ":app")` go in?  
**Answer:** Root `settings.gradle.kts`.

**Q4.** Having `include(":service")` means `:app` automatically imports service classes, right?  
**Answer:** No; you must declare `implementation(project(":service"))`.

**Q5.** `:service` uses a domain model in a public return type. Which scope?  
**Answer:** `api(project(":domain"))`.

**Q6.** A domain type is used only in an implementation body, not exposed in the public API. Which scope is usually appropriate?  
**Answer:** `implementation`.

**Q7.** Does `implementation` always exclude a dependency at runtime?  
**Answer:** No; the library's runtime variant can include it.

**Q8.** Changing `api` to `implementation` in `:service` causes `:app` not to compile `Greeting`. How do you fix it?  
**Answer:** Restore `api` matching the public contract, or change the service API so it does not expose `Greeting`.

**Q9.** What does the demo `./gradlew :app:run --args="Ada"` print?  
**Answer:** `Hello, Ada!`.

**Q10.** With no arguments, what does it print?  
**Answer:** `Hello, Gradle!`.

**Q11.** Does a library module need the application `run` task?  
**Answer:** No; `java-library` is appropriate, while `:app` uses `application`.

**Q12.** `:app` depends on `:service` and `:service` depends on `:domain`. Is `:app:compileJava.dependsOn(":domain:jar")` needed?  
**Answer:** No; project dependencies/variants wire the required tasks.

**Q13.** `:domain` depends on `:app` and `:app` depends on `:domain`—what kind of error is this?  
**Answer:** A circular dependency; refactor ownership/abstractions.

**Q14.** Command to list included projects?  
**Answer:** `./gradlew projects`.

**Q15.** Command to inspect `:app`'s compileClasspath?  
**Answer:** `./gradlew :app:dependencies --configuration compileClasspath`.

**Q16.** Command to inspect `:service`'s outgoing variants?  
**Answer:** `./gradlew :service:outgoingVariants`.

**Q17.** Is the root required to have Java sources?  
**Answer:** No.

**Q18.** Does `java-library` automatically generate `module-info.java` for JPMS?  
**Answer:** No; those are two different models.

**Q19.** A project has 30 modules repeating toolchain/encoding. Good solution?  
**Answer:** A convention plugin with a clear scope of application.

**Q20.** A `:common` module holds DB, HTTP, and domain rules; is this good cohesion?  
**Answer:** No; redefine responsibilities and ownership.

**Q21.** Service implementation changes without changing the public ABI; does downstream always need to recompile?  
**Answer:** Not necessarily; Gradle compile avoidance can skip it when inputs/ABI permit, though behavior must still be tested.

**Q22.** `:service:test` reports `NO-SOURCE`. Does that mean tests PASSED?  
**Answer:** No; there are no test sources to run.

**Q23.** Two modules do not import each other, but both modify the same DB table. Are they independent?  
**Answer:** Not yet; shared data ownership is hidden coupling.

**Q24.** A project wants two services deployed independently. Is splitting into two Gradle subprojects enough?  
**Answer:** No; you need versioned APIs and data/network/CI/deployment contracts.

**Q25.** Does task `mustRunAfter(":domain:jar")` enable the app to compile domain types?  
**Answer:** No; it only orders tasks if both are already in the graph.

**Q26.** `:app` uses a domain API directly outside the service contract. Should you declare a direct dependency?  
**Answer:** Yes, you should likely add `implementation(project(":domain"))` to express the intentional dependency.

**Q27.** When refactoring a monolith, should you change all business logic at the same time as splitting modules?  
**Answer:** No; move small boundaries, preserve behavior, add tests, and proceed step by step.

**Q28.** Why not use a separate Gradle subproject to hold each JUnit test class?  
**Answer:** Overhead with no clear value; use source sets/test suites and test filtering.

## 21. Decision and Implementation Checklist

- [ ] Does the new module have a concrete responsibility/owner rather than just a large file count?
- [ ] Is there a measurable benefit in dependency isolation, reuse, or API stability?
- [ ] Were packages/source sets considered before creating a new subproject?
- [ ] Does each module have a minimal public API and identified consumers?
- [ ] Is the module graph a DAG with no reverse imports?
- [ ] Does the domain avoid depending back on entrypoints or web/DB adapters?
- [ ] Do shared DTO/data contracts have clear ownership?
- [ ] Is there no aimlessly bloated `:common` module?
- [ ] Does `settings.include` register the correct project paths?
- [ ] Do `project(":...")` declarations express dependencies rather than sibling file paths?
- [ ] Is `java-library` used for libraries and `application` for executables?
- [ ] Is `api` used properly for public signatures and `implementation` for internals?
- [ ] Are `runtimeOnly`, `compileOnlyApi`, and `testImplementation` scoped appropriately?
- [ ] Have consumers' `compileClasspath` and `runtimeClasspath` been inspected?
- [ ] Have `apiElements`, `runtimeElements`/outgoingVariants been inspected?
- [ ] Are unit/service/contract/integration tests placed in the appropriate modules?
- [ ] Is `NO-SOURCE` never counted as test coverage?
- [ ] Are modules spared from forced plugins via broad root `subprojects` blocks?
- [ ] Is shared build logic extracted into convention plugins when needed?
- [ ] Are multi-project builds distinguished from JPMS/composite builds/independent deployments?
- [ ] Have performance baselines been recorded and task graphs compared before/after splitting?
- [ ] Are hidden dependencies addressed: DB, temp files, generated outputs?
- [ ] Is the API compatibility/release policy clear if modules are published independently?
- [ ] Are refactoring steps small and verified with tests?
- [ ] Are JDK/Gradle Wrapper/dependency versions controlled?

## 22. Official Documentation

- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): `include`, project descriptors, and project dependencies.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): root/subprojects, project paths, convention builds.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): modularization, root structure, and build logic.
- [Gradle — Declaring Dependencies Between Subprojects](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): `project(":...")`, task graph, output artifacts.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation`, ABI, variants, and compile avoidance.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): source sets, classpaths, and tests.
- [Gradle — Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html): project/external dependencies and resolution.
- [Gradle — Dependency Inspection](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`/`dependencyInsight`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java compiler/launcher.
- [Gradle — Performance](https://docs.gradle.org/current/userguide/performance.html): compile avoidance/incremental/parallel.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `includeBuild` and multiple builds.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): convention plugins/`buildSrc`.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run` and distribution for executable modules.

**Conclusion:** Split modules when there are **real responsibility and dependency boundaries**, not merely because there is a lot of code. Draw a DAG, place domain/contracts on the stable side, and have apps and adapters depend on contracts rather than the reverse. Use `settings.include` to declare projects and `project(":...")` with `java-library`/`api`/`implementation` semantics so Gradle manages compile/runtime variants and the task graph. Split incrementally, verify each module, and measure performance; a module boundary succeeds only when it reduces coupling, clarifies ownership, and keeps APIs stable enough for consumers.