# Building a Java Application from Init to Run, Test, and Distribution with Gradle

## 1. Comprehensive Practice: Going from an Empty Directory to a Runnable Distribution

A real-world Java application does not stop at running `javac` successfully. We need consistent build initialization, dependency management, a pinned JDK, source compilation, automated testing, application execution, artifact packaging, and finally giving others a **distribution** containing libraries along with launch scripts.

This lesson belongs to the **Build Tool Gradle** topic, in the **Comprehensive Practice** group, with the main objective **“Building a Java application from init to run, test, and distribute”**. All sections are connected by **one continuous project**, avoiding merely introducing commands without code to try.

We will create the command-line application `greeting-cli`:

- Accept a user's name via command-line arguments.
- Normalize whitespace and capitalize the first letter using the Apache Commons Lang library.
- Print a UTF-8 greeting.
- Use **Java 17**, **Gradle Groovy DSL**, the **Application plugin**, and **JUnit Jupiter**.
- Include the Gradle Wrapper so others run the exact Gradle version.
- Include tests for null, blank, lowercase, and multiple spaces.
- Generate JAR, ZIP/TAR distributions, an install directory, and `bin/greeting-cli`/`bin/greeting-cli.bat` scripts.
- Prove that the distribution contains the required dependency, so recipients do not have to manually add `commons-lang3.jar` to the classpath.
- Inspect outputs and identify common errors in dependency resolution, toolchains, tests, and packaging.

**Final functional result:** when running `greeting-cli Linh` from the installed distribution, the Java program prints:

~~~text
Xin chào, Linh!
~~~

With `greeting-cli "mai anh"`:

~~~text
Xin chào, Mai anh!
~~~

This is an educational CLI program, not yet a web service or OS installer. The Gradle Application plugin generates scripts and archives; it **does not bundle a JRE/JDK automatically**. The machine running the distribution needs a compatible Java runtime, here Java 17 or a suitable newer version.

### 1.1. Pipeline diagram

~~~text
Pre-installed Gradle used to bootstrap
                   |
                   v
            gradle init
       --type java-application
       --dsl groovy
       --no-split-project
       --java-version 17
                   |
                   v
          Gradle Wrapper
          settings.gradle
           build.gradle
             Java source
                tests
                   |
                   v
        ./gradlew compileJava
                   |
                   v
        ./gradlew test / check
                   |
                   v
       ./gradlew run --args=...
                   |
                   v
      ./gradlew build / assemble
                   |
             +-----+------+
             |            |
             v            v
        JAR artifact   ZIP/TAR distributions
                         +-- bin/ launcher scripts
                         +-- lib/ application JAR
                         +-- lib/ third-party JAR
                         +-- README.txt
                               |
                               v
                 installDist / extract
                               |
                               v
                  run outside Gradle
~~~

### 1.2. After this lesson, the learner can

1. Run `gradle init` with the right options on Gradle 9.9 and explain the choices `--type java-application`, `--dsl groovy`, `--no-split-project`, `--test-framework junit-jupiter`, and `--java-version 17`.
2. Distinguish between the pre-installed Gradle used for bootstrapping and the generated Gradle Wrapper.
3. Read `settings.gradle`, `build.gradle`, `src/main/java`, and `src/test/java`.
4. Configure `application.mainClass` and `java.toolchain` accurately.
5. Declare `implementation`, `testImplementation`, and `testRuntimeOnly` for their proper purposes.
6. Use `run --args` to test command-line arguments and stdout.
7. Write JUnit Jupiter tests and run all of them or filter a single method.
8. Understand `check`, `assemble`, `build`, `jar`, and the `distZip`/`distTar`/`installDist` tasks.
9. Run the script in `build/install/greeting-cli/bin` without `gradlew run`.
10. Verify JARs, dependency JARs, reports, and archive contents.
11. Know how to diagnose errors and execute CI/release within proper boundaries.
12. Avoid confusing a plain `jar` with a fat/uber JAR.

---

## 2. Prerequisites and Version Compatibility

This practice is written according to the official **Gradle 9.9.0** documentation (verified in November 2026). `init` options may differ in older Wrapper versions. When working on another project, read the documentation page for **that exact Gradle version**.

### 2.1. What to prepare

- **JDK 17** for the compiler and runtime of the example; not just a JRE if you want to compile.
- A **pre-installed, trusted Gradle distribution** to run the initial `gradle init`. After `init` generates the Wrapper, a pre-installed Gradle is not needed to use the project.
- A Linux/macOS terminal or PowerShell on Windows.
- Connection to Maven Central the first time Gradle downloads Apache Commons Lang and JUnit; if the exact artifacts are already in the dependency cache, it can run offline under those conditions.
- A new directory without files that need to be preserved. Do not run `init --overwrite` in a repo containing important data.
- Permissions to create source files and read/write in the project directory.
- A JDK compatible with the Gradle distribution being used. With Gradle 9.9.0, the JVM running Gradle must be within the range supported by Gradle; JDK 17 is a concrete, suitable choice for this lesson.

### 2.2. Check tools

Linux/macOS:

~~~bash
java -version
javac -version
gradle --version
~~~

Windows PowerShell:

~~~powershell
java -version
javac -version
gradle --version
~~~

`java` displays the Java runtime, `javac` indicates the JDK compiler; `gradle --version` at this point is only for bootstrapping. After creating the project, **always prefer**:

~~~bash
./gradlew --version
~~~

or on Windows:

~~~powershell
.\gradlew.bat --version
~~~

to verify the pinned Gradle Wrapper.

### 2.3. Java runtime, Gradle JVM, and toolchain are different

- **Gradle JVM:** the Java process running the Gradle Daemon. Check via `./gradlew --version`.
- **Java toolchain:** the JDK that Gradle selects for JavaCompile, Test, and toolchain-aware tasks.
- **Java invoked by the start script:** the Java runtime available on **the machine running the distribution**, typically via `JAVA_HOME` or `PATH`, not automatically taken from the source repository's JDK.
- **IDE Project SDK:** may be a different Java version if the IDE has not synced yet.

A configuration `java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }` helps Gradle choose a Java 17 toolchain for Java work; it **does not create a JDK 17 inside the ZIP distribution**.

---

## 3. Initialization Step: `gradle init` and Controlled Template Selection

According to Gradle 9.9 documentation, the Build Init plugin supports `java-application`, Groovy DSL, JUnit Jupiter, package, project name, `--into`, and the option not to split into multiple subprojects. This lesson **deliberately chooses a single project** so all `build.gradle` and `build/` reside at the root.

### 3.1. Initialize from the parent directory (Linux/macOS)

In a learning directory that does not contain another project to overwrite, run:

~~~bash
gradle init \
  --type java-application \
  --dsl groovy \
  --test-framework junit-jupiter \
  --package org.example.greeting \
  --project-name greeting-cli \
  --no-split-project \
  --java-version 17 \
  --use-defaults \
  --into ./greeting-cli

cd greeting-cli
./gradlew --version
~~~

Understand the meaning of each parameter:

| Parameter | Reason |
| --- | --- |
| `--type java-application` | Creates a Java CLI application build and applies the Application plugin |
| `--dsl groovy` | Generates `.gradle` rather than `.gradle.kts` |
| `--test-framework junit-jupiter` | Selects JUnit Jupiter, avoiding confusion with JUnit 4 |
| `--package org.example.greeting` | Java namespace in the generated source |
| `--project-name greeting-cli` | Root project name consistent with archives/scripts |
| `--no-split-project` | Avoids the multi-module template and uses a single-project root |
| `--java-version 17` | Project is generated for Java 17 |
| `--use-defaults` | Selects defaults for other unspecified prompts |
| `--into ./greeting-cli` | Creates the project in a new subfolder |

**Note:** File names and sample template code generated by Gradle init can change across Gradle versions. In this lesson, we **explicitly replace the build files and sample Java classes** with the contents in sections 4–6. Therefore, it does not depend on whether a specific template version chooses `App.java` or `Main.java`.

