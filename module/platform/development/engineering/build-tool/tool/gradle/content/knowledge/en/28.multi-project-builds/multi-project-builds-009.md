# Designing Module Graphs So Tests and Builds Execute Independently in Gradle

## 1. The Problem: Multiple Modules That Can Still Be Verified Individually

A Java application usually starts as a single project. As the codebase grows, a single `build.gradle` and a single `main` source set struggle to express clear boundaries between domain logic, services, runnable applications, adapters, shared libraries, and test utilities. Gradle supports **multi-project builds** to decompose a build into **subprojects/modules** with separate sources, plugins, dependencies, and tasks.

Yet merely splitting directories is not enough. If every module shares classpaths arbitrarily, reads each other's sources/outputs directly, or forces building one module to run the entire `build` of another, modules are only “independent on paper”. A tiny edit can trigger tests across the whole repository, create dependency cycles, and make isolating failures difficult.

The goal of this lesson in the **Multi-Project Builds** group of **Build Tool Gradle** is designing a **directed acyclic module graph** with these properties:

1. Modules have **clear responsibilities and API boundaries**.
2. Inter-module dependencies are declared with `project(':module')` and proper configurations such as `api`, `implementation`, and `testImplementation`.
3. From the repository root, you can run **`:module:test`**, **`:module:check`**, or **`:module:build`** without explicitly requesting tests of every other module.
4. Gradle still **automatically prepares production artifacts of upstream dependencies** when testing or compiling the target module. “Independently invocable” does not mean a module must compile without any dependencies.
5. You can run **all tests/builds** via a task selector from root to verify the whole system.
6. You have strategies for integration tests, test fixtures, shared build conventions, CI, and module dependency graph checks.
7. Commands in this lesson can be practiced on a complete **Java 17 + Groovy DSL + JUnit Jupiter** project.

**Important:** “independent test and build execution” means the ability to **target specific goals and limit work scope**. Module `:cli`, which depends on `:service`, still requires compiled classes/JARs of `:service` before running; that is a **real dependency**. What you must avoid is accidentally dragging in `:service:test`, `:core:test`, deployment, or publish tasks merely to run `:cli:test`.

## 2. Distinguishing the Three Graphs

| Graph | Nodes | Edges | Question Answered |
| --- | --- | --- | --- |
| **Module/project dependency graph** | `:core`, `:service`, `:cli` | Which module depends on which | Who is allowed to use whose API? |
| **Task execution graph (DAG)** | `:cli:test`, `:service:jar`, `:core:compileJava` | Which task must run/complete before another | Which tasks will this command execute? |
| **External dependency graph** | `org.junit.jupiter:junit-jupiter:5.12.0`, other Maven libraries | Which library/version depends on another | Why is that JAR/version on the classpath? |

In a Gradle multi-project build, a **project dependency** like:

~~~groovy
dependencies {
    implementation project(':core')
}
~~~

both expresses the module dependency and tells Gradle to fetch `:core`'s **outgoing variant/artifact** for the consumer's compile/runtime classpath. Gradle automatically derives the required **task dependencies** from that producer–consumer relationship. There is no need to call `:core:build` manually inside `:service:compileJava`.

The graph below uses the convention **A → B means A depends on B**:

~~~text
:cli  -------->  :service  -------->  :core
  |                  |                  |
  v                  v                  v
CLI entry point   Application logic  Domain utility
~~~

Here:

- `:core` does not depend on `:service` or `:cli`.
- `:service` uses `:core`'s API.
- `:cli` uses `:service`'s API.
- There is no reverse edge from `:core` to `:cli`.

Thus the graph is **acyclic**. If `:core` were to add `implementation project(':cli')`, the design would form a logical dependency cycle and Gradle could fail to resolve the task/artifact graph.

### 2.1. Directory order does not create dependencies

The following lines only **declare that modules exist**:

~~~groovy
include 'core', 'service', 'cli'
~~~

They do not imply `:cli` uses `:service`. Dependencies appear only when declared properly in `dependencies { ... }` or via equivalent variant/task models. Listing `core` before `service` in `settings.gradle` is **not** a rule forcing `core` to compile before `service`.

### 2.2. Module dependencies vs. manual task dependencies

Common mistake:

~~~groovy
// Approach NOT to use for describing a Java API dependency:
tasks.named('compileJava') {
    dependsOn(':core:build')
}
~~~

This binds the consumer's Java compiler to the **entire upstream build**, including `check`, `test`, `jar`, and any attached verifications. It fails to put API classes onto the classpath while causing downstream tests to drag in full upstream tests.

Better:

~~~groovy
dependencies {
    implementation project(':core')
}
~~~

Gradle then uses `:core`'s component variants and artifact producers to construct both the classpath and the task graph. Use direct task-to-task dependencies only when there is a genuine **work** ordering relationship (not a module API dependency) and after accounting for project isolation.

## 3. Organizing Modules by Responsibility and Dependency Direction

Good modularization does not mean as many modules as possible. Each module should have a **clear reason to exist**: domain, use cases, adapters, CLI/UI, data integrations, or stable shared libraries.

Three-module example in this lesson:

| Module | Contains | Used By | Should Not Know About |
| --- | --- | --- | --- |
| `:core` | Name-normalization helper, pure Java domain utilities | `:service` | CLI, deployment, databases |
| `:service` | Greeting use case calling core | `:cli` | CLI argument parsing |
| `:cli` | Java `main`, reading args and printing stdout | No modules in demo | Unneeded internal details of core |

Layer diagram:

~~~text
               +-----------------+
               | :cli            |
               | entry point     |
               +--------+--------+
                        |
                        v
               +-----------------+
               | :service        |
               | use-case logic  |
               +--------+--------+
                        |
                        v
               +-----------------+
               | :core           |
               | pure Java logic |
               +-----------------+
~~~

Point dependencies from **outer** layers toward **more stable inner** layers. This is a clean learning example, not the only architecture. Enterprise projects often use dependency inversion: core defines interfaces, adapters implement them, and a composition root wires implementations—still keeping the graph acyclic.

