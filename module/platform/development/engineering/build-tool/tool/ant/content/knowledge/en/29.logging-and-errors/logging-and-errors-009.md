# Distinguishing Child Tool Failures, Test Failures, and Packaging Failures in Apache Ant

When running a build with **Apache Ant**, the `BUILD FAILED` line only tells you that Ant stopped due to an error. That line does not by itself tell you whether the failure came from a **child tool**, **tests**, or **packaging**. To handle it properly, you must identify the active task, the first meaningful error message, the process exit code (if any), and the state of intermediate artifacts.

This lesson belongs to the **Logging and Errors** topic of **Build Tool Ant**, focusing on how to identify these three common failure groups, separate symptoms from root causes, organize targets so failures are not masked, and read logs to choose the right fix.

## 1. How Do the Three Failure Groups Differ?

| Failure group | Failing component | Typical signals | First question to answer |
|---|---|---|---|
| **Child tool failure** | External program invoked by Ant: `java`, `javac`, `git`, code generators, static analyzers, system scripts... | Program fails to launch; process returns non-zero exit code; messages from `<exec>`, `<java>`, or wrapper tasks | Which tool was invoked, with what arguments and environment; did it actually run? |
| **Test failure/test error** | Test case or test execution environment | Failed assertion, exception in test, timeout, test runner startup failure, JUnit report showing `failures`/`errors` | Which test failed? Was it wrong software behavior or inability to run tests? |
| **Packaging/distribution failure** | Creating or validating distributable outputs: JAR, ZIP, WAR, manifest, resources, digital signatures... | `<jar>`/`<zip>`/`<war>` task fails; missing input files; cannot write artifact; artifact created yet missing contents | Are packaging inputs complete? Does the artifact have the expected structure, metadata, and run behavior? |

A single failure can carry **two labels**: *phase* and *cause*. For example, a JAR-signing script invoked during the `package` phase returns exit code `1`. The failing phase is **packaging**, while the immediate failure mechanism is **a child tool returning a failure code**. Likewise, a test runner failing to start due to a missing library is a failure during the test phase, yet the root cause lies in the test environment or runner rather than a logic bug in the code under test.

### Illustrating the Build Chain

~~~text
prepare
   |
   v
compile ------> tool-check ------> test ------> package
  |                 |               |              |
  |                 |               |              +-- Create JAR/ZIP/WAR, manifest
  |                 |               +----------------- Run tests, read reports
  |                 +--------------------------------- Run CLI, script, tool
  +--------------------------------------------------- Compile sources

If a phase FAILS and Ant stops the build:
subsequent dependent phases are not executed.
~~~

What you need to trace is the **first failure event**, not the last failure message. When `compile` fails, `package` may be skipped. If you try running `package` in isolation and see missing `.class` files, those missing files may simply be a consequence of the earlier compilation failure.

## 2. How to Read `BUILD FAILED` Messages

Suppose the terminal ends with:

~~~text
BUILD FAILED
.../build.xml:42: External command failed with exit code 2
~~~

Read backward from where Ant reports the error to find:

1. Which **target** was running, e.g., `tool-check`, `unit-test`, or `package`.
2. Which **task** raised the error, e.g., `<exec>`, `<junit>`, `<jar>`, or `<fail>`.
3. **Specific message** from the tool or report: missing path, test name, class name, exit code, stack trace.
4. **Triggering conditions**: source code changes, JDK version, classpath, write permissions, CLI flags, manifest file...
5. **Independent evidence**: log files, test reports, file listing inside the artifact, output file timestamps.

An error emitted by `<fail>` is sometimes just a **validation gate** placed by the build author. For example, `<fail if="tool.failed"/>` reports the line of the `fail` task, yet the actual cause occurred in an earlier process. Therefore, do not classify failures solely by looking at the final task name.

To capture a full log, run:

~~~bash
ant -verbose -logfile build.log build
~~~

`-verbose` prints extra Ant details; `-logfile` directs the command's log to a file. If the project has separate `<record>` tasks per phase, you can cross-check `build.log` with the failing target's log. Never conclude a phase succeeded just because its log file exists: it could be left over from a previous build.

