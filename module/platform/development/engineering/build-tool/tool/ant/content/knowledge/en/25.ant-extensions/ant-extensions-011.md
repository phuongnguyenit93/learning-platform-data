# Testing Custom Tasks and Buildfiles with AntUnit or a Java Test Suite

> **Topic:** Build Tool Ant → Extending Ant  
> **Focus:** Designing and running tests for custom tasks written in Java, as well as targets and workflows in `build.xml`; choosing between AntUnit and Java testing frameworks such as JUnit.

## 1. Why Does Build Code Also Need Testing?

An Ant buildfile is a program declaring `target`s, `task`s, dependencies, properties, and file operations. Custom tasks are Java code loaded by Ant to extend the XML DSL. When they malfunction, the result can be a release package missing files, wrong paths, artifacts containing stale data, or a CI pipeline reporting success despite a broken product.

A successful `ant package` command **does not by itself prove** that the produced package is correct. Tests must verify observable outcomes:

- **Valid inputs:** the task accepts attributes/nested elements properly, reads and writes the right paths, and handles Unicode and optional configurations.
- **Invalid inputs:** missing required attributes, invalid paths, or bad data must lead to a meaningful `BuildException`.
- **Target behavior:** dependencies run properly, the right files/directories are created, the right contents are packaged, and `clean` removes outputs accurately.
- **Repeatability:** running multiple times does not generate leftover junk data and does not depend on test execution order.
- **Automation outcomes:** when an assertion fails, the test command must return a non-zero exit code so CI stops.

You should test at two levels: the logic of the **Java custom task** and the behavioral contract of the **Ant buildfile**. Each level has its own suitable tool.

## 2. Choosing AntUnit or a Java Testing Framework?

| Criterion | AntUnit | JUnit / TestNG or Equivalent Java Test Suite |
|---|---|---|
| Unit under test | Targets in XML; files/directories, properties, logs, task side effects | Classes, methods, edge cases, and exceptions in Java |
| Authoring style | XML with targets prefixed by `test` and AntUnit assertions | Java with `@Test`, assertions, and fixtures |
| Setup | Ant and the AntUnit library (Antlib) | Ant API, Java framework, appropriate test engine/runner |
| Strengths | Close to how users actually run Ant; tests coordination of tasks and targets | Precisely checks values, branches, exceptions, and complex logic |
| Common limitations | Hard to express complex Java checks; easily affected by file/property state | Must manually construct a `Project` or load a buildfile to test the Ant lifecycle |
| Best suited for | Buildfile integration tests, task registration, outputs, packaging workflows | Unit testing custom tasks and detailed error cases |

**Practical strategy:** write JUnit tests for Java logic; use AntUnit for key scenarios going through XML just like how users invoke builds. If a project only needs to verify Ant behavior and does not want to add Java tests, AntUnit can cover most requirements.

AntUnit is a standalone Antlib, not a default task set always bundled in Ant. With **AntUnit 1.5.0**, the running Ant version must be **1.10.13** or higher. The examples below use JDK **11+** due to `String.isBlank()` and `Files.writeString()`; use JDK 17 or 21 if available in your environment.

## 3. How AntUnit Testing Works

An AntUnit test file is still a regular XML `<project>`. AntUnit reads that file, locates targets whose names start with `test`, and for each test executes:

1. `setUp`, if present;
2. the `test...` target, along with any targets it `depends` on;
3. `tearDown`, if present, even if the test fails.

Minimal example:

```xml
<project xmlns:au="antlib:org.apache.ant.antunit">
    <target name="setUp">
        <delete file="result.txt" quiet="true"/>
    </target>

    <target name="testTouchCreatesFile">
        <au:assertFileDoesntExist file="result.txt"/>
        <touch file="result.txt"/>
        <au:assertFileExists file="result.txt"/>
    </target>

    <target name="tearDown">
        <delete file="result.txt" quiet="true"/>
    </target>
</project>
```

The two most important assertions here are `assertFileExists` and `assertFileDoesntExist`. `assertTrue` can also take an Ant condition such as `<equals>`, `<available>`, or `<contains>` to test arbitrary conditions.

