# Separating Unit Tests and Integration Tests in the Target Graph

In Apache Ant, build steps are organized into `target`s with dependency relationships. In a Java project, unit tests and integration tests typically share compiled application source code, but have different purposes, data, dependencies, and execution environments. Putting everything into a single target means even a quick check might have to spin up external services, connect to a database, or run a lengthy suite.

Separating the two types of tests into distinct targets gives precise control over the execution graph: the unit test target depends only on application code and required test libraries; the integration test target adds environment preparation and integration dependencies. An aggregate target can call both when the entire test suite needs to run.

## 1. Distinguishing unit tests and integration tests

Unit tests verify a small unit of a program, usually a class or component, with dependencies replaced by stubs, fakes, or mocks where appropriate. The goal is fast, deterministic logic checks with minimal reliance on external environments.

Integration tests verify coordination among multiple components or between the application and external systems, such as a database, message broker, filesystem, HTTP service, or another module. These tests may require configuration, sample data, credentials, containers, or running services.

| Criterion | Unit test | Integration test |
|---|---|---|
| Scope | One unit or one class | Multiple coordinating components |
| Dependencies | Usually substituted or isolated | Usually real dependencies or near-realistic environments |
| Execution time | Usually short | Usually longer |
| Environment | Can run directly on developer machine or CI | May require database, services, or specific configuration |
| Data | Small, independent, easy to recreate | May require fixtures, schemas, or integration data |
| Frequency | Can run after every small change | Usually run in deeper verification stages or on a schedule |

The two types of tests complement each other. Unit tests help pinpoint logic defects close to the fault site; integration tests uncover issues in communication, configuration, schemas, serialization, or how components combine.

## 2. Setting separate source roots and outputs for each test type

A clean way to organize is separating application code, unit tests, and integration tests into distinct source roots:

```text
project/
├── build.xml
├── src/
│   ├── main/java/             # Application code
│   └── test/
│       ├── unit/java/         # Unit tests
│       └── integration/java/  # Integration tests
├── lib/
│   ├── test/                  # JUnit and test libraries
│   └── integration/           # Integration drivers or clients
└── build/
    ├── classes/main/          # Application bytecode
    ├── classes/unit/          # Unit test bytecode
    ├── classes/integration/   # Integration test bytecode
    └── reports/
        ├── unit/
        └── integration/
```

Separating source directories helps Ant pick the right classes for each type of testing. Separating class output directories also prevents a target from accidentally running test classes belonging to the other group.

For example, `src/test/unit/java/com/example/PriceCalculatorTest.java` belongs to unit tests, whereas `src/test/integration/java/com/example/OrderRepositoryIT.java` belongs to integration tests. Both classes may test package `com.example`, yet they are compiled into two different output roots.

## 3. Target graph for the two test types

A typical graph can be organized as follows:

```text
                    compile-main
                    /          \
                   v            v
             compile-unit   compile-integration
                   |            |
                   v            v
              run-unit      prepare-integration
                                |
                                v
                         run-integration

              test-unit       test-integration
                   \             /
                    v           v
                       test-all
```

In an actual buildfile, `run-unit` depends on `compile-unit`; `run-integration` depends on both `compile-integration` and `prepare-integration`. `test-unit` and `test-integration` are explicit entry points for each group; `test-all` aggregates both.

Key organizational principles:

- Both test groups can share the `compile-main` target to compile application code.
- Unit tests do not depend on targets that prepare databases or integration services.
- Integration tests depend on the environment preparation steps they require.
- The aggregate target is invoked only when the user wants to run both groups.
- Each target should have a clear responsibility: compiling, preparing the environment, or running one test group.

Ant processes targets in `depends` before the current target. A dependency target referenced multiple times within the same build run executes only once. Therefore, if both unit and integration tests depend on `compile-main`, Ant does not compile application code twice in the same invocation.

## 4. Creating separate classpaths for each test group

Test code typically needs compiled application classes and JUnit libraries. Integration tests may additionally need database drivers or external service clients.

Example Path declarations:

```xml
<path id="main.compile.classpath">
    <fileset dir="lib">
        <include name="*.jar" />
    </fileset>
</path>

<path id="unit.test.classpath">
    <pathelement location="build/classes/main" />
    <pathelement location="build/classes/unit" />
    <fileset dir="lib/test">
        <include name="*.jar" />
    </fileset>
</path>

<path id="integration.test.classpath">
    <pathelement location="build/classes/main" />
    <pathelement location="build/classes/integration" />
    <fileset dir="lib/test">
        <include name="*.jar" />
    </fileset>
    <fileset dir="lib/integration">
        <include name="*.jar" />
    </fileset>
</path>
```