### 3.1. When should you split out a module?

A separate module makes sense when one or more traits hold:

- A public API/contract needs explicit control.
- Isolated testing with minimal test runtime dependencies is desired.
- It has a relatively independent release lifecycle or ownership.
- It requires a build toolchain or plugin tied to a specific artifact type.
- It needs reuse across multiple modules.
- You can clearly state which modules are allowed to depend on it.

Do not split just because a package has a handful of files. Too many tiny modules raise configuration overhead and dependency-graph maintenance costs. Look for boundaries **stable enough** that APIs rarely churn, then measure build/test times to tune.

### 3.2. Public API boundaries

Keep internal classes and private helpers inside `:core` when `:service` does not need them. Use `java-library` for `api`/`implementation` separation so implementation-only dependencies do not leak onto consumers' compile classpaths unnecessarily.

A module must never import classes directly from another module's `src/main/java` via file paths. When an API is needed, declare a **project dependency**; when test fixtures are needed, use Gradle's test fixtures mechanism or a dedicated published test-utility variant.

## 4. Gradle Settings and Project Paths

In root `settings.gradle`:

~~~groovy
rootProject.name = 'module-graph-lab'

include 'core', 'service', 'cli'
~~~

This yields project paths:

~~~text
:
├── :core
├── :service
└── :cli
~~~

`:` is the root project. `:core:test` means **task `test` of project `core`**; `:service:build` is the `build` of `service`. If a module is nested under `features/payment`, declare `include 'features:payment'` to obtain path `:features:payment`.

**A project path is not necessarily a relative file path** when custom `projectDir` mappings or composite builds are used. With the default layout, Gradle maps `:service` to root directory `service/`.

Command to list project paths:

~~~bash
./gradlew projects
~~~

Commands to inspect tasks of a specific module:

~~~bash
./gradlew :core:tasks --all
./gradlew :service:tasks --all
./gradlew :cli:tasks --all
~~~

Avoid assuming a root `build` selector equals `:build`. They are two distinct task selection mechanisms in a multi-project build.

## 5. Two Invocation Modes: Specific Task Path vs. Task Selector

This determines whether “independent execution” actually works as intended.

### 5.1. Running tests of a single module

From the **repository root**:

~~~bash
./gradlew :core:test
./gradlew :service:test
./gradlew :cli:test
~~~

Each command **selects the `test` task of the specified subproject**. Gradle still pulls producer tasks from upstream dependencies when compile/runtime artifacts are needed.

For instance, `:cli:test` may need to prepare `:service:jar` and `:core:jar` or corresponding variant outputs. However, it **does not automatically select `:service:test` and `:core:test`** merely because `:cli` depends on `:service`.

Distinction to remember:

| Action | When Invoking `:cli:test` |
| --- | --- |
| Run `:cli:test` | Yes, if test task has work |
| Compile/prepare `:cli` test classes | Yes, per task graph |
| Prepare production outputs of `:service`/`:core` | Yes, when needed by project dependencies |
| Run `:service:test` | **Not by default** |
| Run `:core:test` | **Not by default** |
| Publish artifacts to repositories | **Not by default** |
| Run `:cli:run` | No |

The exact task graph depends on Gradle version, selected variants, build cache, and applied plugins, so do not assume the exact producer task names remain identical everywhere.

### 5.2. Building a single module

~~~bash
./gradlew :core:build
./gradlew :service:build
./gradlew :cli:build
~~~

`:service:build` selects `service`'s lifecycle `build` task, which in Java projects normally includes `assemble` and `check` (e.g., `jar` and `test`). It can build **`:core`'s production artifacts** needed for compilation/testing, yet does not run all of `:core:check`/`:core:build` by default.

Therefore, when the goal is “all modules must pass tests before release”, run **all build/check tasks** rather than assuming a leaf module's build thoroughly verified upstream modules.

### 5.3. Running all modules via task selector

When standing at the root of a multi-project build:

~~~bash
./gradlew test
./gradlew build
~~~

Under Gradle task selector semantics, `test` from root selects `test` tasks in all subprojects that have them; `build` behaves likewise. This is the **root-level test/build aggregation approach**, distinct from `:cli:test` or `:cli:build`.

An important exception: certain selectors like `help` or `dependencies` have special selection/display behavior to avoid dumping reports for every project. To inspect one module's dependency report, use its full path.

If root **does not apply `java`**, root may lack `:test`/`:build`; nevertheless, task selectors `test` or `build` still select subproject tasks. **Do not replace `./gradlew test` with `./gradlew :test`** if you want all modules tested; `:test` addresses a task in the root project only.

### 5.4. Running multiple targets in one command

~~~bash
./gradlew :core:test :service:test :cli:test
./gradlew :core:build :service:build :cli:build
~~~

Gradle merges the task DAG of all requested targets; shared production dependency tasks do not need to run their actions twice just because multiple consumers request them. Compared to three separate Gradle invocations, a single invocation reduces startup overhead and reuses graph work.

For CI, pick **explicit task paths** when targeting a fixed list of modules, or root selector `test`/`build` when automatically covering every Java module present.

## 6. Complete Demo: Three Java 17 Modules with Independent Tests

We will create a build named `module-graph-lab` with three modules:

~~~text
module-graph-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── core/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/core/NameFormatter.java
│       └── test/java/demo/core/NameFormatterTest.java
├── service/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/service/GreetingService.java
│       └── test/java/demo/service/GreetingServiceTest.java
└── cli/
    ├── build.gradle
    └── src/
        ├── main/java/demo/cli/Main.java
        └── test/java/demo/cli/MainSmokeTest.java
~~~

Root does not need the Java plugin; each module applies its own plugins. The Gradle Wrapper must consist of **valid Gradle-generated files**, not four empty files. The example pins JUnit Jupiter 5.12.0 and JUnit Platform Launcher 1.12.0; Maven Central is required to resolve dependencies the first time. All sources use Java 17 and Groovy DSL.

### 6.1. Root `settings.gradle`

