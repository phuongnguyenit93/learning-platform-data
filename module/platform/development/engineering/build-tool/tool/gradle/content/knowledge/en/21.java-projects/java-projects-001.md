# Java plugin and standard task graph of a Java project in Gradle

## 1. Overview and Objectives

Gradle is a **task graph**-based build system, not a list of commands executed in the order written in a file. When applying the Java plugin, Gradle automatically creates tasks to compile Java code, process resources, compile and run tests, package a JAR, and group work into lifecycle tasks.

In Groovy DSL `build.gradle`, you only need:

~~~groovy
plugins {
    id 'java'
}
~~~

`java` is a **core plugin** bundled with the Gradle distribution; there is no need to declare a separate plugin version. The Java plugin creates two standard source sets `main` and `test`, the required dependency configurations, and tasks such as `compileJava`, `processResources`, `classes`, `jar`, `compileTestJava`, `processTestResources`, `testClasses`, `test`, `javadoc`, `clean`, `assemble`, `check`, and `build`.

After this lesson, readers will be able to:

1. Read the dependency graph between Java tasks and know which task to run to compile, test, or produce an artifact.
2. Distinguish between tasks that **execute an action** and **lifecycle/aggregate** tasks.
3. Understand the `src/main` and `src/test` structure along with the outputs in `build/`.
4. Create a Java 17 project with JUnit Jupiter tests using Groovy DSL and the Gradle Wrapper.
5. Use `tasks --all`, `--dry-run`, `help --task`, and `--info` to inspect the graph.
6. Explain `UP-TO-DATE`, `NO-SOURCE`, `FROM-CACHE`, `SKIPPED`, and the impact of `clean`.
7. Extend the task graph with `tasks.named` and `TaskProvider` without creating wrong dependencies.

This lesson belongs to the **Java Projects** section in **Gradle Build Tool**. All `./gradlew` commands are for Linux/macOS; in Windows PowerShell use `.\gradlew.bat`. The demo requires a real Wrapper, a Gradle version compatible with JDK 17, an available Java 17 toolchain or a valid resolver, and Internet access to download JUnit if not already cached.

## 2. What does the Java plugin actually provide?

The Java plugin adds a **build model**, not just automatic compiler invocation:

| Component | Role |
| --- | --- |
| `java { }` extension | Java toolchain, compatibility, packaging conventions |
| `sourceSets.main` | Production code and production resources |
| `sourceSets.test` | Test code and test resources |
| `implementation`, `compileOnly`, `runtimeOnly` | Dependency declaration buckets for main |
| `testImplementation`, `testRuntimeOnly` | Dependency declaration buckets for test |
| `compileClasspath`, `runtimeClasspath` | Resolvable classpaths of main |
| `testCompileClasspath`, `testRuntimeClasspath` | Resolvable classpaths of test |
| `compileJava`, `processResources` | Compile/copy main inputs |
| `compileTestJava`, `processTestResources` | Compile/copy test inputs |
| `jar`, `test`, `javadoc` | Package, run tests, generate documentation |
| `classes`, `testClasses`, `assemble`, `check`, `build` | Tasks aggregating related work |

The plugin also applies foundational capabilities from the Base plugin. These task/file input conventions allow Gradle to know which parts need recompilation when files change.

**There is no `run` task by default.** The standard Java plugin builds a JAR and runs tests, but does not automatically know which class is the application entry point. If the project is an application with `main(String[])` and you want a `run` task, start scripts, and distributions, use the `application` plugin. If it is a library that needs to expose API dependencies, use the `java-library` plugin and configure `api`/`implementation` appropriately.

| Plugin | Common goal | Additional capabilities |
| --- | --- | --- |
| `java` | Java code, tests, and JAR | Standard compile/test/package graph |
| `java-library` | Java library for other projects to consume | API/implementation separation, `api` |
| `application` | JVM application to run/distribute | `run`, start scripts, distribution tasks |

`application`/`java-library` build on top of the Java plugin foundation; you should not rebuild all their specialized tasks manually just because you already have `java`.

## 3. Source sets and convention-based layout

By default, the Java plugin uses:

~~~text
project-root/
├── settings.gradle
├── build.gradle
└── src/
    ├── main/
    │   ├── java/
    │   │   └── ... Java production sources
    │   └── resources/
    │       └── ... production resources
    └── test/
        ├── java/
        │   └── ... JUnit/TestNG Java tests
        └── resources/
            └── ... test resources
