# Identifying Dependency Conflicts and `mockito-extensions` Resources

In a Java project, a unit test using Mockito may compile cleanly yet fail immediately upon creating a mock. Examples include `NoSuchMethodError`, failure to load `MockMaker`, inability to mock `final` classes, or Byte Buddy failing to initialize class instrumentation. The root cause is not necessarily in `when(...)` or `verify(...)`: sometimes **libraries on the test runtime are incompatible**, or the classpath holds **multiple Mockito plugin configuration resources**.

This lesson belongs to the **Tools and Environment** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. The goal is to inspect the dependencies actually running, understand the `mockito-extensions/org.mockito.plugins.MockMaker` file, locate duplicate copies, and apply minimal configuration fixes for a stable unit testing environment. These checks let you keep using mocks, stubs, fakes, spies, stubbing, argument matchers, `verify`, and `ArgumentCaptor` to test interactions at the right level, rather than rewriting tests just because the environment is misconfigured.

## 1. Two sources of error to distinguish

### 1.1. Dependency conflicts

A test can pull in several libraries simultaneously:

| Component | Role in the test environment |
| --- | --- |
| `org.mockito:mockito-core` | Mockito API and engine, including mock creation, stubbing, and interaction verification |
| `org.mockito:mockito-junit-jupiter` | Integrates Mockito with JUnit Jupiter via `MockitoExtension` |
| `net.bytebuddy:byte-buddy` | Generates and transforms bytecode for mock creation mechanisms |
| `net.bytebuddy:byte-buddy-agent` | Supports Java instrumentation when the mock mechanism requires an agent |
| `org.objenesis:objenesis` | Supports object instantiation in certain mocking mechanisms |
| JUnit Jupiter / JUnit Platform | Executes tests and processes JUnit 5 annotations and extensions |

`mockito-core` declares transitive dependencies matching its release. Errors can surface if the project or another library forces an overly old Byte Buddy version, if multiple Mockito artifacts have mismatched versions, or if runtime loads classes from a different JAR than the one used at compile time.

**Key point:** declared dependencies are not automatically the dependencies used. Gradle applies version conflict resolution; Maven has its own dependency mediation rules. Therefore, always inspect **dependencies resolved on the test runtime classpath**, not just a few lines of `build.gradle` or `pom.xml`.

### 1.2. Mockito configuration resource conflicts

Mockito provides a plugin mechanism. A common configuration resides at the exact classpath path:

```text
mockito-extensions/org.mockito.plugins.MockMaker
```

This file instructs Mockito which mock creation mechanism to use. It can appear in `src/test/resources`, built test resource folders, or inside a test helper library JAR. If multiple copies exist on the classpath, Mockito may pick an unintended one depending on class loader resource lookup order.

These two problems can happen independently or together. For instance, a valid `MockMaker` can still fail to initialize because Byte Buddy is incompatible with the Java runtime; conversely, all JAR versions may be valid while a stale configuration file selects the wrong mock mechanism.

## 2. Understanding `mockito-extensions` resources properly

For Gradle or Maven projects using standard source layouts, test-specific configuration lives at:

```text
src/test/resources/
└── mockito-extensions/
    └── org.mockito.plugins.MockMaker
```

The filename is `org.mockito.plugins.MockMaker`, **with no `.txt` or `.properties` extension**. This is Mockito's own configuration convention; do not confuse it with Java `ServiceLoader`'s `META-INF/services/...` convention.

The file contents can be one of the following identifiers:

| File content | Mechanism | What to know |
| --- | --- | --- |
| `mock-maker-inline` | Inline mock maker | Generally supports mocking `final` classes/methods, static calls, and constructors in compatible JVM environments |
| `mock-maker-subclass` | Subclass mock maker | Generates subclasses; cannot mock `final` classes via the regular mechanism |
| `mock-maker-proxy` | Proxy mock maker | Mocks interfaces only; does not depend on class generation engines like Byte Buddy |
| Implementation class name of `MockMaker` | Custom plugin | Must verify the library providing that implementation and its compatibility |

