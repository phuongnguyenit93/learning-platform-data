# Managing Test Data, Resources, and Environment Cleanup

A testing workflow in Apache Ant is not limited to compiling and invoking a test runner. Tests also require input data, configuration files, sample images or resources, a dedicated working directory, and a place to store reports. Afterward, temporary data must be cleaned up in a controlled manner so the next run starts from a predictable state.

If runs share a single data directory, one test might mutate another test's fixtures. If stale outputs are not cleaned, tests might accidentally read results from a prior run. If a source directory or a user's working directory is deleted by mistake, cleanup operations can cause data loss.

This lesson explains how to organize test data, copy resources onto the test classpath, create an isolated workspace, coordinate setup and cleanup with Ant targets, preserve reports on failure, and make tests repeatable on developer machines and CI.

## 1. Separating source code, resources, and test data

A common Java project structure:

```text
project/
├── build.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
├── test-data/
│   ├── input/
│   └── expected/
└── build/
    ├── classes/
    ├── test-classes/
    ├── test-work/
    └── test-reports/
```

Each area has a specific purpose:

| Directory | Contents | Usage |
|---|---|---|
| `src/main/java` | Application source code | Compiled into main classes |
| `src/main/resources` | Application runtime resources | Included in main output or JAR |
| `src/test/java` | Test source code | Compiled separately with test classpath |
| `src/test/resources` | Resources needed on the test classpath | Copied into test classes directory |
| `test-data` | Input fixtures and expected data | Copied into test workspace when needed |
| `build/test-work` | Temporary files created or modified by tests | Deleted and recreated for each run |
| `build/test-reports` | Test result reports | Preserved for analysis when tests fail |

Not every project needs all of these directories. What matters is distinguishing application resources, test-only resources, and data that tests may modify.

## 2. Classifying test data

Before writing targets, identify which data is fixed source data, which is generated during tests, and which is output.

### Fixed fixtures

Fixtures are pre-prepared sample data, such as:

- JSON or XML files representing a valid request.
- CSV files containing a sample set of records.
- Small images or documents used to test file processing.
- Expected content for comparison against actual results.

Fixed fixtures should be treated as read-only data. Tests may read them, but should not modify files directly in the repository.

Example:

```text
test-data/
├── input/
│   ├── customer-valid.json
│   └── customer-invalid.json
└── expected/
    └── customer-normalized.json
```

### Data created during tests

Some tests need to create files or records per run. That data should reside in a temporary working directory, such as `build/test-work/`. Tests can modify or delete data here without affecting original fixtures.

### Expected data and reports

Expected data is input for comparing results. Test reports are diagnostic outputs. These two groups have different lifecycles:

- Expected fixtures are typically stored alongside source control.
- Reports are generated fresh in every run and usually preserved when CI fails.
- Temporary files are cleaned up after tests, unless kept to investigate an error.

Do not place original fixtures, temporary data, and reports in the same directory and delete the whole thing after every run.

## 3. Compiling test source code and resources

Test source code must be compiled separately and typically references application classes along with test libraries.

Example property and classpath declarations:

```xml
<project name="sample-tests" default="test" basedir=".">

    <property name="main.src.dir" location="src/main/java"/>
    <property name="main.resources.dir" location="src/main/resources"/>
    <property name="test.src.dir" location="src/test/java"/>
    <property name="test.resources.dir" location="src/test/resources"/>

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>

    <path id="main.classpath">
        <pathelement location="lib/application-api.jar"/>
    </path>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="lib/junit.jar"/>
        <pathelement location="lib/application-api.jar"/>
    </path>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac
            srcdir="${main.src.dir}"
            destdir="${classes.dir}"
            includeantruntime="false"
            encoding="UTF-8">
            <classpath refid="main.classpath"/>
        </javac>

        <copy todir="${classes.dir}">
            <fileset dir="${main.resources.dir}" erroronmissingdir="false"/>
        </copy>
    </target>

    <target name="compile-test" depends="compile">
        <mkdir dir="${test.classes.dir}"/>
        <javac
            srcdir="${test.src.dir}"
            destdir="${test.classes.dir}"
            includeantruntime="false"
            encoding="UTF-8">
            <classpath refid="test.classpath"/>
        </javac>

        <copy todir="${test.classes.dir}">
            <fileset dir="${test.resources.dir}" erroronmissingdir="false"/>
        </copy>
    </target>

</project>
```