## 3. Child Tool Failures: Launch, Exit Codes, and Output

Ant can execute tasks via external programs using `<exec>` or Java processes via `<java fork="true">`. Within this group, distinguish at least three scenarios:

| Scenario | Example | Meaning |
|---|---|---|
| **Failed to start** | Wrong executable path; missing execute permission; tool not found in `PATH` | Program never executed successfully; cannot yet infer bugs from that program's logic. |
| **Ran, returned non-zero exit code** | A CLI returns `2` for invalid flags; a script returns `1` for a missing file | Tool signaled failure according to its own exit code convention. |
| **Notable output yet exit code 0** | Program prints warnings to `stderr` and exits with `0` | Insufficient basis to declare failure; check the tool's documentation and conventions. |

### Example `<exec>` Logging and Checking Exit Codes

The snippet below **intentionally passes an invalid option** to `java` to produce a child tool failure. The machine must have `java` in `PATH`:

~~~xml
<target name="tool-check">
    <mkdir dir="logs"/>

    <exec executable="java"
          failonerror="false"
          failifexecutionfails="true"
          resultproperty="tool.exit"
          output="logs/tool.stdout.log"
          error="logs/tool.stderr.log">
        <arg value="-unknown-option-for-demo"/>
    </exec>

    <condition property="tool.failed">
        <not>
            <equals arg1="${tool.exit}" arg2="0"/>
        </not>
    </condition>

    <fail if="tool.failed"
          message="TOOL FAILURE: java exited with code ${tool.exit}; see logs/tool.stderr.log"/>
</target>
~~~

How to read it:

- `executable="java"` is the program Ant invokes; `<arg>` passes arguments to it.
- `resultproperty="tool.exit"` captures the exit code once the process runs and finishes.
- `failonerror="false"` lets Ant inspect the exit code using `<condition>` and `<fail>`. Setting `false` and then ignoring the exit code would let the build report success even when the tool failed.
- `failifexecutionfails="true"` preserves immediate failure if Ant cannot launch the executable at all—distinct from a program that launches and returns a non-zero exit code.
- `output` and `error` split standard output and standard error into files for easier investigation. Not every tool uses both streams by the same convention.

When you only want Ant to stop immediately if the process returns a failure code, you can use:

~~~xml
<exec executable="java" failonerror="true">
    <arg value="-unknown-option-for-demo"/>
</exec>
~~~

This is shorter, though harder to customize messages or classify exit codes by custom rules. A **non-zero** exit code is usually stronger evidence than grepping for `ERROR` in logs; however, the exact meaning of `1`, `2`, `127`, etc. depends on the tool and operating system.

### For Java Programs Launched by Ant

~~~xml
<java classname="demo.Checker"
      fork="true"
      failonerror="false"
      resultproperty="checker.exit">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>
</java>
~~~

When `fork="true"` is used, the application runs in a separate JVM process and Ant can read its exit code via `resultproperty`. If the application terminates itself with `System.exit(3)`, that is the application's exit code. Conversely, a stack trace for a missing main class or wrong classpath tells you to check launch configuration before debugging business logic.

**Easy-to-confuse case:** `<javac>` may also invoke a compiler, yet Ant usually surfaces compilation errors directly through the `javac` task. Practically, treat syntax, type, or classpath errors during compilation as **compile-phase failures**. Do not label them test failures simply because tests could not run yet.

## 4. Test Failures: Failing Test vs. Unable to Run Tests

In a test run, three outcomes deserve distinction:

- **Test pass:** expected assertions and checks succeed.
- **Test failure:** an assertion is wrong—for instance, a function returns `3` when the test expects `2`.
- **Test error or infrastructure error:** a test throws an unexpected exception, fixture setup fails, a dependency is missing, a service connection fails, or the test JVM cannot start...

JUnit XML reports typically include metrics such as `tests`, `failures`, `errors`, and `skipped`. A report with `failures="1"` naming a concrete case differs from a test runner failing to start and producing no report at all.