Starting with **Mockito 5**, the inline mock maker is the default on standard JVM environments. On older Mockito versions, enabling inline may require configuration or a separate artifact. Hence, **do not blindly add `mockito-inline` based on outdated tutorials** if your project already uses Mockito 5; verify the active version and current setup first.

For example, to explicitly use the subclass mock maker in a project where instrumentation must be restricted, the file above can contain a single line:

```text
mock-maker-subclass
```

Choosing subclass carries a clear trade-off: tests that mock `final` classes, static methods, or constructors may stop working. Do not use this as a blanket workaround for every Byte Buddy error.

### What if multiple files with the same name exist?

Suppose the test classpath contains:

```text
build/resources/test/mockito-extensions/org.mockito.plugins.MockMaker
legacy-test-helper.jar!/mockito-extensions/org.mockito.plugins.MockMaker
```

The first file specifies `mock-maker-subclass`, while the second specifies `mock-maker-inline`. Mockito only uses one resource selected according to the class loader's search order; that order can differ across Gradle, Maven, IDEs, or test runners. Consequently, **the exact same test can pass on one machine and fail on another**.

Having multiple copies **does not automatically prove it is the cause of a failure**: the files might share identical contents and work fine. However, it is a warning sign worth investigating, and unintentional duplicate configurations should be removed.

Another case: no `MockMaker` file is found at all. That **does not mean Mockito is misconfigured**; Mockito has built-in defaults per version. Only create the file when you genuinely need a plugin other than the default.

## 3. Identifying causes from symptoms

| Symptom | First direction to investigate | Do not jump to conclusions |
| --- | --- | --- |
| `NoSuchMethodError`, `AbstractMethodError`, `IncompatibleClassChangeError` | Do compile-time APIs and runtime-loaded classes match versions? | The test has wrong assertions |
| `NoClassDefFoundError` / `ClassNotFoundException` involving Mockito or Byte Buddy | Is the dependency on `testRuntimeClasspath`, or was it excluded? | Just a missing Java import |
| `Could not initialize plugin: interface org.mockito.plugins.MockMaker` | Read the **deepest cause chain** in the stack trace; inspect plugins and Byte Buddy/JDK | There must be two `MockMaker` files |
| `Could not initialize inline Byte Buddy mock maker` or agent attach error | Mockito–Byte Buddy–JDK compatibility, JVM instrumentation limits | Need to convert all mocks to spies |
| Cannot mock `final` class | Which mock maker is selected, Mockito version, and JVM conditions | Mockito never supports `final` |
| `MockitoExtension` not found | Is `mockito-junit-jupiter` present in the right scope and version? | `@Mock` itself is broken |
| IDE test run differs from command line | Compare JDK, runtime classpath, `mockito-extensions` resources, and runner | The IDE must be buggy |

When reading a stack trace, start from the outer exception to see where it failed, then follow `Caused by:` lines down to the **root cause**. For instance, a generic `MockMaker` message might wrap an agent attach failure, a missing Byte Buddy class, or a JDK bytecode version error.

## 4. Inspecting dependencies actually loaded

### 4.1. With Gradle

On Windows, run these commands in the project directory. Replace `:app` with the module containing your tests; for single-module projects, omit the `:app:` prefix:

```powershell
.\gradlew.bat :app:dependencies --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency mockito-junit-jupiter --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency byte-buddy-agent --configuration testRuntimeClasspath
```

Read the output by asking three questions:

1. **Which version was selected?** Multiple libraries can request different versions, yet Gradle picks one version for a module in that configuration.
2. **Who pulled this dependency in?** `dependencyInsight` shows the dependency paths and why that version won.
3. **Are any forced versions or exclusions active?** Inspect `force`, `strictly`, constraints, or exclusions when evidence points to them.

