# The compileJava, processResources, classes, and testClasses Flow in Gradle

## 1. The Big Picture: Two Branches for Compilation and Resources

In a Java project, **Java code** needs to be compiled into `.class` bytecode, while **resources** such as `.properties`, JSON, XML, images, or templates need to appear on the runtime classpath in the right location. The Gradle Java plugin separates these two parts into different tasks to track inputs/outputs and re-run only the necessary work.

Groovy DSL in `build.gradle`:

~~~groovy
plugins {
    id 'java'
}
~~~

The Java plugin is a **core plugin** bundled with Gradle and does not require a separate plugin version. Key tasks:

- **`compileJava`**: compiles main Java source.
- **`processResources`**: copies or transforms main resources.
- **`classes`**: an aggregate task that depends on `compileJava` and `processResources`; it does not perform compilation again by itself.
- **`compileTestJava`**: compiles Java test source; requires outputs from `main`.
- **`processTestResources`**: copies or transforms test-only resources.
- **`testClasses`**: an aggregate task that depends on `compileTestJava` and `processTestResources`; **it does not run test methods**.
- **`test`**: executes JUnit/TestNG tests with the test runtime classpath.

This lesson belongs to the **Compilation and Resources** group of **Build Tool Gradle**. The goal is to understand inputs/outputs, task graph dependency edges, the `main`/`test` boundary, how to inspect task states, and how to build a working **Java 17 + Groovy DSL + JUnit Jupiter** demo with main resources and test resources.

The `./gradlew` commands are for Linux/macOS; Windows PowerShell uses `.\gradlew.bat`. The demo requires a valid Gradle Wrapper, a Gradle version compatible with Java 17, JDK 17 that Gradle can discover or provision via a toolchain resolver, and Maven Central access if JUnit is not yet cached.

## 2. Source Sets and Standard Directory Structure

The Java plugin creates two source sets:

| Source set | Default Java source | Default resources | Purpose |
| --- | --- | --- | --- |
| `main` | `src/main/java` | `src/main/resources` | Production code/resources |
| `test` | `src/test/java` | `src/test/resources` | Code/resources for testing |

Corresponding tasks:

| Task | Input | Convention output |
| --- | --- | --- |
| `compileJava` | `src/main/java` | `build/classes/java/main` |
| `processResources` | `src/main/resources` | `build/resources/main` |
| `compileTestJava` | `src/test/java` | `build/classes/java/test` |
| `processTestResources` | `src/test/resources` | `build/resources/test` |

Example:

~~~text
project/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
    ├── classes/java/
    │   ├── main/
    │   └── test/
    └── resources/
        ├── main/
        └── test/
~~~

**`sourceSets.main.output`** is the collection of compiled main classes and processed main resources; **`sourceSets.test.output`** is the equivalent for tests. You should not treat each output as a single path. When a project also has Kotlin/Groovy or generated sources, the outputs collection can contain multiple directories.

It is not mandatory for every source directory to contain files. If `src/main/resources` does not exist, the `processResources` task can be `NO-SOURCE` while the build remains valid. If there are no test sources yet, `compileTestJava` or `test` may also have no work to do.

### 2.1. Changing Layout with sourceSets

If the project uses a custom layout:

~~~groovy
sourceSets {
    main {
        java.srcDirs = ['src/product/java']
        resources.srcDirs = ['src/product/resources']
    }
    test {
        java.srcDirs = ['src/unit/java']
        resources.srcDirs = ['src/unit/resources']
    }
}
~~~

This is an **alternative configuration**; do not paste it into the standard demo below unless you have moved the files. The `compileJava` task keeps its original name because it belongs to the `main` source set; what changes is the input directory.

## 3. The Task Graph: Relationships Are What Matter

Simplified graph; a branch beneath a task means the upper task **depends on** the lower task:

~~~text
:classes
  ├── :compileJava
  └── :processResources

:testClasses
  ├── :compileTestJava
  │    └── :classes
  │         ├── :compileJava
  │         └── :processResources
  └── :processTestResources