~~~

| Path | Processed by | Default output |
| --- | --- | --- |
| `src/main/java` | `compileJava` | `build/classes/java/main` |
| `src/main/resources` | `processResources` | `build/resources/main` |
| `src/test/java` | `compileTestJava` | `build/classes/java/test` |
| `src/test/resources` | `processTestResources` | `build/resources/test` |

`sourceSets.main.output` is a collection combining compiled classes and processed resources of main. `sourceSets.test.output` corresponds to test. A project with Java and other JVM language plugins may contain additional output directories, so Gradle recommends using source set outputs rather than hardcoding a single path.

A project **does not need all four directories to exist up front**. If `src/main/resources` does not exist, `processResources` typically shows `NO-SOURCE`; that is not a build failure by default. Similarly, when there is no Java test source, test-related tasks may have no source or skip their actions.

For example, if you want a custom layout:

~~~groovy
// Snippet only for changing layout; do not paste together with the standard demo
// unless you have moved the source files.
sourceSets {
    main {
        java {
            srcDirs = ['src/product/java']
        }
        resources {
            srcDirs = ['src/product/resources']
        }
    }
}
~~~

After changing `srcDirs`, the `compileJava` task still compiles the main source set, but reads inputs from the new location. There is no need to configure source sets if the project already follows the standard convention.

## 4. Standard tasks: types and dependency relationships

| Task | Type/role | Work | Key relationships |
| --- | --- | --- | --- |
| `compileJava` | `JavaCompile` | Compiles `main` Java | Tasks providing compile classpath, if any |
| `processResources` | `ProcessResources` | Copies `main` resources | Resource sources and related provider tasks |
| `classes` | Aggregate | Prepares main compiled classes and resources | **`compileJava`, `processResources`** |
| `jar` | `Jar` | Packages main output into production JAR | **`classes`** |
| `compileTestJava` | `JavaCompile` | Compiles `test` Java | **`classes`** and test compile classpath producers |
| `processTestResources` | `Copy` | Copies test resources | Test resource inputs |
| `testClasses` | Aggregate | Prepares compiled test classes and resources | **`compileTestJava`, `processTestResources`** |
| `test` | `Test` | Runs tests using test runtime classpath | **`testClasses`** and runtime classpath producers |
| `javadoc` | `Javadoc` | Generates API documentation | **`classes`** |
| `clean` | `Delete` | Deletes the project build directory | Not automatically a dependency of `build` |
| `assemble` | Lifecycle | Prepares artifacts | **`jar`** in a standard Java project |
| `check` | Lifecycle | Runs verification group | **`test`** in a standard Java project |
| `build` | Lifecycle | Packaging + verification | **`assemble`, `check`** |

Tasks of type `JavaCompile`/`Jar`/`Test` perform actual actions. `classes`, `testClasses`, `assemble`, `check`, and `build` are **lifecycle/aggregate tasks**: fundamentally they depend on other tasks and do not compile or package again on their own.

Saying `compileTestJava` depends on `classes` means **test compilation is allowed to use the compiled main classes and appropriate resources**. It does not mean a test JAR must be created first. For a classpath containing a dependency from another project, the graph may add the `jar` task of that other project, not always of the current project.

### 4.1. How is the standard task graph drawn?

Direction from parent task down to tasks that must complete first:

~~~text
build
├── assemble
│   └── jar
│       └── classes
│           ├── compileJava
│           └── processResources
└── check
    └── test
        └── testClasses
            ├── compileTestJava
            │   └── classes
            └── processTestResources

javadoc
└── classes

clean (standalone task, not invoked automatically by build)
~~~

This is a **simplified diagram** for learning; each `classes` node is actually **the same task**, not two copies running twice. Task dependencies arising from project dependencies, file inputs, and other plugins can extend the graph.

Several important rules:

- **`build` depends on both `assemble` and `check`.** A standard Java build both prepares the JAR and runs unit tests.
- **`assemble` does not run `test` by default.** Choose `assemble` to produce artifacts, but do not treat that result as a substitute for test verification.
- **`check` does not package the JAR by default.** Choose `check` to run verification checks (in the standard Java plugin, this includes `test`).
- **`jar` does not run unit tests by default.** It takes main output from `classes`.
- **`test` does not require the current project's own JAR by default.** It needs test classes/resources and the main/test runtime classpath.
- **`javadoc` is not invoked by `build` by default in the standard Java plugin**, even though it is a useful task for generating documentation.
- **`clean` does not run automatically before `build`**, because doing so would defeat Gradle's incremental/up-to-date benefits.

### 4.2. The task graph is a DAG, not a fixed linear order

The graph guarantees that **dependent tasks are ready in the right order**; it does not promise that all independent tasks will be printed in a single fixed sequence. `compileJava` and `processResources` are two branches preparing `classes`; they do not need to be ordered in a fixed sequence unless build logic adds a relationship.

If parallel execution is enabled or there are multiple modules, how tasks are scheduled also depends on parallelizability, worker limits, and task relationships. Do not write scripts relying on an incidental order observed in one `--info` run.

### 4.3. Which task should you choose for your goal?

| You want to | Command | Runs tests by default? | Produces main JAR by default? |
| --- | --- | --- | --- |
| Compile main Java | `./gradlew compileJava` | No | No |
| Prepare main classes/resources | `./gradlew classes` | No | No |
| Package main JAR | `./gradlew jar` | No | Yes |
| Prepare artifacts | `./gradlew assemble` | No | Yes |
| Run unit tests | `./gradlew test` | Yes | Not by default |
| Run checks | `./gradlew check` | Yes | Not by default |
| Full build | `./gradlew build` | Yes | Yes |
| Generate API docs | `./gradlew javadoc` | No | Not by default |
| Clean outputs | `./gradlew clean` | No | No |

"Yes" means the corresponding task is in the graph, **not that its action is guaranteed to execute**: a task can be `UP-TO-DATE`, `NO-SOURCE`, `FROM-CACHE`, or `SKIPPED`.

## 5. Task graph vs. JAR dependency graph

Both use the word "dependency", but they are two different kinds of relationships:

| Kind | Nodes | Relationship | Inspection tool |
| --- | --- | --- | --- |
| **Task graph** | `:compileJava`, `:jar`, `:test` | Which task needs which task | `./gradlew build --dry-run` |
| **Dependency graph** | Modules/versions/variants like `g:a:1.0` | Which library depends on which library | `./gradlew dependencies --configuration runtimeClasspath` |

For example:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

This adds Commons Lang to the classpath needed by the compiler/runtime; **it does not create a task named CommonsLang**. However, if another project provides a dependency via `implementation project(':library')`, the artifact-producing tasks of `:library` may be pulled into the **consumer's task graph**. Therefore, read the graph appropriate to your purpose:

~~~bash
./gradlew build --dry-run
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

Do not use the `runtimeClasspath` report to answer "why is the `test` task inside `build`": that is a task graph/lifecycle dependency, not a Maven library dependency.

## 6. Complete Demo: Java plugin, JUnit Jupiter, and Java 17

This is a single-project demo **that can run standalone once you have a real Gradle Wrapper**, a JDK 17 toolchain, and Maven Central access. We do not use the Application plugin here so we can clearly observe what the Java plugin provides on its own.

### 6.1. File structure

~~~text
java-task-graph-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   ├── java/demo/Greeting.java
    │   └── resources/app.properties
    └── test/
        ├── java/demo/GreetingTest.java
        └── resources/test.properties
~~~

The Wrapper files must be properly generated for a compatible Gradle distribution, not empty placeholder files.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'java-task-graph-demo'
~~~

### 6.3. Complete `build.gradle`

~~~groovy
plugins {
    id 'java'
}

group = 'demo'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'skipped', 'failed'
    }
}
~~~

Explanation:

1. `id 'java'` registers default tasks, source sets, and configurations.
2. `version = '1.0.0'` together with `rootProject.name` makes the production JAR name `java-task-graph-demo-1.0.0.jar` by convention.
3. `mavenCentral()` is for downloading JUnit, not where the core Java plugin is resolved.
4. `java.toolchain` selects JDK 17 for compile/test/javadoc tasks that support toolchains; the Gradle Daemon may run on a different compatible JDK.
5. `testImplementation` includes the JUnit Jupiter API and engine transitive dependencies to compile and run tests.
6. `testRuntimeOnly` adds Platform Launcher 1.12.0, matching JUnit 5.12.0; this is especially important with Gradle 9+ where the runtime needs explicit dependencies.
7. `useJUnitPlatform()` tells `test` to run JUnit Platform tests; merely adding JUnit dependencies without this configuration can prevent Gradle from discovering tests as intended.
8. `tasks.named('test', Test)` configures an **existing task** lazily without creating a second `test` task.

