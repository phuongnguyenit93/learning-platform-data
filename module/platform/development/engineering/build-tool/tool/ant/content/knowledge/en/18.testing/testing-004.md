# Configuring Launcher, Test Engine, and Test Classpath Libraries

When using Apache Ant to test Java applications with JUnit 5, having compiled test classes alone is not enough. JUnit Platform needs a **Launcher** to start the test run, a **Test Engine** to recognize and execute a specific type of test, and the API libraries used by test code.

These libraries must appear on the right classpath at the right stage. If the JUnit API is missing, test code cannot compile. If an engine is missing, the launcher can start but cannot find a suitable engine to run tests. If the launcher is missing or the Ant task is misconfigured, the `junitlauncher` task cannot orchestrate the run. If application classes or runtime dependencies are missing, tests may compile successfully yet fail at execution time.

This lesson focuses on distinguishing the three components—launcher, engine, and API—and then configuring the compile classpath and test execution classpath in an Ant buildfile.

After this lesson, you will be able to:

- Distinguish JUnit Platform Launcher, Test Engine, and JUnit API.
- Identify the roles of Jupiter Engine and Vintage Engine.
- Distinguish Ant's task integration library from JUnit Platform libraries.
- Configure separate test dependencies for compile and runtime.
- Create a test classpath containing application classes, test classes, and required libraries.
- Use the `<junitlauncher>` task to run JUnit Platform tests.
- Recognize common errors when launcher, engine, or dependencies are missing from the classpath.

## 1. Components in the JUnit Platform architecture

JUnit 5 is organized into multiple modules with distinct roles. When integrating with Ant, it is necessary to understand which component provides the API for test code, which executes tests, and which orchestrates the run.

```text
                    Ant build.xml
                         |
                         v
                  <junitlauncher>
                         |
                         v
              JUnit Platform Launcher
                         |
             discovers and selects tests
                         |
              +----------+----------+
              |                     |
              v                     v
       Jupiter Engine        Vintage Engine
              |                     |
              v                     v
        JUnit Jupiter         JUnit 3 / JUnit 4
          test classes          test classes
```

Three main roles:

- **JUnit API:** provides annotations and assertions for writing tests, such as `@Test`, `@BeforeEach`, `@AfterEach`, `Assertions.assertEquals(...)`.
- **Test Engine:** understands a testing model and executes tests according to that model. Jupiter Engine runs tests written in JUnit Jupiter; Vintage Engine runs JUnit 3 and JUnit 4 tests on the JUnit Platform.
- **JUnit Platform Launcher:** receives test run requests, locates engines, discovers tests, selects tests to run, and coordinates results.

The Ant task `<junitlauncher>` integrates with the JUnit Platform Launcher. This task allows the buildfile to invoke the test execution process from Ant targets.

## 2. Distinguishing Launcher, Engine, and API

### 2.1. JUnit Platform Launcher

The Launcher is the component that orchestrates a test session. It provides the API to initiate a run, discover tests, apply filters, and send results to listeners.

In JUnit Platform, the module commonly used is:

```text
org.junit.platform:junit-platform-launcher
```

The Launcher does not itself define Jupiter's `@Test` syntax and does not directly execute every type of test. It requires the corresponding Test Engines to be present on the classpath to handle discovered tests.

In Ant, the `<junitlauncher>` task is the bridge for using the Launcher API. When configuring the task, ensure that a compatible launcher library can be loaded in the test execution environment.

### 2.2. JUnit Jupiter API

JUnit Jupiter API is the library imported by test source code to declare tests and lifecycle callbacks.

Module:

```text
org.junit.jupiter:junit-jupiter-api
```

Example:

```java
package com.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, 2 + 3);
    }
}
```

To compile the `CalculatorTest` class, the compile classpath must include `junit-jupiter-api` along with required compile dependencies. Having only Jupiter Engine at runtime does not substitute for the API needed by the compiler when encountering `org.junit.jupiter.api.*` imports.

### 2.3. JUnit Jupiter Engine

Jupiter Engine is the engine that executes tests written according to the JUnit Jupiter model.

Module:

```text
org.junit.jupiter:junit-jupiter-engine
```

This engine is discovered by the JUnit Platform Launcher when running tests. It reads Jupiter annotations and test structures, then executes test methods and reports results back to the Platform.