### 3.2. PowerShell on Windows

You can write all options on a single line (without needing backslash line continuation):

~~~powershell
gradle init --type java-application --dsl groovy --test-framework junit-jupiter --package org.example.greeting --project-name greeting-cli --no-split-project --java-version 17 --use-defaults --into ./greeting-cli
Set-Location greeting-cli
.\gradlew.bat --version
~~~

If PowerShell cannot find `gradle`, install/bootstrap a suitable Gradle distribution or use a trusted IDE Gradle installation to create the project. **Do not use an unfamiliar Wrapper JAR downloaded from the web** to solve this error.

### 3.3. If you want to use interactive mode

From an empty directory with Gradle pre-installed:

~~~bash
gradle init
~~~

Choose **Java application**, **Groovy DSL**, **JUnit Jupiter**, **Java 17**, and **single-project** according to your Gradle version's prompts. Because prompts/versions can vary, the rest of the lesson uses the `init` command with fixed flags to reduce ambiguity.

### 3.4. Why not run `./gradlew init` in an empty directory?

An empty directory **does not have a Wrapper yet**. To have the `./gradlew` command, you need `gradlew`/`gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and properties. Pre-installed Gradle is only used for the bootstrap step. `gradle init` creates the Wrapper for the new project, and then you commit the Wrapper to version control.

If you are in a **repository that already has a trusted Wrapper**, you can use that repository's Wrapper for corresponding tasks, but do not make re-initializing a repo that already has source code the default action.

### 3.5. Do not use `--overwrite` unintentionally

`gradle init` has an `--overwrite` option that allows writing over existing files. This lesson uses `--into` to a new directory to avoid destroying source code. If `greeting-cli` already has files you need to keep, stop and clarify the target; **do not run `--overwrite` just to force the command to succeed**.

---

## 4. Locking the Project Structure Used Throughout the Lesson

After `init` with `--no-split-project`, we use a single root project. Final layout:

~~~text
greeting-cli/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/java/org/example/greeting/
│   │   ├── Greeter.java
│   │   └── Main.java
│   ├── test/java/org/example/greeting/
│   │   └── GreeterTest.java
│   └── dist/
│       └── README.txt
└── build/                          (generated by Gradle when running tasks)
    ├── classes/
    ├── libs/
    ├── reports/tests/test/
    ├── test-results/test/
    ├── scripts/
    ├── install/
    └── distributions/
~~~

The directories inside `build/` only appear when the relevant tasks have run. `build/` **is not source** and does not need to be created manually. Root `settings.gradle` and `build.gradle` are the files we will write completely in the following sections.

**Handling samples pre-generated by init:** the template may generate `App.java`/`AppTest.java` in the selected package. Identify and **delete those exact sample files** when replacing them with `Greeter.java`/`Main.java`/`GreeterTest.java` from this lesson, so they do not skew the classpath/tests. Do not delete all of `src` or `gradle/wrapper`. If the build initializer also creates `gradle/libs.versions.toml` or comment files, they can be kept, but **the complete `build.gradle` below does not depend on them**.

### 4.1. Roles of source sets

| Path | Responsibility |
| --- | --- |
| `src/main/java` | Production Java code compiled into classes, packaged into the JAR |
| `src/main/resources` | Resources placed on the main runtime classpath, if any |
| `src/test/java` | Test classes compiled separately and excluded from the production JAR |
| `src/test/resources` | Test fixtures/resources, if any |
| `src/dist` | Optional files copied to the root of the application distribution |
| `build/classes/java/main` | Compiled classes of production source |
| `build/classes/java/test` | Compiled classes of test source |
| `build/libs` | JAR artifact |
| `build/reports/tests/test` | HTML test report |
| `build/test-results/test` | JUnit XML and test results |
| `build/install/greeting-cli` | Installed distribution directory |
| `build/distributions` | ZIP/TAR artifacts |

Do not place `Main.java` in `src/test/java`: code in the test source set is not packaged into the production JAR under default configuration.

---

## 5. `settings.gradle`: Declaring the Project Name Explicitly

Complete `settings.gradle` file:

~~~groovy
rootProject.name = 'greeting-cli'
~~~

This is a **single-project Gradle build**, so there is no `include 'app'` and no need to create `app/build.gradle`.

### 5.1. Consequences of forgetting `--no-split-project`

With certain versions/init options, Gradle may create multiple projects, for example `app` under root with task paths `:app:run`, `:app:test`, and archives in `app/build/...`. **Do not mix that layout into this lesson**.

When using an actual generated multi-project template:
- Check `settings.gradle` to see `include`.
- Use `:app:run`, `:app:test`, and `app/build.gradle` appropriately.
- If you want to follow this lesson exactly, recreate **a new project** with `--no-split-project` instead of moving files around uncontrollably.

### 5.2. Keep the Gradle Wrapper intact and check the version

Check `gradle/wrapper/gradle-wrapper.properties`, the file created by `init`. A fixed distribution URL has the form:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
~~~

The URL above is an example for Gradle 9.9.0; the one generated by `init` according to your bootstrap Gradle will reflect the actual distribution/version. Do not just edit the URL to “upgrade the version” while skipping the Wrapper JAR and compatibility checks.

**Security:** Gradle recommends pinning `distributionSha256Sum` with the officially published checksum and verifying the Wrapper JAR, especially when upgrading Gradle. Do not fabricate a checksum or copy a checksum from another version. Everyone on the team should use `./gradlew` on the reviewed Wrapper rather than arbitrarily using a different `gradle` version.

---

## 6. Complete `build.gradle`: Java 17, Application, Dependencies, JUnit

This is a **runnable** file for the single-project demo. Replace the entire content of `build.gradle` generated by init (in the exercise project), keeping the Wrapper files intact.

~~~groovy
plugins {
    id 'application'
}

group = 'org.example'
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
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

application {
    mainClass = 'org.example.greeting.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'failed', 'skipped'
    }
}
~~~

### 6.1. Why `application` instead of just `java`?

`application` is the Gradle plugin for **executable JVM applications**. It automatically applies the **Java plugin** and the **Distribution plugin**, and also provides:

- `run` — JavaExec launching the main class with the runtime classpath.
- `startScripts` — generates Linux/macOS and Windows launch scripts.
- `installDist` — an installed directory distribution.
- `distZip` and `distTar` — archives containing the program, scripts, and dependencies.
- `assembleDist` — creates both ZIP and TAR.
- Standard Java tasks such as `compileJava`, `classes`, `jar`, `test`, `check`, and `build`.

If you only use the `java` plugin, there are no default `run` and application distribution tasks. Therefore, use `application` instead of manually writing a complex `JavaExec`/Copy task.

### 6.2. Why must `mainClass` be configured?

~~~groovy
application {
    mainClass = 'org.example.greeting.Main'
}
~~~

Gradle needs to know the class containing `public static void main(String[] args)` to run via `run` and populate the start scripts. **You must use the fully qualified class name**, not just `Main` if the file has package `org.example.greeting`.

In this lesson, `Main.java` has:

~~~java
package org.example.greeting;
~~~

so the correct class name is `org.example.greeting.Main`. If you change the package/class, you must update `application.mainClass`.

### 6.3. Dependency scopes

| Configuration | Where used | Example in demo |
| --- | --- | --- |
| `implementation` | Compile/runtime main code; runtime distribution contains required dependencies | Apache Commons Lang |
| `compileOnly` | Compile only; not carried to runtime automatically | Not used in demo |
| `runtimeOnly` | Main runtime only | Not used in demo |
| `testImplementation` | Compile/runtime tests | JUnit Jupiter API + engine via aggregate artifact |
| `testRuntimeOnly` | Test runtime only | JUnit Platform Launcher |
| `annotationProcessor` | Annotation processing for main compilation | Not used |

`implementation 'org.apache.commons:commons-lang3:3.17.0'` lets `Greeter.java` import `org.apache.commons.lang3.StringUtils`. This is an **external production dependency**, which the Application plugin puts into `lib/` of the distribution as needed at runtime.

`testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'` and `testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'` are for test execution and **should not end up in the production runtime distribution**.

### 6.4. Gradle Groovy DSL is different from Java

- `build.gradle` is a Gradle **Groovy DSL script**; it is not a Java file and is not compiled by `javac`.
- `Greeter.java` and `Main.java` are Java 17 production source.
- `GreeterTest.java` is Java 17 test source.
- Gradle plugins build the task graph; source code is compiled by the Java compiler during task execution.

This matters when diagnosing errors: `Could not find method implementation` is a build script/configuration issue; `cannot find symbol StringUtils` is a dependency/classpath/source issue; `NoClassDefFoundError` at runtime usually relates to the runtime classpath/distribution.

---

## 7. Production Java Code: Name, Whitespace, and Main Program

The application uses Commons Lang 3 to normalize names. All code is **complete Java 17 source** in the chosen package.

### 7.1. `src/main/java/org/example/greeting/Greeter.java`

~~~java
package org.example.greeting;

import org.apache.commons.lang3.StringUtils;

public final class Greeter {
    private Greeter() {
    }

    public static String greetingFor(String rawName) {
        String name = StringUtils.normalizeSpace(rawName);

        if (name == null || name.isBlank()) {
            return "Xin chào, bạn!";
        }

        return "Xin chào, " + StringUtils.capitalize(name) + "!";
    }
}
~~~

Line-by-line analysis:

- `StringUtils.normalizeSpace` trims leading/trailing whitespace and normalizes whitespace sequences; when input is `null`, the function returns `null`. This is an API of the declared `commons-lang3` library.
- `name == null || name.isBlank()` avoids `NullPointerException` via the short-circuit `||` operator and handles blank names.
- `StringUtils.capitalize` capitalizes the first character of the string if possible, **without turning every word into title case**. Thus `mai anh` becomes `Mai anh`, not `Mai Anh`.
- Does not use current time, randomness, mutable global state, or environment variables that would make results nondeterministic.
- The class is `final` with a private constructor because it only contains a static utility method.

### 7.2. `src/main/java/org/example/greeting/Main.java`

~~~java
package org.example.greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String rawName = args.length == 0
            ? "Gradle"
            : String.join(" ", args);

        System.out.println(Greeter.greetingFor(rawName));
    }
}
~~~

How it works:

- No arguments: uses the default name `Gradle`.
- One argument `Linh`: prints `Xin chào, Linh!`.
- Two arguments `mai`, `anh`: `String.join(" ", args)` produces `mai anh`, then `Greeter` capitalizes the first letter.
- Names containing spaces must be **properly quoted** in the shell/start script or passed properly in `--args`.
- `System.out.println` appends a newline according to the runtime; the displayed text has no extra whitespace.

### 7.3. Output of sample cases

| Input `args` | Raw name in Main | Java stdout |
| --- | --- | --- |
| No args | `Gradle` | `Xin chào, Gradle!` |
| `Linh` | `Linh` | `Xin chào, Linh!` |
| `linh` | `linh` | `Xin chào, Linh!` |
| `mai anh` with space preserved across arguments | `mai anh` | `Xin chào, Mai anh!` |
| `"   "` as an all-whitespace argument | `   ` | `Xin chào, bạn!` |

Every output in the table is the **output of the Java code above when built successfully**, not an example already executed on the reader's environment. If the console displays Vietnamese diacritics incorrectly, check terminal/JVM encoding instead of changing the Java logic.

---

## 8. Writing Tests in the Proper Package with JUnit Jupiter

### 8.1. `src/test/java/org/example/greeting/GreeterTest.java`

~~~java
package org.example.greeting;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreeterTest {
    @Test
    void greetsKnownName() {
        assertEquals(
            "Xin chào, Linh!",
            Greeter.greetingFor("Linh")
        );
    }

    @Test
    void capitalizesInitialLetter() {
        assertEquals(
            "Xin chào, Linh!",
            Greeter.greetingFor("linh")
        );
    }

    @Test
    void normalizesExtraSpaces() {
        assertEquals(
            "Xin chào, Mai anh!",
            Greeter.greetingFor("   mai    anh   ")
        );
    }

    @Test
    void returnsFallbackForBlank() {
        assertEquals(
            "Xin chào, bạn!",
            Greeter.greetingFor("   ")
        );
    }

    @Test
    void returnsFallbackForEmpty() {
        assertEquals(
            "Xin chào, bạn!",
            Greeter.greetingFor("")
        );
    }

    @Test
    void returnsFallbackForNull() {
        assertEquals(
            "Xin chào, bạn!",
            Greeter.greetingFor(null)
        );
    }
}
~~~

There are **6 JUnit test methods**. Each method verifies a practical behavior. Because `Greeter` does not access the network or files, tests run fast, independently, and have clear expected outputs.

### 8.2. What is `useJUnitPlatform`?

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The Gradle `Test` task needs to know to use JUnit Platform to discover tests annotated with `org.junit.jupiter.api.Test`. `useJUnitPlatform()` **does not automatically provide JUnit dependencies**; that is why we declared `testImplementation` and `testRuntimeOnly`.

If Jupiter dependencies are omitted, Java test source may fail to compile. If the launcher/engine matching the Gradle version is missing, the test runtime may report an engine/launcher error or fail to run tests as intended. With Gradle 9+, explicitly declare JUnit Platform Launcher instead of relying on leaked implementation details from Gradle internals.

### 8.3. Why not put test code into the production JAR?

`src/test/java` is compiled by `compileTestJava` and placed on the test runtime classpath. `jar` packages **main outputs** by default, excluding JUnit tests. The application distribution uses the **runtime dependencies of the main source set**, so JUnit test libraries do not become third-party runtime libraries for application users.

### 8.4. Run all tests

~~~bash
./gradlew test
~~~

In the build output, tasks like these may appear:

~~~text
> Task :compileJava
> Task :processResources NO-SOURCE
> Task :classes
> Task :compileTestJava
> Task :test
BUILD SUCCESSFUL
~~~

This is an **illustration of the task sequence**, not a guarantee of identical status every time. When inputs have not changed, tasks may be `UP-TO-DATE` or `FROM-CACHE`. When `testLogging.events` is enabled, Gradle may print additional method events.

Expected: **6 tests pass**, build has no failing assertions. If sample test code from `init` was not removed, the test count may be higher; this is why sample files must be identified in section 4.

### 8.5. Run a single test method

~~~bash
./gradlew test --tests "org.example.greeting.GreeterTest.normalizesExtraSpaces"
~~~

This helps investigate a specific case without running the whole class. Filter the entire test class:

~~~bash
./gradlew test --tests "org.example.greeting.GreeterTest"
~~~

If Gradle does not find matching tests, check the **fully qualified class name, method name, JUnit Platform config, and source directory** before deleting caches.

### 8.6. Reading HTML and XML test reports

Default paths are typically:

~~~text
build/reports/tests/test/index.html
build/test-results/test/TEST-org.example.greeting.GreeterTest.xml
~~~

The XML file name follows the test class under default naming. The HTML report is for learners to open in a browser; XML reports are typically read by CI to display test results/trends.

Do not treat `BUILD SUCCESSFUL` as the entirety of testing. When a task is skipped as `UP-TO-DATE`, you can view the last test report; when you need to re-run the action for investigation purposes, use `--rerun-tasks` deliberately.

### 8.7. Exercise: intentionally making a test fail

Temporarily change the implementation from:

~~~java
return "Xin chào, " + StringUtils.capitalize(name) + "!";
~~~

to:

~~~java
return "Chào, " + StringUtils.capitalize(name) + "!";
~~~

Then run:

~~~bash
./gradlew test
~~~

Because the JUnit assertions still expect `Xin chào`, the tests must fail. The purpose is to prove that **tests actually verify behavior** and `build` will fail if `check` fails. After the experiment, **restore** the correct implementation and run the tests again. Do not commit the broken snippet or use test skipping to hide failures.

---

## 9. Running the Application from Source with Gradle

### 9.1. Default run command

~~~bash
./gradlew -q run
~~~

Java application stdout:

~~~text
Xin chào, Gradle!
~~~

`-q` is `--quiet`: it reduces Gradle console messages so learners see program output more clearly. It does not make the Java process skip business logic or tests.

### 9.2. Passing one argument

~~~bash
./gradlew -q run --args="Linh"
~~~

Stdout:

~~~text
Xin chào, Linh!
~~~

### 9.3. Passing multiple words

~~~bash
./gradlew -q run --args="mai anh"
~~~

Because the application code joins `args` with spaces, stdout is:

~~~text
Xin chào, Mai anh!
~~~

`--args` is an option of the Gradle Application plugin `run` task. The string content is converted into command-line arguments for the Java application. With data containing quotes, special spaces, or `$` signs, shell/Gradle args parsing rules can be complex; test on the actual terminal and use simple strings first.

### 9.4. What does Gradle `run` actually do?

`run` is a task of type `JavaExec`. Gradle ensures main classes are compiled via task dependencies, constructs the **runtime classpath** containing classes and `implementation`/`runtimeOnly` dependencies, and launches `application.mainClass`.

Therefore running:

~~~bash
./gradlew run
~~~

is different from running:

~~~bash
java org.example.greeting.Main
~~~

bare. A `java` command without `-cp` (and without a prepared classpath) will not know where to find classes/libraries.

### 9.5. Inspecting dependencies included at runtime

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

In the graph, there is `org.apache.commons:commons-lang3:3.17.0`. To see why this module was selected:

~~~bash
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath
~~~

If the build fails at compile time because `StringUtils` is not found, check `implementation`, repositories, and the resolved classpath. Do not solve it by manually adding a JAR in the IDE and hoping CI or the distribution will have it too.

---

## 10. Compiling, Testing, and Build Lifecycle

### 10.1. Key tasks and their relationships

| Task | Work performed |
| --- | --- |
| `compileJava` | Compiles `src/main/java` |
| `processResources` | Copies `src/main/resources` if present |
| `classes` | Prepares main classes/resources |
| `compileTestJava` | Compiles `src/test/java` |
| `test` | Runs JUnit Jupiter |
| `check` | Aggregates verification tasks, including `test` by default |
| `jar` | Packages main output into an application library JAR |
| `assemble` | Assembles artifacts; with Application/Distribution, also includes archives |
| `build` | Aggregates `check` and `assemble` |
| `run` | Launches the application via JavaExec |
| `startScripts` | Generates Unix/Windows scripts |
| `installDist` | Creates a runnable application directory |
| `distZip` | Creates a ZIP of the distribution |
| `distTar` | Creates a TAR of the distribution |
| `assembleDist` | Creates both ZIP and TAR |

### 10.2. Running step by step

~~~bash
./gradlew compileJava
./gradlew test
./gradlew jar
./gradlew assemble
./gradlew build
~~~

You **do not have to run all five commands in CI**. They are presented individually for learning; `build` already depends on `check` and `assemble`. With the Application plugin, `assemble` is wired to distribution archives; `build` will create the distribution archives as well as run tests according to the lifecycle.

If you want to **only verify without generating ZIP/TAR**, use:

~~~bash
./gradlew check
~~~

If you only want one archive, use `distZip` or `distTar` individually.

### 10.3. How does `build` differ from `assemble`?

- `assemble` creates artifacts without running all verifications like `check` by default.
- `check` runs the relevant quality/verification tasks (in this project, JUnit tests).
- `build` depends on **both `assemble` and `check`**.
- Task execution order and caching are decided by Gradle, so log output order may vary across invocations.
- Do not run `assemble` and assume tests were executed. Run `build` or `check` to verify.

### 10.4. Distinguishing a JAR artifact from a distribution archive

After `jar`, the main file is:

~~~text
build/libs/greeting-cli-1.0.0.jar
~~~

This is an archive containing compiled main classes/resources of the project, but **typically does not contain the Apache Commons Lang JAR itself**. When running `java -jar` directly:

- You may encounter “no main manifest attribute” because the default Jar task does not declare a `Main-Class` manifest attribute.
- Even if a `Main-Class` manifest attribute is added, a runtime classpath for `commons-lang3` is still needed unless using a fat JAR / manifest `Class-Path` or equivalent packaging.
- The Application plugin solves distribution using `lib/` and launch scripts.

Therefore, the recommended deliverable in this lesson is the **distribution ZIP/TAR or `installDist` directory**, not copying a single JAR and running it bare.

---

## 11. Creating a Distribution with the Application Plugin

The Application plugin applies the Distribution plugin and creates the main distribution. Default contents:

~~~text
greeting-cli/
├── bin/
│   ├── greeting-cli
│   └── greeting-cli.bat
├── lib/
│   ├── greeting-cli-1.0.0.jar
│   └── commons-lang3-3.17.0.jar
└── README.txt
~~~

The layout above shows the **main components of the demo**; a Gradle runtime dependency graph may have more files if you expand dependencies. `README.txt` comes from `src/dist`, which will be created in section 12.

### 11.1. `startScripts`

~~~bash
./gradlew startScripts
~~~

Gradle generates launcher scripts (default path `build/scripts`) using `application.mainClass` and the application runtime classpath. The scripts for `installDist`/archives are generated by this task.

On Unix, `bin/greeting-cli` is a shell script. On Windows, `bin/greeting-cli.bat` is a batch script. The scripts know how to locate `lib` relative to the distribution directory; recipients do not have to type `java -cp` manually.

### 11.2. `installDist`: uncompressed installation

~~~bash
./gradlew installDist
~~~

Resulting directory:

~~~text
build/install/greeting-cli/
~~~

Run from the project root on Linux/macOS:

~~~bash
./build/install/greeting-cli/bin/greeting-cli Linh
~~~

Expected stdout:

~~~text
Xin chào, Linh!
~~~

Multiple words:

~~~bash
./build/install/greeting-cli/bin/greeting-cli "mai anh"
~~~

Stdout:

~~~text
Xin chào, Mai anh!
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat installDist
.\build\install\greeting-cli\bin\greeting-cli.bat Linh
~~~

Java stdout:

~~~text
Xin chào, Linh!
~~~

**Runtime note:** the scripts need to find a suitable Java on the host machine. `installDist` does not install JDK 17 for you. If Java 11 is used to run Java 17 class files, an `UnsupportedClassVersionError` may occur.

### 11.3. `distZip`: shareable package easy to transfer across machines

~~~bash
./gradlew distZip
~~~

Because `project.name = greeting-cli` and `version = 1.0.0`, the default ZIP is expected at:

~~~text
build/distributions/greeting-cli-1.0.0.zip
~~~

Inspect contents on Linux/macOS if `unzip` is available:

~~~bash
unzip -l build/distributions/greeting-cli-1.0.0.zip
~~~

Expected list:
- `greeting-cli-1.0.0/bin/greeting-cli`.
- `greeting-cli-1.0.0/bin/greeting-cli.bat`.
- `greeting-cli-1.0.0/lib/greeting-cli-1.0.0.jar`.
- `greeting-cli-1.0.0/lib/commons-lang3-3.17.0.jar`.
- `greeting-cli-1.0.0/README.txt` if the file in `src/dist` has been added.

Extract into an independent test directory to verify operation **without Gradle**:

~~~bash
mkdir -p extracted
unzip -q build/distributions/greeting-cli-1.0.0.zip -d extracted
./extracted/greeting-cli-1.0.0/bin/greeting-cli Linh
~~~

Stdout:

~~~text
Xin chào, Linh!
~~~

If the shell reports permission denied because extraction/mount mechanisms stripped the executable bit, check permissions and OS policy; do not assume the Java source is wrong. On Windows, use `greeting-cli.bat` in the extracted directory.

### 11.4. `distTar`: TAR package

~~~bash
./gradlew distTar
~~~

The task creates a TAR distribution in `build/distributions/`. **The TAR extension can vary depending on compression configuration**, so check the actual path with `ls build/distributions` or PowerShell `Get-ChildItem build\distributions`, then use the `tar` tool with the appropriate options (plain TAR differs from TAR.GZ).

Example with plain TAR:

~~~bash
tar -tf build/distributions/greeting-cli-1.0.0.tar
~~~

If you or a plugin configures TAR compression to produce `.tar.gz`/`.tgz`, use the matching file extension and `tar -tzf`. Do not claim every Gradle build always produces a single extension without checking the task configuration.

### 11.5. `assembleDist`: both ZIP and TAR

~~~bash
./gradlew assembleDist
~~~

A lifecycle task aggregating `distZip` and `distTar`. Useful when an organization wants to release both formats. If the system only accepts ZIP, use `distZip` to avoid producing unnecessary output.

### 11.6. Why must the distribution be verified **thoroughly**?

A `BUILD SUCCESSFUL` may only prove that Gradle tasks finished; you need to check:
1. The archive has Unix/Windows scripts.
2. `lib` contains the application JAR and all runtime dependencies.
3. The script invokes the right `mainClass`.
4. Installing/extracting in another directory still runs.
5. Running with default input and input with spaces works.
6. Usage documentation / Java runtime notes are present.
7. Filename, version, and contents meet release requirements.

**Do not just copy `build/libs/greeting-cli-1.0.0.jar` and omit `lib/commons-lang3-3.17.0.jar`:** with code using `StringUtils`, a Java runtime missing that dependency will fail.

---

## 12. Adding Usage Documentation to the Distribution

Create the file:

~~~text
src/dist/README.txt
~~~

Complete example content:

~~~text
Greeting CLI 1.0.0

Yeu cau:
- Java runtime 17 hoac cao hon.

Su dung Linux/macOS:
  ./bin/greeting-cli Linh
  ./bin/greeting-cli "mai anh"

Su dung Windows:
  bin\greeting-cli.bat Linh

Vi du ket qua:
  Xin chao, Linh!

Ghi chu:
- Chay tu thu muc goc cua distribution.
- Thu muc lib chua application JAR va runtime dependencies.
- Khong can Gradle tren may nhan distribution.
~~~

The guide file uses ASCII content so it opens easily on many terminals; the **Java program** still prints accented Vietnamese as shown in the examples. Once `src/dist/README.txt` exists, the Application/Distribution plugin includes it in the main distribution under default behavior.

Run:

~~~bash
./gradlew installDist distZip
~~~

Check:

~~~text
build/install/greeting-cli/README.txt
~~~

and use `unzip -l` to verify the ZIP also contains this file.

### 12.1. If you need to add config files

For example, placing `src/dist/config/application.properties`; the file will be placed under `config/` of the distribution (under default configuration). If the application needs to read that file, **the runtime path must be designed explicitly**; do not assume the current working directory of every process is always the distribution root.

A professional application usually separates:
- **Internal resources**: packaged onto the classpath inside the JAR via `src/main/resources`.
- **External deployment config**: placed in `src/dist/config` and overridable.
- **Secrets**: injected from runtime secrets/environment, **never** put into ZIP/TAR.
- **Writable logs/data**: placed in an external writable directory rather than modifying `lib`.

### 12.2. Configuring JVM options properly

The Application plugin provides `applicationDefaultJvmArgs`:

~~~groovy
application {
    mainClass = 'org.example.greeting.Main'
    applicationDefaultJvmArgs = ['-Dfile.encoding=UTF-8']
}
~~~

This is an **intentional replacement** for `application {}` in `build.gradle` if the learning environment needs to pin encoding. Gradle uses these default JVM args for `run` and generated start scripts. For production, verify Java/OS compatibility and handle encoding properly at I/O boundaries (e.g., `StandardCharsets.UTF_8`) instead of assuming a single system property fixes every terminal configuration.

---

## 13. Manual Java Compilation/Classpath Check Outside Gradle

To understand how Gradle manages the classpath automatically, try `javac` and `java`. Because `Greeter.java` imports **Commons Lang**, you cannot compile merely with `javac Greeter.java Main.java` without `-cp`; the library must be passed on the classpath.

First let Gradle prepare the runtime dependencies:

~~~bash
./gradlew installDist
~~~

### 13.1. Linux/macOS

~~~bash
mkdir -p manual-classes

javac -encoding UTF-8 \
  -cp build/install/greeting-cli/lib/commons-lang3-3.17.0.jar \
  -d manual-classes \
  src/main/java/org/example/greeting/Greeter.java \
  src/main/java/org/example/greeting/Main.java

java -cp "manual-classes:build/install/greeting-cli/lib/commons-lang3-3.17.0.jar" \
  org.example.greeting.Main Linh
~~~

Expected Java stdout:

~~~text
Xin chào, Linh!
~~~

`javac` compiles the two source files into `manual-classes/org/example/greeting/`; `java` finds the main classes and external JAR on the classpath. The separator between classpath entries on Unix-like systems is a colon `:`.

### 13.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac -encoding UTF-8 -cp "build\install\greeting-cli\lib\commons-lang3-3.17.0.jar" -d manual-classes src\main\java\org\example\greeting\Greeter.java src\main\java\org\example\greeting\Main.java
java -cp "manual-classes;build\install\greeting-cli\lib\commons-lang3-3.17.0.jar" org.example.greeting.Main Linh
~~~

Windows uses a **semicolon `;`** to separate classpath entries. Stdout is still:

~~~text
Xin chào, Linh!
~~~

This is a **Java check**; it does not test the Gradle `run`/`installDist` task graph or Gradle Build Cache. The JAR path here is based on the exact pinned dependency version in this lesson. If you change the version or archive configuration, inspect `build/install/greeting-cli/lib` and adjust accordingly.

### 13.3. Why should `java -cp` not be used as the primary distribution mechanism?

If an application has 10 dependencies, building the classpath manually becomes error-prone. The Application plugin generates startup scripts that know all runtime JARs and the distribution layout. The distribution lets recipients run:

~~~bash
./bin/greeting-cli Linh
~~~

instead of remembering a list of `lib/*.jar` files and OS classpath separators. That is the real value of `installDist`/`distZip`/`distTar`.

---

## 14. Checking Repeatability, Caching, and Incremental Correctness

### 14.1. Re-running without changing code

~~~bash
./gradlew build --info
./gradlew build --info
~~~

On the repeat run, Gradle may report `UP-TO-DATE` or `FROM-CACHE` depending on task/cache state. That is a valid optimization. There is no need to run `clean` to prove the program still works.

### 14.2. Intentionally changing source

In `Greeter.java`, temporarily change:

~~~java
return "Xin chào, " + StringUtils.capitalize(name) + "!";
~~~

to:

~~~java
return "Chào, " + StringUtils.capitalize(name) + "!";
~~~

Run:

~~~bash
./gradlew test --info
~~~

The tests expect `Xin chào` so they will fail, proving that the Java source change was detected by compilation/test tasks without needing to delete `build/`.

Restore the correct source, then:

~~~bash
./gradlew test
./gradlew distZip
~~~

Verify that the script from the new distribution prints the right output.

### 14.3. Distinguishing optimizations

| Mechanism | What does it do? | Deletes source/output? |
| --- | --- | --- |
| Task up-to-date checks | Skips running a task when inputs/outputs have not changed | No |
| Build Cache | Restores task outputs if the cache key matches | No |
| Configuration Cache | Reuses the configured task graph | No |
| Dependency cache | Reuses external JARs/metadata | No |
| `--rerun-tasks` | Forces task actions to re-run for investigation | Does not delete all of `build/` beforehand |
| `--no-build-cache` | Temporarily disables reading/writing task output cache | No |
| `clean` | Deletes the build directory managed by the clean task | Yes, within scope |
| `--refresh-dependencies` | Revalidates dependency resolution/metadata/artifacts | Does not force redownloading everything |

**Do not use `clean` or deleting `~/.gradle` as a default way to fix compiler/test errors.** If a task is `UP-TO-DATE` yet produces wrong output when inputs change, fix the input/output tracking.

### 14.4. Verifying the distribution after source changes

A release-like verification can include:
1. `./gradlew test` passes.
2. `./gradlew build` passes.
3. `./gradlew installDist` creates the appropriate updated directory.
4. Run the script outside Gradle and compare stdout.
5. Extract the ZIP into another directory and run the script.
6. Check that the dependency JAR is in `lib`.
7. Check archive name/version and the README file.
8. For trusted release environments, check checksums/provenance.

This catches packaging errors that pure Java unit tests cannot guarantee.

---

## 15. Reading Build Outputs and Verifying Artifacts

### 15.1. Exploring tasks in the project

~~~bash
./gradlew tasks
./gradlew tasks --all
./gradlew help --task installDist
./gradlew help --task distZip
~~~

`tasks --all` can be very long. Use `help --task ...` to understand a specific task instead of guessing task names from tutorials for other versions.

### 15.2. Viewing JAR contents

With the JDK's `jar` tool:

~~~bash
jar tf build/libs/greeting-cli-1.0.0.jar
~~~

The main JAR contains class names such as:

~~~text
org/example/greeting/Greeter.class
org/example/greeting/Main.class
~~~

The list also includes manifest/metadata. It **does not contain** JUnit test classes like `GreeterTest.class` because the test source set is not the main source set.

### 15.3. Viewing runtime libraries in installDist

~~~bash
ls build/install/greeting-cli/lib
~~~

Main names:

~~~text
greeting-cli-1.0.0.jar
commons-lang3-3.17.0.jar
~~~

These are the two main artifacts of the demo. With a different dependency graph, the list may have more JARs or variant artifacts. From this, it is clear that a **distribution is different from a JAR**.

### 15.4. Inspecting the ZIP rather than just checking file existence

~~~bash
unzip -l build/distributions/greeting-cli-1.0.0.zip
~~~

Check that `bin`, `lib`, and `README.txt` are present. If the archive only has a JAR and lacks scripts, the learner may be looking at `build/libs` by mistake instead of `build/distributions`, or ran the `jar` task instead of `distZip`.

### 15.5. Computing checksums

Linux with `sha256sum`:

~~~bash
sha256sum build/distributions/greeting-cli-1.0.0.zip
~~~

macOS can use:

~~~bash
shasum -a 256 build/distributions/greeting-cli-1.0.0.zip
~~~

PowerShell:

~~~powershell
Get-FileHash build\distributions\greeting-cli-1.0.0.zip -Algorithm SHA256
~~~

Checksums help compare archive bytes transferred through CI/file servers, **but do not by themselves prove a trusted source if an attacker can replace both the artifact and the checksum**. In a release pipeline, appropriate attestations/signatures/provenance must be used.

### 15.6. Does the distribution contain a JDK?

No. `installDist`/`distZip`/`distTar` from the Application plugin package application classes/dependencies/start scripts; they do not embed a Java runtime. On the receiving machine, check `java -version` and configure `JAVA_HOME`/`PATH`. If you want a native installer / JRE runtime image, other tools such as `jlink`/`jpackage` and dedicated build logic are needed; **do not attribute that capability to default `distZip`**.

---

## 16. Handling Arguments, Encoding, and Runtime Configuration

### 16.1. Trying command-line cases

~~~bash
./gradlew -q run
./gradlew -q run --args="Linh"
./gradlew -q run --args="linh"
./gradlew -q run --args="mai anh"
~~~

Java outputs:

~~~text
Xin chào, Gradle!
Xin chào, Linh!
Xin chào, Linh!
Xin chào, Mai anh!
~~~

**These are four lines from four independent invocations combined for illustration**, not stdout from a single command.

In the distribution:

~~~bash
./build/install/greeting-cli/bin/greeting-cli
./build/install/greeting-cli/bin/greeting-cli Linh
./build/install/greeting-cli/bin/greeting-cli "mai anh"
~~~

Do not use `--args` on the **start script**: `--args` is an option of Gradle `run`, whereas the script is a command-line launcher and accepts arguments directly.

### 16.2. Encoding relationships

- Java source contains Vietnamese diacritics → configure `options.encoding = 'UTF-8'` for JavaCompile.
- Code prints Unicode strings via `System.out`; how the terminal renders them depends on console encoding/platform.
- `System.out.println` appends a newline; newline characters on Windows and POSIX may differ when redirected to a file.
- When comparing text outputs in automated tests, prefer checking the string returned by `Greeter` rather than relying on environment console settings.
- A JAR artifact with valid bytecode whose terminal displays diacritics incorrectly does not necessarily have a bug in `Greeter`.

### 16.3. If you want to configure logging/runtime policy

You can supplement the Gradle Application plugin configuration such as:

~~~groovy
application {
    mainClass = 'org.example.greeting.Main'
    applicationDefaultJvmArgs = ['-Dfile.encoding=UTF-8']
}
~~~

This is a **replacement for the current application block**, not an additional conflicting `application` block. For larger applications, log levels/endpoints should be configured at runtime via arguments/config/env, not by hardcoding credentials into Gradle build scripts.

### 16.4. Distinguishing app arguments from Gradle arguments

~~~bash
./gradlew -q run --args="Linh"
~~~

`-q` is a Gradle logging flag; `run` is the task; `--args` passes text to the Java application.

~~~bash
./build/install/greeting-cli/bin/greeting-cli Linh
~~~

this is the **application's** script, so only the recipient's name is needed. It is no longer a shell plugin or the Gradle CLI.

---

## 17. CI Pipeline and Responsible Releasing

### 17.1. Minimal logical pipeline

A CI runner on a clean checkout with verified Wrapper/JDK can run:

~~~bash
./gradlew --version
./gradlew test
./gradlew build
./gradlew installDist
./build/install/greeting-cli/bin/greeting-cli Linh
~~~

On Windows, use `gradlew.bat` and `greeting-cli.bat`. The `build` command already includes `test` via `check`, so running `test` separately in a pipeline may simply be to have a clear stage/report, not a requirement for a valid build.

### 17.2. Which artifacts should CI archive?

With this single-project layout, inspect/collect:

~~~text
build/distributions/greeting-cli-1.0.0.zip
build/distributions/greeting-cli-1.0.0.tar
build/reports/tests/test/index.html
build/test-results/test/
~~~

The TAR extension should be read from actual output according to compression configuration. If publishing ZIP only, use ZIP. Do not manually put `build/.gradle` or JUnit test runtime libraries into the production package.

### 17.3. Release considerations differ from a developer build

- Developer builds can use Configuration Cache, Build Cache, and incremental compilation for speed.
- Trusted CI must verify dependencies/Wrapper/plugins are pinned/verified, tests pass, source is reviewed, and artifacts are accurate.
- Generate release artifacts in a **fresh, isolated, trusted** environment per supply-chain policy, rather than relying on cached binaries of unclear origin.
- Running `clean` in an old workspace **does not by itself prove** a trusted clean build because tasks can still be `FROM-CACHE` if Build Cache is enabled.
- When a true compiler rebuild is required, use a fresh trusted runner and `--no-build-cache` per policy; do not skip tests to rush a release.
- Pin `distributionSha256Sum` and verify the Wrapper JAR to reduce the risk of a tampered toolchain distribution.
- Do not commit repository credentials/signing keys to `build.gradle` or `gradle.properties` in VCS.

### 17.4. Version is not decorative text

~~~groovy
version = '1.0.0'
~~~

affects artifact names such as `greeting-cli-1.0.0.jar`/`greeting-cli-1.0.0.zip`. When releasing, the team should choose versions by convention, attach git tags/changelogs, and ensure artifacts come from the exact source commit. If `version` is omitted, Gradle defaults can produce filenames containing `unspecified`, making the release hard to identify.

---

## 18. Typical Pitfalls in the “Init → Distribution” Practice

| Error or misconception | Cause | How to handle |
| --- | --- | --- |
| `gradle: command not found` during init | No Gradle bootstrap distribution installed | Install a trusted Gradle or use valid IDE bootstrap |
| `./gradlew: No such file` before init | Wrapper has not been created yet | Run `gradle init` first |
| `gradlew permission denied` on Unix | Missing executable bit | Check permissions on the trusted generated script; do not replace Wrapper JAR |
| Init creates `app/build.gradle` instead of root | Split-project template | Use `--no-split-project` or switch commands consistently to `:app:*` |
| `Unknown command-line option '--no-split-project'` | Older Gradle init version | Check `gradle --version` and versioned docs |
| Using `build.gradle.kts` but copying Groovy DSL | Wrong DSL chosen | Init with `--dsl groovy` or rewrite properly in Kotlin DSL |
| `UnknownPluginException` | Plugin declaration/repository/Gradle version | Check plugin ID, Wrapper/metadata |
| `Cannot resolve commons-lang3` | Repository/network/GAV | Check `mavenCentral()`, internet, TLS/proxy, dependency graph |
| `cannot find symbol StringUtils` | Dependency not on compileClasspath | Declare `implementation`, check import/casing |
| `Could not find method implementation` | Missing Java/Application plugin | Check `plugins { id 'application' }` |
| `Main class ... not found` | Package/class/mainClass mismatch | Check fully qualified mainClass and source |
| `NoClassDefFoundError: StringUtils` | Running raw JAR without runtime library | Use distribution start script or proper classpath |
| `no main manifest attribute` from `java -jar` | Default plain Jar lacks main manifest | Use Application distribution; do not treat this as a fat JAR |
| `UnsupportedClassVersionError` | Java runtime lower than Java 17 | Provide a compatible Java 17+ runtime |
| `No matching toolchains found` | JDK 17 not installed/detected | Install toolchain or configure resolver per docs |
| `Test class not found` | Wrong source path/package/filter | Check `src/test/java` and `--tests` |
| `No tests found` | Forgot Jupiter engine/`useJUnitPlatform` or source | Declare dependencies, `useJUnitPlatform()` |
| `Test runtime launcher missing` | Missing JUnit Platform Launcher | Declare appropriate `testRuntimeOnly` |
| `test` FAILs when greeting is intentionally changed | Assertion differs from business logic | Restore source or update requirement/test legitimately |
| ZIP lacks Commons Lang | Wrong build dependency or archive customization | Check `implementation` and `distZip` |
| Only `jar` found, no scripts | Wrong task run or missing Application plugin | `installDist`/`distZip` and `application.mainClass` |
| ZIP has scripts but won't run | Java runtime/permissions/classpath | Check JDK, launcher, distribution layout |
| App works with `run` but installed version fails | Runtime dependency not packaged, relative path bug | Run `installDist` in a fresh environment |
| `--args` on shell script fails | Confusing Gradle `run` option | Pass args directly to the start script |
| JAR name is `unspecified` | Project `version` not set | Pin `version = '1.0.0'` |
| Archive filename differs from guide | Different project name/version or compression | Check `settings.gradle`, `build.gradle`, actual output |
| Only builds after `clean` | Task input/output bugs or stale artifact | Investigate incremental contract, don't clean every time |
| Offline fails downloading JUnit | Dependencies not yet cached | Resolve online first; do not delete `~/.gradle` |
| IDE shows red but Gradle CLI passes | Different Gradle JVM/IDE SDK/model sync | Use Wrapper, sync Gradle model, check JDK |
| Windows script reports file lock | IDE/process/antivirus holding JAR | Identify the process, do not delete all caches |
| ZIP lacks README | `src/dist/README.txt` not created or wrong custom distribution | Create exact source path, re-run distZip |

### 18.1. Low-impact troubleshooting command set

~~~bash
./gradlew --version
./gradlew tasks --all
./gradlew help --task run
./gradlew dependencies --configuration runtimeClasspath
./gradlew test --stacktrace --info
./gradlew distZip --info
~~~

If a package/service is missing from the classpath, fix `implementation`/repositories. If an artifact is broken even though source is right, inspect `--info` cache/up-to-date logic. Do not delete `~/.gradle` or run `--refresh-dependencies` on every invocation.

### 18.2. JUnit errors: do not confuse unit test reports with console output

When `test` fails:
1. Open `build/reports/tests/test/index.html`.
2. Locate the method, expected vs actual.
3. Read the Java stacktrace.
4. Determine whether it is source behavior, fixture, or dependency/test engine.
5. Fix the appropriate code/test per requirements.
6. Re-run the method with `--tests` first, then run the full `test` and `build`.
7. Do not use `-x test` for a release to hide failures.

### 18.3. Distribution errors: inspect from inside out

When the ZIP exists but fails to run:

1. `jar tf build/libs/greeting-cli-1.0.0.jar`: are `Main.class`/`Greeter.class` present?
2. `unzip -l build/distributions/greeting-cli-1.0.0.zip`: are `bin/` and `lib/` present?
3. Is `commons-lang3-3.17.0.jar` present?
4. Does `build/install/greeting-cli/bin/greeting-cli Linh` run on the build machine?
5. Does running from a freshly extracted directory behave differently?
6. Which Java runtime version is the start script picking up?
7. Does any code depend on the current working directory without configuration?
8. Does rebuilding use the exact right code/inputs?
9. If cross-platform is required, test both Unix and Windows scripts on their respective OSes.

---

## 19. Self-Practice Exercises with Answers

### Exercise 1 — Why is a pre-installed Gradle needed at the `init` step?

**Answer:** An empty directory does not have a Gradle Wrapper yet. Bootstrap Gradle runs `init` to generate build files and the Wrapper. Afterwards, use `./gradlew` consistently.

### Exercise 2 — Why choose `--type java-application` instead of `java-library`?

**Answer:** An application needs `mainClass`, `run`, and distribution start scripts; the Application plugin supports them. The Java Library plugin targets library modules.

### Exercise 3 — Why is `--no-split-project` needed?

**Answer:** This lesson uses a single-project root `build.gradle` and task paths `:run`/`:test`. If init generates an `app` subproject, the structure/task names change, making it easy to run the wrong thing.

### Exercise 4 — What must `mainClass` equal in the demo?

**Answer:** `org.example.greeting.Main` because the Java source declares `package org.example.greeting` and the public main method is in class `Main`.

### Exercise 5 — How does `implementation` differ from `testImplementation`?

**Answer:** `implementation` for Commons Lang serves main compile/runtime and the distribution. JUnit in `testImplementation` serves tests, not production runtime dependencies.

### Exercise 6 — Why declare `testRuntimeOnly`?

**Answer:** JUnit Platform Launcher is needed when Gradle runs JUnit Jupiter tests; starting with Gradle 9, do not rely on internal test dependencies previously leaked from Gradle.

### Exercise 7 — What does `./gradlew -q run --args="linh"` print?

**Answer:**

~~~text
Xin chào, Linh!
~~~

`StringUtils.capitalize` capitalizes the first letter.

### Exercise 8 — Why does “mai anh” not become “Mai Anh”?

**Answer:** `StringUtils.capitalize` only capitalizes the first character of the **entire string**. Hence the result is `Mai anh`, not per-word title case.

### Exercise 9 — When running `./gradlew test`, how many test methods from this lesson's file run?

**Answer:** 6, provided the sample tests generated by `init` were removed and JUnit Platform is configured properly.

### Exercise 10 — What is the difference between `assemble` and `build`?

**Answer:** `assemble` creates artifacts; `build` includes `assemble` and `check`, thereby running unit tests in the lifecycle.

### Exercise 11 — Is `jar` enough to deliver the program to end users?

**Answer:** Not necessarily. The default JAR does not bundle Commons Lang itself and may lack a Main-Class manifest attribute. The distribution contains start scripts and runtime dependencies.

### Exercise 12 — What does `installDist` produce?

**Answer:** The directory `build/install/greeting-cli` with `bin/`, `lib/`, and documentation from `src/dist` if present; it can be run without Gradle on the target machine.

### Exercise 13 — How does `distZip` differ from `distTar`?

**Answer:** Both package the main distribution, differing in archive format ZIP vs TAR. `assembleDist` creates both.

### Exercise 14 — Does the ZIP recipient need Gradle?

**Answer:** No; use the start script. They still need a compatible Java runtime (Java 17+ for the demo), unless the organization builds a custom runtime image/installer.

### Exercise 15 — Why might `java -jar build/libs/...jar` fail?

**Answer:** A plain Gradle JAR is not an executable fat JAR by default; it lacks the Main-Class manifest attribute or runtime dependencies. Use the application distribution.

### Exercise 16 — If changing source makes a test fail, should you run clean?

**Answer:** Not by default. The test failed because expected/actual behavior differed, not because of stale artifacts. Fix the code or test per requirements.

### Exercise 17 — Where does `src/dist/README.txt` go?

**Answer:** To the root of the application distribution when running `installDist`/`distZip` under Application plugin defaults.

### Exercise 18 — Should a team run `gradle run` or `./gradlew run`?

**Answer:** Prefer `./gradlew run` so everyone uses the Gradle distribution pinned in the repository.

### Exercise 19 — How do you run a single JUnit method?

**Answer:** Use `./gradlew test --tests "org.example.greeting.GreeterTest.greetsKnownName"`.

### Exercise 20 — When the ZIP has `lib` but the CLI fails with a Java version error?

**Answer:** Check the Java runtime on the receiving machine. The application distribution does not bundle a JDK; compiled Java 17 class files will not run on Java 11.

### Exercise 21 — Does `--no-build-cache` need to be run every time?

**Answer:** No. Gradle Build Cache is a valid optimization for developer builds; disable it deliberately when checking correctness or per release policy.

### Exercise 22 — Why inspect the archive after a successful build?

**Answer:** Build success does not replace full verification of scripts, JARs, dependencies, README, and smoke testing from an extracted directory. Packaging can be broken by custom config even when unit tests pass.

### Exercise 23 — Should `gradle init --overwrite` be used in a real repo?

**Answer:** Not by default. Use a new directory with `--into` and back up data; only overwrite when you truly intend to replace inspected files.

### Exercise 24 — Why does manual `javac` need the `commons-lang3` JAR?

**Answer:** `Greeter.java` imports `StringUtils` from outside the JDK. Gradle `implementation` adds it to the compile/runtime classpath automatically, whereas manual `javac` needs explicit `-cp`.

### Exercise 25 — When should you release?

**Answer:** When tests/build pass, a distribution from a trusted source/toolchain passes smoke tests, artifact name/version are correct, dependency/licensing/security reviews are valid, and checksums/provenance and release policies are satisfied.

---

## 20. Practice Completion Checklist

1. Chose a new directory without overwriting important files?
2. Checked JDK 17 and the Gradle bootstrap distribution?
3. Used `gradle init --type java-application`?
4. Selected `--dsl groovy`?
5. Selected `--test-framework junit-jupiter`?
6. Selected `--no-split-project` appropriate for the version?
7. Chose package `org.example.greeting` and project name `greeting-cli`?
8. Specified `--java-version 17`?
9. Have `gradlew`, `gradlew.bat`, Wrapper JAR, and properties?
10. Ran `./gradlew --version` successfully?
11. Replaced sample build/source files in a controlled way?
12. `settings.gradle` has `rootProject.name = 'greeting-cli'`?
13. `build.gradle` applies the `application` plugin?
14. Pinned `group` and `version`?
15. Have `mavenCentral()` and proper `implementation` for Commons Lang?
16. Java toolchain is 17 and Java source encoding is UTF-8?
17. `application.mainClass` matches the fully qualified main class?
18. `Greeter.java` and `Main.java` have the right package/path?
19. `GreeterTest.java` has 6 JUnit Jupiter tests?
20. JUnit dependencies and `useJUnitPlatform()` are declared properly?
21. `./gradlew test` passes?
22. Opened the HTML test report or XML if needed?
23. `./gradlew -q run` prints `Xin chào, Gradle!`?
24. `run --args="Linh"` prints `Xin chào, Linh!`?
25. Input `mai anh` produces `Xin chào, Mai anh!`?
26. `./gradlew build` passes, creating JAR and distribution artifacts?
27. Distinguished `check`, `assemble`, and `build`?
28. Verified the JAR contains `Main.class`/`Greeter.class`?
29. Created `src/dist/README.txt`?
30. `installDist` produces proper `bin/`/`lib/`?
31. `lib` contains `commons-lang3-3.17.0.jar`?
32. Unix/Windows start script runs on the appropriate OS?
33. `distZip` and `distTar` create archives in `build/distributions`?
34. Extracted the ZIP to a new directory and smoke tested?
35. Checked for Java 17+ runtime on the target machine?
36. Avoided confusing a plain JAR with a fat JAR?
37. Practiced manual `javac`/`java -cp` with an external library?
38. When source changes, Gradle detects changes automatically without `clean`?
39. Verified Wrapper/checksums and dependency trust when putting into CI?
40. If preparing a release, ensured a trusted clean environment, checksums, and version/release policy?

## 21. Official Documentation and Further Reference

These references were checked against **Gradle 9.9.0**. For a project using a different Wrapper version, replace `current` with the specific version to avoid applying mismatched options/APIs.

- [Gradle Build Init Plugin — 9.9.0](https://docs.gradle.org/9.9.0/userguide/build_init_plugin.html): `init`, `java-application`, `--dsl`, `--test-framework`, `--no-split-project`, `--java-version`, `--into`.
- [Gradle Application Plugin](https://docs.gradle.org/9.9.0/userguide/application_plugin.html): `application.mainClass`, `run`, `--args`, `startScripts`, `installDist`, `distZip`, and `distTar`.
- [Gradle Distribution Plugin](https://docs.gradle.org/9.9.0/userguide/distribution_plugin.html): archives, `src/dist`, `assembleDist`, and output directories.
- [Gradle Java Plugin](https://docs.gradle.org/9.9.0/userguide/java_plugin.html): source sets, JavaCompile, `jar`, `assemble`, `check`, and `build`.
- [Gradle Java Testing](https://docs.gradle.org/9.9.0/userguide/java_testing.html): JUnit Jupiter/Platform, test filters, HTML/XML reports, and test runtime.
- [Gradle Java Toolchains](https://docs.gradle.org/9.9.0/userguide/toolchains.html): Java 17 toolchain, Gradle JVM, and compiler runtime.
- [Gradle Gradle Wrapper](https://docs.gradle.org/9.9.0/userguide/gradle_wrapper.html): `gradlew`, version pinning, and `distributionSha256Sum`.
- [Gradle Command-Line Interface](https://docs.gradle.org/9.9.0/userguide/command_line_interface.html): `--info`, `--stacktrace`, `--tests`, and task names.
- [Gradle Dependency Management Basics](https://docs.gradle.org/9.9.0/userguide/declaring_dependencies_basics.html): `implementation`, `testImplementation`, `testRuntimeOnly`.
- [Gradle Build Cache](https://docs.gradle.org/9.9.0/userguide/build_cache.html): up-to-date/Build Cache vs test correctness.
- [Gradle Security Best Practices](https://docs.gradle.org/9.9.0/userguide/best_practices_security.html): Wrapper integrity, dependency trust, and build artifacts.
- [Gradle Compatibility Matrix](https://docs.gradle.org/9.9.0/userguide/compatibility.html): Gradle/JVM/toolchain supported versions.

**Summary:** a distribution-ready Java application requires more than `Main.java`. `gradle init` standardizes the starting point; the Wrapper pins the build tool; the Application plugin runs the program and packages it; JUnit Jupiter protects behavior; `build`/`check` verify; `installDist`/`distZip`/`distTar` deliver the program along with dependencies and launch scripts to other machines. Once you verify that the **extracted distribution runs without Gradle**, you have completed the full **init → code → compile → test → run → distribute** workflow.