AntUnit distinguishes:

- **Failure:** an assertion fails, throwing `AssertionFailedException`.
- **Error:** the test throws another exception, including an unexpected `BuildException`.
- **Expected failure:** wrap the call expected to fail inside `<au:expectFailure>...</au:expectFailure>`; the test passes only if the enclosed command actually throws `BuildException`.

Note: AntUnit creates a project for the test file; do not treat Ant properties like variables that can be freely mutated across targets. Ant properties are essentially immutable once set. Use isolated fixtures, distinct property names, and clean up temporary outputs for each test.

## 4. End-to-End Example: Custom Task Creating a Banner File

Suppose a project needs a `writebanner` task that writes a UTF-8 message line to a file and creates parent directories if they do not exist. The buildfile compiles the task, runs it, and packages the result into a ZIP file. We will test both the Java class and the Ant targets.

Project structure:

```text
ant-testing-demo/
├── build.xml
├── lib/
│   ├── ant-antunit-1.5.0.jar
│   └── junit/                         # JUnit Jupiter/Platform JARs and dependencies
├── src/
│   ├── main/java/demo/ant/
│   │   └── WriteBannerTask.java
│   └── test/java/demo/ant/
│       └── WriteBannerTaskTest.java
├── test/
│   └── ant/
│       └── buildfile-test.xml
├── build/                             # generated during runs; exclude from Git
└── reports/                           # test results
```

Place `ant-antunit-1.5.0.jar` from the Apache AntUnit release into `lib/`. The JUnit 5 tests use a compatible set of matching-version JARs in `lib/junit/`: Jupiter API and engine, JUnit Platform commons/engine/launcher, and dependencies such as OpenTest4J and API Guardian. JUnit libraries are not bundled with Ant by default.

### 4.1. Writing the Java Custom Task

File `src/main/java/demo/ant/WriteBannerTask.java`:

```java
package demo.ant;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;

public final class WriteBannerTask extends Task {
    private File output;
    private String message;

    // Ant maps the "output" attribute to this setter.
    public void setOutput(File output) {
        this.output = output;
    }

    // Ant maps the "message" attribute to this setter.
    public void setMessage(String message) {
        this.message = message;
    }

    @Override
    public void execute() throws BuildException {
        if (output == null) {
            throw new BuildException("Attribute 'output' is required");
        }
        if (message == null || message.isBlank()) {
            throw new BuildException("Attribute 'message' must not be blank");
        }

        Path target = output.toPath();
        try {
            Path parent = target.getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }
            Files.writeString(
                target,
                message + System.lineSeparator(),
                StandardCharsets.UTF_8
            );
        } catch (IOException ex) {
            throw new BuildException("Cannot write banner to " + target, ex);
        }
    }
}
```

Contracts that can be tested directly on this class:

1. Given both `output` and `message`, creates the file with the exact UTF-8 content.
2. Missing `output` or blank `message` throws `BuildException`.
3. Missing multi-level parent directories are created automatically.
4. If writing the file encounters an I/O error, propagates the error via `BuildException` so Ant marks the build as failed.

These are **behaviors** to assert, rather than merely checking that `execute()` was invoked.