~~~groovy
rootProject.name = 'module-graph-lab'

include 'core', 'service', 'cli'
~~~

This is the sole settings file for the demo. Do not put `subprojects { apply plugin: 'java' }` in root `build.gradle`; each module declares its own plugins and options.

### 6.2. `core/build.gradle`: standalone module with no project dependencies

~~~groovy
plugins {
    id 'java-library'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`java-library` sets up Java source sets, the `api`/`implementation` model, and `test`/`build` tasks. Because core declares no project dependencies, it compiles and tests without service or cli.

`testImplementation` and `testRuntimeOnly` provide JUnit solely for core's tests. When another module declares `implementation project(':core')`, it does not inherit JUnit dependencies used only to test core.

### 6.3. `core/src/main/java/demo/core/NameFormatter.java`

~~~java
package demo.core;

public final class NameFormatter {
    private NameFormatter() {
    }

    public static String normalize(String raw) {
        if (raw == null) {
            return "guest";
        }

        String trimmed = raw.strip();
        return trimmed.isEmpty() ? "guest" : trimmed;
    }
}
~~~

`String.strip()` has existed since Java 11, so it is valid on Java 17. The class requires no external libraries. It is a **minimal API** for consumers and easily unit-tested independently.

### 6.4. `core/src/test/java/demo/core/NameFormatterTest.java`

~~~java
package demo.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class NameFormatterTest {
    @Test
    void stripsSpace() {
        assertEquals("Ada", NameFormatter.normalize("  Ada  "));
    }

    @Test
    void fallsBackForNull() {
        assertEquals("guest", NameFormatter.normalize(null));
    }

    @Test
    void fallsBackForBlank() {
        assertEquals("guest", NameFormatter.normalize("   "));
    }
}
~~~

Run:

~~~bash
./gradlew :core:test
~~~

This runs **core's three JUnit Jupiter tests** without requesting `:service:test` or `:cli:test`. If an assertion fails, the fault is isolated to core—the first benefit of test-bounded modules.

### 6.5. `service/build.gradle`: depending down on core

~~~groovy
plugins {
    id 'java-library'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':core')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`implementation project(':core')` states that service's code needs core **for its implementation to work**, while its public method signatures do not have to expose core types to outside consumers. Gradle resolves `:core`'s variant and producer tasks automatically when compiling service.

Unneeded:

~~~groovy
// Wrong purpose; do not put in the demo build.gradle.
tasks.named('compileJava') {
    dependsOn(':core:build')
}
~~~

That forces all of core's quality/test checks to run and fails to model API/classpath properly.

### 6.6. `service/src/main/java/demo/service/GreetingService.java`

~~~java
package demo.service;

import demo.core.NameFormatter;

public final class GreetingService {
    public String greet(String rawName) {
        return "Hello, " + NameFormatter.normalize(rawName) + "!";
    }
}
~~~

`GreetingService` returns `String`. `NameFormatter` is used **internally inside the implementation**; the public method exposes no `NameFormatter` parameter or return type. Hence `implementation project(':core')` fits.

If a public method on service returned or accepted a public type from core, consider `api project(':core')` in `java-library`: consumers need core's API type on their compile classpath. That is a different model from this demo.

### 6.7. `service/src/test/java/demo/service/GreetingServiceTest.java`

~~~java
package demo.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    private final GreetingService service = new GreetingService();

    @Test
    void greetsNamedUser() {
        assertEquals("Hello, Ada!", service.greet(" Ada "));
    }

    @Test
    void greetsGuest() {
        assertEquals("Hello, guest!", service.greet(null));
    }
}
~~~

This test imports only the service class and JUnit. The core utility is exercised **indirectly** via service logic, yet `:core:test` does not need to run in the same invocation.

Run:

~~~bash
./gradlew :service:test
~~~

Gradle prepares core's upstream production outputs if needed; it does not run core's three unit tests. In CI, to ensure core tests also pass, invoke `:core:test` or the root `test` selector.

### 6.8. `cli/build.gradle`: JVM application using service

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

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':service')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

application {
    mainClass = 'demo.cli.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The Application plugin applies Java support and provides `run`, distributions, and start scripts. `implementation project(':service')` puts service's API and transitive runtime dependencies (core) on `cli`'s runtime classpath.

**No need to add `implementation project(':core')` in cli** because cli does not import core APIs directly; service's runtime implementation gets core transitively. If cli genuinely needs to import core directly, revisit the layer boundary: should cli know about core? If yes, declare the dependency explicitly per design.

### 6.9. `cli/src/main/java/demo/cli/Main.java`

~~~java
package demo.cli;

import demo.service.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String rawName = args.length == 0 ? null : args[0];
        System.out.println(new GreetingService().greet(rawName));
    }
}
~~~

With Java 17, this compiles and runs on a classpath containing cli, service, and core outputs/artifacts.

### 6.10. `cli/src/test/java/demo/cli/MainSmokeTest.java`

~~~java
package demo.cli;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.service.GreetingService;
import org.junit.jupiter.api.Test;

class MainSmokeTest {
    @Test
    void serviceIsAvailableToCli() {
        assertEquals(
            "Hello, Linh!",
            new GreetingService().greet(" Linh ")
        );
    }
}
~~~

This smoke test verifies **cli's test classpath** sees the service API and runtime has core. It avoids hijacking `System.out` or testing CLI side effects; avoid making tests rely on global mutable stdout, especially under parallel test execution.

### 6.11. Running each module independently

From repository root:

~~~bash
./gradlew :core:test
./gradlew :service:test
./gradlew :cli:test
~~~

Expected results when files are right and JUnit resolves:

| Command | Selected Test Class | Test Methods | Upstream Tests Selected Automatically? |
| --- | --- | ---: | --- |
| `:core:test` | `NameFormatterTest` | 3 | No upstream |
| `:service:test` | `GreetingServiceTest` | 2 | **Does not select** `:core:test` |
| `:cli:test` | `MainSmokeTest` | 1 | **Does not select** `:core:test`/`:service:test` |

