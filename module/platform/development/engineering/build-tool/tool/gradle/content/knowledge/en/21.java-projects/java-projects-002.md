# SourceSet, source directory, resources, and classpath in a Java project with Gradle

## 1. Problem statement and objectives

A Java project does not consist only of `.java` files. It also includes JSON, `.properties`, XML, templates, test data, generated sources, and external libraries. If Gradle does not know **which group of files belongs to which part of the project**, it cannot properly configure the compiler, package the JAR, or run tests.

In Gradle, a **SourceSet** models a **group of sources and resources sharing a common compilation/execution purpose**. With the `java` or `application` plugin, the two default SourceSets are:

- **`main`:** production code and resources, normally compiled into classes and packaged into the JAR.
- **`test`:** code and resources for testing, compiled and run separately; normally not packaged into the production JAR.

From a SourceSet, Gradle knows **where to find sources**, **where to copy resources from**, **where compilation outputs go**, **how compile classpath differs from runtime classpath**, and **which tasks/configurations need to be created**.

**After this lesson you will be able to:**

1. Explain SourceSet, SourceDirectorySet, SourceSetOutput, and FileCollection.
2. Recognize the standard directory tree `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources`.
3. Distinguish `java.srcDir(...)` (append) from `java.srcDirs = [...]` (replace), as well as the equivalent mechanism for resources.
4. Distinguish `sourceSets.main.compileClasspath`, `sourceSets.main.runtimeClasspath`, `configurations.compileClasspath`, and `sourceSets.main.output`.
5. Understand `compileJava`, `processResources`, `classes`, `compileTestJava`, `processTestResources`, `test`, and `jar`.
6. Run a Java 17+ application that reads resources via ClassLoader, uses custom source directories, and has JUnit tests.
7. Design a separate `integrationTest` SourceSet and configure a custom Test task with the proper classpath.
8. Distinguish regular sources, generated sources, and generated resources; avoid hardcoding `build/` and missing task dependencies.

> The main examples use **Gradle Groovy DSL** (`build.gradle`), Java 17+, and the Gradle Wrapper. Kotlin DSL (`build.gradle.kts`) has different syntax. Extended examples are explicitly marked as **replacement** or **addition**; do not arbitrarily paste all of them into one file.

## 2. What is a SourceSet — and what is it not?

A `SourceSet` is a logical model belonging to the Java plugin. It is not a single folder, not a Maven dependency, and not a Gradle task. A SourceSet can consist of **multiple source directories**, **multiple resource directories**, classpaths, and outputs:

```text
SourceSet main
├── java source roots
│   ├── src/main/java
│   └── src/extra/java             (added via srcDir)
├── resource roots
│   ├── src/main/resources
│   └── src/extra/resources        (added via srcDir)
├── compileClasspath              -> libraries used when javac compiles main
├── runtimeClasspath              -> main output + runtime dependencies
└── output
    ├── classesDirs                -> .class
    ├── resourcesDir               -> copied/processed resources
    └── additional registered dirs -> if tasks produce custom outputs
```

For the `test` SourceSet, Gradle repeats that concept for test files, test resources, test classes, and test classpaths. A SourceSet **models sources and outputs**; the Java plugin's tasks use this model to compile, process resources, build JARs, and run tests.

**Easily confused concepts:**

| Concept | True meaning |
| --- | --- |
| `sourceSets.main` | A logical `SourceSet` representing production code/resources. |
| `sourceSets.main.java` | A `SourceDirectorySet` selecting the Java source files of `main`. |
| `sourceSets.main.resources` | A `SourceDirectorySet` selecting resource files, typically non-Java. |
| `sourceSets.main.output` | A `SourceSetOutput` containing classes, resources, and additionally registered output dirs. |
| `tasks.named('compileJava')` | A `TaskProvider` for the Java compilation task; not a SourceSet. |
| `configurations.compileClasspath` | Resolvable dependency configuration providing libraries to the compiler. |
| `sourceSets.main.compileClasspath` | `FileCollection` used by the compile task; can be additionally configured. |
| `src/main/java` | A convention folder; carries no classpath definition by itself without the relevant plugin. |

Do not write all path-dependent logic by hand just because the project is currently small. By using SourceSet, Gradle can manage directory changes, task dependencies, and the IDE model consistently.

## 3. Default layout of the Java plugin

The Java plugin establishes the following convention:

```text
project/
├── settings.gradle
├── build.gradle
├── gradlew, gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/
    │   ├── java/         Java production
    │   └── resources/    production data
    └── test/
        ├── java/         Java tests
        └── resources/    data needed only by tests
```

| SourceSet | Java source root | Resources source root | Used by |
| --- | --- | --- | --- |
| `main` | `src/main/java` | `src/main/resources` | `compileJava`, `processResources`, `jar`, application runtime. |
| `test` | `src/test/java` | `src/test/resources` | `compileTestJava`, `processTestResources`, `test`. |

Directories that do not yet exist **are not an error**. Gradle compiles/copies what it finds; a task may report `NO-SOURCE` if there are no matching source files. However, a test misplaced in `src/tests/java` (extra `s`) will not be discovered automatically by convention.

Java package paths usually mirror package names: class `example.App` lives in `src/main/java/example/App.java`. Package rules belong to Java, not because Gradle enforces that every folder strictly matches a package; following convention prevents confusion with IDEs, annotation processors, and plugins.

### 3.1. Which tasks are created?

| Task | Function | Typical default output |
| --- | --- | --- |
| `compileJava` | Compiles `main.java`. | `build/classes/java/main` |
| `processResources` | Copies/filters `main.resources`. | `build/resources/main` |
| `classes` | Lifecycle task preparing main classes + resources. | Produces no separate data itself. |
| `compileTestJava` | Compiles `test.java` against main output and test compile classpath. | `build/classes/java/test` |
| `processTestResources` | Copies/filters `test.resources`. | `build/resources/test` |
| `testClasses` | Lifecycle task preparing test classes + resources. | Produces no separate data itself. |
| `test` | Runs tests using test output and runtime classpath. | `build/test-results/test`, `build/reports/tests/test`. |
| `jar` | Packages main output; does **not** automatically include test sources/outputs. | `build/libs/<project-name>.jar` unless archive naming is changed. |