### 4.2. Writing `build.xml` to Register the Task and Package

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-testing-demo" default="package" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="reports.dir" location="reports"/>

    <!-- Compile custom task against the Ant API of the running Ant version. -->
    <target name="compile-task">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               release="11"
               includeantruntime="false">
            <classpath>
                <pathelement location="${ant.home}/lib/ant.jar"/>
            </classpath>
        </javac>
    </target>

    <target name="register-task" depends="compile-task">
        <taskdef name="writebanner"
                 classname="demo.ant.WriteBannerTask">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </taskdef>
    </target>

    <target name="generate" depends="register-task">
        <mkdir dir="${dist.dir}"/>
        <writebanner output="${dist.dir}/banner.txt"
                     message="Hello Ant"/>
    </target>

    <target name="package" depends="generate">
        <zip destfile="${dist.dir}/bundle.zip">
            <fileset dir="${dist.dir}" includes="banner.txt"/>
        </zip>
    </target>

    <!-- Run AntUnit: AntUnit JAR must be provided via -lib. -->
    <target name="test-antunit">
        <mkdir dir="${reports.dir}/antunit"/>
        <au:antunit xmlns:au="antlib:org.apache.ant.antunit"
                    failOnError="true">
            <fileset dir="test/ant" includes="*-test.xml"/>
            <au:plainlistener/>
            <au:xmllistener todir="${reports.dir}/antunit"/>
        </au:antunit>
    </target>

    <!-- JUnit 5: compile test classes with Ant API + JUnit libraries. -->
    <target name="compile-java-tests" depends="compile-task">
        <mkdir dir="${test.classes.dir}"/>
        <javac srcdir="src/test/java"
               destdir="${test.classes.dir}"
               release="11"
               includeantruntime="false">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${ant.home}/lib/ant.jar"/>
                <fileset dir="lib/junit" includes="*.jar"/>
            </classpath>
        </javac>
    </target>

    <!-- junitlauncher requires ant-junitlauncher.jar in the Ant runtime. -->
    <target name="test-java" depends="compile-java-tests">
        <mkdir dir="${reports.dir}/junit"/>
        <junitlauncher haltOnFailure="true" printSummary="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
                <pathelement location="${ant.home}/lib/ant.jar"/>
                <fileset dir="lib/junit" includes="*.jar"/>
            </classpath>
            <test name="demo.ant.WriteBannerTaskTest"
                  outputDir="${reports.dir}/junit">
                <listener type="legacy-plain"/>
                <listener type="legacy-xml"/>
            </test>
        </junitlauncher>
    </target>

    <target name="test" depends="test-antunit,test-java"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
```

Important details to note:

- `<javac>` needs to see the Ant API (here obtained from `ant.jar` of the current Ant installation); `includeantruntime="false"` avoids relying on Ant's implicit runtime classpath.
- `<taskdef>` registers the XML name `writebanner` for the compiled Java class. A missing class or classpath will fail task registration.
- `package` depends on `generate`, `generate` depends on `register-task`, and `register-task` depends on `compile-task`. Running `ant package` executes the full chain needed.
- `reports/` is separated from `build/` so testing the `clean` target does not delete reports currently being written by AntUnit.
- `test` has two test branches. `failOnError="true"` and `haltOnFailure="true"` ensure test failures are not turned into a successful build.

## 5. Testing the Buildfile with AntUnit

Create `test/ant/buildfile-test.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="buildfile-tests"
         basedir="../.."
         xmlns:au="antlib:org.apache.ant.antunit">

    <!-- Start each test with clean output without deleting reports. -->
    <target name="setUp">
        <delete dir="${basedir}/build/dist" quiet="true"/>
        <delete dir="${basedir}/build/unpacked" quiet="true"/>
    </target>

    <target name="tearDown">
        <delete dir="${basedir}/build/dist" quiet="true"/>
        <delete dir="${basedir}/build/unpacked" quiet="true"/>
    </target>

    <!-- Verify compile -> taskdef -> generate -> zip coordination. -->
    <target name="testPackageCreatesExpectedArtifacts">
        <ant antfile="${basedir}/build.xml"
             target="package"
             inheritAll="false"/>

        <au:assertFileExists file="${basedir}/build/dist/banner.txt"/>
        <au:assertFileExists file="${basedir}/build/dist/bundle.zip"/>

        <loadfile srcFile="${basedir}/build/dist/banner.txt"
                  property="banner.content"
                  encoding="UTF-8"/>
        <au:assertTrue>
            <contains string="${banner.content}" substring="Hello Ant"/>
        </au:assertTrue>

        <unzip src="${basedir}/build/dist/bundle.zip"
               dest="${basedir}/build/unpacked"/>
        <au:assertFileExists file="${basedir}/build/unpacked/banner.txt"/>
    </target>

    <!-- Task must reject configuration missing required attribute. -->
    <target name="testWriteBannerRejectsMissingMessage">
        <ant antfile="${basedir}/build.xml"
             target="compile-task"
             inheritAll="false"/>

        <taskdef name="writebanner"
                 classname="demo.ant.WriteBannerTask">
            <classpath>
                <pathelement location="${basedir}/build/classes"/>
            </classpath>
        </taskdef>

        <au:expectFailure>
            <writebanner output="${basedir}/build/dist/invalid.txt"/>
        </au:expectFailure>
        <au:assertFileDoesntExist
            file="${basedir}/build/dist/invalid.txt"/>
    </target>

    <!-- clean must remove both files and directories generated by the build. -->
    <target name="testCleanRemovesBuildOutputs">
        <ant antfile="${basedir}/build.xml"
             target="package"
             inheritAll="false"/>
        <au:assertFileExists file="${basedir}/build/dist/bundle.zip"/>

        <ant antfile="${basedir}/build.xml"
             target="clean"
             inheritAll="false"/>
        <au:assertFileDoesntExist file="${basedir}/build/dist/bundle.zip"/>
        <au:assertFileDoesntExist file="${basedir}/build/classes"/>
    </target>