:test
  └── :testClasses
~~~

`classes` appears twice in the diagram for readability, but it is **the same task in a single DAG**, not two tasks executed twice. Gradle determines the graph from task dependencies and its file inputs/outputs model, not from the order of lines in the build script.

### 3.1. Key Dependency Edges

| Consumer/task | Key tasks that must be ready | Reason |
| --- | --- | --- |
| `classes` | `compileJava`, `processResources` | Main bytecode and main resources |
| `compileTestJava` | `classes`, tasks providing the test compile classpath | Test source uses main output |
| `testClasses` | `compileTestJava`, `processTestResources` | Test bytecode and test resources |
| `test` | `testClasses`, tasks providing the test runtime classpath | Run tests after inputs are ready |
| `jar` | `classes` | Package JAR from main output |
| `assemble` | `jar` in a standard Java project | Produce artifacts |
| `check` | `test` in a standard Java project | Verification |
| `build` | `assemble`, `check` | Packaging and verification |

**Important:** `compileJava` and `processResources` do not directly depend on each other by default. `classes` waits for both. Similarly, `compileTestJava` and `processTestResources` are two separate branches aggregated by `testClasses`. Do not add `mustRunAfter` or `dependsOn` between them just to force logs into the same order.

### 3.2. Why `testClasses` Does Not Prove Tests Passed

The `testClasses` task prepares `.class` files for tests and test resources. It **does not execute `@Test` methods**. If the command:

~~~bash
./gradlew testClasses
~~~

succeeds, you only know that test input preparation is finished. To run JUnit assertions:

~~~bash
./gradlew test
~~~

`test` runs the test framework and generates reports/results. This is a common distinction when writing CI: running `testClasses` cannot replace `test`.

### 3.3. Choosing Commands by Need

| Command | Primary work | Runs tests? | Produces production JAR? |
| --- | --- | --- | --- |
| `./gradlew compileJava` | Compile main Java | No | No |
| `./gradlew processResources` | Process main resources | No | No |
| `./gradlew classes` | Both main branches | No | No |
| `./gradlew compileTestJava` | Main output and compile test Java | No | No |
| `./gradlew processTestResources` | Copy test resources | No | No |
| `./gradlew testClasses` | Main/test outputs | No | No |
| `./gradlew test` | Execute tests | Yes | Not by default |
| `./gradlew jar` | Package JAR from main outputs | No | Yes |
| `./gradlew assemble` | Produce artifacts | Not by default | Yes |
| `./gradlew check` | Test/verification | Yes | Not by default |
| `./gradlew build` | `assemble` + `check` | Yes | Yes |

"Yes" means the task is selected according to the normal graph, **without promising that the task action always re-runs**: Gradle may report `UP-TO-DATE`, `NO-SOURCE`, `FROM-CACHE`, or `SKIPPED`.

## 4. `compileJava`: Processing Source Code

`compileJava` is a task of type **`JavaCompile`**. Inputs typically include:

1. Java files from `sourceSets.main.java`.
2. Main `compileClasspath` with libraries/classes that the source imports.
3. Compiler/toolchain, source/target options, encoding, and processor path if present.
4. Producer tasks that provide files on the compile classpath.

Outputs are `.class` files under `build/classes/java/main` by default. It **does not** copy `messages.properties` to `build/resources/main` and **does not** package a JAR.

Example dependency for Java source:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

`implementation` is a bucket for **declaring** dependencies; `compileClasspath` is the configuration resolved by Gradle for the Java compiler. If Java source does not import external libraries, no `implementation` entry is needed.

### 4.1. Toolchain and UTF-8

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

The Java toolchain selects the JDK for Java tasks that support it. This does not automatically change the `java` executable in your terminal and does not automatically change the JVM running the Gradle Daemon. UTF-8 encoding ensures sources containing Vietnamese characters compile consistently across developer machines and CI.

If JDK 17 is not found and the project has not configured toolchain provisioning, an error may occur **before** the compiler processes source files. Do not confuse a toolchain error with a missing `compileJava` task.

