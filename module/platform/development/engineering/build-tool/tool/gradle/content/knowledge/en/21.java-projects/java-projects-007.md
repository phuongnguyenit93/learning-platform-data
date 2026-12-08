# Creating additional source sets and wiring them into verification and packaging tasks in a Gradle Java project

## 1. Context, objectives, and expected outcomes

In a Gradle Java project, the two directories **`src/main/java`** and **`src/test/java`** are usually enough for simple applications. However, a project may also need **integration tests**, **contract tests**, **functional tests**, an **operational CLI toolset**, or a separate set of sources packaged independently. Those parts should not necessarily be mixed with production sources or unit tests.

An **additional source set** lets Gradle manage a dedicated group of Java sources and resources with its own **compile classpath**, **runtime classpath**, dependency declaration configurations, output directories, and compile/resource-processing tasks. Nevertheless, **creating a new source set is not enough for Gradle to automatically run integration tests or include its output in an artifact**. The build author must wire the source set into **`Test`/`JavaExec`/`Jar`** tasks and into lifecycle tasks **`check`/`assemble`** as intended.

This lesson belongs to **Java Projects** and focuses specifically on: **Creating additional source sets and wiring them into verification and packaging tasks**.

After this lesson, you will be able to:

1. Understand **`SourceSet`**, **`SourceSetContainer`**, **`SourceDirectorySet`**, and **`SourceSetOutput`**.
2. Distinguish the default **`main`** and **`test`** source sets from custom ones like **`integrationTest`** and **`tools`**.
3. Know which tasks/configurations Gradle creates by convention, and which tasks are **not** created automatically.
4. Configure **`compileClasspath`/`runtimeClasspath`** so additional sources can use production code without leaking test code into the production classpath.
5. Declare JUnit Jupiter separately for **`integrationTestImplementation`/`integrationTestRuntimeOnly`**, register the **`integrationTest`** task, and wire it into **`check`**.
6. Build a **`toolsJar`** from the **`tools`** source set, wire it into **`assemble`**, and inspect artifacts inside **`build/libs`**.
7. Understand why **`jar`** normally contains only **`main` output**, whereas additional outputs must be packaged intentionally.
8. Run a complete **Java 17 + Gradle Groovy DSL** example with main, unit tests, integration tests, tools, and resources.
9. Run standalone **`javac --release 17`**/**`java`** commands to verify the Java layer while using the Gradle Wrapper to inspect task graphs and packaging.
10. Troubleshoot **`cannot find symbol`**, **`No tests found`**, missing launchers, insufficient classpaths, tasks not wired into **`check`/`assemble`**, duplicate entries, and publication errors.

## 2. What is a source set?

A **source set** is a collection of source code and resources serving one part of a JVM program. The Java plugin pre-creates two source sets:

- **`main`**: production code and production resources.
- **`test`**: unit test code and test resources.

A source set knows details such as:

- **`java.srcDirs`**: directories containing Java sources.
- **`resources.srcDirs`**: resource directories.
- **`compileClasspath`**: classpath needed when compiling Java sources of that set.
- **`runtimeClasspath`**: classpath needed when running code of that set.
- **`output.classesDirs`**: output class directories.
- **`output.resourcesDir`** and **`output`**: output Java classes together with processed resources.
- **`annotationProcessorPath`**: dedicated processor path for the source set when annotation processing is needed.

Conceptually:

~~~text
SourceSet: integrationTest
    |
    +-- src/integrationTest/java
    +-- src/integrationTest/resources
    |
    +-- compileClasspath
    +-- runtimeClasspath
    |
    +-- Gradle auto-creates compileIntegrationTestJava
    +-- Gradle auto-creates processIntegrationTestResources
    +-- Gradle auto-creates integrationTestClasses
    |
    +-- build/classes/java/integrationTest
    +-- build/resources/integrationTest
    |
    +-- Must manually register Test task integrationTest
    +-- Must manually wire into check if CI should run this suite
~~~

**A source set is not a subproject, plugin, variant, or task.** One project can have multiple source sets; one build can have multiple projects; and one source set can feed multiple tasks.

## 3. What the Java plugin creates automatically

When applying:

~~~groovy
plugins {
    id 'java'
}
~~~

Gradle creates the **`main`** and **`test`** source sets along with tasks and configurations by convention. For a custom **`integrationTest`** source set, the Java plugin likewise registers tasks for compilation and resource processing.

| Source set | Default Java source | Compile Java task | Resources task | Aggregate classes |
| --- | --- | --- | --- | --- |
| **`main`** | `src/main/java` | **`compileJava`** | **`processResources`** | **`classes`** |
| **`test`** | `src/test/java` | **`compileTestJava`** | **`processTestResources`** | **`testClasses`** |
| **`integrationTest`** | `src/integrationTest/java` | **`compileIntegrationTestJava`** | **`processIntegrationTestResources`** | **`integrationTestClasses`** |
| **`tools`** | `src/tools/java` | **`compileToolsJava`** | **`processToolsResources`** | **`toolsClasses`** |

Names are derived from the **source set name**, with **`main`** and **`test`** following traditional conventions. The name you choose dictates the tasks Gradle creates; source set **`intTest`** produces names like **`compileIntTestJava`**, distinct from **`compileIntegrationTestJava`**.

### 3.1. Configurations created automatically when adding a source set

An **`integrationTest`** source set typically gets configurations such as:

~~~text
integrationTestImplementation
integrationTestCompileOnly
integrationTestRuntimeOnly
integrationTestAnnotationProcessor
integrationTestCompileClasspath
integrationTestRuntimeClasspath
~~~

Similarly for **`tools`**:

~~~text
toolsImplementation
toolsCompileOnly
toolsRuntimeOnly
toolsAnnotationProcessor
toolsCompileClasspath
toolsRuntimeClasspath
~~~

**`...Implementation`** and **`...RuntimeOnly`** are where you declare dependencies. **`...CompileClasspath`** and **`...RuntimeClasspath`** are resolvable configurations Gradle uses to resolve dependency graphs/artifacts.

**Do not confuse** configuration names with task names. You cannot run **`./gradlew integrationTestImplementation`** as a task to download dependencies. Instead, run a compile/test task or a report:

~~~bash
./gradlew dependencies --configuration integrationTestRuntimeClasspath
~~~

### 3.2. What the Java plugin does not create automatically

Merely writing:

~~~groovy
sourceSets {
    integrationTest
}
~~~

**is not enough** to get an **`integrationTest` `Test` task** with the right classpath, does not attach that suite to **`check`**, and does not make **`jar`** automatically package `integrationTest` classes.

To run integration tests, you must register a task of type **`Test`** (or use the JVM Test Suite plugin) with:

- **`testClassesDirs`**: compiled test class directories to execute;
- **`classpath`**: outputs and libraries for the forked test JVM;
- the matching test framework, e.g., **`useJUnitPlatform()`** for JUnit 5.

To connect into the pipeline, configure **`check.dependsOn(...)`**. To package extra sources, configure a **`Jar`/`Zip`/`War`** task or matching plugin/variant and wire it into **`assemble`** when that artifact genuinely belongs in the assembly step.

## 4. Distinguishing `main`, `test`, `integrationTest`, and `tools`

The four source sets in the example each have distinct responsibilities:

| Source set | Purpose | Should it go into production JAR? | How it is used |
| --- | --- | --- | --- |
| **`main`** | Production API and logic | Yes, by default | **`jar`**, **`run`**, **`compileJava`** |
| **`test`** | Unit tests | No | **`test`** task |
| **`integrationTest`** | Integration checks and fixture resources | No | **`integrationTest`** task, attached to **`check`** |
| **`tools`** | CLI/operational helpers packaged separately | Only in its own dedicated JAR by design | **`runTools`**, **`toolsJar`**, attached to **`assemble`** |

**A source set does not magically decide packaging.** A packaging task includes whichever file collections it is configured with. The Java plugin configures the default JAR to take **`sourceSets.main.output`**. To add other outputs, explicitly specify **`from(...)`** or create a separate archive task.

### 4.1. When to add a source set vs. a subproject?

**Add a source set** when code belongs to the same module/ownership/version yet has a different lifecycle and classpath, such as integration tests or an internal CLI.

**Add a subproject** when code has an independent API, publishing goal, dependency graph, ownership, or versioning—for example, a shared API library used across applications, a separately published tool, or a very large integration test suite.

**Use the JVM Test Suite plugin** when the main goal is adding test suites and you want Gradle to model suites/targets/dependencies without manually wiring every `Test` task.

**Use the Java Test Fixtures plugin** when sharing test helpers across modules via test-fixture variants/capabilities. Do not turn **`integrationTest`** into a public dependency just because it contains class files.

## 5. Creating a new source set with Groovy DSL

Minimal example:

~~~groovy
plugins {
    id 'java'
}

sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'

        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}
~~~

Gradle already maps **`src/integrationTest/java`** and **`src/integrationTest/resources`** by convention; the two **`srcDir`** lines here are illustrative and helpful when a team prefers explicit paths.

With **`sourceSets.main.output`**:

- **`compileClasspath += ...`** allows `integrationTest` code to reference production classes.
- **`runtimeClasspath += ...`** allows the integration test JVM to load production classes at runtime.
- **`+=`** appends the file collection to the existing classpath, **without overwriting** the source set's default dependencies.

**Do not** write:

~~~groovy
sourceSets.integrationTest.compileClasspath = sourceSets.main.output
~~~

if the goal is simply to add production classes. Assigning with **`=`** wipes out the classpath containing `integrationTest`'s dependencies and causes compiler errors unable to find JUnit or other libraries.

### 5.1. Source directories can be renamed

If a project uses another layout, such as **`integration-tests/src/java`**:

~~~groovy
sourceSets {
    integrationTest {
        java.setSrcDirs(['integration-tests/src/java'])
        resources.setSrcDirs(['integration-tests/src/resources'])
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}
~~~

This is an **alternative configuration** for the lab; do not run it simultaneously with the configuration using **`src/integrationTest/`**. **`setSrcDirs`** replaces the entire list of source directories; **`srcDir`** appends a path. Mixing both without understanding order can accidentally retain or drop directories that should be compiled.

Never add **`src/main/java`** to **`integrationTest.java.srcDirs`** just so integration tests can see production code; doing so recompiles sources twice and produces duplicate classes. Put **`sourceSets.main.output`** on the classpath instead of recompiling main sources.

## 6. Connecting dependencies between source sets

### 6.1. Each source set's dependencies are independent

By default, an additional source set has its own configurations. To use JUnit Jupiter in integration tests, declare:

~~~groovy
dependencies {
    integrationTestImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    integrationTestRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}
~~~

Having only:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
~~~

is insufficient because **`testImplementation`** belongs to the **`test`** source set; it does not automatically become a dependency of **`integrationTest`** unless inheritance is configured.

### 6.2. Inheriting dependency scopes when appropriate

When integration tests need the dependencies used by production code, you can configure:

~~~groovy
configurations {
    integrationTestImplementation.extendsFrom implementation
    integrationTestRuntimeOnly.extendsFrom runtimeOnly
}
~~~

This is the approach documented by Gradle. It means dependencies in **`implementation`** are also declared indirectly for the integration test compile/runtime scopes, and **`runtimeOnly`** dependencies enter the corresponding runtime scope.

If integration tests genuinely need all unit test dependencies, you can replace/adjust to:

~~~groovy
configurations {
    integrationTestImplementation.extendsFrom testImplementation
}
~~~

Inheriting `testImplementation` is **not mandatory**. Inheriting every unit-test utility can pull unneeded libraries into the integration suite, slowing resolution and creating version issues.

**`extendsFrom`** inherits dependency declarations and related API constraints; it **does not merge two source sets into one** and does not automatically execute **`integrationTest`**. When the source set needs production classes, you still wire main output onto compile/runtime classpaths if testing directly.

### 6.3. Limiting classpath leakage

Do not use:

~~~groovy
sourceSets.integrationTest.runtimeClasspath += configurations.testRuntimeClasspath
~~~

if you only need a few specific test libraries. Pulling the entire unit-test `runtimeClasspath` drags unnecessary unit-test classes/libraries into `integrationTest` and masks missing direct dependencies. Model dependencies per source set or inherit only the genuinely appropriate scope.

In a monorepo, do not make **`toolsImplementation`** extend **`testImplementation`** merely because a helper tool uses the app's API. Those are two different concerns.

## 7. Wiring the `integrationTest` source set into a `Test` task

### 7.1. Registering a custom test task

Once **`sourceSets.integrationTest`** is defined:

~~~groovy
def integrationTestTask = tasks.register('integrationTest', Test) {
    description = 'Runs integration tests'
    group = 'verification'

    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.named('test'))
}
~~~

Key lines:

- **`tasks.register`** registers the task lazily, returning a **`TaskProvider`**.
- **`testClassesDirs`** points to output directories containing compiled test classes. Never set it to the Java source directory.
- **`classpath`** includes compiled `integrationTest` classes, resources, main output, and declared libraries.
- **`useJUnitPlatform()`** enables JUnit Platform for JUnit Jupiter tests.
- **`shouldRunAfter(test)`** prefers running integration tests after unit tests when both are scheduled in the task graph. It **does not automatically add the `test` task to the graph**.

With Gradle 9.x, be especially careful to configure **`testClassesDirs`** and **`classpath`** on custom `Test` tasks; do not assume every `Test` task automatically defaults to the **`test`** source set as in legacy versions.

### 7.2. Wiring into the `check` lifecycle task

~~~groovy
tasks.named('check') {
    dependsOn(integrationTestTask)
}
~~~

From there:

~~~text
check
  |
  +-- test                   # wired by Java plugin
  |
  +-- integrationTest        # wired by you
        |
        +-- compileIntegrationTestJava
        +-- processIntegrationTestResources
        +-- integrationTestClasses
~~~

**`check`** is the quality verification lifecycle task. If CI runs **`./gradlew check`**, `integrationTest` will be in the graph. If you run only **`./gradlew test`**, `integrationTest` will **not** run automatically because it is a separate task.

Task dependencies can be inferred by Gradle from built-by file collections like source set outputs. To make the relationship explicit in complex builds, you can declare:

~~~groovy
tasks.named('integrationTest', Test) {
    dependsOn(tasks.named('integrationTestClasses'))
}
~~~

This is an **addition, not a replacement** for `testClassesDirs`/`classpath`. The complete lab includes this dependency for clarity.

### 7.3. `shouldRunAfter` vs. `dependsOn`/`mustRunAfter`

| Configuration | Meaning |
| --- | --- |
| **`dependsOn(test)`** | Selecting `integrationTest` pulls `test` into the graph as a dependency |
| **`shouldRunAfter(test)`** | If both run, prefers `test` first; does not pull `test` in on its own |
| **`mustRunAfter(test)`** | When both are selected, enforces a stricter ordering; does not add tasks |
| **`check.dependsOn(integrationTest)`** | Selecting `check` pulls `integrationTest` into the graph |
| **`test.finalizedBy(integrationTest)`** | Schedules a finalizer; usually unsuitable as a quality gate instead of `check` |

Because integration tests are typically slower than unit tests, **`shouldRunAfter(test)`** catches unit test failures early while leaving the scheduler more flexible than **`mustRunAfter`**. Do not mistake **`shouldRunAfter`** for a guarantee that `test` will always execute on every command.

### 7.4. A `Test` task can be `SKIPPED` or `NO-SOURCE`

Having an **`integrationTest`** task in the task list does not mean tests exist. If **`src/integrationTest/java`** is empty, Gradle may report **`NO-SOURCE`** on compile or **`NO-SOURCE`/`SKIPPED`** on the test task. If classes exist while the JUnit engine/launcher is missing, the test task may fail or discover zero tests.

Verify **compiled classes**, **`testClassesDirs`**, **`classpath`**, **`useJUnitPlatform`**, **JUnit Engine**, and **Launcher**. Never treat `BUILD SUCCESSFUL` alone as proof that integration tests ran if the test report shows 0 tests.

## 8. Wiring an additional source set into packaging

### 8.1. Default `jar` uses only `main`

The Java plugin typically configures:

~~~text
jar
   from sourceSets.main.output
   -> build/libs/<project>-<version>.jar
~~~

**`test`**, **`integrationTest`**, and **`tools`** are not automatically packaged into the main JAR simply because those source sets exist.

This matters for security and maintainability:

- Prevents test sources, fixture credentials, or test resources from leaking into production artifacts.
- Keeps internal CLIs out of the main JAR when they do not belong to the production API.
- Prevents test-only dependencies from turning into runtime dependencies for library consumers.
- Avoids unintended duplicate classes/resources inside the JAR.

### 8.2. Building a separate JAR from a source set

Given a **`tools`** source set:

~~~groovy
def toolsJarTask = tasks.register('toolsJar', Jar) {
    group = 'build'
    description = 'Packages tools code separately'
    archiveClassifier.set('tools')
    from(sourceSets.tools.output)
}
~~~

**`sourceSets.tools.output`** contains compiled classes and processed resources of `tools`. The `Jar` task receives a file collection attached to the source set output; Gradle can infer the build input dependencies. To be explicit, add **`dependsOn(tasks.named('toolsClasses'))`**.

**`archiveClassifier.set('tools')`** names the output **`source-set-lab-1.0.0-tools.jar`** under matching project name/version. It does **not** include the main JAR or external runtime dependencies; this is not a fat/uber JAR.

### 8.3. Wiring `toolsJar` into `assemble`

~~~groovy
tasks.named('assemble') {
    dependsOn(toolsJarTask)
}
~~~

In the Java plugin lifecycle:

~~~text
build
  |
  +-- check
  |     +-- test
  |     +-- integrationTest (wired by you)
  |
  +-- assemble
        +-- jar           (sourceSets.main.output)
        +-- toolsJar      (sourceSets.tools.output; wired by you)
~~~

**`build`** depends on **`check`** and **`assemble`**, so a single **`./gradlew build`** runs integration tests and creates `toolsJar` once these task wirings are in place.

Do not confuse:

- **`tasks.register('toolsJar', Jar)`** creates a task runnable directly;
- **`assemble.dependsOn(toolsJar)`** makes the extra packaging part of the `assemble` lifecycle;
- **`check.dependsOn(integrationTest)`** makes the extra verification part of the `check` lifecycle;
- **`publishing`** is a separate system: building `toolsJar` does not publish it automatically.

### 8.4. Adding into the main JAR: possible, but requires justification

If you truly need `tools` output inside the production JAR:

~~~groovy
tasks.named('jar', Jar) {
    from(sourceSets.tools.output)
}
~~~

This is an **alternative** to a separate `toolsJar`; **do not apply it simultaneously in the lab** if you want two distinct JARs. Merging can lead to:

- Class/resource name collisions;
- Needing a **`duplicatesStrategy`** policy when files collide;
- Runtime dependencies of `tools` not being packaged automatically by **`from(tools.output)`** alone;
- Production artifacts shipping operational code or resources that should not be public.

**Strictly avoid adding `sourceSets.integrationTest.output` into the main JAR** if it holds test code, test fixtures, mock data, or credentials. Only package test resources/utilities intentionally under strict control.

### 8.5. An extra JAR does not automatically create a variant/publication

**`toolsJar`** is an archive task. It does not automatically become an outgoing variant of the Java component and is not automatically published by **`maven-publish`**. If external consumers must select a dedicated `tools` artifact, you must:

- Configure **`MavenPublication`** and `artifact` if only adding a classified artifact;
- Or create a **feature variant/consumable configuration** with attributes, capabilities, and dependencies when variant-aware resolution is required;
- Inspect Gradle Module Metadata/POM and consumer behavior;
- Never assume an artifact emitted into **`build/libs`** is already published.

Example **illustrative publishing snippet** only (requires **`maven-publish`** plus suitable repositories/credentials):

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifact(tasks.named('toolsJar'))
        }
    }
}
~~~

Do not use this publishing snippet in the main lab, as the lab checks only local `assemble`. It attaches a classified artifact to the publication, without automatically defining a full feature variant for Gradle consumer dependency resolution.

## 9. Complete Java 17 example: `integrationTest` and `tools` source sets

This lab creates **a Java project** with two additional source sets:

- **`integrationTest`**: JUnit 5 test verifying production classes and a resource fixture;
- **`tools`**: Java CLI using production classes and a tool resource, packaged into a separate **`toolsJar`**.

The project uses the **`application`** plugin for a **`run`** task on `main`, a Java 17 toolchain, JUnit Jupiter dependencies from Maven Central, and Gradle Groovy DSL.

### 9.1. Directory tree

~~~text
source-set-lab/
├── settings.gradle
├── build.gradle
├── gradlew                    # Wrapper generated once
├── gradlew.bat                # Wrapper generated once
├── gradle/wrapper/...         # Wrapper generated once
└── src/
    ├── main/
    │   └── java/demo/
    │       ├── Greeting.java
    │       └── Main.java
    ├── test/
    │   └── java/demo/GreetingTest.java
    ├── integrationTest/
    │   ├── java/demo/integration/FlowIntegrationTest.java
    │   └── resources/flow/status.txt
    └── tools/
        ├── java/demo/tools/ToolMain.java
        └── resources/tool.properties
~~~

Choose a Gradle Wrapper compatible with the JDK running Gradle and the Java 17 toolchain. Starting from a fresh repo without a Wrapper, run **`gradle wrapper`** with an installed Gradle CLI, then commit **`gradlew`**, **`gradlew.bat`**, and **`gradle/wrapper/`**. You do not need to create **`src/main/resources`** if the project has no production resources.

### 9.2. `settings.gradle`

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'source-set-lab'
~~~

**`mavenCentral()`** downloads JUnit dependencies. **`FAIL_ON_PROJECT_REPOS`** prevents uncontrolled repository declarations inside `build.gradle`. The lab uses no external Gradle plugins; **`application`** is a core plugin, so no plugin portal is needed to resolve an external plugin.

### 9.3. `build.gradle` — complete configuration

~~~groovy
plugins {
    id 'application'
}

group = 'demo'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

// Create 2 additional source sets beyond main and test.
sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'

        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }

    tools {
        java.srcDir 'src/tools/java'
        resources.srcDir 'src/tools/resources'

        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}

// Inherit production dependencies where appropriate.
configurations {
    integrationTestImplementation.extendsFrom implementation
    integrationTestRuntimeOnly.extendsFrom runtimeOnly

    toolsImplementation.extendsFrom implementation
    toolsRuntimeOnly.extendsFrom runtimeOnly
}

// Each test source set declares its own JUnit dependencies.
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'

    integrationTestImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    integrationTestRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

def integrationTestTask = tasks.register('integrationTest', Test) {
    description = 'Runs integration tests'
    group = 'verification'

    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath

    dependsOn(tasks.named('integrationTestClasses'))
    shouldRunAfter(tasks.named('test'))
    useJUnitPlatform()
}

tasks.named('check') {
    dependsOn(integrationTestTask)
}

def toolsJarTask = tasks.register('toolsJar', Jar) {
    group = 'build'
    description = 'Packages tools source set separately'
    archiveClassifier.set('tools')

    from(sourceSets.tools.output)
    dependsOn(tasks.named('toolsClasses'))
}

tasks.named('assemble') {
    dependsOn(toolsJarTask)
}

tasks.register('runTools', JavaExec) {
    group = 'application'
    description = 'Runs CLI from tools source set'
    mainClass.set('demo.tools.ToolMain')
    classpath = sourceSets.tools.runtimeClasspath
    dependsOn(tasks.named('toolsClasses'))
}
~~~

This is the **entire `build.gradle`** for the lab, not a fragment depending on another custom plugin file.

Explanation of key wirings:

1. **`application`** applies Java plugin capabilities and creates **`run`**, **`jar`**, **`check`**, **`assemble`**, **`build`**, and related tasks.
2. **`sourceSets.integrationTest`** and **`sourceSets.tools`** create separate models; they do not inject code into `main`.
3. **`compileClasspath += sourceSets.main.output`** lets compilation of both additional source sets see **`demo.Greeting`**.
4. **`runtimeClasspath += sourceSets.main.output`** supplies production classes/resources when running integration tests or `ToolMain`.
5. **`configurations.extendsFrom`** shares only dependency declarations from production scopes; it does not merge source code.
6. **`integrationTestImplementation`** and **`integrationTestRuntimeOnly`** add JUnit separately for `integrationTest`, without assuming `testImplementation` is inherited automatically.
7. **`integrationTestTask`** sets test class dirs, classpath, and framework; then **`check.dependsOn(integrationTestTask)`** turns the suite into a quality gate.
8. **`toolsJarTask`** packages **`tools.output`**, assigns classifier **`tools`**, and wires into **`assemble`**.
9. **`runTools`** runs `ToolMain` with `tools.runtimeClasspath`; it does not require the Java `application` plugin to know `tools`'s `mainClass`.
10. **`shouldRunAfter`** only prefers running integration tests after unit tests when both are selected; it adds no dependency between the two suites.

### 9.4. `src/main/java/demo/Greeting.java`

~~~java
package demo;

public final class Greeting {
    private Greeting() {
    }

    public static String say(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

Class **`Greeting`** is production code of the `main` source set, shared by unit tests, integration tests, and tools.

### 9.5. `src/main/java/demo/Main.java`

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("APP=" + Greeting.say("Gradle"));
    }
}
~~~

**`Main`** is the entry point of the `application` plugin. The **`run`** task uses **`application.mainClass`** to launch it.

### 9.6. `src/test/java/demo/GreetingTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void greetsByName() {
        assertEquals("Xin chào, Gradle!", Greeting.say("Gradle"));
    }
}
~~~

The **`test`** task created by the Java plugin uses **`src/test/java`** and **`testImplementation`/`testRuntimeOnly`** in `build.gradle`. This is a unit test, **not** an `integrationTest` merely because of its class name suffix.

### 9.7. `src/integrationTest/java/demo/integration/FlowIntegrationTest.java`

~~~java
package demo.integration;

import demo.Greeting;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class FlowIntegrationTest {
    @Test
    void greetsAndLoadsFixture() throws IOException {
        assertEquals(
                "Xin chào, Integration!",
                Greeting.say("Integration"));

        try (InputStream input = getClass()
                .getResourceAsStream("/flow/status.txt")) {
            assertNotNull(input, "Missing integration fixture");

            String fixture = new String(
                    input.readAllBytes(),
                    StandardCharsets.UTF_8).strip();

            assertEquals("PING-OK", fixture);
        }
    }
}
~~~

Verification points:

- **`demo.Greeting`** comes from **`sourceSets.main.output`** on `integrationTest` compile/runtime classpaths.
- **`org.junit.jupiter.api.Test`** comes from **`integrationTestImplementation`**.
- **`/flow/status.txt`** comes from **`processIntegrationTestResources`**, placed on `integrationTest`'s `runtimeClasspath`.
- **`assertNotNull`** gives a clear error if the resource is missing; **`try-with-resources`** closes the `InputStream`.
- **`readAllBytes()`** and **`strip()`** are supported in Java 17.
- The unit-test **`test`** task does not scan **`src/integrationTest/java`**; this test belongs exclusively to the `integrationTest` task.

### 9.8. `src/integrationTest/resources/flow/status.txt`

UTF-8 file content, single line:

~~~text
PING-OK
~~~

Gradle copies/processes that resource into `integrationTest`'s resource output. On the runtime classpath, resource path **`/flow/status.txt`** corresponds to **`flow/status.txt`** relative to the resource root.

### 9.9. `src/tools/java/demo/tools/ToolMain.java`

~~~java
package demo.tools;

import demo.Greeting;
import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class ToolMain {
    private ToolMain() {
    }

    public static void main(String[] args) throws IOException {
        Properties config = new Properties();

        try (InputStream input = ToolMain.class
                .getResourceAsStream("/tool.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing tool.properties");
            }
            config.load(input);
        }

        String mode = config.getProperty("mode");
        if (mode == null || mode.isBlank()) {
            throw new IllegalStateException("Missing mode");
        }

        System.out.println(
                "TOOL[" + mode + "] " + Greeting.say("Tools"));
    }
}
~~~

**`ToolMain`** belongs to the **`tools`** source set, not `main`. When compiling it, **`Greeting`** is available via **`tools.compileClasspath += main.output`**. When running it, **`Greeting`** and `tool.properties` are available via `tools.runtimeClasspath`.

### 9.10. `src/tools/resources/tool.properties`

~~~properties
mode=DEMO
~~~

The file uses ASCII characters, so **`Properties.load(InputStream)`** reads it cleanly without special charset concerns. If replaced with complex Unicode text, configure reading properties with the intended encoding/Reader rather than assuming `Properties.load(InputStream)` uses UTF-8.

### 9.11. Commands to run on Linux/macOS

~~~bash
./gradlew --version
./gradlew sourceSets
./gradlew tasks --all
./gradlew compileIntegrationTestJava
./gradlew integrationTest
./gradlew check
./gradlew toolsClasses
./gradlew toolsJar
./gradlew assemble
./gradlew clean build
./gradlew -q run
./gradlew -q runTools
~~~

**Exact stdout line from Java `Main` via `run`:**

~~~text
APP=Xin chào, Gradle!
~~~

**Exact stdout line from Java `ToolMain` via `runTools`:**

~~~text
TOOL[DEMO] Xin chào, Tools!
~~~

Gradle may still print task logs, daemon messages, warnings, and success banners. Those two blocks are **the stdout printed by Java code**, not the entire console output of the Gradle command.

After **`./gradlew clean build`**, with code and JUnit dependencies resolvable, both unit tests and integration tests are run by **`check`**, and both JARs are created by **`assemble`**.

On a successful build, expected artifacts are:

~~~text
build/libs/source-set-lab-1.0.0.jar
build/libs/source-set-lab-1.0.0-tools.jar
~~~

To inspect contents:

~~~bash
jar tf build/libs/source-set-lab-1.0.0.jar
jar tf build/libs/source-set-lab-1.0.0-tools.jar
~~~

The main JAR should contain **`demo/Main.class`** and **`demo/Greeting.class`**, while the tools JAR should contain **`demo/tools/ToolMain.class`** and **`tool.properties`**. Do not require exact line ordering since JARs may include manifest/directory entries and tool-dependent ordering.

**Neither `FlowIntegrationTest.class` nor `GreetingTest.class` should appear in the production JAR or tools JAR.** If they do, check whether a `Jar` task accidentally included **`sourceSets.test.output`** or **`sourceSets.integrationTest.output`**.

### 9.12. Running both JARs with the Java launcher

**The main JAR** does not automatically get a **`Main-Class`** manifest to run with **`java -jar`** merely because Gradle knows **`application.mainClass`**. Use an explicit classpath and main class name:

~~~bash
java -cp build/libs/source-set-lab-1.0.0.jar demo.Main
~~~

Result:

~~~text
APP=Xin chào, Gradle!
~~~

**`ToolMain` needs both the tools JAR and the main JAR** because the tools JAR does not contain `Greeting`:

~~~bash
java -cp "build/libs/source-set-lab-1.0.0.jar:build/libs/source-set-lab-1.0.0-tools.jar" demo.tools.ToolMain
~~~

Result:

~~~text
TOOL[DEMO] Xin chào, Tools!
~~~

Colon **`:`** is the classpath separator on Linux/macOS. Do not run **`java -jar tools.jar`** expecting it to discover the main JAR automatically; a classifier does not configure a runtime classpath or manifest `Main-Class`.

### 9.13. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat sourceSets
.\gradlew.bat tasks --all
.\gradlew.bat integrationTest
.\gradlew.bat check
.\gradlew.bat toolsJar
.\gradlew.bat assemble
.\gradlew.bat clean build
.\gradlew.bat -q run
.\gradlew.bat -q runTools

jar tf build\libs\source-set-lab-1.0.0.jar
jar tf build\libs\source-set-lab-1.0.0-tools.jar

java -cp "build\libs\source-set-lab-1.0.0.jar;build\libs\source-set-lab-1.0.0-tools.jar" demo.tools.ToolMain
~~~

On Windows, the classpath separator is **`;`**. If PowerShell displays Vietnamese accents improperly, adjust terminal/encoding settings without breaking classpath or source files.

### 9.14. Verifying Java 17 standalone with `javac`/`java`

To verify production and tools Java code without relying on Gradle tasks, run from the project directory.

Linux/macOS:

~~~bash
mkdir -p out

javac --release 17 -d out \
  src/main/java/demo/Greeting.java \
  src/main/java/demo/Main.java \
  src/tools/java/demo/tools/ToolMain.java

cp src/tools/resources/tool.properties out/tool.properties

java -cp out demo.Main
java -cp out demo.tools.ToolMain
~~~

Stdout in order:

~~~text
APP=Xin chào, Gradle!
TOOL[DEMO] Xin chào, Tools!
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -d out src\main\java\demo\Greeting.java src\main\java\demo\Main.java src\tools\java\demo\tools\ToolMain.java

Copy-Item src\tools\resources\tool.properties out\tool.properties

java -cp out demo.Main
java -cp out demo.tools.ToolMain
~~~

**The `javac` commands above intentionally skip compiling JUnit files**, because JUnit classes require external JAR classpaths. To verify integration test compilation, test execution, source sets, classpath wiring, and packaging, use the **Gradle Wrapper** as in sections 9.11/9.13. Do not treat standalone `javac` compilation as proof that Gradle build configuration is right.

## 10. Verifying source sets, classpaths, and task graph

### 10.1. `sourceSets` task

The Java plugin provides a report:

~~~bash
./gradlew sourceSets
~~~

It describes all source sets and related details. When encountering directory naming bugs, compare actual directories against the report output.

### 10.2. Task listing

~~~bash
./gradlew tasks --all
~~~

Check for these tasks:

~~~text
compileJava
compileTestJava
compileIntegrationTestJava
compileToolsJava
processIntegrationTestResources
processToolsResources
integrationTestClasses
toolsClasses
integrationTest
toolsJar
runTools
check
assemble
build
~~~

This list shows **which tasks exist in the lab**. They are not all executed when running **`tasks --all`**; that command performs task discovery, not task execution.

### 10.3. Dependency reports per source set

~~~bash
./gradlew dependencies --configuration integrationTestCompileClasspath
./gradlew dependencies --configuration integrationTestRuntimeClasspath
./gradlew dependencies --configuration toolsCompileClasspath
./gradlew dependencies --configuration toolsRuntimeClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

By design:

- **`integrationTestCompileClasspath`** has JUnit and main output per source set setup.
- **`integrationTestRuntimeClasspath`** has integrationTest output, main output, JUnit API/engine/launcher, and required dependencies.
- **`toolsCompileClasspath`/`toolsRuntimeClasspath`** serve `ToolMain` and do not need JUnit.
- `main`'s **`runtimeClasspath`** must not include `integrationTest` or `tools` outputs.

Note that the **`dependencies` report** primarily displays the dependency graph and does not always list file directories like **`sourceSets.main.output`** added via **`+=`**. When inspecting individual file paths, inspect **`JavaCompile.classpath`** or **`JavaExec`/`Test.classpath`** appropriately, avoiding printing sensitive info in CI.

### 10.4. Dry run to read the task graph

~~~bash
./gradlew check --dry-run
./gradlew assemble --dry-run
./gradlew build --dry-run
~~~

**`--dry-run`** lets you observe scheduled tasks without running normal actions. Use it to verify:

- **`check`** includes `integrationTest`;
- **`assemble`** includes `toolsJar`;
- **`build`** includes both `check` and `assemble` branches;
- compile/resource/classes tasks for the source sets are in the graph when needed.

**`--dry-run` does not prove JUnit actually executes or JARs have the right contents.** Run a real build and inspect reports/artifacts. Console line order is not a stable API to depend on.

### 10.5. Test reports

Java `Test` tasks write test results and HTML reports under **`build/test-results/`** and **`build/reports/tests/`** named after the task:

~~~text
build/test-results/test/
build/test-results/integrationTest/
build/reports/tests/test/
build/reports/tests/integrationTest/
~~~

Paths can change if custom report destinations are configured. These are valuable evidence to distinguish "task was in the graph" from "JUnit actually discovered and ran tests."

**Do not conflate** the **`test`** report with **`integrationTest`**; they use separate source sets, classpaths, and reports. If CI collects JUnit XML, include both paths so integration test results are visible.

## 11. JVM Test Suite plugin: alternative for integration tests

Modern Gradle offers the **JVM Test Suite plugin** to declare test suites at a high level instead of creating every `SourceSet` and `Test` task manually. Documentation marks portions as **incubating** in some versions; check your Gradle Wrapper/plugin version before migrating.

An **illustrative alternative snippet**:

~~~groovy
plugins {
    id 'java-library'
    id 'jvm-test-suite'
}

testing {
    suites {
        test {
            useJUnitJupiter()
        }

        integrationTest(JvmTestSuite) {
            useJUnitJupiter()

            dependencies {
                implementation project()
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(test)
                    }
                }
            }
        }
    }
}

tasks.named('check') {
    dependsOn(testing.suites.integrationTest)
}
~~~

**Do not paste this block into the section 9 lab**, because it creates configurations/tasks named **`integrationTest`** colliding with the manual setup. Choose **one** model per suite, never both at once.

Advantages of JVM Test Suite:

- Creates source sets, test tasks, and suite/target models by convention;
- DSL for test frameworks like **`useJUnitJupiter()`**;
- Declares suite dependencies in a unified model;
- Scales cleanly to functional/contract suites where supported by the Gradle version/plugin.

However, if you need a **`tools` source set and a separate JAR**, you still must design **`Jar`/`JavaExec`** tasks or another plugin for proper packaging. JVM Test Suite does not turn arbitrary custom source sets into `assemble` artifacts.

### 11.1. Manual SourceSet vs. JVM Test Suite

| Criterion | Manual SourceSet + Test task | JVM Test Suite |
| --- | --- | --- |
| Control over Java/resource dirs | High | Dedicated `sources` DSL |
| Manual `testClassesDirs`/`classpath` setup | Yes | Handled largely by plugin |
| Framework/dependency integration | Manual configuration | Built-in DSL |
| Wiring to `check` | Still needs decision | Still needs wiring as a quality gate |
| Suitability for `toolsJar` | Very direct | Does not replace `Jar` task |
| Learning Gradle internals | Great for learning | Great for large multi-suite builds |
| API stability | Long-standing Java SourceSet API | Check lifecycle/incubating status per Gradle version |

The lab uses **manual SourceSet** to expose compile/test/packaging wiring clearly, not because JVM Test Suite is wrong.

## 12. Source sets and Java versions/toolchains

The Java plugin allows configuring a toolchain:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

In the lab, compilation for `main`/`test`/`integrationTest`/`tools` uses Java compile tasks managed by the same Java plugin, so they share the toolchain convention. If one source set must target another Java version, configure the corresponding **`JavaCompile`** task explicitly and verify API/bytecode compatibility.

Illustrative example:

~~~groovy
tasks.named('compileToolsJava', JavaCompile) {
    options.release.set(17)
}
~~~

**`options.release = 17`** only works when the JDK compiler supports **`--release 17`**; it neither downloads a JDK nor makes Java 21 code run on Java 17. In the main lab, the Java 17 toolchain is already enough, so no extra override is needed.

### 12.1. A Java source set does not automatically grant access to test internals

The **`integrationTest`** source set in the lab sees production output. It does not automatically see **`src/test/java`** classes. If integration tests need shared helpers with unit tests, consider:

- Extracting helpers into **test fixtures**;
- Creating a separate helpers source set with clear scope/lifecycle;
- Or moving shared helpers into an independent testing library.

Do not dump `sourceSets.test.output` onto every `integrationTest` `runtimeClasspath` just to silence import errors quickly; that couples integration tests tightly to private unit-test helpers and reduces isolation.

### 12.2. Java Module System and `module-info.java`

If production uses **`module-info.java`** (JPMS), additional source sets may require configuring **module path**, **`--patch-module`**, **`--add-reads`**, or testing as separate black-box modules. The lab's classpath model does not use JPMS and runs as a standard Java classpath app.

Do not assume adding **`sourceSets.main.output`** to `compileClasspath` suffices for every JPMS case. For black-box integration tests, you can build the production artifact and invoke it as an external process/API instead of touching internal packages.

## 13. Packaging: JAR, distribution, publishing, and variants

### 13.1. `assemble` does not mean `publish`

**`assemble`** builds required artifacts locally. **`publish`** (when `maven-publish` is applied) uploads publications to a repository. Wiring **`toolsJar`** into **`assemble`** does not cause Gradle to automatically add `toolsJar` to a Maven publication.

If tools must be published, design a dedicated publication/artifact and verify repository credentials/metadata. Never include test files in publications simply because local builds generated them.

### 13.2. Application distributions do not automatically bundle every source set

The Application plugin builds distributions for the main production application and its dependencies. **`toolsJar`** built by `assemble` is **not automatically injected into the application distribution or start scripts**.

To distribute the tools CLI, configure a separate distribution, separate start script, or suitable plugin/layout. Never assume that because **`build/libs`** has two JARs, **`installDist`** automatically includes and launches both entry points.

### 13.3. Fat JAR vs. `toolsJar`

Task:

~~~groovy
tasks.register('toolsJar', Jar) {
    archiveClassifier.set('tools')
    from(sourceSets.tools.output)
}
~~~

packages only `tools` outputs. It does **not** merge JARs from `runtimeClasspath`. Bundling dependency JARs into one archive requires a controlled uber-JAR/shadow strategy handling duplicate resources, licenses, service descriptors, and bytecode compatibility. Do not carelessly use **`zipTree`** to pull JUnit and production dependencies into one JAR.

### 13.4. Variants and capabilities

The Java Library Plugin exposes variants like **`apiElements`/`runtimeElements`** for the main Java component. Creating **`toolsJar`** does not automatically publish a new variant with a capability for `tools`. If other modules need to consume the `tools` artifact via variant-aware dependency resolution, register a **feature variant** or consumable configuration with matching attributes/capabilities/metadata.

Do not confuse **source set**, **variant**, and **artifact**:

- A source set organizes sources/classes/resources;
- A `Jar` task packages outputs into an artifact;
- A variant describes one usage of a component and can carry artifacts plus metadata/dependencies;
- A publication publishes artifacts/metadata for external consumers.

One source set can feed multiple tasks and artifacts; one variant can select multiple artifact sets, not necessarily 1:1.

## 14. Test reports, coverage, and CI quality gates

### 14.1. `check` is the shared quality gate

After configuring:

~~~groovy
tasks.named('check') {
    dependsOn(tasks.named('integrationTest'))
}
~~~

CI running **`./gradlew check`** executes both unit tests and integration tests. If an integration test fails, the build exits with a non-zero status by default unless **`ignoreFailures`** was intentionally altered—which is normally undesirable for a quality gate.

**Do not run integration tests implicitly** when requesting only **`:app:run`** or **`jar`** unless there is a genuine build dependency. Keeping lifecycles separate lets developers iterate fast on what they need while CI runs full checks.

### 14.2. HTML and XML reports

When CI collects test reports, configure collection of:

~~~text
build/test-results/test/*.xml
build/test-results/integrationTest/*.xml
~~~

The **`*`** is an illustrative glob pattern, not a literal filename. Each `Test` task writes its own reports when executed and reports are enabled.

Never assume **`integrationTest`** having 0 tests with `BUILD SUCCESSFUL` is acceptable. Check actual test counts and outcomes. In modern Gradle, test framework runtime dependencies/launchers must be declared explicitly; relying on leaked Gradle internal dependencies can break upon upgrading.

### 14.3. JaCoCo does not automatically aggregate every `Test` task

If the project uses **`jacoco`**, **`jacocoTestReport`** normally attaches to the default `Test` task or specific configuration. A custom **`integrationTest`** task may need its own coverage settings, execution data destination, or report aggregation.

Do not assume default coverage reports include integration tests without verifying source files and execution data. To aggregate both unit and integration coverage, configure JaCoCo reporting/aggregation accordingly and ensure all tasks ran.

### 14.4. Integration tests often need external resources

When integration tests require databases, HTTP servers, or Docker:

- Provision isolated resources per test suite/run;
- Minimize reliance on hardcoded ports or shared mutable state;
- Use timeouts, health checks, and cleanup;
- Never commit credentials inside **`src/integrationTest/resources`**;
- Consider Gradle Build Services or CI orchestration to manage expensive resources;
- Tune **`maxParallelForks`** and parallelism responsibly;
- Distinguish **source set wiring** from **external service lifecycles**.

Adding a new source set organizes code and Gradle tasks; it does not start databases or guarantee test isolation on its own.

## 15. Common mistakes and troubleshooting

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| **`compileIntegrationTestJava cannot find symbol Greeting`** | Main output missing on `integrationTest` `compileClasspath` | **`compileClasspath += sourceSets.main.output`** |
| JUnit **`org.junit.jupiter.api.Test`** not found | Missing `integrationTestImplementation` or source set declared after `dependencies` block | Declare source set before `dependencies`, add JUnit in right config |
| **`ClassNotFoundException`** when running `integrationTest` | `runtimeClasspath` lacks main output or JUnit runtime | Wire `main.output` and `integrationTestRuntimeOnly`, inspect deps |
| **`No tests found for given includes`** | Wrong `testClassesDirs`, test not compiled, or filter mismatch | Check `sourceSet.output.classesDirs`, `Test` task, test filters |
| **`integrationTest`** task does not exist | Created source set without registering `Test` task | **`tasks.register('integrationTest', Test)`** |
| Task exists yet **`check`** skips it | Missing **`check.dependsOn`** | Wire task provider into `check` |
| JUnit tests not discovered | Missing `useJUnitPlatform` or Engine/Launcher | **`useJUnitPlatform()`**, declare JUnit dependencies |
| **`toolsJar`** not built during `assemble` | Not wired into `assemble` | **`assemble.dependsOn(toolsJar)`** |
| `toolsJar` missing `ToolMain` | Wrong `from` source set output or `toolsClasses` not built | **`from(sourceSets.tools.output)`**, check `toolsClasses` |
| `toolsJar` missing `tool.properties` | Resource in wrong folder or `processToolsResources` issue | Put at **`src/tools/resources/tool.properties`**, inspect task/resources |
| **`java -jar tools.jar`** fails | Missing `Main-Class`/main JAR/classpath | Use **`java -cp main.jar:tools.jar demo.tools.ToolMain`** |
| **`NoClassDefFoundError demo/Greeting`** running `toolsJar` alone | `toolsJar` does not contain main classes | Include main JAR on runtime classpath; not a fat JAR |
| Main JAR contains integration tests | `jar` task accidentally took `integrationTest.output` | Keep **`jar`** on `main`, build separate archive if needed |
| **`Duplicate entry`** when building JAR | Merged outputs with overlapping classes/resources | Separate outputs, rename files, use `duplicatesStrategy` only intentionally |
| Test resources fail to load | Missing leading `/` in resource path or missing from classpath | Verify resource root, **`getResourceAsStream("/flow/status.txt")`** |
| Unit and integration tests unintentionally share dependencies | Overly broad `extendsFrom` | Scope declarations per source set, reduce coupling |
| Integration tests run before unit tests | No ordering preference, scheduler differs from expectations | **`shouldRunAfter(test)`** when both are selected |
| Wrong compiler JDK version | Toolchain missing/unprovisioned | Install/configure Java 17 toolchain and matching Gradle Wrapper |
| CI has only unit-test reports | Did not run `check` or missed `integrationTest` reports | Wire `check`, collect both test XML directories |
| Gradle **`UP-TO-DATE`** hides compile/test output | Inputs/outputs unchanged, task skipped re-run | Check task outcomes; use **`--rerun-tasks`** only to investigate |
| `toolsJar` missing from Maven repo | `assemble` differs from `publish`, missing publication | Configure `MavenPublication`/artifact/feature appropriately |
| IntelliJ marks `integrationTest` as production sources | IDE import did not recognize test source set | Reimport Gradle, configure test roots per IDE plugin |
| Classpath changes have no effect | Overwrote instead of appending, or edited wrong source set | Inspect **`sourceSets`** report and use **`+=`** on classpaths |

### 15.1. Ordered diagnostic checklist

~~~text
Additional source set not working?
           |
           v
1. Using the right Gradle Wrapper and project root?
           |
           v
2. Does sourceSets list integrationTest/tools as expected?
           |
           v
3. Do Java/resource dirs have files at valid packages/paths?
           |
           v
4. Does compileClasspath include main.output and required deps?
           |
           v
5. Does runtimeClasspath include output, main.output, and runtime libs?
           |
           v
6. Do compile...Java / process...Resources / ...Classes succeed?
           |
           v
7. Do custom Test/JavaExec/Jar tasks have proper classpath/from?
           |
           v
8. Do check/assemble dependOn the additional tasks?
           |
           v
9. Do test reports / JAR contents / stdout match reality?
           |
           v
10. Are CI caches, toolchains, and external services configured?
~~~

### 15.2. Specific commands

~~~bash
./gradlew --version
./gradlew sourceSets
./gradlew tasks --all
./gradlew dependencies --configuration integrationTestRuntimeClasspath
./gradlew compileIntegrationTestJava --info
./gradlew integrationTest --stacktrace
./gradlew check --dry-run
./gradlew assemble --dry-run
./gradlew toolsJar --info
jar tf build/libs/source-set-lab-1.0.0-tools.jar
~~~

Do not delete **`~/.gradle`**, alter repositories, or disable test quality gates merely because a task did not run. Start by checking the source set name, task classpath, and dependency graph; diagnose the cause before reaching for **`clean`**/**`--rerun-tasks`**.