</project>
```

**Path explanation:** the test file resides in `test/ant/`, so `basedir="../.."` sets the Ant project root to the example's root directory. When invoking `build.xml`, the `antfile` attribute points explicitly to the main buildfile. `inheritAll="false"` prevents leaking properties from the test project into the project under test.

**Scenario explanation:** the first test verifies the content inside both the text file *and* the ZIP, instead of merely checking the exit code. The second test proves a configuration missing `message` is actually rejected. The last test ensures `clean` clears build outputs. All three scenarios use `setUp`/`tearDown` to isolate side effects across tests.

Command to run from the project directory:

```bash
ant -version
ant -lib lib/ant-antunit-1.5.0.jar -f build.xml test-antunit
```

If AntUnit is already installed in `ANT_HOME/lib`, `-lib` is normally unnecessary; however, explicitly providing the JAR on the command line helps reproduce the environment. The `-lib` path can point to a directory of JARs rather than a single JAR file.

AntUnit prints the number of tests run, failures, and errors, and writes XML reports to `reports/antunit/`. A proper pipeline must fail when assertions fail; do not add error-ignoring settings to the main test target.

### 5.1. Useful Assertions and Testing Utilities

| AntUnit Tool | Purpose |
|---|---|
| `au:assertTrue` / `au:assertFalse` | Assert an Ant condition is true/false |
| `au:assertFileExists` / `au:assertFileDoesntExist` | Verify filesystem presence |
| `au:assertPropertySet` / `au:assertPropertyEquals` | Inspect properties |
| `au:assertFilesMatch` / `au:assertFilesDiffer` | Compare output files against expected fixtures |
| `au:expectFailure` | Verify an operation actually throws `BuildException` |
| `au:logcapturer` + `au:assertLogContains` | Inspect Ant logs when logging is part of the contract |
| `au:plainlistener` / `au:xmllistener` | Print human-readable results or produce CI reports |

Do not turn logs into the primary criterion if you can assert concrete files, data, or exceptions. In particular, `echo` can print a "success" message even when the artifact is wrong.

Example assertion using nested conditions:

```xml
<au:assertTrue>
    <available file="build/dist/bundle.zip"/>
</au:assertTrue>

<au:assertFalse>
    <equals arg1="debug" arg2="release"/>