### Example Using `<junit>`

Assume the project has `demo.CalculatorTest`, compiled classes, and a `test.classpath` path containing the required libraries. Ant needs the JUnit support libraries matching the version in use. Below is an **integration template** for a build with existing test configuration:

~~~xml
<target name="unit-test" depends="compile">
    <mkdir dir="build/reports/tests"/>

    <junit printsummary="yes"
           fork="true"
           haltonfailure="false"
           haltonerror="false"
           failureproperty="test.assertion.failed"
           errorproperty="test.execution.error">

        <classpath>
            <pathelement location="build/classes"/>
            <path refid="test.classpath"/>
        </classpath>

        <formatter type="xml"/>
        <test name="demo.CalculatorTest" todir="build/reports/tests"/>
    </junit>

    <fail if="test.execution.error"
          message="TEST ERROR: could not execute one or more tests; see build/reports/tests"/>

    <fail if="test.assertion.failed"
          message="TEST FAILURE: assertion failed; see build/reports/tests"/>
</target>
~~~

Here:

- `haltonfailure="false"` and `haltonerror="false"` allow the task to finish writing reports and set result properties.
- `failureproperty` flags test assertion failures; `errorproperty` flags JUnit-classified test errors.
- The two trailing `<fail>` tasks convert unsuccessful test outcomes into **explicit build errors**. Without an equivalent halt check, the pipeline could proceed despite failing tests.
- If the JUnit task itself cannot initialize due to missing support libraries or misconfiguration, Ant may throw an error before result properties are ever set. In that case, read the task error and check `classpath` or the test runner.

Different JUnit versions use appropriate integration mechanisms: traditional `<junit>` configuration works for tests supported by that task; for JUnit Platform/JUnit 5, projects can use `<junitlauncher>` or another runner. Whichever you use, the principle remains: **record test results and ensure the build never silently ignores failures**.

### Reading a Test Report

Abbreviated example from a report:

~~~xml
<testsuite name="demo.CalculatorTest"
           tests="3" failures="1" errors="0" skipped="0">
    <testcase name="addsTwoNumbers" classname="demo.CalculatorTest">
        <failure message="expected: 4 but was: 5"/>
    </testcase>
</testsuite>
~~~

This is a **test failure**: the runner executed the test, and one check produced an incorrect result. Next steps are reproducing the `addsTwoNumbers` inputs, verifying the test's expectation, and inspecting the logic of the function under test.

If instead the report shows `errors="1"` with `ClassNotFoundException`, `NoClassDefFoundError`, or an environment initialization error, inspect class paths, dependencies, fixture setup, and execution preconditions. Do not automatically conclude the calculation logic is wrong.

**Note:** Checking only the test runner's exit code may be insufficient, especially when the runner is configured not to halt on failure. Also, `0` tests executed can make a pipeline look "green" even when the test suite was never discovered. Inspect test counts in reports and enforce a minimum policy matching project requirements.

## 5. Packaging Failures: Creating a File Does Not Guarantee It Is Shippable

The packaging phase turns compiled artifacts and resources into distributable form, such as:

- `.jar` for Java applications or libraries;
- `.war` for web applications;
- `.zip` or `.tar` for distributions containing scripts, configs, documentation, and libraries;
- signed packages or packages enriched with release metadata.

This group has two classes:

| Class | Symptom | Examples |
|---|---|---|
| **Packaging task fails directly** | Ant cannot create the artifact | `basedir` does not exist; destination directory unwritable; locked file; disk full; invalid manifest. |
| **Artifact created yet fails requirements** | Build may report success, yet the package is unusable | Missing classes, resources, or libraries; wrong `Main-Class`; wrong ZIP structure; scripts missing execute permission; stale files from wrong outputs. |

### Example JAR Packaging and Existence Check

