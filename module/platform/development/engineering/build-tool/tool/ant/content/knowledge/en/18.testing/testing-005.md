# Selecting Test Classes, Test Groups, and Tags Appropriate for Each Task

## Objectives

A Java project can have many test classes with different execution times and purposes. A fast testing task might run only unit tests; an integration task needs additional database or service tests; a release task might run the entire test suite.

Apache Ant allows selecting the testing scope at multiple levels:

1. **Test class**: choose exactly which classes are included in a run.
2. **Test method**: restrict to one or a few methods within a class.
3. **Group or tag**: select tests by meaning such as `smoke`, `fast`, `integration`, `database`, or `slow`.
4. **Task condition**: run the test section only when the appropriate property is enabled.

The syntax depends on the framework in use. Ant has the `junit` task for JUnit 3/4, the `junitlauncher` task for JUnit Platform/JUnit 5, and TestNG provides its own Ant task. You need to pick the right mechanism for the framework rather than mixing up attributes.

## 1. Selecting tests by class

### 1.1. Running a single class with junit

The `junit` task has a `test` sub-element to run a single class by its fully qualified name:

~~~xml
<junit printsummary="yes" haltonfailure="yes">
    <classpath>
        <pathelement location="build/classes"/>
        <pathelement location="build/test-classes"/>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
    </classpath>
    <formatter type="plain"/>
    <test name="com.example.user.UserServiceTest"/>
</junit>
~~~

The `name` attribute is the fully qualified class name, including package. This approach fits when needing to rerun a recently failed class, investigate an error in one module, or create a dedicated target for a critical class.

### 1.2. Running multiple classes with batchtest

When needing to select multiple classes by naming rules, use `batchtest` together with a FileSet:

~~~xml
<junit printsummary="yes" haltonfailure="yes">
    <classpath refid="test.classpath"/>
    <formatter type="plain"/>
    <batchtest todir="build/test-reports">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
            <exclude name="**/manual/**"/>
            <exclude name="**/*AbstractTest.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

BatchTest collects resources matching the patterns and derives test class names from `.java` or `.class` files. In the example:

- `**/*Test.class` selects classes ending in Test across all packages.
- `**/manual/**` excludes tests that require manual execution.
- `**/*AbstractTest.class` excludes base classes that are not standalone tests.

Point the FileSet to the directory containing compiled tests if the target runs after the test compilation step. If scanning the source directory, patterns must match `.java` files and package structure.

### 1.3. Include and exclude patterns

FileSet uses patterns relative to its root directory:

| Pattern | Meaning |
|---|---|
| `**/*Test.class` | Classes ending with Test in all packages |
| `**/*Tests.class` | Classes ending with Tests |
| `**/service/**` | All resources under a service package/directory |
| `com/example/**` | All resources under package com.example |
| `**/Slow*Test.class` | Test classes starting with Slow |
| `**/*IntegrationTest.class` | Integration test classes by naming convention |

Include determines the candidate set; exclude removes resources you do not want to run. Without an include, FileSet may default to selecting all matching resources in the directory. Therefore, set explicit includes for test suites.

Consistent class names such as `UserServiceTest`, `PaymentIntegrationTest`, or `DatabaseSlowTest` make class selection straightforward. However, class names only describe conventions; tags or groups are better suited when classifying by behavior.

### 1.4. Skipping non-test classes

The `junit` task supports the `skipNonTests` attribute on `test` and `batchtest`. When enabled, Ant tries to exclude classes that do not contain valid JUnit tests before passing them to the runner:

~~~xml
<junit printsummary="yes" haltonfailure="yes">
    <classpath refid="test.classpath"/>
    <batchtest todir="build/test-reports" skipNonTests="true">
        <fileset dir="build/test-classes">
            <include name="**/*.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

This is useful if the directory contains many utility or helper classes. Even so, specific patterns such as `**/*Test.class` are usually easier to understand and scan less broadly.

## 2. Selecting test methods

### 2.1. JUnit task

The `test` element of the `junit` task has a `methods` attribute to run only the listed methods:

~~~xml
<junit printsummary="yes" haltonfailure="yes">
    <classpath refid="test.classpath"/>
    <formatter type="plain"/>
    <test name="com.example.user.UserServiceTest"
          methods="createsUser, rejectsDuplicateEmail"/>
</junit>
~~~

Method names are comma-separated. This is useful when a class has many tests but only a few methods under investigation need to be rerun.

### 2.2. JUnitLauncher

The `junitlauncher` task also supports the `test` element with the `methods` attribute:

~~~xml
<junitlauncher haltOnFailure="true" printSummary="true">
    <classpath refid="junit5.test.classpath"/>
    <test name="com.example.user.UserServiceTest"
          methods="createsUser, rejectsDuplicateEmail"/>
</junitlauncher>
~~~

If you want to scan multiple classes by pattern, use `testclasses` instead of declaring individual `test` elements.

Selecting methods is suitable when you need to quickly reproduce a specific failure or run a method under a debugger/profiler. Select the whole class when methods are normally treated as a unit and you want to preserve shared lifecycle. Avoid maintaining long method lists in a buildfile if tags or groups can express the same intent more stably.

## 3. What are test groups and tags?

Groups and tags label tests by purpose or characteristic. They allow selecting tests by meaning instead of relying entirely on class names.

| Label | Meaning | When typically run |
|---|---|---|
| `smoke` | Quick check of core functionality | After build or deploy |
| `fast` | Fast-running unit tests | During development and CI |
| `integration` | Tests interactions between components | On CI or before merge |
| `database` | Requires a database | When DB environment is ready |
| `network` | Requires network connectivity or external services | In integration environments |
| `slow` | Long-running tests | On a schedule or before release |
| `unstable` | Tests being monitored for flakiness | Under a separate policy |

A test can carry multiple labels, such as both `integration` and `database`.

Distinguish three layers:

- **FileSet patterns** select classes by file name or location.
- **Framework tags/groups** select tests by metadata declared in source code or suites.
- **Ant targets** group build steps and decide which tasks run.

The three layers can work together within the same run.

## 4. JUnit 3/4 with the junit task

### 4.1. Selecting classes and methods

Ant's `junit` task supports JUnit 3 and JUnit 4. It can select one class via `<test>`, multiple classes via `<batchtest>` and a FileSet, or specific methods via the `methods` attribute.

~~~xml
<target name="test-unit" depends="compile-test">
    <junit printsummary="yes" haltonfailure="yes">
        <classpath refid="test.classpath"/>
        <formatter type="plain"/>
        <batchtest todir="build/test-reports/unit">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
                <exclude name="**/*IntegrationTest.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
~~~

The `junit` task does not have generic `includeTags` or `excludeTags` attributes like JUnit Platform. If using JUnit 4 Categories, organize a suite using JUnit 4's runner and then invoke the suite class like a normal test class.

### 4.2. JUnit 4 Categories

JUnit 4 has a Categories mechanism to attach categories to test methods or classes. First, define marker interfaces:

~~~java
public interface FastTests {}
public interface IntegrationTests {}
~~~

Attach categories to methods:

~~~java
import org.junit.Test;
import org.junit.experimental.categories.Category;

public class UserServiceTest {
    @Test
    @Category(FastTests.class)
    public void createsUser() {
        // test logic
    }

    @Test
    @Category(IntegrationTests.class)
    public void storesUserInDatabase() {
        // test logic
    }
}
~~~

Create a suite using the `Categories` runner to select only one category:

~~~java
import org.junit.experimental.categories.Categories;
import org.junit.runner.RunWith;
import org.junit.runners.Suite;

@RunWith(Categories.class)
@Categories.IncludeCategory(FastTests.class)
@Suite.SuiteClasses({
    UserServiceTest.class,
    OrderServiceTest.class
})
public class FastTestSuite {}
~~~

Ant runs the suite class like an ordinary JUnit class:

~~~xml
<junit printsummary="yes" haltonfailure="yes">
    <classpath refid="test.classpath"/>
    <formatter type="plain"/>
    <test name="com.example.suites.FastTestSuite"/>
</junit>
~~~

To create an integration suite, use `@Categories.IncludeCategory(IntegrationTests.class)` and a separate suite class. JUnit 4 Categories are executed by the runner inside JUnit; Ant only selects the suite class. Do not confuse JUnit 4 categories with JUnit 5 tags.

## 5. JUnit 5 tags with junitlauncher

### 5.1. Attaching tags in source code

JUnit 5 uses the `@Tag` annotation to label classes or methods:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class PaymentServiceTest {
    @Test
    @Tag("fast")
    void calculatesTotal() {
        // test logic
    }

    @Test
    @Tag("integration")
    @Tag("database")
    void savesPayment() {
        // test logic
    }
}
~~~

Class-level tags apply to tests in the class; method-level tags describe that individual test. Multiple tags can be attached to the same class or method.

### 5.2. includeTags and excludeTags