Do not inspect only `testCompileClasspath`: runtime test failures must be analyzed on **`testRuntimeClasspath`**. If the project defines separate source sets like `integrationTest`, inspect that source set's runtime classpath specifically.

### 4.2. With Maven

Corresponding inspection commands:

```powershell
mvn dependency:tree -Dscope=test
mvn help:effective-pom
```

`dependency:tree` shows the dependency graph resolved by Maven; `help:effective-pom` exposes versions or `dependencyManagement` inherited from a parent POM. Cross-check `org.mockito`, `net.bytebuddy`, `org.objenesis`, and JUnit artifacts on the test execution path.

### 4.3. Checking the JDK running tests

```powershell
java -version
.\gradlew.bat -version
mvn -version
```

These commands show the Java version used by the terminal or build tool, yet **the test-executing JDK can still differ** when a project uses toolchains, IDE run configurations, or custom test task settings. When in doubt, print it directly inside a test:

```java
System.out.println("Java runtime: " + System.getProperty("java.version"));
System.out.println("Java vendor: " + System.getProperty("java.vendor"));
```

Mockito 5 requires Java 11 or higher. On newer JDKs or environments restricting agent attachment, inline mocking also depends on runtime instrumentation support. On Java 21 and above, a warning about dynamic agent loading may appear; **a warning does not automatically mean the test failed**. If attachment is rejected, read the root cause and apply the Java agent setup documented for your exact Mockito/JDK version rather than swapping dependencies randomly.

## 5. Finding every `MockMaker` copy on the test classpath

A reliable diagnostic is enumerating resources through the exact class loader running the unit tests. You can **temporarily** add a JUnit 5 test like the following and remove the diagnostic test once resolved:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.CodeSource;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class MockitoClasspathDiagnosticsTest {
    @Test
    void listMockMakerResources() throws IOException {
        String resourcePath =
            "mockito-extensions/org.mockito.plugins.MockMaker";

        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = Mockito.class.getClassLoader();
        }

        List<URL> resources = Collections.list(loader.getResources(resourcePath));
        System.out.println("Java: " + System.getProperty("java.version"));
        System.out.println("MockMaker resources: " + resources.size());

        for (URL url : resources) {
            System.out.println("Resource: " + url);
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(url.openStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println("  " + line);
                }
            }
        }

        CodeSource source = Mockito.class.getProtectionDomain().getCodeSource();
        System.out.println("Mockito from: "
            + (source == null ? "unknown" : source.getLocation()));
    }
}
```

This test **only reads** the classpath and prints resource URLs/contents; it does not alter mock maker configuration itself. Depending on framework or IDE class loaders, resource lookup paths may vary; if a custom test runner uses multiple class loaders, compare the class loader that actually loads `Mockito` as well.

Interpreting the output:

- **0 resources:** Mockito uses its default mechanism or a plugin selected by another configuration; do not assume this is an error.
- **1 resource:** check whether the file's content and origin match intent.
- **2 or more resources:** compare each URL and its content; identify which copy comes from the project and which is bundled inside a dependency JAR.

Notable example output:

```text
MockMaker resources: 2
Resource: file:/.../build/resources/test/mockito-extensions/org.mockito.plugins.MockMaker
  mock-maker-subclass
Resource: jar:file:/.../legacy-test-helper.jar!/mockito-extensions/org.mockito.plugins.MockMaker
  mock-maker-inline
