# Choosing JVM, Working Directory, and Arguments for Test Processes

When running tests with Apache Ant, you sometimes need a separate Java process with a controlled JDK, working directory, command-line arguments, and environment variables. For example, a test suite might need to run on JDK 17 while Ant runs on JDK 21, need to read fixtures relative to a dedicated test directory, or need to receive options like `--profile integration`.

Ant's `<java>` task can launch a Java class or a JAR. When `fork="true"` is enabled, Ant spawns a child JVM and provides attributes to choose the executable, working directory, JVM arguments, application arguments, system properties, and environment variables. This is the appropriate approach when you want to control the test process independently of the JVM running Ant.

## 1. Distinguishing Ant's JVM and the test-running JVM

Ant is a Java program, so the Ant process itself already runs inside a JVM. When the `<java>` task is configured with `fork="true"`, the task launches another Java process to run the test launcher or test program.

```text
Terminal / CI job
      |
      v
   Ant process
   JVM A (JDK used to run Ant)
      |
      |  <java fork="true">
      v
   Test process
   JVM B (JDK used to run tests)
      |
      v
   Test runner / test suite
```

The two JVMs can use the same JDK or two different JDKs. For example, Ant can run on JDK 21 while integration tests need to confirm the application is compatible with JDK 17. In that case, choose the Java 17 executable for the test process.

Without forking, the `<java>` task runs the specified class inside Ant's JVM. In that case, you cannot select a different JVM executable for that run, and per-process settings such as working directory or environment do not carry the same meaning as when forked.

### 1.1. When is forking needed?

Use `fork="true"` when:

- Tests need to run on a different JDK than the one running Ant.
- You need to pass JVM arguments such as `-Xmx`, `-ea`, `-D...`, or module options.
- You need to set a dedicated working directory for the test process.
- You need to control environment variables of the child process.
- You want to isolate test errors or static state from Ant's JVM.
- A timeout is needed for an independent test process.

Not forking can save startup overhead and fits some fast tasks, but sharing a JVM can cause system state or classloaders to affect subsequent executions. For tests that need to verify an actual runtime environment, forking is usually cleaner.

## 2. Selecting the JVM executable with the `jvm` attribute

When `fork="true"`, the `jvm` attribute of the `<java>` task specifies the path to the Java executable used to launch the child process. If omitted, Ant uses the Java executable corresponding to the Java environment running Ant.

Example:

```xml
<property name="test.java" value="/opt/jdk-17/bin/java"/>

<target name="test-integration">
    <java classname="com.example.tests.IntegrationTestLauncher"
          fork="true"
          jvm="${test.java}"
          failonerror="true">
        <classpath refid="test.classpath"/>
    </java>
</target>
```

The path in the example is for Linux. On Windows, the executable is typically named `java.exe`, for example `C:\Program Files\Java\jdk-17\bin\java.exe`.

### 2.1. Setting the JVM per environment

You can pass the JVM path from the command line so the same build file runs across multiple machines:

```bash
ant -Dtest.java=/opt/jdk-17/bin/java test-integration
```

PowerShell on Windows:

```powershell
ant "-Dtest.java=C:\Program Files\Java\jdk-17\bin\java.exe" test-integration
```

In the build file, provide a default suitable for the environment or require CI to supply `test.java` explicitly. If using a default path, make sure it exists on every machine running that target.

Example declaring from the `JAVA17_HOME` environment variable:

```xml
<property environment="env"/>
<property name="test.java" location="${env.JAVA17_HOME}/bin/java"/>

<target name="check-test-java">
    <fail unless="env.JAVA17_HOME"
          message="JAVA17_HOME must point to the JDK used for integration tests."/>
    <echo message="Test JVM: ${test.java}"/>
</target>
```

On Windows, configure the path to the corresponding `java.exe`, such as using a separate environment-specific property. Do not assume that `/bin/java` resolves to a valid executable on every operating system.

### 2.2. Checking the selected JVM

Before running tests, you can print the executable configuration the build intends to use:

```xml
<echo message="Test JVM: ${test.java}"/>
```

To verify the actual runtime, invoke a small launcher that prints `java.version`, `java.vendor`, and `java.home`, or run a dedicated diagnostic target. Do not rely solely on `java -version` in the terminal if the target uses a different executable via the `jvm` attribute. The `<echo>` snippet above must reside inside a target.

## 3. Working directory of the test process

The `dir` attribute of the `<java>` task specifies the current working directory for the forked Java process. This is the directory the child program sees as its working directory when opening relative paths.

Example:

```xml
<property name="test.work.dir" location="${basedir}/build/test-work"/>

<target name="prepare-test-work">
    <mkdir dir="${test.work.dir}"/>
</target>

<target name="test-integration" depends="prepare-test-work">
    <java classname="com.example.tests.IntegrationTestLauncher"
          fork="true"
          dir="${test.work.dir}"
          failonerror="true">
        <classpath refid="test.classpath"/>
    </java>
</target>
```

If the launcher reads `fixtures/request.json` using a relative path, the program searches for that path under `build/test-work`, not implicitly under the directory containing `build.xml`.

### 3.1. Separating the working directory from the project directory

A common structure:

```text
sample-project/
├── build.xml
├── src/
│   └── test/java/
├── test-data/
│   └── integration/
└── build/
    └── test-work/
        ├── fixtures/
        ├── temp/
        └── reports/
```

The `test-work` directory can be recreated before each test run. The test process can write temporary files and logs here without polluting the source directory.

If tests need to read original data in `test-data/integration`, pass the absolute path via a system property or application argument instead of assuming the working directory is always the same:

```xml
<java classname="com.example.tests.IntegrationTestLauncher"
      fork="true"
      dir="${test.work.dir}"
      failonerror="true">
    <classpath refid="test.classpath"/>
    <sysproperty key="test.data.dir"
                 value="${basedir}/test-data/integration"/>
</java>
```

In Java code, tests can read `System.getProperty("test.data.dir")` to locate fixtures. This keeps the two roles clear: `dir` determines where the process starts working; `test.data.dir` specifies the location of test input data.

### 3.2. Distinguishing `dir` and `user.dir`

When a process is forked with `dir`, Ant sets the process's working directory to the specified directory. Do not use `-Duser.dir=...` as a replacement for `dir`: changing the `user.dir` property is not equivalent to changing the operating system's current working directory for the process.

If a specific working directory is needed, use `dir` on `<java fork="true">`. If tests only need a data path, pass a system property or argument containing an explicit path.

### 3.3. The working directory must exist

Create the working directory before launching the process. If the directory does not exist, the task may fail to launch.

```xml
<target name="prepare-test-work">
    <delete dir="${test.work.dir}" quiet="true"/>
    <mkdir dir="${test.work.dir}"/>
</target>
```

Delete only directories owned by the build, such as a dedicated subdirectory under `build/`. Never use a broad path such as the home directory or project directory as the target for a delete operation.

If logs or data must be kept after tests to investigate failures, do not delete the working directory before collecting artifacts. It can be cleaned in the `clean` target or in a CI cleanup step after reports have been archived.

## 4. Distinguishing JVM arguments and application arguments

A Java process receives two main groups of parameters:

1. JVM arguments: processed by the `java` executable before the main class runs.
2. Application arguments: passed to the program's `main(String[] args)` method.

In Ant, use `<jvmarg>` for the first group and `<arg>` for the second.

```xml
<java classname="com.example.tests.IntegrationTestLauncher"
      fork="true"
      failonerror="true">

    <jvmarg value="-Xms256m"/>
    <jvmarg value="-Xmx1g"/>
    <jvmarg value="-ea"/>
    <jvmarg value="-Duser.timezone=UTC"/>

    <arg value="--profile"/>
    <arg value="integration"/>
    <arg value="--config"/>
    <arg file="${basedir}/config/test-integration.yml"/>
</java>
```

The JVM receives `-Xms`, `-Xmx`, `-ea`, and `-Duser.timezone=UTC`. The main class receives four application arguments in exact order: `--profile`, `integration`, `--config`, and the configuration file path.

### 4.1. Use one `<arg>` per element

Declare each argument separately to avoid whitespace and quoting parsing errors:

```xml
<arg value="--output-dir"/>
<arg value="${test.work.dir}/reports with spaces"/>
```

The second argument is a single string, even when the path contains spaces. Avoid manually adding quotes into the value:

```xml
<!-- Avoid: quotes may become a literal part of the argument. -->
<arg value="&quot;${test.work.dir}/reports with spaces&quot;"/>
```

If using `line` to pass a multi-argument string, Ant has to parse that string back into parts. For paths containing spaces or special characters, `value` or `file` is usually easier to control.

### 4.2. Passing file or path arguments

Nested `<arg>` supports different ways to pass values, where `file` and `path` help Ant convert paths according to the operating system:

```xml
<arg file="${basedir}/test-data/input.json"/>
<arg value="${basedir}/test-data"/>
```

With multiple path components, you can create an Ant Path and convert it into an OS-convention string with `<pathconvert>`, then pass that string with `<arg value="..."/>`. Do not manually concatenate Windows and Unix classpath separators with hardcoded strings when Ant can construct the Path for you.