In a real project using the JUnit BOM, you can manage Jupiter/Platform versions with the BOM instead of pinning each artifact; the demo uses explicit versions for easy reproducibility.

### 6.4. `src/main/java/demo/Greeting.java`

~~~java
package demo;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String rawName) {
        String name = rawName.trim();
        if (name.isEmpty()) {
            name = "bạn";
        }
        return "Xin chào, " + name + "!";
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(message(name));
    }
}
~~~

This is a valid Java 17 class. The file must be named `Greeting.java` and placed under package `demo`. The `message` method can be tested without spawning a separate JVM process for every assertion.

### 6.5. `src/main/resources/app.properties`

~~~properties
app.name=java-task-graph-demo
~~~

`processResources` copies this file to `build/resources/main/app.properties`. `jar` puts main resources into the JAR alongside `Greeting.class`. Test resources are not packaged into the production JAR by default.

### 6.6. `src/test/java/demo/GreetingTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void trimsWhitespace() {
        assertEquals("Xin chào, Linh!", Greeting.message(" Linh "));
    }

    @Test
    void usesFallbackName() {
        assertEquals("Xin chào, bạn!", Greeting.message("   "));
    }

    @Test
    void readsTestResource() throws IOException {
        try (InputStream stream =
                 getClass().getResourceAsStream("/test.properties")) {
            assertNotNull(stream);
            Properties props = new Properties();
            props.load(stream);
            assertEquals("test-mode", props.getProperty("mode"));
        }
    }
}
~~~

JUnit Jupiter processes `@Test` methods (classes/methods can be package-private). Because the test runtime classpath contains test resources, `getResourceAsStream("/test.properties")` finds the resource. If the resource is missing, `assertNotNull` reports a test failure.

### 6.7. `src/test/resources/test.properties`

~~~properties
mode=test-mode
~~~

`processTestResources` places the file under `build/resources/test`. The `test` task will have main/test outputs along with JUnit dependencies on its runtime classpath.

### 6.8. Running the build

~~~bash
./gradlew build
~~~

PowerShell:

~~~powershell
.\gradlew.bat build
~~~

When the dependency repository/JDK are available and there are no errors, the build finishes with a message like:

~~~text
BUILD SUCCESSFUL
~~~

Task count and timing depend on Gradle version, cache, OS, and other plugins. A typical task list will include:

~~~text
:compileJava
:processResources
:classes
:jar
:assemble
:compileTestJava
:processTestResources
:testClasses
:test
:check
:build
~~~

This is a **list of nodes**, not a guaranteed stdout ordering. The same `classes` task appears once in the graph even though multiple tasks may depend on it.

### 6.9. Outputs you can inspect

After a successful build, outputs are typically at:

~~~text
build/
├── classes/java/main/demo/Greeting.class
├── classes/java/test/demo/GreetingTest.class
├── resources/main/app.properties
├── resources/test/test.properties
├── libs/java-task-graph-demo-1.0.0.jar
├── reports/tests/test/index.html
└── test-results/test/
    └── ... XML/binary test results ...
~~~

Using the JDK:

~~~bash
jar tf build/libs/java-task-graph-demo-1.0.0.jar
~~~

Key entries to look for:

~~~text
demo/Greeting.class
app.properties
~~~

`GreetingTest.class` and `test.properties` are not part of the default production JAR. `META-INF/MANIFEST.MF` is usually present too, though JAR manifest content/entry order/timestamps are not the focus of this lesson.

### 6.10. Why doesn't `./gradlew run` work in this demo?

Because we only applied the `java` plugin, **there is no `run` task** by default. The command:

~~~bash
./gradlew run
~~~

typically reports that task `run` was not found. To run the Java main class here without adding a plugin:

~~~bash
./gradlew classes
java -cp build/classes/java/main demo.Greeting
java -cp build/classes/java/main demo.Greeting Linh
~~~