</au:assertFalse>
```

`<au:expectFailure>` verifies that the task *failed*, without inherently asserting the exact error message. To check exception details (message/cause), use Java tests.

## 6. Testing Custom Tasks with JUnit 5

JUnit lets you exercise Java classes directly without writing an XML target for every branch. Each test should get a fresh `Project` and its own temporary files so tests can run independently.

Create `src/test/java/demo/ant/WriteBannerTaskTest.java`:

```java
package demo.ant;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class WriteBannerTaskTest {

    @TempDir
    Path tempDir;

    private WriteBannerTask newTask() {
        Project project = new Project();
        project.init();

        WriteBannerTask task = new WriteBannerTask();
        task.setProject(project);
        task.setTaskName("writebanner");
        return task;
    }

    @Test
    void createsParentsAndWritesUtf8Text() throws IOException {
        Path output = tempDir.resolve("nested/banner.txt");
        WriteBannerTask task = newTask();
        task.setOutput(output.toFile());
        task.setMessage("Xin chào Ant");

        task.execute();

        assertTrue(Files.isRegularFile(output));
        assertEquals(
            "Xin chào Ant" + System.lineSeparator(),
            Files.readString(output, StandardCharsets.UTF_8)
        );
    }

    @Test
    void rejectsMissingOutput() {
        WriteBannerTask task = newTask();
        task.setMessage("Hello");

        BuildException ex = assertThrows(
            BuildException.class,
            task::execute
        );

        assertTrue(ex.getMessage().contains("output"));
    }

    @Test
    void rejectsBlankMessageWithoutCreatingFile() {
        Path output = tempDir.resolve("should-not-exist.txt");
        WriteBannerTask task = newTask();
        task.setOutput(output.toFile());
        task.setMessage("   ");

        BuildException ex = assertThrows(
            BuildException.class,
            task::execute
        );

        assertTrue(ex.getMessage().contains("message"));
        assertFalse(Files.exists(output));
    }
}
```

Key takeaways:

- `new Project().init()` provides an Ant context for the custom task; each test receives a separate project.
- `@TempDir` creates an isolated temporary path, avoiding mutating real repository data and reducing interference between runs.
- `assertThrows` forces the Java test to verify the **exact exception type**; you can also assert the message or cause to ensure errors are helpful.
- `assertEquals` verifies exact UTF-8 decoded text and OS-specific line separators; this check goes deeper than asserting "the file exists".

### 6.1. Running JUnit from Ant

The `build.xml` example in section 4 already includes two targets:

- `compile-java-tests`: compiles Java tests, loading `build/classes`, `ant.jar`, and JUnit libraries in `lib/junit/`.
- `test-java`: invokes `<junitlauncher>`, runs `demo.ant.WriteBannerTaskTest`, outputs plain/XML reports, and fails the build if tests fail.

Ensure the Ant distribution has `ant-junitlauncher.jar` in `ANT_HOME/lib` or provide that JAR to Ant via `-lib`. `<junitlauncher>` only orchestrates; JUnit Platform along with the Jupiter engine actually discovers and executes `@Test` methods. Missing JARs can lead to classloading errors or missing test engines.

Run Java tests alone:

```bash
ant -f build.xml test-java
```

Or run both suites:

```bash
ant -lib lib/ant-antunit-1.5.0.jar -f build.xml test
```

This is a self-contained example: to run it in practice, you must create the files shown above and supply compatible JUnit JARs. Ant/JUnit does not automatically download dependencies just because they appear in a `<fileset>`.

### 6.2. Testing an Entire Buildfile from Java

A Java framework can also load an XML buildfile through Ant's API. This is useful when checking complex values, large fixture data, or assertions that are awkward to express in AntUnit:

```java
import java.io.File;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.ProjectHelper;

Project project = new Project();
project.init();
ProjectHelper.configureProject(project, new File("build.xml"));
project.executeTarget("package");