The `build/...` paths in the table are **conventions** of the Java plugin in modern Gradle; they may differ if the build changes `layout.buildDirectory`, `java.destinationDirectory`, `resourcesDir`, or if other plugins participate. Obtain actual paths from properties/tasks rather than guessing when writing build logic.

Diagram:

```text
src/main/java ------- compileJava -------- build/classes/java/main
src/main/resources -- processResources --- build/resources/main
                                  \       /
                                   classes ---- jar (main output)
src/test/java ------- compileTestJava ---- build/classes/java/test
src/test/resources -- processTestResources - build/resources/test
                                  \       /
                                   testClasses ---- test
```

When running `./gradlew build`, the Java plugin typically combines lifecycle `assemble` (including `jar`) and `check` (including `test`). Do not assume `compileJava` copies resources: `processResources` is responsible for that.

## 4. API of SourceSet and SourceDirectorySet

A SourceSet provides:

- `java`, `resources`: `SourceDirectorySet` managing directories and file filters.
- `allJava`: all related Java sources, potentially including sources added by other language plugins.
- `allSource`: all related sources/resources of the SourceSet.
- `compileClasspath`, `runtimeClasspath`: `FileCollection` for each phase.
- `output`: `SourceSetOutput` containing outputs.

`java` and `resources` are read-only *references* to `SourceDirectorySet`, yet you can configure their **contents** via `srcDir`, `srcDirs`, `include`, and `exclude`. Do not try to assign a Java String directly to `sourceSets.main.java`.

### 4.1. Adding a source directory with srcDir

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDir 'src/extra/java'
        }
        resources {
            srcDir 'src/extra/resources'
        }
    }
}
```

After the configuration above:

- Main Java sources can come from `src/main/java` **and** `src/extra/java`.
- Main resources come from `src/main/resources` **and** `src/extra/resources`.
- The SourceSet is still **main**; there is no new `extra` SourceSet, nor any automatically generated `compileExtraJava`.
- `.java` files in both Java roots are processed by `compileJava` under the same compilation context.

This is a good approach if the second directory simply supplements the same group of production code and **shares the same classpath/output**.

### 4.2. Replacing all roots with srcDirs = [...]

```groovy
sourceSets {
    main {
        java {
            srcDirs = ['legacy-src']
        }
        resources {
            srcDirs = ['legacy-resources']
        }
    }
}
```

This is a **replacement configuration**; do not apply it simultaneously with the append example unless intentional. After the assignment:

- `src/main/java` is no longer in the list of convention Java roots.
- `src/main/resources` is no longer in the resources roots.
- Gradle reads only the roots in the new list (plus any roots added later by plugins or further configuration).

**Rule of thumb:** `srcDir('x')` **appends**; `srcDirs = ['x']` **replaces**. That is a common cause of `NO-SOURCE` or classes suddenly not being compiled after editing `build.gradle`.

If you want to specify multiple roots while keeping the convention, use multiple `srcDir` calls or explicitly include the default directory in the replacement list:

```groovy
sourceSets {
    main {
        java {
            srcDirs = ['src/main/java', 'legacy-src']
        }
    }
}
```

### 4.3. Filtering with include/exclude on the file tree

```groovy
sourceSets {
    main {
        java {
            exclude '**/experimental/**'
        }
        resources {
            include '**/*.properties', '**/*.txt'
            exclude '**/secrets/**'
        }
    }
}
```

This snippet **only illustrates filtering**; do not use it for the lab in section 7 as it might omit other resources. Patterns follow Ant style, relative to source roots; `include`/`exclude` change **which files are processed**, not merely hiding folders in the IDE.

**Do not treat excluding from resource processing as sufficient secret protection.** Secrets should not be committed under `src/main/resources` in the first place. If a secret file is already in the repository, skipping it during packaging does not erase history or prevent other places from reading it.

## 5. Resources: source root vs. runtime classpath

Resources are data used at runtime: configuration files, localization, templates, JSON, XML, icons, public certificates, or test fixtures. With the Java plugin, `processResources` is a task of type `ProcessResources` (a specialized Copy task) to copy/filter resources into the output directory.

Example:

```text
src/main/resources/app.properties
src/main/resources/templates/email.txt
src/main/resources/i18n/messages_vi.properties
```

After `processResources`:

```text
build/resources/main/app.properties
build/resources/main/templates/email.txt
build/resources/main/i18n/messages_vi.properties
```

**Relative paths inside the resource root are preserved.** If the root is `src/main/resources`, the classpath resource name of `app.properties` is `app.properties`, not `src/main/resources/app.properties`. If the file is at `src/main/resources/templates/email.txt`, the classpath path is `templates/email.txt`.

### 5.1. Reading resources from Java

Using a ClassLoader works consistently when running in an IDE, Gradle `run`, tests, or a JAR file:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;

public final class ResourceReader {
    public static String read(String path) {
        try (InputStream in = ResourceReader.class
                .getClassLoader().getResourceAsStream(path)) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing classpath resource: " + path);
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }
}
```

This is an **illustrative utility class**: it needs to be saved as `ResourceReader.java` and called from another program, and has no `main` method to run standalone. The full lab in section 7 will have `main()` and concrete stdout.

Key points to note:

- `ClassLoader.getResourceAsStream("app.properties")` looks up the **classpath**, not the current working directory.
- `Class.getResourceAsStream("/app.properties")` uses an **absolute path from the classpath root** because of the leading `/`; without `/`, the path is relative to the class's package.
- `ClassLoader.getResourceAsStream` does not take a leading `/`. Pass `templates/email.txt` rather than an OS absolute path.
- Returns `null` when not found, so **check before reading**.
- Do not use `new File("src/main/resources/app.properties")` in production code; that path usually does not exist once the application is packaged into a JAR or run from another directory.
- `InputStream.readAllBytes()` is available from Java 9+, suitable for Java 17. For large files, read the stream in chunks instead of holding everything in memory.

### 5.2. Test resources are not automatically placed into the production JAR