### 4.2. Annotation Processors Are Still Compiler Work

An annotation processor is declared via `annotationProcessor`, not `processResources`:

~~~groovy
// Snippet illustrating the API, not a dependency to run in the demo.
dependencies {
    annotationProcessor 'com.example:processor:1.0'
}
~~~

A processor can generate Java sources/classes/resources through the annotation processing mechanism, but that is part of Java compilation. Do not mistake the word "process" in `processResources` for annotation processing.

## 5. `processResources`: Copying and Transforming Resources

`processResources` has type **`ProcessResources`**, using Gradle's copy/`CopySpec` capabilities.

Example source and output:

~~~text
src/main/resources/
  messages.properties
  images/logo.png
  config/default.json

build/resources/main/
  messages.properties
  images/logo.png
  config/default.json
~~~

By default, files are copied by relative path. The Java plugin does not automatically turn a `.properties` file into a Java class, does not interpolate the project version into resources by default, and does not automatically parse JSON.

### 5.1. Include and Exclude

~~~groovy
tasks.named('processResources', ProcessResources) {
    exclude '**/*.bak'
    exclude '**/.DS_Store'
}
~~~

This is an **optional snippet**, not part of the main demo. If you accidentally exclude `messages.properties`, `classes` may still succeed, but the app will be missing the file at runtime.

### 5.2. Resource Filtering with `expand`

Suppose the text file `src/main/resources/build-info.properties` contains:

~~~properties
build.version=$version
~~~

Optional Groovy DSL snippet:

~~~groovy
version = '1.0.0'

def releaseVersion = project.version.toString()

tasks.named('processResources', ProcessResources) {
    inputs.property('releaseVersion', releaseVersion)
    filteringCharset = 'UTF-8'

    filesMatching('build-info.properties') {
        expand(version: releaseVersion)
    }
}
~~~

When running `./gradlew processResources`, the corresponding output is:

~~~properties
build.version=1.0.0
~~~

`expand` uses the Groovy template engine. `filesMatching` targets the exact text file to transform; avoid calling `expand` on images, JARs, or binary files. `filteringCharset` ensures accented characters are handled properly. `inputs.property` declares the version value as a task input so Gradle checks for changes according to up-to-date rules.

This is a **standalone variant**; to try it, you must add the build-info file and configuration to the build script. The base demo below keeps resources unmodified so learners can clearly observe the copy mechanism.

### 5.3. Classpath Resource Name

If the source is at `src/main/resources/messages.properties`, the output file is at the root `build/resources/main/messages.properties`. Java can load it with:

~~~java
Greeter.class.getResourceAsStream("/messages.properties");
~~~

The leading `/` means searching from the classpath root. If the source is at `src/main/resources/config/messages.properties`, the resource name must be `/config/messages.properties`. Having a Java package `demo` **does not automatically move resources into a `demo` directory**.

## 6. Complete Demo: Java 17, JUnit Jupiter, Main and Test Resources

We create a project applying only the Java plugin (without the Application plugin), consisting of a Java main class reading a Vietnamese resource and a JUnit class reading a test-only resource.

### 6.1. Directory Tree

~~~text
compile-resources-demo/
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
    │   ├── java/demo/Greeter.java
    │   └── resources/messages.properties
    └── test/
        ├── java/demo/GreeterTest.java
        └── resources/test-only.properties
~~~

The four Gradle Wrapper files must be prepared with the real Wrapper mechanism; `gradle-wrapper.jar` cannot simply be an empty placeholder. You need a JDK 17 toolchain, a compatible Gradle distribution, and accessible Maven Central if JUnit is not already cached.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'compile-resources-demo'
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

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'failed', 'skipped'
    }
}
~~~

This is a standalone file using Groovy DSL:

- `java` creates source sets and compile/resource/test tasks.
- `group`/`version` together with the project name determine the JAR by convention as `compile-resources-demo-1.0.0.jar`.
- `java.toolchain` selects JDK 17 for supported Java tasks.
- `testImplementation` places JUnit Jupiter on test compile/runtime classpaths.
- `testRuntimeOnly` provides the JUnit Platform Launcher, which is especially important on Gradle 9+.
- `useJUnitPlatform()` tells `test` to use JUnit Platform to run `@Test` methods.
- `tasks.named('test', Test)` lazily configures the existing task; it does not create another test task.

### 6.4. `src/main/java/demo/Greeter.java`

~~~java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class Greeter {
    private Greeter() {
    }

    public static String greeting(String rawName) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                 Greeter.class.getResourceAsStream("/messages.properties")) {
            if (input == null) {
                throw new IOException("Missing messages.properties");
            }
            properties.load(new InputStreamReader(input, StandardCharsets.UTF_8));
        }

        String prefix = properties.getProperty("messages.prefix");
        if (prefix == null) {
            throw new IOException("Missing messages.prefix");
        }

        return prefix + ", " + rawName.strip() + "!";
    }

    public static void main(String[] args) throws IOException {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(greeting(name));
    }
}
~~~

This is complete Java 17 source. `strip()` has been supported since Java 11. The file must be named `Greeter.java` under `src/main/java/demo`. The program uses the Java standard library at main runtime; JUnit is only for tests.

`Properties.load(Reader)` with `InputStreamReader(..., UTF_8)` is chosen so that a UTF-8 `.properties` file with Vietnamese characters is read properly. Do not use `Properties.load(InputStream)` assuming it interprets UTF-8 by default under the same convention.

### 6.5. `src/main/resources/messages.properties`

~~~properties
messages.prefix=Xin chào
~~~

Save the file as UTF-8. `processResources` copies it to `build/resources/main/messages.properties`. `Greeter.greeting("Ada")` returns `Xin chào, Ada!` and `Greeter.main` with no arguments prints `Xin chào, Gradle!`.

### 6.6. `src/test/java/demo/GreeterTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class GreeterTest {
    @Test
    void readsMainResource() throws IOException {
        assertEquals("Xin chào, Ada!", Greeter.greeting("Ada"));
    }

    @Test
    void trimsWhitespace() throws IOException {
        assertEquals("Xin chào, Mai!", Greeter.greeting("  Mai  "));
    }

    @Test
    void readsTestOnlyResource() throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                 getClass().getResourceAsStream("/test-only.properties")) {
            assertNotNull(input);
            properties.load(new InputStreamReader(input, StandardCharsets.UTF_8));
        }

        assertEquals("test", properties.getProperty("mode"));
    }
}
~~~

The test class needs `Greeter.class` from main outputs along with the JUnit API from `testImplementation`, so `compileTestJava` depends on `classes`. The three `@Test` methods are actually executed only by `test`, **not** by `testClasses`.

### 6.7. `src/test/resources/test-only.properties`

~~~properties
mode=test
~~~

`processTestResources` copies the file to `build/resources/test/test-only.properties`. The test runtime classpath contains both main outputs and test outputs, allowing it to read both `messages.properties` and `test-only.properties`.

### 6.8. Running Each Task and Checking Outputs

~~~bash
./gradlew compileJava
./gradlew processResources
./gradlew classes
./gradlew compileTestJava
./gradlew processTestResources
./gradlew testClasses
./gradlew test
./gradlew jar
~~~

In Windows PowerShell, for example:

~~~powershell
.\gradlew.bat classes
.\gradlew.bat testClasses
.\gradlew.bat test
~~~

Typical outputs:

| Task | Files worth checking |
| --- | --- |
| `compileJava` | `build/classes/java/main/demo/Greeter.class` |
| `processResources` | `build/resources/main/messages.properties` |
| `compileTestJava` | `build/classes/java/test/demo/GreeterTest.class` |
| `processTestResources` | `build/resources/test/test-only.properties` |
| `test` | `build/reports/tests/test/index.html` and `build/test-results/test` |
| `jar` | `build/libs/compile-resources-demo-1.0.0.jar` |