## 16. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| "Adding `sourceSets.integrationTest` automatically creates an `integrationTest` task." | Compile/classes tasks are created; the `Test` task must be registered manually or via JVM Test Suite. |
| "Having `testImplementation` lets `integrationTest` use JUnit." | Not inherited automatically; declare `integrationTestImplementation` or use `extendsFrom` intentionally. |
| "Main sources must be added to `integrationTest.java.srcDirs`." | No; put `main.output` on compile/runtime classpaths. |
| "`runtimeClasspath = main.output` is enough." | Use **`+=`** to preserve the source set's own output and dependencies. |
| "`shouldRunAfter(test)` forces `test` to always run before `integrationTest`." | Only orders them when both are selected; does not add a task dependency. |
| "`check` automatically runs all `Test` tasks in the build." | No; requires `dependsOn` or plugin wiring. |
| "`assemble` automatically packages every source set." | No; requires an archive task and `assemble.dependsOn`. |
| "A `tools`-classified JAR runs standalone." | No; requires runtime classpath, `Main-Class`/entry point, and dependencies. |
| "`toolsJar` is a Gradle variant." | It is only an archive task until modeled as a publication/variant. |
| "Default test reports cover all test source sets." | Each `Test` task writes its own results; CI must collect all of them. |
| "A `sourceSet` is a subproject." | One project can have many source sets; a subproject is a separate `Project`. |
| "A Java toolchain is installed just by writing `JavaVersion.of(17)`." | Toolchains require an installed JDK or configured provisioning. |
| "Packaging `integrationTest` classes into the main JAR is convenient." | Can leak test code/fixtures/secrets and corrupt artifact purpose. |
| "A passing build proves 100% of tests ran." | Inspect task outcomes and report test counts, not just exit code. |