`main.compile.classpath` provides dependencies to compile the application. `unit.test.classpath` contains application code, unit test code, and testing libraries. `integration.test.classpath` adds libraries needed to connect to external systems.

In real projects, declare exact dependencies per group rather than putting every JAR in the repository on every classpath. An overly broad classpath can cause version conflicts and allow unit tests to accidentally depend on libraries meant only for integration tests.

## 5. Separating compilation targets

The `compile-main` target compiles application code into the shared output root:

```xml
<target name="compile-main">
    <mkdir dir="build/classes/main" />

    <javac
        srcdir="src/main/java"
        destdir="build/classes/main"
        classpathref="main.compile.classpath"
        encoding="UTF-8"
        includeantruntime="false" />
</target>
```

Unit tests compile into a separate output and see application classes:

```xml
<target name="compile-unit" depends="compile-main">
    <mkdir dir="build/classes/unit" />

    <javac
        srcdir="src/test/unit/java"
        destdir="build/classes/unit"
        classpathref="unit.test.classpath"
        encoding="UTF-8"
        includeantruntime="false" />
</target>
```

Integration tests also have a separate compilation target:

```xml
<target name="compile-integration" depends="compile-main">
    <mkdir dir="build/classes/integration" />

    <javac
        srcdir="src/test/integration/java"
        destdir="build/classes/integration"
        classpathref="integration.test.classpath"
        encoding="UTF-8"
        includeantruntime="false" />
</target>
```

Both test compilation targets depend on `compile-main`, but each pulls sources only from its corresponding directory. Consequently, running unit tests does not require compiling integration test classes, and vice versa.

## 6. Running unit tests independently

Ant provides the `junit` task through its JUnit integration. Ensure the Ant version has the corresponding JUnit task and that the JUnit library and its dependencies are on the appropriate classpath.

Example target running unit tests:

```xml
<target name="run-unit" depends="compile-unit">
    <mkdir dir="build/reports/unit" />

    <junit
        fork="true"
        haltonfailure="true"
        printsummary="yes">

        <classpath refid="unit.test.classpath" />
        <formatter type="plain" />

        <batchtest todir="build/reports/unit">
            <fileset dir="src/test/unit/java">
                <include name="**/*Test.java" />
            </fileset>
        </batchtest>
    </junit>
</target>

<target name="test-unit" depends="run-unit" />
```

`batchtest` finds test classes matching the pattern in the source root. JUnit's classpath must contain application classes, unit test classes, and required test libraries. `fork="true"` runs the test suite in a separate JVM, reducing the impact of test JVM state on the Ant process. `haltonfailure="true"` fails the build if any test fails.

When running:

```shell
ant test-unit
```

Ant compiles application code, compiles unit tests, and then runs only classes matching `**/*Test.java`. This target does not depend on integration environment preparation steps.

## 7. Preparing the environment for integration tests

Integration tests may require a database, HTTP service, broker, or fixture data. These prerequisites should be represented as separate targets so integration test dependencies are clearly expressed.

For example, before running tests, check that the environment configuration file exists:

```xml
<property name="integration.config" value="config/integration.properties" />

<target name="prepare-integration">
    <available
        file="${integration.config}"
        property="integration.config.present" />

    <fail
        unless="integration.config.present"
        message="Missing integration configuration: ${integration.config}" />

    <mkdir dir="build/reports/integration" />
</target>
```

This target verifies the configuration is present and prepares the report directory. In an actual project, it can be extended to create schemas, load fixtures, or call scripts that start a test environment. If the database or service is provisioned by CI, the target can verify endpoints or connection configuration rather than starting services itself.

Do not place integration preparation steps inside `compile-main` or `compile-unit`. Doing so forces compilation and unit test targets to depend on external environments even though they do not need them.

## 8. Running integration tests independently

The integration test execution target depends on both compilation and environment preparation:

```xml
<target name="run-integration"
        depends="compile-integration,prepare-integration">

    <junit
        fork="true"
        haltonfailure="true"
        printsummary="yes">

        <classpath refid="integration.test.classpath" />
        <sysproperty
            key="integration.config"
            value="${integration.config}" />
        <formatter type="plain" />

        <batchtest todir="build/reports/integration">
            <fileset dir="src/test/integration/java">
                <include name="**/*IT.java" />
            </fileset>
        </batchtest>
    </junit>
</target>

<target name="test-integration" depends="run-integration" />
```

Classes with the `IT` suffix are selected separately via the `**/*IT.java` pattern. The `integration.config` system property is passed to the test JVM so test code knows the connection configuration file.

Example reading configuration in a test:

```java
public class OrderRepositoryIT {
    @org.junit.Test
    public void canReadPersistedOrder() {
        String config = System.getProperty("integration.config");
        if (config == null) {
            throw new IllegalStateException("Missing integration.config");
        }

        // Read connection configuration and verify repository interaction.
    }
}
```