Typically, Jupiter Engine belongs to runtime dependencies. Test code needs Jupiter API to compile; at runtime, Launcher needs Jupiter Engine to execute those tests.

### 2.4. JUnit Platform Engine API

Module:

```text
org.junit.platform:junit-platform-engine
```

This module defines the abstractions and SPI implemented by Test Engines to integrate with the JUnit Platform. Jupiter and Vintage engines depend on the corresponding Platform components.

When using a dependency manager, transitive dependencies of an Engine are usually pulled in automatically. Do not manually download a single engine JAR and assume all of its dependencies are already present.

### 2.5. JUnit Vintage Engine

If a project still has JUnit 3 or JUnit 4 tests, Vintage Engine may be needed:

```text
org.junit.vintage:junit-vintage-engine
```

Vintage Engine allows JUnit 3/4 tests to be run through the JUnit Platform Launcher. For JUnit 4 tests, source code still needs the `junit:junit` library on the compile classpath; Vintage Engine is placed on the runtime classpath to execute them.

If the project only has Jupiter tests, there is no need to add Vintage Engine. Only add engines for the types of tests the project actually uses.

## 3. Common JARs and their roles

| Module | Role | Stage typically needed |
|---|---|---|
| `junit-jupiter-api` | Jupiter annotations, assertions, and test-writing API. | Test compile; also indirectly present at runtime. |
| `junit-jupiter-engine` | Executes Jupiter tests. | Test runtime. |
| `junit-platform-launcher` | Initializes and orchestrates runs on the JUnit Platform. | Test launcher runtime. |
| `junit-platform-engine` | Common API/SPI for Test Engines. | Engine and platform dependency. |
| `junit-platform-commons` | Shared utilities of the Platform. | Transitive dependency. |
| `junit-vintage-engine` | Runs JUnit 3/4 tests via the Platform. | Runtime if legacy tests are needed. |
| `junit` | JUnit 4 API, including `org.junit.Test` and JUnit 4 assertions. | JUnit 4 test compile; runtime if used by tests. |
| `opentest4j` | Error and test result model used in the JUnit ecosystem. | Transitive dependency. |
| `apiguardian-api` | Annotations regarding API status used in the JUnit ecosystem. | Transitive dependency. |

You do not need to manually add every module in the table if declared dependencies pull them in. The table helps you understand why a JAR appears in the cache or classpath when reading logs and dependency reports.

## 4. Distinguishing Ant task libraries and JUnit libraries

There are two distinct integration layers that are often confused:

1. **Ant task library:** provides the task implementation such as `<junitlauncher>` to Ant.
2. **JUnit Platform libraries:** provide the Launcher, Engine, API, and dependencies to run tests.

In Ant versions supporting the JUnit Platform task, `<junitlauncher>` has been available since Ant 1.10.3. The Ant installation must have the corresponding task library, typically `ant-junitlauncher.jar` in Ant's library set. This JAR is the task integration, not Jupiter Engine, and does not replace `junit-platform-launcher`.

Make sure to distinguish:

| Component | Provided by | Purpose |
|---|---|---|
| `ant-junitlauncher.jar` | Apache Ant installation | Registers and implements the Ant `<junitlauncher>` task. |
| `junit-platform-launcher.jar` | JUnit Platform | Launcher API orchestrating tests. |
| `junit-jupiter-engine.jar` | JUnit Jupiter | Engine executing Jupiter tests. |
| `junit-jupiter-api.jar` | JUnit Jupiter | API for compiling test code. |

If Ant reports that it does not recognize the `junitlauncher` task, check the Ant version and Ant's task library. If the task is recognized but cannot find the engine or launcher, check the JUnit dependencies on the test run's classpath.

Ant's traditional `<junit>` task is a different integration, commonly used with JUnit 3/4. Do not confuse that task with `<junitlauncher>` intended for the JUnit Platform.

## 5. What does the test classpath contain?

An Ant project can have multiple different classpaths. For testing, you should distinguish the test compile classpath and the test runtime classpath.

### 5.1. Test compile classpath

When compiling test source code, the compiler needs to find:

- Compiled application classes, usually located in `build/classes`.
- JUnit API imported by test code.
- Dependencies referenced by test code or application classes during compilation.
- Supporting test libraries used by test source code.

For example, if `CalculatorTest` calls `Calculator` in the application, the directory containing `Calculator.class` must be on the classpath.

### 5.2. Test runtime classpath

When running tests, the runtime needs:

- Compiled application classes.
- Compiled test classes.
- JUnit Platform Launcher.
- Appropriate Test Engine, such as Jupiter Engine.
- Runtime dependencies of the application and tests.
- Test resources that need to be read at runtime.

Putting only `junit-jupiter-api` on the classpath is not enough to run Jupiter tests. The Launcher needs an engine capable of recognizing and executing the tests.

### 5.3. Ant's classpath and the test classpath

In addition to the two classpaths above, Ant has its own classpath for loading tasks and integration libraries. These are three separate scopes:

```text
Ant process classpath
  +-- ant.jar and Ant libraries
  +-- ant-junitlauncher.jar

Test compile classpath
  +-- build/classes
  +-- junit-jupiter-api
  +-- application/test compile dependencies

Test runtime classpath
  +-- build/classes
  +-- build/test-classes
  +-- junit-platform-launcher
  +-- junit-jupiter-engine
  +-- application/test runtime dependencies
```

Putting a JAR on Ant's classpath does not automatically mean that JAR is placed on the test code's classpath. Similarly, adding Jupiter Engine to the test classpath does not automatically make Ant recognize `<junitlauncher>` if Ant's task library is missing.

## 6. Configuring libraries with local JARs

For small projects or learning environments, required JARs can be placed in the project's `lib` directory. Example:

```text
ant-junit-project/
├── build.xml
├── lib/
│   ├── junit-jupiter-api-5.x.y.jar
│   ├── junit-jupiter-engine-5.x.y.jar
│   ├── junit-platform-launcher-1.x.y.jar
│   └── ... matching transitive dependencies ...
├── src/
│   └── main/java/
└── src/
    └── test/java/
```

The version numbers `5.x.y` and `1.x.y` in the diagram are merely illustrative placeholders. When picking real versions, use compatible builds from the same JUnit Platform/Jupiter release train and include all transitive dependencies.

Ant paths can be created as follows:

```xml
<path id="main.classpath">
    <fileset dir="lib">
        <include name="*.jar" />
    </fileset>
</path>

<path id="test.compile.classpath">
    <pathelement location="build/classes" />
    <path refid="main.classpath" />
</path>

<path id="test.runtime.classpath">
    <pathelement location="build/classes" />
    <pathelement location="build/test-classes" />
    <path refid="main.classpath" />
</path>
```

This is a simple example for projects managing JARs manually. In larger projects, use a dependency manager to resolve transitive dependencies and versions automatically rather than copying JARs one by one.

## 7. Configuring test dependencies with Apache Ivy

Because Ivy can manage dependencies for Ant, we can declare the API, Launcher, and Engine in `ivy.xml`, then create separate paths for compile and runtime.

### 7.1. Declaring configurations

Example `ivy.xml`:

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="ant-junit-demo" />

    <configurations>
        <conf name="compile" description="Application compile dependencies" />
        <conf name="runtime" extends="compile"
              description="Application runtime dependencies" />
        <conf name="test-compile" extends="compile"
              description="Test compilation dependencies" />
        <conf name="test-runtime" extends="test-compile,runtime"
              description="Test execution dependencies" />
    </configurations>

    <dependencies>
        <dependency org="org.junit.jupiter"
                    name="junit-jupiter-api"
                    rev="5.10.2"
                    conf="test-compile->default" />

        <dependency org="org.junit.jupiter"
                    name="junit-jupiter-engine"
                    rev="5.10.2"
                    conf="test-runtime->default" />

        <dependency org="org.junit.platform"
                    name="junit-platform-launcher"
                    rev="1.10.2"
                    conf="test-runtime->default" />
    </dependencies>
</ivy-module>
```

Revisions `5.10.2` and `1.10.2` are examples of a version set from the same release train, not a recommendation to use the latest version. When starting a project or upgrading, pick a supported release train and align the corresponding Jupiter/Platform modules.

Meaning of the configurations:

- `compile`: dependencies needed to compile application code.
- `runtime`: dependencies needed when running the application; extends `compile` in this example.
- `test-compile`: dependencies needed to compile tests; extends the application's compile dependencies.
- `test-runtime`: dependencies needed to run tests; extends test compile and the application's runtime.

`junit-jupiter-api` is placed in `test-compile` because test code uses Jupiter annotations and assertions. `junit-jupiter-engine` and `junit-platform-launcher` are placed in `test-runtime` because they are needed when the launcher executes tests.

### 7.2. Creating paths from the Ivy cache

After resolving, create two separate paths:

```xml
<ivy:cachepath pathid="test.compile.dependencies"
               conf="test-compile" />