The `junitlauncher` task supports `includeTags` and `excludeTags` starting from Apache Ant 1.10.7:

~~~xml
<junitlauncher includeTags="fast,smoke"
               excludeTags="unstable"
               haltOnFailure="true"
               printSummary="true">
    <classpath refid="junit5.test.classpath"/>
    <testclasses outputDir="build/test-reports/fast">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </testclasses>
</junitlauncher>
~~~

- `includeTags` accepts a comma-separated list of tags.
- `excludeTags` excludes tests carrying the corresponding tags.
- If a test carries an excluded tag, it does not run even if it also carries an included tag.

For example, a test carrying both `fast` and `unstable` will be excluded when configured with `includeTags="fast"` and `excludeTags="unstable"`.

### 5.3. Select classes first, filter tags second

The two filters operate at two layers:

1. The FileSet in `testclasses` selects class files by name.
2. JUnit Platform receives those classes and applies includeTags/excludeTags to select the tests that actually run.

For example, scan only the service and repository packages, then run tests with the integration tag:

~~~xml
<junitlauncher includeTags="integration"
               haltOnFailure="true"
               printSummary="true">
    <classpath refid="junit5.test.classpath"/>
    <testclasses outputDir="build/test-reports/integration">
        <fileset dir="build/test-classes">
            <include name="com/example/service/**"/>
            <include name="com/example/repository/**"/>
            <exclude name="**/*AbstractTest.class"/>
        </fileset>
    </testclasses>
</junitlauncher>
~~~

Paths in the FileSet are relative to `build/test-classes`. Patterns must match the actual package structure.

### 5.4. Running a single class or specific methods

~~~xml
<junitlauncher includeTags="integration" haltOnFailure="true">
    <classpath refid="junit5.test.classpath"/>
    <test name="com.example.payment.PaymentServiceTest"
          methods="savesPayment, rejectsInvalidCard"/>
</junitlauncher>
~~~

Tag and method selection both narrow the scope. A method without a matching tag will still not run even if the method name is listed.

### 5.5. Selecting test engines

JUnit Platform can run tests through multiple engines, such as:

- `junit-jupiter` runs JUnit Jupiter tests.
- `junit-vintage` supports JUnit 3/4 tests via the Platform.

Engines can be restricted using `includeEngines` or excluded using `excludeEngines`:

~~~xml
<junitlauncher>
    <classpath refid="junit5.test.classpath"/>
    <testclasses includeEngines="junit-jupiter"
                 outputDir="build/test-reports/jupiter">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </testclasses>
</junitlauncher>
~~~

Engine filters select the framework execution engine; tag filters select test groups within the active engines. To run JUnit 4 via the Platform, Vintage engine and its corresponding libraries are needed on the classpath.

### 5.6. Libraries required for junitlauncher

The `junitlauncher` task requires JUnit Platform libraries and the corresponding engines; they are not fully bundled in the Ant distribution. You need to provide `ant-junitlauncher.jar` as required by Ant and declare the JUnit Platform/Jupiter/Vintage JARs on the classpath.

~~~xml
<path id="junit5.test.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="build/test-classes"/>
    <fileset dir="lib/junit-platform">
        <include name="*.jar"/>
    </fileset>
    <fileset dir="lib/junit-jupiter">
        <include name="*.jar"/>
    </fileset>
</path>
~~~

If the engine or platform launcher is missing, the task may fail to find an engine or discover tests. Manage the JARs with compatible versions.

## 6. TestNG groups with the Ant task

### 6.1. Attaching groups in source code

TestNG uses the `@Test(groups=...)` annotation to assign a method to one or more groups:

~~~java
import org.testng.annotations.Test;

public class CheckoutTest {
    @Test(groups = {"fast", "smoke"})
    public void calculatesSubtotal() {
        // test logic
    }

    @Test(groups = {"integration", "database"})
    public void persistsOrder() {
        // test logic
    }

    @Test(groups = {"slow"})
    public void processesLargeOrder() {
        // test logic
    }
}
~~~

TestNG can include or exclude groups at runtime. One method can belong to multiple groups.

### 6.2. Registering the TestNG Ant task

The TestNG task is provided by TestNG, not Ant's core JUnit tasks. You need to declare a taskdef and provide the TestNG JAR:

~~~xml
<path id="testng.classpath">
    <pathelement location="lib/testng.jar"/>
    <pathelement location="build/classes"/>
    <pathelement location="build/test-classes"/>
</path>

<taskdef name="testng"
         classname="org.testng.TestNGAntTask"
         classpathref="testng.classpath"/>