`src/test/resources` is processed by `processTestResources` into `build/resources/test` and contributes to the **test runtime classpath**. It lets tests read fixtures without automatically appearing in the `main` JAR.

If production code needs a file at release time, that file must belong to main resources or an output properly registered to main. If a file is solely for tests, put it under test resources to avoid bloating or accidentally publishing test data in the product.

### 5.3. Copying resources is not Java compilation

To see the two steps separately:

```bash
./gradlew clean compileJava processResources --console=plain
```

`compileJava` compiles sources into `.class`. `processResources` copies/filters resources; `classes` is the lifecycle task depending on both and can be invoked concisely:

```bash
./gradlew classes --console=plain
```

Modifying a resource typically causes `processResources` to re-run; do not infer that `compileJava` must necessarily recompile every class. How Gradle evaluates up-to-date/incremental state also depends on inputs, annotation processors, and task configuration.

### 5.4. Resource processing can transform content

Besides verbatim copying, `ProcessResources` supports `filesMatching`, `expand`, and `filteringCharset` to transform text files.

**Extended example**: create `src/main/resources/version.properties` with content:

```properties
version=${appVersion}
```

Then add to `build.gradle`:

```groovy
tasks.named('processResources', ProcessResources) {
    def versionText = '1.0.0'
    inputs.property('appVersion', versionText)
    filteringCharset = 'UTF-8'

    filesMatching('version.properties') {
        expand(appVersion: versionText)
    }
}
```

When the task runs, `build/resources/main/version.properties` contains `version=1.0.0`. `expand` uses Groovy template syntax `${name}`, so you must escape or choose another copy method if data contains `${...}` symbols you do not want replaced. **Use only for appropriate text files**; do not apply template expansion indiscriminately to images, binary files, or documents with their own `${...}` data.

`inputs.property` models the input version value so Gradle knows changes may require reprocessing resources. In real projects, obtain the version from a managed Provider/Property, and never store secrets or developer machine info in published resources.

## 6. Classpath: three layers to keep separate

A **classpath** is the set of entries (directories/JARs) seen by the compiler or JVM. Declaring a dependency by coordinates does not mean the classpath immediately holds that exact version; Gradle must resolve versions/variants per configuration.

### 6.1. Main compileClasspath

```text
src/main/java + src/extra/java
        |
        | javac uses main compileClasspath
        v
   compileJava
        |
        v
build/classes/java/main
```

Buckets like `implementation` and `compileOnly` contribute libraries when compiling main. However, `runtimeOnly` is not placed on the compile classpath **specifically because it is runtime-only**. This prevents source code from accidentally importing runtime-only APIs.

### 6.2. Main runtimeClasspath

```text
SourceSet main runtimeClasspath
        |
        +-- sourceSets.main.output
        |     +-- compiled classes
        |     +-- processed resources
        |     \-- registered generated outputs
        |
        +-- resolved runtime dependencies
              +-- implementation
              \-- runtimeOnly
```

`sourceSets.main.runtimeClasspath` is a `FileCollection` containing the SourceSet's own output **and** runtime dependencies. `configurations.runtimeClasspath` is a resolvable dependency configuration: when viewing it via the `dependencies` report, you primarily see external/project dependency components, not the list of all main `.class` and resource files.

**Do not replace `sourceSets.main.runtimeClasspath` with `configurations.runtimeClasspath`** in a `JavaExec` if you need to run local compiled classes: the configuration's list does not automatically include local compiled classes. In the lab using the `application` plugin, the `run` task is already configured with the proper classpath.

### 6.3. Test compile and test runtime

```text
testCompileClasspath:
  - main compiled output
  - testImplementation / testCompileOnly and inherited sources
  - applicable dependencies

testRuntimeClasspath:
  - main output
  - test output
  - testImplementation / testRuntimeOnly and runtime dependencies
```

That describes the **effective classpath of compilation and the test JVM**; class/source-set outputs do not necessarily appear as a "module" in the dependency resolver's `testCompileClasspath` report.

Tests may compile cleanly with the JUnit annotation API in `testImplementation`, yet fail to execute if the JUnit engine or Platform launcher is missing from `testRuntimeOnly`. Conversely, placing Jupiter API only in `testRuntimeOnly` causes the compiler not to recognize `org.junit.jupiter.api.Test`.

### 6.4. Configuration vs. SourceSet classpath

| Object | Role |
| --- | --- |
| `implementation`, `compileOnly`, `runtimeOnly` | Buckets for **declaring** dependencies. |
| `compileClasspath`, `runtimeClasspath` | Configurations for **resolving** main dependencies. |
| `testImplementation`, `testRuntimeOnly` | Buckets dedicated to test. |
| `testCompileClasspath`, `testRuntimeClasspath` | Resolvable configurations for test dependencies. |
| `sourceSets.main.compileClasspath` | `FileCollection` of the classpath for `compileJava`. |
| `sourceSets.main.runtimeClasspath` | Full `FileCollection` used to run main, with output + dependencies. |
| `sourceSets.main.output` | `FileCollection` specifically for **local outputs**: classes and resources. |

**Do not access `sourceSets.main.compileClasspath.files` eagerly during the configuration phase** just to print a report or pick JARs manually: it can force eager resolution, slow down the build, fail when repos are temporarily unavailable, and hinder Configuration Cache. Keep Providers/FileCollections lazy and use Gradle-supported dependency reporting tools.

## 7. Runnable lab: Java 17+, two Java roots, and two resource roots

This lab demonstrates that within **a single main SourceSet** you can add both Java sources and resources without creating a separate compile task. It uses the external dependency Commons Lang so the classpath has a real library, along with JUnit Jupiter tests verifying outputs and test resources.

### 7.1. Directory tree

```text
source-set-lab/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── settings.gradle
├── build.gradle
└── src/
    ├── main/
    │   ├── java/example/App.java
    │   └── resources/app.properties
    ├── extra/
    │   ├── java/example/TextFormatter.java
    │   └── resources/extra/info.txt
    └── test/
        ├── java/example/AppTest.java
        └── resources/test-only.txt
```

