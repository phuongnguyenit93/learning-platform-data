# Running JUnit Platform and JUnit Jupiter with the `junitlauncher` Task in Apache Ant

JUnit 5 organizes Java test execution on the JUnit Platform. The JUnit Platform provides the mechanism for discovering and executing tests; JUnit Jupiter provides the familiar test model with annotations such as `@Test`, `@BeforeEach`, `@ParameterizedTest`, and `@DisplayName`. Apache Ant integrates with this platform via the `junitlauncher` task.

`junitlauncher` takes a test classpath, selects test classes or a specific class, invokes the JUnit Platform Launcher, and can write result reports. This task does not compile Java sources and does not automatically copy resources; those steps are still organized using `javac` and `copy` in separate targets.

## 1. Distinguishing JUnit Platform and JUnit Jupiter

JUnit 5 is not a single JAR. It consists of several components with different responsibilities:

| Component | Role |
|---|---|
| JUnit Platform | Foundation for IDEs, build tools, and launchers to discover/run tests |
| JUnit Platform Launcher | API that orchestrates discovery and execution of test engines |
| JUnit Jupiter API | Annotations and assertion API used by test source code |
| JUnit Jupiter Engine | Engine that executes tests written in the Jupiter model |
| JUnit Platform Test Engine | Common interface for engines to integrate with the Platform |

When writing tests with JUnit Jupiter, sources need the JUnit Jupiter API at compile time; at runtime, JUnit Platform needs the launcher and Jupiter Engine to find and execute those tests. If only the API is present without the engine, tests may compile but there will be no matching engine to execute them.

`junitlauncher` is the Ant task that connects to the JUnit Platform. It differs from the legacy `junit` task traditionally used with JUnit 3/4. To run JUnit 4 tests via JUnit Platform, a project needs to add the JUnit Vintage Engine; this article focuses on JUnit Jupiter.

## 2. Prerequisites

Before configuring the buildfile, verify the following components:

- Apache Ant 1.10.3 or later, the version that includes the `junitlauncher` task.
- The `ant-junitlauncher` task implementation JAR loaded by Ant. In a full Ant distribution, check the `ANT_HOME/lib` directory; if using a minimal distribution, add the corresponding task JAR to Ant's runtime classpath.
- JUnit Platform Launcher and JUnit Jupiter Engine on the test runtime classpath.
- JUnit Jupiter API on the compile classpath of the test sources.
- Transitive dependencies required by the chosen JUnit version.

You can check the Ant version using:

```bash
ant -version
```

The examples in this article use JUnit 5.10.2 with JUnit Platform 1.10.2. When choosing a different version, use artifacts from the same compatible release line. Do not arbitrarily mix a Jupiter Engine from one version with a Platform Launcher from an incompatible version.

### Using a standalone JAR for learning environments

A simple way to set up the classpath is to use `junit-platform-console-standalone`. This JAR packages the necessary JUnit Platform components along with Jupiter Engine and related dependencies. For example, place the file at:

```text
lib/test/junit-platform-console-standalone-1.10.2.jar
```

The standalone JAR also contains the Jupiter API so it can be used for both test compilation and runtime. In projects requiring fine-grained dependency management, you can use separate artifacts such as `junit-jupiter-api`, `junit-jupiter-engine`, `junit-platform-launcher`, and their corresponding transitive dependencies.

Do not confuse the Ant task JAR with JUnit JARs. `ant-junitlauncher` provides the task to Ant; the JUnit JARs provide the launcher, API, and engine to run tests.

## 3. Writing a simple Jupiter test

Suppose the application has a `Calculator` class:

```java
package com.example;

public class Calculator {
    public int add(int left, int right) {
        return left + right;
    }
}
```

A Jupiter test can be written as follows in `src/test/java/com/example/CalculatorTest.java`:

```java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        Calculator calculator = new Calculator();
        assertEquals(5, calculator.add(2, 3));
    }
}
```