In this example:

1. `compile` compiles main source code into `build/classes`.
2. Main resources are copied into the same output so the application can load them from the classpath.
3. `compile-test` depends on `compile`, so application classes are available before compiling tests.
4. The test classpath contains main output, test output, and test libraries.
5. Resources in `src/test/resources` are copied into `build/test-classes`, the exact location for tests to load via the classloader.

`erroronmissingdir="false"` is useful when a project allows a resource directory not to exist yet. If the directory is a mandatory component, omit this attribute so the build errors when it is missing.

### Reading test resources from Java

If `src/test/resources/fixtures/customer.json` is copied to `build/test-classes/fixtures/customer.json`, tests can read it via the classloader:

```java
try (var input = getClass().getClassLoader()
        .getResourceAsStream("fixtures/customer.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing customer fixture");
    }
    // Parse input and assert the expected values.
}
```

This reading approach does not depend on the current terminal directory. It also works when test resources are packaged inside a JAR on the classpath.

If tests need to modify file contents, copy the fixture to the working area first and only edit the copy.

## 4. Preparing test data and the working directory

A preparation target typically does three things:

- Deletes temporary data left over from the previous run.
- Creates a new working directory.
- Copies fixtures into it.

Example:

```xml
<property name="test.data.dir" location="test-data"/>
<property name="test.work.dir" location="build/test-work"/>
<property name="test.report.dir" location="build/test-reports"/>

<target name="prepare-test-data" depends="compile-test">
    <delete dir="${test.work.dir}"/>
    <mkdir dir="${test.work.dir}/input"/>
    <mkdir dir="${test.work.dir}/output"/>

    <copy todir="${test.work.dir}/input">
        <fileset dir="${test.data.dir}/input"/>
    </copy>

    <mkdir dir="${test.report.dir}"/>
</target>
```

This target guarantees tests start with a fresh copy of fixtures. If tests overwrite or delete files inside `build/test-work/input`, the original data in `test-data/input` remains intact.

### Passing the working path to tests

The test runner task can pass properties to the test JVM. With Ant's classic JUnit task:

```xml
<junit fork="true">
    <sysproperty
        key="test.work.dir"
        value="${test.work.dir}"/>
</junit>
```

In a Java test, read it with:

```java
String workDir = System.getProperty("test.work.dir");
```

Thus tests do not have to hardcode the `build/test-work` path. The working directory can be changed via an Ant property or CI configuration.

## 5. Creating separate test data for each run

If multiple runs or multiple tests write to the same directory, they can overwrite each other's data. This is especially likely when parallel testing is enabled or multiple jobs run on the same workspace.

You can add an identifier to the workspace:

```xml
<property name="test.run.id" value="local"/>
<property
    name="test.work.dir"
    location="build/test-work/${test.run.id}"/>
```

When running:

```bash
ant -Dtest.run.id=ci-1042 test
```

tests use `build/test-work/ci-1042`. Another job can use a different identifier to avoid writing to shared data.

If tests run in parallel within the same JVM or the same job, creating a per-job directory alone is not enough. Each test or each worker needs a unique subdirectory name, or tests must create temporary files themselves using an appropriate Java/JUnit API. Avoid using fixed filenames like `output.txt` across concurrent tests.

### Database data

For tests using a database:

- Create a dedicated test schema or dataset.
- Use unique identifying keys per test or per run.
- Reset the database to a deterministic state before tests begin.
- Use transaction rollbacks where appropriate for the test architecture.
- Never point regular test targets at a production database.
- Delete only records created by tests, avoiding unconditional broad deletes.

Ant can orchestrate scripts or database preparation tools, but fixture creation and restoration rules should be designed explicitly. Do not rely on an earlier test running first to create data for another test.

## 6. Running tests and saving reports

Ant's classic JUnit task can run a group of tests and write reports:

```xml
<target name="run-tests" depends="prepare-test-data">
    <junit
        fork="true"
        printsummary="yes"
        haltonfailure="false"
        haltonerror="false"
        failureproperty="tests.failed"
        errorproperty="tests.error">

        <classpath refid="test.classpath"/>

        <sysproperty
            key="test.work.dir"
            value="${test.work.dir}"/>

        <formatter type="plain"/>
        <formatter type="xml"/>

        <batchtest todir="${test.report.dir}">
            <fileset dir="${test.classes.dir}">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
```