~~~

The TestNG version must be compatible with the build environment's JDK and Ant. Refer to the Ant task documentation corresponding to the TestNG version in your project.

### 6.3. Selecting classes and groups

Classes can be selected using `classfileset`, and groups using `groups` and `excludedgroups`:

~~~xml
<target name="test-smoke">
    <testng classpathref="testng.classpath"
            groups="smoke"
            excludedgroups="unstable"
            outputdir="build/test-reports/smoke"
            haltonfailure="true">
        <classfileset dir="build/test-classes">
            <include name="**/*Test.class"/>
            <exclude name="**/Abstract*Test.class"/>
        </classfileset>
    </testng>
</target>
~~~

- `classfileset` selects candidate classes.
- `groups="smoke"` tells TestNG to run methods belonging to the smoke group.
- `excludedgroups="unstable"` excludes methods belonging to the unstable group.
- `haltonfailure="true"` fails the build if tests fail.

Groups are separated by commas or spaces in the Ant task. If more complex rules are needed, define groups and suites in `testng.xml`.

### 6.4. Organizing suites with testng.xml

~~~xml
<!DOCTYPE suite SYSTEM "https://testng.org/testng-1.0.dtd">
<suite name="ApplicationSuite">
    <test name="SmokeTests">
        <groups>
            <run>
                <include name="smoke"/>
                <exclude name="unstable"/>
            </run>
        </groups>
        <classes>
            <class name="com.example.user.UserServiceTest"/>
            <class name="com.example.order.OrderServiceTest"/>
        </classes>
    </test>
</suite>
~~~

Ant can run suite files via `xmlfileset`:

~~~xml
<target name="test-suite">
    <testng classpathref="testng.classpath"
            outputdir="build/test-reports"
            haltonfailure="true">
        <xmlfileset dir="config/testng">
            <include name="smoke-suite.xml"/>
        </xmlfileset>
    </testng>
</target>
~~~

The suite XML separates class, method, and group selection from the buildfile. If groups/excludedgroups are also declared on the task, task-level selections may affect or override group configurations in the suite according to TestNG rules. Pick one place as the primary configuration source.

### 6.5. Nested groups and method selection

TestNG allows defining groups that include other groups. For example, `all-fast` can include `smoke` and `unit`.

TestNG also supports including/excluding methods in the suite XML. Method patterns are regular expressions, not FileSet wildcards:

~~~xml
<classes>
    <class name="com.example.user.UserServiceTest">
        <methods>
            <include name="creates.*"/>
            <exclude name="createsLegacyUser"/>
        </methods>
    </class>
</classes>
~~~

Do not use FileSet's `**/*Test.class` syntax inside `<methods>`; the two mechanisms have different pattern rules.

## 7. Organizing targets for each test type

A buildfile typically has separate targets to run the right scope:

| Target | Scope | Purpose |
|---|---|---|
| `test-smoke` | Core, very fast tests | Verification after build/deploy |
| `test-unit` | Unit tests | Run frequently during development |
| `test-integration` | Tests between components | Verify dependencies work together |
| `test-slow` | Slow or resource-heavy tests | Run on a schedule or before release |
| `test-all` | All tests | Pre-release verification |

Example with JUnit 5:

~~~xml
<target name="test-smoke" depends="compile-test">
    <junitlauncher includeTags="smoke"
                   excludeTags="unstable"
                   haltOnFailure="true"
                   printSummary="true">
        <classpath refid="junit5.test.classpath"/>
        <testclasses outputDir="build/test-reports/smoke">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>

<target name="test-unit" depends="compile-test">
    <junitlauncher includeTags="fast"
                   excludeTags="integration,slow,unstable"
                   haltOnFailure="true"
                   printSummary="true">
        <classpath refid="junit5.test.classpath"/>
        <testclasses outputDir="build/test-reports/unit">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>

<target name="test-integration" depends="compile-test">
    <junitlauncher includeTags="integration"
                   haltOnFailure="true"
                   printSummary="true">
        <classpath refid="junit5.test.classpath"/>
        <testclasses outputDir="build/test-reports/integration">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>

<target name="test-all" depends="compile-test">
    <junitlauncher haltOnFailure="true" printSummary="true">
        <classpath refid="junit5.test.classpath"/>
        <testclasses outputDir="build/test-reports/all">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>
~~~

The example assumes test classes are already compiled and JUnit Platform has the required engine and libraries. The `fast`, `smoke`, and `integration` tags must be attached in source code. If a test has multiple tags, design includes/excludes so targets do not skip important tests.