Stdout of the two `java` commands respectively:

~~~text
Xin chào, Gradle!
~~~

and:

~~~text
Xin chào, Linh!
~~~

These are the exact lines printed by the Java program. Running `java` manually requires Java on `PATH`; a Gradle toolchain does not automatically change your terminal's `java` executable. If the application needs resources, `build/resources/main` or the production JAR must be included on the runtime classpath. The demo's `Greeting` class needs no resources at runtime.

Or:

~~~bash
./gradlew jar
java -cp build/libs/java-task-graph-demo-1.0.0.jar demo.Greeting
~~~

Also prints:

~~~text
Xin chào, Gradle!
~~~

**`java -jar` is a different matter:** the plain JAR built by the Java plugin **does not have `Main-Class` by default**. To use `java -jar`, add the manifest attribute and ensure runtime dependencies are present. For real applications, the `application` plugin is usually the more convenient choice.

## 7. Using the CLI to inspect the task graph

### 7.1. Viewing task names and groups

~~~bash
./gradlew tasks
./gradlew tasks --all
./gradlew tasks --group build
~~~

`tasks` lists tasks by group; `tasks --all` additionally displays technical tasks such as `compileJava` and `processResources`. `--group build` only filters by group; **it is not a tool for showing full graph edges**.

For a multi-project build, use:

~~~bash
./gradlew :app:tasks --all
~~~

if the `:app` module actually exists.

### 7.2. Viewing task details

~~~bash
./gradlew help --task compileJava
./gradlew help --task test
./gradlew help --task jar
~~~

`help --task` typically shows the task's type, description, and available options. It helps identify responsibilities, but does not replace inspecting the task graph.

### 7.3. `--dry-run` to see selected tasks

~~~bash
./gradlew build --dry-run
./gradlew test --dry-run
./gradlew assemble --dry-run
~~~

`--dry-run` prints the tasks that would be selected **without executing task actions**. It does not prove tests pass and does not create new classes or JARs. Some lines may show `SKIPPED` due to the dry run.

Simplified example:

~~~text
:compileJava SKIPPED
:processResources SKIPPED
:classes SKIPPED
:jar SKIPPED
:assemble SKIPPED
:compileTestJava SKIPPED
:processTestResources SKIPPED
:testClasses SKIPPED
:test SKIPPED
:check SKIPPED
:build SKIPPED
~~~

Do not treat the ordering between independent branches as a permanent rule. `--dry-run` still configures the build and executes plugin configuration logic, only skipping task actions.

### 7.4. `--info` and test reports

~~~bash
./gradlew build --info
./gradlew test --info
./gradlew test --tests 'demo.GreetingTest'
~~~

`--info` helps explain why a task re-ran or was skipped and provides additional compilation/test logs. `--tests` filters test classes or methods by pattern. The HTML test report is typically at `build/reports/tests/test/index.html`; XML results are in `build/test-results/test`.

## 8. Being in the graph does not mean the action ran

Gradle has several task outcome statuses:

| Status | Meaning | Example |
| --- | --- | --- |
| `UP-TO-DATE` | Input/output snapshots unchanged, so re-running is unnecessary | `compileJava` when code did not change |
| `NO-SOURCE` | No valid input sources for a source-based task | `processResources` when the resource directory is empty |
| `FROM-CACHE` | Reused cacheable task output from the Build Cache | `compileJava` restoring class files |
| `SKIPPED` | Action did not run due to a condition/rule; dry-run also skips actions | `onlyIf` false or `--dry-run` |
| `FAILED` | Task did not complete successfully | JUnit assertion failure, Java compile error |
| No special label | Task action executed or lifecycle node processed | `jar` creating the JAR for the first time |

**Up-to-date checking**, **Build Cache**, and **Configuration Cache** are three distinct mechanisms:

- Up-to-date checking inspects inputs/outputs/task history from recent builds.
- Build Cache reuses outputs of cacheable tasks by matching cache keys.
- Configuration Cache reuses configuration/task graph state, not the bytes of `Greeting.class`.

If main code/resources did not change, running `./gradlew build` again typically shows many `UP-TO-DATE` tasks. That is **an intentional optimization**, not Gradle improperly skipping test validation.

### 8.1. Experiment: modify files and observe

After running a successful build:

1. Run `./gradlew build` again without modifying any file. Observe tasks skipped as up-to-date.
2. Modify `src/main/java/demo/Greeting.java`. `compileJava` may execute, `jar` may be rebuilt, and test tasks may be affected.
3. Modify only `src/test/java/demo/GreetingTest.java`. `compileTestJava`/`test` may re-run; `compileJava`/`jar` usually do not need to re-run.
4. Modify `src/main/resources/app.properties`. `processResources`/`jar` may re-run; test runtime inputs may also be affected.
5. Modify `src/test/resources/test.properties`. `processTestResources`/`test` may re-run; the production JAR does not need to change.

Gradle has **compilation avoidance**: changing main implementation details without changing the public ABI can avoid recompiling test sources when applicable. So do not assume every downstream task will always recompile just because a line of code changed.

### 8.2. `clean` is not part of the default `build` graph

~~~bash
./gradlew build
./gradlew clean build
~~~

The two commands have different meanings. `clean` deletes the build directory before regenerating outputs in the second invocation; it can slow down builds because you lose incremental/up-to-date benefits. Use `clean` when you need to verify from an empty output state or clear stale files, **not as a mandatory step for every compile**.

Similarly:

~~~bash
./gradlew build -x test
~~~

excludes the `test` task from the graph. It can build the JAR, **but does not prove unit tests pass**. If the goal is only packaging, choose `assemble` instead of routinely skipping tests from `build`.

## 9. Extending the task graph properly

### 9.1. Configuring existing tasks with TaskProvider

~~~groovy
tasks.named('compileJava', JavaCompile) {
    options.encoding = 'UTF-8'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`tasks.named` retrieves a `TaskProvider` and configures a task already registered by a plugin. Do not use `tasks.create('compileJava')` to create a duplicate task with the same name. For multiple Java compile tasks:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

`configureEach` provides lazy configuration for all tasks of that type when needed.

### 9.2. Adding a verification task to `check`

The example only illustrates dependencies, not real security validation:

~~~groovy
def inspectPolicy = tasks.register('inspectPolicy') {
    group = 'verification'
    description = 'Demonstrates extending check lifecycle.'

    doLast {
        logger.lifecycle('Policy task completed')
    }
}

tasks.named('check') {
    dependsOn(inspectPolicy)
}
~~~

After adding this to `build.gradle` and running `./gradlew check --dry-run`, `inspectPolicy` appears in the task graph. When executed for real, it prints `Policy task completed`. This task only logs output and produces no output artifact, so it should not be advertised as cacheable.

For real verification, it is better to use plugins such as Checkstyle/PMD/Spotless or a custom task with explicit inputs and failure behavior; wire it into `check` rather than forcing it onto `jar`.

### 9.3. `dependsOn` vs. `mustRunAfter`

| Relationship | Meaning | Pulls the other task into the graph? |
| --- | --- | --- |
| `dependsOn` | This task requires the other task to finish first | **Yes** |
| `mustRunAfter` | If both are selected, this task must run after | **No** |
| `shouldRunAfter` | If both are selected, Gradle prefers this order when possible | **No** |
| `finalizedBy` | Runs a finalizer when the task runs according to Gradle rules | **Yes** for the finalizer relationship |

If a custom task consumes files produced by another task, use `dependsOn` or better yet **wire the output Provider** into the input property so Gradle understands the data dependency. Use `mustRunAfter` only for genuine ordering requirements, not to mask a missing dependency.

### 9.4. Creating a JAR with a main manifest

The demo has only one Java class and needs no external runtime dependencies. If you want to use `java -jar`, add:

~~~groovy
tasks.named('jar', Jar) {
    manifest {
        attributes 'Main-Class': 'demo.Greeting'
    }
}
~~~

Then:

~~~bash
./gradlew jar
java -jar build/libs/java-task-graph-demo-1.0.0.jar
~~~

Program output:

~~~text
Xin chào, Gradle!
~~~

This is an **optional snippet**, not part of the base demo. For an app with external runtime libraries, a plain JAR **does not automatically bundle all dependency JARs**: setting `Main-Class` alone is not enough. Use the Application plugin to generate a distribution/start scripts or adopt an explicit packaging strategy if you need to bundle dependencies.

## 10. Javadoc, sources JAR, and additional source sets

`javadoc` is created by the Java plugin to generate API documentation from main sources; it can be run standalone:

~~~bash
./gradlew javadoc
~~~

Standard `build` does not require `javadoc` by default. If you want to emit a sources JAR, the Java plugin provides an API:

~~~groovy
java {
    withSourcesJar()
}
~~~

It adds `sourcesJar`/the corresponding artifact and can alter the assembly/publishing graph depending on how the project is configured. Do not assume `sourcesJar` and `javadocJar` already exist in a build using only `plugins { id 'java' }` before enabling those options.

If you create an additional `sourceSets.integrationTest`, Gradle can also create `compileIntegrationTestJava`, `processIntegrationTestResources`, and `integrationTestClasses`. However, it does not automatically create an `integrationTest` task to run tests for every new source set; you must configure JVM Test Suites or an appropriate `Test` task/target. Task names follow source set/plugin conventions and should be checked with `tasks --all`.

## 11. Multi-project builds and Java task paths

Suppose `settings.gradle` contains:

~~~groovy
rootProject.name = 'multi-demo'
include 'app', 'library'
~~~

In `app/build.gradle` you can use:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation project(':library')
}
~~~