## 17. Practice exercises

### Exercise 1 — Renaming a source set

Rename **`integrationTest`** to **`intTest`** inside **`sourceSets`** and update:

- **`intTestImplementation`**;
- **`intTestRuntimeOnly`**;
- **`compileIntTestJava`**, **`intTestClasses`**;
- **`sourceSets.intTest.output.classesDirs`**;
- **`sourceSets.intTest.runtimeClasspath`**.

Keeping the execution task named **`integrationTest`** also works; the **`Test`** task name does not have to match the source set name. Why does Gradle name compilation tasks after the source set while you name the custom `Test` task yourself?

### Exercise 2 — Removing main output

Temporarily remove:

~~~groovy
compileClasspath += sourceSets.main.output
~~~

from the `integrationTest` source set and run **`compileIntegrationTestJava`**. Why does importing **`demo.Greeting`** fail? Restore it and explain the difference between wiring **compiled main output** vs. copying **`src/main/java`** into `integrationTest` source dirs.

### Exercise 3 — Removing runtime classpath

Temporarily remove:

~~~groovy
runtimeClasspath += sourceSets.main.output
~~~

from `integrationTest` and run **`integrationTest`**. If compilation still succeeds, why does runtime fail to load the production class? Restore the configuration line.

### Exercise 4 — Removing the JUnit runtime launcher