### 4.3. Do not confuse JVM arguments with test arguments

Semantically wrong example:

```xml
<java classname="com.example.tests.IntegrationTestLauncher" fork="true">
    <jvmarg value="--profile integration"/>
</java>
```

Here `--profile integration` is passed to the JVM executable, not to the test program. If this is a launcher option, use:

```xml
<arg value="--profile"/>
<arg value="integration"/>
```

Similarly, `-Xmx1g` is a JVM option, not an argument to the `main` method.

## 5. Passing system properties to the test process

A system property is a name/value pair that Java code reads via `System.getProperty`. Use nested `<sysproperty>` to pass them to the test process:

```xml
<java classname="com.example.tests.IntegrationTestLauncher"
      fork="true"
      failonerror="true">
    <sysproperty key="test.profile" value="integration"/>
    <sysproperty key="test.data.dir"
                 value="${basedir}/test-data/integration"/>
    <sysproperty key="user.timezone" value="UTC"/>
</java>
```

In Java:

```java
String profile = System.getProperty("test.profile");
String dataDir = System.getProperty("test.data.dir");
```

`<sysproperty>` differs from `<jvmarg value="-Dkey=value"/>` in syntax. Both can set system properties for the child JVM; nested `<sysproperty>` is usually easier to read, especially when values contain paths or come from Ant properties.

### 5.1. Passing properties from the Ant command line

Environment-dependent values can be set with `-D`:

```bash
ant -Dtest.profile=staging -Dtest.timeout=120 test-integration
```

Then use those properties in the build file:

```xml
<sysproperty key="test.profile" value="${test.profile}"/>
<sysproperty key="test.timeout" value="${test.timeout}"/>
```

Declare default values if the target can run without `-D`, or check required properties before invoking tests. Ant properties follow a first-definition-wins rule, so pay attention to declaration order and sources.

## 6. Passing environment variables to the child process

Environment variables are read via `System.getenv` or OS APIs. Use nested `<env>` to pass variables to a forked Java process:

```xml
<java classname="com.example.tests.IntegrationTestLauncher"
      fork="true"
      failonerror="true">
    <env key="APP_MODE" value="test"/>
    <env key="LANG" value="en_US.UTF-8"/>
    <env key="TEST_DATA_DIR" value="${basedir}/test-data"/>
</java>
```

In Java, you can read:

```java
String mode = System.getenv("APP_MODE");
String dataDir = System.getenv("TEST_DATA_DIR");
```

Environment variables and system properties are two different mechanisms. `APP_MODE` is read with `System.getenv("APP_MODE")`; the property `test.profile` is read with `System.getProperty("test.profile")`.

### 6.1. Do not accidentally overwrite `PATH`

If you need to add a tools directory to `PATH`, preserve the current value and use an OS-appropriate path joining method. Avoid replacing the entire `PATH` with a single directory, because the test process may fail to find necessary system programs.

When possible, use `<env key="..." path="..."/>` for path-style variables so Ant handles platform separators. If keeping the existing `PATH`, load environment variables into Ant and append directories in a controlled manner, or let CI prepare the environment before calling Ant.

### 6.2. Do not leak secrets into logs

Do not print tokens, passwords, or access keys into `<echo>`, application arguments, or commands that might be recorded in CI logs. If tests need secrets, supply them via CI secret mechanisms or a protected environment, restrict access, and avoid echoing those values.

## 7. Classpath of the test process

The JVM may start properly, yet tests still fail if the classpath is missing the test runner, application classes, or dependencies. With `<java>`, use nested `<classpath>`:

```xml
<path id="test.classpath">
    <pathelement location="build/test-classes"/>
    <pathelement location="build/classes"/>
    <fileset dir="lib/test">
        <include name="*.jar"/>
    </fileset>
</path>

<java classname="com.example.tests.IntegrationTestLauncher"
      fork="true"
      failonerror="true">
    <classpath refid="test.classpath"/>
</java>
```

The classpath typically needs test classes, application classes, and test/runtime libraries. If using Ivy, you can construct an Ant Path from the `test` configuration and combine it with the project's output directories.

Classpath is the class search path; working directory is the current directory of the process. Adding a directory to the classpath does not make it the working directory, and setting `dir` does not automatically add that directory to the classpath.

## 8. Timeouts and exit code handling

A test process can hang due to a deadlock, waiting on the network, or waiting for resources. The `timeout` attribute of `<java fork="true">` limits execution time in milliseconds.

```xml
<java classname="com.example.tests.IntegrationTestLauncher"
      fork="true"
      timeout="300000"
      failonerror="true">
    <classpath refid="test.classpath"/>
</java>
```