This is a **snippet**, not a complete project: `:library` must actually exist and have the proper plugin/variants configured. When `:app` needs outputs from `:library`, Gradle can include producer tasks of `:library`, such as `:library:jar`, in the graph depending on the selected variant.

To target a specific module's task precisely:

~~~bash
./gradlew :app:build
./gradlew :app:test
./gradlew :library:jar
./gradlew :app:tasks --all
~~~

Do not assume running `./gradlew tasks --all` at the root is enough to explain every task in every module; use full task paths when diagnosing.

## 12. Common pitfalls

| Symptom | Why? | How to fix |
| --- | --- | --- |
| `Task 'run' not found` | Core `java` does not create a `run` task | Use `application` or configure `JavaExec` with the right classpath |
| `Could not find method implementation()` | Project has not applied the plugin that creates the configuration | Check `plugins { id 'java' }` |
| `compileJava NO-SOURCE` | No `.java` files in main source dirs | Check `src/main/java`, package, `sourceSets` |
| `processResources NO-SOURCE` | No main resources | Normal if there are no resources |
| `compileTestJava NO-SOURCE` | Test sources do not exist | Check `src/test/java` |
| JUnit tests not discovered | Missing JUnit deps, Launcher, `useJUnitPlatform()`, or wrong test layout | Check test classpath and JUnit config |
| `:test FAILED` | Assertion failed or test runtime error | Inspect HTML/XML test reports, `--info` |
| `assemble` does not run tests | It belongs to the artifact branch, not the check branch | Use `build`/`check` |
| `jar` succeeds when tests fail | The `jar` task does not depend on `test` by default | Use `build` to verify before release |
| `build` does not generate Java API docs | `javadoc` is not a default dependency of `build` | Run `javadoc` or intentionally attach it to a lifecycle task |
| `java -jar` reports no main manifest | Plain JAR lacks `Main-Class` | Configure manifest or use the Application plugin |
| `java -jar` misses external classes | Plain JAR does not contain runtime dependencies | Use full classpath/distribution |
| `UP-TO-DATE` mistaken for an error | Gradle sees unchanged inputs/outputs | Use `--info` to inspect task history |
| Resource missing from JAR | Placed outside `src/main/resources` or excluded | Check `processResources` and `jar tf` |
| Gradle uses a different JDK than expected | Toolchain vs. Daemon JVM differ | Check `java.toolchain` and `./gradlew --version` |
| Root build lacks `runtimeClasspath` | Root has not applied the Java plugin | Run the report in the proper module |
| `clean build` runs too slowly | Outputs cleared before incremental build | Avoid `clean` when unnecessary |
| Custom verification task does not run | Not wired into `check` | Use `tasks.named('check') { dependsOn(...) }` |

### Diagnostic workflow

~~~text
Is the plugin right? java / application / java-library
              |
              v
Are source sets/layout right? src/main and src/test
              |
              v
Does the task exist? tasks --all / help --task
              |
              v
Is the task in the graph? build --dry-run
              |
              v
Did the action run or get skipped? --info / NO-SOURCE / UP-TO-DATE
              |
              v