Temporarily remove:

~~~groovy
integrationTestRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
~~~

Try **`integrationTest`** on current Gradle. Note any error or warning regarding JUnit Platform runtime/launcher, then restore it. Do not add JUnit to `testImplementation` of the `test` source set to fix `integrationTest`.

### Exercise 5 — Unwired from `check`

Temporarily remove:

~~~groovy
tasks.named('check') {
    dependsOn(integrationTestTask)
}
~~~

Run **`check --dry-run`**. Why is **`integrationTest`** absent from the graph even though the task still exists? Restore `dependsOn` before using in CI.

### Exercise 6 — Unwired from `assemble`

Remove **`assemble.dependsOn(toolsJarTask)`**, run **`clean assemble`**, and inspect **`build/libs`**. Why is the default main JAR built while `toolsJar` may be missing? Restore the task wiring.

### Exercise 7 — Inspecting artifact contents

Run **`clean build`**, then:

~~~bash
jar tf build/libs/source-set-lab-1.0.0.jar
jar tf build/libs/source-set-lab-1.0.0-tools.jar
~~~

List classes/resources belonging to `main` and `tools`; confirm neither JAR contains JUnit test classes. If you deliberately added **`from(sourceSets.integrationTest.output)`** to the main JAR, why could that be a quality or security defect?