`gradlew` and `gradle/wrapper/...` represent a **generated Wrapper**, not auto-created commands. If a new project lacks a Wrapper, use an installed Gradle to initialize/set up a suitable Wrapper or create the project with `gradle init`. The machine needs JDK 17+ and network access to fetch uncached dependencies.

### 7.2. File settings.gradle

```groovy
rootProject.name = 'source-set-lab'
```

### 7.3. File build.gradle — full baseline contents

```groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

sourceSets {
    main {
        java {
            srcDir 'src/extra/java'
        }
        resources {
            srcDir 'src/extra/resources'
        }
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter-api'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'example.App'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    testLogging {
        events 'passed', 'failed', 'skipped'
    }
}
```

- `application` applies Java support and creates the `run` task, in addition to the Java plugin tasks.
- `java.srcDir` and `resources.srcDir` append roots to **main**, keeping the default convention. No `extra` SourceSet is defined.
- `implementation` puts Commons Lang on main compile/runtime dependencies.
- `testImplementation` of JUnit BOM and Jupiter API enables test compilation; `testRuntimeOnly` provides Jupiter Engine and Platform Launcher.
- JUnit BOM `5.11.4` manages Jupiter `5.11.4` and Platform `1.11.4`; versionless coordinates in the example work only because the BOM participates in the graph.
- `useJUnitPlatform()` configures the test runner mechanism; it does not download test dependencies by itself.

**There is no need to declare `sourceSets.test` in the lab**, because the Java plugin already created this source set. The project uses the two convention test directories.

### 7.4. File src/main/resources/app.properties

```properties
name=gradle
```

Here the file contains ASCII so it reads consistently across environments. The Java code below explicitly uses UTF-8 when loading properties for consistency when real projects contain Vietnamese text.

### 7.5. File src/extra/resources/extra/info.txt

```text
resources-ok
```

The classpath resource name is `extra/info.txt`. Even though the source file is in a non-default directory `src/extra/resources`, after adding `resources.srcDir`, it is still a resource of the main SourceSet. It will be copied by `processResources` to `build/resources/main/extra/info.txt`.

### 7.6. File src/extra/java/example/TextFormatter.java

```java
package example;

import java.util.Locale;

public final class TextFormatter {
    private TextFormatter() {
    }

    public static String wrap(String text) {
        return "[" + text.toUpperCase(Locale.ROOT) + "]";
    }
}
```

`TextFormatter` is a **production** class even though it resides in `src/extra/java`. Because `srcDir` appended the root, `compileJava` compiles this class together with files in `src/main/java`. There is no `compileExtraJava` in the lab.

### 7.7. File src/main/java/example/App.java

```java
package example;

import org.apache.commons.lang3.StringUtils;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String message() {
        Properties props = new Properties();

        try (InputStream in = App.class.getClassLoader()
                .getResourceAsStream("app.properties")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing app.properties");
            }
            props.load(new InputStreamReader(
                    in, StandardCharsets.UTF_8));
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }

        String name = StringUtils.capitalize(
                props.getProperty("name"));

        String extra;
        try (InputStream in = App.class.getClassLoader()
                .getResourceAsStream("extra/info.txt")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing extra/info.txt");
            }
            extra = new String(in.readAllBytes(),
                    StandardCharsets.UTF_8).trim();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }

        return TextFormatter.wrap(name) + " " + extra;
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**Explanation of each data source:**

1. `StringUtils.capitalize` is provided by Commons Lang, proving that the main compile classpath resolved the `implementation` dependency.
2. `App.java` belongs to the default Java source root.
3. `TextFormatter.java` belongs to the additional Java source root; since both classes share package `example`, the compiler uses them normally.
4. `app.properties` from the default resources root is located via `ClassLoader`.
5. `extra/info.txt` from the additional resources root is located via the same ClassLoader.
6. `StringUtils.capitalize("gradle")` returns `Gradle`. `TextFormatter.wrap("Gradle")` returns `[GRADLE]`, so combining with the text resource produces the expected output.
7. The code explicitly checks for `null`; it does not depend on `System.getProperty("user.dir")` or source paths existing after packaging.

### 7.8. File src/test/resources/test-only.txt

```text
test-data
```

This file is exclusively for the test source set. It is copied by `processTestResources` and placed on the test runtime classpath; it is **not in the main JAR** under the standard configuration.

### 7.9. File src/test/java/example/AppTest.java

```java
package example;

import org.junit.jupiter.api.Test;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class AppTest {
    @Test
    void combinesJavaAndResources() {
        assertEquals("[GRADLE] resources-ok", App.message());
    }

    @Test
    void readsTestOnlyResource() throws IOException {
        try (InputStream in = getClass().getClassLoader()
                .getResourceAsStream("test-only.txt")) {
            assertNotNull(in);
            String text = new String(in.readAllBytes(),
                    StandardCharsets.UTF_8).trim();
            assertEquals("test-data", text);
        }
    }
}
```

There are **two** `@Test` methods. The first test accesses `main output` and production classes; the second reads a fixture from **test resources**. Because test sources import the Jupiter API, JUnit is declared in test scope without making the production JAR depend on test libraries.

### 7.10. Running in practice and reliable stdout

Linux/macOS:

```bash
./gradlew clean run --console=plain
./gradlew test --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean run --console=plain
.\gradlew.bat test --console=plain
```

**The stdout printed by `App.main` itself** is a single line:

```text
[GRADLE] resources-ok
```

That is the direct result of the Java code and resource files shown. The Gradle console may also print daemon info, task execution, timing, and `BUILD SUCCESSFUL`; do not compare the entire log byte-for-byte.

With Maven Central reachable and the files matching the lab, `AppTest` has **2 PASSING tests**. Because `testLogging` enables events, part of the log may look like:

```text
AppTest > combinesJavaAndResources() PASSED
AppTest > readsTestOnlyResource() PASSED
BUILD SUCCESSFUL
```

This is an **illustrative snippet**; test order is not guaranteed. If the app runs but tests fail to compile due to missing JUnit, inspect `testCompileClasspath`. If tests compile but fail at runtime due to missing JUnit Platform Engine/Launcher, inspect `testRuntimeClasspath`.

### 7.11. Inspecting class/resource outputs after build

```text
build/
├── classes/
│   └── java/
│       ├── main/
│       │   └── example/
│       │       ├── App.class
│       │       └── TextFormatter.class
│       └── test/
│           └── example/AppTest.class
└── resources/
    ├── main/
    │   ├── app.properties
    │   └── extra/info.txt
    └── test/
        └── test-only.txt
