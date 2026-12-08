# Writing Source Code and Tests Following Maven's Structure

## 1. Goal: Turning a Folder of Java Code into a Buildable, Verifiable Project

When writing a small Java program, you can place all `.java` files side by side and invoke `javac` manually. However, as a project grows, you need to separate application code, test code, resources, and external libraries; at the same time, every team member needs to run the exact same build process. **Maven** solves this with two core conventions:

1. **Standard directory layout**: Maven knows where to find main sources, test sources, and resources.
2. **`pom.xml`**: describes project identity, Java version, dependencies, and build plugins.

In this lesson, you will create a `jar` Maven project using **Java 17**, write a greeting service class, call it from `main`, test it with **JUnit Jupiter 5**, run Maven commands, read the results, and understand which files go into the JAR.

Workflow to grasp:

```text
Write pom.xml and source code in src/main/java
                |
                v
       mvn compile  --> target/classes
                |
                v
Write tests in src/test/java
                |
                v
       mvn test     --> target/test-classes + surefire-reports
                |
                v
       mvn package  --> target/hello-maven-1.0.0-SNAPSHOT.jar
```

These are milestones in the build lifecycle, not operations you always have to invoke one by one. For instance, `mvn package` normally runs compilation and testing before creating the JAR.

## 2. Environment Setup and Understanding Project Structure

You need **JDK 17 or newer** and Maven callable from the terminal. Check:

```bash
java -version
javac -version
mvn -version
```

`mvn -version` should show that Maven is using an appropriate JDK. If the terminal uses an older JDK, fix `JAVA_HOME` and `PATH` before building. The first Maven run may require Internet access to download plugins and libraries into the local repository (usually `~/.m2/repository`).

Create the `hello-maven` project directory and files according to this layout, using an IDE or file manager:

```text
hello-maven/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── dev/
    │           └── study/
    │               └── maven/
    │                   ├── WelcomeService.java
    │                   └── App.java
    └── test/
        └── java/
            └── dev/
                └── study/
                    └── maven/
                        └── WelcomeServiceTest.java
```

Meaning of each location:

| Path | What does it contain? | How does Maven process it? |
| --- | --- | --- |
| `pom.xml` | Name, version, dependencies, and plugins | Maven reads it to determine how to build |
| `src/main/java` | Application/library Java code | Compiled in the `compile` phase |
| `src/main/resources` | Application resources (if any): `.properties`, text, configs | Copied to `target/classes`; normally packaged with the artifact |
| `src/test/java` | Java test code | Compiled in `test-compile`, run by the test runner in `test` |
| `src/test/resources` | Data or configuration dedicated to tests | Copied to `target/test-classes`; not packaged into the main JAR by default |
| `target/` | Generated files: classes, test reports, JAR | Created by Maven during build; normally not committed to Git |

The two `resources` directories **do not have to exist** if your exercise does not use resources yet. The path `dev/study/maven` matches the `package dev.study.maven;` declaration at the top of each Java file in the example. Java package names and `groupId` are two different concepts, though keeping them consistent makes the project easier to follow.

**Important principle:** keep test code in `src/test/java`. That allows Maven to put JUnit on the test classpath without adding testing libraries to the application's regular runtime dependencies.

## 3. Declaring a Minimal `pom.xml` That Can Run Tests

Create `hello-maven/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.study</groupId>
    <artifactId>hello-maven</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Reading each element by its practical effect:

- `groupId:artifactId:version` are the **Maven coordinates** of the artifact, here `dev.study:hello-maven:1.0.0-SNAPSHOT`. `SNAPSHOT` denotes a version under active development.
- `<packaging>jar</packaging>` specifies that the main artifact is a JAR; with this configuration, the default name is `hello-maven-1.0.0-SNAPSHOT.jar`.
- `maven.compiler.release=17` tells the Compiler Plugin to compile targeting Java 17 language/APIs (must run with a JDK that supports this release).
- `project.build.sourceEncoding=UTF-8` sets source file encoding, important when Java strings contain Vietnamese characters.
- The `org.junit.jupiter:junit-jupiter` dependency provides the JUnit Jupiter API and test engine. `scope=test` makes it available when compiling/running tests without turning JUnit into a runtime dependency of the application.
- `maven-compiler-plugin` handles compilation; `maven-surefire-plugin` discovers and runs unit tests in the `test` phase. Pinning plugin versions keeps builds more consistent across environments.

**Distinction:** `<dependencies>` are libraries used by application/test code; `<build><plugins>` are Maven tools executed during the build. Declaring JUnit alone without writing `@Test` code will not cause Maven to generate tests automatically.

## 4. Writing Main Source Code in `src/main/java`

Create `src/main/java/dev/study/maven/WelcomeService.java`:

```java
package dev.study.maven;