### Exercise 8 — Adding a dedicated resource

Add **`src/tools/resources/version.txt`** and update `ToolMain` to read it. Why are **`processToolsResources`** and `tools` `runtimeClasspath` needed, while **`compileToolsJava`** does not directly compile the `.txt` file?

### Exercise 9 — Trying JVM Test Suite

Create an experimental branch and migrate `integrationTest` from a manual source set + `Test` task to **JVM Test Suite**. Keep **`toolsJar`** as is. Compare line counts, API compatibility, and what still needs wiring into `check`/`assemble`.

## 18. Self-check questions

1. What is a source set? How does it differ from a `Project` and a `Task`?
2. Which source sets does the Java plugin create by default?
3. Creating **`sourceSets.integrationTest`** introduces which compile/resource/classes tasks?
4. Why isn't an **`integrationTest` `Test` task** automatically created and wired into **`check`**?
5. What problem does **`compileClasspath += sourceSets.main.output`** solve?
6. Why is **`+=`** safer than **`=`** when merely adding main output?
7. Does **`integrationTestImplementation`** automatically inherit **`testImplementation`**?
8. When should you use **`extendsFrom implementation`** vs. **`extendsFrom testImplementation`**?
9. Which two mandatory properties need careful configuration on a custom `Test` task?
10. What does **`useJUnitPlatform()`** configure when using JUnit 5?
11. Does **`shouldRunAfter`** create a task dependency on its own?
12. When does **`check`** execute `integrationTest`?
13. Which source set output does **`jar`** package by default?
14. When is **`toolsJar`** built and why is **`assemble.dependsOn`** needed?
15. Why doesn't `toolsJar` run standalone when `ToolMain` uses `Greeting`?
16. What does **`archiveClassifier`** determine, and what does it not determine?
17. How does **`build`** differ from **`publish`**?
18. Does **JVM Test Suite** replace a `Jar` task for the `tools` source set?
19. If you want Java 17 and Gradle reports missing toolchains, what should you inspect?
20. To confirm `integrationTest` actually ran, what should you check besides `BUILD SUCCESSFUL`?