Is compiler/test classpath right? dependencies / dependencyInsight
              |
              v
Inspect build/libs and test reports, adjust inputs, and re-run
~~~

## 13. Practice exercises and answers

**Exercise A — reading the lifecycle.** Which lower-level lifecycle tasks does `./gradlew build` require? **`assemble` and `check`**. The Java plugin connects `assemble` to `jar`, and `check` to `test`.

**Exercise B — packaging JAR without running tests.** Choose `./gradlew jar` or `./gradlew assemble` if you only need the artifact. When you need verification before release, run `./gradlew build`.

**Exercise C — running tests without creating a JAR?** `./gradlew test` needs test classes along with main/test classpaths; it does not necessarily have to build the current project's JAR. Observe `test --dry-run`.

**Exercise D — changing a Java test.** Edit `GreetingTest.java`, run `./gradlew build --info`. Expect `compileTestJava`/`test` to be re-executed, while `compileJava`/`jar` may remain up-to-date.

**Exercise E — adding a resource.** Create `src/main/resources/new.properties`, run `./gradlew jar`, inspect with `jar tf`. The file must appear in the production JAR; test resources will not.

**Exercise F — `java -jar` vs. `java -cp`.** Without a `Main-Class` manifest attribute, use `java -cp path/to/file.jar demo.Greeting`. After configuring `jar.manifest`, use `java -jar` for the simple demo.

**Exercise G — custom task.** Create `inspectPolicy` and attach it to `check` as in section 9.2. Run `./gradlew check --dry-run` to see the new node; explain why `build.dependsOn` does not need to be changed.

**Exercise H — test resource.** Change `mode=test-mode` to `mode=unexpected`, run `./gradlew test`. The `readsTestResource` test must fail, with the report in `build/reports/tests/test/index.html`.

**Exercise I — third source set.** Create an `integrationTest` source set, run `tasks --all`. Locate `compileIntegrationTestJava` and `processIntegrationTestResources`; explain why a JVM Test Suite or `Test` task must be added to run integration tests.

**Exercise J — multi-project.** When `:app` depends on `:library`, observe `./gradlew :app:build --dry-run`. `:library` tasks appear according to producer/variant dependencies, not because every module in settings is always built.

## 14. End-of-lesson checklist

1. Did you use `java`/`application`/`java-library` matching the project type?
2. Do `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources` follow convention?
3. Do you understand that `classes` depends on main compile/resources and `testClasses` depends on test compile/resources?
4. Do you understand that `jar` depends on `classes`, and `test` depends on `testClasses`?
5. Do you know that `build` = `assemble` + `check`, while `clean` is not an automatic dependency?
6. Do you avoid assuming `jar`/`assemble` always run tests, or `test` always builds the JAR?
7. Did you configure a Java 17 toolchain and JUnit Jupiter properly with `testImplementation`/`testRuntimeOnly`/`useJUnitPlatform()`?
8. Are you using the Gradle Wrapper instead of relying on a globally installed Gradle?
9. Have you tried `tasks --all`, `help --task`, `build --dry-run`, and `--info`?
10. Can you distinguish `NO-SOURCE`, `UP-TO-DATE`, `FROM-CACHE`, and Configuration Cache?
11. If adding a custom task, did you wire it into the right lifecycle using `dependsOn` or Provider output/input?
12. When building an app, do you avoid expecting the Java plugin to automatically provide `run`, a launcher, or a JAR containing all runtime dependencies?
13. Does CI run the right `build`/`check` and custom verification tasks without hiding test failures via `-x test`?
14. When an error comes from a JAR dependency, do you inspect `dependencies`/`dependencyInsight` instead of confusing it with the task graph?

## Official References

- [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): tasks and dependency edges, source sets, resources, output locations.
- [Gradle — The Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): `clean`, `assemble`, `check`, `build`.
- [Gradle — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task graph, incremental execution, `UP-TO-DATE`.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): JUnit Platform, test runtime dependencies, reports.
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run` and distributions.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api` and `implementation`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting JDK for compile/test/javadoc.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, `configureEach`.
- [Gradle — Command Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--dry-run`, `--info`, `-x`, and task options.
- [JUnit 5.12.0 User Guide](https://docs.junit.org/5.12.0/user-guide/): Jupiter/Platform dependencies and Gradle integration.