`classes`/`testClasses` are aggregate tasks, so they have no separate output directory beyond the producer tasks. With the proper source and resources, `test` will run **3 JUnit Jupiter tests** and all assertions pass once dependencies resolve successfully.

### 6.9. Running Java Main Manually on the Prepared Classpath

Since only `java` is applied, the project **does not have a default `run` task**. After `./gradlew classes`, run on Linux/macOS:

~~~bash
java -cp "build/classes/java/main:build/resources/main" demo.Greeter
java -cp "build/classes/java/main:build/resources/main" demo.Greeter Mai
~~~

Stdout of the two commands:

~~~text
Xin chào, Gradle!
~~~

and:

~~~text
Xin chào, Mai!
~~~

Windows PowerShell:

~~~powershell
java -cp "build\classes\java\main;build\resources\main" demo.Greeter
java -cp "build\classes\java\main;build\resources\main" demo.Greeter Mai
~~~

The classpath separator is **`:`** on Unix and **`;`** on Windows. `java` in the terminal must point to a compatible Java runtime on `PATH`; the Gradle toolchain does not automatically change the `java` CLI in your shell.

If run with only the classes directory:

~~~bash
java -cp build/classes/java/main demo.Greeter
~~~

Java will throw `java.io.IOException: Missing messages.properties` because the classpath **does not include `build/resources/main`**.

### 6.10. Trying `javac`/`java` Without Gradle

Since the main class uses only the Java standard library:

~~~bash
javac -encoding UTF-8 -d out src/main/java/demo/Greeter.java
java -cp "out:src/main/resources" demo.Greeter
~~~

Stdout:

~~~text
Xin chào, Gradle!
~~~

Here the resource is read directly from the **source directory** on the classpath, not from the output of `processResources`. This is a conceptual comparison; if a project uses resource filtering, generated files, Maven dependencies, or other plugins, Gradle commands are the right way to reproduce the full build.

### 6.11. Inspecting the Production JAR

~~~bash
./gradlew jar
jar tf build/libs/compile-resources-demo-1.0.0.jar
~~~

Typical entries:

~~~text
demo/Greeter.class
messages.properties
~~~

You should not expect `demo/GreeterTest.class` or `test-only.properties` in the JAR, because `jar` takes **`sourceSets.main.output`**, not test output.

You can run:

~~~bash
java -cp build/libs/compile-resources-demo-1.0.0.jar demo.Greeter
~~~

Stdout is still `Xin chào, Gradle!`. However, `java -jar` does not work by default because a plain JAR does not necessarily have a `Main-Class` manifest entry. If you need a launcher/distribution, consider the Application plugin or explicit manifest/classpath configuration.

## 7. Reading the Task Graph via CLI

Discovery commands:

~~~bash
./gradlew tasks --all
./gradlew help --task compileJava
./gradlew help --task processResources
./gradlew help --task classes
./gradlew help --task testClasses
~~~

`tasks --all` also lists technical tasks. `help --task` provides information about task type/description/options when available, though it is not a tool for visualizing the entire graph.

### 7.1. `--dry-run` to Compare Branches

~~~bash
./gradlew compileJava --dry-run
./gradlew processResources --dry-run
./gradlew classes --dry-run
./gradlew compileTestJava --dry-run
./gradlew processTestResources --dry-run
./gradlew testClasses --dry-run
./gradlew test --dry-run
~~~

Expected observations:

- `compileJava --dry-run` does not automatically require processing main resources.
- `processResources --dry-run` does not automatically require Java compilation.
- `classes --dry-run` includes **both** compilation and resources.
- `compileTestJava --dry-run` requires `classes`; the test compiler sees main output.
- `processTestResources --dry-run` does not need to run test source compilation by default.
- `testClasses --dry-run` includes both the compile test branch and the process test resources branch.
- `test --dry-run` adds the `test` task but **does not execute JUnit assertions**.

In a dry run, task lines may show `SKIPPED` because actions do not run; that differs from a real execution where a task is skipped due to up-to-date or no-source status.

### 7.2. `--info` and Classpath Reports