JUnit Jupiter allows test classes and test methods not to be declared `public` in normal cases. The `org.junit.jupiter.api.Test` annotation identifies a test method; assertions verify the expected outcome. The class name ends with `Test` so it can easily be selected by a FileSet pattern at the run step.

Other annotations can be used such as `@BeforeEach` to prepare data before each test, `@AfterEach` to clean up data, `@Nested` to group tests, and `@ParameterizedTest` to run a test with multiple data sets. These features are provided by the Jupiter Engine, not implemented by Ant itself.

## 4. Configuring the test classpath

The classpath must contain test classes, main classes, resources, and the required JUnit JARs. Example:

```xml
<property name="main.classes.dir" location="build/classes/main"/>
<property name="test.classes.dir" location="build/classes/test"/>
<property name="main.resources.dir" location="build/resources/main"/>
<property name="test.resources.dir" location="build/resources/test"/>
<property name="junit.standalone.jar"
          location="lib/test/junit-platform-console-standalone-1.10.2.jar"/>

<path id="test.classpath">
    <pathelement location="${test.classes.dir}"/>
    <pathelement location="${test.resources.dir}"/>
    <pathelement location="${main.classes.dir}"/>
    <pathelement location="${main.resources.dir}"/>
    <pathelement location="${junit.standalone.jar}"/>
</path>
```

The first elements are where test classes and resources reside; next are application outputs; finally the JUnit runtime. If tests need other application libraries, add those JARs to the path.

Classpath order matters when two directories have resources with the same name. Placing `test.resources.dir` before `main.resources.dir` allows tests to use a test configuration file instead of a production resource at the same relative path. Only use this override intentionally.

With separate dependencies, you can declare different compile and runtime classpaths. The compile classpath needs Jupiter API and dependencies referenced by test sources; the runtime classpath needs Jupiter Engine, Platform Launcher, test classes/resources, main classes/resources, and application dependencies.

## 5. Running a single test class with the nested `test` element

When you want to run a specific class, use the nested `<test>` element with the fully qualified Java class name:

```xml
<target name="test-one" depends="compile-test">
    <junitlauncher haltOnFailure="true">
        <classpath refid="test.classpath"/>
        <test name="com.example.CalculatorTest"/>
    </junitlauncher>
</target>
```

`name` must match the package and compiled class name. If the class is `com.example.service.InventoryServiceTest`, the corresponding value is `com.example.service.InventoryServiceTest`. Do not pass a `.java` or `.class` file path to the `name` attribute.

Nested `test` is suitable when you need to run one or a few specific classes, such as quick testing for a module or investigating a failure in a single test class.

## 6. Automatically selecting multiple classes with `testclasses`

When you need to run a group of tests, use the nested `<testclasses>` element with a FileSet pointing to the directory containing compiled `.class` files:

```xml
<target name="test" depends="compile-test">
    <junitlauncher haltOnFailure="true">
        <classpath refid="test.classpath"/>
        <testclasses>
            <fileset dir="${test.classes.dir}">
                <include name="**/*Test.class"/>
                <include name="**/*Tests.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>
```

The FileSet selects class files by relative path from `test.classes.dir`. The pattern `**/*Test.class` finds test classes in all subpackages if the name ends with `Test`; the second pattern adds the `Tests` naming convention. Standardize the project's naming convention so tests are not missed.

`testclasses` requires a compiled output directory. If pointed only to `src/test/java`, the task has no `.class` files to load. Therefore, the test-running target must depend on `compile-test` or an equivalent target ensuring test classes already exist.

Do not indiscriminately select all `**/*.class` files. The test directory may contain helper classes, nested classes, or fixtures that are not test classes. Specific patterns make the execution scope more predictable.

## 7. Writing reports and logging results

JUnit Platform can send results to listeners. The `junitlauncher` task supports the `legacy-xml` listener, allowing XML reports to be written in a format compatible with traditional JUnit reports. Example:

```xml
<junitlauncher haltOnFailure="true">
    <classpath refid="test.classpath"/>
    <testclasses outputdir="build/reports/junit">
        <fileset dir="${test.classes.dir}">
            <include name="**/*Test.class"/>
        </fileset>
    </testclasses>
    <listener type="legacy-xml"
              sendSysOut="true"
              sendSysErr="true"/>
</junitlauncher>
```

`outputdir` specifies where `testclasses` writes reports. The `legacy-xml` listener writes results in XML format so CI tools can collect and display them. `sendSysOut` and `sendSysErr` request that test stdout/stderr contents be included in reports when supported by the listener.

Listeners can be added to a task running a single class or a group of tests depending on the task configuration. Keep the report directory separate from class outputs so the `jar` task does not accidentally package test reports.

## 8. Controlling build failure status

In CI, test failures must give the build a failed status. For example, set `haltOnFailure="true"` on `junitlauncher` to tell the task to stop when a test failure is detected:

```xml
<target name="test" depends="compile-test">
    <junitlauncher haltOnFailure="true">
        <classpath refid="test.classpath"/>
        <testclasses>
            <fileset dir="${test.classes.dir}"
                     includes="**/*Test.class"/>
        </testclasses>
    </junitlauncher>
</target>
```

If a project wants to continue running other targets to collect reports despite test failures, choose an appropriate halt policy and still ensure the final build is marked as failed. Never configure the build so test errors are ignored and CI reports green.

Distinguish test failures from infrastructure errors:

- **Test failure:** an assertion did not hold or a test was marked failed. This is a test result that must fail the build.
- **Test error:** a test encountered an exception or execution error outside an assertion. Usually must also fail the build.
- **Infrastructure error:** unable to load engine, missing classes, wrong classpath, or test classes not found. This is a configuration/build error, not a successful test result.

When a task fails to run due to a missing JUnit Engine, fix the classpath or dependencies first; do not treat zero discovered tests as a successful build.

## 9. Separating compilation, resource copying, and test execution

`junitlauncher` only runs compiled tests. A clear buildfile separates the steps into targets:

1. `compile-main`: compiles application code into `build/classes/main`.
2. `copy-main-resources`: copies application resources into `build/resources/main`.
3. `compile-test`: compiles test sources into `build/classes/test`, using main classes and JUnit API on the classpath.
4. `copy-test-resources`: copies test fixtures and configuration into `build/resources/test`.
5. `test`: runs JUnit Platform using `junitlauncher` with the test runtime classpath.

The dependency graph usually looks like:

```mermaid
flowchart TD
    I["init"] --> CM["compile-main"]
    I --> MR["copy-main-resources"]
    CM --> CT["compile-test"]
    I --> TR["copy-test-resources"]
    CM --> T["test"]
    MR --> T
    CT --> T
    TR --> T
```

The `test` target is a standalone entry point: invoking `ant test` automatically runs the required targets before JUnit Platform executes tests.

## 10. Complete `build.xml` example

Suppose a project has the structure:

```text
project/
├── build.xml
├── src/
│   ├── main/java/com/example/Calculator.java
│   ├── main/resources/config/app.properties
│   ├── test/java/com/example/CalculatorTest.java
│   └── test/resources/test-data.json
└── lib/test/
    └── junit-platform-console-standalone-1.10.2.jar
```