```

After `./gradlew jar`, the main JAR typically contains:

```text
META-INF/MANIFEST.MF
example/App.class
example/TextFormatter.class
app.properties
extra/info.txt
```

There is **no** `AppTest.class` or `test-only.txt` in the main JAR by default. Inspect the actual contents with the JDK tool:

```bash
./gradlew jar --console=plain
jar tf build/libs/source-set-lab.jar
```

The `jar tf` command uses JDK's `jar` and the lab's default archive name (`rootProject.name = 'source-set-lab'`, with no other project version set). If a build overrides archiveBaseName/version/classifier, use the actual JAR name in `build/libs`.

## 8. Difference between SourceSetOutput and classesDirs

In Gradle, `sourceSets.main.output` has type `SourceSetOutput` (a `FileCollection`). It is not just the `.class` directory.

| Accessor | Includes |
| --- | --- |
| `sourceSets.main.output.classesDirs` | Directories containing `.class` files, potentially multiple dirs from Java/Kotlin/Groovy. |
| `sourceSets.main.output.resourcesDir` | Resource output directory of the SourceSet (`File`, may be `null` in some configurations). |
| `sourceSets.main.output` | All classes dirs, processed resources dir, and any additionally registered output dirs. |
| `sourceSets.main.java.destinationDirectory` | Target `DirectoryProperty` for Java compilation; in the standard Java plugin it typically contributes to `classesDirs`. |

**Gradle 8+ note:** accessing `sourceSets.main.output.classesDirs` alone does not automatically make a task depend on `processResources`. It primarily carries task dependencies that produce class files. If a task needs **both classes and resources**, use **`sourceSets.main.output`** as input; do not take only `classesDirs` and expect resources to already be processed.

Example artifact copy task:

```groovy
tasks.register('copyMainOutput', Copy) {
    from sourceSets.main.output
    into layout.buildDirectory.dir('copied-main-output')
}
```

When running `./gradlew copyMainOutput`, the task picks up `example/App.class` as well as `app.properties` and `extra/info.txt` via task output relationships. `Copy.from(sourceSets.main.output)` is explicit dataflow, far better than hardcoding `build/classes/java/main` and `build/resources/main` individually.

### 8.1. Do not arbitrarily merge multiple task outputs into the same directory

Changing `java.destinationDirectory` to `build/resources/main` so that "everything sits together" easily creates output overlap. That harms up-to-date checking, caching, stale file cleanup, and ownership. Keep classes and resources outputs separated by convention or with clear ownership, then use `SourceSetOutput` to aggregate them for JAR/runtime.

## 9. Adding a new SourceSet for integrationTest

`srcDir` only appends to the same source group. If you want **an independent test suite** with a different classpath, different tasks, and a separate lifecycle, you should define a **new SourceSet** or use the **JVM Test Suite plugin**.

### 9.1. When is a new SourceSet needed?

- Integration tests need database drivers, API servers, or container tools that unit tests do not use.
- Code generation requires a separate compile/packaging step.
- A module has fast tests and slow tests with separate tasks/reports.
- A source group needs compiled classes that should not be packaged into the main JAR.

You do not need a new SourceSet just to add a `src/legacy/java` folder if its contents are still **main code** sharing the same compile/runtime classpath.

### 9.2. An example extension to the lab: integrationTest

**The snippet below is an extension**; place it at the end of `build.gradle` from the lab in section 7 (do not add multiple duplicate blocks of the same name):

```groovy
sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'

        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}

configurations {
    integrationTestImplementation.extendsFrom implementation
    integrationTestRuntimeOnly.extendsFrom runtimeOnly
}