The snippet only illustrates receiving configuration. Real tests need to initialize and close connections, prepare data, and clean up fixtures according to the testing framework's lifecycle.

When running:

```shell
ant test-integration
```

Ant compiles application code, compiles integration tests, verifies configuration, and runs `*IT` classes. If the preparation step fails, the test execution target is not run.

## 9. Creating an aggregate target without making unit tests depend on integration tests

Targets can be created to run each group or run all:

```xml
<target name="test-all" depends="test-unit,test-integration" />
```

Invocation commands have distinct meanings:

```shell
# Quickly run unit tests
ant test-unit

# Run only integration tests
ant test-integration

# Run both groups
ant test-all
```

Do not set `test-integration` as a dependency of `test-unit` if the goal is to keep unit tests fast and independent. Similarly, the `compile-main` target should not depend on a database preparation target.

In a project, the default target might be `test-unit` or `compile`, depending on the team's workflow. Integration tests can still be invoked directly or placed in a CI pipeline at a deeper verification stage.

## 10. Understanding dependency order and failure behavior

Ant processes targets in the `depends` attribute before executing the current target's body. The dependency list is processed in declared order; a target that has already run in the same invocation will not run again.

Example:

```xml
<target name="test-integration"
        depends="compile-integration,prepare-integration,run-integration" />
```

When invoking `ant test-integration`, Ant processes `compile-integration`, then `prepare-integration`, then `run-integration`. If `prepare-integration` fails, subsequent steps are not executed.

The `if` and `unless` conditions on a target control only that target's body. Dependencies are still processed before Ant evaluates the condition. Therefore, if `unless="skip.integration"` is placed on a parent aggregate target whose dependencies are meant to be skipped, those dependencies may still run. With unit tests and integration tests, creating two explicit entry targets is usually clearer than relying on a conditional flag on a parent target.

Another point to note is that target dependencies are not a `finally` block. If integration tests fail, a teardown target placed after it in the dependency list may not execute. For services that must reliably stop after tests, use the testing framework's teardown mechanism, a wrapper script with finally handling, or a CI pipeline with an always-executed cleanup step. Do not assume Ant automatically runs remaining dependencies after a target fails.

## 11. Test data and independence between the two groups

Unit tests and integration tests should have their own data suited to their scope.

For unit tests:

- Create small data directly inside tests or use simple fixtures.
- Avoid depending on a database running on a developer's machine.
- Use mocks/fakes for external systems when the goal is to verify a single class's logic.
- Ensure each test can run independently and in any order.

For integration tests:

- Use a dedicated test database/schema or namespace.
- Initialize data before checking and clean up data afterward.
- Put endpoints, credentials, and environment configuration into properties or configuration files, not hardcoded in source code.
- Ensure repeated test runs do not depend on data left over from previous runs.
- Set reasonable timeouts for network operations or services that might hang.

If a utility class is shared by both groups, it can be placed in a shared test source root and that source root's output added to both classpaths. However, keep the boundary clear: unit tests should not accidentally pull in integration dependencies just because a shared utility class imports them.

## 12. Complete buildfile example

The buildfile below illustrates a separated target structure. Assume JUnit and test dependencies are placed in `lib/test`, while integration drivers reside in `lib/integration`.