Buildfile:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="jupiter-ant-demo" default="test" basedir=".">

    <property name="src.main.java" location="src/main/java"/>
    <property name="src.main.resources" location="src/main/resources"/>
    <property name="src.test.java" location="src/test/java"/>
    <property name="src.test.resources" location="src/test/resources"/>

    <property name="build.dir" location="build"/>
    <property name="main.classes.dir" location="${build.dir}/classes/main"/>
    <property name="test.classes.dir" location="${build.dir}/classes/test"/>
    <property name="main.resources.dir" location="${build.dir}/resources/main"/>
    <property name="test.resources.dir" location="${build.dir}/resources/test"/>
    <property name="reports.dir" location="${build.dir}/reports/junit"/>
    <property name="junit.jar"
              location="lib/test/junit-platform-console-standalone-1.10.2.jar"/>

    <path id="test.compile.classpath">
        <pathelement location="${main.classes.dir}"/>
        <pathelement location="${junit.jar}"/>
    </path>

    <path id="test.runtime.classpath">
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="${test.resources.dir}"/>
        <pathelement location="${main.classes.dir}"/>
        <pathelement location="${main.resources.dir}"/>
        <pathelement location="${junit.jar}"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${main.classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${main.resources.dir}"/>
        <mkdir dir="${test.resources.dir}"/>
        <mkdir dir="${reports.dir}"/>
    </target>

    <target name="compile-main" depends="init">
        <javac srcdir="${src.main.java}"
               destdir="${main.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="copy-main-resources" depends="init">
        <copy todir="${main.resources.dir}">
            <fileset dir="${src.main.resources}"/>
        </copy>
    </target>

    <target name="compile-test" depends="compile-main">
        <javac srcdir="${src.test.java}"
               destdir="${test.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="test.compile.classpath"/>
        </javac>
    </target>

    <target name="copy-test-resources" depends="init">
        <copy todir="${test.resources.dir}">
            <fileset dir="${src.test.resources}"/>
        </copy>
    </target>

    <target name="test"
            depends="compile-test,copy-main-resources,copy-test-resources">
        <junitlauncher haltOnFailure="true">
            <classpath refid="test.runtime.classpath"/>
            <testclasses outputdir="${reports.dir}">
                <fileset dir="${test.classes.dir}">
                    <include name="**/*Test.class"/>
                </fileset>
            </testclasses>
            <listener type="legacy-xml"
                      sendSysOut="true"
                      sendSysErr="true"/>
        </junitlauncher>
    </target>

</project>
```

In this example, `junit-platform-console-standalone` provides the Platform Launcher, Jupiter Engine, and required APIs. `javac` uses this JAR to compile tests; `junitlauncher` uses the same JAR at runtime. The test runtime classpath places test outputs before main outputs so test resources can override production resources of the same name.

Run the entire group of tests matching the pattern:

```bash
ant test
```

Run a specific test class using the `test-one` target declared earlier, or create a separate target containing nested `<test name="..."/>`. XML reports are written into `build/reports/junit`.

## 11. Running tests by group and extending engines

When a project has multiple types of tests, you can organize separate targets and choose different FileSets:

```xml
<target name="test-unit" depends="compile-test">
    <junitlauncher haltOnFailure="true">
        <classpath refid="test.runtime.classpath"/>
        <testclasses>
            <fileset dir="${test.classes.dir}">
                <include name="**/*Test.class"/>
                <exclude name="**/*IntegrationTest.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>

<target name="test-integration" depends="compile-test">
    <junitlauncher haltOnFailure="true">
        <classpath refid="test.runtime.classpath"/>
        <testclasses>
            <fileset dir="${test.classes.dir}">
                <include name="**/*IntegrationTest.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>
```

The FileSet determines which classes are fed into discovery. JUnit Platform then discovers test methods and containers inside those classes. Separating unit tests and integration tests by naming convention helps CI run frequent tests quickly and dedicate suitable environments for integration tests.

JUnit Platform can run multiple engines in a single invocation. If you want to run legacy JUnit 4 alongside Jupiter, you need to add the JUnit Vintage Engine and corresponding JUnit 4 dependencies to the runtime classpath. If using only Jupiter, there is no need to add Vintage Engine.

## 12. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ant reports unknown task `junitlauncher` | Ant is too old or task implementation JAR is missing | Use Ant 1.10.3+ and ensure ant-junitlauncher is loaded in Ant runtime |
| Tests compile but engine is not found | Jupiter API present but Jupiter Engine missing | Add Jupiter Engine and appropriate runtime dependencies |
| `org.junit.platform.launcher` not found | Missing Platform Launcher or incompatible JUnit version | Add Launcher and align versions with the Jupiter release line |
| Test classes not discovered | FileSet does not match `.class`, wrong output directory, or classes not compiled | Check `compile-test`, `dir`, and include pattern |
| Test classes cannot be loaded | Missing main classes, test classes, or dependencies on classpath | Check runtime classpath and order of path elements |
| Tests cannot find JSON/properties files | Test resources not copied or test resource directory missing from classpath | Add copy target and put resource output on classpath |
| JUnit 4 tests do not run | Only Jupiter Engine present | Add Vintage Engine if JUnit 4 tests need to run via Platform |
| Build does not fail when tests fail | Halt/failure policy not appropriate | Configure `haltOnFailure` and verify Ant/CI exit status |
| No XML report | `legacy-xml` listener or `outputdir` not configured | Add listener and report directory for `testclasses` |
| Works locally but fails on CI | CI missing Ant task JAR or dependency in classpath | Check Ant installation and dependency paths on CI |

When debugging, check in order: Ant version and task availability; JUnit JARs; test compile output; FileSet selecting test classes; runtime classpath; then test contents and report listeners.

## 13. Buildfile organization rules

- Use Ant 1.10.3 or later and ensure the `junitlauncher` task is loaded.
- Keep JUnit Jupiter API, Jupiter Engine, and Platform Launcher on the same compatible version train.
- Put JUnit API on the test compile classpath; put engine and launcher on the runtime classpath.
- Separate the test compilation target from the test execution target.
- Use `<test>` for a specific class and `<testclasses>` for a group of classes selected by a FileSet.
- Select `.class` files in the compiled output directory; do not point the FileSet to `.java` sources.
- Put main classes, test classes, main resources, and test resources on the runtime classpath in the right order.
- Use a report listener if CI needs XML reports; keep reports outside production packaging directories.
- Let test failures fail the build according to the project's CI policy.
- Only add Vintage Engine when JUnit 3/4 tests need to run via JUnit Platform.

## 14. Self-check exercises

**Exercise 1.** How do JUnit Jupiter API and Jupiter Engine differ?

**Answer:** The API provides annotations/assertions to compile test sources; the Engine discovers and executes Jupiter tests at runtime.

**Exercise 2.** Why must `testclasses` scan the `build/classes/test` directory instead of `src/test/java`?

**Answer:** `testclasses` selects compiled classes for JUnit Platform to load. `.java` sources must first be compiled with `javac`.

**Exercise 3.** When should you use `<test name="..."/>` instead of `<testclasses>`?

**Answer:** Use `test` when you want to run a specific test class by its fully qualified class name; use `testclasses` when you want to select a group of classes using a FileSet.

**Exercise 4.** Why can test compilation succeed yet running fails to find Jupiter Engine?

**Answer:** The compile classpath might only contain Jupiter API. The runtime classpath still needs Jupiter Engine and JUnit Platform Launcher.

**Exercise 5.** What needs to be added to run JUnit 4 tests via JUnit Platform?

**Answer:** JUnit Vintage Engine along with compatible JUnit 4 dependencies on the runtime classpath.

## Conclusion

The `junitlauncher` task allows Apache Ant to execute tests through the JUnit Platform. With JUnit Jupiter, test sources use Jupiter API, while runtime requires Jupiter Engine and Platform Launcher. Use nested `test` to run a single class or `testclasses` to select multiple compiled classes; clear configuration of classpaths, resources, and report listeners helps tests run reliably locally and in CI. Separating compilation, resource copying, and test execution into distinct targets keeps the buildfile easy to understand and ensures test failures are accurately reflected in the build outcome.