~~~bash
./gradlew classes --info
./gradlew testClasses --info
./gradlew test --info
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
~~~

`--info` helps diagnose why a task re-ran or was skipped. `dependencies` prints the **artifact dependency graph**, not the task graph. Distinguish a task dependency such as `testClasses` depending on `compileTestJava` from a library dependency like JUnit residing on `testRuntimeClasspath`.

## 8. When a File Changes, Which Tasks Must Re-run?

| Change | Tasks that may need to re-run | Tasks usually not directly affected |
| --- | --- | --- |
| Edit `src/main/java/demo/Greeter.java` | `compileJava`, `jar`, possibly `test` and test compilation | `processResources` if resources are unchanged |
| Edit `src/main/resources/messages.properties` | `processResources`, `jar`, possibly `test` | `compileJava` if source/classpath are unchanged |
| Edit `src/test/java/demo/GreeterTest.java` | `compileTestJava` and `test` | Main compile/main resources/production JAR |
| Edit `src/test/resources/test-only.properties` | `processTestResources` and `test` | Main compile and production JAR |
| Change JUnit dependency on test classpath | `compileTestJava` or `test` depending on API/runtime | Main compile if main classpath is unchanged |
| Change Java toolchain/compiler args | Java compile tasks and downstream consumers | Resource copy if filtering inputs are unchanged |
| Change `expand` value declared as task input | `processResources` and consumers like `jar` | `compileJava` if Java inputs are unchanged |

Do not assume every downstream task always executes its action. If main implementation changes while **the public ABI stays unchanged**, Gradle compile avoidance can keep `compileTestJava` up-to-date where applicable. If a resource file changes, `processResources` needs to update outputs, but `compileJava` usually does not need to recompile.

### 8.1. Task Status

| Status | Meaning |
| --- | --- |
| `UP-TO-DATE` | Inputs/outputs and history indicate no need to re-run |
| `NO-SOURCE` | The task has no source inputs to process |
| `FROM-CACHE` | Cacheable task output was restored from the Build Cache |
| `SKIPPED` | The task action was skipped by condition, e.g., `onlyIf` false or dry-run |
| `FAILED` | The task failed, e.g., Java compiler error or assertion failure |

**Build Cache** stores outputs of cacheable tasks; **Configuration Cache** stores configuration/task graph state; **dependency cache** stores JARs/metadata from repositories. None of these is synonymous with a `compileJava` task being `UP-TO-DATE`.

### 8.2. `clean` Is Not the Default Solution

~~~bash
./gradlew classes
./gradlew clean classes
~~~

`clean` deletes project build outputs and forces many tasks to regenerate their outputs. It is useful when verifying a clean build, but should not be run before every compilation because you lose the benefits of up-to-date checks and incremental compilation.

If a generated resource is not recognized by Gradle, fix the **input/output/provider wiring** instead of always forcing `clean`.

## 9. Main, Test Compile, and Test Runtime Classpaths

| Classpath/configuration | Used by | Typical contents |
| --- | --- | --- |
| `compileClasspath` | `compileJava` | Libraries for main Java compilation |
| `runtimeClasspath` | Main execution tasks | Main output and runtime libraries |
| `testCompileClasspath` | `compileTestJava` | Main output, JUnit API/test compile libs |
| `testRuntimeClasspath` | `test` | Main output, test output, JUnit engine/launcher/runtime libs |

This is a conceptual summary: in practice Gradle combines source set outputs, configurations, variants, and FileCollections. When `GreeterTest` calls `Greeter.greeting`, the test compiler needs to know the `Greeter` class compiled in main. That is why there is a dependency on `classes`.

A passing `testClasses` **does not guarantee a complete JUnit runtime**: missing the launcher/engine can cause `test` to fail even though test `.class` files were created. This is why `testImplementation`, `testRuntimeOnly`, and `useJUnitPlatform()` each have distinct roles.

## 10. Safely Extending Compile and Resource Tasks

### 10.1. Configuring Existing Tasks via TaskProvider

~~~groovy
tasks.named('compileJava', JavaCompile) {
    options.encoding = 'UTF-8'
}