### 7.1. Enabling or disabling test sections by property

Ant supports `if` and `unless` on the corresponding test elements. Properties can be used to control running testclasses:

~~~xml
<target name="test-integration" depends="compile-test">
    <junitlauncher haltOnFailure="true">
        <classpath refid="junit5.test.classpath"/>
        <testclasses if="run.integration"
                     outputDir="build/test-reports/integration">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </testclasses>
    </junitlauncher>
</target>
~~~

Invoke Ant with:

~~~text
ant -Drun.integration=true test-integration
~~~

The property controls whether the testclasses section runs; it does not replace tag filtering. Both can be used to run integration tests only when enabled.

## 8. Combining selection layers

When building a task, specify in order:

1. **Framework/engine**: JUnit 4, JUnit Platform/Jupiter, or TestNG.
2. **Classes**: FileSet or fully qualified class name.
3. **Methods**: if specific methods need to run.
4. **Tag/group**: according to the test's meaning.
5. **Failure behavior**: stop the build, set a property, or continue collecting results.

Example with JUnit 5:

~~~xml
<junitlauncher includeTags="integration"
               excludeTags="unstable"
               haltOnFailure="true">
    <classpath refid="junit5.test.classpath"/>
    <testclasses outputDir="build/test-reports/integration">
        <fileset dir="build/test-classes">
            <include name="com/example/payment/**"/>
            <exclude name="**/*AbstractTest.class"/>
        </fileset>
    </testclasses>
</junitlauncher>
~~~

The task sends only classes in the payment package to JUnit Platform. The Platform then filters tests by the integration tag and excludes the unstable tag.

If no classes match the FileSet or no tests carry the included tag, zero tests may be executed. Check the summary and reports to catch cases where the target passes but the selection scope is too narrow.

## 9. Naming rules for classes, groups, and tags

### 9.1. Class names

Some common conventions:

- `UserServiceTest`: unit test for a service.
- `PaymentIntegrationTest`: payment integration test.
- `DatabaseRepositoryTest`: repository test involving the DB.
- `AbstractRepositoryTest`: base class, not run directly.

Consistent class names allow FileSet to select the right group with short patterns. Avoid creating too many hard-to-distinguish suffixes.

### 9.2. Tags and groups

Choose tags/groups based on meaningful classification dimensions:

- Speed: `fast`, `slow`.
- Scope: `unit`, `integration`, `end-to-end`.
- Dependencies: `database`, `network`, `filesystem`.
- Role: `smoke`, `regression`, `acceptance`.

Avoid creating a tag for each individual test if no target or workflow needs that tag. Overly granular tags make build configuration hard to maintain.

A test can have multiple labels:

~~~java
@Test
@Tag("integration")
@Tag("database")
@Tag("slow")
void persistsOrderAndReloadsIt() {
    // test logic
}
~~~

The `test-integration` target can select the integration tag, while fast test targets can exclude the slow tag.

### 9.3. Do not confuse tags with patterns

JUnit 5 tags are labels compared by name by the framework. FileSet uses path-based wildcards. TestNG groups support regular expressions in group configuration. You cannot take a FileSet pattern, drop it into includeTags or TestNG groups, and expect the same behavior.

## 10. Error handling and reporting

### 10.1. Stopping the build when tests fail

With the JUnit task, set `haltonfailure="yes"` to fail the build when a test fails. With JUnitLauncher, use `haltOnFailure="true"`. With the TestNG Ant task, use `haltonfailure="true"`.

~~~xml
<junit haltonfailure="yes" printsummary="yes">
    <formatter type="plain"/>
    <batchtest todir="build/test-reports">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
~~~

If you want to run all tests to collect all results before deciding, you can avoid stopping immediately and check a failure property in a later step. The final target still needs to return a build status appropriate for CI.

### 10.2. Separate reports for each task

Use separate report directories for smoke, unit, integration, and slow:

~~~text
build/test-reports/
├── smoke/
├── unit/
├── integration/
└── slow/
~~~

With legacy JUnit, formatters like `plain`, `brief`, or `xml` write results in the chosen format. With JUnitLauncher, use listeners such as `legacy-plain` or `legacy-xml`. TestNG has `outputdir` and supports reporters/listeners.

### 10.3. Detecting when no tests ran

A successful task does not necessarily prove that tests ran. Patterns might not match, tags might not exist, or the engine might not be loaded.

When configuring a new selection:

- Check the summary counts of tests found, run, skipped, and failed.
- Verify reports are created in the expected directory.
- Verify the FileSet matches compiled class files.
- Verify tags/groups are actually declared in tests.
- Verify the classpath includes the appropriate engine and framework.

In CI, zero-test execution requires attention, especially for mandatory targets like smoke or regression.

## 11. Task selection table by framework

| Framework | Ant task | Selecting classes | Selecting methods | Groups/tags |
|---|---|---|---|---|
| JUnit 3/4 | `junit` | `test`, `batchtest` + FileSet | `methods` on test | JUnit 4 Categories via suite/runner; no direct includeTags |
| JUnit 5 | `junitlauncher` | `test`, `testclasses` + Resource Collection | `methods` on test | `includeTags`, `excludeTags`; since Ant 1.10.7 |
| TestNG | `testng` task provided by TestNG | `classfileset`, `xmlfileset`, suite XML | `methods` or suite XML | `groups`, `excludedgroups` |

`junitlauncher` was introduced in Ant 1.10.6; includeTags/excludeTags have been supported since Ant 1.10.7. The TestNG Ant task requires the TestNG library and taskdef. Check Ant, JUnit, TestNG, and JDK versions before using newer attributes.

## 12. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Test classes not found | FileSet points to wrong directory or wrong pattern | Point to compiled test directory and check packages |
| Batchtest runs utility classes | Pattern too broad or missing exclude | Use clear Test suffix, consider skipNonTests |
| Wrong class run from another package | Class name or pattern not restricted to package | Use fully qualified name or package prefix |
| Test method does not run | Wrong name in methods or method is not a valid test | Check annotations and spelling |
| JUnit 5 ignores tags | Using legacy junit task or missing engine | Use junitlauncher and declare engine |
| includeTags not recognized | Ant older than 1.10.7 | Upgrade Ant or use version-appropriate selection |
| JUnit 4 category does not filter | Expecting junit task to understand Categories directly | Create a suite using Categories runner |
| TestNG ignores groups | Incorrect taskdef/classpath or wrong attributes | Check TestNG Ant task |
| No tests run yet target succeeds | Pattern or tag did not match | Check summary and reports |
| Reports get overwritten | Multiple tasks share report directory/names | Create a separate directory for each group |

## 13. Best practices

- Select classes with FileSet when restricting by package or naming convention.
- Use fully qualified class names when needing to run a specific class.
- Select individual methods primarily for debugging or rerunning failures.
- Use JUnit 4 Categories via a suite runner if the project still uses JUnit 4.
- Use JUnit 5 `@Tag`, `includeTags`, and `excludeTags` via `junitlauncher`.
- Use TestNG groups and suite XML if the project uses TestNG.
- Split targets into smoke, unit, integration, slow, and all so each task has a clear purpose.
- Name tags/groups based on stable meanings.
- Combine class selection and tags to restrict both packages and test types.
- Set `haltonfailure` or `haltOnFailure` appropriately for CI.
- Use a separate report directory for each execution group.
- Confirm tests actually ran rather than relying solely on a successful exit code.
- Manage version compatibility among Ant, JUnit engines, TestNG, and JDK.

## 14. Self-check on test selection configuration

Before putting a test target into CI, answer for yourself:

1. Does the project use JUnit 3/4, JUnit 5, or TestNG?
2. Does the Ant task support the framework's group/tag mechanism?
3. Is the FileSet scanning the source directory or the compiled classes directory?
4. Do patterns select the right classes and exclude base or helper classes?
5. Do you need to run the whole class or only specific methods?
6. Are tags/groups attached to test methods or classes?
7. Do includes and excludes conflict or accidentally exclude important tests?
8. Is the JUnit engine or TestNG library on the classpath?
9. Does the target generate separate reports and show the number of tests actually executed?
10. When tests fail, does the task return a build status aligned with the CI workflow?

By choosing the right task for the framework, scoping classes via FileSet or fully qualified names, and applying methods, groups, or tags at the right layer, the buildfile will run the exact set of tests needed for each development and release stage.

## References

- [Apache Ant — JUnit Task](https://ant.apache.org/manual/Tasks/junit.html)
- [Apache Ant — JUnitLauncher Task](https://ant.apache.org/manual/Tasks/junitlauncher.html)
- [Apache Ant — FileSet](https://ant.apache.org/manual/Types/fileset.html)
- [TestNG — Ant Task](https://testng.org/testng-ant/)
- [TestNG — Test methods, classes and groups](https://testng.org/documentation.html)