The example sets a five-minute limit. Choose a timeout based on normal test duration and CI resources; too low a timeout can cause valid tests to fail on slow machines.

`failonerror="true"` fails the build if the child program exits with a non-zero exit code. If you need to handle the exit code yourself, you can set `resultproperty` and leave `failonerror="false"`:

```xml
<target name="run-integration-tests">
    <java classname="com.example.tests.IntegrationTestLauncher"
          fork="true"
          failonerror="false"
          resultproperty="test.exit.code">
        <classpath refid="test.classpath"/>
    </java>

    <condition property="tests.passed">
        <equals arg1="${test.exit.code}" arg2="0"/>
    </condition>

    <fail unless="tests.passed"
          message="Integration tests failed with exit code ${test.exit.code}."/>
</target>
```

If custom exit code handling is not needed, using `failonerror="true"` is simpler and easier to read. `resultproperty` is useful when wanting to distinguish multiple outcome types or craft a custom error message.

## 9. Using the `<junit>` task when running JUnit

If a project uses JUnit, Ant has the `<junit>` task to discover and execute tests according to JUnit configuration, as well as produce formatters and reports. This task differs from using `<java>` to invoke a custom-written launcher class.

Example:

```xml
<junit fork="true"
       forkmode="once"
       haltonfailure="true"
       printsummary="yes"
       timeout="300000">

    <classpath>
        <pathelement location="build/classes"/>
        <pathelement location="build/test-classes"/>
        <fileset dir="lib/test">
            <include name="*.jar"/>
        </fileset>
    </classpath>

    <jvmarg value="-Xmx1g"/>
    <jvmarg value="-ea"/>
    <sysproperty key="test.profile" value="integration"/>
    <env key="APP_MODE" value="test"/>

    <formatter type="plain" usefile="true"/>
    <batchtest todir="build/test-reports">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
```

Key points to note:

- `fork="true"` runs tests in a child JVM.
- `forkmode` controls JVM reuse across tests; `once` uses one process for the batch, while other modes may spawn processes per test or test group.
- `jvm` can specify the JVM executable for the forked process.
- Nested `<jvmarg>`, `<sysproperty>`, and `<env>` configure the JVM and test environment.
- `timeout` sets the time limit for the test process.
- `formatter` and `batchtest` configure report output and the test set.

The `<junit>` task has its own attributes and nested elements depending on the Ant/JUnit version. Do not confuse the task's `tempdir` with the process working directory. When needing to explicitly set the working directory for a Java launcher, `<java fork="true" dir="...">` provides the `dir` attribute. If using `<junit>`, check the documentation for the installed version regarding working directory and how the task spawns forks; absolute fixture paths can be used to avoid relying on the current directory.

## 10. Complete example: running a test launcher in a separate JVM

The following build file combines JVM selection, working directory, classpath, JVM arguments, application arguments, system properties, environment variables, and timeout:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="test-process-demo" default="test-integration" basedir=".">

    <property name="build.dir" location="${basedir}/build"/>
    <property name="test.work.dir" location="${build.dir}/test-work"/>
    <property name="test.report.dir" location="${build.dir}/test-reports"/>
    <property name="test.data.dir" location="${basedir}/test-data/integration"/>

    <!-- CI can pass -Dtest.java=/absolute/path/to/java -->
    <property name="test.java" value="${java.home}/bin/java"/>

    <path id="test.classpath">
        <pathelement location="${build.dir}/test-classes"/>
        <pathelement location="${build.dir}/classes"/>
        <fileset dir="lib/test">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="prepare-test-process">
        <mkdir dir="${test.work.dir}"/>
        <mkdir dir="${test.report.dir}"/>
    </target>

    <target name="test-integration" depends="prepare-test-process">
        <java classname="com.example.tests.IntegrationTestLauncher"
              fork="true"
              jvm="${test.java}"
              dir="${test.work.dir}"
              timeout="300000"
              failonerror="true">

            <classpath refid="test.classpath"/>

            <jvmarg value="-Xms256m"/>
            <jvmarg value="-Xmx1g"/>
            <jvmarg value="-ea"/>

            <sysproperty key="test.profile" value="integration"/>
            <sysproperty key="test.data.dir" value="${test.data.dir}"/>
            <sysproperty key="test.report.dir" value="${test.report.dir}"/>

            <env key="APP_MODE" value="test"/>

            <arg value="--suite"/>
            <arg value="integration"/>
            <arg value="--fail-fast"/>
        </java>
    </target>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