dependencies {
    integrationTestImplementation platform('org.junit:junit-bom:5.11.4')
    integrationTestImplementation 'org.junit.jupiter:junit-jupiter-api'
    integrationTestRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine'
    integrationTestRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'

    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

Explanation in order:

1. `sourceSets.integrationTest` creates a **separate** source group. The Java plugin automatically creates tasks like `compileIntegrationTestJava`, `processIntegrationTestResources`, `integrationTestClasses`, and configurations like `integrationTestImplementation`, `integrationTestRuntimeOnly`.
2. `compileClasspath += sourceSets.main.output` lets the integration tests compiler see production compiled classes.
3. `runtimeClasspath += sourceSets.main.output` lets the test JVM see production classes **and resources**.
4. `integrationTestImplementation.extendsFrom implementation` adds main implementation dependencies to the suite's compile scope; `integrationTestRuntimeOnly.extendsFrom runtimeOnly` adds needed main runtime-only libraries.
5. JUnit API goes in `integrationTestImplementation`, Engine/Launcher in `integrationTestRuntimeOnly`.
6. `tasks.register('integrationTest', Test)` is a **mandatory separate step** to run tests; creating a SourceSet **does not automatically create** a `Test` task running all tests of that SourceSet.
7. `testClassesDirs` specifies the test classes directories, and `classpath` specifies runtime dependencies. Especially with Gradle 9+, do not rely on old conventions assuming every custom Test task inherits the `test` SourceSet's classpath.
8. `shouldRunAfter` only prefers running `integrationTest` after unit `test` **if both are in the graph**; it does not pull `test` into the graph. `check.dependsOn` is what attaches `integrationTest` to the `check` lifecycle.

### 9.3. Runnable illustrative integration test code

Create **`src/integrationTest/java/example/AppIntegrationTest.java`**:

```java
package example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppIntegrationTest {
    @Test
    void mainResourcesReachIntegrationClasspath() {
        assertEquals("[GRADLE] resources-ok", App.message());
    }
}
```

Run:

```bash
./gradlew integrationTest --console=plain
./gradlew check --console=plain
```

`integrationTest` runs one test in the separate source set and is expected to PASS while the main lab remains intact. `check` runs all attached verification tasks, including unit `test` and `integrationTest`. Test files of the new SourceSet are not automatically packaged into the main JAR.

**Modern design alternative:** Gradle's JVM Test Suite plugin provides a `testing { suites { ... } }` DSL to model test suites, dependencies, and targets; it is suitable when organizations have multiple suites following a shared standard. The manual snippet above helps you understand every SourceSet/classpath/task mechanism clearly, though it is not the only way.

## 10. Generated Java source: do not merely add the build/generated path

A common mistake is having a task generate `.java` files under `build/generated`, and then writing:

```groovy
// ANTI-EXAMPLE: only adds path; does not describe who creates the files.
sourceSets.main.java.srcDir 'build/generated/sources/marker/java'
```

If the compiler runs before the source-generating task, `compileJava` will not find the files or will use stale sources. Sharing an output path string does not tell Gradle about the dependency **from the path name alone**. Do not run `generate...` manually before each compile as a long-term workaround.

### 10.1. Wiring generated sources to the producer task

The following code is a **standalone extension you can add to the lab** (it does not need to be applied alongside every other extension):

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.TaskAction

abstract class GenerateMarker extends DefaultTask {
    @OutputDirectory
    abstract DirectoryProperty getTargetDir()

    @TaskAction
    void generate() {
        File target = targetDir.file('example/GeneratedMarker.java')
                .get().asFile
        target.parentFile.mkdirs()
        target.setText(
            'package example; ' +
            'public final class GeneratedMarker { ' +
            'public static String value() { return "generated"; } }',
            'UTF-8'
        )
    }
}

def generator = tasks.register('generateMarker', GenerateMarker) {
    targetDir.set(layout.buildDirectory.dir(
            'generated/sources/marker/java'))
}

sourceSets {
    main {
        java.srcDir(generator)
    }
}
```

- `@OutputDirectory` informs Gradle that the producer creates a source tree.
- `tasks.register` returns a `TaskProvider`, not a string path.
- `java.srcDir(generator)` uses the task output as a source input, carrying the dependency on the generator along with it.
- `generateMarker` creates `example.GeneratedMarker` before compilation needs to read the file.
- Keep generated sources separated from regular `src/main/java`; do not check generated sources into version control if the project intends to regenerate them during the build.

After `./gradlew compileJava`, check for `build/classes/java/main/example/GeneratedMarker.class`; the compile task can pick up the new source through the input carrying the build dependency.

**Do not write generated source outputs directly into `src/main/java`**, so you avoid dirtying the working tree and complicating incremental builds. For annotation processors, use `JavaCompile`'s generated source mechanism and `annotationProcessor` path instead of creating an unnecessary custom generator task.

## 11. Generated resources: registering output vs. resource source root

If a task creates **ready-to-use resource files**, it does not necessarily have to make `processResources` copy them again. Gradle allows registering an additional output directory on `SourceSetOutput`.

Extended example from the `SourceSetOutput` documentation:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.TaskAction

abstract class GenerateCatalog extends DefaultTask {
    @OutputDirectory
    abstract DirectoryProperty getTargetDir()

    @TaskAction
    void generate() {
        File target = targetDir.file('generated/catalog.txt')
                .get().asFile
        target.parentFile.mkdirs()
        target.setText('generated resource\n', 'UTF-8')
    }
}

def generatedCatalog = tasks.register('generateCatalog',
        GenerateCatalog) {
    targetDir.set(layout.buildDirectory.dir(
            'generated/resources/catalog'))
}

sourceSets {
    main {
        output.dir(generatedCatalog)
    }
}
```

`output.dir(generatedCatalog)` registers the output directory along with the task that needs to execute. When `jar` or any task consumes the full `sourceSets.main.output`, that directory participates in classpath/packaging, and Gradle knows the producer task.

Distinguish the two models:

- `resources.srcDir('src/extra/resources')`: just an **input resource root**, normally going through `processResources` and ending up in `build/resources/main`.
- `output.dir(generatedCatalog)`: an **output directory already produced by a generator**, registered directly into the SourceSet output; do not assume it appears inside `build/resources/main`.

Do not let two generators write to the same directory or two tasks claim the same output file. When a task reads a generated file, prefer the original Provider/task output rather than a raw `new File("build/generated/...")`.

## 12. Customizing outputs, packaging, and runtime

### 12.1. Changing Java destinationDirectory

When you genuinely need to change where Gradle writes `.class` files:

```groovy
sourceSets {
    main {
        java {
            destinationDirectory.set(
                layout.buildDirectory.dir('custom-classes/main'))
        }
    }
}
```

This is an **intentional override**; do not add it to the lab without a real requirement. Normally you should stick to conventions so IDEs, plugins, and tooling face fewer surprises. Changing `java.destinationDirectory` does not change where `processResources` emits files.

### 12.2. Packaging main output

The Java plugin's `jar` task packages `sourceSets.main` output by default. If you need to build a separate artifact from a custom SourceSet, you can register a `Jar` task for that SourceSet:

```groovy
tasks.register('integrationTestJar', Jar) {
    archiveClassifier = 'integration-tests'
    from sourceSets.integrationTest.output
}
```

This snippet only runs if you created the `integrationTest` SourceSet in section 9; it does not apply to the basic lab. It builds a JAR **of the integration test output**, separate from the main JAR; it does not automatically publish the artifact or execute integration tests.

### 12.3. Do not replace classpath with a raw File list unnecessarily

Anti-pattern example:

```groovy
tasks.register('runManually', JavaExec) {
    mainClass = 'example.App'
    // WRONG: only external dependencies, missing local classes/resources:
    classpath = configurations.runtimeClasspath
}
```

Proper way for a `JavaExec` running main code:

```groovy
tasks.register('runMainAgain', JavaExec) {
    mainClass = 'example.App'
    classpath = sourceSets.main.runtimeClasspath
}
```

The second snippet includes **compiled class dirs, resource dirs, and dependencies**. For `application` projects, you typically do not need to define `JavaExec` yourself because `run` already handles this properly.

## 13. Step-by-step SourceSet and classpath diagnosis

### Step 1 — Identify the error category

| Error | Clues to inspect |
| --- | --- |
| `compileJava NO-SOURCE` | `sourceSets.main.java.srcDirs`, include/exclude, `.java` file locations. |
| `cannot find symbol TextFormatter` | Was `src/extra/java` added to main? Are package/class names exact? |
| `package org.apache.commons.lang3 does not exist` | `implementation`/`compileClasspath`, repository and version. |
| `Missing app.properties` | Is file under a resources root? Did `processResources` run? Is ClassLoader path right? |
| `Missing extra/info.txt` | `resources.srcDir('src/extra/resources')`, relative path `extra/info.txt`. |
| Test cannot find `test-only.txt` | `src/test/resources`, `processTestResources`, test runtime classpath. |
| Test compile fails on JUnit | `testImplementation`, `testCompileClasspath`. |
| Test compile passes but tests do not run | Engine, Launcher, `useJUnitPlatform`, `testRuntimeClasspath`. |
| `NoClassDefFoundError` at runtime | `runtimeClasspath` or outputs missing from runtime. |
| JAR missing resource file | `processResources`, `sourceSets.main.output`, `jar` contents. |
| `srcDirs = [...]` caused classes to vanish | Previous list was replaced, not appended. |
| Custom `integrationTest` does not run | Is there a `Test` task? Are `testClassesDirs`, `classpath`, and `check.dependsOn` set? |

### Step 2 — Inspect the task graph

```bash
./gradlew classes --dry-run --console=plain
./gradlew test --dry-run --console=plain
```

In the standard lab, you will see `compileJava`, `processResources`, `classes`, and the test tasks in their respective graphs. With `--dry-run`, Gradle **does not run actions**, so it does not verify files were created; tasks may show `SKIPPED` due to the dry run.

If generated sources/resources are wired via the proper output Provider, the data-generating task will appear in the graph before its consumer. If only a raw path string was added, the generator may be absent.

### Step 3 — Inspect dependency classpaths

```bash
./gradlew -q dependencies --configuration compileClasspath
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencies --configuration testCompileClasspath
./gradlew -q dependencies --configuration testRuntimeClasspath
```

In the base lab, `commons-lang3` should appear in the main compile/runtime graphs. JUnit belongs to test compile/runtime according to declared scopes. Do not use `dependencies --configuration implementation` as final proof of the **resolved** classpath, because `implementation` is a declarable bucket.

When an unexpected version is selected, use:

```bash
./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency org.apache.commons:commons-lang3
```

### Step 4 — Inspect actual outputs and packaging

```bash
./gradlew clean classes test jar --console=plain
jar tf build/libs/source-set-lab.jar
```

Check both `build/classes/java/main` and `build/resources/main` instead of guessing from a single directory. If resources were copied yet the app cannot find them, re-read the path string passed to `getResourceAsStream` and verify the class loader has the proper `SourceSet main runtimeClasspath`.

### Step 5 — Check inputs and up-to-date status

```bash
./gradlew classes --info --console=plain
./gradlew classes --info --console=plain
```

The second run may report `UP-TO-DATE` when inputs/outputs have not changed; that is normal. If a new file in a source root is not picked up, check exclude patterns, directory paths, and which tasks are running. If a producer wrote files outside its declared output directory, Gradle cannot accurately track inputs/outputs and optimizations may break.

## 14. Common pitfalls to avoid

1. **Confusing SourceSet with a directory**: A SourceSet can have multiple source/resource roots; you do not need a new SourceSet for each folder.
2. **Assigning `srcDirs = [...]` when intending to append**: wipes out convention roots. Use `srcDir(...)` to add.
3. **Putting resources into `java.srcDir`**: The Java SourceDirectorySet primarily selects `.java` files and does not replace `processResources`.
4. **Reading `src/main/resources` via OS filesystem paths**: JAR/IDE builds have different working directories; use the classpath resource API.
5. **Forgetting the Java package path**: misplaced files may not fail immediately, yet cause confusion with tools and generated code.
6. **Packaging test resources into the production JAR**: leaks test data/fixtures; keep `test` separate.
7. **Confusing `SourceSet.output.classesDirs` with full output**: misses resources and `processResources` task dependencies.
8. **Using `configurations.runtimeClasspath` to run local classes**: omits local source set outputs.
9. **Running only `compileJava` and expecting processed resources**: requires `processResources` or `classes`.
10. **Adding a generated dir as a raw path string without wiring the generator task**: risks build races and stale files.
11. **Two tasks writing to the same output dir**: causes overlaps, breaking caching and up-to-date checks.
12. **Evaluating `classpath.files` during configuration phase**: forces eager resolution and breaks lazy configuration.
13. **Creating a custom SourceSet and expecting an automatic Test task**: compilation tasks are created, while the execution `Test` task requires configuration.
14. **Custom Test task missing `testClassesDirs` or `classpath`**: Gradle 9 does not automatically inherit defaults from the `test` source set.
15. **Using `mustRunAfter` instead of a data dependency**: ordering does not add tasks to the graph.
16. **Assuming `testImplementation` puts a library on main runtime**: source sets/scopes have one-way relationships.
17. **Changing classes/resource output locations unnecessarily**: surprises IDEs and convention-based build logic.
18. **Copying binary resources with `expand`**: corrupts bytes; filter only suitable text files.
19. **Ignoring encoding**: `.properties` files with Unicode should be read intentionally with UTF-8 (or standard escaping).
20. **Confusing SourceSet with Java modules (JPMS)**: `module-info.java` belongs to the Java module system; SourceSet is a build model concept.

## 15. Practice exercises and answers

**Exercise 1 — Reading structure:** In the lab, which SourceSet does `src/extra/java/example/TextFormatter.java` belong to? Which task does Gradle use to compile it? **Answer:** `main`, `compileJava`. Reason: `main.java.srcDir` appends a root without creating a new SourceSet.

**Exercise 2 — Append vs. replace:** If you replace `java.srcDir 'src/extra/java'` with `java.srcDirs = ['src/extra/java']`, is `src/main/java/example/App.java` still compiled? **Answer:** Not according to the remaining roots, unless the default root is added back elsewhere.

**Exercise 3 — Resources:** Why is `extra/info.txt` used in `getResourceAsStream`, instead of `src/extra/resources/extra/info.txt`? **Answer:** ClassLoader resolves paths relative to the **processed classpath root**, not the source folder path.

**Exercise 4 — Output:** When `sourceSets.main.output.classesDirs` is ready, are you guaranteed that `processResources` has finished? **Answer:** No; to require both classes and resources, use `sourceSets.main.output`.

**Exercise 5 — Test fixture:** Why is `test-only.txt` absent from the main JAR? Which SourceSet manages it and which task copies it? **Answer:** `test.resources`, `processTestResources`; it is not included in the main `jar` by default.

**Exercise 6 — Compile vs. runtime:** Main has `implementation 'org.apache.commons:commons-lang3:3.17.0'`. Which commands inspect the compile and runtime graphs? Why can the same dependency appear in both? **Answer:** `dependencies --configuration compileClasspath` and `runtimeClasspath`, because `implementation` participates in both compile and runtime.

**Exercise 7 — Extending the lab:** Add `src/extra/resources/extra/second.txt`, read it via ClassLoader, and run `./gradlew run`. Predict where Gradle copies the file and its resource path. **Answer:** `build/resources/main/extra/second.txt` and `extra/second.txt`.

**Exercise 8 — Custom suite:** Why does `sourceSets.integrationTest` create `compileIntegrationTestJava` without automatically running tests? Which properties must be configured on a custom `Test` task? **Answer:** `testClassesDirs` and `classpath`, plus attaching to `check` if it should participate in the lifecycle.

**Exercise 9 — Generated sources:** Why is `java.srcDir(generator)` better than `java.srcDir('build/generated/...')`? **Answer:** It carries the producer task's output and dependency, so the compiler does not rely on files leftover from an old build.

**Exercise 10 — Generated resources:** Compare `resources.srcDir('src/extra/resources')` and `output.dir(generateCatalog)`. Which one flows through `processResources`, and which registers an extra output already produced by a task?

**Exercise 11 — Resource filtering:** Try adding `version.properties` containing `version=${appVersion}`. Why is `inputs.property` needed when substituting the version value, and why shouldn't template expansion be used for binary resources?

**Exercise 12 — Java classpath:** Create a `JavaExec` with `classpath = configurations.runtimeClasspath` and run it. When does it throw `ClassNotFoundException`? Fix it by using `sourceSets.main.runtimeClasspath`.

### Quick self-check

1. **Must a SourceSet map to exactly one source directory?** No.
2. **Which plugin creates `main` and `test`?** `java` and plugins built on top of the Java plugin.
3. **How does `srcDir` differ from `srcDirs =`?** Append vs. replace.
4. **Default main resource root?** `src/main/resources`.
5. **Default test resource root?** `src/test/resources`.
6. **Who copies main resources?** `processResources`.
7. **Who copies test resources?** `processTestResources`.
8. **Does `sourceSets.main.output` contain only class files?** No, also resources and extra registered output dirs.
9. **Can `runtimeClasspath` contain resources?** Yes, via SourceSet output.
10. **Is `implementation` a resolved file collection?** No, it is a declarable dependency bucket.
11. **Is `classpath = configurations.runtimeClasspath` enough for JavaExec to run a local main class?** No, it misses local outputs.
12. **Does adding a new SourceSet automatically create a custom Test task?** No.
13. **Where should `testClassesDirs` of a custom Test task come from?** `sourceSets.<name>.output.classesDirs`.
14. **Does a SourceSet automatically package everything into the JAR?** Only packaging tasks configured to use that output; `jar` uses `main` by default.
15. **When should you choose JVM Test Suite?** When you want to model multiple test suites with separate dependencies/targets rather than manually wiring each task.

## 16. Official Documentation

- **Gradle — Building Java & JVM Projects:** SourceSet, source directories, classpaths, resources, and custom integration test setup: https://docs.gradle.org/current/userguide/building_java_projects.html
- **Gradle — Java Plugin:** task list, default layout, and source set properties: https://docs.gradle.org/current/userguide/java_plugin.html
- **Gradle — SourceSet DSL:** `java`, `resources`, `allJava`, `allSource`, `compileClasspath`, `runtimeClasspath`: https://docs.gradle.org/current/dsl/org.gradle.api.tasks.SourceSet.html
- **Gradle — SourceDirectorySet DSL:** `srcDir`, `srcDirs`, `include`, `exclude`: https://docs.gradle.org/current/dsl/org.gradle.api.file.SourceDirectorySet.html
- **Gradle — SourceSetOutput API:** `classesDirs`, `resourcesDir`, `output.dir`, and generated resources: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/SourceSetOutput.html
- **Gradle — Java Testing:** configuring SourceSet `integrationTest`, custom `Test`, `testClassesDirs`/`classpath`: https://docs.gradle.org/current/userguide/java_testing.html
- **Gradle — Working With Files:** resource copying, filters, reproducibility, and lazy file wiring: https://docs.gradle.org/current/userguide/working_with_files.html
- **Gradle — ProcessResources DSL:** `filesMatching`, `expand`, `filteringCharset`: https://docs.gradle.org/current/dsl/org.gradle.language.jvm.tasks.ProcessResources.html
- **Gradle — Creating Dependency Configurations:** `implementation`/`runtimeOnly` scopes, resolvable classpaths: https://docs.gradle.org/current/userguide/declaring_configurations.html
- **Gradle — JVM Test Suite Plugin:** alternative solution for multiple test suites: https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html
- **Gradle — Gradle 8 migration:** `classesDirs` no longer automatically pulls `processResources` as before: https://docs.gradle.org/current/userguide/upgrading_version_7.html

**Conclusion:** A SourceSet models **a group of code and resources sharing a compile/runtime context**, not just a single folder. When appending sources, use `srcDir()`; when replacing all roots, use `srcDirs = [...]`. Resources must be processed and read from the classpath, not from source paths. Clearly distinguish **compileClasspath**, **runtimeClasspath**, **SourceSet.output**, and **output.classesDirs**; create a new SourceSet only when you genuinely need separate classpaths, tasks, or lifecycles. For generated files, wire the producer task output so Gradle guarantees proper build ordering and reproducibility.