// Next, use the Java framework's assertions to inspect
// bundle.zip, banner.txt, or Project state.
```

The snippet shows the basic mechanism. In real tests, use a copy of the buildfile in a fixture directory or configure separate output paths: running `package` directly against the project's working directory can create or delete real artifacts. Each test must create a fresh project because Ant properties and references carry state.

In older Ant ecosystems, some projects also use `org.apache.tools.ant.BuildFileTest` (from `ant-testutil`, often combined with JUnit 3/4). For new projects, tests using `Project`/`ProjectHelper` or AntUnit are usually clearer; there is no need to switch frameworks just to verify a few output files.

## 7. Designing Valuable Fixtures and Test Cases

A solid test suite covers both the *happy path* and *failure paths*. Use the following table to analyze other custom tasks, such as tasks for checking licenses, generating sources, copying resources, or packaging modules.

| Scenario | Input Data | Reliable Assertions |
|---|---|---|
| Valid configuration | Complete attributes, temporary file path | File created; content accurate; target succeeds |
| Missing required attribute | Omit `output` or `message` | `BuildException`; no output created |
| Unicode content | String with Vietnamese diacritics and special characters | Read file as UTF-8, compare exact match |
| Missing parent directories | Destination nested multiple levels deep | Task creates directories and file automatically |
| Packaging | Run `package` target | ZIP exists and contains expected entries |
| Cleaning data | Run `package` then `clean` | Build outputs disappear, source files remain intact |
| Repeatability | Run target twice under identical conditions | No extra files or stale data left behind |
| I/O error | Unwritable destination, unreadable source | Appropriate exception; no false success |
| Custom properties | Invoke with `-D...` or fixture properties file | Target selects right config; no dependency on leftover properties |

Specifically for Ant:

1. **Separate output directories.** Tests must not delete learner/project sources or data. Use `build/test-output`, `@TempDir`, or copied fixtures.
2. **Clean before and after tests.** `setUp` protects against previous runs; `tearDown` minimizes side effects when a test fails. Do not delete reports currently being written by the runner.
3. **No order dependencies.** Do not assume `testA` always runs before `testB`. Each test creates the data it needs.
4. **Watch out for immutable properties.** Do not try to "overwrite" with `<property>` expecting a new value; use a new project or separate test file if a different property state is needed.
5. **Do not rely on clocks or network.** For targets checking timestamps, timestamp resolution varies across filesystems; control fixtures deterministically instead of sleeping for an arbitrary interval.
6. **Inspect real artifacts.** Asserting file existence is the bare minimum; when needed, verify contents, checksums, ZIP/JAR entry lists, or key manifests.
7. **Do not run in parallel on a shared build directory.** If CI runs jobs concurrently, give each job its own workspace/output directory or use isolated project/test fixtures.

A testing flow might look like this:

```mermaid
flowchart TD
    A["Change build.xml or custom task"] --> B["Compile custom task"]
    B --> C["JUnit: verify Java logic"]
    B --> D["AntUnit: invoke XML targets and assert artifacts"]
    C --> E{"All tests pass?"}
    D --> E
    E -->|Yes| F["Allow next package/publish step"]
    E -->|No| G["Stop CI and archive reports + logs"]
```

## 8. Distinguishing Assertion Failures from Build Errors

Suppose an AntUnit test expects `bundle.zip` to be created:

- `au:assertFileExists` cannot find the file → **failure**: the target ran, yet the output contract was not met.
- `<taskdef>` cannot find the Java class → **error**: environment/classpath or implementation is broken.
- The custom task intentionally throws `BuildException` for missing `message`, yet the test did not wrap it in `expectFailure` → test **error**.
- That same call wrapped in `expectFailure` actually throws `BuildException` → test **passes**.
- A test only runs `<echo message="ok"/>` without asserting anything → potential **false pass**; it has not proven the output is correct.

This distinction helps narrow down fixes: fix the assertion/expectation, fix the task itself, or fix the test execution configuration.

In Java frameworks, `assertThrows` and `assertEquals` express expectations explicitly. An unexpected error or mismatched value fails the test, and `junitlauncher`'s `haltOnFailure` propagates that result to Ant.

## 9. Integrating Tests into the Release Pipeline

Suggested pipeline order:

```text
Checkout + JDK + Ant
        |
        v
Prepare AntUnit / JUnit dependencies
        |
        v
