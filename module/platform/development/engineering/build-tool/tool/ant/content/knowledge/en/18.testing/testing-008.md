# Setting Timeouts and Controlling Build Halts When Tests Fail

In Apache Ant, testing is a step in the build process. A test suite can run too long due to an infinite loop, waiting on an external service, or a deadlock; tests can also terminate with an assertion failure or an exception. The build needs time limits and clear rules to decide when to continue and when to halt with a failure status.

For JUnit, Ant's **junit** task provides two groups of controls:

- **timeout** limits the execution time of tests in a separated JVM (forked JVM).
- **haltonfailure**, **haltonerror**, **failureproperty**, and **errorproperty** control how Ant reacts to test failures or errors.

You need to combine these attributes with target and dependency structure so test outcomes determine the final build status.

## 1. The junit task in an Ant workflow

The **junit** task runs tests using the JUnit framework. Ant allows declaring a single test class via the **test** element or multiple test classes via **batchtest**.

Example for a single test class:

~~~xml
<junit printsummary="yes">
    <test name="com.example.ServiceTest"/>
</junit>
~~~

Example running multiple test classes by pattern:

~~~xml
<junit printsummary="yes">
    <batchtest>
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

In an actual workflow, tests need a classpath containing compiled classes, test classes, and JUnit libraries. Ant's JUnit task is an optional task: **ant-junit.jar** and **junit.jar** must be available via a library loading mechanism supported by the Ant version in use. JUnit is not bundled by default in every Ant distribution.

Example classpath:

~~~xml
<junit>
    <classpath>
        <pathelement location="build/classes"/>
        <pathelement location="build/test-classes"/>
        <fileset dir="lib">
            <include name="junit*.jar"/>
            <include name="hamcrest*.jar"/>
        </fileset>
    </classpath>
    <!-- test or batchtest -->
</junit>
~~~

If Ant does not recognize the **junit** task, check how **ant-junit.jar** is installed or loaded. If the task is recognized but JUnit classes cannot be found, check the JUnit runtime on the classpath.

Ant's JUnit task supports JUnit 3 and JUnit 4. For JUnit 5 projects, look at the **junitlauncher** task and configure the appropriate engine; do not assume every option of the legacy junit task applies verbatim to junitlauncher.

## 2. Why run tests in a separate JVM with fork?

The **fork** attribute determines whether tests run in Ant's JVM or in a child JVM:

~~~xml
<junit fork="true">
    <!-- test definitions -->
</junit>
~~~

By default **fork="false"**, meaning tests run in the same JVM as Ant. When fork is enabled:

- Tests run in a separate Java process.
- Execution time can be limited using the **timeout** attribute.
- Tests are better isolated from Ant JVM's static state or system properties.
- A test calling **System.exit()** or **Runtime.exit()** does not directly terminate the Ant process.
- Ant can terminate the child JVM when tests exceed the timeout.

To use Ant's timeout, **fork="true"** must be enabled. If fork is off, the timeout attribute is ignored.

### forkmode controls the number of JVMs

When fork is enabled, the **forkmode** attribute controls how Ant distributes tests across JVMs:

| Value | Execution behavior |
|---|---|
| **perTest** | Each test class runs in a separate JVM; this is the default |
| **perBatch** | Each batchtest element runs in one JVM |
| **once** | Attempts to run all tests in a single JVM |

Even when set to **once**, Ant may still have to create multiple JVMs if tests have incompatible settings for attributes such as haltonerror, haltonfailure, errorproperty, failureproperty, or filtertrace.

Isolated forking helps bound the process and prevents some forms of cross-test interference. However, it also carries JVM startup overhead; choose forkmode based on test organization and isolation needs.

## 3. Setting timeout in milliseconds

The **timeout** attribute of the junit task accepts a number of milliseconds:

~~~xml
<junit fork="true" timeout="60000">
    <test name="com.example.ServiceTest"/>
</junit>
~~~

A value of **60000** equals 60 seconds. If test execution exceeds the allowed time, Ant cancels running the tests in the forked JVM.

| Timeout | Duration |
|---:|---:|
| 5000 | 5 seconds |
| 15000 | 15 seconds |
| 60000 | 1 minute |
| 180000 | 3 minutes |
| 300000 | 5 minutes |

Choose a timeout based on normal suite duration, the CI environment, and wait times for external services. Too short a timeout can fail valid tests under heavy CI load; too long a timeout makes the build hang for a long time before detecting issues.

### Timeout depends on fork

The following example declares a timeout, but it has no effect because fork is disabled:

~~~xml
<junit fork="false" timeout="30000">
    <batchtest>
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

To have Ant enforce the limit, enable fork:

~~~xml
<junit fork="true"
       timeout="30000"
       forkmode="perTest">
    <batchtest>
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

### Timeout is not always per individual test method

When multiple tests share one JVM, timeout applies to the total duration of the test group running in that JVM. With **forkmode="once"**, all tests are grouped into one process if configuration allows; with **perBatch**, tests in a batch share a process. Therefore, timeout should not be interpreted as giving each method its own individual clock.

The default **perTest** spawns a JVM per test class. If a class has multiple methods, Ant's limit still applies to the execution time of that group of tests in that JVM.

If strict per-method limits are required, use timeouts supported by the test framework itself, such as **@Test(timeout=...)** in JUnit 4 or **@Timeout** in JUnit 5, while verifying compatibility with the JUnit version running.

### What happens on timeout?

When a forked test exceeds the time limit, Ant terminates the child JVM. Because the JVM is forcefully stopped, cleanup methods such as **tearDown()** may not run. If tests open files, hold locks, create containers, or start services outside the JVM, an independent cleanup step is needed in the build workflow.

Timeout is a safeguard protecting the build from a non-terminating test process; it does not guarantee that all resources created by tests are automatically released.

## 4. Stopping the build immediately on test failure with haltonfailure

The **haltonfailure** attribute controls stopping the build if a test fails:

~~~xml
<junit fork="true"
       haltonfailure="true">
    <batchtest>
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

When a failure occurs, the junit task reports an error to Ant and the build stops at that task. Subsequent tasks in the target or downstream dependent targets do not run.

By default **haltonfailure="false"**. Without setting this attribute, Ant may record test failures yet continue the build. That can cause a pipeline to finish successfully if no other step checks the results.

If tests are a mandatory condition before packaging or releasing, enable **haltonfailure="true"** or manually inspect result properties and invoke the **fail** task afterward.

## 5. Distinguishing failures and errors with haltonerror

JUnit distinguishes two types of outcomes:

- **Failure** is usually a failed assertion, e.g., expected 10 but actual was 8.
- **Error** is usually an unexpected exception during test execution, such as a NullPointerException or test setup failure.

The **haltonerror** attribute controls stopping the build when an error occurs:

~~~xml
<junit fork="true"
       haltonfailure="true"
       haltonerror="true">
    <!-- test definitions -->
</junit>
~~~

Both attributes default to off. Explicitly setting both makes it clear to readers that the build must stop when invalid test outcomes occur.

Note: Ant documentation describes **haltonfailure** as stopping on test failures, and errors are also counted as failures. Thus, haltonfailure already includes errors under the failure rule; haltonerror is a separate option to express and control the error case explicitly. In fail-fast builds, both are usually set to true to make the intent explicit.

If you need to run cleanup after tests finish before marking the build as failed, do not enable fail-fast immediately at the junit task. In that case, you can use failureproperty and errorproperty.

## 6. Recording results with failureproperty and errorproperty

Instead of halting immediately, the junit task can set properties when tests encounter issues:

- **failureproperty**: name of the property set when a failure occurs. Errors are also counted as failures.
- **errorproperty**: name of the property set when an error occurs.

Example:

~~~xml
<junit fork="true"
       timeout="60000"
       haltonfailure="false"
       haltonerror="false"
       failureproperty="tests.failed"
       errorproperty="tests.error">
    <test name="com.example.ServiceTest"/>
</junit>
~~~

If a test fails, Ant sets **tests.failed**. If a test has an error, Ant additionally sets **tests.error**. If no corresponding outcome occurs, the property is not created.

You can check the outcome using a conditional target:

~~~xml
<target name="report-test-failure" if="tests.failed">
    <echo message="One or more tests failed."/>
</target>
~~~

Or invoke the fail task:

~~~xml
<fail if="tests.failed"
      message="Build stopped because automated tests failed."/>
~~~

The fail task terminates the build with an error status if the specified property exists.

### Properties are only set when the event occurs

Standard Ant properties are set-once. Do not pre-declare:

~~~xml
<property name="tests.failed" value="false"/>
~~~

and expect the junit task to change it to true. Because the property already exists, the junit task cannot overwrite that value through normal property mechanics.

Let failureproperty and errorproperty create the properties themselves when the corresponding outcome occurs. This is also why target **if="tests.failed"** works properly: it checks for the existence of the property, not the text string true/false.

## 7. Running cleanup before failing the build