</project>
```

On Linux, if you want to use JDK 17:

```bash
ant -Dtest.java=/opt/jdk-17/bin/java test-integration
```

In PowerShell:

```powershell
ant "-Dtest.java=C:\Program Files\Java\jdk-17\bin\java.exe" test-integration
```

The default `${java.home}/bin/java` suits many Unix-like environments, whereas on Windows an appropriate `java.exe` path needs to be configured. CI builds should pass `test.java` explicitly when testing on a different JDK than the one running Ant.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Tests still run on Ant's JDK | `fork` not enabled or `jvm` not specified properly | Use `fork="true"`, point `jvm` to the target Java executable, and print runtime info from the test process |
| Java executable not found | Wrong `jvm` path or missing execute permission | Check `java`/`java.exe` file, permissions, and JDK installation |
| Tests cannot find fixtures | Working directory differs from test assumptions | Set `dir` explicitly or pass absolute paths via system property/argument |
| Tests receive missing arguments | Used `<jvmarg>` instead of `<arg>` or vice versa | Put JVM options in `jvmarg`, application options in `arg` |
| Path with spaces split into multiple arguments | Concatenated arguments in a `line` string or added incorrect quotes | Use one `<arg value="..."/>` or `<arg file="..."/>` per argument |
| JVM runs out of memory | Default heap is insufficient for tests | Increase `-Xmx` via `<jvmarg>` after inspecting actual consumption |
| Tests do not receive system property | Set variable with `<env>` while code reads `System.getProperty`, or vice versa | Use `<sysproperty>` for `System.getProperty`; `<env>` for `System.getenv` |
| Hung test makes CI wait indefinitely | Timeout not set or set too high | Set an appropriate `timeout` and investigate thread dumps/logs on timeout |
| Build still succeeds despite test returning error code | `failonerror` not enabled and `resultproperty` not checked | Use `failonerror="true"` or check the exit code explicitly |
| Tests depend on state from previous run | Shared working directory or temporary data not cleaned | Create a dedicated working directory, prepare fixtures, and clean up controllably |
| Works locally but fails on CI | Different JVM, environment, working directory, or classpath | Print non-sensitive runtime info, pin configuration, and use explicit paths |

## 12. Principles for organizing test processes

When designing a test target, separate configuration groups for readability and maintainability:

- JVM: executable, heap, assertions, and runtime system properties.
- Working directory: dedicated directory for tests to read/write relative paths.
- Application arguments: parameters controlling the test launcher or suite.
- Environment: environment variables the child process needs to receive.
- Classpath: test classes, application classes, and test/runtime dependencies.
- Results: timeout, exit code, logs, and reports.

Make values that vary by machine or CI into Ant properties, such as `test.java`, `test.work.dir`, and `test.data.dir`. Avoid hardcoding personal machine paths in the build file. Use `location` to produce absolute paths from `${basedir}` when stable paths are needed.

Do not use the working directory as a substitute for the classpath, do not use a system property instead of an environment variable if the application reads a specific mechanism, and do not pass an application argument as a JVM argument. Each setting controls a different aspect of the process.

## 13. Test process configuration checklist

- [ ] Decided whether tests run in Ant's JVM or a child JVM.
- [ ] If a separate JDK is needed, enabled `fork="true"` and specified `jvm` accurately.
- [ ] Path to `java`/`java.exe` exists and is compatible with the application.
- [ ] Created the working directory before launching the test process.
- [ ] `dir` points to a dedicated directory managed by the build.
- [ ] Fixtures and reports have explicit paths and do not implicitly rely on the current directory.
- [ ] JVM options are declared using `<jvmarg>`.
- [ ] Application arguments are declared using `<arg>` preserving per-argument boundaries.
- [ ] System properties are passed using `<sysproperty>` when tests read `System.getProperty`.
- [ ] Environment variables are passed using `<env>` when tests read `System.getenv`.
- [ ] Classpath includes test classes, application classes, and required dependencies.
- [ ] Configured an appropriate timeout and defined exit code handling.
- [ ] Logs do not expose secrets or credentials.
- [ ] Working directory and temporary data are cleaned after required artifacts are saved.

When choosing the right JVM, setting an explicit working directory, and distinguishing JVM arguments from application arguments, Ant's test process has a more consistent execution environment between developer machines and CI. The `<java fork="true">` task gives direct control for a test launcher; the `<junit>` task is appropriate when integrating JUnit execution and reporting workflows.

References: [Apache Ant Manual — Java Task](https://ant.apache.org/manual/Tasks/java.html) and [Apache Ant Manual — JUnit Task](https://ant.apache.org/manual/Tasks/junit.html).