In this example:

- `fork="true"` runs tests in a separate JVM.
- `test.classpath` provides application classes, test classes, and libraries needed for tests.
- `sysproperty` passes the data directory into the test JVM.
- Formatters generate logs or XML reports as configured.
- `batchtest` locates test classes matching the pattern.
- `failureproperty` and `errorproperty` record failure status so the build can process it after the test task finishes.
- `haltonfailure="false"` and `haltonerror="false"` allow the target to proceed to run cleanup and determine the build status afterward.

The `junit` task belongs to Ant's optional tasks and requires the JUnit library and compatible dependencies per the documentation for the version in use. The nested classpath in `<junit>` is the classpath of the test runner and test classes; it does not substitute for installing the required task implementation for Ant.

For JUnit Platform, Ant provides the `junitlauncher` task in supported versions. Its syntax and engine declaration differ from the classic `junit` task. Use the task suited to the project's framework and Ant versions.

## 7. Cleaning up data after tests

Cleanup should be narrowly scoped. If tests create data under `build/test-work`, the cleanup target should delete only that directory:

```xml
<target name="clean-test-data">
    <delete dir="${test.work.dir}"/>
</target>
```

Do not use overly broad paths such as `${basedir}` or a parent directory containing both source code and fixtures. In particular, do not construct a cleanup path from an unchecked property if its value could point outside the project workspace.

You can separate test data cleanup from full build output cleanup:

```xml
<target name="clean-test-data">
    <delete dir="${test.work.dir}"/>
</target>

<target name="clean-test-output">
    <delete dir="${test.classes.dir}"/>
    <delete dir="${test.report.dir}"/>
</target>

<target name="clean-test" depends="clean-test-data,clean-test-output"/>
```

Splitting targets lets you choose between keeping reports or deleting all outputs. In CI, it is usually best to preserve test reports when a job fails so artifacts can be downloaded and root causes analyzed.

### Cleaning data after tests while keeping reports

A workflow can run tests, delete temporary data directories, and only then fail the build if any test had errors:

```xml
<target name="test" depends="run-tests">
    <delete dir="${test.work.dir}"/>

    <fail
        if="tests.failed"
        message="Some tests failed. See reports in ${test.report.dir}."/>

    <fail
        if="tests.error"
        message="Errors occurred while running tests. See reports in ${test.report.dir}."/>
</target>
```

In this configuration, the JUnit task is instructed not to halt the target immediately when tests fail; Ant can proceed to the `delete` command and then signal build failure with `fail`. Reports reside outside `test.work.dir`, so they remain available for analysis.

This pattern handles failure results recorded by the JUnit task via properties. If the task throws a configuration error or a severe Ant error before reaching the cleanup step, subsequent targets may still not run. Therefore, test code should also release resources itself in `finally`, `@AfterEach`, or the framework's corresponding teardown mechanism.

## 8. Preserving data when investigating failures

Sometimes temporary data is crucial evidence for reproducing a bug. You can allow callers to keep the working area using a property:

```xml
<target name="clean-test-data" unless="keep.test.data">
    <delete dir="${test.work.dir}"/>
</target>
```

Normal run:

```bash
ant test
```

The cleanup target executes and deletes temporary data.

Keep data for investigation:

```bash
ant -Dkeep.test.data=true test
```

A target with `unless="keep.test.data"` is skipped if the property exists.

Note that `if` and `unless` attributes on targets check for **the existence of the property**, rather than evaluating strings `true` or `false` as booleans. Therefore, passing `-Dkeep.test.data=false` still defines the property, and cleanup will still be skipped. If true boolean value checking is needed, create a conditional property using the `<condition>` task and use the resulting property name.

When preserving test data, log the kept path clearly and avoid saving sensitive data into CI artifacts. Once enough information has been gathered, use the cleanup target to delete the working directory.

## 9. Managing resources outside the filesystem

Tests may use additional resources such as:

- Dedicated databases or schemas.
- Queues, buckets, or shared directories.
- Auxiliary processes or local test servers.
- Sockets, ports, or network connections.
- Test accounts and authentication credentials.