<ivy:cachepath pathid="test.runtime.dependencies"
               conf="test-runtime" />
```

The `test.compile.dependencies` path provides dependencies to compile tests. The `test.runtime.dependencies` path provides dependencies for the test run.

When using Ivy, there is no need to copy JARs out to a `lib` directory if tasks can directly reference the paths created by `cachepath`.

### 7.3. If JUnit 4 tests still exist

If the project has JUnit 4 tests, add the JUnit 4 API and Vintage Engine:

```xml
<dependency org="junit"
            name="junit"
            rev="4.13.2"
            conf="test-compile->default" />

<dependency org="org.junit.vintage"
            name="junit-vintage-engine"
            rev="5.10.2"
            conf="test-runtime->default" />
```

The JUnit 4 API is needed for compiling classes that use `org.junit.Test`. Vintage Engine is needed when running those tests via JUnit Platform. If there are no legacy tests, do not declare these two dependencies.

## 8. Compiling tests with Ant

After resolving dependencies, `javac` can be used to compile test source code separately. Example:

```xml
<target name="compile-tests" depends="resolve-dependencies,compile">
    <mkdir dir="${test.classes.dir}" />

    <ivy:cachepath pathid="test.compile.dependencies"
                   conf="test-compile" />

    <javac srcdir="${test.src.dir}"
           destdir="${test.classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath>
            <pathelement location="${classes.dir}" />
            <path refid="test.compile.dependencies" />
        </classpath>
    </javac>
</target>
```

The classpath of the `javac` task includes:

1. `${classes.dir}` so the compiler finds application classes that tests need to call.
2. `test.compile.dependencies` so the compiler finds JUnit API and other compile dependencies.

If tests use additional helper libraries such as a test data generation library, that library must also be declared in the `test-compile` configuration or an inherited configuration.

## 9. Running tests with the `<junitlauncher>` task

The `<junitlauncher>` task integrates JUnit Platform with Ant. This task is present in Ant versions supporting JUnit Platform, starting from Ant 1.10.3.

Example target running a single test class:

```xml
<target name="test" depends="compile-tests">
    <ivy:cachepath pathid="test.runtime.dependencies"
                   conf="test-runtime" />

    <junitlauncher printSummary="true" haltOnFailure="true">
        <classpath>
            <pathelement location="${classes.dir}" />
            <pathelement location="${test.classes.dir}" />
            <path refid="test.runtime.dependencies" />
        </classpath>

        <test name="com.example.CalculatorTest">
            <listener type="legacy-xml"
                      sendSysOut="true"
                      sendSysErr="true" />
        </test>
    </junitlauncher>
</target>
```

In this configuration:

- `printSummary="true"` requests displaying a summary of results.
- `haltOnFailure="true"` causes the build to stop with a failed status when a test fails.
- `<classpath>` provides application classes, test classes, and dependencies required at execution time.
- `<test name="...">` specifies the test class to run.
- The `legacy-xml` listener tells Ant to generate reports in an XML format compatible with the legacy report style supported by the task.

The classpath here must contain `junit-platform-launcher` and at least one engine suitable for the tests to run. With only the API, the launcher has no engine to execute tests.

### 9.1. Running multiple test classes

Multiple `<test>` elements can be declared in the same task:

```xml
<junitlauncher printSummary="true" haltOnFailure="true">
    <classpath>
        <pathelement location="${classes.dir}" />
        <pathelement location="${test.classes.dir}" />
        <path refid="test.runtime.dependencies" />
    </classpath>

    <test name="com.example.CalculatorTest" />
    <test name="com.example.StringUtilsTest" />
    <test name="com.example.OrderServiceTest" />
</junitlauncher>
```

Each element specifies one test class. Targets can be split by group if the project wants to quickly run one group of tests during development and run all tests in CI.

### 9.2. Writing XML reports

The `legacy-xml` listener can be used to generate XML results readable by CI systems or reporting tools:

```xml
<junitlauncher printSummary="true" haltOnFailure="true">
    <classpath>
        <pathelement location="${classes.dir}" />
        <pathelement location="${test.classes.dir}" />
        <path refid="test.runtime.dependencies" />
    </classpath>

    <test name="com.example.CalculatorTest">
        <listener type="legacy-xml"
                  sendSysOut="true"
                  sendSysErr="true" />
    </test>