ant -lib lib/ant-antunit-1.5.0.jar test
        |
        +-- test-antunit --> reports/antunit/*.xml
        |
        +-- test-java ----> reports/junit/*.xml
        |
        v
Only when exit code = 0 proceed to package/publish
```

If the pipeline already ran the `test` target, there is no need to re-run `package` purely for testing: the AntUnit tests in the example already executed `package` against the fixture. However, for the official release step, run `package` again in a clean environment with release parameters, and verify the artifact before uploading.

**Failure-gating rule:** never set `failOnError="false"` on AntUnit or `haltOnFailure="false"` on JUnit and ignore the failure property. If you deliberately collect all reports before failing, a final target must check `errorProperty`/`failureProperty` and call `<fail>` when errors occurred. CI must rely on the **exit code**, not merely grep for `BUILD SUCCESSFUL` in logs.

XML reports can be parsed by CI tools as JUnit XML. Report paths should live outside directories that a `clean` test might delete, and reports should be collected even when the build fails.

## 10. Common Errors and Root-Cause Identification

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Problem: failed to create task or type antunit` | AntUnit Antlib not loaded | Check the JAR and `-lib` / `ANT_HOME/lib`, then check the `antlib:org.apache.ant.antunit` namespace |
| `ClassNotFoundException: demo.ant.WriteBannerTask` | Task not compiled or wrong `taskdef` classpath | Check `compile-task`, `build/classes` location, and `classname` |
| No tests executed | File pattern mismatch or target names do not start with `test` | Check `includes="*-test.xml"`, `test...` names, and listeners |
| Test passes alone but fails in full suite | Shared temp data/properties or order dependency | Isolate fixtures, create fresh projects, minimize global state |
| File assertion fails even though build ran | Wrong `basedir`, target outputs file to another path | Log normalized paths and check files by absolute path |
| `junitlauncher` cannot find test engine | Missing Jupiter Engine/Platform or mismatched JARs | Include the full set of compatible JUnit JARs and dependencies on the classpath |
| Java tests report missing `org.apache.tools.ant.*` | Compile/runtime classpath lacks Ant API | Add appropriate `ant.jar`, avoiding mixing multiple Ant versions |
| CI stays green despite assertion failures | Runner ignoring errors or unhandled failure properties | Enable fail/halt or use `<fail>` in a final target |
| `clean` test deletes reports | Reports written inside a build directory deleted by test | Move reports to an independent `reports/` directory |

When errors happen, look at the **first point of failure**: `taskdef`/classpath, compilation, XML parsing, target invocation, assertion, or formatter. Each requires a different fix.

## 11. Extended Practice Exercises

Starting from the constructed example, complete the following in order:

1. Add an `uppercase` attribute (`boolean`, default `false`) to `WriteBannerTask`; write a Java test verifying output text is uppercased when enabled.
2. Add an AntUnit test calling the `generate` target and proving it creates only `banner.txt` without creating `bundle.zip` yet.
3. Add a test verifying the ZIP does not contain a temporary `debug.txt` file, even if that file appears in the development directory.
4. Write negative-path tests for when `message` contains only spaces. Confirm the Java test catches `BuildException` and the AntUnit test uses `expectFailure`.
5. Deliberately change `includes="banner.txt"` to a wrong name in the `package` target's `<fileset>`, run `test`, and explain which assertion catches the regression.
6. Separate output/report paths for two concurrent CI jobs, ensuring neither test suite depends on the other job's state.

**Completion criteria:** every behavioral change has repeatable tests; negative tests fail if validation is removed; artifact tests fail if the ZIP lacks expected content; `ant ... test` returns a non-zero exit code on failure and reports pinpoint the broken case.

## 12. References

- [Apache AntUnit — documentation, `antunit` mechanism, and examples](https://ant.apache.org/antlibs/antunit/)
- [Apache Ant — Tutorial: Writing Tasks](https://ant.apache.org/manual/tutorial-writing-tasks.html)
- [Apache Ant — Tutorial: Tasks using Properties, Filesets & Paths](https://ant.apache.org/manual/tutorial-tasks-filesets-properties.html)
- [Apache Ant — `junitlauncher` for JUnit 5](https://ant.apache.org/manual/Tasks/junitlauncher.html)
- [Apache Ant — `junit` for JUnit 3/4](https://ant.apache.org/manual/Tasks/junit.html)

These examples illustrate how to organize an extensible test suite: **JUnit verifies custom task logic, while AntUnit verifies how tasks and the buildfile work together to produce the right artifacts**.