These test counts apply to the **demo sources**, not general Gradle rules. Invocations will include upstream producer tasks like `:core:compileJava`, `:core:jar`, `:service:compileJava`, or equivalents per selected variants; that work is necessary to run the module's tests.

### 6.12. Running individual builds vs. full build

~~~bash
./gradlew :core:build
./gradlew :service:build
./gradlew :cli:build
~~~

Compared with:

~~~bash
./gradlew build
~~~

Running task selector `build` from root selects `build` tasks across all subprojects that have one. That is the goal for checking **all modules**. A standalone `:cli:build` does not guarantee upstream modules ran all of their unit tests.

You can run:

~~~bash
./gradlew test
~~~

from root to run tests across all three modules per task selector semantics. The demo has **6 test methods** total: 3 in core, 2 in service, and 1 in cli.

### 6.13. Running the application and actual stdout

~~~bash
./gradlew :cli:run
./gradlew :cli:run --args="Linh"
~~~

Aside from Gradle log lines, Java `Main` stdout is respectively:

~~~text
Hello, guest!
~~~

and:

~~~text
Hello, Linh!
~~~

If you run `./gradlew :core:run` or `:service:run`, they **lack a `run` task** by default because they apply only `java-library`. That is an appropriate plugin/task boundary for their module roles, not a configuration error.

### 6.14. Running Java directly with `javac`/`java` to verify API boundaries

The demo's production classes use only the Java standard library. To verify the compile chain manually without JUnit or Gradle, on Linux/macOS from root:

~~~bash
mkdir -p manual-out/core manual-out/service manual-out/cli

javac -encoding UTF-8 -d manual-out/core \
    core/src/main/java/demo/core/NameFormatter.java

javac -encoding UTF-8 \
    -cp manual-out/core \
    -d manual-out/service \
    service/src/main/java/demo/service/GreetingService.java

javac -encoding UTF-8 \
    -cp "manual-out/core:manual-out/service" \
    -d manual-out/cli \
    cli/src/main/java/demo/cli/Main.java

java -cp "manual-out/core:manual-out/service:manual-out/cli" \
    demo.cli.Main Linh
~~~

Exact stdout of the final `java` command:

~~~text
Hello, Linh!
~~~

This experiment demonstrates the **core → service → cli** ordering and which compiled outputs each classpath needs. It does not replace Gradle, since real projects have third-party dependencies, generated sources, resources, JUnit, and Gradle task caching.

On Windows PowerShell, create the three directories `manual-out/core`, `manual-out/service`, and `manual-out/cli` first, and use `;` to separate classpath entries instead of `:`. `javac` on the shell requires JDK 17 on `PATH`; Gradle toolchains do not modify your terminal's `PATH`.

### 6.15. Do not try to build subprojects as standalone repositories

“Can run `:service:test` independently” means **selecting the service test task from the shared root Gradle build**. It does not mean copying `service/` alone to another machine will build without `settings.gradle` and the `:core` dependency. There are three levels:

| Level | Meaning | Supported by Demo? |
| --- | --- | --- |
| **Independent task selection** | Invoke `:service:test` or `:service:build` individually from root | Yes |
| **Build logic ownership** | Each module owns its plugins/deps/test tasks | Yes |
| **True repository isolation** | Module builds after extraction to a separate repo using published deps / composite build | Not automatic; requires migration |

When repository isolation is required, publish `:core` as a Maven module and have service consume a stable coordinate/version, or use composite builds with proper dependency substitution. Do not advertise a subproject referencing `project(':core')` as extractable without changes.

## 7. Reading the Actual Graph and Catching Unintended Coupling

### 7.1. `projects` shows the project hierarchy, not dependency edges

~~~bash
./gradlew projects
~~~

You will see `:core`, `:service`, and `:cli`, yet **do not infer from listing order** that cli depends on service. Use per-project dependency reports to inspect classpath relationships.

### 7.2. `dependencies` and `dependencyInsight`

~~~bash
./gradlew :service:dependencies --configuration compileClasspath
./gradlew :cli:dependencies --configuration runtimeClasspath
./gradlew :cli:dependencies --configuration testRuntimeClasspath
~~~

In `:service:compileClasspath`, you will see the project dependency on `:core`. In `:cli:runtimeClasspath`, the transitive runtime relationship to `:service` and `:core` appears per variant metadata.

To investigate a specific dependency:

~~~bash
./gradlew :cli:dependencyInsight \
    --dependency core \
    --configuration runtimeClasspath
~~~

`dependencyInsight` explains why a dependency/variant was selected. It is **not a task graph viewer**. Distinguishing module dependencies from the task graph is fundamental when debugging “why did Gradle build that other module?”.

### 7.3. `--dry-run` to inspect the task execution graph without executing actions

~~~bash
./gradlew :core:test --dry-run
./gradlew :service:test --dry-run
./gradlew :cli:test --dry-run
./gradlew :cli:build --dry-run
./gradlew test --dry-run
~~~

Observations:

- `:core:test` does not select service or cli tasks.
- `:service:test` may select core production tasks, **not** core tests.
- `:cli:test` may select service/core production tasks, **not** upstream tests.
- `:cli:build` is solely cli's build goal plus its production dependency closure.
- Root selector `test` selects tests across all three modules.

`--dry-run` only plans the graph and **executes no task actions**; it may show `SKIPPED` for every task in dry-run output. Never use it as proof that JUnit tests passed.

### 7.4. `--info` to understand why a task reran

~~~bash
./gradlew :cli:test --info
./gradlew :service:build --info
~~~

`--info` reveals whether a task was `UP-TO-DATE`, `NO-SOURCE`, restored `FROM-CACHE`, or had to run due to changed inputs/classpaths. Per-module test reports are normally at:

~~~text
core/build/reports/tests/test/index.html
service/build/reports/tests/test/index.html
cli/build/reports/tests/test/index.html
~~~

`:cli`'s test report does not automatically aggregate `:service`/`:core` results. If CI wants a unified report, use proper test report aggregation rather than copying HTML folders arbitrarily.