~~~xml
<target name="package" depends="unit-test">
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="build/dist"/>

    <available file="${classes.dir}"
               type="dir"
               property="package.inputs.present"/>
    <fail unless="package.inputs.present"
          message="PACKAGE INPUT ERROR: missing class directory ${classes.dir}"/>

    <mkdir dir="${dist.dir}"/>

    <jar destfile="${dist.dir}/app.jar"
         basedir="${classes.dir}"
         whenempty="fail">
        <manifest>
            <attribute name="Main-Class" value="demo.Main"/>
        </manifest>
    </jar>

    <available file="${dist.dir}/app.jar"
               type="file"
               property="package.artifact.exists"/>
    <fail unless="package.artifact.exists"
          message="PACKAGE ERROR: app.jar not found"/>
</target>
~~~

This template assumes `compile` and `unit-test` targets exist and the package has a valid `demo.Main` class. `<available>` paired with `<fail>` produces clearer messages when inputs or outputs are missing. `whenempty="fail"` prevents creating empty archives when no matching resources exist. Check-result properties in Ant are normally set once per run, so use distinct names to avoid accidentally reusing stale state.

Checking that `app.jar` **exists** is only the first check. It does not prove the JAR contains the right classes, resources, or manifest. After packaging, you can manually inspect with the JDK:

~~~bash
jar tf build/dist/app.jar
java -jar build/dist/app.jar
~~~

`jar tf` lists contents stored in the JAR. `java -jar` is a practical runtime check suitable only for **executable JARs with an entry point**; library JARs do not necessarily run this way. For WAR or ZIP archives, verify structure, required libraries/resources, and corresponding deployment rules.

### Packaging Failures Can Stem from an Earlier Phase

Consider this scenario:

~~~text
compile: FAILED -> no build/classes/demo/Main.class
package: invoked manually -> JAR missing Main.class
java -jar: Could not find or load main class ...
~~~

The message when running the JAR reflects a package missing a class, yet the **root cause** may be that compilation never completed. The proper fix is finding why compilation did not emit the file, then rebuilding from the start. Editing the manifest will not fix a missing class.

Conversely, if `build/classes/demo/Main.class` is present yet the manifest points to `demo.Start`, the cause belongs to **packaging configuration**.

## 6. Quick Triage Table by Symptom

| Observed symptom | Initial diagnosis | Evidence to look for | Reasonable action |
|---|---|---|---|
| `Cannot run program ...` or `CreateProcess error` | Child tool failed to launch | `executable` value, `PATH`, permissions, OS | Verify path and execution environment. |
| `exec returned: 2` or `Result: 2` | Child tool ran and failed | Exit code, stdout/stderr, CLI arguments | Read tool's messages and exit code conventions. |
| `expected: ... but was: ...` | Test assertion failed | Test case name, inputs, assertion, JUnit report | Reproduce case and check logic/expectations. |
| `NoClassDefFoundError` during tests | Test execution or dependency error | Classpath, libraries, test runner | Fix test dependencies and environment first. |
| `Tests run: 0` when tests are expected | Tests likely not discovered | Class names, filters, runner, compiled directory | Fix discovery config and enforce a non-zero test check. |
| `basedir ... does not exist` in `jar` task | Packaging input missing | Directory path, compile results | Find why inputs were not created. |
| `Unable to create jar ...` | Packaging output write error | Write permissions, path, disk space, file lock | Fix artifact creation conditions. |
| `no main manifest attribute` when running JAR | Artifact lacks execution metadata | `META-INF/MANIFEST.MF` | Configure `Main-Class` if this is a runnable JAR. |
| JAR exists yet lacks config files | Wrong artifact contents | `jar tf`, `fileset`, `zipfileset`, include/exclude rules | Fix file selection included in the archive. |

This table is for scoping, **not a substitute for reading logs**. For instance, `ClassNotFoundException` can occur in tests, a child tool, or when running the packaged distribution; context determines which phase is failing.

## 7. Organizing Targets to Preserve Clear Failure Boundaries

Failures become hard to trace when every task is crammed into one long target. Split targets by responsibility and declare clear dependencies:

~~~xml
<project name="sample-build" default="build" basedir=".">

    <target name="prepare">
        <mkdir dir="build/classes"/>
        <mkdir dir="build/reports"/>
        <mkdir dir="build/dist"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="src"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

    <!-- Insert child tool execution and exit code check. -->
    <target name="tool-check" depends="compile">
        <echo message="[TOOL] Start"/>
        <!-- <exec .../> and <fail .../> conditions here -->
        <echo message="[TOOL] Complete"/>
    </target>

    <!-- Insert JUnit task and halt conditions on test errors. -->
    <target name="unit-test" depends="tool-check">
        <echo message="[TEST] Start"/>
        <!-- <junit .../> and <fail .../> conditions here -->
        <echo message="[TEST] Complete"/>
    </target>

    <!-- Insert jar/zip/war task and artifact verification. -->
    <target name="package" depends="unit-test">
        <echo message="[PACKAGE] Start"/>
        <!-- <jar .../> and package verification conditions here -->
        <echo message="[PACKAGE] Complete"/>
    </target>

    <target name="build" depends="package"/>

</project>
~~~

This is an **illustrative skeleton**; replace comments with real tasks before use. Through `depends`, Ant reaches `package` only when prior phases finish without raising build-stopping errors.

Design principles:

1. **Place identifying messages at phase start:** `[TOOL]`, `[TEST]`, `[PACKAGE]` markers make relevant logs quick to find.
2. **Verify actual outcomes:** for `exec`, check exit codes; for tests, check failures/errors; for packaging, check both artifact creation and content validity.
3. **Never swallow errors:** settings like `failonerror="false"` or `haltonfailure="false"` are safe only when paired with conditions that turn failures into failed build status.
4. **Do not reuse the same error property name across commands:** Ant treats set properties as immutable; scope names by phase to avoid false flags.
5. **Never treat stale artifacts as proof:** if a target did not run, files left on disk from an earlier build may still be present. Use clean output directories or isolate artifacts per run when appropriate.

## 8. Practice Reproducing All Three Failure Types

To observe message differences **without installing JUnit**, try the standalone `build.xml` below. The `test-failure-demo` target uses `<fail>` to **simulate** a failed assertion, so it does not replace an actual JUnit suite.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-error-lab" default="help" basedir=".">

    <target name="help">
        <echo message="Run: ant child-tool-failure"/>
        <echo message="Or: ant test-failure-demo"/>
        <echo message="Or: ant package-failure"/>
    </target>

    <target name="child-tool-failure">
        <mkdir dir="logs"/>

        <exec executable="java"
              failonerror="false"
              resultproperty="demo.tool.exit"
              error="logs/tool-error.log">
            <arg value="-invalid-option-for-lab"/>
        </exec>

        <condition property="demo.tool.failed">
            <not>
                <equals arg1="${demo.tool.exit}" arg2="0"/>
            </not>
        </condition>

        <fail if="demo.tool.failed"
              message="TOOL FAILURE: exit=${demo.tool.exit}; see logs/tool-error.log"/>
    </target>

    <target name="test-failure-demo">
        <echo message="[TEST] assert: expected=2, actual=3"/>
        <fail message="TEST FAILURE (simulated): assertion not met"/>
    </target>

    <target name="package-failure">
        <mkdir dir="build/dist"/>

        <!-- Intentionally point to a non-existent directory. -->
        <jar destfile="build/dist/demo.jar"
             basedir="build/classes-does-not-exist"/>
    </target>

</project>
~~~

From the directory containing the file above, run each command **separately**:

~~~bash
ant child-tool-failure
ant test-failure-demo
ant package-failure
~~~

Each command is designed to fail differently:

| Command | Primary failure source | What you should see |
|---|---|---|
| `ant child-tool-failure` | `java` tool receives invalid option and returns non-zero exit code | Message from `<fail>` with exit code and `logs/tool-error.log`, assuming Java is in `PATH`. |
| `ant test-failure-demo` | Simulated test assertion failure | `[TEST]` marker and `TEST FAILURE (simulated)` message. |
| `ant package-failure` | `jar` task receives a non-existent `basedir` | Message about missing packaging input directory. |

This exercise shows how the same `BUILD FAILED` line can conclude three very different chains of evidence. When moving to a real project, replace the simulated failure with tests executed via JUnit and inspect their reports.