Some workflows must always clean up the test environment after running, even when tests fail. For example, a build might start a temporary server, run integration tests, and then stop the server.

If using **haltonfailure="true"**, the junit task halts the build immediately on test failure; a stop-server task placed afterward might not run.

You can record errors, run cleanup, and then call fail:

~~~xml
<target name="integration-test">
    <antcall target="start-test-server"/>

    <junit fork="true"
           forkmode="perTest"
           timeout="120000"
           haltonfailure="false"
           haltonerror="false"
           failureproperty="tests.failed"
           errorproperty="tests.error">
        <classpath>
            <pathelement location="build/classes"/>
            <pathelement location="build/test-classes"/>
            <fileset dir="lib">
                <include name="junit*.jar"/>
                <include name="hamcrest*.jar"/>
            </fileset>
        </classpath>
        <formatter type="plain"/>
        <batchtest todir="build/reports">
            <fileset dir="build/test-classes">
                <include name="**/*IT.class"/>
            </fileset>
        </batchtest>
    </junit>

    <antcall target="stop-test-server"/>

    <fail if="tests.failed"
          message="Integration tests failed; see build/reports."/>
</target>
~~~

Sequence:

1. Start the service required for testing.
2. Run integration tests with a timeout and record results.
3. Stop the service.
4. If there was a test failure or error, the fail task fails the build.

Because **failureproperty** includes errors as well, checking **tests.failed** alone is sufficient if all test errors must fail the build. You can also check **tests.error** to print a separate message for error cases.

This pattern handles cleanup after normal test outcomes, including test failures or timeouts reported back by the JUnit task. If the junit task itself cannot launch due to a missing classpath, misconfiguration, or severe initialization error, the task may throw an Ant error before subsequent commands run. For complex environments, external cleanup or appropriate error handling is needed even for test startup errors.

## 8. Combining timeout, fail-fast, and reporting in a test target

The following example is a standalone test target using batchtest, timeout, formatters, and fail-fast:

~~~xml
<target name="test" depends="test-compile"
        description="Run all JUnit tests with a time limit">

    <mkdir dir="build/reports"/>

    <junit printsummary="yes"
           fork="true"
           forkmode="perTest"
           timeout="60000"
           haltonfailure="true"
           haltonerror="true">

        <classpath>
            <pathelement location="build/classes"/>
            <pathelement location="build/test-classes"/>
            <fileset dir="lib">
                <include name="junit*.jar"/>
                <include name="hamcrest*.jar"/>
            </fileset>
        </classpath>

        <formatter type="plain"/>
        <formatter type="xml"/>

        <batchtest todir="build/reports">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>

    </junit>
</target>
~~~

Meaning:

- **depends="test-compile"** ensures test classes are compiled.
- **fork="true"** lets Ant enforce timeouts by controlling the child JVM.
- **forkmode="perTest"** isolates each test class in its own JVM.
- **timeout="60000"** sets a 60-second execution limit for the corresponding test JVM.
- **haltonfailure** and **haltonerror** halt the build when tests do not pass.
- **formatter** generates plain text and XML reports in the reports directory.
- **batchtest** selects classes whose names end with Test.class.

If a test class needs more than 60 seconds because it starts an integration environment, consider a separate suitable timeout or split test groups by runtime. Do not raise the timeout for the entire suite just to mask a single hanging test.

## 9. Making tests a mandatory condition before packaging

Creating a test target alone is not enough; the package or release target must depend on the test target if the workflow requires passing tests before releasing.

~~~xml
<target name="compile">
    <!-- Compile main source code -->
</target>

<target name="test-compile" depends="compile">
    <!-- Compile test source code -->
</target>

<target name="test" depends="test-compile">
    <!-- Run JUnit with timeout and haltonfailure -->
</target>

<target name="package" depends="test"
        description="Package after tests pass">
    <!-- Create JAR or ZIP -->
</target>
~~~

When the user runs **ant package**, Ant processes the dependency chain in order:

~~~text
compile → test-compile → test → package
~~~

If the junit task stops the build due to a failure or timeout, the package target is not executed. This puts test outcomes into Ant's orchestration flow instead of relying on users remembering to run the test target.

In CI, invoke the final target that depends on tests, such as **ant package** or **ant verify**. If the pipeline only calls **ant compile**, tests may not run.

## 10. Distinguishing Ant's timeout from timeouts in test frameworks

There are two timeout levels to distinguish:

| Control level | Purpose | Scope |
|---|---|---|
| Ant JUnit task timeout | Prevent the test JVM from running too long | Forked JVM; when multiple tests share a JVM, the limit applies to the group's total time |
| JUnit/test framework timeout | Limit the time of a single test method or test section | According to the JUnit version's mechanism and annotation/API used |

With JUnit 4, a test method can use:

~~~java
@Test(timeout = 5000)
public void respondsWithinFiveSeconds() {
    service.respond();
}
~~~

This limit is handled by JUnit at the test method level. It differs from Ant's timeout, which only works when forked and controls the test process.

With JUnit 5, you can use the **@Timeout** annotation when running via the JUnit Jupiter engine. When using Ant, pick a compatible task and libraries—usually **junitlauncher** for JUnit Platform—rather than assuming the legacy junit task meant for JUnit 3/4.

Combining framework-level timeouts and process-level timeouts can provide two layers of protection: the framework catches slow methods, while Ant protects the build if the whole test JVM hangs or the framework cannot terminate itself.

## 11. Reading reports and distinguishing causes of build halts

A build can halt for several reasons:

- Assertion failure in a test.
- Unexpected exception in a test.
- Timeout causing the forked JVM to be terminated.
- Test class or JUnit library not found.
- Child JVM startup error or task misconfiguration.

These cases require different diagnostics. Plain/XML formatters help pinpoint which test failed and its stack trace; Ant logs help determine whether the task could launch the JVM.

For example, enable summary and XML reporting:

~~~xml
<junit printsummary="yes"
       fork="true"
       timeout="60000"
       haltonfailure="false"
       failureproperty="tests.failed">
    <formatter type="plain"/>
    <formatter type="xml"/>
    <test name="com.example.ServiceTest" todir="build/reports"/>
</junit>
~~~

If the build continues after failure, ensure there is a step checking **tests.failed** and invoking fail before finishing the verify/package target. Otherwise, the pipeline might report success even though test reports contain errors.

## 12. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Test hangs but timeout has no effect | **fork** is false | Enable **fork="true"** |
| Build stops too late | Timeout too large or tests share a JVM | Adjust timeout, use **forkmode="perTest"** when isolation is needed |
| Individual test methods do not get separate timeouts | Ant's timeout limits the JVM/group, not a separate clock per method | Use JUnit framework timeout per method |
| Test fails but build still succeeds | **haltonfailure** defaults to false and property is not checked | Enable haltonfailure or use failureproperty followed by fail |
| Assertion fails and cleanup does not run | Fail-fast stops at the junit task | Record failure with property, run cleanup, then invoke fail |
| JVM is stopped but tearDown does not run | Timeout terminates the forked process | Use independent cleanup for external services/resources |
| JUnit task not recognized | Missing ant-junit.jar or incorrect task configuration | Check Ant optional libraries |
| Test classes not found | Missing test output or wrong classpath | Check test-compile, classpath, and batchtest pattern |
| Reports do not appear | Missing formatter or invalid output directory | Declare formatter and create reports directory |
| Pipeline does not stop despite failing tests | CI invokes a target that does not depend on tests | Make tests a dependency of verify/package or invoke the test target |

## 13. Design principles

- Use **fork="true"** when Ant-level timeout or test JVM isolation is needed.
- Specify timeout in milliseconds and choose it based on realistic CI durations.
- Understand **forkmode** before setting a timeout: multiple tests sharing a JVM share the total time limit.
- Use **haltonfailure="true"** when fail-fast is desired; also set **haltonerror="true"** to make the policy for test errors explicit.
- Use **failureproperty** and **errorproperty** when cleanup or report collection is needed before failing the build.
- Do not pre-declare result properties as the string false because Ant properties are not overwritten in the usual way.
- Ensure package/release targets depend on the test target if testing is mandatory.
- Save plain/XML reports so CI and developers know which tests failed.
- Use JUnit-level timeouts per method when finer-grained limits than Ant's JVM-level timeout are needed.
- Prepare independent cleanup for external resources because a timed-out JVM may skip teardown.

Timeout protects the workflow from runaway tests; haltonfailure, haltonerror, and result properties determine how the build responds to non-passing tests. When combining these two control groups properly with target dependencies, Ant can halt at the right time, still clean up required resources, and guarantee artifacts are packaged only after tests pass.

## References

- [Apache Ant — JUnit Task](https://ant.apache.org/manual/Tasks/junit.html)
- [Apache Ant — JUnitLauncher Task](https://ant.apache.org/manual/Tasks/junitlauncher.html)
- [Apache Ant — Fail Task](https://ant.apache.org/manual/Tasks/fail.html)