tasks.named('processResources', ProcessResources) {
    exclude '**/*.bak'
}
~~~

`tasks.named` retrieves the **TaskProvider** of a task already created by the plugin; do not use `tasks.create` with a duplicate name `compileJava`. For multiple JavaCompile tasks, use `tasks.withType(JavaCompile).configureEach` to support configuration avoidance.

### 10.2. `dependsOn` Differs from `mustRunAfter`

| API | Meaning | Automatically brings the other task into the graph? |
| --- | --- | --- |
| `dependsOn` | Consumer needs producer to finish | Yes |
| `mustRunAfter` | Enforces order only when both are already selected | No |
| `shouldRunAfter` | Soft ordering preference | No |
| `finalizedBy` | Finalizer task is executed via finalizer relationship | Yes |

If a custom task generates resources for `processResources`, **wire the producer's output Provider** into the consumer's input resource directory/file or declare `dependsOn` properly—not merely `mustRunAfter`. That allows Gradle to track the task graph, cacheability, and input changes.

### 10.3. A Task to Observe the `classes` Relationship

~~~groovy
def reportMain = tasks.register('reportMainPrepared') {
    group = 'verification'

    dependsOn(tasks.named('classes'))

    doLast {
        logger.lifecycle('Main outputs are prepared')
    }
}
~~~

Invoke:

~~~bash
./gradlew reportMainPrepared
~~~

The task pulls `classes`, `compileJava`, and `processResources` into the graph, then prints:

~~~text
Main outputs are prepared
~~~

This is a demonstration task that **only prints a log**, not a task that validates Java program correctness. For production builds, attach custom tasks to appropriate lifecycle tasks and declare inputs/outputs if they produce artifacts.

## 11. Common Pitfalls

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `compileJava NO-SOURCE` | No main `.java` files in expected directory | Check `src/main/java` and `sourceSets.main.java` |
| `processResources NO-SOURCE` | No main resource files or wrong source dir | Check `src/main/resources` |
| `classes` passes but Java runtime cannot find resource | Only added classes dir to classpath or wrong resource path | Check `build/resources/main` and `-cp` |
| `compileTestJava` cannot see main classes | Test classpath overridden or main source not compiled | Check `classes`/`testCompileClasspath` |
| `compileTestJava` does not recognize `@Test` | Missing JUnit `testImplementation` | Check test compile classpath |
| `processTestResources NO-SOURCE` | No test resources | Check `src/test/resources` |
| `testClasses` passes without running tests | `testClasses` is an aggregate, not execution | Run `test` |
| `test` reports missing JUnit Launcher | Missing test runtime dependency | Add appropriate `testRuntimeOnly` |
| Test cannot read `test-only.properties` | Resource not copied properly or wrong classpath | Check `build/resources/test` |
| Production JAR contains test resources | Custom `jar` pulls wrong output | Check `sourceSets.main.output` and `jar tf` |
| `jar` does not appear after `classes` | `classes` does not package the JAR | Run `./gradlew jar` |
| `java -jar` missing Main-Class | Plain Java plugin JAR has no manifest entry point | Use `java -cp` or the Application plugin |
| Resource filtering corrupts binaries | `expand` applied to non-text files | Restrict with `filesMatching` |
| `--dry-run` shows SKIPPED | Dry-run does not execute task actions | Do not conclude tests passed |
| Only `clean classes` fixes the error | Generated task input/output wiring is wrong | Fix producer/consumer wiring |

### 11.1. Debugging Workflow

~~~text
Is the 'java' plugin applied to the right project?
            |
            v
Are source files and resources in the right main/test directories?
            |
            v
tasks --all: do the tasks exist?
            |
            v
classes/testClasses --dry-run: which tasks does the graph select?
            |
            v
--info: did the task run, UP-TO-DATE, or NO-SOURCE?
            |
            v
build/classes and build/resources: which output is missing?
            |
            v
Are testCompileClasspath and testRuntimeClasspath correct?
            |
            v