### 7.5. Further narrowing test scope

Target a single test class:

~~~bash
./gradlew :core:test --tests 'demo.core.NameFormatterTest'
./gradlew :service:test --tests 'demo.service.GreetingServiceTest'
./gradlew :cli:test --tests 'demo.cli.MainSmokeTest'
~~~

`--tests` is a Gradle `Test` task filter, not automatic module decomposition. If the pattern matches no class/method, Gradle may report no tests found; verify Java packages and source sets.

## 8. `api`, `implementation`, and Compile Classpath Leakage

With `java-library`:

- `api project(':core')`: consumers of service see core's API types at compile time; use when service's public API **exposes core types**.
- `implementation project(':core')`: service uses core internally without exposing core as part of its public compile API; core still joins the runtime dependency closure.
- `compileOnly`: needed only at compile time; not added to runtime automatically.
- `runtimeOnly`: needed only at runtime.
- `testImplementation`: dependencies for test compilation and runtime only.
- `testRuntimeOnly`: dependencies for test runtime only.

### 8.1. When should you switch to `api`?

Demo service:

~~~java
public String greet(String rawName)
~~~

exposes only `String`, so `implementation project(':core')` is the right choice. In another design, suppose core had a type `GreetingResult` and service's public API had:

~~~java
// Architectural snippet example, not part of runnable demo source.
public GreetingResult createGreeting(String rawName)
~~~

with `GreetingResult` living in `:core`. Then consumers must know the core type to compile. Service should consider `api project(':core')`, or redesign its API to avoid leaking core-specific contracts. Never turn all `implementation` deps into `api` just because “then it compiles”: that widens compile classpaths and increases coupling.

### 8.2. Classpath size and build avoidance

Overusing `api` inflates transitive compile classpaths, forcing many downstream modules to recompile or recheck when upstream public APIs change. Using `implementation` for internal dependencies limits ABI propagation and leverages **compilation avoidance** where applicable.

Do not promise “with `implementation`, core is never built”: service runtime still needs core's artifact. Changes in core can trigger service tests to rerun when runtime classpath inputs change, even if service Java sources skip recompilation.

### 8.3. Avoid file-based dependencies pointing to another module's outputs

Example **not to use**:

~~~groovy
dependencies {
    implementation files('../core/build/libs/core.jar')
}
~~~

This depends on JAR filenames and pre-existing files on disk, loses variant/transitive dependency metadata, and may fail to build the producer automatically. A Gradle project dependency:

~~~groovy
dependencies {
    implementation project(':core')
}
~~~

is far better inside the same multi-project build. If `:core` resides in an external repository, use published Maven coordinates or a composite build with dependency substitution.

## 9. Separating Test Dependencies from the Production Graph

An independently testable module should have its **own test sources and test dependencies**:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The JUnit framework belongs only in the module's test runtime; do not place it in `api` or `implementation` of a production library unless its business API actually requires it. When service tests need fakes/stubs, put them in `service/src/test/java` or use properly designed fixtures modules/contracts.

### 9.1. Do not reference `core/src/test/java` directly

Common mistake:

~~~groovy
// Do not paste into project: direct coupling to another module's test sources.
sourceSets {
    test {
        java.srcDirs += '../core/src/test/java'
    }
}
~~~

This mixes test sources, causes duplicate test compilation/execution, and blurs namespace/ownership. When multiple modules need shared **test data builders**, use the **Java Test Fixtures plugin**.

### 9.2. Test fixtures are a dedicated dependency variant

Snippet for `:core` when sharing test utilities:

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}

dependencies {
    testFixturesImplementation 'org.junit.jupiter:junit-jupiter-api:5.12.0'
}
~~~

Standard test fixture sources reside at:

~~~text
core/src/testFixtures/java/
core/src/testFixtures/resources/
~~~

Consumer `:service` can consume them via:

~~~groovy
dependencies {
    testImplementation testFixtures(project(':core'))
}
~~~

This is an **extension pattern**, not part of the three-module runnable demo (the demo has no test fixtures files). The Java Test Fixtures plugin creates a dedicated variant for fixtures, eliminating copy-pasted test source directories. Expose a fixture contract only when genuinely shared; never turn all of core's internals into a public testing API.

If core's `testFixtures` code imports JUnit types in the fixture's **public API**, consider `testFixturesApi` instead of `testFixturesImplementation`; the scope must match what consumers need to compile. If JUnit is used only inside fixture implementations, keep the narrower scope.

### 9.3. Integration tests are not upstream unit tests

You can organize:

~~~text
core/src/test/java/          unit tests of core
service/src/test/java/       unit tests of service
cli/src/test/java/           smoke tests of CLI
integration-tests/           cross-module scenarios
~~~

If integration tests require real service and core, create an `:integration-tests` module with appropriate dependencies or a dedicated JVM Test Suite. **Do not attach expensive integration tests to `:core:test`** if you want core tests to remain fast and independent.

Requiring `:integration-tests:test` to build production outputs of cli, service, and core makes complete sense—that is the **integration boundary**. Define a separate task/lifecycle and run it per CI policy rather than turning every `:core:test` into a system-wide end-to-end test.

## 10. CI: Narrow Scope While Guaranteeing Repository-Wide Quality

A multi-module project typically needs two execution levels:

1. **Fast feedback**: test/build the edited module plus its required dependencies.
2. **Full verification**: test/build all modules to catch propagating regressions, especially on protected branches and releases.

Command patterns:

| Scenario | Command |
| --- | --- |
| Edited core logic, want fast core unit tests | `./gradlew :core:test` |
| Edited service, want to test service | `./gradlew :service:test` |
| Edited CLI, want CLI smoke tests | `./gradlew :cli:test` |
| Merging to main, run all modules | `./gradlew build` |
| Run only all unit tests | `./gradlew test` |
| Inspect task closure before optimizing CI | `./gradlew :cli:test --dry-run` |
| Release CI requiring explicit all-checks | `./gradlew :core:check :service:check :cli:check` |
| Run CLI and verify stdout | `./gradlew :cli:run --args="Linh"` |

