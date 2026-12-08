# JUnit Platform, Test Engines, and Required Testing Dependencies

## 1. From an annotation to a test that actually runs

A Java project using Maven can successfully compile a test file containing `@Test` and still run zero tests. The reason is that **writing tests**, **discovering tests**, and **executing tests** are not a single job.

With JUnit 5, there are three roles to understand clearly:

- **JUnit Jupiter API**: provides `@Test`, `@ParameterizedTest`, `assertEquals`, `assertThrows`, and other APIs for developers to write tests.
- **JUnit Platform + TestEngine**: the platform that organizes discovery and execution. A **TestEngine implementation** such as the Jupiter Engine knows how to recognize and execute the corresponding testing model.
- **Maven Surefire Plugin**: integrates into the Maven lifecycle and orchestrates running unit tests via a provider that supports JUnit Platform.

Having the right API dependency **does not automatically prove** that the engine and runner work properly. Conversely, if the engine is present but Surefire does not scan the test class or tests are filtered out, the executed test count can still be 0.

```text
src/test/java/dev/lesson/InvoiceTest.java
         |
         | imports JUnit Jupiter API / Params
         v
Maven Compiler Plugin: test-compile
         |
         v
target/test-classes/*.class
         |
         v
Maven Surefire Plugin: test phase
         |
         | Surefire provider (bridge)
         v
JUnit Platform Launcher
         |
         | discover/select/filter
         v
JUnit TestEngine implementations
         |
         +-- Jupiter Engine --> Jupiter @Test / @ParameterizedTest
         +-- Vintage Engine --> JUnit 3/4 during migration setup
         +-- Suite Engine   --> declarative suites when needed
         |
         v
Test results: tests / failures / errors / skipped
         |
         v
target/surefire-reports
```

This lesson focuses on **JUnit Platform, test engines, and the minimal yet sufficient dependency set**. We will use a runnable Java 17 POM, distinguish API/engine/launcher/provider, use the JUnit BOM to align versions, inspect reports, and practice fixing "0 tests", "missing engine", and "Maven does not see tests" errors.

## 2. JUnit Platform, Jupiter, and Vintage are three different concepts

**JUnit Platform** is the foundation that standardizes how tools such as IDEs, Maven, Gradle, and Console Launcher discover, run, and collect test results. It defines APIs such as `TestEngine`, discovery selectors/filters, test descriptors, `Launcher`, and listeners.

**JUnit Jupiter** is the modern JUnit programming model. It includes:

- `junit-jupiter-api`: annotations, assertions, lifecycle callbacks, and the extension API.
- `junit-jupiter-params`: parameterized tests and argument sources.
- `junit-jupiter-engine`: the **TestEngine implementation** to run tests written with Jupiter.
- `junit-jupiter`: an aggregator artifact that pulls in the components above via Maven metadata.

**JUnit Vintage** provides a TestEngine for legacy JUnit tests when you want to run them through JUnit Platform. New projects using only Jupiter do not need Vintage.

**JUnit Platform Suite** provides an API/engine for defining declarative test suites; it is not required to run a regular `InvoiceTest` class.

| Concept | Subject | Question answered |
| --- | --- | --- |
| Jupiter API | Java test code | What do I write tests and assertions with? |
| Jupiter Engine | Test runtime | What understands and runs Jupiter `@Test`? |
| JUnit Platform | Discovery/execution infrastructure | What foundation manages engines and the test plan? |
| Platform Launcher | Tooling/runner integration | Through which API do tools submit discovery/execution requests? |
| Maven Surefire | Maven plugin | What runs unit tests in the `test` phase? |
| Vintage Engine | Test migration | What runs JUnit 4/3 via Platform when needed? |
| JUnit BOM | Dependency management | How do we synchronize versions across JUnit modules? |

Do not confuse `org.junit.jupiter.api.Test` with `org.junit.Test`. The two annotations share the same simple name but belong to two different programming models.

## 3. What is a TestEngine?

`org.junit.platform.engine.TestEngine` is an **SPI** (Service Provider Interface) defined by JUnit Platform. An implementation can:

1. Provide its own engine ID so the platform distinguishes engines.
2. Receive a discovery request to find matching test containers/test cases.
3. Build descriptors and a test plan.
4. Execute tests and report status via listeners/events.