Fix source path, filtering, dependency, toolchain, or task wiring
~~~

## 12. Practice Exercises and Suggested Answers

**Exercise 1.** Does `./gradlew compileJava` automatically copy `messages.properties`? **Not by default.** `processResources` is responsible for that, while `classes` combines both branches.

**Exercise 2.** Does `./gradlew testClasses` run the three JUnit methods? **No.** To run them and view the test report, you must invoke `./gradlew test`.

**Exercise 3.** Test source calls `Greeter.greeting("Ada")`. Why does `compileTestJava` depend on `classes`? Because the compiler must have the compiled main output on the test compile classpath.

**Exercise 4.** Runtime reports `Missing messages.properties` when using `java -cp build/classes/java/main demo.Greeter`. Add `build/resources/main` to the classpath, or use the production JAR containing the resource.

**Exercise 5.** Only `src/test/resources/test-only.properties` is modified. Predict that `processTestResources` and `test` may need to re-run; production `jar` is usually unaffected.

**Exercise 6.** Is `processResources NO-SOURCE` in a project without resources an error? **No.** Investigate only when the application actually needs a resource file that is missing from the output.

**Exercise 7.** In `build.gradle`, what do `filesMatching('build-info.properties')` and `expand(version: releaseVersion)` produce from `build.version=$version`? With `version='1.0.0'`, the output is `build.version=1.0.0`.

**Exercise 8.** Why is a test-only resource not included in the main JAR? Because `jar` uses `sourceSets.main.output` rather than `sourceSets.test.output`.

**Exercise 9.** Register task `reportMainPrepared` depending on `classes`, and run `./gradlew reportMainPrepared --dry-run`. The graph will include main compile and resources, but task actions do not execute during a dry-run.

**Exercise 10.** In a multi-project build, `:app` has `implementation project(':library')`; `:app:compileJava` can pull producer tasks of `:library` into the graph. This expansion comes from **project dependency/variant inputs**, not because two projects share a single `classes` task.

## 13. Checklist and Further Reading

1. `compileJava` turns `.java` into `.class`; `processResources` copies/transforms non-Java resources.
2. `classes` depends on **both `compileJava` and `processResources`**, not another Java compiler.
3. `compileTestJava` requires main output, so it depends on `classes` along with test compile classpath producers.
4. `processTestResources` only prepares test resources; it does not run tests.
5. `testClasses` depends on `compileTestJava` and `processTestResources`; **it does not execute JUnit methods**.
6. `test` runs JUnit Platform with the proper test runtime classpath/Launcher/engine.
7. Main/test outputs reside in `build/classes/java` and `build/resources` by source set, unless customized.
8. The Java runtime classpath must include both compiled classes and resource roots if the program loads files via classloader.
9. By default, production `jar` includes only main output and excludes test-only classes/resources.
10. `--dry-run` helps inspect the task DAG; `--info` helps see why tasks ran or were skipped.
11. Distinguish `NO-SOURCE`, `UP-TO-DATE`, `FROM-CACHE`, and the different types of Gradle caches.
12. For custom tasks, use `TaskProvider` and wire input/output or `dependsOn` properly; do not use `mustRunAfter` in place of a data dependency.
13. Use the Gradle Wrapper and Java 17 toolchain consistently across developer machines and CI.
14. When the goal is to verify tests, run `test` or `build`, do not stop at `testClasses`.

Official documentation:

- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, `compileJava`, `processResources`, `classes`, `compileTestJava`, `testClasses`, and task relationships.
- [Gradle — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html): CopySpec, `expand`, filtering, resource paths.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `test` and JUnit Platform configuration.
- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): `assemble`, `check`, `build`, `clean`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java 17 compiler/toolchain.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `TaskProvider`, `tasks.named`, `configureEach`.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): inputs, outputs, up-to-date checking.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--dry-run`, `--info`, and task selection.
- [JUnit 5.12.0 User Guide](https://docs.junit.org/5.12.0/user-guide/): Java 17-compatible JUnit Jupiter syntax and test execution.