**Important warning:** running only `:core:test` after changing core's public API does not guarantee service or cli still compile or pass their tests. API changes can break downstream consumers. Selective CI requires **dependency-graph impact analysis**, not merely testing the “changed” module.

### 10.1. Computing the affected module set

Given graph:

~~~text
:cli  → :service → :core
~~~

If you modify:

- **`:cli`**: normally only `:cli` and integration scenarios depending on CLI are affected.
- **`:service`**: `:service` and `:cli` tests may be affected because cli uses service.
- **`:core`**: `:core`, `:service`, and `:cli` may all be affected.

The **affected test set** is typically the changed module plus its **reverse dependents** (modules higher up using it), not the downstream-to-upstream dependency closure. Conversely, the **task producer closure** when running tests for one module traverses **down into upstream dependencies** to prepare artifacts. Those two directions are opposites.

For example, when core changes, a conservative CI strategy is:

~~~bash
./gradlew :core:test :service:test :cli:test
~~~

If only CLI's Java `main` changed, running `:cli:test` may suffice for fast PR feedback, while protected branch policies still require a full build.

### 10.2. Never build naive “changed directory = only test that directory” heuristics without ABI awareness

A small change in core can alter public methods, exceptions, semantics, or resource behavior; service/cli tests are needed to catch regressions. Conversely, a comment-only edit might not require all tests. Reliable impact analysis needs the dependency DAG, paths, ABI changes, and release policy.

Without reliable impact-analysis tooling, prefer full verification on protected branches; never trade away correctness just to shave a few CI minutes.

### 10.3. One invocation can cost less than multiple invocations

The command:

~~~bash
./gradlew :core:test :service:test :cli:test
~~~

can outperform three separate CI steps on the same machine by sharing the Gradle Daemon, configuration phase, and task graph. On the other hand, splitting jobs by module can isolate logs and run CI jobs in parallel; balance machine cost, artifact caching, and dependencies.

Do not pass `--parallel` expecting magic speedups: it only runs independent tasks concurrently, still obeys the DAG, and is bounded by workers and memory. Benchmark real performance before making it mandatory.

## 11. Understanding the Task Graph and Execution Outcomes

Being in the task graph does not mean a task's actions will re-execute:

| Status | Meaning | Example |
| --- | --- | --- |
| `UP-TO-DATE` | Inputs/outputs and history unchanged | `:core:compileJava` when Java sources/classpath didn't change |
| `NO-SOURCE` | Task has no matching source inputs | `processResources` when no resource files exist |
| `FROM-CACHE` | Cacheable task output restored from Build Cache | Compiled classes from cache |
| `SKIPPED` | Action skipped by condition/rule; dry-run also skips actions | `onlyIf` false or dry-run |
| `FAILED` | Task did not complete successfully | JUnit assertion failure, Java compile error |

**Build Cache** reuses outputs of tasks with matching cache keys. **Configuration Cache** reuses the configured state/task graph. Both differ from the **dependency cache**, which stores JARs/metadata downloaded from Maven Central.

### 11.1. How are upstream production tasks reused?

When running:

~~~bash
./gradlew :service:test
./gradlew :cli:test
~~~

on the second run, many upstream tasks become `UP-TO-DATE` instead of recompiling. That is proper behavior. Do not force `clean` before every test run “just to be sure” modules built; doing so destroys incremental/up-to-date gains.

### 11.2. Gradle does not guarantee all projects are tested when a leaf task is chosen

For example:

~~~bash
./gradlew :cli:build
~~~

can succeed even while `:core:test` contains a failing assertion **that was not selected in that invocation**. That is why **module-level verification** must be distinguished from **repository-wide verification**; it is not a Gradle bug.

Do not fix this by adding `dependsOn(':core:build')` to every downstream build: that introduces cross-project coupling and scales poorly. Use a root task selector or dedicated CI target to run all tests.

## 12. Reducing Build Logic Coupling Across Projects

Each subproject should declare its plugins, repositories, dependencies, and task configurations within its own scope or through an explicitly applied **convention plugin**.

### 12.1. Problems with `allprojects`/`subprojects` mutating state

Example:

~~~groovy
// Anti-pattern in scaling build logic:
subprojects {
    tasks.named('test') {
        useJUnitPlatform()
    }
}
~~~

This both assumes every subproject has a `test` task and performs **cross-project configuration** from root. It can hinder Isolated Projects and parallel configuration as projects scale.

Package Java conventions into reusable plugins like `company.java-library-conventions` or `company.java-test-conventions`, then let **each module apply them to itself**. Shared policy stays centralized without reading or mutating another project's mutable state.

### 12.2. Convention plugins instead of long-term copy–paste

Architectural **snippet example**, not part of the three-module runnable demo:

~~~text
build-logic/
  build.gradle
  src/main/groovy/company.java-library-conventions.gradle
core/build.gradle
service/build.gradle
cli/build.gradle
~~~

`build-logic/build.gradle` can apply `groovy-gradle-plugin`; root `settings.gradle` uses `pluginManagement { includeBuild('build-logic') }`, and core/service apply the convention plugin. Conventions can centralize the Java 17 toolchain, JUnit versions, and `useJUnitPlatform()`.

In the initial demo, the three `build.gradle` files repeat a few lines so learners **clearly see each module's independence**. Moving to production, extract duplication into tested convention plugins rather than copy–pasting indefinitely.

### 12.3. Isolated Projects and Configuration Cache

Gradle provides **Isolated Projects** (support level and scope can vary by version). When enabled, build logic in one project cannot arbitrarily read or mutate another project's mutable state during configuration. That is why convention plugins and declarative project dependencies generally fit better than root scripts reaching across modules.

**Do not claim** every Gradle version has identical Isolated Projects support or enables it by default. Consult the documentation for your Gradle distribution, check `--version` and migration guides, and test gradually. Do not confuse isolated project configuration with running module test tasks independently.

### 12.4. Do not use `evaluationDependsOn` to patch module wiring