**Suggested answers:** (1) a group of Java sources/resources/classpaths/outputs within a project; (2) `main`/`test`; (3) `compileIntegrationTestJava`, `processIntegrationTestResources`, `integrationTestClasses`, and related configs; (4) the Java plugin wires only default `test`, custom suites require explicit configuration; (5) lets integration code reference production classes; (6) preserves existing classpath and dependencies; (7) no; (8) when sharing an explicitly intended dependency scope; (9) `testClassesDirs` and `classpath`; (10) selects JUnit Platform to run Jupiter; (11) no; (12) when `check.dependsOn(integrationTestTask)`; (13) `main.output`; (14) the task can run directly, add dependency if `assemble` must build it; (15) `Greeting` lives in the main JAR, so both are needed on the classpath; (16) the artifact classifier suffix, does not add runtime dependencies/manifest/variant; (17) `build` creates local outputs, `publish` uploads publications to a repo; (18) no; (19) JDK/toolchain/Gradle version/provisioning; (20) test reports, test counts, and task outcomes.

## 19. Checklist before bringing a new source set into CI

- [ ] Source set has a clear name, valid Java/resource directories, and matching packages.
- [ ] Compile/runtime classpaths include production output where needed without copying production sources to compile twice.
- [ ] Dependencies are declared in the proper **`<sourceSet>Implementation`**/**`<sourceSet>RuntimeOnly`**.
- [ ] Unit-test dependencies do not leak into `integrationTest` unnecessarily.
- [ ] Custom `Test` task has proper **`testClassesDirs`**, **`classpath`**, and **`useJUnitPlatform()`**.
- [ ] **`check`** depends on `integrationTest` if CI treats it as a quality gate.
- [ ] **`shouldRunAfter`** is used strictly for ordering preference, never as a substitute for `dependsOn`.
- [ ] Custom `JavaExec` task has proper `mainClass`, `runtimeClasspath`, and output classes.
- [ ] Default JAR contains `main` output; separate JAR takes **`sourceSets.tools.output`**.
- [ ] **`assemble`** depends on `toolsJar` if that archive must be produced alongside main artifacts.
- [ ] JARs contain no test code, sensitive resources, or duplicate entries.
- [ ] Adding an archive task is not confused with publishing a Gradle variant/publication.
- [ ] Gradle Wrapper and Java 17 toolchain are available and compatible with CI runners.
- [ ] CI collects XML/HTML reports for both `test` and `integrationTest`.
- [ ] Test suite reports confirm real executed test cases, not merely task presence.
- [ ] Configuration cache/build cache and test isolation are verified per project requirements.
- [ ] When applying to Kotlin/Android/JPMS, consult plugin-specific source-set/variant/module-path APIs instead of copying pure-Java snippets verbatim.

## 20. Official Gradle Documentation

- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html)
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Gradle — SourceSet API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.SourceSet.html)
- [Gradle — SourceSetContainer API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.SourceSetContainer.html)
- [Gradle — Test Task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html)
- [Gradle — Jar Task API](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html)
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Gradle — Managing Dependencies of JVM Projects](https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html)
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html)

**Key takeaways:** Adding a new source set in a Gradle Java build creates **a dedicated system of sources, resources, classpaths, and compile tasks**. Bringing it into the project workflow requires **explicit wiring**: test source sets need a **`Test` task + `check.dependsOn`**, artifact source sets need a **`Jar` task + `assemble.dependsOn`**, and execution needs **`JavaExec` or the right classpath**. Maintaining clean boundaries among production, unit tests, integration tests, and tools keeps classpaths clean, test reports reliable, JARs free of stray code, and CI quality gates complete.