```xml
<project name="separated-tests" default="test-unit">

    <property name="main.src" value="src/main/java" />
    <property name="unit.src" value="src/test/unit/java" />
    <property name="integration.src" value="src/test/integration/java" />

    <property name="main.classes" value="build/classes/main" />
    <property name="unit.classes" value="build/classes/unit" />
    <property name="integration.classes" value="build/classes/integration" />
    <property name="integration.config" value="config/integration.properties" />

    <path id="main.compile.classpath">
        <fileset dir="lib">
            <include name="*.jar" />
        </fileset>
    </path>

    <path id="unit.test.classpath">
        <pathelement location="${main.classes}" />
        <pathelement location="${unit.classes}" />
        <fileset dir="lib/test">
            <include name="*.jar" />
        </fileset>
    </path>

    <path id="integration.test.classpath">
        <pathelement location="${main.classes}" />
        <pathelement location="${integration.classes}" />
        <fileset dir="lib/test">
            <include name="*.jar" />
        </fileset>
        <fileset dir="lib/integration">
            <include name="*.jar" />
        </fileset>
    </path>

    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile-main">
        <mkdir dir="${main.classes}" />
        <javac srcdir="${main.src}"
               destdir="${main.classes}"
               classpathref="main.compile.classpath"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="compile-unit" depends="compile-main">
        <mkdir dir="${unit.classes}" />
        <javac srcdir="${unit.src}"
               destdir="${unit.classes}"
               classpathref="unit.test.classpath"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="compile-integration" depends="compile-main">
        <mkdir dir="${integration.classes}" />
        <javac srcdir="${integration.src}"
               destdir="${integration.classes}"
               classpathref="integration.test.classpath"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="run-unit" depends="compile-unit">
        <mkdir dir="build/reports/unit" />
        <junit fork="true" haltonfailure="true" printsummary="yes">
            <classpath refid="unit.test.classpath" />
            <formatter type="plain" />
            <batchtest todir="build/reports/unit">
                <fileset dir="${unit.src}">
                    <include name="**/*Test.java" />
                </fileset>
            </batchtest>
        </junit>
    </target>

    <target name="test-unit" depends="run-unit" />

    <target name="prepare-integration">
        <available file="${integration.config}"
                   property="integration.config.present" />
        <fail unless="integration.config.present"
              message="Missing integration configuration: ${integration.config}" />
        <mkdir dir="build/reports/integration" />
    </target>

    <target name="run-integration"
            depends="compile-integration,prepare-integration">
        <junit fork="true" haltonfailure="true" printsummary="yes">
            <classpath refid="integration.test.classpath" />
            <sysproperty key="integration.config"
                         value="${integration.config}" />
            <formatter type="plain" />
            <batchtest todir="build/reports/integration">
                <fileset dir="${integration.src}">
                    <include name="**/*IT.java" />
                </fileset>
            </batchtest>
        </junit>
    </target>

    <target name="test-integration" depends="run-integration" />
    <target name="test-all" depends="test-unit,test-integration" />

</project>
```

Some usage commands:

```shell
# Run default: unit tests only
ant

# Run unit tests only
ant test-unit

# Run integration tests only (requires environment and config file)
ant test-integration

# Run both groups
ant test-all

# Delete old outputs and reports
ant clean
```

The example using `junit` assumes Ant's JUnit integration is ready and required JUnit JARs are in the referenced directories. Depending on the Ant/JUnit version, install the right task adapter and compatible JUnit version. Integration test code also needs an already-provisioned database or service; the target checking the configuration file does not start those services automatically.

## 13. Common errors when organizing the test graph

| Symptom | Common cause | Resolution |
|---|---|---|
| Running unit tests still makes Ant prepare the database | Unit target depends on integration target or wrong aggregate target | Remove integration dependencies from the unit branch |
| Unit tests also run integration test classes | Both groups share a source directory and selection pattern is too broad | Separate source roots or use distinct includes like `*Test.java` and `*IT.java` |
| Integration tests cannot find drivers or clients | Missing JARs on integration classpath | Add dependencies to `integration.test.classpath` |
| Test compilation cannot find application classes | Classpath missing `compile-main` output | Add `${main.classes}` to test classpath |
| Tests run but cannot find configuration | File not prepared or property not passed to test JVM | Put verification in `prepare-integration` and pass `<sysproperty>` |
| Running `test-all` repeats compile-main | Targets use invocations or build configs not in the same invocation | Wire branches to the same `compile-main` dependency; Ant runs each target once per invocation |
| Leftover data makes the next test run fail | Fixtures not cleaned or tests share schema | Create isolated data and clean up in framework/CI |
| Service stays running after integration test failure | Cleanup modeled as a dependency placed after tests | Use framework finally/teardown or guaranteed cleanup in CI |
| Setting `unless` on parent target still runs dependencies | Ant processes dependencies before evaluating the parent target's condition | Use separate targets for explicit group calls or put conditions on the exact steps to control |

When debugging, inspect which target was invoked and trace `depends` edges from the requested target. Then check the source root, output root, classpath, and environment prerequisites of the corresponding test group. A clear graph helps pinpoint why an unintended step executed.

## 14. Process for designing a test graph

When separating unit tests and integration tests in Ant, you can proceed in the following sequence:

1. Classify test classes by required dependencies and environment.
2. Create separate source roots and class outputs for unit tests and integration tests.
3. Build a shared `compile-main` target to compile the application.
4. Create separate compile and run targets for each group, with the minimal required classpath.
5. Put environment verification or preparation steps on the integration test branch.
6. Create explicit entry targets `test-unit`, `test-integration`, and an aggregate target `test-all`.
7. Pick a default target suitable for the development loop; leave integration tests to be invoked explicitly when the environment is ready.
8. Establish rules for fixture creation and cleanup so tests can run repeatedly.

The target graph should accurately reflect the real cost and dependencies of each type of testing. Unit tests only need application code plus test libraries; integration tests have additional preparation steps and external dependencies. When the two branches are properly separated and combined via an aggregate target, Ant can run fast tests daily while still supporting a full integration check when needed.