If one project inspects another project's properties just to locate a JAR path, migrate to a **project dependency / outgoing variant** or shared convention plugin. `evaluationDependsOn` forces configuration ordering rather than supplying dependency metadata and can break configuration isolation.

Similarly, accessing `project(':core').tasks.getByName('jar')` from cli's script to grab an output is tight coupling; prefer `implementation project(':core')` or a dedicated artifact/variant when a consumer needs a special output.

## 13. Designing Acyclic Graphs and Verifying Boundaries

### 13.1. Detecting cycles

Suppose:

~~~text
:core → :service → :cli → :core
~~~

Here a cycle prevents a valid build ordering. If core needs an interface implemented by service, place the **interface/contract** inside core (or a pure API module), have service implement it, and have cli wire service—never force core to depend on service implementations.

A common refactor:

~~~text
          :cli
            |
            v
        :service
            |
            v
        :core-api
~~~

with adapter implementations placed in outer modules per the architecture. Ensure the project dependency graph stays acyclic.

### 13.2. Do not turn `common` into a “god module”

If every module adds `implementation project(':common')`, and `common` accumulates database, Spring, UI helpers, logging, HTTP, and domain logic, `common` becomes a tight-coupling choke point. Any edit invalidates many downstream classpaths and tests.

Only extract shared libraries when they have **clear contracts, minimal dependencies, and an owner**. If a tiny helper is used in just one module, keep it in that module instead of dumping everything into `common`.

### 13.3. Module independence vs. microservices independence

The three Gradle subprojects in the demo remain **one build and one repository**. Having `:core`, `:service`, and `:cli` does not make them three independently deployable microservices. Deployment boundaries, runtime network boundaries, and release ownership require separate design. Use precise terminology to avoid turning every module into an overcomplicated service.

## 14. When to Use a Composite Build

A multi-project build uses:

~~~groovy
include 'core', 'service', 'cli'
~~~

to declare subprojects inside one Gradle build. When you have **two independent Gradle builds**, you can use a **composite build**:

~~~groovy
includeBuild('../shared-library')
~~~

This is an excerpt from another build's `settings.gradle`, not the main demo file. Composite builds support dependency substitution from published module coordinates to an included source build where appropriate, letting separate repositories/builds develop together while retaining separate build identities.

Do not arbitrarily replace every `project(':core')` with `includeBuild`: that addresses a different build boundary requiring coordinate matching, plugin management, and proper dependency substitution. Use composite builds only when separate builds genuinely pay off.

## 15. Diagnostic Workflow When Testing One Module Runs Too Much

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `:cli:test` triggers `:core:jar`/`:service:jar` | Project dependencies need production artifacts | **Normal**; verify expected variants |
| `:cli:test` triggers `:core:test` | Manual task wiring or dependency on upstream `build` | Check `dependsOn`/custom plugins; stop forcing upstream tests unless required |
| `:service:test` fails on core compile error | Service needs core artifact; upstream source fails to compile | Fix core or adjust contract |
| `:cli:build` passes while `:core:test` fails separately | Invoked only leaf build, skipping upstream verification | Full CI verification should use root selector `build` |
| Root `test` runs all tests | Task selector from root | Use `:module:test` for a single module |
| `:test` not found | Root has no `test` task | Use `test` or `:module:test` |
| `:cli:test` cannot find `GreetingService` | Missing `implementation project(':service')` | Declare project dependency and check `compileClasspath` |
| `GreetingService` runs but lacks core at runtime | Broken dependency wiring or excluded core variant | Inspect `:cli:runtimeClasspath`/`:service:runtimeClasspath` |
| Circular task dependency error | Cycle in project/module dependencies or task `dependsOn` | Draw the graph, extract contracts, remove reverse edge |
| Module cannot see JUnit | JUnit declared only in another module | Declare `testImplementation` in the module being tested |
| New module lacks `test` task | Java/test plugin not applied | Check `plugins` of the module and `tasks --all` |
| `:cli:run` does not exist | `application` not applied in cli | Apply Application plugin and set `mainClass` |
| Duplicated tests across modules | Copied test source directories across modules | Extract test fixtures; never share `src/test` manually |
| Gradle builds slowly because `clean` always runs | Loses incremental/up-to-date gains | Clean only when justified |
| Cross-project configuration warning | Root script reads/mutates subproject state | Use convention plugins per Isolated Projects guidelines |
| `--parallel` brings no speedup | DAG is too linear or lacks workers/memory | Profile task graph, reduce coupling, widen independent branches |
| Modules split yet APIs leak widely | `api` used for every dependency | Keep `implementation` for internal deps |
| Consumer works only after manually copying JAR | `files('../...jar')` used instead of project dependency | Use outgoing variants or `project(':...')` |
| One module's test report mixes into another's | Shared output folder or test source sets | Give each module its own `build/` and reports |
| CI picks modules by changed directory and misses regressions | Lacks reverse-dependency impact analysis | Test dependent modules too, and run full gate on protected branches |

### 15.1. Step-by-step debugging

~~~text
1. Does settings.gradle include the modules properly?
                  |
                  v
2. Are implementation/api/testImplementation declared with the right project paths?
                  |
                  v
3. Does ./gradlew projects show the expected project hierarchy?
                  |
                  v
4. What do :module:dependencies --configuration compileClasspath/runtimeClasspath show?
                  |
                  v
5. Which tasks are scheduled by :module:test --dry-run?
                  |
                  v
6. Are those upstream tasks artifact producers or upstream test/check tasks?
                  |
                  v
7. Why did a task rerun? --info, UP-TO-DATE, FROM-CACHE?
                  |
                  v
8. Did you invoke a local-module target or repo-wide verification?
~~~

## 16. Advanced Practice and Self-Assessment Questions

### Exercise 1 — distinguishing project graph and task graph

**Question:** Why can `./gradlew :service:test` execute `:core:compileJava` without executing `:core:test`?

**Answer:** `service` consumes core's production artifact via `implementation project(':core')`. Gradle needs core's producer tasks for service's test classpath, yet there is no task dependency from service's tests to core's tests. Core's tests are a **separate verification goal**.