Ant can invoke scripts to prepare and clean up these resources through appropriate targets or tasks. However, clear ownership rules are needed: whichever test creates a resource must be responsible—either in the test or teardown workflow—for releasing it.

Example target-level workflow:

```xml
<target name="prepare-integration-test">
    <echo message="Preparing isolated integration-test environment"/>
    <!-- Invoke project-managed tool/script to create test resources -->
</target>

<target name="integration-test" depends="prepare-integration-test">
    <echo message="Run integration tests here"/>
</target>

<target name="teardown-integration-test">
    <echo message="Release integration-test resources"/>
    <!-- Invoke corresponding teardown tool/script -->
</target>
```

This is an orchestration skeleton. Actual creation and deletion commands depend on project infrastructure. The teardown script must receive the exact identifier of created resources so it deletes only resources belonging to the current test run.

For processes or connections created from Java code, close them inside `finally` or `try-with-resources`. Do not rely solely on a `clean` target at the end of the build because tests may be canceled midway or the JVM may exit abnormally.

## 10. Ensuring tests are repeatable

A good test should produce the same result when run standalone, rerun multiple times, or run on a CI machine. To achieve that:

- Do not modify original fixtures in source control.
- Recreate mutable input data on each run.
- Use a separate working directory per job or per parallel test.
- Delete old outputs before creating fresh fixtures.
- Do not depend on execution order between tests.
- Pin timezone, locale, and encoding if results depend on the environment.
- Supply endpoint configuration and test settings through explicit properties.
- Never use production data in regular tests.
- Store reports in a separate directory so temporary data cleanup does not delete reports.
- Use teardown in test code to release resources even when assertions fail.

Example pinning timezone and encoding for the test JVM:

```xml
<junit fork="true" printsummary="yes">
    <sysproperty key="user.timezone" value="UTC"/>
    <sysproperty key="file.encoding" value="UTF-8"/>
    <sysproperty key="test.work.dir" value="${test.work.dir}"/>
    <classpath refid="test.classpath"/>
</junit>
```

`file.encoding` and how the JVM handles default encodings can depend on the Java version. For files, it is better to specify the encoding directly in read/write APIs instead of relying solely on JVM defaults. For example, use `StandardCharsets.UTF_8` in Java code when reading UTF-8 data.

## 11. Complete combined build file example

The following example combines compile, resource copying, fixture preparation, test execution, cleanup, and report preservation:

```xml
<project name="test-lifecycle" default="test" basedir=".">

    <property name="main.src.dir" location="src/main/java"/>
    <property name="main.resources.dir" location="src/main/resources"/>
    <property name="test.src.dir" location="src/test/java"/>
    <property name="test.resources.dir" location="src/test/resources"/>
    <property name="test.data.dir" location="test-data"/>

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="test.work.dir" location="${build.dir}/test-work"/>
    <property name="test.report.dir" location="${build.dir}/test-reports"/>
    <property name="test.run.id" value="local"/>

    <path id="main.classpath">
        <pathelement location="lib/application-api.jar"/>
    </path>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="lib/application-api.jar"/>
        <pathelement location="lib/junit.jar"/>
    </path>

    <target name="clean-test-data">
        <delete dir="${test.work.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac
            srcdir="${main.src.dir}"
            destdir="${classes.dir}"
            includeantruntime="false"
            encoding="UTF-8">
            <classpath refid="main.classpath"/>
        </javac>
        <copy todir="${classes.dir}">
            <fileset dir="${main.resources.dir}" erroronmissingdir="false"/>
        </copy>
    </target>

    <target name="compile-test" depends="compile">
        <mkdir dir="${test.classes.dir}"/>
        <javac
            srcdir="${test.src.dir}"
            destdir="${test.classes.dir}"
            includeantruntime="false"
            encoding="UTF-8">
            <classpath refid="test.classpath"/>
        </javac>
        <copy todir="${test.classes.dir}">
            <fileset dir="${test.resources.dir}" erroronmissingdir="false"/>
        </copy>
    </target>

    <target name="prepare-test" depends="compile-test,clean-test-data">
        <mkdir dir="${test.work.dir}/${test.run.id}/input"/>
        <mkdir dir="${test.work.dir}/${test.run.id}/output"/>
        <mkdir dir="${test.report.dir}"/>
        <copy todir="${test.work.dir}/${test.run.id}/input">
            <fileset dir="${test.data.dir}/input"/>
        </copy>
    </target>

    <target name="run-tests" depends="prepare-test">
        <junit
            fork="true"
            printsummary="yes"
            haltonfailure="false"
            haltonerror="false"
            failureproperty="tests.failed"
            errorproperty="tests.error">
            <classpath refid="test.classpath"/>
            <sysproperty
                key="test.work.dir"
                value="${test.work.dir}/${test.run.id}"/>
            <sysproperty key="user.timezone" value="UTC"/>
            <formatter type="plain"/>
            <formatter type="xml"/>
            <batchtest todir="${test.report.dir}">
                <fileset dir="${test.classes.dir}">
                    <include name="**/*Test.class"/>
                </fileset>
            </batchtest>
        </junit>
    </target>

    <target name="test" depends="run-tests">
        <delete dir="${test.work.dir}/${test.run.id}"
                quiet="true"
                failonerror="false"/>
        <fail if="tests.failed"
              message="Tests failed. See ${test.report.dir}."/>
        <fail if="tests.error"
              message="Test execution errors occurred. See ${test.report.dir}."/>
    </target>

    <target name="clean-test">
        <delete dir="${test.work.dir}"/>
        <delete dir="${test.classes.dir}"/>
        <delete dir="${test.report.dir}"/>
    </target>

</project>
```