Examples:

| Implementation artifact | Common engine ID | Test type |
| --- | --- | --- |
| `junit-jupiter-engine` | `junit-jupiter` | JUnit Jupiter |
| `junit-vintage-engine` | `junit-vintage` | JUnit 3/4 via Vintage |
| `junit-platform-suite-engine` | `junit-platform-suite` | Declarative suites |

**Important note:** `junit-platform-engine` is the artifact **containing the TestEngine API**, which does not mean a concrete engine to run Jupiter tests is present. You need an implementation such as `junit-jupiter-engine`.

In official JUnit release JARs, the service registration mechanism for discovery is packaged inside the artifact. In a typical Maven project, you only need to declare the right dependencies; you do not have to write a `TestEngine` class or configure `META-INF/services` manually.

## 4. Required artifacts: avoid both missing and redundant declarations

This lesson uses the **JUnit Jupiter 5.11.4 and JUnit Platform 1.11.4** version family as a fixed learning example; this is not a claim of the latest version.

| Maven artifact | Purpose | Explicit declaration needed? |
| --- | --- | --- |
| `org.junit.jupiter:junit-jupiter-api` | `@Test`, assertions, Jupiter lifecycle API | When declaring split components |
| `org.junit.jupiter:junit-jupiter-params` | `@ParameterizedTest`, `@CsvSource`, `@ValueSource` | When using parameterized tests without the aggregator |
| `org.junit.jupiter:junit-jupiter-engine` | Engine that executes Jupiter tests | Must be on test runtime, directly or transitively |
| `org.junit.jupiter:junit-jupiter` | Aggregator for API + Params + Engine | **Simplest option** for most new projects |
| `org.junit.platform:junit-platform-engine` | Engine API | Usually pulled in via transitive dependencies |
| `org.junit.platform:junit-platform-launcher` | Launcher API for IDEs/build tools or custom tools | Depends on integration needs; **does not replace engine** |
| `org.junit.platform:junit-platform-commons` | Common helpers | Usually transitive |
| `org.junit.vintage:junit-vintage-engine` | Engine for legacy JUnit | Only during migration |
| `org.junit:junit-bom` | BOM managing JUnit module versions | Recommended when using multiple JUnit modules |
| `org.opentest4j:opentest4j` | Assertion/test failure API | Usually transitive |
| `org.apiguardian:apiguardian-api` | API stability annotations | Usually transitive |

Maven uses artifact metadata to resolve the graph. Do not add every JAR in the table to your POM merely because it appears in documentation.

### 4.1. Option A: declare a single aggregator

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The `junit-jupiter` 5.11.4 artifact depends on `junit-jupiter-api`, `junit-jupiter-params`, and `junit-jupiter-engine`. Thus, one clear declaration is enough to write `@Test` and `@ParameterizedTest` and run them via a compatible Surefire version.

### 4.2. Option B: separate API, Params, and Engine

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter-api</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter-params</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter-engine</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is an **alternative to the aggregator**; do not declare both setups at the same time. This approach clarifies each module's responsibility, though versions must be kept aligned.

### 4.3. Why API-only is not a reliable configuration

A POM with only:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-api</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

allows `import org.junit.jupiter.api.Test` code to **compile**. However, the POM does not explicitly guarantee a TestEngine implementation at runtime. Some Surefire versions/configurations have mechanisms to resolve a suitable engine automatically; **do not rely on that to claim API and Engine are the same thing**. Using the aggregator or declaring the engine explicitly makes behavior transparent and easier to debug.

## 5. How does a Surefire provider differ from a TestEngine?

Maven Surefire Plugin resides in the `<build><plugins>` section of the POM. It orchestrates testing within the Maven default lifecycle, usually in the `test` phase:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
</plugin>
```

When Surefire runs JUnit Platform, the **Surefire provider** integrates the Maven plugin with the JUnit Platform Launcher, and the Platform delegates discovery/execution to the appropriate TestEngine.

- `surefire-junit-platform`: a provider belonging to the Surefire system.
- `junit-jupiter-engine`: an implementation of the JUnit Platform `TestEngine`.
- `junit-platform-launcher`: the API for launching a test plan and receiving results.

**The three do not replace each other.**

In Surefire 3.5.2, JUnit Platform is already supported. When a project declares an appropriate engine, Surefire can use the matching provider without needing `surefire-junit-platform` added directly to project `<dependencies>`.

Note that Surefire versions **3.6.0 and above** introduce a unified JUnit Platform mechanism for multiple frameworks per newer documentation. This lesson specifically pins Surefire **3.5.2**, so do not assume every default behavior of 3.6.x applies to 3.5.x.

### 5.1. What steps make up actual test execution?

```text
mvn test
   |
   v