```

These are two deliberately different settings; determine which one fits your tests before deleting or moving anything. If the content is a custom plugin class name, verify the JAR providing that implementation. If an unexpected JAR shows up, trace its origin via the dependency tree.

You can inspect files inside a JAR using JDK tools:

```powershell
jar tf path-to-test-helper.jar | Select-String 'mockito-extensions/org.mockito.plugins.MockMaker'
```

Both the filename inside the JAR and the resource directory path must match exact casing and dots in `org.mockito.plugins.MockMaker`.

## 6. Fixing the issue by root cause

### Case A: Mockito artifacts have mismatched versions

Choose one consistent Mockito version line. With Gradle Groovy DSL, you can use the Mockito BOM to synchronize **Mockito artifacts**:

```groovy
dependencies {
    // Replace <mockito-version> with an actual version chosen for the project.
    testImplementation platform('org.mockito:mockito-bom:<mockito-version>')
    testImplementation 'org.mockito:mockito-core'
    testImplementation 'org.mockito:mockito-junit-jupiter'
}
```

With Maven, the equivalent approach is importing the BOM under `dependencyManagement`:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.mockito</groupId>
      <artifactId>mockito-bom</artifactId>
      <version>${mockito.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

In the Maven snippet, `${mockito.version}` must be defined in the POM or parent POM. Tests still need the actual dependencies (such as `mockito-core`, `mockito-junit-jupiter`) with `test` scope. A BOM manages versions; it **does not automatically add** those dependencies to the project. If not using JUnit 5 yet, configure JUnit and its matching test runner separately.

The Mockito BOM aligns Mockito modules, yet it does not guarantee every ecosystem dependency like Byte Buddy stays valid if the project enforces a separate override elsewhere. If `dependencyInsight` or `dependency:tree` shows Byte Buddy replaced by an incompatible release, remove or adjust the **specific version-forcing rule causing the error**, then re-check the dependency graph. Do not force every library to "the latest version" without verifying compatibility.

### Case B: stale JAR or file selects the wrong MockMaker

Inspect the resource list from section 5, then:

1. Determine which mock maker tests actually need (do they use `final`, static, or constructor mocking; does the JVM support instrumentation?).
2. Identify the origin of each file: `src/test/resources`, `build/resources/test`, a test helper dependency, or an old integration JAR.
3. Keep exactly **one intentional configuration** when custom config is needed; delete stale files from source or fix the conflicting dependency.
4. Rebuild test resources from the updated source; re-check the URL list after building.

Never edit generated files directly in `build/resources/test` or `target/test-classes`, because the next build will overwrite them. Edit source resources under `src/test/resources` or the dependency supplying it. Also avoid packaging a module's test configuration file as a default for consumers of a shared helper library.

### Case C: inline mock maker fails to initialize

Do not immediately switch to the subclass maker upon seeing `MockitoInitializationException` or `Could not initialize inline Byte Buddy mock maker`. Check:

- Whether the actually running Mockito, Byte Buddy, and JDK versions are compatible.
- Whether the root cause mentions agent attach, instrumentation, Java class file version, or JVM permissions.
- Whether tests run on a standard JVM, Android, a container, or an agent-restricted environment.
- Whether tests genuinely require mocking `final` classes, static methods, or constructors.

When the environment requires explicit agent configuration, apply the `-javaagent` guidance for your **active Mockito/JDK version** on the test task. Switching to `mock-maker-subclass` is only appropriate when the functional limits of the subclass maker are acceptable and intended by design.

### Case D: MockitoExtension or test runner not found

For JUnit 5, `@ExtendWith(MockitoExtension.class)` requires the `mockito-junit-jupiter` artifact on the test classpath. Example test structure:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingServiceTest {
    @Mock
    ShippingGateway gateway;

    @Test
    void handlesShipment() {
        // Write tests using the gateway dependency initialized by Mockito.
    }
}
```

This illustrates registering the extension, with `ShippingGateway` being an application interface. If you only use `Mockito.mock(...)` to create mocks manually, the test does not strictly need `MockitoExtension`. When `MockitoExtension` cannot be found, verify the artifact and its scope before investigating `MockMaker` files.

## 7. Practical scenario: mocking a `final` class fails

Look at this small diagnostic test using JUnit 5 and Mockito:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class FinalRateProvider {
    String currentRate() {
        return "real";
    }
}