Run tests:

```bash
ant test
```

Run with a specific identifier:

```bash
ant -Dtest.run.id=ci-1042 test
```

Delete all test data and reports:

```bash
ant clean-test
```

In this example, the `test` target deletes the current run's working directory while keeping `test-reports`. Only `clean-test` deletes both reports and test classes. Adjust this lifecycle to CI requirements: if reports must be preserved when a job fails, do not invoke `clean-test` right after tests.

Note: the `prepare-test` target calls `clean-test-data` to establish a fresh state. If running multiple jobs in parallel inside the same workspace, deleting the entire `test.work.dir` like this is unsafe for other jobs. When running in parallel, use a separate workspace per job or delete only the directory matching the current run identifier before preparing data.

## 12. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Tests read resources on local machine but fail on CI | Resources not copied to test classpath or paths depend on working directory | Copy `src/test/resources` to test classes and read via classloader |
| Tests fail on the second run | Leftover data or outputs from previous run | Clean the working directory before creating fixtures |
| Fixtures in repository are modified | Tests edit source files directly | Copy fixtures to the working area and edit only the copy |
| Multiple tests overwrite the same file | Shared filename or directory during parallel runs | Create separate working areas per test/job |
| Build reports success even though tests failed | Test task configured not to halt build without checking result properties | Use `failureproperty`/`errorproperty` and `fail` after cleanup |
| Reports disappear after test failures | Cleanup deletes the directory containing reports too | Separate `test-work` and `test-reports` |
| Cleanup deletes wrong data | Deletion path too broad or mispointed property | Delete only dedicated subdirectories; verify properties and base directory |
| Resources have different encodings across machines | Relying on JVM or OS default encoding | Explicitly specify UTF-8 in build and read/write code |
| Tests depend on execution order | One test creates data for another test | Have each test prepare its own fixtures and teardown |

## 13. Key takeaways

- Separate test source code, test resources, original fixtures, temporary data, and reports into distinct areas.
- Do not modify fixtures directly in the repository; copy them to a working directory before tests mutate data.
- Put `src/test/resources` on the test classpath so tests load them via the classloader.
- Create isolated data per run or per test when parallel execution is possible.
- Use a setup target to prepare fixtures and a cleanup target to clean only the temporary data area.
- Keep test reports in a dedicated directory so they can still be analyzed when tests fail.
- Combine `failureproperty`, `errorproperty`, and `fail` if cleanup is needed before marking the build failed.
- Use teardown in test code to close resources even when assertions or the test runner encounter errors.
- Do not use production data for regular tests and do not delete directories outside controlled scopes.

A reliable testing workflow starts with deterministic input data, runs in an isolated working area, and ends with clearly scoped cleanup. When fixtures, resources, reports, and temporary data have separate lifecycles, tests become easier to repeat, easier to diagnose, and more stable in CI.