compiler:testCompile
   |
   v
target/test-classes
   |
   v
surefire:test
   |
   +--> scan class names (patterns / include / exclude)
   +--> select provider and test runtime classpath
   +--> JUnit Platform Launcher
   +--> discover via Jupiter Engine
   +--> execute and collect events
   |
   v
target/surefire-reports/*.txt, *.xml
```

An error in the scan step can leave the test count at 0 **even when TestEngine is present**. Conversely, a valid class name does not guarantee the engine is supplied. Troubleshoot at the right layer.

## 6. Test scope and the right classpath

JUnit dependencies serve code in `src/test/java`, so the typical scope is `test`:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

Condensed scope table:

| Scope | Main compile classpath | Main runtime classpath | Test compile/runtime |
| --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes |
| `runtime` | Not directly | Yes | Yes |
| `provided` | Yes | Not automatically included by Maven in standard runtime | Yes |
| `test` | No | No | **Yes** |

Putting JUnit in `compile` just to "make tests run" needlessly exposes the testing library in consumers' dependency graphs. The right solution is to keep test code in `src/test/java` and JUnit dependencies in `test` scope.

Regular application classes should not import `org.junit.jupiter.api.*`. If main code needs an API for business logic, that is a separate design concern from a testing framework.

## 7. JUnit BOM prevents version mismatches

JUnit Jupiter and JUnit Platform **do not share the same version sequence**:

```text
JUnit Jupiter:  5.11.4
JUnit Platform: 1.11.4
JUnit Vintage:  5.11.4
JUnit BOM:      5.11.4
```

This is the compatible version family for JUnit 5.11.4, not a mismatched version error. You should not assign version `5.11.4` to `junit-platform-launcher` (the Platform group releases under the corresponding `1.11.4` version).

Management in the POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Under `<dependencies>`, you can then omit versions for BOM-managed JUnit artifacts:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.platform</groupId>
        <artifactId>junit-platform-launcher</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

A BOM is dependency management; it **does not automatically add** JUnit Jupiter, Jupiter Engine, or Launcher to the classpath. In a project where a parent/framework already manages JUnit (such as certain Spring Boot setups), check the effective POM before importing a duplicate BOM.

## 8. Hands-on Java 17 project: 5 test runs executed by Jupiter Engine

We will create a small project that calculates invoice totals. Production Java code is independent of JUnit; the test suite has two `@Test` methods and one `@ParameterizedTest` with three data rows. When JUnit Platform/Engine and Surefire are configured properly, it generates **5 test invocations**.

### 8.1. Structure

```text
junit-platform-demo/
├── pom.xml
└── src/
    ├── main/java/dev/lesson/
    │   ├── Invoice.java
    │   └── App.java
    └── test/java/dev/lesson/
        └── InvoiceTest.java
```

Prerequisites: JDK 17+, a compatible Maven such as Maven 3.9.x, and a repository capable of downloading artifacts if the local cache does not have them yet. Versions pinned in the POM serve as a stable example, not a claim of the latest available versions.

### 8.2. Complete POM

Create `junit-platform-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>junit-platform-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>5.11.4</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <!-- API + Params + Engine -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>

        <!-- Explicit Launcher; BOM manages the Platform version -->
        <dependency>
            <groupId>org.junit.platform</groupId>
            <artifactId>junit-platform-launcher</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Key notes:

1. The JUnit BOM manages versions of JUnit artifacts; it **does not add dependencies by itself**.
2. The `junit-jupiter` aggregator exposes API/Params to test code and Jupiter Engine to the test runner.
3. `junit-platform-launcher` in `test` scope illustrates a tooling dependency. Modern supported Surefire versions can supply the Launcher themselves; this direct dependency is **not mandatory for every POM**.
4. Surefire goes in `build/plugins`, not inside project `dependencies`.
5. `failIfNoTests=true` is a guardrail: when Surefire finds no tests, the build must fail instead of silently reporting success. It does not increase test coverage by itself.

### 8.3. Main code

Create `src/main/java/dev/lesson/Invoice.java`:

```java
package dev.lesson;

public final class Invoice {
    private Invoice() {
    }

    public static int totalCents(int unitCents, int quantity) {
        if (unitCents < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                    "Giá và số lượng phải không âm");
        }
        return Math.multiplyExact(unitCents, quantity);
    }

    public static String formatTotal(int cents) {
        return "Thành tiền: " + cents + " xu";
    }
}
```

Create `src/main/java/dev/lesson/App.java`:

```java
package dev.lesson;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        int total = Invoice.totalCents(250, 3);
        System.out.println(Invoice.formatTotal(total));
    }
}
```

`Math.multiplyExact` is a standard Java API; it does not silently wrap around on integer overflow. Production code does not import any JUnit class.

### 8.4. Test code using Jupiter API and Params

Create `src/test/java/dev/lesson/InvoiceTest.java`:

```java
package dev.lesson;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InvoiceTest {
    @Test
    void calculatesInvoice() {
        assertEquals(750, Invoice.totalCents(250, 3));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> Invoice.totalCents(250, -1));
    }

    @ParameterizedTest(name = "{index}: {0} x {1} = {2}")
    @CsvSource({
            "100, 0, 0",
            "125, 2, 250",
            "199, 3, 597"
    })
    void totalFromTable(int unitCents, int quantity, int expected) {
        assertEquals(expected, Invoice.totalCents(unitCents, quantity));
    }
}
```

There are **3 test methods** but **5 execution runs**:

- `calculatesInvoice`: one run.
- `rejectsNegativeQuantity`: one run.
- `totalFromTable`: three runs from the three `@CsvSource` rows.

You do not need to declare the class/methods `public` when using Jupiter properly. The test runner detects top-level class `InvoiceTest` via Surefire naming conventions, and Jupiter Engine recognizes the annotations and generates the corresponding invocations.

### 8.5. Run commands and results

In the directory containing `pom.xml`:

```bash
mvn -version
mvn clean verify
java -cp target/classes dev.lesson.App
```

If Maven and JDK are compatible, dependencies/plugins download, and sources are saved in UTF-8, Surefire runs 5 test invocations. The **metrics to check** typically appear like:

```text
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This represents the expected result, **not a verbatim copy of the full log**; Maven may add prefixes/timing and other plugin details.

The application prints exactly one line to stdout:

```text
Thành tiền: 750 xu
```

Typical output files:

```text
target/classes/dev/lesson/Invoice.class
target/classes/dev/lesson/App.class
target/test-classes/dev/lesson/InvoiceTest.class
target/surefire-reports/
target/junit-platform-demo-1.0.0-SNAPSHOT.jar
```

A standard JAR does not bundle test classes or JUnit dependencies. The example POM does not declare `Main-Class` in its manifest, so do not run `java -jar target/junit-platform-demo-1.0.0-SNAPSHOT.jar` expecting an executable JAR; the proper run command shown is `java -cp target/classes dev.lesson.App`.

### 8.6. Compiling main code directly without running tests

Since the main code uses only the Java Standard Library, you can illustrate manual compilation on Bash:

```bash
mkdir -p target/manual-main
javac -encoding UTF-8 --release 17 -d target/manual-main \
  src/main/java/dev/lesson/Invoice.java \
  src/main/java/dev/lesson/App.java
java -cp target/manual-main dev.lesson.App
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force target/manual-main | Out-Null
javac -encoding UTF-8 --release 17 -d target/manual-main src/main/java/dev/lesson/Invoice.java src/main/java/dev/lesson/App.java
java -cp target/manual-main dev.lesson.App
```

The stdout line remains `Thành tiền: 750 xu`. The command above **neither compiles nor runs `InvoiceTest`**; running unit tests requires the test classpath, provider/Launcher, and appropriate engine. Do not mistake a successful `javac` command for `mvn test` results.

## 9. Inspecting the actual engine and API in the dependency tree

Run:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.junit.jupiter
mvn dependency:tree -Dincludes=org.junit.platform
```

In the demo's dependency graph, you will find artifacts such as:

```text
org.junit.jupiter:junit-jupiter:jar:5.11.4:test
org.junit.jupiter:junit-jupiter-api:jar:5.11.4:test
org.junit.jupiter:junit-jupiter-params:jar:5.11.4:test
org.junit.jupiter:junit-jupiter-engine:jar:5.11.4:test
org.junit.platform:junit-platform-launcher:jar:1.11.4:test
```

This is a **condensed list of components to look for**, not the complete output; in practice there will be other transitive dependencies such as JUnit Platform Commons, Engine API, OpenTest4J, and API Guardian.

An engine filter command:

```bash
mvn dependency:tree -Dincludes=org.junit.jupiter:junit-jupiter-engine
```

If the engine is missing from the test runtime graph because a dependency was excluded or a version changed, inspect the POM and `dependencyManagement`. If the engine is present yet the test count is still 0, check Surefire class patterns, imports, filters, and skip flags; **do not automatically conclude the engine is missing**.

### 9.1. Launcher is not a TestEngine

`junit-platform-launcher` provides the API for tools to coordinate discovery and execution. It can be used by Surefire/IDEs, but **it does not decide how to run Jupiter `@Test` methods itself**. That role belongs to `junit-jupiter-engine`.

Conversely, `junit-platform-engine` holds the API for engine writers and is not an engine implementation sufficient to run Jupiter tests either. Check artifact IDs when debugging because these three names are easily confused.

## 10. How does Maven recognize test class names?

Maven Surefire Plugin by default scans test classes matching name patterns such as:

```text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
```

Examples:

| Class/file name | Typically considered by Surefire by default? |
| --- | --- |
| `InvoiceTest.java` | Yes |
| `TestInvoice.java` | Yes |
| `InvoiceTests.java` | Yes |
| `InvoiceTestCase.java` | Yes |
| `InvoiceSpec.java` | No, unless includes are configured |
| `InvoiceIT.java` | Usually meant for Failsafe, not default unit-test patterns |

**Class scanning in Surefire differs from method discovery in Jupiter Engine.** Surefire can select `InvoiceTest` by name, after which Jupiter Engine finds test descriptors inside that class.

A compiled class that does not match include patterns can result in `Tests run: 0` without a missing-API error. If you want to use a `Spec` suffix, rename the class or configure Surefire includes:

```xml
<configuration>
    <includes>
        <include>**/*Test.java</include>
        <include>**/*Spec.java</include>
    </includes>
    <failIfNoTests>true</failIfNoTests>
</configuration>
```

This is a **configuration replacement snippet for Surefire Plugin**, not a complete POM. If the project has other naming conventions, preserve the needed patterns when customizing instead of accidentally dropping them.

Jupiter nested tests inside a discovered top-level class can still be processed by the engine. The fact that Surefire does not scan every nested class directly does not mean JUnit Jupiter `@Nested` cannot be used.

## 11. Test runner configuration: failIfNoTests and selecting tests

In the demo POM:

```xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
</configuration>
```

This parameter prevents cases where **Surefire finds no tests** yet still reports a green build. It does not guarantee full testing or that no test was filtered out while other tests remain.

Run a single class:

```bash
mvn -Dtest=InvoiceTest test
```

Run a single method:

```bash
mvn -Dtest=InvoiceTest#calculatesInvoice test
```

When selecting only `calculatesInvoice`, the expected count is **1** test run, not 5.

With Windows PowerShell, quote the argument to avoid special character issues:

```powershell
mvn '-Dtest=InvoiceTest#calculatesInvoice' test
```

If you pass `-Dtest=NonExistentTest`, Surefire may fail due to its check for explicitly specified tests (`failIfNoSpecifiedTests` parameter). That is a different mechanism from `failIfNoTests` for the general no-tests case.

## 12. Filtering by @Tag and engine

JUnit Jupiter supports labeling via `@Tag`:

```java
package dev.lesson;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class SmokeInvoiceTest {
    @Test
    @Tag("smoke")
    void quickCheck() {
        assertEquals(250, Invoice.totalCents(125, 2));
    }
}
```

**This is an additional test class**, not part of the 5-run example. If added to `src/test/java/dev/lesson/` with the original demo config, the full test suite gains one more test (6 total).

With a JUnit Platform-capable Surefire, tag filters are typically configured with:

```xml
<configuration>
    <groups>smoke</groups>
</configuration>
```

Or in matching configurations using the property:

```bash
mvn -Dgroups=smoke test
```

Only tests matching the filter are considered for execution. Do not change filters and still assume the full suite count remains 5; clearly identify which tests are being selected.

JUnit Platform also supports engine filters (selecting `junit-jupiter`, `junit-vintage`, etc.). Before using them, confirm the engine ID and that the plugin version supports that configuration. A wrong engine filter can make tests from another model disappear from reports.

## 13. JUnit 4 and Vintage: intentional migration

JUnit 4 uses a different API from Jupiter, for example:

```java
import org.junit.Test;
import static org.junit.Assert.assertEquals;
```

When you want to run legacy tests via JUnit Platform, you typically need the JUnit 4 API and Vintage Engine in `test` scope.

**Additional XML snippet** for a POM that already imports the JUnit BOM:

```xml
<dependency>
    <groupId>junit</groupId>
    <artifactId>junit</artifactId>
    <version>4.13.2</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.junit.vintage</groupId>
    <artifactId>junit-vintage-engine</artifactId>
    <scope>test</scope>
</dependency>
```

The JUnit BOM manages `junit-vintage-engine`, while the JUnit 4 artifact `junit:junit:4.13.2` has its version explicitly declared.

A JUnit 4 class for a migration branch:

```java
package dev.lesson;

import org.junit.Test;
import static org.junit.Assert.assertEquals;

public class LegacyInvoiceTest {
    @Test
    public void oldTotal() {
        assertEquals(500, Invoice.totalCents(250, 2));
    }
}
```

This **is not part of the 5-test demo project**. If you add this class and Vintage works alongside Jupiter, the full suite test count increases, and you should verify providers, filters, and reports.

Do not add Vintage in a project that only has Jupiter tests. During migration, compare test counts before and after removing Vintage, because unrewritten JUnit 4 tests may stop running.

## 14. Surefire and Failsafe share engines but serve different stages

Maven Surefire Plugin typically runs **unit tests** in the `test` phase. Maven Failsafe Plugin is configured to run **integration tests** in the `integration-test` phase and evaluate results in `verify`.

| Item | Surefire | Failsafe |
| --- | --- | --- |
| Typical purpose | Unit tests | Integration tests |
| Phase | `test` | `integration-test` + `verify` |
| Name patterns | `*Test`, `Test*`, `*Tests`, `*TestCase` | `*IT`, `IT*`, `*ITCase` |
| Report | `target/surefire-reports` | `target/failsafe-reports` |
| TestEngine | Can use Jupiter Engine | Can also use Jupiter Engine |

Example Failsafe configuration **only for projects that genuinely have integration tests**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The demo POM in Section 8 **does not configure Failsafe**. Therefore, do not say that `mvn clean verify` in the demo automatically runs integration tests; it uses Surefire to run the existing unit tests.

Failsafe's `verify` goal checks results after the integration-test stage and related activities, avoiding premature termination before configured teardown steps execute.

## 15. Configuring JUnit Platform via a resource file

In projects that need it, create:

```text
src/test/resources/junit-platform.properties
```

Example options:

```properties
junit.jupiter.testinstance.lifecycle.default = per_method
junit.jupiter.execution.parallel.enabled = false
```

This is an **optional file**; it is not needed to run the demo POM. Maven places `src/test/resources` on the test runtime classpath, and JUnit Platform/Jupiter reads the relevant configuration parameters.

**This file does not replace the engine dependency.** It does not add `junit-jupiter-engine`, change the Maven Surefire plugin version, or guarantee that test classes matching patterns were selected.

Projects can configure parameters via Surefire `configurationParameters` or system properties, but you should manage one clear source of configuration. If multiple places set conflicting values, check JUnit Platform precedence rules and verify effective values.

## 16. Distinguishing 0 tests, skipped tests, and filtered tests

When CI runs fewer tests than expected, classify the cause:

- **Not discovered**: Surefire did not select the class, annotations are missing/wrong, or the engine did not discover test cases.
- **Excluded by filter**: only one tag, method, class, or engine was run; other tests were not selected for this run.
- **Disabled**: Jupiter `@Disabled` reports a skip via Jupiter's mechanism, usually contributing to skipped statistics.
- **Maven skip**: `-DskipTests` typically skips test execution; `-Dmaven.test.skip=true` can skip compiling and running tests with supporting plugins.
- **Test failure**: assertion mismatch causes a failure; unexpected exceptions or initialization errors may become errors.
- **Tests not in the built module**: running in the wrong directory or using `-pl` to select another module.

Two illustrative commands:

```bash
mvn -DskipTests clean package
mvn -Dmaven.test.skip=true clean package
```

These are not normal QA workflows. A `BUILD SUCCESS` build when tests were skipped **does not prove tests passed**.

Likewise, when other tests still run, `failIfNoTests=true` will not necessarily catch an accidentally excluded test; compare test counts and reports against project expectations.

## 17. Why does the same POM run in the IDE but not in Maven?

The IDE and Maven may use:

- Different JDKs and test runners.
- An IDE-constructed classpath containing an engine/launcher that Maven does not have.
- Test discovery methods different from Surefire naming patterns.
- Different Maven profiles, `dependencyManagement`, or module contexts.
- JUnit Platform/Jupiter versions bundled or separately downloaded by the IDE.
- Different filter, parallel execution, or skip flags.

Investigation commands:

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
mvn clean test
```

If the Maven build fails due to an artifact download error, resolve repository/mirror/settings issues first; do not treat it as a `@Test` bug. If the API is present but the engine is missing or incompatible, inspect the dependency graph. If test sources compile but do not run, check Surefire scan patterns and reports.

**Prioritize Maven CLI results in the right module when evaluating CI**, not just the Run Test button in the IDE.

## 18. Common errors and resolutions

| Symptom | Primary possibility | Resolution |
| --- | --- | --- |
| `package org.junit.jupiter.api does not exist` | Jupiter API missing from test compile classpath | Add aggregator/API in test scope, check GAV |
| `package org.junit.jupiter.params does not exist` | Missing Params or aggregator | Add `junit-jupiter-params` or `junit-jupiter` |
| `No TestEngine available` or launcher error | Missing runtime engine or version conflict | Check `dependency:tree`, add engine, align BOM |
| `Tests run: 0` | Surefire patterns, filters, skip, module, or engine | Check `InvoiceTest`, reports, plugin config |
| JUnit 4 tests do not run | Using old annotations without Vintage/suitable provider | Add JUnit 4 + Vintage for migration |
| Java test class runs in IDE but not Maven | Runner/dependency mismatch or naming | Check Maven CLI and effective POM |
| `NoSuchMethodError` in JUnit Platform | Mismatched JUnit module versions | Import BOM, remove overrides, inspect graph |
| Maven reports missing version | BOM not properly imported or does not manage artifact | Check `dependencyManagement`, groupId/artifactId |
| Missing parameterized tests | Missing `junit-jupiter-params` or filter | Check imports, graph, and reports |
| Missing Surefire reports | `test` phase not reached, skipped, or plugin failed early | Run `mvn clean test`, inspect logs |
| 0 tests yet `BUILD SUCCESS` | Guardrail disabled or `test` phase did not run | Check `failIfNoTests` and actual test count |
| Failsafe does not run ITs | Executions not configured | Bind `integration-test` and `verify` goals |
| JUnit appears in production dependencies | Unnecessary `compile` scope | Move JUnit test dependencies to `test` scope |
| ConsoleLauncher version mismatch | Standalone JAR/launcher misaligned | Choose matching Platform version and exact classpath |
| Tests run twice | Duplicate runner/provider/config or multiple goal invocations | Inspect execution plan and reports |

Do not fix by copying arbitrary JUnit JARs of unknown versions into `lib/` or the local Maven repository. That masks conflicts and makes CI non-reproducible.

## 19. Verification exercises

1. Explain in your own words the roles of JUnit Platform, Jupiter API, Jupiter Engine, Launcher, and Maven Surefire provider. Which component is **not** a TestEngine?
2. Create the POM and three Java files from Section 8; run `mvn clean verify` and confirm **5 test runs**, with zero failures/errors/skips.
3. Run `java -cp target/classes dev.lesson.App` and verify stdout matches `Thành tiền: 750 xu`. Why is JUnit not needed at runtime?
4. Replace the `junit-jupiter` aggregator with separate API, Params, and Engine dependencies. Should the executed test count change?
5. Remove `junit-jupiter-params` in the separated configuration while still using `@CsvSource`; predict the compilation error.
6. Keep only the API without explicitly declaring the engine, test with Surefire 3.5.2, and inspect the graph. Why shouldn't you assume every runner auto-fetches an engine?
7. Rename the test class to `InvoiceSpec`, keep the source, and do not change Surefire includes. Why can it compile without being executed?
8. Use `-Dtest=InvoiceTest#calculatesInvoice` to run one method alone; compare with the five-run full suite.
9. Import the BOM and check the Launcher version. Why is Platform 1.11.4 compatible with Jupiter 5.11.4?
10. Add a JUnit 4 test on an experimental branch, then configure Vintage; compare the number of tests Surefire runs.
11. Add `SmokeInvoiceTest` from Section 12, apply the `smoke` filter, and explain the test count change.
12. Compare `@Disabled`, `skipTests`, and tag filters; which case reports tests as skipped versus not selected?
13. State the differences between Surefire and Failsafe in terms of phases, test naming, and reports.
14. A CI report says `BUILD SUCCESS` while the test count dropped by half after upgrading JUnit. List the evidence to check before accepting the build.
15. Why can't `junit-platform-engine` replace `junit-jupiter-engine` for running Jupiter annotations?

## 20. Reliable configuration checklist

- [ ] Test class names follow Surefire conventions and reside in `src/test/java`.
- [ ] Jupiter API and Params (if used) are present on the test compile classpath.
- [ ] Jupiter Engine is present at test runtime, directly or via aggregator.
- [ ] Surefire Plugin has a Platform-supporting version pinned in the POM.
- [ ] If Launcher is declared, its version belongs to the Platform family managed by the BOM.
- [ ] Do not mix incompatible versions of JUnit Jupiter API/Engine/Platform.
- [ ] Do not include Vintage unless legacy tests are needed; if JUnit 4 exists, verify migration.
- [ ] No unintended skips or class/tag/engine filters are active.
- [ ] The project runs full tests via Maven CLI in the right module.
- [ ] Test counts, failures, errors, and skipped counts are verified from reports.
- [ ] If the module must have tests, enable a guardrail such as `failIfNoTests`.
- [ ] JUnit dependencies remain in `test` scope when used only for testing.
- [ ] When upgrading JUnit/Surefire, review changelogs and re-run the full suite in CI.

## 21. Conclusion

For JUnit tests to run in Maven, **`@Test` alone is not enough**. You need the right API to write and compile tests, a matching **TestEngine** on the test runtime classpath, and an execution tool like Maven Surefire using JUnit Platform via a provider/launcher.

With JUnit 5.11.4, a maintainable setup uses `org.junit:junit-bom` for version management, `org.junit.jupiter:junit-jupiter` in `test` scope for API/Params/Engine, and a pinned compatible Maven Surefire Plugin. You can add `junit-platform-launcher` in `test` scope when tooling alignment is needed; **Launcher is not an Engine**.

Proper configuration must be verified by **actual execution results**, not just by reading the POM: the sample project has 3 test methods producing 5 test runs, `mvn clean verify` succeeds, and the reports show the test counts. When errors occur, pinpoint the exact layer — API, engine, provider, discovery, or filter — instead of randomly changing dependencies.

## 22. Reference documentation

- [JUnit 5.11.4 User Guide — Maven support](https://docs.junit.org/5.11.4/user-guide/#running-tests-build-maven)
- [JUnit 5.11.4 User Guide — Test engines](https://docs.junit.org/5.11.4/user-guide/#advanced-topics-test-engines)
- [JUnit 5.11.4 API overview](https://docs.junit.org/5.11.4/api/)
- [Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Surefire Plugin — Include/Exclude Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Maven Surefire Plugin — Running Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html)
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