class FinalRateProviderTest {
    @Test
    void mocksFinalClassWhenEnvironmentSupportsInlineMocking() {
        FinalRateProvider provider = mock(FinalRateProvider.class);
        when(provider.currentRate()).thenReturn("stubbed");

        assertEquals("stubbed", provider.currentRate());
    }
}
```

Suppose this test passes locally yet fails on CI. Handle it in order:

1. Capture the error message and root cause on CI. If it says `final` cannot be mocked, check the active mock maker. If it mentions agent attach or class file version, inspect JDK and Byte Buddy first.
2. Compare `testRuntimeClasspath` between local and CI, along with the Java version executing tests.
3. List all `mockito-extensions/org.mockito.plugins.MockMaker` files in both environments and compare their contents.
4. If CI picks up `mock-maker-subclass` from an old test helper, remove the stale config or choose the mocking mechanism the project genuinely needs.
5. Re-run the diagnostic test and relevant unit test suite. Delete diagnostic code from the main test suite if it was only added temporarily to investigate the environment.

**Limitation of the test above:** it proves whether mocking a `final` class works in the current environment. If it fails, it **does not by itself prove** duplicate resources are the cause; combine it with the stack trace and dependency checks.

## 8. Do not let environment fixes make tests brittle

When an error stems from dependencies or plugins, prioritize restoring a consistent environment before rewriting assertions. Common mistakes include:

- Replacing all mocks with spies or fakes just to dodge Mockito initialization errors. Spies can invoke real logic, and fakes can carry their own state and behavior; both shift test goals if used carelessly.
- Applying `lenient()` everywhere to mask unrelated failures. `lenient` relates to strict stubbing; it cannot fix Byte Buddy or `MockMaker` conflicts.
- Adding `verify(...)`, `verifyNoMoreInteractions(...)`, or `ArgumentCaptor` to every test while debugging plugins. Those APIs test interactions; they do not diagnose the classpath.
- Wiping every cache or forcing all libraries to the latest version before reading the dependency tree. Doing so hides the source of the failure and can introduce new incompatibilities.
- Copying the same `MockMaker` file into multiple modules to "make sure" Mockito sees it. This makes resource loading order even less predictable.

Once the environment is stable, pick the right test double for the goal: **dummy** just to fill parameters, **stub** to return intentional data, **fake** for a simplified working implementation, **mock** when interaction verification is needed, and **spy** when real behavior needs wrapping. With Mockito, favor assertions on observable results; only use `verify`, argument matchers, or `ArgumentCaptor` to check contract-level interactions, avoiding coupling to internal details that break on refactoring.

## 9. Quick troubleshooting checklist

| Step | Question to answer | Evidence to retain |
| --- | --- | --- |
| 1. Reproduce | Which exact test fails; did it fail at compile, mock init, or verification? | Test name, stack trace, and deepest `Caused by` |
| 2. Compare runtime | Which JDK/JUnit/Mockito/Byte Buddy versions actually ran? | Java version and `testRuntimeClasspath` |
| 3. Trace dependency source | Which artifact or resolution rule picked that version? | `dependencyInsight`, `dependency:tree`, effective POM |
| 4. Inspect plugins | How many `mockito-extensions/org.mockito.plugins.MockMaker` files exist and what do they contain? | URLs and contents of every resource |
| 5. Fix at the source | Need to align a BOM, remove a bad version override, or delete duplicate resources? | Small diff in source configuration |
| 6. Verify | Do the diagnostic test and business tests run consistently across CLI/IDE/CI? | Test results on the target runtime |

**Remember:** `NoSuchMethodError` and plugin failures are signals to inspect the **runtime classpath**, while `mockito-extensions/org.mockito.plugins.MockMaker` is a **classpath resource searched by the class loader** that can be supplied by multiple JARs or source directories. Verifying resolved versions, listing actual resources, and fixing the root cause in source configuration is the sustainable way to keep Mockito Java unit tests stable and maintainable.