## 9. Workflow When a Multi-Phase Pipeline Fails

### Step 1: Identify the Last Phase Started

Look for markers, target names in the log, or report timestamps. If execution stopped at `unit-test`, do not analyze the final JAR yet. If it stopped at `package`, confirm compile and tests just succeeded in the **same build run**, rather than relying on stale files.

### Step 2: Find the Signal Emitted Closest to the Source

- For **child tools**: start with command line, executable, exit code, and stderr/stdout.
- For **tests**: start with test case name, assertion, or first exception; inspect test count and report.
- For **packaging**: start with input/output paths, `jar`/`zip` task, manifest, and artifact contents listing.

### Step 3: Check Root Cause vs. Cascading Failure

If `package` lacks classes, verify whether compile produced classes. If tests cannot load a library, check the dependency preparation step. If a signing script fails, distinguish an invalid command invocation from an invalid package file itself.

### Step 4: Fix at the Exact Phase and Re-Run the Dependency Chain

Fix test classpaths in test configuration, fix manifests in the package target, and fix external arguments in the exec target. Then re-run the necessary dependent steps so the final artifact comes from fresh outputs.

### Step 5: Keep Logs and Artifacts Scoped per Run for Comparison

In CI, archive logs per job/build number alongside XML test reports. For release artifacts, include version labels or checksums to verify the exact file being inspected. These records help separate reproducible defects from run-specific environment failures.

## 10. Common Misconceptions

**"Any stderr output means the child tool failed."** Not necessarily. Some tools emit warnings or status output to stderr while returning exit code `0`. Check the tool's conventions.

**"A passing build means tests passed."** Not guaranteed. If the test task does not halt the build on failure or discovers zero tests, Ant can still proceed. Check reports and build-blocking policies.

**"Producing a JAR means packaging succeeded completely."** Not enough. A JAR can lack classes, resources, a manifest, or dependencies. Inspect archive contents and run an appropriate smoke test for that artifact type.

**"An error at `<fail>` means the `fail` task caused the bug."** That task may merely be translating an earlier result into a build failure. Trace further back to command exit codes, JUnit results, or missing artifact conditions.

**"Anything failing during testing is an application logic bug."** A test database connection failure, missing runner class, or wrong Java configuration can belong to the test environment. Conclude a failure of tested behavior only when there is evidence the test case ran and an assertion failed.

**"Re-running only the `package` target proves the package is fine."** Not necessarily. If inputs are stale compiled outputs or mismatched dependency versions, `package` can produce a broken archive. Check the origin of all input files.

## 11. Self-Practice and Reinforcement

1. In a project using `<exec>`, set `failonerror="false"` and `resultproperty`, then test a command returning a non-zero exit code. Add `<fail>` so the build stops with a message containing the exit code.
2. In a JUnit project, introduce a failing assertion and record `tests`, `failures`, and `errors` in the report. Then break a test dependency to compare it with a test initialization failure.
3. Package a valid JAR and run `jar tf` to check the class list. Next, change `Main-Class` to a wrong class name, try `java -jar`, and explain why the `jar` task itself could still succeed.
4. Record for each scenario: **phase detected**, **failure mechanism**, **first evidence**, **root cause**, and **corrective action**.

Key point to remember: in Apache Ant, **child tool failures** are identified via launchability and process status; **test failures** via test results and test execution preconditions; and **packaging failures** via artifact creation and content quality. Separating phase from cause keeps you from patching downstream symptoms when the real bug started earlier.

### References

- [Apache Ant Manual — Exec task](https://ant.apache.org/manual/Tasks/exec.html)
- [Apache Ant Manual — Java task](https://ant.apache.org/manual/Tasks/java.html)
- [Apache Ant Manual — JUnit task](https://ant.apache.org/manual/Tasks/junit.html)
- [Apache Ant Manual — Jar task](https://ant.apache.org/manual/Tasks/jar.html)
- [Apache Ant Manual — Fail task](https://ant.apache.org/manual/Tasks/fail.html)