</junitlauncher>
```

To save reports in a separate directory, configure the output directory using the attribute supported by the listener of the Ant version in use, or use the corresponding listener configuration in the task documentation. Keep test reports separate from class output directories so CI can collect them independently.

## 10. Complete example: Ant, Ivy, and JUnit Jupiter

A sample project:

```text
ant-junit-demo/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── src/main/java/com/example/Calculator.java
└── src/test/java/com/example/CalculatorTest.java
```

### 10.1. Application class

`src/main/java/com/example/Calculator.java`:

```java
package com.example;

public class Calculator {
    public int add(int left, int right) {
        return left + right;
    }
}
```

### 10.2. Test class

`src/test/java/com/example/CalculatorTest.java`:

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

The test class imports `org.junit.jupiter.api.Test` and assertions from the Jupiter API. It calls the `Calculator` class, so the application's class directory must also be on the test compile classpath.

### 10.3. `ivysettings.xml`

Example using a Maven-compatible repository:

```xml
<ivysettings>
    <settings defaultResolver="central" />
    <resolvers>
        <ibiblio name="central" m2compatible="true" />
    </resolvers>
</ivysettings>
```

### 10.4. `ivy.xml`

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="ant-junit-demo" />

    <configurations>
        <conf name="compile" />
        <conf name="runtime" extends="compile" />
        <conf name="test-compile" extends="compile" />
        <conf name="test-runtime" extends="test-compile,runtime" />
    </configurations>

    <dependencies>
        <dependency org="org.junit.jupiter"
                    name="junit-jupiter-api"
                    rev="5.10.2"
                    conf="test-compile->default" />
        <dependency org="org.junit.jupiter"
                    name="junit-jupiter-engine"
                    rev="5.10.2"
                    conf="test-runtime->default" />
        <dependency org="org.junit.platform"
                    name="junit-platform-launcher"
                    rev="1.10.2"
                    conf="test-runtime->default" />
    </dependencies>
</ivy-module>
```

### 10.5. `build.xml`

```xml
<project name="ant-junit-demo" default="test"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="src.dir" location="src/main/java" />
    <property name="test.src.dir" location="src/test/java" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />
    <property name="test.classes.dir" location="${build.dir}/test-classes" />

    <target name="resolve-dependencies">
        <ivy:settings file="ivysettings.xml" />
        <ivy:resolve file="ivy.xml" />
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}" />
        <mkdir dir="${test.classes.dir}" />
    </target>

    <target name="compile" depends="resolve-dependencies,init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="compile-tests" depends="compile">
        <ivy:cachepath pathid="test.compile.dependencies"
                       conf="test-compile" />

        <javac srcdir="${test.src.dir}"
               destdir="${test.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath>
                <pathelement location="${classes.dir}" />
                <path refid="test.compile.dependencies" />
            </classpath>
        </javac>
    </target>

    <target name="test" depends="compile-tests">
        <ivy:cachepath pathid="test.runtime.dependencies"
                       conf="test-runtime" />

        <junitlauncher printSummary="true" haltOnFailure="true">
            <classpath>
                <pathelement location="${classes.dir}" />
                <pathelement location="${test.classes.dir}" />
                <path refid="test.runtime.dependencies" />
            </classpath>

            <test name="com.example.CalculatorTest">
                <listener type="legacy-xml"
                          sendSysOut="true"
                          sendSysErr="true" />
            </test>
        </junitlauncher>
    </target>

    <target name="clean">
        <delete dir="${build.dir}" />
    </target>
</project>
```

In this example, Ant orchestrates targets in dependency order. Ivy resolves dependencies first, `javac` compiles the application, the next `javac` compiles tests with the Jupiter API, and then `junitlauncher` uses the Launcher and Jupiter Engine to run tests.

Note: the Ant distribution must include the JUnit Platform `<junitlauncher>` task and the environment must have Ivy if the buildfile uses `ivy:*` tasks. The JUnit revisions in the example should be replaced with a version set suitable for the project's JDK and dependency policy.

## 11. Integrating JUnit 4 tests via Vintage Engine

A project may be gradually migrating from JUnit 4 to JUnit Jupiter. During the transition period, both types of tests can be run on the same JUnit Platform if Vintage Engine is added.

Example JUnit 4 test:

```java
package com.example;

import org.junit.Test;
import static org.junit.Assert.assertEquals;

public class LegacyCalculatorTest {
    @Test
    public void addsTwoNumbers() {
        assertEquals(5, 2 + 3);
    }
}
```

Additional dependencies in `ivy.xml`:

```xml
<dependency org="junit"
            name="junit"
            rev="4.13.2"
            conf="test-compile->default" />

<dependency org="org.junit.vintage"
            name="junit-vintage-engine"
            rev="5.10.2"
            conf="test-runtime->default" />
```

When running the JUnit Platform Launcher, both Jupiter Engine and Vintage Engine can be detected on the classpath. The Launcher delegates each test to the corresponding appropriate engine.

If a project only runs JUnit 4 and does not yet need the JUnit Platform, the traditional Ant `<junit>` task may be a separate option. If `<junitlauncher>` is already used, ensure Vintage Engine is present so JUnit Platform executes legacy tests.

## 12. Distinguishing compile and runtime dependencies

Putting all JARs on every classpath can make configuration hard to understand and hide improperly declared dependencies. Separating configurations helps identify clearly which libraries are needed at each stage.

| Stage | Components typically needed |
|---|---|
| Application compile | Dependent application classes and application compile libraries. |
| Test compile | Application classes, application compile dependencies, JUnit API, and test libraries imported by test code. |
| Test run | Application classes, test classes, Launcher, Engine, application and test runtime dependencies. |
| Running packaged application | Application classes and runtime dependencies distributed according to the product's strategy. |

Some dependencies are used at both compile and runtime. For example, JUnit Jupiter API may appear in the runtime dependency tree via Engine, even though test code needs it directly at compile time. What matters is that each task's path has all required classes and does not rely on an unintended global classpath.

## 13. Common errors when configuring launcher, engine, and classpath

| Symptom | Common cause | Resolution |
|---|---|---|
| Ant reports `junitlauncher` task not found | Ant is too old or missing `ant-junitlauncher` task library. | Use Ant 1.10.3 or later with task support and check Ant's task library. |
| `org.junit.jupiter.api.Test` not found during compile | Missing `junit-jupiter-api` on test compile classpath. | Add the API to the test compile configuration and the test `javac` path. |
| Launcher runs but finds no TestEngine | Missing engine or engine incompatible with Platform. | Add `junit-jupiter-engine` or matching engine to runtime classpath. |
| `org.junit.platform.launcher` not found | Missing `junit-platform-launcher` or mismatched version. | Add launcher dependency to test runtime and align versions. |
| Test compiles successfully but runtime reports `NoClassDefFoundError` | Runtime classpath is missing a library needed by application or test. | Add runtime dependency and inspect the path passed to `junitlauncher`. |
| JUnit 4 tests not discovered | Missing Vintage Engine or JUnit 4 API missing from proper configuration. | Add `junit-vintage-engine` runtime and `junit:junit` compile as needed. |
| Jupiter tests not discovered | Jupiter Engine missing, test class not selected, or test lacks proper annotation. | Check engine, class name in `<test>`, and `org.junit.jupiter.api.Test` annotation. |
| `NoSuchMethodError` in JUnit | JUnit/Platform modules not on the same release train or duplicate/conflicting versions. | Align versions and inspect the dependency report. |
| Build cannot find application classes in tests | Missing `${classes.dir}` in compile or runtime classpath. | Add application class output to both required classpaths. |
| Tests cannot find data files | Test resources not copied or working directory differs from expected. | Put test resources into the appropriate output and use stable resource paths. |
| Works locally but fails in CI | CI missing JARs, different JDK/Ant, or unreachable repository. | Use a dependency manager, lock versions, and standardize the build environment. |

### 13.1. When missing engine is reported

If logs state that no matching TestEngine is available, check in order:

1. Are tests written in Jupiter, JUnit 4, or another framework?
2. Has the corresponding engine been declared?
3. Is the engine on the classpath used by `junitlauncher`?
4. Is the Engine version compatible with JUnit Platform Launcher?
5. Is there a dependency conflict causing a different version to be selected?

Having only the API is not enough to run tests. For instance, `junit-jupiter-api` helps the compiler understand `@Test`, but `junit-jupiter-engine` is the component that actually executes Jupiter tests.

### 13.2. When tests compile but runtime fails

This usually indicates the compile classpath and runtime classpath are not identical. Check:

- Are application classes on the runtime path?
- Are application runtime dependencies resolved?
- Are Engine and Launcher in the `<junitlauncher>` task's path?
- Are test resources placed in the output directory?
- Is an older or duplicate version of a JAR loaded before the intended JAR?

Do not assume the `javac` task's classpath is automatically reused for `junitlauncher`. Each task must be configured explicitly.

## 14. Test build flow diagram

A typical test target can be described as follows:

```text
ant test
   |
   v
resolve-dependencies
   |
   +-- resolve API, launcher, engine, and application libraries
   |
   v
compile
   |
   +-- javac application source code
   |
   v
compile-tests
   |
   +-- build test compile classpath
   +-- javac test source code
   |
   v
test
   |
   +-- build test runtime classpath
   +-- junitlauncher invokes JUnit Platform Launcher
   +-- Launcher discovers Jupiter/Vintage Engine
   +-- Engine executes tests
   +-- listener records results
   |
   v
Build succeeds or fails based on test results
```

The diagram emphasizes that dependencies must be ready before the stage that needs them. API serves compilation, Launcher and Engine serve runtime, and application and test classes must be present on the right classpaths.

## 15. Practice exercise

Create a small Ant project with JUnit Jupiter:

```text
junit-ant-lab/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── src/main/java/com/example/Calculator.java
└── src/test/java/com/example/CalculatorTest.java
```

Perform the steps:

1. Check the Ant version and ensure the `<junitlauncher>` task is available.
2. Configure Ivy or prepare compatible JUnit Platform JARs.
3. Declare `junit-jupiter-api` for test compile.
4. Declare `junit-jupiter-engine` and `junit-platform-launcher` for test runtime.
5. Create separate paths for test compile and test runtime.
6. Compile the application class into `build/classes`.
7. Compile the test class into `build/test-classes`, with a classpath containing application classes and Jupiter API.
8. Run `CalculatorTest` with `<junitlauncher>` using a classpath containing application classes, test classes, Launcher, and Engine.
9. Enable summary and a report listener to view results.
10. Intentionally remove `junit-jupiter-engine` from the runtime path and observe the error message; restore the dependency and rerun.

### Self-check questions

1. What task does JUnit Platform Launcher perform?
2. Why can `junit-jupiter-api` not replace `junit-jupiter-engine`?
3. When is Vintage Engine needed?
4. How does `ant-junitlauncher.jar` differ from `junit-platform-launcher.jar`?
5. Why must application classes be on the test compile classpath?
6. Which libraries are needed on the classpath to run Jupiter tests?
7. Why should you not assume `javac`'s classpath is automatically used by `junitlauncher`?
8. In what purpose do compile and runtime dependencies differ?
9. If test compilation succeeds but missing engine is reported at runtime, what will you check?
10. Why should the versions of JUnit Jupiter and JUnit Platform modules be aligned?

### Suggested answers

- The Launcher discovers, selects, and orchestrates tests through Test Engines.
- The API provides annotations/assertions for test code; the Engine actually executes Jupiter tests.
- When JUnit 3 or JUnit 4 tests need to be run through the JUnit Platform.
- `ant-junitlauncher.jar` provides the integration task for Ant; `junit-platform-launcher.jar` provides JUnit Platform's Launcher API.
- Because tests may reference compiled application classes.
- At minimum, application classes, test classes, JUnit Platform Launcher, Jupiter engine, and related runtime dependencies.
- Each Ant task has its own classpath; a path must be explicitly configured for the test-running task.
- Compile classpath serves source compilation; runtime classpath serves loading and executing classes at runtime.
- Check the corresponding engine, runtime path, engine/launcher versions, and dependency conflicts.
- Modules from the same release train are developed to be compatible; arbitrarily mixing versions can cause linkage errors such as `NoSuchMethodError`.

## Conclusion

When running JUnit Platform tests from Ant, distinguish API, Launcher, and Test Engine. JUnit API enables compiling test code; Launcher orchestrates the run; an Engine such as Jupiter or Vintage executes the corresponding test type. The Ant `<junitlauncher>` task is the integration with Ant and requires Ant's task library, while the test classpath must still include JUnit Platform Launcher, Engine, application classes, test classes, and runtime dependencies. Clearly separating the test compile classpath and test runtime classpath makes the build easy to understand, catches missing dependencies early, and runs consistently on developer machines and CI.