### Exercise 2 — editing core, which modules can be affected?

Graph `:cli → :service → :core`. Changing core's public API can break compilation/runtime in service and cli. The full impact set includes all three; running only `:core:test` does not guarantee downstream compatibility.

### Exercise 3 — how to run only the CLI smoke test?

~~~bash
./gradlew :cli:test --tests 'demo.cli.MainSmokeTest'
~~~

Gradle still prepares service/core production artifacts when needed. It does not run the test suites of service and core.

### Exercise 4 — testing all modules from root

~~~bash
./gradlew test
~~~

Selects tests across subprojects. In the demo, this covers 6 test methods total—unlike `./gradlew :cli:test`.

### Exercise 5 — intentionally introducing a cycle

Add `implementation project(':cli')` into `core/build.gradle` and observe the failure or cycle diagnostics when the task graph resolves. Fix by restoring the original dependency direction; never use `mustRunAfter` to hide a logical cycle.

### Exercise 6 — choosing `api` vs. `implementation`

`GreetingService.greet(String)` returns `String` while using `NameFormatter` inside the method body: choose **`implementation project(':core')`**. If a public method exposed a type from core's package, revisit the API boundary or use **`api project(':core')`**.

### Exercise 7 — testing JUnit dependency scoped only to core

Remove `testImplementation` from service and run `:service:test`. Service test sources cannot find `org.junit.jupiter.api.Test`, even though core has JUnit. Why? Because core's test-specific dependencies do not automatically enter service's test compile classpath.

### Exercise 8 — why not use `:core:build` as a dependency of `:service:compileJava`?

Because it forces packaging, tests, and checks of core just to compile service—adding unnecessary work and failing to model API/classpaths properly. Declare `project(':core')` in a dependency configuration instead.

### Exercise 9 — verifying demo stdout

~~~bash
./gradlew :cli:run --args="Linh"
~~~

The Java program prints exactly `Hello, Linh!`. Without args, it prints `Hello, guest!`. Task `:cli:run` comes from the Application plugin; `:core:run` and `:service:run` do not exist by default.

### Exercise 10 — when to use test fixtures?

When service/cli tests need **shared, stable test data builders/helpers** from core, apply `java-test-fixtures` in core and use `testImplementation testFixtures(project(':core'))` in consumers. Avoid copying `core/src/test/java` into other modules.

### Exercise 11 — CI changed-files heuristic

If a PR touches only `core/src/main/java`, should CI run only `:core:test` by default? No. Core is an upstream dependency of service and cli, so reverse dependents must be assessed; protected branches should run full verification.

### Exercise 12 — module works yet `./gradlew :test` fails

The demo root does not apply the Java plugin, so there is no root task `:test`. Use `./gradlew test` (selector across subprojects) or `./gradlew :core:test` (single module). The leading colon specifies the project path.

### Exercise 13 — comparing Module Graph and Compile Classpath

`:cli` declares only `implementation project(':service')`; because service declares `implementation project(':core')`, cli **does not see core's API on its compile classpath by default** since core is an implementation detail of service. However, cli's runtime classpath still contains core so `GreetingService` can run.

### Exercise 14 — design criteria when splitting modules further

Suppose you want to split `:service` into `:greeting-service` and `:account-service`. First define contracts, ownership, and dependency directions, avoiding mutual circular dependencies between the two service modules. Then update `settings.gradle`, dependencies, tests, CI task paths, and artifact publishing policies.

## 17. Checklist for Designing Multi-Project Builds with Independent Tests and Builds

1. Does every module have clear responsibilities, a public API, and an owner?
2. Is the project dependency graph directed and acyclic?
3. Does `settings.gradle` `include` proper project paths without treating include order as dependencies?
4. Do modules use `project(':module')` dependencies instead of directly grabbing each other's JAR/output files?
5. Are `api`/`implementation` chosen based on public ABI boundaries rather than over-exposing dependencies?
6. Does every Java module declare its own `java-library`/`application`, toolchain, test framework, and `test`/`build` tasks?
7. Does `:module:test` run **that module's tests** while pulling only necessary upstream production tasks?
8. Does `:module:build` avoid unintentionally running all upstream `build`/`test` tasks due to improper custom `dependsOn`?
9. Is the root selector `test`/`build` used for repository-wide verification without confusing it with `:test`/`:build`?
10. Do modules avoid importing/copying each other's `src/test`, using dedicated test fixtures variants when shared?
11. Are integration tests isolated into their own target when covering cross-module scenarios?
12. Can you inspect the task graph via `--dry-run` and dependencies via `dependencies --configuration`?
13. When an upstream API changes, does CI verify reverse dependents?
14. Is shared build logic packaged into convention plugins instead of mutating state cross-project via `subprojects { }`?
15. Are Gradle Wrapper and Java 17 toolchain consistent across dev and CI?
16. Have you distinguished task selection independence from true repository/build isolation?
17. Is parallel execution benchmarked while preserving declared dependencies and inputs/outputs?
18. Are Build Cache and Configuration Cache treated as optimizations rather than substitutes for quality verification?

## 18. Official Gradle Documentation

- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html): root task selectors, project paths, and fully qualified task names.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): settings `include`, project hierarchy, and build lifecycle.
- [Gradle — Declaring Dependencies Between Subprojects](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): project dependencies and variant-aware artifact producers.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `:subproject:task`, task selectors, `--dry-run`, `--info`.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api` vs. `implementation` and consumer classpaths.
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `mainClass`, and runtime classpath.
- [Gradle — Java Test Fixtures Plugin](https://docs.gradle.org/current/userguide/java_testing.html#sec:java_test_fixtures): `testFixtures` variants and sharing test helpers.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): organizing integration test suites.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): convention plugins and `build-logic`.
- [Gradle — Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html): project isolation and configuration constraints.
- [Gradle — Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): reusing valid task outputs.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): reusing configuration/task graph state.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): combining multiple independent Gradle builds.