public final class WelcomeService {
    public String messageFor(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không được để trống");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

This class has one specific responsibility: creating a greeting message. `name.isBlank()` checks for whitespace-only strings; `name.strip()` trims leading and trailing whitespace. Both are available in Java 17. The condition `name == null || name.isBlank()` is safe because the `||` operator does not evaluate the right-hand side when `name` is `null`.

Create `src/main/java/dev/study/maven/App.java`:

```java
package dev.study.maven;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Maven" : args[0];
        WelcomeService service = new WelcomeService();
        System.out.println(service.messageFor(name));
    }
}
```

`App` is the program entry point, while the greeting logic resides in `WelcomeService`. Separating logic into an independent class lets tests verify behavior without starting the whole application or capturing `System.out`.

From the `hello-maven` root directory, run:

```bash
mvn compile
java -cp target/classes dev.study.maven.App
java -cp target/classes dev.study.maven.App Lan
```

The two `java` commands print, respectively:

```text
Xin chào, Maven!
```

```text
Xin chào, Lan!
```

`mvn compile` generates `target/classes/dev/study/maven/WelcomeService.class` and `App.class`. The `-cp target/classes` argument tells Java where to find compiled classes; `dev.study.maven.App` is the **fully qualified class name**, consisting of `package` and class name. `compile` does not compile or run code in `src/test/java`.

If Vietnamese diacritics do not display properly in a Windows terminal, check your terminal's character encoding settings; that is distinct from a compilation error or an incorrect string value in Java.

## 5. Writing Tests in `src/test/java` with JUnit 5

Create `src/test/java/dev/study/maven/WelcomeServiceTest.java`:

```java
package dev.study.maven;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class WelcomeServiceTest {
    private final WelcomeService service = new WelcomeService();

    @Test
    void trimsSpacesBeforeGreeting() {
        assertEquals("Xin chào, Lan!", service.messageFor("  Lan  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> service.messageFor("   "));
    }

    @Test
    void rejectsNullName() {
        assertThrows(IllegalArgumentException.class,
                () -> service.messageFor(null));
    }
}
```

This is a **standalone, runnable** test class for the declared `pom.xml`:

- `@Test` marks a test method.
- `assertEquals(expected, actual)` compares the **expected result** against the actual value.
- `assertThrows(IllegalArgumentException.class, action)` verifies that the action throws the specified exception type; if it does not throw, the test fails.
- Tests both the normal case (`"  Lan  "`) and edge cases (`null`, blank string), because testing only one valid input is not enough.
- You do not write `public static void main` in tests. JUnit/Surefire discovers and executes methods annotated with `@Test`.

The name `WelcomeServiceTest` follows Surefire's default test discovery pattern (`*Test`). Arbitrary names like `WelcomeServiceCheck` may not be picked up unless you change the test discovery configuration. The `.java` filenames and `package` declarations in the example must match the directory tree.

Run from the directory containing `pom.xml`:

```bash
mvn clean test
```

Maven will clean `target`, compile main code, compile test code, and then run **3 tests**. When all assertions pass, the log reports all three passing and ends with `BUILD SUCCESS` (other lines depend on the environment). Reports are typically written to `target/surefire-reports/`, such as `dev.study.maven.WelcomeServiceTest.txt` and the corresponding XML file.

To run only this class when a project has many tests:

```bash
mvn -Dtest=WelcomeServiceTest test
```

Passing `-Dtest` is a Surefire-specific filter. It does not turn code in `src/test/java` into application code and does not alter the main JAR.

## 6. How Does Maven Connect Main Source Code and Tests?

When you run `mvn test`, Maven steps through the main phases of the **default lifecycle** in order:

```text
process-resources
      |
    compile                (src/main/java -> target/classes)
      |
process-test-resources
      |
  test-compile             (src/test/java -> target/test-classes)
      |
     test                  (Surefire runs tests)
```

The resource processing steps are where Maven copies resources if they exist. During test compilation, tests can reference main classes already located in `target/classes`. During test execution, the classpath includes main classes, test classes, and libraries of the appropriate scopes (including `test`-scoped dependencies like JUnit).

This one-way dependency has important implications:

- **Main code must not depend back on test code.** If you import `org.junit.jupiter.api.Test` inside `src/main/java`, `scope=test` keeps JUnit off the main compile classpath and will cause a compile error.
- **Tests are compiled separately.** `mvn compile` can succeed even if tests contain syntax errors; only `mvn test` catches errors at the `test-compile` phase.
- **Failing tests fail the build.** When Surefire reports failures, subsequent phases like `package` in the same normal run do not proceed.
- **Tests are not included in the main JAR.** `src/test/java` and JUnit exist to protect product quality, not as functional code to distribute.

Distinguish **compiling tests** from **running tests**: before running, Java test code must also be compiled to bytecode. Import, type, or syntax errors in tests can halt the build at `test-compile` before JUnit even executes.

## 7. Packaging and Running the Program from the JAR

Run:

```bash
mvn clean package
```

In a `jar` project like this example, the command cleans old outputs, compiles main code, compiles and runs unit tests, and then generates:

```text
target/hello-maven-1.0.0-SNAPSHOT.jar
```

Use the JDK's `jar` tool to inspect its contents:

```bash
jar tf target/hello-maven-1.0.0-SNAPSHOT.jar
```

The listing should include `dev/study/maven/App.class` and `dev/study/maven/WelcomeService.class`. `WelcomeServiceTest.class` is normally **absent** from the main JAR because that class lives under `src/test/java`.

Run the application directly from the JAR:

```bash
java -cp target/hello-maven-1.0.0-SNAPSHOT.jar dev.study.maven.App Hoa
```

Output:

```text
Xin chào, Hoa!
```

`java -cp ... dev.study.maven.App` explicitly specifies the main class. **Do not assume `java -jar` works out of the box** for the POM above: a plain JAR does not yet have a `Main-Class` attribute in its manifest. If you want to run via `java -jar`, you must configure the manifest for the main class and handle the classpath or packaging for any external runtime libraries if present.

If you run `mvn package` without `clean`, stale files in `target` may remain from a previous failed build. When comparing outputs against a specific build, use `mvn clean package` and only trust the artifact when the command returns success.

## 8. Main Resources and Test Resources as Projects Grow

Java code is not the only thing Maven manages. Suppose you add two files:

```text
src/main/resources/banner.txt
src/test/resources/input-name.txt
```

Illustrative contents:

```text
# src/main/resources/banner.txt
Chào mừng đến với ứng dụng
```

```text
# src/test/resources/input-name.txt
Lan
```

Maven copies application resources to `target/classes/banner.txt` and test resources to `target/test-classes/input-name.txt`. Code can load them from the **classpath** via `getResourceAsStream("/banner.txt")` or `getResourceAsStream("/input-name.txt")` at the appropriate time. Test resource files are normally excluded from the main JAR; main resource files are normally included in the main JAR.

The following test method example is **a snippet added inside the `WelcomeServiceTest` class**, not a standalone program. To use it, add imports for `java.io.InputStream`, `java.nio.charset.StandardCharsets`, and `assertNotNull`:

```java
@Test
void readsTestResourceFromClasspath() throws Exception {
    try (InputStream stream = WelcomeServiceTest.class
            .getResourceAsStream("/input-name.txt")) {
        assertNotNull(stream);
        String name = new String(stream.readAllBytes(),
                java.nio.charset.StandardCharsets.UTF_8).strip();
        assertEquals("Xin chào, Lan!", service.messageFor(name));
    }
}
```

This method runs once `src/test/resources/input-name.txt` exists as described and is placed in the test class from section 5. Reading from the classpath makes the example far less dependent on the working directory of an IDE or terminal. If the resource does not exist, `getResourceAsStream` returns `null`, and `assertNotNull` fails the test with a clear reason.

## 9. A Controlled Write-and-Test Loop

A useful practice loop:

1. **Express the requirement as a test.** For example, a name with leading/trailing spaces must still produce the right greeting; write that with `assertEquals`.
2. **Run `mvn test`.** If the logic does not exist yet, there will be a compile error or test failure. Read the message instead of ignoring it.
3. **Write just enough code to pass the test.** Update `WelcomeService`, then rerun `mvn test`.
4. **Refactor code while preserving behavior.** Use clear names, separate responsibilities, and run tests again.
5. **Run `mvn clean package`** when you need to confirm packaging as well and obtain a fresh JAR.

You can try an intentional failure: temporarily change the expectation in `trimsSpacesBeforeGreeting` to `"Xin chào, Mai!"`, while still passing `"  Lan  "`. When running `mvn test`, JUnit reports an expected/actual mismatch and Maven ends with `BUILD FAILURE`. Restore the expectation to `"Xin chào, Lan!"` and rerun; the tests should turn green. This confirms that the test actually catches regressions.

Do not rely on a single unit test to claim the whole application is correct: unit tests focus on the contract of small units. Behavior involving databases, networking, the file system, or multiple collaborating components must also be tested at the appropriate level.

## 10. Common Errors and Self-Diagnosis

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `mvn: command not found` or `mvn` not recognized | Maven is not installed or not on `PATH` | Check installation, open a new terminal, run `mvn -version` |
| `release version 17 not supported` | Maven is running with an older JDK | Check `mvn -version`, `JAVA_HOME`, and IDE JDK settings |
| `package dev.study.maven does not exist` or class not found | Wrong `package`, import, path, or source root | Verify package/class names and file location under `src/main/java` |
| `package org.junit.jupiter.api does not exist` | JUnit is not on test classpath, dependency misconfigured, or test placed in `src/main/java` | Check `pom.xml`, `scope=test`, and `src/test/java` |
| Maven succeeds but runs zero tests | Class name does not match Surefire pattern, missing `@Test`, wrong JUnit plugin/config | Name `*Test.java`, use `org.junit.jupiter.api.Test`, check Surefire version |
| `Tests run: 3, Failures: 1` | Actual result differs from expectation | Open `target/surefire-reports`, read the test name and expected/actual |
| `ClassNotFoundException` when invoking `java` | Wrong classpath or fully qualified class name, not compiled yet | Run `mvn compile`, check `target/classes` and the `-cp` flag |
| `no main manifest attribute` when invoking `java -jar` | JAR does not declare `Main-Class` | Run with `java -cp ... dev.study.maven.App` or configure the manifest |
| Cannot download JUnit/plugins | Network, proxy, repository, or local cache issue | Inspect logs, Maven `settings.xml`, and repository reachability |
| Tests pass in IDE but fail in Maven | IDE and CLI use different JDKs, settings, or working directories | Compare JDKs and run `mvn clean test` in the directory with `pom.xml` |

**Do not "fix" failing tests by disabling tests.** `-DskipTests` usually skips executing tests while still compiling them; `-Dmaven.test.skip=true` can skip both compiling and running tests. They can be useful in special situations, but a build produced with skipped tests must not be considered verified. When running tests in CI, let Maven execute tests and stop the pipeline if tests fail.

## 11. Self-Check Practice Exercises

Complete the following by directly modifying the project in this lesson:

1. Add a test for `messageFor(" Minh ")` and predict the returned string. When executed, the correct result is `"Xin chào, Minh!"`.
2. Add a test for an empty string `""` using `assertThrows`. Note that it must be rejected just like a whitespace-only string.
3. Run `mvn compile`, inspect `target/classes`, and then run `mvn test`; explain why only the second command proves that the tests passed.
4. Run `mvn clean package`, inspect the JAR, and run `App` from the JAR via classpath; compare with running from `target/classes`.
5. Change one expected value to make a test fail, read the Surefire report, and then fix it back; confirm `mvn clean package` only succeeds after the test is restored.

You have mastered Maven's structure when you can look at any file and identify whether it belongs to **main code**, **test code**, **resources**, or **build output**, while knowing which command compiles, which runs tests, and when you can trust that a new JAR was built from tested code.

## 12. References

- [Maven — Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html)
- [Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
